# Choosing a Subflow, Service, or Shared View by Responsibility

Within the **Subflows and Reuse** chapter, this lesson helps you pick the right reuse mechanism when building a Spring Web Flow application. A sub-process with its own states, events, and outcomes should be extracted into a **subflow**. A calculation or business operation that needs no UI orchestration belongs in a **service**. A UI section appearing across multiple screens should be organized into a **shared view** or fragment. Choosing the right boundary keeps flows readable, business logic independently testable, and views decoupled from any single workflow.

Spring Web Flow models multi-step journeys via states, events, transitions, and subflows. It integrates with Spring MVC to handle requests and render views, while services handle business rules, data, and consistent operations. Reuse does not mean dumping everything into one massive flow or splitting every tiny operation into a mini-flow. Base your decision on the responsibility and lifecycle of the part being reused.

## 1. Three Kinds of Responsibilities to Distinguish

| Component | Primary Responsibility | Manages Its Own Navigation State? | Examples |
| --- | --- | --- | --- |
| Subflow | Orchestrates a multi-step sub-process with a start point, states, events, and end outcomes. | Yes, with its own flow execution. | Address verification, payment, member registration. |
| Service | Executes business logic, accesses data, enforces rules, and coordinates systems. | No. Services do not own UI journeys. | Quote calculation, inventory check, order confirmation. |
| Shared view | Renders part or all of a UI that appears across multiple screens. | No. Views do not decide flow states. | Address form, order summary panel, navigation bar. |

Their relationship can be visualized like this:

```mermaid
flowchart TD
    U[User and HTTP request] --> M[Spring MVC]
    M --> F[Parent flow: states and transitions]
    F --> SF[Subflow: sub-process]
    F --> S[Business service]
    SF --> S
    F --> V[Shared views and fragments]
    SF --> V
    S --> R[(Repository / external systems)]
```

Parent flows and subflows decide **when** a step runs and which branch the user follows next. Services decide **what the business rules allow** and perform that operation. Views decide **how information is presented**. One component may invoke another, but it should never absorb that other component's responsibilities.

## 2. When Should You Create a Subflow?

Create a subflow when a process segment has an independent orchestration lifecycle and clear business meaning. A subflow is usually a good fit when one or more of these traits apply:

- It has multiple states or choices whose details the parent flow does not need to know.
- It has clear end events such as `verified`, `paid`, `cancelled`, or `rejected`.
- It can be invoked from multiple different parent flows.
- It needs to manage its own data inside the sub-process's `flowScope`.
- Its success, cancellation, and error branches can be tested in isolation.
- The parent flow only needs to pass a few inputs and receive the final result.

For example, a payment workflow may involve choosing a method, confirming details, redirecting to a payment gateway, waiting for a callback, and displaying a result. The ordering flow does not need to manage all of those states; it only needs to know whether payment succeeded, was declined, or was cancelled. That is a solid boundary for a subflow.

Conversely, if you only need to call a service to calculate tax and then move to a review state, do not create a subflow merely to wrap one Java call. An `action-state` or a transition action expresses that step cleanly.

## 3. Declaring a Subflow with Inputs and Outputs

Suppose the parent flow is processing an order and needs to verify an address. The parent flow only passes `customerId` into the `addressVerification` subflow:

```xml
<subflow-state id="verifyAddress" subflow="addressVerification">
    <input name="customerId" value="flowScope.customer.id" />

    <transition on="verified" to="calculateQuote">
        <evaluate expression="currentEvent.attributes.addressId"
                  result="flowScope.verifiedAddressId" />
    </transition>

    <transition on="cancelled" to="editOrder" />
    <transition on="rejected" to="addressRejected" />
</subflow-state>
```

The child flow declares its input and returns results at its end states:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="customerId" />

    <view-state id="chooseAddress" view="address/choose">
        <transition on="submit" to="checkAddress" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="checkAddress">
        <evaluate expression="addressService.verify(customerId, flowScope.address)"
                  result="flowScope.verification" />
        <transition on="verified" to="verified" />
        <transition on="rejected" to="rejected" />
    </action-state>

    <end-state id="verified">
        <output name="addressId" value="flowScope.verification.addressId" />
    </end-state>

    <end-state id="cancelled" />
    <end-state id="rejected" />
</flow>
```

This is a structural example; the child flow requires corresponding models and beans configured in the application. Transitions in the parent flow match the child flow's end-state IDs. When the subflow ends, the parent flow receives the completion event; outputs are placed into `currentEvent.attributes`. The parent flow reads `addressId` and stores it in its own `flowScope`.

Inputs and outputs form the contract between the two flows. Pass only values the child flow needs to execute its process, and publish only results the parent flow needs to consume. Avoid letting the parent flow read internal subflow variables directly through `conversationScope`, as that couples both flows to each other's implementation structure.

## 4. When Is Calling a Service Sufficient?

A service fits business operations that do not require an independent UI journey. For example, calculating a quote from an order:

```java
public class QuoteService {

    public Quote calculate(Order order, String addressId) {
        // Validate data and business rules.
        // Calculate item prices, shipping fee, tax, and total amount.
        // Return the result; do not control views or flow state.
        return quoteCalculator.calculate(order, addressId);
    }
}
```

The flow invokes the service in an action state:

```xml
<action-state id="calculateQuote">
    <evaluate expression="quoteService.calculate(flowScope.order, flowScope.verifiedAddressId)"
              result="flowScope.quote" />
    <transition to="reviewOrder" />
</action-state>

<view-state id="reviewOrder" view="order/review">
    <transition on="confirm" to="confirmOrder" />
    <transition on="edit" to="editOrder" />
</view-state>
```

The service has no knowledge of whether the user is at `calculateQuote` or `reviewOrder`. It accepts inputs, applies rules, and returns a result. The flow decides the next step based on that result.

Placing business logic in a service brings several benefits:

- The same business logic can be called from multiple flows, controllers, APIs, or background jobs.
- Unit tests do not need to spin up a flow execution or view resolver.
- Transactions, authorization, and repository coordination can be managed in the business layer.
- Avoids duplicating rules across lengthy SpEL expressions or XML actions.

If a service can return multiple expected business results, use an explicit result type or business exceptions per application conventions. The flow can use a decision state to branch. Never let a service return view names or redirect the browser itself; that mixes business logic with UI orchestration.

## 5. When Should You Use a Shared View or Fragment?

Create a shared view when the same UI section appears on multiple screens with a similar presentation structure. For example, an address form might be reused in order creation, profile update, and member registration flows.

With JSP, you can extract a fragment:

```jsp
<%-- /WEB-INF/views/fragments/address-fields.jsp --%>
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<div class="address-fields">
    <label for="street">Street</label>
    <form:input path="street" id="street" />
    <form:errors path="street" />

    <label for="city">City</label>
    <form:input path="city" id="city" />
    <form:errors path="city" />
</div>
```

Each flow's view can include the fragment inside a form bound to the appropriate model attribute:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post" modelAttribute="address">
    <jsp:include page="/WEB-INF/views/fragments/address-fields.jsp" />
    <input type="hidden" name="_flowExecutionKey" value="${flowExecutionKey}" />
    <button type="submit" name="_eventId_submit" value="true">Save Address</button>
</form:form>
```

This fragment assumes the views use models with the same `street` and `city` properties. If models differ, standardize the view model or build a fragment that accepts explicit parameters. With Thymeleaf, use fragments; with other template engines, use the corresponding include/component mechanism.

A shared view has no flow scope, emits no subflow completion events, and must not house business rules. It reuses UI structure only. The flow still decides which events are submitted, which state receives them, and which data gets bound.

## 6. Choosing the Right Boundary by Scenario

| Scenario | Appropriate Choice | Reason |
| --- | --- | --- |
| A payment workflow with multiple screens, callbacks, and `paid`/`cancelled` outcomes. | Subflow | Has its own orchestration lifecycle and clear end outcomes. |
| Need to compute order total from order and address. | Service | Pure business rule; needs no separate UI or flow execution. |
| Multiple screens share the same address form. | View fragment | Only needs to reuse presentation structure and binding. |
| A step needs to call a service and move to the next state. | Flow action or `action-state` | No sufficiently independent sub-process to extract. |
| Same verification workflow is invoked by multiple parent flows. | Subflow combined with service | Subflow reuses orchestration; service reuses verification rules. |
| Same address validation rule is used in multiple places. | Service/validator | Business rules should have one consistent enforcement point. |
| An order summary section appears across multiple views. | View fragment | Presentation content can be reused independently of states. |

One design can combine all three. An address verification subflow can call `AddressService` to validate data and render an address fragment across multiple view states. Each component does one job well, so presentation can change without affecting business rules or the subflow's output contract.

## 7. Avoiding Reuse Across the Wrong Boundaries

**Creating a subflow just to call one method.** This adds a flow execution, input/output mappings, and orchestration tests with zero lifecycle benefit. Call the service from an action state instead.

**Putting the entire workflow inside a service.** Having a service decide which screen to display or which event the user must submit couples business logic to the UI. Let the flow orchestrate, and let services return business results.

**Putting business rules inside JSPs or fragments.** Display conditions can live in views, but authorization, pricing, order status, or payment eligibility checks belong in the service/domain layer. Users can submit HTTP requests directly without clicking through the UI.

**Using conversation scope instead of output contracts.** Sharing too much data between parent and child flows means changing a child flow can break parent flows. Use input/output mapping for data crossing the completion boundary; reserve `conversationScope` for cases where two flows genuinely need shared access to the same data while both remain active.

**Splitting subflows too finely.** If a subflow has only one view state and no real reuse or independent lifecycle, it can make the diagram harder to follow. Extract only when the sub-process name describes a meaningful responsibility.

**Reusing views while assuming identical models.** A fragment using fixed binding paths can break when model attributes or field names differ. Standardize view models, pass explicit parameters, and test both form binding and field errors at every call site.

## 8. Testing Each Kind of Component

Do not rely on a single test type to verify every responsibility. Test each layer independently, then test integration across them.

| Component | Appropriate Test | What to Verify |
| --- | --- | --- |
| Service | Unit test | Business rules, invalid inputs, success/failure outcomes, and transactions when needed. |
| Subflow | Flow execution test | Inputs received properly, right end events, outputs emitted, and cancel/error branches work. |
| Parent flow | Flow execution test | Calls right subflow, reads `currentEvent.attributes`, handles each end event, and advances to right state. |
| View fragment | MVC/view integration test | Binding paths, model attributes, field errors, locale, and rendered content. |
| Overall integration | MVC integration test | Flow URLs, session/execution keys, service wiring, view resolver, and multi-step requests. |

For example, service tests should verify `QuoteService.calculate` returns the accurate total for a valid address and rejects invalid input. That test needs no Spring Web Flow machinery.

Subflow tests should launch the child flow with a test `customerId`, send a submit event, and assert the `verified` end state along with output `addressId`. Test `cancelled` and `rejected` separately to confirm no success output leaks out.

Parent flow tests should confirm that when the subflow emits `verified`, the transition stores `currentEvent.attributes.addressId` into `flowScope.verifiedAddressId` and moves to `calculateQuote`. When the subflow is cancelled, the parent must go to `editOrder`. This is where the contract between the two flows is verified.

For view fragments, render every parent view that includes the fragment within its proper model context. Verify fields bind to the right model, errors display next to the right fields, and no duplicate HTML `id` attributes appear when a fragment is used multiple times on the same page.

## 9. Refactoring Path When a Flow Is Hard to Reuse

Suppose an order flow currently packs pricing calculations, address checks, and payment logic into long expressions. You can refactor it step by step:

1. List all states and identify segments that form multi-step sub-processes or have distinct outcomes.
2. Extract sub-processes with clear boundaries into subflows, defining inputs and end events/outputs.
3. Move calculations, permission checks, and data operations into services; keep flow expressions short to call services and store results.
4. Extract repeated UI sections into JSP/Thymeleaf fragments; standardize models and binding paths.
5. Write unit tests for services, flow execution tests for subflows/parent flows, and render tests for shared views.
6. Run integration tests across consecutive requests to verify sessions, execution keys, URL mappings, and binding continue working.

Do not refactor just because an XML file is long. Extract when there is an independent responsibility, genuine reusability, or a lifecycle that needs separate management. Name subflows, services, and fragments after business concepts so readers understand their purpose without tracing the entire codebase.

## 10. Checklist for Choosing the Reuse Mechanism

- Does the reusable part have its own states, events, transitions, and termination outcomes? If yes, consider a subflow.
- Does it enforce business rules or perform operations without driving UI navigation? Place it in a service.
- Is it purely repeated presentation structure across screens? Create a view fragment or component.
- Do parent flow and subflow have a minimal input/output contract?
- Can the service be unit-tested independently without depending on view or state names?
- Does the fragment have clear model attributes and binding paths?
- Are cancel, reject, error, and success branches all tested?
- Does shared data have the right lifecycle without exposing internal subflow state?

When you pick the right boundaries, Spring Web Flow handles journey orchestration; services hold reusable business rules; and view fragments keep presentation consistent. All three layers work together in the same application while maintaining explicit contracts, making workflows easier to extend and each part easier to test.
