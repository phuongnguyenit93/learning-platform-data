# Function Composition, Comparators, and Side-Effect Control

## 1. From individual lambdas to pipelines with clear contracts

In Java 27, lambdas and functional interfaces let you treat behavior as a value: you can pass functions into other methods, compose small functions into larger workflows, or declare data-sorting policies without creating a class for every variation.

This topic has three closely related parts:

1. **Function composition**: chaining transformation or validation steps in a controlled order.
2. **Comparator**: declaring ordering relationships, combining multiple criteria, and ensuring consistent comparison results.
3. **Side-effect control**: separating data computation from logging, state mutation, I/O, and external system interactions so code is safer and easier to test.

The APIs used in this article—such as **Function.compose**, **Function.andThen**, **Predicate.and/or/negate**, **Comparator.comparing/thenComparing**, and primitive functional interfaces—are all official APIs that continue to apply in Java 27; no preview features or deprecated programming mechanisms are needed.

~~~mermaid
flowchart LR
    I["Input"] --> V["Validation: Predicate"]
    V --> T["Transformation: Function"]
    T --> O["Ordering: Comparator"]
    O --> R["Result"]
    R --> S["Boundary: Consumer / repository / I-O"]
~~~

Practical idea: validation, transformation, and ordering should have clear inputs and outputs; side-effecting parts should be pushed to processing boundaries, where the program controls execution timing and error handling.

## 2. Commonly encountered functional interfaces

A functional interface is an interface with **one abstract method** suitable as a target for a lambda or method reference. It can also have default, static, and private methods without losing its functional interface status. The **@FunctionalInterface** annotation is optional, but helps the compiler verify the author's intent.

| Interface | Abstract method | Meaning |
|---|---|---|
| **Function<T, R>** | **R apply(T t)** | Converts a value T into R |
| **UnaryOperator<T>** | **T apply(T t)** | Transforms while preserving the same type |
| **BiFunction<T, U, R>** | **R apply(T t, U u)** | Combines two inputs |
| **BinaryOperator<T>** | **T apply(T a, T b)** | Combines two values of the same type |
| **Predicate<T>** | **boolean test(T t)** | Tests a condition |
| **Consumer<T>** | **void accept(T t)** | Accepts data and performs an action |
| **Supplier<T>** | **T get()** | Supplies a value when called |
| **Comparator<T>** | **int compare(T a, T b)** | Determines ordering between two values |

Quick example:

~~~java
import java.util.function.*;

Function<String, Integer> length = String::length;
Predicate<String> nonBlank = text -> text != null && !text.isBlank();
Consumer<String> output = System.out::println;
Supplier<String> fallback = () -> "unknown";

System.out.println(length.apply("Java")); // 4
System.out.println(nonBlank.test("Java")); // true
output.accept(fallback.get());             // unknown
~~~

Choose an interface by its **behavioral contract**, not by whether the lambda is short or long. A **Function** can cause side effects as far as the language allows, yet if the rest of the system relies on purity, establish and enforce that convention. Conversely, a **Consumer** typically expresses a side-effecting action, though the interface name itself guarantees nothing about thread safety.

## 3. Composing `Function` with `andThen` and `compose`

**Function<T,R>** provides two important default methods:

- **f.andThen(g)**: applies **f** first, then applies **g** to f's result.
- **f.compose(g)**: applies **g** first, then applies **f** to g's result.

In mathematical notation:

~~~text
f.andThen(g) = g(f(x))
f.compose(g) = f(g(x))
~~~

Example normalizing a string and then taking its length:

~~~java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::strip;
Function<String, String> lowercase =
    text -> text.toLowerCase(Locale.ROOT);
Function<String, Integer> length = String::length;

Function<String, String> normalize = trim.andThen(lowercase);
Function<String, Integer> normalizedLength = normalize.andThen(length);

System.out.println(normalize.apply("  JAVA  "));      // java
System.out.println(normalizedLength.apply("  JAVA  ")); // 4
~~~

Equivalent version using **compose**:

~~~java
Function<String, Integer> sameLength =
    length.compose(normalize);

System.out.println(sameLength.apply("  JAVA  ")); // 4
~~~

**andThen** is often convenient when reading a pipeline left-to-right: *strip → lowercase → length*. **compose** is useful when you already have an output function and want to preprocess data before calling it.

The essential requirement for composition is that **the return type of the preceding step must be compatible with the input type of the following step**. In the example, `normalize` returns String, so it can chain into `length`, which accepts String. You cannot directly chain a step returning Integer into a function that only accepts String.

## 4. Transformation order can change the result

Composing functions does not mean steps can be reordered arbitrarily. For example, **strip()** before vs. after **replace(...)** can yield different results; dividing or rounding before vs. after addition can also differ.

~~~java
import java.util.function.UnaryOperator;

UnaryOperator<String> addSuffix = text -> text + "!";
UnaryOperator<String> strip = String::strip;

String first = strip.andThen(addSuffix).apply("  ok  ");
String second = addSuffix.andThen(strip).apply("  ok  ");

System.out.println("[" + first + "]");  // [ok!]
System.out.println("[" + second + "]"); // [ok  !]
~~~

The pipeline should reflect the exact business order. Giving meaningful names to steps such as **validate**, **normalize**, **enrich**, and **format** helps readers understand the order far better than stuffing many anonymous lambdas into one overly long expression.

Keep data transformations as pure as possible. If **normalize** both mutates an external object and produces a String, reordering steps in the pipeline can introduce hard-to-reproduce bugs.

## 5. `Function.identity`, `UnaryOperator`, and `BiFunction`

**Function.identity()** returns a function that keeps its input value unchanged:

~~~java
import java.util.function.Function;

Function<String, String> identity = Function.identity();
System.out.println(identity.apply("Java 27")); // Java 27
~~~

It is useful when an API requires a Function yet the application wants to pass values through unchanged or select a default transformation strategy.

**UnaryOperator<T>** is a specialization of Function<T,T>; **BinaryOperator<T>** is a specialization of BiFunction<T,T,T>.

~~~java
import java.util.function.BinaryOperator;
import java.util.function.UnaryOperator;

UnaryOperator<Integer> doubleIt = n -> n * 2;
UnaryOperator<Integer> plusOne = n -> n + 1;

int result = doubleIt.andThen(plusOne).apply(5);
System.out.println(result); // 11

BinaryOperator<Integer> max = Integer::max;
System.out.println(max.apply(7, 9)); // 9
~~~

When calling **andThen** on a UnaryOperator, the inherited method signature from Function can return **Function**, rather than always preserving the UnaryOperator declared type for a result variable. So when assigning a pipeline, choose an appropriate target type:

~~~java
Function<Integer, Integer> pipeline =
    doubleIt.andThen(plusOne);
~~~

**BiFunction<T,U,R>** processes two inputs; its **andThen** method applies a Function to the final result:

~~~java
import java.math.BigDecimal;
import java.util.function.BiFunction;

BiFunction<BigDecimal, BigDecimal, BigDecimal> subtotal =
    BigDecimal::multiply;

BiFunction<BigDecimal, BigDecimal, String> display =
    subtotal.andThen(value -> value.toPlainString() + " VND");

System.out.println(
    display.apply(new BigDecimal("10.50"), new BigDecimal("3"))
); // 31.50 VND
~~~

Not every functional interface provides **compose/andThen**. For example, Supplier has no built-in compose method; if needed, you can feed a Supplier's result into a Function with an explicit lambda:

~~~java
Supplier<String> source = () -> "  value  ";
Function<String, String> normalizeText = String::strip;
Supplier<String> normalizedSource =
    () -> normalizeText.apply(source.get());
~~~

## 6. Composing conditions with `Predicate`

**Predicate<T>** describes a condition returning boolean. Default methods **and**, **or**, and **negate** let you combine conditions; the static method **Predicate.not** makes negating a method reference expression convenient.

~~~java
import java.util.function.Predicate;

Predicate<String> nonNull = value -> value != null;
Predicate<String> notBlank = value -> !value.isBlank();
Predicate<String> shortName = value -> value.length() <= 20;

Predicate<String> valid =
    nonNull.and(notBlank).and(shortName);

System.out.println(valid.test("Ada")); // true
System.out.println(valid.test(""));    // false
System.out.println(valid.test(null));  // false
~~~

**Predicate.and** and **Predicate.or** apply **short-circuit evaluation** in order:

- For **p.and(q)**, if p returns false then q is not called.
- For **p.or(q)**, if p returns true then q is not called.
- For **p.negate()**, the result of p is inverted.

Therefore, null-checking conditions must precede method-accessing conditions:

~~~java
Predicate<String> safe =
    ((Predicate<String>) (text -> text != null))
        .and(text -> !text.isBlank());
~~~

You can use **Predicate.not** when filtering lists:

~~~java
import java.util.List;
import java.util.function.Predicate;

List<String> cleaned = List.of("A", "", "B", " ")
    .stream()
    .filter(Predicate.not(String::isBlank))
    .toList();

System.out.println(cleaned); // [A, B]
~~~

**Do not place side effects inside a Predicate** just to exploit call order. Counting calls, writing audit records, or debiting money directly inside **test** causes behavior to change when pipelines are refactored, short-circuited, or run in parallel.

## 7. Distinguishing `Predicate` from business validation with error details

A Predicate is typically suited to expressing **true/false**. However, if the caller needs to know *why* data is invalid, consider a structured result type rather than chaining predicates and losing the failure reason.

~~~java
record ValidationResult(boolean valid, String reason) {}

static ValidationResult validateEmail(String email) {
    if (email == null) {
        return new ValidationResult(false, "Email is required");
    }
    if (email.isBlank()) {
        return new ValidationResult(false, "Email must not be blank");
    }
    if (!email.contains("@")) {
        return new ValidationResult(false, "Email is not well formed");
    }
    return new ValidationResult(true, "");
}
~~~

This example only illustrates returning structured errors; **contains("@")** is not a full email address validator. For domain data, write validation rules matching your actual contract instead of treating a short Predicate as a complete policy.

A good design uses **Predicate** for simple filtering, while operations requiring error messages or state transitions use domain methods returning explicit results.

## 8. `Consumer.andThen`: coordinating side-effecting actions

Unlike Function, **Consumer<T>** returns void. It is typically used for logging, sending notifications, updating state, writing data, or reacting to events.

**Consumer.andThen** runs the first action and then runs the second action when the first completes normally:

~~~java
import java.util.function.Consumer;

Consumer<String> audit = message ->
    System.out.println("AUDIT: " + message);

Consumer<String> notify = message ->
    System.out.println("NOTIFY: " + message);

Consumer<String> both = audit.andThen(notify);
both.accept("order-42");
~~~

Output:

~~~text
AUDIT: order-42
NOTIFY: order-42
~~~

**Key difference from Predicate.and:** Consumer has no concept of short-circuiting based on true/false. If the first consumer throws an exception, the second consumer is not called; if the first succeeds, the second is called.

Chaining two Consumers does not create a transaction. If **audit** has already written externally and **notify** fails, there is no automatic rollback. For workflows requiring atomicity, retries, or reliable messaging, design explicit transactions, outbox patterns, or workflows instead of relying solely on **andThen**.

## 9. Primitive functional interfaces avoid unnecessary boxing

For large-scale numeric pipelines, generic functional interfaces can incur boxing/unboxing. Java provides primitive-typed versions such as **IntPredicate**, **IntFunction**, **ToIntFunction**, **IntUnaryOperator**, **LongUnaryOperator**, **DoubleUnaryOperator**, and **IntConsumer**.

~~~java
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;

IntUnaryOperator doubleIt = value -> value * 2;
IntUnaryOperator plusOne = value -> value + 1;

IntUnaryOperator transform = doubleIt.andThen(plusOne);

System.out.println(transform.applyAsInt(5)); // 11

IntPredicate positive = value -> value > 0;
IntPredicate even = value -> value % 2 == 0;

System.out.println(positive.and(even).test(8)); // true
~~~

When sorting objects by primitive keys, **Comparator.comparingInt**, **comparingLong**, and **comparingDouble** avoid allocating unnecessary wrapper objects for each key.

Primitive specialization is a meaningful optimization tool when data volumes are large or paths are performance-sensitive. For typical business logic, prioritize APIs that clearly state intent; optimize based on measurements.

## 10. `Comparator` describes ordering

**Comparator<T>** provides **compare(a,b)** to determine order:

- Result **less than 0**: `a` comes before `b`.
- Result **equal to 0**: `a` and `b` are considered equivalent in the Comparator's order.
- Result **greater than 0**: `a` comes after `b`.

You do not have to return exactly -1, 0, or 1; only the sign of the result matters. However, a Comparator implementation must obey antisymmetry, transitivity, and consistency rules for comparison relations.

Example sorting numbers:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<Integer> scores = new ArrayList<>(List.of(30, 10, 20));

scores.sort(Comparator.naturalOrder());
System.out.println(scores); // [10, 20, 30]

scores.sort(Comparator.reverseOrder());
System.out.println(scores); // [30, 20, 10]
~~~

Use **Comparator.comparing(...)** and combinator methods instead of writing long if-else chains inside a comparison lambda. For types with a natural order, **Comparator.naturalOrder()** or **reverseOrder()** clearly conveys intent.

**Do not subtract two integers to write a Comparator:** writing **a - b** can overflow and violate the contract. Use **Integer.compare(a,b)** or **Comparator.comparingInt** instead.

## 11. `Comparator.comparing` and key extraction

**Comparator.comparing(keyExtractor)** builds a Comparator from a key extracted from each object. The key must have a natural ordering, or you must pass a Comparator matching the key type.

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

record Task(String id, int priority, LocalDate dueDate) {}

List<Task> tasks = new ArrayList<>(List.of(
    new Task("A", 2, LocalDate.parse("2026-12-01")),
    new Task("B", 5, LocalDate.parse("2026-11-29")),
    new Task("C", 3, LocalDate.parse("2026-11-30"))
));

tasks.sort(Comparator.comparing(Task::dueDate));

System.out.println(tasks.stream().map(Task::id).toList());
// [B, C, A]
~~~

If the key is an `int`, use the specialized method:

~~~java
Comparator<Task> byPriority =
    Comparator.comparingInt(Task::priority);
~~~

By default, this comparator orders from lowest to highest priority. If business rules dictate that higher priority must come first, reverse it explicitly:

~~~java
Comparator<Task> highFirst =
    Comparator.comparingInt(Task::priority).reversed();
~~~

Important detail: **reversed()** does not merely change presentation. It reverses the Comparator's ordering relation, so it must be placed in the right spot when combining multiple criteria.

## 12. Combining multiple criteria with `thenComparing`

Many domains require multi-level ordering: highest priority first, earliest due date next, and ascending ID as a *tie-breaker*.

~~~java
Comparator<Task> order =
    Comparator.comparingInt(Task::priority).reversed()
        .thenComparing(Task::dueDate)
        .thenComparing(Task::id);

tasks.sort(order);
~~~

Interpretation:

1. Compare by priority descending.
2. If priorities are equal, compare by dueDate ascending.
3. If still equal, compare by id ascending.

~~~java
List<Task> input = new ArrayList<>(List.of(
    new Task("T-03", 5, LocalDate.parse("2026-12-01")),
    new Task("T-01", 5, LocalDate.parse("2026-11-30")),
    new Task("T-02", 5, LocalDate.parse("2026-11-30")),
    new Task("T-04", 3, LocalDate.parse("2026-11-29"))
));

input.sort(order);

System.out.println(input.stream().map(Task::id).toList());
// [T-01, T-02, T-03, T-04]
~~~

**Note on where `reversed()` goes:** Writing **base.thenComparing(other).reversed()** reverses the **entire** ordering relation, including secondary criteria. If you only want to reverse priority, reverse the priority comparator **before** chaining **thenComparing**, as shown above.

A Comparator with a deterministic tie-breaker is especially important when data is exported to files, paginated, or compared across snapshots. If distinct elements still yield compare == 0, their relative order may depend on the source's encounter order.

## 13. Comparing `String`s with appropriate locale rules

Natural ordering of **String** compares lexicographically by UTF-16 code units, **not** linguistic alphabetical order for every language.

~~~java
Comparator<String> lexical = Comparator.naturalOrder();
Comparator<String> insensitive = String.CASE_INSENSITIVE_ORDER;
~~~

If the UI needs to sort Vietnamese names according to specific language rules, use **java.text.Collator** configured for the appropriate locale:

~~~java
import java.text.Collator;
import java.util.Comparator;
import java.util.Locale;

Collator viCollator = Collator.getInstance(Locale.forLanguageTag("vi-VN"));

Comparator<String> vietnameseNames = viCollator::compare;
~~~

**Collator** can carry strength/decomposition configuration and must not automatically be assumed thread-safe when sharing an instance with mutable state. If multiple threads sort concurrently, ensure an appropriate strategy for creating or guarding the Collator.

Distinguish **technical keys** from **display text**. For product codes, IDs, or data requiring determinism across systems, typically define a locale-independent stable order. For user-facing lists of names, locale-aware ordering can provide a better user experience.

## 14. Handling `null` with `nullsFirst` and `nullsLast`

**Comparator.comparing** with a null key and natural ordering can throw NullPointerException. If data allows nulls, define an explicit policy instead of relying on luck:

~~~java
import java.util.Comparator;

record Person(String id, String displayName) {}

Comparator<Person> byName =
    Comparator.comparing(
        Person::displayName,
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
    ).thenComparing(Person::id);
~~~

Here, **displayName == null** is ordered after all non-null names. The secondary comparator **Person::id** runs when two compared name values are equivalent.

Distinguish the two levels of null:

- **The Person object itself is null**: wrap the outer Comparator.
- **Person is non-null, but displayName is null**: wrap the key Comparator as shown above.

~~~java
Comparator<Person> nullablePeople =
    Comparator.nullsLast(byName);
~~~

**Comparator.nullsFirst(...)** places nulls first; **nullsLast(...)** places nulls last. You do not need `nullsFirst`/`nullsLast` for every field: if null violates a data invariant, reject it early rather than silently sorting it.

When using **reversed()**, re-check the desired null placement because reversing the entire Comparator also reverses where nulls land. You can construct a separate comparator for the key if you want priority descending while keeping nulls fixed at the end.

## 15. Comparator contracts and data in `Set`/`Map`

A valid comparator must define a consistent ordering relation:

- **Antisymmetry (sign reversal):** the sign of compare(a,b) is opposite to the sign of compare(b,a).
- **Transitivity:** if a precedes b and b precedes c, then a must precede c.
- **Equivalence consistency:** if compare(a,b) == 0, comparisons against any third element must agree.
- **No dependence on changing external state** in ways that unexpectedly alter results for the same pair of elements.

**compare(a,b) == 0** is not required to match **a.equals(b)** for every Comparator. However, this has a major impact when a Comparator defines the ordering of a **TreeSet** or **TreeMap**: they treat elements/keys comparing equal to 0 as identical for storage purposes.

~~~java
import java.util.Comparator;
import java.util.Set;
import java.util.TreeSet;

record Product(String id, String name) {}

Set<Product> byNameOnly = new TreeSet<>(
    Comparator.comparing(Product::name)
);

byNameOnly.add(new Product("P-1", "Pen"));
byNameOnly.add(new Product("P-2", "Pen"));

System.out.println(byNameOnly.size()); // 1
~~~

Two Products have different IDs but the same name; a Comparator looking only at `name` treats them as duplicates. If both must coexist, add a tie-breaker on `id`:

~~~java
Comparator<Product> byNameThenId =
    Comparator.comparing(Product::name)
        .thenComparing(Product::id);
~~~

With **TreeMap**, the same applies to keys: two keys comparing to 0 can cause an entry to overwrite another even when `equals` returns false. Therefore, design Comparators based on the uniqueness semantics of your data, not just for "nice display sorting".

## 16. Stable `List` sorting; Streams and snapshots

**List.sort(comparator)** is a **stable sort** under Java's contract: elements considered equivalent by the Comparator keep their original relative order.

~~~java
record Event(String id, int group) {}

List<Event> events = new java.util.ArrayList<>(List.of(
    new Event("a", 2),
    new Event("b", 1),
    new Event("c", 2)
));

events.sort(Comparator.comparingInt(Event::group));

System.out.println(events.stream().map(Event::id).toList());
// [b, a, c]
~~~

If you do not want to mutate the input List, use a stream:

~~~java
List<Event> sortedSnapshot = events.stream()
    .sorted(Comparator.comparingInt(Event::group))
    .toList();
~~~

**Stream.toList()** creates an unmodifiable list; the result is not a mutable list supporting arbitrary add/remove calls. For ordered streams, **Stream.sorted** is also stable; for unordered streams, stability is not guaranteed.

If you need a mutable list after sorting, make a mutable copy:

~~~java
List<Event> editable = new java.util.ArrayList<>(events);
editable.sort(Comparator.comparingInt(Event::group));
~~~

**Do not turn a Comparator into a state-mutating operation** to "log every comparison". Sorting algorithms can invoke the comparator multiple times in non-fixed order; if the comparator has side effects, results, cost, and logs become unpredictable.

## 17. Pure functions and side effects

A function is considered **pure** in a practical sense when:

1. Given the same inputs, it produces the same output (ignoring factors unrelated to the data).
2. It does not mutate externally observable state.

Pure example:

~~~java
record Price(java.math.BigDecimal amount) {}

Function<Price, Price> withTax = price ->
    new Price(price.amount().multiply(new java.math.BigDecimal("1.08")));
~~~

The function creates a new value and does not modify the input `Price`. **BigDecimal** is also immutable. Conversely, an example with side effects:

~~~java
List<String> auditLog = new java.util.ArrayList<>();

Function<String, String> impure = value -> {
    auditLog.add("processed " + value);
    return value.strip();
};
~~~

The **impure** function mutates an external List. Across repeated calls, retries, stream refactoring, or parallel execution, write counts and write order can change.

Side effects are not limited to file writes or API calls: they also include mutating fields, modifying Lists/Maps, incrementing counters, reading the current clock, generating random numbers, accessing global state, or reading a mutable data source that can change between calls.

**Recommended design:** use Function and Predicate for calculations and conditions with deterministic contracts; consolidate I/O, logging, and data mutations into methods with explicit boundaries. Not every Java application needs "total purity"; the goal is to make side effects **explicit and controllable**.

## 18. Captured variables and effective finality

Lambdas in Java can use local variables from the enclosing scope if those variables are **final** or **effectively final** (assigned once according to language rules).

~~~java
int threshold = 10;
Predicate<Integer> above = number -> number > threshold;

// threshold = 20; // Invalid if the lambda captures threshold
System.out.println(above.test(12)); // true
~~~

The effectively final rule applies to the **local reference variable**; it does not automatically make the referenced object immutable:

~~~java
List<String> results = new java.util.ArrayList<>();

Consumer<String> append = results::add;
append.accept("A");
append.accept("B");

System.out.println(results); // [A, B]
~~~

This code is valid, yet **results** remains a mutable List. If the lambda is shared across threads, concurrent modifications to ArrayList can cause data races; effectively final provides neither synchronization nor atomicity.

Practical rule of thumb: avoid capturing mutable state in functions passed to parallel streams, concurrent listeners, or callbacks with unclear lifecycles.

## 19. Side effects in Streams and short-circuit operations

The Stream API is commonly used with Function, Predicate, and Consumer. Intermediate operations like **map**, **filter**, and **sorted** build a pipeline; terminal operations like **toList**, **collect**, **forEach**, **count**, and **findFirst** trigger execution according to stream rules.

~~~java
List<String> names = List.of("An", "Binh", "Anh", "Lan");

List<String> selected = names.stream()
    .map(String::strip)
    .filter(name -> name.startsWith("A"))
    .sorted()
    .toList();

System.out.println(selected); // [An, Anh]
~~~

In the pipeline above, `map` and `filter` are side-effect-free transformations and checks. Replacing `filter` with a lambda that both filters and updates an outer variable produces confusing results when pipeline execution changes.

**Do not assume a lambda in a stream runs exactly once per element** in every pipeline. Optimizations may skip stages unnecessary for computing the terminal result; short-circuit operations such as **anyMatch**, **findFirst**, and **limit** can stop early.

Example:

~~~java
boolean hasBlank = names.stream()
    .anyMatch(String::isBlank);
~~~

Do not place mandatory audit logging inside **map** or **filter** expecting every element to be logged. If you want to perform an action on the final results, place it **after** the pipeline completes.

**Stream.peek** is suitable for observation/debugging in certain cases, but should not hold mandatory side effects: operations may not run for every element depending on the terminal operation and optimizations.

## 20. Side effects in parallel streams and thread safety

In a parallel stream, lambdas can run on multiple threads and out of expected order. Code capturing an unsynchronized mutable collection can be both wrong and hard to reproduce.

**Unsafe** example:

~~~java
List<Integer> values = java.util.stream.IntStream
    .range(0, 10_000).boxed().toList();

List<Integer> unsafe = new java.util.ArrayList<>();

// Do not use: causes data races and may lose elements.
values.parallelStream().forEach(unsafe::add);
~~~

Replace with result collection:

~~~java
List<Integer> safe = values.parallelStream()
    .map(number -> number * 2)
    .toList();

System.out.println(safe.size()); // 10000
~~~

If grouping into a Map is needed, use **collect** or **Collectors.groupingByConcurrent** when ordering contracts and target collection types allow. If you must update metrics concurrently, use **LongAdder**, **AtomicLong**, or an appropriate metrics system while still isolating that from the core data computation if possible.

Parallel streams are not the default choice for every pipeline. They carry overhead, can contend on the shared thread pool, and require operations that are sufficiently independent and large enough to pay off. Benchmark under realistic conditions.

## 21. Exceptions and strategies when composing functions

Standard functional interfaces like **Function.apply** and **Predicate.test** do not declare checked exceptions. Therefore, a lambda calling an API that throws IOException directly will not compile unless the exception is caught or translated.

Controlled handling example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

Function<Path, String> readText = path -> {
    try {
        return Files.readString(path);
    } catch (IOException exception) {
        throw new java.io.UncheckedIOException(
            "Could not read " + path, exception
        );
    }
};
~~~

Do not wrap every checked exception into a plain **RuntimeException** with no message or context. Consider a structured result, a domain method declaring **throws**, or an exception-translating adapter aligned with the API contract.

When using **f.andThen(g)**:

- If `f` throws an exception, `g` is not invoked.
- If `g` throws an exception, side effects that already occurred in `f` (if any) **are not rolled back**.
- If data must update multiple systems, pure composition does not replace transactions or retry workflows.

To make error handling straightforward, keep transformation functions pure, validate inputs early, and perform external updates only after obtaining a valid result.

## 22. Complete example: filtering, normalizing, and sorting support tickets

The following example combines **Function**, **Predicate**, **Comparator**, and a **Consumer** at the end of the pipeline. All processed data is modeled with component-wise immutable records; sorting does not mutate the input.

Save as **FunctionalCompositionDemo.java** and run with JDK 27.

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;

public class FunctionalCompositionDemo {
    record Ticket(
        String id,
        String customer,
        int severity,
        Instant createdAt
    ) {}

    static Function<String, String> customerNormalizer() {
        Function<String, String> strip = String::strip;
        Function<String, String> lowercase =
            value -> value.toLowerCase(Locale.ROOT);
        return strip.andThen(lowercase);
    }

    static Comparator<Ticket> ticketOrder() {
        return Comparator.comparingInt(Ticket::severity)
            .reversed()
            .thenComparing(Ticket::createdAt)
            .thenComparing(Ticket::id);
    }

    static List<Ticket> selectAndOrder(List<Ticket> input) {
        Function<String, String> normalize = customerNormalizer();

        Predicate<Ticket> severe = ticket -> ticket.severity() >= 3;
        Predicate<Ticket> isAnCustomer = ticket ->
            normalize.apply(ticket.customer()).startsWith("an");

        return input.stream()
            .filter(severe.and(isAnCustomer))
            .sorted(ticketOrder())
            .toList();
    }

    public static void main(String[] args) {
        List<Ticket> tickets = List.of(
            new Ticket("T-03", "  AN  ", 5,
                Instant.parse("2026-11-27T12:00:00Z")),
            new Ticket("T-01", "an", 5,
                Instant.parse("2026-11-27T08:00:00Z")),
            new Ticket("T-02", "An", 3,
                Instant.parse("2026-11-27T07:00:00Z")),
            new Ticket("T-04", "binh", 5,
                Instant.parse("2026-11-27T06:00:00Z")),
            new Ticket("T-05", "ANNA", 2,
                Instant.parse("2026-11-27T05:00:00Z"))
        );

        List<Ticket> selected = selectAndOrder(tickets);

        Consumer<Ticket> output = ticket ->
            System.out.println(ticket.id() + " severity=" + ticket.severity());

        // Side effect is executed explicitly after computation finishes.
        selected.forEach(output);

        System.out.println("Selected: " + selected.size());
        System.out.println("Original: " + tickets.size());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 FunctionalCompositionDemo.java
java FunctionalCompositionDemo
~~~

Expected output:

~~~text
T-01 severity=5
T-03 severity=5
T-02 severity=3
Selected: 3
Original: 5
~~~

Explanation:

1. **customerNormalizer** composes `strip` and `lowercase` via `andThen`.
2. Predicate **severe** checks priority level; **isAnCustomer** checks the normalized customer name.
3. **severe.and(isAnCustomer)** short-circuits: tickets with severity below 3 skip the normalization step.
4. **sorted(ticketOrder())** orders by descending severity, ascending createdAt, and ascending id.
5. **toList()** returns an unmodifiable result without mutating the input List.
6. **forEach(output)** executes side effects only after final results are ready.

The sample input assumes non-null `customer` and `createdAt` by construction convention. When handling real-world data, validate these invariants in the record constructor or right at the ingestion boundary. Never silently let a Comparator or Function throw NullPointerException mid-pipeline.

## 23. Testing component functions and Comparators

When a pipeline is decomposed into small functions, you can test each component as well as the overall result without running I/O.

Testing a Function:

~~~java
Function<String, String> normalize =
    FunctionalCompositionDemo.customerNormalizer();

if (!"java".equals(normalize.apply("  JAVA "))) {
    throw new AssertionError("Normalization failed");
}
~~~

Testing Comparator ordering:

~~~java
Comparator<FunctionalCompositionDemo.Ticket> comparator =
    FunctionalCompositionDemo.ticketOrder();

var a = new FunctionalCompositionDemo.Ticket(
    "A", "an", 5, java.time.Instant.parse("2026-11-27T08:00:00Z")
);
var b = new FunctionalCompositionDemo.Ticket(
    "B", "an", 3, java.time.Instant.parse("2026-11-27T07:00:00Z")
);

if (comparator.compare(a, b) >= 0) {
    throw new AssertionError("Severity descending order failed");
}
~~~

Beyond unit tests, verify algebraic properties of the Comparator across datasets:

- **compare(x,x) == 0** for valid objects.
- Signs of compare(a,b) and compare(b,a) are opposite.
- Transitivity holds across three objects.
- Nulls and tie-breakers obey the chosen policy.
- Sorting results do not depend on side effects in the Comparator.

For pure functions, the same input should yield the same output; test edge cases and empty strings too. For Consumers with I/O, test with fake sinks or injected adapters rather than hitting real external systems in every test.

## 24. Common errors

| Symptom | Cause | Fix |
|---|---|---|
| `compose` gives different results from `andThen` | Reversed function application order | Remember `f.andThen(g) = g(f(x))`, `f.compose(g) = f(g(x))` |
| Fails to compile when chaining two Functions | Incompatible return/input types | Check generic parameters T, R and intermediate step types |
| Second Predicate is not called | `and`/`or` short-circuits | Do not put mandatory side effects inside predicates |
| Second Consumer does not run | First consumer threw an exception | Implement explicit error handling; do not assume a transaction |
| Assigning lambda using a mutated local variable | Captured local variable is not effectively final | Extract a final value or redesign data flow |
| Comparator throws NPE | Key or object is null | Define `nullsFirst`/`nullsLast` or validate inputs |
| Wrong sort order when reversing | `reversed()` applied to the entire comparator chain | Reverse only the intended criterion before `thenComparing` |
| Comparator gives erratic results | Using mutable state, non-transitive comparison, or overflowing subtraction | Use `comparingInt`/`Integer.compare` and stable data |
| `TreeSet` drops records with distinct IDs | Comparator treats elements as equal when only one key matches | Add a tie-breaker matching uniqueness semantics |
| Parallel stream produces wrong element count | Lambda mutates external `ArrayList`/`HashMap` | Use `collect`/`toList` or an appropriate concurrent data structure |
| `forEach`/`peek` misses steps | Lazy pipelines, short-circuiting, or optimizations | Execute side effects only at explicit boundaries |
| UI display names sort unexpectedly | Natural String order is not a linguistic collator | Use `Collator` with the appropriate `Locale` |
| Checked exception cannot be used in `Function` | Abstract method does not declare checked exceptions | Catch and translate with context or change the error-handling contract |

## 25. Practice exercises

**Exercise 1 — Function composition.** Create three functions: strip whitespace, convert to lowercase with `Locale.ROOT`, and get length. Write two equivalent expressions using `andThen` and `compose`; test with strings containing leading/trailing whitespace.

**Exercise 2 — Predicate short-circuiting.** Build a `Predicate<String>` checking non-null, non-blank, and max length 30. Demonstrate how putting the non-null check first prevents NPE. Do not use side effects for main logic.

**Exercise 3 — Multi-level Comparator.** Given record `Employee(id, department, salary, joinedAt)`, sort by ascending department, descending salary within department, ascending joinedAt, and ascending id. Write tests for elements sharing the primary key.

**Exercise 4 — Handling nulls.** Create a `List<Person>` containing one Person with a null name and one null Person element. Write a Comparator handling both null levels properly. Then check how `reversed()` affects null ordering.

**Exercise 5 — No side effects.** Rewrite a pipeline that simultaneously filters and mutates an external List into a pipeline using `filter`/`map`/`toList`. Perform logging after the result is produced.

**Exercise 6 — Comparator contract.** Create a `TreeSet` for `Product(id,name)` with a Comparator comparing only by `name`, and observe "lost" elements. Add an `id` tie-breaker and explain the difference between `compare == 0` and `equals`.

**Exercise 7 — Parallel testing.** Process 100,000 numbers using `IntStream` and `IntUnaryOperator`, benchmarking sequential and parallel versions in the same environment. Do not assume parallel is faster; do not capture a shared mutable `ArrayList`.

## 26. Checklist for designing functions and comparators in Java 27

- [ ] Pick the right functional interface: Function, Predicate, Consumer, Supplier, Comparator, or primitive specialization.
- [ ] Verify the order of **compose** and **andThen**, plus type compatibility between steps.
- [ ] Name transformations and conditions with clear domain meaning.
- [ ] Use `Predicate.and/or/negate` with awareness of short-circuiting.
- [ ] Avoid placing mandatory side effects in Predicate, Comparator, `Stream.map`/`filter`/`peek`.
- [ ] Use **Comparator.comparing** or **comparingInt/Long/Double** and **thenComparing** for multi-level ordering.
- [ ] Place **reversed()** at the exact criterion level to invert.
- [ ] Define null policies for both the outer object and extracted keys.
- [ ] Maintain the Comparator contract: sign symmetry, transitivity, consistent equivalence.
- [ ] Add tie-breakers when stable order or `TreeSet`/`TreeMap` uniqueness is required.
- [ ] Never subtract two `int`s to write a Comparator.
- [ ] Separate pure transformations from data updates, logging, and I/O.
- [ ] Never infer thread safety from effectively final; guard mutable captured state.
- [ ] In parallel streams, prefer `collect`/`toList` over mutating shared collections.
- [ ] Establish explicit exception handling, retry, and atomicity contracts for side-effecting actions.
- [ ] Test null, tie, duplicate, locale, exception, and execution-order cases.

**Conclusion:** Function composition lets you express data transformation flows as small, reusable steps. Comparators declare ordering by explicit criteria instead of hard-to-follow comparison logic. When computations and conditions stay predictable and side effects are isolated at controlled boundaries, Java 27 code becomes easier to read, easier to test, and safer under changing requirements or parallel execution.

## References

- [Java SE 27 — Function](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/Function.html): `compose`, `andThen`, `identity`.
- [Java SE 27 — Predicate](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/Predicate.html): `and`, `or`, `negate`, `not`.
- [Java SE 27 — Consumer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/Consumer.html): `accept` and `andThen`.
- [Java SE 27 — BiFunction](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/BiFunction.html): two inputs and post-composition.
- [Java SE 27 — Comparator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Comparator.html): `comparing`, `thenComparing`, `reversed`, `nullsFirst`/`nullsLast`, and comparator rules.
- [Java SE 27 — Stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): pipelines, laziness, non-interference, stateless behavior, and `toList`.
- [Java Language Specification 27 — Lambda Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.27): lambda syntax, target typing, and capturing local variables.
