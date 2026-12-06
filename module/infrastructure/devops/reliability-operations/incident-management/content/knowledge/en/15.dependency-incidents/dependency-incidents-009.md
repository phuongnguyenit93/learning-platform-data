# Reconnecting Safely and Avoiding Load Spikes When a Dependency Recovers

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** A payment provider suffers a 12-minute outage. During that time, circuit breakers open, new requests fail fast, and workers route eligible tasks into retry queues. The provider announces recovery. Thousands of instances simultaneously close stale sockets, refresh DNS, open new TLS sessions, warm caches, drain backlogs, and resend requests nearly in unison. Provider connection pools immediately fill up, 429s climb, and latency blows past deadlines again. An outage whose impact had started subsiding gets prolonged by the recovery process itself.

**“Dependency healthy” does not mean 100% of traffic can return at once.** After an outage, consumers and providers may both start cold: connections expired, caches cooled, worker backlogs piled up, tokens/certificates rotated, quotas tightened, or autoscalers remain unready. If every client reconnects and replays simultaneously, restart demand can unleash a **reconnect storm, thundering herd, or recovery storm**.

Connection recovery requires coordinating **provider capacity, client state, load caps, backlogs, data correctness, and user experience**. In DEVOPS_INCIDENT_MANAGEMENT, this spans mitigation and recovery verification: Incident Command must pace recovery, monitor evidence, assign roles, communicate clearly, and keep an abort switch ready if signals worsen.

**Learning outcomes:** After this lesson, learners will be able to:

1. Explain reconnect storms, thundering herds, cold starts, cache stampedes, and retry amplification.
2. Distinguish transport recovery, dependency recovery, business operation recovery, and backlog completion.
3. Design reconnect/backoff/jitter across HTTP, gRPC, databases, brokers, and long-lived connections.
4. Coordinate circuit breakers, half-open probes, connection pools, keepalives, DNS, and TLS lifecycles.
5. Warm up within bounded load limits, avoiding synchronized socket opens or cache refreshes.
6. Drain retry queues under control while preserving deadlines, ordering, idempotency, and fairness.
7. Set recovery gates using capacity, quotas, latency, errors, data integrity, and telemetry freshness.
8. Restore traffic by cohort/region/operation with HOLD/ABORT and rollback triggers.
9. Coordinate vendors, Platform, Data, Service Owners, and Communications during recovery.
10. Verify mitigated/recovered/closed milestones via user outcomes and residual work status.
11. Drill scenarios where a recently recovered provider triggers consumer-driven load spikes.
12. Run postmortems and refine runbooks so future recoveries avoid repeating the storm.

## 1. Why can a recovering dependency still trigger an incident?

During outages, systems shield themselves with circuit breakers, rate limits, queues, load shedding, or fallbacks. Those controls protect systems while degraded. Once the dependency returns, **pent-up demand can far exceed current serving capacity**.

### 1.1. Load sources arriving simultaneously

- Clients reopening massive batches of TCP/TLS connections;
- Every instance's connection pool rushing to hit min-idle/max-pool;
- Expired DNS TTLs triggering fleet-wide resolver lookups;
- Circuit breakers flipping half-open and blasting probes together;
- Retry timers and scheduled jobs firing in lockstep;
- Queue consumers cranking up concurrency to clear backlogs;
- Cache misses flooding the database/provider together;
- Autoscalers booting new instances that all warm up concurrently;
- Users refreshing/retrying as soon as they see the service back;
- Delayed callbacks/webhooks arriving and triggering downstream work.

### 1.2. Recovery load can amplify

One new user request may trigger multiple sub-operations: auth token refreshes, connection handshakes, status queries, cache fills, DB reads, webhook processing, and notifications. Measure **total load across every dependency boundary**, not just HTTP requests at the user-facing API.

### 1.3. Recovery storms

A recovery storm occurs when synchronized recovery efforts saturate resources, pushing an appena-healed dependency right back into degradation. Saturation can hit:

- Provider API quotas;
- Database connection slots;
- NAT/ephemeral ports;
- TLS handshake CPU;
- DNS resolvers;
- Message broker partitions;
- Cache/database backends;
- Worker/thread pools;
- Control planes or identity providers.

**Recovery plan goal:** transition the system from safe/degraded mode back to normal through bounded, measurable, owned, and stoppable steps.

## 2. Separating recovery states

Never apply a single “green” indicator across all layers. Track at least five distinct states:

| Layer | Question | Evidence |
| --- | --- | --- |
| **Provider recovery** | Which components did the vendor restore, and in which scope? | Vendor status/support updates and telemetry |
| **Transport recovery** | Are new connections establishing cleanly? | DNS/connect/TLS, pools, reset rates |
| **Service recovery** | Is the API/DB/broker handling real load steadily? | Latency, errors, quotas, saturation |
| **Business recovery** | Are logical operations completing accurately on time? | SLIs, ledgers, booking/order states |
| **Backlog recovery** | Was deferred work processed or reconciled? | Queue age, DLQs, pending items, callbacks |

A provider can be healthy while consumer connection pools remain starved. Transport can be healthy while UNKNOWN payments linger. APIs can return 2xx while queue backlogs stay undrained.

### 2.1. Common milestones

- **Mitigated:** immediate impact reduced via safe mode, load caps, or fallback.
- **Provider recovered:** vendor announced component stability within their scope.
- **Consumer path recovered:** consumer sockets and call paths pass technical criteria.
- **Business recovered:** user journeys and data meet defined targets.
- **Backlog resolved:** deferred work completed, cancelled under business rules, or assigned clear owners/plans.
- **Incident closed:** communications, handoffs, cleanups, and postmortem actions settled per policy.

Milestones happen at different times. Track each separately to prevent closing prematurely.

## 3. Related concepts and mechanisms

| Concept | Meaning | Relevance to recovery |
| --- | --- | --- |
| **Reconnect storm** | Many clients re-establish connections simultaneously | Spikes DNS/TCP/TLS and pool pressure |
| **Thundering herd** | Many workers/clients wake together on one event | Causes load spikes when timers/circuits/locks release |
| **Cold start** | Newly started instance/cache/socket lacks warm state | Raises latency and startup resource usage |
| **Cache stampede** | Many requests refresh an expired cache key at once | Pushes heavy load straight to DB/provider |
| **Retry storm** | Retry attempts surge on repeated errors | Amplifies load during recovery |
| **Connection pool** | Bounded pool of reusable sockets | Needs controlled warming/resizing/draining |
| **Half-open circuit** | Permits probes after breaker opens | Needs tight probe caps to avoid flooding |
| **Backpressure** | Signals callers to slow down or wait | Regulates queues and upstream demand |
| **Warm-up** | Pre-populating caches, sockets, workers, runtimes | Must be rate-limited and observed |
| **Ramp-up** | Stepping traffic/concurrency up gradually | Prevents abrupt 0→100% shocks |
| **Drain** | Processing backlogged items at sustainable speed | Must preserve expiry, ordering, and idempotency |

## 4. Phased recovery model

~~~mermaid
flowchart TD
    A["Dependency degraded / circuit open"] --> B["Safe mode and bounded admission"]
    B --> C["Provider recovery evidence"]
    C --> D["Readiness checks"]
    D --> E["Small probes / warm-up"]
    E --> F{"Gates pass?"}
    F -->|"No"| G["HOLD / continue safe mode"]
    G --> D
    F -->|"Yes"| H["Limited cohort / low concurrency"]
    H --> I["Observe technical + business signals"]
    I --> J{"Stable at this stage?"}
    J -->|"No"| K["STOP ramp / ABORT / investigate"]
    J -->|"Yes"| L["Increase one step"]
    L --> M{"Target scope stable?"}
    M -->|"No"| I
    M -->|"Yes"| N["Restore normal admission"]
    N --> O["Drain backlog with limits"]
    O --> P["Verify data and customer outcomes"]
    P --> Q["Recovered / close by policy"]
~~~

Stages can repeat or pause. Advancing load must rely on **evidence at the current step**, never hope that the next step will smooth out.

### 4.1. Recovery gates

Before every load step-up, verify:

- Fresh vendor status and support scope;
- DNS/TLS/auth/credentials/certificates ready;
- Connection pools, workers, quotas, and capacity hold headroom;
- Latency/errors/rate limits within bounds;
- Fresh telemetry with adequate samples;
- Accurate business outcomes and consistent data;
- Queues/backlogs have draining schedules and caps;
- Clear owners, approvers, and stop conditions.

If a critical guardrail cannot be measured, never treat that gate as passed.

## 5. Reconnect storms and thundering herds

### 5.1. Simple example

A service runs 500 instances with 40 workers each; post-outage, every worker reconnects together. Within seconds, thousands of TCP/TLS handshakes and probe requests hit the provider—whose accept rate, TLS CPU, or quotas may not yet handle full burst.

Numbers are illustrative; measure actual instance counts, pool sizes, worker counts, and concurrency.

### 5.2. Synchronized timers

Herds emerge whenever:

- All clients share the same fixed reconnect interval;
- All retries follow identical exponential schedules without jitter;
- Autoscalers launch batches of instances together;
- Cache keys expire on synchronized TTL boundaries across the fleet;
- Circuit breakers open/close nearly in sync across instances;
- Queue visibility timeouts redeliver thousands of messages at once.

### 5.3. Defenses

- Exponential backoff with jitter;
- Cap reconnect attempts with global/per-process budgets;
- Stagger startups/warm-ups;
- Cap connection creation rates and max in-flight handshakes;
- Half-open circuits with tiny probe caps;
- Request coalescing/single-flight for cache refreshes;
- Rate/concurrency-capped queue draining;
- Autoscalers with cooldowns and gradual scale-out;
- Backpressure and admission control.

Jitter spreads timing, yet does not cap aggregate load on its own. Pair it with **absolute rate/concurrency caps**.

## 6. Connection pools: never open all connections at once

Connection pools reuse sockets to cut handshake overhead. After prolonged outages, sockets reset, go stale, or expire. Recovery requires rebuilding pools smoothly.

### 6.1. Parameters to understand

| Parameter | Meaning | Risk if misconfigured |
| --- | --- | --- |
| **min idle** | Target minimum idle sockets | Whole fleet builds massive pools simultaneously on boot |
| **max pool size** | Ceiling of sockets per pool | Too high exhausts DB/provider slots; too low causes pool waits |
| **max lifetime** | Maximum socket age | Synchronized expiration causes reconnect waves |
| **idle timeout** | Idle time before closing socket | Thrashing open/close cycles if too short |
| **connect timeout** | Budget to establish socket | Too long pins workers; too short causes false errors |
| **validation/keepalive** | Checks or maintains socket health | Overly frequent probes generate extra load |
| **acquire timeout** | Wait limit to borrow a socket | Long waits starve queues/threads |
| **connection creation rate** | Speed of opening fresh sockets | Uncapped creation causes TLS/accept storms |

### 6.2. Pool size sums across the fleet

If one instance allows max pool 50 across 100 instances, theoretical demand reaches 5,000 connections to one dependency—before counting other services. Doubling scale-out doubles connection demand even if user QPS stays flat.

Calculate **fleet-wide connection budgets** against provider/DB quotas, regions, services, instance counts, and competing consumers—not pod-local configs alone.

### 6.3. Staggering connection creation

You can:

- Open a small seed of connections and ramp up gradually;
- Add jitter to pool warm-ups and connection max lifetimes;
- Cap concurrent handshakes;
- Scale out in waves rather than launching the whole fleet together;
- Monitor connection creation rate, pool waits, resets, and provider accept errors.

Never raise max pool sizes to “fix” pool waits when upstream is already out of connection slots. Pool waits can act as a **protective throttle**, not a bug to remove blindly.

## 7. Keepalives, idle timeouts, and stale connections

Persistent sockets can be silently dropped by firewalls, NATs, load balancers, or providers when idle. Clients assume sockets stay healthy until the next request hits a reset.

### 7.1. Mechanisms to separate

- TCP keepalive;
- HTTP connection reuse/keep-alive;
- HTTP/2 PING/keepalive;
- gRPC keepalive;
- Database connection validation;
- Load balancer idle timeout;
- Provider max connection lifetime.

Each works differently. Know which layer emits probes, intervals, timeouts, and peer policies.

### 7.2. Avoiding keepalive storms

When sockets share identical ping timers, thousands fire probes together. Enable jitter/staggering where supported; align intervals with contracts and network limits. Never crank keepalive frequency upward over isolated stale sockets.

### 7.3. Pre-use validation

Pools may validate sockets before lending them, though validation queries consume resources too. Weigh:

- Validate-on-borrow vs. background validation;
- Validation timeout;
- Max concurrent validations;
- Handling failed sockets;
- Load imposed on DB/provider during recovery.

## 8. DNS recovery and caching

After endpoint failovers, IP swaps, or region moves, DNS records update—yet TTLs and caches behave differently across recursive resolvers, OSes, runtimes, JVMs, containers, proxies, and HTTP clients.

### 8.1. Items to verify

- Record TTL and change timestamp;
- Resolvers actively used by workloads;
- Positive/negative cache states;
- Runtime DNS cache policies;
- Whether connection reuse pins old IPs;
- Stale endpoints in service discovery/load balancers;
- Split-horizon/private vs. public DNS differences;
- Certificate/SNI compatibility for the new hostname/endpoint.

### 8.2. Never flush the whole fleet together

Flushing DNS caches fleet-wide triggers thousands of simultaneous queries, causing DNS QPS spikes. If refreshes are needed, stagger by cohort and rate-limit. Watch resolver capacity, cache hit/miss ratios, and resolution latency.

### 8.3. DNS updates do not move open sockets

Existing persistent sockets keep targeting old IPs; DNS updates affect only new connections. Know whether connection pools/proxies recreate sockets and control that rotation safely.

### 8.4. DNS and TLS move together

When endpoints change, verify hostnames, certificate SANs, trust chains, SNI, and mTLS. Never disable certificate validation or pinning for a “quick recovery.”

## 9. Circuit breakers and half-open probes

Circuit breakers protect consumers by halting calls when errors or latency exceed limits. After an outage, circuits must not snap closed across the whole fleet at once.

### 9.1. Bounded half-open probing

Half-open lets through tiny probe volumes to test readiness. Specify:

- Max probes per instance and fleet-wide;
- Probe concurrency and rate;
- Observation window;
- Permitted request types for probing;
- Pass/fail criteria;
- Immediate trip back to Open on bad probes;
- Hysteresis/cooldowns against flapping.

If 500 instances each allow 10 half-open probes, 5,000 probes hit together. Enforce fleet-wide limits or token allocation to cap probe traffic.

### 9.2. Probes must avoid side effects

Prefer health/read-only calls or purpose-built synthetic checks. Never use real payments, bookings, SMS sends, or refunds as probes unless running in approved test accounts protected by idempotency.

### 9.3. Local vs. global breaker state

Local breakers react quickly yet open/close asynchronously across pods. Distributed breakers coordinate better yet rely on control planes/networks. Designs must clarify:

- Where state lives;
- Default behavior when the control plane fails;
- Independent local safety caps;
- How to prevent synchronized fleet transitions to Half-open;
- How live probe volume is observed.

Never assume a config flag updates every instance instantaneously.

## 10. Backoff and jitter for reconnects

Reconnects require separate policies from request retries. Opening a new TCP/TLS socket burns CPU, sockets, NAT ports, and load balancer quotas.

### 10.1. Capped exponential backoff

Conceptual model:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

With full jitter:

\[
d_n = U(0, \min(d_{max}, d_0 \times 2^{n-1}))
\]

Where \(d_0\) is initial delay, \(d_{max}\) is the cap, and \(U\) is uniform random sampling. Reset attempt counters on clear readiness criteria—never reset merely because TCP connect succeeded while application handshakes still fail.

### 10.2. Connect success vs. service readiness

TCP connect success does not prove TLS, authentication, protocol handshakes, or business operations work. Clients resetting backoff as soon as sockets open can hammer providers with rapid loops while app requests still fail.

Reset reconnect backoff only after passing proper readiness, such as completed handshake plus an approved safe probe.

### 10.3. Jitter does not replace rate limits

Jitter spreads reconnect timing; it does not bound aggregate QPS or handshake rates inside capacity. Pair with:

- Max connection creations per second;
- Max concurrent handshakes;
- Global/per-process retry budgets;
- Per-account/provider quotas;
- Admission control for fresh requests.

### 10.4. Bound attempts and time

Never reconnect endlessly in tight loops. Enforce bounded attempts or bounded reconnect rates, deadlines/cooldowns, and circuit breakers. Long-lived clients may reconnect slowly in the background per policy without tying up workers or flooding logs.

## 11. Warm-up: controlled startup

Warm-up prepares resources ahead of user load:

- Opening an initial slice of sockets;
- Completing DNS/TLS/auth;
- Loading caches/configs/schemas;
- Starting workers and consumers;
- Connecting to DBs/brokers;
- Checking quotas and capacity;
- Running synthetic/read-only checks.

### 11.1. Warm-up can cause cold-start storms

If every instance fills its entire cache or opens max pool immediately at boot, warm-up itself creates peak load. Design to:

- Warm in cohort/instance batches;
- Cap concurrency and rate;
- Prioritize critical keys/routes instead of scanning full datasets;
- Apply jitter and cooldowns;
- Monitor backend load, cache hit/miss, and handshake rates;
- Halt warm-up if guardrails trip.

### 11.2. Never warm up with arbitrary production mutations

Never send real payments, bookings, emails, or SMS to warm pipes. Use read-only calls, synthetics, test tenants, or approved preload paths. Apply data access/retention policies if warm-ups touch sensitive datasets.

### 11.3. Cache warm-up

Pick high-value keys by traffic/criticality rather than scanning full tables against a recovering DB. Use request coalescing so concurrent callers share one refresh. Only serve stale where data freshness contracts explicitly allow.

## 12. Cache stampedes after dependency recovery

Caches often expire during outages or get flushed during mitigation. When traffic returns, thousands of simultaneous reads for one key slam the DB/provider.

### 12.1. Stampede defenses

- Single-flight/request coalescing per cache key;
- TTL jitter to desynchronize expiration;
- Refresh-ahead for hot keys while backends remain healthy;
- Stale-while-revalidate if data contracts allow;
- Bounded negative caching for appropriate missing results;
- Concurrency/rate limits on cache fills;
- Priority-list warm-ups.

### 12.2. Never serve stale for every data type

Prices, balances, permissions, inventory, payment states, and high-consistency data need strict rules. Never serve stale copies just to drop load if doing so risks wrong decisions or side effects.

### 12.3. Cache fills add dependency load

Track cache miss rates, refresh concurrency, backend QPS, latency, and stale-response counts. If cache misses surge while provider/DB stays fragile, maintain admission caps and appropriate degraded modes.

## 13. Queue recovery and backlog draining

During outages, systems queue work into durable buffers. Once dependencies return, never unleash 100% consumer concurrency immediately.

### 13.1. Before draining

- Measure backlog count and oldest age;
- Classify events/jobs into still valid, expired past deadline, or needing cancellation;
- Verify dependency quotas/capacity;
- Verify consumer idempotency and dedup;
- Check ordering/partition semantics;
- Isolate DLQ/poison messages;
- Estimate drain duration under rate caps;
- Assign owners and stop conditions.

### 13.2. Drain within permitted rates

Step consumer concurrency up gradually. Track actual throughput, downstream latency, 429/5xx, queue age, and business completions. Reserve headroom for fresh traffic if policy requires; never let old backlogs starve live users.

### 13.3. Rough drain-time estimation

With backlog \(B\) messages, sustainable processing rate \(R\) messages/sec, and ongoing arrival rate \(\lambda\) messages/sec during drain, approximate theoretical drain time is:

\[
T \approx \frac{B}{R-\lambda}, \quad R > \lambda
\]

This simple model assumes steady throughput and uniform message cost. If \(R \le \lambda\), backlogs never shrink. Real estimates must factor in retries, poison messages, partition skew, rate limits, processing distributions, and deadlines.

### 13.4. Never drain by bypassing guardrails

Never crank concurrency endlessly just to drive queue depth to zero. Queues can empty while overloading providers or duplicating data. Measure **business completions and data integrity** alongside throughput.

## 14. Retry queues, scheduled jobs, and timer herds

When many jobs share the same next-retry timestamp, they wake up together when the dependency returns.

### 14.1. Spreading retry schedules

- Backoff with jitter;
- Time-bucketing;
- Dispatch rate caps;
- Bounded-concurrency schedulers;
- Honoring `Retry-After`/quotas;
- Expiring stale jobs per policy;
- Preserving idempotency keys and operation states.

### 14.2. Never reset all retry timers when a status page turns green

A vendor status transition must not fire every delayed job immediately. Jobs still obey next eligible timestamps, deadlines, budgets, and admission gates. Re-evaluate jobs before dispatch instead of bulk-replaying.

### 14.3. Retry by business priority

Prioritize by Business Owner-approved deadlines/criticality. Avoid pure FIFO if oldest items already expired; equally avoid letting fresh work starve valid older tasks forever. Document fairness and expiry rules clearly.

## 15. Ramp-up: stepping traffic back in phases

Ramp-up gradually increases traffic or concurrency toward a dependency after readiness gates pass.

### 15.1. Dimensions to bound

- Traffic share/percentage;
- Absolute QPS;
- In-flight concurrency;
- Connection creation/handshake rate;
- Queue consumer concurrency;
- Tenant/account/region/operation type;
- Retry budgets;
- Total quota/headroom;
- Duration and review checkpoints.

Percentage caps alone fail at peak: 1% of a massive peak still blows quotas. Enforce **both relative and absolute caps**.

### 15.2. Change one dimension cleanly

Avoid raising traffic, pool sizes, consumer concurrency, and retry attempts simultaneously. When adjusting multiple knobs, stage an ordered change plan with owners and attribution. Each stage needs an observation window and pass/fail criteria.

### 15.3. Sample ramp stages

| Stage | Illustrative scope | Criteria to advance |
| --- | --- | --- |
| Probe | Handful of read-only/test requests | Handshakes, latency, errors, and auth stable |
| Warm | Small connection/cache set | No rising saturation; quota headroom remains |
| Canary | Small cohort/limited operations | User SLIs and data correctness pass |
| Ramp 1 | Step up per policy | 429s/latency/pools/queues within bounds |
| Ramp 2 | Expand cohorts/traffic | Steady across sufficient sample window |
| Normal | Restore normal admission | Business outcomes and backlogs controlled |

Concrete percentages depend on capacity, load tests, quotas, and business risk; this table sets no universal numbers.

## 16. Recovery gates and hard stops

### 16.1. Readiness gates

| Group | Gates to verify |
| --- | --- |
| Vendor | Scope, status/support updates, and quotas |
| Network | DNS, routes, egress, TLS, certificates |
| Connection | Pools, handshakes, keepalives, reset rates |
| Application | Errors/latency, workers, threads, circuits |
| Capacity | QPS, concurrency, DB slots, provider limits |
| Data | Idempotency, UNKNOWNs, consistency, callbacks |
| Queue | Age, backlogs, DLQs, ordering, expiries |
| Observability | Freshness, sample coverage, independent sources |
| Governance | IC, owners, approvals, rollback, next checkpoint |

### 16.2. Hard stops

Halt load expansion immediately if:

- Duplicate payments/bookings or data divergence appear;
- Provider 429/5xx or tail latency breach guardrails;
- Connection creation/handshakes or pool saturation climb uncontrollably;
- Queue oldest age or DLQs surge;
- Critical telemetry loses freshness/coverage;
- Quota/headroom can no longer be verified;
- Traffic leaks outside approved scope;
- Callbacks/status queries stall or drop;
- Circuits flap or the vendor reopens the incident.

### 16.3. HOLD vs. ABORT

- **HOLD:** Stay at current stage without increasing; keep measuring/investigating.
- **ABORT:** Stop ramping or revert to approved safe mode on guardrail breach.
- **ROLLBACK/FAILBACK:** Revert traffic/config to prior state with data/state checks.

Never label every halt a rollback; rollbacks can carry their own side effects.

## 17. Admission control and backpressure

Admission control decides which requests enter based on capacity and policy, stopping freshly recovered dependencies from drowning in demand.

### 17.1. Practices

- Cap QPS/concurrency ahead of dependencies;
- Reject requests early when remaining deadlines are insufficient;
- Prioritize critical operations per policy;
- Return 429/503 with accurate semantics and `Retry-After`;
- Buffer eligible tasks in durable queues if contracts permit;
- Reserve capacity for required status queries/reconciliation.

### 17.2. Cross-layer backpressure

When consumers throttle down, producers/queues must recognize and obey those signals. Blocking at one layer while upstream immediately retries adds load anyway. Propagate deadlines, `Retry-After`, or bounded-queue signals across boundaries.

### 17.3. Never queue unboundedly

Every queue needs max size, TTL, expiry, DLQs, owners, and full-queue policies. When work cannot be processed safely, explicit rejection beats accepting work destined to expire.

## 18. Capacity and quotas during recovery

A vendor returning does not mean quotas/limits instantly normalize. Vendors may keep protective throttling active, autoscalers need time to boot, DB replicas lag catching up, or account quotas stay reduced.

### 18.1. Headroom checks

- Current QPS and expected peak QPS;
- In-flight concurrency and connection slots;
- TLS handshake/connection accept rates;
- Per-account/endpoint/region quotas;
- DB max connections, CPU, IOPS, lock waits;
- Broker partition throughput and consumer lag;
- NAT/ephemeral ports;
- Cache/backend QPS;
- Autoscaler readiness/cooldowns.

### 18.2. Never rely on one capacity signal

Vendor status pages do not show specific merchant quotas. Free local pools do not prove the provider holds capacity. Pair **vendor quota evidence with internal load/capacity measurements**.

### 18.3. Background load consumes capacity too

Batches, scheduled reports, cache refreshes, webhook replays, and background workers compete against live user traffic. Sum total demand hitting each dependency, not just gateway API calls.

## 19. HTTP and gRPC connection recovery

### 19.1. HTTP keep-alive and reuse

HTTP clients reuse TCP/TLS sockets. Post-outage, check:

- Do pools evict reset/stale sockets cleanly?
- Do max connection lifetimes and idle timeouts align with peers/LBs?
- Do HTTP/1.1 sockets hit head-of-line blocking?
- Are HTTP/2 max concurrent streams bounded cleanly?
- Do resets/GOAWAYs cause connection-creation spikes?
- Do retries re-upload huge bodies or duplicate side effects?
- Do proxies/LBs drain sockets gracefully on shutdown?

Never assume reuse is universally good: overly old sockets go stale; overly short lifetimes spike handshakes and ephemeral ports.

### 19.2. HTTP/2 and gRPC

HTTP/2/gRPC multiplex many streams over one connection. One connection reset breaks many RPCs together, sparking synchronized retries. Enforce:

- Bounded channels/connections;
- Staggered reconnects across clients/channels;
- Clean `GOAWAY`/drain handling;
- Per-RPC deadlines and retry policies;
- Avoiding synchronized retries of all streams at once;
- Tracking active streams, connection ages, resets, and handshake rates.

### 19.3. Channel READY does not guarantee every RPC works

gRPC `READY` state or an open TCP socket does not prove methods, tenants, or auth paths work. Use service-config health probes and safe business checks alongside deadlines, retry budgets, and circuit gates.

## 20. Database connection recovery

After failover or restart, databases often need to warm buffer pools, catch up replication, replay recovery logs, build connections, and settle locks. Opening every application pool simultaneously can knock a recovering DB right back down.

### 20.1. Pre-reconnect gates

- Clear primary/leader ownership;
- Replication lag and consistency inside policy;
- DB accepting connections and auth succeeding;
- Compatible schemas/migrations;
- Connection caps/headroom sufficient for workload;
- Accurate read/write endpoints;
- Stable transaction/lock behavior;
- Backups/restores/replication free of anomalies.

### 20.2. Rolling out pools in waves

Bring up application instances/pools by cohort. Watch connection counts, login rates, CPU, IOPS, lock waits, query p95/p99, and pool acquisition waits. If DB max connections sit near caps, keep pools small and prioritize critical workloads per policy.

### 20.3. Readiness is more than `SELECT 1`

A trivial health query tests basic socket/query parsing only—not write commits, transaction isolation, replication freshness, or peak capacity. Use safe environment-appropriate read/write checks per contract; never mutate real business records just to probe.

### 20.4. Post-database failover

Verify:

- Writer fencing and strictly one valid writer;
- Replica catch-up;
- UNKNOWN transaction states;
- Pools cleared of old endpoint IPs;
- Prepared statements/schema caches compatible;
- Jobs/consumers not re-applying already-committed events;
- Failback resync plan and owner ready.

Never promote/flip writers solely because DNS or health checks turned green.

## 21. Message broker and consumer recovery

Brokers returning from outages face floods of producer retries, redeliveries, and consumer reconnects.

### 21.1. Herd triggers

- Consumer groups reconnecting/rejoining together;
- Simultaneous partition assignments/rebalances;
- Visibility timeouts redelivering backlogs together;
- Producer retries and batch resends;
- Consumers cranking concurrency to clear lag;
- Offset commits or checkpoint bursts.

### 21.2. Recovering by group and partition

- Verify broker cluster/leader/replica health;
- Watch consumer group lag and rebalance frequency;
- Step consumer instances/concurrency up incrementally;
- Preserve partition ordering and key affinity;
- Verify offset/ack/commit semantics;
- Enforce idempotent consumers and dedup;
- Monitor oldest age, retry topics, and DLQs.

### 21.3. Never clear lag by arbitrarily skipping offsets

Skipping offsets drops business events. Before discarding/cancelling messages, obtain business-owner expiry/compensation sign-off, log audits, and verify downstream data consistency. Low queue depth never proves work finished properly.

## 22. Stateful vs. stateless recovery

### 22.1. Stateless requests

Read-only/stateless traffic can usually shift by cohort once endpoints and capacity are ready—while still enforcing deadlines, quotas, caches, and consistency rules.

### 22.2. Stateful operations

Payments, bookings, inventory, identity sessions, DB writes, and message processing must preserve:

- Operation identities;
- Idempotency/dedup;
- Ordering/versioning;
- Writers/owners;
- Pending/UNKNOWN states;
- Callbacks/status queries;
- Reconciliation and compensation.

Never apply one uniform ramp policy to every operation class.

### 22.3. Multi-dependency journeys

For example, payments depend on identity, risk scoring, PSP, database, and webhooks. If PSP recovers while ledger DB stays unready, admitting new traffic creates pending payments. Recovery gates must cover the **end-to-end business path**, not merely the one dependency that just turned green.

## 23. Reconnecting and recovering credentials/sessions

During outages, tokens, secrets, certificates, or sessions may expire or rotate while clients wait to reconnect.

### 23.1. Ordered recovery

1. Verify credential/token issuers and IAM/IdP/KMS health;
2. Verify certificate expiry, trust chains, hostnames, and mTLS;
3. Refresh tokens via valid, rate-limited flows;
4. Stagger refreshes to prevent token refresh storms;
5. Check clock skew and token validity windows;
6. Reconnect channels once credentials validate;
7. Verify authorization on required operations.

### 23.2. Token refresh storms

If thousands of instances hit 401/expired tokens and refresh together, IdP can overload. Use single-flight/token caching per scope, jitter, bounded refresh-ahead, and retry budgets. Never share tokens across tenant boundaries or skip signature/audience/scope verification.

### 23.3. Never weaken security to recover

Never disable TLS checks, signature validation, MFA, authorization, or certificate pinning just to get sockets open. If primary auth remains down, follow approved emergency access or safe modes under Security policy.

## 24. Failover and failback once dependencies recover

Failover shifts traffic to an alternate path; failback restores traffic to primary. Both alter connections, DNS, caches, state ownership, and quotas.

### 24.1. Never fail back solely off green primary status

Check:

- Primary steady over a representative window;
- Capacity/quotas and connection headroom;
- DNS/TLS/credentials/routes;
- Data replication and writer ownership;
- Pending operations/callbacks on the backup path;
- Sessions/affinity/cache behavior;
- Runbooks and owner sign-offs.

### 24.2. Return incrementally

Leave part of traffic on the backup path if policy allows; move a small cohort back to primary, watch user SLIs and data state, then ramp gradually. Ensure the same logical operation never executes on two providers/primary writers without contract support.

### 24.3. Keep the backup path alive until obligations settle

Even after new traffic returns to primary, the backup provider may still hold:

- Callbacks/webhooks;
- Settlements/refunds/status queries;
- Queued jobs;
- Pending transactions;
- Reconciliation or compensation work.

Never delete backup credentials, webhook routes, or accounts until Data/Business Owners confirm zero open obligations.

## 25. Observability during recovery

### 25.1. Metrics to watch

| Group | Metrics |
| --- | --- |
| Connection | New connections/s, concurrent handshakes, connection age, resets |
| Pool | Active/idle/max, acquisition waits, validation failures |
| DNS | Query rates, cache hit/miss, resolve latency, NXDOMAIN/SERVFAIL |
| TLS/auth | Handshake duration/failures, cert errors, token refresh rate |
| Circuit | Open/half-open/closed counts, probe rates, transitions |
| Dependency | QPS, p95/p99, 429/5xx, quota/headroom |
| Application | In-flight, thread/worker saturation, deadline exceeded |
| Cache | Hit/miss, refresh concurrency, stale served, backend QPS |
| Queue | Backlog, oldest age, consumer lag, redeliveries, DLQs |
| Business | Timely valid completion, UNKNOWNs, duplicates, reconciliation age |
| Telemetry | Last ingest, sample counts, missing regions/cohorts |

### 25.2. Watch by cohort

Slice by region, tenant/account, endpoint/method, operation type, client version, and path (primary/fallback). Global averages mask failures inside small cohorts.

### 25.3. Check independent sources

When vendor status or a dashboard stalls, inspect independent telemetry: RUM, synthetics, gateway counters, business ledgers, provider request lookups. Note any shared collectors so you do not count them as independent evidence.

### 25.4. HOLD when telemetry goes dark

If capacity, data integrity, or user outcomes cannot be verified, stop ramping up. Hold the current stage or revert to safe mode per runbook until observability recovers.

## 26. Recovery windows and hysteresis

A single passing request or green status for a few seconds proves nothing about steady-state stability. Recovery requires an observation window with adequate traffic, samples, and time for tail effects to surface.

### 26.1. Hysteresis

Separate thresholds for opening vs. closing circuits/ramps:

- Protective open thresholds react fast when failures spike;
- Recovery thresholds require sustained clean signals;
- Cooldowns prevent rapid flip-flopping;
- Half-open probe rates stay capped;
- Recovery windows require minimum sample counts.

Never set open and close cutoffs close enough to cause constant Open/Closed oscillation.

### 26.2. Size windows by workload

Interactive APIs accumulate samples fast enough to watch tails quickly; queues/background jobs need longer windows to verify oldest age, throughput, and expiries. DB replication needs lag/catch-up monitoring. Never force one 1-minute window across every layer.

### 26.3. Baselines must be comparable

Compare matching operations/cohorts/regions and traffic mix wherever possible. During load shedding or off-peak lulls, metrics can look artificially prettier than normal baselines.

## 27. Incident Command during recovery

Once a dependency starts recovering, pressure shifts from “how to cut errors” to “how much to reopen, when, and who owns fallout if errors return.” The IC must enforce a **staged recovery plan with gates, owners, and stop conditions**.

### 27.1. Workstreams

| Role | Responsibilities during recovery |
| --- | --- |
| **Incident Commander** | Set goals, stages, checkpoints; decide HOLD/ABORT within authority |
| **Technical Lead** | Connections, circuits, DNS/TLS, pools, traffic ramps, technical rollbacks |
| **Platform/Network** | Egress/NAT, resolvers, load balancers, autoscaling, capacity |
| **Dependency/Vendor Liaison** | Confirm provider scope, quotas, status, mitigations, checkpoints |
| **Data/Business Owner** | UNKNOWNs, ordering, duplicates, ledgers, reconciliation, expiries |
| **Queue/Messaging Owner** | Consumer concurrency, lag, DLQs, redelivery, drains |
| **Observability/SRE** | Dashboards, alerts, freshness, sample coverage, SLIs |
| **Communications Lead** | Updates on feature availability, scope, and next update time |
| **Scribe** | Timeline, stage transitions, approvals, policy versions, handoffs |

### 27.2. Required details for every step-up decision

- Current stage and evidence that gates passed;
- Proposed next stage and scope;
- Traffic/QPS/concurrency/connection caps;
- Queue drain rate and backlog age;
- Provider quota/headroom;
- Data integrity and operation states;
- Stop/abort thresholds;
- Owner/operator/approver/verifier;
- Review time and expiry.

### 27.3. One coordinator for changes

Teams must never independently close circuits, enlarge pools, crank queue consumers, or flush DNS concurrently. Every change needs one owner and a decision log entry. When parallel actions are needed, IC/Technical Lead sequences them to preserve causality and avoid conflicts.

## 28. Step-by-step recovery workflow

### 28.1. Step 1 — Hold safe mode

Keep protective limits active: circuits, admission control, retry budgets, load shedding, or fallbacks. Never strip all guards just because the vendor posted Resolved.

### 28.2. Step 2 — Verify readiness

Check vendor scope, quotas, DNS, TLS, auth, pools, apps, DBs, queues, telemetry, and data state. Flag areas lacking sufficient evidence.

### 28.3. Step 3 — Small probes and warm-up

Run approved read-only/synthetic probes; establish small connection sets; warm essential caches/workers; monitor handshakes, latency, errors, and backend load.

### 28.4. Step 4 — Canary

Select a low-blast-radius cohort/operation preserving sticky routing and idempotency. Admit traffic/concurrency inside approved absolute caps; watch user SLIs and data correctness.

### 28.5. Step 5 — Checkpointed ramp

Advance one stage at a time once the current window meets samples and stability. Record stage, policy version, owner, and evidence. On guardrail breach, HOLD or ABORT per runbook.

### 28.6. Step 6 — Restore fresh admission

Once gates pass, expand admission for new operations within approved scope. Maintain quota/concurrency headroom while tracking retries, connection creations, pool waits, latency, and 429/5xx.

### 28.7. Step 7 — Drain backlogs

Drain queues/jobs at sustainable throughput preserving ordering, idempotency, expiries, dedup, and DLQs. Protect fresh user traffic capacity from being starved by backlogs.

### 28.8. Step 8 — Reconcile and close out

Reconcile UNKNOWNs, callbacks, settlements, notifications, and side effects. Clean up temporary workarounds/privileges on time; brief stakeholders; schedule postmortem.

## 29. Runbook decision tree

~~~mermaid
flowchart TD
    A["Vendor reports recovery"] --> B{"Internal telemetry fresh and representative?"}
    B -->|"No"| C["HOLD; repair observability / use independent source"]
    C --> B
    B -->|"Yes"| D{"Provider, network, auth and capacity gates pass?"}
    D -->|"No"| E["Keep safe mode; investigate specific gate"]
    E --> D
    D -->|"Yes"| F["Run bounded probe and warm-up"]
    F --> G{"Probe stable without side effects?"}
    G -->|"No"| H["Stop warm-up; open/escalate incident"]
    G -->|"Yes"| I["Start limited canary"]
    I --> J{"User SLI, errors, quota, pool and data pass?"}
    J -->|"No"| K["HOLD / ABORT / safe mode"]
    J -->|"Yes"| L["Ramp one controlled step"]
    L --> M{"All recovery gates pass?"}
    M -->|"No"| K
    M -->|"Yes"| N["Restore normal admission gradually"]
    N --> O["Drain backlog and reconcile"]
    O --> P["Verify recovery and close by policy"]
~~~

## 30. Recovery plan YAML sample

~~~yaml
dependency_recovery_plan:
  version: "example-1.0"
  incident_id: "<internal-incident-id>"
  dependency: payment-provider-primary
  service_owner: payments-oncall
  incident_commander: "<role>"
  technical_lead: "<role>"
  vendor_liaison: "<role>"
  data_owner: "<role>"

  current_mode: SAFE_MODE
  stages:
    - name: readiness
      traffic_admission: 0
      connection_creation_rate: "<small-approved-limit>"
      queue_drain_rate: 0
      required_gates:
        - vendor_scope_and_quota_confirmed
        - dns_tls_auth_verified
        - telemetry_fresh
        - data_state_known_or_owned

    - name: probe
      traffic_admission: "<approved-probe-only>"
      max_concurrent_probes: "<small-limit>"
      side_effects_allowed: false
      required_gates:
        - handshake_success
        - bounded_latency
        - no_unexpected_429_or_5xx

    - name: canary
      cohort: "<approved-cohort>"
      max_qps: "<absolute-cap>"
      max_concurrency: "<absolute-cap>"
      max_new_connections_per_second: "<cap>"
      retry_budget: "<bounded-budget>"
      required_gates:
        - timely_valid_completion
        - data_integrity
        - quota_headroom
        - telemetry_coverage

    - name: ramp
      increments: "<approved-stages>"
      review_required_between_stages: true
      required_gates:
        - user_sli_stable
        - latency_and_errors_stable
        - pool_and_provider_capacity_stable
        - no_duplicate_side_effects

    - name: backlog_drain
      max_dispatch_rate: "<approved-rate>"
      max_concurrency: "<approved-limit>"
      preserve_ordering: true
      idempotency_required: true
      expiry_policy: "<business-policy>"

  hard_stops:
    - duplicate_or_conflicting_business_outcome
    - provider_quota_or_capacity_breach
    - latency_or_error_guardrail_breach
    - connection_or_handshake_storm
    - stale_or_missing_critical_telemetry
    - data_integrity_unverified

  decisions:
    approval_reference: "<decision-id>"
    operator: "<role>"
    verifier: "<role>"
    next_checkpoint: "<timestamp-and-timezone>"
    expiry_or_review_at: "<timestamp-and-timezone>"

  recovery_evidence:
    vendor_status_reference: "<source-reference>"
    internal_sli_reference: "<dashboard-reference>"
    data_reconciliation_reference: "<evidence-reference>"
~~~

This sample defines decision structure only. Concrete limits must come from load tests, quotas, SLOs, data contracts, and actual authorities—never deploy placeholders raw.

## 31. Pseudocode for coordinating reconnect and ramp

~~~text
function recover_dependency(dependency, plan):
    keep_safe_mode_enabled()
    assert incident_commander_and_owners_assigned()

    if not telemetry_is_fresh_and_representative():
        hold_recovery()
        return

    if not provider_network_auth_capacity_gates_pass():
        keep_safe_mode_enabled()
        investigate_failed_gates()
        return

    run_bounded_read_only_probes()
    warm_connections_and_critical_cache_with_limits()

    if probe_or_warmup_guardrail_failed():
        stop_new_connections_and_probes()
        keep_safe_mode_enabled()
        escalate_to_incident_commander()
        return

    for stage in approved_recovery_stages:
        require_approval_and_record_decision(stage)
        apply_stage_limits(
            traffic=stage.traffic_cap,
            qps=stage.qps_cap,
            concurrency=stage.concurrency_cap,
            connection_rate=stage.connection_rate_cap
        )

        observe_for_required_window(stage)

        if hard_stop_triggered():
            stop_ramp()
            stop_new_backlog_dispatch()
            preserve_callbacks_and_operation_state()
            move_to_approved_safe_mode()
            record_abort_evidence()
            return

        if not all_recovery_gates_pass():
            hold_current_stage()
            investigate_and_recheck()
            return

    restore_normal_admission_gradually()
    drain_backlog_with_idempotency_and_expiry()
    reconcile_unknown_business_operations()
    verify_user_outcome_data_and_capacity()
    close_only_when_internal_close_criteria_pass()
~~~

Pseudocode does not replace atomic config propagation, distributed rate limiting, transaction boundaries, or cancellation semantics. Real implementations must propagate stops across all workers without dropping accepted tasks.

## 32. Communications during recovery

### 32.1. Internal update

~~~text
DEPENDENCY RECOVERY UPDATE — INTERNAL
Incident ID: <INC-ID>
As of: <timestamp + timezone>
Vendor state: <state, source updated at, scope>
Internal mode: <SAFE_MODE / PROBE / CANARY / RAMP / NORMAL>
Current stage: <stage and policy version>

READINESS:
- Provider/quota: <evidence>
- Network/DNS/TLS/auth: <evidence>
- Pool/connection/handshake: <evidence>
- Capacity/queue: <evidence>
- Telemetry freshness/sample: <evidence>

USER AND DATA:
- Timely valid completion: <current vs baseline>
- Affected cohort: <scope>
- Pending/UNKNOWN/duplicate: <count, age, owner>
- Backlog/DLQ: <count and oldest age>

DECISION:
- <HOLD / CONTINUE / ABORT / RAMP>
- Approver/operator/verifier: <roles>
- Guardrails and stop conditions: <limits>
- Next checkpoint: <time + owner>
~~~

### 32.2. Customer update

~~~text
We have partially restored the <feature> path and are reopening
traffic gradually to ensure platform stability.
Some requests submitted earlier may still be awaiting
processing or reconciliation.
Please check your request status via <approved lookup channel>
before resubmitting actions that may create transactions or bookings.
We will provide another update once the next verification steps complete.
~~~

Never promise backlogs will auto-clear without evidence. Separate recovery of new actions from reconciliation of older operations.

## 33. Scenario A — Provider returns yet connection pools cause a storm

### 33.1. Context

An API provider exits an outage. The fleet runs 200 instances, each configured with min-idle pool 30. When circuits close, instances open fresh sockets simultaneously. TLS handshake CPU spikes, provider returns resets/429s, and pool waits and timeouts climb.

Numbers are hypothetical for training.

### 33.2. Analysis

- Theoretical fleet-wide min-idle demand is 6,000 connections if every instance warms its pool simultaneously;
- Instances fire handshakes nearly in lockstep;
- Local circuit states cause many instances to self-probe at once;
- Provider may lack full post-outage capacity or quota yet;
- Socket establishment alone does not prove application operations succeed.

### 33.3. Actions

1. Keep circuits/rate limits in protective mode.
2. Cap connection creation rates and concurrent handshakes.
3. Warm pools in small cohorts with jitter and observation.
4. Run read-only probes checking latency/errors/429s.
5. Step pools/traffic up by stage once capacity gates pass.
6. On guardrail breach, halt new connection creation and return to safe mode.

## 34. Scenario B — Queue backlog generates load exceeding quota

### 34.1. Context

Messaging provider recovers after 20 minutes. Queues hold 180,000 notifications while live quota permits limited throughput. Consumers autoscale from 10 to 300 workers, spiking 429s and delaying fresh messages.

### 34.2. Actions

- Verify quotas per account/endpoint and `Retry-After`;
- Lower consumer concurrency/dispatch rates;
- Separate fresh work from retry backlogs where semantics permit;
- Prioritize messages by approved deadlines/criticality;
- Enforce idempotency/dedup to avoid duplicates;
- Route poison messages to DLQ/quarantine;
- Track oldest age, delivery receipts, and customer impact.

### 34.3. Lesson

Falling queue depth does not prove recovery. Verify messages actually reached recipients per contract without duplicates, expired items followed policy, and fresh traffic kept sufficient capacity.

## 35. Scenario C — DB primary healthy while replicas and pools remain unready

### 35.1. Context

Post-failover, the DB primary accepts connections and passes health queries. However, replica lag stays high, app pools reconnect together, and several pre-outage transactions remain UNKNOWN.

### 35.2. Risks

- Read paths serve stale data;
- Write surges exceed connection/IOPS capacity;
- Split-brain if writer ownership was unverified;
- Write retries create duplicates;
- Trivial health queries mask lock/replication lag.

### 35.3. Actions

Verify writer/fencing, replication lag, transaction states, and schemas; cap pool creation; govern read/write paths per policy; reconcile UNKNOWNs; ramp app pools by cohort. Never fail back or reopen full reads/writes off `SELECT 1` alone.

## 36. Scenario D — IdP recovers into a token refresh storm

### 36.1. Context

Identity provider returns. Thousands of service instances hold expired tokens and refresh simultaneously. IdP returns 429s; clients keep retrying refreshes.

### 36.2. Actions

- Cap refresh concurrency and QPS;
- Use single-flight per token scope/tenant;
- Stagger refreshes with jitter;
- Refresh-ahead for expiring tokens per policy;
- Honor `Retry-After`;
- Never share tokens across tenants or skip audience/issuer/signature validation;
- Monitor login/refresh success and session expiries.

Never treat one passing token-endpoint probe as proof all client sessions recovered.

## 37. Scenario E — DNS updated yet sockets stay on old endpoints

### 37.1. Context

Vendor fails over to a new endpoint and updates DNS records. Some app instances keep persistent sockets open to the old endpoint while others resolve the new one. Failures linger across part of the fleet.

### 37.2. Actions

- Inspect DNS resolvers/caches and connection ages;
- Cross-check instance/client versions against real destination endpoints;
- Verify certificates/SNI on the new endpoint;
- Drain/recreate sockets by cohort instead of flushing fleet-wide;
- Track resets, handshakes, provider latency, and user SLIs;
- Confirm full fleet migration only with verified coverage.

## 38. Scenario F — Green vendor status while recovery ramp re-triggers errors

### 38.1. Context

Provider status switches to Operational. A 1% canary passes, yet stepping concurrency to 30% spikes 429s and p99. Queue oldest age keeps climbing.

### 38.2. Decision

HOLD/ABORT per guardrails, keep safe mode, record stage and evidence. Never push higher “to test one more time.” The vendor may be healthy at low load yet still lack headroom for projected traffic.

### 38.3. Post-decision analysis

Inspect quotas, capacity, account scope, traffic mix, cache warmth, pools, queues, and retries. Adjust ramp steps using load tests/contracts rather than inventing ad-hoc thresholds mid-incident without owners.

## 39. Recovery storm drills

### 39.1. Objectives

Tabletops/game days verify learners can:

1. Distinguish vendor recovery from internal readiness;
2. Calculate fleet-wide connection demand;
3. Bound half-open probes, handshakes, and reconnect rates;
4. Warm caches/pools by cohort;
5. Drain queues within capacity, deadlines, and priority;
6. Preserve idempotency, ordering, callbacks, and UNKNOWNs;
7. Enforce recovery gates and hard stops;
8. Step traffic gradually with approvals and checkpoints;
9. Halt ramps when telemetry drops or quotas/SLIs degrade;
10. Verify user outcomes/data integrity ahead of closeout.

### 39.2. 50-minute tabletop injects

| Time | Inject | Expected action |
| --- | --- | --- |
| 00:00 | Vendor status turns Resolved | Log source time/scope; hold safe mode |
| 00:05 | 200 instances all try opening min-idle pools | Calculate fleet-wide connection budget |
| 00:10 | Half-open probe rate spikes; provider returns 429 | Cap probes/concurrency |
| 00:15 | New DNS record live yet some sockets hit old IP | Separate DNS cache from connection reuse |
| 00:20 | Cache warm-up triples DB QPS | Halt warm-up; apply single-flight/rate limits |
| 00:25 | Queue backlog sits at 180,000 messages | Drain per quota/expiry/priority |
| 00:30 | Canary passes yet 30% ramp spikes p99 | HOLD; do not expand further |
| 00:35 | Payment callback arrives late after circuit re-opens | Preserve inbox/dedup/reconciliation |
| 00:40 | Region B telemetry loses freshness | Do not pass gate |
| 00:45 | IC shift handoff mid-hold | Hand off stage, limits, evidence, next checkpoint |

Timestamps and numbers are training illustrations. Real game days require approvals, scope, test accounts, stop conditions, and zero unintended real side effects.

### 39.3. Rubric

| Criterion | PASS | FAIL / NOT TESTED |
| --- | --- | --- |
| Readiness | Verifies vendor, transport, capacity, data, and telemetry | Trusts green status |
| Connections | Sets fleet-wide caps, staggering, jitter | Reconnects whole fleet simultaneously |
| Circuits | Keeps half-open probes tiny and bounded | Every instance fires multiple probes |
| Warm-up | Cohort-based, rate-limited cache/socket warming | Warms entire cache/pool at once |
| Queues | Drains within quotas, ordering, expiries, dedup | Replays all, ignoring guardrails |
| Ramp | Uses stages, approvals, observation windows | Jumps 0→100% immediately |
| Stops | HOLD/ABORT when SLIs/capacity/data worsen | Keeps ramping despite missing telemetry |
| Data | Preserves UNKNOWNs/callbacks | Deletes routes or drops pending items |
| Recovery | Verifies user outcomes and backlogs | Closes incident on vendor Resolved |
| Handoff | Transfers stage, policies, owners, checkpoints | Next shift rebuilds state from zero |

## 40. Postmortems on connection recovery

### 40.1. Blameless questions

- Why did all instances/workers reconnect simultaneously?
- Were pool sizes budgeted per instance or fleet-wide?
- Were connection lifetimes/idle timeouts synchronized?
- Were DNS caches, resolvers, and socket reuse understood accurately?
- Were half-open circuit probes capped fleet-wide?
- Did warm-up trigger cache stampedes or DB load spikes?
- Did queue retry timers carry jitter and expiries?
- Did backlog drains exceed quotas/capacity?
- Were recovery gates tied to user outcomes and data correctness?
- Was telemetry stale/missing at decision points?
- Who held HOLD/ABORT authority and were runbooks clear?
- Did tasks/side effects linger after the vendor announced Resolved?

### 40.2. Verifiable action items

| Action | Owner | Acceptance criteria |
| --- | --- | --- |
| Budget fleet-wide connections | Platform/Service owner | Game day never breaches provider/DB socket caps |
| Add jitter/staggering to reconnects and pool warm-ups | Runtime owner | Recovery test avoids handshake bursts |
| Cap half-open probes fleet-wide | Resilience owner | Probe counts stay inside approved budget |
| Isolate retry queues from fresh work | Messaging owner | Backlog drains never starve live traffic |
| Define recovery gates and hard stops | Incident management owner | Tabletop halts ramp on telemetry/quota/data failures |
| Add business recovery dashboard | SRE/Data owner | Tracks timely completion, UNKNOWNs, queue age, coverage |

Every action needs an owner, due date, test evidence, status, and retest—never “reconnect more carefully.”

## 41. Competency acceptance checklist for safe connection recovery

- [ ] Distinguished provider recovery, transport recovery, service recovery, business recovery, and backlog recovery.
- [ ] Understood reconnect storms, thundering herds, cold starts, cache stampedes, and retry amplification.
- [ ] Maintained fleet-wide connection budgets rather than single-instance max pools.
- [ ] Reconnect/backoff enforces jitter, bounded rates, deadlines/cooldowns, and cancellation.
- [ ] Connection creation and TLS handshakes carry concurrency/rate caps.
- [ ] Connection lifetimes/idle timeouts/keepalives match peers, NATs, and load balancers.
- [ ] DNS refreshes avoid fleet-wide flushes; account for DNS caches and socket reuse.
- [ ] Verified TLS/SNI/certs/mTLS without weakening security to reconnect.
- [ ] Half-open circuits enforce probe count/rate limits and avoid side effects.
- [ ] Warm-ups run by cohort with socket/cache/worker caps and stop conditions.
- [ ] Cache stampedes mitigated via single-flight, TTL jitter, or compliant refresh policies.
- [ ] Queue drains enforce rate/concurrency caps, expiries, ordering, idempotency, dedup, and DLQs.
- [ ] Retry timers/scheduled jobs staggered; green status never triggers replay-all.
- [ ] Ramp-ups bound both percentages and absolute QPS/concurrency/connection caps.
- [ ] Every stage specifies readiness gates, observation windows, owners, approvals, and next checkpoints.
- [ ] Hard stops cover data duplicates/divergence, quotas, latency, capacity, and telemetry freshness.
- [ ] Clarified HOLD, ABORT, ROLLBACK, and FAILBACK semantics.
- [ ] DB recoveries verify writers/fencing/replication/transaction states.
- [ ] Broker recoveries verify groups/partitions/offsets/consumer lag and dedup.
- [ ] Token refresh/credential recoveries avoid storms and keep security checks intact.
- [ ] Stateful operations preserve UNKNOWNs, callbacks, status queries, and reconciliation.
- [ ] Monitored RUM, synthetics, internal SLIs, provider status, capacity, and business ledgers together.
- [ ] Backlog recoveries track oldest age, throughput, expiries, and customer outcomes.
- [ ] Defined mitigated/recovered/closed independently.
- [ ] Incident Command keeps workstreams, decision logs, communications, and handoffs intact.
- [ ] Tabletops/game days practiced reconnect storms, pool warm-up, DNS, queue drains, and ramp aborts.
- [ ] Postmortems assign owned, dated, evidenced, retested actions.

**Key takeaway:** A freshly recovered dependency often cannot bear full load right away. Reconnects, DNS refreshes, TLS handshakes, circuit probes, cache warm-ups, and backlog replays can combine into a fresh overload wave. Hold safe mode, pass readiness gates, warm up small, step ramps gradually, drain backlogs inside capacity, and halt when guardrails trip. Return to normal only when **connections stabilize, user journeys succeed accurately, data aligns, backlogs resolve, and telemetry is trustworthy**.
