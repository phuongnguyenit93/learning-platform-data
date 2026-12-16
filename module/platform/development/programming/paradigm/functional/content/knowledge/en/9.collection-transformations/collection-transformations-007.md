# Finding Elements and Checking Existence, All, or None

When processing a collection, we do not always want to create a new list or compute a sum across all elements. Many business requirements only need to answer **one of four questions**:

1. **What is the first matching element?** For example: the first lesson that has not been reviewed yet.
2. **Is there at least one element satisfying the condition?** For example: is any lesson blocked from release?
3. **Do all elements satisfy the condition?** For example: have all lessons passed review?
4. **Do no elements satisfy a condition that must be avoided?** For example: are no lessons flagged for violations?

In Java, the corresponding operations are typically `findFirst`, `findAny`, `anyMatch`, `allMatch`, and `noneMatch` on `Stream<T>`. These operations are very useful when building **pure functions**, because they take data and typed predicates and return `Optional<T>` or `boolean`, without needing to maintain a shared `found` variable.

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module, aiming at understanding the higher-order function model, immutability, composition, side effects, and lazy evaluation. The content uses **Java 17** for illustration while preserving the distinction between **logical semantics**, the **Java Stream contract**, and **execution cost**.

~~~text
List<Lesson> lessons
       |
       +--> filter(predicate).findFirst()
       |       -> Optional<Lesson>
       |
       +--> anyMatch(predicate)
       |       -> boolean: is there at least one?
       |
       +--> allMatch(predicate)
       |       -> boolean: all of them?
       |
       +--> noneMatch(predicate)
               -> boolean: none of them?
~~~

**Learning Objectives**

- Choose appropriately between `filter(...).findFirst()`, `findAny()`, and the `*Match` operations.
- Understand results on an **empty collection** and why `allMatch`/`noneMatch` return `true` when there are no elements.
- Explain **short-circuit terminal operations**, lazy pipelines, and creating a new stream for another query.
- Distinguish **encounter order**, `findFirst`, and `findAny`, including with `parallelStream()` and unordered sources.
- Compose predicates using `Predicate.and`, `or`, `negate`, logical laws, and negation.
- Handle **not found** cleanly with `Optional`, avoiding unconditional `get()` calls.
- Compare `Stream` with `List.contains`, `Set.contains`, `Map.containsKey`, loops, and indexes.
- Understand the difference between **type validity**, **domain validity**, **business ordering correctness**, and **correctness under concurrency**.
- Build a standalone Java 17 program processing an **immutable course snapshot**, complete with JUnit tests and exercises with solutions.

**Convention:** Examples start from collections **containing no null elements**, unless a section explicitly covers null cases; predicates are assumed **pure and non-interfering with the source**, except in examples illustrating side effects. Logical laws apply to predicates that can be evaluated normally over the committed input domain.

## 1. First: Does the Question Need a Value or Only True/False?

Suppose we have lessons:

~~~java
record Lesson(String id, boolean reviewed, boolean blocked) {}

List<Lesson> lessons = List.of(
    new Lesson("L01", true, false),
    new Lesson("L02", false, false),
    new Lesson("L03", true, true)
);
~~~

Two different requirements:

~~~text
Question A: "Are there any unreviewed lessons?"
  -> true or false

Question B: "Which lesson is the first unreviewed lesson?"
  -> Optional<Lesson>
~~~

In Java:

~~~java
boolean hasUnreviewed = lessons.stream()
    .anyMatch(lesson -> !lesson.reviewed());

Optional<Lesson> firstUnreviewed = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .findFirst();
~~~

`hasUnreviewed` returns `true`, while `firstUnreviewed` contains lesson `L02`. If you only need a boolean, **do not look up the whole object and check `isPresent()` just to answer an existence question**, unless the requirement genuinely needs the element itself.

### 1.1. Quick Operation Selection Table

| Goal | Expression | Return Type | Notes |
| --- | --- | --- | --- |
| Find first matching element | `filter(p).findFirst()` | `Optional<T>` | Respects encounter order if defined |
| Find any matching element | `filter(p).findAny()` | `Optional<T>` | Makes no commitment on which element |
| At least one matching element | `anyMatch(p)` | `boolean` | Short-circuits once a witness is found |
| Every element matches | `allMatch(p)` | `boolean` | Short-circuits once a counterexample is found |
| No element matches | `noneMatch(p)` | `boolean` | Short-circuits once a witness is found |
| Check whether a value is in a list | `list.contains(value)` | `boolean` | Compares equality, no predicate needed |
| Check whether a key exists in a map | `map.containsKey(key)` | `boolean` | Avoids scanning the entry stream unnecessarily |

All Stream operations in the table are **terminal operations**: they **trigger** pipeline evaluation and return a result. In Java 17, they do not produce a new `Stream` for further processing.

## 2. `filter(predicate).findFirst()`: Finding a Meaningful Element

`filter` retains only elements satisfying `Predicate<T>`; `findFirst` takes the **first element in encounter order**, when that order is defined by the source/pipeline.

~~~java
List<String> names = List.of(
    "An", "Bình", "Chi", "Dung"
);

Optional<String> firstLong = names.stream()
    .filter(name -> name.length() >= 4)
    .findFirst();

System.out.println(firstLong);
// Optional[Bình] (by UTF-16 character length)
~~~

Here `List` has a well-defined order from left to right. When the question asks for "the first element," choosing `List.stream()` is meaningful.

### 2.1. Found Value Differs from Not-Found State

~~~java
Optional<String> notFound = names.stream()
    .filter(name -> name.startsWith("Z"))
    .findFirst();

System.out.println(notFound); // Optional.empty
~~~

You should not pick `null` or `""` to represent "not found," because `""` may be a **valid real data value** in another domain. `Optional<T>` clearly represents the two states: **value present** or **value absent**.

### 2.2. `findFirst()` Has No Separate Predicate Overload

There is no `findFirst(predicate)` method on `Stream` in Java 17:

~~~java
// DOES NOT COMPILE:
// names.stream().findFirst(name -> name.startsWith("B"));
~~~

Correct pattern:

~~~java
names.stream()
    .filter(name -> name.startsWith("B"))
    .findFirst();
~~~

Writing `filter` first is **composing the condition** with the lookup operation: candidates are inspected in turn, selecting only values satisfying the condition.

### 2.3. After `findFirst`, There Is No Stream

~~~java
Optional<String> candidate = names.stream()
    .filter(s -> !s.isBlank())
    .findFirst();

String result = candidate
    .map(String::toUpperCase)
    .orElse("NONE");
~~~

The second `map` is **`Optional.map`**, not `Stream.map`. We are transforming **a single potentially absent result**, not continuing to traverse the whole collection.

## 3. `findAny()`: Picking an Element Without Committing to Position

`Stream.findAny()` returns an `Optional<T>` for **some** element of the stream if one exists, or `Optional.empty()` if none does. It is specified to be **explicitly nondeterministic** to allow optimization choices, especially in parallel execution.

~~~java
List<Integer> numbers = List.of(10, 20, 30, 40);

Optional<Integer> any = numbers.parallelStream()
    .filter(n -> n >= 20)
    .findAny();

System.out.println(any);
// May be 20, 30, or 40.
~~~

**Do not assert** that `findAny()` will always return 20 on a sequential stream or always return 30 on a parallel stream, even if a specific run happens to produce a stable result.

### 3.1. When to Choose `findFirst`, When `findAny`?

- If you need "**the first lesson in the syllabus** that has not been reviewed," choose `findFirst` on a source with defined order.
- If you only need "**any** single lesson to inspect," you can choose `findAny`.
- If you need a **deterministic result for tests/APIs**, do not use `findAny` to infer ordering; use `findFirst` with an ordered source, or sort / assign a priority key first.
- If you only need to know "**whether such a lesson exists**," prefer `anyMatch`—no need to return an object.

### 3.2. `findFirst` Does Not Invent a New Order

~~~java
Set<String> keys = Set.of("A", "B", "C");

Optional<String> first = keys.stream().findFirst();
~~~

The iteration/encounter order of different `Set` implementations may be unspecified; with `Set.of`, **there is no guarantee of picking A**. If you want "smallest lexicographically," write:

~~~java
Optional<String> alphabeticallyFirst =
    keys.stream().min(String::compareTo);
~~~

or `.sorted().findFirst()` when the corresponding semantics are strictly needed. That **defines the selection criterion** rather than relying on the accidental order of a `Set`.

### 3.3. `findAny` in Parallel Streams

For an ordered pipeline, `findFirst` must respect encounter order when present; that can reduce parallel optimization opportunities. `findAny` is allowed to return earlier in some situations, though **it is not guaranteed to be faster**. More elements than expected may already have been evaluated due to work splitting among tasks.

## 4. `anyMatch`: Existence of at Least One Matching Element

For collection \(X\) and predicate \(p\):

\[
\operatorname{anyMatch}(X,p)
\iff \exists x\in X:\ p(x).
\]

In Java:

~~~java
List<Integer> values = List.of(3, 5, 8, 11);

boolean hasEven = values.stream()
    .anyMatch(n -> n % 2 == 0);

System.out.println(hasEven); // true
~~~

Because 8 is an even element, the existential claim is true; there is no need to know whether elements after 8 satisfy the predicate.

### 4.1. Short-Circuit: Stopping Once a Witness Exists

~~~text
anyMatch(n -> n % 2 == 0)

3 -> false
5 -> false
8 -> true  => can stop
11 -> does not need to be checked in this sequential traversal
~~~

Once an element satisfying `p` is encountered, the result `true` is already determined. By API specification, `anyMatch` is a **short-circuiting terminal operation**; in parallel execution, other tasks may already have evaluated additional elements before the stop signal propagates to them.

### 4.2. Checking Existence Differs from Fetching the Element

~~~java
boolean exists = values.stream().anyMatch(n -> n > 7);

Optional<Integer> witness = values.stream()
    .filter(n -> n > 7)
    .findFirst();
~~~

Both ask about the same condition, but with different **result types**. Do not write `findFirst().get()` when you only want a boolean.

### 4.3. `anyMatch` on an Empty Collection

~~~java
boolean found = List.<Integer>of().stream()
    .anyMatch(n -> n > 0);

System.out.println(found); // false
~~~

There is no element to serve as a witness, so the statement "there exists a matching element" is **false**.

## 5. `allMatch`: Every Element Must Satisfy the Condition

In logic:

\[
\operatorname{allMatch}(X,p)
\iff \forall x\in X:\ p(x).
\]

~~~java
List<Integer> quantities = List.of(1, 2, 5);

boolean allPositive = quantities.stream()
    .allMatch(n -> n > 0);

System.out.println(allPositive); // true
~~~

If 0 is added:

~~~java
List<Integer> changed = List.of(1, 2, 0, 5);

boolean allPositive = changed.stream()
    .allMatch(n -> n > 0);

System.out.println(allPositive); // false
~~~

### 5.1. Short-Circuit: One Counterexample Suffices to Refute "All"

~~~text
allMatch(n -> n > 0)

1 -> true
2 -> true
0 -> false => can stop
5 -> does not need to be checked in sequential traversal
~~~

`allMatch` **does not** need to read remaining elements once it detects one element that fails the predicate.

### 5.2. Empty Set: Why Does `allMatch` Return True?

~~~java
boolean allPositive = List.<Integer>of().stream()
    .allMatch(n -> n > 0);

System.out.println(allPositive); // true
~~~

This is **vacuous truth**: the statement "every element in the set is positive" has no counterexample when the set has no elements.

This **does not mean** a class with zero lessons is approved for release. If the business rule requires "at least one lesson" **and** "every lesson reviewed," both conditions must be written explicitly.

~~~java
boolean ready = !lessons.isEmpty()
    && lessons.stream().allMatch(Lesson::reviewed);
~~~

Omitting `!lessons.isEmpty()` allows an empty list to pass `allMatch` in violation of the business requirement.

## 6. `noneMatch`: No Element May Satisfy a Forbidden Condition

\[
\operatorname{noneMatch}(X,p)
\iff \neg\exists x\in X:\ p(x).
\]

~~~java
List<Integer> values = List.of(1, 3, 5);

boolean noneEven = values.stream()
    .noneMatch(n -> n % 2 == 0);

System.out.println(noneEven); // true
~~~

When `4` is added, `noneMatch` returns `false`, because an element has been found that serves as a **counterexample** to "none."

### 6.1. Short-Circuit and Empty Set

- `noneMatch(p)` can stop as soon as it **encounters an element satisfying p**.
- On an empty collection, `noneMatch(p)` returns **true**.
- The predicate **is not invoked** for any element when the source is empty.

~~~java
System.out.println(
    List.<String>of().stream()
        .noneMatch(s -> s.isBlank())
); // true
~~~

### 6.2. Watch Predicate Naming

~~~java
boolean noneBlocked = lessons.stream()
    .noneMatch(Lesson::blocked);
~~~

Reads naturally: "**none** of the lessons are `blocked`." If the predicate is already negated like `notBlocked`, combining it with `noneMatch` easily leads to **double negation**:

~~~java
// This means: no lesson is unblocked
// => EVERY lesson is blocked (over a finite domain).
boolean allBlocked = lessons.stream()
    .noneMatch(lesson -> !lesson.blocked());
~~~

Choose clear names such as `hasBlocked`, `noneBlocked`, `allReviewed`, and `anyUnreviewed` to prevent logic mistakes.

## 7. Truth Table for Empty and Non-Empty Sets

The `*Match` operations realize logical quantifiers over traversable elements.

| Dataset | `anyMatch(p)` | `allMatch(p)` | `noneMatch(p)` |
| --- | --- | --- | --- |
| `[]` | `false` | `true` | `true` |
| `[p=true]` | `true` | `true` | `false` |
| `[p=false]` | `false` | `false` | `true` |
| `[true,true]` | `true` | `true` | `false` |
| `[true,false]` | `true` | `false` | `false` |
| `[false,false]` | `false` | `false` | `true` |

The `true/false` values in the first column of the non-empty rows represent the **predicate's result on each element**, not raw element values.

### 7.1. Four Results to Remember

~~~text
Empty source:
  findFirst()    -> Optional.empty()
  findAny()      -> Optional.empty()
  anyMatch(p)    -> false
  allMatch(p)    -> true
  noneMatch(p)   -> true
~~~

`allMatch` and `noneMatch` are **both true** on an empty set because there is no counterexample to "all match" and no witness for "some element matches."

### 7.2. When the Business Domain Disallows Empty Input

~~~java
static boolean validSubmission(List<Lesson> lessons) {
    return !lessons.isEmpty()
        && lessons.stream().allMatch(Lesson::reviewed)
        && lessons.stream().noneMatch(Lesson::blocked);
}
~~~

`!isEmpty()` is an **independent business condition**, not a workaround for a bug in `allMatch`.

### 7.3. `allMatch` Does Not Report "Actually Checked at Least One Element"

If you want to report both "no elements" and "all valid," do not collapse them into a single boolean. Use a record:

~~~java
record ValidationSummary(
    boolean hasElements,
    boolean allValid
) {}
~~~

Separating the two fields lets the UI show accurate messages such as "List is empty" vs. "Contains invalid element."

## 8. Logical Laws Between `anyMatch`, `allMatch`, and `noneMatch`

Suppose predicate \(p\) is defined on every element and has no side effects affecting traversal. For a finite set:

\[
\operatorname{noneMatch}(p)=\neg\operatorname{anyMatch}(p).
\]

\[
\operatorname{allMatch}(p)=
\neg\operatorname{anyMatch}(\neg p).
\]

\[
\operatorname{anyMatch}(p)=
\neg\operatorname{allMatch}(\neg p).
\]

\[
\operatorname{noneMatch}(p)=
\operatorname{allMatch}(\neg p).
\]

In Java:

~~~java
List<Integer> values = List.of(1, 3, 5);
Predicate<Integer> isEven = n -> n % 2 == 0;

boolean a = values.stream().noneMatch(isEven);
boolean b = !values.stream().anyMatch(isEven);
boolean c = values.stream().allMatch(isEven.negate());

System.out.println(a == b && b == c); // true
~~~

### 8.1. The Laws Still Hold on an Empty Set

~~~text
noneMatch(p) = true
!anyMatch(p) = !false = true
allMatch(not p) = true
~~~

This is one reason why choosing `allMatch(empty)=true` **aligns with logical laws**.

### 8.2. Distinguish Result Equivalence from Side-Effect Equivalence

If `p` logs, mutates variables, or reads a clock, two pipelines may return the same boolean in a run while **not having the same callback invocation count or order**, especially under parallel execution. The laws above are for **reasoning about values**, not guaranteeing an identical I/O trace.

### 8.3. Logical Laws Do Not Reuse the Same Stream Object

Each call to `values.stream()` creates a new pipeline over the collection source. You cannot run a terminal operation on a `Stream` object and then evaluate the next check on **that same stream**; that is a Stream lifecycle rule, not a mathematical limitation of quantifiers.

## 9. `Predicate<T>` and Condition Composition

A `Predicate<T>` is a function of the form:

\[
p:T\to boolean.
\]

In Java:

~~~java
import java.util.function.Predicate;

Predicate<Lesson> reviewed = Lesson::reviewed;
Predicate<Lesson> notBlocked = lesson -> !lesson.blocked();
Predicate<Lesson> publishable = reviewed.and(notBlocked);

boolean allPublishable = lessons.stream()
    .allMatch(publishable);
~~~

`Predicate.and`, `.or`, and `.negate` compose logic over **the same input**, rather than piping a boolean output into a function expecting a `Lesson`.

### 9.1. `and`: Satisfying Both Conditions Simultaneously

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;
Predicate<Integer> positiveEven = positive.and(even);

boolean hasPositiveEven = List.of(-2, 3, 8).stream()
    .anyMatch(positiveEven);

System.out.println(hasPositiveEven); // true
~~~

`positive.and(even)` performs **short-circuiting inside the predicate**: if `positive.test(n)` is false, `even.test(n)` does not need to be called.

### 9.2. `or`: Either Condition Is True

~~~java
Predicate<Integer> negative = n -> n < 0;
Predicate<Integer> tooLarge = n -> n > 100;
Predicate<Integer> needsAttention = negative.or(tooLarge);

boolean found = List.of(1, 50, 150).stream()
    .anyMatch(needsAttention);

System.out.println(found); // true
~~~

### 9.3. `negate`: Negating a Predicate

~~~java
Predicate<Lesson> blocked = Lesson::blocked;
Predicate<Lesson> allowed = blocked.negate();

boolean noBlockedA = lessons.stream().noneMatch(blocked);
boolean noBlockedB = lessons.stream().allMatch(allowed);
~~~

Both results are logically equivalent given a stable source and a pure predicate.

### 9.4. Do Not Confuse `Predicate.and` with `Function.andThen`

`Function<A,B>.andThen(Function<B,C>)` passes **output B** into a subsequent function. `Predicate<T>.and(Predicate<? super T>)` evaluates **two conditions on the same T**, short-circuiting on the boolean result. Although both reflect higher-order function composition, **their types and semantics differ**.

## 10. From `filter().count() > 0` to `anyMatch`

A common design mistake is scanning the entire collection just to answer an existence question:

~~~java
boolean hasBlocked = lessons.stream()
    .filter(Lesson::blocked)
    .count() > 0;
~~~

Write it directly:

~~~java
boolean hasBlocked = lessons.stream()
    .anyMatch(Lesson::blocked);
~~~

Semantically, both answer "is there at least one blocked lesson?" on a stable source with a pure predicate. However, `anyMatch` can **stop immediately once evidence is found**; `count()` aims to compute **cardinality** and typically evaluates all candidates, even though Stream implementations may optimize depending on source/pipeline.

### 10.1. `count() == size` Is Also Not Preferred for "All"

~~~java
boolean allReviewed = lessons.stream()
    .filter(Lesson::reviewed)
    .count() == lessons.size();
~~~

Prefer writing:

~~~java
boolean allReviewed = lessons.stream()
    .allMatch(Lesson::reviewed);
~~~

For a stable `List`, both expressions yield the same boolean; `allMatch` expresses **intent** directly and short-circuits if an unreviewed lesson is encountered.

### 10.2. When `count()` Is the Right Operation

If the product asks "**how many** lessons are unreviewed," `count()` is the natural choice:

~~~java
long unreviewedCount = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .count();
~~~

Do not replace it with `anyMatch`: a boolean cannot tell you the count.

### 10.3. `filter().findFirst().isPresent()` Is Valid but Often Redundant

~~~java
boolean existsA = lessons.stream()
    .filter(Lesson::blocked)
    .findFirst()
    .isPresent();

boolean existsB = lessons.stream()
    .anyMatch(Lesson::blocked);
~~~

If you only need existence, `existsB` states the intent more clearly. If the next step needs **the first blocked lesson itself** to display an error, keep `findFirst` and handle the `Optional<Lesson>`.

## 11. Finding Elements and Handling Absence with `Optional`

`Stream.findFirst` and `findAny` return `Optional<T>` because the stream may contain no matching element. `Optional` forces the caller **to consider the not-found case**, instead of assuming an object is present.

~~~java
Optional<Lesson> candidate = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .findFirst();

candidate.ifPresent(lesson ->
    System.out.println(lesson.id())
);
~~~

This snippet illustrates consuming the result, though `System.out.println` is a **side effect in the shell/UI** and should not be placed inside a reusable pure query function.

### 11.1. Transforming a Present Result with `map`

~~~java
Optional<String> firstId = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .findFirst()
    .map(Lesson::id);
~~~

If nothing matches, `firstId` is `Optional.empty()`. If found, it contains the ID of the matching lesson.

### 11.2. `orElse`, `orElseGet`, `orElseThrow`

~~~java
String firstUnreviewedId = firstId.orElse("NONE");

String idForDisplay = firstId.orElseGet(
    () -> "No pending lesson"
);
~~~

`orElse` **evaluates its argument eagerly at call time**. `orElseGet` takes a `Supplier` and invokes it only when the `Optional` is empty. For an expensive or side-effecting fallback:

~~~java
String id = firstId.orElseGet(
    () -> expensiveFallback()
);
~~~

this avoids running the fallback when a value was already found. In this example `expensiveFallback()` is an illustrative function defined elsewhere; **do not introduce I/O into the pure core** merely to compute a fallback.

If "not found" violates the contract unexpectedly:

~~~java
Lesson required = lessons.stream()
    .filter(l -> l.id().equals("L01"))
    .findFirst()
    .orElseThrow(() ->
        new IllegalStateException("L01 missing")
    );
~~~

Distinguish **missing as an expected business outcome** (`Optional`, `Result`) from an **internal invariant violation** where throwing an exception is appropriate.

### 11.3. Do Not Call `.get()` Unchecked

~~~java
// Risk of NoSuchElementException when not found:
// Lesson lesson = lessons.stream()
//     .filter(Lesson::blocked)
//     .findFirst().get();
~~~

`Optional.get()` does not conjure an element into existence; it throws `NoSuchElementException` when empty. Only use it when presence is genuinely proven for **that exact `Optional`**, rather than checking one stream and reading another that might have changed.

### 11.4. `Optional` Does Not Carry a Failure Reason

`Optional.empty()` says **no value is present**, but does not explain "lesson does not exist," "lesson is not viewable," or "database timeout." If failures must be distinguished, design the API with an explicit **error-bearing result type** or `Result<T>` rather than collapsing every failure into empty.

## 12. Null, Optional, and Null Elements in the Source

A stream may originate from a collection containing `null` (for example an `ArrayList`), but **`findFirst`/`findAny` cannot return an Optional containing null**. If the selected element is null, the terminal operation may throw `NullPointerException`.

~~~java
List<String> nullable = new ArrayList<>();
nullable.add(null);
nullable.add("A");

// May throw NullPointerException:
// nullable.stream().findFirst();
~~~

### 12.1. Best Practice: Guard Data at the Boundary

~~~java
List<String> stable = List.copyOf(
    List.of("A", "B", "C")
);
~~~

`List.copyOf` **disallows null elements**, so creating snapshots like this makes queries easier to reason about. It does not deep-copy mutable elements inside; when elements are mutable objects, defensive copies or value objects are still required.

### 12.2. If an External Source Contains Null and You Want to Skip It

~~~java
Optional<String> firstNonNull = nullable.stream()
    .filter(Objects::nonNull)
    .findFirst();
~~~

Here `Objects::nonNull` removes null values before the terminal operation. However, **do not silently skip null if null indicates corrupted data**; you may need to return a validation error instead of "not found."

### 12.3. Predicates Can Also Throw on Null

~~~java
// Throws NPE if a null element is encountered:
// nullable.stream().anyMatch(String::isBlank);
~~~

If null is permitted by the domain:

~~~java
boolean hasBlankOrMissing = nullable.stream()
    .anyMatch(s -> s == null || s.isBlank());
~~~

This matches a "null means missing" policy; if another policy applies, represent it explicitly. **Having static type `String` does not guarantee non-null at Java runtime.**

## 13. How Do Lazy Evaluation and Short-Circuiting Differ?

`Stream.filter`/`map` are **intermediate operations**: they build the pipeline without starting traversal. `findFirst`, `findAny`, `anyMatch`, `allMatch`, and `noneMatch` are **terminal operations**: they drive evaluation to produce a result.

~~~java
Stream<Integer> candidates = List.of(1, 2, 3, 4).stream()
    .filter(n -> n % 2 == 0);
// Up to here, the filter callback has not necessarily run.

boolean found = candidates.anyMatch(n -> n >= 2);
// The terminal operation triggers pipeline execution.
~~~

### 13.1. Short-Circuiting Does Not Mean "Callback Always Runs Once Per Element Up to Witness"

For a sequential ordered stream, `anyMatch` typically stops at the first true match, and `allMatch` stops at the first counterexample. However:

- There is no guarantee that **each callback is invoked an exact number of times** across all execution models.
- In parallel streams, tasks may already have processed additional elements before stopping.
- Certain sources/spliterators and terminal operations apply their own optimizations.
- Never use the invocation count of `predicate.test` for billing, audit logging, or database updates.

### 13.2. Do Not Put Important Side Effects Inside `peek`/Predicates

~~~java
// Design counterexample:
boolean hasBlocked = lessons.stream()
    .peek(lesson -> audit(lesson))
    .anyMatch(Lesson::blocked);
~~~

Suppose `audit(...)` must record **every** lesson. `anyMatch` can stop early after one blocked lesson; the remaining ones **are not audited**. That is not a bug in `anyMatch`, but **using the wrong tool**.

To audit everything, use an effectful procedure with a clear lifecycle/transaction; for pure queries, keep predicates side-effect-free.

### 13.3. A Stream Does Not Automatically Cache Results

~~~java
Stream<Lesson> stream = lessons.stream();
boolean a = stream.anyMatch(Lesson::blocked);

// Invalid: the stream has already had a terminal operation.
// boolean b = stream.allMatch(Lesson::reviewed);
~~~

Create a **new stream from a stable snapshot**:

~~~java
boolean anyBlocked = lessons.stream().anyMatch(Lesson::blocked);
boolean allReviewed = lessons.stream().allMatch(Lesson::reviewed);
~~~

If multiple queries must run against a **single-use source stream** (such as I/O data), design a single-pass aggregation or materialize safely within a memory budget. You cannot assume a closed socket/file stream can be reopened.

## 14. Short-Circuiting and Infinite Streams

Java allows streams to be generated in ways that may never terminate:

~~~java
boolean containsTen = Stream.iterate(0, n -> n + 1)
    .anyMatch(n -> n == 10);

System.out.println(containsTen); // true
~~~

On this sequential stream starting at 0 and incrementing by 1, **element 10 appears after finitely many steps**, so `anyMatch` can finish.

### 14.1. Three Questions That May Never Terminate

~~~java
// Do not execute the following lines:
// Stream.iterate(0, n -> n + 1).anyMatch(n -> n < 0);
// Stream.iterate(0, n -> n + 1).allMatch(n -> n >= 0);
// Stream.iterate(0, n -> n + 1).noneMatch(n -> n < 0);
~~~

If a stream genuinely does not end and the needed witness or counterexample never occurs, the terminal operation cannot return in finitely many steps.

**Java arithmetic note:** `Stream.iterate` with `int` can **overflow** after enough steps. To reason rigorously about an infinite stream, consider a `BigInteger` sequence or a constant stream:

~~~java
// Always produces 1, never produces 0:
Stream.generate(() -> 1);
~~~

For this infinite generated stream, `anyMatch(n -> n == 0)` cannot complete without external interruption; `allMatch(n -> n == 1)` also cannot prove termination by inspecting a finite prefix.

### 14.2. Using `limit` for a Finite Scope

~~~java
boolean hasNegative = Stream.iterate(0, n -> n + 1)
    .limit(100)
    .anyMatch(n -> n < 0);

System.out.println(hasNegative); // false
~~~

We only checked the first 100 elements. **`false` here does not prove the entire infinite sequence has no negatives**; it proves none appear in the **defined prefix**.

### 14.3. `findFirst` on an Infinite Stream

~~~java
Optional<Integer> firstEven = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .findFirst();
// Optional[2]
~~~

If the predicate is never satisfied, `.findFirst()` on an infinite source can also **fail to terminate**. This is a **termination** risk unrelated to the return type being `Optional`.

## 15. Encounter Order and Reproducible Results

Different sources have different ordering contracts:

| Source | Reliable Encounter Order? | Guidance |
| --- | --- | --- |
| `ArrayList`, `List.of` | Yes, by index | `findFirst` has clear meaning |
| `LinkedHashSet` | Yes, by insertion order | Changing insertion order changes first |
| `TreeSet` | Yes, by comparator | `findFirst` typically corresponds to smallest element |
| `HashSet` | No order guarantee | Do not rely on a "first" element |
| `Map.entrySet().stream()` | Depends on Map type | `HashMap` is unordered; `LinkedHashMap` is ordered |
| `Stream.generate` | No index-like encounter order | Use when positional first is not needed |

### 15.1. `findFirst` in a Parallel Stream with an Ordered Source

~~~java
List<Integer> numbers = List.of(100, 200, 300, 400);

Optional<Integer> first = numbers.parallelStream()
    .filter(n -> n >= 200)
    .findFirst();

System.out.println(first); // Optional[200]
~~~

A stream from a `List` has encounter order; `findFirst` must return the **first matching element in that order**, even when elements are processed in parallel.

### 15.2. `findAny` Has No Such Constraint

~~~java
Optional<Integer> any = numbers.parallelStream()
    .filter(n -> n >= 200)
    .findAny();

// May return 200, 300, or 400.
~~~

Do not write a unit test asserting `findAny()==200`. Test that the result **belongs to the set of elements satisfying the predicate**.

### 15.3. `.unordered()` Changes Selection Freedom

~~~java
Optional<Integer> any = numbers.parallelStream()
    .unordered()
    .filter(n -> n >= 200)
    .findAny();
~~~

`unordered()` allows subsequent operations to relax encounter-order constraints, potentially enabling optimizations. However, if the requirement is "the first lesson in curriculum order," **do not** place `.unordered()` and expect `findFirst` to preserve that meaning.

### 15.4. When Priority Order Is Explicit, State a Comparator

~~~java
record Candidate(String id, int priority) {}

Optional<Candidate> best = List.of(
    new Candidate("A", 2),
    new Candidate("B", 1),
    new Candidate("C", 1)
).stream().min(
    Comparator.comparingInt(Candidate::priority)
        .thenComparing(Candidate::id)
);

System.out.println(best); // Optional[Candidate[id=B, priority=1]]
~~~

Finding **min by comparator** is different from finding **first by encounter order**. If priority carries business meaning, encode that criterion explicitly instead of hoping source order happens to match.

## 16. `Collection.contains`, `Set.contains`, and `Map.containsKey`

Not every "does it exist?" query needs a stream. When checking **value equality against a single value**, collections provide direct APIs.

~~~java
List<String> ids = List.of("L01", "L02", "L03");
boolean hasL02 = ids.contains("L02"); // true
~~~

### 16.1. If Called Repeatedly

~~~java
Set<String> idIndex = Set.copyOf(ids);
boolean hasL02 = idIndex.contains("L02");
~~~

For `HashSet` and well-hashed set structures, membership lookup typically has **expected cost near O(1)**, compared to `List.contains` or `stream().anyMatch(id::equals)` which are typically O(n) in list length. This is a **trade-off of upfront indexing** and memory usage, not an O(1) guarantee for every `Set`.

### 16.2. `Map.containsKey` Is Not `containsValue`

~~~java
Map<String, Integer> minutes = Map.of(
    "L01", 15,
    "L02", 20
);

boolean hasId = minutes.containsKey("L02"); // true
boolean hasTwenty = minutes.containsValue(20); // true
~~~

`containsKey` checks **keys**; `containsValue` checks **values**. In common hash maps, key lookup is hash-indexed, whereas value lookup generally inspects entries.

### 16.3. Equality and Predicates Are Different Kinds of Questions

~~~java
// Find ID equal to "L02":
ids.contains("L02");

// Find an ID starting with "L":
ids.stream().anyMatch(id -> id.startsWith("L"));
~~~

`contains` typically relies on `equals`; `anyMatch` can express **arbitrary conditions**. Do not switch to `contains` if the question is not equality.

### 16.4. Mutable Keys Break Membership

If a key in a `HashSet`/`HashMap` has `hashCode/equals` that mutates after insertion, lookup may fail to find it. In FP style, using **immutable value objects** for keys avoids this bug. However, a `record` holding a mutable `List`/array does not automatically guarantee deep hash stability; ownership and defensive copying must still be checked.

## 17. Nested Queries: Existence Inside a Child Collection

A course contains chapters; each chapter contains lessons. The question "is there any blocked lesson in any chapter?" corresponds to:

\[
\exists\ \text{chapter}\;:\;
\exists\ \text{lesson in chapter}\;:\;\text{blocked}(lesson).
\]

With the model:

~~~java
record Chapter(String id, List<Lesson> lessons) {}

List<Chapter> chapters = List.of(
    new Chapter("C1", lessons)
);
~~~

You do not need `flatMap` if you only return a boolean:

~~~java
boolean hasBlockedAnywhere = chapters.stream()
    .anyMatch(chapter -> chapter.lessons().stream()
        .anyMatch(Lesson::blocked));
~~~

**Both levels can short-circuit**: as soon as a blocked lesson is found in one chapter, that chapter satisfies the outer predicate, so remaining chapters do not need to be checked.

### 17.1. "Every Chapter Has at Least One Lesson" Differs from "Every Lesson Is Valid"

~~~java
boolean everyChapterHasLessons = chapters.stream()
    .allMatch(c -> !c.lessons().isEmpty());

boolean everyLessonReviewed = chapters.stream()
    .allMatch(c -> c.lessons().stream()
        .allMatch(Lesson::reviewed));
~~~

If `chapters=[]`, both `allMatch` calls return `true`. If one chapter has an empty lesson list, `everyLessonReviewed` can **still** return `true` because the inner `allMatch` on an empty list is true, whereas `everyChapterHasLessons` is false. These are **two distinct domain rules**.

### 17.2. "No Chapter Contains a Blocked Lesson"

~~~java
boolean noBlockedAnywhere = chapters.stream()
    .noneMatch(c -> c.lessons().stream()
        .anyMatch(Lesson::blocked));
~~~

For better readability, create a named predicate:

~~~java
Predicate<Chapter> containsBlocked = chapter ->
    chapter.lessons().stream().anyMatch(Lesson::blocked);

boolean noBlocked = chapters.stream().noneMatch(containsBlocked);
~~~

### 17.3. When `flatMap` Is More Appropriate

If you need **the first blocked lesson in order across all chapters and lessons**, you can flatten:

~~~java
Optional<Lesson> firstBlocked = chapters.stream()
    .flatMap(chapter -> chapter.lessons().stream())
    .filter(Lesson::blocked)
    .findFirst();
~~~

`flatMap` produces a flat stream of lessons preserving encounter order when source and pipeline are ordered; `findFirst` takes the first matching lesson. That is a **different requirement** from merely returning an existence boolean.

### 17.4. Avoid Creating a Stream Just for Simple Membership

If `Chapter` already holds `Set<String> lessonIds`, the question "does the chapter contain lesson ID L05?" can use `.contains("L05")` instead of scanning every `Lesson`. **Choose the algorithm from the problem**, rather than assuming "everything needs a stream."

## 18. Effects and Concurrency: Predicates Must Be Non-Interfering

Java Streams expect callbacks in many pipelines to be **non-interfering** and, in most cases, **stateless**. A predicate like:

~~~java
AtomicInteger counter = new AtomicInteger();
boolean found = lessons.parallelStream()
    .anyMatch(lesson -> {
        counter.incrementAndGet();
        return lesson.blocked();
    });
~~~

may return a correct boolean, yet **`counter` does not reflect the number of lessons**: short-circuiting and parallelism leave some lessons unevaluated. Do not use `counter` for billing, audit counts, or claiming "all items were checked."

### 18.1. Mutating the Source During Traversal

~~~java
List<Integer> mutable = new ArrayList<>(List.of(1, 2, 3));

// Do not do this:
// mutable.stream().anyMatch(n -> {
//     mutable.add(n);
//     return n == 3;
// });
~~~

Modifying the source during stream traversal can cause `ConcurrentModificationException`, skipped elements, or unspecified behavior; switching to `.parallelStream()` does not fix it.

### 18.2. A Thread-Safe Collection Does Not Make a Callback Pure

`ConcurrentHashMap` has its own iterator and concurrency semantics; if a predicate still reads/writes a global counter or database, the query does not become **referentially transparent**. Separate concerns:

~~~text
Imperative shell:
    receive/read data snapshot
               |
               v
Functional core:
    anyMatch / allMatch / noneMatch / findFirst
               |
               v
Imperative shell:
    write logs and decide actions
~~~

### 18.3. A Stable Snapshot Differs from a Live View

~~~java
List<Lesson> snapshot = List.copyOf(mutableLessons);
~~~

This returns a copy whose structure **cannot be mutated through the returned `List`**, but it is not an **atomic** snapshot if another thread mutates `mutableLessons` unsynchronized. In production, capture data from a consistent source via a lock, transaction, or safely published immutable value.

If each `Lesson` holds mutable objects, `List.copyOf` also **does not deep-copy elements**. The later case study uses a `record` with immutable fields and defensive copies to protect values.

## 19. Performance and Complexity of Lookup Operations

Suppose a collection has \(n\) elements, evaluating the predicate on one element costs \(C_p\), and the source is finite.

| Query | Best Case | Worst Case | Notes |
| --- | --- | --- | --- |
| `anyMatch(p)` | \(O(C_p)\) if first matches | \(O(n C_p)\) | Stops upon seeing `true` |
| `allMatch(p)` | \(O(C_p)\) if first fails | \(O(n C_p)\) | Stops upon seeing `false` |
| `noneMatch(p)` | \(O(C_p)\) if first matches | \(O(n C_p)\) | Stops upon seeing `true` |
| `filter(p).findFirst()` | \(O(C_p)\) if first matches | \(O(n C_p)\) | Needs the element, not just boolean |
| `filter(p).findAny()` | No order commitment | \(O(n C_p)\) sequential worst case | Parallel adds scheduling overhead |
| `List.contains(x)` | \(O(C_e)\) if first equals | \(O(n C_e)\) | \(C_e\) is equality check cost |
| `HashSet.contains(x)` | Typically expected near \(O(1)\) | Depends on hash/collisions | Must account for index build cost |
| `Map.containsKey(k)` | Typically expected near \(O(1)\) for hash map | Depends on implementation | Checks key, not value |

If the predicate is a simple comparison, \(C_p = O(1)\) is typical. But if the predicate **scans a nested collection** or performs expensive parsing, that cost must not be omitted from complexity analysis.

### 19.1. Multiple Independent Queries Can Traverse the Source Multiple Times

~~~java
boolean allReviewed = lessons.stream().allMatch(Lesson::reviewed);
boolean noneBlocked = lessons.stream().noneMatch(Lesson::blocked);
boolean anyLong = lessons.stream().anyMatch(l -> l.minutes() >= 60);
~~~

In the worst case, three queries inspect up to \(3n\) elements. For small datasets and a few checks, this style may be **clear and fast enough**. If the source is huge, backed by I/O, or expensive to decode, consider a single-pass aggregation loop.

### 19.2. Is a Single Pass Always Better?

Not necessarily. When separated into `*Match` calls, each operation can **short-circuit early**. A single loop building a detailed report often inspects more items and may allocate intermediate results. Optimizing only pays off when backed by **measurements on real workloads**.

### 19.3. Do Not Use Parallel Streams Just Because a List Is Large

`parallelStream` incurs task splitting, scheduler, merging, and contention overhead. Lightweight queries on medium lists can be slower in parallel than sequentially. Moreover, `findFirst` must preserve encounter order on ordered sources. Benchmark with JMH, realistic data, and realistic concurrency before choosing.

### 19.4. Distinguish Latency from Throughput

A parallel `anyMatch` can reduce latency for an expensive predicate in some environments, yet many concurrent requests sharing the common ForkJoinPool can contend for CPU. Purity makes parallelization easier to reason about, **but does not automatically guarantee performance**.

## 20. Finding the First Error or Collecting All Errors?

Validation may require:

~~~text
"Is there at least one unreviewed lesson?"
  -> anyMatch(!reviewed)

"What is the first unreviewed lesson?"
  -> filter(!reviewed).findFirst()

"Are all lessons reviewed?"
  -> allMatch(reviewed)

"List all unreviewed lessons"
  -> filter(!reviewed).toList()
~~~

`findFirst`/`anyMatch` fit **stopping at one piece of evidence**. If the UI needs to **list every error**, you must traverse fully with `filter(...).toList()` or accumulate `Issue` values, rather than using a short-circuit terminal operation and assuming everything was evaluated.

### 20.1. Boolean Check vs. Diagnostics

~~~java
boolean allValid = lessons.stream()
    .allMatch(Lesson::reviewed);

Optional<Lesson> firstInvalid = lessons.stream()
    .filter(l -> !l.reviewed())
    .findFirst();
~~~

This checks logic in two passes. If the screen needs both the boolean answer and the first offending position, you can run only `findFirst` and derive the boolean:

~~~java
Optional<Lesson> firstInvalid = lessons.stream()
    .filter(l -> !l.reviewed())
    .findFirst();

boolean allValid = firstInvalid.isEmpty();
~~~

**Rule:** for a finite collection, pure predicate, and no exceptions, `allMatch(p)` is true iff no element satisfies `!p`. However, if `!lessons.isEmpty()` is also required, check it separately.

### 20.2. Picking the First May Be a Product Requirement

If the UI shows "the first error in lesson order," you must use an ordered source and `findFirst`. With parallel `findAny`, the displayed error could vary across runs on identical input, making testing and user support difficult.

### 20.3. Do Not Use Side Effects in `allMatch` When All Errors Must Be Reported

~~~java
// Not guaranteed to invoke recordError for every invalid lesson:
// boolean valid = lessons.stream().allMatch(lesson -> {
//     if (!lesson.reviewed()) recordError(lesson);
//     return lesson.reviewed();
// });
~~~

`allMatch` stops at the first failure. Use pure `filter`/`map` transformations to build a `List<Issue>` and hand that list to the shell for display/auditing.

## 21. Case Study: Course Release Readiness Check

A content system stores an ordered **list of lessons**. Each lesson has:

- `id`, `title`, `minutes`.
- `reviewed`: whether content review has passed.
- `blocked`: whether release is blocked for an independent reason.
- `topics`: a set of topic tags.

`reviewed` and `blocked` **are not mutually exclusive states**: a lesson may already be reviewed and later blocked for legal/policy reasons, or unreviewed yet unblocked. Using two booleans here makes sense because they represent **two independent attributes**, rather than encoding a multi-phase lifecycle.

### 21.1. Business Rules

A course is **ready for release** in this example if and only if:

1. It has **at least one lesson**.
2. **All** lessons have been reviewed.
3. **No** lesson is blocked.

~~~text
ready = hasLessons && allReviewed && noneBlocked
~~~

When empty, `allReviewed=true` and `noneBlocked=true` logically, yet **`ready=false` because lessons are missing**.

### 21.2. Query Types

| API | Question | Return Type |
| --- | --- | --- |
| `findById(course,id)` | Which lesson has this ID? | `Optional<Lesson>` |
| `firstUnreviewed(course)` | First unreviewed lesson? | `Optional<Lesson>` |
| `findAnyReviewCandidateParallel(course)` | Any reviewable lesson? | `Optional<Lesson>` |
| `hasAnyBlocked(course)` | Any blocked lesson? | `boolean` |
| `allReviewed(course)` | All reviewed? | `boolean` |
| `noneBlocked(course)` | No blocked lessons? | `boolean` |
| `hasTopic(course,topic)` | Any lesson with this topic? | `boolean` |
| `readyForRelease(course)` | Meets all three release conditions? | `boolean` |
| `analyze(course)` | Status snapshot and first error? | `ReadinessReport` |

### 21.3. Input Data Must Be Stable

The example uses:

~~~text
Course(List<Lesson>)
Lesson(String id, String title, int minutes,
       boolean reviewed, boolean blocked, Set<String> topics)
~~~

The `Course` constructor wraps the list via `List.copyOf`, rejects null `Lesson`s, and forbids duplicate IDs. `Lesson` is a record with immutable fields and `Set.copyOf(topics)`; hence queries need no locks when reading a **safely published snapshot**.

### 21.4. Do Not Confuse Same Snapshot with Same Stream

Multiple `course.lessons().stream()` calls can run against **the same immutable `Course`**, each creating a fresh stream. You cannot rerun a terminal operation on an already consumed `Stream`.

### 21.5. `findAny` Must Not Be Used as "First Candidate"

To illustrate arbitrary choice, the case study includes `findAnyReviewCandidateParallel`; tests only verify that the returned element **satisfies the predicate**, never asserting a specific ID when multiple candidates exist. Everywhere a stable message is needed uses `firstUnreviewed`/`firstProblemId` based on list encounter order.

## 22. Complete Java 17 Code: `CourseQueryDemo`

Save the snippet below as `CourseQueryDemo.java` if you want to run it yourself in a Java 17 project. The program uses only the Java standard library, requiring no preview features. Within the STEP 4 scope of this article, the code is an **educational example not compiled/executed during authoring**.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class CourseQueryDemo {
    private CourseQueryDemo() {}

    // Fields hold immutable String, int, boolean, and Set<String>.
    record Lesson(
        String id,
        String title,
        int minutes,
        boolean reviewed,
        boolean blocked,
        Set<String> topics
    ) {
        Lesson {
            id = Objects.requireNonNull(id, "id").strip();
            title = Objects.requireNonNull(title, "title").strip();
            if (id.isEmpty() || title.isEmpty()
                    || minutes <= 0) {
                throw new IllegalArgumentException(
                    "Invalid lesson fields"
                );
            }
            Objects.requireNonNull(topics, "topics");
            for (String topic : topics) {
                if (topic == null || topic.isBlank()) {
                    throw new IllegalArgumentException(
                        "Invalid topic"
                    );
                }
            }
            topics = Set.copyOf(topics);
        }
    }

    // Course is an encounter-ordered snapshot.
    record Course(List<Lesson> lessons) {
        Course {
            lessons = List.copyOf(
                Objects.requireNonNull(lessons, "lessons")
            );
            Set<String> ids = new HashSet<>();
            for (Lesson lesson : lessons) {
                if (!ids.add(lesson.id())) {
                    throw new IllegalArgumentException(
                        "Duplicate lesson id: " + lesson.id()
                    );
                }
            }
        }
    }

    // Pure report computed from a single snapshot.
    record ReadinessReport(
        boolean hasLessons,
        boolean anyUnreviewed,
        boolean allReviewed,
        boolean noneBlocked,
        Optional<String> firstProblemId,
        boolean readyForRelease
    ) {
        ReadinessReport {
            Objects.requireNonNull(
                firstProblemId, "firstProblemId"
            );
            boolean expectedReady =
                hasLessons && allReviewed && noneBlocked;
            if (readyForRelease != expectedReady
                    || anyUnreviewed == allReviewed
                    || (!hasLessons
                        && firstProblemId.isPresent())) {
                throw new IllegalArgumentException(
                    "Inconsistent report"
                );
            }
        }
    }

    private static Course requireCourse(Course course) {
        return Objects.requireNonNull(course, "course");
    }

    // Needs a value: lesson with a given ID.
    static Optional<Lesson> findById(
            Course course, String id) {
        requireCourse(course);
        String expected = Objects.requireNonNull(
            id, "id"
        ).strip();
        if (expected.isEmpty()) {
            throw new IllegalArgumentException("Blank id");
        }
        return course.lessons().stream()
            .filter(l -> l.id().equals(expected))
            .findFirst();
    }

    // Needs the first value in curriculum order.
    static Optional<Lesson> firstUnreviewed(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .filter(l -> !l.reviewed())
            .findFirst();
    }

    // When order priority does not matter:
    // Different valid lessons may be chosen across runs.
    static Optional<Lesson> findAnyReviewCandidateParallel(
            Course course) {
        requireCourse(course);
        return course.lessons().parallelStream()
            .filter(l -> !l.reviewed() && !l.blocked())
            .findAny();
    }

    // Existence question: only needs a boolean.
    static boolean hasAnyBlocked(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .anyMatch(Lesson::blocked);
    }

    static boolean hasAnyUnreviewed(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .anyMatch(l -> !l.reviewed());
    }

    // On an empty list, allMatch() == true.
    static boolean allReviewed(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .allMatch(Lesson::reviewed);
    }

    // On an empty list, noneMatch() == true.
    static boolean noneBlocked(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .noneMatch(Lesson::blocked);
    }

    // Nested membership, exact String match for topic.
    static boolean hasTopic(
            Course course, String topic) {
        requireCourse(course);
        String expected = Objects.requireNonNull(
            topic, "topic"
        );
        if (expected.isBlank()) {
            throw new IllegalArgumentException("Blank topic");
        }
        return course.lessons().stream()
            .anyMatch(l -> l.topics().contains(expected));
    }

    // Nested predicate: a lesson has a topic with the given prefix.
    static boolean hasTopicPrefix(
            Course course, String prefix) {
        requireCourse(course);
        String expected = Objects.requireNonNull(
            prefix, "prefix"
        );
        if (expected.isEmpty()) {
            throw new IllegalArgumentException("Empty prefix");
        }
        return course.lessons().stream()
            .anyMatch(l -> l.topics().stream()
                .anyMatch(t -> t.startsWith(expected)));
    }

    // Includes non-empty requirement, avoiding business misuse of vacuous truth.
    static boolean readyForRelease(Course course) {
        requireCourse(course);
        return !course.lessons().isEmpty()
            && course.lessons().stream()
                .allMatch(Lesson::reviewed)
            && course.lessons().stream()
                .noneMatch(Lesson::blocked);
    }

    // Each stream() call creates an independent pipeline on the same snapshot.
    static ReadinessReport analyze(Course course) {
        requireCourse(course);
        List<Lesson> lessons = course.lessons();
        boolean hasLessons = !lessons.isEmpty();
        boolean anyUnreviewed = lessons.stream()
            .anyMatch(l -> !l.reviewed());
        boolean allReviewed = lessons.stream()
            .allMatch(Lesson::reviewed);
        boolean noneBlocked = lessons.stream()
            .noneMatch(Lesson::blocked);

        Optional<String> firstProblemId = lessons.stream()
            .filter(l -> !l.reviewed() || l.blocked())
            .map(Lesson::id)
            .findFirst();

        return new ReadinessReport(
            hasLessons,
            anyUnreviewed,
            allReviewed,
            noneBlocked,
            firstProblemId,
            hasLessons && allReviewed && noneBlocked
        );
    }

    // When ALL problem lessons must be listed:
    static List<String> allProblemIds(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .filter(l -> !l.reviewed() || l.blocked())
            .map(Lesson::id)
            .toList();
    }

    static Course sample() {
        return new Course(List.of(
            new Lesson(
                "L01", "Pure functions", 30,
                true, false, Set.of("java", "fp")
            ),
            new Lesson(
                "L02", "Composition", 25,
                false, false, Set.of("functions")
            ),
            new Lesson(
                "L03", "Testing", 15,
                true, true, Set.of("testing")
            )
        ));
    }

    static Course readySample() {
        return new Course(List.of(
            new Lesson(
                "A", "Functions", 20,
                true, false, Set.of("fp")
            ),
            new Lesson(
                "B", "Immutability", 20,
                true, false, Set.of("java")
            )
        ));
    }

    public static void main(String[] args) {
        Course course = sample();

        System.out.println(
            firstUnreviewed(course).map(Lesson::id)
        ); // Optional[L02]

        System.out.println(hasAnyBlocked(course)); // true
        System.out.println(allReviewed(course));    // false
        System.out.println(noneBlocked(course));    // false
        System.out.println(readyForRelease(course)); // false
        System.out.println(hasTopic(course, "fp"));  // true

        System.out.println(analyze(course));
        // ReadinessReport[hasLessons=true, ...,
        // firstProblemId=Optional[L02], readyForRelease=false]

        Course empty = new Course(List.of());
        System.out.println(allReviewed(empty));    // true
        System.out.println(noneBlocked(empty));    // true
        System.out.println(readyForRelease(empty)); // false

        System.out.println(
            readyForRelease(readySample())
        ); // true
    }
}
~~~

### 22.1. Why Keep `Course` Immutable?

When multiple calls inside `analyze(course)` observe an unchanging snapshot, `firstProblemId` and all booleans are computed over the exact same data. The constructor:

~~~java
lessons = List.copyOf(lessons);
~~~

prevents callers from adding or removing lessons in `Course`'s list. Each `Lesson` stores `String`/primitives and a structurally unmodifiable `Set<String>`, avoiding mutable aliases in the example model.

**Limitation:** `List.copyOf` does not automatically create an atomic snapshot if another thread mutates the input collection concurrently. The ingestion layer must guarantee a stable source when constructing `Course`.

### 22.2. Why Not Use a Single `Stream` for Every Property?

In `analyze`:

~~~java
lessons.stream().anyMatch(...);
lessons.stream().allMatch(...);
lessons.stream().noneMatch(...);
~~~

Each call to `.stream()` creates a new pipeline; each terminal operation **consumes its own pipeline**. Because the source is an immutable list inside one `Course`, all results reflect the same snapshot. For huge inputs or single-use sources, a single-pass traversal can be designed; this article prioritizes semantic clarity first.

### 22.3. `findAnyReviewCandidateParallel` Intentionally Makes No ID Commitment

We only need **one** lesson that is both unreviewed and unblocked. When multiple lessons qualify, the chosen one depends on the runtime. The method is named `findAny...`, not disguised as `firstUnreviewed`. Tests should only verify that the returned lesson **belongs to the snapshot** and **satisfies the predicate**.

### 22.4. Readiness Report Separates Vacuous Truth from Policy

~~~text
Empty Course:
  hasLessons     = false
  anyUnreviewed  = false
  allReviewed    = true
  noneBlocked    = true
  firstProblemId = Optional.empty
  readyForRelease= false
~~~

That is not a contradiction. The quantifiers remain mathematically sound; requiring **at least one lesson** is an additional policy rule.

### 22.5. Duplicate ID Checks Prevent Ambiguity in `findById`

In this example, `Course`'s constructor forbids duplicate `id`s, so `findById` never has to pick between two lessons sharing an ID. If a domain allows multiple versions sharing an ID, the key must include `version`, or the API must return multiple results instead of using `findFirst` to hide data ambiguity.

### 22.6. Topic Sets Use Exact String Matching

`hasTopic(course,"fp")` differs from `hasTopic(course,"FP")`. If the business requires case-insensitive lookup, **normalize at the boundary** (e.g., `toLowerCase(Locale.ROOT)`) and apply the exact same rule on creation and lookup—never alter only one side and leave confusing behavior.

## 23. JUnit Jupiter: Testing Quantifiers, Optional, Ordering, and Snapshots

A good test suite separates **quantifier logic** from **course policy**, while never assuming `findAny` always picks one specific ID.

Place the class below in `CourseQueryDemoTest.java` in the **same package** as `CourseQueryDemo`, with **JUnit Jupiter 5** configured in the project. This is illustrative test code in the article and **does not have live execution output under STEP 4**.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.SplittableRandom;
import java.util.function.Predicate;
import org.junit.jupiter.api.Test;

class CourseQueryDemoTest {

    private static CourseQueryDemo.Lesson lesson(
            String id, boolean reviewed, boolean blocked) {
        return new CourseQueryDemo.Lesson(
            id, "Title " + id, 10,
            reviewed, blocked, Set.of("fp")
        );
    }

    private static CourseQueryDemo.Course course(
            CourseQueryDemo.Lesson... lessons) {
        return new CourseQueryDemo.Course(
            List.of(lessons)
        );
    }

    @Test
    void sampleHasExpectedFirstUnreviewedAndBlocked() {
        var data = CourseQueryDemo.sample();

        assertEquals(
            Optional.of("L02"),
            CourseQueryDemo.firstUnreviewed(data)
                .map(CourseQueryDemo.Lesson::id)
        );
        assertTrue(CourseQueryDemo.hasAnyBlocked(data));
        assertTrue(CourseQueryDemo.hasAnyUnreviewed(data));
        assertFalse(CourseQueryDemo.allReviewed(data));
        assertFalse(CourseQueryDemo.noneBlocked(data));
        assertFalse(CourseQueryDemo.readyForRelease(data));
    }

    @Test
    void readyCourseRequiresAllThreeConditions() {
        var data = CourseQueryDemo.readySample();

        assertTrue(CourseQueryDemo.allReviewed(data));
        assertTrue(CourseQueryDemo.noneBlocked(data));
        assertFalse(CourseQueryDemo.hasAnyUnreviewed(data));
        assertFalse(CourseQueryDemo.hasAnyBlocked(data));
        assertTrue(CourseQueryDemo.readyForRelease(data));
        assertEquals(List.of(), CourseQueryDemo.allProblemIds(data));
    }

    @Test
    void emptyCourseShowsVacuousTruth() {
        var empty = course();

        assertFalse(CourseQueryDemo.hasAnyBlocked(empty));
        assertFalse(CourseQueryDemo.hasAnyUnreviewed(empty));
        assertTrue(CourseQueryDemo.allReviewed(empty));
        assertTrue(CourseQueryDemo.noneBlocked(empty));
        assertFalse(CourseQueryDemo.readyForRelease(empty));
        assertEquals(Optional.empty(),
            CourseQueryDemo.firstUnreviewed(empty));
        assertEquals(Optional.empty(),
            CourseQueryDemo.findById(empty, "MISSING"));
    }

    @Test
    void singleReviewedUnblockedLessonIsReady() {
        var data = course(lesson("A", true, false));
        assertTrue(CourseQueryDemo.readyForRelease(data));
    }

    @Test
    void singleUnreviewedLessonIsNotReady() {
        var data = course(lesson("A", false, false));
        assertFalse(CourseQueryDemo.readyForRelease(data));
        assertEquals(Optional.of("A"),
            CourseQueryDemo.firstUnreviewed(data)
                .map(CourseQueryDemo.Lesson::id));
    }

    @Test
    void reviewedButBlockedLessonIsNotReady() {
        var data = course(lesson("A", true, true));

        assertTrue(CourseQueryDemo.allReviewed(data));
        assertFalse(CourseQueryDemo.noneBlocked(data));
        assertFalse(CourseQueryDemo.readyForRelease(data));
    }

    @Test
    void findFirstRespectsListEncounterOrder() {
        var data = course(
            lesson("A", false, false),
            lesson("B", false, false),
            lesson("C", true, false)
        );

        assertEquals(
            Optional.of("A"),
            CourseQueryDemo.firstUnreviewed(data)
                .map(CourseQueryDemo.Lesson::id)
        );
    }

    @Test
    void findByIdUsesActualIdNotObjectIdentity() {
        var data = course(
            lesson("A", true, false),
            lesson("B", false, false)
        );

        assertEquals(
            Optional.of("B"),
            CourseQueryDemo.findById(data, " B ")
                .map(CourseQueryDemo.Lesson::id)
        );
        assertTrue(
            CourseQueryDemo.findById(data, "C").isEmpty()
        );
    }

    @Test
    void findAnyParallelOnlyPromisesMatchingCandidate() {
        List<CourseQueryDemo.Lesson> source =
            new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            source.add(lesson(
                "L" + i,
                i % 5 == 0,
                i % 7 == 0
            ));
        }
        var data = new CourseQueryDemo.Course(source);

        for (int i = 0; i < 20; i++) {
            var chosen = CourseQueryDemo
                .findAnyReviewCandidateParallel(data);
            assertTrue(chosen.isPresent());
            assertTrue(data.lessons().contains(chosen.orElseThrow()));
            assertFalse(chosen.orElseThrow().reviewed());
            assertFalse(chosen.orElseThrow().blocked());
        }
        // Do not assert a fixed ID like "L1" or "L2".
    }

    @Test
    void topicQueriesUseExactMembershipAndPrefix() {
        var data = CourseQueryDemo.sample();

        assertTrue(CourseQueryDemo.hasTopic(data, "fp"));
        assertFalse(CourseQueryDemo.hasTopic(data, "FP"));
        assertTrue(CourseQueryDemo.hasTopicPrefix(data, "test"));
        assertFalse(CourseQueryDemo.hasTopicPrefix(data, "math"));
    }

    @Test
    void resultReportIsConsistentWithStandaloneQueries() {
        var data = CourseQueryDemo.sample();
        var report = CourseQueryDemo.analyze(data);

        assertTrue(report.hasLessons());
        assertEquals(
            CourseQueryDemo.hasAnyUnreviewed(data),
            report.anyUnreviewed()
        );
        assertEquals(
            CourseQueryDemo.allReviewed(data),
            report.allReviewed()
        );
        assertEquals(
            CourseQueryDemo.noneBlocked(data),
            report.noneBlocked()
        );
        assertEquals(Optional.of("L02"),
            report.firstProblemId());
        assertEquals(
            CourseQueryDemo.readyForRelease(data),
            report.readyForRelease()
        );
    }

    @Test
    void emptyReportKeepsEmptySeparateFromAllTrue() {
        var report = CourseQueryDemo.analyze(course());

        assertFalse(report.hasLessons());
        assertFalse(report.anyUnreviewed());
        assertTrue(report.allReviewed());
        assertTrue(report.noneBlocked());
        assertTrue(report.firstProblemId().isEmpty());
        assertFalse(report.readyForRelease());
    }

    @Test
    void allProblemsDoNotStopAtFirstViolation() {
        var data = CourseQueryDemo.sample();

        assertEquals(
            List.of("L02", "L03"),
            CourseQueryDemo.allProblemIds(data)
        );
        assertEquals(
            Optional.of("L02"),
            CourseQueryDemo.analyze(data).firstProblemId()
        );
    }

    @Test
    void inputListMutationCannotChangeCourseSnapshot() {
        List<CourseQueryDemo.Lesson> source =
            new ArrayList<>();
        source.add(lesson("A", true, false));
        var data = new CourseQueryDemo.Course(source);

        source.clear();

        assertEquals(1, data.lessons().size());
        assertTrue(CourseQueryDemo.readyForRelease(data));
        assertThrows(UnsupportedOperationException.class,
            () -> data.lessons().clear());
    }

    @Test
    void topicSetIsDefensivelyCopied() {
        Set<String> topics = new HashSet<>(
            Set.of("fp")
        );
        var item = new CourseQueryDemo.Lesson(
            "A", "Topic lesson", 12,
            true, false, topics
        );
        topics.clear();

        assertTrue(item.topics().contains("fp"));
        assertThrows(UnsupportedOperationException.class,
            () -> item.topics().add("new"));
    }

    @Test
    void duplicateIdsAreRejectedRatherThanSilentlySelected() {
        assertThrows(IllegalArgumentException.class,
            () -> course(
                lesson("A", true, false),
                lesson("A", false, false)
            ));
    }

    @Test
    void invalidLessonFieldsAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> new CourseQueryDemo.Lesson(
                "  ", "T", 10, true, false, Set.of()
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new CourseQueryDemo.Lesson(
                "A", "T", 0, true, false, Set.of()
            ));
        assertThrows(NullPointerException.class,
            () -> new CourseQueryDemo.Lesson(
                "A", "T", 10, true, false, null
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new CourseQueryDemo.Lesson(
                "A", "T", 10, true, false, Set.of(" ")
            ));
    }

    @Test
    void blankQueryCriteriaAreRejected() {
        var data = CourseQueryDemo.sample();

        assertThrows(IllegalArgumentException.class,
            () -> CourseQueryDemo.findById(data, "  "));
        assertThrows(IllegalArgumentException.class,
            () -> CourseQueryDemo.hasTopic(data, "  "));
        assertThrows(IllegalArgumentException.class,
            () -> CourseQueryDemo.hasTopicPrefix(data, ""));
    }

    @Test
    void reportConstructorRejectsContradictoryFlags() {
        assertThrows(IllegalArgumentException.class,
            () -> new CourseQueryDemo.ReadinessReport(
                false, false, true, true,
                Optional.empty(), true
            ));
    }

    @Test
    void allAndAnyAreLogicalComplementsForPurePredicate() {
        var data = CourseQueryDemo.sample();
        Predicate<CourseQueryDemo.Lesson> reviewed =
            CourseQueryDemo.Lesson::reviewed;

        boolean all = data.lessons().stream()
            .allMatch(reviewed);
        boolean existsNot = data.lessons().stream()
            .anyMatch(reviewed.negate());

        assertEquals(all, !existsNot);
        assertEquals(
            CourseQueryDemo.noneBlocked(data),
            !CourseQueryDemo.hasAnyBlocked(data)
        );
    }

    @Test
    void exhaustiveFiveElementMasksRespectQuantifierLaws() {
        for (int mask = 0; mask < (1 << 5); mask++) {
            List<CourseQueryDemo.Lesson> values =
                new ArrayList<>();
            for (int i = 0; i < 5; i++) {
                boolean reviewed = (mask & (1 << i)) != 0;
                values.add(lesson(
                    "L" + i, reviewed, false
                ));
            }

            var data = new CourseQueryDemo.Course(values);
            boolean existsUnreviewed =
                CourseQueryDemo.hasAnyUnreviewed(data);
            boolean allReviewed =
                CourseQueryDemo.allReviewed(data);

            assertEquals(!existsUnreviewed, allReviewed);
            assertEquals(
                allReviewed,
                CourseQueryDemo.firstUnreviewed(data).isEmpty()
            );
            assertEquals(
                allReviewed,
                CourseQueryDemo.readyForRelease(data)
            );
        }
    }

    @Test
    void seededRandomSnapshotsRespectReadinessPolicy() {
        var random = new SplittableRandom(20261207);
        for (int run = 0; run < 200; run++) {
            int size = random.nextInt(0, 25);
            List<CourseQueryDemo.Lesson> source =
                new ArrayList<>();
            for (int i = 0; i < size; i++) {
                source.add(lesson(
                    "R" + i,
                    random.nextBoolean(),
                    random.nextBoolean()
                ));
            }
            var data = new CourseQueryDemo.Course(source);
            var report = CourseQueryDemo.analyze(data);

            boolean expectedReady = !source.isEmpty();
            boolean expectedAnyUnreviewed = false;
            boolean expectedAnyBlocked = false;
            String firstProblem = null;

            for (var item : source) {
                if (!item.reviewed()) {
                    expectedAnyUnreviewed = true;
                    expectedReady = false;
                }
                if (item.blocked()) {
                    expectedAnyBlocked = true;
                    expectedReady = false;
                }
                if (firstProblem == null
                        && (!item.reviewed() || item.blocked())) {
                    firstProblem = item.id();
                }
            }

            assertEquals(expectedReady,
                report.readyForRelease());
            assertEquals(expectedAnyUnreviewed,
                report.anyUnreviewed());
            assertEquals(!expectedAnyBlocked,
                report.noneBlocked());
            assertEquals(Optional.ofNullable(firstProblem),
                report.firstProblemId());
        }
    }
}
~~~

### 23.1. Why Not `assertEquals("L01", findAny(...))`?

When multiple lessons match the predicate, `findAny` can return any of them due to scheduling and task splitting. Tests may only assert **properties**: the element belongs to the list and satisfies `!reviewed && !blocked`. If the API must be deterministic by order, the code must use `findFirst` on an ordered source.

### 23.2. Why Are Tests on Empty Collections Important?

In an empty-collection test, we want to see simultaneously:

~~~text
allReviewed(empty) -> true
noneBlocked(empty) -> true
readyForRelease(empty) -> false
~~~

Testing only populated courses makes it easy to miss **vacuous truth** and accidentally publish a course with zero lessons.

### 23.3. Bit-Mask Property Testing

With 5 lessons, there are \(2^5=32\) combinations of `reviewed` states. The test exhaustively sweeps every small combination and asserts:

~~~text
allReviewed == !hasAnyUnreviewed
allReviewed == firstUnreviewed.isEmpty()
~~~

under the condition that the list always **has 5 lessons** and `blocked=false`. This demonstrates **checking quantifier laws over a finite domain** and catches mistakes like swapping `anyMatch` for `allMatch`.

### 23.4. Property Test with an Independent Reference Model

The randomized test uses a plain loop to compute `expectedReady`, `expectedAnyUnreviewed`, `expectedAnyBlocked`, and `firstProblem`, rather than computing expectations via `CourseQueryDemo.analyze`. Thus the test does not merely compare two wrappers over the same bug.

### 23.5. Do Not Turn Callback Counts into a Test Contract

A test might use `AtomicInteger` to illustrate early stopping in a single sequential pass, **but you should not** base production logic or parallel tests on predicate invocation counts. Here, tests focus on **boolean/Optional outputs**, not callback traces.

## 24. Equivalent Transformations and Non-Interchangeable Reorderings

A pipeline is an expression with **clear semantics**, not a list of operations whose order can be shuffled arbitrarily. Some rewrites are safe for pure predicates and stable sources, while others change results.

### 24.1. Existence via Boolean vs. Existence via Optional

For a **finite stream with no null selected** and a pure predicate:

~~~java
boolean existsA = lessons.stream()
    .anyMatch(Lesson::blocked);

boolean existsB = lessons.stream()
    .filter(Lesson::blocked)
    .findAny()
    .isPresent();
~~~

Both expressions are equivalent in **boolean value**. However, `anyMatch` states intent clearly and avoids allocating a wrapper around the element. `findAny` is preferable when you actually need one matching element.

### 24.2. Finding the First Differs from Finding the Minimum

~~~java
List<Integer> values = List.of(50, 20, 30);

Optional<Integer> first = values.stream().findFirst();
Optional<Integer> smallest = values.stream().min(Integer::compareTo);
~~~

`first` holds 50; `smallest` holds 20. Sorting is not a harmless optimization: `.sorted().findFirst()` and `.findFirst()` can return different results.

### 24.3. `findFirst` Before vs. After `filter` Differs

~~~java
List<Integer> values = List.of(3, 4, 6);

Optional<Integer> firstEven = values.stream()
    .filter(n -> n % 2 == 0)
    .findFirst(); // 4

Optional<Integer> unfilteredFirst = values.stream()
    .findFirst(); // 3
~~~

Taking the first element **before** filtering can miss 4 even though it is the first matching element.

### 24.4. Placing `limit` Before `filter` Changes the Checked Scope

~~~java
List<Integer> values = List.of(1, 3, 4, 6);

boolean a = values.stream()
    .limit(2)
    .anyMatch(n -> n % 2 == 0); // false

boolean b = values.stream()
    .filter(n -> n % 2 == 0)
    .limit(2)
    .anyMatch(n -> n == 4); // true
~~~

`limit(2)` before filtering inspects only `[1,3]`. `filter` before `limit` inspects the two even numbers `[4,6]`. **Intermediate operation placement determines the value set the quantifier evaluates.**

### 24.5. Do Not Equate `distinct` with `anyMatch`

When you only need "is there an element satisfying p," adding `.distinct()` usually **does not change the logical boolean result** for a finite source and a pure value-based predicate with proper equality, yet it can add memory/time overhead and alter evaluation timing. If a predicate relies on object identity or relations outside equality, recheck carefully. Do not add `distinct` out of habit.

### 24.6. "All" on a Filtered List Is a Question About a Sub-Domain

~~~java
boolean everyReviewedLessonIsUnblocked = lessons.stream()
    .filter(Lesson::reviewed)
    .allMatch(l -> !l.blocked());
~~~

This asserts "**every reviewed lesson is unblocked**," **not** "every lesson is reviewed and unblocked." A list containing only unreviewed lessons still causes the expression above to return `true` by vacuous truth **after filtering**.

To check that all lessons are ready, write:

~~~java
boolean everyLessonReady = lessons.stream()
    .allMatch(l -> l.reviewed() && !l.blocked());
~~~

and add `!lessons.isEmpty()` if the business rule requires at least one lesson.

## 25. A Logical Result Does Not Replace Input Validation

With:

~~~java
boolean allPositive = quantities.stream()
    .allMatch(n -> n > 0);
~~~

we must know whether `quantities` can contain `null`. If `n=null`, auto-unboxing when comparing to `0` throws `NullPointerException`.

### 25.1. Error Policies Must Be Chosen Explicitly

~~~text
Input:
  [1, null, 5]

Policy A:
  null is invalid data
  => Result/validation error

Policy B:
  null represents missing value
  => allMatch(n -> n != null && n > 0) = false

Policy C:
  ignore missing
  => filter(Objects::nonNull).allMatch(n -> n > 0) = true
~~~

The three policies carry **different semantics** despite all using Streams. Never use `filter(Objects::nonNull)` to mask invalid data when the domain demands an error response.

### 25.2. A Throwing Predicate Differs from Returning False

~~~java
boolean allNumeric = List.of("12", "bad").stream()
    .allMatch(text -> Integer.parseInt(text) > 0);
~~~

Upon encountering `"bad"`, `Integer.parseInt` throws `NumberFormatException`. `allMatch` **does not catch exceptions and turn them into false**. If out-of-domain values are expected, validate/parse safely upfront using a `Result` type or ensure predicates never throw within valid domain boundaries.

### 25.3. Short-Circuiting Can Hide Errors in Unevaluated Elements

~~~java
boolean found = List.of("10", "bad").stream()
    .anyMatch(text -> text.equals("10")
        || Integer.parseInt(text) > 0);
~~~

On an ordered sequential stream in this example, the outcome is decided at `"10"` without parsing `"bad"`. Therefore **a successful `anyMatch` does not prove all data was validated**.

If you need to verify that **every value is valid**, run a dedicated full validation pass under an explicit policy; never rely on an **existence check** to implicitly guarantee dataset validity.

### 25.4. I/O Errors Are Not "Not Found"

A database or file query can suffer network or disk failures. Do not turn every exception into `Optional.empty()` or boolean `false` without distinguishing "no match" from "query could not execute." In business APIs, `Result<Optional<T>,QueryError>` or an explicit exception contract may be more appropriate.

## 26. Resource-Backed Streams: Short-Circuiting Still Requires Closing

Streams backed by in-memory collections typically do not hold closeable OS resources. However, `Files.lines` opens a file handle:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static boolean fileContainsError(Path path)
        throws IOException {
    try (Stream<String> lines = Files.lines(
            path, StandardCharsets.UTF_8)) {
        return lines.anyMatch(
            line -> line.contains("ERROR")
        );
    }
}
~~~

`anyMatch` can stop right away upon hitting an `"ERROR"` line; **that does not remove the obligation to close the stream/file resource**. `try-with-resources` calls `close()` upon exiting the block, even when nothing matches or an exception occurs.

### 26.1. `Files.lines` Can Fail Mid-Consumption

Opening the file can throw `IOException`; during traversal, I/O read errors may be wrapped in `UncheckedIOException` per API contract. Do not treat `false` from `anyMatch` as proof the entire file was read cleanly if an error interrupted traversal.

### 26.2. One Read Pass Does Not Imply a Consistent Snapshot

A file modified by another process while streaming can behave according to filesystem/I/O semantics. When a snapshot is required, use a protocol that captures a stable copy, transaction, or versioned file; **a stream does not provide isolation**.

### 26.3. Closing Resources Is Managed Side Effects

In a functional core / imperative shell architecture, opening and closing files belong to the **shell**, while the predicate inspecting line content can be a pure function. That keeps decision logic easy to test while safeguarding the I/O lifecycle.

## 27. Multi-Criteria Queries Requiring a Single Pass

If processing a very large list requires knowing simultaneously "are there unreviewed lessons?", "are there blocked lessons?", and "what is the first problem lesson?", separate streams may traverse the source multiple times.

A loop with **local mutable variables** can produce the equivalent report without mutating the input:

~~~java
static CourseQueryDemo.ReadinessReport analyzeOnePass(
        CourseQueryDemo.Course course) {
    Objects.requireNonNull(course, "course");
    List<CourseQueryDemo.Lesson> items =
        course.lessons();

    boolean hasLessons = !items.isEmpty();
    boolean anyUnreviewed = false;
    boolean anyBlocked = false;
    String firstProblemId = null;

    for (CourseQueryDemo.Lesson item : items) {
        if (!item.reviewed()) {
            anyUnreviewed = true;
        }
        if (item.blocked()) {
            anyBlocked = true;
        }
        if (firstProblemId == null
                && (!item.reviewed() || item.blocked())) {
            firstProblemId = item.id();
        }
    }

    boolean allReviewed = !anyUnreviewed;
    boolean noneBlocked = !anyBlocked;

    return new CourseQueryDemo.ReadinessReport(
        hasLessons,
        anyUnreviewed,
        allReviewed,
        noneBlocked,
        Optional.ofNullable(firstProblemId),
        hasLessons && allReviewed && noneBlocked
    );
}
~~~

### 27.1. Why Is a Loop Not Necessarily Against FP Thinking?

The variables `anyUnreviewed`, `anyBlocked`, and `firstProblemId` are created **scoped to a single call**, mutating neither `course` nor global state. The output `ReadinessReport` is an immutable value. For the same snapshot, the function returns the same value-equal result: it can be **observably pure** despite using local mutation internally.

### 27.2. Why Is It Still Not Automatically Faster?

The loop above scans the entire list even once **all flags are already decided**, whereas individual `*Match` operations can short-circuit. The optimal choice depends on dataset size, predicate cost, query count, caching, and whether full diagnostics are needed. **Measure**, rather than judging by line count.

### 27.3. Preserve Identical Semantics

The loop above captures `firstProblemId` in **list encounter order**, matching `filter(...).findFirst()`. Switching to a `HashSet` destroys the meaning of "first." Switching to a parallel collector requires defining how ordering and partial results are combined.

## 28. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`findFirst()` returns `T` directly." | Returns `Optional<T>`. |
| "`findFirst(predicate)` exists in Java Stream." | Write `filter(predicate).findFirst()`. |
| "`findAny()` always returns the first element." | No guarantee which element is returned, even sequentially. |
| "`findFirst()` on HashSet always has a stable first element." | HashSet does not guarantee encounter order. |
| "`findFirst()` and `min()` are equivalent." | Encounter-first differs from comparator-min. |
| "`anyMatch()` finds the object for later use." | Returns boolean; use `findFirst`/`findAny` for the object. |
| "`allMatch` on an empty set returns false." | Returns true due to vacuous truth. |
| "`noneMatch` on an empty set returns false." | Returns true. |
| "`anyMatch` on an empty set returns true." | Returns false. |
| "An empty course with `allReviewed=true` is ready." | Requires a separate non-empty check. |
| "`noneMatch(!blocked)` means no lesson is blocked." | Double negation: on a finite domain it actually means every lesson is blocked. |
| "`allMatch(reviewed)` equals `anyMatch(reviewed)`." | Universal quantification differs from existential. |
| "`filter(p).count()>0` is always better than `anyMatch(p)`." | `anyMatch` states intent and short-circuits. |
| "`count()` stops after one match." | `count()` counts everything and does not promise stopping after one match. |
| "`findAny` is faster than `findFirst` in every case." | No universal speed guarantee; depends on workload. |
| "Parallel streams run the predicate only the bare minimum times." | Tasks may evaluate additional elements before stopping. |
| "A callback in `anyMatch` always runs once per element." | Short-circuiting skips elements; parallelism gives no call-count guarantee. |
| "Side effects in `peek` will audit all elements." | Short-circuiting/laziness can skip them. |
| "A `Stream` can be reused after a terminal operation." | Streams are single-use; create a new pipeline. |
| "`Optional.empty()` is the same as a database timeout." | Missing data and query failure are distinct outcomes. |
| "`Optional.get()` safely handles absence." | It throws `NoSuchElementException` when empty. |
| "`orElse(expensive())` runs fallback only if empty." | `orElse` evaluates its argument eagerly; use `orElseGet`. |
| "`findFirst` can return an Optional containing null." | Optional cannot hold null; selecting null can throw NPE. |
| "`filter(Objects::nonNull)` is always right." | Dropping nulls may hide corrupted data. |
| "`List.copyOf` deep-copies every object." | It does not deep-copy mutable elements. |
| "An immutable List is an atomic snapshot of a mutating source." | Requires proper lock/transaction/publishing. |
| "`Set.contains` is always O(1)." | Depends on data structure, hashing, and collisions. |
| "`Map.containsValue` is as fast as `containsKey`." | Value lookup typically scans entries. |
| "Using `parallelStream` is always faster." | Overhead, contention, and ordering can slow it down. |
| "Lazy streams cannot run forever." | A terminal operation can diverge if no witness or bound exists. |
| "Successful `anyMatch` proves all elements are valid." | It only proves **at least one** element matched. |
| "`Files.lines().anyMatch()` automatically closes the file." | Must use try-with-resources. |
| "FP forbids loops to compute booleans." | Unescaped local mutation can preserve a pure API. |

### 28.1. A Query Review Procedure

Ask the code author to answer:

> **Should the output be a boolean or an element? What does an empty set mean? Is the source ordered? Can the predicate throw or cause side effects? Do we need a full pass for auditing or collecting all errors?**

Answering those five questions clearly uncovers most `findAny`/`findFirst` and `anyMatch`/`allMatch`/`noneMatch` bugs before production.

## 29. Practice Exercises with Solutions

The exercises below use Java 17. For short snippets, assume `java.util.*`, `java.util.stream.*`, and `java.util.function.*` are imported as needed. Snippets marked **DOES NOT COMPILE** or **DO NOT RUN** are for analysis only, not to be pasted verbatim into an executable program.

### Exercise 1 — Existence of an Even Number

Given `List.of(1,3,4,7)`. Write the query "is there an even number?" without allocating a new list.

**Solution:**

~~~java
boolean found = List.of(1, 3, 4, 7).stream()
    .anyMatch(n -> n % 2 == 0);
// true
~~~

`anyMatch` needs only one matching element. It can stop at 4 during sequential traversal.

### Exercise 2 — All Positive Numbers

Given `[1,2,0,4]`, what does `allMatch(n -> n > 0)` return?

**Solution:** `false` because `0` is a counterexample to "all numbers positive."

### Exercise 3 — No Negative Numbers

Given `[-1,3,4]`, what does `noneMatch(n -> n < 0)` return?

**Solution:** `false` because `-1` exists and satisfies `n<0`.

### Exercise 4 — Vacuous Truth I

What does `List.<Integer>of().stream().allMatch(n -> n > 100)` return?

**Solution:** `true` because there is no counterexample on an empty set. That **does not prove** there is a number greater than 100.

### Exercise 5 — Vacuous Truth II

What does `List.<Integer>of().stream().noneMatch(n -> n > 100)` return?

**Solution:** `true` because no element satisfies `n>100`.

### Exercise 6 — Vacuous Truth III

What does `List.<Integer>of().stream().anyMatch(n -> n > 100)` return?

**Solution:** `false` because no element exists as a witness.

### Exercise 7 — Is an Empty Course Ready for Release?

An empty course gives `allReviewed=true`, `noneBlocked=true`. Can it be released if policy requires at least one lesson?

**Solution:** No. You must write:

~~~java
boolean ready = !lessons.isEmpty()
    && lessons.stream().allMatch(Lesson::reviewed)
    && lessons.stream().noneMatch(Lesson::blocked);
~~~

`allMatch(empty)` is logically true, while **nonempty** is a separate business requirement.

### Exercise 8 — Element Needed or Boolean?

The user only asks "is any lesson blocked?" Should you use `.filter(blocked).findFirst()` or `.anyMatch(blocked)`?

**Solution:** `anyMatch(Lesson::blocked)` is clearer, because the output only needs a boolean. Use `findFirst` if you also need the first blocked lesson itself to display.

### Exercise 9 — Find the First Unreviewed Lesson

An ordered list has `L01` reviewed, `L02` unreviewed, `L03` unreviewed. Write the query.

**Solution:**

~~~java
Optional<Lesson> first = lessons.stream()
    .filter(l -> !l.reviewed())
    .findFirst();
// contains L02 by encounter order.
~~~

### Exercise 10 — Can `findAny` Return L03?

If both `L02` and `L03` are unreviewed, calling:

~~~java
lessons.parallelStream()
    .filter(l -> !l.reviewed())
    .findAny();
~~~

**Solution:** Yes. `findAny` does not promise returning the first element, so tests must never assume `L02` is always returned.

### Exercise 11 — `findFirst` on a Set

Must `Set.of("B","A","C").stream().findFirst()` return `"B"`?

**Solution:** No. `Set.of` does not guarantee list-like encounter order. If you need `"A"` alphabetically, use `.min(String::compareTo)` or `.sorted().findFirst()`.

### Exercise 12 — `findFirst` and `min`

What two results does `List.of(50,20,30)` give?

~~~java
values.stream().findFirst();
values.stream().min(Integer::compareTo);
~~~

**Solution:** `Optional[50]` and `Optional[20]`. Positional first differs from comparator minimum.

### Exercise 13 — `findFirst` Requires Filtering First

What does `List.of(3,4,6).stream().filter(n -> n%2==0).findFirst()` return?

**Solution:** `Optional[4]`. You cannot call `findFirst(predicate)` directly on a Java 17 Stream.

### Exercise 14 — `limit` Before and After `filter`

Given `[1,3,4,6]`:

~~~java
boolean a = values.stream()
    .limit(2).anyMatch(n -> n % 2 == 0);
boolean b = values.stream()
    .filter(n -> n % 2 == 0)
    .limit(2).anyMatch(n -> n == 4);
~~~

**Solution:** `a=false`, `b=true`. `limit(2)` before filtering takes `[1,3]`; after filtering takes `[4,6]`.

### Exercise 15 — Negation of Existence

Write `noneMatch(p)` as the negation of `anyMatch(p)`.

**Solution:**

~~~java
boolean none = !values.stream().anyMatch(p);
~~~

With finite data, pure predicate, and the same snapshot, both expressions are boolean-equivalent. On an empty set, both return true.

### Exercise 16 — Negation of Universal Quantification

Which expression using `anyMatch` equals `allMatch(p)`?

**Solution:**

~~~java
boolean all = !values.stream().anyMatch(p.negate());
~~~

De Morgan logical equivalence: there does not exist an element **failing** p.

### Exercise 17 — First Error or All Errors?

A form has three invalid fields. Why is `.filter(invalid).findFirst()` insufficient to display all three errors?

**Solution:** `findFirst` returns only **one** matching element and can short-circuit. Use `.filter(invalid).toList()` or typed validation accumulation when all errors are needed.

### Exercise 18 — `filter().count()>0`

Rewrite:

~~~java
boolean hasError = rows.stream()
    .filter(Row::invalid)
    .count() > 0;
~~~

**Solution:**

~~~java
boolean hasError = rows.stream()
    .anyMatch(Row::invalid);
~~~

Both express existence on a stable snapshot, but `anyMatch` short-circuits and clearly communicates intent.

### Exercise 19 — `allMatch` Differs from `anyMatch`

Given predicate results `[true,false]`, what do `anyMatch`, `allMatch`, and `noneMatch` return?

**Solution:** `true`, `false`, `false` respectively. One element matches, not all of them, and not none of them.

### Exercise 20 — `noneMatch` with a Negated Predicate

Does `noneMatch(l -> !l.blocked())` mean no lesson is blocked?

**Solution:** No. It means **no lesson is unblocked**; equivalent to `allMatch(Lesson::blocked)` over the same finite domain, including empty sets.

### Exercise 21 — `Predicate.and`

A lesson qualifies for review when `!reviewed && !blocked`. Write a named predicate.

**Solution:**

~~~java
Predicate<Lesson> unreviewed = l -> !l.reviewed();
Predicate<Lesson> notBlocked = l -> !l.blocked();
Predicate<Lesson> candidate =
    unreviewed.and(notBlocked);
~~~

`Predicate.and` evaluates both conditions on the **same `Lesson`**, using short-circuit AND.

### Exercise 22 — `Optional.empty`

If `findFirst` finds nothing, should you call `.get()`?

**Solution:** No. `.get()` throws `NoSuchElementException` when empty. Use `.map`, `.ifPresent`, `.orElse`, `.orElseGet`, or `.orElseThrow` when the contract strictly requires a value.

### Exercise 23 — `orElse` and `orElseGet`

Does `optional.orElse(expensiveFallback())` call `expensiveFallback()` when the Optional has a value?

**Solution:** Yes, because Java evaluates the argument of `orElse` before invoking the method. Use `optional.orElseGet(() -> expensiveFallback())` to compute the fallback **only when empty**.

### Exercise 24 — Null in a Stream

A `List` has `null` as its first element; does `.stream().findFirst()` return `Optional.ofNullable(null)`?

**Solution:** No. When `findFirst` picks null, it can throw `NullPointerException`. If policy allows skipping nulls, use `.filter(Objects::nonNull).findFirst()`; if null is invalid data, return a validation error.

### Exercise 25 — Single-Use Stream

~~~java
Stream<Integer> s = List.of(1,2,3).stream();
boolean a = s.anyMatch(n -> n > 1);
boolean b = s.allMatch(n -> n > 0);
~~~

**Solution:** Invalid Stream lifecycle: the first terminal operation consumes `s`; Java may throw `IllegalStateException` on reuse. Create a **new stream from the List** for the second check.

### Exercise 26 — Nested Query

Write "does at least one chapter contain a blocked lesson?" given `List<Chapter>` and `Chapter.lessons()`.

**Solution:**

~~~java
boolean found = chapters.stream()
    .anyMatch(c -> c.lessons().stream()
        .anyMatch(Lesson::blocked));
~~~

Both outer and inner levels express **existence**.

### Exercise 27 — Every Chapter Has Lessons

If a `Chapter` is empty, can `chapters.stream().allMatch(c -> c.lessons().stream().allMatch(Lesson::reviewed))` still return true?

**Solution:** Yes. The inner `allMatch` on an empty list returns true. If every chapter must have at least one lesson, add `!c.lessons().isEmpty()` to the outer predicate.

### Exercise 28 — `Set.contains` or Stream?

You want to check if ID `"L09"` is in `Set<String> ids`. Which API should you pick?

**Solution:** `ids.contains("L09")` directly. A hash-set lookup usually has expected cost near \(O(1)\) with good hashing; stream scanning is typically \(O(n)\). Account for the cost of building the set/index if used only once.

### Exercise 29 — `Map.containsKey` Differs from `containsValue`

What do `Map.of("A",10,"B",20).containsKey("A")` and `.containsValue(20)` return?

**Solution:** Both return `true`, but check **two different domains**: keys and values. In `HashMap`, key lookup is hash-indexed, while value lookup typically scans entries.

### Exercise 30 — Does `HashSet` Guarantee First Order?

If the source is `HashSet<Lesson>`, is an API for "first lesson in the course" reliable using `findFirst`?

**Solution:** No. `HashSet` does not guarantee encounter order matching course sequence. Keep an ordered `List` or provide an explicit comparator/order key.

### Exercise 31 — Concurrent Data Can Change Between Queries

Another thread appends to a mutable list between two `.stream()` calls. Are `allMatch` and `noneMatch` guaranteed to inspect the same snapshot?

**Solution:** No. Create an immutable snapshot from a consistent source using locks, transactions, or safe publication. Calling `List.copyOf` on a concurrently mutated source does not automatically guarantee an atomic snapshot.

### Exercise 32 — Side Effects in a Predicate

Why shouldn't `audit(lesson)` be placed inside `anyMatch` when **every** lesson must be audited?

**Solution:** `anyMatch` can stop at the first matching element; many lessons go unevaluated, and in parallel streams callback counts cannot be relied upon. Auditing belongs in an effectful procedure with its own contract.

### Exercise 33 — Infinite Stream

Does `Stream.generate(() -> 1).allMatch(n -> n == 1)` terminate without a bound?

**Solution:** There is no counterexample in an infinite stream of 1s, so the algorithm cannot prove all match in finitely many steps; this terminal operation **does not terminate on its own**. Use `.limit(n)` or an appropriate bound if checking a prefix suffices.

### Exercise 34 — File Query Must Close Resource

`Files.lines(path).anyMatch(line -> line.contains("ERROR"))` short-circuits. Does that remove the need for `close()`?

**Solution:** No. File-backed streams still require closing; use `try (Stream<String> lines = Files.lines(path)) { ... }` to manage resources even when short-circuiting.

### Exercise 35 — Sample Course Report

`CourseQueryDemo.sample()` contains:

~~~text
L01: reviewed=true,  blocked=false
L02: reviewed=false, blocked=false
L03: reviewed=true,  blocked=true
~~~

What do `allReviewed`, `hasAnyBlocked`, `noneBlocked`, `firstUnreviewed`, and `readyForRelease` return?

**Solution:**

~~~text
allReviewed       = false
hasAnyBlocked     = true
noneBlocked       = false
firstUnreviewed   = Optional[L02]
readyForRelease   = false
~~~

### Exercise 36 — Reviewed Yet Blocked

A course has one lesson with `reviewed=true, blocked=true`. Is `allReviewed=true`? Is it ready?

**Solution:** `allReviewed=true` because all lessons are reviewed; `noneBlocked=false`; hence `readyForRelease=false`. The two flags describe **two independent dimensions**.

### Exercise 37 — Single Pass or Multiple Streams?

A report needs `anyBlocked`, `allReviewed`, and `firstProblemId` over one million lessons. Must we always use three streams?

**Solution:** Not mandatory. You can use **one loop with local accumulators** to compute all three and preserve `firstProblemId` order. However, measure cost, because individual Stream queries may short-circuit very early, whereas a combined pass may scan every element.

### Exercise 38 — Quantifier Equivalence via De Morgan

Given pure, non-throwing `p` and a finite source, justify:

~~~text
noneMatch(p) == allMatch(not p)
~~~

**Solution:** `noneMatch(p)` means **no element exists** satisfying p; that means **every** element fails p. On an empty set both sides evaluate to true.

### Exercise 39 — Checking "First" in a Priority-Ordered Query

Candidates `[A(priority=2),B(priority=1),C(priority=1)]`. To pick lowest priority number, breaking ties by lowest ID, should you use `findFirst` directly or a comparator?

**Solution:** Use `.min(Comparator.comparingInt(Candidate::priority).thenComparing(Candidate::id))`, yielding B. Direct `findFirst` picks A simply because it sits first in position, not because it has the best priority.

### Exercise 40 — Designing a Clear and Pure Query API

An existing method iterates a lesson list, logs inside the predicate, calls the DB inside `filter`, uses `findAny`, and returns null if none match. Propose an improved design.

**Suggested solution:**

1. In the **imperative shell**, fetch data via transaction/snapshot and check access permissions.
2. Construct an immutable `Course`, validating `Lesson`/topics at the boundary.
3. In the **functional core**, use `findFirst` when curriculum order matters or `findAny` if any match suffices; return `Optional<Lesson>`.
4. Use `anyMatch`, `allMatch`, and `noneMatch` for booleans, checking non-emptiness separately.
5. Keep logging/audit I/O out of callbacks; avoid per-element DB calls wherever possible.
6. Use `Result<Optional<T>,QueryError>` or a distinct outcome if "not found" must be distinguished from query failures.
7. Test empty sets, multiple matches, ordering, invalid/null inputs, concurrency, and resource lifecycles.

Good design is not about writing the fewest lines, but answering **the right question with the right type, right semantics, and right effect boundaries**.

## 30. From Imperative Loops to Declarative Queries

When reading legacy code, before replacing a loop with a Stream, identify **what the result variable actually represents**.

### 30.1. A `found` Flag Is Often Existence

~~~java
boolean found = false;
for (Lesson lesson : lessons) {
    if (lesson.blocked()) {
        found = true;
        break;
    }
}
~~~

Declarative version:

~~~java
boolean found = lessons.stream()
    .anyMatch(Lesson::blocked);
~~~

The key point is that the **meaning** of `found` is expressed directly by `anyMatch`. Not every `for` loop needs replacing—only replace when the new pipeline preserves exact semantics and improves clarity.

### 30.2. An `allValid` Flag Is Often Universal Quantification

~~~java
boolean allValid = true;
for (Lesson lesson : lessons) {
    if (!lesson.reviewed()) {
        allValid = false;
        break;
    }
}
~~~

Replace with:

~~~java
boolean allValid = lessons.stream()
    .allMatch(Lesson::reviewed);
~~~

**Important observation:** `allValid` starts as `true`. Thus when `lessons` is empty, it stays `true`, matching `allMatch` on an empty stream. If old logic initialized `false` and flipped only when an item existed, it may have **folded in a nonempty requirement**; keep that condition explicit.

### 30.3. Seeing No Violating Element Is `noneMatch`

~~~java
boolean noBlocked = true;
for (Lesson lesson : lessons) {
    if (lesson.blocked()) {
        noBlocked = false;
        break;
    }
}
~~~

Replace with:

~~~java
boolean noBlocked = lessons.stream()
    .noneMatch(Lesson::blocked);
~~~

### 30.4. Finding the First Object Is `filter + findFirst`

~~~java
Lesson first = null;
for (Lesson lesson : lessons) {
    if (!lesson.reviewed()) {
        first = lesson;
        break;
    }
}
~~~

Replace with:

~~~java
Optional<Lesson> first = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .findFirst();
~~~

The new API represents **absence** explicitly via `Optional`; callers do not rely on null. However, if the source can legitimately contain null, agree on the null policy before refactoring instead of silently changing the contract.

### 30.5. When the Loop Also Persists Data

~~~java
for (Lesson lesson : lessons) {
    database.save(lesson);
    audit(lesson);
}
~~~

This is an **effectful operation** with ordering and transaction obligations, not an existence query. Do not convert it into:

~~~java
// WRONG intent, can stop early:
// lessons.stream().anyMatch(lesson -> {
//     database.save(lesson);
//     audit(lesson);
//     return true;
// });
~~~

`anyMatch` would be permitted to stop upon receiving its first true. If all records must be persisted, build a dedicated I/O task with error handling and commit semantics; let the core produce a **list of changes to persist** when appropriate.

### 30.6. Laws to Verify After Refactoring

For finite sources not mutated during traversal, with no unexpected nulls and pure predicates:

~~~text
Loop "found" with break on p
     == stream.anyMatch(p)

Loop "allValid" initially true,
break on !p
     == stream.allMatch(p)

Loop "none" initially true,
break on p
     == stream.noneMatch(p)

Loop "first" with break on p
     == stream.filter(p).findFirst()
        (when no matching element is null)
~~~

**Do not apply these equivalences mechanically** if the original loop involves logging, mutation, error recovery, implicit priority order, or an obligation to evaluate **every** element. Those semantic differences require explicit review.

## 31. Review Checklist for Lookup and Collection Quantifiers

### 31.1. Choosing the Right API

1. **Does the output need an element or only a boolean?**
2. **If an element is needed, must it be the first in encounter order?**
3. **If only existence is needed, did you prefer `anyMatch(p)`?**
4. **If all elements must satisfy the condition, did you use `allMatch(p)`?**
5. **If no element may match a forbidden condition, did you use `noneMatch(p)`?**
6. **If all failing elements are needed, did you use `filter(...).toList()` instead of short-circuiting?**
7. **If checking equality membership only, did you consider `contains`/an index?**
8. **If looking up a Map key, did you use `containsKey` instead of scanning entries?**
9. **Are `findFirst` and comparator-based `min`/`max` kept distinct?**
10. **Are you relying on `findAny` as if it were deterministic?**

### 31.2. Logic and Empty Sets

11. **Did you verify `anyMatch(empty)==false`?**
12. **Did you verify `allMatch(empty)==true`?**
13. **Did you verify `noneMatch(empty)==true`?**
14. **Does the business domain require a separate non-empty check?**
15. **Is it clear that `allMatch(p)` equals `!anyMatch(!p)` on the same snapshot?**
16. **Have you avoided double negation traps like `noneMatch(!p)`?**
17. **Have you distinguished "every filtered element" from "every source element"?**
18. **Have you tested single-element sets and sets mixing true/false?**
19. **Have you tested the divergence between `anyMatch` and `allMatch` when one element fails?**
20. **Are `hasItems`, `allValid`, and `noneBlocked` separated in reports?**

### 31.3. Ordering, Streams, and Data

21. **Does the source have a defined encounter order?**
22. **Did you test ordered `findFirst` behavior on a `List`?**
23. **Did you avoid asserting a fixed ID from parallel `findAny`?**
24. **Are semantics specified if the source is an unordered `Set`/`Map`?**
25. **Do you create a new stream after each terminal operation?**
26. **Do you keep in mind that `filter` and `map` are intermediate/lazy?**
27. **Do you use short-circuiting to avoid wasted work without assuming exact callback counts?**
28. **If a source may be infinite, is there a termination guarantee or prefix limit?**
29. **If data may mutate concurrently, is there a proper snapshot, transaction, or lock?**
30. **If keys/indexes rely on hashing, is equality stable over time?**

### 31.4. Errors, Side Effects, and Resources

31. **Can the predicate encounter null, parse failures, overflow, or other exceptions?**
32. **Do you distinguish `Optional.empty()` from I/O errors?**
33. **Did you avoid unconditional `.get()` on `Optional`?**
34. **Did you use `orElseGet` when the fallback is expensive and should run only when empty?**
35. **Did you avoid putting required audits/DB writes inside `peek` or `*Match`?**
36. **Are callbacks kept non-interfering and stateless when running in parallel?**
37. **Are file/socket-backed streams closed with try-with-resources despite short-circuiting?**
38. **Did you measure single-pass vs. multi-pass and parallel overhead before optimizing?**
39. **Did you test properties/laws over finite data and empty cases?**
40. **Is there a clear contract covering return values, order, errors, snapshots, and effect boundaries?**

A good checklist leads to **tests, invariants, or counterexamples**. Saying "we used Streams" is never proof that the problem was solved correctly.

## 32. Summary: Ask the Right Question, Choose the Right Quantifier

We have three logical queries and two element-lookup operations:

~~~text
                Collection<T>
                     |
        +------------+-------------+
        |            |             |
    FIND ELEMENT   EXISTS      ALL / NONE
        |            |             |
   filter(p)     anyMatch(p)    allMatch(p)
        |            |         noneMatch(p)
   findFirst()     boolean        boolean
   findAny()
        |
    Optional<T>
~~~

Logically:

\[
\begin{aligned}
anyMatch(p) &\equiv \exists x:\ p(x),\\
allMatch(p) &\equiv \forall x:\ p(x),\\
noneMatch(p) &\equiv \neg\exists x:\ p(x).
\end{aligned}
\]

On an empty source:

~~~text
anyMatch -> false
allMatch -> true
noneMatch -> true
findFirst/findAny -> Optional.empty()
~~~

**Vacuous truth is mathematically intentional**, not a Java bug. When business logic requires at least one element, add `!collection.isEmpty()` explicitly. When you need an element in order, use `findFirst` on a source with encounter order; when **any** matching element suffices, `findAny` can fit. If only a boolean is needed, prefer the three `*Match` operations over fetching an `Optional` just to check presence.

Terminal operations **can short-circuit**, which fits existence checks and finding counterexamples, **but do not guarantee every callback executes**. Keep **predicates pure**, keep required audits/I/O out of Streams, and never use predicate call counts as business metrics. For external data, watch out for nulls, exceptions, single-use streams, and file/network resource lifecycles. Under concurrency, rely on a **consistent snapshot** rather than accidental safety while traversing mutable collections.

The `CourseQueryDemo` case study shows how to translate requirements into well-typed functions:

~~~java
Optional<Lesson> first = firstUnreviewed(course);
boolean anyBlocked = hasAnyBlocked(course);
boolean allReviewed = allReviewed(course);
boolean noBlocked = noneBlocked(course);
boolean ready = readyForRelease(course);
~~~

Here, **`ready` is true only when lessons exist, all are reviewed, and none are blocked**. Every question operates over an immutable `Course`, making reasoning straightforward and tests reproducible.

**Functional Programming Practice Principle:** express intent through **appropriate return types and quantifiers** — `Optional<T>` for potentially absent elements, `boolean` for exists/all/none questions; keep conditions **pure, data stable, empty-set logic explicit, ordering defined when needed**, and move side effects into dedicated managed boundaries. Doing so makes collection queries readable, logically sound, testable, and amenable to evidence-based optimization.
