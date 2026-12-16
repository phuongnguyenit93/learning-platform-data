# Data Lenses and Get–Set Laws

Immutable data makes programs easier to reason about: once created, a value is not mutated behind your back, functions given the same inputs can produce the same outputs, and transformations are straightforward to test in isolation. Yet it raises a very practical question: **if you do not mutate objects in place, how do you change a field buried several levels deep inside a nested structure while keeping every other field intact?**

Suppose we have this structure:

```text
Order
  ├── orderId
  └── customer
       ├── customerId
       └── address
            ├── street
            └── city
```

To change `city` on an immutable `Order`, we must rebuild the objects along the path from the root down to the target field. Doing this manually can get verbose:

```java
Order updated = order.withCustomer(
    order.customer().withAddress(
        order.customer().address().withCity("Da Nang")
    )
);
```

This syntax works, yet when an application updates many deeply nested locations, repeating copy code invites swapped fields and makes composition awkward. A **lens** (or *data lens*) is an abstraction for **a pair of operations that read and update one part of a structure**, governed by three laws ensuring viewing and updating hold no surprises.

```text
Lens<S, A>

S = the whole structure
A = the part/field currently focused on

get : S -> A
set : (S, A) -> S
```

Lenses support **selecting a focus** within data and chaining multiple focuses to reach deeper. A lawful lens never mutates the source value directly: `set` returns a **new structure** with the focused part updated.

This lesson belongs to the **Immutable Data** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects to **pure functions, immutability, higher-order functions, composition, equational reasoning, and side effects**, while also distinguishing lenses from *partial lenses*, prisms, and traversals so you know **when not to use a total lens**.

**Technical scope:** standalone illustrative programs use Java 8+ with no external FP libraries. Java has no standard lens in `java.util`; we will build a minimal one ourselves to see how the principle works. With Java 16+, `record` shortens value-object declarations but does not automatically generate lenses or deep immutability. Examples using `User`, `Address`, and `Order` are models defined for this lesson, not JDK standard APIs.

## Learning Objectives

After this lesson, you will be able to:

1. Explain a **lens as selecting and updating one part of structured data**, not just an arbitrary getter/setter.
2. Distinguish `get : S -> A`, `set : (S,A) -> S`, and `modify : (S,(A -> A)) -> S`.
3. State and check the three laws: **Get–Put, Put–Get, and Put–Put**.
4. Understand why **value equivalence** is usually more appropriate than reference equality `==` when checking lens laws.
5. Spot unlawful lenses caused by updating the wrong field, silently normalizing/truncating values, modifying extra fields, mutation, or asymmetric getters/setters.
6. Implement a small `Lens<S,A>` in Java 8 and use `andThen` to compose deep lenses from smaller ones.
7. Update fields nested multiple levels deep without rewriting constructor trees at every call site.
8. Compare lenses with `withX`, copy constructors, Java records, persistent data structures, and `Optional`.
9. Distinguish **total lenses** from conditional, multi-element, or possibly missing access (*prisms*, *optional optics*, *traversals*).
10. Write example tests and property tests that catch a lens implementation breaking the laws.
11. Evaluate path-copying costs, *structural sharing*, reference lifetimes, and object identity concerns.
12. Design safe boundaries when updating state in systems involving concurrency, validation, I/O, or transactions.

## 1. Original Scenario: Changing a Deep Field on an Immutable Object

With mutable data, a direct command might look like:

```java
order.getCustomer().getAddress().setCity("Da Nang");
```

However, that mutates an object **referenced elsewhere**:

```java
Order alias = order;

// Both alias and order observe the new city
// if they share a mutable Address.
```

That makes reasoning harder: another function's result can depend on who mutated the object and when.

In an immutable model:

```java
Order original = ...;
Order updated = ...; // Derived from original.
```

After updating:

```text
original.customer.address.city = "Hanoi"
updated.customer.address.city  = "Da Nang"
```

Both versions are **distinct values**, and **the original is untouched**.

### The Trouble with Manual Nested Updates

If one place updates `city`, another updates `street`, and another reads only `city`, every site must know the intermediate constructors/`with...` methods:

```java
Order moved = order.withCustomer(
    order.customer().withAddress(
        order.customer().address().withCity("Da Nang")
    )
);
```

A lens encapsulates the **centralized path**:

```java
Order moved = ORDER_CITY.set(order, "Da Nang");
```

This illustrates the **usage idea**; `ORDER_CITY` will be built from component lenses in the full program.

## 2. What Is a Lens at the Data-Type Level?

A lens from structure `S` to component `A` provides two operations:

\[
get : S \rightarrow A
\]

\[
set : S \times A \rightarrow S
\]

To emphasize that `set` **never mutates the source and returns a new `S`**, we write:

```text
get(source)                -> focus
set(source, newFocusValue) -> updatedSource
```

A function-based update can be **derived from `get` and `set`**:

\[
modify(s,f) = set(s,f(get(s)))
\]

Corresponding to the API:

```java
S modify(S source, UnaryOperator<A> change);
```

**Note:** `modify` is not an independent mandatory third primitive of a basic lens; it is defined directly from `get` and `set`.

### A Lens Is Not a Pointer into an Object

A lens does not store a memory address of a field. It holds **read and rebuild behavior**: given an `S`, how to extract `A`, and how to construct an updated `S` given a new `A`.

This lets a single lens be reused across many instances of type `S`. In `CITY : Lens<Address,String>`, reading returns a `String`, not an `Address`:

```java
String a = CITY.get(addressA);
String b = CITY.get(addressB);
```

Keep the **source type** distinct from the **focus type** so you do not mistake a lens for a "same-type object copier".

## 3. Ordinary Getters/Setters Do Not Make a Lens

A JavaBean might have:

```java
String getCity();
void setCity(String city);
```

This pair **looks** similar to `get` and `set`, yet a JavaBean setter mutates the object in place and returns `void`; it carries neither the **immutability contract nor the laws** needed for lenses in our value model.

A lens is expected to behave as:

```java
String city = lens.get(address);

Address updated = lens.set(address, "Hue");
```

leaving `address` unmutated.

**Terminology note:** in some literature, lenses include bidirectional-transformation, partial, and even mutable variants. This lesson uses **well-behaved immutable (monomorphic) lenses**, the standard FP tool for updating structured data.

### What Does Monomorphic Mean?

Here:

```text
Lens<S,A>
set : (S,A) -> S
```

The source and focus types stay the same after updating. More general lenses can change types:

```text
Lens<S,T,A,B>
get : S -> A
set : (S,B) -> T
```

Those are *polymorphic lenses*. We do not need them to explain the three core laws or update immutable Java records.

## 4. The Get–Put Law: Reading and Writing Back Changes Nothing

Formula:

\[
set(s,get(s)) \simeq s
\]

Meaning: **read the current focus, write that exact same focus back**, and the structure's value stays unchanged.

Example with `Address("Pho A", "Hanoi")`:

```java
Address after = CITY.set(
    address,
    CITY.get(address)
);

// after.equals(address) must be true.
```

An unlawful implementation:

```java
// Getter returns city normally.
// Setter both changes city and clears street.
Address badSet(Address source, String city) {
    return new Address("", city);
}
```

Even when writing back the existing city, `street` gets wiped. **Get–Put breaks**: the setter modified information outside the focus.

**Purpose of this law:** detects setters that cause side effects on **other fields' contents** when callers did not ask to change them.

### Exact Same Reference Is Not Required

A setter may allocate a new object even when the focus does not change. Get–Put typically compares **meaningful value**, such as `equals`, rather than requiring:

```java
after == address
```

to be `true`. If a system's API exposes observable reference identity contracts, identity changes must be evaluated separately; **lens laws rely on a chosen equivalence relation**, usually value equality.

## 5. The Put–Get Law: You Read Back Exactly What You Wrote

Formula:

\[
get(set(s,a)) \simeq a
\]

Meaning: after **writing focus value `a`**, reading the focus from the new structure returns a **value equivalent to `a`**.

Example:

```java
Address moved = CITY.set(address, "Da Nang");

String actual = CITY.get(moved);

// actual.equals("Da Nang") must be true.
```

A broken setter:

```java
Address badSet(Address source, String city) {
    return new Address(
        source.street(),
        city.trim().toUpperCase()
    );
}
```

For input `"Da Nang"`, if the getter returns `"DA NANG"`, what is read back **differs from what was written** under `String.equals`. Put–Get breaks when `String` permits arbitrary text and no special equivalence rule is assumed.

### Normalization Is Not Inherently "Bad"

Normalization is a useful business rule. However, if an API advertises a `Lens<Address,String>` accepting **any valid `String`** and silently rewrites it into another value, it fails Put–Get over that domain.

Two cleaner designs:

- **Normalize before setting** via a named helper, then have the lens store the normalized value verbatim.
- Use a **validated `NormalizedCity` type** constructible only through validation/normalization; focus the lens on that invariant-preserving type.

**Lenses enforce read–write consistency; validation and normalization need their own explicit contracts.**

## 6. The Put–Put Law: The Last Write Wins the Focus

Formula:

\[
set(set(s,a_1),a_2) \simeq set(s,a_2)
\]

Meaning: **writing `a₁` and then `a₂` to the same focus** is equivalent to **writing only `a₂`**.

Example:

```java
Address left = CITY.set(
    CITY.set(address, "Hue"),
    "Da Nang"
);

Address right = CITY.set(
    address,
    "Da Nang"
);

// left.equals(right) must be true.
```

An unlawful implementation:

```java
Address badSet(Address source, String city) {
    // Suppose Address has a historyCount field.
    return new Address(
        source.street(),
        city,
        source.historyCount() + 1
    );
}
```

If every city write increments `historyCount`, writing twice yields a different value than writing once. **Put–Put breaks** if `historyCount` belongs to `Address`'s meaningful state.

### When You Need to Record Change History

A real audit use case may legitimately need to record **every update**. In that case, "set city and append an event" is an **effectful state transition**, not a pure focus-only lens `set`. Separate them:

```text
newAddress = CITY.set(oldAddress, city)
event      = CityChanged(oldCity, city)
```

and hand event recording to an orchestration layer. That keeps the lens lawful while modeling auditing explicitly.

## 7. The Three Laws Side by Side

| Law | Formula | Check Question |
| --- | --- | --- |
| **Get–Put** | `set(s, get(s)) ≃ s` | Does writing back the existing value accidentally alter anything else? |
| **Put–Get** | `get(set(s,a)) ≃ a` | After writing a focus, does reading it back return the exact same value? |
| **Put–Put** | `set(set(s,a),b) ≃ set(s,b)` | Does an earlier write leave side traces outside the focus? |

In one diagram:

```mermaid
flowchart LR
    S["Source S"] -->|get| A["Initial focus A"]
    V["New focus value a"] -->|write into S| S2["New Source S2"]
    S -->|set with a| S2
    S2 -->|get| A2["Read-back focus"]
    A2 -->|Put–Get: equals a| V
```

The three laws are a **synchronization contract between reading and writing**, not a metric for code brevity.

### Stating the Domain Precisely

For a total lens, laws hold over **all valid sources `s` and all valid focuses `a`**. If `set` rejects a focus permitted by type `A` or throws on it, the lens is lawful only on a **narrower domain**, and the types/domains should be stated clearly.

That is why you should not call a per-field validating setter a "total lens" without checking the laws across its advertised domain.

## 8. Deriving Properties of `modify`

Because:

\[
modify(s,f) = set(s,f(get(s)))
\]

if a lens satisfies Get–Put:

\[
modify(s,id) \simeq s
\]

where `id(a)=a`.

Example:

```java
Address unchanged = CITY.modify(
    address,
    city -> city
);

// unchanged.equals(address)
```

If we perform two consecutive modifications:

```java
Address twoSteps = CITY.modify(
    CITY.modify(address, f),
    g
);
```

then for lawful pure functions, Put–Get and Put–Put let us deduce:

\[
modify(modify(s,f),g)
\simeq modify(s,g\circ f)
\]

That is:

```text
Updating the focus with f, then g
    is equivalent to
Updating the focus once with (g ∘ f).
```

**Note:** do not swap `g` and `f`. Composition is **ordered**; `g(f(a))` is not generally equal to `f(g(a))`.

### When Callbacks Have Side Effects

If `f` or `g` logs, increments counters, or reads clocks, fusing or reordering calls **changes observable behavior**. All identities in this section assume **valid pure functions without side effects and over stable data values**.

## 9. From Manual `withX` to a Named Lens

In Java 8, a clean way to build immutable value objects is `private final` fields, validating constructors, and `withX` methods returning new instances:

```java
final class Address {
    private final String street;
    private final String city;

    Address(String street, String city) {
        this.street = Objects.requireNonNull(street);
        this.city = Objects.requireNonNull(city);
    }

    String street() {
        return street;
    }

    String city() {
        return city;
    }

    Address withCity(String newCity) {
        return new Address(street, newCity);
    }

    Address withStreet(String newStreet) {
        return new Address(newStreet, city);
    }
}
```

With the required Java 8 import (`java.util.Objects`), this shows two value-style update methods. To compare with `equals` when checking laws, the class must also implement **value equality**; the complete program below adds this.

A lens focusing on `city` looks like:

```java
Lens<Address, String> cityLens = Lens.of(
    Address::city,
    Address::withCity
);
```

The two method references have the shapes:

```text
Address::city     : Address -> String
Address::withCity : (Address, String) -> Address
```

That is how this differs from a `void` JavaBean setter: `withCity` returns **an `Address`**, allowing outer lenses to take the updated value and rebuild `Order`.

### When `withX` Is Enough, Do You Still Need Lenses?

Not at all. A flat two-field structure updated in a couple of places is usually clearer with `person.withName(name)`. Lenses shine when:

- Frequently accessing/updating **deeply nested fields**.
- Passing **an access path** as a higher-order value.
- Reusing read, update, and law-test logic.
- Composing paths without knowing every intermediate constructor at call sites.

**Never turn lenses into mandatory syntax for every field**; their value depends on nesting depth, field count, call-site count, and team readability.

## 10. Implementing a Minimal `Lens<S,A>` in Java 8

Using `Function<S,A>` and `BiFunction<S,A,S>`:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.UnaryOperator;

public final class Lens<S, A> {
    private final Function<S, A> getter;
    private final BiFunction<S, A, S> setter;

    private Lens(
        Function<S, A> getter,
        BiFunction<S, A, S> setter
    ) {
        this.getter = Objects.requireNonNull(getter);
        this.setter = Objects.requireNonNull(setter);
    }

    public static <S, A> Lens<S, A> of(
        Function<S, A> getter,
        BiFunction<S, A, S> setter
    ) {
        return new Lens<>(getter, setter);
    }

    public A get(S source) {
        return getter.apply(source);
    }

    public S set(S source, A value) {
        return setter.apply(source, value);
    }

    public S modify(S source, UnaryOperator<A> f) {
        Objects.requireNonNull(f);
        return set(source, f.apply(get(source)));
    }

    public <B> Lens<S, B> andThen(Lens<A, B> inner) {
        Objects.requireNonNull(inner);
        return Lens.of(
            source -> inner.get(this.get(source)),
            (source, newPart) ->
                this.set(
                    source,
                    inner.set(this.get(source), newPart)
                )
        );
    }
}
```

Note: this is a **standalone `Lens.java`** with `public class Lens`; the single-file practice program later uses an equivalent `static final class Lens` so learners need not juggle two files when compiling and running.

### Types Describe the Shape, Not the Laws

`Lens.of(getter, setter)` happily accepts **unlawful** getters and setters too. Java's type system here cannot prove Get–Put, Put–Get, and Put–Put at compile time. It is the developer's responsibility to **design valid pairs** and **test them across many values**.

Likewise, `Lens` does not automatically convert `null` into typed errors. Source/focus methods may require non-nulls, and `modify` callbacks may throw exceptions; **state the valid domain** for the laws clearly.

## 11. Composing Two Lenses to Focus Deeper

Given:

```text
Lens<Customer, Address> CUSTOMER_ADDRESS
Lens<Address, String> ADDRESS_CITY
```

We can compose:

```text
Lens<Customer, String> CUSTOMER_CITY
```

At the type level:

\[
Lens<S,A> \circ Lens<A,B> \longrightarrow Lens<S,B>
\]

In Java:

```java
Lens<Customer, String> CUSTOMER_CITY =
    CUSTOMER_ADDRESS.andThen(ADDRESS_CITY);
```

Getter of the composed lens:

\[
get_{S,B}(s) = get_{A,B}(get_{S,A}(s))
\]

Setter of the composed lens:

\[
set_{S,B}(s,b) =
set_{S,A}(s,\ set_{A,B}(get_{S,A}(s),b))
\]

Step by step:

1. Extract part `A` from `S`.
2. Update part `B` inside `A`, producing `A'`.
3. Rebuild `S'` by placing `A'` into `S`.

**Neither `S` nor `A` is mutated in place.** Each inner setter's result feeds the outer layer's setter.

### A Three-Level Chain

Given:

```text
Lens<Order, Customer> ORDER_CUSTOMER
Lens<Customer, Address> CUSTOMER_ADDRESS
Lens<Address, String> ADDRESS_CITY
```

We get:

```java
Lens<Order, String> ORDER_CITY =
    ORDER_CUSTOMER
        .andThen(CUSTOMER_ADDRESS)
        .andThen(ADDRESS_CITY);
```

Usage:

```java
String oldCity = ORDER_CITY.get(order);

Order relocated = ORDER_CITY.set(
    order,
    "Da Nang"
);

Order standardized = ORDER_CITY.modify(
    relocated,
    city -> city.trim()
);
```

These snippets assume the value objects and lenses are defined; the complete program below demonstrates composition end to end.

## 12. Why Do Composed Lenses Preserve the Laws?

Consider two lawful lenses:

```text
L1 : Lens<S,A>
L2 : Lens<A,B>
L  = L1.andThen(L2) : Lens<S,B>
```

**Checking Get–Put:**

```text
L.set(s, L.get(s))

= L1.set(s, L2.set(L1.get(s), L2.get(L1.get(s))))

= L1.set(s, L1.get(s))        [Get–Put of L2]

= s                            [Get–Put of L1]
```

**Checking Put–Get:**

```text
L.get(L.set(s,b))

= L2.get(
    L1.get(
      L1.set(s, L2.set(L1.get(s), b))
    )
  )

= L2.get(L2.set(L1.get(s),b)) [Put–Get of L1]

= b                           [Put–Get of L2]
```

**Checking Put–Put:** when writing `b1` then `b2`, Put–Get of the outer lens ensures the second write reads back the updated inner structure, while Put–Put of both lenses erases `b1`'s effect. Therefore:

\[
L.set(L.set(s,b_1),b_2)
\simeq L.set(s,b_2)
\]

Conclusion: **composing lawful lenses yields a lawful lens** within the chosen pure value model.

### Conditions Behind the Proof

- Both lenses truly obey all three laws on valid values.
- Getters and setters have no external side effects that break substitution.
- The equivalence \(\simeq\) is consistent across the operations involved.
- No `null` gaps, mutable objects, or hidden validation failures make an update undefined.

**Matching generic types alone never guarantees lawful composition** if either component lens was already broken.

## 13. Deeply Nested Lenses Must Leave Unrelated Fields Alone

An update path:

```text
Order.customer.address.city
```

needs only to change `city` and rebuild objects along the path from `Order` to `city`. These fields:

```text
Order.orderId
Customer.customerId
Address.street
```

must stay unchanged by value.

Expected logic:

```java
Order after = ORDER_CITY.set(before, "Hue");

assert before.orderId().equals(after.orderId());
assert before.customer().customerId()
    .equals(after.customer().customerId());
assert before.customer().address().street()
    .equals(after.customer().address().street());
```

If a setter at any level **wipes `orderId` or alters `street`**, it can violate Get–Put/Put–Put or other business invariants. In Java, **lens laws do not express all domain rules automatically**; they protect read–write consistency on the focus, while value-object constructors remain responsible for invariants.

### Lenses Store a Path, Not a Specific Object

`ORDER_CITY` can be defined once as a constant:

```java
static final Lens<Order, String> ORDER_CITY = ...;
```

and then applied to many `Order`s:

```java
Order a2 = ORDER_CITY.set(orderA, "Hue");
Order b2 = ORDER_CITY.set(orderB, "Da Nang");
```

A lens does not "cache `orderA`'s city"; it is a **reusable read-and-rebuild rule** applicable to any valid `Order`.

## 14. Comparing `get`, `set`, `modify`, and `withX`

| Operation | Conceptual Signature | When to Use? |
| --- | --- | --- |
| `get` | `S -> A` | Only reading the focus |
| `set` | `(S,A) -> S` | Already have the new focus value |
| `modify` | `(S,(A->A)) -> S` | Updating based on the old focus |
| `withX` | `(S,X) -> S` or method on S | Directly updating one known field |
| `copy` | `S -> S` | Making a full copy per policy |
| collection `map` | `(F<A>,A->B) -> F<B>` | Transforming elements sharing the same role |
| `Optional.map` | `Optional<A> -> Optional<B>` | Transforming when a value is present |

Example of `modify`:

```java
Order refreshed = ORDER_CITY.modify(
    order,
    city -> city.trim().replace("  ", " ")
);
```

Key point: `modify` alters only **the focus**. If you must update multiple fields simultaneously to preserve a cross-field invariant, a named domain method such as `rescheduleDelivery(...)` often fits better than chaining separate lens sets.

## 15. Complete Java 8 Program: `LensLawDemo.java`

The program below is a self-contained lab with all imports and types included. It provides:

- `Lens<S,A>` with `get`, `set`, `modify`, and `andThen`.
- Three value objects—`Address`, `Customer`, and `Order`—with `private final` fields.
- Value-based `equals`/`hashCode` and `withX` methods returning new copies.
- Lenses for reading/updating at three levels plus the composed order-city lens.
- Law checks on both individual and composed lenses.
- Checks that the original copy is untouched and unrelated fields remain intact.
- An **unlawful lens** example caught by value comparison.
- Multiple generated test cases driven by `Random` with a fixed seed to broaden coverage.

Save as `LensLawDemo.java` and run with JDK 8+:

```text
javac LensLawDemo.java
java LensLawDemo
```

```java
import java.util.Locale;
import java.util.Objects;
import java.util.Random;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.UnaryOperator;

public final class LensLawDemo {

    // Monomorphic lens: reads A from S, writes A to build a new S.
    static final class Lens<S, A> {
        private final Function<S, A> getter;
        private final BiFunction<S, A, S> setter;

        private Lens(
            Function<S, A> getter,
            BiFunction<S, A, S> setter
        ) {
            this.getter = Objects.requireNonNull(
                getter, "getter"
            );
            this.setter = Objects.requireNonNull(
                setter, "setter"
            );
        }

        static <S, A> Lens<S, A> of(
            Function<S, A> getter,
            BiFunction<S, A, S> setter
        ) {
            return new Lens<>(getter, setter);
        }

        A get(S source) {
            return getter.apply(source);
        }

        S set(S source, A focus) {
            return setter.apply(source, focus);
        }

        S modify(
            S source,
            UnaryOperator<A> transform
        ) {
            Objects.requireNonNull(
                transform, "transform"
            );
            return set(
                source,
                transform.apply(get(source))
            );
        }

        <B> Lens<S, B> andThen(Lens<A, B> inner) {
            Objects.requireNonNull(inner, "inner");

            return Lens.of(
                source ->
                    inner.get(this.get(source)),

                (source, newPart) ->
                    this.set(
                        source,
                        inner.set(
                            this.get(source),
                            newPart
                        )
                    )
            );
        }
    }

    static final class Address {
        private final String street;
        private final String city;

        Address(String street, String city) {
            this.street = Objects.requireNonNull(
                street, "street"
            );
            this.city = Objects.requireNonNull(
                city, "city"
            );
        }

        String street() {
            return street;
        }

        String city() {
            return city;
        }

        Address withStreet(String newStreet) {
            return new Address(newStreet, city);
        }

        Address withCity(String newCity) {
            return new Address(street, newCity);
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Address)) return false;

            Address that = (Address) obj;

            return street.equals(that.street)
                && city.equals(that.city);
        }

        @Override
        public int hashCode() {
            return Objects.hash(street, city);
        }

        @Override
        public String toString() {
            return "Address{street=" + street
                + ", city=" + city + "}";
        }
    }

    static final class Customer {
        private final String customerId;
        private final Address address;

        Customer(
            String customerId,
            Address address
        ) {
            this.customerId = Objects.requireNonNull(
                customerId, "customerId"
            );
            this.address = Objects.requireNonNull(
                address, "address"
            );
        }

        String customerId() {
            return customerId;
        }

        Address address() {
            return address;
        }

        Customer withAddress(Address value) {
            return new Customer(customerId, value);
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Customer)) return false;

            Customer that = (Customer) obj;

            return customerId.equals(that.customerId)
                && address.equals(that.address);
        }

        @Override
        public int hashCode() {
            return Objects.hash(customerId, address);
        }

        @Override
        public String toString() {
            return "Customer{id=" + customerId
                + ", address=" + address + "}";
        }
    }

    static final class Order {
        private final String orderId;
        private final Customer customer;
        private final long totalCents;

        Order(
            String orderId,
            Customer customer,
            long totalCents
        ) {
            this.orderId = Objects.requireNonNull(
                orderId, "orderId"
            );
            this.customer = Objects.requireNonNull(
                customer, "customer"
            );
            this.totalCents = totalCents;
        }

        String orderId() {
            return orderId;
        }

        Customer customer() {
            return customer;
        }

        long totalCents() {
            return totalCents;
        }

        Order withCustomer(Customer value) {
            return new Order(
                orderId, value, totalCents
            );
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Order)) return false;

            Order that = (Order) obj;

            return totalCents == that.totalCents
                && orderId.equals(that.orderId)
                && customer.equals(that.customer);
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                orderId, customer, totalCents
            );
        }

        @Override
        public String toString() {
            return "Order{id=" + orderId
                + ", customer=" + customer
                + ", total=" + totalCents + "}";
        }
    }

    // Lenses for fields at each level.
    static final Lens<Address, String> CITY =
        Lens.of(
            Address::city,
            Address::withCity
        );

    static final Lens<Address, String> STREET =
        Lens.of(
            Address::street,
            Address::withStreet
        );

    static final Lens<Customer, Address>
        CUSTOMER_ADDRESS =
            Lens.of(
                Customer::address,
                Customer::withAddress
            );

    static final Lens<Order, Customer>
        ORDER_CUSTOMER =
            Lens.of(
                Order::customer,
                Order::withCustomer
            );

    // Composed for deep access:
    // Order -> Customer -> Address -> String(city).
    static final Lens<Order, String> ORDER_CITY =
        ORDER_CUSTOMER
            .andThen(CUSTOMER_ADDRESS)
            .andThen(CITY);

    static final Lens<Order, String> ORDER_STREET =
        ORDER_CUSTOMER
            .andThen(CUSTOMER_ADDRESS)
            .andThen(STREET);

    private static void assertEqualsValue(
        Object expected,
        Object actual,
        String message
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                message
                    + "\nexpected=" + expected
                    + "\nactual=" + actual
            );
        }
    }

    // Check laws by value equality, not by ==.
    private static <S, A> void checkLaws(
        String name,
        Lens<S, A> lens,
        S source,
        A first,
        A second
    ) {
        // Get–Put
        assertEqualsValue(
            source,
            lens.set(source, lens.get(source)),
            name + " violated Get–Put"
        );

        // Put–Get
        assertEqualsValue(
            first,
            lens.get(lens.set(source, first)),
            name + " violated Put–Get"
        );
        assertEqualsValue(
            second,
            lens.get(lens.set(source, second)),
            name + " violated Put–Get on second value"
        );

        // Put–Put
        assertEqualsValue(
            lens.set(source, second),
            lens.set(
                lens.set(source, first),
                second
            ),
            name + " violated Put–Put"
        );

        // modify(identity) follows from Get–Put.
        assertEqualsValue(
            source,
            lens.modify(source, value -> value),
            name + " violated modify(identity)"
        );
    }

    private static Address address(
        String street,
        String city
    ) {
        return new Address(street, city);
    }

    public static void main(String[] args) {
        Address home = address(
            "Trang Tien", "Hanoi"
        );
        Customer customer = new Customer(
            "CUS-1", home
        );
        Order original = new Order(
            "ORD-9", customer, 125_000L
        );

        checkLaws(
            "CITY", CITY,
            home,
            "Hue", "Da Nang"
        );

        checkLaws(
            "STREET", STREET,
            home,
            "Pho A", "Pho B"
        );

        checkLaws(
            "CUSTOMER_ADDRESS", CUSTOMER_ADDRESS,
            customer,
            address("Pho A", "Hue"),
            address("Pho B", "Da Nang")
        );

        checkLaws(
            "ORDER_CUSTOMER", ORDER_CUSTOMER,
            original,
            new Customer(
                "CUS-2", address("Pho A", "Hue")
            ),
            new Customer(
                "CUS-3", address("Pho B", "Da Nang")
            )
        );

        checkLaws(
            "ORDER_CITY", ORDER_CITY,
            original,
            "Hue", "Da Nang"
        );

        checkLaws(
            "ORDER_STREET", ORDER_STREET,
            original,
            "Pho A", "Pho B"
        );

        Order moved = ORDER_CITY.set(
            original, "Da Nang"
        );
        Order renamedStreet = ORDER_STREET.modify(
            moved,
            street -> street.toUpperCase(Locale.ROOT)
        );

        assertEqualsValue(
            "Hanoi",
            ORDER_CITY.get(original),
            "Original must remain unchanged"
        );

        assertEqualsValue(
            "Da Nang",
            ORDER_CITY.get(moved),
            "Updated city is wrong"
        );

        assertEqualsValue(
            "Da Nang",
            ORDER_CITY.get(renamedStreet),
            "Changing street must preserve city"
        );

        assertEqualsValue(
            "ORD-9",
            moved.orderId(),
            "Order ID changed unexpectedly"
        );

        assertEqualsValue(
            Long.valueOf(125_000L),
            Long.valueOf(moved.totalCents()),
            "Order total changed unexpectedly"
        );

        // Test across many generated focus values.
        Random random = new Random(20261207L);

        for (int i = 0; i < 200; i++) {
            String firstCity =
                "City-" + random.nextInt(1_000_000);
            String secondCity =
                "City-" + random.nextInt(1_000_000);

            checkLaws(
                "ORDER_CITY sample " + i,
                ORDER_CITY,
                original,
                firstCity,
                secondCity
            );
        }

        // An unlawful getter/setter pair: accidentally wipes street.
        Lens<Address, String> badCity = Lens.of(
            Address::city,
            (source, newCity) ->
                new Address("", newCity)
        );

        boolean detectedBadLens =
            !badCity.set(
                home,
                badCity.get(home)
            ).equals(home);

        if (!detectedBadLens) {
            throw new AssertionError(
                "Bad lens was not detected"
            );
        }

        System.out.println("Original: " + original);
        System.out.println("Moved: " + moved);
        System.out.println(
            "Renamed street: " + renamedStreet
        );
        System.out.println(
            "Lens laws passed: 6 named lenses"
                + " + 200 generated samples"
        );
        System.out.println(
            "Invalid lens detected by Get–Put"
        );
    }
}
```

### Explaining the Output

- `ORDER_CITY.get(original)` returns `"Hanoi"`.
- `ORDER_CITY.set(original, "Da Nang")` produces a new `Order` with changed city while keeping **`orderId` and `totalCents` untouched**.
- `ORDER_STREET.modify` changes `street` on a new `Order` without altering `city`.
- The same `ORDER_CITY` runs across many generated focus strings from a fixed seed.
- `checkLaws` uses `Objects.equals`, testing by **`Order`/`Customer`/`Address` value equality**.
- `badCity` shows why a **well-typed yet unlawful** getter/setter pair does not deserve to be called a well-behaved lens.

**Do not claim this constitutes a formal proof.** The suite checks chosen cases and finitely many generated samples. For large data models, add property-based testing with valid-domain generators and counterexample *shrinking*.

### Which Parts of the Code Are Pure?

Here `get`, `set`, `withX`, and `modify` with pure callbacks operate solely on stable value objects. Meanwhile, `main` uses `Random`, prints to the console, and throws `AssertionError` as a test runner. **Side effects in the test runner do not turn value updates into external mutations.**

## 16. Checking the Three Laws Does Not Replace Checking Invariants

Suppose `Order` enforces business invariants:

```text
totalCents >= 0
orderId non-blank
shippingAddress valid for delivery region
```

A `city` lens can obey every get/set equation and still produce an updated order that **is no longer deliverable**. The three lens laws govern **read–write consistency on the focus**, not cross-field business rules.

A design may need:

```text
set city (pure structural transformation)
   ->
validate shipping policy (Result/Validation)
   ->
commit at boundary if valid
```

If focuses are restricted to valid cities, use a **validated `DeliveryCity` type** rather than a raw `String`. When every `DeliveryCity` is valid for `Address`, Put–Get is cleaner to state; if validity also depends on `Order` or an external service, **a standalone `DeliveryCity` type cannot enforce that alone**.

### Multi-Field Constraints

If changing `city` must simultaneously update `postalCode` per addressing rules, a lens focused solely on `city` can become inappropriate:

```text
set(city="Hue")
    -> also updates postalCode based on city
```

Modifying extra fields outside the focus can break Get–Put, Put–Put, or laws of other lenses.

Instead, you can:

1. Focus on a **whole `PostalAddress`** as one valid value object.
2. Use a **domain method** `changeDeliveryAddress(...)` that validates and returns `Result<Order,Error>`.
3. Group interdependent fields into a **small invariant-holding structure** rather than pretending they are independent.

**Lenses do not replace domain invariant design.**

## 17. Nulls: Total Lenses Have No Automatic Null-Handling Rule

Suppose:

```java
final class Customer {
    private final Address address; // Possibly null in legacy data.
}
```

If you define:

```java
Lens<Customer, String> city = Lens.of(
    c -> c.address().city(),
    (c, value) -> c.withAddress(
        c.address().withCity(value)
    )
);
```

then getter/setter can throw `NullPointerException` for customers lacking an address. That is **not a total lens over all `Customer`s in the model** because not every source has a `city` to read.

Do not "patch over" missing data by fabricating a default `Address` inside `get` and calling it lawful. Decide explicitly:

- **Address is required:** fix the model/invariant so every valid `Customer` has a non-null `Address`.
- **Address is optional:** use an optic suited for optional focuses (*optional optic*) or model **`Optional<Address>` as the whole field** so a lens focuses on `Optional<Address>` as an atomic value.
- **Missing address is invalid data:** fail via validation or `Result` instead of inventing fake values.

### A Lens Focusing on `Optional<Address>` Is Valid in the Right Domain

If the model stores:

```java
private final Optional<Address> address;
```

and the setter writes an entire `Optional<Address>`:

```text
Lens<Customer, Optional<Address>>
```

the lens remains **total**: focus `A` is an `Optional<Address>`, always present as either `Optional.empty()` or `Optional.of(...)`.

This **differs** from forcing:

```text
Lens<Customer, Address>
```

when `Address` may be absent; the latter lacks a total `get : Customer -> Address` for all customers.

**Do not confuse "a lens whose focus is an `Optional`" with "an optic reaching a possibly absent focus".**

## 18. Optional Optics: A Focus That May Not Exist

An access path that might find no element:

```text
Customer -> maybe Address
```

Its abstract signatures are often shown as:

```text
getOption : S -> Optional<A>
set       : (S,A) -> S
```

Yet that pair of signatures **does not determine every law**: when the focus is **absent**, what should `set` do? Ignore, insert, fail, or construct a parent object? Different choices yield different optics and contracts.

An *optional optic* typically expresses:

- If the focus exists, read and update it.
- If the focus is absent, updating may **do nothing** or follow a library-defined rule.
- Laws for absent cases differ from total-lens laws; Put–Get does not hold universally as when a field always exists.

For instance, an empty `List` has no first element; a "first-element lens" **has no total getter** across all `List<T>`.

### Do Not Compose `Optional` Ad Hoc and Assume Laws Still Hold

```java
Optional<Address> maybeAddress = customer.address();

Optional<String> city =
    maybeAddress.map(Address::city);
```

makes optional reads easy. Yet `setCity("Hue")` on an addressless customer demands a **product policy**: skip it, or create a new address with which street? There is no single universal answer.

## 19. Prisms and Traversals: Choosing the Right Optic

A lens focuses on **exactly one part that always exists**. Other optics generalize access patterns:

| Concept | Expected Focus | Example |
| --- | --- | --- |
| **Lens** | Exactly one focus for every valid source | `Order.customer.address.city` when every level is required |
| **Prism** | One variant that may or may not match | `Success` branch in `Result<Success,Error>` |
| **Optional optic** | Zero or one focus, possibly absent | Element at index 3 of a list that may be shorter |
| **Traversal** | Zero, one, or many focuses | Every `OrderLine.quantity` in a list |
| **Iso** | Invertible two-way mapping satisfying isomorphism laws | Two representations of the same value |

*Prism* example on a sum type:

```text
PaymentResult =
    Approved(receipt)
  | Declined(error)
```

You cannot write a total getter `PaymentResult -> Receipt` because `Declined` has no receipt. A prism can **extract `Receipt` when matching `Approved`** and **construct an `Approved` branch from a `Receipt`**.

*Traversal* example:

```text
Order.lines[*].quantity
```

The focus is **many quantities** in the list, not a single `A`. A `Lens<Order,List<Line>>` can still focus on **the whole list**, yet it is not equivalent to a traversal focusing on **each individual `Line`**.

### Choosing by Focus Cardinality

```mermaid
flowchart TD
    A["Need to read/update part of data"] --> B{"Does the focus always exist?"}
    B -->|Yes| C{"Is there exactly one focus?"}
    C -->|Yes| D["Lens"]
    C -->|No| E["Traversal or collection operation"]
    B -->|No| F{"At most one focus?"}
    F -->|Yes| G["Optional optic / Prism per structure"]
    F -->|No| H["Traversal"]
```

The goal is not memorizing the entire zoo of optics, but **never using a total lens where reading is partial**.

## 20. Lists and Indices: Why Index Lenses Require Care

To update the `i`-th element of a list:

```java
List<String> items = Arrays.asList("A", "B", "C");
```

An immutable setter for a valid index:

```java
static <T> List<T> replaceAt(
    List<T> items,
    int index,
    T replacement
) {
    List<T> copy = new ArrayList<>(items);
    copy.set(index, replacement);
    return Collections.unmodifiableList(copy);
}
```

For `index=1`, `get` reads `"B"` and `set` produces `["A","X","C"]`. For `index=7`, `items.get(7)` throws `IndexOutOfBoundsException`.

Hence:

```text
Lens<List<T>,T> at(7)
```

is not a total lens over **all** lists. You can restrict laws to the narrow domain of **lists of length > 7** under length-preserving updates, or use an optional optic.

### Would an "Auto-Growing" Setter Save Put–Get?

A setter could pad empty slots to insert index 7. Still, the getter on an empty list cannot return `T`, so Get–Put fails for **all** sources while `get` reads index 7.

Never claim a setter handling any index turns the pair into a total lens automatically.

### Never Mutate the Source Inside `replaceAt`

If you write:

```java
items.set(index, replacement);
return items;
```

aliases of `items` see the changed contents. That violates this lesson's immutability goal even if some final outputs appear right.

## 21. Map Keys and Possibly Absent Focuses

Suppose:

```java
Map<String, Product> products;
```

A key `"BOOK-1"` may or may not exist. Lookup:

```java
Product product = products.get("BOOK-1");
```

returns `null` when absent (and is ambiguous if the map permits storing `null` values).

Do not assume:

```text
Lens<Map<String,Product>,Product>
```

for arbitrary keys, because there is no `Product` for the getter to return when the key is missing.

However, a lens **focusing on an optional value** can be designed with an explicit policy:

```text
Lens<Map<K,V>,Optional<V>>
```

over maps disallowing `null` values, where `get` returns `Optional.ofNullable(map.get(k))` and `set` handles:

- `Optional.of(v)` → copy of Map with `key = v`.
- `Optional.empty()` → copy of Map without `key`.

Designed carefully and compared under **map equality**, this can satisfy the laws over that domain. Make sure `set(..., Optional.empty())` and `get` **agree on non-existence semantics**, never mixing **absent key** with **key mapped to null**.

### Do Not Forget Map Type and Iteration Order

Copying via `new HashMap<>(source)` can alter encounter order if prior code relied on `LinkedHashMap`. If iteration order is part of the API contract, that is a significant change **outside the lens laws**. Read–write laws alone do not prove every map replacement preserves API equivalence.

## 22. `Result` Fits When Updates Can Fail

A standard lens:

```text
set : (S,A) -> S
```

has no business-failure branch in its return type. Yet updating a shipping address can be rejected:

```text
changeCity : (Order, String) -> Result<Order,DeliveryError>
```

Example:

```java
static Result<Order, DeliveryError> changeCity(
    Order order,
    String city
) {
    // validate city against policy and provided snapshot
    // then return Ok(ORDER_CITY.set(order, validCity))
    // or Err(DeliveryError).
}
```

`Result` and `DeliveryError` here are illustrative placeholder types; Java 8 has no built-in `Result<T,E>`.

**Do not force total-lens laws onto a `Result` that can return `Err`** without modeling *partial/effectful optics* and defining matching laws. A fallible update does not share the same contract as a total `set` always returning `S`.

### Clearer Business Orchestration

```text
Request payload
  -> parse / normalize
  -> validate -> Result<ValidCity, Error>
  -> map(valid -> ORDER_CITY.set(order, valid))
  -> boundary commits transaction when Ok
```

The lens handles only **replacing the focus inside the structure**, not authorization, databases, shipping rules, or rollbacks.

## 23. Value Normalization: A Common Put–Get Pitfall

An anti-pattern:

```java
Lens<Address, String> normalizedCity = Lens.of(
    Address::city,
    (addr, city) ->
        addr.withCity(city.trim().toUpperCase(Locale.ROOT))
);
```

Given `"  Hue  "`, reading back after writing returns `"HUE"` instead of `"  Hue  "`. Put–Get fails under `String.equals`.

A cleaner approach:

```java
static String normalizeCity(String raw) {
    return raw.trim().toUpperCase(Locale.ROOT);
}

String city = normalizeCity(userInput);
Address updated = CITY.set(address, city);
```

Now the lens writes the exact normalized `city` passed to it. If every `Address.city` must be valid, constructors or a `City` type can enforce the invariant.

### What If Only Specific Input Values Are Allowed?

Separate **raw input** from **domain value**:

```text
String rawCity
  -> parse / normalize / validate
  -> valid CityValue
  -> Lens<Address,CityValue>.set
```

Then the lens's focus type reflects the **valid domain**, and laws are stated over that domain.

**Do not hide important business rules inside a generic-looking setter.**

## 24. Purity and Deep Immutability Matter More Than `final` Syntax

A class:

```java
final class Profile {
    final List<String> tags;

    Profile(List<String> tags) {
        this.tags = tags;
    }
}
```

is not deeply immutable: callers can still mutate `tags`. A lens focusing on `tags` can hand back a mutable reference, giving `get` callers a **backdoor to mutate**:

```java
List<String> values = TAGS.get(profile);
values.add("admin"); // If list is mutable, source changes.
```

That is a serious vulnerability when `tags` governs access permissions.

A safer Java 8 design:

```java
this.tags = Collections.unmodifiableList(
    new ArrayList<>(tags)
);
```

With immutable `String` elements, a structural snapshot suffices here. With mutable elements, **copy or redesign for deep immutability**.

### The Risk of Getters Returning Live References

Even when a setter returns a new object, if a getter returns a component **mutable directly**, the pipeline ceases to behave like an immutable value model. Lens law tests checking `equals` at one point in time can miss mutations performed **after** `get` returns.

**Check the immutability of focus `A` too**, not just source `S`.

## 25. Lens Laws and Equivalence Comparison

Testing laws requires a meaningful equivalence relation:

```text
a ≃ b
```

In Java, three common approaches exist:

1. **Value equality**: `.equals(...)` properly paired with `hashCode`, suited for DTOs and value objects.
2. **Structural comparison**: checking key fields or using object-graph assertion helpers.
3. **Domain equivalence**: two distinct representations treated as identical business states under a documented rule.

Object reference `==` is usually **too strict** for immutable lens laws: setters legitimately allocate new objects with identical values.

Conversely, a flawed `.equals` comparing only `orderId` while ignoring `address` lets lens bugs **slip past tests**. Therefore:

- Implement `equals` faithfully per published value semantics.
- Add explicit checks on unrelated fields during updates.
- Remember nullability, collection order, and invariant-bearing fields.
- Test identity only when identity is genuinely part of the contract.

**A good law test needs a comparison strong enough to detect any discrepancy users care about.**

## 26. Performance: Path Copying Without Necessarily Copying Everything

A three-level immutable update creates:

```text
Address' = new Address(oldStreet, newCity)
Customer'= new Customer(oldId, Address')
Order'   = new Order(oldOrderId, Customer', oldTotal)
```

There is no need to copy every unrelated object in the system.

Diagram:

```mermaid
flowchart LR
    O["Original Order"] --> C["Original Customer"]
    C --> A["Original Address"]
    O2["New Order"] --> C2["New Customer"]
    C2 --> A2["New Address"]
    A --> Shared["Other immutable values"]
    A2 --> Shared
```

This illustrates **structural sharing**: **immutable and unchanged** parts can be shared rather than deep-copied. Because `Address` holds `String`s, unchanged strings can be referenced by both versions.

Still:

- Each update allocates several new objects, adding allocation/GC pressure.
- Object count depends on **path depth** and how `withX` types are structured.
- If a getter/setter deep-copies a huge collection, cost spikes sharply.
- Chaining several `modify` calls creates intermediate versions.
- Lenses themselves **do not** turn collections into persistent vectors/maps; that requires appropriate data structures or libraries.

### A Simple Cost Model

If the focus path has depth \(d\) and each layer allocates one new node, path allocation scales roughly as:

\[
Allocation_{\text{path}} = O(d)
\]

However, if an intermediate setter copies an \(n\)-element `ArrayList`, update cost can be:

\[
T_{\text{copy list}} = O(n)
\]

Do not apply \(O(d)\) blindly just because lenses are used; check **what every setter actually does**.

## 27. Safe vs. Unsafe Structural Sharing

**Safe sharing** when shared parts are **immutable**:

```java
Address originalAddress = ...;
Customer originalCustomer =
    new Customer("C1", originalAddress);

Customer renamedCustomer =
    originalCustomer.withAddress(
        originalAddress.withCity("Hue")
    );
```

Unchanged `String`s can share references; nobody mutates a `String`'s contents.

**Dangerous sharing** when source or focus holds mutable objects:

```java
List<String> sharedTags = new ArrayList<>();
Profile a = new Profile(sharedTags);
Profile b = a.withOtherField("value");
```

If `a` and `b` hold the exact same mutable `sharedTags`, modifying the list from one side alters both versions. That breaks the expected immutable snapshot model.

### Lenses Cannot Fix a Mutable Data Model

No clever `Lens.of(...)` turns a shared mutable `List` into an immutable one. Fix **ownership, defensive copying, and data types** before relying on lens laws.

## 28. Immutable Updates and Concurrency

In an application with shared state, an **immutable snapshot value** can live inside an `AtomicReference`:

```java
AtomicReference<Order> state =
    new AtomicReference<>(initialOrder);

state.updateAndGet(current ->
    ORDER_CITY.set(current, "Hue")
);
```

This snippet uses Java 8's `AtomicReference.updateAndGet`, with `Order` and `ORDER_CITY` from the demo program.

**Key point:** `AtomicReference` is the **mutable state boundary**; `ORDER_CITY.set` can be a pure calculation yielding a new value. Together they support atomic updates on **one reference**, yet do not provide database transactions or coordinate multiple independent state variables.

### Update Functions Can Run More Than Once

CAS/update APIs can re-evaluate callbacks under contention:

```java
state.updateAndGet(current -> {
    sendEmail(); // STRONGLY DISCOURAGED
    return ORDER_CITY.set(current, "Hue");
});
```

`sendEmail()` is an illustrative side effect. If the callback retries, the email can be sent multiple times even though the final value updates once.

Prefer:

```java
state.updateAndGet(current ->
    ORDER_CITY.set(current, "Hue")
);
```

and handle side effects in an orchestration step designed with idempotency/outbox patterns or appropriate policies.

**CAS updaters must be safe to re-run.** That is a practical advantage of pure updates, not a reason to put I/O inside callbacks.

## 29. Lenses and Database Data

Updating:

```java
Order changed = ORDER_CITY.set(
    orderSnapshot, "Hue"
);
```

creates only **a new in-memory object**. It does **not** update the `orders` or `addresses` tables.

In a database-backed workflow:

```text
load Order snapshot
    -> pure lens update
    -> validate updated Order
    -> persist with expected version / transaction
```

Factors to weigh:

- The snapshot may already be stale by write time.
- Could concurrent commands edit the same `Order`?
- Is optimistic locking or database compare-and-set needed?
- If changing city must update postal codes, who enforces that invariant?
- At what step do auditing, authorization, and side effects execute?
- If persistence fails, the new in-memory `Order` is not the committed truth.

### Transactions Are Not a Lens's Job

`Lens<S,A>` separates **data transformation rules** from **how state is read/written**, yet does not determine isolation levels, retries, outbox patterns, or idempotency. Those belong to application services and adapters.

## 30. Java `record`s, Builders, and Lens Libraries: Picking the Right Tool

In Java 16+, data can be modeled with:

```java
record Address(String street, String city) {
    Address withCity(String value) {
        return new Address(street, value);
    }
}
```

`record` auto-generates accessors, `equals`, `hashCode`, and `toString` from components, yet:

- **Does not auto-generate `withCity`.**
- **Does not auto-generate lenses.**
- If a component is a mutable `List`, the record is still **not deeply immutable**.
- Constructors, invariants, and copy policies still need checks.

In Java 8, a `final class` with validating constructors and `withX` is standard.

| Approach | Strengths | Limitations |
| --- | --- | --- |
| Manual `withX` | Clear, simple, minimal abstraction | Repeated nesting for deep updates |
| Copy constructor / builder | Handy for creating multi-field objects | Multi-level updates still verbose |
| Handcrafted lens | Teaches laws, reuses get/set/modify/compose | Adds generics, laws must be tested manually |
| Optics library | Provides lens/prism/traversal and tooling | Learning curve, external dependency |
| Persistent collections | Structural sharing, efficient collection edits | Must choose matching API/structure |
| Named domain methods | Makes cross-field invariants explicit | Not generic across arbitrary paths |

**Selection guideline:** for one simple update, use `withX`. With many deep paths and reusable operations, lenses curb duplication. When updates involve validation or cross-field effects, named domain methods and `Result` usually state intent more faithfully.

## 31. Do Two Different Lenses Commute?

Suppose:

```text
CITY   : Lens<Address,String>
STREET : Lens<Address,String>
```

On an `Address` with two independent fields, we can reason:

```java
Address left = STREET.set(
    CITY.set(address, "Hue"),
    "Pho B"
);

Address right = CITY.set(
    STREET.set(address, "Pho B"),
    "Hue"
);
```

Both results match by value because each setter alters only **its own field** and preserves the other.

Yet that is an **extra property of two disjoint focuses** (*disjointness*), **not one of the three laws of a single lens**.

### When Focuses Overlap

Consider:

```text
CUSTOMER_ADDRESS : Lens<Customer,Address>
CUSTOMER_CITY    : Lens<Customer,String>
```

One lens focuses on the whole `Address`, the other on `city` **inside `Address`**. Changing `city` first and then setting an old `Address` via `CUSTOMER_ADDRESS` overwrites the new city.

```text
setCity("Hue")
    -> setAddress(oldAddress)
    -> city reverts to old value
```

Reordering those two operations changes the result. **Never assume every pair of composed lenses commutes.**

### Lenses Do Not Solve Concurrent Updates Automatically

If two threads update two different fields after reading the **same old snapshot** and overwrite the shared object without coordination, the later write can clobber the earlier one. You still need CAS, transactions, or rule-based merging; immutable snapshots stabilize reads, without preventing **lost updates**.

## 32. A Responsible Lens Design Process

Follow this order when designing a domain lens:

1. **Define source `S`:** which structure behaves as a value object?
2. **Define focus `A`:** is `A` present exactly once for **every valid `S`**?
3. **Specify equality:** value equality, structural equality, or a domain equivalence?
4. **Write getter:** reads `A` without mutating or calling I/O?
5. **Write setter:** builds a new `S` with the supplied focus while keeping other fields?
6. **Check input domain:** `null`s, blanks, range limits, multi-field constraints?
7. **Test the three laws:** Get–Put, Put–Get, Put–Put across many `S`, `A₁`, `A₂`.
8. **Verify source immutability:** after `set`/`modify`, do original and aliases stay intact?
9. **Test composition:** do composed deep lenses from `Lens<S,A>` and `Lens<A,B>` still pass the laws?
10. **Check performance:** does any setter copy huge collections unnecessarily?
11. **Check thread safety:** are `modify` and CAS callbacks side-effect-free on retry?
12. **Identify boundaries:** what validation, I/O, or transactions sit outside the lens?

```mermaid
flowchart TD
    A["Choose source S and focus A"] --> B{"Does focus always exist?"}
    B -->|No| X["Pick Optional/Prism/Traversal or revise model"]
    B -->|Yes| C["Write pure getter and setter"]
    C --> D["Test Get–Put, Put–Get, Put–Put"]
    D --> E{"Laws pass?"}
    E -->|No| F["Fix setter/getter/invariant"]
    F --> D
    E -->|Yes| G["Test composition + immutable source"]
    G --> H["Assess performance and I/O boundaries"]
```

**Pragmatic rule:** when an operation carries a business verb like `approvePayment`, `reserveStock`, or `changeDeliveryRegion`, avoid forcing all of it into `lens.set`—the name `set` hides business preconditions, failures, and side effects.

## 33. Testing Laws with Examples and Property-Based Testing

An example test checks one source and two focuses:

```java
Address start = new Address("Pho A", "Hanoi");

Address same = CITY.set(
    start, CITY.get(start)
);

if (!same.equals(start)) {
    throw new AssertionError("Get–Put failed");
}
```

That verifies one case, **not all inputs**.

For broad coverage, generate many values **valid under model invariants**:

```text
S = Addresses with non-null street/city
A = Strings representing cities in the valid domain

For every generated source:
  check Get–Put.

For every generated source and focus:
  check Put–Get.

For every generated source and pair of focuses:
  check Put–Put.
```

When a property fails, use *shrinking* to minimize the counterexample: fewer differing fields, shorter strings, smaller collections.

### Purposeful Law-Test Matrix

| Source | Focus Write 1 | Focus Write 2 | Law to Watch |
| --- | --- | --- | --- |
| `("A","Hanoi")` | `"Hue"` | `"Da Nang"` | All three |
| `("","")` if domain permits | `""` | `"Hue"` | Preserving other fields |
| `("A","  Hue  ")` | `" Hue "` | `"Hue"` | Hidden normalization in setter? |
| `("A","Hanoi")` | `"Hanoi"` | `"Hanoi"` | Re-writing identical focus |
| Record with related fields | Valid focus | Different focus | Put–Put and invariants |
| Focus is nested immutable object | `A₁` | `A₂` | Deep immutability, equality |
| 3-level composed lens | `"Hue"` | `"Da Nang"` | Laws hold after composition |

### Do Not Generate Arbitrary Invalid Objects

If `Address` forbids `null`, a generator feeding `null` for `city` causing an exception **does not prove the lens breaks its laws on the defined domain**. To test `null`, first ask: is `null` a valid value of `A`?

Similarly, if the domain uses `NonEmptyCity` instead of `String`, generators must produce valid `NonEmptyCity` instances. **Domain boundaries** are part of the law definition, not a random-testing afterthought.

### Do Not Confuse Law Tests with Business Tests

A perfectly lawful `CITY` lens can still set a city the carrier does not serve. Law tests verify the **get/set mechanics**; business tests verify **delivery policies**. Both are needed when real constraints exist.

## 34. Practice Exercises with Solutions

### Exercise 1. Identify Source and Focus

Given:

```text
Order.customer.address.city
```

When using a lens to read/update `city` directly from `Order`, what are `S` and `A`?

**Solution:** `S = Order`, `A = String` if city is represented as `String`. The lens is `Lens<Order,String>`, not `Lens<Address,Address>`.

### Exercise 2. Write the Three Operation Signatures

Fill in the types for `get`, `set`, and `modify` on `Lens<Person,Address>`.

**Solution:**

```text
get    : Person -> Address
set    : (Person, Address) -> Person
modify : (Person, Address -> Address) -> Person
```

The setter returns a new `Person`, not `void`.

### Exercise 3. Checking Get–Put

Given `Address(street="A", city="Hanoi")`, write back `CITY.get(address)` via `CITY.set`.

**Solution:** The result must **equal `address` by value**. If `street` disappears, Get–Put is violated.

### Exercise 4. Checking Put–Get

Given:

```java
Address after = CITY.set(address, "Hue");
```

What must hold?

**Solution:** `CITY.get(after).equals("Hue")` is `true` for a valid focus. The original need not share object reference identity with `after`.

### Exercise 5. Checking Put–Put

Given:

```java
Address left =
    CITY.set(CITY.set(address, "Hue"), "Da Nang");

Address right =
    CITY.set(address, "Da Nang");
```

**Solution:** `left.equals(right)` must be `true`; writing `"Hue"` first leaves no observable trace outside the focus.

### Exercise 6. Spot the Law Broken by Hidden Normalization

Setter:

```java
Address setCity(Address src, String text) {
    return src.withCity(text.trim());
}
```

Getter returns `city` verbatim.

**Solution:** Put–Get fails for focus `" Hue "`: reading back gives `"Hue"`, differing from what was written. Normalize before calling the lens or use a pre-normalized focus type.

### Exercise 7. Setter Clears Another Field

```java
Address badSet(Address src, String newCity) {
    return new Address("", newCity);
}
```

**Solution:** Get–Put fails whenever `src.street` is non-empty. The non-focus field `street` must be preserved.

### Exercise 8. Setter Increments an Update Counter

`Address` adds `updateCount`, and the city setter increments it on every call.

**Solution:** Put–Put fails if `updateCount` is part of observable value equality: writing twice yields count + 2, once yields + 1. History tracking belongs as a separate effect outside the lens.

### Exercise 9. Implement `modify` from `get` and `set`

**Solution:**

```java
S modify(S source, UnaryOperator<A> change) {
    return set(source, change.apply(get(source)));
}
```

Conceptual code inside generic `Lens<S,A>`. With a pure lambda and lawful lens, `modify(source, x -> x)` preserves source value.

### Exercise 10. Compose Two Lenses

Given:

```text
CUSTOMER_ADDRESS : Lens<Customer,Address>
ADDRESS_CITY     : Lens<Address,String>
```

Build `CUSTOMER_CITY`.

**Solution:**

```java
Lens<Customer, String> CUSTOMER_CITY =
    CUSTOMER_ADDRESS.andThen(ADDRESS_CITY);
```

Composed focus is `String`; source remains `Customer`.

### Exercise 11. Compose Three Levels

Given `ORDER_CUSTOMER`, `CUSTOMER_ADDRESS`, and `ADDRESS_CITY`, build the path to `city`.

**Solution:**

```java
Lens<Order, String> ORDER_CITY =
    ORDER_CUSTOMER
        .andThen(CUSTOMER_ADDRESS)
        .andThen(ADDRESS_CITY);
```

Order goes **outside-in**; you cannot put `ADDRESS_CITY` first because types would not align.

### Exercise 12. Does Updating Mutate the Source?

```java
Order next = ORDER_CITY.set(order, "Hue");
```

What checks should you propose?

**Solution:** `ORDER_CITY.get(order)` still returns the old city; `ORDER_CITY.get(next)` returns `"Hue"`; unrelated fields in `Order` keep their original values. Immutable lenses do not require `order == next`.

### Exercise 13. How Does `Optional<Address>` Differ from an Optional Optic?

A customer has field `Optional<Address> address`.

**Solution:** `Lens<Customer,Optional<Address>>` can be a total lens focusing on the **`Optional` value itself**; `Lens<Customer,Address>` is not total when `address` is empty. Focusing on `Address` only if present requires an optional optic or a different policy.

### Exercise 14. Indexed Getter on a `List`

Is a lens reading element 5 of `List<String>` total over all lists?

**Solution:** No; lists shorter than 6 elements lack that item. Restrict the domain to sufficiently long lists or use an optional optic.

### Exercise 15. Is Updating Every Element a Single Lens?

Suppose we want to increment every `quantity` in `Order.lines`.

**Solution:** This focuses on **multiple elements**, matching `map`/traversals; `Lens<Order,List<Line>>` focuses only on the **entire list** as one value.

### Exercise 16. Which Optic Suits a Sum Type?

Type:

```text
Result<T,E> = Ok(T) | Err(E)
```

Focus on `T` only when the `Result` is `Ok`.

**Solution:** `Ok` is a **variant** that may or may not match. A prism (or matching optic) fits better than a total `Lens<Result<T,E>,T>` because `Err` has no `T`.

### Exercise 17. Is `final List` Deeply Immutable?

```java
final List<String> tags = externalList;
```

**Solution:** No. The variable cannot be reassigned, yet list contents can still change via aliases. Defensive copying and unmodifiable snapshots are needed; mutable elements need deeper handling.

### Exercise 18. Is `Collections.unmodifiableList` Always a Snapshot?

**Solution:** No. `unmodifiableList(original)` is a view blocking writes through the wrapper, while mutations to `original` remain visible. A structural snapshot can be built via `unmodifiableList(new ArrayList<>(original))`.

### Exercise 19. `equals` vs. `==` When Checking Laws

For a setter creating a new object with identical contents, `==` can be false.

**Solution:** Check laws under properly designed **value equality**, usually `.equals`. If object identity matters to callers, evaluate it separately at the API layer.

### Exercise 20. Do Two Independent Lenses Always Commute?

`CITY` and `STREET` on two independent fields of `Address` can be applied in either order. Does that hold for every pair of lenses?

**Solution:** No. With overlapping focuses like `CUSTOMER_ADDRESS` and `CUSTOMER_CITY`, writing an old `Address` after setting `city` overwrites the city. Single-lens laws **never automatically prove** commutativity across lens pairs.

### Exercise 21. Where Does `Result` Fit in an Update Flow?

A user enters a city invalid under shipping policy.

**Solution:** Parse/validate in a function returning `Result<ValidCity,Error>`, then `map` into `ORDER_CITY.set` with the valid value. A lens should neither touch the DB nor silently mutate invalid data.

### Exercise 22. Can `AtomicReference.updateAndGet` Run Its Callback Multiple Times?

**Solution:** Yes, under CAS contention. Therefore update callbacks must be retry-safe; never send emails or increment external counters inside them. Pure lens sets fit well here.

### Exercise 23. Does a Lens Automatically Optimize Structural Copying?

A list-element lens setter calls `new ArrayList<>(list)` every time.

**Solution:** No. A lens is a read/write abstraction; performance depends on the setter's implementation. List copying costs \(O(n)\), whereas persistent structures can optimize updates with structural sharing.

### Exercise 24. Benefits of Lenses vs. `withX`

When a program has only one flat field updated in one spot, are lenses strictly better?

**Solution:** No. `withX` can be clearer with less abstraction. Lenses earn their keep when deep paths multiply, get reused, compose, and benefit from law testing once across many call sites.

### Exercise 25. Why Can `set` Not Be Treated as a Transaction?

```java
Order next = ORDER_CITY.set(snapshot, "Hue");
```

**Solution:** It only computes a new value in RAM; the database may already have changed. Persisting requires version/transaction control, authorization, and contract-compliant retries.

### Exercise 26. Fixing an Asymmetric Getter/Setter Lens

Getter:

```java
String getCity(Address a) {
    return a.city().toLowerCase(Locale.ROOT);
}
```

Setter:

```java
Address setCity(Address a, String city) {
    return a.withCity(city);
}
```

**Solution:** Put–Get fails on `"HUE"` because the getter lowercases it. If normalization is needed, enforce invariants in the model / `CityValue` or move normalization outside the lens.

### Exercise 27. Updating City Then Street via `modify`

Apply both updates starting from the same `Order` without mutating the original.

**Solution:**

```java
Order updated = ORDER_CITY.set(
    original, "Hue"
);

updated = ORDER_STREET.modify(
    updated,
    oldStreet -> oldStreet.trim()
);
```

Reassigning the local variable `updated` **does not** mutate `original`. If two updates target independent focuses, reorganization is possible as long as the contract holds.

### Exercise 28. Which Test Catches a Setter Zeroing Out Total Price?

An `Order.withCustomer` implementation sets `totalCents=0` on every call.

**Solution:** Get–Put on `ORDER_CUSTOMER` with a non-zero-total source fails, provided `Order.equals` checks `totalCents`. Add direct assertions on unrelated fields so faults in `equals` itself cannot hide the bug.

## 35. Common Misconceptions

| Misconception | Accurate Analysis |
| --- | --- |
| "Any getter/setter pair is a lens." | Requires read–write laws and a well-defined domain. |
| "A lens is a pointer to a field." | A lens represents composable read and rebuild functions. |
| "`set` must mutate the old object." | In immutable lenses, `set` returns a new `S`; source stays untouched. |
| "Get–Put requires `==`." | Usually checked with value equivalence, not reference identity. |
| "Get–Put and Put–Get are the same law." | One writes back what was read; the other reads back what was written. |
| "Put–Put means writing twice is always identical." | The later write must erase the earlier write's effect **on the focus and related observations**. |
| "Setters may normalize inputs arbitrarily." | Put–Get can fail; separate normalization and validation. |
| "Matching generic types guarantees lawful composition." | Every component lens must still obey the laws. |
| "Every nested field supports a total lens." | Possibly absent fields need optional optics or stricter model invariants. |
| "Any list-index lens is total." | Out-of-bounds indices lack valid getters. |
| "An `Optional` field and an optional optic are identical." | Total focus on `Optional<A>` differs from a possibly missing focus `A`. |
| "A traversal is a lens for one field." | Traversals target many elements; lenses target exactly one. |
| "`final` ensures deep immutability." | Mutable nested objects can still change via aliases. |
| "`record` auto-generates lenses." | Records generate neither lenses nor withers. |
| "Lenses automatically yield optimal persistent collections." | Cost depends on setters and underlying data structures. |
| "An in-memory snapshot is always current DB truth." | Writes still need transactions, versioning, and conditional updates. |
| "A CAS callback runs strictly once." | It can retry; callbacks must stay pure and retry-safe. |
| "Lens laws replace business validation." | Laws do not enforce cross-field invariants or external policies. |
| "Every pair of lenses commutes." | Only conditionally independent updates can commute. |
| "You must use lenses to write functional code." | Introduce abstractions only when tackling real complexity. |

## 36. Checklist Before Adopting Lenses in a System

1. **Are source `S` and focus `A` clearly defined?**
2. **Does the focus exist exactly once for every valid source?**
3. **Does the getter return a stable focus without I/O or mutation?**
4. **Does the setter return a new source without mutating the old object?**
5. **Is equality clearly defined for checking the laws?**
6. **Does Get–Put hold across varied valid sources?**
7. **Does Put–Get hold even when writing a focus different from the old one?**
8. **Does Put–Put hold when writing two distinct values sequentially?**
9. **Does `modify(id)` preserve source value?**
10. **Do composed lenses still satisfy all three laws?**
11. **Does the setter leave unrelated fields untouched?**
12. **Do getter and setter share the exact same representation?**
13. **Is hidden normalization, truncation, or clamping avoided inside setters?**
14. **Are `null`, empty, and boundary domains stated explicitly?**
15. **If focus can be absent, have optional optics or prisms been considered?**
16. **If focus spans multiple elements, have traversals/`map` been considered?**
17. **If updates can fail per business rules, are validation/`Result` used properly?**
18. **Are cross-field invariants guarded by dedicated domain methods?**
19. **Are source and focus deeply immutable in practice?**
20. **Are mutable aliases blocked from constructors and getters?**
21. **Do copy constructors preserve all fields outside the focus?**
22. **Are path-copying and list-copying costs understood?**
23. **Are persistent collections or structural sharing needed?**
24. **Has any requirement around reference identity observation been checked?**
25. **Are side effects kept out of `modify` and CAS retry callbacks?**
26. **Are lost updates handled when swapping concurrent snapshots?**
27. **Are transactions, authorization, and persistence clearly owned?**
28. **Are property-based tests running with valid-domain generators?**
29. **Are domain invariants tested separately alongside lens laws?**
30. **Do lenses genuinely make the code clearer than `withX` or domain methods?**

## 37. Summary: Lawfully Viewing, Updating, and Composing

A minimal immutable lens provides two operations:

```text
get : S -> A
set : (S,A) -> S
```

From these follows:

```text
modify(s,f) = set(s, f(get(s)))
```

Three core laws:

\[
set(s,get(s)) \simeq s
\]

\[
get(set(s,a)) \simeq a
\]

\[
set(set(s,a_1),a_2) \simeq set(s,a_2)
\]

When these laws hold on a valid domain, reading and updating part of a structure become **predictable, testable, and composable**. Small lenses like `Lens<Order,Customer>`, `Lens<Customer,Address>`, and `Lens<Address,String>` compose into `Lens<Order,String>` to update `city` while keeping original values untouched.

**Key takeaway:** a lens models **reading and updating an always-present focus**, not automatic deep immutability, validation, transactions, or I/O. For possibly missing or multi-element focuses, pick appropriate optics or collection operations. For multi-field rules, use invariant-preserving value objects and domain methods. In Java, **simple `withX` methods are often enough**; lenses pay off when update paths span many levels and require reuse.

**Conclusion:** immutable data keeps value versions safe from behind-the-scenes mutation; **lenses let you update parts of them compositionally and lawfully**. The three laws—Get–Put, Put–Get, and Put–Put—are the standard separating a trustworthy read–write abstraction from an ad-hoc pair of functions. Once you understand the laws, valid domains, shared structure, and side-effect boundaries, lenses serve as a solid FP tool for designing software that is clearer, easier to verify, and safer to change.
