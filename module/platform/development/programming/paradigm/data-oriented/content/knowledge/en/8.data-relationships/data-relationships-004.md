# Connecting Data by Keys and Choosing Join Algorithms

A learning event may contain `learnerId`, `courseId`, and `secondsSpent`, while the course title and instructor information live in another dataset. To build a report, a program must **connect records based on the relationship between their keys**. That operation is called a **join**.

In **Data Oriented Programming (DOP)**, a join is not just an SQL clause. It is a data transformation with a concrete contract: which keys are compared, which records are kept, how many times a key can match, and whether output ordering carries meaning. Only after clarifying semantics do we choose the implementation: nested loop, hash join, merge join, or index lookup. The choice also depends on dataset sizes, selectivity, memory, locality, batching, and parallel processing capabilities.

This lesson belongs to the **Data Relationships** chapter, helping you express explicit contracts, separate data from processing, avoid shared mutable state, and know when to optimize memory layout or join organization.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish primary keys, foreign keys, composite keys, and natural/business keys; explain unique constraints, `NULL`, and key normalization.
2. Accurately distinguish `INNER JOIN`, `LEFT JOIN`, `FULL OUTER JOIN`, `SEMI JOIN`, and `ANTI JOIN` regarding which records are retained.
3. Predict output row counts when relationships have `1:1`, `1:N`, or `N:M` cardinality.
4. Implement joins in Java using `Map`, building indexes without mutating source collections and protecting output results.
5. Compare complexities and applicability conditions of nested-loop join, hash join, sort-merge join, and index nested-loop join.
6. Catch common bugs caused by duplicate keys, misplaced filters, `NULL` semantic differences, output ordering, and multi-batch arrivals.
7. Select a join strategy based on real workloads, accounting for allocation cost, CPU caches, key skew, and distributed processing.

## 2. Running Problem: Enrollment Events and Courses

Suppose a learning platform has two record collections.

**`Course` collection:**

| id | title | category |
| --- | --- | --- |
| C01 | Java Fundamentals | Programming |
| C02 | Practical SQL | Database |
| C03 | Intro to DOP | Programming |

**`Enrollment` collection:**

| enrollmentId | learnerId | courseId |
| --- | --- | --- |
| E01 | U01 | C01 |
| E02 | U02 | C01 |
| E03 | U03 | C02 |
| E04 | U04 | C99 |

To display "which learner enrolled in which course," we compare:

~~~text
Enrollment.courseId == Course.id
~~~

`E01` and `E02` both find `C01`. `E03` finds `C02`. `E04` points to `C99`, which does not exist in the current `Course` collection.

This is an equality-key join (*equi-join*). Two more questions must be answered before writing code:

- **Should `E04` be kept in the result?** An enrollment audit report usually wants to see it to investigate missing data, whereas a report of valid courses only may exclude it.
- **Is `Course.id` unique?** If not, `E01` could match multiple courses and multiply output rows.

The same two datasets can yield different outputs depending on join type; no single join type can be treated as universally right for every business case.

## 3. Keys Define the Relationship; Uniqueness Defines Cardinality

A **key** is one or more fields used to identify, link, or group records.

| Key Type | Example | Meaning |
| --- | --- | --- |
| Primary key | `Course.id` | Unique, non-`NULL` identifier in a table |
| Foreign key | `Enrollment.courseId` | References an identifier in another table |
| Composite key | `(learnerId, courseId)` | Two or more fields combined to identify/compare |
| Business/natural key | Organization-issued course code | Meaningful in the domain; may change per business rules |
| Surrogate key | Dedicated UUID/generated ID | Provides stable identity when business attributes can change |

**Join keys must share semantics.** For instance, `Enrollment.courseId` and `Course.id` both represent course codes. Two fields both having type `String` does not mean they are the same kind of key; joining `learnerId` with `courseId` just because both are strings creates a nonsensical relationship.

### 3.1. `1:1`, `1:N`, and `N:M` Relationships

Suppose a key `k` appears `a(k)` times on the left side and `b(k)` times on the right side. Under an inner equi-join, the number of output pairs for key `k` is:

~~~text
rows(k) = a(k) * b(k)
totalRows = SUM(rows(k)) over all keys present on both sides
~~~

For example, key `C01` has 2 enrollments and 1 course: `2 × 1 = 2` pairs.

If both collections contain 3 records with key `C01`, a standard inner join yields `3 × 3 = 9` pairs — even if the application originally only wanted to attach one course title per enrollment. This is **row multiplication due to a many-to-many relationship**, not an algorithm bug.

| Relationship | Characteristic | What to Watch |
| --- | --- | --- |
| `1:1` | Join key unique on both sides | At most one match per record |
| `1:N` | Key unique on one side, repeated on the other | One parent record has many child records |
| `N:M` | Key can repeat on both sides | Output can grow rapidly as every matching combination is emitted |

If data should be `1:N`, enforce uniqueness on the `1` side. If the business allows `N:M`, do not use `Map<K, V>` which silently overwrites duplicate keys; use `Map<K, List<V>>` or an equivalent multi-value structure.

### 3.2. Integrity Constraints vs. Real-World Data

In relational databases, foreign keys can be protected with `FOREIGN KEY`, preventing `E04` from being written if `C99` does not exist — provided the constraint is declared, enabled, and applied to the relevant data.

In practice, joins also encounter sources outside a single transaction: bulk CSV imports, asynchronous messages, cached data, or two independent services. In such cases, records with missing references can appear temporarily and require an explicit policy: **reject, retain for investigation, wait for arriving data, or tolerate missing values per contract**.

Do not rely solely on static types to conclude a foreign key is valid. Two `String` values being identical still requires an authoritative data source to prove the relationship.

### 3.3. Normalizing Keys Before Joining

The following values may be treated as identical or distinct depending on the contract:

~~~text
"C01"
" C01 "
"c01"
"C０１"  (contains different Unicode characters)
~~~

Decide consistently whether course codes are case-sensitive, may contain whitespace, or require Unicode normalization. Never arbitrarily call `toLowerCase` or trim characters unless the source identification mechanism allows it.

A good DOP pattern is **normalizing right at the data ingestion boundary**, then storing normalized keys and applying identical rules to both sources. Re-normalizing on every lookup adds unnecessary cost and makes tracing errors harder.

## 4. How Different Join Types Change the Result Set

Using the data from Section 2, we can visualize common join operations:

| Join Type | Retained Records | What Happens to Unmatched `E04` (`C99`)? |
| --- | --- | --- |
| `INNER JOIN` | Only matching pairs from both sides | Excluded |
| `LEFT JOIN` | All left records, plus right data when matched | Kept; right-side fields missing |
| `RIGHT JOIN` | All right records, plus left data when matched | Not guaranteed to keep `E04` when it is on the left |
| `FULL OUTER JOIN` | All matching pairs plus unmatched records from both sides | Kept |
| `SEMI JOIN` | Left records that have **at least one** right match | Excluded |
| `ANTI JOIN` | Left records that have **no** right match | Kept |
| `CROSS JOIN` | Every combination of both sets, no key needed | `E04` paired with every course |

Distinguish **inner join** from **semi join**. If one enrollment matches two courses due to duplicate keys, inner join returns **two pairs**; semi join returns **one enrollment** confirming that at least one corresponding record exists.

### 4.1. INNER JOIN: Pairing Only Matching Keys

~~~sql
SELECT
    e.enrollment_id,
    e.learner_id,
    e.course_id,
    c.title
FROM enrollment AS e
JOIN course AS c
    ON e.course_id = c.id;
~~~

Result on the example data:

| enrollment_id | learner_id | course_id | title |
| --- | --- | --- | --- |
| E01 | U01 | C01 | Java Fundamentals |
| E02 | U02 | C01 | Java Fundamentals |
| E03 | U03 | C02 | Practical SQL |

`E04` has no match and is excluded. `C03` also does not appear because it has no enrollments yet.

### 4.2. LEFT JOIN: Keeping Everything on the Left

~~~sql
SELECT
    e.enrollment_id,
    e.course_id,
    c.title
FROM enrollment AS e
LEFT JOIN course AS c
    ON e.course_id = c.id;
~~~

The result includes `E04` with `c.title = NULL`. Here `NULL` indicates **no matching course record exists**, which is distinct from an empty string or a course literally named `NULL`.

If `Course.id` is unique, a left join from `Enrollment` to `Course` on that key produces **exactly one output row per enrollment**, including unmatched enrollments. If `Course` has duplicate keys, the result can contain more rows than enrollments.

### 4.3. FULL OUTER JOIN: Keeping Both Sides

~~~sql
SELECT
    e.enrollment_id,
    e.course_id AS enrollment_course_id,
    c.id AS course_id,
    c.title
FROM enrollment AS e
FULL OUTER JOIN course AS c
    ON e.course_id = c.id;
~~~

Besides unmatched `E04`, the output includes `C03`, which has no enrollments yet. This join is useful when **reconciling** two systems. Some DBMSs do not support `FULL OUTER JOIN` syntax directly; in that case, simulate it using joins/unions with an explicit duplicate-handling contract.

### 4.4. SEMI JOIN and ANTI JOIN: Existence vs. Non-Existence Questions

To find enrollments with a valid course without multiplying rows if a key matches multiple right-side records:

~~~sql
SELECT e.*
FROM enrollment AS e
WHERE EXISTS (
    SELECT 1
    FROM course AS c
    WHERE c.id = e.course_id
);
~~~

To find enrollments pointing to non-existent courses:

~~~sql
SELECT e.*
FROM enrollment AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM course AS c
    WHERE c.id = e.course_id
);
~~~

`EXISTS` and `NOT EXISTS` clearly express **existence checks**; query optimizers can turn them into appropriate semi/anti joins. They are usually clearer to reason about than joining and removing duplicates with `DISTINCT`.

### 4.5. CROSS JOIN

~~~sql
SELECT e.enrollment_id, c.id
FROM enrollment AS e
CROSS JOIN course AS c;
~~~

With 4 enrollments and 3 courses, the result has **12 rows**. Use only when all combinations are truly required, such as building a parameter matrix or all option pairs. Forgetting the `ON` condition when writing a join can accidentally produce a huge Cartesian product.

## 5. SQL Subtleties That Easily Break Reports

### 5.1. `ON` Conditions and `WHERE` Conditions Are Not Always Equivalent

Suppose you need to show **all enrollments**, but only include course titles from the `Programming` category.

~~~sql
-- Keep every enrollment, even when the course does not match the filter.
SELECT e.enrollment_id, c.title
FROM enrollment AS e
LEFT JOIN course AS c
    ON e.course_id = c.id
   AND c.category = 'Programming';
~~~

Here `E03` (for the SQL course) still appears with `c.title` as `NULL`, because the filter condition sits inside the right-side matching clause.

If moved to `WHERE`:

~~~sql
-- Keep only rows whose course belongs to Programming.
SELECT e.enrollment_id, c.title
FROM enrollment AS e
LEFT JOIN course AS c
    ON e.course_id = c.id
WHERE c.category = 'Programming';
~~~

Now rows with `c.category = NULL` are discarded because the `WHERE` predicate does not evaluate to true, making the result behave nearly like an inner join in this case. **Where you place a filter is a semantic decision**, not just a performance one.

### 5.2. `COUNT(*)` After LEFT JOIN

To count enrollments for every course, including courses with zero learners:

~~~sql
SELECT c.id, c.title, COUNT(e.enrollment_id) AS enrollments
FROM course AS c
LEFT JOIN enrollment AS e
    ON e.course_id = c.id
GROUP BY c.id, c.title;
~~~

`COUNT(e.enrollment_id)` counts non-`NULL` values, so `C03` yields `0`. Meanwhile, `COUNT(*)` counts rows generated by the left join itself, so `C03` could receive `1` — wrong when the intended meaning is "actual enrollments."

This assumes `e.enrollment_id` is never `NULL` when an enrollment genuinely exists, typically enforced by a primary key.

### 5.3. `NULL` Has Special Semantics

In SQL, comparing `NULL = NULL` does not return `TRUE`; it returns the logical value **UNKNOWN**. Therefore, standard `=` equi-joins **do not match two `NULL` keys together**.

Conversely, in a Java `HashMap`, `null` can be used as a key and match another `null` if the developer allows it. Two systems can therefore yield different join results without a unified missing-key policy.

A clear contract should pick one direction:

- **Disallow `null` join keys:** validate at boundaries; simple and safe for mandatory identifiers.
- **Keep missing values but never match them:** omit from index or treat as unmatched rows.
- **Match missing values by custom rule:** model and test explicitly, as it differs from default SQL equi-joins.

Never use a sentinel key like `"UNKNOWN"` if it could collide with real data keys.

### 5.4. Result Ordering Is Not Automatically Guaranteed

SQL makes no ordering guarantee without `ORDER BY`. Even if a nested-loop join happens to return rows in the first table's order, changing execution plans or adding an index can alter ordering.

When a report requires stability, use `ORDER BY` on enough comparison keys to establish a **deterministic order**, for example:

~~~sql
ORDER BY e.enrollment_id, c.id
~~~

If two rows can still tie on sort fields, append an appropriate unique identifier. Similarly, in Java code, do not depend on `HashMap` iteration order.

## 6. Four Join Algorithm Families and Typical Costs

Notation:

- `N`: number of left-side records.
- `M`: number of right-side records.
- `K`: number of matched result pairs actually produced.
- The complexities below are estimates under standard models; I/O, allocations, key distribution, and implementations can shift real results.

| Algorithm | Idea | Typical Time Cost | When Suitable |
| --- | --- | --- | --- |
| Nested-loop join | For each left record, scan right records | `O(N × M + K)` | Small sets, arbitrary join predicates, simple to implement |
| Hash join | Build hash table on one side, probe with the other | Expected `O(N + M + K)` | Equi-join, one side fits sufficiently in memory |
| Sort-merge join | Sort both sides by key, then scan and merge key groups | `O(N log N + M log M + K)` if sorting is needed; `O(N + M + K)` if already sorted | Large sets, pre-sorted data, suitable range/equality joins |
| Index nested-loop join | For each outer key, look up in the inner side's index | Roughly `O(N × log M + K)` with balanced tree index; I/O-dependent | Small/heavily filtered outer side, well-indexed inner side |

No algorithm is universally optimal. `K` can grow huge under `N:M` relationships, so **result materialization cost** can dominate even when finding matches is fast.

### 6.1. Nested-Loop Join

Simple idea:

~~~java
for (Enrollment enrollment : enrollments) {
    for (Course course : courses) {
        if (enrollment.courseId().equals(course.id())) {
            // Record matching pair.
        }
    }
}
~~~

With `N=100,000` and `M=100,000`, naive checking requires roughly `10^10` comparisons. Yet if `M=3` and `N=20`, a nested loop is trivial to understand and fast enough without index construction overhead.

Nested loops are also flexible for non-equality join conditions, such as checking if an event timestamp falls within another record's validity interval. For interval conditions, specialized algorithms/indexes may outperform pure nested loops.

### 6.2. Hash Join

For equi-joins, we can build `Map<courseId, Course>`, then iterate through enrollments and look up `courseId`. Hash tables provide expected near-`O(1)` key lookups given good hash distribution.

~~~text
Build (Course):
  C01 -> Course(C01, Java Fundamentals)
  C02 -> Course(C02, Practical SQL)
  C03 -> Course(C03, Intro to DOP)

Probe (Enrollment):
  E01.courseId=C01 -> found
  E02.courseId=C01 -> found
  E03.courseId=C02 -> found
  E04.courseId=C99 -> not found
~~~

If the build-side key is **not unique**, a single-value `Map<K, V>` loses rows. You need `Map<K, List<V>>` to preserve all matching records.

**Memory:** hash joins must build and keep the build-side index in RAM or implement partitioning/disk spilling. In databases, optimizers often consider the smaller or post-filter side to minimize build size.

### 6.3. Sort-Merge Join

Suppose both collections are sorted by `courseId`:

~~~text
Enrollment keys: [C01, C01, C02, C99]
Course keys:     [C01, C02, C03]
~~~

Two pointers advance through both sorted inputs:

- If the left key is smaller, advance the left pointer.
- If the right key is smaller, advance the right pointer.
- If equal, pair **every combination** within the two equal-key groups, then move past the group.

Duplicate-key groups must be handled accurately. If one side has `a` records with the same key and the other has `b` records, produce `a × b` pairs rather than matching once and skipping the rest of the group.

If both collections are already sorted by key or read in an appropriate index order, merge join avoids expensive sorting. If both must be sorted from scratch, total cost includes sorting and intermediate materialization.

### 6.4. Index Nested-Loop Join

Suppose only 20 enrollments need course titles enriched, while the course table is massive yet has a B-tree index on `course.id`. We can look up each of the 20 enrollments' keys via the index.

Unlike hash join, which builds a temporary index, index nested-loop leverages an **existing index** on the inner side. It fits when the outer side is small after filtering or queries access highly selective keys.

Conversely, millions of individual lookups can trigger random I/O, raising latency. When data is huge and sequential reads dominate, hash or merge joins can win despite preparation cost.

## 7. Java 17: Hash Join with Unique Keys and Contract-Explicit LEFT JOIN

Let us build a complete example with no database required. Each `Course` has a unique `id`; each `Enrollment` has a `courseId`. Inputs are lists of records; outputs are new lists of records. The index exists solely within the scope of the processing step.

Save the following in `RelationshipJoinDemo.java` and run with Java 17 or newer:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class RelationshipJoinDemo {
    private RelationshipJoinDemo() {}

    public record Course(String id, String title) {
        public Course {
            id = requireId(id, "course.id");
            title = requireId(title, "course.title");
        }
    }

    public record Enrollment(
            String id, String learnerId, String courseId
    ) {
        public Enrollment {
            id = requireId(id, "enrollment.id");
            learnerId = requireId(learnerId, "learnerId");
            courseId = requireId(courseId, "courseId");
        }
    }

    public record EnrollmentView(
            Enrollment enrollment,
            Optional<Course> course
    ) {
        public EnrollmentView {
            Objects.requireNonNull(enrollment, "enrollment");
            Objects.requireNonNull(course, "course");
        }
    }

    private static String requireId(String raw, String field) {
        String text = Objects.requireNonNull(raw, field).strip();
        if (text.isEmpty()) {
            throw new IllegalArgumentException(field + " is empty");
        }
        return text;
    }

    // Build index, rejecting duplicate keys instead of silently overwriting.
    private static Map<String, Course> indexCourses(
            List<Course> courses
    ) {
        Objects.requireNonNull(courses, "courses");
        Map<String, Course> index = new HashMap<>();

        for (Course course : courses) {
            Objects.requireNonNull(course, "course");
            Course previous = index.putIfAbsent(
                    course.id(), course
            );
            if (previous != null) {
                throw new IllegalArgumentException(
                        "Duplicate Course.id: " + course.id()
                );
            }
        }
        return index;
    }

    // Retain every enrollment in input order.
    public static List<EnrollmentView> leftJoin(
            List<Enrollment> enrollments,
            List<Course> courses
    ) {
        Objects.requireNonNull(enrollments, "enrollments");
        Map<String, Course> byId = indexCourses(courses);

        List<EnrollmentView> output = new ArrayList<>();
        for (Enrollment enrollment : enrollments) {
            Objects.requireNonNull(enrollment, "enrollment");

            output.add(new EnrollmentView(
                    enrollment,
                    Optional.ofNullable(byId.get(enrollment.courseId()))
            ));
        }
        return List.copyOf(output);
    }

    // Only enrollments with a matching course.
    public static List<EnrollmentView> innerJoin(
            List<Enrollment> enrollments,
            List<Course> courses
    ) {
        return leftJoin(enrollments, courses).stream()
                .filter(view -> view.course().isPresent())
                .toList();
    }

    // Only enrollments without a matching course.
    public static List<Enrollment> antiJoin(
            List<Enrollment> enrollments,
            List<Course> courses
    ) {
        return leftJoin(enrollments, courses).stream()
                .filter(view -> view.course().isEmpty())
                .map(EnrollmentView::enrollment)
                .toList();
    }

    public static void main(String[] args) {
        List<Course> courses = List.of(
                new Course("C01", "Java Fundamentals"),
                new Course("C02", "Practical SQL"),
                new Course("C03", "Intro to DOP")
        );
        List<Enrollment> enrollments = List.of(
                new Enrollment("E01", "U01", "C01"),
                new Enrollment("E02", "U02", "C01"),
                new Enrollment("E03", "U03", "C02"),
                new Enrollment("E04", "U04", "C99")
        );

        var left = leftJoin(enrollments, courses);
        var inner = innerJoin(enrollments, courses);
        var unmatched = antiJoin(enrollments, courses);

        System.out.println(left.size());     // 4
        System.out.println(inner.size());    // 3
        System.out.println(unmatched.size()); // 1
        System.out.println(
                unmatched.get(0).courseId()
        ); // C99

        System.out.println(
                left.get(3).course().isEmpty()
        ); // true
    }
}
~~~

### 7.1. Why Does This Fit DOP?

- **Input contract:** `Course` and `Enrollment` have explicit fields; IDs are validated non-empty.
- **Relationship:** `Enrollment.courseId = Course.id` is stated directly at index lookup time.
- **Uniqueness:** `indexCourses` uses `putIfAbsent` and throws on duplicate `Course.id` rather than silently picking one by order.
- **Explicit unmatched state:** `Optional<Course>` distinguishes a present course from an absent one without fabricating placeholder objects with dummy codes.
- **Bounded mutable state:** `HashMap` and `ArrayList` are local working containers; never retained for mutation after returning.
- **External API output:** `List.copyOf` returns an unmodifiable list; child records contain only components with no mutation APIs.
- **Result order:** looping follows `enrollments`, so left join preserves input order, though one should never extrapolate from this example that every join or SQL query has such ordering.

Expected complexity: building index `O(M)`, scanning enrollments and probing keys `O(N)`, generating `O(N)` output since each enrollment matches at most one course. Auxiliary memory is `O(M)` for the index and `O(N)` for output.

To avoid two passes over the data for `innerJoin` or `antiJoin` in the example, specialized loops sharing the index can be written; here clarity of semantics for learners is prioritized.

### 7.2. Why Not Use `Map.put` Without Checking?

If you write:

~~~java
Map<String, Course> byId = new HashMap<>();
for (Course course : courses) {
    byId.put(course.id(), course);
}
~~~

and two courses share an `id`, the later record overwrites the earlier one. The result is no longer a standard relational join, because one or more matching pairs were silently dropped.

When a key must be unique, **check the constraint first**. When keys are allowed to repeat, **use a multi-value index**.

## 8. Joining Many-to-Many Relationships Must Keep All Matching Pairs

Suppose each course has multiple `StudyEvent` and multiple `CourseTag` records:

~~~text
StudyEvent:
  A1 -> C01
  A2 -> C01

CourseTag:
  Java     -> C01
  Beginner -> C01
  DOP      -> C01
~~~

Joining on `courseId = C01` yields **2 × 3 = 6** pairs. This is relational semantics, even if the application might prefer grouping tags per event.

To perform a hash join preserving duplicate keys:

~~~java
// Illustrative record collections.
record StudyEvent(String id, String courseId) {}
record CourseTag(String tag, String courseId) {}
record EventTag(StudyEvent event, CourseTag tag) {}

// Placed inside a Java processing class.
static List<EventTag> joinTags(
        List<StudyEvent> events,
        List<CourseTag> tags
) {
    Map<String, List<CourseTag>> tagsByCourse =
            new HashMap<>();

    for (CourseTag tag : tags) {
        tagsByCourse
                .computeIfAbsent(
                        tag.courseId(), key -> new ArrayList<>()
                )
                .add(tag);
    }

    List<EventTag> output = new ArrayList<>();
    for (StudyEvent event : events) {
        for (CourseTag tag : tagsByCourse.getOrDefault(
                event.courseId(), List.of()
        )) {
            output.add(new EventTag(event, tag));
        }
    }
    return List.copyOf(output);
}
~~~

This snippet assumes input lists and elements are validated, `courseId` is non-`null`, and nothing mutates concurrently. It retains every `CourseTag` in each group without overwriting. Result ordering follows `events` order and bucket insertion order, which is not equivalent to SQL guarantees without `ORDER BY`.

Expected complexity is `O(N + M + K)`, where `K` is the number of emitted pairs. Memory can grow sharply due to `K` itself, even when the index is small.

**Key design question:** do we truly need to materialize `K` pairs into a list? If only counting tags per course, an aggregation computes the counts without constructing an `EventTag` for every pair. Pick result shapes matching what consumers need.

## 9. Choosing a Join Algorithm by Workload

Suppose we have two datasets:

~~~text
Left:  10,000,000 learning events
Right: 50,000 course records
Join:  event.courseId = course.id
~~~

If `course.id` is unique, a hash join building an index over 50,000 courses and probing with 10 million events can be reasonable **if the index fits in memory and the operation is an equi-join**.

Now consider another query:

~~~text
Left:  20 events for one learner
Right: 10,000,000 course-version records indexed by courseId
~~~

To query 20 events, index nested-loop avoids scanning or re-indexing the entire massive table.

Conversely, if both collections are already sorted by key from an upstream pipeline stage, sort-merge join can leverage the existing order.

### 9.1. Decision Checklist

| Question | Common Consequence |
| --- | --- |
| Is the join predicate `=` or a range/inequality? | Hash join works best for equi-joins; ranges may need merge or specialized indexes |
| Does one side have unique keys? | Determines cardinality and whether `Map<K, V>` is safe |
| How many rows on each side **after filtering**? | Post-filter size matters more than full table size |
| Which side fits comfortably in RAM? | Determines feasibility of an in-memory hash index |
| Are collections already sorted by key? | Merge join can skip sorting |
| Is there an existing persistent index supporting the join? | Index nested-loop saves index-building cost |
| Are keys uniformly distributed or heavily skewed? | Hot keys can produce huge pair counts and parallel imbalance |
| Does output truly need every pair? | Semi join or aggregation can shrink output dramatically |
| Is output ordering required? | Choose sort/`ORDER BY` or explicit order preservation |
| Can data mutate during the join? | Requires snapshots, transactions, or point-in-time consistency contracts |

Algorithm selection must not rely solely on initial row counts. A highly selective filter can shrink a huge table into a tiny set; filter and join ordering can drastically shift cost.

### 9.2. Statistics and Query Planners

Relational DBMSs typically include a *query optimizer* to estimate cardinality, scan costs, indexes, table sizes, and key distributions. Mechanisms and accuracy depend on the DBMS and up-to-date statistics.

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT e.enrollment_id, c.title
FROM enrollment AS e
JOIN course AS c
    ON e.course_id = c.id
WHERE e.status = 'COMPLETED';
~~~

`EXPLAIN` shows the chosen plan; `ANALYZE` **actually executes the query** to measure real timings and row counts; `BUFFERS` adds buffer-access metrics. Use on appropriate data and environments, exercising particular caution with write queries when `ANALYZE` is enabled.

What to inspect:

- How far off are cardinality estimates from actual rows?
- Are filters applied before or after the join?
- Does the hash table consume large memory or spill to disk?
- Are many index lookups causing random I/O?
- Is total response time dominated by sorting, network, or materialization?

Where appropriate, indexes on `enrollment.course_id` or filtered columns help queries, yet **adding indexes does not guarantee every query speeds up**: indexes consume space and add maintenance cost on writes.

## 10. Designing the Data Contract Before Optimizing Joins

To join accurately in DOP, document:

1. **Schemas:** required fields, types, ID normalization rules, data versions.
2. **Relationship:** key predicate, e.g. `Enrollment.courseId = Course.id`.
3. **Cardinality:** `Course.id` unique; multiple enrollments may point to the same course.
4. **Unmatched record policy:** reject, keep via left join, or separate into an error list.
5. **Duplicate key policy:** data error or valid `N:M` relationship?
6. **Temporal semantics:** use the current course title or the title at enrollment time?
7. **Stability:** what ordering, snapshot, and consistency levels are required?
8. **Output:** joined records, counts, groups, summary reports, or just an existence flag?

For instance, an endpoint "Enrollments and course titles" might publish:

~~~json
{
  "enrollmentId": "E01",
  "learnerId": "U01",
  "courseId": "C01",
  "courseTitle": "Java Fundamentals"
}
~~~

If `C01` cannot be found, the API must decide whether to return `courseTitle: null`, fail with a data error, or omit the row. Each option carries a different meaning for callers.

An endpoint "Check if enrollment has a valid course" may only need a semi join returning a `boolean` or valid ID set, saving the work of building full joined DTOs when course titles are unused.

## 11. Temporal Joins: Key Equality Is Not Enough

Real data relationships can **change over time**. Suppose course `C01` is renamed on June 1. If a May historical report joins `Enrollment.courseId` against the current course record, it displays the new title rather than the title shown at enrollment time.

A versioned table might contain:

~~~text
courseId | title       | validFrom  | validTo
---------+-------------+------------+------------
C01      | Java 101    | 2026-01-01 | 2026-06-01
C01      | Java Basic  | 2026-06-01 | NULL
~~~

When the course title at enrollment time is needed, the join must compare **keys and validity intervals**:

~~~sql
SELECT e.enrollment_id, v.title
FROM enrollment AS e
JOIN course_version AS v
    ON e.course_id = v.course_id
   AND e.enrolled_at >= v.valid_from
   AND (
       v.valid_to IS NULL
       OR e.enrolled_at < v.valid_to
   );
~~~

This is a *temporal join* or *as-of join* over validity intervals. The contract must guarantee versions sharing `courseId` **do not overlap in time** if an enrollment must match at most one version. Overlapping intervals will multiply join rows.

Note: differences between when an **event occurred** and when **the system received it** also affect results. For late-arriving data, establish rules for storing/reading versions and recomputing reports; you cannot simply pick the latest received record and assume it represents accurate history.

## 12. Batch Joins and Distributed Systems

When data exceeds single-process memory or arrives across batches, joins require additional orchestration strategies.

### 12.1. Never Assume Every Batch Is Complete

Suppose `Enrollment(E04, C99)` arrives in batch 1 while `Course(C99)` arrives in batch 2. Checking only the current batch can falsely flag `E04` as permanently invalid.

Clarify completeness boundaries:

- **Closed batch:** inputs already include all relevant courses; orphan checks can run immediately.
- **Asynchronous streams:** join outputs may be temporarily incomplete; retain state, wait timeouts, update triggers on late data arrival, or explicit tolerance rules.
- **Versioned snapshots:** join sources at a defined consistency point; avoid mixing an old snapshot with newer data unless permitted by business rules.

### 12.2. Broadcast Joins and Partitioned Joins

In distributed systems, if one side is small, you can **broadcast** it to all workers processing the large side. This reduces network shuffling of the large side at the cost of memory replication for the small side.

When both sides are large, **partition both using the same hash function on the join key**, routing records with matching keys to the same worker. Each worker runs a local join, then results are combined.

~~~text
Enrollment -- hash(courseId) --> Worker partition k
Course     -- hash(id) -------> Worker partition k
                                    |
                                    v
                              Local hash join
~~~

If one key is overwhelmingly popular, the worker receiving it can become overloaded even when total rows across other keys distribute evenly. This is **data skew**: an `N:M` relationship on a hot key can also explode output volume. You may need key splitting/salting, an alternate plan, or changed output requirements to avoid materializing every combination.

### 12.3. Incremental Join Option

If new enrollments arrive continuously while the course catalog rarely changes, you can build and reuse a course index, probing only incoming enrollments. Conversely, when courses are added or edited, determine whether previously processed enrollments must be re-joined.

Incremental joins reduce repeated computation at the expense of state, index-update logic, edit/delete handling, and consistency policies. In DOP, this trades off **simple recomputation from source data** against **maintaining derived state for speed**.

## 13. How Memory Layout, Locality, ECS, and SIMD Affect Joins

A DOP program often chooses data representations around access patterns, not just domain models.

**Array of Structures (AoS):** each enrollment is a record holding `id`, `learnerId`, `courseId`. Convenient for reading full enrollment details, passing over APIs, and local contract checks.

**Structure of Arrays (SoA):** enrollment IDs, learner IDs, and course IDs live in separate columns/arrays. When scanning `courseId` to probe an index, the program reads only the key column without touching unrelated fields.

~~~text
Logical AoS:
  [ E01 | U01 | C01 ]
  [ E02 | U02 | C01 ]
  [ E03 | U03 | C02 ]

SoA:
  enrollmentIds: [E01, E02, E03]
  learnerIds:    [U01, U02, U03]
  courseIds:     [C01, C01, C02]
~~~

In Java, `List<Enrollment>` is a list of object references and does not inherently have contiguous inline struct layout as in systems languages. With columnar storage or dictionary encoding, key comparisons can be cheaper with better locality, though conversion overhead, aligned column indexing, and key consistency must be accounted for.

**Hash joins exhibit relatively random memory access:** even while scanning `courseIds` sequentially, probing a hash table touches scattered memory locations. Real throughput depends on hash table layout, load factor, key distribution, and CPU cache efficiency.

**Sort-merge joins can favor sequential access:** once sorted, the algorithm advances through contiguous key ranges, often aiding prefetching and locality, though sorting itself can be costly.

**SIMD:** numeric key comparisons or columnar operations can leverage vectorization in some engines; however, not every part of a hash join, index probe, or string join automatically vectorizes. Never claim a Java `Map` uses SIMD simply because inputs are batched.

**ECS (Entity–Component–System):** when entities carry components like `Position` and `Velocity`, a system iterating over entities sharing **the same component set** resembles a join or ID-based lookup. Many ECS implementations use archetype layouts or sparse sets for fast queries rather than SQL-style joins. The takeaway is **separating data from processing systems and choosing relationship representations around real access patterns**.

A useful rule: **optimize joins after clarifying semantics and cardinality**. An incorrect join or unintended row multiplication can slow the whole system even with a heavily tuned hash implementation.

## 14. Common Mistakes

**Mistake 1 — Joining two fields just because they share a type.** `String` does not prove shared key semantics. You need an identifier contract and common normalization rules.

**Mistake 2 — Not enforcing uniqueness on the `1` side.** `Map.put` overwrites data, while SQL joins multiply rows. Both outcomes can diverge from business intent.

**Mistake 3 — Using `INNER JOIN` when missing-reference rows must be kept.** Orphan rows vanish silently, hiding data bugs. Use left/anti joins or explicit reconciliation workflows.

**Mistake 4 — Using `LEFT JOIN` and filtering right-side columns in `WHERE`.** Unmatched rows get filtered out, changing the "keep all left rows" semantics.

**Mistake 5 — Using `COUNT(*)` to count right-side records after a left join.** Unmatched rows still get counted. Pick a right-side column guaranteed non-`NULL` when matched.

**Mistake 6 — Forgetting `NULL` handling.** SQL `NULL` never matches via `=`; Java code may treat `null` differently. Unify the policy.

**Mistake 7 — Assuming results have inherent order.** SQL queries without `ORDER BY` guarantee no order; `HashMap` guarantees no key order.

**Mistake 8 — Checking one batch and concluding global validity.** Matching records may sit in another batch or arrive late.

**Mistake 9 — Assuming hash join is always fastest.** Small datasets, existing indexes, pre-sorted keys, or limited RAM can favor other strategies.

**Mistake 10 — Evaluating join cost while ignoring output size.** `N:M` relationships can generate huge `K`; building pair lists, network transfer, and API serialization may dominate.

**Mistake 11 — Mixing data from different points in time.** Joining current catalog entries onto historical events breaks snapshot semantics. Use temporal joins or versioned dimensions.

**Mistake 12 — Exposing mutable indexes or accumulators.** Results can mutate when external code updates shared structures; keep local work areas separate from published outputs.

## 15. Practice Exercises

Given two tables:

**`Course`**

| id | name | active |
| --- | --- | --- |
| A | Java | true |
| B | SQL | false |
| C | DOP | true |

**`Enrollment`**

| enrollmentId | learnerId | courseId |
| --- | --- | --- |
| 1 | U01 | A |
| 2 | U02 | A |
| 3 | U03 | B |
| 4 | U04 | X |
| 5 | U05 | C |

### 15.1. Questions

1. How many rows does an `INNER JOIN` from Enrollment to Course by key return? Which enrollment is excluded?
2. How many rows does a `LEFT JOIN` return? For the enrollment with `courseId=X`, what value does the course name have?
3. If a second Course record also with `id=A` is added, how many rows will inner join produce? Why?
4. Write SQL finding enrollments **without a matching course** using `NOT EXISTS`.
5. Write SQL counting enrollments for every course, including courses with zero enrollments. State the difference between `COUNT(*)` and `COUNT(e.enrollment_id)`.
6. To find only which enrollments registered for an active course, should you use inner join, semi join, or anti join?
7. Pick an algorithm for 50 enrollments against 20 million courses indexed on `id`. What would you pick for 20 million enrollments against 50 thousand courses fitting in RAM?
8. If both tables are already sorted by `courseId`/`id` and both are huge, which algorithm is worth testing? Why?
9. If courses have multiple title versions over time, how can joining solely on `courseId` go wrong?
10. With data arriving asynchronously from two services, how do you distinguish a "temporary mismatch" from a "true foreign-key violation"?

### 15.2. Answer Hints

1. Inner join returns 4 rows, because `X` does not exist in Course; enrollment `4` is dropped.
2. Left join returns 5 rows if `Course.id` is unique. Enrollment `4` is kept with `NULL` for the right-side course name.
3. Course `A` has 2 rows and Enrollment `A` has 2 rows, so key `A` alone yields `2 × 2 = 4` pairs (previously 2). Two other enrollments match `B` and `C` for 2 more pairs, totaling **6** inner-join rows. If `id` is truly a primary key, this duplicate data should be blocked upfront.
4. Use:

   ~~~sql
   SELECT e.*
   FROM enrollment AS e
   WHERE NOT EXISTS (
       SELECT 1
       FROM course AS c
       WHERE c.id = e.course_id
   );
   ~~~

5. Use `Course LEFT JOIN Enrollment`, group by course key, and use `COUNT(e.enrollment_id)`. `COUNT(*)` counts the null-padded row produced by left join when no enrollment exists.
6. If you only need enrollments satisfying the existence of an `active = true` course, `EXISTS`/semi join expresses intent accurately and avoids row multiplication if right-side data has duplicates.
7. With 50 enrollments, key lookups on the index can be cheap. With 20 million enrollments and 50 thousand courses fitting in RAM, building a course hash index and probing with enrollments is worth benchmarking.
8. Sort-merge join leverages existing sort order for sequential scans. Still consider duplicate-key groups and output size.
9. It can pick the current title instead of the title at enrollment time, or multiply rows if the version table contains multiple rows for the same `courseId`.
10. Specify data snapshots, completeness cutoffs, wait windows, or reconciliation workflows. You cannot conclude permanently from an incomplete batch.

### 15.3. Advanced Challenge

Write a Java function taking lists of `Course` and `Enrollment` and returning:

- Valid enrollments enriched with course info.
- Orphan enrollments for investigation.
- An `enrollmentCountByCourseId` report.
- Courses with zero learners.

Keep all input collections unmodified, use `Map`/`Set` as local indexes, enforce unique `Course.id`, and return an unmodifiable result snapshot. Then add tests verifying equivalence against SQL with the same contract, covering empty sets, duplicate keys, `null`, and multiple enrollments sharing a course.

Benchmark time and memory for two approaches:

1. Nested loop over both lists.
2. Hash index on one side probed by the other.

Test varying `N, M` sizes (one side tiny, both large, heavy duplicate keys, many unmatched records) and observe when index-building overhead pays off.

## 16. Self-Check Questions

1. How do primary keys and foreign keys differ? Why is sharing the same data type insufficient to define a relationship?
2. With `a(k)=4` and `b(k)=6`, how many pairs does an inner join produce for key `k`?
3. How does `INNER JOIN` differ from `SEMI JOIN` when a key appears multiple times on the right?
4. How does `LEFT JOIN` retain unmatched records?
5. When does `NOT EXISTS` express a requirement more accurately than joining followed by `DISTINCT`?
6. Why can filter conditions in `ON` vs. `WHERE` yield different results on outer joins?
7. What data loss can `Map<K, V>` cause when keys are not unique?
8. How does hash join differ from index nested-loop join regarding index preparation?
9. Why must merge join process **entire duplicate-key groups**, not just the first two elements of each group?
10. Why should join plans consider `K` (output rows) alongside `N` and `M`?
11. How do SQL `NULL` and Java `null` affect key comparisons?
12. Which factors guide DOP's choice between AoS, SoA, or indexes during joins?
13. When do temporal joins require validity intervals?
14. Why can batched data produce false orphans, and what policies resolve this?

## 17. Summary

**A join connects records according to a relationship defined by keys and accompanying predicates.** Accurate joins require clarifying uniqueness, relationship cardinality, unmatched-row retention, `NULL` key handling, temporal rules, and output ordering requirements.

For equi-joins, **hash join** is typically effective when an index fits on one side; **nested-loop** suits tiny sets or flexible predicates; **index nested-loop** leverages existing indexes when the outer side is selective; **sort-merge** is worth considering when data is pre-sorted or large ordered processing is needed. No choice is independent of output row count, memory, locality, and I/O costs.

In Data Oriented Programming, **express the data contract first, scope indexes and temporary state to the processing step, and publish results with clear semantics**. AoS, SoA, batching, ECS, and SIMD can improve performance on certain workloads, but only when the join preserves exact semantics and is measured on representative data.
