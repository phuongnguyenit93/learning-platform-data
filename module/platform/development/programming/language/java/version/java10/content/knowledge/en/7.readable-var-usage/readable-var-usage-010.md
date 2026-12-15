# Java 10 — Establishing `var` Usage Conventions Based on Readability and Maintainability

## Objectives and Scope

`var` was introduced in **Java 10** (JEP 286) to infer **local variable types** from initializer expressions. It can eliminate repetitive type declarations and make variable names stand out, yet if overused it hides information needed to understand or maintain source code.

This lesson proposes a **practical convention suitable for a team's coding standards document**, grounded in principles that still apply to modern Java. This is a **suggested convention**, not a mandatory rule of the Java Language Specification or a claim that there is one "correct" `var` percentage for every project.

**Core principle:** use `var` when a reader can understand the variable's role and required type from **the variable name, initializer, and a few nearby lines of context**, even when reviewing code outside an IDE. Keep explicit types when they communicate information the initializer does not clearly show, or when the type is an important part of the design.

After studying this lesson, you will be able to:
1. Establish consistent criteria for choosing `var` or an explicit type declaration.
2. Spot issues with variable names, usage scope, generic types, numeric literals, and implementation coupling.
3. Evaluate changes when refactoring initializers so you do not distort type meaning or behavior.
4. Handle special cases: loops, `try-with-resources`, streams, factories, lambdas, and method references.
5. Apply a practical checklist in pull requests and explain decisions to teammates.

## 1. Technical Foundation: What Does `var` Do and Not Do?

Example:

```java
var name = "An";                          // String
var count = 3;                            // int
var names = java.util.List.of("An", "Lan"); // List<String>
```

These are **illustrative lines placed inside a method**. The compiler infers the type **at compile time**, then checks method calls and assignments against that static type. `var` does not turn Java into a dynamically typed language; declaring `var count = 3;` does not allow writing `count = "three";` later.

`var` works in valid local-variable contexts, including blocks, `for` loop variable declarations, enhanced `for` variables, and resource declarations in `try-with-resources`. In Java 10, it **does not** replace field types, regular method parameters, or method return types. Using `var` in **lambda parameters** was added in Java 11, follows its own rules, and does not change the local-variable type selection criteria in this lesson.

Several invalid forms:

```java
var missing;            // No initializer
var nothing = null;     // Cannot infer a type from null
var transform = x -> x; // Standalone lambda lacks a functional-interface target type
var method = String::trim; // Standalone method reference lacks a target type
```

**Convention 0:** only consider `var` after the statement is valid per language rules. Invalid examples cannot be "fixed" by a style rule.

## 2. Proposed Convention — Six Guiding Principles

### Q1. Prioritize Maintainer Readability

A line using `var` passes muster when a reader can quickly answer:

- What **data or role** does the variable represent?
- What kinds of subsequent operations are valid?
- Is any important type information being hidden?
- Does the reader have to open a method definition or hover in an IDE **just to know what the variable is**?

Compare:

```java
var x = service.fetch(id);          // Hard to guess what x is or what fetch returns

OrderSummary summary = service.fetch(id); // Type meaning is clearer
```

This is an illustrative snippet; `service`, `id`, and `OrderSummary` are assumed to be declared. With a better-named API, `var summary = service.fetchSummary(id);` **might** already be clear enough. Conventions should evaluate both variable naming and API design, not merely count `var` occurrences.

### Q2. Omit the Type Only When the Initializer Carries Strong Information

Well-suited cases:

```java
var buffer = new StringBuilder();
var nameCounts = new java.util.HashMap<String, Integer>();
var names = java.util.List.of("An", "Lan");
```

The type appears in `new ...` or can be readily deduced from the `List.of(...)` factory and input values. Writing `StringBuilder buffer = new StringBuilder();` usually just repeats information.

Cases requiring careful judgment:

```java
var result = repository.find(id);
var value = processor.execute(command);
var data = parse(input);
```

Without reading the method contract, a reviewer struggles to tell whether `result` is `Optional<Order>`, `Order`, `Map`, or something else. You can use an explicit type or improve method/variable names; the choice depends on actual context.

### Q3. Variable Names Must Convey Business Meaning

Avoid vague names like `x`, `data`, `obj`, `tmp`, `res`, especially with `var`. Choose names reflecting **role**: `activeCustomers`, `priceBySku`, `unpaidInvoices`, `timeoutMillis`, `validatedToken`.

Example:

```java
var data = fetchOrders(customerId);              // Low information
var pendingOrders = fetchPendingOrders(customerId); // Better if matching the contract
```

Only rely on renaming to make `var` helpful **when the method return and context are genuinely clear**. Do not stuff entire type names into variable names like `arrayListOfOrderEntities` just to compensate for missing types.

### Q4. Keep Variable Scope Short; Declare Near Use

A variable declared at the top of a method and used dozens of lines later makes tracing back to its initializer hard. Place declarations near first use; split long methods into steps with clear responsibilities.

Example:

```java
for (var customer : customers) {
    var normalizedName = customer.name().strip();
    System.out.println(normalizedName);
}
```

This illustrative snippet assumes `customers` holds objects whose `name()` returns `String`. The short loop lets readers grasp the element type and variable purpose immediately.

Conversely, if a variable carries state across many branches, transformations, or pages of code, keeping an explicit type can help. Still, a better fix is often **reducing scope and complexity** before deciding to replace `var` with an explicit type.

### Q5. Keep Explicit Types When They Convey Design Information

Details worth stating directly on the left-hand side include:
- An interface or abstraction the code intentionally depends on (`List` instead of `ArrayList`, `Map` instead of `HashMap`).
- An important generic type when an initializer is ambiguous or would be inferred too broadly.
- A numeric type mandated by protocol/unit (`long`, `byte`, `BigDecimal`) when the literal does not make it obvious.
- A domain type central to business logic (`Money`, `OrderId`, `Optional<Customer>`), especially when the returning method name is unclear.

Example:

```java
List<String> names = new ArrayList<>();    // Emphasizes the List<String> contract
var names2 = new ArrayList<String>();     // Inferred type: ArrayList<String>
```

Both are valid with `List` and `ArrayList` imported. Which to pick depends on readability goals and whether coupling to the implementation matters. **No Java rule forces local variables to always use interface types**; the question is whether implementation coupling is a concern in that scope.

### Q6. Accept Mixing `var` and Explicit Types Within One Method

Do not impose rules like "every local variable must use `var`" or "no variable may use `var`." Consistency is valuable when applying the same criteria to similar situations, **not** making every line look identical.

```java
var names = List.of("Lan", "An");       // Factory + values are clear enough
Map<String, Integer> agesByName = loadAges(); // Generic contract matters
var adults = names.stream()
        .filter(name -> agesByName.getOrDefault(name, 0) >= 18)
        .toList();
```

This is an **illustrative code snippet**, assuming `import java.util.List;`, `java.util.Map;`, and a valid `loadAges()`. `Stream.toList()` is a Java 16+ API, appropriate when the project targets Java 17+. It did not exist in Java 10; when targeting Java 10, use an appropriate collector or an API available in that version.

## 3. Decision Table for Code Reviews

| Situation | Recommended Convention | Reason |
|---|---|---|
| `new StringBuilder()` or constructor clearly stating the type | Usually use `var` | Right-hand side has sufficient info; avoids word repetition |
| `List.of("A", "B")`, `Map.of(...)` with clear elements | Usually use `var` | Interface and generic arguments are easy to deduce |
| Enhanced `for` iterating over a known-type collection | Usually use `var` if variable name is clear | Element type comes from the collection; short scope |
| `try (var reader = Files.newBufferedReader(path))` | Can use `var` | Initializer states the resource type |
| `service.execute(request)` returning a non-obvious type | Prefer explicit type or clearer API name | Avoids forcing readers to jump to definitions |
| `new ArrayList<>()` lacking generic context | Do not use plain `var` like this | Can infer `ArrayList<Object>` |
| Integer literal `1` when `long` or `byte` is needed | Declare explicitly or use a suffixed literal | `var` may infer an unintended type |
| Code needing to expose an interface/contract | Consider an explicit type | Prevents accidental coupling to an implementation |
| Variable used only in the next few lines | `var` is usually more suitable | Easy to follow from local context |
| Variable across many branches with a long lifetime | Revisit design; usually keep type explicit | Hard to trace back to initializer and type |
| Standalone lambda/method reference after `=` | Needs an explicit functional interface type | Lambdas/references receive no target type from `var` |
| Fields, method parameters, and return types | Use valid explicit type declarations | Local `var` does not apply here |

The rows describe **style recommendations**, except for rows constrained by Java syntax. Exceptions should have a reason rather than mechanical enforcement.

## 4. Generic Pitfalls: `var` Combined with Diamond and Empty Factories

This is one of the highest-impact maintainability pitfalls.

```java
// Likely to diverge from intent: no target type for diamond.
var items = new ArrayList<>();       // Typically infers ArrayList<Object>
items.add("An");
items.add(123);                      // Still valid because elements are Object

// Expressing intent to store Strings:
var names = new ArrayList<String>(); // ArrayList<String>
List<String> moreNames = new ArrayList<>(); // List<String>

// Empty factories also require attention to target types:
var empty = List.of();               // List<Object>
List<String> typedEmpty = List.of(); // List<String>
```

These snippets require importing `java.util.ArrayList` and `java.util.List`. In `var items = new ArrayList<>();`, if the constructor provides insufficient context, the generic can infer `Object`. Afterward, adding a `String` element **does not** change the type parameter to `String`.

**Convention:** when using `var` with a generic constructor, write the type argument on the right-hand side if it cannot be accurately inferred from constructor arguments. For empty generic factories, consider declaring the type on the left or using a type witness (`List.<String>of()`). Do not patch it simply by adding an unnecessary cast.

Another case: `var copy = new ArrayList<>(existingNames);` **can** infer `String` when `existingNames` already has type `Collection<String>` and the constructor provides matching context. Always inspect the actual type rather than assuming every `<>` is wrong.

## 5. Numbers, Boxing, and Units: Do Not Hide Critical Types

`var` infers from the **type of the initializer expression**, not from the type the author intends to use later.

```java
var retries = 3;          // int
var timeoutMillis = 1500L; // long
var ratio = 1.5;          // double
var probability = 0.5f;   // float
```

By default, an unsuffixed integer literal is `int` when within range; a literal with `L` is `long`. If an API, measurement unit, or calculation requires a specific type, write it so that type is clearly expressed.

```java
long durationMillis = 1000;  // Clear long contract
var durationNanos = 1000L;   // Also long, clear via suffix
byte flags = 0;              // byte, not int
```

**Convention:** include **unit** information in variable names (`timeoutMillis`, `sizeBytes`) and match the type to the contract. Do not change `long durationMillis = 1000;` to `var durationMillis = 1000;` if it silently turns the type into `int`. For monetary amounts, consider `BigDecimal` and appropriate construction rather than defaulting to `double`.

## 6. Abstraction and Risks When Refactoring Initializers

In Java, `var` can infer a concrete implementation type:

```java
var queue = new ArrayDeque<String>(); // ArrayDeque<String>
Deque<String> abstraction = new ArrayDeque<>(); // Deque<String>
```

Both are valid with `java.util.ArrayDeque` and `Deque` imported. `queue` exposes `ArrayDeque`-specific members; `abstraction` uses only the `Deque` API. If code needs to clearly avoid implementation coupling, consider typing as `Deque<String>`. In short blocks, `var` is often fine if the operations are common and concrete coupling poses no risk.

**Point to check in pull requests:** editing an initializer can silently change **the inferred type**, even though the `var` declaration itself looks unchanged.

Illustrative example of semantic change:

```java
var userIds = new ArrayList<String>();
userIds.add("u2");
userIds.add("u1");
for (var userId : userIds) {
    // Iteration order follows insertion order.
}
```

If `new ArrayList<String>()` is later replaced with a `Set` that does not guarantee iteration order, the algorithm's output can change even though every called method still compiles. The defect here is **a broken ordering contract**, not `var` breaking type safety.

**Convention:** when refactoring a `var` variable's initializer, reviewers should compare:
1. Old and new static types;
2. Generic types, mutability, `null` support, iteration order;
3. Subsequent method calls on later lines;
4. Tests for behaviors relying on the collection or implementation.

If a type represents an architectural decision, state it explicitly via an interface/class or a method with a named return type.

## 7. Using `var` to Improve Readability of Streams or Long Call Chains

An unreadable pipeline does not magically become clear just by replacing types with `var`. However, naming intermediate results often improves maintainability.

Example (snippet inside a method; `orders` is a list of objects with `isPaid()` and `total()`):

```java
var paidOrders = orders.stream()
        .filter(Order::isPaid)
        .toList();

var totalPaid = paidOrders.stream()
        .map(Order::total)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
```

This sample requires `Order` and `BigDecimal` declarations/imports and a Java 16+ environment due to `Stream.toList()`; it illustrates **modern code organization**, not that `Stream.toList()` existed in Java 10.

If `totalPaid` is still too vague regarding currency unit or meaning, writing `BigDecimal totalPaid = ...` can make the snippet clearer. When steps are well named, repeating full generic types for intermediate results can obscure what matters.

**Convention:** prioritize **variable names reflecting business outcomes** and split pipelines at meaningful boundaries; do not add intermediate variables merely because `var` is available.

## 8. Loop Variables and Resources

### 8.1. Enhanced `for`

```java
var names = List.of("An", "Lan");
for (var name : names) {
    System.out.println(name);
}
```

This snippet is valid inside a method if `List` is imported. The element type is inferred from the collection and readers see the context right on the loop. When iterating over `Map.Entry` with verbose generics, `var entry` can also reduce visual noise:

```java
for (var entry : counts.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

The second snippet assumes `counts` is a `Map` with clear type parameters. Do not shorten `entry` to `e` if it hurts readability in a long loop.

### 8.2. `try-with-resources`

When the resource type is clearly visible on the right-hand side, `var` helps:

```java
try (var reader = Files.newBufferedReader(path)) {
    System.out.println(reader.readLine());
}
```

This snippet requires `import java.nio.file.Files;` and a `Path` variable `path`, inside a method handling/declaring `IOException` appropriately. `reader` is inferred as `BufferedReader` and closed automatically after the block.

**Convention:** `var` does not alter resource-closing responsibilities. If an API returns a resource-backed `Stream`, you must still manage its lifecycle and close it properly. Do not use `var` to obscure ownership or side effects.

## 9. Do Not Confuse `var` and Lambdas: Two Different Inference Rules

Lambdas and method references are **poly expressions** that need a **target functional interface**. They cannot be assigned directly to a `var` variable when no target exists:

```java
var operation = x -> x + 1; // Invalid: lambda lacks target type
var trim = String::trim;    // Invalid: method reference lacks target type
```

Clear form:

```java
IntUnaryOperator increment = x -> x + 1;
UnaryOperator<String> trim = String::trim;
```

Requires importing `java.util.function.IntUnaryOperator` and `UnaryOperator`. If a method accepts a functional interface argument, a target type already exists inside that call, so you **can** use `var` for the **call result**:

```java
var cleaned = names.stream()
        .map(String::strip)
        .toList();
```

`names` is assumed to be `List<String>`, targeting JDK 17+. The compiler gets a target for `String::strip` from `Stream.map`, while `var cleaned` infers its type from `toList()`.

**Java 11**'s `(var x) -> ...` syntax is solely for declaring lambda parameters; it does **not** mean `var operation = (var x) -> ...;` is allowed without a target interface.

## 10. Complete Practical Example on Java 17+

File: **`VarConventionDemo.java`**. This example deliberately combines `var` with explicit declarations per the conventions. `List.of` (Java 9), `var` (Java 10), `String.strip` (Java 11), and `Stream.toList` (Java 16) are stable APIs/syntax usable when targeting Java 17.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class VarConventionDemo {

    static List<String> activeNames() {
        return List.of(" Lan ", " An ", " Minh ");
    }

    static Map<String, Integer> buildLengths(List<String> source) {
        // Constructor states full generic types, so var is appropriate.
        var result = new LinkedHashMap<String, Integer>();

        // Variable names and usage scope are both short and clear.
        for (var rawName : source) {
            var name = rawName.strip();
            result.put(name, name.length());
        }
        return result;
    }

    public static void main(String[] args) {
        var names = activeNames();

        // State Map<String, Integer> contract explicitly when the API result matters.
        Map<String, Integer> lengthByName = buildLengths(names);

        // Name the stream result; List<String> is inferred.
        var cleanedNames = names.stream()
                .map(String::strip)
                .toList();

        // Intentionally state long and unit to avoid accidental type change.
        long timeoutMillis = 1500L;

        // final prevents reference reassignment without altering inferred type.
        final var firstName = names.get(0).strip();

        // Explicit generic argument, avoiding ArrayList<Object>.
        var mutableNames = new ArrayList<String>();
        mutableNames.add(firstName);

        System.out.println("first=" + firstName);
        System.out.println("lengths=" + lengthByName);
        System.out.println("clean=" + cleanedNames);
        System.out.println("timeoutMillis=" + timeoutMillis);
        System.out.println("mutable=" + mutableNames);
    }
}
```

Compile and run commands:

```bash
javac --release 17 VarConventionDemo.java
java VarConventionDemo
```

Stdout:

```text
first=Lan
lengths={Lan=3, An=2, Minh=4}
clean=[Lan, An, Minh]
timeoutMillis=1500
mutable=[Lan]
```

Analysis:

1. `activeNames()` returns `List<String>`; `var names` receives this static type. The method and variable names help readers understand the data.
2. `buildLengths()` has a clear return type in its API; `lengthByName` is declared as `Map<String, Integer>` to emphasize the name-to-length map contract, though `var` would also work if context is clear enough.
3. `var result = new LinkedHashMap<String, Integer>()` avoids repeating the type on both sides without **losing generic types**; using `LinkedHashMap` also ensures output prints in insertion order.
4. `var rawName` and `var name` live within a short loop and are easy to follow.
5. `var cleanedNames` uses stable stream APIs on Java 17; the return type is clear from the `toList()` chain and source data.
6. `long timeoutMillis` expresses an important numeric type and unit; `final var firstName` shows `final` works with type inference without making the object immutable.
7. `var mutableNames = new ArrayList<String>()` supplies a concrete type argument, avoiding the `Object` pitfall.

### 10.1. Small Program to Verify Generic Inference

File: **`TypeInferenceDemo.java`**:

```java
import java.util.ArrayList;

public class TypeInferenceDemo {
    public static void main(String[] args) {
        var broad = new ArrayList<>();
        broad.add("one");
        broad.add(2);

        var typed = new ArrayList<String>();
        typed.add("one");

        int count = typed.size();
        long total = 1L;

        System.out.println("broad=" + broad);
        System.out.println("typed=" + typed);
        System.out.println("count=" + count);
        System.out.println("total=" + total);
    }
}
```

```bash
javac --release 17 TypeInferenceDemo.java
java TypeInferenceDemo
```

```text
broad=[one, 2]
typed=[one]
count=1
total=1
```

Key takeaway: `broad` has type `ArrayList<Object>`, so both a string and a number are accepted. This is an example that **compiles cleanly yet diverges easily from design intent**; use `typed` to constrain element types. Not every `var` issue triggers an immediate compile error when information is missing.

## 11. Bringing Conventions into a Project: Adoptable Policy Excerpt

This is a **proposed team convention template**. You can copy this section into your coding standards document once the team agrees:

> **Local-variable type inference (`var`):** We use `var` for local variables when the initializer or surrounding types let a reader understand the value's type and variable role right within the same block of code. Variable names must be meaningful and usage scope should be short. We write explicit types when the type is an important contract, when the initializer is ambiguous, or when generic/numeric inference could diverge from intent. When switching to `var`, check inferred types, mutability, called APIs, and refactor impact. Do not enforce a `var` quota or refactor purely for "visual uniformity"; style changes must serve readability and maintainability.

To roll this out effectively, a team can align on:

- **Level 1 — Always check validity:** use `var` only in Java-supported contexts; reject `null` initializers, targetless lambdas/method references, or uninitialized declarations.
- **Level 2 — Check type semantics:** generics and numerics must infer as required, avoiding unintended `Object` or `int`.
- **Level 3 — Evaluate readability:** variable name, initializer, scope, and type info reviewers need to see.
- **Level 4 — Evaluate maintenance risk:** implementation coupling, contracts, resource lifetimes, and behavior when initializers change.
- **Level 5 — Automate only what is certain:** formatters/linters can flag or suggest types, yet never auto-convert all declarations to `var` if doing so harms comprehension.

These levels are an evaluation sequence, not a mandatory scoring rubric. Teams may accept justified exceptions.

## 12. Pull Request Review Checklist

Use this checklist for **changes with real impact on types or readability**:

- [ ] Does the type inferred from the initializer match intent (including generics, primitives, boxing)?
- [ ] Can readers grasp the variable's role and required type without an IDE or jumping far away?
- [ ] Does the variable name convey business meaning rather than meaningless `x`, `data`, `result`?
- [ ] Is the variable declared close to its use, with a scope short enough to trace back to its initializer?
- [ ] Is any critical type detail (`List`, `Map`, domain value, unit, nullability) being obscured?
- [ ] If the initializer creates a concrete collection, does downstream code rely on specific traits like ordering or mutability?
- [ ] If using diamond or an argumentless generic factory, did the element type infer as `Object`?
- [ ] If an initializer was refactored, have all usages and related tests been reviewed?
- [ ] Are resources properly closed, and do side effects remain clear?
- [ ] Does the change improve code comprehension rather than just saving characters or running automated conversions?

**Example of a helpful review comment:**

> "Here `var users = load()` makes it hard to tell whether `load()` returns `List<User>` or `Optional<List<User>>`. I suggest writing an explicit type or naming the API to reflect the return value, since the code below branches on data presence."

**Example of an ungrounded review comment:**

> "Ban `var` everywhere because Java must declare types."

The goal of conventions is pointing out **where important information is lost or misinferred**, not debating personal preference for short vs. long lines.

## 13. How to Safely Refactor Existing Code

When a team begins adopting `var` in a codebase:

1. Pick **one small method** with obvious initializers, such as `StringBuilder builder = new StringBuilder();`; evaluate whether omitting the type improves clarity.
2. When converting to `var`, confirm the **actual inferred type**: e.g., replace `List<String> names = new ArrayList<>();` with `var names = new ArrayList<String>();` if keeping the type argument; weigh whether shifting from interface to concrete class matters.
3. Check specifically for empty generic factories, numeric literals, overloaded methods, and types that might be upcast/cast.
4. Check variable names and move declarations close to use; introduce `var` only after the code structure is clear enough.
5. Compile against the project's real Java target, e.g., `javac --release 17 ...`; run tests covering generics, collection ordering, and semantics.
6. In PRs, explain why readability improved if changes are significant; do not open giant PRs converting every declaration to `var`.

**Tooling note:** IDE features showing inferred types and `var` conversion hints are helpful, yet reviewers may only view plain text diffs. Conventions should keep diffs understandable without relying on tooltips.

## 14. Common Mistakes and Fixes

| Mistake/Misconception | Cause | Fix |
|---|---|---|
| Thinking `var` is a dynamic type | Confusing type inference with dynamic typing | Remember types are fixed at compile time |
| Always writing `var data = service.run()` | Both variable and method names are too generic | Rename meaningfully, or keep an explicit type |
| `var list = new ArrayList<>()` when `String` is needed | Missing target generic type | `var list = new ArrayList<String>()` or `List<String> list = new ArrayList<>()` |
| `var timeout = 1000` when `long` is needed | Unqualified literal defaults to `int` | `long timeout = 1000` or `var timeout = 1000L` |
| `var x = null` | No type to infer | Declare an explicit type; consider avoiding null where suitable |
| `var callback = x -> x + 1` | Lambda lacks a functional interface target | `IntUnaryOperator callback = x -> x + 1` |
| Forgetting to close a `var` resource | Confusing type inference with lifecycle management | Use `try-with-resources` per the API contract |
| Mechanically converting every variable to `var` | Optimizing character count at the cost of hiding key types | Apply readability criteria case by case |
| Failing to re-check code when changing an initializer | Static type and behavior may change | Compare generics, concrete/interface, ordering, nullability, mutability, and tests |
| Banning `var` outright | Loses benefits of avoiding redundant types and naming intermediate steps | Allow when info is clear on the right-hand side and in the variable name |

## 15. Self-Assessment Exercises (with Answers)

**Exercise 1.** Should you keep the type or use `var` for `StringBuilder builder = new StringBuilder();`?

**Hint:** `var builder = new StringBuilder();` is usually easy to read because the constructor already tells the type; this is a good candidate for `var`.

**Exercise 2.** Why is `var values = new ArrayList<>();` risky when intending to store only `Long` values?

**Answer:** Without data or a generic target to aid inference, the type is typically `ArrayList<Object>`. Use `var values = new ArrayList<Long>();` or `List<Long> values = new ArrayList<>();`.

**Exercise 3.** Does `var seconds = 5;` have type `long`? How do you require `long`?

**Answer:** No, it is `int`. Use `long seconds = 5;` or `var seconds = 5L;`.

**Exercise 4.** Should `var customers = repository.fetch();` be used?

**Answer:** Depends on the API contract and context. If `fetch()` does not convey type and meaning, an explicit type or a more specifically named method can be more maintainable. You cannot decide from `var` syntax alone.

**Exercise 5.** When using `var` in a loop, what factors make code easy to read?

**Answer:** Clear source data type, a meaningful element name, and short scope. For example, `for (var invoice : overdueInvoices)` is clearer than `for (var x : data)`.

**Exercise 6.** A PR changes `var entries = new ArrayList<Entry>();` to `var entries = new HashSet<Entry>();`. If downstream code depends on element insertion order, what should the reviewer flag?

**Answer:** Flag the change from an ordered collection to a set that does not guarantee iteration order. `var` does not cause a direct error, yet it changes the inferred type on the same line without an explicit declaration alerting readers. Ordering behavior tests must be re-examined.

**Exercise 7.** Should a project mandate "at least 70% of local variables must use `var`"?

**Answer:** Any internal rule can be written, yet using a percentage as a quality target is **strongly discouraged**. It incentivizes hard-to-read code just to hit a metric; the right criteria are readability, inferred type accuracy, and maintainability.

## 16. Official Reference Documents

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): description of the Java 10 feature and type inference mechanism.
- [OpenJDK — Local Variable Type Inference: Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide): principles for code reading, variable naming, scope, initializers, generics, and numeric literals. Emphasizes there is no mechanical rule for every place.
- [OpenJDK — Local Variable Type Inference FAQ](https://openjdk.org/projects/amber/guides/lvti-faq): explains `var` is static typing, not dynamic typing; discusses readability tradeoffs.
- [Oracle Java 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): syntactic boundaries and interaction with lambda parameters.
- [Google Java Style Guide](https://google.github.io/styleguide/javaguide.html): additional reference on variable naming, declaration scope, and general conventions; **not** a mandate to always or never use `var`.

**Key Takeaway:** A good `var` convention must **allow choosing explicit types when they help others understand code**, and **allow using `var` when the type is already obvious**, basing decisions on variable names, initializers, scope, generics, semantics, and refactoring risks. No `var` usage percentage can replace reasoned code review.