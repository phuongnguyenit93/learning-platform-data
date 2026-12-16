# Appropriate Scope for Streams and Cases Where Loops Are Clearer

The Java Stream API helps write data transformations in functional style—**filtering**, **mapping**, **aggregating**, **grouping**, and **selecting results** using composable operators. However, not every program becomes clearer by turning `for` or `while` into a long `stream().map().filter().collect()` chain. Some problems require step-by-step control, updating local state, multi-branch exits, or contextual exception handling; in those cases, an explicit loop can be easier to read, control, and test.

The design question is not “Streams good, loops bad” or vice versa. The right question is:

> **Which model expresses the algorithm's intent most clearly, preserves required invariants, and avoids hiding side effects?**

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module. We apply functional thinking at the language-model level—pure functions, immutable data, higher-order functions, composition, lazy evaluation, and effect boundaries—to make grounded design decisions rather than picking syntax by personal preference.

> **Conventions:** Code examples use Java 17 or later; `Stream.toList()` requires Java 16+. Each snippet can be read as an independent illustrative scope when variable names overlap. Performance notes represent **trade-offs to measure**, never guarantees that one syntax always outperforms another.

## 1. Learning Objectives

After this lesson, you can:

1. Identify when **Streams fit well**: data-transformation pipelines, aggregations, element selection, and grouping with pure, non-interfering callbacks.
2. Identify when **loops fit better**: stateful algorithms, multiple `break`/`continue`/`return` paths, index dependencies, ordered operations, or accumulating multiple result kinds.
3. Compare **clarity, correctness, testability, laziness, memory, runtime cost**, and error handling across both styles.
4. Predict effects of **short-circuiting**, **single-use**, **stateful intermediate operations**, **parallel streams**, and `peek`.
5. Distinguish **encapsulated local mutation** from **shared mutable state**, avoiding equating every loop with violating functional programming.
6. Refactor a problem from a loop to a Stream or vice versa while **preserving behavior** across the defined data domain.
7. Apply a checklist to choose designs without turning Streams into an unreadable DSL or loops into overloaded dumping grounds.

## 2. Two Ways to Express the Same Computation

Suppose we want names of in-stock products, trimmed and sorted:

~~~java
import java.util.List;

record Product(String name, int stock) {}

List<Product> products = List.of(
    new Product("  Book  ", 5),
    new Product("Pen", 0),
    new Product("Notebook", 8)
);

List<String> names = products.stream()
    .filter(product -> product.stock() > 0)
    .map(product -> product.name().trim())
    .sorted()
    .toList();

System.out.println(names); // [Book, Notebook]
~~~

Equivalent computation with a loop:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> selected = new ArrayList<>();
for (Product product : products) {
    if (product.stock() <= 0) {
        continue;
    }
    selected.add(product.name().trim());
}
Collections.sort(selected);

List<String> result = List.copyOf(selected);
System.out.println(result); // [Book, Notebook]
~~~

Both produce the same **output values** on sample data, yet differ in details:

- Stream describes a pipeline at the level **“filter → transform → sort → collect”**, omitting orchestration mechanics.
- The loop explicitly states **“iterate each item → skip → append → sort”**, exposing accumulation state.
- `Stream.toList()` returns an **unmodifiable** list; the loop uses a mutable `ArrayList` and then takes an unmodifiable snapshot via `List.copyOf`.
- With `null` elements or throwing callbacks, examine specific contracts before claiming full equivalence.

**This problem suits Streams well**, because the flow is linear and elements are processed largely independently without complex control flow.

## 3. Do Not Confuse Functional Style with One Specific Syntax

A function can be **pure** even when using local variables and loops internally:

~~~java
static long sumPositive(List<Integer> numbers) {
    long sum = 0L;
    for (int number : numbers) {
        if (number > 0) {
            sum += number;
        }
    }
    return sum;
}
~~~

Provided `numbers` stays stable during the call, this function:

- Writes to no global variables.
- Does not mutate its input.
- Performs no I/O.
- Returns identical outputs for identical inputs, aside from out-of-contract concerns already excluded.

`sum` mutates **strictly inside local scope**, unobservable from outside. Hence, purity is an **observable behavioral property** of a computation, not a blanket ban on the keyword `for`.

The same task using a Stream:

~~~java
static long sumPositiveStream(List<Integer> numbers) {
    return numbers.stream()
        .filter(n -> n > 0)
        .mapToLong(Integer::longValue)
        .sum();
}
~~~

Over a valid input domain, both can be pure. Stream often makes **aggregation intent** quicker to read; a loop can make sense when extra local control logic is needed.

Conversely, a Stream pipeline whose callback mutates an external variable **is not automatically pure**:

~~~java
long[] total = {0L};
numbers.stream().forEach(n -> total[0] += n);
~~~

`total` lives outside the callback and is mutated by side effects; switching to `parallelStream()` even risks a race condition. Never treat the word “stream” as proof of functional design.

## 4. Quick Decision Table: Which Should You Use?

| Problem signal | Usually prefer | Reason |
|---|---|---|
| Filter, map, sort, collect list | Stream | Intent is a data pipeline |
| Sum, min/max, count, existence check | Stream or specialized op | `sum`, `count`, `anyMatch` state the goal clearly |
| Group elements by key | Stream + collector | `groupingBy` expresses it directly |
| Find first matching element | Either | `findFirst` and loop `return` are both clear |
| State shifts per character/step | Loop | State transitions and exit conditions show directly |
| Multiple `continue`/`break` and per-branch errors | Loop | Explicit control flow is easier to trace |
| Heavy dependence on positions `i-1`, `i`, `i+1` | Usually loop | Indexing plays a central role |
| Collecting both valid results and per-line errors | Loop or dedicated collector | Avoids shared state inside `forEach` |
| I/O source needing scoped close | Either with `try-with-resources` | Resource lifetime matters more than syntax |
| Infinite source needing prefix | Stream + short-circuit | `limit`/`takeWhile` clearly express demand |
| Hot-path optimization | Measure both | Needs real benchmarks, not stylistic guesses |
| Easy parallel execution | Stream may help | Only when callbacks/combiners obey contracts and cost justifies it |

Do not treat this table as rigid law. A 4-line loop can be cleaner than a pipeline with an obscure collector; a short Stream can eliminate pages of boilerplate mutation and temporary state.

## 5. Streams Fit Well When Data Flows Through Linear Transformations

Stream's strength is **naming each transformation** instead of managing traversal mechanics.

~~~java
import java.util.List;

record Employee(String name, String department, boolean active) {}

static List<String> activeEngineeringNames(List<Employee> employees) {
    return employees.stream()
        .filter(Employee::active)
        .filter(e -> "engineering".equals(e.department()))
        .map(Employee::name)
        .map(String::trim)
        .sorted()
        .toList();
}
~~~

Readers immediately see: this method **selects active employees in engineering, extracts names, trims, and sorts**. Nobody has to track which branch appends to a `result` variable.

### Higher-Order Functions Encourage Separating Logic

~~~java
import java.util.List;

final class MyRules {
    private MyRules() {}

    static boolean isEligible(Employee employee) {
        return employee.active()
            && "engineering".equals(employee.department());
    }

    static String normalizedName(Employee employee) {
        return employee.name().trim();
    }

    static List<String> eligibleNames(List<Employee> employees) {
        return employees.stream()
            .filter(MyRules::isEligible)
            .map(MyRules::normalizedName)
            .sorted()
            .toList();
    }
}
~~~

Here `Employee` is the record declared in the previous section. `MyRules` holds two named pure rules and a pipeline using them; `isEligible`, `normalizedName`, or the whole pipeline can be tested independently without I/O.

### Do Not Stretch Pipelines Indefinitely

A chain of fifteen `map`/`filter` calls with nested lambdas can be harder to read than well-named domain methods:

~~~java
static List<String> activeNames(List<Employee> employees) {
    return employees.stream()
        .filter(MyRules::isEligible)
        .map(MyRules::normalizedName)
        .sorted()
        .toList();
}
~~~

**Criterion:** if a reader must juggle too much intermediate data in their head to follow a lambda, extract named variables or functions—you do not immediately have to abandon Streams for a loop.

## 6. Streams Fit Named Aggregations Clearly

~~~java
import java.util.List;

record Sale(String sku, long cents, boolean paid) {}

static long totalPaid(List<Sale> sales) {
    return sales.stream()
        .filter(Sale::paid)
        .mapToLong(Sale::cents)
        .sum();
}

static long countPaid(List<Sale> sales) {
    return sales.stream()
        .filter(Sale::paid)
        .count();
}

static boolean hasUnpaid(List<Sale> sales) {
    return sales.stream().anyMatch(sale -> !sale.paid());
}
~~~

`sum`, `count`, and `anyMatch` express intent directly without accumulator variables in caller code.

**Numeric precision:** `long` addition can overflow per Java semantics; `LongStream.sum()` does not signal overflow. If financial rules require overflow detection, use a checking reduction like `Math.addExact`, `BigDecimal`, or an appropriate numeric model. That is a business requirement regardless of choosing Streams or loops.

### Callback Purity

To keep Stream composition laws easy to reason about, `filter` and `map` should prefer:

- Not mutating the source collection.
- Not writing to shared objects.
- Not depending on wall-clock time, call counts, or callback execution order.
- Returning values derived strictly from inputs and stable configuration.

That is a **design discipline**, not an automatic compiler guarantee.

## 7. Streams Fit Grouping and Collecting Data

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Item(String category, long price) {}

static Map<String, List<Item>> groupByCategory(List<Item> items) {
    return items.stream()
        .collect(Collectors.groupingBy(Item::category));
}

static Map<String, Long> countByCategory(List<Item> items) {
    return items.stream()
        .collect(Collectors.groupingBy(
            Item::category,
            Collectors.counting()
        ));
}
~~~

When the goal is **grouping**, `groupingBy` states intent upfront and lets the library manage bucket creation. The equivalent loop must manually maintain the `Map` and append to lists:

~~~java
import java.util.ArrayList;
import java.util.HashMap;

Map<String, List<Item>> groups = new HashMap<>();
for (Item item : items) {
    groups.computeIfAbsent(
        item.category(),
        ignored -> new ArrayList<>()
    ).add(item);
}
~~~

The loop remains readable, especially when multi-step processing is needed per group; Streams win when **a standard collector directly expresses the exact target structure**.

**Contract reminder:** `Collectors.groupingBy` does not guarantee default Map key iteration order or concrete Map class. When stable order is required, supply a map factory or sort explicitly.

## 8. Finding the First Element: Both Ways Are Clear

On a `List` with encounter order, finding the first object matching a predicate:

~~~java
import java.util.Optional;

static Optional<Employee> findFirstActive(List<Employee> employees) {
    return employees.stream()
        .filter(Employee::active)
        .findFirst();
}
~~~

Equivalent loop:

~~~java
static Optional<Employee> findFirstActiveLoop(
    List<Employee> employees
) {
    for (Employee employee : employees) {
        if (employee.active()) {
            return Optional.of(employee);
        }
    }
    return Optional.empty();
}
~~~

Both accurately express “find the first” and stop early. When logic is a single short condition, there is no reason to force an entire codebase into one style.

### When to Pick Which?

- `stream().filter(...).findFirst()` fits when the condition is a **pure filter** and absence is possible.
- A loop fits when each candidate undergoes **multi-step checks that can fail, retry, or return distinct special outcomes**.

A source without encounter order removes list-position meaning from `findFirst`; if “first” matters, establish explicit data order or use a comparator.

## 9. Loops Are Clearer for State Machines

Consider scanning a string containing bracketed sections and extracting their contents. The algorithm must track **whether it is currently inside or outside a section**, changing how each next character is handled:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> extractSections(String input) {
    List<String> result = new ArrayList<>();
    StringBuilder current = new StringBuilder();
    boolean inside = false;

    for (int i = 0; i < input.length(); i++) {
        char ch = input.charAt(i);

        if (ch == '[') {
            if (inside) {
                throw new IllegalArgumentException(
                    "Nested '[' at index " + i
                );
            }
            inside = true;
            current.setLength(0);
        } else if (ch == ']') {
            if (!inside) {
                throw new IllegalArgumentException(
                    "Unexpected ']' at index " + i
                );
            }
            result.add(current.toString());
            inside = false;
        } else if (inside) {
            current.append(ch);
        }
    }

    if (inside) {
        throw new IllegalArgumentException("Unclosed section");
    }

    return List.copyOf(result);
}

// extractSections("a[x]b[yz]") -> ["x", "yz"]
~~~

This algorithm maintains **local state evolving per character**. You could try shoehorning it into `IntStream.range(...).collect(...)` with a custom collector, yet in a small function the loop:

- Makes `inside` state and `current` buffer obvious.
- Reports the exact error index `i` directly.
- Avoids stuffing mutation into `forEach` callbacks.
- Makes invariants easy to reason about at each step.

For more complex grammars, build a **pure parser with explicit state** or use a parsing library. The key point remains **matching the problem model**, not banning `for` at all costs.

## 10. Loops Are Clearer with Multiple Control-Flow Paths

Suppose we scan a candidate list, skipping invalid items, stopping at an inspection limit, and returning immediately upon finding an accepted item:

~~~java
import java.util.List;
import java.util.Optional;

record Candidate(String id, boolean valid, boolean accepted) {}

static Optional<String> pickCandidate(
    List<Candidate> candidates,
    int maxInspected
) {
    if (maxInspected < 0) {
        throw new IllegalArgumentException("maxInspected < 0");
    }

    int inspected = 0;
    for (Candidate candidate : candidates) {
        if (inspected >= maxInspected) {
            break;
        }
        inspected++;

        if (!candidate.valid()) {
            continue;
        }
        if (candidate.accepted()) {
            return Optional.of(candidate.id());
        }
    }
    return Optional.empty();
}
~~~

Here the loop clarifies three intents:

1. `break` upon reaching the inspection budget.
2. `continue` skipping invalid candidates while still counting against the budget.
3. `return` exiting immediately upon finding an accepted candidate.

Part of this can be expressed with `limit(maxInspected).filter(...).findFirst()` when conditions align, and the concise Stream version may even be **clearer**:

~~~java
static Optional<String> pickCandidateStream(
    List<Candidate> candidates,
    long maxInspected
) {
    if (maxInspected < 0) {
        throw new IllegalArgumentException("maxInspected < 0");
    }
    return candidates.stream()
        .limit(maxInspected)
        .filter(Candidate::valid)
        .filter(Candidate::accepted)
        .map(Candidate::id)
        .findFirst();
}
~~~

**Lesson:** multiple `break`/`continue` statements are a cue to pause and examine, not automatic proof that loops win. Compare **a Stream version that genuinely captures the exact semantics**, then pick whichever is easiest to explain.

## 11. Loops Are Clearer When Element Position Is Central

Some problems need the current element and **the previous element**:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<Integer> differences(List<Integer> values) {
    List<Integer> result = new ArrayList<>();

    for (int i = 1; i < values.size(); i++) {
        int previous = values.get(i - 1);
        int current = values.get(i);
        result.add(current - previous);
    }
    return List.copyOf(result);
}

// differences([4, 10, 7]) -> [6, -3]
~~~

It can be written as a Stream:

~~~java
import java.util.stream.IntStream;

static List<Integer> differencesStream(List<Integer> values) {
    return IntStream.range(1, values.size())
        .mapToObj(i -> values.get(i) - values.get(i - 1))
        .toList();
}
~~~

Both work well on lists supporting fast random access like `ArrayList` or array-backed immutable lists. Yet on a `LinkedList`, looping by index calling `get(i)` incurs **quadratic cost**; sequential iterator traversal is far better.

Hence, claiming “Streams are always faster because there are no indices” or “loops are always faster” lacks basis. When algorithms depend on position, consider **source data structure traits** and adjacent-pair access needs.

### An Iterator Avoids Expensive Indexed Access

~~~java
import java.util.Iterator;

static List<Integer> differencesIterative(List<Integer> values) {
    Iterator<Integer> iterator = values.iterator();
    if (!iterator.hasNext()) {
        return List.of();
    }

    int previous = iterator.next();
    List<Integer> result = new ArrayList<>();

    while (iterator.hasNext()) {
        int current = iterator.next();
        result.add(current - previous);
        previous = current;
    }

    return List.copyOf(result);
}
~~~

When walking adjacent pairs over a linear-iterator structure, a loop over an `Iterator` expresses **previous/current state dependency** very naturally.

## 12. Multiple Outcomes and Per-Element Errors: Do Not Force Into forEach

A data-import job often needs two outputs:

- Valid rows parsed into domain data.
- Errors with **line numbers and reasons** to report to the user.

If written as:

~~~java
List<String> good = new ArrayList<>();
List<String> errors = new ArrayList<>();

lines.stream().forEach(line -> {
    // Append to good or errors...
});
~~~

we are using Stream mainly to **perform side effects on two mutable lists**. Sequential runs may work, yet adding `parallel()` invites bugs, and the intent “classify each row” does not read as a value transformation.

A loop with local state is far clearer here:

~~~java
import java.util.ArrayList;
import java.util.List;

record ParsedPrice(String sku, long cents) {}
record RowError(int lineNumber, String message) {}

record ImportReport(
    List<ParsedPrice> accepted,
    List<RowError> errors
) {
    ImportReport {
        accepted = List.copyOf(accepted);
        errors = List.copyOf(errors);
    }
}

static ImportReport importPrices(List<String> lines) {
    List<ParsedPrice> accepted = new ArrayList<>();
    List<RowError> errors = new ArrayList<>();

    for (int index = 0; index < lines.size(); index++) {
        String line = lines.get(index);
        if (line.isBlank()) {
            continue;
        }

        String[] parts = line.split(",", -1);
        if (parts.length != 2 || parts[0].trim().isEmpty()) {
            errors.add(new RowError(index + 1, "Invalid format"));
            continue;
        }

        try {
            long cents = Long.parseLong(parts[1].trim());
            if (cents < 0) {
                errors.add(new RowError(index + 1, "Negative price"));
                continue;
            }
            accepted.add(new ParsedPrice(parts[0].trim(), cents));
        } catch (NumberFormatException exception) {
            errors.add(new RowError(index + 1, "Price is not numeric"));
        }
    }

    return new ImportReport(accepted, errors);
}
~~~

~~~java
ImportReport report = importPrices(List.of(
    "book,12000",
    "pen,abc",
    " bag ,9000"
));

System.out.println(report.accepted().size()); // 2
System.out.println(report.errors().get(0).lineNumber()); // 2
~~~

Strengths of the loop version:

- **Line-number ordering of errors** is crystal clear.
- Each line can exit through multiple `continue` branches.
- Mutable `accepted` and `errors` exist **strictly inside the function**, wrapped into a record with unmodifiable lists on return.
- Given stable inputs and no I/O inside, the function is a repeatable pure data transformation.

**That does not mean Streams cannot do it.** You can `map` each line to a `Result<ParsedPrice,RowError>` and use a collector partitioning branches. When a result type is already part of the architecture across many places, that can be cleaner. Yet mutating two external lists inside `forEach` is rarely the right first choice.

## 13. Local Mutation and Shared Mutation Are Not the Same

Distinguish:

~~~java
static List<Integer> squares(List<Integer> input) {
    List<Integer> output = new ArrayList<>();
    for (int value : input) {
        output.add(value * value);
    }
    return List.copyOf(output);
}
~~~

from:

~~~java
private static final List<Integer> GLOBAL_OUTPUT =
    new ArrayList<>();

static void addSquaresGlobally(List<Integer> input) {
    for (int value : input) {
        GLOBAL_OUTPUT.add(value * value);
    }
}
~~~

In the first, the mutable list has **local ownership** and never escapes as mutable through the return API. In the second, every call alters global state.

Functional programming prioritizes **separating side effects from the computation core**; it does not force every algorithm to avoid temporary mutable structures in its implementation. A local builder can save allocations and stay readable while returning an **immutable output value**.

Still, `List.copyOf` only copies list structure; if elements are mutable objects, control aliasing to elements when deep immutability is needed.

## 14. I/O and Checked Exceptions: Loops Can Be Easier to Follow

Most standard Stream functional interfaces like `Function<T,R>` declare no checked exceptions. If a mapper calls a method throwing `IOException`, lambdas cannot automatically propagate checked exceptions through `Function.apply`.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

static List<String> loadFiles(List<Path> paths) throws IOException {
    List<String> contents = new ArrayList<>();

    for (Path path : paths) {
        contents.add(Files.readString(path));
    }
    return List.copyOf(contents);
}
~~~

The loop clearly expresses:

- Reading files **sequentially** in list order.
- When one `Files.readString` call throws `IOException`, the method exits with that exception.
- Earlier files may already have been read; there is no automatic “rollback” of side effects.

A Stream version must handle checked exceptions under a different contract:

~~~java
// Does not compile directly:
// paths.stream().map(Files::readString).toList();
// because Files.readString can throw IOException.
~~~

Valid options include:

1. **Keep the loop** when checked exceptions and contextual error handling are central.
2. Write an adapter converting exceptions into **typed error results** (`Result`/`Either` per project style).
3. Wrap exceptions into unchecked exceptions **deliberately**, preserving root causes and documenting the contract—never doing so merely to “use a Stream”.

When I/O follows acquire–use–release steps, separate **the effect boundary** from **the pure core** and use Streams on data after reading:

~~~java
static List<String> normalizedLines(Path path) throws IOException {
    List<String> lines = Files.readAllLines(path);
    return lines.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .toList();
}
~~~

Pick this when data **fits in memory**; `readAllLines` materializes the whole file and is unsuitable for huge files.

## 15. Lazy I/O Sources: Both Streams and Loops Must Close

For large files, a Stream from `Files.lines` can save memory:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonEmpty(Path path) throws IOException {
    try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
        return lines
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .count();
    }
}
~~~

A loop over `BufferedReader` also processes incrementally without holding the whole file:

~~~java
import java.io.BufferedReader;

static long countNonEmptyLoop(Path path) throws IOException {
    long count = 0L;
    try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            if (!line.trim().isEmpty()) {
                count++;
            }
        }
    }
    return count;
}
~~~

**Both are valid** when the source is closed via `try-with-resources` and error contracts match.

- Stream shines when per-line processing is **a chain of data transformations**.
- A loop can be clearer when attaching **line numbers, byte offsets, parser state, or per-line error recovery**.
- Stream terminal operations **do not automatically close** every source; I/O resources must still be released.

### Common Mistake: Letting a Lazy Computation Escape Its Resource Scope

~~~java
// DO NOT DO THIS:
static Stream<String> invalid(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(s -> !s.isBlank());
    }
}
~~~

The method returns an unconsumed pipeline, yet the `try` block closed the source. Callers can no longer read. To return an open stream, **transfer close responsibility to callers** with an explicit contract; or better, consume inside a callback/bracket so resource lifetime stays controlled.

## 16. Lazy Evaluation: Streams Can Stop Early Without Break

Streams can beat loops when readers want a finite slice from a lazy generator:

~~~java
import java.util.stream.Stream;

List<Integer> firstFiveOdd = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 != 0)
    .limit(5)
    .toList();

System.out.println(firstFiveOdd); // [1, 3, 5, 7, 9]
~~~

The source generates indefinitely, yet `limit(5)` supplies a finite stopping bound. Loop version:

~~~java
List<Integer> odds = new ArrayList<>();
for (int n = 1; odds.size() < 5; n++) {
    if (n % 2 != 0) {
        odds.add(n);
    }
}
~~~

Both are easy to understand. Stream expresses **demand-driven data generation**; the loop expresses **the algorithm's stopping condition**.

**Warning:** if a source is infinite yet the pipeline calls `sorted()` before `findFirst()` or calls `toList()` without a valid bound, the program can hang or exhaust resources. Laziness does not automatically tame infinity.

## 17. Side Effects in Streams: Misusing the Expression

~~~java
List<Integer> output = new ArrayList<>();

numbers.stream()
    .map(n -> {
        output.add(n * 2);
        return n * 2;
    })
    .count();
~~~

This tries to **collect results via mutation**, yet the terminal operation is `count`. A Stream implementation can read source size without executing the mapper when the count is unaffected; `output` may remain empty.

This is not just an “unexpected optimization”: the API does not guarantee running intermediate callbacks to produce **effects outside the pipeline result**.

### Express Intent Directly as Data

~~~java
List<Integer> output = numbers.stream()
    .map(n -> n * 2)
    .toList();
~~~

Or if writing data **genuinely is the main action**, use a loop:

~~~java
for (int number : numbers) {
    auditService.record(number);
}
~~~

A loop clarifies this is a **sequence of effectful actions**, not a data transformation. When each step involves errors, retries, or compensating rollbacks, place that logic in a business unit with an explicit contract rather than hiding it in `peek`/`map`.

### peek Is Mainly for Observation, Not Business Logic

`peek` is an intermediate operation. In pipelines like `stream().peek(log).count()` over sized sources, `peek` **may never execute**. Never send notifications, write to DBs, charge money, or emit mandatory events inside `peek`.

## 18. `forEach` Is Not a General Loop Replacement

Many developers write:

~~~java
items.stream().forEach(item -> {
    process(item);
});
~~~

When merely iterating and invoking an action, that works. Yet look at the loop:

~~~java
for (Item item : items) {
    process(item);
}
~~~

It is shorter, avoids an intermediate pipeline, and states **action execution** directly. Loops also support `break`, `continue`, and `return` from the enclosing method using standard syntax.

Inside a `forEach` lambda, `return` only exits **the current lambda invocation**, not the enclosing method; `break`/`continue` cannot be used as in loop bodies.

~~~java
for (Item item : items) {
    if (shouldStop(item)) {
        break;
    }
    if (shouldSkip(item)) {
        continue;
    }
    process(item);
}
~~~

Never throw exceptions as a “fake break” to force clean control flow into `forEach`. When a simple sequential task needs multi-branch control, a loop is usually the right choice.

## 19. Parallel Execution: Not an Automatic Reason to Pick Streams

Streams support `parallelStream()` or `parallel()`, yet only benefit when:

1. Work is large or heavy enough to offset split/merge overhead.
2. The source splits efficiently.
3. Mappers and predicates are **stateless and non-interfering**.
4. Aggregations use **associative** operators with matching identities.
5. Ordering constraints do not erase most parallel gains.
6. CPU/I/O resources and interference with concurrent tasks are evaluated.

~~~java
long total = numbers.parallelStream()
    .mapToLong(n -> (long) n * n)
    .sum();
~~~

For element-independent computations, parallel can fit. Yet:

~~~java
List<Integer> shared = new ArrayList<>();
numbers.parallelStream().forEach(shared::add);
~~~

is unsafe because `ArrayList` does not support unsynchronized concurrent mutations. To produce a list:

~~~java
List<Integer> squares = numbers.parallelStream()
    .map(n -> n * n)
    .toList();
~~~

On ordered sources like `List`, `toList()` preserves result order, yet **never guarantees callbacks run in encounter order**.

**Performance note:** parallel streams can contend unexpectedly with other tasks using the common fork-join pool, small inputs, blocking I/O, or stateful operations. Never turn on parallel just because the name sounds faster; benchmark and examine actual resource limits.

## 20. Complexity and Memory: Counting the Real Work

Suppose you need the smallest element and return one value:

~~~java
import java.util.Comparator;

int min = numbers.stream()
    .min(Comparator.naturalOrder())
    .orElseThrow();
~~~

Single-pass loop:

~~~java
if (numbers.isEmpty()) {
    throw new IllegalArgumentException("empty");
}
int minValue = numbers.get(0);
for (int index = 1; index < numbers.size(); index++) {
    minValue = Math.min(minValue, numbers.get(index));
}
~~~

On lists with fast random access, both require \(O(n)\) comparisons and \(O(1)\) auxiliary space for finding the minimum. **Changing syntax does not magically alter algorithmic complexity.**

Yet if wanting the 10 smallest elements:

~~~java
List<Integer> smallest = numbers.stream()
    .sorted()
    .limit(10)
    .toList();
~~~

`sorted()` is a stateful operation that may buffer data to sort the entire source; do not assume `limit(10)` makes sorting use only \(O(10)\) memory. On large datasets needing top-k, a **bounded priority queue of size k** can beat sorting everything:

~~~java
import java.util.Collections;
import java.util.PriorityQueue;

static List<Integer> smallestK(List<Integer> values, int k) {
    if (k < 0) {
        throw new IllegalArgumentException("k < 0");
    }
    if (k == 0) {
        return List.of();
    }

    PriorityQueue<Integer> maxHeap =
        new PriorityQueue<>(Collections.reverseOrder());

    for (int value : values) {
        if (maxHeap.size() < k) {
            maxHeap.add(value);
        } else if (value < maxHeap.peek()) {
            maxHeap.poll();
            maxHeap.add(value);
        }
    }

    return maxHeap.stream().sorted().toList();
}
~~~

For \(n\) elements and \(k\le n\), the heap algorithm achieves \(O(n\log k)\) time plus \(O(k\log k)\) final sort and \(O(k)\) heap space. That pays off when \(k\ll n\). That does not mean Stream **cannot** implement top-k; you can write a custom collector/algorithm. The question is **which algorithmic model is clearer and fits the cost**.

## 21. Primitive Streams and Boxing: A Performance Consideration

~~~java
int sum = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

`IntStream` uses primitive integers for specialized numeric operations, reducing boxing/unboxing compared to keeping everything in `Stream<Integer>`. Loop over `int[]`:

~~~java
static long sumArray(int[] values) {
    long total = 0L;
    for (int value : values) {
        total += value;
    }
    return total;
}
~~~

To avoid boxing with a Stream over `int[]`:

~~~java
import java.util.Arrays;

static long sumArrayStream(int[] values) {
    return Arrays.stream(values)
        .asLongStream()
        .sum();
}
~~~

Both use `long` to accumulate; still check overflow requirements if counts/values are huge. Never claim loops are **always faster** than primitive Streams or vice versa: JIT, JDK version, dataset size, CPU, code hotness, and data structures all influence speed.

### Measure Instead of Debating by Intuition

When deciding for performance:

- Build benchmarks with warm-up and steady-state measurement; in Java typically **JMH**.
- Avoid drawing conclusions from a single `System.nanoTime()` call.
- Verify both implementations perform **the exact same work and produce the same results**.
- Track throughput, latency, allocations, GC, and CPU usage.
- Measure at realistic data sizes and distributions, not just 10-element lists.

**Clarity** usually outweighs tiny differences unless evidence shows a hot path.

## 22. Refactoring Loops to Streams at the Right Time

Look at a pure **filter-then-transform** loop:

~~~java
static List<String> normalizePositiveLabels(
    List<Label> labels
) {
    List<String> result = new ArrayList<>();
    for (Label label : labels) {
        if (label.count() > 0) {
            result.add(label.name().trim().toUpperCase());
        }
    }
    return List.copyOf(result);
}

record Label(String name, int count) {}
~~~

Grounded refactoring steps:

1. Identify **source**: `labels`.
2. Identify **filter**: `count > 0`.
3. Identify **mapping**: normalize name.
4. Identify **final result**: unmodifiable list preserving encounter order.

~~~java
static List<String> normalizePositiveLabelsStream(
    List<Label> labels
) {
    return labels.stream()
        .filter(label -> label.count() > 0)
        .map(label -> label.name().trim().toUpperCase())
        .toList();
}
~~~

Both match on contract-valid inputs. Yet to guarantee **observable equivalence**, check:

- `toUpperCase()` uses the default locale in Java; for locale-independent normalization, specify `toUpperCase(Locale.ROOT)` or an explicit business locale.
- If `name()` can be `null`, both throw `NullPointerException`; should it be validated or treated as missing data?
- If the mutable source is modified concurrently, both need clear concurrency contracts.
- `Stream.toList()` permits `null`, while `List.copyOf` rejects `null`; here `trim` ensures non-null output, yet general refactorings must check this.

**Good refactoring process:** verify values, ordering, exceptions, side effects, and output unmutability; then test edge cases.

## 23. Refactoring Streams to Loops When Intent Is Obscured

Suppose a pipeline mixes nested `Optional`s, error catching, and notifications:

~~~java
// Design smell worth revisiting:
// input.stream()
//     .map(this::parseMayFail)
//     .peek(this::log)
//     .filter(...)
//     .flatMap(...)
//     .collect(...)
~~~

The problem is not having many operators, but that **readers cannot tell which branch represents errors, which skips data, and when side effects execute**.

Ways to improve:

- Where possible, extract `parseMayFail` into a **pure function returning a result type** such as `Result`.
- Move `log` or writes to an **explicit orchestration boundary**.
- If logic involves multiple intermediate states or error types to accumulate, use a loop with well-named variables and explicit branches.
- If after extracting logic, the remainder is cleanly `filter/map/toList`, keep a Stream for that part.

You do not need to “pick one style for the whole method”. Use a loop for complex control flow, and a Stream to aggregate over normalized results.

## 24. Typical Pattern: Combining Both Styles

An ingestion workflow has two stages:

1. **Read and validate each line**, recording errors with line numbers.
2. **Aggregate valid records** by product SKU.

Stage 1 uses a loop (like `importPrices` in Section 12); Stage 2 can use a Stream:

~~~java
import java.util.Map;
import java.util.stream.Collectors;

static Map<String, Long> totalBySku(ImportReport report) {
    return report.accepted().stream()
        .collect(Collectors.groupingBy(
            ParsedPrice::sku,
            Collectors.summingLong(ParsedPrice::cents)
        ));
}
~~~

Thus within one clean design:

- **Loop** expresses input control flow, error branches, and line positions.
- **Stream** expresses aggregation over normalized data.
- **Record** models results, with lists copied at boundaries.

There is no conflict with functional programming. **Clear boundaries between computation and effects** are what unlock reasoning and reuse.

## 25. A Practical Decision Flowchart

~~~mermaid
flowchart TD
    A["Need to process a collection/sequence"] --> B{"Primary intent is transform/aggregate?"}
    B -- "Yes" --> C{"Can callbacks be pure and non-interfering?"}
    C -- "Yes" --> D["Consider Stream: filter/map/collect/reduce"]
    C -- "No" --> E["Isolate effects to boundary or use explicit loop"]
    B -- "No" --> F{"State machine, multi-branching, or positions?"}
    F -- "Yes" --> G["Prefer loop or parser/state machine"]
    F -- "No" --> H["Compare two small versions"]
    D --> I{"I/O source or huge dataset?"}
    I -- "Yes" --> J["Check close, laziness, memory, and benchmark"]
    I -- "No" --> K["Pick the easier version to read/test"]
    E --> K
    G --> K
    H --> K
    J --> K
~~~

This flowchart is not an immutable law of Java; it is a **decision-making workflow**. Whenever Stream code starts demanding shared mutable state, external counters, or special exceptions just to escape `forEach`, take it as a signal to reconsider the abstraction level.

## 26. Common Anti-Patterns

| Anti-pattern | Problem | Better alternative |
|---|---|---|
| `stream().forEach(...)` just to run a simple action | No transformation benefit; cannot use `break` | Direct loop |
| `peek` used for business updates | Callback may not run as expected | Contracted effects at boundaries |
| `map` mutating an external list before `count` | Optimization may skip mapper | Collect results with `toList`/collector |
| Shared `ArrayList` inside parallel `forEach` | Data race and lost elements | Collector or sequential loop |
| `sorted().limit(k)` on huge sources just for top-k | May materialize/sort all elements | Bounded heap of size k if appropriate |
| `List.get(i)` on `LinkedList` inside loop or IntStream | Expensive indexed access | Sequential iterator |
| Converting `IOException` to `RuntimeException` just to use `map` | Loses checked-exception contract | Loop or intentional `Result`/adapter |
| Returning I/O Stream after `try` already closed | Lazy computation uses an expired resource | Consume in scope or transfer ownership |
| Assuming Streams are always faster than loops | Performance depends on workload/JVM | Measure with JMH and profiling |
| Assuming loops are always impure | Local mutation can be unobservable | Evaluate input/output contract |
| Unreadable pipeline with deeply nested lambdas | Business intent obscured | Extract named functions or choose a loop |
| Manual loop for standard grouping | Boilerplate obscures intent | `groupingBy` or named collector |

## 27. Testing Two Implementations Against the Same Contract

When replacing a loop with a Stream or vice versa, use **differential tests** to confirm outputs match:

~~~java
import java.util.List;

static void verifyEquivalent() {
    List<List<Integer>> cases = List.of(
        List.of(),
        List.of(-1, 0, 2),
        List.of(1, 2, 3, 4),
        List.of(9, 9, -9)
    );

    for (List<Integer> input : cases) {
        long loopResult = sumPositive(input);
        long streamResult = sumPositiveStream(input);
        assert loopResult == streamResult;
    }
}
~~~

Testing sample cases does not prove equivalence across **all** inputs, yet catches refactoring bugs quickly. For limit/count/grouping problems, also check:

- Empty lists, single elements, duplicate values.
- Multiple items sharing a key and tie-break order.
- Negative numbers, `0`, boundary values, integer overflow.
- Inputs containing `null` when permitted by contract.
- Immutability of input data and output lists.
- Short-circuiting conditions without accidentally running extra I/O.
- Resource closure on success, exception, and early termination.
- For parallel streams, test output properties rather than callback schedules.

### Structural Review Questions to Pick the Right Expression

A helpful code-review check is asking someone else:

1. “What does this method return if no element matches?”
2. “In a failure scenario, which side effects already ran?”
3. “If the source has one million items, does it hold everything in memory?”
4. “Can it stop as soon as enough results are found?”
5. “When adding a new business branch, which code is easier to maintain?”

If reading operation names alone answers those questions, Stream is helping. If you must trace hidden state across multiple callbacks, split the problem or use a loop.

## 28. Practice Exercises

**Exercise 1 — Choosing syntax.** You need valid emails, lowercased and sorted. Do you prefer a Stream or a loop? State conditions for the processing method to be pure.

**Exercise 2 — Can a loop be pure?** A method uses a local `sum` variable and `for` loop to sum positive numbers without mutating inputs or external state. Can this be a pure function? Why?

**Exercise 3 — `forEach` mistake.** A method must stop completely upon seeing `STOP`. Should you use `stream().forEach(...)` with `return` inside the lambda? State the right approach.

**Exercise 4 — Finding the first element.** Write two ways to find the first even number in a `List<Integer>`: one loop, one `filter(...).findFirst()`. Under what conditions are they equivalent?

**Exercise 5 — State machine.** Count strings enclosed between `[` and `]` while reporting errors at invalid bracket positions. Why is an indexed loop usually clearer than `stream().filter().map()`?

**Exercise 6 — Multiple outputs.** Import `sku,price` lines into two groups: valid records and line-numbered errors. State the benefits of a loop, and how `Result` would organize it as a pipeline.

**Exercise 7 — Peek and laziness.** Why must `peek` never emit mandatory events before `count()`? Propose an alternative design.

**Exercise 8 — Top-k.** With \(n\) records and \(k\ll n\), compare `sorted().limit(k)` against a k-element heap algorithm. How do expected time and space complexities differ?

**Exercise 9 — Checked exceptions.** `Files.readString(path)` can throw `IOException`. Why can't `paths.stream().map(Files::readString)` work directly with standard `Function`? When is a loop a good choice?

**Exercise 10 — Resource sources.** Why is returning a `Stream<String>` created from `Files.lines` inside `try-with-resources` broken? How should the API be designed?

**Exercise 11 — Parallelism.** Is `numbers.parallelStream().forEach(sharedList::add)` safe if `sharedList` is an `ArrayList`? Rewrite it to collect results in encounter order.

**Exercise 12 — Numeric comparison.** `Stream<Integer>`, `IntStream`, and `int[]` loops can differ in boxing and allocations. Can we conclude one is always fastest? State a verification method.

**Exercise 13 — Intentional refactoring.** Write a Stream equivalent to a loop filtering `Label.count() > 0` and normalizing `Label.name()`. Beyond sample outputs, which contracts must you check?

**Exercise 14 — Combining both styles.** A workflow parses error-prone CSVs and then groups valid records by `sku`. Split responsibilities among loop, record, and Stream.

**Exercise 15 — Correctness testing.** Design at least five test cases when converting a loop into a Stream using `distinct()`, `sorted()`, and `limit(3)`.

### Suggested Answers

1. Usually prefer Stream for **filter → normalize → sort → collect**. Pure if inputs/rules are immutable, no I/O or external writes occur, and email/locale rules are explicit.
2. **Yes.** Mutating `sum` is strictly local state unobservable from outside; given stable inputs in domain, output is deterministic.
3. **No.** `return` inside a lambda exits only that lambda invocation. Use a loop with `break`/`return`, or a Stream with `takeWhile`/`findFirst` if it expresses the exact intent.
4. Loop iterating and returning `Optional.of(n)`, else `Optional.empty()`; Stream `filter(n -> n % 2 == 0).findFirst()`. Equivalent for ordered sources, valid elements, and pure predicates.
5. The algorithm tracks inside/outside state, current position, and invalid bracket errors. A loop expresses state transitions and exceptions directly instead of hiding mutable state in callbacks.
6. A loop handles `lineNumber`, multiple `continue`s, and two local lists cleanly. Alternatively parse each line into `Result<ParsedPrice, RowError>` and collect/partition without shared mutable state.
7. `peek` is intermediate and may skip running when terminal ops optimize. Place effects at a separate boundary with explicit call counts; compute data via pipeline, then execute effects cleanly.
8. `sorted().limit(k)` generally sorts all elements in \(O(n\log n)\), retaining many items. A bounded heap of size `k` achieves \(O(n\log k + k\log k)\) time and \(O(k)\) space.
9. `Function.apply` declares no checked `IOException`. A loop with `throws IOException` exposes errors directly; or write a `Result` adapter if unifying a pipeline.
10. Lazy pipeline has not consumed data yet, while the file closed upon exiting `try`. Consume inside scope, return materialized data, or transfer open-source ownership with `close` responsibility.
11. **Unsafe** due to race condition. Use `numbers.parallelStream().map(f).toList()` with a pure mapper; on an ordered `List` source, `toList` preserves encounter order.
12. No. Benchmark on realistic workloads (JMH), accounting for JIT, boxing, allocations, GC, data sizes, and source types.
13. `labels.stream().filter(l -> l.count() > 0).map(l -> l.name().trim().toUpperCase()).toList()`. Verify ordering, nulls, locale, output list mutability, exceptions, side effects, and mutable data.
14. Loop handles line validation and line-numbered errors; record stores `accepted/errors` snapshot; Stream aggregates via `accepted.stream().collect(groupingBy(...))`.
15. Examples: empty source; heavy duplicates; fewer than 3 unique values; unsorted mixed negative/positive bounds; ties; placing `limit(3)` before vs. after `sorted` to confirm intent. Verify exact order and unmutated input.

## 29. Stream vs. Loop Selection Checklist

1. **Core intent:** Is it data transformation/aggregation or a multi-step control algorithm?
2. **Input:** Ordered collection, I/O source, infinite generator, one-shot iterator, or index-heavy structure?
3. **Purity:** Are callbacks stateless and non-interfering, with no effects outside pipeline results?
4. **Exits:** Are `break`, `continue`, multiple `return`s, short-circuiting, or distinct error types needed?
5. **State:** State machine, previous/current pairing, multiple accumulators, or simple `filter/map/reduce`?
6. **Exceptions:** Are there checked exceptions to preserve or per-element contextual errors?
7. **Resource lifecycle:** Who opens/closes; any risk of returning a lazy stream after source closure?
8. **Clarity:** Can a teammate grasp the goal in 30 seconds without tracing hidden state in callbacks?
9. **Ordering:** Do encounter order, comparators, tie-breaking, and action order matter?
10. **Memory:** Do `sorted`/`distinct`/`toList` inflate memory vs. line-by-line processing?
11. **Performance:** Is there evidence of a hot path; were primitive streams used where appropriate and benchmarked fairly?
12. **Concurrency:** Any shared mutable state in parallel streams or concurrent source mutation?
13. **Output:** Mutable collection, unmodifiable snapshot, Map with merge policy, or dual result sets?
14. **Testing:** Checked values, ordering, errors, nulls, empty sources, early exits, and side effects?
15. **Maintainability:** When adding a new business rule, which design extends with lower risk?

**Conclusion:** Choose **Streams** when the problem is primarily a **data-transformation and aggregation pipeline**, callbacks act as independent functions, and the terminal operation cleanly expresses the desired result. Choose **loops** when **state control, step-by-step error handling, positional dependencies, resource lifecycles, or multiple exit paths** are central to the algorithm. Both styles work well together within one system: **a loop with encapsulated local mutation can still belong to a pure function**, whereas a Stream hiding side effects is not good functional design. The ultimate standard is **correctness, clear effect boundaries, ease of reasoning, readability, and real performance evidence**.
