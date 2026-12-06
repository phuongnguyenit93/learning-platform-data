# What Is Spring Web Flow and the Multi-Step Navigation Problem

> **Chapter:** Web Flow Map  
> **Focus:** Understand why Spring Web Flow exists, how a web journey is modeled using states, events, and transitions, and when to apply it in a Spring MVC application.

## 1. When a Web Screen Is No Longer an Independent Request

A product lookup page usually has a simple lifecycle: the browser sends a request, the controller fetches data, and it returns a view or JSON. However, there are tasks where the user must go through **an ordered sequence of steps**, data entered in an earlier step affects later steps, and the system must also handle going back, canceling, invalid input, or session expiration.

For example, a service registration feature might include:

1. Entering personal information.
2. Entering contact information.
3. Reviewing the entered data.
4. Confirming the registration and receiving the result.

Real-world requirements do not stop at the **Next** button. A user may click **Back** to edit an email address, click **Cancel**, reload the confirmation page, open the same flow in two tabs, or let the session expire mid-way. The system also needs to avoid saving duplicate registration records if the user resubmits a request.

If you only stitch controllers together by URL, navigation logic tends to scatter:

~~~java
// Simplified example of navigation placed directly in a controller.
@PostMapping("/register/contact")
public String submitContact(
        @ModelAttribute RegistrationDraft draft,
        BindingResult errors) {
    if (errors.hasErrors()) {
        return "register/contact";
    }
    if (draft.getEmail() == null) {
        return "redirect:/register/contact";
    }
    return "redirect:/register/review";
}
~~~

The snippet above does not show which state a user is **allowed** to reach the contact page from, where the draft data is stored, how the back button works, or whether the review URL can be opened directly. Those checks often end up spread across multiple controllers or in the session, making the process hard to see as a whole and hard to test.

**Spring Web Flow (SWF)** solves this class of problems by turning a multi-step journey into an **explicitly declared flow**. A flow has states, events, and state transition rules; the framework manages a single flow execution across multiple HTTP requests.

## 2. What Is Spring Web Flow?

Spring Web Flow is a component in the Spring ecosystem designed for **stateful, multi-step web interactions**. It is typically used alongside Spring MVC: MVC still receives HTTP requests and renders views; Web Flow is responsible for determining which step the user is on, which events are accepted, and what the next step is.

A flow is a process description. A **flow definition** can be written in XML; a **flow execution** is a specific running instance of that definition for a user journey. Two users opening the registration process at the same time share the same flow definition but have two independent flow executions.

Key concepts:

| Concept | Meaning in a web journey | Example |
| --- | --- | --- |
| **Flow** | The entire process with a start point, steps, and end points | Service registration |
| **State** | Current state; specifies what to display or what action to perform | Enter contact info, review information |
| **Event** | An event that causes the flow to evaluate a step transition | next, back, confirm, cancel |
| **Transition** | Rule for moving from the current state to another state on a matching event | From contact to review on next |
| **Flow execution** | A specific running instance carrying the user's state and data | An ongoing registration open in one tab |
| **Scope** | Where data is stored with an appropriate lifecycle | flowScope holds the draft |
| **Subflow** | A child flow called by a parent flow to perform a reusable task | Identity verification |

Web Flow is closely related to a **finite-state machine**: the application has a defined set of states and only transitions along valid edges. What distinguishes it from a pure state machine is that it also coordinates view rendering, data binding, validation, state persistence across HTTP requests, and invoking business services.

## 3. Map of a Multi-Step Flow

Consider a registration process in which the user can edit information before confirming:

~~~mermaid
flowchart TD
    S((Start)) --> P["profile: Personal information"]
    P -->|next| C["contact: Contact information"]
    C -->|back| P
    C -->|next| R["review: Review details"]
    R -->|edit| P
    R -->|confirm| A["save: Save registration"]
    A -->|success| F((completed))
    A -->|error| R
    P -->|cancel| X((cancelled))
    C -->|cancel| X
    R -->|cancel| X
~~~

In the diagram, **profile**, **contact**, and **review** are user-interactive steps. **save** is a server-side business execution step. **completed** and **cancelled** are two distinct endpoints.

The diagram helps answer questions that logic scattered across controllers makes very difficult to see at once: whether the user can return from review to contact; whether cancel is a data-writing operation; where to return when saving fails; and whether completed still accepts the next event.

### 3.1. Four Common State Types

| State type | Role | Example |
| --- | --- | --- |
| **view-state** | Displays a view and pauses to wait for an event from the user | Profile form, review page |
| **action-state** | Executes server-side logic and chooses the next step based on the result | Calls a service to create the registration |
| **decision-state** | Branches based on an explicit condition | Whether the account is already verified |
| **end-state** | Terminates the flow execution | completed, cancelled |

There is also **subflow-state** for invoking a child flow. In practice, many journeys only need view-state, action-state, and end-state.

### 3.2. Events and Transitions Are Not Synonymous with URLs

A URL typically identifies **a flow** or a request-handling endpoint. An **event** expresses intent within the flow, such as next, back, or confirm. Two events submitted from the same page can lead to two different states; the same next event may be valid in one state but have no matching transition in another state.

Therefore, **changing URLs should not be treated as a mechanism to enforce step ordering**. The flow must validate allowed transitions, access permissions, and business preconditions on the server side. Hiding a confirm button in the UI is not enough to protect the confirmation operation.

## 4. XML Flow Definition Example

Here is an abridged example, sufficient to show how the parts connect. Assume the application has a `RegistrationDraft` class holding partially entered data and a `RegistrationService` responsible for initializing and saving registrations. View and service code are omitted to focus on navigation.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Each flow execution has its own draft. -->
    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <on-start>
        <evaluate expression="registrationService.initialize(registration)"/>
    </on-start>

    <view-state id="profile"
                view="register/profile"
                model="registration">
        <binder>
            <binding property="fullName" required="true"/>
        </binder>
        <transition on="next" to="contact"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="contact"
                view="register/contact"
                model="registration">
        <binder>
            <binding property="email" required="true"/>
            <binding property="phone"/>
        </binder>
        <transition on="back" to="profile" bind="false"/>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="register/review">
        <transition on="edit" to="profile" bind="false"/>
        <transition on="confirm" to="save" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="save">
        <evaluate expression="registrationService.save(registration)"/>
        <transition on="success" to="completed"/>
        <transition on="error" to="review"/>
    </action-state>

    <end-state id="completed" view="register/completed"/>
    <end-state id="cancelled" view="register/cancelled"/>
</flow>
~~~

**How to read the flow from top to bottom:**

1. The **var** element creates a `registration` draft for one flow execution; it belongs to flow scope.
2. The **on-start** block initializes data when the flow starts.
3. Each **view-state** declares a view, a model used for binding, and the permitted events.
4. **transition** describes an event and a target state. The **bind="false"** attribute can be used for back/cancel to avoid unnecessary form data processing.
5. **action-state** invokes a service. In the example, the service/adapter must produce a **success** or **error** event outcome matching the contract; an unhandled exception will not automatically turn into an error event.
6. **end-state** completes the flow and releases data scoped to the flow execution according to the session management configuration.

This XML snippet illustrates the **navigation structure**. To run as a real application, you need Java classes, view templates, a Web Flow configuration compatible with your Spring version, and validation and error-handling strategies. Do not copy the example and treat it as a complete application configuration.

### 4.1. Why Is a Separate action-state Needed for Saving?

On the review page, the confirm button expresses the **intent to save**. The save step is where the service actually executes the command. Separating them makes it possible to test navigation on success or failure and clearly observe which state performs the write operation.

Even so, **action-state does not by itself guarantee that the operation runs only once**. Users can resubmit HTTP requests, and a flow execution may be restored or retried. The service still needs to ensure safety under repeated calls, for example using a unique request identifier (idempotency key), database unique constraints, and sufficiently short transactions.

### 4.2. Decision-state for Automatic Branching

Not every step requires rendering a page. When you need to check a verification status before proceeding, you can use a decision-state:

~~~xml
<decision-state id="checkVerification">
    <if test="registrationService.isVerified(registration)"
        then="review"
        else="verifyAccount"/>
</decision-state>
~~~

Unlike events emitted by buttons, a decision-state evaluates a condition on the server side to decide the next path. Business conditions should live in easily testable services or policies, avoiding cramming complex expressions into XML.

## 5. How Does an HTTP Request Interact with a Flow?

A browser can start a flow with a request such as **GET /register**. After Web Flow finds the `register` definition and starts a flow execution, it transitions to the `profile` view-state to render the form.

A subsequent form submission might carry information like this:

~~~http
POST /register?execution=e1s1
Content-Type: application/x-www-form-urlencoded

_eventId=next&fullName=Nguyen+An
~~~

Here **execution=e1s1** is merely an illustrative key for the flow execution; the actual key is issued by the framework and may change after each step. **_eventId=next** reports the event the user chose. Some form patterns use a button name like **_eventId_next** instead of the `_eventId` parameter.

Typical cycle:

1. Spring MVC routes a matching request to Web Flow via a handler mapping and handler adapter.
2. The flow executor starts or restores a flow execution based on the request.
3. If the current state is a view-state, Web Flow performs binding of allowed fields and validation according to configuration when handling the event.
4. The flow determines the matching transition. If data is invalid, the user stays on the current view and sees validation messages.
5. If the transition succeeds, the flow moves to the target state; action/decision states may continue executing until another view-state or an end-state is reached.
6. When waiting for interaction is needed, the framework saves the execution state as configured and then renders or redirects to the view.

The key point is that each button click is still **an independent HTTP request**. Web Flow provides the mechanism to connect those requests into a continuous logical journey. It does not keep a Java thread, servlet request, or database transaction open for the entire time the user is filling out the form.

## 6. Architecture: Where Does Web Flow Sit in Spring MVC?

A Spring MVC application can simultaneously have regular controllers and flows dedicated to multi-step tasks.

~~~mermaid
flowchart LR
    B["Browser"] --> D["DispatcherServlet"]
    D --> M["FlowHandlerMapping"]
    M --> A["FlowHandlerAdapter"]
    A --> E["FlowExecutor"]
    E --> R["FlowDefinitionRegistry"]
    E --> V["View / ViewResolver"]
    E --> S["Business service"]
    S --> DB[("Database")]
~~~

Common components:

| Component | Responsibility |
| --- | --- |
| **FlowDefinitionRegistry** | Registers and looks up flow definitions, e.g., from XML files |
| **FlowExecutor** | Starts, resumes, and terminates flow executions |
| **FlowHandlerMapping** | Routes flow requests within Spring MVC |
| **FlowHandlerAdapter** | Connects Spring MVC to the executor to handle requests |
| **ViewResolver / template engine** | Renders views for view-states |
| **Service / repository** | Executes business logic, manages transactions, and accesses data |

**Spring MVC does not disappear when using Web Flow.** REST endpoints, simple CRUD pages, file uploads, or callbacks from external systems can still use regular controllers. Web Flow is well-suited for UI parts where **journey state** is the primary concern.

Configuring the registry, executor, MVC handlers, and view resolver depends on the library version alongside Spring Framework/Spring Boot. Before integrating, check compatibility between versions, especially for applications using the Jakarta Servlet namespace.

## 7. Binding and Validation in Multi-Step Forms

**Form binding** converts user-submitted values into model properties. **Validation** determines whether that data satisfies the conditions to proceed. The two steps are related but not synonymous.

In the XML example above, the `profile` view-state binds the `fullName` property; `contact` binds `email` and `phone`. The **binder/binding** list serves to restrict which fields are allowed to be populated onto the model at each step, reducing the risk of a user intentionally submitting unexpected properties.

A form can submit an event as follows (illustrative HTML structure; execution key and CSRF token syntax depend on the template engine):

~~~html
<form method="post" action="/register">
  <!-- Value must be provided by Web Flow for the current view. -->
  <input type="hidden" name="execution" value="e1s1">
  <label>
    Full name
    <input name="fullName" required>
  </label>
  <button type="submit" name="_eventId_next">Next</button>
  <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
~~~

This example intentionally uses a fixed key for readability; a real application must **render the current execution key**, use an action URL matching the flow, and include a CSRF token when CSRF protection is enabled.

### 7.1. Step-by-Step Validation

Not all fields need to be valid from the very first step. While filling out `profile`, the system should not require an email yet; during `review`, all important fields need to be checked consistently.

One design approach is:

- **Binding constraints:** restrict which properties are written from the request into the view-state's model.
- **Step-level constraints:** check fields required in the current state, such as `fullName` in `profile`, `email` in `contact`.
- **Overall business constraints:** before saving, the service validates the entire draft, execution permissions, and current database state.

Web Flow supports integrating Spring's validation mechanism; how validators are declared and rules for automatically invoking them depend on configuration/model and version. View-level validation does not replace server-side service checks when persisting data.

### 7.2. When Input Errors Occur

Suppose the user enters a malformed email and clicks next. The desired behavior is to **stay in the contact state**, preserve already entered valid data, display the error right on the email field, and not transition to review.

If an error arises in the service, for example the email was just registered in another session, the save step can return an appropriate business outcome and navigate back to the review or contact page with a specific message. You must distinguish **user-correctable errors** from **infrastructure errors** such as database unavailable; do not lump every exception into an error branch and treat it as a data error.

## 8. Scope: How Long Does Data Live During a Journey?

One of the benefits of Web Flow is describing relatively clearly which data needs to exist for how long. Commonly used scopes:

| Scope | Approximate lifecycle | Suitable usage |
| --- | --- | --- |
| **requestScope** | Within a single flow request processing cycle | Short-lived computation results |
| **flashScope** | Temporarily across the next view transition/render per flow mechanics | Feedback messages after an operation |
| **viewScope** | While a view-state is active | Data serving only the current screen |
| **flowScope** | Within a single flow execution | Registration draft, selections across steps |
| **conversationScope** | Across an entire conversation, including related flows/subflows | Shared context of a parent-child journey |

For the registration example, `registration` should belong to **flowScope** because the user needs to keep it while moving from profile to contact and then review. A suggestion list used only on the profile screen can belong to `viewScope`. You should not use the global HTTP session as the default dumping ground for all drafts, because multiple tabs or multiple journeys can overwrite each other's data.

### 8.1. A Flow Execution Is Not Permanent Data

Flow-scoped data is **working data**, usually held in memory or in the flow execution storage mechanism configured by the application. It can be lost when a session expires, is cleaned up, or when the application changes storage strategies. Important confirmed records must be intentionally saved to durable storage such as a database.

Do not put overly large objects, entities still attached to a persistence context, non-serializable resources, or unnecessary sensitive data into `flowScope`. Store only the minimal values needed to continue the journey.

### 8.2. Two Tabs, the Browser Back Button, and Stale Execution Keys

A user can open two registration tabs, or go back to a browser-cached page. If a request is sent with a **stale execution key**, the program may need to restore an appropriate snapshot or report that it cannot continue, depending on Web Flow's repository/continuation configuration and snapshot limits.

Never assume every old key is valid or that every browser Back action equals a flow-defined `back` event. Design clear recovery paths, such as letting the user start over, reopen a durably saved draft, or go to an expiration notice page.

## 9. Subflow: Reusing a Segment of a Journey

Suppose both account registration and order confirmation require phone number verification. Instead of copying three verification pages into two flows, you can create a **subflow** `verifyPhone` and call it from the parent flow.

~~~xml
<subflow-state id="verifyPhone" subflow="verifyPhone">
    <input name="phone" value="registration.phone"/>
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="contact"/>
</subflow-state>
~~~

The child flow can accept the `phone` input and finish with a corresponding `end-state`, through which the parent flow receives the `verified` or `cancelled` event. When data needs to be passed back, define subflow outputs to describe a clear contract.

**A subflow is suited for a task with clear inputs, outcomes, and lifecycle.** It should not be used merely to split a large XML file into arbitrary pieces. If phone number verification is an independent business capability, the verification service remains responsible for protecting OTP codes, enforcing attempt limits, and applying security policies.

## 10. Session Management, Errors, and Flow Recovery

Running a multi-step flow means the system must handle abnormal situations. The table below shows behaviors that should be designed upfront:

| Situation | What to define in advance |
| --- | --- |
| Invalid form data | Keep state, attach errors to fields, do not lose valid values |
| User clicks cancel | Decide whether to clean up drafts, roll back temporary resources, or just end the flow |
| Session/flow execution expires | Show a clear message and a path to restart or recover the draft |
| User reloads the result page | Prevent duplicate writes; provide a lookup-capable result state |
| Service returns a business failure | Return a clearly designed event/path |
| Service throws a technical exception | Log it, show a safe error page; consider controlled retries |
| Two tabs operate on the same data | Define concurrency constraints and idempotency at the business layer |

### 10.1. Do Not Span Transactions Across Multiple Pages

A registration flow can stay active for several minutes. A **database transaction** must not be opened at the profile step and held waiting until the user reaches the review step. Instead, each significant business operation in the service has a short, independent transaction. On confirm, the service re-reads and re-checks current conditions and then commits.

If a journey consists of multiple already-committed operations that need compensation upon cancellation, that is a **business/saga/compensation** concern, not something Web Flow automatically resolves just through a `cancel` event.

### 10.2. Security Inside a Flow

States and transitions form a navigation map, not a comprehensive authorization mechanism. Operations like `save` must authenticate the caller, verify data ownership, check CSRF, verify permissions, and enforce rate/attempt limits where appropriate. Never trust that an event parameter from the browser always came from a rendered button. Every input must be validated on the server side.

## 11. Testing Navigation as State Transitions

An important advantage of this modeling approach is that you can test each path without having to infer behavior from a chain of scattered controllers.

For the registration flow, a minimal test scenario suite includes:

| Initial state | Event/condition | Expected state or outcome |
| --- | --- | --- |
| profile | next, valid data | contact |
| profile | next, missing fullName | profile with validation error |
| contact | back | profile, previously entered data still intact |
| contact | next, invalid email | contact with validation error |
| contact | next, valid email | review |
| review | edit | profile |
| review | confirm, save succeeds | completed |
| review | confirm, business error | review or declared error-handling state |
| profile/contact/review | cancel | cancelled |
| completed | resend old event | No additional record created |

Web Flow provides flow execution testing infrastructure across its library generations. Conceptually, a test starts the flow, sends an event, and asserts the target state:

~~~text
startFlow()
assertCurrentState("profile")

submitEvent("next", { fullName: "Nguyen An" })
assertCurrentState("contact")

submitEvent("back")
assertCurrentState("profile")
~~~

This is **scenario pseudocode**, not a runnable test API verbatim. Beyond transition tests, you still need to test actual binding/validation, Spring MVC integration, session expiration, authorization, concurrent request handling, and idempotency of the persistence service.

## 12. When Should You Choose Spring Web Flow?

Web Flow fits best when **multi-branch navigation and data persistence across steps** are a major part of the requirements:

- **Multi-page registration and onboarding** with review, back, and cancel steps.
- **Checkout/booking** with service selection, detail entry, confirmation, and completion.
- **Approval workflows or admin wizards** with review steps, conditional branching, and verification subflows.
- **Multi-page forms** with transition rules more complex than showing sections of a single page.

A standard Spring MVC controller is usually simpler for low-step CRUD, single-submit forms, or purely stateless APIs. For modern web apps with an SPA frontend managing the entire wizard itself, weigh clearly whether **navigation state belongs on the frontend or backend**; Web Flow does not have to be the default choice.

When evaluating Web Flow adoption, answer:

1. What states, events, and how many back/cancel/error branches does the process have?
2. Which data must survive across requests, and which data must be stored durably?
3. Which rules are navigation rules, and which rules are business logic that belong in services?
4. What recovery cases are needed when a session expires or a submission is repeated?
5. Is the SWF version compatible with the running Spring MVC/Spring Boot/Jakarta stack?

If the development team cannot draw a clear state/event map, clarify the business process before choosing a framework.

## 13. Common Design Mistakes

**Putting all business logic in XML.** A flow definition should describe states, transitions, and service calls. Pricing rules, registration, payment, transactions, and retries belong in independently testable business classes.

**Using the HTTP session as a shared data store.** This can cause data collisions across flow executions. Choose the smallest scope matching the data's lifecycle and persist drafts durably when recovery requirements outlive the session.

**Treating the confirm event as foolproof safety.** Events can be replayed or forged. Services must perform authorization checks, final validation, and duplicate-write prevention.

**Ignoring error paths.** A diagram with only `next` and `success` is easy to present but insufficient for production. Design paths early for back, cancel, validation failure, service failure, and session expiration.

**Confusing a flow execution with a transaction.** A flow can span multiple HTTP requests, whereas a database transaction should only exist within the short boundary of a single business operation.

**Writing tests only for the happy path.** Critical bugs often surface when users go back, send events in the wrong state, open two tabs, or confirm a second time.

## 14. Practice Exercise: Turning Requirements into a Web Flow Map

Suppose you need to build a **consultation booking** journey:

- The user selects a service.
- Selects an available date and time slot.
- Enters contact information.
- Reviews the appointment and then confirms.
- Can go back, cancel, or choose another time if the selected slot is no longer available.

Design on your own:

1. At least four view-states and one action-state to save the appointment.
2. Events `next`, `back`, `confirm`, and `cancel`; add a feedback path when the time slot has already been taken by someone else.
3. A scope selection table for service info, date/time, contact person, and error messages.
4. Which validation rules run at each step, and which rules must be re-checked right before commit.
5. Three non-happy-path test cases: slot full, invalid form, repeated confirm submission.

A good design expresses the journey in a diagram before writing controllers, and the appointment-saving service remains safe even if the same request is sent twice.

## 15. Summary

Spring Web Flow models a long web journey as a **flow definition** consisting of **states**, **events**, and **transitions**. It works alongside Spring MVC to maintain a **flow execution** across multiple requests, render forms, bind/validate data, organize scopes, and invoke business services. **Subflows** help reuse a segment of a journey with a clear input/output contract.

Web Flow's main value is making navigation rules visible, inspectable, and testable as a unified model. To use it safely in production, you still must carefully design validation, session expiration, concurrency, security, transactions, and idempotency at the business layer.

**Self-Check Questions**

1. What is the difference between a flow definition and a flow execution?
2. When a user clicks back on a form, why might `bind="false"` be needed?
3. Why should a registration draft be kept in `flowScope` instead of a static variable or shared session?
4. Why is the `confirm` event not enough on its own to guarantee no duplicate saves?
5. If a process consists of only one input page and one result page, would you choose standard MVC or Web Flow? Why?
