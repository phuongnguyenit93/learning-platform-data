# Naming by Meaning, Unit, and Scope of Use

## 1. Why Is Naming Part of Code Quality?

In an evolving system, developers spend a great deal of time reading, cross-checking, and modifying existing code. A variable named `t`, a method named `process()`, or a flag named `flag` may be completely valid syntactically, yet force readers to trace backward across many statements to guess the intent. Conversely, names like `paymentTimeout`, `remainingInventory`, or `hasUnpaidInvoices` convey part of the contract right at the point of use.

In the `CODE_QUALITY_FUNDAMENTALS` module, we study **the properties that determine whether source code is reliable, easy to understand, and easy to change**. In the **Readability** chapter, this lesson focuses on a skill that strongly impacts all three properties: **naming based on domain meaning, units of measurement, and scope of use**.

Good names cannot replace a correct algorithm, appropriate data types, or testing. However, imprecise names can lead to real bugs: treating milliseconds as seconds, assuming a tax-inclusive amount is tax-exclusive, using a total user count when only active users should be counted, or calling a method with side effects while thinking it only queries data.

After this lesson, learners can:

- Choose names that express **concepts, conditions, actions, and outcomes**, rather than merely reflecting data types or implementation details.
- Express **units, points in time, ratios, currencies, and boundary conventions** to reduce confusion.
- Adjust the specificity of names according to **lifetime scope, number of call sites, and public visibility of the contract**.
- Apply consistent Java naming conventions, identify misleading names, and improve existing code without accidentally breaking APIs.
- Verify understandability using examples, tests, and review questions rather than relying only on whether a name "sounds good".

## 2. What Questions Should a Useful Name Answer?

When seeing an identifier, readers generally need to know at least three things:

1. **Meaning:** what concept does this value represent; what behavior does the method perform; what does the result signify?
2. **Unit or convention:** what is being counted, is time in seconds or milliseconds, is money in whole currency units or minor units, is a ratio in `0..1` or `0..100`?
3. **Scope:** is the name interpreted within a three-line loop, across an entire method, across multiple classes, or as a public contract used by multiple systems?

For example, `count` may be acceptable in a very short snippet that already clearly states what is counted. However, in a billing class, `count` might be the number of packages, buyers, payment attempts, or rental days. In that context, `itemCount`, `paymentAttemptCount`, or `rentalDayCount` significantly reduces the chance of misinterpretation.

| Name | Issue when reading | Clearer name in a defined context |
| --- | --- | --- |
| `data` | Unclear what data it is and which step processed it | `validatedOrder`, `rawWebhookPayload` |
| `list` | Unclear which collection the elements belong to | `pendingInvoices`, `availableSeats` |
| `status` | Unclear which object's status it represents | `paymentStatus`, `shipmentStatus` |
| `time` | Unclear whether it is a timestamp or duration, or in what unit | `createdAt`, `requestTimeout` |
| `amount` | Unclear whether it is money or quantity, or whether tax is included | `refundAmount`, `netAmount` |
| `check()` | Unclear whether it evaluates a condition or mutates state | `isEligibleForRefund()`, `validateOrder()` |
| `result` | Unclear whether the outcome is completed, accepted, or failed | `reservationOutcome`, `validationErrors` |

The "clearer" names in the table are **context-specific examples**, not mechanical renaming rules. For example, `validatedOrder` is only accurate after the object has actually passed validation; giving it that name beforehand creates a false guarantee.

## 3. Naming by Meaning: Use the Language of the Problem Domain

### 3.1. Name Domain Concepts Accurately

Names should align with what users and the system actually care about. In a booking system, `reservation`, `seat`, and `holdExpiresAt` express the domain better than `record`, `item`, and `date`. In a payment system, `authorizedAmount`, `capturedAmount`, and `refundedAmount` must be distinguished; all three may be `BigDecimal`, yet their meanings are different.

```java
// Reader must deduce meaning from the arithmetic.
int a = orders.size();
int b = canceled.size();
int c = a - b;

// Reader clearly sees what is counted (assuming canceled is a subset of orders).
int totalOrderCount = orders.size();
int canceledOrderCount = canceledOrders.size();
int remainingOrderCount = totalOrderCount - canceledOrderCount;
```

Be sure to read the real rule carefully: if an order can belong to multiple sets or `canceledOrders` contains orders outside the initial list, the subtraction above is not guaranteed to be valid. **Names express assumptions; data structures and tests must protect those assumptions.**

### 3.2. Method Names Are a Promise About Behavior

A good method name tells the caller whether it **queries**, **computes**, **validates**, or **mutates state**. Compare:

```java
OrderResult process(Order order);
```

with distinct behaviors:

```java
ValidationResult validateOrder(Order order);
PriceQuote calculateOrderTotal(Order order);
ReservationResult reserveInventory(Order order);
PaymentResult capturePayment(PaymentRequest request);
```

These methods do not necessarily have to be split if a single business operation is genuinely all that is needed. The point is **not using an overly generic verb when callers need to distinguish specific effects**.

Names like `findCustomerById` usually imply a query; `deleteCustomer` implies a state change. Still, a name alone cannot guarantee a query has no side effects: contracts, architecture, transaction boundaries, and tests must still confirm it.

### 3.3. Boolean Names Describe a Proposition That Reads Like a Question

Prefixes such as `is`, `has`, `can`, and `should` often make a flag's purpose easier to understand:

```java
boolean isActive;
boolean hasOutstandingBalance;
boolean canCancelReservation;
boolean shouldRetryRequest;
```

An expression like `if (canCancelReservation)` reads close to natural language. Avoid overly generic names or nested negations:

```java
// Hard to read: what does if (!notAllowed) mean?
boolean notAllowed = !hasPermission;
if (!notAllowed) {
    // ...
}

// Easier to read:
boolean canEditInvoice = hasPermission;
if (canEditInvoice) {
    // ...
}
```

Do not turn a three-way domain status (`APPROVED`, `REJECTED`, `PENDING`) into a boolean just to have a shorter name. `isApproved` cannot represent the pending state; use an enum or a typed result to preserve full meaning.

### 3.4. Names Must Distinguish Raw, Validated, and Processed Values

At system boundaries, the difference between `rawInput`, `parsedRequest`, `validatedCommand`, and `persistedOrder` often relates directly to reliability. These names are useful when the corresponding transformation steps genuinely exist:

```java
String rawEmailAddress = request.email();
String normalizedEmailAddress = normalizeEmail(rawEmailAddress);
```

However, `normalizedEmailAddress` is not synonymous with `verifiedEmailAddress`: normalizing format does not prove the user owns the email address. Renaming must reflect **guarantees that have been enforced**, not upgrade meaning through words alone.

## 4. Naming by Unit: Avoiding Bugs That Look Plausible but Calculate Wrong

### 4.1. Time: Instants, Durations, and Units

One of the most common naming bugs is storing time as an integer without specifying the unit:

```java
long timeout = 5000;
long started = System.currentTimeMillis();
```

Does `timeout` mean 5,000 seconds or 5,000 milliseconds? Is `started` a start timestamp in epoch milliseconds or a monotonic clock tick count? Without a clear contract, someone else can easily introduce a bug when passing values between APIs.

If primitive numeric types are still required at a boundary, include the unit in the name:

```java
long requestTimeoutMillis = 5_000;
long requestStartedAtEpochMillis = System.currentTimeMillis();
```

In Java domain layers, stronger semantic types can be used:

```java
import java.time.Duration;
import java.time.Instant;

Duration requestTimeout = Duration.ofSeconds(5);
Instant requestStartedAt = Instant.now();
```

`Duration` represents a **span of time**, while `Instant` represents an **absolute point in time**. The name `requestTimeoutMillis` is unnecessary when the variable already has type `Duration`, because the data type carries the unit meaning; `requestTimeout` is clear enough. Conversely, `requestStartedAt` is better than `requestTime` because `At` indicates a point in time.

For measuring **execution elapsed time**, use a monotonic time source such as `System.nanoTime()` to compute differences; the system wall clock (`System.currentTimeMillis()` or `Instant.now()`) can be adjusted. Do not use tick counts from `nanoTime()` as a calendar timestamp to persist or exchange across processes.

| Meaning | Suggested name | Appropriate type or convention |
| --- | --- | --- |
| Record creation timestamp | `createdAt` | `Instant` (typically stored in UTC) |
| Birth date without time of day | `birthDate` | `LocalDate` |
| Maximum interval to connect | `connectionTimeout` | `Duration` |
| Milliseconds at an API accepting only `long` | `connectionTimeoutMillis` | `long`, unit explicitly stated |
| Tick value for measuring elapsed duration | `startedAtNanos` | `long` from `System.nanoTime()` |
| Expiration date on a local calendar | `expiryDate` | `LocalDate`, time zone must be defined when converting to an instant |

### 4.2. Currency: Amounts, Minor Units, Pre-/Post-Tax Prices

The line `long amount = 1500;` does not tell you whether that is 1,500 VND, 1,500 USD, or 1,500 cents. For money, make **currency, representation unit, and business semantics** explicit:

```java
long refundAmountCents = 1_500; // 15.00 USD if the system uses USD cents.
```

If the system supports multiple currencies, appending `Cents` alone is not enough because each currency has different minor-unit rules. You can use a `Money` type containing both `amount` and `currency`, or a standardized model fitting the domain. When using `BigDecimal`, specify **currency, scale, and rounding**, and avoid decimal monetary arithmetic with `double` when decimal precision is required.

Names like `subtotalBeforeTax`, `taxAmount`, `totalAfterTax`, and `capturedAmount` help readers recognize calculations that are not interchangeable. Avoid naming two variables `price1` and `price2` when one is pre-discount and the other is post-discount.

### 4.3. Ratios, Percentages, and Other Units

```java
double discountRate = 0.15;   // Convention: ratio in [0, 1].
double discountPercent = 15;  // Convention: percentage in [0, 100].
```

Two values differing by a factor of 100 can represent the same 15% discount. `discount` alone does not express this convention. Similarly, `speedKph`, `distanceMeters`, `fileSizeBytes`, `temperatureCelsius`, and `weightGrams` are useful when an API forces primitive numeric types. For complex conversions, using unit types or validated value objects is safer than relying solely on names.

**Consistency matters:** never let a method accept `timeoutSeconds` while the calling layer passes `timeoutMillis` simply because both are `long`. At boundaries that require integers, unit conversion tests and boundary conditions must accompany the contract.

## 5. Naming by Scope: The More People See It, the Clearer It Must Be

An identifier in a three-line loop has **very close context**. A public method in a library may be called from hundreds of places, so its name needs to be more self-contained.

| Scope | Reading characteristics | How to choose names |
| --- | --- | --- |
| Local variable living a few lines | Context is right next to it | Can be short, but must still distinguish concepts |
| Variable in a long method | Reader must hold information in mind longer | Prefer names with clear subject, state, and unit |
| Class field | Used by multiple methods | State the durable role of the data accurately |
| Method parameter | Reader must understand the contract and values callers pass | Avoid `x`, `arg`, `n` when they represent distinct rules |
| Public API / interface / event | Has many callers and different versions | Choose stable terminology not overly tied to implementation |
| Class or module | Guides large-scale responsibilities | Name reflects domain area and responsibility boundaries |

### 5.1. Short Names Are Not Always Wrong

```java
for (int i = 0; i < values.size(); i++) {
    // i is an index in a very short loop.
    sum += values.get(i);
}
```

Here `i` may be clear enough. But if the same method has multiple nested indices, or variables are used far from initialization, `itemIndex`, `rowIndex`, and `columnIndex` can reduce confusion.

For simple lambda transformations, `invoice -> invoice.isOverdue()` is usually clearer than `x -> x.isOverdue()`. However, repeating parts already established by context can make names needlessly verbose: inside `InvoiceRepository`, `findInvoiceByInvoiceId` can sometimes be shortened to `findById` when the contract and parameter type already identify the subject.

### 5.2. Avoid Shadowing Variables and Reusing a Name for Multiple Meanings

```java
private Duration timeout;

public void configure(Duration timeout) {
    this.timeout = timeout;
}
```

Having a parameter share a name with a field in Java can be acceptable because `this.timeout` distinguishes them clearly. However, declaring another local `timeout` variable with a different unit or meaning inside the method easily causes confusion. Never reuse the same name for three data stages that obey different rules.

### 5.3. Public Names Are Part of Compatibility Commitments

Renaming `calculateTotal()` to `computeTotal()` in internal code may be a simple refactor. But if it is a public library method already used externally, renaming it can break **source or binary compatibility**. For HTTP APIs, JSON field names or query parameters are also contracts; renaming them can prevent existing clients from reading data even if the internal implementation improved.

When an old name is misleading yet widely used, consider adding a new API with the accurate name, keeping a compatibility adapter, marking the old API deprecated, measuring usage, and establishing a migration timeline. Do not unilaterally break contracts just because a new name sounds better.

## 6. Java Naming Conventions and Project Consistency

Java has widely adopted conventions that help readers recognize identifier kinds before checking declarations:

| Element | Common convention | Example |
| --- | --- | --- |
| Class / record / interface / enum | `UpperCamelCase` | `InvoiceService`, `PaymentOutcome`, `CustomerId` |
| Method and variable | `lowerCamelCase` | `calculateNetAmount`, `retryCount` |
| Immutable constant with constant semantics | `UPPER_SNAKE_CASE` | `MAX_RETRY_ATTEMPTS`, `DEFAULT_TIMEOUT` |
| Package | Lowercase, domain-meaningful names | `com.example.billing.invoice` |
| Boolean name | Readable proposition | `isExpired`, `hasPermission`, `canRetry` |
| Collection name | Suggests multiple elements | `pendingOrders`, `customerIds` |
| Action name | Verb and object | `issueRefund`, `loadInvoice`, `validateRequest` |
| Error type name | States the specific failure condition | `InsufficientBalanceException`, `InvalidOrderException` |

An integer constant like `MAX_RETRY_ATTEMPTS = 3` needs to clarify **total attempts or retries after the initial attempt**. If it means additional retries, `MAX_ADDITIONAL_RETRIES` may be more accurate. Renaming without checking how the loop counts can leave an off-by-one boundary bug intact.

Conventions **do not replace domain vocabulary**. If the whole system uses `customer`, a new class named `ClientManager` can mislead readers into thinking `client` is a different entity. Create and maintain a shared glossary (*ubiquitous language*) for easily conflated concepts such as `order`/`reservation`, `payment`/`settlement`, `active`/`enabled`, and `amount`/`balance`.

Avoid uncommon abbreviations like `cstmr`, `pmtSt`, `flg`; abbreviations that are established terms understood by all team members (such as `HTTP`, `URL`, `ID`) can be acceptable per project conventions. Consistency with the codebase and Java ecosystem usually matters more than personal abbreviation preferences.

## 7. Java Example: From `check(long, long)` to a Clear Time Contract

Suppose an ordering system lets customers pick up orders within a window starting from when staff mark **the order ready**. Business rule: **at the exact expiration time, the pickup window is considered closed**.

### 7.1. Hard-to-Read and Unit-Confusing Implementation

```java
public boolean check(long t, long n) {
    return System.currentTimeMillis() - t >= n;
}
```

The code above does not make clear what timestamp `t` represents, whether `n` is in seconds or milliseconds, or whether `check` returning `true` means expired or still valid. It also reads the system clock directly, making exact-boundary tests harder to write. Maintainers can easily pass `n = 15` intending 15 minutes while the comparison actually uses milliseconds.

### 7.2. Designing with Concepts and Data Types

The following example uses Java 17+, declared as a class in `PickupWindowPolicy.java`:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PickupWindowPolicy {
    private PickupWindowPolicy() {}

    /**
     * Returns true when the pickup window has closed.
     * At the exact deadline, the window is considered closed.
     */
    public static boolean isPickupWindowClosed(
            Instant orderReadyAt,
            Instant evaluatedAt,
            Duration pickupWindow) {

        Objects.requireNonNull(orderReadyAt, "orderReadyAt");
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");
        Objects.requireNonNull(pickupWindow, "pickupWindow");
        if (pickupWindow.isNegative() || pickupWindow.isZero()) {
            throw new IllegalArgumentException("pickupWindow must be greater than 0");
        }

        Instant pickupDeadline = orderReadyAt.plus(pickupWindow);
        return !evaluatedAt.isBefore(pickupDeadline);
    }
}
```

Each name plays a distinct role:

| Name | What it explains |
| --- | --- |
| `PickupWindowPolicy` | This is a business rule about pickup deadlines, not a generic time utility |
| `isPickupWindowClosed` | Boolean result answers a specific question with clear polarity |
| `orderReadyAt` | Start instant is when the order is ready, not order creation or payment time |
| `evaluatedAt` | Instant being evaluated, supplied by the caller for testability |
| `pickupWindow` | Time interval represented with `Duration`, avoiding seconds vs. milliseconds confusion |
| `pickupDeadline` | End instant computed from ready time and allowed window |

This is a **pure rule** model: it does not call a database, read the current clock, or produce side effects. In outer layers, callers can pass `clock.instant()` or an `Instant` recorded from a request. If the domain involves store opening hours or local time zones, corresponding rules must be added; `Duration` alone cannot represent every kind of schedule.

### 7.3. Boundary Testing with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class PickupWindowPolicyTest {
    private final Instant orderReadyAt =
            Instant.parse("2026-11-16T08:00:00Z");
    private final Duration pickupWindow = Duration.ofMinutes(15);

    @Test
    void staysOpenJustBeforeDeadline() {
        Instant evaluatedAt = Instant.parse("2026-11-16T08:14:59Z");

        assertFalse(PickupWindowPolicy.isPickupWindowClosed(
                orderReadyAt, evaluatedAt, pickupWindow));
    }

    @Test
    void closesAtExactDeadline() {
        Instant evaluatedAt = Instant.parse("2026-11-16T08:15:00Z");

        assertTrue(PickupWindowPolicy.isPickupWindowClosed(
                orderReadyAt, evaluatedAt, pickupWindow));
    }

    @Test
    void rejectsNonPositivePickupWindow() {
        assertThrows(IllegalArgumentException.class, () ->
                PickupWindowPolicy.isPickupWindowClosed(
                        orderReadyAt, orderReadyAt, Duration.ZERO));
    }
}
```

Each test name communicates **boundary behavior**: `staysOpenJustBeforeDeadline`, `closesAtExactDeadline`, `rejectsNonPositivePickupWindow`. They help maintainers understand conventions that looking only at `isPickupWindowClosed` might not immediately reveal. Fixed timestamps make tests repeatable regardless of when they run.

This example illustrates naming and rule protection. A real system also needs to handle extreme values of `Instant` and `Duration`, state changes under concurrent bookings, and consistency with how timestamps are stored in the database if those risks exist.

## 8. Names of Data, Outcomes, and Exceptions Must Reflect True State

### 8.1. Distinguish Source Data from Verified Data

An ingestion pipeline may pass through steps: receive payload → parse → validate → persist. If every step names the variable `request`, readers can hardly tell which trust boundaries have been crossed.

```java
String rawCustomerId = httpRequest.customerId();
CustomerId parsedCustomerId = CustomerId.parse(rawCustomerId);
Customer customer = customerRepository.findById(parsedCustomerId);
```

Using `parsedCustomerId` distinguishes data converted into a domain object from the raw string. However, if `CustomerId.parse()` only checks syntax, that **does not prove** the customer exists or that the caller is authorized. A name like `authorizedCustomer` must only be used after an appropriate authorization mechanism has run.

### 8.2. Outcome Names Distinguish Important Possibilities

A `processPayment()` method returning `boolean` forces callers to remember what `true`/`false` mean. Yet a payment operation can have at least these states: captured, declined, or **outcome unknown due to timeout**. Equating a timeout with a confirmed failure can cause the system to retry and double-charge.

```java
enum PaymentOutcome {
    CAPTURED,
    DECLINED,
    PENDING_RECONCILIATION
}
```

These names make domain distinctions visible in signatures and handling branches. `PENDING_RECONCILIATION` is only valuable if the system actually has a state-persistence and reconciliation path; an enum by itself does not guarantee a recovery workflow.

### 8.3. Exceptions Should State the Failure Condition Clearly

Names like `BusinessException`, `ProcessingException`, or `RuntimeException` can be too generic when callers need to distinguish errors to decide whether to return a response or retry. Types such as `InsufficientInventoryException` or `InvalidReservationException` help readers understand the root cause.

Do not create dozens of exception classes just for longer names. If an API already has a clear domain result type, it can be used for normal outcomes; reserve exceptions for cases where the main flow cannot proceed. What matters is **categorizing failures to match the decisions callers need to make**.

## 9. Naming Patterns That Create Quality Debt

| Naming pattern | Problem | How to improve |
| --- | --- | --- |
| `a`, `b`, `x`, `tmp` in wide scope | No information to distinguish roles | Base on actual role: `previousBalance`, `parsedAmount` |
| `data`, `info`, `obj`, `list` | Repeats the type or is overly broad | Name the actual subject and state: `pendingPayments`, `invoiceLines` |
| `doWork`, `handle`, `process` | Does not specify work type or side effects | `validateInvoice`, `dispatchNotification` when context needs distinction |
| `isNotDisabled`, `notAllowed` | Double negation makes conditions hard to read | Choose positive phrasing `isEnabled`, `canProceed` if accurate |
| `total1`, `total2` | Does not distinguish before/after which step | `subtotalBeforeTax`, `totalAfterDiscount` |
| `date` or `timestamp` for `long` | Missing reference epoch and unit | `createdAtEpochMillis` or `Instant createdAt` |
| `discount` used when value is a percentage | Ambiguous value range | `discountRate` for `0..1`, `discountPercent` for `0..100` |
| `newUser`, `oldUser` | Meaning shifts with time or version | `userBeforeUpdate`, `userAfterUpdate` if that is intended |
| `customerStringValue` | Redundant type repetition and verbose | `customerId` with type `CustomerId` or `String` with clear contract |
| `IUserService`, `UserServiceImpl` | Tends to reflect technical structure only | Prefer names by actual role when multiple implementations exist: `RemoteUserDirectory`, `CachedUserDirectory` |

These are **signals to ask questions**, not an absolute ban list. `handle()` can be clear enough in a dedicated interface like `EventHandler`, `value` can be clear in a short conversion helper, and `oldValue`/`newValue` can be right in a change-notification callback. Evaluate by asking whether a reader can reason accurately without tracing excessive details.

### Do Not Use Names to Hide Poor Design

Renaming `data` to `customerProfileDataTransferObject` makes the name longer without clarifying responsibility if the object still bundles customer, invoice, inventory, and reporting data together. When boundaries are missing, separate data or logic before picking new names. Likewise, a boolean `wasSuccessfullyProcessed` does not solve a system's failure to distinguish errors from indeterminate results.

## 10. When Should You Rename and How to Rename Safely?

Renaming can be a helpful refactor because it clarifies meaning without changing behavior. Still, the scope of edits and compatibility impact must be controlled.

1. **Establish the truth first:** what does the variable represent, in what unit, before/after which step, and what are the true/false conditions? Read the code and related tests; avoid inferring from the current misleading name.
2. **Choose a name that expresses the contract:** prefer terminology consistent with the business domain, concise enough for its scope.
3. **Find all usages:** IDE rename refactoring updates Java references, but may miss SQL, JSON, YAML, reflection, scripts, and external consumers.
4. **Distinguish internal names from public contracts:** renaming a local variable is generally safer than renaming a public method, database column, or JSON field.
5. **Preserve behavior during refactoring:** have tests covering key outcomes and edge cases; when an API change is needed, use adapters or a versioned rollout.
6. **Review for consistency:** new names must match data types, units, logs, documentation, related methods, and synonymous fields.
7. **Verify after renaming:** run relevant tests, inspect the diff and compatibility risks; for APIs or schemas, verify real consumers.

For example, if a public method `getTimeout()` returns a `long` in milliseconds, renaming it to `getTimeoutSeconds()` does **not** make it return seconds. A proper rename must accompany behavior decisions: keeping `getTimeoutMillis()` for legacy callers and adding `getTimeout()` returning `Duration` is one transition path, though compatibility policy is still needed since the new name and return type form a different API.

## 11. Naming Review Checklist

When reviewing a piece of Java code, use these concrete questions:

- **Meaning:** looking only at the signature and a few surrounding lines, can a reader tell what this value, condition, or action represents?
- **Subject:** whose `status` is it; what elements does `count` count; which monetary amount is `amount`?
- **Units:** should any numeric value carry `Millis`, `Seconds`, `Bytes`, `Meters`, `Cents`, `Percent`, or be replaced with a stronger data type?
- **Timestamps:** do names distinguish `createdAt`, `expiresAt`, `duration`, `elapsedTime`, and calendar dates?
- **Booleans:** does an `if (...)` expression read as a clear positive proposition; are there double negations or lost third states?
- **Side effects:** could a method name mislead callers into thinking a write operation is a pure query?
- **Scope:** is the name clear enough when used in another file, class, or public API; is it bloated by repeating obvious context?
- **Data state:** does the name accurately reflect whether data has been validated, authenticated, authorized, or persisted?
- **Consistency:** do identical concepts share the same terminology across code, tests, APIs, and documentation?
- **Compatibility:** does this rename affect callers, schemas, messages, JSON, reflection, or operational tooling?

A good review does not merely criticize "not a great name"; it states **what is ambiguous**, **the possible consequence**, and **a more accurate name**. For instance: "`delay` could be mistaken for seconds; the API takes milliseconds, so use `retryDelayMillis` or switch the type to `Duration`" is actionable feedback.

## 12. Practice Exercises

**Exercise 1 — Identifying unit mismatches.** An API sends a timeout as `timeout = 30`; the server stores it in a `long` and passes it to `Thread.sleep(timeout)`. The API author intended 30 seconds. Point out the discrepancy, propose a parameter name at the boundary, a data type for the domain layer, and a test that detects conversion errors.

**Exercise 2 — Choosing names by state.** A payment flow handles these values: the amount the customer intends to pay, the amount confirmed captured by the payment gateway, and the amount refunded. Name all three variables, explain why `amount1`, `amount2`, and `amount3` should not be used, and identify which comparisons require adding a currency unit or a `Money` type.

**Exercise 3 — Boolean naming.** Given variables `ok`, `notError`, `done`, `flag`. In a ticket-booking feature, rename them to distinguish: seats remaining, booking permission, payment confirmed, and pending reconciliation. Should any of these states use an enum instead of a boolean? Why?

**Exercise 4 — Scope and compatibility.** A library has a method `long getTime()` returning epoch milliseconds and many applications call it. Design a plan to introduce a new API that clearly expresses the timestamp (`Instant` or unit-qualified name) without immediately breaking existing applications; specify the conditions and timing for retiring the old API.

**Exercise 5 — Reading tests as documentation.** Building on `PickupWindowPolicy`, write additional tests for one second past the deadline and a timestamp before the order is ready; give the tests names that describe rules instead of `test1()` or `caseA()`. Identify which business rules must be clarified before changing `>=` to `>`.

For each exercise, structure your answer around three elements: **meaning to preserve, proposed names/types, and how to verify the choice introduces no incorrect behavior**.

## 13. Key Takeaways

Quality naming is a small design decision that appears everywhere. **Names by meaning** help readers recognize concepts and behaviors; **names by unit** reduce conversion errors and value misunderstandings; **names by scope** provide enough context right where others need to use them.

Choose names that are precise, consistent with domain vocabulary, and aligned with both data types and actual behavior. Do not try to solve every problem by writing ultra-long names: when one concept has to carry too much information in its name, revisit the data model, method boundaries, and contracts. Readable code is code where the next person can understand **what it represents, what unit it uses, what guarantees can be trusted, and how to change it** without guessing.
