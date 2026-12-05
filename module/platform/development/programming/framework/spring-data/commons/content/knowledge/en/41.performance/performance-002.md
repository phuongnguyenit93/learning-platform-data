# Store Round Trips, Record Counts, and Actual Data Volume

## 1. A Single Repository Call Can Incur Multiple Types of Cost

In the **Performance** chapter of **SPRING_DATA_COMMONS**, data access should not be evaluated solely by the number of repository methods invoked. Abstractions such as CRUD, derived queries, `Page`, `Slice`, projections, and scrolling describe contracts at the Java layer; the actual amount of work also depends on the module, mapping, driver, and store.

A single call may trigger:

- A query to fetch content.
- A count or existence-check query.
- Relationship loads during mapping or serialization.
- Subsequent batches fetched from a cursor.
- Converting and materializing more objects than the API data requires.
- Transferring large fields even though the application only uses a few small ones.

At least three axes should be observed:

~~~text
Number of interactions with the store
Number of records examined, returned, and materialized
Data volume transferred, allocated, and returned to the client
~~~

Optimizing one axis does not guarantee the other two will decrease alongside it. A single query can still read too much data; a small projection can still be repeated dozens of times.

## 2. Define Measurement Units Before Comparing

The phrase "round trip" or "access" is easily applied to different things:

| Symbol | Quantity | Example |
| --- | --- | --- |
| C_repository | Number of repository API calls within the measured scope | One call to findByStatus |
| Q_command | Number of logical query/command operations sent to the store | Content SELECT, COUNT, relationship-loading query |
| R_roundtrip | Number of network exchanges as measured by the driver/protocol | Command execution and subsequent cursor fetches |
| N_examined | Number of data units the engine must inspect | Rows, documents, or index entries per engine metric |
| N_returned | Number of rows/documents returned from the store | 50 content rows and auxiliary results |
| N_materialized | Number of objects created or populated in the application layer | Entities, relationships, projections, value objects |
| N_api | Number of business items returned to the client | 50 invoice lines |
| B_store | Data volume transferred between the store and the application | Actual payload at the measured boundary |
| B_api | Response size sent by the application to the client | JSON before or after compression, must be specified |
| H_allocated | Memory allocated to process the request | Entities, buffers, strings, DTOs, and serializer |

Q_command does not necessarily equal R_roundtrip. A cursor may require multiple fetch batches for the same query. Batching mechanisms and protocols also alter the relationship between commands and network trips.

N_examined must have clear units. An engine may report index entries examined and documents examined separately. Do not combine them and call all of it "returned record count."

N_returned and N_materialized are also different. One joined result row may contain data for multiple objects, while multiple rows may be consolidated into the same aggregate root.

### Set Measurement Boundaries

An example of an appropriate scope is:

~~~text
From receiving the invoice list request
until completing response serialization.
~~~

If you only measure around the repository call, you may miss queries triggered afterward when the mapper or serializer accesses relationships.

If you measure the entire request, isolate accesses outside the store under analysis, such as caches, external services, and business logging. Every number must share the same scope before being compared.

## 3. Trace the Entire Data Path

~~~mermaid
flowchart LR
    A[Request] --> B[Service]
    B --> C[Repository]
    C --> D[Driver and store]
    D --> E[Rows or documents]
    E --> F[Mapping and conversion]
    F --> G[Entity or projection]
    G --> H[DTO and serializer]
    H --> I[Response]
    G -. load relationships .-> D
~~~

Points where cost can arise:

1. The store scans or looks up data via an index.
2. The driver receives results, possibly in multiple batches.
3. Mapping builds the object graph and performs conversions.
4. The mapper reads additional relationships.
5. The serializer may continue accessing properties.
6. The response is encoded and possibly compressed.

In reactive or streaming models, many steps can overlap in time. Therefore, do not sum all durations measured across layers as if they were all independent.

A repository span that encloses a driver span already includes the driver's time. Summing both will double-count.

## 4. Example: An API Returns 50 Invoices but Loads More Than 50 Rows

Suppose the UI only needs:

~~~text
Invoice ID, invoice number, creation timestamp, total amount.
~~~

The `Invoice` entity also contains long notes, extended data, and a `Customer` relationship. The service fetches 50 invoices and then the mapper reads each customer's name, in a configuration where doing so triggers an extra query per customer.

Illustrative assumptions:

- One content query returns 50 invoices.
- There is one query counting the total matching invoices.
- The 50 invoices reference 50 distinct customers.
- Each customer is loaded by one additional query.
- Each invoice transfers about 32 KiB of data.
- Each customer transfers about 2 KiB of data.
- One projection row requires about 256 bytes.

These are hypothetical numbers for analysis, not measured project results.

### Three Options

| Option | Assumed Q_command | Data Returned from Content Queries | Estimated Content Payload |
| --- | --- | --- | --- |
| Entity Page, loading each customer | 1 content + 1 count + 50 customer = 52 | 50 invoices + 50 customers | About 1.66 MiB |
| Field-sufficient projection Page | 1 content + 1 count = 2 | 50 projection rows | About 12.5 KiB |
| Projection Slice with one lookahead row | 1 content | 51 projection rows fetched to check if more data exists | About 12.75 KiB |

The payload numbers exclude headers, metadata, scalar count results, and protocol details. They also do not specify whether the payload is compressed.

In the table:

~~~text
50 × 32 KiB + 50 × 2 KiB = 1700 KiB ≈ 1.66 MiB
50 × 256 bytes = 12800 bytes = 12.5 KiB
51 × 256 bytes = 13056 bytes = 12.75 KiB
~~~

One KiB equals 1024 bytes; one MiB equals 1024 KiB. Distinguish these from decimal KB/MB when writing reports.

### Do Not Turn an Example into a Framework Guarantee

The table above assumes a specific implementation and dataset:

- `Page` does not always execute a count query.
- `Slice` does not use the exact same lookahead strategy in every module.
- Caches or batch fetching can change the number of relationship queries.
- Projections do not always reduce physical fields as expected.
- R_roundtrip may differ from Q_command.

Use only actual measurements to conclude how much a given implementation costs.

## 5. Measuring Store Interactions: Do Not Stop at Java Call Counts

Consider a snippet like:

~~~java
Page<Invoice> page = repository.findByStatus(status, pageable);

List<InvoiceDto> result = page.getContent().stream()
        .map(invoice -> new InvoiceDto(
                invoice.getId(),
                invoice.getInvoiceNumber(),
                invoice.getCustomer().getDisplayName(),
                invoice.getTotal()))
        .toList();
~~~

This is illustrative code; domain types, DTOs, and mappings must be defined according to the specific module.

The service calls the repository only once, yet `getCustomer` or reading fields inside customer may trigger data loading depending on the mapping and entity state.

To detect N+1, observe all of the following:

~~~text
Root query
Auxiliary queries in mapper
Auxiliary queries in serializer
Metadata queries such as count
~~~

Not every relationship access creates N queries. Caching, eager loading, batch fetching, or data already present in the persistence context can alter the behavior. The point is to measure the real execution path with a sufficiently large fixture and controlled state.

### One Way to Read the Signal

Keeping the request structure unchanged, increase page size from 10 to 20 and then 50:

| Page Size | Illustrative Query Count |
| --- | --- |
| 10 | 12 |
| 20 | 22 |
| 50 | 52 |

This near-linear growth pattern suggests one additional query per element. It is a signal to investigate, not a substitute for identifying the specific query and call site.

If the count query is optimized away or relationships reuse customers, the sequence may differ. Do not insist that every N+1 bug must produce the exact formula N + 2.

## 6. Distinguishing Records Scanned, Returned, and Displayed

Suppose the endpoint returns exactly 50 invoices.

### Inefficient Filtering Case

The store may have to inspect many rows or documents before finding 50 matching results. N_api equal to 50 does not prove N_examined is small.

A simple indicator, when measurement units are compatible and N_returned is greater than 0, is:

~~~text
Examine-to-return ratio = N_examined / N_returned
~~~

A high ratio signals a need to inspect the execution plan, filter predicates, and indexes. It does not by itself prove the query is wrong; some valid business logic requires processing a lot of data.

For queries returning 0 elements, report N_examined separately instead of creating a division-by-zero ratio or assigning an arbitrary value.

### Joins Increasing Row Counts

50 invoices have an average of 10 line items per invoice. A join query can return around 500 result rows before the ORM consolidates root entities.

If you also join another independent collection with 3 elements per invoice, a valid join shape could produce roughly:

~~~text
50 × 10 × 3 = 1500 rows
~~~

Executability, mapping limits, and provider handling must be checked; not every multi-collection fetch style is allowed.

Even though the application ultimately receives 50 root entities, row-level duplicated data may still have traveled across the network and decoder. Deduplicated root entities do not mean the physical payload was also deduplicated.

### Count Queries Can Return One Row Yet Do Heavy Work

A count query typically returns a single scalar value. That does not mean the engine only inspected one row.

Separate:

~~~text
Result row count of count: usually very small.
Amount of data the engine must process to compute count: depends on the query and store.
~~~

Do not infer count cost from the size of its response.

## 7. Data Volume Must Be Measured at the Right Boundary

The same request can have multiple valid size figures:

| Boundary | Quantity to Specify |
| --- | --- |
| Store → driver | Protocol payload, with or without headers/compression |
| Driver → mapping | Decoded data and buffers |
| In heap | Entity graph, DTOs, strings, and intermediate objects |
| Application → client | JSON or other format before/after compression |
| Network infrastructure | Actual bytes transferred according to the tool used |

A small JSON response does not prove the application loaded little data from the store. The entity may contain large fields that are omitted during serialization yet were still transferred and materialized.

Conversely, reducing B_store does not guarantee H_allocated decreases proportionally. A compact storage representation can expand into many Java objects or strings.

### Estimating Before Measuring

You can use:

~~~text
B_payload ≈ sum over each record type
            (count × average transfer size of that type)
~~~

This is an estimate for locating hotspots, not a replacement for measurement. It does not fully reflect:

- Per-record data variability.
- Duplicated data caused by joins.
- Protocol metadata.
- Compression.
- Data type representations.
- Cursor batching.

Do not use the size of an empty entity or a tiny sample JSON as representative of full production data.

## 8. Using Projections to Reduce Fetched Data

If the UI only needs a few attributes, the read contract can be expressed with a projection:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public interface InvoiceRow {

    Long getId();

    String getInvoiceNumber();

    Instant getCreatedAt();

    BigDecimal getTotal();
}
~~~

Illustrative repository:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

public interface InvoiceRepository extends Repository<Invoice, Long> {

    Page<Invoice> findByStatus(
            InvoiceStatus status,
            Pageable pageable);

    Slice<InvoiceRow> findByStatusOrderByCreatedAtDescIdDesc(
            InvoiceStatus status,
            Pageable pageable);
}
~~~

The example assumes the domain has the corresponding properties and the module supports the declared query style, projection, and paging. If calling the second method with an unsorted `Pageable`, the static ordering in the method name expresses `createdAt DESC, id DESC`.

The intended benefit is fetching only the data needed for a list row. To prove it, inspect the actual query or command and the amount of data returned.

### Things Projections Do Not Guarantee Automatically

- Nested projections may pull in joins or broader relationship loading.
- Open projections with expressions can restrict field optimization capabilities.
- A custom implementation may still load the full entity and convert afterward.
- Converters or mapping may create additional intermediate data.
- Sort or keyset information may require fields that are not displayed.

A projection is a tool for describing data needs, not measurement proof that the store always returns the exact minimum number of bytes.

## 9. How `Page`, `Slice`, and Scrolling Change Costs

### `Page` When the Product Needs a Total Count

`Page` provides content along with total element/page metadata. To obtain the total, an implementation may need a count query, though there are also cases where it can be inferred without running a count.

If the UI genuinely needs an exact total, that cost must be budgeted into the endpoint. If only a "view more" button is needed, a different contract can be considered.

Do not switch `Page` to `Slice` merely to drop one query while ignoring product requirements.

### `Slice` When You Only Need to Know If More Data Exists

`Slice` focuses on the content slice and whether a next slice exists. An implementation typically fetches lookahead data to determine `hasNext`.

That can make N_returned slightly larger than N_api. Check the module in use and measure rather than assuming a fixed formula across all stores.

### Offset and Keyset Scrolling

Deep offsets can force the store to skip over large amounts of data before returning the current window. The returned payload may remain small while N_examined or internal work grows.

Keyset pagination can reduce continuation work when an appropriate sort, cursor keys, and index are present. It does not by itself shrink individual record size or speed up every query.

Measure separately:

~~~text
First window
Deeply positioned window
Dataset with many duplicate sort values
Filters with varying selectivity
~~~

Keyset also requires controlling sort keys, null values, and module support. An effective scrolling strategy can still be slow if each window loads many large fields or unnecessary relationships.

## 10. Fewer Queries Is Not Necessarily Better

Suppose there are two options for loading 50 invoices along with some related data:

~~~text
A: Multiple small queries.
B: One very wide join query.
~~~

Option B may reduce network round trips while increasing:

- Duplicated rows.
- Total bytes received.
- Sort or join work.
- Materialization and deduplication overhead.
- Heap pressure.

An intermediate option may be fetching root records by page and then loading a group of related data by the required IDs. However, parameter limits, ID set size, result ordering, and store contracts must still be considered.

Do not assume `findAllById` is always equivalent to a single `IN` clause or always returns results in the input order.

### Considering Network Latency

For sequential operations, each operation carries a fixed communication cost, so many small round trips can accumulate high total latency.

You can use Q multiplied by the per-trip fixed cost as a rough initial estimate in a simple model. However, do not add query times that already include network and server work a second time, and do not apply sequential addition to work that actually runs concurrently.

Conclusions should rely on actual latency, Q_command, R_roundtrip, bytes, and resource usage rather than a single query count number.

## 11. Bulk Writes Must Also Distinguish API Calls from Physical Operations

A `saveAll` call is not a guarantee that all data is written in a single physical batch.

Depending on the module, mapping, and entity state, it may trigger:

- Existence checks or new-object detection.
- Multiple insert/update operations.
- ID allocation.
- Writing aggregate components or relationships.
- Callbacks, conversion, and auditing.
- Additional queries from custom logic.
- Synchronization in batches or individually.

Therefore, on the write path, specify:

~~~text
Input object count
Physical write operation count
Induced read operation count
Size of each batch
Data volume transferred
Transaction boundaries
~~~

A large batch can reduce round trips while increasing memory usage, resource hold time, or rollback size. Batch size should be chosen based on measurements and store limits.

Do not treat `saveAll` returning all objects as proof that batching was active.

## 12. Streams and Reactive Do Not Automatically Reduce Total Data

`Stream` or `Flux` can help process items incrementally rather than holding all results in application memory. This alone does not prove:

- The store only inspects a few records.
- The driver fetches strictly one record at a time.
- There is no prefetching or buffering.
- The query does not load extra fields.
- Each element does not trigger an auxiliary query.

Fetch size, batch size, demand, and buffering are related concepts, not identical ones. How they behave depends on the driver and module.

With reactive flows, backpressure can regulate consumption flow within supported scopes. It does not automatically turn a poor filter condition into an efficiently indexed query.

When measuring a pipeline, you must actually subscribe and wait for processing to finish. Measuring only publisher creation time does not measure data access time.

With streams or cursors that require closing resources, the measurement scope must also include proper consumption and resource release.

## 13. A Repeatable Measurement Process

### Step 1: Choose a Concrete Use Case

For example:

~~~text
Fetch 50 paid invoices,
sorted by createdAt DESC, id DESC,
returning four fields and requiring no total count.
~~~

Clearly describe filters, sorting, required return data, and consistency level. This is the baseline for evaluating whether an optimization preserves behavior.

### Step 2: Prepare Data with Realistic Shape

Do not prepare only the root count. Simulate:

- Small fields and large fields.
- Distribution of filter values.
- Relationships with few and many elements.
- Multiple roots sharing one related object vs. each root referencing a distinct object.
- Data at the beginning and deep in the traversal order.

An overly small fixture easily makes full scans or N+1 issues still appear fast.

### Step 3: Identify Cache State and Resource Lifecycle

Separate meaningful scenarios:

- Cache or persistence context already holds the data.
- Application cache does not yet hold the data.
- Whether the store already has data in its buffer pool/cache, if controllable and observable.

Do not call everything "cold" if only one cache layer was cleared. There is no need to force-clear every cache for every measurement; state the actual conditions clearly.

### Step 4: Collect Multiple Types of Evidence

| Observation Source | Used to Understand |
| --- | --- |
| Per-request trace | Accesses triggered in service, mapper, and serializer |
| Module or driver logs/query statistics | Queries/commands and execution counts |
| Store execution plan | Indexes, scans, sorts, joins, and amount of work |
| Metrics or instrumentation at transfer boundaries | Bytes sent/received as defined by the tool |
| CPU and allocation profiling | Mapping, conversion, DTO, and serialization costs |
| Response size | B_api according to encoding and compression conditions |

Statement logs alone do not tell you full network bytes. JSON size is likewise not a measurement of B_store.

If running an execution-analysis mechanism that actually executes the query, understand the tool's effect on the workload being measured. Do not confuse estimated plans with quantities observed during actual execution.

### Step 5: Change One Meaningful Factor and Re-Measure

For example, switch from an entity to a projection, or drop the count requirement when the API contract permits.

Keep other conditions sufficiently similar to explain the result. Measure both correctness and cost; a query that gets faster by dropping a business predicate is not a successful optimization.

## 14. Result Recording Template

The table below is an in-document template, not measured results:

| Metric | Before Change | After Change | Measurement Conditions |
| --- | --- | --- | --- |
| N_api | Enter measurement | Enter measurement | Same data contract |
| C_repository | Enter measurement | Enter measurement | Defined request scope |
| Q_command | Enter measurement | Enter measurement | Includes auxiliary and metadata queries |
| R_roundtrip | Enter measurement or N/A | Enter measurement or N/A | Per driver/protocol tool |
| N_examined | Enter measurement and unit | Enter measurement and unit | Per engine |
| N_returned | Enter measurement | Enter measurement | Separate content and auxiliary results if needed |
| B_store | Enter bytes or N/A | Enter bytes or N/A | Specify boundary and compression |
| B_api | Enter bytes | Enter bytes | Before/after compression specified |
| H_allocated | Enter measurement or N/A | Enter measurement or N/A | Same profiling scope |
| Latency p50/p95 | Enter measurement | Enter measurement | Same workload and concurrency |

If a quantity has not been measured yet, record "N/A" (not yet measured) rather than inferring it from another metric.

Do not use a single run as the basis for conclusions about p95. You need enough observations and an appropriate workload while controlling the effects of warm-up, logging, and background load.

## 15. Common Misleading Conclusions

| Claim | Why It Is Insufficient |
| --- | --- |
| Only one repository call means only one query | There may be counts, relationship loads, or custom queries |
| Returning only 50 items means the database only read 50 rows | The engine may inspect much more data or joins may multiply rows |
| One query is always faster than multiple queries | It can increase bytes, multiply rows, and raise CPU cost |
| Page always runs exactly two queries | Count may be optimized away or extra queries may be triggered |
| Slice only fetches the exact page size | It may fetch extra data to determine whether a next slice exists |
| Projections always read only a few columns | Depends on projection type and implementation |
| Small JSON means little data fetched from the store | Fields may have been loaded and then dropped during serialization |
| saveAll means one batch | The API contract does not guarantee the same physical execution |
| Reactive means no buffering | Drivers, operators, and pipelines may buffer/prefetch |
| Fewer queries means better performance | Must also measure latency, bytes, record counts, and resources |

## 16. Applied Exercise

1. Choose a list API and identify the exact fields that need to be returned.
2. Count queries across the entire request, including the mapper and serializer.
3. Increase page size to check whether auxiliary queries grow with item count.
4. Distinguish N_api from N_returned and N_examined using store evidence.
5. Estimate payload from record counts and sizes, then compare against measurements if available.
6. Compare an entity against a projection on the same read contract.
7. Evaluate the need for a total count before choosing `Page` or `Slice`.
8. Document metrics not yet measured along with cache, data, and concurrency conditions.

A useful performance evaluation must answer simultaneously: how many times the application interacts with the store, how much data the store and mapper process, and how many bytes actually cross each boundary. Repository call count is only one piece of that picture.
