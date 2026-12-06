# Stateful Interaction Flows Across Multiple HTTP Requests

> **Chapter:** Web Flow Map  
> **Topic:** How Spring Web Flow maintains a user journey across multiple HTTP requests, from initializing a flow execution and handling events and transitions to persisting, restoring, and ending state.

## 1. The Problem: HTTP Is Independent, While the User Journey Is Continuous

HTTP operates on a request-and-response model: the browser sends a request, the server processes it, and returns a response. The next request is a brand-new exchange; the protocol itself does not carry Java objects, local variables, or program state from the previous request.

However, real-world experiences often span multiple requests. Consider a **service booking** feature:

1. The user enters contact information.
2. The user selects a service package.
3. The user reviews the information.
4. The user confirms and receives an order code.

From the browser's perspective, this may be four or more HTTP requests. From the business perspective, it is **one stateful journey**: the system must know the current step, the entered data, which steps can be revisited, and the conditions required to confirm.

If you only use independent controllers, the development team has to answer a series of questions themselves: where is data from the previous step stored; is accessing the final step's URL directly valid; how are duplicate submissions handled; what happens when the session expires; do two tabs overwrite each other's drafts?

**Spring Web Flow (SWF)** provides a model to connect HTTP requests into a consistent **flow execution**, managing state and navigation via **states**, **events**, and **transitions**.

## 2. Distinguishing Three Layers: HTTP Request, Session, and Flow Execution

These three concepts are related, but they are not the same thing.

| Layer | What does it mean? | Typical lifecycle |
| --- | --- | --- |
| **HTTP request** | A single exchange where the browser communicates with the server | Only within one request/response cycle |
| **HTTP session** | A session context the server associates with a browser/client per configuration | Across multiple requests, until it expires or is invalidated |
| **Flow execution** | A specific running instance of a flow, holding the current state and its own data | From flow start until completion or until it can no longer be restored |

One HTTP session **can contain multiple flow executions**. For example, a user opens two tabs: tab A is booking a medical appointment, while tab B is updating account details. Each tab can continue a different flow without sharing the same draft.

Conversely, **a flow execution is not synonymous with an HTTP session**. The session is usually only part of Web Flow's mechanism for storing or looking up state; storage strategies can be configured. When a session expires, you cannot automatically restore a flow merely because you still have the old URL.

### 2.1. Being Stateful at the Application Layer Does Not Make HTTP a Stateful Protocol

HTTP still handles each request individually. What is maintained is **application context**: the server restores the object describing the journey before deciding on a response. Other web applications do something similar using sessions, databases, or tokens; Web Flow provides a **structured orchestration model** for that job.

Remember: no servlet request, Java thread, or database transaction has to stay open while the user sits reading a form.

## 3. Flow Definition and Flow Execution

A **flow definition** is the process blueprint: which states exist and which events move from one state to another. It is typically declared in XML and registered in the **FlowDefinitionRegistry**.

A **flow execution** is a single running instance of that blueprint, containing at least:

- The active flow and the currently active state.
- Scoped data, such as the service booking draft.
- The execution context needed to process the next event and transition.
- Information about subflows or snapshots/continuations if configured to support them.

Two users can run the same `checkout` flow definition, yet each has their own execution with different data. One person can also open two executions of the same flow.

~~~mermaid
flowchart TD
    D["Checkout flow definition"] --> A["Execution A: contact, email A"]
    D --> B["Execution B: review, email B"]
    A --> SA["Tab A's requests"]
    B --> SB["Tab B's requests"]
~~~

This model separates the shared **navigation structure** from each user's **runtime execution data**.

## 4. How Does a Flow Progress Across HTTP Requests?

Consider a journey consisting of three view-states **contact → package → review**, followed by an action-state **submit** and an end-state **completed**.

~~~mermaid
flowchart LR
    S((Start)) --> C["contact"]
    C -->|next| P["package"]
    P -->|back| C
    P -->|next| R["review"]
    R -->|edit| C
    R -->|confirm| A["submit"]
    A -->|success| E((completed))
    C -->|cancel| X((cancelled))
    P -->|cancel| X
    R -->|cancel| X
~~~

Suppose the application maps this flow to the path **/checkout**. The following execution keys are illustrative only, not fixed values.

| Milestone | Request from browser | Work inside Web Flow | Result |
| --- | --- | --- | --- |
| T0 | GET /checkout | Look up flow definition, create flow execution, enter `contact` state | Render contact entry page, issue execution key |
| T1 | POST /checkout with `next` event and contact data | Restore execution, bind form, validate, transition `contact → package` | Return package selection page, save new state |
| T2 | POST /checkout with `next` event and selected package | Restore execution, update draft, transition `package → review` | Render review page |
| T3 | POST /checkout with `edit` event | Restore execution, transition `review → contact` | Render form for editing |
| T4 | POST /checkout with `next` event, then proceed again to `review` | Update draft and navigate per valid transitions | Render `review` with updated data |
| T5 | POST /checkout with `confirm` event | Restore execution, run `submit` action, call service | Reach `completed` if save succeeds |

Not every request creates a new flow execution. **T0** usually starts an execution, while **T1–T5** continue that execution using the key/context issued by Web Flow.

### 4.1. What Does a Flow-Continuing Request Look Like?

A request submitted from a form may look like this:

~~~http
POST /checkout?execution=e1s1 HTTP/1.1
Content-Type: application/x-www-form-urlencoded

_eventId=next&email=an%40example.com
~~~

In this example:

- **execution=e1s1** is an illustrative token helping the framework identify the execution/snapshot to resume. The key is generated by Web Flow, may change after each step, and should not be manually constructed.
- **_eventId=next** represents the user's intent, used to find a valid transition from the current state.
- **email=...** is data to bind to the model if the field is permitted and the form is in the appropriate state.

A form can also submit an event via a button name, such as **_eventId_next**. How the execution key is attached to the URL and form fields depends on the view renderer and actual configuration. A real application must use the **current URL and key provided by Web Flow**, never hardcoding `e1s1` into a template.

### 4.2. Internal Server Processing Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant M as Spring MVC
    participant E as FlowExecutor
    participant R as Execution Repository
    participant S as Service

    U->>B: Click Next on contact
    B->>M: POST + execution key + event + form
    M->>E: Dispatch request to flow
    E->>R: Look up/restore execution
    R-->>E: State contact + flow data
    E->>E: Binding, validation, select transition
    E->>E: Transition to state package
    E->>R: Save execution/snapshot per config
    E-->>M: Package view and continuation context
    M-->>B: HTTP response
    B-->>U: Display package selection page

    U->>B: Confirm at review step
    B->>M: POST confirm with new execution key
    M->>E: Resume flow
    E->>R: Restore execution
    E->>S: Call submit(draft)
    S-->>E: Business result
    E-->>M: Transition to completed
    M-->>B: Result HTTP response
~~~

The diagram depicts **logical order** without locking the framework into a specific state-storage mechanism or response style. Web Flow may redirect before rendering a view depending on configuration, so the browser may issue an additional GET after a POST.

## 5. How a Flow Execution Is Created, Paused, and Ended

A flow execution has three main phases.

**Start.** When the user visits a flow-starting URL, `FlowExecutor` locates the corresponding definition, creates an execution context, initializes initial data, executes startup actions, and enters the first state. If the first state is a view-state, the application renders the UI for the user.

**Pause/Wait.** At a view-state, the framework must wait for user interaction. The execution context is saved via the appropriate repository mechanism so that a later request can resume it. While waiting, the server does not occupy a thread waiting for the user.

**Resume.** The next request supplies the flow-locating context and event. The framework restores state, updates the model per rules, selects a transition, and may execute consecutive action-states/decision-states until the next view-state or an end-state.

**End.** When an end-state is reached, the flow completes. Data scoped to the execution is no longer used as an active draft. Business records already committed to the database continue to exist independently.

A flow can end with a **completed**, **cancelled**, or other business outcome event. Cancelling a flow does not automatically roll back database transactions that were previously committed.

## 6. Example Flow Declaration for a Multi-Step Form

The following example illustrates the navigation structure; it does not include all Spring MVC configuration, beans/services, security, views, and validation needed for a complete runnable application:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Each execution has its own draft. -->
    <var name="draft" class="com.example.checkout.CheckoutDraft"/>

    <view-state id="contact" view="checkout/contact" model="draft">
        <binder>
            <binding property="email" required="true"/>
            <binding property="phone"/>
        </binder>
        <transition on="next" to="package"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="package" view="checkout/package" model="draft">
        <binder>
            <binding property="packageCode" required="true"/>
        </binder>
        <transition on="back" to="contact" bind="false"/>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="edit" to="contact" bind="false"/>
        <transition on="confirm" to="submit" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="submit">
        <evaluate expression="checkoutService.submit(draft)"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed" view="checkout/completed"/>
    <end-state id="cancelled" view="checkout/cancelled"/>
</flow>
~~~

Points to read carefully:

1. **var draft** creates a working model for the flow, not a shared static Java field.
2. **view-state** creates a wait point between requests: while in `contact`, the user must enter input and send an event before moving to `package`.
3. **binder** restricts which properties are allowed to bind in the corresponding state. This is an essential defense layer when request data is untrusted.
4. **transition on="next"** only applies within the state that declared it. A user cannot jump to any arbitrary state just by sending an event named `next`.
5. **bind="false"** fits navigation-only events such as `back`/`cancel`, avoiding unnecessary form binding and validation before going back or canceling.
6. **action-state submit** is responsible for calling the service. The example assumes `evaluate` completes normally and produces an appropriate `success` outcome; business errors and exceptions must be designed and handled separately.
7. **end-state** distinguishes completion from cancellation. Once ended, the execution key should not continue to be used as if still in a view-state.

In a real application, the `submit` service must re-verify the validity of the entire draft, execution permissions, order acceptance capacity, and idempotency. The flow structure expresses the journey, but does not replace business checks.

## 7. How Does Flow State Differ from Form Data?

When the user is on **package**, the current state is part of the state machine; whereas the **email** entered in `contact` is data. Both kinds of information must be managed simultaneously:

- **Control state:** which step is active, which events are allowed, which transition will be selected.
- **Data state:** draft, selections, messages, data needed by subsequent steps.

For example, the user clicks **back** from `package` to `contact`. The control state changes, but `draft.email` usually still needs to be retained so the form displays the previous value. If the user changes the email and clicks `next`, the system updates the draft and transitions to `package` again.

### 7.1. Why Are Binding and Validation Needed on Every Request?

The browser sends **character strings and untrusted parameters**. Web Flow needs to convert data into typed values, verify allowed fields, and validate before proceeding.

A process should distinguish:

| Phase | Example check | Purpose |
| --- | --- | --- |
| Binding | Accept only `email` and `phone` at `contact` | Prevent updating fields outside the state's scope |
| Step validation | Email required, valid format | Do not advance to `package` with invalid contact data |
| Pre-commit validation | Service package still active, email authorized, latest price | Prevent writing invalid or stale data |

When validation fails, the typical desired behavior is to remain on the current view-state, display errors, and allow correcting the data. Pre-commit validation always belongs to the business layer, because external data and conditions can change between requests.

## 8. Allocating Data to the Appropriate Scope

Web Flow provides multiple scopes to manage data by lifecycle instead of arbitrarily stuffing everything into the HTTP session.

| Scope | Approximate lifecycle | Example |
| --- | --- | --- |
| **requestScope** | Within a single flow request processing cycle | Temporary query results |
| **flashScope** | Temporary data for the next feedback/view render per Web Flow's flash mechanism | Operation success notice |
| **viewScope** | While a view-state remains active | Display-only options on the `package` page |
| **flowScope** | Within a single flow execution | `CheckoutDraft` holding multi-step data |
| **conversationScope** | Across flows/subflows belonging to the same conversation | Shared context exchanged between parent and child flows |

**Flow scope** is the natural choice for a draft used across multiple view-states. If only one page needs a short-lived suggestion list, **view scope** may make more sense. If a child task needs results from a parent task, designing explicit **input/output** between the flow and subflow is easier to control than letting both freely mutate multiple shared variables.

### 8.1. Things You Should Not Keep Long-Term in flowScope

Do not store a database connection, open stream, active ORM session, huge object, or unnecessary sensitive data in `flowScope`. Such objects have hard-to-manage lifecycles, can fail during snapshotting/serialization, and consume server resources.

Store **compact working data**, typically IDs, selections, and DTOs needed for the remaining steps. If the user needs to return after several days, save a **durable draft** in the database as a business record instead of expecting a flow execution to live forever.

## 9. Restoring a Flow Execution: Repository and Continuation Keys

When a view-state must wait for the user, Web Flow needs a way to re-identify the execution on the next request. **FlowExecutionRepository** is the mechanism managing storage, retrieval, and continuation of flow executions; specifics depend on repository configuration and Web Flow version.

A simple cycle looks like this:

~~~text
GET /checkout
  -> start flow
  -> render contact + execution key K1

POST /checkout (execution=K1, event=next)
  -> restore execution
  -> bind/validate email
  -> transition contact -> package
  -> save execution
  -> render/redirect with key K2

POST /checkout (execution=K2, event=next)
  -> restore execution
  -> bind/validate packageCode
  -> transition package -> review
  -> save execution
  -> render/redirect with key K3
~~~

`K1`, `K2`, and `K3` represent continuation contexts at different points in time. Do not rely on their format, ordering, or whether the key always changes; those are implementation details of the framework/repository.

### 9.1. Snapshots and Continuations

Some repository configurations can store **snapshots** of a flow execution, allowing restoration of an earlier state when a user submits a valid older key. The number of snapshots, backward navigation capability, cleanup strategy, and error handling are configuration choices.

An important distinction:

- **The `back` event** is a transition declared and controlled in the current state.
- **The browser's Back button** requests a previous page from history; it may result in submitting with an older key.
- **Restoring an old snapshot** is a repository behavior; it does not guarantee that an already-committed business operation is reversed.

Therefore, when designing a journey, test both **the Back button provided by the application** and **browser Back/Refresh**.

### 9.2. If the Flow Execution No Longer Exists

A common case: the user opens the `review` page, leaves the computer for a long time, and then clicks `confirm` after the HTTP session has expired. The server may no longer find the corresponding execution. The right behavior must be specifically designed: inform the user that the session expired, allow starting over, or recover from a saved draft if the product offers that feature.

**Never silently spin up a new flow and treat an old confirm request as valid.** The request may carry stale data, lack context, or no longer be authorized.

## 10. Refresh, Redirect, and Form Resubmission

When a user submits a form, the browser may reload the response, or the user may click the submit button multiple times. These are two different issues:

1. **Refreshing after a POST** can cause the browser to prompt to resend data; configuring a redirect after certain actions improves the experience.
2. **Duplicate submission at the business layer** can still occur due to double-clicks, network retries, or two concurrent requests. Redirecting alone is not enough to guarantee creating exactly one order.

Web Flow has mechanisms to manage rendering/redirecting when pausing at a view-state and resuming an execution. Exact behavior depends on configuration. If the application uses the **Post/Redirect/Get** pattern, the browser is directed to a GET to retrieve the view after POST, reducing the risk of refresh resubmitting the form.

However, every action that performs important data writes still needs **idempotency in the service or database**.

### 10.1. Example of Preventing Duplicate Order Creation

Suppose the draft has a stable **requestId** assigned when the flow begins. The service can create the order following this logic:

~~~text
submit(draft):
  verify authentication, authorization, and current data
  begin transaction
  look up order with draft's requestId
  if already exists: return existing order
  if does not exist:
      create new order with unique(requestId)
      commit transaction
      return new order
~~~

This is conceptual pseudocode. In a real system, you need a unique constraint and handling for concurrency between transactions; merely querying first and then inserting is not enough to prevent race conditions.

The navigation flow can receive the order-created result and proceed to `completed`, while the service remains safe if the HTTP request is resent.

## 11. What If One Session Has Multiple Tabs?

Two tabs can both open **checkout**, and if each tab starts a new flow execution, the two drafts are isolated under their respective execution keys/contexts.

~~~mermaid
flowchart TD
    H["Browser HTTP Session"] --> A["Tab A: flow execution X"]
    H --> B["Tab B: flow execution Y"]
    A --> DA["flowScope.draft: email A, package A"]
    B --> DB["flowScope.draft: email B, package B"]
~~~

A more complex situation arises when two tabs end up using **the same execution key** because the page was duplicated, bookmarked, or restored. In that case, two requests can race on one execution and submit events based on two different states.

Web Flow and the repository provide coordination mechanisms and restoration limits per configuration, but the application design must still clearly specify: show a stale-state message, ask the user to reload, create a separate flow, or restore a valid snapshot.

If you need to prevent two tasks from editing the same **database record** simultaneously, you must use versioning/optimistic locking or concurrency control at the data layer. Two separate `flowScope` instances do not resolve update conflicts on the same external record.

## 12. Action-State, Services, and Transaction Boundaries

A flow can stay alive for several minutes or longer while the user makes choices. There is no reason to keep a database transaction open throughout that time.

~~~mermaid
flowchart LR
    C["contact: waiting for input"] -->|next| P["package: waiting for input"]
    P -->|next| R["review: waiting for confirmation"]
    R -->|confirm| A["submit service"]
    A -->|short transaction| DB[("Database")]
    A --> E["completed"]
~~~

At each view-state, the user can pause as long as desired within session limits. Only at the `submit` action-state does the service need a transaction to check preconditions and write the order. If confirmation fails because the service package just expired, the service returns a **clearly recognized business outcome**, and the flow transitions to the appropriate handling state.

**Technical exceptions do not automatically become an `error` event.** If the flow needs a controlled error branch, the service/adapter must translate business outcomes into intentional outcomes or configure explicit exception handling. For infrastructure errors, log them, show an appropriate message, provide controlled retry capability, and avoid leaking internal details.

Cancelling a flow after durable persistence steps have already occurred may require **compensating business logic**. A `cancel` transition only expresses navigation; it does not replace transaction rollback or a saga mechanism.

## 13. Integrating with Spring MVC at the Request Level

Spring Web Flow typically works together with the following components:

| Component | Role |
| --- | --- |
| **DispatcherServlet** | Common entry point for HTTP requests in Spring MVC |
| **FlowHandlerMapping** | Identifies requests mapped to a flow |
| **FlowHandlerAdapter** | Bridges MVC request processing to `FlowExecutor` |
| **FlowDefinitionRegistry** | Looks up flow definitions by ID |
| **FlowExecutor** | Starts, resumes, and terminates executions |
| **FlowExecutionRepository** | Manages persisting/restoring executions and continuations per configuration |
| **ViewResolver / view engine** | Renders pages at view-states |
| **Business service** | Final validation, authorization, transactions, and data write operations |

Responsibility diagram:

~~~mermaid
flowchart LR
    B["Browser"] --> MVC["Spring MVC"]
    MVC --> HM["FlowHandlerMapping / Adapter"]
    HM --> EX["FlowExecutor"]
    EX --> FD["FlowDefinitionRegistry"]
    EX --> REPO["FlowExecutionRepository"]
    EX --> V["View engine"]
    EX --> SV["Business services"]
~~~

An application can have both flows for multi-step processes and ordinary MVC controllers for CRUD or simple APIs. Integration configuration and version compatibility must be checked against your Spring Framework/Spring Boot stack, especially across the `javax`/`jakarta` boundary in different library generations.

## 14. Securing State Across Multiple Requests

The execution key locates the flow context; **do not treat it as a standalone authorization mechanism**. A user can tamper with request parameters, send arbitrary events, or replay an old key.

Measures to apply:

- **Authentication and authorization:** sensitive services and endpoints must verify the user's permissions on the action, data object, and flow.
- **CSRF:** state-changing forms require CSRF protection according to Spring Security configuration. Never use an execution key in place of a CSRF token.
- **Binding restrictions:** allow only expected properties; sensitive data such as prices, roles, and payment status must be computed/verified on the server.
- **Duplicate submission protection:** use `requestId`/idempotency and database constraints.
- **Session management:** protect session cookies, timeouts, logout, and handle requests carrying expired executions.
- **Data protection:** store only necessary data in scopes; encrypt and control access wherever durable data is persisted.

If the browser sends **_eventId=confirm** while the flow is in the `contact` state, which only allows `next`/`cancel`, Web Flow has no valid `confirm` transition in `contact`. However, **transition restrictions are not business authorization**: every write action still requires verification in the service.

## 15. Failure Cases and Recovery Strategies

| Situation | Symptom | Resolution approach |
| --- | --- | --- |
| Missing required field | `next` cannot advance to the next step | Stay on current view, display validation errors |
| Invalid event for current state | Request matches no transition | Do not jump states; return controlled error notice/behavior |
| Stale execution key | Form opened from browser history | Check snapshot restoration capability; if invalid, prompt reload |
| Session expired | Execution cannot be found to resume | Inform session expired, allow restart or recover durable draft |
| Two tabs submit concurrently | Events based on different states | Handle concurrency and stale state explicitly, enforce at business layer |
| Service cannot create order | Business preconditions changed | Return meaningful error outcome, let user choose again |
| Network retry after commit | User unsure whether submit succeeded | Query result by `requestId`, do not create duplicate record |
| Server restart or failover | Execution cannot be restored depending on repository/session | Design matching session/repository strategy and durable drafts |

### 15.1. Experience Recovery Differs from Transaction Recovery

If a form is closed, the product can restore previously entered fields from a database draft. That is **user experience recovery**. If `submit` already created an order but the response was lost, you must look up the created order by `requestId` to perform **business outcome recovery**.

These are two different tasks. Starting a new flow execution from a draft does not mean the earlier database transaction did not happen.

## 16. How to Test Journeys Across Multiple Requests

To test properly, verify **both navigation state and retained data**. Example test matrix:

| Scenario | Data and event | Expected outcome |
| --- | --- | --- |
| Start | GET /checkout | New execution, `contact` state |
| Enter valid contact | `next` + valid email | `package` state, `draft.email` retained |
| Go back | `back` from `package` | `contact` state, previous email still present |
| Edit email | `next` + new email | `package` state, new email replaces old email |
| Leave email blank | `next` + empty email | `contact` state, validation error shown |
| Select package | `next` + valid `packageCode` | `review` state, aggregated data accurate |
| Send disallowed event | `confirm` from `contact` | `submit` not executed |
| Cancel | `cancel` from active state | `cancelled` end-state |
| Confirm | `confirm` from `review` | Service saves, `completed` end-state |
| Resend confirm | Two requests with same `requestId` | Does not create two orders |
| Expired key | Use unrecoverable key | Session expiration notice / proper recovery path |

A conceptual test can be expressed as follows:

~~~text
execution = startFlow("checkout")
assertState(execution, "contact")

execution = signal(execution, "next", { email: "an@example.com" })
assertState(execution, "package")
assertFlowData(execution, "draft.email", "an@example.com")

execution = signal(execution, "back")
assertState(execution, "contact")
assertFlowData(execution, "draft.email", "an@example.com")
~~~

This is **pseudocode**, not a Java API runnable verbatim. A complete system also needs to test Spring MVC integration, form rendering, CSRF, validators, expiration, session serialization, concurrent requests, and the real repository.

### 16.1. Questions to Ask When a Test Fails

If a flow does not advance after `next`, check first:

1. Does the current state define a transition for the `next` event?
2. Did the request carry a **valid execution key** and the exact event name?
3. Are the bound fields in the view-state's whitelist?
4. Did binding/validation block leaving the state?
5. Did the service called in the transition/action throw an exception or return an unexpected outcome?
6. Do the session and repository actually preserve the execution between requests?

These questions separate **HTTP input**, **flow state**, **validation**, and **business logic** issues instead of blindly patching redirects in controllers.

## 17. Practice: Tracing a Booking Flow

Given a **booking** flow with states: **chooseTime**, **contact**, **review**, **reserve**, and **completed**. A user opens the time selection page at 09:00, enters contact details at 09:02, reviews at 09:03, and confirms at 09:05.

Requirements:

1. Draw a sequence diagram for three requests: start flow, click `next`, click `confirm`. Indicate clearly when the execution must be saved and restored.
2. Define the valid events in each view-state, including `back` and `cancel`.
3. Choose scopes for the selected time, contact email, available time slots list, and error messages.
4. Explain why a database transaction must not be kept open from 09:00 to 09:05.
5. Suppose someone else books the chosen time slot at 09:04: at the `reserve` step, what must the system check and how should it display feedback?
6. Suppose the session expires at 09:04, or the user clicks `confirm` twice: describe two different recovery mechanisms.

A solid design clearly shows **which request starts the execution**, **which requests continue it**, **what data persists between requests**, and **which results must be protected by transactions/idempotency in the service**.

## 18. Summary and Self-Check Questions

Spring Web Flow helps build a web interaction that is **stateful at the application layer**, even though each HTTP request remains independent. A **flow definition** describes states/events/transitions; a **flow execution** holds the current step and data of one run; **FlowExecutor** along with the repository handles starting, resuming, and restoring executions per configuration. A **view-state** serves as a user wait point, while an **action-state** executes server-side operations.

Choose appropriate scopes to keep data across steps, manage execution keys properly, and design upfront for back, refresh, session expiration, concurrent requests, validation failure, and duplicate submissions. Web Flow supports consistent navigation; correctness and safety of data writes must still be guaranteed by services and the database.

**Self-Check:**

1. Why does a stateful journey not need to hold onto a single HTTP request or Java thread throughout the process?
2. How do an HTTP session and a flow execution differ? Can one session hold multiple executions?
3. When someone moves from `contact` to `package`, what needs to be saved so the next request resumes properly?
4. Why can browser Back behave differently from a flow-defined `back` event?
5. If a `confirm` event is sent from the `contact` state, which layer must prevent `submit` from running?
6. Why is redirecting after POST not enough to prevent duplicate order creation?
7. When a flow execution is lost but a draft exists in the database, what principle should guide recovery?
