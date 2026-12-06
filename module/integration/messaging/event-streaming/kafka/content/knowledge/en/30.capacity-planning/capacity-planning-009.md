# Managing Tenants, Quotas, and Resource Allocation

A Kafka cluster can serve multiple applications or business units. If all workloads share brokers without allocation rules, one tenant bursting data or a consumer reading too fast can saturate network, request handlers, and disk I/O, driving up latency for other tenants. This is the noisy neighbor problem.

Kafka provides client quotas to throttle produce rates, consume rates, and request handler processing time. However, quotas do not automatically create tenants, replace ACLs, or reserve dedicated CPU, RAM, or disk for individual applications. Safely sharing a cluster requires combining identity, ACLs, quotas, naming policies, partition placement, capacity budgets, and monitoring.

## 1. What Is a Tenant in Kafka?

Apache Kafka has no standalone tenant resource analogous to a database schema or cloud account. A tenant is typically a logical boundary built by the platform team around a workload, application, or business group.

A tenant should have consistent identifying components:

| Component | Example | Role |
|---|---|---|
| Tenant ID | `commerce-a` | Identifies the group using the cluster |
| Principal | `User:commerce-a-orders` | Authenticated identity |
| Client ID | `commerce-a-orders-producer` | Identifies producer/consumer instances |
| Topic namespace | `commerce-a.orders.events` | Partitions topic naming |
| Consumer group | `commerce-a.payments` | Isolates read progress |
| Quota profile | bronze, silver, gold | Selects throughput/request limits |
| Owner | Commerce platform | Accountable for workload and incidents |

For instance, a tenant might own topics `commerce-a.orders.events`, `commerce-a.payments.events`, and group `commerce-a.analytics`. Prefixing only aids naming management; it does not prevent other tenants from accessing resources. You must enforce boundaries using ACLs and provisioning policies.

### A Tenant Is Not a Single Client ID

A tenant typically has multiple service accounts, producers, and consumers. Using one shared client ID for all workloads makes quota analysis difficult and prevents distinguishing a bottlenecked producer from a heavy consumer.

Name client IDs by workload/instance, for example:

~~~text
commerce-a-orders-producer
commerce-a-payment-consumer-01
commerce-a-analytics-consumer-02
~~~

Principal reflects authenticated identity; client ID helps classify applications and telemetry. Because `client.id` is self-declared by the client, do not treat it as a security credential or sole tenant boundary.

## 2. Tenant Control Layers

Tenant management requires multiple layers because each layer solves a distinct concern:

~~~mermaid
flowchart TD
    A[Workload / Tenant] --> B[Authentication]
    B --> C[Principal]
    C --> D[ACL authorization]
    D --> E[Client quotas]
    E --> F[Broker and partition capacity]
    F --> G[Metrics, alerts and chargeback]
~~~

| Layer | Question | Mechanism |
|---|---|---|
| Authentication | Who is the workload? | SASL/SCRAM, mTLS, OAuth, Kerberos |
| Authorization | Which resources can it access? | ACLs on topics, groups, cluster, and other resources |
| Quota | How much throughput/request capacity can it use? | Producer byte rate, consumer byte rate, request percentage |
| Placement | Where do partitions and leaders reside? | Partition assignment, rack awareness, reassignment |
| Capacity | Does the cluster have enough CPU, disk, and network? | Sizing, headroom, benchmarks, and scaling |
| Observability | Who is consuming resources and generating load? | Client/broker metrics, traces, logs, dashboards |
| Governance | Who owns and can mutate what? | Catalog, naming policies, approvals, and audits |

Quotas do not replace ACLs. ACLs do not limit throughput. Naming conventions do not create isolation. All three must be designed together.

## 3. What Do Kafka Client Quotas Limit?

Kafka provides common client quota types:

| Quota | Meaning | Unit |
|---|---|---|
| `producer_byte_rate` | Caps client produce data rate | bytes/second |
| `consumer_byte_rate` | Caps client fetch/consume data rate | bytes/second |
| `request_percentage` | Caps fraction of request handler time a client may consume | Percentage |

Producer quotas protect brokers from a producer sending too fast. Consumer quotas control fetch rates from brokers. Request percentage limits the share of request-processing time one client can consume.

These quotas are enforced via throttling. Clients receive delayed responses and observe rising throttle times. This is a rate-limiting mechanism, not a scheduler guaranteeing every tenant a minimum throughput floor.

### Quotas Are Not Hard Resource Reservations

Quotas do not guarantee:

- A fixed number of CPU cores per tenant.
- A fixed amount of RAM/heap or page cache.
- Dedicated disk capacity.
- Fixed partition or leader counts.
- Absolute latency guarantees under all conditions.
- Minimum bandwidth when the cluster is already saturated by other workloads or infrastructure faults.

If hard isolation for CPU, memory, disk, network, or compliance boundaries is required, consider separate broker pools/clusters, dedicated node pools, or isolated infrastructure. A shared cluster with ACLs and quotas suits workloads with compatible trust levels and isolation needs.

## 4. Quotas Applied by User and Client ID

Kafka supports configuring quotas by user, by client ID, or by `(user, client ID)` pair. Your choice directly impacts tenant isolation.

| Scope | Example | Notes |
|---|---|---|
| User | `User:commerce-a-orders` | Bound to authenticated principal |
| Client ID | `commerce-a-orders-producer` | Classifies workloads, though self-declared by clients |
| User + client ID | `User:commerce-a-orders` and client ID `orders-writer` | Applies specific quotas to a principal's workload |
| Default user/client | Any identity without explicit quota | Establishes a baseline to avoid unlimited clients |

For security-enforced tenant boundaries, user-based quotas are more reliable than client-ID-only quotas because principals come from authentication. Client IDs remain valuable for separating producers, consumers, or distinct workloads under one service account.

Kafka applies the most specific matching quota scope for a client. A specific `(user, client)` quota overrides broader defaults. Do not assume quotas across multiple scopes always stack additively; check effective configuration resolution for your Kafka version and entities.

### Client ID Is Not a Security Identity

Clients set `client.id` in configuration. Without provisioning governance, one application could declare another tenant's client ID. Therefore:

- Assign dedicated principals per tenant/workload.
- Use ACLs to restrict topics/groups by principal.
- Use client IDs for quota granularity and metrics.
- Never rely on client ID alone for access decisions.

## 5. Designing Tenant Namespaces

Topic, group, and principal names should follow clear conventions for easy ACL rules:

~~~text
Principal:
  User:commerce-a-orders
  User:commerce-a-payments

Topics:
  commerce-a.orders.events
  commerce-a.payments.events
  commerce-a.orders.dlt

Consumer groups:
  commerce-a.payments
  commerce-a.analytics

Client IDs:
  commerce-a-orders-producer
  commerce-a-payments-consumer
~~~

Naming policies should define:

- Tenant prefix/suffix.
- Environment such as `dev`, `staging`, `prod`.
- Owner and contact.
- Data classification.
- Retention and cleanup policy.
- Replication factor and min ISR.
- Schema compatibility policy.
- Consumer group and transactional ID namespaces.
- Quota profile and partition/topic limits.

Prefixed names do not enforce security boundaries on their own. ACLs must match principals and resource patterns; test that tenant A cannot read or write tenant B's topics.

## 6. ACLs and Quotas Have Distinct Responsibilities

ACLs answer which operations a principal may perform on a resource. Quotas regulate how fast a client may use resources. A tenant can hold `WRITE` permission on a topic yet still be throttled when exceeding its quota.

| Scenario | ACL | Quota |
|---|---|---|
| Tenant cannot read topic | Deny READ | Unrelated |
| Tenant permitted to write, sends too fast | Allow WRITE | Throttles producer |
| Consumer permitted to read, fetches too heavily | Allow READ | Throttles consumer |
| Client ID spoofs another tenant's name | ACL still checks authenticated principal/resource | Client-ID quota may apply to declared client ID |
| Tenant creates topic outside namespace | ACL/provisioning policy denies | Quotas do not replace topic creation controls |

Example granting a producer write access only to its tenant topic:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:commerce-a-orders \
  --operation Write \
  --topic commerce-a.orders.events
~~~

Example granting a consumer read access to a topic and group within the tenant namespace:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:commerce-a-payments \
  --operation Read \
  --topic commerce-a.orders.events

kafka-acls.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --add \
  --allow-principal User:commerce-a-payments \
  --operation Read \
  --group commerce-a.payments
~~~

The principal in ACLs must match the final principal produced after authentication/principal mapping. Do not guess tenant prefixes in ACLs if the actual authenticated principal differs.

Never grant `ALL` permissions to fix a quota throttle. Never lower quotas to fix an authorization error. Diagnose the right layer before changing settings.

## 7. Configuring Producer Byte-Rate Quotas

Example setting a produce rate cap for a tenant user:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --alter \
  --entity-type users \
  --entity-name commerce-a-orders \
  --add-config 'producer_byte_rate=1048576'
~~~

The value `1,048,576` bytes/second corresponds to roughly 1 MiB/s in binary units. This is an illustrative quota, not a universal recommendation for every tenant.

To limit by client ID instead:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --alter \
  --entity-type clients \
  --entity-name commerce-a-orders-producer \
  --add-config 'producer_byte_rate=1048576'
~~~

Producer quotas throttle produce throughput at the broker. They do not cap an exact record count when record sizes vary; at the same record rate, larger payloads consume byte quota faster.

## 8. Configuring Consumer Byte-Rate Quotas

Example limiting consumer fetch rate for a user:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --alter \
  --entity-type users \
  --entity-name commerce-a-payments \
  --add-config 'consumer_byte_rate=2097152'
~~~

The cap above corresponds to roughly 2 MiB/s. Consumers may fetch slower when throttled; lag can grow if producer ingest exceeds the consumer's permitted fetch rate.

If multiple consumers share one principal, user quotas can apply across that principal's traffic according to broker quota rules. To separate workloads, assign distinct service principals or client IDs and verify how quota scopes resolve.

Consumer quotas are not per-consumer-group quotas. Kafka client quotas operate on user/client ID; group ID is not a default quota key. If per-group policy is needed, enforce it via provisioning/application governance or dedicated workload identities.

## 9. Configuring Request Percentage Quotas

Request percentage caps the proportion of request handler time a client may consume. It helps when a workload sends many tiny requests or CPU-heavy requests despite low byte rates.

Example:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --alter \
  --entity-type users \
  --entity-name commerce-a-orders \
  --add-config 'request_percentage=25'
~~~

`25` is an illustrative request percentage quota. It does not guarantee the tenant 25% of cluster-wide CPU. It is a broker-side request quota limit; actual CPU consumption depends on request mix, partition placement, broker load, and competing workloads.

Request percentage is useful for workloads sending frequent metadata/admin calls or expensive requests. Measure request handler utilization and throttle times before adjusting.

## 10. Default Quotas and Explicit Quotas

Default quotas provide a safety baseline for clients without explicit overrides. Example setting a default producer quota for users:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --alter \
  --entity-type users \
  --entity-default \
  --add-config 'producer_byte_rate=524288'
~~~

You can set a default quota for client IDs:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --alter \
  --entity-type clients \
  --entity-default \
  --add-config 'consumer_byte_rate=1048576'
~~~

Default values must match typical workloads. If too low, newly onboarded services get throttled immediately. If too high, defaults fail to protect the cluster from noisy neighbors.

Maintain:

- Default quotas protecting the cluster.
- Explicit quotas aligned with tenant tiers.
- Targeted quotas for workloads with distinct profiles.
- An exception process with owner, expiry, and review.

## 11. Inspecting Active Quotas

Check a user's quotas:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --describe \
  --entity-type users \
  --entity-name commerce-a-orders
~~~

Check quotas by client ID:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --describe \
  --entity-type clients \
  --entity-name commerce-a-orders-producer
~~~

Check default quotas:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --describe \
  --entity-type users \
  --entity-default
~~~

Record output alongside tenant ID, principal, client ID, quota profile, operator, and timestamp. When investigating throttling, verify live effective quotas rather than relying on stale config files.

## 12. Updating and Removing Quotas

Dynamic quotas can typically be updated without restarting brokers. Example updating a producer rate:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --alter \
  --entity-type users \
  --entity-name commerce-a-orders \
  --add-config 'producer_byte_rate=2097152'
~~~

Delete an explicit quota:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --command-config admin.properties \
  --alter \
  --entity-type users \
  --entity-name commerce-a-orders \
  --delete-config producer_byte_rate
~~~

Removing an override reverts the client to any broader matching quota, not necessarily unlimited traffic. Always run `--describe` afterward to confirm effective configuration.

Do not delete default quotas during peak hours without assessing impact. Switching from an explicit quota back to a default can either tighten or loosen throttling depending on values.

## 13. Quotas Are Enforced Per Broker

Kafka quotas are enforced per broker. Therefore, a configured quota should not be interpreted as a single cluster-wide limit backed by one global counter. A client's traffic may hit multiple brokers; aggregate observed throughput depends on how many brokers are involved, partition leader placement, and traffic distribution.

For instance, a producer writes to partitions whose leaders span multiple brokers. Each broker enforces quotas locally. If one tenant's partition leaders concentrate on a single broker, that broker can throttle the workload earlier than others even while total cluster capacity remains available.

Implications:

- Do not infer a cluster-wide cap by reading one broker alone.
- Monitor throttling and traffic per broker.
- Balance leader and partition placement.
- Benchmark with production-like topologies.
- Account for how many brokers a client actually interacts with when sizing quotas.

This is another reason quotas do not replace capacity planning and load balancing.

## 14. Tiered Quota Profiles

Platform teams can define tiers for consistent onboarding. Values below are policy examples; benchmark and measure cluster capacity before adopting them.

| Tier | Producer quota | Consumer quota | Request quota | Purpose |
|---|---:|---:|---:|---|
| Bronze | 512 KiB/s | 1 MiB/s | 10% | Small, non-critical workloads |
| Silver | 2 MiB/s | 4 MiB/s | 20% | Standard production workloads |
| Gold | 8 MiB/s | 16 MiB/s | 40% | High-throughput workloads |
| Exception | Per capacity review | Per capacity review | Per capacity review | Special workloads with owner and expiry |

Tiers are not SLA guarantees if the cluster lacks capacity headroom. Total allocated quotas can exceed physical cluster capacity if all tenants peak simultaneously; use controlled oversubscription policies and admission planning.

A tenant with a heavy producer and a separate analytics consumer may need a different quota profile from a read-only service. Do not apply identical quotas blindly across every client ID.

## 15. Calculating Per-Tenant Capacity Budgets

Capacity planning starts from the workload profile:

- Producer ingress bytes/s per tenant.
- Consumer egress bytes/s and number of consumer groups reading full streams.
- Record size distribution.
- Actual compression ratio.
- Replication factor and partition/leader placement.
- Retention duration and cleanup policy.
- Peak multipliers, retry/replay bursts, and recovery traffic.

### Estimating Storage

A preliminary estimate:

~~~text
Raw retained bytes
  = ingress bytes/second
    × retention seconds

Approximate replicated storage
  = raw retained bytes
    × compression ratio
    × replication factor
~~~

For example, a tenant produces 1 MiB/s on average, 7-day retention, measured compression ratio 0.5, and RF=3:

~~~text
Retention seconds = 7 × 24 × 60 × 60 = 604800
Raw bytes = 1 MiB/s × 604800 s = 590.6 GiB
Compressed bytes per replica ≈ 295.3 GiB
Three replicas ≈ 885.9 GiB
~~~

This excludes index/segment overhead, compaction, tombstones, temporary reassignment copies, burst traffic, and free-space headroom. Add reserves matched to your storage platform and recovery objectives; do not use this baseline calculation as final sizing.

### Estimating Network

Network budgets must include:

- Producers sending data to partition leaders.
- Leaders sending replication data to followers.
- Consumer groups fetching data from brokers.
- Multiple consumer groups re-reading the same stream.
- Reassignment, recovery, and cross-rack/cross-zone traffic.

A stream read in full by three consumer groups can create roughly three times the egress read by one group, excluding protocol overhead and differing compression. Replication factor also raises inter-broker traffic.

### Estimating Partitions and CPU

Partition counts should be grounded in throughput benchmarks, required parallelism, key distribution, and operational limits. Kafka does not provide a built-in per-tenant partition/topic quota equivalent to client byte quotas; platform provisioning services must enforce policies for topic counts, partitions, RF, and retention.

CPU budgets must reflect request mix, compression, TLS/SASL, serialization, transactions, compaction, and replication. Request percentage quotas can throttle request processing, but do not reserve CPU cores.

## 16. Quotas Do Not Limit Disk or Partition Counts

Client byte quotas regulate produce/fetch rates, but do not directly cap:

- Total topic storage used by a tenant.
- Number of topics a tenant creates.
- Number of partitions a tenant uses.
- Replication factor requested by a tenant.
- Retention duration.
- Maximum message size.
- Number of consumer groups or transactional IDs.

Govern these limits through provisioning workflows, policy-as-code, ACLs, and pre-creation checks.

Example topic request validation checklist:

| Attribute | Policy to verify |
|---|---|
| Topic name | Matches tenant namespace |
| Owner | Accountable service/team listed |
| Partition count | Matches throughput and parallelism needs |
| Replication factor | Meets durability and rack placement |
| `min.insync.replicas` | Matches `acks` and durability requirements |
| Retention | Fits disk budget and data lifecycle |
| `cleanup.policy` | Delete or compact matching semantics |
| `max.message.bytes` | Fits contract and broker capacity |
| ACL | Principal restricted to necessary resources |
| Quota profile | Assigned per workload and tier |

## 17. Resource Allocation and Choosing Shared vs. Dedicated Clusters

Three common models:

| Model | Approach | Pros | Cons |
|---|---|---|---|
| Shared cluster | Multiple tenants share brokers via ACLs and quotas | Resource efficiency, centralized operations | Noisy neighbors and larger blast radius |
| Dedicated broker/node pools | Separate workloads onto dedicated pools or clusters | Reduces contention and simplifies capacity planning | Higher resource cost and operational complexity |
| Dedicated cluster per tenant | Each tenant gets an isolated cluster | Strong isolation, independent SLOs | High cost and many clusters to manage |

Choose a shared cluster when tenants share compatible trust levels and workloads that can be governed via quotas, ACLs, and policies. Choose dedicated clusters when strict physical isolation, compliance boundaries, huge/unpredictable workloads, or non-shareable blast radii are required.

Never rely on quotas as a substitute for physical isolation when a requirement states that one tenant must never impact another under any circumstances.

## 18. Partition Placement and Leader Balance

Quotas are enforced per broker, so placement affects how quotas and capacity behave. If all hot partitions for a tenant have leaders on one broker, that broker becomes a bottleneck.

Monitor:

- `LeaderCount` and partition count per broker.
- `BytesIn`/`BytesOut` per broker and topic.
- Request latency and throttle times.
- Disk utilization/latency per log directory.
- Replica placement across racks/failure domains.
- Consumer lag per partition.

Reassignment can balance leader/replica placement, though it generates network and disk traffic. Run reassignments inside change windows with throttling while watching URP/ISR. Do not reassign broadly solely to equalize partition counts per broker if partition workloads are uneven.

## 19. Quota Throttling and Metrics to Observe

When quotas are exceeded, brokers delay requests and return throttle times in responses. Monitor both clients and brokers:

| Metric/signal | Component | Meaning |
|---|---|---|
| `produce-throttle-time-avg/max` | Producer client | Duration producer is throttled |
| `fetch-throttle-time-avg/max` | Consumer client | Duration fetch is throttled |
| Produce request throttle time | Broker | Throttling applied to produce requests |
| Fetch request throttle time | Broker | Throttling applied to fetch requests |
| `BytesInPerSec` / `BytesOutPerSec` | Broker | Actual throughput |
| `RequestHandlerAvgIdlePercent` | Broker | Request handler idle capacity |
| `RequestQueueTimeMs` | Broker | Request queue pressure |
| Consumer lag | Consumer group | Backlog may grow when consumer is throttled |
| Producer bufferpool wait | Producer | Client-side backpressure |

Exact JMX metric names and exporter conventions depend on Kafka/client versions. Inspect live MBeans and metric catalogs before configuring alerts.

### Distinguishing Quota Throttling from Broker Saturation

| Observation | Likely cause |
|---|---|
| Throttle time rises, broker has idle capacity, client throughput hits quota | Quotas working as designed |
| Throttle time is low, yet request latency and queue time are high | Broker saturation or slow dependency |
| Consumer lag grows, fetch throttle time rises | Consumer quota may be capping read rate |
| Producer retries/errors rise while throttle time stays flat | Likely network, timeout, ISR, or broker error |
| Only one broker throttles heavily | Partition leader placement or traffic skew |

Do not raise a quota solely because throttle time appears. First verify whether the tenant is exceeding its agreed allocation or whether the quota was set too low for an approved workload.

## 20. Tenant Onboarding

An onboarding workflow should automate repeatable steps:

1. Collect tenant ID, owner, environment, and use case.
2. Define principals/service accounts and authentication mechanisms.
3. Provision ACLs scoped to the tenant's topic/group namespace.
4. Provision topics via workflow rather than letting clients auto-create topics outside policy.
5. Set partition counts, RF, min ISR, retention, and cleanup policies.
6. Assign quota profiles for producer and consumer workloads.
7. Apply client ID conventions.
8. Set up dashboards, alerts, and ownership labels.
9. Run smoke tests: verify permitted access succeeds and out-of-scope access fails.
10. Measure baselines and verify capacity headroom before ramping traffic.

Provisioning records should capture tenant, principal, topic list, group list, quota scope/values, owner, approval ticket, and exception expiry timestamps.

## 21. Adjusting Quotas as Workloads Change

Review quotas when:

- A tenant increases throughput or adds consumer groups.
- Record sizes or compression ratios shift.
- Retention or replication factor increases.
- Partition leaders shift to different brokers.
- Batch replays/backfills are added.
- Migrations or incident recoveries run.
- Tiers or SLOs change.

Change workflow:

1. Measure baseline and workload forecast.
2. Check headroom per broker, not just cluster totals.
3. Assess impact on disk, network, replication, and neighboring tenants.
4. Propose new quotas and effective schedule.
5. Update via Admin API/CLI through change control.
6. Read back effective quotas.
7. Monitor throttle times, p99 latency, lag, ISR, and broker resources.
8. Roll back if guardrails are breached.

Quota exceptions should carry expiration dates. Without scheduled reviews, temporary overrides silently become permanent unbudgeted load.

## 22. Fairness and Noisy Neighbors

Quotas restrict a single identity from monopolizing throughput, yet fairness is not automatic. If one tenant uses many principals or client IDs with separate quotas each, the tenant's aggregate usage can exceed its budget.

Guidelines:

- Bind quotas to trustworthy tenant principals.
- Track aggregate tenant quotas in an inventory.
- Limit unnecessary service accounts and client identities.
- Enforce default quotas so new workloads are never unlimited.
- Track total traffic per tenant, not just per individual client.
- Balance leaders/partitions to avoid hot brokers.
- Reserve capacity for replication, recovery, and the control plane.

Do not sum nominal quotas into cluster capacity without accounting for concurrency and per-broker enforcement. If total allocated quotas exceed sustainable capacity, multiple tenants will throttle simultaneously during concurrent peaks.

## 23. Offboarding Tenants and Reclaiming Resources

When a tenant retires:

1. Confirm with the owner and agree on retirement timing.
2. Stop producer, consumer, Connect, and Streams workloads.
3. Export offsets, configurations, or data that must be archived.
4. Verify retention, legal holds, and backups.
5. Revoke ACLs and credentials per security procedure.
6. Remove explicit quotas and verify the tenant reverts to defaults or has zero active clients.
7. Delete topics only after separate approval and recovery sign-off.
8. Clean up dashboards, alerts, catalogs, and ownership metadata.

Do not delete topics just because a tenant's quota was removed. Do not delete quotas before verifying clients are stopped; active clients could fall back to default quotas and cause unexpected load.

## 24. Practice Lab: Setting Up Two Tenants Sharing a Cluster

Build a lab with two tenants, `commerce-a` and `commerce-b`, each with its own principal, producer, consumer, and topic namespace.

1. Create distinct principals/service accounts for each tenant.
2. Create topics `commerce-a.orders` and `commerce-b.orders`.
3. Grant ACLs so tenant A can only write/read topic A and tenant B only topic B.
4. Configure different producer byte quotas for the two users.
5. Configure consumer byte quotas and request percentage quotas.
6. Set default quotas for users/clients without explicit profiles.
7. Launch producers with explicit client IDs and produce concurrently.
8. Observe producer throttle times and broker `BytesInPerSec`.
9. Launch continuous consumers and observe fetch throttle times and consumer lag.
10. Update quotas in the lab and verify effective values with `--describe`.
11. Test tenant A attempting to access topic B; verify ACLs deny access despite remaining quota.
12. Delete quota overrides and verify defaults take effect.
13. Compare traffic when partition leaders are evenly spread versus concentrated on one broker.

Run load tests, quota stress tests, and ACL experiments only in lab clusters. Never test experimental tenant credentials on production clusters.

## 25. Production Checklist

- Every tenant has an owner, principal, and clear namespace.
- Authentication issues stable principals; client IDs only classify workloads.
- ACLs restrict topics, groups, and resources per tenant.
- Quotas are configured at appropriate user/client scopes.
- Default quotas protect against unprofiled workloads.
- Quota resolution and per-broker enforcement semantics for your Kafka version are understood.
- Total quota allocations fit within a capacity budget with headroom.
- Producer, consumer, and request percentage quotas are evaluated separately.
- Policies govern topic count, partition count, RF, retention, and message sizes.
- Leader/replica placement avoids creating broker hotspots.
- Throttle times, bytes in/out, request queues, lag, and ISR are monitored.
- Quota exceptions carry owners, tickets, and expirations.
- Quota changes include readback verification, monitoring, and rollback plans.
- Dedicated clusters are used when isolation needs exceed quotas/ACLs.
- Tenant onboarding, review, and offboarding processes are documented.

## 26. Common Misconceptions

- **Kafka has a native tenant object:** tenants are logical constructs built by platforms using principals, ACLs, namespaces, and quotas.
- **Quotas replace ACLs:** quotas regulate rates; ACLs control resource access.
- **Client ID is a security identity:** clients declare their own `client.id`; authenticated principals establish identity.
- **Quotas are a single cluster-wide limit:** quotas are enforced per broker; total throughput depends on brokers and partition placement.
- **Quotas guarantee minimum CPU:** request percentage caps request handler time, not CPU core reservations.
- **Consumer quotas bind directly to group ID:** standard client quotas key on user/client ID; group ID is not a default scope.
- **Quotas cap topic/partition counts:** provisioning policies are required to govern those resources.
- **Throttling is always an error:** throttling can be normal cluster protection operating within allocation rules.
- **Raising quotas always fixes lag:** brokers, partition skew, downstream systems, or consumer processing may be the real bottleneck.
- **Deleting a quota blocks the client:** the client falls back to default or broader-scope quotas.
- **Replication factor only affects disk:** RF also increases replication network traffic and follower I/O.
- **Shared clusters with quotas provide hard isolation:** quotas do not completely isolate CPU, RAM, disk, or failure domains.

Tenant management in Kafka combines identity, access control, quotas, and capacity governance. Principals identify workloads; ACLs restrict resources; quotas regulate throughput and requests; provisioning policies govern topics, partitions, retention, and replication. Preventing noisy neighbors requires measuring load per tenant and per broker, preserving headroom for peaks and recovery, controlling exceptions, and choosing dedicated clusters when hard isolation is necessary.
