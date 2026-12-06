# Compatibility with Latency, Data Replication, and Shared Dependencies

Deploying an application across multiple sites reduces latency for users in different regions and increases the ability to maintain service when one site fails. However, having multiple sites does not automatically create a highly available system. Sites must coordinate on data, application versions, traffic routing, and shared dependencies. A site may still have healthy processes yet fail to serve transactions because it must call a remote database, wait for replication, or depend on a central service experiencing an outage.

When designing a multi-site deployment, evaluate three factors simultaneously: **inter-site latency**, **how data is replicated and synchronized**, and **dependencies external to each site**. These factors directly affect user experience, consistency, RTO/RPO, and failover procedures. In DEVOPS_DEPLOYMENT_FUNDAMENTALS, understanding these constraints helps choose a topology, rollout approach, and recovery plan aligned with the application's characteristics.

## 1. What problem does multi-site deployment solve?

A site can be a cloud region, data center, independent availability zone, or an infrastructure cluster at a geographic location. Multi-site deployment typically aims to:

- Reduce network round-trip time by serving users from a site closer to them.
- Maintain service when a site or a network path fails.
- Distribute load and increase overall capacity.
- Meet regional data storage or processing requirements.
- Support maintaining each site without stopping the entire service.

These goals can conflict. Serving data writes at the site closest to the user lowers latency, yet if the same record is written at multiple sites, conflict resolution is required. Using a single primary database at one site simplifies write ownership, yet other sites incur latency when writing over cross-region networks.

Therefore, define the priority objectives per workload: low latency, strong consistency, ability to keep accepting writes during inter-site disconnects, or recovery with near-zero RPO. No single topology is optimal for every application.

## 2. Common multi-site topologies

### Active-passive

One primary site serves traffic, while a standby site is maintained in a ready or warm-standby state. Data is replicated from the primary site to the standby site. When the primary site can no longer serve, the system shifts traffic and may promote the standby database or services.

The advantage is relatively clear write ownership and fewer data conflicts. Limitations include the standby site potentially not being tested under real load, failover time depending on data promotion and routing updates, and standby capacity possibly being insufficient if kept at a minimal level.

### Active-active

Multiple sites receive traffic and process requests concurrently. This model can reduce latency and utilize capacity across multiple regions. However, concurrent data writes, caches, sessions, queues, and shared dependencies require clear semantics.

Active-active does not necessarily mean all data is freely written at every site. Write ownership can be partitioned by tenant, region, account, or data type to reduce conflicts.

### Read-local, write-home

Users read data from the nearest replica, while write operations are sent to the site or shard owning the data. This model lowers latency for reads, yet writes may be slower due to cross-region round trips. Read replicas can also lag behind, so consumers must tolerate stale reads or route to the authoritative source when read-after-write is required.

### Sharded or regional ownership

Data is partitioned by tenant, region, or a business key. Each shard has a site or group of sites responsible for writes. This reduces conflicts and keeps data near where it is used, yet requires consistent routing, shard migration procedures, and handling when the site owning a shard fails.

| Topology | Characteristics | Considerations |
|---|---|---|
| Active-passive | One primary serving site, others on standby | RPO, promotion time, and standby capacity |
| Active-active | Multiple sites serve simultaneously | Conflict resolution, consistency, and shared dependencies |
| Read-local/write-home | Local reads, writes routed to owning site | Write latency and replication lag |
| Sharded/regional ownership | Each region owns a subset of data | Routing, shard migration, and per-shard failover |

## 3. Cross-region latency and latency budgets

Every synchronous call across an inter-region network adds round-trip time (RTT) to processing time. A request may pass through a gateway, service A, service B, and a database; if each step calls a distant site, total latency can grow rapidly.

When analyzing latency, separate:

- CPU processing time within services.
- Connection, DNS, and TLS wait times.
- Network RTT between the client and the site.
- Network RTT between services or databases across different sites.
- Wait time for replication or quorum.
- Retry and backoff durations.

For example, an API has a p95 budget of 300 ms. If each request makes three synchronous cross-region calls taking 70 ms RTT each, round trips alone consume roughly 210 ms before application processing. If one call retries, the budget can be exceeded.

Ways to reduce latency:

- Co-locate services and dependencies that frequently call each other in the same site when possible.
- Keep request paths short; limit synchronous cross-region call chains.
- Use caches close to users for data that can tolerate staleness.
- Batch multiple operations or process asynchronously where appropriate.
- Use connection pooling and safe connection reuse.
- Set timeouts according to the total budget, avoiding excessively long per-hop timeouts.
- Propagate deadlines across services so dependencies do not continue processing after the caller has timed out.

Do not optimize latency by skipping data validation or weakening consistency without assessing business impact.

## 4. Locality of applications and dependencies

A site delivers latency benefits only when critical components on the request path are also nearby. If the frontend/API runs in site A while every request calls a database, identity provider, or message broker in site B, users still suffer cross-region latency.

Map dependencies by site:

- Which services run at each site?
- Which database or shard is authoritative?
- Are caches local or shared?
- Where are message brokers and consumers placed?
- Do identity, authorization, and key management have nearby endpoints?
- Do DNS, service discovery, configuration, and secrets depend on a central control plane?
- Can the observability pipeline receive telemetry when a site is isolated?

Synchronous dependencies on the critical path must be prioritized for locality. For dependencies that cannot be placed at every site, measure actual latency and define behavior when inter-region connectivity is disrupted.

## 5. Synchronous and asynchronous data replication

Replication keeps data across sites aligned according to a defined mechanism.

**Synchronous replication** generally confirms a transaction only after one or more replicas acknowledge the write under quorum or policy conditions. This reduces the risk of losing acknowledged data, yet adds latency and makes write availability dependent on inter-site connectivity. If a site or network link is slow, write latency rises or transactions may be rejected.

**Asynchronous replication** confirms the write at the source first, then propagates changes to replicas. Write latency is lower and the source can keep accepting writes when replicas are temporarily slow, yet replicas may lack the latest data. When the source site fails before changes replicate, some acknowledged data may be lost.

| Property | Synchronous | Asynchronous |
|---|---|---|
| Write latency | Can be higher waiting for cross-site confirmation | Usually lower without waiting for replicas |
| Replica freshness | Follows configured commit/quorum conditions | Subject to replication lag |
| Write availability on disconnect | May be restricted if quorum is not met | Source site can keep accepting writes |
| Data loss risk on failover | Lower if commit policy guarantees replica acknowledgment | Unreplicated changes can be lost |
| Primary challenges | Latency and availability when quorum fails | Stale reads, lag, and non-zero RPO |

Exact semantics depend on database technology and configuration. The term "synchronous" does not automatically mean every site holds a durable copy before the client receives success; understand the platform's quorum, durability, and failure model.

## 6. Replication lag and stale reads

Replication lag is the delay between a change at the source and when a replica can read that change. Lag can rise due to network congestion, high write rates, under-provisioned replicas, large transactions, or stopped replication consumers.

If the application reads from a nearby replica, a user might create an order at site A and then query at site B without seeing that order yet. That is a stale read. Applications must determine which flows tolerate delayed data and which require read-after-write consistency.

Common mitigations:

- After writing, route related reads back to the primary or authoritative site for a short window.
- Return a version/commit token so consumers require replicas to have applied at least up to that point.
- Read from replicas only when replication lag is within acceptable thresholds.
- Use session affinity or regional ownership for multi-step workflows.
- Surface syncing status if the business allows eventual consistency.
- Alert or stop using a replica when lag exceeds thresholds.

Do not measure only average replication lag. Track p95/p99, age of the oldest unapplied change, queue/backlog depth, and catch-up time after traffic spikes.

## 7. Conflict resolution and write ownership

In active-active, two sites can update the same record before receiving each other's changes. The system needs rules to determine the final state.

Several strategies:

- **Single-writer per record/shard:** each record or shard has one write owner. Other sites forward writes to the owner.
- **Version check/optimistic concurrency:** updates succeed only if the current version matches the version the client read.
- **Last-write-wins:** selects a change based on timestamps or version ordering; simple, yet can lose valid updates if clocks or tie-breaking rules are unreliable.
- **Application-level merge:** combines fields using business rules, such as summing counters or merging sets.
- **Conflict queue/manual resolution:** holds conflicts for dedicated handling rather than picking one value automatically.

Not all data can be merged automatically. Two bookings for the same resource, two payment transactions, or two order state transitions may require business ordering and invariant checks. Choosing last-write-wins for financial data without idempotency and auditing can lose transactions.

Write ownership must be explicitly defined by tenant, shard, region, or data type. When transferring ownership, use a fencing or epoch process so the old site cannot continue writing after the new site is promoted.

## 8. Network partitions and split-brain risk

A network partition occurs when sites cannot communicate with one another even though each site is still running. If both sites assume they are primary and keep accepting writes, the system can create split-brain: two independent data histories that are hard to merge.

Mitigations:

- Use quorum or consensus when a consistent leader decision is required.
- Use fencing tokens/epochs to prevent an old leader from continuing to write after failover.
- Restrict write ownership clearly.
- Reject or queue operations that cannot guarantee consistency during disconnects.
- Establish reconciliation procedures before reopening writes across multiple sites.

Do not rely solely on local health checks to promote a standby site. Site A failing to respond from site B's perspective does not prove A is down; it could be a one-way network fault. Failover procedures must verify quorum, data ownership, and the ability to stop the old primary from writing.

## 9. Shared dependencies can become common points of failure

Multiple sites may still depend on a central service. When that dependency fails, every site loses the ability to serve a feature simultaneously, undermining the benefits of multi-site.

| Shared dependency | Risk when shared | Ways to reduce dependence |
|---|---|---|
| Single-site primary database | Other sites incur latency and depend on cross-region links | Local replicas, sharding, or explicit write ownership |
| Identity provider | Cannot log in/authenticate when central endpoint fails | Regional endpoints, bounded token/key caching, and outage procedures |
| Central message broker | Background work from all sites funnels to one point | Regional brokers/clusters, controlled replication and routing |
| DNS or service discovery | Cannot resolve endpoints when control plane fails | Multi-region resolvers, appropriate cache TTLs, and fallback endpoints |
| KMS/secrets service | Cannot fetch keys/secrets when a site is isolated | Policy-compliant regional key access and time-bounded secure caching |
| Configuration/control plane | Sites cannot receive config changes | Last-known-good cache, versioned config rollouts, and offline procedures |
| Artifact registry | New sites cannot pull images when central registry fails | Regional artifact replication/caches and digest pinning |
| Observability backend | Loses ability to send telemetry or query centrally | Local buffering, store-and-forward, and independent management paths |

Not every dependency needs full replication. Identify which dependencies are on the critical path, which can be cached, which can operate degraded, and which require an independent fallback.

## 10. Designing graceful degradation when a dependency disconnects

If a shared dependency is temporarily unavailable, the application can:

- Continue serving functions that do not rely on that dependency.
- Use cached or last-known-good data within acceptable freshness bounds.
- Queue work for later processing if business rules permit.
- Fail fast on operations needing strong consistency instead of waiting on long timeouts.
- Reduce concurrency and retry with backoff to avoid overwhelming the dependency upon recovery.
- Display clear degraded status to users or operators.

Graceful degradation must follow business rules. Product info caches may tolerate several minutes of staleness, whereas stale authorization data should not be used too long if revoked permissions risk being honored. Never use fallbacks to bypass authorization checks or record unreconcilable transactions.

## 11. Traffic routing across sites

Traffic can be routed by geography, latency, health, weighted policies, or tenant ownership. DNS steering, global load balancers, anycast, and application-level routing differ in convergence speed and controllability.

When designing routing, determine:

- Which sites are permitted to receive traffic for each service or tenant?
- Do health checks verify process health, readiness, or essential dependencies too?
- How long are failure detection time and traffic switch time?
- How do DNS TTL, connection reuse, and client caching affect failover?
- How are active sessions or open workflows handled during a site switch?
- Can traffic return to the old site automatically or does it require approval?
- Does routing preserve data locality and residency policies?

Site health should reflect real serving capability. A site with healthy processes that cannot reach the authoritative database may need to avoid write traffic. Conversely, if an optional dependency fails, the site may still serve other functions.

## 12. Failover and failback

**Failover** transfers workloads or traffic from a failing site to another site. Before executing, verify the target site has capacity, the right artifacts/configs, sufficiently fresh data, and safely transferred write ownership.

A failover sequence can include:

1. Determine that the source site cannot serve and define the fault scope.
2. Prevent the old primary from receiving writes if split-brain is a risk.
3. Verify replica lag, commit positions, or recoverable data.
4. Promote the standby site per database/platform procedures.
5. Confirm fencing/epoch and new write ownership.
6. Shift traffic incrementally and run smoke tests.
7. Monitor latency, error rates, replication, and business metrics.

**Failback** returns traffic or workloads to the original site after it recovers. Do not merely flip routing back to the old site. First synchronize data in the reverse direction, verify schemas/versions, establish the new owner, and ensure the old site retains no error state. Failback can be executed as a controlled migration rather than an instantaneous reversal.

## 13. RTO, RPO, and acceptance criteria

Multi-site architectures need concrete recovery targets:

- **RTO (Recovery Time Objective):** the maximum desired time to restore functionality to an acceptable level.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss upon recovery, typically expressed in time or data checkpoints.

Active-passive with asynchronous replication can have an RPO greater than 0 if the primary fails before replicas receive all changes. Synchronous/quorum replication can lower RPO, yet ties write latency and availability to inter-site networking. RTO also depends on detection, fencing, promotion, routing, startup, and verification.

Set RTO/RPO by data type and function. A read dashboard can tolerate delayed data; payment transactions or access permissions require stricter semantics. Do not publish one blanket RPO for the entire system if datastores use different replication mechanisms.

## 14. Rolling out versions across multiple sites

Multi-site deployments must avoid letting incompatible versions write to shared data or exchange messages with mismatched schemas.

A safe workflow can be:

1. Verify artifact digest and compatibility with active schemas/APIs/messages.
2. Expand data structures before rollout if needed.
3. Deploy to a canary site or low-risk site first.
4. Run smoke tests and monitor logs, metrics, traces, and replication lag.
5. Expand to the next site once guardrails pass.
6. Maintain compatibility between old and new versions during parallel rollout.
7. Contract/delete old structures only after all sites and consumers have migrated.

If sites use GitOps, ensure desired state and revisions are promoted under control. If using push pipelines, deployment plans must specify site order, target IDs, and per-site completion status. Do not let a pipeline blindly retry applying the same change to a site already in a different state.

## 15. Multi-site observability

Telemetry must show which site requests and data belong to. Useful attributes include service, version, release ID, site/region, shard or tenant group, trace ID, and replication source/target.

Metrics to monitor:

- Request rate, error rate, and p50/p95/p99 latency by site.
- Cross-site RTT and packet loss on critical links.
- Replication lag, backlog, apply rate, and conflict count.
- Failover/failback counts and routing convergence time.
- Connection errors, timeouts, and retries to shared dependencies.
- Capacity, queue depth, and saturation at each site.
- Ratio of requests served locally versus routed cross-region.
- Stale, duplicate, or reconciliation-needed transactions if measurable by business logic.

Overall dashboards need per-site drill-down. A system-wide average metric can hide a failing region while another remains healthy. Alerts should distinguish a site failure from a network partition or shared dependency outage.

## 16. Cross-site fault testing

Multi-site deployments must be tested under realistic failure scenarios, not only checked per site when every connection works.

Scenarios to rehearse:

- Lost connectivity between two sites while both stay running.
- Sudden outage of the primary site.
- Replication lag exceeding thresholds.
- Database replica unable to promote or missing data.
- Shared identity provider, DNS, KMS, or registry disruption.
- Routing switches sites while clients hold existing connections.
- Failback when the old site has drifted data.
- Two different application versions running concurrently during rollout.

Each drill must define blast radius, trigger conditions, decision makers, actions, success criteria, and environment restoration afterward. Do not run fault injection in production without proper scope, timing, and controls.

## 17. Example: deploying Orders API across two regions

Suppose an e-commerce platform runs Orders API in region A and region B. Both sites accept read requests, while each tenant has a write-owning region to avoid two sites updating an order simultaneously. Data replicates asynchronously to the other site to serve reads near users and support recovery.

When a user creates an order in region A, the API writes to the tenant's authoritative datastore, then events replicate to region B. If the user switches to region B immediately after creating the order, a read request may hit a replica that has not updated yet. The application uses a session/commit token to route subsequent reads back to the owner or wait until the replica applies up to the required checkpoint.

During the rollout of version 4.4.0, the team deploys region A first with a portion of traffic, verifies API contracts and replication lag, and only then promotes the same artifact digest to region B. Both versions remain schema-compatible during the transition period.

If region A loses connectivity, the team does not automatically allow region B to accept writes for the same tenants based solely on health checks. They verify fencing and promote ownership by epoch so the old region A cannot keep writing when the network recovers. Once region B serves, data is reconciled and replication is re-established. When region A returns, failback happens only after syncing data and checking routing, capacity, and compatibility.

## 18. Common mistakes in multi-site deployments

**Replicating only the application, not critical dependencies:** every site still depends on a central database or identity service. Build a dependency map and identify shared failure domains.

**Assuming replication is instantaneous:** reads at nearby sites can return stale data. Measure lag and design read-after-write semantics.

**Allowing all sites to write the same data without a conflict policy:** causes lost updates or split-brain. Define write ownership, versioning, and fencing.

**Failing over based solely on local health checks:** can falsely promote during a network partition. Verify quorum, leader ownership, and ability to block writes at the old primary.

**Failing back by switching DNS immediately:** old site data may be out of sync and clients still hold old connections. Sync data, verify ownership, and shift traffic incrementally.

**Not accounting for cross-region latency in deadlines:** requests time out across hops and retries amplify load. Set latency budgets, deadline propagation, and retry limits.

**Using a single aggregated dashboard:** one site's outage is masked by the healthy site. Segment metrics and alerts by site, shard, and dependency.

**Deploying breaking schemas site by site:** old and new versions cannot operate together. Use expand–migrate–contract and compatibility testing.

**Letting a shared control plane become a single point of failure:** when the control plane fails, no site can receive configurations or artifacts. Prepare caches, regional access, or appropriate recovery procedures.

## 19. Checklist before taking workloads multi-site

Before deploying:

- Latency, availability, RTO, and RPO goals are defined per workload.
- Active-passive, active-active, read-local/write-home, or sharded topology has clear write ownership.
- Dependency map identifies critical paths and shared points of failure.
- Network RTT, timeouts, deadlines, and retry budgets have been measured.
- Replication modes, lag thresholds, consistency, and conflict policies are documented.
- Fencing/epoch or equivalent mechanism exists to prevent split-brain.
- Artifacts and schemas are compatible across versions that may run concurrently.
- Each site has verified capacity, secrets, certificates, DNS, and routing.
- Health checks distinguish process health, readiness, and reachability of required dependencies.
- Failover and failback have runbooks, owners, and verification criteria.
- Observability is segmented by site, version, shard, and dependency.
- Network partitions, site outages, replication lag, and shared dependency outages have been rehearsed.

During and after rollout:

- Deploy in the defined site order using the same tested artifact digest.
- Run smoke tests at each site before expanding traffic.
- Monitor latency, error rates, replication lag, conflicts, and shared dependency health.
- Verify routing sends requests to the right site and data owner.
- Pause rollout if a site or replication link breaches guardrails.
- Do not automatically fail over/fail back without verifying write ownership and data state.
- Record releases, sites, routing changes, replication states, and operational decisions.

Multi-site deployment improves availability only when the application, data, routing, and dependencies are engineered together around real failure domains. Evaluating cross-region latency, replication semantics, write ownership, and shared dependencies before release helps teams avoid stale reads, split-brain, and unsafe failovers. When each site is verified independently and backed by clear data/traffic transition runbooks, the system can leverage geographic benefits while preserving business correctness.
