# Tracking Active Users with Bitmaps and HyperLogLog

This hands-on exercise records daily active users using two Redis structures: Bitmap for exact counting when a suitable ID mapping exists, and HyperLogLog for estimating distinct element counts with small memory. You will use the same event set to compare results, test duplicates, union multiple days, and measure actual memory usage.

The point to clarify is which questions each structure can answer. A Bitmap can check whether a user was active if their offset is known. HyperLogLog serves only cardinality estimation; it has no API to list or check membership of individual users.

Commands target Redis 7.2 as the baseline, and illustrative Java code uses Jedis 5.1. Operate only on a practice Redis instance or fixture keys dedicated to your test run.

## 1. Define the Metric Before Writing Data

Exercise contract:

| Attribute | Convention |
|---|---|
| Scope | One tenant within one business day |
| Business day | In Asia/Ho_Chi_Minh |
| User | One stable ID, normalized per contract |
| Activity | At least one valid event on that day |
| Multiple events same user/day | Counted as only one active user |
| Multi-day aggregation | Count the set of distinct users, do not mechanically sum daily counts |

Daily active users, often called DAU, differs from request count or event count. One user sending 100 requests still contributes only one element to that day's active-user set.

The exercise uses calendar days. Unioning seven daily buckets does not automatically yield an exact "168 hours from the current instant" window. If a sliding window is needed, another time-bucketing and aggregation approach must be chosen accordingly.

## 2. Choose the Structure by the Question

| Capability | Bitmap | HyperLogLog |
|---|---|---|
| Distinct count | Exact if ID mapping is correct and data is complete | Estimated |
| Check if a user was active | GETBIT with corresponding offset | Membership not supported |
| Union multiple days | BITOP OR then BITCOUNT | Multi-key PFCOUNT or PFMERGE |
| Intersect daily sets | Can use BITOP AND | No equivalent exact intersection |
| Remove a user from set | Can clear bit if semantically valid | No command to remove an individual element |
| Memory | Depends on largest offset, not just number of 1 bits | HLL structure has bounded size per representation |
| ID requirement | Needs stable integer offset, collision-free | Can use stable string IDs directly |

Bitmap is not an independent Redis data type at the TYPE level; it uses String and bit commands. HyperLogLog is also stored inside String with its own format. TYPE returning String does not prove two keys share the same byte contract.

## 3. Mapping User ID to Offset Is Part of Correctness

Small fixture set:

| User ID | Bitmap Offset |
|---|---:|
| u-alice | 0 |
| u-binh | 1 |
| u-chi | 2 |
| u-dung | 3 |

An offset must belong to exactly one identity within the mapping scope and remain stable across the days being aggregated. If on day one offset 1 is u-binh but on day two it is u-dung, the OR operation no longer counts distinct people accurately.

Do not use an arbitrary hash function to turn user IDs into bits and still call the result exact. Two colliding users will set the same bit and cause undercounting.

In a real system, a sequential numeric ID allocator or a managed bidirectional mapping table may be required. The cost of storing the mapping, allocating IDs concurrently, and recovering the mapping must also be accounted for; it is not free just because the Bitmap itself is small.

## 4. Avoid Sparse and Excessively Large Offsets

Approximate Bitmap content length:

```text
required bytes = floor(largest_offset / 8) + 1
```

Setting a bit at a very distant position can cause Redis to allocate a String containing many zero bytes in between. Bitmap is not automatically a sparse structure keyed by a list of set IDs.

At the exercise's Redis baseline, SETBIT offsets fall within the corresponding String bitmap limit, which has a very large maximum compared to many lab exercises. However, the server limit is not an appropriate application budget.

For example, a non-business ID around one billion can drag along about 125 million bytes of content just to set one bit. Do not test such allocations on a shared Redis instance. Set a small, intentional offset limit in fixtures.

A universe of ten million offsets needs about 1.25 million bytes of content per Bitmap even if only a fraction of users near the end of the range are active. HLL may fit better if only an approximate count is needed and membership is not required.

## 5. Designing Keys to Union Multiple Days

Fixture convention:

```text
activity:{exercise-001}:bitmap:2026-11-29
activity:{exercise-001}:bitmap:2026-11-30
activity:{exercise-001}:hll:2026-11-29
activity:{exercise-001}:hll:2026-11-30
```

Replace `exercise-001` with your own run code if multiple people share Redis. The fixed dates here are fixture data and should not automatically be interpreted as the current date.

Sharing a hash tag keeps keys participating in multi-key commands in the same slot when running Cluster. In return, that tag's data concentrates into a single slot; do not use one fixed tag for every tenant of a large system if distribution is the goal.

In a real service, the tag can be based on tenant/aggregation scope, with the date outside. If each day is distributed across different slots, you must revisit how multi-day unions are performed; a multi-key BITOP or PFCOUNT cannot arbitrarily cross slots.

## 6. Preparing an Event Set with Duplicates

Fixture:

```text
Day 1: u-alice, u-binh, u-binh, u-chi
Day 2: u-binh, u-dung
```

Exact ground truth:

```text
Day 1: {u-alice, u-binh, u-chi} -> 3
Day 2: {u-binh, u-dung}         -> 2
Union: {u-alice, u-binh, u-chi, u-dung} -> 4
Intersection: {u-binh} -> 1
```

The sum of two daily DAUs is 5, while unique users across the two days is 4. That difference is one of the results to demonstrate.

If fixtures already exist from a previous run, clean up only the keys of that test run or use a new tag. Do not use FLUSHALL/FLUSHDB on a shared Redis.

## 7. Step A: Writing and Reading Bitmap

Day one:

```redis
SETBIT activity:{exercise-001}:bitmap:2026-11-29 0 1
SETBIT activity:{exercise-001}:bitmap:2026-11-29 1 1
SETBIT activity:{exercise-001}:bitmap:2026-11-29 1 1
SETBIT activity:{exercise-001}:bitmap:2026-11-29 2 1
BITCOUNT activity:{exercise-001}:bitmap:2026-11-29
```

BITCOUNT must equal 3 if the fixture is fresh and there are no other writers. SETBIT returns the old bit at the offset, not the total user count. Setting offset 1 again does not increase the count.

Day two:

```redis
SETBIT activity:{exercise-001}:bitmap:2026-11-30 1 1
SETBIT activity:{exercise-001}:bitmap:2026-11-30 3 1
BITCOUNT activity:{exercise-001}:bitmap:2026-11-30
```

Expected count 2.

Check membership:

```redis
GETBIT activity:{exercise-001}:bitmap:2026-11-29 1
GETBIT activity:{exercise-001}:bitmap:2026-11-29 3
```

Results are 1 and 0 respectively according to the chosen mapping. GETBIT returning 0 on an unset offset does not by itself tell you whether the user was never assigned a mapping; interpreting identity remains part of the application contract.

## 8. Step B: Writing HyperLogLog on the Same ID Set

```redis
PFADD activity:{exercise-001}:hll:2026-11-29 u-alice u-binh u-binh u-chi
PFADD activity:{exercise-001}:hll:2026-11-30 u-binh u-dung
PFCOUNT activity:{exercise-001}:hll:2026-11-29
PFCOUNT activity:{exercise-001}:hll:2026-11-30
```

Estimates should be compared against the true cardinalities 3 and 2. On small sets you may observe those exact numbers, but do not turn a small fixture into a promise that HLL is always exact.

PFADD returns whether the internal representation changed as a result of the command, not DAU and not an exact per-user membership API.

Add the same ID again:

```redis
PFADD activity:{exercise-001}:hll:2026-11-29 u-binh
PFCOUNT activity:{exercise-001}:hll:2026-11-29
```

Adding the same element again does not create a new distinct element. However, do not use PFADD's return value to conclude whether an ID was definitely in or out of the user set like checking an exact Set.

## 9. Understanding HLL Error Properly

Redis HyperLogLog has a standard error of about 0.81% by its estimator design. This is not a hard bound guaranteeing every run falls within plus/minus 0.81%.

When evaluating:

```text
relativeError = abs(estimated - exact) / exact
```

When exact is 0, handle it separately instead of dividing by 0.

Do not write a test requiring every dataset to have relativeError at most 0.0081 and treat anything outside that as a Redis bug. A product criterion must be based on acceptable error tolerances, multiple representative datasets, and an appropriate probability model.

If the requirement is hard limits, billing, or an exact list of individual users, HLL may not fulfill that role merely by picking an error threshold in a test.

## 10. Step C: Unioning Multiple Days with Bitmap

Create a dedicated aggregation key for the test run:

```redis
BITOP OR activity:{exercise-001}:query:union-days activity:{exercise-001}:bitmap:2026-11-29 activity:{exercise-001}:bitmap:2026-11-30
BITCOUNT activity:{exercise-001}:query:union-days
```

Resulting BITCOUNT must equal 4. BITOP returns the byte length of the destination String, not the number of users in the union.

Try intersection:

```redis
BITOP AND activity:{exercise-001}:query:intersection-days activity:{exercise-001}:bitmap:2026-11-29 activity:{exercise-001}:bitmap:2026-11-30
BITCOUNT activity:{exercise-001}:query:intersection-days
```

Expect 1. This relies on having the same offset mapping across both days.

The aggregated key has its own lifecycle. BITOP writes the destination and does not automatically copy TTLs from the sources; when rewriting the destination, check and attach expiration according to the contract instead of assuming the old TTL is preserved.

## 11. Step D: Unioning Multiple Days with HLL

You can estimate the union directly:

```redis
PFCOUNT activity:{exercise-001}:hll:2026-11-29 activity:{exercise-001}:hll:2026-11-30
```

It estimates the distinct set rather than adding two independent PFCOUNTs.

Or create an aggregated HLL at a new destination key:

```redis
PFMERGE activity:{exercise-001}:query:hll-union-run1 activity:{exercise-001}:hll:2026-11-29 activity:{exercise-001}:hll:2026-11-30
PFCOUNT activity:{exercise-001}:query:hll-union-run1
```

A new destination avoids contamination from an earlier aggregation. With PFMERGE, an existing HLL at the destination can participate in the merge set per command semantics; do not arbitrarily reuse the same destination for different windows and expect it to retain only the newly listed sources.

If storing the result is unnecessary, multi-key PFCOUNT avoids managing a scratch key. You still must limit source count and merge cost as needed.

Do not add/subtract two HLL cardinalities and claim an exact intersection. Approximation error and information lost in the representation make that problem different from BITOP AND on an exact mapping.

## 12. Step E: Setting TTL and Checking Sources/Destinations

Fixtures can use a short TTL such as 900 seconds for created keys:

```redis
EXPIRE activity:{exercise-001}:bitmap:2026-11-29 900
EXPIRE activity:{exercise-001}:bitmap:2026-11-30 900
EXPIRE activity:{exercise-001}:hll:2026-11-29 900
EXPIRE activity:{exercise-001}:hll:2026-11-30 900
EXPIRE activity:{exercise-001}:query:union-days 900
EXPIRE activity:{exercise-001}:query:intersection-days 900
EXPIRE activity:{exercise-001}:query:hll-union-run1 900
```

Read PTTL for each group to verify. This is a fixture TTL for cleanup; a real service should compute retention based on business dates and query windows that need to be served, such as keeping enough days for a seven-day report.

Do not assume every activity update should reset an unintended sliding TTL. An absolute timestamp computed once per daily bucket can be used instead.

If a source day has expired or been lost, the union operation may treat the missing source as an empty set per command behavior. The numeric result does not distinguish "nobody was active" from "that day's data is gone". Reports need to know data completeness per the operational contract.

## 13. Writing from Java with Idempotent Commands per Event

Assume the upstream layer has authenticated the tenant, mapped the user to an offset, determined the date, and computed expiresAt. A sample adapter can use a pipeline to reduce network round trips:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

public final class ActivityWriter {
    private final JedisPool pool;

    public ActivityWriter(JedisPool pool) {
        this.pool = pool;
    }

    public void record(
            String bitmapKey,
            String hllKey,
            String stableUserId,
            long denseOffset,
            long expiresAtEpochSecond) {
        if (denseOffset < 0 || denseOffset > 1_000_000) {
            throw new IllegalArgumentException("Offset exceeds exercise budget");
        }
        if (stableUserId == null || stableUserId.isBlank()) {
            throw new IllegalArgumentException("User ID is required");
        }

        try (Jedis jedis = pool.getResource();
             Pipeline pipeline = jedis.pipelined()) {
            Response<Boolean> oldBit = pipeline.setbit(
                    bitmapKey, denseOffset, true);
            Response<Long> hllChanged = pipeline.pfadd(hllKey, stableUserId);
            Response<Long> bitmapExpiry = pipeline.expireAt(
                    bitmapKey, expiresAtEpochSecond);
            Response<Long> hllExpiry = pipeline.expireAt(
                    hllKey, expiresAtEpochSecond);

            pipeline.sync();

            oldBit.get();
            hllChanged.get();
            if (bitmapExpiry.get() != 1L || hllExpiry.get() != 1L) {
                throw new IllegalStateException("Expiry was not applied");
            }
        }
    }
}
```

This is a batched command pattern, not an atomic transaction. Partial success or indeterminate outcomes can happen on failure. Production code needs more thorough validation of keys, mappings, expiration timestamps, replies, and error policies.

SETBIT to 1 at the same offset and PFADD with the same ID have repeatability suitable for recording distinct activity. Retries can help complete an incomplete delivery, but must preserve the exact date, ID, mapping, and expiration timestamp. Do not recompute today's date when retrying a previous day's activity if the contract locked the bucket on first receipt.

If both structures must always change in the same scope without interleaving from other clients, you can design Lua over keys in the same slot. Input checks, per-command errors, and the lack of general rollback still apply; do not merely convert a pipeline into a script and omit recovery handling.

## 14. Testing Data Errors and Namespaces

Cases to test on dedicated fixture keys:

| Case | What to Observe |
|---|---|
| Same user, same day, multiple times | Distinct Bitmap count does not increase; HLL creates no new distinct element |
| Two users sharing an offset due to mapping bug | Bitmap undercounts, revealing ID contract failure |
| Same user assigned different offsets across days | Bitmap union can miscount |
| Same user with two ID spellings | HLL may count them as two elements if bytes differ |
| HLL key overwritten with plain text | HLL command reports appropriate data/representation error |
| Bitmap key overwritten by another service | Bits can be lost or carry unintended meaning |
| Missing source TTL | Data persists longer than intended retention |
| Two sources in different slots on Cluster | Multi-key commands cannot be assumed to run cross-slot automatically |

Do not GET binary data and arbitrarily decode it to a UTF-8 String and SET it back as a way to copy a Bitmap or HLL. Decoding/re-encoding can alter bytes. Use an appropriate API or copy mechanism if representation must truly be preserved.

Namespaces help prevent mixing a JSON String with a String holding a Bitmap/HLL. TYPE only checks Redis structure and is not enough to confirm semantic format.

## 15. Measuring Memory with Controlled Data

Measure per key:

```redis
STRLEN activity:{exercise-001}:bitmap:2026-11-29
MEMORY USAGE activity:{exercise-001}:bitmap:2026-11-29 SAMPLES 5
STRLEN activity:{exercise-001}:hll:2026-11-29
MEMORY USAGE activity:{exercise-001}:hll:2026-11-29 SAMPLES 5
```

A Bitmap only needs one byte of content for the offset 0-to-3 fixture, yet MEMORY USAGE also includes object/key/allocator overhead. Do not expect the total to equal exactly one byte.

Redis HLL in dense representation uses around 12 KiB for the main structure; sparse representation for small sets can use less. Total MEMORY USAGE also includes overhead, so do not treat "12 KiB" as the exact total size of every HLL key.

Test sets with varying counts and offset ranges within the small defined budget. Record:

- Actual user count.
- Largest offset.
- Content bytes and MEMORY USAGE of the Bitmap.
- HLL MEMORY USAGE and estimate.
- Cost of the mapping if the extension includes a separate mapping table.

Memory must be compared for the same business question. Bitmap also supports membership and intersection, whereas HLL mainly keeps approximate cardinality; they do not provide the same amount of information.

## 16. Comparing HLL Against a Larger Ground Truth

Generate a finite set, for example normalized IDs from u-0 to u-99999, then add controlled duplicate events. Use a Java HashSet or corresponding exact source as the baseline in the test.

Steps:

1. Determine exact distinct count before sending.
2. Write the same IDs into HLL; bounded batches may be used.
3. Read PFCOUNT after all operations have clear outcomes.
4. Compute relativeError.
5. Repeat with other distributions/ID sets to observe behavior, not just a single set.

If creating a Bitmap for the same set, use a known injective mapping. Do not hash IDs into a small range and use a colliding Bitmap count as "ground truth".

Bound the number of in-flight commands. A data-structure measurement exercise does not need to create an unbounded future queue or fill a shared Redis instance.

## 17. Things You Cannot Infer from the Results

- A matching Bitmap count does not prove the mapping remained valid after an ID reallocation.
- HLL being close to exact on one set does not prove every set stays within the same error margin.
- Unioning multiple days does not automatically repair a source day that expired or was lost.
- A successful PFADD does not prove a specific user can be looked up in HLL.
- Clearing a user in a Bitmap does not automatically remove their contribution from a previously written HLL.
- Idempotent retries on individual structures do not automatically make the entire pipeline atomic.
- Having replication does not prove every active write survives failover under all configurations.

If you need to remove or adjust an element from an already-aggregated HLL, you usually must rebuild from an authoritative source or change the design. HLL does not keep the list of users to support an exact remove operation.

## 18. Acceptance Checklist

| Criterion | Evidence |
|---|---|
| Correct mapping | One user per stable offset, with collision/remapping tests |
| Daily distinct | Bitmap fixtures have counts 3 and 2 |
| No mis-summing DAU | Bitmap union equals 4, intersection equals 1 |
| HLL in proper role | PFCOUNT compared against exact, not used for membership |
| Scoped merge | New or managed scratch keys so sources outside window are not retained |
| Complete TTLs | Sources and destinations have proper expiration; missing keys are not treated as complete days |
| Measured memory | Bytes/overhead compared alongside recorded offsets and cardinality |
| Proper Java resources | Shared pool, short leases, per-command error checking |
| Contracted retries | Preserves date, ID, mapping, and expiresAt across attempts |
| Cluster key model | Multi-key commands satisfy required slot constraints |

The final explanation must answer: when do you choose Bitmap, when do you choose HLL, and what information must be kept in another source so reports can be rebuilt.

Bitmap fits when exactness is required and the offset domain is manageable; HyperLogLog fits when only distinct estimation with small memory is needed. When measuring the same event set together and verifying unions, TTLs, and mappings, you will see clearly the trade-offs among accuracy, retained information, and operational cost.