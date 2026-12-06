# Pausing at a `view-state` to Wait for the User

## 1. What Does Pausing in Web Flow Actually Mean?

In the `SPRING_WEB_FLOW` module, an application models a multi-step journey using **state**s, **event**s, **transition**s, and **subflow**s instead of manually tracking the "current step" across multiple Spring MVC controllers. A common journey is service registration:

1. Open the details entry screen.
2. User fills out the form and clicks **Continue**.
3. Display the **Review** page.
4. User clicks **Confirm** or **Back**.
5. System executes business logic and finishes.

Steps 1 and 3 share something in common: the application needs to **display a UI and wait for external interaction**. Spring Web Flow expresses this waiting point as a **`view-state`**.

> **Most important idea:** A flow "pausing" at a `view-state` **does not mean** the server blocks an HTTP request, holds a running thread, or keeps a connection open waiting for the user. The engine renders/returns a response and **saves the necessary state of the flow execution**. When the browser sends a new request with the execution key and an appropriate event, Web Flow **restores the execution and continues**.

This concept explains why a form can sit open in a browser for several minutes, and when the user clicks a button, the server still knows which state it is in, where previously entered form data lives, and which transitions are allowed to run.

This lesson belongs to the **Execution Lifecycle** chapter and focuses on: entering a `view-state`, *pause* results, *resume* via events, model binding and validation, scoped data, saving/restoring executions, Spring MVC integration, Refresh/Back, testing, and recovery when an old request is no longer valid.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **flow definition**, **flow execution**, **view-state**, and HTTP requests.
- Describe the sequence **launch → render/pause → resume → render/pause or end**.
- Write a `<view-state>` with `next`, `back`, `cancel` events and model binding.
- Know when `on-entry`, `on-render`, and `on-exit` execute.
- Choose `viewScope`, `flowScope`, and other scopes according to required lifetimes.
- Distinguish Refresh GET, form POST re-submission, stale execution keys, and invalid events.
- Design tests and safe session-error handling.

## 2. Flow Definition, Flow Execution, and `view-state`

| Concept | Nature | Example |
| --- | --- | --- |
| `FlowDefinition` | Describes state/transition structure, shared across many users | Flow with ID `registration` |
| `FlowExecution` | A specific run with its own current state and data | User A's registration run |
| `view-state` | State type bound to a view that waits for external events | `enterDetails`, `review` |
| `FlowExecutor` | API orchestrating launching, resuming, and refreshing executions | `launchExecution`, `resumeExecution`, `refreshExecution` |
| `FlowExecutionRepository` | Persists/restores executions and manages keys/snapshots per config | Saves run when paused at a form |
| `ExternalContext` | Bridge to the HTTP/session/request environment | Reads request parameters and interacts with response |

One definition can be accessed concurrently by many browsers. Each user gets a separate execution; being in the `review` state at the same time does not mean sharing the same `registration` or `flowScope`.

### 2.1. A `view-state` Is Both a Render Point and a Wait Point

Minimal example:

```xml
<view-state id="enterDetails" view="registration/details">
    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

Here:

- `id="enterDetails"`: **state** name within the flow, used as transition targets.
- `view="registration/details"`: **view** name to render. The view resolver determines whether this is JSP, Thymeleaf, or another resource.
- `<transition on="next">`: when in this state and receiving event `next`, the engine can transition to `review`.
- `<transition on="cancel">`: event `cancel` can terminate if `cancelled` is an `end-state`.

**A state ID is not a URL and does not have to match the view filename.** The HTTP URL usually points to the flow ID, while the state lives inside the engine-managed execution.

### 2.2. Do Only `view-state`s Wait for the User?

Among Web Flow's core states, `view-state` is the UI interaction point that typically **pauses the execution**. `action-state` and `decision-state` execute logic/branch immediately and usually advance within **the same processing pass** until reaching a `view-state` or `end-state`. A `subflow-state` invokes a child flow; if the child flow reaches a `view-state`, the overall execution pauses at the child flow's view.

Do not treat `view-state` as the place to do everything; data writes, API calls, branching decisions, and transactions usually belong in other actions/services.

## 3. Lifecycle: Launch, Pause, Resume, Refresh, End

```mermaid
stateDiagram-v2
    [*] --> Launch: GET entry flow
    Launch --> Enter: Initialize execution
    Enter --> View: Run intermediate states/actions
    View --> Paused: Render and wait
    Paused --> Resumed: Event + execution key
    Resumed --> View: Validation fails or new state
    Resumed --> Ended: Reach end-state
    Paused --> Refreshed: Re-display request
    Refreshed --> Paused: Render current view
    Ended --> [*]: End execution
```

Note: `Paused` and `Resumed` in this diagram are **execution lifecycle states**, not `<view-state>` IDs you have to declare in flow XML.

### 3.1. Launch: Starting a New Execution

The browser opens the application URL corresponding to `registration`. `FlowHandlerMapping` resolves the flow in the registry; `FlowHandlerAdapter` calls `FlowExecutor` to start an execution. The engine can:

1. Read the definition for flow ID `registration`.
2. Create flow variables and scopes as configured.
3. Run `<on-start>` of the flow if present.
4. Enter the start state (possibly passing through action/decision states).
5. Upon reaching `view-state id="enterDetails"`, render the view.
6. Mark the execution **paused** and store/preserve a key so the next request can continue.

If the flow reaches an `end-state` immediately during launch, it can **end without ever waiting at a `view-state`**.

### 3.2. Pause: Finishing the Request While Keeping Continuation Possible

When a flow reaches a `view-state`, Web Flow does not block a servlet thread waiting for a button click. After preparing the display output, the request completes like a normal HTTP response.

The state needed to continue is managed by `FlowExecutionRepository`/session as configured. The browser typically receives a URL/form action containing the corresponding **execution key**. Data needed on later requests should live in an appropriate scope or durable business storage.

### 3.3. Resume: A New Request Carrying an Event

When the user clicks `next`, the browser sends a new HTTP request containing:

- The execution key of the run to continue.
- The event ID, for example `next`.
- Form fields to bind, if the state has a model.
- Session/CSRF/authorization info per application configuration.

`FlowExecutor.resumeExecution(...)` restores the execution and dispatches the event to the current state. The engine handles binding/validation/transitions/actions and may pause at another `view-state` or terminate.

### 3.4. Refresh: Re-displaying Without Necessarily Firing an Event

`FlowExecutor.refreshExecution(...)` serves to re-obtain the presentation of an execution without firing a new navigation event. A **browser Refresh** does not automatically map one-to-one to calling this API: behavior depends on HTTP method, redirects, adapters, and query parameters.

After a successful **POST–Redirect–GET**, Refresh normally repeats the **GET of the current view**, without re-sending the previous POST event. If the response was returned directly from a POST, the browser may prompt to re-submit the form. This is why understanding the redirect strategy below matters.

### 3.5. End: No Waiting Execution Remaining

When a transition leads to an `end-state`, the flow terminates. The key of a completed execution **is no longer a valid continuation contract**; how the handler renders the outcome and handles stale requests depends on application configuration.

Do not treat `flowScope` of an ended execution as a long-term database. If users need to view a receipt or saved registration days later, look it up from business storage by an appropriate ID.

## 4. Timeline Across Two HTTP Requests and One Render

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant MVC as Spring MVC
    participant FE as FlowExecutor
    participant REP as ExecutionRepository
    participant FLOW as FlowExecution

    U->>B: Open registration
    B->>MVC: GET /registration
    MVC->>FE: launchExecution("registration")
    FE->>FLOW: Create execution, enter enterDetails
    FLOW-->>FE: view-state enterDetails
    FE->>REP: Save execution / key K1
    FE-->>MVC: Paused result + view
    MVC-->>B: HTML form (execution key K1)
    Note over MVC,FLOW: First HTTP request has ended
    U->>B: Fill form, click Continue
    B->>MVC: POST next + form + K1
    MVC->>FE: resumeExecution(K1, "next")
    FE->>REP: Restore execution
    FE->>FLOW: Bind/validate + transition
    FLOW-->>FE: review or enterDetails
    FE->>REP: Save current state/key
    FE-->>MVC: Paused result / redirect
    MVC-->>B: View displayed
```

**No HTTP connection is forced to stay open from the moment the user opens `enterDetails` until they click `next`.** The two interactions can be minutes apart, yet the state machine still knows the exact context in which to process the event if the execution remains valid.

Events like `next`, `back`, and `confirm` **are not separate Spring MVC endpoints**. They are typically request parameters allowing `FlowHandlerAdapter` to resume the execution, after which Web Flow picks the transition.

## 5. Complete Flow XML Example: Service Registration

Suppose the requirements are:

1. Enter full name/email.
2. Review information.
3. Go back if edits are needed.
4. Confirm and invoke a service to save the registration.
5. Allow canceling at either the input or review step.

An illustrative flow XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="registration"
         class="com.example.registration.RegistrationDraft" />

    <view-state id="enterDetails"
                view="registration/details"
                model="registration">
        <binder>
            <binding property="fullName" required="true" />
            <binding property="email" required="true" />
        </binder>
        <transition on="next" to="review" />
        <transition on="cancel"
                    to="cancelled"
                    bind="false" />
    </view-state>

    <view-state id="review"
                view="registration/review">
        <transition on="back"
                    to="enterDetails"
                    validate="false" />
        <transition on="confirm"
                    to="saveRegistration" />
        <transition on="cancel"
                    to="cancelled"
                    bind="false" />
    </view-state>

    <action-state id="saveRegistration">
        <evaluate expression="registrationService.register(registration)"
                  result="flowScope.receipt" />
        <transition on="success" to="finished" />
    </action-state>

    <end-state id="finished" />
    <end-state id="cancelled" />
</flow>
```

Assume the project provides `RegistrationDraft` (a JavaBean with getters/setters and bindable properties), a `registrationService` bean, and a view resolver mapping logical view IDs to actual templates. `register(...)` returns a result DTO that Web Flow assigns to `flowScope.receipt`. This is a **mechanics example**; it does not yet cover transactions, draft persistence, security, or a post-end-state receipt page.

### 5.1. Step 1: Entering `view-state enterDetails`

The flow starts at `enterDetails` because it is the first executable state in the example. The engine creates `registration` via `<var>` and renders `registration/details`.

**The `view-state` pauses** while the browser waits for user input. At this moment:

- `currentState` is `enterDetails`.
- `registration` exists in flow scope.
- No `next`, `cancel`, or `confirm` event has been processed yet.
- An appropriate execution key/URL is emitted for the next submit.

### 5.2. Step 2: User Submits Event `next`

When `next` is sent to an execution paused at `enterDetails`, Web Flow binds fields to the `registration` model and runs validation per configuration:

- If data is valid, the transition moves the flow to `review`. The engine renders the new view and **pauses** again.
- If binding/conversion/validation fails, the flow typically stays in `enterDetails` and displays errors for the user to fix. **An event does not automatically change state.**

There is no rule that one resume pass can cross only a single state. If a transition enters an `action-state` or `decision-state`, the engine can keep executing across multiple states in the same pass until it needs to wait for the user or finishes.

### 5.3. Step 3: Review, Then Back or Confirm

At `review`, the user has two main options:

- `back`: re-enters `enterDetails`, allowing edits to the model saved in the flow.
- `confirm`: transitions to `saveRegistration`, calls the service, and if the action produces outcome `success`, proceeds to `finished` to terminate.

`validate="false"` on `back` illustrates returning without validating the model at `review`. `bind="false"` on `cancel` skips both binding and validation on submit, which is useful when the form currently holds invalid data.

### 5.4. Step 4: Ending Is Not "Pausing One More Time"

`finished` is an `end-state`, not a `view-state`. Once the flow ends, the system no longer waits for another event on that execution. If the application wants a receipt page that remains refreshable after successful registration, use a URL carrying the persisted business ID and redirect appropriately rather than relying on expired `flowScope.receipt`.

## 6. Spring MVC Integration and Form Action

A Spring MVC application typically registers:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class RegistrationFlowConfiguration
        extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation(
                    "/WEB-INF/flows/registration/registration-flow.xml",
                    "registration")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping() {
        FlowHandlerMapping handlerMapping = new FlowHandlerMapping();
        handlerMapping.setFlowRegistry(flowRegistry());
        handlerMapping.setOrder(0);
        return handlerMapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter() {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor());
        return adapter;
    }
}
```

This Java example only illustrates Web Flow wiring. A compatible `DispatcherServlet`, Spring `WebApplicationContext`, `ViewResolver`, flow XML, and service beans are required. In applications using Jakarta Faces, choose `spring-faces` infrastructure and `JsfFlowHandlerAdapter` instead of applying this MVC view configuration verbatim.

### 6.1. Submitting Forms With the Right Execution Key

With JSP/JSTL (a common MVC view setup), a form can use `flowExecutionUrl` provided by Web Flow:

```jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>

<form method="post"
      action="<c:out value='${flowExecutionUrl}' />">

    <label for="fullName">Full name</label>
    <input id="fullName"
           name="fullName"
           value="<c:out value='${registration.fullName}' />" />

    <label for="email">Email</label>
    <input id="email"
           name="email"
           type="email"
           value="<c:out value='${registration.email}' />" />

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

In a production project, the form must also include a **CSRF token** per Spring Security and validation messages per your view technology. `${...}` syntax becomes JSP EL when saved; `c:out` escapes HTML when outputting into attributes, though for complex apps using standard tested form tag libraries is preferable.

Two common ways to fire events:

| Request shape | Event received |
| --- | --- |
| Input named `_eventId` with value `next` | `next` |
| Submit button named `_eventId_next` | `next` |
| Submit button named `_eventId_cancel` | `cancel` |

Never hardcode execution keys like `e1s1` in action URLs. Keys are issued by the repository and can change across saves/snapshots. A form carrying an old key may fail to resume, especially after browser Back or session timeout.

### 6.2. Flow URL Differs From Event and State ID

Example request:

```http
GET /registration HTTP/1.1
Host: example.test
```

The first request **launches** flow ID `registration`. Later, the form submits:

```http
POST /registration?execution=KEY_CURRENT HTTP/1.1
Host: example.test
Content-Type: application/x-www-form-urlencoded

fullName=An+Nguyen&email=an%40example.test&_eventId=next
```

On the second request, `FlowHandlerAdapter` requests **resuming** the execution by key and event. `enterDetails` and `review` are not two separate HTTP endpoints created by `@GetMapping`.

### 6.3. Do Not Create a Controller per Step When Using a Flow

You can use Spring MVC controllers to provide entry points, handle standalone pages, or serve interactions outside the flow. However, writing a separate `@PostMapping("/review")` to decide event `next` while flow XML also defines `enterDetails → review` creates two competing sources of truth.

Keep wizard transitions inside the **flow definition**, move business logic into **Spring services**, and let the adapter decode HTTP requests.

## 7. Binding and Validation Decide Whether to Leave `view-state`

**The `view-state` wait point does not automatically disappear when the user submits a request.** Before advancing, the engine may perform binding, conversion, and validation. These steps decide whether the flow actually moves to the target state.

Example `enterDetails` form with `model="registration"`:

```xml
<view-state id="enterDetails"
            view="registration/details"
            model="registration">
    <binder>
        <binding property="fullName" required="true" />
        <binding property="email" required="true" />
    </binder>

    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

Suppose the user submits an invalid email. In an application configured with an appropriate converter/validator, Web Flow processes the input, records errors, and **stays at `enterDetails`** to re-render the form. A transition is not necessarily executed.

Distinguish clearly:

- **Binding:** maps request parameters onto model properties.
- **Conversion:** converts input strings into Java types like `LocalDate`, `BigDecimal`, or enums.
- **Validation:** checks data constraints and model rules.
- **Transition:** moves to the target state on a valid event and satisfied guards.

`required="true"` in `<binder>` enforces field presence during binding; it is **not** a complete email format validation policy. Add an appropriate validator/Bean Validation or business rules for the model.

### 7.1. When to Use `bind=false` and `validate=false`?

| Scenario | Configuration | Meaning |
| --- | --- | --- |
| Click `next` requiring valid data | Default config, suitable model validator | Bind and validate before advancing |
| Click `back` to previous step | `validate="false"` | Do not block with current step validation; binding can still occur |
| Click `cancel` discarding an invalid form | `bind="false"` | Skip binding/validation attached to transition to cancel |
| Submit a button with no transition | No matching target | Does not transition automatically; handle valid events or errors cleanly |

If you want to go back **without updating the model from the current form**, consider `bind="false"` instead of just `validate="false"`. Choose based on the exact UX desired.

### 7.2. Validation Failure Is Not the End of an Execution

A common mistake is treating an invalid form as "the flow failed, so restart." In reality, validation failure is a normal interactive state. You should:

1. Preserve enough model/form values for the user to fix errors.
2. Put conversion/validation errors into the message context.
3. Render the same `view-state` or appropriate view.
4. Keep a valid execution key for the next submit.

Never discard the entire draft just because an email format is wrong. Errors like a missing execution in the repository or session timeout require a **different** recovery strategy from input validation errors.

## 8. Lifecycle Hooks: `on-entry`, `on-render`, and `on-exit`

A `view-state` can declare actions upon entering the state, rendering, and leaving the state. They differ in **trigger timing**:

| Hook | When to use | What to avoid |
| --- | --- | --- |
| `<on-entry>` | Prepare data when the flow **enters** the state | Non-idempotent writes if the state can be re-entered |
| `<on-render>` | Load/update data right before **rendering the view** | Heavy side effects, since Refresh/re-render may trigger multiple times |
| `<on-exit>` | Clean up data or record state when **leaving** the state | Confusing with actions when the user merely views the page |

Example:

```xml
<view-state id="choosePlan" view="registration/plans">
    <on-entry>
        <evaluate expression="selectionService.prepareDefaults(registration)" />
    </on-entry>

    <on-render>
        <evaluate expression="catalogService.availablePlans()"
                  result="viewScope.availablePlans" />
    </on-render>

    <transition on="select" to="review" />

    <on-exit>
        <evaluate expression="auditService.logSelectionStep(registration)" />
    </on-exit>
</view-state>
```

A practical mental model:

- Enter `choosePlan` for the first time: `on-entry` can prepare defaults; `on-render` loads the list for rendering.
- Re-render `choosePlan` within the same state: `on-render` can run again without a new `on-entry`.
- User leaves `choosePlan` via transition to `review`: `on-exit` runs per the state's lifecycle.
- Return to `choosePlan` from `review`: this is a **new state entry**, so the corresponding hooks can run again.

Never use `on-render` for **payments, creating orders, or sending emails**, because Refresh GETs or validation-failure re-renders can re-invoke the action. If `on-exit` writes audits or has side effects, it must also be designed to tolerate retries/backtracking and follow a clear contract.

### 8.1. Re-rendering the Same State Differs From Leaving and Returning

If a transition omits the `to` attribute, Web Flow can execute an action and stay in the same `view-state`:

```xml
<view-state id="searchProducts" view="catalog/search">
    <transition on="filter">
        <evaluate expression="searchCriteria.applyFilter()" />
        <render fragments="results" />
    </transition>
</view-state>
```

In this case, the engine stays in `searchProducts` and requests a partial or full view re-render depending on the request channel. Do not assume this counts as leaving and re-entering the state (and thus do not assume `on-exit`/`on-entry` always run).

### 8.2. How Many Times Can `on-render` Run?

Never expect "exactly once" for `on-render`. It can execute when:

- First arriving at the `view-state`.
- The view must re-render due to validation failure.
- A GET request after a redirect needs to display the current view.
- The user Refreshes a URL paused at the view.
- An event/Ajax request updates only part of the page.

Hence services inside `on-render` should favor **reading/computing data** and avoid side effects. If loading data is expensive, consider properly scoped caching, freshness controls, and call-count limits—never solve it by keeping mutable state in a shared singleton.


## 9. Scope: What Data Survives While a `view-state` Pauses?

Pausing at a `view-state` is useful only if the engine retains **the data needed to continue**. Yet not everything in an HTTP request automatically survives into the next request. Web Flow provides scopes with different lifetimes.

| Scope | Typical lifetime | Example | Available on next step? |
| --- | --- | --- | --- |
| `requestScope` | Single flow-processing request | Temporary computed value | Do not expect across a new HTTP request |
| `flashScope` | Short-lived data across renders per Web Flow policy | Action status message | Not for long-lived drafts |
| `viewScope` | While remaining in the same `view-state` | Selection list, UI state | Lost when leaving the `view-state` |
| `flowScope` | Throughout the current flow | `RegistrationDraft`, multi-step choices | Yes, while execution remains valid |
| `conversationScope` | Both root flow and subflows in the conversation | Data coordinating multiple flows | Yes, for conversation lifetime |

Specifically:

- `<var name="registration" class="..."/>` declares a flow variable, usually stored in flow scope.
- `viewScope` fits data reloadable for a **single page**, with no need to carry over to `review`.
- `flowScope` fits objects retained across `enterDetails`, `review`, and backward navigation.
- `conversationScope` should only be used when genuinely sharing data across multiple flows/subflows, avoiding overly broad visibility.

### 9.1. Populating `viewScope` in `on-render`

```xml
<view-state id="choosePlan" view="registration/plans">
    <on-render>
        <evaluate expression="planService.findAvailablePlans()"
                  result="viewScope.plans" />
    </on-render>
    <transition on="next" to="review" />
</view-state>
```

`plans` serves rendering the service plan list. When transitioning to `review`, the old view-state's data is no longer in the current view scope.

**Do not try to write `result="viewScope.plans"` in a pure `action-state`** where no corresponding view scope exists. If an `action-state` computes data for the next view, write to `flowScope`, or move list loading into the view's `on-render`.

### 9.2. Do Not Store Too Much in the Execution

The repository may snapshot/serialize executions. Therefore:

- Store moderately sized DTOs, business IDs, or form data.
- Never hold raw JDBC connections, `EntityManager`s, `InputStream`s, or open upload streams.
- Never keep raw passwords/secrets in scope longer than necessary.
- If a draft must live across days, save it through a service/database and keep only a suitable reference ID in the flow.
- If Java class structures change while sessions are live, check the impact on serialization and recovery.

**Pause does not equal durable persistence.** Actual longevity depends on HTTP session, execution repository, snapshot policy, and deployment architecture.

## 10. `FlowExecutionRepository`, Execution Keys, and Waiting Across Requests

A `FlowExecutionRepository` manages active runs. Depending on implementation/configuration, it stores executions, restores them by key, manages snapshots, and applies locking to protect consistency under concurrent requests.

```mermaid
flowchart TD
    A["GET: open registration"] --> B["view-state enterDetails"]
    B --> C["Pause + save execution key K1"]
    C --> D["Browser holds form K1"]
    D -->|"POST next"| E{"Repository still has K1?"}
    E -->|"Yes"| F["Resume at enterDetails"]
    F --> G["Bind / validate"]
    G --> H["review or enterDetails"]
    H --> I["Pause + current key K2"]
    E -->|"No"| J["Cannot resume old key"]
    J --> K["Handle expiration / safe restart"]
```

In the diagram, `K1` and `K2` are illustrative names. They can differ depending on snapshot policy. A key may represent an execution and continuation version; **never infer** key formats or construct keys from the flow ID.

### 10.1. Configuring Execution/Snapshot Limits

Spring XML example (placed in Spring bean config with the `webflow` namespace):

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="10" />
</webflow:flow-executor>
```

These attributes limit stored executions and snapshots; they do **not** limit the number of states declarable in a flow. More snapshots improve history support at higher resource cost; fewer snapshots make browser Back to old keys fail sooner.

Depending on repository version/configuration, storage may rely on HTTP session or another backing store. If the app runs across multiple nodes, evaluate session affinity, replication/serialization, or suitable shared storage. Never assume an execution on node A automatically exists on node B without configuration.

### 10.2. Multiple Tabs on the Same Form

When a user opens two tabs:

1. Tab A and Tab B may both hold forms from an execution snapshot.
2. Tab A submits `next`, and the engine saves a new state.
3. Tab B submits `next` using the old key.

The system may accept a still-existing continuation, reject an invalid key, or apply other locking/snapshot rules. **There is no single behavior across every repository/configuration.** For side-effecting actions like registration/payment, services still require idempotency and transactions.

### 10.3. Distinguishing Execution Keys From Business Keys

| Key type | Purpose | Should it prevent duplicate orders? |
| --- | --- | --- |
| `FlowExecutionKey` | Restore a paused execution | Not by default |
| `registrationAttemptId` or `operationKey` | Identify an intent to submit a registration | Can be combined with persistence constraints |
| `registrationId` | Identify a completed record | Used to look up results |

Execution keys can expire, change, or differ across runs. Do not use them as the sole business uniqueness constraint.

## 11. POST–Redirect–GET When a `view-state` Pauses

Browsers can Refresh, go Back, or re-submit forms. Spring Web Flow commonly applies **POST–Redirect–GET (PRG)** when transitioning to a new `view-state` to separate the **event-processing** request from the **view-rendering** request.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant W as Web Flow
    U->>B: Submit event next
    B->>W: POST current execution + next
    W->>W: Bind, validate, transition
    W-->>B: 302/303 redirect to execution URL
    B->>W: GET new URL
    W-->>B: HTML review view
    U->>B: Refresh
    B->>W: GET review URL
    W-->>B: Render review view
```

Specific HTTP status codes/redirect methods depend on adapters and configuration; the diagram illustrates the PRG pattern. After redirecting, a normal Refresh repeats the GET rather than prompting the user to re-send the earlier POST.

### 11.1. Staying on the Same View Due to Validation Errors

A `next` request with invalid form data may keep the execution at `enterDetails`. For non-Ajax requests, Web Flow still commonly redirects to re-render the current view, even without changing state. This prevents browser Refresh from re-submitting the failing POST.

The `redirect-in-same-state` option adjusts this behavior. Namespace example:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-attributes>
        <webflow:redirect-in-same-state value="false" />
    </webflow:flow-execution-attributes>
</webflow:flow-executor>
```

**Do not disable default PRG just to "reduce requests"** without testing Refresh/Back and your specific view integration. Some JSF configurations have specific reasons to alter same-state redirects; that does not apply automatically to every JSP/Thymeleaf flow.

### 11.2. Browser Back Differs From Web Flow's `back` Event

- **Browser Back** moves through history entries or loads cached pages. It can take the user back to a form holding an **old execution key**.
- **Event `back`** is submitted through the active execution's form, and Web Flow explicitly handles `<transition on="back">`.

```xml
<view-state id="review">
    <transition on="back"
                to="enterDetails"
                validate="false" />
    <transition on="confirm"
                to="saveRegistration" />
</view-state>
```

For critical wizards, providing a **Back** button backed by a formal event is usually far more predictable than relying only on the browser's Back button.

### 11.3. Old Snapshots Can Replay Actions

If the browser restores an old snapshot and submits an event, the engine may traverse an `action-state` that previously ran. This does not mean the repository is broken: backtracking support is a configurable feature.

For registration/payment writes, design services to be **idempotent**, using command IDs and appropriate unique constraints/transactions. PRG reduces POST re-submission from Refresh, but does not guarantee exactly-once execution.

## 12. Refresh, Ajax, and Staying on the Same `view-state`

Not every event moves the flow to a different `view-state`. An event can be processed while remaining in the same view, especially in search/filter screens or Ajax components.

```xml
<view-state id="searchResults" view="catalog/results">
    <on-render>
        <evaluate expression="catalogService.search(searchCriteria)"
                  result="viewScope.results" />
    </on-render>

    <transition on="filter">
        <evaluate expression="searchCriteria.apply()" />
        <render fragments="resultsPanel" />
    </transition>

    <transition on="select" to="reviewProduct" />
</view-state>
```

The example assumes `searchCriteria` was already created in the flow and `catalogService` is a Spring bean. `resultsPanel` must be a fragment ID that the view technology knows how to render.

### 12.1. Do Not Automatically Equate Ajax With PRG

In an Ajax request, the adapter may return a **partial response** instead of a full-page redirect, and browser history may not gain a new entry. With embedded flows, redirect behavior also differs from full-page flows.

Therefore, distinguish:

| Scenario | What to observe |
| --- | --- |
| User triggers `filter` via Ajax | Partial request/response and rendered fragment |
| User clicks full-page Refresh | GET to which URL? State from which execution? |
| User clicks Back after Ajax | Does browser have a new history entry or did only the DOM change? |
| Event `select` switches views | Does adapter redirect or render directly per config? |
| Ajax request is retried | Was any service action invoked again? |

**Never place side-effecting actions in `on-render`** just to update UI over Ajax. A request that only refreshes the screen can trigger rendering multiple times.

### 12.2. Jakarta Faces (JSF) Also Pauses at `view-state`

When the view technology is Jakarta Faces, `view-state` remains Web Flow's pause point. However, postback and validation follow the **JSF component lifecycle**. This requires compatible `spring-faces` infrastructure, `FlowFacesContextLifecycleListener`, and `JsfFlowHandlerAdapter`.

Whether JSF or the Spring MVC binder handles input **does not change the pause/resume principle**: the engine still waits for events at a `view-state` and needs a valid execution key to continue.

## 13. `view-state` in Subflows and Conversations

A multi-step flow can invoke a child flow to collect a shipping address or perform extra verification:

```xml
<subflow-state id="collectAddress" subflow="addressFlow">
    <transition on="addressSaved" to="review" />
    <transition on="cancelled" to="enterDetails" />
</subflow-state>
```

Upon entering `subflow-state`:

1. Web Flow creates or activates a child flow session from the `addressFlow` definition.
2. The child flow may execute action/decision states.
3. When the child flow reaches a `view-state`, **the entire execution pauses to wait for the user** on the child flow's screen.
4. The next request resumes the same conversation/execution via the repository mechanism.
5. When the child flow reaches `end-state` `addressSaved`, the parent flow handles the outcome to proceed to `review`.

Do not assume each `view-state` inside a subflow creates a separate Spring MVC controller/HTTP session. The parent flow remains waiting for the subflow outcome while form events are handled by the active state of the child flow.

**Scope reminder:** `flowScope` belongs to the current flow session; to pass data explicitly between parent and subflow, use `<input>` and `<output>` contracts. `conversationScope` can share data across multiple flows in a conversation, but should not be used indiscriminately.

## 14. Security During the "Waiting" Window

Pauses can last long enough for **data, permissions, or business status to change**.

For example, a user opens an order form at 10:00 and clicks `confirm` at 10:20. During that gap, product prices, stock, account permissions, or session status may change. The flow does not guarantee that conditions true at render time remain true at resume time.

Key principles:

1. **Re-verify business data at write time.** Prices, stock, limits, and action permissions must be re-validated by the service.
2. **Never use an execution key as proof of authorization.** Requests must be bound to the authenticated user/session/principal and resource permissions.
3. **Protect against CSRF** on form POSTs per Spring Security configuration, even when the form carries an execution key.
4. **Never trust hidden fields.** Users can tamper with event IDs, amounts, product IDs, or roles sent from the client.
5. **Do not keep raw secrets long-term in flow scope.** Choose suitable tokenization/authorization mechanisms and avoid snapshots holding overly sensitive data.
6. **Prevent double-submits in the service layer.** Users can click confirm multiple times or replay requests from an old tab.
7. **Handle session timeouts explicitly.** Never silently convert a POST with an expired key into a new write operation with unknown data.

### 14.1. `view-state` Does Not Automatically Bound Wait Time

Seeing UI still open does not mean "the flow waits forever." Web Flow executions can expire/evict from the repository; login sessions can expire; servers can restart.

When a product requires "save a draft and come back next week," design durable business persistence with access control. Web Flow manages **interactive journeys**, not long-term database draft storage.

## 15. Errors When Resuming From a `view-state`

Several situations get lumped together as "the flow broke," yet have different root causes:

| Situation | What happens | How to handle |
| --- | --- | --- |
| Invalid form data | Binding/validation rejects advancing | Re-render same view, preserve data, show errors |
| Invalid event `next` in current state | No matching transition | Report safe navigation error; do not force transition |
| Missing execution key | Adapter may interpret as a new launch request | Define request contract clearly; do not rely solely on HTTP method |
| Old execution key no longer has a snapshot | Cannot restore old state | Guide user to current page / safe restart |
| Session expired | Repository or security context is gone | Re-authenticate, restore durable draft if present |
| Service timeout during resume | Outcome uncertain (succeeded or failed) | Check command status/idempotency before retrying |
| Two tabs submit together | Execution contention or stale key | Repository policy + transactions/unique constraints |
| View template fails on render | Execution may still exist while response fails | Log root cause, show safe error page |
| Snapshot fails to serialize | Repository cannot save execution | Shrink scoped data, use suitable DTOs |
| Subflow missing definition or outcome | Cannot continue to target state | Check registry and subflow contract |

### 15.1. `NoSuchFlowExecutionException`

When the repository cannot find a key to resume, Spring Web Flow may raise `NoSuchFlowExecutionException`. Handlers/adapters may apply default policies depending on version, including starting a fresh flow; the application must establish an explicit policy before deployment.

For simple wizards, restarting may be acceptable. For order creation/payments, **never automatically replay a `confirm` event on a new execution**: first determine whether the previous transaction was already recorded.

### 15.2. Friendly Recovery Paths

A flow can provide UX such as:

- "Your data entry session has expired" with a **Start Over** button.
- A **Resume Saved Draft** link if a database draft exists and the user is authorized.
- A **View Registration Result** page looked up by business ID after successful submission.
- Specific form error messages without needlessly wiping the draft when validation fails.

Never expose stack traces, raw execution keys, or internal session details to end users.

## 16. Testing the Pause/Resume Lifecycle Properly

This problem requires multiple testing layers because flow unit tests might pass while HTTP redirects or repository configuration are still broken.

### 16.1. Testing the Flow State Machine

Use the Spring Web Flow test support for your running version to:

1. Start `registration`, assert current state is `enterDetails`.
2. Verify the `registration` model was initialized.
3. Signal event `next` with valid form data; assert current state is `review`.
4. Signal event `back`; assert returning to `enterDetails` and model still retains proper data.
5. Signal `cancel`; assert flow ends at `cancelled`.
6. Signal `confirm` at `review`; assert service is invoked and flow ends at `finished`.
7. Signal an invalid event and verify the response follows contract.

The primary goal is verifying **which view the journey pauses at after each event**, not merely that XML parses cleanly.

Pseudocode example (not a framework-provided API):

```java
// Pseudocode: methods belonging to the project's test harness.
testHarness.startFlow("registration");
testHarness.assertCurrentState("enterDetails");

testHarness.bindForm("fullName", "An Nguyen");
testHarness.bindForm("email", "an@example.test");
testHarness.signalEvent("next");
testHarness.assertCurrentState("review");

testHarness.signalEvent("back");
testHarness.assertCurrentState("enterDetails");
```

These `testHarness` methods illustrate the scenario; in real tests, use `org.springframework.webflow.test` or version-compatible fixtures to create request contexts, launch flows, and signal events.

### 16.2. HTTP Integration Tests With Browser-Like Requests

| Scenario | What to verify |
| --- | --- |
| GET entry URL without execution key | Flow launches, first form renders |
| POST `next` with current key | Resumes right execution, binds/validates model |
| POST invalid form | Stays at `enterDetails`, shows messages, does not call service |
| POST `back` at `review` | Returns to input state, draft values preserved |
| POST `cancel` when form is invalid | Cancels cleanly thanks to `bind="false"` |
| Refresh after PRG | Does not re-send POST `next` automatically |
| Load old execution URL after snapshot eviction | Stale key handled cleanly |
| Two tabs sharing an execution | Consistent behavior per repository policy |
| Session timeout | Recovery UX shown, no leakage of other users' data |
| Retried POST `confirm` | Does not create two business outcomes |
| JSF/Ajax or fragment rendering if used | Response/update matches the view technology |
| Subflow `view-state` | Pauses/resumes the active flow session properly |

### 16.3. Testing Lifecycle Hooks and Side Effects

Mock services used in hooks to measure call counts:

- First entry to `choosePlan`: `prepareDefaults` runs via `on-entry`.
- Re-rendering the view: `availablePlans` may be called again in `on-render`.
- Viewing the page only: order-creation, payment, or email services **must not be called**.
- Leaving `choosePlan` via transition: `on-exit` runs per contract.
- Returning to `choosePlan`: `on-entry` may run again while model stays intact.

If the application runs business logic in `on-entry` or `on-exit`, also test retries/backtracking and enforce idempotency.

### 16.4. Observing Logs When Debugging

A useful debug log line should show:

```text
flowId=registration
execution=masked-key
stateBefore=enterDetails
event=next
binding=success
transition=enterDetails->review
stateAfter=review
result=paused
```

This is a **recommended log format**, not automatic framework output. Mask/restrict sensitive data. Never log raw CSRF tokens, passwords, session IDs, or full user payloads just to inspect flow execution.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Pausing holds a Java thread until the user clicks a button" | The request finishes; the execution is persisted to resume later |
| "Every state is a URL" | URLs typically identify the flow; state lives inside the execution |
| "Each request can execute only one state" | One request can pass through multiple action/decision states |
| "Clicking next guarantees moving to a new view" | Binding/validation or guards can keep the current view |
| "Browser Refresh always calls `refreshExecution`" | Depends on HTTP method, PRG, and adapter |
| "`flowScope` is a database" | Flow scope has execution lifetime, not durable persistence |
| "Since the view rendered, the execution cannot expire" | Session/repository can expire while the browser stays open |
| "Browser Back equals the `back` event" | Browser history and flow transitions are two distinct mechanisms |
| "`on-render` runs only once" | Re-render/Refresh/Ajax can invoke it again |
| "`viewScope` works in every `action-state`" | View scope is tied to the active `view-state` |
| "An execution key suffices to stop duplicate submits" | Business-layer idempotency/unique constraints are still needed |
| "`end-state` is a `view-state` waiting for another event" | `end-state` terminates the flow execution |
| "Subflows start a new HTTP request upon reaching a view" | Subflows run within the conversation; `view-state` remains the pause point |
| "If execution key is gone, we can just re-run `confirm`" | First check the business outcome to avoid duplicate records |

## 18. Implementation Checklist and Self-Practice Questions

Before implementing a multi-step flow:

1. Define the `view-state`s where the user must enter or inspect data.
2. Specify valid events at each state: `next`, `back`, `cancel`, `confirm`.
3. Attach models, binders, converters, and validators to appropriate `view-state`s.
4. Use appropriate scopes; store minimal serializable DTOs if the repository requires it.
5. Separate mutations/side effects from `on-render`; use clear actions/services.
6. Preserve the framework-provided form action URL with the current execution key.
7. Choose repository/snapshot and redirect policies aligned with Back/Refresh expectations.
8. Prepare UX for session timeouts, expired keys, invalid events, and service failures.
9. Enforce CSRF, authorization, transactions, and idempotency.
10. Test both the state machine and HTTP/Browser integration.

### Self-Practice Questions

1. Does "pausing at a `view-state`" hold an active servlet thread? Why or why not?
2. What are the differences among `FlowDefinition`, `FlowExecution`, `FlowExecutor`, and `FlowExecutionRepository`?
3. After a flow reaches `enterDetails`, what must the browser send for Web Flow to resume the right execution?
4. Why can event `next` cause the engine to re-render `enterDetails` instead of moving to `review`?
5. How do `on-entry` and `on-render` behave differently when the user hits Refresh?
6. When should data be stored in `viewScope` versus `flowScope`?
7. Why should `paymentService.charge(...)` never be called from `on-render`?
8. Is Browser Back equivalent to sending the `back` event?
9. When a `subflow-state` reaches a `view-state` inside a child flow, which execution pauses?
10. What issue does PRG help reduce, and why does it not replace idempotency?
11. Which errors should keep the current view and report validation issues, versus trigger session/exception handling?
12. If a user needs to resume a draft after one week, where should the data be stored?
13. Why is an `end-state` not a waiting continuation point?
14. What should you verify when a form carrying a stale execution key is submitted from another tab?

## References

- [Spring Web Flow — Reference Guide (3.0.x)](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
- [Spring Web Flow — FlowExecutor Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/executor/FlowExecutor.html)
- [Spring Web Flow — ViewState Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/engine/ViewState.html)
- [Spring Web Flow — FlowExecution Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/FlowExecution.html)
- [Spring Web Flow — FlowExecutionRepository Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html)
- [Spring Framework — Web MVC reference](https://docs.spring.io/spring-framework/reference/web/webmvc.html)

These examples illustrate **Web Flow's pause/resume lifecycle** within a Spring MVC application. When applying them to a real project, verify the API/XSD for your Spring Web Flow version, view resolver setup, repository, validation, security, and actual business services.
