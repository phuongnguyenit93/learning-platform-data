# Result data in FlowExecutionOutcome

Spring Web Flow drives multi-step web journeys using flows, states, events, and transitions. Along the way, data may be held in request scope, view scope, flow scope, or conversation scope to serve active steps. When a flow finishes, the application often needs to pass part of the result outside the flow—such as a newly created booking ID, a completion status, or a transaction reference code.

**FlowExecutionOutcome** is the object representing the result when a flow execution ends. It provides information about the flow outcome and the output values declared on the end-state. In Spring MVC integration, a **FlowHandler** can receive this outcome to decide the next response, such as redirecting the user to a details page based on the booking ID.

The key point is distinguishing internal flow data from exported result data. Not every variable in flow scope automatically becomes an output. A flow must explicitly declare which values are exported at the end-state so external integration layers receive a small, intentional data contract.

## 1. When does FlowExecutionOutcome appear?

A flow execution can pause at a view-state or action-state to wait for the next request. When the flow reaches an end-state, the execution terminates and Spring Web Flow produces the completion result. **FlowExecutionOutcome** carries the outputs declared for that end-state.

Overall processing flow:

~~~text
Browser / Spring MVC
        |
        v
FlowHandlerAdapter
        |
        v
FlowExecutor
        |
        v
Flow execution
  View-state / Action-state
        |
        | event + transition
        v
     End-state
        |
        | evaluate output expressions
        v
FlowExecutionOutcome
        |
        v
FlowHandler.handleExecutionOutcome(...)
        |
        v
Spring MVC response / redirect
~~~

**FlowExecutionOutcome** only appears when the execution ends. While the flow is paused at a view-state waiting for user input, the application is still working with an active flow execution; there is no final outcome yet to handle.

In Spring MVC, **FlowHandlerAdapter** works with **FlowExecutor**. When the execution finishes, the adapter can invoke the **handleExecutionOutcome(...)** callback on the matching flow handler. The flow handler uses the outputs to pick the next view or URL. If the application does not need custom result handling, it can rely on the handler configuration's default handling.

## 2. Declaring outputs on an end-state

Outputs are declared in the flow definition, inside an end-state. Each **output** element has:

- **name**: the attribute name the receiver will use to read the result.
- **value**: an expression evaluated in the flow's context when the flow finishes.

For example, a booking flow holds a **booking** object in flow scope. After confirmation succeeds, the flow exports the booking ID:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="com.example.booking.Booking"/>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="saveBooking"/>
    </view-state>

    <action-state id="saveBooking">
        <evaluate expression="bookingService.save(booking)"/>
        <transition on="success" to="bookingConfirmed"/>
    </action-state>

    <end-state id="bookingConfirmed">
        <output name="bookingId" value="booking.id"/>
    </end-state>
</flow>
~~~

In this example, the expression **booking.id** is evaluated when the flow reaches the **bookingConfirmed** end-state. The value is placed into the output map under the name **bookingId**. The flow handler can read this value without accessing the entire flow scope directly.

Output names are part of the contract between the flow and the receiving component. Choose business-meaningful, stable names that stay consistent between the flow definition and Java code. Avoid depending on internal variable names or exporting large objects when the receiver only needs an identifier.

If a flow has multiple end-states, each end-state can export outputs appropriate for its outcome. For instance, a completion state might export **bookingId**, while a cancel state might export **cancellationReason**. Receivers should branch on the end-state and verify that an output actually exists before using it.

## 3. Reading outputs in FlowHandler

In Spring MVC integration, you can customize post-flow behavior by extending **AbstractFlowHandler** and overriding **handleExecutionOutcome(...)**.

Example:

~~~java
import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;

public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        Object rawBookingId = outcome.getOutput().get("bookingId");
        if (!(rawBookingId instanceof Number)) {
            return "redirect:/booking";
        }

        long bookingId = ((Number) rawBookingId).longValue();
        return "redirect:/booking/confirmation/" + bookingId;
    }
}
~~~

The flow handler reads the **bookingId** attribute from the output map. If the data is missing or has the wrong type, the handler redirects to a safe fallback page; if valid, it constructs a redirect to the confirmation page.

This example uses **javax.servlet** for matching Spring Framework and Servlet API lines. For applications migrated to Jakarta EE, replace it with the **jakarta.servlet** package matching your Spring version. Spring Web Flow class names and callbacks must also match the library version in your project.

**handleExecutionOutcome(...)** returns a view name or redirect view per Spring MVC's view resolution mechanism. The **redirect:/...** prefix tells Spring MVC to perform a redirect. Output values are not appended to the URL automatically; the flow handler decides how to use them.

The flow handler must be registered as a Spring bean and selected by Spring Web Flow's mapping mechanism for that flow. Exact mapping setup depends on the application's **FlowHandlerMapping** configuration. The key point in the example is the callback receiving **FlowExecutionOutcome**, rather than a regular controller trying to read flow scope itself.

## 4. Distinguishing outputs from flow scopes

Scopes manage data across different lifecycles. Output serves a distinct purpose: exporting a set of values at the moment the flow finishes.

| Data location | Lifecycle | Purpose |
|---|---|---|
| Request scope | A single HTTP request | Temporary data during the current request processing. |
| View scope | While the flow stays in the corresponding view-state | Data serving the current screen. |
| Flow scope | Across the entire flow execution | Business data needed across multiple states. |
| Conversation scope | Within the conversation, optionally shared between parent flow and subflows | Data shared by related flows. |
| End-state output | Produced when the flow finishes | Explicitly exposes values to pass to the flow handler or caller. |

For example, **booking** may live in flow scope throughout entry and confirmation. On completion, the flow exports only **booking.id**. The flow handler takes that ID to build a URL. Fields such as customer name, address, or payment details do not need to be exported if the receiver does not use them.

Output is not a new scope for retaining data during the flow. It is a result generated from output expressions at an end-state. Consequently, you cannot read final outputs from a view-state while the flow has not yet ended.

Outputs are also not written automatically to the HTTP session, query string, or response body. If results must be persisted so users can reopen them later, store business data in appropriate storage and export only the reference key needed.

## 5. Using outputs to return results from a subflow

A subflow is a flow invoked from a parent flow to encapsulate part of a journey, such as collecting an address or verifying identity. When the subflow finishes, the end-state's outputs are the result data the parent flow can receive according to the subflow-state's output mapping configuration.

Conceptual example:

~~~text
Parent flow
    |
    v
Subflow-state: collectAddress
    |
    v
Child flow: address-flow
    |
    | User enters and confirms address
    v
Child end-state
    |
    | output: addressId
    v
Subflow outcome
    |
    v
Parent flow receives result
    |
    v
Next state
~~~

In the child flow, declare outputs on the end-state:

~~~xml
<end-state id="addressConfirmed">
    <output name="addressId" value="address.id"/>
</end-state>
~~~

The parent flow declares a subflow-state to call the child flow and transitions on the end-states returned by the child:

~~~xml
<subflow-state id="collectAddress" subflow="address">
    <transition on="addressConfirmed" to="reviewOrder"/>
</subflow-state>
~~~

Child flow outputs are passed through the subflow-state's output mapping mechanism for the parent flow to consume after the subflow finishes. With default mapping, an exposed attribute such as **addressId** can be accessed in the parent flow's context under that name. If the application needs to rename or filter data, configure the corresponding output mapper per the schema and API of your Spring Web Flow version.

When designing the contract between parent and child flows, agree on output names, types, and semantics. The child flow should export the minimum data needed by the parent rather than sharing its entire internal object graph directly.

## 6. Choosing appropriate output data types

Outputs are passed from a flow to a flow handler inside the same application. Although not sent automatically to the browser, the data still crosses a boundary between two components and needs a clear contract.

Prefer:

- Strings, numbers, or UUIDs for identifiers and reference codes.
- Enums or stable status values when the receiver needs to distinguish results.
- Small, well-structured DTOs when multiple related fields must be returned.

Avoid exporting:

- ORM entities with lazy-loading associations or circular references.
- Large objects containing unnecessary data.
- Sensitive data such as passwords, tokens, payment details, or personal data not needed by the next step.
- Objects tied to closed sessions, requests, or resources.

Outputs are typically consumed right when the flow ends, but do not assume every object is safe to serialize or retain long-term. If flow executions are persisted or restored under your application's configuration, verify serialization requirements for involved data.

## 7. Validating outputs before using them

A flow handler should treat outputs as input data requiring validation. Even though the flow is defined by your own application, misconfigurations, alternate ending branches, or missing business data can still leave an attribute absent.

When reading outputs:

1. Use the exact attribute name declared in the **name** attribute of the **output** element.
2. Check whether the value is null.
3. Verify the data type before casting.
4. Validate value ranges if used to construct URLs, query data, or drive access decisions.
5. Never treat a received ID as proof that the user is authorized to view the corresponding record; the target endpoint must still check permissions.
6. Explicitly handle cases where the flow ended at another end-state and did not export the expected attribute.

For example, if **bookingId** is used to open a details page, the controller serving that page must still verify that the current user is permitted to view the booking. Never rely solely on the fact that the flow handler received the ID.

Do not interpolate an unchecked output string directly into a redirect URL. For numeric IDs, verify the value is a **Number** and convert to an appropriate numeric type. For string codes, restrict formats or URL-encode properly before use.

## 8. Common mistakes

### Forgetting to declare output on the end-state

Flow scope may hold **booking**, but if the end-state does not declare an output, the flow handler will have no **bookingId** attribute to read. Add an **output** element to the end-state and verify the expression evaluates properly.

### Confusing variable names with output names

The flow variable is **booking**, while the output name might be **bookingId**. Receivers must read using the output's **name** attribute rather than guessing from flow variable names.

### Reading outputs before the flow ends

Outputs are produced when the flow enters an end-state. If you need data while the flow is still running, use flow scope, view scope, or another appropriate exchange mechanism.

### One ending branch does not provide all outputs

If a flow has multiple end-states, not every branch will have **bookingId**. The flow handler must inspect the outcome status and output values, or design a consistent result contract across branches.

### Exporting an entire entity

Putting a large entity into outputs increases coupling between the flow and its receiver, risks lazy-loading errors, and may leak sensitive fields. Export only an ID or minimal DTO.

### Treating outputs as already authorized

Outputs are merely result data from the flow. They do not replace access control checks in controllers, services, or redirect target endpoints.

### Confusing outputs with an HTTP response

**FlowExecutionOutcome** does not automatically send JSON, HTML, or query parameters to the browser. The flow handler or downstream integration layer must decide how to turn the result into an HTTP response.

## 9. Testing FlowExecutionOutcome

Write tests for both the flow definition and the flow handler. The goal is to confirm that end-states export the right data, outcomes hold expected values, and receivers handle missing or mistyped values.

Cases to verify:

1. **Success completion.** The flow reaches the success end-state and the output contains **bookingId** matching the saved booking.
2. **Alternate branch completion.** Cancelled or rejected flows are not assumed to have **bookingId** if that branch does not export it.
3. **Broken output expression.** Configuration referencing a nonexistent property is caught in tests or at flow execution.
4. **Missing or null output.** The flow handler returns an appropriate fallback response without throwing a cast exception.
5. **Wrong output type.** The handler rejects invalid data rather than using it directly to build a URL.
6. **Post-outcome redirect.** Verify Spring MVC produces the expected redirect and the target endpoint enforces authorization.
7. **Subflow outputs.** The parent flow receives the exact values published and mapped by the child flow.
8. **Data isolation.** Only declared values appear in outputs; other internal variables remain scoped to the flow.

At integration level, check both the final URL or view and the business state in the database. A correct redirect does not prove the transaction saved properly; likewise, properly saved data does not prove the flow handler read the output correctly.

## 10. Process for designing an output contract

When passing data from a flow to Spring MVC or a parent flow, follow this sequence:

1. Identify which values the receiver needs and what it uses them for.
2. Select the end-state matching the business outcome and declare **output** with a meaningful name.
3. Use an expression reading from the flow context or action result at completion time.
4. In the flow handler or subflow-state, read the exact output name and validate nullability and type.
5. Export minimal data, preferring reference IDs over full entities.
6. Enforce access control at the target endpoint when outputs are used to build URLs or load resources.
7. Write tests for every ending branch, including success, cancellation, and business errors.

Output contracts should remain stable over time. If you rename an attribute or change its type, update the flow definition, flow handler, subflow mappings, and related tests together.

## 11. Key takeaways

**FlowExecutionOutcome** represents the result when a flow execution ends and carries the output values declared at the end-state. The **output** element specifies the name and expression of each value; a flow handler can read outputs inside **handleExecutionOutcome(...)** to choose a view or redirect. A parent flow can also receive outputs from a subflow via its corresponding mapping configuration.

Treat outputs as an explicit data contract between the flow and its receiver. Export only necessary values, validate types and values before use, and keep authorization checks on target endpoints. This organization keeps result data leaving a flow controlled, reduces coupling to internal scopes, and makes Spring Web Flow and Spring MVC integration easier to test.
