# Writing Runbooks for Cache Failures, Hotspots, and Stale Data

## 1. Runbook Objective: Fast, Accurate, and Free of Cascading Outages

In **DATA_CACHING**, caching **reduces latency and data-origin load**, while still requiring control over **correctness, freshness, and capacity**. When a cache fails, seemingly helpful reflexes—`FLUSHALL`, stretching TTLs, opening unbounded retries, or routing all traffic straight to the database—can escalate a minor glitch into a major outage.

An operational runbook must answer within the first few minutes:

1. How are users impacted: **slow responses, errors, stale data, or unauthorized data**?
2. Where is the fault: **local Caffeine, shared Redis, connection pools, network, origin loaders, invalidation, or indexes**?
3. What actions are permitted **immediately** to mitigate impact without corrupting data?
4. When should you **bypass the cache**, cap fallbacks, disable a region, or halt a rollout?
5. How do you prove recovery via **HTTP SLOs, origin QPS, HIT/MISS/ERROR, version/freshness, and user symptoms**?
6. When must you escalate severity, engage data owners, or open a security incident report?

**The paramount contract:** a cache may become temporarily unavailable, yet must never silently convert a Redis `ERROR` into `NOT_FOUND`, use stale data for decisions requiring immediate accuracy, or let tenant A see tenant B's data.

This lesson assumes no single topology. Redis, **Caffeine**, and **Spring Cache** examples must adapt to real infrastructure; all thresholds and numbers are **illustrative training values**, not production defaults.

## 2. Which Components Does the Runbook Cover?

~~~mermaid
flowchart TD
    U["Client / API gateway"] --> A["Spring Boot service"]
    A --> C{"Caffeine L1 if present"}
    C -->|"HIT"| H["Response"]
    C -->|"MISS"| R{"Redis L2 if present"}
    R -->|"HIT"| F["Fill L1 per policy"]
    F --> H
    R -->|"MISS"| D["Origin DB / Search / API"]
    R -->|"ERROR"| E{"Fallback policy"}
    E --> D
    D --> P["Cache fill / refresh"]
    P --> H
    W["UPDATE / INSERT / DELETE"] --> DB["Source transaction"]
    DB --> I["After-commit invalidation / outbox"]
    I --> R
    I --> C
~~~

For each cache region, on-call responders need a **dependency map**:

| Component | Responsible Owner | Must Know |
| --- | --- | --- |
| API/application | Service on-call | HTTP SLOs, timeouts, retries, breakers, rollouts |
| Redis cache | Platform/Redis on-call | Primary/replicas, Sentinel/Cluster, `maxmemory`, ACL, TLS |
| Caffeine L1 | Application on-call | TTLs, `maximumSize`/`Weight`, JVM count, heap/GC |
| Origin DB/search | Data/origin on-call | QPS, connection pools, lag, query latency |
| Events/outbox | Integration/event on-call | Pending counts, delivery lag, dead letters, replay |
| Security | Security/data owner | Tenant/permission isolation, PII, credential/key leaks |

**Never assume Redis is the authoritative source.** For most cache-aside apps, the origin database/service decides the true version; Redis and Caffeine hold fast serving copies. Authorization, payment, reservation, or balance decisions must follow the business domain's origin/transaction contracts.

## 3. Prerequisites Before Incidents Happen

A runbook helps only when prepared while systems are healthy:

- Maintain a **cache catalog**: owners, cache names/regions, Redis prefixes, TTLs, origins, serializers/key schemas, data classifications, and invalidation paths.
- Dashboards tracking HTTP request p95/p99, 5xx, timeouts, cache HIT/MISS/ERROR, Redis client latency, origin QPS, and saturation.
- **Feature flags** or controlled tuning knobs: bypass a region, dial down cache prewarm, cap origin fallback, throttle deep-page admission.
- `CacheErrorHandler`/adapters distinguishing **MISS vs. ERROR** explicitly and preventing cache outages from producing invalid business outcomes.
- Circuit breakers/bulkheads or equivalent bounds on fallback paths.
- Distributed tracing/sampled logs **free of raw keys/tokens/PII**.
- Ways to check **origin versions/watermarks** for freshness-sensitive regions.
- Procedures for temporary elevated permissions, dangerous Redis command approvals, deploy rollbacks, and incident commander escalation.
- Isolated test environments for fault injection—never test network partitions in production.
- Baselines segmented by time and traffic class (day/night, shopping seasons, promos).

**Never write passwords, Sentinel secrets, Redis connection URLs with credentials, or access tokens into runbooks.** Document only where to obtain secrets safely and which approvals are required.

## 4. Incident Opening Template

A copyable template for incident tickets/channels using non-sensitive metadata:

~~~text
INCIDENT: cache-catalog-degradation
Severity: SEV-2 (illustrative level)
First observed: <UTC timestamp>
Affected API/cache family: productDetailV3
Environment / region: prod / region-a
Symptoms: HTTP p99 high; Redis GET timeout rate up
Customer impact: 5xx / high latency / stale read (choose exact)
Source of truth: catalog database
Redis mode: standalone / Sentinel / Cluster
Current deploy, config and key-schema version: ...
Observed HTTP p99, error rate, source QPS: ...
Cache HIT / MISS / ERROR by layer: ...
Redis client pool/pending commands/network: ...
DB health / replication lag / source freshness: ...
Mitigation taken and exact time: ...
Risk of serving wrong data: yes / no / unknown
Next checkpoint / incident commander / owner: ...
~~~

Never put `userId`, email addresses, tokens, raw search terms, full Redis keys, or JSON payloads containing personal data into incident labels. To trace an item, use an **opaque incident correlation ID** with proper access controls and retention.

**Incident timestamps** require explicit timezones (e.g., UTC or UTC+7 offset); clocks across hosts can drift. Measure intra-process durations with monotonic clocks. Never declare exact commit→cache lag by subtracting two unsynchronized wall clocks.

## 5. Severity Classification by Impact

Reference matrix—tailor to organization policy:

| Level | Examples | Priority |
| --- | --- | --- |
| **SEV-1 / P0** | Cross-tenant cache HIT, permission/PII leak, stale data causing bad transactions, major wide outage | Stop wrong responses immediately; escalate to security/business; enforce origin authority |
| **SEV-2 / P1** | Redis outage causing widespread 5xx, origin DB near saturation, fleet-wide p99 breach | Mitigate and halt cascading failures; coordinate Redis/DB/on-call |
| **SEV-3 / P2** | Single-region HIT drop, hot-key tail latency, lagging refresh queue, contract-bounded staleness | Isolate region, shed load, restore within budget |
| **SEV-4 / P3** | Minor key churn, long-horizon memory warning with no user impact | Schedule capacity/TTL tuning and monitor |

**Final severity depends on business impact, not any single metric.** A post-release hit-rate drop where HTTP p99 and origins hold steady ranks lower than an ultra-fast cache HIT serving revoked permissions.

For SEV-1, **data safety overrides performance**: take suspect regions out of service and read origins or restrict endpoints immediately. Never wait for red p99 charts before treating authorization leaks as incidents.

## 6. First 0–5 Minutes: Observe, Isolate, Mitigate

**T0 — Capture user impact:**
- How many requests/users are affected? Which endpoints/regions/tenants/locations?
- How much did HTTP 5xx, p95/p99 latency, bad responses, and gateway retries jump?
- Did it follow a deploy, flag flip, expiry wave, Redis failover, or batch write?

**T1 — Classify the pattern:**
- `cache.error` rising → client/Redis/network.
- `cache.miss` rising while errors hold flat → cold keys, TTL, invalidation, eviction, key schema.
- `cache.hit` stays high yet data is wrong → stale/permission/key collision; start consistency triage.
- Redis node CPU spikes on one key group → hot keys, large values, or command patterns.
- Origin QPS spikes despite flat HTTP traffic → stampede, retry amplification, bypass/down cache.

**T2 — Protect healthy systems:**
- Cap origin fallbacks; block unbounded queues.
- Throttle prewarm, refresh, and non-essential background jobs.
- Halt correlated rollouts and roll back only if **schema/permission-safe**.
- Never crank up every timeout/retry or wipe all of Redis "just to test."

**T3 — Engage the right owners:**
- If permissions/data are affected, page data owners/security.
- If Redis failover/CPU/memory degrades, page Redis on-call.
- If the database saturates, align with origin owners **before** wide cache bypasses.

**T4 — Checkpoint every change:** log every adjustment and timestamp; change one variable at a time so recovery signals aren't confused with workload shifts.

## 7. Quick Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A["API errors/slowness or stale response"] --> B{"Suspected authz/data wrong?"}
    B -->|"Yes"| C["Isolate region; bypass/fail closed if needed; engage security/data owner"]
    B -->|"Unclear/No"| D{"Cache ERROR/timeouts rising?"}
    D -->|"Yes"| E["Inspect client pool, network, Redis health/failover"]
    D -->|"No"| F{"HIT down / MISS up?"}
    F -->|"Yes"| G["Check TTL, eviction, new key version, source amplification"]
    F -->|"No"| H{"High latency from hot key/large payload?"}
    H -->|"Yes"| I["Measure commands/payload/CPU, mitigate hotspot safely"]
    H -->|"No"| J["Inspect origin load, refresh, index lag, JVM GC, request queues"]
    E --> K["Bound fallbacks; monitor 5xx/p99/QPS"]
    G --> K
    I --> K
    J --> K
    C --> K
    K --> L["Validate origin version, user SLOs, and convergence scope"]
~~~

This tree is a **starting point**, not a substitute for full investigation. Redis timeouts, DB saturation, and stale reads can strike simultaneously. When incidents cross layers, **protect origins and access boundaries first**, then optimize hit ratios.

## 8. Signals That Prevent Misdiagnosis

| Signal | Do Not Jump to Conclusion | Next Check |
| --- | --- | --- |
| Redis `SLOWLOG` empty | Client `GET`s aren't slow | Pool waits, pending queues, network/TLS, serializers |
| Hit rate dropped | Redis server broken | Key-schema rollout, eviction/TTL, request mix |
| Normal Redis CPU | Zero hot keys | Network egress, hot client keys, oversized payloads |
| Fast server `GET`s | Fast HTTP p99 | Origin loaders, thread pools, GC, queues |
| Cache `DEL` returns OK | Every L1/CDN cleared | Multi-JVM invalidation, versions/probes |
| Cache `MISS` | Origin confirms absent | Origin loads and real `NOT_FOUND` |
| Redis timeout after `SET` | Server didn't write entry | Unknown outcome / lost ACK, version guards |
| Node failover finished | API fully recovered | Driver discovery, reconnects, app latency |
| Redis `used_memory` fell | Zero stale data remains | Origin versions, TTLs, keyspaces, readers |
| Raising TTL boosts HITs | Data is fresh enough | Stale age, consistency SLOs, invalidation lag |

**Measure both end-to-end at the app and per-tier separately.** Never add cache `GET` p99 and DB query p99 together pretending that equals HTTP p99; track a dedicated HTTP histogram.

## 9. Runbook A — Redis Connection Errors or Command Timeouts

**Trigger:** `Cache.get` fails with `timeout`, `connection refused`, `READONLY`, misrouted `MOVED/ASK`, or pool errors alongside rising HTTP p99/5xx.

### Observe Before Intervening

1. Inspect **error distribution** by app instance, region/AZ, Redis node, command family, and deploy timestamp. Never lump `GET` together with `SET`, `DEL`, or slow scripts.
2. Compare **client-observed `GET` p95/p99** against Redis server execution times. Fast server execution does not rule out pool waits or network hops.
3. Measure **connection acquisition, connect/TLS handshake, pending queues, and command replies** separately rather than assuming server CPU.
4. Pinpoint **where timeouts happen**: DNS, TCP connect, pool borrow, in-flight commands, topology discovery, or failover reconnect.
5. Check client retry counts, elapsed wall time, and HTTP deadlines. A 200 ms HTTP budget multiplied across three retry tiers triggers far more commands than expected.
6. Check Redis primary/replica roles and failovers in live topology; never redirect writes to replicas "to test."

### Safe Mitigation

- Engage configured circuit breakers: **trip open** to stop dispatching doomed attempts, without blindly letting 100% traffic smash the origin.
- For non-strict/public reads with **policy-approved fallbacks**, strictly cap DB concurrency and overall deadlines.
- For authorization, inventory, balances, or transactional data, **fail closed / read authoritatively** per contract; never serve stale "to rescue availability."
- Cut retries and halt non-essential warming/refreshes while the backend degrades.
- If correlated with a config/driver deploy, evaluate rolling back to configs **compatible with existing key/value schemas**.
- Ramp traffic back gradually while watching origin QPS and HTTP p99 once Redis stabilizes.

**Never count Redis `TIMEOUT` as `MISS`.** `MISS` means the lookup succeeded and found nothing; `ERROR` demands separate metrics and error handling. Never cache `NOT_FOUND` when origin lookups fail too.

### Escalation Criteria

If Redis fails across multiple nodes, flaps failovers repeatedly, saturates DB fallbacks, or triggers broad 5xxs, raise severity and bring in Redis, origin, and platform on-call. Isolated blips self-heal; **tail amplification** dictates impact.

## 10. Distinguish Connect Timeouts, Command Timeouts, and Pool Exhaustion

Three problems all appear as "Redis timeout" yet demand distinct responses:

| Phase | Symptoms | Common Causes | Actions |
| --- | --- | --- | --- |
| **Connect/DNS/TLS** | New sockets fail/hang; existing sockets may still work | Network partition, DNS, TLS certs, Redis listener | Inspect network/certs/topology; cap reconnect storms |
| **Pool acquisition** | Long waits borrowing connections while Redis sits idle | Undersized pools, leaked connections, blocking commands, pending bursts | Inspect borrow waits/utilization; cap concurrency and fix leaks |
| **Command response** | Socket acquired, yet `GET`/`SET` misses deadline | Network RTT, server queue/CPU, big payloads, hot keys | Compare driver/server metrics, payload sizes, command mixes |

Illustrative latency budget:

~~~text
HTTP deadline:                       300 ms
Auth/validation:                      20 ms
Cache operation budget:               55 ms
Source fallback (if permitted):      165 ms
Serialize/respond reserve:            35 ms
Scheduling/queue margin:             25 ms
Total:                               300 ms
~~~

Configuring `connect timeout=20ms` or `command timeout=55ms` **does not automatically bound a cache call to 55 ms** if pool waits, topology discovery, or retries run outside individual timeouts. Enforce an **absolute request deadline** and pass remaining budgets to fallbacks.

If the HTTP deadline expires while a Redis future keeps running, work continues consuming resources. Canceling a client-side `Future` does not mean Redis **rolled back the command**; for `SET`/`INCR`/`DEL`, track unknown outcomes and idempotency.

## 11. Redis Inspection Commands: Read-Only First, Strictly Controlled

These commands are **investigative examples**, not unconditional mandates on production. Connect only via authenticated endpoints under proper authorization; limit sensitive output in consoles/tickets.

~~~redis
PING
INFO server
INFO clients
INFO stats
INFO memory
INFO persistence
INFO replication
INFO commandstats
INFO keyspace
LATENCY LATEST
SLOWLOG LEN
~~~

**How to read them:**

- `PING` proves one Redis path answered right now; it **never proves** app `GET` p99 or origin consistency are healthy.
- `INFO clients`: inspect connection counts, blocked clients, and pressure signals alongside app pool/driver metrics.
- `INFO stats`: command throughput, keyspace hits/misses, evictions/expirations—these are **instance-wide Redis totals**, not hit rates per Spring cache region.
- `INFO memory`: used memory, fragmentation, and pressure; `maxmemory` applies per Redis instance/node, not per key prefix.
- `INFO replication`: role, link state, and offsets; never assume replicas hold every ACKed write under async replication.
- `INFO commandstats`: per-command-family CPU/time hints at hot commands while omitting client-side waits.
- `LATENCY LATEST`, `SLOWLOG LEN`: server-side latency indicators, never replacements for client/app timers.

`SLOWLOG GET` can expose command arguments/keys depending on commands/versions; run only when authorized and **never paste raw PII-bearing output** into broad incident channels.

To inspect one specific key **in test or an approved production workflow**, use `TYPE`, `PTTL`, or `MEMORY USAGE` on **opaque keys**. Never use raw access tokens/emails as keys or dump raw payloads into logs. In Redis Cluster, target the slot-owning node cleanly per client/proxy behavior.

**Never run** `KEYS *`, `MONITOR`, `FLUSHDB`, `FLUSHALL`, `DEBUG`, heavy scripts, or ad-hoc `CONFIG SET` in production "just to check." They leak data or trigger outages. Key-inspection needs belong in audited, bounded, topology-aware workflows.

## 12. Redis Sentinel/Cluster Failover: Let Drivers Handle Topology

Under **Sentinel**, replicas promote when primaries drop; **Sentinel does not proxy `GET`/`SET` traffic**. App drivers must discover the new primary via Sentinel-aware configuration. Under **Redis Cluster**, keys map to hash slots; clients must handle topology refreshes and `MOVED`/`ASK` redirects.

Failover timeline:

~~~text
T0 Old Redis primary stops responding.
T1 Client GETs time out / reset connections; some writes fail.
T2 Sentinel/Cluster agrees on new topology.
T3 Driver refreshes topology and reconnects.
T4 Commands route to the right primary/slot.
T5 HTTP errors, latency, and origin QPS return to baseline.
~~~

**T4 does not equal T5.** App pools, DNS/TLS, retries, and saturated DBs can keep hurting long after Redis recovers.

Checklist:

1. Verify real deployment mode: standalone, Sentinel, or Cluster—never run Cluster logic against Sentinel.
2. Confirm **Lettuce/Jedis** drivers carry topology-aware settings and compatible versions.
3. Match Redis roles/health against client targets; never hardcode old primary hosts.
4. On `READONLY` errors when writes hit replicas, fix role routing/reconnect per driver—it is **not a `MISS`**.
5. On `MOVED`/`ASK`, verify slot maps/Cluster setup; on `CROSSSLOT`, fix key/hash-tag/command design instead of raising timeouts blindly.
6. Measure application recovery-to-SLO, not just Sentinel election speed.
7. Audit Redis writes around failover: async replication can drop ACKed writes; origin databases/versions remain authoritative.
8. Cap retries and fallbacks so Redis blips do not spiral into DB outages.

If Redis also serves as **distributed locks, leases, or coordination state**, losing writes across failover is far riskier than losing cache snapshots. Never claim Sentinel/Cluster grants fencing/linearizability automatically; defer to the distributed protocol owner.

## 13. Runbook B — Redis Memory Pressure and Surging Evictions

**Trigger:** `used_memory` nears limits, `evicted_keys` climbs sharply, cache MISSes and origin QPS rise, tail latency worsens, or writes fail per eviction policy.

Distinguish **expiration** from **eviction**:

- **Expiration:** entry hits its TTL and is removed on access or via active expiry.
- **Eviction:** Redis actively drops entries under memory pressure per `maxmemory-policy`.
- **App invalidation:** explicit code `DEL`/clear on origin mutations, not memory eviction.
- **Restart/restore:** cold caches occurring without TTL or key-design edits.

Steps:

1. Check `maxmemory`, `maxmemory-policy`, used memory, and fragmentation via authorized telemetry.
2. Compare key counts, eviction rates, and value-size distributions against baselines.
3. Isolate which region bloated cardinality: long-tail searches, filter/page permutations, tenant scope, or a new key schema.
4. Hunt for **no-TTL** or overly long-TTL entries where data only needs brief caching.
5. Check whether Caffeine L1 memory/GC is rising alongside Redis pressure.
6. Curb **deep-page/rare-query admission**, cap payload sizes, and dial back warming safely.
7. Add RAM/shards only once workload and cost make sense; never buy hardware to mask broken key designs.
8. Adjust TTL/eviction policies only after reviewing freshness SLOs and testing in canary.

**Never clear all of Redis** "to free memory": wiping caches multiplies origin QPS and triggers stampedes against weakened databases.

## 14. Large Keys and Large Values: Look Beyond Key Counts

A region holding a few thousand keys can still consume gigabytes if each entry caches a multi-thousand-item JSON search dump.

Symptoms:

- High Redis egress bandwidth and high client deserialization CPU.
- `GET` p95/p99 scaling with payload bytes even when Redis server execution looks quick.
- Redis memory climbing while distinct key counts stay flat.
- Caffeine `maximumSize` sitting below limits while heap/GC strains.
- `DEL`/clearing large collections spiking latency or delaying memory reclamation depending on types/commands.

Controls:

- Cache **page-limited** projections carrying only needed fields rather than dumping entire datasets under one key.
- Enforce caps on page sizes, serialized value bytes, and filter combinations/admission.
- Use Caffeine `maximumWeight` with an explicit byte-oriented weigher when sizes vary; `maximumSize` **never caps heap bytes**.
- Sample Redis key sizes using approved tooling; avoid `--bigkeys` or cluster-wide scans at peak without assessing load impact.
- Bypass caching for massive/rarely reused responses yielding poor ROI.
- Align client timeouts with **permitted payload sizes** rather than extending timeouts unboundedly.
- Watch serializer compatibility; decode failures are never clean cache `MISS`es.

**Application-side bounds** outlast raw Redis memory upgrades. When arbitrary inputs mint millions of keys, enforce validation, rate limits, and admission rules.

## 15. Runbook C — Hot Keys, Hot Shards, and Request Skew

A **hot key** absorbs disproportionate operations or bandwidth, bottlenecking a single Redis node/slot, network link, app thread pool, or origin loader. A **hot shard** is a slot group/shard drawing skewed traffic, often from clustered hot keys.

~~~text
Total Redis GET: 100,000 / s across 6 nodes.
Normal distribution: ~16,700 GET/s/node.
Yet one key product:HOT draws 45,000 GET/s.
The node owning that slot bears disproportionate load.
~~~

Numbers model an example, not hard Redis limits.

### Diagnosis

1. Compare per-node command QPS, CPU, network, client queues, and latency.
2. Identify skewed **cache families** first without exposing PII-laden raw keys.
3. Classify read-heavy hot keys vs. write-heavy counters vs. huge values: each needs a different fix.
4. In Redis Cluster, check hot hash slots—especially overused `{hash-tags}`.
5. Inspect hot-key TTLs: do synchronized expirations spark loader stampedes?
6. Check cross-JVM concurrency and retry amplification on hot-key origin loads.
7. Check for **hot singleton locks** or serialized contention inside app loaders.

### Safe Case-by-Case Mitigations

- **Read-heavy, public, low-churn:** evaluate per-instance Caffeine L1, request coalescing, or controlled read copies backed by invalidation/freshness contracts.
- **Synchronized hot-key TTL expiry:** apply TTL jitter, budgeted pre-expiry refresh, or stale-while-revalidate **only when domain rules permit**.
- **Write-heavy counters/coordination:** never replicate/partition keys blindly and break atomicity; redesign data models/coordination properly.
- **Large hot values:** trim projections/pages; compress carefully weighing CPU/security, or skip caching.
- **Overloaded `{hash-tags}`:** review key placement/slot layouts with cluster owners under migration plans rather than rewriting cluster tags rashly mid-incident.

**Never append random suffixes to keys on writes/reads indiscriminately** if tight invalidation or version consistency is needed. Read-replication splits amplify write fan-out, staleness risk, and RAM; prove net benefit and enforce consistency rules.

## 16. Runbook D — Cache Stampedes, Thundering Herds, and Penetration

Related yet distinct failure modes:

| Issue | Pattern | First-Line Defenses |
| --- | --- | --- |
| **Stampede** | Concurrent callers `MISS` the **same hot key** simultaneously | Single-flight, loader concurrency caps, jitter |
| **Thundering herd** | Masses of keys expire together, spiking loads | TTL jitter, staggered warm-up, admission control |
| **Cache penetration** | Repeated queries for non-existent keys always `MISS` | Input validation/rate limits, policy-approved negative cache |
| **Hot-key breakdown** | One critical key expires/evicts, slamming the origin | Prewarm, hot-key shielding, versioned handling |
| **Retry storm** | One logical request fires cascading Redis/DB retries | Bounded retries, jittered backoff, breakers |

Signals:

~~~text
HTTP requests:             10,000 / s
Cache effective HIT:           90%
Normal source reads:        ~1,000 / s

Redis outage, unbounded full fallback:
Possible source reads:     ~10,000 / s
Source amplification:          10x
~~~

This simplified model assumes one origin query per miss; coalescing, retries, and negative caching shift real totals. **Never equate raw miss counts with DB QPS**: one miss can fan out retries or coalesce dozens of waiters into one loader.

### Mitigations During an Active Herd

1. Separate Redis `ERROR` vs. `MISS`, inspect origin pools/queues, and track origin QPS.
2. **Enforce hard ceilings** on loader concurrency and queue depths; shed or fail fast past limits.
3. Pause non-essential prewarms and background refreshes.
4. Enable JVM-local single-flight where supported; across multiple JVMs add explicit coordination or compatible cache protocols.
5. Serve bounded stale public data **within permitted ages**—never for authz, checkout, or balances.
6. On backend recovery, allow **capped half-open probes** rather than letting every instance flush/reload together.
7. Confirm origin QPS, HTTP p99, and stale-read ratios return inside budgets.

**Distributed locks do not cure every stampede automatically**: expired leases, dead holders, and retries can still launch duplicate loaders; locks require fencing and concurrency testing. Often bounded fallbacks + origin protection + stale rules stay safer than complex locking.

## 17. Runbook E — Investigating Stale Data (*Stale Reads*)

HTTP 200 and fast cache `HIT`s **prove nothing about freshness**. Staleness is defined against an authoritative source and a **freshness contract**.

Example:

~~~text
Source DB product P42: price=120, version=8, committed T0.
Redis L2 product P42: price=100, version=7.
Caffeine L1 JVM B:   price=100, version=7.
GET after commit:    returns v7, breaching stale budget.
~~~

### Triage Steps for "Data Didn't Update" Reports

1. Confirm **product/resource, tenant/scope, API class, and timestamp** using opaque references—never paste raw PII/keys into tickets.
2. Read the **authoritative source** in an independent request/transaction; verify version, commit state, and deletion/permission state.
3. Inspect cached payloads/versions across **exact region, key schema, L1/L2, and deployment cohort** using authorized tools.
4. Trace timelines across **source commit → index publish → invalidation enqueue → consumer completion → L1/CDN propagation → client observation**.
5. Check the contract: strong/read-your-writes, bounded eventual, or public best-effort. Stale data inside budget can be valid; stale permissions/checkout prices are never valid.
6. Separate **true staleness** from wrong-scope queries, serializer bugs, legacy key rollouts, search index lag, or stale CDNs.
7. Whenever unauthorized exposure or transactional errors loom, **bypass/fail closed immediately** per policy instead of waiting for TTL expiry.
8. Record the last observed stale response and confirm convergence via independent probes/source checks.

**Never manually patch a Redis key** in production without verifying origin version, serializer format, and active writers: manual `SET`s get overwritten by old loaders/events and create false confidence.

## 18. Five Primary Causes of Stale Reads and Symptoms

| Cause | Symptom | Check |
| --- | --- | --- |
| **Long TTL / missing invalidation** | Origin at `v8`, cache keeps `v7` with active TTL | TTL rules, writer events, after-commit hooks |
| **Lost or delayed invalidation** | Outbox pending, consumer errors, old key stays `HIT` | Event ID/version, DLQ, lag, retries |
| **Caffeine L1 on other JVMs** | Redis holds `v8`/`MISS`, yet some replicas return `v7` | Per-instance L1 `HIT`/TTL, pubsub/invalidation fan-out |
| **Late-loader stale resurrection** | `DEL` succeeded, yet `v7` reappears shortly after | Concurrent `MISS`, origin snapshots, `SET` order |
| **Unupdated search index/CDN** | DB `v8`, Redis query `g8` embeds index `g7` or browser serves old HTTP | Index watermarks, publish order, `Age`/`ETag`/`Cache-Control` |

Additional culprits:

- `@Cacheable` and `@CacheEvict` targeting **different `cacheName`s, managers, or key generators**.
- Negative `NOT_FOUND` markers persisting after a successful `INSERT`.
- Async Redis replication dropping an ACKed invalidation/write across failover.
- Spring `@Transactional` AOP advisor ordering running eviction before DB commit.
- Out-of-order `v8` event arriving after `v9` and downgrading caches.
- Batch updates changing list/search/counts while code evicts only entity detail keys.

**Never "fix staleness" by slashing TTLs blindly without root-causing.** Short TTLs spike origin QPS/outages while cross-tenant `HIT`s, late loaders, and wrong generations keep failing.

## 19. Distinguish Commit, Invalidation ACK, and User-Visible Freshness

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant O as Outbox/Event
    participant R as Redis L2
    participant B as Caffeine L1 JVM B
    participant U as Reader
    W->>DB: UPDATE v8
    DB-->>W: COMMIT
    W->>O: Publish committed event
    O->>R: DEL key or publish generation g8
    R-->>O: ACK
    Note over R,B: B still holds v7 until event arrives
    U->>B: GET product
    B-->>U: v7 stale
    O->>B: Invalidate/update generation
    U->>B: Retry GET
    B-->>U: v8 matching origin
~~~

There are at least **four distinct milestones**:

- **Source commit:** `v8` durably committed in DB transaction.
- **Event enqueued/delivered:** invalidation intent persisted/received.
- **Cache operation ACK:** client received ACK for Redis `DEL`/`SET`.
- **Consistency observed:** every read path within contract stops serving `v7`.

For bounded eventual consistency, track propagation lag. For read-your-writes, callers can pass a **minimum `sourceVersion`** to skip stale cache entries in that session or read from origin by design—never make them wait out TTLs.

**`@CacheEvict(beforeInvocation=false)` typically runs after normal method return**, not automatically after DB commit. `@TransactionalEventListener(AFTER_COMMIT)` enforces timing within Spring-managed transactions, yet in-memory events are lost on crashes right after commit. Transactional outboxes boost durability **without making Redis + fleet-wide Caffeine invalidation atomic**.

## 20. Diagnosing Key Mismatches: Successful Delete on the Wrong Entry

Example:

~~~java
@Cacheable(cacheNames = "productDetailV3",
           cacheManager = "redisCacheManager",
           key = "@productKeys.of(#p0, #p1)")
public ProductSnapshot get(String tenantRef, String id) {
    return source.read(tenantRef, id);
}

@CacheEvict(cacheNames = "products", key = "#p1")
public void evict(String tenantRef, String id) {
    // WRONG REGION AND KEY: never touches the GET entry.
}
~~~

`ProductSnapshot` and `productKeys` are illustrative; the `@CacheEvict` snippet is **deliberately buggy** to highlight the anti-pattern.

### Investigation & Fix

1. Check the registry for logical region, `CacheManager`, and **physical Redis prefixes**.
2. Align exact **key factories** across `GET`, `PUT`, `EVICT`, refreshes, and event consumers.
3. Confirm inputs cover tenant, locale, role, projection, sort/page, and schema version.
4. Check rolling deploys running both `V2`/`V3` writers/readers; new regions never purge old regions implicitly.
5. Test on isolated Redis with synthetic keys verifying physical eviction of the exact key.
6. Never log raw tokens/emails/keys to compare; stick to approved opaque test IDs and fingerprints.
7. Fix key/region mapping, canary the change, and watch stale-version metrics.

**Clearing an entire region stresses origins heavily** by pushing traffic straight to DBs. Prefer planned exact-key/namespace invalidation or bounded bypasses over `FLUSHALL`.

## 21. Late Loaders: Why Stale Copies Reappear Right After `DEL`

Race sequence:

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Redis
    participant S as DB/source
    participant B as Writer B
    A->>C: GET P42
    C-->>A: MISS
    A->>S: Load v7
    S-->>A: v7
    Note over A: A pauses before cache fill
    B->>S: COMMIT v8
    B->>C: DEL P42
    C-->>B: ACK
    A->>C: SET P42=v7
    Note over C: Stale v7 resurrected
~~~

Whenever **stale entries pop back right after deletion**, inspect concurrent origin loaders, async cache fills, refresh jobs, TTL resets, and `SET`/`DEL` interleavings.

**Mitigation:** temporarily bypass the affected region or halt suspect prewarm/refresh writers while bounding origin reads; never loop `DEL` infinitely on the same key while loaders keep rewriting `v7`.

**Permanent fixes** depending on contract:

1. **Versioned keys/generations:** readers capture generation `g7` pre-load and write only into `g7`; writer commits `v8` and advances `g8`; post-commit readers read `g8`.
2. **Conditional writes/fencing:** `SET` succeeds only if version ≥ active minimum; compare/write must be atomic in the storage tier/slot.
3. **Origin check pre-publish:** verify revisions before caching where correctness requires, weighing round-trip cost.
4. **Read-your-writes minimum version:** callers carrying a minimum version reject cached `v7`.
5. **TTL and stale budgets:** acceptable only where eventual consistency permits temporary staleness.

Test deterministically using **`CountDownLatch`/barriers** to pause a reader between origin load and cache fill while the writer commits and invalidates, then release the reader. Never use random sleeps that miss the race window.

## 22. When May Stale Data Be Served?

A runbook cannot simply say "return old cache when Redis fails." Classify strictly:

| Data Type | Stale Permitted? | Conditions |
| --- | --- | --- |
| Public product description | Possibly | Bounded stale age; no legal/visibility breach |
| Slowly changing public catalog | Possibly | Published cache policy with version/TTL |
| Search results with index lag | Possibly | Explicit ranking/visibility rules and lag bounds |
| Reference price (non-committal) | Depends | Timestamped; never used as checkout price |
| Checkout price / reservation | **Never** commit from stale | Authoritative read / transaction |
| Checkout inventory | **Never** commit from stale | Origin reservation protocol |
| Recently revoked access/entitlement | **Never** when immediate revoke applies | Authoritative authorization / version |
| Account balances, payment limits | **Never** decide from stale | Authoritative transaction |
| Reset tokens, OTPs, credentials | **Never** treat stale as valid | Security state / expiry / revocation |

In HTTP, `stale-if-error` operates at HTTP cache layers (CDNs/browsers) via headers. **It does not apply automatically to Redis or Caffeine** unless the application implements equivalent logic. Likewise evaluate `stale-while-revalidate` per tier's boundary and TTL.

Once Caffeine `expireAfterWrite` drops an entry from normal lookup, never assume `getIfPresent` returns expired bytes for stale fallback. To support controlled stale fallbacks, model **separate retention/soft expiry/hard expiry** and still verify permissions before serving.

## 23. Invalidation for Lists, Searches, and Negative Caches: Avoid Missing Queries

Updating one product rarely ends at `productDetail`:

~~~text
Before: Product P42 in category=office, price=100.
After:  Product P42 in category=books, price=250.
~~~

Impacted caches:

- Product detail `P42`.
- List `office`: `P42` must leave.
- List `books`: `P42` must appear.
- Price filters/ranges and price-sorted pages.
- Category counts, facets, and summary counts.
- Search result pages, rankings, and index generations.
- Negative/empty query caches that previously excluded `P42`.
- Tenant/visibility projections when permissions change.

**Do not invalidate only pages currently listing `P42`**: queries that **previously returned empty or omitted `P42`** may now need to include it.

### Fixing Stale Lists

1. Verify the origin transaction committed and origin/index generations are queryable.
2. Separate **data-origin freshness** from **index publication lag**; never advance active generation until index `g8` is ready.
3. Enumerate impacted cache families via dependency graphs/registries.
4. For high-cardinality query caches, prefer **category/index generations** over scanning individual query keys.
5. Enforce convergence deadlines and warm-up caps post-invalidation.
6. Check rollback/outbox logic so rolled-back transactions never advance generations.
7. Test queries across old/new categories, sort/page edges, counts/facets, and negative caches.

**A committed SQL `UPDATE` does not mean search indexes already hold the new state.** Track `origin commit → index publish → fresh cache read`.

## 24. Multi-JVM Caffeine L1: Redis Is Fresh Yet Some Replicas Stay Stale

Failure signature:

~~~text
JVM A: Caffeine L1 P42 v8
JVM B: Caffeine L1 P42 v7
Redis: P42 v8

Requests via LB to A -> correct.
Requests via LB to B -> stale.
~~~

Typical sign: **the same endpoint alternates between old and new data**, often pinned to specific instances/AZs while Redis CLI shows updated values.

Steps:

1. Confirm each JVM runs its own **independent Caffeine L1** and TTL.
2. Compare origin vs. served versions **per instance** using opaque trace/instance IDs without PII.
3. Inspect invalidation fan-out: Pub/Sub, message bus, version registries, or TTL-only expiry.
4. If events drop during pod restarts/network blips, verify **reconciliation**—not single fire-and-forget pushes.
5. Temporarily bypass L1 on suspect regions if contracts allow and Redis/origins hold headroom.
6. Where L1 stays active, narrow stale windows via version checks/shorter TTLs per contract—never assume `Redis DEL` touches L1.
7. Watch Caffeine eviction/expiry, heap/GC, and concurrency; wiping all L1 caches spikes Redis QPS sharply.
8. Post-fix, probe **multiple JVMs** actively rather than celebrating a single `GET` from an operator laptop.

**`CompositeCacheManager` does not provide automatic L1/L2 coherence**, and sharing cache names across managers does not unify instances. Build explicit adapters, invalidation protocols, and multi-JVM integration tests.

## 25. Runbook F — Authorization Errors or Data Leaks: Stop Leakage First

**SEV-1 Triggers:** user/tenant A receives tenant B's cached entry; a cache `HIT` grants revoked permissions; keys/traces embed access tokens, phones, emails, or sensitive fields; private payloads land in public CDNs.

**First priority is never "restore high HIT rates."**

1. **Isolate the leaked path:** disable/bypass the region or force authoritative checks via feature flags. When safety isn't proven, **fail closed** on sensitive operations.
2. Scope affected endpoints, regions/key schemas, tenant/permission dimensions, and deploy cohorts without guessing from one sample.
3. Page security/data owners and the incident commander. Log accountable owners and decisions.
4. Check whether **authorization runs before cache `HIT`s**. Spring `@Cacheable` skips method bodies on hits; if repositories held the only permission check, hits bypass security.
5. Audit `GET` key factories against entity/service scopes: missing tenant, role/policy version, locale, or visibility flags cause logical collisions.
6. Check HTTP `Cache-Control` and CDNs for public/private isolation—Redis `DEL` leaves edge caches intact.
7. Audit whether raw tokens/PII spilled into Redis keys, logs, APM, RDB/AOF snapshots, backups, or support tickets; trigger credential rotation/revocation per security playbooks if needed.
8. Never paste raw keys/tokens into incident rooms; share redacted evidence under restricted access.
9. Patch code/key schemas and cut over to a clean namespace. **Never dual-read** old under-scoped namespaces just to keep HITs warm.
10. Re-enable caching only after cross-tenant, role-revocation, and hit-path authz tests pass.

**Deleting keys alone does not fix broken authorization code.** As long as apps write under-scoped keys, new entries leak identically.

## 26. Transaction Rollbacks and Outboxes: Don't Misdiagnose Healthy Caches

Unexpected data may stem from an **uncommitted or rolled-back DB transaction**, not stale Redis caches:

~~~text
T0 DB product P42 v7.
T1 Writer BEGIN UPDATE v8, uncommitted.
T2 Reader in another transaction sees v7 per isolation.
T3 Writer ROLLBACK -> origin stays v7.
T4 GET returning v7 is CORRECT; do not flush Redis.
~~~

Conversely:

~~~text
T0 DB COMMIT v8 and outbox event in same transaction.
T1 Process crashes before consumer runs.
T2 Redis stays v7, outbox pending.
T3 Consumer retries/replays and invalidates.
~~~

Checks:

- Did the authoritative origin **COMMIT**? Verify via an independent DB read outside the writer's transaction/persistence context.
- Spring `@CacheEvict(beforeInvocation=false)` **does not automatically run after commit**; AOP advice order can evict pre-commit.
- Did `@TransactionalEventListener(AFTER_COMMIT)` execute inside a managed transaction? Post-commit crashes still drop in-memory events.
- Was the outbox event **written inside the same DB transaction**, protected from premature delivered marks, and paired with retry/backoff?
- If `v9` delivers before `v8`, can consumers **regress cache versions** backward?
- When Redis `DEL`/`SET` times out, ACKs may drop post-execution; handle **unknown outcomes** via idempotent, version-aware retries.
- Did negative `NOT_FOUND` entries survive after an `INSERT` committed? Did events match exact region/key scopes?

**When outboxes back up:** slow down consumer retry storms if Redis/origins saturate; enforce event ordering/versions and replay idempotently; never mark events delivered before caches converge. For immediate revocations, never rely solely on async events without authoritative gates.

## 27. Budgeted Fallbacks: Keep Redis Outages from Crashing the Database

When caches fail, apps may read origins directly. Forwarding **100% of HTTP traffic** straight to databases designed for low miss rates is catastrophic:

Model:

~~~text
10,000 req/s, effective HIT 90%:
  Normal DB load ~1,000 reads/s

Redis outage with unbounded fallback:
  Potential DB load ~10,000 reads/s

Origin surge: ~10x before counting retries.
~~~

Clarify protection layers:

| Mechanism | What It Protects | What It Does Not Solve Alone |
| --- | --- | --- |
| **Request deadline** | Caps total wait against caller budgets | Concurrent request counts |
| **Bulkhead/semaphore** | Caps concurrent origin queries | Value freshness/correctness |
| **Rate limit** | Caps origin reads/s | May force shedding/rejects |
| **Circuit breaker** | Stops hammering dead cache backends | Origin floods when traffic falls back |
| **Single-flight** | Coalesces concurrent loads per key | Usually JVM-local without distributed protocol |
| **Bounded retry+backoff** | Prevents retry storms | Idempotency of `SET`/`INCR` |
| **Stale fallback** | Relieves origin pressure | Valid only per data class/age policy |
| **Load shedding** | Preserves core survival under overload | Rejects excess traffic |

Illustrative `GET` flow (**must be tailored to domain/policies before production use**):

~~~text
GET trustedKey with absoluteDeadline:
  authorize request at security boundary

  if cacheBreaker permits and remainingTime > minimumBudget:
      try cache GET within remaining operation budget
      on HIT:
          validate required scope/version
          return cached result
      on MISS:
          continue to source load
      on TIMEOUT/ERROR:
          increment cache_error; do not call it MISS

  if staleEligible AND businessPolicyAllows AND valueWithinHardStaleAge:
      return explicitly stale response with appropriate metadata

  if sourceBulkhead has no permit OR sourceRateLimit rejects:
      fail fast with documented error / service unavailable

  source = authoritativeRead with remaining deadline
  if source successful:
      optionally fill cache with version/fence and bounded TTL
      return source value (or valid NOT_FOUND)
  else:
      return source failure; NEVER synthesize NOT_FOUND from timeout
~~~

When endpoints enforce `read-your-writes` or `minVersion`, cached/stale entries below `minVersion` are **invalid**, even inside TTLs.

**Never enable three stacked retry layers** (gateway + service + Redis client) without totaling max attempts. Retry only safe operations within remaining deadlines under idempotent/unknown-outcome rules.

## 28. Minimum On-Call Dashboard Suite

Runbook dashboards should align panels onto **one shared time window**:

| Group | Charts/Series | How to Read |
| --- | --- | --- |
| User impact | HTTP throughput, 5xx, p95/p99, timeouts | Real caller impact |
| Cache path | HIT/MISS/ERROR by `cache`, `layer` | Cold cache vs. broken cache |
| Cache latency | GET/PUT/LOAD/REFRESH histograms | Which phase drives p99 |
| Redis client | Pool wait, pending commands, connect/command fails | Client-side queuing/failures |
| Redis server | CPU, memory, evictions, `INFO` stats | Server/instance pressure |
| Topology | Primary/replica status, failovers/reconnects | True recovery progress |
| Origin DB | QPS, pool wait, query p99, saturation | Whether fallbacks threaten outage |
| Cache correctness | Origin/cache version mismatches, stale serves | Stale data / wrong permissions |
| Invalidation | Outbox pending, lag, errors, replay attempts | Dropped/delayed events |
| JVM | GC pauses, heap, Caffeine stats/evictions | L1 hurting app latency |
| Rollout | Releases, flags, key-schema versions, regions | Correlate deploys |

Metric names depend on implementation; logical catalog:

~~~text
app.cache.read.duration{cache,layer,outcome}
app.cache.write.duration{cache,layer,outcome}
app.cache.load.duration{cache,source,outcome}
app.cache.refresh.duration{cache,mode,outcome}
app.cache.invalidation.duration{cache,outcome}
app.cache.stale_serve.total{cache,policy}
app.cache.version_mismatch.total{cache,policy}
app.cache.fallback.total{cache,outcome}
app.cache.retry.total{cache,operation,error_class}
outbox.pending{event_family}
~~~

In Micrometer/Prometheus, series normalize with `_seconds_bucket`, `_count`, `_sum` suffixes; **never assume metrics exist before instrumenting them**.

**Never embed user IDs, tenant IDs, raw keys, tokens, or per-key HMAC digests as metric labels.** Investigate hot keys via authorized sampling instead of public per-key labels.

## 29. Illustrative Prometheus Queries to Pinpoint Incidents

Assuming `app_cache_read_duration_seconds_count` exports `cache`, `layer`, and `outcome`:

**Error ratio per cache region and tier:**

~~~promql
sum by (cache, layer) (
  rate(app_cache_read_duration_seconds_count{outcome="error"}[5m])
)
/
clamp_min(
  sum by (cache, layer) (
    rate(app_cache_read_duration_seconds_count[5m])
  ),
  0.001
)
~~~

**`MISS` rate (without mixing errors into `MISS`):**

~~~promql
sum by (cache, layer) (
  rate(app_cache_read_duration_seconds_count{outcome="miss"}[5m])
)
~~~

**p99 Redis L2 `HIT` latency from classic histograms (if buckets are published):**

~~~promql
histogram_quantile(
  0.99,
  sum by (le, cache) (
    rate(app_cache_read_duration_seconds_bucket{
      layer="l2",outcome="hit"
    }[5m])
  )
)
~~~

**Caveats:** metric names and buckets are illustrative; verify real exposition first. `histogram_quantile` approximates quantiles based on bucket boundaries and sample counts. **Never average per-JVM p99s**; sum histogram buckets first, then compute fleet quantiles. Low traffic creates noisy percentiles.

Read error ratios do not reflect `Cache.put`/`DEL` failures; watch operation-specific metrics separately. A zero error rate when circuit breakers **already stopped calling Redis** does not prove Redis is healthy—inspect request volume, breaker states, and HTTP/origin QPS together.

## 30. Cleaning a Corrupt Region/Key: Exact Scope, Dry Run, Throttled

Once a region holds corrupt data needing cleanup, avoid blanket wipes:

1. Confirm **cache family, owner, security classification**, and origin/fallback capacity.
2. Pick the narrowest scope: one broken key, an approved tenant partition, or one **region version**/generation.
3. On incompatible schema changes, prefer **switching to a fresh namespace** over scanning/deleting millions of keys during peak hours.
4. Halt old writers and late async loaders before cleaning—otherwise keys reappear.
5. Dry-run exact physical prefixes via isolated/audited tooling: project key counts, memory, cluster nodes, and command load.
6. For multi-key cleanup, run **bounded `SCAN`** per applicable node verifying exact approved prefixes (`SCAN` is non-atomic).
7. Where approved, `UNLINK` offloads memory freeing off the command path; keys disappear logically immediately while RAM reclamation lags asynchronously. Pick `DEL`/batches to match your environment.
8. Bound batch sizes/rates and abort if Redis CPU/p99 or origin QPS breach thresholds.
9. Verify zero residual keys and **zero old writers**, then watch stale metrics post-cleanup.
10. Document cleanup timestamps, remaining legacy TTLs, backup retention, and rollback/retirement plans.

**Never run `FLUSHALL`, `FLUSHDB`, or `KEYS *` casually** to wipe a region. Evaluate Spring Redis `Cache.clear()` scanning/batching strategies too, since clearing huge regions creates heavy load. Require explicit approvals rather than making bulk cleanup a knee-jerk reflex.

## 31. Recovering from a Redis Outage: Prevent Cold-Cache Stampedes

Redis replying to `PING` again **does not mean** apps should immediately slam it with 100% traffic or launch full prewarms.

Recovery sequence:

1. Confirm Redis topology/roles stabilized and client reconnect/command errors dropped.
2. Check whether DB/search origins already have queues/connection saturation; keep breakers cautious while origins struggle.
3. Run bounded **half-open probes** checking `GET`/`SET`/`DEL` and latency per cache family.
4. Verify serializers, schema versions, and key/tenant scopes stayed intact across failover/restart.
5. Shift traffic back to Redis in increments while tracking HTTP p95/p99 and DB QPS.
6. Prewarm only **hot sets** under budget—skip deep pages, long tails, and single-user queries.
7. Apply TTL jitter/coalescing so refilled keys don't expire simultaneously.
8. Monitor L1/L2 `HIT`/`MISS`/`ERROR`, Redis memory, evictions, origin QPS, and retries.
9. Check **freshness/invalidation lag**: restored snapshots can serve stale bytes unless guarded by versions/generations.
10. Close incidents only once user SLOs, DB headroom, and consistency probes pass—not Redis metrics alone.

**Redis RDB/AOF restores can bring back stale snapshots**; never treat restored backups as source of truth. If restored keys reflect obsolete versions, advance namespaces or invalidate under tested protocols.

## 32. Define "Recovered" with Measurable Criteria

"Redis is green" is insufficient. Serious incidents require concrete **Definition of Recovered** gates:

~~~text
User-facing:
  HTTP 5xx and p95/p99 returned to agreed SLO for stable window.
  No confirmed cross-tenant/unauthorized reads.
  Public freshness window within published budget.

Cache:
  HIT/MISS/ERROR rates match workload-normal baseline or planned cold start.
  Redis client timeouts/retries/reconnects controlled.
  Caffeine L1 instances converge; no stale version after SLA.
  Cache writes/invalidations actually complete as designed.

Source:
  DB/search QPS, pool wait and saturation under safe capacity.
  No runaway fallback/prewarm/retry backlog.

Topology:
  Redis primary/replica or Cluster slots stable.
  No repeated failover or stuck client topology.

Delivery:
  Outbox/invalidation events not stuck beyond policy.
  Event version monotonic; no late-loader stale resurrection.

Operations:
  Flags/config and exact mitigation time documented.
  Temporary overrides have owner, rollback and expiry.
~~~

**Anchor each criterion to real system thresholds and hold windows**, rather than hardcoding 100 ms across every service. If telemetry cannot confirm a check, report **unverified** rather than assuming pass.

For incidents involving sensitive data exposure, complete required **security incident response and credential/backup/log remediation** even after API latency normalizes.

## 33. Case Study A — Redis Outage Cascading Into Database Overload

Suppose a catalog app runs 12 Spring Boot pods sharing Redis at 6,000 HTTP req/s with 92% normal effective `HIT`. Origin DBs are sized for normal misses, not 100% traffic.

### Illustrative Timeline

| Time | Event | Signal |
| --- | --- | --- |
| 09:00 | Redis primary loses connectivity | Client connection errors jump |
| 09:01 | App retries 3× per `GET` | `GET` p99 and pending queues surge |
| 09:02 | Requests fall through to DB | Origin QPS leaps from ~480 to ~6,000/s |
| 09:03 | DB pool blocks, requests time out | HTTP 5xx spikes while failover runs |
| 09:04 | Breaker trips open; origin fallback capped | DB query queue starts shrinking |
| 09:06 | Sentinel/driver connects to new primary | Redis `GET`s resume replying |
| 09:08 | Half-open probes; traffic ramps gradually | Redis errors and DB load drop |
| 09:12 | API SLO stabilizes across window | Bounded hot-key prewarm starts |

Timings illustrate a **training scenario**, not guaranteed Redis/Sentinel RTOs.

### Math & Action Plan

Pre-incident origin reads:

\[
6000\times(1-0.92)=480\ \mathrm{reads/s}.
\]

During an uncapped Redis outage: up to **6,000 reads/s**, a **12.5x** spike (higher with DB retries, lower with single-flight). **Never substitute one equation for load tests.**

Response sequence:
1. Classify `GET` failures as `ERROR`, never `MISS`.
2. Halt unbounded retries and background warming/refresh jobs.
3. Open Redis breakers within deadlines; engage origin bulkheads/rate limits.
4. For stale-eligible public text, apply hard-bounded stale rules; for authz/checkout, hit origin or fail closed.
5. Investigate Sentinel/topology and Redis servers; avoid unauthorized manual failovers.
6. When Redis recovers, restore traffic **paced to origin and cache health**, not all at once.
7. Verify read correctness and check failover write losses before closing.

**Pitfall to avoid:** raising Redis timeouts from 100 ms to 10s when the HTTP deadline is 300 ms—that traps threads longer and fails requests before fallbacks even run.

## 34. Scenario B — One Hot Product Triggers Tail Latency and Stampedes

During a launch, `P-HOT` draws tens of thousands of requests/s. One 300 KiB Redis key takes massive `GET` load on a fixed 5-minute TTL, causing dozens of pods to `MISS` simultaneously on expiry.

### Symptoms

~~~text
Total Redis QPS normal, yet one node/slot egress spikes sharply.
Redis GET p99 jumps on the hot-key node.
Origin product read QPS spikes every 5 minutes.
Caffeine L1s across JVMs expire together.
HTTP tail latency pulses in lockstep with cache expiration.
~~~

### Resolution Steps

1. Confirm whether traffic is hot **reads** vs. write-heavy counters and identify the cache family.
2. Inspect per-node network/CPU/latency; never assume clean `SLOWLOG` means zero hotspots.
3. Check response byte size, serializer overhead, concurrent waiters per key, and origin loader rates.
4. Shrink payloads via compact projections/bounded pages where business contracts permit.
5. For public/stale-tolerant data, use per-instance Caffeine L1/refresh **paired with versioning/invalidation**—never replicate permission-sensitive entries casually.
6. Apply per-JVM single-flight plus bounded distributed coordination if justified, testing leases/fencing.
7. Break synchronized expiry via TTL jitter or budgeted pre-expiry warming matching freshness SLOs.
8. If `{hash-tags}` cram keys onto one Cluster slot, review slot placement and migration plans with cluster owners.
9. Post-change, compare `GET` p99, shard balance, origin QPS, hit rates, and stale age.

**Never tack random suffixes onto reads/writes** to "shard a hot key": that shatters hit ratios and amplifies origin reads. Any read-replica key fanning must preserve **value equivalence and invalidation**, or performance patches turn into stale-data incidents.

## 35. Scenario C — Stale Cache After `UPDATE` Because One JVM Missed the Event

A commerce service runs Redis L2 and Caffeine L1 across 8 pods. DB holds product `v7`, then a `PATCH` commits `v8`.

~~~text
T0 JVM A and JVM B L1 both cache v7.
T1 Product PATCH on JVM A: DB COMMIT v8.
T2 Redis DEL P42 -> ACK.
T3 JVM A L1 invalidates P42.
T4 JVM B offline when invalidation event arrives.
T5 JVM B returns, keeps serving v7 from local L1.
T6 Users see v7 and v8 alternating via load balancer.
~~~

An operator inspecting Redis alone—seeing `MISS`/`SET v8`—**misses the ongoing L1 failure completely**.

### Resolution Steps

1. Verify `v8` truly committed via an independent origin DB transaction.
2. Probe multiple instances/cohorts, comparing response versions safely.
3. Audit TTL/Caffeine refresh policies and invalidation fan-out for offline consumers/dropped events.
4. Under immediate-freshness contracts, bypass L1 safely or enforce version gates rather than waiting out TTLs.
5. Implement reconnect/resume reconciliation instead of fire-and-forget broadcasts.
6. Test late loaders: pause a `v7` reader pre-fill, commit `v8` + `DEL`, resume reader to `PUT v7`, and enforce versions/fencing/generations.
7. If lists/searches still return `g7`, confirm **index publication** before bumping active generations.
8. Confirm rolled-back updates never leak uncommitted `v8` payloads.
9. Measure stale-read duration, Redis ops, L1 `HIT`/`MISS`, and origin QPS after fixes.

**Definition of fixed:** new requests past the contract deadline cannot receive `v7` from any consistent-scope JVM/region. Prove via active multi-pod probes rather than a single Redis `DEL`.

## 36. Regular Drills Using Controlled Fault Injection

Unrehearsed runbooks often lack critical permissions, dashboards, or toggles during live emergencies. Run regular **game days** on staging/test clusters matching risk cadence, with explicit owners, rollbacks, and safe stop triggers.

| Drill | Fault Injected in Isolated Env | Must Observe & Recover |
| --- | --- | --- |
| Redis connection refused | Stop test listener | Error classification, bounded fallbacks |
| TCP blackhole | Proxy drops packets | Connect timeouts vs. refused, request deadlines |
| Pool exhaustion | Hold all test pool sockets | Pool borrow waits, backpressure |
| Command timeout/ACK loss | Proxy delays/drops replies | Unknown write outcomes, retry guards |
| Sentinel primary failover | Kill/promote test primary | Driver discovery, reconnect, SLO RTO |
| Redis Cluster slot shift | Test reshard/driver refresh | `MOVED`/`ASK`, accurate routing, no retry storms |
| Big values | Seed bounded oversized entries | Deserialization/network/heap effects |
| Hot-key expiry | Concurrent requests on one key | Loader amplification, origin QPS |
| Mass key expiry | Fake clocks/aligned TTLs | Jitter effectiveness, origin load shedding |
| Caffeine misses event | Pause test consumer during commit | Stale window, reconnect reconciliation |
| Late loader | Latch between load and cache fill | Old version rejected cleanly |
| Outbox delay/replay | Pause consumer; send dupes/out-of-order | Lag, idempotency, monotonic versions |
| Search index lag | Delay test index publish | `g7` never cached under `g8` |
| Cross-tenant key check | Synthetic tenants, identical IDs | Zero unauthorized data leakage |
| Cache schema migration | Blue/green `V2`/`V3` readers | Zero decode leaks, safe rollback |
| Redis cold restore | Restore legacy test snapshot | Stale data never promoted erroneously |

**Never run `FLUSHALL`, drop packets, or kill primaries on production Redis for casual practice** outside approved chaos-engineering controls. Testing `connection refused` does not cover silent blackholes because wait profiles differ dramatically.

### Game-Day Scoring Criteria

- Responders locate the right runbook/dashboard within permission bounds.
- Fault classified accurately (cache, origin, hotspot, or stale) within target time.
- Zero raw PII/secrets pasted into logs or tickets.
- Mitigations never push origin QPS over budgets.
- Zero stale serving for authz/checkout.
- Flag/schema rollbacks executed cleanly without wiping unrelated keyspaces.
- Before/after telemetry covers HTTP SLOs, origin QPS, cache errors/HITs, and freshness.
- Ambiguities documented back into runbooks with owners and review dates.

## 37. Anti-Patterns to Avoid During Incidents

| Anti-Pattern | Why Dangerous? | Better Alternative |
| --- | --- | --- |
| Redis timeout ⇒ `MISS` | Hides outages, floods origins | Track `ERROR`, bound fallbacks |
| Raise all timeouts/retries when Redis fails | Traps threads, sparks retry storms | Absolute deadlines, breakers/backoff |
| `FLUSHALL` over one stale key | Freezes entire cluster, crashes DB | Scoped invalidation/bypass |
| Unapproved `KEYS *` or `MONITOR` in prod | Heavy overhead / PII exposure | Bounded metrics and audited sampling |
| Redis `DEL` ACK ⇒ L1 clean everywhere | Caffeine lives per JVM | Fan-out/versioning/probes |
| Raise TTL to cure DB overload | Violates stale SLAs silently | Admission, origin budgets, valid invalidation |
| Serve stale for authz/revocation/checkout | Security and business defects | Authoritative gates / fail closed |
| Empty Redis `SLOWLOG` ⇒ client healthy | Pools/network/serializers can lag | Client & app histograms |
| High pool wait ⇒ just raise pool size | Masks leaks, inflates concurrency | Root-cause leaks and backpressure |
| Hot key ⇒ add random suffixes | Destroys HIT rate and consistency | Coalescing, bounded replica rules |
| Hot key ⇒ uncoordinated duplicate copies | Stale copies serve wrong answers | Versioned fan-out / TTL alignment |
| Old outbox event overwrites newer version | Stale regression | Monotonic versions / fencing |
| DB rollback reverts Redis writes | Redis lives outside DB transactions | After-commit/outbox protocols |
| Redis recovers ⇒ enable 100% prewarm | Triggers cold-start stampedes | Gradual ramps / prioritized hot sets |
| Delete caches before halting old writers | Deleted keys resurrect immediately | Drain/stop writers, then scoped cleanup |
| One laptop `curl` works ⇒ resolved | Skips other JVMs/tenants/regions | Multi-pod probes / fleet SLOs |
| Raw keys/emails as metric labels | Cardinality blowups / PII leaks | Bounded family/outcome labels |
| Watch HIT rate alone | Hides staleness, 5xx, origin overload | Track latency + errors + freshness + origin QPS |
| Roll back to under-scoped V2 schema | Re-opens cross-tenant leaks | Bypass / authoritative origin reads |
| Treat `Cache.clear()` as trivial | Scans/deletes massive keyspaces | Audit writer/batch strategy and load |
| Leave temporary flags toggled forever | Leaves bypasses/costs running | Assign owners, expiry, post-incident cleanup |

## 38. On-Call Incident Checklist

~~~yaml
# Illustrative runbook checklist, not executable Spring/Redis config.
service: DATA_CACHING
chapter: Operations
topic: Writing Runbooks for Cache Failures, Hotspots, and Stale Data
incident:
  startTime: recorded-with-timezone
  severity: based-on-user-and-correctness-impact
  scope: cache-family-backend-region-cohort
  incidentCommander: named
  sourceOwnerAndCacheOwner: contacted
triage:
  httpLatencyAnd5xx: checked
  cacheHitMissError: distinguished
  clientPoolAndPending: checked
  redisTopologyAndMemory: checked
  sourceQpsAndPool: checked
  sourceVersionAndFreshness: verified
  hotKeysAndLargeValues: assessed-with-privacy
containment:
  dataAccessSafety: before-performance
  cacheBypass: scoped-only-if-safe
  sourceBulkhead: bounded
  retriesAndDeadlines: bounded
  backgroundWarmupRefresh: throttled-if-needed
  regionCleanup: no-unapproved-flushall
recovery:
  topologyAndClient: stable
  trafficRamp: gradual
  sourceCapacity: safe
  outboxAndL1Coherence: verified
  staleReads: within-contract
  apiSlo: restored-and-observed
communication:
  impactAndTimeline: documented
  secretsAndPiiInLogs: forbidden
  customerStatus: according-to-incident-process
followup:
  temporaryOverrides: tracked-with-expiry
  rootCauseHypotheses: evidence-backed
  regressionAndChaosTests: scheduled
  ownerAndRunbookReview: assigned
~~~

**Ten questions before running any high-impact command:**

1. Is the goal lower latency, lower origin load, or stopping wrong data?
2. Does impact stay within one region/key or hit the whole Redis instance/Cluster?
3. Are authoritative origins and customer/tenant scopes verified?
4. Does the responder hold proper permissions/approvals?
5. What happens to DB/search QPS if caches turn into sudden `MISS`es?
6. Is there a rollback path for flags/configs and explicit stop triggers?
7. Could this command leak raw keys/tokens or stall Redis?
8. How many Caffeine replicas and legacy writers are still active?
9. Can we test on staging or dry-run first?
10. Which metric proves this action actually improved health?

**Failing to answer these questions** means escalate rather than running sweeping keyspace operations blindly.

## 39. Handover and Incident Status Update Templates

To align multiple teams, updates need **concrete facts and decisions**, never vague notes like "Redis broken" or "restarted."

### Initial Internal Update

~~~text
Incident: INC-CACHE-<Synthetic ID>
Start: <timestamp + timezone>
Severity: <P0/P1/P2 per org>
Affected: <API/cache family/backend/deployment cohort>
Customer impact: <latency/5xx/stale/scope>
Last known good source version / freshness budget: <verified>
Observations:
  HTTP p99 = ...
  cache GET ERROR/MISS/HIT = ...
  Redis client pool wait / reconnect = ...
  Source QPS and saturation = ...
Current containment:
  <bounded fallback/bypass/throttle/stop rollout>
Safety constraints:
  <No stale for authz/checkout; no FLUSHALL; no raw PII logging>
Owner / next checkpoint: <role/time>
Uncertainty: <what has NOT been verified>
~~~

### Post-Mitigation Update

~~~text
Action at <time>:
  <one scoped change>
Result measured at <time>:
  HTTP p99 before/after = ...
  Cache ERROR before/after = ...
  DB/source QPS before/after = ...
  Latest stale version observed / age = ...
Remaining risk:
  <old L1 values, pending outbox, unstable topology, etc>
Next action and safety gate:
  <gradual ramp, version probe, source verification>
~~~

External customer notices must follow **organizational incident-communication procedures**, disclosing zero internal topologies, tokens, Redis keys, or customer payloads. Coordinate legal/security owners immediately whenever data exposure occurs.

### Postmortem: Blameless Follow-Up

Capture:

1. Customer-visible impact and timezone-anchored timeline.
2. Initial trigger and amplifiers (retry storms, missing origin bulkheads, stale L1...).
3. Detection gaps: missing or delayed alerts/metrics.
4. Which mitigations helped vs. worsened origin QPS.
5. Commands/flags changed, who approved them, and when they reverted.
6. Correctness check: did staleness breach SLAs, leak tenants/permissions, or drop writes?
7. Workload/capacity before, during, and after, plus end-to-end RTO.
8. Runbook sections that failed or misled responders.
9. Regression tests, dashboards, owners, and due dates.
10. Security response and retention remediation outcomes if sensitive data spilled.

**"Redis recovered" is never a root cause analysis.** Identify the spark, propagation paths, and why blast-radius isolation failed.

## 40. Self-Check Questions and Drill Exercises

1. Why must Redis `TIMEOUT` never be counted as a cache `MISS`?
2. When Redis `GET` p99 spikes while `SLOWLOG` sits empty, name three places to inspect next.
3. Distinguish connect timeout, pool acquisition wait, and command timeout.
4. Why does raising timeouts typically worsen outages under tight HTTP deadlines?
5. With 90% cache `HIT`s at 10,000 req/s, calculate baseline origin reads before/after a Redis outage and state assumptions.
6. How do bulkheads, circuit breakers, and rate limiters differ in responsibility?
7. Give two reasons never to run `FLUSHALL` to fix one stale region.
8. Does `SCAN MATCH` provide an atomic snapshot across Redis Cluster?
9. How does Redis `UNLINK` differ from `DEL` during memory reclamation?
10. Does low Redis server CPU prove there is no hot key?
11. When one key draws heavy `GET`s, which metrics separate CPU, network, serializer, and origin-load bottlenecks?
12. Why can splitting a hot key into random suffixes worsen `HIT` rates?
13. How does a cache stampede differ from a thundering herd?
14. Which phenomenon does TTL jitter dampen, and which correctness issue does it leave unsolved?
15. Does `@Cacheable(sync=true)` guarantee single-flight across multiple JVMs?
16. During Redis failures, why can public descriptions use bounded stale fallbacks while permission revocations cannot?
17. Why can JVM B's Caffeine L1 keep returning `v7` even after Redis `DEL`?
18. Trace a late-loader race across `GET MISS`, origin `v7`, writer commit `v8`, `DEL`, and `SET v7`.
19. How do generation/version fences block old loaders from rewriting stale snapshots?
20. Does `@CacheEvict(beforeInvocation=false)` guarantee execution after DB `COMMIT`?
21. Does `@TransactionalEventListener(AFTER_COMMIT)` prevent event loss on post-commit crashes?
22. How does a transactional outbox help, and why does a post-commit stale window remain?
23. Can an out-of-order `v8` event arriving after `v9` regress caches if consumers `SET` unconditionally?
24. After inserting a product behind a negative `NOT_FOUND` marker, what must happen?
25. Why might both old and new category lists need invalidation when a product switches categories?
26. If search indexes lag at `g7` while app code bumps generation `g8`, what bug occurs?
27. Distinguish Redis source versions, key schema versions, and HMAC secret versions.
28. Does Sentinel failover completion prove APIs have recovered within SLO?
29. How do handling steps differ among `MOVED`/`ASK`, `READONLY`, and `CROSSSLOT`?
30. When Redis recovers, why ramp traffic and cap prewarming gradually?
31. Write concrete recovery criteria spanning APIs, DB origins, and freshness instead of Redis `PING`.
32. Upon detecting a cross-tenant cache `HIT`, what is the immediate first priority?
33. Why is running Redis `DEL` insufficient without fixing authorization/key scopes?
34. Name three places where PII inside keys can linger after live Redis TTLs expire.
35. How must p99 latency histograms be aggregated across multiple JVMs?
36. Why avoid raw keys or per-key HMAC digests as metric labels?
37. How do you prove an incident affects only JVM B's L1 rather than cluster-wide Redis?
38. Design a fault test contrasting `connection refused` vs. silent TCP blackholes.
39. How do you simulate dropped ACKs after Redis `SET` while validating unknown-outcome handling?
40. Sketch a 15-minute runbook for an endpoint facing a hot key, climbing staleness, and DB saturation simultaneously.

### Group Tabletop Exercise: Running a Simulated Incident

Instructors can hand groups these metrics:

~~~text
08:59  HTTP p99=90ms; Redis GET error=0.1%; DB QPS=500.
09:00  Rollout key schema v5 onto 50% instances.
09:01  Redis MISS surges; DB QPS=3,500.
09:02  One hot category query hits synchronized TTL expiry.
09:03  Search index stuck at g27; code publishes generation g28.
09:04  Stale results appear in one AZ holding old Caffeine L1.
09:05  DB pool wait climbs; HTTP p99=900ms; 5xx=7%.
~~~

**Paper-only instructions (touch no live systems):**

- Identify at least **three concurrent root causes**: key-schema rollout/cold keys, herd/origin saturation, and generation/L1 coherence.
- Assign severity from user and correctness impact.
- Propose containment steps that **do not flood DB QPS indefinitely** and never cache `g27` index hits under `g28`.
- Specify flags/regions to bypass safely and where fail-closed rules apply.
- Map telemetry/checkpoints across origin, Redis, and app owners.
- Define exit criteria proving API latency, origin QPS, and freshness recovered.
- List at least five regression tests preventing recurrence.

**Passing criteria:** clearly separates cache vs. origin faults; rejects `FLUSHALL`/blind retries; bounds fallbacks; enforces permissions and origin generations; assigns cleanup/rollback owners and evidence-backed closure gates.

## 41. Conclusion: Runbooks Must Protect Origins and Correctness Alike

**Writing runbooks for cache failures, hotspots, and stale data** is an essential operational skill in **DATA_CACHING**. Strong runbooks guide responders swiftly from **user impact** to **exact root faults**, distinguishing Redis timeouts/pool waits, memory evictions, hot keys/large values, stampedes, invalidation lag, stale Caffeine L1s, and late-loader resurrections.

When caches fail, **honor deadlines, bound retries and origin fallbacks**, align Redis/DB owners, and ramp recovery deliberately. When hotspots hit, inspect nodes, slots, bandwidth, payloads, and loaders before sharding or replicating keys. When staleness strikes, compare **origin commits/versions across Redis, L1, search indexes, and CDNs**, auditing permission boundaries alongside delayed/dropped events. Never mistake a Redis `DEL`, `PING`, or fast `HIT` for end-to-end correctness.

**Caffeine, Redis, and Spring Cache** fulfill distinct roles; matching cache names do not grant cross-JVM coherence, TTLs never invalidate post-commit stale entries on contact, and DB rollbacks never undo Redis `SET`s automatically. Enforce scoped observability, versions/generations, after-commit/outbox flows, canaries, fault-injection drills, and exact-scope cleanup runbooks to contain blast radii.

**An effective cache runbook never merely lists "commands to run"—it spells out "when never to run them," which invariants come first, how to dampen cascades safely, and what proof certifies full recovery.**
