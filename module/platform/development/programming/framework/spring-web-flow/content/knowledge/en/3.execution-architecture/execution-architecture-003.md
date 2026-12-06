# FlowExecutor as the Entry Point for Launching and Resuming Flows

## 1. What Role Does FlowExecutor Play in the Execution Architecture?

Spring Web Flow helps build multi-step web journeys using **state**s, **event**s, **transition**s, and **subflow**s. Instead of making a Spring MVC controller branch manually between an input page, a review page, a confirmation page, and back paths, the application declares the journey's steps in a **flow definition**. The engine is responsible for interpreting that definition for each interaction.

**`FlowExecutor`** is the high-level entry point to **launch, resume, and refresh the presentation of a flow execution**. It is the interface between execution requests from the web layer and Web Flow's internal objects, including flow definitions, executions, and the execution storage/restoration mechanism.

For example, with a course enrollment journey:

1. The user opens the URL `/enrollment`: the application asks `FlowExecutor` to start an execution of the flow with ID `enrollment`.
2. The engine enters the `enterDetails` state, renders the form, and **pauses** at the view to wait for the next action.
3. The user sends the `next` event along with form data: the application asks `FlowExecutor` to resume the corresponding execution.
4. The engine performs binding, validation, and transitions to `review`; an execution key continues to be used to identify the run when the user sends the next request.
5. The `confirm` event can trigger a business action and end the execution, or return to the view with an error message.

> **Separating three concepts:** `FlowDefinition` is a reusable journey description; `FlowExecution` is a specific run with a user's state and data; `FlowExecutor` is the service coordinating operations on that run. `FlowExecutor` does not replace the database, session, or enrollment business logic.

This lesson belongs to the **Execution Architecture** chapter of the `SPRING_WEB_FLOW` module. It focuses on the path from an HTTP request to a flow execution, the high-level executor API, execution identification/storage, form binding and validation, Spring MVC integration, testing, and handling resume failures.

## 2. Component Map: Definition, Executor, and Repository

```mermaid
flowchart TD
    B["Browser"] -->|"GET /enrollment or submit event"| MVC["Spring MVC DispatcherServlet"]
    MVC --> MAP["FlowHandlerMapping"]
    MAP --> ADAPTER["FlowHandlerAdapter"]
    ADAPTER -->|"launch / resume / refresh"| EXEC["FlowExecutor"]
    EXEC -->|"look up flowId"| REG["FlowDefinitionRegistry"]
    REG --> DEF["FlowDefinition: states, events, transitions"]
    EXEC <-->|"load, lock, save, remove"| REPO["FlowExecutionRepository"]
    REPO <--> STORE["Storage: session / snapshots / other configuration"]
    EXEC --> RUN["FlowExecution"]
    DEF --> RUN
    RUN --> RENDER["View / ExternalContext"]
    RENDER --> B
```

| Component | Responsibility | Should Not Be Confused With |
| --- | --- | --- |
| `FlowDefinitionRegistry` | Look up definitions by flow ID, e.g., `enrollment` | The place holding individual users' form state |
| `FlowDefinition` | Declare states, transitions, actions, and subflows | A specific running session |
| `FlowExecutor` | Provide operations to launch, resume, and refresh executions | A business-logic controller |
| `FlowExecution` | Track current state, scopes, and events of a single run | A singleton shared by everyone |
| `FlowExecutionRepository` | Save/restore executions, manage keys, and handle locking/snapshot mechanisms depending on configuration | The definition registry |
| `ExternalContext` | Communicate with the external environment: request, response, session, principal... | The entire state machine |
| `FlowHandlerMapping` | Recognize URLs that can be handled by a flow | The flow execution engine |
| `FlowHandlerAdapter` | Translate HTTP requests into executor calls and handle results | State/transition definitions |

The map above illustrates **responsibility relationships**, not the exact call schedule of every method. Additional internal components collaborate during launch/resume, and the handler/adapter may return a redirect rather than rendering directly.

### Why Do We Need FlowExecutor?

Without a coordination layer, every controller easily ends up doing everything: determining the current step, looking up session data, checking events, binding/validating forms, branching on success or error, managing back/forward navigation, and cleaning up state afterward.

With Web Flow, controllers do not have to repeat that navigation boilerplate. `FlowExecutor` handles the **execution lifecycle** according to the definition, while actions/services execute actual business logic. This separation of responsibilities is especially valuable when a journey has many branches, back navigation, subflows, form data preserved across multiple requests, or error recovery scenarios.

## 3. Three Core Operations of the FlowExecutor API

The `org.springframework.webflow.executor.FlowExecutor` interface provides the core methods. In common Spring Web Flow versions, the contract has this form:

```java
FlowExecutionResult launchExecution(
    String flowId,
    MutableAttributeMap<?> input,
    ExternalContext context
);

FlowExecutionResult resumeExecution(
    String flowExecutionKey,
    String eventId,
    ExternalContext context
);

FlowExecutionResult refreshExecution(
    String flowExecutionKey,
    ExternalContext context
);
```

The snippet above omits `throws` clauses and packages to highlight parameter roles. When integrating directly, check the exact signatures in the Javadoc for your project's version.

| Operation | Core Inputs | Meaning | Example |
| --- | --- | --- | --- |
| `launchExecution(...)` | Flow ID, input attributes, external context | Create and start a new run | Open the `enrollment` wizard |
| `resumeExecution(...)` | Execution key, event ID, external context | Restore a paused run and fire an event | User submits `next` |
| `refreshExecution(...)` | Execution key, external context | Restore and re-display the current state without firing a new navigation event | Refresh the current view |
| `FlowExecutionResult` | Result after each operation | Indicates whether the execution remains paused or has ended, along with appropriate data/key | Adapter decides render/redirect |

A common point of confusion: `flowId` and `flowExecutionKey` do not mean the same thing.

- `flowId="enrollment"` points to a registered **journey type**.
- `flowExecutionKey` points to **a specific execution** to resume. The key can change across saves/snapshots, so clients must use the current key provided by the server.
- `eventId="next"` is the user's **action signal** at the current state. The event does not itself contain the structure of the entire journey.

### 3.1. launchExecution: Starting a New Execution

On launch:

1. The executor looks up the flow definition by `flowId` in the registry.
2. It creates an execution and passes initial input attributes if provided.
3. The engine initializes flow variables, enters the start state, and executes any necessary actions/transitions.
4. If it reaches a `view-state`, the execution **pauses** to render and wait for the next request; the repository is used to save the state with an appropriate key.
5. If the flow ends immediately, the result is completion rather than a paused key to resume.

Example:

```text
Request: GET /enrollment
flowId: enrollment
input: { source: "campaign-2026" }

New flow execution:
  enterDetails (view-state)
  └─ render form, pause, save execution
```

Input attributes differ from form binding: inputs provide data **at launch time** according to the flow's input contract; binding occurs when the user submits a form in a `view-state`. Do not trust client-supplied input if it contains values affecting permissions or payment amounts.

### 3.2. resumeExecution: Resuming on an Event

On resume, the executor uses the **execution key** to find and restore the run, then passes `eventId` into the engine. The engine determines whether the event is valid in the current state, processes actions, performs binding/validation if needed, and then applies the transition.

```text
Request: POST /enrollment?execution=<current-key>
Form fields: email, startDate
Event: next

Resume key -> state enterDetails -> bind -> validate
    ├─ invalid: stay at enterDetails, report form errors
    └─ valid: transition -> review -> render -> pause
```

An event ID like `next` does not guarantee a successful transition by itself. Actual behavior depends on the active state, declared transitions, validation/binding, actions, and exception handlers.

### 3.3. refreshExecution: Re-Displaying an Execution

`refreshExecution` reloads the execution by key and produces a result representing the current state, **without intentionally firing a navigation event such as `next`**. It is useful when you want to re-render the execution instead of resubmitting an action. Exact behavior depends on the flow state and HTTP integration in use.

**Note on browser refresh:** Pressing Reload in the browser does not automatically mean the application calls `refreshExecution`. The browser might repeat a GET or ask to resubmit a POST. The adapter/flow URL handler, redirect strategy, and request parameters determine the actual call. You should test reload, back, and multi-tab behavior explicitly.

## 4. Lifecycle of a FlowExecution

```mermaid
stateDiagram-v2
    [*] --> Launch: launchExecution(flowId)
    Launch --> Actions: initialize flow
    Actions --> Paused: enter view-state
    Actions --> Ended: end immediately
    Paused --> Resume: resumeExecution(key, eventId)
    Paused --> Refreshed: refreshExecution(key)
    Refreshed --> Paused: re-render view
    Resume --> Actions: bind, validate, transition, actions
    Resume --> Paused: binding/validation error or stay on view
    Actions --> Paused: next view-state
    Actions --> Ended: end-state
    Ended --> [*]: return outcome, clean up execution
```

Typical scenarios:

| Scenario | Is Execution Still Active? | What Happens |
| --- | --- | --- |
| Open a new flow and stop at a form | Yes | Execution pauses; a valid key is required to resume |
| Submit a malformed form | Usually yes | Binding fails; current view is re-rendered |
| Press `back` inside the flow | Yes, if a valid transition exists | Engine switches states per definition; scope data is retained according to rules |
| Flow reaches `end-state` | Cannot be resumed with old key | Adapter handles outcome/end view/redirect per configuration |
| Missing/expired key or repository lost snapshot | Cannot resume via that key | Need an error/restart strategy or recovery from business data |
| Multiple tabs using different keys/snapshots | Depends on repository and lock/snapshot policy | May hit stale keys or conflicts; requires testing |

In the state machine, a `subflow-state` activates a child flow while remaining within the context of the top-level execution. Entering a subflow does not by default correspond to an independent HTTP launch.

## 5. Integrating FlowExecutor into Spring MVC

Spring MVC normally does not call `FlowExecutor` directly from individual `@GetMapping`/`@PostMapping` methods for an entire wizard. Instead, two integration adapters are used:

- `FlowHandlerMapping` checks whether the requested URL points to a flow ID in the registry.
- `FlowHandlerAdapter` accepts matching requests, translates them into launch, resume, or refresh operations, creates an `ExternalContext`, and turns `FlowExecutionResult` into an HTTP response.

Java configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class EnrollmentFlowConfiguration
        extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation(
                        "/WEB-INF/flows/enrollment/enrollment-flow.xml",
                        "enrollment")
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
        mapping.setOrder(0);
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

This is an illustrative configuration for Spring Web Flow APIs used with Spring MVC. A real application also requires `DispatcherServlet`, view resolvers, XML resources, converters, validators, and compatible Spring Web Flow/Spring Framework versions.

### 5.1. URL, Execution Key, and Event Parameters

A common communication pattern:

```text
Start:
GET /enrollment

Resume:
POST /enrollment?execution=<server-issued-key>
Content-Type: application/x-www-form-urlencoded

email=student@example.org
startDate=2026-12-05
_eventId=next
```

Some forms use submit button names like `_eventId_next` instead of a hidden input `_eventId=next`. Event/key extraction follows the adapter/URL handler convention and can be customized. Do not treat `execution=e1s1` or any hardcoded key as permanent; real keys are issued by the server.

In the example above:

- The `/enrollment` path identifies the **flow ID**.
- The `execution` parameter identifies the **existing execution**.
- The `_eventId` parameter or `_eventId_next` button name supplies the **event**.
- Form fields provide data for the binder to update the model in the corresponding view-state.

If a new request carries no execution key according to the application's rules, the adapter may treat it as a new launch; if it carries a key that is no longer valid, the resume operation may fail. Do not infer from HTTP method GET/POST alone whether an execution is definitely new or existing.

### 5.2. ExternalContext Connects the Engine to the Web Environment

`org.springframework.webflow.context.ExternalContext` abstracts the environment outside the engine. Depending on the implementation, it can provide request parameters, request/session/application maps, the security principal, and response interaction capabilities.

`FlowHandlerAdapter` bridges Servlet requests/responses with the appropriate `ExternalContext`. As a result, flow definitions and `FlowExecutor` do not need to construct `HttpServletRequest`/`HttpServletResponse` manually for most processing flows.

When running unit/integration tests without a browser, the test framework can supply a mock external context. This allows verifying state transitions and events without depending entirely on a UI.

## 6. Course Enrollment Journey Example

Suppose the business requirement is: enter details, review, confirm or go back; upon successful confirmation, call the enrollment service. An illustrative flow XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft" class="com.example.enrollment.EnrollmentDraft" />

    <view-state id="enterDetails"
                view="enrollment/form"
                model="draft">
        <binder>
            <binding property="email" required="true" />
            <binding property="startDate" required="true" />
        </binder>

        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="enrollment/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="saveRegistration" />
    </view-state>

    <action-state id="saveRegistration">
        <evaluate expression="enrollmentService.register(draft)" />
        <transition on="success" to="finished" />
        <transition on="error" to="review" />
    </action-state>

    <end-state id="finished" />
    <end-state id="cancelled" />
</flow>
```

Assume `EnrollmentDraft` is a JavaBean with `email` and `startDate` properties, the conversion service can parse dates, the view resolver recognizes the logical view IDs, and the Spring context has an `enrollmentService` bean. In practice, the `register` action should have proper error/idempotency handling; `success`/`error` outcomes must match the action's return value or exception handling. This example does not implement payment, authorization, or persistence itself.

Corresponding sequence:

1. **Launch:** `FlowExecutor.launchExecution("enrollment", …)` uses the `enrollment` definition, creates `draft`, and stops at `enterDetails`.
2. **Resume with `next`:** the binder receives `email` and `startDate`. If conversion or validation fails, the user stays on `enterDetails`; if successful, it transitions to `review`.
3. **Resume with `back`:** returns from `review` to `enterDetails` per the transition; the `draft` model stays intact for the flow lifecycle.
4. **Resume with `confirm`:** transitions to `saveRegistration`; calls `enrollmentService.register(draft)`. A success outcome ends at `finished`, while a business error returns to `review` per the transition.
5. **End:** the executor result indicates the flow has ended; the UI/adapter selects the appropriate response. The client cannot continue the old execution using the ended flow's key.

### 6.1. Where Do Binding and Validation Take Place?

`FlowExecutor` is only the coordination gateway; binding/validation is handled by the engine and view-state/binder/validator during resume.

Example:

```text
POST startDate=abc, _eventId=next
    -> resumeExecution(key, "next", context)
    -> bind startDate to LocalDate
    -> conversion fails
    -> display enterDetails + errors

POST startDate=2026-12-05, _eventId=next
    -> resumeExecution(...)
    -> conversion succeeds
    -> model validation
    -> transition to review if valid
```

Do not assume that a call to `resumeExecution` always changes state: it may simply re-render the same view because the data is invalid.

A `cancel` transition often needs `bind="false"` to skip binding when the user wants to cancel, especially if the form currently contains malformed input. A `back` transition can also use `validate="false"` when requirements allow going back without being blocked by the current step's constraints.

## 7. FlowExecutionRepository and the Meaning of the Execution Key

Most web applications need to maintain state across multiple HTTP requests: users take seconds or minutes to read, fill out forms, and submit the next step. HTTP is stateless, so Web Flow provides **`FlowExecutionRepository`** to manage the execution lifecycle between requests.

Depending on configuration, the repository and its supporting classes can:

- Save executions and issue keys/continuation keys.
- Restore the execution corresponding to a submitted key.
- Manage locking mechanisms to limit concurrent access to the same execution.
- Store snapshots to support back/forward navigation or restoration within configured limits.
- Remove executions once they have ended or are no longer retained.

Do not treat the key as business data that can be self-generated from `flowId` or user IDs. The key is a token managed by Web Flow's execution repository/URL handler mechanism; client code should use the current value placed in links/forms by the framework.

### 7.1. Two Common Models: Session and Continuation

| Aspect | Session-Bound Repository | Continuation/Snapshot-Supporting Repository |
| --- | --- | --- |
| Primary state location | Server-side session or related session infrastructure | Snapshots/continuations managed by the repository |
| Resume | Uses key together with a valid session | Uses key/snapshot per repository policy |
| Back/forward | Can be affected by mutations to current state | Can restore prior snapshots within allowed limits |
| Limits | Timeouts, number of executions in session | Number of executions, number of snapshots, serialization/memory |
| What to test | Session timeout, parallel tabs | Stale keys, going back to old keys, concurrency, and storage resources |

Repository configuration determines the details, so do not assume **every** project allows reusing old keys or restoring infinite states from browser history.

In the XML namespace, you can configure the repository for the flow executor:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        path="/WEB-INF/flows/enrollment/enrollment-flow.xml"
        id="enrollment" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="10" />
</webflow:flow-executor>
```

These parameters are **execution/snapshot storage limits**, not the maximum number of steps in a flow. Check the schema of your Web Flow version; factory/repository organization can vary between versions.

### 7.2. Scope Is Not Synonymous with HTTP Session

| Scope | Typical Lifecycle | Example |
| --- | --- | --- |
| `requestScope` | A single flow-processing request | Temporary info created during the request |
| `flashScope` | Short-lived data across one transition/render per Web Flow rules | "Just saved" notification |
| `viewScope` | Within the active view-state | UI state belonging only to the current page |
| `flowScope` | Within the current flow | Wizard `draft`, data used across multiple steps |
| `conversationScope` | Across the flow and subflows within the same conversation | An object coordinating multiple child flows |

Lifecycle and serialization details depend on Web Flow/repository, but the rule is that **per-execution data must not live in a shared singleton Spring bean**. Use the appropriate scope so User A never sees User B's draft data.

### 7.3. Parallel Tabs and Execution Locking

Suppose a user opens two tabs on the same flow and submits `confirm` almost simultaneously. The system must account for two layers of issues:

1. **Execution consistency:** repository/locking/snapshots decide whether two requests with the same key are processed sequentially, rejected due to a stale key, or cause a conflict. Do not rely on the assumption that any key can always be reused.
2. **Business correctness:** even if the engine locks executions well, the `register(...)` service still needs transactions, permission checks, and duplicate-action prevention via business ID/idempotency key. Another request, another tab, or a network retry can still reach the service.

The flow coordination mechanism **does not replace** database unique constraints and transactions.

## 8. Resuming with Subflows

An `enrollment` flow can invoke a child flow `selectSchedule`:

```xml
<subflow-state id="chooseSchedule" subflow="selectSchedule">
    <transition on="scheduleSelected" to="review" />
    <transition on="cancelled" to="enterDetails" />
</subflow-state>
```

The engine resolves the child definition via the registry and manages entering/exiting the subflow inside the execution. When the subflow ends with outcome `scheduleSelected`, the parent's transition is triggered.

Therefore, **a single resume of the root execution can traverse multiple states and even complete a subflow**, rather than one request changing strictly one state. The HTTP execution key still represents that top-level interaction with the flow according to the configured mechanism.

Data passed into/out of a subflow should be clearly defined using `<input>`/`<output>` and appropriate scopes. The registry only finds the subflow definition; the executor manages the execution; model binding between parent and child still requires careful design.

## 9. Error Handling and Recovery When Resume Fails

Failures here come in many forms; seeing the same error page does not mean the same root cause.

| Scenario | Possible Consequence | Appropriate Handling |
| --- | --- | --- |
| `flowId` not found | Launch fails because definition is missing | Check registry, ID, resource, and MVC mapping |
| XML/bean/flow definition cannot be built | Launch or lookup error | Read root stack trace, fix resource, expressions, beans |
| Missing/invalid `execution key` | Cannot find execution to resume | Session-expired page; provide a link to start over |
| Session expired | Snapshot/session object is gone | Require re-authentication or start a new wizard |
| User sends an event with no valid transition | State/event error or rejection per configuration | Check active state, event ID, transition conditions |
| Invalid binding/validation | Stays on view and shows errors; execution usually remains | Provide actionable messages, preserve valid inputs |
| Business service throws exception | Flow may abort or handle via exception/transition | Catch at appropriate layer; roll back and inform clearly |
| Two-tab/stale continuation | Request resumes old key or evicted snapshot | Check snapshot/lock policy, guide user to reload/restart |
| Browser resubmits `confirm` action | Risk of executing business logic twice | Appropriate redirect, idempotency, and database constraints |

### 9.1. Expired Key Case

```mermaid
flowchart TD
    A["User POST _eventId=next"] --> B["FlowExecutor.resumeExecution"]
    B --> C{"Repository finds execution key?"}
    C -->|"Yes"| D["Restore execution"]
    D --> E["Bind / validate / transition"]
    E --> F["Render view or end flow"]
    C -->|"No"| G["Resume error / execution does not exist"]
    G --> H["Notify session expired"]
    H --> I["Allow restarting from entry flow"]
```

Exception names may vary by scenario/version (such as `NoSuchFlowExecutionException` when an execution is not found, or snapshot restoration errors). The web layer should have tested exception handling: return an appropriate status/navigation path, avoid exposing stack traces, and never silently turn a failed POST into **a new launch that re-executes the action**.

For critical wizards, save a **business draft** in the database through a properly authorized service if users need to resume after a session timeout; `flowScope` is not a permanent draft storage solution.

### 9.2. Validation Is Not an "Exception Requiring Restart"

Form errors are normal situations: for example, a user enters an invalid date, blank email, or violates a constraint. After resume, the engine can remain on the same `view-state`, display binding/validation messages, and issue the corresponding key. Do not delete the execution or send the user back to step one just because validation failed.

### 9.3. When HTTP Redirects Occur

Web Flow and Spring MVC can use redirects between requests, especially to avoid POST resubmission and ensure the right state is displayed. Let `FlowHandlerAdapter` and Web Flow's redirect/view strategy coordinate the result; do not manually concatenate execution keys onto URLs in every controller.

An ended flow can return an outcome so the handler decides the target page/redirect. At completion, the old key is no longer a valid resume contract. If the user reloads the old URL, the application should lead to a business status page or appropriate entry point instead of relying on an ended execution.

## 10. Relationship to Security and Business Data

**An execution key is not proof of authorization.** Even if keys are hard to guess, the flow must still verify identity/access permissions when operating on orders, records, or sensitive resources. Never accept a user-modified business ID without checking ownership.

**CSRF still matters.** Web Flow involves form POSTs and events; keep Spring Security CSRF configuration aligned with the views/forms in use. Do not think that having an execution key lets you skip CSRF tokens.

**Never trust client input.** `flowId`, events, form fields, and input parameters can all be manipulated by users. Validate models in the appropriate states, enforce business rules in services, and do not use hidden form fields to assert permissions.

**Prevent side-effecting actions from running multiple times.** If `confirm` creates an order, charges money, or sends an email, the service should have transactions, idempotency, or unique constraints. The flow engine reduces navigation confusion, but it does not guarantee exactly-once execution for all business operations under network retries.

**Limit data stored in scopes.** Avoid putting large file uploads, connections, entity managers, or non-serializable objects into flow scope if the execution repository uses serialization/snapshots. Keep only needed data and verify the requirements of your repository implementation.

## 11. Testing by Layer

### 11.1. Registry and Executor Wiring Contract Test

First verify that the flow ID can be looked up and the executor bean is wired properly:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;

@SpringJUnitWebConfig(classes = EnrollmentFlowConfiguration.class)
class EnrollmentFlowWiringTest {

    @Autowired
    private FlowDefinitionRegistry registry;

    @Autowired
    private FlowExecutor executor;

    @Test
    void flowCanBeFoundAndExecutorIsAvailable() {
        assertNotNull(executor);
        assertTrue(registry.containsFlowDefinition("enrollment"));
        assertEquals("enrollment",
                registry.getFlowDefinition("enrollment").getId());
    }
}
```

This is a wiring test; it does not prove that `launchExecution` and `resumeExecution` behave correctly. The test needs to run in a web application context able to load `/WEB-INF/flows/...` resources and related beans.

### 11.2. Execution Lifecycle Tests

Use Spring Web Flow testing support (such as version-compatible test fixtures from `org.springframework.webflow.test`) to verify key paths:

1. **Valid launch:** the `enrollment` flow starts at `enterDetails`, and the `draft` model is initialized.
2. **Valid data submit:** the `next` event after binding/validation transitions to `review`.
3. **Invalid data submit:** stays on `enterDetails`, shows error messages, and does not call the enrollment service.
4. **Go back:** the `back` event from `review` returns to `enterDetails` and preserves `draft` values properly.
5. **Confirm:** the `confirm` event calls the service once per business intent, then reaches `finished`.
6. **Service error:** error outcome or exception handler keeps a recoverable state without creating a half-baked registration.

### 11.3. HTTP and Repository Integration Tests

After state-machine tests, add tests running through the MVC handler and repository to catch issues unit tests miss:

| Scenario | What to Observe |
| --- | --- |
| `GET /enrollment` | Handler mapping selects flow, first view renders |
| POST event with current key | Resumes correct execution; form data is bound |
| POST missing key | Application handles clearly according to adapter rules |
| POST nonexistent key | Shows session-expired/restart message, not technical stack trace in UI |
| Reload/back after a step | Behavior matches snapshot/redirect policy |
| Two tabs and consecutive submits | Business correctness is not violated |
| Session timeout | No crash/no data leak, clear path to return |
| Form violates constraints | Preserves input and shows appropriate error messages |

For real requests/responses and repositories, use a Spring MVC test setup matching your project. Tests for expired keys should proactively simulate expiration/missing snapshots using test utilities rather than waiting on real long timeouts.

## 12. Implementation Checklist and Common Pitfalls

A practical implementation workflow:

1. **Define stable flow IDs** (e.g., `enrollment`) and register resources accurately in `FlowDefinitionRegistry`.
2. **Configure `FlowExecutor`** from the registry, choosing the appropriate repository and execution/snapshot limits.
3. **Integrate Spring MVC** with `FlowHandlerMapping` and `FlowHandlerAdapter`; ensure no conflicts with existing request mappings.
4. **Define states/events/transitions** in XML, including back/cancel/error paths and subflows if any.
5. **Configure binding and validation** matching models, conversion service, forms, and individual transitions.
6. **Manage data by scope**; move drafts that must survive long-term or carry business value to an appropriate service/persistence layer.
7. **Design error recovery** for expired keys, lost sessions, retries, double submits, and concurrent tabs.
8. **Test launch/resume/refresh at every level**: definition, state machine, and HTTP integration.

| Misconception | Correct Understanding |
| --- | --- |
| "`FlowExecutor` is the user's execution" | The executor is the coordination gateway; each `FlowExecution` holds its own state/data |
| "Every POST is a new launch" | A request can resume an execution using a key and event |
| "`flowId` is the key to resume the flow" | Definition ID and execution key serve different roles |
| "Submitting an event always changes state" | Binding, validation, guards/conditions, or actions may keep the same view |
| "A valid key is enough for security" | You still need session/user authorization, CSRF, and input validation |
| "The repository keeps forms forever" | Snapshots/sessions have limits and timeouts; use separate persistence for long-lived drafts |
| "Browser refresh is identical to `refreshExecution`" | Inspect actual requests and adapter/redirect behavior |
| "The flow engine automatically prevents double charges" | You need idempotency and transactions at the business layer |

### Self-Check Questions

1. When should `launchExecution` be called, and when should `resumeExecution` be called? How do the identifier keys they take differ?
2. A flow is at `review`. The `back` event is sent via POST with the execution key; which component decides the next state?
3. Why can `resumeExecution` return the same `enterDetails` view even after receiving the `next` event?
4. How does the role of `FlowExecutionRepository` differ from `FlowDefinitionRegistry`?
5. What happens if a user submits a form carrying an expired execution key? How should the application handle it?
6. Does enabling more snapshots guarantee the registration service only runs once when a user double-submits?
7. Why are an event ID and execution key not enough to replace CSRF protection and authorization?
8. If you want users to resume a draft after one week, should you store data in `flowScope` or build business persistence? Why?

## References

- [Spring Web Flow — Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
- [Spring Web Flow — FlowExecutor Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/executor/FlowExecutor.html)
- [Spring Web Flow — FlowExecutionResult Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/executor/FlowExecutionResult.html)
- [Spring Web Flow — FlowExecutionRepository Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html)
- [Spring Web Flow — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_spring_mvc_integration)

Configuration snippets and examples are meant to clarify execution mechanics. When applying them to a real codebase, check the Spring Web Flow, Spring Framework, Servlet API, and Bean Validation versions, along with the execution key format, redirects, and repository used by your application.
