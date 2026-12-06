# Distinguishing Definition Reuse from Subflow Invocation

In the **Definition Inheritance** chapter, Spring Web Flow offers two ways to organize shared parts of a flow: flow definition inheritance and subflow invocation. Both avoid duplicating navigation logic in controllers, yet they address different needs. Inheritance reuses a flow's structure right at the definition level; a subflow invokes a separate child process while the parent flow is running.

With **SPRING_WEB_FLOW**, this distinction matters when designing multi-step journeys. If multiple flows share the same skeleton of states and transitions while differing in a few screens or outcomes, definition inheritance is usually suitable. If a process has its own lifecycle and outcomes and can be called from multiple parent flows, a subflow is usually a better boundary.

## 1. Two Mechanisms Solving Two Types of Reuse

Imagine a system with two journeys: standard room booking and corporate booking. Both share review, confirmation, and completion steps. They can share a flow skeleton while differing in confirmation views and a few specific steps.

Another process is payment. Payment has its own states, events, error handling, and outcomes; multiple booking or purchasing journeys can invoke this process. That makes it a natural candidate for a subflow.

| Criterion | Flow Definition Inheritance | Subflow Invocation |
|---|---|---|
| Purpose | Create a concrete flow from a shared flow definition. | Call a reusable sub-process from a running flow. |
| When combined | When Web Flow builds the inheriting child flow's definition. | When the parent flow reaches a `subflow-state` at runtime. |
| Runtime structure | The inherited flow runs as its own flow execution. | The parent flow pauses at the `subflow-state` while the child flow executes. |
| States and transitions | Child flow receives inherited states and transitions, and can add or customize parts as needed. | Child flow has its own states, transitions, and end outcomes. |
| Data exchange | Uses the inherited flow's model and scope; definition elements are inherited per configuration. | Uses subflow input/output mappings and outcomes to exchange data with the parent flow. |
| Completion | Ends the inherited flow at its end-state. | Subflow ends and returns an outcome to the parent flow; parent resumes along the matching transition. |

Remember that inheritance does not create a nested child flow running inside a parent flow. A subflow is what represents a nested flow execution invoked from a state of a parent flow.

## 2. Inheriting a Flow Definition

A flow definition can be declared `abstract="true"` to serve as a parent definition. A concrete flow declares the `parent` attribute with the parent flow's ID. Shared states, transitions, and variables can be reused; a child flow can add states or redeclare a state with the same ID to customize behavior.

For example, a parent flow `baseBooking` defines a review step and confirmation transitions:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <var name="booking" class="com.example.booking.BookingForm" />

    <view-state id="reviewBooking" model="booking">
        <transition on="confirm" to="completed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

The corporate booking flow inherits this definition and supplies its own end views:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      parent="baseBooking"
      start-state="reviewBooking">

    <end-state id="completed" view="booking/business-confirmation" />
    <end-state id="cancelled" view="booking/cancelled" />
</flow>
```

The child flow receives the `booking` model, the `reviewBooking` state, and the transitions from the parent definition. It redefines the end-states to pick views tailored for corporate customers. Both parent and child flows must be registered so the flow registry can locate each definition; the `parent` value must match the parent definition's ID.

In practice, an abstract parent flow is not launched directly. The application launches the concrete flows that inherit from it. This prevents users from accidentally accessing a skeleton that lacks complete views or rules.

## 3. Adding or Customizing What Needs Adaptation

A child flow does not need to duplicate the entire parent definition. It can keep shared states unchanged and add states specific to a business variant. When a state's behavior needs adjustment, the child flow can declare a state with the same ID to customize the corresponding definition.

For example, the corporate variant needs an extra contract-code check before reviewing:

```xml
<flow parent="baseBooking" start-state="checkContract">
    <view-state id="checkContract">
        <transition on="valid" to="reviewBooking" />
    </view-state>

    <end-state id="completed" view="booking/business-confirmation" />
</flow>
```

The `reviewBooking` state is still inherited and can serve as the target of a transition from the new state. When customizing a state, carefully inspect the final definition the child flow will use: never assume every child node automatically merges or replaces as expected without checking. Explicitly declare the transitions the variant actually supports and ensure every transition target exists.

Inheritance helps when flows share most of their structure and differ in only a few points. If a child flow must change nearly the entire state graph, inheritance can make dependencies hard to follow; in that case, consider separating independent processes or creating a smaller shared flow.

## 4. Calling a Subflow from a Parent Flow

A subflow is called via `subflow-state`. The parent flow specifies the flow ID in the `subflow` attribute, passes inputs via `<input>`, and declares transitions keyed by the outcomes returned by the child flow.

For example, a booking flow calls the `payment` flow to handle payment:

```xml
<subflow-state id="payForBooking" subflow="payment">
    <input name="amount" value="booking.total" />
    <input name="bookingReference" value="booking.reference" />

    <transition on="paid" to="completed">
        <set name="flowScope.paymentReference"
             value="currentEvent.attributes.paymentReference" />
    </transition>
    <transition on="declined" to="paymentProblem" />
    <transition on="cancelled" to="cancelled" />
</subflow-state>

<end-state id="completed" view="booking/confirmation" />
<view-state id="paymentProblem" />
<end-state id="cancelled" view="booking/cancelled" />
```

The `payment` flow receives inputs, executes the payment steps, and finishes with an outcome. On successful payment, the end-state returns a reference code:

```xml
<flow>
    <input name="amount" type="java.math.BigDecimal" />
    <input name="bookingReference" />

    <!-- States for entering payment method and confirming payment -->

    <end-state id="paid">
        <output name="paymentReference" value="payment.reference" />
    </end-state>
    <end-state id="declined" />
    <end-state id="cancelled" />
</flow>
```

The end-state IDs (`paid`, `declined`, `cancelled`) become the outcomes that the parent flow matches in the `on` attribute of transitions on `subflow-state`. The `paymentReference` output is returned in event attributes; the parent flow can store it in its own scope for subsequent steps.

The parent flow waits for the subflow to finish before continuing. If the subflow returns an outcome without a matching transition, the parent flow cannot follow the expected branch. Therefore, explicitly declare all possible outcomes and decide how to handle each case.

## 5. Differences in Scope and Lifecycle

Definition inheritance does not create a new runtime flow boundary. Inherited states run inside the concrete flow's execution; the model and `flowScope` belong to that execution.

A subflow has its own flow scope. Internal subflow data lives while the subflow runs and is released when the subflow ends. Conversation scope can be shared between a parent flow and its subflows within the same conversation. Data needed by the parent flow after the subflow finishes should be returned via `output` or stored in an appropriate parent scope.

| Data | Definition Inheritance | Subflow Invocation |
|---|---|---|
| Shared model | Belongs to the concrete child flow's execution. | Parent and child flows have separate models/flow scopes; data passes via input/output. |
| Internal variables | Inherited variables belong to the running concrete flow. | Variables in a subflow's flow scope do not automatically become variables in the parent's flow scope. |
| Data shared across multiple steps | Kept in the inherited flow's scope. | Use input/output, conversation scope, or persistent storage depending on lifecycle. |
| On completion | The concrete flow releases its scope. | Subflow releases its own flow scope; parent resumes and the conversation remains active. |

Do not use conversation scope just to pass a single value back from a subflow to its parent. For explicit result data, input/output mappings make the contract between the two flows easier to understand and test.

## 6. Choosing the Right Mechanism for Real Scenarios

Use definition inheritance when flows share the same overall process, the same main states, and the same transition rules. Differences are typically views, actions, a few transitions, or extra variant-specific steps. For example, standard booking and corporate booking share entry, review, and confirmation steps.

Use a subflow when the reusable piece is a business process that can be described independently, has its own state graph, and produces clear outcomes. Examples include payment, identity verification, or shipping address selection. The child flow should have stable inputs/outputs and outcomes so multiple parent flows can call it without knowing internal details.

An application can combine both. Booking flows can inherit `baseBooking`, and then each concrete flow calls the same `payment` subflow. Inheritance shares the booking journey skeleton; the subflow encapsulates the payment process.

```mermaid
flowchart TD
    A[baseBooking: abstract flow definition] --> B[standardBooking: inherited flow]
    A --> C[businessBooking: inherited flow]
    B --> D[subflow-state: payment]
    C --> D
    D --> E[Outcome paid / declined / cancelled]
    E --> F[Parent flow continues by outcome]
```

## 7. Testing Both Mechanisms at the Right Level

Testing inheritance requires verifying that the concrete flow after building has all expected states and transitions:

- Launch the child flow and verify the start state is right.
- Fire events through inherited states and verify transitions reach the right targets.
- Verify customized states use the child flow's view or actions.
- Verify inherited variables have the expected types and initial values.
- Confirm the abstract parent flow is not exposed as an unintended flow entry point.

Testing a subflow should be split into two layers:

- **Testing the subflow in isolation:** provide inputs, send the child flow's events, and assert each end-state/outcome along with outputs.
- **Integration testing the parent flow:** run up to `subflow-state`, confirm inputs are passed properly, then verify each outcome routes the parent flow to the right state and receives the right outputs.

Example test matrix for the payment process:

| Input or Situation | Outcome from Subflow | Result in Parent Flow |
|---|---|---|
| Valid amount and booking reference, payment succeeds | `paid` with `paymentReference` | Proceeds to `completed`, stores transaction code. |
| Payment gateway declines | `declined` | Proceeds to `paymentProblem`. |
| User cancels | `cancelled` | Proceeds to cancel end-state. |
| Missing required input | Initialization error or input contract error | Test asserts error is handled per configuration rather than assuming normal subflow completion. |

When testing, use the same flow registry and definition resolution setup as the application environment. A test that only invokes the child flow directly without checking the parent flow's mappings will not catch input, output, or outcome name mismatches at the integration boundary.

## 8. Common Design Pitfalls

| Symptom | Cause to Check |
|---|---|
| Child flow cannot find parent | `parent` does not match parent definition ID or parent is not registered in the flow registry. |
| Abstract flow launched directly | Template definition was not marked `abstract="true"` or registry permits unintended entry point access. |
| Inherited transition goes to nonexistent state | Child customized or removed the target state without updating related transitions. |
| Child flow does not use customized view | State needing customization was not redeclared with the exact ID, or the child's view name is wrong. |
| Parent flow does not continue after subflow | `on` does not match subflow end-state ID or transition for that outcome is missing. |
| Parent flow does not receive output | Output name, source expression, or event attribute does not match the declared mapping. |
| Subflow data disappears after completion | Data lived only in the subflow's flow scope and parent did not receive it via output or shared scope. |

When diagnosing errors, first determine whether the issue occurs while building definitions or at flow execution time. Errors involving `parent`, inherited states, and customizations typically belong to definition resolution/building; errors involving inputs, outputs, and outcomes usually surface at the subflow runtime boundary.

## 9. Practice

Design two booking variants and one shared payment process.

1. Create an abstract flow `baseBooking` with a model, review state, and confirm/cancel outcomes.
2. Create `standardBooking` inheriting `baseBooking`, using a standard confirmation view.
3. Create `businessBooking` inheriting the same definition, adding a contract-check step and customizing the confirmation view.
4. Create a `payment` subflow accepting `amount` and `bookingReference`, returning outcomes `paid`, `declined`, and `cancelled`.
5. Have both booking flows call `payment` using `subflow-state`; map `paymentReference` back to the parent flow on success.
6. Test both child flows separately to verify inherited states and customizations.
7. Test the subflow in isolation and integration-test each outcome to confirm the parent flow takes the right branch.

You have mastered this lesson when you can explain that definition inheritance combines flow structure at build time while a subflow spawns a runtime sub-process, and choose the right mechanism based on business boundaries, scope, and input/output contracts.
