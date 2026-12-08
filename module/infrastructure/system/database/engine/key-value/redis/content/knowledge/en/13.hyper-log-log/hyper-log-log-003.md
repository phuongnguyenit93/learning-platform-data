# Error Rate, Memory Cost, and Exact Counting Alternatives in Redis HyperLogLog

## 1. The Problem: Counting Unique Entities

An online learning platform wants to report **the number of distinct accounts that studied Redis today**, rather than the number of page views. One account opening a page 20 times still contributes exactly **one user** to the *daily active users* (DAU) metric. With millions of visits, retaining every ID solely to count cardinality can consume a lot of memory.

**HyperLogLog (HLL)** is a probabilistic structure in Redis used to **estimate distinct element counts** (*approximate distinct count*) from a small summary. Redis HLL typically has a relative standard error of roughly **0.81%**, with the register data portion in dense representation around **12 KiB** per HLL key, virtually independent of the number of IDs observed.

Important trade-off: HLL **does not keep a member list** to query or delete individual IDs and **does not guarantee unit-exact results**. If the system needs to enforce a cap of exactly 100 registrations, grant a reward strictly once, or audit individual users, a different solution is needed.

This lesson belongs to the **HyperLogLog** chapter of the Redis module. This knowledge connects to Set, Bitmap, key/TTL design, Redis Cluster, Java/Jedis, and performance measurement.

After this lesson, you will be able to:

1. Explain cardinality, signed error, absolute error, and relative standard error.
2. Distinguish an error rate of “about 0.81%” from a maximum error bound.
3. Understand dense/sparse register memory, and how to measure `STRLEN` and `MEMORY USAGE`.
4. Properly use `PFADD`, `PFCOUNT`, and `PFMERGE`, especially when unioning time windows.
5. Choose among HLL, Redis Set, Bitmap, or a database based on exact-counting requirements.
6. Recognize risks around TTLs, inability to delete single elements, Redis Cluster, retries, and bad data sources.
7. Design experiments comparing error, RAM, and execution time with representative data.

## 2. Define “Unique” Before Choosing a Structure

Given an event stream:

~~~text
1) user=u11, lesson=redis, action=view
2) user=u22, lesson=redis, action=view
3) user=u11, lesson=redis, action=view
4) user=u33, lesson=redis, action=view
5) user=u22, lesson=redis, action=view
~~~

Here there are **5 events** but **3 distinct users**: `{u11,u22,u33}`.

| Metric | Deduplicated By | Result on Sample Data |
|---|---|---:|
| Page views | Each event | 5 |
| Distinct users | `userId` | 3 |
| Distinct sessions | `sessionId` | Insufficient data |
| Distinct user–lesson pairs | `(userId,lessonId)` pair | 3 |
| Distinct users over 7 days | Union of userIds appearing across 7 days | Not necessarily equal to sum of DAU |

HLL does not know whether an input string is a user ID or a session ID. The application must standardize **the entity being counted**, ID normalization, timezone, time window, bot filtering, valid event definitions, and metric version.

For example, if service A sends `user-42` and service B sends `USER-42`, HLL receives two different byte strings. If the same person's ID changes after an account merge, HLL does not retroactively update history either. Misdefined IDs can cause far greater discrepancies than the algorithm's inherent error.

**Input correctness and estimator accuracy are two separate issues.** An HLL with small statistical error still answers the wrong question if producers send the wrong business data.

## 3. HLL Principle: A Summary Instead of an ID List

Redis Set stores each member such as `u11` and `u22`. Redis HLL uses hashing and **registers** to capture statistical information related to cardinality. An element is hashed to select a register and observe bit patterns of the hash value, instead of storing the raw ID.

~~~mermaid
flowchart LR
  A["ID stream: u11, u22, u11, u33..."] --> B["Hash + update register"]
  B --> C[("Redis HyperLogLog")]
  C --> D["PFCOUNT: estimate distinct"]
  A --> E[("Redis Set: store members")]
  E --> F["SCARD: exact count"]
~~~

You can picture it as:

1. Each ID is mapped to a hash value.
2. Part of the bits selects a register; the rest carries statistical information.
3. Redis updates the summary if the new information improves that register.
4. The estimator aggregates the registers and applies corrections to infer the distinct ID count.

This is an intuitive description, not Redis's complete algorithm or bias-correction formulas. The key point is **there is no mapping table from registers → ID list**. Consequently, HLL cannot support `SISMEMBER`, member listing, or `SREM` like Redis Set.

### 3.1. HLL Is Stored Inside a Redis String

Redis HLL is represented as a special binary payload inside a Redis String. Therefore, `TYPE hll-key` normally returns `string`, **not `hyperloglog`**.

Do not use `SET`, `APPEND`, `SETRANGE`, or `INCR` on keys reserved for HLL; doing so can corrupt the HLL format. Keep a separate HLL key namespace and use only the appropriate `PF*` commands.

If `PFCOUNT` is called on a String key containing ordinary JSON, Redis may raise an error because the data is not a valid HLL structure. Checking `TYPE = string` alone is **not enough** to confirm a key is a valid HLL.

## 4. The 0.81% Error: Understanding the Statistical Concept Properly

### 4.1. Relative Standard Error Is Not Maximum Error

Redis HLL typically uses **16,384 registers** (`2^14`). The theoretical *relative standard error* (RSE) under the standard HyperLogLog model is approximately:

\[
\mathrm{RSE} \approx \frac{1.04}{\sqrt{m}}
\]

With `m = 16,384`:

\[
\frac{1.04}{128} = 0.008125 \approx 0.8125\%.
\]

This is the **approximate relative standard deviation of the estimator**, not a guarantee that every result falls within ±0.81% of the true value. Any given result can err by less or more. Corrections for small sets and real-world data conditions also make the error distribution differ from a simple model.

Given known true cardinality `N > 0` and estimated value `\hat N`, define:

\[
\text{Signed error} = \hat N-N
\]
\[
\text{Relative error} = \frac{\hat N-N}{N}\times100\%.
\]

A negative error means underestimating the true count; a positive error means overestimating. Do not divide by 0 when the true set is empty: handle the `N=0` case separately.

### 4.2. Absolute Error Scales with N

Using an RSE of 0.8125% to illustrate **reference absolute standard deviation**, not a hard bound:

| True Distinct N | Approximate Absolute Standard Deviation `0.008125 × N` |
|---:|---:|
| 1,000 | About 8 |
| 10,000 | About 81 |
| 100,000 | About 813 |
| 1,000,000 | About 8,125 |
| 10,000,000 | About 81,250 |

If the true user count is 100,000 and HLL returns **99,540** (hypothetical example), the signed error is `-460`, or `-0.46%`. That error is smaller than 0.8125% in one measurement, yet **does not prove the next run will stay within this range**.

For a billing system, discrepancies of dozens or thousands of users may be unacceptable. For a marketing dashboard showing trends across millions of visitors, proportional probabilistic error may be appropriate if approved in the reporting contract.

### 4.3. Exact Counts on Small Data Do Not Make HLL a Set

With three IDs `u11,u22,u33`, `PFCOUNT` typically returns 3. Redis uses representations and corrections for the low-cardinality regime. Still, understand:

- HLL has no guarantee of counting every ID accurately in all cases.
- A new ID may fail to modify any register and fail to increase `PFCOUNT`.
- A `PFCOUNT` result matching the true count on a small dataset **is not proof that the algorithm is exact**.
- You cannot infer whether a specific ID ever appeared solely from the estimated cardinality.

### 4.4. Small Trends Can Be Masked by Estimation Noise

Hypothetical example:

~~~text
Yesterday:  PFCOUNT ≈ 1,000,000
Today:      PFCOUNT ≈ 1,003,000

Observed difference ≈ +0.3%
~~~

A 0.3% change is smaller than the reference RSE of a single estimate. **You should not claim with certainty that real growth is 0.3% from two HLL numbers alone** without evaluating uncertainty, estimate correlation, ingestion data, and seasonal factors.

If you need to detect very small changes, cross-check against an exact counting source, test across multiple datasets, or use an appropriately validated statistical/estimation method.

**Do not take the difference of two `PFCOUNT`s as an exact count of new users**, especially when input volumes are large and the change is small.

## 5. Redis HLL Memory: Sparse, Dense, and System-Wide Cost

### 5.1. Why Do People Often Say “About 12 KiB”?

With **16,384 registers**, each register uses **6 bits** in dense form:

\[
16,384 \times 6\ \mathrm{bits} = 98,304\ \mathrm{bits}
= 12,288\ \mathrm{bytes} = 12\ \mathrm{KiB}.
\]

This is the size of the dense register region, **not the exact total RAM of a Redis key**. Headers, key names, metadata, and the allocator still incur additional overhead.

When data is scarce, an HLL can stay in a **sparse** representation much smaller than dense. As information grows, Redis can convert it to dense. For a single HLL, growing from thousands to millions of IDs **does not cause register size to grow linearly like storing all members**.

### 5.2. Do Not Confuse Payload Length with RAM and Cardinality

| Command/Metric | Measured Value | Does Not Mean |
|---|---|---|
| `PFCOUNT key` | Estimated cardinality | Guaranteed exact ID count |
| `STRLEN key` | Bytes of the String representing HLL | Number of IDs or length of original IDs |
| `MEMORY USAGE key` | Estimated Redis RAM for key/value | Total RAM of the entire deployment |
| `INFO memory` | Memory info of the Redis instance | Memory of a single HLL |
| `DBSIZE` | Number of Redis keys in current DB | Total distinct HLL members |

Do not directly compare `PFCOUNT = 1,000,000` with `STRLEN ≈ 12,000` as if one of them were wrong. They measure completely different quantities.

### 5.3. Each HLL Key Has Its Own Memory

Nearly fixed size only applies **per HLL**, not to an unbounded number of keys.

| Dense HLL Count | Estimated Register Portion (Excluding Overhead) |
|---:|---:|
| 1 | 12 KiB |
| 100 | 1,200 KiB (~1.17 MiB) |
| 1,000 | 12,000 KiB (~11.72 MiB) |
| 10,000 | 120,000 KiB (~117.19 MiB) |

If a system creates an HLL per user × per lesson × per day, total keys can explode. You must design **key counts, retention periods, namespace sizes, and expiration policies** before concluding HLL is always cheap.

### 5.4. Comparison with Set and Bitmap

| Structure | Cardinality | Membership | Data Stored | Memory Characteristics |
|---|---|---|---|---|
| **HLL** | Estimated | Does not support ID lookup | Registers/sketch | Nearly fixed with distinct count |
| **Redis Set** | Exact for stored members | `SISMEMBER` | Member list | Grows with ID count and size |
| **Bitmap** | Exact if offsets do not collide | `GETBIT` by numeric ID | Bit array up to highest offset | Compact when IDs are dense; costly when IDs are sparse/large |
| **Database** | Can count accurately via query | Per schema/index | Records and indexes | Depends on data, indexes, storage, and query |

With a few dozen members, a Redis Set may be simpler and more sensible. With millions of UUIDs needing only approximate distinct counts, HLL is especially attractive. With integers from 0 to 1 million requiring exact membership, Bitmap is also worth evaluating.

## 6. PFADD: Recording Elements into the Estimator

### 6.1. Syntax and Practice

~~~redis
PFADD key element [element ...]
~~~

Try on a learning Redis instance:

~~~redis
DEL app:lab:hll:visitors:day1
PFADD app:lab:hll:visitors:day1 u11 u22 u33
PFCOUNT app:lab:hll:visitors:day1
PFADD app:lab:hll:visitors:day1 u22
PFCOUNT app:lab:hll:visitors:day1
~~~

On small data, the estimate may be 3 on both reads. Sending `u22` a second time does not cause HLL to store a duplicate copy of the ID; HLL does not store IDs like a Set in the first place.

### 6.2. Properly Interpreting PFADD Responses

`PFADD` returns:

- `1` if **at least one internal register was modified**;
- `0` if no registers changed.

**It does not return the count of new IDs** in the sense of Redis Set's `SADD`. A truly new ID can still leave registers unchanged, so `PFADD == 0` **does not prove the ID already existed**.

Serious mistake:

~~~text
if PFADD key userId == 1:
    grant first-login reward
~~~

Do not use HLL to determine a first-time event that requires accuracy. If a reward must be granted strictly once, use a unique constraint, a Redis Set with atomic logic, or an authoritative transactional system.

### 6.3. Idempotency Does Not Equal Exactly-Once

Resending the same ID does not meaningfully inflate the distinct count the way an event counter would. However, this only describes **HLL state**, not a guarantee that the message was not processed twice in a database, billing, or notification system.

If a client times out after `PFADD`, retrying is acceptable for the goal of **distinct estimation**, though you cannot tell from the response whether the previous attempt had already been processed by Redis.

## 7. PFCOUNT: Counting One HLL or the Union of Multiple HLLs

### 7.1. Single Key

~~~redis
PFCOUNT app:lab:hll:visitors:day1
TYPE app:lab:hll:visitors:day1
STRLEN app:lab:hll:visitors:day1
MEMORY USAGE app:lab:hll:visitors:day1
~~~

`PFCOUNT` returns the **estimated** distinct count. If the key does not exist, it returns 0. If the key is a String not in valid HLL format, the command may raise an error.

Operational note: `PFCOUNT` on a single HLL can **update an internal cardinality cache inside the HLL representation** to speed up subsequent reads. Therefore, it is not strictly “read-only” internally, even though the application sees no members modified. This does not make the result exact.

### 7.2. Multiple Keys: Counting the Union, Not Summing Days

Syntax:

~~~redis
PFCOUNT key1 key2 [key3 ...]
~~~

Prepare two HLLs:

~~~redis
DEL app:lab:hll:day1 app:lab:hll:day2
PFADD app:lab:hll:day1 u11 u22 u33
PFADD app:lab:hll:day2 u22 u33 u44
PFCOUNT app:lab:hll:day1
PFCOUNT app:lab:hll:day2
PFCOUNT app:lab:hll:day1 app:lab:hll:day2
~~~

True sets:

~~~text
Day 1: {u11, u22, u33}, 3 distinct users
Day 2: {u22, u33, u44}, 3 distinct users

Sum of daily distincts = 3 + 3 = 6 user-days
Distinct of 2-day union = 4 users (u11,u22,u33,u44)
~~~

`PFCOUNT day1 day2` **estimates the cardinality of the union**, not the sum of the two individual counts. For this small example, the result is usually close to or equal to 4, yet it remains fundamentally an estimate.

Do not add seven days' DAUs together and publish that as weekly unique users if users can return across multiple days.

### 7.3. Complexity and Caching

`PFCOUNT` on a single HLL has low cost, bounded by the small sketch size, and can use cached values. When multiple keys are passed, Redis must combine the HLLs and total work scales with **the number of keys**.

A `PFCOUNT` call across thousands of HLLs can generate significant load if executed continuously. For dashboards, consider precomputing aggregated HLLs or caching results with invalidation, TTL, and late-data handling.

## 8. PFMERGE: Persisting the Union of Multiple HLLs

Syntax:

~~~redis
PFMERGE destkey sourcekey [sourcekey ...]
~~~

`PFMERGE` combines source sketches and writes the result as a destination HLL for reuse. Unlike `PFCOUNT key1 key2` which only returns a count, `PFMERGE` **creates or updates the destination key**.

~~~redis
DEL app:lab:hll:union
PFMERGE app:lab:hll:union app:lab:hll:day1 app:lab:hll:day2
PFCOUNT app:lab:hll:union
TYPE app:lab:hll:union
~~~

If the two days have the source sets above, the destination HLL estimates close to 4 distinct users.

**Limitations that cannot be ignored:**

1. Only merge HLLs that share the **same ID definition and normalization**, and the same metric scope to be unioned.
2. An aggregated HLL **does not automatically track** sources after `PFMERGE`. If day 1 receives late events, the aggregate must be updated or recomputed.
3. PFMERGE provides no subtraction: you cannot use one command to “remove an old day's effect” from a union sketch.
4. Choose a separate destination key, control TTL/retention, and do not accidentally overwrite a source HLL.
5. If sources lie in different hash slots in Redis Cluster, multi-key commands may encounter `CROSSSLOT`.

### 8.1. 7-Day Windows and Late Events

~~~text
hll:daily:2026-11-23
hll:daily:2026-11-24
hll:daily:2026-11-25
...
hll:daily:2026-11-29
~~~

Counting 7-day uniques can use `PFCOUNT` with 7 keys or `PFMERGE` them into an aggregated HLL followed by `PFCOUNT`. When a day expires, that HLL cannot be subtracted from the union; the union must be recomputed from the remaining valid days.

If an old day receives late events after the weekly sketch is created, the aggregated sketch can become stale. A rebuild or update mechanism aligned with data window-closing rules is required.

## 9. When Is Exact Counting Mandatory?

### 9.1. Decisions That Must Not Rely on HLL Estimates

Use an exact counting source when:

- Capping a course at **100 spots**: the 101st user must be rejected.
- Billing by **number of unique accounts** on invoices requiring reconciliation.
- Granting a reward or certificate **strictly once** per user.
- Checking whether a user has registered, purchased, or holds access rights.
- Auditing, dispute resolution, or tracing individual IDs.
- Needing to delete a specific user or adjust membership state.

HLL does not return membership, does not remove single elements, and yields approximate results. Saving RAM cannot replace business constraint correctness.

### 9.2. Redis Set: Counting and Querying Individual Members Accurately

~~~redis
DEL app:lab:exact:course
SADD app:lab:exact:course u11 u22 u33
SCARD app:lab:exact:course
SISMEMBER app:lab:exact:course u22
SREM app:lab:exact:course u22
SCARD app:lab:exact:course
~~~

`SCARD` returns the exact number of members **currently stored in the Set**. `SISMEMBER` checks an ID and `SREM` removes that member. Memory grows with cardinality and member size, but Set provides capabilities HLL lacks.

**Important:** Set does not automatically solve the “add only if space remains” race condition. Two clients could both see `SCARD = 99` and both add, exceeding 100 spots. You need an atomic check-and-add via script/transaction or a database source with transactions/constraints.

### 9.3. Bitmap: Exact When Offsets Do Not Collide

If users have contiguous, stable, domain-bounded integer IDs:

~~~redis
DEL app:lab:exact:bitmap
SETBIT app:lab:exact:bitmap 11 1
SETBIT app:lab:exact:bitmap 22 1
SETBIT app:lab:exact:bitmap 33 1
BITCOUNT app:lab:exact:bitmap
GETBIT app:lab:exact:bitmap 22
~~~

`BITCOUNT` counts 1 bits **accurately**. However, if two users are assigned the same offset (e.g., due to `hash(uuid) % N`), users will be undercounted. Very large offsets also expand the Redis String out to the byte containing that offset, even if only a single 1 bit is set.

Bitmap is typically effective when the ID space is **dense** and the ID → offset mapping is maintained accurately; Set is better when using arbitrary UUIDs and when retrieving the ID list is needed.

### 9.4. Database COUNT(DISTINCT) and Unique Constraints

On a validated event store, a conceptual query can be used:

~~~sql
SELECT COUNT(DISTINCT user_id)
FROM learning_events
WHERE event_day = DATE '2026-11-29'
  AND event_type = 'LESSON_COMPLETED';
~~~

The result can be exact for the records and predicates visible to the read transaction. In return, query cost on large datasets can be high and require partitioning/indexing/materialized aggregates.

When **preventing duplicate writes** is necessary, a unique constraint on the business key in the database is often more important than merely counting distinct values after writing. For billing or non-rebuildable data, an authoritative transactional source should govern correctness; Redis HLL can power approximate dashboards.

### 9.5. Selection Matrix

| Requirement | HLL | Set | Bitmap | DB / Source of Truth |
|---|---|---|---|---|
| Very large DAU/UV, statistical error accepted | **Very suitable** | May consume high RAM | Suitable if IDs are dense | Used for verification/reconciliation |
| Per-ID exact cardinality | No | Yes | Yes if offsets don't collide | Yes per schema and transactions |
| Check if user is present | No | Yes | Yes | Yes |
| Delete one specific ID | No | Yes | Can clear bit | Yes |
| Union daily/weekly windows | Yes, approximate | Yes, exact | BITOP when mapping is consistent | Can aggregate |
| Sparse UUID-style IDs | Very suitable for counting | Suitable | Needs dense mapping | Suitable |
| Spot limits, billing, audit | Do not use as decision source | Can assist, needs atomicity | Can assist, needs atomicity | Usually needs transaction/constraint |
| List IDs | No | Yes | Must scan and reverse-map | Yes |

## 10. HLL Does Not Support Exact Deletion or Subtraction

Consider two groups:

~~~text
A = {u11, u22, u33}
B = {u22, u33, u44}

|A| = 3
|B| = 3
|A ∪ B| = 4
|A ∩ B| = 2
~~~

HLL supports **estimating the cardinality of the union** via `PFCOUNT A B` or `PFMERGE`. It neither outputs members in the intersection nor provides an exact intersection count.

By set theory:

\[
|A \cap B| = |A| + |B| - |A \cup B|.
\]

If all three terms are replaced with **HLL estimates**, error can be amplified when the intersection is small relative to two large sets. For example, two sets each near one million IDs sharing only a few thousand IDs: the absolute error on the large estimates can be on the same order as the intersection being measured. Do not treat that subtraction as an exact intersection count.

**There is no `PFREM` command** to remove an element from an HLL. If a user requests data deletion, or a batch of bots/events is deemed invalid, the application typically must:

1. **Rebuild the HLL** from a validly filtered event source.
2. Or wait for retention to expire and generate new windows per policy, if appropriate.
3. Or use Set/DB as the primary structure if frequent ID deletion is required.

Do not infer that HLL automatically provides “absolute anonymity” or exempts systems from all data governance requirements just because individual members cannot be listed. Privacy policies depend on the entire system, logs, data sources, and applicable regulations.

## 11. Key Design, TTL, and Time Windows

### 11.1. Key Names Should State What Is Being Measured

~~~text
hll:<env>:<metric>:<tenant>:<window>:v<schema-version>

hll:prod:daily-active-users:tenant42:2026-11-29:v1
hll:prod:unique-lesson-viewers:tenant42:lesson77:2026-11-29:v1
hll:prod:unique-buyers:tenant42:2026-W48:v1
~~~

You must determine:

- Is the element `userId`, `sessionId`, or a stably formatted composite pair?
- Is it isolated by tenant?
- Is the window a UTC day, business-timezone day, or each user's local day?
- Can late events still be written to old windows?
- When changing bot filters or metric definitions, should `v2` be created instead of mixing data?
- How long do aggregated HLL keys live, and from which source can they be rebuilt?

Use normalized userIds, do not embed emails/tokens or secrets in **key names**; consider logging/ACLs for IDs passed in requests.

### 11.2. TTL Applies to the Entire HLL Key

~~~redis
PFADD app:lab:hll:daily:day1 u11 u22
EXPIRE app:lab:hll:daily:day1 604800
TTL app:lab:hll:daily:day1
PFADD app:lab:hll:daily:day1 u33
TTL app:lab:hll:daily:day1
~~~

`PFADD` on an existing HLL normally **does not automatically renew TTL**. If an HLL expires and is recreated by `PFADD`, the new key does not automatically inherit a TTL. Sending `PFADD` and `EXPIRE` as two separate commands leaves a failure gap if the client disconnects in between.

For daily metrics, design **absolute expiration deadlines** aligned with the retention window rather than refreshing a 7-day TTL on every event. If writing and setting TTL atomically is needed, use a script/transaction suited to the key and business rules.

### 11.3. Late Events and Finalized Data

Decide whether an event occurring at 23:59 UTC that reaches the pipeline after midnight is recorded under the **event date** or **processing date**. That is part of the DAU contract.

If an old day receives late events after the weekly HLL is generated, the weekly union can become **stale**. Plan for rebuilds/refreshes. If a daily key's TTL has already expired, do not recreate a key without a TTL outside policy; backfill processing may need to happen in the source store.

## 12. Redis Cluster and Multi-Key Unions

`PFADD key ...` and `PFCOUNT key` operate on **one key**. On Redis Cluster, the cluster client routes by hash slot.

`PFCOUNT key1 key2 ...` and `PFMERGE dest key1 key2 ...`, however, use **multiple keys**. Redis Cluster requires the involved keys to share a hash slot; different slots can return `CROSSSLOT`.

Example grouping days of the **same tenant**:

~~~text
hll:daily:{tenant42}:2026-11-28
hll:daily:{tenant42}:2026-11-29
hll:weekly:{tenant42}:2026-W48
           ^--------^
           same hash tag
~~~

You can verify with:

~~~redis
CLUSTER KEYSLOT hll:daily:{tenant42}:2026-11-28
CLUSTER KEYSLOT hll:daily:{tenant42}:2026-11-29
~~~

Keys with the same tag map to the same slot. However, grouping all tenants into a single fixed tag like `{all-hll}` creates a hotspot and reduces load distribution. For large tenants, balance server-side merge convenience against data partitioning.

If source HLLs already reside on different nodes/slots, do not assume a multi-key `PFCOUNT` will aggregate across them automatically. Design a tested alternative aggregation strategy, which may involve routing, source rebuilding, or sketch libraries supporting the appropriate workflow.

## 13. Java/Jedis: Example of Daily Counting and Merging Two Days

The example assumes a lab Redis running at `127.0.0.1:6379`, with client permissions and a compatible Jedis dependency.

~~~java
import redis.clients.jedis.Jedis;

public class HyperLogLogDemo {
    private static final String DAY1 = "app:lab:hll:java:day1";
    private static final String DAY2 = "app:lab:hll:java:day2";
    private static final String UNION = "app:lab:hll:java:union";

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.del(DAY1, DAY2, UNION);

            long changed = jedis.pfadd(DAY1, "u11", "u22", "u33");
            long changedDuplicate = jedis.pfadd(DAY1, "u22");
            jedis.pfadd(DAY2, "u22", "u33", "u44");

            long day1Estimate = jedis.pfcount(DAY1);
            long day2Estimate = jedis.pfcount(DAY2);
            long unionEstimate = jedis.pfcount(DAY1, DAY2);

            jedis.pfmerge(UNION, DAY1, DAY2);
            long mergedEstimate = jedis.pfcount(UNION);

            System.out.println("PFADD changed registers: " + changed);
            System.out.println("PFADD duplicate changed: " + changedDuplicate);
            System.out.println("Day 1 estimate: " + day1Estimate);
            System.out.println("Day 2 estimate: " + day2Estimate);
            System.out.println("Union estimate: " + unionEstimate);
            System.out.println("Merged estimate: " + mergedEstimate);

            jedis.del(DAY1, DAY2, UNION); // Clean up lab keys only.
        }
    }
}
~~~

APIs or overloads may vary across Jedis versions. In production, configure connection pooling, timeouts, ACL/TLS, retry strategies, and a Redis Cluster-capable client if clustering is used.

**Read the meanings carefully:** `changed` and `changedDuplicate` indicate whether registers changed, **not the number of new users**. `unionEstimate` estimates the union of the two days, not the sum `day1Estimate + day2Estimate`. The aggregated key created by `PFMERGE` must have its own TTL managed.

### 13.1. Normalizing Input in Java

Every service must send the **exact same byte sequence for the same logical ID**. If service A sends `"USER-42"` and service B sends `"user-42"`, HLL treats them as two different byte elements unless producers normalize according to the ID contract.

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

String userId = "user-42";
String canonical = Normalizer.normalize(
    userId.trim(), Normalizer.Form.NFC
);
byte[] bytes = canonical.getBytes(StandardCharsets.UTF_8);
~~~

Whether to lowercase is a **business ID rule**, not something to apply arbitrarily to every identifier type. Do not mix emails, UUIDs, session IDs, and user IDs in the same metric.

## 14. Verifying Error and Memory via Experimentation

### 14.1. Comparing on the Same Dataset

Create two lab keys:

~~~text
app:lab:benchmark:hll   -> PFADD each ID
app:lab:benchmark:set   -> SADD same ID
~~~

After loading the ID list, including duplicate events, measure:

~~~redis
PFCOUNT app:lab:benchmark:hll
SCARD app:lab:benchmark:set
STRLEN app:lab:benchmark:hll
MEMORY USAGE app:lab:benchmark:hll
MEMORY USAGE app:lab:benchmark:set
INFO memory
~~~

`SCARD` is the exact member count **for stored data**; `PFCOUNT` is an estimate. `STRLEN` of HLL is the summary's byte length, not the number of IDs. `MEMORY USAGE` reflects Redis's actual overhead and allocation.

### 14.2. Variables to Investigate

| Experiment | What to Observe |
|---|---|
| 100, 10,000, 100,000, 1,000,000 IDs | Error and RAM vs. cardinality |
| Short IDs, UUIDs, UTF-8 strings | Set cost; ID normalization |
| 1×, 10×, 100× duplicate events | Distinct count vs. total events |
| Two days with partial user overlap | Union vs. sum of daily distincts |
| Multiple sparse and dense HLLs | How each HLL's size changes |
| HLLs per tenant/day/lesson | Total key count and retention |
| Multi-key PFCOUNT in Cluster | Hash slots, latency, and hotspots |

Test **multiple distinct ID sets** at the same cardinality to observe the error distribution, rather than relying on a single run that happened to match the true value. Report both signed error and absolute magnitude; keep in mind that p95 error and p95 latency are **two different metrics**.

Formula for each trial with `N_i > 0`:

\[
e_i = \frac{\hat{N_i}-N_i}{N_i}.
\]

For `N=0`, report the estimated value and key state rather than dividing percentage by 0.

### 14.3. Illustrative Result, Not an Executed Benchmark

~~~text
Set cardinality:      1,000,000  (true count in test)
PFCOUNT:                999,700  (hypothetical example)
Error:                     -300  (-0.03%)
HLL dense registers:     12 KiB + overhead
Set RAM:              depends on IDs, Redis version, and allocator
~~~

These are **hypothetical numbers to illustrate how to report results**, not real benchmark output. When testing on a real system, document Redis version, configuration, key types, key count, TTL, memory, CPU, network bytes, and p95/p99 latency.

### 14.4. Operational Diagnostics

If you have appropriate permissions:

~~~redis
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 10
TTL app:lab:hll:visitors:day1
MEMORY USAGE app:lab:hll:visitors:day1
~~~

`SLOWLOG` reflects Redis command execution time when exceeding the threshold, excluding full network wait or Java-side connection pool time. Measure latency from both application and server; monitor HLL key count, TTL, bytes, and ingestion error rate.

## 15. Common Pitfalls and How to Handle Them

| Symptom | Explanation | Action |
|---|---|---|
| PFCOUNT differs from true count | It is an estimator with statistical error | Define tolerance; verify with Set/DB |
| PFADD returns 0 for a new ID | No register changed | Do not treat the response as a membership test |
| Abnormally high DAU | Mixed IDs, multi-ID users, bots, or wrong timezone | Normalize sources and metric definition |
| Weekly uniques equal sum of daily uniques | Added daily counts instead of unioning | Multi-HLL `PFCOUNT` or `PFMERGE` |
| Need to delete a user from HLL | HLL does not support element deletion | Rebuild from source or use Set/DB |
| PFCOUNT returns 0 after previously having data | Key expired TTL / deleted / wrong name | Check key, retention, pipeline |
| PFCOUNT raises format error | Key used as regular String/JSON | Isolate namespace; do not edit raw HLL bytes |
| CROSSSLOT on PFMERGE | Sources and destination in different hash slots | Hash tags or alternative union strategy |
| RAM still grows fast | Very many HLLs/keys, long retention | Estimate `key count × size` and measure in practice |
| Dashboard confidently claims tiny growth | Difference is near estimator noise | Use error bounds; verify with exact data |
| Enforcing a 100-spot cap with PFCOUNT | Estimate cannot enforce hard constraints | Use DB/Set + atomic check-and-add |
| Deleted user still affects reports | Sketch cannot exclude an individual ID | Rebuild, version metrics, enforce retention policy |

## 16. Real-World Design Scenarios

### 16.1. DAU/WAU Dashboard

A website records `userId` into daily HLLs and uses unions to estimate WAU. Management accepts the clearly documented statistical error because decisions rely only on broad trends.

Check: active user definition, bot filtering, late events, retention, ID consistency after account merges, and empirical error. If the same metric is used for invoice settlement, a separate exact counting source is required.

### 16.2. 100 Registration Spots

A course has one spot left. `PFCOUNT` cannot tell with certainty whether the next registrant will exceed capacity. The correct approach must control membership and capacity **atomically**, typically via a database with transactions/unique constraints or a Redis Set with a conditional check-and-add script and an appropriate source of truth.

### 16.3. 30-Day Statistics

There are 30 daily HLLs. To know how many users appeared on at least one day, you must take their union, not sum the 30 estimates. For a sliding window, when an old day leaves the window you must rebuild the union from the remaining 29 days and the new day; HLL has no operation to subtract a sketch from a union.

### 16.4. Comparing Overlap of Two Groups

Two sets of nearly one million IDs each share only a few thousand IDs. Computing `|A| + |B| - |A∪B|` using estimates can suffer massive proportional error on the intersection. If an accurate intersection count is needed, use raw data, Set, or specialized methods error-evaluated for overlap problems.

### 16.5. Right to Data Erasure

If a user requests removing their contribution from a report, Redis HLL has no list to delete a single ID cleanly. The design needs a rebuildable source, window-closing rules, and aggregate deletion/rebuilding per data policy; never assume HLL waives privacy obligations.

## 17. Practice Exercises

Perform on a learning Redis instance, using only keys prefixed with `app:lab:`. Do not run `FLUSHDB` or `FLUSHALL` in shared environments.

### Exercise 1 — Duplicate Elements and PFADD Response

~~~redis
DEL app:lab:hll:exercise1
PFADD app:lab:hll:exercise1 alice bob carol
PFCOUNT app:lab:hll:exercise1
PFADD app:lab:hll:exercise1 alice bob
PFCOUNT app:lab:hll:exercise1
TYPE app:lab:hll:exercise1
STRLEN app:lab:hll:exercise1
~~~

**Task:** explain what PFADD returning 0/1 means; why TYPE is String; why STRLEN is not cardinality. Does getting 3 in this small example prove HLL is always exact?

### Exercise 2 — Union of Two HLLs

~~~redis
DEL app:lab:hll:a app:lab:hll:b app:lab:hll:union
PFADD app:lab:hll:a u1 u2 u3 u4
PFADD app:lab:hll:b u3 u4 u5
PFCOUNT app:lab:hll:a
PFCOUNT app:lab:hll:b
PFCOUNT app:lab:hll:a app:lab:hll:b
PFMERGE app:lab:hll:union app:lab:hll:a app:lab:hll:b
PFCOUNT app:lab:hll:union
~~~

**Task:** state the true distinct count of each set and the union; explain why the sum `4 + 3` does not equal the distinct count of the union; explain why the created union does not automatically update if `PFADD` later adds to a source.

### Exercise 3 — Calculating Reference Error

With an RSE of 0.8125%, calculate the reference absolute standard deviation for 50,000 and 2,000,000 unique users. Explain why this is not a maximum error bound and why business impacts differ.

### Exercise 4 — Measuring RAM

Generate 10,000 mock IDs from `user-000001` to `user-010000` and feed the same IDs into an HLL and a Set. Read `PFCOUNT`, `SCARD`, `STRLEN`, and `MEMORY USAGE`. Try with 100,000 IDs, compare RAM and error; note the Redis version and key sizes.

### Exercise 5 — Choosing the Right Solution

Choose and justify for three cases: a dashboard with 50 million UV tolerating error; a strict 30-spot cap that cannot be exceeded; a contiguous ID system from 0–2 million needing exact completion checks. Address correctness, membership, TTL, RAM cost, and concurrency handling.

### Exercise 6 — Daily HLLs on Redis Cluster

Design keys by day, timezone, and tenant; specify hash tags allowing a single tenant's HLLs to be merged; avoid funneling all tenants into one slot; set retention; handle late events; define a weekly HLL rebuild policy and retain enough source data for reconciliation.

## 18. Self-Check Questions

1. Does HLL return an exact distinct count or an estimate?
2. Is ~0.81% a maximum error or a relative standard error?
3. How many registers does a dense HLL have, how many bits per register, and roughly how many KiB is the register section?
4. Does `PFADD` returning 0 prove the ID appeared before?
5. Why does `TYPE` of an HLL key usually return `string`?
6. How does multi-key `PFCOUNT` differ from summing individual `PFCOUNT`s?
7. What does `PFMERGE` do and why does the result key need its own TTL?
8. Why can't HLL check membership or delete an ID?
9. With 10,000 HLL keys, why can't system-wide memory be considered only 12 KiB?
10. Why does a Bitmap count users accurately only if offset mappings do not collide?
11. Why can Set be suitable for capping registrations while still requiring atomic operations?
12. Why does subtracting two large HLL counts fail to give an accurate small-growth result?
13. What must be done when you learn an old day received late events after `PFMERGE` already built the week?
14. In Redis Cluster, what requirement applies to multi-key `PFCOUNT` and `PFMERGE`?
15. Which metrics should be used to measure HLL accuracy and real-world deployment cost?

**Key Takeaways:** HyperLogLog trades **per-ID exact counting**, member lookup, and element deletion for **distinct estimation with small, nearly fixed memory**. The ~0.81% figure describes relative standard error, **not an absolute error bound**. Use HLL for aggregate metrics where approximation is acceptable; use Redis Set, Bitmap, or transactional sources when per-ID precision is mandatory. Always manage metric definitions, IDs, TTLs, unions, key counts, Redis Cluster, and rebuildability.
