# XML Document Structure and Web Flow Schema

In the **First Flow** chapter, after defining the user journey with a state diagram, the next step is converting the diagram into a **flow definition** that Spring Web Flow can parse and execute. With XML configuration, each flow is described in a document with a `<flow>` root element, states, events, and transitions; **XML Schema (XSD)** governs which elements and attributes are allowed and how they nest.

This lesson focuses on reading, organizing, and writing **Spring Web Flow** XML files. Learners will create a minimal flow definition, understand namespaces and `xsi:schemaLocation`, properly place `view-state`, `action-state`, `decision-state`, `subflow-state`, and `end-state`, and distinguish XML structural errors from runtime navigation or business errors.

A complete flow also needs to coordinate with Spring MVC, binding, validation, scopes, session management, and error recovery mechanisms. XML serves as the central navigation specification, while views, actions, and services implement the concrete work.

## 1. Where do flow definitions live in an application?

An application can have multiple flows, such as workshop registration, appointment rescheduling, and refund requests. Each flow has a **flow ID** and its own definition. When an HTTP request is mapped to a flow ID, `FlowExecutor` starts or resumes an execution of that flow.

A common layout in a Spring MVC application with JSP:

```text
src/main/webapp/
├── WEB-INF/
│   ├── flows/
│   │   └── registration/
│   │       └── registration-flow.xml
│   └── views/
│       └── registration/
│           ├── details.jsp
│           ├── review.jsp
│           ├── retry.jsp
│           ├── completed.jsp
│           └── cancelled.jsp
```

The paths and filenames above are an **organizational convention** for this example, not a strict XSD requirement. An application can register flow definitions from other locations via `FlowDefinitionRegistry`. The XML file defines states and transitions; JSP provides the UI; Java beans implement actions and business logic.

Do not confuse:

- **Flow definition**: the reusable blueprint, e.g. `registration-flow.xml`.
- **Flow execution**: a single user run through the blueprint, with its own context and execution key.
- **Flow ID**: the logical name used to look up the definition, e.g. `registration`.
- **State ID**: the unique identifier of a state inside a flow, e.g. `review`.
- **View name**: the UI name resolved by the view resolver, e.g. `registration/review`.

One flow can be executed many times, and multiple users can be in different states of the same XML definition.

## 2. Minimal XML skeleton and the role of the schema

A Spring Web Flow XML document can begin like this:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterDetails">

    <view-state id="enterDetails" view="registration/details">
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="cancelled" view="registration/cancelled"/>
</flow>
```

Explanation of each part:

| Element / Attribute | Meaning |
| --- | --- |
| `<?xml version="1.0" encoding="UTF-8"?>` | Declares the XML version and character encoding. |
| `<flow> ... </flow>` | Root element containing one flow definition. |
| `xmlns="http://www.springframework.org/schema/webflow"` | Default namespace: unprefixed elements like `view-state` belong to Spring Web Flow's vocabulary. |
| `xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"` | Declares the standard prefix for XML Schema attributes. |
| `xsi:schemaLocation="namespace-uri schema-url"` | Associates the Spring Web Flow namespace with its XSD location. |
| `start-state="enterDetails"` | Explicitly specifies the initial state. Can be omitted if relying on the flow's default start-state rule. |
| `id="enterDetails"` | State name that must be referenced consistently within the same flow. |
| `on="cancel"` and `to="cancelled"` | On the `cancel` event, transition to the `cancelled` state. |

Pairs in `xsi:schemaLocation` are written in the order **namespace URI followed by XSD URL**, separated by whitespace. This attribute may hold multiple pairs if the document uses multiple namespaces. The string `http://www.springframework.org/schema/webflow` is a **namespace identifier**; it does not mean every request must fetch that URL.

In an application with compatible Spring libraries installed, the XML resolver/catalog typically resolves the schema to resources packaged inside the JAR. Therefore, do not assume that being able to open the XSD URL on the Internet guarantees the application can load the flow, or vice versa. What matters is that library version, namespace, and schema are compatible.

**Two distinct validation layers:** the XML parser checks brackets, tag matching, and character escaping; XSD checks document structure and attributes. The Spring Web Flow engine then validates and processes semantic concerns such as bean expressions, target states, events, binding, validation, and business conditions. Passing XSD validation does not guarantee the flow works properly.

## 3. A three-step flow: enter, review, confirm

Consider a **workshop registration** journey: the user enters full name and email, reviews, and confirms. The definition below illustrates the core XML structure, including cancellation and error recovery.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterDetails">

    <!-- JavaBean holding draft data for one flow execution -->
    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <!-- Step 1: form binding and input validation -->
    <view-state id="enterDetails"
                view="registration/details"
                model="registration">
        <binder>
            <binding property="fullName"/>
            <binding property="email"/>
        </binder>

        <transition on="next"
                    to="review"
                    bind="true"
                    validate="true"/>

        <transition on="cancel"
                    to="cancelled"
                    bind="false"
                    validate="false"/>
    </view-state>

    <!-- Step 2: review only, no persistence yet -->
    <view-state id="review" view="registration/review">
        <transition on="edit" to="enterDetails"/>
        <transition on="confirm" to="persist"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <!-- Step 3: execute the persistence action -->
    <action-state id="persist">
        <evaluate expression="registrationAction.submit(registration)"/>
        <transition on="success" to="completed"/>
        <transition on="recoverableError" to="retryView"/>
    </action-state>

    <!-- Temporary error with recovery path -->
    <view-state id="retryView" view="registration/retry">
        <transition on="retry" to="persist"/>
        <transition on="edit" to="enterDetails"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <!-- Flow termination outcomes -->
    <end-state id="completed" view="registration/completed"/>
    <end-state id="cancelled" view="registration/cancelled"/>
</flow>
```

Here, `RegistrationDraft` is an application JavaBean; `registrationAction` is a Spring bean with a `submit(...)` method returning a result that the flow interprets as `success` or `recoverableError`. These classes and views are named for illustration and are **not built-in Spring Web Flow classes**.

Corresponding navigation diagram:

```mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> review: next [bind/validate OK]
    enterDetails --> cancelled: cancel
    review --> enterDetails: edit
    review --> persist: confirm
    review --> cancelled: cancel
    persist --> completed: success
    persist --> retryView: recoverableError
    retryView --> persist: retry
    retryView --> enterDetails: edit
    retryView --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

Several XML characteristics to recognize immediately:

1. `<var>` declares a draft object whose lifecycle matches the flow; it does not represent a database table or a controller.
2. `<view-state model="registration">` specifies the model bound when handling form submissions on the input state.
3. `<binder>` lists the fields the client is allowed to submit into the model; it avoids granting arbitrary write access to every property of the bean.
4. `<transition on="next">` only moves to `review` when configured binding/validation completes cleanly. On form errors, the current view is retained to display errors.
5. `<transition on="cancel" bind="false" validate="false">` allows cancelling even when the entered data is invalid.
6. `<action-state>` runs system logic that can return an event and select the next branch; the `review` view never triggers a save.
7. `<end-state>` closes the execution with a specific outcome. Sending an event to an already finished execution must be handled according to the application's expiration/invalidation policy.

XML defines the **path**, whereas duplicate-write prevention when users retry must be implemented in the service/database using a request key/idempotency. The state engine does not replace transactions.

## 4. Structure tree and element nesting rules

When reading a large flow, view the document as an **element tree** rather than a list of URLs:

```text
flow
├── var / input (data and input declarations, as needed)
├── on-start (startup action, if any)
├── view-state
│   ├── binder (properties to bind)
│   ├── on-entry / on-render / on-exit (as needed)
│   └── transition (user events)
├── action-state
│   ├── evaluate (expression run on entering state)
│   └── transition (action outcome events)
├── decision-state
│   └── if (then/else condition)
├── subflow-state
│   ├── input (data passed to child flow)
│   └── transition (outcomes from child flow)
└── end-state
    └── output (return values when flow ends, if needed)
```

This is a **conceptual map**, not a complete XSD element-ordering specification. For each element, follow the allowed child positions and order dictated by the schema of your version. For instance, `<transition>` is meaningful inside a state or behavior point that supports transitions; placing transitions arbitrarily anywhere in the file will not produce valid events.

Not every flow needs every type of state. Simple flows have only `view-state` and `end-state`; multi-step flows may add `action-state`, `decision-state`, or `subflow-state`.

## 5. State types and core attributes

| State type | When to use | Common elements / attributes |
| --- | --- | --- |
| `view-state` | Render a screen and wait for user events | `id`, `view`, `model`, `binder`, `transition` |
| `action-state` | Execute a service/action and branch by outcome | `id`, `evaluate` or corresponding action, `transition` |
| `decision-state` | Branch on a condition without user input | `id`, `if test="..." then="..." else="..."` |
| `subflow-state` | Call a child flow and wait for its result | `id`, `subflow`, `input`, `transition` |
| `end-state` | End the execution or return outputs to parent flow | `id`, optional `view`, `output` |

### View-state: states with a UI

```xml
<view-state id="editProfile"
            view="account/edit"
            model="profile">
    <binder>
        <binding property="displayName"/>
        <binding property="phoneNumber"/>
    </binder>
    <transition on="save" to="review"
                bind="true" validate="true"/>
    <transition on="cancel" to="cancelled"
                bind="false" validate="false"/>
</view-state>
```

`id` is the state name; `view` is the logical template name to render; `model` is the object name for binding. In many projects, view names are resolved via Spring MVC's `ViewResolver`. The name `account/edit` does not imply creating a matching HTTP URL.

To keep events and states consistent, forms should POST to the flow execution URL provided by Web Flow, e.g., using button names `_eventId_save` or parameter `_eventId=save` per Web Flow conventions. **Never send a GET request with side effects to trigger saving a record.**

### Action-state: command outcomes become events

```xml
<action-state id="submitApplication">
    <evaluate expression="applicationAction.submit(application)"/>
    <transition on="success" to="completed"/>
    <transition on="validationRejected" to="editApplication"/>
    <transition on="temporaryFailure" to="retryView"/>
</action-state>
```

The action method needs to produce a result compatible with Web Flow's event mechanism, such as returning an `org.springframework.webflow.execution.Event` with ID `success`. Do not assume any thrown exception automatically turns into a `temporaryFailure` event. The action/service must catch and properly classify recoverable errors; unhandled exceptions follow the application's error-handling mechanism.

### Decision-state: checking conditions to branch

```xml
<decision-state id="checkEligibility">
    <if test="eligibilityService.isAllowed(application)"
        then="submitApplication"
        else="notEligible"/>
</decision-state>
```

This is a conditional branch, not a step where the user clicks a button. The `test` expression is evaluated in the flow context and must yield a meaningful boolean result. If the condition inspects volatile data (inventory, seat counts, permissions), the write service must still re-validate at the transaction boundary.

### End-state: intentional termination

```xml
<end-state id="completed" view="application/completed"/>
<end-state id="cancelled" view="application/cancelled"/>
```

Two end states can render two different pages or return two different outcomes to a parent flow. Do not reuse `completed` for both success and cancellation: it makes it hard for callers to distinguish outcomes.

## 6. Events and transitions in XML

A typical transition has two core attributes:

```xml
<transition on="confirm" to="persist"/>
```

- `on`: the event name to match in the current state.
- `to`: the target state ID within the same flow.

Understand the difference between **user-submitted events** and **action-returned events**. For example, `_eventId_confirm` may come from a submit button in `review`, whereas `success` comes from `registrationAction.submit(...)` after business processing. Never let a form directly send `success` in place of an actual service result.

Some transitions carry behavior before changing state. For example, in a view-state with a model:

```xml
<transition on="next"
            to="review"
            bind="true"
            validate="true"/>

<transition on="cancel"
            to="cancelled"
            bind="false"
            validate="false"/>
```

Do not mechanically apply `bind` and `validate` attributes to every state type. They specifically pertain to form/view processing; in an action-state, what matters are the returned event and transition branches.

If `on="confirm"` is defined only on `review`, sending a `confirm` event while in `enterDetails` is not a valid way to skip the data-entry step. The flow engine evaluates events against the **current state**, protecting navigation consistency. Even so, business logic must still verify authorization and data constraints independently; never treat the presence of a transition as an access control check.

## 7. Data declarations, scopes, and flow input/output

A flow typically needs data that lives across multiple screens. XML can declare a flow bean with `<var>`:

```xml
<var name="registration"
     class="com.example.registration.RegistrationDraft"/>
```

This object is normally managed in the execution's `flowScope`. From the flow and views, it can be referenced by the name `registration` or explicitly via `flowScope.registration` depending on the expression context.

Commonly used scopes:

| Scope | Lifetime | Best suited for |
| --- | --- | --- |
| `requestScope` | Single flow-handling request | Short-lived intermediate values |
| `flashScope` | Short-lived data across redirect/render | Newly produced status messages |
| `viewScope` | Within one specific view-state | Display state for the same screen |
| `flowScope` | Throughout one flow execution | Draft kept across enter/review/back |
| `conversationScope` | Conversation context spanning related flows | Shared data when explicitly designed |

**Flow scope is not session scope.** Storing a draft in a shared session attribute with a fixed name lets two tabs running the same flow overwrite each other. Flow execution isolates drafts per run; when data must outlive an execution, the service should persist the draft to a database and return a reference key.

### Data entering a flow

A flow can accept inputs when invoked directly or from a parent flow:

```xml
<input name="campaignId" required="false"/>
```

Input mapping and where the data lands must be verified against the flow configuration. Do not trust a `campaignId` sent in a request to bypass verification, and do not assume `required="true"` acts as an authorization check.

### Data returned when a flow ends

When a flow acts as a subflow, an end-state can return outputs to the parent flow:

```xml
<end-state id="selected">
    <output name="selectedSlotId" value="flowScope.selectedSlotId"/>
</end-state>
```

Output names represent a data contract; the caller needs to know which values to expect. Avoid passing large objects or sensitive data directly when an ID suffices.

## 8. Lifecycle: running actions at the right time

Beyond transitions, Web Flow provides lifecycle hooks for key points in time. They help separate initialization/data preparation from navigation events.

### When the flow starts: `on-start`

```xml
<on-start>
    <evaluate expression="registrationInitializer.prepare(registration)"/>
</on-start>
```

This hook can initialize default values or load display options. Never place final transaction writes inside `on-start` if the intent is merely opening a screen: the user might start the flow and then cancel.

### When entering a state: `on-entry`

```xml
<view-state id="review" view="registration/review">
    <on-entry>
        <evaluate expression="feeService.estimate(registration)"
                  result="flowScope.estimatedFee"/>
    </on-entry>

    <transition on="edit" to="enterDetails"/>
    <transition on="confirm" to="persist"/>
</view-state>
```

`on-entry` can run every time the flow enters `review`. Because the user may go back and re-enter, actions here should be safe to call repeatedly; for instance, estimating a fee is a read/calculation operation, while confirming payment must have its own dedicated state and service.

### On render or exit

`on-render` prepares display data for a view-state when rendering; `on-exit` supports cleanup or wrapping up state responsibilities when leaving a state. Choose hooks based on **actual timing** and repeatability, avoiding non-idempotent side effects inside render hooks. Not every hook applies to every state or may be placed arbitrarily; consult your project's XSD.

## 9. Subflow-state and the contract between two flows

When a portion of a journey has independent meaning and is reusable, declare a `subflow-state` to invoke another flow definition. For example, the registration flow calls an email verification flow before the review step:

```xml
<subflow-state id="verifyEmail" subflow="emailVerification">
    <input name="email" value="registration.email"/>
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="enterDetails"/>
</subflow-state>
```

The child flow `emailVerification` must be registered in the registry and designed to accept the `email` input, then end with the matching outcomes. This is an **illustrative XML snippet**: inserting it into the main flow requires adding the state and updating the preceding transition so the journey routes through `verifyEmail`.

A solid contract specifies:

- **Input:** what the parent passes into the child flow, whether it is required, and how it is validated.
- **Outcomes:** which end outcomes the child flow produces, e.g. `verified`, `cancelled`, `expired`.
- **Output:** whether the child flow returns data, and how the parent reads and handles it.
- **Scope:** which data belongs to the child flow versus the parent flow or conversation.

Do not assume all parent `flowScope` variables automatically become public data for the child. Explicit input/output passing keeps flows decoupled and reduces reliance on shared session state.

## 10. What can the schema validate—and what can't it?

XSD is very useful, but it is not a full-journey test suite. Concerns break down by layer:

| Layer | Issue type | Example |
| --- | --- | --- |
| XML well-formedness | Invalid XML syntax | Missing `</view-state>`, unescaped `&` |
| XML Schema (XSD) | Invalid element/attribute/placement per schema | Typing `<viewstate>` instead of `<view-state>` |
| Flow definition and expressions | Invalid ID, flow, bean, or expression reference | `to="revieww"`, unregistered bean `registrationAction` |
| Binding/validation | Form data fails to bind or fails validation | Malformed email; property name mismatch on bean |
| Business logic and transactions | Runtime conditions, concurrency, retries | Out of seats, duplicate save after timeout |
| Security and sessions | Permissions, CSRF, expired executions | Submitting an old event after flow closure |

For example, a schema validator may accept `to="missingState"` because it is a valid string type. That does not prove the `missingState` state exists. Likewise, an XML-valid expression `registrationAction.submit(registration)` does not guarantee Spring has registered the bean or that the method returns the expected event.

An `&` inside an XML attribute must be written `&amp;`; less-than characters must be escaped appropriately inside text or attributes. For complex expressions, ensure both **XML escaping** and **expression syntax** are valid.

## 11. Registering flow definitions with Spring MVC

An XML definition does not automatically become an endpoint unless the application registers the flow and wires request handling. Typical components include:

| Component | Responsibility |
| --- | --- |
| `FlowDefinitionRegistry` | Manages the set of registered flow definitions |
| `FlowExecutor` | Launches, resumes, and terminates executions |
| `FlowHandlerMapping` | Maps URLs/requests to flows in the registry |
| `FlowHandlerAdapter` | Bridges Spring MVC requests to `FlowExecutor` |
| `ViewResolver` | Resolves view names to matching templates/JSPs |

A common Java config skeleton in a project with Spring Web Flow installed and integrated:

```java
@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
            .addFlowLocation(
                "/WEB-INF/flows/registration/registration-flow.xml",
                "registration"
            )
            .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping() {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry());
        mapping.setOrder(-1);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter() {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor());
        return adapter;
    }
}
```

This is an **illustrative skeleton**, omitting imports, security, view resolver setup, and business beans. Configuration APIs, packages, and compatibility with Spring MVC/Jakarta Servlet depend on your actual Spring Web Flow version. Do not treat this snippet alone as a guarantee that every Spring Boot version runs it verbatim.

Once registered under ID `registration`, the application exposes a starting path matching the configured mapping. Subsequent steps send events to the **flow execution URL** supplied by the engine, without writing new controller methods for each state.

## 12. How to find and fix common XML mistakes

### Mistake 1: Wrong namespace or missing schema

Incorrect example:

```xml
<flow xmlns="http://example.com/my-own-namespace">
    <view-state id="edit" view="registration/details"/>
</flow>
```

The XML syntax may be completely valid, yet the Spring Web Flow parser will not recognize elements in the wrong namespace. Use the Spring Web Flow namespace and an `xsi:schemaLocation` pair matching your library.

### Mistake 2: Confusing state names with view names

```xml
<view-state id="review" view="registration/review"/>
<transition on="next" to="registration/review"/>
```

`to` must reference a **state ID**, not the template name `registration/review`. Inside the appropriate state, the target should be `review`. The snippet above also shows that a `<transition>` sitting outside a state needs to be checked against XSD rather than merely fixing the `to` string.

### Mistake 3: Mismatched event names

```xml
<transition on="confirm" to="persist"/>
```

If the form submits `_eventId_submit` while the state only has a `confirm` transition, the flow cannot accept it as a valid confirmation. Keep event names aligned between XML and view button names.

### Mistake 4: Confusing form validation with business checks

A form with a properly formatted email does not mean the user is authorized to register, seats remain, or the appointment is still active. XSD cannot verify any of that. Validation handles input shape; the service verifies permissions, transactions, and business rules at write time.

### Mistake 5: Performing writes inside display hooks

`on-render` or `on-entry` on the review screen can run multiple times. If the hook calls a creation command, refreshing or going back will cause unintended side effects. Place writes inside an action-state triggered by a confirmation event, and guard against duplicate calls in the service.

### Mistake 6: Keeping the whole journey in shared session

If a controller manually calls `session.setAttribute("draft", ...)` with a fixed key, two tabs can mix up drafts. In flow XML, declare appropriate `<var>`/`flowScope` variables; only elevate data that genuinely needs sharing to broader scopes.

### Mistake 7: Missing a valid recovery branch

If an action returns `recoverableError` while the XML only declares a `success` transition, the user has no clear path when a temporary error occurs. The event/transition table must cover every expected action outcome.

## 13. Testing XML definitions layer by layer

A testing strategy can be split into three layers:

**Layer 1 — Syntax and schema:** Does the XML parse cleanly, and are the namespace and elements valid? When the application loads the registry, is the definition registered under the expected ID?

**Layer 2 — State/event journey:** Does startup land on the right state, do events route to the right places, are invalid forms retained, does cancel skip validation, and does retry preserve the draft?

**Layer 3 — Real system:** Are beans/actions invoked the right number of times, do transactions and idempotency prevent duplicate writes, does security protect requests, and do expired flow executions terminate safely?

Concrete scenario table for the `registration` flow:

| Scenario | Trigger | Expectation |
| --- | --- | --- |
| Startup | Start flow `registration` | Current state is `enterDetails` |
| Valid input | Send `next` with valid fullName/email | Reaches `review` |
| Invalid input | Send `next` with invalid email | Stays in `enterDetails` and displays error |
| Cancel invalid form | Send `cancel` even with invalid email | Reaches `cancelled` without calling save action |
| Back to edit | `review` emits `edit` | Returns to `enterDetails`, draft preserved |
| Confirm success | `review` emits `confirm`, action returns `success` | Reaches `completed`, one request saved |
| Temporary save error | Action returns `recoverableError` | Reaches `retryView`, draft preserved |
| Retry | `retryView` emits `retry` | Action called again with the same business request key |
| Wrong-state event | Send `confirm` from `enterDetails` | Cannot bypass input validation step |
| Expired execution | Send request with old key | Handled per expiration policy, no extra save |

Pseudocode for a test path:

```text
startFlow("registration")
  -> assertCurrentState("enterDetails")

submitEvent("next", fullName="An", email="an@example.com")
  -> assertCurrentState("review")
  -> assertNoPersistAction()

submitEvent("edit")
  -> assertCurrentState("enterDetails")
  -> assertDraftPreserved()

submitEvent("next")
submitEvent("confirm")
  -> assertCurrentState("completed")
  -> assertPersistedExactlyOnce()
```

This is pseudocode expressing test goals, not a real test framework API. When implementing, you can use Spring Web Flow's flow testing utilities alongside mock services, then write separate integration tests for database constraints.

## 14. Exercise: reading and extending an XML flow

Starting from the workshop registration definition in Section 3:

1. Add a `seats` field to `RegistrationDraft` and the corresponding binding whitelist entry.
2. Add Bean Validation constraints for `fullName`, `email`, and `seats`; verify invalid data cannot reach `review`.
3. Create a `decision-state` `checkAvailability` before `persist` to display `soldOut` if there are not enough seats.
4. Define `edit` and `cancel` transitions from `soldOut` while preserving previously entered data.
5. Update the persistence service to re-check available seats inside the transaction, handle conflicts, and use an idempotency key for retries.
6. Redraw the Mermaid diagram to compare the actual states/transitions against the extended XML.
7. Write tests for: valid flow, invalid email, cancel with invalid input, back to edit, sold out, save conflict, temporary error, and duplicate submission.

When reviewing your work, self-check: **(a)** exactly one `<flow>` root with the right namespace/schema; **(b)** all state IDs and transition targets match; **(c)** form events and action events are kept distinct; **(d)** lifecycle hooks do not cause duplicate writes; **(e)** flow scope properly holds data across the entire journey; **(f)** every important error branch has a handling path; **(g)** transaction correctness and security are tested beyond XSD.

Understanding XML document structure and schemas lets you read a flow as a verifiable navigation map. From there, changing screens, adding states, or extracting subflows becomes updating a clear specification while binding, validation, scopes, Spring MVC, and error recovery remain controlled by their respective responsibilities.
