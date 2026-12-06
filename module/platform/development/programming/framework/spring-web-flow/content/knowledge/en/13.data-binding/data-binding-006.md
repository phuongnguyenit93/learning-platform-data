# Declaring outputs on flows and appropriate end-states

A Spring Web Flow flow typically receives input data, guides the user through several steps, and ends with an outcome. For example, a hotel booking flow receives `hotelId`, collects check-in dates and guest count, and returns `bookingId` if booking succeeds. If the user cancels, the flow ends with a different outcome and without a booking ID.

To let the caller receive results, the flow needs an **output contract**. In Spring Web Flow, output attributes are declared inside each `<end-state>`. The end-state's ID determines the **outcome**, while `<output>` elements inside it define the **data returned for that outcome**. When the flow is a top-level flow, results can be handled by Spring MVC/`FlowHandler`; when the flow is a subflow, the parent flow receives the outcome as an event and reads output attributes via `currentEvent.attributes`.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish a flow outcome from an output attribute.
2. Declare `<output>` inside the right `<end-state>`.
3. Understand how an output defaults to reading from flow scope by attribute name.
4. Use the `value` attribute to map an internal variable to a public output name.
5. Design distinct outputs for success, cancellation, and rejection branches.
6. Receive subflow outputs via `currentEvent.attributes`.
7. Handle top-level flow outcomes in `FlowHandler` or MVC flash scope.
8. Test both outcomes and output values, including cases with no outputs.

## 2. Flows have an input/output contract

A flow can be envisioned as an operation that receives data and returns a result:

```java
FlowOutcome bookingFlow(Map<String, Object> inputAttributes);

// FlowOutcome has two conceptual parts:
// - name: outcome, e.g., "bookingConfirmed" or "bookingCancelled"
// - outputAttributes: data accompanying the outcome, e.g., bookingId
```

This is a mental model for understanding the contract, not a Java signature your application implements. In XML, inputs are declared at the flow level with `<input>`; outputs are declared on an end-state with `<output>`.

| Component | Role | Example |
| --- | --- | --- |
| Flow input | Data provided by the caller at launch | `hotelId = 42` |
| Flow state | Internal state while the journey runs | `booking`, `guestForm` |
| End-state ID | Result name when the flow ends | `bookingConfirmed` |
| Output attribute | Data exposed to the caller on that outcome | `bookingId = 915` |

Example:

```text
Outcome: bookingConfirmed
Output:
  bookingId: 915
```

These two values mean different things. `bookingConfirmed` is the ending branch name; `bookingId` is the data exported along with that branch. A flow can have multiple outcomes, each with its own set of output attributes.

## 3. Declaring outputs on an end-state

The `<output>` tag lives inside the `<end-state>` it belongs to:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" />
</end-state>
```

When the flow reaches `bookingConfirmed`, Web Flow looks up `bookingId` in flow scope and puts its value into the outcome's output attributes.

Suppose the flow already has:

```xml
<on-start>
    <evaluate expression="bookingService.createBooking(hotelId)"
              result="flowScope.booking" />
    <set name="flowScope.bookingId" value="booking.id" />
</on-start>

<end-state id="bookingConfirmed">
    <output name="bookingId" />
</end-state>
```

Because the output does not specify `value`, the value is taken from the flow scope variable with the same name, `bookingId`.

### 3.1. When is the `value` attribute needed?

Usually internal objects have their own structure, while the caller only wants a stable output name. In that case, use `value` to specify the source expression:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="booking.id" />
    <output name="confirmationNumber"
            value="booking.confirmationNumber" />
</end-state>
```

In this example:

- `name="bookingId"` is the output name visible to the caller.
- `value="booking.id"` is the expression reading the value from the internal object.
- `name="confirmationNumber"` is another output, read from `booking.confirmationNumber`.

With this mapping, the caller does not need to know which scope the flow stores `booking` in or its internal class structure. The public contract can remain stable while the flow reorganizes its internal data.

### 3.2. Output names do not have to match internal variable names

Example:

```xml
<end-state id="completed">
    <output name="resultId" value="flowScope.persistedRecord.id" />
</end-state>
```

Internally the flow uses `persistedRecord.id`, while the caller only sees `resultId`. This reduces coupling between caller and implementation.

### 3.3. Outputs must be declared on the appropriate outcome

Do not declare an output on one end-state and assume it automatically appears on all other end-states:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="booking.id" />
</end-state>

<end-state id="bookingCancelled" />
```

On `bookingConfirmed`, the caller can receive `bookingId`. On `bookingCancelled`, the flow does not expose `bookingId`. The caller must check the outcome to know which outputs are guaranteed.

## 4. Distinguishing flow root and end-states

The lesson title mentions flow and end-state outputs, so be precise about where declarations go: **output attributes are defined inside end-states representing individual flow outcomes**, not as a standalone `<output>` tag placed arbitrarily under `<flow>`.

The flow root defines the overall journey contract: inputs at the flow level and the outcomes its end-states can return. Each end-state defines the outputs attached to its own outcome.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <!-- Flow inputs are declared at flow level. -->
    <input name="hotelId" type="long" required="true" />

    <view-state id="reviewBooking">
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <!-- Output appears only on the success outcome. -->
    <end-state id="bookingConfirmed">
        <output name="bookingId" value="booking.id" />
    </end-state>

    <!-- Cancel outcome promises no bookingId. -->
    <end-state id="bookingCancelled" />
</flow>
```

Read this contract as:

| Level | Declaration | Meaning |
| --- | --- | --- |
| Flow root | `<input name="hotelId"/>` | Flow needs `hotelId` to start |
| End-state `bookingConfirmed` | `<output name="bookingId" .../>` | On success, return `bookingId` |
| End-state `bookingCancelled` | No output | On cancel, return only the outcome |

Do not add an `<output>` at the root to "apply globally" to every outcome. If two end-states need to return the same kind of data, declare the output on each appropriate end-state or redesign the contract so each branch has clear semantics.

## 5. Full example: hotel booking flow

Suppose a user picks a hotel, enters details, and confirms. The flow must return `bookingId` and `confirmationNumber` when booking succeeds; when the user cancels, it returns only the `bookingCancelled` outcome.

### 5.1. Flow definition

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="hotelId" type="long" required="true" />

    <on-start>
        <evaluate expression="bookingService.createBooking(hotelId, currentUser.name)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="enterBookingDetails" model="booking">
        <transition on="submit" to="reviewBooking" />
        <transition on="cancel" to="bookingCancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewBooking">
        <transition on="confirm" to="confirmBooking" />
        <transition on="revise" to="enterBookingDetails" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <action-state id="confirmBooking">
        <evaluate expression="bookingService.confirm(booking)"
                  result="flowScope.confirmation" />
        <transition on="success" to="bookingConfirmed" />
    </action-state>

    <end-state id="bookingConfirmed">
        <output name="bookingId" value="confirmation.bookingId" />
        <output name="confirmationNumber"
                value="confirmation.confirmationNumber" />
    </end-state>

    <end-state id="bookingCancelled" />
</flow>
```

This example assumes `bookingService.createBooking` builds a draft in flow scope and `bookingService.confirm` returns a `confirmation` object after saving successfully. In a real project, beans, views, and data types must be provided by the application.

### 5.2. Contract of the two outcomes

```text
bookingConfirmed:
  bookingId: Long
  confirmationNumber: String

bookingCancelled:
  (no output attributes)
```

The caller can handle success without reading the entire `booking` object. On cancellation, the caller must not assume `bookingId` exists in the output.

### 5.3. Why read output from `confirmation` instead of `booking`?

`booking` is the flow's draft object. `confirmation` is the result returned by the service after confirmation succeeds. Sourcing outputs from `confirmation` makes it explicit that the ID and confirmation number were generated after persistence. Using `booking.id` before being sure the transaction succeeded risks exposing data that does not reflect the final business outcome.

## 6. Top-level flow results

When a flow is invoked directly via Spring MVC, it finishes with a `FlowExecutionOutcome`. This result contains the outcome name and output attributes.

A custom `FlowHandler` can read the result to redirect the user:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("bookingConfirmed".equals(outcome.getId())) {
            Object bookingId = outcome.getOutput().get("bookingId");
            return "contextRelative:/bookings/" + bookingId;
        }

        return "contextRelative:/hotels";
    }
}
```

This example targets Jakarta Servlet API applications; older apps using `javax.servlet` will have different imports. The `FlowHandler` bean must be registered under a name matching the flow ID it handles.

### 6.1. Do not confuse outcome ID with output attributes

Inside the handler:

- `outcome.getId()` returns the end-state ID, e.g., `bookingConfirmed`.
- `outcome.getOutput().get("bookingId")` retrieves the output attribute named `bookingId`.

Do not write:

```java
// Wrong meaning: bookingId is not an outcome ID.
if ("bookingId".equals(outcome.getId())) {
    // ...
}
```

To navigate based on the business result, check the outcome first, then read the outputs that end-state guarantees.

### 6.2. When there is no custom FlowHandler

An application can still let `FlowHandlerAdapter` handle outcomes via default behavior or redirects declared in the flow. However, if a controller needs the newly created ID, there must be an explicit way to pass the output; never try to read `flowScope` directly after the flow has ended, because flow scope has already been destroyed with the execution.

## 7. Saving outputs to MVC flash scope

When an end-state performs an internal redirect, Spring Web Flow offers an option to save output attributes into **Spring MVC flash scope**. This is useful when the flow ends and redirects to a controller rendering a summary page.

Example end-state:

```xml
<end-state id="finish" view="externalRedirect:summary">
    <output name="confirmationNumber"
            value="booking.confirmationNumber" />
</end-state>
```

In the `FlowHandlerAdapter` configuration:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
    <property name="saveOutputToFlashScopeOnRedirect" value="true" />
</bean>
```

With `saveOutputToFlashScopeOnRedirect` enabled, outputs become available on the next request via Spring MVC's flash attributes mechanism. Per the Spring Web Flow documentation, this option is **disabled by default for backward compatibility**. Check your framework version and configure it explicitly if your application relies on this behavior.

Do not confuse MVC flash scope with Web Flow `flashScope`:

| Mechanism | Where it belongs | Lifecycle |
| --- | --- | --- |
| Web Flow `flashScope` | Flow execution context | Cleared after each view render |
| Spring MVC flash attributes | MVC redirect / next request | Intended for data carried across a redirect |
| Flow output attributes | End-state result | Returned when the flow ends |

Output attributes are the flow's result data. Copying them into MVC flash scope is an integration convenience and does not alter the end-state contract.

## 8. Subflow outputs

When a flow is invoked as a subflow, the parent flow waits for the child flow to end. **The child flow's end-state ID becomes the event** the parent flow uses to select its next transition. If the child end-state declares outputs, the parent flow can read those values inside the transition via `currentEvent.attributes`.

### 8.1. Child flow returning outputs

Example `create-guest-flow.xml`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="bookingId" type="long" required="true" />

    <on-start>
        <evaluate expression="guestService.createForm(bookingId)"
                  result="flowScope.guestForm" />
    </on-start>

    <view-state id="enterGuest" model="guestForm">
        <transition on="save" to="saveGuest" />
        <transition on="cancel" to="guestCreationCancelled"
                    bind="false" validate="false" />
    </view-state>

    <action-state id="saveGuest">
        <evaluate expression="guestService.addGuest(bookingId, guestForm)"
                  result="flowScope.guest" />
        <transition on="success" to="guestCreated" />
    </action-state>

    <end-state id="guestCreated">
        <output name="guest" value="flowScope.guest" />
    </end-state>

    <end-state id="guestCreationCancelled" />
</flow>
```

On the `guestCreated` outcome, the child flow returns the `guest` object. On `guestCreationCancelled`, there is no `guest` output.

### 8.2. Parent flow receiving outputs

In the parent `booking` flow:

```xml
<subflow-state id="addGuest" subflow="create-guest">
    <input name="bookingId" value="flowScope.booking.id" />

    <transition on="guestCreated" to="reviewBooking">
        <evaluate expression="booking.guests.add(currentEvent.attributes.guest)" />
    </transition>

    <transition on="guestCreationCancelled" to="reviewBooking" />
</subflow-state>
```

When the child flow ends:

- The event ID is `guestCreated` or `guestCreationCancelled`.
- If the event is `guestCreated`, the `guest` output can be read via `currentEvent.attributes.guest`.
- If the event is `guestCreationCancelled`, do not read `currentEvent.attributes.guest`, because the cancel end-state did not declare that output.

### 8.3. Outcome and output in a subflow are not the same thing

| Child flow end-state | Event in parent flow | Output attributes |
| --- | --- | --- |
| `guestCreated` | `guestCreated` | `guest` |
| `guestCreationCancelled` | `guestCreationCancelled` | None |

The parent flow transitions based on the **event ID**, and then reads **output attributes** if that outcome provides them. Do not use an output name as the `on` value unless the end-state actually shares that exact ID.

## 9. Designing different outputs per end-state

A flow can end with several business outcomes:

```xml
<end-state id="approved">
    <output name="requestId" value="flowScope.request.id" />
    <output name="approvedBy" value="currentUser.name" />
</end-state>

<end-state id="rejected">
    <output name="requestId" value="flowScope.request.id" />
    <output name="reasonCode" value="flowScope.rejection.reasonCode" />
</end-state>

<end-state id="cancelled" />
```

Result contract:

| Outcome | Committed outputs |
| --- | --- |
| `approved` | `requestId`, `approvedBy` |
| `rejected` | `requestId`, `reasonCode` |
| `cancelled` | No outputs |

This design lets callers handle outcomes cleanly:

- `approved`: record the approver and navigate to the result page.
- `rejected`: display the rejection reason.
- `cancelled`: return to the previous screen without processing result data.

### 9.1. Should every outcome return the same output?

Return an output across multiple end-states only if the value is meaningful and exists on every branch. For example, `requestId` can appear on both `approved` and `rejected` because both operate on the same request. However, `approvedBy` should not appear on `cancelled` when nobody approved anything.

If callers need a common piece of data, declare the output on each end-state that guarantees it. Never rely on assuming flow scope survives after completion.

### 9.2. Null output vs. absent output

There is a difference between:

- An output attribute is declared, yet its source expression evaluates to `null`.
- An output attribute is not declared in the end-state at all.

In the first case, the caller has the attribute name in the contract, though its value may be null. In the second case, the caller must not assume the attribute is present. Good design avoids exporting nulls unless needed, or documents clearly what `null` means.

## 10. Output naming conventions

Output names are part of a flow's API. If multiple callers invoke the same subflow, stable output names shield callers from internal implementation details.

Best practices:

1. Name outputs after business concepts, e.g., `bookingId`, `guest`, `verifiedContactId`.
2. Keep data types stable across flow versions.
3. Use consistent output names across outcomes with similar semantics.
4. Export only the data callers genuinely need.
5. Never export entire flow scopes or objects containing sensitive data.
6. Document which outputs exist on each end-state.

Avoid generic names like `result`, `data`, or `value` when callers must distinguish multiple pieces of data. Also avoid coupling output names to internal field names that may change later.

## 11. Outputs and scopes: source data must exist when the flow ends

When Web Flow reaches an end-state, it evaluates the `value` expression to populate output attributes. Therefore, the data source must exist and be accessible at completion time.

Example:

```xml
<end-state id="completed">
    <output name="orderId" value="flowScope.order.id" />
</end-state>
```

For this expression to work:

- `flowScope.order` must be initialized before entering the end-state.
- `order.id` must be populated according to the business contract.
- The service saving the order must complete successfully before the flow ends at `completed`.

If a source variable lived in `viewScope` of a state that was already exited, do not rely on it when ending in another state. Data to export should generally live in flow scope or be loaded from a reliable service at the right time.

### 11.1. Do not use outputs in place of durable persistence

Outputs are merely result data returned to the caller. They do not save records to a database, replace transactions, or persist state across days. If the caller needs to query the order after the flow ends, export the ID; load full details from a service/database.

### 11.2. Export only necessary DTOs/IDs

Example:

```xml
<end-state id="completed">
    <output name="orderId" value="flowScope.order.id" />
    <output name="status" value="flowScope.order.status" />
</end-state>
```

Avoid passing entities with lazy associations, persistence contexts, or sensitive fields to the parent flow or MVC if the caller only needs an ID. A small DTO reduces coupling and serialization risks.

## 12. Common mistakes when declaring outputs

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Caller does not receive `bookingId` | End-state omits output declaration | Add `<output>` inside the success end-state |
| Output is null | Source variable unassigned or wrong `value` expression | Check service result and expression |
| Output reads the wrong variable | `value` omitted while a same-named variable holds something else | Declare `value` explicitly |
| Flow cancelled yet caller reads `bookingId` | Caller assumes success outputs exist on all outcomes | Branch on outcome before reading outputs |
| Parent flow does not see `guest` | Child end-state omits `guest` output | Add output to the right child end-state |
| Parent transition never fires | `on` does not match child end-state ID | Verify child flow outcome names |
| `FlowHandler` redirects wrongly | Mixing up output name and outcome ID | Compare `outcome.getId()`, then read output map |
| MVC controller misses flash attribute | `saveOutputToFlashScopeOnRedirect` disabled or unsupported redirect | Check `FlowHandlerAdapter` and redirect style |
| Output holds an oversized object | Returning an entire entity/flow model | Export only an ID or small DTO |
| Renaming output breaks callers | Breaking change to public contract | Update callers/tests together or keep a transition alias |

### 12.1. Wrong declaration placement

Never place `<output>` directly under the flow root:

```xml
<!-- Semantically wrong: outputs belong to a specific end-state. -->
<flow xmlns="http://www.springframework.org/schema/webflow">
    <output name="bookingId" value="booking.id" />
</flow>
```

Place it inside an end-state:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <end-state id="bookingConfirmed">
        <output name="bookingId" value="booking.id" />
    </end-state>
</flow>
```

### 12.2. Confusing end-state ID with output name

Poor:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingConfirmed" value="booking.id" />
</end-state>
```

This is conceptually valid if you truly wanted an output attribute named identically to the outcome, but it usually causes confusion. Clearer:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="booking.id" />
</end-state>
```

Callers use `bookingConfirmed` to identify the outcome and `bookingId` to retrieve the ID.

## 13. Evolving output contracts safely

A flow may have multiple callers: controllers, parent flows, or integration tests. Changing an output name is therefore an API change.

Suppose version 1 has:

```xml
<end-state id="confirmed">
    <output name="bookingId" value="booking.id" />
</end-state>
```

A later version wants to rename it to `reservationId`. If older callers still read `bookingId`, the data will no longer be found.

A transitional approach can export both names temporarily:

```xml
<end-state id="confirmed">
    <output name="bookingId" value="booking.id" />
    <output name="reservationId" value="booking.id" />
</end-state>
```

Once callers have migrated to `reservationId`, you can remove the old alias in a controlled change. Only remove it after all callers have been verified and tested.

## 14. Testing outputs per outcome

A test that only checks whether the flow ended is insufficient. Verify all of:

- Actual end-state ID.
- Output attribute names.
- Value and type of each output.
- Outputs that must not be emitted on cancel/reject branches.

### 14.1. Test matrix

| Test case | Outcome | Expected output |
| --- | --- | --- |
| Booking confirmation succeeds | `bookingConfirmed` | `bookingId` and `confirmationNumber` |
| User cancels before confirming | `bookingCancelled` | No required output |
| Guest created successfully in subflow | `guestCreated` | `guest` |
| Guest creation cancelled | `guestCreationCancelled` | No `guest` |
| Request approved | `approved` | `requestId`, `approvedBy` |
| Request rejected | `rejected` | `requestId`, `reasonCode` |
| Broken output expression | Success outcome | Test catches missing/null output or flow error |
| `FlowHandler` receives outcome | `bookingConfirmed` | Redirect uses the exact `bookingId` |

### 14.2. Flow test skeleton

Spring Web Flow provides `AbstractXmlFlowExecutionTests` and assertions to start flows, signal events, and verify outcomes. The snippet below illustrates the structure; tests must load flow XML, mock services, and prepare data:

```java
public class BookingFlowTests extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createFileResource(
                "src/main/webapp/WEB-INF/flows/booking/booking-flow.xml");
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext builderContext) {
        builderContext.registerBean("bookingService", new StubBookingService());
    }

    public void testBookingConfirmedReturnsBookingId() {
        MutableAttributeMap input = new LocalAttributeMap();
        input.put("hotelId", 42L);

        MockExternalContext context = new MockExternalContext();
        context.setCurrentUser("booking-user");
        startFlow(input, context);
        assertCurrentStateEquals("enterBookingDetails");

        context = new MockExternalContext();
        context.setEventId("submit");
        resumeFlow(context);
        assertCurrentStateEquals("reviewBooking");

        context = new MockExternalContext();
        context.setEventId("confirm");
        resumeFlow(context);
        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("bookingConfirmed");

        FlowExecutionOutcome outcome = getFlowExecutionOutcome();
        assertEquals(Long.valueOf(915L),
                outcome.getOutput().get("bookingId"));
    }
}
```

In Spring Web Flow 3.0.1's XML test support, `getFlowExecutionOutcome()` returns the completed outcome; `getOutput()` returns the output attribute map. Assertions should verify the exact value, such as `bookingId == 915L`, rather than checking only `bookingConfirmed`.

### 14.3. Testing a subflow caller

Tests for a parent flow calling a subflow should include at least two cases:

1. The subflow returns `guestCreated` with output `guest`; the parent reads `currentEvent.attributes.guest` and adds the guest to the booking.
2. The subflow returns `guestCreationCancelled` with no output; the parent returns to the review screen and does not attempt to read `guest`.

The second test catches bugs where code assumes an output is always present even on cancellation.

## 15. Practice exercise

Design a `document-submission` flow with these steps:

1. Receive `applicationId` on startup.
2. User reviews documents and confirms submission.
3. Service persists the dossier and returns `submissionReceipt` containing `receiptId`, `submittedAt`, and `status`.
4. The flow has three outcomes: `submitted`, `returnedForCorrection`, and `cancelled`.

Requirements:

- `submitted` exports `receiptId` and `submittedAt`.
- `returnedForCorrection` exports `applicationId` and `reasonCode`.
- `cancelled` exports no outputs.
- Write a `FlowHandler` that redirects `submitted` to the receipt details page.
- Write a parent flow that calls `document-submission` as a subflow; the parent reads `receiptId` via `currentEvent.attributes`.
- Test all three outcomes and ensure the cancel branch does not read `receiptId`.

**Self-check questions:**

- Why is `<output>` placed inside an end-state instead of globally under the flow root?
- If `name="receiptId"` has no `value`, where does Web Flow look up the value?
- When the child flow ends with `submitted`, is the event in the parent flow `submitted` or `receiptId`?
- Once a top-level flow ends, why shouldn't you try to read `flowScope` again on the next request?
- When renaming an output, which callers need to be updated?

## 16. Pre-release checklist for flow outputs

- [ ] Every end-state has a business-meaningful outcome ID.
- [ ] Outputs are declared only on end-states that need to return data.
- [ ] `name` is stable and reflects the public contract.
- [ ] `value` points to data that already exists and has a value at completion time.
- [ ] If `value` is omitted, a flow-scope variable of the same name is properly populated.
- [ ] Cancel/reject branches do not export success data unless meaningful.
- [ ] Callers check the outcome before reading output attributes.
- [ ] Subflow callers use `currentEvent.attributes` with the exact output name.
- [ ] `FlowHandler`/MVC redirects read top-level flow outputs properly.
- [ ] Large entities, secrets, or sensitive data are never returned.
- [ ] Tests verify both outcomes and output values for every branch.

## 17. Key takeaways

- Flows have an input/output contract; inputs are declared on the flow, while output attributes are declared inside each `<end-state>`.
- The end-state ID is the **outcome name**; `<output name="...">` is the **name of the returned data**.
- If `<output>` omits `value`, Web Flow reads from flow scope using the output name; if `value` is provided, the expression specifies the data source.
- Each end-state's outputs are independent. Callers must inspect the outcome before assuming an output exists.
- When a flow acts as a subflow, its end-state ID becomes an event in the parent flow; outputs are read via `currentEvent.attributes.<outputName>`.
- For top-level flows, `FlowHandler` can inspect outcome and outputs to redirect; MVC flash scope can receive outputs when `saveOutputToFlashScopeOnRedirect` is enabled for matching redirects.
- Outputs are a communication result, not durable storage or transactions. Typically export only small IDs/DTOs so callers can reload full data via services.
- Renaming an output is a contract change; update callers and tests in sync.

### References

- [Spring Web Flow 3.0.x Reference Guide — Input/Output Mapping](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_inputoutput_mapping)
- [Spring Web Flow 3.0.x Reference Guide — Mapping Sub-flow Output](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_mapping_sub_flow_output)
- [Spring Web Flow 3.0.1 Reference Guide — Saving Flow Output to MVC Flash Scope](https://docs.spring.io/spring-webflow/docs/3.0.1/reference/#_saving_flow_output_to_mvc_flash_scope)
- [FlowExecutionOutcome Javadoc — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecutionOutcome.html)
- [FlowHandler Javadoc — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/servlet/FlowHandler.html)
