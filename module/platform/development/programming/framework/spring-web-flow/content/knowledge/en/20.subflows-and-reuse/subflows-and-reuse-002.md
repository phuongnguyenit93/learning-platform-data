# Declaring subflow-state and Looking Up Child Flows

In **Spring Web Flow**, a multi-step web journey is described using **states**, **events**, and **transitions**. When a portion of a journey is self-contained enough to be reused—such as verifying an address, choosing a shipping method, or confirming identity—you can extract that part into a **child flow (subflow)**. The parent flow invokes the child flow via `subflow-state`; when the child flow ends, the parent receives the outcome and continues navigating.

This lesson belongs to the **Subflows and Reuse** chapter and focuses on two questions: **how do you declare `<subflow-state>` to pass data and receive results?** and **by what name/ID and from which registry does Spring Web Flow look up a child flow?** These details connect directly to scope management, sessions, binding, validation, Spring MVC integration, and journey recovery on errors.

## 1. What Is a subflow-state?

A `subflow-state` is **a state inside the parent flow** used to start another flow. It holds a reference to the child flow definition and transitions that handle **outcomes** when the child flow finishes.

Example checkout process:

```mermaid
flowchart TD
    A["Parent flow: checkout<br/>enterShipping"] -->|verify| B["subflow-state: verifyAddress"]
    B --> C["Child flow: addressVerification"]
    C --> D["Verify address"]
    D --> E{"Address valid?"}
    E -->|Yes| F["end-state: verified"]
    E -->|No| G["end-state: rejected"]
    F -->|"outcome verified"| H["Parent flow: reviewOrder"]
    G -->|"outcome rejected"| A
```

In the diagram, `verifyAddress` is the ID of the **calling state** inside the `checkout` flow, whereas `addressVerification` is the ID of the registered **child flow definition**. These two names serve different purposes and do not have to match.

When the parent flow enters `verifyAddress`, Web Flow launches the child flow. If the child flow enters a `view-state`, the user interacts with the child flow's view; if it moves through an `action-state`, the defined actions execute. When the child flow reaches an `end-state`, the child flow terminates and the end-state's outcome is used by the parent flow to select a transition.

**A `subflow-state` is neither a Java method call nor a path to an HTML page.** It is an invocation of a flow definition with its own states, events, transitions, and execution lifecycle.

## 2. When Should You Extract a Journey Segment into a Child Flow?

Suppose three processes—`checkout`, `editProfile`, and `registerAccount`—all need to verify an address. If each flow declares its own states for selecting an address, validating it, letting the user edit it, and confirming it, every change to verification rules must be updated three times. Instead, each parent flow can call the same `addressVerification` child flow and only decide what to do with the result.

| Scenario | Reasonable Choice | Reason |
| --- | --- | --- |
| UI step with multiple states called from multiple journeys | `subflow-state` | Reuse the entire interactive process |
| Service operation without a screen | `action-state` | No need to create another flow just to call a simple method |
| Only checking a condition and branching | `decision-state` | Concise expression of branching |
| Input screen receiving user events | `view-state` | Binding, validation, and interaction at the view |
| Process is complete | `end-state` | Return an outcome or finish the flow |

A child flow is useful when it has **clear input, output, and outcome contracts**, manages its own state, and can be tested independently. Do not split a journey into too many child flows just because each step has a few lines of XML: over-splitting makes data and control paths hard to follow.

## 3. `subflow-state` Syntax in the Parent Flow

Basic form:

```xml
<subflow-state id="verifyAddress" subflow="addressVerification">
    <input name="address"
           value="flowScope.checkoutForm.shippingAddress" />

    <transition on="verified" to="reviewOrder" />
    <transition on="rejected" to="editAddress" />
</subflow-state>
```

Role of each part:

| Element | Role |
| --- | --- |
| `id="verifyAddress"` | Identifier of the calling state, unique within the parent flow |
| `subflow="addressVerification"` | References the ID of the child flow that Web Flow needs to look up |
| `<input name="address" ... />` | Passes a value into the child flow's input contract |
| `on="verified"` | Handles the `verified` outcome when the child flow ends |
| `to="reviewOrder"` | Next state in the parent flow after that outcome |
| `on="rejected"` | Handles the rejection result returned by the child flow |

Here `<input>` uses an **expression in the parent flow's context** to obtain a value, then passes that value to the child flow under the name `address`. The child flow can declare this exact input with `<input name="address" ... />`.

**Do not use a child flow's end-state name as the child flow's ID.** For example, `verified` is an outcome/end-state, whereas `addressVerification` is the definition looked up via the `subflow` attribute.

## 4. Where Is the Child Flow Looked Up From?

Spring Web Flow manages flow definitions through a **flow registry** (typically via `FlowDefinitionRegistry`). When it encounters `subflow="addressVerification"`, the execution infrastructure must locate a flow definition with the matching ID through the configured registry and flow builder components.

Relationship diagram:

```mermaid
flowchart LR
    A["Spring MVC HTTP request"] --> B["FlowExecutor"]
    B --> C["Flow registry"]
    C --> D["checkout"]
    C --> E["addressVerification"]
    D --> F["subflow-state<br/>subflow=addressVerification"]
    F -->|lookup| E
```

There are two separate things to distinguish:

1. **Registering the flow definition:** the registry knows which XML file corresponds to ID `addressVerification`.
2. **Invoking the flow from the parent:** `subflow-state` uses that ID to ask the engine to start an execution of the child flow.

`subflow` is **not by default a browser URL**, a physical file path to an XML file, or the name of a business Spring bean. If the child flow is not registered or is not visible to the registry used at runtime, invoking the child flow will fail even if the XML file exists on disk.

### Explicit Registration Example Using Flow Registry

In a project's XML configuration using the `webflow-config` namespace, you can declare the registry and both flows as follows:

```xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           http://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/webflow-config
           http://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <webflow:flow-registry id="flowRegistry"
                           base-path="/WEB-INF/flows">
        <webflow:flow-location id="checkout"
                               path="checkout/checkout.xml" />
        <webflow:flow-location id="addressVerification"
                               path="address-verification/verify.xml" />
    </webflow:flow-registry>

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry" />
</beans>
```

Assume the project actually contains both resources under `/WEB-INF/flows`. Then the registry maps:

| Flow ID | Example Resource | Where Used? |
| --- | --- | --- |
| `checkout` | `checkout/checkout.xml` | Main flow requested to launch |
| `addressVerification` | `address-verification/verify.xml` | Referenced by `checkout`'s `subflow-state` |

This example matches the typical configuration style of **Spring Web Flow 2.x**; namespace syntax, path attributes, and registry configuration location must be checked against your application's version. In practice, you can also register using a **location pattern** to auto-discover multiple flows. When using patterns, verify that the ID derived from the resource matches the name in `subflow`; discovering a file does not automatically mean it receives the ID you expect.

### Looking Up Flows by ID or by Path?

The ID is the **access contract** between the parent flow and the registry. Do not treat a file name or folder name as proof that `subflow="addressVerification"` will work. If an ID is explicitly registered as `addressVerification`, that exact name must be used when calling it; if the project uses path-based ID derivation rules, check the actual ID exposed by the registry.

In applications with multiple modules/registries or overlapping flow names, avoid ID collisions and verify that the registry/flow builder used by the parent flow can resolve references to the child flow. When troubleshooting errors, check **the actual ID, the actual registry, and the resource path** before suspecting transitions.

## 5. Complete Example: Parent Flow Calling Address Verification Flow

Suppose model `CheckoutForm` has a `shippingAddress` property of type `String`. The parent flow `checkout` contains an address entry page, a subflow-calling state, a confirmation page, and two end outcomes.

**Parent flow — `checkout.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="checkoutForm" class="com.example.checkout.CheckoutForm" />

    <view-state id="editAddress"
                view="checkout/address"
                model="checkoutForm">
        <binder>
            <binding property="shippingAddress" required="true" />
        </binder>

        <transition on="verify" to="verifyAddress" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <subflow-state id="verifyAddress" subflow="addressVerification">
        <input name="address"
               value="flowScope.checkoutForm.shippingAddress" />

        <transition on="verified" to="reviewOrder">
            <set name="flowScope.normalizedAddress"
                 value="currentEvent.attributes.normalizedAddress" />
        </transition>
        <transition on="rejected" to="editAddress" />
    </subflow-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="edit" to="editAddress" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" />
</flow>
```

Notice that `normalizedAddress` is only assigned after the `verified` outcome. The review screen should use the normalized address when available, and clear/recompute dependent data if the user goes back to edit the address. Actual order persistence or access checks belong in the appropriate business step; the `confirm` transition going straight to `completed` in this example is only to keep the subflow call clear.

### Child flow — `verify.xml`:

The child flow declares input `address`, calls a service to verify the address, lets the user confirm the result, and terminates with one of two outcomes:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="address" type="java.lang.String" required="true" />

    <action-state id="checkAddress">
        <evaluate expression="addressService.verify(flowScope.address)"
                  result="flowScope.verificationResult" />
        <transition on="success" to="routeResult" />
    </action-state>

    <decision-state id="routeResult">
        <if test="flowScope.verificationResult.valid"
            then="confirmAddress"
            else="rejected" />
    </decision-state>

    <view-state id="confirmAddress" view="address/confirm">
        <transition on="accept" to="verified" />
        <transition on="edit" to="rejected" />
    </view-state>

    <end-state id="verified">
        <output name="normalizedAddress"
                value="flowScope.verificationResult.normalizedAddress" />
    </end-state>
    <end-state id="rejected" />
</flow>
```

This snippet assumes the `addressService.verify(String)` bean returns an object with a boolean `valid` property and a `String` `normalizedAddress` property. The corresponding classes, beans, and views must be provided by the application. When the action succeeds, the result of `evaluate` is stored in `flowScope.verificationResult`; `routeResult` chooses whether to display the confirmation screen or return the `rejected` outcome.

On the `verified` branch, `<output>` on the `end-state` exposes data to the caller. When the subflow ends, the outcome can be processed in the `subflow-state` transition; for example, reading `currentEvent.attributes.normalizedAddress` to place it into the parent flow's `flowScope.normalizedAddress`. Verify the mapping mechanism and expression syntax on the exact Web Flow version used by your project, as this sits at the boundary between two distinct flow scopes.

## 6. Sequence of an Invocation and Return

The coordination between parent and child flows can be read in six steps:

1. The user is at `editAddress` in the `checkout` flow and submits the `verify` event.
2. `view-state` binding/validation completes as configured, then the transition enters `verifyAddress`.
3. Spring Web Flow looks up the child flow `addressVerification` via the `subflow` reference in the available registry configuration.
4. The input mapper reads `flowScope.checkoutForm.shippingAddress` in the parent flow and passes it to the child flow's `address` input.
5. The child flow runs through `checkAddress`, `routeResult`, and may pause at `confirmAddress` to wait for the user. When it reaches an `end-state`, it returns outcome `verified` or `rejected`; if `verified`, `normalizedAddress` is emitted.
6. The parent flow receives the outcome, executes the matching transition, and continues at `reviewOrder` or `editAddress`.

```text
checkout/editAddress
   --event verify-->
checkout/verifyAddress (subflow-state)
   --lookup "addressVerification"-->
addressVerification/checkAddress
   --result valid-->
addressVerification/confirmAddress
   --event accept-->
addressVerification/end-state verified
   --output normalizedAddress-->
checkout/subflow transition on="verified"
   --set flowScope.normalizedAddress-->
checkout/reviewOrder
```

**Transitioning from a parent flow into a subflow does not mean creating a new HTTP request.** With automatic states, Web Flow can execute multiple steps in a single request turn. When a child flow's `view-state` is reached, user interaction on the subsequent request resumes the appropriate execution. Execution keys and session storage depend on `FlowExecutionRepository`, not on every subflow having its own mandatory URL.

## 7. Scopes of Parent and Child Flows

Both flows maintain their own data in `flowScope`. Do not assume `flowScope.checkoutForm` in the parent flow automatically appears under the same name inside the child flow:

| Data | Where Produced | Proper Way to Pass |
| --- | --- | --- |
| `checkoutForm.shippingAddress` | Parent flow | `<input name="address" value="..."/>` |
| `address` | Child flow input | Read by child flow via `flowScope.address` as declared |
| `verificationResult` | Child flow action | Kept in the child flow's `flowScope` |
| `normalizedAddress` | Output of `end-state verified` | Parent receives and stores it via the outcome transition |
| Conversation-wide shared data | `conversationScope` | Shared intentionally only when genuinely needed |

**Prefer input/output contracts over reaching across scopes.** That way, the child flow can be called from `checkout` or `editProfile` without knowing how the parent names its variables.

With mutable Java objects, passing a reference into a child flow does not necessarily create an independent copy. If a child flow's service or screen mutates that object, consider side effects on parent data and state snapshot/persistence mechanisms. Data meant to be returned explicitly should be modeled as outputs rather than relying on implicit mutation of an input object.

`conversationScope` can be useful when flows in the same conversation must share data, but it increases coupling if overused. Objects kept across requests must also fit the `FlowExecutionRepository` save/restore strategy.

## 8. Correctness of Inputs, Outputs, and Outcomes

A `subflow-state` introduces three contracts that must align independently:

| Contract | Parent Side | Child Side | If Mismatched |
| --- | --- | --- | --- |
| Definition | `subflow="addressVerification"` | Registry has flow ID `addressVerification` | Cannot find child flow |
| Input | `<input name="address" .../>` | `<input name="address" ... required="true"/>` | Missing or wrong input type on start |
| Outcome | `<transition on="verified".../>` | `<end-state id="verified">` | No target transition for outcome |
| Output | Reads `normalizedAddress` after outcome | `<output name="normalizedAddress" .../>` | Parent does not receive expected data |

When designing a reusable child flow, document the name, type, and semantics of inputs/outputs, the list of valid outcomes, and error cases. For example:

```text
Flow: addressVerification
Input:
  address: String, required
Outcomes:
  verified: address has been confirmed
  rejected: user chose to edit or address failed criteria
Output on verified:
  normalizedAddress: String
```

Do not use a generic `success` outcome for every behavior if callers need to distinguish "user verified", "user cancelled", and "service failed". Meaningful outcome names make the parent flow easier to understand and test.

## 9. Common Errors When Looking Up Child Flows

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Parent flow runs, but calling subflow fails | ID in `subflow` does not exist in registry | Match against the exact registered ID |
| XML resource exists, yet flow still cannot be found | Path is right, but resource isn't registered or wrong registry is used | Check `flow-location` / `flow-location-pattern` and executor configuration |
| Child flow is found, but fails to start | Missing required input or wrong input type | Compare `<input>` in parent and child, test input mapping |
| Child flow finishes, but parent does not transition | `end-state` outcome does not match `on` in parent | Compare `end-state` ID and transition event |
| Parent has no data after child finishes | Output not declared or not mapped back | Check end-state output and parent's expression reading output |
| Fails only on a rare branch | Invalid expression, bean, or view on that branch | Exercise every branch in flow-execution tests |
| Two flows have confusing IDs | Multiple definitions registered with duplicate/unclear names | Assign distinct IDs, inspect list of flow IDs in registry |
| Returning to parent loses data | Wrong scope used or object mutated outside contract | Check `flowScope`, input/output, and execution lifecycle |

**Finding a child flow is a navigation configuration step, not a database query for a business entity.** If the `addressVerification` definition is not resolved by the registry, changing `addressService` will not fix the ID lookup error.

### Effective Diagnostic Order

1. Check whether the calling state's `subflow` attribute has the right ID.
2. Check the XML resource and the actual ID registered in the flow registry.
3. Check whether that registry is the one used by `FlowExecutor` / the flow builder.
4. Check required inputs and input data types.
5. Check `end-state` outcomes and transitions handling those outcomes.
6. Only then inspect expressions, Spring beans, validation, and view content in the child flow.

Separating each error layer avoids editing navigation XML when the real cause is an unregistered resource, and vice versa.

## 10. Binding, Validation, Access Control, and Errors in Subflows

A child flow can contain its own `view-state`, so it can also perform form binding and validation during user interaction. Do not confuse subflow **input mapping** with **data binding from an HTTP form**:

- `<input>` transfers data from the **parent flow to the child flow** when starting the subflow.
- Binding in a `view-state` transfers data from the **request into the model** when the user submits that screen.
- Validation checks typed data and relevant rules before allowing the transition to proceed.
- Business and authorization checks must still be enforced in services, especially when data changes across requests.

If a parent flow passes `customerId` to a child flow, the child flow should not trust that merely having a `Long` ID means the current user is allowed to access that customer. Similarly, an address verification subflow might report `rejected` for unsuitable input, while transient system failures should be categorized with messages, exception handlers, or dedicated outcomes if recoverable.

For **Cancel** or **Back** buttons in a child flow's view, you can configure transitions to skip binding/validation when the intent is to navigate without saving incomplete data:

```xml
<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

This only applies if `cancelled` is a valid target state in the child flow and the parent handles the `cancelled` outcome if needed. Do not copy cancel buttons mechanically: if the parent only handles `verified` and `rejected`, add a transition for `cancelled` before letting the child emit that outcome.

## 11. Testing Child Flow Lookup and Returning to Parent

You need both **isolated child flow tests** and **parent–child integration tests**. Unit-testing the address verification service does not prove the registry can find the child flow, nor does it prove outcomes take the parent flow to the right state.

### Testing Flow Registration

At the configuration level, verify that the registry contains the expected ID, e.g., using the lookup API of your Spring Web Flow version:

```java
// Test outline; flowRegistry obtained from the Spring test context.
FlowDefinition child = flowRegistry.getFlowDefinition(
    "addressVerification");

assertNotNull(child);
assertEquals("addressVerification", child.getId());
```

This illustrates a **lookup by flow ID**. In real code, import the corresponding types and run the test inside a context containing the application's actual registry. If the project uses location patterns, verify the actual IDs in the registry rather than guessing from file names.

### Navigation Test Matrix

| Given / When | Then Verify |
| --- | --- |
| Parent at `editAddress`, user submits `verify` with valid form | Engine enters `verifyAddress` and starts `addressVerification` |
| Address passed from parent | Child's `flowScope.address` holds the exact input value |
| Service returns invalid address | Child ends with `rejected`, parent returns to `editAddress` |
| Service valid, user submits `accept` | Child ends with `verified`, parent enters `reviewOrder` |
| Child exports `normalizedAddress` | Parent receives output and stores it per mapping |
| User edits address and calls child again | Subflow receives the **new value**, not stale normalized results |
| `subflow` ID intentionally wrong in a dedicated test config | Test catches the missing flow definition before navigating |
| Child emits an outcome unhandled by parent | Test exposes the transition gap |
| Child encounters a categorized service error | Flow displays or handles the error per the designed recovery contract |
| User goes back/refreshes across multiple requests | Data, state, and execution key remain consistent with the repository |

At the flow-execution test level, you can use **Spring Web Flow Test support** to start the flow, send events via a mock external context, and assert the active state. Actions depending on databases or external APIs should use fakes/mocks. However, do not mock the Web Flow engine itself if your goal is to verify subflow invocation and return transitions.

### Checking Invocation Count and Consistency

If a subflow performs data writes or payment calls, tests should check side effects when the user retries, goes back, or refreshes. `subflow-state` alone does not provide idempotency: services still need safeguards against duplicate transactions. The strongest test exercises the full request sequence and confirms data is restored properly.

## 12. Organizing Subflows for Reuse and Maintainability

A reusable child flow should have clear boundaries:

1. **Stable identifier:** the flow ID is the contract, freeing callers from knowing physical XML locations.
2. **Minimal input:** pass only needed values instead of entire unrelated object graphs.
3. **Public output:** provide the data callers need after the child flow ends.
4. **Meaningful outcomes:** `verified`, `rejected`, `cancelled` express results better than a contextless `done`.
5. **Intentional scoping:** internal data in child flow scope, returned data via output, conversation-shared data only when necessary.
6. **Conventional error handling:** recoverable errors modeled as explicit branches; unhandled exceptions managed via exception handling mechanisms.
7. **Isolated and integration tests:** child works standalone; parent works when calling via registry and handling outcomes.

Calling subflows by ID also makes file reorganization easier. Moving `verify.xml` to a new location only requires updating the corresponding registry configuration without touching callers, as long as the flow ID and input/output/outcome contracts stay stable.

Do not abuse `conversationScope` to "conveniently share" everything between parent and child flows: such a design couples flows implicitly and makes them hard to test in isolation.

## 13. Practice Exercise: Reusing the Address Verification Flow

Create two parent flows, `checkout` and `editProfile`, both calling the `addressVerification` child flow. Each parent uses the output differently: `checkout` uses the normalized address for shipping, while `editProfile` uses it to update the profile.

Requirements:

1. Register all three flows in the registry and verify each flow's actual ID.
2. In each parent flow, declare a `subflow-state` pointing to `addressVerification`, passing the `address` input from the appropriate scope.
3. In the child flow, declare the required input, a data verification step, and the `verified` / `rejected` end-states.
4. On `verified`, emit `normalizedAddress`; the parent receives the output and navigates to the appropriate next screen.
5. On `rejected`, each parent returns to its own screen, preserving the user data that needs editing.
6. Try changing the ID in `subflow` to an unregistered value to confirm tests detect the lookup failure.
7. Send missing or wrong-typed inputs to test the input contract and error reporting.
8. Run tests across multiple requests, edit the address, and retry; ensure the new value is used without duplicate side effects.

Success means **the same child flow** is looked up by ID from both parent flows, processes data under a shared contract, and returns outcomes/outputs so each parent decides its own next step.

In Spring Web Flow, `subflow-state` is the boundary connecting **parent flow navigation** with **reusable child flow processes**. For this boundary to work reliably, declare `subflow` accurately, ensure the flow registry resolves the ID, pass inputs transparently, and map outcomes/outputs when the child flow ends. When combined with tests for binding, validation, scopes, sessions, and recovery branches, multi-step web journeys remain maintainable while keeping navigation responsibilities centralized in flow definitions.
