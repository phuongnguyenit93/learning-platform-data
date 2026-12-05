# Simulating Read-After-Write with Multiple Consistency Levels

In **Spring Data Couchbase**, the fact that `repository.save(entity)` completes and `repository.findById(id)` reads back the document **does not mean** every SQL++ query by `status`, `tenant_id`, or a secondary index will immediately see the new document. This exercise lets you observe firsthand the differences between **KV read-after-write**, default SQL++ (**`NOT_BOUNDED`**), SQL++ **`REQUEST_PLUS`**, and **`AT_PLUS` via mutation state** when the API supplies a mutation token.

This lesson belongs to the **Hands-on Exercises** chapter of the **SPRING_DATA_COUCHBASE** module. It applies document mapping, repositories, and `ReactiveCouchbaseTemplate` alongside the Couchbase Java SDK reactive API, SQL++, buckets/scopes/collections, secondary indexes, TTL, CAS, durability, transactions, and reactive API choices to achieve performance, consistency, and operability.

> **The goal of this experiment is not to force `NOT_BOUNDED` to return stale data.** On a healthy cluster, an index can catch up before the query starts. The goal is to recognize **what each mode guarantees**, what can be measured in a run, and never infer a guarantee from a lucky observation when the API does not promise it.

## 1. Deliverables to Complete

After this exercise, you should have:

1. A **lab-only** bucket/scope/collection with a built, `ONLINE` index.
2. Short documentation of the namespace and Couchbase Server, Spring Data Couchbase, and Java SDK versions.
3. An **insert → KV get** path proving ID-based reads see a confirmed mutation.
4. A SQL++ query **over indexed attributes**, avoiding `USE KEYS` so the exercise does not become a KV lookup.
5. Three runs of the same statement using `NOT_BOUNDED`, `REQUEST_PLUS`, and `consistentWith(MutationState)`.
6. A log table recording document ID, run ID, visibility status, `generation`, wait time, errors, and query plan.
7. An explanation of why missing rows in `NOT_BOUNDED` **may** stem from index lag, or alternatively from wrong predicates, an unready index, TTL, or namespace mismatches.
8. A `StepVerifier` test suite that does not assert `NOT_BOUNDED` must be stale.
9. An update scenario verifying the **new version** rather than merely `rowCount > 0`.
10. A clear breakdown distinguishing query scan consistency, CAS, durability, TTL, and transactions.

## 2. Map of Consistency Levels in This Lesson

| Read Path | Role | Guarantee to Understand |
| --- | --- | --- |
| KV `get(documentId)` on active path | Fetch a document by key | After a confirmed KV write with no competing writers/TTL, typically reads the newly written state without waiting on secondary indexes. |
| SQL++ `NOT_BOUNDED` | Query does not require secondary indexes to catch up to recent mutations | May see the new state or not yet; provides no read-your-own-write guarantee through indexes this way. |
| SQL++ `REQUEST_PLUS` | Requires relevant indexes to catch up to the query's consistency timestamp | May have to wait for indexes, increasing latency or timeout risk. |
| SQL++ `consistentWith(MutationState)`, often called `AT_PLUS` | Binds the query to mutations recorded in the token/state | Requires a valid mutation token; does not mean all unrelated cluster writes must be indexed. |
| KV replica-read API | Reads from replicas when permitted by API | Does not default to the same freshness as an active KV get. |

**Non-negotiable distinction:** `REQUEST_PLUS`/`AT_PLUS` is **Query Service scan consistency**; durability is **storage/replica write acknowledgment**; CAS is **mutation concurrency checking**; and transactions provide **multi-operation atomicity within a supported scope**. None of these mechanisms replaces another.

### 2.1. "AT_PLUS" in the Java SDK

In Couchbase Java SDK 3.x, the standard way to bind a query to a mutation is:

```java
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryOptions;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

MutationState state = MutationState.from(mutationResult);
QueryOptions options = queryOptions().consistentWith(state);
```

`mutationResult` must come from a **real mutation** with an available token. Never fabricate a token from a document ID, CAS, or timestamp. Spring Data repository `save` typically returns the entity rather than **exposing the SDK `MutationResult` directly**; therefore, the `AT_PLUS` portion of this lab uses the reactive Java SDK directly. Verify method signatures against your actual SDK version.

## 3. Setting Up a Safe Test Environment

Namespace example:

```text
bucket:     training
scope:      consistency_lab
collection: documents
tenant:     lab-tenant-a
```

You need Couchbase KV, Query, and Index Services, a test user with read/write permissions **scoped strictly to the lab namespace**, and matching query permissions. Indexes can be pre-created by an admin without granting DDL permissions to the application account.

Pre-run environment log table:

| Component | Recorded Value |
| --- | --- |
| Couchbase Server version | Fill in real value |
| Spring Boot / Spring Data Couchbase version | Fill in real value |
| Couchbase Java SDK version | Fill in real value |
| Reactor / Java version | Fill in real value |
| Bucket/scope/collection | `training/consistency_lab/documents` |
| Index and build status | Fill in after verifying `ONLINE` |
| Initial trial count | 10–20, sequential |
| Durability option | Keep fixed, document explicitly |
| Fixture TTL | None or long enough for measurements |
| Query mode / timeout | Record per trial |

Never run experiments against production, and **never generate massive load just to force stale reads**. If the index catches up immediately, that is a valid observation.

### 3.1. Why Must You Never Slow Down or Disable Production Indexes?

Altering Index Service state in a shared environment impacts unrelated applications. This exercise measures behavioral semantics—**not** induced outages. To study index backlogs, use a dedicated cluster with bounded load and explicit authorization.

## 4. Designing Fixtures to Prevent False Results

Each trial creates a new document with a unique `run_id`:

```json
{
  "tenant_id": "lab-tenant-a",
  "run_id": "batch-a1f3-trial-001",
  "status": "ACTIVE",
  "generation": 1,
  "payload": "consistency-demo"
}
```

Document key:

```text
consistency::lab-tenant-a::batch-a1f3-trial-001
```

**Design rationale:**

- KV lookups use the exact **document ID**.
- SQL++ queries filter on `tenant_id`/`status`/`run_id` so the index is genuinely exercised.
- `generation=1` verifies version state; in the update step, increment it to `2` to observe which version is returned.
- A unique `run_id` prevents accidentally matching results from an earlier run.
- Tenant is a fixed value controlled by the server/test runner, never taken arbitrarily from an HTTP request.

Never reuse an existing document ID with `insert`: create-only insert throws a duplicate error, which is **not** an index lag scenario.

## 5. Creating the Secondary Index and Standard SQL++ Query

Execute in **Query Workbench on the test cluster** or an authorized DDL tool:

```sql
CREATE INDEX ix_lab_tenant_status_run_gen
ON `training`.`consistency_lab`.`documents` (
    `tenant_id`,
    `status`,
    `run_id`,
    `generation`
);
```

This index provides an access path for querying by tenant, status, and run ID. You do not recreate the index per trial. If it already exists, verify its definition and `ONLINE` state instead of creating a duplicate index.

Standard SQL++ used across all three modes:

```sql
SELECT META(d).id AS documentId,
       d.run_id AS runId,
       d.generation AS generation
FROM `training`.`consistency_lab`.`documents` AS d
WHERE d.tenant_id = $tenantId
  AND d.status = $status
  AND d.run_id = $runId;
```

### 5.1. Why Not Use `USE KEYS`?

`USE KEYS` or key-based predicates can bypass the secondary index whose behavior this lab aims to measure. If a document appears immediately afterward, you have only proven key-based access—**not** compared secondary-index visibility. Keep the SQL++ predicate over the three JSON fields above.

### 5.2. Inspect `EXPLAIN` Before Collecting Metrics

```sql
EXPLAIN
SELECT META(d).id AS documentId,
       d.run_id AS runId,
       d.generation AS generation
FROM `training`.`consistency_lab`.`documents` AS d
WHERE d.tenant_id = "lab-tenant-a"
  AND d.status = "ACTIVE"
  AND d.run_id = "example-run";
```

Inspect which index the planner selects, the index scan spans, whether `Fetch` or sort is required, and JSON field alignment. If the plan differs from expectations, record it—never claim "measured index X" merely because `CREATE INDEX` ran.

### 5.3. Reasons a Query Returns Zero Rows Other Than Stale Index

- Wrong bucket/scope/collection.
- Query filters `status="SUSPENDED"` while the document is `ACTIVE`.
- `run_id`/`tenant_id` bound incorrectly or referencing an old ID.
- Index is not `ONLINE` yet.
- SQL++ syntax error or missing Query Service permissions.
- Document expired via TTL or was deleted by another test.
- Query uses a different Spring Data type discriminator.
- The reactive publisher was never subscribed to.

Verify **KV readback + JSON field values + SQL++ parameters + plan** before blaming index lag.

## 6. Document Mapping in Spring Data Couchbase

Although the `AT_PLUS` measurement uses the SDK directly, you should understand how a Spring Data app creates and reads documents.

```java
package example.consistency;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("consistency_lab")
@Collection("documents")
public class ConsistencyDocument {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("run_id")
    private String runId;

    @Field("status")
    private String status;

    @Field("generation")
    private Integer generation;

    @Version
    private Long version;

    protected ConsistencyDocument() {}

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getRunId() { return runId; }
    public String getStatus() { return status; }
    public Integer getGeneration() { return generation; }
    public Long getVersion() { return version; }

    // Constructors/factories and domain setters omitted.
}
```

Repository:

```java
package example.consistency;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ConsistencyRepository
        extends ReactiveCouchbaseRepository<
            ConsistencyDocument, String> {

    Flux<ConsistencyDocument> findByTenantIdAndStatusAndRunId(
        String tenantId,
        String status,
        String runId
    );
}
```

Explanation:

- `@Id` binds the document key; it does not create an `id` JSON field automatically.
- `@Field` maps a Java property to its JSON field name.
- `@Version` supports optimistic locking/CAS per Spring Data Couchbase release/write path; it is **not** query scan consistency.
- `findById` normally accesses KV by ID.
- A derived query on three attributes normally runs via SQL++/secondary index; verify the actual SQL++ and index used.
- Spring Data can add a type discriminator like `_class` and mapping metadata; documents written directly with SDK `JsonObject` **do not automatically carry Spring Data entity metadata**.

**Lab rule:** Documents inserted directly via SDK are read back via SDK `get`/direct SQL++. An independent `repository.save` test must create its fixtures via the repository with matching mapping to avoid false failures from missing discriminators.

## 7. Baseline: Repository `save` Then `findById`

```java
import reactor.core.publisher.Mono;

Mono<ConsistencyDocument> readAfterWrite =
    repository.save(document)
        .flatMap(saved ->
            repository.findById(saved.getId())
        );
```

Within a single subscription, `findById` executes **after `save` completes successfully**. That is proper reactive sequencing. Never write:

```java
// Wrong: two independent subscriptions with no ordering guarantee.
repository.save(document).subscribe();
repository.findById(document.getId()).subscribe();
```

A standard KV read on the active path by ID, absent concurrent writes/deletes/TTL, is expected to see the document right after a confirmed write. If it does not, check the ID, namespace, TTL, errors, or replica reads rather than blaming a secondary index.

**What this does not prove:** That a `WHERE tenant_id = ...` query through the Query Service sees the same mutation yet.

## 8. Baseline: Reactive SDK Insert Then KV Get

The main experiment needs `MutationResult`. Use the reactive Couchbase Java SDK with `Collection` pointing to the test namespace:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Mono;

public Mono<JsonObject> insertThenKvGet(
        Collection collection,
        String documentId,
        String runId) {

    JsonObject body = JsonObject.create()
        .put("tenant_id", "lab-tenant-a")
        .put("status", "ACTIVE")
        .put("run_id", runId)
        .put("generation", 1)
        .put("payload", "consistency-demo");

    return collection.reactive()
        .insert(documentId, body)
        .flatMap(result ->
            collection.reactive().get(documentId)
        )
        .map(getResult -> getResult.contentAsObject());
}
```

Run with a **new ID**—do not reuse it for `insert` in the `AT_PLUS` experiment. Once the insert completes, verify KV get returns `run_id` and `generation=1`. This is a non-blocking I/O pipeline; never call `block()`/`subscribe()` inside a WebFlux service.

### 8.1. KV and Secondary Indexes Are Separate Paths

```text
KV insert -> mutation acknowledged -> KV get(docId)
                                   |
                                   +-> SQL++ WHERE field
                                        -> Query Service
                                        -> secondary index
```

KV get does not wait on secondary indexes for key lookups. SQL++ queries have separate index freshness semantics. Hence "KV sees it while SQL++ does not yet" is never proof that Couchbase lost data.

## 9. Mode 1 — Default SQL++ / `NOT_BOUNDED`

Java SDK 3.x:

```java
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

QueryOptions ordinary = queryOptions()
    .scanConsistency(QueryScanConsistency.NOT_BOUNDED);
```

This mode does not require the Query Service to wait for indexes to reflect recent mutations. Either 0 rows **or** 1 row is a valid outcome in a fresh insert trial. If the index caught up quickly, `NOT_BOUNDED` still returns the row.

**Wrong:** `assertEquals(0, rowCount)` as a guaranteed property of this mode.

**Right:** Record row count and elapsed time and compare against stronger consistency modes under identical conditions; if the row is missing, verify query/index/TTL/parameters before concluding lag.

## 10. Mode 2 — SQL++ `REQUEST_PLUS`

```java
QueryOptions requestPlus = queryOptions()
    .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
```

`REQUEST_PLUS` requires relevant indexes to catch up to the query's consistency timestamp before returning results. Because it may have to wait for indexes, this mode can increase wait time or time out during an index backlog.

It **does not**:

- Open a multi-document transaction.
- Strengthen durability of the prior mutation.
- Prevent another writer from updating the same document.
- Create an immutable snapshot across multiple HTTP requests.
- Guarantee fast queries or returned rows when predicates mismatch or TTL expired.

In an isolated fixture with no races, after a confirmed insert and with matching predicates, a normally completing `REQUEST_PLUS` query is expected to see the mutation.

## 11. Mode 3 — `AT_PLUS` with Mutation Token

After a KV `insert`/`replace`, the SDK can return a `MutationResult` carrying a mutation token. From that:

```java
import com.couchbase.client.java.query.MutationState;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

MutationState state = MutationState.from(mutationResult);
QueryOptions atPlus = queryOptions().consistentWith(state);
```

This binds the query to the specific mutation. `consistentWith` does not need `REQUEST_PLUS` alongside it; create a **fresh `QueryOptions`** for each mode.

### 11.1. Unavailable Token

Depending on SDK/Server configuration, the mutation token may be absent:

```java
if (mutationResult.mutationToken().isEmpty()) {
    throw new IllegalStateException(
        "Mutation token unavailable; AT_PLUS not run"
    );
}
```

In your report, record `AT_PLUS: NOT_RUN` with the reason whenever the token is absent. **Never** synthesize a token from CAS or current time, and never substitute `REQUEST_PLUS` and label it `AT_PLUS`.

### 11.2. `AT_PLUS` and `REQUEST_PLUS` Differ in Scope

A mutation state describes the specific mutations the query must observe. `REQUEST_PLUS` requires index freshness up to the query timestamp; wait times between the two modes can diverge when many unrelated writes occur across the cluster. Never claim `AT_PLUS` is **always** faster—measure under comparable query plans and load.

## 12. Using One SQL++ Query and Named Parameters for Every Mode

Java SDK 3.x, with `Cluster` and `QueryOptions`:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import reactor.core.publisher.Flux;

private static final String SELECT_SQL = """
    SELECT META(d).id AS documentId,
           d.run_id AS runId,
           d.generation AS generation
    FROM `training`.`consistency_lab`.`documents` AS d
    WHERE d.tenant_id = $tenantId
      AND d.status = $status
      AND d.run_id = $runId
    """;

public Flux<JsonObject> queryByRunId(
        Cluster cluster,
        String tenantId,
        String runId,
        QueryOptions options) {

    options.parameters(
        JsonObject.create()
            .put("tenantId", tenantId)
            .put("status", "ACTIVE")
            .put("runId", runId)
    );

    return cluster.reactive()
        .query(SELECT_SQL, options)
        .flatMapMany(result -> result.rowsAsObject());
}
```

**Version note:** This shows the Java SDK 3.x API shape; verify imports and signatures against your actual dependencies. Create a **new `QueryOptions`** per query rather than sharing a mutable instance across concurrent requests or subscriptions.

Never concatenate client-supplied `runId`/tenant values into SQL++. Named parameters avoid escaping bugs and reduce injection risk. Bucket/scope/collection must remain server-controlled rather than client-selectable beyond authorization.

## 13. Recording Observations per Query

A minimal record:

```java
public record Observation(
    String mode,
    int rowCount,
    boolean sawGenerationOne,
    long clientElapsedMillis
) {}
```

Helper:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.query.QueryOptions;
import java.util.concurrent.TimeUnit;
import reactor.core.publisher.Mono;

public Mono<Observation> observe(
        Cluster cluster,
        String tenantId,
        String runId,
        String mode,
        QueryOptions options) {

    return Mono.defer(() -> {
        long startedAt = System.nanoTime();

        return queryByRunId(cluster, tenantId, runId, options)
            .collectList()
            .map(rows -> new Observation(
                mode,
                rows.size(),
                rows.stream().anyMatch(
                    row -> runId.equals(row.getString("runId"))
                        && Integer.valueOf(1).equals(
                            row.getInt("generation")
                        )
                ),
                TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedAt
                )
            ));
    });
}
```

`Mono.defer` starts the timer **at subscription time**, not when the variable is constructed. `collectList` is safe only because `run_id` is unique per trial and yields 0–1 rows; never apply it verbatim to a production query returning millions of rows.

**Interpreting measurements:**

- `clientElapsedMillis` includes scheduling, SDK, network, Query Service, and decoding; it is **not pure server execution time**.
- `rowCount > 1` indicates a broken test fixture or predicate; never hide it with `take(1)`.
- Errors must propagate to the test/report—never swallow them with `onErrorResume(error -> Mono.just(emptyObservation))`.
- Returning zero rows is completely distinct from a query timeout or permission error.

## 14. Running All Three Modes from the Same Mutation

Combine the helpers above inside a `ConsistencyLab` class with injected `Cluster` and `Collection`. Illustrative Java SDK 3.x structure:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryScanConsistency;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public record Trial(
    String documentId,
    String runId,
    Observation notBounded,
    Observation atPlus,
    Observation requestPlus
) {}

public Mono<Trial> runTrial(
        Cluster cluster,
        Collection collection,
        String tenantId,
        String runId) {

    String documentId =
        "consistency::" + tenantId + "::" + runId;

    JsonObject doc = JsonObject.create()
        .put("tenant_id", tenantId)
        .put("run_id", runId)
        .put("status", "ACTIVE")
        .put("generation", 1)
        .put("payload", "consistency-demo");

    return collection.reactive()
        .insert(documentId, doc)
        .flatMap(mutation -> {
            if (mutation.mutationToken().isEmpty()) {
                return Mono.error(new IllegalStateException(
                    "Mutation token missing; cannot claim AT_PLUS"
                ));
            }

            MutationState state = MutationState.from(mutation);

            return observe(
                    cluster, tenantId, runId,
                    "NOT_BOUNDED",
                    queryOptions().scanConsistency(
                        QueryScanConsistency.NOT_BOUNDED
                    )
                )
                .flatMap(notBounded ->
                    observe(
                        cluster, tenantId, runId,
                        "AT_PLUS",
                        queryOptions().consistentWith(state)
                    )
                    .flatMap(atPlus ->
                        observe(
                            cluster, tenantId, runId,
                            "REQUEST_PLUS",
                            queryOptions().scanConsistency(
                                QueryScanConsistency.REQUEST_PLUS
                            )
                        )
                        .map(plus -> new Trial(
                            documentId, runId,
                            notBounded, atPlus, plus
                        ))
                    )
                );
        });
}
```

**This sample code is a class excerpt, not a complete application:** combine `SELECT_SQL`, `queryByRunId`, and `observe` in one component, wire test cluster/collection configuration, exception handling, transaction scopes if applicable, and release-matched dependencies.

### 14.1. Why One Mutation Instead of Three?

Running three separate `insert` calls with the same ID fails on duplicates for the second and third. Using different IDs per mode within a single measurement without controlling variables means data and index states are no longer equivalent. This design creates **one mutation** and runs all three queries against the same `runId`.

### 14.2. Why Does `NOT_BOUNDED` Run First?

Testing `NOT_BOUNDED` immediately after `insert` maximizes the chance of observing secondary-index lag. After `AT_PLUS` or `REQUEST_PLUS`, the index has already advanced, making a trailing default query much more likely to see the document.

**Fairness warning:** The three queries run at slightly different instants; a single trial cannot prove which mode is faster. To study latency, run many independent trials with fresh run IDs, vary execution order in a controlled manner, and log timestamps and load.

### 14.3. What to Do If the Mutation Token Is Missing?

The code throws an explicit error because a full trial requires all three modes. A fuller test harness can log:

```text
NOT_BOUNDED:  RUN
AT_PLUS:      NOT_RUN (mutation token unavailable)
REQUEST_PLUS: RUN
```

Never report a `NOT_BOUNDED` query that happened to see the row as "AT_PLUS PASS." Having a valid token is an **experimental precondition**, not something you can fake with an empty `MutationState`.

## 15. Running Multiple Trials Without Heavy Load

Example using a `lab` wrapper exposing `runTrial(tenantId,runId)`:

```java
import java.util.UUID;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

String batchId = UUID.randomUUID().toString();

Mono<java.util.List<Trial>> experiment = Flux.range(1, 20)
    .concatMap(i -> lab.runTrial(
        "lab-tenant-a",
        batchId + "-trial-" + i
    ))
    .collectList();
```

`concatMap` executes trials **sequentially**. Twenty documents is small enough for an initial lab; increasing concurrency is **a separate variable** that must be documented in dedicated load tests.

Never add `Thread.sleep` between insert and query: it gives the index time to catch up and defeats testing "read immediately after write." Never call `subscribe()` multiple times on the same `insert` publisher.

## 16. `StepVerifier`: Assert Guarantees, Not Coincidences

An integration test with an `ONLINE` index, valid query, mutation token, and valid TTL:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void requestPlusAndAtPlusObserveOwnWrite() {
    String runId = "trial-" + UUID.randomUUID();

    StepVerifier.create(
            lab.runTrial("lab-tenant-a", runId)
        )
        .assertNext(trial -> {
            assertThat(trial.atPlus().sawGenerationOne())
                .isTrue();
            assertThat(trial.requestPlus().sawGenerationOne())
                .isTrue();
            assertThat(trial.notBounded().rowCount())
                .isBetween(0, 1);
        })
        .verifyComplete();
}
```

**Why is `NOT_BOUNDED` not forced to `== 0`?** Because it is allowed to read whatever index state is current—it does not force stale results. Seeing the document immediately is completely valid.

### 16.1. Separate KV Test

```java
StepVerifier.create(
        collection.reactive().insert(key, body)
            .then(collection.reactive().get(key))
            .map(result -> result.contentAsObject()
                .getString("run_id"))
    )
    .expectNext(expectedRunId)
    .verifyComplete();
```

`key` is a fresh ID; `body` contains `run_id=expectedRunId`. This test verifies only the KV path—not SQL++ secondary-index visibility.

### 16.2. When `AT_PLUS` Cannot Run

If the SDK returns no mutation token, the test must report **SKIPPED/NOT_RUN with a specific reason** or fail setup per policy. Never alter the assertion to `REQUEST_PLUS` and claim it tested `AT_PLUS`.

## 17. Sample Table for Recording Measurements

| Trial | Operation / Mode | KV Confirmed? | SQL++ Saw Generation 1? | Row Count | Client Latency (ms) | Errors / Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 001 | KV get | ... | Not applicable | ... | ... | ... |
| 001 | NOT_BOUNDED | ... | ... | ... | ... | ... |
| 001 | AT_PLUS | ... | ... | ... | ... | ... |
| 001 | REQUEST_PLUS | ... | ... | ... | ... | ... |
| 002 | KV get | ... | Not applicable | ... | ... | ... |
| 002 | NOT_BOUNDED | ... | ... | ... | ... | ... |
| 002 | AT_PLUS | ... | ... | ... | ... | ... |
| 002 | REQUEST_PLUS | ... | ... | ... | ... | ... |

Never enter fabricated numbers into the table. On a timeout or exception, record a clear error entry rather than writing `rowCount=0` as if the query completed empty.

### 17.1. Statistics Across Multiple Trials

Suggested summaries:

- Rate at which `NOT_BOUNDED` saw the row across N trials **under measured conditions**.
- Median and p95 latency per mode.
- Count of query timeouts/errors.
- Count of unavailable mutation tokens.
- Count of cases where index/plan mismatched the fixture.
- Difference between client latency and Server query metrics when available.

An observation that "`NOT_BOUNDED` saw the row in 20/20 trials" must **never** be rewritten as "`NOT_BOUNDED` guarantees read-your-own-write."

## 18. Why Might Index Lag Fail to Reproduce?

Plausible reasons:

1. The Index Service updates rapidly.
2. Time between the insert response and query dispatch allowed the index to catch up.
3. The test cluster has little data and light load.
4. The query used a different access path than expected.
5. An earlier strong-consistency query advanced the index before another measurement.
6. Code accidentally read an old document or reused `run_id`.
7. The query contained a key predicate like `USE KEYS`.
8. Tests checked only row existence rather than checking the newly updated `generation`.

Correct response: record the outcome and inspect `EXPLAIN`, mutation tokens, elapsed times, and fixtures. **Never** inject disruptive load into a shared environment just to force a stale read.

## 19. Update Experiment: Seeing a Row Does Not Mean Seeing the New Value

Starting from an existing document:

1. Insert `generation=1`, `status=ACTIVE`, and wait for baseline index consistency.
2. Use KV `replace` or a conditional mutation to set `generation=2`.
3. Capture `MutationResult` from the **update**, not just the initial insert.
4. Use KV get to confirm `generation=2`.
5. Run all three query modes with **unchanged predicates** and project `generation`.
6. Compare values `1` vs. `2`, not merely `rowCount`.

Sample SDK update on the **test collection**:

```java
JsonObject updated = JsonObject.create()
    .put("tenant_id", tenantId)
    .put("run_id", runId)
    .put("status", "ACTIVE")
    .put("generation", 2)
    .put("payload", "update-trial");

Mono<?> update = collection.reactive()
    .replace(documentId, updated);
```

In real measurement code, **retain the `MutationResult` from `replace`** to build `MutationState`. Never discard the result into `Mono<Void>` if your goal is `AT_PLUS`. When concurrent writers exist, use CAS/`@Version`/conditional replace rather than overwriting blindly.

### 19.1. Watch Out for Query Plans and Projections

A covering index and a query with a document `Fetch` can observe versions differently depending on index/fetch timing. Record the actual index plan and `generation` value in your report. Never promise that `NOT_BOUNDED` will always return version 1 before version 2.

### 19.2. Do Not Change the Filter Predicate While Measuring Versions

If you change `status=ACTIVE` to `SUSPENDED`, a query `WHERE status='ACTIVE'` returning **0 rows** can be the exact right result once the index updates—not a lost document. Keep a stable predicate `tenant_id + run_id` and select `status`/`generation` for version checks; querying `ACTIVE` membership is a **separate** measurement.

## 20. Other Concepts That Must Not Be Confused with Scan Consistency

### 20.1. Durability — Where Was the Mutation Confirmed?

Durability answers **how many storage/replica copies acknowledged** the mutation per options and cluster support. Selecting stronger durability does not guarantee secondary indexes update before the KV mutation returns success.

| Question | Relevant Mechanism |
| --- | --- |
| At what durability level was the KV mutation acknowledged? | KV durability options. |
| Has SQL++ by attribute observed the mutation yet? | Query scan consistency and indexes. |
| Can another writer overwrite the document? | CAS / optimistic locking. |
| Do two documents commit or roll back together? | Transaction API. |
| Has the document expired? | TTL / expiration. |

To measure durability, run a **dedicated experiment** holding everything else constant. Never change durability and query consistency simultaneously and attribute latency differences solely to `REQUEST_PLUS`.

### 20.2. CAS — Concurrency Protection, Not Stronger Index Freshness

`@Version`/CAS detects when a writer modifies a document using a stale version. The CAS value from a KV mutation **is not an `AT_PLUS` mutation token**. Reliable KV read-after-write does not prevent two sequential updates from losing changes without CAS or conditional mutations.

### 20.3. Replica Reads — Do Not Use as the Baseline

`getAnyReplica`/`getAllReplicas` can return replica copies with different freshness than the active path. This exercise uses **standard KV get** to avoid mixing replica lag into results. To study replica consistency, document the exact API and isolate it in a separate test.

## 21. TTL and Expiration: Sources of Skew in Experiments

A document with a 1-second TTL may expire while `REQUEST_PLUS` waits on an index. Seeing an empty result then **does not prove** consistency failed: the document was no longer valid at query time.

Baseline rules:

- Omit TTL, or set an expiry long enough for tests, queries, and reporting to finish.
- Never run cleanup concurrently with read measurements.
- Never reuse IDs or run IDs.
- On updates, verify whether mutation options preserve or reset TTL in your SDK version.
- To simulate expiration, run a clearly labeled separate trial rather than mixing it into index-visibility results.

TTL, CAS, and consistency are **three independent dimensions**. An expired document, a lagging index entry, and a CAS conflict must each be classified differently.

## 22. Transactions: Query Consistency Does Not Create Atomicity

Suppose you must deduct 50 points from A, add 50 points to B, and write a ledger entry. Writing:

```java
Mono<Void> workflow = repository.save(accountA)
    .then(repository.save(accountB))
    .then();
```

is **not a transaction**. If A saves and B fails, A remains deducted. Running `REQUEST_PLUS` on a subsequent query neither rolls back A nor materializes the missing ledger entry.

When multi-document atomicity is required, use the **Couchbase SDK transaction API or Spring transaction infrastructure that genuinely supports your target resource** for your release. Inside a transaction callback, every operation must join the transaction attempt context; a plain `cluster.reactive().query(...)` does not automatically join an SDK transaction just by appearing in the same Java block.

### 22.1. Queries After Commit

Once a transaction commits, a SQL++ query **outside the transaction** over a secondary index still needs scan consistency matching display requirements. A query temporarily missing the ledger **does not prove the transaction rolled back**; check transaction outcome, KV ID, TTL, namespace, and query/index first.

### 22.2. Timeout at Commit Does Not Mean Abort

If a caller times out right at commit, the outcome is ambiguous. Use idempotency/ledgers and reconciliation rather than starting a brand-new transaction with a new command ID. Stronger scan consistency does not replace reconciliation.

## 23. Deadlines, Retries, and Cancellation in Experiments

`REQUEST_PLUS` and `AT_PLUS` can wait on indexes. During an index backlog, queries can time out and emit errors from the SDK or Reactor. That is **an experimental result to record**, not an excuse to coerce `rowCount` to `0`.

Example:

```java
Mono<Observation> timed = observe(
        cluster, tenantId, runId,
        "REQUEST_PLUS",
        queryOptions().scanConsistency(
            QueryScanConsistency.REQUEST_PLUS
        )
    )
    .timeout(java.time.Duration.ofSeconds(5));
```

`Mono.timeout` bounds waiting only at the Reactor boundary; configure matching SDK/Query Service timeout options per API version if you also need backend work bounded.

### 23.1. Never Infinitely Retry a Query Waiting on Indexes

Wrong:

```java
// Anti-pattern: index backlog can trigger a retry storm.
observe(cluster, tenantId, runId, "REQUEST_PLUS", options)
    .retry(100);
```

When retrying transient errors, enforce a **retry budget + backoff/jitter + overall deadline**, cap in-flight queries, and monitor the Query Service. Never blindly retry validation, syntax, permission, or missing-index errors with the same query.

### 23.2. Cancellation Is Only an Upstream Signal

When a user closes a browser tab or a test calls `thenCancel()`, Reactor cancels the subscription. However, the SDK/server may have already executed part of the query; for mutations, cancellation **does not guarantee rollback**. Never use `doFinally(CANCEL)` as proof nothing was written. In the lab, retain your ID list and inspect final KV state after errors.

### 23.3. Errors Are Not Empty Results

`Mono.empty()`/`Flux.empty()` signals completion with zero items. `onError` signals failure. Never write:

```java
// Wrong: disguising timeouts/permission/index errors as "document not found".
queryFlux.onErrorResume(error -> Flux.empty());
```

In reports, classify `NOT_FOUND`, `QUERY_ERROR`, `TIMEOUT`, `TOKEN_UNAVAILABLE`, and `NOT_RUN` distinctly.

## 24. Explaining Results and Verifying Indexes

When a trial shows KV get finds the document while `NOT_BOUNDED` SQL++ misses it, check in order:

1. **KV:** right document key, right namespace, right `run_id`/`status`/`generation`?
2. **SQL++:** statement and named parameters carry exact expected values?
3. **Index:** state is `ONLINE` and `EXPLAIN` uses the expected secondary index?
4. **TTL/race:** could the document have expired or been modified/deleted by another worker?
5. **Consistency:** did `REQUEST_PLUS`/`AT_PLUS` complete cleanly and see the mutation?
6. **Metrics:** do query latency, index scan/fetch counts, and SDK tracing align with the hypothesis?
7. **Timing:** when did each of the three queries execute, and did any strong-consistency query precede them?

If all conditions hold and strong-consistency queries observe the mutation that `NOT_BOUNDED` just missed, that evidence is **consistent with index lag** at query time. Still, never generalize a fixed constant like "Couchbase indexes always lag N ms."

### 24.1. Zero Rows Is Not Automatically an Error

With a nonexistent `runId` or mismatched `status`, `REQUEST_PLUS` legitimately returns 0 rows. Consistency modes do not alter predicates, tenant checks, JSON data, or field types.

### 24.2. Index Scan Cost Is Not Solely About Consistency

A SQL++ query with `LIMIT 1` can still burn CPU if predicates or indexes are poor. `REQUEST_PLUS` may wait on the index; once ready, the query can still scan and sort many candidates. Performance conclusions require both **index plans and query metrics**, not just returned row counts.

## 25. Extended Exercise: Two WebFlux HTTP Requests

A realistic application flow:

```text
POST /customers
    -> save succeeds
    -> returns customer ID

GET /customers?status=ACTIVE
    -> SQL++ query over secondary index
    -> displays list
```

Two HTTP requests do not share a single reactive subscription. If `repository.save` returns only the entity, the subsequent `GET` request **lacks a mutation token** to call `consistentWith(MutationState)`.

Options to weigh:

- Have the detail screen read by KV ID or render from the `POST` response.
- Accept `NOT_BOUNDED` for list views when brief eventual visibility is acceptable in UX.
- Use `REQUEST_PLUS` for lists that must reflect mutations up to query time, within acceptable deadline and latency budgets.
- Design a contract passing a verified/protected **consistency token** when the framework/API genuinely supports it—never let clients forge tokens from CAS or timestamps.
- For critical workflows, track job/result state and idempotency instead of relying on whether a subsequent list query sees a row immediately.

**Security:** Query consistency never replaces authentication/authorization. `tenantId` must come from a trusted security context and be bound into SQL++, never trusted from client claims.

## 26. Pagination and List Queries: Another Requirement

If a screen displays 20 `ACTIVE` customers, design a server-side ordered and bounded query:

```sql
SELECT META(d).id AS documentId,
       d.run_id AS runId,
       d.generation AS generation
FROM `training`.`consistency_lab`.`documents` AS d
WHERE d.tenant_id = $tenantId
  AND d.status = "ACTIVE"
ORDER BY d.run_id ASC
LIMIT 20;
```

For large datasets, consider keyset pagination instead of deep `OFFSET`; ensure deterministic sort keys with tie-breakers when non-unique and supporting indexes.

**Keep two axes separate:**

- Consistency controls how fresh the index must be for the query.
- Pagination/ordering controls which rows are returned, in what order, and at what scan/sort cost.

Reactor's `take(20)` does not replace SQL++ `LIMIT 20`, and `REQUEST_PLUS` does not create an immutable snapshot across HTTP pages. TTL, inserts, updates, and deletes between requests can still alter the list.

## 27. Cleanup Strictly by Lab-Created IDs

After recording results, clean up **only the exact IDs** created by your trials:

```java
import reactor.core.publisher.Flux;

Flux<Void> cleanup = Flux.fromIterable(createdIds)
    .concatMap(id ->
        collection.reactive()
            .remove(id)
            .then()
    );
```

This is a cleanup pipeline requiring a subscription owned by the test runner. `createdIds` is tracked by the lab after each insert; never use wildcards or wipe an entire collection just to "clean up quickly."

If a document already expired or was deleted, handle not-found errors under a **dedicated cleanup policy**; never apply broad `onErrorComplete()` to business mutations. Also never run cleanup before query trials finish, or read-after-write measurements lose validity.

### 27.1. What Never to Do

- Never wipe an entire shared bucket, scope, or collection.
- Never run `DELETE FROM collection` without a `WHERE` clause in a shared environment.
- Never delete while Query Service benchmarks are running.
- Never reuse IDs belonging to someone else's data.
- Never treat cleanup as rollback of a business transaction.

## 28. Practical Troubleshooting Matrix

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| KV get misses doc after insert | Wrong ID/namespace, replica read, TTL, failed write | Check mutation status, active KV get, ID, namespace. |
| `NOT_BOUNDED` sees every trial immediately | Fast index, gap between write and query | Accept valid observation; log plan/load; never force staleness. |
| `REQUEST_PLUS` times out | Index backlog, overloaded Query Service, tight deadline | Inspect Query/Index metrics and query timeout options. |
| `AT_PLUS` does not run | Missing mutation token from SDK | Check `mutationToken` and SDK/cluster support. |
| SQL++ returns 0 rows in all 3 modes | Wrong predicate, JSON type, index, TTL, or keyspace | Inspect KV JSON, named params, and `EXPLAIN`. |
| SQL++ returns multiple rows | Non-unique `run_id` or missing query filter | Inspect fixtures and bound params. |
| SQL++ returns old generation | Query/index/fetch timing or unconfirmed update | Check KV generation, mutation result, plan, and consistency. |
| `REQUEST_PLUS` empty after status change | Predicate excluded the updated document | Use a stable predicate and project `status`/`generation`. |
| `repository.findById` mapping fails | SDK JSON lacks Spring discriminator/converter | Keep direct SDK tests separate from repository-created fixtures. |
| CAS conflict | Concurrent writer modified the document | Reload and apply business conflict policy. |
| Query slow despite returning 1 row | Heavy index scan/fetch/sort or consistency wait | Inspect `EXPLAIN` and Query Service metrics. |
| Retries slow down the whole cluster | Retries pile up while waiting on indexes | Bound retries/admission and enforce deadlines. |

## 29. Practice Exercises with Answers

### Exercise A — KV Sees It, `NOT_BOUNDED` Does Not

An insert succeeded and KV get returned the expected JSON. A `NOT_BOUNDED` SQL++ query on `tenant_id/status/run_id` returned 0 rows. List at least four checks to perform.

**Answer:** Namespace/keyspace, named parameters, `ONLINE` index/`EXPLAIN`, TTL/races, and query consistency. If everything else checks out, try `REQUEST_PLUS`/`AT_PLUS` to test for index lag.

### Exercise B — `NOT_BOUNDED` Saw 20/20 Trials

Can you state "`NOT_BOUNDED` guarantees read-your-own-write"?

**Answer:** No. That is an **observation in your test environment**, not a guarantee of the mode.

### Exercise C — Source for `AT_PLUS`

`repository.save(entity)` returns the entity. Can you pass `@Version` as a mutation state?

**Answer:** No. CAS/version is distinct from a mutation token. You need an SDK operation returning `MutationResult`/token or a valid adapter API; otherwise `AT_PLUS` cannot run and must be reported clearly.

### Exercise D — Unavailable Token

An SDK mutation succeeds, yet `mutationToken()` is empty. Should you record `REQUEST_PLUS` results under the `AT_PLUS` label?

**Answer:** No. Mark `AT_PLUS` as `NOT_RUN`; fix configuration or API usage if you intend to test that mode.

### Exercise E — Generation Update

Before update the document has generation 1; afterward KV shows generation 2. SQL++ returns a row with generation 1. Has read-your-own-update succeeded?

**Answer:** No. Update tests must verify the **new value**, not merely row presence.

### Exercise F — Status Transition

Status changes `ACTIVE → SUSPENDED`. `WHERE status='ACTIVE'` under `REQUEST_PLUS` returns 0 rows. Does that prove consistency is broken?

**Answer:** No; that can be the exact correct result. Query with a stable predicate and project `status`/`generation`.

### Exercise G — KV Durability

Does stronger durability force secondary indexes to update automatically before the write returns success?

**Answer:** Not by default. Durability and Query Service index visibility are separate policies.

### Exercise H — Transactions

Do `Mono.when(saveA, saveB)` and a `REQUEST_PLUS` query guarantee A and B commit atomically?

**Answer:** No. Use an appropriate transaction API when all-or-nothing atomicity is needed; `REQUEST_PLUS` never rolls back writes.

### Exercise I — TTL

A test document has a 1-second TTL; a `REQUEST_PLUS` query waits and returns empty. Is concluding "index lag" valid?

**Answer:** No. The document may have expired; isolate expiration in a dedicated test.

### Exercise J — `REQUEST_PLUS` Latency

One `REQUEST_PLUS` trial runs faster than `NOT_BOUNDED`. Does that contradict its guarantee?

**Answer:** No. Latency has many sources of noise; `REQUEST_PLUS` may have to wait on indexes, yet need not be slower on **every individual measurement**.

### Exercise K — `USE KEYS`

A developer switches the query to `USE KEYS $id` so it "sees data immediately." Does the lab still test secondary-index consistency?

**Answer:** No; that switches to key-based access. Keep indexed attribute predicates and inspect the plan.

### Exercise L — Tenant Security

A client sends `tenantId=another-tenant`. Does using `REQUEST_PLUS` stop cross-tenant data exposure?

**Answer:** No. Consistency does not enforce authorization. Derive tenant from the security context and enforce ACLs.

### Exercise M — Retrying Slow Queries

During an index backlog, `REQUEST_PLUS` times out. Is retrying 100 times with zero backoff a good idea?

**Answer:** No. It causes a retry storm; optimize indexes/load, set deadlines, and use bounded retries by error type.

### Exercise N — Evaluating Experiments

All three modes run sequentially after one insert. Can latency differences be attributed solely to the consistency mode?

**Answer:** No. Timing and execution order also alter index state; run multiple independent trials and control variables.

### Exercise O — UX Decisions

Do a post-`POST` detail page and a status-filtered list page require identical consistency?

**Answer:** Not necessarily. The detail page can use the write response or KV get; the list page can accept `NOT_BOUNDED` or require `REQUEST_PLUS`/`AT_PLUS` depending on business needs.

## 30. Self-Assessment Rubric

| Criterion | Pass | Needs Work |
| --- | --- | --- |
| Environment | Isolated test namespace, `ONLINE` index | Touches production or unverified index |
| KV baseline | Ordered insert → KV get in one subscription | Two independent `subscribe()` calls |
| Query | SQL++ over indexed fields, bound params, `EXPLAIN` | Uses `USE KEYS` and calls it index lag |
| Modes | Clearly separates `NOT_BOUNDED`, `REQUEST_PLUS`, `AT_PLUS` | Mixes options/tokens or fakes `AT_PLUS` |
| Assertions | Strong modes see own write; `NOT_BOUNDED` flexible | Forces `NOT_BOUNDED` to always be stale |
| Updates | Verifies new `generation` and stable predicate | Only counts rows |
| Measurement | Records versions, latency, row count, errors, plan | Reports only PASS/FAIL |
| Correctness | Separates TTL, CAS, durability, transactions | Uses consistency instead of CAS/transactions |
| Safety | Bounded load, cleanup by ID | Disrupts indexes or runs broad deletes |
| Explanation | Distinguishes KV path from secondary-index SQL++ | Claims "Couchbase lost data" without proof |

## 31. Completion Checklist

- [ ] Uses a test namespace, never production.
- [ ] Index created and `ONLINE`; `EXPLAIN` inspected.
- [ ] Every trial uses a unique `run_id`/document ID.
- [ ] Insert succeeds and KV get sees the expected document.
- [ ] SQL++ `WHERE` filters indexed fields without `USE KEYS`.
- [ ] All modes share the same statement, named params, and dataset.
- [ ] `NOT_BOUNDED` is evaluated as observed, never forced stale.
- [ ] `REQUEST_PLUS` asserts visibility upon clean completion.
- [ ] `AT_PLUS` uses a real mutation token or reports `NOT_RUN` if absent.
- [ ] Update checks verify `generation`.
- [ ] Logs capture latency, `rowCount`, errors, versions, and index plans.
- [ ] Timeouts are never lumped into `rowCount=0`.
- [ ] Reactive services never call `subscribe()` or `block()`.
- [ ] TTL, CAS, durability, and transactions are clearly separated.
- [ ] Each endpoint has an explicit read-your-own-write policy.
- [ ] Retry budgets/deadlines exist without generating unbounded load.
- [ ] Cleanup removes strictly the lab-created IDs.
- [ ] Conclusions stay faithful to data rather than overpromising guarantees from lucky runs.

## 32. Key Takeaways

**Read-after-write in Couchbase depends on the read path.** Standard active-path KV get by ID, after a confirmed write without races or TTL expiration, sees the newly written state without waiting on secondary indexes. Attribute-based SQL++ queries depend on the Query Service and indexes: **`NOT_BOUNDED`** does not wait for a recent mutation, **`REQUEST_PLUS`** enforces index freshness up to the query timestamp, and **`consistentWith(MutationState)`/`AT_PLUS`** uses a mutation token to bind to a specific mutation.

A strong hands-on exercise **does not try to prove `NOT_BOUNDED` is always stale or `REQUEST_PLUS` is always slow**. Record **actual statements, index plans, run IDs, `generation`, mutation tokens, client/server latencies, and errors**. In **Spring Data Couchbase** applications, choose KV vs. SQL++ and scan consistency per business requirement while keeping **CAS, durability, TTL, transactions, idempotency, and tenant authorization** distinct. Compose publishers within one subscription and never turn accidental observations into guarantees neither the framework nor SDK provides.
