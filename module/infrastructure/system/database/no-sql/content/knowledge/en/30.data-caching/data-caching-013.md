# Testing Stale Caches, Cache Disconnects, and Stampeding Reloads

## 1. Opening Scenario: Caching Speeds Up APIs but Creates Three Subtle Failure Modes

A Java service serves product details from MongoDB, fronted by a Redis cache:

```text
Client
  |
  v
Product API (Java)
  |-- GET product:P100 --> Redis
  |                         |
  |                         +-- HIT: return cached data
  |
  +-- MISS: GET Product P100 --> MongoDB
                                |
                                +-- SET product:P100 --> Redis
```

During off-peak hours, most requests return within milliseconds. Yet on launch day, three incidents occur:

1. **Stale cache:** an administrator lowers a price from 100,000 to 90,000 VND in the source, while Redis keeps returning the old price. The API processes payment using the cached price and charges the wrong amount.
2. **Cache disconnect:** Redis becomes unreachable for 90 seconds. The API waits on long timeouts and then floods MongoDB with queries, overloading both the cache and the source database.
3. **Stampeding reloads:** 10,000 requests read a featured product at the exact moment its key expires. All see a MISS and query the source concurrently, even though only one result is needed.

All three failures share the same lesson: **a cache is a stateful operational component, not a harmless speed-up trick**. Cache testing must verify not only HIT latency, but also how the application handles overly stale data, Redis failures, and sudden load spikes when many items expire together.

This lesson belongs to **Database No SQL → Data Caching**, focusing on repeatable testing methods, differentiating data policies by business domain, and mechanisms that let services degrade gracefully when the cache is unhealthy.

---

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cache HIT**, **MISS**, **STALE**, **EXPIRED**, **NEGATIVE HIT**, and **BYPASS**.
2. Specify **required data freshness** using staleness bounds, versions, and consistency requirements.
3. Design tests for stale caches after updates/deletes, delayed invalidation, out-of-order events, and replication lag.
4. Simulate cache connection timeouts, connection refused, packet loss, high latency, partial outages, and failovers.
5. Distinguish **cache stampede**, **cache avalanche**, **cache penetration**, and **hot keys**.
6. Test and compare TTL jitter, single-flight, refresh-ahead, stale-while-revalidate, and rate limiting.
7. Verify fallback paths do not dump the entire load onto the source database at once.
8. Separate business invariants requiring authoritative reads from data permitted to display stale values.
9. Design metrics for HIT/MISS/STALE, fill concurrency, backend amplification, p99, and recovery time.
10. Write safe Java/JUnit/load-test/fault-injection scenarios with explicit expected outcomes.

## 3. Testing Model: Caches Have More States Than HIT and MISS

A cache entry may contain:

```json
{
  "key": "product:T01:P100",
  "value": {
    "name": "Thermos Bottle",
    "displayPrice": 90000
  },
  "sourceVersion": 42,
  "loadedAt": "2026-11-14T09:00:00Z",
  "freshUntil": "2026-11-14T09:01:00Z",
  "staleUntil": "2026-11-14T09:05:00Z"
}
```

Explanation:

- `sourceVersion`: version issued by the authoritative source, not a cache read counter.
- `loadedAt`: timestamp when the entry was populated, for observability.
- `freshUntil`: timestamp after which data is no longer considered fresh.
- `staleUntil`: final deadline until which stale data may still be served, **only if policy allows**.
- Redis physical TTL: when Redis evicts/expires the key; can be set longer than freshness bounds so a stale entry remains available as a fallback window.

This is an illustrative logical model. Redis does not natively interpret `freshUntil` or `sourceVersion` inside JSON; **the application must implement the corresponding read/write rules**.

### 3.1. Observable States

| State | How it is identified | Policy-dependent behavior |
| --- | --- | --- |
| HIT / FRESH | Entry exists and is within the freshness window | Return quickly |
| HIT / STALE | Entry exists but passed the freshness deadline | Refresh, serve bounded stale, or query source |
| MISS | No entry present | Load from source with throttling |
| EXPIRED | Physical TTL removed the key | Equivalent to MISS on normal read paths |
| NEGATIVE HIT | Cache stores proof of non-existence | Return `NOT_FOUND` per policy |
| BYPASS | Intentionally skips cache | Query authoritative source |
| CACHE ERROR | GET/SET timeout, disconnect, or protocol error | Degrade per policy |
| FILL IN PROGRESS | A worker is currently loading the entry | Wait/coalesce/serve stale |
| SOURCE ERROR | Unable to read source DB | Fail safely or serve stale if permitted |

Do not collapse all these scenarios into a single Boolean `cacheHit` if you need to investigate operational failures.

## 4. Define the Data Contract Before Testing

No single staleness policy fits every kind of data.

| Data | Staleness allowed? | Risk | Key test focus |
| --- | --- | --- | --- |
| Thumbnails, product descriptions | Usually yes for a short window | Slow update visibility | Freshness SLO |
| Popular category pages | Can be eventual | Outdated listings | SWR, revalidation |
| Display price | Depends on domain and guarantees | Price mismatch at checkout | Price/version guard |
| Price used to charge payment | Usually requires source/quote authority verification | Incorrect billing | Bypass/authoritative decision |
| Indicative inventory count | Can be stale | Poor UX | "Estimated" notice |
| Inventory checked to reserve stock | Never rely on stale cache | Overselling | Atomic reservation at source |
| Revoked access permissions | May require fail-closed / strong check path | Data leak | Revocation propagation |
| Session/token status | Depends on security contract | Honoring locked sessions | TTL and fail-closed |
| Top sellers / trending | Can be stale longer | Reduced quality | Stale-if-error |
| Search suggestions | Can be stale | Slightly outdated suggestions | Negative caching and refresh |

### 4.1. Distinguish Display Reads from Decision Reads

Example:

```text
GET /products/P100:
  May display "about 5 left in stock" from cache.

POST /reservations:
  Must check and reserve via an atomic conditional write
  on the authoritative inventory source.
```

A cache can improve UX, yet it must never unilaterally decide **invariants** such as `available >= 0`.

### 4.2. A Staleness SLA Must Be Precisely Defined

Saying "the cache can be a bit stale" is too vague. Specify:

```text
Target: product catalog display
When source updates to version v at t0:
  99.9% of API reads must observe version >= v
  within 10 seconds, provided the system and test conditions
  stay within contract scope.
```

This is merely an example SLO, not a universal threshold for all caches. Also clarify which regions apply, whether in-flight requests count, and how source commit timestamps are measured.

## 5. Cache-Aside: Common Flow and Failure Points

```mermaid
flowchart TD
    A["Java API reads key"] --> B{"Redis GET"}
    B -->|FRESH HIT| C["Return cache"]
    B -->|MISS| D["Read source database"]
    B -->|STALE| E{"Stale policy?"}
    B -->|CACHE ERROR| F{"Fallback budget?"}
    D --> G["Controlled cache write"]
    G --> H["Return source data"]
    E -->|Serve stale| I["Return stale + refresh"]
    E -->|Require fresh| D
    F -->|Allow fallback| D
    F -->|Fail closed| J["Return controlled error"]
```

Failure points to test:

- Cache GET returns an outdated version.
- Redis key exists, yet the deserializer fails to parse it.
- Redis times out, disconnects, or returns an error.
- Source read is slow or times out.
- Many requests read the source concurrently on a MISS.
- Cache SET fails after a successful source read.
- A reader populates the cache with stale data after a writer invalidated it.
- A stale fill worker overwrites a newer version.
- The cache service recovers, and too many requests warm it simultaneously.
- An app node still holds stale L1 cache while Redis L2 is already updated.

**Do not test `GET`/`SET` in isolation; test the full lifecycle of read–load–update–disconnect–recovery.**

## 6. What Is a Stale Cache? Three Distinct Measurements

Suppose the source is at revision 15 while the cache returns revision 12.

**Version lag:**

\[
L_v = V_{\text{source}} - V_{\text{cache}} = 15 - 12 = 3
\]

Meaningful only when both revisions come from **the same authoritative version sequence**.

**Time lag:**

\[
L_t = t_{\text{read}} - t_{\text{latest relevant source commit}}
\]

Requires trustworthy clocks and commit metadata. If host clocks skew, never treat raw timestamp subtraction as exact elapsed duration.

**Stale read ratio:**

\[
R_s=\frac{\text{reads returning an outdated version per oracle}}{\text{total reads within measurement scope}}
\]

Each metric answers a different question:

- Version lag shows how many revisions behind the data is.
- Time lag shows convergence delay under a time model.
- Stale read ratio shows user-facing blast radius.

A rarely updated record can have a version lag of 1 while being days old. A scorching-hot record can lag by 5 versions while being only milliseconds old.

## 7. You Need an Oracle Independent of the Cache

Testing like this:

```text
GET API returns price=90000
GET API again returns price=90000
=> Cache is correct
```

only proves the API is self-consistent across two calls—not whether the source updated the price.

A better test oracle:

```text
1. Write authoritative product v42 to the source.
2. Wait for write confirmation per policy.
3. Trigger API read path.
4. Observe value/sourceVersion returned by the API.
5. Verify against freshness/ordering contract.
```

Tests can query the source directly under test permissions and record the expected version. If the source supports eventual reads, choose **strong enough read consistency** or an appropriate version/commit marker so you do not mistake a stale replica for a reliable oracle.

### 7.1. Never "Read Search to Verify the Cache"

Search indexes or analytics stores may themselves be derived and stale. Cross-checking two projections against each other can report PASS even when both diverge from the source.

### 7.2. Expose Diagnostic Versions in Test Environments

In test environments, you can add diagnostic headers/fields:

```http
X-Source-Version: 42
X-Cache-Status: HIT
X-Cache-Age-Ms: 812
```

If exposed in production, weigh security/caching implications and whether version metadata is sensitive. Never leak internal schemas or keys to end users unnecessarily.

## 8. Stale Cache Test Matrix

| Scenario | Precondition | Action | Expected outcome |
| --- | --- | --- | --- |
| Update within TTL | Cache holds v1 | Source moves to v2 | Not stale beyond SLO |
| Delete within TTL | Cache holds item | Source deletes v2 | Not served past threshold |
| Delayed invalidation event | Cache v1 | Update v2, delay event | Staleness stays bounded |
| Out-of-order events | Cache v2 | Deliver v3 then v2 | Never regress to v2 |
| Reader fill race | Reader reads v1 | Writer commits v2, invalidates | Reader does not restore v1 |
| Stale negative cache | Cache holds `NOT_FOUND` | Source creates item | Found within policy bound |
| Overly long TTL | Entry lives 1 hour | Source updates continuously | Freshness violation detected |
| Overly short TTL | Entries expire quickly | Traffic rises | Origin stays protected |
| L1 stale, L2 fresh | JVM cache v1, Redis v2 | API GET | L1 honors invalidation |
| Multi-region lag | Region A v2, B v1 | Read B | Matches regional consistency contract |
| Delete replay | Source tombstone v4 | Late v3 update arrives | Deleted item is not resurrected |
| Cache deserialization error | Old format after deploy | API read | Safe fallback/migration |
| Partial cache update | One stale field | Source adds new fields | No inconsistent hybrid object |
| Redis failover | Primary changes | Post-failover reads | Within durability/freshness policy |

This is a **test matrix**, not a promise that every case demands strong consistency. Expected outcomes must be defined beforehand from the business contract.

## 9. Testing Update–Invalidate–Read

In standard cache-aside:

```text
T0: GET source v1; fill Redis v1
T1: UPDATE source -> v2, commit
T2: INVALIDATE Redis key
T3: GET -> MISS -> source v2 -> fill v2
```

Tests must observe the gap from **T1 to T2**:

- If invalidation runs synchronously in the request, T1 and T2 span two commit boundaries; a crash in between leaves v1 in cache.
- If invalidation goes through outbox/CDC, T1–T2 is an eventual window subject to lag and retries.
- If TTL is the sole mechanism, worst-case staleness approaches the remaining TTL depending on read paths and expiry semantics.

### 9.1. A Minimal Test

```text
Arrange:
  Seed source P100 revision=1.
  Warm cache P100 revision=1.

Act:
  Update source P100 revision=2.
  Trigger invalidation flow (if any).
  Poll API until test deadline.

Assert:
  Within SLO, API returns revision>=2.
  No regression back to revision=1 after stabilizing at v2.
  No serialization or cache fill errors.
```

### 9.2. Never Use Fixed Sleeps as Proof

```java
Thread.sleep(5000);
assertEquals(2, readApi().version());
```

Such tests are slow and flaky, and fail to measure true freshness latency. Use **eventually assertions with a deadline**, record the exact timestamp v2 appears, and enforce explicit fail criteria.

## 10. The "Reader Refills Stale Cache" Race Condition

This subtle bug occurs even when the writer deletes the cache key:

```mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as DB Source
    participant W as Writer
    R->>C: GET product
    C-->>R: MISS
    R->>D: Read product
    D-->>R: v1
    W->>D: Commit v2
    D-->>W: Success
    W->>C: DEL product
    C-->>W: Deleted
    R->>C: SET product=v1
    Note over C: Cache holds v1 even after writer invalidated
```

The common advice "update DB then DEL cache" **does not eliminate races**. `DEL` can finish before a slow reader waiting on the source runs `SET`.

### 10.1. Intentionally Reproducing the Race

Insert a barrier inside a fake source or test adapter:

1. Reader sees cache MISS on GET.
2. Reader reads source v1 and **pauses before cache SET**.
3. Writer commits source v2 and invalidates the key.
4. Release the reader to execute `SET v1`.
5. Read the cache/API again.
6. Verify whether your policy blocks the regression.

If the test serves v1 indefinitely until TTL expiry, the design violates freshness whenever business rules forbid it.

### 10.2. Remediation Options

- **Version-aware cache writes:** write only if the incoming version is newer than or equal to the stored version.
- **Generation/epoch markers:** writers increment a generation; reader fills succeed only if the generation has not changed.
- **Key versioning:** embed the source version in the cache key when readers know the authoritative version.
- **Short bounded TTLs:** narrow the error window, though it does not eliminate the race.
- **SWR + version guards:** bounded staleness is served while stale refreshes cannot overwrite newer entries.
- **Single-writer projection/CDC:** a sequenced update pipeline per aggregate.

### 10.3. Comparing Only Against the Current Entry Is Not Always Enough

If the writer already ran `DEL` on entry v1 and the delayed reader writes v1 into an **empty key**, a CAS rule checking "write only if no newer value is present" will still accept v1 because no v2 marker exists.

Preventing this race requires **an independently persisted version/generation marker or authoritative check**, or a protocol ensuring stale fills cannot regress state. Tests must cover the state immediately after `DEL`.

## 11. Multi-Tier Caching: JVM L1 and Redis L2

Many Java services run:

```text
L1: Caffeine inside each JVM
L2: Shared Redis
Source: MongoDB/DynamoDB
```

A failure flow:

```text
Node A L1 v1
Node B L1 v1
Redis L2 v1
Source updates v2
Redis L2 invalidated
Node A L1 still serves v1
```

Testing Redis alone might show v2 and trick you into declaring the system fresh while Node A serves v1 for minutes.

### 11.1. Test Every Layer

- Update source and verify L2 invalidation.
- Verify Nodes A, B, and C receive L1 invalidation events.
- Force one node to miss an event; does its TTL fallback recover?
- Test node restarts, warming L1 from L2, and cache versioning.
- Check remote regions still holding stale L2 replicas.
- Test cache key schema changes across rolling deployments.

### 11.2. Managing Distinct TTLs

Example:

```text
L1 TTL = 10s
L2 TTL = 120s
```

A short L1 TTL **does not** deliver sub-10-second freshness if every L1 expiration simply reloads stale v1 from L2. Evaluate the chain end-to-end.

### 11.3. Test Through the Load Balancer

Tests hitting one sticky node miss bugs affecting peer nodes. Use per-instance health probes or test behind a load balancer recording which node handled each request.

## 12. Negative Caching: Caching Non-Existence

When a product ID is missing, the application may cache a marker:

```json
{
  "kind": "NOT_FOUND",
  "sourceVersionOrLookupEpoch": "controlled",
  "expiresAt": "2026-11-14T10:00:20Z"
}
```

Goal: cut repeated origin lookups for non-existent IDs.

However, if the product is created right afterward, negative caching can keep returning `NOT_FOUND`.

### 12.1. Proper Test Case

```text
T0: GET P999 -> source NOT_FOUND -> negative cache.
T1: CREATE P999 -> source committed.
T2: GET P999 -> ?
```

Expected outcomes follow the consistency/freshness contract:

- If creation requires read-your-writes, bypass or invalidate the negative cache as needed.
- If eventual visibility is allowed, negative cache must use a short TTL within stale limits.
- If search is eventual, never treat a search `NOT_FOUND` as proof an item was never created.

### 12.2. Negative Caching Is Not Cache Error Handling

`NOT_FOUND` from an authoritative source has entirely different semantics from `REDIS_TIMEOUT` or `DB_UNAVAILABLE`. Never turn connectivity errors into `NOT_FOUND` markers—doing so hides real data.

## 13. Cache Serialization and Schema Errors

A new deployment changes a JSON/codec layout:

```json
{
  "price": "90000"
}
```

to:

```json
{
  "priceMinorUnits": 90000,
  "currency": "VND",
  "schemaVersion": 2
}
```

Old-code nodes may fail to parse new entries; new-code nodes may fail to parse old entries.

### 13.1. Schema Test Matrix

| Entry | Reader | Expected outcome |
| --- | --- | --- |
| v1 | Code v1 | Readable |
| v1 | Code v2 | Backward compatible or controlled MISS |
| v2 | Code v1 | Per rolling-upgrade contract |
| Corrupted bytes | Any code | Does not crash request |
| Unknown enum | Old code | Explicit policy: fallback/default/reject |
| Missing field | New code | Never silently defaults to 0 |

### 13.2. Cache Is Not the Sole Data Store

If the cache holds a rebuildable projection, a corrupt entry can be treated as a cache MISS, reported via metrics, and reloaded from the source. However, enforce **rate limits** because a broken serializer deploy can turn the entire cache into misses and trigger an avalanche.

### 13.3. Key Namespacing / Versioning

Example:

```text
v1:product:T01:P100
v2:product:T01:P100
```

Changing namespaces prevents cross-schema decode errors, yet it **makes the entire v2 cache cold simultaneously**. Warm up and roll out gradually; never flip key prefixes for 100% of traffic in one minute without load testing.

## 14. Cache Disconnects: Many Distinct Failure Modes

"Redis down" is too coarse. Test at least:

| Failure | Client symptom | Risk |
| --- | --- | --- |
| Connection refused | Cannot open TCP socket | Sudden fallback surge |
| DNS resolution error | Endpoint not found | All new connections fail |
| TLS handshake error | Cannot establish TLS | Pointless retries on bad config |
| Packet loss / silent drop | Timeout despite open socket | Ties up threads/connections |
| High RTT | GET takes hundreds of ms | Tail latency |
| Server returns error | Fast failure or retries | Error handling bugs |
| Connection pool exhausted | Waits on acquire | Request queuing |
| Redis primary failover | Reconnect / topology shift | Transient request errors |
| Redis Cluster slot redirection | MOVED/ASK handling | Redirect loops if misconfigured |
| Single node lost | Subset of keys fails | Partial outage |
| Bad auth/token rotation | Unauthenticated | Avoid tight retry loops |
| Cache memory eviction | MISS ratio climbs | Source read spike |
| Empty Redis restart | Warm cache wiped | Cold-start avalanche |

### 14.1. Cache Failures Differ from Source Failures

If Redis GET fails while MongoDB stays healthy, the system **can** fall back to reading the source.

If both Redis and MongoDB fail, "cache fallback" cannot save you. You might serve stale L1 if business allows, whereas stock, payments, and permissions must fail safely.

### 14.2. Failing on Both GET and SET

A common fallback path:

```text
Redis GET timeout
  -> DB read succeeds
  -> Redis SET timeout
  -> Return DB response
```

Do not treat a failed `SET` as a failed DB read. At the same time, block **unbounded `SET` retries** so response deadlines are respected.

## 15. Proper Fallback: Degrade Without Taking Down the Origin

An anti-pattern:

```java
try {
    return redis.get(key);
} catch (Exception e) {
    return database.get(key);
}
```

If Redis goes down and 20,000 requests/s fall back directly, the database suddenly receives 20,000 reads/s instead of 200 reads/s at a 99% HIT rate.

Approximate origin amplification factor:

\[
A=\frac{R_{\text{source during cache outage}}}
        {R_{\text{source before outage}}}
\]

Example:

\[
A=\frac{20,000}{200}=100
\]

**Unbounded fallback triggers cascading failures.**

### 15.1. Fallbacks Require a Budget

A resilient design includes:

- Short Redis connect/read timeouts sized within the latency budget.
- Circuit breakers to stop hammering an unhealthy Redis instance.
- Bulkheads / concurrency limits on source fallbacks.
- Per-key single-flight coalescing within each process.
- Bounded queues or fast failure once the source nears capacity.
- Deadline-bounded stale serving when data policy allows.
- Admission control / rate limiting for lower-priority traffic.
- Cache warm-up prior to restoring 100% traffic.

### 15.2. Fail-Open and Fail-Closed

**Fail-open** in cache reads means "allowing direct origin reads or serving stale entries when the cache fails," where business permits.

**Fail-closed** means "rejecting operations needing fresh data when the source cannot be verified."

Examples:

- Product descriptions: may serve stale for 30 seconds.
- Revoked access check: may need to fail-closed when authoritative validation is unreachable.
- Payment settlement: never rely arbitrarily on stale cached prices.

Always scope fail-open/fail-closed to **a specific decision**, avoiding the trap of "cache broke, so allow all transactions."

## 16. Designing Phased Outage Tests

Do not merely kill Redis and check one HTTP call.

```text
PHASE A: Baseline (healthy, warm cache)
PHASE B: Fault onset (disconnect)
PHASE C: Sustained outage (30–120s)
PHASE D: Recovery / reconnect
PHASE E: Cache warming / stabilization
```

In each phase, measure:

| Metric | Question |
| --- | --- |
| API success rate | Are users still getting valid results? |
| P50/P95/P99 | How does tail latency shift? |
| Cache GET attempts | Are calls still hammering dead Redis? |
| Cache timeout count | How much time do drivers lose waiting? |
| Circuit breaker state | Does it shed load off the failing cache? |
| Source QPS | How hard does database load spike? |
| Source CPU/IO | Does the origin keep headroom? |
| Fallback queue/rejected | Bounded or unbounded? |
| Stale read count | Which endpoints served stale safely? |
| Unknown writes | Are timeouts mistaken for failures? |
| Redis reconnect attempts | Is there a reconnection storm? |
| Cache fill rate | Is warm-up throttled? |
| Recovery duration | How long after Redis returns until baseline stabilizes? |

### 16.1. Recovery Is Its Own Phase

A system can survive the outage yet crash **the moment Redis comes back online** when every instance reconnects, resubscribes, refills, or scans keys simultaneously.

Test both **fault injection and fault removal**.

## 17. Injecting Faults at Dependency Boundaries

Testing spans multiple layers:

1. **Unit tests:** fake cache adapter injecting timeouts/exceptions.
2. **Integration tests:** real test Redis with traffic intercepted by a fault proxy.
3. **Service tests:** Java API + test/mocked MongoDB + Redis.
4. **Load tests:** high client/key concurrency measuring origin pressure.
5. **Staging chaos experiments:** approved cluster/failover/partial-outage injections.

Never pollute production code with:

```java
if (Math.random() < 0.2) throw new Exception();
```

and treat that as sufficient coverage. Timing **before vs. after Redis executes a command**, reconnect delays, pool exhaustion, and realistic concurrency matter deeply.

### 17.1. Fault Injection Boundary

Using a controllable proxy:

```text
Java API -> Fault Proxy -> Redis
                        -> TCP reset / delay / loss / cutoff
```

Tools like Toxiproxy simulate network faults in tests. Define fault actions matching the tool's capabilities; never assume a single delay rule reproduces all real network partitions.

### 17.2. Never Run Ad-Hoc Chaos Against Production Caches

Network chaos can wipe warm cache state, trigger origin stampedes, and hurt live users. Run tests only under formal approval with traffic caps, monitoring, rollback, and kill switches.

## 18. Circuit Breakers on Cache Paths

A circuit breaker state machine:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Consecutive failures
    OPEN --> HALF_OPEN: Wait window elapses
    HALF_OPEN --> CLOSED: Probes succeed per threshold
    HALF_OPEN --> OPEN: Probe fails
```

- **CLOSED:** traffic flows normally through the cache.
- **OPEN:** skips failing cache calls for a cooldown interval, preventing timeout amplification.
- **HALF_OPEN:** permits controlled probe calls to detect recovery.

### 18.1. Behaviors to Test

- Concurrent failures trip the circuit open.
- While open, only bounded probes hit Redis.
- On recovery, full traffic does not slam cold caches if warm-up is incomplete.
- Connection timeouts are separated from legitimate cache MISSes.
- `NOT_FOUND` never counts as a Redis failure.
- A circuit breaker around Redis does not protect the origin unless fallback itself is bounded.

### 18.2. A Circuit Breaker Does Not Replace Timeouts

If each request waits 20 seconds on Redis before the breaker opens, initial requests still blow up p99. Size timeouts and failure thresholds tightly to latency budgets.

### 18.3. Metrics to Collect

```text
cache_circuit_state
cache_circuit_open_total
cache_circuit_rejected_calls_total
cache_probe_success_total
cache_probe_failure_total
```

Metric names are illustrative, not fixed framework defaults.

## 19. Bulkheads: Keep Fallback Traffic from Starving Resources

Suppose the application allows at most 200 safe concurrent DB reads. During a cache outage, 2,000 threads hitting the DB simultaneously exhaust pools, spike waits, and trigger retry storms.

A bulkhead bounds:

```text
max concurrent source-fallback reads = 100
queue capacity = 200
queue wait budget = 30 ms
```

Values are illustrative; tune them against throughput, SLOs, and origin capacity.

### 19.1. Test Assertions

- Concurrent fallbacks stay under the configured limit.
- Requests never enter unbounded queues.
- Low-priority operations reject before overloading the source.
- Source p99 and error rates remain inside experiment bounds.
- No infinite retry loops form across app, SDK, and gateway.

### 19.2. Bulkheads per Operation Class

Catalog reads can be aggressively throttled during outages while payments/authorizations keep a dedicated budget. One shared fallback pool lets low-value traffic starve business-critical operations.

## 20. Three Commonly Confused "Reload Storm" Patterns

| Phenomenon | Common name | Root cause | Example |
| --- | --- | --- | --- |
| One hot key expires and many readers refill simultaneously | **Cache stampede / thundering herd** | Concurrent MISS on same key | Product P100 gets 10,000 req/s |
| Many keys expire around the same moment | **Cache avalanche** | Synchronized TTLs, Redis restart, or flush | 500,000 keys with TTL=3600s |
| High volume of requests for non-existent keys | **Cache penetration** | Missing negative cache / attacker or bad IDs | Random product ID scans |
| Extreme traffic concentrated on one key | **Hot key** | Skewed popularity, even while HITting | One SKU drives 70% of GETs |
| Empty cache after deploy or flush | **Cold start** | Keys not yet warmed | Brand-new empty cluster |

A single incident can combine several modes—for instance, a Redis restart leaves a cold cache, triggering an avalanche across many keys plus a stampede on top-selling SKUs.

## 21. Single-Key Stampede Timeline

Suppose:

```text
Redis key product:P100 TTL=60s
Source lookup latency=100ms
Traffic=10,000 req/s for P100
```

At expiration, roughly:

\[
N_{\text{concurrent misses}}
\approx \lambda \times T_{\text{fill}}
\]

In this simple model:

\[
10,000\ \text{req/s}\times0.1\ \text{s}=1,000
\]

Roughly **1,000 concurrent requests see MISS** before the key refills. Exact counts vary with concurrency, arrival distributions, L1 caching, and coalescing.

### 21.1. Metrics Tests Should Capture

- `source_reads_per_cache_key_miss_wave`.
- `max_concurrent_fills_for_same_key`.
- `fill_queue_wait`.
- `cache_fill_success/error`.
- `p95/p99` around expiry boundaries.
- Share of concurrent requests served stale.
- Origin QPS before, during, and after key expiry.

A practical assertion:

```text
Given 500 concurrent callers for key P100,
the source loader should execute <= bound times
within one coalescing window.
```

The bound can be 1 within one JVM using proper single-flight, yet **it is not automatically 1 across the entire cluster**.

## 22. Single-Flight Within One JVM

**Single-flight** merges concurrent requests for the same key into a single in-flight load, with callers awaiting one shared `Future`.

Concept:

```text
Request A: MISS P100 -> starts DB load
Request B: MISS P100 -> awaits same future
Request C: MISS P100 -> awaits same future

DB loads P100 once
All waiting requests receive same result.
```

### 22.1. Minimal Java Illustration

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.function.Supplier;

public final class SingleFlightLoader<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
        new ConcurrentHashMap<>();

    private final Executor executor;

    public SingleFlightLoader(Executor executor) {
        this.executor = executor;
    }

    public CompletableFuture<V> load(
            K key,
            Supplier<V> sourceLoader) {

        return inFlight.computeIfAbsent(key, k -> {
            CompletableFuture<V> future =
                CompletableFuture.supplyAsync(sourceLoader, executor);

            future.whenComplete((value, error) ->
                inFlight.remove(k, future)
            );
            return future;
        });
    }
}
```

This code **merely illustrates** future coordination; production implementations must carefully handle fast synchronous completions, cleanup while `computeIfAbsent` is active, cancellation, executor rejections, shared waiter timeouts, and failure fan-out. Prefer battle-tested caching libraries with built-in atomic async loading to avoid subtle concurrency bugs.

### 22.2. Mandatory Edge-Case Tests

1. 100 concurrent callers for the same key → only 1 load per JVM.
2. Two distinct keys → load in parallel within budget.
3. Source loader fails → all waiters receive controlled errors.
4. After failure, the key does not stay stuck in `inFlight` forever.
5. After success, the future cleans up and the cache holds the value.
6. One caller cancels → does not abort a shared load awaited by other callers without explicit policy.
7. Source is sluggish → waiter deadlines hold without unbounded blocking.
8. `inFlight` map never leaks memory across random keys.

### 22.3. Single-Flight Is Not Write Idempotency

Coalescing duplicate read loads lowers read pressure; it does not protect `POST CreateOrder` or payment retries. Never substitute read single-flight for atomic business idempotency.

## 23. Single-Flight Across Multiple JVMs: Limits of Local Coalescing

Suppose 20 Java instances each use local single-flight. When Redis key P100 expires, every instance can still hit the source once:

```text
20 Java instances x 1 load = 20 source loads
```

While far better than 10,000 loads, it is not "exactly once cluster-wide."

### 23.1. Distributed Coordination Options

- Shared cache lock/lease per key with timeout.
- Redis `SET key:lock token NX PX ...` per server semantics.
- Request coalescing at an API gateway or dedicated cache-filler tier.
- Stale-while-revalidate to minimize blocking waiters.
- Origin capacity limits and jitter.
- Probabilistic early refresh or refresh-ahead.

### 23.2. Distributed Locks Have Their Own Failure Modes

A lock with a 2-second TTL:

```text
Worker A acquires lock, load takes 5 seconds.
Lock expires.
Worker B acquires lock and loads.
A finishes late, potentially overwriting cache after B.
```

You need lease renewal, fencing, versioned cache writes, or authoritative revision checks. **Lock expiry never proves the previous worker stopped running.**

### 23.3. Never Hold Locks Across Slow Source Calls Indefinitely

A coarse global or bucketed lock turns the cache into a contention bottleneck. Scope locks per key, cap waiters, and test lock contention and recovery.

## 24. TTL Jitter: Preventing Synchronized Expiration Avalanches

If every key receives an exact 3600-second TTL during one batch load, huge cohorts expire together.

Apply:

\[
TTL=TTL_{\text{base}}+J
\]

where \(J\) is random jitter within a defined bound.

Example:

```text
baseTTL = 300s
jitter  = random(0..60s)

Key A expires after 308s
Key B expires after 353s
Key C expires after 317s
```

Jitter spreads expirations over time; it does not guarantee data freshness.

### 24.1. Java Helper

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class TtlPolicy {
    public static Duration withJitter(
            Duration base,
            Duration maxJitter) {

        long baseMs = base.toMillis();
        long jitterMs = maxJitter.toMillis();

        if (baseMs <= 0 || jitterMs < 0) {
            throw new IllegalArgumentException("Invalid TTL");
        }

        long extra = ThreadLocalRandom.current()
            .nextLong(jitterMs + 1);

        return Duration.ofMillis(baseMs + extra);
    }
}
```

This small helper assumes `jitterMs + 1` does not overflow; validate input bounds tightly in production or use a vetted library utility.

### 24.2. Test Jitter by Distribution

Do not merely assert:

```text
300s <= TTL <= 360s
```

Instead, populate many keys and inspect expiry histograms and MISS rates over time. If a deploy or hot reload resets all TTLs identically, jitter may be miswired.

### 24.3. Jitter vs. Freshness Bounds

If data may be stale at most 300 seconds, setting TTL between 300 and 360 seconds **can violate the contract**.

Alternatively use:

```text
TTL = baseTTL - random(0..jitter)
```

to stay strictly under the freshness cap, or combine with invalidation, version guards, and SWR. Jitter must stay **within business bounds**, not merely smooth QPS graphs.

## 25. Stale-While-Revalidate (SWR)

**SWR** lets the application serve an entry past its freshness window—provided it remains **within the allowed staleness bound**—while refreshing asynchronously.

```text
Cache value v1
freshUntil = t0 + 60s
staleUntil = t0 + 5m

t=t0+80s:
  Return stale v1 (if permitted)
  Trigger one background refresh

t=t0+90s:
  Source returns v2
  Cache becomes v2
```

### 25.1. Decisions to Clarify Explicitly

- Which endpoints permit staleness.
- Maximum allowed stale age.
- Whether data is security-critical.
- Whether UI/API attaches "may be slightly outdated" metadata.
- Whether background refreshes enforce bounded concurrency.
- Behavior when the source is also down.
- Ordering when an older refresh finishes after a newer one.
- Whether version guards prevent regressions.

### 25.2. SWR Test Cases

| Scenario | Expected outcome |
| --- | --- |
| Entry FRESH | Return fast, no refresh triggered |
| Entry STALE within window | Return stale per contract, trigger single bounded refresh |
| Entry past `staleUntil` | Never serve stale if policy forbids |
| 1,000 concurrent STALE requests | Do not launch 1,000 background refreshes |
| Refresh succeeds with v2 | Subsequent reads see v2 |
| Refresh fails | Serve stale only up to limit, then fail/bypass |
| Source returns stale v1 | Does not overwrite newer v2 |
| Node shuts down mid-refresh | Next access or peer recovers cleanly |
| Cache error | L1 stale allowed only if policy permits |
| Authorization revoked | Never serve stale past revocation rules |

### 25.3. SWR Is Not Suitable for All Data

Never keep returning expired `"ACTIVE"` access permissions or payment capture prices just because SWR improves p99. Every stale policy requires business approval.

## 26. Stale-If-Error (SIE)

**Stale-if-error** serves an older cached copy strictly when live source/refresh calls fail, within a strict time cap.

Example:

```text
Fresh TTL:         60s
Stale-on-error:    120s
Source DB:         unavailable 30s
```

If the cache holds a previously verified entry and the endpoint permits staleness, the API returns v1 with stale metadata instead of failing.

### 26.1. Two Distinct Policies

- SWR: serve stale to stay fast while a refresh runs.
- SIE: serve stale specifically when refreshes/origin calls fail.

Some systems enable both. Tests must distinguish **why stale data was served** (`STALE_REFRESHING`, `STALE_SOURCE_ERROR`, `STALE_CACHE_ERROR`) for operational clarity.

### 26.2. Never Treat Auth Rejections as Stale-If-Error

If the source reports a user was locked out or policy denied access, never classify that as a "source outage" and fall back to stale cached permissions. Only pre-approved error classes may trigger SIE.

### 26.3. Enforce an Absolute Staleness Ceiling

Once the stale window expires, never extend TTL endlessly on repeated source failures. Test outages longer than `staleUntil` and verify the service fails safely or switches to an authoritative path per contract.

## 27. Refresh-Ahead: Proactively Refreshing Before Expiration

For ultra-hot keys, refresh before TTL expires:

```text
TTL 5 minutes
Refresh at age 4 minutes
```

If refresh completes before minute 5, readers never hit a synchronous MISS.

### 27.1. Benefits and Costs

- Eliminates stampedes on hot keys.
- Shifts work into predictable background refreshes.
- Can generate **cache and source write load even when nobody reads the key**.
- Must cap the eligible hot-key set and refresh rate.
- Must handle source errors so bad responses never overwrite valid entries.

### 27.2. Refresh-Ahead Tests

- Continuously accessed key → refreshes smoothly within budget.
- Cold key → never wastedly refreshed.
- Multiple instances sharing a key → cluster-wide refresh rate stays bounded.
- Slow source → refreshes do not pile up concurrently.
- Concurrent update event → version guard blocks stale overwrite.
- Cache restart → warm-up does not unleash uncontrolled refresh storms.

### 27.3. Jitter Refresh Schedules

If every key refreshes at 4/5 of TTL simultaneously, the avalanche simply **shifts from expiry time to refresh time**. Add bounded jitter and rate caps.

## 28. Probabilistic Early Refresh

Another technique lets requests near TTL expiration probabilistically trigger early refresh with rising odds as expiry approaches, avoiding coordinated expiration cliffs.

Concept:

```text
60s remaining -> very low refresh probability.
10s remaining -> higher refresh probability.
Near 0s       -> high refresh probability, coalesced.
```

Key tests:

- Aggregate refresh rate stays bounded.
- No excessive origin reads for hot keys.
- Idle keys are not refreshed.
- Stale/expired read rate drops.
- Freshness SLOs stay intact.
- During source outages, backoff and stale policies take over cleanly.

Do not assume a single mathematical probability formula fits all workloads—measure against real traffic and TTL distributions.

## 29. Cache Warming: Populating Before Traffic Arrives

A brand-new Redis cluster or v2 key namespace starts empty. Switching 100% traffic immediately sends a wall of MISSes to the origin.

Warm-up strategy:

1. Identify top keys from approved workload analytics.
2. Fetch source data using **bounded batch sizes and rates**.
3. Write cache using the new key schema and version guards.
4. Measure hit ratio and fill completion.
5. Shift traffic in gradual increments.
6. Monitor source QPS, p99, and error rates.
7. Roll back if the source saturates.

### 29.1. Do Not Warm Every Key Unconditionally

Caches often contain long tails of cold keys. Warming hundreds of millions of cold entries costs more IOPS and RAM than it saves. Prioritize the hot set with strict time and rate caps.

### 29.2. Warming Can Introduce Stale Data

If you snapshot the source at T0 and finish warming at T10, keys modified between T0 and T10 can be populated with old versions.

Use revision/CDC catch-up or version-aware writes, and test updates arriving mid-warmup.

### 29.3. Canaries When Switching Cache Namespaces

Never send 100% traffic into a new namespace before measuring:

```text
1% -> 5% -> 20% -> 50% -> 100%
```

Percentages are illustrative. Roll out per region or tenant tier to avoid synchronized origin spikes.

## 30. Cache Penetration: Floods of Non-Existent Keys

Workload pattern:

```text
GET product:random-id-1
GET product:random-id-2
...
```

Every call misses cache, hits the source, and gets `NOT_FOUND`.

Mitigations to evaluate:

- Short-TTL negative caching.
- Input syntax validation prior to cache/source lookups.
- Endpoint/actor rate limiting.
- Key existence filters (such as Bloom filters) where appropriate.
- Pagination/search contracts instead of guessable sequential IDs.
- Authentication and abuse controls.

### 30.1. Bloom Filters Do Not Confirm Authoritative Existence

Bloom filters can have **false positives** (claiming an item might exist when it does not), while standard designs avoid false negatives when insertions/updates follow assumptions. However, if items are added or deleted asynchronously without updating the filter, guarantees degrade depending on implementation.

Never rely on a Bloom filter as the source of truth for payments or authorization.

### 30.2. Penetration Tests

- Flood of random non-existent IDs.
- Repeated hits on the exact same missing ID.
- Creating an ID immediately after negative-caching it.
- Stale filter after source mutations.
- Abusive traffic burst from one actor.
- Redis failure coinciding with high miss rates.

Expectation: the source avoids unbounded scans, and newly created items become visible within freshness SLAs.

## 31. Designing Testable Cache Adapters

Separate cache, source, and policy cleanly:

```java
public interface ValueCache<K, V> {
    CacheLookup<V> get(K key);
    void put(K key, V value);
    void invalidate(K key);
}

public sealed interface CacheLookup<V>
        permits CacheLookup.Hit,
                CacheLookup.Miss,
                CacheLookup.Error {

    record Hit<V>(V value, boolean stale)
        implements CacheLookup<V> {}

    record Miss<V>()
        implements CacheLookup<V> {}

    record Error<V>(RuntimeException cause)
        implements CacheLookup<V> {}
}

public interface SourceLoader<K, V> {
    V loadAuthoritative(K key);
}
```

This is an illustrative **API sketch**, extensible with `sourceVersion`, entry age, expiration, and async support.

### 31.1. Why Separate the Adapter?

Unit tests can cleanly script:

```text
Cache = timeout
Source = success
Policy = allow fallback
```

or:

```text
Cache = stale v1
Source = unavailable
Policy = forbid stale for payment
```

without spinning up Redis/DB clusters for every edge test.

### 31.2. Do Not Collapse All Errors Into One Generic Exception

`CacheLookup.Error` should preserve the root cause class. Driver timeouts, deserialization errors, ACL rejections, and open circuits behave differently operationally and need distinct telemetry.

### 31.3. Prevent Source Loaders from Accidentally Calling Cache Again

Recursion like:

```text
Cache miss -> sourceLoader -> repository -> same cache -> miss ...
```

causes infinite loops or deadlocks. Keep a strict boundary between caching adapters and authoritative repositories.

## 32. Java Clock Injection: Testing TTL Without Sleep

Injecting `Clock` makes application-level freshness tests deterministic:

```java
import java.time.Clock;
import java.time.Instant;

public record CachedValue<T>(
    T value,
    long sourceVersion,
    Instant freshUntil,
    Instant staleUntil
) {
    public boolean isFresh(Clock clock) {
        return clock.instant().isBefore(freshUntil);
    }

    public boolean canServeStale(Clock clock) {
        return clock.instant().isBefore(staleUntil);
    }
}
```

In tests:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

public final class CachedValueTest {
    @Test
    void freshnessBoundary() {
        Instant t0 = Instant.parse("2026-11-14T09:00:00Z");

        CachedValue<String> value = new CachedValue<>(
            "v1",
            1,
            t0.plusSeconds(60),
            t0.plusSeconds(180)
        );

        Clock at30 = Clock.fixed(
            t0.plusSeconds(30), ZoneOffset.UTC
        );

        Clock at90 = Clock.fixed(
            t0.plusSeconds(90), ZoneOffset.UTC
        );

        Clock at180 = Clock.fixed(
            t0.plusSeconds(180), ZoneOffset.UTC
        );

        assertTrue(value.isFresh(at30));
        assertFalse(value.isFresh(at90));
        assertTrue(value.canServeStale(at90));
        assertFalse(value.canServeStale(at180));
    }
}
```

### 32.1. This Tests App TTL, Not Real Redis TTL

A fake `Clock` verifies Java logic, not Redis server key expiration. Maintain separate integration tests against Redis to validate server TTLs, serializers, networking, and eviction behavior.

### 32.2. Wall Clocks Can Jump

If `freshUntil` relies on wall time, consider NTP skew and clock jumps. Within a single process, measure elapsed durations/timeouts with monotonic clocks when appropriate; never compare `System.nanoTime()` values across machines.

## 33. JUnit: Testing Stale Fallbacks with Fake Cache/Source

Illustrative test pseudocode:

```java
@Test
void servesStaleForCatalogWhenSourceFails() {
    FakeCache cache = new FakeCache();
    FakeSource source = new FakeSource();

    cache.put("P100",
        staleProduct("P100", 1, 90000));

    source.failWithTimeout();

    CatalogReadService service = new CatalogReadService(
        cache, source, CATALOG_STALE_POLICY
    );

    CatalogResult result = service.read("P100");

    assertEquals(1, result.sourceVersion());
    assertEquals(CacheStatus.STALE_SOURCE_ERROR,
        result.cacheStatus());
}
```

Here `FakeCache`, `FakeSource`, `CatalogReadService`, and `CATALOG_STALE_POLICY` are **illustrative fixtures** defined by your project's test suite.

### 33.1. Counter-Test

```java
@Test
void doesNotServeStaleForAuthorization() {
    FakeCache cache = new FakeCache();
    FakeSource source = new FakeSource();

    cache.put("permission:U01", staleActivePermission());
    source.failWithTimeout();

    AuthorizationService service = ...;

    assertThrows(AuthorizationUnavailableException.class,
        () -> service.checkAccess("U01"));
}
```

This verifies a **fail-closed** security policy; it does not imply every auth stack uses identical classes.

### 33.2. Assert Source Call Counts Too

Beyond return values, count origin calls to catch stampedes:

```text
Expected:
  100 concurrent GET same key
  source.load calls <= budget
```

Asserting only response values lets 100 requests succeed while quietly hitting the database 100 times.

## 34. JUnit Concurrency Test: Storming Past a MISS Together

Use a `CountDownLatch` or barrier to launch threads simultaneously.

Skeleton example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConcurrentMissScenario {

    public static void runExample() throws Exception {
        int clients = 100;
        AtomicInteger sourceReads = new AtomicInteger();

        ExecutorService executor =
            Executors.newFixedThreadPool(clients);

        CountDownLatch start = new CountDownLatch(1);

        // Subject under test: a real cache-loading component.
        CacheReadService service = createServiceWithLoader(() -> {
            sourceReads.incrementAndGet();
            return "VALUE";
        });

        List<Future<String>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < clients; i++) {
                futures.add(executor.submit(() -> {
                    start.await();
                    return service.get("HOT_KEY");
                }));
            }

            start.countDown();

            for (Future<String> f : futures) {
                f.get(5, TimeUnit.SECONDS);
            }

            System.out.println("Source reads=" +
                sourceReads.get());
        } finally {
            executor.shutdownNow();
        }
    }

    // Fixtures to be implemented in the actual test project:
    interface CacheReadService {
        String get(String key);
    }

    interface Loader {
        String get();
    }

    private static CacheReadService createServiceWithLoader(
            Loader loader) {
        throw new UnsupportedOperationException(
            "Bind this to the actual cache implementation");
    }
}
```

This is a **test harness skeleton**, not runnable as-is without implementing the fixtures. It shows how to trigger concurrent bursts and count source calls.

### 34.1. Concurrency Testing Trap

If the loader finishes too fast, trailing threads hit a warmed cache and the test falsely passes. **Pause the loader** until enough concurrent callers are blocked waiting to reliably force the race.

### 34.2. Always Bound Test Timeouts

If single-flight deadlocks, the suite must not hang forever. Enforce per-future timeouts, clean up executors, and report explicit failure reasons.

### 34.3. Never Declare Victory From One Clean Run

Concurrent behavior depends on thread scheduling. Combine deterministic barriers, multiple seeds, repeated iterations, and dedicated stress runs.

## 35. Integrating Real Redis in Test Environments

Unit tests with fake caches cannot prove:

- Accurate Redis server TTLs.
- Codec/serializer compatibility.
- Cluster slot redirections.
- Connection pooling and reconnect behavior.
- Lua script atomicity.
- TLS and authentication.
- Eviction behavior under memory caps.
- Network partitions.

Run Redis in a test container alongside a matching Java application instance.

### 35.1. Integration Test Steps

```text
1. Start Redis test instance.
2. Seed MongoDB/source fixtures.
3. Start service against test endpoints.
4. Warm scenario keys.
5. Inject latency, packet loss, or disconnects via proxy.
6. Drive bounded test traffic.
7. Collect API/source/cache metrics.
8. Restore Redis connectivity.
9. Measure reconnects and warm-up.
10. Clean up test data and environment.
```

### 35.2. Do Not Substitute Standalone Testcontainers for Managed Topologies

Testcontainers works well for integration checks, yet local standalone Redis does not model Redis Cluster, Sentinel, or managed multi-AZ failovers. Pair it with topology-accurate staging tests where required.

### 35.3. Separate Network Errors From Server Crashes

To simulate timeouts while Redis still executes commands, use a fault proxy in front of Redis. To test hard Redis downtime, stop the process or container. Both cases exercise different retry and connection pool behaviors.

## 36. Load Testing: Model Realistic Traffic Distributions

Sending 100,000 GETs across **100,000 distinct keys** fails to reproduce a single-key stampede.

Test at least:

- **Uniform distribution:** roughly equal key probabilities.
- **Zipf-like distribution:** a few ultra-hot keys.
- **Single hot key:** majority of traffic hits one key.
- **Burst arrivals:** traffic spikes right at expiration.
- **Synchronized TTL cohorts:** huge batches expiring in the same second.
- **Cold start:** empty cache.
- **Negative-key attack simulation:** floods of non-existent keys.
- **Mixed writes/reads:** concurrent source mutations during GET traffic.
- **Multi-tenant hot partitions:** one tenant generating most load.

### 36.1. Sample Load Test Parameters

```yaml
duration: 10m
rampUp: 2m
requestRate: 5000_rps
keys:
  total: 100000
  topKeyTrafficShare: 0.30
cache:
  ttlBase: 60s
  jitter: 0..15s
source:
  medianLatency: 20ms
  p99Latency: 150ms
fault:
  type: redis_disconnect
  startsAt: 4m
  duration: 60s
```

This config is **illustrative**. Adjust values to fit safe test-environment capacity—never blast 5,000 RPS at production blindly from an example.

### 36.2. Look Beyond Raw Throughput

If GET throughput stays at 5,000 RPS while source read QPS jumps 100×, the database may be exhausting headroom and about to drop critical writes.

Measure **backend amplification** and resource saturation.

## 37. Essential Metrics Across All Three Failure Modes

| Illustrative metric | Unit / interpretation |
| --- | --- |
| `cache_requests_total` | Cache lookup attempts |
| `cache_hits_total` | Lookups returning usable entries |
| `cache_misses_total` | Lookups finding no entry |
| `cache_stale_served_total` | Stale values served per policy |
| `cache_stale_age_seconds` | Distribution of served staleness age |
| `cache_fallback_source_reads_total` | Source reads triggered by cache MISS/error |
| `cache_errors_total` | Errors classified by failure type |
| `cache_connection_timeouts_total` | Cache-tier timeouts |
| `cache_pool_pending` | Requests waiting for cache connections |
| `cache_fill_inflight` | Active concurrent fills |
| `cache_fill_coalesced_total` | Callers coalesced onto one shared load |
| `cache_fill_failures_total` | Failed cache fill operations |
| `cache_refresh_attempts_total` | Refresh executions |
| `cache_refresh_failures_total` | Failed refreshes |
| `cache_circuit_open_total` | Circuit breaker trip count |
| `cache_key_evictions_total` | Evicted keys (where measurable) |
| `source_reads_total` | Reads hitting the origin DB |
| `source_read_latency_seconds` | Origin read latency |
| `source_throttle_total` | Origin throttling rejections |
| `api_request_duration_seconds` | End-to-end p50/p95/p99 latency |
| `api_errors_total` | API errors by class |
| `cache_recovery_seconds` | Time to stabilize post-outage |
| `cache_version_regressions_total` | Backwards source revisions observed |
| `cache_data_mismatch_total` | Mismatches detected against oracle |

These names are illustrative design guidelines; Redis clients, Micrometer, or managed services do not automatically emit identical metric names.

### 37.1. Metrics Are Aggregates, Not Raw Key Dumps

Never emit:

```text
cache_miss_total{productId="P100",userId="U100"}
```

for unbounded IDs. Stick to bounded labels such as `cache_name`, `operation`, `result`, `region`, `tenant_tier`, and `error_class`. Use sampled traces or privacy-compliant top-N diagnostics to spot hot keys.

### 37.2. Align Histograms With SLOs

If your API SLO is p99 < 200 ms, configure sufficient histogram buckets around 200 ms. Never sum cache p99, source p99, and API p99 to estimate end-to-end p99.

## 38. Distinguish Cache HIT Ratio From Real Performance

A 99% cache HIT ratio looks healthy on paper, yet 1% MISSes landing on a hot key at peak load can still overwhelm the source.

Suppose:

```text
Service-wide RPS = 100,000
HIT ratio = 99%
Minimum source reads from MISS = 1,000 RPS
```

If those 1,000 MISSes cluster inside a 100 ms burst, instantaneous origin demand spikes to 10,000 RPS. Five-minute average HIT ratios completely hide that burst.

### 38.1. Complementary Metrics

- Short-window peak MISS RPS.
- Concurrent fills.
- Origin saturation/utilization.
- Hot-key traffic share.
- API p99 near TTL boundaries.
- Age distribution of served entries.
- Error rates during outages and recoveries.
- Recovery duration after cache restarts.

### 38.2. Never Polish HIT Ratio by Serving Unbounded Stale Data

Keeping every entry alive indefinitely produces stellar HIT ratios while serving wrong data. Pair **freshness correctness** directly alongside HIT ratio on dashboards.

## 39. Running Controlled Baselines and Comparisons

Before injecting faults:

1. Seed an identical source dataset.
2. Warm the cache via a deterministic script.
3. Stabilize traffic and connection pools.
4. Capture baseline p50/p95/p99, HIT ratio, and source QPS.
5. Record app, cache, and driver versions.
6. Snapshot capacity, topology, and TTL configs.
7. Vary only one parameter between runs whenever possible.

### 39.1. Why Separate Warm and Cold Baselines?

Warm and cold caches exhibit totally different latency profiles. Comparing a warm run against a cold run invalidates any conclusions.

### 39.2. Run Multiple Trials

Network jitter, GC cycles, and background server chores introduce variance. Repeat runs and examine distributions/confidence intervals rather than cherry-picking your best p99 run.

## 40. Scenario A: Stale Cache After a Price Update

**Goal:** measure convergence time and block outdated prices from entering monetary decisions.

### 40.1. Setup

```text
Product P100 source price=100000, version=1.
Cache warm value version=1.
Clients GET product at fixed RPS.
```

### 40.2. Fault / Event

```text
T0: Source updates price=90000, version=2.
T1: Invalidation event delayed for 5 seconds.
T2: Event released.
```

### 40.3. Assertions

- Catalog API stays within published freshness SLO.
- Zero responses return version 1 **after the stale budget expires**.
- Checkout API fetches prices from the authoritative source/quote authority per contract, never trusting stale catalog caches.
- Late v1 invalidations never revert cached state once v2 is stored.
- All L1/L2 instances converge.
- `stale_served_total` and `stale_age` match observed behavior.

### 40.4. Illustrative Results

| Metric | Baseline | With injected delay | Assessment |
| --- | ---: | ---: | --- |
| Catalog p99 | 18 ms | 22 ms | Acceptable if within SLO |
| Max observed stale age | 0.5 s | 5.8 s | Evaluate against freshness SLO |
| Checkout wrong-price decisions | 0 | 0 | Mandatory invariant |
| Version regressions after v2 | 0 | 0 | Matches expectation |

Numbers above are illustrative examples, **not actual experimental benchmark outputs**.

## 41. Scenario B: 60-Second Redis Disconnect

**Goal:** verify controlled degradation without drowning the origin.

### 41.1. Setup

```text
API: 2,000 RPS
Warm Redis HIT ratio: 98%
Source baseline: 40 reads/s
Redis outage: 60 seconds
```

If every GET falls back straight to the source:

\[
2,000 / 40 = 50
\]

origin read load can jump up to 50×.

### 41.2. Execution

1. Record baseline over at least one stable window.
2. Cut Redis connectivity via proxy or stop the Redis test container.
3. Maintain scheduled API load.
4. Observe circuit breakers, origin bulkheads, and stale fallbacks.
5. Restore Redis connectivity.
6. Monitor reconnects and warm-up until steady state returns.

### 41.3. Assertions

- API requests never hang indefinitely.
- Redis timeouts stay inside per-request budgets.
- Concurrent source fallbacks stay under configured caps.
- Endpoints forbidding staleness return clear fail-safe responses.
- Stale-enabled endpoints stay within maximum stale age.
- Retries produce zero duplicate business writes.
- Redis recovery causes no reconnect or refill storm.
- p99 and source utilization return to baseline within recovery SLO.

### 41.4. Failure Pattern to Catch

```text
Cache error: 100%
API p99: 15 seconds
Source CPU: 99%
Source error: 35%
```

If code simply does `catch(cacheError) -> source.get()`, **a cache outage cascades into a source outage**. Tests must expose the bottleneck and verify fallback budgets rather than merely logging Redis disconnects.

## 42. Scenario C: Single Hot Key Expires Simultaneously

**Goal:** test stampede behavior and single-flight/SWR effectiveness.

### 42.1. Setup

```text
Product P100: 90% traffic
Other keys:   10% traffic
Cache P100 fresh TTL: 60s
Source load latency: 150ms
Concurrent clients: 500
```

### 42.2. Fault

Use a synchronization barrier so all 500 clients call GET immediately after P100 expires.

### 42.3. Assertions

- All responses conform to policy.
- Total origin loads for P100 stay strictly bounded.
- Zero unbounded request backlogs.
- Zero duplicate cache fills causing stale overwrites.
- p99 remains within budget.
- Slow origin reads do not cause every caller to launch a fresh source call.
- Loader errors do not wedge in-flight state forever.
- Cache warms cleanly after a successful load.

### 42.4. Comparing Approaches

| Policy | Origin load amplification | Latency | Freshness trade-off |
| --- | --- | --- | --- |
| Naive cache-aside | Potentially huge | p99 spikes sharply | Does not serve stale automatically |
| Local single-flight | Reduced per instance | Waiters block on one load | Matches source upon fill |
| Cluster-wide coordination | Further reduced | Adds lock/coordination overhead | Needs fencing/expiry |
| SWR | Minimal foreground waiting | Generally low | May serve stale |
| Refresh-ahead | Can eliminate misses | Fast when refreshes succeed | Adds background origin load |
| TTL jitter | Weak on **a single key** | Does not solve one hot key | Suits multi-key avalanches |

TTL jitter **does not prevent a stampede on a single hot key** when all readers see that same key expire.

## 43. Scenario D: Batches of Keys Sharing One TTL

**Goal:** detect and mitigate cache avalanches.

### 43.1. Setup

```text
100,000 product keys
TTL 600s
All warmed within 10s
Mixed reads 10,000 RPS
```

### 43.2. Test 1: Without Jitter

Measure `source QPS`, `cache misses/sec`, and `API p99` in a 10-second window around expiry.

### 43.3. Test 2: With Jitter

Spread TTLs within a range compatible with the freshness budget while keeping workload and origin capacity fixed.

### 43.4. Metrics to Compare

- Peak misses/sec.
- Peak source QPS.
- Source p99, throttling, and errors.
- Short-window cache hit ratio.
- Time-to-rewarm.
- Max stale age / version mismatches.
- Total origin reads, not just peaks.

If jitter trims peaks while heavily inflating total origin reads, evaluate the trade-off. If jitter pushes staleness beyond business limits, it fails despite pretty p99 charts.

## 44. Scenario E: Redis Recovers Empty and Cold

A prolonged outage restarts Redis and wipes the keyspace. Upon reconnect:

```text
Redis available = true
Cache useful entries = 0
```

If health checks look only at PING, load balancers route 100% traffic immediately and overload the origin.

### 44.1. What Should Readiness Reflect?

Separate:

- **Liveness:** process is running.
- **Connectivity:** Redis responds.
- **Readiness:** service can safely absorb traffic under current policy.
- **Warmth:** hot keys/working set reached acceptable population levels.

A service may mark itself READY while cold if fallback capacity suffices; otherwise, ramp traffic smoothly as capacity permits.

### 44.2. Recovery Test Procedure

1. Start from a warm baseline.
2. Stop Redis and wipe test data **in the test environment**, or spin up a fresh instance.
3. Restore connectivity.
4. Ramp traffic in measured stages.
5. Rate-limit hot-key warm-up.
6. Monitor origin capacity and p99.
7. Verify full traffic is withheld until origin headroom is safe.

### 44.3. Reconnect Storms

Hundreds of JVM clients reconnecting, resubscribing, fetching topology, and refreshing keys at once create bursts. Test jittered backoff reconnects, connection caps, warm-up throttling, and half-open circuit probes.

## 45. Scenario F: Slow Origin Combined with Cache Failure

Compound failure:

```text
Redis: timeout / unavailable
MongoDB: p99 2 seconds
API deadline: 500ms
```

Without explicit budgets, the API wastes 1 second on Redis then 2 seconds on the DB—exceeding its deadline 6×.

### 45.1. How to Test

- Cut Redis connectivity.
- Inject high latency into the origin.
- Send bounded concurrent traffic.
- Compare total elapsed time against the HTTP deadline.
- Measure abandoned downstream calls and connection usage.
- Verify stale-serving policies.
- Verify circuit breakers on both cache and source where configured.
- Watch in-flight counts when clients cancel requests.

### 45.2. Valid Outcomes Per Domain

- Catalog: serve bounded stale entries if available and permitted.
- Auth: fail closed if permissions cannot be verified.
- Checkout: return `PENDING`/`UNAVAILABLE` per contract—never execute monetary side effects on stale prices/stock.

No single fallback strategy works across all three workflows.

## 46. Testing Redis Cluster, Sentinel, and Multi-Region

Standalone Redis integration tests leave blind spots across production topologies:

- Redis Cluster: hash slots, MOVED/ASK redirects, topology refresh.
- Sentinel deployments: primary discovery and failover.
- Managed clusters: TLS, credentials, endpoint routing, maintenance events.
- Cross-region replication: eventual visibility and regional outages.
- L1 + L2 tiers: separate lifecycles across JVM memory and shared Redis.

### 46.1. Cluster Failover Tests

- Kill a node owning hot keys.
- Observe whether clients reroute cleanly.
- Verify transient errors stay within timeout budgets.
- Check whether near-failover cache writes may be lost per durability contract.
- Verify safe, version-aware re-population afterward.
- Measure reconnects, retries, origin load, and latency.

### 46.2. Never Treat Redis Replication as Multi-Region Transactions

A write ACKed by a cache primary is not guaranteed to survive on every replica before failover. Treat **cache entries as rebuildable projections**, unless the architecture explicitly designates Redis as authoritative under a separate durability policy.

### 46.3. Never Allow Two Regions to Verify Global Invariants Locally

Reading cached state in Region B cannot prove a reservation did not commit in Region A. Money, inventory, and access permissions must route through authoritative paths with appropriate consistency.

## 47. Testing Hit Rate Under Read/Write Contention

Workload:

```text
Readers: 1000 RPS
Writers: 20 updates/s
One hot product
```

Common bugs uncovered:

- Reader A sees v1, Reader B sees v2, Reader C reverts to v1.
- Cache refreshes v2, then a delayed v1 update event overwrites it.
- Source reaches v3 while SWR refresh still writes v1.
- Invalidations are dropped across consumer restarts.
- Negative cache entries survive `CREATE`.
- Source `DELETE` fails to reach L1.
- Cache fills drop newly added fields.

### 47.1. Session Monotonic Read Assertions

When business requires **monotonic reads** within a user session, once a client observes v2, later reads in that session must never regress to v1 per contract.

One design attaches `minimumVersion=2` to the client/session, instructing the API to bypass or wait on the cache if it only holds v1.

### 47.2. Do Not Assume Every Client Always Sees Global Latest

Monotonic reads and linearizable reads are distinct guarantees. Under eventual caches, state the exact contract—never promise strong reads backed solely by TTL.

### 47.3. Measuring Version Regressions

```text
seenVersions for session:
  1, 1, 2, 2, 1  <-- regression
```

Increment `version_regression_total` tagged by operation or route—never attach raw user/session IDs as labels.

## 48. Optimizing the Origin Read Path When Cache Misses Occur

Cache outages quickly expose inefficient origin queries:

```text
Redis GET HIT -> 2ms
Redis MISS -> MongoDB aggregation scan 3s
```

Because normal HIT rates stay high, miss paths rarely face load testing.

Enforce:

- Indexes covering every miss-path query.
- Appropriate partition/shard keys.
- Pagination and result bounds.
- Projections fetching only needed fields.
- Never call `findAll()` to populate one cache key.
- Bound cursor/batch sizes and close resources properly.
- Explicit source read consistency levels.
- Hot-partition protection.
- Standalone load tests specifically targeting miss paths.

### 48.1. Should You Cache an Overly Expensive Query?

Caching lowers execution frequency, not query-plan cost. When the cache drops, the expensive query comes right back. Consider **materialized projections/read models**, precomputation, or stricter API bounds where appropriate.

### 48.2. Cache Loaders Need Bounded Parallelism

Never fire thousands of concurrent DB futures on misses. Combine bulkheads, per-key coalescing, and origin capacity budgets.

## 49. Deleted Data, TTLs, and Privacy

A user requests profile deletion:

```text
Source user record removed/tombstoned.
Redis user cache still holds entry.
L1 cache on one JVM retains old JSON.
Search index has not removed document.
```

This is a **privacy/correctness incident**, not "a few seconds of staleness."

### 49.1. Deletion Propagation Tests

- Confirm source deletion commits.
- Attach stable event IDs / source versions to invalidations.
- Verify Redis key deletion/purging per contract.
- Verify all JVM L1 caches invalidate or expire within policy.
- Track derived search/analytics stores separately.
- Verify delayed older update events never recreate deleted data.
- Verify cache disconnect fallbacks never serve deleted PII indefinitely out of L1.

### 49.2. TTL Alone Does Not Satisfy Deletion Mandates

If privacy regulations mandate deletion within a tight window, longer TTLs cannot hide behind "it will expire eventually." Implement active propagation, key purging, retention caps, and compliance audits.

### 49.3. Tombstones vs. Refresh Races

An in-flight reader loading profile v1 can re-populate the cache after source delete v2 commits. Use deletion version/tombstone guards or protocols preventing stale refreshes from resurrecting deleted data.

## 50. Observability: Correlating Cache Failures With User Impact

A distributed trace reveals:

```text
HTTP GET /products/P100  500ms
  Redis GET               50ms -> timeout
  Circuit breaker         opened
  Fallback source queue   120ms
  MongoDB findOne         300ms
  Response serialize       30ms
```

This explains why the request took 500ms even though MongoDB reported only 20ms of execution time—queue wait and timeouts consumed the rest.

### 50.1. Structured Logging Fields

```json
{
  "service": "catalog-api",
  "requestId": "REQ-100",
  "traceId": "TRACE-100",
  "cacheName": "product-details",
  "cacheOperation": "GET",
  "cacheResult": "TIMEOUT",
  "cachePolicy": "SOURCE_FALLBACK",
  "sourceQueryShape": "products.byIdAndTenant",
  "sourceVersion": 42,
  "fallback": true,
  "elapsedMs": 250,
  "outcome": "SUCCESS"
}
```

Never log raw product keys, user IDs, tokens, or full sensitive payloads indiscriminately. Use governed hashes inside authorized traces when diagnosing hot keys.

### 50.2. Never Use Raw Keys as Metric Labels

A metric like:

```text
cache_miss_total{cache="products",key="product:P100"}
```

explodes cardinality linearly with key count. Use bounded labels for metrics and separate sampled diagnostics for top keys.

### 50.3. Clock Skew in Logs

Timestamps across hosts can skew. Reconstruct incident timelines from trace causality, source revisions, event sequences, and windowed metrics rather than trusting raw wall clocks as absolute commit order.

## 51. Cache Testing Dashboard

An effective testing dashboard tracks:

```text
[1] API traffic, success/error rates, p50/p95/p99
[2] HIT/MISS/STALE/BYPASS ratios by endpoint
[3] Cache connection errors and driver timeouts
[4] Circuit breaker states and half-open probes
[5] Origin read QPS and p95/p99
[6] Origin CPU/IO/connection saturation
[7] Fill attempts, coalesced waiters, and in-flight fills
[8] Top hot-key contributors (bounded diagnostics)
[9] Cache TTL age distributions and evictions
[10] SourceVersion lag and regressions
[11] Refresh-ahead/SWR attempts and failures
[12] Redis reconnects and cache warming progress
[13] GC pauses, thread pools, and executor queues
[14] Deploy, failover, and chaos fault markers
```

### 51.1. Compare Aligned Time Windows

When injecting a fault at minute 4, place explicit annotations on charts to separate baseline, fault onset, sustained outage, and recovery phases.

### 51.2. Track Maxima, Not Only Averages

A 99% region-wide hit ratio can conceal one broken node whose L1 invalidations stopped working. Inspect per-instance/per-region histograms and worst-case stale age.

## 52. Define PASS/FAIL Criteria Before Running Tests

Example criteria for a catalog endpoint:

```text
Given:
  2000 RPS and Redis disconnected for 60s

Requirements:
  API p99 < 500ms during fault phase.
  Source read concurrency <= 100.
  Max served stale age <= 120s.
  Source error rate < 1%.
  Cache reconnect within 30s after fault removal.
  No version regression after a newer version is observed.
```

**These thresholds are purely illustrative.** Define real limits per system SLO and capacity.

### 52.1. Never Move the Goalposts After Seeing Results

If tests show p99 = 800ms and the team quietly raises the threshold from 500ms to 1s without business sign-off, regressions go unnoticed. Lock acceptance criteria upfront and keep observations separate from SLO revisions.

### 52.2. A Performance PASS Can Still Be a Correctness FAIL

Example:

```text
API p99 = 5ms
HIT ratio = 100%
Price cache stale 30 minutes after source update
```

Latency looks spotless while business correctness fails completely.

## 53. Testing Priority-Ordered Degradation

During a cache outage, an application can prioritize:

```text
Priority 1: authorization and committed checkout
Priority 2: order status
Priority 3: product details
Priority 4: recommendations
```

Policies:

- Never let unbounded recommendation fallbacks starve order status.
- Catalog views can serve bounded stale data.
- Order status uses authoritative lookups when required.
- Payment/inventory enforces source invariants.
- Rate-limit lower-priority traffic first.
- Ensure metrics and alerts highlight real user impact.

### 53.1. Bulkheads by Workload

Separate thread pools and queues for:

```text
source-fallback-catalog
source-authoritative-checkout
background-cache-refresh
cache-warmup
```

Sharing one unbounded executor lets background warm-up steal database connections from checkout.

## 54. Multi-Layer Retry Amplification

A single source read may be retried by:

```text
Browser: 2
Gateway: 2
Java service: 3
NoSQL driver: 2
```

In the worst case, one logical user intent can multiply into roughly:

\[
2\times2\times3\times2=24
\]

attempts hitting the origin, depending on implementation.

During cache outages, retry amplification becomes especially dangerous.

### 54.1. Recommended Retry Policies

- Cache GET errors: fail fast / open circuit per budget; never retry dozens of times.
- Transient source reads: bounded retries, backoff, and admission control.
- Source write timeouts: **outcome may be unknown**; never auto-retry with a fresh ID.
- Cache SET errors: never fail a business write if the cache is non-authoritative; emit metrics and drop or rate-limit background retries.
- Background refreshes: backoff, jitter, and max concurrent refreshes.
- HTTP gateway retries: coordinate with app retries so multipliers do not stack.

### 54.2. Measure Attempts per Intent

Useful counters:

```text
cache_attempts_total
source_attempts_total
logical_read_requests_total
business_operations_total
retry_reason_total
```

Never add metrics of different units together as if they all counted Orders.

## 55. Anti-Patterns to Avoid

| Anti-pattern | Why it is wrong | Better alternative |
| --- | --- | --- |
| Testing only HIT paths | Misses outages and stampedes | Test MISS/STALE/ERROR/recovery |
| Reading cache to verify cache | Same potentially stale source | Authoritative source oracle/version |
| Short TTL guarantees consistency | Races and lag remain | Invalidation/version guards |
| `DEL` cache eliminates all races | Delayed reader fills stale value after DEL | Generation/version protocol |
| L1 needs no invalidation after Redis delete | Each JVM holds local entries | Multi-layer invalidation tests |
| Negative cache without TTL | Newly created items stay hidden | Bounded negative TTL / invalidation |
| Cache error = `NOT_FOUND` | Hides real entities | Distinct error classification |
| Redis down -> all reads hit DB | Massive origin amplification | Bulkheads/circuits/SWR/rate limits |
| Redis PING OK means cache is warm | Keyspace may be empty | Readiness and warm-up metrics |
| Open 100% traffic immediately on Redis recovery | Reconnect/refill storm | Staged traffic ramp |
| Adding TTL jitter stops single-key stampedes | Hot key still suffers concurrent herd | Single-flight/SWR |
| Local single-flight guarantees 1 cluster load | Every JVM still loads once | Distributed coordination / capacity caps |
| Distributed lock TTL equals fencing | Stale worker can still overwrite | Version checks / fencing tokens |
| All stale responses are fine | Prices, money, permissions have invariants | Per-domain data policies |
| SWR extends staleness forever | Unbounded incorrect data | Absolute staleness deadline |
| Unbounded refresh-ahead | Background overload | Bounded refresh / jitter |
| Testing solely with `Thread.sleep` | Flaky, misses exact convergence | Fake clocks / eventually assertions |
| Load tests with uniform keys | Fails to model hot-key herds | Skewed/hot-key scenarios |
| Tracking only HIT ratio | Masks bursts and MISS amplification | Track origin QPS / fill concurrency |
| Tracking only p99 | Masks wrong-version responses | Track correctness metrics |
| Using raw keys as metric labels | High cardinality / PII leaks | Bounded tags |
| Charging payments from stale price fallback | Financial errors | Authoritative quotes/payments |
| Retrying failed writes with new IDs | Duplicate side effects | Idempotency / outcome lookup |
| Unthrottled cache warm-up | Saturates origin | Rate caps / staged rollout |
| Invalidating caches from Search | Search can lag behind source | Authoritative events/versions |
| Deleting source while leaving L1 PII forever | Privacy violation | End-to-end delete propagation |
| Inferring Cluster failover from standalone Redis | Different topology behavior | Staging/cluster chaos tests |
| Serializer bugs causing 100% instant MISSes | Origin avalanche | Rollout staging / backoff / warm-up |
| Measuring recovery SLO only until PING OK | Ignores API stability | Full service recovery metrics |

## 56. Runbook: Cache Staleness Exceeding Limits

**Symptom:** API keeps returning old versions minutes after source updates.

1. Identify the affected record/aggregate and its authoritative version.
2. Query the source via the appropriate consistency/read path.
3. Inspect L1/L2 caches, TTLs, and key namespaces.
4. Inspect the invalidation pipeline: outbox, CDC, broker, consumers.
5. Check DLQs, consumer offsets, retries, and delivery lag.
6. Check for reader-fill-after-writer-delete races.
7. Check version guards and schema serialization.
8. Separate host clock skew from source version ordering.
9. For sensitive/critical data, mitigate via cache bypass or disabling staleness per policy.
10. Remediate via targeted invalidation or versioned repair.
11. Verify all nodes and regions return the expected version.
12. Add automated regression tests for the root cause.

Never indiscriminately wipe the entire production Redis cache just to fix **one stale key** if doing so risks an avalanche.

## 57. Runbook: Redis Connection Outage

**Symptom:** cache timeouts surge, p99 degrades, source QPS climbs.

1. Pinpoint whether the issue is network, DNS, TLS, auth, pooling, or Redis server.
2. Inspect cache circuit breaker state and timeout budgets.
3. Check source fallback concurrency and queues.
4. Shield the origin via rate limits/bulkheads if nearing saturation.
5. Enable bounded stale serving on approved endpoints.
6. Inspect cluster topology/failover state and client retry behavior.
7. Check driver reconnect loops and DNS caching.
8. Once Redis stabilizes, ramp traffic back smoothly.
9. Warm hot keys under strict rate budgets.
10. Confirm origin QPS, p99, and cache hit ratio stabilize.
11. Confirm no invalidations or version updates were dropped.
12. Document root cause, time-to-detect, and time-to-recover.

**Never declare full recovery** the instant Redis PING succeeds if the API still misses heavily or the origin remains throttled.

## 58. Runbook: Stampede and Cache Avalanche

**Symptom:** at a TTL boundary, origin read QPS jumps, cache MISSes spike, and p99 rises.

1. Identify whether a single hot key or many keys expired.
2. Inspect TTL distributions and recent deploys, flushes, or restarts.
3. Measure max concurrent fills per key.
4. Measure origin read amplification.
5. Verify local and distributed single-flight behavior.
6. Check for overlapping background refreshes.
7. For single hot keys, evaluate SWR, single-flight, or refresh-ahead.
8. For cohorts of keys, apply TTL jitter and staged warm-up.
9. Cap origin concurrency and queues.
10. Add bounded cache rebuild/backfill controls.
11. Test refresh failure handling and stale overwrite protection.
12. Re-run load tests using realistic hot-set distributions.

### 58.1. When to Skip Distributed Locks

When instance count is modest, origin reads are cheap, and local single-flight already caps amplification safely, adding distributed locks introduces needless complexity and lease races. Choose based on measured load and correctness needs.

## 59. Step-by-Step Workflow for Designing Comprehensive Tests

### Step 1 — Classify Data Domains

Mark which endpoints allow staleness and their upper limits, and which require authoritative checks.

### Step 2 — Map All Cache Tiers

Diagram JVM L1, Redis L2, CDN/edge, origin, and derived stores, noting each layer's TTL and invalidation mechanism.

### Step 3 — Define the Test Oracle

Use source versions/commit records, diagnostic headers, and correctness assertions—never verify the cache against itself.

### Step 4 — Select Failure Modes

Update/delete races, cache timeouts, partial disconnects, cold restarts, synchronized TTLs, hot keys, and negative-key bursts.

### Step 5 — Model Workloads

Specify RPS, concurrency, key skew, read/write mix, source latency, instance counts, and regions.

### Step 6 — Choose Protections

Single-flight, SWR/SIE, TTL jitter, version guards, warm-up throttling, circuit breakers, and bulkheads.

### Step 7 — Lock PASS/FAIL Criteria Upfront

Origin QPS caps, p99, max stale age, zero version regressions, error rates, and recovery time.

### Step 8 — Capture Warm/Cold Baselines

Record steady state before injecting faults.

### Step 9 — Inject and Remove Faults Cleanly

Measure before, during, and after the fault, including full recovery.

### Step 10 — Separate Correctness from Performance Analysis

A run can pass performance checks while failing correctness, or vice versa.

### Step 11 — Test Concurrency Deterministically

Use explicit barriers and version guards instead of arbitrary sleeps.

### Step 12 — Reconcile State Post-Test

Check cache/source mismatches, tombstones, leaked locks/refreshes, and resource leaks.

### Step 13 — Record Reproducible Configurations

App versions, driver/server versions, TTL policies, key distributions, fixtures, fault timing, and resource limits.

### Step 14 — Handle Regressions Properly

If a change lowers MISS rates at the cost of higher staleness, weigh the domain trade-off—never judge success by HIT ratio alone.

## 60. Pre-Release Checklist

- **Is there documented classification of where staleness is allowed?**
- **Are freshness/staleness limits defined by version or elapsed time?**
- **Do cache entries store source versions/generations where needed?**
- **Are reader-fills-v1-after-v2-invalidation races tested?**
- **Are both L1/L2 tiers and multiple regions tested?**
- **Do negative caches enforce bounded TTLs and proper invalidation?**
- **Are rolling upgrades tested across serializer/schema changes?**
- **Are Redis GET errors and SET errors handled distinctly?**
- **Do cache outages enforce bounded origin fallbacks?**
- **Are circuit breakers and bulkheads properly tuned?**
- **Are both fault onset and recovery phases tested?**
- **Is cold-cache recovery warmed gradually after Redis restarts?**
- **Are hot-key stampedes protected by single-flight/SWR/refresh-ahead where needed?**
- **Are multi-key avalanches mitigated with TTL jitter or staggered expiry?**
- **Does TTL jitter stay strictly within freshness bounds?**
- **Do distributed locks use fencing/version protection when required?**
- **Are overlapping refreshes blocked from stale overwrites?**
- **Are cache MISSes prevented from triggering unbounded source scans?**
- **Are Redis Cluster/Sentinel/failover topologies tested directly?**
- **Are monetary, inventory, and permission decisions isolated from stale caches?**
- **Do source deletions/tombstones stay purged against stale refreshes?**
- **Do metrics capture HIT/MISS/STALE, source amplification, and fill concurrency?**
- **Are stale age and version regressions tracked?**
- **Do dashboards correlate p99 with origin saturation simultaneously?**
- **Are raw cache keys and user IDs excluded from metric labels?**
- **Do fault-injection tests cover network timeouts, packet loss, and crashes?**
- **Are concurrent bursts at TTL boundaries tested?**
- **Are SLO acceptance criteria and recovery runbooks documented?**
- **Is there a rollback/bypass/disable-stale plan if a release misbehaves?**

## 61. Hands-On Exercises

### Exercise 1 — TTL and Freshness

An entry has a 10-minute TTL, yet products must reflect source updates within 30 seconds.

**Question:** Can a 10-minute TTL alone meet this requirement?

**Hint:** No. Pair with invalidation, refreshes, or version checks to guarantee bounded freshness.

### Exercise 2 — Acceptable Cache Staleness

An app displays article recommendations. The source goes down for 20 seconds while cache holds a 15-second-old snapshot.

**Question:** Can stale data be served?

**Hint:** Depends on the business stale-if-error window; enforce caps and observability.

### Exercise 3 — Access Permissions

An account was just revoked, yet the cache still holds `ACTIVE` for 5 minutes.

**Question:** Should access be granted on a cache HIT?

**Hint:** No if the security contract mandates prompt revocation; use authoritative checks, fail-closed policies, or fast revocation propagation.

### Exercise 4 — Fill Race

A reader fetches v1 from the source, a writer commits v2 and runs `DEL` on the cache, and then the reader executes `SET v1`.

**Question:** Why is `DEL` alone insufficient?

**Hint:** Delayed readers can refill stale values after invalidation; add generation/version guards or another protocol.

### Exercise 5 — Version Check on an Empty Key

Entry v1 was deleted via `DEL`, and an older reader writes v1 into the empty key.

**Question:** Does "write only if version >= current cached entry" prevent this?

**Hint:** Not necessarily, because no v2 marker remains; independent generation/version metadata is required.

### Exercise 6 — Negative Cache

P999 returns `NOT_FOUND` and gets negative-cached. Moments later, the source creates P999.

**Question:** What must be tested?

**Hint:** Negative cache invalidation/TTL and read-your-writes guarantees if required.

### Exercise 7 — L1/L2

Redis holds v2 while JVM L1 still holds v1.

**Question:** Does testing Redis alone prove the API serves fresh data?

**Hint:** No. Verify the full read path across every app node.

### Exercise 8 — Cache Outage

Redis disconnects; origin baseline is 100 RPS while API receives 10,000 RPS.

**Question:** How much can unbounded fallback amplify origin load?

**Hint:** Up to roughly 100× when every request falls through to the source.

### Exercise 9 — Error vs. MISS

Redis times out; the app caches a `NOT_FOUND` marker.

**Question:** What is wrong here?

**Hint:** Connection errors never prove non-existence and will poison cache responses.

### Exercise 10 — Circuit Breaker

Redis goes down, yet every request spends 10 seconds trying GET before the circuit trips open.

**Question:** Does the breaker fix latency for those initial requests?

**Hint:** No; tighten cache timeouts and failure thresholds alongside it.

### Exercise 11 — Bulkhead

1,000 concurrent requests fall back to a source pool rated safely for at most 100.

**Question:** What protection is needed?

**Hint:** Bounded concurrency, bounded queues/rate limits, and traffic prioritization.

### Exercise 12 — Stampede

A hot key gets 5,000 req/s, source loads take 200ms, and no coalescing exists.

**Question:** Roughly how many concurrent misses occur in a simple model?

**Hint:** About `5000 × 0.2 = 1000`.

### Exercise 13 — Single-Flight

100 calls for one key inside a JVM trigger only one source loader call.

**Question:** Does that guarantee only one source load across 20 JVMs?

**Hint:** No, local single-flight operates per JVM instance only.

### Exercise 14 — TTL Jitter

100,000 keys are written in the same second with a 600s TTL.

**Question:** Why might origin QPS spike at second 600?

**Hint:** Synchronized expiration / avalanche; stagger TTLs within acceptable staleness limits.

### Exercise 15 — Jitter and Correctness

Business max staleness is 60s, while TTL jitter generates TTLs from 60–90s.

**Question:** What is the issue?

**Hint:** TTLs exceed the contractual cap; use invalidation or subtract jitter so TTL never exceeds max staleness.

### Exercise 16 — SWR

An entry has been stale for 30s, 1,000 readers arrive, and a source refresh takes 200ms.

**Question:** What behavior should you assert?

**Hint:** Serve stale if policy allows, coalesce into bounded refreshes, and never launch 1,000 concurrent loaders.

### Exercise 17 — Expired SWR Window

An entry has passed `staleUntil` while the source remains unavailable.

**Question:** May you keep resetting the stale deadline endlessly?

**Hint:** No when contracts enforce a bound; fail safely or bypass per policy.

### Exercise 18 — Refresh-Ahead

Nobody reads a key, yet a worker refreshes it every second.

**Question:** What is the problem?

**Hint:** Wasted source reads; restrict refresh-ahead to hot keys with capped schedules.

### Exercise 19 — Cold Cache

Redis restarts, responds `OK` to PING, yet has a 0% HIT ratio.

**Question:** Can the system be declared fully recovered?

**Hint:** Not yet; inspect warm-up progress, origin load, and API p99.

### Exercise 20 — Redis Cluster

One Redis Cluster node drops while 80% of keys remain readable.

**Question:** Should this be classified as a 100% Redis outage?

**Hint:** No; it is a partial outage requiring slot/routing/failover tests tailored to topology.

### Exercise 21 — Uniform Load Tests vs. Hot Keys

A load test sends one million unique keys, each requested once.

**Question:** Does it test stampedes on P100?

**Hint:** No; test skewed traffic and concurrent bursts on shared hot keys.

### Exercise 22 — HIT Ratio

HIT ratio is 99.9%, yet the remaining misses trigger 30,000 source reads in 1 second.

**Question:** What is the dashboard missing?

**Hint:** Peak miss RPS, origin QPS, fill concurrency, p99, and saturation metrics.

### Exercise 23 — Performance vs. Correctness

Cache API p99 is 5ms, yet prices lag 20 minutes behind updates.

**Question:** Does the test pass?

**Hint:** No if the freshness contract requires convergence faster than 20 minutes.

### Exercise 24 — Fake Clocks

A test uses `Clock.fixed` to advance past `freshUntil`.

**Question:** Does Redis automatically expire keys based on the fake Java clock?

**Hint:** No; test real Redis server TTLs with separate integration tests.

### Exercise 25 — Failed Loaders

A single-flight loader throws an exception and fails to remove the `inFlight` entry.

**Question:** What happens next?

**Hint:** Subsequent callers stay stuck receiving the cached failure forever; fix cleanup and retry policies.

### Exercise 26 — Source Overload

Redis disconnects, and fallback requests push MongoDB CPU to 100%.

**Question:** Where should fixes focus first?

**Hint:** Admission control, bulkheads, circuits, and miss-path query tuning—not merely aggressive Redis reconnects.

### Exercise 27 — Source Updates Mid-Warmup

Snapshot v1 warms Redis after the source already committed v2.

**Question:** What is the risk?

**Hint:** Warm-up writes stale state; use versioned writes and CDC catch-up.

### Exercise 28 — Delete Propagation

A user record is deleted at the source, while L1 caches retain PII.

**Question:** What needs verification?

**Hint:** Cross-tier invalidation, TTL/retention caps, and preventing stale refreshes from resurrecting deleted data.

### Exercise 29 — Recovery Metrics

Redis has reconnected, yet source QPS remains elevated and p99 has not recovered.

**Question:** Has the recovery SLO been met?

**Hint:** Likely not; define recovery completion by end-to-end stability rather than PING alone.

### Exercise 30 — End-to-End Design

A Java API runs Caffeine L1, Redis L2, and a MongoDB source across 20 instances at 10,000 req/s, with 60% of traffic targeting 20 hot products. A flash campaign changes prices and sells out inventory in seconds.

**Question:** Propose freshness policies, authoritative checkout design, tests for stale updates/deletes, Redis outages, stampedes, jitter, source fallback budgets, metrics, and canary rollouts.

**Hint:** Separate display prices from checkout quotes; enforce version-aware L1/L2 entries; track stable source revisions; invalidate via CDC/outbox; limit SWR to safe fields; combine local single-flight with bounded source reads; constrain TTL jitter inside staleness limits; test Redis failover; monitor backend amplification, p99, version regressions, and replay-safe deletes.

## 62. References and Further Reading

When implementing in production, consult official documentation matching **your exact cache, client, and framework versions**:

- Redis key expiration: https://redis.io/docs/latest/commands/expire/
- Redis `SET` and `NX`/`PX` options: https://redis.io/docs/latest/commands/set/
- Redis `SCAN`: https://redis.io/docs/latest/commands/scan/
- Redis Cluster specification: https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/
- Redis monitoring: https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/
- Caffeine Java caching library: https://github.com/ben-manes/caffeine
- Spring caching abstraction: https://docs.spring.io/spring-framework/reference/integration/cache.html
- Lettuce Redis Java client: https://redis.github.io/lettuce/
- Testcontainers Java: https://java.testcontainers.org/
- Toxiproxy project: https://github.com/Shopify/toxiproxy
- Micrometer observability: https://docs.micrometer.io/micrometer/reference/
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- HTTP cache control background: https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Cache-Control

These links provide additional background. Code snippets in this lesson illustrate test design rather than replacing verification of versions, licenses, topologies, and security policies in real projects.

## 63. Conclusion

**Cache testing must verify how the system fails, not just how fast it runs when healthy.** Cached entries can turn stale after updates or deletes; Redis can lose connectivity while the origin stays up; and TTL expirations can send waves of concurrent queries crashing into the source.

The three core testing pillars are:

1. **Stale caches:** use authoritative sources and revisions as oracles, testing delayed invalidations, reader-fill races, L1/L2 staleness, and domain freshness bounds.
2. **Cache disconnects:** inject phased timeouts, disconnects, and failovers while measuring p99, source amplification, stale fallbacks, circuit breakers, bulkheads, and recovery.
3. **Stampeding reloads:** drive hot-key and TTL-cohort bursts to prove single-flight, SWR, refresh-ahead, and TTL jitter curb load without introducing wrong data or unbounded staleness.

A trustworthy caching architecture **preserves business invariants, bounds allowed staleness, stops failures from cascading into the source database, and recovers cleanly even when the entire cache turns into a MISS**. High HIT ratios are welcome, yet never more important than serving accurate data and staying resilient when the cache can no longer help.
