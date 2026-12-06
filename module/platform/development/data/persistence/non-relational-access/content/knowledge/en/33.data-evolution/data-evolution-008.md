# Comparing Results When Switching to Another Client or Access Library

## 1. Context and Objectives

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access NoSQL stores via drivers and libraries across **document (MongoDB)**, **key-value (Redis)**, **wide-column (Cassandra)**, and **graph (Neo4j)** models. When upgrading a driver, switching libraries, migrating from synchronous JDBC-like APIs to asynchronous ones, or introducing a mapping layer, the program may compile and connect cleanly yet stop returning results with the same meaning.

For instance, two libraries read order O-42. One reads the monetary amount as a `long` in minor currency units; the other maps it via `BigDecimal`. Both values can be business-equivalent despite differing Java types. Conversely, if the new library rounds money incorrectly, shifts timestamps to a different timezone, converts missing fields into empty strings, or returns the wrong tenant's data, a check that merely verifies a response arrived will miss the bug.

Other categories of divergence include:

- **Codecs/serializers:** BSON UUID, `Decimal128`, Redis bytes/JSON, CQL decimal/UDT, Neo4j value types.
- **Reading and pagination:** implicit ordering, page state, cursors/lazy results, batch sizes, and unconsumed results.
- **Consistency:** read preference, consistency levels, bookmarks, transactions, and replica state.
- **Writes:** upserts, unique constraints, conditional updates, affected-record counts, and retry behavior.
- **Errors:** timeouts, duplicate keys, version conflicts, and unknown commit outcomes mapped differently.
- **Operations:** connection pools, retries, threads, timeouts, and p99 latency shifting due to library defaults.

The goal in the **Data Evolution** chapter is establishing a **contract-based equivalence verification workflow** without requiring two outputs to be byte-for-byte identical. After this lesson, learners can define contracts, normalize values, build golden fixtures, run differential tests, execute shadow reads and canaries, produce discrepancy reports, and plan safe rollbacks.

## 2. Defining Equivalence by Contract

Two clients are considered equivalent for an operation when they produce **the same permissible observations** from identical data states and execution conditions. Observations cover not only returned objects, but also recorded side effects and errors.

| Aspect | Contract to Verify | Example Discrepancy |
| --- | --- | --- |
| Record set | Accurate IDs, tenant, and filter criteria | Missing `CANCELLED` orders |
| Business fields | Values, meaningful types, versions | Decimal loses fractional digits |
| Presence | Missing, `null`, `false`, and empty | Missing discount becomes 0 |
| Ordering | Stable sort order and tie-breaker when required | Page 2 repeats records from page 1 |
| Read consistency | Observes values matching chosen guarantee | Reads stale replica beyond contract |
| Writes | Accurate effect count and atomic conditions | Retry deducts inventory twice |
| Errors | Distinguishes not found, conflict, timeout | Timeout treated as not written |
| Resources | Closes cursors/sessions, bounds in-flight calls | Connection leaks after repeated queries |
| Performance | p95/p99, throughput, and errors within budget | Accurate reads, but p99 triples |

Distinguish three levels:

1. **Representational equivalence:** identical bytes or identical JSON/BSON shape. Useful when checking exact serialization, though prone to false positives from field order or numeric formatting.
2. **Business equivalence:** after normalization per defined rules, fields and relationships carry the same meaning.
3. **Operational equivalence:** invariants hold under concurrency, network faults, failovers, and large datasets; latency and resources remain acceptable.

Never declare a new client fully equivalent merely because a single-record smoke test passes.

### Sample Contract for an Order Service

| Operation ID | Business Outcome | Unchanging Invariants |
| --- | --- | --- |
| `order_find_by_id` | Single order by id/tenant or `NOT_FOUND` | No cross-tenant leaks; money and version accurate |
| `orders_list_by_status` | Paginated order list | Accurate filter; sort has tie-breaker |
| `catalog_cache_get` | Cached value or cache miss | Codec and TTL follow policy |
| `inventory_reserve` | Reserve stock if sufficient, keyed by `requestId` | Never negative, never deducts twice |
| `order_events_by_month` | Events within the monthly partition | Reads all pages; clustering order matches contract |
| `customer_orders_graph` | Nodes/relationships scoped to tenant | Accurate direction, endpoints, and properties |

Define the **comparison scope**. An endpoint may be permitted to return an unordered list, in which case comparing multisets of records suffices. However, if the API promises ordering by `createdAt` and `id`, exact ordering must be preserved.

## 3. Identifying the Change Surface and Baseline

A migration might upgrade the MongoDB Java Driver, swap Redis Lettuce for Jedis, change Cassandra Java Driver major lines, or move part of direct Neo4j Java Driver usage to Spring Data Neo4j. Each carries distinct risks. Document clearly:

- Versions of **JDK/JRE**, Spring or other frameworks, BOM/dependency graph, driver/client, server, protocol, and topology.
- Data encoding: BSON codecs, UUID representation, serializers, CQL codecs, Cypher mapping, key naming.
- Configurations: transactions, read/write concern, consistency level, timeouts, retries, pools, and node routing.
- Features actually used: cursors, aggregations, pipelines, LWT, Lua, conditional writes, graph traversals, change streams.
- Baselines for ops/sec, error rates, latency histograms, retries, and active resource consumption.

**Official vendor support and passing tests are two different things.** Check versions against the vendor's support matrix; passing tests only prove the scenarios executed under that exact configuration. Never infer server compatibility solely from major version numbers or a successful connection.

### Selecting Reproducible Golden Data

The **golden fixtures** set should be independent of both adapters' outputs and include representative synthetic data:

- Existing IDs, missing IDs, identical IDs across two tenants, soft-deleted records.
- `null`, missing fields, empty strings, boolean `false`, zero, Unicode, emojis, byte arrays.
- Decimals, boundary integers, microsecond/millisecond timestamps, UUIDs, and timezones.
- Nested documents, large arrays, Redis values encoded by the legacy serializer.
- Large Cassandra partitions, clustering keys, UDTs, multi-page results, TTLs/tombstones.
- Neo4j graphs with multi-directional relationships, high-degree nodes, paths/cycles, missing properties.
- Concurrency and error states: duplicate keys, version conflicts, timeouts, and failovers.

Using the old adapter's output as the sole expected baseline can accidentally preserve legacy bugs. Golden expected outputs must be approved against **business rules**, while explicitly categorizing intentional behavioral changes when switching libraries.

## 4. Always Compare the Same Data State

In production, two sequential reads can observe two different versions:

~~~text
Old adapter: reads order version = 7
                  |
               Writer commits version = 8
                  |
New adapter: reads order version = 8
                  |
              Different results
~~~

This can be a valid change between two reads, **not a mapping bug**. To avoid misdiagnosis:

1. In tests, use stable fixtures without concurrent writers.
2. When the datastore supports suitable snapshot/transaction reads, pick a consistent logical boundary.
3. For shadow reads on live data, compare results only when both carry **matching versions/checkpoints**.
4. When identical versions cannot be proven, classify as **INCONCLUSIVE** rather than `MATCH`/`MISMATCH`.
5. For Cassandra/Neo4j projections, compare against **consumed watermarks**, never comparing a freshly committed source against an unconverged projection.

Two libraries may read from different replicas due to read preference, consistency, or routing defaults. Record those settings before blaming the new client. If read-after-write is required, check the read/session guarantees supported by the target datastore.

## 5. Normalizing Values Without Masking Bugs

| Data Type | Representational Differences | Correct Comparison Approach |
| --- | --- | --- |
| Integer | `Int32`, `Int64`, CQL `bigint`, RESP integer | Compare by value and valid domain; detect overflows |
| Decimal | `Decimal128`/`BigDecimal`/decimal string | Convert by business scale or minor units; never cast to `double` |
| Timestamp | `Instant`, `Date`, epoch, timezone | Normalize to UTC and meaningful precision |
| UUID | Binary subtype, text UUID, byte order | Canonical UUID after verifying codec |
| Binary | Java `byte[]` | Compare with `Arrays.equals`; never identity equality |
| Field presence | Missing/`null`/`false`/empty | Distinguish unless contract equates them |
| Collections | Set, list, map, `ResultSet`/cursor | Sort only when order has no meaning |
| Graph | Internal IDs and graph entities | Compare business IDs, type/direction/endpoints/properties |
| TTL | Remaining time ticks down over time | Apply expiration policy and valid tolerance |

**Do not over-normalize.** Blindly trimming all strings, stripping `null` fields, casting all numbers to `double`, or sorting every list to make them match can hide real bugs. SKUs `ab-01` and `AB-01` are equivalent only if business policy defines them as case-insensitive. An item list with display order must be compared in exact order.

### Missing Differs from Explicit Null

A record lacking a `coupon` field can differ from one where `coupon` is present and `null`. In Cassandra, `UNSET` on write differs from writing `null`; in Redis, `nil` differs from an empty string; in MongoDB, a missing field differs from a `null` field in certain queries. You can model this in the domain as:

~~~text
FieldValue<T>:
    MISSING
    EXPLICIT_NULL
    VALUE(T)

OrderSnapshot:
    orderId
    status
    totalMinor
    version
    committedAt
    coupon: FieldValue<string>
    items: ordered_list<ItemSnapshot>
~~~

Merge `MISSING` and `EXPLICIT_NULL` only if the contract explicitly declares them equivalent. With `Decimal`, `BigDecimal.equals` distinguishes `1.0` from `1.00` due to scale; use `compareTo` if business cares only about numeric value, or `setScale` with `RoundingMode.UNNECESSARY`. Prefer storing and comparing monetary amounts in minor units or exact decimals.

### Comparing Full Results and Ordering

With MongoDB cursors, Cassandra paging, Redis reactive streams, and Neo4j `Result`, **a method return does not guarantee all results have been materialized**. If the new client consumes only the first page while the old client reads everything, they are not equivalent. For large sets, use chunked digests with canonicalization, stable ordering, and fixed chunk boundaries; count all elements, monitor mid-stream errors, and close resources.

## 6. Isolating Libraries Behind Adapters

~~~text
             Java business service
                     |
              Domain contract
                OrderReader
                     |
           +---------+---------+
           |                   |
           v                   v
     OldClientAdapter    NewClientAdapter
           |                   |
       Old driver           New driver
           |                   |
           +---------+---------+
                     |
                Datastore
                     |
                 Normalize
                     |
                  Compare
                     |
          Metrics / redacted report
~~~

Adapters should return stable **domain DTOs** instead of leaking `Document`, `Row`, Redis responses, or Neo4j `Node` objects into business logic. Both implementations share one **interface and contract test**, while keeping independent mapping paths to surface differences between the old and new libraries.

### Java 17+ Example for Comparing Domain Results

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class OrderComparison {
    public enum FieldKind {
        MISSING, EXPLICIT_NULL, VALUE
    }

    public record FieldValue<T>(FieldKind kind, T value) {
        public FieldValue {
            Objects.requireNonNull(kind);
            if (kind == FieldKind.VALUE && value == null) {
                throw new IllegalArgumentException("VALUE needs data");
            }
            if (kind != FieldKind.VALUE && value != null) {
                throw new IllegalArgumentException("Non-value must be null");
            }
        }

        public static <T> FieldValue<T> missing() {
            return new FieldValue<>(FieldKind.MISSING, null);
        }

        public static <T> FieldValue<T> explicitNull() {
            return new FieldValue<>(FieldKind.EXPLICIT_NULL, null);
        }

        public static <T> FieldValue<T> of(T value) {
            return new FieldValue<>(FieldKind.VALUE, value);
        }
    }

    public record Item(String sku, int quantity) {}

    public record OrderSnapshot(
        String orderId,
        String status,
        long totalMinor,
        String currency,
        long version,
        Instant committedAt,
        FieldValue<String> coupon,
        List<Item> items
    ) {
        public OrderSnapshot {
            items = List.copyOf(items);
        }
    }

    public record ReadResult(boolean found, OrderSnapshot value) {
        public ReadResult {
            if (found != (value != null)) {
                throw new IllegalArgumentException("Invalid result");
            }
        }
    }

    public interface OrderReader {
        ReadResult find(String orderId);
    }

    public static boolean equivalent(ReadResult baseline,
                                     ReadResult candidate) {
        return Objects.equals(baseline, candidate);
    }

    private OrderComparison() {}
}
~~~

The records use value equality after the adapters convert types per rules. The example assumes `totalMinor` is an integer in minor currency units and `items` is ordered. If rules differ, adjust the comparator to match the contract instead of blindly stringifying everything to JSON for comparison.

In an integration test using stable fixtures:

~~~java
// Both adapters implement the same OrderReader.
void compareReaders(OrderComparison.OrderReader oldReader,
                    OrderComparison.OrderReader newReader,
                    String fixtureOrderId) {
    var baseline = oldReader.find(fixtureOrderId);
    var candidate = newReader.find(fixtureOrderId);
    org.junit.jupiter.api.Assertions.assertEquals(baseline, candidate);
}
~~~

This test does not yet cover pagination, retries, or side effects; add dedicated tests for each group. If both adapters return the same bug, a differential test still passes, so always maintain independent golden expectations.

## 7. Shadow Reads Under Live Traffic

**Shadow reading** routes a fraction of real reads through the new adapter for comparison while the old adapter still determines the user-facing response:

~~~text
API request --> Old adapter --> Response to user
                    |
                    +-- sample (bounded)
                            |
                            v
                       New adapter
                            |
                      Normalize values
                            |
                    Compare if same version
                            |
                    Safe metric / report
~~~

Principles:

- Shadow only **side-effect-free reads**; never re-execute inventory deductions or order creations.
- Bound shadow traffic by concurrency, deadlines, queues, result sizes, and sampling rates. Never let it slow down primary responses.
- Evaluate comparisons only when snapshot/version parity is verified; ambiguous write races or replica lag must be **INCONCLUSIVE**.
- Read complete results per contract and close/cancel cursors and sessions; avoid resource leaks on the shadow path.
- Use feature flags / kill switches to disable shadow reads if load or error rates exceed thresholds.
- Never log raw queries, user IDs, BSON documents, Redis values, or stack traces containing sensitive data.

| Status | Meaning |
| --- | --- |
| `MATCH` | Normalized results are equivalent at the same comparison state |
| `MISMATCH` | Confirmed data discrepancy |
| `INCONCLUSIVE` | Insufficient boundary/snapshot match; possibly concurrent update |
| `SHADOW_ERROR` | New client errored or timed out |
| `SKIPPED` | Not sampled or exceeded quota |

Do not treat `MATCH / completed shadows` as system-wide equivalence if sampling skips hot keys, large payloads, or rare but critical operations.

## 8. Datastore-Specific Comparison Points

### 8.1. MongoDB: Driver, Spring Data, and BSON

When upgrading the MongoDB Java Driver or moving from the direct driver to Spring Data MongoDB, inspect:

| Group | Verification Areas |
| --- | --- |
| Identifiers | `ObjectId`, `String`, UUID representation, `_id` field mapping |
| Numbers & time | BSON `Int32`/`Int64`, `Decimal128`, `Date`, UTC, precision |
| Presence | Non-existent fields, `null`, defaults, collection mapping |
| Filters/aggregations | Field naming, enum serialization, collation, aggregation pipelines |
| Sort/pagination | Sort with tie-breakers, `skip`/`limit`, cursors, batch sizes |
| Writes | Upserts, `matchedCount`, `modifiedCount`, unique indexes, bulk results |
| Transactions | `ClientSession`, retryable writes, unknown commit, read/write concerns |
| Routing | Read preference, replica lag, causal sessions, pool lifecycle |

Example deterministic order-list query:

~~~javascript
db.orders.find({
  tenantId: "tenant-fixture",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: 1
}).limit(50);
~~~

Without an explicit sort or `ORDER BY`, MongoDB does not guarantee stable ordering across queries. When two libraries return the same set in different unspecified orders, refine the **test contract** before blaming the new driver. On mutating datasets, `skip`/`limit` can skip or duplicate records across pages; compare against a stable snapshot or use keyset pagination.

**BSON codecs** must be tested against legacy data. One library may map `Decimal128` to `BigDecimal`, while another maps through `Double` and corrupts amounts; UUID representations and serializers can also differ. Use golden tests with edge cases to expose these bugs. Even when read data matches, changed default read preferences and write concerns can alter behavior during slow replicas or failovers.

For write operations, inspect both **final document state** and returned metadata. `modifiedCount = 0` because no fields changed differs from a timeout with an uncertain commit; the new driver must not treat every non-1 result as an unconditional retry trigger.

### 8.2. Redis: Lettuce, Jedis, Spring Data Redis, and Codecs

Redis returns values over its wire protocol as bytes/keys. Each Java client can differ in serializers, connection handling, and response decoding. Common pitfalls:

- Keys encoded differently so the new client misses existing Redis keys.
- String/JSON/binary values decoded into different Java types; `nil` confused with empty strings.
- Spring Data Redis uses configured key/value serializers; changing serializers causes cache misses across all existing entries.
- RESP2/RESP3 and module commands can return differing response structures across supported versions.
- Pipelining, transactions, blocking commands, and async APIs have distinct callback/connection rules.
- Redis Cluster requires redirections, proper hash slots, and validation of multi-key commands.

| Operation | What to Compare | Required Conditions |
| --- | --- | --- |
| `GET`/`SET` | Bytes, decoded value, `nil`/empty | Identical expected serializer and encoding |
| `SET NX` | Whether command applied | Same key, contention, TTL, and retry behavior |
| `TTL` | Expiration follows policy | Account for measurement delay; do not demand identical remaining seconds |
| Pipeline | Response counts/values | No reordering or dropped elements |
| `SCAN` | Key set within range | No ordering assumptions; handle duplicates |
| Failover | Reconnect, write behavior per contract | No duplicated side effects |

**Redis `SCAN` does not provide a consistent snapshot on mutating sets and can return duplicate elements.** When comparing key sets, stabilize the test dataset appropriately, deduplicate results, and allow nondeterministic ordering. If Redis acts strictly as a cache, one client hitting stale data while the other misses and reads fresh source data is not proof of a codec bug; separate codec tests from cache-coherence tests.

### 8.3. Cassandra: CQL Driver, Paging, and Consistency

When changing Cassandra Java Driver versions or CQL access layers, watch for differences in `Session`/`CqlSession` APIs, codecs, `PreparedStatement`, `BoundStatement`, null/unset handling, `ResultSet`, and paging.

| Area | Primary Checks |
| --- | --- |
| Session | Long-lived `CqlSession` creation, local datacenter, auth/TLS |
| CQL types | `uuid`/`timeuuid`, `timestamp`, `decimal`, UDTs, tuples, collections |
| Bound values | Bind order, `null` vs. `unset` on `INSERT`/`UPDATE` |
| Paging | Full page traversal, paging state, result limits |
| Clustering | Order and partition-scoped `WHERE` clauses |
| Consistency | `LOCAL_QUORUM`/`ONE`, serial consistency, replica lag |
| LWT | `IF NOT EXISTS`, `IF version`, `wasApplied` |
| Fault behavior | Retries, speculative execution, timeouts, unknown commits |

Java Driver 4.x repository-method example (assuming `session`, `customerId`, `monthBucket`, and `collectNormalizedOrder` exist):

~~~java
PreparedStatement ps = session.prepare(
    "SELECT order_id, status, version " +
    "FROM orders_by_customer_month " +
    "WHERE customer_id = ? AND month_bucket = ?"
);

BoundStatement statement = ps.bind(customerId, monthBucket)
    .setPageSize(200);

ResultSet result = session.execute(statement);
for (Row row : result) {
    // Synchronous iterator fetches subsequent pages as needed.
    collectNormalizedOrder(row);
}
~~~

This is an integration snippet, not a standalone class. With `AsyncResultSet`, you must explicitly fetch and await **subsequent pages** using the async paging API. Both clients returning the exact first 200 rows while the new client fails to fetch later pages is still a severe mismatch.

When testing conditional writes, distinguish **`wasApplied = false`**, timeouts, and uncertain commit outcomes. Secondary indexes are not automatically unique constraints. Reading the same partition under different consistency levels or across unconverged replicas can yield differing results due to observed state; document both adapters' policies explicitly.

### 8.4. Neo4j: Direct Driver, Framework Repositories, and Graphs

Replacing the direct Neo4j Java Driver with repository/mapping layers can alter how nodes, relationships, entity fields, and transactions materialize. Inspect:

- Sets of **nodes**, labels, properties, and **relationships** with types, directions, and endpoints.
- Traversal paths and intermediate row counts; whether queries specify `ORDER BY`.
- Cypher parameter binding, schema constraints, and mapped field names.
- Driver, `Session`, managed transaction, bookmark, and routing usage.
- Lazy loading, relationship fetch depth, and full result consumption.

Example query using business identifiers and deterministic sorting:

~~~cypher
MATCH (o:Order {id: $orderId})-[r:PLACED_BY]->(c:Customer)
RETURN o.id AS orderId,
       type(r) AS relationshipType,
       c.id AS customerId
ORDER BY customerId;
~~~

Do not compare two graphs using **internal node/relationship IDs**, as they are not stable business keys across topology changes, restores, or imports. Two graphs with identical node counts where relationships link the wrong customers are a critical mismatch to catch. Managed transactions can retry callbacks on transient errors; any external side effects inside callbacks must be controlled.

## 9. Avoid Running Write Operations Twice Against Production Data

Shadow reads are safe when side-effect-free. However, running both old and new adapters to **execute the same write against the same live data** is dangerous:

~~~text
Initial: available = 10

Old adapter: decrement stock by 1 -> available = 9
New adapter: decrement stock by 1 -> available = 8

Effect executed twice, even though both calls succeeded.
~~~

For writes, choose one of these approaches:

1. **Two independent fixture sets:** old and new execute identical operation sequences against two equivalent datasets; compare final states, errors, and invariants.
2. **Test-data replay:** replay synthetic or sanitized requests in an isolated environment with recorded ordering and dependencies.
3. **Single-path write canary:** each request selects **exactly one adapter as primary**, never sending both to the same authoritative store.
4. **Post-commit reconciliation:** re-read state reliably and assert post-conditions.
5. **Derived projections:** if replaying into another datastore, use events/outbox, idempotency, and reconciliation; never assume cross-store atomic transactions.

### Mandatory Write Test Cases

| Test Case | Requirement |
| --- | --- |
| Duplicate key | Only one record exists per business key |
| Version conflict | Updates only when expected version still matches |
| Retry `requestId` | Repeated requests never double effects |
| Post-commit timeout | Never assume write did not occur |
| Transaction failure | Final state respects promised atomicity |
| Failover | Retries/routing cause no duplicate or silently lost writes |

When a write outcome is **unknown** due to a lost ACK, distinguish it from a conflict caused by pre-existing data. A new driver may change exception types or retry automatically; adapters must map errors by **business semantics** using error codes, state, and explicit policies rather than string-matching exception messages.

## 10. Layered Verification Test Suite

### 10.1. Contract Tests

Run the exact same test suite against both implementations of `OrderReader` or the relevant interface. Example for order listing:

| Test | Input | Pass Condition |
| --- | --- | --- |
| Tenant filter | tenant A, status `PAID` | Never returns tenant B orders |
| Sort | Multiple records with identical `createdAt` | Uses a stable tie-breaker |
| Pagination | Three pages of 20 items | No missing or repeated records on static fixture |
| Missing/null | Documents missing `coupon` | Preserves defined `FieldState` |
| Large result | Thousands of rows/items | Reads completely without unbounded buffering |
| Timeout | Server slower than budget | Returns accurate error status, closes resources |
| Read after write | Write then read back | Matches defined consistency level |

### 10.2. Differential Tests

Using the same fixture or snapshot boundary, run both adapters and compare normalized results.

| Difference Class | Indicator | Severity / Handling |
| --- | --- | --- |
| `RECORD_MISSING` | New adapter omits valid record | Severe |
| `EXTRA_RECORD` | Returns extra record outside filter | Severe |
| `FIELD_VALUE` | Wrong money, status, UUID, version | Severe for critical fields |
| `FIELD_PRESENCE` | Missing turns into `null` | Per contract; potentially severe |
| `ORDERING` | List order differs | Failure when contract requires sort |
| `PAGINATION` | Skips or duplicates across pages | Severe |
| `ERROR_CATEGORY` | Timeout mapped to not-found/conflict | Severe |
| `TEMPORAL_STATE` | Two reads observe different versions | `INCONCLUSIVE`; requires shared boundary |
| `PERFORMANCE` | p99, RAM, or pool fails budget | Blocks cutover per SLO |

Every mismatch must record operation, difference class, dataset scope, runtime versions, and access-controlled evidence. Never send raw documents, query parameters, or PII to centralized logs.

### 10.3. Concurrency and Failure Tests

Run against target datastores and topologies:

- Two writers mutating the same key or partition; exercise uniqueness and optimistic locking.
- Client loses response after server commits, then retries with the same `requestId`.
- MongoDB primary step-down; Redis Sentinel/Cluster failover; Cassandra node timeout; Neo4j writer change.
- Reactive cancellation, driver timeouts, pool exhaustion, and resource release.
- Old-write/new-read and new-write/old-read across all still-supported data formats.

Mocks verify mapping logic, but cannot prove atomicity, wire protocol, failover, or concurrency of real datastores.

## 11. Metrics and Discrepancy Reporting

Required metric groups:

| Metric | Bounded Labels | Meaning |
| --- | --- | --- |
| `comparison_total` | `operation`, `comparison_class` | Counts `MATCH`/`MISMATCH`/`INCONCLUSIVE` |
| `shadow_error_total` | `operation`, `error_category` | Candidate-specific errors |
| `shadow_skipped_total` | `operation`, `skip_reason` | Measures uncovered traffic |
| `client_latency` | `operation`, `adapter`, `outcome` | p50/p95/p99 and regressions |
| `pool_wait` | `datastore`, `adapter` | Pool saturation and added latency |
| `retry_total` | `operation`, `adapter`, `category` | Surfaces retry-behavior shifts |
| `invariant_violation_total` | `invariant`, `datastore` | Correctness failures |

Never use `userId`, email, Redis keys, or raw queries as metric labels; label cardinality must remain finite. Log only operation codes, mismatch classes, timings, and random trace IDs free of user data.

Example safe log event:

~~~json
{
  "event": "data_access_comparison",
  "operation": "order_find_by_id",
  "old_adapter": "baseline",
  "new_adapter": "candidate",
  "comparison": "MISMATCH",
  "difference_class": "FIELD_VALUE",
  "field_group": "order_amount",
  "sampled": true
}
~~~

Never log old/new values of `order_amount`, as that may expose customer data. If investigating a specific discrepancy, use a separate access-controlled, audited evidence store.

### Reproducible Test-Run Report

~~~yaml
comparison_run:
  run_id: migration-run-example
  service: DATA_PERSISTENCE_NON_RELATIONAL_ACCESS
  operation: order_find_by_id
  old_adapter: baseline
  new_adapter: candidate
  java_runtime: pinned-test-runtime
  server_topology: replica-set
  data_fixture: golden-orders-v3
  samples_attempted: 2000
  match: 1988
  mismatch: 4
  inconclusive: 5
  shadow_error: 3
  mandatory_invariants_pass: false
  result: FAIL
~~~

These numbers are hypothetical; **1,988 + 4 + 5 + 3 = 2,000**. Even a handful of monetary mismatches warrants `FAIL` despite a high overall `MATCH` ratio. In practice, add build hashes, versions, schemas, workloads, timestamps, CI run IDs, sampling policies, and sanitized evidence.

### Cutover Gate Criteria

- Zero unexplained mismatches on mandatory invariants such as money, tenant isolation, idempotency, and transaction state.
- Endpoints allowing unordered or stale results have **explicit equivalence rules and lag bounds**.
- Zero duplicate effects across retries, timeouts, and failovers in mandatory tests.
- p95/p99, throughput, CPU, memory, pool wait, and error rates stay within target-workload budgets.
- Sufficient coverage of infrequent but high-risk operations; `SHADOW_ERROR`, `SKIPPED`, and `INCONCLUSIVE` tracked separately.

Never use a generic threshold like 99% `MATCH` to wave through mismatches that corrupt financial data.

## 12. Controlled Migration Roadmap

1. **Lock baseline:** interfaces, contracts, golden fixtures, current build, and configuration.
2. **Build new adapter:** same domain API, pinned driver/serializer versions, documented configuration.
3. **Run integration + differential tests:** verify static data, transactions, consistency, error mapping, and topology.
4. **Bounded shadow reads:** old adapter stays primary while candidate shadows for comparison; analyze mismatches per operation.
5. **Canary:** route one cohort to the new adapter as primary; each write goes through only one adapter.
6. **Ramp:** expand traffic share in targeted increments while tracking invariants, error rates, pools, and p99.
7. **Cutover and observation window:** retire the old adapter only after data and rollback readiness are proven.

~~~text
Baseline
    |
Golden / contract / integration tests
    |
Shadow read (old is primary)
    |
Canary (new primary for selected cohort)
    |
Ramp: 5% -> 25% -> 50% -> 100%   [illustrative percentages]
    |
Verify correctness, durability, performance
    |
Retire old adapter after observation window
~~~

Each stage needs **stop criteria**, an owner, feature flags, and rapid shutoff capability on failure. Shadow reads must never push database load over budget.

### 12.1. Code Rollback May Not Roll Back Data

A new library may write a different schema or format—such as a different BSON UUID subtype, changed Redis JSON structure, new CQL UDT, or renamed Neo4j property. If the old version cannot read what the new version wrote, redeploying the old JAR alone is insufficient.

Before live write canary, verify:

- **Old write -> New read:** new client reads legacy data.
- **New write -> Old read:** old client reads newly written data during the rollback window.
- **Mixed deployment:** both service versions read/write concurrently per contract.
- **Migration/backfill:** if format changes, schema versioning and lossless migration paths exist.

When backward compatibility cannot be preserved, adopt phased rollouts like expand/contract and explicitly publish the point of no rollback. Never ramp traffic further if a critical invariant fails, retries duplicate effects, or performance breaches agreed SLOs.

## 13. Capstone Lab

Suppose a Java ordering service migrates its MongoDB repository from direct driver calls to a new mapping layer, switches Redis cache clients, upgrades its Cassandra driver, and restructures Neo4j queries.

### Task 1 — Define Contracts

Specify five operations: **order_find_by_id**, **orders_list_by_status**, **catalog_cache_get**, **order_events_by_month**, and **customer_orders_graph**. For each operation, document inputs, return types, required fields, missing/null semantics, ordering, consistency, errors, and deadlines.

### Task 2 — Prepare Golden Data

Create at least 100 stratified records per read family, including empty values, nulls, Unicode, UUIDs, large monetary amounts, multi-page sets, Redis byte payloads, and multi-directional graph relationships. Derive expected outputs from business rules, not blindly by copying old adapter outputs.

### Task 3 — Implement Two Adapters and Compare

Both adapters return domain DTOs matching the same contract. Exercise:

| Scenario | Expectation |
| --- | --- |
| MongoDB `Decimal128` -> domain money | Zero precision loss |
| Absent vs. `null` coupon | Matches defined `FieldValue` |
| Redis `GET` `nil` vs. empty string | No ambiguity |
| Multi-page Cassandra results | Complete records in valid order |
| Wrong-direction Neo4j relation | `MISMATCH` detected |
| Two records with identical timestamp | Sort uses tie-breaker |
| New client timeout | `SHADOW_ERROR`, not `NOT_FOUND` |

### Task 4 — Test Concurrent Updates

Have a writer advance an order from version 7 to 8 between two reads. Confirm the comparator does not falsely flag a mapping bug when adapters read different versions; classify as `INCONCLUSIVE` or read from the same snapshot. Then test two writers racing on the same `requestId` in an isolated environment.

### Task 5 — Shadow and Canary

In an authorized environment, shadow 1% of **read-only** operations under bounded concurrency, queues, and deadlines. Count `MATCH`/`MISMATCH`/`INCONCLUSIVE`/`SHADOW_ERROR`/`SKIPPED` separately. Once criteria pass, canary 5% of requests through the new adapter without dual-writing the same source. Percentages illustrate coordination mechanics.

### Task 6 — Test Rollback and Produce Report

Write test data with the new adapter, read with the old adapter, and vice versa. Simulate a failed canary, revert the feature flag to the old adapter, and verify data plus read/write health. Produce a report covering versions, test runs, discrepancies, latencies, invariants, rollback results, and remaining risks.

### Acceptance Criteria

| Item | Pass Condition |
| --- | --- |
| Contract | Inputs, outputs, missing/null, sorting, and error semantics are clear |
| Data mapping | Zero errors in money, timestamps, UUIDs, bytes, and graph relations |
| Differential tests | Zero unexplained mismatches on critical invariants |
| Concurrency | Version skew is not misattributed as an adapter bug |
| Writes | Zero dual side effects; retries and conditional writes behave properly |
| Observability | Full metrics; logs leak no sensitive data |
| Performance | Tail latency, timeouts, pools, and RAM stay within budget |
| Rollback | New and old data handled cleanly across rollout states |
| Evidence | `PASS`/`FAIL`/`INCONCLUSIVE`/`NOT_RUN` clearly distinguished and traceable |

## 14. Common Mistakes

**Literal JSON string comparison:** differing field order or decimal scale causes false positives, while type errors or lost precision can be masked when stringified.

**Over-normalizing:** blindly trimming, lowercasing, dropping nulls, and sorting every collection strips real semantics.

**Comparing live mutating sources without versions/checkpoints:** two reads may reflect two different points in time.

**Reading only the first page:** misses errors on later rows/pages or cursor/stream exhaustion failures.

**Testing only cache hits:** misses key-serializer mismatches, cache misses, TTLs, stale entries, and fallback bugs.

**Treating old adapter output as absolute truth:** existing bugs in the old adapter get baked into expectations.

**Shadow-writing twice to live data:** causes double charges, double inventory decrements, or duplicate events.

**Conflating timeouts with conflicts/not-found:** a post-commit timeout may have succeeded; unguarded retries cause bugs.

**Ignoring consistency, codecs, and default configs:** divergent outputs may stem from changed defaults.

**Checking correctness without measuring performance:** cursor leaks, pool exhaustion, and p99 regressions are genuine migration failures.

**Reverting to old JARs without checking new data:** if new schemas/serializers are incompatible, rollback fails.

**Dumping raw diffs into shared logs:** exposes customer IDs, tokens, documents, and payment details.

## 15. Self-Check Questions

1. Why are two BSON documents with identical business values but different field order not necessarily a bug?
2. When are `1.0` and `1.00` considered equivalent? Why avoid `double` for monetary comparisons?
3. What can go wrong when using only the old adapter's output as golden expected values?
4. Sequential reads observe version 7 and version 8. What evidence is required before blaming the new driver?
5. How must Redis `SET NX` and TTLs be tested separately when migrating between two Java libraries?
6. Why can a Cassandra driver reading only the first page appear to succeed while silently missing data?
7. When comparing Neo4j graphs, why are internal element IDs unsuitable as durable business keys?
8. Why must shadow reads be bounded and isolated from primary responses?
9. Can a 0.01% monetary mismatch block a rollout? Why?
10. Why is executing the same write command via both old and new adapters against one database not a safe differential test?
11. When must both old-write/new-read and new-write/old-read be tested?
12. If data correctness passes but p99 triples and connection pools saturate, should the migration ship?

## 16. Takeaways to Apply

Switching a NoSQL client or library changes the **data access contract**: data types, null/missing handling, ordering, pagination, read consistency, errors, transactions, and write effects. Verify equivalence using **independent golden fixtures, contract tests, differential tests, bounded shadow reads, and canaries**, with evidence per discrepancy class.

Across MongoDB, Redis, Cassandra, and Neo4j, isolate whether a difference stems from **mapping/codecs**, **read timing**, **library behavior**, **consistency/routing**, or a **real business bug** before acting. A migration is complete only when data stays accurate, performance hits targets, retries/failovers are verified, and rollback does not corrupt written data.
