# Handling Collection, Filesystem, and Query Ordering

Tests can yield different outcomes between two runs even when business data is unchanged, simply because elements are traversed in a different order. A `HashMap` may yield entries in an unguaranteed order; a filesystem may list files depending on the operating system or storage layout; a database may return rows based on its execution plan when a query lacks `ORDER BY`. If a test compares strings or lists positionally, incidental order differences turn into flaky tests.

Determinism does not mean all data must be sorted. What matters is determining whether order is part of the feature's contract. If it is, the system must define a complete and stable sorting rule. If it is not, tests should check membership or element counts without depending on position. You should never let the incidental ordering of a collection, directory, or query become an implicit requirement.

This lesson focuses on three common sources of nondeterministic ordering: in-memory collections, directory listings from the filesystem, and query results. The same principles apply to serialization, parallel processing, reporting, and CI pipelines.

## Learning Outcomes

After this lesson, learners can:

- Identify collections that make no iteration-order guarantee and choose structures fitting the requirements.
- Design comparators that establish a total order with stable tie-breakers.
- Avoid source-order dependencies when using streams, parallel processing, and concurrent collections.
- Normalize file ordering before processing or producing artifacts.
- Identify filesystem factors that cause results to differ across machines and operating systems.
- Apply `ORDER BY` on the outermost query with a unique tie-breaker when order matters.
- Design stable pagination and understand the impact of concurrently changing data.
- Select assertions matching the contract: sequence, set, or multiset.
- Produce fixtures and evidence sufficient to reproduce ordering bugs in CI.

## 1. What Is Ordering Determinism?

An operation has deterministic ordering when the same inputs and rules produce the same output order under defined conditions. If the outcome depends on internal traversal order, thread scheduling, OS directory listing order, or database execution plans, that order is not a stable contract.

Distinguish three situations:

1. **Order is a business requirement:** e.g., newest orders first, highest priority first, or files processed in dependency order.
2. **Order is merely presentational:** users do not care which item comes first, as long as all accurate data is present.
3. **Order is undefined:** the implementation incidentally produces an order that tests end up relying on.

Only the first situation calls for asserting a specific sequence. The second situation should use order-independent assertions. The third situation needs contract clarification before fixing the test.

### 1.1. Why Incidental Ordering Causes Flaky Tests

A test may run stably for months because datasets are small and environments rarely change. Later, the test starts failing when:

- An item is added to a collection or data volume changes.
- The JDK, database, driver, or a library is upgraded.
- Execution moves from Linux to Windows, or vice versa.
- The filesystem, indexes, or execution plans change.
- Parallel tests or parallel streams are enabled.
- A thread, worker, or processing process is added.
- Locale, timezone, or name-normalization rules change.

These changes expose an assumption that was never guaranteed. Fixing the root cause usually means either defining the order explicitly or removing the order dependency when it is not part of the contract.

## 2. Ordering of In-Memory Collections

Collection types carry different ordering semantics. Never choose a collection solely because it happened to return items in the expected order during one run.

| Structure | Ordering Semantics | When Appropriate |
|---|---|---|
| Array/List | Preserves insertion or assigned index order | Explicit sequence is required |
| LinkedHashMap | Iterates in insertion order by default | Need a map preserving insertion order |
| LinkedHashSet | Preserves insertion order and deduplicates | Need a unique set preserving insertion order |
| TreeMap | Iterates according to key comparator | Need a map sorted by key |
| TreeSet | Iterates according to element comparator | Need a sorted set |
| HashMap | No iteration-order guarantee | Key lookups without relying on order |
| HashSet | No iteration-order guarantee | Membership checks without relying on order |
| ConcurrentHashMap | No iteration-order guarantee; view may shift under concurrent updates | Concurrent key-based access |

### 2.1. HashMap and HashSet

`HashMap` and `HashSet` optimize for hash-based lookups and operations. Iteration order is not part of their contract. Never assume keys iterate in insertion, numeric, or alphabetical order.

Java example:

~~~java
Map<String, Integer> counts = new HashMap<>();
counts.put("pear", 2);
counts.put("apple", 5);
counts.put("orange", 3);

for (var entry : counts.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
~~~

This snippet does not specify which entry prints first. If output must be stable by key, sort explicitly:

~~~java
counts.entrySet().stream()
    .sorted(Map.Entry.comparingByKey())
    .forEach(entry ->
        System.out.println(entry.getKey() + "=" + entry.getValue())
    );
~~~

If order does not matter, do not write tests expecting alphabetical output simply because one run happened to emit it that way. Compare maps or sets of key-value entries instead.

### 2.2. LinkedHashMap and Insertion Order

`LinkedHashMap` maintains insertion order by default. This is helpful when insertion order carries meaning and the source feeding it is also deterministic.

However, `LinkedHashMap` does not make a nondeterministic source deterministic. If entries are inserted by iterating a `HashMap`, the `LinkedHashMap`'s insertion order simply reflects the incidental order of that `HashMap`.

Example:

~~~java
Map<String, Integer> source = new HashMap<>();
Map<String, Integer> ordered = new LinkedHashMap<>();

source.forEach(ordered::put);
~~~

The target map retains whatever order was observed from `source` during that copy; it does not establish a business ordering. If alphabetical order is needed, sort `source` before inserting.

### 2.3. TreeMap and TreeSet

`TreeMap` and `TreeSet` maintain order using a comparator or natural ordering. They fit when key order is part of the requirement.

~~~java
Map<String, Integer> counts = new TreeMap<>();
counts.put("pear", 2);
counts.put("apple", 5);
counts.put("orange", 3);
~~~

When iterating the map, keys come out in natural order. However, the comparator must match the requirements and align with domain equality.

With `TreeSet`, two elements for which the comparator returns `0` are treated as equivalent by the sorting structure, so the second element may not be added. If a comparator compares only names while the domain allows two distinct-ID records with the same name, `TreeSet` can silently drop one record. Add a tie-breaker:

~~~java
Comparator<Customer> byNameThenId =
    Comparator.comparing(Customer::getName)
        .thenComparing(Customer::getId);

Set<Customer> customers = new TreeSet<>(byNameThenId);
~~~

### 2.4. Python and Other Languages

Do not generalize one language's collection semantics to another:

- Python `dict` preserves insertion order per language specification since Python 3.7; yet insertion order can still originate from a nondeterministic source.
- Python `set` makes no iteration-order guarantee and can vary with hash seed or environment.
- JavaScript objects follow specific key-enumeration rules by key type; do not use them as a business sort contract.
- Concurrent collections typically prioritize thread-safe access and throughput over fixed traversal order.

Read the collection semantics for your specific language and runtime version. Behavior guaranteed by the specification can serve as a contract; observed behavior not promised in documentation should not be relied upon in tests.

## 3. Comparators Must Establish a Total Order

Sorting does not automatically yield a unique order. If a comparator compares only a field that can repeat, equal elements under the comparator can retain their source order. If the source is a `HashSet` or an unsorted query, the order among tied elements can still vary.

Incomplete comparator example:

~~~java
Comparator<Order> byCreatedAt =
    Comparator.comparing(Order::getCreatedAt);
~~~

If multiple orders share the same `createdAt`, the comparator cannot distinguish them. Add a unique key as a tie-breaker:

~~~java
Comparator<Order> byCreatedAtThenId =
    Comparator.comparing(Order::getCreatedAt)
        .thenComparing(Order::getId);
~~~

### 3.1. Total Ordering

A comparator intended for stable ordering should:

- Compare by the primary business field.
- Specify ascending or descending direction for each field.
- Handle `null` values via explicit rules.
- Add a unique tie-breaker for equal cases.
- Use consistent string and numeric comparison rules across environments.

If two distinct elements cause the comparator to return `0`, structures like `TreeSet` may treat them as identical. If a comparator behaves inconsistently or violates transitivity, sorting can produce unpredictable results or throw errors.

### 3.2. Nulls and Missing Values

Do not leave null ordering to differing library defaults. In Java, define it explicitly:

~~~java
Comparator<Task> byDueDate =
    Comparator.comparing(
        Task::getDueDate,
        Comparator.nullsLast(Comparator.naturalOrder())
    ).thenComparing(Task::getId);
~~~

This places tasks without a due date last, then breaks ties by ID. If business rules place undated tasks first, use `nullsFirst` instead of `nullsLast`.

### 3.3. Strings, Locales, and Unicode

String ordering can depend on locale, collation, case sensitivity, and diacritics. If tests run across machines or containers with different locales, name ordering may differ.

For technical ordering such as file names or identifiers, consider locale-independent comparisons, such as comparing normalized strings under a fixed convention. For user-facing names, use collation matching the product language with an explicit locale setting.

Unicode can represent visually identical characters with different code-point sequences. When inputs arrive from multiple sources, decide whether NFC/NFD normalization is required before comparing. Do not normalize indiscriminately if original strings must be preserved intact.

### 3.4. Stable Sort Does Not Replace Tie-Breakers

A stable sort algorithm preserves the relative order of elements considered equal by the comparator. This only helps when the source order is already deterministic. If the source is a `HashMap`, `HashSet`, or unordered query result, stable sort preserves an already unstable source order.

When repeatable outputs are required, use a comparator granular enough to distinguish elements, or state explicitly that relative order among ties is outside the contract.

## 4. Streams and Parallel Processing

Sequential streams generally process in encounter order when the source is ordered. Parallel streams process elements concurrently; the order of side effects does not necessarily match input order.

Example:

~~~java
items.parallelStream()
    .forEach(item -> writeResult(item));
~~~

`forEach` makes no ordering guarantee. If output order must follow encounter order, use `forEachOrdered` or collect and sort with a comparator. Note that `forEachOrdered` can limit parallelism and cannot fix an inherently unordered source.

~~~java
items.parallelStream()
    .sorted(Comparator.comparing(Item::getId))
    .forEachOrdered(this::writeResult);
~~~

### 4.1. Do Not Perform Uncontrolled Side Effects on Shared Collections

Unsafe example:

~~~java
List<Result> results = new ArrayList<>();

items.parallelStream().forEach(item ->
    results.add(process(item))
);
~~~

`ArrayList` is not thread-safe for concurrent writes. Besides race conditions, append order depends on thread scheduling.

Prefer transformations and collectors:

~~~java
List<Result> results = items.parallelStream()
    .map(this::process)
    .sorted(Comparator.comparing(Result::getId))
    .toList();
~~~

If order is outside the contract, collect results and compare unordered in tests. If order is part of the contract, sort using a total-order comparator after processing.

### 4.2. Concurrent Collections

`ConcurrentHashMap` and other concurrent collections ensure thread-safe access according to their contracts. They do not guarantee a stable iteration order while data is changing.

If a deterministic snapshot is needed, take the snapshot after synchronization or once workers complete, then normalize order with a comparator. Do not iterate a mutating collection and treat the observed order as final.

## 5. Filesystem Listing Order

Directory-listing APIs generally do not promise alphabetical, creation-time, or write-order results. Listing order can vary by:

- Operating system and filesystem.
- How directory entries are stored.
- Tools used to create or extract files.
- Timing of file additions and deletions.
- Path case sensitivity.
- Symlinks and how traversal handles links.
- Directories mounted from different drives or network shares.

Do not process files in raw iterator order if order affects outputs, artifact names, aggregate checksums, or reports.

### 5.1. List and Sort by Relative Path

Java NIO example:

~~~java
Path root = Path.of("fixtures");

List<Path> files;
try (Stream<Path> paths = Files.walk(root)) {
    files = paths
        .filter(Files::isRegularFile)
        .map(root::relativize)
        .sorted(Comparator.comparing(
            path -> path.toString().replace('\\', '/')
        ))
        .toList();
}
~~~

This builds a list of relative paths and sorts by strings with normalized separators. In cross-platform projects, explicitly define case comparison and Unicode rules; replacing separators alone does not resolve all filesystem differences.

If files must be processed in a business order, use metadata or a manifest with explicit rules instead of alphabetical path sorting.

### 5.2. Do Not Rely Solely on File Timestamps for Ordering

File creation or modification times can:

- Have different resolution across filesystems.
- Change during archive extraction or repository checkout.
- Be preserved during copy or backup restoration.
- Tie across multiple files created in quick succession.
- Differ in timezone or display formatting.

If sorting by timestamp is necessary, add a relative path or stable ID as a tie-breaker. If timestamps are not business data, consider excluding them from test ordering decisions.

### 5.3. Decide Symlink Handling Explicitly

`Files.walk` and traversal APIs have distinct rules for following or skipping symbolic links. If tests run locally with symlinks while CI lacks them, the discovered file set can differ.

Specify:

- Whether symlinks are followed.
- Whether links pointing outside the root are skipped.
- Whether symlink cycles are prevented.
- Whether paths are compared by target or by link path.

Do not let differing environment defaults turn into uncontrolled behavior.

### 5.4. Paths and Case Sensitivity

Windows typically uses case-insensitive filesystems by default, whereas many Linux filesystems are case-sensitive. Two files differing only in letter case can coexist in one environment and collide in another.

Path separators also differ. When snapshotting or comparing test outputs, use normalized relative paths following a uniform convention rather than comparing machine-specific absolute path strings.

## 6. Normalizing File Lists Before Processing

A multi-file processing pipeline should cleanly separate discovery from ordering:

1. Determine the root directory.
2. Traverse files under the chosen symlink policy.
3. Filter to the target file types and scope.
4. Convert to relative paths.
5. Normalize separators and naming rules.
6. Sort using a deterministic comparator.
7. Process according to the normalized list.
8. Log or write a manifest in the same order.

Do not let each stage re-traverse the filesystem independently. If the directory changes between scans, the file set may shift. Build one input snapshot per run and pass it throughout.

### 6.1. Manifest Example

~~~java
List<String> manifest = files.stream()
    .map(path -> root.relativize(path).toString()
        .replace('\\', '/'))
    .sorted()
    .toList();

Files.write(
    output.resolve("manifest.txt"),
    manifest,
    StandardCharsets.UTF_8
);
~~~

A manifest traces the selected file set and processing order. Even when file order does not change business outputs, a manifest helps reproduce the exact run.

If path string sorting could depend on locale, use explicit, fixed comparison rules. For file names containing Unicode, consider normalizing before comparison while keeping the actual path to open the file.

### 6.2. Avoid Producing Outputs Dependent on Traversal Order

For example, building an archive by adding files in raw iterator order can yield different artifacts across machines even with identical file contents. For reproducible artifacts:

- Sort entries before writing to the archive.
- Normalize paths inside the archive.
- Control timestamp metadata if the tool supports it.
- Control file permissions and extra attributes if packaged.
- Use fixed encoding and compression settings.

File order is only one of several sources of artifact variation; control metadata as well when reproducible builds are required.

## 7. Database Query Result Ordering

SQL does not guarantee row order unless the outermost query specifies `ORDER BY`. Databases can switch execution plans, index scans, or parallel workers while still returning valid rows.

Nondeterministic example:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42;
~~~

If order does not matter, tests should compare IDs without order while still asserting occurrence counts. If newest orders must come first:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC;
~~~

`created_at` defines business order; the unique `order_id` breaks ties among rows sharing the same timestamp.

### 7.1. ORDER BY Needs a Tie-Breaker

`ORDER BY` on a non-unique column still fails to establish a total order:

~~~sql
ORDER BY created_at DESC
~~~

If two orders share the same `created_at`, the database may return them in varying orders. Add a unique key:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

The tie-breaker should be a unique key or unique combination of columns in the result set. Never assume auto-increment IDs reflect commit time or business sequence unless the domain guarantees it.

### 7.2. ORDER BY on the Outermost Query

`ORDER BY` inside a CTE, view, or subquery does not replace `ORDER BY` on the outermost result. If the caller needs ordering, the final outer query returning results must declare it.

~~~sql
WITH recent_orders AS (
    SELECT order_id, created_at
    FROM orders
    WHERE customer_id = 42
)
SELECT order_id, created_at
FROM recent_orders
ORDER BY created_at DESC, order_id DESC;
~~~

`GROUP BY`, `DISTINCT`, `JOIN`, `UNION`, and window functions also do not guarantee final output order. `ORDER BY` inside `OVER` governs only the window calculation order.

### 7.3. LIMIT and Pagination

`LIMIT` or `OFFSET` makes row selection nondeterministic without a complete `ORDER BY`. In pagination, missing a tie-breaker can cause a row to appear on two pages or be skipped entirely.

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = :customerId
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20;
~~~

Total ordering stabilizes pagination, yet `OFFSET` can still shift when inserts or deletes occur between page fetches. For large or rapidly changing datasets, consider keyset pagination and clarify whether snapshot consistency is needed.

### 7.4. NULLs, Collation, and Time

`NULL` and string ordering can vary by DBMS or collation. When results must remain stable across environments:

- Specify `NULLS FIRST`/`LAST` if supported by the database, or use a `CASE` expression.
- Use a collation aligned with the language contract.
- Normalize timestamps and timezones.
- Add a unique tie-breaker when timestamps can collide.

Do not rely on database defaults when the application runs across multiple engines or environments.

## 8. ORMs and Returned Collections

An ORM may return query results in a `List`, `Set`, or entity collection. The Java collection type alone does not create database ordering.

Repository example:

~~~java
List<Order> findAllByCustomerId(Long customerId);
~~~

If the query declares no sort, never assume the returned `List` has a stable order. When newest orders must appear first:

~~~java
List<Order> findAllByCustomerIdOrderByCreatedAtDescIdDesc(
    Long customerId
);
~~~

Or pass an explicit `Sort`:

~~~java
repository.findAllByCustomerId(
    customerId,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
~~~

For collection associations, distinguish between:

- `@OrderBy`: queries the collection ordered by properties.
- `@OrderColumn`: persists each element's positional index in the list.

Both mechanisms carry different semantics. Use positional mapping only when position is part of the data model or application contract.

## 9. Choosing Assertions Matching the Contract

Tests should reflect whether ordering is meaningful.

| Assertion | Appropriate When | Detects Duplicates |
|---|---|---|
| Positional `List` comparison | Order is part of the contract | Yes |
| `Set` comparison | Only unique membership matters | Does not preserve occurrence counts |
| Multiset/frequency map comparison | Order does not matter, yet counts do | Yes |
| Sort both sides then compare | Order is not in contract and comparator is deterministic | Yes |
| `containsExactlyInAnyOrder` | Exact elements and counts matter, order does not | Yes |

### 9.1. When Order Does Not Matter

AssertJ example:

~~~java
assertThat(actual)
    .extracting(Order::getId)
    .containsExactlyInAnyOrder(101L, 102L, 103L);
~~~

This assertion still catches missing or extra IDs and mismatched duplicate counts. Do not convert to a `Set` when duplicates are bugs to catch—for example, a `JOIN` multiplying rows.

### 9.2. When Order Matters

If the feature promises sorting by creation date descending then ID descending, tests must assert that exact sequence:

~~~java
assertThat(actual)
    .extracting(Order::getId)
    .containsExactly(103L, 102L, 101L);
~~~

Fixtures must include tied `createdAt` values to prove the tie-breaker actually works. If all timestamps differ, the test will not catch a missing `order_id` sort key.

### 9.3. Do Not Sort Actual Results to Mask Missing Product Sorting

If the product must return sorted results, never sort `actual` inside the test before comparing against `expected`. Doing so hides a sorting defect in the product.

Normalize order inside a test only when ordering is outside the contract. When ordering is in the contract, assert the exact sequence returned to the caller.

## 10. Creating Deterministic Fixtures

Fixtures should construct sufficient data to verify rules without relying on real time or incidental insertion order.

SQL fixture example:

~~~sql
INSERT INTO orders(order_id, customer_id, created_at, status)
VALUES
    (101, 42, TIMESTAMP '2026-04-01 10:00:00', 'pending'),
    (102, 42, TIMESTAMP '2026-04-01 10:00:00', 'paid'),
    (103, 42, TIMESTAMP '2026-03-31 09:00:00', 'cancelled');
~~~

The first two rows share the same timestamp, so tests sorting by date verify the `order_id` tie-breaker.

For filesystems, create fixture directories inside a test-scoped temporary folder. Name files using fixed data rather than creation order. If the test requires alphabetical order, assert alphabetical order; if not, compare the set of paths and file count.

### 10.1. Do Not Use Sleep to Create Ordering

Never put `sleep` between file writes or database inserts hoping timestamps will differ. Sleeps slow down tests and fail to guarantee clock resolution. Assign explicit timestamps or use a mock clock instead.

### 10.2. Separate Data per Worker

When CI runs in parallel, tests must not share directories or fixed data keys that can collide. Use isolated temporary directories, separate namespaces, or deterministically derived IDs per test/worker. If IDs are random, log the seed or IDs for reproduction.

## 11. Examples Testing Collections and Filesystems

### 11.1. Testing an Unordered Collection

~~~java
Map<String, Integer> actual = service.countByCategory();

assertThat(actual).containsExactlyInAnyOrderEntriesOf(
    Map.of(
        "books", 4,
        "games", 2,
        "music", 3
    )
);
~~~

This example asserts map entries regardless of iteration order; the exact assertion API depends on your AssertJ version. The goal is checking key-value pairs without coupling to iteration order.

### 11.2. Testing an Ordered Output

~~~java
List<String> actual = service.listCategoryNamesSorted();

assertThat(actual).containsExactly(
    "books",
    "games",
    "music"
);
~~~

Here, the method name and contract explicitly guarantee sorted output. Sequence assertions are appropriate.

### 11.3. Testing File Listings

~~~java
List<String> actual = fileService.listRelativePaths(root);

assertThat(actual).containsExactly(
    "a/config.yml",
    "b/data.json",
    "c/input.txt"
);
~~~

This test is valid only if `fileService` guarantees returning the list in the specified order. If the method merely lists files without a sort guarantee, use `containsExactlyInAnyOrder` and verify counts/duplicates explicitly.

## 12. Serialization and Reproducible Outputs

Collection order affects JSON, YAML, CSV, logs, checksums, and artifacts. When output is compared byte-for-byte or used as a cache key, ordering must be normalized.

For instance, two JSON objects carry identical meaning even when field order differs under format semantics. Yet if a test compares raw JSON strings, differing field order breaks the test. Parse and compare structurally when field order is not part of the contract.

Conversely, JSON array order is significant. If an API returns an array in business order, test the sequence and enforce sorting on the server.

For CSV, each row typically represents a record in sequence. When row order is not part of the contract, parse into records and compare by key; when the file is a sorted report, define sorting before export.

For multi-file aggregate checksums, define both the file order and content normalization rules before hashing. Otherwise, the same files can yield different checksums merely from byte concatenation order.

## 13. Investigating Ordering Failures in CI

When a test fails only on one machine, OS, or under parallel execution, inspect ordering across every data source.

Investigation workflow:

1. Capture inputs, seeds, ID lists, and environment details.
2. Verify whether the assertion compares sequence or only membership.
3. Inspect the source collection and its iteration semantics.
4. Check whether comparators include tie-breakers and null handling.
5. Check filesystem traversal, symlinks, and case sensitivity.
6. Log the list of relative paths before processing.
7. Capture the actual SQL query and verify `ORDER BY` on the outer query.
8. Inspect `LIMIT`/`OFFSET`, pagination, and concurrently modified data.
9. Check locale, timezone, Unicode, and runtime/database versions.
10. Rerun with the same fixture and seed to confirm reproducibility.

Do not simply retry the test until it passes. Retries can temporarily mask the symptom without fixing the wrong ordering assumption.

### 13.1. Evidence to Preserve

Depending on the failure source, retain:

- Collection contents keyed by key/value or ID, not merely positional logs.
- Comparator or sorting criteria used.
- Relative path lists and relevant file metadata.
- SQL text, parameters, and query plans when needed.
- Database engine/version and filesystem/OS.
- Locale, timezone, encoding, and runtime version.
- Seed and fixture ID.
- Worker ID, thread ID, and completion order when concurrency is involved.

Evidence should be sufficient to reproduce the issue without exposing unnecessary secrets or personal data.

## 14. Common Mistakes

- **Relying on `HashMap` or `HashSet` iteration:** order is not guaranteed.
- **Copying a `HashMap` into a `LinkedHashMap` and assuming it is sorted:** the source order may still be nondeterministic.
- **Using comparators without tie-breakers:** tied elements retain source order.
- **Using `TreeSet` with an under-specified comparator:** distinct elements treated as equal can be dropped.
- **Assuming stable sort guarantees deterministic results:** stable sort preserves source order on ties.
- **Using parallel `forEach` when output requires order:** side-effect order is unguaranteed.
- **Traversing the filesystem and processing immediately:** file order varies across environments.
- **Using file timestamps as the sole sort key:** resolution and metadata vary.
- **Ignoring symlinks and case sensitivity:** discovered file sets can differ across OSes.
- **Running `SELECT` without `ORDER BY`:** databases make no row-order guarantee.
- **`ORDER BY` on non-unique columns:** ties remain unresolved.
- **Using `LIMIT`/`OFFSET` without total ordering:** pages can duplicate or skip rows.
- **Sorting `actual` in tests when the product is supposed to sort:** assertions mask product bugs.
- **Comparing via `Set` when duplicates are bugs to catch:** tests miss duplicated rows.
- **Using `sleep` to establish temporal ordering:** tests become slow and unreliable.
- **Merely retrying flaky tests:** underlying ordering bugs remain.

## Deterministic Ordering Checklist

- [ ] Clarified whether ordering is part of the feature's contract.
- [ ] Selected collections matching required ordering semantics.
- [ ] Never relied on iteration order of `HashMap`, `HashSet`, or concurrent collections.
- [ ] Comparators define null rules, locale rules, and unique tie-breakers when needed.
- [ ] Did not confuse stable sort with total order.
- [ ] Parallel processing produces no side effects dependent on thread scheduling.
- [ ] Filesystem traversal specifies explicit symlink and root policies.
- [ ] File lists are normalized to relative paths and sorted when order matters.
- [ ] File timestamps are not used as the sole tie-breaker.
- [ ] Queries specify `ORDER BY` on the outermost result when sequence matters.
- [ ] `ORDER BY` includes a unique tie-breaker.
- [ ] Pagination uses total ordering and semantics fitting concurrent updates.
- [ ] ORM repositories and associations declare sorting when order is contractual.
- [ ] Assertions distinguish sequence, set, and multiset.
- [ ] Fixtures include tie cases to verify tie-breakers.
- [ ] Tests pass across target OSes, runtimes, and databases.
- [ ] CI stores seeds, ID/path lists, and SQL for traceability.
- [ ] Retries and `sleep` are not used to hide nondeterministic ordering.

## Conclusion

Collections, filesystems, and databases can return elements in varying orders when contracts do not mandate an order. When order matters, select appropriate collection types, write total-order comparators, normalize directory listings, and specify `ORDER BY` on outermost queries with unique tie-breakers. When order does not matter, assert membership or multisets so missing and duplicate elements are still caught without coupling to position. Deterministic fixtures, clear environmental policies, and detailed evidence keep test results reproducible across developer machines, CI, and platform upgrades.
