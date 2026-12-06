# Testing Post-Merge Definitions to Catch Unintended Configuration

In the **SPRING_WEB_FLOW** module, flow inheritance lets multiple journeys share inputs, initialization data, states, and transitions. A child flow can extend or customize part of a parent flow's definition. Runtime behavior is produced from the definition after the framework processes inheritance relationships, so reading the child flow XML alone is not enough to know the full final configuration.

A small change in a parent flow can affect multiple child flows. A child state sharing an ID with a parent state can change the view or combine transitions according to Spring Web Flow's merge rules. Without testing the post-merge result, the application may accidentally lose a cancel transition, run an initialization action twice, alter model binding, or route to an invalid state. This lesson shows how to inspect merged definitions and test child flow behavior to catch those discrepancies.

## 1. Why Must You Test After Merging?

When one flow inherits from another, the final definition is built from multiple sources:

- The parent flow provides shared configuration such as inputs, variables, lifecycle actions, states, and transitions.
- The child flow can add states or customize inherited states according to the framework's inheritance rules.
- The child flow can add its own configuration such as views, actions, transitions, or error handling.
- Builder configuration, the registry, and referenced beans also affect how the flow builds and executes.

Therefore, two layers of results must be verified:

1. **Post-merge structure:** which states, inputs, transitions, actions, and attributes does the child flow contain after the registry builds it?
2. **Runtime behavior:** when events are sent to the child flow, which state activates, which actions run, what data binds, and how does the flow finish or recover?

Structural inspection catches missing or extra configuration before runtime. Behavioral testing confirms that configuration actually yields the intended journey.

## 2. Example Parent and Child Flows

Suppose the application has a shared booking-edit process. The parent flow holds the `bookingId` input, loads the booking, and supplies the edit state and cancel transition:

```xml
<flow id="baseBooking" abstract="true">
    <input name="bookingId" type="long" />

    <on-start>
        <evaluate expression="bookingFlowService.loadEditable(bookingId)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="editBooking" view="booking/edit" model="booking">
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="cancelled" />
</flow>
```

A flow for VIP customers inherits the shared configuration, swaps the edit view, and adds a submit branch for review:

```xml
<flow id="vipBooking" parent="baseBooking">
    <view-state id="editBooking" view="booking/vip-edit" model="booking">
        <transition on="submit" to="reviewBooking" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review" />
</flow>
```

In this example, the child flow's `editBooking` has the same ID as a state in the parent flow. The configuration intent is to use the VIP view, retain the booking model, preserve inherited cancellation, and add a `submit` event leading to `reviewBooking`. Exact merge details must be verified on the Spring Web Flow version and builder configuration your application uses; do not assume child XML always replaces the entire parent state or always preserves every parent element.

A test suite for `vipBooking` must confirm the post-merge result matches intent:

| Component | Expected Result |
|---|---|
| Flow ID | `vipBooking` is a launchable flow |
| Input | `bookingId` remains declared and can be passed in |
| `on-start` | `loadEditable` runs the expected number of times and stores `booking` in `flowScope` |
| State `editBooking` | Selected view is `booking/vip-edit`, model remains `booking` |
| Transition `cancel` | Inherited cancel branch still leads to `cancelled` |
| Transition `submit` | New branch leads to `reviewBooking` |
| State `reviewBooking` | Child flow's review view is activated |

If any of the results above is wrong, revisit the parent/child definitions and merge rules rather than weakening assertions to accept unintended behavior.

## 3. Verifying the Registry Can Build the Child Flow

Before testing individual events, have the application or test context initialize the flow registry with the exact resources and `FlowBuilderServices` used in production. The registry must find both parent and child flows and resolve the `parent` relationship.

Initial structural checks should verify:

- The parent flow resource is registered with the right ID and can serve as a parent.
- The child flow references the exact parent ID rather than accidentally pointing to a similarly named flow.
- The child flow is registered with its own ID and can be launched by that ID.
- There are no unintended duplicate state IDs, transitions pointing to nonexistent states, or expressions referencing unregistered beans.
- Declared inputs, variables, and types are compatible with the actions and views that use them.
- The flow builds with the same expression parser, conversion service, and validator as the application environment.

Successful registry initialization is a crucial check, yet it does not prove post-merge behavior is correct. A flow can parse cleanly even when a structurally valid transition routes users down the wrong business branch.

## 4. Checking Inherited or Customized States and Transitions

States are typically where most changes happen under inheritance. A child flow can reuse a parent state, add new states, or declare a state with the same ID to customize it. For each critical state, build a contract table listing attributes that must be preserved, attributes allowed to change, and events that must be supported.

Example contract for `editBooking`:

| Attribute | From Parent Flow | Child Flow Intent | What to Check |
|---|---|---|---|
| State ID | `editBooking` | Keep ID unchanged | State exists exactly once in child flow |
| View | `booking/edit` | Change to `booking/vip-edit` | VIP view is selected |
| Model | `booking` | Keep unchanged | Model attribute points to the right object |
| `cancel` event | Routes to `cancelled` | Retain | Event still works |
| `submit` event | Not present | Add | Event routes to `reviewBooking` |

Do not test only the new transition. A common merge bug is old configuration silently disappearing or changing unintentionally. Therefore, every state customization should include assertions for both the new behavior and the inherited behavior that must remain.

In addition, check states that were not customized. If the child flow only customizes `editBooking`, other shared states such as `cancelled`, `error`, or `completed` must still be present per design. Checking the expected list of states catches states accidentally dropped from the merged result.

## 5. Checking Inputs, Variables, and Initialized Data

Inherited inputs and variables can form a contract across multiple states. If a child flow accidentally renames or changes a type, expressions in `on-start`, actions, and views may read wrong data.

For the booking example, verify:

- `bookingId` is accepted when launching `vipBooking`.
- The `bookingId` value has the right type and converts per configuration.
- `loadEditable` receives the exact ID and executes only the expected number of times.
- The result is stored in `flowScope.booking`, not accidentally written to another scope or variable name.
- `editBooking` reads the initialized model properly.
- If the child flow declares an extra input with the same name, its type or default value remains compatible with callers.

In particular, test how many times initialization actions execute. When both parent and child declare lifecycle actions or configure actions in multiple places, merge changes can invoke an operation multiple times. For data reads, running twice increases cost; for reserving stock or creating records, repeated execution causes business bugs.

## 6. Checking Binders and Validation After Merging

A parent flow may define a `model`, `<binder>`, and form validation. When a child flow swaps views or adds fields, binding configuration must be re-verified. Just because a child view renders an extra input does not automatically mean that property is allowed to bind.

For instance, if the parent flow permits editing only name and email:

```xml
<view-state id="editBooking" view="booking/edit" model="booking">
    <binder>
        <binding property="customer.name" />
        <binding property="customer.email" />
    </binder>
    <transition on="submit" to="reviewBooking" bind="true" validate="true" />
</view-state>
```

The child flow switches the view to `booking/vip-edit` and adds a VIP note field. You must explicitly decide whether `note` is allowed to bind. If yes, declare and test that property path in the child configuration per merge rules. If no, a view rendering an unbindable field must be caught by request testing.

Required test cases:

- Inherited fields still bind to the right properties.
- New child-flow fields bind only when explicitly allowed.
- Sensitive properties such as `ownerId`, `totalPrice`, and `approved` cannot be updated by forged requests.
- Parent validation still runs or is replaced strictly as intended.
- Type conversion errors and validation errors keep the flow in the appropriate view-state.
- Error messages attach to the exact property paths in the child view.

## 7. Checking Actions, Execution Order, and Exception Handlers

Actions can appear in `on-start`, `on-entry`, `on-render`, `on-exit`, transitions, or `action-state`s. After merging, confirm which actions run, in what order, and along which branches.

For each important action, specify:

| Execution Point | Question to Test |
|---|---|
| `on-start` | Does the initialization action run exactly once when the child flow starts? |
| `on-entry` | When entering an inherited or customized state, which view-preparation action runs? |
| `on-render` | Do refreshes or validation errors cause actions to rerun? |
| Transition action | Does only the matching event trigger the action? |
| `on-exit` | When leaving the state via both `submit` and `cancel` branches, does cleanup run properly? |
| `action-state` | Do returned events match transitions in the child flow? |

If the parent flow defines an exception handler or recovery action, verify the child flow still handles the right error types and does not accidentally bypass essential handlers. Test both recoverable business errors and unexpected technical failures. Do not merely assert an error page renders; verify the flow does not advance to a success state when an action fails.

## 8. Testing Child Flow Behavior

Behavioral tests should launch the **child flow** via the flow registry/executor so Spring Web Flow actually constructs the merged definition. Testing the parent flow in isolation does not prove the child flow behaves properly after customization.

With Spring Web Flow's test support, you can use `MockExternalContext` to fire events and inspect the current state. The structure below is pseudocode describing test harness steps; exact helper names depend on your base test class and library version:

```java
@Test
void vipFlowKeepsInheritedCancelAndAddsSubmit() {
    MockExternalContext context = new MockExternalContext();
    context.putRequestParameter("bookingId", "42");

    flowTestHarness.start("vipBooking", context);
    assertCurrentState("editBooking", context);
    assertRenderedView("booking/vip-edit", context);
    verify(bookingFlowService).loadEditable(42L);

    context.setEventId("submit");
    flowTestHarness.resume(context);
    assertCurrentState("reviewBooking", context);

    // Start a fresh execution to test the inherited transition.
    MockExternalContext cancelContext = new MockExternalContext();
    cancelContext.putRequestParameter("bookingId", "42");
    flowTestHarness.start("vipBooking", cancelContext);
    cancelContext.setEventId("cancel");
    flowTestHarness.resume(cancelContext);
    assertCurrentState("cancelled", cancelContext);
}
```

This snippet illustrates testing two independent branches. In real tests, configure mock services and assertions using the API of your test support framework; do not treat `flowTestHarness` as a built-in framework class. Using a fresh execution for the `cancel` branch keeps the test unaffected by the first execution having already moved to `reviewBooking`.

A test suite for a child flow should cover at a minimum:

1. Launching the child flow with valid input and asserting the initial state.
2. Verifying initialized data and that parent actions were invoked the expected number of times.
3. Firing inherited events such as `cancel` and asserting the target state.
4. Firing new child events such as `submit` and asserting the target state.
5. Firing undeclared events and asserting errors/invalid conditions are handled per configuration.
6. Submitting forms with valid fields, wrong-type fields, and fields outside the allowlist.
7. Simulating service exceptions and verifying exception handlers or error branches work properly.
8. Verifying flow termination and data returned to callers if the child acts as a subflow.

## 9. Testing Multi-Level Inheritance and Parent Changes

A flow can inherit from an intermediate flow, e.g. `baseBooking` → `standardBooking` → `vipBooking`. In that setup, changes in `baseBooking` can affect both child layers; changes in `standardBooking` can affect `vipBooking` specifically.

For inheritance chains, test:

- The direct parent declared by the child matches the design.
- States or actions added at the intermediate layer appear in the final flow.
- Customizations at the final layer change the exact intended attributes.
- Configuration from the root layer remains intact when not overridden.
- No actions or transitions are duplicated across layers.
- No state IDs or variable names collide unintentionally.

Whenever changing a parent flow, rerun test suites for all dependent child flows. If there are many child flows, maintain a parent-child relationship table in design docs or test suites so CI knows which flows to retest. Never run only the parent flow's tests and assume child flows remain safe.

## 10. Distinguishing Definition-Build Errors from Behavioral Errors

These two error groups require different handling:

| Error Group | Examples | How to Detect |
|---|---|---|
| Build/parse errors | Parent not found, duplicate state IDs, transition pointing to nonexistent state, invalid expression syntax | Initialize registry and build flows in test context |
| Configuration merge errors | View swapped unintentionally, inherited transition lost, binder or action altered | Inspect child flow structure after registry builds it |
| Runtime routing errors | Event leads to wrong state, action runs twice, error branch goes to success | Flow execution tests with events and mock services |
| Data errors | Wrong input type, model missing property, disallowed field still binds | Binding/validation tests with valid and forged requests |
| Recovery errors | Execution fails with no fallback path, cleanup skipped | Test exceptions, retries, refreshes, and flow termination |

If the registry cannot build the flow, fix configuration and resources first. If the registry succeeds but states or events behave wrongly, inspect the merged result and run behavioral tests. Accurate classification finds root causes faster and prevents adding band-aid workarounds in child flows.

## 11. Principles to Keep Tests From Becoming Brittle

Inheritance tests should assert the flow's public contract rather than coupling to every internal XML detail. Key principles:

- Assert on flow IDs, states, views, events, inputs, scopes, and business outcomes actually observable by callers or users.
- For security-critical settings such as binder allowlists or action counts, add direct checks because these form security and side-effect boundaries.
- Do not compare entire XML documents as strings; attribute order or formatting does not represent behavior.
- Use mocks or fake services with deterministic results so tests do not depend on databases, wall-clock time, or external services.
- Verify both inherited behavior that must stay and newly added behavior; never test only the new branch.
- When intentionally changing the contract, update assertions and document why parent behavior no longer applies to the child.

Avoid asserting every internal attribute when it has no effect on behavior. However, settings affecting binding permissions, action side effects, scoped data, or error handling require explicit assertions.

## 12. Checklist Before Accepting Inheritance Changes

Before merging parent/child flow changes into the main branch, verify:

1. The flow registry builds both parent and child with the exact builder context.
2. The child flow launches by its own ID and receives all required inputs.
3. Inherited states meant to stay are present; customized states use the right views and models.
4. Existing transitions meant to stay still work; new transitions point to valid states.
5. Lifecycle and transition actions run the exact number of times in the right order.
6. Binder allowlists, type conversion, and validation remain accurate for the child view.
7. Scopes retain the right data across states without exposing sensitive data.
8. Exception handlers and recovery branches were not altered unintentionally.
9. All other child flows inheriting the same parent have passed their related tests.
10. CI verifies flow parsing/building and runs flow execution tests for key journeys.

Definition inheritance helps reuse configuration, yet the outcome must be treated as one complete post-merge contract. Inspect the child flow structure built by the registry, then run critical events directly against the child flow. When both preserved inherited parts and new customizations have explicit assertions, changes in either parent or child flows are far less likely to cause unexpected navigation, binding, or side effects.
