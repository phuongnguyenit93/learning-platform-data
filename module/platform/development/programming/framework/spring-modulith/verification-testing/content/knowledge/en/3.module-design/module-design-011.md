# Keeping Modules Purposeful with Clear Communication Paths

An application can be split into dozens of packages yet remain hard to change if nobody can answer: **"What does this module exist to be accountable for, and how must other modules work with it?"** A module named `common`, `services`, or `processing` can become a dumping ground with no clear owner. Conversely, a module with its own business rules that lets callers hit its repositories directly still lacks reliable boundaries.

In **Spring Modulith**, module design requires two kinds of clarity simultaneously: **purpose for existing** (who owns which capability, data, decisions, and invariants) and **communication paths** (who may invoke commands, query data, or consume events, and through which public types). Without both, package diagrams cannot protect architecture over the long run.

This lesson belongs to the **Module Design** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will build a *module charter*—a concise statement of responsibilities and contracts—and translate it into API packages, `@NamedInterface`, `allowedDependencies`, and `ApplicationModules.verify()`. Finally, we will pair `@ApplicationModuleTest`, event, database, and integration tests with CI quality gates to prevent invalid dependencies and regressions.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain a module's **reason to exist** in business language, not merely package or framework terms.
2. Specify owned data, *invariants*, decisions, and what the module is **not** responsible for.
3. Map **inbound/outbound communication**: consumers, providers, contracts, interaction styles, and error policies.
4. Decide when to call synchronously, when to use events, and when an internal package suffices instead of a new module.
5. Express contracts in Spring Modulith using closed modules, named interfaces, and dependency constraints.
6. Verify structure with `ApplicationModules.verify()` and protect behavior with module, database, event, and integration tests.
7. Review a new module or contract change without accidentally widening access to internals.

## 2. A Module Is More Than a Nicely Named Folder

Compare these proposals:

| Proposal | Team's single description | Issue or value |
| --- | --- | --- |
| `helpers` | "To hold convenient shared classes" | States no decisions, data owner, or responsibility; easily becomes ambiguous |
| `seatallocation` | "Hold/release seats; prevent two guests from holding the same active seat" | Clear capability, invariant, and external behavior |
| `payment` | "Track capture/refund requests; prevent duplicate transaction recording" | Independent responsibility and dedicated error policy |
| `controllers` | "To hold all HTTP controllers" | Purely technical description; each controller may serve a different domain |
| `notifications` | "Consume business events and manage templates, channels, and delivery history" | Distinct capability, even if no synchronous API is needed |

A name like `service` is not automatically wrong when it is an **internal package** inside `seatallocation`. What to avoid is promoting technical groups into **top-level application modules** while a single use case traverses a "controller module", "service module", and "repository module".

### 2.1. The "Delete This Module" Test

Ask: **If this module disappeared, which business capability of the system would no longer be guaranteed?**

- Delete `seatallocation`: the app no longer manages seat availability and safe seat holds.
- Delete `payments`: the system no longer processes and reconciles captures/refunds.
- Delete `file-helpers`: the app loses a few technical utilities, with no distinct business accountability identified.

This is a guiding heuristic, **not an absolute rule**. An infrastructure module can have a valid reason to exist if it provides a clearly governed foundational capability, such as lock configuration management or an audit trail. Even then, state **commitments, owner, and contracts** rather than treating "shared" as justification enough.

### 2.2. Six Signs a Module Has Solid Grounding

1. **Concrete goal:** business stakeholders can explain what capability it provides.
2. **Decision authority:** the module can accept or reject an action under rules it owns.
3. **Data or policy scope:** it is clear which data it creates/modifies, or which pure calculation policies it maintains.
4. **Necessary contracts:** actual consumers needing it are identified; nothing is exposed "just in case".
5. **Hidden internal changes:** swapping algorithms or persistence forces no caller edits when contracts stay intact.
6. **Verifiable:** tests can be written for the invariants, outputs, or side effects the module promises.

Not every module needs its own database. A pure-computation pricing module can still make sense if it owns policies and returns clear results. Not every module needs synchronous callable methods: a notifications module may solely consume events.

## 3. Write a "Module Charter" Before Designing Packages

A *module charter* here is a short specification helping the team align on purpose and boundaries. It is **not a Spring Modulith annotation or mandatory file**; it can live in architecture docs or design reviews. What matters is having verifiable answers.

| Item | Question | Example: `seatallocation` |
| --- | --- | --- |
| **Purpose** | Why does the module exist? | Manage seat availability and holds per showtime |
| **Owns** | Which decisions/data does it own? | Seats, seat holds, hold expiration timestamps |
| **Invariants** | What must always hold true? | One seat cannot have two active accepted holds |
| **Exclusions** | What is it not responsible for? | Does not collect payments; does not decide full booking cancellation |
| **Inbound contracts** | Which behaviors may outsiders request? | `SeatHolds.hold(...)`, `SeatHolds.release(...)` |
| **Outbound contracts** | Which modules must it depend on? | May need no other business modules in the hold flow |
| **Events** | Which facts does it publish/consume? | Can publish `SeatHoldExpired` if consumers need it |
| **Failure semantics** | What must callers understand on rejection/error? | Seat unavailable is a business error; database failure is a system error |
| **Verification** | What is the critical test? | Two concurrent hold requests for the same seat: at most one accepted |
| **Change boundary** | Which changes should stay inside? | Changing concurrency locks, TTL, or hold storage schema |

If the team cannot fill in `Owns`, `Exclusions`, and `Invariants`, the boundary is likely still a rough idea. Writing the charter first avoids shuffling classes around merely because one package grew crowded.

### 3.1. Write One Falsifiable Sentence

A helpful template:

> Module **X** is responsible for **deciding Y** and **protecting condition Z**; other parts may only **request A or read B** through public contracts, and must never **directly do C**.

Example:

> `seatallocation` decides seat holds/releases and protects exclusivity of active holds; `booking` may only call the seat-hold API and must never modify `SeatRepository` itself.

This is far clearer than "`seatallocation` contains `SeatService`, `SeatEntity`, and `SeatRepository`", since the latter describes only **technical components**.

### 3.2. Distinguish "Own" from "Use"

Two modules may both know an identifier `seatId`, without co-owning seat state. `booking` can store `seatId` to record a booking request; `seatallocation` owns availability and seat holds. Likewise, `payment` can store `bookingId` for reconciliation without mutating `BookingEntity`.

Avoid the false rule "whichever module reads data owns that data". **Ownership** concerns authority to change semantics and protect invariants; **using** can simply mean receiving a snapshot or referencing via a contract.

## 4. Running Scenario: An Event Ticketing System

Suppose the application has these requirements:

1. A customer picks a seat for a showtime and places a booking.
2. The system must prevent two customers from holding the same seat while a hold is active.
3. Ticket price may depend on seat tier and promotion campaigns.
4. Once a booking request is created, the system can initiate payment processing.
5. Customers must receive notifications matching appropriate states.

Candidate modules:

| Module | Reason to exist | Primary decision | Must not do itself |
| --- | --- | --- | --- |
| `booking` | Manage booking requests and their lifecycle | When a request is created, canceled, or confirmed per policy | Directly edit seat stock or record bank transactions |
| `seatallocation` | Manage seat usage rights during hold windows | Is a hold valid and exclusive? | Decide the state of the overall booking |
| `pricing` | Provide quotes under active pricing policies | Prices and quote conditions | Edit finalized bookings |
| `payment` | Process collection/refund requests and reconciliation | Has a charge been collected or already processed? | Directly edit `BookingRepository` |
| `notifications` | Render and send notices upon events | Which info, which channel, whether retries are needed? | Confirm bookings on behalf of the owning module |

Not every product needs all five modules. In a small app, some responsibilities can share a module when they genuinely share an owner and change cadence. **Do not split because names sound nice; split when promises and decision authority are clear enough to form contracts.**

### 4.1. Do Not Confuse a Shared Workflow with Shared Ownership

A "book ticket" use case passes through `pricing` and `seatallocation`, yet that does not mean pricing and seat-hold rules belong to `booking`. `booking` orchestrates the booking request, while `pricing` is accountable for calculating quotes and `seatallocation` is accountable for ensuring seats are never double-held.

```mermaid
flowchart LR
    U["User"] --> B["Booking<br/>create request"]
    B -->|"quote(...)"| P["Pricing<br/>quote price"]
    B -->|"hold(...)"| S["SeatAllocation<br/>hold seat"]
    M["Payment<br/>start payment"] -->|"consumes event"| E["Booking::events"]
    N["Notifications<br/>send notice"] -->|"consumes event"| E
    B -.->|"publishes"| E
```

Arrows calling `quote`/`hold` show `booking`'s dependency direction toward other modules' contracts. Arrows from `payment`/`notifications` to `Booking::events` depict **source-code event-type references**, not runtime event emission direction. Only after the request is created under published semantics should the corresponding event be emitted.

### 4.2. Specify States and Promises Clearly

Suppose `booking` returns status `PENDING_PAYMENT` after holding a seat and saving the request. That **does not mean the customer has paid**. An event `BookingPlaced` should mean only "booking request was created under Booking's rules", not "paid" or "ticket issued".

State and event names govern how consumers behave. If the system must confirm only after payment, design an explicit feedback path or workflow across modules without creating source-code cycles or reporting success prematurely.

## 5. Map Both Sides of a Module: Inbound and Outbound

A module does not operate in a vacuum. For every module, maintain two lists:

- **Inbound:** Who may invoke or consume information exposed by the module? Which actions or queries does the module permit?
- **Outbound:** Which external module contracts does this module reference, why, and what does it do when a target cannot satisfy the request?

### 5.1. Communication Paths Matrix

| Source module | Target module | Contract | Interaction style | Business rationale |
| --- | --- | --- | --- | --- |
| `booking` | `pricing` | `pricing::quotes` | Sync: `quote(...)` | Need price quote before locking request |
| `booking` | `seatallocation` | `seatallocation::holds` | Sync: `hold(...)` | Create booking only when seat hold succeeds |
| `payment` | `booking` | `booking::events` | Listener references `BookingPlaced` | Start payment collection after booking is created |
| `notifications` | `booking` | `booking::events` | Listener references `BookingPlaced` | Send details about the new request |

This matrix is a **Java type dependency graph**, not the entire runtime message-exchange diagram. When `booking` emits `BookingPlaced`, facts travel at runtime to `payment` and `notifications`; yet listeners **import the type** `BookingPlaced`, creating source dependencies from `payment`/`notifications` to `booking`.

### 5.2. A Communication Path Needs More Than a Method Name

Each contract should specify:

| Attribute | Example |
| --- | --- |
| Producer / owner | `seatallocation` |
| Consumer | `booking` |
| Behavior | `hold(HoldSeat)` |
| Input | `showId`, `seatId`, `requestId`, hold duration if business permits |
| Output | `SeatHoldReceipt(holdId, expiresAt)` |
| Valid rejections | Seat missing, seat already held, showtime closed |
| Retry behavior | `requestId` enables duplicate detection per contract |
| Commitment point | Hold record is durably persisted |
| Data owner | `seatallocation`, not `booking` |
| Mandatory tests | Concurrency, rollback, TTL/idempotency, and consumer contracts |

Java signatures do not state all semantics. An API named `hold(...)` that only writes to in-memory state while reporting success can break booking workflows on app restart. Define **what is committed once the method returns**.

## 6. When Synchronous Communication, When Events?

Choose communication channels based on **need for an immediate outcome** and **message semantics**, not merely to reduce import counts.

| Need | Suggested communication | Why |
| --- | --- | --- |
| Booking may proceed only if seat is held | Synchronous command via `SeatHolds` | Outcome is a precondition for the use case |
| Need current price quote for the request | Synchronous query via `PricingQuotes` | Caller needs data at decision time |
| Booking created; Payment begins collection flow | Event `BookingPlaced` if workflow allows asynchrony | Producer does not need to call payment implementation directly |
| Need to send email after booking is created | Public event | Email delivery should not own booking status |
| Booking needs immediate payment result to confirm ticket | Design dedicated orchestration contract/states | Cannot simply swap sync to event and pretend result exists |

### 6.1. Commands, Queries, and Events Say Different Things

**Command:** "Please hold this seat"—the receiver may accept or reject.

**Query:** "What is the quote for this seat tier?"—requests information without implicitly changing state.

**Event:** "A booking request was created"—announces a fact that happened; consumers decide how to react.

Accurate naming reveals ownership. Events named `DoPayment` or `InvokeEmailService` are really action requests disguised as events; distinguish asynchronous commands from domain events during design.

### 6.2. A Module Can Solely Consume Events

`notifications` may need no synchronous named interface for other modules to call. It still has a strong reason to exist if it:

- Owns templates, channel-selection rules, and delivery history;
- Has listeners for meaningful public events;
- Protects duplicate handling and delivery failures;
- Has dedicated tests for content, states, and retries.

Thus, "having no synchronous API" **does not mean** "a useless module". Conversely, a module containing only one utility method imported everywhere rarely deserves to be its own application module.

### 6.3. Communication Never Transfers Ownership

When `booking` calls `seatallocation.hold(...)`, the seat-allocation module must control exclusivity and hold-persistence transactions itself. Callers must never call `findSeat()`, compute availability themselves, and call `saveSeat()` as a caller-driven sequence. That is an **invariant leak** and usually causes race conditions.

Events also do not grant listeners write access to producer data. `payment` receives `BookingPlaced` to begin payment processing, yet must never update the `booking` table with raw SQL or import `BookingRepository`.

## 7. Translating the Module Charter into Package Structure

Under Spring Modulith's common default detection, **direct** sub-packages of the package containing the Spring Boot application class are application modules. Example:

```text
src/main/java/com/example/tickets/
├── TicketsApplication.java                 # @SpringBootApplication
├── booking/                                # application module
│   ├── package-info.java
│   ├── BookingOperations.java              # default API in root package
│   ├── PlaceBooking.java
│   ├── BookingReceipt.java
│   ├── events/
│   │   ├── package-info.java              # @NamedInterface("events")
│   │   └── BookingPlaced.java
│   └── internal/
│       ├── PlaceBookingService.java
│       ├── Booking.java
│       └── BookingRepository.java
├── seatallocation/
│   ├── package-info.java
│   ├── holds/
│   │   ├── package-info.java              # @NamedInterface("holds")
│   │   ├── SeatHolds.java
│   │   ├── HoldSeat.java
│   │   ├── SeatHoldReceipt.java
│   │   └── SeatAlreadyHeld.java
│   └── internal/
│       ├── SeatHoldService.java
│       ├── Seat.java
│       ├── SeatHold.java
│       └── SeatHoldRepository.java
├── pricing/
│   ├── package-info.java
│   ├── quotes/
│   │   ├── package-info.java              # @NamedInterface("quotes")
│   │   ├── PricingQuotes.java
│   │   ├── QuoteSeat.java
│   │   └── SeatPriceQuote.java
│   └── internal/
│       ├── PricingPolicy.java
│       └── PriceRepository.java
├── payment/
│   ├── package-info.java
│   └── internal/
│       ├── BookingPlacedListener.java
│       └── PaymentRepository.java
└── notifications/
    ├── package-info.java
    └── internal/
        ├── BookingPlacedListener.java
        └── EmailTemplateRenderer.java
```

An `internal` package helps readers spot unpublished implementation, yet Spring Modulith does not rely **solely on the literal name `internal`** to identify closed parts. In a default `CLOSED` application module, the root package supplies the default API; unpublished sub-packages are internal unless declared as an appropriate **named interface**.

### 7.1. Do Not Expose Repositories Simply Because Java Allows It

`seatallocation.internal.SeatHoldRepository` may need to be a Java `public` interface so sibling internal packages can access it, yet that **does not make it a module API**. `booking` depends only on `seatallocation.holds.SeatHolds`. `payment` likewise must never use `booking.internal.BookingRepository`.

**Distinction:** Java `public` is language-level visibility; Spring Modulith applies encapsulation rules at the application-module level via architectural verification. This differs from placing each module in a separate process or using JPMS `exports`.

## 8. Designing the Seat-Hold Contract

First, `seatallocation` exposes just the `holds` slice.

In `seatallocation/holds/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("holds")
package com.example.tickets.seatallocation.holds;
```

Business command:

```java
// seatallocation/holds/HoldSeat.java
package com.example.tickets.seatallocation.holds;

import java.util.UUID;

public record HoldSeat(
    UUID showId,
    String seatId,
    UUID requestId
) {
    public HoldSeat {
        if (showId == null || requestId == null ||
            seatId == null || seatId.isBlank()) {
            throw new IllegalArgumentException("Invalid seat hold request");
        }
    }
}
```

Public result:

```java
// seatallocation/holds/SeatHoldReceipt.java
package com.example.tickets.seatallocation.holds;

import java.time.Instant;
import java.util.UUID;

public record SeatHoldReceipt(
    UUID holdId,
    Instant expiresAt
) {}
```

A meaningful business error:

```java
// seatallocation/holds/SeatAlreadyHeld.java
package com.example.tickets.seatallocation.holds;

public class SeatAlreadyHeld extends RuntimeException {
    public SeatAlreadyHeld(String seatId) {
        super("Seat cannot currently be held: " + seatId);
    }
}
```

And the interface:

```java
// seatallocation/holds/SeatHolds.java
package com.example.tickets.seatallocation.holds;

public interface SeatHolds {
    SeatHoldReceipt hold(HoldSeat command);
}
```

This design exposes **the hold behavior**, without exposing `SeatHoldEntity`, `SeatHoldRepository`, or locking algorithms. `requestId` suggests an idempotency key, yet **having that field alone does not guarantee idempotency**: the module must persist and verify the relationship between `requestId`, request payload, and previous receipt.

### 8.1. Contract Policies Must Be Explicit

The specification of `SeatHolds.hold(...)` should answer:

1. For a seat already under an active hold, when is `SeatAlreadyHeld` thrown?
2. When an earlier `requestId` is retried with the same payload, is the same receipt returned?
3. How is reusing the same `requestId` with a different seat rejected?
4. What exact timestamp is `expiresAt`, and can holds be extended?
5. If the database times out before the caller receives the result, can the caller safely query or retry?
6. How long can a seat remain held by an unpaid booking?

These are **the module's promises**. Whether you use optimistic locking, conditional SQL updates, or a hold table is an **implementation detail** free to evolve inside.

### 8.2. Inside the Invariant-Owning Module

The snippet below depicts responsibility structure, **not a complete concurrency implementation**:

```java
// seatallocation/internal/SeatHoldService.java
package com.example.tickets.seatallocation.internal;

import com.example.tickets.seatallocation.holds.HoldSeat;
import com.example.tickets.seatallocation.holds.SeatHoldReceipt;
import com.example.tickets.seatallocation.holds.SeatHolds;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class SeatHoldService implements SeatHolds {

    private final SeatHoldRepository holds;

    SeatHoldService(SeatHoldRepository holds) {
        this.holds = holds;
    }

    @Override
    @Transactional
    public SeatHoldReceipt hold(HoldSeat command) {
        // 1. Look up existing receipt by requestId if request was already processed.
        // 2. Check/save hold using concurrency-safe operation.
        // 3. Return receipt only when persistence succeeds.
        return holds.holdAtomically(command);
    }
}
```

`SeatHoldRepository` and `holdAtomically(...)` here are **assumed internal ports**, not yet implemented. The code cannot run until ports, adapters, and schema are implemented. The real database must prevent two concurrent requests from accepting the same seat, e.g., via constraints and conditional operations/locking fitting the storage model and expiration rules. Test against real mechanisms—never mock the repository alone to claim the invariant holds.

## 9. Designing Public Contracts from the Booking Module

`booking` exposes its default API in the root package:

```java
// booking/PlaceBooking.java
package com.example.tickets.booking;

import java.util.UUID;

public record PlaceBooking(
    UUID showId,
    String seatId,
    UUID requestId
) {}
```

```java
// booking/BookingReceipt.java
package com.example.tickets.booking;

import java.util.UUID;

public record BookingReceipt(
    UUID bookingId,
    String status
) {}
```

```java
// booking/BookingOperations.java
package com.example.tickets.booking;

public interface BookingOperations {
    BookingReceipt place(PlaceBooking command);
}
```

Choosing `status = "PENDING_PAYMENT"` is a **specific business commitment**: the booking has been persisted under agreed conditions, while payment has not completed. In a real system, tightly define states and transitions using appropriate enums/value objects where needed.

### 9.1. Internal Application Coordinates Through Contracts

```java
// booking/internal/PlaceBookingService.java
package com.example.tickets.booking.internal;

import com.example.tickets.booking.BookingOperations;
import com.example.tickets.booking.BookingReceipt;
import com.example.tickets.booking.PlaceBooking;
import com.example.tickets.seatallocation.holds.HoldSeat;
import com.example.tickets.seatallocation.holds.SeatHolds;
import com.example.tickets.pricing.quotes.PricingQuotes;
import com.example.tickets.pricing.quotes.QuoteSeat;
import org.springframework.stereotype.Service;

@Service
class PlaceBookingService implements BookingOperations {

    private final SeatHolds seats;
    private final PricingQuotes prices;
    private final BookingRepository bookings;

    PlaceBookingService(
        SeatHolds seats,
        PricingQuotes prices,
        BookingRepository bookings
    ) {
        this.seats = seats;
        this.prices = prices;
        this.bookings = bookings;
    }

    @Override
    public BookingReceipt place(PlaceBooking command) {
        var quote = prices.quote(new QuoteSeat(
            command.showId(), command.seatId()
        ));
        var hold = seats.hold(new HoldSeat(
            command.showId(), command.seatId(), command.requestId()
        ));

        // Persist booking using the agreed quote and hold receipt.
        // Define transaction/compensation, deduplication, and event publication.
        return bookings.createPendingPayment(command, quote, hold);
    }
}
```

`PricingQuotes`, `QuoteSeat`, and `BookingRepository` are **assumed contracts/ports** to be filled in per the package tree above; the snippet only illustrates Booking calling the right responsible APIs. It does not yet implement transactions, event publishing, or error handling, so do not treat it as a complete runnable use case.

`BookingRepository` belongs to `booking.internal`; Payment must never import it to "mark paid". If payment outcomes need to flow back to Booking, design another relationship and contract with a sound dependency graph, rather than reversing edges arbitrarily and creating cycles.

### 9.2. Events Are Intentional Outbound Paths

Create `booking/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.tickets.booking.events;
```

```java
// booking/events/BookingPlaced.java
package com.example.tickets.booking.events;

import java.util.UUID;

public record BookingPlaced(
    UUID bookingId,
    UUID showId
) {}
```

`BookingPlaced` should only be published **when Booking truly reaches the state the event describes**. If handled inside a transaction, understand publication/listener timing and rollback impact. If listeners run asynchronously, consumers must handle duplicate messages, errors, and retries.

Never publish the entire `BookingEntity` in the payload just so other modules can "grab whatever they want". If a consumer needs new data, review public contract changes for ownership, schema compatibility, and access permissions.

## 10. Specifying Dependency Paths with Spring Modulith

First, `pricing` exposes named interface `quotes`:

```java
// pricing/quotes/package-info.java
@org.springframework.modulith.NamedInterface("quotes")
package com.example.tickets.pricing.quotes;
```

With `seatallocation::holds` and `pricing::quotes` published, `booking/package-info.java` can declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "seatallocation::holds",
        "pricing::quotes"
    }
)
package com.example.tickets.booking;
```

`payment` and `notifications` only need to reference `BookingPlaced` in this example design:

```java
// payment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "booking::events"
)
package com.example.tickets.payment;
```

```java
// notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "booking::events"
)
package com.example.tickets.notifications;
```

**`module::namedInterface`** consists of an application module identifier and a published interface name. It is not a Java package FQCN. If Payment legitimately needs to depend on another module, review and extend the list **per concrete use case**, never hiding imports or granting universal access by default.

### 10.1. Acyclic Source-Code Graph

```mermaid
flowchart LR
    B["booking"] -->|"quotes"| P["pricing"]
    B -->|"holds"| S["seatallocation"]
    M["payment"] -->|"events"| B
    N["notifications"] -->|"events"| B
```

This shows **type reference directions**, since `payment` imports `booking.events.BookingPlaced`. When events fire at runtime, they flow from Booking to Payment's listener—a direction **opposite** to source-code dependency direction.

If `booking` later imports `payment.internal.PaymentService` directly, the design both breaches internals and risks creating a `booking → payment → booking` cycle. Clarify who owns the payment workflow, whether sync or async feedback is required, and how contracts can be structured without cycles.

### 10.2. Valid Access Matrix

| Caller | Target type | Assessment | Why |
| --- | --- | --- | --- |
| `booking` | `seatallocation.holds.SeatHolds` | Valid | Published and permitted named interface |
| `booking` | `pricing.quotes.PricingQuotes` | Valid | Quote API matching responsibility |
| `booking` | `seatallocation.internal.SeatHoldRepository` | Invalid | Intrudes on another module's implementation/persistence |
| `booking` | `pricing.internal.PricingPolicy` | Invalid | Caller grabs internal pricing rules directly |
| `payment` | `booking.events.BookingPlaced` | Valid | Published event contract |
| `payment` | `booking.internal.BookingRepository` | Invalid | Violates ownership and module API |
| `notifications` | `booking.events.BookingPlaced` | Valid | Uses declared contract properly |

In Spring Modulith, the root package of a `CLOSED` module forms the default API surface; sub-packages are exposed only intentionally through matching named interfaces. `allowedDependencies` restricts **which modules/interfaces a caller may depend on**; it does not create beans, REST endpoints, or user security permissions.

## 11. Responsibilities Are Tested When Failures Occur

A neat diagram can fail in production if error ownership across modules is unclear. Consider the booking steps: quote, hold seat, save booking, publish event.

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Booking
    participant P as Pricing
    participant S as SeatAllocation
    participant DB as Booking DB
    C->>B: place(request)
    B->>P: quote(showId, seatId)
    P-->>B: quote
    B->>S: hold(showId, seatId, requestId)
    alt Seat already held
        S-->>B: SeatAlreadyHeld
        B-->>C: Meaningful rejection
    else Seat held successfully
        S-->>B: holdReceipt
        B->>DB: save booking PENDING_PAYMENT
        DB-->>B: bookingId
        B-->>C: BookingReceipt
    end
```

The diagram shows only the **intended flow**. It does not automatically guarantee that saving the hold and saving the booking share one transaction or that events fire post-commit. Solve that explicitly via transaction policies and data design.

### 11.1. Error and Owner Matrix

| Failure | Who owns the rule? | What must Booking do? | Focus test |
| --- | --- | --- | --- |
| Seat is already held | `seatallocation` | Do not confirm booking; return business error | Seat-hold module test |
| Price quote expired | `pricing` | Request fresh quote or reject per contract | Pricing contract test |
| Seat held, yet saving booking fails | Booking workflow plus SeatAllocation contract | Roll back if same transaction, or compensate by releasing seat | Integration / transaction test |
| Duplicate `place(...)` calls on timeout | Booking and SeatAllocation per respective IDs | Never create duplicate bookings/holds beyond contract | Idempotency test |
| Payment listener fails | `payment` | Do not assume payment succeeded; manage retries/status | Event / integration test |
| Email fails to send | `notifications` | Retry/reconcile notifications; never edit booking without authority | Listener test |

Failures do not void ownership: `booking` must never run `UPDATE seat_holds` itself, and Payment must never edit `booking` directly for a quick fix. If compensation is needed, expose a **release-seat command** owned by SeatAllocation.

### 11.2. Transaction Boundaries Do Not Follow Package Boundaries Automatically

In a modular monolith sharing a single datasource, one Spring transaction can span operations across multiple modules when all calls and resources genuinely join that transaction. Yet with brokers, HTTP, or multiple datasources, `@Transactional` does not provide cross-system atomicity automatically.

Decide explicitly:

- Under which conditions is `BookingReceipt` considered successful?
- On success, which data is durably persisted?
- When a step fails, who rolls back or compensates?
- Which events must only be processed post-commit?
- If connection drops after commit yet before returning the response, can the caller retry safely?

**Clear communication covers both the success path and failure paths**, not merely Java interfaces.

## 12. Encoding Rules into `ApplicationModules.verify()`

Create a JUnit 5 test in the application's root package:

```java
// src/test/java/com/example/tickets/ModularityTests.java
package com.example.tickets;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleDependenciesRespectTheirContracts() {
        ApplicationModules.of(TicketsApplication.class).verify();
    }
}
```

When Spring Modulith detects modules properly and applies encapsulation rules as designed, `verify()` checks typical architectural violations:

1. **Cyclic dependencies** between application modules.
2. **References into internals** of another `CLOSED` module.
3. **Dependencies outside** the declared `allowedDependencies` list.

### 12.1. Intentionally Introducing an Invalid Dependency

Suppose `SeatHoldRepository` is declared Java `public` and a caller in Booking uses it:

```java
// booking/internal/WrongBookingDependency.java
package com.example.tickets.booking.internal;

import com.example.tickets.seatallocation.internal.SeatHoldRepository;

class WrongBookingDependency {
    private final SeatHoldRepository holds;

    WrongBookingDependency(SeatHoldRepository holds) {
        this.holds = holds;
    }
}
```

This is a **real type relationship** (field/constructor), not an unused import. The code compiles if Java visibility allows, yet violates `seatallocation`'s closed encapsulation and `booking → seatallocation::holds`. `ApplicationModules.verify()` must catch this flawed dependency.

Fix it by depending on `SeatHolds` and letting SeatAllocation manage `SeatHoldRepository` itself. Never switch the module to `OPEN` or expose `internal` merely to turn tests green.

### 12.2. Critical Limitations of Verification

`verify()` **does not prove a module has a sound reason to exist**. For example, a `helpers` module holding only utilities with an acyclic dependency graph can still pass structural checks. Nor does the tool know whether seats stay exclusive under heavy load, whether expiration rules match business policy, or whether a listener sends two emails on duplicate events.

Therefore, combine **module charter + responsibility review + behavioral tests**. `ApplicationModules.verify()` guards **boundaries the team defined**, rather than discovering bounded contexts itself or replacing the designer.

## 13. Testing a Module Through Its Public Contracts

`@ApplicationModuleTest` boots a test context scoped to an application module, letting you observe the module as a unit with its own behavior.

### 13.1. Testing `seatallocation` Where the Invariant Lives

```java
// src/test/java/com/example/tickets/seatallocation/SeatAllocationModuleTests.java
package com.example.tickets.seatallocation;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.tickets.seatallocation.holds.HoldSeat;
import com.example.tickets.seatallocation.holds.SeatHolds;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class SeatAllocationModuleTests {

    @Autowired SeatHolds seats;

    @Test
    void holdReturnsReceiptForAvailableSeat() {
        // Fixture: create available seat A-01 for the selected show.
        UUID showId = UUID.fromString(
            "00000000-0000-0000-0000-000000000001"
        );
        var receipt = seats.hold(
            new HoldSeat(showId, "A-01", UUID.randomUUID())
        );

        assertThat(receipt.holdId()).isNotNull();
        assertThat(receipt.expiresAt()).isNotNull();
    }
}
```

This is a **test skeleton with assertions**; it will not run until the project supplies repositories, database, seat `A-01` data, and a `SeatHolds` implementation. Even more critical tests to add are **two parallel requests for the same seat** where at most one succeeds, idempotency, expiration, and rollbacks. Those commitments distinguish SeatAllocation from a simple helper.

### 13.2. Testing Booking with Direct Dependencies

```java
// src/test/java/com/example/tickets/booking/BookingModuleTests.java
package com.example.tickets.booking;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class BookingModuleTests {

    @Test
    void placeBookingUsesPublishedPricingAndSeatContracts() {
        // Arrange: create show/seat, valid price, and booking data.
        // Act: invoke BookingOperations.place(...).
        // Assert: booking is PENDING_PAYMENT, price/hold are right,
        //         no booking is created when SeatHolds rejects.
    }
}
```

`DIRECT_DEPENDENCIES` fits when the test needs Booking along with its direct dependency modules. Use `STANDALONE` with test doubles for `SeatHolds`/`PricingQuotes` when isolating orchestration, or `ALL_DEPENDENCIES` when transitive dependencies are genuinely needed. A test body containing only comments **is not yet a completed behavioral test**; supply concrete fixtures and assertions.

### 13.3. Testing by Owner and by Communication Path

| Test | Location or scope | What must be proven |
| --- | --- | --- |
| `hold` rejects an already held seat | SeatAllocation module | Invariant owned by SeatAllocation |
| Two concurrent requests hold the same seat | SeatAllocation + real/suitable database | Never accepts two conflicting holds |
| Booking handles `SeatAlreadyHeld` | Booking module, test doubles allowed | Caller does not create invalid bookings |
| Booking collaborates properly with Pricing/SeatAllocation | Module / integration test | Accurate exchanged data, errors, transactions |
| `BookingPlaced` published with right payload | Booking module / event test | Event reflects committed state |
| Payment receives duplicate `BookingPlaced` | Payment + event/integration test | Never creates duplicate collection requests |
| Swapping persistence adapter while keeping API | Module + database test | Consumers stay decoupled from implementation |

A module can pass standalone tests yet fail when collaborating; hence **two levels** are needed: behavior inside modules and contracts between modules.

## 14. Events and Databases Are Communication Paths Too

### 14.1. Public Events Are Contracts, Not Entity Logs

A Payment listener may consume:

```java
// payment/internal/BookingPlacedListener.java
package com.example.tickets.payment.internal;

import com.example.tickets.booking.events.BookingPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class BookingPlacedListener {

    @ApplicationModuleListener
    void on(BookingPlaced event) {
        // Check idempotency by bookingId/eventId per contract.
        // Record payment collection request owned by Payment.
    }
}
```

The design core is not the listener annotation, but **event meaning, payload, emission timing, duplicate handling, and side-effect ownership**. `@ApplicationModuleListener` supports Spring Modulith's module listener model, yet does not automatically deliver business "exactly-once" guarantees. Verify transaction configuration, publication registry/retry, and database behavior for your version.

### 14.2. Hidden Dependencies Through the Database

A Booking class might avoid importing `SeatHoldRepository` yet execute SQL:

```sql
-- Anti-pattern: Booking directly modifies seat-hold data belonging to another module.
UPDATE seat_hold
SET expires_at = :new_expiry
WHERE hold_id = :hold_id;
```

The dependency still exists even though `ApplicationModules.verify()` cannot see it in the Java type graph. This breaks ownership: whenever SeatAllocation changes schema or TTL, Booking can break.

The fix is turning "extend seat hold" into a public business command if genuinely needed, e.g., `SeatHolds.extend(...)` with clear rules. Add **SQL reviews, database permissions, integration tests, and schema governance** to guard boundaries that type checks cannot cover.

### 14.3. Infrastructure Dependencies Do Not Vanish Inside the Right Package

If `pricing` calls an external pricing service over HTTP, `pricing` remains responsible for timeouts, stale-data tolerance, and retry rules. Placing the client under `pricing.internal` stops SDKs from leaking to consumers; it does not eliminate runtime coupling to the external system.

Document critical external dependencies in the module charter or integration diagrams, even when they do **not** appear as cross-module Java imports.

## 15. CI Quality Gates: Protecting Design Across Every Change

If invalid dependencies are caught only in manual code reviews, they easily return within months. Turn verifiable boundaries into mandatory gates:

```text
Pull request
   |
   +-- Compile and unit tests
   |       |
   |       +-- ModularityTests / ApplicationModules.verify()
   |               -> no cycles, no internal imports,
   |                  no exceeding allowedDependencies
   |
   +-- @ApplicationModuleTest
   |       -> behavior through each module's contracts
   |
   +-- Database / transaction / concurrency tests
   |       -> protects invariants in data-owning modules
   |
   +-- Event / contract / integration tests
   |       -> payloads, retries, idempotency, cross-module errors
   |
   +-- Review module charter when adding modules or contracts
   |
   +-- All mandatory gates pass -> eligible for review/merge
```

For Maven projects, `./mvnw -B test` can run JUnit including `ModularityTests` when configured properly; Gradle projects use the matching test task. Suites needing live databases/brokers can run in separate stages. **Do not stop at creating test files:** ensure the test runner discovers them, CI executes them, and failures block merges.

### 15.1. What Should Be Reviewed When a Pull Request Changes Modules?

| Change | Mandatory question | Verification |
| --- | --- | --- |
| Create new module | Which capability would disappear if it didn't exist? | Module charter and use cases |
| Expose new interface | Which consumer needs it, and why don't existing APIs fit? | Public surface review, contract tests |
| Add `allowedDependencies` | Is the new edge valid and cycle-free? | `ApplicationModules.verify()` |
| Add event | Which fact does the event reflect, and when is it emitted? | Event / transaction tests |
| Move repository | Who owns the data and invariants afterward? | Module / database tests |
| Switch module to `OPEN` | Is this a time-boxed migration exception? | Debt inventory and closing criteria |
| Change public DTO | Does it break consumers or stored schemas? | Consumer contract and integration tests |

### 15.2. Watching for Signs Boundaries No Longer Fit

Across subsequent development cycles, monitor:

- Does an internal change in SeatAllocation force sweeping edits in Booking?
- Are modules starting to import each other's helpers or repositories?
- Has any module lost clear capability and turned into a mere call-forwarder?
- Are two modules updating the same state because nobody owns it?
- Is the dependency graph gaining cycles or turning one module into a hub without business reason?
- Do tests for one module have to boot nearly the entire app due to unwieldy dependencies?

These signs trigger boundary reviews. **Do not optimize for fewer graph edges at all costs**: an edge backed by a clear use case and stable contract is normal in a modular monolith.

## 16. When Should You Merge, Split, or Delete a Module?

There is no rule like "one module per entity" or "exactly one interface per module". Weigh:

| Situation | Decision to consider | Reason |
| --- | --- | --- |
| Two modules always mutate one invariant and reach into each other's internals | **Merge or redefine ownership** | Likely splitting one aggregate/rule set |
| One big package mixes pricing, stock, payments, and email | **Split by decision authority** | Multiple reasons to change and independent data |
| `shared-utils` holds only a few helpers | **Move into appropriate internal packages** or an intentional platform library | Insufficient reason to be a business module |
| Module only consumes events and sends notices | **Can stay separate** | Distinct capability/ownership and error handling despite no sync API |
| Medium module has many classes serving one capability | **Can stay together** | Cohesion matters more than file count |
| One module serves two APIs to distinct consumers | **Can use multiple named interfaces** | Group contracts by need without necessarily splitting the module |
| New module merely wraps calls to another module's service | **Re-examine its reason to exist** | Without its own decisions or promises, it may be redundant |

### 16.1. Pass-Through Modules Are Often a Warning Sign

For example, `seat-service-facade` merely executes `return seatallocation.hold(...)`, owning no rules, managing no independent contracts, and serving no separate consumers. Making it a **peer application module** adds needless graph complexity.

By contrast, an internal **adapter** or Anti-Corruption Layer inside Booking that translates a provider's model into Booking's model can be completely justified. Its value lies in protecting **semantics and stability**, not merely forwarding methods.

### 16.2. Foundational Modules Still Need Charters

An `audit` module can exist for recording immutable audit trails for compliance and incident investigation. An `identity` module can manage accounts and permissions. These may be supporting rather than core capabilities, yet still need clear APIs, ownership, failure semantics, and tests.

Never apply a rigid rule like "only revenue-generating modules are valid". Ask whether the module holds **independent protectable commitments** and **reduces cascading coupling**.

## 17. Roadmap to Fix an Application with Ambiguous Modules

Suppose a legacy app contains:

```text
com.example.tickets/
├── services/
│   ├── BookingService.java
│   ├── SeatService.java
│   ├── PricingService.java
│   └── EmailService.java
├── repositories/
│   ├── BookingRepository.java
│   ├── SeatRepository.java
│   └── PriceRepository.java
└── events/
    ├── BookingSaved.java
    └── EmailRequested.java
```

Do not simply rename `services` to `business`. Follow a controlled roadmap:

1. **Map use cases:** create/cancel booking, hold/release seat, quote price, collect payment, send notice.
2. **Draft candidate charters:** who owns rules, data, and what is forbidden?
3. **Inventory callers:** which classes currently use another group's repositories or persistence types?
4. **Design communication paths:** commands/queries/events; decide commitment points and error handling.
5. **Migrate vertical slices:** move a capability's services, domain, and repositories into one module; never bulk-move without tests.
6. **Expose small APIs:** named interfaces or root packages; migrate callers off implementation details.
7. **Add dependency rules:** `allowedDependencies`, `ApplicationModules.verify()`, and contract tests.
8. **Verify behavior:** database, transactions, events, concurrency, and integration flows.
9. **Delete legacy paths:** remove cross-repository imports; update charters and quality gates.

If a transition phase needs `OPEN` modules, document **exceptions, remaining dependent consumers, deadlines, and criteria to return to `CLOSED`**. Turning `OPEN` on every module to silence architectural errors is not finishing the refactor.

## 18. Practice Exercise: Eliminating an "Everything Module"

You join an equipment-rental project. Currently a `rentalmanagement` module holds:

```text
rentalmanagement/
├── RentalService.java
├── DeviceStockRepository.java
├── RentalAgreementRepository.java
├── PriceCalculator.java
├── PaymentGatewayClient.java
├── EmailSender.java
└── RentalLifecycleListener.java
```

Business requirements:

- Two customers cannot rent the same physical device during overlapping periods.
- Rental rates depend on device category and discount policies, which evolve independently.
- Rental agreements transition across `REQUESTED`, `ACTIVE`, `CANCELLED`, and `RETURNED`.
- Once a rental agreement is created, billing can process the security deposit.
- Email is solely a notification channel; email delivery failure does not mean the rental agreement ceases to exist.

### 18.1. Tasks

1. Propose at least **three application modules**, each with a clear reason to exist, ownership, and invariants.
2. Write a **short module charter** for the device-availability module, including what it does not own.
3. List inbound/outbound communication for the rental-agreement module.
4. Identify two synchronous relationships and one event relationship; explain why each fits.
5. Create a named interface and declare `allowedDependencies` for the calling module.
6. Name two invalid dependencies detectable by `ApplicationModules.verify()` and one hidden database dependency it might miss.
7. Propose concurrent device-reservation tests, agreement-state tests, deposit-event tests, and CI gates.

### 18.2. Reference Hints

One way to split:

| Module | Responsibility | Contracts |
| --- | --- | --- |
| `rentals` | Agreement lifecycle and rental commitments | `RentalOperations`, `rentals::events` |
| `deviceavailability` | Time-interval device reservations, conflict prevention | `deviceavailability::reservations` |
| `rentalpricing` | Pricing policies and rental quotes | `rentalpricing::quotes` |
| `deposits` | Deposit capture/refund requests, idempotency | Can consume `rentals::events` |
| `messaging` | Templates, sending, and notification retries | Can consume `rentals::events` |

Charter for `deviceavailability`: owns available devices and reservation intervals, protects the invariant "no device has two accepted reservation holds for overlapping intervals", and exposes `reserve(deviceId, period, requestId)`. It does **not** calculate total rental cost or track whether the agreement was paid.

`rentals` calls `rentalpricing::quotes` and `deviceavailability::reservations` to obtain required outcomes before creating an agreement per policy. Once created, `deposits` can consume `RentalRequested` to process the deposit, and `messaging` can send notifications.

Example declarations:

```java
// deviceavailability/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.rental.deviceavailability.reservations;
```

```java
// rentals/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "deviceavailability::reservations",
        "rentalpricing::quotes"
    }
)
package com.example.rental.rentals;
```

When `deposits` only consumes events, it can use `allowedDependencies = "rentals::events"` provided `rentals.events` publishes the corresponding named interface. Never let `rentals` import `deposits.internal.PaymentGatewayClient`, as that invites cycles with Deposits' listener and leaks payment details.

Two structural violations: `rentals` imports `deviceavailability.internal.DeviceStockRepository`, or `messaging` imports `rentals.internal.RentalAgreementRepository`. A hidden dependency would be Rentals running SQL directly updating the device-reservation table; Java type checks may miss that. Require `ApplicationModules.verify()`, concurrency tests with two competing requests for one device, transaction/compensation tests, duplicate event tests, and data integration tests.

### 18.3. Challenge Questions

- If `rentalpricing` currently has one tiny calculation function that rarely changes and has no external consumers, must it be an independent module? **No**; it can start in `rentals.internal.pricing` and split out when justified.
- If `messaging` only listens to events and offers no synchronous commands, does it lose its reason to exist? **No**, provided it owns delivery/retry rules and has tests.
- If Rentals needs to record that a deposit was paid, should it call `deposits.internal` directly? **No**; design an appropriate contract or workflow without creating a dependency cycle.
- If `verify()` passes, is a device guaranteed never to be double-booked? **No**; invariants must be verified with database/concurrency tests.

## 19. Checklist Before Accepting a New Module

- [ ] The module's **reason to exist** can be described as a capability, not merely a group of classes or frameworks.
- [ ] Decisions, data or policies, and critical invariants have clear ownership.
- [ ] What the module is **not** responsible for is explicitly understood.
- [ ] Inbound contracts are clear: which consumers may call commands, run queries, or reference events?
- [ ] Outbound contracts are clear: what must this module depend on and for which use cases?
- [ ] Commitment points, business errors, timeouts, retries, and idempotency are defined where needed.
- [ ] Sync vs. event communication was chosen by semantics, not merely to reduce imports or fake asynchrony.
- [ ] Root-package APIs or named interfaces are exposed intentionally.
- [ ] Repositories, entities, adapters, and algorithms stay in internal packages.
- [ ] `allowedDependencies` accurately reflects valid edges and introduces no cycles.
- [ ] Other modules never import `internal` or mutate tables owned by this module.
- [ ] `ApplicationModules.verify()` runs in CI and fails when invalid dependencies appear.
- [ ] `@ApplicationModuleTest` tests behavior through contracts; database/concurrency tests guard invariants.
- [ ] Event/integration tests protect payloads, states, failures, and side effects under duplicate delivery.
- [ ] When design evolves, the module charter and communication diagrams are reviewed and updated.

**Key takeaway:** An application module worth keeping must have a **verifiable reason to exist** and **intentional communication paths**. Modules protect their own decisions; other modules merely request behaviors or consume published facts. Spring Modulith turns that policy into dependency verification runnable in CI, while module, database, and event tests prove business commitments actually hold.
