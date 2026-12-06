# Informing the User and Preserving Necessary Data to Continue

In Spring Web Flow, an error is handled completely only when the user understands what just happened, the data they entered remains intact, and the next action makes sense. Transitioning to a "Something went wrong" page is usually not enough: users can lose their draft, resubmit an already succeeded transaction, or get trapped in an uncontinuable flow.

This lesson belongs to the **Exceptions and Recovery** chapter of the **SPRING_WEB_FLOW** module. The focus is on modeling recovery paths using states, events, and transitions; using `MessageContext` for feedback; picking scopes to preserve data; and coordinating with Spring MVC at the boundary between in-flow handling and handling when the flow execution is no longer accessible.

## 1. Three Decisions to Separate When an Error Occurs

Suppose a user enters an order, reviews it, and confirms. The processing service can return different outcomes:

| Situation | What the User Needs to Know | Data to Preserve | Appropriate Action |
| --- | --- | --- | --- |
| Missing field or invalid format | Which field needs fixing and how | Form contents and field-bound messages | Fix directly on the form |
| Price or inventory changed | Which business condition just changed | Draft and updated details | Edit or review fresh data |
| Timeout after sending request | Outcome is undetermined | Draft and stable reconciliation key | Check status before deciding to resend |
| Login session or flow execution gone | Cannot continue current screen as before | Persisted draft, if available | Sign in again and open draft in a new flow |
| Programming bug or unexpected infrastructure failure | Operation interrupted, with support code | Valid remaining state and permitted recovery data | Stop safely or move to a designed recovery point |

The corresponding three decisions are:

1. **Messaging:** express the issue in user-friendly language.
2. **State preservation:** retain the exact data needed for the next step.
3. **Navigation:** define which states and events are allowed after the error.

An accurate message does not make retrying safe on its own. Conversely, keeping data in memory does not guarantee the user can return to the flow after the session expires.

## 2. Using `MessageContext` for In-Flow Messages

Spring Web Flow provides `MessageContext`, typically accessed in flow expressions via the `messageContext` variable. Actions can add messages with `MessageBuilder`:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public final class DraftChecks {
    public String check(OrderDraft draft, MessageContext messages) {
        if (draft.getQuantity() <= 0) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("quantity")
                    .code("order.quantity.positive")
                    .defaultText("Quantity must be greater than 0.")
                    .build());
            return "invalid";
        }
        return "valid";
    }
}
```

In this example:

- `error()` sets the message severity.
- `source("quantity")` binds the message to the model's `quantity` property.
- `code(...)` allows locale-based lookup through the configured message source.
- `defaultText(...)` provides fallback text when the code cannot be resolved.
- The return value `invalid` is the flow-control outcome, independent of the message text.

Messages attached to a property help users fix the exact spot. When an error applies to the entire operation—for instance, an undetermined order submission outcome—use a global message by omitting `source`.

### Binding and Validation Are Not on the Same Layer

Binding errors can arise before an action runs, such as when a user types `abc` into an integer quantity field. Validation errors arise once a value exists yet violates constraints. Business errors can arise later, when a service discovers stock is insufficient.

With a `view-state` having a `model` and proper Spring MVC integration, use Web Flow's binding/validation mechanism for forms. Do not catch everything as a system exception and route to a generic error page.

You must also distinguish two kinds of data:

- Successfully converted values are kept in the model, such as `flowScope.draft`.
- Rejected raw input, such as the string `abc`, is retained by the binding mechanism for redisplay on the corresponding error turn; it never becomes a valid value in the DTO's integer property.

Therefore, keeping the DTO is necessary yet insufficient on its own to reconstruct every detail of a failed binding. Leverage form integration rather than reading DTO properties directly to rebuild input fields.

### Displaying Messages in the View

A JSP using Spring form tags can be structured as follows:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<form:form modelAttribute="draft" action="${flowExecutionUrl}" method="post">
    <div role="alert" aria-live="polite">
        <form:errors path="*" element="div" htmlEscape="true" />
    </div>

    <form:label path="quantity">Quantity</form:label>
    <form:input path="quantity" />
    <form:errors path="quantity" htmlEscape="true" />

    <button type="submit" name="_eventId_confirm">Confirm Order</button>
</form:form>
```

This is an illustrative view snippet in an application configured with Spring MVC, Web Flow, and the corresponding JSP taglibs. Taglib URIs must match your project's library generation. `flowExecutionUrl` points to the current execution; the `confirm` event will be handled by the matching transition.

`form:errors` relies on Spring MVC's model error integration. Displaying global messages must also sit inside the right binding context; on a view without a form model, explicitly expose the resolved message list to render and escape its content. Never assume every view automatically displays all messages.

The example above includes both a summary area and field-level errors, so a single error may appear in both places. You can restrict the summary area to global errors if the UI design prefers avoiding repetition.

## 3. Choose Scopes by Recovery Lifecycle

Data is useful for recovery only if it still exists when the user takes the next step.

| Scope or Storage | Lifecycle and Span | Suitable Data |
| --- | --- | --- |
| `requestScope` | Single request processing inside flow | Temporary computed values for building the response |
| `flashScope` | Temporary data, cleared after the view renders | Information intended only for the next render |
| `viewScope` | While remaining in the same `view-state` | UI state and temporary screen data |
| `flowScope` | Entire lifetime of a flow session | Draft DTO used across multiple states |
| `conversationScope` | Top-level flow and related subflows | Data shared across flow/subflow boundaries |
| Durable store | Per application retention policy | Drafts needing reopening after session or execution expires |

`MessageContext` is Web Flow's messaging mechanism; there is no need to copy messages manually into scopes. Message retention and restoration follow the framework's processing, rendering, and view integration cycle. Do not treat messages as a long-term business data store.

### Choices That Easily Lose Data

**Putting the draft in `requestScope`.** The user returns on another request and the model is gone. For journeys involving entry, review, edit, and confirmation, the draft normally belongs in `flowScope`.

**Putting everything in `viewScope`.** When leaving a `view-state` for an action-state or another screen, old view data cannot be assumed to survive. Data needed across states must be placed in an appropriate scope before leaving the view.

**Re-initializing the model on every form entry.** An `on-entry` that unconditionally assigns `new OrderDraft()` wipes data when a recovery transition returns to the screen. Create the model once using a flow variable or initialize conditionally.

**Pushing the draft into the HTTP session "just to be sure."** This extends lifetimes beyond the flow's needs and easily mixes data across tabs. For long-term resumption, use an identified, access-controlled draft in a persistent store.

Objects held in flow state must be compatible with the snapshot, serialization, or repository mechanism used by the application. Small DTOs that are serializable when needed are much easier to manage than persistence-bound entities, streams, requests, responses, or exception stack traces.

## 4. Model Recovery Paths as States and Events

The following example focuses on order submission when the outcome may be undetermined. Assume the application already has:

- `OrderDraft`: JavaBean with `quantity`, other form properties, and `requestKey`.
- `submissionActions` bean: invokes the service, adds messages, and returns outcome names.
- Views `orderForm`, `orderRecovery`, and `orderSubmitted`.

`requestKey` is generated once per order submission intent. It stays stable when checking status or re-sending that same request. The backing service must enforce idempotency on this key; storing a UUID in the UI alone does not prevent duplicate orders.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft" class="com.example.order.OrderDraft" />

    <view-state id="edit" view="orderForm" model="draft">
        <transition on="confirm" to="submit" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="submit">
        <evaluate expression="submissionActions.submit(flowScope.draft, messageContext)" />
        <transition on="accepted" to="completed" />
        <transition on="rejected" to="edit" />
        <transition on="unknown" to="recover" />
    </action-state>

    <view-state id="recover" view="orderRecovery" model="draft">
        <transition on="checkStatus" to="checkStatus" bind="false" />
    </view-state>

    <action-state id="checkStatus">
        <evaluate expression="submissionActions.checkStatus(flowScope.draft, messageContext)" />
        <transition on="accepted" to="completed" />
        <transition on="rejected" to="edit" />
        <transition on="unknown" to="recover" />
    </action-state>

    <end-state id="completed" view="orderSubmitted" />
    <end-state id="cancelled" />
</flow>
```

The recovery flow has important properties:

1. `draft` is created at flow level, so transitioning from `submit` back to `edit` does not create a fresh empty draft.
2. When the outcome is `unknown`, the UI moves to `recover`, which in this example offers only a status-check action.
3. `checkStatus` uses `bind="false"` because checking status need not overwrite the model from request fields.
4. `completed` is reached only after an `accepted` result confirmed by the service.
5. The recovery screen has no immediate resubmit button. If the product requires one, add business conditions and ensure idempotency first.

Do not add a transition directly from `recover` back to editing the order while the prior request might still be accepted by the service. If editing is permitted while outcome is uncertain, clearly separate the submitted request from a new draft to avoid mutating contents under the same key.

### Action Converting Business Outcomes into Events

The Java snippet below illustrates writing the action for the XML above. `SubmissionGateway` is the application's service gateway; it must classify outcomes according to the system's real contract.

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public final class SubmissionActions {
    private final SubmissionGateway gateway;

    public SubmissionActions(SubmissionGateway gateway) {
        this.gateway = gateway;
    }

    public String submit(OrderDraft draft, MessageContext messages) {
        try {
            SubmissionOutcome outcome = gateway.submit(draft);
            return toEvent(outcome, messages);
        } catch (SubmissionOutcomeUnknownException ex) {
            // Classified error: request may already have been received.
            // Log technical details via application's logging mechanism.
            return unknown(messages);
        }
    }

    public String checkStatus(OrderDraft draft, MessageContext messages) {
        try {
            SubmissionOutcome outcome = gateway.findByRequestKey(
                    draft.getRequestKey());
            return toEvent(outcome, messages);
        } catch (StatusLookupUnavailableException ex) {
            return unknown(messages);
        }
    }

    private String toEvent(SubmissionOutcome outcome,
                           MessageContext messages) {
        switch (outcome) {
            case ACCEPTED:
                return "accepted";
            case REJECTED:
                messages.addMessage(new MessageBuilder()
                        .error()
                        .code("order.submit.rejected")
                        .defaultText("The order was not accepted. "
                                + "Please review your details before resubmitting.")
                        .build());
                return "rejected";
            case UNKNOWN:
                return unknown(messages);
            default:
                throw new IllegalStateException("Unsupported submission outcome");
        }
    }

    private String unknown(MessageContext messages) {
        messages.addMessage(new MessageBuilder()
                .warning()
                .code("order.submit.unknown")
                .defaultText("Could not confirm order submission result yet. "
                        + "Your data is preserved in the current session. "
                        + "Please check the status before resubmitting.")
                .build());
        return "unknown";
    }
}
```

`SubmissionGateway`, `SubmissionOutcome`, and the two exceptions in the example are application-defined types, not built-in Spring Web Flow APIs. `SubmissionOutcome` has three values: `ACCEPTED`, `REJECTED`, `UNKNOWN`.

The contract for `REJECTED` must be strong enough: the current request was definitively rejected and will no longer continue creating an order in the background. If the system merely reports "not found" from a read store with replication lag, that result is not enough to treat as `REJECTED`; keep `UNKNOWN` until the outcome is determined.

The example converts only classified errors into recovery outcomes. Unexpected errors still need exception handling and proper logging at the flow or application level. Do not use `catch (Exception)` and return `unknown` for every failure, as that masks programming bugs and distorts state semantics.

## 5. Write Actionable Messages

A good message answers: what happened, where the data stands, and what the user should do next.

| Weak Message | Actionable Message |
| --- | --- |
| "System error." | "Could not load order status yet. Select Check Status in a few minutes." |
| "Invalid." | "Quantity must be greater than 0." |
| "Transaction failed." when only a timeout occurred | "Result undetermined yet. Please check status before resubmitting." |
| "Data saved." when only in `flowScope` | "Your data is kept in the current session." |

Never show `ex.getMessage()` directly to users. Exception text can expose table names, SQL, internal URLs, or sensitive data. Instead, map to stable message codes and log technical details per application policy.

You can provide a support or reference code so support staff can locate the request. This code must tie back to logs or business records, be HTML-escaped when rendered, and contain no secrets. Never confuse a UI reference code with an authorization mechanism: knowing a code does not grant permission to view an order.

Never promise "you were not charged" or "no order was created" unless the system has verified that fact. Honesty about state is part of recovery design.

## 6. Keep Just Enough Data and Respect Transaction Boundaries

A recovery view typically needs:

- The draft or submitted snapshot, depending on processing state.
- The request key or business identifier to look up status.
- The confirmed status, along with check timestamp if helpful for the UI.
- A durable draft ID if the product supports reopening later.

Do not keep raw exception objects in `flowScope` just to render errors. Beyond leaking information, large exception object graphs inflate state size and may clash with flow persistence mechanisms.

### Data Rollback and Flow Recovery Are Two Different Mechanisms

Rolling back a database transaction does not automatically revert every mutation made to Java objects in `flowScope`. Similarly, returning to a flow snapshot does not undo sent emails, external system transactions, or committed orders.

For example, if an action sets `draft.status = "SUBMITTED"` before calling the service and the service times out, the DTO may display an unproven conclusion. A more controllable approach is:

1. Keep submitted-request state separate from confirmed-outcome state.
2. Update status to success only after proof of acceptance.
3. When the outcome is unknown, retain the reconciliation identifier and move to the recovery state.
4. Before the next operation, re-verify business conditions on the server.

Disabling a button after a click is only a UI helper. Duplicate-submission prevention must be enforced in the service or data store with proper keys and constraints.

## 7. When There Is No Flow Execution Left to Return To

Recovery transitions in XML work only while the execution remains accessible and the system can continue processing it. If a user opens an old execution URL after the session expired or state was evicted from the repository, you cannot assume `flowScope.draft` still exists to re-render.

At the Spring MVC and Web Flow integration boundary, the application needs an out-of-execution handling path for this case. Depending on configuration, this may be an adapter/resolver exception-handling mechanism and a standalone recovery page. Do not assume `@ControllerAdvice` automatically covers every Web Flow error; inspect actual dispatch and resolver paths.

The standalone recovery page should offer clear actions:

- Sign in again if the auth session expired.
- Open a new flow from a saved draft, if the app supports that feature.
- Start over and explain that session-only data cannot be recovered.

If using durable drafts, verify ownership before reloading; do not trust a draft ID submitted from the browser. After loading, still re-check prices, inventory, and business rules because external data may have changed.

### Recovering Across Subflows

If an address-entry step lives inside a subflow, the subflow's `flowScope` belongs to that subflow session. When the subflow ends, data needed later must pass out via declared outputs or an intentional shared contract.

Never rely on a subflow message lingering into the parent flow by accident. The parent flow should receive structured results, update the draft it manages, and produce messages suited to the next screen.

## 8. Scenarios to Verify During Implementation

The following scenarios serve as criteria for implementation and testing; they do not replace running tests in the real application.

| Action or Incident | Expected Result |
| --- | --- |
| Enter string in numeric field | Show binding error, retain entered value for editing, do not submit order |
| Service rejects on business rules | Return to form with valid entered data and clear message |
| Timeout after sending | Enter recovery state, preserve request key, do not auto-resubmit |
| Check reveals request was accepted | Proceed to completion state without creating a new request |
| Lookup still inconclusive | Remain on recovery path and keep using the same reconciliation identifier |
| User refreshes or double-submits | No duplicate side effects thanks to server-side idempotency |
| Return to form after error | Does not run initialization that overwrites the draft |
| Open two flows in two tabs | Data isolated per execution; shared data controlled |
| Execution expired | Standalone recovery page works without promising recovery of session-only data |
| Subflow ends | Parent flow receives needed output and displays parent screen messages |

One point requiring dedicated verification is whether messages display properly after redirects under your actual configuration. Test field errors, global errors, and returning to the same `view-state`; do not conclude everything works merely because the action called `addMessage()`.

## 9. Guiding Principles to Remember

In Spring Web Flow, recovery is part of the journey model. `MessageContext` explains the situation; scopes retain data for the right lifecycle; states and transitions bound the next allowed actions; and the service layer confirms outcomes and prevents duplicate side effects.

When designing an error branch, define all four simultaneously: **what the user will read, what data remains intact, what business truth is known, and which events may proceed**. Answering these four turns an error screen into a usable recovery step.
