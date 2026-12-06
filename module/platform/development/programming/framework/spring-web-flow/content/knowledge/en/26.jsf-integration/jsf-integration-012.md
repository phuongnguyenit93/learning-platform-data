# Embedding a Flow into a Page via Supported Mechanisms

In the **JSF Integration** chapter, Spring Web Flow can orchestrate a multi-step journey and display its views inside the application's JSF UI. Flow embedding lets a host page contain an interactive region managed by a flow, such as address selection, product configuration, or appointment lookup. Users stay on the current page while the flow handles states, events, validation, and data for the embedded interaction.

The `SPRING_WEB_FLOW` module focuses on modeling multi-step web journeys with states, events, transitions, and subflows; practicing form binding, validation, scope and session management; integrating with Spring MVC; and testing and recovering flows on errors. When integrating JSF, keep the boundary between the host page and the embedded flow clear: the host page owns the overall layout, while the flow owns the execution lifecycle and navigation of the embedded workflow.

## 1. What problem does embedding a flow solve?

Suppose a customer profile edit page has a region for searching and picking a shipping address. That region may require multiple steps:

1. Search addresses by postal code or keyword.
2. Select a result.
3. Confirm the address and return the selection to the profile page.

If built entirely with standalone JSF views, the host page must manage the steps, search state, validation, and selection itself. By embedding a flow, address selection can be modeled as a self-contained flow. The host page only supplies the required inputs and receives the result when the flow ends per the integration contract.

An embedded flow is still a real flow execution with its own states and execution context. It can transition between states, handle events, run actions, and terminate. Its UI sits inside the host page's display area using the mechanism supported by your Spring Faces/JSF integration.

Embedding a flow pays off when the interactive region has its own workflow, multiple steps, or reuse across multiple pages. A simple single-field dialog usually does not need a flow; standard JSF components are enough.

## 2. Distinguishing embedded flows, view includes, and subflows

These three composition techniques serve different purposes:

| Mechanism | What is reused or composed | Own flow execution? | When appropriate |
|---|---|---|---|
| JSF view include, e.g. `ui:include` | Facelets content and component tree | Does not create a flow execution | Splitting layouts or reusing a UI snippet |
| Embedding a flow in a page | A flow journey rendered inside a host page region | Yes | A multi-step interactive region needing its own states, events, and lifecycle |
| Subflow | A child flow invoked as part of a parent flow | Has a child flow session inside the parent flow's execution | Breaking a large journey into business units with input/output contracts |

`ui:include` only stitches view markup together. It does not supply a state machine, execution key, transitions, or flow termination. A subflow is orchestration between flow definitions within a parent-child journey. Embedding a flow into a page focuses on hosting a flow execution inside an active JSF view.

Do not use includes to simulate a multi-step flow with scattered view variables. Conversely, do not create a flow for every static UI fragment. Pick the mechanism matching the interaction's lifecycle and responsibilities.

## 3. JSF and Spring Web Flow integration structure

In a JSF application, requests pass through servlets and the JSF lifecycle. Spring Faces provides integration pieces so flows participate in JSF request processing, preserve context, and coordinate navigation with the flow engine. A JSF setup often registers `FlowPhaseListener` in `faces-config.xml` alongside the application's Spring beans and flow executor.

Example phase listener registration:

```xml
<lifecycle>
    <phase-listener>
        org.springframework.faces.webflow.FlowPhaseListener
    </phase-listener>
</lifecycle>
```

This snippet illustrates how Spring Faces hooks into the JSF lifecycle. Exact placement and configuration of the Spring context, flow registry, flow executor, view handler, or navigation handler depend on your JSF and Spring Web Flow versions. Use the Spring Faces artifact compatible with your application's Spring Framework, Spring Web Flow, and JSF versions.

When embedding a flow, the embedding component or tag supported by your Spring Faces version acts as the container/launch point for the flow. It connects the specified flow to the current JSF page using the framework's protocol. Never hand-craft executions by concatenating URLs, injecting execution keys, or calling servlet APIs directly from Facelets.

The Facelets snippet below illustrates the idea of using a Spring Faces embedding tag; exact namespace, tag name, and attributes must be checked against the tag library descriptor of your exact version:

```xhtml
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="http://java.sun.com/jsf/html"
      xmlns:ui="http://java.sun.com/jsf/facelets"
      xmlns:flow="http://www.springframework.org/tags/faces">
<h:body>
    <h:form id="customerForm">
        <h:outputText value="Edit customer profile" />

        <!-- Embedded address-selection flow region via Spring Faces component. -->
        <flow:embed flowId="address-selection" />
    </h:form>
</h:body>
</html>
```

This Facelets snippet shows where the flow region sits on the host page. Do not treat it as a custom-defined JSF component or replace it with `ui:include`; actual syntax must match your deployed Spring Faces version. If your version provides a different API/component for embedded flows, follow that version's contract instead of copying the illustrative tag verbatim.

## 4. An embedded flow still has its own flow definition

The flow definition describes the states and events of the interactive region. For example, an address-selection flow may include a search state, a results state, and an end state returning the choice:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="customerId" />

    <var name="addressSearch" class="com.example.AddressSearchForm" />

    <view-state id="searchAddress"
                view="address/search"
                model="addressSearch">
        <transition on="search" to="loadAddresses" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="loadAddresses">
        <evaluate expression="addressService.search(customerId, addressSearch)"
                  result="flowScope.addresses" />
        <transition on="success" to="chooseAddress" />
        <transition on="empty" to="searchAddress" />
    </action-state>

    <view-state id="chooseAddress" view="address/results">
        <transition on="select" to="selected" />
        <transition on="back" to="searchAddress" />
    </view-state>

    <end-state id="selected">
        <output name="addressId" value="flowScope.selectedAddressId" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

This example focuses on flow structure and the output contract. In a real app, add assignment of `selectedAddressId`, validation, address ownership checks, service error handling, and proper view configuration. The embedded flow must not blindly trust `customerId` passed by the host page; the service must verify the current user is authorized to access that customer.

Separating the flow definition from the host page lets the address-selection workflow be reused. However, the flow should expose only the inputs and outputs the host page needs; avoid coupling the host page to internal state names like `searchAddress` or `chooseAddress` unless truly necessary.

## 5. Passing inputs to the flow and receiving results

An embedded flow often needs input data from its host page, such as a customer ID or business context. Output may be a selected address ID, a result code, or a small DTO. Define a clear input/output contract so the host page never has to inspect internal flow scope directly.

The flow definition can declare inputs:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="customerId" />

    <!-- States handling address selection -->

    <end-state id="selected">
        <output name="addressId" value="flowScope.selectedAddressId" />
    </end-state>
</flow>
```

The host page passes values using the component/embedded-flow integration API in your Spring Faces version. When the flow ends, outputs return via the callback or termination result supported by that integration. Do not guess attribute names, callback methods, or component expressions; look them up in the exact version's documentation/API.

A clean result contract has these traits:

- Inputs carry only the minimum data needed to start the flow.
- The flow verifies permissions and loads real data from services/repositories.
- Outputs have stable names and types, typically an ID or small DTO.
- Cancelled, completed, and error outcomes are clearly distinguished.
- The host page never reads or mutates variables inside the embedded flow's `flowScope` directly.

For instance, the address-selection flow returns `addressId`. The host page uses that ID to reload the address under the user's permissions and update the customer form. This avoids passing detached entities or large object graphs across the UI boundary.

## 6. Lifecycles and state scopes

The host JSF page and embedded flow may coexist within one HTTP session, yet they do not share all state. The flow execution has its own scopes such as `requestScope`, `viewScope`, `flowScope`, and `conversationScope` per configuration. The JSF page has its own view state managed by the JSF lifecycle.

| Data | Appropriate store | Reason |
|---|---|---|
| Host-page display values | JSF page model/bean | Belongs to host UI and view lifecycle |
| Search keywords in embedded flow | View-state model or `flowScope` | Belongs to the address-selection journey |
| Search results across steps | `flowScope` or repository sized to lifecycle | Flow needs them across state transitions |
| Input customer ID | Flow input after permission verification | Contract initialization data |
| Selected address ID | Flow output on completion | Result returned to host page |
| Data needed after flow ends | Business database/store | Flow scope ends with the execution lifecycle |

Never place `FacesContext`, `HttpServletRequest`, responses, or managed JPA entities into long-lived scopes. Those objects depend on request, JSF, or persistence lifecycles. Keeping DTOs and IDs makes flows easier to restore and test.

If the host page embeds multiple flow regions or a user opens the page in multiple tabs, each flow execution must be identified independently. Never use a shared session attribute like `currentAddressFlow` that executions can overwrite.

## 7. Navigation inside the embedded region

Events in the embedded flow must route to the right execution. JSF links or command components must use Spring Faces/flow integration navigation so the execution context stays intact. Do not use a plain `h:commandButton` to jump straight to the next view-state URL when the flow owns transitions.

Inside flow views, use command/navigation components supported by Spring Faces or the event mechanism defined by your flow integration version. Events such as `search`, `select`, `back`, and `cancel` must match transitions in the flow definition. On form submit, ensure the request runs through the proper JSF lifecycle and flow execution.

If an event only updates data inside the embedded region, verify how the integration supports partial processing/rendering. Do not assume every JSF Ajax request works automatically with a flow execution if the required phase listener, view state, or execution-key preservation is missing.

## 8. Ajax and partial page updates

A key benefit of embedding a flow is updating just the interactive region without reloading the entire page. With JSF Ajax, distinguish:

- **Execute/process:** which components decode, validate, and update models in the request.
- **Render/update:** which components re-render in the response.
- **Flow event:** which event reaches the flow execution and which transition handles it.

JSF partial processing and Spring Web Flow transitions are two cooperating layers. If a request processes only part of a form, values needed for validation or actions must sit inside the executed region. When the flow moves to another state, the embedded flow component must re-render the corresponding new view.

Avoid updating the same component region simultaneously from two different navigation mechanisms. Check JSF client IDs and naming containers, especially when the flow component sits inside another form or naming container. When using multiple forms, follow HTML/JSF rules: never nest an `h:form` inside an enclosing form, because nested HTML forms are invalid.

## 9. Security when embedding a flow

An embedded flow is part of a page yet still accepts request data and must enforce security boundaries like any other endpoint.

- Verify authorization on inputs like `customerId` or `accountId` in the service layer.
- Never treat the flow's appearance on a page as proof the user is authorized to access that data.
- Preserve CSRF protection and JSF/Spring Security postback defenses per application configuration.
- Do not expose execution keys or sensitive data carelessly in URLs, logs, or HTML.
- Constrain form binding with DTOs and allowlists of bindable properties.
- Check permissions on every action with side effects, even for directly crafted or repeated events.
- When the flow ends or expires, clean up outputs and remaining state according to the defined lifecycle.

An execution key locates a flow run; it is not an authentication token or proof of resource ownership. Users can replay old requests; services must prevent privilege escalation and ensure critical side effects are idempotent.

## 10. Error handling and terminating embedded flows

An embedded flow must define completion, cancellation, and error outcomes. The host page must know how to proceed when the flow finishes normally, is cancelled, or fails to restore its execution.

| Situation | Recommended behavior |
|---|---|
| User selects successfully | Flow returns output per contract; host page updates its model and related UI regions |
| User cancels | Flow ends with cancel outcome; host page keeps prior data or closes the embedded region as designed |
| No results found | Flow displays a message and allows retrying search or exiting cleanly |
| Search service times out | Show a retryable error without crashing the whole host page |
| Flow execution expires | Show a safe notice and allow restarting the interactive region |
| Invalid or missing output | Host page validates the contract and ignores incomplete data |

Do not assume an embedded flow always ends with a successful output. Different end states carry different outcomes; the host page must distinguish them. If the flow fails at the execution/repository layer, normal completion callbacks may not run. The host page needs a fallback to display expiration or generic errors based on the integration's capabilities.

Important write operations belong in the service/domain layer within transactions. If a flow finishes yet the response is lost, the user may retry. Use idempotency keys or business-state checks to prevent duplicate records.

## 11. Testing flows embedded in JSF pages

Tests must cover both flow execution and how it behaves inside the JSF lifecycle and host page. A flow passing standalone tests does not prove it embeds and renders cleanly inside a page.

| Scenario | What to verify |
|---|---|
| Initial host page render | Embedded component initializes/displays the flow for the right flow ID |
| Passing inputs | Flow receives input ID/data and service verifies permissions |
| Firing events in embedded region | Event routes to the right execution and matching transition runs |
| Validation error | Flow keeps the embedded region's view state; host page keeps required state |
| Selecting a result | Flow ends with contract-compliant output; host page receives and validates it |
| Cancelling the flow | Host page handles cancellation outcome as designed |
| Ajax partial request | Only targeted region re-renders; JSF lifecycle and flow execution stay in sync |
| Two embedded flows or multiple tabs | Executions and scopes do not bleed across |
| Expired flow | User sees notice and can safely restart |
| Forged or replayed requests | CSRF, authorization, and idempotency are enforced |

You can test flows with Spring Web Flow test utilities to launch executions, send events, and inspect state/outputs. For JSF integration, add servlet/JSF lifecycle integration tests or view/component tests suited to your stack. Exact test APIs depend on your JSF and Spring Faces versions.

A test suite should include at least one happy path, one validation failure path, one cancellation path, and one expired-execution case. When testing outputs, verify the host page accepts only valid IDs or DTOs and reloads data under authorization checks instead of trusting whole returned objects blindly.

## 12. Common integration pitfalls

### Using `ui:include` and thinking a flow was embedded

Includes only compose Facelets markup. They do not start a flow execution or dispatch events. Use the embedding mechanism supported by your Spring Faces version.

### Hand-crafting URLs or execution keys

Execution keys and URLs can change per request and repository implementation. Use the flow integration components or APIs to target the active execution.

### Sharing stateful beans across multiple flows

A singleton bean with mutable fields for search keywords or results can leak data between users. Use flow scope, view scope, or beans scoped to the execution.

### Returning entities or huge objects to the host page

Outputs should follow a minimal contract. Returning detached entities can drag along lazy proxies, excess data, and persistence coupling. Return IDs or small DTOs and reload in services.

### Bypassing the JSF lifecycle

If flow events fire through components outside the integration mechanism, requests may miss lifecycle phases or lose the execution context. Use compatible components/phase listeners and test real postbacks.

### Confusing embedded flows with subflows

A subflow belongs to a parent flow and returns events/outputs to the parent. An embedded flow lives inside a JSF page to power an interactive region. You can use subflows inside an embedded flow, yet the two concepts do not replace each other.

### Failing to handle cancellation or expiration

A host page handling only success leaves UI state stuck when users cancel or executions expire. Define every terminal outcome and recovery state explicitly.

## 13. Checklist before embedding a flow in a JSF page

Before implementing, confirm:

1. Is the interaction complex enough to need its own flow execution, or is a static view snippet sufficient?
2. Which embedding mechanism/component does your Spring Faces version provide, and do tags/APIs match that version?
3. Are `FlowPhaseListener` and JSF/flow integration beans registered properly?
4. Does the flow definition have clear, minimal, stable inputs and outputs?
5. Does the host page pass inputs via supported APIs and validate outputs before applying them?
6. Do events in the embedded region travel through the proper JSF lifecycle and flow execution?
7. Have naming containers, forms, client IDs, and Ajax execute/render targets been verified?
8. Do scoped variables match intended lifetimes without leaking across executions?
9. Are CSRF, authorization, binding allowlists, and idempotency enforced?
10. Do tests cover success, validation errors, cancellation, Ajax, concurrent executions, and expiration?

## Conclusion

Embedding a flow in a JSF page lets Spring Web Flow manage a multi-step UI journey right inside a host page layout. Spring Faces' embedding mechanism connects the flow execution to the JSF lifecycle; the flow definition isolates its own states, events, validation, and data. The host page and flow communicate through an input/output contract without depending on each other's internal scopes.

Keep embedding distinct from `ui:include` and subflows, use components/APIs matching your Spring Faces version, keep executions isolated, and pass minimal data. Testing both the flow and the JSF lifecycle, Ajax, security, cancellation, and expiration ensures the embedded interactive region runs reliably without tangling host-page state.
