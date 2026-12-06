# Keeping Expressions Limited to Testable Orchestration Logic

In the **SPRING_WEB_FLOW** module, expressions let flows read scope data, invoke actions, assign results, and pick the next branch. They keep flow definitions concise, yet cramming complex business rules into a single EL expression makes a flow hard to read, hard to test, and hard to recover on failure. The principle of this article is keeping expressions at the orchestration level: reading a value, calling a clearly named operation, or checking a simple condition; and placing business rules in Java services that can be tested independently.

## 1. What Role Do Expressions Play in Spring Web Flow?

Spring Web Flow uses an expression language (EL) to connect flow definitions with application data and beans. Depending on the version and `FlowBuilderServices` configuration, an application uses the corresponding EL dialect. Accordingly, use syntax matching the configured expression parser and avoid mixing features exclusive to one dialect unless enabled.

Expressions commonly appear in a few places:

| Location | Role of the Expression | Example |
|---|---|---|
| `<evaluate>` | Invokes an action or service, captures result | `bookingAction.load` |
| `result` attribute of `<evaluate>` | Stores result in scope | `flowScope.booking` |
| `<set>` | Assigns a value into scope | `flowScope.source` |
| `<if>` inside `decision-state` | Checks condition to select a state | `flowScope.manualReviewRequired` |
| Attributes like `model` on `view-state` | Specifies data bound to the view | `booking` |

These expressions describe how data moves through the flow. They should not become the place where multi-step business workflows, complex calculations, or direct infrastructure access are implemented.

## 2. The Boundary Between Orchestration and Business Logic

A flow should answer questions like: which step runs first, which outcome leads to which state, which data needs to survive across steps, and when to display a view. Java services should answer questions like: is the booking approved, what is the final price, is the user authorized to perform the operation, and can the data be updated in the current transaction.

For example, the following condition is easy to read and verify:

```xml
<decision-state id="routeBooking">
    <if test="flowScope.manualReviewRequired"
        then="manualReview"
        else="confirmBooking" />
</decision-state>
```

The flow merely reads a precomputed boolean result. The next snippet might run under a suitable expression parser, yet forces the flow to carry business policy responsibility:

```xml
<decision-state id="routeBooking">
    <if test="flowScope.booking.total &gt;= 10000000 and
              flowScope.booking.customer.riskScore &gt; 70 and
              bookingPolicy.hasNoManualReviewExemption(flowScope.booking.customer)"
        then="manualReview"
        else="confirmBooking" />
</decision-state>
```

Long conditions traverse multiple data paths, call beans, and embed policy thresholds. Whenever policy changes, developers have to read EL inside XML and struggle to write focused unit tests per edge case. Move that rule into a service so the flow only consumes the outcome.

A helpful separation of responsibilities:

- **Flow definition:** describes state order, events, transitions, subflows, and scopes to retain.
- **Expressions:** read or write a value, invoke a clearly named method, store results in scope, or check a simple condition.
- **Business services:** enforce domain rules, authorization, state invariants, calculations, and data-operation coordination.
- **Repositories or infrastructure clients:** access databases and external systems through services.

## 3. Call the Service Once, Store the Result, Then Route

Suppose bookings must be classified to route either to confirmation or manual review. Create a service holding the policy:

```java
import java.math.BigDecimal;

public class BookingRoutingService {

    public boolean requiresManualReview(Booking booking) {
        if (booking == null) {
            throw new IllegalArgumentException("Booking is required");
        }

        boolean highValue = booking.getTotal().compareTo(
                new BigDecimal("10000000")) >= 0;
        boolean highRisk = booking.getCustomer().getRiskScore() > 70;

        return highValue || highRisk;
    }
}
```

The flow invokes the service in an `action-state`, saves the result in `flowScope`, and uses a `decision-state` to branch:

```xml
<action-state id="classifyBooking">
    <evaluate expression="bookingRoutingService.requiresManualReview(flowScope.booking)"
              result="flowScope.manualReviewRequired" />
    <transition on="success" to="routeBooking" />
</action-state>

<decision-state id="routeBooking">
    <if test="flowScope.manualReviewRequired"
        then="manualReview"
        else="confirmBooking" />
</decision-state>

<view-state id="manualReview" view="booking/manual-review" />
<view-state id="confirmBooking" view="booking/confirm" />
```

In this example, EL only invokes a clearly named method and stores a boolean result. `decision-state` does not recompute policy; it simply routes on the result. The service can be unit tested with high-value bookings, high-risk customers, normal cases, and invalid inputs without starting a flow.

If a method needs to coordinate multiple steps or has several error outcomes, place it inside an action class and invoke the action from `<evaluate>`. The flow still receives outcomes via events and scopes. Never chain multiple service calls, nested computations, and ternary operators into a single `expression` attribute.

## 4. Keep Expressions Simple in Every Flow Construct

### 4.1. `<evaluate>` to Call a Clearly Named Operation

An `<evaluate>` should represent one recognizable action. Example loading a booking and storing the result:

```xml
<action-state id="loadBooking">
    <evaluate expression="bookingService.findById(flowScope.bookingId)"
              result="flowScope.booking" />
    <transition on="success" to="editBooking" />
</action-state>
```

Method name `findById` communicates what the operation does; `result` shows where the output is stored. If a missing booking is a business case needing distinct handling, use an action returning a `notFound` event or an explicit result object so the flow has a matching transition. Never rely on a long expression to check null, re-query a repository, and build messages all in one spot.

### 4.2. `<set>` for Small Data Assignments

`<set>` suits simple values serving orchestration, such as marking where the flow launched from:

```xml
<on-entry>
    <set name="flowScope.source" value="'checkout'" />
</on-entry>
```

String literals sit inside single quotes within the XML attribute. `<set>` can assign a flag or default value. If data normalization, multi-field calculation, or business rules are required, call a service/action instead of turning `<set>` into a complex expression.

### 4.3. `<if>` for Branching with a Readable Condition

Conditions in `decision-state` should be brief and read like a sentence. Example:

```xml
<decision-state id="checkBooking">
    <if test="flowScope.booking != null and flowScope.booking.active"
        then="editBooking"
        else="bookingUnavailable" />
</decision-state>
```

This condition checks two obvious states of flow data. If a condition begins accumulating multiple rules, repeated method calls, or cross-system dependencies, compute the result in a preceding service. In XML, escape special characters inside expressions—such as `&gt;` for `>` and `&amp;&amp;` if the dialect requires `&&`.

### 4.4. The `model` Attribute to Connect Views with Data

A `view-state` model declaration should name the object the view binds to:

```xml
<view-state id="editBooking" view="booking/edit" model="booking">
    <transition on="save" to="saveBooking" bind="true" validate="true" />
</view-state>
```

Place `booking` into the right scope before entering the view. Let Web Flow handle binding and validation per view/transition settings. Do not turn the `model` expression into a place that loads data, checks permissions, and mutates booking status.

## 5. Naming Variables and Expressions for Readability

Scope variable names form part of the contract between states. Clear names tell readers whether a value is raw input, a computed result, or a routing flag.

| Clear Name | Role |
|---|---|
| `flowScope.booking` | Booking currently being processed |
| `flowScope.bookingId` | Identifier used to load the booking |
| `flowScope.manualReviewRequired` | Boolean policy outcome |
| `flowScope.quote` | Quote produced in an earlier step |
| `flowScope.saveOutcome` | Save operation outcome if the flow retains it for display |

Name variables after business meaning; avoid vague names like `x`, `data`, `flag1`, or `result2`. Useful conventions include:

1. Use explicit scope prefixes like `flowScope`, `viewScope`, or `requestScope` when reading/writing in EL.
2. Name booleans as questions or states, such as `isEligible` or `manualReviewRequired`.
3. Use action-oriented method names, such as `calculateQuote`, `loadBooking`, or `requiresManualReview`.
4. Place results in scope only when later states truly need them; single-call values do not need to live for the whole flow.
5. Avoid reusing the same variable for both raw input and transformed output if doing so obscures the original meaning.

## 6. Choose Scopes by Lifecycle, Not Convenience

Expressions can read and write Spring Web Flow scopes. Choose the scope based on where data needs to live:

| Scope | When to Use | Example |
|---|---|---|
| `requestScope` | Within the current request | Temporary value for processing a single submission |
| `viewScope` | Within a single `view-state` | Auxiliary UI state on an edit screen |
| `flowScope` | Across multiple states of the current flow | Booking, quote, routing flags |
| `conversationScope` | Across an entire conversation spanning parent and child flows | Shared context between related flows |
| `flashScope` | Passing temporary data to the very next render | Completion notice |

For example, `manualReviewRequired` is created in `classifyBooking` and consumed in `routeBooking`, so `flowScope` fits well. A notice meant only for the next screen can use `flashScope`. Avoid storing huge objects or sensitive data in long-lived scopes merely to avoid reloading; usually it is better to store an ID and fetch fresh data from a service at the step where it is needed.

## 7. Expressions to Avoid

The following patterns make flows hard to maintain:

**Nested conditional chains:**

```xml
<if test="flowScope.booking == null ? false :
          (flowScope.booking.cancelled ? false :
          (flowScope.booking.total &gt; 10000000 ? true :
          bookingPolicy.requiresExtraCheck(flowScope.booking)))"
    then="manualReview"
    else="confirmBooking" />
```

Move this classification into a service method returning a boolean or an explicit routing outcome.

**Calling multiple services in a single expression:**

```xml
<evaluate expression="bookingService.load(flowScope.bookingId).customer.refreshRisk().calculateLimit()"
          result="flowScope.limit" />
```

Chaining calls like this hides multiple steps, obscures which step failed, and can cause subtle side effects. Write a clearly named orchestration method in a service/action with explicit error handling and transactions.

**Performing side effects inside conditions:**

```xml
<if test="bookingService.reserveInventory(flowScope.booking)"
    then="confirmBooking"
    else="outOfStock" />
```

Conditions in a `decision-state` should be safely repeatable checks. Calling a side-effecting `reserveInventory` inside `test` mutates system state simply while evaluating a branch condition. Instead, execute the reservation in an `action-state`, receive `reserved` or `unavailable` events, and route via transitions.

## 8. Security When Using EL

Expressions execute in the application context and can access beans and data permitted by configuration. Therefore:

- Never accept raw EL/SpEL expressions from users, query strings, or stored data and evaluate them as code.
- Never use user input as dynamic bean names, method names, or property names.
- Keep beans accessible from flows scoped strictly to what is needed; avoid exposing administrative services or sensitive objects unnecessarily.
- Enforce permissions in business services at action execution time. Reaching a state or expression does not prove the user is authorized for the operation.
- Never place secrets, tokens, payment credentials, or full authentication objects into scope solely for convenient EL access.

If an operation must vary based on input, map input values against an explicit allowlist in Java. For example, `operation="approve"` can map to a predefined `approve` method; any unknown value must be rejected. Never let external data arbitrarily decide which method gets invoked.

## 9. Handling Errors Without Complicating Expressions

EL is not the right place to catch exceptions, retry operations, or recover transactions. Move operations that can fail into actions/services and normalize outcomes into events the flow understands.

For example, an action validating and saving a booking can return events:

```java
public Event save(RequestContext context) throws Exception {
    Booking booking = (Booking) context.getFlowScope().get("booking");

    try {
        bookingService.save(booking);
        return success();
    } catch (BookingConflictException ex) {
        context.getMessageContext().addMessage(
            new MessageBuilder().error()
                .defaultText("Data has changed. Please reload before saving.")
                .build()
        );
        return error();
    }
}
```

The flow routes based on the event:

```xml
<action-state id="saveBooking">
    <evaluate expression="bookingAction.save" />
    <transition on="success" to="bookingSaved" />
    <transition on="error" to="editBooking" />
</action-state>
```

Here the expression simply invokes one action. The action handles the anticipated conflict and returns an `error` event; unexpected technical failures should be logged and handled by the application's exception mechanism. Write operations should run inside service transactions with duplicate-submission protection if users can resubmit requests.

## 10. Testing Expressions and Orchestration Flows

Separating business rules from EL enables testing at two levels:

**Unit tests for services:** test policy rules with standalone inputs without starting a flow. For `requiresManualReview`, test high-value bookings, high-risk customers, normal bookings, missing data, and boundary thresholds just below, at, and above the limit.

**Flow tests for orchestration:** start the flow, populate scope or send events via `MockExternalContext`, and verify the target state. Test both branches of `decision-state`, uninitialized values, action errors, and validation failures. Mock services to verify the flow invokes the right method exactly once.

A practical testing checklist:

- Expressions read from the exact expected scope and property name.
- `<evaluate>` writes results to the proper scope via `result`.
- `decision-state` picks the right branch for both `true` and `false`.
- Null or invalid data is handled before expressions traverse deep properties.
- Validation failures keep the user on the `view-state` without triggering write actions.
- Business errors emit appropriate events and messages; technical errors are never masked as fake successes.
- Resubmissions do not trigger duplicate side effects.
- Users cannot control bean names, method names, or executed expression bodies.

When diagnosing EL errors, read the error message alongside the active state and scope contents. Frequent mistakes include misspelled variables, wrong scopes, missing properties, incompatible types, and syntax unsupported by the active expression parser. Keeping expressions short speeds up pinpointing mistakes.

## 11. Review Process Before Adding an Expression to a Flow

Before keeping an expression inside a flow definition, ask:

1. Can it be read and understood in one pass? If you must trace nested operators or chained calls, extract it.
2. Does it only read/write data or call one clearly named operation? If it computes business policy, move it into a service.
3. Is the result stored in the scope with the right lifecycle? Retain only data needed by subsequent states.
4. Can it be re-evaluated without side effects? Conditions in `decision-state` should be pure checks.
5. Can the rule be unit tested without starting a flow? If not, the boundary between EL and business logic may be blurred.
6. Could user input alter the bean name, method name, or expression? If so, restrict choices and validate in Java.

In Spring Web Flow, well-crafted expressions make the flow's journey crystal clear: which action runs, where results are saved, and which condition picks the next state. Keeping EL concise, placing policy in services, and testing both layers independently yields flows that are easy to read, easy to evolve, and resilient when any step fails.
