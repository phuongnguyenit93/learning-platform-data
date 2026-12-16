# Representing Data with Class, Record, and Sealed Types

## 1. Why Does Data Representation in Java Matter?

In **Data Oriented Programming (DOP)**, the focus is on data with clear shapes and contracts, controlled state transitions, and operations that can be reasoned about and tested independently of storage mechanisms. For Java and the JVM, three key tools for expressing that idea are **class**, **record**, and **sealed type**.

A learning platform may need to represent a learner's progress state, requests to change that state, and transformations that produce a new state. These three tools complement each other, but they do not do the same job:

- **Class** describes an object type that can carry data, identity, behavior, and a policy for encapsulating state. A class can be mutable or immutable depending on how it is designed.
- **Record** describes a fixed group of data components, automatically generates methods based on component values, and fits DTOs, snapshots, facts, composite keys, or computation results.
- **Sealed type** restricts the set of types permitted to directly extend or implement it. It fits when data has **multiple valid variants**, each carrying its own fields.

**Key takeaway:** choosing a type is not just about making code shorter. You must determine **data semantics, mutability, validation rules, identity, the set of valid cases, and runtime cost on the JVM**.

After this lesson, you will be able to:

1. Distinguish among class, record, sealed class/interface, and enum.
2. Create classes and records whose constructors protect invariants and defend against mutable aliases.
3. Represent value groups and a closed set of variants using sealed records.
4. Write pure data transformations, separating logic from storage and I/O.
5. Understand the limits of records regarding memory, GC, locality, and batch processing.
6. Choose representations based on business contracts and workload instead of assuming the shortest syntax is also the fastest.

The main examples use **Java 17**: records and sealed types are both standard features in Java 17. A separate extension for pattern matching in `switch` uses **Java 21** and will be noted explicitly.

## 2. Start from the Data Contract, Not from Keywords

Suppose the learner progress state has the following structure:

~~~text
ProgressState
  courseId         : String, non-empty
  learnerId        : String, non-empty
  totalLessons     : int, >= 0
  completedIds     : Set<Integer>, each ID in [1..totalLessons]

Derived:
  completedCount   = number of elements in completedIds
  completionBps    = completion ratio from 0 to 10000
~~~

Storing the set of completed lessons instead of just a counter allows expressing the action "complete lesson 3" in an **idempotent** way: adding the same lesson ID multiple times does not increase the completed lesson count more than once. This is an example of how choosing the right data structure simplifies business rules and retries.

Invariants to protect:

- IDs are meaningful, not blank strings.
- Total lessons is non-negative, and each completed lesson is within the course range.
- There are no duplicate elements in the set.
- Callers cannot mutate a snapshot through a mutable alias.
- A state transition computation can produce a new result without corrupting the previous state.

These guarantees are **not automatically provided** by changing `class` to `record`. They must be encoded through explicit constructors, component types, ownership, and transformations.

## 3. Class: Flexible, but Mutation Must Be Defined

A standard Java class:

~~~java
public class MutableProgress {
    private String learnerId;
    private int completedLessons;

    public MutableProgress(String learnerId, int completedLessons) {
        this.learnerId = learnerId;
        this.completedLessons = completedLessons;
    }

    public void increment() {
        completedLessons++;
    }

    public int completedLessons() {
        return completedLessons;
    }
}
~~~

This is a **mutable** class. `increment()` mutates the existing object. That may suit an entity with a clear lifecycle and ownership, but causes difficulties if multiple tasks read concurrently or retry an "increment by 1" command.

An alternative is an immutable class:

~~~java
import java.util.Objects;

public final class ProgressCounts {
    private final String learnerId;
    private final int completedLessons;
    private final int totalLessons;

    public ProgressCounts(String learnerId,
                          int completedLessons,
                          int totalLessons) {
        this.learnerId = Objects.requireNonNull(
            learnerId, "learnerId"
        );
        if (learnerId.isBlank()) {
            throw new IllegalArgumentException("learnerId is blank");
        }
        if (totalLessons < 0 ||
            completedLessons < 0 ||
            completedLessons > totalLessons) {
            throw new IllegalArgumentException("Invalid counts");
        }
        this.completedLessons = completedLessons;
        this.totalLessons = totalLessons;
    }

    public String learnerId() { return learnerId; }
    public int completedLessons() { return completedLessons; }
    public int totalLessons() { return totalLessons; }

    public ProgressCounts withCompletedLessons(int next) {
        return new ProgressCounts(learnerId, next, totalLessons);
    }
}
~~~

- `final class` prevents subclasses from extending the implementation.
- `private final` prevents reassigning fields after the constructor finishes.
- The constructor validates invariants before the instance can be used.
- `withCompletedLessons` returns a new object instead of mutating the old state.

**Important:** `final` on a reference does not make the referenced object deeply immutable. If a field is a `List`, `Map`, array, or mutable object, you must defend against aliasing.

### 3.1. When Is a Class Typically Appropriate?

A class is useful when you need to hide internal representation, have complex constructors/factories, controlled mutable lifecycles, identity semantics, or compatibility with frameworks requiring specific constructors, proxies, getters, or setters.

In DOP, classes are **not forbidden**. The question is whether you actually need an object holding state and behavior, or simply a clear data value passed through processing functions.

## 4. Record: Describing a Group of Data Components

A record declares a data type with a fixed list of components:

~~~java
public record ProgressCountsRecord(
    String learnerId,
    int completedLessons,
    int totalLessons
) {
    public ProgressCountsRecord {
        if (learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("Invalid learnerId");
        }
        if (totalLessons < 0 ||
            completedLessons < 0 ||
            completedLessons > totalLessons) {
            throw new IllegalArgumentException("Invalid counts");
        }
    }

    public int completionBps() {
        return totalLessons == 0 ? 0
            : (int) ((completedLessons * 10_000L +
                      totalLessons / 2) / totalLessons);
    }
}
~~~

Java automatically generates:

1. A `private final` field for each component.
2. An accessor with the exact same name as each component, such as `completedLessons()`.
3. A canonical constructor matching the components if none is explicitly declared.
4. `equals()`, `hashCode()`, and `toString()` based on the components.

A record extends `java.lang.Record`, is **implicitly final**, and cannot extend an arbitrary superclass. A record can `implements` interfaces and define data-processing methods. A record is still a **reference object**; it does not automatically become a primitive type or an "inline struct inside an array" on the JVM.

### 4.1. Compact Canonical Constructor

~~~java
public record CourseKey(String courseId, String learnerId) {
    public CourseKey {
        if (courseId == null || courseId.isBlank() ||
            learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("Blank key");
        }
    }
}
~~~

Inside `public CourseKey { ... }`, we can validate or normalize component parameters before the fields are implicitly assigned at the end of the constructor. There is no need to write `this.courseId = courseId`. A constructor is the place to enforce invariants, not to write logs or call a database directly.

### 4.2. Records Can Also Have Derived Methods

~~~java
public record Range(int start, int endExclusive) {
    public Range {
        if (start < 0 || endExclusive < start) {
            throw new IllegalArgumentException("Invalid range");
        }
    }

    public int length() {
        return endExclusive - start;
    }

    public boolean contains(int index) {
        return index >= start && index < endExclusive;
    }
}
~~~

`length()` and `contains()` only read existing values; the record does not need mutable cache state to implement them.

## 5. Records Are Shallowly Immutable, Not Automatically Deeply Immutable

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeTags(List<String> tags) {}

List<String> source = new ArrayList<>();
source.add("java");
UnsafeTags value = new UnsafeTags(source);

source.add("simd");
// value.tags() now also contains "simd".
~~~

The `tags` field is final, but the referenced list is still mutable. For records storing collections, the common approach is a **defensive copy**:

~~~java
import java.util.List;
import java.util.Objects;

public record CourseTags(String courseId, List<String> tags) {
    public CourseTags {
        Objects.requireNonNull(courseId, "courseId");
        if (courseId.isBlank()) {
            throw new IllegalArgumentException("Blank courseId");
        }
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
~~~

`List.copyOf` creates a list that cannot be modified through its API and protects the snapshot from mutations to the mutable source list. It rejects null elements. It does not guarantee a **deep copy** of elements: with `List<MutableAddress>`, each address can still be mutated via an alias. With `List<String>`, `String` elements are immutable, so it is appropriate.

### 5.1. Read-Only Wrappers Differ from Snapshots

~~~java
List<String> mutable = new ArrayList<>(List.of("a"));
List<String> view = java.util.Collections.unmodifiableList(mutable);
List<String> snapshot = List.copyOf(mutable);

mutable.add("b");
// view has ["a", "b"]: the wrapper still sees the source.
// snapshot has ["a"]: the structure is detached from the mutable source.
~~~

`List.copyOf` may reuse the input when it is already a suitable unmodifiable list; it does not promise to always allocate a new object. What must be guaranteed is that **no writer mutates the observed data**.

### 5.2. Be Careful with Arrays

~~~java
record UnsafeBytes(byte[] payload) {}

byte[] bytes = {1, 2, 3};
UnsafeBytes b = new UnsafeBytes(bytes);
bytes[0] = 99;
// b.payload()[0] has also changed.
~~~

A record containing an array also has an equality issue: an array's default `equals` compares **references**, not element-by-element contents. Two distinct arrays with the same bytes are not automatically considered equal when stored as a record component.

When you need a "byte sequence by value," use a class/wrapper that manages defensive copies in and out and defines `equals/hashCode` by content (`Arrays.equals`, `Arrays.hashCode`), or a custom record with a clear contract. Do not simply put `byte[]` in a record and assume you have value semantics.

## 6. Identity and Equality: Value Objects vs. Entities

~~~java
record Score(String learnerId, int points) {}

Score a = new Score("L7", 100);
Score b = new Score("L7", 100);
System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
~~~

Records have component-based equality. In a regular class without overriding `equals`, two distinct instances are not equal even if their fields match.

| Question | Value object | Entity |
|---|---|---|
| Equality criterion | Component values | Business ID/identity |
| Examples | Coordinates, time range, composite key | Learner, course, transaction |
| Typical usage | Record or immutable class | Class managing lifecycle; record can represent a snapshot |

For example, in `record LearnerSnapshot(String learnerId, String name)`, if the name changes, the new snapshot is not equal to the old snapshot even with the same learner ID. If the business logic needs to know whether it is "the same learner," compare `learnerId` according to the contract instead of relying on whole-snapshot equality.

### 6.1. Records as Composite Keys

~~~java
record ProgressKey(String courseId, String learnerId) {}

java.util.Map<ProgressKey, Integer> bpsByLearner =
    new java.util.HashMap<>();
bpsByLearner.put(new ProgressKey("C", "L"), 5000);
int bps = bpsByLearner.get(new ProgressKey("C", "L"));
// bps == 5000
~~~

A record with immutable components is a good choice for a `Map` key. Do not use a key whose `hashCode` changes after insertion into a `HashMap`, because lookups may fail to find the previous entry.

## 7. Sealed Types: Describing a Finite Set of Variants

A request to change progress can belong to exactly one of three kinds:

~~~text
ProgressAction =
    CompleteLesson(lessonNumber: int)
  | ResetProgress()
  | ReplaceCompleted(lessonIds: Set<int>)
~~~

This is a **sum type**: the data carries one of the variants, and each variant has its own payload. Java 17 can express this as:

~~~java
import java.util.Set;

sealed interface ProgressAction
    permits CompleteLesson, ResetProgress, ReplaceCompleted {}

record CompleteLesson(int lessonNumber) implements ProgressAction {
    public CompleteLesson {
        if (lessonNumber <= 0) {
            throw new IllegalArgumentException("Invalid lesson number");
        }
    }
}

record ResetProgress() implements ProgressAction {}

record ReplaceCompleted(Set<Integer> lessonIds)
        implements ProgressAction {
    public ReplaceCompleted {
        lessonIds = Set.copyOf(lessonIds);
    }
}
~~~

Only these three types are permitted to **directly** implement `ProgressAction`. There is no need for a single catch-all type with multiple nullable fields:

~~~java
record BadAction(
    String type, Integer lessonNumber, Set<Integer> lessonIds
) {}
~~~

With `BadAction`, you could accidentally create `type="reset"` while still having `lessonNumber=5`. With sealed records, Reset has no payload, Complete has a lesson number, and Replace has a set of lessons. The compiler protects the **shape** of the data; constructors protect the **value domain**.

### 7.1. How Must Permitted Subtypes Declare Their Further Inheritance?

A class directly extending or implementing a sealed type must be:

- `final`: disallows further subclassing.
- `sealed`: allows a further explicit set of subclasses.
- `non-sealed`: reopens the type for unrestricted inheritance.

Records are implicitly final, making them well suited as leaf branches. A sealed interface can be implemented by classes or records. A sealed class uses `extends`; not every sealed choice needs to be an interface.

In a named module, permitted direct subclasses must be in the **same module**. In an unnamed module, they must be in the **same package**. `sealed` clarifies the **extension contract**; do not use it if the system genuinely needs plugins to define arbitrary subtypes elsewhere.

## 8. Enum, Record, Class, Sealed: Four Different Roles

| Situation | Representation to consider | Reason |
|---|---|---|
| State has only a name, no per-case payload | `enum` | `NEW`, `RUNNING`, `DONE` |
| Group of fields that always appear together | `record` | `ProgressKey(courseId, learnerId)` |
| Value snapshot needing validation | Record + defensive copy or immutable class | Explicit data contract |
| Entity with identity and clear mutable lifecycle | Class | Encapsulate mutation and invariants |
| Multiple variants with different payloads | Sealed interface + records | Complete/Reset/Replace |
| Type arbitrarily extensible by external code | Open interface | Avoid restricting plugins with sealed |
| Closed set of variants handling all branches | Sealed + Java 21 pattern switch | Compiler can check exhaustiveness |

Enums can also hold fields and methods, but enum constants are fixed instances. When each request requires a different payload, sealed records express this more clearly than packing all payloads into one tagged type with optional fields.

### 8.1. Product Types and Sum Types

- **Product type:** a value composed of multiple components simultaneously, e.g., `CourseKey(courseId, learnerId)`.
- **Sum type:** one of several cases, e.g., `CompleteLesson | ResetProgress | ReplaceCompleted`.

A sealed record hierarchy is a **sum of product types**. It helps eliminate invalid states caused by combinations of optional fields, though it does not replace bounds checks, null checks, uniqueness checks, and business logic.

## 9. Handling Each Variant in Java 17 and Java 21

Java 17 includes standard **pattern matching for `instanceof`**:

~~~java
static String describe(ProgressAction action) {
    if (action instanceof CompleteLesson done) {
        return "Complete lesson " + done.lessonNumber();
    }
    if (action instanceof ResetProgress) {
        return "Reset";
    }
    if (action instanceof ReplaceCompleted replacement) {
        return "Replace " + replacement.lessonIds().size() + " IDs";
    }
    throw new IllegalStateException("Unhandled action");
}
~~~

`instanceof` checks the type and binds a cast variable. However, an `if/else` chain in Java 17 is **not automatically proven exhaustive by the compiler** like a pattern `switch` in Java 21; the final error branch remains useful.

### 9.1. Pattern Matching Switch in Java 21

~~~java
static String describe21(ProgressAction action) {
    return switch (action) {
        case CompleteLesson done ->
            "Complete lesson " + done.lessonNumber();
        case ResetProgress ignored ->
            "Reset";
        case ReplaceCompleted replacement ->
            "Replace " + replacement.lessonIds().size() + " IDs";
    };
}
~~~

With a sealed hierarchy of three leaf branches, the Java 21 compiler can check the **exhaustiveness** of `switch`. Adding a new subtype without updating the switch produces a compile error wherever all cases are required. Do not add `default` just to silence errors if the goal is to catch new variants.

**Version note:** Java 17 had a preview version of pattern switch; the `describe21` code above uses a standard Java 21 feature and is **not compatible with `javac --release 17`**. Do not mix Java 17 and Java 21 snippets in the same file if the project targets Java 17.

### 9.2. Compile-Time Exhaustiveness Does Not Replace Schema Evolution

Clients or APIs may send a discriminator value from a newer version. A sealed hierarchy only restricts compiled Java types; it does not automatically know how to parse unknown JSON. When changing the set of variants, version the protocol and test compatibility across different service/binary versions.

## 10. Combining Records and Sealed Types in Transformations

~~~text
                    ProgressState (record)
                  / ID, total, completed \
                             |
                  apply(state, action)
                             |
    ProgressAction (sealed interface, record variants)
               /           |             \
    CompleteLesson    ResetProgress   ReplaceCompleted
               \           |             /
                             v
                New ProgressState (record)
~~~

**Data flow:** the inputs are state and action; the output is a **new state**. The `apply` operation does not read a database, send emails, or mutate the initial state.

Advantages:

- Tests only need to construct inputs and compare outputs.
- Actions can be replayed with a known rule version.
- Stable state can be shared across multiple readers.
- Storage/transport can change without modifying business calculations.
- When batching many entities, compute and write phases can be separated.

**Limitation:** a pure transition does not by itself resolve two writers updating the same learner concurrently. Database writes still require versioning, transactions, or key-based serialization.

## 11. Self-Contained Java 17 Example: Progress State Transition

The following example uses a top-level class named `ProgressDemo` containing nested records and a sealed interface. This packages the example into one file; real projects can split types into separate files as long as sealed package/module rules are respected.

~~~java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class ProgressDemo {

    public sealed interface Action
        permits CompleteLesson, ResetProgress, ReplaceCompleted {}

    public record CompleteLesson(int lessonNumber) implements Action {
        public CompleteLesson {
            if (lessonNumber <= 0) {
                throw new IllegalArgumentException("lessonNumber <= 0");
            }
        }
    }

    public record ResetProgress() implements Action {}

    public record ReplaceCompleted(Set<Integer> lessonIds)
        implements Action {
        public ReplaceCompleted {
            lessonIds = Set.copyOf(
                Objects.requireNonNull(lessonIds, "lessonIds")
            );
        }
    }

    // Value-based State; Set component is copied at the boundary.
    public record State(
        String courseId,
        String learnerId,
        int totalLessons,
        Set<Integer> completedIds
    ) {
        public State {
            Objects.requireNonNull(courseId, "courseId");
            Objects.requireNonNull(learnerId, "learnerId");
            if (courseId.isBlank() || learnerId.isBlank()) {
                throw new IllegalArgumentException("Blank ID");
            }
            if (totalLessons < 0) {
                throw new IllegalArgumentException("Negative total");
            }
            completedIds = Set.copyOf(
                Objects.requireNonNull(completedIds, "completedIds")
            );
            for (int id : completedIds) {
                if (id < 1 || id > totalLessons) {
                    throw new IllegalArgumentException("Out-of-range lesson");
                }
            }
        }

        public int completedCount() {
            return completedIds.size();
        }

        public int completionBps() {
            if (totalLessons == 0) return 0;
            return (int) (
                (completedCount() * 10_000L + totalLessons / 2)
                / totalLessons
            );
        }
    }

    // Pure transformation: does not mutate input State/Action.
    public static State apply(State current, Action action) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(action, "action");

        if (action instanceof CompleteLesson done) {
            if (done.lessonNumber() > current.totalLessons()) {
                throw new IllegalArgumentException("Lesson not in course");
            }
            if (current.completedIds().contains(done.lessonNumber())) {
                return current; // Replay does not double-count.
            }
            Set<Integer> next = new HashSet<>(current.completedIds());
            next.add(done.lessonNumber());
            return new State(
                current.courseId(), current.learnerId(),
                current.totalLessons(), next
            );
        }

        if (action instanceof ResetProgress) {
            return new State(
                current.courseId(), current.learnerId(),
                current.totalLessons(), Set.of()
            );
        }

        if (action instanceof ReplaceCompleted replacement) {
            return new State(
                current.courseId(), current.learnerId(),
                current.totalLessons(), replacement.lessonIds()
            );
        }

        throw new IllegalStateException("Unhandled Action");
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Set<Integer> external = new HashSet<>();
        external.add(1);
        State s0 = new State("course-42", "learner-7", 4, external);

        // External mutable alias cannot mutate State.
        external.add(2);
        check(s0.completedCount() == 1, "Defensive copy failed");

        State s1 = apply(s0, new CompleteLesson(3));
        check(s0.completedCount() == 1, "Old snapshot changed");
        check(s1.completedCount() == 2, "Wrong count");
        check(s1.completionBps() == 5000, "Wrong BPS");

        State replay = apply(s1, new CompleteLesson(3));
        check(replay.equals(s1), "Replay not idempotent");

        State reset = apply(s1, new ResetProgress());
        check(reset.completedCount() == 0, "Reset failed");

        State replaced = apply(
            reset, new ReplaceCompleted(Set.of(1, 2, 3, 4))
        );
        check(replaced.completionBps() == 10000, "Replace failed");

        System.out.println("PASS; completionBps=" +
                           replaced.completionBps());
    }
}
~~~

Compile with JDK 17 or higher supporting target 17:

~~~bash
javac --release 17 ProgressDemo.java
java ProgressDemo
~~~

Expected output:

~~~text
PASS; completionBps=10000
~~~

### 11.1. Why Does This Example Fit DOP?

- `State` and `Action` variants are **typed data**. They do not directly call repositories, networks, files, or clocks.
- `Set.copyOf` in the constructor protects the snapshot from changes in a mutable set held by the caller. Because elements are immutable `Integer` instances, this public path does not expose mutable elements.
- `apply` uses a **local** mutable `HashSet` while adding a lesson, then wraps the result in a new `State`; mutation has a clear scope and does not leak outward.
- Running the same `CompleteLesson(3)` action again on a state that already has lesson 3 does not double-count. However, actions are **not arbitrarily commutative**: `ResetProgress` before vs. after `CompleteLesson` yields different results.
- `State.completedIds()` does not promise a deterministic iteration order. When deterministic JSON, logs, or checksums are needed, produce a sorted list of IDs before serializing.

### 11.2. At Which Layer Are Invariants Checked?

`CompleteLesson` knows `lessonNumber > 0` at action creation time, but does not yet know the course's `totalLessons`. Therefore:

- **Action constructor:** checks invariants requiring only the action's payload.
- **State constructor:** checks invariants requiring only the state's components.
- **Transition:** checks constraints involving both state and action, such as whether the requested lesson belongs to the course.
- **Boundary/service:** checks authorization, tenant, correct state version, and update permissions.

Do not force a constructor to call the database just to verify that a course exists. Doing so ties data-object construction to I/O and makes tests harder to reproduce.

### 11.3. Unresolved Concurrency Boundaries

If two requests read the same state `version 7` and produce two new states, one can overwrite the other upon saving. The purity of `apply` **does not automatically provide isolation**. The write layer needs optimistic locking, versioned CAS, transactions, or serialization of actions by `(courseId, learnerId)`.

When audit/replay is required, actions may need `actionId`, `actorId`, `expectedVersion`, and `occurredAt` as explicit **input data** with clear rules. Do not call `Instant.now()` inside a state transition if reproducible replay is a goal.

## 12. I/O Boundary: DTOs Do Not Automatically Become Valid Domain Data

An API receiving JSON, files, or database rows must handle **untrusted** sources:

~~~text
HTTP / JSON / Database
          |
          v
  Raw DTO / input record
          |
          v
 Validate schema + normalize + authorization
          |
          v
 Domain record / sealed action
          |
          v
 Pure transition / batch compute
          |
          v
 Result snapshot
          |
          v
 Repository / event / external API
~~~

For example:

~~~java
public record CompleteLessonRequest(
    String courseId,
    String learnerId,
    int lessonNumber
) {}
~~~

This record represents the shape of the request. However, the service must still verify:

1. Does the caller have permission to modify that learner/course progress?
2. Do the learner and course exist and belong to an authorized tenant?
3. Is `lessonNumber` within the curriculum?
4. Which version of state was read, and how is conditional writing enforced?
5. When retrying the same request, how are duplicate side effects prevented?

Records clarify **data shape**; they do not replace authorization, database constraints, or transactions.

### 12.1. Sealed Data Over JSON Requires a Discriminator

For example:

~~~json
{ "type": "completeLesson", "lessonNumber": 3 }
~~~

~~~json
{ "type": "resetProgress" }
~~~

When decoding JSON into a sealed type, the parser must restrict allowed `type` values, check required fields, and handle unknown fields or variants according to a versioning policy. `sealed` in Java **does not automatically create a discriminator** and does not automatically make a JSON parser safe.

Many serialization libraries support records and polymorphism depending on specific versions and configurations; do not assume every framework serializes and deserializes sealed hierarchies with the exact expected schema. Verify the actual library and version.

## 13. Why Is a Single Class with Many Optional Fields Error-Prone?

A common design looks like:

~~~java
class ActionWithFlags {
    String type;
    Integer lessonNumber;
    Set<Integer> replacement;
    boolean reset;
    String error;
}
~~~

It permits many meaningless combinations: `reset=true` with `replacement!=null`, `type="complete"` with `lessonNumber=null`, or carrying two actions at once.

Sealed records express:

~~~text
CompleteLesson(lessonNumber)
ResetProgress()
ReplaceCompleted(lessonIds)
~~~

Each variant carries only its relevant components. The compiler prevents `replacement.lessonNumber()` because `ReplaceCompleted` has no such accessor. Still, **constructors must validate values** to reject negatives, nulls, or invalid ID sets.

### 13.1. Behavior Inside Objects vs. Transformations Over Data?

A traditional design might have an action call:

~~~text
action.execute(repository, clock, mutableState, network)
~~~

A data-oriented design might use:

~~~text
nextState = apply(currentState, action)
~~~

The advantage of the second approach is that actions hold only facts, while operations have explicit inputs and outputs and do not require mocking a database to test. However, do not equate "functions outside records" with automatically higher performance: the JVM performs inlining, devirtualization, and other optimizations. This is first and foremost a decision about **contracts and reasoning**.

## 14. Choosing Class, Record, or Sealed by Responsibility

| Design question | Suitable starting choice |
|---|---|
| Just need to group a few values with a fixed shape? | Record |
| Need a composite key for a Map? | Record with immutable components |
| Need an immutable snapshot and derived methods? | Record with defensive copy or immutable class |
| Need to hide internal representation or complex constructors? | Final class, with factory/builder if needed |
| Need a mutable entity with lifecycle and identity? | Class with controlled mutation methods |
| Need three action kinds with different payloads? | Sealed interface + records |
| Only a few states with no payload? | Enum |
| Need unrestricted third-party subtype implementations? | Non-sealed interface |
| Need exhaustive handling in pattern switch? | Sealed + Java 21 switch |
| Need to process millions of contiguous integers? | Primitive arrays/columnar data; do not default to `List<Record>` |

**They are not mutually exclusive:** API input can be a record; domain logic uses sealed actions; application services are classes; hot numeric kernels use `int[]`/`float[]`; and result writers are separate repositories.

## 15. Classes and Records Do Not Dictate JVM Memory Layout

A common misconception: "a record is like a C struct, so `List<ParticleRecord>` is definitely a contiguous byte array." That is **not guaranteed**.

~~~java
record Particle(float x, float y, float vx, float vy) {}

java.util.List<Particle> particles =
    new java.util.ArrayList<>();

particles.add(new Particle(1.0f, 2.0f, 0.5f, 1.0f));
particles.add(new Particle(3.0f, 4.0f, 0.5f, 2.0f));
~~~

An `ArrayList<Particle>` stores **object references**, not all float components inlined as a language-guaranteed contiguous array of primitive structs. Objects may be laid out differently by the JVM depending on the GC, heap size, and allocation history.

~~~text
ArrayList<Particle>:
  element refs: [ref A, ref B, ref C]
                    |      |      |
                    v      v      v
                 ObjectA ObjectB ObjectC
                 x,y,vx,vy ...

Primitive SoA:
  x:  [x0, x1, x2, x3, ...]
  y:  [y0, y1, y2, y3, ...]
  vx: [v0, v1, v2, v3, ...]
  vy: [v0, v1, v2, v3, ...]
~~~

### 15.1. References, Headers, and GC

When there are millions of small instances:

- Each object may carry a header, alignment/padding, and heap management overhead.
- An object array holds references, and reading actual data may require dereferencing them.
- Allocating and discarding many objects can increase GC work.
- Memory locality depends on how objects reside in the heap and the access pattern.

Exact byte counts or speeds cannot be deduced from a record declaration alone; they depend on the JVM, GC, compressed oops, actual layout, JIT, and data size.

### 15.2. The JVM Can Optimize Allocations

HotSpot and other JVMs may use **escape analysis**, inlining, scalar replacement, or other optimizations to eliminate some allocations. You should not claim "every `new Record` must create a heap object that survives until GC." Conversely, you also **cannot rely on** the JIT definitely eliminating all allocations on real code paths.

To draw conclusions about footprint or throughput, use profilers, allocation metrics, GC logs, and benchmarks on the target JVM.

## 16. When Scanning Many Elements: AoS and SoA in Java

Suppose a kernel needs to update `x[i] += vx[i] * dt` for millions of particles. There are two organizational styles:

### 16.1. Row-Based Objects

~~~java
record Particle(float x, float y, float vx, float vy) {}

static java.util.List<Particle> updateRows(
        java.util.List<Particle> source, float dt) {
    java.util.ArrayList<Particle> next =
        new java.util.ArrayList<>(source.size());

    for (Particle p : source) {
        next.add(new Particle(
            p.x() + p.vx() * dt,
            p.y() + p.vy() * dt,
            p.vx(),
            p.vy()
        ));
    }
    return java.util.List.copyOf(next);
}
~~~

This returns a new row-by-row object snapshot, which is easy to understand when data is small or APIs process whole records. However, with millions of particles, it may allocate many new instances and increase GC pressure; measure on a real JVM.

### 16.2. Primitive Columns

~~~java
public final class ParticleColumns {
    private final float[] x;
    private final float[] y;
    private final float[] vx;
    private final float[] vy;

    public ParticleColumns(float[] x, float[] y,
                           float[] vx, float[] vy) {
        if (x == null || y == null || vx == null || vy == null ||
            x.length != y.length ||
            x.length != vx.length ||
            x.length != vy.length) {
            throw new IllegalArgumentException("Invalid columns");
        }
        this.x = x.clone();
        this.y = y.clone();
        this.vx = vx.clone();
        this.vy = vy.clone();
    }

    public int size() { return x.length; }

    // Intentional mutation inside a single owner.
    public void advanceInPlace(float dt) {
        if (!Float.isFinite(dt)) {
            throw new IllegalArgumentException("Invalid dt");
        }
        for (int i = 0; i < x.length; i++) {
            x[i] += vx[i] * dt;
            y[i] += vy[i] * dt;
        }
    }

    // Do not leak mutable backing arrays to callers.
    public float[] snapshotX() {
        return x.clone();
    }
}
~~~

Here four `float[]` arrays store values of each field contiguously. The kernel may benefit from locality and auto-vectorization under suitable conditions.

**However, `ParticleColumns` is an intentionally mutable class**, not an immutable snapshot. Do not share the same instance across multiple unsynchronized writers. Cloning inputs prevents callers from mutating data underneath the class, while `snapshotX()` clones to avoid leaking write access outward.

### 16.3. If Immutable Snapshots Are Needed, You Do Not Have to Abandon Columnar Layout

You can separate:

~~~text
Raw incoming rows
      |
      v
Mutable batch builder (owned by one stage)
      |
      v
Column buffers finalized (read-only by contract)
      |
      +--> parallel read-only compute
      |
      v
New output buffers / immutable result snapshot
~~~

Separating **ownership during construction** from **read access after publication** is a DOP principle, independent of whether components are records or primitive arrays. If hot processing requires in-place mutation owned by a single worker, controlled mutable buffers are also a valid choice.

### 16.4. Neither AoS Nor SoA Is a Universal Winner

| Workload | Hypothesis to verify |
|---|---|
| Display all information for one learner | Row-based object/record may be convenient |
| Scan 10 million `completionBps` values | Contiguous `int[]` is often better than object-per-value |
| Update every field of a particle | Both AoS and SoA are candidates |
| Filter by flag then compute only two columns | SoA can reduce loading unused fields |
| Random ID lookups | Hash/index cost and cache misses may dominate |
| Convert JSON → SoA → JSON once | Conversion cost may exceed kernel gains |

Records and sealed types are **logical contract** tools. AoS/SoA is a **physical layout** decision. Do not confuse these two layers.

## 17. Immutability and Concurrency on the JVM

A record with truly immutable components, once fully constructed and **safely published**, is generally suitable for concurrent reading by multiple threads. However:

- `private final` does not guarantee deep immutability of the entire object graph if fields reference mutable collections or arrays.
- Safe sharing must account for **publication** and object lifecycle under the Java Memory Model.
- Writers must not continue mutating nested objects after publishing them as a "snapshot."
- Readers sharing a `State` may not need per-field locks, but updating state still requires versioning, locking/CAS, or appropriate single-owner coordination.

### 17.1. Example of Lost Update Even When Every Record Is Immutable

~~~text
Shared State version 4: completed = {1}

Worker A reads v4 -> nextA = {1, 2}
Worker B reads v4 -> nextB = {1, 3}

If using plain "last writer wins":
  write nextA then write nextB -> lesson 2 is lost.
~~~

This is a business-level **lost update**, not a bug caused by mutable records. Conditional write mechanisms are required:

~~~text
UPDATE ... WHERE key = ? AND version = 4
  SET new_state = ..., version = 5

If affectedRows = 0:
  read new state, re-evaluate action, retry per policy.
~~~

Read-modify-write operations on a state can also be routed to a worker owning that key (key ownership), or executed inside an appropriate transaction.

### 17.2. Snapshot Version Must Stay Synchronized with Indexes

If an application keeps `List<State>` alongside a `Map<ProgressKey, rowIndex>`, compacting or sorting the list changes physical indexes. Publishing a new version of the list while leaving an old version of the map causes incorrect lookups, even though every `State` is an immutable record. Publish **data and index together at the same version**, or build the new index before releasing the snapshot.

## 18. Sealed Types in Batch Processing and Data-Oriented Pipelines

A batch may contain several different actions:

~~~text
actions:
  CompleteLesson(1)
  CompleteLesson(2)
  ResetProgress()
  CompleteLesson(3)
~~~

For actions on the **same learner**, order usually matters. For example, Reset before vs. after Complete produces different states. Thus, you cannot simply distribute all actions across arbitrary workers and preserve semantics.

### 18.1. Partition by Key Instead of Arbitrary Position

When each learner/course has its own state:

1. Group actions by `ProgressKey(courseId, learnerId)`.
2. Within each group, process events in their defined order.
3. Independent groups with **different keys** can run in parallel.
4. Each worker produces results for the keys it owns.
5. The writer uses versioning and idempotency to commit durable results.

This combines **record keys**, **sealed actions**, **pure transitions**, and **data ownership** into an explicit pipeline.

### 18.2. Sealed Dispatch Has Cost, but Measure the Right Work

A kernel reading millions of contiguous floats should not allocate a `CompleteLesson` record for **each arithmetic addition** if it only creates intermediate objects. However, in a domain pipeline receiving actions from an API, action records aid validation and auditing.

The JIT may inline or devirtualize dispatch paths depending on the runtime profile. If performance matters, separate:

- A layer receiving and validating typed actions.
- A layer converting data to be computed into suitable columns/buffers.
- A kernel scanning contiguous data in batches.
- A layer packaging and persisting results.

Do not discard a clear contract to optimize a code path not yet confirmed as a bottleneck by a profiler.

## 19. Framework Compatibility, Serialization, and Schema Versioning

### 19.1. ORM/JPA

Some ORM rules and libraries require entities with no-arg constructors, allow proxies/subclasses, and manage mutable fields across a persistence lifecycle. Records (`final`, final component fields) are generally **not direct drop-in replacements for traditional JPA entities**.

A pragmatic design:

~~~text
Persistence entity (class, per ORM contract)
                  |
          validate / map
                  |
Domain record / sealed action
                  |
          pure processing
                  |
Result DTO / repository update
~~~

Not every layer needs to share a single Java type. Separating DTOs, domain data, and ORM entities reduces coupling to the persistence mechanism.

### 19.2. JSON/Serialization

Because records have components and a canonical constructor, many modern libraries support them, **but exact support depends on library version and configuration**. Questions to clarify:

- Do JSON field names match component names?
- Is a missing field distinct from null, or coerced to the same value?
- Is the record constructor invoked to protect invariants?
- When components are added, removed, or renamed, how will older clients read payloads?
- How are sealed subtypes distinguished by a discriminator, and how are unknown types rejected?

If a record implements Java `Serializable`, serialization/deserialization follows record-specific rules; do not assume Java binary serialization is a suitable long-term protocol for inter-service communication.

### 19.3. Versioning a Record

Replacing:

~~~java
record ProgressV1(String learnerId, int completedCount) {}
~~~

with:

~~~java
record ProgressV2(
    String learnerId, int completedCount, int totalLessons
) {}
~~~

may require updating constructor calls, mappers, serializers, event schemas, stored data, and tests. Records do not generate default parameters as in some other languages.

When a module has multiple consumers, use versioned DTOs, converters, or explicit schema evolution. Do not arbitrarily alter public record components and hope all old binaries and JSON payloads remain compatible.

## 20. Protecting Invariants Across Data Types and Services

A common bug is thinking "the record was validated," yet the data is invalid in a new context. For instance, `CompleteLesson(9)` has a valid payload (`9 > 0`) but is **invalid** for a course with only eight lessons. Therefore, validation spans multiple layers:

| Layer | What is checked | Example |
|---|---|---|
| Java type/compiler | Component types and valid branches | `Action` has only 3 direct subtypes |
| Record/class constructor | Intrinsic invariants of a single value | Non-blank ID, non-negative total |
| Pure transition | Invariants relating state and action | Lesson ID within course |
| Application service | Usage rules, identity, permissions | Learner belongs to right tenant |
| Database writer | Concurrency, uniqueness, and versioning | CAS version, unique key |
| Serializer/schema | Compatibility across systems | Discriminator, null/missing |

### 20.1. Do Not Trust Data Just Because It Is a Record

A record constructor can be called with parsed data outside the valid domain; if the constructor does not validate, the record is still created. Even if initially valid, a record with an uncopied mutable component can be mutated afterward.

Thus, **a good record does not just have the right component names; it also needs clear invariants and ownership**, and a good service never confuses Java types with access control verification.

## 21. Benchmarking Class, Record, and Columnar Data Fairly

A representation comparison must start from **the same workload and the same result**. If the record version allocates a new snapshot on every step while the class version mutates in place, the measurement compares **new-snapshot semantics vs. in-place mutation**, not just the `record` and `class` keywords.

### 21.1. Three Representative Workloads

| Workload | Purpose | Must keep identical |
|---|---|---|
| **W1:** create and validate N states | Allocation, constructor, and validation cost | Same data/lengths, same invariants |
| **W2:** scan N elements to sum points | Locality, cache, GC, throughput | Same row count, fields read, result |
| **W3:** look up progress by ID | Hash/lookup, indirection, object footprint | Same IDs, hit/miss ratio, keys and index |

Set up at least three candidates:

1. `List<ProgressCountsRecord>` using records.
2. `List<ProgressCounts>` using an equivalent immutable class, if comparing object representation effects.
3. Primitive columns `int[] completed`, `int[] total`, and an appropriate ID index, if comparing **data layout**.

Do not measure W2 on primitive columns while omitting column creation time, compare it against W1 on records, and conclude which is faster end-to-end. Measure **data construction**, **kernel**, **indexing**, **output conversion**, and **full pipeline** separately.

### 21.2. Benchmarking on the JVM Requires Attention to JIT and GC

The JVM performs warm-up, JIT compilation, inlining, allocation elimination via escape analysis, garbage collection, and loop optimizations. A single `System.nanoTime()` measurement around 100 elements is easily misleading.

Recommended practices:

- Use a benchmark harness designed for the JVM, such as **JMH**, when comparing small kernels.
- Warm up adequately and run multiple independent measurement iterations.
- Consume results so the JIT cannot dead-code-eliminate the work.
- Record JDK/JVM version, GC, heap flags, CPU, data size, and thread count.
- Measure throughput/latency alongside allocation rate, GC pauses, and peak heap.
- Test working sets that fit in cache and exceed LLC; test multiple `N` sizes.
- Inspect profiler or allocation reports before concluding the cost of records/classes.

JMH reduces microbenchmark measurement noise, but it does not replace **end-to-end benchmarks** in an application involving I/O, serialization, and synchronization.

### 21.3. Results Must Not Be Guessed in Advance

| Metric | Immutable class | Record | Primitive columns |
|---|---|---|---|
| Time to build N rows | Measure empirically | Measure empirically | Measure empirically |
| W2 scan time | Measure empirically | Measure empirically | Measure empirically |
| W3 lookup latency | Measure empirically | Measure empirically | Measure empirically |
| Total bytes allocated | Measure empirically | Measure empirically | Measure empirically |
| GC pressure | Measure empirically | Measure empirically | Measure empirically |
| Conversion cost to API DTO | Measure empirically | Measure empirically | Measure empirically |
| Result correctness | PASS/FAIL | PASS/FAIL | PASS/FAIL |

**Never claim records are inherently lighter than classes or SoA is faster than every object model.** Records reduce boilerplate and clarify data; performance depends on layout, access patterns, and the JVM.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a record and calling it deeply immutable | Nested collections/arrays still mutate | Defensive copies and element mutability control |
| Thinking `final List` means an unmodifiable list | Only prevents reassigning the reference | `List.copyOf` or proper wrapper/ownership |
| Using `Collections.unmodifiableList` as a snapshot | Mutable source still changes the view | Detach from the mutable source |
| Record containing `byte[]` as a Map key | Array equality/hash uses reference; data can mutate | Wrapper with content equality and defensive copy |
| Entity class without equals override needing value semantics | Two equal-value instances treated as distinct | Choose record or define explicit equals/hashCode |
| Using record snapshot equality for "same entity" | Changing one field makes snapshots unequal | Compare business identity ID |
| Sealed branch without constructor validation | Out-of-domain states can still be created | Validate in constructors and transitions |
| Tagged class with many nullable fields | Many meaningless states | Sealed hierarchy with per-variant payloads |
| Trying to use sealed for an open plugin API | External code cannot add direct implementors | Keep interface open or define clear extension boundary |
| Mixing Java 21 pattern switch into a Java 17 build | Fails to compile for target | Use Java 17 `instanceof` or upgrade target |
| Putting `default` in exhaustive switches everywhere | Hides missing new cases | Let the compiler report unhandled branches when appropriate |
| Letting actions call DB/clock/network directly | Hard to test, replay, and retry | Pass dependencies as inputs; separate I/O |
| Using `List<Record>` and treating it as a contiguous struct array | Wrong cache/locality assumptions | Profile object graph or use primitive arrays |
| Assuming every record must live separately on the heap | Ignores JIT optimizations | Measure allocation/JIT on target runtime |
| Using primitive arrays but exposing mutable accessors directly | Leaks write access, unstable snapshots | Clone or expose owned/encapsulated views |
| Two writers reading same state and writing concurrently | Lost updates despite immutable records | CAS version, transactions, key ownership |
| Serializer accepting arbitrary type strings | Unknown variants/schemas fail or become unsafe | Discriminator allowlist and version policy |
| Changing public record components without versioning | Old clients/binaries/JSON break | Versioned DTOs and converters |
| Measuring only compute speed, ignoring conversion/GC | Wrong layout optimization choice | Compare same workload and end-to-end |

## 23. Process for Designing Data Representation for a Java Feature

**Step 1 — Write down the logical data.** Which fields always appear together, which ID defines identity, which values may be null, and what are the numeric domains and cross-field relationships?

**Step 2 — Determine the lifecycle.** Is this an input DTO, domain snapshot, mutable entity, action/event, or hot processing buffer? Do multiple readers need to share it?

**Step 3 — Choose the representation tool.** Record for fixed-shape value groups; class when encapsulation or lifecycle control is needed; sealed when the variant set is closed and payloads differ.

**Step 4 — Protect invariants.** Constructors validate types/domains and copy mutable components; transitions validate invariants linking state and action.

**Step 5 — Write explicit transformations.** Prefer functions taking state/action and returning a result; avoid mixing I/O or ambient state into constructors or kernels.

**Step 6 — Establish I/O boundaries.** Validate JSON/DB inputs before constructing domain data; handle authorization, versioning, transactions, and idempotency at the appropriate layer.

**Step 7 — Check concurrency.** Who owns data, who may write, how are snapshots published, and could stale indexes or lost updates occur?

**Step 8 — Identify hot paths.** If scanning millions of elements, measure primitive arrays/SoA/batching instead of defaulting to object-per-record inside the kernel.

**Step 9 — Test and benchmark.** Test nulls, empties, boundary values, aliases, all sealed variants, JSON versions, concurrency, conversion, and heap/GC on representative workloads.

**Step 10 — Choose according to real goals.** Understandability, correctness, API compatibility, memory, and throughput are concurrent criteria; no single Java keyword optimizes everything.

## 24. Practice Exercises

### Exercise A — Convert a DTO Class to a Record

Given a class with three fields `courseId`, `learnerId`, `completedLessons`, constructor, getters, `equals`, `hashCode`, and `toString`. Convert it to an equivalent record and add validation for IDs and counters.

**Passing criteria:** the record declares the exact three components; blank IDs and negative counts are rejected; you understand how the difference between `getX()` getters and `x()` record accessors can affect frameworks/clients.

### Exercise B — Defensive Copy and Aliasing

Create `record LessonTags(List<String> tags)`. Pass in an `ArrayList`, construct the record, then mutate the original list. Write a safe version using `List.copyOf` and test for `UnsupportedOperationException` when attempting to mutate the list returned by the accessor.

**Passing criteria:** the record does not change when elements are added to the source list; explain why `List.copyOf` does not deeply protect `List<MutableObject>`.

### Exercise C — Array Equality

Create two `record Data(byte[] bytes)` instances from two separate arrays with identical contents. Compare `equals/hashCode`. Then design a wrapper with content equality and defensive copies in both constructor and accessor.

**Passing criteria:** default array equality is not treated as content equality; hash remains stable even if the caller mutates the original array.

### Exercise D — Sealed Action with an Additional Variant

Add an `UncompleteLesson(int lessonNumber)` action to the `ProgressDemo` example. Update `permits` and `apply`. Require that unmarking an already completed lesson yields a new state, while an absent lesson returns the unchanged state.

**Passing criteria:** no shared nullable fields; constructor rejects non-positive IDs; old state is not mutated; replay is handled cleanly.

### Exercise E — Java 17 and Java 21

Write `describe` for all action variants using Java 17 `instanceof`. If JDK 21 is available, rewrite it using an exhaustive pattern matching `switch`, add a subtype, and observe the compiler diagnostic when a case is missing.

**Passing criteria:** distinguish standard features by Java version; do not use Java 21 switch in a project targeting Java 17 without upgrading configuration.

### Exercise F — Snapshots and Conditional Writes

Two workers concurrently read progress at version 7. Worker A marks lesson 2, while worker B marks lesson 3. Design a database update using `WHERE version = 7`, handling the conflict when one worker writes first and ensuring safe replay.

**Passing criteria:** no lost updates; immutable records are not mistaken for a substitute for transactions.

### Exercise G — Comparing Class, Record, and SoA

Create one million pairs of `completedLessons` and `totalLessons`. Represent them using an immutable class, a record, and two `int[]` arrays. Sum the completed lessons, then measure build time, scan time, memory allocation, GC, and JSON export cost (if applicable).

**Passing criteria:** all three approaches compute the exact same result; measurements specify JDK/CPU/heap configuration, multiple iterations, and separate kernel from end-to-end; no fabricated speedups.

### Exercise H — Designing a Versioned API Contract

The system currently accepts `{"type":"completeLesson","lessonNumber":3}`. A new version adds `"markModuleComplete"` with a `moduleId` field. Design the sealed variant, versioned DTOs, policy for rejecting unknown clients, and compatibility tests.

**Passing criteria:** only permitted variants are decoded; unknown types are not silently turned into a default action; versioning strategy is explicitly documented.

## 25. Self-Assessment Checklist

- [ ] Distinguish mutable class, immutable class, record, sealed interface/class, and enum.
- [ ] Know that records are reference objects, not automatically inline structs in arrays.
- [ ] Know that records generate accessors, canonical constructor, `equals`, `hashCode`, and `toString`.
- [ ] Use compact constructors to protect component invariants.
- [ ] Avoid confusing `final` fields with deep immutability.
- [ ] Use `List.copyOf` or appropriate defensive copies for mutable collections.
- [ ] Recognize that array components can leak aliases and use reference equality.
- [ ] Distinguish value-snapshot equality from entity identity.
- [ ] Use record composite keys only with components that have stable hashes.
- [ ] Understand that `sealed` restricts **direct** subclasses and the `final`/`sealed`/`non-sealed` choices.
- [ ] Use sealed records to model variants with distinct payloads.
- [ ] Know how Java 17 `instanceof` differs from Java 21 exhaustive pattern `switch`.
- [ ] Do not assume sealed types automatically enforce validation or JSON discriminators.
- [ ] Separate data actions from processing logic and storage side effects.
- [ ] Know where to validate payload, state, transition, permissions, and transactions.
- [ ] Understand that immutable snapshots do not by themselves solve concurrent writers.
- [ ] Know the layout difference between `List<Record>` and primitive arrays/SoA.
- [ ] Measure JVM GC/allocation and conversion cost before claiming a layout is faster.
- [ ] Have tests for nulls, boundaries, aliases, variants, versions, and concurrency.
- [ ] Choose designs based on contracts and workload rather than the slogan "records are always better than classes."

## Conclusion

**Classes, records, and sealed types** answer three distinct questions. Classes provide encapsulation of representation, identity, and lifecycle; records clarify a fixed group of value components; sealed types define the closed set of valid data variants. Combining them lets us express **immutable snapshots, typed actions, and pure transformations** while keeping I/O, transactions, and concurrent updates at separate boundaries.

On the JVM, **logical representation is not synonymous with physical layout**. Records do not turn `List<Record>` into a contiguous struct array, nor do classes prevent using primitive arrays, cache-friendly SoA, or batch processing. Protect invariants and ownership first, verify correctness, measure on real workloads, and choose structures that are both understandable and aligned with memory and performance goals.
