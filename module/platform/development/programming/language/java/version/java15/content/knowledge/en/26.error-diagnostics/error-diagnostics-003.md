# Distinguishing Data Errors from Programming Errors in Java 15+

## 1. Goal and Scenario

A Java service receives the string `A12|2|19.95` to create an order. At runtime, three situations can all surface as an **exception**:

- The client sends `A12|x|19.95`: the quantity `x` is not an integer under the data contract.
- Code processing a valid order accesses an uninitialized internal variable, causing a `NullPointerException`.
- The order has already been validated, but storage is temporarily unreachable, causing an `IOException` or a data-access layer exception.

If you catch every `Exception` and return **"Invalid input data"**, you both blame the client when your program has a bug and hide infrastructure outages. If you treat every `RuntimeException` as a bug, you misclassify legitimate parsing failures such as `NumberFormatException`. Both approaches make the system hard to diagnose, hard to monitor, and occasionally cause incorrect permissions or data handling.

This article specifically addresses **"Distinguishing Data Errors from Programming Errors"** in the context of Java 15 error diagnostics and Java APIs that still apply on modern JDKs.

After this lesson, you will be able to:
1. Classify **invalid input errors**, **programming/invariant-violation errors**, **system/dependency failures**, and **business state conflicts**, rather than looking solely at the exception name.
2. Identify **data provenance, trust boundaries, API contracts, and recovery responsibilities** before labeling a failure.
3. Apply validation and narrowly scoped exception translation; keep stack traces/causes internal when needed without leaking sensitive data into responses.
4. Write clean Java 15 code with `NumberFormatException`, `BigDecimal`, business exceptions, `IOException`, and an intentionally injected bug case.
5. Read **12 verified stdout lines** and explain why not every failure should be mapped to "400 Bad Request".
6. Design logging, HTTP mapping (for web APIs), retry policies, alerting, and test suites for each error category.

**Guiding principle:** An exception is a **technical signal**. Labeling it a "data error" or a "programming error" must be based on the **contract and origin of the data at that exact processing layer**, never deduced solely from whether the exception is checked or unchecked.

## 2. Four Error Categories for Responsible Diagnostics

| Category | Practical Definition | Examples | Handling Direction |
| --- | --- | --- | --- |
| **Invalid input data** | Data from an untrusted boundary violates published format, type, range, or rules | Missing field, zero quantity, malformed date, payload exceeding size limit | Reject with a safe reason; client fixes data; generally do not retry as-is |
| **Programming error / invariant violation** | Code violates an internal assumption that was supposed to hold after validation | Out-of-bounds list index, bad internal cast, dereferencing a null internal field | Log with stack trace; alert; fix/test/deploy; do not blame the client |
| **System / dependency error (operational)** | Cannot proceed because an external resource or service is unavailable | Network timeout, DB unavailable, disk full, I/O failure | Bounded retry if safe, circuit breaker, failover, or temporary outage response |
| **Business conflict / rejection (domain conflict)** | Syntactically valid data conflicts with application state, permissions, or rules | Duplicate transaction ID, version conflict, insufficient stock | Return a dedicated domain code (e.g., conflict); do not treat automatically as a bug |

**Invalid data can also signal an internal issue.** If a user sends quantity `x`, that is invalid input. However, if **the system itself** stored a previously validated record with quantity `x` in the DB and fails when reading it back later, that points to data corruption, a migration bug, or a persistence bug; do not return "client entered bad input" to a read request for that record.

### Also Distinguish Security and Resource Errors

- **Authentication/authorization failures**: must not be treated as mere formatting or programming errors; respond according to security policy without leaking account or data details.
- **Quota/rate limit/oversized payload**: may come from a client exceeding limits or an attack. Validation and resource bounds must happen early.
- **`OutOfMemoryError`, `StackOverflowError`, severe JVM errors**: not ordinary "invalid input"; handle at the system/process health level rather than catching `Throwable` and attempting normal business execution.

**Questions to choose the category:** Who owns the input? What contract was promised? Can it be fixed by changing the payload? Did the system fail to uphold an invariant? Should this exact payload be retried? Who needs to be alerted?

## 3. Trust Boundaries Determine What an Error Means

A system typically follows this flow:

```text
[HTTP, CLI, file upload, message queue, external API]
                           |
                           v
                    INPUT BOUNDARY
            size/encoding/schema/range checks
                           |
              +------------+------------+
              |                         |
           Invalid                    Valid
              |                         |
          INPUT_ERROR                   v
                                 Validated domain model
                                          |
                                          v
                                    Business logic
                                    /          \
                              invariant OK   invariant broken
                                 |                |
                                 v                v
                         Dependency access   PROGRAMMING_ERROR
                                 |
                         +-------+-------+
                         |               |
                      success       external failure
                         |               |
                         v               v
                        OK          SYSTEM_ERROR
```

With clear contracts:
- **Before validation**: receiving null data, wrong-type text, oversized numbers, or JSON missing fields is expected. Handle as an input error if the client is responsible.
- **After validation and constructing a valid domain object**: conditions like "a validated order with quantity = null" must be treated as a **broken invariant**, not pushed back onto the client.
- **At other external data boundaries** (DB, files, message brokers): check the **origin**. A malformed record may belong in quarantine/poison-message handling and trigger a data-quality incident, rather than always blaming the developer or the current caller.
- **At dependencies**: timeouts, connection resets, and storage outages must be handled based on operation type and safe retryability.

### Example: Same Exception, Different Causes

```java
// Scenario A: text sent by client.
int quantity = Integer.parseInt(requestQuantity);
// NumberFormatException when client sends "abc":
// -> can be translated into a validation error.

// Scenario B: internal constant configured by code.
int port = Integer.parseInt(INTERNAL_CONFIG_STRING);
// NumberFormatException because deployment config is wrong:
// -> configuration/operational error, not client bad input.
```

These two snippets are **non-standalone illustrations** assuming variables with those names exist in a method. The exact same `NumberFormatException` carries different responsibility because the **data provenance differs**.

Likewise, a `NullPointerException` can arise because a developer forgot to check a null body, because code left an internal field null, or because of a buggy library. When null comes from the client, **detect it early and return an explicit validation error**; do not let `NullPointerException` escape and hastily classify every NPE as an input error. If an NPE still happens inside logic operating on a model guaranteed non-null, investigate a bug.

## 4. Checked and Unchecked Exceptions: Useful, Not Sufficient for Classification

Java has this hierarchy:

```text
Throwable
  +-- Exception
  |     +-- IOException             (checked)
  |     +-- SQLException            (checked)
  |     +-- RuntimeException        (unchecked)
  |            +-- IllegalArgumentException
  |            |      +-- NumberFormatException
  |            +-- NullPointerException
  |            +-- IndexOutOfBoundsException
  |            +-- IllegalStateException
  +-- Error
        +-- OutOfMemoryError
        +-- StackOverflowError
```

- **Checked exception**: an exception the compiler requires catching or declaring in `throws`, such as `IOException`, `SQLException`, or custom business exceptions extending `Exception`.
- **Unchecked exception**: `RuntimeException` and its subclasses, plus `Error`. Not enforced by the Java compiler to catch/declare.
- **Checked does not automatically mean retryable**. An `IOException` could be a permanent file permission error that retrying cannot fix, or transient I/O.
- **Unchecked does not automatically mean bug**. `NumberFormatException` on input `"abc"` is expected parser behavior.
- **Checked does not automatically mean input error**. `SQLException` can stem from network issues, schema migrations, constraints, or buggy SQL.
- **`IllegalArgumentException` is not always client bad input**: if an internal method passes a wrong argument to an API, that is a **caller** contract violation.
- **`IllegalStateException` is not always a bug**: a domain state disallowing an action may be an expected conflict, though it is better represented with an explicit domain error/result type.
- **`Error`** usually signals severe failure; never use `catch (Throwable)` to convert everything into a "400".

**Rule:** When translating an error into a public result, inspect **operation + trust boundary + contract**. Exception types help code readability, but the class name does not replace diagnosis.

## 5. Designing Validation: Know Data Is Invalid Before Applying Business Logic

### 5.1. Layered Validation

A simple pipeline for external data:

1. **Size limits** before parsing or allocating large buffers; e.g., a 128-character request limit in this exercise. Real applications must also cap **bytes** read from the network rather than relying solely on `String.length()`.
2. **Encoding/framing**: valid UTF-8, proper payload structure, expected field count, splitting fields without dropping empty trailing slots.
3. **Syntax/type**: integers, decimals, dates/times, IDs matching the published grammar.
4. **Range/semantic**: quantity 1..1000, positive price within allowed bounds, dates within business range.
5. **Cross-field validation**: start/end values, totals, relationships across fields.
6. **Domain validation/authorization**: permission to order, valid account, inventory status, version conflicts.
7. **Only then** pass the valid domain object into processing logic with clear invariants.

Enforce constraints as early as possible, without pointlessly duplicating validation in every method. Define a clear contract: what does the parse layer guarantee? What does the domain model guarantee? What conditions can the persistence layer reject?

### 5.2. Parsing Text to Numbers Without Exposing JVM Exception Messages as an API

```java
int quantity;
try {
    quantity = Integer.parseInt(rawQuantity);
} catch (NumberFormatException ex) {
    throw new BadInputException("quantity must be an integer");
}
```

This snippet **illustrates a method where `rawQuantity` exists**, and `BadInputException` is defined in the complete program in Section 9.

Do not return `ex.toString()` directly to users: the exception may carry sensitive input, implementation details, or wording that varies across JDK versions. Use stable, protocol-friendly validation messages and log internally as appropriate.

### 5.3. Monetary Prices Need `BigDecimal` and a Clear Format Contract

For money, `double` has binary representation errors and is unsuitable when exact decimal arithmetic under accounting rules is required. Example:

```java
BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(2));
System.out.println(total.toPlainString()); // 39.90
```

Use `BigDecimal(String)`, `BigDecimal.valueOf(...)` where appropriate, and `compareTo` for comparisons. Do not use `new BigDecimal(0.1)` expecting an exact decimal 0.1 from binary floating-point. If the system requires at most or exactly two decimal places, define whether to **round or reject**, rather than silently rounding invalid inputs.

The Section 9 example **rejects** prices with more than two decimal places (`19.955`), as well as prices ≤ 0 and > 99999.99. It calls `price.setScale(2)` only after verifying scale and range. Depending on the protocol, you may need to **require** exactly two digits, forbid exponent notation, or enforce locale-specific formatting; those rules are domain decisions, not `BigDecimal` defaults.

## 6. Common Data Errors in Current Java

| Data Source | API / Check | Possible Error | Proper Assessment |
| --- | --- | --- | --- |
| Integer string from user | `Integer.parseInt`, `Long.parseLong` | `NumberFormatException` | Input error **if** the string truly came from the user and violates the contract |
| Decimal number | `new BigDecimal(String)` | `NumberFormatException` | Parse error; add precision/range checks per domain |
| Dates | `LocalDate.parse` / `DateTimeFormatter` | `DateTimeParseException` | Input syntax/semantic error if user-supplied date |
| UTF-8 bytes | `CharsetDecoder` and `CodingErrorAction.REPORT` | `CharacterCodingException` | Bytes violate encoding contract at the trust boundary |
| Payload missing fields | Schema check / `split(..., -1)` | Application-defined exception | Invalid data; **do not** let `ArrayIndexOutOfBoundsException` crash |
| ID failing grammar | Regex / validation code | Domain validation exception | Should not be treated as a developer bug |
| Integer overflow | `Math.addExact` / `multiplyExact` | `ArithmeticException` | Check source/range: user exceeded limit, design flaw, or broken invariant |
| Corrupted legacy DB data | Persistence parser/mapper | Similar parse exceptions | **Data integrity/configuration incident**, do not automatically blame the current client |
| Bad internal method argument | Java API argument check | `IllegalArgumentException` | Usually a **caller bug**, not necessarily an input error |
| Bad list index in business logic | `list.get(index)` | `IndexOutOfBoundsException` | Usually an indexing/invariant bug in code |
| Unreachable file/socket | I/O APIs | `IOException`, `SocketTimeoutException` | Dependency/operational or policy/permission — inspect context |

### 6.1. Strict Date Parsing Example Without "Auto-Fixing" Invalid Input

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;

DateTimeFormatter formatter = DateTimeFormatter
        .ofPattern("uuuu-MM-dd")
        .withResolverStyle(ResolverStyle.STRICT);
LocalDate date = LocalDate.parse("2026-02-28", formatter);
// "2026-02-30" will be rejected with DateTimeParseException.
```

This is an illustrative snippet to place inside a method with the corresponding imports. Using `uuuu` and strict resolution clarifies the calendar date contract. Do not call `LocalDate.parse` and catch all exceptions as "invalid order ID".

### 6.2. Malformed UTF-8 Bytes: Do Not Silently Accept Replaced Data

```java
java.nio.charset.CharsetDecoder strictUtf8 =
        java.nio.charset.StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(
                    java.nio.charset.CodingErrorAction.REPORT)
                .onUnmappableCharacter(
                    java.nio.charset.CodingErrorAction.REPORT);

String value = strictUtf8.decode(
        java.nio.ByteBuffer.wrap(receivedBytes)).toString();
```

This belongs in a method with `byte[] receivedBytes` and handles `CharacterCodingException`. `new String(bytes, UTF_8)` can replace malformed sequences with the replacement character; if the protocol requires strict UTF-8, a decoder configured with `REPORT` ensures explicit rejection. Still bound input bytes and validate data as needed.

## 7. Programming Errors: Relying on Invariants and Caller Responsibility

### 7.1. NPEs and Index Errors

Example:

```java
Order validatedOrder = getOrderFromTrustedDomainLayer();
String id = validatedOrder.id; // Must not be null per contract.

String cachedName = null;        // Internal bug.
cachedName.length();             // NullPointerException.
```

This is **illustrative code intentionally triggering a bug**, not a standalone program. If an internal field was declared non-null by contract yet left unassigned, fix the code/lifecycle instead of telling the client "invalid product name format".

Similarly:

```java
java.util.List<String> items = java.util.List.of("one");
String second = items.get(1); // IndexOutOfBoundsException.
```

Check the origin of the index. If the index is external input and the application failed to validate it, add validation at the boundary. If the index was computed by faulty internal logic, fix the algorithm and write unit tests.

### 7.2. `Objects.requireNonNull` Does Not Equal Proper User Validation

`Objects.requireNonNull(arg)` is useful for asserting **internal contracts**: an argument required to be non-null by a method called only after validation. At a public API receiving a user body, however, if a null body is an expected failure, return an explicit validation error rather than relying on a `NullPointerException`.

Two different meanings:

```java
// User-facing boundary:
if (requestBody == null) {
    throw new BadInputException("request body is missing");
}

// Internal method contract:
this.repository = java.util.Objects.requireNonNull(repository,
        "repository dependency must be configured");
```

These illustrate contexts with `requestBody`, `repository`, and an appropriately defined exception class. Do not "fix" a misconfigured null repository by telling the client their request is malformed.

### 7.3. Do Not Turn Bugs into "Bad Data"

Dangerous anti-pattern:

```java
try {
    processValidatedOrder(order);
} catch (RuntimeException ex) {
    // Wrong: ClassCastException, NullPointerException, IndexOutOfBoundsException,
    // or logic errors all get blamed on the client.
    throw new BadInputException("bad request");
}
```

This illustrative code **should not be used**, because it loses cause distinction and hides stack traces/context. Instead, catch **only the expected exception on the exact operation**, or let bugs surface to the global error handler/tracking.

**Note:** "surface" does not mean exposing stack traces to users. The public API can return a generic 500, while internal channels retain the stack trace, request/correlation ID, alerts, and tests to fix the bug.

## 8. System/Dependency Errors and Business Conflicts

### 8.1. I/O/DB Timeouts Are Not Data Errors

A completely valid request can still fail because of:
- Database down or connection pool exhausted.
- Disk out of space or changed file permissions.
- Network timeout, DNS failure, unresponsive remote service.
- Container CPU/memory limits causing interruptions.

The nature of these is typically **operational failure**, not a request to fix the quantity field. HTTP (for a REST API) can choose `503 Service Unavailable` or an appropriate 5xx code; retries must consider HTTP method and idempotency.

Do not infer from every `IOException` that a retry will succeed. For example, a persistent `AccessDeniedException` due to missing permissions may require fixing configuration/permissions; a `SocketTimeoutException` after sending a transaction may leave an **unknown outcome**, requiring a status query or idempotency key rather than blind infinite retries.

### 8.2. Valid Data Conflicting with State

Examples:
- The client updates version 3 while the stored record is already at version 4.
- An order ID already exists and policy forbids duplicates.
- Request to cancel an already shipped order.
- The user lacks permission to perform the operation.

These are **domain/authorization decisions**, not automatically bugs. You can use typed results, domain exceptions, HTTP 409 (conflict), or 403/404 depending on policy. Likewise, do not lump all of these into "422" when the payload format is completely valid.

**Important boundary:** If code asserts a business invariant without guarding against race conditions, the wrong outcome may be a **transaction/concurrency bug**, even if it initially surfaces as a DB constraint error. Analyze the workflow rather than guessing from a `SQLException`.

## 9. Complete Java 15 Program: Distinguishing Input, Dependency, and Bug

The following example uses a **three-field string input**:
- `orderId|quantity|price`;
- order ID is one uppercase letter followed by 2–11 uppercase alphanumeric characters;
- quantity is an integer from 1 to 1000;
- price is positive, at most 99999.99, with at most 2 decimal places.

These constraints are **defined for this exercise**, not a universal retail standard. The delimiter is `|`, with no automatic trimming or canonicalization; real systems must explicitly specify encoding, locale, payload size, currency rounding, and versioning.

Classification outcomes:
- `BadInputException extends Exception` for known **client input errors**; stable business messages.
- `IOException` simulating a dependency outage **after the input is valid**.
- `NullPointerException` intentionally triggered **in internal code** after parsing to prove a bug is **not** an input error.
- `runCase(...)` is a **test harness** catching `RuntimeException` to print a verifiable line; production code must log/alert or propagate properly, and must never turn bugs into success.

Save the file as **`FaultClassificationDemo.java`**:

```java
import java.io.IOException;
import java.math.BigDecimal;

public final class FaultClassificationDemo {
    static final class BadInputException extends Exception {
        BadInputException(String message) { super(message); }
    }

    static final class Order {
        final String id;
        final int quantity;
        final BigDecimal unitPrice;

        Order(String id, int quantity, BigDecimal unitPrice) {
            this.id = id;
            this.quantity = quantity;
            this.unitPrice = unitPrice;
        }

        BigDecimal total() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    static Order parseRequest(String body) throws BadInputException {
        if (body == null || body.isBlank()) {
            throw new BadInputException("request body is missing");
        }
        if (body.length() > 128) {
            throw new BadInputException("request is too long");
        }

        String[] fields = body.split("\\|", -1);
        if (fields.length != 3) {
            throw new BadInputException("expected 3 fields");
        }
        String id = fields[0];
        if (!id.matches("[A-Z][A-Z0-9]{2,11}")) {
            throw new BadInputException("orderId format is invalid");
        }

        final int quantity;
        try {
            quantity = Integer.parseInt(fields[1]);
        } catch (NumberFormatException e) {
            throw new BadInputException("quantity must be an integer");
        }
        if (quantity < 1 || quantity > 1000) {
            throw new BadInputException("quantity must be 1..1000");
        }

        final BigDecimal price;
        try {
            price = new BigDecimal(fields[2]);
        } catch (NumberFormatException e) {
            throw new BadInputException("price must be a decimal");
        }
        if (price.scale() > 2) {
            throw new BadInputException("price supports at most 2 decimals");
        }
        if (price.signum() <= 0
                || price.compareTo(new BigDecimal("99999.99")) > 0) {
            throw new BadInputException("price must be > 0 and <= 99999.99");
        }
        return new Order(id, quantity, price.setScale(2));
    }

    static void process(String body, boolean simulateDependencyFailure,
                        boolean simulateBug)
            throws BadInputException, IOException {
        Order order = parseRequest(body);
        if (simulateBug) {
            // Simulated internal programming bug; not caused by input syntax.
            String mustBeInitialized = null;
            mustBeInitialized.length();
        }
        if (simulateDependencyFailure) {
            throw new IOException("Simulated storage outage");
        }
        System.out.println("OK: order=" + order.id
                + ", total=" + order.total().toPlainString());
    }

    static void runCase(String name, String body,
                        boolean ioFailure, boolean programmingBug) {
        System.out.print(name + " => ");
        try {
            process(body, ioFailure, programmingBug);
        } catch (BadInputException e) {
            System.out.println("INPUT_ERROR: " + e.getMessage());
        } catch (IOException e) {
            System.out.println("SYSTEM_ERROR: dependency unavailable");
        } catch (RuntimeException e) {
            // This catch is a demonstration/test harness only:
            // production code must log/alert with a correlation ID,
            // return a generic 500, and never silently accept/ignore the bug.
            System.out.println("BUG_DETECTED: "
                    + e.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        runCase("valid", "A12|2|19.95", false, false);
        runCase("missing-field", "A12|2", false, false);
        runCase("bad-quantity", "A12|x|19.95", false, false);
        runCase("quantity-range", "A12|0|19.95", false, false);
        runCase("bad-price", "A12|2|NaN", false, false);
        runCase("precision", "A12|2|19.955", false, false);
        runCase("bad-id", "a12|2|19.95", false, false);
        runCase("negative-price", "A12|2|-1.00", false, false);
        runCase("empty-field", "A12||19.95", false, false);
        runCase("missing-body", null, false, false);
        runCase("dependency", "A12|2|19.95", true, false);
        runCase("program-bug", "A12|2|19.95", false, true);
    }
}
```

### 9.1. Compile and Run

With a JDK supporting Java 15:

```bash
javac --release 15 FaultClassificationDemo.java
java FaultClassificationDemo
```

**Exact verified stdout compiled and run** on a modern JDK with `javac --release 15`:

```text
valid => OK: order=A12, total=39.90
missing-field => INPUT_ERROR: expected 3 fields
bad-quantity => INPUT_ERROR: quantity must be an integer
quantity-range => INPUT_ERROR: quantity must be 1..1000
bad-price => INPUT_ERROR: price must be a decimal
precision => INPUT_ERROR: price supports at most 2 decimals
bad-id => INPUT_ERROR: orderId format is invalid
negative-price => INPUT_ERROR: price must be > 0 and <= 99999.99
empty-field => INPUT_ERROR: quantity must be an integer
missing-body => INPUT_ERROR: request body is missing
dependency => SYSTEM_ERROR: dependency unavailable
program-bug => BUG_DETECTED: NullPointerException
```

The program outputs **12 lines of stdout**: 1 happy path, 9 input errors, 1 dependency failure, and 1 intentionally injected bug. It has no random output and needs no external network or database. The labels `INPUT_ERROR`, `SYSTEM_ERROR`, and `BUG_DETECTED` are **test labels**, not built-in Java classes or automatic HTTP status codes.

### 9.2. Why Are the Catch Blocks Placed Like That?

- Only `parseRequest(...)` is responsible for knowing **where the client string violates the contract**. It turns `NumberFormatException` thrown on the **exact input-parsing operation** into `BadInputException` with a stable message.
- `process(...)` does not wrap the entire body in `catch (RuntimeException)`. If validated logic dereferences a null internal variable, the exception **propagates** instead of reporting bad input.
- `IOException` occurs only in the simulated dependency failure **after parsing succeeds**; the test harness reports a generic "dependency unavailable" without exposing the simulated internal message.
- `runCase(...)` catches `RuntimeException` **solely to print a verifiable bug line in the article**. In production, a global error handler can record the stack trace/correlation ID and return a generic 500, while still having proper observability, alerting, or rethrowing. **Never silently swallow the error or report business success.**
- `BadInputException extends Exception` is just one way to represent an error; an application may use a domain result object instead of throwing when invalid input is very common.
- `String.split("\\|", -1)` preserves empty fields; thus `A12||19.95` is not collapsed into two fields. This rule is essential for reporting the right failing field.
- `BigDecimal` preserves exact decimal money math per the contract; `double` is not used where exact calculations are needed.
- Input `"1E2"` is accepted by `BigDecimal` as 100 because Java supports exponent notation. If the product contract **only** permits the `123.45` form, add a syntax regex/schema check before constructing `BigDecimal`; this article does not claim this parser forbids all scientific notation.

### 9.3. What Makes This Demo Not Production-Ready

This is an **illustrative parser**, not a complete REST controller. It omits:
- Unicode normalization or wire-level byte size limits; length 128 counts UTF-16 code units.
- Authentication/authorization, request IDs, audit policies, currency codes, tax, and rounding rules.
- Uniqueness checks and database transactions.
- HTTP status configuration, JSON error schemas, correlation IDs, and log sinks.
- Resource limits at the network layer prior to decoding.
- Retries/circuit breakers for dependency failures.
- Extended validation for exponential numbers, currency symbols, or locale-specific thousand separators.

Do not treat a console example as proof that an application handles all malicious data, concurrency, or business risks.

## 10. Exception-to-Responsibility Map Across Layers

| Layer | Exception or Condition | Initial Classification | What Next? |
| --- | --- | --- | --- |
| HTTP body decoder | Malformed UTF-8, oversized payload | Invalid external input | 400/413 depending on contract and security |
| JSON/form/CSV parser | Missing field, unexpected syntax, unknown mandatory type | Invalid external input | 400 or 422 with clear error schema |
| Input validation | Quantity 0, bad date format/range | Invalid external input | 422 or 400, field-level message |
| Domain command | Duplicate ID, optimistic lock version mismatch | Business conflict | 409 or appropriate domain result |
| Authorization | Insufficient identity permissions | Security decision | 403/404/401 per situation/policy |
| Business implementation | NPE, invalid cast, illegal index from code | Programming defect | Generic 500, internal log/alert |
| Internal invariant check | `IllegalStateException` from bad lifecycle | Programming defect or state conflict | Investigate contract; do not default to 400 |
| Storage/remote service | Timeout, connection refused | Operational/dependency error | 503/504/appropriate 5xx, retry **if safe** |
| Persistence mapping | DB record violates internal schema | Data integrity/configuration incident | 500/alert/quarantine; do not blame current user |
| Runtime | OOM/StackOverflow/fatal VM error | Process/infra incident | Health check, recovery/deployment; do not return 400 |

**HTTP statuses are illustrative and depend on API design.** `400` and `422` are used differently across APIs; what matters more is keeping client-fixable errors **distinct** from server errors needing investigation. Never send raw exception stacks, SQL text, file paths, tokens, or user secrets in responses.

## 11. Designing Exception Translation Without Losing Root Causes

### 11.1. Translate Exceptions Only at the Exact Boundary

A good pattern:

```java
static int parsePositiveQuantity(String value) throws BadInputException {
    final int q;
    try {
        q = Integer.parseInt(value);
    } catch (NumberFormatException cause) {
        throw new BadInputException("quantity must be an integer");
    }
    if (q <= 0) {
        throw new BadInputException("quantity must be positive");
    }
    return q;
}
```

This is an illustrative snippet (requiring `BadInputException` as in Section 9). If you need to **preserve the cause** for logging/troubleshooting, add a `BadInputException(message, cause)` constructor and wrap with `new BadInputException(..., cause)`. For client input, many applications deliberately omit the cause/message if it could contain sensitive raw input; follow your logging policy.

In infrastructure layers:
- An adapter `IOException` can be translated to `DependencyUnavailableException` per the domain/application contract.
- **Preserve the cause chain** and internal technical metadata (resource, operation, latency, status when safe).
- Do not treat every I/O error as "retryable" and do not parse exception messages to drive control flow.
- When rethrowing, retain relevant information; never replace it with `throw new Exception("failed")` and discard stack/cause.

### 11.2. Stable Error Codes, User-Friendly Messages

A public API can design:

```json
{
  "code": "INVALID_QUANTITY",
  "message": "Quantity must be an integer from 1 to 1000",
  "field": "quantity",
  "requestId": "req-example-001"
}
```

This is an **illustrative JSON example**, not output from the Section 9 program. Never use the exception class name as a public error code because internal details can change across JDK versions.

A programming error can return:

```json
{
  "code": "INTERNAL_ERROR",
  "message": "Unable to process request",
  "requestId": "req-example-001"
}
```

**Never** put method names, stack traces, SQL, file paths, or internal object dumps in responses. The `requestId` can link the response to internal logs, though an attacker-supplied `requestId` should not be trusted unvalidated as a unique lookup key.

### 11.3. Logs, Metrics, and Traces by Error Category

Example internal observability fields:
- `error.category = invalid_input | domain_conflict | programming | dependency`.
- `error.code = INVALID_QUANTITY | DB_UNAVAILABLE | INVARIANT_BROKEN`.
- `request.id` / `trace.id`, operation, endpoint, service version, timestamp.
- `exception.type`, **internal** stack trace when unexpected.
- Separate counts/rates by category and severity.

**Avoid data leaks:** do not log passwords, private keys, tokens, raw credit-card data, bodies with PII, or full sensitive SQL parameters. For validation errors, logging field names and error codes is usually more useful than raw values. Do not use raw user input as high-cardinality metric labels.

## 12. Retries and Return Messages Differ Across Error Types

| Error Type | Retry Same Request As-Is? | Why |
| --- | --- | --- |
| Syntax/range input error | Usually **no**, until payload is fixed | Retrying will not turn `"abc"` into an integer |
| Domain conflict | Situational; needs fresh data/state/version | Blind retries may repeat the conflict |
| Programming error | **Do not** retry indefinitely just to mask a bug | Can keep failing, multiply load, or corrupt data |
| Transient dependency timeout | **Bounded** retry possible if operation is safe | Requires backoff, jitter, circuit breaker, and deadline |
| Timeout after write/commit with unknown outcome | **Do not** blindly retry as if nothing happened | Needs idempotency key or transaction status lookup |
| Resource exhaustion / OOM | Address process health, capacity/backpressure | Immediate retries can worsen the outage |

**A checked exception does not automatically justify retrying.** Likewise, an unchecked exception does not mean every request should be rejected as bad input. **Root cause and operation semantics** determine the right next step.

If the system consumes from a queue:
- Invalid payloads can be rejected/quarantined/dead-lettered per policy to avoid infinite poison-message retries.
- Dependency errors can be requeued with delay/backoff and max attempts.
- Programming bugs require strong alerting, DLQ routing, or stopping the consumer after safeguarding data per runbook.
- All branches must check duplicates/idempotency to prevent side effects on message redelivery.

## 13. Diagnosing Through Stack Traces Without Guessing

A stack trace shows **where the failure was detected**, not necessarily where the root cause began. Process:

1. **Read the exception type, message, cause chain, and suppressed exceptions**; check which layer wrapped the exception.
2. **Find the first frame in application code** where data crosses a boundary, without assuming that frame is the sole cause.
3. **Determine data provenance**: raw user payload, DB record, configuration, library result, or internal object.
4. **Check against the contract**: was the field validated, what are the method's preconditions, who is the caller?
5. **Build a minimal reproducer** using masked inputs or safe fixtures.
6. **Check timing and dependencies**: DB timeouts, CPU, memory, network, feature flags, migrations.
7. **Classify and fix**: input/domain (fix payload), bug (fix code), operational (restore service), data-integrity (fix data source/migration).
8. **Add regression tests** at the originating layer and verify public error mapping.

### Example: An NPE Alone Does Not Prove Root Cause

If a log shows:
```text
java.lang.NullPointerException
    at com.example.OrderService.calculateTotal(...)
```

This line is **only an illustrative stack trace**, not taken from the demo, and does not prove the user passed null. You must inspect what inputs `calculateTotal` receives, where null is allowed, what the parse layer guarantees, who constructs the objects, and whether races or misconfigurations exist.

**Avoid the anti-pattern "catch NullPointerException and return default 0"**: it can turn a bug into wrong monetary amounts or broken permission checks. If null is allowed, design the model and flow explicitly for null/`Optional` up front.

## 14. Commonly Misclassified Errors

### 14.1. `IllegalArgumentException` Has More Than One Meaning

- User supplies an item category not in the allowed set → validatable input error.
- Service calls `Collections.copy(dest, src)` with a wrongly sized `dest` due to internal logic → caller misuse/bug, possibly throwing `IndexOutOfBoundsException`.
- Deployment misconfigures `Duration.ofSeconds`, port, or locale → configuration error.
- A library throws `IllegalArgumentException` because an API caller violated its contract → inspect the call site and trust boundary.

### 14.2. `NumberFormatException` Can Appear After Normalization Bugs

For example, a user enters `"1,000"`, and whether US or VN formatting applies was never specified:
- If the protocol allows only `1000`, it is invalid input by format.
- If the UI allows locale-specific separators but the backend forgot to handle them, it may be an **integration bug**.
- If data stored in the DB changed format across a migration, it is a data compatibility/integrity issue.

Never write `try { parseInt } catch { return 0; }`: zero can silently become a valid/wrong business value and hide the cause.

### 14.3. `ClassCastException` Also Depends on Data Origin

Casting an internal object wrongly due to bad inheritance/type assumptions is usually a bug. However, when deserializing external data with an unallowed discriminator/type, validate the schema first and return a safe input error rather than **letting a cast blow up into an arbitrary 500**. Fix the boundary/schema instead of treating every `ClassCastException` as user fault.

### 14.4. DB Constraints and Race Conditions

A unique constraint failure because a client tried to create an existing ID can be a domain conflict. However:
- If code checks and then inserts without proper transaction/constraint handling and hits a race, investigate concurrency design.
- A foreign key violation can come from an invalid reference in input, or inconsistent internal data/transactions.
- `SQLException`/network errors are operational; SQL syntax errors in hard-coded queries are usually bugs.

**Read the DB `SQLState`/error code and operation context** rather than writing `catch (SQLException) -> "invalid data"` for everything.

## 15. Security and Resource Limits When Diagnosing Input

A type-correct parser is not secure enough on its own. Also ensure:
- Cap request **bytes** before decoding, and bound field/array element counts, nesting depth, string lengths, and timeouts.
- Decode UTF-8 strictly when the protocol requires exactness, avoiding arbitrary Unicode normalization that alters business identifiers.
- Check min/max bounds and integer overflow; use `Math.addExact`/`Math.multiplyExact` when overflow must fail, then classify by data provenance and invariants.
- Avoid regexes vulnerable to **catastrophic backtracking** on long inputs; prefer simple regexes or bounded parsers.
- Never pass raw user input into SQL, shell commands, file paths, or unrestricted reflective class names; use prepared statements, allowlists, and path validation.
- Never let exception messages leak file paths, secrets, SQL, stack traces, internal hostnames, or tokens.
- Apply rate limiting in case attackers flood invalid inputs to overload parsers or logs.
- Never accept **partial** commands just because some fields parsed; validate completely before side effects.
- When validation fails, **never** recover by injecting dangerous defaults such as `quantity=1`, `price=0`, or `role=admin` unless explicitly documented and tested as a rule.

**Never catch `Error` broadly in business logic** to send a "bad data" response. With `OutOfMemoryError`, even allocating objects to serialize a response can fail. Rely on health checks, monitoring, memory limits, and infrastructure recovery.

## 16. Testing and Code Review Checklist

A minimal test set for parsers and handlers:
- [ ] **Valid case** is accepted and computes the exact total: `A12|2|19.95 -> 39.90`.
- [ ] **Missing fields** report field count errors without causing index out-of-bounds.
- [ ] **Empty field** (including delimiter) is preserved to report the right failing field.
- [ ] **Malformed integer** and **integer overflow** are both rejected at the input boundary.
- [ ] **Out-of-range quantity** (0, -1, 1001) reports range errors.
- [ ] **Invalid price**: NaN, negative, 0, too large, too many decimal places.
- [ ] **Invalid order ID** grammar/case and oversized payloads are rejected.
- [ ] **Null/blank body** returns an explicit validation error without letting NPE leak across the boundary.
- [ ] **Dependency outage** after validation is classified as a system error, not converted into bad input.
- [ ] **Internal NPE** from a post-validation bug is observed/alerted, neither blamed on the user nor treated as success.
- [ ] **Error responses** do not expose stack traces, SQL, paths, secrets, or sensitive raw payloads.
- [ ] **Transactions/idempotency** are verified under retries or uncertain dependency outcomes.
- [ ] **Corrupted persistent data** is not blamed on the current caller; proper alerts/quarantine exist.
- [ ] **Monitoring** separates counts for `invalid_input`, `programming`, `domain_conflict`, `dependency`, and high-severity incidents.
- [ ] **Regression tests** reproduce fixed bugs and verify the happy path still passes.

Monitor metrics separately: a spike in invalid client inputs may indicate a contract change or UI bug; a spike in programming faults after deployment demands alerts; a spike in dependency errors points to DB/service outages. A dashboard summing everything into a single "exception count" hides actionable direction.

## 17. Practice Questions with Answers

**Q1.** `Integer.parseInt("abc")` throws `NumberFormatException`. Is it definitely a bug?

**Answer:** **No.** If the string comes from user input under a contract requiring integers, this is an expected data error. If the string was generated by code or internal config violating its contract, it may be a bug or configuration issue.

**Q2.** Is `IOException` always a retryable error?

**Answer:** **No.** Transient network failures can be retried with backoff if the operation is idempotent, but permanent file permission errors or invalid paths will not heal themselves. Inspect the cause and operation semantics.

**Q3.** A valid HTTP POST hits a `NullPointerException` due to an uninitialized internal field. Should you return 400?

**Answer:** **No.** This is an internal bug; return a generic server error, log/alert with a trace ID, and fix with a regression test.

**Q4.** If a user sends a null body and the handler did not validate it, is `NullPointerException` a user error or a code error?

**Answer:** A null body may be invalid input, but **letting it cause an NPE inside the handler** shows missing boundary validation/contract handling. Add validation at the boundary and return an explicit input error; do not rely on NPE as an implicit catch-all label.

**Q5.** A client tries to create an order that already exists, with a properly formatted payload. Is this bad syntax or conflict?

**Answer:** **Conflict/state-dependent domain error**, typically handled with a dedicated business code (possibly HTTP 409). Do not call it a bug solely because the DB rejected a unique constraint.

**Q6.** Why is `catch (RuntimeException) -> BadInputException` dangerous?

**Answer:** It catches programming errors such as NPEs, casts, index errors, and broken invariants, giving clients misleading diagnostics and potentially hiding serious defects. Translate only known exceptions on the specific parsing/validation step.

**Q7.** A DB record has a malformed format, while the user's GET request is valid. Is returning "user entered invalid data" correct?

**Answer:** **No.** This may be a data-integrity issue or migration bug. Investigate the origin and reconcile the service/DB contract; do not tell users to fix a payload they did not send.

**Q8.** Why use `BigDecimal` for the price example and check scale?

**Answer:** It represents exact decimal numbers for contracted calculations; scale/range are business rules to enforce explicitly, not auto-accepting arbitrary precision and rounding silently.

**Q9.** Is `OutOfMemoryError` an input error you can catch and turn into a steady JSON response?

**Answer:** **No.** This is a severe resource/JVM failure. Handle it with monitoring, resource limits, and system-level recovery; the process is not guaranteed to have enough memory even to build a response.

**Q10.** If a timeout happens **after** a transaction write and the client receives no ACK, should it retry immediately and indefinitely?

**Answer:** **No.** The write may already have committed; use idempotency keys, status reconciliation, backoff/deadlines, and bounded retry counts per contract.

**Q11.** What error is `DateTimeParseException` when parsing `"2026-02-30"` from a form?

**Answer:** An input data error if the form defines strict calendar dates. If the value was produced by the server itself from a trusted source, inspect code, configuration, or data integrity rather than returning 400.

**Q12.** Is it okay to log raw exception messages derived from untrusted user input?

**Answer:** Not by default. They may contain raw PII/tokens or inflate log volume/cardinality; prefer controlled error codes, field names, validated request IDs, redaction, and **internal** stack traces only when needed.

**Mastery check:** You can look at any Java error and **ask about data origin, contract, and responsibility**, rather than rigidly labeling by checked/unchecked or NPE/`NumberFormatException`. You can validate before side effects, translate only known errors, protect public responses, and ensure internal bugs remain properly diagnosable.

## 18. Current Reference Documentation Applicable to Modern Java

- [Java SE 15 – Throwable](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/Throwable.html): cause chain, stack trace, checked/unchecked hierarchy.
- [Java SE 25 – Exception](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Exception.html) and [RuntimeException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/RuntimeException.html): supported exception hierarchy.
- [Java SE 25 – NumberFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/NumberFormatException.html): unparseable numeric strings.
- [Java SE 25 – Integer.parseInt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html#parseInt(java.lang.String)): integer parsing contract and failures.
- [Java SE 25 – BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): decimal numbers, scale, `compareTo`, `setScale`, and `multiply`.
- [Java SE 25 – LocalDate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html): parsing and calendar dates.
- [Java SE 25 – DateTimeFormatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html): strict resolution and `uuuu-MM-dd` pattern.
- [Java SE 25 – CharsetDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): `REPORT` for malformed/unmappable bytes.
- [Java SE 25 – Objects.requireNonNull](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html#requireNonNull(T)): preconditions for internal contracts.
- [Java SE 25 – IOException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/IOException.html): I/O failures, not automatically retryable.
- [Java SE 25 – Math.addExact](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#addExact(int,int)): overflow checking when needed.
- [Java SE 25 – Error](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Error.html): severe failures not to be treated as ordinary business exceptions.
- [Java SE 25 – SQLException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLException.html): `SQLState`/vendor code/cause for DB diagnostics, without assuming one uniform category for all database issues.
- [IETF RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured HTTP error representation when designing public APIs; apply per protocol/product requirements.

**Remember:** **Bad data** violates a contract at a trust boundary; a **bug** breaks an invariant or misuses an API contract; a **system error** is an unresponsive dependency or resource; a **domain conflict** is business state rejecting a syntactically valid request. Exception names help pinpoint where an error was detected, **not determine its root cause by themselves**. Catch and translate errors at the right place, keep internal details for fixing bugs, return safe responses, and test each category independently.