# Measuring Data Freshness and Detected Version Mismatches

## 1. A Fast Cache Hit Can Still Return Stale Data — or Wrong Data

A Spring Boot application displays a product price:

```text
10:00:00.000  DB COMMIT price SKU-42 = 100.000, revision=17
10:00:00.020  Redis L2 caches revision=17
10:00:00.030  Caffeine L1 caches revision=17
10:00:02.000  DB COMMIT new price = 90.000, revision=18
10:00:02.050  Outbox has not yet delivered PriceChanged(revision=18)
10:00:03.000  API returns price 100.000 from Caffeine, latency 1ms
10:00:03.100  Outbox event arrives; application detects cache revision=17 < 18
```

A dashboard measuring only `cache.hit=1` and `cache.latency=1ms` reports "the system is super fast." Yet users saw an outdated price for at least one second after the source changed. If that price were used to finalize a transaction instead of verifying the current quote/price, low latency would have zero value.

Conversely, a cache holding a document unchanged for two hours **is not necessarily stale**. The snapshot may be old in load time yet still match the latest version in the source. Therefore, cache observability must distinguish **snapshot age**, **update propagation lag**, **policy validity**, and **detected version mismatches**.

This lesson belongs to the **Observability** chapter of the **DATA_CACHING** module: learning to design caches that reduce latency and source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede protection, and distributed caching; applying Caffeine, Redis, and Spring Cache; and then measuring operational effectiveness. It focuses on measuring **what users actually receive**, not just whether Redis and Caffeine are healthy.

After this lesson, you will be able to:

1. Clearly define types of **freshness**, **age**, **propagation lag**, **version mismatch**, and what each metric can prove.
2. Design a **versioned cache envelope** and mechanisms to learn source versions when comparisons are needed.
3. Measure **checks, detected version mismatches, rejected mismatches, and allowed stale serves** without mixing denominators.
4. Instrument Spring Cache, Caffeine L1, Redis L2, loaders, and events/outbox with Micrometer/Prometheus/OpenTelemetry where appropriate.
5. Define **freshness SLIs/SLOs**, alerts based on histograms/tails, and business-priority trade-offs.
6. Test delayed invalidation, stale fills, out-of-order events, replica lag, and clock errors.
7. Build dashboards and runbooks distinguishing a real cache bug from measurement drift.

## 2. Observation Boundary Diagram

```mermaid
flowchart TD
    WR["Writer / Admin"] --> DB["Authoritative source DB"]
    DB --> OB["Transactional outbox"]
    OB --> BUS["Message broker / consumer"]
    BUS --> INV["Invalidation or revision floor"]
    INV --> L2["Redis L2"]
    INV --> L1["Caffeine L1 on each pod"]
    REQ["Client request"] --> API["Spring API"]
    API --> L1
    L1 -->|Miss| L2
    L2 -->|Miss| LOAD["Origin loader"]
    LOAD --> DB
    API --> MET["Read-decision telemetry"]
    OB --> MET
    BUS --> MET
    INV --> MET
    L1 --> MET
    L2 --> MET
    MET --> OBS["Metrics + traces + logs + dashboard"]
```

Good telemetry must track at least two axes:

- **Write propagation:** when did the source commit a new revision, where is the event, and do L1/L2 know the new revision yet?
- **Read correctness:** what cache version did a request see, what checks ran, which version reached the client, and based on what evidence?

Consumer receipt of an event does not prove **every pod** invalidated L1. Even Redis holding the new value does not prove the request returned it: Spring may have hit Caffeine first.

## 3. Measurement Glossary: Do Not Call Everything "Freshness"

| Term | Definition | What you need | Note |
| --- | --- | --- | --- |
| **Snapshot age** | `servedAt - snapshot.loadedAt` | Cache load timestamp | An old entry is not automatically wrong |
| **Data committed age** | `servedAt - snapshot.sourceCommittedAt` | Commit timestamp of the served version | Not equal to lag behind the latest version |
| **Propagation lag** | `cacheObservedAt - sourceCommittedAt` for a **new revision** | Source timestamp and receive/applied time | Measured per stage; must match exact revision |
| **Revision gap** | Comparing `servedRevision` with `latestKnownRevision` for the **same logical key/epoch** | Reliable current revision reference | Numeric gap does not automatically equal stale duration |
| **Mismatch detection count** | Checks finding a revision failing requirements | Checks actually executed | Does not equal requests exposed to stale data |
| **Mismatch rejected count** | Times readers rejected a cached value for wrong revision | Decision at read boundary | Can completely block stale responses |
| **Stale served count** | Responses returning snapshots failing freshness rules when policy permits | Read outcome | Cannot be inferred from cache hits |
| **Fresh response rate** | Responses meeting freshness contract / responses in same class | Final outcome | Must state the freshness contract |
| **Invalidation lag** | Time from source commit until cache/region receives new invalidation | Commit + apply timestamps | Per pod/tier, not one global number |
| **Source verification lag** | Age since last confirming source and snapshot match | Last successful revalidation timestamp | Not proof that "no writes occurred" since then |

### 3.1. Important Example: Large Age Yet Still Fresh

```text
Catalog item A has not changed since 09:00.
Redis snapshot loadedAt=09:01; now=11:01.
Current source revision=10; cached revision=10.
Snapshot age=2 hours; revision mismatch=false.
```

If policy allows serving unchanged data once verified and the hard freshness budget does not force a reload, the entry has the **right version** despite its high age. Conversely, if data has a 5-minute maximum verification bound, it can be **policy-expired** even while matching the DB's current revision. Thus:

**"Right version" and "permitted for use right now" are two separate conditions.**

### 3.2. Small Age Yet Already Stale

```text
DB primary revision=22.
Read replica is at revision=21.
Redis was just filled from the replica at 11:00:00.
Now=11:00:01.
```

Snapshot age is only one second, yet the data is already **one revision behind** the primary. Setting `loadedAt=now` when filling from a lagging replica does not make the data fresh.

### 3.3. "Stale" Always Needs a Reference Contract

There are at least three questions:

1. **Against latest source:** is the cached revision behind the latest committed revision?
2. **Against reader requirement:** does the cached revision meet `minRequiredRevision`, epoch, and hard age?
3. **Against business contract:** is a read-only report allowed to display "as of 5 minutes ago"?

A response can be `stale_allowed` by business policy yet still **invalid** for checkout or authorization. Never aggregate them into a single "cache success" counter.

## 4. Versions Must Share a Comparison Scope

You cannot arbitrarily subtract two revisions from different tables, tenants, or sources.

```text
tenant-A/sku-42/priceList-vn: revision 18
tenant-B/sku-42/priceList-vn: revision 22
tenant-A/sku-42/inventory-hcm: revision 481
```

These revisions do not belong to the same update sequence; `22 - 18 = 4` **does not mean four updates behind** and is meaningless between tenant A and B.

### 4.1. Revision Namespace Model

A sufficiently explicit identity:

```text
resourceType
tenantId
logicalResourceId
variant (price list, locale, warehouse, segment...)
sourceRevision
generation or epoch when changing data sources / resetting sequences
```

If an SKU changes both price and promotion, two separate revisions may be required. If a query joins multiple tables, **one Product revision does not automatically represent the whole query result**.

### 4.2. Monotonic Revisions Do Not Mean One Unit Equals One Write

When revisions come from a DB sequence, values can skip numbers due to rollbacks, batching, or sharding. `current=200, cached=150` proves only that the cached revision is lower, not that **50 successful writes** occurred. With UUIDs, content hashes, or version vectors, compare per their own semantics—never subtract.

### 4.3. Epoch/Generation When Switching Sources

Suppose you migrate data to a new cluster whose revisions restart at 1. Comparing raw numbers makes an old revision 90 snapshot look "newer" than the new source's revision 1. Attach `epoch=2` and compare epochs before comparing revisions within an epoch. Any sequence reset requires migration/invalidation design, never arbitrarily lowering floors.

## 5. A Cache Envelope Rich Enough for Measurement and Decisions

```json
{
  "keySchemaVersion": 3,
  "tenantId": "tenant-A",
  "logicalKey": "price:SKU-42:retail-vn",
  "sourceEpoch": 2,
  "sourceRevision": 18,
  "sourceCommittedAt": "2026-12-05T03:00:02Z",
  "loadedAt": "2026-12-05T03:00:02.250Z",
  "freshUntil": "2026-12-05T03:00:32Z",
  "staleUntil": "2026-12-05T03:02:02Z",
  "payload": {
    "sku": "SKU-42",
    "currency": "VND",
    "displayPrice": "90000"
  }
}
```

Entries can also keep `verifiedAt` when validated against a source, `etag`, filter version, or `businessValidUntil`. Do not bloat every cache with metadata that serves no contract or measurement need. **Never store secrets, bearer tokens, or unnecessary PII in envelopes** just for debugging.

### 5.1. Four Timestamps, Four Purposes

```text
sourceCommittedAt   when the data was committed at the source (if obtainable)
loadedAt            when the loader read/placed the snapshot into cache
cachePublishedAt    when the cache layer acknowledged put completion
servedAt            when the API decided/wrote the response to the user
```

Never call `loadedAt` `sourceCommittedAt`. A sync job running 5 minutes behind can write an old snapshot into cache right now; `loadedAt` will look fresh while `sourceCommittedAt` reveals the version was committed long ago.

### 5.2. Ensure Metadata Matches the Payload

If an envelope claims revision 18 while carrying revision 17's payload, every version-check counter will **falsely report green**. Serialize snapshot and metadata as one atomic unit; never fetch the revision in one query and the body in another without a consistency contract. Use transaction snapshots, optimistic versioning, or a dedicated read model.

### 5.3. Not Every Source Exposes Accurate `sourceCommittedAt`

JPA `@Version` provides a version counter; it **does not automatically provide the true commit timestamp**. Application-set `updatedAt` assigned before `COMMIT` is not guaranteed to be the commit timestamp either. To measure accurately from DB commit, use DB commit timestamps/LSNs/events, or clearly label `updatedAt` as a domain timestamp. **Never fabricate precision the system lacks.**

## 6. Write → Outbox → Cache Pipeline: Measuring Each Hop

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB primary
    participant O as Outbox dispatcher
    participant C as Cache consumer
    participant R as API reader
    W->>DB: Update K rev=19 + outbox event
    DB-->>W: COMMIT at t0
    O->>DB: Poll outbox at t1
    DB-->>O: PriceChanged(rev=19)
    O->>C: Publish event at t2
    C->>C: Invalidate/advance floor at t3
    R->>C: GET at t4
    C-->>R: rev=19 or miss
```

Metrics:

```text
outbox_discovery_lag  = t1 - t0
event_delivery_lag    = t3 - t2
full_invalidation_lag = t3 - t0
read_visibility_lag   = first proven read of rev>=19 - t0
```

**Do not assume all of these quantities are equally exact.** If you only have `eventOccurredAt` recorded by the producer before commit, `consumerReceivedAt - eventOccurredAt` is not true commit-to-visible lag. Across different hosts for writer and consumer, clock skew can produce negative or distorted durations. Use monotonic clocks for elapsed time **within one process**, and synchronized clocks or sequence watermarks across processes.

### 6.1. Invalidating Does Not Guarantee the New Revision Will Load

A successful `Redis DEL` at `t3` only says that specific copy was removed; it does not guarantee:

- Every Caffeine L1 pod received the notification.
- An older in-flight loader won't `PUT revision=18` back.
- Source read replicas have caught up to revision 19.
- Subsequent API requests won't hit a CDN with an old response.

Hence you need two telemetry groups: **events/invalidations** and **response versions**.

### 6.2. Count Invalidations, Do Not Treat Them as Stale Observations

Receiving `PriceChanged(19)` does not prove any request ever saw revision 18. A revision mismatch can also be **detected and blocked before returning a response**. Never increment `stale_served` merely because a cache entry was invalidated.

## 7. Instrumentation Points Inside a Read Request

Read path with Caffeine L1, Redis L2, and source:

```mermaid
flowchart TD
    A["Request + minRevision"] --> B["L1 lookup"]
    B -->|hit| V1["Validate schema/tenant/epoch/revision/age"]
    B -->|miss| C["L2 Redis GET"]
    C -->|hit| V2["Validate version/age"]
    C -->|miss/timeout| D["Origin load with deadline"]
    V1 -->|usable| R["Return with outcome fresh/stale allowed"]
    V1 -->|rejected| C
    V2 -->|usable| R
    V2 -->|rejected| D
    D --> F["Version-safe cache publish"]
    F --> R
    D -->|failed| G["Fallback per domain / reject"]
    V1 --> M["Metrics and trace"]
    V2 --> M
    D --> M
    F --> M
    R --> M
    G --> M
```

**Each check** can emit an outcome, and one request can check both L1 and L2. Therefore, `checks_total` does not equal `requests_total`. To know what users actually saw, add a **response-level outcome** at the end.

### 7.1. Outcomes to Separate

| Outcome | When does it happen? | Counts as an error? |
| --- | --- | --- |
| `fresh_hit` | Cache has a snapshot meeting freshness policy | Cache success |
| `miss` | No entry found | Not a mismatch |
| `expired` | Entry exceeded fresh/hard age | Freshness rule issue; not always version mismatch |
| `version_mismatch` | Version fails reference in the same scope | Mismatch detected |
| `epoch_mismatch` | Cache belongs to an older generation | Namespace mismatch detected |
| `schema_mismatch` | Representation unusable | Compatibility error, not necessarily stale source |
| `stale_allowed` | Old snapshot served per degraded business policy | Bounded success |
| `stale_rejected` | Old copy existed but policy disallowed serving | Stale blocked |
| `source_loaded` | Fresh data fetched from source | Source success |
| `timeout` | Cache/source did not finish within budget | Infrastructure error/timeout |
| `unknown_freshness` | Insufficient evidence to compare against source | Must not default to strong fresh |

### 7.2. Never Use Errors to Fake "No Data"

A Redis timeout differs from a Redis miss; a source timeout differs from `NOT_FOUND`. If an error handler converts exceptions into null and writes a 30-second negative cache, dashboards report "valid misses" during an infrastructure outage. Classify each hop accurately.

### 7.3. Record Both **Served** and **Rejected** States

Scenario:

```text
GET cache rev=18
known minRevision=19
reject cache rev=18
load source rev=19
return rev=19
```

Proper metrics:

```text
version_mismatch_detected_total += 1
version_mismatch_rejected_total += 1
response_outcome_total{result="fresh"} += 1
stale_response_served_total += 0
```

If a dashboard calls this detection "one stale serve", it triggers false alarms and hides that **the system successfully blocked stale data**.

## 8. "Latest Known" Differs from "Latest Authoritative"

Reading `knownRevisionFloor=19` from a local cache means the service **knows** at least version 19 exists. Yet if DB already committed revision 20 and the event hasn't arrived, the floor remains 19. Comparing cached 19 against floor 19 reports "no mismatch detected"—which **does not prove the cache equals the latest DB**.

```text
DB primary:          revision 20
Outbox event lag:    revision 20 pending
Redis floor:         revision 19
Caffeine cached:     revision 19
Reader checks:       19 >= 19 -> pass
Actual vs primary:   19 < 20 -> undetected staleness
```

### 8.1. Three Levels of Evidence

1. **Rule-based freshness:** snapshot is within TTL/soft limit. Cheap; does not check whether newer writes occurred.
2. **Known watermark freshness:** snapshot meets known revision/generation. Blocks known mismatches; depends on propagation speed.
3. **Authoritative verification:** compared against the latest revision from a trusted source at a defined consistency point, or finalized via transaction/quote. More expensive, but proves more.

Never name a metric `is_latest=true` if it is merely inferred from TTL. Name metrics after **actual evidence**, such as `meets_known_revision_floor`.

### 8.2. Version Floor Lost on Failover

If a Redis failover reverts the floor to 19 while the source is at 20, revision checks can produce false negatives. For critical data, the read path needs authoritative verification, durable watermarks/replay, or fail-closed behavior when a fresh floor cannot be proven. A counter never substitutes for a consistency guarantee.

## 9. Defining Version Mismatch Detection Counters

A useful metric must define its **counting unit**:

```text
cache_version_check_total
cache_version_mismatch_detected_total
cache_version_mismatch_rejected_total
cache_version_mismatch_served_total
response_served_total
stale_response_served_total
cache_version_verification_unknown_total
```

Recommendations:

- `check_total`: **one comparison** between a candidate entry and a valid reference on the same logical key; one request may perform multiple checks.
- `mismatch_detected_total`: a check finding the cache version below floor, different epoch, or conflicting per definition.
- `mismatch_rejected_total`: mismatch candidate blocked from being used as the result.
- `mismatch_served_total`: increments only when the final response actually returns a snapshot **known to have the wrong version** under an allowed mode; for many systems the target is 0.
- `stale_response_served_total`: response permitted to return data failing fresh rules, such as past soft TTL without **proven version mismatch**.
- `verification_unknown_total`: unable to verify reference; **must never silently count as a match**.

### 9.1. Denominators Must Not Be Arbitrary

```text
Detection rate (over checked candidates):
  mismatched_checks / checked_candidates

Rejected mismatch rate (over detected mismatches):
  mismatches_rejected / mismatches_detected

Stale served rate (over responses in scope):
  stale_responses / eligible_responses

Verification coverage:
  verified_responses / responses_in_scope
```

If you check only 1% of requests and report `mismatches_detected / all_requests` as the "stale rate", the number will be artificially low. Sampling needs metadata and coverage reporting—never treat unchecked hits as matches.

### 9.2. One Request Can Have Multiple Mismatches

```text
Request 1:
  L1 rev=16 < floor 18 -> mismatch
  L2 rev=17 < floor 18 -> mismatch
  DB rev=18 -> response fresh
```

At check level that is **2 detections**; at request level **1 request with mismatch**; at response level **0 stale responses**. If you need all three, keep separate counters instead of merging them and guessing later.

## 10. Checking Version in Context and Emitting an Explicit Outcome

A revision check must know the **key scope/epoch and reference origin**. Java example:

```java
import java.util.Objects;

record CacheVersion(
    String tenantId,
    String logicalKey,
    long epoch,
    long revision
) {}

record RevisionFloor(
    String tenantId,
    String logicalKey,
    long epoch,
    long minRequiredRevision
) {}

enum VersionCheckOutcome {
    MEETS_KNOWN_FLOOR,
    BELOW_KNOWN_FLOOR,
    EPOCH_MISMATCH,
    SCOPE_MISMATCH,
    UNKNOWN_REFERENCE
}

final class VersionChecks {
    static VersionCheckOutcome check(
            CacheVersion candidate, RevisionFloor floor) {
        Objects.requireNonNull(candidate);
        if (floor == null) {
            return VersionCheckOutcome.UNKNOWN_REFERENCE;
        }
        if (!candidate.tenantId().equals(floor.tenantId())
                || !candidate.logicalKey().equals(floor.logicalKey())) {
            return VersionCheckOutcome.SCOPE_MISMATCH;
        }
        if (candidate.epoch() != floor.epoch()) {
            return VersionCheckOutcome.EPOCH_MISMATCH;
        }
        return candidate.revision() < floor.minRequiredRevision()
            ? VersionCheckOutcome.BELOW_KNOWN_FLOOR
            : VersionCheckOutcome.MEETS_KNOWN_FLOOR;
    }
}
```

`MEETS_KNOWN_FLOOR` means only **not below a known floor**—it does not prove equality with the latest DB revision. It also does not check schema, identity/signature, TTL, tenant authorization, or business validity; pair it with policy checks at the read boundary.

### 10.1. Scope Mismatch Is Not Just "Stale"

Cache key `tenant-A:sku-42` holding a payload for `tenant-B` is a data-isolation bug; never lump `SCOPE_MISMATCH` into the same mild warning bucket as `BELOW_KNOWN_FLOOR`. It must be **rejected before returning** and trigger a security/correctness incident path. Only compute version mismatches across the same logical resource, never burying a cross-tenant bug inside a generic metric.

### 10.2. Is the Reference a "Floor" or "Latest"?

Name explicitly:

```text
floorKnownFromEvent:
  lower bound; cache.revision >= floor -> not flagged

authoritativeLatestAtCheck:
  reference from a consistent source at check time;
  cache.revision == latest -> matches revision at that moment
```

For authoritative reads, specify consistency level, transaction snapshot, and replica source; "latest" from a lagging read replica is only latest **on that replica**, not the primary.

## 11. Instrumenting Version Checks with Micrometer

Example helper **counting each check** and recording revision gaps only when meaningful:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Objects;

public final class CacheVersionTelemetry {
    private final MeterRegistry meters;
    private final DistributionSummary revisionGap;

    public CacheVersionTelemetry(MeterRegistry meters) {
        this.meters = Objects.requireNonNull(meters);
        this.revisionGap = DistributionSummary.builder(
                "cache.version.gap")
            .description("Revision gap for comparable mismatches")
            .baseUnit("revisions")
            .publishPercentileHistogram()
            .register(meters);
    }

    public void recordCheck(
            String tier, String region,
            VersionCheckOutcome outcome,
            Long comparableGap) {
        // tier, region: bounded config values, NOT raw keys.
        meters.counter("cache.version.check",
            "tier", tier,
            "region", region,
            "outcome", outcome.name().toLowerCase())
            .increment();

        if (outcome == VersionCheckOutcome.BELOW_KNOWN_FLOOR) {
            meters.counter("cache.version.mismatch.detected",
                "tier", tier,
                "region", region,
                "reason", "below_floor").increment();

            if (comparableGap != null && comparableGap > 0) {
                revisionGap.record(comparableGap.doubleValue());
            }
        }
    }

    public void recordRejected(String tier, String region) {
        meters.counter("cache.version.mismatch.rejected",
            "tier", tier, "region", region).increment();
    }
}
```

`MeterRegistry` is a Micrometer dependency provided by Spring Boot when observability is configured. Naming and exporter mapping are **illustrative application design**, not built-in Spring Cache metrics. `revisionGap` here is recorded globally across scopes; to slice by region group, build summaries with **bounded-cardinality tags**, never attaching `logicalKey` or tenant IDs.

### 11.1. Counters Must Increment Once at the Exact Point

`CacheVersionTelemetry.recordCheck` should be called only when an **actual comparison result** exists. Do not increment `detected` both on event emission and when a cache entry is deleted if it is defined as a read-time check; those are two distinct observations.

If two hooks instrument the same GET (e.g., Redis adapter and service), counts can double. Pick **one metric owner** and specify the unit: cache check, request, or final response.

### 11.2. `rejected` Does Not Equal `detected`

In this flow:

```text
Candidate rev=17; floor rev=18
  -> check detected
  -> reject cached candidate
  -> query DB rev=18
  -> return fresh
```

Both `detected` and `rejected` increment, while `stale served` stays 0. If policy permits stale responses during source outages, a detected mismatch may be **served conditionally** on a public endpoint; distinguish intentional degradation from undetected bugs.

### 11.3. Rates Cannot Be Judged From a Standalone Counter

1,000 increments/day of `cache.version.mismatch.detected` is severe out of 1,010 checks, yet minor out of billions of checks; you need rates, domain grouping, and age distributions. For authorization or tenant leakage, however, **even one occurrence** can be a critical incident without waiting for a high percentage.

## 12. Observing Snapshot Age: `DistributionSummary` and Clocks

Suppose a snapshot carries `loadedAt` and `sourceCommittedAt`. You can measure the age of the cached copy actually served:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class SnapshotAgeTelemetry {
    private final Clock clock;
    private final DistributionSummary ageSeconds;

    public SnapshotAgeTelemetry(MeterRegistry registry, Clock clock) {
        this.clock = Objects.requireNonNull(clock);
        this.ageSeconds = DistributionSummary.builder(
                "cache.snapshot.age.seconds")
            .description("Age of snapshots actually served")
            .baseUnit("seconds")
            .publishPercentileHistogram()
            .register(registry);
    }

    public void recordServed(Instant loadedAt) {
        Instant servedAt = clock.instant();
        double age = Duration.between(loadedAt, servedAt)
            .toNanos() / 1_000_000_000.0;

        if (age < 0) {
            // Clock skew or future timestamp; track separately.
            return;
        }
        ageSeconds.record(age);
    }
}
```

This illustrates **age since load**, not proof of staleness vs. latest DB. Over many days, `Duration.toNanos()` can overflow; production code should apply valid bounds and compute in seconds or milliseconds appropriately. Negative values must never be silently clamped to 0 and fed into the histogram as "ultra-fresh": increment `clock_skew_or_future_timestamp_total` and investigate.

### 12.1. Where Should It Be Recorded?

Record only when the **final response actually decides to serve the snapshot**, not merely on Redis GET. If Redis returns a snapshot that the service rejects in favor of loading DB, do not record it as **served age**. You may track `candidate_age` separately for rejected values, never mixing it into the served response histogram.

### 12.2. Difference Between `loadedAt` and `verifiedAt`

An entry loaded at 09:00 is authoritatively verified as still current at 10:00. If policy permits revalidation, updating `lastVerifiedAt=10:00` is useful. However, **never overwrite `loadedAt=10:00`**, because physical snapshot age differs from verification time. If the source check fails, `verifiedAt` must not be updated.

### 12.3. Histograms Need Consistent Units and Boundaries

Never mix milliseconds and seconds under the same metric name. To alert on `age > 30s`, configure histogram buckets covering 30 seconds or add a separate counter for responses exceeding the hard age. Histogram metrics may carry fixed `domain`/`tier`/`outcome` tags; never create a separate time series per SKU.

## 13. Response-Level SLIs: Measuring What Users Receive

When a request traverses L1, L2, and source, only the final outcome reflects what reaches the user:

```text
cache_response_total{domain="catalog", result="fresh"}
cache_response_total{domain="catalog", result="stale_allowed"}
cache_response_total{domain="catalog", result="stale_forbidden_prevented"}
cache_response_total{domain="catalog", result="unverified"}
cache_response_total{domain="catalog", result="error"}
```

Agree on one counter incremented **once per response in scope**. `error` can cover source faults, authorization failures, or deadlines; classify cleanly without exploding cardinality.

### 13.1. Response-Level Freshness SLI

Example:

\[
\text{Fresh response fraction} =
\frac{N_{\text{fresh responses}}}
{N_{\text{eligible response attempts}}}
\]

However, **fresh** must be defined:

- `fresh_by_TTL`: still within soft TTL.
- `fresh_by_known_floor`: meets known revision floor.
- `fresh_by_authoritative_check`: verified against the source at required consistency.

These three counters represent different levels of evidence. Do not lump them together and claim 99.99% "latest from DB" when 99.99% of requests merely hit Redis before TTL expiry.

### 13.2. Propagation Lag SLI

If source events carry a reliable commit marker and consumers emit an applied marker:

\[
\text{Invalidation lag} = t_{\text{applied}} - t_{\text{committed}}
\]

Measure the distribution of applied events. Note that **only completed events** enter the histogram; stuck, unapplied events produce **no samples**, making p99 look artificially clean. Pair with `oldest_pending_event_age_seconds` or an `event_backlog` gauge.

### 13.3. "Known Mismatch Yet Served" SLI

```text
known_bad_served_total
  / responses_with_known_revision_reference
```

For strict read paths, the target is typically **0 responses serving a revision below a known reference**. Still, this does not prove all responses are latest when the reference itself lags behind the real revision.

### 13.4. Coverage Is Mandatory

If 98% of requests have no reference, seeing 0 mismatches on the remaining 2% does not prove "98% of users are always fresh". Emit coverage counters:

```text
reference_verified_response_total
reference_unknown_response_total
reference_verification_error_total
```

When coverage drops due to an IAM/DB/outbox outage, alert separately instead of celebrating a falling mismatch rate.

## 14. Version Mismatch Differs from Schema Mismatch and Policy Mismatch

A distributed cache can fail in several ways:

| Category | Example | Handling priority |
| --- | --- | --- |
| **Lower data version** | L1 rev=17, known floor=18 | Reload/invalidate, count stale mismatch |
| **Different epoch** | Cache epoch 1, source epoch 2 | Strictly reject absent an explicit migration contract |
| **Incompatible schema** | DTO V2 undecodable as V3 | Reject and migrate/invalidate; never cast blindly |
| **Wrong tenant/scope** | Tenant B value served to tenant A | Security incident; reject before output |
| **Lower policy revision** | Cached ALLOW rev=10, IAM floor=11 | Strict security → fail-closed |
| **Query snapshot missing dependency** | Cached list stale even with fresh entity L2 | Query-space invalidation/test |
| **Replica lag** | Source read replica rev=18, primary rev=19 | Measure replica freshness independently |
| **Time-bound validity** | Promo expired despite unchanged `dataRevision` | Hard business expiry, not revision check alone |

**Do not measure one aspect and extrapolate to the whole system.** Blocking data version mismatches will not fix wrong-tenant entries, expired promotions, or revoked user permissions.

### 14.1. Metric Reasons Should Be a Fixed Set

Example:

```text
reason = "below_floor" | "epoch" | "schema" |
         "scope" | "business_expired" | "unknown"
```

Never emit `reason="SKU-42 rev17 expected18"`, which creates millions of time series and leaks business identifiers.

## 15. Caffeine L1: Measuring Hits, Evictions, and Revisions Separately

Native Caffeine caches provide stats with `recordStats()`:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<PriceKey, VersionedPrice> l1 = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();

var stats = l1.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
long evictions = stats.evictionCount();
```

`PriceKey` and `VersionedPrice` are domain types to define. Caffeine counters report **lookups and evictions**, not whether a snapshot is fresh compared to the DB. A hit on rev=17 when the source is at 18 is still counted as a hit by Caffeine.

### 15.1. Instrument at the Cache Access Boundary

When `getIfPresent` returns a value, the service checks schema/epoch/revision/`freshUntil` before deciding to serve. Record:

```text
l1_hit_total                  -> cache lookup found entry
l1_candidate_rejected_total   -> entry found but unfit
l1_response_fresh_total       -> value used in final response
```

Never use `l1_hit_total` as the numerator of a freshness SLI.

### 15.2. Every Pod Has Its Own Caffeine Instance

Across 20 pods, each L1 has its own hit rate, entries, and invalidation lag. One pod missing a revoke/`PriceChanged` event can keep serving stale data while 19 pods stay healthy. Dashboards should show **per-instance max lag, error distribution, and outliers**, not just a service-wide average.

### 15.3. Measuring After Restarts

A pod restart leaves L1 cold; higher misses do not mean any data had the wrong version. Separate metrics:

- Availability/performance: hit drop, DB QPS increase, cold load duration.
- Correctness: mismatch detection, stale served, invalidation lag.

A restart storm can hurt both, without implying the same root cause.

## 16. Redis L2: Measuring Freshness Beyond TTL

Redis tells you a key's remaining TTL, not the **latest source revision** unless paired with metadata/references.

```text
Redis TTL(key)=50s
Cache payload revision=21
DB primary revision=22
```

50 seconds left on TTL can still carry a stale payload. `PTTL` is a lifecycle debugging tool, not a correctness oracle.

### 16.1. Redis Metrics Diagnose Health, Not Freshness

Track `keyspace_hits`, `keyspace_misses`, evictions, used memory, command latency, client connection/pool waits, and timeouts. These measure **cache performance and availability**, not revision mismatches. Application read instrumentation must inspect snapshot revisions.

### 16.2. Replicas and Failover

Redis replication is typically asynchronous depending on topology; reading from a replica can return stale values or floors. Measure and test:

- Was the new revision received by the primary?
- How far behind is the replica in time/offset?
- Can writer events and cache puts reorder during failover?
- Are policy floors/generations durable across failovers?

Never equate `cache GET success` with strong consistency. Under strict `minRevision`, if a replica falls short, bypass/route appropriately or reject per contract.

### 16.3. Redis Cluster and Atomic Compare

Version-aware publishing can use Lua/CAS to write only if revision/generation is not below the current floor. If Lua touches multiple keys in Redis Cluster, they must share a hash slot per cluster rules. Record `version_regression_rejected_total` at the **write boundary** to separate it from read-side mismatches.

### 16.4. Never `SCAN` Every Key When the System Is Slow

To hunt for staleness in Redis, never run `KEYS *` or continuous full-keyspace `SCAN` just for 100% coverage. Measurement itself will raise Redis latency, evictions, and source load. Use quota-limited random sampling, verify on requested keys, or run bounded verification over hot sets.

## 17. Spring Cache: Default Metrics Do Not Report Data Revision

Spring Cache abstracts `CacheManager` and `@Cacheable`; depending on provider/actuator integration, size/hit/miss stats may be exposed. However, `@Cacheable` can **return from cache before the method body runs**; placing freshness instrumentation inside the loader method leaves cache hits **unverified**.

Pitfall example:

```java
@Cacheable(cacheNames = "price", key = "#sku")
public PriceView getPrice(String sku) {
    freshnessVerifier.recordCheck(...); // Skipped on HIT.
    return repository.loadPrice(sku);
}
```

### 17.1. Place Observations Along the Use-Decision Path

Safe, observable structure:

```text
Controller
  -> PriceReadService.view(...)
      -> CacheAdapter.lookup(...)  // hit/miss/timeout metrics
      -> FreshnessPolicy.evaluate(snapshot, floor)
         // version check + policy metrics
      -> SourceAdapter.load(...)   // when needed
      -> ResponseDecisionRecorder  // once per response
```

If still using `@Cacheable` on loaders, place authorization and freshness policy checks **outside the cached method**, never solely inside its body. With Spring AOP proxy mode, self-invocation also bypasses interceptors; integration tests must invoke through the Spring-managed bean.

### 17.2. One Metric per Tier Is Not Enough

A request:

```text
Spring @Cacheable L1 HIT
Loader method does not run
Redis/DB are never called
```

If instrumentation lives only in the repository, dashboards never see that request. **The response-level recorder** must execute at the post-decision boundary, even when everything comes from L1.

### 17.3. When the Cache Abstraction Is Too Expressive-Limited

When you need version-aware conditional publication, stale-while-revalidate, per-request `minRevision`, or multi-tier fallback, an explicit `CacheAdapter` is often clearer and safer than stacking annotations. You do not have to abandon Spring Cache everywhere; what matters is **never hiding decision events** inside an unobservable abstraction.

## 18. Where Do Reference Revisions Come From to Detect Mismatches?

To spot cache revision 17 when the source is at 18, the system needs **evidence** that revision 18 exists.

### 18.1. Write-Side Watermark

Every updating commit emits the source revision. A transactional outbox carries:

```json
{
  "eventId": "evt-102",
  "resourceType": "PRICE",
  "tenantId": "tenant-A",
  "logicalKey": "SKU-42:retail-vn",
  "epoch": 2,
  "dataRevision": 18,
  "sourceCommitMarker": "commit-sequence-102"
}
```

Consumers receive the event and advance `knownRevisionFloor`. From then on, a reader seeing cached revision 17 can record `BELOW_KNOWN_FLOOR` without querying the DB.

Pros: low verification cost; fits high load. Cons: **lost/delayed events and floor rollbacks** miss recent changes; event delivery does not give instant strong read consistency.

### 18.2. Read-Side Authoritative Verification

A fraction of requests or critical paths can fetch version metadata from a trusted source to compare:

```text
GET cached snapshot rev=17
SELECT authoritative revision for same key -> rev=18
Compare -> mismatch detected, candidate rejected
Load authoritative body rev=18
```

Pros: detects staleness before outbox arrives if the source is truly authoritative. Cons: every check adds source QPS; if reading from a lagging replica, results reflect only that replica.

### 18.3. Client-Supplied Minimum Revision (Read-Your-Writes)

An admin updates a price and the server returns revision 18. The next request sends `If-At-Least-Revision: 18` (illustrative API contract), and the server rejects snapshot 17:

```text
cache rev=17 < trusted minRevision=18
  -> detected + rejected
  -> load/retry until visible or fail/degraded
```

Enforce **authenticated scope** and never trust client-supplied revisions to bypass authorization; a high `minRevision` from a client should affect only consistency/availability within allowed policy, never expose unauthorized data.

### 18.4. Periodic Reconciliation

A verification worker can compare hot or critical keys between cache and source within a quota, classify mismatches, and repair caches via version guards. This runs **outside the read path**; tag metrics with `verification_mode="reconciliation"` or separate counters so they do not merge with user-experienced failures.

### 18.5. Choosing a Combination

| Reference source | Cost | Coverage | Guarantee |
| --- | --- | --- | --- |
| TTL/age only | Low | Every entry with timestamp | Unknown whether source changed |
| Outbox/event floor | Low/medium | Follows event delivery | Catches already-known versions |
| Sampled source probe | Medium/high | Depends on sampling | Compares with source at test time |
| Source check per read | High | High if source available | Fits strict paths; consider TOCTOU |
| Trusted client `minRevision` | Low if floor exists | Sessions with version tokens | Per-request read-your-writes |
| Reconciliation job | Bounded/background | Hot set / selected keys | Detects drift outside request path |

**Never label metrics "100% verified freshness"** when relying solely on outbox floors without checks for delayed events.

## 19. Sampling Stale Detection: Avoid Bias and Source Amplification

Suppose you cannot hit DB on every GET, so you check 1% of requests. Answer:

1. Is the 1% chosen uniformly across requests or skewed toward hot keys?
2. When the system slows down, does the sampler turn off right at peak risk?
3. Can the same request be sampled twice across layers?
4. Is the sample representative across tenants, regions, and endpoints?
5. Does verification alter latency or source load enough to trigger the very failures being measured?

### 19.1. Two Sampling Strategies

**Request-weighted sampling:** randomly selects a percentage of requests. Reflects user-experienced stale probability under current traffic, though it can miss long-tail keys.

**Key-weighted sampling:** picks a set of keys independent of request rate. Catches silent drift in the long tail, though it does not directly represent request-level stale rate.

Combine both if needed, but **never merge them directly into a single "error rate"** without proper weighting and sample design.

### 19.2. Never Use Sampling Ratios as High-Cardinality Labels

Example tags:

```text
domain="catalog"
verification_mode="sampled_request"
sample_cohort="1pct"
reference="primary_revision"
```

These are fixed values; never put random IDs or keys into metric labels. Traces can store hashed/pseudonymous keys if reviewed for privacy and cardinality; Prometheus metrics cannot.

### 19.3. Enforce Quotas on Verification Workers

```text
sampleTarget = 1% of eligible reads
sourceVerificationQpsCap = 100/s (example)
verificationConcurrencyCap = 10
verificationDeadline = 50 ms (example)
```

If traffic surges, the sampler must **drop effective coverage transparently** instead of dumping 1,000 metadata SQL/s onto an overloaded DB. Separate `samples_selected`, `samples_completed`, `samples_skipped_budget`, and `verification_errors`.

### 19.4. Asynchronous Checks vs. Already-Returned Responses

A sampler can return the cached response immediately and check the source in the background. If staleness is found afterward, it is **observed post-response stale** (likely corresponding to the served response). Correlate request ID and snapshot revision, but never claim sampling verifies 100% of responses. For security/checkout-critical flows, **never rely on async post-checks to prevent bad data before returning**.

### 19.5. Estimating Rates and Confidence

Suppose 10,000 independent sampled reads find 50 mismatches vs. primary, giving a 0.5% estimate in that sample. Yet requests hitting the same hot key, time window, or node **are not independent**, making naive binomial confidence intervals overly optimistic. Stratify by key/pod/time, report sample size and coverage, and never equate "0 detected = 0 stale".

## 20. OpenTelemetry Tracing: Following a Request and an Update

Aggregate metrics show rates and timing; distributed tracing explains **why** something happened.

```text
Trace: GET /catalog/SKU-42
  span: authenticated-request
  span: caffeine.lookup         outcome=hit, age_ms=700
  span: freshness.check        candidate_revision=17
                               known_floor=18
                               outcome=below_floor
  span: redis.lookup           outcome=miss
  span: source.load            result_revision=18
  span: cache.publish          accepted=true
  span: response               freshness_outcome=fresh
```

Never re-query the source solely to enrich a trace. Instrument the decisions already taking place, and sample traces strategically to cap costs.

### 20.1. Safe Span Attributes

Recommended:

```text
cache.tier = "l1"
cache.region = "catalog"
cache.lookup.outcome = "hit"
cache.freshness.reference_type = "known_floor"
cache.freshness.outcome = "below_floor"
cache.data_revision_gap = 1 (if same epoch/scope)
cache.response.outcome = "fresh"
```

Avoid:

```text
db.credentials
authorization.bearer_token
cache.raw_value
user.email
complete_redis_key_if_contains_PII
```

These attribute names are **custom application attributes**, not claims of official OpenTelemetry semantic conventions. Check current framework conventions before naming to avoid collisions.

### 20.2. Linking Writer and Reader Traces

Outbox events carry `eventId` and source revision. A consumer can link its event-processing span to the producer trace if propagation is implemented. Never assume two traces on different hosts can measure duration accurately from `span.startTime` if clocks skew; use traces to **confirm execution paths** and clock-aware metrics for cross-host latency.

### 20.3. Secure Logs

When mismatches occur, log reason, tier, region, epoch, revision, and correlation ID with sampling. Never log customer prices, invoices, or secrets for "easy debugging". For cross-tenant/scope violations, route to incident logging with strict access and retention controls.

## 21. Prometheus: Counter Conventions and Rate Queries

Micrometer names exported to Prometheus may be normalized and suffixed with `_total` for counters and `_bucket`/`_count`/`_sum` for histograms depending on exporter/version. **Verify actual metric names on the exported endpoint** rather than copying PromQL blindly.

Assuming the exporter emits:

```text
cache_version_check_total{tier,region,outcome}
cache_version_mismatch_detected_total{tier,region,reason}
cache_response_total{domain,result}
cache_snapshot_age_seconds_bucket{le,domain,result}
cache_invalidation_lag_seconds_bucket{le,region}
```

### 21.1. Check Failure Rate

```promql
sum(rate(cache_version_check_total{
  outcome="below_known_floor"
}[5m]))
/
clamp_min(
  sum(rate(cache_version_check_total{
    outcome=~"meets_known_floor|below_known_floor"
  }[5m])),
  1e-9
)
```

This is the rate **across checks with comparable references**, not the stale response rate. Give `epoch_mismatch` and `scope_mismatch` dedicated panels; dropping them from the denominator without displaying them can mask bugs.

### 21.2. Allowed Stale Response Rate

```promql
sum(rate(cache_response_total{
  domain="catalog",result="stale_allowed"
}[5m]))
/
clamp_min(
  sum(rate(cache_response_total{
    domain="catalog",
    result=~"fresh|stale_allowed|unverified|error"
  }[5m])),
  1e-9
)
```

Clearly define whether the **denominator** is eligible requests or all attempted responses, aligned with your app's status mapping. If error responses carry no payload, including `error` measures "share of all attempts serving stale" rather than "share of successful responses serving stale". Title panels accordingly.

### 21.3. p99 Age of Snapshots Actually Served

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(cache_snapshot_age_seconds_bucket{
      domain="catalog",result="stale_allowed"
    }[10m])
  )
)
```

Valid only if the exporter publishes histogram buckets in **seconds**, matching tags, and sufficient samples. Do not rely on a standalone p99 when stale traffic is negligible; display `_count`/request rate alongside it. If you only have per-instance Summary quantiles, never aggregate them directly into a cluster p99.

### 21.4. Invalidation Lag Histograms Miss Stuck Events

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(cache_invalidation_lag_seconds_bucket[10m])
  )
)
```

This measures **already-applied events** only. If the consumer stops completely, the histogram receives no new samples and p95 disappears instead of spiking. Pair it with backlog gauges, consumer liveness, pending age, and `absent`/`up` checks.

## 22. Dashboards Need at Least Four Information Layers

| Panel | Content | Actionable meaning |
| --- | --- | --- |
| **User-facing outcomes** | Fresh/stale-allowed/error, known-bad served, API p95/p99 | What are users actually getting? |
| **Freshness & versions** | Mismatches detected/rejected, unknown coverage, stale age histogram, read-your-writes failures | Why and where is the cache wrong? |
| **Propagation & write path** | Outbox pending age, event delivery/apply lag, revision floors, regression rejections | How long do writes take to reach cache? |
| **Capacity & reliability** | L1/L2 hit/miss, Redis/DB p95, evictions, source QPS, single-flight/queues | Does fixing freshness overload the source? |

### 22.1. Simple Layout

```text
TOP:    API p99 | Fresh response rate | Known-bad served | Verification coverage
MIDDLE: Version mismatch by region/tier | Stale age p95/p99
        Invalidation delay p95/p99 | Oldest outbox pending age
BOTTOM: L1/L2 hit/miss | Redis latency | DB QPS/pool wait
        Version-regression write rejects | Event consumer health
```

### 22.2. Separate by Domain Rather Than Mixing One Global SLO

`catalog` might allow 30 seconds of display staleness. `pricing_checkout` must never commit a known-stale price; `authorization` must never honor an expired `ALLOW` policy. An aggregate "99.99% fresh" chart can hide a critical violation in a small sensitive region.

### 22.3. Never Put Raw Keys in Time-Series

Example bounded tags:

```text
service="catalog-api"
region="display-price"
tier="l1" | "l2"
domain="public" | "sensitive"
verification_mode="known_floor" | "source_sample"
outcome="fresh" | "stale_allowed" | "mismatch"
```

Avoid `sku=...`, `tenantId=...`, `userId=...`, or `cacheKey=...` for cardinality and privacy reasons. To investigate a single key, use **authorized structured audit/debug sampling** with temporary correlation references that do not leak secrets.

## 23. Setting Freshness SLOs by Action and Level of Evidence

A **discussion policy**, not a production default:

| Workload | Definition of success | Example target |
| --- | --- | --- |
| Public catalog | p99 served snapshot age ≤ 60s in normal mode | Freshness budget approved by business |
| Display price | Served version meets deadline/known revision; UI can show data-as-of | Zero hard-expired prices displayed |
| Checkout price | Committed price uses authoritative quote/source policy | Zero known-bad revisions committed |
| Permission check | Decision obeys revocation contract | Zero stale `ALLOW` beyond approved lease |
| Inventory reservation | Atomic conditional commit at source | Zero oversells from cached state |
| Outbox invalidation | 99% of events applied within budget; bounded pending age | Tuned to topology and source capacity |
| Periodic verification | Representative samples verified; mismatches logged/remediated | Coverage floor and QPS quota defined |

Numbers like 99%/60s are **discussion examples**; never pick them before knowing source mutation frequency and business consequences. A freshness SLO **never replaces correctness invariants**: a single cross-tenant leak or oversell is an incident even at < 0.01%.

### 23.1. Normal vs. Degraded SLOs

During a Redis/DB outage, public pages might permit 120 seconds of staleness, provided:

```text
degraded reason observable
stale age <= approved hard bound
no known revision/tenant/security violation
normal service must recover with controlled warm-up
```

Never "extend hard staleness" by resetting `loadedAt` during fallback. Past the hard limit, return a degraded/error response per contract.

### 23.2. Freshness Error Budget

Like latency/availability error budgets, freshness can allocate a budget for **stale served** on permitted workloads. Always keep a **separate counter and alert for known-bad served**. Never let `"stale allowed"` disguise policy-violating mismatches.

### 23.3. Do Not Reduce Every Discrepancy to Seconds

An outdated version can lag by just 20 ms yet flip permissions or checkout pricing; an analytical report can lag by 10 minutes and still meet its SLO. Choose SLOs by **data-usage contract** and business consequence, not one universal duration.

## 24. Alerts: New Faults, Blocked Faults, and Monitoring Blind Spots

Design alerts around **impact, rate, and level of certainty**:

| Signal | When to alert? | Action |
| --- | --- | --- |
| Known-bad version **served** on strict endpoint | Immediately upon solid evidence | Security/correctness incident |
| Tenant/scope mismatch | Even a single occurrence warrants urgent triage | Block response, audit scope |
| Mismatch detected rises while rejected rises too | Observe and check invalidation/lag | Guard is working; user exposure not yet implied |
| Mismatch detected rises while rejection drops | Risk of fail-open bug | Inspect read boundary |
| Verification coverage drops | Measurement blind-spot warning | Check source/sampler/backlog |
| Outbox pending age rises while applied-lag histogram stalls | Events are not being applied | Check dispatcher/consumer |
| p99 stale-served age exceeds hard budget | Contract breach if metric reliable | Halt stale fallback past bound |
| One pod's L1 has mismatches while others look fine | Pod missed invalidation events | Compare pod/consumer state |
| Cache version-regression rejections rise | Late loader / race occurring | Inspect compare-and-put flow |

### 24.1. Low-Frequency Critical Events Need Count, Rate, and Coverage

If a single mismatch in 10 million requests involves a revoked permission, do not wait for a percentage threshold to fire. For public catalogs, use error budgets and p99 age. **Alert per domain**, not with one PromQL rule across the whole system.

### 24.2. PromQL Example Alerting on Known-Stale Served

Assuming the exporter exposes `cache_version_mismatch_served_total`:

```promql
sum(increase(cache_version_mismatch_served_total{
  domain="checkout"
}[5m])) > 0
```

In production, account for **counter resets, scrape gaps, and time windows**, backed by reliable audit/event logs for critical incidents. Never claim an empty Prometheus counter proves zero bugs.

### 24.3. Alerting on Measurement Blind Spots

Suppose the verifier stops running; `mismatch_detected` stops climbing too. That could mean **zero checks are running**, not that staleness disappeared. Track:

```text
verification_attempted_total
verification_succeeded_total
verification_skipped_budget_total
verification_failed_total
last_successful_verification_timestamp_seconds
consumer_heartbeat_timestamp_seconds
```

Check **age since last successful verification** or coverage dropping below threshold. Ensure scrapes and clock sync are healthy for timestamp metrics.

## 25. From Outbox Event to Mismatch: Three Different Counting Paths

Suppose:

```text
t0:    DB commit revision=100
t0+1s: consumer reads event 100
t0+2s: consumer sets revision floor=100
t0+3s: GET L1 revision=99 -> rejected
t0+4s: GET L2 revision=98 -> rejected
t0+5s: source rev=100 -> response fresh
```

| Metric group | Value | Meaning |
| --- | --- | --- |
| `write_event_committed_total` | 1 | One change committed |
| `invalidation_event_applied_total` | 1 or multiple pods/tiers | Event applied; may repeat/replay |
| `version_mismatch_detected_total` | 2 | Two old candidates caught at read time |
| `version_mismatch_rejected_total` | 2 | Two candidates prevented from being served |
| `stale_response_served_total` | 0 | No user received stale data on that request |

Never subtract totals across two systems to estimate stale responses; events and read checks have different units. One event can invalidate thousands of keys, one request can check multiple tiers, and one cached key can be read millions of times.

### 25.1. Replayed Events Can Push "Applied" Above Commits

Message buses typically guarantee at-least-once delivery. If a consumer receives event 100 twice, it must be idempotent. Separate:

```text
events_received_total
events_applied_unique_total
events_duplicate_total
events_older_revision_ignored_total
```

Never call `events_received_total` "stale cache count", because many fresh events arrive before any stale read occurs.

### 25.2. Applied Metrics Need Exact Semantics

A broker ACK does not guarantee invalidation reached Redis and every Caffeine pod. Name stages precisely:

```text
event_dispatched
event_consumed
floor_published
l1_pod_invalidation_acknowledged
response_revision_verified
```

To trace end-to-end, correlate via `eventId`/revision **without turning each event ID into a metric label**.

## 26. Version-Aware Writes and Regression Rejections

A stale loader can overwrite a newer revision after an event already raised the floor:

```mermaid
sequenceDiagram
    participant L as Loader A
    participant DB as DB
    participant W as Writer
    participant C as Redis
    L->>DB: Read rev=7
    DB-->>L: Payload rev=7
    W->>DB: COMMIT rev=8
    W->>C: Publish known floor=8
    L->>C: Try publish rev=7
    C-->>L: REJECT, candidate below floor
```

Metrics at **cache put**:

```text
cache_publish_attempt_total{region}
cache_publish_accepted_total{region}
cache_publish_rejected_total{region,reason="below_floor"}
cache_publish_rejected_total{region,reason="older_than_cached"}
```

This is **write-time regression detection**, not a stale read seen by users. Display it separately.

### 26.1. Compare-and-Put Must Be Atomic

In Redis, use compatible Lua/CAS to compare the floor/current version and write the value in one atomic operation. Two separate round trips (`GET revision` then `SET snapshot`) race. In Redis Cluster, keys touched by a multi-key script must map to the same hash slot. In Caffeine, use atomic map compute/compare logic and ensure event floors never regress.

### 26.2. Invalidation Floors Can Disappear

If `knownFloor` lives in Redis with a TTL shorter than cached values and gets evicted first, old loaders can slip back in even after DB updates. **Revision floor lifetime is part of correctness**; without a durable/well-scoped floor, readers need a revalidation path.

### 26.3. Rejection Count Is Not Affected-Key Count

One hot key suffering 100 late writes generates 100 `publish_rejected` increments. Do not infer 100 broken keys; if you need distinct key counts, use bounded sampling or controlled approximate-distinct tracking—never attach keys to Prometheus counter labels.

## 27. Query Cache: Result-Set Freshness Differs From Entity Freshness

Hibernate L2 entity cache stores state per entity ID. Hibernate query-result cache stores IDs/tuples/result layouts depending on version; it must be invalidated when relevant tables/query spaces change.

Example:

```text
Query Q: products where status='ACTIVE' order by updatedAt
Source:
  Product 1 ACTIVE
  Product 2 ACTIVE
  Product 3 just changed DRAFT -> ACTIVE

Query cache:
  ids=[1,2], entry still present

Entity L2:
  Product 3 already has latest state revision
```

Having Product 3 updated in Entity L2 does not automatically update the cached query result list. **Query result membership and ordering freshness** cannot be measured solely via per-ID `@Version`.

### 27.1. Query-Space Revision or Query-Result Generation

You may need:

```text
queryRegion
queryKey normalized params/filter/sort/page
dependency spaces (product, price, category...)
lastInvalidationGeneration
queryResultRevision/producedAt
```

ORMs track update timestamps/invalidations per provider. Do not assume native SQL or external JDBC writers are automatically noticed by Hibernate query cache; test non-ORM writes explicitly. Without a trustworthy membership reference, metrics should record **unknown** rather than calling results fresh just because Entity L2 hit.

### 27.2. SQL Count Is Not a Freshness Metric

Hibernate Statistics exposes query-cache hit/miss/put and entity L2 hit/miss counters, yet a query-cache hit **does not prove the query result is still accurate**. A query hit can also still trigger SQL to hydrate associations/entities; measure SQL reduction and query correctness separately.

### 27.3. Pagination and Time-Dependent Results

An unstable sort (lacking a tie-breaker) can shift pages even without writes. A query using `CURRENT_TIMESTAMP` changes output as time passes, **with zero DB writes** to trigger invalidation events. Measure freshness against the query-result contract, not only entity timestamps.

## 28. Diagnosing "High Cache Misses" vs. "High Version Mismatches"

Both can happen together from very different causes:

| Symptom | Likely cause | Investigation path |
| --- | --- | --- |
| L1 misses jump, mismatches flat | Pod restart, eviction, cold cache | Memory, autoscaling, rollout |
| L1 hits high, mismatches jump | Local invalidation lag, dropped events | Per-pod floor, consumer lag |
| Redis misses jump, source QPS jumps | TTL, namespace switch, flush, hot keys | Expiration, key cardinality |
| Mismatches jump right after price changes | Write-heavy workload / invalidation delay | Outbox, floor updates, stale fills |
| Mismatch count drops alongside coverage | Sampler/IAM/DB down | Instrumentation health |
| High snapshot age while authoritative matches | Infrequently changing data | TTL / business freshness contract |
| Low age while authoritative mismatches jump | Loader reading lagging replica | Source routing / read consistency |
| Epoch mismatches only during deploy | Broken schema/cache generation cutover | Rollout compatibility |
| High rejections while stale-served=0 | Guard is blocking stale copies | Optimize propagation and performance |
| Stale-served rises in checkout | Correctness policy bypassed | Incident, fail-closed |

**Never tune TTL before understanding the failure type.** Lowering TTL shrinks part of the stale window while driving up DB QPS and stampedes; wrong-tenant cache keys are never fixed by shorter TTLs.

## 29. Security and Permissions Have Their Own Revisions

For permissions/ACLs:

```text
Cached ALLOW policyRevision=51
IAM authority revision=52 (revocation committed)
```

If a sensitive endpoint knows revision 52, cached ALLOW 51 must be blocked and recorded:

```text
authz_stale_allow_rejected_total += 1
cache_policy_revision_mismatch_detected_total += 1
```

Never mix this count with permitted catalog staleness. A single stale `ALLOW` can be a security breach even with a high `cache_fresh_hit_ratio`.

### 29.1. Data Revision and Policy Revision Are Independent

Invoice content revision 100 may be completely up to date while membership revision 51 was superseded by 52. **Data cache freshness does not prove authorization.** Track both revision sources and enforce authorization at the data-use boundary even on cache hits.

### 29.2. Never Put Raw Identifiers Into Logs/Metrics

Do not attach `subjectId`, `tenantId`, or `invoiceId` as metric labels; use domain, action class, and reason. When security audits require identities, write them to an access-controlled channel with proper retention and redaction.

## 30. Source Verification Latency: Measurement Overhead Must Also Be Measured

Measuring freshness can cause the very outage you are trying to observe:

```text
API traffic = 20.000 req/s
5% sample = 1.000 source revision checks/s
Safe source capacity = 700 checks/s
```

An uncapped sampler overloads the source, slows event delivery, and triggers cache-miss load spikes. Put verification under its **own quota**, lower priority than critical foreground traffic, shed sampling automatically during source saturation, and record lost coverage.

### 30.1. Overhead Should Have Its Own SLO

```text
verification_qps
verification_inflight
verification_latency_p95_p99
verification_timeout_total
verification_skipped_budget_total
metric_series_count
telemetry_export_dropped_total
```

If the metrics pipeline drops samples due to overload, never claim the stale rate is 0. Monitor collector/exporter health and data gaps.

### 30.2. Inline Verification on the Request Path

An authoritative version check adds ~30 ms to responses; on a 40 ms SLO endpoint, checking every request breaks latency. Use fast event floors, async sampling, or leased metadata caches—**except on strict paths requiring source verification**. Choose the trade-off based on staleness consequences, not p95 alone.

### 30.3. Background Verification

If a sampler runs under a broader service principal than end users, it may compare cache vs. source internally without ever returning restricted data or logging PII. Bound its scope and audit it so measurement never becomes a privilege-escalation read path.

## 31. Clock Skew: Future Timestamps and Negative Durations

Example:

```text
Source host clock is 200ms fast.
Consumer host clock is 300ms slow.
sourceCommittedAt=10:00:00.200
cacheAppliedAt=09:59:59.900
duration = -0.300s (nonsensical measurement)
```

Never clamp negative durations to 0 and report "instant invalidation", nor swap timestamps to force positivity. Record:

```text
clock_anomaly_total{stage}
timestamp_future_skew_seconds
invalid_duration_sample_total
```

When a monotonic DB commit order or LSN exists, use it for freshness ordering, and account for clock sync and uncertainty when measuring cross-host durations. **Sequences prove ordering, not millisecond delay.**

### 31.1. Monotonic Clocks Are Process-Local Only

`System.nanoTime()` is ideal for measuring elapsed time of a Redis call or interceptor inside one JVM. Never ship raw `nanoTime` values across nodes to subtract them. Use synchronized UTC timestamps, timestamps from a single authority, or distributed tracing propagation.

### 31.2. Test Clocks

Unit tests should use `Clock.fixed(...)` for business age/expiry and fake tickers/controlled `nanoTime` for elapsed durations. Never assert millisecond precision with `Thread.sleep`; allow tolerances in concurrency/fault tests and verify event ordering and versions.

## 32. HTTP Caching and CDNs: Off-Server Copies Also Need Measurement

An API may serve fresh responses from Spring while users receive stale copies from a CDN or browser:

```text
DB rev=22
Redis rev=22
Spring API rev=22
CDN edge in region R cached rev=21
User GET -> CDN HIT rev=21
```

If dashboards instrument only the controller, CDN hits never hit Spring, leaving **zero server-side measurements**. Use CDN access logs/headers, regional synthetic probes, or privacy-compliant client observations.

### 32.1. Metadata Reflecting Source and Cache Time

Public responses can expose `ETag`/representation version and `dataAsOf`. However, `ETag` must vary properly by variant (tenant/locale/currency) and authorization. `304 Not Modified` does not prove the user still has access or business validity still holds.

### 32.2. Never Leak Sensitive Revisions Casually

Raw internal revisions or tenant-specific keys in public headers can expose internal metadata. Consider opaque ETags, coarse `dataAsOf`, or restricted headers for synthetic probes—never let debug observability undermine security.

### 32.3. HTTP Stale Directives Do Not Fix Data Caching

`stale-while-revalidate` and `stale-if-error` are HTTP directives for supporting clients/proxies; they do not authorize Redis or Caffeine to serve past hard expirations. Enforce and measure both lifecycles independently so one does not unintentionally extend hard business validity.

## 33. Unit Tests: Proving Revision Comparisons Mean What They Say

JUnit 5 example against `VersionChecks` from Section 10:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VersionChecksTest {
    private final CacheVersion candidate =
        new CacheVersion("tenant-A", "price:SKU-42", 2, 17);

    @Test
    void acceptsRevisionAtOrAboveKnownFloor() {
        assertEquals(VersionCheckOutcome.MEETS_KNOWN_FLOOR,
            VersionChecks.check(candidate,
                new RevisionFloor("tenant-A", "price:SKU-42",
                    2, 17)));
    }

    @Test
    void detectsOlderVersion() {
        assertEquals(VersionCheckOutcome.BELOW_KNOWN_FLOOR,
            VersionChecks.check(candidate,
                new RevisionFloor("tenant-A", "price:SKU-42",
                    2, 18)));
    }

    @Test
    void doesNotCompareDifferentTenantOrKey() {
        assertEquals(VersionCheckOutcome.SCOPE_MISMATCH,
            VersionChecks.check(candidate,
                new RevisionFloor("tenant-B", "price:SKU-42",
                    2, 18)));
        assertEquals(VersionCheckOutcome.SCOPE_MISMATCH,
            VersionChecks.check(candidate,
                new RevisionFloor("tenant-A", "price:SKU-43",
                    2, 18)));
    }

    @Test
    void rejectsOldEpochEvenWithLargeRevision() {
        CacheVersion oldEpochHighRev =
            new CacheVersion("tenant-A", "price:SKU-42", 1, 900);
        assertEquals(VersionCheckOutcome.EPOCH_MISMATCH,
            VersionChecks.check(oldEpochHighRev,
                new RevisionFloor("tenant-A", "price:SKU-42",
                    2, 1)));
    }

    @Test
    void recordsUncertainReferenceAsUnknown() {
        assertEquals(VersionCheckOutcome.UNKNOWN_REFERENCE,
            VersionChecks.check(candidate, null));
    }
}
```

**Test limitation:** this proves only the comparison of a candidate against a given reference. It does not prove `floor=18` is the latest revision, that Redis failover preserves floors, or that the payload matches its version header. Those require integration and fault-level tests.

### 33.1. Test Counters Do Not Increment Without a Reference

`UNKNOWN_REFERENCE` must not increment `mismatch_detected` just because the source was unreachable; it must increment `unknown`. A verification exception is neither a match nor a mismatch.

### 33.2. Test Counter Scopes

```text
One request:
  L1 candidate rev 16 -> below floor 18
  L2 candidate rev 17 -> below floor 18
  DB load rev 18 -> final fresh

Expected:
  check_total += 2
  detected_total += 2
  rejected_total += 2
  final_fresh_response_total += 1
  stale_response_served_total += 0
```

If attaching counters in both loader and interceptor yields `detected_total=4`, that is an **instrumentation bug**, not two extra stale findings.

## 34. Integration Tests: Spring Cache/Caffeine/Redis Receiving Update Events

Minimum test environment setup:

- A source database with transaction-updated `revision`.
- A Redis test instance/provider matching production serializer/schema closely.
- Caffeine L1 across at least two Spring instances if production runs multiple pods.
- A real outbox/consumer path or test harness faithfully reproducing commits and retries.
- An API read path supporting `minRevision` or authoritative verification for assertions.

### 34.1. Miss → Hit → Update → Stale Hit Blocked

```text
Given:
  Seed Price SKU-42 revision=17, commit.
  GET 1 -> cache fill rev=17.
  GET 2 -> L1/L2 hit rev=17, fresh per policy.

When:
  DB COMMIT Price revision=18 and outbox event.
  Floor/invalidation applied per contract.

Then:
  GET with minRevision=18 never returns rev=17.
  If L1 still held rev=17: mismatch detected + rejected.
  Source or L2 returns rev>=18, fresh response.
  Outcome metrics count each check and response accurately.
```

Assert not just the response amount: verify the **revision, timing, and counters**, so an unchanged numeric price doesn't accidentally mask stale serving.

### 34.2. Rolled-Back Updates Do Not Create Committed Revisions

```text
Given: committed revision=18.
When: transaction attempts update to 19 then rolls back.
Then:
  No authoritative revision 19 exists.
  Floor must not advance to 19 from a pre-commit event.
  Cached rev=18 remains valid per business policy.
```

If an application publishes invalidations **before commit** and then rolls back, it causes unnecessary misses or phantom revision floors. Measure true **commit-to-invalidation**, not the time `repository.save` was called.

### 34.3. Late Loader Test

```text
Loader A reads rev=18 from DB, pauses before cache.put.
Writer commits revision 19, floor advances to 19.
Resume loader A attempting to put rev=18.

Expected:
  cache publish rejected reason="below_floor";
  cache entry does not revert to rev=18;
  version_regression_rejected_total increments by 1;
  no stale response on strict paths.
```

### 34.4. Two Pods and Out-of-Order Events

```text
Pod B offline after rev=18.
Writer commits rev=19 then rev=20.
Event rev=20 reaches Pod A before event rev=19.
Pod B reconnects after events already ran.

Expected:
  A does not downgrade floor 20 -> 19.
  B reconciles or rejects stale per policy.
  Per-pod lag/unknown coverage surfaces B's missed events.
```

If production uses non-durable Redis Pub/Sub, the Pod B offline test must demonstrate missed events; durable catch-up or strict source checks are needed where required.

### 34.5. Never Test Caffeine Hits Using an Empty Mock Cache

A Spring `@Cacheable` integration test must actually **populate and then hit** through the Spring proxy, not instantiate beans with `new`. Checking only repository calls on a miss fails to catch missing instrumentation on the hit path.

## 35. Fault Injection and Game Days: Finding Dashboard Blind Spots

Simulation matrix:

| Fault injected | What the dashboard must show | Common trap |
| --- | --- | --- |
| Outbox dispatcher stopped | Oldest pending event age climbs, consumer lag, coverage drops | Applied-lag histogram has no samples and looks healthy |
| Redis failover reverts to old floor | Unknown/below-authoritative revisions jump | Floor looks normal because cache also rolled back |
| Caffeine Pod B misses events | Per-pod mismatches / stale-age outlier | Cluster average hides the single bad pod |
| Read replica lags 30s | Revisions mismatch primary | `loadedAt` near now makes age look clean |
| Cache TTL cut sharply | Misses and DB QPS spike | Misread as data changing rapidly |
| Source verifier times out | Unknown / verification errors rise | Detected mismatches drop artificially |
| Slow loader overwrites new entry | Publish rejections if guarded; stale responses if unguarded | Looking only at event handler ACKs |
| Campaign expires on wall clock | Hard business expiry rejects despite unchanged revision | Revision check passes wrongly |
| Cross-tenant entry injection | Scope mismatch / security counter rises | Treated as minor staleness |
| Metrics collector stops | Telemetry dropped / scrape gap | Flat-zero line misread as zero errors |
| CDN edge stale | Edge synthetic probe catches old revision | Spring shows zero requests/logs due to CDN hits |

### 35.1. Experiment Sequence

1. Capture healthy baseline: cache hits, response freshness, event lag, source QPS.
2. Seed deterministic data with known revisions; commit and follow events.
3. Inject one fault at a time; measure **detected, rejected, served, unknown**.
4. Combine two correlated faults (e.g., event lag + Redis failover).
5. Confirm fallback/recovery never regresses revisions or loses visibility.
6. Remove faults; verify dashboards recover and backlogs drain.

Never inject faults in production or run unbounded verification against a loaded DB. Use isolated namespaces and test data/traffic with explicit rollback and owners.

### 35.2. Define PASS/FAIL Using Invariants

```text
PASS:
  In-scope mismatches detected whenever reference exists.
  Known-bad candidates never returned on strict endpoints.
  Response-level counters increment once per attempt.
  Unknown recorded whenever reference cannot be verified.
  Lag and pending backlogs surface when consumer stops.
  Zero cross-tenant data exposure.

FAIL:
  Dashboard shows 0 mismatches because verification died;
  Cached revision < minRequiredRevision gets committed;
  Hit path bypasses freshness instrumentation;
  Published age resets keep stale entries alive forever;
  Late loader overwrites newer revision;
  Per-pod L1 staleness has no distinguishing signal.
```

## 36. Benchmark: Calculating the Cost of Observability

Assumed workload:

```text
API RPS                     = 10.000
Cache hit after L1/L2       = 90%
Normal origin load          = 1.000/s
Source-version probe ratio  = 1%
Source-version probe QPS    = 100/s (excluding other checks)
```

If each revision probe runs one SQL query, measurement adds 100 source QPS—**10%** over normal origin load in this simple model. If probes fan out across 3 tables, that adds 300 SQL/s; if that breaches safe DB capacity, instrumentation itself causes latency spikes.

### 36.1. Bounding Verifier Impact

```text
maxVerificationQps
maxInFlightVerifications
maxVerificationWait
samplingRate
sourcesAllowedForVerification
priorityRelativeToCheckout
```

Prefer lightweight verification queries over full entity hydration, such as an indexed revision-metadata query. If the reference comes from a lagging replica, tag `reference_type="replica"` and never draw primary-level conclusions from it.

### 36.2. "Measure to Fix" Must Not Make Critical Logic Depend on Samplers

An async verifier timeout must never randomly fail a completed catalog request. Conversely, a strict checkout requiring a hard `minRevision` **cannot replace source validation with sampling** just to save QPS. Separate control-plane observability from data-plane correctness guards.

### 36.3. Sufficient Samples for Rare Events

If stale probability is very low, 1% sampling can miss every occurrence over a short window. Zero hits in a sample **does not prove probability is zero**. For critical security invariants, enforce deterministic guards/audits outside sampling; sampling estimates quality where verifying 100% of requests is impractical.

## 37. Runbook When Mismatches Spike or Freshness SLO Breaches

### Phase A — Identify What Is Actually Wrong

1. Is the dashboard showing **check-level detected**, **candidate rejected**, or **response-level served**? What is the counting unit?
2. Is the reference authoritative primary, event floor, sampled replica, or TTL only?
3. Is it `dataRevision`, `epoch`, `schema`, `tenant scope`, or a business deadline?
4. What is the blast severity: public catalog, checkout price, inventory reservation, ACL/permission?
5. Are verifier coverage and sample counts sufficient? Did `unknown`/telemetry drops rise?

**Prioritize blocking known-bad serves on strict endpoints before analyzing why cache hit rate dipped.**

### Phase B — Isolate Where Staleness Originates

```text
Check per tier:
  Caffeine L1 on each pod
  Redis L2 primary/replica/cluster shard
  Source loader hitting primary vs. read replica
  HTTP proxy/CDN/browser

Check write propagation:
  source committed revision
  outbox pending age and dispatcher state
  broker consumer offset
  revision floor publication/ack
  last applied event per region/pod
```

High mismatches on one pod while cluster average is low typically point to missed invalidations, cold deploys, or stale local state. High mismatches in a region with zero event lag point to wrong key scopes, lagging replicas in the loader, version-comparison bugs, or skipped business validity checks.

### Phase C — Protect the Read Path

- For **checkout, permissions, quotas/inventory**, never serve known-wrong versions; route to the authoritative source or fail-closed per contract.
- For **public displays** allowing staleness, enforce hard stale bounds; record reason/age without faking `loadedAt`.
- Stop stale fills via epoch/revision compare-and-publish; do not just `DEL` keys and allow unconditional overwrites.
- Cap origin QPS/concurrency when invalidations trigger a miss storm so freshness fixes do not cause a DB outage.
- Never run `FLUSHALL` on shared Redis without assessing scope, floor deletion risk, and origin load.

### Phase D — Verify With Trustworthy Measurements

```text
1. Commit controlled update revision N.
2. Observe outbox event emitted and delivered.
3. Observe each required cache tier/consumer applies N.
4. Read through actual API with minRevision=N.
5. Confirm response revision >= N and scope is correct.
6. Confirm read-check and response-level counters.
7. Repeat with a pod missing an event and retry/out-of-order events.
```

Do not inspect only the Redis key holding revision N: Spring L1 or the CDN may still serve another version.

### Phase E — Postmortem

Record root cause, user-facing impact, **verified percentage** (not extrapolated to all requests), propagation times, before/after comparisons, rejections before response, added source load, and regression tests to add.

## 38. Capstone Practice: Flash-Sale Pricing and Three-Tier Caching

### 38.1. Context

Assume the system has:

```text
Spring Boot API      12 pods
Caffeine L1          expireAfterWrite 20s
Redis L2             physical retention 90s
CDN public product   TTL 10s if price is public
Pricing DB           authoritative revision per SKU/price-list
Outbox               publishes PriceChanged
Traffic              6.000 product views/s
Checkout             reads authoritative quote/policy
```

This is an **exercise model**, not a standard production configuration or consistency guarantee. All TTLs must respect campaign/price-list effective windows and public/private scoping.

### 38.2. Business Requirements

1. Public product pages must show prices within the approved freshness budget, optionally permitting brief staleness if the source slows down.
2. Checkout **must never commit a price known to have the wrong revision**; use authoritative quotes/policies.
3. An admin who just updated price to revision N expects read-your-writes verification through the API.
4. Observability must cover CDN, L1, L2, outbox, and source to avoid misleading conclusions from a Redis-only dashboard.

### 38.3. Simulated Event Sequence

```text
t0    DB price revision=50, 120.000 VND
t1    Redis L2 cached revision=50
t2    Caffeine pod A cached revision=50
t3    CDN cached response revision=50
t4    DB commits revision=51, 110.000 VND
t5    Outbox dispatcher delayed 15 seconds
t6    User page request gets CDN response rev=50
t7    Admin request carries trusted minRevision=51
t8    Outbox event delivered; floor raised to 51
t9    One loader that read rev=50 tries to publish late
```

### 38.4. Expected Signals at Each Step

| Time | What to measure | Right decision |
| --- | --- | --- |
| t4 | Source committed rev=51; pending event age starts climbing | Do not report all caches updated |
| t6 | CDN served rev=50, response age/verification unknown | Count stale once an authoritative probe proves it |
| t7 | Read with `minRevision=51` sees L1/L2 rev=50 | Detected + rejected; never finalize 50 |
| t8 | Event applies rev=51 | Track invalidation lag and last applied floor |
| t9 | Loader rev=50 attempts put | Reject write regression; never downgrade floor |

When the CDN does not forward a request to Spring, there is no `Spring response outcome` for `t6`. You need edge logs or synthetic probes; if an authoritative sample catches it afterward, classify it as **stale observed post-response**, not a prevented mismatch.

### 38.5. Simulated Numbers to Calculate

```text
Over 5 minutes:
  In-scope read attempts                     = 1.000.000
  Candidate checks with known reference      = 400.000
  Candidate checks below known floor         = 8.000
  Mismatched candidates rejected             = 7.980
  Mismatched candidates served intentionally = 20 (public approved)
  Final responses stale allowed              = 100
  Final responses known-bad served strict    = 0
```

Results:

```text
Detected mismatch rate among checked candidates
  = 8.000 / 400.000 = 2%

Rejected / detected
  = 7.980 / 8.000 = 99,75%

Final stale-allowed response rate
  = 100 / 1.000.000 = 0,01% (assuming same scope)

Known-bad strict served
  = 0 (does not prove unverified requests were always fresh)
```

8,000 mismatches across 400,000 checks does not imply 8,000 users saw stale data, because one request can perform checks across two tiers. Having only 100 stale-allowed responses also does not prove DB updates propagated instantly; most stale hits may have been blocked via high-latency source fallbacks.

### 38.6. Lab Steps to Execute

1. Configure the read boundary to emit check outcomes and final response outcomes.
2. Seed revision 50; generate real L1/L2/CDN hits and tag within scope.
3. Commit revision 51 and delay the outbox dispatcher in test.
4. Call API with `minRevision=51`; confirm candidate 50 is rejected.
5. Attempt a cache fill from a replica still at rev=50 after event rev=51: confirm blocked.
6. Probe CDN across different regions and measure visibility lag.
7. Restore the dispatcher; verify oldest pending age drops and replays never downgrade revisions.
8. Record source QPS/p99 before and after to confirm measurement and stale defense do not overload the DB.

### 38.7. Deliverables

```text
Metric definitions and units/denominators
4-panel core dashboard
Trace illustrating mismatch rejected then fresh source returned
Fault test cases + actual observed outcomes
Alert thresholds justified by business SLOs
Security/cardinality checklist
Incident runbook for outbox lag or CDN staleness
```

**Passing criteria:** measurements cleanly separate *detection*, *rejection*, *actual serving*, *unverifiable*, and *business severity*.

## 39. Common Confusions

| Confusion | More accurate truth |
| --- | --- |
| "99% cache hit rate means 99% fresh responses." | Hit shows presence only; freshness/revision guards are separate. |
| "An entry loaded 1 second ago must be latest." | The loader may have read a lagging replica or old snapshot. |
| "A two-hour-old entry must be stale." | If the source hasn't changed, the version may match; policy may still require revalidation. |
| "Redis PTTL has 50s left so the value is business-valid." | Physical TTL differs from source revision and hard validity. |
| "JPA `@Version` is the commit time." | It is a version counter, not a commit timestamp. |
| "All revisions can be compared by subtraction." | Compare only within the same scope/epoch and source semantics. |
| "Revision gap = 50 means 50 missed commits." | Sequences can skip/batch or carry different meanings. |
| "Even if the floor is lost, the cache stays fresh." | Redis failover/evicted floors create verification blind spots. |
| "Event applied = every pod's L1 has the new version." | Consumer-level ACKs do not prove all replicas/pods converged. |
| "Low outbox lag p99 means no stuck events." | Histograms include only completed events; check pending age too. |
| "One cache mismatch means a user saw stale data." | Candidates can be blocked before returning. |
| "Version mismatch counter equals stale requests." | One request can check multiple tiers/candidates. |
| "Unknown verification = cache match." | Unknown must be tracked separately and handled per policy. |
| "Lowering sample rate reduced mismatches => cache improved." | Detection coverage dropped; no conclusion is warranted. |
| "1% sample saw zero errors => stale rate = 0." | Samples carry variance, bias, and miss rare events. |
| "Setting `loadedAt` to now after refill makes data fresh." | A lagging replica carries old data; `loadedAt` doesn't change `sourceRevision`. |
| "Just clamp negative durations to zero." | Masks clock skew and creates artificially fast timings. |
| "Spike in detected mismatches after an event means flush all of Redis." | Inspect scope/lag first and avoid cold-cache stampedes. |
| "Redis keyspace hit/miss measures version correctness." | You need snapshot metadata + reference checks. |
| "Caffeine `recordStats` includes stale rates." | Covers only hits/misses/evictions/loads, not source revisions. |
| "Instrumentation in a `@Cacheable` method body sees all hits." | Cache hits can bypass the method body. |
| "Query cache hit means result membership is still valid." | Query-space invalidation, native SQL, and time-dependent queries are tricky. |
| "A cross-tenant entry is a mild staleness mismatch." | It is a security incident requiring rejection and investigation. |
| "Flat Prometheus counter means zero version bugs." | Scraping or the verifier may be down; check coverage. |
| "CDN HITs show up in Spring controller metrics." | Edges serve directly without touching the app. |
| "Adding an SKU label helps analysis harmlessly." | Explodes cardinality and leaks business keys. |
| "Put full cache payloads in traces for verification." | Exposes sensitive data in observability tools. |
| "Freshness sampling should hit DB on every request when cache is weak." | Can overload the source and worsen errors. |
| "Allowed stale and strict known-bad served are both successes." | Domain contracts differ; strict exposure is an incident. |
| "One age metric replaces consistency testing." | You must still test events, versions, payloads, permissions, and races. |

## 40. Self-Check Questions

**Q1.** A cache entry has `loadedAt` 3 hours ago. Is it definitely stale?

**Q2.** A snapshot was loaded from a read replica 1 second ago while the DB primary already committed a new revision. Which metrics can look falsely good?

**Q3.** Distinguish `snapshot age`, `source commit age`, and `invalidation lag`.

**Q4.** Are `sourceCommittedAt` and a JPA entity's `updatedAt` always the same?

**Q5.** Does `cache hit rate = 99%` prove 99% of requests returned the latest version?

**Q6.** Cache rev=17 and known floor=18 on the same logical key/epoch. What should the check return?

**Q7.** Cache rev=18 and floor=18; real DB committed rev=19, but the event hasn't arrived. What does the floor check return? Can you claim it's latest?

**Q8.** Why shouldn't you subtract revisions from two different tenants?

**Q9.** A new epoch starts at revision=1 while an old-epoch cache entry has revision=999. Why must the old snapshot be rejected?

**Q10.** What is the unit of `cache_version_mismatch_detected_total` when a single request checks both L1 and L2?

**Q11.** When both L1 and L2 have wrong versions yet the source returns the current one, how many mismatches and how many stale responses occurred?

**Q12.** Is `stale_allowed` always a `version_mismatch`?

**Q13.** Is `verification_unknown` a cache match?

**Q14.** Does an outbox event applying cleanly prove every Caffeine pod received it?

**Q15.** Why can an invalidation-lag p99 histogram look healthy when the consumer has completely stopped?

**Q16.** Is taking pre-commit `eventOccurredAt` accurate for measuring end-to-end commit-to-cache lag?

**Q17.** Why shouldn't duplicate/replayed consumer callbacks downgrade the version floor?

**Q18.** A stale loader attempts to write rev=10 after known floor=11. Which metric increments?

**Q19.** Does `Caffeine.recordStats` track stale age and mismatches automatically?

**Q20.** Why can instrumentation placed only inside a `@Cacheable` method body miss cache hits?

**Q21.** A Redis key still has `PTTL=30s`; can you keep serving a promotional price whose campaign just ended?

**Q22.** When the source verifier times out, should you increment mismatch or record unknown/error?

**Q23.** Sampling 1% of requests shows 0 mismatches. Can you state 0% of requests served stale data?

**Q24.** How does request-weighted sampling differ from key-weighted sampling?

**Q25.** Why shouldn't you run continuous full-keyspace `SCAN` across Redis to verify freshness?

**Q26.** What happens if a metric carries a `sku` label across 2 million products?

**Q27.** What should a trace for a cache mismatch record, and what should it avoid?

**Q28.** Why must `304 Not Modified` or CDN HITs be factored into freshness measurement?

**Q29.** Hibernate entity L2 has the newest Product 3, while the query cache ID list still holds `[1,2]`. Is the query result guaranteed accurate?

**Q30.** How does `CURRENT_TIMESTAMP` in a query affect cache invalidation even with zero writes?

**Q31.** If checkout pricing **served a known-bad revision** once in 1 million requests, should you wait for a higher error rate before alerting?

**Q32.** Mismatches on the dashboard drop sharply at the same time verification coverage drops. What is the reasonable conclusion?

**Q33.** A Redis source watermark regresses after failover. What should a strict system do?

**Q34.** Why can measuring age as `now - loadedAt` turn negative, and how should it be handled?

**Q35.** Version-aware cache puts are rejected 100 times on one key. Can you conclude 100 keys are broken?

**Q36.** Why shouldn't `stale_response_served` increment when a stale cache entry is rejected and the source returns fresh data?

### Suggested Answers

1. No. If the source has not changed, the entry can still hold the same revision; it must still obey revalidation/hard-age policies.
2. Small `snapshot age` and low hit latency; `sourceRevision` may already be behind, requiring authoritative/version checks.
3. Snapshot age is load-to-serve; source commit age is that version's commit-to-serve; invalidation lag is new-revision commit until cache/consumer applies the update.
4. No. JPA `@Version` is a counter; application `updatedAt` may be assigned prior to COMMIT rather than representing true commit time.
5. No. Hits do not verify latest DB, tenant scope, policy, or business deadlines.
6. `BELOW_KNOWN_FLOOR`; increment check/detected, and reject if policy forbids known staleness.
7. `MEETS_KNOWN_FLOOR` for floor 18, yet **does not prove latest=19**. Treat floor checks as a lower bound.
8. Revisions are ordered only within a single contract-defined namespace/epoch; unrelated across tenants.
9. Different epochs make revision numbers incomparable; reject/migrate per policy.
10. One comparison between a candidate and a reference; a single request can perform two checks.
11. Two candidate mismatches, two rejections, **0 stale responses** if the source returns fresh data.
12. No. Exceeding soft TTL while matching source revision can be served stale per policy without a known mismatch.
13. No. Without a reference it is **unknown**, never counted as a match.
14. No. Broker/consumer ACKs do not prove every L1 pod applied the revision.
15. Histograms sample only **applied** events, while pending events emit no lag samples; watch oldest pending age/backlog.
16. Not necessarily. Pre-commit timestamps differ from commit time, and clock skew distorts cross-host durations.
17. Replays and out-of-order events must be idempotent; downgrading the floor lets old cache entries resurrect.
18. `cache_publish_rejected_total{reason="below_floor"}`, not `stale_response_served`.
19. No. Caffeine stats cover hits/misses/evictions and loader metrics; separate app freshness checks are needed.
20. Spring cache hits can return before the method body runs; instrument at the adapter/read-decision boundary.
21. No, if past `businessValidUntil`; Redis TTL governs only retention.
22. `verification_unknown`/error; never treat a timeout as a match or mismatch.
23. No. Sampling involves variance, bias, coverage limits, and missed rare events; 0 detected does not prove 0 stale.
24. Request-weighted reflects user-experienced traffic; key-weighted catches drift on rarely accessed keys—different denominators.
25. It can spike Redis CPU/latency/network and impact production; use quotas and bounded sampling.
26. Huge cardinality, heavy memory/storage/query costs, and potential exposure of business identifiers.
27. Record tier, region, outcome, reference type, revision gap, and correlation ID; avoid tokens, PII, and raw cache bodies.
28. Edges can serve responses before reaching Spring, leaving server metrics blind; 304s also require matching variants and permissions.
29. Not yet. Query result membership/order must be invalidated when Product 3 changes status.
30. Results change as time passes despite zero writes, making revision-only invalidation insufficient.
31. No. Serving known-bad data on strict checkout is a correctness incident, not merely a percentage SLO.
32. The verifier/sampler may be failing rather than the cache improving; inspect verification errors and coverage.
33. Revalidate against the authority/durable floor or fail-closed per contract; never trust a suspect floor.
34. Clock skew or future timestamps yield negative durations; record an anomaly and investigate instead of clamping to 0.
35. No; all 100 attempts could target a single hot key. Counters count events, not unique keys.
36. Because the final response contained no stale data; `detected` and `rejected` already recorded the successful guard.

## 41. Pre-Production Deployment Checklist

### 41.1. Definitions and Contracts

- [ ] Snapshot age, data commit age, propagation lag, version mismatch, stale allowed, and hard business validity are clearly separated.
- [ ] Every cache region explicitly defines **fresh** via TTL, known floor, or authoritative check without mixing evidence levels.
- [ ] Separate contracts exist for catalog, display prices, checkout, inventory, permissions, and reports.
- [ ] Logical key/scope/epoch are defined; revisions are compared only within the same namespace and semantics.
- [ ] Cache envelopes carry required metadata, with payload and revision produced from one consistent state.
- [ ] Origins of `sourceCommittedAt`, `updatedAt`, and `loadedAt` are documented; commit timestamps are never guessed without proof.
- [ ] For query-result caches, dependency/query-space invalidation and time-dependent queries are accounted for.

### 41.2. Accurate Instrumentation

- [ ] Check-level counters exist for match/below-floor/epoch/scope/unknown with bounded tags.
- [ ] Detected, rejected, and known-bad served have **separate** counters.
- [ ] **Response-level outcome** increments once per attempt after decision, including L1 hits.
- [ ] Cache hits/misses/timeouts are not mixed with version mismatches.
- [ ] Stale served age is recorded only when a response actually serves the snapshot, never recording candidate age as served age.
- [ ] Reference verification coverage, skipped budget, errors, and last successful verification are tracked.
- [ ] Version-regression write-rejection metrics exist at conditional publish points.
- [ ] Event dispatch/consume/unique apply/duplicate/out-of-order metrics have clear semantics.
- [ ] Invalidation lag histograms are paired with pending age, backlog, and consumer health.
- [ ] Spring `@Cacheable` instrumentation does not live solely inside the method body; proxy/self-invocation tested.
- [ ] Caffeine L1 metrics tracked per pod, Redis L2 per region/shard, and CDN edge metrics/probes where applicable.

### 41.3. Freshness, Concurrency, and Incidents

- [ ] Outbox/consumers support retries/replays and idempotent revision floor updates.
- [ ] Late loaders cannot overwrite caches backward; atomic compare-and-put and sufficiently durable version floors exist.
- [ ] Redis failovers or replica lag cannot let an older floor masquerade as latest.
- [ ] Hard stale deadlines are never extended by cache hits, failed background refreshes, or timestamp resets.
- [ ] Tenant/schema/ACL scope mismatches are handled as correctness/security issues, not mild stale warnings.
- [ ] Strict endpoints never finalize money/permissions/inventory from known-bad revisions or disallowed unknown evidence.
- [ ] Samplers/source verifiers enforce QPS/concurrency/deadline budgets at lower priority than critical workloads.
- [ ] No full Redis keyspace scans or full cache payload logging to "measure everything".
- [ ] No per-key/SKU/user/tenant raw identifiers in high-cardinality metric labels.

### 41.4. Dashboards and Alerts

- [ ] Dashboards show user-facing fresh/stale/error, mismatch checked/rejected/served, coverage, and source/Redis QPS.
- [ ] p95/p99 snapshot age, invalidation lag, and verified data lag shown where measurable.
- [ ] Alerts exist for known-bad strict served, cross-tenant mismatches, hard stale violations, coverage loss, and outbox pending backlog.
- [ ] Alerts do not rely solely on an applied-events histogram when consumers could stall.
- [ ] Telemetry collector/scrape gaps are monitored; missing-data charts are not treated as zero mismatches.
- [ ] Time sync/negative durations are checked and cross-process span timestamps handled properly.
- [ ] Traces include outcome/reference level and correlation without leaking tokens, payloads, or sensitive identifiers.

### 41.5. Testing and Operations

- [ ] Unit tests cover version checks for same key/epoch, unknown, scope mismatch, and epoch switches.
- [ ] Unit tests assert metric counters match exact check/request/response counts without doubling.
- [ ] Integration tests hit/miss via Spring-managed beans and real Caffeine/Redis providers where needed.
- [ ] Tests cover write commit/rollback, outbox delays, duplicate/out-of-order events, and late fills.
- [ ] Tests cover multi-pod L1 missed events, Redis failover floor regressions, and source replica lag.
- [ ] Tests cover query-result membership/ordering after external/native SQL changes.
- [ ] Tests cover time-bound promotion/TTL boundaries even when `dataRevision` stays constant.
- [ ] Tests cover CDN/browser staleness using regional synthetic edge probes where needed.
- [ ] Tests cover source verifier outages ensuring `unknown`/coverage alerts still fire.
- [ ] Capacity tests verify TTL cuts/invalidations triggering miss storms stay within source load limits.
- [ ] Runbooks exist for blocking known-bad serves and recovering tier by tier with clear owners and evidence-based postmortems.
- [ ] Do not treat Step 4 alone as Content QA: deep academic review and quiz/case-study checks belong to subsequent stages.

## 42. Conclusion: Measure What Users Receive, Not Just Cache Hits

```mermaid
flowchart TD
    W["DB COMMIT revision N"] --> O["Outbox / event propagation"]
    O --> F["Known revision floor N"]
    F --> C["Caffeine L1 / Redis L2 / CDN"]
    R["Request"] --> C
    C --> V{"Validate scope, epoch, revision, age"}
    V -->|Meets contract| S["Serve + response freshness metric"]
    V -->|Version mismatch| X["Detect + reject candidate"]
    V -->|No reference| U["Record unknown / verify if required"]
    X --> L["Load authoritative data with budget"]
    L --> S
    S --> D["Dashboard: verified coverage, stale served, SLO"]
    O --> D
    X --> D
    U --> D
```

In **DATA_CACHING**, observability succeeds when it answers four questions:

1. **Which version did the user receive?** Fresh, allowed stale, unknown, or known invalid?
2. **When and how did we learn a newer version existed?** Outbox event, revision floor, authoritative source, client `minRevision`, or sampling?
3. **How did we handle it?** Detected, rejected the old copy, served intentionally, or accidentally leaked stale data?
4. **Why does drift exist?** Lost invalidation, lagging source replica, stale loader, cache key/scope bug, un-updated CDN/L1, or telemetry loss?

**Core takeaway:** Hit rate, TTL, and entry age do not equal data freshness. Measure **snapshot age** to see how long copies live, **invalidation/verification lag** to see update propagation speed, **revision mismatches** on matching logical keys/epochs with a trustworthy reference, and **final response outcomes** to distinguish blocked stale copies from actual user exposure. Combined with domain-specific SLOs, clear denominators, source-bounded sampling, safe traces, fault tests, and runbooks, these measurements let you tune Caffeine, Redis, Spring Cache, and data sources without sacrificing correctness, freshness, or operability.
