# Fault Testing Network Partitions, Node Failovers, and Cache Loss

> **Chapter:** Testing  
> **Module:** DATA_CACHING

A Spring Boot system uses **Caffeine** locally on each JVM and **Redis** to share data across instances. During normal operation, 95% of read requests never query the database. When the network path to Redis becomes flaky, the application may need to choose between returning a still-valid L1 entry, loading from the authoritative source, or returning a controlled error. If the Redis primary fails and a replica gets promoted, some recently executed writes may not have been replicated yet. If the dataset is wiped, Redis can reconnect successfully while thousands of concurrent cache misses still overload the database.

Those three scenarios **cannot be validated by a test that only checks whether `GET` returns 200**. Faults must be injected deliberately at exact boundaries, observed before, during, and after failure, verified against data versions, and measured across origin load counts, queues, p95/p99 latency, retries, and recovery behavior. A test can pass availability checks while failing catastrophically on correctness — for instance, serving an outdated pre-update price after failover or letting a cached `ALLOW` permission linger past its revocation contract.

The lesson **"Fault Testing Network Partitions, Node Failovers, and Cache Loss"** belongs to the **Testing** chapter of the **DATA_CACHING** module. The module's objective is designing caches that lower latency and origin load while controlling **correctness, freshness, and capacity**; practicing cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, and integrating **Caffeine, Redis, and Spring Cache** alongside effectiveness measurement. In this lesson, the focus lies on **fault-injection testing workflows and evaluation criteria**, rather than mere Redis operational tips.

Configurations, figures, and snippets are technical examples. Exact API names depend on your versions of Spring Boot, Lettuce, Testcontainers, Toxiproxy, and Redis; always run integration suites against the topology and versions matching your deployment environment. Never delete keys, restart nodes, or partition networks on shared or production services for practice.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **network faults**, **Redis node/process failures**, **primary–replica failovers**, **partial key loss**, and **full logical cache loss**.
2. Define test oracles for each failure mode: **data/version accuracy, API errors, origin loads, recovery duration, latency, retries, and queue depth**.
3. Build a test harness comprising **at least two Spring Boot JVMs**, separate Caffeine L1 caches, Redis L2, and an isolated data source.
4. Inject faults: added latency, packet loss, connection resets, timeouts, one-way partitions, node stops/restarts, and failovers.
5. Design accurate tests for Redis Sentinel or Cluster without extrapolating Cluster behavior from a standalone Redis instance.
6. Verify safe fallbacks, retries, circuit breakers, bulkheads, and fresh reads after commits or primary changes.
7. Test cold-cache recovery, hot-key/unique-key stampedes, budgeted pre-warming, and TTL expiry waves.
8. Use concurrency barriers to trigger races between stale loaders, writes/invalidations, and failovers deterministically instead of relying on random `sleep` calls.
9. Produce fault matrices, timelines, metrics, SLO/RTO/RPO targets, and runbooks for CI and game-day drills.
10. Separate single-layer passes from end-to-end evidence of correctness, availability, and performance.

## 2. Reference architecture and fault boundaries

~~~mermaid
flowchart TB
    C[Clients / fault-injection harness] --> A[Spring Boot App A]
    C --> B[Spring Boot App B]
    A --> LA[(Caffeine L1 A)]
    B --> LB[(Caffeine L1 B)]
    A --> RP[Redis primary / topology]
    B --> RP
    RP --> RR[Redis replica or cluster peer]
    A --> DB[(Authoritative database)]
    B --> DB
    DB --> OB[(Transactional outbox)]
    OB --> EV[Durable invalidation consumers]
    EV -. invalidate .-> A
    EV -. invalidate .-> B
    EV -. invalidate .-> RP
~~~

This is a **logical reference model**, not a mandatory single topology. Under Redis Sentinel, Sentinel processes monitor and coordinate primary discovery and promotion, requiring clients configured for Sentinel discovery. Under Redis Cluster, keys shard across hash slots across multiple masters, with replicas and failovers operating per shard rather than one global primary.

### Boundaries to test explicitly

| Boundary | Simulated fault | What to observe |
| --- | --- | --- |
| Client ↔ App A | Timeouts, retries, client cancellation | Request deadlines, idempotency |
| App A ↔ Redis | Packet loss, resets, latency, partitions | Redis `GET`/`SET` errors, breaker state, fallback |
| App B ↔ Redis | Fault isolated to one instance | Does not break healthy sibling instances |
| Redis primary ↔ replica | Replication lag / disconnect | Missing acknowledged writes after promotion |
| Redis node/process | Stop/restart, crash | Reconnect, discovery, failover, data loss |
| App ↔ DB/source | Origin timeouts, lag, overload | Load shedding, `minVersion` enforcement |
| Event relay ↔ JVM | Lost/delayed invalidations | Stale L1 entries and reconciliation |
| Redis keyspace | Targeted key deletion, TTL expiry, logical cold | Origin storms, selective warm-up |

**A fault at the network layer differs from a cache miss:** Redis may still hold the key while App A cannot reach it. Never "fix" a network fault in a test by issuing `FLUSHALL`, as doing so introduces a second, unrelated failure mode.

## 3. Testing vocabulary: `HIT`, `MISS`, `ERROR`, `LOST`, and `STALE`

~~~text
HIT:
  Usable entry exists matching key, tenant, schema, sourceVersion,
  authorization, and freshness contract.

MISS:
  No usable entry present; cache service returns a valid miss.

CACHE_ERROR:
  Entry could not be verified due to timeout, network, serializer,
  authentication, or provider failure.

DATA_LOSS:
  Entry previously existed but is now absent within test scope.

STALE:
  Entry exists yet fails minVersion, hardDeadline, or current rules.
~~~

| Situation | Never assume | Valid branch |
| --- | --- | --- |
| Redis `GET` timeout | Key does not exist | Cache failure → bounded fallback or controlled error |
| Redis `GET` returns `nil` | Product does not exist | Cache miss → authoritative origin load |
| DB confirms not-found | Network failure | Business `ABSENT`/404 per policy |
| Caffeine L1 `HIT` v18 | v18 is guaranteed fresh | Check `minVersion` / authorization when required |
| Restored Redis holds v17 | Restored value is valid | Version / reconciliation gate |
| Redis primary changed | All keys were definitely lost | Verify replication and dataset per topology |

Some cache adapters intentionally treat cache `GET` failures as "cache bypass", yet tests and telemetry must still **classify those failures separately** and protect the origin budget — never map them to domain `ABSENT`.

## 4. Evaluation framework: correctness, availability, and resilience

| Goal | Test question | Example oracle |
| --- | --- | --- |
| Correctness | Does the response obey origin commit state? | Never return v18 when request demands `minVersion=19` |
| Isolation | Can any tenant/user see out-of-scope data? | Tenant B never hits tenant A's cached value |
| Freshness | How long is stale fallback permitted? | `hardDeadline`/epoch enforced per contract |
| Availability | When Redis is down, do requests fail fast or cascade-timeout? | Valid HTTP 200 or bounded 503 |
| Load protection | Does a miss storm overwhelm the DB? | Origin QPS <= recovery budget |
| Recovery | How soon does the system stabilize? | Within defined RTO SLO |
| Data durability | Does Redis loss/failover drop recent cache writes? | Measure dropped entries and evaluate RPO |
| Operational visibility | Are misses separated from errors? | Distinct metrics and timestamped timelines |

**Never write tests asserting HTTP status codes alone.** Fast HTTP 200 responses returning wrong-tenant data or breaching origin QPS limits fail the test. Conversely, a bounded 503 when current authorization cannot be verified may be completely correct behavior.

## 5. Testing levels: from unit tests to real fault injection

| Level | What it verifies | Limitations |
| --- | --- | --- |
| Unit | Fake cache errors, mocked loader timeouts, fallbacks, metrics | Does not prove real network or Redis driver behavior |
| Provider contract | Real Redis, serializers, TTLs, reconnects | No multi-node failover topology automatically |
| Spring integration | `CacheManager`, `CacheErrorHandler`, proxies, client configs | Single JVM cannot prove independent L1 caches |
| Multi-process | Two Spring Boot JVMs, shared Redis, test DB | Requires validating instance identities and wiring |
| Topology failover | Real Sentinel/Cluster with fault controls | Resource-heavy; demands isolated environments |
| Soak/chaos | Mixed traffic, fault windows, recovery budgets | Does not replace deterministic correctness tests |

Prioritize **minimal reproducible tests** for each failure path first. Only afterward run extended chaos tests with randomized network faults; chaos alone rarely pinpoints the exact race condition behind a subtle bug.

## 6. Defining preconditions and test ownership

A failover test is meaningful only when preconditions are explicit:

~~~text
App A and App B run as two separate processes/JVMs.
Caffeine L1 A and L1 B are warmed per an explicit fixture.
Redis topology is healthy with observed primary/replica state.
DB holds Product42 at sourceVersion=18.
Redis holds Product42 v18 under the current serializer version.
Outbox subscribers are actively subscribed and caught up.
Network faults and server processes belong solely to the test environment.
~~~

Give every run a `runId`, scoped cache namespace, seeded source fixtures, and deterministic cleanup. Never use real personal data. Never issue `FLUSHALL`, `SHUTDOWN`, network partitions, or node kills against shared Redis instances. If tests require destructive actions, spin up dedicated instances that can be destroyed safely.

### Measurement timestamps

Record at least:

- `faultInjectedAt`: exact time the harness confirmed the fault took effect.
- `firstClientErrorAt` and `lastClientErrorAt`, if errors occur.
- `newPrimaryObservedAt` for failover scenarios.
- `cacheClientRecoveredAt` when Redis operations succeed again.
- `sourceLoadBackToBudgetAt` and `apiP99StableAt`.

These timestamps distinguish **connection recovery time** from **performance recovery time while caches remain cold**.

## 7. RTO, RPO, and freshness are distinct quantities

**RTO (Recovery Time Objective)** targets how quickly service recovers under stated conditions. For cached endpoints, clarify whether it measures API error-rate/p99 returning to SLO or Redis client reconnection.

**RPO (Recovery Point Objective)** measures acceptable time-window data loss after failure. Because Redis serves as a cache, losing several minutes of cached writes may be acceptable when entries reload from origin; **that never implies losing minutes of committed transactions in the authoritative database is acceptable**.

**Freshness bound** caps the maximum staleness/version skew of returned results. A cache meeting its RTO can still violate business correctness by returning expired stale data.

~~~text
Example contract:
  Redis reconnection target: <= 30 s.
  API p99 recovery target: <= 5 min.
  Source load during recovery: <= 1,500 reads/s.
  For requests with minVersion=19: never return v18.
  For public eventual catalog: stale grace <= 60 s, if allowed.
~~~

These are **hypothetical specifications**, not universal SLAs. Tests must evaluate each target independently.

## 8. Timeout layers and request deadline budgets

An API endpoint with a 500 ms deadline must never spend 400 ms on Redis, 400 ms retrying Redis, and another 600 ms querying the origin. Enforce nested budgets inside an overall deadline:

~~~text
HTTP deadline: 500 ms
Redis first attempt: <= 30 ms
Redis retry: at most 1, only if budget remains
Source bulkhead wait: <= 20 ms
Source load: bounded by remaining deadline
Cache PUT: best-effort policy only when business permits
~~~

Verify:

1. **Total elapsed time** stays below an upper bound with reasonable CI tolerance (never assert microsecond equality on CI).
2. Retry attempts stay `<= budget`.
3. Origin permits and in-flight futures release cleanly upon timeout or cancellation.
4. Failed loaders never persist `ABSENT` or partial objects.
5. Requests completing past deadline never publish older snapshots over newer versions.

### Crucial hazard: client timeout can still mean server success

A client-side Redis `SET` or DB write timeout **does not prove the server dropped the command**. Retries must carry idempotency or version-safe fencing: a delayed `SET` retry can overwrite a newer revision committed in the meantime. Where correctness demands it, protect `PUT`/eviction with atomic version fences.

## 9. Test harness: minimum two JVMs and an isolated Redis setup

A single `@SpringBootTest` running 20 threads still shares **one** Caffeine heap. To test App A losing connectivity while App B stays healthy, or L1 A serving hits while L1 B starts cold, launch two independent processes:

~~~mermaid
flowchart TB
    H[Test harness] --> A[App A JVM]
    H --> B[App B JVM]
    A --> LA[(L1 A)]
    B --> LB[(L1 B)]
    A --> PA[Toxiproxy A]
    B --> PB[Toxiproxy B]
    PA --> R[(Redis test)]
    PB --> R
    A --> D[(Postgres test)]
    B --> D
    H -. toxic latency / reset / disable .-> PA
    H -. stop / restart on isolated host .-> R
~~~

In tests, Docker Compose or Testcontainers can run two Spring Boot app containers alongside isolated Redis and PostgreSQL containers. **Launching Redis and Postgres inside one `@SpringBootTest` does not create two app JVMs**; verifying A/B divergence requires launching two real application processes.

### Harness requirements

1. Distinct HTTP ports for App A/B with unique `instanceId` and `cacheInstanceId` values.
2. Shared authoritative origin and test Redis L2, paired with **separate L1 caches**.
3. Safe test-only hooks/endpoints to inspect counters, seed fixtures, stall loaders, and control faults.
4. Direct routing to A and B individually so no load balancer silently hides single-pod issues.
5. Real readiness checks confirming Redis topology health before fault injection (not merely TCP port 6379 open).
6. Mandatory `finally` cleanup and test timeouts so active proxies or network faults never leak into subsequent tests.

When production runs Redis Sentinel or Redis Cluster, supplement standalone Redis tests with **matching topology suites** verifying discovery, failovers, and hash-slot errors.

## 10. Using Toxiproxy for controlled connection fault injection

`Toxiproxy` is a network proxy capable of simulating latency, timeouts, bandwidth caps, packet slicing, and connection cuts within supported capabilities/versions. Paired with Testcontainers, it can degrade **App A → Redis** while keeping **App B → Redis** healthy.

Conceptual pseudocode:

~~~text
Start isolated Redis container and toxiproxy container.
Create TCP proxy redis-A: App A -> Redis.
Create separate TCP proxy redis-B: App B -> Redis.
Configure App A Redis client to use redis-A endpoint.
Configure App B Redis client to use redis-B endpoint.

Test:
  1. Warm K in Redis and L1 A/B according to fixture.
  2. Apply network toxic only to redis-A.
  3. Call A and B directly with separate HTTP clients.
  4. Observe Redis failures/fallback on A, healthy operations on B.
  5. Remove toxic in finally; await health/reconciliation.
~~~

This outlines the **harness protocol**, not copy-paste YAML. Exact toxic names, proxy APIs, mapped ports, and directional toggles depend on your Toxiproxy and Testcontainers versions. Whenever App A maintains persistent connection pools, ensure faults hit **the active pooled connections** and confirm injection via measured client errors or latency.

### Choosing toxics by failure mode

| Fault | Effects to observe | Notes |
| --- | --- | --- |
| Latency +100 ms | Redis p99 rises; request deadlines tested | Do not expect every query to add exactly 100 ms |
| Timeout/blackhole | Client waits until timeout fires | Stale pooled sockets may linger |
| Connection reset | Lettuce reconnects and handles pending ops | In-flight commands may have reached Redis |
| Intermittent drops | Retry amplification and breaker flapping | Use deterministic fault schedules/seeds |
| Bandwidth cap | Large payload serialization slows down | Do not misattribute slow transfers to DB latency |
| One-way partition | Server executes command, reply gets lost | Completion status is ambiguous |

**Apply toxics exclusively to test-owned connections.** Never alter host OS or shared cluster networking to force faults.

## 11. Fault timelines must prove the fault actually fired

Many tests claim to "cut off Redis" while reads still hit Caffeine L1, meaning **not a single Redis command ran** — the test passes without ever triggering the fault path.

Example timeline:

~~~text
T0: Redis healthy, key K exists in L2; App A L1 for K cleared.
T1: Inject network blackhole on A -> Redis.
T2: Confirm a probe GET through A's Redis client times out.
T3: Issue HTTP GET K to A.
T4: Record cache GET error, fallback source load/error,
    source permit count, p95/p99, and response version.
T5: Restore connection; confirm client reconnects.
T6: Repeat GET K and verify normal cache/source behavior.
~~~

Step T2 is critical: without proving a real Redis call failed, the test rests on an **assumption**. When intentionally testing L1 hits during a Redis outage, keep A's L1 warm while still firing a probe on another key to confirm the proxy truly fails Redis traffic.

### Do not equate fault start time with client error time

A toxic enabled at T1 may not surface errors until the first Redis call at T3. Likewise, restoring Redis at T5 may leave older requests still timing out in flight; measure recovery via **user-facing and origin metrics**, not merely the proxy toggle timestamp.

## 12. Test A — High Redis latency within a strict request deadline

~~~text
Given:
  Redis GET normally completes in a few milliseconds.
  App A L1 is empty for K; Redis L2 holds valid v18.
When:
  Inject 300ms Redis response latency for App A only.
  Send GET K with an overall 250ms request deadline.
Then:
  A finishes with a bounded result/error per policy.
  A does not wait Redis + source + retries beyond budget.
  B remains healthy and reads the same Redis value normally.
  No background retry publishes a stale value after deadline.
~~~

Check **actual elapsed time within CI tolerances** and attempt counts, rather than asserting exact microsecond durations. If policy permits stale L1 serving, populate L1 inside `hardDeadline`; once `hardDeadline` expires, L1 must never serve the entry just to boost availability.

### Soft vs hard TTL variant

Suppose L1 holds an entry whose soft TTL elapsed while `hardDeadline` remains valid. During slow Redis responses, the app may serve stale inside the **grace window** if contract allows. However, a request demanding `minVersion=19` must still reject cached version 18. Separate both tests so latency checks never conceal freshness bugs.

## 13. Test B — Complete Redis network cutoff while DB stays healthy

~~~text
Given:
  A's L1 cold; B's L1 warm with P18.
  Redis dataset remains intact, yet A cannot connect.
When:
  Disable A -> Redis proxy; keep B -> Redis healthy.
  Send GET K to A and B.
Then:
  A records CACHE_ERROR (never CACHE_MISS/ABSENT).
  A falls back to origin only if permits and deadline allow;
    otherwise returns bounded 503 (or specified API error).
  B returns valid L1 HIT honoring consistency rules.
  Total DB QPS stays within the cluster recovery budget.
~~~

Once the proxy recovers, do not assume Redis became empty — test for L2 `HIT`. **A network outage does not signal data loss.** If an app client automatically executes `FLUSHDB` upon reconnecting, fail the test even if subsequent `GET`s reload cleanly from the database.

## 14. Test C — Redis network failure combined with origin failure

A frequently masked defect:

~~~text
Redis GET -> timeout.
Repository load -> timeout.
Service catches both, returns Optional.empty().
Controller returns HTTP 404 and negative-caches ABSENT.
~~~

This commits **semantic data corruption**. Tests must assert:

1. Never return domain 404 due to infrastructure timeouts.
2. Never store fake negative-cache entries or empty fallbacks.
3. Requests fail closed (e.g., 503) or return a **contract-valid fallback** only.
4. After Redis and origin recover, subsequent reads load clean data.
5. Retries and circuit breakers prevent origin cascading storms.

Simultaneous cache and DB outages must reduce availability gracefully rather than **fabricating successes** or falsely declaring records absent.

## 15. Test D — Redis `SET` timeout does not prove the write failed

~~~mermaid
sequenceDiagram
    participant A as App A
    participant P as Network proxy
    participant R as Redis
    A->>P: SET K P18 EX 300
    P->>R: Forward command
    R-->>P: OK
    P--xA: Drop response
    Note over A: Client sees timeout, server may hold P18
    A->>R: Retry / conditional publication?
~~~

The oracle must separate **server execution** from **client observation**. For best-effort caches, returning the loaded origin result is fine as long as the app never assumes "Redis certainly lacks this key". If retrying, prevent late `P18` writes from overwriting a newer committed `P19`.

### Test pattern

- Drop replies via a proxy hook *after* the server executes the command, rather than severing the socket pre-send.
- Query Redis via an unfaulted control client to verify actual persisted key state.
- Concurrently commit `P19` and confirm delayed `P18` retries never regress `P19`.
- Run multiple iterations testing idempotent, version-safe `PUT` fencing.

Simulating `RedisConnectionException` in a pre-send mock **completely misses ambiguous-success outcomes**.

## 16. Test E — Client reconnection after Redis process restart

Process restarts behave differently from network partitions: the server terminates all sockets, respawns, and either reloads from persistence or comes up empty depending on configuration.

~~~text
Given:
  Test-owned Redis with known persistence policy.
  App A/B connection pools warm and cache K populated.
When:
  Stop Redis process/container; observe client errors.
  Restart the same test Redis service.
Then:
  Client reconnects within bounded window.
  In-flight commands settle cleanly without hanging.
  App never assumes reconnect means every key survived.
  Missing keys drive bounded origin loads without a storm.
  Remaining valid L1 entries still obey freshness and minVersion.
~~~

Account explicitly for **persistence settings**: disabled persistence yields an empty keyspace, while RDB/AOF retention depends on snapshot/fsync settings. Never assume all keys always vanish or always persist.

### Resource release verification

Post-restart, monitor open sockets, pending commands, executor pools, heap, request queues, and timeout counters. Drivers that reconnect cleanly while **leaking thousands of stalled pending futures** still degrade API availability. Loop stop/restart cycles repeatedly to expose resource leaks rather than stopping after one pass.

## 17. Redis Sentinel: failover testing requires real Sentinels

Redis Sentinel monitors primary/replica health and orchestrates failover once topology, quorum, and configuration conditions hold. Clients rely on **master service names** and Sentinel endpoints; killing standalone Redis **proves nothing about Sentinel rediscovery**.

A proper Sentinel test spins up a primary, replica, and enough Sentinels to form quorum. Though smaller than production, the topology must execute real Sentinel elections; follow up with near-production rehearsals whenever production topology scales larger.

~~~mermaid
sequenceDiagram
    participant H as Harness
    participant A as Spring Boot App
    participant S as Sentinels
    participant P as Old primary
    participant R as Replica
    H->>A: GET K, healthy
    H--xP: Stop primary process
    S->>S: Detect failure and elect leader
    S->>R: Promote replica
    A->>S: Rediscover current primary
    A->>R: Retry permitted commands
    R-->>A: Value or MISS
    H->>A: Verify correctness and recovery
~~~

Due to async replication lag, the newly promoted node may lack **some writes already acknowledged by the old primary**. That represents cache data loss under this topology, **never database transaction loss**. Applications must reload safely from origin and never violate `minVersion` contracts.

## 18. Test F — Sentinel failover mid-`GET`

~~~text
Given:
  DB source holds Product42 v18.
  Redis primary/replica healthy; K available.
  App A L1 cold for K.
When:
  Harness stops primary while A executes GET K.
  Sentinels promote replica; client discovers new primary.
Then:
  Request returns bounded error or valid result.
  Zero infinite hangs, retry storms, or false 404s.
  Subsequent requests route cleanly to the new primary.
  Version, tenant, and hardDeadline invariants hold.
  Recovery time measured from user perspective.
~~~

Exercise timing variants:

- Fault before Redis `GET`.
- Fault after sending command but before reply returns.
- Fault after Redis `HIT` but prior to L1 promotion.
- Fault while origin fallback runs.
- HTTP caller hits deadline while background loading remains active.

Do not force every mid-failover `GET` to return HTTP 200; bounded 503s may conform to availability SLAs. Prioritize **bounded behavior and correctness**.

## 19. Test G — Redis `SET` acknowledged yet absent on promoted replica

Key RPO test case:

~~~text
T1 DB source commits Product42 v19.
T2 App A SET K=P19 on old Redis primary.
T3 Old primary replies OK.
T4 Fault induces replica replication lag or partition.
T5 Old primary fails; lagging replica without P19 gets promoted.
T6 New primary shows K missing or stale P18.
~~~

Verify:

1. Real replication lag verified before failover — **do not merely guess lag occurred**.
2. Post-promotion, allow either `MISS` or stale `P18` (do not fail the test if replication caught up before cutoff unless deterministic lag was verified).
3. Application refuses to return `P18` for `minVersion=19` using version/source gates.
4. On `MISS`, bounded origin reload recovers `P19`.
5. Reports clearly separate **Redis cache data loss** from **database commit durability**.

To keep this deterministic, **block replication via test control checks, verify offset lag explicitly**, and then terminate the old primary. Without verifying offset lag, the test becomes random chaos rather than a deterministic RPO check.

## 20. `WAIT`, replication ACKs, and durability expectations

Redis supports `WAIT numreplicas timeout` to wait on connection writes until the requested replicas acknowledge replication offsets:

~~~redis
SET cache:product:42:v19 "encoded-result" EX 300
WAIT 1 100
~~~

Always inspect the **acknowledged replica count** returned by `WAIT` against expectations. Timeouts do not mean zero replicas replicated. Crucially:

- `WAIT` **does not turn Redis into a strongly consistent store and cannot guarantee zero data loss** across all failovers.
- Replication ACKs differ from durable disk persistence (`fsync`).
- Verify driver support across your exact connection mode/topology.
- Because Redis remains a cache, retain origin version guards and authoritative DB checks.

Compare runs without `WAIT`, runs where `WAIT` meets replica targets, and runs where `WAIT` times out — never claiming "`WAIT` guarantees survival across every promotion".

## 21. Redis Cluster: slot-aware failover testing

Redis Cluster distributes keys across **hash slots**. Losing one master impacts its assigned slots while sibling masters may keep serving depending on cluster config/health settings:

~~~mermaid
flowchart TB
    A[Apps with cluster-aware client] --> M1[Master 1 slots X]
    A --> M2[Master 2 slots Y]
    A --> M3[Master 3 slots Z]
    M1 --> R1[Replica 1]
    M2 --> R2[Replica 2]
    M3 --> R3[Replica 3]
~~~

### Pin keys to target slots

1. Choose `K1` hashing to a slot owned by Master 1.
2. Choose `K2`/`K3` hashing to healthy sibling masters.
3. Warm entries and log slot assignments alongside source versions.
4. Fail Master 1 inside the test cluster.
5. Track **affected slots** independently from **unaffected slots**.
6. Verify client topology refresh, `MOVED`/`ASK` redirect handling, and bounded retries.

Do not pretend three independent standalone Redis processes test Redis Cluster. Real cluster failovers require configured masters, replicas, and quorum; standalone processes miss slot routing completely.

### When failover cannot complete

Missing replicas, broken quorum, multi-master outages, or split partitions can leave a Cluster **partially or fully unavailable** depending on cluster settings. Tests must permit bounded fail-closed errors rather than forcing impossible failovers to look green.

## 22. Test H — Single hot key vanishes from Redis

A hot key serving 40% of reads gets deleted via Redis `DEL`, while Caffeine L1 still caches it on some JVMs:

~~~text
Given:
  K_HOT in Redis and L1 A, absent from L1 B.
  Product sourceVersion=18.
When:
  DEL only K_HOT in test Redis namespace.
  Fire 100 concurrent GET K_HOT requests across A and B.
Then:
  A may return valid L1 HIT within contract.
  B hits L2 MISS and reloads within origin concurrency budget.
  All responses preserve exact sourceVersion and tenant.
  Origin load count matches declared coalescing semantics.
~~~

Never assert strictly **one** DB load cluster-wide if the architecture only uses per-JVM Caffeine single-flight. If distributed locks/coalescing exist, test lock ownership/leases, bounded wait times, and cleanup on failure.

### Key loss can also result from valid eviction

Both Redis `maxmemory` policies and Caffeine size bounds evict keys prior to TTL expiration. Never flag "missing before TTL" automatically as a bug; verify **proper `MISS` handling, protected origin load, and accurate reloaded versions**.

## 23. Test I — Loss of a key group or single shard

In Redis Cluster, place test keys across both an impacted master's slots and control masters:

~~~text
AFFECTED = {K1, K2, K3...} on affected slots.
CONTROL  = {J1, J2, J3...} on healthy slots.

When affected node/shard becomes unavailable:
  affected operations may error/fail over/miss;
  control operations are observed separately;
  fallback source load is bounded by cluster budget.
~~~

Deleting 100 random keys in standalone Redis only tests **partial key loss**, never Cluster slot ownership or routing. Label tests accurately according to topology fidelity.

### Logical loss from namespace version bumps

A deployment swaps key prefix `products:v2:` to `products:v3:`. Redis retains `v2` bytes while every `v3` lookup initially misses — a **logical cold cache**, not physical data loss. During rolling deploys, test that:

- `v3` never parses `v2` values, schemas, or policies accidentally.
- `v3` enforces cold-start origin admission budgets.
- Redis holds enough RAM headroom while `v2` and `v3` coexist.
- Cleaning up legacy keys preserves safe deployment rollback contracts.

## 24. Test J — Total logical Redis cache loss

~~~text
Given:
  12 independent App instances with some valid L1 entries.
  Redis L2 holds 50,000 synthetic keys.
  DB safe recovery budget = 1,500 loads/s.
When:
  Clear only the test-owned cache namespace/dataset.
  Drive realistic hot/cold traffic mix against apps.
Then:
  Redis L2 misses rise; valid L1 hits continue serving.
  Aggregate origin loads and concurrency stay within budget.
  Responses preserve tenant, version, and freshness contracts.
  Live requests take priority over background warming.
  Redis evictions, DB p99, and API error rates stabilize.
~~~

**Never execute `FLUSHALL` on shared Redis instances.** Only wipe exclusively owned test containers, or clear scoped namespaces via bounded manifests rather than blocking wildcards.

### Reconnect is not the same as warmed

After restart or failover, `PING` → `PONG` only confirms socket connectivity, never dataset residency. Record **both milestones**: client reconnection time and the time when origin QPS and API p99 settle back inside budgets.

## 25. Estimating post-loss origin load

Let \(Q\) be request rate, \(h_1\) the L1 hit probability, \(h_2\) the L2 hit probability **conditioned on an L1 miss**, and \(m\) the average uncoalesced origin loads per miss:

\[
Q_{\mathrm{source}}\approx Q(1-h_1)(1-h_2)m
\]

For example, with \(Q=20{,}000\) requests/s, \(h_1=0.70\), \(h_2=0.85\), and \(m=1\):

\[
Q_{\mathrm{source,normal}}
=20{,}000\times0.30\times0.15=900\ \mathrm{loads/s}
\]

If Redis L2 goes cold (\(h_2\to0\)) while L1 stays warm:

\[
Q_{\mathrm{source,cold\ L2}}
\approx20{,}000\times0.30=6{,}000
\]

If L1 also starts cold due to pod restarts, unthrottled demand approaches **20,000 source loads/s** before coalescing and admission control. This remains an approximation: retries, query fan-out, cache errors, and duplicate work shift real load.

### Measure what actually hits the origin

Count **actual loader invocations and DB queries** across every JVM rather than inferring from HTTP counts. Single-flight coalescing 20 callers into 1 fetch makes HTTP misses diverge from DB calls; multi-query loaders flip the ratio the other way.

## 26. Global origin budgets: per-key single-flight is not enough

Coalescing collapses concurrent misses on one hot key, whereas losing 10,000 distinct keys simultaneously still spawns **10,000 distinct loads**.

~~~text
DB recovery safe load = 1,500 loads/s.
20 pods each configured local limiter = 1,000 loads/s.
Potential aggregate = 20,000 loads/s.
~~~

Per-pod local limiters are not global limiters. Divide conservatively (\(1500/20 = 75\) loads/s/pod at peak replica count) or pair a global coordinator/token budget with safe local fallback caps during coordination outages.

### Budget assertions required

1. **Rate budget:** origin load starts per unit time.
2. **Concurrency budget:** simultaneous in-flight origin calls.
3. **Queue budget:** waiting callers and bounded wait duration.
4. **Overall deadline:** errors and fallbacks settle within API limits.
5. **Priority:** live user traffic preempts background pre-warming.
6. **Backpressure:** overload emits clean bounded `503`s instead of exhausting heaps or threads.

Aggregate counts across every running JVM instance, not App A alone.

## 27. Test K — Caffeine L1 lost on JVM restart

~~~text
T0: A/B hold local L1 entries; Redis L2 warm.
T1: Restart App A only.
T2: App A L1 is cold; App B L1 remains warm.
T3: GET K through A -> L2 HIT, zero origin loads.
T4: GET K through B -> L1 HIT, zero Redis GETs if local-first.
~~~

If Redis is also cold, T3 triggers an origin fetch. Test the full matrix:

| Caffeine | Redis L2 | Expected path |
| --- | --- | --- |
| App A restarts | Warm | A L1 MISS → Redis L2 HIT |
| App B stays up | Warm | B L1 HIT respecting TTL/version |
| App A restarts | Cold | A L1/L2 MISS → bounded origin load |
| Rolling restart of all apps | Cold | Stagger startup and throttle total origin QPS |

Remember `CompositeCacheManager` does not create an L1→L2 cascade by itself; test your **actual dual-tier read-through adapter**.

## 28. Test L — Negative cache lost under high invalid-ID load

Clients frequently query nonexistent IDs. Normally Redis stores short-TTL `ABSENT` markers; losing Redis pushes those lookups back to PostgreSQL.

~~~text
Given:
  10,000 repeated lookups for nonexistent IDs.
  Origin confirms ABSENT for those keys.
When:
  Delete only the negative-cache namespace in test Redis.
Then:
  Initial misses query origin within concurrency/QPS budgets.
  Follow-up reads hit tagged ABSENT entries where policy permits.
  Neither Redis timeouts nor DB timeouts store fake ABSENT markers.
  INSERT of a previously absent ID invalidates its negative entry.
~~~

Never treat `Redis GET returned nil` as domain `ABSENT`. Version negative markers or invalidate them on `INSERT`. Also test **random nonexistent IDs** to verify admission filters and rate limits resist keyspace pollution.

## 29. Test M — Post-warmup TTL expiry wave

Suppose a recovery job pre-warms 30,000 keys over a tight window with an identical 10-minute TTL. Ten minutes later, they expire in sync, causing a **second-wave origin stampede**.

### Two-phase test

~~~text
Phase 1:
  Redis cold; warm hot keys within origin budget.
  Record recovered hit rate and origin QPS.

Phase 2:
  Advance test time or observe across TTL boundary.
  Continue traffic as pre-warmed keys expire.
  Measure whether origin QPS spikes a second time.
~~~

Mitigate via staggered warming, bounded TTL jitter **inside hard freshness deadlines**, rate-limited background refreshes, admission control, and shared origin budgets. Caffeine allows injecting a custom `Ticker` for deterministic testing; Redis server-side TTL requires real server elapsed time in controlled test environments — never assume a Java fake clock shifts Redis server clocks.

## 30. Spring Boot: test `CacheManager` and network faults through real proxies

Spring Cache processes `@Cacheable` via AOP proxies only on **calls across Spring-managed bean boundaries**. Unit tests calling `new ProductService()` bypass Redis, serializers, and error handlers completely.

~~~java
@Service
class CachedCatalogReader {
    private final ProductRepository source;

    CachedCatalogReader(ProductRepository source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "catalogById", key = "#p0")
    public VersionedProduct find(ProductKey key) {
        return source.findRequired(key);
    }
}
~~~

Supply matching imports and DTO/repository types. Test:

~~~text
Given @EnableCaching active, correct CacheManager wired.
Given App A cache empty, DB fixture Product P18.
When invoke Spring-managed cachedReader.find(K) twice.
Then first MISS/loader, second HIT.
Then loader invoked once in sequential test.
Then tenant/sourceVersion correct.
~~~

Next, fault the **exact Redis connection in use** and query a key absent from L1. Without verifying proxy wiring and the active `CacheManager`, tests can pass off a mocked repository while never calling Redis.

### Two independent managers do not form L1 + L2 automatically

`CompositeCacheManager` simply walks managers sequentially — it does not cascade `Caffeine MISS → Redis HIT → Caffeine populate`. Test the real dual-tier adapter if production uses one; if production uses plain `RedisCacheManager`, do not assert nonexistent L1 behavior.

## 31. `CacheErrorHandler` separates `GET`, `PUT`, and `EVICT`

Example configuration:

~~~java
@Configuration
@EnableCaching
class CacheFailureConfig implements CachingConfigurer {
    private final CacheMetrics metrics;

    CacheFailureConfig(CacheMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException e, Cache c, Object key) {
                metrics.getError(c.getName());
                // Origin fallback still requires a bounded budget.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException e, Cache c,
                    Object key, Object value) {
                metrics.putError(c.getName());
                // Origin result remains valid even if Redis SET fails.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException e, Cache c, Object key) {
                metrics.evictError(c.getName());
                throw e;
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException e, Cache c) {
                metrics.clearError(c.getName());
                throw e;
            }
        };
    }
}
~~~

Add required imports, your `CacheMetrics` type, and verify `CachingConfigurer` signatures for your Spring version. **Swallowing `GET` errors is not automatically safe**: during a Redis outage, every pod hitting the DB simultaneously can melt it down.

| Operation | Fault | Oracle |
| --- | --- | --- |
| `GET` | Redis timeout | Error metric recorded; bounded origin fallback or 503 |
| `PUT` | Redis `SET` timeout | Accurate origin result returned; no false 404 |
| `EVICT` | Redis `DEL` timeout post-DB commit | Alert / retry / version fence; never silently serve stale |
| `CLEAR` | Partial failure | Never claim full clear succeeded if entries remain |
| Source loader | DB timeout | Never store fake `ABSENT` or empty value |

When a DB commits `v19` yet Redis `DEL` fails, `P18` can linger in Redis; **an eviction exception will not roll back an already-committed DB transaction**. Where strict consistency is required, use transactional outbox, reconciliation, or version fences.

## 32. Lettuce and retries: measure attempts instead of guessing

Spring Data Redis typically uses Lettuce, where reconnects, command timeouts, auto-retries, and disconnected queues depend heavily on client version and options. Measure the **exact configured runtime behavior**:

~~~text
Inject latency or connection resets.
Classify connection errors by category.
Count command attempts and retries per operation.
Monitor active sockets and pending futures.
Verify new primary discovery updates actual destination endpoints.
Measure end-to-end HTTP duration and failure categories.
~~~

### Never assume every command is idempotent

- `GET` can retry within remaining deadline, though prolonged faults raise p99.
- Repeating `SET K V` with identical values/versions can be harmless in simple flows, yet an old `SET` retry **becomes unsafe** if it overwrites newer state.
- `INCR`, `LPUSH`, and mutating Lua scripts carry side effects and cannot be retried blindly without duplicating work.
- `DEL` retries on the same key still require version gates to block out-of-order stale repopulation.
- Distributed leases demand owner/fencing tokens rather than blind `SET NX` retries.

Response-drop tests must verify ambiguous cases where **the client does not know whether Redis applied the mutation**, testing idempotency and version-fenced publication rather than just counting caught exceptions.

## 33. Serialization errors after failovers or rolling deploys

Redis may retain payloads written under legacy DTO schemas:

~~~text
App v1 writes product cache schema v1.
App v2 reads the same key under incompatible schema v2.
Redis GET returns bytes; decoder throws or misparses fields.
~~~

Treat this as an error rather than a clean `MISS` unless your adapter explicitly implements **reject old schema → invalidate and bounded reload**. Test:

1. Seed legacy-format bytes under the relevant namespace/key.
2. Call the real Spring-managed bean/adapter.
3. Verify zero cross-tenant or corrupted returns.
4. Check exception classification and fallback/error handling.
5. Verify no infinite retry loop decoding a poison entry.
6. Ensure one incompatible entry never wipes the entire Redis instance.

Never turn a deserialization error into `Optional.empty()` and HTTP 404. Separate cache decode errors from confirmed origin `ABSENT`.

## 34. Redis `GET` error while L1 holds stale data

~~~text
Given L1 A holds P18: softTTL expired, yet hardDeadline still valid.
Given Redis L2 holds P19 or is unreachable.
When request asks minVersion=18 and stale grace is explicitly enabled:
  May serve P18 per contract.
When request asks minVersion=19:
  Must NOT serve P18, even during a Redis outage.
~~~

Notice that if Caffeine's `expireAfterWrite` physically evicted `P18` at soft TTL, **no stale value remains to serve**. Dual soft/hard expiry requires storing an envelope up to `hardDeadline` and evaluating soft metadata in application logic. Inject a deterministic `Clock`/`Ticker` when unit-testing L1 freshness — bearing in mind Java clocks do not advance Redis server TTLs.

### Authorization must never be inferred from stale cache hits

If L1 holds a stale `ALLOW` while the authorization origin is down, security policy often mandates failing closed. Never apply public-catalog stale grace rules to private access control or transactional commits.

## 35. Multi-instance invalidation when one JVM loses connectivity

~~~text
T1 App A/B L1 both hold Product42 P18.
T2 Cut invalidation subscriber connection on App B only.
T3 Writer commits Product42 P19.
T4 Event reaches App A, dropped before reaching App B.
T5 App B reconnects; L1 B may still hold stale P18.
~~~

Tests must confirm:

- Requests specifying `minVersion=19` never receive `P18` from B even before reconnection.
- Under eventual consistency, B never exceeds `hardDeadline`.
- Upon reconnect, B reconciles via durable event streams, version-epoch checks, or bounded cache clears.
- Delayed `v19` events arriving after `v20` never lower the floor watermark.
- Plain Redis Pub/Sub does not replay events missed while disconnected.

**Delivery to App A never proves App B received the event.** Capture metrics and traces carrying instance IDs, epochs, and consumer offsets.

## 36. Deterministic barrier race tests: `v18` loader finishing after `v19` commit

A classic race condition:

~~~mermaid
sequenceDiagram
    participant H as Test harness
    participant A as App A loader
    participant DB as Authoritative DB
    participant B as Writer App B
    participant R as Redis
    H->>A: GET K, arm pre-publish barrier
    A->>DB: Read snapshot P18
    DB-->>A: P18
    A-->>H: Captured P18; paused
    H->>B: Commit P19
    B->>DB: UPDATE + COMMIT v19
    B->>R: Invalidate / bump generation v19
    B-->>H: Committed v19
    H->>A: Release loader barrier
    A->>R: Attempt to publish P18
    R-->>A: Reject/keep under old generation
    H->>B: GET K minVersion=19
    B-->>H: P19 or bounded error, never P18
~~~

**Place the barrier after the DB read:** pausing before `SELECT` simply lets loader A read `P19` after commit, completely missing the stale-repopulation window.

### Pass criteria

1. App A read `P18` before App B committed.
2. App B committed `P19` cleanly with origin watermark `= 19`.
3. Delayed loader A never overwrites the live `P19` cache entry.
4. `minVersion=19` reads never receive `P18`, even when App A or Redis holds `P18`.
5. Under immutable versioned keys (`product:42:v18`), `P18` may remain in its historical key while never being selected for current `v19`.
6. Barriers enforce timeouts and `finally` cleanup so failing CI tests never deadlock.

### Redis CAS operations must be truly atomic

A client executing `GET currentVersion` followed by a separate `SET oldResult` **is not atomic** against concurrent writers. Enforce atomicity via Redis Lua scripts, conditional generation fences, or versioned keys suited to your topology — explicitly validating multi-key Lua slot rules in Redis Cluster tests.

## 37. Testing simultaneous origin degradation and cache failover

Cache failover can coincide with database read-replica lag or outage:

~~~text
T1 Redis primary fails; L1 entry for K expires.
T2 Client connects to new Redis primary; GET returns MISS.
T3 DB read replica returns stale P18.
T4 Request demands minVersion=19 after a committed update.
~~~

Recovery is incomplete merely because "Redis is healthy again". Verify:

- Loaders inspect `sourceVersion` and refuse to cache `P18` as current state.
- Routing falls back to the authoritative primary, waits briefly on replica watermark, or fails cleanly.
- Origin fallbacks obey bulkheads and deadlines with zero infinite retries.
- Non-RYW requests still respect eventual freshness limits.
- Neither timeouts nor replica lag produce fake `ABSENT` negative cache entries.

A run that **passes correctness while bursting past origin QPS limits** fails resilience. Equally, holding steady DB QPS while serving `P18` to a `minVersion=19` caller fails correctness.

## 38. State-machine model for recovery testing

Look beyond waiting for `PING`:

~~~mermaid
stateDiagram-v2
    [*] --> BASELINE
    BASELINE --> FAULTED: verified injection
    FAULTED --> DEGRADED: cache errors or misses
    DEGRADED --> RECONNECTING: topology/network recovers
    RECONNECTING --> REWARMING: Redis ops healthy yet cache cold
    REWARMING --> STABLE: SLO, versions, source budget healthy
    STABLE --> [*]
    RECONNECTING --> DEGRADED: retry/rediscovery fails
    REWARMING --> DEGRADED: DB overload or stale data
~~~

### Phase exit criteria

| Phase | Test oracle |
| --- | --- |
| `BASELINE` | Steady L1/L2 hits, DB QPS inside budget, valid seed versions |
| `FAULTED` | Proxy/node fault **verified** active within exact target scope |
| `DEGRADED` | Bounded 503/fallback; zero false 404s or `minVersion` violations |
| `RECONNECTING` | Client bound to right primary/topology with zero leaked/hung ops |
| `REWARMING` | Origin load capped; prioritized hot keys warmed selectively |
| `STABLE` | API p99/errors, origin QPS, hit/eviction rates, and versions hold steady over observation window |

Enforce a sustained **hysteresis/observation window** so tests do not declare victory during a momentary traffic lull. If warm-up only restored 70% of coverage against a 90% requirement, Redis `PONG` does not mean recovery finished.

## 39. Budgeted warm-up that avoids triggering a secondary outage

A recovery warm-up job after total Redis loss prioritizes hot keys under strict budgets:

~~~yaml
recoveryRun: test-redis-cold-001
sourceGeneration: catalog-241
keySchema: product-v3
budget:
  maxSourceLoadsPerSecond: 300
  maxSourceConcurrent: 20
  maxRedisWritesPerSecond: 500
  maxBytesToWarm: 104857600
  deadlineSeconds: 600
priority:
  - hot-product-details
  - category-first-pages
  - long-tail-lazy-only
stopWhen:
  dbP99MillisAbove: 250
  sourcePoolPendingAbove: 20
~~~

This is an **illustrative application-level manifest**, not a built-in Redis or Spring YAML format. It relies on reliable source generations and worker partitioning so pods do not duplicate identical warm batches.

### What to measure

- Combined origin load from warm-up + live misses + retries stays below cluster limits.
- Workers throttle or pause automatically when DB p99 or pending pool wait crosses thresholds.
- Old schemas or source generations never pollute current namespaces.
- Redis OOM or rejected writes never induce `PUT` retry storms.
- Restarting warm workers keeps execution idempotent without multiplying origin traffic.
- Hot-traffic hit coverage climbs rapidly without forcing long-tail keys into RAM.

Warming 10,000 cold keys can perform worse than warming 500 genuinely hot keys driving most of the traffic.

## 40. Security invariants during failovers and cache loss

Fault stress can tempt teams into relaxing auth caches or dropping tenant scopes to save availability:

~~~text
User A held cached permission ALLOW v41.
Admin commits revoke v42.
Redis authorization cache fails over to a replica holding v41.
App B also holds local stale ALLOW v41.
Post-revocation request hits App B.
~~~

If policy mandates immediate revocation enforcement, App B **must never grant protected resources** due to a lagging Redis replica. Pair cache hits with trusted auth epochs or fail-closed gates, and explicitly verify those guards still run on Spring Cache `HIT`s.

### Unacceptable security bugs

- Mapping Redis misses or timeouts to a permissive `ALLOW` default.
- Treating stale L1 permissions as fresh upon reconnection.
- Omitting tenant keys so App B returns tenant A's objects.
- Restoring an old Redis backup that silently re-grants revoked access.
- Returning `HTTP 304 Not Modified` to reuse client/proxy bodies while skipping fresh authorization checks.

Never share stale-grace policies between public catalogs and authorization or transactional pricing.

## 41. Java examples: Redis Testcontainer and fault harness snippets

Here is a **standalone Redis test skeleton** for verifying serializers, TTLs, and reconnects before moving to Sentinel/Cluster topologies:

~~~java
@Testcontainers
@SpringBootTest
class RedisProviderContractTest {
    @Container
    static GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7-alpine"))
        .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry props) {
        props.add("spring.data.redis.host", redis::getHost);
        props.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    // Autowire Spring-managed reader/RedisTemplate/CacheManager.
    // Assert first MISS -> source load -> second HIT.
    // Inspect PTTL and serializer, then inject provider failures.
}
~~~

Include matching JUnit 5, Testcontainers, Spring Boot dependencies, and imports. `spring.data.redis.*` properties target Spring Boot 3.x conventions. Pin Redis images and production serializers so results remain faithful.

### Limitations

One standalone Redis container **proves neither** Sentinel election, Cluster hash-slot failovers, nor two-JVM behavior. To test those:

1. Run multi-node Redis setups inside a Docker Compose or Testcontainers network matching production topology.
2. Launch **two separate Spring Boot JVM processes** with direct per-instance HTTP routing.
3. Inject per-instance network faults using Toxiproxy or equivalent network harnesses.
4. Expose test-only probes for data revisions, Redis client state, and origin counters.
5. Verify Sentinel primaries and Cluster slot maps independently using an unfaulted control client.

### Java concurrency barrier for in-flight loaders

~~~java
CountDownLatch snapshotRead = new CountDownLatch(1);
CountDownLatch releasePublish = new CountDownLatch(1);

CompletableFuture<VersionedProduct> oldLoad =
    CompletableFuture.supplyAsync(() -> {
        VersionedProduct old = source.readSnapshot("K"); // P18
        snapshotRead.countDown();
        awaitWithTimeout(releasePublish); // Test helper.
        return publishWithVersionFence("K", old);
    }, testExecutor);

assertTrue(snapshotRead.await(5, TimeUnit.SECONDS));
commitProductVersion19ViaOtherApp();
releasePublish.countDown();
assertNoStaleCurrentResult(oldLoad);
~~~

These helper methods represent test abstractions mapped to your app/test interfaces; `awaitWithTimeout` must handle `InterruptedException` and enforce bounded timeouts. Always wrap latch releases and `ExecutorService.shutdownNow` in `finally` blocks so failed assertions never stall CI runners.

## 42. Observability and reporting fault-injection results

| Metric / signal | Source | Meaning under fault tests |
| --- | --- | --- |
| `cache_l1_hit/miss` | Caffeine per JVM | Which instance sits hot vs cold |
| `cache_l2_hit/miss/error` | Redis adapter | Separates L2 `MISS` from `GET` errors |
| `redis_command_latency` | Client / Redis exporter | Latency, timeouts, tail spikes |
| `redis_reconnections` | Lettuce / client | Reconnect churn or loops |
| `redis_primary_identity` | Sentinel/Cluster control client | Confirms actual primary switch occurred |
| `redis_role/replica_offset` | Per-node Redis | Measures replication lag / data-loss window |
| `redis_cluster_slot_errors` | Cluster-aware client | Affected slots and redirect activity |
| `redis_evicted_keys/expired_keys` | Per-node Redis | Partial key loss from memory/TTL |
| `redis_used_memory/maxmemory` | Redis | Memory saturation pressure |
| `source_loader_invocations` | Repository adapter | True coalesced loader count |
| `source_db_queries` | DB / driver | Captures multi-SQL fan-out per loader |
| `source_inflight/queue_wait` | Bulkhead / pool | Proximity to origin limits |
| `source_rejected_total` | Load shedding | Requests shed to protect origin |
| `retry_attempts_total` | Client / origin adapters | Reveals retry amplification |
| `cache_put/evict_failures` | Adapter / `CacheErrorHandler` | Write or invalidation breakdowns |
| `cache_version_rejects` | Read gate | Confirms stale entries blocked cleanly |
| `invalidation_consumer_lag` | Event pipeline | Pub/Sub or consumer replay lag |
| `warm_success/bytes/coverage` | Warm controller | Recovery warm-up progress |
| `http_5xx/p95/p99` | API / Gateway | Real caller experience |
| `jvm_cpu/gc/heap` | App A/B | Retry and serialization CPU/memory overhead |

Metric names are illustrative; never assume Spring, Micrometer, or Redis exporters provide them all automatically. Avoid **high-cardinality labels** like raw keys, user IDs, emails, or request IDs on counters; use secured, bounded-retention logs or traces for deep debugging.

### Hit-rate formulas with matching denominators

\[
h_1 = \frac{L1Hits}{L1Lookups}
\qquad
h_2 = \frac{L2Hits}{L2Lookups}
\]

In an L1 → L2 pipeline, \(L2Lookups\) counts only requests that missed L1 (and bypassed neither tier), making \(h_2\) a **conditional hit rate**. Never add both percentages directly as overall hit rate; likewise remember Redis `keyspace_misses` ignores L1 hits completely.

### Timestamps and clock skew

When correlating fault events and failovers across containers, account for clock skew and Prometheus scrape intervals. Prefer monotonic elapsed clocks within a single process, and apply clear alignment tolerances across processes — a metric arriving one scrape interval later does not mean the fault acted late.

## 43. Fault-tolerance test matrix for your test plan

| Case | Injected fault | Invariant to preserve | Key measurements |
| --- | --- | --- | --- |
| A | Redis `GET` latency on App A only | App B unaffected; deadlines bounded | Redis p99, HTTP p99 |
| B | App A Redis connection reset | `CACHE_ERROR`; bounded origin fallback | Error classes, origin QPS |
| C | Redis + origin timeouts together | Never fake 404/`ABSENT` | Error status, negative writes |
| D | Redis `SET` response drop | Retries never overwrite newer versions | Persisted Redis value/version |
| E | Redis process restart | Client reconnects cleanly; zero hung futures | Recovery time, pending ops |
| F | Sentinel primary stopped mid-`GET` | Valid result or bounded error | New primary ID, p99 |
| G | Sentinel replica lag before promotion | `minVersion` gate triggers clean reload | Replica offset, `sourceVersion` |
| H | Redis Cluster single master fails | Track affected vs unaffected slots | Slot errors, redirects |
| I | Single hot key deleted (`DEL`) | Coalesced bounded origin loads | Loader count, p99 |
| J | Partial shard or key-group loss | Never falsely declare full loss | Per-shard hits/errors |
| K | Logical namespace prefix change | Cold path never parses legacy schema | Origin loads, memory headroom |
| L | Total cache namespace loss | Recovery stays inside budget/priority | DB QPS, queues, warm coverage |
| M | Single JVM restart | App A L1 cold; App B L1 untouched | L1/L2 hit deltas |
| N | Negative cache wiped | Timeouts never stored as `ABSENT` | Valid 404 vs errors |
| O | Post-warmup TTL wave | No secondary origin storm | DB QPS across TTL window |
| P | Cache `GET` error handler | Origin fallback stays bounded | `GET` error counts, permits |
| Q | Cache `PUT` timeout | Origin response still accurate | `PUT` errors, response version |
| R | Cache `EVICT` timeout | Never silently serve stale current state | Outbox, epochs, version fence |
| S | Subscriber B offline | Reconciles or fails closed safely | Consumer B lag, stale rejects |
| T | Stale `P18` loader after `P19` commit | `P18` never becomes live | Redis CAS/fence outcomes |
| U | DB replica lag during Redis failover | RYW preserved cleanly | `minVersion` rejections |
| V | Redis restored from old snapshot | Never serve policy-violating stale snapshot | Restore fence / reconciliation |
| W | 20 pods start cold simultaneously | Global origin cap holds | Total DB loads, HTTP 503s |
| X | Old authorization epoch post-failover | Zero stale `ALLOW` grants | Auth checks and rejections |

### Distinguish allowed transient errors from real test failures

During active failovers, short bursts of `503`/timeouts **may pass** if permitted by the availability contract and retry-safe. Conversely, any **wrong-tenant response, revoked permission grant, `minVersion` violation, or fake cached `ABSENT`** fails correctness regardless of low error percentages. Document per-case pass criteria upfront before looking at run outputs.

## 44. Case study: Redis failover succeeds, yet the API still goes down

**Hypothetical scenario:** A catalog platform runs 16 Spring Boot JVMs with per-JVM Caffeine L1, Redis Sentinel L2 (primary + replicas), and PostgreSQL as origin. Product 42 sits cached at `sourceVersion=18`. The DB commits `v19`, yet the Redis replica lags behind when the primary dies.

~~~text
Traffic: 12,000 GET requests/s.
Normal L1 HIT: 70%.
Normal L2 conditional HIT: 90%.
Safe DB read budget: 1,200 loads/s.
HTTP p99 SLO during normal operations: 150ms.
Redis failover recovery objective: defined separately.
~~~

### Before the fault

\[
Q_{\mathrm{source,normal}}
=12{,}000(1-0.70)(1-0.90)
=360\ \mathrm{loads/s}
\]

Both app and DB retain healthy headroom. Baseline logs verify warm caches, old primary identity, replica offsets, DB `v19` commit watermark, and metrics across all 16 JVMs.

### Incident progression

~~~text
10:00:00 DB commits Product42 P19.
10:00:01 Old Redis primary accepts SET P19; replica lags behind.
10:00:02 Fault harness stops old Redis primary.
10:00:04 Redis Sentinels initiate failover; clients begin reconnecting.
10:00:09 New primary answers GETs; dataset partially cold/lagged.
10:00:10 Redis GETs either MISS or serve stale revisions on some keys.
10:00:11 Multiple JVMs launch origin loads simultaneously.
10:00:12 DB QPS and pool waits spike; API p99 and 5xx worsen.
10:01:00 Redis PING looks stable, yet the DB remains overloaded.
~~~

Timings are **illustrative**, not universal failover durations. Capture real timestamps directly from your fault harness, Redis topology, and client metrics.

### Wrong conclusions from superficial tests

**"Failover passed because `PING` succeeded":** false — caches stayed cold and crushed the DB. **"Redis ACKed `SET`, so `P19` survived":** false under async replication. **"Caffeine `HIT` is always safe":** false when a caller demands `minVersion=19` while L1 still holds `P18`. **"Scale out pods to cut p99":** risky — cold new pods start with empty L1 caches and pile more load onto the origin.

### Comprehensive experiment design

1. **Control run:** zero faults; baseline L1/L2 hits, origin QPS, and API p99.
2. **Network-only run:** sever App A → Redis while keeping dataset/primary alive; verify `CACHE_ERROR` vs `MISS`.
3. **Sentinel failover run:** stop primary, verify promotion and rediscovery; measure per-phase timeouts and 503s.
4. **Replication lag run:** confirm stale `v18` on replica prior to failover; assert `minVersion=19` rejects `P18`.
5. **Cold-cache run:** clear test-owned Redis keys only; measure origin QPS as \(h_2 \to 0\).
6. **Combined stress run:** failover + cold keys + staggered JVM restarts testing global bulkheads.
7. **Recovery run:** run budgeted hot-key warming over an observation window long enough to inspect TTL waves.

### Origin surge calculation

If post-failover Redis starts mostly cold while L1 retains a 70% hit rate:

\[
Q_{\mathrm{source}}
\approx12{,}000(1-0.70)=3{,}600\ \mathrm{loads/s}
\]

That is **3× the safe 1,200/s DB ceiling**, even with warm Caffeine L1s. Enforce a cluster-wide origin concurrency/rate budget, bounded queues, and live-request priority — returning bounded `503`s for excess demand.

### Case-study scorecard

| Area | Pass | Fail |
| --- | --- | --- |
| Correctness | Never returns `P18` for `minVersion=19` | Serves stale `P18` as HTTP 200 |
| Network | Redis timeouts classified as `CACHE_ERROR` | Timeouts logged as `MISS`/`ABSENT` |
| Sentinel | Clients bind to new primary with bounded calls | Infinite hangs or pinned to dead primary |
| Redis durability | Reports dropped keys and reloads safely | Assumes every ACKed write survives |
| Load safety | Aggregate origin load `<= 1,200` loads/s | Apps flood DB up to 3,600/s |
| Recovery | API p99/errors settle post-warmup | Claims recovery from `PING` alone |
| Invalidation | Late loaders never overwrite `P19` | `P18` overwrites post-commit `P19` |
| Test isolation | Only test-owned Redis affected | Shared Redis impacted |

**Expected deliverable:** a detailed report with phase timelines, client/Redis/DB metrics, verified version checks per branch, and contract justifications for any allowed transient HTTP errors — never a bare boolean "Redis failover passed".

## 45. Scenario exercises and suggested answers

### Exercise A — Is a Redis `GET` timeout a cache miss?

App A loses connectivity to Redis and `GET K` times out. The service returns `Optional.empty()` and HTTP 404. Why should the test fail?

**Hint:** Timeouts are cache errors, never proof that the key or origin record is absent. Tests must separate Redis errors, origin fallback/errors, and prohibit fake negative entries.

### Exercise B — Caffeine L1 hiding a fault

The harness severs App A → Redis, yet `GET K` returns HTTP 200 in 2 ms p99. Can we claim fallback works?

**Hint:** No. `K` likely hit Caffeine L1 without touching Redis. Verify the toxic affects the live Redis client path and query an L1-cold key to force remote traffic.

### Exercise C — App B impacted unexpectedly

Only Toxiproxy A is disabled, yet App B also times out talking to Redis. What are the first two things to inspect?

**Hint:** Check whether App B accidentally shares App A's proxy or connection pool, and confirm Redis/DB themselves stayed healthy. Inspect endpoints and network isolation.

### Exercise D — Dropped reply after `SET`

Redis receives `SET K P18` and executes `OK`, yet the response drops in transit. The client times out and retries. Can it assume the first `SET` never happened?

**Hint:** No. Execution is ambiguous; verify Redis via an unfaulted control client and use idempotent, version-safe publication.

### Exercise E — Nested timeout budgets

HTTP deadline is 500 ms; Redis timeout is 400 ms; DB timeout is 400 ms; retry is 400 ms. If all run sequentially, what breaks?

**Hint:** Overall request deadline is breached; enforce nested bounded budgets and cancel/clean up cleanly upon expiration.

### Exercise F — Sentinel lacks quorum

A test kills the primary without Sentinel quorum, so no replica promotes, yet CI asserts a new primary appears in 5 seconds. What is wrong with the test?

**Hint:** Topology preconditions for failover were missing. Never expect promotion without valid quorum and election config; verify quorum explicitly.

### Exercise G — Sentinel `GET` mid-failover

One `GET` during primary promotion returns 503 after 200 ms, while the next `GET` returns `P19`. Must the test fail?

**Hint:** Depends on the availability contract. A bounded 503 may be expected; assert data correctness, outage duration caps, and clean recovery.

### Exercise H — Replica lag after Redis ACK

Old primary ACKed `SET P19`, yet a lagging replica holding `P18` gets promoted. Why is requiring the new primary to always hold `P19` wrong?

**Hint:** Redis replication is async by default; verify lag intentionally and ensure the application rejects `P18` via `minVersion` and reloads from origin.

### Exercise I — Redis `WAIT`

`WAIT 1 100` returns `1`. Does this guarantee `P19` can never vanish across failovers?

**Hint:** No. Replication ACKs do not guarantee linearizable consistency across every failure mode or durable disk fsyncs.

### Exercise J — Redis Cluster slots

Restarting standalone Redis passes, so someone signs off on Redis Cluster `MOVED`/`ASK` handling. Is that valid?

**Hint:** No. Testing `MOVED`/`ASK` requires an actual multi-master Cluster topology, affected slots, replicas, and a cluster-aware driver.

### Exercise K — Single shard down

Master 1 stops while keys on Master 2 still return `HIT`. Should the entire Cluster be marked "down"?

**Hint:** Do not generalize from one shard. Report affected vs unaffected slot behavior, cluster state config, and availability targets separately.

### Exercise L — Redis `PONG`, yet API p99 stays elevated

Redis reconnects and answers `PING` cleanly, yet DB QPS sits 6× normal and API p99 breaches SLO. Has recovery passed?

**Hint:** No. Socket reconnection differs from application/origin capacity recovery; keep monitoring until all recovery metrics settle.

### Exercise M — Full loss vs network outage

App A sees Redis `GET` timeouts while a control client still reads `K` cleanly. What failure mode is this?

**Hint:** A network/access failure on App A's path, not data loss. Never run broad cache flushes.

### Exercise N — Single hot key evicted

A hot key evicts and 20 callers across 2 JVMs miss simultaneously. Does `Cache.get(K, loader)` on App A limit the whole cluster to one DB fetch?

**Hint:** No. It coalesces per cache instance; App B still loads independently unless cross-JVM coordination exists within policy budgets.

### Exercise O — 10,000 unique keys vanish

Per-key single-flight works properly, yet 10,000 distinct keys miss at once. Why can the DB still overload?

**Hint:** Distinct keys cannot coalesce together; global concurrency/QPS limits and admission control are required.

### Exercise P — Cluster-wide aggregate of local limits

DB handles 1,500 loads/s; 20 JVMs each cap local loads at 1,000 loads/s. Is the DB protected?

**Hint:** No. Aggregate worst-case surges to 20,000/s; enforce a cluster-wide budget or conservatively divide per-pod caps.

### Exercise Q — Origin load math

At `Q = 20,000/s`, `L1 HIT = 70%`, `L2 conditional HIT = 85%`, what are approximate uncoalesced origin loads/s (`m = 1`) when L2 turns completely cold?

**Hint:** \(20{,}000(1 - 0.70) = 6{,}000\) loads/s, up from 900 loads/s normally.

### Exercise R — Post-warmup TTL wave

50,000 hot keys are warmed within 10 seconds under a fixed 5-minute TTL. What secondary issue will likely hit?

**Hint:** Five minutes later those entries expire together, causing a second-wave miss storm. Apply staggered warming, bounded TTL jitter, or rate-limited refreshes.

### Exercise S — Spring `@Cacheable` tested via `new`

A JUnit test instantiates `new ProductService()` directly and observes the repository called twice. Does this prove Spring Cache is broken?

**Hint:** No — direct instantiation bypassed the Spring proxy. Inject the Spring-managed bean and verify the real `CacheManager`.

### Exercise T — Redis `PUT` failure

The DB returns `P19`, Redis `SET` times out, and the API returns `P19` while recording a cache-write error metric. Can that be valid?

**Hint:** Yes for best-effort caching if contract allows, provided auth/consistency hold and retries stay bounded.

### Exercise U — Redis `DEL` fails after DB commit

Writer commits `P19`, cache `EVICT` times out, and Redis still holds `P18`. Can this be handled like a harmless `PUT` failure?

**Hint:** No. Stale reads threaten correctness; enforce version barriers, durable invalidation retries, or reconciliation.

### Exercise V — Late loader overwrite

App A reads `P18`, writer B commits `P19` and deletes the key, then A executes `PUT P18`. Is asserting `DEL` succeeded enough?

**Hint:** No. Use post-read/pre-publish barriers paired with version-fenced `PUT`s, and assert live readers never see `P18`.

### Exercise W — Missed events while B was offline

Redis Pub/Sub emits a `P19` invalidation while App B is offline; after reconnecting, B's L1 still returns `P18`. Can we assume "because the event published, B must be fresh"?

**Hint:** No. Standard Pub/Sub drops messages for offline clients; require reconciliation, source watermarks, and `minVersion` gates.

### Exercise X — Stale permissions post-failover

Post-failover Redis returns cached `ALLOW v41` after an admin revoked access at `v42`. May the app serve protected records simply because Redis hit?

**Hint:** No if policy demands live revocation enforcement. Check trusted policy epochs or fail closed — never rely on stale `ALLOW`.

### Exercise Y — Clock drift between containers

The fault injector logs `10:00:00`, while an app container logs an error at `09:59:59`. Did the bug happen before the fault?

**Hint:** Do not assume so immediately. Clock skew across containers and scrape intervals explains it; rely on monotonic per-process timers and correlation IDs.

### Exercise Z — When does a failover test truly pass?

Post-failover, Redis returns `PONG` and final `GET`s return HTTP 200, yet DB queues are still climbing and 5% of cached values hold outdated versions. Did the test pass?

**Hint:** No. Both correctness and origin sustainability failed; socket connectivity and HTTP 200 alone never constitute a pass.

## 46. Drill runbook: prepare → inject → verify → recover

### A — Safe preparation

1. Select an **isolated test environment** with explicit ownership over Redis, DB, app JVMs, and network proxies.
2. Pin versions and topologies: Spring Boot/Redis driver, Redis standalone/Sentinel/Cluster, Caffeine, and serializers.
3. Seed synthetic fixtures with tenants, `sourceVersion`s, negative keys, hot/cold tiers, and test warm jobs.
4. Start two independent JVMs (A/B) and confirm distinct `instanceId`, cache identities, health, and direct routes.
5. Record baseline primary/replica offsets or Cluster slot ownership and authoritative origin watermarks.
6. Set explicit test bounds: overall deadlines, traffic quotas, max origin loads, and safety abort thresholds.
7. Wire `finally` cleanup so no active toxic or stall leaks into subsequent tests.

### B — Baseline capture

1. Run a steady fixed workload: hot keys, long-tail keys, negative keys, and RYW checks.
2. Record L1/L2 hits, actual DB query QPS, in-flight origin calls, API p95/p99, Redis memory, and evictions.
3. Read/write a tracked versioned fixture across origin and cache.
4. Capture Redis node roles/replication offsets or Cluster slot maps per topology.
5. Verify no rogue background warm job is skewing baseline counts.

### C — Fault injection and confirmation

1. Inject **one** clearly scoped fault (e.g., App A latency, primary kill, or test-key wipe).
2. Log `faultInjectedAt` with `runId` and exact parameters.
3. Execute an independent control probe proving the fault fired (e.g., probe timeout, node unreachable, promoted primary, missing key).
4. Route test requests explicitly to A and B; record status, payload, `sourceVersion`, tenant, and latency budgets.
5. Capture origin QPS, queues, retries, error counts, Redis sockets, and Caffeine L1 state.
6. Immediately **abort per safety protocol** and mark FAIL on any correctness/security breach or runaway origin load.

### D — Recovery

1. Remove the network toxic or restart the stopped test node gracefully.
2. Confirm clients rediscover topology, reconnect cleanly, and drain zero-leaked pending futures.
3. If Redis sits cold, run hot-key warming strictly **within origin budgets**.
4. Hold through a defined observation window until API errors/p99, origin QPS, and hit rates stabilize.
5. Re-verify `sourceVersion`, `minVersion`, auth epochs, and outbox/consumer reconciliation.
6. Confirm no delayed loaders regressed live cache keys post-recovery.

### E — Reporting and cleanup

1. Include timeline checkpoints (baseline/fault/degraded/reconnected/rewarmed/stable) in the report.
2. Record failed assertions, retries, origin-budget breaches, control-instance behavior, and topology caveats.
3. Remove all toxics, stop traffic, release latches/executors, close pools, and tear down test namespaces/containers.
4. Preserve **secret-scrubbed logs** on failures minimally needed for reproduction without PII.
5. Never claim full Cluster or multi-JVM validation from standalone Redis or single-JVM tests.

### Short report template

~~~text
Scenario ID: SENTINEL-GET-FAILOVER-01
Topology: 2 Spring JVM, 1 primary, 1 replica, Sentinels configured
Fixture: tenantA/Product42 sourceVersion=19
Fault: stop old primary after request GET is dispatched
Fault verified: old primary unreachable, replica promoted
Recovery: client new primary OK; API stable after warm-up
Correctness: 0 stale/minVersion or cross-tenant responses
Availability: bounded 503 during failover per contract
Load protection: source QPS <= configured recovery budget
Observability: timestamps, Redis role/offset, source QPS/p99
Test environment: isolated, no shared services affected
Outcome: PASS / FAIL with evidence and limitations
~~~

Not every CI job needs an exhaustive essay; this concise template clarifies **by what exact definition the test passed**. Keep all SLOs and budgets configurable rather than arbitrarily hardcoded.

## 47. Checklist for CI and recurring game-day drills

### Incident definitions, topology, and safety

- [ ] Clearly separate cache `MISS`, Redis `ERROR`, stale entries, partial key loss, and total logical cold cache.
- [ ] Match test fault topology to production (standalone vs Sentinel vs Cluster).
- [ ] Include at least two separate app JVMs whenever validating distributed Caffeine L1 behavior.
- [ ] Keep Redis, DB, and proxy containers strictly test-owned with zero real user data.
- [ ] Never run `FLUSHALL` or kill processes on shared Redis environments.
- [ ] Enforce traffic bounds, max run duration, safety abort thresholds, and `finally` cleanup.
- [ ] Run control probes verifying faults actually impacted targeted connections, nodes, or slots.
- [ ] Route HTTP traffic to App A and App B directly so load balancers do not mask failures.
- [ ] Capture Redis primary roles, replica offsets, or Cluster slot maps before and after failovers.

### Network and driver behavior

- [ ] Exercise latency, connection timeouts, resets, intermittent drops, and one-way loss as applicable.
- [ ] Verify Redis `GET` timeouts never downgrade into `ABSENT`/404.
- [ ] Treat Redis `SET` timeouts as **ambiguous outcomes** when commands may have executed server-side.
- [ ] Bound retries inside request deadlines and block unsafe retries on non-idempotent writes.
- [ ] Verify reconnection and primary rediscovery via client telemetry, not solely `PING` checks.
- [ ] Confirm zero leaks of pending futures, connections, or worker threads across repeated faults.
- [ ] Differentiate Redis `PUT` error handling from `EVICT` error handling per consistency contract.
- [ ] Cap origin fallbacks with rate, concurrency, and queue budgets to prevent DB storms.
- [ ] Classify auth, TLS, and serializer failures explicitly when injected as fault cases.

### Failover and correctness

- [ ] Ensure Sentinel tests form real quorum and promote replicas rather than restarting standalone nodes.
- [ ] Ensure Cluster suites separate impacted vs healthy hash slots and test topology redirects.
- [ ] Prove real replication lag exists before triggering failover in RPO tests.
- [ ] Check `WAIT` ACK counts without assuming zero-data-loss guarantees.
- [ ] Ensure Redis failovers never elevate cached `P18` as current over DB-committed `P19`.
- [ ] Verify `minVersion`/RYW callers never receive entries below watermark.
- [ ] Gate stale Caffeine L1 grace strictly behind `hardDeadline` and permission checks per contract.
- [ ] Test subscriber catch-up reconciliation post-outage rather than relying on Pub/Sub replay.
- [ ] Run deadline-guarded barrier tests proving delayed old loaders cannot overwrite new versions.
- [ ] Verify cross-tenant isolation and revoked permissions remain enforced during degraded failovers.

### Cache loss, warm-up, and performance

- [ ] Test single hot-key deletion, partial shard/group loss, and full namespace cold loss separately.
- [ ] Track Redis reconnection and API/origin recovery as two distinct timestamps.
- [ ] Verify App A JVM restarts wipe A's L1 without touching App B's L1.
- [ ] Exercise cold L1 / warm Redis L2 paths through the actual dual-tier adapter.
- [ ] Cap unique-key `MISS` floods inside global origin concurrency/QPS limits.
- [ ] Never confuse per-JVM single-flight coalescing with cluster-wide exactly-once loading.
- [ ] Ensure losing negative-cache entries never turns timeouts into cached `NOT_FOUND`.
- [ ] Guard post-warmup TTL waves against secondary origin stampedes.
- [ ] Throttle warm jobs beneath live traffic via byte, concurrency, QPS, deadline, and abort gates.
- [ ] Track Redis OOM/evictions and RAM headroom when dual namespaces/versions coexist.
- [ ] Ensure pod autoscaling or rolling deploys during cold Redis do not multiply origin load unchecked.

### Metrics, reporting, and test scope limits

- [ ] Report L1/L2 hits, misses, and errors with proper matching denominators.
- [ ] Measure true origin method calls, SQL/API fan-out, and cluster-wide retries.
- [ ] Correlate Redis roles/offsets/slots, reconnects, and error categories along unified timelines.
- [ ] Compare API p95/p99 and error rates against SLOs over sustained observation windows.
- [ ] Score runs distinctly across **correctness, availability, resilience, and recoverability**.
- [ ] Include `sourceVersion`, `minVersion`, tenant, and auth-epoch checks — never HTTP 200 alone.
- [ ] Keep request IDs, raw keys, and user IDs out of high-cardinality metric labels.
- [ ] Never generalize standalone or single-JVM results into Cluster or 2-JVM coverage claims.
- [ ] Mark runs **NOT RUN** whenever Docker or topology setups are unavailable — never default to PASS.
- [ ] Archive sufficient failure evidence for reproduction within privacy and log-retention bounds.

## 48. Summary

**Fault testing network partitions, node failovers, and cache loss** requires far more than killing Redis and checking whether HTTP responses still return. A **network error** does not mean keys vanished; a **failover** does not prove every write replicated; and **Redis reconnecting** does not mean caches are warm or origin load returned to SLO. Every test needs a precisely targeted fault, verified preconditions, proof the fault triggered, and **clear oracles spanning data correctness, versions, origin load, and recovery timelines**.

For **Caffeine L1**, test independent JVMs to verify why App A serves hits while App B misses. For **Redis L2**, test timeouts, serializers, replication lag, Sentinel discovery, and Cluster hash-slot failovers under real matching topologies. For **Spring Cache**, exercise real proxies and operation-specific `CacheErrorHandler` behavior without assuming two `CacheManager` beans wire up a multi-tier pipeline automatically. Whenever Redis fails or runs cold, **global origin rate/concurrency budgets, single-flight coalescing, deadlines, load shedding, and selective warm-up** keep cache incidents from cascading into database outages.

Tests must also expose subtle concurrency hazards: **stale `v18` loaders publishing after `v19` commits**, promoted replicas carrying outdated entries, Pub/Sub subscribers missing invalidations, restored snapshots resurrecting obsolete state, and stale `ALLOW` permissions leaking past revocation. Deterministic barrier tests, origin watermarks, and version-fenced cache writes deliver far stronger guarantees than blind random load spikes.

**Core principle:** a fault drill passes only when the system **never violates contractual correctness, protects the origin under cache loss, and stabilizes latency and load inside defined budgets**. Redis returning `PONG` is just a signal — correctness, load protection, and recoverability are what must be proven.
