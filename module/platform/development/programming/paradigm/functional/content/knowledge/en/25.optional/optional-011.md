# Avoiding Nested Optionals and Distinguishing Missing Data from Business Errors

When a function **may fail to return a value**, Java often uses `Optional<T>` to represent two cases: **present** and **absent**. This is clearer than unexplained `null` returns. Yet when multiple lookup steps are chained together, it is easy to end up with `Optional<Optional<T>>`, or worse, turn **every error** into `Optional.empty()`. Those two habits cause distinct problems: **unnecessary structural nesting** and **losing the meaning of failures**.

For example, a customer who has not registered a shipping address is a *potentially missing data* situation; placing an order while the account is blocked is a **business rule rejection**; and an unreachable database is an **infrastructure failure**. If all three return `Optional.empty()`, callers cannot tell whether to prompt for an address, explain why the order was rejected, or retry once the service recovers.

This lesson belongs to the **Optional** chapter in the **FUNCTIONAL_PROGRAMMING** module. We apply pure functions, higher-order functions, composition, immutable data, and the **Option/Monad** concept to manage optionality while cleanly separating business error paths and side effects at system boundaries.

> **Java context:** Most examples use Java 17 or later so `record` and `sealed interface` can be combined when needed. `Optional`, `map`, and `flatMap` have existed since Java 8; `Optional.or`, `ifPresentOrElse`, and `stream` since Java 9; `isEmpty` since Java 11. Each snippet should be read as an independent scope when type names are redeclared.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Interpret `Optional<T>` accurately as the **presence or absence** of a value, not a general-purpose error type.
2. Predict when `map` produces `Optional<Optional<T>>` and use `flatMap` to **flatten** without losing meaningful information.
3. Distinguish flows where `Optional.empty()` is a valid result from flows requiring a **failure reason**.
4. Design clear type contracts for **not found**, **validation error**, **business rule rejection**, and **infrastructure failure**.
5. Use `Result`/`Either` (via Java `sealed interface`/`record`) to represent errors as data, combining with `Optional` when *no data* remains a normal outcome.
6. Use `orElse`, `orElseGet`, `or`, `orElseThrow`, and `ifPresentOrElse` accurately regarding **eager/lazy** semantics and side effects.
7. Design multi-step data-reading functions while avoiding overuse of `get`, `isPresent`, `null`, and `Optional` inside collections.
8. Test every error branch and evaluate trade-offs between typed error modeling and exceptions in real systems.

## 2. What Does Optional Represent?

In model terms, `Optional<T>` corresponds to the choice type:

\[
\operatorname{Option}(T) = \operatorname{None} + \operatorname{Some}(T).
\]

It states **whether a value of type `T` exists or not**; by itself it does not record **why** no value exists.

~~~java
import java.util.Optional;

Optional<String> known = Optional.of("An");
Optional<String> absent = Optional.empty();

System.out.println(known.isPresent()); // true
System.out.println(absent.isPresent()); // false
System.out.println(known.orElse("Guest")); // An
System.out.println(absent.orElse("Guest")); // Guest
~~~

Three common ways to create it:

| Creation method | Meaning | When input is `null` |
|---|---|---|
| `Optional.of(value)` | Asserts value must be present | Throws `NullPointerException` |
| `Optional.ofNullable(value)` | Converts nullable value to Optional | Returns `Optional.empty()` |
| `Optional.empty()` | Creates a result with no value | No payload |

**Important convention:** `Optional` never holds a `null` value inside. If you need to model "a value is present and that value itself is null", design a different type or revisit the domain requirement.

~~~java
Optional<String> emptyFromNull =
    Optional.ofNullable(null);

System.out.println(emptyFromNull.isEmpty()); // true
~~~

### When Does Optional Fit?

For instance, a lookup method that may **find no match**:

~~~java
record Product(String id, String name) {}

static Optional<Product> findById(
    java.util.Map<String, Product> catalog,
    String id
) {
    return Optional.ofNullable(catalog.get(id));
}
~~~

In this contract, a missing product is an **expected outcome**. Yet if the method also accesses a service that can fail, `Optional<Product>` is **insufficient to explain service failures** unless the contract chooses exceptions or another error mechanism.

## 3. Having No Data Is Not the Same as an Error

Distinguish three events:

1. **No data**: an optional shipping address has not been entered.
2. **Business error**: the user is blocked or the order exceeds the allowed limit.
3. **Infrastructure failure**: the database ran out of connections or the payment service timed out.

~~~text
Lookup / processing request
           │
           ├── Data present / processed successfully
           │
           ├── No data (when permitted by contract)
           │
           ├── Rejected by business rules
           │
           └── Unable to process due to infrastructure failure
~~~

If all three latter branches return `Optional.empty()`, the program **loses information**.

~~~java
// Anti-pattern: all failures turn into "no customer".
static Optional<Customer> loadCustomerBad(String id) {
    try {
        return Optional.ofNullable(database.find(id));
    } catch (RuntimeException error) {
        return Optional.empty(); // Masks timeouts and programming bugs too.
    }
}
~~~

`database.find(id)` is an illustrative call with no database declared in the snippet scope. **What to avoid** is catching exceptions too broadly and turning them into `empty`. Callers may assume "the customer does not exist" when the server is actually unresponsive.

### Questions for Choosing a Return Type

| Question | Modeling suggestion |
|---|---|
| Is absence the only normal non-value outcome to distinguish? | `Optional<T>` |
| Does the computation always yield `T` unless an error occurs? | `T` or an explicit error type |
| Need to explain **why** the operation failed? | `Result<T,E>`/`Either<E,T>` |
| Have both normal **not found** and failures? | `Result<Optional<T>,E>` or a three-branch result type |
| Is failure an unexpected error handled by outer-layer policy? | Exceptions with a clear contract may fit |

No single return type is best for every system. **The business meaning of the branches** determines the type.

## 4. How Does Nested Optional Arise?

Suppose a user may not have provided contact info yet:

~~~java
import java.util.Optional;

record Contact(String email) {}

record User(String id, Optional<Contact> contact) {}

Optional<User> maybeUser = Optional.of(
    new User("U-1", Optional.of(new Contact("a@example.com")))
);
~~~

We want the email if both user and contact are present. Using `map` with a function that **returns Optional** creates two layers:

~~~java
Optional<Optional<Contact>> nested =
    maybeUser.map(User::contact);
~~~

`Optional<Optional<Contact>>` reads as:

- Outer layer: **whether the user exists**.
- Inner layer: **whether the user has a contact**.

That can represent three real states:

1. No user.
2. User exists, no contact.
3. User exists and has a contact.

However, many pipelines **do not need to retain per-step absence reasons**; the goal is simply "is there a final contact or not?". In that case, two Optional layers complicate code without adding value.

## 5. Where Exactly Do `map` and `flatMap` Differ?

Given `Optional<A>`, `map` takes a function \(A\rightarrow B\) and returns `Optional<B>`:

\[
\operatorname{map}:
\operatorname{Optional}(A)
\times (A\rightarrow B)
\rightarrow \operatorname{Optional}(B).
\]

~~~java
Optional<String> name = Optional.of("An");

Optional<Integer> length =
    name.map(String::length);

System.out.println(length.orElse(-1)); // 2
~~~

When the supplied function **returns `Optional<B>`**, `map` wraps that result inside one more Optional layer:

~~~java
static Optional<Integer> parsePositive(String text) {
    try {
        int number = Integer.parseInt(text);
        return number > 0
            ? Optional.of(number)
            : Optional.empty();
    } catch (NumberFormatException invalid) {
        return Optional.empty();
    }
}

Optional<String> text = Optional.of("42");

Optional<Optional<Integer>> nested =
    text.map(value -> parsePositive(value));
~~~

This example assumes `parsePositive` and the call site are in the same class. The nested result is a **direct consequence of the mapper's return type**. Here `parsePositive` acts as a filter "is there a valid positive integer?", intentionally collapsing malformed strings and non-positive integers into empty. **If callers need to know why the input was invalid, return `Result<Integer,ParseError>` instead of `Optional<Integer>`.**

With `flatMap`, Java expects the mapper to already return an `Optional<B>` and **does not add another wrapper layer**:

\[
\operatorname{flatMap}:
\operatorname{Optional}(A)
\times (A\rightarrow\operatorname{Optional}(B))
\rightarrow\operatorname{Optional}(B).
\]

~~~java
Optional<Integer> flat =
    text.flatMap(value -> parsePositive(value));

System.out.println(flat.orElse(-1)); // 42
~~~

**Pragmatic rule:**

- Mapper returns a plain value `B` → use `map`.
- Mapper returns `Optional<B>` → usually use `flatMap`.

This is the same idea as **Monad's `bind`/`flatMap`**: chaining computations in a "potentially missing value" context without growing an extra wrapper at every step.

## 6. Explicitly Flattening Two Optional Layers

If an API hands you `Optional<Optional<T>>` and you **genuinely only need the final present/absent result**, you can do:

~~~java
import java.util.Optional;

Optional<Optional<String>> nested =
    Optional.of(Optional.of("hello"));

Optional<String> flattened =
    nested.flatMap(inner -> inner);

System.out.println(flattened.orElse("none")); // hello
~~~

Another way to write it:

~~~java
Optional<String> same =
    nested.flatMap(java.util.function.Function.identity());
~~~

`Function.identity()` simply returns its input argument; here that argument is an `Optional<String>`. Pick whichever style your team finds easier to read.

### Case Table

| Input value | After flattening | Loss of distinction? |
|---|---|---|
| `Optional.empty()` | `Optional.empty()` | May lose the "outer missing" branch |
| `Optional.of(Optional.empty())` | `Optional.empty()` | May lose the "inner empty" branch |
| `Optional.of(Optional.of("A"))` | `Optional.of("A")` | Preserves `"A"` content |

If the two kinds of absence **carry different meanings in the domain**, do not flatten mechanically. Name the cases with explicit types instead of forcing readers to decode meaning from Optional nesting depth.

## 7. Multi-Step Lookup Chains: Prefer `flatMap`

Suppose a system might have no account, an account might have no profile, and a profile might have no address:

~~~java
import java.util.Optional;

record Address(String city) {}
record Profile(Optional<Address> address) {}
record Account(Optional<Profile> profile) {}

static Optional<String> city(Optional<Account> maybeAccount) {
    return maybeAccount
        .flatMap(Account::profile)
        .flatMap(Profile::address)
        .map(Address::city);
}
~~~

~~~java
Account complete = new Account(
    Optional.of(new Profile(
        Optional.of(new Address("Hanoi"))
    ))
);

System.out.println(
    city(Optional.of(complete)).orElse("Unset")
); // Hanoi

System.out.println(
    city(Optional.empty()).orElse("Unset")
); // Unset
~~~

The pipeline expresses: **if the previous step produced a value, run the next step; otherwise stop mapping and preserve absence**. We avoid `isPresent`, `get`, or nested `if` trees.

### When Should the Data Model Change Instead?

If an `Account` is always required to have a `Profile`, do not declare `Optional<Profile>` merely "in case of null". Express the invariant directly:

~~~java
record Account(Profile profile) {
    Account {
        java.util.Objects.requireNonNull(profile);
    }
}
~~~

**Placing Optional only where data is genuinely optional in the domain** reduces nesting at the root instead of relying on `flatMap` to clean it up afterward.

## 8. `Optional.map` and Null: Do Not Rely on It Intentionally

Java's `Optional.map` uses `ofNullable`-equivalent semantics on the mapper's result, so **a mapper returning null yields `Optional.empty()`**:

~~~java
Optional<String> name = Optional.of("An");

Optional<String> mapped =
    name.map(_name -> null);

System.out.println(mapped.isEmpty()); // true
~~~

This can conceal bugs in a mapper that **was expected to return a value**:

~~~java
// Can accidentally turn a "returned null" bug into "no data".
Optional<String> display =
    maybeUser.map(user -> legacyService.displayName(user));
~~~

By contrast, `flatMap`'s mapper **must return a non-null Optional**. If the mapper returns `null` instead of `Optional.empty()`, Java throws `NullPointerException`:

~~~java
Optional.of("x")
    .flatMap(value -> Optional.<String>empty()); // Valid.

// Optional.of("x").flatMap(value -> null);
// Throws NullPointerException.
~~~

**Principle:** never write public functions with an ambiguous contract "sometimes returns null, sometimes Optional". If integrating a legacy nullable API, convert once at the **boundary** with `Optional.ofNullable` and keep downstream layers consistent.

## 9. Not Every Nested Optional Is Wrong

An `Optional<Optional<T>>` can intentionally represent three states:

1. **Do not apply a change**.
2. **Apply and clear the current value**.
3. **Apply and set a new value**.

For example, a configuration patch:

~~~java
record PatchRequest(
    java.util.Optional<java.util.Optional<String>> nicknameChange
) {}
~~~

By technical convention:

- `Optional.empty()`: nickname was not mentioned.
- `Optional.of(Optional.empty())`: request to clear nickname.
- `Optional.of(Optional.of("An"))`: request to set `"An"`.

**Logically there are three states**, yet encoding them in two Optional layers makes APIs hard to read and vulnerable to an accidental `flatMap` collapsing the distinction.

A clearly named type is better:

~~~java
sealed interface NicknameUpdate
    permits KeepNickname, ClearNickname, SetNickname {}

record KeepNickname() implements NicknameUpdate {}
record ClearNickname() implements NicknameUpdate {}
record SetNickname(String value) implements NicknameUpdate {
    SetNickname {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "nickname must not be blank"
            );
        }
    }
}
~~~

This is a **sum type / ADT** with three named variants. The compiler helps callers recognize every case; nobody has to remember which Optional depth encodes which action.

### Do Not Use Nested Optionals as an Error Channel

Outer `Optional.empty()` should not arbitrarily represent "database failed" while inner `Optional.empty()` represents "no data". That distinction is invisible in the type and very easy to mishandle. **Using tagged error types** is far more reliable.

## 10. Lookup Contracts: Not Found Differs from Failure

Consider a repository:

~~~java
interface CustomerRepository {
    Optional<Customer> findById(String id);
}
~~~

This signature is clear enough **if** the contract is: the repository succeeds on lookup; if the ID does not exist, it returns `empty`; infrastructure errors are handled separately, such as throwing specialized exceptions.

If the team wants **infrastructure errors visible in the return type**, change the signature:

~~~java
interface CustomerRepository {
    Result<Optional<Customer>, RepositoryError> findById(String id);
}
~~~

Now we have:

\[
\operatorname{Result}(\operatorname{Optional}(Customer), RepositoryError).
\]

Read as:

- `Ok(Some(customer))`: lookup succeeded and found the customer.
- `Ok(None)`: lookup succeeded and no customer existed.
- `Err(error)`: lookup could not complete per contract.

This model is **not a nested Optional**; it combines two contexts with distinct meanings: *presence of data* and *success/failure of the operation*.

## 11. Building a Simple `Result`/`Either` in Java

Standard Java **does not provide a generic `Result<T,E>`** like some functional libraries. We can model it with `sealed interface` and `record` (Java 17+):

~~~java
import java.util.Objects;

sealed interface Result<T, E> permits Ok, Err {}

record Ok<T, E>(T value) implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value, "value");
    }
}

record Err<T, E>(E error) implements Result<T, E> {
    Err {
        Objects.requireNonNull(error, "error");
    }
}
~~~

Example:

~~~java
enum RepositoryError {
    TIMEOUT,
    UNAVAILABLE,
    ACCESS_DENIED
}

record Customer(String id, boolean active) {}

Result<Optional<Customer>, RepositoryError> found =
    new Ok<>(
        Optional.of(new Customer("C-1", true))
    );

Result<Optional<Customer>, RepositoryError> absent =
    new Ok<>(Optional.empty());

Result<Optional<Customer>, RepositoryError> failed =
    new Err<>(RepositoryError.TIMEOUT);
~~~

These three values are **structurally distinct**; no information is lost behind a shared `Optional.empty()`.

### Why Is a Sealed Interface Helpful?

`Result` permits only the two implementations `Ok` and `Err` within its declared scope. Designers can add combinators, branching, and exhaustive tests. If a function needs to return found/not-found/error, you can also create **three distinct domain records** instead of `Result<Optional<T>,E>`.

**Caution:** `Result` here is a minimal pattern. Production libraries may add `map`, `flatMap`, `mapError`, variance rules, and utilities. Do not build a complex monad framework just for one small lookup method.

## 12. When to Use `Result<Optional<T>,E>`?

This pattern is useful when:

- **"Not found"** is a valid outcome, not an operation failure.
- Reading data can fail and **callers must distinguish failures to decide next steps**.
- A workflow needs specific infrastructure errors for retries, monitoring, or tailored messages.

For instance, with the same lookup result, callers can interpret it as:

| State of `Result<Optional<Customer>,RepositoryError>` | Appropriate message |
|---|---|
| `Ok(Optional.of(customer))` | "Found: " with ID |
| `Ok(Optional.empty())` | "No customer found" |
| `Err(RepositoryError.TIMEOUT)` | "Unable to look up due to timeout" |

Manual branching via `instanceof` in Java can involve unsafe generic casts; specifically, do not write `instanceof Ok<T,E>` with generic type arguments that cannot be checked at runtime. Instead of repeating type checks everywhere, **put the branching into a `fold` method on `Result`**. It takes two strongly typed callbacks: one for success and one for error. The next section provides a complete reusable version.

## 13. `Result` with Clear `fold` Requiring No Casts

To avoid generic casts, declare an abstract method on `Result` and implement it in each record. This is a **standalone, complete** version replacing the minimal sketch in Section 11 when you need a compilable, reusable API:

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E>
    permits Ok, Err {

    <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    );
}

record Ok<T, E>(T value) implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value);
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    ) {
        return onOk.apply(value);
    }
}

record Err<T, E>(E error) implements Result<T, E> {
    Err {
        Objects.requireNonNull(error);
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    ) {
        return onErr.apply(error);
    }
}
~~~

Usage:

~~~java
Result<Optional<Customer>, RepositoryError> lookup =
    new Ok<>(Optional.empty());

String message = lookup.fold(
    maybeCustomer -> maybeCustomer
        .map(customer -> "Found " + customer.id())
        .orElse("Not found"),
    error -> "Repository error: " + error
);

System.out.println(message); // Not found
~~~

`fold` separates the **success** and **error** branches without `instanceof`/casts in business code. When the success branch holds an Optional, we continue handling **present/absent data** via `map`/`orElse`.

**Key point:** You are not forced to pick only one of Optional or Result. They express **two orthogonal dimensions of information** and compose cleanly when the contract demands both.

## 14. From Business Errors to Named Types

Consider an **order placement** operation requiring an existing, active customer and an amount within limits:

~~~java
sealed interface OrderError
    permits CustomerMissing, AccountBlocked, LimitExceeded {}

record CustomerMissing(String customerId)
    implements OrderError {}

record AccountBlocked(String customerId)
    implements OrderError {}

record LimitExceeded(long limitCents, long requestedCents)
    implements OrderError {}

record OrderAccepted(String customerId, long totalCents) {}
~~~

We can write a **pure business** function taking the customer and total cents:

~~~java
static Result<OrderAccepted, OrderError> decideOrder(
    Customer customer,
    long requestedCents,
    long limitCents
) {
    if (!customer.active()) {
        return new Err<>(new AccountBlocked(customer.id()));
    }
    if (requestedCents < 0 || requestedCents > limitCents) {
        return new Err<>(
            new LimitExceeded(limitCents, requestedCents)
        );
    }
    return new Ok<>(
        new OrderAccepted(customer.id(), requestedCents)
    );
}
~~~

When the customer is not found, the **order-placement workflow** treats that as a business error, even though the **lookup operation** treated it as normal absence.

Thus:

- At the repository layer: `Optional<Customer>` may be right.
- At the command layer "place order for a customer that must exist": `CustomerMissing` is a named error.

**The same real-world event changes meaning by context.** Never decide that all missing data is an error, nor that every not-found case is always a valid outcome.

## 15. Converting `Optional.empty` to an Error at the Right Boundary

A helper requiring mandatory data can convert Optional to Result:

~~~java
import java.util.Optional;
import java.util.function.Supplier;

static <T, E> Result<T, E> requireValue(
    Optional<T> maybeValue,
    Supplier<? extends E> error
) {
    return maybeValue.<Result<T, E>>map(
        value -> new Ok<>(value)
    ).orElseGet(
        () -> new Err<>(error.get())
    );
}
~~~

Usage:

~~~java
Optional<Customer> lookup = Optional.empty();

Result<Customer, OrderError> requiredCustomer =
    requireValue(
        lookup,
        () -> new CustomerMissing("C-404")
    );
~~~

`error` is a `Supplier` so that **the error is constructed only when data is truly absent**. Not every `empty` needs to become an error; convert it only when **the contract of the current operation demands the value exist**.

### Why Not Use `orElseThrow` Everywhere?

~~~java
Customer customer = lookup.orElseThrow(
    () -> new IllegalArgumentException("Missing customer")
);
~~~

This is valid when the calling layer uses **exception-based error handling**. But when a missing customer is an expected outcome to display or aggregate with other business errors, `Result` makes the failure paths visible directly in the signature.

## 16. Using `Optional.orElse` Properly with Eager Evaluation

These two calls differ in **when the default is computed**:

~~~java
Optional<String> maybeName = Optional.of("An");

String name1 = maybeName.orElse(buildDefaultName());
String name2 = maybeName.orElseGet(
    () -> buildDefaultName()
);
~~~

`orElse(defaultValue)` takes an **already-computed argument value**; Java must evaluate `buildDefaultName()` before calling `orElse`, even when the Optional already holds `"An"`. `orElseGet(supplier)` calls the supplier only when the Optional is empty.

A self-contained example:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

String eager = Optional.of("An").orElse(
    "Guest-" + calls.incrementAndGet()
);
System.out.println(calls.get()); // 1

String lazy = Optional.of("An").orElseGet(
    () -> "Guest-" + calls.incrementAndGet()
);
System.out.println(calls.get()); // Still 1.
~~~

**Principle:** use `orElseGet` when the fallback has cost or side effects, and `orElse` when the default is simple and already available. Even then, do not misuse fallbacks to hide errors that must be distinguished.

## 17. `Optional.or`: Trying an Alternative Source Without Hiding Errors

`Optional.or` (Java 9+) accepts a `Supplier<Optional<T>>`, invoked only if the current Optional is empty:

~~~java
Optional<String> primary = Optional.empty();

Optional<String> selected = primary.or(
    () -> Optional.of("fallback")
);

System.out.println(selected.orElse("none")); // fallback
~~~

This fits **multiple alternative value sources**:

~~~java
static Optional<String> preferredLocale(
    Optional<String> requestLocale,
    Optional<String> profileLocale,
    Optional<String> appLocale
) {
    return requestLocale
        .or(() -> profileLocale)
        .or(() -> appLocale);
}
~~~

However, **never** interpret `Optional.empty()` from a source as "if that source errored, silently try another source"—unless business policy explicitly permits ignoring that failure and monitors it properly. `or` expresses **missing value**, not infrastructure errors.

`or` also requires the supplier to return a **non-null Optional**; if the callback returns null, Java throws `NullPointerException`.

## 18. `orElseThrow`, `ifPresentOrElse`, and Handling at the Edges

When an input is **required to be present** by contract:

~~~java
static String requireName(Optional<String> maybeName) {
    return maybeName.orElseThrow(
        () -> new IllegalArgumentException(
            "Name is required"
        )
    );
}
~~~

Throwing an exception can be appropriate at a **validation boundary** or where an API intentionally uses exceptions. What matters is keeping the right **error type and context**.

When performing actions across both branches:

~~~java
Optional<String> maybeCode = Optional.of("A1");

maybeCode.ifPresentOrElse(
    code -> System.out.println("Code present: " + code),
    () -> System.out.println("No code")
);
~~~

`ifPresentOrElse` returns `void` and is typically used at **side-effect boundaries** (logging, UI, service calls). For pure value-returning logic, `map`/`orElseGet` or `Result.fold` composes more easily.

### Limiting `Optional.get`

~~~java
// Error-prone unless presence is proven.
// String value = maybeCode.get();
~~~

`get()` throws `NoSuchElementException` when the Optional is empty. There is no reason to write:

~~~java
if (maybeCode.isPresent()) {
    return maybeCode.get();
}
return "unknown";
~~~

when:

~~~java
return maybeCode.orElse("unknown");
~~~

expresses the exact same intent directly. There are cases where `get` follows a valid check, yet **do not make it the default way to consume Optional**.

## 19. Why Is `List<Optional<T>>` Often a Design Smell?

When we want to collect results that **genuinely hold values**, a list of Optionals usually needs flattening:

~~~java
import java.util.List;
import java.util.Optional;

List<Optional<String>> maybeNames = List.of(
    Optional.of("An"),
    Optional.empty(),
    Optional.of("Bình")
);

List<String> names = maybeNames.stream()
    .flatMap(Optional::stream)
    .toList();

System.out.println(names); // [An, Bình]
~~~

`Optional.stream()` (Java 9+) emits a **0- or 1-element** stream, convenient for dropping empty values in a pipeline. This is the transformation:

\[
\operatorname{List}(\operatorname{Option}(T))
\rightarrow\operatorname{List}(T)
\]

when the policy is **discarding absent elements**.

### When Must Empty Elements Not Be Dropped?

If each slot in the list corresponds to **one data row**, dropping `Optional.empty()` can lose indices and make it hard to tie errors back to their source lines:

~~~java
record RowResult(int line, Optional<String> value) {}
~~~

When each row needs a specific error, prefer:

~~~java
record RowError(int line, String message) {}
// A result of type Result<RowValue, RowError> per row
// preserves both the data and the error's position.
~~~

Do not automatically call `flatMap(Optional::stream)` before checking whether **dropping items is semantically right**.

## 20. Optional in Records, Fields, and Parameters: Contract Considerations

Java `Optional` was designed mainly to express **return types that may have no value**. It does not belong in every field or parameter:

~~~java
record UserProfile(String id, Optional<String> nickname) {}
~~~

This pattern can be intentional, yet consider:

- Compatibility with the serialization/ORM frameworks in use.
- Extra wrapper overhead in long-lived objects.
- Does the constructor permit `nickname` itself to be `null`? If so, we created **three representations** instead of two.
- Could the field be expressed more clearly by an ADT with its own invariants?

One way to curb invalid states:

~~~java
import java.util.Objects;
import java.util.Optional;

record Profile(String id, Optional<String> nickname) {
    Profile {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(nickname, "nickname");
    }
}
~~~

Do not declare `Optional` merely to avoid defining domain invariants. If nickname is **required**, use validated `String nickname`; if nickname is **optional**, Optional may fit, provided it aligns with project conventions.

### Do Not Take Optional in Every Method Parameter

~~~java
// Usually easier to call and harder to misuse:
static String greeting(String name) {
    return "Hello, " + name;
}
~~~

If a method has default-selection logic, an overload taking a normal value or a dedicated state-modeling type is often clearer than forcing every caller to construct `Optional.of(...)`.

## 21. Optional with Primitives: `OptionalInt`, `OptionalLong`, `OptionalDouble`

For numeric results that may be missing, Java offers:

~~~java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt firstEven = IntStream.of(1, 3, 4, 6)
    .filter(n -> n % 2 == 0)
    .findFirst();

System.out.println(firstEven.orElse(-1)); // 4
~~~

`OptionalInt` avoids boxing `int` to `Integer` while keeping absence explicit. Likewise `OptionalLong` and `OptionalDouble`. They do not have every combinator of `Optional<T>`; if complex `flatMap` chains are needed, pick an appropriate representation instead of assuming every method exists.

**Do not use sentinel numbers like `-1` in place of Optional** when `-1` could be valid data or makes readers guess which number encodes "not found".

## 22. Optional and Exceptions: Two Strategies That Can Cooperate

You do not need to convert every exception into `Result`, nor force every failure through exceptions:

| Situation | A well-grounded option |
|---|---|
| Lookup succeeded, nothing found | `Optional.empty()` |
| Invalid input per API contract (precondition violated) | `IllegalArgumentException` or validation result |
| Order rejected as an expected business outcome | `Result<OrderAccepted,OrderError>` |
| Programming bug such as bad dereference | Exception, fix the bug; never mask with `empty` |
| Timeout or unresponsive database | Specialized exception or `Result<Optional<T>,RepoError>` |
| Legacy API returning null when absent | Convert with `Optional.ofNullable` at the boundary |
| Async operation that can fail | `CompletableFuture<Result<Optional<T>,E>>` or future failing exceptionally per contract |

Especially with `CompletableFuture<Optional<T>>`, an `Optional.empty()` **cannot substitute** for a `Future` completing exceptionally due to failure. When failures must be typed, use an explicit error-branch result type or outer-layer exception handling.

### Do Not Turn Programming Bugs into "Not Found"

~~~java
// Anti-pattern:
try {
    return Optional.of(service.read(id));
} catch (Exception any) {
    return Optional.empty();
}
~~~

Overly broad `catch(Exception)` swallows `NullPointerException` from bugs, parse errors, network errors, and logic bugs. Users receive a misleading "not found" message and the system loses diagnostic signals.

## 23. Chaining `Result` Computations with `flatMap` While Preserving Errors

`flatMap` on `Result` works much like on `Optional`: if in the `Ok` branch, run the next step; if in the `Err` branch, **preserve the error** and skip subsequent steps.

A functional-style interface can define:

~~~java
import java.util.function.Function;

sealed interface Result<T, E> permits Ok, Err {
    <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    );

    default <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> next
    ) {
        return fold(
            next::apply,
            error -> new Err<>(error)
        );
    }
}
~~~

Here `Ok` and `Err` implement `fold` just like the complete example in Section 13. Assuming `next` never returns null and triggers no out-of-contract side effects:

\[
\operatorname{flatMap}(\operatorname{Ok}(a),f)=f(a)
\]

\[
\operatorname{flatMap}(\operatorname{Err}(e),f)=\operatorname{Err}(e).
\]

This preserves **the failure reason** across chains of fallible computations. It differs from `Optional.flatMap` in that `Optional.empty` conveys only *no value*, whereas `Err(e)` carries a payload explaining the error.

### Do Not Confuse with Accumulating Multiple Validation Errors

A `Result.flatMap` chain typically **stops at the first error**. If the domain needs to **collect all errors** (e.g., three invalid fields in a form), use an error-accumulating `Validation` type, a collector, or another algorithm. Not every Monad automatically merges multiple independent errors.

## 24. Case Study: Lookup and Order-Creation API

Let's design two layers:

1. **Repository**: may not find a customer; may suffer infrastructure failure.
2. **Business logic**: if not found, yield `CustomerMissing`; if blocked, yield `AccountBlocked`; if valid, yield an order decision.

Data types:

~~~java
record Customer(String id, boolean active) {}

enum RepoError {
    UNAVAILABLE,
    TIMEOUT
}

sealed interface OrderError
    permits CustomerMissing, AccountBlocked, RepositoryFailure {}

record CustomerMissing(String id) implements OrderError {}
record AccountBlocked(String id) implements OrderError {}
record RepositoryFailure(RepoError cause) implements OrderError {}

record OrderDecision(String customerId, long amountInCents) {}

interface CustomerPort {
    Result<Optional<Customer>, RepoError> find(String id);
}
~~~

A `fold`-style workflow:

~~~java
static Result<OrderDecision, OrderError> decide(
    CustomerPort port,
    String id,
    long amountInCents
) {
    Result<Optional<Customer>, RepoError> lookup = port.find(id);

    return lookup.fold(
        maybeCustomer -> maybeCustomer
            .<Result<OrderDecision, OrderError>>map(customer -> {
                if (!customer.active()) {
                    return new Err<>(new AccountBlocked(id));
                }
                return new Ok<>(
                    new OrderDecision(customer.id(), amountInCents)
                );
            })
            .orElseGet(
                () -> new Err<>(new CustomerMissing(id))
            ),
        repoError -> new Err<>(
            new RepositoryFailure(repoError)
        )
    );
}
~~~

This code **never turns a timeout into not found**. All branches remain distinct:

| Repository outcome | Workflow outcome |
|---|---|
| `Ok(Optional.of(activeCustomer))` | `Ok(OrderDecision)` |
| `Ok(Optional.of(blockedCustomer))` | `Err(AccountBlocked)` |
| `Ok(Optional.empty())` | `Err(CustomerMissing)` |
| `Err(RepoError.TIMEOUT)` | `Err(RepositoryFailure(TIMEOUT))` |

In a real system, rules on amount, limits, and ID validity must also be defined. This example focuses on **not losing the distinction between absence and failure**, not implementing a complete order pipeline.

### Side-Effect Boundaries

`port.find(id)` may call a database, making `decide` a **side-effecting orchestrator** when the real port does I/O. Decision logic on `Customer` and `amountInCents` can be extracted into a **pure function** testable without any database:

~~~java
static Result<OrderDecision, OrderError> evaluateCustomer(
    Customer customer,
    long amountInCents
) {
    return customer.active()
        ? new Ok<>(new OrderDecision(customer.id(), amountInCents))
        : new Err<>(new AccountBlocked(customer.id()));
}
~~~

This split reflects **functional core / imperative shell**: pure business decisions, data access at the edges, and errors preserved per contract.

## 25. Testing Branches with Fake Repositories

We can supply the `CustomerPort` dependency as a fake function; since the API has a single abstract method, lambdas work directly:

~~~java
CustomerPort found = id -> new Ok<>(
    Optional.of(new Customer(id, true))
);

CustomerPort missing = id ->
    new Ok<>(Optional.empty());

CustomerPort blocked = id -> new Ok<>(
    Optional.of(new Customer(id, false))
);

CustomerPort broken = id ->
    new Err<>(RepoError.TIMEOUT);
~~~

Checking all four branches separately:

~~~java
static void verifyWorkflow() {
    Result<OrderDecision, OrderError> ok =
        decide(
            id -> new Ok<>(Optional.of(new Customer(id, true))),
            "C-1",
            10_000
        );

    Result<OrderDecision, OrderError> missing =
        decide(id -> new Ok<>(Optional.empty()), "C-404", 10_000);

    Result<OrderDecision, OrderError> blocked =
        decide(
            id -> new Ok<>(Optional.of(new Customer(id, false))),
            "C-2",
            10_000
        );

    Result<OrderDecision, OrderError> failure =
        decide(
            id -> new Err<>(RepoError.TIMEOUT),
            "C-3",
            10_000
        );

    assert ok.fold(
        decision -> decision.customerId().equals("C-1"),
        error -> false
    );

    assert missing.fold(
        decision -> false,
        error -> error instanceof CustomerMissing
    );

    assert blocked.fold(
        decision -> false,
        error -> error instanceof AccountBlocked
    );

    assert failure.fold(
        decision -> false,
        error -> error instanceof RepositoryFailure
    );
}
~~~

Run with `-ea` to enable Java assertions, or use JUnit in your project. Each fake is an **explicitly passed function/capability**, requiring no global repository replacement. These unit tests verify the model itself; integration tests are still needed to confirm the real database adapter separates **not found** from **access errors**.

## 26. Testing `Optional.flatMap` and Related Laws

For `Optional<T>` and pure functions returning Optional, we expect laws such as:

**Left identity:**

\[
\operatorname{Optional.of}(a).\operatorname{flatMap}(f)\equiv f(a).
\]

**Right identity:**

\[
m.\operatorname{flatMap}(\operatorname{Optional::of})\equiv m.
\]

**Associativity:**

\[
m.\operatorname{flatMap}(f).\operatorname{flatMap}(g)
\equiv
m.\operatorname{flatMap}(x\mapsto f(x).\operatorname{flatMap}(g)).
\]

In Java, this means **value/branch equivalence**, not requiring two Optionals to share the same object reference:

~~~java
import java.util.Optional;
import java.util.function.Function;

Function<Integer, Optional<Integer>> positive =
    n -> n > 0 ? Optional.of(n) : Optional.empty();

Function<Integer, Optional<String>> asText =
    n -> Optional.of("N=" + n);

Optional<Integer> m = Optional.of(5);

Optional<String> left = m.flatMap(positive).flatMap(asText);
Optional<String> right = m.flatMap(
    n -> positive.apply(n).flatMap(asText)
);

assert left.equals(right);
~~~

These laws hold only when mappers obey the Java contract (no null return) and have no side effects altering observable behavior across groupings. `Optional.flatMap` **composes absence**; it does not turn side-effecting callbacks into pure functions.

## 27. Common Anti-Patterns

| Anti-pattern | Problem | Improvement |
|---|---|---|
| `maybe.map(x -> findOptional(x))` | Creates unnecessary `Optional<Optional<T>>` | `flatMap` |
| Calling `flatMap` on every mapper | Mapper must return Optional | `map` for mappers returning plain values |
| `catch(Exception) { return Optional.empty(); }` | Masks infrastructure and programming bugs | Preserve error kinds via specialized exceptions or `Result` |
| `Optional.empty()` to signal "business rejection" | Loses rejection reason | `Err(BusinessError)` |
| `Optional.of(valueMayBeNull)` | Can throw NPE | `ofNullable` at nullable boundary if null is valid absence |
| `Optional.ofNullable(null)` to represent parse error | Cannot tell what failed | `Result<T,ParseError>` or appropriate exception |
| `isPresent()` then `get()` everywhere | Nested branches, easy to miss empty | `map`, `flatMap`, `orElseGet` |
| `orElse(expensiveOrSideEffect())` | Fallback runs even when Optional is present | `orElseGet` |
| Using `flatMap(Optional::stream)` for every `List<Optional<T>>` | Can lose positions/error rows | Keep line info/`Result` when needed |
| `Optional<Optional<T>>` for three-state patch | Hard to read, easy to flatten away a branch | ADT with named cases |
| Putting Optional in every field and parameter | Heavy APIs, friction with frameworks | Use where absence belongs to the contract |
| Turning infrastructure failures into not-found | Prevents proper retries/monitoring | `Result<Optional<T>,E>` |
| `orElseThrow` for every empty value | Turns valid absence into exceptions | Use fallbacks/Option when contract permits |
| Using `Result.flatMap` to collect all validation errors | Typically keeps only the first error | Error-accumulating `Validation` if domain requires it |

## 28. Return-Type Selection Process

When designing a function that might not return a value, ask in order:

1. **Can the value be missing in the data model?** If not, return `T` and enforce invariants.
2. **Is absence considered a valid outcome of this feature?** If yes, `Optional<T>` may suffice.
3. **Can the function fail for reasons callers need to know?** If yes, design `Result<T,E>` or explicit exceptions.
4. **Do both normal absence and failures exist?** `Result<Optional<T>,E>` or a three-branch type is a strong candidate.
5. **Do absent branches mean different things?** Use named variants; do not implicitly encode semantics in Optional depth.
6. **What does the mapper return?** `T -> U` uses `map`; `T -> Optional<U>` uses `flatMap`.
7. **Need a default value?** `orElse` for ready-made values, `orElseGet` for lazy fallbacks.
8. **Need to try an alternative source?** `or` fits when it is *absence*, not an error that must be reported.
9. **Are there side effects?** Keep I/O and exception handling at edges; prefer a pure decision core.
10. **Are all branches tested?** At minimum cover success, missing, business rejection, and infrastructure failure whenever possible.

## 29. Practice Exercises

**Exercise 1 — Choosing `map` vs `flatMap`.** Given `Optional<User>` and `User::profile` returning `Optional<Profile>`, state the result types of `map` and `flatMap`.

**Exercise 2 — Flattening.** Write two ways to convert `Optional<Optional<String>>` into `Optional<String>`. Which two empty cases get merged together?

**Exercise 3 — Absence or Error?** Classify: missing avatar, blocked account, malformed username, database timeout. For a profile-display feature, which can be Optional and which need error types?

**Exercise 4 — Do not swallow exceptions.** Fix a function that catches all `RuntimeException`s and returns `Optional.empty()`. Propose a return type when not found and database failures must be separated.

**Exercise 5 — `Optional.ofNullable`.** How do `Optional.of(null)` and `Optional.ofNullable(null)` differ? When should each be used?

**Exercise 6 — Null trap in mappers.** What does a mapper returning null cause in `Optional.map`? What does a mapper returning null cause in `Optional.flatMap`?

**Exercise 7 — Three-state patch.** Why can `Optional<Optional<String>>` hold three states useful for patching? Design an ADT with clear variant names instead.

**Exercise 8 — Lazy fallback.** Given `Optional.of("A")` and a `fallback()` incrementing a counter, compare how many times `fallback()` is called with `orElse(fallback())` versus `orElseGet(() -> fallback())`.

**Exercise 9 — Backup sources.** Write a function choosing locale from request → profile → app using `Optional.or`. Why should that same mechanism not be used to hide a profile-service timeout?

**Exercise 10 — `Optional.stream`.** Convert `List<Optional<Integer>>` into `List<Integer>` dropping empty values. State a situation where empty slots should not be dropped.

**Exercise 11 — Require value.** Write `requireValue` converting `Optional<T>` to `Result<T,E>` via `map` and `orElseGet`. When does it construct the error?

**Exercise 12 — Order placement.** Design four outcome branches for a workflow: active customer found, not found, blocked, repository timeout. Should a single `Optional<OrderDecision>` represent all four?

**Exercise 13 — Optional in fields.** What invalid state can `record Profile(Optional<String> nickname)` encounter if the constructor does not validate? Show how to validate it.

**Exercise 14 — `Result.flatMap`.** For `Err(e)`, what must `flatMap(next)` do? How does it differ in information from `Optional.empty()`?

**Exercise 15 — Optional law.** Prove by cases (present/empty) that `m.flatMap(Optional::of)` equals `m`, where `m` is a valid Optional.

**Exercise 16 — Accumulating validation.** A form has three invalid fields and must display all three messages at once. Why might a fail-fast `Result.flatMap` chain be unsuitable?

**Exercise 17 — Testing.** List at least four fake repositories and checks needed to guarantee a timeout never turns into "not found".

**Exercise 18 — Architecture.** Contrast the purity of a data-only `evaluateCustomer` function with `decide(port,id)` querying a repository. How do you minimize tests requiring a real database?

### Answer Hints

1. `map` produces `Optional<Optional<Profile>>`; `flatMap` produces `Optional<Profile>`.
2. `nested.flatMap(x -> x)` or `nested.flatMap(Function.identity())`. Outer `None` and `Some(None)` both collapse into `None`.
3. Missing avatar can be valid absence. Blocked account is a business error/rule, invalid username is a validation error, timeout is an infrastructure error; final meanings depend on the feature contract.
4. Separate not found into `Ok(Optional.empty())` and database failure into `Err(RepositoryError)` inside `Result<Optional<T>,E>`, or keep specialized exceptions if the API chooses that style.
5. `of(null)` throws `NullPointerException`, `ofNullable(null)` returns `Optional.empty()`. Use `of` for required present values, `ofNullable` at nullable data boundaries.
6. `map` turns a null result into an empty Optional; `flatMap` requires the mapper to return an Optional and throws `NullPointerException` if it returns null.
7. The three states are keep unchanged, clear, and set value. Use `sealed interface NicknameUpdate` with `KeepNickname`, `ClearNickname`, and `SetNickname(value)`.
8. `orElse` evaluates the fallback even when `"A"` is present; `orElseGet` does not invoke the fallback in that case.
9. `request.or(() -> profile).or(() -> app)` picks the first present source. A timeout is an error needing handling/monitoring, not absence of a locale.
10. `values.stream().flatMap(Optional::stream).toList()`. Do not drop if row positions or element-tied error reporting must be preserved.
11. `maybe.<Result<T,E>>map(Ok::new).orElseGet(() -> new Err<>(error.get()))`, potentially clarifying generic inference with a lambda. The error is created only when Optional is empty.
12. No. Use `Ok(OrderDecision)`, `Err(CustomerMissing)`, `Err(AccountBlocked)`, and `Err(RepositoryFailure(TIMEOUT))` so each branch has its own meaning.
13. The `nickname` field itself could be `null` instead of a valid Optional; use `Objects.requireNonNull(nickname)` in the compact constructor, plus validate the payload if needed.
14. Do not invoke `next`; return `Err(e)` as-is; unlike empty Optional, it explicitly carries error payload `e`.
15. If `m` is empty, `flatMap` does not call the mapper and returns empty; if `m=Some(x)`, it applies `Optional.of(x)` and yields `Some(x)`. Both match `m`.
16. `Result.flatMap` typically stops at the first error instead of accumulating independent errors. Use an accumulating `Validation` model or collect errors per field.
17. Fakes returning `Ok(Some(active))`, `Ok(None)`, `Ok(Some(blocked))`, and `Err(TIMEOUT)`; assert exact result branches, verify downstream steps do not run after errors, and verify timeout never becomes missing.
18. `evaluateCustomer` can be pure with immutable inputs; `decide` performs I/O via a port. Unit-test decision logic directly with plain data and fake ports; focus integration tests on the real repository adapter.

## 30. Checklist for Designing Optional and Errors

1. **Meaning of absence:** Does `Optional.empty()` truly mean "no valid data", or is it hiding an error reason?
2. **Result type:** Do you need `Optional<T>`, `Result<T,E>`, `Result<Optional<T>,E>`, or a multi-branch ADT?
3. **Mapper:** Did you choose `map` for `T -> U` and `flatMap` for `T -> Optional<U>`?
4. **Nesting:** Does `Optional<Optional<T>>` preserve a meaningful distinction or is it just an accidental `map` artifact?
5. **Null:** Did you convert nullable APIs at boundaries rather than letting null spread across functions?
6. **Named errors:** Are not-found, business rejection, validation, and infrastructure failure clearly tagged?
7. **Fallbacks:** Do you use `orElseGet` when defaults are expensive/side-effecting, and avoid falling back silently after critical failures?
8. **Exceptions:** Are you catching too broadly or turning errors into empty while losing context?
9. **Purity:** Are data-decision functions separated from DB/HTTP calls?
10. **Chains:** On error, are downstream steps skipped according to contract?
11. **Lists/Streams:** Does `Optional.stream` drop positions or errors that must be displayed?
12. **Optional in data models:** Are there null Optional fields, framework conflicts, or redundant states?
13. **Composition laws:** Do `flatMap` callbacks return valid Optionals/Results without relying on hidden side effects?
14. **Testing:** Do tests cleanly separate present, empty, business error, and infrastructure error?
15. **Simplicity:** If only Optional is needed, are you over-engineering abstractions; if errors are needed, are you forcing Optional to do too much?

**Summary:** `Optional<T>` models a **potentially absent value**; `flatMap` lets you chain Optional-returning computations without creating unnecessary `Optional<Optional<T>>` layers. Yet **absence is not synonymous with failure**. Business rule rejections and infrastructure failures should be expressed using contracted exceptions or clearly named `Result/Either` variants. When you need both valid not-found outcomes and access errors, `Result<Optional<T>,E>` is a sound model. Combining those types properly with pure functions and explicit I/O boundaries preserves information, supports thorough branch testing, and avoids turning "not found" into a catch-all box hiding every failure.
