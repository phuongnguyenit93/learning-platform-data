# MatchException when a hierarchy changes but consumer code has not been recompiled

In Java 21, a pattern `switch` can have its exhaustiveness checked against a sealed class or sealed interface. The compiler confirms that the permitted subtypes are handled at compile time. However, an application may still run bytecode compiled against an older version of the hierarchy while the library providing the hierarchy has been updated. If an object of a new subtype enters the old `switch` and no label matches, Java can throw `MatchException` at runtime.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), this should be understood as a version-skew issue between consumer code and the data-type library. `MatchException` does not mean the compiler missed an error during the initial build; it signals that the assumption about the set of types changed after the `switch` bytecode was generated.

## Why can a sealed hierarchy change after compilation?

A sealed type restricts its direct permitted subtypes using `permits`. When compiling a `switch` over a sealed type, the compiler knows the set of subtypes declared at that time and can confirm that the branches cover the valid cases.

For example, version 1 of a payment library declares two results:

```java
// File: PaymentResult.java — API version 1
package example.payment;

public sealed interface PaymentResult permits Paid, Rejected {}
```

```java
// File: Paid.java — API version 1
package example.payment;

public record Paid(String transactionId) implements PaymentResult {}
```

```java
// File: Rejected.java — API version 1
package example.payment;

public record Rejected(String reason) implements PaymentResult {}
```

An application compiles a switch expression against this API version:

```java
// Application compiled against API version 1
package example.app;

import example.payment.Paid;
import example.payment.PaymentResult;
import example.payment.Rejected;

public final class PaymentMessages {
    public static String describe(PaymentResult result) {
        return switch (result) {
            case Paid(var transactionId) -> "Paid: " + transactionId;
            case Rejected(var reason) -> "Rejected: " + reason;
        };
    }
}
```

The switch expression does not need `default` because `PaymentResult` permitted only `Paid` and `Rejected` at compile time. The compiler verified that both subtypes were covered.

## What happens when the library adds a new subtype?

Later, the library releases version 2 and adds a result requiring manual review:

```java
// File: PaymentResult.java — API version 2
package example.payment;

public sealed interface PaymentResult
        permits Paid, Rejected, NeedsReview {}
```

```java
// File: Paid.java — API version 2
package example.payment;

public record Paid(String transactionId) implements PaymentResult {}
```

```java
// File: Rejected.java — API version 2
package example.payment;

public record Rejected(String reason) implements PaymentResult {}
```

```java
// File: NeedsReview.java — API version 2
package example.payment;

public record NeedsReview(String caseId) implements PaymentResult {}
```

Suppose the application still uses the `PaymentMessages` class compiled against API version 1, while the runtime loads API version 2. When another part of the application creates `new NeedsReview("CASE-42")` and passes it into `PaymentMessages.describe(...)`, the old bytecode has no branch for `NeedsReview`.

The compiler knew the `switch` was exhaustive for the type set in version 1. To handle the case where the type set changes after compilation, the bytecode of an exhaustive `switch` includes a compiler-generated fallback branch. If no label matches at runtime and this fallback branch is reached, Java throws `java.lang.MatchException`.

**Sequence leading to MatchException:**

1. API version 1 permits only `Paid` and `Rejected`.
2. The application compiles the `switch`, and the compiler confirms the two cases are exhaustive.
3. API version 2 adds `NeedsReview` to `permits`.
4. The old application still runs with bytecode compiled against version 1.
5. A `NeedsReview` instance enters the old `switch`, and no label matches.
6. The compiler-generated fallback branch throws `MatchException`.

The key point is that the compiler cannot update the application's bytecode simply because the library was swapped. For the `switch` to recognize `NeedsReview`, the consumer code must be recompiled against the new API with a corresponding branch added.

## What is MatchException?

`MatchException` is an exception in package `java.lang`, added in Java 21. It extends `RuntimeException` and indicates that a pattern-matching construct, such as a switch expression, did not match the selector value as assumed at compile time.

In the scenario where a sealed hierarchy changes:

- The error occurs at runtime when a new value enters an old `switch`.
- The old source code could have compiled cleanly without `default`.
- The compiler-generated fallback branch ensures the switch expression does not silently lack a result.
- Recompiling the consumer code against the new hierarchy will cause the compiler to require handling the new subtype if the `switch` must remain exhaustive.

This is an error caused by a mismatch between the API version and consumer bytecode. It differs from a compile error for a missing branch: a compile error appears when the compiler sees the new hierarchy, whereas `MatchException` can appear when the runtime has the new hierarchy while the consumer is still an old binary.

## Why does the compiler not choose a default result automatically?

A switch expression must produce a value. If a new type matches no branch, automatically picking some default result could conceal the fact that business logic has not defined how to handle the new type. For example, treating `NeedsReview` as `Rejected` could corrupt order state or send inappropriate notifications.

Therefore, the compiler-generated fallback branch throws an exception so the failure is visible at the point of handling. This is a safety mechanism when the exhaustiveness assumption no longer holds in the runtime environment.

Do not confuse this generated fallback branch with a `default` written by a developer in source code. `default` is an explicit business decision of the application; the compiler-generated fallback branch is a safeguard for when old bytecode encounters an unexpected value.

## How to handle an extended hierarchy

### Recompile consumers against the new API

This is the appropriate approach when the application needs to handle all variants of the sealed hierarchy. After upgrading the library, recompile the consumer code. The compiler will detect that the old `switch` does not cover `NeedsReview`:

```java
public static String describe(PaymentResult result) {
    return switch (result) {
        case Paid(var transactionId) -> "Paid: " + transactionId;
        case Rejected(var reason) -> "Rejected: " + reason;
        case NeedsReview(var caseId) -> "Pending review: " + caseId;
    };
}
```

Once the new branch is added and compilation succeeds, the application can handle the new variant according to proper business rules. Deploy the library artifact and the recompiled application artifact together in sync.

### Use default when unknown variants must be accepted

If the application consumes an API intentionally designed to expand over time and can safely handle unknown variants, you can add `default`:

```java
static String describe(PaymentResult result) {
    return switch (result) {
        case Paid(var transactionId) -> "Paid: " + transactionId;
        case Rejected(var reason) -> "Rejected: " + reason;
        default -> "Unsupported payment result";
    };
}
```

`default` makes the `switch` cover unlisted types, so values of a new subtype do not trigger the compiler's fallback branch. The application can continue running and return the defined fallback result.

However, `default` also gives up part of per-subtype exhaustiveness: when `NeedsReview` is added, the compiler does not force consumers to add a dedicated branch. Use this approach only when a fallback truly aligns with the product contract, such as recording an unsupported event or routing it into a generic handling flow. Do not use a generic message to pretend the business case has been handled.

### Synchronize versions on deployment

In multi-module or multi-service systems, library upgrades and consumer upgrades can happen at different times. Version compatibility must be managed during release:

- Identify modules and applications compiled against a sealed API.
- When changing `permits`, recompile consumers that must handle all subtypes.
- Control dependency versions so the runtime does not unexpectedly load a new library alongside an old consumer binary.
- For rolling or multi-instance deployments, clarify the window during which versions coexist and the behavior when new data arrives at an old instance.
- Release new subtypes only once required consumers are ready or a compatible fallback has been designed up front.

If components cannot be upgraded simultaneously, design the extension contract and fallback strategy from the beginning rather than assuming every instance runs the same binary.

## Should MatchException be caught to keep running?

`MatchException` is a runtime exception. It can be caught at an error-handling boundary if the application has a specific recovery policy, but it should not be caught and ignored or turned into a generic success result.

For example, at an event-ingestion boundary, the application can log thoroughly and send the message to a dead-letter queue for later investigation:

```java
try {
    String message = PaymentMessages.describe(result);
    publisher.publish(message);
} catch (MatchException exception) {
    logger.error("Consumer has not handled PaymentResult variant: {}",
            result.getClass().getName(), exception);
    deadLetterQueue.enqueue(result);
}
```

This is only an example of where an error policy might be applied; `logger`, `publisher`, and `deadLetterQueue` are components provided by the application. In a real system, consider event serialization, retries, retry limits, and operational alerting. If there is no safe recovery plan, let the error propagate to the general error-handling mechanism instead of hiding it.

## Testing and preventing version skew

To avoid discovering issues for the first time in production, CI/CD pipelines should verify both source code and how artifacts fit together:

1. **Compile consumers against supported API versions.** This catches non-exhaustive switches when a hierarchy has been updated.
2. **Run integration tests with the exact runtime dependencies.** Ensure the application actually loads the library version it was tested against.
3. **Inspect sealed hierarchy changes during review.** Adding or removing a permitted subtype can affect every consumer using an exhaustive `switch`.
4. **Test multi-version deployments if using rolling deployments.** Confirm old instances do not receive data containing variants they cannot process, or have a compatible fallback.
5. **Monitor MatchException.** Logging the stack trace, selector runtime type, and artifact version helps quickly identify which consumer has not been updated.

## Distinguishing common error scenarios

| Scenario | Timing | Typical outcome |
|---|---|---|
| Compiling a switch against a new hierarchy with a missing branch | Compile time | Compiler reports the switch is not exhaustive |
| Old consumer encounters a new subtype at runtime | Runtime | `MatchException` from the exhaustive switch's fallback branch |
| Selector is `null` and the switch has no `case null` | Runtime | `NullPointerException` |
| `default` is present to handle new subtypes | Runtime | Executes the `default` branch per application logic |
| Consumer is recompiled with a new branch added | Runtime | New subtype is handled by its declared branch |

## Workflow when modifying a sealed hierarchy

1. **Treat subtype changes as contract changes.** Inspect the `permits` list and identify consumers with switches over that hierarchy.
2. **Decide the desired compatibility level.** If every variant must be handled explicitly, keep an exhaustive `switch` without `default`; if new types must be accepted, define a meaningful fallback.
3. **Update consumer source code.** Add a branch for the new subtype or the agreed fallback.
4. **Recompile and test against the new API.** Do not simply swap the library at runtime while leaving old consumer bytecode untouched.
5. **Deploy according to a compatibility plan.** Synchronize artifacts or ensure new data does not reach unready old instances.
6. **Monitor runtime errors.** Treat `MatchException` as a signal that assumptions about the hierarchy and binary versions are out of sync.

`MatchException` helps Java detect when an exhaustive `switch` encounters a value outside the type set known to the consumer. When a sealed hierarchy changes, recompile consumers and update logic for the new variant. Use `default` only when fallback is an intentional part of the contract; synchronizing versions and running integration tests prevents this issue at deployment time.
