# Batch-Loading Data into Memory Without Depending on the Entire ORM Model

## Learning Objectives

After this lesson, you will be able to:

- Explain why **loading an entire entity graph with an ORM** is usually the wrong fit for scanning and transforming millions of records.
- Distinguish **fetching a page of data**, **reading via cursor/stream**, **JDBC fetch size**, **processing batch**, and **write batching**; these concepts are not interchangeable.
- Choose **narrow projections containing only needed columns** instead of automatically hydrating entities, relationships, proxies, and full object graphs.
- Design an **SQL/JDBC → bounded buffer → SoA/primitive arrays → processing kernel → result/sink** pipeline with explicit ownership, error handling, and lifecycles.
- Use a **Java 17 JDBC** example to read data in batches, check nulls/types/ranges, reuse buffers, and release resources.
- Know when to choose **JPA DTO projections**, JDBC, keyset pagination, server cursors, CSV/Parquet streaming, or pushing aggregations directly to the database.
- Handle **transaction isolation, snapshots, deterministic ordering, late-arriving records, resume checkpoints, backpressure, and idempotency** on long-running jobs.
- Evaluate **heap, GC, network bytes, actual rows read, query counts, end-to-end time, and database latency** with controlled measurements.

This lesson belongs to the **Storage and Queries** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Data-oriented programming emphasizes transparent contracts, bounding hard-to-control mutable state, separating processing from data models, and only then optimizing memory layout, locality, ECS, batching, and SIMD. In this context, **ORMs remain valuable for transactional business workflows**, yet do not need to participate in every batch data-processing path.

## 1. Problem: A Report Needs Only Three Columns, Yet the App Loads the Full ORM Model

Suppose a learning platform stores tens of millions of progress records:

~~~text
Enrollment:
  enrollmentId
  tenantId
  studentId
  courseId
  progressPercent
  updatedAt
  notes
  student -> Student entity
  course  -> Course entity
  events  -> List<ProgressEvent>
~~~

An analytical task requires:

> Read student progress for tenant T-01, filter enrollments below 40% progress, and compute per-course statistics.

The kernel actually needs only **enrollmentId**, **courseId**, and **progressPercent**. Yet the team writes:

~~~java
// Anti-pattern: DO NOT use directly for large sets.
List<EnrollmentEntity> all =
    entityManager.createQuery(
        "SELECT e FROM EnrollmentEntity e WHERE e.tenantId = :tenant",
        EnrollmentEntity.class
    )
    .setParameter("tenant", tenantId)
    .getResultList();

for (EnrollmentEntity e : all) {
    process(e.getCourse().getId(), e.getProgressPercent());
}
~~~

This can trigger:

- **Loading too many rows** into one live `List` simultaneously.
- Allocating **entities, wrappers, proxies**, persistence-context tracking structures, and dirty-checking memory.
- Calling **e.getCourse()** can trigger **lazy loading**, multiplying queries with entity count (N+1) depending on mapping, caching, and provider.
- Loading unused columns or eagerly configured associations.
- High allocations, GC pressure, RSS, or latency despite tiny kernel arithmetic.
- Difficulty managing checkpoints if a large job fails mid-run.

**Not every ORM always triggers N+1 or loads every association.** Fetch strategies, projections, batch fetching, and provider optimizations can alter behavior. The core flaw is coupling the analytical path to **the full entity model's lifecycle** when all it needs is scanning a few scalar fields.

### 1.1. A Better Question

Instead of asking "How do I loop over 10 million entities with my ORM?", ask:

1. Which columns does this query **actually need**?
2. Can **GROUP BY/AVG/COUNT run in the database** instead of pulling every row into Java?
3. If rows must be processed in Java, can they be read in **bounded batches**?
4. Should data live as **entities**, **DTO records**, **primitive arrays**, or columnar chunks?
5. Who owns the buffers, and when may they be overwritten/reused?
6. If the source mutates concurrently, do we need a snapshot or point-in-time results?
7. Can we resume from a checkpoint without dropping rows or reapplying side effects?

These are decisions about **contracts and data flow**, not a debate over "ORM good vs. bad."

## 2. Choose Read Paths from Query Needs, Not Entity Types

An application can use multiple access paths to the same underlying data:

| Need | Read path to try | Rationale |
|---|---|---|
| Edit one enrollment with business rules and relations | ORM entity/transaction | Mapping, change tracking, and domain workflows help |
| Fetch 20 records with a few fields for display | SQL or DTO projection | Avoids loading unused fields and associations |
| Compute simple averages/counts across millions of rows | Direct SQL aggregate | Cuts network bytes and Java objects |
| Run specialized row-by-row algorithms | JDBC cursor/batch reader | Controls exact columns and buffer sizes |
| Process hundreds of millions of historical rows | Keyset pages, columnar files, streaming/batching | Bounded memory, checkpoints, and partitioning |
| Repeated numeric arithmetic across many records | SoA/primitive arrays by chunk | Locality, fewer wrappers, SIMD opportunities |
| Serve a frequently repeated report | Materialized projection with freshness SLA | Avoids rescanning source per request |

Crucially, **one logical model can have multiple physical projections**. The transactional update path and the analytical path need not share one in-RAM representation.

### 2.1. Separating Source Models from Compute Data

~~~text
Database / ORM source of truth
             |
             +--> Transactional API: entities / domain logic
             |
             +--> Read projection:
                       SELECT needed columns
                                |
                                v
                         Bounded batches
                                |
                                v
                       Primitive SoA / DTO
                                |
                                v
                          Pure kernels
                                |
                                v
                         Result / sink
~~~

Reading through JDBC does not mean skipping transactions, validation, authorization, or schema contracts. It simply replaces **entity hydration** with a data-loading path suited to the computation.

## 3. What Overhead Does an ORM Bring, and When Does It Help?

**Object–Relational Mapping (ORM)** maps database rows and relations to program objects and references.

For business workflows, features such as:

- Identity map: within a persistence context, entities with the same identity stay consistent per provider contract.
- Dirty checking: detecting modified attributes to flush back to the database.
- Association mapping: relations across Student, Course, and Enrollment.
- Lazy/eager fetching: coordinating relation loads.
- Lifecycle hooks, optimistic locking, or configured second-level caches.

can make transactional code clearer and shorter.

Yet when all you need is:

\[
\operatorname{total}=\sum_{i=1}^{N} progress_i,
\]

then **a full `EnrollmentEntity` and its proxies are not essential input data**.

### 3.1. Per-Row Overhead Multiplies

Suppose there are N rows, each allocating an entity object plus metadata/associations. For large N, live heap and GC work can far exceed:

~~~text
long[] enrollmentIds
long[] courseIds
int[] progressPercent
~~~

This SoA storage still pays array headers and data bytes—it is not "zero-allocation." Yet it avoids keeping **one entity object per row inside compute buffers**.

Exact savings cannot be inferred from source code alone: Hibernate/JPA/provider versions, JVM flags, wrapper caches, drivers, field sizes, and configuration all matter. Measure **bytes allocated** and **live heap**.

### 3.2. Persistence Contexts Have Lifecycles

In many JPA/Hibernate setups, loading huge numbers of entities into one persistence context retains references and managed state longer than the loop iteration.

Some patterns call **clear/detach** to bound batch footprints, though this must coordinate carefully with transactions and entity state. When a task only reads 3 scalars, **never hydrating entities at all** is usually simpler.

### 3.3. Do Not Equate DTO Projections with Entity Hydration

JPA also supports selecting only needed fields:

~~~java
// JPA example: DTO projection, not selecting full EnrollmentEntity.
List<ProgressRow> rows = entityManager.createQuery(
    "SELECT new com.example.ProgressRow(" +
    "e.id, e.courseId, e.progressPercent) " +
    "FROM EnrollmentEntity e WHERE e.tenantId = :tenant",
    ProgressRow.class
)
.setParameter("tenant", tenantId)
.setMaxResults(500)
.getResultList();
~~~

Assuming **ProgressRow** has a matching constructor and **courseId** is a mapped scalar property, this DTO projection skips managed entities and unnecessary relations. Still:

- **getResultList()** still allocates a `List` and DTOs for all returned rows.
- **setMaxResults(500)** limits only one query; scanning the full table requires proper paging/cursors.
- Using offsets on later pages incurs skip costs and drift if the source mutates.
- Actual generated SQL/joins still require inspecting the query plan.

**Dropping full ORM coupling** does not always mean dropping ORM 100%. What matters is **projecting only needed columns and bounding live data**.

## 4. Five Frequently Confused Batch Concepts

| Concept | Meaning | Guarantees bounded RAM? |
|---|---|---|
| **SQL LIMIT page** | Each query returns at most N rows | Possible if each page is processed and discarded; check other layers |
| **JDBC fetchSize** | Hint for rows fetched per driver round-trip | Not guaranteed; driver/DB may ignore or buffer all rows |
| **Server-side cursor/stream** | Sequential access without loading everything at once | Usually lowers client footprint when configured properly |
| **Processing chunk** | Number of elements a kernel handles per pass | Controlled by application |
| **Batch INSERT/UPDATE** | Groups multiple writes into one round-trip/transaction | Applies to write paths, not equivalent to read batching |

### 4.1. Three Sizes Do Not Have to Match

~~~text
Database/driver fetch window: 2,000 rows
Application batch buffer:       512 rows
Vector kernel:                    8 lanes / step
~~~

Values are illustrative. You can:

- Fetch 2,000 rows in one round-trip.
- Fill 4 processing buffers of 512 rows each.
- For each buffer, have the kernel process vector lanes plus remainder tails.

There is no rule that "fetchSize = batch size = SIMD lane width." Each tunes a different cost.

### 4.2. Bounded Memory Is a Full-Pipeline Property

Even if the app processes 512 rows at a time, memory can still grow unbounded if:

- The driver buffers the entire ResultSet upfront.
- Code appends every batch into one giant List.
- Async queues lack size limits.
- Sinks buffer all outputs before flushing.
- Persistence contexts or caches retain references to all entities.

**Memory stays bounded only when every layer enforces explicit bounds and lifecycles.**

## 5. The Row → Batch → SoA Pipeline Model

Pipeline design:

~~~text
SQL projection
  enrollment_id, course_id, progress_percent
           |
           v
JDBC ResultSet (forward-only, fetch policy)
           |
           v
BatchReader: validate, decode
           |
           v
OwnedBatch (capacity B)
  enrollmentIds: long[B]
  courseIds:     long[B]
  progresses:    int[B]
  size:          0..B
           |
           v
Process batch
  filter / aggregate / transform
           |
           v
Publish/flush output, then reuse batch
~~~

### 5.1. Four Batch Invariants

1. **0 ≤ size ≤ capacity**.
2. At index i in **[0, size)**, all columns describe **the same logical row**.
3. Slots from **size** to **capacity−1** are outside valid data for the current batch.
4. Buffers must never be overwritten or returned to a pool before **all batch readers** finish.

If a worker sorts **progresses[]** alone without applying the same permutation to `courseIds` and `enrollmentIds`, columns misalign even though all indexes stay in bounds.

### 5.2. Simplest Lifecycle

~~~text
Allocate batch once
     |
     v
Fill B elements
     |
     v
Process synchronously
     |
     v
Reset logical size to zero
     |
     +--> Fill next batch
     |
     v
Close JDBC resources at end
~~~

**Resetting size does not wipe old bytes**. Consumers must read strictly within **[0, size)**; if security requires scrubbing sensitive data from RAM, add an explicit clearing policy.

### 5.3. Reading Multiple Columns in SoA

Storing each column contiguously helps:

- Kernels read only `progress` when filtering needs no IDs.
- Cut per-row objects in the application.
- Exploit locality and batched numeric loops.
- Keep hot fields apart from cold data like notes, avatar URLs, or object associations.

**SoA does not automatically speed up database queries.** You still must optimize source queries, indexes, round-trips, and transferred bytes.

## 6. Java 17 Example: Streaming JDBC Reads into Bounded Batches

The following uses **Java 17 + JDBC** with an application-configured **DataSource**. It needs no ORM entities. Runtime requires a **compatible JDBC driver** and proper connection setup.

Data assumptions:

~~~text
enrollments(
  tenant_id         VARCHAR/TEXT NOT NULL,
  enrollment_id     BIGINT NOT NULL,
  course_id         BIGINT NOT NULL,
  progress_percent  INTEGER/SMALLINT NOT NULL
)

Within a tenant, enrollment_id is unique.
progress_percent is in [0, 100].
~~~

To compute statistics for learners below 40% progress, select three columns—**no `SELECT *`** and no Student/Course joins unless needed.

### 6.1. Self-Contained Reader and Batch Class

File **EnrollmentBatchReader.java**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class EnrollmentBatchReader {
    private static final int BATCH_SIZE = 2_048;

    private static final String SQL = """
        SELECT enrollment_id, course_id, progress_percent
        FROM enrollments
        WHERE tenant_id = ? AND enrollment_id > ?
        ORDER BY enrollment_id ASC
        """;

    private static final class Batch {
        final long[] enrollmentIds;
        final long[] courseIds;
        final int[] progresses;
        int size;

        Batch(int capacity) {
            enrollmentIds = new long[capacity];
            courseIds = new long[capacity];
            progresses = new int[capacity];
        }

        boolean isFull() {
            return size == progresses.length;
        }

        void add(long enrollmentId, long courseId, int progress) {
            if (isFull()) {
                throw new IllegalStateException("Batch is full");
            }
            enrollmentIds[size] = enrollmentId;
            courseIds[size] = courseId;
            progresses[size] = progress;
            size++;
        }

        void reset() {
            size = 0;
        }
    }

    private static final class Accumulator {
        long rows;
        long sumProgress;
        long behindCount;

        void accept(Batch batch) {
            for (int i = 0; i < batch.size; i++) {
                int progress = batch.progresses[i];
                rows = Math.addExact(rows, 1L);
                sumProgress = Math.addExact(sumProgress, progress);
                if (progress < 40) {
                    behindCount = Math.addExact(behindCount, 1L);
                }
            }
        }
    }

    public record Summary(
        long rows,
        long sumProgress,
        long behindCount
    ) {
        public double average() {
            return rows == 0 ? Double.NaN : (double) sumProgress / rows;
        }
    }

    public static Summary summarize(
        DataSource dataSource,
        String tenantId,
        long afterIdExclusive
    ) throws SQLException {
        Objects.requireNonNull(dataSource, "dataSource");
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        Batch batch = new Batch(BATCH_SIZE);
        Accumulator accumulator = new Accumulator();
        long previousId = afterIdExclusive;

        try (Connection connection = dataSource.getConnection()) {
            // For PostgreSQL JDBC, an explicit transaction + positive fetch
            // size is an important prerequisite for cursor fetching.
            connection.setReadOnly(true);
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement ps = connection.prepareStatement(
                        SQL,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {
                    ps.setString(1, tenantId);
                    ps.setLong(2, afterIdExclusive);
                    ps.setFetchSize(BATCH_SIZE);

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            long id = rs.getLong(1);
                            if (rs.wasNull() || id <= previousId) {
                                throw new SQLException(
                                    "Invalid or out-of-order enrollment_id"
                                );
                            }
                            long courseId = rs.getLong(2);
                            if (rs.wasNull()) {
                                throw new SQLException("NULL course_id");
                            }
                            int progress = rs.getInt(3);
                            if (rs.wasNull() ||
                                    progress < 0 || progress > 100) {
                                throw new SQLException(
                                    "Invalid progress_percent"
                                );
                            }

                            batch.add(id, courseId, progress);
                            previousId = id;

                            if (batch.isFull()) {
                                accumulator.accept(batch);
                                batch.reset();
                            }
                        }
                    }
                }

                if (batch.size > 0) {
                    accumulator.accept(batch);
                    batch.reset();
                }

                connection.commit(); // End read-only transaction.
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }

        return new Summary(
            accumulator.rows,
            accumulator.sumProgress,
            accumulator.behindCount
        );
    }
}
~~~

### 6.2. Usage Example

The application supplies a configured **DataSource**:

~~~java
// dataSource provided by the application configuration layer.
EnrollmentBatchReader.Summary summary =
    EnrollmentBatchReader.summarize(
        dataSource, "T-01", 0L
    );

System.out.println("Rows: " + summary.rows());
System.out.println("Behind: " + summary.behindCount());
System.out.println("Average: " + summary.average());
~~~

This snippet is an **integration call example**, not a standalone program that connects to a database without a DataSource, driver, credentials, and source table. The reader class uses Java 17 APIs, while server-side cursor behavior depends on **the driver and database**.

### 6.3. Why Three Primitive Arrays?

**Batch** holds only:

~~~text
enrollmentIds[]  long[B]
courseIds[]      long[B]
progresses[]     int[B]
size             int
~~~

There is no **List<EnrollmentEntity>**, **Student proxy**, **Course proxy**, or per-enrollment object. Each batch fills, runs, and resets.

With **B = 2,048**, logical payload across the three columns is roughly:

\[
2048\times(8+8+4)=40\,960\ \text{bytes}.
\]

That covers element payloads only; array headers, alignment, JDBC objects, and driver buffers still exist. **Do not claim from 40,960 bytes that the entire process uses only that much RAM.**

### 6.4. Null Checks Cannot Be Skipped

JDBC **ResultSet.getInt/getLong** returns primitives; for SQL NULL, it typically returns 0. Therefore call **rs.wasNull()** after fetching primitives to distinguish:

~~~text
progress_percent = 0     -> valid zero progress
progress_percent = NULL  -> contract violation in example
~~~

For nullable columns, pair a primitive column with a **validity bitmap** or explicit presence model. Never let missing values silently turn into 0.

### 6.5. Why Does the Query Have ORDER BY?

**ORDER BY enrollment_id ASC** establishes explicit ordering so we can:

- Easily verify progress and catch duplicate or non-increasing IDs in the stream.
- Provide a stable key if designing checkpoints/keyset paging later.
- Reconcile two runs cleanly against the same data state.

When ordering is unneeded, **ORDER BY can make queries more expensive**. Include it only when serving a contract, and check indexes and execution plans.

### 6.6. Boundaries of This Example

The example deliberately picks simple statistics to highlight batch lifecycles. In production, simple **filtered COUNT/AVG** should be tested pushed down to the database first:

~~~sql
SELECT COUNT(*) AS row_count,
       AVG(progress_percent) AS average_progress,
       COUNT(*) FILTER (WHERE progress_percent < 40) AS behind_count
FROM enrollments
WHERE tenant_id = ?;
~~~

This uses **PostgreSQL** syntax via **FILTER (WHERE ...)**. Returning one aggregated row typically cuts network traffic and Java work far below loading every enrollment.

Load rows into Java only when running specialized transforms, independent processing models, multi-source integration, or tasks pushdown cannot serve well.

### 6.7. Computing Across Multiple Courses

In the code, **courseIds[]** is loaded to show data available to grouped kernels; the sample stats do not yet use it. In production, if only tenant-wide totals are needed as currently written, **drop `course_id` from SELECT and Batch**. To group by course, add a per-course reduce step and monitor live group count.

Every projection should match the **real query**, never loading extra columns "just in case."

## 7. JDBC fetchSize and Server-Side Cursors: Driver-Specific Policies

**PreparedStatement.setFetchSize(n)** is a hint for how many rows the JDBC driver should fetch per interaction with the source. It is **not a guarantee** that `ResultSet` holds at most n rows in RAM.

### 7.1. PostgreSQL JDBC

Common conditions for cursor-based fetching with PostgreSQL JDBC include:

- Connection **not in auto-commit mode**.
- ResultSet **TYPE_FORWARD_ONLY**.
- **fetchSize > 0**.
- Query and execution satisfying driver cursor rules.

The Java example above sets these conditions. The driver fetches chunks while **rs.next()** feeds rows sequentially.

**Caution:** the transaction must remain open while reading the cursor. Long transactions consume DB resources and can block MVCC/vacuum cleanup on PostgreSQL, especially if jobs stall.

### 7.2. Do Not Copy Settings Blindly Across Databases

JDBC drivers for MySQL, Oracle, SQL Server, and others have different streaming/cursor modes, properties, and defaults. For instance, some drivers need specific URL flags or `Integer.MIN_VALUE` fetch size to truly stream rows.

To be sure:

1. Read documentation for your **exact JDBC driver version**.
2. Verify actual transaction/autocommit and fetch policies.
3. Measure **client heap** on datasets larger than target RAM.
4. Observe network round-trips and server cursor activity.
5. Test cancellation, timeouts, and closing ResultSets.

Never write "fetchSize = 1000 so the app cannot OOM" in a design doc.

### 7.3. Cursors Cut RAM Yet Still Carry Server Costs

Server cursors hold cursor state and open transactions on the server. If the Java consumer processes batches slowly, the server keeps query resources pinned for a long time.

For multi-hour jobs or jobs needing per-batch durable checkpoints, **keyset paging with short transactions** often operates more cleanly than one giant cursor, despite issuing multiple queries.

### 7.4. setFetchSize Is Not the Processing Batch

~~~text
Driver fetches 1,000 rows
      |
      v
App calls rs.next() row by row
      |
      v
BatchReader packs 256 rows then calls kernel
~~~

One tunes **driver–DB I/O**, while the other governs **RAM ownership and compute overhead**. Tune each independently from measurements.

## 8. Paged Loading: OFFSET vs. Keyset

When processing page by page and closing transactions between pages, two common approaches exist.

### 8.1. LIMIT/OFFSET

~~~sql
SELECT enrollment_id, progress_percent
FROM enrollments
WHERE tenant_id = ?
ORDER BY enrollment_id
LIMIT 1000 OFFSET 200000;
~~~

Pros: simple to understand and convenient for small UI pages. Cons:

- Engine may scan and discard vast numbers of rows before the offset, depending on plan.
- Inserts/deletes between queries shift row positions, causing **duplicates or skipped rows**.
- Offsets do not form a durable ID-anchored checkpoint.

Do not treat `LIMIT/OFFSET` as a default for backfilling tens of millions of rows.

### 8.2. Keyset / Seek Paging

If **enrollment_id** is a stable key increasing with query order:

~~~sql
SELECT enrollment_id, course_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND enrollment_id > :last_seen_id
ORDER BY enrollment_id ASC
LIMIT :page_size;
~~~

After **processing and committing a page's results**, save **last_seen_id**. The next page fetches only IDs greater than that mark.

Advantages:

- Avoids scanning past large offsets when a matching access path exists.
- Clean checkpointing by stable key.
- Splits work into short transactions.

Yet **keyset paging does not automatically create a consistent snapshot** if source rows mutate between pages.

### 8.3. Ordering Must Be Completely Deterministic

Sorting by a non-unique column like **updated_at** using only:

~~~text
WHERE updated_at > :last_time
~~~

can skip rows sharing the exact same timestamp.

Use a composite key instead:

~~~sql
SELECT enrollment_id, updated_at, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND (updated_at, enrollment_id) > (:last_time, :last_id)
ORDER BY updated_at ASC, enrollment_id ASC
LIMIT :page_size;
~~~

This tuple comparison syntax is supported in PostgreSQL when types and operators match. An index on **(tenant_id, updated_at, enrollment_id)** is a candidate worth inspecting via plans.

However, if **updated_at mutates between pages**, rows can jump across the cursor and duplicate or disappear. Seek keys should be **immutable over the scan window**, or paired with controlled snapshots/versions.

### 8.4. High-Water Marks Are Not Full Snapshots

A job can capture **max(enrollment_id)** at startup and scan only:

~~~sql
WHERE enrollment_id > :last_id
  AND enrollment_id <= :upper_id
~~~

This bounds the key range and prevents chasing endless tail inserts. Yet if:

- New records insert with IDs below `upper_id`.
- Rows inside the range are deleted or modified.
- A transaction commits late using a pre-allocated lower ID.

then high-water marks **do not** guarantee a single point-in-time snapshot. True consistent snapshots require isolation/snapshots, CDC, or versioning.

### 8.5. Cursor vs. Keyset Comparison Table

| Condition | Cursor streaming | Keyset paging |
|---|---|---|
| Single query over a long read | Fits if driver/DB support it | Many separate queries |
| Bounded app RAM | Yes, if driver truly streams | Yes, if each page releases after processing |
| Checkpoints per group | Harder across a long-running query/snapshot | Natural along seek keys |
| Short transactions | No if cursor holds one long transaction | One transaction per page possible |
| Data mutates between pages | Single-query snapshot depending on DB | Needs duplicate/skip protection |
| Multiple independent workers | Needs partitioned sources/cursors | Can split distinct ID/key ranges |

**Choose based on job duration, isolation, restartability, and DB load**, not merely whichever API looks shorter.

## 9. Memory Complexity of the Pipeline

Let:

- **N**: total source rows.
- **B**: rows per application batch.
- **F**: rows held by the driver fetch window, if truly windowed.
- **P**: batches allowed in flight concurrently.
- **R**: size of retained aggregate output or live sink state.

When managed properly, application buffer payload is roughly:

\[
M_{\mathrm{application\ buffers}}=O(P\times B\times\text{bytes/row}),
\]

plus **R**, metadata, and runtime overhead. Drivers add **O(F)** or internal buffers; this bound fails if the driver loads all N rows.

### 9.1. Columnar Buffer Footprint in the Example

With 3 columns (`long`, `long`, `int`) and B = 2,048, logical payload is ~40 KiB. With 8 concurrent workers each holding one batch, array payloads total ~320 KiB, **excluding all other overhead**.

If workers also retain relational objects or append batches to an unbounded list, that bound breaks.

### 9.2. Memory Cannot Stay Bounded If Output Scales with N

Computing an **average** needs only a handful of accumulators. Yet if the requirement is:

~~~text
Return all enrollmentIds where progress < 40.
~~~

then output size can scale with N. Collecting all IDs into one `List` before returning still scales memory with result count.

Options depending on contract:

- Stream results to a file or network with backpressure.
- Write chunks to a database or object storage.
- Return paginated results via cursor/keyset.
- Cap to Top-K if the business only wants a small subset.

You cannot "guarantee O(B) memory" for a task whose own output contract holds O(N) results in RAM.

## 10. Pushdown: When Not to Load Rows into Java at All

Simple relational operations should generally be tested in the database first.

### 10.1. Filtering and Projection

Avoid:

~~~sql
SELECT * FROM enrollments;
~~~

just to load everything and check `tenantId` in Java. Try:

~~~sql
SELECT enrollment_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND progress_percent < 40;
~~~

Filtering tenant in SQL enforces data scope, yet **does not replace application authorization**; verify the caller is permitted to access that tenant.

### 10.2. Aggregating at the Source

Instead of loading a million values just to compute AVG:

~~~sql
SELECT course_id,
       COUNT(*) AS enrollment_count,
       AVG(progress_percent) AS average_progress
FROM enrollments
WHERE tenant_id = :tenant_id
GROUP BY course_id;
~~~

The database can organize scans/indexes/aggregates far more efficiently than shipping every row to the app, especially when only a few courses return.

It is not automatically faster in every case: the DB may be overloaded, an analytical engine may exist, or logic may exceed SQL. Always benchmark.

### 10.3. When Java Kernels Have a Valid Reason to Exist

Examples:

- Running predictive models over numeric columns.
- Custom data format conversions before writing columnar files.
- Using Java libraries with algorithms absent from SQL.
- Integrating multiple non-DB sources after normalizing data.
- Stream-batching with custom backpressure requirements.

In those cases, **projection + bounded batch + kernel** is far cleaner than hydrating full entities and calling domain methods on each object.

## 11. Choosing a Batch Data Structure

### 11.1. List of Immutable DTOs

~~~java
record ProgressRow(long enrollmentId, long courseId, int progress) {}

List<ProgressRow> batch = new ArrayList<>(2048);
~~~

Pros: clear contracts, named fields, easy testing and debugging. Cost: allocating one DTO per row plus references in a `List`. For moderate batches, this can be **good enough and easier to maintain**.

### 11.2. Primitive SoA

~~~java
final class ProgressBatch {
    final long[] enrollmentIds;
    final long[] courseIds;
    final int[] progresses;
    int size;

    ProgressBatch(int capacity) {
        enrollmentIds = new long[capacity];
        courseIds = new long[capacity];
        progresses = new int[capacity];
    }
}
~~~

Pros: contiguous numbers, fewer per-row objects, clean kernel loops; can suit batch/SIMD processing.

Trade-offs:

- Must manually preserve **size** and cross-column alignment.
- Inserts/deletes/permutations must update every column.
- Debugging and business code can be less ergonomic than DTOs.
- Nullable fields need validity flags/bitmaps or separate representations.

### 11.3. AoS with Record Arrays

~~~java
ProgressRow[] rows = new ProgressRow[2048];
~~~

In Java 17, a record array still holds **object references**, not inline C-style structs. Records clarify models yet **do not turn into packed primitive SoA arrays automatically**.

### 11.4. Strings and Cold Metadata

If a kernel processes only progress, keep **displayName**, **notes**, and **avatarUrl** out of the batch. Display fields can be looked up by ID when needed or kept in a separate cold projection.

A large `String` column raises allocations, GC, and bandwidth; whether to include it depends on actual query needs.

### 11.5. Choose Using a Profiler

DTO projections are a solid default starting point. Move to self-managed SoA only when:

- Datasets are large and hot loops run frequently.
- CPU profiles show substantial indirection/allocation overhead.
- Kernels touch primarily a few primitive columns.
- ID/size invariants are clear and covered by tests.

Do not turn a monthly report into a complex buffer engine when the database query is the real bottleneck.

## 12. Concurrency and Backpressure Between Reader and Workers

A pipeline can pair one reader with multiple workers:

~~~text
Database cursor / page reader
           |
           v
   Bounded queue, max Q batches
       /       |        \
      W0       W1        W2
       \       |        /
         durable sink
~~~

If each batch holds B elements, the queue allows Q batches, and P workers each hold one batch, live payload scales near **(Q+P) × B × bytesPerRow**, excluding driver/metadata/outputs.

### 12.1. Who Owns a Batch?

An explicit ownership protocol:

1. Reader borrows an empty batch from a pool.
2. Reader populates **[0,size)** and validates contracts.
3. Reader **transfers ownership** of the batch to the queue.
4. Worker dequeues and becomes temporary owner per protocol.
5. Worker publishes results or writes to the sink.
6. Only after the worker **finishes completely** is the batch returned to the pool.

The reader **must never reset and overwrite** a batch immediately after enqueuing it. That causes use-after-return corruption silently without exceptions.

### 12.2. Backpressure

If the database reader produces 10,000 rows/sec while the sink consumes only 4,000 rows/sec, backlog grows by 6,000 rows/sec without throttling.

Solutions:

- Bound queues by both batch count and total bytes.
- When the queue fills, block or slow the reader instead of allocating endless batches.
- With keyset paging, pause cleanly between pages and close transactions.
- With server cursors, pausing the reader keeps the transaction open longer; watch DB impact.

### 12.3. Ordering and Results

When workers run in parallel, later batches can finish before earlier ones. For commutative addition on sufficiently wide integers, that is fine. However:

- Writing ordered files requires ordered reassembly/merging.
- Updating the same account/student requires keyed ownership.
- Floating-point sums in varying orders change rounding error.
- Checkpoints must never advance past uncommitted earlier batches.

**Adding workers does not preserve ordering contracts automatically.**

### 12.4. Do Not Share a ResultSet Across Threads Arbitrarily

`ResultSet`, `PreparedStatement`, and `Connection` have driver-specific lifecycles and thread-safety rules. Avoid having multiple workers call **rs.next()** or read/close the same `ResultSet` without explicit guarantees.

A cleaner design gives **one reader thread ownership of JDBC resources**, handing copied data batches to workers. Paying a boundary copy is often a worthwhile trade for clean ownership.

## 13. Transactions, Snapshots, and Consistency

Reading many rows does not mean reading one consistent snapshot.

### 13.1. One Long Query

In MVCC databases, a `SELECT` sees a statement- or transaction-level snapshot depending on isolation. With cursors, opening and fetching follow specific DB/driver rules.

Therefore:

- Pick isolation matching reporting contracts.
- Know whether queries see concurrent updates.
- Measure long-lived transaction impacts.
- Ensure ResultSets and transactions close promptly on completion or error.

**Never claim every database shares identical snapshot semantics.**

### 13.2. Pages in Separate Transactions

Suppose Page 1 reads S-01 at 40%; between pages S-01 updates to 80%; Page 2 sees a newer version.

With keyset paging on immutable IDs, each row may visit once under favorable assumptions, yet **the overall report still spans multiple points in time**.

If a report requires one consistent revision:

- Hold a snapshot transaction across the job if DB impact allows.
- Use an immutable/exported snapshot or versioned analytical projection.
- Define a cutoff/event sequence and query versioned data.

Match solutions to SLAs rather than blindly tolerating staleness or holding marathon transactions.

### 13.3. Reading from Replicas

Replicas experience **replication lag**. A job writing to the primary and immediately querying a replica may miss its own writes.

When read-your-writes or strong consistency is needed, pick the right read source and mechanism. Never leave data freshness implicit.

### 13.4. Per-Batch Commits Are Not a Whole-Job Transaction

Suppose 100 batches committed to a sink and batch 101 fails. No automatic transaction spans the whole job once earlier batches have committed.

Specify:

- Is partial success allowed?
- Are outputs staged and published by revision only once the entire job finishes?
- Can failed batches replay without duplicating side effects?
- Who cleans up incomplete outputs or marks the run FAILED?

**try-with-resources** closes JDBC resources safely, yet does not roll back external side effects already committed elsewhere.

## 14. Checkpoints and Resumability After Failures

For multi-hour jobs, bounded RAM alone is not enough. If a job crashes at row 8 million, the system must know **what committed** and **where to resume**.

### 14.1. Checkpoints Must Anchor to Durable Output

Suppose a job processes pages by enrollment ID:

~~~text
Page 1: IDs (0, 1000]       -> sink committed
Page 2: IDs (1000, 2000]    -> sink committed
Page 3: IDs (2000, 3000]    -> sink failed midway

Durable checkpoint = 2000
~~~

Never record checkpoint **3000** before the sink durably commits all corresponding data. Doing so lets resumes **skip unfinished rows**.

### 14.2. Minimal Safety Sequence

For each page:

1. Read rows in the keyset range.
2. Validate and transform into results.
3. Write results to the sink under a stable key/idempotency policy.
4. Wait for durable sink commit acknowledgment.
5. **Only then** advance the checkpoint to the page's final key.

If sink and checkpoint live in different stores, a failure window remains: sink commits, then process crashes before updating the checkpoint. On retry, that page replays.

**Thus accurate checkpoints alone do not provide exactly-once end-to-end.** Combine with idempotent writes, deduplication, or joint transactions.

### 14.3. Idempotency Keys

Design pattern:

~~~text
jobId + sourceVersion + enrollmentId
                     |
                     v
           unique output identity
~~~

If the job retries with the same idempotency key, the sink **upserts** or skips already-processed items instead of inserting duplicates.

This holds only when inputs and calculation versions stay consistent. If progress changed between runs under the same key, decide whether to **keep the older output, overwrite it, or create a new revision**.

### 14.4. Ordered Checkpoints with Parallel Workers

~~~text
Batch A: IDs 1–1000       [DONE]
Batch B: IDs 1001–2000    [RUNNING]
Batch C: IDs 2001–3000    [DONE]
~~~

Never jump the checkpoint to 3000 just because C finished. If B fails, rows 1001–2000 would be skipped on resume. For sequential checkpoints, advance only to the **contiguous committed prefix**, or track completion per batch independently.

### 14.5. Continuously Mutating Sources

Even with sound checkpoint logic, later pages can observe newer data than earlier ones. If an entire run requires **one snapshot**, define:

- Input snapshot/cutoff/version.
- How retries re-read the exact same snapshot.
- Snapshot lifetime relative to job duration.
- Handling of late writes carrying IDs below the checkpoint.

Against heavily mutating tables, **CDC, event sequences, or versioned snapshots** often beat scanning mutable tables with max-ID bounds.

## 15. In-RAM Batches Need Their Own Contracts

A **ResultSet** holds SQL-typed data, whereas compute cores expect normalized values.

### 15.1. Validate at the Loading Boundary

For each row:

- Is the ID valid and unique by business key?
- How are nullable values represented?
- Is progress within 0–100?
- Which timezone/unit do timestamps use?
- Are monetary fields fixed decimal rather than float?
- Do Strings respect length and content rules?

Once loaded, kernels can rely on **validated invariants** without repeating heavy checks inside every tiny inner operation once a trusted boundary enforces them.

### 15.2. Primitives vs. Wrappers

~~~java
int[] progresses = new int[batchSize];
~~~

avoids an **Integer object per element**. By contrast:

~~~java
List<Integer> progresses = new ArrayList<>();
~~~

holds wrapper references and triggers boxing/unboxing.

**Do not equate autoboxing with guaranteed new allocations every time:** `Integer` caching and JIT escape analysis can alter allocation counts. Measure actual allocations.

### 15.3. Modeling Nullables with Validity Bitmaps

If progress can be missing, storing **0** in `int[]` fails when 0 legitimately means "zero progress."

Representation:

~~~text
progress[]  int[B]       [0, 75, 0, 100, ...]
valid[]     boolean[B]   [T, T, F, T,   ...]
~~~

Slot 2 is marked **invalid/missing**, while slot 0 represents real 0 progress.

A **BitSet** can cut validity footprint on large sets if worthwhile; `BitSet` itself is still a heap object with access overhead.

### 15.4. Units and Schema Evolution

A column named **duration** might store seconds or milliseconds. On batch ingestion, normalize to one explicit unit:

~~~text
database duration_ms (BIGINT)
           |
           v
batch.durationMillis[] (long)
~~~

If legacy schema versions stored seconds, legacy adapters must convert with overflow checks; never let kernels guess units from magnitudes.

### 15.5. Phase-Immutable Input Batches

Once a batch is handed to a kernel, the reader must not touch it until the kernel finishes. When writing outputs:

~~~text
InputBatch (read-only during phase)
              |
              v
        Transform kernel
              |
              v
OutputBatch (separate owner, writes only assigned range)
~~~

This is far easier to test than two tasks mutating one shared array without ownership rules.

## 16. Mixing ORM, JDBC, and Projections Pragmatically

A team does not have to choose "everything JPA or everything hand-written SQL."

### 16.1. Three Layers Can Coexist

~~~text
Domain command path:
  JPA/Hibernate entities -> validate business rules -> transactional write

Read-model path:
  JPA DTO projections / JdbcTemplate -> API DTO

Data-processing path:
  JDBC cursor / keyset pages -> primitive batches -> pure kernels
~~~

Each layer has clear boundaries and shares **logical models, IDs, and data contracts**, without sharing physical representations.

### 16.2. When JPA DTO Projections Are Enough

Often worth trying when:

- Single-read datasets are modest.
- Only scalar fields are needed and JPQL syntax is preferred.
- JPA infrastructure and solid query plans already exist.
- DTO allocations are outside hot bottlenecks.

Verify generated SQL, query counts, persistence-context behavior, and batch/stream semantics.

### 16.3. When JDBC Projections Are Worth Trying

- Reading huge datasets with only a few columns.
- Needing tight control over `SELECT`, `ORDER BY`, `fetchSize`, or cursors.
- Decoding straight into primitive arrays/columnar buffers.
- Needing neither lifecycle hooks nor per-row association mapping.

Trade-off: manually managing SQL, mappings, nulls, transactions, errors, and schema migration compatibility.

### 16.4. JdbcTemplate and RowMapper

In Spring JDBC projects, **JdbcTemplate** manages Connection/Statement lifecycles and maps rows. Still:

- Collecting every row into one giant **List** still scales memory with N.
- Calling list-returning APIs is not automatically bounded.
- Check driver fetch/transaction settings just as in raw JDBC.
- Per-row DTOs via `RowMapper` allocate, which can be fine for moderate batches.

**Frameworks cannot enforce bounded memory if the output contract asks for the whole dataset.**

### 16.5. When Keeping ORM Entities Makes Sense

When a user edits one enrollment with business invariants, optimistic locking, Course associations, and small transactions, ORM entities cut boilerplate and help guard correctness.

**Data-Oriented Programming is not a ban on ORMs**—it is choosing representations to fit the computation.

## 17. Indexes and Query Plans Must Support the Batch Reader

Optimizing Java alone fails if the database scans billions of rows to return one small page.

### 17.1. Indexing for the Access Path

Query:

~~~sql
SELECT enrollment_id, course_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND enrollment_id > :last_seen
ORDER BY enrollment_id
LIMIT :page_size;
~~~

An index **(tenant_id, enrollment_id)** is a sensible candidate to range-scan within a tenant. In PostgreSQL, if workload fits, consider covering projected columns with **INCLUDE**:

~~~sql
-- PostgreSQL illustration, not mandatory DDL.
CREATE INDEX enrollments_tenant_id_seek_idx
ON enrollments (tenant_id, enrollment_id)
INCLUDE (course_id, progress_percent);
~~~

Evaluate new indexes against existing primary keys/indexes. If an existing index already serves well, adding a near-duplicate wastes storage and adds write amplification.

### 17.2. Inspect Execution Plans

In PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT enrollment_id, course_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND enrollment_id > :last_seen
ORDER BY enrollment_id
LIMIT 2048;
~~~

**EXPLAIN ANALYZE executes the SELECT query.** Take care on side-effecting statements, as EXPLAIN ANALYZE executes writes too.

Inspect:

- Estimated vs. actual rows.
- Index scans, sequential scans, sorts, loops.
- Buffer hits/reads and I/O where shown.
- Planning and execution times.
- Rows filtered vs. rows returned.

### 17.3. Do Not Index Every Column Mechanically

More indexes inflate INSERT/UPDATE/DELETE costs. If a batch reader runs nightly while OLTP updates continuously, a heavy new index can raise write latency more than it helps reports.

Consider separate exports/analytical projections when analytical workloads clash with OLTP.

### 17.4. Sorting by Monotonic Keys

If `enrollment_id` is a random `BIGINT`, numeric keyset paging still works, yet page locality and insert patterns differ from sequential IDs. To improve locality by tenant/time, measure actual index/page behavior.

Never corrupt business identifiers just to get pretty physical ordering; use a constrained/versioned secondary scan key if needed.

## 18. Batch Processing Files Without an ORM

Sources need not be databases. Similar pipelines read files:

~~~text
CSV/JSON Lines/Parquet/Arrow
             |
             v
       Reader/Decoder
             |
             v
      Bounded batches
             |
             v
  Validate -> SoA -> kernel -> sink
~~~

### 18.1. CSV / JSON Lines

Stream records instead of reading entire files into RAM:

- Enforce per-row/per-document byte limits.
- Use parsers with explicit encoding/escaping contracts.
- Validate schemas, nulls, and types.
- Process chunks and release references afterward.

A single malformed gigabyte-long JSON line can still OOM if a line reader buffers the whole line. **Bounded row count does not replace bounded row bytes.**

### 18.2. Parquet

Parquet stores data by column and row group. Readers select only needed columns and read by row group/batch, leveraging compression and metadata pruning.

Still measure reader behavior, schema evolution, dictionaries, decompression buffers, and lifecycles. Parquet files do not provide transactions or consistent snapshots across concurrently changing file sets.

### 18.3. Arrow

Arrow provides columnar layouts useful for exchanging batches between analytical engines. Primitive/validity buffers suit columnar kernels.

**Arrow does not guarantee zero-copy everywhere.** Serialization, compression, endianness swaps, or JVM/native boundaries can still copy.

With off-heap or pooled buffers, manage **reference counting/close/leases** per API contracts. Returning a buffer to the pool while consumers still read it remains a lifetime bug.

### 18.4. Do Not Materialize Whole Files as ORM-Like Object Graphs

A parser should not turn a 100-million-record file into 100 million linked objects in a `List`. Stream in bounded batches to validate, transform, and write out.

## 19. Locality, ECS, and SIMD After Loading Batches

### 19.1. AoS vs. SoA

A record collection:

~~~text
Row0: [id0 | course0 | progress0]
Row1: [id1 | course1 | progress1]
Row2: [id2 | course2 | progress2]
~~~

fits when processing touches the whole row.

SoA:

~~~text
ids[]        [id0 id1 id2 ...]
courses[]    [c0  c1  c2  ...]
progress[]   [p0  p1  p2  ...]
~~~

favors kernels scanning **progress[]**, filtering by course, or vectorizing uniform math.

### 19.2. ECS: Components as Data Selection

In ECS, MovementSystem needs entities with Position and Velocity; DamageSystem needs Health. Like `SELECT`ing needed columns, systems query matching component chunks.

~~~text
Archetype Position + Velocity
  Chunk 0: position[] + velocity[]
  Chunk 1: position[] + velocity[]
~~~

When loading chunks from storage:

- Keep Entity ID → chunk/slot mappings consistent.
- Prevent structural add/remove mutations from invalidating active views.
- Enforce phase-based read/write ownership across systems.
- Publish chunks only after all columns load and validate.

### 19.3. SIMD After Data Normalization

Vector kernels on `int[]`/`float[]` process multiple lanes and handle tails via scalar code or masks. SIMD requires:

- Contiguous, compatible layouts.
- Uniform independent operations.
- Validated ranges and clean data.
- Runtime/JDK/CPU actually supporting vector paths.

**Loading via JDBC does not magically enable SIMD.** Loading, parsing, and repacking can cost more than the compute kernel.

### 19.4. Do Not Retain All Batches If Output Is Scalar

When kernels feed accumulators and release batches, peak memory stays low. When full output sorting by progress is required, consider:

- Top-k heaps if only the top k items are needed.
- External merge sorts if full datasets exceed RAM.
- SQL `ORDER BY` or an analytical engine where suitable.

Pick algorithms from **output contracts and data limits**, instead of collecting everything into a `List` just to sort.

## 20. Errors, Timeouts, Cleanup, and Database Resources

A multi-hour reader can encounter:

- SQL timeouts or network resets.
- Driver failures fetching the next page.
- Schema violations or unexpected NULLs.
- Full disks at the sink.
- Job cancellation/shutdowns.
- Database restarts or failovers.
- Concurrent source mutations mid-scan.

### 20.1. Try-with-resources

In Java, use:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    // Read and process in batches.
}
~~~

to close resources cleanly on scope exit, including on exceptions. For parameterized SQL, **bind parameters before `executeQuery`** as shown in Section 6; this snippet omits parameters merely to illustrate resource-closing structure.

### 20.2. Timeouts

**Statement.setQueryTimeout(seconds)** sets a JDBC execution limit, yet cancellation/timeout enforcement varies by driver and DB. Also verify:

- Network/socket timeouts.
- Transaction timeouts.
- Database server limits.
- Thread cancellation responsiveness.
- Connection/cursor cleanup after timeouts.

Never assume a query timeout rolls back external sinks or stops every worker thread automatically.

### 20.3. Connection Pools

A long-lived cursor ties up one pool connection. Opening 50 cursor jobs on a 20-connection pool starves interactive APIs.

Set **connection budgets** for batch jobs, limit job concurrency, and monitor pool usage. Multi-page jobs can use short transactions, weighing query overhead and cross-page consistency.

### 20.4. Do Not Mask Original Exceptions

When rollback or `close` fails too, preserve the root cause and attach cleanup failures as suppressed exceptions/logs. Section 6 uses **addSuppressed** on rollback errors.

In production, log context like **job ID, tenant, and page/cursor** while omitting sensitive payloads and credentials.

### 20.5. Pool Cleanup After Returning Connections

With a pooled `DataSource`, calling `connection.close()` normally returns the connection to the pool rather than closing the TCP socket immediately. The pool may reset `readOnly`, `autoCommit`, isolation, or session state.

Understand your pool's contract; never assume custom session settings reset automatically across all libraries.

## 21. Data Security and Access Control

Batch readers touch far more rows than single-record APIs, magnifying scope mistakes.

### 21.1. Tenant Scoping

A job for tenant T-01 **must never** drop tenant filters "to scan faster," unless it is a privileged system-wide job with explicit controls.

Separate:

- **Authentication/authorization:** who may read which data?
- **SQL filters:** restrict query scope cleanly.
- **Auditing:** who ran which job, when, and on what source?

Never treat **`WHERE tenant_id = ?`** as a substitute for full authorization.

### 21.2. PreparedStatement and SQL Injection

Bind `tenantId`, `lastId`, and filter values as parameters rather than concatenating untrusted input into SQL strings.

Table/column names cannot usually be bound as value parameters; if dynamic identifiers are needed, enforce allowlists and DB-safe quoting.

### 21.3. Load Only Needed Fields

If a report computes progress stats, omit **name, email, notes, and personal_metadata** from `SELECT`. Beyond performance, this keeps sensitive PII out of RAM, logs, scratch files, and sinks.

### 21.4. Buffers and Sensitive Data

**batch.reset()** resets `size` without wiping underlying bytes. Inside the same JVM, buffers get reused. If security policies mandate clearing sensitive memory, implement explicit zeroization while recognizing JVM/GC limitations.

Never make absolute claims like "zeroing a Java array guarantees no copies exist in the process"; compilers, drivers, and serializers may retain copies.

## 22. Testing Batch Reader Correctness

Before benchmarking, verify boundaries and invariants.

### 22.1. Dataset Sizes

- **0 rows:** batch skips cleanly; `Summary.rows = 0`.
- **1 row:** verify ID and progress mapping.
- **B−1 rows:** remainder handled cleanly at cursor end.
- **B rows:** exact single full batch.
- **B+1 rows:** one full batch plus one 1-row remainder batch.
- **2B rows:** no dropped rows across batch boundaries.
- **Large N:** app memory stays sublinear in N when configured bounded.

### 22.2. Boundary Values

- Progress = **0** and **100** are valid.
- Progress = **−1**, **101** must fail per contract.
- SQL NULL on primitive columns caught via **wasNull**.
- Invalid enrollment or course IDs trigger clear errors.
- Malformed rows never silently become progress 0.

### 22.3. Ordering and Alignment

Suppose rows:

~~~text
id=10, course=2, progress=30
id=11, course=3, progress=90
~~~

After loading:

~~~text
enrollmentIds[] = [10, 11]
courseIds[]     = [ 2,  3]
progresses[]    = [30, 90]
~~~

Verify index i aligns across all columns, and subsequent batches never read stale values outside **[0,size)**.

### 22.4. Baseline Comparison

Verify a small hand-calculated set:

~~~text
progress: 0, 20, 39, 40, 100

rows = 5
sum = 199
behindCount (progress < 40) = 3
average = 39.8
~~~

Compare Java `Summary` against an equivalent SQL aggregate on the same snapshot. If source data mutates between runs, discrepancies reflect read timing rather than algorithm bugs.

### 22.5. Failures and Cancellation

Test:

- SQL error partway through `ResultSet`.
- Consumer throwing after the first batch.
- Sink committing before checkpoint write fails.
- Timeout or connection drop mid-fetch.
- Retrying a page already committed to the sink.
- Two workers finishing batches out of order.
- Concurrent updates/deletes during keyset paging.

Verify resources close cleanly and **checkpoints never exceed committed output**.

## 23. Benchmarking: Separate DB, Network, and JVM Improvements

A fair comparison evaluates four paths:

| Option | Representation | Loading path | What it measures |
|---|---|---|---|
| A | Managed ORM entities | Large query or current setup | System baseline |
| B | JPA DTO projections | Needed columns only; paging/batch | Gains from skipping entity hydration |
| C | JDBC DTO rows | Bounded cursor/keyset | Gains from direct read path |
| D | JDBC primitive SoA | Bounded cursor/keyset + kernel | Gains from layout / fewer per-row objects |

When a task only needs an aggregate the database handles well, include:

| Option | Representation | Loading path | What it measures |
|---|---|---|---|
| E | SQL aggregate | One row or small groups | Network and app-processing reduction |

### 23.1. Key Metrics

| Metric | Meaning |
|---|---|
| End-to-end duration | Query, fetch, convert, kernel, sink, and cleanup combined |
| Rows/s, bytes/s | Effective workload throughput |
| SQL queries/round-trips | Catches N+1 or unoptimized fetching |
| Network bytes | Unused columns and serialization overhead |
| Database CPU/I/O | Checks pressure shifted between Java and DB |
| Rows examined/returned | Verifies selectivity and indexes |
| Live heap / allocation rate | App object and GC pressure |
| GC pauses and p95/p99 | Latency distribution impact |
| Peak RSS/direct memory | Captures native/driver buffers too |
| Cursor/transaction age | Cost of long-held DB resources |
| Queue depth, batch age | Backpressure and consumer speed |
| Sink lag/checkpoints | Recoverability and freshness |

### 23.2. Keep Problems Equivalent

Never compare reading **full entities and running 10 business rules** against computing a bare `AVG` and claim "JDBC is 100x faster than ORM."

To isolate costs fairly:

- Use identical inputs and filter predicates.
- Enforce identical null, range, snapshot, and ordering rules.
- Publish identical outputs.
- Measure **load**, **transform**, and **write** separately alongside the total.
- Align warm/cold cache states and DB load.

### 23.3. Warmup and JVM Measurements

JIT compilation, GC, connection pools, and DB buffer caches skew initial runs. Microbenchmarks can use **JMH**, yet JDBC benchmarks must model DB load, transactions, and network rather than isolating one Java method.

When tuning batch sizes, look beyond averages—check p95/p99, peak memory, and transaction duration.

### 23.4. Parameter Grid

Test illustrative ranges:

~~~text
Application batch B: 256, 1,024, 4,096, 16,384 rows
JDBC fetchSize F:   256, 1,024, 4,096 rows
Concurrent workers: 1, 2, 4, 8
Dataset N:         10k, 1M, 20M rows
~~~

Not every combination is valid or worth running; pick ranges from RAM, CPU, DB, and SLA limits. These figures are **not recommended optima**, just an experimental grid.

### 23.5. Do Not Over-Optimize by Row Count Alone

A row might carry 20 numeric bytes or 2 MiB of JSON. Buffering 2,048 rows has completely different memory demands in each case.

Bound both **row count** and **byte count** when row sizes vary. Fixed-width primitive batches make payload footprints predictable.

## 24. Scenario Decision Table

| Scenario | Loading approach to try | Key notes |
|---|---|---|
| API reading/editing one enrollment | ORM entity or DTO | Transactions, permissions, and domain logic |
| List of 50 enrollments | DTO projection with LIMIT | Skip entity graphs when unneeded |
| 10M rows computing AVG | SQL aggregate | Measure DB load and freshness |
| 10M rows running custom Java math | JDBC cursor + bounded SoA | Fetch policy, transaction age, GC |
| Multi-hour resumable job | Keyset pages + durable checkpoints | Snapshots, idempotency, last committed key |
| Monthly report from huge history | Partitioned columnar files/analytical store | Schema evolution, late data, snapshots |
| ID lookups + frequent updates | Row-oriented/indexed OLTP source | Avoid long analytical transactions |
| Hot numeric kernel repeated often | Primitive SoA/chunks, possibly SIMD | Count layout conversion cost |
| Multiple workers reading one source | Key/range partitioning, bounded queues | Ownership, skew, connection budgets |
| Data with real SQL nulls | Primitives + validity or nullable DTOs | Never substitute 0 for null |
| Huge output sets | Streaming/paged sinks | Never buffer all outputs in RAM |
| Reports needing consistent snapshots | Transaction snapshots or immutable projections | Never call unpinned keyset pages a single snapshot |

## 25. Common Mistakes

### 25.1. "`setMaxResults(1000)` Means the Whole Table Is Handled"

False. It caps a single query. Design stable paging/cursors to walk the whole set.

### 25.2. "`setFetchSize(1000)` Guarantees Only 1,000 Rows in RAM"

False. It is a driver hint; driver and DB decide actual buffering. Check specifics and measure.

### 25.3. "Calling `.stream()` on an ORM Never Retains Entities"

Not guaranteed. Streamed queries and persistence contexts/driver buffers can still retain state depending on provider and usage. Verify lifecycles and memory.

### 25.4. "Switching ORM to JDBC Automatically Makes It Fast"

False. Query plans, network, indexes, schemas, batch sizes, and outputs still govern total runtime. Raw JDBC adds maintenance cost with little gain on small datasets.

### 25.5. "Load Every Row Just to Sum"

Suboptimal when the database handles `GROUP BY/AVG/COUNT` efficiently. Test pushdown first.

### 25.6. "Large `OFFSET` Is Just Like a Small `LIMIT`"

False. `OFFSET` may scan and discard many rows and suffer duplicates/skips on mutating tables.

### 25.7. "Keyset Automatically Guarantees a Consistent Snapshot"

False. It seeks by key; rows can still update/delete/insert between pages.

### 25.8. "After Resetting a Batch, Workers Can Still Use the Old Version"

False. Reused buffers overwrite contents. Enforce completion leases, copies, or explicit ownership.

### 25.9. "`ResultSet.getInt() = 0` Means the Row Stores Zero"

Not necessarily. SQL NULL can also return primitive 0; check **wasNull()**.

### 25.10. "Record DTOs Are Inline Packed Structs"

Not in Java 17. Record arrays store object references; primitive SoA arrays have a different layout.

### 25.11. "Larger Batch Sizes Are Always Better"

False. Huge batches inflate working sets, startup latency, peak memory, and lock/resource hold times. Tiny batches add round-trips and overhead.

### 25.12. "More Workers Give Linear Speedup"

False once DB, network, memory bandwidth, or sinks saturate. Extra workers also burn connections and add contention.

### 25.13. "Checkpointing the Last Read ID Is Enough"

False. Anchor checkpoints to the **last durably committed output ID**, especially when batches finish out of order.

### 25.14. "Select Unused Columns Just in Case"

False. Extra fields increase I/O, network, parsing, and data-exposure risk. Project strictly by contract.

### 25.15. "One Successful Batch Means the Whole Job Is Atomic"

False. Prior batches may already have written durable outputs. Design partial-success, transaction, or idempotency policies.

## 26. Practical Implementation Workflow

1. **Specify query goals:** filters, outputs, sorts, joins, aggregates, and freshness/consistency.
2. **Identify source of truth:** tables/entities/files and stable logical IDs.
3. **Try pushdown:** can SQL or an analytical engine compute it?
4. **Minimize columns:** avoid `SELECT *` and unneeded ORM relations.
5. **Pick access paths:** indexes, partitions, `ORDER BY`/keyset, or server cursors.
6. **Pick loading strategy:** DTO projections, JDBC streaming, keyset pages, or columnar files.
7. **Define batch contracts:** capacity, null flags, ID alignment, ownership, mutation scope.
8. **Pick processing units:** row, chunk, keyed partition, or whole set.
9. **Budget memory:** batch bytes, fetch buffers, queues, workers, outputs.
10. **Design consistency:** transactions, snapshots/cutoffs, replica lag, versions.
11. **Design error handling and resume:** post-sink checkpoints, idempotency, cleanup, rollbacks.
12. **Test on small sets:** exact counts, no duplicates/skips, null/0, B boundaries, keysets.
13. **Benchmark on representative data:** latency, throughput, DB load, network, heap, GC, RSS.
14. **Monitor in production:** queue depth, batch age, query plans, transaction age, checkpoint lag.
15. **Keep the simplest design meeting SLAs:** never introduce complex native/SoA layers when DTO projections suffice.

Sustainable architectures commonly keep **ORMs for transactional paths needing rich domain behavior** and use **dedicated data-loading paths for bulk queries/transforms**, with clean boundaries between them.

## 27. Practice Exercises

### Exercise 1. Over-Fetching Columns

A job needs only **student_id** and **progress_percent**, yet runs `SELECT *` on a table with over 50 columns.

**Question:** Which unnecessary costs can arise?

**Hint:** I/O, network bytes, deserialization, heap/GC, and wider exposure of sensitive fields.

### Exercise 2. ORM Hydration and Lazy Loading

A loop loads 500,000 `EnrollmentEntity` instances and calls **e.getCourse().getTitle()**.

**Question:** What risk arises if `Course` is lazy-loaded?

**Hint:** Can trigger N+1 queries depending on mapping/cache/provider. Consider narrow projections/joins or suitable batch fetching.

### Exercise 3. Do DTOs Eliminate All ORM Costs?

A JPA query uses constructor projection to return `ProgressRow` instead of `EnrollmentEntity`.

**Question:** Which costs does it remove, and which costs remain?

**Hint:** Avoids managed entities and association hydration, yet still allocates DTOs/Lists and pays query, mapping, and paging costs.

### Exercise 4. Distinguishing fetchSize and batchSize

The driver fetches 1,024 rows/round-trip while the Java kernel processes 256 rows at a time.

**Question:** Is having two different numbers a design flaw?

**Answer:** No. Fetch size tunes driver–DB I/O, while batch size tunes RAM/kernel compute. Measure both layers separately.

### Exercise 5. Buffer Payload Calculation

A batch holds 4,096 rows, each with two `long`s and one `int`.

**Answer:** \(4096\times(8+8+4)=81{,}920\) logical payload bytes, excluding array headers, driver buffers, and metadata.

### Exercise 6. SQL NULL Fields

In JDBC, **getInt("progress_percent")** returns 0.

**Question:** Does that prove the source stores 0?

**Answer:** No. Call **wasNull()** immediately after `getInt`.

### Exercise 7. Batch Remainders

Given B = 1,024 and N = 2,050 rows.

**Question:** How many batches run, and what size is the final batch?

**Answer:** Two full batches (2,048 rows) and one remainder batch of 2 rows; three batches total.

### Exercise 8. Why Skip Loading Full Entities?

A kernel only sums progress across all enrollments in a tenant.

**Question:** Which option should you test before writing a JDBC loop?

**Hint:** SQL `SUM/COUNT/AVG` pushdown, checking query plans and freshness requirements.

### Exercise 9. Does `setFetchSize` Prevent OOM?

An app calls **setFetchSize(100)**, yet the driver still buffers all results in memory.

**Question:** What should be done?

**Hint:** Check driver docs/cursor requirements, memory profiles, network, and transactions; switch to keyset paging if appropriate.

### Exercise 10. `OFFSET` and Mutating Data

Page 1 reads rows 1–100; a new row inserts at the start of the sort order before page 2 uses `OFFSET 100`.

**Question:** What goes wrong?

**Hint:** Rows shift positions and get re-read or skipped. Keyset seeking by a stable key cuts position-shift errors yet does not create a snapshot.

### Exercise 11. Non-Unique Sort Keys

Many rows share the same **updated_at**. A job checkpoints only the timestamp.

**Question:** Why can rows be lost?

**Hint:** Resuming with `updated_at > last_time` skips remaining rows sharing that timestamp. Use a composite key and account for mutating `updated_at`.

### Exercise 12. High-Water Marks

A job captures `MAX(enrollment_id)` at start and keyset-pages up to that upper bound.

**Question:** Does this prove all pages come from one snapshot?

**Answer:** No. Existing rows can update/delete and in-flight transactions can commit late with lower IDs; use snapshots/versions for true point-in-time reads.

### Exercise 13. Bounded Queues

A reader emits 10,000 rows/s, the sink handles 4,000 rows/s, and the queue is unbounded.

**Question:** How big does the backlog grow in 1 minute?

**Answer:** \( (10{,}000-4{,}000)\times60=360{,}000 \) rows, assuming steady rates. Use bounded queues/backpressure.

### Exercise 14. Use-After-Return

A reader enqueues a `Batch` for a worker, then immediately calls **batch.reset()** and overwrites it with the next page.

**Question:** What bug is this?

**Hint:** The worker reads overwritten bytes. Transfer buffer ownership, await completion, or copy per contract.

### Exercise 15. Checkpoints Ahead of Commits

Batch A (IDs 1–1000) succeeded, B (1001–2000) is running, and C (2001–3000) succeeded.

**Question:** Can the checkpoint advance to 3000?

**Answer:** No if resuming from a single contiguous watermark. Advance only to 1000 until B commits, or track per-batch states individually.

### Exercise 16. Exactly-Once

A sink commits a page, then the process crashes before saving the checkpoint.

**Question:** What happens on retry and what mechanism is needed?

**Hint:** The page replays a second time; use idempotency keys, upserts/dedup, or transactional protocols with proper guarantees.

### Exercise 17. Misaligned SoA

A worker sorts **progresses[]** without applying the same permutation to **enrollmentIds[]** and **courseIds[]**.

**Question:** Which invariant breaks?

**Hint:** Columns at index i no longer describe the same row.

### Exercise 18. DTO vs. SoA

One screen reads 40 rows to display full details. One job processes 20 million progress numbers daily.

**Question:** Which representation fits each best?

**Hint:** Screen: DTO/ORM; huge job: DB aggregate or bounded JDBC + primitive SoA if a Java kernel is truly needed.

### Exercise 19. Connection Pools

An app has a 16-connection pool yet runs 16 multi-hour cursor jobs concurrently.

**Question:** Operational risk?

**Hint:** Interactive APIs starve for connections while long transactions hold DB resources. Cap job concurrency or consider keyset pages.

### Exercise 20. Sensitive Data

A job computing progress stats selects **email**, **phone**, and **notes** for every student.

**Question:** Why is this more than a performance bug?

**Hint:** Pulls sensitive PII into RAM, logs, and temp files, increasing privacy risk. Project minimal columns and enforce tenant scoping.

### Exercise 21. Boundary Data Testing

Given progress values 0, 20, 39, 40, and 100, with behind defined as **< 40**.

**Answer:** `behindCount = 3`, `count = 5`, `sum = 199`, `average = 39.8`.

### Exercise 22. SQL Aggregates vs. Java Kernels

A team reports JDBC code is 5x faster than ORM, without comparing against SQL `GROUP BY`.

**Question:** Which benchmark comparison is missing?

**Hint:** Compare against pushed-down SQL aggregation under the same contract, measuring DB load, transfer, and total time.

### Exercise 23. Null Bitmaps

A table has 15% NULL progress values, while 0 is valid.

**Question:** Which primitive layout preserves that distinction?

**Hint:** `int[]` paired with `boolean[]`/`BitSet` validity, or nullable DTOs on small sets; define missing semantics clearly.

### Exercise 24. Snapshots vs. Freshness

A report must reflect data exactly as of 00:00, yet a keyset job pages from 00:00 to 01:00 while rows mutate.

**Question:** Why is a stable seek key insufficient?

**Hint:** Row values can change between pages; proper snapshots/versions/cutoffs are needed.

### Exercise 25. Benchmark Plans

You switch from **`List<EnrollmentEntity>`** to **JDBC → SoA**, yet measure only the array summation loop.

**Question:** What else must be measured?

**Hint:** Query plans, statement counts/N+1, fetch/network, mapping, allocations, GC, transaction age, sink writes, checkpoints, and end-to-end latency.

### Exercise 26. Single Source of Truth

A batch job updates a materialized report, while another service edits the same report with different logic.

**Question:** Risks and proper design?

**Hint:** Conflicting projections; establish one source of truth, one derivation rule, versioning/idempotency, and rebuild capability.

## Summary

**Batch-loading data into memory without depending on the entire ORM model** means keeping clear boundaries between **source data, query paths, and compute representations**. ORMs remain valuable for transactional workflows, yet scanning large volumes usually needs only a narrow column projection, a bounded read path, and batches the application explicitly owns.

For correct, resilient pipelines, distinguish **JDBC fetch size, server cursors, LIMIT/OFFSET, keyset pagination, and processing batches**. Fetch size does not guarantee bounded memory; keyset paging does not create snapshots; multiple workers do not preserve order; checkpoints are safe only after durable sink commits and proper idempotent retries. Loaded data must preserve invariants over **IDs, row alignment, nulls, ranges, ownership, and publication boundaries**.

In **DATA_ORIENTED_PROGRAMMING**, try **filtering/aggregating at the source** first, then use DTOs or chunked primitive SoA arrays when Java-side kernels are justified. Use hot/cold separation, batching, ECS, and SIMD according to workloads, while measuring queries, network traffic, layout conversions, GC, sinks, and snapshots end-to-end. **Pick the smallest read path honoring the contract; stream in bounded batches, release resources cleanly, and optimize only when measurements on real systems confirm the win.**
