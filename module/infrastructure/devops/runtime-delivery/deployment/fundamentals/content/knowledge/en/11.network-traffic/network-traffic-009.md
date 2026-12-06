# Networking and Traffic

## Uneven Distribution, Session Affinity, and Their Impact on Observing Results

A load balancer can distribute requests across multiple replicas, yet that does not guarantee each replica receives the same number of requests or the same amount of work. Some connections stay open longer, some user sessions generate far more requests, requests carry varying processing costs, and replicas may differ in capacity. When session affinity (sticky sessions) is enabled, the same user or routing key repeatedly returns to a chosen replica, skewing load distribution even further.

Uneven distribution is not necessarily a load balancer bug. It can result from routing algorithms, connection behavior, user activity, hot data, or affinity settings. Problems arise when teams look only at service-wide request totals without breaking down metrics by replica, version, zone, or user cohort. A canary can look healthy in aggregate while a single replica saturates or one user segment suffers elevated errors.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, understanding how traffic actually distributes is essential for designing rollouts, choosing session affinity, and evaluating releases using representative data.

### 1. Request Distribution Is Not Workload Distribution

At least three distinct quantities must be observed:

- **Request count:** how many requests a replica receives and handles in a time window.
- **Connection count:** how many TCP connections or open sockets exist on a replica.
- **Workload:** resources required to process requests—reflected in CPU, memory, processing time, I/O, query count, or queue depth.

These three do not necessarily scale proportionally. One replica might receive fewer requests yet execute heavy queries or large file processing on each. Another might serve many fast cache-hit reads using minimal CPU. Dividing request counts evenly does not guarantee evenly divided load.

Example:

| Replica | Requests/min | Avg CPU time/request | Estimated CPU consumed |
|---|---:|---:|---:|
| A | 600 | 20 ms | 12 sec/min |
| B | 600 | 80 ms | 48 sec/min |
| C | 600 | 25 ms | 15 sec/min |

All three replicas receive identical request counts, yet replica B consumes several times more CPU. Looking solely at request counts would falsely suggest balanced load while B approaches saturation.

Conversely, when replicas have heterogeneous capacities, equal request counts are not even the right target. A replica with more CPU, warmer caches, or higher connection limits can handle a higher share. The goal is matching work to capacity and maintaining service quality, not forcing identical numbers everywhere.

### 2. Causes of Skewed Traffic Distribution

Common causes include:

**Long-lived connections.** L4 load balancers typically choose a backend when a TCP connection opens. If a client keeps a connection open long-term, all subsequent requests over that socket hit the same backend. A replica holding many long-lived connections stays busier even under initial round-robin selection.

**Keep-alive and multiplexing.** HTTP keep-alive reuses connections; HTTP/2 and gRPC multiplex numerous requests or streams over a single connection. Balancing only at the connection level can concentrate heavy request volume onto one replica for long stretches.

**Differing user behavior.** Some sessions send far more requests, transfer larger payloads, or trigger expensive actions. Pinning sessions to replicas turns behavioral variance into replica load imbalance.

**Unequal request costs.** Cache reads, report queries, file uploads, and payment flows consume vastly different CPU, memory, I/O, and time. Raw request counts hide this variance.

**Hot data or hot keys.** One tenant, account, product, or partition generates disproportionate traffic. When consistent hashing or affinity maps that key to a specific replica or shard, hotspots emerge.

**Heterogeneous replica capacity.** Differing machine types, CPU limits, memory, worker counts, or cache states process requests at different speeds.

**Health filtering and slow start.** Newly started or recovered replicas may enter routing at full weight before caches warm up or pools stabilize. Conversely, ejecting failing replicas concentrates remaining load onto fewer healthy endpoints.

**Retries and failovers.** A slow backend triggers client retries, multiplying requests. If retries repeatedly land on the same endpoint or small pool, load spikes further.

**Routing scope and locality.** Clients in one zone may prefer same-zone replicas. If client traffic differs across zones or one zone lacks replicas, cluster-wide distribution skews even if each zone appears locally balanced.

### 3. Load Balancing Algorithms and Their Limits

Load balancing algorithms govern how backends are chosen from eligible endpoints. No single algorithm automatically solves every form of load skew.

| Algorithm | Selection method | Strengths | Limitations |
|---|---|---|---|
| Round-robin | Cycles sequentially across endpoints | Simple, predictable when requests are uniform | Ignores processing time, live load, and connection counts |
| Weighted round-robin | Selects by configured weights | Suits heterogeneous replica capacities | Static weights may lag instantaneous load |
| Least connections | Prefers backend with fewest open connections | Useful when connection lifespans vary | One connection can carry uneven streams or workloads |
| Least requests | Prefers backend with fewest active requests | Better proxy for busyness than connection count | Does not directly measure per-request compute cost |
| Random / power of two choices | Picks randomly or chooses better of a small sample | Avoids sequential biases with low overhead | Quality still depends on load signal accuracy |
| Latency/EWMA-based | Prefers endpoints with lower observed latency | Avoids slowing backends | Sensitive to request mix and can cause feedback loops |
| Consistent hashing | Maps keys stably to endpoints | Preserves key affinity and limits remapping on churn | Hot keys create hotspots; membership changes still move some keys |

Round-robin balances selection counts only when endpoints and choices stay relatively steady; it does not equalize completions, CPU, or latency. Least connections also skews when one HTTP/2 socket carries hundreds of active streams while another sits nearly idle.

Some load balancers balance L4 connections, while L7 proxies pick backends per request or stream. Clarify the balanced unit—packet, connection, request, stream, session, or key—because that unit dictates how distribution numbers must be read.

### 4. How Long-Lived Connections and Multiplexing Affect Balance

At the TCP layer, backends are normally chosen at connection setup. If a client opens a socket and sends many requests via keep-alive, those requests keep hitting the chosen backend. When clients hold varying connection counts or very long sockets, per-backend request totals drift away from initial selection weights.

HTTP/2 and gRPC amplify this effect, multiplexing many concurrent streams over one connection. Connection-level load balancers count one active connection as one unit even when its real workload is massive.

HTTP/3 uses QUIC over UDP and includes its own connection migration mechanics; routing depends on load balancer, proxy, and network support. Do not assume all protocols behave like TCP.

When diagnosing skew, compare:

- Open connection counts and connection ages.
- Active requests/streams per connection.
- Request rates per backend.
- Processing times and CPU per backend.
- Pinned clients or sessions per backend.
- How proxies pool and reuse upstream connections.

If connection-level balancing skews load, consider request-aware L7 balancing, connection max-lifetimes, pool tuning, or active-request algorithms. Test changes under realistic protocols and traffic shapes; closing connections too frequently increases handshake, TLS, and CPU overhead.

### 5. What Is Session Affinity?

**Session affinity** (also called sticky sessions or session persistence) tries to route successive requests from the same user session or routing key to the same backend for a period of time.

Affinity can rely on:

- Cookies issued by the load balancer or application.
- Session identifiers inside cookies or headers.
- Hashes of attributes like user ID or tenant ID.
- Source IP addresses, in certain legacy setups or suitable network topologies.
- A routing key evaluated by a gateway or service mesh.

For example, a load balancer sets a routing cookie on the browser's first request; subsequent requests carrying that cookie return to the same replica while it stays alive and policy allows.

Affinity helps when apps store sessions or local caches in instance memory, lowering data-reload overhead and keeping transient state inside one process. However, affinity does not guarantee data consistency and does not replace shared session stores when resilience is required.

### 6. Benefits and Costs of Sticky Sessions

| Aspect | Potential benefit | Cost or risk |
|---|---|---|
| Local sessions | Requests return to the instance holding session state | Instance failure loses sessions if unreplicated |
| Local caches | Reuses warmed data, reducing cache misses | One replica can become a hotspot while others' caches sit cold |
| Performance | Cuts repeated lookups or state initialization | Heavy-activity users can overload their pinned replica |
| Scaling | Keeps users on old backends during overlap | New replicas miss matching load; scale-in must drain pinned sessions |
| Canary | Keeps a user consistently inside one version cohort | Actual request share can diverge widely from user share |
| Resilience | Avoids bouncing backends while endpoints stay healthy | On failure, failing over loses local state or forces re-login |

Sticky sessions convert request-level distribution into session- or key-level distribution. Because sessions vary in size, per-replica request counts become uneven; a small slice of power users can generate most of a pinned replica's traffic.

Verify whether affinity's benefits outweigh its operational costs. For stateless apps storing sessions in databases, distributed caches, or client tokens, reducing or removing affinity gives load balancers far more flexibility.

### 7. Implementing Session Affinity

**Cookie-based affinity.** The load balancer issues or reads an application cookie containing an encrypted backend ID or state-table token. Well-suited to HTTP browser sessions, provided domain, path, expiry, and security flags are properly configured.

**Application session identifier.** The app issues a session ID and the gateway hashes or maps it to a backend. Protect session IDs like credentials capable of impersonating users; avoid placing sensitive data in unsigned/unencrypted cookies.

**Source IP affinity.** The load balancer hashes client IP addresses. Simple, yet it funnels everyone behind a shared NAT or corporate proxy onto one replica. Mobile users switching networks change IPs and lose local sessions—making source IP a poor choice for distributed Internet apps.

**Consistent hashing by user/tenant/key.** Hashes an attribute across the backend set. Helpful for tenant or key locality, though hot keys cause hotspots and pool changes remap a subset of keys—requiring clear understanding of cache/session impacts.

**Shared session store.** Sessions live in a database or distributed cache readable by any replica, eliminating the need for affinity. Design the store's TTL, consistency, encryption, access controls, and fault tolerance carefully.

For cookie affinity, configure `Secure`, `HttpOnly`, and `SameSite` to match authentication flows. Never leak internal hostnames or topology inside cookies; sign or encrypt routing tokens so clients cannot forge target backends.

### 8. Why Per-User and Per-Request Splits Differ

Suppose 100 user sessions are split evenly—10 sessions per replica across 10 replicas. On the surface, user distribution is 10% each. Yet each session generates a different request volume:

| Replica | Sessions | Requests from sessions | Request share |
|---|---:|---:|---:|
| A | 10 | 1,000 | 5% |
| B | 10 | 3,000 | 15% |
| C | 10 | 4,000 | 20% |
| D | 10 | 1,500 | 7.5% |
| E | 10 | 2,500 | 12.5% |
| F | 10 | 1,000 | 5% |
| G | 10 | 2,000 | 10% |
| H | 10 | 1,500 | 7.5% |
| I | 10 | 2,000 | 10% |
| J | 10 | 1,500 | 7.5% |

These illustrative numbers show equal session counts do not yield equal request counts. If sessions on replicas C and B also trigger heavier requests, resource divergence exceeds even the request-share skew.

When analyzing traffic, separate at least four ratios:

- **User/session share:** fraction of users or sessions assigned to a group.
- **Request share:** fraction of actual requests hitting the group.
- **Work share:** fraction of CPU time, bytes, queries, or processing units consumed.
- **Outcome share:** success, error, and latency rates per group.

Never use a single percentage to conclude a canary received its intended share or that load is balanced.

### 9. How Session Affinity Affects Rollouts and Canaries

In canary rollouts, teams often want a small share of users consistently pinned to the new version across multiple visits. Affinity enables the same user or session to stay within the same version cohort during evaluation.

Still, canary percentages must be interpreted carefully. If 5% of sessions land in canary yet generate 25% of requests, the canary carries far more load than the user share suggests. Conversely, if canary gets quiet sessions, 5% of requests may fail to exercise heavy load or rare business paths.

When using affinity for canaries:

1. Define the bucketing unit: user, session, tenant, or request.
2. Assign cohorts using a stable, controlled key.
3. Tag cohort/release groups in telemetry without exposing personal identity.
4. Measure both user/session share and request/workload share per group.
5. Compare latency, error rates, saturation, and business metrics between canary and stable.
6. Inspect distributions across tenants, regions, devices, and request types to spot bias.
7. Provide a mechanism to eject a session from canary or revert to stable while handling session state cleanly.

An unrepresentative canary leads to wrong conclusions. If hashing by user ID accidentally places a massive tenant inside canary, metrics reflect that tenant's traits rather than software changes. Verify cohort balance and request mix before ramping rollouts.

### 10. Impact on Metrics and Observability

Service-level aggregate metrics hide hotspots. If nine replicas show low latency while one replica spikes badly, the overall service average may stay inside thresholds while users pinned to that replica suffer continuous slowdowns.

Break down telemetry across key dimensions:

- Service and endpoint/route.
- Replica or backend ID.
- Application version, release, and canary cohort.
- Zone/region.
- Request type or operation.
- Normalized or pseudonymized tenant/cohort.
- Outcome, status code, and error class.

Metrics to track:

| Metric group | Suggested signals | Question answered |
|---|---|---|
| Distribution | Request rate, active connections, stream count per replica | Is traffic clustering onto certain backends? |
| Resources | CPU, memory, network bytes, I/O, file descriptors | Which backend is saturating and why? |
| Latency | p50, p95, p99 per replica and route | Are specific users or backends unusually slow? |
| Quality | Error rate, timeouts, retries, resets, rejections | Are errors concentrated on one replica or version? |
| Queuing | Queue depth, worker utilization, in-flight requests | Is unfinished work piling up on a backend? |
| Sessions | Active sessions, sessions per replica, session age, affinity hit rate | How are sessions distributed and are they pinned too long? |
| Canary | User share, request share, work share, outcome share | Is the cohort representative of traffic and workload? |

For latency, use histograms and compute percentiles across required dimensions. Never average per-replica p95 values to estimate service-wide p95—percentiles are not additive. Aggregate histograms or raw observations properly.

### 11. Measuring Imbalance

Start by comparing each replica's request rate and workload against its expected share.

If the algorithm selects per request and replicas carry equal weights, the expected request share is:

\[
share_i^{expected} = \frac{1}{N}
\]

If each replica carries a routing weight \(w_i\), the weighted expected selection share is:

\[
share_i^{expected} = \frac{w_i}{\sum_j w_j}
\]

Deviation between actual and expected shares can be expressed as:

\[
deviation_i = share_i^{actual} - share_i^{expected}
\]

This flags replicas receiving more or less traffic than configured. It does not by itself prove overload; pair it with CPU, latency, queue depth, and request mix.

Another summary indicator is the coefficient of variation (CV):

\[
CV = \frac{\sigma(x)}{\mu(x)}
\]

where `x` can be request rate, active requests, CPU utilization, or a workload proxy per replica. High CV indicates wide dispersion relative to the mean. Compute CV separately per metric and track over time; request-count CV may be high even while CPU stays balanced if requests carry differing costs.

These expected shares describe the algorithm's selection unit. When a load balancer picks per connection, they reflect allocated connection shares; request and work shares can still diverge considerably.

With heterogeneous replica capacities, do not compare raw CPU utilization or request counts mechanically. Normalize by capacity, weight, or measured baselines. A replica configured at double weight may legitimately take twice the requests while maintaining matching latency and saturation.

### 12. Biases When Observing Release Outcomes

Several aggregation pitfalls produce misleading conclusions:

**Viewing only service-level metrics.** One broken replica gets masked by healthy peers. Always allow drill-downs by backend and version.

**Comparing request share instead of user share.** Canaries can receive heavy requests from a handful of hyperactive users. Track both cohort size and request volume.

**Using mean latency.** A small cluster of slow requests barely shifts the mean while severely hurting users. Track p95/p99 and latency distributions.

**Ignoring request mix.** Stable might serve cache hits while canary hits cache misses or heavy operations. Naive comparisons misattribute workload differences to code changes.

**Ignoring retries.** Failing requests trigger retries, inflating request counts. Separate original requests, retry attempts, and final outcomes.

**Ignoring session affinity.** Sessions pinned to a degraded replica fail repeatedly; request-level totals hide how many distinct users are impacted.

**Blending zones or tenants.** One slow-network zone or hot-data tenant skews overall numbers. Segment by locality and load groups where meaningful.

**Changing backend pools mid-window.** Autoscaling or rollouts alter replica counts and capacity. Record topology, replica count, weights, and release state alongside metrics.

### 13. Reducing Imbalance Without Breaking Sessions

When spotting skew, do not immediately disable affinity or swap algorithms. First isolate the root cause and check whether the application depends on local state.

Remediation options:

- **Move sessions to shared storage:** store sessions in fault-tolerant Redis/databases so any replica can handle requests.
- **Shorten affinity lifetimes:** set sensible TTLs so sessions redistribute on backend failure or rollout draining.
- **Use better affinity keys:** avoid source IP behind shared NATs; pick user/tenant keys when justified.
- **Balance by requests or busyness:** use request-aware balancing, least requests, or adaptive algorithms where supported.
- **Adjust weights:** reflect actual replica capacity while monitoring so static weights don't mask hotspots.
- **Isolate heavy workloads:** route expensive operations to dedicated worker pools or services to keep general APIs responsive.
- **Mitigate hot keys:** shard data, cache strategically, or rate-limit excessively hot tenants/keys.
- **Add replicas or capacity:** only after confirming the bottleneck scales horizontally and downstream dependencies can keep up.
- **Slow start:** ramp traffic gradually to new replicas while caches, connection pools, and runtimes warm up.

If session state still lives in local memory, dropping affinity drops user sessions or causes random errors. Migrate or replicate state before altering routing policy. With shared session stores, verify store latency, availability, and capacity.

### 14. Handling Scale-In, Draining, and Pinned Sessions

During scale-in or replica replacement in rollouts, sessions may still be pinned to stopping instances. Removing those backends abruptly drops user sessions or sends users to stateless peers.

Draining workflows should consider:

1. Marking the replica ineligible for new sessions or requests.
2. Stopping issuance of new affinity cookies targeting the stopping backend.
3. Waiting for in-flight requests to finish.
4. Letting current sessions expire, moving them to a shared store, or permitting safe rebinding per policy.
5. Prompting clients if re-authentication or session re-initialization is needed.
6. Removing the backend from the registry/load balancer after sufficient propagation time.
7. Terminating the instance and verifying zero traffic hits the old endpoint.

Not every system needs to wait for all sessions to expire—that can stall old replicas far too long. Shared session stores or safe rebinding enable faster draining. Base choices on tolerance for session loss, session lifetimes, and user experience needs.

### 15. Example: 10% Canary Receiving 35% of Requests

Suppose a release uses cookie affinity to assign 10% of users to canary. After 20 minutes, metrics show canary taking 35% of requests and running hotter CPU than stable. Do not immediately blame load balancer misrouting.

Investigate step by step:

1. Check assigned user/session counts: does canary actually hold roughly 10% of the cohort?
2. Compare requests/session: does the canary cohort happen to contain hyperactive sessions?
3. Compare request mix: is canary receiving more writes, reports, or cache misses?
4. Inspect connection reuse, HTTP/2 streams, and affinity cookies to confirm how requests pin.
5. Compare latency, error rates, CPU time, and queue depth per replica.
6. Check for retries or repeated requests caused by bugs in the new version.
7. Evaluate whether the canary cohort represents production's tenant, region, and user mix.

If cohort size is right yet workloads differ, rebalance assignments across tenant segments or extend observation for a representative sample. If elevated request counts stem from retries on new bugs, pause or scale down canary and debug. If a single canary replica hits a session-affinity hotspot, tune affinity or add capacity once state sharing is verified.

This example highlights that user share, request share, and resource share are three distinct measurements. Decisions to ramp traffic must weigh both software quality and real load.

### 16. Security and Privacy When Measuring Sessions

Telemetry needs enough granularity to catch skew without collecting sensitive personal identifiers or session secrets unnecessarily.

- Never log raw session IDs, access tokens, or authentication cookies.
- To correlate requests in a session, use a keyed-hash pseudonymous identifier with restricted access and retention.
- Never place emails, phone numbers, or raw user IDs into high-cardinality metric labels.
- Include tenant/cohort labels in metrics only when cardinality is bounded.
- Separate routing tokens from auth credentials; affinity cookies must never contain secrets usable for login.
- Enforce `Secure`, `HttpOnly`, and `SameSite` flags on browser cookies.
- Restrict access to granular telemetry and follow data-retention policies.

Using per-session metric labels explodes cardinality, driving up storage costs and slowing queries. Use aggregate metrics by replica, version, route, or cohort, and rely on sampled traces/logs for per-session debugging.

### 17. Workflow for Investigating an Overloaded Replica

When one backend exhibits noticeably higher CPU or latency, proceed systematically:

1. **Confirm the gap:** compare request rate, active requests, CPU, memory, queue depth, and latency across replicas at the same timestamp.
2. **Check topology:** verify replica counts, capacities, zones, weights, and versions match.
3. **Analyze connections:** check open connection counts, connection ages, HTTP/2 streams, keep-alives, and upstream pools.
4. **Analyze affinity:** inspect pinned session counts, session ages, user/tenant cohorts, and affinity hit rates.
5. **Compare request mix:** break down routes, methods, payload sizes, cache hits/misses, and business operation costs.
6. **Check retries:** determine whether duplicate requests, timeouts, and failovers are amplifying load.
7. **Find data hotspots:** look for concentrated keys, tenants, partitions, locks, or queries.
8. **Choose remediation:** change algorithms, tune weights, reduce affinity, split workloads, or add capacity.
9. **Roll out changes safely:** monitor per-replica and per-user metrics; keep a rollback path ready if quality dips.
10. **Verify post-change:** confirm distribution, latency, errors, resource use, and session integrity.

Avoid merely restarting an overloaded replica when the root cause is a session hotspot or heavy tenant. Upon restart, affinity simply pins those sessions onto another replica, shifting the hotspot elsewhere.

### 18. Common Misconceptions

**Assuming round-robin guarantees equal load.** Round-robin mainly equalizes selection turns; long-lived connections, heavy requests, and affinity still skew workloads.

**Assuming fewer connections mean lighter load.** One multiplexed connection can carry many active streams or requests. Measure active requests and resource usage.

**Assuming sticky sessions always boost performance.** Affinity improves local cache hits, but creates hotspots, limits rebalancing, and complicates scale-in.

**Assuming session-based canary share equals request share.** Sessions vary widely in activity. Track user/session share, request share, and work share separately.

**Assuming aggregate service metrics represent every user.** One replica or cohort can fail silently behind green totals. Segment by backend, version, and load group.

**Assuming turning off affinity is risk-free.** If session state lives in local memory, switching replicas drops user state. Migrate state or design rebinding first.

**Assuming adding replicas always fixes hotspots.** If hot requests hash to the same key or session, extra replicas cannot absorb that pinned load. Fix routing or data partitioning.

**Assuming average latency suffices to judge rollouts.** A subset of slow or failing requests disappears inside averages. Monitor percentiles and distributions by route, backend, and cohort.

### 19. Load Distribution and Session Affinity Checklist

Before and during rollouts, verify:

- [ ] You know whether the load balancer balances by connection, request, stream, session, or key.
- [ ] Metrics track requests, connections, active requests, CPU, memory, queues, and latency per replica.
- [ ] Routing weights reflect backend capacity and are recorded alongside topology.
- [ ] Impacts of keep-alive, HTTP/2/gRPC multiplexing, and connection pools are evaluated.
- [ ] Session affinity has a clear rationale and relies on a stable, appropriate key.
- [ ] Session state has a recovery path on replica failure or scale-in.
- [ ] Affinity cookies are secured and leak no internal topology.
- [ ] Source IP affinity does not unintentionally funnel NATed users onto one backend.
- [ ] Canaries separately measure user/session share, request share, work share, and outcome share.
- [ ] Request mix, tenant/cohort balance, and retries are accounted for when comparing stable vs. canary.
- [ ] Procedures drain sessions, requests, and connections before deleting replicas.
- [ ] Telemetry excludes raw session IDs, auth cookies, or unnecessary personal data.
- [ ] Metric cardinality is bounded; sampled traces/logs support deep dives.
- [ ] Algorithm, affinity, or weight changes roll out progressively with a rollback plan.

### Conclusion

Request distribution, connection distribution, and workload distribution are three separate dimensions. Long-lived connections, multiplexing, uneven request costs, session affinity, and hot data can all cluster load onto specific replicas. Sticky sessions help preserve local state or caches, yet reduce load-balancing flexibility and cause request ratios to diverge from user ratios. By observing metrics per replica, version, route, and cohort; tracking user share, request share, work share, and outcomes separately; and planning draining and session recovery, teams can evaluate rollouts accurately and resolve hotspots without dropping user state.
