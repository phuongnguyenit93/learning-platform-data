# Checking Authorization at URL, Flow, State, and Transition Levels

A Spring Web Flow application may let users walk through multiple screens, yet **not everyone who can open the URL has permission to perform every action in the flow**. A user may be logged in and allowed to start a booking workflow, yet barred from entering the review step; a manager may view the review screen yet lack permission to confirm; someone holding the APPROVER role still must not approve a record belonging to another tenant.

Therefore, authorization checks must be placed at multiple boundaries. **Spring Security protects request URLs**, while Spring Web Flow can check permissions when entering a flow, entering a state, or executing a transition. Finally, the business service must verify authorization on **the specific resource** before reading or mutating data.

This lesson belongs to the **Integration Testing** chapter of the **SPRING_WEB_FLOW** module. The module models multi-step web journeys using **states, events, transitions, and subflows**, practicing form binding, validation, scope/session management, Spring MVC integration, and error recovery. We will use a booking approval flow to design authorization policies, configure the protection layers, and test with real HTTP requests inside a Spring MVC test context.

## 1. Where Can a User Go and What Can They Do?

Suppose the application has a `booking` flow:

```mermaid
flowchart TD
    A["details\nEnter details"] -->|"next"| B["review\nReview"]
    B -->|"approve"| C["approved\nApproved"]
    B -->|"reject"| D["rejected\nRejected"]
    B -->|"revise"| A
```

Roles:

- **USER**: creates and views their own booking requests.
- **MANAGER**: enters the review screen to inspect requests.
- **APPROVER**: executes the approve transition.
- **ADMIN**: administers the application under a separate policy.

We must answer four distinct questions:

1. Is the user allowed to send requests to the flow's URL?
2. Is the user allowed to start this flow?
3. Is the user allowed to enter a specific state?
4. Is the user allowed to execute a specific transition?

Then there is one more question at the business layer: **is the user authorized to approve the specific booking being referenced?**

| Boundary | Policy Example | Appropriate Mechanism |
|---|---|---|
| URL / HTTP request | Only logged-in users can call `/booking`; `/admin/**` requires ADMIN | Spring Security request authorization |
| Whole flow | Only USER can start the booking journey | `<secured>` at `<flow>` level + `SecurityFlowExecutionListener` |
| State | Only MANAGER can enter `review` | `<secured>` inside the state |
| Transition | Only APPROVER can execute the `approve` event | `<secured>` inside the transition |
| Business resource | Only the owner or an approver in the right tenant can approve that booking ID | Service authorization / method security |

**No single layer replaces all the others.** URL protection blocks unauthorized requests before entering the application; flow security guards navigation points inside the journey; service authorization checks permissions against actual data.

## 2. Distinguishing Authentication and Authorization

**Authentication** answers: "Who is sending the request?" For instance, Spring Security creates an `Authentication` representing the logged-in account.

**Authorization** answers: "Is this identity allowed to perform the requested action?" Decisions may depend on roles, authorities, tenants, data ownership, or business status.

Examples:

| User | Authorities | Action | Expected Outcome |
|---|---|---|---|
| Unauthenticated | None | GET `/booking` | Redirects to login or returns 401 per config |
| An | `ROLE_USER` | Start booking | Allowed |
| An | `ROLE_USER` | Enter `review` state | Denied |
| Binh | `ROLE_MANAGER` | Enter `review` | Allowed if flow-level policy also permits |
| Chi | `ROLE_USER, ROLE_MANAGER` | approve | Denied if missing `ROLE_APPROVER` |
| Dung | `ROLE_USER, ROLE_APPROVER` | approve booking from another tenant | Denied at service if lacking permission on that booking |

Roles and authorities are usually attached to `Authentication` as `GrantedAuthority` instances. In Spring Security, `hasRole("ADMIN")` is shorthand for the `ROLE_ADMIN` authority; whereas the attribute in `<secured attributes="ROLE_ADMIN"/>` typically spells out the full authority name.

**Being logged in does not grant access to every flow or every record.** Never treat hiding a button, changing a URL, or holding an execution key as proof that authorization was verified.

## 3. Layer 1 — Protecting URLs with Spring Security

Spring MVC requests pass through the Spring Security filter chain before reaching `DispatcherServlet`. At this layer, the application can enforce policies by path and HTTP method.

Example Java configuration using `SecurityFilterChain` and `authorizeHttpRequests`:

```java
@Configuration
@EnableWebSecurity
public class WebSecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/public/**")
                    .permitAll()
                .requestMatchers("/booking", "/booking/**")
                    .authenticated()
                .requestMatchers("/admin/**")
                    .hasRole("ADMIN")
                .anyRequest()
                    .authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

This is a modern Spring Security example. Add imports and authentication provider/login settings suitable for your project. If the flow is exposed under a path like `/flows/booking`, has a separate servlet context, or uses a custom URL handler, adjust the request matchers to **the exact URLs the filter receives**.

Meaning:

- `/booking` and flow continuation requests under that path require an authenticated user.
- `/admin/**` requires the authority corresponding to `ROLE_ADMIN`.
- `/login` and `/public/**` are publicly accessible so unauthenticated users can open the login page and public assets.
- Remaining requests require authentication; the app can replace the final rule with `denyAll()` once login, static resources, and all required endpoints are explicitly permitted.

### 3.1. URL Matchers Do Not Know the Current State

In many SWF configurations, all states of the same flow are served via **the same flow URL**, while execution keys and events travel as parameters or via URL handlers. Consequently, a Spring Security request matcher typically only sees `/booking`, unaware whether the request is in `details` or `review`.

This is why flow-level, state-level, and transition-level security are necessary. Never try to enforce state permissions solely by inspecting the `execution` query parameter or event names in the request URL.

If a custom request matcher based on query parameters or HTTP methods is genuinely needed, define the HTTP contract clearly and test it separately. Even then, events/transitions must still be protected at the flow and service layers so forged requests cannot bypass business controls.

### 3.2. Rule Ordering and Filter Chain Scope

Spring Security evaluates request authorization rules in declaration order and applies the first match. Place specific rules before general ones:

```java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/admin/reports/**").hasAuthority("REPORT_VIEW")
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
)
```

Besides `requestMatchers`, `securityMatcher` at the `SecurityFilterChain` level determines **which filter chain** handles a request. If no filter chain matches, a request may bypass the chain you thought applied. When an application has multiple servlets or chains, test the actual flow URL within the right servlet mapping.

### 3.3. URL Security Does Not Replace CSRF

CSRF protects state-changing requests against cross-site request forgery; it **does not verify whether the user is authorized to approve a booking**. A request with a valid CSRF token must still pass flow and service authorization.

Never disable CSRF application-wide just to make a test POST pass. Use Spring Security Test's `csrf()` for valid requests and write a separate test proving requests without a token are rejected when required by policy.

## 4. Layer 2 — Protecting the Whole Flow with `<secured>`

Spring Web Flow provides the `<secured>` element to declare security rules directly inside a flow definition. For these rules to **actually execute**, three pieces must be present:

1. Spring Security authentication/authorization configuration.
2. `<secured>` placed on the flow, state, or transition to protect.
3. `SecurityFlowExecutionListener` registered on `FlowExecutor`.

Without the listener, XML rules do not automatically protect flow execution.

Example placing a rule at the flow level:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <secured attributes="ROLE_USER"/>

    <view-state id="details" view="booking/details">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="approve" to="approved"/>
    </view-state>

    <end-state id="approved"/>
</flow>
```

The `ROLE_USER` rule sits directly inside `<flow>`, so users must hold that authority to enter the flow. This differs from URL rules: the URL filter may require only authentication, while the flow additionally requires the USER role.

### 4.1. Registering `SecurityFlowExecutionListener`

Example XML configuration:

```xml
<webflow:flow-executor
        id="flowExecutor"
        flow-registry="flowRegistry">

    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener"/>
```

This listener connects `<secured>` rules in flow definitions to Spring Security's authorization decision mechanism. If access is denied, the listener can throw `AccessDeniedException`; that exception must be allowed to propagate to the appropriate security handler.

**Never catch and swallow `AccessDeniedException` inside an action or generic exception handler** and keep advancing the flow as if the operation succeeded. Doing so may prevent redirecting to login/403 per policy, or leave the flow in an unsafe state.

### 4.2. What Are Flow-Level Rules Good For?

Flow-level rules fit journey-wide preconditions, such as:

- The user must be logged in.
- The user must hold the USER role.
- Only internal staff may launch an internal workflow.

They are insufficient for checking permissions on **a specific booking**. If the flow receives `bookingId` from the URL or form data, the service must still load the record and verify ownership/tenant before returning details or persisting changes.

## 5. Layer 3 — Protecting States

A flow might let a USER enter details while allowing only a MANAGER into the review screen. Place `<secured>` inside the state to protect:

```xml
<view-state id="review"
            view="booking/review">
    <secured attributes="ROLE_MANAGER"/>

    <transition on="back"
                to="details"
                bind="false"
                validate="false"/>

    <transition on="approve"
                to="approved"/>

    <transition on="reject"
                to="rejected"/>
</view-state>
```

When the flow attempts to enter `review`, the security listener checks authorities against the state's rule. Anyone lacking `ROLE_MANAGER` is denied before entering the protected state.

### 5.1. State Security Differs from Hiding a Page

If a view omits the link to review while the state lacks protection, users can still trigger events or navigate to the state via forged requests or logic bugs elsewhere. **Hiding buttons is not authorization.**

Conversely, if the state is protected while the view still renders the button to everyone, unauthorized users will hit an error upon submitting. That is poor UX, though the rule still holds. Combine:

- Server-side enforcement with `<secured>`.
- Conditional button visibility by role for good UX.
- Clear messaging if permissions change.
- Resource-level authorization inside the service.

### 5.2. Different States May Need Different Permissions

An internal workflow might have these states:

| State | Required Authority | Purpose |
|---|---|---|
| `details` | `ROLE_USER` | User submits a request |
| `review` | `ROLE_MANAGER` | Manager inspects contents |
| `audit` | `AUDIT_READ` | Auditor inspects history |
| `adminOverride` | `ROLE_ADMIN` | Administrator handles exceptions |

Not every flow needs many roles. Place rules at genuine authorization boundaries, avoiding overly granular or overlapping roles that make policies hard to operate.

## 6. Layer 4 — Protecting Transitions

Someone might be allowed to view the `review` state without being allowed to perform every action inside it. For example, a MANAGER can view a booking, while only an APPROVER can confirm it.

Place `<secured>` inside the transition:

```xml
<view-state id="review" view="booking/review">
    <secured attributes="ROLE_MANAGER"/>

    <transition on="approve" to="persistApproval">
        <secured attributes="ROLE_APPROVER"/>
    </transition>

    <transition on="reject" to="rejected">
        <secured attributes="ROLE_REJECTOR"/>
    </transition>

    <transition on="revise"
                to="details"
                bind="false"
                validate="false"/>
</view-state>
```

In this example:

- `ROLE_MANAGER` is required to enter `review`.
- `ROLE_APPROVER` is required to execute the `approve` transition.
- `ROLE_REJECTOR` is required to execute the `reject` transition.
- `revise` has no separate rule in the example; it remains governed by relevant flow/state and service policies.

A user with `ROLE_MANAGER` who lacks `ROLE_APPROVER` can view review, but cannot perform approve. This separates **read permission** from **action permission**.

### 6.1. When Is Transition Security Checked?

The flow security listener checks the chosen transition during transition execution, before the transition proceeds. Consequently, a request firing the event directly still hits this rule regardless of whether the approve button appeared in HTML.

The listener evaluates decisions at corresponding lifecycle points: when creating a flow session, when entering a state, and when executing a transition. These are **stage-gate checks**, not continuous monitors over every data read inside services. Permissions may be revoked or booking status may change after a user entered review; the service must still re-verify right before side-effecting operations.

### 6.2. Multi-Authority Rules: `any` and `all`

The `secured` element supports a list of authorities and the `match` attribute:

```xml
<!-- Requires at least one of the two authorities -->
<secured attributes="ROLE_MANAGER, ROLE_ADMIN"
         match="any"/>

<!-- Requires both authorities -->
<secured attributes="ROLE_MANAGER, BOOKING_APPROVE"
         match="all"/>
```

- `match="any"`: permits if the user holds at least one listed authority.
- `match="all"`: requires all listed authorities.
- If `match` is omitted, the default is usually `any`.

Exact interpretation should be checked against your SWF version and active decision/authorization manager. If you replace the default decision manager, explicitly test `match` semantics; do not assume a custom manager honors it identically.

## 7. Combining URL, Flow, and State/Transition Layers

Overall policy example:

~~~mermaid
flowchart TD
    R["HTTP request /booking"] --> U{"URL rule"}
    U -->|"Anonymous"| L["Login / 401"]
    U -->|"Authenticated"| F{"Flow rule ROLE_USER"}
    F -->|"Denied"| D1["Access denied"]
    F -->|"Allowed"| S{"State rule"}
    S -->|"Review needs MANAGER"| D2["Access denied if missing role"]
    S -->|"Allowed"| T{"Transition rule"}
    T -->|"approve needs APPROVER"| D3["Access denied if missing role"]
    T -->|"Allowed"| B["Service checks booking owner/tenant"]
    B -->|"Denied"| D4["Access denied"]
    B -->|"Allowed"| C["Execute business logic"]
~~~

Example matrix:

| Request / Action | Authentication | Flow | State | Transition | Service | Outcome |
|---|---|---|---|---|---|---|
| GET start booking | USER | ROLE_USER | details | — | — | Allowed |
| GET start booking | Anonymous | — | — | — | — | Login/401 |
| Enter review | USER | ROLE_USER | ROLE_MANAGER | — | — | Denied at state |
| Enter review | MANAGER | ROLE_USER (if held) | ROLE_MANAGER | — | — | Allowed |
| approve | MANAGER | ROLE_USER | ROLE_MANAGER | ROLE_APPROVER | — | Denied at transition if missing APPROVER |
| approve | MANAGER + APPROVER | ROLE_USER | ROLE_MANAGER | ROLE_APPROVER | Not owner/tenant | Service denies |
| approve | MANAGER + APPROVER | ROLE_USER | ROLE_MANAGER | ROLE_APPROVER | Permitted on booking | Allowed if business rules pass |

**A request succeeds only when it passes every required check.** If denied at the URL layer, the flow never runs. If allowed by URL but denied at state/transition, the request reached the flow yet cannot advance. If all flow rules pass yet the service denies, it is due to resource permissions or business preconditions.

## 8. A More Complete Flow XML for the Approval Workflow

Integrated rules example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <secured attributes="ROLE_USER"/>

    <var name="draft"
         class="com.example.booking.BookingDraft"/>

    <view-state id="details"
                view="booking/details"
                model="draft">
        <binder>
            <binding property="customerName" required="true"/>
            <binding property="requestedDate" required="true"/>
        </binder>

        <transition on="next" to="review"/>
        <transition on="cancel"
                    to="cancelled"
                    bind="false"
                    validate="false"/>
    </view-state>

    <view-state id="review"
                view="booking/review"
                model="draft">
        <secured attributes="ROLE_MANAGER"/>

        <transition on="approve" to="persistApproval">
            <secured attributes="ROLE_APPROVER"/>
        </transition>

        <transition on="reject" to="rejected">
            <secured attributes="ROLE_REJECTOR"/>
        </transition>

        <transition on="revise"
                    to="details"
                    bind="false"
                    validate="false"/>
    </view-state>

    <action-state id="persistApproval">
        <evaluate expression="bookingService.approve(draft.id)"/>
        <transition on="success" to="approved"/>
    </action-state>

    <end-state id="approved"/>
    <end-state id="rejected"/>
    <end-state id="cancelled"/>
</flow>
~~~

This example assumes `BookingDraft` has an `id` property, the `bookingService` bean is registered, and the action returns outcome `success` per SWF contract. Even if the data was created by a user in `details`, flow-level `ROLE_USER` does not grant self-approval; the state and transition demand additional authorities.

**Key point:** `bookingService.approve(draft.id)` must load the booking from the data store and verify the caller is authorized to approve that record. Do not trust `draft.id` merely because it lives in flow scope; flow data can originate from requests and must be verified.

If the service throws `AccessDeniedException`, never convert that exception into a `success` outcome. Let the security mechanism handle it or map it per an explicit policy, ensuring no side effects occur before authorization is verified.

## 9. Integrating `SecurityFlowExecutionListener` with `FlowExecutor`

If a flow definition contains `<secured>` without the listener registered, **flow security rules will not execute as expected**. The executor configuration must wire the listener:

~~~xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener"/>
~~~

Verify these points during integration:

- The listener bean exists in the Spring context used by the flow executor.
- That executor is actually used by Spring MVC's `FlowHandlerAdapter`.
- Spring Web Flow and Spring Security dependency versions are compatible.
- The Spring Security filter chain protects the right servlet/request paths.
- The active `Authentication` propagates into request/flow execution.
- `AccessDeniedException` instances are not caught and ignored by custom handlers.

### 9.1. API Differences Between Web Flow 2.x and 3.x

Version differences affect how decision logic is customized:

- In Web Flow 2.x, documentation commonly shows `SecurityFlowExecutionListener` using `AccessDecisionManager`.
- Starting in Web Flow 3.0.1, the `AccessDecisionManager` API on the listener was deprecated in favor of `AuthorizationManager`.
- Web Flow 3.0.1+ provides `setAuthorizationManagerInitializer(...)` to customize the authorization manager per `SecurityRule`.

Do not copy an old custom `AccessDecisionManager` configuration into a new Web Flow 3.x application without checking deprecation warnings and available APIs. For standard roles/authorities, the default listener configuration may suffice; customize only when the policy genuinely requires it.

## 10. Resource-Based Authorization: Roles Are Not Enough for Every Case

A rule such as:

~~~xml
<secured attributes="ROLE_APPROVER"/>
~~~

only answers whether the caller holds the APPROVER authority. It does not answer:

- Does the booking belong to this user's tenant?
- Is this user assigned to approve this booking?
- Is the booking still in PENDING status?
- Has the booking already been approved by someone else?
- Is the user permitted to view emails or personal data inside the booking?

This is **object-level authorization**. Enforce it inside the service, where the resource can be loaded and policy applied against live data:

~~~java
@Service
public class BookingService {

    private final BookingRepository repository;
    private final BookingAuthorization authorization;

    public BookingService(
            BookingRepository repository,
            BookingAuthorization authorization) {
        this.repository = repository;
        this.authorization = authorization;
    }

    @Transactional
    @PreAuthorize("hasAuthority('ROLE_APPROVER')")
    public String approve(UUID bookingId) {
        Authentication actor = SecurityContextHolder.getContext()
                .getAuthentication();
        Booking booking = repository.findById(bookingId)
                .orElseThrow(BookingNotFoundException::new);

        if (!authorization.canApprove(actor, booking)) {
            throw new AccessDeniedException(
                    "Not authorized to approve this request");
        }

        if (booking.getStatus() != BookingStatus.PENDING) {
            throw new InvalidBookingStateException();
        }

        booking.approve(actor.getName());
        return "success";
    }
}
~~~

This is a structural example; `BookingAuthorization`, the repository, and exceptions are application-defined components. `@PreAuthorize` requires method security enabled via `@EnableMethodSecurity`; `SecurityContextHolder` supplies the current principal for per-booking checks. The method returns `success` so the `action-state` can emit the matching outcome from the XML example. Use appropriate transactions/locking or optimistic versioning so two approvers cannot concurrently approve the same stale booking. The signature `approve(UUID bookingId)` also matches the `bookingService.approve(draft.id)` call in Section 8's flow XML.

The example uses method security with `@PreAuthorize`; application configuration must enable `@EnableMethodSecurity`. Owner/tenant authorization still requires fetching the real resource and must never rely solely on a client-supplied parameter.

### 10.1. Do Not Trust Hidden Fields or `flowScope` as Authorization Sources

Suppose a form submits:

~~~html
<input type="hidden" name="bookingId" value="123"/>
<input type="hidden" name="ownerId" value="current-user"/>
~~~

Users can tamper with these values. Flow scope preserves data across steps, yet **does not make that data trustworthy**. When executing an operation, the service must load the booking by ID and check permissions using the authenticated principal, current tenant, and server-side state.

### 10.2. Do Not Base Authorization on State Names

The state ID `review` is an internal name in the flow definition, not a role. Merely having the UI render the review link only for MANAGERs is insufficient. Place `<secured>` rules on the state and enforce service checks on every side-effecting action.

## 11. Subflows Need Their Own Protection Policies

A parent flow might invoke a subflow for address verification or payment approval. Never assume that protecting the parent flow automatically protects every entry point to the subflow under the same policy.

Example:

~~~xml
<subflow-state id="paymentReview"
               subflow="payment-review">
    <secured attributes="ROLE_PAYMENT_REVIEWER"/>

    <input name="paymentId"
           value="draft.paymentId"/>

    <transition on="approved" to="complete"/>
    <transition on="rejected" to="paymentError"/>
</subflow-state>
~~~

The rule above guards entering the `subflow-state` from the parent flow. If `payment-review` can also be launched directly or contains sensitive states/transitions, declare rules on the **subflow's** flow/states/transitions and ensure the listener applies to that execution.

Additionally, the payment service must still verify authorization on the payment record. Input mappings from the parent flow are passed data, not proof of permission.

## 12. `AccessDeniedException` and Navigation Recovery

When the listener denies a flow/state/transition, it can throw `AccessDeniedException`. Spring Security can use this exception to redirect unauthenticated users to login or return a configured forbidden response.

Distinguish:

| Situation | Typical Expected Outcome |
|---|---|
| Unauthenticated, accessing protected URL | Redirect to login or 401 depending on authentication entry point |
| Logged in, missing role at URL | 403 or access denied page |
| Permitted at URL, missing role at flow/state | Flow execution denied, routed through Spring Security exception handling |
| Entered state, missing authority at transition | Transition does not execute; downstream action does not run |
| Right role, does not own resource | Service denies; no side effects |
| Missing/invalid CSRF token | Filter rejects request before flow runs |

Do not claim every application returns the exact same HTTP code in every case; login entry points, access denied handlers, exception translation, and servlet integration determine the final response.

### 12.1. Do Not Turn Authorization Errors into Normal Business Events

A validation mistake such as a malformed email can be shown directly on the form. An authorization failure should never be turned into an "invalid input" message while continuing the journey.

If a custom exception handler catches all exceptions and routes back to `review`, ensure `AccessDeniedException` is handled separately or allowed to propagate to Spring Security. Otherwise, an unauthorized user might still receive data or execute an action the flow intended to block.

### 12.2. Safe Error Messages

User-facing messages should clearly indicate whether to log in, contact an administrator, or return to a list. Never expose:

- Internal role names or full authority lists.
- Details about another user's policy or tenant.
- Resource IDs the user is not allowed to know.
- Stack traces, queries, or sensitive data.

Internal logs may record audit events with a correlation ID and user ID per policy, without logging full session cookies, CSRF tokens, or execution keys.

## 13. Testing Authorization Across All Four Layers

A flow engine test can prove transitions work, yet fail to prove Spring Security filters block URLs. An HTTP test checking only 403 also fails to prove the action wrote no data. Design tests aligned to each boundary.

### 13.1. Role and Request Matrix

| Test | Authentication | Request / Event | Missing Permission | Outcome |
|---|---|---|---|---|
| S01 | Anonymous | GET `/booking` | Authentication | Login/401 |
| S02 | USER | GET `/booking` | None | Opens flow |
| S03 | USER | Enter `review` | MANAGER | Denied |
| S04 | MANAGER + USER | Enter `review` | None | Enters review |
| S05 | MANAGER + USER | `approve` event | APPROVER | Denied |
| S06 | MANAGER + USER + APPROVER | `approve` event | None | Transition permitted |
| S07 | APPROVER | Approve booking of another tenant | Resource permission | Service denies |
| S08 | APPROVER | POST without CSRF | CSRF token | Filter rejects if CSRF enabled |
| S09 | USER | Send `approve` event directly | APPROVER | Cannot bypass transition rule |
| S10 | Previously authorized user | Permission revoked mid-journey | Current permission | Service must re-check before side effect |

### 13.2. Testing URLs with MockMvc

Example using Spring Security Test:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class BookingUrlAuthorizationIT {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotOpenBookingFlow() throws Exception {
        mvc.perform(get("/booking"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    @WithMockUser(roles = "USER")
    void authenticatedUserCanOpenBookingFlow() throws Exception {
        mvc.perform(get("/booking"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "USER")
    void userCannotOpenAdminUrl() throws Exception {
        mvc.perform(get("/admin/bookings"))
            .andExpect(status().isForbidden());
    }
}
~~~

The example assumes form login so anonymous requests redirect; with a REST-style entry point, assertions might expect 401. Adjust URLs and view expectations to the application. Crucially, **the real filter chain must be loaded in the test**; if a test slice skips security filters, a PASS does not prove URLs are protected.

### 13.3. Testing Transitions Directly, Not Just UI Buttons

In the `review` flow, hiding the approve button from users without APPROVER is good UX, not sufficient security. Tests must send a POST with the `approve` event directly to the active **flow execution URL**, preserving a valid session and CSRF token, and then verify:

- The security listener rejects the transition.
- The flow does not enter the `approved` state.
- `bookingService.approve(...)` is not invoked.
- No record or side effect is created.
- The response matches the application's access denied policy.

If a test only asserts the HTML lacks the approve button, forged requests remain untested.

### 13.4. Testing Services Against Cross-Owner Resources

Use service tests or integration tests with two-tenant data:

1. Create a booking belonging to tenant A.
2. Log in an actor belonging to tenant B who holds the APPROVER role.
3. Set the test `SecurityContext` to actor B and call `bookingService.approve(bookingIdA)`.
4. Verify `AccessDeniedException` or denial outcome per contract.
5. Verify the booking status remains PENDING and no false-success audit/notification side effects occurred.

This test guards against IDOR and proves roles do not replace resource-level authorization.

### 13.5. Dedicated CSRF Tests

With Spring Security Test, valid requests can add `.with(csrf())`. A separate test deliberately omits the token:

~~~java
@Test
@WithMockUser(roles = "USER")
void postWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/booking")
            .param("_eventId_next", ""))
        .andExpect(status().isForbidden());
}
~~~

This test is only meaningful when CSRF is enabled and the endpoint sits behind the filter chain. Do not use it to conclude a user lacks a role; those are two distinct denial reasons.

## 14. Misconfigurations and Diagnostic Guide

| Symptom | Possible Cause | How to Check |
|---|---|---|
| URL opens without logging in | Request matcher mismatch, filter chain not applied, endpoint outside chain | Inspect actual URL, servlet path, and `SecurityFilterChain` |
| `<secured>` present yet state still accessible | `SecurityFlowExecutionListener` not registered, or executor uses different listeners | Inspect the active flow executor |
| Flow denied immediately on launch | Flow-level rule requires an authority user lacks | Inspect `Authentication` and authorities |
| Can enter review yet approve is denied | Transition rule requires a different role | Check `<secured>` inside the transition |
| Button hidden yet POST event still runs | UI-only gating, missing transition/service rule | Send event directly in an HTTP test |
| Holds APPROVER yet can approve another tenant's booking | Missing object-level authorization | Check service loads record and verifies owner/tenant |
| Always gets login redirect instead of 403 | Authentication entry point / exception translation | Distinguish anonymous vs authenticated lacking permission |
| No proper response after `AccessDeniedException` | Custom handler catches/swallows exception | Trace exception flow and propagation |
| Tests pass yet production skips permissions | Test context omits real filters/listeners or differs in config | Use an integration context matching runtime |
| Subflow unprotected when invoked directly | Only parent flow state was protected | Protect subflow's own flow/states/transitions and service |

### 14.1. Inspecting `Authentication` on Requests

When debugging, verify the actual principal and authorities on the request. Never infer them from usernames or UI labels. If using custom user details, check role/authority mapping and the `ROLE_` prefix.

### 14.2. Verifying the Listener Is Attached to the Right Executor

An application may define multiple `FlowExecutor` instances or registries. If the MVC adapter uses an executor lacking the security listener, configuring the listener on a different executor will not protect running flows. Trace wiring from `FlowHandlerAdapter` to the actual executor.

### 14.3. Do Not Let Exceptions Turn into Success Outcomes

Search for `try/catch` blocks around actions/services and exception handlers. Ensure `AccessDeniedException` is never turned into `success`, swallowed, or allowed to write data after access is denied.

## 15. Practice Exercise: Securing a Booking Approval Workflow

Build a `booking` flow with these states:

```text
details → review → approved
                  └→ rejected
```

Enforce this policy:

- All requests to `/booking` require authentication.
- Only `ROLE_USER` can launch the flow.
- Only `ROLE_MANAGER` can enter `review`.
- Only `ROLE_APPROVER` can execute `approve`.
- Only `ROLE_REJECTOR` can execute `reject`.
- The service allows approval only by an assigned approver belonging to the matching tenant.

**Steps:**

1. Configure Spring Security URL rules and confirm matchers match the actual flow URL.
2. Add `<secured attributes="ROLE_USER"/>` at the flow root.
3. Add `<secured attributes="ROLE_MANAGER"/>` on the `review` state.
4. Add separate `<secured>` rules on the `approve` and `reject` transitions.
5. Register `SecurityFlowExecutionListener` on the right `FlowExecutor`.
6. Create the service checking booking owner, tenant, status, and actor permissions.
7. Write HTTP tests for anonymous, USER, MANAGER, APPROVER, and REJECTOR.
8. Send the `approve` event directly from an unauthorized user; confirm the transition and service do not execute.
9. Test an approver who holds the role but belongs to a different tenant; confirm the service denies it.
10. Verify CSRF, subflows, and `AccessDeniedException` responses per actual configuration.

### Self-Check Questions

**1. How do URL rules differ from flow rules?** URL rules protect request paths in the filter chain; flow rules are enforced by the security listener when a flow starts or enters protected stages.

**2. Why is adding `<secured>` without the listener insufficient?** Because the element only declares the rule in the flow definition; `SecurityFlowExecutionListener` actually evaluates authorization during execution.

**3. Can state security replace URL security?** No. URL filters block unauthorized requests before entering a flow; state security guards navigation points inside the flow.

**4. If a MANAGER can view `review` but cannot approve, where should rules go?** Place `ROLE_MANAGER` on the `review` state and `ROLE_APPROVER` on the `approve` transition.

**5. Why is `ROLE_APPROVER` insufficient to approve any booking?** Because permissions on the specific resource—such as owner, tenant, assignee, and booking status—must also be checked.

**6. Does hiding the approve button protect the transition?** No. Requests can be forged directly; both a transition `<secured>` rule and service checks are required.

**7. Does CSRF replace authorization?** No. CSRF prevents cross-site request forgery; authorization determines whether the user is permitted to perform the action.

**8. What happens if `AccessDeniedException` is caught inside an action?** Spring Security may never receive the exception to redirect to login or return 403 per policy; never swallow it or turn it into `success`.

## 16. Pre-Release Checklist

- [ ] Flow URLs are protected by the right Spring Security filter chain.
- [ ] URL rules are ordered clearly so general matchers do not shadow specific ones.
- [ ] Authentication and authority mappings are verified by tests.
- [ ] Flow root has `<secured>` when restricting who may launch it.
- [ ] Sensitive states have `<secured>` rules on the exact states.
- [ ] Transitions with side effects or privileged actions have `<secured>` rules.
- [ ] `SecurityFlowExecutionListener` is attached to the exact `FlowExecutor` used by MVC.
- [ ] SWF/Spring Security versions are compatible; deprecated APIs are not used without a migration plan.
- [ ] Subflows and direct subflow entry points have their own policies.
- [ ] Services enforce authorization per resource, tenant, owner, and status.
- [ ] Hidden fields, execution keys, and flow-scope data are never trusted as proof of authorization.
- [ ] CSRF is enabled and tested for state-changing requests.
- [ ] `AccessDeniedException` propagates to the appropriate security handler.
- [ ] Tests cover anonymous users, missing roles, valid roles, forged events, and cross-tenant resources.
- [ ] Tests confirm actions/services produce no side effects when denied.
- [ ] Logs/audits do not leak cookies, tokens, execution keys, or personal data.

**Remember:** Securing Spring Web Flow requires coordinated layers: **URL security** blocks unauthorized requests; **flow/state/transition security** checks navigation permissions inside the journey; **service authorization** verifies permissions on the real record before executing business logic. For flow rules to take effect, register `SecurityFlowExecutionListener` on the right `FlowExecutor`. Test with direct requests—not just UI button visibility—to ensure users cannot escalate privileges by forging events or tampering with data.

### References

- [Spring Web Flow 3.0 Reference — Securing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/)
- [Spring Web Flow 2.5.1 Reference — Securing Flows](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/)
- [SecurityFlowExecutionListener API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/security/SecurityFlowExecutionListener.html)
- [Spring Security Reference — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html)
