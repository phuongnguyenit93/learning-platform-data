# Selecting Child Flows with Expressions and Controlling Allowed Choices

Subflows let you split part of a web journey into an independent flow so multiple parent flows can reuse it. In simple cases, the parent flow always calls the same child flow—for example, every order goes through the `payment` flow. However, some journeys need to select a child flow based on data or user choices: home delivery vs. in-store pickup, bank transfer vs. e-wallet payment, or individual vs. business verification.

Spring Web Flow allows the `subflow` attribute of `subflow-state` to accept an expression. The expression is evaluated when the flow enters the state and must return the ID of the child flow to launch. This mechanism enables flexible orchestration, while also requiring the application to control the set of allowed target flows. A choice submitted by the browser must never become permission to invoke any arbitrary flow in the registry.

## 1. Static Subflow vs. Dynamically Selected Subflow

With a static subflow, the parent flow specifies the flow ID directly in its definition:

```xml
<subflow-state id="payOrder" subflow="payment">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="paymentCompleted" to="completeOrder" />
    <transition on="paymentCancelled" to="reviewOrder" />
</subflow-state>
```

Every time the flow enters `payOrder`, Spring Web Flow launches the flow with ID `payment`. This fits when the sub-process does not vary with data.

With a dynamic subflow, the `subflow` attribute is an expression returning a flow ID:

```xml
<subflow-state id="runFulfillment"
               subflow="flowScope.fulfillmentFlowId">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="completed" to="fulfillmentCompleted" />
    <transition on="cancelled" to="reviewOrder" />
</subflow-state>
```

In this example, `flowScope.fulfillmentFlowId` is evaluated when state `runFulfillment` executes. If its value is `fulfillment/delivery`, that flow is invoked; if it is `fulfillment/pickup`, the in-store pickup flow is invoked. The IDs must correspond to flow definitions registered in `FlowDefinitionRegistry`.

The crucial point is that the expression returns an ID chosen and validated by the application. The `subflow` attribute is not a place to concatenate arbitrary request strings or accept raw user-supplied expressions.

## 2. Architecture for Selecting a Child Flow

A controllable design divides the process into four steps:

1. **Provide options:** the flow loads options appropriate for the current order and user.
2. **Receive a business choice:** the view submits an option code such as `DELIVERY` or `PICKUP`, not an arbitrary flow ID.
3. **Validate and map:** a service verifies the option is still permitted, then maps the option code to a fixed flow ID in an allow-list.
4. **Launch the subflow:** the parent flow stores the verified flow ID in scope and transitions to the `subflow-state` using the dynamic expression.

```mermaid
flowchart TD
    A[Display valid options] --> B[User selects option code]
    B --> C{Validation and policy valid?}
    C -- No --> D[Add message and stay on view]
    D --> B
    C -- Yes --> E[Map code to flow ID in allow-list]
    E --> F[Save verified flow ID into flowScope]
    F --> G[subflow-state evaluates expression]
    G --> H[Corresponding child flow launches]
```

The parent flow is responsible for orchestration. A service or dedicated selector is responsible for deciding whether the choice is valid and authorized in the current context. The child flow executes its specialized workflow.

## 3. Providing the Option List to the View

The option list should be computed from business data and user permissions. For example, an order may allow home delivery only if the address lies within the service area; in-store pickup appears only when the store still has capacity.

The flow can load the list when entering the view-state:

```xml
<view-state id="chooseFulfillment" model="fulfillmentForm">
    <on-entry>
        <evaluate expression="fulfillmentService.availableOptions(flowScope.orderId)"
                  result="viewScope.fulfillmentOptions" />
    </on-entry>
    <transition on="continue" to="resolveFulfillment" />
    <transition on="back" to="reviewOrder" validate="false" />
</view-state>
```

`fulfillmentOptions` is view-oriented data, such as a list of objects with `code` and `label`. The view displays code `DELIVERY` with label "Home Delivery" and code `PICKUP` with label "In-Store Pickup". There is no need to put internal flow names into form option values.

The list can vary by order, country, tenant, role, feature flag, or inventory state. Do not hardcode a static list in the UI and assume every option is always available. The service must recompute availability when processing the choice because state may change between rendering and form submission.

## 4. Mapping Choices to Allowed Flow IDs

Suppose the form submits `fulfillmentChoice`. A server-side selector maps this code to fixed flow IDs:

```java
import org.springframework.stereotype.Component;

@Component("fulfillmentFlowSelector")
public class FulfillmentFlowSelector {

    private final FulfillmentService fulfillmentService;

    public FulfillmentFlowSelector(FulfillmentService fulfillmentService) {
        this.fulfillmentService = fulfillmentService;
    }

    public String resolve(String choice, String orderId) {
        if (choice == null
                || !fulfillmentService.isOptionAvailable(orderId, choice)) {
            throw new IllegalArgumentException("Unsupported fulfillment option");
        }

        switch (choice) {
            case "DELIVERY":
                return "fulfillment/delivery";
            case "PICKUP":
                return "fulfillment/pickup";
            default:
                throw new IllegalArgumentException("Unsupported fulfillment option");
        }
    }
}
```

This is an illustrative example; `FulfillmentService.isOptionAvailable` must verify the option code, order, current user, and application access policy. If the user lacks permission to pick an option, the selector must reject it even if that code exists in the `switch`.

Flow IDs stay inside server-side code. The user only submits an option code belonging to the form contract. Even if the request is tampered to send `ADMIN`, `internal/report`, or another flow ID, the selector rejects it because no valid mapping exists. A flow existing in the registry does not mean every user is allowed to launch it.

In larger systems, the allow-list can be represented via configuration or an enum instead of a `switch`. Whichever approach you choose, ensure the list is inspectable, reviewable, and testable. Avoid constructing flow IDs by concatenating untrusted data, such as `"fulfillment/" + request.getParameter("type")`.

## 5. Storing the Selector Result in Flow Scope

After receiving the selection, the flow calls the selector to get a valid flow ID and stores it in `flowScope`. Then `subflow-state` evaluates that expression:

```xml
<action-state id="resolveFulfillment">
    <evaluate expression="fulfillmentFlowSelector.resolve(
                    flowScope.fulfillmentForm.fulfillmentChoice,
                    flowScope.orderId)"
              result="flowScope.fulfillmentFlowId" />
    <transition to="runFulfillment" />
</action-state>

<subflow-state id="runFulfillment"
               subflow="flowScope.fulfillmentFlowId">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="completed" to="fulfillmentCompleted" />
    <transition on="cancelled" to="reviewOrder" />
</subflow-state>
```

When the flow enters `resolveFulfillment`, the expression invokes the `fulfillmentFlowSelector` bean. The returned value is saved in `flowScope.fulfillmentFlowId`. The next state evaluates the `subflow` attribute and launches the corresponding flow.

In real XML, the expression can be written on a single line; line wrapping here is only for readability. The bean name must exist in the Spring application context used by the flow. Form property names must match the model and binding in the view-state.

Do not store an unvalidated selection into the variable read directly by `subflow-state`. If you need to keep the user-selected code to re-render the form, store it separately as `fulfillmentChoice`; only `fulfillmentFlowId` should hold the validated selector output.

## 6. Validation Before Moving to action-state

The form validator checks basic data and confirms a choice belongs to the displayed options. Example:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.execution.ValidationContext;
import org.springframework.stereotype.Component;

@Component
public class FulfillmentFormValidator {

    public void validateChooseFulfillment(
            FulfillmentForm form, ValidationContext context) {

        if (form.getFulfillmentChoice() == null
                || form.getFulfillmentChoice().trim().isEmpty()) {
            context.getMessageContext().addMessage(new MessageBuilder()
                    .error()
                    .source("fulfillmentChoice")
                    .code("fulfillment.choice.required")
                    .defaultText("Please select a fulfillment method.")
                    .build());
        }
    }
}
```

A validator gives fast feedback when the user has not chosen an option. However, a non-empty check is not enough to protect subflow selection. The selector must still enforce the allow-list and current availability. Forms can be posted directly without going through the UI, or data can change after validation.

If you want to validate the option code directly in the validator, it can call the service to verify it belongs to the active set. Even so, the service called during mapping must check again before returning the flow ID. This serves as the final safeguard before the parent flow moves to the subflow-calling state.

## 7. Passing Inputs and Receiving Results from the Subflow

A subflow typically needs data from the parent flow, such as `orderId`, `customerId`, or a compact context. Use `input` elements on `subflow-state` to map data into the child flow:

```xml
<subflow-state id="runFulfillment"
               subflow="flowScope.fulfillmentFlowId">
    <input name="orderId" value="flowScope.orderId" />
    <input name="customerId" value="flowScope.customerId" />
    <transition on="completed" to="fulfillmentCompleted" />
    <transition on="cancelled" to="reviewOrder" />
</subflow-state>
```

The child flow declares matching inputs in its input mappings or per flow configuration. The input contract should be stable and compact: pass IDs or essential data, and let the child flow's services load the latest state from business data sources.

The child flow ends at an `end-state` whose ID represents the outcome. That ID becomes the event returned to the parent flow, so transitions `on="completed"` or `on="cancelled"` must match the end-states of the selected child flow. When multiple subflows can be chosen dynamically, they should adhere to the same event and input contract. When contracts differ, the parent flow must handle outcomes per type or normalize them through an orchestration layer.

If result data such as a tracking number or pickup location ID needs to be returned, declare outputs in the child flow and map outputs in `subflow-state` according to your Spring Web Flow version's configuration. Return only values the parent flow actually needs; avoid sharing entire object graphs between two flows.

## 8. Controlling the Set of Callable Flows

The allow-list must be defined on the server side. Common control criteria include:

| Criterion | Question to Check |
| --- | --- |
| Registry | Is the flow ID registered and launchable in the current environment? |
| Authorization | Does the current user have permission to use this option? |
| Business context | Does the option apply to the current order, account, or tenant? |
| State | Do inventory, service area, or feature flags still permit this choice? |
| Contract | Does the subflow accept the required inputs and return events the parent handles? |
| Operations | Is the flow enabled in the current environment or disabled? |

The flow registry only determines which flow definitions can be looked up. It does not replace authorization. The application needs a policy or service that verifies permissions before choosing a flow ID.

Avoid:

- Taking `subflowId` straight from a query parameter, hidden field, or JSON payload and feeding it to the `subflow` attribute.
- Letting users submit an EL expression or bean name for the framework to evaluate.
- Using a client-supplied file path to locate a flow definition.
- Treating a flow ID's presence in the registry as proof the user is allowed to launch it.
- Letting the child flow skip re-checking permissions on the business resources and actions it performs.

Even when the parent flow checks authorization, the child flow must still protect its own critical operations. A child flow may be invoked from multiple parent flows or other entry points; never rely on a single caller path for safety.

## 9. Handling Invalid Choices and Missing Flows

Distinguish two categories of failures:

**Invalid or unauthorized choice:** the selector cannot map the option code, or the option is no longer available. This is an expected outcome. The application can add a message to `MessageContext`, return to the option selection view, and reload the valid list.

**Unregistered flow ID or unlaunchable flow:** this is typically a configuration or deployment bug. If the allow-list references an ID missing from the registry, the flow will fail when launching the subflow. Catch this in configuration tests and log enough detail for operations to diagnose.

Do not handle both categories by catching all exceptions and sending the user to a default flow. Doing so hides configuration errors and may silently send the user into an inappropriate workflow. For rejected selections, show a message and ask the user to choose again; for configuration errors, use proper exception handling and error reporting.

If the option list changes while the user is on the form, the selector must recompute availability when the request arrives. For instance, a pickup location may have just closed or delivery service may have been paused. Send the user back to the selection step with an updated list.

## 10. Scopes, State, and Shared Data

`flowScope` is suitable for holding orchestration data in the parent flow, such as the choice code and the selector-verified flow ID. `viewScope` fits option lists needed only on the active view. Subflow data belongs to the child flow's own execution and should have an independent lifecycle.

Example allocation:

| Data | Suggested Scope | Reason |
| --- | --- | --- |
| `fulfillmentOptions` | `viewScope` | List displayed on the option selection screen |
| `fulfillmentChoice` | `flowScope` or form model per required lifecycle | Preserves choice so parent can proceed or re-render |
| `fulfillmentFlowId` | `flowScope` | ID mapped and verified by the selector |
| `orderId` | `flowScope` | Business identifier passed to the subflow |
| Internal fulfillment state | Child flow's scope or database | No need to expose specialized state into the parent flow |

Do not store request/response objects, transactions, connections, or short-lived resources in flow scope. Keep IDs and minimal data; let the child flow call services to load current state. When the child flow completes, the parent receives the event and contractually declared outputs.

## 11. Testing Dynamic Subflow Selection

Tests must verify both mapping and authorization. Key test cases include:

1. Code `DELIVERY` maps to the exact flow ID `fulfillment/delivery`.
2. Code `PICKUP` maps to the exact flow ID `fulfillment/pickup`.
3. Codes outside the allow-list are rejected.
4. Syntactically valid codes unavailable for the current order are rejected.
5. Users without permission cannot launch flows restricted to another group.
6. Every flow ID in the allow-list exists in the deployed environment's registry.
7. Each subflow receives required inputs and returns events for which the parent has transitions.
8. If an option becomes unavailable between rendering and submission, the selector rejects it and the flow returns the user to re-select.
9. Requests directly submitting a forged flow ID or expression cannot alter the mapped outcome.

Write unit tests for the selector covering the entire allow-list and policy, alongside integration tests launching the parent flow for each option. Integration tests confirm the `subflow` expression actually evaluates to the right ID and the flow registry resolves the expected definition.

## 12. Common Design Mistakes

- **Feeding raw flow IDs from requests into `subflow`:** users could probe or launch other flows in the registry. Accept business option codes and map via a server-side allow-list.
- **Checking the list only in the UI:** requests can be forged or state can change. Re-verify inside the selector/service before launching the subflow.
- **Conflating option codes with flow IDs:** a code like `DELIVERY` is part of the form contract; `fulfillment/delivery` is an internal ID. Keep them separate.
- **Allow-list contains a nonexistent flow ID:** failure surfaces only when a user chooses that branch. Verify the registry in integration tests or startup checks.
- **Dynamically chosen subflows return inconsistent events:** the parent flow cannot handle results uniformly. Standardize events or branch explicitly.
- **Passing too much data via inputs:** parent and child become tightly coupled. Prefer passing IDs and compact contracts.
- **Treating the registry as an authorization mechanism:** the registry only manages flow definitions. Authorization must be enforced by policies/services.
- **Using one generic fallback for all errors:** selection rejections and configuration bugs get mixed together. Classify and handle them separately.

## 13. Guidelines for Application

1. Use an expression in the `subflow` attribute when the flow ID must be decided at runtime.
2. Keep user-submitted option codes separate from internal flow IDs.
3. Provide option lists based on current context and permissions.
4. Map selections through a server-side allow-list of flow IDs.
5. Re-verify availability and authorization right before launching the subflow.
6. Store the verified flow ID in the appropriate scope before transitioning to `subflow-state`.
7. Standardize inputs, outputs, and end-state events across dynamically selectable subflows.
8. Test unknown codes, expired options, access permissions, registry entries, and every subflow branch.

Expressions allow `subflow-state` to select a child flow dynamically based on runtime context, while allow-lists and policies ensure the parent flow only launches workflows authorized by the application. By separating option codes from flow IDs, re-validating conditions on the server, and keeping input/event contracts consistent, applications can reuse multiple subflows while maintaining control over navigation and access permissions.
