# Declaring Variables with `<var>` and Initialization Timing in Spring Web Flow

In **Spring Web Flow (SWF)**, a user can move through multiple screens, go back to edit information, and continue while still working on the same **business draft**. For that to work, the flow must create data at the right moment and retain it long enough. The `<var>` feature addresses the core of this need: **declaring a variable owned by a flow execution, automatically initializing it when the flow starts, and making it available to states inside the flow**.

This lesson belongs to the **Data and Scopes** chapter of `SPRING_WEB_FLOW`, where Spring Web Flow organizes a web journey using **states, events, transitions, and subflows**, combined with **form binding, validation, scope/session management, Spring MVC, testing, and error handling**. The focus here is the most commonly misunderstood question: *When is a variable newly created?* Answering it wrong can accidentally wipe entered data, repeat data loading, or leave different form steps operating on different drafts.

## 1. What Does `<var>` Declare?

Suppose a registration process asks users to enter **contact information**, **address**, and then **confirm**. All steps use one `RegistrationDraft` object. In the flow definition:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="contact"
                view="registration/contact"
                model="draft">
        <transition on="next" to="address"/>
    </view-state>

    <view-state id="address"
                view="registration/address"
                model="draft">
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="address"
                    bind="false" validate="false"/>
        <transition on="confirm" to="submit"/>
    </view-state>

    <end-state id="submit" view="registration/finished"/>
</flow>
```

The most important line is:

```xml
<var name="draft"
     class="com.example.registration.RegistrationDraft"/>
```

- `name="draft"` names the variable so expressions inside the flow can refer to it as `draft` or `flowScope.draft`.
- `class="...RegistrationDraft"` specifies the object type to instantiate for this variable. With default configuration and standard JavaBeans, the class must be instantiable via a no-arg constructor.
- The variable is placed in the **flow scope** of the current flow execution and is available across all states within that flow.
- `model="draft"` on `view-state` specifies the object bound when the browser submits the form. It is **not a directive to create a new `RegistrationDraft`**.

SWF manages the variable's lifecycle. When the flow starts, the framework instantiates the variable; when the flow transitions from `contact` to `address`, it references the existing data without needing another `new` call in a controller.

> **Distinction:** `<var>` declares a **flow execution variable**, not a `@Bean` in the Spring ApplicationContext. Do not assume Spring automatically injects dependencies into every object created via `<var>` as it does for container-managed beans.

## 2. Writing a JavaBean Suitable as a Flow Variable

An example minimal draft allowing Spring binding to populate data step by step:

```java
package com.example.registration;

import java.io.Serializable;
import java.util.UUID;

public class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    // Assign an observable ID to distinguish draft initializations.
    private final String draftId = UUID.randomUUID().toString();

    private String fullName;
    private String email;
    private String city;

    public RegistrationDraft() {
        // No-arg constructor so the variable creation mechanism can instantiate it.
    }

    public String getDraftId() {
        return draftId;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }
}
```

Several choices in this class are deliberate:

1. **No-arg constructor** lets the `class`-based instantiation mechanism follow standard JavaBean conventions. A class that only defines `RegistrationDraft(CustomerService service)` cannot be instantiated via basic `<var>` declaration.
2. **Public getters/setters** allow the Spring binder to access editable fields. `draftId` has a getter without a setter because users must not change the draft identifier themselves.
3. **`Serializable`** is an appropriate choice given flow execution snapshot or session persistence/restoration. Depending on the repository/session configuration, persistence may require objects in flow scope and their referenced fields to be serializable.
4. **Do not place services, repositories, or connection resources** inside the draft. The flow model should hold form data; business dependencies should be invoked from container-managed Spring services.

`draftId` here only illustrates lifecycle; a UUID inside the object **does not by itself provide** durability or form recovery after session expiration. In a real application, long-lived draft recovery requires separate persistence and access control.

## 3. When Exactly Is `<var>` Initialized?

Consider the sequence below:

```mermaid
sequenceDiagram
    participant U as User
    participant W as Spring Web Flow
    participant D as flowScope.draft

    U->>W: Start registration flow
    W->>D: Instantiate RegistrationDraft
    W-->>U: Render contact
    U->>W: next + contact data
    W->>D: Bind into existing draft
    W-->>U: Render address
    U->>W: back
    W-->>U: Re-render contact
    Note over W,D: Draft data kept for the same execution
    U->>W: next, continue editing
    W->>D: Use existing draft
    U->>W: Cancel or complete
    Note over W,D: Flow ends, scope lifecycle ends
```

The main rule: **`<var>` is initialized when a flow execution starts**, before any state body that needs the variable. Events like `next`, `back`, and `confirm` that move the execution from one state to another **do not re-run the constructor** of the flow variable.

| Event | Re-initializes `<var name="draft">`? | Explanation |
|---|---|---|
| Opening the flow for the first time | **Yes** | Starts a new execution and initializes flow variables |
| POST `next` from contact step | **No** | Flow updates the draft and transitions state |
| Clicking `back` from address step | **No** | Transitions state within the same execution |
| Re-rendering form on validation error | **No** | Still processing the same execution and existing data |
| Refreshing page of an active execution | **No by default** | Flow may re-render the state; refresh alone does not start a new flow |
| Starting a new registration flow | **Yes** | New execution gets its own draft |
| Starting a new subflow | **Yes, for that subflow's variables** | Subflow owns its own scope and variable initialization |
| Execution expired or no longer valid | **Cannot rely on old draft** | Requires a dedicated expiration/recovery handling mechanism |

Distinguish **the same logical variable** from **the same Java object instance in JVM memory**. When SWF saves and restores flow executions, a snapshot may be loaded or reconstructed from stored state. Therefore, what should be tested is that *the values in `flowScope.draft` are preserved accurately*, rather than asserting `System.identityHashCode(draft)` stays identical across every request and repository configuration.

### 3.1. Flow Execution vs. HTTP Request

A flow execution is a **multi-step journey**; a request is a single HTTP interaction. One execution can serve many requests. Calling `new RegistrationDraft()` on every POST would lose data from the previous step.

In plain Spring MVC, controllers sometimes have to manually look up an object in the session. With SWF, you let the framework manage flow scope and reference the model by its declared name. There is no need to manually store one shared `registrationDraft` key for **all** registration journeys in `HttpSession`, which also risks cross-tab collisions.

### 3.2. When Does the Variable's Lifecycle End?

Normally, a flow variable lives until the flow execution finishes. For a child flow, the child flow variable's scope ends when that subflow completes and control returns to the parent flow. If the flow is cancelled, expires, is replaced, or the repository evicts the execution, you cannot assume the variable still exists.

Recovery from snapshots also depends on **flow execution repository configuration, the number of retained executions/snapshots, session timeout, and state protection policies**. `<var>` does not replace a "save draft and resume from another device" feature.

## 4. Comparing `<var>`, `<on-start>`, `<on-entry>`, and `<on-render>`

These mechanisms all relate to **execution timing**, but perform different jobs.

| Mechanism | Primary execution timing | Used for |
|---|---|---|
| `<var name="draft" class="..."/>` | When the flow starts | Creating a model bound to the flow's lifecycle |
| `<on-start>` | When the flow starts | Preparing initial values, loading defaults, or validating flow inputs |
| `<on-entry>` on a state | Each time the execution enters that state | Preparing state-dependent data; checking conditions on step entry |
| `<on-render>` on a view-state | When the view is prepared for rendering | Loading display data; may re-run when the view is re-rendered |
| `<on-exit>` on a state | When the execution leaves the state | Cleanup or actions needed when leaving the state |
| `<action-state>` | When the execution enters the action-state | Running business logic and deciding transitions from the result |

Example illustrating the difference:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft"
         class="com.example.registration.RegistrationDraft"/>

    <on-start>
        <evaluate expression="registrationService.prefill(draft)"/>
    </on-start>

    <view-state id="contact"
                view="registration/contact"
                model="draft">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="next" to="address"/>
    </view-state>

    <view-state id="address"
                view="registration/address"
                model="draft">
        <binder>
            <binding property="city" required="true"/>
        </binder>

        <on-entry>
            <evaluate expression="locationService.availableCountries()"
                      result="viewScope.countries"/>
        </on-entry>

        <on-render>
            <evaluate expression="locationService.availableCities()"
                      result="viewScope.cities"/>
        </on-render>

        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="address"
                    bind="false" validate="false"/>
        <transition on="confirm" to="completed"
                    bind="false" validate="false"/>
    </view-state>

    <end-state id="completed"/>
</flow>
```

In this example:

- The framework creates `draft` before `<on-start>` actions that reference it run.
- `registrationService.prefill(draft)` can populate initial data **once when the flow starts** (the service is a separate Spring bean). When the user goes back to `contact`, the `<on-start>` action does not automatically re-run.
- `locationService.availableCountries()` runs **each time** the execution enters `address`; going back to `contact` and re-entering `address` can run it again. It should only prepare selection lists and must not clear `draft.city`.
- `locationService.availableCities()` is in `<on-render>`, so it can run every time the view renders, including re-renders caused by validation errors.
- `viewScope.countries` and `viewScope.cities` belong to the presentation data of the current view; `draft` remains in flow scope.

**Do not use `<on-entry>` to recreate the entire draft on every step entry.** For example, placing `<evaluate expression="registrationService.newDraft()" result="flowScope.draft"/>` in `contact` overwrites the object every time the user returns to that state. This is a common design mistake that wipes out data from earlier steps.

A helpful design question is: *Does this value need to be created **once per flow**, **on each state entry**, or **on each screen render**?* Choose the initialization point based on the answer, not based on convenience in XML.

## 5. Two Ways to Create a Model: `<var>` vs. Explicit Initialization

There are two common patterns. The choice depends on whether the object can be built via a simple constructor or must be assembled by a service.

### Approach A: `<var>` Instantiates, `<on-start>` Populates Initial Values

Suitable when the model is a simple JavaBean:

```xml
<var name="draft"
     class="com.example.registration.RegistrationDraft"/>

<on-start>
    <evaluate expression="registrationService.prefill(draft)"/>
</on-start>
```

The sequence follows the idea: **instantiate object → populate defaults → render first state**. The `prefill` service can read the authenticated identity or a validated input reference to prepare values; it should not blindly trust browser-supplied request parameters.

Advantage: the object is explicitly declared without remembering to assign `flowScope.draft` in every branch. Limitation: `class`-based instantiation fits JavaBeans created via no-arg convention.

### Approach B: `<on-start>` Calls a Factory/Service and Assigns to `flowScope`

Suitable when data must be constructed by a service, for example looking up configuration or applying initialization rules:

```xml
<on-start>
    <evaluate expression="registrationDraftFactory.create()"
              result="flowScope.draft"/>
</on-start>

<view-state id="contact"
            view="registration/contact"
            model="draft">
    <transition on="next" to="address"/>
</view-state>
```

In Approach B, **do not also declare `<var name="draft" .../>` for the same purpose**, because the factory already creates the object and stores it in `flowScope.draft`. When using a service, the service belongs to the Spring container; the returned draft is flow data. Whether created with Approach A or B, the variable serves a single flow execution and must be validated before use.

| Criterion | `<var>` + JavaBean instantiation | Factory in `<on-start>` |
|---|---|---|
| How object is created | Framework instantiates from `class` | Spring bean/service returns the object |
| Suitable cases | Simple forms, mutable JavaBeans | Drafts built from business data |
| Default values | Constructor, field initializers, or `prefill` | Determined by the factory |
| Scope after creation | Flow scope | `flowScope` when assigned there |
| Pitfall to avoid | Assuming the draft is an injected Spring bean | Forgetting to assign result or overwriting the draft repeatedly |

Never store a mutable form object as a **singleton Spring bean** shared across users. If you need data from a Spring bean, call a method that creates a fresh draft each time a flow starts and keep that draft in flow scope.

## 6. How Binding and Validation Use the Created Variable

`<var>` only creates and holds the object. It **does not automatically specify which fields the browser may update**. That belongs to binding and validation on each view-state.

For example, `contact` allows editing full name and email; `address` allows editing only city:

```xml
<view-state id="contact" view="registration/contact" model="draft">
    <binder>
        <binding property="fullName" required="true"/>
        <binding property="email" required="true"/>
    </binder>
    <transition on="next" to="address"/>
    <transition on="cancel" to="cancelled"
                bind="false" validate="false"/>
</view-state>

<view-state id="address" view="registration/address" model="draft">
    <binder>
        <binding property="city" required="true"/>
    </binder>
    <transition on="back" to="contact"
                bind="false" validate="false"/>
    <transition on="next" to="review"/>
</view-state>
```

In this configuration:

- In `contact`, a valid request can update `draft.fullName` and `draft.email`.
- In `address`, the binder allows only `draft.city`. If a request also sends `email=...`, acceptance of that value must be restricted by the state's binding allowlist.
- `required="true"` on a binding cannot replace full validation for email format, valid characters, length, or business rules.
- `back` and `cancel` can disable binding/validation so users can navigate without completing the form.
- Validation failure normally re-renders the current view-state with error messages; **it does not create a new model** just because of input errors.

In Spring MVC views, the form must submit to the current **flow execution URL** and emit the right event, such as button names `_eventId_next` or `_eventId_back` depending on the view integration in use. When configured properly, SWF orchestrates the POST, binding, validation, and transition.

If step-by-step validation is needed, place rules in the validator/model recognized by SWF for that state and check errors before transitioning. At the final confirmation step, the business service must still **re-validate all data and authorization**, because having passed through the views does not guarantee the data remains valid for persistence.

## 7. Relationship Between `<var>` and Other Scopes

Naming a variable properly is not enough; you must choose a scope matching the data's lifetime.

| Scope | Typical lifetime | Example data |
|---|---|---|
| `requestScope` | Within the current request | Temporary request processing results |
| `flashScope` | Short-lived across the next transition/render | Result messages |
| `viewScope` | While a view-state remains active | Selection lists, UI display data |
| `flowScope` | Within the flow execution owning the variable | `RegistrationDraft`, multi-step progress |
| `conversationScope` | Within the conversation containing the flow and related subflows | Data genuinely shared across multiple flows in a conversation |

`<var name="draft" class="..."/>` declares a **flow variable**. Once created, `draft` and `flowScope.draft` resolve to that data according to the flow's expression resolution rules. To keep XML clear for readers, you can use `flowScope.draft` in scope-manipulating expressions and `model="draft"` in view-states.

Not every variable belongs in `<var>`. For example, a list of provinces/cities used solely on the address screen can live in `viewScope`, while a temporary calculation result can live in `requestScope`. Use `conversationScope` only when linked flows genuinely need to share data; broader scopes increase cleanup and security complexity.

### Parent Flow Scope vs. Subflow Scope

A **subflow** has its own flow lifecycle. Suppose the registration flow invokes an address-verification subflow:

```mermaid
flowchart TB
    A[Parent flow: registration] --> B[contact]
    B --> C[address]
    C --> D[Subflow: verify-address]
    D --> E[Initialize subflow variables]
    E --> F[Verify address]
    F --> G[Return result to parent flow]
    G --> H[review]
```

`<var>` variables declared by the **subflow** are initialized only when the subflow starts. They are not pre-created when the parent flow starts. If the user goes back and launches a **new subflow invocation**, the new subflow's variables are initialized fresh as well.

The parent flow's `flowScope` and the subflow's `flowScope` are separate scopes. To let a subflow operate on parent data, design explicit **input/output mappings** or a clear data contract. Do not expect the parent's `flowScope.draft` to appear automatically with the same meaning inside every subflow. When passing mutable objects across flows, clarify reference sharing, copying, and return updates to avoid unintended side effects.

## 8. Common Initialization Mistakes

### Mistake 1: Recreating the Variable in a Frequently Revisited State

```xml
<!-- Unsuitable if users can return to contact to edit -->
<view-state id="contact" view="registration/contact" model="draft">
    <on-entry>
        <evaluate expression="registrationDraftFactory.create()"
                  result="flowScope.draft"/>
    </on-entry>
    <transition on="next" to="address"/>
</view-state>
```

Every time the user returns from `address` to `contact`, `<on-entry>` creates a new draft; previously entered email and address can vanish. Solution: create it **once** via `<var>` or `<on-start>`, updating only the needed fields on each step.

### Mistake 2: Assuming `<var>` Re-runs on Every Request

If the constructor logs `"New RegistrationDraft"`, the number of log lines **is not** the number of times the user clicked Next. With execution restoration mechanisms, deserialization steps may also occur. Observe flow behavior through the draft's logical ID and model state rather than inferring from HTTP request counts or Java object identity.

### Mistake 3: Using `<var>` to Instantiate a Spring Service

```xml
<!-- Not an appropriate way to create a shared dependency -->
<var name="registrationService"
     class="com.example.registration.RegistrationService"/>
```

`registrationService` is a Spring-managed business dependency that typically needs repositories, transactions, and other beans. Declare it in the ApplicationContext and invoke it via expressions from the flow. `<var>` is meant for **per-flow data**, such as `RegistrationDraft`.

### Mistake 4: Mixing the In-Progress Model with the Persisted Entity

An entity containing `id`, `ownerId`, and `approvalStatus` should not be exposed directly to form binding. Use a draft containing editable fields and a binder allowlist, then pass it to the service to check authorization, validate values, and map onto the entity. Server-side over-posting protection is still needed even when using `<var>`.

### Mistake 5: Storing Large Resources or Non-Serializable Dependencies

Flow scope may live in the session or an execution repository. Keeping database connections, file handles, huge object graphs, or full uploaded documents easily causes high memory usage, snapshot errors, and recovery failures. Store only necessary data or a reference ID to resources managed by another layer.

### Mistake 6: Confusing Restarting a Flow with Navigating Back to a State

Clicking `back` within the same execution preserves the draft. However, visiting the URL that **starts a new flow** can create a new execution and a new draft; that is different from firing the `back` event on an existing execution. The UI should distinguish "Back" from "New Registration" and handle stale flow execution keys cleanly.

### Mistake 7: Assuming a Flow Draft Is Automatically Persisted Long-Term

Flow variables work well for steps occurring within an active session. If business requirements allow users to close the browser and log back in the next day to continue, you need a **durable draft persistence** mechanism with identifiers, access control, expiration, and synchronization rules. `<var>` manages data only for the duration of a flow execution.

## 9. Observing Initialization Timing Using `draftId`

Using the `RegistrationDraft` class from Section 2, display the model's `draftId` (in development/testing environments only) on the `contact`, `address`, and `review` screens. Then perform these checks:

| Test | Expected result |
|---|---|
| Start flow A and inspect `draftId` | Receives an ID A |
| Enter email, click Next, reach `address` | ID remains A; entered email is preserved |
| Click Back to `contact` | ID remains A; form fields are not reset |
| Submit invalid email to trigger validation error | Remains in `contact`, ID A and current data remain |
| Open a new independent flow B | Receives an ID B different from A |
| Complete or cancel flow A, then access the old execution | App handles the invalid/expired execution cleanly |

This is a **data behavior check**, not a guarantee of the exact same Java object in memory across all requests. With snapshot-based repositories, what must be proven is that **the `draftId` value and draft fields are restored accurately**.

An automated flow test suite (using the SWF test classes matching your project version) can simulate:

1. **Start:** flow starts at `contact` with non-null `draft` and non-empty `draftId`.
2. **Next:** send `next` with valid name and email, then inspect `flowScope.draft` to verify data persists upon reaching `address`.
3. **Back:** send `back`, verify state returns to `contact` and the draft retains entered values.
4. **Validation:** invalid data prevents state transition and does not create a new draft.
5. **Independent executions:** start two new executions, verify distinct `draftId`s and no cross-overwriting.
6. **Subflow:** when a subflow starts, subflow variables initialize under its own lifecycle and output mapping returns results to the parent flow.

Combine flow unit tests with Spring MVC integration tests to confirm URLs, event parameters, form binding, session behavior, and expiration policies truly align with the application.

## 10. Hands-On Exercise

Build a three-step consultation booking flow:

- **Step 1 – Contact:** Full name, email.
- **Step 2 – Schedule:** Preferred date/time, service type.
- **Step 3 – Confirm:** Display all entered details; allow returning to edit.

Technical requirements:

1. Create a `BookingDraft` JavaBean with a no-arg constructor, getters/setters, and a `draftId` generated when the object is created.
2. Declare `<var name="bookingDraft" class="...BookingDraft"/>` at flow level; have all view-states use the same model or read the same flow variable.
3. Populate defaults from a service in `<on-start>` **once**.
4. Use a per-step binder allowlist. The `back` event must not bind/validate incomplete step fields.
5. Place the list of selectable services in a presentation-appropriate scope without overwriting `bookingDraft` on each view render.
6. Test that `draftId` stays unchanged across steps, going back retains data, validation errors do not reset the draft, and a new flow creates a new draft.
7. Call the persistence service only upon final confirmation; the service re-validates authorization and business rules while preventing duplicate submissions.

### Self-Check Questions

**1. Why shouldn't `new BookingDraft()` be placed in `<on-entry>` of the first step?** Because the user can return to that step; each re-entry would create a new object and lose data from subsequent steps.

**2. If a list of cities needs to refresh on every display, where should it be placed?** Fetch the list in `<on-render>` and store the display data in view scope; do not recreate the draft.

**3. Does `<var>` automatically enable form recovery after session expiration?** No. It manages variables within a flow execution; long-term recovery requires a dedicated persistence design.

**4. When a parent flow invokes a subflow, when are the subflow's variables created?** When an execution of that subflow starts, following the subflow's lifecycle.

**5. If a factory needs a repository to build an initial draft, which approach should be chosen?** Let Spring manage the factory/service and use `<on-start>` to call the creation method and assign the result to `flowScope`; or instantiate a JavaBean with `<var>` and call the service to prefill initial values.

## 11. Takeaways for Flow Design

- `<var>` is the natural choice for a **multi-step form model** that must persist across a flow execution.
- Variables initialize **when the flow starts**, not on every request or every view-state transition.
- `<on-start>` is for one-time preparation; `<on-entry>` and `<on-render>` can run multiple times within the same execution.
- `flowScope` holds the draft, `viewScope` holds per-screen display data; subflows have their own scopes.
- Spring MVC form binding updates **the existing object** under field allowlists and validation; the service is responsible for final business persistence.
- Survival across refresh, back, restart, session timeout, and snapshots must be tested against your actual repository configuration.

**Practical conclusion:** Tie model creation to **the business lifecycle of a journey**, not to how many HTTP requests the browser sends. With `<var>`, you get a clear initialization point; with `<on-start>`, states, and appropriate scopes, you control when data is prepared, updated, and retired.
