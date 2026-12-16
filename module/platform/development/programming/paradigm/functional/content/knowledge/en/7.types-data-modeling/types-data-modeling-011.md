# Type Classes as Type-Indexed Behavior Descriptions and Representation Choices

In a sales system, we may need to **compare products by SKU**, **compare all product fields**, **display products to customers**, **display short codes for reports**, **add monetary amounts**, or **sort by price**. All of these operations relate to a *data type*, yet they do not necessarily have to be methods living inside that data type itself.

In languages that support **type classes**, we describe a **set of behaviors indexed by type** and then declare which types provide those behaviors. A generic function asks for the capability it needs, such as "comparable for equality" or "combinable with an identity element", instead of having to know every concrete type itself.

A classic example is the `Eq` type class in Haskell: it describes equality comparison behavior for a type `a`. `Monoid` describes how to combine values of the same type together with an identity value. `Functor` describes how to transform values **inside a structure/context**, preserving the shape of the structure according to specific laws.

In Java 17, **there is no native type class mechanism like Haskell's**. However, we can learn and apply many of its ideas using **behavior-describing interfaces**, objects implementing those behaviors (*dictionaries/witnesses*), generic methods, and immutable value types. We must distinguish this simulation from a true type class system: Java will not automatically resolve "the instance matching a type" using Haskell's mechanism.

This lesson belongs to the **Types and Data Modeling** chapter in the **`FUNCTIONAL_PROGRAMMING`** module. It connects *pure function* thinking, immutable data, higher-order functions, and composition with **ad-hoc polymorphism**, the algebraic laws of Functor/Monad, and the trade-offs involved in designing reusable APIs.

**Guiding question:** When a behavior depends on a data type, where should that behavior live, which representation should we choose, and how do we ensure users understand its laws accurately?

## 1. Learning Objectives

After this lesson, you will be able to:

- Define a **type class** as a description of capabilities/behaviors indexed by type, distinguishing **type class**, **instance**, **data type**, and **generic method**.
- Explain how **ad-hoc polymorphism** differs from *parametric* polymorphism and *subtype polymorphism*.
- Read simple definitions of `Eq`, `Show`, `Semigroup`, `Monoid`, and `Functor` in illustrative Haskell syntax.
- Understand how an **instance** supplies a concrete implementation for a type class and type combination, as well as the role of **dictionary passing** as a conceptual model.
- State and apply the laws of `Eq`, `Ord`/comparator, `Semigroup`, `Monoid`, and `Functor`.
- Distinguish **lawful behavior** from an arbitrary interface containing methods; understand that the compiler does not automatically prove algebraic laws.
- Use `newtype` or wrapper types to distinguish **multiple ways to combine the same underlying type**, such as integer addition and multiplication.
- Implement **type-class-like** representations in Java 17 using `Eq<T>`, `Show<T>`, `Monoid<T>`, `Comparator<T>`, and explicit behavior passing.
- Recognize the limits of `java.util.function.Function`, OOP interfaces, and Java generics when simulating **higher-kinded type classes** such as `Functor`.
- Compare choosing a **type class**, methods on records/classes, OOP interfaces, strategies, overloading, and branching on sealed ADTs.
- Identify risks of **instance coherence**, **overlapping instances**, **orphan instances**, `equals/hashCode` semantics, and comparators inconsistent with equals.
- Write **law-based tests** and domain behavior tests, distinguishing mathematical laws from operational outcomes when callbacks have side effects.
- Evaluate readability cost, API clarity, extensibility, instance selection, and performance.

## 2. The Design Problem: One Type, Many Capabilities

Suppose a system has the type:

```java
record Product(
        String sku,
        String displayName,
        long priceVnd
) {}
```

We want to work with `Product` in several ways:

| Capability | Question | Example |
| --- | --- | --- |
| Equality comparison | When are two Products considered the same? | By SKU or by all fields? |
| Display | How should a Product be turned into a string? | Short string on menu, full string on invoice |
| Sorting | Which Product comes first? | By price, by SKU, by name |
| Combining | How should computed results be combined? | Summing revenue, concatenating lists |
| Transforming in context | Can a function be applied to a wrapped value? | `List.map`, `Optional.map`, `Result.map` |

One approach is to place all of them directly on `Product`:

```java
product.sameSku(other)
product.sameAllFields(other)
product.showForCustomer()
product.showForAudit()
product.compareByPrice(other)
product.compareBySku(other)
```

This is only an illustrative list of methods, not the default API of a Java record.

Another approach is to describe **independent capabilities**:

```text
Eq<Product>         -- equality rule
Show<Product>       -- display rule
Comparator<Product> -- ordering rule
```

A generic function only needs to accept the capability it uses. For example, `distinctBy` does not need to know how many fields `Product` has; it only needs an equality check with an appropriate contract.

### 2.1. Not Every Capability Belongs Uniquely to a Single Type

Summing `BigInteger` values can also use **multiple combining rules**:

- Addition has the identity value `0`.
- Multiplication has the identity value `1`.

It is the same `BigInteger` data type, yet there are **two different Monoids**. If an API merely says "get the Monoid of BigInteger" without clarifying the instance, users may not know whether to add or multiply.

This motivates **representation choices**: should an instance be selected by type or by a **named wrapper** like `Sum<BigInteger>`/`Product<BigInteger>`, by context, or via an explicit parameter?

## 3. A Type Class Is Not "One Class With Many Types"

In Haskell, a *type class* is a set of **operations/contracts that a type can support**. A simplified example:

```haskell
class Eq a where
  (==) :: a -> a -> Bool
  (/=) :: a -> a -> Bool

  x /= y = not (x == y)
```

This definition states:

- For a type `a` that has an `Eq a` instance, we have a way to compare two values of that type.
- The contract may provide **defaults** for some operations.
- An `instance` must supply the remaining methods according to the contract.

Illustrative example:

```haskell
newtype Sku = Sku String

instance Eq Sku where
  (Sku left) == (Sku right) = left == right
```

This is a self-contained Haskell example illustrating the idea of an instance, assuming `String` has `Eq`.

**`Eq` is the type class; `Sku` is the type; `Eq Sku` is the instance.** They are not the same thing.

### 3.1. What Does "A Has Eq" Mean?

A generic function:

```haskell
contains :: Eq a => a -> [a] -> Bool
contains x = any (== x)
```

`Eq a =>` is a **type constraint**: to call `contains` on type `a`, there must be an equality comparison available for `a`.

The `contains` function **does not know** whether the caller passes `Int`, `Sku`, or any domain type. It relies on the `Eq` behavior provided through the language's instance resolution mechanism.

### 3.2. What Does the Compiler Do in the Dictionary Passing Model?

You can picture an instance as a **dictionary** holding operations:

```text
EqDict<A>:
    equals(A, A) -> Bool
    notEquals(A, A) -> Bool
```

When a function requires `Eq a`, the compiler can **pass the appropriate dictionary into the call** in a semantically equivalent way. This is an **explanatory model**, not a guarantee of identical bytecode or runtime representation across every compiler.

```text
type class constraint:
    contains(value, list) requires Eq A

dictionary-passing intuition:
    contains(value, list, eqDictionary)
```

This perspective makes it clear why a Java interface paired with an `Eq<T>` parameter can simulate **part of type class thinking**, even though Java lacks automatic instance resolution.

## 4. Three Kinds of Polymorphism to Distinguish

| Kind | Idea | Example |
| --- | --- | --- |
| **Parametric polymorphism** | Algorithm does not need to know details of type `T` | `List<T>`, `identity<T>(T value)` |
| **Subtype polymorphism** | Objects implementing an interface/base class are called via a common type | `Shape.area()`, `Runnable.run()` |
| **Ad-hoc polymorphism** | Different concrete behaviors exist depending on type or instance | `Eq Int`, `Eq Sku`, overloaded operators |

### 4.1. Parametric: Requires No Extra Behavior

```java
static <T> T identity(T value) {
    return value;
}
```

The function does not need to know how to compare, print, or add `T`. It simply returns the value.

### 4.2. Subtype: Behavior Attached to the Object

```java
interface Printable {
    String print();
}

record Invoice(String id) implements Printable {
    @Override
    public String print() {
        return "Invoice " + id;
    }
}
```

To use `Printable`, `Invoice` must implement that interface (or use an adapter). Dispatch is polymorphic on the object.

### 4.3. Ad-hoc: Behavior Selected per Type/Instance

In dictionary-style Java:

```java
@FunctionalInterface
interface Show<T> {
    String show(T value);
}
```

We can create a `Show<Invoice>` without **modifying the definition of `Invoice`**:

```java
Show<Invoice> compact =
        invoice -> invoice.id();

Show<Invoice> verbose =
        invoice -> "Invoice #" + invoice.id();
```

These two values are **two explicit display strategies** for the same type. In Haskell, having multiple instances of the same type class on the same underlying type raises **coherence** concerns and is usually resolved via distinct **wrappers/newtypes**.

## 5. Type Class, Instance, and Laws Are Three Separate Layers

A complete model usually requires:

1. **Type class** states which operations exist.
2. **Instance** states how those operations work for a concrete type.
3. **Laws** state what relationships those operations must satisfy.

Example with Monoid:

```text
Monoid<A>
    empty(): A
    combine(A, A): A
```

An instance can implement both methods completely and still **violate associativity or the identity law**. Compilers typically check only signatures and do not automatically prove mathematical laws.

### 5.1. An Interface Is Not Equivalent to a Valid Algebraic Structure

An implementation:

```java
Monoid<Integer> bad =
        new Monoid<>() {
            public Integer empty() {
                return 0;
            }

            public Integer combine(
                    Integer left,
                    Integer right
            ) {
                return left - right;
            }
        };
```

has all required methods, yet subtraction does not form a Monoid:

```text
(10 - 3) - 2 = 5

10 - (3 - 2) = 9
```

Associativity fails. The value `0` is also not a two-sided identity for subtraction, because `0 - x` differs from `x` whenever `x != 0`.

This is why learning **algebraic laws** matters more than memorizing interface names.

## 6. `Eq`: Types That Can Be Compared for Equality

The `Eq<A>` contract explains when two `A` values are considered equivalent in **a specific context**.

A standard equality relation requires these laws:

1. **Reflexivity**: `eq(a,a)` is true.
2. **Symmetry**: `eq(a,b) = eq(b,a)`.
3. **Transitivity**: if `eq(a,b)` and `eq(b,c)` then `eq(a,c)`.

These are the laws for an **equivalence relation** over the defined domain of values. If you use an "approximately equal" comparison that is not transitive, deduplication algorithms can produce semantically unstable results.

### 6.1. Two Meanings of Equality for Product

Suppose:

```text
old:
    sku = BOOK
    name = Book
    price = 100000

new:
    sku = BOOK
    name = Book, edition 2
    price = 120000
```

By **SKU**:

```text
eqBySku(old, new) = true
```

By **whole value**:

```text
eqByWholeValue(old, new) = false
```

Both can be valid if the goals differ:

- To know whether it is **the same product catalog item**: SKU.
- To know whether **the record contents are identical**: compare all fields.

**Never call one relation "more correct" without stating the goal.** However, when using `HashSet` or `HashMap`, Java relies on the object's own `equals/hashCode`, and does not automatically use an `Eq<Product>` you pass elsewhere.

### 6.2. Contextual Equality Differs from Java Object.equals

The `Product.equals` generated by `record` compares components according to the record contract. A custom `Eq<Product>`:

```java
Eq<Product> bySku =
        (a, b) -> a.sku().equals(b.sku());
```

**does not change** `HashSet<Product>` behavior.

If the system genuinely wants a collection keyed by SKU, a more suitable structure may be:

```java
Map<Sku, Product> productsBySku;
```

It expresses identity directly via a domain key instead of relying on random helpers picking the right `Eq` strategy.

## 7. `Ord` and `Comparator`: An Ordering Relation

Haskell `Ord` provides ordering comparison behavior for supporting types. In Java, `Comparator<T>` is very close in intent: **passing an ordering rule** into sorting algorithms.

```java
Comparator<Product> byPrice =
        Comparator.comparing(Product::priceVnd);

Comparator<Product> bySku =
        Comparator.comparing(p -> p.sku().value());
```

A sorting call:

```java
List<Product> sorted =
        source.stream()
                .sorted(byPrice.thenComparing(bySku))
                .toList();
```

does not need to hard-code every sorting criterion. It only accepts **a comparison capability**.

### 7.1. Comparator Laws Must Be Respected

Under Java's contract, a comparator must maintain sign consistency, transitivity, and compatible results when two elements compare equal to 0. For example:

- `compare(a,b)` and `compare(b,a)` must have opposite signs.
- If `a > b` and `b > c` then `a > c`.
- When `compare(a,b) == 0`, comparing `a` and `b` against any other `z` must yield results of the same sign.

**Do not** write comparators using subtraction that can overflow:

```java
// Wrong if subtraction overflows int range:
Comparator<Integer> unsafe =
        (a, b) -> a - b;
```

Instead use:

```java
Comparator<Integer> safe =
        Integer::compare;
```

### 7.2. A Comparator May Be Inconsistent With equals

Two `Product`s with the same SKU and price but different names can have:

```text
productA.equals(productB) = false

byPriceThenSku.compare(productA, productB) = 0
```

`Stream.sorted` can still use that comparator to sort. However, `TreeSet` uses the comparator to determine whether elements are considered duplicates; it may **keep only one** of the two products.

Therefore, **"ordering for presentation"** and **"identity ordering in a sorted set"** are two separate concerns that require separate thought.

## 8. `Show`: Representing Values as Strings

The idea:

```haskell
class Show a where
  show :: a -> String
```

An instance `Show a` tells us how a value of type `a` can be turned into a string.

In Java, we can use:

```java
@FunctionalInterface
interface Show<T> {
    String show(T value);
}
```

Example:

```java
Show<Product> forCustomer =
        p -> p.displayName() + " - "
                + p.priceVnd() + " VND";

Show<Product> compact =
        p -> p.sku().value();
```

Two `Show<Product>` instances serve different purposes:

- One human-readable format for customers.
- One code-only format for display in tables.

**Do not assume `toString()` or `Show` can serve as a durable storage format, legal audit data, or safe wire message.** When output requires a schema, versioning, sensitive-data protection, and machine-readable compatibility, use a dedicated serializer.

### 8.1. There Is No Universal Law That "Show Then Parse Round-Trips"

A `Show<T>` can produce a readable string that **lacks enough information to recover `T` exactly**. If round-tripping is needed, declare a separate codec contract:

```text
encode: T → Bytes
decode: Bytes → Result<T,DecodeError>
```

and test the round-trip law over the defined domain. Do not treat it as an inherent law of every `Show`.

## 9. `Semigroup`: Combinable Values

A `Semigroup<A>` has a combining operation:

\[
\diamond:A\times A\rightarrow A
\]

and must **be associative**:

\[
(a\diamond b)\diamond c
=
a\diamond(b\diamond c)
\]

In modern Haskell, the idea is:

```haskell
class Semigroup a where
  (<>) :: a -> a -> a
```

Examples of combinable structures:

- Strings with concatenation.
- Lists with concatenation.
- Integers with addition.
- Integers with multiplication.
- Sets with union.

These are all **distinct instances of well-defined operations**, not "everything can be added".

### 9.1. Associativity Does Not Mean Commutativity

For strings:

```text
("A" ++ "B") ++ "C" = "ABC"

"A" ++ ("B" ++ "C") = "ABC"
```

so string concatenation is associative.

However:

```text
"A" ++ "B" = "AB"

"B" ++ "A" = "BA"
```

so string concatenation is **not commutative**. When a parallel reduction algorithm changes grouping, associativity is required; if it changes **element order**, you must also verify whether the operation is commutative or whether encounter order is preserved.

### 9.2. An Arbitrary `combine` Function Is Not Automatically a Semigroup

Subtraction, division, taking the last element via mutable state, or an addition with side effects can violate algebraic laws or purity contracts. Merely having signature `A×A→A` is not enough.

## 10. `Monoid`: Semigroup Plus an Identity Element

A `Monoid<A>` consists of:

- An associative combining operation `combine(a,b)`.
- An `empty` value that is a **two-sided identity**.

The laws:

\[
combine(combine(a,b),c)
=
combine(a,combine(b,c))
\]

\[
combine(empty,a)=a
\]

\[
combine(a,empty)=a
\]

In modern Haskell, `Monoid` extends `Semigroup`:

```haskell
class Semigroup a => Monoid a where
  mempty :: a
```

### 10.1. Table of Common Monoids

| Type and combining operation | `empty` | Notes |
| --- | --- | --- |
| Arbitrary-precision integers + addition | `0` | Use `Integer`/`BigInteger` to avoid fixed-width overflow |
| Arbitrary-precision integers + multiplication | `1` | A different instance on the same underlying type |
| Strings + concatenation | `""` | Concatenation order matters |
| Lists + concatenation | Empty list | Elements may need immutability if shared |
| Sets + union | Empty set | Union is associative and commutative |
| Booleans + AND | `true` | `true && x = x` |
| Booleans + OR | `false` | `false || x = x` |

Key point to remember: **a single type can support multiple different Monoids**. "The Monoid of `Boolean`" remains ambiguous without specifying AND or OR.

### 10.2. Bounded Arithmetic Must Be Examined Carefully

With `long`:

```java
Math.addExact(a, b)
```

can throw `ArithmeticException` on overflow. Such addition is a **partial operation** over `long` if error-free execution is required, not a total Monoid over all pairs of `long`.

If you use unchecked `a + b`, Java computes two's-complement arithmetic modulo \(2^{64}\) at the bit level; that may form another mathematical structure, but **it is not appropriate semantics for computing money**.

In the Monoid examples, we use `BigInteger` so addition and multiplication laws can be stated and tested cleanly on integers without hitting fixed-bit integer overflow.

## 11. Multiple Monoids on the Same Type: `Sum` and `Product`

In Haskell, named wrappers are commonly used to express **combining intent**:

```haskell
import Data.Monoid (Sum(..), Product(..))

getSum (Sum (2 :: Integer) <> Sum 3)
-- 5

getProduct (Product (2 :: Integer) <> Product 3)
-- 6
```

Why use wrappers?

- `Sum Integer` and `Product Integer` are **two distinct types**.
- Each type has **one clear Monoid choice** under ordinary instance resolution.
- Callers do not have to guess "if there are two Monoid instances for Integer, which one gets chosen".

### 11.1. Newtype Carries Meaning, Not Just Another Layer of Wrapping

A wrapper can:

- Choose the combining behavior.
- Add domain naming.
- Prevent passing values that share the same underlying representation but have different meanings.
- Allow declaring a new instance without changing the instance of the underlying type.

In financial systems, wrappers like `SubtotalVnd`, `DiscountVnd`, and `PayableVnd` can also protect **units and calculation stage**, not just solve instance ambiguity.

### 11.2. Do Not Create Wrappers Unconditionally

If a method performs a single straightforward addition, `BigInteger.add` directly may be clearer than introducing `SumMoneyVnd`, a monoid instance, factories, and multiple unwrapping methods.

Wrappers/type classes earn their keep when they help **a large codebase reuse a meaningful law**, or prevent real data mix-up bugs. The number of type classes is not a metric for functional programming quality.

## 12. `Functor`: Transforming Behavior Inside a Structure

Another important type class is `Functor`. Conceptually:

```haskell
class Functor f where
  fmap :: (a -> b) -> f a -> f b
```

Unlike `Eq a` or `Show a`, the parameter `f` of `Functor` is a **type constructor** taking one type parameter:

```text
Maybe   :: Type → Type
List    :: Type → Type
Either e :: Type → Type
```

Examples:

```haskell
fmap (+1) (Just 4)
-- Just 5

fmap length ["BOOK", "PEN"]
-- [4, 3]
```

### 12.1. `Functor` Is Not Merely "A Class With a map Method"

A type having a `map` method does not guarantee it satisfies the Functor laws. To behave as a valid Functor, it needs at least:

**Identity law:**

\[
fmap(id)=id
\]

**Composition law:**

\[
fmap(g\circ f)=fmap(g)\circ fmap(f)
\]

Within every context, mapping identity must preserve the result, and mapping a composed function must equal mapping the two functions sequentially **in the right order**.

### 12.2. Example With Optional

```java
Optional<Integer> input =
        Optional.of(4);

Optional<Integer> mapped =
        input.map(x -> x + 1);

// Optional[5]
```

This operation is very close to `fmap` over a present/absent context. However, **Java's `Optional.map` has its own `null` rule**: a mapper returning null produces `Optional.empty()`.

Therefore, when using laws for refactoring, you must have the precondition that callbacks do not return null outside the contract and that observable semantics remain valid. Do not mechanically fuse `map` calls with arbitrary Java functions.

### 12.3. Why Is Expressing a General Functor Harder in Java 17?

Java generics express `List<T>` and `Optional<T>`, yet **do not directly support higher-kinded type parameters** of the form `F<_>` as Haskell expresses in `Functor f`.

Consequently:

- You can write a specific mapper for `List<T>`.
- You can write a specific mapper for `Optional<T>`.
- You can simulate higher-kinded types using *encoding/witnesses* at the cost of extra types and boilerplate.
- However, **there is no natural, general `Functor<F>` like Haskell's** in plain Java 17 generics.

Choose an HKT encoding framework only if the system genuinely needs that abstraction. Do not add layers of witness classes to a project that only needs a single `stream().map(...)`.

## 13. How Type Classes Help Reason About Monads

`Monad` adds a way to **chain computations returning values inside a context**:

```text
pure   : A → M<A>

flatMap: M<A> × (A → M<B>) → M<B>
```

When the context is `Result`, `flatMap` can chain **success/failure** steps without repeating error checks at every step.

When the context is `Optional`, `flatMap` chains steps that **may or may not have a value**.

When the context is `CompletableFuture`, `thenCompose` chains steps returning **asynchronous** results, though errors, cancellation, and executors must still be accounted for.

**Having a `flatMap` method does not automatically prove a type is a lawful Monad.** You must inspect identity/associativity laws, null semantics, evaluation timing, and effects.

In modern Haskell, `Monad` relates to other type classes such as `Applicative` and `Functor`. Learners should understand **the hierarchy of behaviors and laws**, rather than equating "Monad = code written with lots of lambdas".

## 14. An Example of Explicit Dictionary Passing in Java

We can write:

```java
@FunctionalInterface
interface Eq<T> {
    boolean equivalent(T left, T right);
}
```

A generic function:

```java
static <T> boolean containsBy(
        List<? extends T> values,
        T target,
        Eq<? super T> equality
) {
    for (T value : values) {
        if (equality.equivalent(value, target)) {
            return true;
        }
    }
    return false;
}
```

Usage:

```java
Eq<Product> bySku =
        (left, right) ->
                left.sku().equals(right.sku());

boolean found =
        containsBy(products, target, bySku);
```

**The `containsBy` method does not know `Product`'s comparison logic.** It receives the `Eq<Product>` dictionary as a value parameter.

### 14.1. Why Is This Still Not a Native Type Class?

In Java:

```java
containsBy(products, target, bySku);
```

the caller must **pass `bySku` explicitly**. The compiler has no general mechanism to infer a "right" `Eq<Product>` from a constraint, unlike Haskell's type class model.

Passing dependencies through interfaces can still be a **good design choice** in Java. Just describe it accurately: it is an **instance/dictionary simulation, close to the Strategy Pattern and explicit dependency injection**, rather than claiming Java has a full type class system.

## 15. Java 17: Which Implementation Model Should You Choose?

There are at least five common options:

| Option | Where does behavior live? | Pros | Considerations |
| --- | --- | --- | --- |
| Method on record/class | Inside the type | Easy to find and call, invariants near data | Hard to add multiple independent semantics for the same operation |
| OOP interface | Types implement the interface | Standard polymorphism, JDK supported | Cannot modify definitions of arbitrary third-party types |
| Strategy/function parameter | Behavior is a passed value | Flexible, context-selectable, easy to test | Caller must pick the right strategy |
| Type-class-like dictionary | `Eq<T>`/`Monoid<T>` interface + generic HOF | Expresses general capabilities and laws | No native instance resolution or HKT |
| Pattern matching on sealed ADT | Function handles all domain branches | Clear closed set of variants, exhaustiveness | Adding a variant requires updating consumers |

**There is no fixed rule saying "type classes are always better than interfaces".** The goal is an **API with sound contracts and maintainability**, chosen based on the number of data types, kinds of behavior, and extension needs.

### 15.1. Choose an OOP Interface When Behavior Is Intrinsic to the Type

```java
interface Shape {
    double area();
}
```

If every `Shape` has an area and the model uses area consistently, a method on the interface can be completely natural.

### 15.2. Choose a Dictionary When Behavior Has Multiple Independent Variants

```text
Product + EqBySku
Product + EqByValue

Product + ShowCompact
Product + ShowFull
```

These interpretations depend on **the caller's goal**, not necessarily one singular intrinsic nature of `Product`. Using dictionaries makes that choice explicit.

### 15.3. Choose a Sealed ADT When a Set of States Is Domain Structure

Example:

```java
sealed interface PaymentStatus
        permits Pending, Paid, Rejected {}

record Pending() implements PaymentStatus {}
record Paid(String transactionId)
        implements PaymentStatus {}
record Rejected(String reason)
        implements PaymentStatus {}
```

If the goal is to **distinguish possible states**, an ADT is better suited than creating `Eq<PaymentStatus>` or `Show<PaymentStatus>` to replace control flow. Type classes and ADTs solve **two orthogonal axes**: general capabilities versus selecting value branches.

## 16. Complete Java 17 Program: Eq, Show, Monoid, and Comparator

We will build a library-free example with these components:

- `Sku` normalizes to uppercase and trims surrounding whitespace, acting as an **immutable value type**.
- `Product` holds a SKU, display name, and non-negative `BigInteger` price.
- `Eq<Product>` has two interpretations: **by SKU** and **by whole record**.
- `Show<Product>` has two formats: **compact** and **full customer view**.
- `Monoid<BigInteger>` has two explicit instances: **sum** and **product**.
- `Comparator<Product>` sorts by **price then SKU**.
- Algorithms `containsBy`, `distinctBy`, `renderAll`, and `fold` require only **the passed capability**.

**Semantics note:** `distinctBy` keeps the first element in each equivalence class. Because it compares linearly against already selected results, the algorithm is `O(n²)` in the worst case. This is a clean demo of `Eq` laws, **not the default choice for very large datasets**.

### 16.1. Standalone Source Code

Save as `TypeClassRepresentationDemo.java`, using Java 17:

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class TypeClassRepresentationDemo {

    private TypeClassRepresentationDemo() {}

    // ======================================================
    // 1. Type-indexed behavior contracts (dictionaries).
    // ======================================================

    @FunctionalInterface
    public interface Eq<T> {
        boolean equivalent(T left, T right);
    }

    @FunctionalInterface
    public interface Show<T> {
        String show(T value);
    }

    // Not a functional interface: has two abstract
    // operations, empty() and combine().
    public interface Monoid<T> {
        T empty();
        T combine(T left, T right);
    }

    // ======================================================
    // 2. Immutable domain data with invariants.
    // ======================================================

    public record Sku(String value) {
        public Sku {
            Objects.requireNonNull(value, "sku");
            value = value.strip().toUpperCase(Locale.ROOT);

            if (!value.matches("[A-Z][A-Z0-9_-]{0,15}")) {
                throw new IllegalArgumentException(
                        "Invalid SKU"
                );
            }
        }
    }

    public record Product(
            Sku sku,
            String displayName,
            BigInteger priceVnd
    ) {
        public Product {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(
                    displayName, "displayName"
            );
            Objects.requireNonNull(
                    priceVnd, "priceVnd"
            );

            if (displayName.isBlank()
                    || priceVnd.signum() < 0) {
                throw new IllegalArgumentException(
                        "Invalid product"
                );
            }
        }
    }

    // ======================================================
    // 3. Two Eq rules for the same Product type.
    // ======================================================

    public static final Eq<Product> EQ_BY_SKU =
            (left, right) ->
                    left.sku().equals(right.sku());

    public static final Eq<Product> EQ_BY_FULL_VALUE =
            Product::equals;

    // ======================================================
    // 4. Two Show rules for the same Product type.
    // ======================================================

    public static final Show<Product> SHOW_COMPACT =
            product -> product.sku().value();

    public static final Show<Product> SHOW_CUSTOMER =
            product ->
                    product.sku().value() + ": " +
                    product.displayName() + " (" +
                    product.priceVnd() + " VND)";

    // ======================================================
    // 5. Generic algorithms accepting dictionaries.
    // ======================================================

    public static <T> boolean containsBy(
            List<? extends T> values,
            T target,
            Eq<? super T> eq
    ) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(target, "target");
        Objects.requireNonNull(eq, "eq");

        for (T value : values) {
            Objects.requireNonNull(value, "value");
            if (eq.equivalent(value, target)) {
                return true;
            }
        }

        return false;
    }

    public static <T> List<T> distinctBy(
            List<T> values,
            Eq<? super T> eq
    ) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(eq, "eq");

        List<T> selected = new ArrayList<>();

        for (T value : values) {
            Objects.requireNonNull(value, "value");

            if (!containsBy(selected, value, eq)) {
                selected.add(value);
            }
        }

        return List.copyOf(selected);
    }

    public static <T> List<String> renderAll(
            List<T> values,
            Show<? super T> show
    ) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(show, "show");

        return values.stream()
                .map(value -> Objects.requireNonNull(
                        show.show(value),
                        "show returned null"
                ))
                .toList();
    }

    public static <T> T fold(
            List<T> values,
            Monoid<T> monoid
    ) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(monoid, "monoid");

        T accumulator = Objects.requireNonNull(
                monoid.empty(), "empty returned null"
        );

        for (T item : values) {
            Objects.requireNonNull(item, "item");

            accumulator = Objects.requireNonNull(
                    monoid.combine(accumulator, item),
                    "combine returned null"
            );
        }

        return accumulator;
    }

    // ======================================================
    // 6. Two Monoid instances on BigInteger.
    // ======================================================

    public static Monoid<BigInteger> integerSum() {
        return new Monoid<>() {

            @Override
            public BigInteger empty() {
                return BigInteger.ZERO;
            }

            @Override
            public BigInteger combine(
                    BigInteger left,
                    BigInteger right
            ) {
                return Objects.requireNonNull(left, "left")
                        .add(Objects.requireNonNull(
                                right, "right"
                        ));
            }
        };
    }

    public static Monoid<BigInteger> integerProduct() {
        return new Monoid<>() {

            @Override
            public BigInteger empty() {
                return BigInteger.ONE;
            }

            @Override
            public BigInteger combine(
                    BigInteger left,
                    BigInteger right
            ) {
                return Objects.requireNonNull(left, "left")
                        .multiply(Objects.requireNonNull(
                                right, "right"
                        ));
            }
        };
    }

    // ======================================================
    // 7. JDK Comparator as passed ordering behavior.
    // ======================================================

    public static Comparator<Product> priceThenSku() {
        return Comparator.comparing(Product::priceVnd)
                .thenComparing(p -> p.sku().value());
    }

    public static void main(String[] args) {
        Product oldBook = new Product(
                new Sku(" book "),
                "Book",
                BigInteger.valueOf(100_000L)
        );

        Product newBook = new Product(
                new Sku("BOOK"),
                "Book, edition 2",
                BigInteger.valueOf(120_000L)
        );

        Product pen = new Product(
                new Sku("PEN"),
                "Pen",
                BigInteger.valueOf(40_000L)
        );

        List<Product> products =
                List.of(oldBook, newBook, pen);

        List<Product> bySku =
                distinctBy(products, EQ_BY_SKU);

        List<Product> byWholeValue =
                distinctBy(products, EQ_BY_FULL_VALUE);

        System.out.println(bySku.size());
        // 2

        System.out.println(byWholeValue.size());
        // 3

        System.out.println(renderAll(
                products, SHOW_COMPACT
        ));
        // [BOOK, BOOK, PEN]

        System.out.println(renderAll(
                products, SHOW_CUSTOMER
        ));
        // [BOOK: Book (100000 VND),
        //  BOOK: Book, edition 2 (120000 VND),
        //  PEN: Pen (40000 VND)]

        List<Product> sorted = products.stream()
                .sorted(priceThenSku())
                .toList();

        System.out.println(
                renderAll(sorted, SHOW_COMPACT)
        );
        // [PEN, BOOK, BOOK]

        List<BigInteger> numbers = List.of(
                BigInteger.valueOf(2L),
                BigInteger.valueOf(3L),
                BigInteger.valueOf(4L)
        );

        System.out.println(fold(
                numbers, integerSum()
        ));
        // 9

        System.out.println(fold(
                numbers, integerProduct()
        ));
        // 24

        List<BigInteger> prices = products.stream()
                .map(Product::priceVnd)
                .toList();

        System.out.println(fold(
                prices, integerSum()
        ));
        // 260000

        // I/O only in main (application shell).
        // containsBy, distinctBy, renderAll, fold
        // compute using the passed dictionaries.
    }
}
```

### 16.2. Reading the Program Across Two Axes

A diagram:

```mermaid
flowchart TD
    P["Immutable List<Product>"] --> E["distinctBy + Eq<Product>"]
    P --> S["renderAll + Show<Product>"]
    P --> O["sorted + Comparator<Product>"]
    P --> C["map priceVnd"]
    C --> F["fold + Monoid<BigInteger>"]
    E -. "EQ_BY_SKU / EQ_BY_FULL_VALUE" .-> R["Equality semantics"]
    S -. "SHOW_COMPACT / SHOW_CUSTOMER" .-> V["Display semantics"]
    F -. "integerSum / integerProduct" .-> M["Combining semantics"]
```

**Data axis**: `Product`, `Sku`, `BigInteger`, `List`.

**Behavior axis**: `Eq`, `Show`, `Monoid`, `Comparator`.

Generic algorithms are written **once**. Callers pick **the behavior matching their intent**, without modifying `Product` every time a new display format or comparison is needed.

### 16.3. Why Does EQ_BY_SKU Not Change `Product.equals`?

`Product` is a record; `equals`/`hashCode` are derived from the components `sku`, `displayName`, and `priceVnd`. The two BOOK versions share the same SKU yet differ in name and price, so `oldBook.equals(newBook)` is false.

`EQ_BY_SKU` is only used **where that dictionary is passed**. It does not affect `HashSet<Product>`, `Map<Product,...>`, or other logic calling `Product.equals`.

### 16.4. Why Is `Monoid` an Interface With Two Abstract Methods?

A Monoid consists of **two mandatory capabilities**: `empty` and `combine`. Therefore, this interface **is not a functional interface** under Java's usual contract.

You could represent both components using a record holding a `Supplier<T>` and a `BinaryOperator<T>`, though then constructors must check for null and readers must clearly understand the operations. Choosing a named interface here makes the algebraic structure easier to see.

### 16.5. Using BigInteger Instead of long

`BigInteger` allows integer addition and multiplication without `long` overflow limits (within practical resource bounds), making Monoid laws easier to state accurately.

If product amounts are stored in `BigInteger`, we still have to guard **non-negative values**, price source ownership, currency units, and tax/promotion rules. Picking a numeric type does not automatically solve these business rules.

### 16.6. Purity Depends on the Dictionary

`fold` only traverses the list and calls `monoid.combine`. If the dictionary obeys the laws and has no side effects, `fold` is a value-based transformation.

However, one could pass a `Monoid<T>` whose callbacks log, read random numbers, or mutate global state. Java **does not enforce purity through interfaces alone**. When relying on algebraic laws for optimizations, you must uphold purity and immutability assumptions.

## 17. JUnit 5: Testing Behavior and Laws

When implementing a type-class-like dictionary, there are **two layers of testing**:

1. **Domain behavior tests:** Does `Eq<Product>` by SKU deduplicate according to intent? Does `Show<Product>` format properly?
2. **Law tests:** Is `Eq` reflexive/symmetric/transitive? Does `Monoid` satisfy identity and associativity? When laws break, generic algorithms relying on them can behave unexpectedly.

The following test suite uses JUnit Jupiter and assumes `TypeClassRepresentationDemo.java` is in the same package. Save as `TypeClassRepresentationDemoTest.java`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

import org.junit.jupiter.api.Test;

class TypeClassRepresentationDemoTest {

    private static TypeClassRepresentationDemo.Product product(
            String sku,
            String name,
            long priceVnd
    ) {
        return new TypeClassRepresentationDemo.Product(
                new TypeClassRepresentationDemo.Sku(sku),
                name,
                BigInteger.valueOf(priceVnd)
        );
    }

    @Test
    void skuIsNormalizedAsAnImmutableValue() {
        var first = new TypeClassRepresentationDemo.Sku(
                " book "
        );

        var second = new TypeClassRepresentationDemo.Sku(
                "BOOK"
        );

        assertEquals(first, second);
        assertEquals("BOOK", first.value());
    }

    @Test
    void invalidSkuCannotBeConstructed() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new TypeClassRepresentationDemo.Sku(
                        "BAD SKU"
                )
        );
    }

    @Test
    void twoProductVersionsCanBeEqualBySku() {
        var oldBook = product(
                "BOOK", "Book", 100_000L
        );
        var updatedBook = product(
                " book ", "Book, edition 2", 120_000L
        );

        assertTrue(
                TypeClassRepresentationDemo.EQ_BY_SKU
                        .equivalent(oldBook, updatedBook)
        );

        assertFalse(
                TypeClassRepresentationDemo.EQ_BY_FULL_VALUE
                        .equivalent(oldBook, updatedBook)
        );

        assertNotEquals(oldBook, updatedBook);
    }

    @Test
    void distinctBySkuKeepsTheFirstRepresentative() {
        var firstBook = product(
                "BOOK", "Book", 100_000L
        );
        var secondBook = product(
                "BOOK", "Book, edition 2", 120_000L
        );
        var pen = product(
                "PEN", "Pen", 40_000L
        );

        var selected = TypeClassRepresentationDemo.distinctBy(
                List.of(firstBook, secondBook, pen),
                TypeClassRepresentationDemo.EQ_BY_SKU
        );

        assertEquals(
                List.of(firstBook, pen),
                selected
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> selected.add(secondBook)
        );
    }

    @Test
    void fullRecordEqualityKeepsDifferentVersions() {
        var firstBook = product(
                "BOOK", "Book", 100_000L
        );
        var secondBook = product(
                "BOOK", "Book, edition 2", 120_000L
        );

        var selected = TypeClassRepresentationDemo.distinctBy(
                List.of(firstBook, secondBook),
                TypeClassRepresentationDemo.EQ_BY_FULL_VALUE
        );

        assertEquals(2, selected.size());
    }

    @Test
    void eqBySkuSatisfiesSampledEquivalenceLaws() {
        var a = product("BOOK", "Book", 10L);
        var b = product("book", "New Book", 20L);
        var c = product("BOOK", "Another Book", 30L);
        var d = product("PEN", "Pen", 5L);

        var values = List.of(a, b, c, d);
        var eq = TypeClassRepresentationDemo.EQ_BY_SKU;

        for (var x : values) {
            assertTrue(eq.equivalent(x, x));

            for (var y : values) {
                assertEquals(
                        eq.equivalent(x, y),
                        eq.equivalent(y, x)
                );

                for (var z : values) {
                    if (eq.equivalent(x, y)
                            && eq.equivalent(y, z)) {
                        assertTrue(eq.equivalent(x, z));
                    }
                }
            }
        }
    }

    @Test
    void showPoliciesDoNotChangeProductValue() {
        var book = product(
                "BOOK", "Book", 100_000L
        );

        var values = List.of(book);

        assertEquals(
                List.of("BOOK"),
                TypeClassRepresentationDemo.renderAll(
                        values,
                        TypeClassRepresentationDemo.SHOW_COMPACT
                )
        );

        assertEquals(
                List.of("BOOK: Book (100000 VND)"),
                TypeClassRepresentationDemo.renderAll(
                        values,
                        TypeClassRepresentationDemo.SHOW_CUSTOMER
                )
        );

        assertEquals("Book", book.displayName());
        assertEquals(
                BigInteger.valueOf(100_000L),
                book.priceVnd()
        );
    }

    @Test
    void sumAndProductUseDifferentMonoids() {
        List<BigInteger> numbers = List.of(
                BigInteger.valueOf(2L),
                BigInteger.valueOf(3L),
                BigInteger.valueOf(4L)
        );

        assertEquals(
                BigInteger.valueOf(9L),
                TypeClassRepresentationDemo.fold(
                        numbers,
                        TypeClassRepresentationDemo.integerSum()
                )
        );

        assertEquals(
                BigInteger.valueOf(24L),
                TypeClassRepresentationDemo.fold(
                        numbers,
                        TypeClassRepresentationDemo.integerProduct()
                )
        );
    }

    @Test
    void emptyFoldReturnsTheMonoidIdentity() {
        List<BigInteger> noNumbers = List.of();

        assertEquals(
                BigInteger.ZERO,
                TypeClassRepresentationDemo.fold(
                        noNumbers,
                        TypeClassRepresentationDemo.integerSum()
                )
        );

        assertEquals(
                BigInteger.ONE,
                TypeClassRepresentationDemo.fold(
                        noNumbers,
                        TypeClassRepresentationDemo.integerProduct()
                )
        );
    }

    @Test
    void monoidLawsHoldForSampledBigIntegers() {
        List<BigInteger> samples = List.of(
                BigInteger.valueOf(-10L),
                BigInteger.ZERO,
                BigInteger.ONE,
                BigInteger.valueOf(2L),
                BigInteger.valueOf(7L)
        );

        var monoids = List.of(
                TypeClassRepresentationDemo.integerSum(),
                TypeClassRepresentationDemo.integerProduct()
        );

        for (var monoid : monoids) {
            var empty = monoid.empty();

            for (var a : samples) {
                assertEquals(
                        a,
                        monoid.combine(empty, a)
                );

                assertEquals(
                        a,
                        monoid.combine(a, empty)
                );

                for (var b : samples) {
                    for (var c : samples) {
                        var left = monoid.combine(
                                monoid.combine(a, b), c
                        );

                        var right = monoid.combine(
                                a, monoid.combine(b, c)
                        );

                        assertEquals(left, right);
                    }
                }
            }
        }
    }

    @Test
    void comparatorOrdersByPriceThenSku() {
        var bag = product("BAG", "Bag", 80_000L);
        var book = product("BOOK", "Book", 80_000L);
        var pen = product("PEN", "Pen", 40_000L);

        var sorted = List.of(bag, pen, book).stream()
                .sorted(
                        TypeClassRepresentationDemo.priceThenSku()
                )
                .toList();

        assertEquals(
                List.of(pen, bag, book),
                sorted
        );
    }

    @Test
    void comparatorIsNotNecessarilyConsistentWithEquals() {
        var first = product(
                "BOOK", "Book", 100_000L
        );
        var second = product(
                "BOOK", "Book, updated", 100_000L
        );

        assertNotEquals(first, second);

        Comparator<TypeClassRepresentationDemo.Product>
                comparator =
                        TypeClassRepresentationDemo.priceThenSku();

        assertEquals(
                0,
                comparator.compare(first, second)
        );

        Set<TypeClassRepresentationDemo.Product> sortedSet =
                new TreeSet<>(comparator);

        sortedSet.add(first);
        sortedSet.add(second);

        assertEquals(1, sortedSet.size());

        Set<TypeClassRepresentationDemo.Product> hashSet =
                new HashSet<>();

        hashSet.add(first);
        hashSet.add(second);

        assertEquals(2, hashSet.size());
    }

    @Test
    void bigIntegerSumAvoidsLongOverflow() {
        BigInteger largerThanLong =
                BigInteger.valueOf(Long.MAX_VALUE)
                        .add(BigInteger.ONE);

        var result = TypeClassRepresentationDemo.fold(
                List.of(
                        BigInteger.valueOf(Long.MAX_VALUE),
                        BigInteger.ONE
                ),
                TypeClassRepresentationDemo.integerSum()
        );

        assertEquals(largerThanLong, result);
    }
}
```

### 17.1. Testing Laws Does Not Replace Mathematical Proof

`monoidLawsHoldForSampledBigIntegers` checks only a **finite set of values**. It is useful empirical evidence for catching implementation bugs, **not a proof for all `BigInteger` values**.

In large projects, *property-based testing* can generate data, shrink counterexamples (*shrinking*), and check laws. Reasoning about value domains, effects, and data constraints is still necessary.

### 17.2. Behavior Tests Must Preserve Domain Semantics

`distinctBySkuKeepsTheFirstRepresentative` shows that the comparison strategy is used properly. However, **keeping the first record** may be wrong in a production catalog if you need the **latest** price record by effective date.

Type classes do not decide **representative selection policies**. The generic algorithm simply applies the `Eq` requested by the caller; the domain must still decide whether to deduplicate, merge, or reject conflicting records.

### 17.3. Verify Lawfulness Before Parallelizing

If you want:

```java
var sum = numbers.parallelStream()
        .reduce(
                monoid.empty(),
                monoid::combine
        );
```

you must know that `combine` **is associative**, **does not interfere with the source**, and handles ordering consistently with the desired outcome. When using the three-argument form of `reduce`, there is also a compatibility contract between accumulator and combiner.

**Note:** an associative combining operation is not necessarily commutative. If a source lacks encounter order or an algorithm alters element ordering, string concatenation results can change. Algebraic laws allow changing **grouping**, not automatically changing **element order**.

## 18. From Explicit Dictionaries to Instance Resolution

In the Java demo, callers choose:

```java
distinctBy(products, EQ_BY_SKU);
```

Every call site must know and pass the strategy. This explicitness has an advantage: **there is no ambiguity about which comparison is used**.

In languages with type classes, the compiler can resolve instances from type constraints and scope. That reduces boilerplate, yet introduces new questions:

- If **multiple instances are available** for the same requirement, which one does the compiler pick?
- If another module declares a different instance for the same class/type, does a conflict occur?
- Can adding an import or package alter instance lookup?
- If an instance violates laws, where can that be detected?
- Can a third-party library declare an instance for a type belonging to another library?

This is the **coherence** problem: keeping behavior selection consistent, predictable, and free from arbitrary sensitivity to library combinations.

### 18.1. Why Can Duplicate Instances Cause Confusion?

Imagine:

```text
Eq<Product> by SKU
Eq<Product> by all fields
```

If a language has an "automatically find an Eq<Product>" mechanism without clear selection rules, a call:

```text
contains(products, target)
```

does not carry enough information to determine which comparison to apply.

In Java, we pass dictionaries explicitly. In Haskell, the common way to separate instances is **using distinct wrapper/newtype definitions** for distinct semantics. Some languages use scoped instance resolution with specific priority or ambiguity rules.

### 18.2. Newtypes Can Help Select the Right Instance

Conceptual example:

```haskell
newtype BySku = BySku Product
newtype ByFullValue = ByFullValue Product

instance Eq BySku where
  ...
instance Eq ByFullValue where
  ...
```

This is a **sketch** (without defining `Product` or instance bodies). The point is: **two distinct types** can have two distinct `Eq` instances without directly competing on a single `Product` type.

A wrapper also reminds callers that **the comparison criterion is a meaningful decision**, not an implementation detail.

## 19. Orphan Instances and Conflict Risks Between Libraries

An *orphan instance* typically refers to an instance declared in a module **that owns neither the type class nor the relevant data type** (the standard phrasing in Haskell).

Conceptual example:

```text
Library A defines type class Show
Library B defines type ThirdPartyRecord
Module C declares instance Show ThirdPartyRecord
```

If another module D also defines a similar instance, importing both into an application can cause a conflict or make behavior hard to control.

**Do not claim "every orphan instance is forbidden in Haskell"**: the language has rules and warnings, while valid instance organization depends on the compiler, modules, and extensions. In library design, prefer placing instances where the class or type is owned, or use named wrappers to reduce conflicts.

### 19.1. Coherence Is Not Solved Identically Across All Languages

- **Haskell:** instance resolution and overlapping instance rules depend on specific mechanisms/language extensions; generally you design consistent instances per class and type.
- **Scala 3:** uses contextual abstractions such as `given` and `using`; finding values for type classes depends on Scala's scope and resolution rules, which may report ambiguity.
- **Rust:** traits and coherence/orphan rules govern trait implementations for types, partially addressing implementation conflicts. It is **not** the exact same mechanism as Haskell type classes.

When porting a pattern from one language to another, translate the **design intent** rather than assuming identical syntax and resolution rules.

## 20. Comparative Example: Scala 3 `given` and `using`

In Scala 3, a display capability can be expressed as:

```scala
final case class Sku(value: String)

trait Show[A]:
  def show(value: A): String

given skuShow: Show[Sku] with
  def show(value: Sku): String =
    value.value

def render[A](value: A)(using instance: Show[A]): String =
  instance.show(value)

@main def showDemo(): Unit =
  println(render(Sku("BOOK")))
```

Model:

1. `Show[A]` states that a `show` operation is needed for `A`.
2. `given skuShow` supplies an instance for `Sku`.
3. `render[A]` requests an instance via `using`.
4. Callers do not necessarily pass it directly when the compiler locates a matching given in scope.

This is an **illustrative Scala 3 example**, not Java 17 code. Scala's contextual resolution system has its own scoping and priority rules; when multiple matching givens exist, you must see whether the compiler reports ambiguity or applies clear selection rules.

### 20.1. Scala Does Not Eliminate the Need to Choose the Right Meaning

Even with compiler support for givens, if an application has **two different display formats**, you still need scope design, wrappers, or deliberate instance passing so callers know which policy is active.

Automatic resolution is only helpful when **the chosen behavior is correct and unsurprising**.

## 21. Comparative Example: Rust Traits

Rust has **traits** to describe behavior:

```rust
struct Sku(String);

trait Show {
    fn show(&self) -> String;
}

impl Show for Sku {
    fn show(&self) -> String {
        self.0.clone()
    }
}

fn render<T: Show>(value: &T) -> String {
    value.show()
}

fn main() {
    let sku = Sku(String::from("BOOK"));
    println!("{}", render(&sku));
}
```

A `trait` describes a set of methods, and `impl` defines behavior for a type. `T: Show` is a constraint requiring the type to support the trait.

**Similarity to type classes:** behavior is described per type and generic bounds select implementations.

**Differences not to conflate:** Rust has its own trait resolution/coherence/orphan rules, methods can be invoked directly on objects or generically, and trait laws are specified by library/design convention rather than proven by syntax.

### 21.1. Why Does Rust Also Often Need Wrappers?

Normally you cannot declare two competing `impl Show for Sku` definitions for the same trait and type within a coherent context. If two representations are needed, you can use distinct wrappers or pass an explicit formatter/strategy.

This reflects the same need to **make meaning explicit**, even though the language tools differ.

## 22. Representation Choices for Money Amounts and Units

A common issue when applying Monoid to money:

```java
Monoid<BigInteger> sum =
        TypeClassRepresentationDemo.integerSum();
```

`BigInteger` is just **an arbitrary integer**. It does not say whether the unit is VND, USD, a quantity, or loyalty points.

If the domain involves multiple units, a type like:

```java
record MoneyVnd(BigInteger amount) {
    MoneyVnd {
        java.util.Objects.requireNonNull(amount, "amount");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                    "Negative money amount"
            );
        }
    }

    MoneyVnd plus(MoneyVnd other) {
        return new MoneyVnd(amount.add(other.amount));
    }
}
```

makes units explicit. We can then build an additive `Monoid<MoneyVnd>` (with identity 0 VND) and use it in aggregations.

### 22.1. Do Not Turn Money Multiplication Into an Arbitrary Domain Monoid

Multiplying two `BigInteger` numbers forms a mathematical Monoid. However, **multiplying two VND amounts together** generally does not yield a VND amount under dimensional analysis. Therefore:

- `Monoid<BigInteger>` under multiplication is mathematically valid.
- `Monoid<MoneyVnd>` under multiplication **is not automatically valid** in the domain.
- `MoneyVnd × quantity` is multiplication by a **dimensionless quantity**, which needs its own model.

**Valid mathematical laws do not imply an operation makes sense in the domain.**

### 22.2. Lessons on Representation Choice

When choosing a data type, ask:

- Does the underlying type carry enough unit and state information?
- Does the instance represent one unique behavior or several variants?
- If there are multiple variants, do wrappers or explicit parameters prevent picking the wrong one?
- Do the algebraic laws hold over the chosen data domain?
- Do we need overflow checks, rounding, or currency conversion?
- Are we losing information just to "fit a generic"?

This is why type classes belong to **data modeling**, not merely code reuse techniques.

## 23. Type Classes and Error Model Design

A common mistake when implementing `Show<Result<T>>` is using `show` to expose raw exceptions or sensitive values verbatim:

```text
Result<Payment>
    ├── Ok(payment)
    └── Err(databaseException)
```

A user-facing renderer and an internal logger typically need **different display semantics**. Both are `Show` behaviors, yet they differ in what information may be disclosed.

Example:

```text
ShowUser<PaymentError>   → "Unable to process payment."
ShowAudit<PaymentError>  → ErrorCode + correlationId
```

This is a conceptual structure, not a mandatory concrete class you must create. The key point is **naming the right capability in the right context**; never assume a single `toString()` is safe for every consumer.

### 23.1. Type Classes Do Not Decide Failure Handling Policy

If you have:

```text
Result<Invoice,InvoiceError>
```

then behaviors such as:

- Formatting errors.
- Comparing errors.
- Combining multiple errors.
- Translating errors to HTTP responses.

are **distinct capabilities**. Do not cram everything into a `UniversalResultTools` class packed with unrelated logic.

Structuring by data type enables **organization and reuse**, while still requiring explicit contracts for failure paths, retries, cancellation, and correctness.

## 24. Intersection With Functor, Applicative, and Monad

This lesson focuses on **type classes as type-indexed behavior descriptions**, yet three type classes in functional programming are frequently discussed together:

| Type class | Core capability | Usage condition |
| --- | --- | --- |
| `Functor` | `map/fmap`: apply a function in context | Structural type supports lawful mapping |
| `Applicative` | Combine computations in context | Has `pure` and a way to apply functions in context |
| `Monad` | Chain a step depending on the previous step's value | Has `pure` and lawful `flatMap/bind` |

Examples:

```text
Functor:
    Optional<A> + (A → B)
        → Optional<B>

Applicative (intuition):
    Validation<A> + Validation<B>
        → Validation<Pair<A,B>>

Monad:
    Result<A> + (A → Result<B>)
        → Result<B>
```

**Do not equate all three with Java methods sharing similar names.** Each structure has distinct laws and purposes. `Validation` accumulating independent errors can be very useful at the Applicative level; `Result.flatMap` typically expresses fail-fast chaining when the next step depends on the prior value.

### 24.1. Lawful Contracts Are the Most Important Part of Abstraction

A library may expose methods named:

```text
map
ap
flatMap
```

yet if they violate laws or break structure upon encountering nulls or exceptions, users cannot safely apply algebraic reasoning. That is why **explaining type classes should always cover instances and laws**, not just writing another interface.

## 25. When Are Type Classes Unnecessary?

Good design does not force type classes into every method.

### 25.1. Only a Single Simple Transformation Exists

```java
BigInteger total =
        prices.stream()
                .reduce(
                        BigInteger.ZERO,
                        BigInteger::add
                );
```

If an application only needs to sum one list, this snippet can be more direct than creating a separate `Monoid<BigInteger>` and passing it in.

### 25.2. Closed Set of States With Dedicated Domain Rules

When handling:

```text
PaymentState:
    Pending
    Authorized
    Captured
    Failed
```

a sealed hierarchy with explicit branching logic may be a truer model than an overly broad `Processable<State>` interface.

### 25.3. Behavior Is an Intrinsic Invariant of the Object Itself

If every `MoneyVnd` can be added to another `MoneyVnd` using one unambiguous rule, a `plus` method on the record can be a solid choice.

### 25.4. No Genuine Reuse Exists

Creating `Eq`, `Show`, `Semigroup`, and a registry for **a type used in only one place** can increase file count, symbol count, and abstraction overhead without reducing maintenance cost.

### 25.5. Generic Types Hide Unit Errors

If an API accepts `Monoid<Object>` and `List<Object>`, the compiler can no longer confirm whether inner values represent money, points, or quantities. **Never sacrifice domain type safety just to look generic.**

## 26. Performance and Data Structure Selection

Factors usually worth measuring more than "whether a dictionary is slow or fast":

- The demo's `distinctBy` is `O(n²)`, even though `Eq` itself is a tiny call.
- If uniqueness is keyed by SKU, `Map<Sku,Product>` or `Set<Sku>` can provide better lookup performance, though it implies a different **record selection policy**.
- `BigInteger` avoids fixed-width overflow, yet allocations and arithmetic carry higher cost than primitive `long`.
- `List.copyOf` and `Stream.toList()` create container snapshots, yet **do not deep-copy mutable elements**.
- A callback may be optimized or inlined by the JIT, though this must be measured with representative workloads.
- Re-allocating stateless dictionaries inside tight loops can create avoidable allocation pressure, yet you should never introduce mutable-state singletons just to save allocations.
- A `combine` with side effects will be unsafe in parallel reductions regardless of apparent speed.

### 26.1. Test Laws First, Benchmark After

If a Monoid is not associative, parallel reduction results can depend on how elements are grouped. Fixing that bug matters far more than making combining faster.

Evaluate in order:

1. **Law correctness**.
2. **Domain contract correctness**.
3. **Readability and maintainability**.
4. **Performance on real data**.

No benchmark can substitute for the first three steps.

## 27. A Review Checklist for Type-Class-Style APIs

- [ ] Does the type class describe **one meaningful capability** rather than bundling unrelated helpers?
- [ ] Are **laws and input domains** clearly stated for each instance?
- [ ] Are there lawfulness tests for `Eq`, comparators, `Semigroup`, `Monoid`, or `Functor` where needed?
- [ ] Does a dictionary avoid reading/writing out-of-contract mutable state when the algorithm assumes purity?
- [ ] Are multiple interpretations of the same type **named/represented explicitly**?
- [ ] Are passed `Eq<T>` instances kept distinct from `T.equals/hashCode` used by Java collections?
- [ ] Are comparators inconsistent with equals avoided in `TreeSet` unless the consequence is understood?
- [ ] Is `Show` chosen per audience, without leaking sensitive data via `toString`?
- [ ] Does Monoid have a valid identity element **on both sides**?
- [ ] Is combining associative over the stated domain?
- [ ] Do we avoid assuming combining must be commutative?
- [ ] When using bounded arithmetic, is there an explicit overflow policy?
- [ ] Do data types protect currency units, states, and business invariants?
- [ ] Do we avoid stacking wrapper layers that add no real information or constraints?
- [ ] If automatic instance resolution is used, have scope, ambiguity, overlap, and coherence been checked?
- [ ] Are arbitrary orphan instances avoided in shared libraries?
- [ ] Do we avoid assuming Java 17 natively supports HKT/type classes like Haskell?
- [ ] Does the generic abstraction deliver **real reuse benefits** rather than making examples harder to read?
- [ ] Have error cases, nulls, boundary values, and immutability stability been tested?
- [ ] If an algorithm is parallelized, have laws, purity, ordering, and overhead been checked?

A checklist is a **questioning tool**, not a scorecard where "more type classes equals better". A straightforward model with records, named methods, and well-placed callbacks can still be an excellent functional design.

## 28. Common Misconceptions

**"A type class in Haskell is an OOP class in Java."** No. They differ in type constraint mechanisms, instances, and dispatch.

**"Having functional interfaces in Java means native type classes exist."** No. Java can pass dictionaries explicitly, yet cannot automatically resolve constraints like Haskell.

**"A type class is just method overloading."** No. It also involves type constraints and instances sharing contracts and laws.

**"Any interface with a `combine` method is automatically a Semigroup."** False. Associativity is required.

**"A Monoid is just addition."** No. It is an associative combining operation with an identity element; there are many non-numeric examples.

**"A type can have only one mathematical Monoid."** False. `BigInteger` forms a Monoid under addition or multiplication.

**"Haskell can use two identical `Monoid Integer` instances in every scope without ambiguity."** No. Coherence rules apply; wrappers/newtypes are the standard way to separate them.

**"A `Sum<Integer>` type just adds meaningless boilerplate."** Not necessarily. It can explicitly signal which instance and semantics an algorithm needs.

**"Using `Math.addExact` over all `long` values is a total mathematical Monoid."** Not if overflow can throw an exception; the domain must be specified.

**"Integer addition is associative, so all money calculations are safe."** No. Money involves units, signs, rounding, currency exchange, and business policies.

**"An `Eq<Product>` by SKU makes `HashSet<Product>` compare by SKU automatically."** No. `HashSet` relies on `Product`'s `equals/hashCode`.

**"A comparator returning 0 guarantees two objects are `equals`."** No. `TreeSet` uses the comparator to judge set membership equality, with real consequences if inconsistent with equals.

**"`Show` is always sufficient for serializing and parsing data back."** No. You need a codec/serializer contract and round-trip tests.

**"Having a `map` method guarantees a lawful Functor."** No. Identity and composition laws must hold under the defined semantics.

**"Functor and Monad are the same because both have map/flatMap."** No. They offer different capabilities; Monad chains dependent computations, whereas Functor maps values in context.

**"Java 17 has higher-kinded types like Haskell."** There is no native general mechanism for that.

**"Rust traits, Scala givens, and Haskell type classes share identical instance resolution rules."** No. They share many concepts while differing in mechanics.

**"Orphan instances are always great because they extend behavior without editing the type."** No. They risk conflicts/coherence issues; use wrappers or responsible module ownership.

**"Algebraic laws are proved by the compiler when implementing an interface."** Generally no. Compilers mainly check types; laws require design, testing, and reasoning.

**"Testing laws on a few examples is sufficient proof."** No. Finite tests only look for counterexamples and do not replace general proofs.

**"Type classes always make code run faster."** No. They are primarily behavior and law abstractions; performance still depends on algorithms, representations, and compilers.

**"A design is more functional the more type classes it has."** No. The goal is clear data/effects, accurate rules, and usable APIs.

## 29. Applied Exercises

### Exercise 1 — Distinguish Class, Instance, Type

Given the definition of `Eq` and an `instance Eq Sku` in Haskell, identify which part is the type class, which is the type, which is the instance, and what capability `contains :: Eq a => ...` requires.

### Exercise 2 — Three Kinds of Polymorphism

Write one example of parametric polymorphism, one of subtype polymorphism, and one of ad-hoc polymorphism. Explain why `identity<T>` needs no dictionary.

### Exercise 3 — Dictionary Passing

Starting from `containsBy(values,target,Eq<T>)` in Java 17, explain how a type class compiler can pass a dictionary implicitly. What does Java **not provide automatically**?

### Exercise 4 — Two Kinds of Equality

Create two `Product` instances with the same SKU but different prices and names. Compare them with `EQ_BY_SKU` and `EQ_BY_FULL_VALUE`. If inserted into `HashSet<Product>`, which mechanism determines the element count?

### Exercise 5 — Laws of Eq

Write a test suite checking reflexivity, symmetry, and transitivity for an `Eq<Customer>` based on customer ID. Create an `Eq` that intentionally breaks transitivity and describe why deduplication can produce unexpected results.

### Exercise 6 — Broken Comparator

Create a comparator returning `a.price - b.price` cast to `int`. Pick values that cause overflow and replace the implementation with `Comparator.comparingLong` or `Long.compare`. Test the ordering laws.

### Exercise 7 — TreeSet and equals

Create two `Product` instances with the same SKU and price but different names. Insert them into both a `HashSet` and a `TreeSet` using `priceThenSku`. Why can the sizes of the two sets differ?

### Exercise 8 — Two Display Formats

Create a `Show<Product>` for a customer screen and a `Show<Product>` for a SKU table without modifying `Product`. Write tests ensuring formatters do not mutate or alter the source data values.

### Exercise 9 — Codec Is Not Show

An API uses `show` to generate JSON and parses it back. Why is that not guaranteed by the `Show` contract? Design a `Codec<T>` with `encode` and `decode` returning an error result.

### Exercise 10 — Valid Semigroup

Given string concatenation, integer subtraction, and set union, determine which operations are associative. Write concrete counterexamples where the law fails.

### Exercise 11 — Monoid Identity Element

For integer addition and multiplication, identify `empty` for each Monoid. Explain why `empty=0` is wrong for multiplication if a two-sided identity is required.

### Exercise 12 — Multiple Instances for One Type

Explain why `integerSum()` and `integerProduct()` both apply to `BigInteger`, yet callers must choose the combining operation explicitly. Propose wrappers in the spirit of `Sum` and `Product`.

### Exercise 13 — Property-Testing a Monoid

Generate many `BigInteger` values and verify:

```text
combine(empty,a) = a
combine(a,empty) = a
combine(combine(a,b),c) = combine(a,combine(b,c))
```

Test both addition and multiplication. State the limitation of finite tests.

### Exercise 14 — Unlawful Monoid

Create a `Monoid<Integer>` using subtraction with identity 0. Write tests exposing both the associativity violation and the left-identity violation.

### Exercise 15 — BigInteger and long

Compare `BigInteger.add` with `Math.addExact` on numbers near `Long.MAX_VALUE`. Why must the domain be stated before calling an operation a Monoid?

### Exercise 16 — Aggregating With a Monoid

Use the demo's `fold` to sum product prices. Swap in `integerProduct()` and explain why the result can be mathematically structured yet **wrong for the business goal**.

### Exercise 17 — Functor and Kind

In Haskell, explain why `Functor f` requires `f` to be a type constructor taking one type parameter. Contrast this with `Eq a` and state the two Functor laws.

### Exercise 18 — Java 17 and HKT

Attempt to sketch a general `Functor<F>` for both `List<T>` and `Optional<T>`. Point out Java 17's higher-kinded type limitation and suggest when specific mappers should be preferred over complex encodings.

### Exercise 19 — Optional and Map Laws

Verify identity and composition on `Optional` with **non-null-returning** mappers. Then try a mapper returning null and analyze why refactoring `optional.map(f).map(g)` into `optional.map(f.andThen(g))` requires caution.

### Exercise 20 — Applicative and Monad

A form has three independent validation errors, while a price lookup depends on a previously parsed SKU. Which model fits each case: Applicative-style `Validation` or fail-fast Monad-style `Result`? Explain the data dependency.

### Exercise 21 — Coherence and Instance Resolution

Suppose two independent libraries both define display formatting for the same type. What risk arises when an application imports both? Propose solutions using wrappers or explicit dictionary selection.

### Exercise 22 — Orphan Instance

Construct a scenario where module C wants to declare an instance for A's type class and B's type. Explain the risk and why defining a wrapper in C expresses intent more clearly.

### Exercise 23 — Comparing Scala/Rust/Java

Using `Show<Sku>`, explain three approaches:

- Java: passing `Show<Sku>` as a parameter.
- Scala 3: `given`/`using`.
- Rust: `trait Show` and `impl Show for Sku`.

Identify shared ideas and what must not be treated as equivalent.

### Exercise 24 — Designing MoneyVnd

Create `record MoneyVnd(BigInteger amount)` with a non-negative invariant. Write `plus` and an additive `Monoid<MoneyVnd>`. Verify zero identity and associativity.

### Exercise 25 — Do Not Invent a Multiplication Monoid for Money

If `MoneyVnd × MoneyVnd` were put into a Monoid, what would the unit of the result be? Why does `BigInteger` multiplication not imply multiplying two money amounts yields a valid money amount?

### Exercise 26 — Architectural Choice

One project has one `Invoice` type and only one formatter. Another project has 20 domain types and three export formats per type. Choose among class methods, interfaces, strategies, or type-class-like dictionaries for each project; explain costs and benefits.

### Exercise 27 — An Over-Abstracted Design

Someone proposes a `TypeclassRegistry<Object>` so every calculation uses dynamic lookup. Critique this in terms of type safety, runtime errors, discoverability, coherence, and debuggability. Suggest a simpler alternative.

### Exercise 28 — Reviewing Lawfulness in Code Review

A teammate adds an `Eq<Order>`, a `Comparator<Order>`, and a `Monoid<OrderStats>`. Write a checklist of laws, invariants, and effects to protect. Why is testing one happy-path example insufficient?

### Exercise 29 — Optimizing Deduplication

The demo `distinctBy` runs in `O(n²)`. If you only need one record per SKU in a very large list, propose using `Map<Sku,Product>`. How should you choose among "keep first", "keep last", or "reject conflicts"?

### Exercise 30 — Comprehensive Mini Code Review

A module makes these choices:

```text
Eq<Product>      = compare all fields
Show<Product>    = product.toString()
Monoid<Long>     = Math.addExact
Comparator<Prod> = (a,b) -> (int)(a.price-b.price)
```

Evaluate:

1. Does the `Eq` semantics fit SKU identity?
2. Is `Show` safe for users and adequate for persistence?
3. Is `Monoid<Long>` with `addExact` total?
4. Does the comparator risk overflow and ordering law violations?
5. Which dictionaries/wrappers should be explicitly named?
6. What law tests and regression tests should be added?

### Self-Check Question

**If Java has an `interface Monoid<T>` with `empty()` and `combine(a,b)`, does merely implementing the interface guarantee a lawful Monoid?**

**No.** An interface primarily describes **operation shape**; a Monoid also requires `combine` to be **associative** and `empty` to be a **left and right identity** over the stated value domain. A subtraction-based implementation compiles without satisfying the laws. An implementation using `Math.addExact` can fit a **non-overflowing domain**, yet is not total over all `long` values if exception-free evaluation is required. You need **contracts, data types, reasoning, and tests** — not signatures alone.

## 30. Summary

**Type classes are a way to describe type-indexed behavior**, separating *the capabilities an algorithm needs* from *the data types it operates on*.

Five key takeaways:

1. **Distinguish type class, instance, and laws.** `Eq`, `Show`, `Semigroup`, `Monoid`, and `Functor` are not mere interface names. They describe capabilities, often paired with algebraic laws that instances must obey.
2. **Name different semantics of the same type explicitly.** `Product` can be compared by SKU or full record; `BigInteger` can be combined by addition or multiplication. Passing dictionaries explicitly or using wrappers/newtypes makes the choice intentional.
3. **Understand language boundaries.** Haskell has type classes and instance resolution; Scala 3 has contextual abstractions; Rust has traits and coherence rules. Java 17 can adopt the ideas through generic interfaces/Strategy, yet **lacks Haskell's native type classes and higher-kinded type parameters**.
4. **Preserve laws and domain meaning.** Eq/Monoid/Functor laws support refactoring, folds, and aggregation. Still, money amounts, units, overflow, errors, and access rules require dedicated modeling.
5. **Choose abstractions to fit the need.** A simple addition may only need `BigInteger::add`. Type-class-like design shines when you need generic algorithms and multiple well-defined lawful capabilities, rather than adding abstraction layers merely to make code look more "functional".

Type class thinking helps designers ask a better question than "what methods should this class have?": **"What capabilities does the algorithm truly require, what laws govern them, and which representation makes the right instance selection clearest?"** Answering that builds a strong foundation for deeper study of Functor, Applicative, Monad, and combining immutable data with functions that have transparent contracts.
