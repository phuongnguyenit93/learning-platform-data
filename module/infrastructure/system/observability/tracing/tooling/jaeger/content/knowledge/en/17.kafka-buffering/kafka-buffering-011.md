# Protecting Produce, Consume, and Consumer Group Access Permissions

When Kafka serves as a buffer layer between OpenTelemetry Collector and Jaeger storage, brokers temporarily store trace records while awaiting consumer processing. Because payloads can contain service names, URLs, SQL attributes, exceptions, and business data, Kafka access permissions must be scoped strictly by role. Producers only need to write to the designated trace topic; consumers only need to read that topic and join their consumer group. Topic, broker, and cluster administration permissions must belong to a separate operational identity.

Kafka ACLs (Access Control Lists) govern which principal may perform which operation on which resource. The key resources in this flow are **Topic** and **Group**. Proper configuration restricts Collector ingest, the Jaeger storage-writer, and administrative teams according to least privilege, avoiding granting `All` or broad cluster permissions to telemetry processes.

## 1. Identifying Principals and Roles

A minimal deployment should assign separate Kafka identities for producers, consumers, and administrators. Do not share a single username/password across all Collectors and operational tools.

| Principal | Component Using It | Responsibility | Required Kafka Permissions |
|---|---|---|---|
| `User:otel-ingest` | Ingest Collector / Kafka exporter | Write OTLP traces to topic `otel-traces` | `WRITE` and `DESCRIBE` on the topic |
| `User:jaeger-writer` | Storage-writer Collector / Kafka receiver | Read topic and join group `jaeger-storage-writers` | `READ`, `DESCRIBE` on topic and `READ` on group |
| `User:kafka-admin` | Kafka operations team | Create topics, configure brokers, manage ACLs, and troubleshoot | Administrative permissions granted separately per operational procedure |

`User:...` is the typical principal format with SASL/SCRAM. With mTLS, principals can be derived from the certificate subject, such as `User:CN=otel-ingest`; the exact string depends on the broker's principal builder and mapping configuration. Verify the actual principal in broker logs or admin tools before creating ACLs.

Separate principals by environment such as development, staging, and production. If multiple systems share one Kafka cluster, each producer/consumer should hold its own identity and access only topics/groups for its corresponding environment.

## 2. Distinguishing Topic ACLs and Group ACLs

Producers and consumers require permissions on two different resource types:

- **Topic ACL:** controls operations on data inside a topic. Producers need `WRITE` to send records and usually `DESCRIBE` to fetch topic/partition metadata. Consumers need `READ` to fetch records and `DESCRIBE` to read metadata.
- **Group ACL:** controls joining and managing offsets in a consumer group. Consumers need `READ` on the group ID used by their `group_id` setting.

For example, a consumer holding `READ` on the topic without `READ` on the group can authenticate and see the topic yet fail when joining the group or committing offsets. Conversely, `READ` on the group does not grant permission to read records without `READ` on the topic.

| Resource | Principal | Operation | Purpose |
|---|---|---|---|
| Topic `otel-traces` | `otel-ingest` | `WRITE`, `DESCRIBE` | Send traces and read topic metadata |
| Topic `otel-traces` | `jaeger-writer` | `READ`, `DESCRIBE` | Read records and topic metadata |
| Group `jaeger-storage-writers` | `jaeger-writer` | `READ` | Join group and manage offsets per consumer protocol |

Kafka topic ACLs do not replace Jaeger storage access controls. Consumers writing to Elasticsearch/OpenSearch or other backends still require separate storage credentials; Jaeger Query likewise uses separate storage read permissions.

## 3. Enabling the Authorizer and Authenticating Principals

Kafka must be configured for both authentication and authorization. Authentication establishes who the client is; authorization uses ACLs to decide what the client may do.

For Kafka running KRaft with `StandardAuthorizer`, broker configuration may include:

```properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
allow.everyone.if.no.acl.found=false
super.users=User:kafka-admin
```

This example targets KRaft. Older Kafka deployments or configs using ZooKeeper may use a different authorizer; consult documentation for your exact broker version. Keep an administrative identity in `super.users` or an equivalent bootstrap admin mechanism to avoid locking yourself out when enabling ACLs. Never put `otel-ingest` or `jaeger-writer` on the superuser list.

`allow.everyone.if.no.acl.found=false` enforces default-deny when no ACL allows access to a resource. Verify the effective value and default behavior of your Kafka version. When enabling the authorizer on an existing cluster, prepare admin and application ACLs beforehand or follow a controlled rollout procedure; misconfiguration can reject producers/consumers immediately.

### Authentication with SASL/SCRAM

SCRAM authenticates registered Kafka usernames and passwords. In production, combine SASL with TLS (`SASL_SSL`) to encrypt both credentials and data in transit. Never send passwords over plaintext listeners.

A client properties file dedicated to admin tooling may look like:

```properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="kafka-admin" password="<admin-secret>";
ssl.truststore.location=/etc/kafka/client.truststore.jks
ssl.truststore.password=<truststore-secret>
```

This file is illustrative for Kafka CLI usage. Replace secrets from a securely managed store; never commit files containing credentials to repositories or images. Collectors have their own auth configuration matching the Kafka exporter/receiver version in use.

### Authentication with mTLS

With mTLS, brokers verify client certificates and can map the subject DN to a Kafka principal. Requirements:

- Trusted CA configured on both brokers and clients.
- Certificates with appropriate lifetimes, SANs/subjects, and key usages.
- Stable principal mapping, avoiding ACLs tied to DN strings prone to unexpected changes.
- Procedures for issuance, rotation, and revocation of certificates.

mTLS does not implicitly grant topic/group permissions. After a client authenticates, Kafka still evaluates ACLs against the principal resolved by the broker.

## 4. Pre-Creating Topics and Withholding Create Permissions from Applications

Trace topics should be created via Kafka admin provisioning workflows. Example:

```bash
kafka-topics.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --create \
  --topic otel-traces \
  --partitions 12 \
  --replication-factor 3 \
  --config min.insync.replicas=2
```

Partition count, replication factor, and `min.insync.replicas` must reflect throughput, broker count, durability, and desired buffer duration. These are illustrative values, not universal defaults for every cluster.

Pre-creating topics removes the need for producers to hold `CREATE` on the cluster or topics. Disable auto topic creation per broker policy so typos in topic names do not create stray resources. Applications should only receive `WRITE` on approved topics.

## 5. Granting ACLs to the OTLP Producer

The ingest Collector uses the Kafka exporter to write records to `otel-traces`. Grant `WRITE` and `DESCRIBE` on that specific topic:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal 'User:otel-ingest' \
  --operation Write \
  --operation Describe \
  --topic otel-traces \
  --resource-pattern-type literal
```

This grants the producer permission to write to the topic and fetch required metadata. It does not permit consuming records, deleting topics, creating other topics, or administering brokers.

If the producer uses idempotence and brokers require the `IDEMPOTENT_WRITE` ACL on the Cluster resource, grant it only after confirming the client/broker actually requires it. Example:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal 'User:otel-ingest' \
  --operation IdempotentWrite \
  --cluster
```

Do not grant `CREATE`, `ALTER`, `DELETE`, `CLUSTER_ACTION`, or `ALL` to producers just to silence send errors. When authorization errors occur, inspect the exact denied operation/resource in broker logs and grant only the minimum required permission.

## 6. Granting ACLs to the Jaeger Storage-Writer Consumer

The storage-writer reads topic `otel-traces` using fixed consumer group `jaeger-storage-writers`. Grant read and describe permissions on the topic:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal 'User:jaeger-writer' \
  --operation Read \
  --operation Describe \
  --topic otel-traces \
  --resource-pattern-type literal
```

Next, grant `READ` on the exact consumer group:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal 'User:jaeger-writer' \
  --operation Read \
  --group jaeger-storage-writers \
  --resource-pattern-type literal
```

The group ID in the ACL must match `group_id` in the Kafka receiver. If `group_id` changes in configuration, review and grant the new ACL prior to rollout. Avoid wildcard groups when the consumer only needs one group.

Consumers do not need `WRITE` on the trace topic if they only read; nor do they need admin rights to commit offsets. Kafka manages offsets by consumer group. `READ` on the group covers joining the group and offset operations under the consumer protocol.

## 7. Least-Privilege Matrix for the Jaeger Flow

Reference permission matrix for one topic and one consumer group:

| Principal | Topic `otel-traces` | Group `jaeger-storage-writers` | Cluster |
|---|---|---|---|
| `otel-ingest` | `WRITE`, `DESCRIBE` | Not granted | Add `IDEMPOTENT_WRITE` only if required by client/broker |
| `jaeger-writer` | `READ`, `DESCRIBE` | `READ` | No administrative permissions |
| `kafka-admin` | Per admin responsibilities | Per admin responsibilities | Administrative permissions per dedicated workflow |

Do not grant `READ` to producers "just to be safe"; do not grant `WRITE` to consumers that do not emit messages. Avoid prefix/wildcard topic grants when only one topic is used. When deploying multiple environments, isolate topics/groups and principals per environment to limit blast radius.

## 8. Configuring Collector Exporter/Receiver with Secrets

The OpenTelemetry Collector Contrib Kafka exporter and receiver support broker, topic, encoding, and auth settings. Exact syntax varies by component version; follow the schema of your pinned version. Illustrative example using SASL/SCRAM and TLS:

```yaml
exporters:
  kafka:
    brokers: [kafka-0:9093, kafka-1:9093, kafka-2:9093]
    topic: otel-traces
    encoding: otlp_proto
    auth:
      sasl:
        mechanism: SCRAM-SHA-512
        username: ${env:KAFKA_USERNAME}
        password: ${env:KAFKA_PASSWORD}
      tls:
        ca_file: /etc/otel/kafka/ca.crt

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka]
```

For the storage-writer, the Kafka receiver uses the same brokers, topic, and encoding, but with `jaeger-writer` credentials:

```yaml
receivers:
  kafka:
    brokers: [kafka-0:9093, kafka-1:9093, kafka-2:9093]
    topic: otel-traces
    group_id: jaeger-storage-writers
    encoding: otlp_proto
    auth:
      sasl:
        mechanism: SCRAM-SHA-512
        username: ${env:KAFKA_USERNAME}
        password: ${env:KAFKA_PASSWORD}
      tls:
        ca_file: /etc/otel/kafka/ca.crt
```

Ingest Collectors and storage-writers should receive separate secrets from their environment. Never share a variable holding admin credentials. In Kubernetes, use Secrets or an external secret manager to inject credentials and mount CA certificates read-only. Avoid putting passwords directly in ConfigMaps, committed YAML, or command lines visible in process listings.

If your exporter/receiver version uses different auth field names or TLS syntax, follow that component's schema. Syntactically valid YAML does not guarantee schema compatibility with the running binary.

## 9. Separating Kafka Permissions from Jaeger Storage Permissions

After consumers read messages from Kafka, they write spans into Jaeger storage. This is an independent security boundary:

- Kafka credentials for `jaeger-writer` only allow reading the topic and joining the consumer group.
- Elasticsearch/OpenSearch/Cassandra or backend credentials grant only the write permissions required by the storage exporter.
- Jaeger Query uses a storage read identity, not admin credentials.
- Jaeger UI and APIs must be protected by environment-appropriate authentication/authorization.

Never reuse Kafka passwords as storage passwords. If the storage-writer is compromised, credential separation limits lateral movement to brokers, storage, or cluster administration.

## 10. Verifying ACLs After Granting Permissions

Use the admin principal to list ACLs on the topic:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --list \
  --topic otel-traces
```

Verify the group:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --list \
  --group jaeger-storage-writers
```

Confirm ACLs show the expected principal, operations, and resource pattern. With literal resources, `otel-traces` applies strictly to that exact topic name; avoid granting `otel-` prefixes unless multi-topic access is explicitly required.

Then test connections using the actual application credentials:

1. Producer tests writing a record to the authorized topic.
2. Producer attempts to read the topic or write to another topic to confirm denial.
3. Consumer tests reading the topic and joining the authorized group.
4. Consumer attempts to read another topic or join another group to confirm denial.
5. Inspect broker logs and consumer/producer logs to confirm no unexpected `TopicAuthorizationException` or `GroupAuthorizationException` occurs.

Never run cross-topic write tests in production if the target topic receives live data; use a test topic pre-created by admins.

## 11. Revoking or Modifying Permissions

When retiring a Collector or rotating compromised credentials, revoke the corresponding principal's ACLs. For example, removing producer permissions on a topic:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --remove \
  --allow-principal 'User:otel-ingest' \
  --operation Write \
  --operation Describe \
  --topic otel-traces \
  --resource-pattern-type literal
```

Removal must match the granted resource pattern and operations. Before removing all ACLs for a principal, list existing rules and assess impact on other workloads. Never delete broad wildcard ACLs without identifying dependent principals.

Credential rotation procedure:

1. Provision new credentials/certificates for the application principal.
2. Update secrets in the deployment environment and test connectivity with a new client.
3. Roll out ingest Collectors or storage-writers incrementally.
4. Monitor produce/consume rates, consumer lag, and authorization errors.
5. Revoke old credentials once no clients remain on them.
6. Re-audit ACLs and audit logs.

With SCRAM, changing passwords can immediately impact existing clients; plan an overlap using a new principal if zero-downtime rollout is needed. With mTLS, issue new certificates, roll clients, and revoke old certificates per CA procedures.

## 12. Common Authorization Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Producer reports `TopicAuthorizationException` | Missing `WRITE` or writing to wrong topic | Check actual principal, topic ACLs, and exporter topic name |
| Producer rejected fetching metadata | Missing `DESCRIBE` on topic | Grant `DESCRIBE` on exact topic if client requires it |
| Consumer reports `TopicAuthorizationException` | Missing `READ` or `DESCRIBE` on topic | Check topic ACLs and consumer configuration |
| Consumer reports `GroupAuthorizationException` | Missing `READ` on group or `group_id` mismatches ACL | Match `group_id` against group resource pattern |
| Client authenticates cleanly yet is still denied | Authn succeeded but ACL denies operation | Read denied operation/resource in broker logs; separate authn vs. authz |
| ACL looks right yet still denied | Principal mapping differs from ACL string, deny ACL present, or listener uses different auth | Check broker-logged principal, deny rules, and listener config |
| Works in one environment, fails in another | Different secret, principal, topic, or group ID | Compare configs and ACLs per environment; do not copy wildcard grants |
| Consumer reads cleanly yet fails saving traces | Kafka ACLs valid, storage credentials/exporter broken | Check Jaeger storage exporter and separate backend permissions |

When debugging, verify the exact Kafka identity received by the broker. The username in a config file is not necessarily the principal string matched by the authorizer, especially with mTLS or custom principal builders.

## 13. Lab: Granting Least Privilege to Producer and Consumer

Perform in an isolated Kafka lab or staging environment:

1. Create topic `otel-traces` using the admin principal.
2. Create SCRAM identities `otel-ingest` and `jaeger-writer`, or issue dedicated certificates if using mTLS.
3. Enable the authorizer and verify principal mapping.
4. Grant `WRITE`/`DESCRIBE` on the topic to `otel-ingest`.
5. Grant `READ`/`DESCRIBE` on the topic and `READ` on group `jaeger-storage-writers` to `jaeger-writer`.
6. Use Kafka CLI or Collector exporter to send records with producer credentials.
7. Use Kafka CLI/receiver with consumer credentials to read the topic using the exact group ID.
8. Attempt a producer write to another topic and consumer join on another group; confirm broker denial.
9. Run the OTLP → Kafka → Jaeger storage pipeline and verify traces in Jaeger UI.
10. Re-list ACLs, inspect broker logs, and revoke test permissions upon completion.

Success means the producer can only write to the designated topic, the consumer can only read the designated topic and group, both use valid TLS/authentication, and traces traverse the pipeline into Jaeger storage. Document the resolved principals, ACL resource patterns, and denied test checks.

## 14. Checklist for Securing Kafka for Jaeger

- [ ] Kafka enables authentication and an authorizer; production listeners allow no anonymous clients.
- [ ] Producers, consumers, and admins use separate principals.
- [ ] Producers hold only `WRITE`/`DESCRIBE` on required trace topics.
- [ ] Consumers hold only `READ`/`DESCRIBE` on the topic and `READ` on the specific consumer group.
- [ ] Topics are pre-created via admin workflows; applications do not need `CREATE`.
- [ ] `ALL`, wildcard principals, or broad cluster permissions are never granted to Collectors.
- [ ] Idempotent producer permissions are granted only when explicitly required by client/broker.
- [ ] Principal mapping is verified with brokers, especially under mTLS.
- [ ] TLS/SASL or mTLS is configured; credentials and CAs are managed securely.
- [ ] Kafka ACLs are isolated from Jaeger storage permissions and Kubernetes RBAC.
- [ ] Procedures exist to audit, revoke ACLs, and rotate credentials/certificates.
- [ ] Broker logs and audit trails suffice to investigate authorization failures.
- [ ] Both allowed operations and expected denials have been tested.

Protecting produce, consume, and consumer group access via Kafka ACLs tightly scopes the trace path between Collectors and Jaeger storage. Producers only need topic write access, consumers only need read access on the specific topic and group ID, and topic creation and cluster administration stay with operations. Combining dedicated principals, TLS/SASL, secret rotation, and negative permission tests reduces the risk that a compromised Collector can read, write, or administer the entire Kafka cluster.

## References

- [Apache Kafka - Authorization and ACLs](https://kafka.apache.org/documentation/#security_authz)
- [Apache Kafka - SASL/SCRAM authentication](https://kafka.apache.org/documentation/#security_sasl_scram)
- [Apache Kafka - SSL encryption and authentication](https://kafka.apache.org/documentation/#security_ssl)
- [OpenTelemetry Collector Contrib - Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector Contrib - Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
