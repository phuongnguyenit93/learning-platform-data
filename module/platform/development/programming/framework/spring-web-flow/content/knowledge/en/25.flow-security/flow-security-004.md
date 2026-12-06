# Attaching SecurityFlowExecutionListener to FlowExecutor

> **Chapter:** Flow Security  
> **Module:** SPRING_WEB_FLOW  
> **Objective:** Configure `SecurityFlowExecutionListener` so Spring Web Flow enforces security constraints declared on flows/states; distinguish HTTP authentication from permission checks during flow execution; coordinate Spring Security, Spring MVC, form binding, sessions, transactions, and test unauthorized access scenarios.

## 1. The Problem: Why Does a Flow Still Need Protection If the URL Is Protected?

A booking management application uses Spring Web Flow to build a journey:

~~~text
chooseSlot → contact → review → submitBooking → completed
                    ↘ cancel → cancelled
~~~

The application requires:

- Only logged-in users with `ROLE_CUSTOMER` may execute the booking flow.
- A separate admin flow is restricted to `ROLE_SUPPORT`.
- When a user loses permissions between two HTTP requests, the next operation must not automatically bypass checks.
- Even if the client fabricates a `confirm` event or reuses an old execution key, the service must never create an unauthorized booking.

Spring Security can protect HTTP requests by URL. However, Spring Web Flow also carries its own **state machine** comprising flow executions, view-states, events, transitions, and subflows. A single flow endpoint can serve many states; URL matching alone usually **cannot express permissions for individual states**.

**`SecurityFlowExecutionListener`** is the integration point between Spring Security's authorization system and Spring Web Flow's **flow execution lifecycle**. When properly registered, the listener helps enforce security metadata declared via `<secured>` at points supported by the Web Flow version, such as flows and states.

However, responsibilities must be separated from the start:

| Layer | What Does It Protect? | Example |
| --- | --- | --- |
| Spring Security filter chain | HTTP requests, authentication, session, CSRF | Require login before accessing `/booking` |
| `SecurityFlowExecutionListener` | Permission metadata on flows/states in Web Flow | Prevent users lacking `ROLE_CUSTOMER` from entering the booking flow |
| Flow definition | Valid paths between states and events | `confirm` only has a transition from `review` |
| Domain service | Object-level permissions, business conditions, transactions | Prevent booking on someone else's behalf; verify slot availability |
| Database | Durable invariants and duplicate-write prevention | Unique constraints, optimistic locking/idempotency |

No single layer completely replaces the others. **Attaching the listener is one policy enforcement layer of Web Flow**, not a single bean that enables all security features at once.

## 2. What Is SecurityFlowExecutionListener?

In Spring Web Flow versions supporting traditional Spring Security integration, the class commonly used is:

~~~java
org.springframework.webflow.security.SecurityFlowExecutionListener
~~~

It is a **flow execution** listener. Rather than creating bookings, writing to the database, or deciding target views itself, it participates in checking security constraints when the framework executes flows/states according to the contract of the version in use.

Related concepts:

- **`FlowExecutor`:** central entry point for launching and resuming flow executions.
- **`FlowExecutionListener`:** mechanism for receiving callbacks about an execution's lifecycle.
- **`SecurityFlowExecutionListener`:** specialized listener integrating permission checks from `<secured>` metadata.
- **`<secured>`:** XML element declaring the authorities/roles required for a flow or state.
- **Spring Security `Authentication`:** the principal and granted authorities of the current user.

### 2.1. The Listener Is Not an `action-state`

An action inside a flow can produce events:

~~~xml
<action-state id="submitBooking">
    <evaluate expression="bookingAction.submit(requestContext)"/>
    <transition on="booked" to="completed"/>
    <transition on="slotUnavailable" to="chooseSlot"/>
</action-state>
~~~

The security listener does not return events like `booked`, `slotUnavailable`, or `accessDenied` for the flow to navigate in the same way. When permission checks fail, it intervenes via the corresponding security/exception handling mechanism; **a `<transition on="error">` does not automatically catch authorization errors**.

**Actions handle business logic; the security listener enforces access metadata.** Both mechanisms may run within the same request, but their roles must not be confused.

## 3. Prerequisites Before Configuring the Listener

For the configuration to be meaningful, the application needs:

1. Spring Web Flow integrated with Spring MVC or a web environment capable of launching/resuming flows.
2. A `FlowRegistry` registering the flow definitions.
3. A `FlowExecutor` referencing the right registry.
4. Spring Security active on the corresponding flow requests.
5. Users/principals with real granted authorities, such as `ROLE_CUSTOMER`.
6. A compatible combination of **Spring Web Flow and Spring Security** versions.

**Important note on versions:** the XML examples below illustrate mechanisms common in Spring Web Flow 2.x. Newer Spring Framework/Spring Security versions may differ in APIs, packages, namespaces, or compatibility. Before deploying to production, verify the `SecurityFlowExecutionListener` class, XSD schemas, dependencies, and listener registration syntax against your application's actual versions; do not assume every Spring Boot setup auto-configures this listener.

### 3.1. FlowExecutor and FlowRegistry Are Separate Components

`FlowRegistry` answers the question: "Which flow ID corresponds to which flow definition?"

`FlowExecutor` answers the question: "How is an execution started/resumed, how are events received, and how are state transitions performed?"

The listener must be attached to the **executor actually handling HTTP requests**, not merely declared as an unused bean.

~~~mermaid
flowchart TD
    U["HTTP request /booking"] --> F["Spring Security filter chain"]
    F --> M["Spring MVC FlowHandlerAdapter"]
    M --> E["FlowExecutor"]
    E --> R["FlowRegistry"]
    E --> L["SecurityFlowExecutionListener"]
    L --> S["Authentication / authorities from Spring Security"]
    R --> X["booking-flow.xml with secured metadata"]
    E --> A["Flow actions and transitions"]
    A --> D["Domain service"]
~~~

The diagram shows that Web Flow-level and service-level authorization mechanisms exist **in parallel**, rather than one step replacing all others.

## 4. Step 1: Create a Spring Bean for SecurityFlowExecutionListener

In Spring XML configuration, you can declare the bean:

~~~xml
<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener"/>
~~~

Essentially:

- `id` is the name referenced by the executor configuration.
- `class` is Web Flow's listener implementation.
- The bean is created by the Spring container and must reside in a context visible to the executor configuration.

**Declaring the bean alone is not enough:** Spring cannot infer that every bean implementing a listener interface should be attached to `FlowExecutor`. An explicit registration step is required.

### 4.1. Dependencies Must Be Compatible

Do not assume `spring-security-web` alone is sufficient. Identify the Spring Web Flow module containing the security listener class and related dependencies for **the version you are using**.

If your IDE reports that `org.springframework.webflow.security.SecurityFlowExecutionListener` cannot be found, verify your dependencies/versions rather than creating a dummy class with the same name to mask the error. This lesson focuses on configuration and architecture; exact version selection must match your project's current build.

## 5. Step 2: Attach the Listener to the Right FlowExecutor

A typical configuration using the `webflow` namespace:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           http://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/webflow-config
           http://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <!-- Example assumes bean flowRegistry is already configured elsewhere. -->
    <bean id="securityFlowExecutionListener"
          class="org.springframework.webflow.security.SecurityFlowExecutionListener"/>

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry">
        <webflow:flow-execution-listeners>
            <webflow:listener ref="securityFlowExecutionListener"/>
        </webflow:flow-execution-listeners>
    </webflow:flow-executor>
</beans>
~~~

Three things to verify:

1. `ref="securityFlowExecutionListener"` matches the declared bean name.
2. `flow-registry="flowRegistry"` points to the actual registry.
3. `flowExecutor` is **the exact executor used by Spring MVC's `FlowHandlerAdapter`**.

If the application has multiple executors, registering the listener on one executor does not automatically protect flows handled by other executors.

### 5.1. Mistake: Creating the Bean but Forgetting to Register It

~~~xml
<!-- Not enough to activate Web Flow callbacks. -->
<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener"/>
~~~

Spring can instantiate this bean normally and the application starts without configuration errors, yet if the listener is not wired into the executor, `<secured>` metadata may **never be enforced as intended**.

**Test with an unauthorized account** rather than merely verifying that the Spring context starts cleanly.

### 5.2. If the Project Uses Java Configuration

Do not assume `@Component` alone suffices. With programmatic configuration, use the `FlowExecutor`/listener loader APIs provided by **your Web Flow version**. Whether configured in XML or Java, the verification goal is identical: the executor handling requests has the security listener registered and receives the corresponding callbacks.

## 6. Step 3: Declare `<secured>` Metadata in the Flow

The listener needs a **policy** to evaluate. An appointment booking example for customers:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="chooseSlot">

    <!-- Require authority for the booking flow. -->
    <secured attributes="ROLE_CUSTOMER"/>

    <var name="booking" class="com.example.booking.BookingDraft"/>

    <view-state id="chooseSlot" view="booking/choose-slot" model="booking">
        <binder>
            <binding property="slotId" required="true"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="chooseSlot" bind="false"/>
        <transition on="confirm" to="submitBooking" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="submitBooking">
        <evaluate expression="bookingAction.submit(requestContext)"/>
        <transition on="booked" to="completed"/>
        <transition on="slotUnavailable" to="chooseSlot"/>
    </action-state>

    <end-state id="completed" view="booking/completed"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
~~~

In this example:

- `<secured attributes="ROLE_CUSTOMER"/>` is **flow permission metadata**, not a navigation button.
- `<view-state>` accepts input and routes events through transitions.
- `<action-state>` invokes the service after user confirmation.
- The listener registered on the executor enforces permission checks according to the Web Flow version's lifecycle/contract.

**Do not treat the existence of a `confirm` event as proof that the user is authorized to book.** Clients can craft event requests manually; the service must still verify authentication, resource permissions, and business invariants.

### 6.1. Authorities Must Match Spring Security Data

In the example, `ROLE_CUSTOMER` represents the **granted authority** required by the configured policy. Verify that authentication genuinely carries that authority.

Do not confuse:

~~~text
Role display name: "Customer"
Authority in Spring Security: "ROLE_CUSTOMER"
Web Flow metadata: attributes="ROLE_CUSTOMER"
~~~

Do not expect the listener to translate localized role names or automatically prepend `ROLE_` in every configuration. Methods like `hasRole("CUSTOMER")` in Spring Security have their own prefixing rules; `<secured attributes="...">` metadata does not necessarily use the same SpEL `hasRole` syntax. Check the exact authorization mechanism of your running version stack.

## 7. Protecting Individual States

Some flows only require permissions at a sensitive step, or require additional permissions for certain states. Example of an internal flow for the support team:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="searchBooking" view="support/search">
        <secured attributes="ROLE_SUPPORT"/>
        <transition on="next" to="inspectBooking"/>
    </view-state>

    <view-state id="inspectBooking" view="support/inspect">
        <secured attributes="ROLE_SUPPORT"/>
        <transition on="close" to="finished"/>
    </view-state>

    <end-state id="finished" view="support/done"/>
</flow>
~~~

This example illustrates security metadata on a **state**. If the entire flow belongs to `ROLE_SUPPORT`, declaring it at the **flow** level is usually easier to audit. Do not protect only one state while other states in the same flow can still expose sensitive data.

### 7.1. How Do Flow-Level and State-Level Rules Combine?

If metadata is declared on both the flow and a state, you must know **which permission policy is checked at each milestone** and how the framework combines them. Do not assume a state role "overrides" the entire flow role, or vice versa, without verifying your version.

A clear approach:

- Customer flow: requires `ROLE_CUSTOMER` for the entire journey.
- Support flow: requires `ROLE_SUPPORT` for the entire journey.
- Operations requiring fine-grained permission by booking ID: the **service** checks object-level permissions at read/write time.

If a state is restricted to administrators only, model that policy explicitly and test the case where **a user has the flow role but lacks the state role**.

## 8. When Does SecurityFlowExecutionListener Perform Checks?

The listener operates through the flow execution lifecycle, not after every Java line in a service. Checks related to flow/state metadata typically align with flow session startup and state entry according to the callback contract.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant SEC as Spring Security
    participant MVC as Spring MVC
    participant FE as FlowExecutor
    participant L as SecurityFlowExecutionListener
    participant S as BookingService

    U->>B: Open /booking
    B->>SEC: GET /booking
    SEC->>SEC: Authenticate / HTTP checks
    SEC->>MVC: Forward valid request
    MVC->>FE: start booking flow
    FE->>L: Lifecycle callback per API
    L->>SEC: Check Authentication / authorities
    SEC-->>L: Has ROLE_CUSTOMER
    FE-->>B: Render chooseSlot

    U->>B: Click Confirm on review
    B->>SEC: POST event=confirm + execution key + CSRF
    SEC->>MVC: Valid request
    MVC->>FE: resume execution
    FE->>L: Lifecycle callback if triggered
    FE->>S: Call business action/service
    S->>S: Re-check permissions and conditions
    S-->>FE: Business result
    FE-->>B: View/redirect per transition
~~~

The diagram illustrates **layers of responsibility**; it does not guarantee exact callback ordering in a specific version. To know precisely when the listener checks flows/states, consult your library's API and write integration tests with your real configuration.

### 8.1. Do Not Assume the Listener Re-Checks Every Service Invocation

A flow can sit at `review` for several minutes. Meanwhile, user permissions may be revoked or the session may change. If a subsequent request resumes the execution at an already-entered state, do not assume every state-entry callback will automatically re-run **before every write action**.

Therefore, `BookingService.reserveOnce(...)` must check current permissions and booking/slot ownership independently of whether the listener allowed entering the flow earlier.

**The listener is navigation control at the flow layer; the service protects operations with durable side effects.**

## 9. Connecting with the Spring Security Filter Chain and Spring MVC

Configuring the listener **does not automatically enable authentication**. Spring Security must be integrated at the HTTP layer to handle login, sessions, `SecurityContext`, CSRF, and request rules.

A responsibility breakdown:

~~~text
HTTP request
  -> Spring Security filter chain
       -> Authentication
       -> CSRF check for protected requests
       -> Endpoint access control
  -> Spring MVC / FlowHandlerMapping, FlowHandlerAdapter
  -> FlowExecutor
       -> SecurityFlowExecutionListener checks flow/state metadata
       -> flow execution / state / event / transition
  -> Action
       -> Domain service checks object permissions and transaction
~~~

An example desired policy, written as **configuration pseudocode** to avoid tying to a single Spring Security version's DSL:

~~~text
permit GET /login and static resources
require authenticated for /booking/**
require ROLE_SUPPORT for /support/**
enable CSRF protection for form POST
configure login/session/exception handling
~~~

This is not copy-paste security configuration code for a project. Path rules must match **actual `FlowHandlerMapping` endpoints**, which do not necessarily match the folder name containing the flow XML.

### 9.1. Why Protecting Only the URL Is Insufficient

Suppose `/booking` is a single URL for `chooseSlot`, `review`, and `submitBooking`. A URL rule can require the user to be logged in, yet cannot express that a certain administrative state requires an additional authority.

`<secured>` metadata and the listener check **flow/state units**. However, accessing a specific resource—such as "is customer A allowed to view booking #42?"—must be verified in the **service** or domain policy using the actual ID and principal.

## 10. How Should the System Respond When Permissions Are Missing?

Scenarios to distinguish:

| Scenario | Interpretation | Target Response |
| --- | --- | --- |
| Unauthenticated user accesses role-restricted flow | Authentication missing or invalid | Redirect to login per filter/entry point policy |
| Logged in but missing `ROLE_CUSTOMER` | Insufficient authority for flow | Deny access; show appropriate permission message |
| Has flow permission but lacks permission on booking ID | Denied at service/policy | Do not leak data or perform changes |
| Missing/invalid CSRF token on POST | Request fails CSRF filter | Reject request before or at HTTP layer |
| Expired execution key | Execution lifecycle error, not necessarily role error | Inform user cannot continue, guide to restart |
| Session logged out mid-flow | Authentication changed | Require re-authentication, do not arbitrarily continue write task |

**Do not hardcode every case as HTTP 401 or 403** without verifying integration behavior. Spring Security and handlers may redirect to login, return 401/403, or route to an error page depending on request type, exception handling, and configuration.

### 10.1. Do Not Turn Access Denied into a Business Outcome

This is an anti-pattern:

~~~java
try {
    bookingService.reserveOnce(draft);
    return new Event(this, "booked");
} catch (Exception ex) {
    return new Event(this, "slotUnavailable");
}
~~~

If `reserveOnce` throws an exception due to missing permissions, a broken service, or a bug, the action falsely claims the slot is unavailable. In particular, **never catch security exceptions and emit `success` or `retry`**.

Instead, the service should return business outcomes only when conditions are genuinely evaluated (such as `SLOT_UNAVAILABLE`). Security and technical errors follow dedicated handling mechanisms, with logs that do not expose sensitive data.

## 11. Difference Between `<secured>` and Events/Transitions

Spring Web Flow still requires defining navigation paths:

~~~xml
<view-state id="review" view="booking/review">
    <transition on="edit" to="chooseSlot" bind="false"/>
    <transition on="confirm" to="submitBooking" bind="false"/>
</view-state>
~~~

The metadata:

~~~xml
<secured attributes="ROLE_CUSTOMER"/>
~~~

does not by itself:

- Render the Submit button.
- Declare the transition for the `confirm` event.
- Validate the form or bind `slotId`.
- Protect POST requests against CSRF.
- Check whether the slot is still available.
- Guarantee the booking is created only once.

**Security metadata determines who may enter the protected unit; the flow definition determines navigation paths; the service determines whether a write command is valid and safe.**

### 11.1. Client Events Are Untrusted

Users can tamper with `_eventId=confirm` in HTTP requests. If the flow is in `chooseSlot` and lacks a `confirm` transition, the request should not jump straight to `submitBooking`.

Yet even if navigation rules block invalid events, a valid request from `review` still needs the service to verify permissions and business conditions. Flow-level protection is not a cryptographic anti-tampering mechanism for events.

## 12. Sessions, Execution Keys, and Stale Snapshots

A flow execution pauses between HTTP requests. The browser holds the execution key issued by Web Flow to resume. Depending on the repository, users may use Back/Forward to visit an old page or resubmit a form from a prior snapshot.

~~~mermaid
flowchart TD
    A["Login, start flow"] --> B["Snapshot: chooseSlot"]
    B --> C["Snapshot: review"]
    C --> D["Logout or role revoked"]
    D --> E["Browser Back: old page still shown"]
    E --> F["POST confirm with old execution key"]
    F --> G["Spring Security checks request/session"]
    G --> H["Web Flow restores execution if still valid"]
    H --> I["Listener checks metadata at applicable milestone"]
    I --> J["Service re-checks permission before writing"]
~~~

An old page displayed in the browser **does not prove permissions are still valid**. Browser cache can display HTML without hitting the server; upon submission, current checks must run.

### 12.1. An Execution Key Is Not an Access Token

Do not treat an execution key as a bearer token sufficient to call services, nor use it as proof of booking ownership. Someone possessing an execution key does not automatically gain permission to read or modify business resources.

You should protect:

- Active authentication and session validity.
- CSRF on state-changing requests.
- Flow/state metadata where used.
- Resource ID permissions in the service.
- Idempotency of write commands.

### 12.2. Do Not Hold a Database Transaction Across Multiple Requests

Users may pause on the review screen for minutes. Never open a database transaction at `chooseSlot` and keep it open until `completed`. Only open short transactions in the service when performing business work, and verify permissions at that moment.

## 13. Subflows and Access Control

The booking flow can invoke a `verifyContact` subflow:

~~~xml
<subflow-state id="verifyContact" subflow="verifyContact">
    <input name="email" value="flowScope.booking.email"/>
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="chooseSlot"/>
</subflow-state>
~~~

The subflow has its own session lifecycle within the conversation and can carry its own `<secured>` metadata. Check:

1. Does the parent flow require an appropriate role?
2. Does the subflow have independent or additional permission metadata?
3. Is the listener registered on the executor handling both parent and subflows?
4. When the subflow ends, does the parent flow re-check sensitive conditions before writing?

**Do not assume parent flow permissions automatically replace subflow permissions, or vice versa.** If a subflow is reused across multiple workflows, define its contract and permissions explicitly.

### 13.1. A `verified` Result Does Not Replace Authorization

A phone-verification subflow may return outcome `verified`, yet that does not prove the user has permission to create a booking for another customer. Distinguish:

- **Contact verification:** OTP code matched.
- **Identity authentication:** principal established by Spring Security.
- **Authorization:** principal is allowed to create/edit the requested booking.

A subflow outcome only resolves the specific concern it was designed to verify.

## 14. Business Object Permissions: Why the Listener Is Not Enough

Suppose both An and Binh hold `ROLE_CUSTOMER`. An guesses Binh's appointment ID and sends a request to reschedule it.

The listener can confirm An is a customer, but cannot infer whether An owns Binh's booking solely from `ROLE_CUSTOMER` metadata.

The service must enforce permissions based on principal and resource:

~~~java
// Example business method; types are application-defined.
@Transactional
public BookingResult changeSlot(
        String bookingId, String newSlotId, String currentUserId) {

    Booking booking = bookingRepository.findById(bookingId)
            .orElseThrow(() -> new ResourceNotFoundException());

    if (!booking.getOwnerId().equals(currentUserId)) {
        throw new AccessDeniedException("Not allowed");
    }

    // Check slot, booking status, version/transaction constraints.
    // Modify the resource only after permission is verified.
    return bookingDomainService.changeSlot(booking, newSlotId);
}
~~~

This snippet **illustrates the authorization boundary**, not a complete implementation. `Booking`, repositories, exceptions, and services belong to the application. Import the right `AccessDeniedException` for your Spring Security version; also determine how to resolve `currentUserId` securely from the **server-side** security principal rather than trusting a browser-submitted `ownerId` hidden field.

### 14.1. Using Method Security When Appropriate

Another option is protecting services with a method security mechanism compatible with your Spring Security version, such as `@PreAuthorize` when method security is enabled and appropriate policies exist.

However, annotations only work if configured properly in Spring, methods are called through the right proxy/interceptor, and resource-level checks are genuinely enforced. Enabling the Web Flow listener **does not automatically enable method security**.

## 15. Registering Multiple Listeners on the Same Executor

An application may need both security and observability:

~~~xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener"/>
        <webflow:listener ref="flowMetricsListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
~~~

`flowMetricsListener` is an application-created observability listener. It can count state entries, errors, or flow duration, but should not alter authorities, call write services, or decide action outcomes.

### 15.1. Do Not Rely on Listener Ordering to Protect Transactions

If a metrics listener logs first and the security listener denies afterward, logs may still record the callback milestone. That is not a security flaw. Conversely, never design business logic such that "listener A must run before listener B in order to allow database writes."

Callback ordering and listener ordering depend on the Web Flow version's contract/implementation; business invariants must live in clear flow action/service/security boundaries.

### 15.2. Failing Listeners Must Be Tested

If a metrics listener throws an exception or the metrics backend disconnects, the flow can be disrupted. Non-critical observability listeners should be designed so auxiliary failures do not break availability, per operational policy. **Never weaken the security listener just to "avoid errors."**

## 16. Flow Permission Test Matrix

Use at least four principals:

- `anonymous`: unauthenticated.
- `customer`: holds `ROLE_CUSTOMER`.
- `support`: holds `ROLE_SUPPORT`.
- `other`: logged in, holding neither of the two roles above.

For the customer flow with `<secured attributes="ROLE_CUSTOMER"/>`:

| User | Start Booking Flow | Expected Result |
| --- | --- | --- |
| Anonymous | GET `/booking` | Prompted for login or denied per HTTP security |
| Customer | GET `/booking` | Allowed to enter `chooseSlot` |
| Support-only | GET `/booking` | Denied if lacking `ROLE_CUSTOMER` |
| Other | GET `/booking` | Denied |

For the support flow with `ROLE_SUPPORT`, test both **support allowed** and **customer denied**.

### 16.1. Test That the Listener Is Actually Attached

Do not only test:

~~~text
Spring context starts successfully
~~~

Instead, test:

~~~text
Given a flow with secured ROLE_CUSTOMER
And a Spring Security principal without ROLE_CUSTOMER
When FlowExecutor starts that flow
Then access is denied by the configured integration
And the protected view/action is not executed
~~~

**The pseudocode above describes expected outcomes**, not verbatim runnable Java APIs. Use the Web Flow test infrastructure, security context, and servlet integration matching your version.

If an unauthorized test user can still enter the flow, inspect listener wiring, flow registry, `<secured>` metadata, and Spring Security `Authentication`; do not jump to tweaking URL matchers alone.

### 16.2. Separately Test Entering Protected States

~~~text
Given a flow with a protected support state
And an authenticated principal missing ROLE_SUPPORT
When a legal transition attempts to enter the protected state
Then state access is denied
And no business action requiring support privilege occurs
~~~

Also test an authorized account actually entering the state. If you only test denials, an overly strict configuration that denies everyone might pass unnoticed.

## 17. Testing Sessions, CSRF, and Stale Requests

You must test beyond "right role at startup."

| Scenario | What to Verify |
| --- | --- |
| Form POST missing/wrong CSRF token | Rejected per Spring Security policy |
| Entered flow then logged out | Next request executes no unauthorized writes |
| Role revoked between steps | Service checks latest permissions at write time |
| Browser Back shows cached page | Old UI may appear; server still enforces current checks on submit |
| Expired execution key | Does not silently spawn a new execution bypassing security steps |
| Two tabs sharing execution key | Cannot bypass permissions or create duplicate bookings |
| User alters hidden `ownerId` field | Cannot change owner in the service |
| `_eventId=confirm` sent in wrong state | Does not jump directly to write action |
| Duplicate submit after timeout | Service is idempotent, at most one booking per intent |
| Parent flow calls separately protected subflow | Subflow metadata is properly enforced |

### 17.1. Distinguish Flow Tests from Service Tests

**Flow/security integration tests** verify the listener properly blocks flows/states when the principal lacks authority.

**Service integration tests** verify one customer cannot modify another's booking even when both have `ROLE_CUSTOMER`, and cannot create duplicates on retries.

Both suites are necessary because the listener does not know all business conditions on individual booking IDs.

### 17.2. Beware of Tests Bypassing Servlet Filters

A unit/flow test invoking `FlowExecutor` directly may bypass the Spring Security filter chain. In that case, CSRF, login redirects, session policies, or request matchers are not exercised as in a real browser.

Therefore, add **MVC/browser integration tests** to verify authentication, CSRF, and HTTP responses in a production-like setup.

## 18. Diagnosing Common Configuration Errors

### 18.1. Listener Bean Exists but Unauthorized Users Still Enter the Flow

Check:

1. Is the listener inside `<flow-execution-listeners>` of the **right executor**?
2. Is Spring MVC's `FlowHandlerAdapter` using that executor?
3. Is `<secured>` declared in the right place with the right namespace/schema in the flow XML?
4. Do `attributes` match the user's granted authorities?
5. Is the application actually populating Spring Security authentication on requests?
6. Is another flow definition with the same name being loaded by the registry?

### 18.2. Everyone Is Denied

Common causes include mismatched role names (e.g., user has `CUSTOMER` while metadata expects `ROLE_CUSTOMER`), an unset `SecurityContext`, or tests not populating authentication properly.

Do not fix this by removing the listener or clearing `<secured>`. Reconcile authorities and policies instead.

### 18.3. Listener Class Not Found or Invalid XSD

This may mean dependencies lack the required integration artifact, the Web Flow version is incompatible with Spring Security, or namespace configuration is incorrect. Check your dependency tree/versions and official documentation rather than treating 2.x XML examples as guaranteed to work verbatim in every modern combination.

### 18.4. Login Redirect Loop

Check whether the login URL is permitted, whether sessions/cookies preserve authentication, whether login succeeds but lacks required authorities, and whether the flow endpoint is caught by an incorrect matcher.

### 18.5. Access Denied Rendered as a Business Error

If an action catches all exceptions and returns `slotUnavailable`, users receive misleading errors. Separate security exceptions, technical errors, and business outcomes.

## 19. Secure Deployment Checklist

Before handing a flow over to QA, verify:

1. Spring Security protects HTTP requests on the right endpoints and CSRF is configured.
2. The `FlowExecutor` used by MVC has `SecurityFlowExecutionListener` registered.
3. Sensitive flows/states declare `<secured>` with the proper roles/authorities.
4. Tests prove unauthorized principals are denied and authorized principals are allowed.
5. Separate tests cover protected states, including paths through subflows.
6. Explicit rules handle authentication, logout, and expired sessions.
7. Services verify ownership and permissions at read/write time.
8. Client-sent events, form fields, execution keys, and URLs are never trusted blindly.
9. Write operations have transactions/idempotency to prevent duplicates on retries.
10. Logs exclude tokens, sessions, execution keys, and unnecessary sensitive personal data.
11. Spring Web Flow and Spring Security versions are compatible, and listener config matches APIs/schemas.
12. Flow-level, service-level, and HTTP/browser-level tests all pass.

## 20. Hands-On Exercise: Protecting Booking and Support Flows

Design two flows:

**`customerBooking`**

~~~text
chooseSlot → review → submitBooking → completed
       ^                      |
       +---- slotUnavailable --+
~~~

**`supportBookingReview`**

~~~text
searchBooking → inspectBooking → finished
~~~

**Requirements:**

1. Configure `SecurityFlowExecutionListener` as a Spring bean and register it in `FlowExecutor` via `<webflow:flow-execution-listeners>`.
2. Set `<secured attributes="ROLE_CUSTOMER"/>` on `customerBooking` and `<secured attributes="ROLE_SUPPORT"/>` on `supportBookingReview`.
3. Ensure Spring MVC requests pass through the Spring Security filter chain and use the right executor.
4. Write an illustrative HTTP policy: permit login; require authentication on both flow endpoints; enforce CSRF on form POSTs.
5. Create four test principals: `anonymous`, `customer`, `support`, and `other`; test both allowances and denials.
6. Simulate a customer altering `bookingId` in the form to modify someone else's appointment; add permission checks in the domain service.
7. Simulate logging out after entering `review`, then sending a POST confirm from the stale page; ensure no unauthorized booking is created.
8. Simulate sending two confirm POSTs with the same request ID; the database must contain at most one booking.
9. Simulate a parent flow calling a subflow requiring special permission; verify listener/metadata enforcement works.
10. Document the control flow across all three layers: HTTP filter, Web Flow listener, and domain service.

**Minimum expected table:**

| Account | customerBooking | supportBookingReview |
| --- | --- | --- |
| Anonymous | Denied / login | Denied / login |
| Customer | Allowed | Denied |
| Support-only | Denied | Allowed |
| Other | Denied | Denied |

If `ROLE_SUPPORT` also grants `ROLE_CUSTOMER` in your real policy, adjust tests to match granted authorities rather than assuming roles are always mutually exclusive.

**Pass criteria:** not just that the listener bean exists; permissions must be enforced at runtime through the executor, flow/state metadata must take effect, and write operations must remain protected by services when clients send stale requests or forged data.

## 21. Summary and Review Questions

To integrate security at the Spring Web Flow level, **create a `SecurityFlowExecutionListener` bean, register it in the active `FlowExecutor`, and declare `<secured>` metadata on appropriate flows/states**. Spring Security remains responsible for authentication and CSRF at the HTTP layer; actions/transitions orchestrate navigation; domain services verify ownership, permissions, transactions, and idempotency before writes.

A flow with `<secured>` that lacks a properly wired listener **is not proof that the system is protected**. An active listener also does not eliminate service-layer permission checks. Reliable verification comes from testing both **authorized** and **denied** users, along with stale requests, expired sessions, and duplicate submissions.

**Self-check questions:**

1. Why is creating a `SecurityFlowExecutionListener` bean alone insufficient to protect a flow?
2. Which Spring Web Flow component must the listener be registered on?
3. How does `<secured attributes="ROLE_CUSTOMER"/>` differ from a `transition on="confirm"`?
4. Why is a customer holding `ROLE_CUSTOMER` still not automatically allowed to edit another customer's booking?
5. If a role is revoked while a user is already on `review`, what must the service do when they click Confirm?
6. Why shouldn't an execution key be used as proof of authentication or as an idempotency key?
7. Are tests invoking `FlowExecutor` directly sufficient to prove CSRF and login redirects work properly?
8. If the listener is registered yet an unauthorized principal can still enter the flow, which components would you inspect first?
