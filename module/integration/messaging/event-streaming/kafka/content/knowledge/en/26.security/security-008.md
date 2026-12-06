# Least Privilege for Producers, Consumers, Streams, and Connect

In Kafka, authentication answers the question **who is the client**, whereas authorization decides what that client is allowed to do on topics, consumer groups, transactional IDs, and other resources. A producer that logs in successfully can still be denied from writing to a topic; a consumer can connect to a broker yet not be permitted to join a consumer group.

The principle of least privilege means granting only the exact operations on the exact resources that a workload needs. The order service producer may only write to the order events topic; the reporting consumer may only read that topic using its own group; Kafka Streams may read inputs, write outputs, and manage its own internal topics; Kafka Connect may access the worker's internal topics along with the topics each connector requires.

Never share a single account across all applications. When one service's credential is leaked, a narrow ACL scope limits the data an attacker can read, write, or delete.

## 1. Authentication and Authorization Are Two Different Layers

Basic access flow:

~~~mermaid
flowchart LR
    APP["Producer / Consumer / Streams / Connect"] --> TLS["TLS: encrypts connection"]
    TLS --> AUTHN["Authentication: identifies principal"]
    AUTHN --> ACL["Authorization: checks ACLs"]
    ACL --> RESOURCE["Topic / Group / Transactional ID"]
    ACL -->|Denied| DENY["Authorization exception"]
~~~

Common mechanisms:

| Mechanism | Role | Examples |
|---|---|---|
| TLS | Encrypts data in transit; can authenticate clients via certificates | SSL listener, mutual TLS |
| `SASL/SCRAM` | Challenge-response username/password authentication | `SCRAM-SHA-256`, `SCRAM-SHA-512` |
| `SASL/OAUTHBEARER` | Authentication via access tokens issued by an identity provider | JWT/OAuth 2.0 |
| `SASL/PLAIN` | Sends username/password inside SASL exchange; must run over TLS | `SASL_SSL` + `PLAIN` |
| Kerberos/GSSAPI | Ticket-based authentication in Kerberos environments | `SASL_SSL` + `GSSAPI` |
| Kafka ACL | Grants permissions after the principal is identified | `User:orders-producer` granted `WRITE` on `orders.events` |

TLS does not decide which topics a user may read. SASL does not replace ACLs either. A client can authenticate correctly yet receive `TOPIC_AUTHORIZATION_FAILED` or `GROUP_AUTHORIZATION_FAILED` when attempting out-of-scope operations.

## 2. Principals Represent Service Identities

The Kafka authorizer checks the principal received by the broker after authentication completes. With SASL/SCRAM, principals typically take the form:

~~~text
User:orders-producer
User:orders-reporting
User:orders-enricher
User:connect-worker-prod
~~~

With mutual TLS, the default principal may be derived from the certificate's distinguished name, for example:

~~~text
User:CN=orders-producer,OU=ServiceAccounts,O=Example
~~~

`ssl.principal.mapping.rules` can map certificate DNs to shorter, more manageable names. Mapping rules must be consistent across all brokers/controllers performing authorization.

Principles for naming principals:

- Separate identities by workload and environment, e.g., `orders-producer-prod` and `orders-producer-staging`.
- Never use an engineer's personal account as an application runtime credential.
- Do not reuse the same principal across producers, consumers, Streams, and Connect if their data scopes differ.
- Separate runtime accounts from ACL administration accounts.
- Use stable names so auditing, rotation, and revocation target the exact workload.
- Preserve exact casing; Kafka principals are case-sensitive.

## 3. Enabling the Authorizer for KRaft

In KRaft, Kafka provides `StandardAuthorizer`, which stores ACLs in the cluster metadata log. Configure the authorizer on Kafka nodes according to deployment roles, including brokers, controllers, or combined broker/controller nodes:

~~~properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
super.users=User:kafka-acl-admin
allow.everyone.if.no.acl.found=false
~~~

Meaning:

- `authorizer.class.name` enables ACL checking.
- `super.users` declares administrative principals exempt from ordinary ACL checks. Keep this list tiny and protect its credentials.
- `allow.everyone.if.no.acl.found=false` preserves default-deny behavior: resources without matching ACLs are accessible only to super users.

Never add runtime producers, consumers, or connectors to `super.users`. Doing so defeats the goal of restricting permissions.

Setting `allow.everyone.if.no.acl.found=true` allows any principal to access any resource lacking ACLs. This may be useful during a controlled transition phase, but it is unsuitable as a default for production clusters.

### Resource Types and Operations

| Resource | Used to protect | Common operations |
|---|---|---|
| `Topic` | Record data and topic metadata | `READ`, `WRITE`, `CREATE`, `DELETE`, `ALTER`, `DESCRIBE` |
| `Group` | Consumer groups and offsets | `READ`, `DESCRIBE`, `DELETE` |
| `Cluster` | Cluster-wide operations | `CREATE`, `ALTER`, `CLUSTER_ACTION`, `DESCRIBE` |
| `TransactionalId` | Transaction coordinator and producer transactions | `WRITE`, `DESCRIBE` |
| `User` | Certain delegation token operations | `CREATE_TOKENS`, `DESCRIBE_TOKENS` |

Never grant `ALL` just to make an authorization error vanish. Read the exception to see which resource and operation were denied, then grant only that exact permission.

## 4. Minimum Permission Matrix by Workload

Suppose a system has these resources:

- Input topic: `orders.events`.
- Output topic: `orders.enriched`.
- Consumer group: `orders-reporting`.
- Kafka Streams `application.id`: `orders-enricher`.
- Connect worker `group.id`: `connect-prod`.
- Connect internal topics: `connect-configs`, `connect-offsets`, `connect-status`.

High-level matrix:

| Workload | Resource | Required permissions |
|---|---|---|
| Producer | Target topic | `WRITE`; `DESCRIBE` if client needs metadata not already implied by effective permissions |
| Topic-creating producer | `Topic` or `Cluster` | `CREATE` only if the workload is genuinely permitted to create topics |
| Transactional producer | `TransactionalId` | `WRITE` and `DESCRIBE` on the producer's own ID/prefix |
| Consumer | Source topic | `READ` |
| Consumer | Consumer group | `READ` on the application's group ID |
| Kafka Streams | Input topic | `READ` and `DESCRIBE` |
| Kafka Streams | Output topic | `WRITE` and `DESCRIBE` |
| Kafka Streams | Internal repartition/changelog topics | `READ`, `WRITE`, `DESCRIBE`; `CREATE` if the app auto-creates topics |
| Kafka Streams | Group named `application.id` | `READ`; `DESCRIBE` when using the Streams group protocol or APIs requiring it |
| Kafka Connect worker | Connect group | `READ` |
| Kafka Connect worker | Config/offset/status topics | `READ` and `WRITE`; `CREATE` only if the worker must create missing topics |
| Source connector | Target topic | `WRITE`; `CREATE` only if configured to auto-create topics |
| Sink connector | Source topic and its own group | `READ` on topic, `READ` on group |
| Sink connector | DLQ topic | `WRITE` only if DLQ is configured |

The exact matrix also depends on Kafka version, group protocol, exactly-once mode, connector plugins, and whether topics are pre-provisioned. Test ACLs against the exact client/broker version in your environment.

## 5. Producer: Allowed Only to Write to Assigned Topics

Suppose `orders-producer` only emits events to `orders.events`. Create ACLs:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-producer \
  --operation Write \
  --operation Describe \
  --topic orders.events
~~~

A producer does not need `READ` on a topic just to send records. If the platform team pre-creates topics, the producer also does not need `CREATE` or `DELETE`. This prevents a misconfigured producer from automatically creating topics with the wrong partition count, replication factor, or retention.

### Idempotent Producer

Idempotent producers avoid duplicate writes caused by retries within Kafka producer semantics. ACL requirements for `IdempotentWrite` depend on the broker version and producer configuration. Some configs/versions require `IdempotentWrite` on `Cluster`; transactional producers with `WRITE` granted on their transactional ID automatically include idempotence under Kafka's mechanism.

If your running version's ACL matrix requires `IdempotentWrite`, grant it deliberately:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-producer \
  --operation IdempotentWrite \
  --cluster
~~~

Because this is a `Cluster` resource permission, do not add it mechanically. Verify the version and actual authorization error before granting.

### Transactional Producer

If a producer uses a `transactional.id` prefixed with `orders-producer-tx-`, grant `WRITE` and `DESCRIBE` on that exact prefix:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-producer \
  --operation Write \
  --operation Describe \
  --transactional-id orders-producer-tx- \
  --resource-pattern-type prefixed
~~~

A transactional producer still needs `WRITE` on target topics. If using `sendOffsetsToTransaction` to commit consumer group offsets in the same transaction, the principal also needs appropriate permissions on that group and the source topics consumed. Never grant permissions on all transactional IDs.

### Do Not Grant `CREATE` to Producers Unnecessarily

The `kafka-acls` convenience flag `--producer` can create `WRITE`, `DESCRIBE`, and `CREATE` ACLs on a topic. When tightening boundaries, specify `--operation` explicitly as shown above to avoid granting `CREATE` beyond what is needed.

## 6. Consumer: Restrict Both Topics and Groups

Consumers need two permission scopes:

1. `READ` on topics to fetch records.
2. `READ` on the consumer group to join, heartbeat, and commit/fetch offsets.

Example:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-reporting \
  --operation Read \
  --operation Describe \
  --topic orders.events

bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-reporting \
  --operation Read \
  --group orders-reporting
~~~

If a consumer changes its `group.id` to `orders-reporting-v2`, ACLs on the old group do not automatically carry over to the new group. Provision the new permission or use a narrow prefix if multiple groups belong to one workload under a controlled naming convention.

Do not grant read permission on all topics just because a consumer subscribes with a regex. If a regex spans multiple topics, create ACLs for a managed prefix and ensure that prefix does not include another workload's data.

## 7. Kafka Streams: Input, Output, Internal Topics, and `application.id`

Kafka Streams is a library running inside a Java application. From the broker's perspective, it is a Kafka client with a single principal. That principal needs permissions on:

- Input topics read by the topology.
- Output topics written by the topology.
- Internal repartition and changelog topics.
- The default consumer group named after `application.id`.
- Transactional IDs if using exactly-once processing.

Example with `application.id` equal to `orders-enricher`:

~~~properties
application.id=orders-enricher
bootstrap.servers=kafka-1:9093,kafka-2:9093
processing.guarantee=exactly_once_v2
~~~

ACLs for input and output topics:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-enricher \
  --operation Read \
  --operation Describe \
  --topic orders.events

bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-enricher \
  --operation Write \
  --operation Describe \
  --topic orders.enriched
~~~

Internal topics are normally prefixed with `application.id`. You can grant `READ`, `WRITE`, and `DESCRIBE` on the application's narrow prefix:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-enricher \
  --operation Read \
  --operation Write \
  --operation Describe \
  --topic orders-enricher- \
  --resource-pattern-type prefixed
~~~

If the application creates internal topics itself, also grant `CREATE` on that topic prefix:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-enricher \
  --operation Create \
  --topic orders-enricher- \
  --resource-pattern-type prefixed
~~~

Grant `CREATE` only when the application genuinely must create internal topics itself. A provisioning account can pre-create these topics with the required partition count, replication factor, and cleanup policy; then runtime does not need `CREATE`. Internal topic names can vary by topology and version, so inspect `Topology.describe()` and your version's documentation.

Streams' group defaults to `application.id`:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-enricher \
  --operation Read \
  --group orders-enricher
~~~

With `group.protocol=streams` in Kafka 4.4 and later, `DESCRIBE` is also needed on the group and topics used by the topology. This group protocol also requires `DESCRIBE` on source/internal topics; `CREATE` on internal topics is needed only when they are not pre-created. Check the broker version's ACL matrix before rollout.

When `exactly_once_v2` is enabled, Kafka Streams uses transactional producers. Grant `WRITE` and `DESCRIBE` on the transactional ID prefix used by the application rather than opening access to all transactional IDs:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders-enricher \
  --operation Write \
  --operation Describe \
  --transactional-id orders-enricher- \
  --resource-pattern-type prefixed
~~~

Actual transactional IDs may contain process/thread identifiers depending on the Kafka Streams version. Inspect the running version's configuration, logs, and ACL errors to pick the right prefix.

## 8. Kafka Connect: Separating Worker Permissions and Connector Permissions

Kafka Connect has two client layers:

- Workers use Kafka clients to join the Connect cluster and read/write config, offset, and status internal topics.
- Source/sink connectors use producers/consumers to write or read business data.

By default, connectors on the same worker share the principal the worker uses to authenticate to Kafka. Consequently, when sharing a principal, the worker's ACLs must cover both internal topics and the business topics of all connectors. To separate permissions per connector, configure client overrides with dedicated credentials and an override policy allowing only the necessary security settings.

### ACLs for the Connect Worker

Suppose:

- `group.id` is `connect-prod`.
- `config.storage.topic` is `connect-configs`.
- `offset.storage.topic` is `connect-offsets`.
- `status.storage.topic` is `connect-status`.

The worker needs `READ` on the group:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-worker-prod \
  --operation Read \
  --group connect-prod
~~~

The worker needs `READ` and `WRITE` on the three internal topics:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-worker-prod \
  --operation Read \
  --operation Write \
  --topic connect-configs

bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-worker-prod \
  --operation Read \
  --operation Write \
  --topic connect-offsets

bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-worker-prod \
  --operation Read \
  --operation Write \
  --topic connect-status
~~~

If the worker must create missing internal topics itself, add `CREATE` on each topic. A provisioning account can pre-create these topics so the worker does not need `CREATE`. In distributed mode, the config topic should have one partition; config, offset, and status topics should be replicated and configured with compaction per Kafka Connect guidelines.

If Connect exactly-once support is enabled or `exactly.once.source.support` is in `preparing` state, the worker may need `WRITE` and `DESCRIBE` on the Connect cluster's transactional ID, formatted like `connect-cluster-connect-prod`. For Kafka older than 2.8, also check `IdempotentWrite` requirements per corresponding docs; cluster `IdempotentWrite` has been deprecated in newer versions.

Example granting transactional ID permission to the worker when exactly-once support is enabled:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-worker-prod \
  --operation Write \
  --operation Describe \
  --transactional-id connect-cluster-connect-prod
~~~

### ACLs for a Source Connector

A source connector writes data to Kafka topics. For example, connector `orders-cdc` writes to `raw-orders`:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-orders-cdc \
  --operation Write \
  --topic raw-orders
~~~

If the connector has `topic.creation.enable` enabled and must create missing target topics, also grant `CREATE` on those topics. If topics are pre-provisioned, do not grant `CREATE`.

Some CDC connectors also use schema history topics or custom internal topics outside the Kafka Connect framework. Grant ACLs for those topics according to the specific plugin's documentation.

If exactly-once source support is enabled, source tasks may need `WRITE` and `DESCRIBE` on per-task transactional IDs. With `group.id` `connect-prod` and connector name `orders-cdc`, the prefix used for task IDs is typically `connect-prod-orders-cdc-`:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-orders-cdc \
  --operation Write \
  --operation Describe \
  --transactional-id connect-prod-orders-cdc- \
  --resource-pattern-type prefixed
~~~

In exactly-once source mode, the connector may also need `DESCRIBE` on the offsets storage topic. Grant these permissions only when the connector supports it and the worker has exactly-once source support enabled; the transactional ID name must match the effective `group.id`, connector name, and task ID.

### ACLs for a Sink Connector

Sink connector `orders-search` reads `orders.events` using the default consumer group `connect-orders-search`:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-orders-search \
  --operation Read \
  --operation Describe \
  --topic orders.events

bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-orders-search \
  --operation Read \
  --group connect-orders-search
~~~

If the connector sets `consumer.group.id` or `consumer.override.group.id`, ACLs must apply to that effective group ID.

If `errors.deadletterqueue.topic.name=orders-search-dlq` is configured, the sink connector's principal needs `WRITE` on the DLQ topic:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:connect-orders-search \
  --operation Write \
  --topic orders-search-dlq
~~~

For sink connectors supporting exactly-once, the consumer needs `isolation.level=read_committed` to ignore records from aborted transactions. That setting does not make a connector exactly-once by itself; the sink plugin must support those semantics and both worker and connector must be configured accordingly.

### Separating Principals per Connector

To keep connectors from sharing data permissions with the worker:

1. Create a separate principal for each source/sink connector.
2. Configure producer/consumer overrides on the connector with dedicated security credentials.
3. Enable `connector.client.config.override.policy` using an allowlist suited to your Kafka version.
4. Permit only the required configuration keys; do not allow arbitrary overrides.
5. Grant the connector principal ACLs only on the topics/groups that connector actually uses.
6. Keep Connect worker internal-topic ACLs on the worker principal.

Example connector declaring its own client overrides (secret values must be injected from a secret store):

~~~json
{
  "name": "orders-search",
  "config": {
    "connector.class": "com.example.OrdersSinkConnector",
    "topics": "orders.events",
    "consumer.override.security.protocol": "SASL_SSL",
    "consumer.override.sasl.mechanism": "SCRAM-SHA-512",
    "consumer.override.sasl.jaas.config": "org.apache.kafka.common.security.scram.ScramLoginModule required username=\"connect-orders-search\" password=\"INJECT_FROM_SECRET_STORE\";"
  }
}
~~~

This is an illustrative configuration; plugins may have their own properties. The worker must permit these override keys per `connector.client.config.override.policy` and Kafka version. When using overrides, the connector principal needs ACLs on business topics/groups; the worker principal still needs ACLs on Connect internal topics.

As of Kafka 4.2, documentation recommends `Allowlist` for `connector.client.config.override.policy`; this policy becomes the default starting in Kafka 5.0. Overrides capable of loading classes such as `sasl.jaas.config` or `sasl.login.class` can lead to code execution inside the worker JVM. Allow them only when the REST API is restricted to trusted operators.

## 9. Securing the Kafka Connect REST API and Secrets

The Connect REST API is the control plane managing every connector in the cluster. By default, the REST API has no authentication enabled. Anyone reaching the API can create, modify, pause, restart, or delete connectors; the API has no built-in per-connector authorization.

Therefore:

- Place the REST API on a management network; never expose it directly to the Internet.
- Enable HTTPS for the REST listener or place it behind a reverse proxy enforcing mTLS/OIDC/authentication.
- Grant REST API access only to trusted operators such as Connect administrators.
- Separate Connect clusters if mutually untrusted teams require independent administration.
- Install plugins, converters, SMTs, and REST extensions only from trusted sources; plugins run inside the worker JVM with the process's privileges.
- Protect worker configuration files, the plugin path, and host filesystems.

Connector configs can hold database, cloud storage, or API credentials. In distributed mode, configs are stored in `config.storage.topic`. If passwords are embedded directly in connector configs, anyone permitted to read that topic can extract them.

Prefer a `ConfigProvider`/secret manager so only secret references are stored in the config topic. Even then, anyone permitted to call the REST API can inspect connector configs and potentially resolve secret references; `ConfigProvider` does not replace restricting the REST API. File-based providers must restrict `allowed.paths` and host file permissions.

## 10. Client Authentication Configuration

Example client using `SASL_SSL` with `SCRAM-SHA-512`:

~~~properties
bootstrap.servers=kafka-1:9093,kafka-2:9093
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-producer" password="INJECT_FROM_SECRET_STORE";
~~~

`INJECT_FROM_SECRET_STORE` is only a placeholder. Supply secrets at runtime via a secret manager, protected files, or an appropriate deployment mechanism; never commit passwords to Git, Docker images, or logs.

If using mutual TLS:

~~~properties
bootstrap.servers=kafka-1:9093,kafka-2:9093
security.protocol=SSL
ssl.truststore.location=/etc/kafka/secrets/client.truststore.jks
ssl.keystore.location=/etc/kafka/secrets/orders-producer.keystore.jks
ssl.keystore.password=INJECT_FROM_SECRET_STORE
ssl.key.password=INJECT_FROM_SECRET_STORE
~~~

The truststore verifies the broker certificate; the keystore holds the client certificate/private key. Protect files and passwords with filesystem permissions, a secret manager, and certificate rotation procedures.

## 11. Spring Kafka Configuration

Spring Boot can forward Kafka client properties via `spring.kafka.properties`:

~~~yaml
spring:
  kafka:
    bootstrap-servers: kafka-1:9093,kafka-2:9093
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-512
      sasl.jaas.config: org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-producer" password="INJECT_FROM_SECRET_STORE";
    producer:
      acks: all
      properties:
        enable.idempotence: true
    consumer:
      group-id: orders-reporting
      properties:
        isolation.level: read_committed
~~~

The example uses the same principal for producer and consumer to illustrate client configuration; in production, separate identities/credentials by role. If a single Spring application both produces and consumes, configure producer/consumer properties individually when distinct principals are needed. ACLs must match the effective principal of each client.

## 12. Configuring Kafka Streams with Security Properties

Kafka Streams uses internal Kafka clients. Security properties can be set on the `Properties` passed to `StreamsConfig`:

~~~java
Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-enricher");
props.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "kafka-1:9093,kafka-2:9093"
);
props.put(CommonClientConfigs.SECURITY_PROTOCOL_CONFIG, "SASL_SSL");
props.put(SaslConfigs.SASL_MECHANISM, "SCRAM-SHA-512");
props.put(
    SaslConfigs.SASL_JAAS_CONFIG,
    "org.apache.kafka.common.security.scram.ScramLoginModule required "
        + "username=\"orders-enricher\" "
        + "password=\"INJECT_FROM_SECRET_STORE\";"
);
props.put(
    StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
    StreamsConfig.EXACTLY_ONCE_V2
);
~~~

Required imports include `Properties`, `CommonClientConfigs`, `SaslConfigs`, and `StreamsConfig`. The credential in the example is a placeholder; load it from a secret store at startup.

Never configure one principal to access every topic. ACLs for `orders-enricher` should cover only its input topics, output topics, internal topics prefixed by `application.id`, its application group, and transactional IDs when using EOS.

## 13. ACL Admin Accounts and KRaft Commands

Create `admin-client.properties` so the `kafka-acls` CLI authenticates with the admin principal:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="kafka-acl-admin" password="INJECT_FROM_SECRET_STORE";
~~~

In Kafka KRaft, manage ACLs through the Admin API using `--bootstrap-server`. Do not pass `--zookeeper` for KRaft clusters.

Example listing a principal's ACLs:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --list \
  --principal User:orders-producer
~~~

List every ACL affecting a topic, including literal, wildcard, and prefixed patterns:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-1:9093 \
  --command-config admin-client.properties \
  --list \
  --topic orders.events \
  --resource-pattern-type match
~~~

On Windows, use the matching scripts under `bin\windows`, such as `kafka-acls.bat`. Command config files and secrets must be protected like administrative credentials.

The ACL administration account is privileged. Use it only within audited provisioning workflows; never embed this credential in producer, consumer, Streams, or Connect applications.

## 14. Testing Permissions with Allow and Deny Cases

After granting ACLs, test both allowed operations and operations that must be denied.

| Test | Expected outcome |
|---|---|
| `orders-producer` writes to `orders.events` | Succeeds |
| `orders-producer` writes to `payments.events` | Denied |
| `orders-producer` reads `orders.events` | Denied unless `READ` ACL is granted |
| `orders-reporting` reads `orders.events` with group `orders-reporting` | Succeeds |
| `orders-reporting` reads `payments.events` | Denied |
| `orders-reporting` uses a different group | Denied unless that group is granted |
| `orders-enricher` reads input and writes output | Succeeds |
| `orders-enricher` writes to another application's topic | Denied |
| Connect sink reads declared topic | Succeeds |
| Connect sink reads out-of-scope topic | Denied |

Common authorization errors:

| Error | Meaning | What to check |
|---|---|---|
| `TOPIC_AUTHORIZATION_FAILED` | Principal lacks permission on topic | Check topic name, operation, and principal |
| `GROUP_AUTHORIZATION_FAILED` | Lacks permission on consumer group | Check effective `group.id` |
| `TRANSACTIONAL_ID_AUTHORIZATION_FAILED` | Lacks permission on transactional ID | Check `transactional.id` and prefix ACL |
| `CLUSTER_AUTHORIZATION_FAILED` | Operation requires `Cluster` permission | Identify which API calls `CREATE`/`ALTER`/`IdempotentWrite` |
| `Authentication failed` | Wrong credentials, certificate, or SASL config | Check listener, mechanism, secret, and trust chain |

Do not fix errors by adding `ALL` on the cluster or topic wildcards. Identify the exact principal, resource, and operation in broker/client logs, then grant the narrowest permission.

## 15. Least-Privilege Implementation Workflow

1. Inventory workloads: producers, consumers, Streams apps, Connect workers, and each connector.
2. Assign a dedicated principal to each workload or connector needing permission separation.
3. List source/target topics, group IDs, `application.id`, transactional IDs, and internal topic prefixes.
4. Identify minimal operations for each resource.
5. Pre-create topics, group policies, and internal topics using a provisioning account where appropriate.
6. Configure TLS/SASL and secret injection per client.
7. Create literal ACLs for user topics; use prefixed patterns only for namespaced internal resources.
8. Inspect effective ACLs, including active wildcards and prefixes.
9. Run positive and negative tests before promoting applications to production.
10. Record owner, purpose, grant date, and review deadline for every principal/ACL.
11. Rotate credentials/certificates and revoke ACLs when workloads are decommissioned.

## 16. Common Permission Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sharing one principal across all services | One leaked credential can read/write across many domains | Separate principals by workload |
| Granting `ALL` on all topics | Runtime can read, write, delete, or alter excessive data | Grant specific operations on specific topics |
| Granting `CREATE`/`DELETE` to producers | Application can create or delete resources outside its responsibility | Let provisioning/admins manage topics |
| Granting only topic `READ` to consumers | Consumer cannot join or commit to the group | Grant `READ` on the group ID |
| Forgetting Streams internal topics | Streams fails to create changelog/repartition topics | Grant internal prefix permissions or pre-create topics |
| Granting unrestricted cluster `CREATE` to Streams | Application can create arbitrary topics | Grant `CREATE` on internal topic prefix or pre-create |
| Connect using one overly broad principal | One connector can access another connector's topics | Use per-connector credential overrides and a restrictive policy |
| Exposing Connect REST API publicly | Outsiders can modify connectors and worker configs | Restrict network, enforce HTTPS and authentication |
| Storing passwords in connector configs | Secrets end up in config topics/logs | Use `ConfigProvider` and protect REST/config topics |
| Using `super.users` for runtime | ACLs no longer constrain the service | Reserve super users strictly for administration |

## 17. Hands-On Exercise

Set up permissions for an order pipeline:

- `orders-producer` writes to `orders.events`.
- `orders-reporting` reads `orders.events` using group `orders-reporting`.
- `orders-enricher` reads `orders.events`, writes to `orders.enriched`, and uses `application.id` `orders-enricher`.
- Connect source writes to `raw-orders`.
- Connect sink reads `orders.enriched` with group `connect-search-sink` and writes errors to `connect-search-dlq`.

Requirements:

1. Create a separate principal for each workload.
2. Create literal ACLs for user topics.
3. Create narrow prefix ACLs for Streams internal topics.
4. Grant `CREATE` only when runtime must auto-create internal topics.
5. Grant group ACLs matching actual group IDs.
6. Protect Connect config/offset/status topics using the worker principal.
7. Attempt writing/reading an out-of-scope topic and confirm denial.
8. List effective ACLs with `--resource-pattern-type match`.
9. Revoke producer permissions and confirm the application can no longer write.
10. Document the permission matrix so operations can audit and reproduce it.

## 18. Self-Check Questions

1. How does authentication differ from authorization?
2. Why does a producer need `WRITE` on a topic without needing `READ`?
3. Why must a consumer have permissions on both the topic and the group?
4. When does a producer need permissions on `TransactionalId`?
5. Why does Kafka Streams need ACLs for internal repartition/changelog topics?
6. When can `CREATE` be omitted from a Kafka Streams principal?
7. How does a Kafka Connect worker principal differ from a connector data principal?
8. Why must the Connect REST API be protected like an administrative control plane?
9. Why should `super.users` not be used for runtime applications?
10. How can you verify whether a prefixed or wildcard ACL is granting unintended permissions?

## Conclusion

Least privilege in Kafka starts by clearly identifying each workload and the exact resources it needs to access. Producers write only to assigned topics; consumers read only topics using dedicated groups; Streams accesses only its inputs, outputs, internal topics, and application group; Connect workers manage internal topics while individual connectors read/write only their integration scope.

KRaft `StandardAuthorizer` and the `kafka-acls` CLI enable centralized ACL management. Use dedicated principals, literal or narrow prefix ACLs, separate provisioning accounts from runtime, protect the Connect REST API and secrets, and test both allowed and denied operations. Whenever the Kafka version or exactly-once mode changes, verify the ACL matrix for that exact version before rolling out.

## References

- Apache Kafka 4.4 — Authorization and ACLs: https://kafka.apache.org/44/security/authorization-and-acls/
- Apache Kafka 4.4 — Streams Security: https://kafka.apache.org/44/streams/developer-guide/security/
- Apache Kafka 4.4 — Kafka Connect Security Model: https://kafka.apache.org/44/security/security-model-connect/
- Apache Kafka Connect User Guide — ACL requirements and connector security: https://kafka.apache.org/44/kafka-connect/user-guide/
