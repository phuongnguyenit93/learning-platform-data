# Journey with Ajax or Faces According to the Chosen View Technology

A multi-step journey often needs quick in-screen interactions: changing quantity to preview an estimated total, selecting a shipping method, or validating part of the input before moving on. If each interaction handles navigation manually in JavaScript or calls a separate controller that does not share the model, browser state and flow state easily drift out of sync.

Within the **Integrated Practice** chapter of the **SPRING_WEB_FLOW** module, this exercise selects **Jakarta Faces with Facelets and standard `f:ajax`**. Web Flow manages the journey; Faces manages components, conversion, and field-level validation; Ajax processes and re-renders only the necessary regions. This choice brings states, events, transitions, scopes, Spring MVC integration, testing, and recovery together in one unified scenario.

## 1. Objectives and Technology Selection

We build a streamlined checkout journey:

1. Enter recipient, quantity, and delivery method.
2. Click "Update Estimate" to refresh the total summary via Ajax while staying on the same screen.
3. Click "Review" to validate all data and transition states.
4. Confirm, go back to edit, or cancel.
5. If order submission outcome is unknown, transition to a reconciliation screen.

This exercise chooses Faces instead of hand-written `fetch()` calls and custom DOM update protocols. There is no need to simultaneously install another Ajax library or configure MVC fragment rendering for a different view technology.

### Assumed Baseline

Examples use Jakarta Faces 4.1 syntax and the Spring Web Flow 4.0 branch, with Spring Framework, Servlet container, and Java meeting the corresponding baseline. Web Flow 4.0 documentation requires Faces 4.1 or higher; see the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html).

The application needs:

- Compatible `spring-webflow` and `spring-faces` artifacts from the same release line.
- A compliant Jakarta Faces implementation, not just the API JAR.
- Working Spring MVC/Web Flow/Faces configuration.
- The `checkoutActions` bean and views illustrated in this guide.
- A business gateway exposing contracts to submit orders and query outcomes by request key.

These code snippets are exercise components, not a standalone deployable application complete with POM, datasource, authentication, and payment service. Gateway class names, result DTOs, and exceptions are referenced as application-defined types.

If your project is on a `javax.faces` stack, follow documentation and dependencies for that generation; never mix `javax` imports with a modern Jakarta implementation merely to run these Facelets snippets.

## 2. Setting Responsibility Boundaries

| Component | Responsibility |
| --- | --- |
| Facelets | Declares inputs, messages, buttons, and update regions |
| Faces lifecycle | Decodes requests, converts values, validates fields, updates models, and invokes actions |
| `f:ajax` | Selects which components execute and which regions re-render |
| Web Flow | Handles events, determines state transitions, and manages data lifecycles |
| `checkoutActions` | Validates the full model, calculates estimates, and calls the gateway |
| Gateway/service | Performs final business checks, transactions, and duplicate side-effect protection |

Two easily confused attributes:

- `execute` answers: which components participate in processing this request?
- `render` answers: which components regenerate markup and update in the browser?

Rendering a field does not execute it. Conversely, a server-updated value will not appear in the browser unless its corresponding region is rendered.

Syntax and keywords such as `@this`, `@form`, `@all`, and `@none` are documented in [Jakarta Faces: f:ajax](https://jakarta.ee/specifications/faces/4.1/vdldoc/f/ajax).

## 3. Modeling the Journey Before Writing the UI

```mermaid
stateDiagram-v2
    [*] --> edit
    edit --> edit: quote, Ajax
    edit --> checkDetails: next
    checkDetails --> review: valid
    checkDetails --> edit: invalid
    edit --> cancelled: cancel
    review --> edit: back
    review --> submit: confirm
    review --> cancelled: cancel
    submit --> done: accepted
    submit --> review: rejected
    submit --> recovery: unknown
    recovery --> checkStatus: checkStatus
    checkStatus --> done: accepted
    checkStatus --> review: rejected
    checkStatus --> recovery: unknown
    done --> [*]
    cancelled --> [*]
```

The `quote` event is an in-page interaction. It neither switches view-states nor creates an order. Only `next` signals intent to proceed; only `confirm` signals intent to submit the order.

The `recovery` branch does not offer a direct resubmit button while the outcome remains uncertain. The previously submitted request must be reconciled before deciding the next action.

### Choosing Scopes

| Data | Where Held | Reason |
| --- | --- | --- |
| `draft` | `flowScope` via flow variable | Shared across edit, review, and recovery screens |
| `quote` | `edit`'s `viewScope` | Estimated display data, recomputable |
| Messages | `MessageContext`/Faces messages | Request feedback and active display step |
| `requestKey` | Inside `draft` | Preserves the same identifier when reconciling a request |
| Long-lived draft | Dedicated business store if needed | Independent of session/execution survival |

Web Flow's view scope should not be conflated with every Faces/CDI `@ViewScoped` variant. Here, display-data lifetime is explicitly tied to the Web Flow view-state.

## 4. Integration Configuration to Verify

The following XML fragments belong inside an application context declaring the corresponding Spring namespaces:

```xml
<faces:flow-builder-services id="flowBuilderServices" />

<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location id="checkout"
            path="/WEB-INF/flows/checkout/checkout-flow.xml" />
</webflow:flow-registry>

<bean id="facesContextListener"
      class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener" />

<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="facesContextListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>

<faces:resources />
```

`JsfFlowHandlerAdapter` is the adapter for Faces integration, providing Faces-compatible Ajax handling; see the [JsfFlowHandlerAdapter API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/faces/webflow/JsfFlowHandlerAdapter.html). Do not register an additional standard Web Flow adapter with overlapping responsibilities without defining explicit ordering and scope.

`FlowFacesContextLifecycleListener` creates and releases `FacesContext` per flow request; see the [listener API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/faces/webflow/FlowFacesContextLifecycleListener.html).

You must also ensure `DispatcherServlet`, the Faces implementation bootstrap, resource mappings, Facelets, and EL resolvers are configured properly. Under the integration documented by Web Flow, `FacesServlet` must still be declared so Faces initializes, while flow requests route through `DispatcherServlet`. The context snippet above does not replace that servlet/bootstrap configuration.

If choosing Java configuration, extend [AbstractFacesFlowConfiguration](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/faces/config/AbstractFacesFlowConfiguration.html) per your project setup; never copy both XML and Java configs simultaneously and create duplicate beans.

## 5. Declaring the Journey Model

The DTO below is a JavaBean updated by Faces via setters. It holds no request, response, `FacesContext`, or persistence-attached entity.

```java
package com.example.checkout;

import java.io.Serial;
import java.io.Serializable;
import java.util.UUID;

public final class CheckoutDraft implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private String recipient;
    private Integer quantity = 1;
    private String delivery = "STANDARD";
    private final String requestKey = UUID.randomUUID().toString();
    private String confirmedOrderId;

    public String getRecipient() { return recipient; }
    public void setRecipient(String value) { recipient = value; }
    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer value) { quantity = value; }
    public String getDelivery() { return delivery; }
    public void setDelivery(String value) { delivery = value; }
    public String getRequestKey() { return requestKey; }
    public String getConfirmedOrderId() { return confirmedOrderId; }
    public void setConfirmedOrderId(String value) { confirmedOrderId = value; }
}
```

`requestKey` is generated once per execution for the order-submission intent. Having a UUID does not supply idempotency on its own: the gateway must enforce the deduplication contract, and the submitted request payload must be clearly bounded.

If the user edits content after a request is definitively rejected, the application must define whether that constitutes the same mutable intent or a new intent requiring a new key. Never alter content under a key already recorded by the service without an explicit contract.

## 6. Flow Definition

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft" class="com.example.checkout.CheckoutDraft" />

    <view-state id="edit" view="edit.xhtml">
        <on-entry>
            <set name="viewScope.quote" value="'Estimate not calculated yet.'" />
        </on-entry>
        <transition on="quote">
            <evaluate expression="checkoutActions.quote(flowScope.draft)"
                      result="viewScope.quote" />
        </transition>
        <transition on="next" to="checkDetails" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="checkDetails">
        <evaluate expression="checkoutActions.validate(flowScope.draft, messageContext)" />
        <transition on="valid" to="review" />
        <transition on="invalid" to="edit" />
    </action-state>

    <view-state id="review" view="review.xhtml">
        <transition on="back" to="edit" bind="false" />
        <transition on="confirm" to="submit" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="submit">
        <evaluate expression="checkoutActions.submit(flowScope.draft, messageContext)" />
        <transition on="accepted" to="done" />
        <transition on="rejected" to="review" />
        <transition on="unknown" to="recovery" />
    </action-state>

    <view-state id="recovery" view="recovery.xhtml">
        <transition on="checkStatus" to="checkStatus" bind="false" />
    </view-state>

    <action-state id="checkStatus">
        <evaluate expression="checkoutActions.checkStatus(flowScope.draft, messageContext)" />
        <transition on="accepted" to="done" />
        <transition on="rejected" to="review" />
        <transition on="unknown" to="recovery" />
    </action-state>

    <end-state id="done" view="done.xhtml">
        <output name="orderId" value="flowScope.draft.confirmedOrderId" />
    </end-state>
    <end-state id="cancelled" />
</flow>
```

The `quote` transition has no `to` attribute, making it an in-page handler rather than a screen transition. The re-rendered region for this interaction is specified by `f:ajax` in the view.

This exercise omits `model="draft"` and an MVC binder on the view-state to avoid mixing two form-update paths. Faces components update the bean via EL; the `validate` action then checks the whole model. Omitting the MVC binder does not mean skipping server-side validation.

When navigating back from `review` to `edit`, `draft` remains in flow scope while `quote` resets per view lifecycle and can be recalculated. The estimated total must never be used as a locked price for order creation.

## 7. Input Screen: Ajax Processes Only What Is Needed

Illustrative `edit.xhtml`:

```xhtml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core">
<h:head>
    <title>Order Entry</title>
</h:head>
<h:body>
    <h1>Order Entry</h1>
    <h:form id="editForm">
        <div role="alert" aria-live="polite">
            <h:panelGroup id="messages" layout="block">
                <h:messages showDetail="true" />
            </h:panelGroup>
        </div>

        <h:outputLabel for="recipient" value="Recipient" />
        <h:inputText id="recipient"
                     value="#{flowScope.draft.recipient}"
                     required="true"
                     requiredMessage="Please enter a recipient." />

        <h:outputLabel for="quantity" value="Quantity" />
        <h:inputText id="quantity"
                     value="#{flowScope.draft.quantity}"
                     required="true"
                     requiredMessage="Please enter quantity."
                     converterMessage="Quantity must be an integer."
                     validatorMessage="Quantity must be between 1 and 20.">
            <f:validateLongRange minimum="1" maximum="20" />
        </h:inputText>

        <h:outputLabel for="delivery" value="Delivery Method" />
        <h:selectOneMenu id="delivery"
                         value="#{flowScope.draft.delivery}"
                         required="true">
            <f:selectItem itemValue="STANDARD" itemLabel="Standard" />
            <f:selectItem itemValue="EXPRESS" itemLabel="Express" />
        </h:selectOneMenu>

        <h:commandButton id="quoteButton"
                         value="Update Estimate" action="quote">
            <f:ajax execute="@this quantity delivery"
                    render="summary messages" />
        </h:commandButton>

        <div role="status" aria-live="polite">
            <h:panelGroup id="summary" layout="block">
                <h:outputText value="#{viewScope.quote}" escape="true" />
            </h:panelGroup>
        </div>

        <h:commandButton id="nextButton" value="Review" action="next" />
        <h:commandButton id="cancelButton" value="Cancel" action="cancel"
                         immediate="true" />
    </h:form>
</h:body>
</html>
```

The `jakarta.faces.html` namespace is the modern Faces tag library URI; refer to the [Jakarta Faces HTML Tag Library](https://jakarta.ee/specifications/faces/4.1/vdldoc/h/tld-summary). Java package namespaces, Facelets tags, and Web Flow XML schemas are three distinct concepts.

### Why Not Execute the Entire Form When Calculating the Estimate?

The estimated total depends only on quantity and delivery method. The recipient field may still be blank while the user wants to preview an estimate. `execute="@this quantity delivery"` processes the trigger button and the two relevant components; the recipient field is not yet a precondition for this action.

If only `execute="@this"` were used, the server would calculate using stale quantity/delivery values because new inputs were never applied to the model. If `execute="@form"` were used, the required recipient field would unintentionally block estimate updates.

`render="summary messages"` updates both regions inside the form's naming container. Wrapping `h:messages` in a panel with a stable ID ensures the messages area always has an update target even when no messages existed previously.

When placing components inside templates, tables, or components that create new naming containers, verify the actual client IDs. Never assume short Facelets IDs always equal DOM IDs; for instance, an ID may render as `editForm:summary`.

### What If Quantity Has an Invalid Format?

If the user types `abc`, the quantity component's conversion phase cannot update the `Integer` property. The Ajax request must display the error message and retain the typed input for correction; the `quote` action must not run as if a valid new value arrived.

Never manually read `draft.quantity` and overwrite the DOM to "fix" user input right after a conversion error. At that point, the old valid bean value and the rejected component input are two different pieces of data.

### Cancel Differs from Continue

The `cancel` button uses `immediate="true"` so its command action executes early, avoiding being blocked by invalid fields when the user intends to leave the flow. This also means data not yet pushed through model update is not guaranteed to be saved.

`bind="false"` in XML does not replace Faces's `immediate`: the two attributes belong to separate mechanisms. Never put `immediate` on the "Review" or "Confirm" buttons merely to bypass validation errors. The command component contract is documented in [Jakarta Faces: h:commandButton](https://jakarta.ee/specifications/faces/4.1/vdldoc/h/commandButton.html).

## 8. Action for Quote Calculation and Model Validation

```java
package com.example.checkout;

import java.math.BigDecimal;
import java.util.Set;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public final class CheckoutChecks {
    private static final Set<String> DELIVERIES = Set.of("STANDARD", "EXPRESS");

    public String quote(CheckoutDraft draft) {
        if (!validQuantity(draft.getQuantity())
                || !validDelivery(draft.getDelivery())) {
            return "Insufficient data to calculate estimate.";
        }
        BigDecimal items = new BigDecimal("10000")
                .multiply(BigDecimal.valueOf(draft.getQuantity()));
        BigDecimal shipping = "EXPRESS".equals(draft.getDelivery())
                ? new BigDecimal("30000") : new BigDecimal("15000");
        return "Estimated total: " + items.add(shipping).toPlainString() + " VND";
    }

    public String validate(CheckoutDraft draft, MessageContext messages) {
        boolean recipientOk = draft.getRecipient() != null
                && !draft.getRecipient().isBlank();
        if (!recipientOk || !validQuantity(draft.getQuantity())
                || !validDelivery(draft.getDelivery())) {
            messages.addMessage(new MessageBuilder().error()
                    .code("checkout.details.invalid")
                    .defaultText("Please check recipient, quantity, and delivery method.")
                    .build());
            return "invalid";
        }
        return "valid";
    }

    private boolean validQuantity(Integer quantity) {
        return quantity != null && quantity >= 1 && quantity <= 20;
    }

    private boolean validDelivery(String delivery) {
        return delivery != null && DELIVERIES.contains(delivery);
    }
}
```

`CheckoutChecks` holds logic that the `checkoutActions` bean can delegate to. The 10,000 VND unit price and shipping fees in the example are fixed practice data. A production service must re-verify prices and business rules when submitting the order.

Never duplicate this calculation separately across JavaScript, a controller, and another action. The UI may offer quick feedback, yet the server needs a single authoritative calculation and validation contract.

Messages added to `MessageContext` must be forwarded by the Faces integration into rendered messages. Verify in practice that `h:messages` displays model errors alongside Faces conversion/validator errors; seeing an action call `addMessage()` alone does not prove the UI updated properly.

## 9. Review and Confirmation Screen

The body of `review.xhtml` can look like:

```xhtml
<h:form id="reviewForm">
    <h:messages showDetail="true" />
    <h2>Review Order</h2>
    <p>Recipient: <h:outputText value="#{flowScope.draft.recipient}" /></p>
    <p>Quantity: <h:outputText value="#{flowScope.draft.quantity}" /></p>
    <p>Delivery: <h:outputText value="#{flowScope.draft.delivery}" /></p>

    <h:commandButton value="Back to Edit" action="back" />
    <h:commandButton value="Confirm" action="confirm" />
    <h:commandButton value="Cancel" action="cancel" immediate="true" />
</h:form>
```

The complete page uses the same namespaces and `h:head`/`h:body` structure as the input screen. In this exercise, `next`, `back`, and `confirm` buttons use standard postbacks; Ajax applies only to `quote` within the edit view. This choice keeps the boundary between partial region updates and journey navigation clear.

The `action="confirm"` string is handled as an event by the Web Flow integration. Do not add a separate Faces navigation rule that also sends `confirm` to another page; one navigation intent should have a single owner.

### Minimum Contract of the checkoutActions Bean

```java
public String quote(CheckoutDraft draft);
public String validate(CheckoutDraft draft, MessageContext messages);
public String submit(CheckoutDraft draft, MessageContext messages);
public String checkStatus(CheckoutDraft draft, MessageContext messages);
```

The first two methods can delegate to `CheckoutChecks`. The last two require a business adapter following this contract:

| Outcome | Condition | What the Action Must Do |
| --- | --- | --- |
| `accepted` | Service confirmed order acceptance | Populate `confirmedOrderId` from the trusted response |
| `rejected` | Definitive rejection; request is no longer being processed to create an order | Add an explanatory message and allow next steps per policy |
| `unknown` | Outcome undetermined or lookup unavailable | Preserve `requestKey`, add a message, and route to recovery |

`submit` must re-verify required business conditions on the server rather than trusting an earlier validation pass or the Ajax estimate. When invoking the gateway, construct an immutable payload for the current intent instead of letting later DTO mutations alter an in-flight request.

Classified failures such as a post-send timeout can map to `unknown`. Never catch every exception and treat all of them as `rejected`: a timeout does not prove the order was not created, while programming bugs need proper error handling and logging.

## 10. Recovery When the Outcome Is Unknown

In `recovery.xhtml`, display a clear message and offer only status reconciliation:

```xhtml
<h:form id="recoveryForm">
    <h:messages showDetail="true" />
    <h2>Verifying Submission Outcome</h2>
    <p>We could not determine the order submission outcome. Please check its status before trying again.</p>
    <h:commandButton value="Check Status" action="checkStatus" />
</h:form>
```

If the gateway returns "not found" from an eventually consistent read store, you cannot automatically conclude `rejected`. The lookup contract must distinguish "not yet visible" from "guaranteed never executed".

`done.xhtml` displays the confirmed order ID, for example:

```xhtml
<h2>Order Accepted</h2>
<p>Order ID: <h:outputText value="#{flowScope.draft.confirmedOrderId}" /></p>
```

This snippet serves as an end-state view rendered upon flow completion, not a standalone page meant to be reopened arbitrarily. If you need a durable result URL, pass the identifier via a designed output/redirect and reload details through an authorized service.

If the session or execution can no longer be restored, a Faces page inside that flow cannot recover on its own via internal transitions. The application needs an out-of-execution path to report session expiration, open saved drafts, or guide restarting. Ajax does not keep an entire journey alive or durable by itself.

## 11. Inspecting Requests and Partial Responses

When clicking "Update Estimate", inspect the browser network tab to verify:

1. The request still targets the active execution/session.
2. The request carries Faces partial-processing metadata along with the required quantity/delivery values.
3. The response is handled by Faces's partial-response protocol rather than mistaken for JSON or full-page HTML.
4. Both `summary` and `messages` components update, and Faces state tracking is preserved by the Faces client/integration.
5. An empty recipient does not block the estimate-only calculation.
6. No order-creation requests or unexpected business mutations occur.

Never hardcode every parameter name from an older `javax` JSF guide into a Jakarta runtime. Let the Faces implementation's components and JavaScript generate requests, and inspect metadata matching your exact version.

Likewise, never call `fetch(...).then(r => r.text())` and assign a Faces partial response directly to `innerHTML`. Partial responses follow a dedicated protocol and update lifecycle; the Faces client must process that protocol.

### Common Mistakes

| Symptom | Cause to Check |
| --- | --- |
| Total uses stale values | `execute` omits fields needing update |
| Server updated value, UI didn't change | `render` omits target region or client ID is wrong |
| No messages appear | Messages region not rendered or lacks a stable target element |
| Clicking estimate triggers required recipient error | `execute` scope is broader than the task requires |
| Cancel blocked by invalid data | Command lifecycle and `immediate` misconfigured |
| Ajax request receives non-protocol response | Wrong adapter, resource handling, or auth/error layer returning off-protocol output |
| Works once, then loses state | Form/ViewState/execution URL or session not preserved properly |
| Going back loses the draft | Model re-initialized or stored in wrong scope |
| Duplicate orders created | Missing server-side idempotency; disabling the button is not enough |

Add an in-progress indicator and connection-error feedback when polishing UX. That indicator must never claim "definitive failure" if an order-creation request was already dispatched and the response was lost.

## 12. Testing at the Right Layer

### Logic and Flow Testing

Test these independently:

- Estimate formula across varying quantities and delivery options.
- Full-draft validation and corresponding messages.
- `quote` event stays in `edit`, updates view scope, and never invokes order submission.
- `next` advances to `review` when valid and returns to `edit` when invalid.
- `back` preserves the draft; `cancel` ends with the expected outcome.
- `accepted`, `rejected`, and `unknown` route to their respective branches.
- Status reconciliation keeps the same `requestKey` and never auto-resubmits.

Flow tests using mock views do not execute the full Faces component tree or lifecycle. Setting `draft.quantity = 2` in a fixture does not prove string input converts to an integer; firing `quote` directly does not prove `execute` actually included quantity.

### Integration or Browser Testing

| Case | Result to Observe |
| --- | --- |
| Recipient blank, valid quantity, click estimate | Only summary and messages update; remains in `edit` |
| Enter `abc` then click estimate | Conversion error appears; typed input preserved for correction |
| Quantity equals 0 | Validator blocks it; estimate is not computed as valid input |
| Change quantity while request executes only button | Test catches that server still used the stale value |
| Click Review with missing recipient | Stays off `review`; error message shown |
| Go back, edit, then review | `review` displays updated values |
| Cancel while a field has invalid format | Ends per contract; no order created |
| Submit order then time out | `recovery` screen appears; no automatic retry |
| Session expires before Ajax request | Clear notice/recovery path shown; never silently uses a new execution as the old one |
| Repeated confirm clicks or refresh | No duplicate side effects per idempotency contract |

Keep test data and sessions isolated across cases. With real HTTP requests, server handlers may commit outside a test's transaction, so perform cleanup at the actual storage boundary.

## 13. Extensions Once the Basic Journey Works

You can extract address entry into a subflow. The parent flow passes required inputs, the subflow returns the chosen address, and the parent updates its draft. Avoid letting parent and child models mutate the same shared object without a clear contract.

If you also want to make `next` an Ajax transition, verify cross-view navigation, partial redirects, messages, and Faces state tokens produced by the integration. Do not just slap `<f:ajax render="summary" />` onto a button and assume one region of the old view represents the new view.

If choosing Spring MVC with another Ajax library instead of Faces, retain the same states, events, and business contracts, while designing dedicated form binding, Ajax detection, partial rendering, and adapter/client redirect handling. Never copy Faces component IDs or protocols into that client.

## 14. Practice Completion Criteria

The journey meets requirements when you can prove that Ajax updates and flow navigation share the same model, each interaction processes only the necessary fields, failed validation causes no side effects, and back/cancel/recovery steps yield clear outcomes.

Specifically, users can preview estimates before completing the entire form, fix conversion errors inline, review updated values, confirm once safely, and reconcile when outcomes are uncertain. Web Flow retains orchestration control; Faces owns component processing; the service layer owns business truth and idempotency of the final action.
