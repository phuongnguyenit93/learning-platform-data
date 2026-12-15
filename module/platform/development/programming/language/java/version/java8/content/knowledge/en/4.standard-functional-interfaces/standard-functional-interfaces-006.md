# BiPredicate, BiFunction, and BiConsumer in Java 8: Two-Parameter Contracts and Modern Usage

## 1. Lesson objectives

The three interfaces `BiPredicate<T,U>`, `BiFunction<T,U,R>`, and `BiConsumer<T,U>` belong to `java.util.function`, introduced in Java 8 and **still standard APIs used on modern JDKs**. They allow passing behavior that accepts **two arguments**, with three different outcome categories: a boolean condition, a computed result, and an action returning no value.

After this lesson, you will be able to:

- Choose the right interface when handling two parameters; accurately read and explain the generic types `T`, `U`, and `R`.
- Write lambdas or method references with the right signature; call `test`, `apply`, and `accept`.
- Combine conditions with `and`, `or`, `negate`; chain transformations with `andThen`; chain actions with `BiConsumer.andThen`.
- Use these interfaces in `Map.forEach`, `Map.replaceAll`, and when integrating with Stream; understand limitations regarding side effects, null, exceptions, and thread safety.
- Compile and run a standalone Java program and verify its output.

Use a **vendor-supported/updated JDK**, such as an LTS JDK line suitable for your project. The main examples use syntax and APIs from Java 8 for convenient compatibility checking with `javac --release 8`; no legacy Java 8 runtime installation is required. Deprecated APIs or code relying on internal JDK behavior are excluded.

## 2. Exact comparison of the three contracts

| Functional interface | Abstract method (SAM) | Inputs | Output | Purpose |
| --- | --- | --- | --- | --- |
| `BiPredicate<T,U>` | `boolean test(T t, U u)` | Two values of types `T` and `U` | `boolean` | Test a condition |
| `BiFunction<T,U,R>` | `R apply(T t, U u)` | Two values of types `T` and `U` | One value of type `R` | Transform or compute |
| `BiConsumer<T,U>` | `void accept(T t, U u)` | Two values of types `T` and `U` | Returns no value | Perform an effect/action |

All three are **functional interfaces**: each has a single abstract method implemented via a lambda or method reference. They can still have additional default methods and remain functional interfaces. Generics `T` and `U` can be the same or different depending on the problem; only `BiFunction` has a return type `R`.

### Minimal example

~~~java
import java.util.function.BiConsumer;
import java.util.function.BiFunction;
import java.util.function.BiPredicate;

// Statements placed inside a method:
BiPredicate<String, Integer> longEnough =
    (text, minimum) -> text != null && text.length() >= minimum;

BiFunction<Integer, Integer, Integer> sum =
    (left, right) -> left + right;

BiConsumer<String, Integer> printScore =
    (name, score) -> System.out.println(name + ": " + score);

System.out.println(longEnough.test("Java", 4)); // true
System.out.println(sum.apply(2, 3));             // 5
printScore.accept("Lan", 90);                    // Lan: 90
~~~

In `BiPredicate<String,Integer>`, the compiler infers `text` is `String` and `minimum` is `Integer`. With `BiFunction<Integer,Integer,Integer>`, both arguments and the result are `Integer`; when performance for primitive arithmetic matters, a specialized variant can reduce boxing (section 9).

The three methods have distinct names and are **not interchangeable**: `test` returns boolean; `apply` returns `R`; `accept` returns `void`. Never assign a lambda that only calls `println` to `BiFunction<String,Integer,String>`: that method must return a `String`.

## 3. BiPredicate<T,U>: a condition taking two parameters

A `BiPredicate<T,U>` describes a predicate depending on **both arguments** or an object plus a configuration value. Example checking whether an order meets a minimum value:

~~~java
import java.util.function.BiPredicate;

// Inside a method, with an Order type having a subtotal() method:
BiPredicate<Order, Integer> meetsMinimum =
    (order, minimum) -> order.subtotal() >= minimum;

// meetsMinimum.test(order, 200) returns true or false.
~~~

This snippet requires an `Order` class, defined in full in section 7's program. The second parameter allows reusing the same condition across multiple thresholds instead of hard-coding `200` inside the lambda body.

### Combining with and, or, negate

`BiPredicate` has three important default methods:

- `first.and(second)`: result is true only if both are true, **short-circuiting** if `first` returns false.
- `first.or(second)`: result is true if at least one condition is true, **short-circuiting** if `first` returns true.
- `first.negate()`: inverts the boolean result of the existing condition.

~~~java
import java.util.function.BiPredicate;

// Placed inside a method:
BiPredicate<Integer, Integer> greaterThan =
    (number, limit) -> number > limit;

BiPredicate<Integer, Integer> even =
    (number, ignoredLimit) -> number % 2 == 0;

BiPredicate<Integer, Integer> bigAndEven = greaterThan.and(even);
BiPredicate<Integer, Integer> bigOrEven = greaterThan.or(even);

System.out.println(bigAndEven.test(8, 5)); // true
System.out.println(bigAndEven.test(7, 5)); // false
System.out.println(bigOrEven.test(4, 5));  // true
System.out.println(greaterThan.negate().test(3, 5)); // true
~~~

**Subtle point:** In `and`/`or`, both predicates receive **the same pair of arguments in the same order**. `even` in the example does not need the limit argument, so it names it `ignoredLimit` for clarity. A predicate may ignore one argument, yet if two conditions actually need two parameters with **different** meanings, do not force them together with `and` and mislead readers about the passed data.

**Do not rely on side effects** inside a predicate: short-circuiting means the second predicate sometimes will not run. For conditions intended for Streams or parallel APIs, prefer functions that do not modify shared state.

### Be careful with null and negate

~~~java
BiPredicate<String, Integer> valid =
    (text, minLength) -> text != null && text.length() >= minLength;

// valid.test(null, 1) is false.
// valid.negate().test(null, 1) will be true!
~~~

Negating a condition that includes a null check can make null satisfy the negated condition. If null represents invalid data, validate inputs **before** invoking the predicate or separate "valid data" from "business rule". Do not assume `negate()` means "reverse validity check".

## 4. BiFunction<T,U,R>: computing from two parameters

`BiFunction<T,U,R>` accepts two values and returns a result of type `R`. The result can share a type with the parameters or be completely different:

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> multiply =
    (a, b) -> a * b;

BiFunction<String, Integer, String> label =
    (name, quantity) -> name + " x " + quantity;

System.out.println(multiply.apply(3, 4)); // 12
System.out.println(label.apply("Sách", 2)); // Sách x 2
~~~

`T`/`U`/`R` do not have to be the same type. For example, `BiFunction<Order, Integer, String>` can take an order and a delivery fee and return a display string; however, keep numeric calculation separate from presentation if you still need to work with the numeric value.

### andThen only transforms the result

`BiFunction.andThen(Function<? super R,? extends V>)` appends a **single-parameter** function that operates only on the return value of `apply`:

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> total =
    (price, fee) -> price + fee;

BiFunction<Integer, Integer, String> display =
    total.andThen(value -> value + " VND");

System.out.println(display.apply(100, 15)); // 115 VND
~~~

Processing flow:

~~~text
(price=100, fee=15)
        |
        v
BiFunction.apply -> 115
        |
        v
Function<Integer,String> -> "115 VND"
~~~

`andThen` does not add a third argument to `BiFunction` and does not run before `apply`. If `apply` throws an exception, the next step does not run. If `after` is null, `andThen(null)` throws `NullPointerException`. For real monetary calculations, consider `BigDecimal` or explicit integer minor units and handle overflow; simple examples here focus on learning the two-parameter contract.

### When to use BinaryOperator instead of BiFunction?

`BinaryOperator<T>` **extends** `BiFunction<T,T,T>`, fitting when **both inputs and the output share one type**, especially combining/reducing operations:

~~~java
import java.util.function.BinaryOperator;

BinaryOperator<Integer> max = (a, b) -> a >= b ? a : b;
System.out.println(max.apply(3, 8)); // 8
~~~

`BinaryOperator` expresses a tighter type constraint; `BiFunction<Integer,Integer,Integer>` can still be used. When the output type differs from the input types, `BiFunction` is the right choice.

## 5. BiConsumer<T,U>: performing an action with two parameters

`BiConsumer<T,U>` returns no result. It is commonly used for actions with explicit side effects, such as logging, updating a managed value, or processing key/value pairs.

~~~java
import java.util.function.BiConsumer;

BiConsumer<String, Integer> announce =
    (name, count) -> System.out.println(name + " có " + count + " đơn");

announce.accept("Lan", 3);
// Prints: Lan có 3 đơn
~~~

### andThen chains two actions in order

~~~java
import java.util.function.BiConsumer;

BiConsumer<String, Integer> print =
    (name, score) -> System.out.println(name + ": " + score);

BiConsumer<String, Integer> audit =
    (name, score) -> System.out.println("Đã ghi: " + name);

BiConsumer<String, Integer> both = print.andThen(audit);
both.accept("Mai", 8);
~~~

Stdout:

~~~text
Mai: 8
Đã ghi: Mai
~~~

Both consumers receive the **same two arguments**, running in the order `print` then `audit`. If the first consumer throws an exception, the second consumer **is not** executed. `andThen` is not a transaction: side effects from the first consumer may already have occurred even if the second fails.

**Production note:** Logging must not expose sensitive information. When a consumer makes network calls, writes to a DB, or mutates state, define separate error/retry/idempotency rules; chaining with `andThen` does not create automatic rollback.

## 6. Where do these three interfaces appear in the Java API?

### Map.forEach uses BiConsumer

`Map.forEach(BiConsumer<? super K,? super V>)` passes each key/value pair to `accept`:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
stock.put("A", 3);
stock.put("B", 1);

stock.forEach((code, amount) ->
    System.out.println(code + "=" + amount));
// A=3
// B=1
~~~

Here `LinkedHashMap` preserves iteration order by insertion order under its default configuration; `HashMap` does not promise the same order. If output or business logic depends on order, choose a structure with the corresponding ordering contract.

### Map.replaceAll uses BiFunction

`Map.replaceAll(BiFunction<? super K,? super V,? extends V>)` receives the old key/value and returns the new value:

~~~java
stock.replaceAll((code, quantity) -> quantity + 1);
// A changes from 3 to 4; B changes from 1 to 2.
~~~

This is an **in-place map mutation** operation, unlike `Stream.map` which creates a new Stream of results. Do not use `replaceAll` if you only want to read/transform output without updating the data. For some Map implementations, mutation may be unsupported or have different concurrency constraints; check the contract of the implementation in use.

### Map.compute/merge and null limits

`Map.compute` takes a `BiFunction<? super K,? super V,? extends V>` to recompute a value from a key and its existing value. Some calls may pass `null` as the old value (when no mapping exists); returning `null` can **remove the mapping**. Therefore, do not return `null` accidentally.

~~~java
// Used in a method with an initialized Map<String, Integer> stock:
stock.compute("A", (code, oldValue) ->
    oldValue == null ? 1 : oldValue + 1);
~~~

The example above increments A or inserts A with value 1 if absent. Under concurrency, especially with `ConcurrentHashMap`, read and follow the implementation's semantics: the callback may be subject to retry/atomicity rules and should not contain external effects that are unsafe to repeat.

### Using BiPredicate with Stream.filter

`Stream.filter` accepts `Predicate<T>` (**one parameter**), so you cannot pass `BiPredicate<Order,Integer>` directly into `filter`. You can **fix one parameter** using a lambda:

~~~java
// Given List<Order> orders and BiPredicate<Order,Integer> accepted:
int minimum = 200;
List<Order> result = orders.stream()
    .filter(order -> accepted.test(order, minimum))
    .collect(java.util.stream.Collectors.toList());
~~~

This integration snippet requires `Order` and `accepted` defined, as in section 7. Filtering behavior should be pure, without modifying `orders` or shared state inside the predicate. Do not assume Streams execute in parallel or are faster than loops in every situation.

## 7. Complete practice program, deterministic output

Create the file **`BiInterfacesPractice.java`** saved as UTF-8. The example models orders, combines filters, computes totals with a delivery fee, executes two actions, and updates inventory. Everything uses APIs available since Java 8, yet runs on modern JDKs.

~~~java
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BiConsumer;
import java.util.function.BiFunction;
import java.util.function.BiPredicate;
import java.util.stream.Collectors;

public class BiInterfacesPractice {
    static final class Order {
        final String code;
        final int quantity;
        final int unitPrice;

        Order(String code, int quantity, int unitPrice) {
            this.code = code;
            this.quantity = quantity;
            this.unitPrice = unitPrice;
        }

        int subtotal() {
            return quantity * unitPrice;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
            new Order("A", 2, 120),
            new Order("B", 1, 80),
            new Order("C", 3, 100)
        );

        BiPredicate<Order, Integer> meetsMinimum =
            (order, minimum) -> order.subtotal() >= minimum;

        BiPredicate<Order, Integer> validOrder =
            (order, minimum) ->
                order.quantity > 0
                && order.unitPrice > 0
                && minimum >= 0;

        BiPredicate<Order, Integer> accepted =
            meetsMinimum.and(validOrder);

        List<String> acceptedCodes = orders.stream()
            .filter(order -> accepted.test(order, 200))
            .map(order -> order.code)
            .collect(Collectors.toList());

        System.out.println(
            "Đơn đạt: " + String.join(", ", acceptedCodes));

        BiFunction<Order, Integer, Integer> addDelivery =
            (order, deliveryFee) -> order.subtotal() + deliveryFee;

        BiFunction<Order, Integer, String> display =
            addDelivery.andThen(total -> total + " VND");

        System.out.println("Tổng A: " + display.apply(orders.get(0), 10));

        BiConsumer<Order, String> print =
            (order, prefix) -> System.out.println(prefix + order.code);

        BiConsumer<Order, String> audit =
            (order, prefix) ->
                System.out.println("Đã ghi: " + order.code);

        print.andThen(audit).accept(orders.get(0), "Kiểm tra: ");

        Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
        stock.put("A", 3);
        stock.put("B", 1);

        stock.replaceAll((code, quantity) -> quantity + 1);
        stock.forEach((code, quantity) ->
            System.out.println("Kho " + code + ": " + quantity));

        System.out.println(
            "B bị loại: " + accepted.negate().test(orders.get(1), 200));
    }
}
~~~

In a terminal, from the directory containing the file, with `javac` supporting target 8:

~~~text
javac --release 8 -encoding UTF-8 BiInterfacesPractice.java
java BiInterfacesPractice
~~~

If your project only runs a current JDK, you can compile with `javac -encoding UTF-8 BiInterfacesPractice.java` per your toolchain. `--release 8` is only needed when Java 8 API/bytecode compatibility is required and does not replace testing dependent libraries.

**Expected stdout (7 lines, exact order):**

~~~text
Đơn đạt: A, C
Tổng A: 250 VND
Kiểm tra: A
Đã ghi: A
Kho A: 4
Kho B: 2
B bị loại: true
~~~

### Detailed output explanation

1. `A` has subtotal `2 × 120 = 240` and `C` has subtotal `3 × 100 = 300`; both meet the `200` threshold with valid data. `B` is only `1 × 80 = 80`, failing the threshold. Stream preserves order A then C, printing `Đơn đạt: A, C`.
2. `addDelivery.apply(A, 10)` computes `240 + 10 = 250`. `andThen` only formats the integer result into `"250 VND"`.
3. `print.andThen(audit)` receives the same `Order A` and prefix; `print` prints `Kiểm tra: A` then `audit` prints `Đã ghi: A`.
4. `LinkedHashMap` preserves insertion order A then B. `replaceAll` increments `3→4` and `1→2`; `forEach` prints in that exact order.
5. `accepted.test(B,200)` is false; `accepted.negate().test(B,200)` is true.

### Quick check using business assertions

To verify logic rather than only reading stdout, you can place **before the closing brace of `main`**:

~~~java
if (!accepted.test(orders.get(0), 200)
        || accepted.test(orders.get(1), 200)
        || !accepted.test(orders.get(2), 200)
        || addDelivery.apply(orders.get(0), 10) != 250) {
    throw new AssertionError("Verification failed");
}
~~~

If the condition fails, the program throws `AssertionError`. This is an add-on snippet, not a standalone file. In real projects, move similar checks into JUnit and add error/boundary cases.

## 8. Common mistakes when working with two parameters

### Wrong interface due to misunderstanding the output

~~~java
// WRONG: BiConsumer returns no result, BiFunction must return a result.
// BiFunction<Integer, Integer, Integer> bad = (a, b) -> System.out.println(a + b);

// RIGHT: to compute, use BiFunction.
BiFunction<Integer, Integer, Integer> sum = (a, b) -> a + b;

// RIGHT: to print, use BiConsumer.
BiConsumer<Integer, Integer> log = (a, b) -> System.out.println(a + b);
~~~

### Using BiPredicate in filter without binding the second parameter

~~~java
// WRONG: filter takes Predicate<Order>, not BiPredicate<Order,Integer>.
// orders.stream().filter(accepted);

// RIGHT:
orders.stream().filter(order -> accepted.test(order, 200));
~~~

### Misunderstanding andThen

With `BiFunction`, `andThen` takes a `Function<R,V>` that processes the **result**; it does not modify the first or second input. With `BiConsumer`, `andThen` takes another `BiConsumer<T,U>`, running two actions on the **same pair of arguments**. The two `andThen` methods have completely different contracts.

### Wrong generic type order

`BiFunction<String,Integer,Boolean>` takes `String` first, `Integer` second, and returns `Boolean`. Swapping to `apply(2, "A")` causes a compiler error. Lambda parameter names do not determine types; the **target type** does.

### Misconceptions about checked exceptions

The SAM methods `test`/`apply`/`accept` **do not declare checked exceptions**. If a lambda body calls `Files.readAllBytes(...)` which can throw `IOException`, you must handle it inside the lambda or design a different interface/adapter with an appropriate contract. Do not try adding `throws IOException` to the lambda or enclosing method signature assuming that resolves it.

### Assuming a lambda runs immediately upon creation

A lambda expression creates a behavior. The lambda body executes when invoked via `test`/`apply`/`accept` or by a framework using it. Likewise, intermediate Stream operations like `filter` are typically lazy; actual behavior runs when a terminal operation executes. This affects when exceptions and side effects occur.

### Keeping mutable state inside a lambda

If a `BiConsumer` writes to a shared list from multiple threads, the program can hit race conditions. `Map.forEach` on a regular Map does not automatically make processing atomic or thread-safe. Avoid sharing mutable state when possible; if sharing is required, choose synchronization tools or concurrent structures with the right contract.

## 9. Related useful APIs and how to choose

| API | Difference | Use when |
| --- | --- | --- |
| `Predicate<T>` | One argument → boolean | Single-input condition, e.g. `Stream.filter` |
| `BiPredicate<T,U>` | Two arguments → boolean | Condition needing an object and a threshold/config |
| `Function<T,R>` | One argument → `R` | Transforming one value |
| `BiFunction<T,U,R>` | Two arguments → `R` | Combining two inputs to compute/transform |
| `BinaryOperator<T>` | Two `T`s → one `T` | Combining operation, `reduce`, same-type values |
| `Consumer<T>` | One argument → `void` | Single-input action |
| `BiConsumer<T,U>` | Two arguments → `void` | Action with key/value or object/context |
| `ToIntBiFunction<T,U>` | Two arguments → primitive `int` | Integer result, reducing boxing when appropriate |
| `ObjIntConsumer<T>` | One object and one `int` → `void` | Action needing an object and a primitive int parameter |

`BiPredicate` uses a primitive boolean return so there is no boxing on the **result**, though `T`/`U` remain reference type parameters (generics cannot take primitives directly). `ToIntBiFunction<T,U>` returns primitive `int` via `applyAsInt`; `ObjIntConsumer<T>` takes `T` and `int` via `accept`.

Avoid premature optimization by switching every callback to primitive variants. Only worry about boxing when volume and performance measurements show it is significant, and the consuming API accepts that functional type.

## 10. Writing clear code with functional interfaces

1. **Choose the interface by semantics**, not lambda brevity. Conditions use `BiPredicate`, computations use `BiFunction`, actions use `BiConsumer`.
2. **Name parameters by role**: `(order, minimumTotal)` is clearer than `(x, y)` in business logic. The second parameter may be context, a threshold, or config; document its units.
3. **Separate computation from side effects**: use `BiFunction` to compute numbers and `BiConsumer` to display/record; this makes testing easier.
4. **Keep ordering and conditions intentional**: `and`/`or` short-circuit; `andThen` runs sequentially. Do not rely on side effects in predicates to ensure every step runs.
5. **Validate invalid inputs early**: null, negative numbers, wrong units, overflow. Examples using `int` for money teach interface usage and are not production currency models.
6. **Keep APIs maintained**: use up-to-date JDK and dependency versions; these interfaces remain standard APIs, with no need for custom replacements without clear benefit.
7. **Test both success and failure paths**: for `BiPredicate` test true/false boundaries; for `BiFunction` test outputs/exceptions; for `BiConsumer` test effect ordering and error handling when later steps fail.
8. **Do not force every callback into a lambda**: method references or named methods are often clearer when a lambda body is complex or reused.

## 11. Practice exercises

**Exercise 1 — BiPredicate and thresholds:** Using the A/B/C order list in section 7, change the threshold `200` to `250`. Predict the selected orders. Answer: only **C**, because A=240, B=80, C=300. Try `accepted.negate().test(A,250)` and explain why it is true.

**Exercise 2 — Combining with or:** Define `BiPredicate<Order,Integer> highQuantity = (order, ignored) -> order.quantity >= 3;`. Combine `meetsMinimum.or(highQuantity)`. Test threshold 250; C satisfies both, A/B satisfy neither. Change B's quantity to 3 to observe short-circuiting and the new result.

**Exercise 3 — BiFunction's andThen:** Change A's delivery fee from 10 to 20; `display.apply(A,20)` becomes `260 VND`. Write an `andThen` returning a DTO object containing the amount and label instead of just concatenating a string.

**Exercise 4 — BiConsumer and errors:** Create a first consumer printing `"Đã nhận"` and a second consumer intentionally throwing `IllegalStateException`. Verify the first step still prints before the exception; explain why `andThen` does not roll back automatically.

**Exercise 5 — Map and ordering:** Replace `LinkedHashMap` with `HashMap`. Explain why you must not write tests expecting identical print order across environments when the Map contract does not specify ordering. Perform `replaceAll` and verify new values by key rather than by iteration order.

**Exercise 6 — Stream adapter:** Create a helper taking `BiPredicate<Order,Integer>` and a minimum value, returning a `Predicate<Order>` via `order -> rule.test(order, minimum)`. Use it with `Stream.filter`; explain the concept of "fixing" (binding) the second parameter.

**Exercise 7 — Primitive types:** Replace `BiFunction<Order,Integer,Integer>` with `ToIntBiFunction<Order,Integer>` for the numeric calculation; use `applyAsInt` instead of `apply` and observe the difference in return type. If string formatting is needed, convert the result to a string in a separate step.

**You have met the objectives when** you choose the right interface among the three, know each method signature, use `and`/`or`/`negate` and `andThen` accurately, explain `Map`/`Stream` integration, run a standalone program with exact stdout, and distinguish pure logic from side effects.

## 12. Official documentation

- Java SE API `BiPredicate`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/BiPredicate.html
- Java SE API `BiFunction`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/BiFunction.html
- Java SE API `BiConsumer`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/BiConsumer.html
- Java SE API `Map` and `forEach`/`replaceAll`/`compute`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html
- Java Language Specification, lambda expressions: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27

These links serve to verify APIs and behavior on current JDKs. Check documentation for your project's exact version when implementing, especially concurrency semantics and dependent library limits.
