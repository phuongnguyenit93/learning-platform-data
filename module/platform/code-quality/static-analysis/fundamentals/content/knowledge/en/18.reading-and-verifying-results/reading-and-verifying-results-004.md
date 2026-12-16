# Relating Warnings to API Contracts or Business Requirements

> **Context:** This lesson belongs to the **Reading and Verifying Results** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module studies static analysis of Java source code and bytecode, from CFG, data flow, and abstract interpretation to bug detection and security risk rules; it also guides reading warnings, distinguishing false positives, and integrating checks into IDEs, builds, and CI. This lesson focuses on an essential capability: **evaluating warnings against API contracts and real business requirements**, rather than mechanically editing code to match tool messages.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **analyzer warnings**, **API contract violations**, **coding-rule violations**, and **business requirement violations**.
2. Translate an API contract into verifiable **preconditions**, **postconditions**, **invariants**, **exceptional behavior**, and **state/resource ownership**.
3. Trace backwards through sources, sinks, call chains, path conditions, and heap data to verify Java warnings.
4. Assign fix responsibility to the **caller**, **callee**, **contract**, **analyzer model**, or **build process**.
5. Classify warnings into **true positive**, **technical false positive**, **policy mismatch**, **accepted risk**, and **insufficient evidence**.
6. Evaluate nullability, collections, parsing/exceptions, SQL injection, record access control, resource ownership, and concurrency scenarios against business criteria.
7. Build regression tests and record triage decisions so IDE/build/CI results remain verifiable later.

## 1. Why Does a Warning Not Decide Program Correctness on Its Own?

A static analysis tool might report:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: ProfileService.java:42
Message: Result of findDisplayName() may be null
Sink: name.length()
```

This information is useful: a data-flow path modeled by the tool can deliver `null` to a dereference. However, it **does not yet answer** critical questions:

- Is `findDisplayName` **permitted to return `null`** by contract or not?
- If no name is found, should the system **reject the request**, **return a default**, or **use a fallback name**?
- Does the caller uphold an invariant ensuring the name always exists along the path to `length()`?
- Did the analyzer accurately model the library, branch conditions, and bytecode version?
- If an NPE actually occurs, is that an unacceptable failure for this business domain?

A warning is a **signal to check a property**. The API contract and business requirements specify **what property must hold**; checking execution paths determines **whether the code satisfies that property**.

### 1.1. Three Independent Evaluation Layers

| Layer | Question | Example |
| --- | --- | --- |
| **Java semantics** | What can the code do under the language and JVM? | `null.length()` throws `NullPointerException` |
| **API contract** | What are caller/callee allowed or required to do? | `findName` returns `Optional.empty()` when not found |
| **Business requirement** | How must the system behave for users/assets? | If display name is missing, use `"Khách"`; do not return HTTP 500 |

Code can be valid under Java semantics yet violate an API contract. An API can be called per contract yet **that contract is insufficient to protect a business requirement** (e.g., cross-tenant access). A style rule can accurately detect a style violation without indicating a runtime bug.

### 1.2. Quick Distinction Example

```java
static String greeting(String name) {
    return "Xin chào, " + name;
}
```

In Java, string concatenation with a `null` reference produces the text `"null"`, without throwing NPE at that concatenation.

- If the contract allows `null` to represent “no name yet”, the code may be **valid at the Java level** yet return the unwanted content `"Xin chào, null"`.
- If the business requirement is a fallback name `"Khách"`, the code is a **business bug** even though a null-dereference checker stays silent.
- If the contract requires `name != null`, a caller passing `null` already violated the precondition, though the callee returning an odd string instead of throwing is a design choice needing specification/documentation.

**Conclusion:** “No warning” is not equivalent to “meets business requirements”; “has warning” is also not equivalent to “contract violated”.

## 2. What Does an API Contract Contain?

An **API contract** is the set of assumptions and guarantees relied upon when calling a component. It can be expressed through data types, documentation, annotations, interfaces, exceptions, tests, specifications, or framework conventions.

A useful breakdown:

| Component | Question | Example |
| --- | --- | --- |
| **Precondition** | What must the caller guarantee when calling? | `amount > 0`, `id != null` |
| **Postcondition** | On normal completion, what must the callee guarantee? | Return non-`null`, non-negative balance |
| **Invariant** | What must always hold at specified points? | Non-negative stock; order belongs to the right tenant |
| **Exceptional behavior** | On invalid input/state, what is thrown? | `IllegalArgumentException` if quantity ≤ 0 |
| **Side effects** | Which fields, database rows, or resources does the callee modify? | Updates stock after successful transaction |
| **Ownership/lifecycle** | Who creates, uses, and closes resources? | Caller is responsible for closing `InputStream` |
| **Security contract** | Who is allowed to perform the operation, and which data is trusted? | Only the tenant owner may view the order |
| **Concurrency contract** | Is it thread-safe, atomic, or idempotent? | Concurrent orders must not oversell stock |

Not every API publishes all eight items. When information is missing, ask the API owner or consult the business specification; **never invent a contract merely because an analyzer issued a warning**.

### 2.1. Expressing Contracts Logically

For a method `f`, it can be written as a Hoare triple:

\[
\{P\}\ f\ \{Q\}
\]

Where:

- `P`: precondition before executing the call;
- `Q`: expected postcondition on **normal completion paths**;
- `throw` paths require separate conditions and exception outcomes.

Conceptual example:

```text
API: applyDiscount(priceInCents, percent)

Precondition:
  priceInCents >= 0
  0 <= percent <= 100

Normal postcondition:
  result >= 0
  result <= priceInCents

Exceptional policy:
  invalid arguments -> IllegalArgumentException

Business invariant:
  never apply a discount exceeding the approved threshold
```

This is a **hypothetical contract**. Calculation formulas, rounding, percentage bounds, and approval authority must all be confirmed with the business; an analyzer cannot invent them.

### 2.2. Written vs. Implicit Contracts

Contracts can come from:

1. Approved API documentation and product specifications;
2. Types, signatures, Javadoc, annotations (`@Nullable`/`@NonNull` if supported by the framework);
3. Communication standards and error codes (HTTP status, domain exceptions);
4. Tests maintained as acceptance criteria;
5. Domain model invariants (rules on money, permissions, inventory);
6. Agreements between caller/callee and specific library versions.

An existing test is **evidence of expected behavior**, though tests can also be outdated or wrong. A comment may no longer match the implementation. When two sources conflict, confirm the **authoritative source** rather than picking whichever source conveniently dismisses a warning.

## 3. Central Example: `Map.get`, `null`, and Missing-Data Policy

Consider:

```java
import java.util.Map;

final class GreetingService {
    static int displayNameLength(Map<String, String> fields) {
        String name = fields.get("displayName");
        return name.length();
    }
}
```

In terms of Java semantics:

- If `fields == null`, `fields.get(...)` can throw NPE;
- If `fields` is non-`null` but key `"displayName"` is absent or mapped to `null`, `name` is `null`;
- If `name == null`, `name.length()` throws NPE.

An analyzer reporting `Possible null dereference` at `name.length()` may be well-founded.

**However, how to fix it depends on the contract:**

### 3.1. Contract A: Display Name Is a Required Field

If the requirement is: *every valid request must have a non-null displayName; reject missing values as input errors*, make it explicit:

```java
import java.util.Map;
import java.util.Objects;

static int requiredDisplayNameLength(Map<String, String> fields) {
    Objects.requireNonNull(fields, "fields must not be null");
    String name = fields.get("displayName");

    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("displayName is required");
    }

    return name.length();
}
```

Here `String.isBlank()` requires a Java runtime supporting that API (Java 11+). Checking `isBlank` is a contract choice: some systems may allow whitespace-only names; check business rules.

**Outcome:** Instead of an accidental NPE, the missing or blank data path is handled with the chosen exception. If called from an HTTP controller, the web layer can map the error to HTTP 400, though the Java method itself **does not automatically produce HTTP statuses**.

### 3.2. Contract B: Missing Name Uses a Fallback

If the requirement is: *when displayName is absent, use `"Khách"`*, do not throw:

```java
static String displayName(Map<String, String> fields) {
    Objects.requireNonNull(fields, "fields");

    String name = fields.get("displayName");
    if (name == null || name.isBlank()) {
        return "Khách";
    }
    return name;
}
```

Usage site:

```java
String name = displayName(fields);
int length = name.length();
```

Postcondition of `displayName`: on normal return paths with a valid map input, the return value is **non-null**. However, the `String` return type alone does not convey this postcondition to all analyzers; a model or body analysis is needed.

### 3.3. Contract C: Absent Value Is an Expected State

You can choose an API that makes optionality explicit:

```java
import java.util.Map;
import java.util.Optional;
import java.util.Objects;

static Optional<String> findDisplayName(Map<String, String> fields) {
    Objects.requireNonNull(fields, "fields");
    return Optional.ofNullable(fields.get("displayName"));
}
```

The caller must choose the policy:

```java
String name = findDisplayName(fields).orElse("Khách");
```

Do not write:

```java
String name = findDisplayName(fields).get();
```

unless certain the `Optional` holds a value: `Optional.get()` on `Optional.empty()` throws `NoSuchElementException`, **not** NPE. Switching `null` to `Optional` does not automatically solve missing-value handling.

### 3.4. One Warning, Three Non-Equivalent Fixes

| Contract | When `displayName` Is Absent | Handling Direction |
| --- | --- | --- |
| Required field | Input error | Validate and return domain/API error |
| Optional field with default | Normal processing | Return `"Khách"` or approved fallback value |
| Optional field requiring caller decision | Explicit state | `Optional<String>` or domain result type |

Adding `if (name == null) return 0;` solely to silence a warning can be **business-wrong** if missing names must be rejected or need a fallback name.

## 4. Does the Fault Belong to the Caller or Callee?

Some warnings in a callee stem from a caller violating preconditions. Yet there are also APIs promising to accept `null` or empty strings, in which case an unguarded dereference inside the callee is the callee's bug.

### 4.1. API Requires Non-Null Input

```java
import java.util.Objects;

static int requiredLength(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}

static int caller(String input) {
    return requiredLength(input);
}
```

Suppose `requiredLength`'s contract requires `text != null`:

- If `caller` legitimately receives `null` from an outer API and passes it straight through, the caller failed to perform an appropriate contract adaptation.
- `requiredLength` checks its precondition and **deliberately** throws NPE. That may be right if the API specifies NPE for invalid input; if policy requires `IllegalArgumentException`, adjust the error reporting.

A checker reporting “call with possibly null argument” can be useful at the **call site**, even when the callee already uses `requireNonNull`. The property being checked is **whether the call obeys the contract**, not necessarily “the callee might crash unexpectedly”.

### 4.2. API Promises to Handle Null

```java
static int optionalLength(String text) {
    // Contract: null is accepted, meaning "no text"
    return text.length(); // Contract violation if text == null
}
```

Here, a caller passing `null` may be **contract-compliant**; the callee is buggy for failing to handle it.

An implementation matching a “return 0 when missing” policy:

```java
static int optionalLength(String text) {
    return text == null ? 0 : text.length();
}
```

### 4.3. Responsibility Decisions Should Rest on Contract Boundaries

| Case | What to Check/Fix |
| --- | --- |
| Caller passes a value outside published precondition | Caller or adapter layer before the boundary |
| Callee fails to satisfy postcondition on valid input | Callee |
| Precondition/postcondition inconsistent with business requirement | API owner and business clarify together |
| Implementation is right, but analyzer misreads annotation/summary | Analyzer model, rule, or context |
| Scanner scans stale bytecode against new API | Build/scan provenance |
| No reliable contract, multiple interpretations | Do not conclude TP/FP yet; establish policy |

**One bug may have multiple valid fix points.** The final decision should weigh ownership, API consistency, and impact on other callers.

## 5. Exceptions Are Also Part of the Contract

Consider:

```java
static int parsePositive(String raw) {
    int quantity = Integer.parseInt(raw);
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }
    return quantity;
}
```

Java's `Integer.parseInt` can throw `NumberFormatException` on unparseable data, including `null`; `NumberFormatException` is a subclass of `IllegalArgumentException`.

The contract must distinguish:

- For `"12"`: completes normally and returns `12`;
- For `"0"` or `"-3"`: throws `IllegalArgumentException` from the value check;
- For `"abc"` or numbers outside `int` range: `parseInt` throws `NumberFormatException`;
- For `null`: `parseInt` throws `NumberFormatException`.

### 5.1. A Static Warning Can Accurately Report an Exception Yet Not Be a Bug

Suppose a rule reports *unchecked exception may escape* because `parsePositive(null)` can throw.

If the API contract explicitly states:

> Unparseable or non-positive input is a validation error and must be rejected.

then the exceptional path may be **expected behavior**. Still, you must know how it is mapped at the **boundary**. A web layer letting `NumberFormatException` become HTTP 500 instead of 400 may violate user requirements, even though the parse function does what it was designed to do.

### 5.2. Normalizing Errors at the Boundary When Business Requires

```java
static int parseQuantityForRequest(String raw) {
    try {
        int value = Integer.parseInt(raw);
        if (value <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return value;
    } catch (NumberFormatException error) {
        throw new IllegalArgumentException(
            "quantity must be a valid positive integer", error);
    }
}
```

This example chooses to **normalize `NumberFormatException`** into `IllegalArgumentException` while preserving the cause. For `value<=0`, the code throws its own `IllegalArgumentException`, which is not caught by `catch (NumberFormatException)`.

Depending on the specification, a dedicated domain exception may be needed instead of `IllegalArgumentException`. **Never catch all `RuntimeException`s and return default success**, as that easily masks real bugs or produces wrong business behavior.

### 5.3. Checked and Unchecked Exceptions Do Not Carry the Same Meaning

- `IOException` is a checked exception, typically declared/handled per Java rules.
- `NullPointerException`, `IllegalArgumentException`, and `ArithmeticException` are unchecked.
- Absence of `throws` in a signature **does not mean a method cannot throw unchecked exceptions**.

When reading a warning, ask: is the exception **allowed by contract**, **handled at the boundary**, or **escaping in violation of requirements**?

## 6. Relating Warnings to Business Invariants

Not all invariants are encoded in the type system. Consider an inventory system.

Hypothetical contract for a reservation operation:

1. `quantity > 0`;
2. Never allow reserving more than available stock;
3. Never let stock go negative;
4. Two concurrent requests must not reserve a combined quantity exceeding initial stock;
5. Successful operations must be durably recorded if the transaction system requires it.

### 6.1. An Implementation Correct in Sequential Arithmetic but Inadequate for Concurrency

```java
final class Inventory {
    private int available;

    Inventory(int available) {
        if (available < 0) {
            throw new IllegalArgumentException("negative stock");
        }
        this.available = available;
    }

    boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        if (quantity > available) {
            return false;
        }

        available -= quantity;
        return true;
    }

    int remaining() {
        return available;
    }
}
```

With one thread, contract-compliant callers, initially non-negative `available`, and `quantity > 0`, the subtraction after the guard will not produce negative stock.

However, if **two threads share the same `Inventory` instance** without synchronization, both may read the old stock count before updating. There is no atomicity guarantee across the check-then-subtract sequence.

A bug checker testing only **possible negative integer** may stay silent, yet the business requirement “never over-reserve under concurrency” remains unsatisfied.

### 6.2. One Fix Option Within a Single JVM/Object Scope

```java
final class Inventory {
    private int available;

    Inventory(int available) {
        if (available < 0) {
            throw new IllegalArgumentException("negative stock");
        }
        this.available = available;
    }

    synchronized boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (quantity > available) {
            return false;
        }
        available -= quantity;
        return true;
    }

    synchronized int remaining() {
        return available;
    }
}
```

`synchronized` helps protect the state of **the same instance within one JVM** when all accesses follow matching synchronization.

It **does not automatically** guarantee atomicity across multiple JVMs, databases, message processors, and distributed services. If stock is stored in a database, transactions, conditional updates/locking, or appropriate domain mechanisms are needed.

### 6.3. Distinguishing Three Statements

| Statement | Conclusion |
| --- | --- |
| “The method does not divide by 0.” | May be true and unrelated to inventory |
| “Stock is non-negative sequentially on valid input.” | Provable via guards |
| “The system never over-reserves in production.” | Requires concurrency, persistence, and distribution models |

**Rule:** Evaluate a warning for the **exact property checked by the rule**, while assessing missing business requirements through other tests/reviews.

## 7. Security: Safe SQL Does Not Imply Correct Authorization

Suppose a service looks up an order by ID.

### 7.1. SQL Injection and Authorization Are Two Different Contracts

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static String lookupOrderStatus(Connection connection, long orderId)
        throws SQLException {
    String sql = "SELECT status FROM orders WHERE id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, orderId);

        try (ResultSet rows = statement.executeQuery()) {
            return rows.next() ? rows.getString("status") : null;
        }
    }
}
```

Suppose `orderId` comes from an HTTP request; the SQL query properly uses **parameter binding** for the ID value. A SQL injection rule may report nothing.

Yet if a user in tenant A can submit an ID belonging to tenant B and read that order's status, the system violates the **authorization rule**, even without SQL injection.

### 7.2. Access-Control Contracts Must Be Expressed

Hypothetical requirement: *users may only read orders belonging to their authenticated tenant*.

```java
static String lookupOwnOrderStatus(Connection connection,
                                   long orderId,
                                   long authenticatedTenantId)
        throws SQLException {
    String sql = """
        SELECT status
        FROM orders
        WHERE id = ? AND tenant_id = ?
        """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, orderId);
        statement.setLong(2, authenticatedTenantId);

        try (ResultSet rows = statement.executeQuery()) {
            return rows.next() ? rows.getString("status") : null;
        }
    }
}
```

This uses a Java text block (Java 15+). **Critical condition:** `authenticatedTenantId` must come from a **trusted authentication context**, never taken verbatim from a client-supplied query parameter and treated as valid authority. The system must also define policy when not found or unauthorized: returning `null`, a domain result, or 404/403 at the HTTP boundary per specification.

### 7.3. Warning Is Accurate About Source, Yet Must Be Checked Against Sink

A taint analyzer might note that `orderId` is influenced by HTTP. That **does not** prove SQL injection when the ID is bound with `PreparedStatement`. Nor does it **prove authorization is correct**.

| Rule/Warning | Property Under Check | Additional Business Question |
| --- | --- | --- |
| SQL injection | Does input data become SQL syntax? | Is record-level authorization needed? |
| Missing authorization | Does the caller have permission to access the resource? | Which tenant/user owns the order? |
| Possible null return | Query may yield no rows | Should a missing order return 404, Optional, or domain error? |
| Sensitive data exposure | Does data reach an unauthorized destination? | Which fields are allowed to be displayed? |

Differences among these properties are why **a “clean scan” cannot serve as a guarantee that all security requirements are met**.

## 8. Resource Warnings and Ownership Contracts

A checker detecting “resource not closed” cannot be resolved accurately without knowing **who owns the right to close**.

### 8.1. API Receives a Caller-Owned Resource

Suppose the contract is:

> `firstLine(reader)` reads at most one line; **must not close** `reader`, as the caller manages its lifecycle.

```java
import java.io.BufferedReader;
import java.io.IOException;

static String firstLine(BufferedReader reader) throws IOException {
    return reader.readLine();
}
```

`BufferedReader.readLine()` returns `null` at EOF, so the caller still needs to handle this postcondition.

A contract-breaking edit:

```java
static String firstLineAndClose(BufferedReader reader)
        throws IOException {
    try (reader) {
        return reader.readLine();
    }
}
```

The `try (reader)` syntax requires Java support for pre-declared, effectively final resources (Java 9+). This method **closes** the reader upon exiting the block, violating the “borrowed resource” contract. It can break callers intending to continue reading.

### 8.2. An API Creating a Resource Must Clearly Manage Ownership

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Here the method **creates** the reader and does not return it externally, so closing it via try-with-resources is appropriate.

**Triage conclusion:** If a rule demands closing `reader` inside `firstLine` in case 8.1, check the ownership model; do not edit code in a way that alters the contract. Conversely, if `readFirstLine` in 8.2 fails to close the reader, that may be a genuine resource-lifecycle bug.

### 8.3. Questions to Check

- Where is the resource created?
- Is it passed in as a **borrowed** resource or with ownership transfer?
- Can the callee close it before the caller uses it further?
- Does the resource escape via return or field?
- When an exception is thrown, does cleanup execute?
- Do multiple aliases hold the same resource?

## 9. Data Contracts and Warnings That Are Easy to Fix Wrongly

### 9.1. Array Bounds: Is the Index Valid Under Business Rules?

```java
static String selectSeat(String[] seats, int position) {
    return seats[position];
}
```

Java may throw `NullPointerException` if `seats==null` or `ArrayIndexOutOfBoundsException` if the index is out of range.

Yet business requirements may be:

- Seat positions are **1-based**, while Java array indices are 0-based;
- `position == 0` is invalid even though accessing `seats[0]` would not fail;
- An already-booked seat must not be selected even if the index is valid.

A bounds checker only proves **index safety**; it does not prove **correct seat-booking rules**.

Example derived from a 1-based position contract:

```java
static String selectSeat(String[] seats, int position) {
    if (seats == null) {
        throw new IllegalArgumentException("seats must not be null");
    }
    if (position < 1 || position > seats.length) {
        throw new IllegalArgumentException("seat position out of range");
    }
    return seats[position - 1];
}
```

With `position >= 1`, subtracting `position - 1` will not underflow into negative values. Still, the code above **does not yet check available/booked seat status**, because that requirement is not encoded yet.

### 9.2. Java-Valid Arithmetic, Wrong Business Units

```java
static long totalPrice(long priceInCents, long quantity) {
    return priceInCents * quantity;
}
```

An integer overflow rule may warn on the multiplication. With `long`, multiplication can overflow due to Java's bounded integers. A technical fix might be:

```java
static long totalPrice(long priceInCents, long quantity) {
    if (priceInCents < 0 || quantity < 0) {
        throw new IllegalArgumentException("negative amount");
    }
    return Math.multiplyExact(priceInCents, quantity);
}
```

`Math.multiplyExact` throws `ArithmeticException` on overflow rather than wrapping around. Still, the **business contract** must decide:

- Is `quantity == 0` allowed?
- Are there quantity or transaction-value caps?
- On overflow, which domain error should be returned?
- Is currency represented in integer cents or decimals, and what is the rounding policy?

Fixing overflow does not automatically resolve unit, currency, or pricing-policy mistakes.

### 9.3. Default Values Can Mask Invalid Data

```java
static int requestedQuantity(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException error) {
        return 1;
    }
}
```

A reviewer might see no parse exception escaping anymore. Yet if business requires **rejecting invalid values**, returning `1` turns an erroneous request into a valid operation never confirmed by the user.

**Rule:** Never judge a fix solely by “warning gone”; cross-check all **outputs and exception paths** against acceptance criteria.

## 10. Documentation and Annotations: Evidence, Not Magic

An API may publish:

```java
/**
 * Finds a customer nickname.
 *
 * @return nickname or null when no nickname has been set.
 */
static String findNickname(long customerId) {
    // Implementation omitted in this teaching example.
    return null;
}
```

Javadoc already states the return can be `null`. Callers must not dereference blindly.

A framework might use annotations:

```java
// Hypothetical example: @Nullable from an annotation set supported by the project.
@Nullable
String findNickname(long customerId);
```

**Caution:** `@Nullable` in the example has no specific import. Java/JVM has multiple annotation suites with differing semantics/retention. Read the documentation of **the exact annotation and analyzer**; do not assume all annotations are understood identically.

### 10.1. Wrong Annotations Can Create False Negatives

If an implementation actually returns `null` yet the contract is annotated `@NonNull` and the analyzer trusts annotations without inspecting the body, it may **fail to warn** at the caller. The problem does not disappear at runtime.

### 10.2. Verification Rules

1. Check whether the annotation is recognized by the scanner;
2. Check version and retention/target if relevant;
3. Confirm the implementation obeys the contract;
4. Look for wrappers or other interface implementations;
5. If editing an annotation, re-run tests and scans rather than merely watching warning counts drop.

## 11. From Warning to Evidence: Checking Path Feasibility

A trace might read:

```text
Source:
  repository.find(id) returns MaybeNull

Call chain:
  controller -> service -> mapper -> formatName

Sink:
  formatName: name.trim()

Analyzer state:
  name = MaybeNull
```

To verify, do not just read method names. Check the **conditions that the trace must satisfy**.

### 11.1. Spurious Path from Lost Correlation

```java
static int lengthIfAllowed(boolean allowed) {
    String value = null;

    if (allowed) {
        value = "ready";
    }

    if (allowed) {
        return value.length();
    }

    return 0;
}
```

A path-insensitive analyzer might merge `value=null` and `value="ready"` after the first `if`, then report an NPE at `length()`.

Yet on every real path reaching `length()`, `allowed==true`, so `value=="ready"`. A warning solely caused by a spurious abstract state is a **technical false positive** at this site.

**Note:** Confirm the exact source/bytecode and branch conditions; simply seeing two `if (allowed)` statements is not sufficient in programs with side effects, concurrency, or functions mutating state between checks.

### 11.2. One Small Change Turns the Warning into a Real Bug

```java
static int lengthAlways(boolean allowed) {
    String value = null;

    if (allowed) {
        value = "ready";
    }

    return value.length();
}
```

With `allowed=false`, `value==null` at `length()`. This is a concrete witness causing NPE.

### 11.3. Do Not Equate “No Witness Found Yet” with “Bug Ruled Out”

If data comes from a database, another thread, an external service, or a large input space, a few tests failing to reproduce **do not prove** the error path is infeasible.

You can classify as:

- **Evidence of violation:** input/state and execution path causing failure;
- **Evidence of exclusion:** precondition, invariant, guard, or API semantics proving the error path cannot occur;
- **Insufficient evidence:** trace suggests a possible defect, but information is missing;
- **Out of rule scope:** report does not check the business property being asked about.

## 12. Classifying Warnings by Technical vs. Policy Grounds

The label “false positive” is easily abused when a team dislikes warnings. Use clear categories:

| Classification | Pragmatic Definition | Example |
| --- | --- | --- |
| **True positive / real bug** | Feasible path exists violating the applicable rule or contract | Caller passes `null` into an API requiring non-null |
| **Technical false positive** | Tool reports a violation, but the modeled path is infeasible under exact code/semantics | Joining two contradictory branches then reporting NPE |
| **Policy mismatch** | Rule accurately detects what it defines, but the policy does not fit project scope | Javadoc rule requiring Javadoc on every private method too |
| **Accepted risk** | Real risk, approved for acceptance with conditions/expiration | Performance flaw in a feature scheduled for retirement |
| **Unknown / inconclusive** | Insufficient evidence or analyzer lacks model | External return lacks a summary |
| **Version/scope mismatch** | Warning pertains to a different binary/module than the one under review | Scanner read an old JAR |
| **Not applicable** | Rule does not apply to the defined asset or context | SQL injection rule misapplied to an API that does not execute SQL |

### 12.1. Do Not Cure Policy Mismatch with Arbitrary Logic Edits

If a rule requires Javadoc somewhere for style reasons, yet the team deems it unnecessary, the solution may be **changing rule config or policy**, not changing API behavior.

Conversely, if a rule detects a division that genuinely can divide by zero, do not ignore it just because a current customer always sends non-zero numbers; **the input contract must be documented and enforced at the boundary**.

### 12.2. Severity Differs from Business Priority

- **Rule severity:** Default technical consequence level if the issue occurs;
- **Confidence:** Detector certainty level;
- **Exploitability/reachability:** Practical conditions to trigger failure or attack;
- **Business criticality:** Importance of the system/feature;
- **Remediation priority:** Decision combining impact, feasibility, access privileges, and deadline.

An NPE on a rarely used internal reporting endpoint may have a different priority than a tenant-isolation flaw on a payment API. Still, **low priority does not turn a bug into a false positive**.

## 13. A Systematic Warning Triage Workflow

An operational workflow for Java engineers:

1. **Confirm exact artifact:** commit, classpath, JDK version, scanner, rule, file, and method. If the scanner inspects stale bytecode, results do not represent new code.
2. **Read the rule's exact property:** Null dereference, overflow, resource leak, taint, SQL injection, race, or coding standard?
3. **Identify the sink:** Which operation/API is flagged as violating?
4. **Find source and propagation:** Input, return, heap field, array, static state, callback, external library.
5. **Read the API contract:** Precondition, postcondition, exceptions, side effects, ownership, nullability, and missing states.
6. **Read business requirements:** Which states are acceptable, which errors must be reported, which permissions must hold?
7. **Check the path:** Guards, path conditions, call-site conditions, dynamic dispatch, and failures occurring before the sink.
8. **Check missing information:** Unsupported calls, annotations, summaries, concurrency, timeouts, suppressions.
9. **Create a witness or infeasibility proof:** Concrete test or invariant argument; document assumptions.
10. **Classify and assign ownership:** Caller, callee, API design, model, build, policy, or accepted risk.
11. **Choose a contract-aligned fix:** Validation, fallback, API signature, authorization, prepared statement, resource management, synchronization.
12. **Verify and archive evidence:** Regression test, re-scan, review, and CI report on the exact artifact.

### 13.1. Minimum Question Checklist for an Issue

| Question | Evidence |
| --- | --- |
| Which rule is this and how does it define a violation? | Rule documentation, rule version |
| Which code was actually scanned? | Commit, class/JAR hash, build ID |
| Is there a data path to the sink? | CFG/call graph/taint trace |
| What conditions must hold for failure? | Path condition, constraints, input witness |
| What inputs/returns does the API permit? | Javadoc, types, annotations, spec |
| What output or exception does business demand? | Acceptance criteria, error code policy |
| What permissions and invariants exist? | Authorization design, transaction requirements |
| What protections exist and fit the context? | Guards, sanitizers, API semantics |
| Have exceptional paths and side effects been checked? | Tests/summaries/exception CFG |
| Can TP/FP be concluded yet? | Witness or exclusion proof |
| Did the fix alter any permitted behavior? | Unit/integration/contract tests |
| Where was the outcome recorded? | Issue/PR/CI evidence |

## 14. Tests Must Verify the Contract, Not Just Silence the Warning

A good regression test should distinguish **valid inputs**, **invalid inputs**, **boundaries**, and **exceptional paths**.

Suppose business policy states:

> Order quantity must be a positive integer between 1 and 1000; out-of-range inputs must be rejected.

Implementation:

```java
final class QuantityParser {
    static int parse(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("quantity is required");
        }

        final int quantity;
        try {
            quantity = Integer.parseInt(raw);
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                "quantity must be an integer", error);
        }

        if (quantity < 1 || quantity > 1000) {
            throw new IllegalArgumentException("quantity out of range");
        }

        return quantity;
    }
}
```

Illustrative tests with JUnit 5 (requires JUnit dependency in the project):

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class QuantityParserTest {
    @Test
    void validBoundaries() {
        assertEquals(1, QuantityParser.parse("1"));
        assertEquals(1000, QuantityParser.parse("1000"));
    }

    @Test
    void invalidValuesAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> QuantityParser.parse(null));
        assertThrows(IllegalArgumentException.class,
            () -> QuantityParser.parse("0"));
        assertThrows(IllegalArgumentException.class,
            () -> QuantityParser.parse("1001"));
        assertThrows(IllegalArgumentException.class,
            () -> QuantityParser.parse("abc"));
    }
}
```

If someone “fixes” this by `return 1` when `raw == null`, the tests will catch the contract violation even though a null warning disappeared.

### 14.1. Contract Tests vs. Implementation-Detail Tests

- **Contract test:** Checks outputs, exceptions, invariants, and side effects callers are allowed to expect.
- **Implementation-detail test:** Checks usage of an internal helper or exact call order on a specific dependency, often brittle across refactors.

Prefer contract tests for business behavior; use implementation-specific tests when verifying properties like whether an API uses `PreparedStatement` rather than concatenating SQL.

### 14.2. A Test Suite Cannot Replace All Static Proofs

Finite inputs do not cover all paths, heap states, call graphs, and thread interleavings. Tests provide **concrete evidence**; static analysis provides **conditional coverage/approximation**. Combine both forms of evidence rather than treating either as absolute.

## 15. Bringing Triage Results into IDE, Build, and CI

A pipeline might display:

```text
Static analysis: SUCCESS
New High issues: 0
Existing issues: 18
Quality gate: PASS
```

Those lines only tell you **the gate was satisfied given the configuration and scanned inputs**. They do not prove:

- The 18 existing issues were fixed;
- All endpoints comply with their contracts;
- No authorization bugs or business invariant violations exist;
- All dependencies and dynamic classes were analyzed;
- The scanner completed without timeouts;
- The deployed artifact matches the scanned artifact.

### 15.1. Standardizing Metadata for Review Decisions

```text
Rule ID / scanner version:
Code revision / artifact hash:
Finding location / sink:
Source and call chain:
API precondition/postcondition:
Business requirement / owner:
Expected exceptional behavior:
Path condition / witness:
Missing models or assumptions:
Classification: TP / FP / Policy mismatch / Unknown / Accepted risk
Remediation and regression tests:
Reviewer / review date / next action:
```

You do not need to fill every line for trivial issues, but for security warnings or significant bugs, this record helps others understand why an issue was closed or accepted.

### 15.2. Baselines and Suppressions

- **Baseline:** Temporarily accepts a set of known issues as a comparison benchmark; not synonymous with fixed.
- **Suppression:** Directs a warning/rule to be ignored; requires technical justification, narrow scope, and a review mechanism.
- **False positive:** Evidence proves the detector misjudged the specific situation.
- **Accepted risk:** Real issue accepted by governance decision; must not be relabeled as FP.

If an NPE warning lies on an unreachable path due to a framework guarantee yet the tool lacks a model, you can add a contract/model or suppress locally with evidence. If it is a real NPE, do not use annotations to “legitimize” broken runtime code.

## 16. A Practical Decision Flowchart

```mermaid
flowchart TD
    A["Receive static analysis warning"] --> B{"Right source/bytecode, rule, config?"}
    B -->|"No"| M["Fix scope/build mapping and re-scan"]
    B -->|"Yes"| C["Identify property + sink"]
    C --> D["Read API contract + business requirement"]
    D --> E{"Feasible violating execution path?"}
    E -->|"Yes"| F{"Violates applicable contract/policy?"}
    F -->|"Yes"| G["True positive: fix and add tests"]
    F -->|"No"| H["Rule/policy mismatch or accepted behavior"]
    E -->|"No, proved"| I["Technical false positive / improve model"]
    E -->|"Insufficient data"| J["Unknown: investigate further, do not auto-close"]
    G --> K["Re-scan exact artifact + store evidence"]
    H --> K
    I --> K
    J --> L["Gather info: caller, heap, library, tests"]
```

The diagram is a **reasoning workflow**, not a flawless decision algorithm. When a contract-violating path exists yet the analyzer reported it for a different reason, separate the issues before closing the ticket.

## 17. Mistakes to Avoid

| Mistake | Why It Is Wrong | Better Practice |
| --- | --- | --- |
| Returning 0 on any NPE warning | 0 may be wrong business data | Confirm null/missing policy |
| Catching and silencing exceptions | Masks bugs, alters contract | Handle per boundary and error policy |
| Stripping all special characters on taint | Corrupts valid data without guaranteeing safety | Use sink-appropriate safe API/encoding |
| Assuming `PreparedStatement` implies authorization | SQL injection and authorization are two distinct properties | Verify tenant/user ownership |
| Closing resource in callee on `close()` warning | May close a caller-owned resource | Confirm ownership |
| Ignoring races because static scan is clean | Rule may not support concurrency | Check atomic/thread-safety contracts |
| Calling FP after failing to reproduce in a few tests | Finite tests can miss error paths | Find a witness or prove infeasibility |
| Treating fewer warnings as improved quality | May have suppressed or broken behavior | Check contract tests and risk |
| Using severity as sole priority | Lacks reachability and criticality | Combine impact, exploitability, business |
| Treating green scan as proof app meets requirements | Scanner checks only a subset of properties | Verify specs, reviews, and acceptance tests |

## 18. Contract-Based Practice Exercises

Each exercise asks you to **separate the analyzer's technical conclusion** from **required contract behavior**. When information is missing, state what needs verification instead of guessing.

### Exercise 1 — API Requiring Non-Null

Contract: `requireCode` accepts only non-`null` codes; null is invalid input and must be rejected.

```java
static int requireCode(String code) {
    return code.length();
}

static int process(String codeFromRequest) {
    return requireCode(codeFromRequest);
}
```

The analyzer reports `Possible null argument` in `process` and `Possible null dereference` inside `requireCode`. Should you fix caller, callee, or both? When is `Objects.requireNonNull` appropriate?

### Exercise 2 — Optional Field and Fallback Value

Requirement: if `nickname` is absent, the UI displays `"Khách"` and must not return HTTP 500.

```java
static String banner(java.util.Map<String, String> data) {
    String nickname = data.get("nickname");
    return nickname.toUpperCase();
}
```

Write a fix consistent with the business rule. Why might throwing `IllegalArgumentException` when `nickname` is missing be wrong?

### Exercise 3 — No NPE, Yet Business-Wrong

```java
static String greeting(String name) {
    return "Hello " + name;
}
```

Contract: empty/missing names must display `"Guest"`. If `name == null`, what does Java return? If a static checker reports no NPE, does the code meet the requirement?

### Exercise 4 — Parse Warning and Error Policy

Requirement: `quantity` from request must be in `[1,1000]`. Invalid data must be reported to the client as an error, never silently replaced with another value.

```java
static int parse(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException error) {
        return 1;
    }
}
```

Why might this code have no remaining unchecked-exception warnings yet still violate the contract? List the required boundary tests.

### Exercise 5 — `Optional` Does Not Automatically Solve Missing Data

```java
static java.util.Optional<String> find(String name) {
    return java.util.Optional.ofNullable(name);
}

static int length(String name) {
    return find(name).get().length();
}
```

When `name == null`, which exception occurs? If missing is allowed, what handling is right? If missing is forbidden, what error signal should callers receive?

### Exercise 6 — Authorization Differs from Injection

An application queries with:

```java
String sql = "SELECT status FROM orders WHERE id = ?";
statement.setLong(1, orderIdFromRequest);
```

The SQL injection analyzer reports nothing. Business contract: users of tenant A must not view orders of tenant B. What check must be added? Can `tenantId` from the request be trusted to satisfy this condition?

### Exercise 7 — Resource Ownership

API contract: `firstLine(BufferedReader reader)` receives a caller-created reader and **must not close** it. The analyzer reports `Resource not closed` in the method.

Should you add `try (reader)` to the method? Suggest how to review or what annotation/model needs verification.

### Exercise 8 — Out-of-Stock Under Concurrency

```java
static final class Stock {
    int quantity = 1;

    boolean reserve() {
        if (quantity <= 0) {
            return false;
        }
        quantity--;
        return true;
    }
}
```

Requirement: only one request may succeed when 1 item is in stock, even if two threads call concurrently on one instance. An arithmetic rule may report nothing. Does the code satisfy business requirements? What is the solution in one JVM versus across multiple nodes?

### Exercise 9 — False Positive Due to Lost Branch Correlation

```java
static int safe(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

The analyzer reports NPE because `value = MaybeNull` after join. Can you construct an input that fails at `length()`? Which paths were wrongly merged by the model?

### Exercise 10 — True Positive with a One-Line Change

```java
static int unsafe(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    return value.length();
}
```

Give a witness causing NPE. Should this issue be closed because the similar method in Exercise 9 is safe?

### Exercise 11 — Severity vs. Business Criticality

Two issues exist:

- Issue A: NPE that can break a rarely used internal report page.
- Issue B: missing tenant check in an invoice download endpoint allowing reading other tenants' data, though the SQL injection rule is silent.

Which issue needs priority verification/corrective action by risk? Can exact priorities be concluded without knowing the environment and real data?

### Exercise 12 — Bytecode Differs from Source

The source you view has guard `if (name == null) return "Guest";`, yet the bytecode report still flags an unguarded dereference from `Map.get`.

List version/build/artifact checks to perform before deciding the warning is a false positive. If the release still uses the old class, should you suppress it?

### Exercise 13 — Overflow Warning and Money Contract

```java
static long total(long cents, long count) {
    return cents * count;
}
```

Requirement: total amount must be non-negative, must not overflow, and must reject counts exceeding order limits.

If `Math.multiplyExact` is used to eliminate silent overflow, is the full contract satisfied? What preconditions remain?

### Exercise 14 — Annotations Do Not Change Runtime

An API has `@NonNull` on its return, yet the implementation has a path returning `null`. Because the analyzer trusts the annotation, it stays silent at the caller.

Is a “clean scan” enough to prove callers are safe? What must change so contract and implementation align?

### Exercise 15 — Distinguishing Policy Mismatch from Technical False Positive

A Javadoc rule reports missing docs on a private method. The team only requires Javadoc on public APIs, and the rule is configured to check private methods too. Is this a runtime bug, technical false positive, or policy mismatch?

If an NPE rule fires due to an infeasible path condition, which category does that belong to?

### Exercise 16 — Resources and Exceptions

```java
static String read(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.BufferedReader reader =
        java.nio.file.Files.newBufferedReader(path);
    return reader.readLine();
}
```

The method creates a resource without transferring ownership externally, yet does not close it. Can a resource leak warning be a true positive? Fix per contract, including when `readLine` throws `IOException`.

### Exercise 17 — Tracing a Taint Warning

A warning flows from `HttpServletRequest.getParameter("name")` through helper `makeQuery` to `Statement.executeQuery(sql)`. A developer says “we validated input to at most 40 characters”.

Does a “max 40 characters” contract solve SQL injection? What defense is more appropriate, and what business conditions still need confirmation?

### Exercise 18 — Triager Lacks Enough Data

The analyzer records `unknown external call` on the path to the sink. A single test in staging fails to reproduce the bug. Should it be marked `false positive`? State the proper classification and next step.

## 19. Suggested Answers

- **Exercise 1:** Align the precondition. The boundary caller should validate/perform contract adaptation before calling; the callee can use `Objects.requireNonNull` to fail fast and document rejection of null. If the contract demands a specific domain exception, use the appropriate type. Do not assume one caller is solely responsible when other callers exist.
- **Exercise 2:** You can choose `String name = data.get("nickname"); return (name == null || name.isBlank() ? "Khách" : name).toUpperCase();` if uppercase policy matches. Or apply fallback after `toUpperCase` if the contract wants a different casing; avoid throwing when missing is a valid state. Also handle `data==null` per precondition.
- **Exercise 3:** With `name==null`, Java returns `"Hello null"` via string concatenation rather than throwing NPE. It fails the `"Guest"` business rule; a silent null-dereference scanner does not prove business-contract compliance.
- **Exercise 4:** Returning `1` for `"abc"` silently turns an invalid request into a valid quantity. Checks for 0, negative, and >1000 are also missing. Test `null`, `"abc"`, `"0"`, `"-1"`, `"1"`, `"1000"`, `"1001"`, and values exceeding `int` limits. Choose exception/error response per contract.
- **Exercise 5:** `Optional.get()` on `empty` throws `NoSuchElementException`. If missing is permitted, use `orElse`/`map`/result type; if forbidden, use `orElseThrow` with the contract-specified exception. `Optional` does not choose policy automatically.
- **Exercise 6:** Constrain the query or add an authorization step using the authenticated tenant, never trusting a client-supplied tenant ID in the request. `PreparedStatement` prevents SQL values from becoming syntax, but does not check record viewing permissions.
- **Exercise 7:** Do not add `try (reader)` if the callee does not own the reader. The caller owns closing; verify whether the rule models borrowed resources/ownership, document the contract, and address the warning via model or narrow suppression once proved valid.
- **Exercise 8:** Not guaranteed under concurrency. Within one instance/JVM, synchronize the check-and-decrement; across multiple nodes, use transactional updates/locking or an appropriate distributed mechanism. Never infer atomicity from “no arithmetic warnings”.
- **Exercise 9:** No boolean input causes NPE at `length()`. The read executes only when `enabled=true`, in which case `"ok"` was assigned; the join model lost the relation between `enabled` and `value`.
- **Exercise 10:** `enabled=false` leaves `value==null` at dereference. This is a real bug; do not cite similar code that happened to guard before reading.
- **Exercise 11:** Missing tenant isolation typically carries severe security/data impact and warrants priority verification, though final ordering requires checking reachability, actual data, privileges, and SLAs. Do not apply SQL injection severity to a separate authorization bug.
- **Exercise 12:** Check source commit, bytecode input path, build timestamp/ID, `javap`, JDK, dependencies, and release JAR/hash. If the release still ships the buggy old class, the warning may be a true positive for that release; do not suppress just because newer source is fixed.
- **Exercise 13:** `Math.multiplyExact` avoids silent overflow by throwing `ArithmeticException`, yet `cents>=0`, `count` bounds, currency/units, limits, and error policy still need checking. Confirm boundary-appropriate exceptions.
- **Exercise 14:** No. Annotations are assumptions for the analyzer; they do not force runtime implementations to be non-null. Fix the code/return contract or annotation and test paths that can return null.
- **Exercise 15:** Javadoc issue matches the configured rule yet mismatches team policy → policy mismatch, not necessarily technical false positive. NPE from an infeasible path condition on the right binary → technical false positive.
- **Exercise 16:** Grounded true positive resource leak because the callee creates the reader without closing it; use `try (BufferedReader reader = Files.newBufferedReader(path)) { return reader.readLine(); }` to close on both normal and exceptional exits.
- **Exercise 17:** Length limits do not protect SQL syntax; use `PreparedStatement` with value binding. Also verify access permissions, `name` field contract, missing cases, DB type, and business rules.
- **Exercise 18:** Mark `unknown/inconclusive`. Verify library, call graph, summary, classpath, path conditions, and further test suspicious paths; do not call it FP merely because staging did not reproduce it.

## 20. How to Record a Complete Triage Entry

Illustrative filled template:

```text
Issue: POSSIBLE_NULL_DEREFERENCE
Location: GreetingService.displayNameLength
Finding source: Map.get("displayName")
Sink: String.length()

API contract:
  displayName is optional; missing value must display fallback "Khách"

Business requirement:
  Missing displayName must not cause HTTP 500

Feasibility:
  Empty map -> Map.get returns null -> length() throws NPE

Classification:
  True positive under current API and business contract

Proposed fix:
  Return fallback name on missing/blank; keep boundary null policy explicit

Regression evidence:
  test missing, null, blank, valid name; rerun analyzer on current artifact

Reviewer note:
  Do not replace missing name with length 0 without business approval
```

This is an **illustrative template**, not an actual repository output. A good record explicitly states **why the issue violates the contract**, rather than merely copying the scanner's message.

## 21. Summary

- **Static analysis warnings are technical leads, not business specifications.** To conclude, cross-check against Java semantics, API contracts, and product requirements.
- **API contracts** include preconditions, postconditions, exceptions, side effects, resource ownership, access permissions, and concurrency rules depending on the API.
- **For the same nullability warning**, handling “required”, “optional with fallback”, and “returning Optional state” can differ completely.
- **Caller vs. callee responsibility** depends on the boundary contract. Fixing by returning a default value or throwing the wrong exception may clear warnings yet introduce business bugs.
- **Absence of NPE or SQL injection warnings does not prove business correctness.** For instance, a parameterized query may still lack tenant checks.
- **Resource ownership and concurrency** require dedicated properties: closing a resource in a callee can break caller-owned contracts; sequential stock guards do not automatically guarantee atomicity.
- **Technical false positive**, **policy mismatch**, **accepted risk**, **unknown**, and **real bug** are distinct states. Never use suppressions or reduced warning counts as substitutes for behavioral verification.
- **Traces must be verified:** source, sink, caller/callee, path conditions, heap aliases, libraries, and scanned artifacts.
- **Regression tests should verify contract requirements** across valid inputs, missing data, boundaries, and exceptional paths; finite tests complement static analysis rather than replacing it entirely.
- **In IDE/build/CI**, record rule/version, commit/artifact, TP/FP/unknown verdict, fix decision, tests, and remaining limitations so reviews are reproducible.

**Key terms:** API contract, precondition, postcondition, invariant, exceptional behavior, nullability, ownership, business rule, acceptance criteria, authorization, tenant isolation, taint source, sink, call chain, path condition, false positive, true positive, policy mismatch, accepted risk, incomplete analysis, regression test, source–bytecode provenance.

**Reference direction:** *Java Language Specification* on conditionals, exceptions, arithmetic, arrays, and expression evaluation; API/Javadoc documentation of libraries and frameworks in use; secure coding principles on authorization, SQL parameterization, and resource ownership. Rule names, traces, and business contracts in this lesson are **teaching examples**, not claims that any specific static analysis product produced those exact outputs.
