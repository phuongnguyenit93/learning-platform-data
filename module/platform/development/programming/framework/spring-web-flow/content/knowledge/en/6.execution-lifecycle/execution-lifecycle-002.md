# `on-start` and Initializing Flow Data in Spring Web Flow

A multi-step web journey often needs to prepare data before displaying the first screen: identifying the target entity, checking permissions, loading choice lists, creating a form model, or setting default values. In **Spring Web Flow**, the `<on-start>` element declares the actions to run **when a flow session starts**. Centralizing initialization here allows subsequent states to work against a consistent context, instead of repeating preparation logic in every controller or page.

This lesson belongs to the **Execution Lifecycle** chapter of `SPRING_WEB_FLOW`. It focuses on coordinating inputs, `<var>`, `<on-start>`, scopes, and states to build a multi-step flow while avoiding common bugs when users navigate back, open multiple tabs, or encounter mid-journey errors.

After this lesson, you will be able to:

- Describe **when** `<on-start>` executes and why it does not re-run on every request.
- Initialize data purposefully using `<evaluate>`, `<set>`, and `<var>`.
- Choose the appropriate scope so data persists across multiple states, including when subflows are involved.
- Distinguish `<on-start>` from `<on-entry>`, `<on-render>`, and events/transitions.
- Design error handling, authorization checks, and tests for flow initialization.

## 1. Where Does `<on-start>` Fit in the Lifecycle?

A **flow definition** describes the flow structure; a **flow execution** is a specific run; a **flow session** represents an active session of a flow inside an execution. One execution can contain a parent flow and child flows. Whenever a new flow session begins, Web Flow runs the initialization step for that flow.

For a new request to the `/registration` flow, the typical conceptual sequence is:

1. Spring MVC and Web Flow determine which flow definition to launch.
2. An execution/flow session is created and launch inputs are mapped according to `<input>` declarations.
3. Declared flow variables are prepared, and actions inside `<on-start>` are executed.
4. The flow enters the start state, such as a `view-state` for entering information.
5. When the user submits an event, Web Flow **resumes** the existing execution, processes transitions, and continues the journey.

```mermaid
flowchart TD
    A["GET /registration?planId=7"] --> B["Launch flow execution"]
    B --> C["Map input planId"]
    C --> D["Initialize variables and run on-start"]
    D --> E["Enter first view-state"]
    E --> F["Render form and execution URL"]
    F --> G["POST with execution key and event"]
    G --> H["Resume: process transition"]
    H --> I["Next state"]
    I --> J{"User continues?"}
    J -->|Yes| G
    J -->|Finish| K["End-state"]
```

**Key point:** `<on-start>` is tied to **starting a flow session**, not to each HTTP request. If the user is on the second state and submits a `back` event, Web Flow returns to the previous state within the same execution; `<on-start>` does not automatically run again. Conversely, if the user reopens the launch URL such as `/registration?planId=7` and the system launches a new execution, `<on-start>` will be invoked for that new execution.

With subflows, each time the parent flow **starts a new subflow session**, the subflow's `<on-start>` executes for that subflow session. Do not think of `<on-start>` as a callback that runs only once across the lifetime of the entire application or HTTP session.

## 2. Example: Preparing Data for a Registration Process

Suppose a user selects a service plan, then enters profile details and confirms registration. The launch URL is:

```http
GET /registration?planId=7
```

The application needs to:

- Receive the required `planId` as a `Long`.
- Verify that the service plan exists, is active, and is permitted to be selected.
- Create a model for binding the registration form.
- Track the current wizard step in flow scope.

An illustrative flow XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <!-- Input contract of the flow -->
    <input name="planId" type="java.lang.Long" required="true" />

    <!-- Form model created when the flow starts -->
    <var name="registrationForm"
         class="com.example.registration.RegistrationForm" />

    <!-- Initialization actions for a new flow session -->
    <on-start>
        <evaluate expression="registrationService.requireAccessiblePlan(planId)"
                  result="flowScope.selectedPlan" />
        <set name="flowScope.currentStep" value="1" />
    </on-start>

    <view-state id="enterProfile" view="registration/profile"
                model="registrationForm">
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review" view="registration/review">
        <on-entry>
            <set name="flowScope.currentStep" value="2" />
        </on-entry>
        <transition on="back" to="enterProfile" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" view="registration/completed" />
    <end-state id="cancelled" view="registration/cancelled" />
</flow>
```

This is a teaching structure. `RegistrationForm` and the method `registrationService.requireAccessiblePlan(...)` **are application-defined**, not built-in Spring Web Flow APIs. A production system must implement the service, ensure the form exposes bindable properties, validate data before completion, and configure appropriate error handling and CSRF protection.

### Explaining the Three Initialization Tools

| Element | Role | Illustrative output |
| --- | --- | --- |
| `<input name="planId" ... />` | Receives external data **on launch**; declares type and requiredness | `flowScope.planId = 7L` |
| `<var name="registrationForm" ... />` | Declares a flow-scoped variable/model; Web Flow instantiates the specified class | `flowScope.registrationForm` |
| `<evaluate ... result="flowScope.selectedPlan" />` | Calls a bean method to load/validate input data and stores the result | `flowScope.selectedPlan` |
| `<set name="flowScope.currentStep" value="1" />` | Initializes a simple default value via expression | `flowScope.currentStep = 1` |

`<var>` is suitable when you need a typed model for form binding. `<evaluate>` is suitable when the result comes from a service, such as a database query or authorization check. `<set>` fits simple assignments. All three help prepare state; however, **not every variable needs to be declared with `<var>`**. You can write an action result directly into `flowScope`, as in the `selectedPlan` example.

In Web Flow expressions, `planId` refers to the input value mapped into the flow context. You can use `flowScope.planId` to make the value's source explicit. Avoid omitting `<input>` and arbitrarily reading `requestParameters.planId` in every action: the initial request and resume requests have different semantics, whereas an input contract is explicit and testable.

## 3. Choosing `<on-start>`, `<on-entry>`, or `<on-render>`?

These hooks differ in their **trigger points**. Confusing them is a common cause of duplicate queries, form resets, or extra database records.

| Hook | When does it run? | Suitable for |
| --- | --- | --- |
| `<on-start>` | When a new flow session starts | Loading launch context, preparing shared data, checking input preconditions |
| `<on-entry>` | When **entering a state** | Loading screen-specific data, updating the wizard step, preparing the newly entered state |
| `<on-render>` | During rendering of a view-state | Preparing data needed only for view display, when the framework performs rendering |
| `<on-exit>` | When **leaving a state** | Cleaning up temporary data or actions required upon leaving a state |
| `<on-end>` | When the flow session ends | Flow-level completion logic and appropriate cleanup |

For example, `selectedPlan` is used across multiple states and rarely changes during a single registration run, so loading it in `<on-start>` can be reasonable. `currentStep` changes as the user moves forward or backward, so updating it in each state's `<on-entry>` is better than trying to set it once in `<on-start>`.

If a state needs a list of districts that changes according to the user's selected country, loading that list should be tied to entering/re-entering the state or an event-handling action, depending on the design. Placing volatile data in `<on-start>` can cause users to see a stale copy throughout the execution.

**Note on rendering:** a view may be rendered multiple times within the same state, for example after a validation error. Logic placed in render hooks must tolerate being called repeatedly. A backward state transition can also cause `<on-entry>` to run again when the state is re-entered.

## 4. Which Scope Should Initialized Data Use?

Scope determines where data is available and how long it lives. Choose scope based on need, and avoid keeping everything in the longest scope merely for convenience.

| Scope | Lifetime | Should initialized data be stored here? |
| --- | --- | --- |
| `requestScope` | Currently processed request | Only when the data serves the current request |
| `flashScope` | Short-lived data across framework-managed render/redirect steps | Suitable for temporary messages, not as the main data source of a wizard |
| `viewScope` | Current view-state lifetime | Only for view-specific data; not appropriate for preparing context before the first state |
| `flowScope` | One flow session across multiple states | Common choice for IDs, context, and form models used across steps |
| `conversationScope` | Conversation spanning participating flow sessions | When data truly needs to be shared between parent flow and subflows |

For example, `selectedPlan` is stored in `flowScope`, so both `enterProfile` and `review` pages can reference it. At the time `<on-start>` runs, do not rely on a specific view-state's `viewScope`; the first view-state has not been entered yet.

### Why Not Put Every Object into `flowScope`?

A flow execution may need to persist and restore state in a repository. Depending on configuration, large object graphs, ORM proxies, connections, streams, or non-serializable objects can cause state persistence failures or increased memory overhead. Useful design guidelines:

- Keep `planId`, user selections, and models relatively compact in scope.
- Reload mutable information if the journey is long-running and requires up-to-date data.
- Never store database connections, transactions, or credentials in flow scope.
- Distinguish **initial display data** from **data that must be re-validated at the confirmation step**.

In particular, reading the service plan in `<on-start>` does not replace checking pricing/conditions at checkout confirmation: data can change between the moment the user starts and the moment they confirm.

## 5. Action Ordering Inside `<on-start>`

An `<on-start>` block can contain multiple actions. Order them according to data dependencies. For example, first fetch the registration plan; then build a context based on that plan:

```xml
<on-start>
    <evaluate expression="registrationService.requireAccessiblePlan(planId)"
              result="flowScope.selectedPlan" />

    <evaluate expression="registrationContextFactory.create(selectedPlan)"
              result="flowScope.registrationContext" />

    <set name="flowScope.currentStep" value="1" />
</on-start>
```

`registrationContextFactory` is also an application-defined bean. If loading `selectedPlan` fails, subsequent dependent actions cannot be considered initialized. Do not rely on data produced by an action that **has not run yet**; make dependencies explicit directly in the declaration order.

When logic is purely assigning data, `<set>` is usually clear enough. When business logic is complex, moving it into a service and calling it via `<evaluate>` is easier to test than placing long expressions in XML. Web Flow orchestrates the journey; services are responsible for business rules and transactions.

### Pay Attention to Transactions and Side Effects

`<on-start>` runs during flow initialization and **does not automatically span a single business transaction through the end of the wizard**. If transactions are needed, manage them in the service layer or through appropriate application persistence/transaction configuration.

Prefer actions that are safe when repeated across multiple launches: reading data, providing a model, and checking access conditions. Avoid placing irreversible operations here, such as:

- Charging money, submitting payment requests, or finalizing orders.
- Sending completion confirmation emails/SMS.
- Creating official business records where opening the URL again spawns a new record every time.

If the business requirement genuinely calls for creating a **draft** at the start, the service must implement duplicate prevention, retention timeouts, and abandoned-draft cleanup; you cannot rely solely on Web Flow to ensure a user's requests run only once.

## 6. Data From Input to Form Model

`<input>` and `<on-start>` typically work together as follows:

```mermaid
flowchart LR
    A["HTTP: planId=7"] --> B["input: Long planId"]
    B --> C["on-start: check permissions"]
    C --> D["flowScope.selectedPlan"]
    C --> E["flowScope.registrationContext"]
    D --> F["View: enter profile"]
    E --> F
    F --> G["Event next + form data"]
    G --> H["Binding / validation"]
    H --> I["View: confirm"]
```

**Launch input** is information passed from the outside to start the flow, such as `planId`. **Form binding** maps data submitted by the user during an active execution onto the `view-state` model. `_eventId_next` or an equivalent event mechanism tells Web Flow which transition to take; it is not a new input to declare with `<input>`.

Example JSP using the execution URL provided by Web Flow:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label>
        Full name
        <input name="fullName" value="${registrationForm.fullName}" />
    </label>
    <button type="submit" name="_eventId_next" value="1">
        Continue
    </button>
</form>
```

`RegistrationForm` is an application Java bean with a `fullName` property. When the user submits, Web Flow handles the event and performs binding/validation per the view-state configuration. In applications integrated with Spring Security, the POST must also include a valid CSRF token. Form fields do not re-trigger `<on-start>` every time the user clicks `Continue`.

To test this, set a breakpoint in `requireAccessiblePlan`: hitting the launch URL invokes the method; submitting events from an active form normally does not call it again. If the breakpoint fires on every submit, check whether the form action mistakenly points back to the launch URL or whether the system is continuously creating new executions.

## 7. Initialization in Subflows

Spring Web Flow allows splitting a large process into subflows: main registration can invoke flows for address verification, additional authentication, or payment plan selection.

```xml
<!-- Placed inside the parent registration flow -->
<subflow-state id="verifyContact" subflow="contactVerification">
    <input name="userId" value="registrationForm.userId" />
    <transition on="verified" to="review" />
</subflow-state>
```

In the child `contactVerification` flow:

```xml
<input name="userId" type="java.lang.Long" required="true" />

<on-start>
    <evaluate expression="contactService.loadVerifiedChannels(userId)"
              result="flowScope.availableChannels" />
</on-start>
```

When the parent flow enters `subflow-state`, it passes the declared inputs to the child flow. The child flow starts a session and runs its own `<on-start>`. When the subflow finishes, the parent flow receives the outcome to select a transition. If the parent flow later re-enters that `subflow-state` and creates a new subflow session, the child flow's initialization may execute again.

Parent and child `flowScope` instances are managed per flow session; **do not assume the child's `flowScope.availableChannels` automatically appears in the parent's `flowScope`**. To return data outward, declare subflow outputs and mappings upon exiting the subflow. Only data that genuinely must be shared across flow sessions within the same conversation should consider `conversationScope`.

## 8. Validating Inputs, Permissions, and Initialization Errors

Flow initialization is an input data boundary, so keep three validation layers separate:

1. **Presence:** `required="true"` requires `planId` to be supplied.
2. **Type correctness:** declaring `type="java.lang.Long"` requires the value to be convertible to `Long`; `planId=abc` is invalid input.
3. **Business validity and authorization:** `planId=7` could still refer to a non-existent, locked, or unauthorized plan; `requireAccessiblePlan` must verify the current identity inside the service.

| Scenario | Risk | How to handle |
| --- | --- | --- |
| Missing required input | Not enough data to launch | Handle input error per Web Flow/MVC configuration |
| Wrong input type | Cannot map to declared type | Report invalid input; do not process using guessed IDs |
| Valid input but unauthorized | Business data leakage | Service checks permissions and denies according to policy |
| Data-reading service fails | Cannot complete `<on-start>` | Handle launch exception, log, and offer appropriate back/retry path |
| Old/expired execution key | Cannot resume previously created run | Guide user to start a new flow; do not treat resume as succeeded |
| Multiple tabs opened from launch URL | Multiple independent executions may exist | Each form posts to its own execution URL; data does not bleed across tabs |

**Do not assume errors inside `<on-start>` can always be handled by transitions on the first view-state.** When an initialization action fails, the flow may not have entered that state yet. The application needs exception handling and navigation at the appropriate Web Flow/Spring MVC layer; for expected business errors, you can also move the check into an action/decision-state with explicit transitions instead of throwing an exception.

For example, if the startup condition is simply `plan unavailable` and you want to display an explanation page inside the flow, you can extract the soft check into a service returning a result and route through a `decision-state`. Meanwhile, unauthorized access must be blocked in the service, even if the UI already hides the option.

### When Should Data Be Reloaded?

Because `<on-start>` only runs at the beginning, loaded data can become stale after several minutes. Especially at payment or booking steps, **re-verify pricing, inventory/permission status, and availability right before the decisive action**, inside a service with transaction control if needed. Do not treat the old `selectedPlan` object as the final source of truth.

## 9. Testing `<on-start>` Purposefully

Tests must prove that initialization runs **at the right time** and establishes **the right state**, not merely that the first page renders.

| Case | Setup / action | What to verify |
| --- | --- | --- |
| Valid launch | `planId=7`, service returns permitted plan | Enters `enterProfile`; `flowScope.selectedPlan` and model are prepared |
| Missing input | Launch without `planId` | Required error is handled per config; service is not called with an arbitrary ID |
| Wrong type | `planId=abc` | Input conversion error is detected |
| Non-existent plan | Service reports not found | Flow does not enter a state assuming initialization succeeded |
| Unauthorized | Another user requests `planId=7` | Service denies access; no plan details leak |
| Resume same execution | POST event `next` to execution URL | Transitions `enterProfile` → `review`; `on-start` does not re-run |
| Navigate back | Send `back` from `review` | Model preserves scoped data; `on-entry` of re-entered state may run |
| Second launch | Reopen launch URL in a new tab | Creates new flow session; performs fresh initialization |
| Re-enter subflow | Parent flow re-enters `verifyContact` | New subflow runs its own `on-start` for that entry |
| Unrecoverable state | Submit an expired execution key | Resume error handled without giving the impression of saved/confirmed data |

You can write a simple test using a **mock service with a call counter**: launch once and verify `requireAccessiblePlan` was called once; then send an event within the same execution and verify the counter does not increment; finally launch a new run and verify the counter increments. Combine checking `flowScope` and current state using Web Flow testing tools with Spring MVC integration tests when verifying URLs, execution keys, binding, and CSRF.

When debugging, log flow ID, state ID, and request/execution correlation IDs at appropriate log levels. Avoid logging passwords, tokens, identity documents, or full form models. If you are trying to diagnose `<on-start>` running repeatedly unexpectedly, inspect the form URL and the **launch/resume** routing before changing any action logic.

## 10. Exercise: Initializing a Booking Wizard

Create an `appointment` flow accepting `serviceId` and guiding the user through `selectTime`, `enterContact`, `confirm`:

1. Use `<input>` to declare `serviceId` of type `Long` and required.
2. Use `<var>` to create `AppointmentForm` holding contact details and selected time.
3. In `<on-start>`, call `appointmentService.requireBookableService(serviceId)` to verify permissions/validity, storing the result in `flowScope.service`.
4. Set an initial `flowScope.currentStep` and update it in `<on-entry>` of subsequent states.
5. Bind the form in the appropriate view-state and validate user input before advancing steps.
6. In the final confirmation action, re-check slot availability and perform the booking through a service with duplicate-record prevention.
7. Test going back, reloading the view, two independent tabs, missing input, service errors, and expired executions.

**Self-assessment questions:**

- Why is `<on-start>` suitable for loading the selected service plan, but unsuitable for charging payment?
- If the user navigates back to the first view from the second state, which hook can run again: `<on-start>` or `<on-entry>`?
- When the parent flow calls a subflow a second time, does the child flow re-initialize its own data?
- When the user sends a `POST` with a valid execution key, does the original `planId` need to be re-sent as a launch input?
- Why does a valid `Long` still require authorization checks in the service?

## Key Takeaways

`<on-start>` is the initialization hook for **a new flow session**. It runs after receiving the launch input context and before the journey enters the first state; it does not automatically repeat when Web Flow resumes the execution to process events. Combining `<input>`, `<var>`, `<evaluate>`, and `<set>` prepares models and context shared across multiple states. To build safe web journeys, choose the right scope, distinguish launch hooks from state hooks, enforce authorization in services, and re-validate critical data when the user confirms the final action.
