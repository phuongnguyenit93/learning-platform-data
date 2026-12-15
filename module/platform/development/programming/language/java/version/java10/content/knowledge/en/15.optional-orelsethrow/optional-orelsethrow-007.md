# Combining Stream Search Results with a Mandatory-Value Step

## 1. Lesson Objectives

When using the **Java Stream API** to search for an element matching a condition, `findFirst()` or `findAny()` typically returns an **`Optional<T>`**, not a `T` directly. That is how Java models the possibility that **no result may be found**. However, there are points in a program where business logic **strictly requires a value**: an account, configuration, record, or resource must be found before processing can continue.

Since **Java 10**, the no-parameter `Optional.orElseThrow()` is a concise, clear way to state **"if the Optional has a value, retrieve it; otherwise, throw `NoSuchElementException`"**. The `orElseThrow(exceptionSupplier)` overload has also existed since Java 8 to throw an exception carrying business meaning.

Core pattern:

~~~java
T required = source.stream()
        .filter(item -> matches(item))
        .findFirst()
        .orElseThrow();
~~~

Or, when a custom message and exception type are needed:

~~~java
T required = source.stream()
        .filter(item -> matches(item))
        .findFirst()
        .orElseThrow(() -> new IllegalStateException("Required value not found"));
~~~

The two snippets above are **syntax templates** with `T`, `source`, and `matches` representing concrete types, data, and predicates; a full runnable program appears later.

After this lesson, you can:

- Build `filter -> findFirst/findAny -> Optional -> orElseThrow` pipelines accurately.
- Distinguish an **empty Stream**, **no elements passing the filter**, and a **`null` element**.
- Understand that `findFirst` preserves encounter order when the source is ordered, while `findAny` may select any matching element.
- Know when to use the default `orElseThrow()` versus `orElseThrow(Supplier<? extends X>)` with a domain exception.
- Understand **lazy** supplier evaluation, short-circuiting, and checked exceptions.
- Avoid assuming "getting the first element" means "guaranteed unique," or "filtering finished" means all errors were handled.
- Write and run Java 17+ programs with deterministic results covering found, not found, null, and parallel search cases.

The scope covers mechanisms **still applicable in Java today**. Version history is mentioned only to distinguish Java 10 features from features that existed beforehand.

## 2. Participating APIs and Version Milestones

| API | Role | Introduced |
| --- | --- | --- |
| `Stream.filter(Predicate)` | Retains elements matching a condition. | Java 8 |
| `Stream.map(Function)` | Transforms elements before searching or transforms the value after searching. | Java 8 |
| `Stream.findFirst()` | Selects the first element in encounter order if any, returning `Optional<T>`. | Java 8 |
| `Stream.findAny()` | Selects any matching element, returning `Optional<T>`; intentionally permits non-deterministic element choice. | Java 8 |
| `Optional.orElseThrow()` | Retrieves the value or throws `NoSuchElementException`. | **Java 10** |
| `Optional.orElseThrow(Supplier<? extends X>)` | Retrieves the value or invokes the supplier to create and throw exception `X`. | Java 8 |
| `Optional.get()` | Retrieves the value or throws `NoSuchElementException`; still exists, though `orElseThrow()` expresses intent more clearly. | Java 8 |
| `Optional.orElse(value)` | Returns the present value or a fallback value. | Java 8 |
| `Optional.orElseGet(supplier)` | Creates the fallback value only when the Optional is empty. | Java 8 |
| `Optional.isEmpty()` | Checks whether no value is present. | Java 11 |
| `OptionalInt.orElseThrow()` and primitive Optional equivalents | Retrieves the primitive or throws if absent. | Java 10 |

**The central Java 10 feature here is the no-argument `Optional.orElseThrow()` overload.** Do not mistakenly list `findFirst` or `orElseThrow(supplier)` as features first introduced in Java 10. Both remain important components in working with the Java 10 API.

## 3. Understanding Data Flow from Stream to Mandatory Value

A typical pipeline can be visualized as:

~~~text
Collection / data source
          |
          v
        stream()
          |
          v
       filter(...)   <-- Excludes items not matching the condition
          |
          v
       findFirst()   <-- Terminal, selects one item or none
          |
          v
  Optional<T> present / empty
          |
          v
     orElseThrow()
       /       \
      /         \
  Present       Empty
    |             |
 Returns T    NoSuchElementException
~~~

If using `orElseThrow(() -> new DomainException(...))`, the empty branch throws the application-chosen exception instead of the default `NoSuchElementException`.

Check conditions:

- **Source has at least one element matching the filter**: `findFirst()`/`findAny()` can return an Optional containing the selected element (assuming the selected element is non-`null`); `orElseThrow` returns that element.
- **Source is empty or no element matches the condition**: `findFirst()`/`findAny()` returns `Optional.empty()`; `orElseThrow()` throws `NoSuchElementException`.
- **Selected element is `null`**: per Javadoc, `findFirst` or `findAny` **throws `NullPointerException` right at the search step**, without creating an Optional containing null for `orElseThrow` to handle.
- **Predicate/mapper itself throws an exception**: that exception originates inside the pipeline and is not turned into "not found" by `orElseThrow`.

**Crucially:** `orElseThrow()` inspects **the Optional produced after searching**. It does not replace input validation, does not automatically fix `null` data, and does not catch prior errors.

## 4. `findFirst()`: Taking the First Element in Encounter Order

For an ordered `List`, `stream()` normally preserves the list's **encounter order**. When multiple candidates exist, `findFirst()` selects the first candidate in that order.

~~~java
var names = java.util.List.of("An", "Binh", "Chi", "Binh");

var first = names.stream()
        .filter(name -> name.startsWith("B"))
        .findFirst()
        .orElseThrow();

System.out.println(first); // Binh
~~~

Analysis:

1. The source `List` has encounter order.
2. `filter` retains both occurrences of `"Binh"`.
3. `findFirst` selects the first occurrence, returning an `Optional<String>` containing `"Binh"`.
4. `orElseThrow()` extracts that String.

Case with no result:

~~~java
// Code intentionally triggering an exception at orElseThrow():
var required = names.stream()
        .filter(name -> name.equals("Duy"))
        .findFirst()
        .orElseThrow(); // NoSuchElementException
~~~

**"Not found" is not `null`.** The result of `findFirst` is a valid `Optional.empty()`; only when the caller asserts "a value must exist" does `orElseThrow` convert the empty state into an exception.

### 4.1. `findFirst` Does Not Automatically Find the "Best" Value

"First" means **first in source order**, not highest score or most recent timestamp, unless you have already defined/sorted the source by that criterion.

Example finding the account with the highest score:

~~~java
record Candidate(String name, int score) {}

var candidates = java.util.List.of(
        new Candidate("A", 70),
        new Candidate("B", 95),
        new Candidate("C", 80)
);

var best = candidates.stream()
        .max(java.util.Comparator.comparingInt(Candidate::score))
        .orElseThrow();

System.out.println(best.name()); // B
~~~

`Stream.max(comparator)` also returns an `Optional`; therefore `orElseThrow` fits just as well. If the goal is the maximum value, `max` expresses intent more clearly than sorting all elements and calling `findFirst`.

### 4.2. `findFirst` When the Source Has No Encounter Order

For example, obtaining a Stream from a `HashSet` (which promises no encounter order), `findFirst` **has no basis to promise a fixed "first element"**. The Javadoc allows selecting any element if the Stream has no encounter order.

If order matters to business logic, use an ordered source, or establish an explicit order with `sorted(comparator)` before calling `findFirst()`. Never write tests relying on the accidental iteration order of a `HashSet`.

### 4.3. `parallelStream().findFirst()` Still Upholds the Order Contract

~~~java
var first = java.util.List.of("A", "B", "C")
        .parallelStream()
        .findFirst()
        .orElseThrow();

System.out.println(first); // A
~~~

Even though processing steps execute in parallel, the List source has encounter order, so `findFirst` must still find the first element in order. However, preserving order can make searching a parallel stream more expensive. **Parallel does not automatically mean faster.**

## 5. `findAny()`: Preferring Any Matching Element Without Requiring "First"

`findAny()` is also a terminal operation returning `Optional<T>`, but **intentionally makes no guarantee about which element is chosen**. It allows the implementation to optimize finding a result during parallel processing.

~~~java
var accounts = java.util.List.of("A", "B", "C");

var found = accounts.parallelStream()
        .filter(name -> name.equals("B"))
        .findAny()
        .orElseThrow();

System.out.println(found); // B
~~~

The output `B` is deterministic in this example because **there is only one candidate**. Conversely, if the condition allows all three elements:

~~~java
var any = accounts.parallelStream()
        .filter(name -> !name.isBlank())
        .findAny()
        .orElseThrow();
~~~

`any` could be `"A"`, `"B"`, or `"C"`. **Do not** write tests requiring `"A"` to be selected; even if a sequential run happens to yield `"A"`, `findAny` promises no fixed pick.

| Goal | Consider Using |
| --- | --- |
| Get the first record in a business-ordered list | `findFirst()` |
| Need just one matching record; any candidate is fine | `findAny()` |
| Pick the record with the maximum score/value | `max(comparator)` |
| Pick the record with the minimum value | `min(comparator)` |
| Only ask whether a candidate exists | `anyMatch(predicate)` |
| Must have **exactly one** result, never multiple | Dedicated uniqueness check, not just `findFirst()` |

For parallel streams, `findAny` can relax ordering constraints, though there is no guarantee it is faster across all datasets or JDKs.

## 6. `Optional<T>` Is a Search Outcome State, Not a `null` Value

`Optional<T>` is a container that may hold **a non-`null` value** or hold no value.

~~~java
var present = java.util.Optional.of("Java");
var empty = java.util.Optional.<String>empty();

System.out.println(present.isPresent()); // true
System.out.println(empty.isEmpty());      // true, Java 11+
~~~

With Streams, you do not need to manually construct an Optional beforehand:

~~~java
java.util.Optional<String> maybe = java.util.List.of("An", "Binh")
        .stream()
        .filter(name -> name.startsWith("B"))
        .findFirst();
~~~

At this point, the caller has **the freedom to decide**:

- Keep `Optional<String>` so a higher layer handles absence.
- Choose a meaningful fallback value.
- Throw an exception because business logic cannot proceed.
- Run an action when a result exists without necessarily extracting the value.

**Do not set an Optional variable itself to `null`.** Per Javadoc, Optional is designed primarily as a **method return type** when a method may have no result. If a method returns `Optional`, return `Optional.empty()` when not found—never `null`.

## 7. The Two `orElseThrow` Overloads and When to Use Each

### 7.1. `orElseThrow()`: No Value Is a Generic Error

~~~java
var selected = java.util.List.of("A", "B")
        .stream()
        .filter("B"::equals)
        .findFirst()
        .orElseThrow();

System.out.println(selected); // B
~~~

If Optional is empty, `orElseThrow()` throws **`NoSuchElementException`**. This is the **no-argument method added in Java 10**; it remains recommended over `Optional.get()` when you want to express "required to exist" intent.

Comparison:

~~~java
optional.get();         // still works, empty -> NoSuchElementException
optional.orElseThrow(); // Java 10+, empty -> NoSuchElementException
~~~

Here `optional` is a hypothetical Optional variable. The two calls behave nearly identically in result, but the name `orElseThrow` makes the error branch clearer.

### 7.2. `orElseThrow(exceptionSupplier)`: Error with Business Context

Example requiring an active account:

~~~java
var account = accounts.stream()
        .filter(a -> a.id() == requestedId && a.active())
        .findFirst()
        .orElseThrow(() -> new java.util.NoSuchElementException(
                "Active account " + requestedId + " not found"));
~~~

In this illustrative snippet, `accounts`, `requestedId`, and type `Account` must have appropriate definitions. When missing, the exception carries a specific diagnostic message. The `Supplier` overload **has existed since Java 8**; it was not introduced in Java 10.

Options according to **application contract**:

| Situation Type | Reference Form | Meaning |
| --- | --- | --- |
| Missing required element, no extra description needed | `.orElseThrow()` | Default `NoSuchElementException` |
| Record not found for a specific ID | `.orElseThrow(() -> new NoSuchElementException("id=" + id))` | Has context |
| System invariant violated (already certain config must exist) | `.orElseThrow(() -> new IllegalStateException("Missing required config"))` | Signals unexpected system state |
| API specifies a dedicated domain exception | `.orElseThrow(() -> new AccountNotFoundException(id))` | Clear domain boundary, when that exception class exists |
| Not found is a normal outcome | **Do not rush to use** `orElseThrow` | Keep Optional or use a sensible fallback |

There is no single right exception for every application. **"Not found"** might be an error or a valid state; choose based on the feature's contract.

### 7.3. The Supplier Is Called **Lazily** Only When Optional Is Empty

~~~java
var value = java.util.Optional.of("A")
        .orElseThrow(() -> {
            System.out.println("supplier called");
            return new IllegalStateException("absent");
        });

// Returns "A"; does not print "supplier called".
~~~

If Optional has a value, the supplier **is not invoked**. This both avoids creating unnecessary exceptions and lets exception content be built only when data is truly missing.

If Optional is empty:

~~~java
// Throws IllegalStateException("absent") and prints "supplier called" beforehand.
java.util.Optional.<String>empty()
        .orElseThrow(() -> {
            System.out.println("supplier called");
            return new IllegalStateException("absent");
        });
~~~

**Warning on null suppliers:** if Optional is empty and the supplier is `null` or returns `null`, `orElseThrow(supplier)` throws `NullPointerException`. Do not try using `() -> null` to mean "do not throw."

### 7.4. Checked Exceptions Are Also Supported

General signature:

~~~java
public <X extends Throwable> T orElseThrow(
        Supplier<? extends X> exceptionSupplier) throws X
~~~

Example in a method declaring `throws IOException`:

~~~java
static String requireLine(java.util.List<String> lines)
        throws java.io.IOException {

    return lines.stream()
            .findFirst()
            .orElseThrow(() -> new java.io.IOException("Input has no lines"));
}
~~~

`IOException` is a **checked exception**; the compiler requires you to handle or declare it. This is a capability of the supplier overload; no-argument `orElseThrow()` throws unchecked `NoSuchElementException`.

Do not overuse checked exceptions when the contract does not require them; the example above illustrates **exception type `X` being inferred from the supplier**.

## 8. Combining `filter`, `map`, and the Mandatory-Value Step

There are several ways to combine them, each with distinct semantics.

### 8.1. Filter Objects, Pick One Object, Then Require a Value

~~~java
var selected = accounts.stream()
        .filter(a -> a.id() == requestedId)
        .findFirst()
        .orElseThrow(() -> new java.util.NoSuchElementException(
                "Account " + requestedId + " not found"));
~~~

The pipeline returns **`Account`** (assuming `accounts` is `List<Account>`). If the caller needs the whole object, this is a clear pattern.

### 8.2. Filter, Project to a Property, Then Require a Result

~~~java
var name = accounts.stream()
        .filter(a -> a.id() == requestedId)
        .map(Account::name)
        .findFirst()
        .orElseThrow();
~~~

The pipeline returns **`String`** as the name of the found record. However, if `Account::name` returns `null`, `findFirst` **can throw NPE when selecting the null element**, before `orElseThrow` ever runs.

### 8.3. Filter and Pick the Object First, Then `Optional.map`

~~~java
var name = accounts.stream()
        .filter(a -> a.id() == requestedId)
        .findFirst()
        .map(Account::name)
        .orElseThrow();
~~~

Subtle difference: `Optional.map` uses behavior equivalent to `Optional.ofNullable` for the mapper's return value. Thus if an `Account` is found but `name()` returns `null`, the result of `Optional.map` becomes **`Optional.empty()`** and `orElseThrow` throws **`NoSuchElementException`**, not an NPE inside `findFirst`.

**These are two different behaviors:**

| Path | `name()` returns `null` | Failure |
| --- | --- | --- |
| `stream.map(Account::name).findFirst()` | Null is the selected element in the Stream | `NullPointerException` at `findFirst` |
| `stream.findFirst().map(Account::name).orElseThrow()` | `Optional.map` turns null result into empty | `NoSuchElementException` at `orElseThrow` |

Choose the structure matching your intent. If **an Account exists yet its name is missing** is a distinct data error, check it explicitly rather than merging it with "Account does not exist":

~~~java
var account = accounts.stream()
        .filter(a -> a.id() == requestedId)
        .findFirst()
        .orElseThrow(() -> new java.util.NoSuchElementException(
                "Account not found: " + requestedId));

var name = java.util.Objects.requireNonNull(
        account.name(), "Account name must not be null");
~~~

This way the message distinguishes **no record** from **record missing a required property**.

### 8.4. `Optional.flatMap` When the Mapper Returns an `Optional`

Suppose an API returns `Optional<String>` for an alternative email:

~~~java
static java.util.Optional<String> alternativeEmail(Account a) {
    return java.util.Optional.ofNullable(a.name());
}
~~~

You can write:

~~~java
var email = accounts.stream()
        .findFirst()
        .flatMap(StreamRequiredValueDemo::alternativeEmail)
        .orElseThrow();
~~~

This snippet illustrates the idea when methods/types are placed in a suitable class; if `flatMap` receives a mapper returning **`null` instead of an `Optional`**, the API throws **`NullPointerException`**. The mapper of `Optional.flatMap` must return an actual Optional (which may be empty).

Do not confuse `Optional.map` with `Stream.map`: despite sharing the same name, they have different `null`-handling semantics.

## 9. `null` Cases in Source Data

`Optional` does not hold `null` values. `Stream.findFirst` and `Stream.findAny` also cannot return a "present with null value" `Optional`. The Javadoc specifies: **if the selected element is `null`, the find method throws `NullPointerException`**.

Example:

~~~java
var stream = java.util.stream.Stream.<String>of(null, "A");
// stream.findFirst().orElseThrow(); // NPE occurs at findFirst
~~~

Do not interpret this error as `NoSuchElementException`, because **there was an element** in the Stream, yet the selected element was `null`, violating `Optional`'s contract.

If business logic permits skipping `null`:

~~~java
var found = java.util.stream.Stream.<String>of(null, "A")
        .filter(java.util.Objects::nonNull)
        .findFirst()
        .orElseThrow();

System.out.println(found); // A
~~~

Place `filter(Objects::nonNull)` **before** accessing element properties or `findFirst` if the source may contain `null` elements.

However, **do not assume filtering out null is always business-correct**: if null indicates corrupted data, validate and report an error instead of silently picking another record.

### 9.1. `Optional.ofNullable` and `findFirst` Differ

~~~java
var nullable = java.util.Optional.ofNullable((String) null);
System.out.println(nullable.isEmpty()); // true
~~~

`Optional.ofNullable(null)` is designed to return empty. Conversely, `Stream.of((String)null).findFirst()` is specified to throw NPE if null is selected. The two APIs have **different null policies** and are not arbitrarily interchangeable.

### 9.2. Do Not Check Only That the Source Is Non-`null` and Assume Elements Are Valid

~~~java
java.util.Objects.requireNonNull(accounts, "accounts");
// accounts may be non-null yet still contain a null Account.
~~~

If a predicate calls `a.id()` on an element `a == null`, it throws NPE **before reaching the search step**. Validate or filter elements according to the data contract.

## 10. Not Found and Filtered-Out Elements Both Produce an Empty `Optional`

Consider:

~~~java
record Account(int id, String name, boolean active) {}

var accounts = java.util.List.of(
        new Account(1, "An", true),
        new Account(2, "Binh", false)
);
~~~

Task: "must find an active account":

~~~java
var active = accounts.stream()
        .filter(a -> a.id() == 2 && a.active())
        .findFirst()
        .orElseThrow(() -> new java.util.NoSuchElementException(
                "Active account 2 not found"));
~~~

Account ID 2 **exists**, but `active=false`, so the filter drops it. The Optional is empty and the exception states **no active account was found**. Do not write `"Account 2 does not exist"` if the filter also checks status or access permissions.

If you need to distinguish "does not exist" from "exists but inactive," do it in two steps:

~~~java
var account = accounts.stream()
        .filter(a -> a.id() == 2)
        .findFirst()
        .orElseThrow(() -> new java.util.NoSuchElementException("No account 2"));

if (!account.active()) {
    throw new IllegalStateException("Account 2 is inactive");
}
~~~

**Rule:** the exception at `orElseThrow` must reflect **the exact search condition**, not assert a cause the pipeline cannot distinguish.

## 11. `findFirst` Does Not Guarantee Uniqueness

Another logic error: when business rules demand **exactly one result**, neither `findFirst()` nor `findAny()` **checks whether two or more results exist**.

~~~java
var values = java.util.List.of("A", "A", "B");
var one = values.stream()
        .filter("A"::equals)
        .findFirst()
        .orElseThrow(); // "A", does not report that two elements matched
~~~

If data must be unique by ID/email and you **lack a guaranteed uniqueness constraint from the source**, check explicitly:

~~~java
static <T> T requireExactlyOne(
        java.util.stream.Stream<T> source,
        java.util.function.Predicate<? super T> matches) {

    var candidates = source.filter(matches)
            .limit(2)
            .toList(); // Java 16+, usable in Java 17+

    if (candidates.isEmpty()) {
        throw new java.util.NoSuchElementException("No matching element");
    }
    if (candidates.size() > 1) {
        throw new IllegalStateException("More than one matching element");
    }
    return candidates.get(0);
}
~~~

`limit(2)` suffices to distinguish 0, 1, and 2 or more candidates; there is no need to collect every result just to detect duplicates. Note that **the source Stream is consumed** by `toList()` and cannot be reused afterward.

If data comes from a database with an enforced unique constraint, leverage the query contract and storage constraint. Do not rely on "this time `findFirst` returned one element" as proof of uniqueness.

## 12. `orElseThrow` vs. Fallbacks and Optional Handling

Is not finding a match a **mandatory error to handle**, or a valid outcome? Make that decision before picking an API.

| Intent | Usually Appropriate API | Behavior When Optional Is Empty |
| --- | --- | --- |
| Result is mandatory, generic error | `orElseThrow()` | Throws `NoSuchElementException` |
| Result is mandatory, contextual error | `orElseThrow(() -> new X(...))` | Creates and throws `X` |
| Missing -> use ready-made default | `orElse(defaultValue)` | Returns default |
| Missing -> compute/lookup default | `orElseGet(supplier)` | Invokes supplier to create value |
| Missing -> try another Optional source | `or(supplierOfOptional)` | Obtains Optional from fallback source |
| Result present -> perform action, no return needed | `ifPresent(consumer)` | Skipped when empty |
| Only check whether any exists | `stream.anyMatch(predicate)` | Returns `false` if no element matches |
| Not found is valid data for caller | Return `Optional<T>` | Caller decides next step |

### 12.1. `orElse` Evaluates Its Fallback Argument Up Front

~~~java
String fallback = expensiveDefault(); // computed beforehand
String value = optional.orElse(fallback);
~~~

If you write `optional.orElse(expensiveDefault())`, Java evaluates `expensiveDefault()` before calling `orElse`, **even when the Optional already has a value**. By contrast:

~~~java
String value = optional.orElseGet(() -> expensiveDefault());
~~~

calls the supplier only when Optional is empty.

Similarly, `orElseThrow(() -> new X(...))` only **calls the exception-creating supplier when empty**, whereas code constructing the exception beforehand and throwing manually can do unnecessary work.

### 12.2. When to Keep `Optional` Instead of Throwing Immediately

~~~java
java.util.Optional<Account> maybeAccount = accounts.stream()
        .filter(a -> a.id() == id)
        .findFirst();
~~~

If your method is `findAccount` with a "may not be found" contract, returning `Optional` is usually more faithful than throwing. Convert an empty Optional into an exception only at **the boundary where mandatory existence is actually established**.

This avoids mixing "lookup" with "error policy" too early and lets callers decide whether to use a fallback.

## 13. Short-Circuiting, Lazy Evaluation, and Side Effects

`findFirst` and `findAny` are **short-circuiting terminal operations**. They can stop processing as soon as the return element is determined. Therefore never assume `filter`, `map`, or `peek` will be called **for every element**.

~~~java
var first = java.util.stream.Stream.of(1, 2, 3, 4)
        .filter(value -> value > 1)
        .findFirst()
        .orElseThrow(); // 2
~~~

There is no reason to fully process elements 3 and 4 once the first result in encounter order has been determined. With parallel Streams, work may start on other branches, so **never assert exact predicate invocation counts or execution order**.

Lambdas in a pipeline should be:

- **Non-interfering** with the source being traversed.
- **Stateless** (not depending on mutable shared state).
- Not using `peek` to perform business logic required to run on all elements.
- Not mutating the source during search, especially from parallel threads.

Anti-pattern example:

~~~java
// Do not depend on filter invocation count to drive business logic.
var calls = new java.util.concurrent.atomic.AtomicInteger();

var first = java.util.List.of(1, 2, 3)
        .parallelStream()
        .filter(value -> {
            calls.incrementAndGet(); // side effect for illustration only
            return value > 1;
        })
        .findAny()
        .orElseThrow();
~~~

`AtomicInteger` makes incrementing the counter atomic, yet it **does not guarantee how many times the predicate is called** or give the Stream deterministic ordering. This count should not be treated as business data.

## 14. Each Stream Can Be Used for Only One Terminal Operation

Once a Stream pipeline runs `findFirst` or `findAny`, it is **consumed**:

~~~java
var stream = java.util.List.of("A", "B").stream();
var first = stream.findFirst();

// stream.findAny(); // invalid: Stream has already been consumed
~~~

To search a collection again, create a **new Stream**:

~~~java
var names = java.util.List.of("A", "B");

var first = names.stream().findFirst().orElseThrow();
var any = names.stream().findAny().orElseThrow();
~~~

For I/O or resource-backed streams, also close them properly when required by the source, e.g., using `try-with-resources`. `Optional.orElseThrow` is not responsible for opening or closing data sources.

A common point of confusion: **Streams are lazy**, yet once a terminal operation starts, it actually executes the pipeline; `orElseThrow` happens **after** the terminal operation returns the Optional. `orElseThrow` does not re-run the Stream to "try finding more."

## 15. `IntStream`, `LongStream`, `DoubleStream` and Primitive Optionals

For primitive Streams, search operations return specialized Optional types:

~~~java
var number = java.util.stream.IntStream.of(2, 4, 6)
        .filter(n -> n > 3)
        .findFirst()
        .orElseThrow();

System.out.println(number); // 4
~~~

`IntStream.findFirst()` returns `OptionalInt`; `OptionalInt.orElseThrow()` yields `int` or throws `NoSuchElementException`. Analogously, `OptionalLong` and `OptionalDouble` exist for the other primitive Streams.

Benefit: avoids unnecessary boxing/unboxing in numeric pipelines. Do not try assigning the search result of an `IntStream` to `Optional<Integer>` without an appropriate conversion step; they are distinct APIs.

If the `IntStream` is empty after filtering, `orElseThrow()` remains the "must have an integer" step.

## 16. Complete Verified Java 17+ Program

Create the file **`StreamRequiredValueDemo.java`**:

~~~java
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public class StreamRequiredValueDemo {
    record Account(int id, String name, boolean active) {}

    static Account requireActive(List<Account> accounts, int id) {
        Objects.requireNonNull(accounts, "accounts");
        return accounts.stream()
                .filter(Objects::nonNull)
                .filter(a -> a.id() == id && a.active())
                .findFirst()
                .orElseThrow(() -> new NoSuchElementException(
                        "Active account " + id + " not found"));
    }

    public static void main(String[] args) {
        var accounts = List.of(
                new Account(1, "An", true),
                new Account(2, "Binh", false),
                new Account(3, "Chi", true));

        System.out.println("required=" + requireActive(accounts, 3).name());

        var firstActive = accounts.parallelStream()
                .filter(Account::active)
                .findFirst().orElseThrow();
        System.out.println("parallel first=" + firstActive.name());

        var uniqueAny = accounts.parallelStream()
                .filter(a -> a.id() == 3)
                .findAny().orElseThrow();
        System.out.println("unique any=" + uniqueAny.name());

        try {
            requireActive(accounts, 2);
        } catch (NoSuchElementException ex) {
            System.out.println("inactive=" + ex.getMessage());
        }

        try {
            accounts.stream().filter(a -> a.id() == 99)
                    .findFirst().orElseThrow();
        } catch (NoSuchElementException ex) {
            System.out.println("empty default=NoSuchElementException");
        }

        var supplierInvocations = new AtomicInteger();
        accounts.stream().filter(a -> a.id() == 1)
                .findFirst().orElseThrow(() -> {
                    supplierInvocations.incrementAndGet();
                    return new IllegalStateException("missing");
                });
        System.out.println("supplier after hit=" + supplierInvocations.get());

        try {
            accounts.stream().filter(a -> a.id() == 9)
                    .findFirst().orElseThrow(() -> {
                        supplierInvocations.incrementAndGet();
                        return new IllegalStateException("id=9 absent");
                    });
        } catch (IllegalStateException ex) {
            System.out.println("supplier miss=" + ex.getMessage());
        }
        System.out.println("supplier count=" + supplierInvocations.get());

        try {
            Stream.<String>of(null, "A").findFirst().orElseThrow();
        } catch (NullPointerException ex) {
            System.out.println("null selected=NullPointerException");
        }

        var safe = Stream.<String>of(null, "A")
                .filter(Objects::nonNull)
                .findFirst().orElseThrow();
        System.out.println("filtered null=" + safe);

        int primitive = accounts.stream()
                .mapToInt(Account::id)
                .filter(value -> value > 2)
                .findFirst().orElseThrow();
        System.out.println("primitive id=" + primitive);

        var absent = accounts.stream().filter(a -> a.id() == 0).findFirst();
        System.out.println("empty optional=" + absent.isEmpty());

        var mapped = accounts.stream().filter(a -> a.id() == 3)
                .findFirst().map(Account::name).orElseThrow();
        System.out.println("mapped name=" + mapped);

        var mappedNull = accounts.stream().filter(a -> a.id() == 3)
                .findFirst().map(a -> (String) null);
        System.out.println("mapped null empty=" + mappedNull.isEmpty());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamRequiredValueDemo.java
java StreamRequiredValueDemo
~~~

**Exact stdout:**

~~~text
required=Chi
parallel first=An
unique any=Chi
inactive=Active account 2 not found
empty default=NoSuchElementException
supplier after hit=0
supplier miss=id=9 absent
supplier count=1
null selected=NullPointerException
filtered null=A
primitive id=3
empty optional=true
mapped name=Chi
mapped null empty=true
~~~

### 16.1. Explaining the Results

1. **`required=Chi`:** `requireActive` finds active account ID 3; `orElseThrow(supplier)` returns the `Account` itself.
2. **`parallel first=An`:** the ordered List Stream has `An` as the first active account; `findFirst` preserves encounter order even under parallel execution.
3. **`unique any=Chi`:** `findAny` makes no guarantee which candidate it picks when multiple match, but here only ID 3 matches so the result is `Chi`.
4. **`inactive=...`:** ID 2 exists yet is inactive; the filter removes it, so the exception accurately reports "active account not found."
5. **`empty default=NoSuchElementException`:** no-parameter `orElseThrow()` throws the default exception when ID 99 is not found.
6. **`supplier after hit=0`:** a result was found, so the supplier is not called.
7. **`supplier miss=id=9 absent` and `supplier count=1`:** when there is no result, the supplier runs once to create the exception with specific content.
8. **`null selected=NullPointerException`:** `findFirst` selects null and throws **before** `orElseThrow`.
9. **`filtered null=A`:** filtering nulls out of the Stream before selection finds `A`.
10. **`primitive id=3`:** `OptionalInt.orElseThrow()` returns primitive integer `3`.
11. **`empty optional=true`:** not found is validly represented as `Optional.empty()` before the mandatory-value step.
12. **`mapped name=Chi`:** `Optional.map` transforms from `Account` to a present `String`.
13. **`mapped null empty=true`:** `Optional.map` returns empty when the mapper returns null.

The program uses current APIs, does not depend on non-deterministic `findAny` selection order, does not rely on `HashSet` order, and does not test internal JDK exception messages.

## 17. Common Programming Mistakes

| Mistake | Problem | Fix |
| --- | --- | --- |
| Calling `get()` out of habit when intent is "require or throw" | Name does not state failure branch as clearly as modern API. | Use `orElseThrow()` when default NSEE is desired. |
| Using `orElseThrow()` for normal "not found" cases | Turns a valid state into an exception. | Return Optional or choose a fallback. |
| Claiming "Account does not exist" when filter also checks active | Semantically wrong message. | Describe the exact condition or split checks. |
| Using `findAny` and expecting the first element in the List | `findAny` makes no selection guarantee. | Use `findFirst` if encounter order is needed. |
| Using `findFirst` to pick "best" on unsorted data | First in source order is not max/min. | Use `max`/`min` or sort first. |
| Thinking `findFirst` verifies uniqueness | Multiple candidates may match. | Check count or enforce a unique constraint. |
| Source contains `null` and calling `findFirst` directly | Selecting a null element throws NPE. | Validate or `filter(Objects::nonNull)` per business rules. |
| Assuming `orElseThrow` converts all earlier errors into NSEE | Predicates/mappers can throw their own errors. | Diagnose the exact failing step. |
| Putting `filter(Objects::nonNull)` after `map(a -> a.name())` when mapper already dereferences null | NPE occurs before the filter. | Filter or null-check **before accessing fields**. |
| Constructing fallback exception before needed | Wasted work when Optional has a value. | Pass supplier lambda lazily. |
| Passing a null supplier or a supplier returning null | Throws NPE when Optional is empty. | Provide a supplier returning a real exception. |
| Reusing a Stream after `findFirst` | Stream has already been consumed. | Create a new Stream from the source to search again. |
| Using `peek` to guarantee inspecting all elements | Short-circuiting may skip remaining elements. | Use an independent traversal when every element must be inspected. |
| Calling `parallelStream` with mutable shared state in predicates | Data races or unreliable results. | Use stateless, non-interfering lambdas. |
| Assuming parallel is always more efficient | Preserving encounter order can add overhead. | Benchmark with realistic data. |
| Reading a getter via `Optional.map` returning null and assuming the original object did not exist | `Optional.map` turns null results into empty. | Separate object validation from property validation. |

## 18. Practice Exercises with Answers

**Exercise 1 — Match Found**

~~~java
var values = java.util.List.of(2, 4, 6);
int answer = values.stream()
        .filter(n -> n > 3)
        .findFirst()
        .orElseThrow();
~~~

**Answer:** `answer == 4`. The filter keeps 4 and 6; the ordered Stream selects 4 first.

**Exercise 2 — No Result**

~~~java
var values = java.util.List.of("A", "B");
var result = values.stream()
        .filter("X"::equals)
        .findFirst()
        .orElseThrow();
~~~

**Answer:** `NoSuchElementException` at `orElseThrow()` because the Optional is empty; this is not an NPE.

**Exercise 3 — Does the Supplier Run?**

~~~java
var result = java.util.Optional.of("OK")
        .orElseThrow(() -> new IllegalStateException("missing"));
~~~

**Answer:** Returns `"OK"`, the supplier **is not called**, and no exception is created by the lambda.

**Exercise 4 — `findAny` with Multiple Candidates**

~~~java
var values = java.util.List.of("A", "B", "C");
var result = values.parallelStream().findAny().orElseThrow();
~~~

**Answer:** `result` is one of the values, **with no guarantee** of a specific one. If `"A"` is needed as the first element, use `findFirst()` on an ordered Stream.

**Exercise 5 — The `null` Case**

~~~java
java.util.stream.Stream.<String>of(null, "X")
        .findFirst()
        .orElseThrow();
~~~

**Answer:** Throws `NullPointerException` at `findFirst` because the selected element is null. `orElseThrow` is not yet called. To skip nulls, filter `Objects::nonNull` before `findFirst`, if business rules allow it.

**Exercise 6 — Name Mapper Returns `null`**

~~~java
var text = java.util.Optional.of("A")
        .map(s -> (String) null);
System.out.println(text.isEmpty());
~~~

**Answer:** Prints `true`; `Optional.map` converts a null-returning mapper into empty. Calling `text.orElseThrow()` afterward will throw `NoSuchElementException`.

**Exercise 7 — Requiring Exactly One Record**

A Stream contains two records with the same `id`, yet code calling `filter(id)...findFirst().orElseThrow()` reports no error. Why?

**Answer:** `findFirst` stops once the first element is picked and does not verify uniqueness across the stream. You need a unique constraint or a check for at least two results (`limit(2).toList()`), handling the multiple-match case.

**Exercise 8 — `orElseThrow` or `orElseGet`?**

A configuration lookup can use a valid default if absent. Must an exception be thrown?

**Answer:** No. When absence is valid and a fallback exists, `orElseGet` can be appropriate. `orElseThrow` is right only when the contract forbids absence.

**Exercise 9 — Checked Exception**

What must a method using `orElseThrow(() -> new java.io.IOException("missing"))` do?

**Answer:** Declare `throws IOException` or catch that exception, because the supplier overload has signature `throws X` with `X` inferred as `IOException`.

**Exercise 10 — Primitive Stream**

~~~java
var result = java.util.stream.IntStream.of(5, 7)
        .filter(n -> n > 6)
        .findFirst()
        .orElseThrow();
~~~

**Answer:** `result` has type `int` and equals 7. `IntStream.findFirst` returns `OptionalInt`, not `Optional<Integer>`.

## 19. Pre-Production Checklist

- [ ] I have decided **whether not-found is an error or not**; not throwing merely for convenience.
- [ ] When an error, I chose `orElseThrow()` or `orElseThrow(supplier)` matching the contract and message.
- [ ] I distinguish the **Java 10** `orElseThrow()` overload from the **Java 8** supplier overload.
- [ ] I understand `findFirst()` follows encounter order, while `findAny()` may select any element.
- [ ] If the best record is needed, I use an explicit comparator, `max`, or `min`.
- [ ] If exactly one record is needed, I have a unique constraint or check the match count.
- [ ] I accounted for `null` sources or elements, without hiding data bugs behind indiscriminate filtering.
- [ ] I do not confuse "filtered out" with "record does not exist at all."
- [ ] I know `Optional.map` returns empty if the mapper returns null; `Stream.findFirst` throws NPE if it selects null.
- [ ] I create exceptions **only when Optional is empty** via a supplier when needed.
- [ ] Predicates/mappers have no side effects affecting results, especially in parallel.
- [ ] I do not rely on `peek` or predicate invocation counts under short-circuiting.
- [ ] I do not reuse a Stream already consumed by a terminal operation.
- [ ] If the API manages resources, I use an explicit resource-lifecycle strategy.
- [ ] With `IntStream`/`LongStream`/`DoubleStream`, I recognize the primitive Optional types.
- [ ] I compiled/ran examples and verified present, empty, null data, and custom exception branches.

## 20. Official References Still Valid

- [Java SE 25 — `Optional<T>` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): `orElseThrow()` (Since 10), `orElseThrow(Supplier)`, `get`, `map`, `flatMap`, `orElse`, and `orElseGet`.
- [Java SE 25 — `Stream<T>` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `findFirst`/`findAny`, short-circuiting, nullable selected element, encounter order, and pipelines.
- [Java SE 25 — `OptionalInt` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalInt.html): `orElseThrow()` for primitive types.
- [Java SE 25 — Stream package specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): reduction, non-interference, stateless operations, laziness, and parallel execution.
- [Java SE 10 — `Optional` API](https://docs.oracle.com/javase/10/docs/api/java/util/Optional.html): when the no-argument `orElseThrow()` overload was introduced.
- [Java SE 25 — `NoSuchElementException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NoSuchElementException.html): default exception when Optional has no value.

**Lesson takeaway:** `findFirst()`/`findAny()` turn **a search result that may be absent** into `Optional<T>`. `orElseThrow()` (Java 10+) turns that Optional into a **mandatory value** or throws `NoSuchElementException`; the supplier overload permits a business-appropriate message and exception type. Control filter predicates, source ordering, `null`s, and uniqueness **before treating a search result as a mandatory value**.