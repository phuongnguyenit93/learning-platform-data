# Handling Multiple Related or Independent Optional Values

## 1. When a Single Optional Value Is No Longer the Whole Problem

`java.util.Optional<T>` represents two possibilities: **having one value of type `T`** or **having no value**. When looking up a single customer, we can return `Optional<Customer>` instead of `null`. In real applications, however, we often work with **multiple potentially missing results** at the same time.

For instance, a checkout/shipping screen needs to:

- Look up a customer by customer ID; only then can it look up the shipping address of **that specific customer**.
- Read a postal code and a quantity from two **independent** input fields; create a request only when **both** are valid.
- Pick the work email, and if absent, fall back to the personal email.
- Collect results from parsing multiple lines; decide whether to **skip invalid lines** or **reject the entire batch**.

All four requirements look similar because `Optional` appears in each, yet **the relationships among the values** differ. Picking the wrong way to combine them loses data, masks failure causes, or performs unnecessary work.

This lesson belongs to the **Optional** chapter in the **FUNCTIONAL_PROGRAMMING** module, aiming to master functional programming thinking at the language-model level: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, side effects, Functor/Monad, and software-design trade-offs. Examples use **Java 17**; APIs introduced in Java 9 or Java 16 are noted explicitly.

First, identify the four relationship types:

| Relationship | Meaning | Usually suitable tools |
| --- | --- | --- |
| **Dependent** | Next step needs the value produced by the previous step | `flatMap` and `map` |
| **Independent yet jointly required** | Each value is produced separately; combine only if all exist | Custom `map2`/`zip`, `flatMap` + `map`, `sequence` |
| **Alternative options** | Prefer source A; try B only if A is missing | `or` or `orElseGet` depending on return type |
| **Partial acceptance** | Not all need to be present; keep present ones | `Optional.stream`, separate reporting for missing items |

**Key takeaway:** There is no single "Optional pipeline" right for every situation. Program structure must reflect **which data depends on which**, **which values are mandatory**, and **what absence means**.

### Objectives After This Lesson

1. Distinguish data dependency from business independence.
2. Use `map` and `flatMap` to chain Optional results without unintended nesting.
3. Combine two or more independent Optionals under the **"all must be present"** rule.
4. Pick the **first available value** by priority order and control lazy evaluation.
5. Convert `List<Optional<T>>` into `Optional<List<T>>` when all results are required; contrast with keeping only present values.
6. Implement `sequence` and `traverse` in Java 17 while preserving order and invariants.
7. Recognize when `Optional` is insufficient because you need to record **all errors**, error positions, or async status.
8. Design readable, well-typed, testable code without assuming Optional handles I/O, concurrency, or numeric overflow on its own.

## 2. The Contract of `Optional<T>` Before Composing

In Java:

```java
import java.util.Optional;

Optional<String> present = Optional.of("hello");
Optional<String> absent = Optional.empty();

Optional<String> fromInput =
    Optional.ofNullable(possiblyNullString);
```

The factories have critical differences:

- `Optional.of(value)` requires `value` to be **non-`null`**; if null, it throws `NullPointerException`.
- `Optional.ofNullable(value)` returns `Optional.empty()` when `value == null`.
- `Optional.empty()` represents missingness without storing a reason.

`Optional` is a **possibly-absent value type**, not an error-reporting type. Customer not found, unprovided input, and invalid input could all collapse into `empty` if a designer forces it; yet those causes are not equivalent in the domain.

### 2.1. Working with Optional Without `get()`

```java
Optional<String> maybeName = Optional.of("Lan");

String upper = maybeName
    .map(String::toUpperCase)
    .orElse("UNKNOWN");

// upper == "LAN"
```

`get()` throws `NoSuchElementException` when Optional is empty. Inside a pipeline, use `map`, `flatMap`, `filter`, `or`, `orElseGet`, `ifPresent`, or `orElseThrow` matching the contract, instead of speculatively calling `get()`.

### 2.2. `Optional` Does Not Make Inner Data Immutable

```java
import java.util.ArrayList;
import java.util.List;

List<String> shared =
    new ArrayList<>(List.of("A"));

Optional<List<String>> wrapped =
    Optional.of(shared);

shared.add("B");

System.out.println(wrapped.orElseThrow());
// [A, B]
```

Optional itself offers no operation to replace its contents, yet it **holds a reference to the same List**. If a structural snapshot of a list is needed:

```java
Optional<List<String>> snapshot =
    Optional.of(List.copyOf(shared));
```

`List.copyOf` prevents adding/removing via the resulting list and isolates structural mutations from the source list, though it does not deep-copy mutable elements.

## 3. Before Writing Code, Sketch Relationships Among Values

The two diagrams below anchor the entire lesson.

### 3.1. Dependent Steps

```text
CustomerId
    │ findCustomer(id)
    ▼
Optional<Customer>
    │ if Some(customer), findAddress(customer)
    ▼
Optional<Address>
    │ if Some(address), extract city
    ▼
Optional<String>
```

You cannot look up the address of the "found customer" when `findCustomer` returned empty. The later step is **data-dependent** on the output of the earlier step.

### 3.2. Independent Inputs, Jointly Required

```text
RawPostalCode ── normalize ──> Optional<PostalCode> ─┐
                                                      │
RawQuantity   ── parse ──────> Optional<Integer> ─────┤
                                                      ▼
                                             combine if all present
                                                      │
                                                      ▼
                                            Optional<ShippingRequest>
```

The two checks can be computed separately: you do not need the quantity first to normalize the postal code, or vice versa. However, **the final result requires both**.

Data independence **does not imply** callbacks automatically run in parallel, nor does it mean Java lazily evaluates both. How expressions are constructed governs evaluation timing and can affect short-circuiting.

## 4. Two Core Operations: `map` and `flatMap`

### 4.1. `map` Transforms the Contained Value

```java
Optional<String> raw = Optional.of("  HELLO  ");

Optional<String> normalized =
    raw.map(value -> value.trim().toLowerCase());

System.out.println(normalized);
// Optional[hello]
```

Type form:

```text
map : Optional<A> × (A → B) → Optional<B>
```

When the Optional is empty, the mapper **does not run** and the result is empty.

```java
Optional<Integer> absent = Optional.empty();

Optional<Integer> doubled =
    absent.map(n -> n * 2);

// Optional.empty()
```

### 4.2. `flatMap` Chains an Operation That Also Returns Optional

```java
static Optional<Integer> parsePositiveInt(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]*")) {
        return Optional.empty();
    }

    try {
        return Optional.of(Integer.parseInt(raw));
    } catch (NumberFormatException exception) {
        return Optional.empty();
    }
}
```

`parsePositiveInt` from `String` to `Optional<Integer>` already models potential failure. Using `map`:

```java
Optional<String> input = Optional.of("12");

Optional<Optional<Integer>> nested =
    input.map(value -> parsePositiveInt(value));
```

We get two Optional layers:

```text
Optional<String>
    .map(String → Optional<Integer>)
        =
Optional<Optional<Integer>>
```

To keep **a single Optional layer**:

```java
Optional<Integer> value =
    input.flatMap(text -> parsePositiveInt(text));

// Optional[12]
```

Type signature:

```text
flatMap : Optional<A> × (A → Optional<B>) → Optional<B>
```

**Distinction:** `map` is not "wrong" when a mapper returns Optional; sometimes two layers are semantically meaningful. But when the goal is chaining steps that can lack values and stopping as soon as one is missing, `flatMap` is usually the right structure.

### 4.3. Null Contracts of the Two Operations Differ

`Optional.map` uses semantics equivalent to `ofNullable` for **the mapper's return value**: if the mapper returns `null`, the resulting Optional is **empty**. By contrast, a callback passed to `Optional.flatMap` must return a **non-null Optional**; returning `null` triggers `NullPointerException`.

```java
Optional<String> source = Optional.of("A");

Optional<String> dropped =
    source.map(x -> (String) null);

// Optional.empty()

// Throws NullPointerException:
// source.flatMap(x -> (Optional<String>) null);
```

Do not rely on `map` returning null as a mechanism to mask programming bugs. If "not found" is normal, return `Optional.empty()` from the producing API; if the mapper is forbidden from returning null, assert the invariant rather than silently dropping data.

## 5. Data Dependency: Find Customer First, Then Find Address

Define a small Java 17 model:

```java
record Customer(String id, String name) {}

record Address(String street, String city) {}
```

Two helpers accepting stable data from the caller:

```java
import java.util.Map;
import java.util.Optional;

static Optional<Customer> findCustomer(
    String id,
    Map<String, Customer> customers
) {
    if (id == null) {
        return Optional.empty();
    }

    return Optional.ofNullable(customers.get(id));
}

static Optional<Address> findAddress(
    Customer customer,
    Map<String, Address> addressesByCustomerId
) {
    return Optional.ofNullable(
        addressesByCustomerId.get(customer.id())
    );
}
```

Assume both Maps are **validated input snapshots**, not concurrently mutated. There is no I/O or global state in either lookup; given the same snapshots and ID, results are deterministic.

### 5.1. Imperative Approach with Step-by-Step Checks

```java
static Optional<String> findCityImperative(
    String customerId,
    Map<String, Customer> customers,
    Map<String, Address> addresses
) {
    Optional<Customer> customer =
        findCustomer(customerId, customers);

    if (customer.isEmpty()) {
        return Optional.empty();
    }

    Optional<Address> address =
        findAddress(customer.orElseThrow(), addresses);

    if (address.isEmpty()) {
        return Optional.empty();
    }

    return Optional.of(address.orElseThrow().city());
}
```

The code can be correct under current invariants, yet repeats missingness checks and uses `orElseThrow` to unwrap Optional after each check.

### 5.2. Using `flatMap` to Mirror the Dependency Relationship

```java
static Optional<String> findCity(
    String customerId,
    Map<String, Customer> customers,
    Map<String, Address> addresses
) {
    return findCustomer(customerId, customers)
        .flatMap(customer ->
            findAddress(customer, addresses))
        .map(Address::city);
}
```

Data flow:

1. `findCustomer` returns `Optional<Customer>`.
2. If empty, `flatMap`'s callback does not run.
3. If a Customer exists, `findAddress` uses that exact Customer and returns `Optional<Address>`.
4. If an Address exists, `map(Address::city)` returns `Optional<String>`.

This is the key property of **Monad-style chaining**: a downstream step cannot execute with a non-existent intermediate value.

### 5.3. Distinguishing Three States That Might Collapse

In this example, an empty `Optional<String>` can mean either of two things:

- Customer not found.
- Customer exists, but has no Address.

If the caller needs an exact error message, **an empty Optional is insufficient**. Use `Result<String, LookupProblem>` or a domain result type preserving structured errors. `flatMap` only dictates how steps chain; it does not invent reasons for missing data.

## 6. Multiple Dependent Steps: Concise, Yet Keep It Readable

Consider a multi-step flow:

```text
customerId
  → findCustomer
  → findAddress(customer)
  → validateServiceArea(address)
  → calculateZone(address)
```

Each subsequent step needs the output of the previous one. We can write:

```java
record ServiceZone(String code) {}

static Optional<Address> serviceable(Address address) {
    return address.city().isBlank()
        ? Optional.empty()
        : Optional.of(address);
}

static Optional<ServiceZone> zoneOf(Address address) {
    return switch (address.city()) {
        case "Ha Noi" -> Optional.of(new ServiceZone("NORTH"));
        case "Da Nang" -> Optional.of(new ServiceZone("CENTRAL"));
        default -> Optional.empty();
    };
}

static Optional<ServiceZone> findZone(
    String customerId,
    Map<String, Customer> customers,
    Map<String, Address> addresses
) {
    return findCustomer(customerId, customers)
        .flatMap(c -> findAddress(c, addresses))
        .flatMap(address -> serviceable(address))
        .flatMap(address -> zoneOf(address));
}
```

`switch` expressions with string labels are supported in Java 17. The example uses only three cases for illustration; do not treat it as an actual delivery-zone table.

If a `flatMap` chain becomes a maze of hard-to-follow checks, extract clearly named domain functions or pause at meaningful boundaries. **Do not turn every `if` expression into a monad helper** if doing so obscures business rules.

## 7. Independent Yet Jointly Required: Combining Two Optionals

Suppose a form has two independent fields:

- Normalized email.
- Normalized phone number.

Business rules require creating a `Contact` **only when both exist**.

```java
record Contact(String email, String phone) {}

Optional<String> email =
    Optional.of("lan@example.test");

Optional<String> phone =
    Optional.of("0900000000");
```

Combining via `flatMap` and `map`:

```java
Optional<Contact> contact =
    email.flatMap(e ->
        phone.map(p ->
            new Contact(e, p)
        )
    );
```

If either Optional is empty, the result is `Optional.empty()`.

| `email` | `phone` | `contact` |
| --- | --- | --- |
| Some | Some | Some(Contact) |
| Some | None | None |
| None | Some | None |
| None | None | None |

**How this differs from a dependent chain:** `phone` is not computed from `e`. They are **two independent values**; only the **construction condition of the final result** requires both. Writing `flatMap` here is merely a way to combine contexts, not a claim that `phone` inherently depends on `email` in the domain.

### 7.1. Why Not Call `email.orElseThrow()` and `phone.orElseThrow()`?

```java
// Do not unwrap Optionals prematurely just to combine two values.
Contact badDesign = new Contact(
    email.orElseThrow(),
    phone.orElseThrow()
);
```

This throws an exception if either value is missing, instead of returning an `Optional<Contact>` for the caller to handle missingness cleanly.

If "missing a field" is a **valid input state**, keep Optional. If missingness is a **mandatory contract violation that must throw**, decide that at the business boundary rather than letting ad-hoc `get` or `orElseThrow` calls dictate it.

## 8. Writing `map2`: A Small Abstraction for Two Independent Inputs

Java's `Optional` has no built-in `zip` or `map2` method for two Optionals. We can write a focused helper.

### 8.1. Java 17 Implementation

```java
import java.util.Objects;
import java.util.Optional;
import java.util.function.BiFunction;

static <A, B, R> Optional<R> map2(
    Optional<A> first,
    Optional<B> second,
    BiFunction<? super A, ? super B, ? extends R> combine
) {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");
    Objects.requireNonNull(combine, "combine");

    return first.flatMap(a ->
        second.map(b ->
            Objects.requireNonNull(
                combine.apply(a, b),
                "combined result"
            )
        )
    );
}
```

`map2` has the contract:

```text
map2:
    Optional<A>
    × Optional<B>
    × (A, B → R)
    → Optional<R>
```

If either Optional is empty, `combine` is not called. If both hold values, `combine` runs once in this implementation when computing normally.

We intentionally **reject a `null` return from `combine`** via `requireNonNull`. Without that check, `Optional.map` would convert a null result into empty, causing a mapper bug to look like "one of the two inputs was missing".

### 8.2. Using `map2` with a Record

```java
Optional<Contact> contact =
    map2(email, phone, Contact::new);
```

The call site expresses intent directly: **combine two optional values via a constructor**, without reading nested callbacks every time.

### 8.3. No Need to Extract a Helper on First Sight

If a project combines two Optionals in only one place, writing `flatMap` and `map` directly can be easier to read. `map2` is worth extracting when the "both required; combine via pure function" contract recurs and has tests guarding it.

## 9. `zip`: Forming a Pair Instead of Computing the Final Type Immediately

If two values must be kept distinct for downstream processing, you can build a pair type:

```java
record Pair<A, B>(A first, B second) {}

static <A, B> Optional<Pair<A, B>> zip(
    Optional<A> first,
    Optional<B> second
) {
    return map2(first, second, Pair::new);
}
```

Usage:

```java
Optional<Pair<String, String>> pair =
    zip(email, phone);

Optional<Contact> contactFromPair =
    pair.map(p -> new Contact(p.first(), p.second()));
```

`zip` and `map2` are close in semantics:

- `zip` keeps **two values** in an intermediate structure.
- `map2` immediately applies a combining function to return **a result type `R`**.

Do not invent lots of `Tuple1`, `Tuple2`, `Tuple3` classes when a domain-named record like `Contact` or `ShippingRequest` is far clearer.

## 10. Three Required Values: `map3` or Direct Nesting

Suppose country code, postal code, and weight are required to compute a shipping route:

```java
record ShippingInput(
    String country,
    String postalCode,
    int weightGrams
) {}

Optional<String> country = Optional.of("VN");
Optional<String> postalCode = Optional.of("700000");
Optional<Integer> weight = Optional.of(500);
```

Direct nesting:

```java
Optional<ShippingInput> input =
    country.flatMap(c ->
        postalCode.flatMap(p ->
            weight.map(w ->
                new ShippingInput(c, p, w)
            )
        )
    );
```

When three to five values are jointly required, nested callbacks become hard to scan. You can extract a `map3` helper while preserving type safety:

```java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A first, B second, C third);
}

static <A, B, C, R> Optional<R> map3(
    Optional<A> a,
    Optional<B> b,
    Optional<C> c,
    TriFunction<? super A, ? super B, ? super C, ? extends R> combine
) {
    java.util.Objects.requireNonNull(a, "a");
    java.util.Objects.requireNonNull(b, "b");
    java.util.Objects.requireNonNull(c, "c");
    java.util.Objects.requireNonNull(combine, "combine");

    return a.flatMap(x ->
        b.flatMap(y ->
            c.map(z ->
                java.util.Objects.requireNonNull(
                    combine.apply(x, y, z),
                    "combined result"
                )
            )
        )
    );
}
```

Use site:

```java
Optional<ShippingInput> input =
    map3(country, postalCode, weight, ShippingInput::new);
```

`TriFunction` is **not built into** JDK's `java.util.function`; we defined this small interface ourselves. Create three-argument abstractions only when genuine reuse exists, avoiding an overly broad generic utility library just to replace a few clear expressions.

## 11. Independent Does Not Mean All Are Mandatory

Suppose a user may provide an email, a phone number, both, or neither, and every combination is valid.

If we write:

```java
Optional<Contact> contact =
    map2(email, phone, Contact::new);
```

then when only email is provided, the result becomes empty and **loses the email**. That is a business bug if we merely wanted to keep whichever contact channels exist.

A better model is a **record containing two independent optionals**:

```java
record ContactChannels(
    Optional<String> email,
    Optional<String> phone
) {
    ContactChannels {
        java.util.Objects.requireNonNull(email, "email");
        java.util.Objects.requireNonNull(phone, "phone");
    }
}
```

Usage:

```java
ContactChannels channels = new ContactChannels(
    Optional.of("lan@example.test"),
    Optional.empty()
);

// email present, phone absent: valid state.
```

Comparison:

| Requirement | Suitable result type |
| --- | --- |
| Must have **both email and phone** | `Optional<Contact>` |
| Each channel may be missing independently | `ContactChannels` holding two Optionals |
| Must have **at least one channel** | Data type enforcing "at least one" invariant or validation |
| Only need to pick a preferred channel | Single `Optional<String>` after selection |

**Key point:** The "all required" rule and the "each field independently optional" rule are two different contracts. Do not use `zip` and silently drop data just because it looks concise.

### 11.1. Storing Optional as Fields Has Trade-offs

`Optional` was designed primarily for **return types** that may be absent. Using it as a record component can be acceptable inside a controlled internal model, yet requires weighing serialization, persistence, framework binding, public APIs, and the fact that `Optional` is not a standard `Serializable` type.

For larger domains, a clearly named sum type, specialized record, or invariant-enforcing class may be superior. Avoid mechanically replacing every nullable entity/JPA field with `Optional`.

## 12. At Least One Value: Do Not Confuse with "Both"

Given `email` and `phone`:

```java
boolean hasAnyContact =
    email.isPresent() || phone.isPresent();

boolean hasBothContacts =
    email.isPresent() && phone.isPresent();
```

Two different logical predicates:

```text
At least one:  email OR phone
Both present:  email AND phone
```

If you only need to know "is any channel available?", `hasAnyContact` suffices. If you must return a concrete contact value, you need a **priority rule** or a type representing both.

### 12.1. When Both Channels Exist, Selection Policy Is Business Logic

If email is preferred and phone is used only when email is missing:

```java
Optional<String> preferred = email.or(() -> phone);
```

If phone is preferred:

```java
Optional<String> preferred = phone.or(() -> email);
```

The results differ when **both are present**. Therefore, `or` is not a commutative merge whose order can be flipped arbitrarily.

If *exactly one of the two* must be supplied, an extra check is needed:

```java
boolean exactlyOne =
    email.isPresent() != phone.isPresent();
```

XOR checks the two booleans, yet does not explain which error message to show when both are present or neither is present.

## 13. `Optional.or`: Trying Backup Sources in Priority Order

Since Java 9, `Optional.or` has the conceptual signature:

```java
Optional<T> or(
    java.util.function.Supplier<? extends Optional<? extends T>> supplier
)
```

It returns **the current Optional itself** when present, calling the supplier only when empty; the supplier must return a non-null Optional.

Example:

```java
import java.util.Optional;

static Optional<String> workEmail(String userId) {
    return Optional.empty(); // sample data
}

static Optional<String> personalEmail(String userId) {
    return Optional.of("lan@example.test");
}

Optional<String> chosen =
    workEmail("C-01")
        .or(() -> personalEmail("C-01"));

// Optional[lan@example.test]
```

**Important point:** `or` preserves the **Optional type** and fits searching fallback sources. It differs from `map2` because only **one** present value is needed.

### 13.1. Source Priority and Lazy Evaluation

```java
static Optional<String> primary() {
    System.out.println("primary requested");
    return Optional.of("main@example.test");
}

static Optional<String> backup() {
    System.out.println("backup requested");
    return Optional.of("backup@example.test");
}

Optional<String> chosen =
    primary().or(() -> backup());

// Only calls primary; backup supplier does not run.
```

`backup()` sits **inside the supplier**, so evaluating it is avoided when primary already holds a value.

### 13.2. Do Not Precompute the Backup Source If You Want True Laziness

```java
Optional<String> first = primary();
Optional<String> second = backup(); // Already ran eagerly.

Optional<String> chosen = first.or(() -> second);
```

Here `or` does not call the supplier when `first` is present, yet **the computation `backup()` already happened beforehand**. Laziness is a property of **how expressions are constructed**, not magic inside Optional.

## 14. How Do `orElse`, `orElseGet`, and `or` Differ?

The three methods answer two different questions:

| Method | Fallback input | Result type | When is fallback created/called? |
| --- | --- | --- | --- |
| `orElse(T other)` | A `T` value | `T` | Argument expression evaluated before the call |
| `orElseGet(Supplier<T>)` | Function producing `T` | `T` | Supplier runs only when Optional is empty |
| `or(Supplier<Optional<T>>)` | Function producing backup Optional | `Optional<T>` | Supplier runs only when Optional is empty |

Example:

```java
Optional<String> chosen = Optional.of("primary");

String a = chosen.orElse(expensiveDefault());
// expensiveDefault() was called before orElse executed.

String b = chosen.orElseGet(() -> expensiveDefault());
// expensiveDefault() does not run.

Optional<String> c = chosen.or(() ->
    Optional.of(expensiveDefault())
);
// Supplier does not run; c stays Optional[primary].
```

If the fallback is a cheap constant, `orElse` is clear. If fetching a fallback record or doing I/O is needed, `or`/`orElseGet` avoids **wasted work** along the priority order, though that I/O remains a side effect needing its own error contract.

### 14.1. Do Not Use `orElse(null)` If You Want to Keep Missing Semantics

```java
String emailOrNull = chosen.orElse(null);
```

This converts absence back into `null`, which may be appropriate at a **legacy API boundary**, yet should not become a default habit in domain code whose goal is keeping optionality explicit in types.

## 15. Alternative Choices Are Not Jointly Required Results

Example with three prioritized emails:

```java
Optional<String> preferredEmail =
    workEmail("C-01")
        .or(() -> personalEmail("C-01"))
        .or(() -> Optional.of("support@example.test"));
```

This is a **prioritized selection**, not a combination of three values. The outcome keeps only one email.

Conversely, if **all three pieces of evidence** must be collected (e.g., three independent audit signatures), `or` is wrong: it stops after finding the first value and ignores the other two. In that case, use `map3`, `sequence`, or a report type gathering everything.

### 15.1. Quick Decision Table

| Practical question | Representation |
| --- | --- |
| Use A if present; otherwise B | `A.or(() -> B)` |
| Step B needs A's data | `A.flatMap(a -> B(a))` |
| Both A and B must exist to build C | `map2(A, B, combine)` |
| Either A or B may be missing; keep both | Record with two Optionals or matching domain type |
| At least one of the two exists | `A.isPresent() || B.isPresent()`, plus invariant if needed |
| Missing either requires reporting specific errors | Validation/Result with errors, not just Optional |

## 16. Lists of Optionals: Four Types with Different Meanings

These types are not equivalent:

```text
Optional<List<T>>
List<Optional<T>>
List<T>
Optional<T>
```

- `Optional<List<T>>`: **the whole list** may be present or absent; if present, the list may be empty.
- `List<Optional<T>>`: **each position** may be present or absent; the list preserves the original slot count.
- `List<T>`: present values only, no record of missing slots.
- `Optional<T>`: a single value, such as a lookup result.

Example:

```java
import java.util.List;
import java.util.Optional;

List<Optional<String>> fields = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("C")
);
```

The three original slots are `Some("A")`, `None`, `Some("C")`. Turning this into `List<String>` by dropping `None` leaves only two elements and **loses the fact that slot #2 was missing**.

## 17. Keeping Only Present Values: `Optional.stream`

Since Java 9, `Optional.stream()` returns:

- A Stream of one element when Optional is present.
- An empty Stream when Optional is empty.

We can combine it with `Stream.flatMap`:

```java
List<Optional<String>> fields = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("C")
);

List<String> present = fields.stream()
    .flatMap(Optional::stream)
    .toList();

// [A, C]
```

`Stream.toList()` is standard since Java 16; on Java 17 it works directly. The returned list does not allow structural modification.

### 17.1. This Means "Drop Missing Values", Not "Require All"

`flatMap(Optional::stream)` can be very appropriate when:

- Displaying available emails.
- Collecting successfully parsed product codes when **skipping bad lines is allowed**.
- Gathering optional suggestions.

Yet it is wrong when:

- A transaction requires all fields.
- A batch must be rejected if any row fails.
- A report must show which cells are missing.
- Dropping missing items corrupts totals, order, or keys.

In particular, **returning `List<T>` after dropping `None` does not show how many values were dropped**, unless counted separately.

### 17.2. Tracking Input Count and Present Count

```java
long totalSlots = fields.size();

long presentSlots = fields.stream()
    .filter(Optional::isPresent)
    .count();

long missingSlots = totalSlots - presentSlots;

// totalSlots = 3, presentSlots = 2, missingSlots = 1
```

For large datasets or I/O, decide whether counts can be gathered in a single pass or via a dedicated report, instead of traversing repeatedly just to count.

## 18. Requiring All Elements Present: `sequence`

When every Optional represents a mandatory piece, we want to transform:

```text
List<Optional<T>>
        │ sequence
        ▼
Optional<List<T>>
```

Contract:

- If **every element is present**, return `Optional.of(List<T>)`, preserving order.
- If **any element is missing**, return `Optional.empty()`.
- If the input list is empty, return `Optional.of(List.of())`, **not** `Optional.empty()`.

### 18.1. Java 17 Implementation

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

static <T> Optional<List<T>> sequence(
    List<Optional<T>> values
) {
    Objects.requireNonNull(values, "values");

    List<T> result = new ArrayList<>(values.size());

    for (Optional<T> value : values) {
        Objects.requireNonNull(value, "element Optional");

        if (value.isEmpty()) {
            return Optional.empty();
        }

        result.add(value.orElseThrow());
    }

    return Optional.of(List.copyOf(result));
}
```

The code uses a **local** mutable accumulator without mutating `values` or any Optional element. `List.copyOf` returns a structurally unmodifiable list, though it does not deep-copy mutable `T` elements. Assuming `values` is not concurrently modified and no external mutation corrupts elements, this implementation is easy to test and deterministic.

### 18.2. Example When All Values Exist

```java
Optional<List<Integer>> all = sequence(List.of(
    Optional.of(2),
    Optional.of(4),
    Optional.of(6)
));

// Optional[[2, 4, 6]]
```

### 18.3. Example When an Element Is Missing

```java
Optional<List<Integer>> missing = sequence(List.of(
    Optional.of(2),
    Optional.empty(),
    Optional.of(6)
));

// Optional.empty()
```

### 18.4. Empty Collection: Why Is the Result `Some(empty list)`?

```java
Optional<List<Integer>> emptyInput =
    sequence(List.of());

// Optional[[]], not Optional.empty().
```

Under the logic "**every element must be present**", a list with zero elements **contains no missing element**, so the condition holds vacuously. This is the identity element for list construction, not an error.

However, if business rules demand **at least one record**, enforce that condition separately before or after `sequence`. Algebraic correctness does not automatically enforce domain minimum-count invariants.

## 19. `sequence` and Early Termination

The `sequence` implementation above returns `Optional.empty()` as soon as it spots a missing value. If the Optionals were already constructed beforehand, that only skips **reading the remaining elements**; it **does not undo the cost of constructing the initial Optionals**.

```java
Optional<Integer> a = expensiveParse("invalid");
Optional<Integer> b = expensiveParse("10"); // Already ran.
Optional<Integer> c = expensiveParse("20"); // Already ran.

Optional<List<Integer>> all = sequence(List.of(a, b, c));
```

Even though `sequence` hits empty on the first element, `expensiveParse` for b and c already finished.

If the goal is **stopping parsing immediately** when an item is invalid, combine **transformation and collection** in a single function like `traverse`, or use suppliers with explicit evaluation order.

### 19.1. Fail-Fast Is Not Accumulate-All

Optional-style `sequence` only answers **all present or not**, without knowing:

- Which element was missing.
- How many elements were missing.
- Why each element failed.
- Whether the remaining valid elements can still be processed.

If all errors must be reported, use structured validation/reporting types rather than cramming everything into one `Optional.empty()`.

## 20. `traverse`: Transform and Require All to Succeed

Given:

```text
List<A> × (A → Optional<B>)
             │ traverse
             ▼
       Optional<List<B>>
```

`traverse` is a convenient fusion of "`map` each element to Optional then `sequence`", except it can **stop early before invoking the mapper on later elements**.

### 20.1. Java 17 Implementation

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;

static <A, B> Optional<List<B>> traverse(
    List<A> inputs,
    Function<? super A, Optional<B>> mapper
) {
    Objects.requireNonNull(inputs, "inputs");
    Objects.requireNonNull(mapper, "mapper");

    List<B> output = new ArrayList<>(inputs.size());

    for (A input : inputs) {
        Optional<B> value = Objects.requireNonNull(
            mapper.apply(input),
            "mapper returned null Optional"
        );

        if (value.isEmpty()) {
            return Optional.empty();
        }

        output.add(value.orElseThrow());
    }

    return Optional.of(List.copyOf(output));
}
```

Example:

```java
Optional<List<Integer>> allNumbers =
    traverse(
        List.of("2", "4", "6"),
        text -> parsePositiveInt(text)
    );

// Optional[[2, 4, 6]]
```

When an invalid string appears:

```java
Optional<List<Integer>> failed =
    traverse(
        List.of("2", "bad", "6"),
        text -> parsePositiveInt(text)
    );

// Optional.empty()
```

After `"bad"`, the loop exits and **does not call the mapper** for `"6"`. This helps when the mapper is expensive pure CPU work; yet if business logic needs **all failure causes**, stopping early is the wrong policy.

### 20.2. `sequence` Is a Special Case of `traverse`

Conceptually:

```text
sequence(values)
    =
traverse(values, identity)
```

In this expression, each input element to traverse is already an `Optional<T>`, and the mapper simply returns that Optional unchanged. This highlights the core connection across Functor/Applicative/Traversable: turning a **list of contexts** into **a single context holding a list**.

Not every container or effect in Java comes with a built-in `traverse`. The implementation shown here is a focused helper for `List` and `Optional`, sufficient whenever a project needs it.

## 21. Do Not Lose Position: Capturing Missing-Slot Information

If the goal is identifying **which positions are missing**, do not rely solely on `flatMap(Optional::stream)`.

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.IntStream;

List<Optional<String>> columns = List.of(
    Optional.of("SKU"),
    Optional.empty(),
    Optional.of("100"),
    Optional.empty()
);

List<Integer> missingIndices = IntStream
    .range(0, columns.size())
    .filter(index -> columns.get(index).isEmpty())
    .boxed()
    .toList();

// [1, 3] using 0-based indices.
```

When displaying to end users, you can shift to 1-based column numbers.

### 21.1. Reports Preserving Valid Data and Missing Slots

```java
record MissingColumn(int index, String field) {}

record RowInspection(
    List<String> availableValues,
    List<MissingColumn> missing
) {
    RowInspection {
        availableValues = List.copyOf(availableValues);
        missing = List.copyOf(missing);
    }
}
```

This record captures present values and missing-column entries for display, though it **does not map each present value back to its original column index**. If that is needed, attach the index in an `IndexedValue<T>` record instead of storing just `List<String>`.

Example:

```java
record IndexedValue<T>(int index, T value) {}

List<IndexedValue<String>> available =
    IntStream.range(0, columns.size())
        .filter(i -> columns.get(i).isPresent())
        .mapToObj(i -> new IndexedValue<>(
            i,
            columns.get(i).orElseThrow()
        ))
        .toList();
```

Preserving indices is mandatory in CSV parsing, multi-field forms, batch imports, or parallel tasks that must reconstruct input ordering.

## 22. Partial Acceptance vs Reject All: Policy Selection Table

Given three inputs `["1", "bad", "3"]`:

| Goal | Suitable operation | Desired outcome |
| --- | --- | --- |
| Collect parseable numbers | `map(parse)` then `flatMap(Optional::stream)` | `[1, 3]` |
| Require all three to parse | `traverse`/`sequence` | `Optional.empty()` |
| Report exact failing slot | Indexed validation/report | Error at index 1 |
| Accumulate all errors | Validation with error list | All failing indices |
| Stop at first error, keep reason | Fail-fast `Result<List<Integer>,Problem>` | First error with code |
| Partial processing keeping errors too | Batch report with successes/errors | `[1,3]` and error at index 1 |

No option is inherently "more FP" than the rest. Correctness depends on the **business contract**, especially with money, identity data, or atomic transactions.

### 22.1. When Writes Must Not Occur If Any Error Exists

If an inventory import batch must be accepted **all-or-nothing**, complete validation before doing any I/O. `Optional.empty()` can signal overall failure, though it is rarely informative enough for a UI; a `Result<List<ValidRow>,List<RowIssue>>` or validation model is clearer.

Do not put DB writes inside `traverse`'s mapper expecting early exit to roll back records written earlier. Optional **is not a transaction**.

## 23. `Optional.filter` Expresses an Additional Requirement

`filter` keeps the current value if the predicate is true, or turns it into an empty Optional if false.

```java
Optional<Integer> quantity = parsePositiveInt("5");

Optional<Integer> smallQuantity =
    quantity.filter(value -> value <= 10);

// Optional[5]
```

It can be used inside dependent steps:

```java
Optional<Integer> quantityForSmallParcel =
    parsePositiveInt("12")
        .filter(q -> q <= 10);

// Optional.empty()
```

**Warning:** `empty` can now come from either **unparseable text** or **exceeding the limit of 10**. If the caller needs to know which happened, return `Result<Integer,QuantityProblem>` rather than collapsing both into `None`.

### 23.1. Predicates Should Also Be Pure

```java
Optional<String> normalized = Optional.of("  ABC  ")
    .map(String::trim)
    .filter(value -> !value.isEmpty());
```

These steps depend only on the input value and produce no side effects. If a predicate logs or emits events, reordering pipelines alters side-effect timing and counts; move I/O to the orchestration boundary.

## 24. Case Study: Preparing a Checkout Request from Three Independent Sources

We need three fields to construct an internal request:

1. A valid customer from a customer ID.
2. A normalized postal code.
3. A positive integer product quantity.

The checks can run independently over **an input data snapshot**; the final result is valid only when **all three hold values**.

### 24.1. Java 17 Domain Model

```java
record RawCheckout(
    String customerId,
    String postalCode,
    String quantityText
) {}

record Customer(String id, String name) {}

record CheckoutInput(
    Customer customer,
    String postalCode,
    int quantity
) {}
```

`RawCheckout` comes from an external boundary and may contain `null`. `CheckoutInput` is built from checked values. To protect invariants if another caller constructs it directly, real systems should add a compact constructor validating nulls, postal format, and `quantity > 0`.

### 24.2. Three Separate Checks

```java
import java.util.Locale;
import java.util.Map;
import java.util.Optional;

static Optional<Customer> lookupCustomer(
    String id,
    Map<String, Customer> customers
) {
    if (id == null || id.isBlank()) {
        return Optional.empty();
    }

    return Optional.ofNullable(customers.get(id));
}

static Optional<String> normalizePostalCode(String raw) {
    return Optional.ofNullable(raw)
        .map(value -> value.trim().toUpperCase(Locale.ROOT))
        .filter(value -> value.matches("[A-Z0-9 -]{3,12}"));
}

// parsePositiveInt was defined in section 4.
```

The pattern `[A-Z0-9 -]{3,12}` is illustrative only; it is **not** the exact rule of every postal system. Production systems must apply country-specific validators and local rules rather than inferring them from this example.

### 24.3. Combining with `map3`

```java
static Optional<CheckoutInput> prepareCheckout(
    RawCheckout raw,
    Map<String, Customer> customers
) {
    if (raw == null) {
        return Optional.empty();
    }

    Optional<Customer> customer =
        lookupCustomer(raw.customerId(), customers);

    Optional<String> postal =
        normalizePostalCode(raw.postalCode());

    Optional<Integer> quantity =
        parsePositiveInt(raw.quantityText());

    return map3(
        customer,
        postal,
        quantity,
        CheckoutInput::new
    );
}
```

Design notes:

- All three checks are invoked **before** `map3`, even if one fails.
- `map3` does not call the `CheckoutInput` constructor if any Optional is empty.
- There is no I/O in this example; `customers` is assumed to be a stable snapshot.
- `Optional.empty()` does not identify whether customer, postal, or quantity failed. This contract fits only when the caller **only needs to know whether a request can be created**.

### 24.4. Sample Output

```java
Map<String, Customer> customers = Map.of(
    "C-1", new Customer("C-1", "Lan")
);

RawCheckout valid = new RawCheckout(
    "C-1", " 700000 ", "2"
);

Optional<CheckoutInput> prepared =
    prepareCheckout(valid, customers);

// Optional[CheckoutInput[customer=Customer[id=C-1, name=Lan],
//                        postalCode=700000, quantity=2]]
```

When `quantityText` is `"0"` or `"not-a-number"`, the method returns empty. If the UI only needs a boolean flag to enable/disable a submit button, that contract may be acceptable. If it must show **field-specific error messages**, use a validation type with error codes.

## 25. What If a Subsequent Step Depends on `CheckoutInput`?

For example, after preparing inputs we must look up a shipping policy for the normalized address and calculate the fee:

```java
record ShippingRate(long feeVnd) {}

static Optional<ShippingRate> findRate(
    CheckoutInput input,
    Map<String, ShippingRate> ratesByPostalCode
) {
    return Optional.ofNullable(
        ratesByPostalCode.get(input.postalCode())
    );
}
```

Now this is a **dependency relationship**:

```java
Optional<ShippingRate> rate =
    prepareCheckout(valid, customers)
        .flatMap(input ->
            findRate(input, ratesByPostalCode)
        );
```

We cannot look up a rate by `input.postalCode()` if `prepareCheckout` failed to build `CheckoutInput`. Thus both styles can combine in one workflow:

```text
Independent sources
   ├── Customer?
   ├── PostalCode?
   └── Quantity?
         │ map3 (all required)
         ▼
Optional<CheckoutInput>
         │ flatMap (depends on output)
         ▼
Optional<ShippingRate>
```

This is often good design: **combine independent pieces at a boundary**, then chain downstream dependent steps.

## 26. Data Independence Does Not Mean Concurrent Execution

`lookupCustomer`, `normalizePostalCode`, and `parsePositiveInt` are logically independent, yet `prepareCheckout` evaluates them **sequentially**, in declaration order.

If one check is a network query:

```java
Optional<Customer> customer =
    remoteCustomerLookup(id); // May block / perform I/O.

Optional<String> postal =
    normalizePostalCode(rawPostal);

Optional<Integer> quantity =
    parsePositiveInt(rawQuantity);
```

evaluating all three Optionals upfront before combining can do wasted work. If the goal is **stopping right after the first failure**, you can use suppliers or place calls inside `flatMap` callbacks:

```java
Optional<CheckoutInput> prepared =
    lookupCustomer(raw.customerId(), customers)
        .flatMap(customer ->
            normalizePostalCode(raw.postalCode())
                .flatMap(postal ->
                    parsePositiveInt(raw.quantityText())
                        .map(quantity ->
                            new CheckoutInput(
                                customer,
                                postal,
                                quantity
                            )
                        )
                )
        );
```

In this example the three checks **remain data-independent**, yet are **evaluated conditionally** in the written order. Choose based on requirements:

- Prefer **fail-fast and avoiding expensive work**: evaluate lazily in sequence.
- Prefer **collecting all independent errors**: run all validations without stopping at the first error.
- Prefer **reducing independent I/O latency**: run asynchronously with dedicated completion and error coordination.

**Do not confuse "Applicative-like combination" with runtime guarantees about parallelism or eager/lazy execution.** How Optionals are constructed and executed decides when work actually occurs.

## 27. `Optional` and Typed Errors: When to Switch to `Result`?

`Optional.empty()` expresses absence, with no `errorCode` or `fieldName`. If a checkout has three independent errors:

- Customer ID does not exist.
- Postal code is malformed.
- Quantity is invalid.

then `Optional<CheckoutInput>` only says "cannot create checkout", whereas the user needs to know **which fields to fix**.

A structured error model:

```java
record FieldIssue(
    String field,
    String code
) {}

record CheckoutErrorReport(
    List<FieldIssue> issues
) {
    CheckoutErrorReport {
        issues = List.copyOf(issues);

        if (issues.isEmpty()) {
            throw new IllegalArgumentException(
                "report must contain an issue"
            );
        }
    }
}
```

To represent **valid or invalid**, use a sum type:

```java
sealed interface Validation<T>
    permits Validation.Valid, Validation.Invalid {

    record Valid<T>(T value) implements Validation<T> {}

    record Invalid<T>(CheckoutErrorReport report)
        implements Validation<T> {}
}
```

On failure, return `Validation.Invalid<CheckoutInput>` holding the `FieldIssue`s. This preserves causes and implements an **accumulate-all errors** policy.

### 27.1. Fail-Fast and Accumulate-All Are Two Different Algorithms

- **Fail-fast:** stop at the first error, suitable when later steps depend on earlier ones or collecting everything is unnecessary.
- **Accumulate-all:** evaluate **every independent check**, concatenate all errors, suitable for forms and batch validation.

In FP terminology, combining independent results and accumulating errors connects to **Applicative/Validation**, whereas chaining dependent computations with short-circuiting connects to **Monad/flatMap**. These are two **semantic** choices, not merely syntactic variants.

### 27.2. You Cannot Accumulate Errors from Non-Existent Data

If looking up the shipping fee requires a valid `CheckoutInput`, you cannot simultaneously lack a checkout and "collect detailed shipping-fee lookup errors for that checkout" without an alternative validation path. **Independent errors** can be collected together; **dependent errors** can only be determined once the prerequisite data exists.

## 28. `Result<Option<T>,E>`: Missing Data Differs from Query Failure

Sometimes three distinct states exist:

1. Query succeeded and found the customer.
2. Query succeeded and **did not** find the customer.
3. Query failed due to network, permissions, or infrastructure.

Types can express this as:

```text
Result<Option<Customer>, LookupError>
    ├── Ok(Some(customer)) : found
    ├── Ok(None)           : not found, query still succeeded
    └── Err(error)         : query failed
```

`Optional<Customer>` models only the first two states, so it is **insufficient** if callers need to know whether the query itself failed.

The Java JDK does not include a standard generic `Result<T,E>` (`Ok/Err`) matching this model; you can define your own using `record` + `sealed interface`, or adopt a library with clear contracts. Do not treat an I/O exception as `Optional.empty()` simply because it is shorter to write.

## 29. Multiple Optionals in Asynchronous Tasks

When two data-fetching tasks are genuinely **independent and asynchronous**, types carry an extra context layer:

```text
CompletableFuture<Optional<A>>
CompletableFuture<Optional<B>>
```

When both complete normally, `thenCombine` can combine the **two Optionals** via `map2`.

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

CompletableFuture<Optional<String>> emailFuture =
    CompletableFuture.completedFuture(
        Optional.of("lan@example.test")
    );

CompletableFuture<Optional<String>> phoneFuture =
    CompletableFuture.completedFuture(
        Optional.of("0900000000")
    );

CompletableFuture<Optional<Contact>> contactFuture =
    emailFuture.thenCombine(
        phoneFuture,
        (email, phone) -> map2(email, phone, Contact::new)
    );

Optional<Contact> contact = contactFuture.join();
```

Here:

- `thenCombine` merges **two normally completed futures**, passing both Optional values to the combiner.
- `map2` builds `Contact` only if **both Optionals hold values**.
- If either future completes **exceptionally**, the result does not turn into `Optional.empty()`.
- Whether the two futures run concurrently depends on how they were created and their executor; `thenCombine` **does not spawn new tasks by itself**.

### 29.1. Dependent Tasks: `thenCompose`

If we must load the customer first and then load the address for that customer:

```java
CompletableFuture<Optional<Customer>> customerFuture =
    loadCustomerAsync("C-01");

CompletableFuture<Optional<Address>> addressFuture =
    customerFuture.thenCompose(maybeCustomer ->
        maybeCustomer
            .map(customer -> loadAddressAsync(customer))
            .orElseGet(() ->
                CompletableFuture.completedFuture(
                    Optional.empty()
                )
            )
    );
```

In this example, `loadCustomerAsync` and `loadAddressAsync` are **illustrative APIs** with return types:

```java
// CompletableFuture<Optional<Customer>>
//     loadCustomerAsync(String id);
//
// CompletableFuture<Optional<Address>>
//     loadAddressAsync(Customer customer);
```

`thenCompose` chains a step that also returns a `CompletableFuture`, avoiding `CompletableFuture<CompletableFuture<...>>`. `Optional.map` invokes `loadAddressAsync` only when a Customer exists. `orElseGet` returns a completed future holding an empty Optional when no Customer exists.

**There are two distinct layers of absence/failure:** Optional lacks data; `CompletableFuture` can complete exceptionally. Do not collapse both into "not found".

### 29.2. Do Not Put Side Effects in a Mapper Just Because It Runs "Conditionally"

A `flatMap` lambda can perform I/O, yet doing so ties computation to external state. In async workflows, keep network calls in the orchestration layer, model errors/timeouts/retries explicitly, and use pure functions to combine **already-fetched values** when the contract allows.

## 30. Optional and PATCH Policies: Absence Does Not Always Have One Meaning

A profile update API may need three states for a field:

1. Field **omitted from the request**: keep existing value.
2. Field **present with a clear request**: delete existing value.
3. Field **present with a new value**: replace.

`Optional<String>` only has `Some/None`, so it is insufficient when "field omitted" and "request to clear" carry distinct meanings.

A clearer Java 17 model:

```java
sealed interface FieldUpdate<T>
    permits FieldUpdate.Unchanged,
            FieldUpdate.Clear,
            FieldUpdate.SetTo {

    record Unchanged<T>() implements FieldUpdate<T> {}

    record Clear<T>() implements FieldUpdate<T> {}

    record SetTo<T>(T value) implements FieldUpdate<T> {
        SetTo {
            java.util.Objects.requireNonNull(value, "value");
        }
    }
}
```

Now the domain type clearly distinguishes:

```java
FieldUpdate<String> a =
    new FieldUpdate.Unchanged<>();

FieldUpdate<String> b =
    new FieldUpdate.Clear<>();

FieldUpdate<String> c =
    new FieldUpdate.SetTo<>("new@example.test");
```

There is no need to force everything into `Optional<Optional<T>>` just to avoid defining a named type. When the domain genuinely has three states, a **three-branch sum type** is more readable and less error-prone.

## 31. API Types: When to Accept Optional as a Parameter?

A common API:

```java
Optional<Customer> findCustomer(String id);
```

is very clear when the result may be absent. Yet a method:

```java
void updateCustomer(
    Optional<String> email,
    Optional<String> phone
);
```

can confuse callers:

- Does `Optional.empty()` mean do not update, or clear the field?
- Is at least one channel required?
- What if `null` is passed for the Optional parameter itself?
- If both are present, which channel has priority?

Therefore, consider **named parameter records, patch sum types, or specialized overloads** as required. Optional is a useful tool, not a complete API design for every situation.

### 31.1. Optional Is a Value-Based Class

Do not rely on Optional identity with `==`, synchronize on Optional instances, or assume two `Optional.empty()` calls return **the exact same instance** by contract. Compare values with `equals`, and use `isPresent`/`isEmpty` or combinators.

```java
boolean sameValue =
    Optional.of("A").equals(Optional.of("A"));

// true
```

## 32. Composition Laws and Conditions for Applying Them

`Optional` provides `map` and `flatMap`, reminiscent of Functor and Monad. With pure, terminating callbacks **respecting the non-null contract**, useful laws hold:

### 32.1. Functor Identity

```text
optional.map(identity) = optional
```

```java
import java.util.function.Function;

Optional<Integer> value = Optional.of(4);

boolean holds = value
    .map(Function.identity())
    .equals(value);

// true
```

### 32.2. Functor Composition

```text
optional.map(f).map(g)
    =
optional.map(g ∘ f)
```

```java
Optional<Integer> value = Optional.of(4);

Optional<String> separate =
    value.map(n -> n + 1)
         .map(n -> "v=" + n);

Optional<String> together =
    value.map(n -> "v=" + (n + 1));

// Both results are Optional["v=5"].
```

Note carefully: `Optional.map` converts a null mapper result into empty. If a mapper returns null, the fused expression can behave differently when the second function can accept null. Laws should be applied over an appropriate **domain of total, non-null, pure callbacks**.

### 32.3. Monad Left/Right Identity and Associativity

For `f: A → Optional<B>` and `g: B → Optional<C>`:

```text
Optional.of(a).flatMap(f) = f(a)

m.flatMap(Optional::of) = m

m.flatMap(f).flatMap(g)
    =
m.flatMap(a -> f(a).flatMap(g))
```

Regrouping `flatMap` does not reverse computation order. These laws **do not permit** swapping an address lookup and fee calculation when the second depends on the first, nor do they permit arbitrarily turning I/O callbacks into parallel execution.

### 32.4. "Applicative-Like" and the Joint Presence Condition

`map2`/`map3` express **combining multiple values within the same Optional context**. If any input is missing, there is no combined value; the combining callback does not run.

They can be implemented using `flatMap` and `map`, yet do not infer from that implementation that the values become **data-dependent**. Distinguish **type structure** from the **business dependency graph**.

## 33. Performance and Trade-offs: Do Not Always Add Generic Helpers

Helpers like `map2`, `map3`, `sequence`, and `traverse` are valuable when:

- A project has multiple flows sharing the same Optional contract.
- Return types stay clean without casts.
- Tests cover every missing-value case.
- They eliminate repetitive `if (x.isPresent())` logic.
- They do not hide important business decisions.

Yet they also carry costs:

- Wrapper and lambda allocations may add overhead depending on JVM/JIT.
- Deep layers of generics/callbacks hurt readability when branching grows complex.
- `Optional.empty()` carries no cause, so generic helpers can mask errors.
- `List.copyOf` makes only a structural snapshot, not a deep copy.
- Fail-fast `traverse` fits only certain validation policies.
- `Optional` cannot replace transactions, retries, or concurrency control.

If a check has three simple business conditions, a function returning `boolean` or a named `Result` type may be clearer than building an Applicative framework. **Just-enough generalization** is the aim of functional design.

## 34. Common Mistakes and How to Avoid Them

### Mistake 1 — Using `map` When the Function Returns Optional

The result becomes `Optional<Optional<T>>`. To chain optional steps, use `flatMap`.

### Mistake 2 — Using `flatMap` for Two Independent Sources and Assuming Dependency

You can implement `map2` with `flatMap`, yet **data independence** remains independence; evaluation boundaries and error collection policies must be chosen separately.

### Mistake 3 — Using `or` When All Data Is Required

`or` selects only one source by priority; it does not build a record holding all values.

### Mistake 4 — Using `map2` When Only One of the Two Is Needed

`map2` returns empty if either source is missing. If each channel may be absent independently, use a type storing both states.

### Mistake 5 — Using `flatMap(Optional::stream)` and Assuming All Items Validated

That operation **discards missing values**. For batches requiring completeness, use `sequence`/`traverse` or proper validation.

### Mistake 6 — Returning `Optional.empty()` for an Empty Input List

In `sequence(List.of())`, all elements are vacuously present, so the result is `Optional.of(List.of())`. "Must have at least one item" is an extra business rule.

### Mistake 7 — Using `orElse(expensive())` Assuming It Runs Only When Missing

`orElse` arguments are evaluated before the call. Use `orElseGet` or `or` with a supplier to avoid unnecessary work.

### Mistake 8 — Using `Optional.empty` as a Generic Error Code

Not found, bad input, and infrastructure errors often need different handling. When causes matter, use Result/Validation with structured errors.

### Mistake 9 — Putting I/O Inside `traverse`'s Mapper Expecting Fail-Fast to Roll Back

`traverse` does not manage transactions. If the mapper wrote data before encountering empty, those side effects remain.

### Mistake 10 — Returning `null` from a `flatMap` Callback

The callback must return a non-null Optional, or `NullPointerException` is thrown. If missing data is intended, return `Optional.empty()`.

### Mistake 11 — Thinking Optional Automatically Deep-Freezes Inner Objects

Optional holds a reference to `T`. If `T` is mutable and modified elsewhere, data observed through Optional changes.

### Mistake 12 — Calling `get()` Without a Guard

An empty Optional throws an exception. Use explicit branching APIs or `orElseThrow` at a boundary demanding a mandatory value.

### Mistake 13 — Losing Error Indices When Collecting Lists

`flatMap(Optional::stream)` drops missing positions. For columnar or row-based data, preserve indices or field names in reports.

### Mistake 14 — Confusing Data Independence with Parallel Execution

Two Optionals may be independent yet computed sequentially. Running I/O concurrently requires dedicated async tools and error/timing contracts.

### Mistake 15 — Using Optional to Model Three-State PATCH

`Some/None` has only two branches. "Keep unchanged / clear / update" requires a three-state type or structure expressive enough for all three.

## 35. Testing: Truth Tables, Missing Data, and Invariants

### 35.1. Testing `map2` Across All Four Combinations

```java
Optional<String> someA = Optional.of("A");
Optional<String> noneA = Optional.empty();

Optional<Integer> someB = Optional.of(2);
Optional<Integer> noneB = Optional.empty();

boolean both = map2(
    someA, someB, (a, b) -> a + b
).equals(Optional.of("A2"));

boolean missingFirst = map2(
    noneA, someB, (a, b) -> a + b
).isEmpty();

boolean missingSecond = map2(
    someA, noneB, (a, b) -> a + b
).isEmpty();

boolean missingBoth = map2(
    noneA, noneB, (a, b) -> a + b
).isEmpty();

// All four booleans are true.
```

You do not need to assume callback invocation counts unless part of the contract; tests must verify **the output and the policy of never returning Some when any input is missing**.

### 35.2. Testing Priority Order in `or`

```java
Optional<String> work = Optional.of("work");
Optional<String> personal = Optional.of("personal");

boolean prefersWork = work
    .or(() -> personal)
    .equals(Optional.of("work"));

boolean usesFallback = Optional.<String>empty()
    .or(() -> personal)
    .equals(Optional.of("personal"));

// true and true.
```

For expensive or effectful suppliers, add a test confirming **the fallback supplier is not invoked when the first Optional already has a value**. Still, do not put business effects inside suppliers solely to exploit laziness.

### 35.3. Testing `sequence`

```java
boolean allPresent = sequence(List.of(
    Optional.of(1),
    Optional.of(2)
)).equals(Optional.of(List.of(1, 2)));

boolean oneMissing = sequence(List.of(
    Optional.of(1),
    Optional.<Integer>empty()
)).isEmpty();

boolean emptyIsSuccess = sequence(
    List.<Optional<Integer>>of()
).equals(Optional.of(List.of()));

// All three are true.
```

### 35.4. Testing That `traverse` Stops at an Invalid Element

```java
import java.util.ArrayList;
import java.util.List;

List<String> visited = new ArrayList<>();

Optional<List<Integer>> result = traverse(
    List.of("1", "bad", "3"),
    raw -> {
        visited.add(raw); // Used only for test observation.
        return parsePositiveInt(raw);
    }
);

// result.isEmpty() == true
// visited.equals(List.of("1", "bad")) == true
```

This test reflects the **sequential implementation** in Section 20, verifying it stops before the third element. It does not mean every `traverse` implementation in every library, especially parallel ones, must have identical callback counts. In a functional core, mappers should be pure; recording into `visited` is strictly for test observation.

### 35.5. Testing Order Preservation

```java
Optional<List<String>> result = traverse(
    List.of("a", "b", "c"),
    raw -> Optional.of(raw.toUpperCase())
);

// Optional[[A, B, C]]
```

Output order must match input list order without reordering. This matters when elements correspond to columns, rows, or paginated results.

### 35.6. Testing Null Inputs According to Policy

`sequence` and `traverse` in this lesson intentionally **reject null containers or null Optionals** via `Objects.requireNonNull`. Meanwhile, `parsePositiveInt(null)` returns empty because `null` is unvalidated raw input at the boundary.

The two policies mean different things: **raw null input** is data needing validation; **null in place of an Optional** is an API contract violation.

## 36. Practice Exercises

### Exercise 1 — Identifying Relationships

For each scenario, decide whether to use `flatMap`, `map2`, `or`, `sequence`, or `Optional.stream`:

1. Look up an employee, then look up that employee's department.
2. Given independent house number and street name, both are required to form an address.
3. Prefer work phone number, then personal phone number.
4. Parse 50 lines, accepting only if all 50 are valid.
5. Display all available phone numbers, skipping unprovided fields.

### Exercise 2 — `map` Creating Nested Optionals

Given:

```java
Optional<String> text = Optional.of("12");
```

Compare:

```java
text.map(value -> parsePositiveInt(value));
text.flatMap(value -> parsePositiveInt(value));
```

Write the exact return type of each expression and explain when two Optional layers might carry meaning.

### Exercise 3 — Combining Two Independent Fields

Write `record LoginData(String username, String otp)`. Use `map2` to combine two Optionals. Test all four Some/None combinations.

### Exercise 4 — Combining Three Fields

Create `ShippingInput(String country, String postalCode, int weightGrams)` from three Optionals. Use both nested `flatMap` and `map3`; explain the trade-off between brevity and abstraction level.

### Exercise 5 — Two Optional Fields

A user may provide email, phone, or both. Write a type holding all four combinations without losing data when only one channel exists. Explain why `map2` is unsuitable.

### Exercise 6 — Prioritized Fallback Sources

Write a function preferring a name from profile, then account, and finally a default value. Use `or` and distinguish it from `orElseGet`.

### Exercise 7 — Observing Laziness

Write two helpers printing a message when invoked. Place the backup helper in `or`'s supplier and compare with precomputing it before `or`. Predict call counts when the primary source has a value.

### Exercise 8 — Two Directions for Handling a List

Given:

```java
List<Optional<Integer>> values = List.of(
    Optional.of(3),
    Optional.empty(),
    Optional.of(7)
);
```

Produce:

1. A `List<Integer>` containing `[3,7]`.
2. An `Optional<List<Integer>>` requiring all three.
3. A list of indices of missing slots.

Explain why these three results serve three different contracts.

### Exercise 9 — `sequence` on an Empty List

Why should `sequence(List.of())` be `Optional.of(List.of())`? Add a "must have at least one element" invariant without altering the general definition of `sequence`.

### Exercise 10 — Fail-Fast `traverse`

Write `traverse` accepting `List<String>` and `parsePositiveInt`. Test with `["1","bad","3"]`; explain why the sequential implementation stops before the third line and why that fails if the UI needs to collect all errors.

### Exercise 11 — Preserving Failing Row Numbers

A CSV has 10 lines. Build a report containing successfully parsed rows with their original line numbers and errors with their line positions. Do not use `Optional.stream` in a way that drops indices.

### Exercise 12 — Building Checkout

Use `RawCheckout`, `Customer`, `CheckoutInput`, and `prepareCheckout` from the lesson. Test valid input, missing customer, invalid postal code, and quantity 0. Then chain rate lookup using `flatMap`.

### Exercise 13 — Upgrading from Optional to Structured Validation Errors

Replace `Optional<CheckoutInput>` with a type allowing success or a list of `FieldIssue`. State which checks can run independently and which errors can only be determined after `CheckoutInput` exists.

### Exercise 14 — Distinguishing `CompletableFuture` and Optional

Write two independent futures returning `Optional<String>`, combining them with `thenCombine` and `map2`. Then write a dependent task with `thenCompose`. Explain the difference between an **empty Optional** and a **failed future**.

### Exercise 15 — Three-State PATCH

Design `FieldUpdate<T>` with three branches: keep unchanged, clear, set new value. Why cannot a single `Optional<T>` represent all three states?

### Exercise 16 — Callback Returning Null

Try `Optional.of("x").map(x -> (String) null)` and `Optional.of("x").flatMap(x -> (Optional<String>) null)`. Compare the outcomes and state the policy to apply so bugs are not hidden.

### Exercise 17 — Testing Composition Laws

With `f: Integer → Optional<Integer>` accepting only even numbers and `g: Integer → Optional<String>` formatting a string, verify Monad left/right identity and associativity using `equals`. State the pure-function and null-policy conditions needed for valid reasoning.

### Exercise 18 — API Review

An API accepts `Optional<String> email` to update a profile. Analyze the ambiguities: does empty mean do not update or clear? Does it need validation error support? Try replacing it with clearly named records or a sealed interface.

## 37. Self-Assessment Questions

1. What information does `Optional<T>` model, and what does it not model?
2. Distinguish **data-dependent** from **independent yet jointly required**.
3. When should you use `map` versus `flatMap`?
4. Why can `Optional<Optional<T>>` appear?
5. How does `Optional.flatMap` handle a callback returning null?
6. How does `Optional.map` handle a mapper returning null?
7. Why does `findCustomer(id).flatMap(findAddress)` reflect dependency?
8. Is `map2` built into the JDK?
9. What does `map2` return when only one Optional is empty?
10. Why does `zip` differ from `or`?
11. When both email and phone may be missing independently, should you use `map2`?
12. How does "at least one" differ from "both"?
13. Does `Optional.or` prioritize the first source and use a lazy supplier?
14. How do `orElse` and `orElseGet` differ in computing fallback values?
15. Why does precomputing the backup prevent `or` from avoiding the already-paid cost?
16. How does `List<Optional<T>>` differ from `Optional<List<T>>`?
17. What does `Optional.stream` do for an empty Optional?
18. Why can `flatMap(Optional::stream)` lose indices?
19. What does `sequence` return when one element is missing?
20. What does `sequence` return on an empty input list?
21. How does `traverse` differ from `sequence` regarding mapper calls and early stopping?
22. Why cannot fail-fast collect all errors?
23. When do you need `Result<Option<T>,E>` instead of a plain Optional?
24. Why does Optional not replace transactions?
25. Does data independence imply parallel execution?
26. How do `thenCombine` and `thenCompose` differ in data dependency?
27. If a `CompletableFuture` fails, does Optional automatically turn into empty?
28. When is a three-branch sum type needed for PATCH?
29. Why should you not synchronize on an Optional?
30. Does Optional deep-copy inner objects?
31. Under what conditions do the Monad laws hold for `flatMap`?
32. How do you test `map2` thoroughly across all four cases?
33. What should a sequential `traverse` test check besides an empty result?
34. When is a clear `if` expression better than adding a generic helper?
35. Which business contract decides whether to keep all, pick by priority, or drop missing items?

## 38. Conclusion: Relationships Among Values Determine How to Compose

Start by asking: **"What is the relationship among these optional values?"** Only then choose the operation.

```text
Value A produces input to look up B?
    → flatMap: Optional<A> → (A → Optional<B>)

Values A and B are independent yet both required?
    → map2 / zip: Optional<A> × Optional<B> → Optional<R>

Multiple backup sources in priority order?
    → or: try next source when earlier source is missing

List of Optionals where every element must exist?
    → sequence: List<Optional<T>> → Optional<List<T>>

List of inputs to transform fail-fast?
    → traverse: List<A> × (A → Optional<B>) → Optional<List<B>>

Want only the present values?
    → flatMap(Optional::stream), accepting loss of missing positions
```

`map` and `flatMap` express transformations without repeating `null`/`isPresent` checks; `map2` and `sequence` enforce **"all must be present"**; `or` expresses prioritized **alternatives**; `Optional.stream` supports **partial acceptance**. Each has exactly **one data semantics**, so they must not be substituted for one another merely because all look concise.

When detailed errors, error accumulation, three-state updates, or async results are required, plain Optional is no longer enough. In those cases, use domain data types, `Validation`/`Result`, `CompletableFuture`, and proper I/O boundaries. **The most important functional programming mindset here is turning dependency, mandatory presence, and absence into typed, reason-able, testable contracts**, rather than cramming in as many combinators as possible.
