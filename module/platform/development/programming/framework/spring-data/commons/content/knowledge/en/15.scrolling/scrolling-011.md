# Evaluating Scrolling vs. Offset Pagination on Large Datasets

An admin screen needing to jump to page 5 and a job needing to read all one million records may share the same repository, yet they have very different access requirements. A mechanism suited for a screen is not necessarily suited for a job running for hours.

In Spring Data Commons, `Pageable`, `Page`, `Slice`, `ScrollPosition`, and `Window` provide abstractions for describing these access patterns. Commons defines the contract; the specific Spring Data module translates that contract into queries for the data store. Therefore, performance evaluation must start from usage needs, position type, and actual queries, rather than looking solely at return type names.

After this lesson, you will be able to:

- Distinguish offset pagination, offset scrolling, and keyset scrolling.
- Explain why the cost of reading a deep page can rise sharply even when page size stays constant.
- Design a fair comparison across reading approaches.
- Evaluate latency, total work, memory, and consistency together.
- Choose repository contracts suited for UIs, data export tasks, and batch processing.

## 1. Identify the options being compared accurately

### 1.1. Offset pagination

With a 0-based page number and page size `k`, the starting position is usually expressed as:

```text
offset = pageNumber × k
```

For example, page 900 with size 1,000 corresponds to offset 900,000. The application requests a slice of the filtered and sorted result set.

In a relational store, illustrative SQL might be:

```sql
SELECT id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at ASC, id ASC
LIMIT :batchSize OFFSET :offset;
```

Limit syntax and execution depend on the database system. The key point is that the system must locate the slice after skipping a count of elements; a suitable index does not necessarily turn skipping hundreds of thousands of elements into a constant-cost operation.

### 1.2. Offset scrolling

Offset scrolling continues using an `OffsetScrollPosition` and receives `Window` instances. It is convenient for sequential read loops, yet the continuation position still relies on the count of preceding elements.

Changing the return type from `Page<T>` to `Window<T>` can remove the need for total record count. If an offset position is still used, the cost of locating deep positions does not disappear on its own.

### 1.3. Keyset scrolling

Keyset scrolling continues from key values at an already-read boundary. With ordering:

```text
createdAt ASC, id ASC
```

and boundary `(lastCreatedAt, lastId)`, the forward continuation condition has the form:

```text
createdAt > lastCreatedAt
OR (createdAt = lastCreatedAt AND id > lastId)
```

Illustrative SQL:

```sql
SELECT id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = :tenantId
  AND status = :status
  AND (
       created_at > :lastCreatedAt
       OR (created_at = :lastCreatedAt AND id > :lastId)
  )
ORDER BY created_at ASC, id ASC
LIMIT :batchSize;
```

The keyset describes a boundary along the query ordering. It is not a page number, not an offset, and not solely an id if the ordering requires multiple properties.

### 1.4. Abstractions solve different needs

| Contract | Result metadata | Typical continuation | What to evaluate |
|---|---|---|---|
| `Page<T>` with `Pageable` | Content, pagination info, and totals | Page number or offset | May issue a count query, plus deep-read cost |
| `Slice<T>` with `Pageable` | Content and whether a next slice exists | Next Pageable | Avoids total count requirement, yet usually still offset-based |
| `Window<T>` with offset position | Content, `hasNext`, continuation position | Offset provided by window | Sequential scrolling contract, still carries offset characteristics |
| `Window<T>` with keyset position | Content, `hasNext`, key-bearing position | Keyset provided by window | Requires suitable order, extractable keys, and module support |

`Page` is not forced to run a separate count query on every single call: the infrastructure can infer totals in certain cases. Conversely, switching to `Slice` does not guarantee fast queries if fetching the main data slice remains expensive.

Do not equate `Window` with keyset. To evaluate accurately, state both the input position type and the module's query mechanism.

## 2. Why can deep offset reading be expensive?

### 2.1. Small response size does not mean small amount of work

A query returning 1,000 rows at offset 900,000 may have to pass through roughly 901,000 qualifying items to locate and return the requested slice. The row count the application receives reflects output only, not the number of index entries or store records examined.

Actual work also depends on:

- Selectivity of filter conditions.
- Indexes and how indexes align with the requested order.
- Cost of fetching full records after finding keys.
- Additional sorting, working memory, and potential disk spill.
- Joins, calculations, entity mapping, and loading related associations.
- Caching, partitioning, sharding, or distributed processing of the data store.

Therefore, saying "offset 900,000 always reads exactly 901,000 physical rows" is too strong. It is an explanatory model for a common cost pattern, not a guaranteed execution plan.

### 2.2. Reading all data repeats the skipping cost

Suppose there are `N` records, fetching `k` records each time with `N = p × k`. The offsets when reading all are:

```text
0, k, 2k, ..., (p - 1)k
```

In a model where each pass must walk through the skipped portion, total items traversed is approximately:

```text
k × (1 + 2 + ... + p)
= k × p × (p + 1) / 2
```

With one million records, fetching 1,000 records per pass:

```text
p = 1,000 reads
Total work in model = 500,500,000 item traversals
```

This number illustrates the repetitive nature of the work, not a benchmark result, physical I/O count, or rows always loaded into the application.

Keyset with an appropriate index can seek to the boundary and read the next slice, keeping total data scanned closer to the volume of results to process. However, every query still incurs lookup, filtering, data transfer, and mapping costs; do not claim every keyset query always has constant complexity or latency.

### 2.3. Three positions must be measured separately

| Test position | Illustrative offset | Items traversed in simple model to return 1,000 rows |
|---|---:|---:|
| Beginning of dataset | 0 | 1,000 |
| Middle of dataset | 500,000 | 501,000 |
| End of dataset | 999,000 | 1,000,000 |

Measuring only the first page often hides offset issues. Conversely, measuring only one very deep page does not capture the cost of an entire read session or the convenience when users need to jump pages.

## 3. Conditions for keyset to have a chance of performing well

### 3.1. Ordering must be fully deterministic

If multiple orders share the same `createdAt`, sorting by timestamp alone is insufficient to define a unique boundary. Add a tie-breaker key, such as `id`:

```text
createdAt ASC, id ASC
```

The keyset must contain the components the module needs to reconstruct the boundary. Modules supporting keyset may append identifiers to complete the ordering; declaring ordering explicitly helps readers and index designers understand the contract in use.

Do not treat gaps in ids as errors. Keyset compares values in order and does not require contiguous ids.

### 3.2. Key values must be usable in comparisons

When designing keyset scrolling through a repository, use non-null sort properties and verify module-specific requirements. Nulls have different sorting and comparison rules across stores, so continuation conditions cannot be derived merely with ordinary `>` or `<` operators.

Keys must also preserve exact types and precision. Rounding timestamps when storing cursors can alter boundaries; converting large integers to numeric types that lose precision can also corrupt results.

### 3.3. Projections must supply the required keys

A projection containing only `totalAmount` is insufficient to construct a position for ordering `createdAt, id`. Properties to extract must appear in the result per the module's mapping mechanism.

You can use an internal projection containing keys and fields needed for processing, then map to a public DTO. Measure the cost of the actual approach, because returning large entities versus small projections can create a larger difference than the continuation mechanism alone.

### 3.4. Indexes must serve both filter scope and ordering

For a query filtering by tenant and status and sorting by timestamp and id, a candidate index in a relational store is:

```sql
CREATE INDEX idx_purchase_order_scroll
ON purchase_order (tenant_id, status, created_at, id);
```

This is a candidate to evaluate, not an optimal recipe for every schema. Data distribution, range predicates, sort directions, collation, joins, and other queries can change the right choice.

Check execution plans for both the initial call and continuation calls. A logically valid `OR` expression does not guarantee the optimizer picks the best access path.

### 3.5. Support belongs to the data store module

Spring Data Commons defines `KeysetScrollPosition` and `Window`; it does not provide a single query algorithm applied verbatim to every store.

Before choosing a solution, verify in the project's module and version:

- Is scrolling supported on the repository type in use?
- Do derived queries, declared queries, and custom repositories have the same support?
- Can the current sort, projection, and mapping extract the keys?
- Does the infrastructure use a keyset predicate, a store-specific cursor, or another mechanism?

Do not assume a custom-declared method returning `Window<T>` is enough for the framework to execute properly for every query type.

## 4. Repository example: same dataset, two access contracts

The example below is set in Spring Data JPA, assuming the module and version in use support scrolling for the derived query below. Domain `PurchaseOrder` is already mapped and repository scanning is configured.

Properties used in the example:

| Property | Java type | Role |
|---|---|---|
| `id` | `Long` | Unique identifier, non-null |
| `tenantId` | `String` | Tenant scope |
| `status` | `String` | Business filter |
| `createdAt` | `Instant` | Non-null sort key; kept stable by the application during read session |
| `totalAmount` | `BigDecimal` | Data to process |

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByTenantIdAndStatus(
        String tenantId,
        String status,
        Pageable pageable
    );

    Window<PurchaseOrder>
    findFirst200ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
        String tenantId,
        String status,
        ScrollPosition position
    );
}
```

`JpaRepository` belongs to the JPA module; `Page`, `Pageable`, `ScrollPosition`, and `Window` are shared abstractions. This example illustrates how a concrete module implements those abstractions, without claiming every repository of every store supports an identical signature.

### 4.1. Offset pagination for a specific page

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("createdAt"),
    Sort.Order.asc("id")
);

Page<PurchaseOrder> page = repository.findByTenantIdAndStatus(
    tenantId,
    status,
    PageRequest.of(4, 200, sort)
);
```

This is page number 4 with zero-based indexing, corresponding to the 5th page displayed to users. This call fits when the UI needs access by page number and total metadata.

### 4.2. Sequential reading with keyset

```java
import java.util.function.Consumer;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

public final class OrderScanner {
    private final OrderRepository repository;

    public OrderScanner(OrderRepository repository) {
        this.repository = repository;
    }

    public void scan(
            String tenantId,
            String status,
            Consumer<PurchaseOrder> process) {

        ScrollPosition position = ScrollPosition.keyset();

        while (true) {
            Window<PurchaseOrder> window = repository
                .findFirst200ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                    tenantId,
                    status,
                    position
                );

            if (window.isEmpty()) {
                break;
            }

            for (PurchaseOrder order : window) {
                process.accept(order);
            }

            if (!window.hasNext()) {
                break;
            }

            position = window.positionAt(window.size() - 1);
        }
    }
}
```

The loop obtains the position at the last processed element, keeping tenant, status, and sort unchanged. Position is an exclusive boundary: the continuation does not restart from that element itself under the corresponding scroll contract.

Check emptiness before calling `positionAt`. Do not use an index equal to `window.size()`, and do not infer `hasNext` solely because element count equals the limit size.

The example does not yet define transactions, checkpoints, or error recovery. Those mechanisms belong to job design and must be added according to business requirements.

### 4.3. Comparing offset scrolling in a supporting module

When the same `Window` method supports both position types, you can start a separate session with:

```java
ScrollPosition position = ScrollPosition.offset();
```

Then continue with the window's position within that same session. Do not switch back and forth between keyset and offset mid-read session.

Initial offset position and a specific offset have different meanings: use the initial factory to start from the beginning, avoiding manually assigning an offset and accidentally skipping the boundary element. When continuing, prefer the position created by `Window`.

Comparing `Window + offset` against `Window + keyset` helps separate the impact of the continuation mechanism from the impact of count queries in `Page`.

## 5. Designing a fair benchmark

### 5.1. Ask the measurement question before running

The three questions below require three different measurements:

1. How long does it take a user to open the first page or a specific page?
2. What is the latency of a continuation fetch deep inside the dataset?
3. How much total time and resources are needed to read the entire dataset?

Keyset has a natural advantage for sequential continuation once a cursor is already in hand. If the user only provides page number 900 without a cursor, the application must find the boundary another way or walk through prior windows. Do not pre-acquire a cursor for free and conclude keyset also supports random page jumping at the same cost.

### 5.2. Hold key factors equivalent

| Factor | How to keep equivalent |
|---|---|
| Data | Same dataset, sort value distribution, and qualifying record count |
| Scope | Same tenant, status, and business filters |
| Ordering | Same properties, sort directions, and tie-breaker keys |
| Output | Same entity or same projection, same loaded fields |
| Size | Same per-fetch limit |
| Infrastructure | Same indexes, connection configuration, and resources |
| Processing | Same business work, or isolate data-retrieval time |
| Concurrency | Same session count and same background load |
| Cache | Distinguish warm-cache scenarios from lightly cached data |

If one side returns an entity with many associations while the other returns three fields, measured results reflect loading strategy as well. If one side runs a count query while the other does not, report count cost separately.

### 5.3. Partition test groups

A practical plan may include:

- Small data to confirm behavior at ordinary scale.
- Large data, large enough to expose deep-read costs.
- Many records sharing the primary sort value, to test tie-breaker keys.
- A tenant with little data and a tenant with very large data.
- High-selectivity filters and low-selectivity filters.
- Static data to compare baseline performance.
- Data with inserts, updates, and deletes to evaluate behavior under write load.

Measure multiple times, define a warm-up phase, and document sampling methodology. Do not use a single invocation to draw conclusions about tail latency or concurrency capacity.

### 5.4. Separate cost components

```text
Response time of one fetch
  = waiting for resource/connection
  + executing content query
  + count query if any
  + data transfer
  + result mapping
  + additional application processing
```

Total time to read everything also includes all fetches and work between fetches. If per-row processing calls a slow service, the benefit of reducing query time may be small in end-to-end latency yet still significant for database load.

Recording both retrieval time and total task time helps explain those results.

## 6. Metrics to collect

### 6.1. Latency and throughput

- Per-fetch latency at the beginning, middle, and end of the dataset.
- Median, p95, p99 of equivalent measurement groups.
- Total time to read all data.
- Records successfully processed per second.
- Number of content queries, count queries, and secondary queries.

Do not mix latencies of the first page with very deep pages and report only a single average. A latency curve by position usually reveals offset behavior much more clearly.

### 6.2. Data store work

Depending on what is observable in the system, monitor:

- Rows or index entries examined relative to results returned.
- CPU, read counts, cache hits, and I/O wait time.
- Extra sorting, sort memory, and disk spill volume.
- Query plans and plan changes across parameter values.
- Billed resources or request units in managed data stores.

A query made fast by cache can still consume high CPU and reduce concurrency capacity. Conversely, reducing scanned items does not guarantee major improvement if the bottleneck lies in the network or post-query processing.

### 6.3. Application memory and resources

`Window` limits the content of a single fetch, yet total memory still depends on how the application retains data.

Situations to inspect:

- Loops collecting every window into a single large `List`.
- Unboundedly growing asynchronous processing queues.
- Persistence contexts retaining many entities inside prolonged transactions.
- Association loading causing N+1 queries or materializing large data.
- Holding connections or transactions open longer than expected.

You cannot infer that "using scrolling means memory definitely equals only one window". Nor should you arbitrarily `clear` a persistence context when unmanaged changes exist; entity and transaction lifecycles must be explicitly designed.

## 7. Reading benchmark results without over-concluding

### 7.1. Report template without fabricated measurements

| Option | Start-of-set latency | Mid-set latency | End-of-set latency | Total time | Count queries | Plan notes |
|---|---|---|---|---|---|---|
| `Page` + offset | Not yet measured | Not yet measured | Not yet measured | Not yet measured | Record actual count | Record from system |
| `Slice` + offset | Not yet measured | Not yet measured | Not yet measured | Not yet measured | Record actual count | Record from system |
| `Window` + offset | Not yet measured | Not yet measured | Not yet measured | Not yet measured | Record actual count | Record from system |
| `Window` + keyset | Not yet measured | Not yet measured | Not yet measured | Not yet measured | Record actual count | Record from system |

For each row, document the module, version, query type, data, indexes, window size, projection, and concurrency level. Model numbers from earlier sections must not be placed into the table as empirical results.

### 7.2. Common interpretations

| Observation | Interpretation to verify |
|---|---|
| Offset gets progressively slower with depth | May be repeating work scanning skipped portions |
| `Page` is slow while `Slice` is much faster | Count cost may dominate |
| Keyset is slow right from the start | Filter, index, sort, or mapping may be the bottleneck |
| Keyset works well on one tenant yet poorly on another | Data distribution and parameterized plans may differ |
| Query is fast yet job remains slow | Business work, association loading, or service waits may dominate |
| Throughput increases yet data is missed | Filter contract, sort, or continuation boundary may have changed wrongly |

A useful conclusion states its conditions, such as: "With this filter, this index, and this window, keyset maintains more stable continuation latency when reading deep". Avoid turning that result into a claim that every form of scrolling is always faster than every form of pagination.

## 8. Consistency when data changes

### 8.1. Offset can suffer position shifts

Suppose the data in order is:

```text
A, B, C, D, E, F
```

The first fetch gets three elements: `A, B, C`. If `A` is deleted before the next fetch, the remaining set is:

```text
B, C, D, E, F
```

Skipping three elements in the new set starts at `E`, causing `D` to be missed in this session. Conversely, inserting an element ahead of the boundary can cause an already-read element to appear again on a later page.

This is a consequence of continuing by counted position on a changing set.

### 8.2. Keyset reduces position shifts yet does not create a snapshot

If the boundary is `C`'s key values, deleting an element before `C` does not alter that keyset. In that situation, keyset can continue cleanly after `C`.

However, keyset can still encounter:

- New records inserted into the already-traversed region, so the current session does not read them.
- Unread records whose sort keys change and move into the already-traversed region, so they are missed.
- Already-read records whose sort keys change and move into the untraversed region, so they appear again.
- Records changing status, thus entering or leaving the filtered set mid-session.
- Records deleted before the task processes them.

Therefore, "not suffering offset drift" is not synonymous with "reading every item present at start time exactly once".

### 8.3. Auditing does not automatically make sort keys immutable

`createdAt` can work well if the application ensures it is set at creation and never changes. A field used for auditing still requires appropriate business and storage rules to stay stable.

A last-modified timestamp field usually changes on update. If using it as a sort key in a job that modifies the very records being read, analyze boundary shifts and filter scope carefully.

### 8.4. Watermarks and snapshots are complementary designs

A job can keep a condition like `createdAt <= cutoff` throughout the session to bound new data. This is helpful, yet does not freeze updates, deletions, or backdated data imports.

If the requirement is an exact point-in-time dataset, choose an appropriate source mechanism, such as snapshots, data versioning, or a fixed set of identifiers. Long transactions can create costs of their own; do not add them just to make a benchmark look stable.

## 9. Cursors and task recoverability

### 9.1. A cursor belongs to a query contract

A cursor is meaningful when bound to:

- Keys and corresponding data types.
- Sort order and directions.
- Filters, tenant, and access scope.
- Scroll direction and contract version if needed.

Do not use one filter's cursor to continue another filter. For public APIs, validate the cursor against the current context and reapply access control; a cursor does not replace permission checks.

### 9.2. Checkpoints must reflect successfully processed work

If 200 elements were read yet only 50 were processed, saving the 200th element's position can skip 150 elements on restart.

Conversely, succeeding in processing and stopping before saving the checkpoint can cause work to be executed again. Depending on requirements, use idempotent handling, suitable transactions, or state-coordination mechanisms.

When comparing total job time, include checkpointing and reprocessing costs under real policies. Keyset position helps define the read boundary; it does not inherently provide an exactly-once guarantee for business side effects.

## 10. Choosing by product and operational needs

| Need | Option worth considering | Rationale and conditions |
|---|---|---|
| UI needs page numbers, total records, and page jumping | `Page` with offset | Matching contract; measure count and deep pages |
| UI only needs to know whether more data follows | `Slice` or `Window` depending on module | Reduces total-count need; still must pick continuation mechanism |
| Load-more button, sequential navigation, no total needed | Keyset scrolling | Suitable if sort, keys, and store support it |
| Exporting an entire large dataset | Keyset or store-specific scan mechanism | Measure total work and design consistency |
| Job resuming after failure | Keyset with checkpoints | Also needs retry policy and preserving query context |
| Small data, few pages | Offset | Simple and can meet requirements well |
| Arbitrary expression sort, nullable keys, or key-missing projection | Re-evaluate design | Keyset may not fit or may not be supported by the module |
| Store with dedicated cursor or scan API | Corresponding module/store mechanism | Do not mechanically apply the SQL model |

Contracts can be combined in the same system: admin screens use `Page`, while export jobs use `Window` with keyset. Both read paths still share domain and repository abstractions, yet optimize for different requirements.

## 11. Mistakes that skew comparisons

### 11.1. Assuming removing count solves deep reads

Switching `Page` to `Slice` can cut time substantially when counting is expensive. If still using offset, deep pages can remain slow. Measure the two factors separately.

### 11.2. Assuming keyset only needs `id > lastId`

This condition only fits when actual ordering and scope allow it. If the primary sort is timestamp or priority, the entire comparison relation under the chosen ordering must be used.

### 11.3. Increasing window size without measuring impact

Large windows reduce call count yet increase response size, memory, resource hold time, and work to reprocess on failure. Small windows reduce per-call cost yet increase overhead.

Test several representative sizes and measure throughput, latency, and memory together. There is no single optimal size across all jobs.

### 11.4. Equating scrolling with a stream holding a single connection

A loop calling a repository returning `Window` executes subsequent fetches by position. It does not automatically mean a JDBC cursor or a `Stream` holding a resource continuously.

When comparing against streaming, evaluate connection lifecycle, transactions, resource closing, and backpressure policies separately if applicable.

### 11.5. Using mocks to draw conclusions about query performance

A mock returning pre-built `Window` objects can help test stopping conditions and position selection. It does not prove the module generates the right predicate, uses an index, or reduces deep-read cost.

Performance evaluation must be conducted against the corresponding store and queries, with data having near-realistic distribution.

## 12. Applied exercises

### Exercise 1: Window yet still slowing down

A team changed a method returning `Page` to `Window`, dropped total count, and used `ScrollPosition.offset()`. The final windows are still much slower. Explain the phenomenon.

**Solution hint:** The team changed result metadata and may have eliminated the count query, yet still continues by offset. The cost of locating deep slices may remain intact. Compare keyset as well where supported by the module.

### Exercise 2: Measuring keyset at the 500th window

To compare, a tester pre-fetches the cursor for the 500th window and measures only the subsequent query. Can they conclude keyset jumps to the 500th window faster than offset?

**Solution hint:** The measurement shows continuation latency once a boundary is already known. It omits the cost of obtaining the cursor, so it does not prove arbitrary page-number jumping. State the exact question and measurement scope.

### Exercise 3: Total record count is mandatory

The UI needs the total count of results matching the filter and allows entering a page number. Should everything be replaced with keyset merely because the dataset is large?

**Solution hint:** Keep or redesign the product contract first. Keyset does not inherently provide totals or arbitrary page boundaries. You can optimize counting, limit deep access, cache boundaries, or use another solution based on real needs; evaluate concrete costs and behavior.

### Exercise 4: Sorting by update timestamp

A job uses keyset by `lastModifiedAt ASC, id ASC`, while updating the records it just read. What must be analyzed besides performance?

**Solution hint:** The sort key can change and move records into the untraversed region, causing re-reads or prolonging the task. You must specify consistency, data scope, update policy, and session-bounding mechanisms.

### Exercise 5: Entity vs. projection

Keyset returning a three-field projection is many times faster than offset returning an entity with association loading. Have the results isolated the benefit of keyset?

**Solution hint:** No. Keep output and loading strategy equivalent, or separately report the effects of projection, association loading, and continuation mechanism. Projections used for keyset must also provide required keys.

### Exercise 6: No omissions yet duplicate processing

A job continues cleanly with keyset and no record shifts keys, yet triggers a business side effect twice after a restart. Does this contradict keyset?

**Solution hint:** No. The side effect may have succeeded while the checkpoint was not yet saved. Read boundaries and business-processing guarantees are two parts of the design that must be coordinated.

## 13. Key takeaways

- Compare by continuation mechanism: offset pagination, offset scrolling, and keyset scrolling have different characteristics.
- Avoid drawing conclusions from response size; inspect how much work the data store performs to locate the returned slice.
- `Page` carries total-count demands; `Slice` and `Window` avoid the total-count contract yet do not eliminate offset cost on their own.
- Keyset fits sequential access when complete ordering, usable keys, suitable projections, and module support are present.
- Measure start, middle, end, and total task duration; separate count, content query, mapping, and business processing.
- Indexes, data distribution, caching, and concurrency determine actual results.
- Both offset and keyset require analysis when datasets mutate; keyset does not provide snapshots or exactly-once guarantees on its own.
- Choose according to product and operational contracts, then use measurements on the target system to validate the choice.
