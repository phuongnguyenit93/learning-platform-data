# ACLs by Topic, Group, Cluster, and `transactional.id`

A Kafka ACL (Access Control List) specifies which principal is allowed to perform which operation on which resource and from which host. Once a client authenticates via TLS or SASL, the broker uses ACLs to decide whether the client may read a topic, write to a topic, join a consumer group, administer the cluster, or use a specific `transactional.id`.

ACLs must be granted on the exact resources Kafka checks. A typical consumer needs `Read` on the topic and `Read` on the group; a producer needs `Write` on the topic; a transactional producer needs `Write` on `TransactionalId` as well; an idempotent producer without a transaction ID needs `IdempotentWrite` on the `Cluster` resource. Granting `All` on the cluster to an application just to fix an authorization error over-exposes privileges and breaks security boundaries.

## 1. Authentication and Authorization Are Two Separate Steps

Kafka protects connections with two layers:

1. **Authentication:** determines who the client is. For instance, SASL/SCRAM authenticates username/password, SASL/OAUTHBEARER uses tokens, and SSL client authentication uses certificates.
2. **Authorization:** checks whether the authenticated principal is permitted to execute an operation on a resource. ACLs are Kafka's standard authorization mechanism.

For example, a client connects via SASL/SCRAM successfully using username `orders-reader`. The broker may create principal `User:orders-reader`. That principal is still denied from reading a topic if no matching ACL exists.

```mermaid
flowchart TD
    A[Kafka client] --> B[TLS / SASL authentication]
    B --> C[KafkaPrincipal]
    C --> D[Authorizer checks ACL]
    D -->|Allow| E[Execute Kafka API]
    D -->|Deny| F[Authorization exception]
```

Authentication does not grant data access. Conversely, ACLs do not replace TLS/SASL: ACLs neither encrypt traffic nor prove the client's identity.

## 2. What Components Make Up an ACL?

An ACL can be understood through its components:

| Component | Meaning | Examples |
|---|---|---|
| Principal | Authenticated identity | `User:orders-reader` |
| Permission type | Allow or deny | `ALLOW`, `DENY` |
| Operation | Action being checked | `Read`, `Write`, `Alter` |
| Resource type | Type of protected object | `Topic`, `Group`, `Cluster`, `TransactionalId` |
| Resource name/pattern | Name or matching rule for the resource | `orders.events`, `orders-`, `*` |
| Pattern type | How the name is matched | `LITERAL`, `PREFIXED` |
| Host | Source address to which the ACL applies | `*`, `198.51.100.20` |

Interpretation example: `User:orders-reader` is granted `ALLOW Read` on topic `orders.events` from any host. Another ACL can allow this principal `Read` on group `orders-reader-v1` so the consumer can join the group and store progress.

The principal must match the identity seen by the broker after mapping. With SASL/SCRAM, the principal typically includes the username. With SSL, the default principal may be the certificate's distinguished name; `ssl.principal.mapping.rules` can shorten or normalize it. When using Kerberos, `sasl.kerberos.principal.to.local.rules` can transform the principal. Therefore, check the actual principal in broker logs before creating ACLs.

`User` in `User:orders-reader` is case-sensitive. `User:Orders-Reader` is a different principal from `User:orders-reader`.

## 3. Main Resources in Kafka ACLs

| Resource | Protects | Example resource name |
|---|---|---|
| `Topic` | Data and operations on topics/partitions | `orders.events` |
| `Group` | Consumer groups, group membership, and related offsets | `orders-reader-v1` |
| `Cluster` | Cluster-wide operations | Single cluster resource, specified via `--cluster` |
| `TransactionalId` | Producer transactions and transaction coordinator | `orders-tx-instance-1` |

Kafka also has resources such as `DelegationToken` and `User` for token features. This lesson focuses on the four resources routinely used in producer/consumer applications and cluster administration.

### `Topic`

Topic ACLs control reading, writing, creating, deleting, modifying configuration, and describing topics. ACLs apply to the topic resource and do not automatically grant permissions on a consumer group or transactional ID sharing the same name.

### `Group`

Group ACLs control joining/heartbeating/leaving a group, committing/fetching offsets, and describing/deleting groups. A consumer permitted to read a topic can still fail when joining a group or committing offsets if it lacks group permissions.

### `Cluster`

Cluster ACLs govern operations affecting the whole cluster, such as managing ACLs, cluster-scoped topic creation, viewing cluster metadata, modifying broker configs, or internal API operations. This resource has wide scope; grant only required permissions to admins/operators or dedicated services.

### `TransactionalId`

TransactionalId ACLs control producers using a `transactional.id` to initialize and complete transactions. This name is independent of topics and consumer groups. Two applications sharing a topic with different transactional IDs still need separate ACLs for their respective transactional IDs.

## 4. Which Operations Are Commonly Used on Each Resource?

The table below summarizes common operations in Kafka 4.4. Certain admin APIs or newer features may introduce additional authorization checks; when granting permissions for a specific tool, consult the API protocol and documentation for that exact version.

| Resource | Common operations | Purpose |
|---|---|---|
| `Topic` | `Read` | Fetch records from a topic |
| `Topic` | `Write` | Produce records to a topic |
| `Topic` | `Create` | Create topics when API permits topic-level ACL checks |
| `Topic` | `Delete` | Delete a topic or delete records per corresponding API |
| `Topic` | `Alter` | Modify partitions or certain topic properties |
| `Topic` | `Describe` | Read topic metadata; also implied by certain other operations |
| `Topic` | `DescribeConfigs`, `AlterConfigs` | View or modify topic configuration |
| `Group` | `Read` | Join, heartbeat, leave group, and offset operations needing group read access |
| `Group` | `Describe` | Describe consumer groups or fetch offsets per API |
| `Group` | `Delete` | Delete groups or delete offsets per API |
| `Cluster` | `Create` | Certain cluster-scoped topic creation operations |
| `Cluster` | `Alter` | Alter cluster or manage ACLs |
| `Cluster` | `Describe` | Describe cluster and certain listing operations |
| `Cluster` | `ClusterAction` | Cluster/internal action APIs; typically for brokers or operators |
| `Cluster` | `IdempotentWrite` | Permit idempotent producers without a transactional ID |
| `Cluster` | `DescribeConfigs`, `AlterConfigs` | View or modify broker/cluster configurations |
| `TransactionalId` | `Write` | Initialize, add partitions to transaction, commit/abort transaction |
| `TransactionalId` | `Describe` | Locate transaction coordinator or describe transactions |

Kafka has operation implications. An `ALLOW Read` ACL also permits `Describe`; `ALLOW Write`, `Delete`, and `Alter` also implicitly permit `Describe`; `ALLOW AlterConfigs` implicitly permits `DescribeConfigs`. This does not mean every operation implies others. For example, `Write` on a topic does not grant `Write` on a transactional ID or `IdempotentWrite` on the cluster.

## 5. Allow, Deny, and Default-Deny Rules

When the authorizer is enabled:

- If a matching `ALLOW` ACL exists and no matching `DENY` ACL exists, the operation is allowed.
- If a matching `DENY` ACL exists, the operation is denied even if another `ALLOW` ACL also matches.
- If no matching ACL exists, access is denied by default.
- Principals listed in `super.users` bypass ACL checks; this is a special privilege that must be strictly protected.

Do not set `allow.everyone.if.no.acl.found=true` in normal production. This option lets any principal access any resource without ACLs; a newly created topic before ACLs are applied becomes open. It is suitable only for controlled migration phases or test environments.

If no authorizer is configured, authentication can still occur, but the broker does not enforce ACL authorization; do not assume enabling SASL or TLS automatically enables authorization.

## 6. Literal, Wildcard, and Prefixed Resource Patterns

Kafka supports several pattern types for managing ACLs:

| Pattern | Example | Scope |
|---|---|---|
| `LITERAL` | `orders.events` | Only the resource named exactly `orders.events` |
| `LITERAL` with name `*` | `*` | All resources of that type, e.g., all topics when resource type is `Topic` |
| `PREFIXED` | `orders.` | All resources of that type starting with `orders.` |

Example granting write permission to all topics prefixed with `orders.`:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-service \
  --operation Write \
  --topic orders. \
  --resource-pattern-type prefixed
```

Prefix ACLs avoid creating a separate ACL for each new topic, but they also automatically grant access to future topics sharing that prefix. Choose clear namespaces such as `team-a.orders.`; avoid generic prefixes like `app.` if multiple teams can create topics under them.

The `*` wildcard is very broad. Do not grant `--topic '*' --operation Write` to a business producer unless it genuinely needs to write to every topic in the cluster.

## 7. Configuring `StandardAuthorizer` on KRaft

For KRaft, Kafka provides `org.apache.kafka.metadata.authorizer.StandardAuthorizer`. Authorizer configuration must be applied consistently across relevant nodes (brokers, controllers, or combined broker/controller nodes) per cluster topology.

Example in `server.properties`:

```properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer

# Separated by semicolons.
# List only genuinely required admin/break-glass principals.
super.users=User:kafka-admin;User:kafka-ops

# Keep default deny when a resource has no ACLs.
allow.everyone.if.no.acl.found=false
```

`StandardAuthorizer` ACLs are stored in the KRaft metadata log. When managing ACLs, use Kafka tools compatible with the cluster to create/delete/list rules. Never edit the metadata log directly.

If customizing `principal.builder.class` in KRaft, the principal builder must support serializing/deserializing principals via `KafkaPrincipalSerde`, because brokers forward certain admin requests to controllers along with the client's principal. Otherwise, administrative requests can fail even when client authentication succeeds.

### `super.users` Is a Break-Glass Privilege

`super.users` is not a list of application users. Principals in this list bypass ACL checks. Keep the list small, protect corresponding credentials/certificates, audit its usage, and maintain credential rotation procedures. The delimiter is `;` because SSL principal names can contain commas.

## 8. Configuring Authentication for ACL Admin Commands

`kafka-acls.sh` must connect to the cluster. If the listener requires SASL/SSL, pass a client config file via `--command-config`.

Example `admin.properties` (replace placeholders with secrets from a secret manager):

```properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="kafka-admin" password="<secret-from-secret-manager>";
ssl.truststore.location=/etc/kafka/secrets/admin.truststore.jks
ssl.truststore.password=<truststore-password>
```

Never commit real passwords to Git or record secrets in shell history. In mTLS environments, configure appropriate truststores/keystores and principal mapping instead of SASL/SCRAM.

To create or delete ACLs, the principal running the command needs ACL admin permissions on the `Cluster` resource (typically `Alter`); to list ACLs, it needs `Describe` on `Cluster` or membership in `super.users`. Do not use ordinary application principals as ACL administration accounts.

## 9. Minimal ACLs for a Consumer Reading Topics and Using a Group

A traditional consumer group needs two independent permissions:

1. `Read` on each fetched topic.
2. `Read` on the group ID used to join the group, heartbeat, and commit offsets.

Example allowing principal `User:orders-reader` to read `orders.events` with group `orders-reader-v1`:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-reader \
  --operation Read \
  --topic orders.events

kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-reader \
  --operation Read \
  --group orders-reader-v1
```

If a consumer needs to read multiple topics, grant `Read` per topic or on a narrow managed prefix. Do not grant `Read` on all topics just so the consumer can read out-of-scope new topics.

Group IDs are also protected resources. Two consumers with the same principal using different group IDs can get different authorization results.

## 10. Minimal ACLs for a Producer Writing to a Topic

A typical producer needs `Write` on the target topic:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-writer \
  --operation Write \
  --topic orders.events
```

`Write` already implies `Describe` via operation implication. If topics are pre-provisioned by platform/admin, the producer does not need `Create` permission just to send records.

The Kafka CLI offers convenience option `--producer`, but that option grants `Write`, `Describe`, and `Create` on the topic. For least privilege, consider using `--operation Write` explicitly so you do not grant topic creation permission unnecessarily.

If auto topic creation is enabled, the broker may check `Create` on `Cluster` or fall back to `Create` on `Topic` depending on the request/config. In production, pre-provision topics via IaC/Admin workflows and disable auto-create unless needed.

## 11. Idempotent Producers and Cluster Permissions

An idempotent producer without a `transactional.id` needs `IdempotentWrite` on the `Cluster` resource in addition to `Write` on the target topic.

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-writer \
  --operation IdempotentWrite \
  --cluster
```

`IdempotentWrite` on `Cluster` is not permission to write to every topic. It permits the producer to use the idempotent protocol; `Write` on each individual topic still decides where the producer may write data.

If a producer uses a properly authorized `transactional.id`, Kafka enables idempotence automatically under transactional producer semantics. In that case, grant `Write` on the specific transactional ID and `Write` on topics; do not grant broader cluster-wide `IdempotentWrite` unnecessarily.

## 12. ACLs for Transactional Producers

A transactional producer needs permissions on both `TransactionalId` and the topics it writes to.

For example, application `orders-service` uses transactional ID `orders-tx-instance-1` and writes to `orders.events`:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-service \
  --operation Write \
  --transactional-id orders-tx-instance-1

kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-service \
  --operation Write \
  --topic orders.events
```

`Write` on `TransactionalId` allows the producer to execute transaction operations such as initializing the producer ID, adding partitions to transactions, and ending transactions. `Write` also implies `Describe`, which is required for certain transaction coordinator lookup steps.

### Prefixed Transactional IDs

If each instance has its own transactional ID, you can grant ACLs by prefix:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-service \
  --operation Write \
  --transactional-id orders-tx- \
  --resource-pattern-type prefixed
```

For example, IDs `orders-tx-pod-0` and `orders-tx-pod-1` both match the `orders-tx-` prefix. The prefix must be specific to the application; avoid granting `--transactional-id '*'` to shared principals.

Do not configure multiple active producers to share the same transactional ID merely because they belong to one service. Kafka uses the transactional ID to identify and fence older producer instances; each logical producer needs a stable, non-conflicting ID matching your deployment strategy.

## 13. Transactional Producers Sending Consumer Offsets in a Transaction

A consume-process-produce workflow can send output records and input offsets inside the same Kafka transaction via `sendOffsetsToTransaction()`. Beyond reading the source topic, consumer group, and writing to the target topic, the principal also needs:

- `Write` on `TransactionalId`.
- `Write` on output topics.
- `Read` on the group whose offsets are included in the transaction.
- `Read` on source topics as required for fetching/transactional offset commits.

Example ACLs for a service reading `orders.in`, writing `orders.out`, and committing offsets to group `orders-transformer-v1`:

```bash
# Read source topic
kafka-acls.sh --bootstrap-server kafka-1:9092 --command-config admin.properties \
  --add --allow-principal User:orders-transformer \
  --operation Read --topic orders.in

# Write output topic
kafka-acls.sh --bootstrap-server kafka-1:9092 --command-config admin.properties \
  --add --allow-principal User:orders-transformer \
  --operation Write --topic orders.out

# Read/commit group progress
kafka-acls.sh --bootstrap-server kafka-1:9092 --command-config admin.properties \
  --add --allow-principal User:orders-transformer \
  --operation Read --group orders-transformer-v1

# Use transaction ID
kafka-acls.sh --bootstrap-server kafka-1:9092 --command-config admin.properties \
  --add --allow-principal User:orders-transformer \
  --operation Write --transactional-id orders-transformer-tx-
```

These commands illustrate the primary permissions. A real application may need extra permissions depending on APIs, internal topics, `AdminClient`, and resource creation behavior. Use broker authorization logs to pinpoint the exact denied resource/operation, then grant only the missing permission.

## 14. ACLs for Cluster and Administrators

Cluster ACLs protect cluster-wide operations. For example:

```bash
# Allow platform principal to create topics cluster-wide
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add --allow-principal User:topic-provisioner \
  --operation Create --cluster

# Allow operator to describe the cluster
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add --allow-principal User:kafka-observer \
  --operation Describe --cluster
```

Operations such as `Alter`, `AlterConfigs`, or `ClusterAction` permit sweeping modifications or actions. Never grant these permissions to producers/consumers just because an application encountered topic read/write errors.

Specifically, creating/deleting ACLs is checked on `Cluster`: `Alter` Cluster for creating/deleting ACLs; `Describe` Cluster for listing ACLs. Therefore, the account running `kafka-acls.sh --add` or `--remove` needs ACL admin permissions, not `Write` on business topics.

## 15. Reference Permission Matrix by Role

| Role | `Topic` | `Group` | `Cluster` | `TransactionalId` |
|---|---|---|---|---|
| Regular consumer | `Read` on source topics | `Read` on group | No cluster-wide permissions needed | Not needed |
| Regular producer | `Write` on target topics | Not needed | Not needed unless using idempotence requiring separate ACL | Not needed |
| Idempotent producer without transaction ID | `Write` on target topics | Not needed | `IdempotentWrite` | Not needed |
| Transactional producer | `Write` on target topics | `Read` if sending consumer offsets in transaction | Do not grant cluster-wide `IdempotentWrite` when using transactional ID properly | `Write` on application ID/prefix |
| Kafka Streams EOS application | `Read` source, `Write` output and internal topics per topology | `Read` on `application.id`/group | May need internal topic creation permission if broker auto-creates | `Write` on transactional ID/prefix used by Streams |
| Kafka Connect source connector | `Write` on target topics and topic creation if connector/worker requires it | Group may not be used for connector source offsets | Worker may need separate admin/internal resource permissions | Needed only if connector producer uses transaction ID |
| Kafka Connect sink connector | `Read` on source topics | `Read` on connector's group ID | Usually not needed | Not needed |
| ACL administrator | Per topic admin tasks | Per group tasks | `Alter` to manage ACLs, `Describe` to list ACLs | Per transaction admin |

This table is directional. Kafka Streams and Kafka Connect also use internal topics, application/connector group IDs, Config/Offset/Status topics, and Admin APIs. Grant ACLs based on the exact topology and worker configuration rather than role names alone.

## 16. Viewing Active ACLs for a Resource

List ACLs on a topic:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --list --topic orders.events
```

This command lists ACLs matching the exact pattern specified; it may omit wildcard or prefix ACLs affecting the topic. To view all ACLs matching the topic:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --list --topic orders.events \
  --resource-pattern-type match
```

List ACLs by principal:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --list --principal User:orders-reader
```

`match` is helpful when investigating effective permissions across literal, wildcard, and prefixed patterns. When using `--remove` with pattern type `match`, check carefully because it can delete more ACLs than intended.

## 17. Removing ACLs Safely

Example removing specifically `Write` for `User:orders-writer` on topic `orders.events`:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --remove \
  --allow-principal User:orders-writer \
  --operation Write \
  --topic orders.events \
  --resource-pattern-type literal
```

After removal, run `--list` with `--resource-pattern-type match` to confirm no other wildcard/prefix ACL still grants equivalent permission. Deleting a literal ACL does not guarantee the principal lost access if a prefix or wildcard ACL still permits it.

You cannot remove `super.users` with `kafka-acls.sh`; `super.users` is a broker configuration. Changing that list requires an appropriate configuration change and restart/rollout workflow.

## 18. Deny ACLs and Pattern Conflicts

You can use `--deny-principal` or `--deny-host` to reject a principal/host while a broader rule permits access. For example, allow all users to read a topic while denying one specific principal:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal 'User:*' --allow-host '*' \
  --deny-principal User:temporary-user --deny-host '*' \
  --operation Read --topic public.events
```

Deny ACLs can create hard-to-diagnose situations when a prefix ACL allows while a literal ACL denies. In production, prefer a default-deny model and create only needed allow ACLs. Use deny only for explicit requirements, documenting the reason, owner, and removal deadline.

`--allow-host` and `--deny-host` accept IP addresses, not hostnames. When applications run behind NAT, proxies, or container networks, verify the actual source address seen by the broker.

## 19. Troubleshooting Common Authorization Errors

| Error | Typically involved resource | What to check |
|---|---|---|
| `TOPIC_AUTHORIZATION_FAILED` | `Topic` | Does the principal have `Read`/`Write` on the right topic? Are there wildcard/prefix denies? |
| `GROUP_AUTHORIZATION_FAILED` | `Group` | Does the runtime group ID match the ACL? Does the consumer have `Read` on the group? |
| `CLUSTER_AUTHORIZATION_FAILED` | `Cluster` | Does the Admin API require `Create`, `Alter`, `Describe`, `ClusterAction`, or another operation on `Cluster`? |
| `TRANSACTIONAL_ID_AUTHORIZATION_FAILED` | `TransactionalId` | Does runtime `transactional.id` match a literal/prefix ACL with `Write`? |
| Error during `sendOffsetsToTransaction()` | `Group`, `Topic`, `TransactionalId` | Check `Write` on `TransactionalId`, `Read` on `Group`, `Read` on source topic, and related topic permissions |
| Cannot list ACLs | `Cluster` | Does the admin principal have `Describe` on `Cluster` or membership in `super.users`? |
| Cannot create/delete ACLs | `Cluster` | Does the admin principal have `Alter` on `Cluster`? |
| Principal does not match ACL despite correct username | Principal mapping | Check SASL username, SSL DN, `ssl.principal.mapping.rules`, or Kerberos mapping |

Diagnostic workflow:

1. Retrieve the effective principal from broker logs or authenticated connection details.
2. Note the operation, resource type, and resource name in the authorization failure log.
3. List ACLs for the resource using `--resource-pattern-type match`.
4. Inspect literal, wildcard, prefixed patterns, and deny ACLs.
5. Confirm runtime `group.id`, topic name, and `transactional.id` match the ACLs.
6. Grant only the missing operation on the exact resource; never grant `All` as a quick test.
7. Retest using the application's actual principal.

## 20. Least-Privilege Principles for Production

- Each application/service should have its own principal; never share credentials across producers, consumers, and admins.
- Use `LITERAL` ACLs for topics/groups/transactional IDs when resource lists are stable.
- Use `PREFIXED` patterns only when namespaces are governed and prefix scope is narrow.
- Never grant `*` wildcards or `All` to business principals.
- Producers need only `Write` on output topics; consumers need only `Read` on input topics and `Read` on their own groups.
- Do not grant topic `Create` to producers if the platform provisions topics.
- Do not grant `Alter`/`ClusterAction` to ordinary applications.
- Idempotent producers without a transaction ID need `IdempotentWrite` on `Cluster`; transactional producers need `Write` on the matching `TransactionalId`.
- Separate ACLs across source topics, output topics, internal topics, and DLQs.
- Keep `allow.everyone.if.no.acl.found=false` and limit `super.users`.
- Audit ACL changes, principal mappings, hosts, and patterns; maintain a revocation process when services are decommissioned.
- Retest ACLs after renaming topics, group IDs, transactional IDs, or deploying additional instances.

## 21. Key Takeaways

Kafka ACLs are rules binding principal, operation, resource pattern, permission, and host. `Topic` protects data; `Group` protects membership/offsets; `Cluster` protects cluster-wide operations and ACL administration; `TransactionalId` protects producer transactions. Consumers need `Read` on topics and groups; producers need `Write` on topics; idempotent producers without transaction IDs need `IdempotentWrite` on `Cluster`; transactional producers need `Write` on their transactional ID and target topics.

On KRaft, use `StandardAuthorizer` and manage ACLs through `kafka-acls.sh` or `AdminClient`. By default, having no matching ACL denies access; `super.users` bypass ACLs and must be kept tiny. Literal, wildcard, and prefixed patterns differ in scope; when investigating, list matching ACLs rather than only literal ones. Grant least-privilege permissions, verify the effective principal, and never use `All` to silence authorization errors.

## References

- [Apache Kafka 4.4 – Authorization and ACLs](https://kafka.apache.org/44/security/authorization-and-acls/)
- [Apache Kafka 4.4 – Security Model](https://kafka.apache.org/44/security/security-model/)
- [Apache Kafka 4.4 – AclOperation Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/common/acl/AclOperation.html)
- [Apache Kafka 4.4 – ResourceType Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/common/resource/ResourceType.html)
- [Apache Kafka – KIP-11: Authorization Interface](https://cwiki.apache.org/confluence/display/KAFKA/KIP-11+-+Authorization+Interface)
- [Apache Kafka – KIP-290: Support for prefixed ACLs](https://cwiki.apache.org/confluence/display/KAFKA/KIP-290%3A+Support+for+Prefixed+ACLs)
