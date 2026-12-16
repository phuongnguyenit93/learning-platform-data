# Java Records: Representing Values and the Limits of Shallow Immutability

In **Data Oriented Programming (DOP)**, design typically begins with data shape, validity contracts, and how data flows through transformations. Java `record` is a useful tool for this approach: concisely declaring a named, typed group of values bound together and accessed through a clear API.

However, **`record` does not mean deep immutability**. A record's fields cannot be reassigned after initialization, but objects referenced by those fields can still mutate. Understanding that boundary is essential for writing testable code, reducing unintended mutable state, and choosing suitable representations when high performance is needed.

This lesson belongs to the **Data Representation** chapter, focusing on Java record syntax, value contracts, equality rules, defensive copying, performance limits, and placing records into a data-processing pipeline. Examples use **Java 16 or later**, when records became a standard language feature.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Declare a record and explain the automatically generated constructor, accessors, `equals`, `hashCode`, and `toString`.
2. Distinguish **non-reassignable fields**, **mutable referenced objects**, and **deep immutability**.
3. Write compact constructors to validate and normalize data at initialization time.
4. Perform defensive copying in the right direction when a record contains a `List`, array, or mutable object.
5. Recognize pitfalls around `equals`/`hashCode` for records containing arrays or components with mutable state.
6. Use records as input/output data contracts, separate processing from record state, and know when to choose another structure.

## 2. What Is a Record?

A **record class** is a class form supported by Java to represent a fixed set of data components. For example, a learning event comprising learner ID, course ID, seconds spent, and outcome:

~~~java
// LearningEvent.java
import java.util.Objects;

public record LearningEvent(
        String learnerId,
        String courseId,
        long secondsSpent,
        Outcome outcome
) {
    public enum Outcome {
        STARTED, COMPLETED
    }

    public LearningEvent {
        learnerId = Objects.requireNonNull(learnerId, "learnerId").strip();
        courseId = Objects.requireNonNull(courseId, "courseId").strip();
        Objects.requireNonNull(outcome, "outcome");

        if (learnerId.isEmpty() || courseId.isEmpty()) {
            throw new IllegalArgumentException("Mã định danh không được rỗng");
        }
        if (secondsSpent < 0) {
            throw new IllegalArgumentException("Số giây không được âm");
        }
    }
}
~~~

The record declares four **components**. Java generates the corresponding core members:

| Member | For `LearningEvent` | Meaning |
| --- | --- | --- |
| Instance fields | `private final String learnerId`, etc. | Field reference/value cannot be reassigned after construction |
| Canonical constructor | Takes four parameters in exact component order | Fully initializes record state |
| Accessors | `learnerId()`, `courseId()`, `secondsSpent()`, `outcome()` | Reads component values; not `getLearnerId()` |
| `equals(Object)` | Compares records of the same type by components | Defines component-based equality |
| `hashCode()` | Computes hash code from components | Used in `HashMap`/`HashSet` |
| `toString()` | String describing type and component values | Useful for logging and debugging; not a formal data exchange format |

In this example, `public LearningEvent { ... }` is a **compact canonical constructor**: we validate and normalize the parameters; the compiler assigns the fields from the parameter values automatically *after* the constructor body completes.

~~~java
var a = new LearningEvent(
        " L01 ", "C02", 180, LearningEvent.Outcome.COMPLETED
);
var b = new LearningEvent(
        "L01", "C02", 180, LearningEvent.Outcome.COMPLETED
);

System.out.println(a.learnerId()); // L01 (leading/trailing whitespace stripped)
System.out.println(a.equals(b));   // true
System.out.println(a.hashCode() == b.hashCode()); // true
~~~

Here, component-based equality works as expected because `String`, `long`, and `enum` all have appropriate semantics for an event value.

### 2.1. Records Reduce Boilerplate, Yet Remain Java Classes

A record is not a passive struct with special syntax only. It can have:

- Instance methods and `static` methods.
- Secondary constructors, though any secondary constructor must delegate to the canonical constructor via `this(...)`.
- Validation and normalization blocks inside the compact constructor.
- Interface implementations (`implements`), including interfaces shared by other components in the system.

In exchange, records have intentional constraints:

- A record is implicitly `final` and extends `java.lang.Record`; it cannot extend another class or be subclassed.
- It cannot declare additional **instance** fields beyond its components; `static` fields are allowed.
- There are no generated setters, and initialized component fields cannot be reassigned.
- A record publicly exposes its data shape through component names and types. Consequently, changing components can be an API contract change for callers.

> Suitable design pattern: use records to represent **"which components make up a value"**. Place long-lived mutation, I/O communication, or orchestration in functions and services with clear responsibilities.

### 2.2. Compared with Regular Java Classes

A manually written `final` class can also be immutable and have proper `equals`/`hashCode`. Records do not hold a monopoly on those properties; a record's advantage is **making data-representation intent explicit** and reducing boilerplate.

| Criterion | Record | Regular Class |
| --- | --- | --- |
| Declaring data components | Concise; components are a public part of the contract | Manually choose fields, constructors, getters |
| `equals`/`hashCode`/`toString` | Auto-generated | Handwritten or tool-generated |
| Reassigning instance fields | Component fields are `final` | Can choose `final` or mutable |
| Hiding internal representation | Limited because components and accessors are part of the API | Can hide representation more flexibly |
| Class inheritance | No | Yes, depending on design |
| Controlling memory layout | Does not guarantee contiguous layout | Does not guarantee it either; depends on representation and JVM |

## 3. Three Immutability Concepts to Distinguish

**Field-binding immutability:** after creating a record, you cannot point a `final` field to another reference or assign a new primitive value.

**Shallow immutability:** the record itself prevents changing component bindings, but referenced objects can continue to mutate.

**Deep immutability:** both the observable state of the record *and all objects reachable through it* cannot be mutated via any references available in the system. Achieving this requires examining every data layer, ownership, and access path.

Records **guarantee the first level** for component fields; the second level is usually a direct consequence when components are references; the third level does not come automatically.

### 3.1. Example: A Record Containing a Mutable List

~~~java
import java.util.ArrayList;
import java.util.List;

record CourseTags(String courseId, List<String> tags) {}

var source = new ArrayList<>(List.of("java", "dop"));
var course = new CourseTags("C02", source);

source.add("new-topic");
System.out.println(course.tags()); // [java, dop, new-topic]

course.tags().clear();
System.out.println(source); // []
~~~

There is no `course.tags = ...` line here. Yet `source` and `course.tags()` both point to **the exact same `ArrayList` object**. The record does not copy automatically, and the default accessor returns the exact reference it holds.

~~~text
source -----------------------+
                              |
                              v
                      [Mutable ArrayList]
                              ^
                              |
CourseTags.tags --------------+
       (final reference)
~~~

The `final` keyword protects the **reference arrow** inside the record; it does not lock the state of the object at the tip of the arrow.

This can cause hard-to-reproduce bugs: one part of the code believes it saved an "old snapshot value," while elsewhere another reference modifies the contents inside.

### 3.2. Immutability Does Not Mean Never Recomputing Values

If you need a version with different data, create a **new record**:

~~~java
record Progress(String learnerId, long completedLessons) {}

static Progress completeOneLesson(Progress oldProgress) {
    return new Progress(
            oldProgress.learnerId(),
            Math.addExact(oldProgress.completedLessons(), 1)
    );
}

// Inside a method or JShell context:
var before = new Progress("L01", 2);
var after = completeOneLesson(before);

System.out.println(before.completedLessons()); // 2
System.out.println(after.completedLessons());  // 3
~~~

The `completeOneLesson` method illustrates a data transformation: read the old value, construct a new value. `Math.addExact` detects `long` integer overflow instead of silently wrapping around.

The `static` method snippet needs to sit inside a class when written in a Java source file; here it is shown standalone to emphasize the transformation rule.

## 4. Defensive Copying with Collections

A common way to store an immutable collection of elements is to copy the list right in the constructor:

~~~java
// SafeCourseTags.java
import java.util.List;
import java.util.Objects;

public record SafeCourseTags(String courseId, List<String> tags) {
    public SafeCourseTags {
        courseId = Objects.requireNonNull(courseId, "courseId").strip();
        if (courseId.isEmpty()) {
            throw new IllegalArgumentException("courseId rỗng");
        }

        // Create an unmodifiable list, detached from the mutable source.
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
~~~

~~~java
import java.util.ArrayList;
import java.util.List;

var source = new ArrayList<>(List.of("java", "dop"));
var safe = new SafeCourseTags("C02", source);

source.add("new-topic");
System.out.println(safe.tags()); // [java, dop]

// safe.tags().add("khác"); // UnsupportedOperationException
~~~

`List.copyOf` creates a **list unmodifiable through the `List` API**, whose contents are taken from the source at creation time and no longer depend on structural changes to the original mutable list. It also rejects `null` elements; this should match the defined data contract.

Because the list is unmodifiable, the default `tags()` accessor is usually sufficient for reading. This is why records with collection components should preferably hold **truly immutable elements**, such as `String`, `UUID`, `LocalDate`, or another record similarly designed with safe components.

### 4.1. `List.copyOf` Only Protects the List Layer

Consider mutable elements:

~~~java
import java.util.List;

final class MutableNote {
    private String text;

    MutableNote(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }

    void rename(String newText) {
        text = newText;
    }
}

record Notes(List<MutableNote> items) {
    Notes {
        items = List.copyOf(items);
    }
}

var note = new MutableNote("Bản đầu");
var notes = new Notes(List.of(note));

note.rename("Đã đổi");
System.out.println(notes.items().get(0).text()); // Đã đổi
~~~

The copied list still contains **the same reference to `MutableNote`**. To achieve genuinely stable results, convert each element to an immutable representation, deep-copy reachable structures, or extract the data to store into immutable components.

For example, if only note names are needed, a simpler model is:

~~~java
record NoteNames(List<String> names) {
    NoteNames {
        names = List.copyOf(names);
    }
}
~~~

Do not automatically deep-copy every object: deep copying can be expensive, unsuitable for intentionally shared objects, or tricky when structures contain reference cycles. Clarify **who owns the data** and **whether post-initialization changes should be observable**.

### 4.2. `Collections.unmodifiableList` Differs from an Independent Copy

A read-only wrapper like `Collections.unmodifiableList(source)` still reflects changes made to the underlying `source`. It **blocks mutation through the wrapper**, but it does not capture an independent snapshot of the contents.

To obtain a snapshot of list elements at record creation time, `List.copyOf(source)` is generally more appropriate. Even so, with mutable elements, that snapshot remains a **shallow copy**.

## 5. Records Containing Arrays: Two Layers of Risk

Java arrays are mutable. If a record stores a raw array directly, external code can mutate the array via either the original reference or the accessor.

~~~java
record Readings(double[] values) {}

double[] raw = {1.0, 2.0};
var readings = new Readings(raw);

raw[0] = 99.0;
readings.values()[1] = 88.0;

// Observed by record: [99.0, 88.0]
~~~

### 5.1. Copying on Both Input and Output

~~~java
// SampleBatch.java
import java.util.Objects;

public record SampleBatch(double[] values) {
    public SampleBatch {
        Objects.requireNonNull(values, "values");
        values = values.clone(); // Guard against mutations via the input array.
    }

    @Override
    public double[] values() {
        return values.clone(); // Do not expose the internal array via accessor.
    }

    public int size() {
        return values.length;
    }

    public double at(int index) {
        return values[index];
    }
}
~~~

~~~java
double[] original = {1.0, 2.0};
var batch = new SampleBatch(original);

original[0] = 99.0;
double[] exposed = batch.values();
exposed[1] = 88.0;

System.out.println(batch.at(0)); // 1.0
System.out.println(batch.at(1)); // 2.0
~~~

Copying **on input** prevents the caller from mutating the stored array via `original`. Copying **on output** prevents mutating the internal array via the accessor. For one-dimensional primitive arrays, `clone()` copies the element values. For object arrays or multidimensional arrays, `clone()` only copies the outer array layer; deeper handling is needed if inner elements remain mutable.

On the flip side, each call to `values()` allocates a new array, increasing allocation and copy overhead. Therefore, `size()` and `at(i)` illustrate an API for reading individual elements without copying the whole array.

### 5.2. Equality Trap: Arrays Do Not Compare Contents by Default

Records auto-generate `equals`/`hashCode` based on components. Yet **array components** still obey Java array equality semantics: two distinct array instances are not equal merely because their elements match.

~~~java
import java.util.Arrays;

var x = new SampleBatch(new double[]{1.0, 2.0});
var y = new SampleBatch(new double[]{1.0, 2.0});

System.out.println(x.equals(y)); // false
System.out.println(Arrays.equals(x.values(), y.values())); // true
~~~

The two records hold two distinct array objects. Records do not automatically apply `Arrays.equals` and `Arrays.hashCode` to arrays. This happens **even when defensive copying is implemented properly in both directions**.

If the domain requirement is "two batches are equal when all numeric readings match," options include:

1. Use a component representation with content-based equality semantics, such as `List<Double>`, if boxing and allocation costs are acceptable.
2. Implement **both** `equals` and `hashCode` consistently using `Arrays.equals` / `Arrays.hashCode`; array copying and ownership must still be handled.
3. Use a dedicated class when numeric datasets are very large, require tight access APIs, or have specialized equality rules.

Never override `equals` without overriding `hashCode`. If two objects are equal, their hash codes must match so structures like `HashMap` and `HashSet` work correctly.

## 6. Equality and Hash Codes When Components Mutate

When a component is a mutable object whose `equals`/`hashCode` depends on internal state, post-initialization mutations can cause **the record's comparison results and hash code to change over time**.

This is especially dangerous if the record is used as a `HashMap` key or a `HashSet` element: hash-based structures rely on the hash code at insertion time to determine storage buckets. If a key's hash code later changes, subsequent lookups can fail.

To use records as stable keys:

- Prefer immutable value components: `String`, primitives, `enum`, `UUID`, `LocalDate`, or `BigDecimal` if their comparison semantics fit the domain.
- For collections, make defensive copies and ensure elements participating in equality cannot change state.
- For arrays, decide explicitly whether content-based equality is required, and implement it consistently with `hashCode`.
- Do not rely on `toString()` as a persistence format, identifier key, or data exchange contract.

Note: "immutability" and "equality" are two distinct conditions. An unmodifiable `List` still requires inspecting **each element's equality semantics**; conversely, an object with a valid `equals` at one moment can still be mutated later.

## 7. Compact Constructors: Placing Business Invariants at the Value-Creation Boundary

Records are especially helpful for preventing invalid data from existing at instantiation time.

~~~java
// TimeRange.java
public record TimeRange(long startInclusive, long endExclusive) {
    public TimeRange {
        if (startInclusive < 0 || endExclusive < startInclusive) {
            throw new IllegalArgumentException("Khoảng thời gian không hợp lệ");
        }
    }

    public long length() {
        return Math.subtractExact(endExclusive, startInclusive);
    }
}
~~~

Invariants are enforced on every `new TimeRange(...)` call:

- No negative start timestamp.
- End timestamp never precedes start timestamp.
- Empty intervals are allowed when both timestamps are equal.
- Callers do not have to remember to repeat the checks everywhere.

Inside a compact constructor, `startInclusive` and `endExclusive` are constructor parameters; Java assigns them to the fields after validation. You do not write `this.startInclusive = startInclusive` in this form of constructor.

### 7.1. Distinguishing Constructor Validation from Data-Source Validation

Using records **does not mean API or JSON data is automatically validated**. External data must be parsed, type-checked, and converted into appropriate parameters before constructing the record, or constructor failures must be translated into meaningful responses.

Example processing flow:

~~~text
JSON / HTTP / database
          |
          v
  Read and check types,
  format rules, bounds
          |
          v
  new LearningEvent(...)
  (constructor checks invariants)
          |
          v
  Record with clear contract
          |
          v
  Transform / aggregate / store
~~~

Constructors enforce **intrinsic value invariants**, such as a valid time interval. Rules that require querying external systems—such as "does `courseId` exist in the database?"—typically belong to business validation or service layers because they depend on state outside the record.

Avoid misusing constructors to call APIs, write to databases, or mutate global variables: such side effects make creating a value unpredictable.

## 8. DOP: Separating Data Records from Processing Functions

One major benefit of records is clear data declarations, enabling pipelines structured as **input data → algorithm → output data**.

Suppose the system needs to count completions and total study seconds per course. `LearningEvent` already describes the input; the output can also be a record:

~~~java
// CourseSummary.java
public record CourseSummary(
        String courseId,
        long completedEvents,
        long totalSeconds
) {}
~~~

The processor below uses mutable counters **strictly inside** the aggregation step, then returns a list of records:

~~~java
// CourseReports.java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class CourseReports {
    private CourseReports() {}

    private static final class Totals {
        long completed;
        long seconds;
    }

    public static List<CourseSummary> summarize(
            List<LearningEvent> events
    ) {
        Objects.requireNonNull(events, "events");
        Map<String, Totals> byCourse = new HashMap<>();

        for (LearningEvent event : events) {
            Objects.requireNonNull(event, "event");

            Totals totals = byCourse.computeIfAbsent(
                    event.courseId(), ignored -> new Totals()
            );

            totals.seconds = Math.addExact(
                    totals.seconds, event.secondsSpent()
            );
            if (event.outcome() == LearningEvent.Outcome.COMPLETED) {
                totals.completed = Math.addExact(totals.completed, 1);
            }
        }

        List<CourseSummary> result = new ArrayList<>();
        for (Map.Entry<String, Totals> entry : byCourse.entrySet()) {
            result.add(new CourseSummary(
                    entry.getKey(),
                    entry.getValue().completed,
                    entry.getValue().seconds
            ));
        }

        result.sort(Comparator.comparing(CourseSummary::courseId));
        return List.copyOf(result);
    }
}
~~~

Notable aspects:

- **Input contract:** `List<LearningEvent>`; the function only reads each record.
- **Temporary state:** `Map<String, Totals>` and `Totals` are created inside the function and do not escape.
- **Output contract:** an unmodifiable list of `CourseSummary`; summaries hold stable `String` and `long` values.
- **Independent processing:** the algorithm lives in `CourseReports` rather than stuffing report-management methods into each `LearningEvent`.
- **Predictable:** given the same valid input list that does not mutate during processing, we obtain identical statistics; results are sorted by `courseId` to avoid depending on `HashMap` iteration order.

Usage example:

~~~java
import java.util.List;

var events = List.of(
        new LearningEvent(
                "L01", "C02", 180, LearningEvent.Outcome.COMPLETED
        ),
        new LearningEvent(
                "L02", "C02", 60, LearningEvent.Outcome.STARTED
        ),
        new LearningEvent(
                "L03", "C03", 120, LearningEvent.Outcome.COMPLETED
        )
);

var summaries = CourseReports.summarize(events);

// [CourseSummary[courseId=C02, completedEvents=1, totalSeconds=240],
//  CourseSummary[courseId=C03, completedEvents=1, totalSeconds=120]]
System.out.println(summaries);
~~~

In DOP, **reducing shared mutable state** does not require banning every mutable variable. Short-lived local accumulators are a reasonable choice for batch aggregation while keeping the external interface clean. For very large datasets, this technique can allocate fewer temporary objects than transformation chains that create many intermediate collections.

## 9. Records Do Not Automatically Make Data Faster or Contiguous in Memory

Distinguish **type contracts** from **memory layout**.

~~~java
record Point(double x, double y) {}

List<Point> points = List.of(
        new Point(1, 2),
        new Point(3, 4)
);
~~~

`Point` looks syntactically like a struct holding two numbers. However, `List<Point>` in standard Java still holds **references to `Point` objects**. Do not assume every `(x, y)` pair sits contiguously like a C struct array, or that the JVM always eliminates object allocation simply because `record` is used.

Comparison in terms of **logical access patterns**:

~~~text
List of records (logically close to AoS):
  Point0(x, y)    Point1(x, y)    Point2(x, y)
      ^               ^               ^
      |               |               |
  [reference0,    reference1,    reference2]

Two primitive arrays (SoA):
  xs = [x0, x1, x2, ...]
  ys = [y0, y1, y2, ...]
~~~

If you need to scan millions of `Point` values and only sum field `x`, a primitive-array representation can reduce indirection or improve memory locality. If you need to exchange a meaningful coordinate across an API, the `Point` record is usually clearer.

Example columnar processing system:

~~~java
static void move(
        double[] xs, double[] ys,
        double[] vxs, double[] vys,
        double dt
) {
    int n = xs.length;
    if (ys.length != n || vxs.length != n || vys.length != n) {
        throw new IllegalArgumentException("Các mảng khác độ dài");
    }
    if (!Double.isFinite(dt) || dt < 0) {
        throw new IllegalArgumentException("dt không hợp lệ");
    }

    for (int i = 0; i < n; i++) {
        xs[i] += vxs[i] * dt;
        ys[i] += vys[i] * dt;
    }
}
~~~

The `move` snippet is a method placed in a processing class. It demonstrates batch processing and SoA with numeric arrays; it intentionally mutates the input arrays in place. To use it safely, define **who owns the arrays** and who has permission to modify them. Additionally, when using columns `xs[i]` and `ys[i]` for the same entity, ensure all arrays stay index-synchronized.

### 9.1. Records and ECS

In the **Entity–Component–System (ECS)** model, components are usually data such as position, velocity, or health; systems are logic operating on entities that have the required components. An immutable record can fit well for describing a message or component snapshot. However, if millions of components must change every frame, continuously allocating new records can cause unwanted overhead.

An ECS may choose columnar arrays or archetype-grouped layouts to support batch access; it **does not require** every component to be a record, and using records **does not by itself constitute an ECS**.

### 9.2. SIMD and the JVM

**SIMD** enables processing multiple elements with one suitable hardware instruction. Contiguous primitive arrays and uniform computations are generally more amenable to vectorization than traversing complex object graphs. However, using records, arrays, or loops **does not guarantee** the JVM will automatically emit SIMD: that still depends on data types, loop dependencies, HotSpot/JIT, hardware, and runtime environment.

When optimizing, measure **the entire processing pipeline**: data creation time, GC, peak memory, cost of converting records to arrays, computation, and conversion back to output types. Do not optimize based on syntactic appearance.

## 10. When to Choose Records, Regular Classes, or Other Structures?

| Situation | Usually Reasonable Choice | What to Check |
| --- | --- | --- |
| Messages between layers, snapshots, coordinates, computation results | `record` with immutable components | Do components preserve the value contract? |
| API input events with clear rules | `record` + validation and normalization at boundary | Was external data parsed/checked? |
| Small value collections, read-only after creation | `record` + `List.copyOf` | Are inner elements mutable? |
| Large numeric blocks, repeated batch processing | Primitive arrays, columnar structures, or specialized representations | Conversion overhead, memory layout, GC, precision |
| Long-lived entities, continuously mutating state, API hiding many internal fields | Regular class, or component/system model | Are distinct identity and in-place updates needed? |
| Objects needing to extend a framework class, or instance fields outside the public contract | Regular class | Records are restricted on inheritance and extra instance fields |
| Values containing arrays that must compare by content | Class/record with custom `equals` and `hashCode`, or another representation | Copy rules, hash codes, and execution cost |

A record may be completely sound as a data model yet inconvenient with a framework that requires a no-arg constructor or setters. When integrating, check record support for your specific framework version instead of assuming based on Java compilation alone.

## 11. Common Mistakes and Fixes

**Mistake 1 — Confusing `final` with deep immutability.** A `List` field is `final`, yet the list can still be modified. Use defensive copies and inspect element types.

**Mistake 2 — Copying arrays only at construction.** The default accessor still returns the internal array. Control output as well, or expose only a restricted read API.

**Mistake 3 — Assuming records containing arrays compare equal by content.** Generated `equals` does not use `Arrays.equals`. When needed, override both `equals` and `hashCode` consistently or choose another component type.

**Mistake 4 — Using records as hash keys while components can mutate.** If `equals`/`hashCode` depends on mutable state, keys can become unfindable. Use values with stable hash codes.

**Mistake 5 — Putting I/O and global state in constructors.** Value construction becomes unpredictable and hard to test. Keep constructors focused on intrinsic invariants and separate I/O into processing layers.

**Mistake 6 — Assuming records always reduce allocations or improve cache behavior.** A list of records can still allocate many Java objects. Benchmark on real workloads before replacing them with primitive arrays or SoA.

**Mistake 7 — Using records for every object just for concise syntax.** Models needing distinct identity, long-lived state, setters, or class inheritance may fit regular classes better.

## 12. Practice Exercise

**Context:** A learning platform receives a list of completed lessons and total duration for a learner. The team wants to use records to create progress snapshots passed between layers.

Initial model:

~~~java
record LearnerProgress(
        String learnerId,
        List<String> completedLessonIds,
        long secondsSpent
) {}
~~~

Answer:

1. Can an `ArrayList` passed into the constructor mutate the record's `completedLessonIds` after initialization? Why?
2. How can the list be protected from structural mutation on both input and output?
3. If `completedLessonIds` changes to `List<MutableLesson>`, is the copy from question 2 still enough?
4. Where should the rule "`secondsSpent` is non-negative" be enforced?
5. If progress for millions of learners must be updated every second, should a new snapshot record be allocated on every addition, or should another processing structure be tried?

**Implementation Hint:**

~~~java
import java.util.List;
import java.util.Objects;

record LearnerProgress(
        String learnerId,
        List<String> completedLessonIds,
        long secondsSpent
) {
    LearnerProgress {
        learnerId = Objects.requireNonNull(learnerId, "learnerId").strip();
        if (learnerId.isEmpty()) {
            throw new IllegalArgumentException("learnerId rỗng");
        }
        completedLessonIds = List.copyOf(
                Objects.requireNonNull(completedLessonIds, "completedLessonIds")
        );
        if (secondsSpent < 0) {
            throw new IllegalArgumentException("secondsSpent âm");
        }
    }
}
~~~

With `List<String>`, copying the list and using immutable `String` elements protects the snapshot's observable state well. If switching to mutable elements, each element must be controlled or copied. For massive update workloads, you can aggregate into internal counters and create `LearnerProgress` at **the output boundary** instead of allocating a new snapshot per addition.

**Extension Exercise:** Replace `List<String>` with `String[]`. Write a defensive constructor and accessor, then try comparing two records created from two arrays with identical contents. Explain why the `equals` result might differ from expectations and propose a solution.

## 13. Self-Check Questions

1. How does a record differ from a handwritten `final` class with getters and `equals`?
2. Why does `record R(List<String> values) {}` not guarantee the values cannot change?
3. Does `List.copyOf` make the entire object graph immutable?
4. When designing a record containing `int[]`, which access paths must be controlled?
5. Why must `equals` and `hashCode` be considered together if a record is used as a hash key?
6. How do compact constructors support data contracts?
7. Why is `List<PointRecord>` not guaranteed to have a memory layout like a contiguous array of structs?
8. When processing many millions of records, when should records be chosen as input/output contracts while using primitive arrays for intermediate computation?

### Key Takeaway

**A Java record expresses data as a value contract**, keeping code concise and preventing field reassignment. Record immutability is only guaranteed at the field-binding level; mutable objects inside can still be modified without proper ownership and copying rules. In DOP, use records for data with clear semantics, validate contracts on creation, separate processing from data models, keep mutable state within intentional boundaries, and choose AoS/SoA, ECS, batching, or SIMD based on measurements on real applications.
