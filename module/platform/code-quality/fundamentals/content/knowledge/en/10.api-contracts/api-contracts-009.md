# Designing APIs to Be Hard to Misuse

An API can have valid Java syntax, thorough documentation, and pass every internal test, yet still make it easy for callers to make mistakes. For example, a booking method takes two consecutive `String` parameters: one is the event ID, the other is the attendee ID. If a developer swaps the two arguments, the program **still compiles**. The bug only surfaces when the data is processed or when users discover a wrong reservation.

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **API Contracts** chapter, this lesson focuses on the principle: **design interfaces so that right usage is obvious, while common wrong usage is hard to express, easily rejected, or caught early**.

This is a design goal, not a promise that an API can prevent every bug. Types catch certain mistakes at compile time; input validation catches invalid values at runtime; and rules depending on system state still require handling and testing at appropriate boundaries.

## Learning Objectives

After this lesson, you will be able to:

- Explain why an API that is "easy to call" is not necessarily **easy to call correctly**.
- Recognize risks from same-typed parameters, boolean flags, unclear units, `null` values, and surprising side effects.
- Use **domain-meaningful types**, `enum`s, parameter objects, and invariant checks to clarify contracts.
- Design error reporting, outcomes, and safe operations for real-world usage scenarios.
- Assess the limits of compile-time safety, cover critical behavior with tests, and preserve compatibility when APIs evolve.

## 1. What Does "Hard to Misuse" Mean?

Consider the following signature:

~~~java
void reserve(
    String eventId,
    String attendeeId,
    int seats,
    boolean notify,
    long timeout
);
~~~

A caller can write:

~~~java
service.reserve("ATT-17", "EVT-42", -2, true, 30);
~~~

The signature lets the program compile, yet raises at least three questions:

1. Was `"ATT-17"` an **attendee** ID mistakenly passed in the **event** ID position?
2. What does `seats = -2` mean? Can a negative seat count be reserved?
3. Is `timeout = 30` in **milliseconds**, **seconds**, or **minutes**? Who does `notify = true` notify, and when?

API consumers have to memorize too many rules outside the parameter types. A call can be completely valid to the compiler yet wrong for the domain.

Hard-to-misuse designs usually aim for three traits:

| Trait | Practical Meaning | Example |
| --- | --- | --- |
| **Correct usage is obvious** | Names and types express intent | `new SeatCount(2)` instead of an unexplained integer |
| **Wrong usage is hard to express** | Certain mistakes are rejected by types or API structure | Cannot pass `AttendeeId` into an `EventId` parameter |
| **Remaining errors are easy to spot** | Constraints have clear error messages and check points | Rejecting `SeatCount(0)` upon creation |

Not every mistake can be handled by types. For instance, `new EventId("EVT-999")` is structurally valid, yet the event may not exist; that must be checked at the repository or service holding the data.

## 2. From Primitive Parameters to Domain Concepts

Suppose an event reservation system has the following **hypothetical** requirements:

- A request specifies **one event**, **one attendee**, and a **positive seat count**.
- The caller explicitly chooses whether to send a **confirmation notification**.
- The service may reject when event registration is closed, seats are insufficient, or the attendee already has a reservation disallowed from duplication by policy.
- Computing remaining seats and recording the reservation occur in the business-processing layer, not solely by checking request types.

To reduce parameter-swap risk, we encode meaning into types. The examples below use **Java 17 or newer**; each `public` type should live in its own Java file in a real project.

~~~java
public record EventId(String value) {
    public EventId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "eventId must not be blank"
            );
        }
    }
}
~~~

~~~java
public record AttendeeId(String value) {
    public AttendeeId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "attendeeId must not be blank"
            );
        }
    }
}
~~~

~~~java
public record SeatCount(int value) {
    public SeatCount {
        if (value < 1) {
            throw new IllegalArgumentException(
                "seatCount must be positive"
            );
        }
    }
}
~~~

These three types have simple representations yet **cannot be substituted for one another when passing arguments**. Both `EventId` and `AttendeeId` wrap a `String`, yet the Java compiler distinguishes them as two separate types. `SeatCount` permits only positive integers, so many invalid values are blocked at object construction.

Example:

~~~java
EventId eventId = new EventId("EVT-42");
AttendeeId attendeeId = new AttendeeId("ATT-17");
SeatCount seats = new SeatCount(2);

// new SeatCount(-2); // IllegalArgumentException at runtime.
// EventId wrong = attendeeId; // Does not compile: type mismatch.
~~~

As a result, readers no longer have to guess which entity `id1` or `id2` represents. Types also help IDEs and the compiler guide API calls.

### Limits of Meaningful Types

`new EventId("ATT-17")` still compiles because `EventId` does not verify whether that string belongs to an event in the system. Do not confuse **structural validity** with **business existence and authorization**. Types narrow the class of mistakes, while requirements tied to real data must be checked at layers with sufficient information.

## 3. Replacing Boolean Flags With Named Choices

A `boolean notify` parameter forces callers to remember what `true` and `false` mean:

~~~java
service.reserve(eventId, attendeeId, 2, false, 30);
~~~

If parameter names are not shown at the call site, `false` is hard to understand at a glance. When policy grows to add "send email," "send SMS," or "do not send," a boolean flag can no longer express the choices either.

For two business-confirmed choices, use a named `enum`:

~~~java
public enum ConfirmationPolicy {
    SEND,
    DO_NOT_SEND
}
~~~

The call states intent clearly:

~~~java
ConfirmationPolicy confirmation = ConfirmationPolicy.SEND;
~~~

This is not a rule to "ban every boolean." Query methods like `isActive()` or `hasAccess()` return `boolean` very naturally. The problem usually lies in **boolean parameters controlling multiple behaviors** whose meanings are unclear at call sites, or multiple flags combining into confusing combinations.

If choices genuinely grow, an `enum` can expand appropriately; if multiple independent options have complex constraints, a dedicated policy object may be needed. Do not preemptively invent variants that do not exist yet.

## 4. Grouping Related Parameters Into an Invariant-Enforcing Request

When values always travel together to describe one operation, a **request object** can clarify the signature and centralize input checks.

~~~java
import java.util.Objects;

public record ReservationRequest(
    EventId eventId,
    AttendeeId attendeeId,
    SeatCount seatCount,
    ConfirmationPolicy confirmationPolicy
) {
    public ReservationRequest {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(attendeeId, "attendeeId");
        Objects.requireNonNull(seatCount, "seatCount");
        Objects.requireNonNull(
            confirmationPolicy,
            "confirmationPolicy"
        );
    }
}
~~~

The service API may need to accept only a single object:

~~~java
public interface ReservationService {
    ReservationResult reserve(ReservationRequest request);
}
~~~

Call example:

~~~java
ReservationRequest request = new ReservationRequest(
    new EventId("EVT-42"),
    new AttendeeId("ATT-17"),
    new SeatCount(2),
    ConfirmationPolicy.SEND
);

ReservationResult result = reservationService.reserve(request);
~~~

At the call site, readers recognize the **event**, **attendee**, **seat count**, and **confirmation policy**. If the first two arguments are swapped:

~~~java
// Does not compile: constructor requires EventId before AttendeeId.
// new ReservationRequest(
//     new AttendeeId("ATT-17"),
//     new EventId("EVT-42"),
//     new SeatCount(2),
//     ConfirmationPolicy.SEND
// );
~~~

Important **invariants** are checked early: no zero or negative `SeatCount`; required fields of `ReservationRequest` cannot be `null`. Yet the constructor **cannot** know by itself whether an event still has seats available at booking time. That rule depends on current state and must be checked by the appropriate business operation.

### Do Not Turn a Small Request Into a "Parameter Bag"

A request object is only helpful when it represents a meaningful operation. Creating an `Options` class with dozens of unrelated fields or a `Map<String, Object>` to pass everything can make the API even harder to understand: callers must guess which keys are valid, which types belong to which keys, and which combinations are supported.

For a simple function with two self-explanatory arguments like `Math.max(a, b)`, there is no need to create a wrapper object. The level of abstraction should be proportional to the **risk of misuse** and **contract complexity**.

## 5. Units and Durations Must Be Explicit

The `long timeout` parameter in the initial API easily invites unit bugs. `30` might be 30 milliseconds, 30 seconds, or 30 minutes. This bug might surface only when the app waits too long, retries too early, or times out unexpectedly.

In Java, `Duration` represents a length of time:

~~~java
import java.time.Duration;
import java.util.Objects;

public record RetryPolicy(int maxAttempts, Duration timeoutPerAttempt) {
    public RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException(
                "maxAttempts must be positive"
            );
        }
        Objects.requireNonNull(timeoutPerAttempt, "timeoutPerAttempt");
        if (timeoutPerAttempt.isZero() || timeoutPerAttempt.isNegative()) {
            throw new IllegalArgumentException(
                "timeoutPerAttempt must be positive"
            );
        }
    }
}
~~~

~~~java
RetryPolicy retryPolicy = new RetryPolicy(
    3,
    Duration.ofSeconds(2)
);
~~~

The final call is clear: at most **3 attempts**, waiting **2 seconds per attempt**. The name `timeoutPerAttempt` also distinguishes it from an **overall deadline** for the whole operation. When executing this policy, the client layer must still define when the timeout applies, which error kinds are retried, and whether task cancellation actually works.

The same principle applies to:

| Easily Misread Value | Risk | Better Representation |
| --- | --- | --- |
| `int timeout` | Unclear if milliseconds or seconds | `Duration timeout` |
| `long timestamp` | Unclear if epoch seconds or milliseconds | `Instant occurredAt` |
| `double amount` | Precision loss or unclear currency | Money type with unit, e.g., `BigDecimal` + currency code |
| `int distance` | Unclear if meters or kilometers | Name with unit or distance type |
| `String date` | Unclear format, time zone | `LocalDate`, `Instant`, or `ZonedDateTime` per domain |

No generic type solves everything automatically. `BigDecimal` does not remember the currency; `Instant` does not indicate which time zone defines a business day; `Duration` does not replace a timeout policy. The API must express **the required units and semantics**, not merely swap a primitive for a library class.

## 6. Outcomes and Errors Must Clearly State What Happened

An API like `boolean reserve(...)` does not tell the caller why it failed. With only `false`, callers cannot tell closed event, sold out, or duplicate request apart.

Depending on policy, outcomes can be modeled with different types. With Java 17, here is an example using a `sealed interface` to represent two business outcome categories:

~~~java
public sealed interface ReservationResult
    permits Reserved, Refused {
}

public record Reserved(String reservationCode)
    implements ReservationResult {
    public Reserved {
        if (reservationCode == null || reservationCode.isBlank()) {
            throw new IllegalArgumentException(
                "reservationCode must not be blank"
            );
        }
    }
}

public enum RefusalReason {
    EVENT_CLOSED,
    NOT_ENOUGH_SEATS,
    DUPLICATE_RESERVATION
}

public record Refused(RefusalReason reason)
    implements ReservationResult {
    public Refused {
        java.util.Objects.requireNonNull(reason, "reason");
    }
}
~~~

Thus, the two business outcomes have distinct structures:

- `new Reserved("RES-105")`: operation succeeded, reservation code returned.
- `new Refused(RefusalReason.NOT_ENOUGH_SEATS)`: syntactically valid operation that could not complete due to insufficient seats.

Callers can handle each kind explicitly:

~~~java
ReservationResult result = reservationService.reserve(request);
if (result instanceof Reserved reserved) {
    System.out.println("Reservation: " + reserved.reservationCode());
} else if (result instanceof Refused refused) {
    System.out.println("Rejected: " + refused.reason());
}
~~~

These types express business outcomes. They **do not guarantee** that the implementation actually recorded the seats properly, prevented duplicates, or mapped all errors rightly. That still requires implementation code, transactions, and appropriate tests.

### Distinguishing Invalid Input, Business Rejection, and Infrastructure Failure

These three failure kinds should not necessarily share one value:

| Failure Kind | Example | Possible Expression |
| --- | --- | --- |
| Invalid input | `SeatCount(0)`, missing event ID | Throw `IllegalArgumentException` or validation error at API boundary |
| Business-rule rejection | Event closed, insufficient seats | Explicit `Refused(reason)` outcome |
| Technical failure | Database connection lost, timeout | Infrastructure error logged and mapped to appropriate public error |

Do not silently turn a system error into an "out of seats" outcome unless business rules dictate it. Doing so misleads users about state and makes operators miss incidents.

In HTTP APIs, the representation can be stable status codes and error bodies; in Java libraries, contracted result types or exceptions. **What matters is that callers know what can happen and what to do in each case.**

## 7. Method Names Must Match Side Effects

The name `checkReservation()` leads readers to believe it is a check-only operation. If the method writes data or sends an email, API users might call "check" repeatedly and inadvertently create multiple reservations.

Responsibility-aligned naming:

~~~java
boolean canReserve(ReservationRequest request); // Condition query.

ReservationResult reserve(ReservationRequest request); // Mutates state.

void cancel(ReservationId reservationId); // Requests cancellation.
~~~

`canReserve(...)` is a query and should have no business side effects; `reserve(...)` is a command that may write data. `ReservationId` here is an illustrative identifier type that would need to be defined if put into a real program.

However, **never rely on `canReserve` to guarantee the next operation will succeed**. Between checking and reserving, someone else might claim the remaining seats:

~~~text
Person A: canReserve() -> true
Person B: reserve()    -> succeeds, seats exhausted
Person A: reserve()    -> must re-check and reject
~~~

This is the *time of check to time of use* (TOCTOU) phenomenon. If an API separates "check" and "execute," the execute operation must still verify conditions and update state **consistently**, typically at the transaction layer or via appropriate synchronization.

An API that is easy to use rightly must clarify what is **predictive information at check time** versus what is **a confirmed result upon recording business state**.

## 8. Safe Defaults and Data Mutation Rights

Hard-to-misuse APIs typically restrict operations that can cause unintended impacts. For example, returning a mutable attendee list directly lets callers bypass `reserve` and add attendees themselves:

~~~java
// Dangerous if the list is internal state.
List<AttendeeId> attendees = event.getAttendees();
attendees.add(new AttendeeId("ATT-999"));
~~~

If the contract permits only reading the list, the API can return a snapshot:

~~~java
public List<AttendeeId> attendeeSnapshot() {
    return List.copyOf(attendees);
}
~~~

Assuming `AttendeeId` is an immutable value type, `List.copyOf` prevents callers from altering the returned list's structure, and subsequent changes to the internal list do not alter the snapshot's elements. If elements have mutable state, copying the list **does not deep-copy** those elements.

Other factors to clarify:

- Do defaults have side effects? If no notification policy is specified, should callers be forced to choose explicitly rather than sending automatically?
- Which parameters permit `null`? If any, what does `null` mean and how does it differ from "not provided" or "empty"?
- Can returned objects be mutated, and does mutating them alter the service's state?
- Are confidential data or permissions scoped to the caller?

"Safe defaults" must be defined in context. For instance, defaulting to **not sending notifications** can avoid spamming the wrong person in one system, yet be inappropriate if legal workflows mandate sending confirmation. Do not guess policies in place of business requirements.

## 9. Correct Results Still Depend on Runtime Conditions

Types like `EventId`, `AttendeeId`, and `SeatCount` check certain things at data construction time. Yet the following can only be verified when the service inspects current state:

- Does the event exist and permit reservations?
- Is the attendee authorized to reserve?
- Are enough seats still available at commit time?
- Does a reservation already exist that must prevent duplication?
- On retry after timeout, how do we avoid recording the same operation twice?

These risks do not vanish by adding types. Checks must live at **responsible boundaries**, combining transactions, locks, unique constraints, or idempotency keys based on how the system actually stores and processes data.

For example, for a request that may be resent due to network failures, if the policy is **each logical operation creates at most one reservation**, the contract may require a caller-provided `RequestId` to recognize retries of the same operation. The service must then store and check that key consistently. Adding a `requestId` parameter to the signature without implementing server-side deduplication ensures no safety.

Hence, layer protections appropriately:

| Layer | Mistakes Detectable | Example |
| --- | --- | --- |
| Compile time | Wrong argument type | Passing `AttendeeId` in place of `EventId` |
| Value construction | Local invariant violations | `new SeatCount(-1)` |
| Request/API boundary | Missing required fields, malformed data | JSON missing `eventId` |
| Business logic | Fails current rules | Event out of seats |
| Storage/concurrency | Contention or duplicate processing | Two calls competing to hold one seat |
| Operational monitoring | External system failures or degradation | Timeouts, abnormal retries, missing records |

The goal is **surfacing errors at the earliest place with sufficient information and authority to check**.

## 10. When the API Changes, Does Old Usage Remain Right?

A good API must also be easy to evolve without silently breaking callers. Suppose v1 had only:

~~~java
ReservationResult reserve(
    EventId eventId,
    AttendeeId attendeeId
);
~~~

The team wants to add seat count and notification policy. Changing the old signature with same-typed parameters or assigning unjustified defaults can silently alter client behavior.

Options to consider:

1. **Add an overload** with clear semantics while preserving the old overload's committed behavior, if backward compatibility is required.
2. **Introduce a new request object** when multiple related fields are involved, with clear migration guidance.
3. **Announce a breaking change** if the new policy is mandatory and old behavior cannot be kept; plan versioning and migration.
4. **Test with real clients or contract tests** to catch changes in interface and data semantics.

Compile-time compatibility is not enough. The same signature can change business rules, reject previously accepted data, alter `timeout` units, or change error types. That can still be a **behavioral contract change**.

Additionally, a `builder` often improves readability for calls with many options:

~~~java
// Illustrates usage style; requires a real builder implementation.
ReservationRequest request = ReservationRequestBuilder
    .forEvent(new EventId("EVT-42"))
    .forAttendee(new AttendeeId("ATT-17"))
    .seats(new SeatCount(2))
    .confirmation(ConfirmationPolicy.SEND)
    .build();
~~~

However, a builder does not automatically guarantee valid state: `build()` must still reject missing required fields or unsupported combinations. For a request with just four clearly named fields, a `record` constructor can already be simple enough.

## 11. Testing APIs Must Also Test Misuse Paths

A test checking only that `SeatCount(2)` succeeds does not reveal whether `SeatCount(0)` or `SeatCount(-1)` is blocked. API design must be tested on both the **success path** and **rejection boundaries**.

JUnit 5 example for the introduced types:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ReservationApiTest {

    @Test
    void rejectsNonPositiveSeatCount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new SeatCount(0)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new SeatCount(-1)
        );
    }

    @Test
    void rejectsBlankIds() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new EventId(" ")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new AttendeeId(null)
        );
    }

    @Test
    void rejectsMissingRequestFields() {
        assertThrows(
            NullPointerException.class,
            () -> new ReservationRequest(
                new EventId("EVT-42"),
                null,
                new SeatCount(1),
                ConfirmationPolicy.DO_NOT_SEND
            )
        );
    }

    @Test
    void requestRetainsExplicitBusinessValues() {
        ReservationRequest request = new ReservationRequest(
            new EventId("EVT-42"),
            new AttendeeId("ATT-17"),
            new SeatCount(2),
            ConfirmationPolicy.SEND
        );

        assertEquals(new SeatCount(2), request.seatCount());
        assertEquals(ConfirmationPolicy.SEND, request.confirmationPolicy());
    }
}
~~~

These tests check **local API invariants**. They do not replace business tests of `ReservationService`. For a concrete implementation, add cases:

| Scenario | Outcome to Verify |
| --- | --- |
| Event open, seats available | Returns `Reserved` and records exactly one reservation |
| Event registration closed | Returns `Refused(EVENT_CLOSED)`, records no reservation |
| Insufficient seats | Returns `Refused(NOT_ENOUGH_SEATS)`, does not make seat inventory negative |
| Duplicate reservation request | Follows confirmed policy; produces no duplicate side effects |
| Two requests competing for last seat | Never lets both exceed total capacity |
| Notification enabled/disabled | Actual side effect matches `ConfirmationPolicy` |
| Infrastructure failure | Does not report false success; errors mapped per contract |

You cannot write a runtime test for a **compile-time type error** by directly writing invalid code inside a Java test that needs to compile. When verifying that types prevent a call, use specialized compilation checks or inspect API signatures with the compiler and code review. JUnit fits runtime behavior.

## 12. Checklist When Reviewing an API

Before publishing or modifying an interface, ask:

1. **Can callers look at method names and signatures to understand the action?** Must they open the implementation just to learn whether the method writes data or sends notifications?
2. **Can two same-typed parameters be swapped?** If mistakes cause significant impact, should distinct types or a request object be used?
3. **Are units, timing, and data formats clear?** Do `timeout`, monetary amounts, and timestamps have defined units?
4. **Are invalid values blocked early?** How are `null`, negative numbers, blank strings, and conflicting option combinations handled?
5. **Do callers know the outcome and failure reason?** What is business rejection, what is invalid input, and what is technical failure?
6. **Do returned objects allow mutating internal state?** Is a snapshot, read-only wrapper, or immutable type needed?
7. **Which conditions must be rechecked at runtime?** Types do not replace authorization, state checks, and atomicity.
8. **What happens on retry?** Is the API idempotent, or must a request identifier be provided?
9. **Could contract changes break old clients?** Are there compatibility tests and migration guides?
10. **Is the design overcomplicated for actual needs?** Dedicated types, builders, sealed results, and interfaces help only when they reduce real confusion or isolate real volatility.

A practical metric is **how many questions an API consumer has to guess**. Signatures, types, and docs should answer critical questions about meaning, conditions, and outcomes.

## 13. Practice Exercise

You are tasked with designing a reminder-scheduling API:

~~~java
void schedule(String user, String message, long time, boolean repeat);
~~~

Business stakeholders confirm: each reminder belongs to a user, has non-blank content, has a trigger timestamp in UTC, and runs either repeatedly or once. If repeating, the **repeat interval** is needed; if one-time, there is no interval.

**Question A.** In what ways is the current signature easy to misuse?

**Question B.** Propose types and structures to prevent creating a "non-repeating yet has an interval" or "repeating yet missing an interval" request.

**Question C.** What must still be checked at runtime despite strong types?

### Answer Hints

**A.** `String user` does not tell whether it is an ID or display name; `String message` can be blank; `long time` leaves epoch seconds/milliseconds and time zone unclear; `boolean repeat` cannot carry the repeat interval.

**B.** You can use `UserId`, `ReminderText`, `Instant scheduledAt`, and a type representing the schedule mode:

~~~java
import java.time.Duration;

sealed interface ScheduleMode permits OneTime, Repeating {}

record OneTime() implements ScheduleMode {}

record Repeating(Duration interval) implements ScheduleMode {
    public Repeating {
        if (interval == null || interval.isNegative() || interval.isZero()) {
            throw new IllegalArgumentException(
                "interval must be positive"
            );
        }
    }
}
~~~

Thus, `OneTime` **has no interval field**, while `Repeating` **requires** a positive `Duration`. Depending on policy, you may also enforce a minimum interval, max repeat count, or pause rules. `Instant` describes an absolute point in time; if users want reminders at 09:00 local time every day, calendar rules must be clarified and a more suitable type than plain `Duration` used.

**C.** You must verify whether the user exists and is allowed to schedule reminders, how timestamps in the past are handled, whether the scheduler actually persists the request durably, whether retries send duplicate reminders, and how cancelling a running schedule is handled.

## Key Takeaways

**Designing APIs to be hard to misuse** means encoding key rules into **names, data types, invariants, and behavioral contracts**, so common mistakes are caught early and right usage becomes obvious. Dedicated types curb swapped arguments; `enum`s and request objects express intent; time/money values carry units; clear result and error types help callers react properly.

A reliable API must also clarify **side effects, data mutation rights, runtime state, concurrency handling, and version compatibility**. There is no need to create a class for every value; add structure where it genuinely helps callers understand rightly, execute rightly, and verify the contract rightly.
