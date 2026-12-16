# Multi-Parameter Functions and Obstacles to Direct Composition

Function composition is often introduced with a very neat picture: the first function returns the value that the second function needs, so we can join them into a new transformation. For two single-parameter functions, Java immediately provides `Function.andThen` and `Function.compose`. Yet many business functions do not take just one parameter: pricing needs an **order and a discount policy**, authorization checks need a **user and a resource**, distance calculation needs **two points**, and message formatting may need **data, locale, and timezone**.

When the preceding step's output supplies only **one of several parameters** of the next step, direct composition hits obstacles: missing data, type mismatches, unclear argument order, and uncertainty about where the remaining parameter comes from. Java has `BiFunction`, yet it does not automatically solve every case where `A -> B` needs to connect to `(B,C) -> D`. This lesson teaches how to view that obstacle as **an input-modeling problem**, then pick the right strategy: **partial application**, **currying**, **packaging parameters in a record**, **combining two branches from one source**, or **bringing context into the orchestration boundary**.

This lesson belongs to the **Function Composition** chapter of the **FUNCTIONAL_PROGRAMMING** module. The broader goal of the module is understanding pure functions, immutable data, higher-order functions, composition, recursion, and lazy evaluation, along with reasoning about side effects and trade-offs when applying functional style in Java design. Thus, beyond syntax, we discuss semantics, testability, errors, performance, and readability.

> **Scope:** Examples use Java 17 or newer for `record` and standard APIs. Notations like `A -> B` are **mathematical notation**, not Java method definition syntax. Short snippets illustrate ideas per section; a standalone Java 17 example with full imports and `main` appears in the synthesis practice section. Do not use side-effecting callbacks merely to prove value equivalence laws.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the condition for directly composing two single-parameter functions.
2. Read the types of `Function<A,B>` and `BiFunction<A,B,C>` accurately.
3. Distinguish `BiFunction.andThen` (transforming the **result**) from supplying the **second input**.
4. Recognize situations where “the previous step's output only satisfies part of the next step's inputs”.
5. Use **partial application** to fix either the left or right parameter.
6. Use **currying** and **uncurrying** to convert representations of two-parameter functions.
7. Represent related parameters with **records/value objects** instead of overusing nested closures.
8. Use **fan-out** to compute two values from the same input and merge them with a `BiFunction`.
9. Distinguish **zipping two sources**, **merging two branches**, and **passing a fixed configuration**.
10. Account for null, checked exceptions, `Optional`/`Result`, and hidden dependencies when building adapters.
11. Preserve evaluation order, purity, and error contracts when refactoring pipelines.
12. Write tests for adapters, curry/uncurry laws, composition laws, and boundary cases.
13. Choose appropriately among multi-parameter Java methods, `BiFunction`, function factories, records, dedicated interfaces, and loops.

## 2. Reviewing the Condition for Composing Two Single-Parameter Functions

Given:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

We compose:

\[
(g\circ f):A\rightarrow C,
\quad (g\circ f)(a)=g(f(a)).
\]

In Java:

~~~java
import java.util.function.Function;

Function<String, Integer> parseLength = String::length;
Function<Integer, String> label = size -> "length=" + size;

Function<String, String> pipeline =
    parseLength.andThen(label);

System.out.println(pipeline.apply("JAVA")); // length=4
~~~

`parseLength` returns `Integer`, matching the type `label` accepts. The compiler has enough information to check the connection contract.

### Reading `compose` and `andThen` Correctly

~~~java
Function<String, String> equivalent =
    label.compose(parseLength);
~~~

Both `parseLength.andThen(label)` and `label.compose(parseLength)` execute **`parseLength` first, then `label`**.

**Mandatory condition:** the output type of the first function must be compatible with **the entire input type** of the second function.

## 3. Problem: The Next Step Needs Two Parameters

Suppose:

\[
f:A\rightarrow B,\qquad h:(B,C)\rightarrow D.
\]

We have `f(a)` of type `B`, yet `h` also needs a value `C`.

~~~text
   A -- f --> B -----+
                     |
                     v
                h(B, C) ---> D
                     ^
                     |
                  Where does C come from?
~~~

In Java:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

Function<String, Integer> length = String::length;
BiFunction<Integer, Integer, Integer> add = Integer::sum;

// DOES NOT COMPILE:
// Function<String, Integer> bad = length.andThen(add);
~~~

`Function.andThen` expects a `Function<? super Integer, ? extends R>`: a function taking **one** value compatible with `Integer`. Yet `add` is a `BiFunction<Integer,Integer,Integer>` requiring **two** arguments.

This is an **arity mismatch**, not the compiler “disliking syntax” or Java lacking lambda support.

## 4. `BiFunction` Has `andThen`, but It Does Something Else

Java `BiFunction<A,B,R>` **does** have `andThen(Function<? super R,? extends V>)`.

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> add = Integer::sum;
Function<Integer, String> describe = n -> "sum=" + n;

BiFunction<Integer, Integer, String> labeled =
    add.andThen(describe);

System.out.println(labeled.apply(3, 4)); // sum=7
~~~

Here `andThen` chains the **result of the BiFunction** into a **single-parameter function**:

\[
h:(A,B)\to R,\qquad k:R\to V
\]

\[
h.andThen(k):(A,B)\to V.
\]

It **does not** automatically supply the second argument of `h`. Specifically:

~~~java
Function<String, Integer> length = String::length;

// STILL DOES NOT COMPILE:
// Function<String,Integer> impossible = length.andThen(add);
~~~

If you already have **both arguments**, `BiFunction.andThen` is very useful; if you need to feed a unary pipeline into a `BiFunction`, you must **design the source of the remaining argument**.

## 5. Distinguishing Type Obstacles From Data Obstacles

Two related yet distinct problems:

1. **Type obstacle:** `Function.andThen` does not accept a `BiFunction` where a `Function` is expected.
2. **Data obstacle:** we only have `B=f(a)`, not the `C` value needed to call `h(B,C)`.

We can fix the **type** with a lambda:

~~~java
Function<String, Integer> length = String::length;
BiFunction<Integer, Integer, Integer> add = Integer::sum;

Function<String, Integer> withTen =
    length.andThen(value -> add.apply(value, 10));
~~~

Here the lambda `value -> add.apply(value,10)` has the right type `Integer -> Integer`. Yet **at the same time** we made a business decision: the second argument is **10**.

If a real project needs tax, customer, or exchange rate, do not hardcode a constant just to appease the compiler. First ask **which requirement determines the second argument**.

## 6. Four Possible Sources of the Missing Argument

Suppose `price: (Subtotal, Policy) -> Quote`, while the current pipeline only produces `Subtotal`.

| Source of `Policy` | Suitable model | Characteristic |
|---|---|---|
| Fixed for an entire batch | **Partial application / closure** | Pass policy into a function factory once |
| Supplied alongside each input | **Product type / record** | Stage accepts `PricingInput(Subtotal,Policy)` |
| Derived from the original input itself | **Fan-out** | Compute both subtotal and policy, then combine |
| Read from DB/config/clock during processing | **Imperative shell** captures snapshot | Decide read timing and error handling |

Examples:

~~~text
Fixed policy:
  Order --> subtotal --> [price with bound Policy] --> Quote

Policy per request:
  Order + Policy --> PricingInput --> quote --> Quote

Policy derived from input:
  Request ---+--> subtotal(Request) --+
             +--> policy(Request) ----+--> quote --> Quote
~~~

**There is no single adapter right for every problem.** The right model is the one faithful to **data provenance** and **business contracts**.

## 7. Partial Application: Fixing the Right Parameter

Suppose:

\[
h:(A,B)\rightarrow R.
\]

If `b` is already determined, we construct:

\[
h_b:A\rightarrow R,\qquad h_b(a)=h(a,b).
\]

Java:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.Objects;

static <A, B, R> Function<A, R> bindRight(
    BiFunction<? super A, ? super B, ? extends R> operation,
    B fixedRight
) {
    Objects.requireNonNull(operation, "operation");
    return left -> operation.apply(left, fixedRight);
}
~~~

Usage:

~~~java
BiFunction<Integer, Integer, Integer> add = Integer::sum;

Function<Integer, Integer> addTen =
    bindRight(add, 10);

System.out.println(addTen.apply(7)); // 17
~~~

Now `addTen` is an ordinary `Function<Integer,Integer>`, so it can be chained with `andThen`:

~~~java
Function<String, Integer> length = String::length;

Function<String, Integer> lengthPlusTen =
    length.andThen(addTen);

System.out.println(lengthPlusTen.apply("abc")); // 13
~~~

**Essence:** the adapter turns a two-parameter operation into a single-parameter operation by **remembering the second parameter**.

## 8. Partial Application: Fixing the Left Parameter

If you want to fix the first parameter:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.Objects;

static <A, B, R> Function<B, R> bindLeft(
    BiFunction<? super A, ? super B, ? extends R> operation,
    A fixedLeft
) {
    Objects.requireNonNull(operation, "operation");
    return right -> operation.apply(fixedLeft, right);
}
~~~

Subtraction example:

~~~java
BiFunction<Integer, Integer, Integer> subtract =
    (left, right) -> left - right;

Function<Integer, Integer> subtractFromHundred =
    bindLeft(subtract, 100);

Function<Integer, Integer> subtractFive =
    bindRight(subtract, 5);

System.out.println(subtractFromHundred.apply(7)); // 93
System.out.println(subtractFive.apply(7));        // 2
~~~

`bindLeft` and `bindRight` **differ when the operation is non-commutative**.

\[
bindLeft(subtract,100)(7)=100-7=93
\]

\[
bindRight(subtract,5)(7)=7-5=2.
\]

**Common design mistake:** naming a helper just `partial` and accidentally reversing parameter order. For subtraction, division, string concatenation, price/tax, and authorization, **the position of the fixed parameter carries meaning**.

## 9. Partial Application Does Not Invoke the Operation Immediately

~~~java
BiFunction<String, String, String> join =
    (prefix, value) -> prefix + value;

Function<String, String> withPrefix =
    bindLeft(join, "INV-");
~~~

At the time `withPrefix` is created, `join`'s concatenation **has not yet executed on a concrete value**.

~~~java
String first = withPrefix.apply("001"); // INV-001
String next = withPrefix.apply("002");  // INV-002
~~~

A function factory lets us prepare a rule once and apply it many times. The value `"INV-"` is captured in the closure.

**Do not confuse with Java's eager argument evaluation:** expressions passed into `bindLeft(join, someExpression())` are evaluated before `bindLeft` is called. Only `join.apply(fixedLeft, right)` is **deferred** until the returned callback is applied.

## 10. Currying: Changing the Shape of a Two-Parameter Function

*Currying* transforms:

\[
h:(A,B)\rightarrow R
\]

into:

\[
\operatorname{curry}(h):A\rightarrow(B\rightarrow R).
\]

In Java:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<A, Function<B, R>> curry(
    BiFunction<? super A, ? super B, ? extends R> operation
) {
    return left -> right -> operation.apply(left, right);
}
~~~

Usage:

~~~java
BiFunction<Integer, Integer, Integer> add = Integer::sum;

Function<Integer, Function<Integer, Integer>> curried =
    curry(add);

int value = curried.apply(10).apply(7); // 17
~~~

After calling `curried.apply(10)`, we obtain a `Function<Integer,Integer>` already holding 10. That step itself is **partial application** performed on the curried form.

### Currying Is Not Just Adding Parentheses

| Characteristic | BiFunction | Curried form |
|---|---|---|
| Type shape | `(A,B) -> R` | `A -> (B -> R)` |
| How to call | `f.apply(a,b)` | `f.apply(a).apply(b)` |
| Fixing first argument | Via adapter/lambda | `f.apply(a)` returns a new function |
| Passing to `Function.andThen` | Not directly due to arity mismatch | Can compose at each `Function` layer |
| API readability | Clear when both args are always present | Useful when partially applying frequently |

## 11. Uncurrying: Converting Back to Two-Parameter Form

If an API expects a `BiFunction` while we have a curried form:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> BiFunction<A, B, R> uncurry(
    Function<? super A, ? extends Function<? super B, ? extends R>>
        curried
) {
    return (a, b) -> curried.apply(a).apply(b);
}
~~~

Example:

~~~java
Function<Integer, Function<Integer, Integer>> curriedAdd =
    a -> b -> a + b;

BiFunction<Integer, Integer, Integer> addAgain =
    uncurry(curriedAdd);

System.out.println(addAgain.apply(4, 9)); // 13
~~~

Behaviorally on valid inputs:

\[
\operatorname{uncurry}(\operatorname{curry}(h))(a,b)=h(a,b).
\]

**Function objects do not have to be the same reference.** This is equivalence of **results and behavior**, not lambda object equality.

## 12. Currying Differs From Partial Application in Goal

**Currying** changes the **type/shape of a function**, turning a dual-parameter call into a chain of calls.

**Partial application** changes the **number of remaining unprovided parameters**, creating a function with fewer arguments by fixing values ahead of time.

Example:

~~~java
BiFunction<String, String, String> pair =
    (left, right) -> left + ":" + right;

// Direct partial application on BiFunction:
Function<String, String> asLeft =
    bindLeft(pair, "CODE");

// Currying first, then partial application:
Function<String, Function<String, String>> curriedPair =
    curry(pair);

Function<String, String> alsoAsLeft =
    curriedPair.apply("CODE");

System.out.println(asLeft.apply("X"));     // CODE:X
System.out.println(alsoAsLeft.apply("X")); // CODE:X
~~~

Do not equate the two terms. Many examples look alike because **partial application is a natural operation to perform after currying**.

## 13. Three Parameters: Add Another Layer or Use a Named Type?

Standard Java does not provide `TriFunction<A,B,C,R>` out of the box in `java.util.function`. If a three-parameter interface is needed:

~~~java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A a, B b, C c);
}
~~~

We can curry it into:

~~~java
static <A, B, C, R>
java.util.function.Function<A,
    java.util.function.Function<B,
        java.util.function.Function<C, R>>>
curry3(TriFunction<A, B, C, R> operation) {
    return a -> b -> c -> operation.apply(a, b, c);
}
~~~

Yet the type:

~~~text
Function<A, Function<B, Function<C, R>>>
~~~

can be **hard to read** in a multi-layered API. When three parameters form a meaningful group of data, a `record` often expresses it better:

~~~java
record CalculationInput(
    long baseCents,
    int discountBasisPoints,
    int taxBasisPoints
) {}
~~~

Then the formula can accept **one named value** instead of multiple function layers. Choosing currying vs. a record depends on **usage**: do you frequently fix parameters one by one, or always pass them together as one request?

## 14. Packaging Two Parameters Into One Product Type

Mathematics can treat `(A,B)` as a **data pair** in the Cartesian product \(A\times B\). A two-parameter function:

\[
h:A\times B\rightarrow R
\]

can be represented as a **single-parameter function taking a pair**.

Java 17:

~~~java
record Pair<A, B>(A first, B second) {}

static <A, B, R> java.util.function.Function<Pair<A, B>, R>
tupled(java.util.function.BiFunction<A, B, R> operation) {
    return pair -> operation.apply(
        pair.first(), pair.second()
    );
}
~~~

Usage:

~~~java
BiFunction<Integer, Integer, Integer> add = Integer::sum;

Function<Pair<Integer, Integer>, Integer> addPair =
    tupled(add);

System.out.println(
    addPair.apply(new Pair<>(3, 4))
); // 7
~~~

Now `addPair` has exactly **one argument of type `Pair<Integer,Integer>`**, so it composes with a function returning a Pair.

### Do Not Overuse Pair When Data Has Domain Names

~~~java
record PricingInput(
    BigInteger subtotalCents,
    PricingPolicy policy
) {}
~~~

`PricingInput` is semantically richer than `Pair<BigInteger,PricingPolicy>`. It shows the role of each value, provides a place for validation/invariants, and makes adding metadata or changing rules easier.

## 15. When Should You Avoid Generic Tuples?

A `Pair<String,String>` does not tell whether it is:

- Order ID + customer ID.
- Language + country.
- File path + file contents.
- Recipient name + email.

In critical business logic, dedicated types:

~~~java
record CustomerRef(String customerId, String regionCode) {}
~~~

are usually easier to read and test. In particular, when order or validation must be enforced, named types prevent many compile-time and runtime errors.

**Principle:** choose a product type with appropriate **meaning and invariants**, do not invent generic tuples merely to silence the compiler.

## 16. Fan-Out: Both Parameters Computed From the Same Input

Sometimes the second argument is **not a constant** and is not supplied separately either. Both are computed from **the same initial input**:

\[
f:X\rightarrow A,\qquad
g:X\rightarrow B,\qquad
h:(A,B)\rightarrow R.
\]

The exact composition is:

\[
x\mapsto h(f(x),g(x)).
\]

We call this pattern **fan-out** or **branch-and-merge**:

~~~text
                   +--> f(x): A --+
                   |              |
          X -------+              +--> h(A,B) --> R
                   |              |
                   +--> g(x): B --+
~~~

An HOF:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <X, A, B, R> Function<X, R> fanout(
    Function<? super X, ? extends A> first,
    Function<? super X, ? extends B> second,
    BiFunction<? super A, ? super B, ? extends R> merge
) {
    return input -> merge.apply(
        first.apply(input),
        second.apply(input)
    );
}
~~~

Example:

~~~java
record Person(String name, int age) {}

Function<Person, String> summary =
    fanout(
        Person::name,
        Person::age,
        (name, age) -> name + " (" + age + ")"
    );

System.out.println(
    summary.apply(new Person("An", 28))
); // An (28)
~~~

**Unlike `bindRight`:** no parameter is fixed ahead of time. Both `A` and `B` are derived separately from **`X` itself**.

## 17. Fan-Out Must Preserve Input and Call Order

~~~java
Function<Person, String> name = Person::name;
Function<Person, Integer> age = Person::age;

Function<Person, String> label =
    person -> name.apply(person)
        + ": " + age.apply(person);
~~~

A mistake is trying to “chain” the two transformations:

~~~java
// DOES NOT COMPILE:
// Function<Person,String> impossible = name.andThen(age);
~~~

`name` returns `String`, while `age` needs `Person`, not `String`. These two functions are **two branches originating from Person**, not two sequential steps.

### Cost and Effects

In the `fanout` version defined above:

~~~text
input
  -> first(input)
  -> second(input)
  -> merge(firstResult,secondResult)
~~~

Java evaluates the argument expressions of `merge.apply` **from left to right**. That explains observed order, yet is not an excuse to put I/O into callbacks:

- If `first` mutates the input, `second` may read altered data.
- If `first` throws an exception, `second` is not executed.
- If `second` reads the clock, results also depend on execution time.
- If `merge` is impure, two calls on the same input can produce different effects.

**Recommended design:** branches in the functional core should be pure reads/transformations on stable inputs, or ordering and side effects must be explicitly published as part of the contract.

## 18. Combining Two Independent Sources: `zipWith`

Another scenario: we have **two lists** aligned by the same index:

~~~text
prices:      [100, 200, 300]
quantities:  [  2,   1,   4]
                |    |    |
totals:      [200, 200,1200]
~~~

This is **zipping**, not fan-out: each element in the first source is paired with the element at the **same index** in the second source.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> List<R> zipWith(
    List<A> left,
    List<B> right,
    BiFunction<? super A, ? super B, ? extends R> combine
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    Objects.requireNonNull(combine, "combine");

    if (left.size() != right.size()) {
        throw new IllegalArgumentException(
            "Lists must have equal lengths"
        );
    }

    List<R> output = new ArrayList<>(left.size());
    for (int i = 0; i < left.size(); i++) {
        output.add(combine.apply(left.get(i), right.get(i)));
    }
    return List.copyOf(output);
}
~~~

Usage:

~~~java
List<Integer> prices = List.of(100, 200, 300);
List<Integer> quantities = List.of(2, 1, 4);

List<Integer> lineTotals =
    zipWith(prices, quantities, (price, count) -> price * count);

System.out.println(lineTotals); // [200, 200, 1200]
~~~

**Contract chosen in this lesson:** both lists must have equal lengths; mapper must not return null because `List.copyOf` rejects nulls; inputs remain stable during traversal. For real money, choose suitable numeric types/overflow policies rather than assuming `int` multiplication is always exact.

## 19. Zip Does Not Automatically Protect Data Alignment

Equal lengths of two lists **do not prove** they correspond to the same entities.

~~~text
priceRows:     [Order-A:100, Order-B:200]
quantityRows:  [Order-B:3,   Order-A:2]
~~~

Pairing by index yields **wrong prices** if the sources were sorted differently.

**More reliable approaches:**

- If data belongs to the same entity, model it as `OrderLine(price,quantity)` from the start.
- If reading from two independent sources, join by **meaningful ID**, not incidental index.
- If sources can miss records, define policies for **missing left**, **missing right**, **duplicate IDs**, and **result order**.
- If errors must be tracked, return a report/`Result` type instead of silently dropping mismatched data.

### Why Product Types Often Read Better Than Zip

~~~java
record OrderLine(String sku, long unitCents, int quantity) {}
~~~

Each line already keeps the two related values in the same object. Computing a line's total no longer depends on how two separate lists are synchronized.

## 20. Filtering One Source Before Zipping With Another Is an Anti-Pattern

~~~java
List<Integer> unitPrices = List.of(100, 200, 300);
List<Integer> quantities = List.of(2, 0, 4);

List<Integer> nonzeroQuantities = quantities.stream()
    .filter(q -> q > 0)
    .toList(); // [2,4]
~~~

If we filter `quantities` first and then pair positionally with `unitPrices`, the lists not only differ in size but also **lose the mapping to the original SKUs**.

Filter only **after** items have been properly paired:

~~~java
record Line(int price, int quantity) {}

List<Line> lines = List.of(
    new Line(100, 2),
    new Line(200, 0),
    new Line(300, 4)
);

List<Integer> totals = lines.stream()
    .filter(line -> line.quantity() > 0)
    .map(line -> line.price() * line.quantity())
    .toList(); // [200, 1200]
~~~

**Principle:** when two parameters belong to the same entity, preserve **that relationship in the data type**, not implicitly in array indices.

## 21. Two Parameters Passed Together: Use a Request Record

Suppose a stage needs an order and its own per-order policy:

~~~java
record PricingRequest(
    Order order,
    PricingPolicy policy
) {}
~~~

When both values are present in one request, creating `Function<PricingRequest,Quote>` is clear:

~~~java
Function<PricingRequest, Quote> calculate =
    request -> price(
        request.order(), request.policy()
    );
~~~

Here `Order`, `PricingPolicy`, `Quote`, and `price` are domain types/operations built in the synthesis example later.

**Characteristic:** policy is **per-request data**, not a value fixed in a function factory. Creating a dedicated callback per policy can still work, yet when most callers already have both values, a named record is usually more readable and easier to debug.

## 22. Generic Variance When Adapters Accept Functions

To make an HOF broadly reusable, Java commonly uses wildcards following **consumer/super, producer/extends**:

~~~java
static <A, B, R> java.util.function.Function<A, R>
bindRight(
    java.util.function.BiFunction<? super A, ? super B, ? extends R> op,
    B b
) {
    return a -> op.apply(a, b);
}
~~~

The signature permits a function taking **supertypes** of `A` or `B` and returning a **subtype** of `R`:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Number, Number, String> showSum =
    (x, y) -> "sum=" + (
        x.doubleValue() + y.doubleValue()
    );

Function<Integer, CharSequence> fixed =
    bindRight(showSum, 2);

System.out.println(fixed.apply(5)); // sum=7.0
~~~

**Inference note:** Java infers generic types from target types, argument types, and wildcards. With nested function chains, sometimes you need an intermediate typed variable or explicit type witness:

~~~java
Function<Integer, CharSequence> namedStep =
    MyHelpers.<Integer, Integer, CharSequence>
        bindRight(showSum, 2);
~~~

`MyHelpers` here is the class name holding the adapter if extracted into a utility class; this **illustrates type witness syntax**, not a mandatory class in this lesson.

**Do not overuse wildcards:** if an internal API serves two concrete types and needs no extension, simpler signatures can be easier to maintain.

## 23. Does a Method Reference Have “Two Implicit Parameters”?

A single-parameter instance method:

~~~java
String left = "A";
String joined = left.concat("B"); // AB
~~~

can be represented as an **unbound instance method reference**:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, String, String> concat =
    String::concat;

System.out.println(concat.apply("A", "B")); // AB
~~~

The first parameter becomes the **receiver**, and the second parameter is the method argument. Meanwhile:

~~~java
Function<String, String> appendToA =
    "A"::concat;

System.out.println(appendToA.apply("B")); // AB
~~~

Here the receiver `"A"` is already **bound** into the method reference, leaving one unprovided argument.

### Distinguishing Adapters From Method References

Method references can be **convenient for certain instance methods**, yet do not automatically solve all needs to bind the **right** or **third** parameter. Choose `bindLeft`/`bindRight` or explicit lambdas when argument provenance and position must be specified.

## 24. Overloads Can Make Method References Ambiguous

Java uses the **target type** to infer which method a method reference points to. For overloaded methods:

~~~java
static String print(int value) { return "int:" + value; }
static String print(String value) { return "str:" + value; }
~~~

We can declare explicitly:

~~~java
java.util.function.IntFunction<String> integerPrinter =
    MyClass::print;

java.util.function.Function<String, String> stringPrinter =
    MyClass::print;
~~~

`MyClass` here is an illustrative class name containing both overloads. Without a sufficiently specific target type, the compiler may not know which overload to pick.

**Often the cleanest fix:** declare a typed callback variable before composing, instead of adding complex casts inline inside a long pipeline.

## 25. Primitive Specialization Reduces Boxing

`BiFunction<Integer,Integer,Integer>` uses boxed `Integer`. For heavily repeated arithmetic, Java offers:

~~~java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

IntBinaryOperator add = Integer::sum;
IntUnaryOperator addTen = value -> add.applyAsInt(value, 10);

System.out.println(addTen.applyAsInt(7)); // 17
~~~

`IntBinaryOperator` corresponds to “two `int` in, one `int` out”; `IntUnaryOperator` is “one `int` in, one `int` out”.

They **do not share interfaces** with `BiFunction<Integer,Integer,Integer>` and `Function<Integer,Integer>`. Thus the generic adapters above do not apply automatically to `IntBinaryOperator`; write specialized adapters if the workload requires them:

~~~java
static IntUnaryOperator bindRightInt(
    IntBinaryOperator operation,
    int fixed
) {
    return value -> operation.applyAsInt(value, fixed);
}
~~~

Do not guess that all primitive-interface code is faster: the JIT can eliminate boxing in many scenarios. Benchmark after ensuring semantics are right.

## 26. Closures Holding Fixed Parameters: Which Data Is Safe?

~~~java
record Rate(int basisPoints) {}

Rate fixedRate = new Rate(500);
Function<Long, Long> addFivePercent =
    bindRight(
        (Long cents, Rate rate) ->
            cents + cents * rate.basisPoints() / 10_000,
        fixedRate
    );
~~~

`Rate` here is a record holding only a primitive so the captured value is stable. However, the `long` multiplication in the example can **overflow**; this snippet only illustrates parameter binding, not production arithmetic policy.

If the policy is replaced by a mutable object:

~~~java
final class MutableRate {
    int basisPoints;
}

MutableRate rate = new MutableRate();
rate.basisPoints = 500;

Function<Long, Long> fragile =
    bindRight(
        (Long cents, MutableRate r) ->
            cents + cents * r.basisPoints / 10_000,
        rate
    );

rate.basisPoints = 2_000;
~~~

After modifying `rate.basisPoints`, the same callback `fragile` can return different results for the same amount. A captured reference variable can be `final` or *effectively final*, yet **the object it refers to remains mutable**.

### Snapshotting When Binding

Instead of capturing `MutableRate`, snapshot into an immutable `Rate`:

~~~java
Rate snapshot = new Rate(rate.basisPoints);
~~~

Then bind the callback to `snapshot`. This creates a policy **fixed when the pipeline is constructed**, fitting when the business requires an entire batch to share one rate.

## 27. Evaluation Order and Exceptions

Suppose:

~~~java
static String fail() {
    throw new IllegalStateException("boom");
}
~~~

In Java, method argument expressions are evaluated **from left to right**:

~~~java
// Illustration of argument evaluation:
// combine(first(), fail()); // second fails after first completed.
~~~

With fan-out:

~~~java
return input -> merge.apply(
    first.apply(input),
    second.apply(input)
);
~~~

If `first.apply` throws an exception, `second.apply` **is not called**. If `second.apply` throws, `first.apply` has already finished.

This matters when refactoring:

~~~java
// May not be equivalent if callbacks have effects:
// merge.apply(first.apply(x), second.apply(x))
// merge.apply(second.apply(x), first.apply(x))
~~~

Not only is value order flipped; effects and exceptions can change. With pure functions and matching parameter contracts, refactoring is safer yet must still keep **the exact data positions** `merge` expects.

## 28. Parameter Types May Match While Semantics Are Wrong

Two parameters both of type `String`:

~~~java
BiFunction<String, String, String> lookup =
    (customerId, orderId) ->
        "customer=" + customerId + ", order=" + orderId;
~~~

Java permits:

~~~java
lookup.apply("ORDER-7", "CUSTOMER-9");
~~~

because both are `String`. Yet **business order is reversed**.

Solution:

~~~java
record CustomerId(String value) {}
record OrderId(String value) {}

BiFunction<CustomerId, OrderId, String> typedLookup =
    (customer, order) ->
        "customer=" + customer.value()
        + ", order=" + order.value();
~~~

Typed wrappers help the compiler catch swapped-parameter mistakes, especially when composing multiple adapters with left/right ordering.

**Java type-safe composition does not guarantee business correctness.** Check semantic contracts, invariants, and tests as well.

## 29. Null and Missing Values When Fixing Parameters

A generic adapter like:

~~~java
static <A, B, R> Function<A, R> bindRight(
    BiFunction<? super A, ? super B, ? extends R> op,
    B b
) {
    return a -> op.apply(a, b);
}
~~~

does not forbid `b == null`. Depending on the case:

- If null is **invalid**, check `Objects.requireNonNull(b,"b")` when creating the function.
- If null has **business meaning**, document the contract clearly and handle it inside the callback.
- If the argument **can legitimately be absent**, consider `Optional<B>` with designed semantics.
- If there is a **failure reason**, use a labeled error type rather than turning every failure into null.

**Specifically:** an adapter holding null may fail only later when the callback executes, far from the configuration source. Validating **at factory creation time** usually diagnoses precondition violations earlier.

## 30. Checked Exceptions Create a Different Obstacle Than Arity

`Function<T,R>` and `BiFunction<T,U,R>` do not declare checked exceptions on their `apply` methods.

~~~java
// Files.readString(Path) throws IOException.
// Cannot be used directly as a Function<Path,String>
// inside Stream.map without an error-handling adapter.
~~~

If a pipeline has a multi-parameter function that both **lacks an argument** and **throws IOException**, simply currying **does not erase** the checked exception.

Options:

1. **Imperative shell:** read files/DB at the boundary, then pass immutable snapshots into pure functions.
2. **Checked functional interface** defined by the application for callbacks with `throws`.
3. **Result/Either:** return typed errors if error handling should compose as data.
4. **Explicit exception contract:** when fitting existing Java APIs, catch/wrap at an intentional boundary while preserving the cause.

### Dedicated Checked `BiFunction`

~~~java
import java.io.IOException;

@FunctionalInterface
interface IoBiFunction<A, B, R> {
    R apply(A first, B second) throws IOException;
}

static <A, B, R> R executeIo(
    A a,
    B b,
    IoBiFunction<A, B, R> action
) throws IOException {
    return action.apply(a, b);
}
~~~

This remains an **HOF taking a two-parameter function**, while callers must handle `IOException`. Do not coerce checked failures into `null` just to use `Function.andThen`.

## 31. `Optional`: Missing Values Are Not Solved by Currying

Suppose the first step returns:

\[
parse:String\rightarrow Optional<Integer>.
\]

And the next step needs:

\[
check:(Integer,Integer)\rightarrow Optional<Integer>.
\]

We can bind the second condition:

~~~java
import java.util.Optional;
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Optional<Integer>> greaterThan =
    (value, minimum) ->
        value > minimum
            ? Optional.of(value)
            : Optional.empty();

Function<Integer, Optional<Integer>> greaterThanTen =
    bindRight(greaterThan, 10);
~~~

Yet `parse(input)` is an **Optional**, not an `Integer`. To apply a step that may be absent, chain **inside Optional**:

~~~java
Optional<Integer> result = Optional.of("42")
    .flatMap(text -> {
        try {
            return Optional.of(Integer.parseInt(text));
        } catch (NumberFormatException e) {
            return Optional.empty();
        }
    })
    .flatMap(greaterThanTen);

System.out.println(result); // Optional[42]
~~~

**Two separate obstacles:**

- `BiFunction` needs its second argument → `bindRight`.
- The previous result is inside `Optional` → `flatMap` to chain fallible steps.

Currying solves **arity**, whereas `flatMap` solves **result context**. They can work together, yet do not replace each other.

## 32. `Result`: When Failures Must Retain Reasons

A two-parameter division:

~~~java
static java.util.OptionalInt safeDivide(int numerator, int denominator) {
    return denominator == 0
        ? java.util.OptionalInt.empty()
        : java.util.OptionalInt.of(numerator / denominator);
}
~~~

When you only need to know **whether a quotient exists**, `OptionalInt` may suffice. Yet if business logic needs to distinguish:

- Zero denominator.
- Non-integer input.
- Overflow in the supported mathematical domain.

then a `Result<T,DivideError>` expresses it more clearly.

~~~text
parseNumerator : String -> Result<Integer, ParseError>
parseDenominator: String -> Result<Integer, ParseError>
divide         : (Integer,Integer) -> Result<Integer,DivideError>
~~~

**Both inputs can fail.** This is a problem of composing multiple context-wrapped computations, more involved than simply missing a second parameter:

1. Choose **stop at the first error** (sequential `flatMap`).
2. Or **accumulate multiple independent errors** (validation / applicative-style).
3. Unify `ParseError` and `DivideError` into a common error type if the API returns one overall `Result`.

A plain `flatMap` chain **does not automatically accumulate all errors**. Choose semantics from product requirements, not because an API name sounds “more functional”.

## 33. Multiple Parameters Are No Reason to Hide I/O Inside a Closure

Suppose `calculateQuote` needs `Order` and `TaxPolicy`. It is tempting to write:

~~~java
// Anti-pattern with hidden dependency:
// Function<Order,Quote> quote = order ->
//     calculateQuote(order, database.currentTaxPolicy());
~~~

The function has one argument in its Java type, yet **hides a time-varying dependency** inside.

If the same tax policy applies across an entire batch, the shell can:

1. Read the policy from DB or API.
2. Check version and effective timestamp.
3. Convert the result into an immutable `TaxPolicy` value object.
4. Call `bindRight(calculateQuote, policySnapshot)`.
5. Use the new function to process the batch without querying DB per line.

### What If Policy Actually Varies Per Order?

Then **do not bind the policy once**. Pass a `PricingRequest(order,policy)` per order, or use fan-out computing the policy from **deterministic request data**.

**Lesson:** partial application selects the **lifetime of a parameter**. Picking the wrong lifetime causes business bugs even when the adapter is syntactically valid.

## 34. Conditional Composition and Short-Circuiting

A pipeline may need:

~~~text
input
  -> validate(input)
  -> if valid, calculate(value,policy)
  -> if not, return error
~~~

With `Predicate<T>`, conditions yield only `true/false`:

~~~java
import java.util.function.Predicate;

Predicate<Integer> positive = value -> value > 0;
Predicate<Integer> small = value -> value < 1_000;

Predicate<Integer> accepted =
    positive.and(small);
~~~

`Predicate.and` **short-circuits**: if `positive.test(value)` is false, `small` is not called. That is a different contract from fan-out (which normally evaluates both branches when no exception occurs).

If **all independent errors** must be reported, use an accumulating validation structure instead of joining two predicates with `and` and losing information.

## 35. Streams Can Break Assumptions About When Adapters Run

~~~java
import java.util.List;
import java.util.stream.Stream;

Function<Integer, Integer> addTen =
    bindRight(Integer::sum, 10);

Stream<Integer> pending = List.of(1, 2, 3).stream()
    .map(addTen);

// No terminal operation yet; mapper does not need to run.
List<Integer> result = pending.toList(); // [11,12,13]
~~~

`map` is a lazy intermediate operation. Even with a terminal operation:

~~~java
long size = List.of(1, 2, 3).stream()
    .map(addTen)
    .count(); // 3
~~~

`count` can optimize away calling the mapper when source size is known and element count is unchanged.

**Practical consequence:** binding the policy happens when building the pipeline, yet **the pricing computation** executes only when the source is actually consumed. Do not place mandatory side effects inside mappers expecting guaranteed invocation counts.

## 36. Do Not Split Into Two Streams and “Zip” by Re-Consuming

A Java `Stream` is not a reusable collection:

~~~java
Stream<Integer> values = List.of(1, 2, 3).stream();
long count = values.count();

// INVALID: values has already been consumed.
// List<Integer> doubled = values.map(n -> n * 2).toList();
~~~

When needing two branches `f(x)` and `g(x)` from the **same element**, use a `fanout` function per element or combine into an intermediate record:

~~~java
record Detail(int value, int doubled) {}

List<Detail> details = List.of(1, 2, 3).stream()
    .map(n -> new Detail(n, n * 2))
    .toList();
~~~

Do not open two independent Streams from an I/O source and zip by position without accounting for:

- Reading I/O twice.
- Potential inconsistency between reads.
- Different lengths or encounter orders across the two sources.
- Closing resources if Streams hold handles.

## 37. Parallel Callbacks: Do Not Share Mutable Bound Arguments

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

List<Integer> accumulator = new ArrayList<>();

Function<Integer, Integer> unsafe = value -> {
    accumulator.add(value);
    return value * 2;
};

// Anti-pattern:
// List.of(1,2,3,4).parallelStream().map(unsafe).toList();
~~~

`unsafe` mutates a list outside the callback. In a parallel Stream, threads can write to the same `ArrayList`, causing races. Even with a thread-safe collection, mapper call order and **call count** should not serve as a business audit protocol.

With pure functions:

~~~java
Function<Integer, Integer> doubleIt = x -> x * 2;

List<Integer> values = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(doubleIt)
    .toList();
~~~

A `List` source has an encounter order, and `toList()` preserves output order; it **does not** guarantee callbacks execute sequentially 1, 2, 3, 4.

### Partial Application Can Expose or Hide Shared State

If a mutable `Map` is bound into a callback to record results, the closure becomes a shared state point. If a read-only **value snapshot** is bound, branches can safely share the snapshot as data, provided the rest of the logic obeys its contract.

## 38. Equivalence Laws When Changing Function Representations

Given a pure function `h:A×B -> R`:

**Bind right:**

\[
bindRight(h,b)(a)=h(a,b).
\]

**Bind left:**

\[
bindLeft(h,a)(b)=h(a,b).
\]

**Curry:**

\[
curry(h)(a)(b)=h(a,b).
\]

**Uncurry:**

\[
uncurry(curry(h))(a,b)=h(a,b).
\]

**Tuple:**

\[
tupled(h)(Pair(a,b))=h(a,b).
\]

**Fan-out:**

\[
fanout(f,g,h)(x)=h(f(x),g(x)).
\]

These are **behavioral laws** verifiable on inputs in the defined domain. They allow switching representations without corrupting values.

### Law Correctness Does Not Imply Absence of Side Effects

If `h` depends on global state or callbacks perform I/O, a test comparing only return values can miss:

- Effect ordering.
- Calls skipped due to exceptions/short-circuiting.
- Repeated calls due to retries.
- Lifetimes of captured data.

**To reason about composition algebraically, prefer pure functions** and stable value objects in the functional core.

## 39. Case Study: Quoting With Carts and Pricing Policies

Requirements:

- A cart contains multiple `OrderLine(sku, unitCents, quantity)` items.
- Compute pre-discount total: `subtotal`.
- Compute discount in **basis points** (10,000 basis points = 100%).
- Compute tax on the **post-discount** amount in basis points.
- Result is an immutable `Quote` containing subtotal, discount, tax, and total.
- One **campaign** can apply the same policy to many carts.
- A **separate request** can carry its own policy.

Example:

~~~text
Cart C-1:
  A: 250 cents × 2 = 500
  B: 100 cents × 1 = 100
Subtotal                = 600 cents
Discount 10%            =  60 cents
After discount          = 540 cents
Tax 5% of discounted    =  27 cents
Total                   = 567 cents
~~~

Here:

\[
discount=\left\lfloor\frac{subtotal \cdot discountBps}{10\,000}\right\rfloor
\]

\[
after=subtotal-discount
\]

\[
tax=\left\lfloor\frac{after\cdot taxBps}{10\,000}\right\rfloor
\]

\[
total=after+tax.
\]

This is a **floor-rounding-in-cents policy for non-negative numbers** used for the lesson, not a universal tax/quoting model for every country. `BigInteger` prevents overflow during addition and multiplication on large values.

## 40. Designing Intermediate Types Before Writing the Pipeline

We use the types:

~~~text
Cart
  -> Subtotal(cartId, cents)

PricingPolicy(discountBps, taxBps)

Subtotal × PricingPolicy
  -> Quote
~~~

Three processing paths:

**A — Fix policy for a batch:**

~~~text
Cart -- subtotal --> Subtotal -- bindRight(price,policy) --> Quote
~~~

**B — Each request brings its own policy:**

~~~text
PricingRequest(cart,policy)
   |                    |
   +-- cart -> subtotal-+
   +-- policy ----------+--> price --> Quote
~~~

**C — Two-argument API:**

~~~text
price(Subtotal, PricingPolicy) -> Quote
~~~

All three can share **one single domain computation** `price(Subtotal,PricingPolicy)`. Do not duplicate discount/tax formulas across three places and let them diverge over time.

## 41. Complete Java 17 Code: MultiArgumentCompositionLab

This is a **standalone class**, which can be saved in `MultiArgumentCompositionLab.java` and run with Java 17+. The core `price` function takes **two parameters**. The adapters above convert it into multiple composable forms while sharing a single formula.

~~~java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class MultiArgumentCompositionLab {
    private MultiArgumentCompositionLab() {}

    private static final BigInteger BASIS =
        BigInteger.valueOf(10_000L);

    record OrderLine(String sku, long unitCents, int quantity) {
        OrderLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }
    }

    record Cart(String id, List<OrderLine> lines) {
        Cart {
            Objects.requireNonNull(id, "id");
            if (id.isBlank()) {
                throw new IllegalArgumentException("Blank cart id");
            }
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
        }
    }

    record PricingPolicy(int discountBps, int taxBps) {
        PricingPolicy {
            if (discountBps < 0 || discountBps > 10_000
                    || taxBps < 0 || taxBps > 10_000) {
                throw new IllegalArgumentException(
                    "Basis points must be in [0, 10000]"
                );
            }
        }
    }

    record Subtotal(String cartId, BigInteger cents) {
        Subtotal {
            Objects.requireNonNull(cartId, "cartId");
            Objects.requireNonNull(cents, "cents");
            if (cartId.isBlank() || cents.signum() < 0) {
                throw new IllegalArgumentException(
                    "Invalid subtotal"
                );
            }
        }
    }

    record Quote(
        String cartId,
        BigInteger subtotalCents,
        BigInteger discountCents,
        BigInteger taxCents,
        BigInteger totalCents
    ) {}

    record PricingRequest(Cart cart, PricingPolicy policy) {
        PricingRequest {
            Objects.requireNonNull(cart, "cart");
            Objects.requireNonNull(policy, "policy");
        }
    }

    static Subtotal subtotal(Cart cart) {
        Objects.requireNonNull(cart, "cart");
        BigInteger sum = cart.lines().stream()
            .map(line ->
                BigInteger.valueOf(line.unitCents())
                    .multiply(BigInteger.valueOf(line.quantity()))
            )
            .reduce(BigInteger.ZERO, BigInteger::add);

        return new Subtotal(cart.id(), sum);
    }

    // Domain essence: requires BOTH parameters.
    static Quote price(Subtotal subtotal, PricingPolicy policy) {
        Objects.requireNonNull(subtotal, "subtotal");
        Objects.requireNonNull(policy, "policy");

        BigInteger discount = subtotal.cents()
            .multiply(BigInteger.valueOf(policy.discountBps()))
            .divide(BASIS);

        BigInteger discounted = subtotal.cents()
            .subtract(discount);

        BigInteger tax = discounted
            .multiply(BigInteger.valueOf(policy.taxBps()))
            .divide(BASIS);

        BigInteger total = discounted.add(tax);

        return new Quote(
            subtotal.cartId(),
            subtotal.cents(),
            discount,
            tax,
            total
        );
    }

    static <A, B, R> Function<A, R> bindRight(
        BiFunction<? super A, ? super B, ? extends R> fn,
        B right
    ) {
        Objects.requireNonNull(fn, "fn");
        return left -> fn.apply(left, right);
    }

    static <A, B, R> Function<B, R> bindLeft(
        BiFunction<? super A, ? super B, ? extends R> fn,
        A left
    ) {
        Objects.requireNonNull(fn, "fn");
        return right -> fn.apply(left, right);
    }

    static <A, B, R> Function<A, Function<B, R>> curry(
        BiFunction<? super A, ? super B, ? extends R> fn
    ) {
        Objects.requireNonNull(fn, "fn");
        return a -> b -> fn.apply(a, b);
    }

    static <X, A, B, R> Function<X, R> fanout(
        Function<? super X, ? extends A> first,
        Function<? super X, ? extends B> second,
        BiFunction<? super A, ? super B, ? extends R> merge
    ) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");
        Objects.requireNonNull(merge, "merge");

        return input -> merge.apply(
            first.apply(input),
            second.apply(input)
        );
    }

    // Policy bound once for the entire batch.
    static Function<Cart, Quote> forPolicy(
        PricingPolicy policy
    ) {
        Objects.requireNonNull(policy, "policy");
        Function<Cart, Subtotal> first =
            MultiArgumentCompositionLab::subtotal;

        BiFunction<Subtotal, PricingPolicy, Quote> pricing =
            MultiArgumentCompositionLab::price;

        Function<Subtotal, Quote> second =
            bindRight(pricing, policy);

        return first.andThen(second);
    }

    // Each request brings its own policy, not bound globally.
    static Function<PricingRequest, Quote> perRequest() {
        return fanout(
            (PricingRequest req) -> subtotal(req.cart()),
            PricingRequest::policy,
            MultiArgumentCompositionLab::price
        );
    }

    static void assertEqual(Object expected,
                            Object actual, String context) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                context + ": expected=" + expected
                + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        Cart firstCart = new Cart(
            "C-1",
            List.of(
                new OrderLine("A", 250L, 2),
                new OrderLine("B", 100L, 1)
            )
        );

        Cart secondCart = new Cart(
            "C-2",
            List.of(new OrderLine("C", 1_000L, 2))
        );

        PricingPolicy policy = new PricingPolicy(1_000, 500);

        // Approach A: partial application + andThen.
        Function<Cart, Quote> campaign = forPolicy(policy);
        List<Quote> batch = List.of(firstCart, secondCart)
            .stream()
            .map(campaign)
            .toList();

        // Approach B: fan-out since each request carries its own policy.
        Function<PricingRequest, Quote> byRequest =
            perRequest();
        Quote fromRequest = byRequest.apply(
            new PricingRequest(firstCart, policy)
        );

        // Approach C: call two-parameter method directly.
        Quote direct = price(subtotal(firstCart), policy);

        assertEqual(direct, campaign.apply(firstCart), "bound");
        assertEqual(direct, fromRequest, "fanout");

        // Approach D: swap parameter order to curry by policy first.
        BiFunction<PricingPolicy, Subtotal, Quote> policyFirst =
            (p, amount) -> price(amount, p);

        Function<Subtotal, Quote> curried =
            curry(policyFirst).apply(policy);
        assertEqual(
            direct,
            curried.apply(subtotal(firstCart)),
            "curried"
        );

        assertEqual(
            BigInteger.valueOf(600),
            batch.get(0).subtotalCents(),
            "subtotal"
        );
        assertEqual(
            BigInteger.valueOf(60),
            batch.get(0).discountCents(),
            "discount"
        );
        assertEqual(
            BigInteger.valueOf(27),
            batch.get(0).taxCents(),
            "tax"
        );
        assertEqual(
            BigInteger.valueOf(567),
            batch.get(0).totalCents(),
            "total"
        );

        batch.forEach(System.out::println);
        System.out.println("All composition checks passed");
    }
}
~~~

### What Makes This Example Reliable?

1. `price(Subtotal,PricingPolicy)` is the **single source of truth for the formula**.
2. `forPolicy` binds the policy in the right position (right side), then composes with `andThen`.
3. `perRequest` extracts both subtotal and policy from the **same request** via `fanout`.
4. `curry` uses `policyFirst` to fix policy at the **first step**.
5. `Cart` and `OrderLine` do not expose mutable lists, as `Cart` calls `List.copyOf` and elements are records holding immutable data.
6. `BigInteger` prevents `long` overflow during monetary addition/multiplication; division has a **concrete rounding rule**.
7. `assertEqual` compares by **record value** rather than lambda identity.

**Limitation:** `Quote` is not designed as a production monetary API; tax rules, rounding, currencies, negative amounts, and promotional pricing are illustrative specifications. The lesson does not assume every real-world policy fits within 0–100%.

## 42. Expected Program Output

With `PricingPolicy(1_000,500)`, i.e., 10% discount and 5% tax:

~~~text
Quote[cartId=C-1, subtotalCents=600,
      discountCents=60, taxCents=27, totalCents=567]

Quote[cartId=C-2, subtotalCents=2000,
      discountCents=200, taxCents=90, totalCents=1890]

All composition checks passed
~~~

Actual `record.toString()` output prints each `Quote` on **one line**; line breaks are shown above for easy field verification.

Two key results:

- For C-1: `600 - 60 + 27 = 567`.
- For C-2: `2000 - 200 + 90 = 1890`.

Learners should calculate both examples by hand before trusting printed program output. If all four adapters call the same buggy `price` function, they will **agree with one another while all being wrong in business logic**. Independent expected-result tests are essential.

## 43. Checking `bindLeft` and `bindRight` Laws

Place this method **inside `MultiArgumentCompositionLab`**:

~~~java
static void testBindingLaws() {
    BiFunction<Integer, Integer, Integer> subtract =
        (a, b) -> a - b;

    for (int a = -100; a <= 100; a++) {
        for (int b = -100; b <= 100; b++) {
            int expected = subtract.apply(a, b);

            int fromLeft = bindLeft(subtract, a).apply(b);
            int fromRight = bindRight(subtract, b).apply(a);

            assertEqual(expected, fromLeft, "bindLeft");
            assertEqual(expected, fromRight, "bindRight");
        }
    }
}
~~~

Choose **subtraction** rather than addition so tests do not mask swapped-argument bugs. With addition, two adapters binding the wrong sides can still match because addition is commutative.

### Checking Arithmetic Specifics

Java `int` subtraction can overflow, yet within `[-100,100]` in this test, differences lie in `[-200,200]` and cannot overflow. For broader problems, define explicit overflow policies and generate boundary data.

## 44. Checking `curry`/`uncurry` Laws

~~~java
static void testCurryUncurry() {
    BiFunction<String, Integer, String> repeat =
        (text, times) -> text.repeat(times);

    Function<String, Function<Integer, String>> curried =
        curry(repeat);

    for (String text : List.of("", "A", "Việt")) {
        for (int count = 0; count <= 6; count++) {
            String expected = repeat.apply(text, count);
            String actual = curried.apply(text).apply(count);
            assertEqual(expected, actual, "curry law");
        }
    }
}
~~~

To check **uncurry**, use the defined adapter:

~~~java
static <A, B, R> BiFunction<A, B, R> uncurry(
    Function<A, Function<B, R>> function
) {
    return (a, b) -> function.apply(a).apply(b);
}

static void testUncurry() {
    BiFunction<String, Integer, String> repeat =
        String::repeat;

    BiFunction<String, Integer, String> restored =
        uncurry(curry(repeat));

    assertEqual(
        repeat.apply("ab", 3),
        restored.apply("ab", 3),
        "uncurry(curry)"
    );
}
~~~

In this example, `String::repeat` is an **unbound instance method reference** taking a `String` receiver and an `int` argument, matching `BiFunction<String,Integer,String>` via boxing/unboxing.

**Valid domain:** `String.repeat` requires a non-negative repeat count; if testing negative counts, both forms can throw exceptions rather than returning String. Do not write a property “always returns String” outside the contracted domain.

## 45. Checking Fan-Out on the Same Input

Place in `MultiArgumentCompositionLab`:

~~~java
static void testFanout() {
    Function<String, String> formatter =
        fanout(
            text -> text.trim(),
            String::length,
            (normalized, rawLength) ->
                normalized + " (rawLength=" + rawLength + ")"
        );

    assertEqual(
        "A (rawLength=3)",
        formatter.apply(" A "),
        "fanout source"
    );
}
~~~

Note the **test's purpose**: the first branch returns the trimmed string, while the second returns the **original string length**. A mistaken sequential pipeline like:

~~~java
// CANNOT treat the two branches as sequential:
// trim.andThen(String::length)
~~~

would only compute the trimmed length (1) and **lose the raw length (3)**.

### Checking Call Counts When an Explicit Contract Is Needed

~~~java
static void testFanoutCalls() {
    java.util.concurrent.atomic.AtomicInteger firstCalls =
        new java.util.concurrent.atomic.AtomicInteger();
    java.util.concurrent.atomic.AtomicInteger secondCalls =
        new java.util.concurrent.atomic.AtomicInteger();

    Function<Integer, Integer> both =
        fanout(
            x -> {
                firstCalls.incrementAndGet();
                return x + 1;
            },
            x -> {
                secondCalls.incrementAndGet();
                return x * 2;
            },
            Integer::sum
        );

    assertEqual(16, both.apply(5), "fanout value");
    assertEqual(1, firstCalls.get(), "first calls");
    assertEqual(1, secondCalls.get(), "second calls");
}
~~~

Here mutable counters are used **only inside tests** to observe how our own `fanout` adapter invokes callbacks. Do not conclude from this test that **every** HOF or Stream always invokes callbacks once.

## 46. Checking Empty, Single-Element, and Invalid Data Cases

For the case study:

~~~java
static void testEmptyCart() {
    Cart cart = new Cart("E", List.of());
    PricingPolicy policy = new PricingPolicy(2_000, 500);

    Quote actual = forPolicy(policy).apply(cart);
    assertEqual(BigInteger.ZERO, actual.subtotalCents(),
        "empty subtotal");
    assertEqual(BigInteger.ZERO, actual.totalCents(),
        "empty total");
}

static void testNoDiscountAndFullDiscount() {
    Cart cart = new Cart(
        "X",
        List.of(new OrderLine("SKU", 100L, 1))
    );

    Quote zeroDiscount =
        forPolicy(new PricingPolicy(0, 500)).apply(cart);
    assertEqual(BigInteger.valueOf(105),
        zeroDiscount.totalCents(), "0% discount");

    Quote fullDiscount =
        forPolicy(new PricingPolicy(10_000, 500)).apply(cart);
    assertEqual(BigInteger.ZERO,
        fullDiscount.totalCents(), "100% discount");
}
~~~

With 0% discount, 100 cents incurs 5% tax for a total of 105. With 100% discount, the post-discount amount is 0, so tax is also 0.

Invalid input tests should verify constructor rejections:

- `OrderLine` with blank SKU.
- Negative `unitCents`.
- `quantity <= 0`.
- `Cart` with blank ID or list containing null.
- `PricingPolicy` with negative basis points or above 10,000.
- `PricingRequest` containing null cart or null policy.

**Test limitation:** `Cart` is a structural snapshot and `OrderLine` holds immutable values; if replaced with a list of mutable DTOs, additional nested-aliasing tests are required.

## 47. Property-Based Testing Across Multiple Composition Forms

For valid `Cart` and `PricingPolicy`, state:

\[
price(subtotal(cart),policy)
\equiv forPolicy(policy)(cart).
\]

And:

\[
price(subtotal(cart),policy)
\equiv perRequest(PricingRequest(cart,policy)).
\]

With `assertEqual`:

~~~java
static void verifyEquivalence(
    Cart cart,
    PricingPolicy policy
) {
    Quote expected = price(subtotal(cart), policy);

    assertEqual(expected,
        forPolicy(policy).apply(cart), "bound");

    assertEqual(expected,
        perRequest().apply(
            new PricingRequest(cart, policy)
        ), "per request");
}
~~~

**Useful generators:** empty carts, single or multiple lines, zero price, `Long.MAX_VALUE`, large positive quantities, discount 0/10,000, tax 0/10,000, and policies right on rounding boundaries.

BigInteger prevents sum/product overflow; however, generating enormous line lists can consume excessive resources, so cap list sizes.

### Comparing Two Adapters Is Not Enough

If both `forPolicy` and `perRequest` call the same buggy `price` function, they still produce identical outputs. Keep **independent oracles** from hand-calculated examples, such as `C-1` totaling 567 and `C-2` totaling 1890.

## 48. Reading Long Pipelines With a Type Table

When debugging a two-parameter pipeline, write a table:

| Stage | Input | Output | Missing data |
|---|---|---|---|
| `subtotal` | `Cart` | `Subtotal` | Missing `PricingPolicy` |
| `bindRight(price,policy)` | `Subtotal` | `Quote` | None, policy is fixed |
| `forPolicy(policy)` | `Cart` | `Quote` | None |
| `perRequest` | `PricingRequest` | `Quote` | None, request holds both |
| `tupled(price)` | `Pair<Subtotal,Policy>` | `Quote` | None |
| `fanout(cartFn,policyFn,price)` | `PricingRequest` | `Quote` | Two branches provide both |

Name intermediate variables:

~~~java
Function<Cart, Subtotal> getSubtotal =
    MultiArgumentCompositionLab::subtotal;

Function<Subtotal, Quote> applyPolicy =
    bindRight(MultiArgumentCompositionLab::price, policy);

Function<Cart, Quote> quoteCart =
    getSubtotal.andThen(applyPolicy);
~~~

This snippet uses `policy` as a `PricingPolicy` variable in scope and methods from the case study class. When the IDE knows each step's type, generic/arity errors are far easier to read than a nested one-line lambda.

### Debugging Values vs. Debugging Laws Are Two Tasks

- **Value debugging:** verify `Subtotal` is 600, discount is 60, tax is 27.
- **Law debugging:** verify `bindRight(price,p)(x)==price(x,p)` across multiple inputs.
- **Effect debugging:** if callbacks perform I/O, verify invocation counts and external state separately.

## 49. Trade-Offs: Partial Application, Curry, Tuple, Fan-Out, or Regular Method?

| Situation | Usually preferred | Why |
|---|---|---|
| One policy used for thousands of records | `bindRight` or named function factory | Avoids passing the same policy repeatedly |
| Both parameters supplied together each time | Multi-param method / `BiFunction` | Clear and direct |
| Each request carries data + policy | `record PricingRequest` | Preserves relationship and provenance |
| Two values both derived from one input | `fanout` or clear lambda | Avoids losing original input |
| Two independent collections aligned by index | `zipWith` with length contract | Pairs elements at matching positions |
| Two sources sharing an ID, differing order | Join by ID with validation | Index-based zip risks corrupting data |
| Frequently applying parameters stage by stage | Currying | Convenient to obtain per-stage functions |
| Small business logic called once | Regular method or simple lambda | No unnecessary abstraction |
| Multiple parameters sharing an invariant | Record/value object | Compiler and constructors support the model |
| Multi-branch errors or complex I/O | Functional core + imperative shell | Manages errors, resources, and side effects |

**A clean API does not have to “turn everything into Function”.** Multi-parameter functions are completely valid when they directly express the business contract.

## 50. Performance and Resource Costs

**Adapter functions** are usually thin abstraction layers, yet are not guaranteed free in every case:

- Creating closures can allocate objects holding policies.
- Long-lived closures can retain entire object graphs via captured references.
- Multiple layers of `andThen`/`compose` add call indirection; JIT may inline, though not in every case.
- `BiFunction<Integer,Integer,Integer>` can cause boxing/unboxing; `IntBinaryOperator` can help on hot paths.
- Intermediate tuples/records can raise allocations, though JIT can sometimes eliminate them.
- DB calls or file reads inside callbacks dominate any lambda overhead.
- Materializing extra `List` instances between Stream stages alters memory, pass count, and laziness.

### How to Evaluate

Pick a **representative workload**, verify correctness first, then use a profiler/JMH to measure:

1. Average and tail latency.
2. Throughput.
3. Allocation rate and live heap.
4. Number of I/O calls and I/O wait time.
5. Callback invocation counts under short-circuit/retry.

**Do not break contracts for order and errors just to eliminate one function call level** without reliable performance evidence.

## 51. Common Misconceptions and Anti-Patterns

| Misconception / Anti-pattern | Why wrong | Remedy |
|---|---|---|
| “`Function.andThen` accepts any kind of function” | It expects a **single-parameter** function | Use an arity adapter |
| “`BiFunction` has no `andThen`” | It has `andThen(Function<R,V>)` | Distinguish transforming output from supplying second input |
| “Just cast `BiFunction` to `Function`” | The two interfaces are incompatible | Partial application / curry / tuple |
| “Binding either parameter works the same” | Parameter position has meaning | Distinguish `bindLeft`/`bindRight` |
| “Curry automatically computes the final value” | Curry returns nested functions | All parameters must still be applied |
| “Partial application is the same as currying” | One fixes values; the other transforms type shape | Keep the two concepts distinct |
| “Two branches from one input connect via `andThen`” | Output of first branch may not be input to second | Use fan-out |
| “Zipping two lists by index is always right” | Can lose ID alignment | Product type / keyed join |
| “Filtering before zipping is harmless” | Breaks positional pairing | Filter after pairing properly |
| “`Pair<String,String>` prevents swapping IDs” | Both components share the same type | Domain wrappers / records |
| “`record` means deeply immutable data” | Child fields may be mutable | Defensive snapshots |
| “Closure capturing policy makes policy immutable” | May capture a mutable alias | Snapshot value objects |
| “A bound null is automatically checked upfront” | May fail later during callback execution | Validate at factory if required |
| “Curry solves `IOException`” | Checked exceptions are a separate obstacle | Shell / typed errors / checked interface |
| “`Optional` and `Function` always join via `andThen`” | Optional context requires unwrap/`flatMap` | Design `map`/`flatMap` |
| “Fanout can invoke callbacks in any order” | Effects/order/exceptions may differ | Explicit contracts and pure callbacks |
| “`Stream.map` always runs mapper every time” | Lazy intermediates and optimizations exist | Do not place mandatory side effects there |
| “`parallelStream` auto-synchronizes captured mutable lists” | Causes data races | Local accumulation / proper `collect` |
| “Two adapters yielding the same value proves the formula right” | Both can share the same bug | Independent hand-checked oracle |

## 52. Practice Exercises

**Exercise 1 — Identifying mismatches.** Given `f:String->Integer` and `g:BiFunction<Integer,Integer,String>`. Why does `f.andThen(g)` fail to compile? What information is missing?

**Exercise 2 — `BiFunction.andThen`.** Given `add:BiFunction<Integer,Integer,Integer>` and `format:Function<Integer,String>`, write a valid composition expression and determine its result type.

**Exercise 3 — Bind right.** Write `addFive:IntUnaryOperator` from `IntBinaryOperator add` without creating mutable data. Test with input 7.

**Exercise 4 — Bind left.** Write `subtractFrom100` from two-number subtraction. For input 7, what must the function return?

**Exercise 5 — Parameter order.** Why are `bindLeft(divide,100)` and `bindRight(divide,100)` not equivalent? Give results for input 5 on a valid division domain.

**Exercise 6 — Currying.** Write the Java signature of a function taking `BiFunction<A,B,R>` and returning `A -> (B -> R)`.

**Exercise 7 — Uncurrying.** Write a lambda converting `Function<Integer,Function<Integer,Integer>>` into `BiFunction<Integer,Integer,Integer>`.

**Exercise 8 — Distinguishing concepts.** Briefly explain the difference between **currying**, **partial application**, and **composition**.

**Exercise 9 — Three parameters.** Does Java `java.util.function` include a standard `TriFunction`? Name two ways to represent a three-argument function without `Object[]`.

**Exercise 10 — Tuple.** Write `record Pair<A,B>` and adapter `tupled` turning `BiFunction<A,B,R>` into `Function<Pair<A,B>,R>`.

**Exercise 11 — Domain product types.** When should `PricingInput(Subtotal,Policy)` be used instead of `Pair<Subtotal,Policy>`? Why does it protect order and semantics?

**Exercise 12 — Fan-out.** With `Person(name,age)`, build a `Function<Person,String>` outputting `"An (28)"` using `Person::name`, `Person::age`, and a merge function.

**Exercise 13 — Zip.** With `prices=[100,200,300]` and `counts=[2,1,4]`, compute `zipWith(prices,counts,(p,q)->p*q)` and state the policy when lengths differ.

**Exercise 14 — Alignment.** Two lists have equal lengths yet different SKU orderings. Why can index-based zipping fail? Propose a data structure preventing the bug.

**Exercise 15 — Filtering before zipping.** If zero quantities are filtered out before zipping, what data can be lost? State how to filter safely.

**Exercise 16 — Method references.** Distinguish `String::concat` and `"A"::concat` regarding parameter count in matching functional interfaces.

**Exercise 17 — Generics.** Explain why `bindRight` can accept `BiFunction<Number,Number,String>` and return `Function<Integer,CharSequence>`.

**Exercise 18 — Primitives.** When should `IntBinaryOperator`/`IntUnaryOperator` be chosen over `BiFunction<Integer,Integer,Integer>`/`Function<Integer,Integer>`?

**Exercise 19 — Mutable closure.** How can a callback binding `MutableRate` return two different prices for the same `cents`? What should be fixed if the entire batch must share one rate?

**Exercise 20 — Policy lifetime.** If tax rates vary per order, should one policy be bound for the whole batch? Choose an appropriate parameter-passing design.

**Exercise 21 — Null.** A `bindRight` is built with a null policy and fails only when `apply` runs elsewhere. How can the error be caught earlier with a clearer contract?

**Exercise 22 — Checked exceptions.** Why does currying a regular `BiFunction` not automatically solve `IOException` when a callback reads a file? Give two valid strategies.

**Exercise 23 — Optional.** After `parse:String->Optional<Integer>`, a check function needs `(Integer,minimum)->Optional<Integer>`. Which adapters/operators address **arity** and **Optional context** respectively?

**Exercise 24 — Independent errors.** Two parameters both need parsing and both are invalid. Why does a `flatMap` chain usually return only the first error? If both errors must be reported, which model should you choose?

**Exercise 25 — Evaluation order.** Does `fanout(f,g,h)` call `f` or `g` first per the lesson's implementation? If `f` throws an exception, does `g` run?

**Exercise 26 — Lazy evaluation.** Why cannot `Stream.map(boundRule).count()` serve as proof that `boundRule` executed on every element?

**Exercise 27 — Parallelism.** A callback holds a reference to an `ArrayList` and calls `add` on it. What risk arises when passing it to `parallelStream().map(...)`? What replaces it?

**Exercise 28 — Hand-calculating a quote.** A cart has two lines: 250 cents × 2 and 100 cents × 1. Discount 10%, tax 5% on post-discount amount. Compute subtotal/discount/tax/total.

**Exercise 29 — Comparing two policy-passing forms.** Write appropriate signatures for (A) one policy shared by 1,000 carts and (B) a policy accompanying each cart. Why shouldn't two separate pricing formulas be written?

**Exercise 30 — Equivalence law.** For the same `cart` and `policy`, state the property comparing `price(subtotal(cart),policy)`, `forPolicy(policy).apply(cart)`, and `perRequest().apply(request)`.

**Exercise 31 — Overflow and rounding.** Why does the case study use `BigInteger` and two `divide(10_000)` calls? What must change if tax policy requires HALF_UP rounding?

**Exercise 32 — Architectural decision.** An API takes seven `String` parameters, is called once a month, and has one call site. Should it be curried seven levels deep? Propose a more readable and testable design, including measurements if optimizing.

### Suggested Answers

1. `Function.andThen` expects a function taking **one Integer**; `BiFunction` needs **two**. Missing either the second Integer value or a rule to produce it.
2. `add.andThen(format)` has type `BiFunction<Integer,Integer,String>`; e.g. `apply(3,4)` produces a string describing sum 7.
3. `IntUnaryOperator addFive = x -> add.applyAsInt(x,5);`, yielding 12 for input 7.
4. `bindLeft(subtract,100)` takes `7` and returns `93`.
5. For `divide(a,b)=a/b` with nonzero b: `bindLeft(divide,100)(5)=20`, while `bindRight(divide,100)(5)=0` in Java integer division. Swapping positions yields a different calculation.
6. `<A,B,R> Function<A,Function<B,R>> curry(BiFunction<? super A,? super B,? extends R> op)` with body `a -> b -> op.apply(a,b)`.
7. `BiFunction<Integer,Integer,Integer> uncurried = (a,b) -> curried.apply(a).apply(b);`.
8. **Currying** transforms types into a chain of single-parameter functions; **partial application** fixes some arguments to produce a new function; **composition** feeds one function's output into another's input.
9. Java 17 has no `TriFunction` in `java.util.function`. You can define a three-parameter interface yourself, use nested `Function<A,Function<B,Function<C,R>>>`, or use a named input record.
10. `record Pair<A,B>(A first,B second){}`; `tupled(op)` returns `pair -> op.apply(pair.first(),pair.second())`.
11. When two values belong together with business meaning, a record with `subtotal`/`policy` fields is clearer to read and validate; generic pairs do not express roles or invariants.
12. `fanout(Person::name,Person::age,(name,age)->name+" ("+age+")")`.
13. `[200,200,1200]`. The lesson's adapter requires equal list lengths, throwing `IllegalArgumentException` otherwise; do not silently truncate.
14. Index does not represent ID. Use `OrderLine(sku,price,quantity)` or a keyed join by SKU/ID with relation validation.
15. Loses alignment with price/SKU. Pair into proper lines first, then filter whole `Line` objects.
16. `String::concat` is an unbound reference fitting `BiFunction<String,String,String>`; `"A"::concat` has a bound receiver so it fits `Function<String,String>`.
17. `? super Integer` accepts `Number`, while `? extends CharSequence` accepts returning `String`. Wildcards permit broader inputs and narrower outputs.
18. When numeric workloads are heavy and boxing incurs measurable cost; benchmark realistically, as JIT can eliminate some boxing in many cases.
19. The callback captures a reference to mutable rate; external code mutates `basisPoints` and the callback reads the updated value. Snapshot an immutable `Rate` before creating the callback, or pass policy explicitly each time if policy should vary.
20. Do not bind globally. Use `PricingRequest(cart,policy)` per request or `fanout` from request data, with properly timed policy snapshots.
21. Check `Objects.requireNonNull(policy,"policy")` in the factory/constructor when null is invalid. If missing policy is a business case, use an absence type or labeled error.
22. `Function.apply`/`BiFunction.apply` do not declare checked `IOException`; currying only reshapes parameters. Handle I/O at the shell, use a checked functional interface, or return `Result`.
23. `bindRight` fixes `minimum`, yielding `Function<Integer,Optional<Integer>>`; `Optional.flatMap` chains with the parsed result inside `Optional`.
24. `flatMap` stops when the first step fails, so the second parse may not run. To accumulate independent errors, use error-accumulating `Validation` or invoke both parsers and combine error lists explicitly.
25. The `fanout` implementation evaluates `first.apply(input)` before `second.apply(input)` (Java left-to-right). If first throws, second is not called.
26. `Stream.map` is lazy; terminal `count` can use the source size without invoking the mapper. Mandatory side effects must not sit inside map/peek.
27. Data races and lost/reordered elements from sharing mutable `ArrayList`. Use pure mappers and proper `collect`/`toList` or coordinate side effects separately.
28. `subtotal=600`, `discount=60`, `after=540`, `tax=27`, `total=567` cents.
29. A: `Function<Cart,Quote> forPolicy(PricingPolicy policy)`, pipeline maps many carts. B: `Function<PricingRequest,Quote> perRequest()`. Both call the same `price(Subtotal,Policy)`.
30. On valid inputs: all three `Quote` instances must match under `record.equals`. Also test with hand-checked oracles since all share `price`.
31. `BigInteger` prevents addition/multiplication overflow; `divide` models floor rounding for non-negative cents at each step. If HALF_UP is required, use explicit rounding division (e.g., `BigDecimal.setScale`/`divide` or quotient/remainder integer rounding) consistently at each step.
32. Not necessary. Use a `Request` record with clear field names and validation, a direct method, or a dedicated domain service. Optimize only after measuring throughput, allocation, latency, and verifying contracts; seven layers of closures add cognitive load.

## 53. Checklist When Composing Multi-Parameter Functions

1. **Types:** Are `A -> B` and `(B,C) -> R` written down explicitly?
2. **Arity:** Are parameter counts of the two functions clearly distinguished?
3. **BiFunction.andThen:** Is it understood that it transforms **output**, not supplies the **second input**?
4. **Data provenance:** Does the missing argument come from a constant, request, same input, or I/O?
5. **Binding:** Should the left or right parameter be fixed?
6. **Position:** Could subtraction/division/concatenation have reversed arguments?
7. **Currying:** Is stage-by-stage partial application genuinely needed?
8. **Uncurrying:** Does the target API expect a `BiFunction` or nested `Function`?
9. **Product type:** Would a `record` with named fields read better than `Pair`?
10. **Fan-out:** Do both branches accept the **same initial input**?
11. **Zip:** Are both sources properly aligned and equal in length?
12. **Filter:** Could filtering break the mapping between two lists before zipping?
13. **Domain types:** Are two parameters sharing a primitive/String type actually different in meaning?
14. **Generics:** Do `super`/`extends` wildcards follow data flow direction?
15. **Method references:** Does a bound vs. unbound receiver change arity?
16. **Overloads:** Is the target type specific enough for Java to resolve the method?
17. **Closures:** Is the captured policy immutable with the right lifetime?
18. **Null:** Are preconditions validated early at factory creation?
19. **Checked exceptions:** Is a `throws` interface or explicit error type needed?
20. **Optional/Result:** Are context results handled via `map`/`flatMap`, not merely arity adapters?
21. **Error accumulation:** Do you need only the first error or all independent errors?
22. **Evaluation:** Are branch call order and short-circuiting clear?
23. **Laziness:** Are you wrongly assuming `Stream.map` always invokes callbacks?
24. **Concurrency:** Is mutable state shared via closures inside a parallel Stream?
25. **Sources:** Are immutable snapshots preserved and inputs left unmutated?
26. **Tests:** Are bind/curry/uncurry/fanout laws tested on boundary inputs?
27. **Oracles:** Is there an independently computed business result, not just comparisons across adapters?
28. **Performance:** Are boxing, allocation, and retention actually measured issues?
29. **Readability:** Do adapters improve clarity, or turn a simple method into deeply nested generics?
30. **Design:** Is there one core domain calculation serving as the source of truth across all call styles?

## 54. Summary

For two single-parameter functions \(f:A\to B\) and \(g:B\to C\), direct composition via `andThen`/`compose` is natural because **the output of the first function supplies the entire input of the next**. When the next step takes multiple parameters, such as \(h:(B,C)\to R\), we must answer **where `C` comes from**. This is simultaneously a **function-type** problem and a **data-and-dependency design** problem.

If one parameter is fixed within a scope, **partial application** turns `BiFunction` into `Function` for pipeline chaining. If parameters must be supplied across stages, **currying** gives `A -> (B -> R)` and **uncurrying** converts back. If multiple values always travel together, a **record/product type** can carry clearer meaning. If both values are derived from one source, use **fan-out**; if from two independent sources, use **zip/join with an alignment contract**. These techniques do not mechanically replace one another.

In Java, `BiFunction.andThen` handles the **output**, not the missing argument. Syntactic connection alone is not enough: preserve **parameter order, domain invariants, errors, evaluation timing, side effects, laziness, and closure ownership**. The quoting case study showed one two-parameter computation invoked directly, via a policy-bound function, via fan-out per request, and via currying while sharing a single formula.

**Practical rule:** model the source of every parameter first; pick the simplest adapter; keep domain math and immutable data in the core; move I/O to contracted boundaries; and test equivalence laws alongside independent business oracles. Good composition is not **forcing every function to take one parameter**, but **creating a transformation flow that is readable, verifiable, and faithful to data meaning**.
