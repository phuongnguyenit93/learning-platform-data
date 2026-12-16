# Choosing Lambdas, Method References, or Named Methods for Readability

In Java, the same behavior can often be expressed using a **lambda expression**, a **method reference**, or a **named method**. For instance, when stripping leading and trailing whitespace from every string in a list, you can write `s -> s.trim()` or `String::trim`; if you need a complex domain normalization rule, you can extract it into a `normalizeCustomerName` method and pass that method into the pipeline.

The **shortest** syntax is not automatically the **most readable**. In Functional Programming, small transformations should compose cleanly, yet a chain of functions must also communicate **inputs, outputs, business intent, execution order, and side effects**. Good syntactic choices help readers understand *what is happening* without constantly decoding lengthy callbacks or hunting down method definitions.

This lesson belongs to the **Lambdas in Java** chapter, focusing on **readability criteria for choosing among the three representations**, rather than merely syntactic correctness. The content uses Java 8+ examples, explicitly noting cases requiring newer versions. Concepts of pure functions, immutable data, higher-order functions, and composition are applied throughout.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish lambdas, method references, and named methods by **form**, **target type**, and **role**.
2. Recognize the four common method reference categories: `Type::staticMethod`, `object::instanceMethod`, `Type::instanceMethod`, and `Type::new`.
3. Choose lambdas when **adapting arguments or combining short operations**, method references when **forwarding cleanly**, and named methods when **naming a meaningful rule**.
4. Understand semantic differences when refactoring: when the receiver is evaluated, `null`, overloading, capture, exceptions, and side effects.
5. Design readable, testable Stream pipelines, separating data logic from I/O where appropriate.
6. Use a checklist and exercises to evaluate syntactic choices in a real codebase.

## 1. Three Ways to Express a Behavior

Consider a `String → String` normalization that trims whitespace from both ends:

```java
import java.util.function.UnaryOperator;

class TextRules {
    static String normalize(String text) {
        return text.trim();
    }

    static void demo() {
        // 1. Lambda:
        UnaryOperator<String> byLambda = s -> s.trim();

        // 2. Method reference to an instance method via type:
        UnaryOperator<String> byReference = String::trim;

        // 3. Named method, forwarded via reference:
        UnaryOperator<String> byNamedMethod = TextRules::normalize;

        System.out.println(byLambda.apply("  Lan  "));      // Lan
        System.out.println(byReference.apply("  Lan  "));   // Lan
        System.out.println(byNamedMethod.apply("  Lan  ")); // Lan
    }
}
```

All three objects have target type `UnaryOperator<String>`, meaning a function taking a `String` and returning a `String`. What differs is **how intent is expressed**:

| Syntax | What the reader sees immediately | Strengths | Considerations |
|---|---|---|---|
| `s -> s.trim()` | Concrete behavior right at the usage site | Clear argument adaptation; easy to edit short expressions | Duplicates logic if used in multiple places |
| `String::trim` | Library method name | Concise, direct forwarding, minimal syntactic noise | Must know target method; does not express new computation |
| `TextRules::normalize` | Application-domain named intent | Enables reuse, testing, and rule documentation | Reader may need to open the definition |

**There is no absolute ranking** among the three options. An obscure method reference can be less clear than a lambda; a long lambda can bury an important rule that deserves a name.

### 1.1. The Target Type Still Governs Calling Compatibility

In Java, lambdas and method references generally require a **functional interface** as a *target type*: an interface with a single functional abstract method (*single abstract method*, SAM). For instance:

```java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Consumer;

Function<String, Integer> length = String::length;
Predicate<String> empty = String::isEmpty;
Consumer<String> printer = System.out::println;
```

The first two act as value-returning computations; `printer` performs I/O. All three can be written as method references, yet **do not share the same purity**. You must inspect the **type**, **referenced method**, and **usage context**.

## 2. When Should You Use a Lambda?

A lambda expresses behavior inline:

```java
import java.util.function.Predicate;

Predicate<Integer> positive = n -> n > 0;
```

When readers only need to see a short, clear computation, a lambda like this is natural. It avoids naming a one-off method and keeps readers from jumping elsewhere to read the logic.

### 2.1. Short, Single-Purpose Computations

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> numbers = java.util.Arrays.asList(-2, 0, 3, 8);

List<Integer> positives = numbers.stream()
        .filter(n -> n > 0)
        .collect(Collectors.toList());

// positives = [3, 8]
```

The lambda `n -> n > 0` is brief enough not to interrupt reading the pipeline. Extracting a named method `isPositive` can help if the rule is reused widely, yet is unnecessary solely because a project follows functional style.

### 2.2. When Argument Adaptation Is Needed

Method references fit **direct call forwarding**. Yet if you need fixed extra arguments, reordered arguments, or combined results, a lambda is usually clearer:

```java
import java.util.function.Function;

Function<String, String> prefixed =
        code -> "ORD-" + code;

Function<String, Boolean> hasPrefix =
        value -> value.startsWith("ORD-");
```

There is no simple method-reference equivalent here for **fixing** `"ORD-"` while still accepting another string. You could create helper objects or methods, yet doing so just to eliminate a lambda can make code longer and harder to understand.

When two very short steps are needed:

```java
Function<String, String> normalizeCode =
        code -> code.trim().toUpperCase(java.util.Locale.ROOT);
```

The lambda explicitly shows the **order**: `trim` first, then uppercase with a fixed locale. If this rule repeats or carries domain significance, it becomes a candidate for a named method.

### 2.3. When a Short Conditional Expression Is Needed

```java
Function<Integer, String> signLabel = n ->
        n > 0 ? "positive" : n < 0 ? "negative" : "zero";
```

This expression is valid, yet nested ternary conditionals can become hard to read. When logic needs explanation or longer branches, use a block body:

```java
Function<Integer, String> signLabelReadable = n -> {
    if (n > 0) return "positive";
    if (n < 0) return "negative";
    return "zero";
};
```

Or extract a named method `classifySign` if the rule is a domain concept or will be reused.

### 2.4. Do Not Write Long Lambdas Just to Avoid Naming

Anti-example:

```java
List<String> labels = rawCodes.stream()
        .map(code -> {
            String cleaned = code.trim();
            if (cleaned.isEmpty()) {
                return "UNKNOWN";
            }
            String normalized = cleaned.toUpperCase(
                    java.util.Locale.ROOT);
            if (!normalized.startsWith("SKU-")) {
                normalized = "SKU-" + normalized;
            }
            return normalized;
        })
        .collect(java.util.stream.Collectors.toList());
```

Even though syntactically valid if `rawCodes` is a list of strings, too many rules are crammed into `map`. The pipeline's overall structure becomes hard to scan because the reader's eye has to wade through a detailed processing block.

How to improve this is shown in the named-method section: **name meaningful transformations**, rather than turning every one-line expression into a method.

## 3. When Should You Use a Method Reference?

A **method reference** is syntax for creating a functional interface value by pointing to an existing method or constructor. It is especially clear when a lambda only **forwards arguments to that method**.

Equivalent examples in an appropriate context:

```java
import java.util.function.Function;

Function<String, Integer> byLambda = s -> s.length();
Function<String, Integer> byReference = String::length;
```

Read `String::length` as "the length of the input string." It is concise and avoids introducing a variable name `s` that adds no new information.

### 3.1. Four Common Shapes

| Shape | Example | Meaning |
|---|---|---|
| `Type::staticMethod` | `Integer::parseInt` | Calls a static method |
| `object::instanceMethod` | `System.out::println` | Calls on a specific existing object |
| `Type::instanceMethod` | `String::trim` | Receiver object is passed as the first parameter |
| `Type::new` | `ArrayList::new` | Calls constructor to create an object |

Additionally, Java has **array constructor references** like `String[]::new`, commonly used with `IntFunction<String[]>`.

### 3.2. Static Method References

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = Arrays.asList("10", "20", "30");

List<Integer> numbers = source.stream()
        .map(Integer::parseInt)
        .collect(Collectors.toList());

// numbers = [10, 20, 30]
```

`Integer::parseInt` forwards the call `text -> Integer.parseInt(text)`. If a string is invalid, the method can still throw `NumberFormatException`. **Method references do not automatically turn exceptions into `Result` values**.

### 3.3. Method References Bound to a Specific Object

```java
import java.io.PrintStream;
import java.util.function.Consumer;

PrintStream output = System.out;
Consumer<String> printMessage = output::println;

printMessage.accept("Processed");
```

The `output` object is fixed **when creating the reference**. When `accept` is invoked, Java calls `println` on that object.

For the `Consumer<String>` functional interface, the referenced method produces the side effect of writing to the stream. Choose a method reference because the call is clear, **not because you expect it to be purer than a lambda**.

### 3.4. Unbound Instance Method References via Type

```java
import java.util.List;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, Integer> size = String::length;

String clean = trim.apply("  hello  "); // "hello"
int length = size.apply("Java");        // 4
```

In `String::trim`, the receiver of `trim()` is the parameter of `Function.apply`. Therefore:

```java
Function<String, String> sameOperation = s -> s.trim();
```

has the same meaning in this basic example. Multi-parameter cases can also occur:

```java
import java.util.function.BiPredicate;

BiPredicate<String, String> startsWith = String::startsWith;

boolean matched = startsWith.test("ORD-123", "ORD-"); // true
```

The first parameter is the **receiver object**, and subsequent parameters are arguments to the instance method. This detail is worth watching when reading `Type::instanceMethod` with two or more parameters.

### 3.5. Constructor References

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;
import java.util.function.IntFunction;

Supplier<List<String>> newList = ArrayList::new;

List<String> first = newList.get();
List<String> second = newList.get();

// first and second are two new ArrayList objects.

IntFunction<String[]> arrayOfLength = String[]::new;
String[] names = arrayOfLength.apply(3);
// names.length == 3
```

In the array creation case, the input integer provides the length. Constructor references are checked against the target functional interface signature; not every constructor can be selected automatically if a target type is missing or overloads are hard to resolve.

### 3.6. When a Method Reference Is Longer or Harder to Understand Than a Lambda

There is no rule requiring you to replace:

```java
String text = "Hello";
java.util.function.Predicate<String> p =
        candidate -> candidate.equals(text);
```

with a reference form merely to have `::` notation. To express `text.equals(candidate)`, you could write `text::equals`, yet **you must distinguish comparison direction** and `null` behavior. For instance, `candidate.equals(text)` throws if `candidate == null`, whereas `text.equals(candidate)` returns `false`. The two expressions are **not always equivalent** across all inputs.

**Principle:** choose a method reference when it forwards **the exact** computation you intend; never mechanically replace lambdas that have adaptation logic, `null` checks, or different argument ordering.

## 4. When Should You Extract a Named Method?

A **named method** does something more important than shortening a callback: it gives a name to a **stable domain concept**.

Look at product-SKU normalization:

```java
import java.util.Locale;

final class SkuRules {
    private SkuRules() {}

    static String normalizeSku(String input) {
        String cleaned = input.trim();

        if (cleaned.isEmpty()) {
            return "UNKNOWN";
        }

        String normalized = cleaned.toUpperCase(Locale.ROOT);
        return normalized.startsWith("SKU-")
                ? normalized
                : "SKU-" + normalized;
    }
}
```

With a meaningful name, the pipeline clearly expresses its structure:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> normalizedSkus = rawCodes.stream()
        .map(SkuRules::normalizeSku)
        .collect(Collectors.toList());
```

Readers immediately see "convert each code to a normalized SKU." If they need details about empty inputs, casing, and prefixes, they can open `normalizeSku`. The pipeline and the rule are **separated at two levels of abstraction**.

### 4.1. Signs You Should Extract a Method

- The lambda has **multiple branches**, intermediate results, or error handling.
- A piece of logic **repeats** across multiple pipelines.
- There is a clear domain name, such as `isEligibleForPromotion`, `calculateTaxCents`, or `normalizeSku`.
- You want to test multiple **edge cases** independently of Stream plumbing.
- You need clear contract documentation regarding **units, missing values, or exceptions**.
- A long lambda body prevents readers from seeing the overall `filter/map/reduce` flow.

However, if used only once and the calculation is obvious like `x -> x * 2`, moving it to `doubleValue` inside a huge utility class can add navigation overhead without aiding comprehension.

### 4.2. Names Must Describe the Contract Honestly

Compare:

```java
static boolean check(Product product) {
    return product.stock() > 0;
}

static boolean isInStock(Product product) {
    return product.stock() > 0;
}
```

Both bodies are identical, yet `isInStock` fits much better inside `filter`:

```java
List<Product> available = products.stream()
        .filter(ProductRules::isInStock)
        .collect(Collectors.toList());
```

This example assumes `Product` has a `stock()` method as an appropriate data class. Writing it with `record Product(...)` requires Java 16 or later; on Java 8, a regular `Product` class with getters works fine.

**Even the strongest name must remain truthful**: never name a method `validateAllFields` if it only checks quantity; never name a function `load` if it only reads an already in-memory value.

### 4.3. Static or Instance Method?

If a transformation **depends only on its parameters**, a `static` method clearly expresses independence and passes easily as `Type::method`:

```java
static String normalizeId(String id) {
    return id.trim().toUpperCase(java.util.Locale.ROOT);
}
```

If a transformation needs a **service or configuration** supplied via a constructor, an instance method can fit:

```java
final class Formatter {
    private final String prefix;

    Formatter(String prefix) {
        this.prefix = prefix;
    }

    String format(String code) {
        return prefix + code.trim();
    }
}

Formatter formatter = new Formatter("ORD-");
java.util.function.Function<String, String> formatCode =
        formatter::format;
```

The reference `formatter::format` binds to a **configured object**. Keep that configuration stable per contract; an instance method reading mutable state can still yield different outputs on repeated calls with the same input.

### 4.4. Do Not Use Named Methods to Hide Side Effects

`Repository::save` may make a pipeline shorter than a data-writing lambda, yet it does not turn writing into a pure function. A name can clarify **I/O behavior**, yet the call site and error/resource control still need careful design.

When the goal is transforming data, favor named methods that **do not mutate inputs or depend on hidden environment state**. Place saving, sending, and network-reading operations at appropriate **side-effect boundaries**.

## 5. A Quick Decision Tree During Code Review

Before changing syntax, answer these questions in order:

```text
Behavior to pass to a higher-order function API
                   |
                   v
   Does a method already perform this exact
   operation, needing only argument forwarding?
        /                         \
      Yes                          No
       |                            |
       v                            v
 Is the method reference     Is the expression short and
 easy to understand?         clear in intent inline?
    /       \                   /       \
  Yes       No                Yes        No
   |         |                 |           |
   v         v                 v           v
 Use ::   Lambda is       Short lambda  Named method
          clearer than ::               or small reusable helper
```

This tree is a **readability heuristic**, not a language rule. For example, a lambda with two simple branches might stay inline; a method reference like `TextRules::normalize` can be great even when the method body has multiple steps.

### 5.1. Comparing via Three Questions

| Question | Lambda | Method reference | Named method |
|---|---|---|---|
| **Does the code make intent clear?** | Clear when behavior is short and parameter names help | Clear when the method name already says enough | Clear when the domain name is precise |
| **Must the reader jump to a definition?** | Usually not | Possibly, if the method is unfamiliar | Possibly, though a good name allows high-level reading |
| **Easy to reuse and test independently?** | Easy if assigned to a typed variable, though typically inline | Relies on an existing method | Very natural for rules used in multiple places |

A readable API often **combines all three** instead of forcing a single style:

```java
List<String> result = codes.stream()
        .filter(code -> !code.trim().isEmpty())
        .map(SkuRules::normalizeSku)
        .sorted(String::compareTo)
        .collect(java.util.stream.Collectors.toList());
```

In this pipeline:

- `filter` uses a lambda to express a short condition.
- `map` uses a named method via method reference to encapsulate SKU-rule details.
- `sorted` uses a method reference to an existing comparison method.

There is no need to force every line into the same syntactic mold. Prioritize **clarity at each step**.

## 6. Refactoring from Lambda to Method Reference: Safe Cases

Many IDEs support automated conversion between lambdas and method references. Only **accept conversions when types and semantics are preserved**.

### 6.1. Direct Call Forwarding

```java
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.function.Consumer;

Function<String, Integer> lengthA = s -> s.length();
Function<String, Integer> lengthB = String::length;

Function<String, Integer> parseA = s -> Integer.parseInt(s);
Function<String, Integer> parseB = Integer::parseInt;

Consumer<String> logA = s -> System.out.println(s);
Consumer<String> logB = System.out::println;

Supplier<java.util.ArrayList<String>> newA =
        () -> new java.util.ArrayList<String>();
Supplier<java.util.ArrayList<String>> newB =
        java.util.ArrayList::new;
```

In these cases, the method reference represents **exactly one invocation or constructor** with matching arguments and no extra processing.

### 6.2. Do Not Drop Conditions or Fixed Parameters

```java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, String> safeTrim = s ->
        s == null ? "" : s.trim();

Predicate<String> startsWithOrder = s ->
        s != null && s.startsWith("ORD-");
```

Never replace `safeTrim` with `String::trim`, because the new version throws `NullPointerException` when given `null`. Nor can `startsWithOrder` be replaced with `String::startsWith` as a simple `Predicate<String>`: `startsWith` still expects a prefix argument, and the lambda also checks `null`.

If that logic is meaningful and reused, place it in a named method:

```java
static boolean isOrderCode(String value) {
    return value != null && value.startsWith("ORD-");
}
```

Then `CodeRules::isOrderCode` can be a clear method reference, referencing a **fully defined function** rather than merely changing notation on `startsWith`.

### 6.3. Do Not "Shorten" in a Way That Swaps Parameter Order

```java
import java.util.function.BiFunction;

BiFunction<String, String, Boolean> leftStartsWithRight =
        (left, right) -> left.startsWith(right);

BiFunction<String, String, Boolean> viaReference =
        String::startsWith;
```

Both follow the same convention: **first parameter is receiver**, second is prefix. Yet if the original lambda was `(left,right) -> right.startsWith(left)`, changing it to `String::startsWith` alters behavior.

Be even more cautious with subtraction, division, comparators, and operations where **reordering parameters changes results**.

## 7. Semantic Pitfall: When Is the Receiver Evaluated?

This is an important distinction between a **bound method reference** and a lambda containing the corresponding call.

### 7.1. A Bound Method Reference Evaluates Its Receiver Immediately

```java
import java.util.function.Supplier;

String maybeNull = null;

// Throws NullPointerException immediately when EVALUATING the method reference:
// Supplier<String> early = maybeNull::trim;

// Lambda creation succeeds; only throws when calling get():
Supplier<String> later = () -> maybeNull.trim();
```

In `maybeNull::trim`, Java evaluates the receiver object **when creating the reference**; if it is `null`, an error happens immediately. In contrast, `() -> maybeNull.trim()` stores behavior and only invokes `trim` when `get()` executes.

This is not just a syntactic detail: **when errors occur** can affect exception handlers, allocated resources, and side-effect ordering.

### 7.2. Lambdas Can Re-Evaluate the Receiver Expression on Each Call

```java
import java.util.function.Consumer;

class OutputHolder {
    java.io.PrintStream output = System.out;

    Consumer<String> bound() {
        return output::println;
    }

    Consumer<String> dynamic() {
        return text -> output.println(text);
    }
}
```

`bound()` creates a reference to the `output` object as of the moment it is evaluated. `dynamic()` creates a lambda reading the `output` field on every invocation. If another part of the program reassigns `output` between calls, they **can print to two different destinations**.

In pure design, reading a mutable field like that is also a hidden dependency to examine. Never assume an IDE conversion from `() -> object.method()` to `object::method` preserves behavior if `object` can change, be `null`, or be computed by an effectful expression.

### 7.3. Method References Do Not Prevent Side Effects

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> output = new ArrayList<>();

Consumer<String> append = output::add;
append.accept("A");

// output was mutated: ["A"].
```

`List.add` returns `boolean` yet adapts to `Consumer<String>` returning `void`, discarding the boolean result. Even though the method reference is concise, the operation still **mutates an existing list**.

## 8. Target Typing, Overloading, and Generic Inference

In Java, lambdas and method references are expressions dependent on a **target functional interface**. Changing notation can affect how the compiler chooses overloads, infers generics, or detects ambiguity.

### 8.1. Without a Target Type, Function Types Cannot Be Inferred

```java
import java.util.function.Function;

// Wrong: lambda lacks target type.
// var length = s -> s.length();

// Wrong: method reference also lacks a target type.
// var trim = String::trim;

Function<String, Integer> length = String::length;
Function<String, String> trim = String::trim;
```

Using `var` in local variable declarations does not supply a target functional interface. Use a typed variable, an appropriate cast, or let a method-parameter context provide the target type.

### 8.2. Overloading Easily Causes Ambiguity

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class Registration {
    static void register(Callable<String> task) {}
    static void register(Supplier<String> task) {}

    static void demo() {
        // Ambiguous because both overloads match:
        // register(() -> "ready");

        register((Supplier<String>) () -> "ready");
    }
}
```

Method references can hit similar ambiguities. When an API accepts multiple functional interfaces with similar signatures, **naming overloads and parameter types** matters more than choosing `->` vs. `::`.

### 8.3. Do Not Assume Both Syntaxes Follow Identical Inference Steps

In simple expressions:

```java
java.util.function.Function<String, Integer> a =
        text -> text.length();
java.util.function.Function<String, Integer> b =
        String::length;
```

both are clear. Yet with **generic methods, overloads, wildcards, or multi-stage inference calls**, Java has distinct rules for lambdas, exact method references, and inexact method references. A syntax swap can alter compile errors or overload selection in complex cases.

Practical rule: when refactoring an expression with complex generics, **compile against the project's exact Java version**, keep behavioral tests, and never assume "two similar-looking forms are handled identically by the compiler."

## 9. Named Methods and Testability

A major advantage of named methods is **being able to test rules independently** of whatever Stream or callback invokes them.

Suppose:

```java
import java.util.Locale;

final class CustomerRules {
    private CustomerRules() {}

    static String normalizeCustomerName(String name) {
        String trimmed = name.trim();
        if (trimmed.isEmpty()) {
            return "(unnamed)";
        }
        return trimmed.toLowerCase(Locale.ROOT);
    }
}
```

Direct testing:

```java
class CustomerRulesTest {
    static void verify() {
        String result =
                CustomerRules.normalizeCustomerName("  LAN  ");

        if (!"lan".equals(result)) {
            throw new AssertionError("Wrong name normalization");
        }

        String empty = CustomerRules.normalizeCustomerName("   ");
        if (!"(unnamed)".equals(empty)) {
            throw new AssertionError("Wrong empty-name handling");
        }
    }
}
```

Then use in a pipeline:

```java
List<String> normalized = names.stream()
        .map(CustomerRules::normalizeCustomerName)
        .collect(java.util.stream.Collectors.toList());
```

Tests for `normalizeCustomerName` need no Streams or repositories. This aligns with **functional core**: pure computation is tested via inputs/outputs, while I/O is managed externally.

### 9.1. Extracting a Method Does Not Automatically Make It Pure

```java
static String labelWithNow(String value) {
    return value + ":" + System.currentTimeMillis();
}
```

The method has a name yet depends on the system clock. Two calls with the same input can yield different outputs. A more testable version takes the timestamp as a parameter:

```java
static String labelAt(String value, long timestampMillis) {
    return value + ":" + timestampMillis;
}
```

If multiple call sites need a fixed timestamp, a lambda can **adapt** the two-parameter method into a one-parameter function:

```java
long timestamp = 1_700_000_000_000L;
java.util.function.Function<String, String> label =
        value -> labelAt(value, timestamp);
```

Here a lambda is the clear choice: it captures the **stable configuration** in a closure and lets the varying data flow through the remaining parameter. There is no need to force `labelAt` into a method reference when signatures do not match directly.

## 10. Choosing Syntax for Stream Pipelines with Clear Semantics

A good pipeline shows readers **the overall structure**: selecting data, transforming, sorting, aggregating. Domain details should have names whenever they obscure that structure.

### 10.1. Example: Reporting Valid Item Codes

Define a simple data object compatible with Java 8:

```java
final class Item {
    private final String code;
    private final int quantity;

    Item(String code, int quantity) {
        this.code = code;
        this.quantity = quantity;
    }

    String getCode() {
        return code;
    }

    int getQuantity() {
        return quantity;
    }
}
```

And domain rules:

```java
final class ItemRules {
    private ItemRules() {}

    static boolean hasPositiveQuantity(Item item) {
        return item.getQuantity() > 0;
    }

    static String toNormalizedCode(Item item) {
        return item.getCode().trim()
                .toUpperCase(java.util.Locale.ROOT);
    }
}
```

Pipeline:

```java
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

List<String> codes = items.stream()
        .filter(ItemRules::hasPositiveQuantity)
        .map(ItemRules::toNormalizedCode)
        .filter(code -> !code.isEmpty())
        .sorted(Comparator.naturalOrder())
        .collect(Collectors.toList());
```

Readers grasp the intent without being interrupted by multi-statement blocks: keep items with positive quantity, normalize codes, drop empty codes, sort, and collect results.

Here:

- Two domain rules use **named methods via references**.
- Non-empty string filtering uses a **lambda** because it is simple and immediately readable.
- `Comparator.naturalOrder()` states the sort order; `String::compareTo` could work in an appropriate comparator context, yet the current style explicitly communicates natural ordering.

### 10.2. Avoid "Do-Everything" Pipelines

A pipeline whose `map` steps write files, call networks, mutate external lists, or send emails is much harder to reason about. Stream intermediate operations are generally **lazy**: lambdas are evaluated when an appropriate terminal operation executes, not necessarily when building the pipeline. Under parallel streams, side-effect ordering can also change.

```java
// Unsuitable when the goal is a pure transformation:
List<String> output = input.stream()
        .map(code -> {
            auditLog.add(code); // Mutates external state.
            return code.trim();
        })
        .collect(java.util.stream.Collectors.toList());
```

If logging is required operationally, design that boundary explicitly: picking `auditLog::add` over a lambda does not erase the side effect. For optimizable and testable data pipelines, prefer `map` and `filter` with functions that **do not mutate external state**.

### 10.3. Do Not Use `peek` as a Mandatory Processing Contract

`Stream.peek` is commonly used to inspect elements during debugging, yet should never serve as the place to execute a mandatory side effect like recording transactions or updating state. Whether and in what order Stream operations execute depends on the pipeline, terminal operation, and valid runtime optimizations.

If a side effect **is guaranteed by business requirements**, execute it in a dedicated I/O step with explicit error, timing, and invocation-count contracts.

## 11. Method References Do Not Replace Error Handling and Side-Effect Management

A method can throw exceptions whether expressed as a lambda or a reference:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> raw = java.util.Arrays.asList("1", "oops", "3");

// Both can throw NumberFormatException:
// raw.stream().map(s -> Integer.parseInt(s)).collect(Collectors.toList());
// raw.stream().map(Integer::parseInt).collect(Collectors.toList());
```

In Functional Programming, one design option is **representing expected failures as values** such as `Result<T,E>` or `Optional<T>` when semantically appropriate. Applying this in Java requires picking safe parsing APIs, handling errors at boundaries, or defining explicit result types.

### 11.1. Checked Exceptions Still Obey the Target Interface

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// Not directly valid for Function<Path, String>
// if the method declares checked IOException:
// Function<Path, String> reader = Files::readString;
```

`Function.apply` does not declare `throws IOException`; switching from a lambda to `Files::readString` **does not solve** checked exceptions. Catch and translate errors per policy, or use a functional interface permitting `throws`. `Files.readString` requires Java 11 or later.

### 11.2. `Consumer` Can Mask Return Values

`List.add` returns `boolean` yet fits `Consumer<String>` because `Consumer.accept` returns `void`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> buffer = new ArrayList<>();
Consumer<String> append = buffer::add;

append.accept("new");
// buffer was mutated; add's boolean return value is ignored.
```

Never infer "method references equal pure computations." Always check the **target method's behavior** and the functional interface type consuming its result.

## 12. Library Structure and Abstraction Level

Naming a method also relates to **where** that method lives in the codebase.

### 12.1. Domain Rules Belong Where Context Exists

```java
final class EligibilityRules {
    private EligibilityRules() {}

    static boolean canReceiveCoupon(Customer customer) {
        return customer.isActive()
                && customer.getCompletedOrders() >= 3;
    }
}
```

The method reference `EligibilityRules::canReceiveCoupon` can be passed to `filter` while preserving domain context. Conversely, a `Utils` class packed with hundreds of unrelated methods becomes hard to search and maintain.

### 12.2. Do Not Create Abstractions Just to Hide an Operator

```java
java.util.function.IntUnaryOperator twice = n -> n * 2;
```

For a simple inline transformation, creating `NumberUtilities` with a `multiplyByTwo` method does not automatically improve code. If that calculation becomes a widely shared rule or carries domain meaning like `convertCentsToMills`, naming it can add real value.

### 12.3. Aim for Consistency Across an API

A library benefits from fairly stable conventions:

- Predicate names suggest booleans, like `isEligible` or `hasPermission`.
- Transformation names suggest outputs, like `toInvoiceLine` or `normalizeSku`.
- I/O names state intent, like `fetchCustomer` or `saveOrder`.
- Avoid mutating in place when a function's contract promises returning immutable data.
- Methods intended for method references should have signatures **compatible and readable** with target interfaces.

When a computation may flow through `map`, `flatMap`, and other callbacks, keep the principle of **one meaningful responsibility per function**, while avoiding over-fragmentation that forces readers to hop across dozens of trivial definitions.

## 13. Comparing Lambdas, References, and Named Methods Across Scenarios

| Scenario | Usually clearest choice | Reason |
|---|---|---|
| `s -> s.trim()` in `map` | `String::trim` or lambda | Simple forwarding; both are readable |
| `n -> n > threshold` | Lambda | Captures a configuration parameter |
| Multi-condition promotion eligibility rule | Named method | Needs a domain name and dedicated tests |
| `s -> Integer.parseInt(s)` | `Integer::parseInt` | Static method forwarding |
| `s -> printer.print(s)` with fixed non-null printer | `printer::print` | Bound reference clearly shows receiver |
| `s -> s == null ? "" : s.trim()` | Lambda or named method | Do not drop the `null` check |
| Creating an array from length | `String[]::new` | Constructor reference states role clearly |
| Combining `trim` then uppercase normalization | Lambda or named method | Must express multiple operations |
| Multi-state updates / I/O logic | Orchestration method or dedicated class | Must control side effects and errors |
| Receiver changing at invocation time | Intentional lambda | Bound method reference can hold stale receiver |

This table is a **starting point for code review**, not an inflexible rule. For example, `String::trim` is immediately clear to seasoned Java developers, yet in material for beginners, `s -> s.trim()` can illustrate the parameter-to-call relationship more intuitively.

## 14. Readability-Driven Refactoring Workflow

Start with a pipeline containing a long lambda:

```java
List<String> result = codes.stream()
        .map(code -> {
            String cleaned = code.trim();
            if (cleaned.isEmpty()) return "UNKNOWN";
            String upper = cleaned.toUpperCase(
                    java.util.Locale.ROOT);
            return upper.startsWith("SKU-")
                    ? upper
                    : "SKU-" + upper;
        })
        .filter(code -> !code.equals("UNKNOWN"))
        .sorted((left, right) -> left.compareTo(right))
        .collect(java.util.stream.Collectors.toList());
```

**Step 1 — Identify the domain rule.** SKU normalization is a nameable transformation with multiple edge cases worthy of dedicated tests.

**Step 2 — Extract a meaningfully named method.** Use the `SkuRules.normalizeSku` method defined earlier. Verify before/after outputs for blank codes, lowercase inputs, already-prefixed codes, and whitespace-padded data.

**Step 3 — Pick references for direct forwarding.** `SkuRules::normalizeSku` replaces the multi-statement lambda. The comparator `(left, right) -> left.compareTo(right)` can be written as `String::compareTo` or `Comparator.naturalOrder()` for readability.

**Step 4 — Keep lambdas where conditions are simple.** `code -> !code.equals("UNKNOWN")` remains intuitive; if "dropping UNKNOWN codes" becomes a distinct domain rule, name a predicate for it.

Result:

```java
List<String> result = codes.stream()
        .map(SkuRules::normalizeSku)
        .filter(code -> !code.equals("UNKNOWN"))
        .sorted(java.util.Comparator.naturalOrder())
        .collect(java.util.stream.Collectors.toList());
```

**Step 5 — Verify semantics and readability.** Read the pipeline left to right; check sample data cases, exceptions, ordering, side effects, and result types. Do not judge solely by fewer lines of code.

### 14.1. Documentation and Tests Should Match the New Name

Once `normalizeSku` is extracted, you can add:

```java
static void testSkuNormalization() {
    if (!"UNKNOWN".equals(SkuRules.normalizeSku("   "))) {
        throw new AssertionError("Empty code");
    }
    if (!"SKU-ABC".equals(SkuRules.normalizeSku(" abc "))) {
        throw new AssertionError("Lowercase code");
    }
    if (!"SKU-ABC".equals(SkuRules.normalizeSku("sku-abc"))) {
        throw new AssertionError("Already prefixed");
    }
}
```

Extracting the method lets you **test the rule itself**, not just one specific pipeline. For public APIs, documentation should also specify policies for `null`, blank strings, prefix formatting, and invalid inputs.

## 15. Checklist Before Finalizing Syntax

Before choosing between a lambda, method reference, or named method, ask:

1. **Intent:** Can readers understand what this step does without opening too many definitions?
2. **Length:** Is the logic short enough to read inline, or does it obscure the pipeline's structure?
3. **Duplication:** Is the rule repeated in multiple places or in need of standalone testing?
4. **Signature:** Does the target functional interface match parameter types and return type?
5. **Parameters:** Are arguments added, swapped, or adjusted such that a method reference is no longer equivalent to the lambda?
6. **Timing:** Can a bound method reference's receiver be `null`, mutate, or need evaluation at call time?
7. **Exceptions:** Does the called method throw checked/unchecked exceptions or have a different error policy?
8. **Side effects:** Does the logic mutate external data, touch resources, or rely on clocks and environment state?
9. **Java version:** Does the syntax or API require a newer Java version than the deployment environment?
10. **Verification:** Have you compiled and tested key paths after refactoring?

An easy-to-remember rule of thumb: **lambdas for short inline adjustments; method references for clear forwarding; named methods for expressing a meaningful rule**. Then verify whether your choice genuinely helps API users understand and use the code correctly.

## 16. Self-Check Exercises

**Question 1.** For `names.stream().map(s -> s.trim())`, write the method reference variant. When might you still keep the lambda?

**Question 2.** A 15-line lambda with multiple branches checks order codes and is duplicated in three places. Should you keep the lambda or extract a named method? Suggest a name.

**Question 3.** Distinguish `String::trim` from `printer::println` regarding the receiver object.

**Question 4.** Write method references for `text -> Integer.parseInt(text)` and `() -> new ArrayList<String>()` given appropriate target types.

**Question 5.** Why must you not replace `s -> s == null ? "" : s.trim()` with `String::trim` if inputs can be `null`?

**Question 6.** In Java, do `Supplier<String> f = maybeNull::trim` and `Supplier<String> g = () -> maybeNull.trim()` always throw an exception at the same time when `maybeNull == null`?

**Question 7.** Does `Consumer<String> add = list::add` turn the operation into a pure function? Why or why not?

**Question 8.** Is `var f = String::length;` valid? Rewrite it with a concrete target type.

**Question 9.** `Files::readString` cannot be assigned directly to `Function<Path,String>`. Is that a method reference syntax issue or a checked-exception contract issue?

**Question 10.** A `normalizeSku` function reads the system clock to attach a timestamp to the result. Is extracting it as `SkuRules::normalizeSku` enough to preserve purity?

**Question 11.** Given `(left, right) -> right.startsWith(left)`, can it be changed to `String::startsWith` with `BiPredicate<String,String>`? Explain.

**Question 12.** A Stream uses `map` with a lambda appending to a shared `ArrayList`. If changed to `auditLog::add`, do side-effect and parallel-safety issues disappear?

**Question 13.** Why can a pipeline mixing lambdas, method references, and named methods still be easier to read than a pipeline forcing a single syntax everywhere?

<details>
<summary>Suggested Answers</summary>

1. `names.stream().map(String::trim)`. You might keep the lambda for beginners or when a variable name helps clarify an adaptation that is no longer simple forwarding.
2. Extract it, e.g., `OrderRules::isValidOrderCode` or `OrderRules::normalizeOrderCode` depending on whether the actual result is boolean or string. The new method is easier to test and reuse.
3. `String::trim` is an instance method reference via **type**: the receiver string is supplied as a parameter. `printer::println` binds to the **evaluated `printer` object** when creating the reference.
4. `Integer::parseInt` and `ArrayList::new`, e.g., for `Function<String,Integer>` and `Supplier<ArrayList<String>>`.
5. The original lambda maps `null` to an empty string; `String::trim` directly throws `NullPointerException` on `null`.
6. No. A bound method reference checks its receiver when the reference expression is evaluated; the lambda calls `trim` when `get()` executes.
7. No. `List.add` mutates the list; `::` notation does not remove side effects.
8. No, a method reference requires a target functional interface. For example, `Function<String,Integer> f = String::length;`.
9. It is a **checked exception** constraint: `Function.apply` does not declare `IOException`. You must catch/translate the error or define a functional interface with `throws`.
10. No. Naming does not eliminate time dependence. You must pass the timestamp as a parameter or isolate clock reads at the I/O boundary.
11. No if behavior must be preserved: `String::startsWith` treats the first argument as receiver, i.e. `left.startsWith(right)`. The original lambda computes `right.startsWith(left)`.
12. No. Both still mutate an external list; with parallel streams there are also contention and non-deterministic ordering issues.
13. Because each step has different complexity: short transformations fit lambdas, existing calls fit references, and meaningful domain rules fit named methods. What matters for consistency is **clarity**, not uniform punctuation shapes.

</details>

## Key Takeaways

- **Lambdas:** best for short expressions or clear parameter adaptations right at the usage site.
- **Method references:** best when simply forwarding an existing method/constructor with matching types and unchanged semantics.
- **Named methods:** best when naming domain rules, eliminating long lambdas, enabling reuse, and testing independently.
- **Concise syntax does not mean pure functions:** the invoked method can still throw exceptions, perform I/O, mutate data, or depend on environment state.
- **Refactoring requires checking equivalence:** `null` receivers, evaluation timing, capture, argument order, overloading, target types, and checked exceptions.
- **Readability is the goal:** combine all three forms whenever doing so reveals pipeline structure and intent more clearly.
