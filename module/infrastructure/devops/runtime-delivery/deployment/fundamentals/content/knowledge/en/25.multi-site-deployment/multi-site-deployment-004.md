# Cross-Region Traffic Shifting and Limits Imposed by DNS or Data

When a region or site fails, shifting traffic to another location can restore part of the service. However, changing DNS or updating a global load balancer is not enough to guarantee the system is safe. The standby site must have compatible capacity, artifacts, and configuration; data must be sufficiently fresh with clear write authority; and existing connections, DNS caches, queues, and background tasks must also be handled.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, multi-site deployment combines routing, health checks, replication, and operational procedures to keep the service running when one location loses the ability to serve. The two limits that most often cause trouble are **DNS does not redirect instantaneously across all clients** and **data across sites is not necessarily identical at the same point in time**. Ignoring either one can send traffic to an unready site or write data to two different primaries.

This lesson covers how to choose between active-active and active-passive models, design traffic steering, understand DNS TTL and caching, evaluate replication/consistency, plan RTO/RPO, execute failover with fencing, and perform controlled failback.

## 1. Goals and scope of multi-site deployment

A system can run across multiple sites to meet one or more objectives:

- **Availability:** continue serving when a site or region experiences an outage.
- **Disaster recovery:** recover service after a major outage at the primary location.
- **Latency:** direct users to an endpoint closer to them.
- **Capacity:** distribute load across multiple sites.
- **Maintenance:** shift traffic prior to maintaining a site.
- **Data locality:** process or store data within permitted regions.
- **Resilience:** reduce dependence on a single network, facility, or provider.

These goals can conflict. Routing users to the nearest site may be inappropriate if their data is permitted to be stored only in one region. Active-active increases availability, yet complicates data writes and conflict handling. Synchronous replication reduces data loss, yet increases latency and depends on cross-region links.

Therefore, the design must clearly identify protected services, failure domains, data types, recovery requirements, and acceptable disruption levels.

### Failure domains to consider

- A process or container.
- A node or rack.
- An availability zone.
- A site or data center.
- A region or cloud region.
- A provider, backbone, or DNS provider.
- The control plane managing routing or deployments.
- Shared identity systems, secret managers, or registries.

Two sites with different names that share a DNS provider, an identity endpoint, or a network gateway can still share a failure domain. Multi-site is only meaningful when critical dependencies are analyzed together.

## 2. Terminology: site, region, primary, and secondary

- **Site:** a specific deployment location, such as a data center or infrastructure cluster.
- **Region:** a geographic/cloud region that may contain multiple availability zones.
- **Primary:** the site currently holding the main role for a function, such as accepting data writes.
- **Secondary:** a standby or auxiliary site, which may sit in standby or serve a portion of traffic.
- **Failover:** transferring a role or traffic away from a failed site to a site capable of continuing service.
- **Failback:** returning the service or primary role to the original site after that site has recovered and synchronized.
- **Traffic steering:** deciding which endpoint/site receives a request.
- **Replication lag:** the delay between a change written at the source and that change applied at the target.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, typically expressed as the time window of data that could be lost.
- **RTO (Recovery Time Objective):** the target time to restore service after an outage.

RPO and RTO are design targets, not automatic guarantees. They must be measured via drills and actual operational data.

## 3. Choosing active-active or active-passive

The two common models have distinct characteristics.

### Active-passive

One site serves primary traffic; the other is maintained to take over traffic when the primary fails.

Characteristics:

- The write path typically has one clear primary.
- The secondary may run in standby or maintain partial capacity.
- Configuration, artifacts, and data must be synchronized prior to an outage.
- Failover usually requires promoting the database/queue or starting workloads.
- You must verify the secondary has sufficient capacity and authority to serve.

The advantage is a simpler data ownership model. The disadvantage is that standby resources may go unused regularly and require drills to avoid discovering configuration errors at failover time.

### Active-active

Multiple sites receive traffic concurrently during normal operation.

Characteristics:

- Traffic is distributed across multiple sites.
- Each site needs appropriate capacity and dependencies.
- Data may be written across multiple sites or partitioned by write ownership.
- Consistency, conflicts, duplicates, and event ordering must be handled.
- When one site fails, the remaining sites must handle the shifted traffic.

The advantage is regular resource utilization and potentially faster traffic failover. The disadvantage is higher data and operational complexity; two sites accepting traffic does not mean every database is safe under multi-writer operation.

### Comparison

| Criterion | Active-passive | Active-active |
|---|---|---|
| Normal traffic | Primarily at primary | Multiple sites serve simultaneously |
| Data writes | Usually single primary | Single writer or multi-writer with conflict mechanisms |
| Reserve capacity | May sit idle | Utilized in day-to-day operations |
| Failover | May require promotion and traffic shift | Usually reduces weight/removes failed site, yet data must stay safe |
| Data complexity | Usually lower | Higher with multi-site writes |
| Cost | May be lower, though standby must still be maintained | May be higher due to multiple active sites |
| Best suited for | DR, systems with a single write authority | Partitionable workloads or supporting data models |

Do not choose active-active solely to lower latency. If data requires a global write order or strict transactions, a multi-writer model may introduce more risk than benefit.

## 4. Global traffic steering architecture

Traffic steering can be implemented across multiple layers:

1. **DNS-based routing:** DNS returns the address of the site selected by policy.
2. **Global load balancer:** a layer distributing traffic to regional endpoints by health, latency, or weight.
3. **Anycast routing:** multiple sites advertise the same IP address; network routing directs clients to an appropriate point.
4. **Application-level routing:** the application or gateway selects a region based on tenant, data locality, or policy.

~~~mermaid
flowchart TD
    U[User / client] --> G[Global traffic steering]
    G --> H{Which site is eligible?}
    H -->|Primary healthy| A[Site A / Region A]
    H -->|Failover or policy| B[Site B / Region B]
    A --> LA[Regional load balancer]
    B --> LB[Regional load balancer]
    LA --> AA[Application instances]
    LB --> AB[Application instances]
    AA --> DA[(Data service A)]
    AB --> DB[(Data service B)]
    DA <-->|Replication / consistency protocol| DB
~~~

The diagram is illustrative. A real system may use DNS, a global load balancer, or Anycast; the data topology may be single-primary, replicated standby, or partitioned by tenant.

### Distinguishing control plane and data plane

- **Control plane** decides routing, DNS configuration, health policies, and site status.
- **Data plane** processes actual requests, connections, replication, and traffic.

The control plane may report that DNS has updated while resolvers/clients still use old addresses. Likewise, a global load balancer may stop sending new connections to a failed site, yet existing open connections persist until timeout or closure.

Failover plans must verify behavior in the data plane, not just configuration status in the control plane.

## 5. DNS-based traffic steering

DNS can answer a hostname query with one or more IP addresses. DNS systems can use health checks, weights, geography, or policies to determine responses.

Common types:

- **Failover records:** return the primary address when healthy, switching to secondary when primary fails the health policy.
- **Weighted responses:** distribute response ratios across endpoints.
- **Geolocation routing:** choose an endpoint based on the identified resolver/client location.
- **Latency-based routing:** choose the endpoint with lower estimated latency.
- **Multi-value responses:** return multiple addresses for clients to choose from or try sequentially.

DNS routing does not directly control individual HTTP requests. It provides name resolution; subsequent behavior depends on resolvers, clients, connection pools, and application protocols.

### DNS is not an instantaneous failover mechanism

After authoritative DNS changes, other components can continue using stale answers:

- Recursive resolver caches.
- ISP or enterprise DNS caches.
- OS resolver caches.
- Runtime or application DNS caches.
- Browser or SDK caches.
- Connection pools keeping open TCP/TLS connections.
- Clients using hardcoded IP addresses or private caches.

Therefore, actual failover time can exceed the configured TTL. Some resolvers also serve stale answers during outages according to their own policies.

## 6. TTL and DNS cache limits

TTL (Time To Live) is the duration a resolver is permitted to cache a DNS record before needing to re-query the authoritative server under DNS rules.

For example, a 60-second TTL means the record is published with a 60-second cache lifetime; it does not guarantee every client will switch endpoints within exactly 60 seconds.

### Why lowering TTL does not solve everything

- Resolvers may have already cached the old record before TTL was lowered.
- Some clients cache DNS longer than expected.
- Application runtimes have their own DNS caches.
- Connection pools do not re-resolve DNS on every request.
- TCP keepalive or HTTP/2 connections can keep reusing old sockets.
- Clients may retry the same IP rather than re-resolving.
- Resolvers may enforce minimum TTLs or serve-stale policies.

If you want to lower TTL before a planned change, lower it early enough so old caches expire prior to the switch. Lowering TTL during an incident does not flush caches that already received a long TTL beforehand.

### Overly low TTL also carries costs

Low TTL increases DNS query volume and load on authoritative/recursive infrastructure. It also does not guarantee faster failover if clients hold long-lived connections or maintain private caches.

Select TTL based on DNS capacity, client behavior, RTO targets, and connection models. Measure actual cutover time in drills.

### Negative caching

If a resolver receives NXDOMAIN or NODATA, negative answers can also be cached per negative caching rules. Creating a record right after clients have cached a negative answer does not mean clients will see the record immediately.

Avoid deleting records to simulate failover unless policies and cache behavior are well understood.

## 7. Health checks for DNS and global load balancers

Health checks must determine whether a site is truly eligible to receive traffic.

Check types:

- **Liveness:** the process is alive and not hung.
- **Readiness:** the instance can accept new requests.
- **Dependency readiness:** mandatory dependencies meet minimum thresholds.
- **Synthetic transactions:** a representative business flow completes successfully.
- **Regional health:** external checks from outside the site to detect network or routing failures.

### Avoiding overly shallow health checks

An endpoint returning HTTP 200 when the database has lost connectivity can cause DNS to keep sending traffic to a site unable to serve business operations. Conversely, if health checks depend on a globally failing shared dependency, all sites could be pulled out simultaneously even though some functions still work.

Design health policies by function:

- Check the actual path of critical requests.
- Distinguish local failures from global shared dependency failures.
- Set reasonable timeouts and thresholds.
- Require multiple failures before marking unhealthy for transient errors.
- Verify endpoints from multiple vantage points.
- Provide stable health recovery hysteresis before returning a site to service.

### Health checks and traffic admission

A site should receive traffic only when the application, data, and dependencies are all ready. A Ready Pod does not prove a Ready region. Regional readiness must evaluate capacity, database role, replication state, secrets, certificates, routing, and background tasks.

## 8. Global load balancers and Anycast

Global load balancers can steer traffic at the HTTP/TCP layer and generally offer better control over new connections than pure DNS.

Policies may include:

- Health-based failover.
- Weighted routing.
- Latency-based selection.
- Geo-based routing.
- Header/path/tenant-based routing.
- Connection draining.
- Circuit breaking or outlier detection.

However, global load balancers still have limits: existing open connections, stateful sessions, dependencies, and data do not automatically move with traffic.

Anycast advertises the same IP address from multiple locations and relies on network routing to carry traffic to a site. When a route or site fails, BGP changes can shift traffic, yet convergence times and upstream network behavior are not always deterministic. Anycast fits certain stateless or edge services; it does not replace data consistency protocols.

## 9. Connection draining and session affinity

Once new traffic stops going to the old site, existing requests or connections may still continue.

Determine:

- Maximum allowed runtime for a single request.
- Keepalive and HTTP/2/gRPC connection lifetimes.
- WebSocket or streaming connections.
- Session affinity/sticky sessions.
- In-flight background requests or uploads.
- Client retry behavior.
- How non-idempotent requests are handled.

### Graceful connection draining

A typical procedure includes:

1. Stop accepting new connections at the old site.
2. Mark endpoints no longer Ready for new traffic.
3. Wait for in-flight requests to finish within bounds.
4. Signal connection closure or let clients reconnect.
5. Upon drain timeout expiration, terminate remaining connections per policy.
6. Verify retried requests do not cause duplicate side effects.

If session state exists only in one site's memory, switching DNS may move clients to another site without their sessions. Use a shared session store, stateless tokens, or controlled session migration mechanisms.

## 10. Replication: is data available at the standby site?

Shifting traffic is only safe if the target site has the right data and role. Replication can be:

- **Synchronous replication:** transactions are confirmed only per system semantics once replicas receive/commit data.
- **Asynchronous replication:** primary confirms first, replicas receive changes afterward.
- **Semi-synchronous/quorum-based:** wait for a number of replicas or quorum per protocol.
- **Log shipping/CDC:** transfer transaction logs or change events.
- **Snapshot/backup restore:** restore data from snapshots or backups.

Mechanisms and guarantees depend on the database or storage engine. "Replica healthy" does not mean "replica has received every latest transaction."

### Replication lag

Lag can be measured by:

- Time behind primary.
- Log sequence number/replication offset.
- Unapplied transaction count.
- Watermark distance.
- Age of the newest event at the replica.

For event-driven systems, measure both consumer lag and unprocessed message counts. A database replica with low lag while queue consumers are stopped can still leave business state incomplete at the standby site.

### RPO and replication mode

- Async replication typically has an RPO greater than 0 during sudden outages.
- Sync replication can reduce RPO, yet increases write latency and may reduce availability when links/replicas fail to reach quorum.
- Snapshot/backup restore typically has an RPO tied to backup schedules and log archives.

RPO must be calculated from actual data at risk of loss under failure modes, not inferred solely from technology names.

## 11. RTO and RPO must be tied to each workload

An organization can have multiple different RTO/RPO targets:

| Workload/data | Target RPO | Target RTO | Notes |
|---|---:|---:|---|
| Read-only catalog | Short-term stale data acceptable | Short | Can be served from caches/replicas |
| Order write path | Very low | Short to medium | Needs transaction protection and idempotency |
| Analytics | Can be larger | Can be longer | Can be rebuilt from events/sources |
| Session/cache | Partially regenerable | Short | Depends on login/session model |
| Audit/financial ledger | Very low or 0 per policy | Per business requirements | Requires durability and reconciliation |

The targets in the table are qualitative examples, not universal values.

### RTO is not just DNS change time

Total recovery time can include:

- Incident detection and confirmation.
- Failover decision.
- Fencing or isolating the old primary.
- Promoting the database/queues.
- Verifying replication and consistency.
- Updating routing.
- Waiting for resolvers/clients to update.
- Draining old connections.
- Scaling workloads and warming caches.
- Running smoke tests and business verification.

DNS may update in seconds, yet the system still cannot accept writes if the database has not been safely promoted.

## 12. Consistency and cross-region read limits

Replication does not necessarily make data immediately consistent. When a client writes in region A and immediately reads from region B, it may see stale data if the replica has not yet applied the change.

Common models:

- **Strong consistency:** reads/writes follow consistent ordering per system guarantees.
- **Eventual consistency:** replicas converge if no new changes occur and replication finishes.
- **Read-your-writes:** clients read data they just wrote, potentially requiring home-region routing or carrying version tokens.
- **Monotonic reads:** clients do not see data revert to an older version within a session.
- **Causal consistency:** causal relationships between operations are preserved per specific guarantees.

Do not use the word "consistent" loosely. State explicitly the consistency guarantees at database, cache, search index, queue, and API layers.

### Read locality and stale reads

Reading from the nearest site reduces latency, yet can return stale data. You can use home regions, version watermarks, or route reads to the primary for operations requiring the freshest data.

For catalogs or infrequently changing content, brief stale reads may be acceptable. For balances, access permissions, or order statuses, stale reads can cause incorrect decisions.

## 13. Split-brain and fencing

Split-brain occurs when two sites both believe they are primary with write authority over the same data or resource. This can create two branches of history that cannot be merged automatically.

Causes may include:

- Network partition severing communication between sites.
- Health checkers seeing only one side and prematurely promoting the secondary.
- Leases/quorums not being checked.
- Old primary still running and accepting requests after traffic shifted.
- Operators manually promoting in two places.
- Automation lacking locks or fencing tokens.

### What is fencing?

Fencing prevents an old primary from continuing to write after primary authority has moved. Mechanisms can include:

- Leases or quorum-based leader election.
- Monotonically increasing fencing tokens validated by storage.
- Revoking network/storage access of the old primary.
- Stopping writers or isolating the old site per runbook.
- Database-native promotion/failover protocols.

Changing DNS alone is not fencing. Old clients, background jobs, or service-to-service connections can still write to the old primary.

### Do not promote before confirming write authority

Before promoting a secondary, verify that the old primary is fenced or that a protocol guarantees parallel writes cannot occur. If unverified, prioritize keeping a safe state and executing authorized incident procedures rather than creating two primaries.

## 14. Active-active and write conflict handling

Active-active supports various data and ownership models. Not all data needs multi-master writes.

### Single writer per entity or partition

Data can be partitioned by tenant, account, or key range. Each partition has a home region responsible for writes; other regions serve reads or handle assigned tasks.

Benefits:

- Reduces conflicts.
- Simplifies write ordering.
- Allows ownership failover via protocol.
- Routes traffic by data owner.

Ownership transfers, caches, queues, and in-flight requests during transitions must be handled.

### Multi-writer with conflict resolution

If multiple sites write to the same entity, clear conflict rules are required:

- Last-write-wins with clocks/versions of appropriate semantics.
- Version vectors or causal metadata.
- Domain-specific merge functions.
- CRDTs for supported data types.
- Transaction coordinators or consensus protocols.

Timestamp-based last-write-wins is not automatically safe if clocks drift or two operations carry distinct business semantics. For instance, two debit transactions cannot be resolved simply by keeping the record with the newer timestamp.

For financial, inventory, or booking workflows, stricter ownership and transaction semantics are usually required.

## 15. Queues, schedulers, and background workers during site switches

HTTP traffic is only part of the system. Queue consumers, cron jobs, schedulers, webhooks, and workers also need failover policies.

Questions to ask:

- Are queues replicated to the standby site?
- Are consumer offsets/checkpoints synchronized?
- Can one message be processed at two sites?
- Does the scheduler use leader election, or do both sites run cron?
- Which endpoint receives webhook callbacks?
- Do outbound jobs have idempotency keys?
- Are dead-letter queues and retry policies preserved?
- Must message ordering be preserved?

If two sites run the same scheduler without a lock/lease, a task can execute twice. If queue replicas lag, the standby site may miss messages or reprocess already-completed ones.

Use consumer ownership, fencing, idempotency, and deduplication per system semantics. Do not assume changing DNS automatically transfers queue or scheduler ownership.

## 16. Caches, sessions, and cross-region dependencies

Some state lives outside the primary database:

- Session stores.
- Caches and distributed locks.
- Search indexes.
- Object storage.
- Temporary file uploads.
- Rate-limit counters.
- Feature flags.
- Secrets/certificates.
- Service discovery and config caches.

Determine whether each state is replicated, regenerated, or acceptable to lose. Caches can be warmed again, yet if a cache holds distributed locks or business state, it cannot be treated as ephemeral data.

### Cache warm-up

After failover, the new site may receive heavy traffic while caches are cold. This can overload databases or downstream services. Pre-warm caches by dataset, rate-limit requests, and scale capacity before increasing traffic.

### Session affinity

If clients are pinned to one site, failover can lose sessions or force re-login. Use shared session stores, stateless tokens, or session migration mechanisms. Balance availability, security, and user experience.

## 17. Capacity and overload when one site absorbs another site's traffic

If two sites normally split traffic 50/50, one remaining site may have to bear nearly double the traffic when the other stops serving. Capacity must be engineered for failure modes, not just normal load.

Check:

- CPU/memory and scalable replica counts.
- Database connections and write throughput.
- Cache capacity.
- Queue throughput.
- Network bandwidth/egress.
- External API quotas.
- Per-region rate limits and licenses.
- Registry/image pull capacity if scaling out is needed.
- Whether the autoscaler still works when the control plane or metric sources fail.

### Degraded mode

If capacity is insufficient for full functionality, define a degraded mode:

- Prioritize critical write or read flows.
- Disable non-core features.
- Throttle batch and background work.
- Rate-limit requests or enforce admission control.
- Cache read-only content.
- Return clear messages for temporarily paused features.

Do not shift 100% of traffic to a standby site if it cannot bear the load. Traffic steering needs appropriate weights and rate controls.

## 18. Data locality, residency, and policy

Geographic routing can conflict with data storage or processing requirements. A request from a user in country A does not mean their data may be transferred to region B.

The design must specify:

- Data classification.
- Residency requirements.
- Regions permitted to store data.
- Whether backups and replicas are permitted in other regions.
- Whether logs, traces, and telemetry contain personal data.
- Where encryption keys are managed.
- Whether failover changes where data is processed.
- Whether external processors are permitted to receive data.

If a tenant is restricted to one region, failover may require a second site within the same legal jurisdiction or a degraded mode. Do not use geolocation DNS as a data residency enforcement mechanism; policies must be enforced at the application/data layer.

## 19. Controlled failover procedure

A failover runbook must distinguish incident types and decision authority. Exact steps depend on topology, but can follow this sequence:

1. Confirm the incident and identify the failure domain.
2. Pause rollouts, config automation, or unrelated changes.
3. Identify affected services and datasets.
4. Assess whether the primary can still accept writes.
5. Read replication lag, watermarks, and expected RPO.
6. Fence the old primary or verify the protocol has revoked write authority.
7. Promote the secondary per database/queue procedures.
8. Verify single write authority and consistency.
9. Inspect workloads, secrets, certificates, configuration, and capacity at the target site.
10. Update global load balancer/DNS/traffic weights.
11. Drain connections or handle existing clients per policy.
12. Run smoke tests and safe transaction tests.
13. Monitor error rates, latency, saturation, replication, and business metrics.
14. Record timestamps, potential data loss, and decisions executed.

~~~mermaid
flowchart TD
    A[Detect site failure] --> B[Pause rollouts and determine scope]
    B --> C[Assess primary and replication]
    C --> D{Can safe write authority be verified?}
    D -->|No| E[Keep traffic restricted / incident escalation]
    D -->|Yes| F[Fence old primary]
    F --> G[Promote secondary]
    G --> H[Verify data role, lag, and consistency]
    H --> I[Verify workloads and capacity]
    I --> J[Shift traffic incrementally]
    J --> K[Smoke tests and business verification]
    K --> L[Monitor and record outcome]
~~~

### Shift traffic first or promote data first?

For active-passive write workloads, you must normally ensure the secondary has safe write authority before sending write traffic there. Shifting traffic before the database is ready can cause write failures or attempts to write to a read-only replica.

If the service is read-only and replicas can serve stale data per policy, part of read traffic may shift first. The decision depends on the data contract; do not apply one order to every service.

### Failover does not automatically mean success

After traffic shifts, verify:

- Requests reach the standby site.
- Runtimes run the right artifact/config.
- The write path works with no dual writers.
- Data lag or data loss falls within accepted RPO.
- Queue/scheduler ownership is correct.
- Error rates and business metrics pass.
- External dependencies work from the new site.

## 20. DNS failover runbook and post-change verification

A DNS runbook should specify:

- Zones and records to update.
- Current TTL and when TTL was lowered, if applicable.
- Health-check policies and thresholds.
- Primary/secondary endpoints.
- People or automation authorized to make changes.
- How to verify authoritative answers.
- How to check across multiple recursive resolvers.
- How to verify actual client traffic.
- How to roll back records if the target site is unstable.

### Checking authoritative and recursive answers

After updating a record, check the authoritative server first, then check resolvers from different networks. The two results may differ while stale caches remain active.

Use approved DNS query tools for your environment. Do not conclude failover is complete merely because one `dig` or `nslookup` command returns the new IP.

### Monitoring real traffic

Observe access logs or per-site/region metrics to see where actual requests have shifted. Tag telemetry with region/site labels. Also monitor clients still connecting to the old site and the error rate of those requests.

## 21. Failback: returning traffic to the original site

Failback is often more complex than failover because the old site may have fallen behind on data or configuration during downtime.

Do not shift traffic back merely because the old site responds to ping or Pods are Ready.

A failback procedure can:

1. Confirm the root cause of the incident has been fixed.
2. Check infrastructure, networking, registry, identity, and capacity.
3. Rebuild or update workloads to current desired state.
4. Bring the old site back in a replica/read-only role first.
5. Synchronize data from the current primary back to the old site.
6. Reconcile watermarks, transactions, and business invariants.
7. Confirm the old site has sufficient capacity and dependencies.
8. Choose a time to transfer write ownership per protocol.
9. Fence the current writer if needed and promote the new role per runbook.
10. Shift traffic incrementally, monitoring metrics and connections.
11. Retain the ability to revert to the serving site if problems arise.
12. Conclude once data consistency, workload health, and traffic stabilize.

### Avoid immediate failback after failover

If the root cause has not been resolved, bouncing traffic back and forth can cause flapping and increase risk. Keep the currently serving site as primary until a tested and approved failback plan is ready.

## 22. Example: active-passive with DNS and database replica

Suppose `orders-api` runs in Region A and Region B:

- Region A is primary, serving read/write traffic.
- Region B runs standby workloads and an async database replica.
- Global DNS returns Region A's endpoint when health policies pass.
- Data replicates from A to B.

When Region A loses connectivity:

1. Monitoring detects failures from multiple vantage points.
2. The incident commander confirms Region A cannot serve.
3. The database team checks the replication watermark in B.
4. Primary A is fenced or verified unable to continue writing.
5. Database B is promoted per procedure.
6. The application team verifies secrets, config, workloads, and connection pools in B.
7. DNS/global routing shifts traffic to B.
8. The team checks authoritative and recursive DNS answers.
9. Monitor actual traffic, error rates, latency, and order completion.
10. Reconcile transactions near the last watermark and record potential data loss under RPO.

If async replication had 20 seconds of lag at the time of the outage, some transactions acknowledged by primary A may not appear in B. Do not assume all orders transferred. Reconcile from logs/ledgers or appropriate transaction sources before closing the incident.

Numbers in this example are illustrative. Actual RPO depends on the database, replication mode, and acknowledged data at failover time.

## 23. Example: active-active by tenant home region

A SaaS platform has Region A and Region B both serving APIs. Each tenant has a home region, and data is written in that region.

- Tenants belonging to A have writes routed to A.
- Tenants belonging to B have writes routed to B.
- The other site may serve reads per consistency policy.
- Global routing picks the site closest to the user, yet application routing still respects tenant ownership.

When Region A fails:

1. Identify affected tenants from A.
2. Check replicas/backups and RPO of tenant data.
3. Fence write authority in A.
4. Transfer tenant ownership to B per lease/fencing protocol.
5. Update routing metadata for those tenants.
6. Verify idempotency and queue consumers.
7. Open write traffic by tenant batch.
8. Monitor conflicts, duplicates, and data reconciliation.

Do not change global DNS for the whole system if tenants in B are still operating normally. Tenant-based routing can shrink the blast radius, yet requires keeping ownership metadata consistent and ensuring two regions never hold write authority concurrently.

## 24. Failover drills and measuring recovery time

Multi-site plans are only trustworthy when rehearsed. An architecture diagram or untested runbook may lack necessary permissions, credentials, DNS access, or dependencies.

Drills should include:

- Site loses network while processes keep running.
- Primary database loses availability.
- Registry or identity endpoint becomes unreachable.
- DNS provider is slow or resolver caches are stale.
- Replication lag exceeds thresholds.
- One region lacks capacity.
- Queue consumers or schedulers still run at the old site.
- Failback after the site recovers.

### Measuring actual RTO

Record timestamps for each step: detect, declare, fence, promote, route, first successful request, and business recovery. Compare against target RTO to find the most time-consuming steps.

### Measuring actual RPO

Compare the last transaction/event acknowledged at the primary with data readable/writable after promotion. Evaluate data in databases, queues, object storage, and auxiliary systems.

Do not use "replication lag near 0" as sole proof without reconciling transaction commit semantics.

### Bounded drills

Start in a test environment or with a small workload. Define blast radius, rollback plan, and who has authority to stop the drill. Do not simulate failures by cutting production networks or shutting down the primary without an approved plan.

## 25. Observing multi-site health and traffic

Dashboards should distinguish per-site and system-wide states:

- Site health and readiness.
- Traffic weights and request volume by region.
- DNS answers/TTLs and resolver observations where available.
- New/existing connections and draining status.
- Error rates, p95/p99 latency, and saturation.
- Database roles, replication lag, and watermarks.
- Queue lag, consumer ownership, and scheduler leases.
- Cache hit/miss and warm-up load.
- Business transaction success and reconciliation.
- Remaining capacity after losing one site.

### Avoiding aggregations that mask errors

If Region A receives 90% of traffic and Region B receives 10%, system-wide metrics can mask failures in B or delay detection when A degrades. Always break down by site, version, tenant cohort, and request class.

### Alerting on state and impact

Example alerts:

- Site unhealthy across multiple health intervals.
- DNS answers still pointing to an excluded site.
- Replica lag exceeding the RPO budget.
- Two sites both reporting primary for the same partition.
- Remaining site exceeding capacity guardrails.
- Overlapping queue/scheduler ownership.
- Business success rate dropping after traffic shift.

Alerts for split-brain or write ownership conflicts require high severity because they can corrupt data.

## 26. Common design and operational mistakes

- **Believing TTL is the exact failover time:** resolvers and clients can hold stale answers longer.
- **Only changing DNS:** databases, queues, and sessions may not be ready.
- **Overly shallow health checks:** endpoints are green, yet business writes fail.
- **Overly deep health checks or shared dependencies:** can knock all sites out simultaneously.
- **Not fencing the old primary:** two sites write concurrently and cause split-brain.
- **Promoting replicas without checking lag:** acknowledged data may be lost.
- **Using active-active without a conflict policy:** updates overwrite each other or transactions break.
- **Testing from only one resolver:** misses caches and network differences.
- **Not draining connections:** clients keep sending requests to the old site.
- **Ignoring queues and schedulers:** jobs run twice or messages are missed.
- **Not calculating capacity when losing a site:** remaining regions become overloaded.
- **Failing back too early:** old site has not synced data or stabilized.
- **Only rehearsing traffic shifts:** fails to test write authority and data reconciliation.
- **Using geolocation routing to enforce residency:** DNS does not control all data paths and storage.
- **Not recording actual RPO:** incident reports fail to reflect lost or unverified data.

## 27. Multi-site deployment design checklist

### Architecture and failure domains

- [ ] Availability, latency, DR, and data locality goals are defined.
- [ ] Shared failure domains across sites are listed.
- [ ] Active-active or active-passive matches the data model.
- [ ] Artifacts, configs, secrets, and certificates exist at the standby site.
- [ ] Standby site has capacity for failure scenarios.
- [ ] Registry, identity, DNS, and control plane have backup plans.

### Traffic steering and DNS

- [ ] DNS/global routing policies and health checks are defined.
- [ ] TTL and negative caching are understood based on actual clients/resolvers.
- [ ] Traffic shift timing has been measured across multiple resolvers.
- [ ] Connection draining, session affinity, and retries are handled.
- [ ] Actual traffic can be verified per site.
- [ ] Data locality policies are enforced beyond DNS.

### Data and consistency

- [ ] RPO/RTO are defined per workload/data class.
- [ ] Replication mode, lag, and watermarks are monitored.
- [ ] Clear promotion and write ownership rules exist.
- [ ] Old primary has a fencing mechanism.
- [ ] Active-active has partitioning/ownership or conflict resolution.
- [ ] Queues, schedulers, object storage, and session state have recovery plans.
- [ ] Reconciliation exists for transactions/events near failover time.

### Operations and recovery

- [ ] Failover runbook has an owner and decision authority.
- [ ] Failback has a synchronization and ownership-transfer procedure.
- [ ] Capacity, autoscaling, and degraded mode have been tested.
- [ ] Dashboards display site health, traffic, lag, and business metrics.
- [ ] Actual RTO/RPO have been rehearsed and measured.
- [ ] Incident records capture timestamps, decisions, and any data loss.

## Conclusion

Cross-region traffic shifting is only one part of multi-site failover. DNS TTL and caches can keep clients hitting the old site; open connections may remain unaffected by DNS updates; replication may still lag; queues, sessions, and schedulers may still hold state at the old site. Therefore, routing, data ownership, capacity, and recovery must be designed together.

For active-passive, fence the old primary, verify replicas, and promote before sending write traffic to the standby site. For active-active, define clear ownership or conflict resolution for every data type, along with mechanisms preventing duplicate writes and split-brain. Failback must wait for the site to recover, sync data, and transfer roles per the runbook. Regular drills, measuring actual RTO/RPO, and monitoring traffic per site show operations teams how well the system can recover when one location loses its ability to serve.
