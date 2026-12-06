# Managing ACLs and Quotas via API

Kafka allows administering access permissions and client resource limits through administrative APIs. **ACLs (Access Control Lists)** specify which principals may perform which operations on topics, consumer groups, the cluster, or transactional IDs. **Quotas** limit client data rates or request usage, preventing a single producer or consumer from consuming excessive broker resources.

In Java, these operations are performed via `AdminClient`/`Admin` in the Kafka Admin API. Administrative applications can create, describe, and delete ACLs, and alter and read quotas by user, client ID, or a combination of entity attributes. To use them safely, you must understand resource patterns, permissions, quota scopes, administrative principal privileges, and post-change verification.

## 1. How does the Admin API manage ACLs and quotas?

`AdminClient` is the administrative client that communicates with the Kafka cluster to perform operations such as managing topics, partitions, configs, ACLs, quotas, and consumer groups. The Admin API is not for producing or consuming events; it alters cluster metadata or administrative configurations.

The two API groups in this lesson:

| Group | Main APIs | Purpose |
|---|---|---|
| ACL | `createAcls()`, `describeAcls()`, `deleteAcls()` | Grant, inspect, and revoke access permissions |
| Client quota | `alterClientQuotas()`, `describeClientQuotas()` | Configure, view, and remove limits per client entity |

Admin API calls typically return asynchronous result objects containing `KafkaFuture`. Applications must await or compose futures, enforce timeouts, handle errors, and close the client per lifecycle rules. Avoid calling administrative operations per business request; they belong in provisioning pipelines, operational tools, or dedicated admin services.

## 2. Enabling an authorizer for Kafka to enforce ACLs

Declaring ACLs in a cluster only takes effect when brokers are configured with an appropriate authorizer. For Kafka running KRaft, the commonly used built-in authorizer is `StandardAuthorizer`:

```properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
```

For ZooKeeper-based clusters and older Kafka versions, the authorizer configuration may be `kafka.security.authorizer.AclAuthorizer`. Do not copy authorizer settings across architectures/versions without consulting documentation for your exact version.

Related configurations:

```properties
super.users=User:admin;User:kafka-broker
allow.everyone.if.no.acl.found=false
```

- `super.users` lists principals with administrative privileges that bypass normal ACL checks. Protect these principals strictly.
- `allow.everyone.if.no.acl.found` controls behavior when a resource has no matching ACLs; when set to `false`, access is denied unless a matching allow ACL exists.
- If you enable the authorizer before preparing ACLs and administrative superusers, applications may lose access to the cluster. Configure bootstrap/admin principals before enabling enforcement.

The authorizer also governs administrative APIs. The principal running `AdminClient` must be granted appropriate permissions to create/view/delete ACLs or modify quotas. Do not use superuser credentials in ordinary business applications.

## 3. Components of an ACL

A Kafka ACL pairs a resource pattern with an access control entry:

```text
AclBinding
  ├── ResourcePattern
  │     ├── resourceType
  │     ├── name
  │     └── patternType
  └── AccessControlEntry
        ├── principal
        ├── host
        ├── operation
        └── permissionType
```

| Component | Meaning | Example |
|---|---|---|
| Resource type | Type of protected resource | `TOPIC`, `GROUP`, `CLUSTER`, `TRANSACTIONAL_ID` |
| Resource name | Name of the resource | `orders.events`, `order-handler` |
| Pattern type | How the resource name is matched | `LITERAL`, `PREFIXED` |
| Principal | Client identity after authentication | `User:orders-app` |
| Host | Allowed source address | `*` or an IP address |
| Operation | Controlled operation | `READ`, `WRITE`, `DESCRIBE`, `ALTER` |
| Permission type | Allow or deny | `ALLOW`, `DENY` |

Principals typically take the form `User:<name>` with SASL/SCRAM or appropriate principal mapping. When using TLS client authentication, the principal name depends on the certificate principal builder/mapping. Obtain the actual principal from authentication configuration and broker logs; never assume the principal name always equals the application username.

## 4. Resource patterns: `LITERAL` and `PREFIXED`

ACLs can apply to a specific resource or a group of resources sharing a prefix:

| Pattern | Example | Scope |
|---|---|---|
| `LITERAL` | `orders.events` | Topic named exactly `orders.events` |
| `PREFIXED` | `orders.` | Topics whose names start with `orders.` |

For example, `PREFIXED` can grant access to `orders.created`, `orders.cancelled`, and `orders.retry`. This is convenient when a service owns a topic namespace, but avoid overly broad prefixes like an empty string or `*` unless intended.

When creating ACLs, use `LITERAL` or `PREFIXED`. Pattern filters in query/delete APIs can also use filter types such as `ANY` or `MATCH` depending on the case; those are ways to select target ACLs for operations, not patterns for creating new grants.

## 5. Commonly used operations

Common operations:

| Operation | General meaning |
|---|---|
| `READ` | Read data or use a resource in a context requiring READ |
| `WRITE` | Write data to a resource |
| `CREATE` | Create a resource |
| `DELETE` | Delete a resource |
| `ALTER` | Modify a resource or configuration within supported scope |
| `DESCRIBE` | Read resource metadata |
| `DESCRIBE_CONFIGS` | View resource configurations |
| `ALTER_CONFIGS` | Modify resource configurations |
| `CLUSTER_ACTION` | Internal/cluster actions required by certain features |
| `IDEMPOTENT_WRITE` | Permission needed for some idempotent producer flows when the authorizer checks the cluster resource |
| `ALL` | All applicable operations on that resource |

Valid operations depend on the resource type and Kafka version. Do not grant `ALL` merely to resolve an authorization error without first identifying which API is being rejected.

### Minimum permission examples by workload

| Workload | ACLs typically needed |
|---|---|
| Producer writing a topic | `WRITE` and usually `DESCRIBE` on the topic; `CREATE` only if the app may create topics |
| Consumer reading a topic | `READ` and usually `DESCRIBE` on the topic; `READ` on the consumer group |
| Idempotent producer | Beyond topic permissions, may need `IDEMPOTENT_WRITE` on `CLUSTER` depending on authorizer/version/config |
| Transactional producer | Permissions on topics and `WRITE`/`DESCRIBE` on `TRANSACTIONAL_ID`; cluster permissions for idempotent producer per version |
| Admin managing ACLs | ACL admin permissions on the cluster per authorizer and configured principal |
| Admin altering quotas | Config/quota admin permissions per authorizer and Kafka version |

This is a guideline for classifying permissions, not a fixed ACL set for every cluster. Some APIs check multiple resources in one operation; inspect `AuthorizationException` and broker audit/logs to pinpoint the exact denied resource/operation.

## 6. ALLOW, DENY, and granting principles

An `ALLOW` ACL permits a principal to execute a matching operation on a resource. A `DENY` ACL rejects the operation when principal/host/resource/operation conditions match.

In Kafka's ACL model, a matching `DENY` rule can block access granted by another `ALLOW` rule. Therefore, avoid creating broad `DENY` rules like `User:*` or large prefixes without simulating all affected principals.

Best practices:

- Default deny and grant only required permissions.
- Issue ACLs per dedicated service principal; do not share one user across multiple applications.
- Scope resources to `LITERAL` when only one topic is needed.
- Use `PREFIXED` when a namespace is managed and has a clear owner.
- Restrict hosts by IP/network identity when architecture permits; `*` opens scope to all hosts.
- Do not use `ALL` if only `READ` or `WRITE` is needed.
- Inspect existing ACLs before adding `DENY` rules or performing bulk deletions.

## 7. Creating ACLs via the Kafka Admin API

Example granting `User:orders-app` permission to write to topic `orders.events` from any host:

```java
import java.util.List;
import java.util.Properties;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.common.acl.AclBinding;
import org.apache.kafka.common.acl.AclOperation;
import org.apache.kafka.common.acl.AclPermissionType;
import org.apache.kafka.common.resource.PatternType;
import org.apache.kafka.common.resource.ResourcePattern;
import org.apache.kafka.common.resource.ResourceType;
import org.apache.kafka.common.acl.AccessControlEntry;

Properties props = new Properties();
props.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(AdminClientConfig.CLIENT_ID_CONFIG, "acl-quota-admin");
// Add security.protocol and SASL/TLS properties for your actual cluster.

try (AdminClient admin = AdminClient.create(props)) {
    AclBinding binding = new AclBinding(
            new ResourcePattern(
                    ResourceType.TOPIC,
                    "orders.events",
                    PatternType.LITERAL),
            new AccessControlEntry(
                    "User:orders-app",
                    "*",
                    AclOperation.WRITE,
                    AclPermissionType.ALLOW));

    admin.createAcls(List.of(binding))
            .all()
            .get(10, TimeUnit.SECONDS);
}
```

The snippet uses `LITERAL` and grants only `WRITE` on one topic. If the producer needs topic metadata, consider also granting `DESCRIBE`. `AdminClient` must be created using a principal with ACL administration rights; retrieve credentials and TLS properties from a secure secret/config provider.

### Granting permissions by prefix

Change `PatternType.LITERAL` to `PatternType.PREFIXED` and set the resource name to `orders.` to apply to a topic namespace. Before using a prefix, confirm no out-of-scope topics share the same prefix.

## 8. Reading existing ACLs

To inspect cluster ACLs, use `describeAcls()`:

```java
import java.util.Collection;

import org.apache.kafka.common.acl.AclBinding;
import org.apache.kafka.common.acl.AclBindingFilter;

Collection<AclBinding> bindings = admin
        .describeAcls(AclBindingFilter.ANY)
        .values()
        .get(AclBindingFilter.ANY)
        .get(10, TimeUnit.SECONDS);

for (AclBinding binding : bindings) {
    System.out.println(binding);
}
```

`AclBindingFilter.ANY` queries ACLs the current principal is permitted to view. In large clusters, construct specific filters by resource/principal to reduce returned data. Describe output provides the baseline to verify changes and plan revocations.

Do not write full ACL dumps or sensitive principals to public logs. Such output can expose topic structure, service identities, and system access permissions.

## 9. Deleting ACLs using filters

The ACL deletion API takes a list of `AclBindingFilter` instances. Each filter can match one or more rules; the broader the filter, the higher the risk of unintended deletion.

Example deleting only `WRITE` permission for `User:orders-app` on literal topic `orders.events`:

```java
import org.apache.kafka.common.acl.AclBindingFilter;
import org.apache.kafka.common.acl.AccessControlEntryFilter;
import org.apache.kafka.common.resource.ResourcePatternFilter;

AclBindingFilter filter = new AclBindingFilter(
        new ResourcePatternFilter(
                ResourceType.TOPIC,
                "orders.events",
                PatternType.LITERAL),
        new AccessControlEntryFilter(
                "User:orders-app",
                "*",
                AclOperation.WRITE,
                AclPermissionType.ALLOW));

admin.deleteAcls(List.of(filter))
        .all()
        .get(10, TimeUnit.SECONDS);
```

Before deleting, call `describeAcls()` with the corresponding filter to see exactly which rules will be affected. Do not use `AclBindingFilter.ANY` for deletion in routine operations. After deleting, re-read ACLs and run access checks from the affected principal.

## 10. What is a quota?

Quotas limit client resource consumption so one application cannot unduly impact other workloads. Kafka can enforce quotas by user, client ID, or a combination of entity attributes.

Common quotas:

| Quota key | Unit / meaning |
|---|---|
| `producer_byte_rate` | Producer send data rate in bytes/second |
| `consumer_byte_rate` | Consumer receive data rate in bytes/second |
| `request_percentage` | Percentage of broker request-processing time allocated to the client |

Kafka enforces quotas by throttling/delaying requests when a client exceeds its limit. A quota is not a hard "never exceed a single byte" cap; requests may be accepted and then delayed so the average rate returns to the limit. Clients can observe throttle time in responses and metrics.

Quotas are typically enforced per broker. When a client connects to multiple brokers, total observed throughput depends on broker count, partition distribution, request routing, and per-broker quota enforcement. Do not treat `producer_byte_rate=1 MB/s` as a guaranteed cluster-wide aggregate cap of exactly 1 MB/s across every topology.

## 11. Quota entities: user and client ID

A quota entity can consist of one or more components:

| Entity component | Example | Purpose |
|---|---|---|
| `user` | `orders-app` | Applies to clients authenticated under the same user principal |
| `client-id` | `orders-producer-1` | Applies to clients with the matching `client.id` |
| Combined `user` + `client-id` | user `orders-app`, client ID `orders-producer-1` | Isolates a specific client within a user's scope |

`client.id` is client-supplied metadata; it does not replace authentication principals and is not a secret. If quotas are set only by `client-id` and applications can freely change their `client.id`, the quota is not a security control. Use user identity for trustworthy workload isolation, then add `client-id` if finer granularity is needed.

Quotas can have explicit entity settings and per-entity-type defaults. When managing default quotas, understand how your running Kafka version resolves explicit vs. default entities; do not assume user quotas and client-ID quotas always add or override by a simple rule.

## 12. Modifying quotas with `alterClientQuotas()`

Example setting a producer limit of 1 MiB/s and consumer limit of 2 MiB/s for user `orders-app`:

```java
import java.util.List;
import java.util.Map;

import org.apache.kafka.clients.admin.ClientQuotaAlteration;
import org.apache.kafka.clients.admin.ClientQuotaEntity;

ClientQuotaEntity entity = new ClientQuotaEntity(
        Map.of(ClientQuotaEntity.USER, "orders-app"));

ClientQuotaAlteration alteration = new ClientQuotaAlteration(
        entity,
        List.of(
                new ClientQuotaAlteration.Op("producer_byte_rate", 1_048_576.0),
                new ClientQuotaAlteration.Op("consumer_byte_rate", 2_097_152.0),
                new ClientQuotaAlteration.Op("request_percentage", 25.0)));

admin.alterClientQuotas(List.of(alteration))
        .all()
        .get(10, TimeUnit.SECONDS);
```

`request_percentage=25` represents 25% according to the broker's quota metric, not 25% of host CPU as arbitrarily measured by an application. Supported quota keys and measurement semantics can vary across Kafka versions; verify against your cluster before applying.

### Combined user and client ID quota

```java
ClientQuotaEntity entity = new ClientQuotaEntity(Map.of(
        ClientQuotaEntity.USER, "orders-app",
        ClientQuotaEntity.CLIENT_ID, "orders-producer-1"));
```

Combined entities set specific quotas for one client belonging to a user. Choose stable, unique `client.id` values per workload so metrics and quotas remain manageable.

## 13. Reading configured quotas

Use `describeClientQuotas()` with an entity filter:

```java
import java.util.Map;

import org.apache.kafka.clients.admin.ClientQuotaFilter;
import org.apache.kafka.clients.admin.ClientQuotaFilterComponent;

ClientQuotaFilter filter = ClientQuotaFilter.contains(
        ClientQuotaFilterComponent.ofEntity(
                ClientQuotaEntity.USER, "orders-app"));

Map<ClientQuotaEntity, Map<String, Double>> quotas = admin
        .describeClientQuotas(filter)
        .entities()
        .get(10, TimeUnit.SECONDS);

quotas.forEach((quotaEntity, values) ->
        System.out.println(quotaEntity + " -> " + values));
```

The `contains` filter finds entities containing that user component; returned entities may also contain a client ID if configured as a combination. If you need an exact full-entity match, use the appropriate exact-match filter for your API version and inspect the returned entities.

## 14. Removing a quota

To remove a quota key from an entity, pass `null` for the operation value:

```java
ClientQuotaAlteration removeProducerRate = new ClientQuotaAlteration(
        entity,
        List.of(new ClientQuotaAlteration.Op("producer_byte_rate", null)));

admin.alterClientQuotas(List.of(removeProducerRate))
        .all()
        .get(10, TimeUnit.SECONDS);
```

This removes the `producer_byte_rate` configuration for the specific entity. Afterward, Kafka may apply another matching quota from entity or default configurations. It does not mean the producer becomes exempt from all quotas.

To remove multiple keys, add an `Op(key, null)` for each key. Before removing a quota, read current settings and identify which default quota will take effect afterward.

## 15. `AdminClient` in Spring Boot

In Spring applications, you can expose a shared `AdminClient` bean for administrative services:

```java
import org.apache.kafka.clients.admin.AdminClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaAdmin;

@Configuration
public class KafkaAdminApiConfiguration {

    @Bean(destroyMethod = "close")
    AdminClient kafkaAdminClient(KafkaAdmin kafkaAdmin) {
        return AdminClient.create(kafkaAdmin.getConfigurationProperties());
    }
}
```

This bean uses configuration from `KafkaAdmin`, including bootstrap servers and security properties declared in Spring Boot. Method names and configuration exposure vary by Spring Kafka version; if a project manages multiple clusters or principals, create dedicated `AdminClient` instances per cluster and administrative purpose.

Do not inject a high-privilege `AdminClient` into every business service. Separate a provisioning/admin service with authenticated, audited internal APIs, while producers and consumers receive only their own least-privilege credentials.

## 16. Admin API error handling and timeouts

The Admin API is asynchronous and can encounter errors:

| Error / symptom | Possible cause | Resolution |
|---|---|---|
| `AuthorizationException` | Principal lacks permission for the admin operation or resource | Verify principal, authorizer, and required resource/operation |
| `ClusterAuthorizationException` | Lacks cluster permission for the admin API | Grant minimum required admin rights per authorizer/version; do not escalate to superuser immediately |
| `InvalidRequestException` | Invalid ACL/filter/quota entity or value | Verify resource type, pattern, operation, entity key, and quota key |
| `UnsupportedVersionException` | Broker does not support the requested API version/feature | Use a compatible client or upgrade brokers as planned |
| `TimeoutException` | Broker/coordinator/network did not return in time | Check cluster health and verify state before resending |
| `SaslAuthenticationException` / TLS error | Wrong credentials, mechanism, or certificate | Check security config and secrets/certificates |
| Partial batch success | Batch had multiple ACLs/entities and some failed | Inspect results per filter/entity; do not assume full batch rollback |

With `createAcls`, `deleteAcls`, and `alterClientQuotas`, distinguish timeouts from confirmed failures. If the client times out after the broker already applied the change, resending may produce unexpected outcomes or overwrite newer state. After a timeout, call describe to verify the current state before retrying.

Set future wait timeouts in the application and configure appropriate request timeouts. Do not block event loops or critical request threads for extended periods waiting on Admin API operations.

## 17. Safe ACL/quota change workflow

An operational workflow may include:

1. Identify the owner, principal, resource, and reason for the change.
2. Read current ACLs/quotas with `describeAcls()` or `describeClientQuotas()`.
3. Construct the smallest change meeting requirements; specify literal/prefix, host, operation, and quota entity clearly.
4. Review impact on producers, consumers, transactional producers, and other workloads.
5. Apply first in staging or on a test principal/topic.
6. Call the Admin API and await the result with a timeout.
7. Re-read configurations after the change to verify.
8. Test actual access with the target principal and monitor throttle/authorization errors.
9. Record audit logs: requester, approver, timestamp, before/after diff, and reason.
10. Have a concrete rollback plan; do not delete broad ACLs/quotas without knowing the initial state.

The Admin API does not provide a general-purpose dry-run that simulates every ACL/quota effect. You can build a preview step in tooling by reading current state and computing diffs, but application previews do not replace cluster testing.

## 18. Monitoring quotas and client impact

When quotas are exceeded, brokers may throttle requests rather than rejecting them immediately. Applications should monitor:

- Producer `produce-throttle-time-avg` and `produce-throttle-time-max`.
- Consumer `fetch-throttle-time-avg` and `fetch-throttle-time-max`.
- Request latency, request rate, and throughput per client ID/user.
- Consumer lag and producer delivery latency.
- Broker request queue, network processor, and request handler utilization.
- Differences between quota-constrained clients and unconstrained clients.

Exact metric names depend on Kafka client/broker versions and exporters. Quotas set too low can increase consumer lag or trigger producer delivery timeouts if applications do not factor throttle time into deadlines. Quotas set too high may fail to achieve desired resource isolation.

Tune quotas by measuring baseline and peak loads, then adjusting incrementally. Quotas do not replace capacity planning, partition planning, or application concurrency limits.

## 19. Example policy for an orders system

Suppose a system has:

- Producer `orders-app` writing to `orders.events`.
- Consumer `billing-app` reading `orders.events` in group `billing-workers`.
- Producer `orders-app` using `client.id=orders-producer-1`.

A minimal policy might be:

| Principal | Resource | Operation | Permission |
|---|---|---|---|
| `User:orders-app` | Topic `orders.events` (`LITERAL`) | `WRITE`, `DESCRIBE` | `ALLOW` |
| `User:billing-app` | Topic `orders.events` (`LITERAL`) | `READ`, `DESCRIBE` | `ALLOW` |
| `User:billing-app` | Group `billing-workers` (`LITERAL`) | `READ` | `ALLOW` |

Quotas can be set for user `orders-app` and refined further by client ID `orders-producer-1`, such as `producer_byte_rate` and `request_percentage`. Quota values must be based on required throughput and broker capacity, not chosen arbitrarily.

If `orders-app` uses a transactional producer, add ACLs on the corresponding transactional ID and required cluster permissions per configuration. Do not grant topic read permissions to a producer just because it writes; separate permissions by actual role.

## 20. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Producer gets `TopicAuthorizationException` | Missing `WRITE` or `DESCRIBE` on the topic | Determine the true principal and grant the right topic operations |
| Consumer gets `GroupAuthorizationException` | Missing `READ` on the group or `group.id` does not match ACL | Check `group.id` and `GROUP` ACL resources |
| ACL exists yet client is still denied | Principal mapping/host/resource pattern/operation mismatch or a `DENY` rule | Describe ACLs, inspect broker logs, and verify actual principal |
| Prefix ACL grants broader access than intended | Used `PREFIXED` with a shared namespace | Narrow the prefix or switch to `LITERAL` |
| Deleting ACL breaks another service | Deletion filter matched more bindings than expected | Describe first, use specific filters, and save diff/rollback |
| Admin API hits authorization exception | `AdminClient` uses a principal without admin permissions | Grant minimum admin permissions or use a dedicated admin principal |
| Producer is throttled | Low producer byte rate or request percentage quota | Describe quotas, check client identity, and tune for capacity |
| Client ID quota does not apply | Runtime `client.id` differs from entity value | Verify client ID configuration and quota entity |
| Quota deleted yet client remains throttled | Another specific or default quota is still active | Describe related entities and inspect inherited/applied quotas |
| Admin future times out yet change took effect | Broker finished applying but response was lost | Describe state before retrying |

## 21. Production checklist

**ACLs:**

- Authorizer is enabled and compatible with the Kafka architecture/version.
- Bootstrap/superuser admin principals exist and are protected.
- Application principals are isolated per service.
- Resource type, name, pattern, host, and operation are explicitly specified.
- Use `LITERAL` by default; use `PREFIXED` only for managed namespaces.
- Check both `DENY` and `ALLOW` rules before making changes.
- Producers, consumers, groups, and transactional IDs have least-privilege permissions.
- Admin API principal has administrative rights without being shared with regular workloads.

**Quotas:**

- Select entities by user, client ID, or intentional combination.
- Use bytes/sec and request percentage units with accurate semantics.
- Verify quota keys are supported by the broker version.
- Measure baseline and peak traffic before setting limits.
- Monitor throttle time, request latency, throughput, and consumer lag.
- Check both specific and default quotas after alterations/removals.

**Admin API operations:**

- Set timeouts on `AdminClient` futures.
- Handle results per ACL/entity when batches have partial failures.
- After timeouts, describe to verify before retrying.
- Write audit logs and save before/after diffs.
- Have rollback plans and test in staging.
- Close `AdminClient` according to application lifecycle.

## 22. Key takeaways

ACLs define which principal may perform which operation on which resource. A binding combines a resource pattern (`TOPIC`, `GROUP`, `CLUSTER`, `TRANSACTIONAL_ID`, ...), principal, host, operation, and `ALLOW`/`DENY` permission. `LITERAL` restricts to an exact resource name; `PREFIXED` applies to a namespace. Grant least privilege and inspect both `DENY` and `ALLOW` rules before making changes.

Quotas limit producer byte rate, consumer byte rate, or request percentage per user/client ID entity. When exceeded, brokers typically throttle requests to regulate rate; quotas are not cluster-wide aggregate throughput guarantees. Use `AdminClient` to create/view/delete ACLs and alter/view quotas, always set timeouts, verify state afterward, and keep audit trails. Managing ACLs and quotas through a controlled workflow protects the cluster and fairly shares resources across workloads.
