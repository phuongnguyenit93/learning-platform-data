# Inferred Input, Key, and Value Types in Map Collectors

> **Java 10 Context — Map Collectors.** This lesson focuses on inferring the three type parameters `T`, `K`, and `U` of `Collectors.toUnmodifiableMap`, the resulting `Map<K,U>`, and how it works with `Stream.collect`, method references, lambdas, `var`, and generic type inference. `toUnmodifiableMap` was added in **Java 10**; these generic rules and APIs still apply on modern vendor-supported JDKs. You do not need to install an outdated Java 10 release to practice.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Read the signature `<T,K,U> Collector<T,?,Map<K,U>> toUnmodifiableMap(...)` and accurately explain the roles of the **input element type**, **key type**, and **value type**.
2. Trace a `Stream<Row>` or `Stream<String>` pipeline to determine `T` **at the `collect` site**, rather than automatically taking the type from the initial list.
3. Infer `K` from `keyMapper` and `U` from `valueMapper`; understand that primitives like `int` are boxed to `Integer` in generic type arguments.
4. Predict the static type of `var result = stream.collect(...)` and verify it via an intentional `Map<K,U>` assignment.
5. Explain the role of the overload with `BinaryOperator<U> mergeFunction` when multiple elements produce the same key.
6. Distinguish the Java 10 unmodifiable collector from `Collectors.toMap`, especially regarding mutability, map suppliers, `null`, and iteration order.
7. Recognize cases where type inference lacks context when **extracting a collector into a separate `var` variable**; fix them using method references, explicitly typed lambda parameters, type witnesses, or an explicit `Collector` declaration.
8. Compile, run, and explain a complete program with deterministic output that does not depend on `Map` iteration order.

## 2. The Big Picture: T on Input, K/U on Output

A record can contain multiple attributes. For example:

```java
// Class member example, not a standalone runnable file.
static final class Row {
    String code() { return "N1"; }
    String region() { return "north"; }
    int quantity() { return 2; }
}
```

Given `List<Row> rows`, we can build a code → quantity map:

```java
// Inside a method that has a variable rows of type List<Row>.
var byCode = rows.stream()
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                Row::code, Row::quantity));
```

In this call:

- `rows.stream()` is `Stream<Row>`, so **`T = Row`**.
- `Row::code` takes a `Row` and returns `String`, so **`K = String`**.
- `Row::quantity` takes a `Row` and returns `int`; when used as a value in a `Map`, the primitive type is boxed, so **`U = Integer`**.
- The final result is **`Map<String,Integer>`**. Because `var` is used, the static type of `byCode` inferred from the `collect(...)` expression is `Map<String,Integer>`.

You can verify this via an assignment without running the code:

```java
Map<String, Integer> proof = byCode; // Valid.
```

`proof` does not convert the map to a different type; it merely proves the type relationship at compile time. An assignment `Map<Integer,String> wrong = byCode;` will be rejected by the compiler because the order and type arguments do not match.

**Remember:** `T` is not the key type, `K` does not have to be `String`, and `U` does not have to match `T`. A `Row` can be turned into a `Map<Integer,String>` by swapping the two mappers; the input type remains `Row`.

## 3. Reading Generic Signatures Properly in Javadoc

The general signatures in `java.util.stream.Collectors`:

```java
public static <T, K, U>
Collector<T, ?, Map<K, U>> toUnmodifiableMap(
    Function<? super T, ? extends K> keyMapper,
    Function<? super T, ? extends U> valueMapper);

public static <T, K, U>
Collector<T, ?, Map<K, U>> toUnmodifiableMap(
    Function<? super T, ? extends K> keyMapper,
    Function<? super T, ? extends U> valueMapper,
    BinaryOperator<U> mergeFunction);
```

These are two methods with the same name but different numbers of parameters, both present since Java 10. In the Javadoc:

| Symbol | Role | With `Stream<Row>` and mappers `Row::code`, `Row::quantity` |
| --- | --- | --- |
| `T` | **Input** type of the collector — each Stream element entering the collection process | `Row` |
| `K` | **Key** type produced by `keyMapper` | `String` |
| `U` | **Value** type produced by `valueMapper` | `Integer` |
| `Function<? super T, ? extends K>` | Function accepting an argument type compatible with `T` and producing a result compatible with `K` | `Row::code` |
| `Function<? super T, ? extends U>` | Function accepting an argument type compatible with `T` and producing a result compatible with `U` | `Row::quantity` (boxed from `int`) |
| `BinaryOperator<U>` | Function combining **two `U` values** when keys match; does not combine two keys | `Integer::sum` if `U=Integer` |
| `Collector<T,?,Map<K,U>>` | Collector receiving `T` elements, using an internal accumulator hidden by wildcard `?`, and outputting `Map<K,U>` | `Collector<Row,?,Map<String,Integer>>` |

### Meaning of `? super T` and `? extends K/U`

`Function<? super T, ? extends K>` expresses the flexibility of the functional interface:
- The input can accept `T` or **a suitable supertype of `T`**.
- The result can be `K` or **a suitable subtype of `K`**.

The same applies to the value mapper. Do not interpret wildcards as meaning keys or values are "untyped." The compiler still has to solve concrete generic constraints to complete the call.

For example, `Row::quantity` returns primitive `int`, but `Map<K,U>` cannot accept a primitive as a generic type argument, so `U` is `Integer`. This differs from `IntStream`, where operations can use primitive `int` across multiple stages.

### Why is `?` in `Collector<T, ?, Map<K,U>>`?

The middle type parameter of `Collector<T,A,R>` is the **intermediate accumulation type** `A`, not the key/value. The Javadoc hides the detail of `A` with `?` because caller code does not need to know what internal container type the collector uses to accumulate data. Readers should not replace `?` with `Map` or `HashMap` or infer the collector's implementation from it.

## 4. Step-by-Step Type Inference When Calling `collect`

Read an expression as a flow of information passing through stages, rather than guessing from variable names.

### Step 1 — Determine `Stream<T>` right before `collect`

```java
List<Row> rows = ...;               // T of the data source: Row
Stream<Row> input = rows.stream();   // T of the Stream: Row
```

This is illustrative code with `...` and does not run standalone. In an application, `rows` might come from an API, constructor, or internal method. If you do not know the signature of the data source, find its exact declaration before drawing conclusions.

`filter` does not change the element type:

```java
rows.stream().filter(r -> r.quantity() > 0)
```

The result is still `Stream<Row>`. However, `map(Row::code)` transforms it into `Stream<String>`. Thus, **`T` is taken from the Stream after transformations, not always from the original List**.

### Step 2 — Determine `K` from the key mapper

With `Stream<Row>`:

```java
Row::code      // Row -> String: K = String
Row::quantity  // Row -> int, boxed: K = Integer
Row::region    // Row -> String: K = String
```

These are method references that are only meaningful when class `Row` declares the corresponding signatures. If the key mapper is a lambda:

```java
row -> row.region().toUpperCase(java.util.Locale.ROOT)
```

then the result is `String`, so `K=String`. If the key mapper returns an enum, `K` can be that enum; do not force all keys to strings just because examples use strings.

### Step 3 — Determine `U` from the value mapper

```java
Row::quantity                     // int -> Integer
Row::code                         // String
row -> (long) row.quantity()      // long -> Long
row -> (Number) row.quantity()    // cast/boxing -> Number
```

`U` is inferred from the **return expression type**, not necessarily the actual runtime class. In the last example, the value has static type `Number` due to the cast, even though the boxed object inside may be an `Integer`.

### Step 4 — If there is a merge function, check its `U` type

```java
Collectors.toUnmodifiableMap(
        Row::region,
        Row::quantity,
        Integer::sum)
```

`Row::quantity` makes `U=Integer`. `Integer::sum` takes two `int`s, returns `int`, and matches `BinaryOperator<Integer>` through unboxing/boxing. It merges values for `Row`s with the same region. If you want to store `Long`, you must design the value mapper and merge function appropriately for `Long`, for example:

```java
Collectors.toUnmodifiableMap(
        Row::region,
        row -> (long) row.quantity(),
        Long::sum)
```

Then `K=String` and `U=Long`. Do not use `Integer::sum` as the merge function for a collector where `U=Long` is inferred.

### Step 5 — Combine the collector result with `Stream.collect`

`Stream.collect(Collector<? super T,A,R>)` produces a result of type `R`. With a collector `Collector<Row,?,Map<String,Integer>>`, `R` is `Map<String,Integer>`. This is the type the compiler uses for:

```java
var totals = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::region, Row::quantity, Integer::sum));
// totals: Map<String, Integer>
```

`var` is **compile-time local-variable type inference**, not a dynamic type. It does not cause the `Map` to change key/value types on subsequent `put` calls. Moreover, because the collector produces an unmodifiable map, calling `put` on the result will throw `UnsupportedOperationException` at runtime.

## 5. Complete Java Program: Observing T, K, U, and Exceptions

Use a JDK **that is vendor-supported and receives security updates** (such as JDK 21/25 LTS from an appropriate distribution); there is no need to install an outdated JDK 10. The APIs in this lab have existed since Java 10 or earlier; the `Row` class uses regular class syntax to keep the example broadly compatible.

### 5.1. Preparation

```bash
java -version
javac -version
```

Create the file **`MapCollectorInferenceLab.java`**:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class MapCollectorInferenceLab {
    static final class Row {
        private final String code;
        private final String region;
        private final int quantity;

        Row(String code, String region, int quantity) {
            this.code = code;
            this.region = region;
            this.quantity = quantity;
        }

        String code() { return code; }
        String region() { return region; }
        int quantity() { return quantity; }
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
                new Row("N1", "north", 2),
                new Row("S2", "south", 3),
                new Row("N3", "north", 5));

        // T=Row; K=String; U=Integer (boxed from int).
        var byCode = rows.stream()
                .collect(Collectors.toUnmodifiableMap(
                        Row::code, Row::quantity));
        Map<String, Integer> verified = byCode;
        System.out.println(
                "code N3 quantity: " + verified.get("N3"));

        // Swap the two mappers: K=Integer, U=String.
        var byQuantity = rows.stream()
                .collect(Collectors.toUnmodifiableMap(
                        Row::quantity, Row::code));
        Map<Integer, String> quantityProof = byQuantity;
        System.out.println(
                "quantity 3 code: " + quantityProof.get(3));

        // Two Rows with region "north": need to merge U=Integer values.
        var byRegion = rows.stream()
                .collect(Collectors.toUnmodifiableMap(
                        Row::region, Row::quantity, Integer::sum));
        System.out.println(
                "north total: " + byRegion.get("north"));

        var countByRegion = rows.stream()
                .collect(Collectors.toUnmodifiableMap(
                        Row::region, row -> 1, Integer::sum));
        System.out.println(
                "north rows: " + countByRegion.get("north"));

        // Stream<Row> -> map(Row::code) -> Stream<String>.
        // New T = String; K=String; U=Integer.
        var codeLengths = rows.stream().map(Row::code)
                .collect(Collectors.toUnmodifiableMap(
                        Function.identity(), String::length));
        Map<String, Integer> lengthsProof = codeLengths;
        System.out.println(
                "code N1 length: " + lengthsProof.get("N1"));

        // U changes according to the value mapper type.
        var upcast = rows.stream()
                .collect(Collectors.toUnmodifiableMap(
                        Row::code, row -> (Number) row.quantity()));
        Map<String, Number> numberProof = upcast;
        System.out.println("number type: "
                + numberProof.get("N1").getClass().getSimpleName());

        var longs = rows.stream()
                .collect(Collectors.toUnmodifiableMap(
                        Row::code, row -> (long) row.quantity()));
        Map<String, Long> longProof = longs;
        System.out.println("long type: "
                + longProof.get("N1").getClass().getSimpleName());

        // Extract the collector into a variable with an explicit generic declaration.
        Collector<Row, ?, Map<String, Integer>> explicitCollector =
                Collectors.toUnmodifiableMap(
                        Row::code, Row::quantity);
        var witnessCollector =
                Collectors.<Row, String, Integer>toUnmodifiableMap(
                        Row::code, Row::quantity);
        Collector<Row, ?, Map<String, Integer>> checked =
                witnessCollector;

        System.out.println("collector result size: "
                + rows.stream().collect(explicitCollector).size());
        System.out.println("witness empty size: "
                + Stream.<Row>empty().collect(checked).size());

        // With these two method references, the compiler can also infer
        // the three type arguments without a target from the var left-hand side.
        var directCollector = Collectors.toUnmodifiableMap(
                Row::code, Row::quantity);
        Collector<Row, ?, Map<String, Integer>> directProof =
                directCollector;
        System.out.println("isolated collector size: "
                + rows.stream().collect(directProof).size());

        try {
            rows.stream().collect(Collectors.toUnmodifiableMap(
                    Row::region, Row::quantity));
        } catch (IllegalStateException ex) {
            System.out.println(
                    "duplicate region: IllegalStateException");
        }

        // Each null case uses 1 Row, avoiding combining multiple errors
        // whose throwing order could depend on the execution path.
        try {
            rows.stream().limit(1).collect(
                    Collectors.toUnmodifiableMap(
                            row -> (String) null, Row::quantity));
        } catch (NullPointerException ex) {
            System.out.println("null key: NullPointerException");
        }

        try {
            rows.stream().limit(1).collect(
                    Collectors.toUnmodifiableMap(
                            Row::code, row -> (Integer) null));
        } catch (NullPointerException ex) {
            System.out.println("null value: NullPointerException");
        }

        try {
            byCode.put("X", 99);
        } catch (UnsupportedOperationException ex) {
            System.out.println(
                    "unmodifiable: UnsupportedOperationException");
        }

        // When a mutable map with an explicit implementation is needed:
        // the toMap overload with mapFactory.
        var editable = rows.stream()
                .collect(Collectors.toMap(
                        Row::code, Row::quantity,
                        (left, right) -> left,
                        LinkedHashMap::new));
        LinkedHashMap<String, Integer> editableProof = editable;
        editableProof.put("X", 99);
        System.out.println("editable X: " + editableProof.get("X"));
    }
}
```

Compile and run:

```bash
javac MapCollectorInferenceLab.java
java MapCollectorInferenceLab
```

### 5.2. Exact Stdout (15 lines)

```text
code N3 quantity: 5
quantity 3 code: S2
north total: 7
north rows: 2
code N1 length: 2
number type: Integer
long type: Long
collector result size: 3
witness empty size: 0
isolated collector size: 3
duplicate region: IllegalStateException
null key: NullPointerException
null value: NullPointerException
unmodifiable: UnsupportedOperationException
editable X: 99
```

The lab does not print an entire `Map`, so it does not depend on iteration order not guaranteed by the Javadoc. The selected records have distinct keys for non-merged cases; `region="north"` intentionally duplicates to observe the duplicate-key rule.

### 5.3. Output Explanation

1. **`byCode`:** `T=Row`, `K=String` from `Row::code`, `U=Integer` from `Row::quantity`. `"N3"` maps to quantity `5`.
2. **`byQuantity`:** swapping the mappers makes `K=Integer`, `U=String`. Key `3` maps to code `S2`. The two mappers carry no fixed role beyond their parameter positions in `toUnmodifiableMap`.
3. **`byRegion`:** there are two `north` rows with quantities `2` and `5`. `Integer::sum` combines them to `7`. `countByRegion`, on the other hand, maps each row to `1`, so the count of `north` rows is `2`. The same `K=String` and `U=Integer` have completely different **value mapper semantics**.
4. **`codeLengths`:** the input at the `collect` point is `Stream<String>` because of `map(Row::code)`. `Function.identity()` keeps the code as the key, and `String::length` returns `int` which is boxed to `Integer`. `"N1"` has length `2`.
5. **`upcast` and `longs`:** different map value types (`Number` vs. `Long`). The line `number type: Integer` reflects **the boxed object type in this example**, without changing the fact that `upcast` has static type `Map<String,Number>`. `longs` holds values of static type `Long`.
6. **Extracted collector:** you can fix `T,K,U` by declaring `Collector<Row,?,Map<String,Integer>>` or using a type witness `Collectors.<Row,String,Integer>toUnmodifiableMap(...)`. With method references containing enough information in this case, `var directCollector = ...` also infers cleanly.
7. **Duplicate key:** without a merge function, `Row::region` creates two equal `north` keys. The two-argument collector rejects this with `IllegalStateException`.
8. **Null:** neither null keys nor null values are allowed in `toUnmodifiableMap`. The lab uses single-element streams and catches `NullPointerException`, without needing to rely on JDK-specific exception message details.
9. **Unmodifiable:** `byCode.put` throws `UnsupportedOperationException`. The result of `toUnmodifiableMap` is an unmodifiable map, not a mutable map merely because the variable was declared with `var`.
10. **Map with supplier:** the `Collectors.toMap(..., LinkedHashMap::new)` overload creates a `LinkedHashMap<String,Integer>` using the map factory. `editable.put("X",99)` is valid; this does **not** mean `toUnmodifiableMap` has an overload accepting a map factory.

## 6. Type Inference Across Method References, Lambdas, and Extracted Collectors

### 6.1. Inline usage: `Stream<T>` provides context

```java
var map = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                row -> row.code(),
                row -> row.quantity()));
```

Because `rows.stream()` is `Stream<Row>`, Java has the context to understand the lambda parameters `row` as `Row`. The result type is `Map<String,Integer>`. This is an example of *poly expressions* / target typing in a method invocation: even though the left-hand side uses `var`, **subexpressions** still receive target types from the parameters of `collect` and `toUnmodifiableMap`.

Do not interpret `var` as making every lambda in an initializer invalid. `var fn = x -> x.toString();` **directly** as an initializer fails due to a missing target functional interface, whereas a lambda **in the parameter position of a method with a known signature** can be completely valid.

### 6.2. Extracting a collector with method references can still be inferred

In the lab:

```java
var directCollector = Collectors.toUnmodifiableMap(
        Row::code, Row::quantity);
Collector<Row, ?, Map<String, Integer>> proof =
        directCollector; // Valid.
```

The method references `Row::code` and `Row::quantity` provide enough information about receiver and return types for the compiler to solve the generic constraints in this specific situation. There is no rule saying "extracting a collector to `var` always fails inference."

### 6.3. Extracting a collector with untyped lambdas may fail to compile

The following snippet is **intentionally invalid** and is not part of the lab file:

```java
var collector = Collectors.toUnmodifiableMap(
        row -> row.code(),
        row -> row.quantity()); // Error: compiler does not know what type row must be.
```

Without `Stream<Row>`, the collector lacks sufficient input type information to infer `row` from lambdas whose parameters have no explicit type. The compiler cannot just look at `row.code()` and guess the `Row` class across the entire program.

Three ways to fix this:

```java
// Way 1: explicitly declare the generic type on the collector variable.
Collector<Row, ?, Map<String, Integer>> collector1 =
        Collectors.toUnmodifiableMap(
                row -> row.code(), row -> row.quantity());

// Way 2: add a type witness to the generic method.
var collector2 = Collectors.<Row, String, Integer>toUnmodifiableMap(
        row -> row.code(), row -> row.quantity());

// Way 3: declare the lambda parameter types explicitly.
var collector3 = Collectors.toUnmodifiableMap(
        (Row row) -> row.code(),
        (Row row) -> row.quantity());
```

These are **illustrative snippets inside a class/method** that already defines `Row` and imports `Collectors`, `Collector`, and `Map`. Do not copy those snippets verbatim into three separate Java files missing the class and imports.

Another option is to write the collector inline inside `rows.stream().collect(...)`, where the `Stream<Row>` type provides context for untyped lambdas.

### 6.4. Types are not inferred from later variable usage

```java
var codes = rows.stream().collect(
        Collectors.toUnmodifiableMap(Row::code, Row::quantity));
// Map<String,Integer>, determined right on the line above.

// This does not change the type of codes:
Number value = codes.get("N1");
```

The assignment `Number value = ...` is valid because `Integer` is a subtype of `Number`. However, the static type of `codes` is **still** `Map<String,Integer>`; it does not become `Map<String,Number>` based on a later statement.

Generic type arguments are *invariant*: `Map<String,Integer>` is **not a subtype** of `Map<String,Number>`, even though `Integer extends Number`. If you want the static value type to be `Number`, you must supply that information in the inference or API declaration right at the collector creation site, such as `row -> (Number) row.quantity()`.

## 7. Transformations That Change T, K, or U

### 7.1. Changing the Stream element type ⇒ changes T

```java
// rows: List<Row>
var mapA = rows.stream().collect(
        Collectors.toUnmodifiableMap(Row::code, Row::quantity));
// T=Row; K=String; U=Integer

var mapB = rows.stream()
        .map(Row::code)
        .collect(Collectors.toUnmodifiableMap(
                Function.identity(), String::length));
// T=String; K=String; U=Integer
```

Although both may output `Map<String,Integer>`, they collect from two different element types (`Row` and `String`), and the meaning of the integers differs as well (quantity vs. code length). Always determine `T` at the step immediately before `collect`.

### 7.2. Changing the key mapper ⇒ changes K

```java
var byCode = rows.stream().collect(
        Collectors.toUnmodifiableMap(Row::code, Row::quantity));
// Map<String,Integer>

var byQuantity = rows.stream().collect(
        Collectors.toUnmodifiableMap(Row::quantity, Row::code));
// Map<Integer,String>
```

This does not merely rename a variable. The result flips the **key type**, **value type**, and lookup semantics. Because `Row::quantity` returns `int`, `Integer` is used as the generic key type.

**Warning:** if quantities collide (for instance, two `Row`s have `quantity==2`), building `byQuantity` with the two-argument overload will throw `IllegalStateException` due to duplicate keys. The lab picked distinct quantities 2, 3, 5 to avoid confusing duplicate-data errors with type inference errors.

### 7.3. Changing the value mapper ⇒ changes U

```java
var intAmounts = rows.stream().collect(
        Collectors.toUnmodifiableMap(Row::code, Row::quantity));
// Map<String,Integer>

var longAmounts = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::code, row -> (long) row.quantity()));
// Map<String,Long>

var numberAmounts = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::code, row -> (Number) row.quantity()));
// Map<String,Number>
```

When using `var`, reviewers must look at **the entire expression** on the right-hand side, rather than guessing generic types from variable names. In `numberAmounts`, the cast changes the **static type** of the value; it does not turn the Integer object into a new Number object class.

### 7.4. Inferring from an explicit target type and type witness

```java
Map<String, Number> typed = rows.stream()
        .collect(Collectors.toUnmodifiableMap(
                Row::code, row -> (Number) row.quantity()));

var witnessed = rows.stream()
        .collect(Collectors.<Row, String, Number>toUnmodifiableMap(
                Row::code, row -> row.quantity()));
```

The first line explicitly declares the `Map<String,Number>` contract and the value mapper yields a result of type `Number`. The second line specifies the type witness `<Row,String,Number>`; the `Integer` returned by the mapper can be used where `Number` is expected. You do not have to cast every value if the generic constraint already expresses the intent clearly.

Avoid verbose type witnesses when the initializer's type is already clear; use them when you need to preserve an API contract or resolve under-constrained inference.

## 8. Duplicate Keys: Business Policy Is Distinct from Key Type K

### 8.1. Two arguments: duplicate keys are an error

```java
var byRegion = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::region, Row::quantity));
```

`Row::region` returns `String`, so `K=String`. Because two records share `region="north"`, the collector throws **`IllegalStateException`** during `collect`. This is a data/duplicate-keys error, **not a generic inference error**. Both mappers still have valid types at compile time.

### 8.2. Three arguments: merge operates on U

```java
var totals = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::region, Row::quantity, Integer::sum));
```

`Integer::sum` is responsible for combining `2` and `5` for the same key into `7`. It takes **two `U` values** and returns a new `U` value. It does not receive two `Row` objects, nor does it select a region.

If you want to count rows, the value mapper can return `1`:

```java
var counts = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::region, row -> 1, Integer::sum));
```

Then `counts.get("north") == 2`. Do not confuse the total quantity `7` with the row count `2`; the type arguments are identical, but the mapper semantics differ.

### 8.3. Be careful with parallel processing

When using `parallelStream()`, merging can happen under different split/combine structures. Choose a merge function that is **associative** and side-effect-free whenever possible; `Integer::sum` is a suitable example. Do not rely on "which element gets processed first" to decide the winner in parallel sections that lack a clearly designed ordering policy.

If you want to prefer first/last or select by timestamp, express the rule explicitly and check ordered stream handling and parallelization overhead. Writing `(a,b)->a` without understanding encounter order can produce results that violate business requirements.

## 9. Comparing Map Collectors Still Used Today

| API | Result Type | Duplicate Key Handling | Mutability / Purpose |
| --- | --- | --- | --- |
| `toUnmodifiableMap(keyMapper, valueMapper)` (Java 10) | `Map<K,U>` | `IllegalStateException` on duplicate keys | **Unmodifiable** result; rejects null keys/values. |
| `toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)` (Java 10) | `Map<K,U>` | Merges `U` values | **Unmodifiable** result; rejects nulls. |
| `toMap(keyMapper, valueMapper)` | `Map<K,U>` | Throws on duplicate keys by default | API does not guarantee concrete type, mutability, iteration order, or thread safety. |
| `toMap(keyMapper, valueMapper, mergeFunction)` | `Map<K,U>` | Merges `U` values | Does not guarantee concrete type/mutability. |
| `toMap(keyMapper, valueMapper, mergeFunction, mapFactory)` | `M extends Map<K,U>` | Merges using provided function | Can choose a concrete map supplier, e.g., `LinkedHashMap::new`. |
| `groupingBy(classifier)` | `Map<K,List<T>>` | Collects multiple `T`s into a `List` per key | Appropriate when keeping **all elements in each group**, unlike merging into a single `U`. |

### 9.1. When to use `groupingBy` instead of `toUnmodifiableMap`?

Suppose you need **all `Row`s** for each region, not the sum of quantities:

```java
var groups = rows.stream().collect(
        Collectors.groupingBy(Row::region));
// Map<String, List<Row>>
```

Here the value type is **`List<Row>`**, not `Integer`. If business logic requires publishing a result that is unmodifiable at both the map level and the sublist level, you must design a **deep-enough defensive snapshot** for the nested containers; wrapping only the outer map does not make all inner `List`s immutable.

When you need summed quantities, `toUnmodifiableMap(Row::region, Row::quantity, Integer::sum)` is more direct and has type `Map<String,Integer>`.

### 9.2. When is a map factory needed?

If you need a **modifiable** result with a guaranteed implementation:

```java
var mutableIndex = rows.stream().collect(
        Collectors.toMap(
                Row::code,
                Row::quantity,
                (previous, current) -> previous,
                java.util.LinkedHashMap::new));
```

This is the overload taking `Supplier<M>`. With `LinkedHashMap::new`, `M` is inferred as `LinkedHashMap<String,Integer>`; the caller can update the resulting map. Do not assume `toUnmodifiableMap` supports a map factory — it **has no** such overload.

If you only use `Collectors.toMap(keyMapper,valueMapper)`, the Javadoc does not guarantee that the result is always a `HashMap` or always mutable. When mutability is part of the contract, choose an overload with an appropriate map factory or create a mutable copy as required.

## 10. Common Pitfalls When Inferring T, K, U

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Equating `T` with `K` or `U` | `T` is the Stream element type; `K/U` are mapper **result** types. | Write down `Stream<T>` and both mapper signatures before concluding. |
| Taking `T` from the source List after `map(...)` | `map` can turn `Stream<Row>` into `Stream<String>`. | Trace step-by-step and take `T` right before `collect`. |
| Writing `Map<String,int>` | Java generics do not accept primitives. | Use `Map<String,Integer>`, rely on boxing, or intentionally map another value type. |
| Thinking `var` makes the Map type dynamic | `var` infers the static type from the initializer. | Verify the type with an explicit assignment when needed. |
| Thinking every separated collector with `var` fails | Method references can carry enough type inference information. | Evaluate the mapper form, type witnesses, and available target types. |
| Extracting `var collector = toUnmodifiableMap(x->x.code(),...)` without giving `x`'s type | No Stream type provides a target for the lambda; the compiler cannot infer from method names. | Declare `Collector<Row,...>`, use a type witness, or specify explicit lambda types. |
| Using `Integer::sum` when `U` is `Long` | The merge signature must match `BinaryOperator<U>`. | Use `Long::sum` and a value mapper returning `Long`. |
| Not handling duplicate keys | Two elements with the same `K` throw `IllegalStateException` in the two-argument overload. | Use a merge function per contract or check duplicates beforehand. |
| Letting mappers return null | `toUnmodifiableMap` rejects null keys/values. | Validate/filter or represent missing data per contract; do not mix multiple errors in one test case. |
| Calling `put` on a map from `toUnmodifiableMap` | The resulting map is unmodifiable. | Use `toMap` with a mutable supplier when updates are needed. |
| Capturing `Map.toString()` and asserting key order | Unmodifiable maps have no iteration order contract. | Test `get(key)`, `size()`, `containsKey`, and static types. |
| Thinking unmodifiable means deep immutable | Value objects inside the map may be mutable. | Use immutable values / defensive copies if a stable snapshot is needed. |

### Type Inference Does Not Replace Data Validation

Even when code has the exact right type `Map<String,Integer>`, a data source with two rows sharing a code will still make the collector throw `IllegalStateException`. Conversely, a mapper returning an appropriate numeric type that produces `null` for a code can cause `NullPointerException`. Type inference resolves **compile-time compatibility**; duplicates and nulls are **runtime constraints**.

Do not overuse casts just to satisfy the compiler. A cast `(Number) row.quantity()` may be right if the API requires `Map<String,Number>`, but using it without reason can hide an unclear data contract.

## 11. Practice Exercises for Identifying the Three Types (with Answers)

### Exercise 1 — Basic reading

Given `List<Row> rows` and `Row.code():String`, `Row.quantity():int`:

```java
var map = rows.stream().collect(
        Collectors.toUnmodifiableMap(Row::code, Row::quantity));
```

**Answer:** `T=Row`; `K=String`; `U=Integer` (boxed from `int`). The static type of `map` is `Map<String,Integer>`, and the result is unmodifiable.

### Exercise 2 — Swapping the two mappers

```java
var map = rows.stream().collect(
        Collectors.toUnmodifiableMap(Row::quantity, Row::code));
```

**Answer:** `T=Row`; `K=Integer`; `U=String`; result `Map<Integer,String>`. You must ensure quantities do not collide, or choose a merge function.

### Exercise 3 — `map(...)` before `collect`

```java
var lengths = rows.stream().map(Row::code).collect(
        Collectors.toUnmodifiableMap(
                Function.identity(), String::length));
```

**Answer:** `T=String` because `map(Row::code)` transformed the Stream; `K=String` from identity; `U=Integer` from `String::length` (returns `int`). Result `Map<String,Integer>`. Distinguish the input `T` from the original `List<Row>` element type.

### Exercise 4 — Duplicate region keys

Two Rows have region `north` with quantities 2 and 5:

```java
var totals = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::region, Row::quantity, Integer::sum));
```

**Answer:** `Map<String,Integer>`; `totals.get("north")==7`. If `Integer::sum` is removed, the call may compile but throws `IllegalStateException` upon encountering two `north` keys.

### Exercise 5 — Changing U from Integer to Long

```java
var totals = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::region,
                row -> (long) row.quantity(),
                Long::sum));
```

**Answer:** `T=Row`, `K=String`, `U=Long`, result `Map<String,Long>`. `Long::sum` matches the value type. Do not replace it with `Integer::sum` when `U=Long`.

### Exercise 6 — Inferring a collector in a separate variable

Given:

```java
var collector = Collectors.toUnmodifiableMap(
        row -> row.code(), row -> row.quantity());
```

**Answer:** This is an example lacking type information for the lambda parameter `row` when there is no target type from outer context. You can fix it with:

```java
Collector<Row, ?, Map<String, Integer>> collector =
        Collectors.toUnmodifiableMap(
                row -> row.code(), row -> row.quantity());
```

or `Collectors.<Row,String,Integer>toUnmodifiableMap(...)`. If changed to method references `Row::code`, `Row::quantity`, the compiler can infer it in this case even with a `var` variable.

### Exercise 7 — Runtime object type is not U

```java
var map = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::code, row -> (Number) row.quantity()));
```

**Answer:** `U=Number`; `map` is `Map<String,Number>`. The boxed values may be `Integer` at runtime, but that does not make the map's static type `Map<String,Integer>`.

### Exercise 8 — Null error

```java
var one = rows.stream().limit(1).collect(
        Collectors.toUnmodifiableMap(
                row -> (String) null, Row::quantity));
```

**Answer:** The call compiles and has static type `Map<String,Integer>`, but throws `NullPointerException` because the key mapper returns null. Do not "work around" null with another cast; handle input data or null rules according to business logic.

### Exercise 9 — Choosing a mutable map with insertion order

Requirement: a `LinkedHashMap<String,Integer>` so you can still call `put` and preserve insertion order. Choose the collector:

```java
var map = rows.stream().collect(
        Collectors.toMap(
                Row::code, Row::quantity,
                (previous, current) -> previous,
                java.util.LinkedHashMap::new));
```

**Answer:** The `toMap` overload with a supplier yields `M extends Map<K,U>`; `M` is inferred as `LinkedHashMap<String,Integer>`. That is a different choice from `toUnmodifiableMap` when the result needs to be edited.

### Exercise 10 — Look at types, but do not guess meaning

```java
var totals = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::region, Row::quantity, Integer::sum));
var counts = rows.stream().collect(
        Collectors.toUnmodifiableMap(
                Row::region, row -> 1, Integer::sum));
```

**Answer:** Both are `Map<String,Integer>`. Yet `totals.get("north")==7` and `counts.get("north")==2`. **Identical inferred types do not mean identical business semantics**; you must read the value mapper's logic.

## 12. Review Checklist Before Using a Map Collector

- [ ] Identify `Stream<T>` right before `collect`, after all `filter/map/flatMap` steps.
- [ ] Read the return type of `keyMapper` to determine `K`.
- [ ] Read the return type of `valueMapper` to determine `U`, including primitive boxing.
- [ ] Understand `Collector<T,?,Map<K,U>>`: the middle wildcard does not represent the key or value type.
- [ ] Distinguish the `Map<K,U>` result of `toUnmodifiableMap` from the supplier-based map type `M` of `toMap`.
- [ ] Do not mistake `var` for dynamic typing; verify with a `Map<K,U>` assignment if you want to prove the type.
- [ ] When extracting a collector separately, ensure lambdas have type context or use method references / type witnesses / explicit declarations.
- [ ] If keys can collide, explicitly choose between failing or merging, and match `U`.
- [ ] Never let mappers return null when using `toUnmodifiableMap`.
- [ ] Do not call mutating operations on unmodifiable results.
- [ ] Do not rely on map iteration order or concrete implementations not guaranteed by Javadoc.
- [ ] When using parallel streams, choose an associative, side-effect-free merge function.
- [ ] Run `MapCollectorInferenceLab.java` and verify all **15 lines of stdout** match.

## 13. Conclusion

For map collectors, infer types in the order **`Stream<T>` → `keyMapper: T→K` → `valueMapper: T→U` → `Collector<T,?,Map<K,U>>` → `Map<K,U>`**. `var` simply lets you omit the local variable type name after the compiler already knows the expression's type; it does not alter generic contracts. When keys can collide, you must decide on a merge policy; when data must be modified after collection, choose a different collector or map factory. This is an essential Java 10 mechanism that continues to apply on modern JDKs.

## Official Documentation

- [Oracle Java SE 25 — `Collectors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): signatures of `toUnmodifiableMap`, `toMap`, `groupingBy`, duplicate keys, nulls, and mutability.
- [Oracle Java SE 25 — `Collector`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.html): roles of `T` (input), `A` (accumulator), and `R` (result).
- [Oracle Java SE 25 — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `map`, `filter`, `collect`, and Stream generic types.
- [Oracle Java SE 25 — `Function`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html): `Function<? super T, ? extends R>` and `Function.identity()`.
- [Java Language Specification `15.12 — Method Invocation Expressions`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): target typing, overload resolution, and generic method invocation.
- [Java Language Specification `18 — Type Inference`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): constraint foundation for generic type inference.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): `var`, static typing, and initializer inference scope.
