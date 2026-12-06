# Quotas to Isolate Tenants and Reduce the Impact of Overloaded Clients

## Objectives

In a shared Kafka cluster, multiple applications and tenants can produce, consume, or send requests to brokers concurrently. A buggy client stuck in a tight retry loop, a producer suddenly accelerating, or a consumer reading historical data too fast can consume heavy network, request handler, disk I/O, and replication bandwidth. Consequently, other clients suffer higher latency even when behaving normally.

Kafka **quotas** limit the usage rate of certain resources per user, client ID, or user/client ID pair. When a client exceeds its quota, the broker throttles requests to bring the rate back within allowed bounds. Quotas help limit the blast radius and allocate resources more fairly; they do not replace authentication, ACLs, capacity planning, or application backpressure mechanisms.

After this lesson, you can:

- Explain producer byte quotas, consumer byte quotas, and request percentage quotas.
- Distinguish user principals, `client.id`, and business-layer tenant IDs.
- Design quotas per tenant and workload.
- Create, describe, modify, and delete quotas using `kafka-configs.sh`.
- Understand quota precedence across default, user, client ID, and user/client ID pairs.
- Read throttle times and recognize when a client is being throttled by brokers.
- Use quotas to protect the cluster from overloaded clients.
- Combine quotas with ACLs, retries, timeouts, monitoring, and capacity planning.
- Test quotas and troubleshoot situations where a tenant is throttled unexpectedly.

## 1. Why Does Kafka Need Quotas?

Kafka is a multi-tenant system in many environments: multiple teams share brokers, multiple microservices share a topic cluster, or multiple customers use one streaming platform. Without limits, one client can generate load disproportionate to its permitted share of resources.

Common scenarios:

- A producer hits a retry loop and sends massive bursts of requests.
- A batch job runs off-schedule, pushing data faster than brokers or downstream can handle.
- A new consumer group starts up and reads history at high speed, competing for bandwidth with realtime workloads.
- One tenant sends huge messages or experiences a sudden throughput spike.
- A client calls metadata/APIs continuously, saturating request handlers despite low byte rates.
- Multiple applications run on the same cluster without clear resource limits.

Quotas provide a broker-side guardrail to limit the impact of such clients. For example, Tenant A is permitted to produce 5 MiB/s and consume 10 MiB/s; Tenant B has its own quota. When Tenant A exceeds its limit, the broker delays responses to Tenant A by a throttle time rather than letting A consume resources without bound.

### 1.1. Quotas Are Throttling Controls, Not Hard Limits on All Resources

Kafka quotas primarily throttle produce rates, consume rates, and request-processing time usage. They do not directly restrict:

- Number of topics or partitions a tenant can create.
- Maximum storage capacity per tenant.
- Maximum size of a single record/message.
- Number of consumer threads or requests in application thread pools.
- Number of TCP connections or business API calls to systems outside Kafka.
- Permission to read/write topics.

Those requirements need additional controls such as ACLs, topic policies, `max.message.bytes`, retention, partition planning, network policies, and application/API gateway limits.

## 2. Primary Quota Types

Kafka provides three commonly used client quota types:

| Quota | Config key | Unit | Effect |
|---|---|---|---|
| Producer byte rate | `producer_byte_rate` | bytes/second | Limits the rate at which clients write data to the broker |
| Consumer byte rate | `consumer_byte_rate` | bytes/second | Limits the rate at which clients read data from the broker |
| Request percentage | `request_percentage` | Percentage of request-processing time | Limits the share of request-processing capacity a client group may use |

### 2.1. `producer_byte_rate`

Limits the produce rate of the corresponding client group. When a producer sends faster than its quota, the broker applies throttling to slow down requests. This is well suited for limiting ingestion rate per tenant or per producer workload.

Example for a 5 MiB/s quota:

\[
5 \times 1024 \times 1024 = 5,242,880\text{ bytes/second}
\]

The configured value is in bytes/second, not MiB/second. Standardize units when calculating and documenting quotas.

### 2.2. `consumer_byte_rate`

Limits the data fetch rate of a client group. It is useful when a consumer group runs batch replay or projection bootstrapping and risks competing for bandwidth with realtime consumers.

For example, realtime consumers get 20 MiB/s while backfill consumers get 4 MiB/s. When backfill exceeds its limit, brokers throttle fetch requests to reduce impact on other workloads.

### 2.3. `request_percentage`

This quota limits the percentage of request-processing time a client group can consume on a broker. It is helpful when clients send many small requests or continuous metadata requests: byte rates may be low, yet request handlers still get saturated.

For example, `request_percentage=25` grants the quota group a request-processing budget equivalent to 25% under the broker's quota window measurement. This is not a machine-wide 25% CPU cap; the broker measures request-processing time across Kafka's threads/mechanisms.

Do not use request percentage as a substitute for byte quotas. High-throughput large-payload producers and high-rate small-request workloads stress brokers differently; combining both quota types may be necessary.

## 3. Who Are Quotas Applied To?

Kafka groups requests by identifiers received by the broker:

- **User/principal:** authenticated identity of the connection, e.g., `tenant-a`, `service-orders`.
- **`client.id`:** value sent by the Kafka client, e.g., `orders-writer`, `billing-reader`.
- **User + `client.id`:** combines principal and client ID to scope a quota to a specific workload of one user.
- **Default entity:** default quota applied to users/clients lacking a more specific quota.

Kafka does not inspect `tenantId` inside JSON payloads, Kafka keys, or message headers to apply quotas. For per-tenant quotas, map tenants onto authenticated principals or client IDs using a governed naming convention.

Client quotas are also not bound directly to a specific topic. A user/client ID can send to or read from multiple topics; the quota applies to that entity's requests on the broker. If you need per-tenant isolation by topic, combine ACLs, topic design, and quota identities rather than expecting `producer_byte_rate` to partition budgets by topic automatically.

### 3.1. User Principal

The user principal comes from Kafka authentication, typically `SASL/SCRAM`, `SASL/OAUTHBEARER`, or mTLS with proper principal mapping. For unauthenticated connections, brokers may group clients under a shared principal such as `ANONYMOUS` or a name configured by `PrincipalBuilder`, preventing per-user quotas from distinguishing tenants.

For reliable quota isolation, issue separate principals per tenant or workload and use ACLs to restrict access. Quotas do not grant topic permissions; they only throttle resource usage.

### 3.2. Client ID

`client.id` is a label sent by the client in requests. It helps observe and group quotas by application/workload. For example:

```properties
client.id=tenant-a-orders-writer
```

`client.id` should be set explicitly instead of relying on auto-generated values like `producer-1` or `consumer-1`. If instances of the same workload use different client IDs, client-ID quotas may split into unintended groups.

`client.id` is not a security identity: a client can self-declare another value. Never rely solely on `client.id` as a trust boundary among untrusted tenants. For genuine multi-tenant isolation, prefer authenticated-principal quotas and ACLs.

### 3.3. Quotas by User and Client ID

You can set a quota for a user/client ID pair to isolate workloads belonging to the same principal:

```text
user = tenant-a
client.id = orders-backfill
```

Tenant A can have separate quotas for its realtime producer, analytics consumer, and backfill job. This keeps a batch workload from exhausting the budget of a realtime workload when quota entities are designed properly.

## 4. Quota Precedence and Budget Calculation

Kafka supports quotas at multiple entity levels. For each request, the broker chooses the most specific matching quota by principal and client ID. The full precedence order is:

| Order | Matching entity | Scope |
|---:|---|---|
| 1 | Specific user + specific client ID | One workload of one principal |
| 2 | Specific user + default client ID | All client IDs for that principal, unless overridden by a specific pair |
| 3 | Specific user | All client IDs for that principal, unless overridden by a specific pair/default-client |
| 4 | Default user + specific client ID | That client ID across any user, unless overridden more specifically |
| 5 | Default user + default client ID | All users and client IDs without more specific overrides |
| 6 | Default user | All users, unless overridden at higher precedence |
| 7 | Specific client ID | That client ID when no higher-precedence user/default-user match applies |
| 8 | Default client ID | All client IDs when no higher-precedence match applies |

Do not add quotas in this table together as though user quotas and client quotas were always two independent budgets. All connections belonging to the same quota entity share that entity's budget. Verify the effective entity by describing quota configurations and testing with exact production principals/client IDs. When designing tenant budgets, document the effective quota for each workload combination.

### 4.1. Workload Split Example

Suppose Tenant A has three workloads:

| Workload | Principal | Client ID | Producer quota | Consumer quota |
|---|---|---|---:|---:|
| Realtime writer | `tenant-a` | `orders-live` | 5 MiB/s | Not set separately |
| Analytics reader | `tenant-a` | `analytics-reader` | Not set separately | 8 MiB/s |
| Backfill reader | `tenant-a` | `backfill-reader` | Not set separately | 2 MiB/s |

Pair quotas assign distinct limits to each workload. If Tenant A also uses other undeclared client IDs, the user/default quota serves as fallback per precedence.

### 4.2. Default Quotas and Quota Overrides

Without dynamic default/override quotas or appropriate broker defaults, clients are unlimited by default. Therefore, in multi-tenant clusters, configure conservative default quotas so new clients cannot monopolize the cluster by default. Then grant higher quotas specifically to approved tenants/workloads. When raising quotas, sum all tenant budgets per broker and leave headroom for replication, controllers, maintenance, and traffic bursts.

Quotas enforce resource sharing per broker. Never assume a single quota number equals total cluster throughput regardless of broker count or how clients connect. Measure on your actual broker topology and plan headroom accordingly.

Because quotas are enforced independently on each broker, a client sending requests across multiple brokers can achieve aggregate throughput higher than a single broker's configured quota. For instance, a client with a 5 MiB/s producer quota writing evenly across three brokers can observe nearly 15 MiB/s aggregate under ideal conditions. This only illustrates per-broker enforcement, not a throughput guarantee; leader placement, request distribution, replication, and broker capacity determine real results. When capacity planning, budget per broker as well as aggregate cluster traffic.

## 5. How Does Broker Throttling Work?

When a client exceeds its quota, the broker does not necessarily reject the request outright. The broker calculates the delay required to bring the client group back within budget and returns a throttle time in the response. Standard Kafka clients read this value and pause subsequent requests per client mechanics.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Kafka broker
    participant Q as Quota manager
    P->>B: Produce request
    B->>Q: Check byte/request usage
    Q-->>B: Quota exceeded, throttle 250 ms
    B-->>P: Produce response + throttle_time_ms
    Note over P: Client waits for throttle time
    P->>B: Next request
```

Throttling is broker-applied backpressure. With standard Kafka clients, requests still succeed after waiting. Applications should not treat every throttle as an error requiring immediate retry; immediate retries add load and keep the client continuously over quota.

### 5.1. Quota Windows and Bursts

Quotas are calculated over internal broker time windows. Because it is windowed rate control, short-term traffic can burst and then be throttled to bring the average back down. A quota is not equivalent to an application-level token bucket with a guaranteed fixed burst size that applications can rely upon.

Do not use quotas as strict latency bounds. If a client needs tight SLAs, control batch sizes, producer rates, consumer concurrency, queue depths, and timeouts at the application layer.

### 5.2. Quotas Are Enforced Per Broker

The quota manager operates on the broker handling the request. A workload connected to multiple brokers can observe different throttle behavior across brokers; never assume quotas act as a single cluster-wide coordinator. When capacity planning, evaluate load per broker, partition leadership, and request distribution.

### 5.3. Throttling Does Not Replace Client Backpressure

Producers can continue accumulating records in buffers if the application generates data faster than brokers accept it. Consumers can continue accumulating work after fetching. Combine quotas with:

- Bounded queues and rate limits on producer event generation.
- Appropriate `buffer.memory`, `max.block.ms`, `delivery.timeout.ms`, and batch sizing.
- Bounded consumer worker pools and backpressure.
- Timeouts/retries with exponential backoff and jitter.
- Monitoring throttle time, request latency, and queue depth.

## 6. Creating Quotas with `kafka-configs.sh`

Dynamic quotas can be managed using the Kafka Admin CLI. Changes are persisted in cluster metadata/config via dynamic configuration management; broker restarts are not needed for dynamically supported quota updates.

### 6.1. Setting a Quota for a User

Example limiting Tenant A to 5 MiB/s produce and 10 MiB/s consume:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type users --entity-name tenant-a \
  --add-config 'producer_byte_rate=5242880,consumer_byte_rate=10485760'
```

User quotas apply to clients authenticated as principal `tenant-a`, unless a more specific config overrides them. Ensure broker principal mapping produces that exact username.

### 6.2. Setting a Quota by Client ID

Example limiting a backfill client:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type clients --entity-name backfill-reader \
  --add-config 'consumer_byte_rate=2097152,request_percentage=20'
```

This quota groups requests carrying `client.id=backfill-reader` under the client ID entity. Because client IDs are client-supplied, pair with authentication/ACLs if this represents a multi-tenant boundary.

### 6.3. Setting a Quota for a User and Client ID Pair

Example limiting Tenant A's realtime producer:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter \
  --entity-type users --entity-name tenant-a \
  --entity-type clients --entity-name orders-live \
  --add-config 'producer_byte_rate=5242880,request_percentage=30'
```

Pair entities let you assign distinct quotas per workload of the same principal. CLI syntax can vary slightly by Kafka version; verify with `kafka-configs.sh --help` on your running distribution.

### 6.4. Setting Default Quotas

Example default producer/consumer quota for users without overrides:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type users --entity-default \
  --add-config 'producer_byte_rate=1048576,consumer_byte_rate=2097152'
```

Defaults can also be set for client IDs via entity type `clients` if policy requires. Default quotas give new tenants/clients a safe initial budget; individual quotas are added for approved workloads.

Set a default client ID quota across all users:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type clients --entity-default \
  --add-config 'producer_byte_rate=1048576,consumer_byte_rate=2097152'
```

Set a default client ID quota specifically for user `tenant-a`:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type users --entity-name tenant-a \
  --entity-type clients --entity-default \
  --add-config 'producer_byte_rate=2097152,consumer_byte_rate=4194304'
```

## 7. Describing, Updating, and Deleting Quotas

### 7.1. Describing Quotas

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --describe --entity-type users --entity-name tenant-a
```

Describe quota for a client ID:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --describe --entity-type clients --entity-name backfill-reader
```

Describe default quota:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --describe --entity-type users --entity-default
```

Describe quota for a user/client ID pair:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --describe \
  --entity-type users --entity-name tenant-a \
  --entity-type clients --entity-name orders-live
```

Describe default client ID quota:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --describe --entity-type clients --entity-default
```

To diagnose effective quotas, inspect default, user, client ID, and user/client ID pair configs. A single describe output shows only that entity, not every configuration relevant to a request.

### 7.2. Updating Quotas

`--add-config` adds or replaces specified config keys while preserving unmentioned quota keys. Example raising producer quota:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type users --entity-name tenant-a \
  --add-config 'producer_byte_rate=8388608'
```

Quota updates should be managed like capacity changes: record the reason, approver, effective time, and old/new values. Never raise quotas during an incident without confirming brokers still have sufficient headroom.

### 7.3. Deleting a Single Quota Key

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type users --entity-name tenant-a \
  --delete-config producer_byte_rate
```

Deleting a quota key returns that entity to its appropriate fallback/precedence; it is not the same as setting the quota to 0. Setting a quota to 0 can block all practical throughput and is usually not how overrides are removed.

### 7.4. Removing All Quota Overrides for an Entity

Remove an entity override only after understanding fallback configurations and workload impact:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type users --entity-name tenant-a \
  --delete-config producer_byte_rate,consumer_byte_rate,request_percentage
```

After changing configs, run `--describe` again and verify the client receives the expected quota. For default entities, deleting a default can impact many tenants/clients simultaneously, so follow a dedicated change process.

## 8. Designing Quotas for Multi-Tenancy

Quota design should start from workloads and SLOs rather than picking one uniform number for every tenant.

### 8.1. Classifying Workloads

| Workload | Characteristics | Quotas to consider |
|---|---|---|
| Realtime producer | Needs low latency, steady throughput | Producer byte rate with adequate headroom, suitable request percentage |
| Batch/backfill producer | Can burst, does not need low latency | Producer byte rate lower than realtime |
| Realtime consumer | Needs continuous reading, low lag | Consumer byte rate high enough to keep up with input |
| Analytics/backfill consumer | May scan history and create heavy load | Capped consumer byte rate to protect realtime |
| Metadata-heavy client | Many small requests | Request percentage |
| Admin/automation client | Periodic management operations | Request percentage and separate ACLs |

### 8.2. Mapping Tenants to Principals

A clean design:

```text
Tenant A -> SASL principal tenant-a
Tenant B -> SASL principal tenant-b
Tenant C -> SASL principal tenant-c
```

Each principal has ACLs for its topics/prefixes and a user-level quota. Workloads inside a tenant use distinct `client.id` values for observability or user/client ID pair overrides.

If every tenant shares one principal `shared-app`, brokers cannot isolate tenants by user quota. If client IDs are also self-declared without enforcement, tenants can pick another ID to evade client-level quotas. Design authentication/principal mapping before enforcing quota isolation.

### 8.3. Deriving Quotas from Capacity

Suppose one broker has a safe producer ingress budget of 80 MiB/s after reserving headroom for replication, compaction, and background load. With four tenants of varying priorities, total quotas can be allocated below 80 MiB/s to preserve headroom:

| Tenant | Producer quota | Illustrative budget share |
|---|---:|---:|
| A | 20 MiB/s | 25% |
| B | 12 MiB/s | 15% |
| C | 8 MiB/s | 10% |
| D | 8 MiB/s | 10% |
| Headroom | 32 MiB/s | 40% |

This is a capacity allocation example, not a default value or cluster-wide guarantee. In practice, factor in partition leadership, broker count, replication factor, request distribution, compression, and peak traffic.

Do not set total quotas equal to maximum benchmark throughput. Brokers need headroom for rebalances, leader elections, replication catch-up, compaction, rolling restarts, and traffic spikes.

### 8.4. Quotas by Tenant or by Workload?

- Use user quotas to cap total resources of a tenant principal.
- Use client ID quotas to classify workloads or group clients sharing a client ID.
- Use user/client ID pairs when specific overrides are needed for one workload of a tenant.
- Use default quotas to protect the cluster from new clients without dedicated budgets.

If a tenant needs a shared overall budget regardless of client count, user quotas are a better starting point than client ID quotas. If granting separate quotas per client ID, a tenant can consume up to the sum of those workload quotas; calculate the aggregate budget and avoid allocating per client blindly.

## 9. Quotas, Authentication, and ACLs

Quotas and ACLs answer different questions:

| Mechanism | Question |
|---|---|
| Authentication | Who is the client? |
| Authorization/ACL | What is the client allowed to do and on which resources? |
| Quota | At what rate is the client allowed to consume resources? |

For example, Tenant A has principal `tenant-a`:

1. Authentication verifies Tenant A via SASL/SCRAM or the chosen mechanism.
2. ACLs allow the principal to read `orders.tenant-a` and write `orders.commands.tenant-a`.
3. User-level quotas cap producer/consumer byte rates and request percentage.

Never use quotas to stop a tenant from reading another tenant's topic. If a principal lacks matching ACLs, the broker must deny access even if quota budget remains. Conversely, ACLs allowing reads/writes do not mean the client should consume unlimited throughput.

## 10. Quotas for Replication and Reassignment

Client quotas (`producer_byte_rate`, `consumer_byte_rate`, `request_percentage`) are not the only mechanisms controlling broker load. During partition reassignment or replica catch-up, replication traffic can saturate network and disk bandwidth. Kafka provides dedicated replication throttles, configured via broker/topic settings such as:

- `leader.replication.throttled.rate`
- `follower.replication.throttled.rate`
- `leader.replication.throttled.replicas`
- `follower.replication.throttled.replicas`

These settings throttle replication/reassignment, not tenant quotas. When moving partitions, you can limit replication rates to avoid impacting client traffic. Follow your Kafka version's reassignment guide and remove throttles once completed.

Do not set replication throttles so low that reassignment drags on and replicas drop out of ISR; do not set them so high that brokers/networks saturate. Monitor under-replicated partitions, ISR shrinks/expands, replication lag, and network utilization.

## 11. `AdminClient` and Automated Quota Management

In multi-tenant platforms, quotas can be managed via automation instead of manual CLI calls. The Kafka Admin API provides `describeClientQuotas()` and `alterClientQuotas()`.

Conceptual Java example:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;

import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.ClientQuotaAlteration;
import org.apache.kafka.clients.admin.ClientQuotaEntity;

public class TenantQuotaManager {

    public void setProducerQuota(Admin admin, String principal,
                                 double bytesPerSecond)
            throws ExecutionException, InterruptedException {

        ClientQuotaEntity entity = new ClientQuotaEntity(
                java.util.Map.of(ClientQuotaEntity.USER, principal));

        ClientQuotaAlteration.Op operation =
                new ClientQuotaAlteration.Op("producer_byte_rate", bytesPerSecond);

        ClientQuotaAlteration alteration =
                new ClientQuotaAlteration(entity, List.of(operation));

        admin.alterClientQuotas(List.of(alteration)).all().get();
    }
}
```

The example shows a user entity and a single quota operation. Production code must verify tenant-to-principal mappings, inspect current quotas, validate total budgets, handle authorization/invalid-config errors, and log audits before and after changes. `bytesPerSecond` uses bytes/second; the API takes a `double` value.

When managing quotas by user/client ID pair, the entity map must include both keys. Do not construct custom entity strings yourself without checking the `ClientQuotaEntity` API of your client version.

## 12. Monitoring Quotas and Throttling

Quotas are only useful when operations know which clients are throttled, for how long, and whether quotas impact SLOs.

Key metrics to watch:

| Metric/observation | Meaning | Usage |
|---|---|---|
| Producer `produce-throttle-time-avg` | Average producer throttle time | Detect producers throttled by quotas |
| Producer `produce-throttle-time-max` | Maximum throttle time | Detect spikes or overly tight quotas |
| Consumer `fetch-throttle-time-avg` | Average fetch throttle time | Detect consumers throttled on bandwidth |
| Consumer `fetch-throttle-time-max` | Maximum fetch throttle time | Detect batch/backfill throttling |
| Produce/fetch request latency | End-to-end request duration | Distinguish quota throttling from broker/network latency |
| Bytes in/out per broker | Ingress/egress load | Compare against quotas and capacity |
| Request handler/network processor idle | Request-processing headroom | Detect brokers nearing saturation |
| Consumer lag | Ability to keep up with data | Determine whether consumer quota is too low or downstream is slow |
| Retry/error rate | Impact on clients | Detect applications reacting poorly to throttling |

Metric and MBean names can change across Kafka client/broker versions. Pull metrics from your actual JMX/metrics reporter and tag `client.id`, principal, topic, broker, and tenant mapping so dashboards trace back to owners.

### 12.1. Recommended Alerts

- Average throttle time exceeds thresholds across consecutive windows.
- Max throttle spikes alongside consumer lag or producer queue depth.
- A tenant continuously stays near its full quota during normal hours.
- One broker experiences abnormally high throttling compared to peers.
- Request latency is high while throttle time is low, pointing to another bottleneck.
- Many clients use the `ANONYMOUS` principal when the system requires per-user quotas.
- Client IDs break naming conventions or distinct client ID counts spike unexpectedly.

## 13. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Low producer throughput, high throttle time | `producer_byte_rate` too low or producer over budget | Inspect effective quota, principal, and client ID; increase quota only if broker headroom remains |
| Consumer lag grows despite healthy brokers | `consumer_byte_rate` too low | Check quota and downstream processing; balance realtime/backfill |
| Client throttled despite high user quota | A more specific client ID or user/client pair quota exists | Describe all relevant entities and verify precedence |
| Two tenants share one quota | Same principal or same client ID | Fix authentication/principal mapping and client ID conventions |
| Tenant changes client ID to evade quota | Quotas configured solely by untrusted client ID | Enforce quotas by authenticated principal and ACLs |
| A new client has no limit | No default quota or another override applies | Inspect default user/client quotas and specific overrides |
| High request percentage despite low byte rate | Client sends many small/metadata requests | Inspect request rate and `request_percentage` |
| New quota does not take effect as expected | Wrong entity modified, config not applied, or inspecting different broker/client | Describe configs, verify principal/client ID on requests, and retest |
| High throttle time yet high throughput | Burst/window behavior or multiple broker/client connections | Measure per broker, time window, and total traffic |
| High broker latency before client hits quota | Disk, network, ISR, request handler, or GC bottleneck | Investigate broker metrics; never raise quotas blindly |
| Reassignment impacts clients | Replication throttle not tuned properly | Adjust replication throttle and monitor ISR |

Investigation steps:

1. Identify the principal, `client.id`, group, topic, and broker receiving requests.
2. Describe default, user, client ID, and user/client ID pair quotas.
3. Check producer/consumer throttle time metrics.
4. Compare request latency, broker utilization, bytes in/out, and consumer lag.
5. Inspect client retry/backoff, queue depth, and batch sizes.
6. Adjust quotas only after identifying the root cause and recalculating headroom.

## 14. Hands-On Lab: Isolating Two Tenants with Quotas

This lab uses a Kafka cluster with authentication enabled (SASL/SCRAM or an equivalent test setup), two principals `tenant-a` and `tenant-b`, and two producer workloads. Never run labs using production administrative principals.

### 14.1. Prepare Clients

Create two producer configs with distinct principals and stable client IDs:

```properties
# tenant-a.properties
bootstrap.servers=localhost:9092
client.id=tenant-a-writer
security.protocol=SASL_PLAINTEXT
sasl.mechanism=SCRAM-SHA-512
```

```properties
# tenant-b.properties
bootstrap.servers=localhost:9092
client.id=tenant-b-writer
security.protocol=SASL_PLAINTEXT
sasl.mechanism=SCRAM-SHA-512
```

`sasl.jaas.config` or credential providers must be supplied per your lab environment; never store real passwords in repositories. SASL settings here only illustrate two tenants with separate principals.

### 14.2. Set Default and Tenant Quotas

Set a default producer quota of 1 MiB/s:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type users --entity-default \
  --add-config 'producer_byte_rate=1048576'
```

Set Tenant A to 2 MiB/s and Tenant B to 4 MiB/s:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type users --entity-name tenant-a \
  --add-config 'producer_byte_rate=2097152'

bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type users --entity-name tenant-b \
  --add-config 'producer_byte_rate=4194304'
```

### 14.3. Generate Load and Observe

Run both producers with sufficiently large payloads for a fixed duration. Record throughput, produce latency, and `produce-throttle-time-avg/max` for each client. Push Tenant A's producer beyond 2 MiB/s and observe the broker throttling A while Tenant B keeps its own budget.

Observations to record:

- Effective principal and client ID seen by brokers.
- Effective quota of each tenant.
- Actual throughput and throttle time.
- Which brokers apply throttling.
- Impact on latency and throughput of the other tenant.

### 14.4. Test Quota Precedence

Set a lower client ID quota for `tenant-a-writer`, then rerun Producer A. Observe the more specific quota taking effect. Remove the client-level override and verify the tenant reverts to its user-level quota.

### 14.5. Lab Cleanup

Delete the created quota overrides or restore initial defaults. Run `--describe` to verify. Do not delete a default quota if one existed prior to the lab; record initial configs before changing them.

## 15. Production Checklist

- [ ] Tenants map to separate authenticated principals when reliable quota isolation is needed.
- [ ] ACLs restrict topics/resources independently of quotas.
- [ ] `client.id` values are stable and follow naming conventions for workload observability.
- [ ] Producer byte, consumer byte, and request percentage quotas are chosen per workload.
- [ ] Effective quotas and precedence across default/user/client/pair are verified.
- [ ] Total quotas are budgeted against per-broker capacity with headroom.
- [ ] Throttle behavior is tested with actual client libraries/versions.
- [ ] Producers/consumers implement backpressure, timeouts, retry backoff, and bounded queues.
- [ ] Dashboards track throttle time, bytes in/out, request latency, lag, and broker utilization.
- [ ] Approval/auditing exists for quota updates.
- [ ] Safe default quotas exist for new clients if required by policy.
- [ ] Never rely on self-declared client IDs or tenant headers as security identities.
- [ ] Replication throttles are managed separately during reassignments/catch-up.
- [ ] Overloaded client drills have been run to confirm other tenants still meet SLOs.

## 16. Self-Check Questions

1. Why are Kafka quotas needed in multi-tenant clusters?
2. How do `producer_byte_rate` and `consumer_byte_rate` differ?
3. Which type of resource does `request_percentage` control?
4. Why do quotas not replace ACLs?
5. How does `client.id` differ from an authenticated principal?
6. Why are user quotas suitable for bounding a tenant's overall budget?
7. When do you need quotas by user/client ID pair?
8. How do brokers throttle requests when a client exceeds its quota?
9. Why should clients not retry immediately upon receiving a throttle time?
10. Why should a quota not be treated as a single cluster-wide hard cap independent of broker count?
11. How do you set a default quota and a tenant override?
12. How do you determine the effective quota when multiple entities match?
13. How do client quotas differ from replication throttling?
14. Which metrics reveal a tenant being throttled unexpectedly?
15. What must be done before raising the quota for an overloaded tenant?

## References

- [Apache Kafka — Quotas](https://kafka.apache.org/documentation/#design_quotas): producer, consumer, and request quotas; quota enforcement and throttling.
- [Apache Kafka — Broker Configs](https://kafka.apache.org/documentation/#brokerconfigs): broker configurations and replication throttling.
- [Apache Kafka — `kafka-configs.sh`](https://kafka.apache.org/documentation/#basic_ops_modify_topic_config): managing dynamic configs and quota entities.
- [Apache Kafka — Admin API: Client Quotas](https://kafka.apache.org/documentation/#adminapi): `describeClientQuotas` and `alterClientQuotas`.
- [Apache Kafka — Security Overview](https://kafka.apache.org/documentation/#security_overview): authentication, authorization, and principals.

> Quotas limit resource consumption rates per principal/client workload, and brokers throttle clients when budgets are exceeded. Effective tenant isolation requires combining authenticated identities, ACLs, per-workload quotas, backpressure, and monitoring; increase quotas only when capacity retains sufficient headroom.
