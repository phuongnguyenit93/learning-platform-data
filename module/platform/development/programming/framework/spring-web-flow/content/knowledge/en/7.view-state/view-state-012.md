# Designing Screens That Can Re-Render Without Repeating Business Actions

In the **View-state** chapter, this lesson focuses on designing a Spring Web Flow screen so the system can re-render it multiple times without repeating business state changes. This is a critical requirement in multi-step web journeys in the **SPRING_WEB_FLOW** module: flows hold state, receive events, and coordinate transitions and subflows, while view-states present data and accept user interactions.

Our running example is a reservation workflow. The user chooses a date and time slot, reviews the details, and confirms. The slot-selection screen may be rendered initially, re-rendered when submitted input is invalid, when the user navigates back, or when the flow resumes after another request. Re-rendering may need to reload available slots, yet it must never create a reservation, lock inventory permanently, charge payment, or send confirmation emails.

## 1. Rendering a Screen and Executing Business Operations Are Two Separate Concerns

**Rendering** builds a UI response from the current flow state and display data. Examples: loading available time slots, calculating an estimated price, showing a selected address, or formatting error messages.

**Business operations** mutate state in ways meaningful to the system or other users. Examples: creating a booking, reserving seats, charging payment, updating a profile, issuing a ticket, or sending a confirmation email.

A single `view-state` may be rendered many times within one flow execution. Therefore, every action invoked during rendering must be safe to repeat. Typically, they should be read-only queries. Business mutations belong on explicit events such as `confirm`, `save`, or `cancel`, handled inside transitions or `action-state`s by application services.

Never assume a browser only sends one request, a user only clicks a button once, or a state is entered only once. Refreshes, form re-submissions, validation errors, Back buttons, multiple tabs, and flow recovery can all cause a screen to re-render or an event to be re-sent.

## 2. Lifecycle of a `view-state`

A `view-state` represents one screen in the flow. When entering a `view-state`, SWF runs entry actions, prepares render data, and displays the view. Upon receiving a request with an event, SWF binds form data into the model, runs configured validation, and finds the matching transition. If input is invalid, the user stays on the current screen to fix it.

```mermaid
flowchart TD
    A["Flow enters view-state"] --> B["on-entry: initialize on state entry"]
    B --> C["on-render: prepare display data"]
    C --> D["Render view to browser"]
    D --> E["User sends request / event"]
    E --> F["Bind data and validate"]
    F --> G{"Data valid?"}
    G -- "Invalid" --> C
    G -- "Valid" --> H["Select transition by event"]
    H --> I["Business action if event requires it"]
    I --> J["Next state or end-state"]
```

Hooks have distinct responsibilities:

| Location | When it runs | Suitable work |
|---|---|---|
| `on-entry` | When the flow enters the `view-state` | Initializing state data, setting defaults, or preparing initial context. |
| `on-render` | Every time the `view-state` prepares to render the view | Loading or refreshing read-only data needed for the current display. |
| `transition` | When a request submits an event matching the transition | Coordinating actions matching the user's intent, such as saving or confirming. |
| `action-state` | When the flow transitions into the `action-state` | Running a standalone business step and choosing the next state based on the outcome. |

`on-entry` does not mean "runs strictly once in the entire flow." If the flow leaves a state and later returns, the state is re-entered and `on-entry` actions can run again. `on-render` can run multiple times even while the user stays in the same `view-state`. Transitions can also receive duplicate requests, so write services still need duplicate protection.

## 3. Placing the Right Work in the Right Hook

You can use these rules to decide where logic belongs:

- If the work only fetches display data and can repeat without altering business state, place it in `on-render` or a query service called from it.
- If the work prepares initial screen state upon entry, place it in `on-entry`; ensure re-entering the state does not wipe user-entered input or trigger side effects.
- If the work should run only when the user confirms intent, invoke a command service from the matching transition or `action-state`.
- If the work has multiple steps, split it into `action-state`s or a subflow; each step needs clear state and recovery handling.

Example on the slot-selection screen:

| Task | Recommended location | Reason |
|---|---|---|
| Read list of available slots | `on-render` calling a query service | Must show up-to-date options; query is repeatable. |
| Calculate estimated price | Query service from `on-render` | Computes display data only; records no transaction. |
| Create default form values | `on-entry` or factory on flow start | Prepares initial model; avoid overwriting entered input on return. |
| Validate user-submitted data | Binding and validation before transitioning | Prevents bad data from progressing in the journey. |
| Confirm reservation | `confirm` transition calling a command service | Explicit business mutation requested by the user. |
| Send confirmation email | After business confirmation succeeds, via an appropriate handler | Must not re-send merely because a screen re-rendered. |

## 4. Example Configuration for a Re-Render-Safe `view-state`

Suppose the application has a `ReservationForm` holding the user's chosen date and time slot ID. The form is declared in flow scope to survive across steps. The slot list and price quote serve only the current screen, so they live in view scope.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="reservationForm"
         class="com.example.reservation.ReservationForm"/>

    <on-start>
        <evaluate expression="submissionIdFactory.create()"
                  result="flowScope.submissionId"/>
    </on-start>

    <view-state id="chooseSlot"
                view="reservation/choose-slot"
                model="reservationForm">
        <binder>
            <binding property="date" required="true"/>
            <binding property="slotId" required="true"/>
        </binder>

        <on-render>
            <evaluate expression="slotQueryService.findAvailableSlots(reservationForm.date)"
                      result="viewScope.availableSlots"/>
            <evaluate expression="pricingQueryService.quote(reservationForm)"
                      result="viewScope.quote"/>
        </on-render>

        <transition on="continue" to="review">
            <evaluate expression="reservationValidator.validate(reservationForm, messageContext)"/>
        </transition>
    </view-state>

    <view-state id="review" view="reservation/review" model="reservationForm">
        <transition on="back" to="chooseSlot"/>
        <transition on="confirm" to="completed">
            <evaluate expression="reservationCommandService.confirm(reservationForm, flowScope.submissionId)"
                      result="flowScope.receipt"/>
        </transition>
    </view-state>

    <end-state id="completed" view="reservation/confirmation"/>
</flow>
```

In this example, `slotQueryService` and `pricingQueryService` are read-only beans. Because they are invoked in `on-render`, they must tolerate repeated calls. `availableSlots` and `quote` live in `viewScope`, tied to the slot-selection screen. `reservationForm` lives in flow scope so entered values remain available on the review step.

`reservationValidator` should integrate with the flow's validation mechanism and record errors into `messageContext` so the flow keeps users on the screen when input falls short. The confirmation service is called only on the `confirm` event. `submissionId` is a server-generated ID created once for this business submission; the following sections explain how it guards against duplicate processing.

Bean names in expressions must match real beans in the Spring application context. View names and flow IDs must also align with the application's registry and `ViewResolver` configuration.

## 5. Writing a Read-Only Query Service

A query service supporting a view should return display data and perform no business mutations. Mark its transaction read-only to express intent and let the persistence provider optimize accordingly.

```java
import java.time.LocalDate;
import java.util.List;
import java.util.stream.Collectors;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service("slotQueryService")
public class SlotQueryService {

    private final SlotRepository slotRepository;

    public SlotQueryService(SlotRepository slotRepository) {
        this.slotRepository = slotRepository;
    }

    @Transactional(readOnly = true)
    public List<SlotOption> findAvailableSlots(LocalDate date) {
        return slotRepository.findAvailableOptions(date).stream()
                .map(SlotOption::from)
                .collect(Collectors.toList());
    }
}
```

The method above only queries options available to display. It creates no reservation records, locks no inventory, and does not mark a slot as sold. Availability can change between render time and user confirmation; therefore the command service must re-verify preconditions at write time.

Never use a display query to silently reserve resources. If business rules require a temporary hold, model that as an explicit command with an expiration, an identifier, and a clear release mechanism. Whether that command runs when choosing a slot or only upon confirmation depends on business rules, but it must never be hidden inside `on-render`.

## 6. Keeping Form Data and Display Data in the Right Scopes

Choose scopes based on data lifetimes:

| Scope | Used for | Example on the booking screen |
|---|---|---|
| `requestScope` | Data needed only during the current request | Temporary data for one request pass. |
| `flashScope` | Data carried across a redirect | One-time notice after redirecting. |
| `viewScope` | Data tied to the current `view-state` | Slot list, displayed quote, screen-specific sub-selections. |
| `flowScope` | Data needed across the entire flow execution | Booking form, submission ID, data used on the review step. |
| `conversationScope` | Data shared between parent flow and subflows in the same conversation | Shared context accessed by both parent and child flows. |

Do not dump all application data into flow scope or conversation scope. Longer-lived scopes increase session memory overhead and make stale state harder to manage. Never store managed entities, request/response objects, streams, or large objects in long-lived scopes without clear justification.

For render-only data, `viewScope` is usually appropriate because it matches the screen's lifecycle. Once the user leaves the `view-state`, this data should not be treated as a durable source of truth. If the user returns to the screen, `on-render` can reload fresh data.

## 7. Form Binding, Validation, and Re-Rendering on Errors

`model` on a `view-state` specifies the object receiving form inputs. `<binder>` lets you declare which properties are permitted to bind. Listing fields explicitly prevents requests from updating server-controlled properties such as `ownerId`, `status`, `approved`, final amount, or user roles.

When a request submits an event, SWF binds submitted values into the model and applies configured validation. If binding or validation fails, the flow can re-render the same `view-state` with error messages so the user can correct them. This is a normal re-render scenario; `on-render` may execute again and must remain safe to repeat.

Example view using `flowExecutionUrl` to post events to the active flow execution:

```html
<form method="post"
      th:action="${flowExecutionUrl}"
      th:object="${reservationForm}">

    <label for="date">Booking Date</label>
    <input id="date" type="date" th:field="*{date}">

    <label for="slotId">Time Slot</label>
    <select id="slotId" th:field="*{slotId}">
        <option value="">Select a time slot</option>
        <option th:each="slot : ${availableSlots}"
                th:value="${slot.id}"
                th:text="${slot.label}">
        </option>
    </select>

    <button type="submit" name="_eventId_continue">Next</button>
</form>
```

Event `_eventId_continue` must match `transition on="continue"`. On validation errors, the screen must preserve user-entered values and show corresponding messages. Never re-initialize the form with default data on every render, as that wipes out what the user just edited.

For fast-changing data such as remaining slots or prices, you can refresh display data inside `on-render`. Still, values submitted from the browser are always untrusted input. Upon confirmation, the server must re-read authoritative data and re-validate permissions, pricing, slot availability, and business rules.

## 8. Placing Commands on Transitions and Guarding Against Duplicate Requests

A command service performs business mutations. A transition should call a command only when the event represents clear user intent. For example, only `confirm` calls `reservationCommandService.confirm(...)`; reopening the review screen or re-rendering the slot-selection screen must never call this command.

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service("reservationCommandService")
public class ReservationCommandService {

    private final ReservationRepository reservationRepository;

    public ReservationCommandService(ReservationRepository reservationRepository) {
        this.reservationRepository = reservationRepository;
    }

    @Transactional
    public Receipt confirm(ReservationForm form, UUID submissionId) {
        return reservationRepository.findReceiptBySubmissionId(submissionId)
                .orElseGet(() -> createReservation(form, submissionId));
    }

    private Receipt createReservation(ReservationForm form, UUID submissionId) {
        // Re-check permissions, pricing, and slot availability inside the transaction.
        // Persist reservation with a unique constraint on submissionId.
        // Return the saved receipt.
        throw new UnsupportedOperationException("Implement domain operation");
    }
}
```

This is an illustrative sketch for idempotency; persistence logic must follow your application's repositories and transaction rules. `submissionId` is generated on the server and tied to one confirmation attempt. If the same request arrives again, the service returns the existing result instead of creating a second reservation.

Pre-checking with `findReceiptBySubmissionId` alone is not enough against two concurrent requests. Enforce a unique database constraint on the submission ID and handle conflicts when two transactions race to insert. For payment operations or external integrations, pass an idempotency key supported by the target system, or record command/outbox state so retries do not duplicate effects.

Never treat the flow execution key as a business idempotency key. An execution key helps SWF locate a flow execution; it does not replace a durable domain request identifier. One user may open multiple flows for the same business process, and requests can be retried across different paths.

## 9. Handling `on-entry` and `on-render` Without Overwriting Data

Two kinds of data are commonly prepared before display:

**Initialization data:** defaults or data needed when the user first enters the screen. These can be created in a flow-start factory or inside `on-entry`. Initialization must be conditional so it does not overwrite user-entered data when the flow returns to the state.

**Refreshable display data:** option lists, current status, warnings, summaries. These can be queried in `on-render` and stored in `viewScope`. Because `on-render` runs every time the view displays, queries must be fast and free of business side effects.

Specific `on-entry` example initializing only when the form is not yet populated:

```xml
<on-entry>
    <evaluate expression="reservationForm.initializeIfNeeded()"/>
</on-entry>
```

This only fits if `initializeIfNeeded()` is an in-memory model initialization with no business writes. If the flow can return to this state after the user already entered data, the method must preserve existing fields. Never use `on-entry` to create reservations or charge payments.

If display data is expensive to query and does not need to be fresh on every render, you can load it on state entry and keep it in `viewScope`. When choosing this option, define clearly when the data expires and needs refreshing. Never trade business correctness for reusing stale display data.

## 10. Refresh, Back Button, Multiple Tabs, and Flow Recovery

Browser actions quickly expose design bugs if commands were misplaced into render hooks:

- **Screen refresh:** the view may re-render or the browser may replay the prior request. Render queries can re-run; commands must never run just because a view appears.
- **Validation failure:** the user stays in the `view-state` to fix input. `on-render` runs again, yet no reservation is created or email sent.
- **Back button:** the user may return to an earlier state. That state's `on-entry` may run again; avoid resetting entered data and avoid side effects.
- **Multiple open tabs:** each tab may advance a different execution or snapshot. At confirmation, the service must re-verify data and permissions at write time.
- **Expired session or invalid execution:** guide the user to restart the flow; restore data from persistent storage only when business rules allow it.

Do not assume navigating back to a state automatically rolls back changes committed in a previous state. If users are allowed to cancel a confirmed booking, build an explicit cancel command with state and authorization checks; moving back to an earlier screen is merely UI navigation.

## 11. Testing Repeated Render Behavior

Tests should verify both rendered contents and how many times business operations are called. For the slot-selection screen, consider these scenarios:

| Scenario | Expected result |
|---|---|
| Open `view-state` for the first time | Queries slot list and quote; no reservation created yet. |
| Re-render the same `view-state` | Queries may re-run; reservation count and charge count remain unchanged. |
| Submit form missing required field | Shows error and preserves valid input; confirm command not called. |
| Navigate back from review screen | Form keeps retained data; display data reloads per policy. |
| Send `confirm` event once | Command service confirms exactly one reservation. |
| Re-send the same `submissionId` | Returns previously created result; no second reservation or transaction created. |
| Two concurrent `confirm` requests | Data constraints and conflict handling ensure a single business outcome. |
| Session expires | Flow handles error gracefully; no hidden commands triggered. |

Use unit tests for query and command services, flow execution tests for events/states, and MockMvc or equivalent integration tests for HTTP paths. Use spies/mocks to verify `confirm()` is never invoked on initial render, re-render, or validation error cases.

Example Mockito verification:

```java
verify(reservationCommandService, never())
        .confirm(any(ReservationForm.class), any(UUID.class));
```

Run this assertion after the test completes a render request or validation failure. For confirmation tests, verify the command is called with the expected submission ID and outcomes are not duplicated when requests repeat.

## 12. Common Design Mistakes

| Wrong approach | Consequence | Fix |
|---|---|---|
| Creating orders in `on-render` | Every render can create another order. | Move to a command tied to a confirmation event with idempotency. |
| Sending emails in `on-entry` | Returning to the state can re-send emails. | Send after business confirmation succeeds, tracking send status and safe retries. |
| Placing multi-state forms in `viewScope` | Data can be lost upon leaving the `view-state`. | Place the form in `flowScope`; keep screen-only data in `viewScope`. |
| Re-initializing the form on every render | User-entered values get overwritten. | Initialize only when needed; preserve the model across re-renders. |
| Using view-submitted prices or permissions directly | Users can tamper with requests or submit stale data. | Recompute and re-validate on the server in the command service. |
| Using the flow execution key as an idempotency key | Does not protect across multiple flows or business retries. | Use a server-generated business submission ID with a unique constraint. |
| Catching all exceptions and re-rendering as if nothing happened | Masks ambiguous transaction state. | Classify errors, record state, and recover per business rules. |

## 13. Checklist Before Completing a `view-state`

- [ ] Every action in `on-render` only reads or computes display data and is safe to invoke repeatedly.
- [ ] `on-entry` only initializes context; re-entering the state does not lose user data or repeat side effects.
- [ ] Commands run only from events/transitions with clear business intent.
- [ ] Services re-check permissions, pricing, resource availability, and invariants at write time.
- [ ] Form objects and view-only data live in their proper scopes.
- [ ] Binder allows only properties the user is permitted to edit.
- [ ] Validation errors keep the user on the right screen without invoking commands.
- [ ] Commands use transactions and domain-appropriate duplicate-request protection.
- [ ] Refresh, Back, multiple tabs, expired sessions, and retries have been tested.
- [ ] Logs contain diagnostic context without recording sensitive data or flow execution tokens.

## 14. Conclusion

A `view-state` may be rendered many times during a flow's lifecycle. Safe design places queries and presentation data in `on-render`, performs controlled context initialization in `on-entry`, and invokes commands only when the user sends an explicit business event. Combining form binding, validation, proper scopes, and service-level idempotency allows screens to re-render after errors, refreshes, or navigation without causing unintended business effects.
