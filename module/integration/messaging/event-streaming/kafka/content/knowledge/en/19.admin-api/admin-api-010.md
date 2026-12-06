# Separating Administrative Permissions from Application Runtime Permissions

A Kafka application normally only needs to produce events to specific topics, consume from specific topics, and commit offsets for a defined consumer group. Operations such as creating/deleting topics, changing partition counts, modifying retention configs, adjusting ACLs, or resetting offsets belong to platform operations. If an application uses the same account that holds broad administrative privileges, a configuration bug or leaked credential can impact the entire cluster.

Kafka supports separating these two sets of responsibilities via authentication and authorization. Authentication determines which principal a client is connecting as; authorization checks whether that principal is permitted to perform an operation on a specific resource. This article focuses on using ACLs to grant least privilege to producer/consumer runtimes while reserving administrative rights for `AdminClient` or dedicated operational tooling.

## 1. Authentication vs. authorization

The two security layers answer different questions:

| Layer | Question | Example |
|---|---|---|
| Authentication | Who is the client? | SASL/SCRAM authenticates `orders-writer`; mTLS verifies the service certificate |
| Authorization | What may that principal do on which resource? | `User:orders-writer` is allowed to `WRITE` to topic `orders.events` |

SASL, TLS, and client certificates do not automatically grant read/write access to topics. They establish identity and protect connections. The broker authorizer uses the authenticated principal to evaluate ACLs.

For example, two clients both connect over `SASL_SSL` but log in with two distinct users:

- `User:orders-writer` may only write to `orders.events`.
- `User:orders-admin` may create topics, alter configurations, and manage ACLs per granted permissions.

If both clients share a single administrative credential, the broker cannot distinguish the runtime application from the administrative tool. Therefore, separating credentials is the first step in separating permissions.

## 2. Principals, resources, and ACLs

A Kafka ACL defines which principal is allowed or denied to execute an operation on a resource, from which host, and using which pattern type.

| Component | Meaning | Example |
|---|---|---|
| Principal | Authenticated identity | `User:orders-writer` |
| Resource type | Type of protected resource | `TOPIC`, `GROUP`, `CLUSTER`, `TRANSACTIONAL_ID` |
| Resource name | Name of the resource | `orders.events`, `payment-service` |
| Operation | Operation being authorized | `READ`, `WRITE`, `CREATE`, `ALTER`, `DESCRIBE` |
| Permission | Allow or deny | `ALLOW`, `DENY` |
| Host | Allowed or denied source address | `*` or a specific host address |
| Pattern type | How the resource name is matched | `LITERAL`, `PREFIXED` |

Example rule: principal `User:orders-writer` is allowed `WRITE` on topic resource named exactly `orders.events`, from any host permitted by the ACL config. This rule does not implicitly grant creating topics, deleting topics, or writing to any other topic.

### Common resources

| Resource | What does it protect? | Example |
|---|---|---|
| `TOPIC` | Topic data and metadata | `orders.events` |
| `GROUP` | Consumer groups and group offsets | `payment-service` |
| `CLUSTER` | Cluster-level operations | `IdempotentWrite`, certain cluster admin operations |
| `TRANSACTIONAL_ID` | Transactional producer identity | `orders-tx-` |
| `DELEGATION_TOKEN` | Delegation tokens | Tokens issued to clients |

ACLs are not pre-packaged "Admin", "Writer", or "Reader" roles for all situations. Kafka evaluates operations against specific resources. A principal can hold multiple granular ACLs to compose its required runtime or administrative permissions.

### Literal and prefixed resources

- `LITERAL` applies to an exact resource name. For example, `orders.events` matches only that topic.
- `PREFIXED` applies to all resources starting with the prefix. For example, prefix `orders.` matches `orders.events`, `orders.audit`, and `orders.retry`.

Prefixes simplify managing multiple topics for one application, though overly broad prefixes can grant excess permissions. Use namespaced naming per service/environment and grant prefixes only when an application genuinely needs multiple topics within the same scope.

## 3. Enabling authorization with StandardAuthorizer in KRaft

For Kafka running KRaft, `org.apache.kafka.metadata.authorizer.StandardAuthorizer` is the standard authorizer for evaluating ACLs. The configuration must be applied consistently across brokers and controllers per your deployment topology and Kafka version.

Example core security properties:

```properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
allow.everyone.if.no.acl.found=false

# Emergency/fully trusted admin principals; separated by semicolons.
super.users=User:kafka-platform-admin
```

`allow.everyone.if.no.acl.found=false` causes resources without matching ACLs to be denied by default. This aligns with a deny-by-default model. Setting it to `true` opens un-ACL'd resources to every principal, easily undermining least privilege.

`super.users` lists principals that bypass ACL checks. This is a very broad privilege and runtime application accounts must not be placed here. Reserve it for break-glass/admin principals or infrastructure principals that truly require special privileges under your cluster architecture. In KRaft, evaluate inter-broker/controller identities and internal listeners separately so the cluster continues operating; do not copy a sample superuser list without verifying actual principals.

ACLs in KRaft are managed as cluster metadata. Consequently, ACL changes are control-plane changes and must be controlled, audited, and backed up/managed like other platform configuration changes.

## 4. Designing principals by responsibility

Do not share one user across every service. Separating principals by application, environment, and role limits the blast radius if a credential is leaked or a service is compromised.

Example for an order system:

| Principal | Role | Intended permissions |
|---|---|---|
| `User:orders-writer-prod` | Order Service runtime | Write `orders.events` and designated topics |
| `User:payment-reader-prod` | Payment Service runtime | Read `orders.events`, use group `payment-service-prod` |
| `User:reporting-reader-prod` | Reporting runtime | Read reporting topics with its own group |
| `User:orders-transformer-prod` | Consume-transform-produce | Read input, write output, use its own transactional ID |
| `User:kafka-provisioner` | CI/CD or platform automation | Create topics and configs within assigned scope |
| `User:kafka-platform-admin` | Platform administration | Manage ACLs, configs, and cluster operations per runbooks |

Principles:

- Each service has its own credentials; do not share runtime credentials across applications.
- Separate production, staging, and development into distinct principals.
- Runtime accounts only hold permissions on the topics/groups/transactional IDs they use.
- Provisioning accounts can create topics without being used inside business-request-handling processes.
- ACL and cluster admin credentials must never be embedded into application images or secrets.
- When a service is decommissioned, revoke its ACLs and credentials.

## 5. Permission matrix for producer runtimes

A standard producer needs to write records to a topic. The core permission is `WRITE` on the target topic. Kafka has operation implications; for instance, `WRITE` often implies corresponding `DESCRIBE` capability. Do not grant `ALL` just so a producer can send messages.

Example principal `User:orders-writer-prod` writing only to topic `orders.events`:

```bash
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-writer-prod \
  --operation Write \
  --topic orders.events
```

If a producer must write to a group of topics sharing a prefix, you can use the `PREFIXED` resource pattern:

```bash
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-writer-prod \
  --operation Write \
  --topic orders. \
  --resource-pattern-type prefixed
```

Grant a prefix only if the producer genuinely sends to multiple topics starting with `orders.`. For a single fixed topic, exact literal ACLs are easier to audit.

### Idempotent and transactional producers

An idempotent producer may require `IDEMPOTENT_WRITE` permission on the `CLUSTER` resource when the ACL authorizer is enabled, depending on Kafka version and producer mode. A transactional producer requires `WRITE` on the corresponding `TRANSACTIONAL_ID` resource in addition to topic write permissions. For transactional producers, transactional IDs should have a service/instance-specific prefix and ACLs should restrict to that exact prefix.

Example granting permission for transactional IDs prefixed with `orders-tx-`:

```bash
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-transformer-prod \
  --operation Write \
  --transactional-id orders-tx- \
  --resource-pattern-type prefixed
```

If the client requires cluster-level `IdempotentWrite`, grant that specific operation to the principal using the idempotent producer:

```bash
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-writer-prod \
  --operation IdempotentWrite \
  --cluster
```

Exact ACL requirements can depend on Kafka version, transactional mode, and API calls made. Inspect authorization exceptions and documentation for your deployed version before granting broader permissions.

## 6. Permission matrix for consumer runtimes

Consumer groups need permission to read topics and join groups/commit offsets. Typically:

- `READ` on the topic to fetch records.
- `READ` on the group to join the group and commit offsets.
- `DESCRIBE` can be granted separately if tooling or APIs need to describe groups/topics without another operation implying it.

Example `User:payment-reader-prod` reading `orders.events` and using only group `payment-service-prod`:

```bash
# Topic read permission
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:payment-reader-prod \
  --operation Read \
  --topic orders.events

# Consumer group usage permission
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:payment-reader-prod \
  --operation Read \
  --group payment-service-prod
```

If group names carry instance or environment suffixes, you can use a prefix like `payment-service-prod-` rather than granting `Read` on all groups. Do not grant `GROUP *` just so one consumer can commit offsets.

An application reading multiple topics using a single group still requires topic ACLs for every subscribed topic. `READ` on a group does not grant permission to read topics; reading a topic does not grant permission to use arbitrary groups.

## 7. Permission matrix for AdminClient and administrative tools

`AdminClient` is Kafka's administrative API, but the class itself does not bypass ACLs. Every request is authenticated under the client's principal and checked by the authorizer against the target resources.

Common operations and typically related permissions:

| Admin API / activity | Resource | Typical ACL operation needed |
|---|---|---|
| `createTopics` | Topic or Cluster | `CREATE` on target topic or cluster depending on creation mode |
| `deleteTopics` | Topic | `DELETE` |
| `createPartitions` | Topic | `ALTER` |
| Alter topic config | Topic | `ALTER_CONFIGS` |
| `describeConfigs` | Topic/Broker/Cluster | `DESCRIBE_CONFIGS` |
| `describeCluster` | Cluster | `DESCRIBE` |
| `describeConsumerGroups` | Group | `DESCRIBE` |
| `deleteConsumerGroups` | Group | `DELETE` |
| Adjust committed offsets | Group | `ALTER` |
| Manage ACLs | Cluster | `ALTER` on Cluster (plus matching permissions per API/version) |

This table is a design guide, not a substitute for testing authorization per API/version. One Admin API may touch multiple resources; for example, a topic operation might also require cluster or related resource permissions depending on the request. When encountering `AuthorizationException`, inspect the resource and operation in broker logs to grant the exact missing ACL.

### Creating topics with a provisioning principal

Topic creation is a control-plane operation. If topics are pre-provisioned via CI/CD, producer runtimes do not need `CREATE` permission.

Example principal `User:kafka-provisioner` permitted to create topics prefixed with `orders.`:

```bash
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:kafka-provisioner \
  --operation Create \
  --topic orders. \
  --resource-pattern-type prefixed
```

Once provisioning finishes, runtime services receive only `WRITE` or `READ` on their assigned topics. There is no need to grant `CREATE`, `DELETE`, `ALTER`, or `ALTER_CONFIGS` to runtimes if the application does not perform those tasks.

### Adjusting consumer group offsets

Admin APIs like `alterConsumerGroupOffsets` affect processing progress. The offset-admin principal needs appropriate permission on the group (usually `ALTER`) and permissions to read/inspect related metadata per API. Do not grant this to consumer runtimes simply because consumers commit offsets normally; `READ` on a group serves normal consumption, distinct from `ALTER` to modify offsets externally.

### Calling AdminClient with a provisioning principal

The Java snippet below illustrates a standalone provisioning tool creating a topic using a separately issued administrative credential:

```java
Properties adminProps = new Properties();
adminProps.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
               "broker-1:9093,broker-2:9093");
adminProps.put(CommonClientConfigs.SECURITY_PROTOCOL_CONFIG, "SASL_SSL");
adminProps.put(SaslConfigs.SASL_MECHANISM, "SCRAM-SHA-512");
adminProps.put(SaslConfigs.SASL_JAAS_CONFIG,
               secretProvider.kafkaAdminJaasConfig());

try (Admin admin = Admin.create(adminProps)) {
    NewTopic topic = new NewTopic("orders.events", 6, (short) 3);
    admin.createTopics(List.of(topic)).all().get();
}
```

`secretProvider` is a component supplied by the provisioning tool to retrieve the JAAS config from a secret manager; never hardcode credentials in source code. This tool runs in a pipeline or operational job under principal `kafka-provisioner`, whereas the Order Service runtime uses `orders-writer-prod` with `WRITE` ACL on the topic. Do not put `adminProps` or provisioning secrets into the service's producer/consumer configuration.

In practice, explicitly handle existing topics, timeouts, and `ExecutionException` wrapping `TopicExistsException` or authorization failures. Do not catch and ignore all exceptions, as that can let a pipeline report success even when the topic was not created with the right configuration.

## 8. Configuring clients with runtime principals

Example Java client using SASL/SCRAM over TLS:

```properties
bootstrap.servers=broker-1:9093,broker-2:9093
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-writer-prod" password="${KAFKA_PASSWORD}";
ssl.truststore.location=/etc/kafka/secrets/client.truststore.p12
ssl.truststore.password=${TRUSTSTORE_PASSWORD}
```

This illustrates client properties; how environment variables are substituted depends on the launcher or secret manager. Kafka clients do not natively interpolate `${KAFKA_PASSWORD}` in every execution mode. In production, render JAAS configs from a secret manager or pass via secure secret injection; never commit passwords or truststore passwords into repositories, Docker images, or logs.

Producers and consumers should receive separate principals. For example, producers use `orders-writer-prod`; consumers use `payment-reader-prod`. If a single process both produces and consumes, you can grant both required permission sets to one dedicated service principal while still withholding cluster administrative rights.

### Separating runtime and admin configurations

Example two separate configs:

```text
application-kafka.properties
  username = orders-writer-prod
  password = secret of orders-writer-prod
  permissions = WRITE on orders.events

admin-kafka.properties
  username = kafka-platform-admin
  password = dedicated admin secret
  permissions = administrative operations per runbook
```

Applications should not read `admin-kafka.properties` inside runtime processes. CI/CD tools or operators use administrative credentials through controlled pipelines or secret stores. Do not place admin credentials in shared environment variables injected into every deployment.

## 9. Configuring Spring Boot and Spring Kafka

In Spring Boot, runtime SASL/TLS settings can be placed under consumer/producer properties. Producer example:

```yaml
spring:
  kafka:
    bootstrap-servers: broker-1:9093,broker-2:9093
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-512
      sasl.jaas.config: ${KAFKA_SASL_JAAS_CONFIG}
      ssl.truststore.location: /etc/kafka/secrets/client.truststore.p12
      ssl.truststore.password: ${KAFKA_TRUSTSTORE_PASSWORD}
    producer:
      acks: all
      properties:
        enable.idempotence: true
```

Consumers can use a separate principal by overriding security properties on the consumer factory when producers and consumers require distinct credentials. Do not assume a shared `spring.kafka.properties` block automatically creates two distinct principals; explicitly configure `ProducerFactory` and `ConsumerFactory` or use the separate property namespaces supported by your Spring Boot version.

If a Spring application uses `KafkaAdmin` to auto-create topics at startup, note that topic creation runs under the principal of the Admin client configured for `KafkaAdmin`. If the runtime application only has `WRITE` permission while `KafkaAdmin` attempts to create topics, startup may hit an authorization error. In production, topics are typically provisioned by a separate pipeline and application auto topic creation is disabled or scoped.

## 10. Granting, viewing, and revoking ACLs via CLI

`kafka-acls.sh` is a common tool for managing ACLs. Commands must connect using a principal permitted to administer ACLs. The `admin.properties` file in the examples is a client config containing admin credentials and TLS/SASL settings, not a broker config file.

View ACLs for a topic:

```bash
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --list \
  --topic orders.events
```

View ACLs by principal:

```bash
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --list \
  --principal User:orders-writer-prod
```

Revoke write permission:

```bash
kafka-acls.sh \
  --bootstrap-server broker-1:9093 \
  --command-config admin.properties \
  --remove \
  --allow-principal User:orders-writer-prod \
  --operation Write \
  --topic orders.events
```

When revoking, specify the exact same principal, resource pattern, and operation as when granted. If the ACL was created with `PREFIXED`, specify the same pattern type when removing. Before removing broad ACLs, list and save current state to avoid accidentally revoking another service's access.

## 11. DENY, wildcards, and super users: points of caution

### DENY can override ALLOW permissions

Kafka ACLs support `ALLOW` and `DENY`. A `DENY` ACL matching principal/resource/operation/host can reject requests even when an `ALLOW` ACL exists. Therefore, inspect all ACLs matching a resource rather than stopping at the first `ALLOW` entry.

### Wildcards and broad prefixes

`User:*` principals, broad resource patterns, or generic prefixes like `*` can expose permissions to unintended services. Never use wildcards to quick-fix authorization errors in production. Identify the exact principal, resource, and operation from logs.

### Super user is not a runtime role

Principals in `super.users` bypass ACL checks. Adding an application principal here effectively nullifies topic/group ACL restrictions for that principal. Do not use `super.users` to work around missing permissions; add the smallest required ACL instead.

## 12. Verifying least privilege with negative tests

Do not test only that permitted operations succeed; verify that disallowed operations actually fail. For example, with `orders-writer-prod`:

| Test | Expected result |
|---|---|
| Produce to `orders.events` | Succeeds |
| Produce to `payments.events` | Denied |
| Consume topic `orders.events` | Denied if `READ` not granted |
| Create a new topic | Denied |
| Delete topic `orders.events` | Denied |
| Alter retention config | Denied |
| Alter offsets for group `payment-service-prod` | Denied |

With `payment-reader-prod`:

| Test | Expected result |
|---|---|
| Consume `orders.events` with group `payment-service-prod` | Succeeds |
| Consume `payments.events` | Denied if `READ` not granted |
| Use a group not covered by ACLs | Denied |
| Produce to `orders.events` | Denied |
| Create/delete topics or edit ACLs | Denied |

Negative testing is part of security verification. If out-of-scope operations still succeed, check wildcard ACLs, prefix patterns, `super.users`, `allow.everyone.if.no.acl.found`, principal mappings, and inherited/applicable resource ACLs.

## 13. Distinguishing authentication and authorization errors

| Symptom | Error layer | Investigation path |
|---|---|---|
| SASL authentication failed | Authentication | Username/password, SCRAM mechanism, JAAS config, credential provisioning |
| TLS handshake/certificate error | TLS/authentication | Truststore, certificate chain, hostname verification, client cert if mTLS |
| `TopicAuthorizationException` | Authorization | Topic ACLs and matching `READ`/`WRITE`/`CREATE` operation |
| `GroupAuthorizationException` | Authorization | `GROUP` resource ACLs and actual `group.id` |
| `ClusterAuthorizationException` | Authorization | `CLUSTER` ACLs or cluster-level operations like `IdempotentWrite` |
| `TransactionalIdAuthorizationException` | Authorization | `TRANSACTIONAL_ID` ACLs and actual transactional ID |

Never resolve authorization errors by switching the application to an admin principal. That masks missing permissions and expands the blast radius. Record the denied principal, resource, and operation, then add the exact missing ACL.

## 14. Auditing and permission lifecycle operations

Kafka permissions should be managed like infrastructure code/configuration:

- Store desired ACLs in a repository or reviewed provisioning system.
- Every production ACL change requires approval and an audit trail.
- Track principal, operation, resource, host, actor, and timestamp.
- Use environment-specific credentials and rotate them periodically.
- Revoke credentials/ACLs when services retire or upon security incidents.
- Periodically audit effective permissions to prune stale ACLs and unneeded wildcards.
- Maintain a time-bounded, audited break-glass procedure for cluster emergencies.
- Never log passwords, tokens, or JAAS secrets.

You can use the CLI to export ACL lists and compare them against desired permission manifests. In large clusters, automate provisioning per service identity and environment to avoid inconsistent manual ACLs.

## 15. Lab exercise: separating runtime and admin principals

Run on a Kafka KRaft lab cluster with SASL/SCRAM and `StandardAuthorizer`:

1. Enable `StandardAuthorizer` and configure deny-by-default.
2. Create principals `orders-writer-lab`, `payment-reader-lab`, and `kafka-admin-lab` via your environment's authentication mechanism.
3. Using the admin principal, create topic `orders.events` and group ACLs for `payment-service-lab`.
4. Grant `WRITE` to `orders-writer-lab` on `orders.events`.
5. Grant `READ` to `payment-reader-lab` on `orders.events` and `payment-service-lab`.
6. Use the runtime producer to send events successfully.
7. Try having the runtime producer write to `payments.events`, create a topic, or delete a topic; verify authorization is denied.
8. Use the runtime consumer to read the allowed topic/group, then try another group and another topic; verify they are denied.
9. Use the admin principal to invoke `AdminClient` to create a topic or inspect configs per granted ACLs.
10. Revoke `WRITE` from the writer, attempt sending again, and verify access is revoked.
11. Inspect broker logs and ACL listings to verify principals/resources/operations.

Run this exercise only on a lab cluster. Do not enable an authorizer or modify ACLs on a production cluster without a bootstrap admin principal plan, broker/controller permission testing, and a recovery plan.

## 16. Common misconceptions

- **Assuming `SASL_SSL` automatically grants read/write access:** SASL authenticates and TLS secures connections; ACLs determine resource permissions.
- **Assuming `AdminClient` always has admin permissions:** `AdminClient` uses the configured credential's principal and is still checked by the authorizer.
- **Using admin credentials for producers/consumers:** allows applications to modify or delete resources outside business scope.
- **Granting `ALL` on the cluster to fix a topic error:** overly broad and obscures which operation/resource was actually required.
- **Granting topic `READ` while forgetting `GROUP`:** consumers can read metadata but cannot join or commit in the group.
- **Granting group permissions while forgetting topic:** consumers can join the group but cannot read data.
- **Assuming producers only ever need `WRITE`:** idempotent/transactional producers may need additional cluster or transactional ID ACLs depending on mode/version.
- **Adding runtime principals to `super.users`:** defeats least privilege for those principals.
- **Setting `allow.everyone.if.no.acl.found=true` to avoid errors:** resources without ACLs become open to every user.
- **Running only positive tests:** permitted operations succeeding does not prove out-of-scope operations are blocked.
- **Revoking an ACL without checking prefixes/wildcards:** another broader ACL may still grant access.

Separating administrative permissions from application runtime permissions via dedicated principals and resource/operation ACLs limits the impact of application bugs or credential leaks. Runtimes should only hold permissions to read/write their required topics and groups; provisioning and administration use separate principals controlled via `AdminClient`/CLI and audit workflows. Test both allowed and denied operations to verify that least privilege is genuinely enforced.
