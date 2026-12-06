# Revalidating Business Rules at Final Confirmation

In the **Data Validation** chapter, this lesson explains why an application must re-verify business rules right when the user confirms the final step of a Spring Web Flow journey. Earlier steps may have checked formats, required fields, selections, and initial conditions. Yet while the user reviews details or waits to confirm, system state can still change.

With the **SPRING_WEB_FLOW** module, states, events, transitions, and subflows model multi-step journeys; form binding and validation gather input. The final confirmation step must ensure data remains valid, the user still has permission, resources remain available, and the operation is recorded at most once. This is the boundary between user-entered data and an accepted business state change.

## 1. Why aren't checks on earlier steps enough?

Suppose a user books a seat for a trip. On the selection step, the system shows 3 seats remaining at a price of 1,200,000 VND. The user advances to the review screen and leaves the tab open for a few minutes. Meanwhile, someone else may book the last seat, the price may change, a promotion may expire, or the user's permissions may be revoked.

Earlier validation results reflect data only at the time they ran. They do not guarantee those conditions still hold at confirmation time. If the application blindly trusts values kept in the form or `flowScope`, it can overbook inventory, miscalculate prices, or accept an action that is no longer permitted.

This is the **time-of-check to time-of-use (TOCTOU)** problem: a condition is checked at one moment, while the resource is consumed at another. The longer the gap between those moments, the greater the chance data has changed.

## 2. Distinguishing form validation from final business checks

Form validation typically verifies whether user-entered data is well-formed and complete. Final business checks verify whether the operation is still permitted under current system state.

| Check type | Question to answer | Example |
|---|---|---|
| Type and format | Can the value be converted and formatted properly? | Valid date, integer quantity. |
| Form validation | Are required fields and limits met? | Recipient name non-blank, note within length limit. |
| Business rules | Does the data satisfy business conditions? | Quantity within limit, departure date still open for sale. |
| Authorization | Can the current user confirm this resource? | User is permitted to book or modify this record. |
| Concurrency check | Does the condition still hold when persisting? | Inventory remains sufficient during the update transaction. |
| Idempotency | Will a duplicate request create a second side effect? | Double-clicking does not create two orders. |

These layers complement one another. `@NotNull`, `@Size`, or a flow validator cannot prove inventory remains available. Checking permissions when opening a flow does not replace checking permissions at confirmation. Even a query showing "seats available" does not guarantee two concurrent requests can both claim the same seat.

## 3. Using the review screen as the intent confirmation point

In a multi-step flow, the review screen lets the user inspect details and submit a final event, such as `confirm`. This event expresses intent to execute the business operation. Upon receiving it, the flow invokes the confirmation service; the service reloads authoritative data and runs checks inside a transaction.

```mermaid
flowchart TD
    A["User completes form"] --> B["Input validation"]
    B --> C["Review screen"]
    C --> D["User sends confirm event"]
    D --> E["Service opens transaction"]
    E --> F["Reload resources and check permissions"]
    F --> G["Check status, limits, and deadlines"]
    G --> H["Recalculate price and check inventory"]
    H --> I{"Conditions still valid?"}
    I -- "No" --> J["Return error or ask to re-review"]
    I -- "Yes" --> K["Record using concurrency-safe mechanism"]
    K --> L["Persist result and duplicate-prevention key"]
    L --> M["End flow / show confirmation"]
```

Never perform data writes merely because the user opened or rendered the review screen. Summary rendering can repeat multiple times; creating orders, reserving seats, charging payment, or issuing tickets must be bound to an explicit confirmation event.

## 4. Placing the final check in the business service

The flow should orchestrate states and events. Final rules belong in the service/domain layer so every call path is protected, including direct requests or calls from another flow.

The flow XML below calls the service when the user sends `confirm`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="bookingId" type="java.util.UUID" required="true"/>

    <on-start>
        <evaluate expression="confirmationKeyFactory.create()"
                  result="flowScope.confirmationKey"/>
    </on-start>

<view-state id="review" view="booking/review">
    <transition on="back" to="editBooking"/>
    <transition on="confirm" to="confirmBooking"/>
</view-state>

<action-state id="confirmBooking">
    <evaluate expression="bookingConfirmationService.confirm(flowScope.bookingId, currentActor.userId, flowScope.acceptedQuoteVersion, flowScope.confirmationKey)"
              result="flowScope.confirmation"/>
    <transition on="success" to="confirmationDecision"/>
</action-state>

<decision-state id="confirmationDecision">
    <if test="flowScope.confirmation.reconfirmationRequired"
        then="reviewChanged" else="completed"/>
</decision-state>

<view-state id="reviewChanged" view="booking/review-changed">
    <on-entry>
        <evaluate expression="confirmationKeyFactory.create()"
                  result="flowScope.confirmationKey"/>
    </on-entry>
    <transition on="confirm" to="confirmBooking"/>
</view-state>

<end-state id="completed" view="booking/confirmation"/>
<end-state id="bookingExpired" view="booking/expired"/>
<end-state id="bookingUnavailable" view="booking/unavailable"/>
<end-state id="accessDenied" view="booking/access-denied"/>

<global-transitions>
    <transition on-exception="com.example.booking.BookingExpiredException"
                to="bookingExpired"/>
    <transition on-exception="com.example.booking.BookingUnavailableException"
                to="bookingUnavailable"/>
    <transition on-exception="org.springframework.security.access.AccessDeniedException"
                to="accessDenied"/>
</global-transitions>
</flow>
```

This XML illustrates a flow accepting `bookingId`, generating a `confirmationKey` server-side, and invoking the service on `confirm`. `currentActor.userId` must come from the authenticated principal, never from browser input. `acceptedQuoteVersion` is the quote version the user accepted; the service must look up and verify that version on the server rather than trusting a monetary amount sent by the browser. Never rely on totals, owners, or statuses sent from the browser. If the user must accept an updated quote, render the new quote and version, wait for an explicit confirm event, and generate a new confirmation key for confirming the new terms.

For scenarios needing a "price changed, please review" response, the service can return a categorized outcome so the flow routes to an updated review screen. For unrecoverable failures like expiration or sold-out inventory, map business exceptions to explanatory end states. Never swallow exceptions and transition to a success end-state.

## 5. Rules to revalidate

Exact checks depend on the domain, and commonly include:

| Category | Check at confirmation time |
|---|---|
| Identity and permissions | The current actor is still signed in and authorized to act on this exact resource. |
| Record status | The record is still in a confirmable state; not cancelled, closed, or confirmed by another request. |
| Expiration | Booking session, quote, promo code, or hold window has not expired. |
| Resources | Quantities, seats, limits, or quotas remain sufficient. |
| Pricing and promotions | Prices are recalculated from server data; promotions still apply within limits. |
| Data relationships | Account, address, delivery method, or linked objects remain valid. |
| State transition rules | The actor is permitted to execute this transition under the domain state machine. |
| Duplicate prevention | Replaying the same confirmation request does not create extra orders, transactions, or notifications. |

Verify conditions that carry real business meaning. For instance, if price is locked by a time-limited quote, the service should verify the quote is still valid rather than arbitrarily changing prices. If the price changed, require the user to accept the new amount before charging.

## 6. Reloading authoritative data instead of trusting the flow model

`flowScope` is useful for retaining data across states, yet it can become stale. Store identifiers and necessary user choices in the flow, then reload entities or authoritative data from repositories/services upon confirmation.

For example, the form can hold `bookingId`, dates, and user selections. On confirmation, the service loads the booking from the database, verifies the actor, fetches current pricing, and checks seat availability. Fields like `ownerId`, `status`, `unitPrice`, or `availableQuantity` should never be treated as authoritative just because they appear in a form.

```java
import java.util.UUID;

public record BookingConfirmationCommand(
        UUID bookingId,
        long acceptedQuoteVersion,
        UUID confirmationKey,
        String selectedOptionId) {
}
```

The command contains only data needed to express confirmation intent. The actor should come from the server-side authenticated principal or be passed from a trusted source. Never place an `actorId` from a hidden field into the command and use it to make authorization decisions.

## 7. Validating and persisting within a transaction

To close the gap between checking and persisting, place state reads, condition checks, and data updates inside a single appropriate transaction. Locking strategy depends on your data model and contention level.

The service below provides an implementation skeleton for booking confirmation:

```java
import java.time.Clock;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookingConfirmationService {

    private final BookingRepository bookingRepository;
    private final BookingAccessPolicy accessPolicy;
    private final AvailabilityService availabilityService;
    private final PricingService pricingService;
    private final ConfirmationRepository confirmationRepository;
    private final Clock clock;

    public BookingConfirmationService(
            BookingRepository bookingRepository,
            BookingAccessPolicy accessPolicy,
            AvailabilityService availabilityService,
            PricingService pricingService,
            ConfirmationRepository confirmationRepository,
            Clock clock) {
        this.bookingRepository = bookingRepository;
        this.accessPolicy = accessPolicy;
        this.availabilityService = availabilityService;
        this.pricingService = pricingService;
        this.confirmationRepository = confirmationRepository;
        this.clock = clock;
    }

    @Transactional
    public ConfirmationResult confirm(
            BookingConfirmationCommand command, String actorId) {

        var booking = bookingRepository.findByIdForUpdate(command.bookingId())
                .orElseThrow(BookingNotFoundException::new);

        accessPolicy.assertCanConfirm(actorId, booking);

        var previous = confirmationRepository.findByConfirmationKey(
                command.confirmationKey());
        if (previous.isPresent()) {
            if (!previous.get().belongsTo(booking.id())) {
                throw new InvalidConfirmationKeyException();
            }
            return ConfirmationResult.alreadyConfirmed(previous.get());
        }

        booking.assertConfirmable(clock.instant());

        var currentQuote = pricingService.quote(booking, command.selectedOptionId());
        if (currentQuote.version() != command.acceptedQuoteVersion()) {
            return ConfirmationResult.reconfirmationRequired(currentQuote);
        }

        availabilityService.reserveWithinTransaction(booking, command);
        var confirmation = booking.confirm(currentQuote, command.confirmationKey());
        confirmationRepository.save(confirmation);

        return ConfirmationResult.confirmed(confirmation);
    }
}
```

The repositories and domain methods in the example are illustrative components to implement per your application's data model. `findByIdForUpdate` represents querying with a lock inside the transaction; pessimistic locking works when serializing operations on the same record. With optimistic locking, add a version field such as `@Version` and handle update conflicts.

`reserveWithinTransaction` must ensure quantities are never over-allocated. For inventory, use a conditional database update—for example, decrementing only when `available_quantity >= requested_quantity` and verifying one row was updated. Reading the count first and writing later without locks or atomic conditions still leaves room for race conditions.

Do not hold database locks while the user fills out forms or reads the review screen. Transactions should wrap only the final confirmation; holding locks across user think time stalls the system.

## 8. Handling changed prices or conditions

Not every change requires a generic rejection. Categorize outcomes so the flow can guide the user:

- **Price changed:** return the updated quote and route back to the review screen. The user must accept the new price before payment or confirmation proceeds.
- **Sold out or quota exceeded:** notify that the resource is unavailable and allow picking another option if business rules support it.
- **Expired:** instruct the user to restart or generate a fresh quote/hold.
- **Already processed:** return the existing result if it came from the same confirmation request; if the state is incompatible, explain that the action cannot be performed.
- **Permissions changed:** reject the operation without exposing data or details the actor can no longer access.

When returning to an updated review screen, clearly highlight what changed and require a fresh confirmation event. Never silently proceed with new prices or terms the user has not accepted.

## 9. Preventing duplicate confirmations with idempotency

Users may click buttons multiple times, browsers may replay POSTs, network timeouts may trigger client retries, or flows may resume stale requests. The service should accept a unique server-generated `confirmationKey` per confirmation intent and use it to detect duplicate requests.

The confirmations table should enforce a unique constraint on `confirmation_key`. If the same key was already processed, the service returns the saved result. When two concurrent requests submit the same key, the database unique constraint is the final safeguard; checking with a SELECT before inserting is insufficient under race conditions. Handle unique constraint conflicts and reload the existing record within an appropriate transaction.

Do not use the flow execution key as a business idempotency key. A flow execution key is SWF's navigation identifier, whereas a confirmation key represents one confirmation intent in the domain. Two distinct flow executions can still represent the same business request.

For payments, emails, or external integrations, do not assume a database transaction can roll back side effects in external systems. Record event emission intent in the same transaction using an outbox, then let a worker process and retry with the corresponding idempotency key. For multi-service workflows, use `pending`/`confirmed`/`failed` states and compensation rather than long-lived distributed transactions.

## 10. Returning check results back to the flow

The service should return a domain-meaningful outcome or throw a specific domain exception. The flow uses that outcome to choose the next state:

| Service outcome | Flow behavior |
|---|---|
| Confirmation succeeded | Transition to end-state or confirmation screen. |
| User reconfirmation required | Display new quote/status and wait for a new `confirm` event. |
| Out of stock or quota exceeded | Transition to unavailable screen or back to selection step. |
| Expired | Guide user to restart flow or fetch a new quote. |
| Unauthorized | Stop flow safely and return appropriate response. |
| Concurrency conflict | Reload result or notify that the resource just changed. |

You can map specific business exceptions to error states via flow exception transitions, or handle them in the orchestration layer. Map only well-understood exceptions; never catch all `Exception`s and bounce the user back to review as if nothing happened. When uncertain whether a transaction committed, query by `confirmationKey` before retrying the command.

## 11. Testing final confirmation

Tests must simulate state changes occurring after initial validation while verifying write counts:

| Scenario | Expected outcome |
|---|---|
| Data still valid on confirm | Creates exactly one confirmation. |
| Inventory drops after user opens review | Does not over-allocate; prompts re-selection or reports sold out. |
| Price changes before confirm | Does not charge automatically; returns updated quote for acceptance. |
| Booking expired | Rejects confirmation and instructs creating a new request. |
| Permissions revoked after opening flow | Service rejects at confirm time. |
| Two users confirm the last resource concurrently | Only one request succeeds via locking/atomic update. |
| Double-click or retry with same key | Only one confirmation created; subsequent requests get stored result. |
| Retry with new key for already-confirmed booking | Domain state prevents creating a second confirmation. |
| Failure sending external email/payment | Outbox/pending state enables controlled retries. |

Test layers should include:

1. Unit tests for domain rules: confirmable states, expiration checks, pricing, and limits.
2. Service integration tests against a real database or equivalent test environment to verify transactions, unique constraints, and locking.
3. Concurrency tests where two requests contend for the same resource or confirmation key.
4. Flow execution tests verifying that `confirm` invokes the service and routes to the right state per outcome.
5. `MockMvc`/integration tests for duplicate requests, expired sessions, and returning to the review screen.
6. Outbox or external adapter tests ensuring retries do not trigger duplicate side effects.

Do not merely mock the service and assert the happy-path transition. Include integration tests proving data constraints genuinely protect against contention and retries.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Validating only during form entry | Conditions may have changed before confirm. | Revalidate inside the service at write time. |
| Trusting prices and quantities in `flowScope` | Data may be stale or tampered via requests. | Reload/recompute from server sources. |
| Checking stock then inserting without locking | Two requests can see the same last slot available. | Use locks or conditional atomic updates. |
| Holding transactions across the entire journey | Long locks exhaust connections and cause contention. | Open transactions only during final confirmation. |
| Disabling the confirm button only in the UI | Replayed or direct requests still reach the server. | Enforce service-level idempotency and unique constraints. |
| Auto-accepting updated prices | User never agreed to new terms. | Re-display and require new confirmation. |
| Sending emails/payments before commit | External side effects succeed even if DB rolls back. | Use outbox or stateful/compensation workflows. |
| Catching all exceptions and showing success | Masks errors and leaves transaction status ambiguous. | Classify errors; check outcome via confirmation key on retry. |

## 13. Pre-release journey checklist

- [ ] Earlier steps validate inputs and guide users only; they are never treated as final approval.
- [ ] The `confirm` event calls a dedicated service/domain operation.
- [ ] The service reloads resources and the actor from authoritative sources.
- [ ] Permissions, status, expiration, limits, and related associations are rechecked.
- [ ] Prices and terms are recalculated; material changes require user acceptance.
- [ ] Checks and writes are protected by transactions plus appropriate locking/constraints.
- [ ] Idempotency keys and unique constraints guard against duplicate requests.
- [ ] No locks or transactions are held while users read or enter data.
- [ ] External side effects use an outbox or safe retry/compensation mechanisms.
- [ ] The flow maps business outcomes and errors to explicit states.
- [ ] Integration tests cover changed state, concurrent requests, and retries.

## 14. Conclusion

Input-step checks catch mistakes early, yet only final confirmation decides whether the business operation is recorded. At that point, the service must reload authoritative data, verify the actor and permissions, check status, expiration, pricing, and resources inside a transaction, and guard against duplicate requests. When conditions change, the flow must return the user to review or present a clear error so they can make a new decision. This design keeps Spring Web Flow journeys accurate even under concurrent users and retried requests.
