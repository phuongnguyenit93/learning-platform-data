# Combining Optional, Result Types, and Exceptions Semantically

> **Scope:** Java 27 — **Exceptions and Resource Lifecycle** chapter. This lesson distinguishes three ways of representing outcomes: `Optional<T>` for **a potentially absent value**, structured result types for **expected business success/failure**, and exceptions for **errors or contract violations that must propagate upward**. Examples use currently supported Java APIs without depending on preview features or legacy libraries.

## 1. Why Distinguish the Three Mechanisms?

Suppose an application looks up an order by ID. There are at least three scenarios:

1. The lookup succeeds and **finds** the order.
2. The lookup succeeds, yet **does not find** the order.
3. The lookup **fails to complete** because the database lost connection, timed out, or source data is corrupted.

If both (2) and (3) are turned into `Optional.empty()`, the caller cannot tell whether the order truly does not exist or the system is experiencing a failure. Conversely, if "not found" is a normal scenario yet always throws an exception, control flow ends up using exceptions for a predictable business branch.

Core principles:

- **Optional:** the function executes normally, but the return value **may be absent**.
- **Result/outcome type:** the function completes business processing with **one of several meaningful outcomes**, typically including success and expected rejections.
- **Exception:** the function cannot fulfill its current contract, inputs violate preconditions, or a system error occurs that callers must handle or propagate.

No single rule fits all software: "not found" is routine on a search screen, yet may be an invariant violation in a workflow that already guaranteed the order must exist. What matters is **defining the API contract first**.

## 2. Quick Decision Table

| Situation | Usually appropriate mechanism | Reason |
| --- | --- | --- |
| Looking up an optional config setting that may be unset | `Optional<Config>` | Absence is a normal outcome |
| Finding the first element matching a predicate | `Optional<T>` | Dataset might have no matching element |
| Validating an order request: out of stock, limit exceeded, insufficient quantity | `Accepted/Rejected` result type | Caller needs to handle expected branches with codes/reasons |
| Parsing an expression where syntax errors are detailed feedback data | Custom `Result<Value, ParseError>` | Errors carry position, kind, and message to display |
| Argument has `id <= 0` when contract requires positive IDs | `IllegalArgumentException` | Caller violated an API precondition |
| Object state forbids the requested operation | `IllegalStateException` | State/contract violation |
| Cannot read a required file due to I/O | `IOException` or exception with cause | System operation failed |
| **Optional** configuration file does not exist | Can return `Optional.empty()` for **specifically "file not found"** | Absence is valid policy |
| File exists but cannot be read due to permissions | Exception | Must not pretend the file is absent |
| Network timeout / database connection failure | Exception, or a typed technical result per contract | Must preserve failure details and retry policy |

**Do not** define `Optional.empty()` as "everything failed" or invent a `Result` merely because a function returns an empty `String`. Choose the abstraction from business semantics.

## 3. What Is `Optional<T>` in Java 27?

`java.util.Optional<T>` is a **container that may or may not hold a non-null value**. It is a built-in Java class primarily designed as a **return type** when representing "no result" is needed.

~~~java
import java.util.Optional;

Optional<String> present = Optional.of("Java");
Optional<String> absent = Optional.empty();

System.out.println(present.isPresent()); // true
System.out.println(absent.isEmpty());     // true
~~~

An `Optional<T>` **should never itself be `null`**. Its valid states are "present with a non-null value" or "empty", not "null Optional".

`Optional` is a **value-based class**. Do not synchronize on it with `synchronized(optional)`, do not use `==` to check for an empty `Optional`, and do not rely on instance identity. Use `Optional`'s methods and `equals` when comparing container values.

### 3.1. Three Key Factories

| Factory | Input | Outcome |
| --- | --- | --- |
| `Optional.of(value)` | `value != null` | Present |
| `Optional.of(value)` | `value == null` | Throws `NullPointerException` |
| `Optional.ofNullable(value)` | Anything, including null | Present if non-null, empty if null |
| `Optional.empty()` | No input | Empty |

~~~java
import java.util.Optional;

String name = "Mai";
String nickname = null;

Optional<String> first = Optional.of(name);
Optional<String> second = Optional.ofNullable(nickname);
Optional<String> third = Optional.empty();

System.out.println(first.orElse("anonymous")); // Mai
System.out.println(second.orElse("anonymous")); // anonymous
System.out.println(third.isEmpty()); // true
~~~

Use `of` when `null` is a **contract violation** you want to catch early. Use `ofNullable` when the system **genuinely** allows a null source value to signify absence.

### 3.2. Repository Example: Not Found Is Normal

~~~java
import java.util.Map;
import java.util.Optional;

record Customer(long id, String name) {}

final class InMemoryCustomers {
    private final Map<Long, Customer> customers = Map.of(
            1L, new Customer(1L, "An"),
            2L, new Customer(2L, "Bình"));

    public Optional<Customer> findById(long id) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        return Optional.ofNullable(customers.get(id));
    }
}
~~~

The method contract is:

- Positive ID with matching record → `Optional.of(customer)`.
- Positive ID with no matching record → `Optional.empty()`.
- Invalid ID → `IllegalArgumentException`.

With a real database, connection errors must be propagated through an appropriate error mechanism; **never** catch and return empty to simulate "not found".

## 4. Reading `Optional` Values Properly

### 4.1. `orElse`, `orElseGet`, and `orElseThrow`

~~~java
import java.util.Optional;

Optional<String> label = Optional.empty();

System.out.println(label.orElse("not set")); // not set
System.out.println(label.orElseGet(() -> "generated")); // generated
~~~

Key differences:

- `orElse(fallback)` accepts a **value already evaluated** at the call site.
- `orElseGet(supplier)` invokes the supplier only when the `Optional` is **empty**.
- `orElseThrow()` retrieves the value, or throws `NoSuchElementException` if empty.
- `orElseThrow(exceptionSupplier)` lets you pick an exception reflecting the contract.

Example illustrating eager vs. lazy evaluation:

~~~java
static String expensiveDefault() {
    System.out.println("create default");
    return "fallback";
}

Optional<String> value = Optional.of("ready");

String eager = value.orElse(expensiveDefault());
// Still prints "create default"

String lazy = value.orElseGet(() -> expensiveDefault());
// Does not call expensiveDefault() because value is present
~~~

When a fallback performs I/O, heavy computation, or side effects, take care to avoid invoking it unnecessarily. That is why `orElseGet` should be used whenever the fallback is truly needed only on empty.

### 4.2. Converting Absence into an Exception at the Right Boundary

~~~java
Customer customer = repository.findById(requestedId)
        .orElseThrow(() -> new CustomerNotFoundException(
                "Customer " + requestedId + " not found"));
~~~

`repository` and `requestedId` are placeholder business variables. If the application layer **requires** the customer to exist in order to proceed, it can elevate "not found" into an exception at **that layer**.

A simple custom exception:

~~~java
public final class CustomerNotFoundException
        extends RuntimeException {

    public CustomerNotFoundException(String message) {
        super(message);
    }
}
~~~

Not every "not found" requires an exception. A search endpoint typically uses empty to signify no matches; an update operation requiring the target to exist may need an explicit error notification.

### 4.3. `ifPresent` and `ifPresentOrElse`

~~~java
import java.util.Optional;

Optional<String> lookup = Optional.of("Mai");

lookup.ifPresent(System.out::println);

lookup.ifPresentOrElse(
        value -> System.out.println("Found: " + value),
        () -> System.out.println("No value"));
~~~

These two methods are suitable when the goal is to **perform an action** rather than return a new value. If you want to continue pure transformations, `map` or `flatMap` usually composes more cleanly.

## 5. `map`, `flatMap`, `filter`, and `or` in an `Optional` Pipeline

### 5.1. `map`: Transform the Value If Present

~~~java
import java.util.Optional;

record Profile(String displayName) {}

Optional<Profile> profile = Optional.of(new Profile("  Hoa  "));

Optional<String> name = profile
        .map(Profile::displayName)
        .map(String::strip);

System.out.println(name.orElse("unknown")); // Hoa
~~~

If the `Optional` is empty, mappers do not execute. If a mapper returns `null`, `Optional.map` turns the result into **empty**, following rules similar to `ofNullable`. Thus, `map` can hide a design flaw if a mapper was never supposed to return null; check invariants when needed.

### 5.2. `flatMap`: Avoid Nested `Optional` of `Optional`

Suppose an API already returns `Optional`:

~~~java
import java.util.Optional;

public class AccountExample {
    record Account(String alias) {}

    static Optional<Account> findAccount(String alias) {
        return alias.isBlank()
                ? Optional.empty()
                : Optional.of(new Account(alias));
    }

    public static void main(String[] args) {
        Optional<String> input = Optional.of("mai");

        Optional<Account> result =
                input.flatMap(AccountExample::findAccount);
        System.out.println(result.orElseThrow().alias()); // mai
    }
}
~~~

Using `map(AccountExample::findAccount)` would produce `Optional<Optional<Account>>`. `flatMap` "flattens" one level and yields `Optional<Account>`.

**Note:** `flatMap` requires the mapper to return a non-null `Optional`; returning `null` from the mapper is an error and throws `NullPointerException`, rather than turning into empty.

### 5.3. `filter`: Retain Values Matching a Condition

~~~java
Optional<String> normalizedCode = Optional.of("  AX-1  ")
        .map(String::strip)
        .filter(s -> !s.isBlank());

System.out.println(normalizedCode.orElse("missing")); // AX-1
~~~

`filter` only expresses "keep or discard the value" and **cannot preserve the reason** why the predicate returned false. If the reason matters (for example, expired code, invalid format, locked account), use a business result type with error codes instead of collapsing everything into empty.

### 5.4. `or`: Supply an Alternative `Optional` When Empty

~~~java
import java.util.Optional;

Optional<String> primary = Optional.empty();

Optional<String> selected = primary.or(
        () -> Optional.of("secondary"));

System.out.println(selected.orElse("default")); // secondary
~~~

`Optional.or` takes a supplier returning an **Optional**, unlike `orElseGet`, which returns a **value T**. The supplier of `or` runs only when the original `Optional` is empty; the supplier must not return null.

### 5.5. `Optional.stream` and Collection Pipelines

~~~java
import java.util.List;
import java.util.Optional;

List<Optional<String>> pieces = List.of(
        Optional.of("A"),
        Optional.empty(),
        Optional.of("C"));

List<String> present = pieces.stream()
        .flatMap(Optional::stream)
        .toList();

System.out.println(present); // [A, C]
~~~

`Optional.stream()` produces a stream of 0 or 1 element, useful for collecting present optional results without forcing `null` into the stream.

## 6. What `Optional` Cannot Represent

`Optional.empty()` **has only a single absent state**. On its own, it cannot distinguish:

- Record does not exist.
- Record is hidden by access permissions.
- Data field was not supplied.
- Value format is invalid.
- Operation rejected by business rules.
- Network error, timeout, or permission failure.

Flawed design example:

~~~java
// Do not do this if I/O errors must be reported:
Optional<String> badRead(java.nio.file.Path path) {
    try {
        return Optional.of(java.nio.file.Files.readString(path));
    } catch (java.io.IOException ex) {
        return Optional.empty(); // Swallows all errors as "no data"
    }
}
~~~

Callers of `badRead` now cannot tell "file does not exist" apart from "file exists but cannot be read". This can cause security bugs, fake empty data, or caching a failed read as permanent absence.

**Design rule:** convert a specific error into empty only when **the business contract itself** defines that error as absence. All other errors must be preserved or translated into informative errors.

## 7. What Is a Result/Outcome Type?

Java 27 **does not include a generic `Result<T,E>` in `java.util`** like some other languages. Applications can define their own result type, commonly using a `sealed interface` and `record`, to express the branches **permitted by the contract**.

Example booking operation with two business outcomes:

~~~java
import java.util.Objects;
import java.util.UUID;

sealed interface BookingOutcome
        permits BookingOutcome.Accepted, BookingOutcome.Rejected {

    record Accepted(UUID bookingId) implements BookingOutcome {
        public Accepted {
            Objects.requireNonNull(bookingId, "bookingId");
        }
    }

    record Rejected(Reason reason, String detail)
            implements BookingOutcome {
        public Rejected {
            Objects.requireNonNull(reason, "reason");
            Objects.requireNonNull(detail, "detail");
        }
    }

    enum Reason {
        INVALID_QUANTITY,
        INSUFFICIENT_CAPACITY
    }
}
~~~

The cases:

- `Accepted`: booking request was accepted.
- `Rejected`: request was processed but rejected **according to expected rules**, with a code and detail.
- Network/database failure: **does not automatically** become `Rejected`; depending on the contract, it remains an exception or a separate technical error branch.

The difference lies in meaning, not in exceptions being "bad" and results being "good". The two mechanisms serve distinct roles.

### 7.1. Service Returning an Outcome Instead of Throwing on Expected Branches

~~~java
import java.util.UUID;

final class BookingService {
    static BookingOutcome book(int requested, int available) {
        if (requested <= 0) {
            return new BookingOutcome.Rejected(
                    BookingOutcome.Reason.INVALID_QUANTITY,
                    "Requested quantity must be positive");
        }

        if (requested > available) {
            return new BookingOutcome.Rejected(
                    BookingOutcome.Reason.INSUFFICIENT_CAPACITY,
                    "Not enough capacity");
        }

        return new BookingOutcome.Accepted(UUID.randomUUID());
    }
}
~~~

**Conditions of this example:** `available` is already validated by the system, and there is no real database or transaction. In an actual booking app, checking and deducting capacity requires synchronization or a transaction to avoid race conditions. A Result type does not make operations atomic.

### 7.2. Caller Handling Exhaustively with `switch` Pattern Matching

Java 27 supports pattern matching in `switch` as a standard feature since Java 21:

~~~java
BookingOutcome outcome = BookingService.book(3, 1);

String message = switch (outcome) {
    case BookingOutcome.Accepted ok ->
            "Created booking: " + ok.bookingId();
    case BookingOutcome.Rejected rejected ->
            "Rejected: " + rejected.reason()
                    + " - " + rejected.detail();
};

System.out.println(message);
// Rejected: INSUFFICIENT_CAPACITY - Not enough capacity
~~~

Because `BookingOutcome` is sealed and the two records are its permitted branches, `switch` can cover every case exhaustively. Adding a new branch lets the compiler identify places that need updating. Avoid adding a `default` branch merely to hide an unhandled case.

### 7.3. Generic Result When Multiple APIs Share a Shape

When several services share the same success/failure contract shape, you can define a generic type:

~~~java
import java.util.Objects;

sealed interface Result<T, E>
        permits Result.Ok, Result.Err {

    record Ok<T, E>(T value) implements Result<T, E> {
        public Ok {
            Objects.requireNonNull(value, "value");
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        public Err {
            Objects.requireNonNull(error, "error");
        }
    }
}
~~~

Usage:

~~~java
enum ValidationError { BLANK_NAME }

static Result<String, ValidationError> validateName(String name) {
    if (name == null || name.isBlank()) {
        return new Result.Err<>(ValidationError.BLANK_NAME);
    }
    return new Result.Ok<>(name.strip());
}
~~~

This is a **project-defined type**, not a standard `java.util.Result` API. When adopting one in a real codebase, establish conventions for null policy, error naming, generic variance, `map/flatMap` on results, logging, serialization, and versioning. Do not over-generalize if a domain-specific outcome type is clearer.

### 7.4. Typed Results Do Not Guarantee Recoverability

A `Result.Err` merely represents a failure case defined by the contract. It does not mean the error is safe to retry. For example, `PAYMENT_DECLINED` differs from `NETWORK_TIMEOUT`; a timeout might occur **after** the payment system received the request. Retrying automatically without an idempotency key risks duplicate charges.

Typed error design should separate:

- Machine-stable error code (`ErrorCode`, enum, or record).
- User-facing display message (without exposing sensitive data).
- Technical cause and correlation ID for logs.
- Retryable vs. non-retryable policy, scoped to the appropriate transaction/boundary.

## 8. Exceptions: Checked vs. Unchecked Errors

In Java, exceptions are commonly grouped as:

| Kind | Examples | Characteristics |
| --- | --- | --- |
| **Checked exception** | `IOException`, `SQLException` | Compiler requires catching or declaring `throws`, except for language-specified exceptions |
| **Unchecked exception** | `IllegalArgumentException`, `IllegalStateException`, `NullPointerException` | Extends `RuntimeException`; compiler does not require declaring |
| **Error** | `OutOfMemoryError`, `StackOverflowError` | Severe runtime condition; normally not a business branch to catch and recover from |

Both `RuntimeException` and `Error` are **unchecked** in Java semantics; however, `Error` must not be used to report validation errors or expected outcomes.

### 8.1. Precondition Violations

~~~java
static int positivePageSize(int size) {
    if (size <= 0 || size > 1_000) {
        throw new IllegalArgumentException(
                "pageSize must be between 1 and 1000");
    }
    return size;
}
~~~

This example assumes the contract requires a valid page size. If an input form needs to display per-field errors, a service at the **validation layer** can return a `ValidationResult` instead of throwing an exception on every user typo. The choice of mechanism depends on the boundary and how the caller is designed to respond.

### 8.2. State Violations

~~~java
enum Status { NEW, CLOSED }

final class Session {
    private Status status = Status.NEW;

    void send(String payload) {
        if (status == Status.CLOSED) {
            throw new IllegalStateException("Session is closed");
        }
        // Send data per the implementation contract.
    }

    void close() {
        status = Status.CLOSED;
    }
}
~~~

`IllegalStateException` indicates that the requested operation is **invalid in the current state**. For normal domain behavior such as "closed orders cannot be canceled", a `CancellationRejected` outcome type may also be more fitting if callers routinely handle that situation.

### 8.3. Checked Exceptions for Handleable System Failures

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String loadRequiredFile(Path path) throws IOException {
    return Files.readString(path, StandardCharsets.UTF_8);
}
~~~

`Files.readString` can raise `IOException`; `throws IOException` passes handling responsibility to the caller rather than turning every failure into an empty string.

**Checked vs. unchecked does not solely determine recoverability.** An `IOException` may be unrecoverable at the current layer, while an `IllegalArgumentException` may be turned into a 400 response at the HTTP boundary. Choose based on contract and handling location.

## 9. Combining Optional with Exceptions Without Masking Errors

An API reading an **optional** configuration file can express "file does not exist" via empty, while still preserving exceptions when data cannot be read:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.Optional;

static Optional<String> loadOptionalConfig(Path path)
        throws IOException {
    try {
        return Optional.of(
                Files.readString(path, StandardCharsets.UTF_8));
    } catch (NoSuchFileException ex) {
        return Optional.empty();
    }
}
~~~

Here the contract is that **a missing file means unconfigured**, whereas permission errors, corrupted data, or other I/O failures must propagate upward. If an application forbids missing parent directories or requires configuration to be present, even `NoSuchFileException` should propagate rather than turning into empty.

When `readString` returns an empty string for a zero-byte file, that is a **present value**, distinct from a missing file. `Optional.of("")` is present and should not be turned into empty unless the contract explicitly equates empty content with unconfigured.

### 9.1. Do Not Check `exists` Before Reading

Avoid designing like this:

~~~java
// Prone to time-of-check/time-of-use race:
// if (Files.exists(path)) {
//     return Optional.of(Files.readString(path));
// }
// return Optional.empty();
~~~

The file can be deleted, replaced, or have its permissions changed between the two calls. Handling the specific error arising **directly** from the read operation reflects the actual state at the moment of access more accurately. In systems with strict security or race requirements, also consider symlinks, permissions, and filesystem-level atomicity.

### 9.2. Do Not Catch Every RuntimeException to Return Empty

~~~java
// Anti-pattern:
// try {
//     return Optional.of(service.load());
// } catch (Exception ex) {
//     return Optional.empty();
// }
~~~

This turns programming bugs, unexpected nulls, timeouts, and system failures into "no data". Higher layers may overwrite valid data with defaults because they misinterpret the state.

## 10. Result, Optional, and Exceptions Can Coexist in One Flow

A service can apply all three mechanisms at **different layers**:

~~~text
HTTP request
    |
    v
Validate API preconditions
    |-- contract violation --> IllegalArgumentException or typed validation error
    |
    v
Look up record via repository
    |-- completed, not found --> Optional.empty()
    |-- found -----------------> Optional.of(Entity)
    |-- I/O/DB failure --------> Exception (preserving cause)
    |
    v
Apply domain rules
    |-- accepted --------------> Outcome.Accepted
    |-- expected rejection ----> Outcome.Rejected(code, detail)
    |
    v
HTTP/CLI/UI boundary
    |-- translate to clear response; log technical errors safely
~~~

Example search API returning `Optional<User>` while still allowing infrastructure errors to propagate:

~~~java
import java.io.IOException;
import java.util.Optional;

record User(long id, String displayName) {}

interface UserRepository {
    Optional<User> findById(long id) throws IOException;
}

static String renderUser(UserRepository repository, long id)
        throws IOException {
    if (id <= 0) {
        throw new IllegalArgumentException("id must be positive");
    }

    return repository.findById(id)
            .map(User::displayName)
            .orElse("(not found)");
}
~~~

Callers of `renderUser` receive `"(not found)"` if the record is absent, yet are still notified by exception when the repository cannot execute the query. Displaying a fallback is a UI-layer decision; do not automatically apply such fallbacks in critical layers such as payments or authorization.

## 11. When Both Empty Success and Failure Matter

Sometimes an API can complete normally with no data **and** can also produce an expected business failure needing its own message. There are three modeling options depending on complexity.

### Option A: `Optional` + Exception

~~~java
Optional<Order> findOrder(String id) throws IOException;
~~~

Present / absent / I/O error are separated naturally. Use when there are few outcome variants.

### Option B: Outcome Type with Three or More Branches

~~~java
sealed interface LookupOutcome
        permits LookupOutcome.Found,
                LookupOutcome.NotFound,
                LookupOutcome.Rejected {

    record Found(String value) implements LookupOutcome {}
    record NotFound() implements LookupOutcome {}
    record Rejected(String code) implements LookupOutcome {}
}
~~~

Use when the caller must branch explicitly with standardized reasons.

### Option C: `Result<Optional<T>, E>`

~~~java
Result<Optional<Customer>, LookupError> lookup(...);
~~~

The line above is an **illustrative signature** using the custom `Result<T,E>` from section 7 and a project-defined `LookupError` type. It represents:

- `Ok(Optional.of(value))`: completed and found.
- `Ok(Optional.empty())`: completed and not found.
- `Err(error)`: typed failure.

This is semantically exact but easily leads to hard-to-read nested structures. When there are few branches with domain-specific meaning, a three-branch sealed outcome can be clearer. Do not treat `Optional<Result<T,E>>` and `Result<Optional<T>,E>` as equivalent; each nesting order asks a different question.

## 12. Do Not Convert Exceptions into `Result` Arbitrarily

It can be helpful to convert **a well-anticipated group of exceptions** into a typed failure branch—for instance, a service translating a database `DuplicateKeyException` into `AccountAlreadyExists` in the domain layer. However, avoid:

- Catching `Throwable` or `Error` and treating them as normal failures.
- Using an `UNKNOWN_ERROR` enum and discarding the stack trace/cause without logging.
- Catching a bug-induced `NullPointerException` and treating it as "not found".
- Creating too many error variants that callers cannot handle differently.
- Turning a timeout into "business rejection" when the actual outcome is still uncertain.

When translation is needed at a boundary, preserve cause details:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String readOrFail(Path path) {
    try {
        return Files.readString(path);
    } catch (IOException ex) {
        throw new UncheckedIOException(
                "Cannot read required file: " + path, ex);
    }
}
~~~

`UncheckedIOException` fits when an API does not declare checked `IOException` yet read errors still must propagate. It does **not** turn an error into a normal business result. For files containing secrets or sensitive paths, review log/exception messages to avoid leaking data.

### 12.1. Preserving Cause When Wrapping Exceptions

~~~java
public final class CatalogAccessException
        extends RuntimeException {

    public CatalogAccessException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Wrapping an exception helps upper layers understand context, so `new CatalogAccessException("failed", ex)` must retain `ex` as its cause. Creating only `new RuntimeException("failed")` and dropping the original exception makes debugging difficult.

## 13. Resource Lifecycle and `Optional`

`Optional` describes only **presence/absence of a value**; it neither owns nor closes resources. An `Optional<InputStream>` or `Optional<Stream<String>>` does not make the enclosed resource safe automatically.

Dangerous example:

~~~java
// This API hands a resource to the caller with an unclear ownership contract:
// Optional<InputStream> openMaybe(Path path);
~~~

If returning a resource, explicitly state **who calls `close()`**, the empty case, how open errors are handled, and whether the caller can reuse it. For short-lived resources, it is usually simpler to design a method that opens, uses, and closes within the same scope.

### 13.1. `try-with-resources` and `Optional` Results

Example fetching the first non-blank line from a file:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

static Optional<String> firstNonBlankLine(Path path)
        throws IOException {
    try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return lines
                .map(String::strip)
                .filter(s -> !s.isEmpty())
                .findFirst();
    }
}
~~~

There are **three outcomes** here:

- File is readable and has a matching line → `Optional.of(line)`.
- File is readable but has no matching line → `Optional.empty()`.
- File cannot be opened or read → exception.

`findFirst()` is a terminal operation, yet **does not automatically close** the `Stream`; `try-with-resources` ensures `close()` runs. Traversal errors on `Files.lines` can arise as `UncheckedIOException`; `throws IOException` in the signature does not prevent this unchecked exception. If an API wants to normalize all read errors to `IOException`, it can purposefully catch `UncheckedIOException` at the boundary and inspect `getCause()`.

Do not return a lazy `Stream` created inside `try-with-resources` after the block has closed the resource. Complete a terminal operation **before leaving scope**.

### 13.2. Do Not Forget Suppressed Exceptions

If the `try` body throws an exception and `close()` also throws an exception, Java keeps the **exception from the `try` body as primary** and places the close failure in **suppressed exceptions**:

~~~java
try (Resource resource = openResource()) {
    process(resource); // may throw error A
} // close() may throw error B; B is suppressed if A already occurred
~~~

This is **pseudocode** because `Resource`/`openResource`/`process` are not defined. For real `Throwable` objects, use `getSuppressed()` to inspect secondary exceptions:

~~~java
static void reportSuppressed(Throwable failure) {
    for (Throwable secondary : failure.getSuppressed()) {
        System.err.println("Suppressed: " + secondary);
    }
}
~~~

If you catch an exception and take only its message to return `Result.Err` or `Optional.empty()`, **cause** and **suppressed exceptions** information can be lost. When translating errors, decide explicitly where technical errors are logged or surfaced. Never write `finally { return ...; }`, because returning in `finally` can mask exceptions from the `try` body.

## 14. Classifying Errors at API Boundaries

An application layered as repository → domain → HTTP controller should define consistent rules:

| Layer | Input/output | Appropriate handling |
| --- | --- | --- |
| Repository | Look up record by ID | `Optional<T>` for absence; exception for DB/I/O failure |
| Domain service | Business conditions | Outcome/Result for expected rejection states |
| API validator | Malformed/out-of-bounds request | Validation result with field errors, or input-contract exception per design |
| HTTP boundary | Map outcome/exception to HTTP response | Never expose internal info; keep logs/correlation IDs |
| Batch processor | Process multiple items | Per-item result type if per-item failure is acceptable; exception for whole-batch failure |

Example response mapping (illustrative; not every API must match identically):

| Situation | Typical HTTP response |
| --- | --- |
| Success with data | 200 |
| Created successfully | 201 |
| Requested resource absent | 404 |
| Invalid input | 400 or 422 depending on contract |
| Business conflict | 409 |
| Downstream dependency temporarily unavailable | 503 |
| Unexpected error | 500 |

**Do not** send raw stack traces, `SQLException` messages, connection details, or secrets in HTTP responses. Log safely with a correlation ID, return a stable public error code, and distinguish client vs. server errors per contract.

## 15. `null`, `Optional`, and Databases: Edge Cases to Remember

### 15.1. `Optional` of `Optional` Is Usually Hard to Read

~~~java
Optional<Optional<String>> nested =
        Optional.of(Optional.empty());
~~~

`nested` is **present**, while the inner value is **empty**. This can have a specific meaning in a few tri-state models, yet should never happen accidentally because `map` was used instead of `flatMap`. If three states carry business meaning, consider a clearly named outcome type.

### 15.2. `Optional` as a Field or Parameter

The Javadoc of `Optional` states its intended purpose is primarily as a **method return type**. Using `Optional` for fields or parameters is not strictly forbidden by Java, yet often creates extra wrapper layers, awkward interactions with mappers/serialization, and forces callers to wrap values already known to exist.

Usually:

~~~java
// Contract: return Optional if found or not found.
Optional<Customer> findCustomer(long id);

// Contract: required parameter; check null if needed.
void updateCustomer(Customer customer);
~~~

If an input contract needs three states—**field omitted / null passed / value passed**—`Optional<T>` is still often **insufficient** to preserve the full distinction. Use a DTO/patch type with an explicit contract for field presence.

### 15.3. `Optional` Does Not Support Java Object Serialization

`Optional` does not implement `Serializable`. When data must be persisted or sent over a wire protocol, design an appropriate DTO/schema rather than putting `Optional` into fields and expecting native Java serialization to work.

This does not mean JSON frameworks cannot support `Optional`; support depends on library version and configuration. Do not infer a framework's contract from the Java SE API alone.

### 15.4. Primitive Optionals

Java provides `OptionalInt`, `OptionalLong`, and `OptionalDouble` to represent optional primitive values without boxing into `Integer`/`Long`/`Double`:

~~~java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt firstEven = IntStream.of(1, 3, 6, 8)
        .filter(n -> n % 2 == 0)
        .findFirst();

System.out.println(firstEven.orElse(-1)); // 6
~~~

Primitive Optionals have similar APIs yet are **not** `Optional<Integer>`; keep this in mind when designing generic APIs or converting between primitive and object streams.

## 16. Common Mistakes When Combining the Three Mechanisms

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Returning `null` instead of `Optional.empty()` | Callers must check two levels of absence | Ensure the `Optional` itself is never null |
| Catching `Exception` and returning empty | Blurs the distinction between not found and system error | Convert only authorized errors into empty |
| Calling `Optional.get()` everywhere | Can throw hard-to-trace `NoSuchElementException` | `map/flatMap/orElseThrow` with clear contracts |
| Using `isPresent() + get()` for simple pipelines | Extra branching and easy to miss empty cases | `map/filter/flatMap/ifPresentOrElse` |
| `orElse(expensiveFallback())` | Computes fallback even when `Optional` is present | `orElseGet(() -> expensiveFallback())` |
| Using `Optional.filter` to validate multiple rules | Loses rejection reason | Result/outcome with error codes |
| Throwing exceptions on every form input mistake | Tangled control flow and hard to aggregate errors | Validation outcome for expected branches |
| Returning `Result.Err("something failed")` for all failures | Lacks actionable details | Error type with clear codes/reasons |
| Catching an exception and throwing a new one without cause | Loses original stack trace | Exception wrapping with `cause` |
| Catching `Throwable` as a business error | Swallows critical `Error` conditions | Catch handleable error types |
| Returning `Optional<InputStream>` without a contract | Callers easily leak resources | Define ownership or manage inside `try-with-resources` |
| Assuming terminal Stream closes resources automatically | File descriptors may stay open | Use `try-with-resources` |
| Returning `Result` from `try` while swallowing `close` errors | Loses resource failure info | Respect suppressed exceptions; log/propagate deliberately |
| Using `Optional.empty()` for "access denied" | Can hide security bugs or mislead callers | Separate resource-hiding policy from access denial |

## 17. Test Patterns to Include

For APIs returning `Optional<T>`, test both present and empty cases, and also verify that system errors are **not** mistakenly turned into empty.

JUnit Jupiter example (assuming `InMemoryCustomers` from section 3 is declared):

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class CustomerLookupTest {
    @Test
    void found() {
        var repository = new InMemoryCustomers();
        var result = repository.findById(1L);

        assertTrue(result.isPresent());
        assertEquals("An", result.orElseThrow().name());
    }

    @Test
    void missingIsEmpty() {
        var repository = new InMemoryCustomers();

        assertTrue(repository.findById(99L).isEmpty());
    }

    @Test
    void invalidIdThrows() {
        var repository = new InMemoryCustomers();

        assertThrows(IllegalArgumentException.class,
                () -> repository.findById(0L));
    }
}
~~~

For `Result` types:

- Valid input → `Accepted/Ok` branch.
- Expected business rejection → `Rejected/Err` branch with the right code.
- Infrastructure error → propagated separately, not misrepresented as `Rejected`.
- Adding/changing a sealed branch → `switch` updated exhaustively.

For resources:

- Success → resource is closed.
- Processing body throws → resource is still closed.
- `close()` throws → suppressed exception is preserved accurately.
- No matching data in a valid file → `Optional.empty()`; unreadable file → exception.

## 18. API Design and Review Checklist

- [ ] Does the contract clearly separate "normal absence", "business rejection", and "execution failure"?
- [ ] Are database/network/permission errors never collapsed into `Optional.empty()`?
- [ ] Is `Optional` preferred for potentially absent return types, and is the `Optional` itself never null?
- [ ] Are `of` and `ofNullable` used consistently with the null policy?
- [ ] Is `orElseGet` used when the fallback is expensive or has side effects?
- [ ] Is `map` not masking null bugs where null violates an invariant?
- [ ] Is `flatMap` used when the mapper already returns `Optional`?
- [ ] Is `filter` avoided for validation when the caller needs to know the reason?
- [ ] Do `Result`/outcome branches correspond to concrete handling actions?
- [ ] Do sealed outcomes and pattern-matching `switch` handle all cases exhaustively?
- [ ] Do precondition/state-violation exceptions have appropriate types and messages?
- [ ] Are checked exceptions handled or propagated to the right boundary?
- [ ] Do wrapped exceptions preserve `cause` when needed?
- [ ] Is `Error` never caught and treated as an ordinary business error?
- [ ] Are I/O resources closed with `try-with-resources`, never returning an already-closed stream?
- [ ] If returning a resource to a caller, are ownership and the close contract documented?
- [ ] Are `close`/suppressed errors accounted for in logging and debugging?
- [ ] Do boundaries avoid leaking stack traces, connection details, or secrets?
- [ ] Do tests cover present, empty, rejected, exception, and resource-failure cases?

## 19. Official Documentation Sources

- [Java SE 27 API — Optional](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Optional.html) — container for potentially absent values, `map`/`flatMap`/`orElseGet`/`orElseThrow`, and value-based class notes.
- [Java SE 27 API — OptionalInt](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/OptionalInt.html) — specialized Optional for primitive `int`.
- [Java SE 27 API — Throwable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Throwable.html) — cause, stack trace, and suppressed exceptions.
- [Java SE 27 API — RuntimeException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/RuntimeException.html) — unchecked exceptions.
- [Java SE 27 API — IOException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/IOException.html) — checked exception for failed I/O operations.
- [Java SE 27 API — UncheckedIOException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/UncheckedIOException.html) — wrapping I/O failures as unchecked exceptions when required by contract.
- [Java SE 27 API — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html) — `readString`, `lines`, `NoSuchFileException`, and resource lifecycle.
- [Java SE 27 API — AutoCloseable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/AutoCloseable.html) — resource-closing contract.
- [JLS Java SE 27 §14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.20.3) — resource closing and suppressed exceptions.
- [JLS Java SE 27 §8.1.1.2 — sealed classes](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.1.2) — permitted subtype sets.
- [JEP 409 — Sealed Classes](https://openjdk.org/jeps/409) — sealed classes finalized since Java 17.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441) — pattern switch finalized since Java 21.

**Conclusion:** `Optional<T>` answers **"is there a value or not?"**; a `Result/Outcome` type answers **"which business branch did the operation end in?"**; and an exception answers **"why could the current contract not be fulfilled?"**. Combining all three cleanly yields clear APIs, preserved error trails, and safe resource management in Java 27.
