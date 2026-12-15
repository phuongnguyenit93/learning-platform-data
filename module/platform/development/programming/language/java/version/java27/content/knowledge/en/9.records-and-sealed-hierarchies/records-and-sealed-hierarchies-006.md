# Modeling Data and Business Outcomes with Records and Sealed Types

When designing a business API, we often need to represent two kinds of information: **the data of a value** (order ID, amount, recipient) and **the different possible outcomes** (succeeded, rejected, awaiting approval). In Java 27, `record` and `sealed` combine naturally to address these two needs.

- `record` describes a data structure with explicit components, accompanied by constructors, accessors, and value-based comparison semantics.
- `sealed interface` or `sealed class` restricts the types permitted to directly implement or extend it, making it well suited for defining a set of business outcomes.
- `switch` with type patterns or record patterns lets you handle each case and check **exhaustiveness** at compile time.

These features have been finalized since Java 16 (`record`), Java 17 (`sealed`), and Java 21 (record patterns and pattern matching for `switch`). Examples in this lesson use stable syntax supported in Java 27, without relying on preview features.

## 1. The problem: one outcome with multiple states

Suppose a money transfer system must return one of three outcomes:

| State | Data to return | Business meaning |
|---|---|---|
| Succeeded | Transaction ID, transferred amount | Transaction completed |
| Rejected | Reason code, message | Transaction is not permitted to execute |
| RequiresReview | Approval ticket ID | Transaction requires a follow-up review step |

Packing all cases into a single class with many optional fields makes it easy for the program to produce inconsistent states:

```java
// Illustrates a hard-to-control design, not the recommended approach.
record TransferResponse(
    boolean success,
    String transactionId,
    String rejectionCode,
    String approvalTicket
) {}
```

Nothing in that type prevents a value with `success = true` yet `transactionId = null`, or holding both `transactionId` and `rejectionCode` at the same time. Every call site has to remember on its own which combinations of fields are valid.

A better model distinguishes clearly: **each state is its own data type**, while the overall outcome shares a common type restricted via `sealed`.

```mermaid
classDiagram
    class TransferResult {
        <<sealed interface>>
    }
    class Succeeded {
        <<record>>
        String transactionId
        BigDecimal amount
    }
    class Rejected {
        <<record>>
        String code
        String message
    }
    class RequiresReview {
        <<record>>
        String ticketId
    }
    TransferResult <|.. Succeeded
    TransferResult <|.. Rejected
    TransferResult <|.. RequiresReview
```

In terms of data modeling, a record containing multiple components describes **a single value**; a sealed hierarchy expresses **one of several variants**. This combination is often referred to as product and sum types, even though Java does not require using those terms when programming.

## 2. Using records to model business values

A record declares *record components* in its header:

```java
import java.math.BigDecimal;

record TransferRequest(
    String sourceAccount,
    String destinationAccount,
    BigDecimal amount
) {}
```

From that declaration, the compiler provides the following main members:

- Fields corresponding to each component, with `private final` visibility.
- Accessors with the same names as the components: `sourceAccount()`, `destinationAccount()`, `amount()`.
- A canonical constructor accepting parameters in the exact order and types of the header.
- `equals()`, `hashCode()`, and `toString()` according to record rules.

Example:

```java
var first = new TransferRequest(
    "A001", "A002", new BigDecimal("250.00")
);
var second = new TransferRequest(
    "A001", "A002", new BigDecimal("250.00")
);

System.out.println(first.sourceAccount());  // A001
System.out.println(first.amount());         // 250.00
System.out.println(first.equals(second));  // true
```

Records compare based on component values rather than object identity. Pay attention to each component's `equals()` rules: for example, `BigDecimal("250.0")` and `BigDecimal("250.00")` are not equal under `equals()` because their scales differ, even though `compareTo()` considers them numerically equal.

### Enforcing invariants with a compact canonical constructor

A record does not have to accept every value passed to it. You can declare a **compact canonical constructor** to validate invariants and normalize data before components are assigned to fields:

```java
import java.math.BigDecimal;
import java.util.Objects;

record TransferRequest(
    String sourceAccount,
    String destinationAccount,
    BigDecimal amount
) {
    TransferRequest {
        Objects.requireNonNull(sourceAccount, "sourceAccount");
        Objects.requireNonNull(destinationAccount, "destinationAccount");
        Objects.requireNonNull(amount, "amount");

        sourceAccount = sourceAccount.strip();
        destinationAccount = destinationAccount.strip();

        if (sourceAccount.isEmpty() || destinationAccount.isEmpty()) {
            throw new IllegalArgumentException("Account ID must have a value");
        }
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }
    }
}
```

In a compact constructor, parameters can be normalized and are automatically assigned to the component fields when the constructor completes normally. Do not manually assign `this.sourceAccount = ...` inside a compact constructor. If you need manual control over field assignment, declare a normal canonical constructor and follow all record initialization rules.

Distinguish **structural invariants** from **business conditions**. A blank account ID or negative amount can be rejected immediately when creating the request. By contrast, a locked account, a transaction needing approval, or exceeding a limit are outcomes of business processing; they are better represented as outcome variants.

### Records are only shallowly immutable

Record component fields are `final`, yet that **does not automatically make referenced objects immutable**.

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeBatch(List<String> ids) {}

var source = new ArrayList<String>();
source.add("T001");

var batch = new UnsafeBatch(source);
source.add("T002");

// The contents of batch.ids() have also changed.
System.out.println(batch.ids()); // [T001, T002]
```

If you want the record to hold an unmodifiable list snapshot, make a defensive copy:

```java
record Batch(List<String> ids) {
    Batch {
        ids = List.copyOf(ids);
    }
}
```

`List.copyOf` creates a list that cannot be modified via its API and rejects `null` elements inside the list. This is still shallow immutability: if elements are mutable objects, each element's state can still change. For array components or other mutable objects, both inputs and accessor return values must be protected if true immutability is required.

## 3. Sealed restricts outcome variants

A `sealed interface` permits only predetermined types to directly implement it:

```java
sealed interface TransferResult
        permits Succeeded, Rejected, RequiresReview {}

record Succeeded(String transactionId, BigDecimal amount)
        implements TransferResult {}

record Rejected(String code, String message)
        implements TransferResult {}

record RequiresReview(String ticketId)
        implements TransferResult {}
```

Here, `TransferResult` has exactly three permitted direct implementations. Another class cannot arbitrarily write `implements TransferResult` unless listed in `permits`.

Direct implementations of a sealed type must explicitly decide their further extensibility:

| Subtype form | Meaning |
|---|---|
| `final` | Disallows further inheritance; records are implicitly `final` |
| `sealed` | Continues restricting direct subtypes beneath it |
| `non-sealed` | Reopens inheritance along that branch |

For simple outcome variants, records are a convenient choice because they are implicitly `final` and have an explicit data structure.

**Declaration location constraint:** permitted direct subtypes must belong to the same *named module* as the sealed type. If the code belongs to the unnamed module (no module declaration), they must belong to the same package. Java can infer the permitted subtype list in certain cases when subtypes are in the same compilation unit, though explicitly writing `permits` often helps readers immediately see the set of business variants.

A record cannot `extends` a business class because records already extend `java.lang.Record`; however, a record can `implements` one or more interfaces, including sealed interfaces.

## 4. Complete example: money transfer outcomes

Place all the following code in a file named `TransferDemo.java`. The types are nested in one class so the example can compile and run as a standalone program.

```java
import java.math.BigDecimal;
import java.util.Objects;

public class TransferDemo {

    record TransferRequest(
        String sourceAccount,
        String destinationAccount,
        BigDecimal amount
    ) {
        TransferRequest {
            Objects.requireNonNull(sourceAccount, "sourceAccount");
            Objects.requireNonNull(destinationAccount, "destinationAccount");
            Objects.requireNonNull(amount, "amount");

            sourceAccount = sourceAccount.strip();
            destinationAccount = destinationAccount.strip();

            if (sourceAccount.isEmpty() || destinationAccount.isEmpty()) {
                throw new IllegalArgumentException("Account ID must not be blank");
            }
            if (amount.signum() <= 0) {
                throw new IllegalArgumentException("Amount must be greater than 0");
            }
        }
    }

    sealed interface TransferResult
            permits Succeeded, Rejected, RequiresReview {}

    record Succeeded(String transactionId, BigDecimal amount)
            implements TransferResult {
        Succeeded {
            Objects.requireNonNull(transactionId, "transactionId");
            Objects.requireNonNull(amount, "amount");
        }
    }

    record Rejected(String code, String message)
            implements TransferResult {
        Rejected {
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(message, "message");
        }
    }

    record RequiresReview(String ticketId)
            implements TransferResult {
        RequiresReview {
            Objects.requireNonNull(ticketId, "ticketId");
        }
    }

    static TransferResult execute(
        TransferRequest request,
        boolean sourceAccountActive,
        boolean requiresApproval
    ) {
        Objects.requireNonNull(request, "request");

        // These flags merely simulate business validation results.
        if (!sourceAccountActive) {
            return new Rejected(
                "ACCOUNT_INACTIVE", "Source account is not active"
            );
        }

        if (request.sourceAccount().equals(request.destinationAccount())) {
            return new Rejected(
                "SAME_ACCOUNT", "Cannot transfer to the same source account"
            );
        }

        if (requiresApproval) {
            return new RequiresReview("RV-" + request.sourceAccount());
        }

        return new Succeeded(
            "TX-" + request.sourceAccount(), request.amount()
        );
    }

    static String describe(TransferResult result) {
        Objects.requireNonNull(result, "result");

        return switch (result) {
            case Succeeded(var id, var amount) ->
                "Succeeded " + id + ", amount " + amount.toPlainString();

            case Rejected(var code, var message) ->
                "Rejected [" + code + "]: " + message;

            case RequiresReview(var ticketId) ->
                "Requires review, ticket ID " + ticketId;
        };
    }

    public static void main(String[] args) {
        var request = new TransferRequest(
            "A001", "A002", new BigDecimal("250.00")
        );

        System.out.println(describe(execute(request, true, false)));
        System.out.println(describe(execute(request, false, false)));
        System.out.println(describe(execute(request, true, true)));
    }
}
```

It can be run with JDK 27:

```shell
javac TransferDemo.java
java TransferDemo
```

Sample output:

```text
Succeeded TX-A001, amount 250.00
Rejected [ACCOUNT_INACTIVE]: Source account is not active
Requires review, ticket ID RV-A001
```

Each case returns a record carrying the exact data for that state. Handling code does not have to read unrelated fields or check a cascade of `null` values.

In a production product, account status and approval decisions must come from the business layer, database, or appropriate control system. The two `boolean` parameters in the example merely make it easy to deterministically demonstrate the three outcomes.

## 5. Pattern matching and switch handling every case

In the `describe` method, a `switch` expression returns a `String`. The branches:

```java
return switch (result) {
    case Succeeded(var id, var amount) ->
        "Succeeded: " + id + ", " + amount;

    case Rejected(var code, var message) ->
        "Rejected " + code + ": " + message;

    case RequiresReview(var ticketId) ->
        "Requires review: " + ticketId;
};
```

use **record patterns**: they both check the record variant and destructure its components directly into local variables. For example, `Succeeded(var id, var amount)` corresponds to `String id` and `BigDecimal amount`, inferred from the record header.

If you only want to distinguish variants without destructuring components, use type patterns:

```java
static String stateName(TransferResult result) {
    return switch (Objects.requireNonNull(result)) {
        case Succeeded succeeded -> "SUCCESS";
        case Rejected rejected -> "REJECTED";
        case RequiresReview review -> "REVIEW_REQUIRED";
    };
}
```

### Exhaustiveness protects business expansion

Because `TransferResult` is a sealed interface and all direct subtypes are records (implicitly final), the compiler knows the set of variants is finite. The `switch` above covers all three cases, so **no `default` branch is needed**.

Suppose we later add:

```java
record Cancelled(String reason) implements TransferResult {}
```

For this declaration to be valid, you must also add `Cancelled` to `TransferResult`'s `permits` list. When recompiling `switch` expressions that do not yet handle `Cancelled`, the compiler reports non-exhaustiveness. That reminds developers to update rendering, HTTP mapping, logging, or other handlers.

Adding a `default -> ...` branch can forfeit the warning advantage when adding a new variant. Only use `default` when there is a clear semantic reason, such as intentionally grouping remaining cases without distinguishing individual variants.

Distinguish compile-time checking from deployment compatibility: code compiled against an older subtype set can encounter a new subtype at runtime if components are deployed out of sync. In that case, a `switch` that was exhaustive under the old hierarchy may throw `MatchException`. Therefore, when changing the `permits` set in a public API, recompile and test modules or applications consuming that API.

### Null values and guards

A `switch` with type patterns does not automatically treat `null` as one of the permitted subtypes. If the selector is `null` and there is no `case null`, the `switch` expression throws `NullPointerException`.

The example uses `Objects.requireNonNull(result, "result")` to expose an API contract that rejects null. If the business domain genuinely wants to distinguish an absent value, model that case explicitly rather than relying on null.

When you need an additional condition on a branch, you can use a `when` guard:

```java
static String rejectionLabel(TransferResult result) {
    return switch (Objects.requireNonNull(result)) {
        case Rejected(var code, var message)
                when code.equals("ACCOUNT_INACTIVE") ->
            "Account is inactive";

        case Rejected(var code, var message) ->
            "Rejected: " + message;

        case Succeeded success -> "Succeeded";
        case RequiresReview review -> "Requires review";
    };
}
```

The guarded branch matches only when the `when` condition is true. The unguarded `Rejected` branch below handles all other rejection cases, keeping the `switch` exhaustive.

## 6. Modeling generic outcomes with generics

If multiple features share the same *success/failure* outcome pair, you can create a generic outcome type:

```java
sealed interface Outcome<T> permits OutcomeOk, OutcomeFailure {}

record OutcomeOk<T>(T value) implements Outcome<T> {}

record OutcomeFailure<T>(String code, String message)
        implements Outcome<T> {}
```

Usage example:

```java
Outcome<String> success = new OutcomeOk<>("Order created");

Outcome<String> failure = new OutcomeFailure<>(
    "OUT_OF_STOCK", "Product is out of stock"
);
```

With a generic type, success data can be a `String`, a business record, or a collection. The error part shares a common structure if those features truly share the same contract.

However, do not try to reuse `Outcome<T>` for every business operation by stuffing in `Object payload`, `Map<String, Object>`, or numerous nullable fields. If a workflow has distinct states like `RequiresReview`, `Expired`, or `PartiallyFulfilled`, a dedicated sealed hierarchy usually conveys the semantics better.

A practical way to organize code is separating two layers:

- **Domain result:** expresses business states using concrete records, sealed within the domain boundary.
- **Transport result:** the API layer translates domain outcomes into HTTP statuses, JSON bodies, error codes, or client messages.

Do not let a record designed for sending HTTP payloads accidentally become the domain contract across every application layer. Keeping mapping boundaries clear allows external interfaces to evolve without distorting business semantics.

## 7. Designing invariants and nested data

A business value can consist of multiple nested records:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record OrderLine(String sku, int quantity, BigDecimal unitPrice) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (sku.isBlank() || quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }

    BigDecimal total() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}

record OrderDraft(String orderId, List<OrderLine> lines) {
    OrderDraft {
        Objects.requireNonNull(orderId, "orderId");
        lines = List.copyOf(lines);
        if (orderId.isBlank() || lines.isEmpty()) {
            throw new IllegalArgumentException("Order must have data");
        }
    }

    BigDecimal total() {
        return lines.stream()
            .map(OrderLine::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

`OrderDraft` holds a list of `OrderLine` instances (records whose components cannot be mutated after initialization). Copying the list prevents external mutation of the list, while `total()` computes a derived value rather than storing a total-amount field that could fall out of sync with the line items.

A record can contain meaningful business behavior, such as `total()` or factory methods creating normalized values. It does not have to be merely a "data bag". However, records best fit values with fixed components and value-based semantics. Entities needing stable identity alongside a lifecycle or mutable state are generally better suited to classes.

In monetary models, `BigDecimal` represents decimal numbers accurately yet still requires rules for currency, scale, rounding, and domain value limits. Choosing `BigDecimal` alone does not automatically resolve all monetary rules.

## 8. Distinguishing programming errors, business rejections, and infrastructure failures

An important design principle is not turning every exception into `Rejected`.

| Situation | Typically appropriate representation |
|---|---|
| Input violates fundamental invariants for creating a value object | Validate at the boundary or throw an appropriate exception in the constructor |
| Account is locked per business rules | `Rejected` with a clear business code |
| Transaction needs approval | `RequiresReview` |
| Transaction completed | `Succeeded` |
| Database connection loss, unexpected system error | Exception or dedicated infrastructure error mechanism with retry, observability, and handling strategy |

The same error can be categorized differently depending on the contract: for instance, a nonexistent account ID might be a predictable business outcome, whereas a failure accessing the account system is a technical error. Decide based on the caller's ability to handle it and domain semantics.

Reason codes such as `ACCOUNT_INACTIVE` should be stable and documented. User-facing messages can be localized at the presentation layer. Do not put sensitive data, internal details, or stack traces into public messages just because it is easy to place them into a `message` component.

## 9. Mistakes to avoid

**1. Confusing records with deeply immutable objects.** `final` fields only fix references. Use defensive copying or immutable value objects for mutable components.

**2. Confusing records with entities having identity.** A record's `equals()` and `hashCode()` are based on all components. If two objects with the same ID but different attributes must still be considered the same entity in the domain, consider another type or define the identity model explicitly.

**3. Packing multiple states into booleans and nulls.** A result with `success + errorCode + pendingTicket` easily yields nonsensical data combinations. Use a dedicated record variant for each meaningful outcome.

**4. Unintentionally opening a `non-sealed` branch.** `sealed` restricts only direct subtypes. If a subtype is declared `non-sealed`, the hierarchy opens freely beneath that branch. Choose `final` or a record when states need to remain completely closed.

**5. Hiding missing switch branches with `default`.** When a closed model changes, recompilation should help detect consumers missing handling for the new variant.

**6. Assuming every tool works seamlessly with records.** When integrating JSON serialization, ORMs, reflection, or frameworks, verify that the libraries in use support record constructors, accessors, and mapping conventions. Records are a language construct, not an automatic guarantee of framework mapping.

**7. Relying on component order or `toString()` output for machine communication.** A record's `toString()` suits technical diagnostics, while data-exchange contracts should use formal schemas or serializers. Avoid leaking tokens or secret fields in logs via `toString()`.

**8. Overusing generic results for distinct business states.** If an `Error<T>` needs a slew of codes to distinguish awaiting approval, rejected, and expired, consider creating dedicated variants so consumers handle them clearly.

## 10. Practice exercise

Design a booking API meeting these requirements:

1. The request has `customerId`, `eventId`, and ticket count; ticket count must be greater than 0.
2. The outcome has three possibilities: `Confirmed` containing booking ID, `SoldOut` containing event ID, and `WaitingList` containing position on the waiting list.
3. Use a sealed interface to restrict the three outcome types, with each outcome being a record.
4. Write a `switch` expression returning a message for each outcome; do not use `default`.
5. Try adding a `Cancelled` variant, updating the `permits` list, and observing the impact on the `switch`.

A reference solution:

```java
record BookingRequest(String customerId, String eventId, int tickets) {
    BookingRequest {
        if (customerId == null || customerId.isBlank()
                || eventId == null || eventId.isBlank() || tickets <= 0) {
            throw new IllegalArgumentException("Invalid booking request");
        }
    }
}

sealed interface BookingResult
        permits Confirmed, SoldOut, WaitingList {}

record Confirmed(String bookingId) implements BookingResult {}
record SoldOut(String eventId) implements BookingResult {}
record WaitingList(int position) implements BookingResult {}

class BookingMessages {
    static String describe(BookingResult result) {
        return switch (java.util.Objects.requireNonNull(result)) {
            case Confirmed(var bookingId) ->
                "Confirmed: " + bookingId;
            case SoldOut(var eventId) ->
                "Event " + eventId + " is sold out";
            case WaitingList(var position) ->
                "Waiting list position: " + position;
        };
    }
}
```

In a production version, add invariants to each outcome record (non-blank booking ID, positive waiting list position), construct values in the service layer, and write tests for every branch.

## 11. Knowledge check questions

**Question 1.** Why can a record implement a sealed interface without writing `final`?

Because a record is implicitly `final`; no class can extend that record.

**Question 2.** If a direct subtype is added to a sealed interface, what needs to change?

You must permit the new subtype in `permits` (or adjust declarations so it is properly inferred if using inference); then recompile consumers and add branches to any `switch` expressions that are no longer exhaustive.

**Question 3.** Does an exhaustive `switch` over a sealed interface handle `null` automatically?

No. Without `case null`, a null selector causes `NullPointerException`. You can explicitly require non-null in the API contract.

**Question 4.** Is a record holding `List<MutableItem>` with `List.copyOf` deeply immutable?

No. The list cannot be modified through the copied reference, but the state of each `MutableItem` can still be mutated.

**Question 5.** Why should `RequiresReview` be separated from `Rejected`?

Because "pending review" is a state where the workflow can continue, whereas "rejected" is usually a terminal outcome with a reason. Separating the types lets callers take the right action without decoding strings or booleans.

**Question 6.** When is a record not an appropriate choice?

When the model needs identity independent of all data, mutable state across a lifecycle, arbitrary class inheritance, or specific compatibility with frameworks that do not yet accommodate record structures.

## References

- [Java Language Changes Summary — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): milestones finalizing `record`, `sealed`, record patterns, and `switch` pattern matching.
- [Java SE 27 JLS §8.10 — Record Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10): record rules, canonical constructors, components, and implicit methods.
- [Java SE 27 JLS §8.1.1.2 — sealed, non-sealed, and final Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.1.1.2): subtype control rules for sealed classes.
- [Java SE 27 JLS §9.1.1.4 — sealed and non-sealed Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.1.1.4): sealed interface hierarchies and implementation requirements.
- [Java SE 27 JLS §14.11.1 — switch Blocks](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.11.1): exhaustiveness and pattern labels.
- [Java SE 27 JLS §15.28 — switch Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.28): result type and evaluation of switch expressions.
- [Java SE 27 JLS §14.30 — Patterns](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.30): type patterns and record patterns.
- [JEP 395 — Records](https://openjdk.org/jeps/395), [JEP 409 — Sealed Classes](https://openjdk.org/jeps/409), [JEP 440 — Record Patterns](https://openjdk.org/jeps/440), [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): design documents and history of introducing these features into Java.
