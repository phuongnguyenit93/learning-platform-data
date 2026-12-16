# Choosing Contracts Returning Snapshots, Views, or Streams

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **snapshots**, **views**, and **streams** by what the caller can observe.
- Explicitly define guarantees for **consistency point**, **mutability**, **ordering**, **lifecycle**, **reusability**, and **error handling**.
- Design APIs that return stable data without accidentally leaking mutable system state.
- Choose between returning a complete collection, a live slice of data, paginated results, or an incrementally consumed stream based on scale and access pattern.
- Analyze how copying, allocation, memory locality, batch processing, and consumer backpressure impact API design choices.

This lesson belongs to the **Data APIs** chapter of **DATA_ORIENTED_PROGRAMMING**. Data-oriented thinking does not require all data to stay immutable forever or every API to return an array. What matters is **expressing explicit contracts, curbing hard-to-control mutable state, and separating processing from data storage**. The three return forms here address three distinct needs: working against a fixed version, observing a live source, or processing incrementally arriving data.

## 1. Same Data, Three Different Expectations

Suppose a learning platform manages courses:

- A reporting page needs the course list as of the moment report generation started. If courses are added afterward, the report must still reflect the same version.
- An admin screen needs to inspect the current catalog state on each open or refresh.
- An export job needs to read millions of course rows without holding the entire dataset in memory at once.

If a method is simply named **getCourses()**, callers do not know which expectation it fulfills. The API must state clearly **what data is returned and whether those values can change, how many times they can be read, whether resources must be closed, and whether everything is materialized up front**.

One way to separate the semantics:

| Form | Caller's question | Core guarantee |
|---|---|---|
| **Snapshot** | "Give me the state at a specific point." | Contents of the locked version per contract |
| **View** | "Give me a way to observe the source data." | Results may depend on source state when read |
| **Stream** | "Give me elements as I consume them." | Emission semantics, lifecycle, ordering, and mid-read errors |

**Do not infer the form solely from the return type**. A **List** can be a snapshot, an unmodifiable view, or a mutable list. A **Stream** can likewise be backed by a stable snapshot or a mutating source. The contract must define semantics, not just name a type.

## 2. Six Core Questions When Designing a Contract

Before choosing snapshot, view, or stream, answer:

1. **Consistency:** Does a single call observe data at one point in time, across multiple points, or with no consistency guarantee?
2. **Ownership and mutability:** Can the caller mutate the result? Can another party mutate the source and change what the result shows?
3. **Completeness:** Is the result loaded in full, a window into a source, or arriving incrementally?
4. **Ordering:** Is an ordering guaranteed? If so, by which key or criterion?
5. **Lifecycle:** Can the result be reused multiple times? Must resources be closed, unsubscribed, or time-bounded?
6. **Errors and backpressure:** Can errors occur on return or mid-read? What does the producer do if the consumer is slow?

Beyond these six points, specify **element types**, optional fields, missing-value semantics, validation constraints, and pagination rules. That forms the shared data contract across all three options.

## 3. Snapshot: Returning a Version of the Data

A **snapshot** is a result representing state pinned to a specific point or version. When the source changes after the snapshot is taken, the published snapshot's contents do not change in a way that violates that guarantee.

For example, a monthly report needs course prices at the data-cutoff timestamp. If prices are edited while the report runs, results computed from a valid snapshot remain based on the chosen state.

### 3.1. Structural Copying to Capture State

In Java 17:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("C-101", "C-102"));
List<String> snapshot = List.copyOf(source);

source.add("C-103");

System.out.println(source);   // [C-101, C-102, C-103]
System.out.println(snapshot); // [C-101, C-102]
~~~

**List.copyOf** produces an unmodifiable result matching the elements and order at call time. Subsequent structural changes to the source list do not affect the snapshot. The API may reuse a compatible input structure in some cases; **guarantees must rest on semantics, not on assuming a fresh object allocation**.

However, such copying is usually **shallow**. It does not automatically copy mutable element objects:

~~~java
StringBuilder title = new StringBuilder("Data");
List<StringBuilder> source = new ArrayList<>(List.of(title));
List<StringBuilder> snapshot = List.copyOf(source);

title.append(" advanced");
System.out.println(snapshot.get(0)); // Data advanced
~~~

Because both lists reference the same **StringBuilder**, observable content still changes. For a snapshot to be genuinely stable across the domain data, use **immutable elements**, convert elements to value types, or copy mutable sub-levels per an explicit policy.

### 3.2. Capturing One Consistent Version Under Concurrency

**Simply calling List.copyOf does not produce an atomic snapshot**. If another thread mutates the source list during copying, the program needs a consistency mechanism: locking, ownership partitioning, already-frozen data, or a versioned storage snapshot.

Example of a catalog published by swapping a complete snapshot:

~~~java
import java.util.List;

record Course(String id, String title, boolean published) {}

record CatalogSnapshot(long revision, List<Course> courses) {
    CatalogSnapshot {
        courses = List.copyOf(courses);
    }
}

final class Catalog {
    private volatile CatalogSnapshot current =
        new CatalogSnapshot(0, List.of());

    CatalogSnapshot getSnapshot() {
        return current;
    }

    synchronized void publish(List<Course> replacement) {
        CatalogSnapshot old = current;
        CatalogSnapshot next = new CatalogSnapshot(
            old.revision() + 1,
            replacement
        );
        current = next;
    }
}
~~~

This pattern shows:

- Readers obtain **one CatalogSnapshot object** pairing the revision with its matching list.
- **Course** records hold immutable values as modeled here; the list inside the snapshot cannot be modified through the returned API.
- **publish** prepares the new version before swapping the **current** reference; writing to the **volatile** field publishes the version to subsequent reads.
- Earlier callers still hold the previous snapshot; their list never morphs into the newer version.

This pattern assumes callers to **publish** pass a list that stays stable while being copied; if the input is concurrently mutated, consistency must be resolved at the input boundary. **volatile** alone does not make copying from an unstable source atomic.

### 3.3. Snapshots in Databases

A query returning a list of rows does not automatically mean **multiple queries** read the exact same version. A database engine may support **MVCC**, transaction snapshots, or specific isolation levels. Semantics vary by engine, isolation level, and when transactions/statements start.

If an API joins multiple tables into one consistent report, verify **whether all queries share the same snapshot scope**. An application-layer snapshot that is unmodifiable once built can still contain rows pulled from **different points in time** if the loading step is not designed properly.

Example of a clearer contract:

> "Results are computed from catalog data at revision 42; every section of the report uses the same revision 42."

Never promise "strict consistency" unless the database or data-assembly mechanism actually guarantees it.

### 3.4. When Is a Snapshot Appropriate?

Snapshots typically fit:

- Reports requiring exact reproducibility.
- Multi-step calculations over the same input state.
- APIs publishing versioned configurations or catalogs.
- Test outputs that must be repeatable.
- Sharing read-only data across threads after safe publication.

In return, capturing a large collection usually requires traversing/copying references; retaining multiple versions consumes memory. If a snapshot must copy deep child objects, costs can climb further.

## 4. View: A Window for Observing Data

A **view** is a way of presenting or accessing data backed by another source. With a **live view**, observed values may reflect changes to the source after the view was created.

### 4.1. An Unmodifiable View Is Not a Snapshot

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("C-101"));
List<String> view = Collections.unmodifiableList(source);

source.add("C-102");

System.out.println(view); // [C-101, C-102]
// view.add("C-103"); // throws UnsupportedOperationException
~~~

Receivers cannot modify the list **through the view**; holders of the **source** reference can still modify it, changing what the view shows. A view thus restricts **mutation rights on one access path**, without guaranteeing frozen state.

Wrapping with **Collections.unmodifiableList** also provides no cross-thread synchronization and does not guarantee a single iteration sees a consistent version under concurrent writes.

### 4.2. Views Are Not Always "Live"

The word **view** is also used in distinct senses:

- **Direct live view:** a wrapper or subrange referencing the source, such as **Collections.unmodifiableList** or **subList** of a mutable list.
- **Projection view:** presents only selected fields or transforms data shape. It may be computed from the source on each read, or materialized per version.
- **Database view:** a named SQL query; whether data is recomputed or materialized depends on the view type and DBMS.

Therefore, an API contract must specify whether a view **reflects source updates**, **recomputes on read**, and **when data is read**. Naming a method **getView()** alone is insufficient.

### 4.3. Risks of Live Views and Aliasing

Two references to the same source create **aliasing**. One writer can cause another reader to see changing data mid-operation:

~~~java
List<Integer> original = new ArrayList<>(List.of(10, 20));
List<Integer> view = Collections.unmodifiableList(original);

int before = view.size(); // 2
original.add(30);
int after = view.size();  // 3
~~~

If an algorithm sizes a loop by **before** and then indexes up to **after**, it must account for a mutating source. When only a point-in-time report is needed, holding a live view makes the contract harder to reason about.

Live views remain useful when:

- A single controller owns the source and consumers only read.
- The source updates in a controlled manner and callers **want** to observe live updates.
- The cost of repeatedly building snapshots outweighs the consistency benefit needed.

When multiple threads read and write concurrently, specify locking policies, versioning, change-notification mechanisms, or suitable concurrent structures. Never hand out a live view over an unsynchronized mutable structure and label it "thread-safe".

## 5. Stream: Consuming Data Incrementally

A **stream** delivers data progressively to a consumer under a specific source and consumption model. It can reduce the need to load an entire dataset at once, yet does not automatically guarantee immutability or consistency.

Example reading a very large file to count non-blank lines:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path input = Path.of("courses.txt");

try (Stream<String> lines = Files.lines(input, StandardCharsets.UTF_8)) {
    long nonEmptyCount = lines
        .filter(line -> !line.isBlank())
        .count();
    System.out.println(nonEmptyCount);
}
~~~

**Files.lines** lets you iterate lines without calling **Files.readAllLines** to retain the whole file. The stream is closed via **try-with-resources** to release the underlying resource. I/O errors can arise during consumption, after the stream was returned.

### 5.1. Java Stream Is a Consumption Pipeline

In Java, **Stream** has noteworthy traits:

- Typically **lazy**: **map** and **filter** execute when a terminal operation like **count**, **collect**, or **forEach** runs.
- A stream is **single-use**; never reuse a pipeline after a terminal operation has run.
- Can operate as synchronous pull-based processing. Java **Stream** is not synonymous with an asynchronous stream supporting **backpressure**.
- Many operations like **sorted** or certain **distinct** calls may buffer large state; "stream" does not guarantee O(1) memory.
- Ordering is guaranteed only when both **source** and **operations** honor an ordering contract. Parallel streams can alter execution and observed order for certain operations.

Example disallowing reuse:

~~~java
Stream<Integer> numbers = Stream.of(1, 2, 3);
long count = numbers.count();

// numbers.findFirst(); // cannot be reused after a terminal operation
~~~

If multiple passes must re-read data, provide **a way to open a fresh stream from the source** or a re-iterable snapshot, depending on scale and cost.

### 5.2. Stream Data Can Change Mid-Read

A stream reading from a database, device, or event feed can observe values emitted at different points in time. Unless the source is **pinned to a version**, a stream does not necessarily represent a single snapshot.

For example, a live course-update event stream "changes over time", whereas a historical export stream from a fixed revision is "data from one version emitted incrementally". Both may be called streams, yet their consistency contracts differ sharply.

Avoid assuming **Stream** is always real-time live: a stream from **List.copyOf(source).stream()** traverses an existing snapshot, whereas **Files.lines** reads file contents as consumed. Document which source, point in time, and mutation policy apply.

### 5.3. Lifecycle and Closing Responsibility

A stream may hold:

- Files, sockets, or database result cursors.
- Intermediate buffers.
- Event subscriptions or state trackers.

The API must state **who owns the resource and who must close it**. If a method returns a stream tied to a database cursor, ending the transaction before the caller finishes consuming can fail the stream. If the caller forgets to close it, connections can remain held unexpectedly long.

A clear contract template:

> "Returns a single-use stream; the caller must close the stream after processing. Read errors may occur during traversal. Ordered by ascending key, read from the supplied revision."

For streams backed by no external resource, such as a list stream, closing may be unnecessary. Do not assume one uniform lifecycle policy fits every stream.

### 5.4. Backpressure and Slow Consumers

In asynchronous or networked systems, producer and consumer speeds can diverge. **Backpressure** lets consumers throttle or signal demand so producers do not flood queues unboundedly.

If a service emits 50,000 events/second while a client handles 5,000 events/second, define a policy:

1. Slow the producer based on demand when the protocol supports it.
2. Use bounded buffers.
3. Coalesce or drop events **only when domain semantics permit**.
4. Reject, disconnect, or ask clients to resume later via cursor.

Chunked delivery is not equivalent to full backpressure. **Reactive Streams**, certain messaging protocols, and flow-control mechanisms support demand signaling; standard **Java Stream** is primarily a synchronous pull pipeline, while **SSE** over HTTP is unidirectional event delivery with its own constraints.

## 6. Quick Selection Table

| Criterion | Snapshot | View | Stream |
|---|---|---|---|
| Data pinned to a fixed point? | Yes, if captured consistently per contract | Not necessarily, depends on view type | Not necessarily, depends on source |
| Can receiver mutate? | Define explicitly; typically unmodifiable | May be read-only or mutable view | Not applicable in the same sense; source mutations need a separate API |
| Loaded completely before return? | Usually yes at the result structure level | Not necessarily | Usually no; consumed incrementally |
| Repeatable reads? | Usually yes | Usually yes, depending on source and lifecycle | Usually requires opening a new stream |
| Upfront cost | May copy or pin a version | Usually low if just wrapping | Usually low if building a lazy pipeline |
| Cost during use | Memory to retain results/versions | Depends on source access | Depends on source rate, buffers, transforms, resources |
| Primary risks | Inconsistent snapshot capture; mutable elements | External mutations, aliasing, concurrency bugs | Mid-stream errors, resource lifecycle, single-use, overload |
| Typical fit | Reports, calculations, versioned configs | UI reading live source-managed data | Large exports, batch ingestion, event processing |

There is no universally "fastest" structure. A snapshot can **be emitted as a stream**, or a view can **be captured into a snapshot** at a publication boundary. These are composable design properties; when naming a contract, clarify both **consistency** and **consumption mode**.

## 7. Designing Java APIs Around Business Semantics

Suppose a system has a versioned catalog as earlier. Instead of one ambiguous method, the API can offer:

~~~java
interface CatalogReadApi {
    // Data pinned to a revision.
    CatalogSnapshot getSnapshot();

    // Paginated read over an existing revision.
    CoursePage getPage(long revision, String afterId, int limit);

    // Export stream; caller must close.
    Stream<Course> openExportStream(long revision);
}

record CoursePage(
    long revision,
    List<Course> items,
    String nextCursor
) {
    CoursePage {
        items = List.copyOf(items);
    }
}
~~~

This is a **contract description**, not a complete implementation. Specifically:

- **getSnapshot** must clarify whether the chosen version is call-time or a retrievable historical revision.
- **getPage** must guarantee cursor and revision belong to the same dataset when complete traversal without duplicates or gaps is required.
- **openExportStream** must explain how the revision is retained throughout traversal, which resources require closing, and which errors can arise mid-read.
- **Course** and nested elements must obey immutability policies for safe sharing.

### 7.1. When an Internal View Is Needed

Between components inside the same process, a method may return a **read-only view of the live source**:

~~~java
List<String> mutableStorage = new ArrayList<>();
List<String> liveReadOnlyView =
    Collections.unmodifiableList(mutableStorage);
~~~

Choose this only when it is clear who owns **mutableStorage**, when it mutates, whether readers run concurrently, and how long the view lives. If modules cannot agree on those boundaries, snapshots are usually easier to maintain.

### 7.2. Do Not Let Return Types Hide Semantics

Two methods both return **List<Course>** yet require different documentation:

~~~java
List<Course> currentView();     // may change when source updates
List<Course> immutableCopy();   // structure stays fixed after call
~~~

Names are only hints. Documentation must still define: whether child data can change, source revision, ordering, mutability, and concurrency safety. Where public contracts must be strict, wrap in a dedicated type such as **CatalogSnapshot** with a **revision** field so callers cannot overlook versioning.

## 8. HTTP APIs: Snapshots, Pagination, and Streams

Over HTTP, a normal JSON response is **content transferred in a single call**. It does not stay a live view linked to server memory. To see newer state, clients re-fetch, poll, or subscribe to a change channel.

### 8.1. Returning a Versioned Snapshot

Example HTTP contract:

~~~http
GET /api/courses/snapshot
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-42"

{
  "revision": 42,
  "items": [
    {"id": "C-101", "title": "Data Thinking"},
    {"id": "C-102", "title": "API Design"}
  ]
}
~~~

**revision** identifies the domain data version. **ETag** identifies the HTTP representation version for conditional requests such as **If-None-Match** when polling for changes. The two values may relate without necessarily being identical: ETag can vary due to formatting, compression, locale, or implementation choices even when domain data has not changed.

To guarantee a stable snapshot, the server must pin the data source and version when constructing the response. Stamping a **revision** label while assembling fragments from different timestamps will not yield true consistency.

### 8.2. Pagination Does Not Automatically Guarantee One Snapshot

Suppose a client calls:

~~~text
GET /api/courses?offset=0&limit=2   -> [A, B]

Between the two calls, a new course X is inserted before A.

GET /api/courses?offset=2&limit=2   -> [B, C]
~~~

The client observes **B** twice; if items were deleted between requests, elements could be skipped. **Offset** pagination over mutating data risks duplicates and omissions.

When stable traversal is required, choose a **cursor + revision** contract or a snapshot/version-pinning mechanism:

~~~json
{
  "revision": 42,
  "items": [
    {"id": "C-101"},
    {"id": "C-102"}
  ],
  "nextCursor": "opaque-cursor-for-revision-42"
}
~~~

**Cursors** should be opaque tokens to clients; the server encodes continuation state and validates integrity. If the revision's retention window has expired, define a specific error response (e.g., "snapshot expired" and how to restart) rather than silently jumping to a newer version if the contract requires consistency.

Switching from offset to keyset/cursor **alone is insufficient** to guarantee a consistent snapshot when records are updated or deleted. You need a pinned data version, a stable query, or an equivalent guarantee.

### 8.3. Streaming Large Data with NDJSON

When exporting millions of courses, returning a single JSON array can force server or client to buffer huge payloads. An API can emit records incrementally as **NDJSON (newline-delimited JSON)**:

~~~http
GET /api/courses/export?revision=42
Accept: application/x-ndjson
~~~

~~~text
{"id":"C-101","title":"Data Thinking"}
{"id":"C-102","title":"API Design"}
{"id":"C-103","title":"Memory Locality"}
~~~

Each line is an independent JSON value. Clients can process line by line instead of waiting for the entire list. Still, the contract must specify:

- Does data remain pinned at **revision=42** throughout the export?
- How is completion signaled, and is data ordered by ID or time?
- How are errors reported and handled after some lines have already been sent?
- If the client disconnects mid-export, is there a cursor to resume?
- Does the server cap buffers and how does it react to slow clients?

Streaming delivery reduces the need to **materialize** the full response; it does not ensure low server memory if an upstream step loaded everything first.

### 8.4. Update Event Streams

For screens needing notifications when courses change, a **Server-Sent Events (SSE)** channel or similar event mechanism may fit:

~~~text
id: 418
event: course-updated
data: {"courseId":"C-101","revision":43}

id: 419
event: course-created
data: {"courseId":"C-103","revision":44}

~~~

Events describe **changes**, not necessarily complete state. Clients can fetch an initial snapshot and then apply events after an agreed baseline.

Pay close attention to the **gap between fetching the snapshot and subscribing to the stream**: if events happen in between, the client can miss them unless the server lets it resume from a recorded offset/revision or provides a consistent handoff mechanism.

The protocol must also define:

- **Ordering and replayability:** do event IDs increase monotonically and support resuming?
- **Duplicates and loss:** upon reconnect, which events may be redelivered; is deduplication supported?
- **Slow clients and disconnects:** how many events does the server retain before requiring a fresh snapshot?
- **Idempotency:** does applying the same update twice corrupt state?

Never assume SSE, WebSocket, or any messaging system automatically provides **exactly-once delivery**. Delivery guarantees must come from the application protocol and actual persistence design.

## 9. Combining Snapshots and Streams for Both Consistency and Scale

A useful pattern for high-churn systems:

~~~text
1. Client fetches snapshot at revision R.
2. Client loads and processes all of snapshot R.
3. Client subscribes to events after R.
4. Each event is checked by ID/version to handle duplicates, gaps, and order.
5. If an event gap is unrecoverable, client reloads a fresh snapshot.
~~~

The tricky part is the **handoff** between step 1 and step 3. The server needs a replayable checkpoint, a pre-snapshot subscription/lock mechanism, or an equivalent sync protocol so updates are not lost. Simply firing two unrelated requests sequentially is not enough.

This pattern works for catalogs, permissions, job states, or versioned component sets. When events arrive in bursts, batch them and publish atomic versions to readers to limit state thrashing.

## 10. Resource Trade-Offs and Data-Oriented Programming

### 10.1. Allocation and Copying

Given **n** elements:

- Copying a standard list structure typically takes **O(n)** work and reference memory unless structural sharing is used.
- Wrapping an existing list in an unmodifiable view has low upfront cost; subsequent reads continue depending on the source.
- Building a lazy stream pipeline has low setup cost; total work occurs during consumption.
- Streams using **sorted**, **grouping**, or materializing steps may still retain nearly all data depending on the operation.

Do not create a new snapshot **after every single element append** if only the final result is needed. For a batch, build inside an exclusively owned buffer and capture/publish once.

### 10.2. Memory Locality

The return form alone does not dictate how data sits in RAM:

- A **List<Course>** snapshot can still scatter references across heap objects.
- A view over a contiguous numeric array can still enjoy strong locality when scanned sequentially under a proper ownership contract.
- A stream traversing scattered objects can suffer cache misses; a stream over numeric arrays can be much friendlier.

If an algorithm operates on numeric columns **x[]**, **y[]** across millions of entities, **Structure of Arrays (SoA)** and batch processing can support cache locality and SIMD. Exclusive array ownership within a phase allows in-place updates before publishing a version at phase boundaries. There is no requirement to copy every array merely to call an API "immutable".

### 10.3. ECS and Data APIs

In **Entity-Component-System (ECS)** architectures, one system may need to read components from a single frame while another updates components for the next frame. APIs can provide:

- A **read snapshot/version** for systems requiring stable computation.
- A **read-only view** during a phase where source mutations are locked by contract.
- An **iterator/stream** to traverse entities or components in batches.

Choose based on how systems access data. A per-entity streaming API does not automatically optimize SIMD; per-entity callbacks and random access can add overhead compared to a loop over contiguous array blocks.

### 10.4. Measure Against Real Workloads

When in doubt about performance, measure:

- Element counts and per-element sizes.
- Read frequency, update frequency, and concurrent consumer count.
- Bytes copied, objects allocated, and retained heap size.
- Time to first result, total completion time, throughput, and p95/p99 latency.
- Peak buffer size, GC frequency, and open connections/handles.
- Reload or resync frequency caused by source mutations.

Snapshots add upfront creation cost while stabilizing multiple reads; views can be cheap to create while requiring synchronization policies; streams return early elements sooner while demanding lifecycle and backpressure management. Verify these trade-offs on concrete cases.

## 11. Common Design Mistakes

### 11.1. Calling an Unmodifiable View an Immutable Snapshot

**Collections.unmodifiableList** rejects writes through the view, yet cannot block writes to the backing list. Callers can observe two different values at two times. When version-locked data is needed, build a consistently captured snapshot.

### 11.2. Believing a Shallow Snapshot Makes the Entire Data Graph Immutable

A **List.copyOf** holding mutable objects still exposes inner mutations. Use immutable value types or copy/encapsulate nested data per contract.

### 11.3. Returning a Stream and Closing Its Source Inside the Method

If a method returns a stream backed by a file or cursor that was closed before the caller iterates, the stream breaks. The contract must assign closing responsibility clearly or run consumption within the open resource scope.

### 11.4. Calling Offset Pagination Over Mutating Data "Consistent"

Items can repeat or disappear when insertions/deletions happen between pages. When consistent traversal is required, use revisions and a proper snapshot retention mechanism.

### 11.5. Assuming Stream Means O(1) Memory or Built-In Backpressure

Many stream operators buffer heavily; synchronous Java Streams do not include asynchronous backpressure semantics. Inspect the source, operators, and delivery protocol.

### 11.6. Ignoring Errors After Partial Data Has Been Emitted

In streaming exports, the server can fail after transmitting several records. Clients must never treat a truncated response as complete; define completion markers, resumption, retries, or cancellation policies.

### 11.7. Failing to Specify Ordering and Duplicate Handling

An event stream can redeliver events after a reconnect; paginated results can shift order if sort keys are unstable. Whenever business logic depends on ordering or uniqueness, define keys and handling rules in the contract.

## 12. Decision Workflow

When designing a new method, proceed in order:

1. **What is the consumer's goal?** Point-in-time computation/reporting, inspecting live data, or processing huge datasets?
2. **Can inputs mutate during reads?** If yes, require versioning, synchronization, or an explicit consistency guarantee.
3. **Must the consumer re-iterate?** If yes, a snapshot or replayable source fits better than a single-use stream.
4. **Are there closeable resources or expiration bounds?** If yes, document ownership and lifecycle.
5. **How critical are ordering and completeness?** Define sort keys, cursors, and termination conditions.
6. **How are slow consumers or disconnects handled?** Choose backpressure/buffering, resume, or snapshot-reload mechanisms.
7. **Is large-scale optimization needed?** Evaluate batching, array layouts, retained version counts, and benchmark on real load.

Example API names and contracts:

| Method | What the contract should state |
|---|---|
| **getCatalogSnapshot()** | Returns a structurally immutable snapshot with revision; immutable elements; subsequent reads never mutate prior results |
| **getLiveCatalogView()** | Returns a read-only view over catalog-managed data; contents change on updates; concurrency rules apply |
| **openCourseExport(revision)** | Returns a single-use stream at the specified revision; caller must close; mid-read errors possible |
| **subscribeCourseChanges(afterEventId)** | Emits change events after a baseline; defines ordering, duplicates, resume, and backlog limits |

What matters is not flashy naming, but enabling callers to **rely on the contract** to write correct logic without guessing about the underlying source.

## 13. Self-Check Exercises

### Exercise 1. Distinguish Snapshot and View

Given the Java code:

~~~java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> first = Collections.unmodifiableList(source);
List<String> second = List.copyOf(source);
source.add("C");
~~~

**Question:** After adding **C**, what do **first** and **second** contain? Can **add** be called on either result?

**Hint/answer:** **first** contains **[A, B, C]**; **second** contains **[A, B]**. Neither allows calling **add** directly.

### Exercise 2. Designing a Reporting API

A system builds a total revenue report across multiple database tables. While the report runs, new orders arrive. Choose an appropriate consistency contract, explain how to attach a version, and explain why merely wrapping query results in an unmodifiable list afterward is not enough.

**Hint:** Pin a snapshot scope across source queries using database mechanisms, then attach a meaningful revision/timestamp. If separate queries hit different points in time, the final unmodifiable list can still reflect inconsistent data.

### Exercise 3. Choosing View or Stream

An admin screen displays 100 courses and refreshes when the admin clicks a button. An export tool handles 20 million courses, writing each row to a file once. Choose the return form for each feature and justify why.

**Hint:** The screen can fetch a small snapshot per refresh; the export tool should consider a stream or versioned pagination to bound memory. An internal live view is only needed when maintaining a source link and observing ongoing updates.

### Exercise 4. Pagination and Source Mutations

A client fetches two pages with **offset** sorted by creation time. A new course is inserted at the start of the list before page two. Point out the risk and design a cursor/revision contract to reduce duplicates and omissions.

**Hint:** Use a stable sort key, continuation token, and a snapshot mechanism when full traversal on a single version is required; a cursor alone does not suffice if records can be updated or deleted.

### Exercise 5. Handling Mid-Stream Export Errors

The server sends 80,000 out of 100,000 NDJSON records before the connection drops. What must the client do to avoid duplicate writes or falsely marking the export complete?

**Hint:** Define a resumable cursor/offset, source revision, unique record key, completion marker, and an idempotent retry policy.

### Exercise 6. Event Streams and State Synchronization

A client downloads snapshot revision 100, then opens an event stream and receives revision 102. How does it detect that revision 101 might have been missed? What server contract is required to recover properly?

**Hint:** Use checkable sequential event IDs/revisions, allow replay from revision 100 or instruct reloading a fresh snapshot when replay is unavailable; also define duplicate-event handling rules.

### Exercise 7. DOP Performance Trade-Offs

An ECS system updates positions for two million entities per frame. One option copies the entire **x[]**, **y[]** arrays after every addition; another updates system-owned buffers and publishes a version once per frame. Analyze cost and concurrency-safety requirements.

**Hint:** The first option copies excessively. The second reduces copies and supports sequential scans, yet must guarantee readers do not access a buffer while it is being written; consider double buffering or explicit ownership transfer protocols.

## Summary

**Snapshots** return a locked version of data, suited when results must stay stable and reproducible. **Views** observe a source, can reflect updates, and require explicit contracts on mutability and consistency. **Streams** enable incremental consumption, yet demand rules for single-use reads, resource lifecycles, mid-stream errors, ordering, and consumer backpressure.

In **DATA_ORIENTED_PROGRAMMING**, good API design makes data and its temporal scope explicit, reduces aliasing and unintended mutations, and picks appropriate allocation, copying, and memory-access costs. You can combine **versioned snapshots** with **streaming delivery** to handle massive scale while preserving consistency guarantees. Prioritize contract correctness first, then optimize by measuring realistic access patterns.
