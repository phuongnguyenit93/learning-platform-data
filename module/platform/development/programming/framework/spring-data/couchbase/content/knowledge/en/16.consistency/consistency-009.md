# Testing Index Update Latency with Controlled Scenarios

## 1. Why Do We Need a Dedicated Test for Index Latency?

In a **Spring Data Couchbase** application, a document write can be acknowledged as successful before the **Global Secondary Index (GSI)** used for SQL++ queries catches up with that mutation. Therefore, right after saving an Order:

~~~java
OrderDocument saved = orderRepository.save(newOrder);

// KV path by metadata key.
OrderDocument detail = orderRepository.findById(saved.getId())
        .orElseThrow();

// SQL++ path by JSON field, usually requires an index.
List<OrderDocument> history =
        orderRepository.findByCustomerId(saved.getCustomerId());
~~~

`detail` and `history` are not guaranteed to share the same **time of visibility** if SQL++ has not requested a sufficiently fresh index. Even so, a test written as "after writing, a `NOT_BOUNDED` query must not see the row" is **logically flawed**: the index may have updated very quickly; a mechanism permitting stale reads **does not force** reads to be stale.

This lesson belongs to the **Consistency** chapter of the **SPRING_DATA_COUCHBASE** module. The material connects directly to document mapping, Repository, `CouchbaseTemplate`, SQL++, bucket/scope/collection, indexes, TTL, CAS, transactions, reactive APIs, performance, and operations.

We will design **two independent kinds of tests**:

1. **Correctness test (deterministic per contract):** After a write is ACKed, a successful `REQUEST_PLUS` or `consistentWith(MutationState)` query must reflect the mutation within the supported query/index scope, provided the document still matches filters and no competing changes occurred.
2. **Latency observation (controlled measurement):** Under workload, sample `NOT_BOUNDED` SQL++ after the mutation to estimate *when the client first observes the change*, while collecting Index/Query Service metrics. This is **not** an assertion that lag must happen.

**Learning outcomes:** You will know how to set up a test environment, choose test data and secondary indexes, write Java SDK/JUnit tests, design bounded polling, distinguish client-observed latency from true internal lag, read p95/p99 charts, avoid interference from caches or `LIMIT`, write reports, and draw technically scoped conclusions.

## 2. Before Measuring: Stating the Right Hypotheses

A meaningful test separates **product guarantees** from **phenomena permitted to occur**.

| Hypothesis / question | Can we use a hard assert? | Explanation |
| --- | --- | --- |
| KV get by key sees a newly ACKed insert on the active path | Yes, absent competing deletes/updates and in the same keyspace | Does not require a secondary index |
| SQL++ `REQUEST_PLUS` after ACK sees a document matching filters | Yes, with online index, succeeding query, and stable data | Requires index to reach request bound before scanning |
| SQL++ `consistentWith(state)` sees supplied mutations | Yes, with valid tokens and proper query | Requires index to reach specified mutation bounds |
| SQL++ `NOT_BOUNDED` *must* miss the document immediately | **No** | It can see the mutation if the index caught up |
| `REQUEST_PLUS` is *always* slower than `NOT_BOUNDED` by X ms | **No** | Depends on index lag, query plan, cluster, and load |
| After sleeping 100 ms the index has definitely updated | **No** | There is no fixed time guarantee |
| Missing row in query result means index lag | **No** | Could be filter, sort, `LIMIT`, keyspace, cache, or permissions |
| One benchmark gives universal numbers for every cluster | **No** | Represents only the measured configuration and workload |

State goals with two clear sentences:

- **Freshness contract:** "When POST returns success, the immediate history query must see the Order if the Order satisfies `WHERE` and falls within the result range."
- **Performance target:** "Under representative workload, the query API meets its latency SLO and the Index Service does not sustain a backlog above the agreed operational threshold."

Separating the two statements keeps teams from trading correctness for flattering benchmark numbers.

## 3. Mutation and Index Paths: Where Lag Can Appear

~~~mermaid
sequenceDiagram
    participant TEST as JUnit / Load Client
    participant DATA as Couchbase Data Service
    participant IDX as Index Service
    participant QUERY as Query Service

    TEST->>DATA: KV insert Order A
    DATA-->>TEST: Mutation ACK
    TEST->>DATA: KV get(A)
    DATA-->>TEST: Order A
    Note over DATA,IDX: Mutation is streamed and processed by index
    TEST->>QUERY: SQL++ NOT_BOUNDED by customerId
    QUERY->>IDX: Scan existing index
    IDX-->>QUERY: Rows at current index watermark
    QUERY-->>TEST: May miss A
    DATA-->>IDX: Mutation A is reflected in the index
    TEST->>QUERY: SQL++ REQUEST_PLUS by customerId
    QUERY->>IDX: Wait for request consistency bound
    IDX-->>QUERY: Fresh enough to scan
    QUERY-->>TEST: A if filters and data still match
~~~

The diagram illustrates **two queries at different points in time**. Do not assume the first `NOT_BOUNDED` call is always stale. If the Index Service caught up before that query, both queries can return the Order.

### 3.1. Do not confuse write ACK with index readiness

`Collection.insert(...)` or `Repository.save(...)` succeeding means the client received mutation acknowledgment under the write operation's semantics. It does not automatically require all secondary indexes to have updated, nor does it guarantee Search indexes, caches, or replicas in another cluster are fresh.

### 3.2. KV reads and SQL++ scans do not check the same thing

- **KV get:** reads by metadata key; suited for verifying the source document.
- **Field-based SQL++ query:** uses `WHERE customerId = ...`; the query plan usually needs a secondary index.
- **Query consistency:** specifies what bound the index must reach before scanning.
- **Cache:** can return results before SQL++ runs; must be excluded when the goal is measuring GSI.

## 4. Defining Exactly What You Want to Measure

Suppose mutation `m` is acknowledged to the client at `t_ack`. Let `t_index_visible` be the moment a specific query/index path can observe the mutation's effect.

We often want to know:

\[
L_{\mathrm{index}}(m)=t_{\mathrm{index\_visible}}(m)-t_{\mathrm{ack}}(m)
\]

This is a **conceptual definition**. The client cannot directly see the Index Service's internal clock, does not know the exact instant a mutation entered GSI, and a mutation might even be indexed before the ACK arrives at the client.

Consequently, a client-side polling test measures a different quantity:

\[
L_{\mathrm{first\_observed}} =
 t_{\mathrm{first\_successful\_probe}}-t_{\mathrm{ack}}
\]

Here, a "successful probe" is **a completed query that contains the expected row** under the defined filter.

**Key points to remember:**

- `L_first_observed` includes polling schedule, network, query execution, and client scheduling.
- It is **not strictly equal** to internal Index Service latency.
- If the first query already sees the Order, you cannot deduce index lag equals exactly 0.
- If still unseen at the last probe before deadline, the outcome is **censored / right-censored**: "not observed within the test window" — never assign 0 or infinity arbitrarily.
- If a row appears due to another mutation, or the document was deleted/changed filters, the test loses validity; test data must be isolated.

### 4.1. Use a monotonic clock for durations

In Java, use `System.nanoTime()` to measure elapsed time within **one process**, rather than differences of `LocalDateTime.now()` which can be skewed by system clock adjustments.

~~~java
long startedNs = System.nanoTime();
QueryResult result = cluster.query(sql, options);
long elapsedNs = System.nanoTime() - startedNs;
double elapsedMs = elapsedNs / 1_000_000.0;
~~~

If measuring across machines, compare wall-clock timestamps only after accounting for clock sync, time zones, and drift. Local duration measurement via a monotonic clock is usually far more reliable.

## 5. Preparing Data and Namespace for the Test

Running test dataset:

~~~text
Bucket:       shop
Scope:        sales
Collection:   orders
Document key: order::it-<UUID>
~~~

Illustrative JSON body:

~~~json
{
  "customerId": "it-customer-5f3d...",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 180000
}
~~~

Each test uses:

- A freshly generated `orderId` to avoid colliding with other documents.
- A unique `customerId` with no other business traffic.
- A filter relying only on fields definitely stored.
- A secondary index confirmed online.
- No other application updating/deleting the test document between insert and query.

Test data isolation is critical. If two workers share a `customerId` and `LIMIT 20`, an Order missing from results could simply be pushed out by sort/limit rather than index lag.

### 5.1. Stable JSON design

Choose consistent field types: `customerId` as string; `status` from a fixed set of values; `createdAt` as UTC ISO-8601 per shared convention. If a mapper converts `Instant` or adds a type discriminator, inspect the actual JSON.

### 5.2. Do not let a random field cause a missing-index query

Indexes must cover the filtered fields. Do not simply generate random data and assume every query uses the index you intend to measure. Prepare the query, index, and inspect `EXPLAIN`.

## 6. Creating an Explainable Index

A starter index for `customerId` queries:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

Query measuring insert visibility:

~~~sql
SELECT META(o).id AS documentId
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId;
~~~

Do not use `LIMIT` in a single-row insert visibility probe on a unique `customerId`; this eliminates noise from "document fell outside the result page". Real applications still need pagination, yet index visibility probes must be **intentionally simplified**.

Check the plan:

~~~sql
EXPLAIN
SELECT META(o).id AS documentId
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = "it-customer-example";
~~~

**Record the exact index actually chosen.** If the query uses a primary index, another index, or an unexpected fetch/sort plan, the measurement may not be testing what you think.

### 6.1. Covering or non-covering?

For a query needing only `META(o).id` and filtering `customerId`, a covering index may be possible depending on design/plan. If the query fetches source documents, stale index membership can manifest differently from a covering query.

Therefore:

1. Record the query plan.
2. Keep the plan constant across benchmark runs.
3. If separately testing covering vs. non-covering effects, make them **two distinct test groups**.
4. Do not assume a "stale index" always returns a full stale JSON body.

## 7. Three Consistency Levels to Compare

| Mode | Requirement on index before scan | Role in testing |
| --- | --- | --- |
| `NOT_BOUNDED` | No forced wait for latest request mutation bound | Observe row-visibility latency under load |
| `REQUEST_PLUS` | Waits for relevant indexes to reach request's consistency bound | Read-after-write correctness tests and wait latency |
| `AT_PLUS` / `consistentWith(MutationState)` | Waits for known mutation tokens | Correctness tests for specific writes |

**`REQUEST_PLUS` does not turn queries into immutable snapshots.** If another worker edits/deletes the document after the write, the query can reflect the newer mutation. Tests must control concurrency on the target document.

### 7.1. NOT_BOUNDED has no "must be stale" condition

`NOT_BOUNDED` can see a new Order immediately because the Index Service already caught up. Do not insert `Thread.sleep(10)` to try to manufacture a "stale window"; waiting longer actually makes the index more likely to catch up.

### 7.2. REQUEST_PLUS has real cost

Queries can wait a long time if the Index Service has a backlog; exceeding the timeout produces a **query error**, not "0 rows". Measure latency and error rate together; counting only successful queries skews results.

### 7.3. MutationState requires real tokens

SDK KV mutations may provide `MutationResult.mutationToken()`. If no token is present, do not fabricate one from CAS, ID, or client clocks. For use cases requiring a request bound without tokens, `REQUEST_PLUS` is an intentional fallback, though not identical in every semantic.

## 8. Two Test Groups: Correctness and Characterization

Organize test suites into two distinct groups.

| Group | Question | Output form | Run in regular CI? |
| --- | --- | --- | --- |
| **Correctness** | Does `REQUEST_PLUS` see an ACKed insert in a valid keyspace/index? | PASS/FAIL and explicit errors | Yes, if Couchbase test environment is stable |
| **Characterization** | Under load, how long does `NOT_BOUNDED` take to first observe a mutation? | Distribution, first-probe hit rate, censored samples | Nightly/performance lab; avoid brittle thresholds in noisy CI |
| **Capacity/Stress** | As writes/queries rise, how do backlog and p99 behave? | Throughput, p95/p99, timeouts, index metrics | Dedicated runs with resource limits |
| **Failure/Recovery** | When indexes lag or nodes recover, how does the API respond? | Error handling, retry/backoff, recovery time | Only on controlled test clusters with permission |

Do not cram all four groups into a single `@Test` with unbounded wait times.

## 9. Environment Preparation: Holding Key Variables Fixed

Before running, record:

1. Couchbase Server, Java SDK, Spring Boot, and Spring Data Couchbase versions.
2. Topology: which nodes run Data, Query, and Index Services, and how resources are allocated.
3. Bucket/scope/collection, index definitions, and index states.
4. Dataset size, document size, and distribution of `customerId`/`status`.
5. Whether other background workloads exist; document them if so.
6. Write durability, timeouts, and SDK retry configuration.
7. SQL++ queries, plans, scan consistency, and projections.
8. Whether application/HTTP/Redis/Browser caches exist; index measurements must bypass them.
9. Network path from client to cluster, connection counts, and concurrent request levels.
10. Whether index builds, rebalances, backups, or recoveries are running during the test.

Never stress-test production. Create a test environment with bounded resources and explicit admin/index privileges, strictly isolated from real customer systems.

### 9.1. "Controlled" does not mean every factor is frozen

Couchbase is a distributed system; schedulers, networks, rebalances, garbage collection, I/O, and background maintenance introduce variance. "Controlled" means **recording and bounding key variables**, repeating runs enough times, and scoping conclusions accurately.

## 10. A Sample Spring Boot Configuration for the Test Environment

Example Gradle dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Illustrative configuration:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: YOUR_TEST_USERNAME
    password: YOUR_TEST_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

Do not hardcode real credentials in source control; pull them from secrets/environment variables. Ensure the account has appropriate KV and Query permissions. Creating indexes requires separate privileges; avoid giving production applications index-admin rights needlessly.

Accounts and connection strings in the snippet are **examples** and must be replaced with your actual test cluster. `@SpringBootTest` is used to obtain the `Cluster` bean if your running Spring Data Couchbase/SDK configuration exposes it.

## 11. Correctness Test: REQUEST_PLUS Sees Acknowledged Inserts

The first test checks an explicit guarantee without trying to force lag.

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class RequestPlusReadAfterWriteIT {

    @Autowired
    private Cluster cluster;

    @Test
    void querySeesPreviouslyAcknowledgedInsert() {
        Collection orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");

        String documentId = "order::it-" + UUID.randomUUID();
        String customerId = "it-customer-" + UUID.randomUUID();
        boolean insertAcknowledged = false;

        try {
            orders.insert(documentId, JsonObject.create()
                    .put("customerId", customerId)
                    .put("status", "CREATED"));
            insertAcknowledged = true;

            assertEquals(customerId,
                    orders.get(documentId)
                            .contentAsObject()
                            .getString("customerId"));

            String sql = """
                SELECT META(o).id AS documentId
                FROM `shop`.`sales`.`orders` AS o
                WHERE o.customerId = $customerId
                """;

            QueryResult result = cluster.query(
                    sql,
                    queryOptions()
                            .parameters(JsonObject.create()
                                    .put("customerId", customerId))
                            .scanConsistency(
                                    QueryScanConsistency.REQUEST_PLUS));

            assertTrue(result.rowsAsObject().stream()
                    .anyMatch(row -> documentId.equals(
                            row.getString("documentId"))));
        } finally {
            if (insertAcknowledged) {
                orders.remove(documentId);
            }
        }
    }
}
~~~

**Preconditions before running:**

- `shop.sales.orders` exists, has a suitable index, and is online.
- No competing mutations touch the test document.
- Query filters have no `LIMIT`/tenant/type discriminator unexpectedly excluding the row.
- `orders.get` verifies the KV path, while `cluster.query` verifies SQL++.
- Raw SDK JSON does not automatically add Spring Data's type discriminator; Repository/entity mapping tests must prepare matching fixtures.

This is a **fixture-based integration test template** and must not run against production. If the insert succeeded on the server while the client missed the ACK, `insertAcknowledged` may stay false and `finally` cleanup alone will be insufficient; complete suites need prefix/key cleanup for ambiguous writes.

### 11.1. A succeeding query missing the row is a bug to investigate

If a `REQUEST_PLUS` query succeeds without returning the just-written row, before blaming the consistency mechanism check keyspace, index used, `WHERE`, JSON body, concurrent deletes/updates, query errors, and metadata. If the query timed out, the test should fail with an exception/diagnostics rather than returning a fake empty list.

### 11.2. When can this test still be flaky?

An unstable environment, an index currently building, or an under-provisioned cluster can cause `REQUEST_PLUS` to time out. That may be an **environment/SLO** issue to distinguish from logic bugs. Therefore correctness tests must set reasonable timeouts, log sufficient context, and avoid abusing unbounded retries.

## 12. A Shared Query Helper for Measurements

To compare both modes, keep **SQL++ and query data identical**, changing only the mode. A simple utility works well:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public final class IndexVisibilityProbe {
    private static final String SQL = """
        SELECT META(o).id AS documentId
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.customerId = $customerId
        """;

    private final Cluster cluster;

    public IndexVisibilityProbe(Cluster cluster) {
        this.cluster = cluster;
    }

    public boolean contains(String customerId,
                            String documentId,
                            QueryScanConsistency consistency) {
        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(consistency);

        QueryResult result = cluster.query(SQL, options);
        return result.rowsAsObject().stream()
                .anyMatch(row -> documentId.equals(
                        row.getString("documentId")));
    }
}
~~~

Usage:

~~~java
IndexVisibilityProbe probe = new IndexVisibilityProbe(cluster);

boolean seenWithDefaultLikeMode = probe.contains(
        customerId, documentId, QueryScanConsistency.NOT_BOUNDED);

boolean seenWithRequestPlus = probe.contains(
        customerId, documentId, QueryScanConsistency.REQUEST_PLUS);
~~~

Do not read these two booleans as a "simultaneous" comparison: the second query runs **after** the first, giving the index extra time to catch up. When benchmarking latency across modes, run multiple trials and balance ordering/conditions.

## 13. Observation Test: Bounded NOT_BOUNDED Polling

The goal is **observation**, not forcing GSI to lag. One trial after an insert:

1. Write a new Order via KV and record the local ACK timestamp.
2. Run `NOT_BOUNDED` filtering on the unique `customerId`.
3. If the first query already sees the document: record a **first-probe hit**.
4. Otherwise: sample further with short pauses, **bounded by max attempts and total duration**.
5. If seen on a later probe: record "observed within window", observation time, and probe count.
6. If the deadline expires: record a **censored sample**; do not turn it into a false correctness assertion against `NOT_BOUNDED`.
7. Clean up data and collect cluster metrics.

Illustrative code:

~~~java
import java.time.Duration;

import com.couchbase.client.java.query.QueryScanConsistency;

public class ControlledLagSampler {

    public record Observation(
            boolean firstProbeHit,
            boolean visibleWithinWindow,
            int queriesExecuted,
            long firstVisibleAfterAckMillis) {
    }

    private final IndexVisibilityProbe probe;

    public ControlledLagSampler(IndexVisibilityProbe probe) {
        this.probe = probe;
    }

    public Observation sampleAfterAcknowledgement(
            String customerId,
            String documentId,
            long acknowledgedAtNs) throws InterruptedException {

        final int maxQueries = 8;
        final Duration pause = Duration.ofMillis(40);

        boolean firstProbeHit = false;
        for (int i = 1; i <= maxQueries; i++) {
            boolean visible = probe.contains(
                    customerId,
                    documentId,
                    QueryScanConsistency.NOT_BOUNDED);

            long observedAtNs = System.nanoTime();

            if (i == 1) {
                firstProbeHit = visible;
            }
            if (visible) {
                long ms = Duration.ofNanos(
                        observedAtNs - acknowledgedAtNs).toMillis();
                return new Observation(
                        firstProbeHit, true, i, ms);
            }

            if (i < maxQueries) {
                Thread.sleep(pause.toMillis());
            }
        }

        // -1 means not yet observed before the limit,
        // NOT that index lag = -1 ms.
        return new Observation(false, false, maxQueries, -1L);
    }
}
~~~

Invocation inside a trial:

~~~java
Collection orders = cluster.bucket("shop")
        .scope("sales")
        .collection("orders");

long acknowledgedNs;
orders.insert(id, body);
acknowledgedNs = System.nanoTime();

IndexVisibilityProbe probe = new IndexVisibilityProbe(cluster);
Observation observation = new ControlledLagSampler(probe)
        .sampleAfterAcknowledgement(
                customerId, id, acknowledgedNs);

// Store observation in analysis data.
// Do not assert visibleWithinWindow must be true for NOT_BOUNDED.
~~~

In the final snippet, `id`, `body`, `customerId`, and the `Observation` type must be declared per your fixture; use the qualified `ControlledLagSampler.Observation` if outside the class. Never use this `Thread.sleep` as production logic to "guarantee a fresh index"; it solely creates a **bounded sampling cadence in an experiment**.

### 13.1. Bound tests to avoid self-inflicted overload

`8 queries` and `40 ms` merely illustrate a small sampling run, not a production recommendation. If thousands of mutations run concurrently and each sends eight SQL++ queries, **the measurement itself can create heavy load** on the Query/Index Services. Bound concurrency, total QPS, and run duration.

### 13.2. Handling query errors in samples

If any `NOT_BOUNDED` query times out or errors, that is an **error sample**, not "row not yet visible". `contains` above lets exceptions propagate; the benchmark runner must record errors separately and enforce bounded stop/retry rules.

## 14. Computing Statistics Without Inventing Index Watermarks

After N independent mutations, collect:

- Total number of trials.
- First-probe hit rate.
- Rate visible within the trial window.
- Number of **censored samples**.
- Timeout/error rate (reported separately).
- Elapsed time from ACK to first successful probe across observed samples.
- Query latencies and corresponding Index Service metrics.

An example report in **placeholder form**, with no fabricated results:

| Metric | Result |
| --- | --- |
| Total ACKed mutations | Fill after test |
| First-probe hit rate | Fill after test |
| Visible within 8 probes | Fill after test |
| Censored within probe window | Fill after test |
| Query error/timeout count | Fill after test |
| p50 first-observed time | Fill after test, stating observed-only |
| p95 first-observed time | Fill after test, noting censored samples |
| Index backlog/lag metric | Fill from cluster |

### 14.1. Bias from dropping censored samples

If you compute averages/p95 only over mutations seen inside the window and **discard unseen samples**, numbers can look artificially rosy. The more censored samples there are, the less certain "time-to-visibility" percentiles become.

Publish both the censored rate and the deadline, or use survival-analysis methods for censored data when rigor requires it. Never replace unseen samples with 0 ms.

### 14.2. Client observation upper bound is not internal latency

Between two queries 40 ms apart, the mutation may have become visible immediately after the first query, yet only been detected by the second. Polling intervals and network latency make client measurements **coarser** than internal Index Service timestamps. For capacity diagnostics, pair this with Couchbase's index update backlog/lag metrics.

## 15. Comparing NOT_BOUNDED and REQUEST_PLUS Properly

A common benchmarking mistake:

~~~text
insert Order
query NOT_BOUNDED   -> runs first
query REQUEST_PLUS  -> runs second
conclude REQUEST_PLUS "sees fresher data because of policy"
~~~

The conclusion is weak because **the query timestamps differ**. `REQUEST_PLUS` has its own freshness guarantee, yet such a trial does not prove the difference came from policy rather than the index naturally catching up between the two queries.

### 15.1. Better comparison design

- Run many independent, randomly keyed mutations.
- Across trial rounds, alternate ordering/mode groups when measuring latency.
- Keep queries, indexes, dataset, network, and concurrency comparable.
- Record index lag/backlog at each interval.
- Measure mode latency and row correctness as **two separate columns**.
- Do not expect both modes to see the exact same snapshot if concurrent mutations exist.
- Publish confidence intervals or distributions when sample sizes are large enough; avoid drawing conclusions from two runs.

### 15.2. Should you run both queries truly concurrently?

You can if the goal is simulating contention, though start times and scheduling must be logged clearly; two concurrent queries add load and make isolating causes harder. For basic exercises, prefer two controlled-order trial groups with sufficient repetitions rather than trying to hit "the exact same millisecond".

### 15.3. Timeout rate is also a result

If `REQUEST_PLUS` shows low p99 among **successful queries** while 15% of queries time out, you cannot claim it meets its SLO. Report errors, retries, and timeout budgets together.

## 16. Generating Controlled Write Load to Observe Index Backlog

Index lag may be nearly invisible on an idle cluster. To evaluate under load, ramp up mutation rates **methodically** in a test environment:

1. Measure baseline at a low write rate.
2. Increase write rate in bounded steps.
3. At each step, hold query rate and primary settings constant.
4. Record mutation backlog and Index Service CPU/memory/disk I/O.
5. Run `NOT_BOUNDED` probes and `REQUEST_PLUS` correctness checks on isolated test data.
6. Reduce load to observe recovery.
7. Stop before hitting predefined resource/timeout limits.

Example matrix **without fabricated benchmark figures**:

| Phase | Mutation load | Query load | What to observe |
| --- | --- | --- | --- |
| Baseline | Low | Low | Query latency and first-probe hits |
| Write-step A | Moderate | Unchanged | Backlog and catch-up speed |
| Write-step B | Bounded high | Unchanged | Tail latency and timeouts |
| Read-heavy | Fixed | Bounded increase | Query Service, scan/fetch pressure |
| Recovery | Decreasing | Continue measuring | Time for backlog to drain |
| Repeat | Same as baseline | Same as baseline | Whether the system recovers to baseline |

**Never sustain load by ignoring all errors and retrying infinitely.** Once Index Service or Query Service is overloaded, an unbounded load generator invalidates the experiment and harms the test cluster.

### 16.1. Do not intentionally shut down the Index Service in production

Pausing indexes, injecting network partitions, or triggering failovers to "force stale data" is fault injection affecting availability, not a prerequisite for proving `NOT_BOUNDED` semantics. Perform such tests only on **isolated lab clusters** with recovery runbooks and explicit operational approval. This lesson does not require disrupting system services.

## 17. Testing Updates: Old and New Index Membership

Insert is the easiest case to observe. Updates have subtler behavior: an index on `status` may need to remove an old entry and add/update a new entry.

Example:

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED"
}
~~~

After update:

~~~json
{
  "customerId": "c-1001",
  "status": "PAID"
}
~~~

You can test two SQL++ statements:

~~~sql
SELECT META(o).id AS documentId
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = "PAID";
~~~

~~~sql
SELECT META(o).id AS documentId
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = "CREATED";
~~~

For a clear index path:

~~~sql
CREATE INDEX ix_orders_customer_status
ON `shop`.`sales`.`orders`(customerId, status);
~~~

**Correctness test:** After the update is ACKed and a `REQUEST_PLUS` query succeeds without competing mutations, `status = PAID` must contain the Order, while `status = CREATED` must reflect that it no longer matches. Check index/query plans and actual JSON.

**Observation test:** Measure when a `NOT_BOUNDED` query first detects the new membership, without asserting that the old state must appear first. For queries that fetch source documents, behavior during index lag also depends on row-processing mechanics and the query plan.

### 17.1. Do not use "stale data" too loosely

A `status = CREATED` query may still hit an old index entry yet see different results upon fetching the new body. A covering query may surface the index state more directly. Record the query plan; do not assume every row returns the full old JSON body merely because the index updated late.

## 18. Testing Deletes: Do Not Equate an Index Entry with a Live Document

After `Collection.remove(id)` is ACKed:

- KV get by ID on the active path should reflect the deleted document.
- Secondary indexes may still hold an entry until the removal is processed.
- A SQL++ query may or may not see a row depending on index scan and source-body fetch.

A solid test:

1. Seed Order, use `REQUEST_PLUS` to confirm the index has seen the insert.
2. Remove the Order via KV and confirm the operation.
3. Query `REQUEST_PLUS` by field; absent competing mutations, a completed query must reflect the removal given matching filters/keyspace.
4. Sample `NOT_BOUNDED` to observe **if** an entry lingers, without forcing staleness.
5. Perform idempotent cleanup and record errors separately.

If using Search/FTS, test **Search Service** consistency separately. SQL++ `QueryScanConsistency.REQUEST_PLUS` does not automatically apply identical semantics to Search indexes.

## 19. TTL and Expiry: A Source of Variance to Isolate

If a document has a TTL and expires during the test window, queries may miss the row due to expiry rather than insert index lag. To keep insert/update measurements clean, **do not set overly short TTLs** on fixtures.

Separate concepts:

- **Couchbase expiry:** document lifecycle metadata.
- **Business field `expiresAt`:** application-managed JSON, does not automatically trigger TTL.
- **Cache TTL:** how long Redis/Caffeine/HTTP retains results.
- **Index visibility:** when GSI reflects mutations/expiry.

A TTL test should be designed separately with tailored expiration times, KV checks, and SQL++ queries; do not mix it into basic insert latency measurements.

## 20. Do Not Let Caches Distort Measurements

If queries go through a `@Cacheable` service, clients may receive an old list without **sending SQL++ to Couchbase**. In that case, "measured lag" may be cache TTL/invalidation rather than the Index Service.

Example:

~~~java
@Cacheable(cacheNames = "order-history", key = "#customerId")
public List<OrderDocument> history(String customerId) {
    return orderRepository.findByCustomerId(customerId);
}
~~~

On a cache hit, the Repository is not called. Even if the underlying method carries `REQUEST_PLUS`, query consistency never executes.

**For GSI experiments:**

- Call SDK `cluster.query(...)` directly or a DAO guaranteed to bypass caches.
- Do not cache rows across probes.
- Never measure index latency through HTTP/CDN/browsers.
- Record query execution counts to prove every probe actually ran.
- If evaluating **product end-to-end freshness**, build a second intentional test that includes caches.

### 20.1. Prepared query plans are not result caches

Using prepared plans in the Query Service reduces planning overhead, but does not automatically cache entire SQL++ result sets. Never cite "plan cache" to explain stale rows without evidence.

## 21. Measuring REQUEST_PLUS Latency and Timeouts

The correctness test in section 11 asserts the row exists when the query succeeds. To measure consistency cost, record execution timing around the SDK call:

~~~java
long before = System.nanoTime();
try {
    QueryResult result = cluster.query(
            sql,
            QueryOptions.queryOptions()
                    .parameters(params)
                    .scanConsistency(
                            QueryScanConsistency.REQUEST_PLUS));

    long after = System.nanoTime();
    recorder.recordSuccess(
            (after - before) / 1_000_000.0,
            result.rowsAsObject().size());
} catch (RuntimeException error) {
    long after = System.nanoTime();
    recorder.recordFailure(
            (after - before) / 1_000_000.0,
            error.getClass().getSimpleName());
    throw error;
}
~~~

`sql`, `params`, and `recorder` in the snippet are variables/dependencies defined by the benchmark. The code simply illustrates recording **both successes and failures**. Add query metrics/tracing when supported by the API, without logging sensitive payloads.

### 21.1. Measure p50/p95/p99, not just averages

A `REQUEST_PLUS` query can be fast for most requests yet slow dramatically when backlog grows. Averages hide tail latency. Publish p95, p99, timeouts, and retry counts across each load stage.

### 21.2. Watch out for timeouts across layers

Query SDK timeouts, HTTP server timeouts, and test runner deadlines must align. If HTTP times out earlier while the server-side query keeps running, load/concurrency can persist longer than the client observes. Define clear bounds at every layer.

## 22. Measuring Index Backlog and Service Health

Client polling only shows the end result from the query perspective. To diagnose causes, pair Couchbase Server metrics matching your version:

| Metric group | Question |
| --- | --- |
| Index mutation backlog/lag | Is GSI keeping up with the mutation rate? |
| Index state/build progress | Was the index online and valid during the test? |
| Data Service mutation rate | What is the actual write load? |
| Query Service latency, timeouts/errors | Is the query waiting on the index or spending time scanning/fetching? |
| Query plan / index scan rows | Is the query using the right index? |
| Index/Query CPU, memory, disk I/O | Is there an obvious resource bottleneck? |
| Network/SDK metrics | Are client/network issues adding delay? |
| Retry/cancellation count | Is the load generator or app amplifying an incident? |

Exact metric names, units, collection methods, and UI/Prometheus locations vary by Couchbase version. Never invent a metric name and treat it as a universal standard; verify against your running cluster's docs and dashboards.

### 22.1. Correlating metrics with experiment phases

Record timestamps for baseline, write-heavy, and recovery phases alongside query correlation/request IDs. If Index Service backlog graphs rise in the exact window where `REQUEST_PLUS` p99 spikes, that supports the hypothesis; still check query plans, network, and CPU to avoid oversimplified root causes.

## 23. Spring Data Repository: Verifying Generated Query Paths

An entity for mapping tests:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String status;

    @Field
    private String createdAt;

    @Version
    private Long version;

    public OrderDocument() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getCustomerId() { return customerId; }
    public void setCustomerId(String v) { this.customerId = v; }
    public String getStatus() { return status; }
    public void setStatus(String v) { this.status = v; }
    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String v) { this.createdAt = v; }
    public Long getVersion() { return version; }
    public void setVersion(Long v) { this.version = v; }
}
~~~

Repository:

~~~java
import java.util.List;

import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerId(String customerId);

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

Use a dedicated mapping test to verify:

- `findById` by metadata key uses KV as expected.
- Derived queries by `customerId` run SQL++ with the intended index.
- Method-level `@ScanConsistency` is applied to query options on your real version.
- Generated SQL++ may add a type discriminator, differing from raw SDK SQL++ used in earlier experiments.
- `@Version` serves CAS, **not** mutation tokens or freshness metrics.

If the SDK directly inserts JSON lacking Spring Data's type discriminator field, the Repository may miss that document even when the index is completely fresh. **Do not report index lag when the issue is mapping/type filtering.**

## 24. CouchbaseTemplate: Configuring Modes in Tests

With `CouchbaseTemplate`, versions supporting fluent queries allow setting consistency per call:

~~~java
import static org.springframework.data.couchbase.core.query.Query.query;
import static org.springframework.data.couchbase.core.query.QueryCriteria.where;

import java.util.List;

import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;

public class OrderQueryDao {
    private final CouchbaseTemplate template;

    public OrderQueryDao(CouchbaseTemplate template) {
        this.template = template;
    }

    public List<OrderDocument> byCustomer(
            String customerId,
            QueryScanConsistency consistency) {

        Query q = query(where("customerId").is(customerId));

        return template.findByQuery(OrderDocument.class)
                .withConsistency(consistency)
                .matching(q)
                .all();
    }
}
~~~

Usage:

~~~java
List<OrderDocument> defaultLike = dao.byCustomer(
        customerId, QueryScanConsistency.NOT_BOUNDED);

List<OrderDocument> fresh = dao.byCustomer(
        customerId, QueryScanConsistency.REQUEST_PLUS);
~~~

Construct a fresh `Query` per invocation. Never share a mutable Query and let two workers mutate consistency. In supporting API versions, `Query.scanConsistency(...)` is an alternative, though never set two conflicting levels at once relying on unverified precedence.

**Measurement scope note:** Template must genuinely issue SQL++ queries without an outer cache wrapper. When comparing SDK vs. Template, document **differences in converters, generated SQL++, and mapping overhead** so not every latency gap is attributed to the index.

## 25. MutationState: Correctness Testing Against Known Writes

Alongside `REQUEST_PLUS`, the Java SDK can obtain mutation tokens from KV mutations and construct `MutationState`:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryResult;

// orders, cluster, id, customerId are already prepared.
MutationResult mutation = orders.insert(
        id, JsonObject.create()
                .put("customerId", customerId)
                .put("status", "CREATED"));

if (mutation.mutationToken().isEmpty()) {
    throw new IllegalStateException(
            "Test requires a mutation token");
}

MutationState state = MutationState.from(mutation);

String sql = """
    SELECT META(o).id AS documentId
    FROM `shop`.`sales`.`orders` AS o
    WHERE o.customerId = $customerId
    """;

QueryResult result = cluster.query(
        sql,
        queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .consistentWith(state));
~~~

In production, if no token is available, the application must follow an SLO-driven fallback like `REQUEST_PLUS` or switch to KV by ID; **never fabricate tokens from CAS or client timestamps**.

### 25.1. Multiple mutations require multiple matching watermarks

If a request inserts two Orders A and B, a state containing only token A does not automatically prove the index caught up with B. Use SDK APIs to merge the needed mutation results/tokens within the supported keyspace context and test with isolated data.

### 25.2. AT_PLUS does not create a historical snapshot

An Order just written and then updated by another worker can return the newer status even when `consistentWith` satisfied the earlier bound. Mutation-based consistency is an **index-progress constraint**, not a database-wide point-in-time lock.

## 26. Reactive Testing: Completion Ordering Does Not Replace Consistency

With Spring WebFlux, a reactive pipeline can chain write then query:

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;
import reactor.core.publisher.Flux;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    Flux<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

Illustrative service:

~~~java
import reactor.core.publisher.Flux;

public Flux<OrderDocument> saveThenQuery(
        OrderDocument newOrder) {

    return reactiveOrders.save(newOrder)
            .flatMapMany(saved ->
                    reactiveOrders.findByCustomerIdAndStatus(
                            saved.getCustomerId(), "CREATED"));
}
~~~

`flatMapMany` ensures the query Publisher is subscribed after `save` emits success. However, **Reactive does not make GSI update immediately**, does not eliminate `REQUEST_PLUS` wait times, and does not create transactions.

In reactive integration tests, you can use `StepVerifier` at the test layer to await signals and assert rows when queries succeed; you still need indexes, fixtures, cleanup, and timeouts. Never call `block()` on the WebFlux event loop or fire-and-forget `subscribe()` in services expecting ordered read-after-write.

## 27. Failure Injection and Recovery: Only in Lab Environments

If you need to understand behavior when the Index Service falls behind mutations, you can build a controlled recovery scenario on an **isolated cluster**, though it is not required for correctness tests:

- Establish baseline query/index metrics.
- Apply stepped write load.
- Observe backlog, timeouts, and recovery.
- If testing node failures/rebalances, have recovery runbooks, operational approval, and time limits.
- Never disrupt customer-serving clusters, and never force failovers solely to prove `NOT_BOUNDED` can be stale.
- Do not treat a degraded node's behavior as representative of steady-state production latency.

**Keep goals separate:** correctness tests verify query guarantees; stress/failure tests observe system behavior under distress. Do not blur contract definitions across the two test groups.

## 28. Distinguishing GSI Staleness from Caches, Replicas, and Search

| Symptom | Investigation path |
| --- | --- |
| Active KV sees Order, `NOT_BOUNDED` SQL++ does not | GSI freshness, `WHERE`, index plan |
| KV sees Order, `REQUEST_PLUS` SQL++ sees it, service stays stale | Application/HTTP cache, code path |
| Direct SDK query succeeds, Repository query fails | Type discriminator, converters, keyspace, mapping |
| Two web instances return different values | Local caches, routing/deployment, topology |
| Replica read returns stale value | Replica lag / KV replica semantics |
| Search index misses new keyword | Search/FTS consistency differs from SQL++ GSI |
| Write timed out, uncertain if document exists | Ambiguous mutation, idempotency, KV lookup |
| Query returns 0 rows after timeout | Application swallowed exception; not "no Orders" |

Do not measure Index Service latency through an HTTP client behind a CDN if responses are cached. Bypass all result caches in GSI tests; test cache freshness in separate experiments.

## 29. Common Mistakes When Writing Index Lag Benchmarks

1. **Running once and publishing a baseline figure:** a single run does not show a distribution.
2. **Asserting `NOT_BOUNDED` must be stale:** the mechanism provides no such guarantee.
3. **Using `Thread.sleep(100)` as a consistency fix:** no proof the index caught up.
4. **Omitting the query plan:** you might be measuring a different index.
5. **Keeping `LIMIT 20` on multi-ID datasets:** missing rows can come from pagination.
6. **Ignoring cache hits:** requests may never have reached Couchbase.
7. **Counting only observed samples and dropping censored ones:** artificially skews statistics upward.
8. **Lumping query timeouts into "not yet visible":** mixes system failures with index freshness.
9. **Skipping fixture cleanup:** leftover data distorts distributions and adds load.
10. **Sharing `customerId`:** other mutations alter result sets.
11. **Not recording write ACK timestamps:** counting insert duration as index lag.
12. **Mixing raw SDK JSON and Repository mappers:** queries may filter on discriminators.
13. **Not monitoring the Index Service:** blind to actual backlog state.
14. **Benchmarking on production:** risks customer impact and availability.
15. **Generating unbounded load:** turns measurements into outages.
16. **Claiming `REQUEST_PLUS` is always faster/slower by a constant:** lacks load and topology context.

A strong report also states **what the experiment cannot conclude**.

## 30. Operations and Runbook When Measurements Look Abnormal

~~~mermaid
flowchart TD
    A["Write ACK probe yet query misses Order"] --> B{"Does KV get by ID see source?"}
    B -->|No| C["Check write ACK, keyspace, TTL, transaction, replica"]
    B -->|Yes| D["Bypass cache, run SQL++ directly"]
    D --> E{"Are WHERE/filter/index plan valid?"}
    E -->|No| F["Fix query, index, mapping, LIMIT"]
    E -->|Yes| G{"Did REQUEST_PLUS succeed?"}
    G -->|No, timeout/error| H["Measure index backlog, query timeout, service health"]
    G -->|Yes| I["Observe NOT_BOUNDED and metrics under load"]
    I --> J["Aggregate first-probe hit, censored, p95/p99"]
~~~

When results deviate from expectations:

1. Verify exact write ACK and keyspace.
2. Read the active KV source; do not start with SQL++ if the source is missing.
3. Verify SQL++, index state, `EXPLAIN`, and filters.
4. Bypass result caches and confirm every probe actually sends a query.
5. Inspect `REQUEST_PLUS` errors/timeouts before evaluating lag.
6. Check Index Service backlog, node health, CPU/memory/disk.
7. Align metrics with the write/query load timeline.
8. If queries are slow due to scan/sort/network, do not blame index waiting.
9. Compare workloads against baselines on identical configurations.
10. File evidence-backed tickets/improvements rather than acting on gut feelings like "index seems slow".

## 31. Standard Results Report Template

An internal report should contain:

**A. Objectives**

- Correctness: `REQUEST_PLUS` queries read writes ACKed prior to the query bound.
- Characterization: Distribution of `NOT_BOUNDED` first-observed times.
- Performance: Query p95/p99 and timeouts across mutation rates.

**B. Environment**

~~~text
Server version   : ...
Java SDK version : ...
Spring Data      : ...
Topology         : ...
Keyspace         : shop.sales.orders (test)
Index definition : ...
Query SQL++      : ...
Concurrency      : ...
Write rate       : ...
Query rate       : ...
Timeout          : ...
Cache path       : bypassed
~~~

**C. Results**

| Group | Metric | Value |
| --- | --- | --- |
| Correctness | `REQUEST_PLUS` pass/fail | Fill after test |
| Correctness | `MutationState` pass/fail when token present | Fill after test |
| Observability | First-probe hit rate | Fill after test |
| Observability | Visible within bounded window | Fill after test |
| Observability | Censored samples | Fill after test |
| Performance | `NOT_BOUNDED` p95/p99 latency | Fill after test |
| Performance | `REQUEST_PLUS` p95/p99 latency | Fill after test |
| Performance | Query timeout/error rate | Fill after test |
| Index | Mutation backlog/lag by phase | Fill after test |
| Capacity | CPU/memory/disk/throughput | Fill after test |

**D. Scope Limits on Conclusions**

- Bounded polling does not give exact internal index update timestamps.
- Results represent only the tested workload and topology.
- A second query may see the mutation simply because the index caught up during natural lag.
- Type discriminators/covering indexes must be noted when comparing API layers.
- When censored samples are numerous, observed-time percentiles do not describe the whole population.

**E. Actions**

- Keep/adjust consistency per endpoint SLO.
- Optimize indexes/queries/pagination if scans are too expensive.
- Replace field queries with KV where IDs are known.
- Tune capacity/backpressure/timeouts backed by evidence.
- Add monitoring and regression tests for flows requiring freshness.

## 32. Self-Check Questions

**1. Why is a test demanding `NOT_BOUNDED` be stale flaky?** Because GSI can update in time; `NOT_BOUNDED` simply does not force waiting on a new bound.

**2. What conditions does a `REQUEST_PLUS` correctness test require?** ACKed write, matching keyspace/index/filter, no competing mutations, and successful query completion.

**3. If a `REQUEST_PLUS` query times out, is asserting "no Order exists" valid?** No. A timeout is a query error, not an empty result.

**4. Does seeing an Order on a probe at 80 ms mean index lag is exactly 80 ms?** No. That includes polling/network/query latency and is only a bounded observation.

**5. Why omit `LIMIT 20` in probes with multiple Orders?** The row might fall outside the page, falsely implying the index hadn't seen it.

**6. When do you use `MutationState`?** When valid mutation tokens exist and the query needs to wait for specific writes.

**7. Can CAS replace mutation tokens?** No. CAS guards concurrent writes; tokens describe mutation progress for index consistency.

**8. Why save `EXPLAIN`?** To confirm which index and plan the query actually used during measurements.

**9. How do caches affect measurements?** Cache hits can return old rows without ever running new SQL++.

**10. Does reactive execution make indexes update faster?** No. It changes I/O orchestration, not when GSI processes mutations.

**11. What is a censored sample?** A mutation not observed within the defined sampling window; its true visibility time is unknown beyond the bound.

**12. Should you benchmark on a production cluster?** No; use an isolated environment with bounded load.

## 33. Guided Practical Exercises

### Exercise A — Writing a valid test

Starting from `RequestPlusReadAfterWriteIT` in section 11, add a KV get assertion by ID and verify SQL++ query parameters. Run against a test collection with an online index.

**Passing criteria:** Succeeding `REQUEST_PLUS` query contains the Order, independent of whether `NOT_BOUNDED` was stale.

### Exercise B — Bounded sampling

Run `ControlledLagSampler` across many iterations with isolated IDs/customerIds and an overall job deadline. Collect first-probe hits, censored counts, and first-observed latency distributions.

**Passing criteria:** No assertions forcing lag; timeouts/errors logged separately rather than hidden as "not seen".

### Exercise C — Increasing write load

On a lab cluster, generate three controlled mutation-rate tiers. Measure query p95/p99 latency, backlog, and first-probe hit rate.

**Questions:** Did index lag rise with mutation rate? Did query plan or resource factors introduce noise?

### Exercise D — Testing updates

Transition status `CREATED → PAID` using a status query with an appropriate index. Verify `REQUEST_PLUS` reflects the new membership without concurrent updates; use `NOT_BOUNDED` strictly to observe detection timing.

### Exercise E — Separating caches

Enable Spring Cache on a list service, populate before insert without invalidation, and compare:

- Direct SDK SQL++ `REQUEST_PLUS`.
- `@Cacheable` service.
- Service after eviction.

**Question:** Which case is index lag and which is stale cache?

### Exercise F — Analyzing censored data

Across 500 sample mutations (count is just an exercise parameter), a fraction did not appear before the deadline. Explain why percentiles computed solely from observed samples can overstate index visibility speed.

### Exercise G — Choosing production APIs

A user needs to view the exact Order just created by ID, without the full history. Compare one `findById` call with an indexed `REQUEST_PLUS` query by `customerId`.

**Suggested answer:** Use the saved representation or KV by ID; do not add index-wait overhead for a key that is already known.

## 34. Pre-Signoff Checklist for Experiment Results

- [ ] Clearly defined correctness tests and latency observations as **two distinct test types**?
- [ ] Field queries target the exact bucket/scope/collection?
- [ ] Online indexes, `EXPLAIN`, and SQL++ recorded?
- [ ] Fixtures use unique document IDs/customerIds per iteration?
- [ ] No competing mutations alter results?
- [ ] Probes omit skewing `LIMIT`/sorts or explicitly control them?
- [ ] KV source checks present to separate writes from indexes?
- [ ] No application/HTTP caches on the GSI probe path?
- [ ] `NOT_BOUNDED` is **not** asserted to be stale?
- [ ] `REQUEST_PLUS`/`MutationState` tested under their actual guarantee conditions?
- [ ] Sampling bounds max probes, deadline, QPS, and concurrency?
- [ ] Errors/timeouts separated from "row not visible"?
- [ ] Duration clock is monotonic, not wall-clock?
- [ ] First-observed time named accurately, never equated with index internals?
- [ ] Reported censored samples, sampling intervals, and confidence/limits?
- [ ] Recorded mutation rates, query rates, and cluster topology?
- [ ] Collected Index backlog/lag, Query p95/p99, and resource metrics?
- [ ] Measured recovery after dropping load?
- [ ] Avoided fabricating benchmark figures or overgeneralizing to production?
- [ ] Fixture cleanup handles ambiguous write outcomes?
- [ ] CAS, TTL, transactions, durability, and Search distinguished separately?
- [ ] Runbook ready for `REQUEST_PLUS` timeouts or Index Service overload?
- [ ] No disruptive experiments run on production?
- [ ] Report includes conclusions, limitations, and SLO-aligned recommendations?

## 35. Conclusion

**Testing index update latency in controlled scenarios does not mean forcing SQL++ to return stale data.** In Couchbase, `NOT_BOUNDED` permits an unrefreshed index without mandating staleness; therefore use it to **observe** within a bounded sampling window, never with assertions requiring missed documents. To test **read-after-write guarantees**, use `REQUEST_PLUS` or `MutationState/consistentWith` with ACKed mutations, proper queries/indexes, and test data free of competing updates.

In **Spring Data Couchbase**, cleanly separate KV by key, SQL++ via secondary indexes, caches, and CAS/TTL/transaction mechanisms. A credible engineering conclusion must include **query plans, fixtures, sampling methodology, censored data, timeout/error rates, and Index Service metrics**, generalizing strictly within the tested workload. Conducting both test types properly lets teams choose freshness by SLO without sacrificing operability to flawed assumptions.
