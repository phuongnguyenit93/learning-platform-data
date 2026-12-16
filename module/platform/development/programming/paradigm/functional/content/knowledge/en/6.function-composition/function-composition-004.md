# Associativity and the Role of the Identity Function

## 1. Can a Three-Step Pipeline Be Regrouped?

Suppose a product-code processing chain consists of three operations:

1. Trim leading and trailing whitespace.
2. Convert the code to uppercase using a locale-independent rule.
3. Add a prefix for display.

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> strip = String::strip;
Function<String, String> upper =
    value -> value.toUpperCase(Locale.ROOT);
Function<String, String> prefix =
    value -> "SKU:" + value;

String result = strip
    .andThen(upper)
    .andThen(prefix)
    .apply("  ab-12  ");

// "SKU:AB-12"
```

We have two ways to place parentheses:

```java
Function<String, String> leftGrouped =
    strip.andThen(upper).andThen(prefix);

Function<String, String> rightGrouped =
    strip.andThen(upper.andThen(prefix));
```

Both ways return the same result on valid inputs if the three functions are treated as pure transformations that throw no errors outside the defined domain. **This is the associativity law of function composition.**

Add a transformation that does nothing:

```java
Function<String, String> id = Function.identity();

Function<String, String> withIdentity =
    id.andThen(leftGrouped).andThen(id);
```

When applied, `withIdentity` still yields the exact same value as `leftGrouped`. That is **the role of the identity function**: a neutral transformation under composition.

These two laws look elementary, yet they form the foundation for:

- Grouping steps into modules or sub-pipelines without changing data meaning.
- Configuring pipelines dynamically from a list of transformations.
- Handling the case of zero transformation steps.
- Using `reduce` or `fold` to build an aggregate function.
- Writing law-based tests instead of checking only one example.
- Reasoning about refactoring and parallelizing at the **function-combination** level, when preconditions are guaranteed.

This lesson belongs to the **Function Composition** chapter of the **FUNCTIONAL_PROGRAMMING** module, aiming to teach functional thinking through pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, side effects, Functor/Monad, and software design trade-offs.

Examples use **Java 17**; standalone runnable code appears later alongside **JUnit 5** tests. The laws are stated at the model level and contrasted with Java's limitations, without assuming every lambda is a pure function.

### Expected Outcomes

After this lesson, learners can:

1. Write the exact types of a chain `A → B → C → D`.
2. Prove associativity by substituting expressions on the same input.
3. Accurately explain which function `compose` and `andThen` run first.
4. Recognize that **changing parentheses** differs from **reversing execution order**.
5. Use `Function.identity()` on both sides of composition.
6. Understand why an empty chain needs identity.
7. Recognize the **Monoid** structure of endomorphisms `T → T`.
8. Design a builder accepting transformation steps without a special case for empty.
9. Write JUnit law tests across multiple inputs, including boundary inputs.
10. Preserve data semantics, errors, and side effects during refactoring.
11. Distinguish composition laws from Functor, Monad, and fold laws.
12. Choose clear expressions in Java/OOP instead of creating unnecessary abstractions.

## 2. Mathematical Notation: Data Types Determine Composition

Given three functions:

```text
f : A → B
g : B → C
h : C → D
```

We define composition:

```text
(g ∘ f)(a) = g(f(a))
```

Read `g ∘ f` as **do f first, then do g**. The symbol `∘` is not multiplication and does not mean “run g first” merely because `g` appears on the left.

With three functions:

```text
h ∘ g ∘ f : A → D
```

```text
A ──f──► B ──g──► C ──h──► D
```

### 2.1. Type-Matching Condition

For `g ∘ f` to be valid, **the output of f must be suitable as the input of g**.

For example:

```text
f : String → Integer
g : Integer → Boolean
```

makes `g ∘ f : String → Boolean` valid. Yet if `g : Product → Boolean`, Java cannot compose it with `f` returning Integer without an appropriate type conversion.

### 2.2. Two Perspectives

**Functions as mappings:** a value in A is mapped through B, C, and D in sequence.

**Functions as design components:** each step can be written, tested, and reused independently, then joined via an operation with clear laws.

The core insight of this lesson lies in the second perspective: thanks to these laws, we can **change how components are grouped** without altering each component's algorithm.

## 3. Proving Associativity With an Arbitrary Input

Associativity states that:

```text
(h ∘ g) ∘ f = h ∘ (g ∘ f)
```

On both sides, we obtain a function `A → D`. To prove both functions yield the same value, pick an arbitrary `a ∈ A`.

Left-hand side:

```text
((h ∘ g) ∘ f)(a)
    = (h ∘ g)(f(a))
    = h(g(f(a)))
```

Right-hand side:

```text
(h ∘ (g ∘ f))(a)
    = h((g ∘ f)(a))
    = h(g(f(a)))
```

Both equal the same expression:

```text
h(g(f(a)))
```

Because `a` was chosen arbitrarily, the two functions are equal in the sense of **extensional equality**: they produce the same result for every input in the stated domain.

### 3.1. What the Proof Does NOT Say

It does not say:

```text
h(g(f(a))) = f(g(h(a)))
```

Swapping positions of `f`, `g`, `h` is generally **not even type-valid**. Even when all three share type `T → T`, results can still differ.

Associativity only allows **changing parentheses**, not **reordering functions**.

### 3.2. Preconditions When Moving to Real Programs

For total mathematical functions, the proof above follows directly from the definition of composition. In a Java program, also examine:

- Are there `null` inputs or values outside a function's domain?
- Can a callback throw an exception, halt the program, or fail to terminate?
- Does the function read the clock, random numbers, or mutable state?
- Are there side effects whose public contract requires a specific count/order?
- Is wrapper **creation** observed via object identity, stack traces, or instrumentation?

When reasoning like mathematical functions, start from **pure, deterministic functions total on the published domain**. Other cases must state the level of equivalence being preserved.

## 4. Distinguishing Associativity From Commutativity With a Simple Counterexample

Two integer transformations:

```java
Function<Integer, Integer> addThree =
    n -> n + 3;

Function<Integer, Integer> doubleIt =
    n -> n * 2;
```

Add first then multiply:

```java
int a = addThree
    .andThen(doubleIt)
    .apply(5);

// (5 + 3) * 2 = 16
```

Multiply first then add:

```java
int b = doubleIt
    .andThen(addThree)
    .apply(5);

// (5 * 2) + 3 = 13
```

`16 != 13`. Therefore, **composition is not commutative in general**.

Yet when adding a third operation, different **groupings** still yield the same value:

```java
Function<Integer, Integer> subtractOne =
    n -> n - 1;

var first =
    addThree.andThen(doubleIt)
        .andThen(subtractOne);

var second =
    addThree.andThen(
        doubleIt.andThen(subtractOne)
    );

first.apply(5);  // 15
second.apply(5); // 15
```

### 4.1. Comparison Table

| Law | Statement | Holds for function composition? |
| --- | --- | --- |
| Associativity | `(f ∘ g) ∘ h = f ∘ (g ∘ h)` | Yes, in a suitable function model |
| Commutativity | `f ∘ g = g ∘ f` | No, in general |
| Identity | `id ∘ f = f = f ∘ id` | Yes |
| Idempotence | `f ∘ f = f` | Only for certain special functions |
| Invertibility | `f⁻¹ ∘ f = id` | Only when a suitable inverse exists |

Do not infer idempotence or invertibility solely from associativity.

## 5. How Does Java 17 Express Composition?

Java does not use the `∘` symbol in syntax, yet the `Function<T,R>` interface has two default methods:

```java
Function<V, R> compose(
    Function<? super V, ? extends T> before
)

Function<T, V> andThen(
    Function<? super R, ? extends V> after
)
```

Meaning:

```text
f.compose(g) : call g first then call f
f.andThen(g): call f first then call g
```

Note: `compose` and `andThen` are declared on **Function objects**. They create a **new function** rather than applying immediately to data.

### 5.1. Reading Signatures With an Example

Suppose:

```java
Function<String, Integer> f =
    String::length;

Function<Integer, Boolean> g =
    n -> n >= 5;
```

We compose:

```java
Function<String, Boolean> result =
    f.andThen(g);
```

The type of `f` is String → Integer. The type of `g` is Integer → Boolean. Because Integer matches g's input, the result has type String → Boolean.

Trying `g.andThen(f)` causes a Java type error because g's Boolean output is not f's String input.

## 6. `andThen`: Reading a Pipeline Left to Right

In data processing, `andThen` is often easy to read:

```java
Function<String, String> normalize =
    String::strip;

Function<String, Integer> measure =
    String::length;

Function<Integer, String> describe =
    length -> "length=" + length;

Function<String, String> pipeline =
    normalize
        .andThen(measure)
        .andThen(describe);
```

With input `"  Java  "`:

```text
"  Java  "
    │ normalize
    ▼
"Java"
    │ measure
    ▼
4
    │ describe
    ▼
"length=4"
```

```java
pipeline.apply("  Java  ");
// "length=4"
```

### 6.1. Do Not Confuse When the Pipeline Is Built

```java
Function<String, String> pipeline =
    normalize.andThen(measure).andThen(describe);
```

This line **creates the composed function**; it has not called `normalize`/`measure`/`describe` on any concrete input. When `pipeline.apply(text)` is called, the callbacks run in sequence.

Do not confuse **function composition** with **precomputing a result** or memoization.

## 7. `compose`: Reading as “Run Before First”

Same processing chain:

```java
Function<String, String> pipeline =
    describe.compose(measure).compose(normalize);
```

When applied:

```text
describe ∘ measure ∘ normalize

applied to x:
describe(measure(normalize(x)))
```

Look at the order in Java:

```java
describe.compose(measure)
```

means a Function is created to **call measure first**, then call describe.

Next:

```java
describe.compose(measure).compose(normalize)
```

means normalize first, measure second, describe last.

### 7.1. Which Style Should You Choose?

- `andThen`: readable when expressing a transformation pipeline **from input to output**.
- `compose`: convenient when matching mathematical notation `f ∘ g` or wrapping a preprocessing step before an existing function.
- Mixing both: valid per API, yet may force readers to pause and trace the order.

Prefer **consistency** within a pipeline and give steps domain-meaningful names.

## 8. Two Ways to Write Associativity in Java

Given:

```java
Function<Integer, Integer> f =
    n -> n + 2;

Function<Integer, Integer> g =
    n -> n * 3;

Function<Integer, Integer> h =
    n -> n - 4;
```

With `andThen`:

```java
Function<Integer, Integer> left =
    f.andThen(g).andThen(h);

Function<Integer, Integer> right =
    f.andThen(g.andThen(h));
```

With `compose`, the same execution order f → g → h:

```java
Function<Integer, Integer> leftCompose =
    h.compose(g).compose(f);

Function<Integer, Integer> rightCompose =
    h.compose(g.compose(f));
```

All applied to 5 yield:

```text
5 + 2 = 7
7 × 3 = 21
21 - 4 = 17
```

**Be careful:** the order in which function names appear in `compose` is opposite to execution order. Do not look at the dot chain and assume h runs first.

### 8.1. Correspondence Table

| Mathematics | Java |
| --- | --- |
| `g ∘ f` | `f.andThen(g)` |
| `g ∘ f` | `g.compose(f)` |
| `h ∘ g ∘ f` | `f.andThen(g).andThen(h)` |
| `h ∘ g ∘ f` | `h.compose(g).compose(f)` |
| `id ∘ f` | `f.andThen(id)` |
| `f ∘ id` | `id.andThen(f)` |

In the last two rows, both equal f in **application result** by the identity law.

## 9. What Is the Identity Function?

For a set of values / type `A`, the identity function is:

```text
id_A : A → A

id_A(a) = a
```

It does not normalize, change type, or create a new domain value. It returns **the exact input value**.

Example:

```java
Function<String, String> identity =
    Function.identity();

String input = "Java";

String output = identity.apply(input);

// output.equals(input) == true
```

When the input is an object, `Function.identity()` returns that **same reference**, without copying:

```java
Object item = new Object();

Function<Object, Object> id =
    Function.identity();

assert item == id.apply(item);
```

### 9.1. Do Not Confuse the Identity Function With the Additive Identity

`0` is the identity of addition:

```text
0 + x = x = x + 0
```

`id` is the identity of **function composition**:

```text
id ∘ f = f = f ∘ id
```

Both serve as the **neutral element** in two different operations, yet are not the same kind of value.

## 10. Left Identity Law

Given `f : A → B`. The identity function on B has type `id_B : B → B`.

Law:

```text
id_B ∘ f = f
```

Proof for `a ∈ A`:

```text
(id_B ∘ f)(a)
    = id_B(f(a))
    = f(a)
```

In Java:

```java
Function<String, Integer> length =
    String::length;

Function<Integer, Integer> idInt =
    Function.identity();

Function<String, Integer> result =
    length.andThen(idInt);
```

`result.apply("Java")` equals `length.apply("Java")`: both give 4.

### 10.1. Why Must Identity Match Type B?

If `f : String → Integer`, a function used after f must accept Integer. Hence `id_B` must be `Function<Integer,Integer>`; you cannot arbitrarily use `Function<String,String>` on the output side.

## 11. Right Identity Law

Given `f : A → B`. The identity function on A has type `id_A : A → A`.

Law:

```text
f ∘ id_A = f
```

Proof:

```text
(f ∘ id_A)(a)
    = f(id_A(a))
    = f(a)
```

In Java:

```java
Function<String, String> idString =
    Function.identity();

Function<String, Integer> length =
    String::length;

Function<String, Integer> result =
    idString.andThen(length);
```

`result.apply("Java")` equals 4.

### 11.1. Identity Is a Family of Functions Per Type

There is no single Java object that simultaneously bears every type `A → A` across the entire system. At the model level, each type A has `id_A`. In Java, `Function.identity()` is a **generic static method** producing/returning a function of the type suited to the context.

Types can be specified explicitly:

```java
Function<String, String> stringId =
    Function.<String>identity();

Function<Integer, Integer> integerId =
    Function.<Integer>identity();
```

Do not assume `stringId == integerId` or that calls to `Function.identity()` always return the same instance. **The contract is the behavior of returning the input unchanged**, not lambda object identity.

## 12. Demonstrating the Identity Law With Differing Types

Given:

```java
Function<String, Integer> countCharacters =
    String::length;
```

We want to compare three `String → Integer` functions:

```java
Function<String, Integer> direct =
    countCharacters;

Function<String, Integer> idBefore =
    Function.<String>identity()
        .andThen(countCharacters);

Function<String, Integer> idAfter =
    countCharacters
        .andThen(Function.<Integer>identity());
```

Test on `"  hi  "`:

```text
direct    = 6
idBefore  = 6
idAfter   = 6
```

Notice identity **does not strip** the string: if you want trimmed length 2, you must add a real strip function. The identity function performs no “sensible default” transformation.

### 12.1. Why Not Use `Function<Object,Object>` as Identity for Everything?

Java has generic invariance and type bounds. A `Function<Object,Object>` can be used in some positions accepting `? super`/`? extends`, yet cannot always match a `Function<String,String>` reference under direct assignment.

`Function.identity()` is type-parameterized at **each call site**, avoiding casts and preserving type safety.

## 13. What Structure Do Associativity + Identity Form?

For a fixed type `T`, consider all functions:

```text
T → T
```

These functions are called **endomorphisms** on T. When two functions share the form `T → T`, we can compose them and still obtain `T → T`.

```text
f : T → T
g : T → T

g ∘ f : T → T
```

There are three properties:

1. **Closure:** composing two `T → T` functions stays `T → T`.
2. **Associativity:** `(h ∘ g) ∘ f = h ∘ (g ∘ f)`.
3. **Identity:** there exists `id_T` such that `id_T ∘ f = f = f ∘ id_T`.

A set together with an associative operation and an identity is a **Monoid**. Hence, the *endomorphism monoid* is a foundational example of a Monoid in functional programming.

### 13.1. Be Careful With the Word “Closure”

Two terms are easily confused:

- **Closure (algebraic closure)** of an operation: composing two endomorphisms remains within the same set of functions.
- **Closure (lexical closure)** in Java: a lambda capturing variables/references from an enclosing scope.

They share the same English word yet are **different concepts**.

### 13.2. Why Only Speak of a Monoid for `T → T`?

For functions of differing types:

```text
A → B → C
```

we can still compose and have separate identities at each type. However, they **do not reside in a single set closed under every combination**, so the entire heterogeneous system cannot be called a monoid in the elementary sense. The more general structure is described by a **category**: objects are types, morphisms are functions, with identities and associativity.

This lesson uses the monoid form of `T → T` functions to illustrate folding a list of transformation steps in Java.

## 14. Why Is a Monoid Useful for Dynamic Pipelines?

Suppose users can toggle string-processing steps on and off:

```text
strip
uppercase
replace spaces
add prefix
```

The number of steps may be 0, 1, or more. To merge a list of transformations into **a single Function**, we need:

- A way to combine two functions: `andThen`.
- A starting point that leaves data unchanged: `Function.identity()`.
- Independence from grouping: the associativity law.

That is precisely the job of a **monoid fold**.

### 14.1. Thought Flow

```text
List<Function<T,T>>
        │
        ▼
  reduce(
      identity,
      andThen
  )
        │
        ▼
    Function<T,T>
        │
        ▼
     apply(value)
```

An empty pipeline returns identity. There is no need to return `null` or throw for the “no processing steps” case.

## 15. Building a Pipeline With `reduce` Over a List of Functions

Example with an ordered list:

```java
import java.util.List;
import java.util.Locale;
import java.util.function.Function;

List<Function<String, String>> stages = List.of(
    String::strip,
    text -> text.toUpperCase(Locale.ROOT),
    text -> text.replace(" ", "_")
);

Function<String, String> pipeline =
    stages.stream().reduce(
        Function.identity(),
        (first, second) -> first.andThen(second)
    );

String output = pipeline.apply("  hello world  ");

// "HELLO_WORLD"
```

The `reduce` loop does not apply stages to a string immediately: it **constructs one composite Function**. Afterward `pipeline.apply(...)` runs each stage on real data.

### 15.1. Types and Order

Each element of `stages` has type `Function<String,String>`. The combiner:

```text
combine(first, second) =
    first.andThen(second)
```

preserves the order first → second. This operation is **associative yet non-commutative**. If the source is a List with an encounter order, reducing via ordered reduction preserves the order meaning of functions in the pipeline.

### 15.2. Why Is the Result Type `String → String`?

Each stage takes String and returns String, so their composition keeps that type. If one stage returns Integer, it cannot be stored in `List<Function<String,String>>`; a typed step-by-step chain or a more general abstraction is needed.

## 16. An Empty Pipeline Is the Most Important Test for Identity

```java
List<Function<String, String>> stages =
    List.of();

Function<String, String> pipeline =
    stages.stream().reduce(
        Function.identity(),
        Function::andThen
    );

String value = pipeline.apply("abc");

// "abc"
```

Since the list is empty, there are no steps to chain. The right result matching “apply no transformations” is:

```text
pipeline = identity
```

### 16.1. Less Clear Alternatives

**Returning null:**

```java
return stages.isEmpty()
    ? null
    : compose(stages);
```

Callers must check for null and may forget.

**Returning a throwing function:**

```java
return value -> {
    throw new IllegalStateException(
        "no stages"
    );
};
```

That only makes sense if the business truly forbids empty pipelines.

**Special-casing with multiple branches:**

```java
if (stages.size() == 0) ...
if (stages.size() == 1) ...
```

Unnecessary if the contract permits 0 steps. Identity unifies all cases into one simple rule.

### 16.2. “Do Nothing” Is a Useful Behavior

In application configuration:

- No normalizer enabled yet.
- No extra processing plugins.
- No compatible transformation step needs to run.
- A pipeline filters out all steps via feature flags.

Identity lets every branch return **the same `Function` type**, sparing callers from knowing how many steps the pipeline has.

## 17. Identity Differs From a “Reset to Default Value” Step

```java
Function<String, String> id =
    Function.identity();

Function<String, String> emptyString =
    text -> "";
```

For input `"abc"`:

```text
id("abc")          = "abc"
emptyString("abc") = ""
```

`emptyString` may be a useful function, yet it is **not the identity** for composition on String.

Similarly:

```java
Function<List<Integer>, List<Integer>> idList =
    Function.identity();

Function<List<Integer>, List<Integer>> emptyList =
    input -> List.of();
```

A function returning an empty List is not identity when the input contains elements.

### 17.1. Identity Does Not Necessarily Create a Copy

`Function.identity()` returns the same object reference. If the input is a mutable List, identity **does not freeze** or copy the list.

```java
List<String> source =
    new ArrayList<>(List.of("A"));

Function<List<String>, List<String>> id =
    Function.identity();

List<String> result = id.apply(source);

result == source; // true
```

If the business requires a snapshot, use `List.copyOf` as a **distinct meaningful transformation** — do not call it reference identity.

## 18. Testing Associativity: Compare Outputs, Not `Function` Objects

Two calls:

```java
Function<Integer, Integer> left =
    f.andThen(g).andThen(h);

Function<Integer, Integer> right =
    f.andThen(g.andThen(h));
```

may allocate two **different** function instances. Java does not require:

```java
left.equals(right)
```

to return true. By default, lambdas usually have equality based on object identity rather than all outputs.

### 18.1. Extensional Testing Over a Dataset

```java
List<Integer> samples =
    List.of(-10, -1, 0, 1, 5, 20);

for (int value : samples) {
    assertEquals(
        left.apply(value),
        right.apply(value)
    );
}
```

A sample set **does not prove** the law for all inputs; it verifies the implementation on the test domain. The mathematical proof explains why the law holds for suitable functions; tests catch mistakes when translating to concrete APIs.

### 18.2. Testing With Typed Output

If `f`, `g`, `h` have differing types, both sides must have the **same `Function<A,D>` type**. Compare corresponding outputs rather than erasing to raw `Function` and casting blindly.

## 19. Testing Identity on Both Sides

Given a function `f : A → B`, two tests are needed:

```text
id_B ∘ f ≡ f
f ∘ id_A ≡ f
```

Here is an example with `f : String → Integer`:

```java
Function<String, Integer> length =
    String::length;

Function<String, Integer> leftIdentity =
    length.andThen(Function.identity());

Function<String, Integer> rightIdentity =
    Function.<String>identity()
        .andThen(length);

List<String> samples =
    List.of("", "a", "Java");

for (String text : samples) {
    assertEquals(
        length.apply(text),
        leftIdentity.apply(text)
    );

    assertEquals(
        length.apply(text),
        rightIdentity.apply(text)
    );
}
```

### 19.1. Why Test Both Sides?

For other general operations (such as custom combiners), a value can be a **one-sided identity** without being an identity on the other side. Testing both sides builds a habit that catches bugs in custom abstractions.

### 19.2. When Functions Have Side Effects

If `length` is replaced by a function that logs or increments a counter, **value** comparison might still pass, yet does not verify the **effect trace**. If the contract requires logging once per `apply`, write a dedicated test. Do not assume checking `equals` on outputs covers all kinds of behavior.

## 20. Reading Two Groupings as Trees

Given:

```text
f : A → B
g : B → C
h : C → D
```

Left-associated tree:

```text
         andThen
         /     \
     andThen    h
      /   \
     f     g
```

Right-associated tree:

```text
         andThen
         /     \
        f      andThen
                /   \
               g     h
```

The **`Function` wrapper structure** differs, yet the callback execution order upon application remains:

```text
input → f → g → h → output
```

### 20.1. Why Can Changing the Tree Matter at Runtime?

Although output values match under law conditions, building different wrapper trees can affect:

- Call stack depth when composing very many steps.
- Order of wrapper construction and null argument checks.
- Profiling, instrumentation, or stack traces upon exceptions.
- JIT inlining and allocation elimination.
- Function creation timing when using side-effecting factories.

Extensional laws help **reason about values**. They do not promise that two `Function` objects have the same representation or performance.

## 21. Associativity Still Requires Defining the Equivalence Relation

At least four levels of equivalence must be distinguished:

| Level | Example condition | When needed |
| --- | --- | --- |
| Same value | `left.apply(x).equals(right.apply(x))` | Pure transformations |
| Same error | Same error type/code on invalid input | API validation |
| Same effects | Same DB writes, event ordering | Effectful workflows |
| Same time/resources | Same latency, allocation, close behavior | Performance/SLAs |

When saying **two pipelines are semantically equivalent**, state which levels are preserved.

### 21.1. With Pure and Total Functions

If `f`, `g`, `h` are all pure, deterministic transformations total on the valid domain, **same result** is the central criterion. Changing composition parentheses does not require changing callback order to achieve that result.

### 21.2. With Exceptions

If f throws an exception, both `andThen` groupings (with the same valid Functions) call f first and never invoke g/h after the error occurs. However, **stack traces** or extra wrappers may differ. If code inspects exception messages/identity or timing, check the specific contract; do not overextend a value theorem into a theorem about every VM detail.

### 21.3. With Side Effects

If callbacks only record a deterministic trace and run in the same order f→g→h, both groupings can still produce the same trace. Thus claiming “any side effect breaks associativity” is **too simplistic**.

The accurate statement is: **effects are not automatically covered by extensional proofs**. Examine wrapper construction, control flow, retries, threads, and actual side effects before declaring a refactor equivalent across all observation channels.

## 22. When Can the Order of Two Functions Be Changed?

Even though composition is **not commutative in general**, certain special pairs of functions commute on a stated domain:

```java
Function<Integer, Integer> addTwo =
    n -> n + 2;

Function<Integer, Integer> addThree =
    n -> n + 3;
```

Without addition overflow, both orders return `n + 5`.

Yet:

```java
Function<Integer, Integer> doubleIt =
    n -> n * 2;
```

`addTwo.andThen(doubleIt)` is not equivalent to `doubleIt.andThen(addTwo)` in general.

### 22.1. Commutativity on a Narrow Domain

A pair of operations can agree in output **only on a subset of inputs**. For instance, `removeSpaces` and `toUpperCase` might match on specific ASCII strings without implying they commute across all Unicode/Locale/normalization policies.

### 22.2. Do Not Arbitrarily Swap Validation and Parsing Steps

```java
Function<String, Integer> parse =
    Integer::parseInt;
```

If `strip` removes whitespace before `parse`:

```java
String::strip → Integer::parseInt
```

moving parse first is not even type-valid if you still want to strip a String, and could turn `" 12 "` from success into failure. **Data types and function preconditions** prevent many erroneous reorderings even before running tests.

## 23. Partial Functions: Differences Between Math Models and Java

`String::length` throws `NullPointerException` on null. `Integer.parseInt` throws `NumberFormatException` on malformed strings. Thus, they are not **total functions** over every value Java can pass for the same reference type.

```java
Function<String, Integer> parse =
    Integer::parseInt;
```

We can state the domain:

```text
D = set of strings representing valid int integers.
parse : D → int
```

On domain D, parsing can be viewed as a deterministic transformation.

### 23.1. Domain Specialization Makes Reasoning Easier

Instead of letting arbitrary Strings enter every step, use a validated data type:

```java
record ValidIntText(String text) {
    ValidIntText {
        Objects.requireNonNull(text);

        if (!text.matches("[+-]?[0-9]+")) {
            throw new IllegalArgumentException(
                "invalid integer text"
            );
        }

        Integer.parseInt(text); // Also catches overflow.
    }
}
```

Once `ValidIntText` is constructed successfully, `Integer.parseInt(value.text())` has a valid domain guaranteed by the record invariant. This is an example of using **data modeling** to support composition laws.

### 23.2. Do Not Coerce Every Error Into a Default Value

```java
Function<String, Integer> unsafe =
    text -> {
        try {
            return Integer.parseInt(text);
        } catch (Exception ignored) {
            return 0;
        }
    };
```

This does not merely “make the function total”; it changes **error semantics** into `0`, where `0` could itself be valid data. When errors should be data, use a typed `Result`/`Validation` or publish an explicit default policy.

## 24. Does Identity Rescue an Invalid Function?

Suppose:

```java
Function<String, Integer> parse =
    Integer::parseInt;

Function<String, Integer> withId =
    Function.<String>identity()
        .andThen(parse);
```

On `"abc"`, both `parse.apply("abc")` and `withId.apply("abc")` fail at parse. Identity **does not validate inputs** or recover from failures. It simply returns the value for the next step to handle per its logic.

### 24.1. Identity in `Optional` Differs From Fallback

```java
Optional<String> maybe =
    Optional.empty();

Optional<String> unchanged =
    maybe.map(Function.identity());
```

`unchanged` remains empty. Do not mistake identity for `orElse("default")`. Fallback is an **additional business behavior**, not the neutral element of composition.

## 25. Anti-Error-Order Pattern: Naming Steps

A multi-step pipeline is prone to mistakes when everything is anonymous lambdas:

```java
Function<String, String> pipeline =
    text -> ...
```

Extract named steps:

```java
Function<String, String> stripOuterWhitespace =
    String::strip;

Function<String, String> uppercaseCode =
    text -> text.toUpperCase(Locale.ROOT);

Function<String, String> addSkuPrefix =
    text -> "SKU:" + text;
```

Then:

```java
Function<String, String> skuPipeline =
    stripOuterWhitespace
        .andThen(uppercaseCode)
        .andThen(addSkuPrefix);
```

Each step should document **preconditions and postconditions**, e.g.:

| Step | Input | Output | Policy |
| --- | --- | --- | --- |
| Strip | Non-null String | String | Trim whitespace on both ends |
| Uppercase | Non-null String | String | `Locale.ROOT` |
| Prefix | Non-null String | String | Prepend `SKU:` |
| Identity | String | Same input String | Do nothing |

Changing grouping can improve readability while preserving order. Reordering steps is a different decision requiring domain and output checks.

## 26. Function Composition Helps Reuse a Standard Chain

Suppose a module uses the same three normalization steps:

```java
static Function<String, String> skuNormalizer() {
    Function<String, String> strip =
        String::strip;

    Function<String, String> upper =
        s -> s.toUpperCase(Locale.ROOT);

    Function<String, String> removeHyphens =
        s -> s.replace("-", "");

    return strip
        .andThen(upper)
        .andThen(removeHyphens);
}
```

Usage:

```java
Function<String, String> normalize =
    skuNormalizer();

normalize.apply("  ab-12  "); // "AB12"
```

### 26.1. Functions Returning Functions and Composition Laws

`skuNormalizer` is a **function factory** taking no parameters and returning a composite Function. To specialize by policy:

```java
static Function<String, String> skuNormalizer(
    boolean removeHyphens
) {
    Function<String, String> base =
        ((Function<String, String>) String::strip)
            .andThen(s ->
                s.toUpperCase(Locale.ROOT)
            );

    Function<String, String> optionalStep =
        removeHyphens
            ? s -> s.replace("-", "")
            : Function.identity();

    return base.andThen(optionalStep);
}
```

The identity function keeps **the same composition structure** across both branches:

```text
removeHyphens = true  → base → removeHyphens
removeHyphens = false → base → identity
```

No need to return null or build a pipeline with a different type.

### 26.2. Limitations of the Sample Code

The `strip`/`toUpperCase`/`replace` steps accept non-null Strings. If inputs can be null or contain special Unicode data, add appropriate specifications and tests. This example illustrates an internal code style and does not claim every real-world SKU can drop hyphens or be uppercased without losing meaning.

**Next: applying the laws to build configurable pipelines, handle typed errors, test laws, and evaluate side effects.**

## 27. Building a Configurable Pipeline From a List of Steps

An internal tool allows picking arbitrary operations on product codes:

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

static <T> Function<T, T> chain(
    List<Function<T, T>> stages
) {
    Objects.requireNonNull(stages, "stages");

    // Snapshot structure + reject null steps.
    List<Function<T, T>> snapshot =
        List.copyOf(stages);

    return snapshot.stream().reduce(
        Function.identity(),
        Function::andThen
    );
}
```

Usage:

```java
List<Function<String, String>> steps = List.of(
    String::strip,
    s -> s.toUpperCase(Locale.ROOT),
    s -> s.replace("-", "")
);

Function<String, String> normalize = chain(steps);

normalize.apply("  ab-12  "); // "AB12"
```

### 27.1. Why Are Both Laws Needed Together?

- `Function.identity()` handles the zero-step case, playing the **identity** role.
- `Function::andThen` combines steps, relying on **associativity** to regroup without changing data results.
- `List` preserves **encounter order**: steps run left to right.
- `List.copyOf` isolates the step chain structure from additions/removals/reordering of the source List after construction.

### 27.2. Snapshotting the List Does Not Make Each Step Pure

A `Function<T,T>` can capture mutable objects or perform I/O. `List.copyOf` only retains **references to Functions**, without freezing the environments lambdas capture. For a pure pipeline, each step and input data must satisfy purity conditions.

### 27.3. Java Generic Invariance

`List<UnaryOperator<String>>` is not directly assignable to `List<Function<String,String>>` because Java generic Lists are invariant. If using many `UnaryOperator` instances, design an overload accepting appropriate wildcards or convert elements to `Function<String,String>` with exact types. Do not drop generics with raw `List` just to “get it to compile”.

## 28. Writing the Same Fold With a Loop to Understand the Essence

You do not need Stream to express a fold:

```java
static <T> Function<T, T> chainLoop(
    List<Function<T, T>> stages
) {
    Objects.requireNonNull(stages, "stages");

    Function<T, T> result =
        Function.identity();

    for (Function<T, T> step : stages) {
        result = result.andThen(
            Objects.requireNonNull(step, "step")
        );
    }

    return result;
}
```

The loop starts from identity:

```text
result0 = id

result1 = id ∘? step1
        = id.andThen(step1)

result2 = result1.andThen(step2)

result3 = result2.andThen(step3)

...
```

This is a **left fold**, combining sequentially from the left. The `result` variable is reassigned **locally inside the builder** without mutating caller values: the method returns a new Function. Encapsulated local mutability aligns with functional-core thinking.

### 28.1. Both Approaches Do Not Necessarily Have the Same Cost

`reduce` builds the composite Function via wrappers. `chainLoop` does the same. For a chain of a few steps this is simple; for tens of thousands of steps, wrapper depth can incur stack cost when invoked. Evaluate realistic load patterns rather than assuming algebraic laws guarantee performance.

### 28.2. An Iterative Execution Variant

```java
static <T> Function<T, T> chainIterative(
    List<Function<T, T>> stages
) {
    List<Function<T, T>> stable =
        List.copyOf(stages);

    return input -> {
        T value = input;

        for (Function<T, T> step : stable) {
            value = step.apply(value);
        }

        return value;
    };
}
```

**Value** results match the composition fold when all steps are pure and total on the domain; at runtime, this variant applies steps iteratively instead of calling a deeply nested wrapper tree. It keeps the Function list in a closure, changing allocation/retention patterns and stack shape.

## 29. Partition Law: Splitting a Step List and Recombining

Given an ordered list of steps:

```text
steps = [f1, f2, f3, f4]
```

Split at any index:

```text
left  = [f1, f2]
right = [f3, f4]
```

With `chain` as defined:

```text
chain(steps)
    ≡
chain(left).andThen(chain(right))
```

This is the **partition law** of folding over a monoid. If left or right is empty, identity ensures the law still holds.

### 29.1. Proof via Associativity

```text
chain([f1, f2, f3])
    = id ⋄ f1 ⋄ f2 ⋄ f3

chain([f1]).andThen(chain([f2,f3]))
    = (id ⋄ f1) ⋄ (id ⋄ f2 ⋄ f3)

    ≡ id ⋄ f1 ⋄ f2 ⋄ f3
```

The symbol `⋄` here denotes `andThen`, with steps applied in order. The symbol `≡` indicates **equivalence of results upon application** under law conditions, without requiring the same Function object.

### 29.2. When Is This Useful?

- Splitting processing configuration into multiple named groups.
- Merging “normalize”, “classify”, and “display” sections in order.
- Writing property tests for pipeline builders.
- Justifying that refactoring module groupings does not change values.
- Adding an empty step group without special-casing.

## 30. Can Parallel Reduction Be Used to Combine Functions?

By types and laws:

```java
Function<String, String> pipeline =
    stages.parallelStream().reduce(
        Function.identity(),
        Function::andThen
    );
```

When the source has an encounter order, combining with `andThen` is associative in results for suitable functions, and Stream performs ordered reduction per contract, **constructing the composite Function** can preserve step order in the chain.

Yet there are three important caveats:

1. **Parallel here builds the chain**, it does not mean one input goes through stages concurrently. Each stage's output remains the next stage's input.
2. `andThen` allocates wrappers with overhead; parallelizing pipeline construction for a few steps is rarely **beneficial**.
3. If `unordered()` is used or results are merged by task completion order, step order can change. Composition is not commutative; changing order can change results.

### 30.1. Do Not Use Associativity as an Excuse to Discard Order

String concatenation `"A" + "B"` is associative yet non-commutative; function composition is the same. To safely drop encounter order, a stronger law is required: **the order of transformations does not affect results** over the published domain. That rarely holds for multi-stage normalization pipelines.

## 31. Function Composition Differs From Composing Context-Wrapped Operations

A pure function:

```text
parse : String → Integer
```

can use `Function.andThen` with:

```text
double : Integer → Integer
```

Yet a parser returning Optional:

```text
parseMaybe : String → Optional<Integer>
```

cannot be composed directly with:

```text
halfIfEven : Integer → Optional<Integer>
```

via `parseMaybe.andThen(halfIfEven)`, because the output of parseMaybe is `Optional<Integer>`, while halfIfEven needs **Integer**, not Optional<Integer>.

### 31.1. Composing With `flatMap`

```java
Function<String, Optional<Integer>> parseMaybe =
    text -> {
        try {
            return Optional.of(
                Integer.parseInt(text)
            );
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    };

Function<Integer, Optional<Integer>> halfIfEven =
    n -> n % 2 == 0
        ? Optional.of(n / 2)
        : Optional.empty();

Function<String, Optional<Integer>> pipeline =
    text -> parseMaybe.apply(text)
        .flatMap(halfIfEven);
```

If parsing fails, empty Optional propagates without calling halfIfEven. If parsing succeeds, the next step uses the parsed value.

This is composing functions of the form `A → F<B>` inside a context supporting `flatMap`, sometimes called **Kleisli composition**. It relates to Monads, yet is **not the same operation** as plain `Function.andThen`.

## 32. A Helper for Optional Kleisli Composition

We can encapsulate this chaining:

```java
static <A, B, C> Function<A, Optional<C>>
andThenOptional(
    Function<A, Optional<B>> first,
    Function<B, Optional<C>> second
) {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");

    return input -> first.apply(input)
        .flatMap(second);
}
```

Usage:

```java
Function<String, Optional<Integer>> composed =
    andThenOptional(
        parseMaybe,
        halfIfEven
    );
```

Here:

```text
first : A → Optional<B>
second: B → Optional<C>
result: A → Optional<C>
```

### 32.1. What Is the Identity for This New Composition?

```text
pure : A → Optional<A>
pure(a) = Optional.of(a)
```

for non-null A. This is the **Kleisli identity** for the Optional context, differing from the direct `id_A : A → A`.

### 32.2. Associativity Still Holds, Under a Different Law

Three context-returning functions chained via `flatMap` obey the Monad associativity law:

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

These laws rely on Optional/Monad semantics and suitable callback preconditions. **Do not use `Function.identity()` as an identity of type `A → Optional<A>`**, because it returns A rather than Optional<A>.

## 33. Functor Law: `map(identity)` Also Plays an Identity Role

With `Optional<A>`:

```java
Optional<String> maybe =
    Optional.of("Java");

Optional<String> unchanged =
    maybe.map(Function.identity());

assert unchanged.equals(maybe);
```

This is the Functor identity law:

```text
fa.map(id) = fa
```

Functor composition law:

```text
fa.map(f).map(g)
    =
fa.map(f.andThen(g))
```

for pure, type-compatible, non-null callbacks under the comparison contract.

### 33.1. Two Levels of Identity

- `id_A` is the identity of **function composition**.
- `map(id_A)` is the identity transformation **lifted into the Optional context**.

For example, `Optional.empty()` must also remain unchanged by the law:

```java
Optional<String> none = Optional.empty();

assert none.map(Function.identity())
    .equals(Optional.empty());
```

Do not assume mapping Optional with an identity function will fabricate a value inside an empty Optional.

## 34. Composition With Result: Errors Must Preserve Information

A Result type can model:

```text
Result<SuccessValue, Error>
    = Ok(SuccessValue) | Err(Error)
```

A safe transformation:

```text
parse : String → Result<Int, ParseError>
check : Int → Result<ValidInt, ValidationError>
```

To chain two steps, unify the error type or use a sum type covering multiple error kinds. Then `flatMap/andThen` on Result decides:

- Ok branch → call next step with value.
- Err branch → preserve error; do not fabricate a default value.
- If the next step returns Err → return that error in the defined type.

### 34.1. Why Does This Relate to the Lesson?

The goal is not re-proving all Monad laws, but **avoiding misusing identity**. `Function.identity()` is neutral only for composing ordinary pure functions. When outputs live in an error context, the neutral element of context-aware composition must **wrap a value into a success result**.

### 34.2. Do Not Erase Errors for Convenience

```java
// Should not default blindly:
int parsed = parseMaybe.apply(text).orElse(0);
```

If 0 is a valid value, a parser failure gets treated as success. That is **changing the error contract**, not applying an identity law.

## 35. The Identity Function in a State-Update Pipeline

An FP model often describes immutable state updates as:

```text
update : State → State
```

Suppose:

```java
record Counter(int value) {}

Function<Counter, Counter> increment =
    state -> new Counter(
        Math.addExact(state.value(), 1)
    );

Function<Counter, Counter> doubleIt =
    state -> new Counter(
        Math.multiplyExact(state.value(), 2)
    );
```

Create a pipeline:

```java
Function<Counter, Counter> update =
    increment.andThen(doubleIt);

Counter result = update.apply(new Counter(3));

// Counter(8)
```

Changing only parentheses of three updates without changing order preserves the result under suitable preconditions.

### 35.1. Pipeline With No Update Step

```java
Function<Counter, Counter> noChange =
    Function.identity();
```

`noChange.apply(state)` returns `state` itself. Since `Counter` is a record holding only primitives with no exposed mutable data, reusing this object is safe within the scope of the lesson.

### 35.2. Identity Does Not Automatically Provide Undo

Reversing an update chain requires suitable inverse functions; not every `State → State` function has an inverse. For example, `state -> new Counter(0)` discards prior state information and cannot be recovered by identity alone.

## 36. Idempotency and Invertibility Differ From Identity

A function `f` is **idempotent** if:

```text
f ∘ f = f
```

Example:

```java
Function<String, String> strip =
    String::strip;

strip.andThen(strip).apply("  A  ");
// "A", same as stripping once.
```

`strip` is idempotent under its specific semantics, yet **is not identity** because it can alter the input.

A function `f` is invertible on a suitable domain if there exists `g`:

```text
g ∘ f = id
f ∘ g = id
```

For example, adding 3 and subtracting 3 on **mathematical integers** are inverses. With Java `Math.addExact`, overflow and exceptions matter; do not claim total invertibility over every int.

### 36.1. Why Distinguish Them?

Associativity **does not imply** idempotency or invertibility. A pipeline can compose safely while running the same step twice changes data. Do not infer “pure function” means “running twice equals running once”.

## 37. Side Effects: Identity Must Not Be Substituted With Observable Operations

A diagnostic function:

```java
Function<String, String> traced = value -> {
    System.out.println("seen: " + value);
    return value;
};
```

In **output value**, `traced.apply(x) = x`. Yet in **side effects**, it is not pure identity: it prints a line. Inserting it into a pipeline changes traces and cost.

### 37.1. Two Different Relations

```text
value-equivalent:
    traced(x) == x (by value)

effect-equivalent:
    traced is not equivalent to id
    because it produces a console write event
```

Therefore, if system design treats logs, audits, file writes, or metrics as observable behavior to preserve, `traced` **is not a true neutral element** when composing effectful programs.

### 37.2. `peek` Is Not a Reliable Identity for Auditing

```java
stream.peek(value -> audit(value)).count();
```

Stream can optimize `count` without traversing elements when size is known, skipping `peek`. Returning the same element value in `peek` does not turn an audit callback into a guaranteed effect. Record audits at a business boundary with an explicit contract.

## 38. Associativity Does Not Allow Running Dependent Stages in Parallel on One Input

Consider:

```text
f : A → B
g : B → C
h : C → D
```

The pipeline needs **g(f(input))**, so g depends on f's output, and h depends on g's output.

Even though composition is associative, you cannot say:

```text
run f(input), g(input), h(input) in parallel
```

because input types of g/h differ and data dependencies prohibit it.

### 38.1. Parallelizing Across Multiple Inputs Can Make Sense

For a pure function `pipeline : A → D`:

```java
List<D> outputs = inputs.parallelStream()
    .map(pipeline)
    .toList();
```

this is **parallelism across independent inputs**, not running stages of one input concurrently.

Additional requirements still apply: stable inputs/closures, stateless/non-interfering callbacks, ordered sources if ordered results are needed, sufficient workload size, and contracted error handling.

## 39. Complete Java 17 Program: Two Groupings, One Result

This example has **different input/output types at each step**, demonstrating that associativity is not limited to `String → String`.

Place the entire code below into `CompositionLawDemo.java` in a Java 17 project:

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public final class CompositionLawDemo {
    private CompositionLawDemo() {}

    public record RawProduct(
        String rawSku,
        long priceCents
    ) {
        public RawProduct {
            Objects.requireNonNull(rawSku, "rawSku");

            if (priceCents < 0) {
                throw new IllegalArgumentException(
                    "negative price"
                );
            }
        }
    }

    public record Product(
        String sku,
        long priceCents
    ) {
        public Product {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException(
                    "empty normalized SKU"
                );
            }
        }
    }

    public record Card(
        String sku,
        int length,
        long priceCents
    ) {}

    public static Product normalize(
        RawProduct input
    ) {
        Objects.requireNonNull(input, "input");

        String sku = input.rawSku()
            .strip()
            .toUpperCase(Locale.ROOT)
            .replace("-", "");

        return new Product(
            sku,
            input.priceCents()
        );
    }

    public static Card measure(Product product) {
        Objects.requireNonNull(product, "product");

        return new Card(
            product.sku(),
            product.sku().length(),
            product.priceCents()
        );
    }

    public static String render(Card card) {
        Objects.requireNonNull(card, "card");

        return "SKU=" + card.sku()
            + ";LENGTH=" + card.length()
            + ";CENTS=" + card.priceCents();
    }

    public static Function<RawProduct, String>
    groupedLeft() {
        Function<RawProduct, Product> f =
            CompositionLawDemo::normalize;

        Function<Product, Card> g =
            CompositionLawDemo::measure;

        Function<Card, String> h =
            CompositionLawDemo::render;

        return f.andThen(g).andThen(h);
    }

    public static Function<RawProduct, String>
    groupedRight() {
        Function<RawProduct, Product> f =
            CompositionLawDemo::normalize;

        Function<Product, Card> g =
            CompositionLawDemo::measure;

        Function<Card, String> h =
            CompositionLawDemo::render;

        return f.andThen(g.andThen(h));
    }

    public static Function<RawProduct, String>
    withIdentity() {
        Function<RawProduct, RawProduct> before =
            Function.identity();

        Function<String, String> after =
            Function.identity();

        return before
            .andThen(groupedLeft())
            .andThen(after);
    }

    public static Function<String, String> chain(
        List<Function<String, String>> stages
    ) {
        List<Function<String, String>> stable =
            List.copyOf(stages);

        return stable.stream().reduce(
            Function.identity(),
            Function::andThen
        );
    }

    public static void main(String[] args) {
        RawProduct input =
            new RawProduct("  ab-12  ", 1_500L);

        String expected =
            "SKU=AB12;LENGTH=4;CENTS=1500";

        String left = groupedLeft().apply(input);
        String right = groupedRight().apply(input);
        String withId = withIdentity().apply(input);

        if (!expected.equals(left)
            || !expected.equals(right)
            || !expected.equals(withId)) {
            throw new AssertionError(
                "composition law failed"
            );
        }

        if (!chain(List.of())
            .apply("unchanged")
            .equals("unchanged")) {
            throw new AssertionError(
                "identity for empty pipeline failed"
            );
        }

        System.out.println(left);
    }
}
```

Output:

```text
SKU=AB12;LENGTH=4;CENTS=1500
```

### 39.1. Types Across Stages

```text
RawProduct
    │ normalize
    ▼
Product
    │ measure
    ▼
Card
    │ render
    ▼
String
```

`groupedLeft` and `groupedRight` have **the same type `Function<RawProduct,String>`** and produce the same value on valid data. They differ only in wrapper trees.

### 39.2. Controlled Error Cases

`new RawProduct(null,1500)` throws in the constructor. `new RawProduct("  ",1500)` passes the constructor yet is rejected in `normalize` because the normalized SKU becomes blank. Both groupings pass through the same check chain under normal conditions.

### 39.3. Role of `Card`

`Card` is an intermediate value record proving that composition preserves types going from A to D, without requiring every stage to be `T → T`. Only the `chain` builder in this lesson uses a set of **same-type** steps to form a monoid fold.

## 40. JUnit 5: Testing Associativity Across Multiple Inputs

Assume `CompositionLawDemo` is in the source tree of a project with JUnit Jupiter 5.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class CompositionLawDemoTest {

    @Test
    void groupingDoesNotChangeProductOutput() {
        var samples = List.of(
            new CompositionLawDemo.RawProduct(
                "ab-12", 1_500L
            ),
            new CompositionLawDemo.RawProduct(
                "  xy-9  ", 0L
            ),
            new CompositionLawDemo.RawProduct(
                "LongSku", 999L
            )
        );

        var left = CompositionLawDemo.groupedLeft();
        var right = CompositionLawDemo.groupedRight();

        for (var input : samples) {
            assertEquals(
                left.apply(input),
                right.apply(input)
            );
        }
    }

    @Test
    void bothIdentitySidesPreserveBehavior() {
        var input = new CompositionLawDemo.RawProduct(
            "  ab-12  ", 1_500L
        );

        assertEquals(
            CompositionLawDemo.groupedLeft()
                .apply(input),
            CompositionLawDemo.withIdentity()
                .apply(input)
        );
    }

    @Test
    void handCheckedOracleMatchesImplementation() {
        var input = new CompositionLawDemo.RawProduct(
            "  ab-12  ", 1_500L
        );

        assertEquals(
            "SKU=AB12;LENGTH=4;CENTS=1500",
            CompositionLawDemo.groupedLeft()
                .apply(input)
        );
    }
}
```

### 40.1. Why Do Tests Also Need a Hand-Computed Expected Value?

If both `groupedLeft` and `groupedRight` share a bug in `normalize`, a test comparing the two versions can still pass. An independent expected oracle catches that shared bug.

### 40.2. Avoid Testing `Function` Instance Identity

Do not assert `assertSame(groupedLeft(), groupedRight())`. Two calls may produce distinct lambda objects even with identical behavior. **The law concerns execution results, not equality of callback instances.**

## 41. JUnit 5: Testing an Empty Pipeline and the Partition Law

Add tests:

```java
@Test
void emptyPipelineIsIdentity() {
    var empty = CompositionLawDemo.chain(
        List.of()
    );

    assertEquals("A", empty.apply("A"));
    assertEquals("", empty.apply(""));
}

@Test
void splittingStagesDoesNotChangeResult() {
    List<Function<String, String>> stages = List.of(
        String::strip,
        s -> s.toUpperCase(Locale.ROOT),
        s -> s.replace("-", ""),
        s -> "SKU:" + s
    );

    var full = CompositionLawDemo.chain(stages);

    for (int split = 0; split <= stages.size();
         split++) {

        var left = CompositionLawDemo.chain(
            stages.subList(0, split)
        );

        var right = CompositionLawDemo.chain(
            stages.subList(split, stages.size())
        );

        var combined = left.andThen(right);

        assertEquals(
            full.apply("  ab-12  "),
            combined.apply("  ab-12  ")
        );
    }
}
```

Required imports for this snippet if placed in a separate test class:

```java
import java.util.List;
import java.util.Locale;
import java.util.function.Function;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
```

### 41.1. Testing Split Positions 0 and n

- `split = 0`: empty left → identity, right is the whole pipeline.
- `split = n`: left is the whole pipeline, empty right → identity.

These two cases are **especially important** for testing identity on both sides.

### 41.2. Testing Middle Split Positions

With `split = 1,2,3`, the test checks associativity when a pipeline is split into subgroups and recombined. That is a **metamorphic test** for the builder.

## 42. Property-Based Testing: Checking Laws Across Many Inputs

Fixed examples are a starting point. A property-based test can generate:

- Empty strings.
- Strings with leading/trailing whitespace.
- Unicode strings and varied whitespace characters.
- Strings with/without `-`.
- Already normalized strings.
- Very long strings.
- Empty, single, and multi-element stage lists.
- Various pipeline split positions.

Properties:

```text
identityBefore(x) = f(x)

identityAfter(x) = f(x)

groupLeft(x) = groupRight(x)

chain(steps).apply(x)
    =
chain(prefix).andThen(chain(suffix)).apply(x)
```

### 42.1. Choosing Generators That Do Not Ambiguously Break Domains

If a step only accepts non-empty product codes, the generator can:

- Generate **valid inputs** to check output laws.
- Generate **invalid inputs** to check exception/error contracts.
- Distinguish both outcome categories in the oracle.

Do not swallow exceptions for every input and declare the law passes; that can mask a failure path evaluated differently by each grouping.

### 42.2. Shrinking

When a 200-character counterexample is found, a property-based framework can shrink it down to the smallest failing string, such as `" - "`. A minimal counterexample helps pinpoint where laws break due to encoding, emptiness rules, or transformation order.

### 42.3. Many Random Tests Are Not a Mathematical Proof

Passing 10,000 random cases is good empirical evidence for the implementation, yet **does not replace** proving associativity from the definition of function composition.

## 43. A Law Reference Table Before Refactoring

| Intended transformation | Required law / contract |
| --- | --- |
| Regroup `(f→g)→h` into `f→(g→h)` | Associativity |
| Insert a step that does not alter input | Two-sided identity |
| Remove a step that is truly identity | Value identity and effect contract |
| Join stage list via `reduce` | Identity + associativity + order |
| Split pipeline into two groups | Partition law |
| Swap `f` and `g` | Pair-specific commutativity on stated domain |
| Run same pipeline on multiple inputs in parallel | Stateless callbacks, stable source, effect/order contract |
| Replace `map(f).map(g)` with `map(f.andThen(g))` | Functor composition + preconditions |
| Connect `A → Optional<B>` and `B → Optional<C>` | Kleisli/Monad laws, not plain `andThen` |
| Replace `String::strip` with identity | Valid only if every input is already stripped by contract |
| Change how intermediate results are materialized | Check laziness, exceptions, memory, and resources |

### 43.1. A Note on “Removing an Identity Step”

A step like `x -> x` returns the input unchanged yet can still cause observable side effects:

```java
x -> {
    metrics.increment();
    return x;
}
```

This step cannot be removed if metrics are required behavior. **Data identity** does not mean **identity across all effects**.

## 44. Common Mistakes When Learning Associativity and Identity

### 44.1. Confusing `compose` With `andThen`

`f.compose(g)` runs g first; `f.andThen(g)` runs f first. Verify order by substituting a concrete input into the expression.

### 44.2. Treating Associativity as Commutativity

Moving parentheses is not swapping functions. Doubling and adding 3 provide a simple counterexample.

### 44.3. Comparing Two Lambdas With `equals`

Java has no rule equating function instances across all inputs. Test outputs over the domain.

### 44.4. Thinking Identity Must Create a Copy

`Function.identity()` returns the same input object. Copying/snapshotting is a separate transformation.

### 44.5. Using a Constant Function as Identity

`x -> ""` is not the identity on String → String. It erases information.

### 44.6. Using `null` for an Empty Pipeline

If 0 steps means “keep unchanged”, use identity rather than pushing null checks onto callers.

### 44.7. Using `Function.identity()` for Kleisli Composition

Wrong types: the identity of `A → Optional<A>` is `Optional::of` (on non-null domains), not `A → A`.

### 44.8. Confusing Fold Syntax With Parallel Guarantees

`andThen` is associative in value yet **not commutative**. Do not discard stage ordering when constructing pipelines in parallel.

### 44.9. Using Mutable Functions While Expecting Math Laws to Stabilize Results

Closures holding Lists/AtomicIntegers or reading the clock can depend on external state. Document effects/timing explicitly.

### 44.10. Treating Composition as Eager Calculation

Building `f.andThen(g)` does not invoke f/g on any input. Only `apply` evaluates the callback chain.

### 44.11. Replacing `map(f).map(g)` With an Arbitrary Collector

Functor composition applies to `map` and context laws; it does not automatically validate arbitrary collecting, sorting, or early termination.

### 44.12. Casting Distinct Types Into `Function<Object,Object>`

Raw casts hide type-order mistakes and produce runtime `ClassCastException`. Keep generic typed pipelines whenever possible.

### 44.13. Forgetting Exception Policies

A parse function can throw. Turning failures into default `0` so the pipeline “finishes” changes error semantics rather than applying identity.

### 44.14. Treating Identity as “Zero CPU Cost”

Even an identity function inside a wrapper tree incurs call overhead depending on JVM/JIT. Identity is **semantic neutrality**, not a guarantee of zero performance cost.

### 44.15. Building Overly Long Nested Function Chains

Thousands of wrappers can strain the stack upon invocation. An iterative form can be easier to manage when stage counts are large, while testing equivalence.

### 44.16. Reordering Simply Because Both Share Type `T → T`

Same types do not mean two functions commute. `toUpperCase` and `replace`, or `discount` and `tax`, can produce different results depending on order.

## 45. When to Use `Function.identity()` in Real Applications?

Appropriate use cases:

- **Default mapper:** when no transformation rule applies, keep values unchanged.
- **Optional preprocessing stage:** feature flag disabled → identity.
- **Dynamic pipeline:** 0 steps → identity.
- **API composition:** needing to return the same `Function<T,T>` type across all branches.
- **Testing laws:** two-sided identity for builders/combinators.
- **Immutable state records:** no change → keep the existing object.
- **Selecting a default handler:** when the handler genuinely does nothing and has no mandatory effects.

### 45.1. When Not to Use It

- Inputs require mandatory validation that must not be bypassed with identity.
- A transformation has business side effects whose omission breaks the contract.
- Copying data is needed to prevent aliasing.
- Missing input requires a policy-driven fallback.
- A step can raise an error callers must be notified about.

Identity is a **tool for expressing a valid no-op**, not a way to dodge unwritten logic.

## 46. Procedure for Justifying a Refactor Using Laws

A concise procedure:

1. **Write the types** of each step, e.g., `A→B`, `B→C`, `C→D`.
2. **Trace execution order** on a hypothetical input.
3. **Specify the intended change:** regrouping, inserting identity, reordering, or changing evaluation timing?
4. **Select the applicable law:** associativity, identity, domain-specific commutativity, or Functor/Monad laws.
5. **Check the domain:** null, overflow, exceptions, mutable data, resources.
6. **Specify equivalence level:** outputs only, or also errors/effects/order?
7. **Compute expected output independently** for at least one input.
8. **Write law tests** across multiple inputs and split positions.
9. **Inspect effect boundaries** if the pipeline touches DB/logs/network.
10. **Measure performance if needed**, without turning value laws into performance conclusions.

```text
Typed stages
     │
     ▼
State intended change
     │
     ▼
Identify applicable law
     │
     ▼
Check preconditions & observations
     │
     ▼
Proof sketch + concrete counterexamples
     │
     ▼
JUnit / property tests
     │
     ▼
Refactor with evidence
```

### 46.1. Why Do Counterexamples Matter?

A change that actually **reverses order** can still pass on a lucky input. Using add 3 and double on 5 catches that immediately. Replacing a step with a default can pass on an empty string yet fail on non-empty data. Tests should pick inputs that distinguish competing hypotheses.

## 47. Practice Exercises: Associativity and Identity

### Exercise 1 — Proof by Expression

Given `f : A→B`, `g : B→C`, `h : C→D`. Write out both `((h∘g)∘f)(a)` and `(h∘(g∘f))(a)` completely. Conclude.

### Exercise 2 — Translating to Java

Rewrite `h∘g∘f` using `andThen` and `compose`. Do not reverse the order.

### Exercise 3 — Catching an Order-Reading Bug

Given `f(x)=x+3`, `g(x)=2x`. Compute `f.andThen(g)` and `g.andThen(f)` on 5. Why do the two values differ?

### Exercise 4 — Left Identity

With `Function<String,Integer> length`, write `length.andThen(Function.identity())` and check the output.

### Exercise 5 — Right Identity

With the same `length`, write `Function.<String>identity().andThen(length)`. Compare results on empty and non-empty strings.

### Exercise 6 — Generic Identity

Explain why `Function.<String>identity()` and `Function.<Integer>identity()` are two differently typed identities. Do not use raw types.

### Exercise 7 — Empty Pipeline

Write `chain` taking `List<Function<String,String>>`. Verify `chain(List.of()).apply("A")` equals `"A"`.

### Exercise 8 — Single-Step Pipeline

Given `steps=[String::strip]`, check `chain(steps).apply(" A ")`. Explain identity's role when there is only one step.

### Exercise 9 — Four-Step Pipeline

Compose `strip`, `uppercase`, `removeHyphen`, and `prefix`. Compute output by hand before running code.

### Exercise 10 — Partition Law

Split a 4-step list at every position 0..4. Verify `chain(all)` equals `chain(left).andThen(chain(right))` across multiple strings.

### Exercise 11 — Endo Monoid

Demonstrate closure, associativity, and identity for `String→String` functions. Explain why a same-type List can be folded.

### Exercise 12 — Heterogeneous Functions

Given `String→Integer→Boolean→String`. Write a valid pipeline without using raw Function.

### Exercise 13 — Optional

Write `parseMaybe : String→Optional<Integer>` and `halfIfEven : Integer→Optional<Integer>`. Combine via `flatMap`, explaining why plain `andThen` does not type-check.

### Exercise 14 — Kleisli Identity

Write `x -> Optional.of(x)` for non-null String and explain how it differs from `Function.identity()`.

### Exercise 15 — Functor Identity

Use `Optional.of("Java")` and `Optional.empty()` to verify `map(identity)` preserves result structure.

### Exercise 16 — Functional Update

Create `Function<Counter,Counter>` increment by 1 and double. Test two groupings of three steps and the zero-step case with identity.

### Exercise 17 — Laws With Exceptions

Use `Integer.parseInt` and `Function.identity` on input `"abc"`. Record the contracted exception and explain why identity does not rescue parse errors.

### Exercise 18 — Observable Effects

Create `x -> { counter.incrementAndGet(); return x; }`. Show it is identity in value yet not identity in trace; do not place it in a core assumed pure.

### Exercise 19 — Performance

Build a pipeline of 10,000 small steps. Compare applying a nested Function tree against a Function iterating a stage list with a loop. Note stack/allocation risks; do not conclude before measuring.

### Exercise 20 — Writing a Refactoring Report

Take a real pipeline and document types, execution order, intended change, applicable law, preconditions, counterexample inputs, tests, and results. Distinguish output-preserving refactors from intentional behavior changes.

## 48. Self-Assessment Questions

1. What is function composition?
2. In what order is `(g∘f)(x)` evaluated?
3. When is `g∘f` type-valid?
4. How is the associativity law of composition stated precisely?
5. Why do both sides of the associativity law return `h(g(f(x)))`?
6. How does associativity differ from commutativity?
7. Is composition commutative? Give a counterexample.
8. Which function does `f.andThen(g)` execute first?
9. Which function does `f.compose(g)` execute first?
10. Which `compose` expression is equivalent to `f.andThen(g).andThen(h)`?
11. What type and return value does the identity function `id_A` have?
12. Which type's identity does the left identity law of `f : A→B` require?
13. Which type's identity does the right identity law require?
14. Why does identity return the same object reference rather than deep-copying?
15. Must `Function.identity()` guarantee returning the same function instance every time?
16. Why can't two functions be compared with `equals` to prove a law?
17. What is extensional equality?
18. Why is testing 10 inputs not a proof for all inputs?
19. What are the three properties of a monoid?
20. What does endomorphism on T mean?
21. Why are `T→T` functions closed under composition?
22. Why can't a List of heterogeneous functions be reduced using one uniform `andThen`?
23. How does identity help handle an empty stage List?
24. Why is a function returning constant `""` not an identity on String?
25. Can `List.copyOf` freeze closures holding mutable objects?
26. What does `List.copyOf` protect and what does it not protect?
27. What form does the pipeline partition law take?
28. Why do splits at 0 and n test two-sided identity?
29. Why is `andThen` associative yet non-commutative?
30. Can parallel reduction build a pipeline while dropping encounter order?
31. Does parallelizing function construction make each stage run concurrently on the same input?
32. Which law does `Optional.map(identity)` illustrate?
33. Why is `Function.identity()` not a Kleisli identity?
34. Which method does Optional Kleisli composition use?
35. How does a Result function typically handle continuations upon Err?
36. Why can fallback `0` lose parse-error information?
37. When functions throw exceptions, which equivalence levels must be examined?
38. With side effects, is proving output equality sufficient?
39. Is “a function returning x unchanged while logging” a complete identity?
40. Why does `Function.identity` not guarantee zero runtime cost?
41. Why can grouping affect stack traces or wrapper allocations?
42. What is the relationship between function composition and lazy evaluation?
43. What risk can a pipeline of 10,000 wrappers face?
44. Why shouldn't `filter` and `map` be swapped arbitrarily when parsing is involved?
45. How does idempotence differ from identity?
46. Can a non-invertible function still be composed?
47. What conditions are required before sharing a Function across threads?
48. Why shouldn't identity be used to skip mandatory validation?
49. Why is an independent expected oracle needed alongside tests comparing two groupings?
50. When refactoring, what is the final question to preserve pipeline meaning?

## 49. Checklist for Using Associativity and Identity in Design

| Question | What to verify |
| --- | --- |
| Do steps match in types? | Previous output suits next input |
| Is execution order clear? | `andThen`: left→right; `compose`: before→after |
| Only regrouping or also reordering? | Associativity does not allow permutation |
| Are functions pure and total on domain? | Null, overflow, mutable state |
| Are any effects required to be preserved? | Log/audit/DB, invocation count and order |
| Are snapshots needed? | Closure captures and lifetimes |
| Is the right identity used? | `id_T(x)=x`, not a default value |
| Is an empty pipeline valid? | If so, return identity |
| Does the stage list have encounter order? | Do not let unordered execution scramble order |
| Should the builder handle heterogeneous stages? | Preserve types at each leg |
| Are two-sided law tests present? | Left/right identity, associativity |
| Are partition tests present? | Split at every index including 0/n |
| Is there an independent oracle? | Do not just compare two buggy versions |
| Are there stack/memory risks? | Wrapper depth, closure retention |
| Is typed error handling needed? | Optional/Result/Kleisli |
| Is parallelization needed? | Distinguish across-inputs vs. within-pipeline |

## 50. Summary: Two Small Laws, Great Composability

**Associativity** states:

```text
(h ∘ g) ∘ f = h ∘ (g ∘ f)
```

We are allowed to **change how a function chain is grouped** while keeping execution order f → g → h. The law does not say g and f can swap places, does not promise two wrappers have the same object identity, and does not replace checking effects and exceptions in real programs.

The **identity function** on a type A:

```text
id_A(a) = a

id_B ∘ f = f = f ∘ id_A
```

is a neutral transformation. It is especially useful when folding a potentially empty list of transformation steps: **zero steps means keeping the value unchanged**, not returning null or failing.

```text
List of stages
      │
      ▼
fold/reduce with identity + composition
      │
      ▼
One reusable Function
      │
      ▼
Apply to inputs, test results
```

With Java 17:

- `f.andThen(g)` runs f then g.
- `f.compose(g)` runs g then f.
- `Function.identity()` preserves values under composition.
- `List<Function<T,T>>` with `reduce(Function.identity(), Function::andThen)` builds multi-step pipelines in order.
- `Optional.map` and `flatMap` follow related laws, yet **context identity** is not always plain `Function.identity()`.
- When adding I/O, mutable state, exceptions, or concurrency, explicitly state the **equivalence level** being protected.

**Design takeaway:** use associativity to regroup without reordering; use identity to represent no-transformation cases; and treat these laws as reasoning tools paired with tests rather than a license to alter arbitrary pipeline details.
