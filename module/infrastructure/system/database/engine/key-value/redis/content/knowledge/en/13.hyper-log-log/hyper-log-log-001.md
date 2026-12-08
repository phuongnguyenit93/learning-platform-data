# Approximate Distinct Counting with HyperLogLog

## 1. The Problem: Counting Unique Users Without Storing the Entire List

Redis does not only provide String, Hash, Set, Sorted Set, and Streams to store directly retrievable values, it also has **HyperLogLog (HLL)** to solve a statistical problem: **estimating the number of distinct elements (distinct count, cardinality)** that have appeared in a data stream. This is a useful choice for daily active users, active devices, distinct queries, viewed products, or unique IP addresses over a period of time.

Suppose a Java application collects the following events:

~~~text
09:00  user-42   open page
09:01  user-17   open page
09:03  user-42   open page again
09:10  user-58   open page
09:12  user-17   open page again
~~~

We want to count the **number of unique users**, not the number of page views. In this example:

- **Event count:** 5.
- **Distinct user IDs (exact):** 3.
- **HyperLogLog estimate:** a number close to 3, not necessarily equal to 3 across all datasets/experiments.

With millions of users per day, storing every user ID in a Redis Set can consume a significant amount of memory. HLL trades away the ability to retrieve individual elements and absolute accuracy in order to achieve a **small, nearly constant size**.

~~~mermaid
flowchart LR
    A["Access event stream"] --> B["Extract stable ID"]
    B --> C["PFADD uv:2026-11-29 user-id"]
    C --> D["HyperLogLog: statistical summary"]
    D --> E["PFCOUNT: estimate distinct IDs"]
~~~

**HLL does not store a retrievable list of IDs.** It maintains statistical state to estimate cardinality. When requirements demand knowing which users visited, being able to delete a specific user, or needing an exact result, a different solution must be chosen.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **event count** from **distinct element count**, and distinguish **exact** results from **estimates**.
2. Explain the intuition behind the HyperLogLog algorithm, statistical error, and memory usage of Redis HLL.
3. Use **PFADD**, **PFCOUNT**, and **PFMERGE** properly with each command's return value and constraints.
4. Design keys by day/week/business group, compute the union of multiple sets, and manage TTLs.
5. Compare HLL with **Set**, **counter**, and **bitmap** before deciding to introduce it into a system.
6. Practice with Redis CLI and call HLL from **Java Lettuce**, identifying data, security, and operational pitfalls.

## 2. What Is Cardinality and Why Is a Regular COUNT Not Enough?

**Cardinality** of a set is the number of **distinct** values in that set. If an event stream contains:

~~~text
A, B, A, C, B, D, A
~~~

then there are 7 events, but only 4 unique values: A, B, C, D.

Examples in a system:

| Question | Unit to Count | Interpretation |
| --- | --- | --- |
| How many times was the page opened? | Event/page view count | One user viewing 10 times is counted as 10 |
| Roughly how many distinct users are there? | Distinct user ID | One user viewing 10 times in principle contributes only one element |
| How many login sessions are there? | Distinct session ID | One user can have multiple sessions |
| Roughly how many IP addresses appeared? | Distinct IP | NAT/VPN makes an IP not equivalent to a user |
| Exactly how many orders were created? | Distinct order ID | Usually requires exact data and reconciliation; HLL may not be suitable |

The distinct result depends on the **element definition**. The same request stream counted by user ID, session ID, IP, or device will yield different cardinalities. HLL does not know the meaning of the string the application passes in; Redis only processes the bytes representing the element.

### 2.1. Three Common Approaches

**Incrementing a counter:** each event calls INCR. Very fast and low memory, but it counts **events**, without deduplicating by user.

**Storing a Set:** each event calls SADD with the ID, then SCARD. The result is **exact**, and you can also use SISMEMBER, SMEMBERS, and SREM; in return, Redis must store data identifying each member.

**Using HyperLogLog:** each event calls PFADD with the ID, then PFCOUNT. The result is **approximate**, and HLL cannot be used to retrieve the list of IDs or verify with certainty whether an ID is already present. The sketch size has a small bound even when the number of elements grows very large.

| Criterion | INCR (counter) | SADD + SCARD (Set) | PFADD + PFCOUNT (HyperLogLog) |
| --- | --- | --- | --- |
| Count events | **Yes** | Not the direct purpose | No |
| Count unique values | No | **Exact** | **Estimate** |
| Memory growth with unique IDs | Negligible for one counter | Yes, proportional to member count | Nearly constant when in dense representation |
| Know if ID X is present | No | **SISMEMBER** | **Not possible** |
| List all IDs | No | Possible, at memory/read cost | No |
| Remove a specific ID | No | Has **SREM** | No |
| Union distinct across multiple groups | Not straightforward | SUNION/SCARD with detailed data | Multi-key PFCOUNT or PFMERGE to estimate union |
| Suitable for metrics requiring absolute precision | Only when counting the exact event type | Yes | **No** |

If dashboard statistics tolerate a small margin of error, HLL often has the advantage. If financial reporting, billing, access limits, or business operations require exact results, HLL does not replace a verifiable source of data.

## 3. Intuition Behind the HyperLogLog Algorithm

### 3.1. No Need to Remember Every Element

HLL does not store every ID encountered. Instead, it:

1. Passes each element through a **hash function** to obtain bits with a near-random distribution.
2. Uses part of the hash result to select a **register** (statistical bucket/cell).
3. Uses the remaining bit pattern, specifically the number of consecutive 0 bits before the first 1 bit, as an indicator of how many distinct elements the set may have seen.
4. Updates the statistic in the register, typically by **taking the maximum** between the old state and the new observation.
5. Combines the registers and applies correction mechanisms to estimate cardinality.

Intuition: if bits are distributed randomly, encountering a pattern with many leading 0 bits is rarer than encountering a pattern with few 0 bits. As more **distinct values** are observed, the probability of seeing rare patterns increases. HLL uses many registers to reduce the variance of the estimate.

~~~text
ID A -> hash -> select register 105 -> observe length of 0-bit run
ID B -> hash -> select register 881 -> update statistic
ID A -> same hash -> same observation -> usually does not change the register
...
Many registers -> estimate number of distinct IDs
~~~

This is a conceptual model rather than a bit-by-bit description of the Redis source code. The key takeaway is that **HLL compresses statistical information** and does not store a list of IDs.

### 3.2. Register Count, Memory, and Typical Error in Redis

Redis HyperLogLog uses **16,384 registers**. In the dense representation, each register essentially takes **6 bits**, so the register section is:

~~~text
16,384 registers × 6 bits = 98,304 bits
98,304 bits ÷ 8 = 12,288 bytes = 12 KiB
~~~

For Redis HLL, the relative standard deviation is commonly cited as about **0.81%**. This number is a **typical statistical error (standard error)**, not a guarantee that every PFCOUNT falls within ±0.81% of the true count.

| Quantity | Proper Interpretation |
| --- | --- |
| **16,384 registers** | Size of the core statistical structure |
| **~12 KiB dense** | Register data portion in dense representation; there is also Redis metadata and overhead |
| **Sparse encoding** | Redis can use a smaller sparse representation when cardinality/state is still low, then convert to dense when needed |
| **~0.81% standard error** | Statistical property of the estimator, not an absolute bound for every measurement |
| **PFCOUNT** | Estimates cardinality; returns an Integer to the application, containing no list of values |

For example, with a set of **1,000,000 truly distinct IDs**, 0.81% corresponds to roughly **8,100** in terms of standard error scale. This does **not** mean Redis is guaranteed to return within 991,900–1,008,100: deviation is random depending on the hashed data and estimation technique. Small cardinalities have their own correction mechanisms; do not take an example of 3 users returning exactly 3 as proof that HLL is always exact.

**Memory note:** “12 KiB” is not the exact footprint of every Redis HLL key. There are also the header, Redis object, key name, allocator, and sparse/dense encoding. Use **MEMORY USAGE** to measure on a real Redis version.

### 3.3. What Happens with Repeated Elements?

An ID passed to PFADD multiple times produces the same hash result, so it **does not increase the true cardinality**. The HLL state also typically does not change after the first observation sufficient to update the register.

However, because HLL stores finite statistical state, **two different IDs may fail to change any register**, and **a single register change does not necessarily make PFCOUNT jump by exactly 1**. Therefore:

- Do not use the PFADD return value to conclude with certainty “this user just appeared for the first time.”
- Do not use the difference between two close PFCOUNT results as an exact counter of new IDs.
- You can feed repeated event streams and accept that the estimated cardinality does not increase with every event.

## 4. Three Main Commands: PFADD, PFCOUNT, and PFMERGE

### 4.1. PFADD: Add Observed Elements

Syntax:

~~~text
PFADD key element [element ...]
~~~

Example:

~~~bash
redis-cli -p 6379 PFADD lab:hll:uv user-42 user-17 user-42
redis-cli -p 6379 PFADD lab:hll:uv user-58
redis-cli -p 6379 PFCOUNT lab:hll:uv
~~~

**PFADD** adds one or more elements into the **HLL summary**. Within a single Redis key, adding `user-42` again does not create a second member like a list. **PFCOUNT** after the sequence above usually gives an estimate near 3.

The return value of PFADD is an **Integer**:

| Result | What Does It Mean? | What Does It Not Mean? |
| --- | --- | --- |
| **1** | The HLL state was updated, or a new HLL key was created | Does not prove the distinct count increased by exactly 1 |
| **0** | No register state change needed to be written | Does not prove the element definitely appeared before |

PFADD can add multiple elements in a single command, yet **the result is still only 0 or 1**, not the count of new elements like SADD. If 100 new IDs are sent together, the response is **not** 100.

A PFADD command only adds statistical information. HLL does not retain the original IDs in a form that can be retrieved with a command equivalent to SMEMBERS.

### 4.2. PFCOUNT: Read Estimated Cardinality

Syntax:

~~~text
PFCOUNT key [key ...]
~~~

Single HLL case:

~~~bash
redis-cli -p 6379 PFCOUNT lab:hll:uv
~~~

Redis returns an **Integer** representing the estimated number of distinct elements. If the HLL key does not exist, PFCOUNT usually returns **0**, which does not mean the key was created. If the key contains data that is not a valid HLL representation, Redis may return an error instead of an estimate.

Multiple HLL case:

~~~bash
redis-cli -p 6379 PFCOUNT lab:hll:day1 lab:hll:day2
~~~

The command returns the estimate of the **union** of elements observed in both HLLs, **not** simply the sum of the two individual PFCOUNT values. An ID present on both day 1 and day 2 should mathematically contribute only one element.

Example:

~~~text
Day 1: {A, B, C} -> distinct = 3
Day 2: {B, C, D} -> distinct = 3
Union: {A, B, C, D} -> distinct = 4
~~~

Because it is an approximation, the number Redis returns may not match 4 exactly for every set/experiment. However, the **semantics** of multi-key PFCOUNT is to estimate the size of the union, **not** the addition 3 + 3 = 6.

### 4.3. PFMERGE: Write a Summary of the Union to a Key

Syntax:

~~~text
PFMERGE destkey sourcekey [sourcekey ...]
~~~

Example:

~~~bash
redis-cli -p 6379 PFMERGE lab:hll:union lab:hll:day1 lab:hll:day2
redis-cli -p 6379 PFCOUNT lab:hll:union
~~~

**PFMERGE** merges the HLL states, writes the result into **destkey**, and returns a status (usually **OK**). It does **not** return cardinality; to know the cardinality of the destination key, call **PFCOUNT**.

Choose a separate destination with a clear lifecycle. When accurate reporting for the current set of sources is needed, do not arbitrarily reuse a destination that already holds history from previous sources: a merge may include the existing state of the destination, resulting in values that no longer represent the intended time window. You can use **multi-key PFCOUNT** if you only need the union count without keeping the aggregated summary.

### 4.4. Quick Comparison of the Three Commands

| Command | Writes Data? | Returns | When to Use |
| --- | --- | --- | --- |
| **PFADD** | Yes, to the HLL key | Integer **0/1** based on state change | Processing events, recording observed IDs |
| **Single-key PFCOUNT** | Reads estimate, may update internal cache | Estimated Integer | Distinct dashboard for one group/time period |
| **Multi-key PFCOUNT** | Computes union estimate | Estimated union Integer | Distinct across multiple days/groups without storing an aggregate key |
| **PFMERGE** | Yes, writes destination HLL | **OK** status | Creating a union HLL for reuse |

**Remember:** PFADD 1/0 is a **structural state**, PFCOUNT is a **quantity estimate**, and PFMERGE is a **merge operation**. Do not use the response of one command to infer the result type of another.

## 5. An End-to-End Example: Daily Unique Users

### 5.1. Choosing the Right Input Identifier

Suppose we want to measure **daily active users (DAU)**, defined as the number of accounts with at least one valid activity during the day. Every event must be mapped to the same **stable user ID**:

~~~text
Home page    -> user-42
Search page  -> user-42
Product page -> user-42
Home page    -> user-17

PFADD hll:dau:2026-11-29 user-42 user-42 user-42 user-17
~~~

The cardinality estimate should be near 2, not near 4. If instead you send a unique **request ID** for each visit, HLL will estimate the **number of requests**, not the number of users. Similarly, using unnormalized emails or IDs from two different identity systems can cause the same person to be counted as multiple elements.

A reliable input convention requires:

- **Entity definition:** user ID, device ID, or session ID? Are bots, internal accounts, or anonymous users excluded?
- **Normalization:** the same entity must always produce the exact same byte sequence; avoid inconsistent uppercase/lowercase or different Unicode encodings.
- **Time:** is a day calculated in UTC, a market timezone, or the user's timezone? Every producer must apply the same rule.
- **Late events:** are events placed into the day of **event time** or reception time (**processing time**)? How are events handled if they arrive after the day is closed?
- **Security:** avoid putting raw sensitive identifiers into logs, key names, and telemetry; consider using technical IDs processed appropriately for personal data requirements.

HLL only solves **estimating distinctness after the element's identity has been determined**; it does not automatically fix poor quality or misdefinition of source data.

### 5.2. Assigning One HLL per Day

Example keys:

~~~text
metrics:dau:2026-11-28
metrics:dau:2026-11-29
metrics:dau:2026-11-30
~~~

Each day is an independent set of observations. Try two days with intentionally overlapping values:

~~~bash
redis-cli -p 6379 PFADD lab:hll:dau:day1 user-42 user-17 user-58
redis-cli -p 6379 PFADD lab:hll:dau:day2 user-17 user-58 user-99
redis-cli -p 6379 PFCOUNT lab:hll:dau:day1
redis-cli -p 6379 PFCOUNT lab:hll:dau:day2
redis-cli -p 6379 PFCOUNT lab:hll:dau:day1 lab:hll:dau:day2
~~~

In set terms, each day has 3 distinct users, while the **union of the two days** has 4 users. Multi-key PFCOUNT gives the estimate of the union. You must not calculate “two-day unique users” by adding the two daily unique counts together because `user-17` and `user-58` appear on both days.

### 5.3. Weeks, Months, and Multi-Day Windows

To estimate **weekly active users (WAU)** or **monthly active users (MAU)**:

1. Maintain daily HLLs with consistent ID and timezone rules.
2. Select the exact days belonging to the reporting window.
3. Call **PFCOUNT day1 day2 ... dayN** to get the union estimate, or PFMERGE into a dedicated result key if it needs to be reused.
4. Do not sum daily PFCOUNT values; overlapping IDs cause double-counting in the sum.

~~~text
Daily HLL 1 ─┐
Daily HLL 2 ─┼─> Union estimate (multi-key PFCOUNT)
Daily HLL 3 ─┘                     |
                                   v
                            Approximate WAU
~~~

For a **rolling 7-day** window, each report must pull the exact 7 buckets currently in the window; calendar-week aggregations may include different days. If you need results for the **last 24 hours down to the minute**, a one-day bucket is too coarse: you can design hourly or smaller-interval buckets and merge the relevant ones, accepting the key overhead and window-boundary variance.

### 5.4. Grouping by Tenant, Product, or Region

The key schema can be extended:

~~~text
metrics:uv:tenant:alpha:2026-11-29
metrics:uv:tenant:beta:2026-11-29
metrics:uv:region:vn:2026-11-29
metrics:uv:region:sg:2026-11-29
~~~

Clarify the question being asked:

- **Unique users of tenant alpha:** PFCOUNT the single tenant alpha key.
- **Unique users across both alpha and beta:** PFCOUNT both keys; the same user in both tenants is counted once if the same ID system is used.
- **Total unique user–tenant relationships:** if a user in two tenants needs to contribute 2, you must pass a **composite identifier** like `alpha:user-42` and `beta:user-42` as elements, or compute separate metrics according to the exact definition.

There is no “default right” choice when data is grouped; HLL counts **the element strings you provide**, and how you define identifiers determines what the metric means.

## 6. Using Unions of Multiple HLLs and Avoiding Miscalculated Intersections

### 6.1. What Does Union Mean?

Given daily sets A and B:

~~~text
A = {user-1, user-2, user-3, user-4}
B = {user-3, user-4, user-5}

|A|       = 4
|B|       = 3
|A ∪ B|   = 5
|A ∩ B|   = 2
~~~

`PFCOUNT A B` estimates **|A ∪ B|**. It neither provides the list of members in `A ∪ B` nor directly tells you that **user-3 and user-4** are the two intersecting members.

PFMERGE can persist the summary of `A ∪ B` for reuse:

~~~bash
redis-cli -p 6379 PFMERGE lab:hll:union:days lab:hll:dau:day1 lab:hll:dau:day2
redis-cli -p 6379 PFCOUNT lab:hll:union:days
~~~

The PFMERGE response is `OK`, while PFCOUNT returns the estimated cardinality. The source keys remain the HLLs for their respective days; do not blindly use a union key that already contains multiple old windows as the data source for a new report.

### 6.2. Can You Estimate the Intersection of Two Sets?

In set theory:

~~~text
|A ∩ B| = |A| + |B| - |A ∪ B|
~~~

You can **indirectly estimate** the right-hand side using PFCOUNTs. However, when the intersection is very small compared to two large sets, subtracting three numbers **that all have statistical error** can make the relative error of the intersection huge, or even yield a negative result. It must not be treated as an exact intersection calculation.

Example:

~~~text
Day A distinct ≈ 100,000
Day B distinct ≈ 100,000
Union distinct ≈ 199,500
Inferred intersection ≈ 500
~~~

Errors on the order of hundreds or thousands in the large quantities can overwhelm the intersection figure of 500. If you need to reconcile retention between two days or identify the list of returning users, options include Redis Set, an analytical database, or a specialized structure built for set-intersection queries.

### 6.3. An ID Cannot Be Removed from an HLL

HLL does not keep a list to perform:

~~~text
PFREMOVE hll user-42  # There is no equivalent Redis HyperLogLog command.
~~~

Suppose an event is identified as a bot and needs to be excluded from the metric. You **cannot** simply send a subtraction or remove-member operation to an already written HLL. To restore an accurate result under the new filter, you must rebuild the HLL from the filtered **raw event source**, or redesign the buckets/data source to support reprocessing.

This particularly affects metrics subject to adjustment or personal data deletion requests. Do not treat “HLL cannot list IDs” as proof that all privacy, deletion, or data governance requirements are automatically satisfied; you must consider the raw event data, hashed IDs, backups, retention periods, and system obligations.

## 7. Memory, Performance, and Update Cost

### 7.1. What Does 12 KiB Mean at System Scale?

A dense HLL has a register section of roughly 12 KiB. As a **hypothetical** example with 365 daily buckets for one metric, the dense register portion is approximately:

~~~text
365 × 12,288 bytes ≈ 4.49 million bytes (about 4.28 MiB)
~~~

This only multiplies the register portion, **not counting** key names, object metadata, allocator overhead, persistence, and replicas. If there are 1,000 tenants, each with daily buckets, the number of **keys** grows as `tenants × days`, even though the size of **each HLL** does not grow with the number of users. Thus HLL can save enormous memory compared to Set, but it is not free when grouped too granularly.

Redis can start with a less memory-intensive **sparse encoding** and switch to **dense encoding** as the state becomes complex. The **12 KiB** figure is a useful benchmark for the dense representation, not the exact RAM you will see via `INFO memory`.

### 7.2. Complexity and Read Frequency

**PFADD** updates registers per element; with N elements in one command, cost grows with the number of elements sent. **Single-key PFCOUNT** can leverage an estimated value cached inside the structure when appropriate; multi-key PFCOUNT must merge summaries to estimate the union. Even though an HLL is small, querying the union of **very many keys** at high frequency still incurs significant CPU and network cost.

When used for dashboards:

- Batch observed IDs into moderately sized PFADD calls instead of one Redis request per event if throughput and latency allow.
- Cache PFCOUNT results at the reporting layer for a reasonable interval when millisecond-level updates are unnecessary.
- Use multi-key PFCOUNT for ad hoc queries; consider PFMERGE into an aggregate key when the same union is queried repeatedly.
- Do not let the bucket count grow excessively or query thousands of buckets on every page load if reports can be precomputed periodically.
- Monitor **p95/p99 latency**, **INFO commandstats**, **SLOWLOG**, total HLL key count, and RAM usage per bucket group.

**Do not confuse “small sketch memory” with “the entire workload is cheap.”** Events per second, key count, merge frequency, and the Redis–Java network path still impact actual resources.

### 7.3. Measuring on Real Redis

~~~bash
redis-cli -p 6379 TYPE lab:hll:uv
redis-cli -p 6379 MEMORY USAGE lab:hll:uv
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 SLOWLOG GET 10
~~~

**TYPE** of a Redis HyperLogLog normally returns **string**, because Redis stores the sketch in a binary representation compatible with the Redis String type. This does **not** mean it is a text string for the application to GET and edit manually. **GET** may return a binary payload unsuitable for human reading; do not overwrite it with SET or APPEND if you want to keep a valid HLL structure.

**MEMORY USAGE** helps estimate the actual memory of a key. If the command returns null because the key does not exist, you cannot infer that all HLLs in the system have the same footprint. SLOWLOG reflects Redis command execution time above a threshold, excluding full network wait or Java connection pool time.

## 8. TTL, Buckets, and Report Stability

### 8.1. How Long Should a Daily HLL Persist?

HLL does not have per-element TTLs. Expiration **EXPIRE/TTL** applies to the **entire Redis key**:

~~~bash
redis-cli -p 6379 PFADD lab:hll:ttl user-42 user-17
redis-cli -p 6379 EXPIRE lab:hll:ttl 604800
redis-cli -p 6379 TTL lab:hll:ttl
~~~

Here, 604,800 seconds equals 7 days. If an HLL expires, `PFCOUNT key` returns 0 because the key is gone, which does not mean **there were actually no users on that day**. A result of 0 from an expired bucket that lost its data is very different from a true cardinality of 0.

In a reporting system, you must design for:

1. **Retention longer than the reporting window:** if computing a rolling 7-day WAU, buckets must exist at all query times within the window, plus time for late-arriving events and operations.
2. **Defining days by event time or processing time:** all services must be consistent.
3. **Handling late arrivals:** if an old daily bucket has already expired, adding late events can recreate the HLL with only partial data and skew numbers without any Redis error.
4. **Not automatically resetting TTL on every event** if the policy requires the bucket to expire at a fixed deadline; continual renewal can extend retention unintentionally.
5. **Source data and rebuild capability:** if a metric is important, keep sufficient raw data in an appropriate store to recompute it when needed.

### 8.2. Avoiding the Gap Between PFADD and EXPIRE

A PFADD creating a new HLL and a subsequent EXPIRE are **not atomic together**. If a worker crashes in between, the key may end up without a TTL. When every write must enforce an expiration policy, a short Lua script can check first creation, PFADD, and EXPIRE in **a single execution**:

~~~lua
-- KEYS[1]: HLL bucket
-- ARGV[1]: observed ID
-- ARGV[2]: retention in seconds, positive integer
local ttl = tonumber(ARGV[2])
if not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply('ERR invalid retention')
end

local newKey = (redis.call('EXISTS', KEYS[1]) == 0)
local changed = redis.call('PFADD', KEYS[1], ARGV[1])
if newKey then
    redis.call('EXPIRE', KEYS[1], ttl)
end
return changed
~~~

This script fits a **unified writer path**: when the HLL is newly created, it attaches the TTL immediately; when the key already exists, it preserves the existing TTL. The script returns the change status from PFADD, **not** the distinct count. You must control key schemas, retention values, script execution permissions, error handling, and execution time. If another writer path pre-creates a bucket and forgets the TTL, the `newKey` branch will not fix that bucket automatically; you need a process to audit and repair keys missing TTLs.

**Point to note:** a TTL measured from *bucket creation time* is not the same as a TTL measured from *end of day*. If the goal is to keep data until a fixed cutoff, calculate the expiry timestamp from the bucket policy and use the appropriate absolute expiration command. If data arrives late, decide when buckets close, the maximum lateness threshold, and how to backfill.

### 8.3. Does PFADD Remove an Existing TTL?

A PFADD on an existing HLL typically updates the structure in place on that key **without clearing its TTL** the way SET replaces a String key. However, PFADD when the key does not exist can **create a new key with no TTL** if the application does not set an expiration. Therefore, the expiration policy must be explicitly established right when initializing the bucket.

### 8.4. Do Not Use HLL as the Single Source of Truth for Adjustable Metrics

A daily HLL can be accurate in **the semantics of the target set** while still having approximate error; furthermore, bots, late events, merged user IDs, or data deletions can require end-of-period numbers to be recalculated. Because individual elements cannot be removed, HLL fits the role of a **rebuildable summary** backed by a raw event source.

If the raw source's retention is shorter than the HLL retention, the ability to recompute may be lost. This is a **data governance** decision, not just a Redis optimization.

## 9. Java Lettuce: Recording User IDs and Reading Distinct Counts

Java applications should use a Redis client that supports HyperLogLog commands rather than manually handling the key's binary format. The example below uses **Lettuce** with a lab Redis instance without TLS/password; in production, configure authentication, transport encryption, connection/pool settings, timeouts, and an appropriate dependency version.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

public final class DistinctUserCounter {
    private DistinctUserCounter() {}

    private static String keyForDay(Instant eventTime) {
        LocalDate day = LocalDate.ofInstant(eventTime, ZoneOffset.UTC);
        return "lab:java:hll:dau:" + day;
    }

    private static void recordUser(
            RedisCommands<String, String> redis,
            Instant eventTime,
            String userId) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId must not be blank");
        }
        String key = keyForDay(eventTime);

        // PFADD returns 0/1 based on HLL state change,
        // NOT an indicator of whether userId is unique.
        Long changed = redis.pfadd(key, userId);
        System.out.println("HLL state changed: " + changed);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            Instant day1 = Instant.parse("2026-11-28T08:00:00Z");
            Instant day2 = Instant.parse("2026-11-29T08:00:00Z");

            String k1 = keyForDay(day1);
            String k2 = keyForDay(day2);
            redis.del(k1, k2);  // Used only in the lab for a clean initial state.

            recordUser(redis, day1, "user-42");
            recordUser(redis, day1, "user-17");
            recordUser(redis, day1, "user-42");
            recordUser(redis, day2, "user-17");
            recordUser(redis, day2, "user-58");

            Long day1Distinct = redis.pfcount(k1);
            Long day2Distinct = redis.pfcount(k2);
            Long twoDayDistinct = redis.pfcount(k1, k2);

            System.out.println("Day 1 unique estimate: " + day1Distinct);
            System.out.println("Day 2 unique estimate: " + day2Distinct);
            System.out.println("Union estimate: " + twoDayDistinct);

            String unionKey = "lab:java:hll:union";
            redis.del(unionKey);
            String mergeStatus = redis.pfmerge(unionKey, k1, k2);
            System.out.println("Merge status: " + mergeStatus);
            System.out.println("Merged estimate: " + redis.pfcount(unionKey));

            redis.del(k1, k2, unionKey);  // Clean up lab keys only.
        } finally {
            client.shutdown();
        }
    }
}
~~~

In this example:

- **recordUser** normalizes event time to **UTC**, rather than implicitly using the Java machine's local time. A multi-service application must agree on the timezone choice.
- **pfadd** returns **Long 0/1**; do not use that value to emit a “new user received” event.
- **pfcount with one or more keys** returns a **Long** representing estimated cardinality, not a list length.
- **pfmerge** returns an operation status, after which you must call **pfcount** on the merged key if you want the estimate.
- **del** in the demo is solely for practice; never delete production buckets every time the application starts.

If an older Lettuce version has different overload declarations or return types, check the API/JavaDoc for your exact dependency version. **Redis Cluster** requires `RedisClusterClient` instead of standalone `RedisClient`, along with addressing multi-key same-hash-slot constraints discussed later.

### 9.1. Java Production Considerations

**Avoid one PFADD per request when unnecessary:** At high throughput, you can batch multiple IDs into a single PFADD for the same day/tenant key. Batching reduces round trips, though it increases ingestion latency and may require buffering/retry mechanisms.

**Keep byte encoding stable:** Two Java services must not have one using leading zeros in user IDs and the other stripping them, or one storing `"User-42"` and another `"user-42"` if they truly represent the same person. HLL sees them as two distinct elements.

**Decouple the data source from metrics:** If HLL is only for dashboards, events can be sent through a pipeline/Stream so a consumer updates the statistics. That reduces coupling on the request path, though you must account for delay, duplicates, failures, and replayability.

**Do not let timeouts turn into incident-driven skew:** HLL tolerates duplicate inputs fairly well in terms of cardinality, so retrying the same PFADD with the same ID and same key is usually safer than retrying `INCR`. However, if the retry selects a **different daily key** because it uses the current clock instead of event time, the same event can be written to **two different buckets**, corrupting time-based analysis.

### 9.2. Java Data Fields to Distinguish

~~~text
eventId:   "request-abc-123"   -> identifies a single event
userId:    "user-42"           -> identifies the user to count
eventTime: "2026-11-29T08:00:00Z"

HLL key = "metrics:dau:2026-11-29"
HLL element = "user-42"
~~~

Do not use **eventId** as the element when you want to count **users**. If a user ID can change (account merge, tenant migration, account deletion), define your historical analysis policy before finalizing the metric.

## 10. CLI Lab: Comparing HyperLogLog with Set

The commands below use a lab Redis instance at **127.0.0.1:6379**. Use only keys prefixed with **lab:hll:**; do not run on live data without authorization. To ensure reproducible results, clean up lab keys before starting.

### Step 1 — Initialize an HLL and a Reference Set

~~~bash
redis-cli -p 6379 DEL lab:hll:sample lab:hll:exact
redis-cli -p 6379 PFADD lab:hll:sample user-1 user-2 user-3
redis-cli -p 6379 SADD lab:hll:exact user-1 user-2 user-3
redis-cli -p 6379 PFCOUNT lab:hll:sample
redis-cli -p 6379 SCARD lab:hll:exact
~~~

On a small dataset, both results are usually 3. **SCARD is the exact count**, whereas **PFCOUNT is still an estimate**, even when they happen to match. You cannot use an exact match on a small sample to prove HLL has no error.

### Step 2 — Feed Repeated Elements

~~~bash
redis-cli -p 6379 PFADD lab:hll:sample user-2 user-2 user-3
redis-cli -p 6379 SADD lab:hll:exact user-2 user-2 user-3
redis-cli -p 6379 PFCOUNT lab:hll:sample
redis-cli -p 6379 SCARD lab:hll:exact
~~~

Expect the Set to still have 3 members. HLL maintains an estimate close to 3. The PFADD 0/1 response indicates whether the statistical structure changed; the SADD response is the exact number of **new** members added to the Set. This is a key difference between the two command types.

### Step 3 — Compare Membership Checking Capabilities

~~~bash
redis-cli -p 6379 SISMEMBER lab:hll:exact user-2
redis-cli -p 6379 SISMEMBER lab:hll:exact user-99
redis-cli -p 6379 SMEMBERS lab:hll:exact
~~~

Set accurately answers that `user-2` is present and `user-99` is absent, while also allowing you to list members. HyperLogLog has no equivalent to SISMEMBER/SMEMBERS to tell which IDs were observed.

### Step 4 — Two Days with Overlapping Users

~~~bash
redis-cli -p 6379 DEL lab:hll:d1 lab:hll:d2 lab:hll:merged
redis-cli -p 6379 PFADD lab:hll:d1 user-1 user-2 user-3
redis-cli -p 6379 PFADD lab:hll:d2 user-2 user-3 user-4
redis-cli -p 6379 PFCOUNT lab:hll:d1
redis-cli -p 6379 PFCOUNT lab:hll:d2
redis-cli -p 6379 PFCOUNT lab:hll:d1 lab:hll:d2
~~~

In set theory, each day's distinct count is 3 and the two-day distinct count is 4. Redis returns the corresponding **estimates**. If you add the daily PFCOUNTs together, you easily get 6 by mistake and double-count `user-2` and `user-3`.

### Step 5 — Create a Union Summary

~~~bash
redis-cli -p 6379 PFMERGE lab:hll:merged lab:hll:d1 lab:hll:d2
redis-cli -p 6379 PFCOUNT lab:hll:merged
redis-cli -p 6379 TYPE lab:hll:merged
redis-cli -p 6379 MEMORY USAGE lab:hll:merged
~~~

PFMERGE returns `OK`; `PFCOUNT merged` is the union estimate. TYPE usually returns **string** due to how Redis stores HLL. MEMORY USAGE measures the HLL's actual memory at that moment, which may be lower than the dense representation footprint while the set is still small.

### Step 6 — Observe TTL Behavior

~~~bash
redis-cli -p 6379 EXPIRE lab:hll:d1 120
redis-cli -p 6379 TTL lab:hll:d1
redis-cli -p 6379 PFADD lab:hll:d1 user-5
redis-cli -p 6379 TTL lab:hll:d1
~~~

A live HLL key can continue receiving PFADD while its TTL continues counting down. **If you wait longer than 120 seconds**, key `d1` may expire; `PFCOUNT d1` will return 0, which is not proof that the day had no users.

### Step 7 — Check Improper Operations and Clean Up the Lab

Do not use SET, APPEND, or write a JSON String onto an HLL key to “update metrics”: it destroys the valid sketch state. Do not run PFADD on a key holding a Set or Hash expecting Redis to automatically convert the data type to HLL.

~~~bash
redis-cli -p 6379 DEL lab:hll:sample lab:hll:exact
redis-cli -p 6379 DEL lab:hll:d1 lab:hll:d2 lab:hll:merged
redis-cli -p 6379 DEL lab:hll:uv lab:hll:ttl lab:hll:dau:day1 lab:hll:dau:day2
redis-cli -p 6379 DEL lab:hll:union:days
~~~

DEL returns **the number of keys actually deleted**; during practice, clean up scoped data rather than calling `FLUSHDB`/`FLUSHALL`.

## 11. Error and Troubleshooting Table for HyperLogLog

| Situation | Meaning | Action |
| --- | --- | --- |
| **PFADD returns 0** | Statistical state unchanged | Do not infer whether the ID is present/absent; this is a valid result |
| **PFADD returns 1** | HLL state changed or was created | Do not infer distinct count increased by exactly 1 |
| **PFCOUNT returns 0** | Estimate is 0, or key does not exist | Check whether the key expired/was deleted and whether the pipeline writes data properly |
| **PFCOUNT differs from SCARD** | Approximate error may be normal | Evaluate error distribution on test sets, element definitions, and acceptance threshold |
| **WRONGTYPE** | Key is a Redis type not accepted for HLL | Use a separate HLL key namespace; avoid reusing the same key for Set/Hash/ZSet |
| **Invalid HyperLogLog string** | HLL payload was overwritten/corrupted or invalid | Inspect SET/APPEND code paths; recover from event source |
| **NOAUTH / NOPERM** | Missing authentication or permission on command/key | Check ACL, account, and client configuration |
| **OOM** | Redis lacks memory under current write policy | Check `maxmemory`, bucket count, memory, and eviction |
| **READONLY** | Client sent a write to a read-only replica | Rediscover primary/master |
| **MOVED / ASK** | Redis Cluster requires redirection | Use a cluster-aware client; check topology |
| **CROSSSLOT** | PFCOUNT/PFMERGE uses multiple keys in different Cluster slots | Design hash tags or use an appropriate aggregation strategy |
| **Timeout / disconnect** | Uncertain whether request was processed | Bounded retry with the same event ID and same bucket; monitor stats and backlog |

Do not treat Redis HLL like a Set with a full command suite. Redis represents HLL on top of String, but HLL commands require a **valid formatted payload**; `TYPE string` does **not** guarantee that any String is an HLL.

### 11.1. Measuring Error Instead of Checking Only a Small Example

A test suite can generate deterministic IDs (no sensitive data needed), write simultaneously to a separate **Set** and **HLL**, and compare:

~~~text
exact = SCARD(setKey)
estimate = PFCOUNT(hllKey)
absolute_error = abs(estimate - exact)
relative_error = absolute_error / exact   (only when exact > 0)
~~~

Evaluate multiple set sizes, distributions, and ID sets representative of real workloads, while measuring RAM and throughput. **One test run with a low `relative_error`** is no guarantee that the system always stays below a hard error threshold.

HLL error is statistical error from the estimation algorithm. Identity bugs (one user split into two IDs), events dropped in the pipeline, wrong timezone buckets, or evicted data are **systemic errors**; they can be much larger and are not explained away by citing the 0.81% figure.

## 12. Redis Cluster, Replication, and Metric Reliability

### 12.1. An HLL Key Always Belongs to One Hash Slot

In Redis Cluster, each HLL is **a single Redis key**, so the entire HLL state for that key resides in **one hash slot**. Redis does not split the registers of a single HLL across multiple masters.

~~~text
metrics:dau:2026-11-28  -> one slot
metrics:dau:2026-11-29  -> possibly a different slot
metrics:dau:2026-11-30  -> possibly a different slot
~~~

Single-key **PFADD** is a single-key operation, matching slot routing. However, **multi-key PFCOUNT** and **PFMERGE** touch multiple Redis keys. In Redis Cluster, keys in a multi-key operation generally **must belong to the same hash slot**; otherwise, the server may return **CROSSSLOT**.

Example design with hash tags:

~~~text
metrics:dau:{tenant-42}:2026-11-28
metrics:dau:{tenant-42}:2026-11-29
metrics:dau:{tenant-42}:2026-11-30
~~~

The three keys share the tag **tenant-42** and therefore map to the same slot; PFCOUNT/PFMERGE operations on those exact keys can satisfy the slot requirement. This is a **per-tenant co-location** decision, not always optimal for performance.

### 12.2. Trade-off Between Direct Merging and Load Distribution

| Key Design | Benefit | Limitation |
| --- | --- | --- |
| **One shared tag across all days of a tenant** | Multi-day PFCOUNT/PFMERGE is convenient due to same slot | All buckets of that tenant land on one shard; a large tenant can create a hot slot |
| **Each day has an independently hashed key name** | Can distribute event load across masters | Cross-slot PFCOUNT/PFMERGE cannot run as a single server-side multi-key command |
| **Buckets by tenant and smaller subgroups** | Opportunity to distribute load further | Getting tenant-wide distinct counts requires an appropriate sketch/bucket aggregation mechanism |
| **One global HLL** | Simple for measuring period-wide distinct count | One key/slot can become hot, and individual windows cannot be stored separately |

When you need to merge HLLs residing in different slots, **do not add their PFCOUNTs together** because that double-counts. You must have a clearly designed strategy: route events into an analytics pipeline that builds mergeable buckets, re-aggregate from the event source, or use valid sketch-processing tools at another layer with controlled encoding/compatibility rules. Do not concatenate raw bytes of two HLL payloads and treat that as a union.

If a client library implements a multi-key operation by splitting requests and combining results itself, verify its **semantics**: summing individual PFCOUNTs is not equivalent to Redis's union PFCOUNT. Test cross-slot behavior and failover before deploying dashboards to production.

### 12.3. Failover and Unreplicated Writes

Redis replication is typically **asynchronous**. After PFADD responds to the client, the new register state may not have reached the replica yet. If the primary fails and a replica is promoted to primary, some recent HLL updates near the failure time may be lost.

With HLL, you can **replay events that have stable IDs and map to the correct buckets** to rebuild/mitigate data loss, provided the system retains sufficient source events. Still, retrying when execution status is unknown must be bounded and aligned with event time, retention, and deduplication policies. If events arrive after a bucket has expired, rewriting them can create an incomplete HLL.

HLL does not provide snapshots of raw events and does not replace RDB/AOF, replication, or backups. If Redis only holds rebuildable statistics, define the maximum acceptable delay/gap for dashboards. If a metric drives critical business decisions, consider keeping raw data in a durable analytical system.

## 13. Choosing HyperLogLog or Another Solution?

### 13.1. Decision Table

| Requirement | Consider | Why |
| --- | --- | --- |
| Estimate DAU/WAU over very high event volume | **HyperLogLog** | Small memory footprint, statistical error accepted |
| Total views or clicks | **INCR/INCRBY** | Counts events, no distinctness needed |
| Know exact number of unique users | **Set** or exact-distinct data store | HLL error is unacceptable |
| Check whether user X has appeared | **Set / database** | HLL does not support membership queries |
| Retrieve list of users to notify | **Set / database** | HLL does not store the list of elements |
| Delete or edit a specific ID | **Set / deletable source data** | HLL does not support removing members |
| Count distinct over integer IDs in a small known range | **Bitmap** may fit | Suits bounded numeric IDs, supports bit operations and queries; memory depends on ID range |
| Rank users by score | **Sorted Set** | HLL does not store scores or rankings |
| Multi-attribute analytics and flexible historical analysis | **Analytical data store** | Easier to slice, adjust definitions, and audit |
| Fast stats that can be recomputed on failure | **Event source + HLL as serving layer** | Decouples source of truth from summary layer |

**Bitmap** is also an effective structure in certain distinct-counting problems where IDs map to small, stable bit positions; however, if IDs are spread across a very large numeric range, a bitmap consumes memory proportional to the **highest bit offset**, not the active user count. HLL does not require knowing a bounded integer ID range in advance.

### 13.2. When Is HLL the Wrong Choice?

Do not choose HLL as primary data when:

- Differences of a few elements determine **billing, payments, hard quotas, or authorization**.
- You need to **return the exact set of users** or check a specific user.
- You need to **delete an element** or recompute solely from the sketch after filtering rules change.
- You need the **exact intersection** of very large sets whose overlap is small.
- Element counts are small, an exact Set is simple, memory is ample, and the data serves multiple other queries.
- Input ID quality is poor, events are dropped, or buckets expire too early; using HLL only hides the problem instead of fixing it.

### 13.3. Designing Metrics for Both Accuracy and Recoverability

A common architecture:

~~~mermaid
flowchart TB
    A["Application / events"] --> B["Event source or durable data store"]
    B --> C["Consumer normalizes ID and event time"]
    C --> D["PFADD into bucketed HLL"]
    D --> E["PFCOUNT / PFMERGE or union"]
    E --> F["Approximate distinct dashboard"]
    B --> G["Exact reconciliation / rebuild on demand"]
~~~

The diagram above is **one approach**, not a mandatory requirement. For low-stakes caches or analytics, applications can write PFADD directly to Redis. But when figures need verification or adjustment, a normalized event source makes rebuilding and reconciliation far more effective.

## 14. Implementation Checklist and Self-Check Questions

### 14.1. Technical Checklist

Before deploying HLL to production, answer:

1. **What does the metric measure?** User ID, session ID, IP, request ID, or tenant–user pair? Do all services share the same definition?
2. **Is the error acceptable?** Does ~0.81% standard error fit business decisions, and is there a separate budget for systemic errors?
3. **How are IDs normalized?** Have duplicate IDs, account renames, identity syncing, Unicode encoding, and privacy been reviewed?
4. **Which time buckets?** UTC or local timezone, event time or processing time, and are late arrivals handled?
5. **How long is retention?** Is it long enough for WAU/MAU, delayed reports, backups, and rebuild workflows?
6. **Is multi-key union needed?** In Cluster, do those keys share a slot or is another aggregation mechanism in place?
7. **Could one HLL key become hot?** Monitor PFADD throughput, latency, connections, and merge cost.
8. **Can it be recovered on data loss?** Does the event source retain sufficient data and rebuild rules?
9. **Are access permissions right?** ACL/TLS, no logging sensitive data, and no modifying HLL payloads with ordinary String commands.
10. **Is accuracy tested?** Compare against SCARD on test datasets and verify the metric definition.

### 14.2. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| “PFADD returning 1 means there is exactly one new user.” | 1 only indicates a sketch/key state change, not an exact count of new distinct elements. |
| “PFADD returning 0 means the user already exists.” | Two different IDs can both leave the HLL state unchanged; membership cannot be determined. |
| “PFCOUNT is always accurate within ±0.81%.” | 0.81% is the typical standard error, not an absolute error-bound guarantee. |
| “PFCOUNT day1 + PFCOUNT day2 is WAU.” | Users appearing on multiple days get double-counted; you must estimate the union. |
| “PFMERGE returns the distinct count.” | PFMERGE writes the merged sketch and returns a status; PFCOUNT returns the estimate. |
| “Something like SREM can remove a user from HLL.” | HLL does not support deleting individual members or listing IDs. |
| “HLL is a String so SET/APPEND can be used freely.” | The HLL payload is formatted binary data; regular String writes corrupt `PF*` usability. |
| “One large bucket automatically splits across masters.” | One Redis key belongs to one slot; load distribution requires partitioning design. |
| “HLLs in different slots can still be unioned in one PFCOUNT in Cluster.” | Multi-key commands must obey Cluster slot constraints. |
| “HLL fixes dropped events or bad user IDs.” | HLL only estimates from inputs received; bad source data still produces bad metrics. |
| “TTL expired and PFCOUNT returned 0 means 0 users that day.” | The key may be gone; missing data does not mean zero activity. |

### 14.3. Self-Check

1. A user opens a page 50 times. In an HLL counting distinct user IDs, how many elements does that user contribute in cardinality terms?
2. Why can using INCR instead of PFADD to calculate DAU lead to overcounting?
3. Does PFADD returning 1 prove that an ID has never appeared before?
4. What data type does PFCOUNT on a single HLL key return? Can the recorded IDs be listed?
5. One day has A, B, C; another has B, C, D. Why shouldn't you add the two distinct counts to get the two-day distinct count?
6. Does a standard error of ~0.81% mean every estimate errs by no more than 0.81%?
7. To determine users who returned on both days with high accuracy, is taking the difference of two HLLs sufficient?
8. When a bucket expires via EXPIRE, what does PFCOUNT returning 0 indicate, and how do you distinguish it from a day with no activity?
9. In Redis Cluster, can two HLLs in different slots use a single PFMERGE command directly?
10. Why must the exact event time be used when retrying PFADD after a timeout?
11. What dense memory baseline (excluding overhead) do 16,384 registers at 6 bits/register yield?
12. When should Set be used instead of HLL?

**Hints:** (1) one; (2) INCR counts events; (3) no; (4) estimated Integer, cannot list IDs; (5) overlapping elements exist, so a union is needed; (6) no; (7) no, error from subtraction can be large; (8) the key may be missing, so check existence and retention; (9) no if in different slots per multi-key rules; (10) to retry the same event into the right bucket; (11) 12,288 bytes = 12 KiB for registers; (12) when exact count, membership, listing, or member deletion is needed.

**Conclusion:** Redis HyperLogLog is a useful tool for **approximately counting distinct values** in a large stream with low memory cost. PFADD updates sketch state; PFCOUNT returns a cardinality or union estimate; PFMERGE creates a union summary. HLL's value comes from accepting statistical error to save memory, **not** from replacing all capabilities of Set. In a Java system with TTLs, replication, and Redis Cluster, tightly design ID definitions, time windows, slot boundaries, recovery policies, and error handling before using HLL for dashboards or reports.
