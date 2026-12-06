# Responsibilities of Web Flow, Spring MVC, and the Business Layer

## 1. Why Separate Responsibilities?

A Spring application can contain many kinds of interactions: opening an information page, submitting a form, calling a REST API, executing a multi-step registration process, confirming an order, or calling an external service. If every navigation decision, form handler, and business rule is written inside controllers, controllers quickly become bloated with too many responsibilities.

**Spring Web Flow** helps model multi-step web journeys using **states**, **events**, **transitions**, and **subflows**. It manages the state of an interaction across multiple HTTP requests. **Spring MVC** receives requests, routes them to handlers, and integrates with views/HTTP. **The business layer** executes domain rules, validates data, manages transactions, and accesses external systems.

The three layers cooperate while answering three different questions:

- **Spring MVC:** Through which URL does this request enter the application, and which handler receives it?
- **Spring Web Flow:** Which step of the journey is the user currently on, is the current event valid, and which state should it transition to?
- **Business layer:** What must the domain actually do, does the data satisfy business rules, and should data changes commit?

> **Design principle:** Spring MVC manages the HTTP boundary and routing; Spring Web Flow manages the multi-step journey lifecycle; services/domain manage business logic. A flow can call services and ask MVC to render views, but flow XML should never become the place where all business rules are written.

This lesson belongs to the **Web Flow Map** chapter of the `SPRING_WEB_FLOW` module. The module teaches how to model multi-step journeys through states, events, transitions, and subflows, alongside form binding, validation, scope/session management, Spring MVC integration, testing, and error recovery. Therefore, understanding responsibility boundaries is foundational for choosing the right component for each task.

### Learning Objectives

After this lesson, you can:

1. Explain the roles of Spring MVC, Spring Web Flow, and the business layer.
2. Describe how a request flows through `DispatcherServlet`, `FlowHandlerMapping`, `FlowHandlerAdapter`, and `FlowExecutor`.
3. Distinguish between a flow definition, flow execution, HTTP session, and business transaction.
4. Choose when to use a standard controller versus when to use Web Flow.
5. Design flow XML that invokes services without embedding domain rules inside transitions.
6. Place binding/validation, scopes, security, transactions, and exception handling at the proper layers.
7. Test each layer and handle execution/session errors intentionally.

## 2. Overall Responsibility Map

```mermaid
flowchart TB
    U["Browser / Client"] --> HTTP["HTTP request"]
    HTTP --> MVC["Spring MVC: DispatcherServlet"]
    MVC --> ROUTE["HandlerMapping"]
    ROUTE -->|Flow URL| FHM["FlowHandlerMapping"]
    ROUTE -->|Controller URL| CTRL["@Controller / @RestController"]
    FHM --> FHA["FlowHandlerAdapter"]
    FHA --> EXEC["FlowExecutor"]
    EXEC --> DEF["FlowDefinition / State machine"]
    EXEC <--> REPO["FlowExecutionRepository"]
    DEF --> VIEW["View-state / ViewResolver"]
    DEF --> ACT["Action-state / Decision-state"]
    ACT --> SVC["Application service"]
    CTRL --> SVC
    SVC --> DOMAIN["Domain model / business rules"]
    SVC --> DATA["Repository / Database / External API"]
    VIEW --> U
```

The diagram shows the main paths:

- Requests to URLs managed by Web Flow are routed by MVC to the flow handler.
- Requests to regular endpoints are dispatched by MVC to controllers.
- Both flows and controllers can call the same application services.
- Services execute business logic and interact with repositories/databases or external systems.
- The flow executor uses the flow definition and execution repository to resume an already-started journey.

**Not every Spring MVC request goes through Web Flow.** Web Flow is an integration inside Spring MVC, not a mandatory layer for every URL.

## 3. Responsibilities of Spring MVC

Spring MVC is Spring's web framework, organizing HTTP request/response handling and connecting handlers with views or response bodies. In this architecture, MVC is responsible at **the web communication boundary**.

Tasks typically belonging to Spring MVC:

- Receiving requests through `DispatcherServlet`.
- Selecting handlers based on URL, HTTP method, and mapping conditions.
- Running controllers, handler adapters, and appropriate interceptors.
- Reading request parameters, headers, path variables, and bodies using MVC mechanisms.
- Connecting the view resolver with the view technology in use.
- Returning HTML, JSON, redirects, or HTTP statuses.
- Coordinating with filters/security, multipart handling, and servlet components.

Example of a standard controller:

```java
package com.example.web;

import com.example.registration.RegistrationService;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;

@Controller
@RequestMapping("/help")
public class HelpController {

    private final RegistrationService registrationService;

    public HelpController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @GetMapping
    public String showHelp(Model model) {
        model.addAttribute("topics", registrationService.helpTopics());
        return "help/index";
    }
}
```

The controller above handles a help page request and returns a logical view name. It does not need a flow execution because this interaction is single-page with no multi-step journey state to preserve.

A REST endpoint also belongs to Spring MVC:

```java
@RestController
@RequestMapping("/api/registrations")
class RegistrationApiController {

    private final RegistrationService registrationService;

    RegistrationApiController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @PostMapping
    RegistrationReceipt create(@RequestBody RegistrationCommand command) {
        return registrationService.register(command);
    }
}
```

The REST controller passes the request DTO to an application service and returns a response. There is no need to turn a REST request into a `view-state` merely because the application uses Web Flow elsewhere.

### 3.1. MVC Does Not Manage Wizard Journeys by Itself

Spring MVC can handle multiple endpoints:

```text
GET  /registration/details
POST /registration/details
GET  /registration/review
POST /registration/review
```

However, if you build a wizard manually with multiple controllers, the application has to manage the current step, draft data, step access control, back/refresh, session state, validation, and recovery when a user submits an old URL.

Spring Web Flow provides a state machine and execution model to manage those concerns centrally. MVC remains the layer that receives requests and sends responses; the flow handler is the integration point for MVC to hand requests off to Web Flow.

## 4. Responsibilities of Spring Web Flow

Spring Web Flow focuses on **conversation-oriented navigation**: a stateful journey spanning multiple HTTP requests.

Primary duties:

- Reading flow definitions registered in `FlowDefinitionRegistry`.
- Creating or resuming a `FlowExecution`.
- Tracking the current state, events, and transitions.
- Processing view-states, action-states, decision-states, subflow-states, and end-states.
- Coordinating form binding/validation with view-states.
- Managing flow variables and execution scopes.
- Persisting/restoring executions through `FlowExecutionRepository`.
- Generating view/flow URLs and coordinating rendering after events.
- Supporting testing of flows as state machines.

Flow example:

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
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="enterDetails" validate="false" />
        <transition on="confirm" to="saveRegistration" />
    </view-state>

    <action-state id="saveRegistration">
        <evaluate expression="registrationService.register(registration)"
                  result="flowScope.receipt" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

This flow describes the journey:

1. Display the `enterDetails` form.
2. Receive the `next` event, bind and validate data, and move to `review`.
3. Allow going back via `back`.
4. Receive `confirm` and call the service in `saveRegistration`.
5. If the action returns a success outcome, end at `completed`.

Web Flow decides **when to call** `registrationService.register(...)` along the journey. The service decides **whether the registration is valid and accepted**.

### 4.1. A Flow Definition Is Not a Flow Execution

| Concept | Meaning | Example |
| --- | --- | --- |
| `FlowDefinition` | Reusable description of states/transitions | `registration` definition |
| `FlowExecution` | A specific running instance of a definition | User A is at `review` |
| `FlowExecutor` | API coordinating launch/resume/refresh | Resume execution after POST |
| `FlowExecutionRepository` | Persists and restores execution/key/snapshots per config | Resume wizard on the next request |
| `FlowDefinitionRegistry` | Registers and looks up definitions by flow ID | ID `registration` |

Two users running `registration` at the same time have two separate flow executions, even though they share one definition. Data in one user's flow scope is not shared with another user just because they share the same flow ID.

## 5. Business Layer: Where Real Data and Actions Are Decided

The business layer typically includes:

- **Application service:** orchestrates use cases such as registration, ordering, and payment.
- **Domain model/domain service:** business rules and invariants.
- **Repository:** persists/reads business data.
- **Integration adapter:** communicates with payment gateways, email, CRM, or other services.
- **Transaction boundary:** defines the commit/rollback scope for a business operation.

Service example:

```java
package com.example.registration;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RegistrationService {

    private final RegistrationRepository repository;

    public RegistrationService(RegistrationRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public RegistrationReceipt register(RegistrationDraft draft) {
        validateBusinessRules(draft);

        Registration registration = Registration.from(draft);
        Registration saved = repository.save(registration);

        return new RegistrationReceipt(saved.getId());
    }

    private void validateBusinessRules(RegistrationDraft draft) {
        if (repository.existsByEmail(draft.getEmail())) {
            throw new DuplicateRegistrationException(draft.getEmail());
        }
    }
}
```

This is an illustrative example: repository classes, domain objects, DTOs, and exceptions must be defined by the application. The key point is that the service:

- Checks business rules, such as whether the email is already registered.
- Creates domain objects and persists data.
- Places the transaction at the write operation boundary.
- Returns results so the flow can decide the next UI step.

### 5.1. Do Not Put Domain Rules Into Flow XML

Do not turn the flow into a place for long expressions such as:

```xml
<!-- Do not embed extensive business rules into the flow definition. -->
<decision-state id="checkEligibility">
    <if test="registration.age >= 18
              and registration.country == 'VN'
              and registrationService.hasQuota(registration.email)
              and registration.creditScore > 650"
        then="review"
        else="rejected" />
</decision-state>
```

This configuration mixes multiple business policies, service calls, and navigation conditions. When rules change, XML is difficult to unit test and hard to reuse in REST, batch jobs, or another flow.

Instead, move evaluation into a service/domain operation:

```java
public enum Eligibility {
    APPROVED,
    NEEDS_REVIEW,
    REJECTED
}

@Service
public class EligibilityService {
    public Eligibility assess(RegistrationDraft draft) {
        // Centralize business policy here.
        // This example only illustrates where rules belong.
        return Eligibility.APPROVED;
    }
}
```

Then the flow merely coordinates the outcome:

```xml
<action-state id="assessEligibility">
    <evaluate expression="eligibilityService.assess(registration)" />
    <transition on="APPROVED" to="review" />
    <transition on="NEEDS_REVIEW" to="manualReview" />
    <transition on="REJECTED" to="rejected" />
</action-state>
```

A flow may still contain a simple condition like `registration.isBusinessCustomer()` to pick a page. However, important domain rules should have clear names, tests, and contracts in the business layer.

## 6. How Does a Request Travel from Spring MVC to Web Flow?

When Web Flow is integrated with Spring MVC, a flow request passes through the main components:

```mermaid
sequenceDiagram
    actor U as Browser
    participant D as DispatcherServlet
    participant M as FlowHandlerMapping
    participant A as FlowHandlerAdapter
    participant E as FlowExecutor
    participant R as FlowExecutionRepository
    participant S as Application Service
    U->>D: POST /registration + execution key + event
    D->>M: Find handler for request
    M-->>D: FlowHandler for registration
    D->>A: Forward request to adapter
    A->>E: resumeExecution(key, event)
    E->>R: Restore FlowExecution
    E->>E: Bind / validate / transition
    opt Action-state needs business logic
        E->>S: Call service method
        S-->>E: DTO or outcome
    end
    E->>R: Save updated execution if still active
    E-->>A: View/redirect/end result
    A-->>D: HTTP response
    D-->>U: HTML / redirect / response
```

### Role of Each Component

| Component | Responsibility |
| --- | --- |
| `DispatcherServlet` | Spring MVC entry point for HTTP requests |
| `FlowHandlerMapping` | Recognizes URLs and locates flow handlers using the flow registry |
| `FlowHandlerAdapter` | Translates request/response into Web Flow operations |
| `FlowExecutor` | Launches, resumes, or refreshes executions |
| `FlowDefinitionRegistry` | Provides definitions by flow ID |
| `FlowExecutionRepository` | Persists/restores executions per key and snapshot policy |
| `ViewResolver` | Resolves view templates when the flow requests rendering |
| Spring service | Executes use cases and business rules |

`FlowHandlerMapping` and `FlowHandlerAdapter` are two separate integration pieces: one **selects the handler**, and the other **executes the handler**. Do not confuse them with `FlowExecutor`, which orchestrates the state machine.

### 6.1. Minimal XML Configuration

An illustrative configuration:

```xml
<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows">
    <webflow:flow-location
        id="registration"
        path="/WEB-INF/flows/registration/registration-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

This snippet must live in a Spring bean context declaring the `webflow` namespace/schema. The application must also configure `DispatcherServlet`, a view resolver, and business beans. The `order` value must be chosen so flow mappings are checked before broad mappings that might catch the same URL; do not copy blindly when your application has custom routing.

### 6.2. Not Every State Is an MVC Handler

The `/registration` URL typically identifies the **flow ID**. States `enterDetails`, `review`, and `saveRegistration` are internal to the definition. When the user clicks a button, the request sends an execution key and an event so the engine continues from the current state.

Thus you do not need to write three separate controller methods just to go from entering info to reviewing and confirming. One flow handler serves the journey; the flow definition specifies state transitions.

## 7. Who Is Responsible for Form Binding and Validation?

Distinguish **UI input validation** from **business validation**.

### 7.1. View-State and Binding

A `view-state` can specify a model:

```xml
<view-state id="enterDetails"
            view="registration/details"
            model="registration">
    <binder>
        <binding property="fullName" required="true" />
        <binding property="email" required="true" />
    </binder>
    <transition on="next" to="review" />
</view-state>
```

Web Flow coordinates binding/conversion/validation with the view-state. When the user submits the `next` event:

1. Request parameters are bound onto the model per the binder.
2. Converters perform type conversion if needed.
3. Validation checks the data according to configuration.
4. If valid, the transition can execute.
5. If invalid, the flow typically stays on the view-state and renders errors for the user to fix.

`required="true"` is only part of field checking; it does not replace all constraints or domain rules. For example, whether an email is validly formatted requires appropriate converters/validators.

### 7.2. Spring MVC Binding and Web Flow Binding Are Related, Not Identical

An MVC controller can use `@ModelAttribute`, `@Valid`, and `BindingResult` to bind/validate a request handler. Web Flow has its own binder and lifecycle tied to the view-state, flow model, and execution.

Both can use Spring's converters/validators depending on configuration, yet you should not assume every flow request passes through a `@PostMapping` method using a controller's `BindingResult`. The flow adapter accepts the request, and Web Flow manages events/states.

### 7.3. Business Validation Belongs to Service/Domain

For example, whether an email already exists or whether a user is allowed to register for a service tier is a business rule. It must be checked in the service/domain before writing, even when the form validated cleanly.

Do not rely on hidden fields, JavaScript validation, or binders to protect data invariants. Users can bypass the UI and send HTTP requests directly.

## 8. Who Manages State and Data Across Multiple Requests?

Web Flow manages **journey state**, while the session is a servlet-layer session mechanism and the database is where durable business data lives. These three are not identical.

| Concept | Scope | Example |
| --- | --- | --- |
| HTTP session | User's session in the servlet container | Authentication/session attributes |
| Flow execution | One running flow instance | User A is at the review step |
| `flowScope` | Data within a flow session | Multi-step registration draft |
| `viewScope` | Data for the active view-state | Option list for the page |
| `requestScope` | Single request | Temporary value during processing |
| `flashScope` | Short-lived data per Web Flow mechanics | Post-action notification |
| `conversationScope` | Conversation that may span flows and subflows | Data shared across a large journey |

Flow variable example:

```xml
<var name="registration"
     class="com.example.registration.RegistrationDraft" />
```

The `registration` variable belongs to a specific execution. When the user moves from `enterDetails` to `review`, the data remains in flow scope while the execution stays active.

**Do not store connections, `EntityManager`, streams, or huge object graphs in flow scope.** The repository may need to serialize/snapshot executions. Keep only reasonably sized DTOs/drafts or reference IDs; data that must survive long-term should be saved through application services/databases.

## 9. Transactions Belong to Services, Never Spanning the Entire Wizard

A registration journey can last several minutes or longer:

```text
HTTP request 1: open form
   -> pause at enterDetails
   -> response returned to browser

HTTP request 2: user clicks next
   -> resume
   -> pause at review
   -> response returned to browser

HTTP request 3: user clicks confirm
   -> resume
   -> call RegistrationService.register()
   -> commit transaction
   -> end-state completed
```

**Do not open a database transaction from the moment the flow starts until the user confirms.** A user may close the browser, lose network connectivity, or leave the form open for hours. Holding a transaction/connection across that span causes locks, exhausts resources, and hurts scalability.

Place transactions on service methods performing well-bounded business operations:

```java
@Service
public class RegistrationService {

    @Transactional
    public RegistrationReceipt register(RegistrationCommand command) {
        // Verify invariants, write data, and commit/roll back
        // within one short transaction.
        return performRegistration(command);
    }
}
```

The flow only orchestrates **when to invoke** the service. The service is responsible for **transaction boundaries**. If a process needs long-lived business state, use a draft/status record, reservation, timeout, or saga/process manager per domain; never keep a database transaction open while waiting on a form.

### 9.1. Retries and Side Effects

A `confirm` event can be resent due to double-clicks, browser retries, multiple tabs, or stale snapshots. PRG helps reduce form resubmission after Refresh, yet does not guarantee exactly-once execution.

For order-creation or payment operations:

- Generate an operation/idempotency key at the application layer.
- Persist command results and apply an appropriate unique constraint.
- Forward the idempotency key to payment providers if their API supports it.
- Use a transactional outbox or deduplication mechanism for emails/events outside the database.
- If a response is lost, query command status before executing again.

Never use the flow execution key as a default idempotency key; execution keys serve state restoration, not durable business identification.

## 10. Security: Who Checks Permissions and Where?

Spring Security typically lives in the filter/security chain and can combine with method security in services. Web Flow orchestrates state, yet **does not replace authorization**.

| Need | Appropriate place to handle |
| --- | --- |
| User authentication | Spring Security / identity provider |
| Protecting flow entry-point URLs | HTTP security rules |
| Checking business operation permissions | Service/domain authorization |
| Protecting POST requests | CSRF protection per config |
| Checking permissions on a specific record | Service/repository based on principal and resource |
| Showing/hiding buttons in UI | May aid UX, does not replace server checks |

For example, an `editProfile` flow might display only the logged-in user's profile, yet `profileService.update(userId, command)` must still verify that the caller has permission to update that user ID.

Never treat a flow ID or execution key as a secret sufficient to grant access. Users can alter request parameters; the server must verify permissions on every sensitive operation.

## 11. Exceptions and Recovery: Separating Layers Properly

Different kinds of errors require different handling:

| Error type | Primary detection/responsibility | Handling approach |
| --- | --- | --- |
| Missing field or wrong type in form | View-state binding/conversion/validation | Keep form, display messages |
| Domain rule unsatisfied | Service/domain | Return business outcome or validation result |
| Database error inside transaction | Repository/service | Roll back, log, and handle exception |
| Payment timeout | Integration service | Query status, retry with idempotency |
| No transition for event | Flow definition/execution | Reject event, check state and request |
| Expired execution key | Execution repository/handler | Notify session expired, recover safely |
| Missing view template | MVC view resolution | Fix view ID/resolver or error page |
| Unauthorized user | Security/service authorization | Deny access without leaking data |

**Exceptions do not automatically become an `error` event.** If a service throws an exception, you need an explicit exception handler or action contract. An `on="error"` transition only fits when the action actually emits that outcome as configured.

### 11.1. Never Blindly Restart a Business Operation

If an old execution key no longer exists, the handler may return an error or apply a policy to launch a new flow depending on configuration. For an input form, starting over may be acceptable. For payment/order operations, first check the database/provider to see whether the prior command already succeeded.

The flow recovers UI state; services and the database preserve business correctness.

## 12. When to Use a Controller, When to Use Web Flow?

Web Flow is not needed for every page. The choice depends on **the length and statefulness of the journey**, not merely the number of URLs.

| Situation | Spring MVC controller | Spring Web Flow |
| --- | --- | --- |
| Static/simple info page | Suitable | Usually unnecessary |
| JSON REST API | Suitable | Usually unsuitable |
| Single-screen CRUD | Suitable | Likely too heavy |
| Simple one-submit form | Suitable | Not necessary |
| Multi-step wizard with Back/Cancel | Possible manually, must manage state | Very suitable |
| Process keeping a draft across requests | Possible via session/service | Suitable if journey needs a state machine |
| Process branching by selections | Controller can handle | Decision/action/subflow expresses it clearer |
| Reusable multi-step sub-process | Complex to organize manually | Built-in subflow support |
| Background work lasting hours/days | Do not hold HTTP requests | Web Flow also does not replace durable job/workflow engines |

### 12.1. Use a Controller for Simple Interactions

Example of updating a preference:

```java
@PostMapping("/preferences")
public String updatePreferences(
        @Valid @ModelAttribute PreferencesForm form,
        BindingResult bindingResult) {

    if (bindingResult.hasErrors()) {
        return "preferences/edit";
    }

    preferencesService.update(form);
    return "redirect:/preferences";
}
```

One request, one form model, one update operation, and a redirect. No flow is needed just to manage two states.

### 12.2. Use Web Flow When the Journey Truly Has Multiple Steps

Onboarding example:

- Step 1: enter personal details.
- Step 2: choose a service plan.
- Step 3: verify information.
- Step 4: review.
- Step 5: confirm.
- Branches allow going back, canceling, requesting additional input, or passing through subflows.

A flow definition clearly expresses the state machine, and the execution repository restores the journey across requests. Services still handle business logic at each step.

### 12.3. Combining Controllers and Flows in the Same Application

One application can use:

```text
GET /home                 -> HomeController
GET /help                 -> HelpController
GET /api/accounts         -> RestController
GET /registration         -> Web Flow: registration
GET /checkout             -> Web Flow: checkout
GET /receipts/{id}        -> ReceiptController
```

Controllers serve standalone pages/endpoints and result lookup views. Web Flow manages wizards. Both can call shared application services, rather than duplicating the same business rules in two places.

## 13. Subflow: How Does Web Flow Break Down a Journey?

When a large process has a reusable sub-process, Web Flow supports `subflow-state`. For example, `checkout` needs a shipping address; `registration` also needs address verification.

Parent flow:

```xml
<subflow-state id="collectAddress" subflow="address">
    <input name="customerId" value="flowScope.customerId" />
    <transition on="addressSaved" to="review" />
    <transition on="cancelled" to="enterDetails" />
</subflow-state>
```

The `address` child flow runs the address entry/selection steps and ends with outcome `addressSaved` or `cancelled`. The parent flow receives the outcome and follows the corresponding transition.

Division of responsibilities:

- **Parent flow:** orchestrates the overarching journey and decides when to invoke the address flow.
- **Subflow:** owns the states of the address step and returns an outcome.
- **Service:** validates/persists the actual address, enforces permissions and transactions.
- **Spring MVC:** receives HTTP requests for the active conversation.

A subflow is not a separate request/controller for each step. It is a child flow session inside Web Flow's conversation.

## 14. Project Structure and Code Organization

A reference layout:

```text
src/main/java/
└── com/example/
    ├── config/
    │   └── WebFlowConfig.java
    ├── web/
    │   ├── HelpController.java
    │   └── ReceiptController.java
    ├── registration/
    │   ├── RegistrationService.java
    │   ├── RegistrationDraft.java
    │   ├── Registration.java
    │   └── RegistrationRepository.java
    └── checkout/
        ├── CheckoutService.java
        ├── CheckoutDraft.java
        └── OrderRepository.java

src/main/webapp/WEB-INF/
├── flows/
│   ├── registration/
│   │   ├── registration-flow.xml
│   │   ├── details.jsp
│   │   └── review.jsp
│   └── checkout/
│       ├── checkout-flow.xml
│       └── review.jsp
└── views/
    ├── help/
    └── receipts/
```

Some organizational rules:

- Place flow XML close to the views it coordinates for maintainability.
- Keep form/draft models simple and suitable for execution storage.
- Keep services in business packages; do not put logic into controllers or XML.
- Use repositories for persistence; never access the database directly from views.
- Use DTOs/commands for data crossing the web-to-service boundary.
- Keep flow/MVC configuration in a config package.
- If multiple flows share a service, let that service hold the shared domain rules.

You do not have to follow this exact directory layout. What matters are clear dependency boundaries and never letting views/XML invoke persistence implementations directly.

## 15. Testing by Responsibility

No single test proves the entire architecture is sound. Split testing by layer:

### 15.1. Service/Domain Tests

Verify business rules independently of Web Flow:

- Registration succeeds with valid data.
- Rejects an already-existing email.
- Transaction rolls back when the repository fails.
- Authorization prevents updating resources the user does not own.
- Repeated calls with the same idempotency key do not create duplicate records.

Service tests do not need to construct HTTP requests or flow executions.

### 15.2. Flow Definition/Execution Tests

Verify the state machine:

- Launching the flow enters the initial state.
- The `next` event transitions to the right state when data is valid.
- Validation failures keep the user on the view-state.
- `back`/`cancel` events follow their transitions.
- Action-states invoke services with expected arguments.
- Decision-states choose the right branch.
- Subflows return outcomes handled properly by the parent.
- End-states terminate the execution.

Mock services let you test outcomes without requiring a real database for every case.

### 15.3. Spring MVC Integration Tests

Verify HTTP components:

- Flow URLs are recognized by `FlowHandlerMapping`.
- Controller URLs still reach the right controllers.
- `FlowHandlerAdapter` uses the configured `FlowExecutor`.
- Form actions preserve the current execution key.
- POST/redirect/GET behaves as configured.
- View resolver locates templates.
- CSRF, session timeout, and exception mappings behave properly.

### 15.4. End-to-End Tests

Use a browser or HTTP client to simulate a real journey:

1. Open the flow.
2. Submit invalid data and verify error messages.
3. Correct the data and advance.
4. Go back, change a field, and verify the updated result.
5. Confirm and inspect the business record.
6. Refresh/back or resubmit to verify no duplicate record is created.
7. Let the session expire and verify the recovery page.
8. Attempt to access a resource as an unauthorized user.

### Quick Classification Table

| Test | Primary focus | What to prove |
| --- | --- | --- |
| Domain/service unit test | Business layer | Rules and transactions |
| Flow execution test | Web Flow | States/events/transitions |
| MVC integration test | Spring MVC + Web Flow | Routing, adapter, views |
| Repository test | Persistence | Saving/restoring executions and data |
| Browser E2E | Whole application | Real user journey |

## 16. Common Architectural Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing every wizard step as controller methods | Duplicated navigation logic, manual session management | Use a flow definition when the journey is complex enough |
| Using Web Flow for simple REST APIs | Unnecessary complexity | Use a Spring MVC REST controller |
| Embedding long domain rules in XML | Hard to test/reuse | Move into services/domain |
| Letting controllers access multiple repositories directly | Controllers know too much business logic | Call an application service |
| Holding a transaction open while the user fills forms | Long-held locks/resources, poor scalability | Short transactions inside service methods |
| Storing `EntityManager`/connections in `flowScope` | Serialization and lifecycle failures | Store DTOs/IDs, open transactions per service call |
| Using execution keys as authorization | Data leaks if permission checks are incomplete | Verify principal and permissions in services/security |
| Thinking UI validation is enough | Direct requests can bypass the UI | Enforce invariants in services |
| Calling payment inside `on-render` | Refresh/re-render can charge repeatedly | Explicit, idempotent actions |
| Assuming exceptions automatically become `error` events | Transitions do not run as expected | Explicit exception handlers / outcome contracts |
| Not testing handler mapping order | Flow URLs intercepted by another controller | Verify MVC mappings and order |
| Using flow scope as a database | Drafts lost when session/execution expires | Durable business persistence |

## 17. Selection and Implementation Workflow

When starting a new feature:

1. **Describe the user journey.** How many steps, events, branches, subflows, and end points?
2. **Choose the HTTP entry point.** Simple pages/APIs use controllers; stateful multi-step wizards use flows.
3. **Design the flow definition.** Place view-states, action-states, decision-states, subflow-states, and end-states.
4. **Define models/scopes.** Which data is view-only, flow-wide, or must be saved to the database?
5. **Design service contracts.** Each action calls a clear use case and returns a meaningful DTO/outcome.
6. **Set transaction boundaries.** Never stretch transactions across pause time; commit per business operation.
7. **Place validation/security.** Validate forms in view-states and check invariants/authorization in services.
8. **Design recovery.** Handle stale executions, session timeouts, retries, and idempotent side effects.
9. **Test each layer.** Domain, flow execution, MVC integration, persistence, and end-to-end.
10. **Observe in production.** Safely log flow ID, state, event, and correlation ID; measure service latency and repository errors.

### Self-Practice Questions

1. In what order do Spring MVC and Spring Web Flow participate in a single request?
2. How does `FlowHandlerMapping` differ from `FlowHandlerAdapter`?
3. Do `FlowExecutor` and `FlowExecutionRepository` share the same responsibility?
4. Why can a flow definition be shared while two users must have separate executions?
5. Should the "email already exists" rule live in the binder, flow XML, or service? Why?
6. Can a flow call the same service as a REST controller?
7. Why should a database transaction not be kept open while an execution pauses at a view-state?
8. How does `flowScope` differ from the HTTP session and the database?
9. When a service throws an exception, why can you not expect an `on="error"` transition to run by default?
10. Does an execution key replace authorization or an idempotency key?
11. When should you use a subflow instead of copying several states into the parent flow?
12. What are the benefits of modeling a wizard with Back/Cancel, validation, and multiple branches using Web Flow?
13. Which tests prove the state machine is correct, and which tests prove HTTP routing is correct?
14. If a user refreshes after confirming, what must the service do to avoid creating duplicate records?

## References

- [Spring Web Flow 3.0.2 Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/)
- [Spring Web Flow 3.0.2 — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_spring_mvc_integration)
- [Spring Web Flow 3.0.2 — Flow Executor](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_flow_executor)
- [Spring Web Flow 3.0.2 — Flow Registry](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_flow_registry_options)
- [Spring Web Flow 3.0.2 — Flow Execution Lifecycle](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_flow_execution_lifecycle)
- [Spring Framework Reference — Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html)
- [Spring Framework Reference — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/)

These examples focus on separating responsibilities in a Spring Web Flow application integrated with Spring MVC. When applying them to a project, verify your framework version, view technology, security configuration, repository implementation, and actual business rules.
