# Letting AccessDenied Errors Be Handled Properly at the Security Boundary

In a multi-step flow, a user may be allowed to start the workflow yet barred from entering a specific state or executing a specific transition. Spring Web Flow coordinates with Spring Security to enforce these boundaries. When a check fails, Spring Web Flow throws **AccessDeniedException** for Spring Security to handle at the HTTP layer.

The key point of this lesson is: **AccessDeniedException must propagate out of the flow execution so Spring Security can recognize it and produce the security response**. If an action, exception handler, or generic error-handling layer catches the exception and turns it into a normal event, the user might be sent to the wrong screen, fail to receive the proper 401/403 response, or continue through the flow despite being denied permission.

This lesson belongs to the **Flow Security** chapter of the **SPRING_WEB_FLOW** module. The module teaches modeling multi-step web journeys using states, events, transitions, and subflows, alongside form binding, validation, scope/session management, Spring MVC integration, and error recovery. Here we focus on the boundary between **in-flow authorization** and **Spring Security exception handling**, distinguishing unauthenticated users from authenticated users lacking permissions, and testing to ensure denied actions produce no side effects.

## 1. Scenario: User Denied Mid-Flow

Suppose an appointment approval process has these steps:

~~~text
booking
  details
    ↓ next
  review
    ↓ approve
  approved
~~~

Policy:

- Users with ROLE_USER may start the flow.
- Users with ROLE_MANAGER may enter the `review` state.
- Users with ROLE_APPROVER may execute the `approve` transition.
- The service only approves bookings the user is authorized to handle and that remain in PENDING status.

A user holding ROLE_USER and ROLE_MANAGER but lacking ROLE_APPROVER can view the review screen. When they send the `approve` event, Spring Web Flow must deny the transition. Because the user is logged in, the response is typically **403 Forbidden** per Spring Security configuration.

An unauthenticated user denied at a protected flow typically needs to be routed to **AuthenticationEntryPoint**, such as a login page or an API 401 response. Both cases can start from an AccessDeniedException, yet Spring Security inspects the current identity to select the response.

~~~mermaid
flowchart TD
    A["Request continues booking flow"] --> B["SecurityFlowExecutionListener"]
    B --> C{"Has required authority?"}
    C -->|"Yes"| D["Flow continues state / transition"]
    C -->|"No"| E["AccessDeniedException"]
    E --> F["ExceptionTranslationFilter"]
    F --> G{"Is user anonymous?"}
    G -->|"Yes"| H["AuthenticationEntryPoint"]
    G -->|"No"| I["AccessDeniedHandler"]
    H --> J["Login / 401"]
    I --> K["403 / access-denied page"]
~~~

If the exception is caught inside the flow and converted into an `error` event, step F may never receive the exception. Spring Security then loses the chance to apply its configured authentication/access-denied policy.

## 2. How Do AuthenticationException and AccessDeniedException Differ?

The two exception types represent different situations:

| Type | Meaning | Typical HTTP Handling |
|---|---|---|
| AuthenticationException | Cannot authenticate or credentials invalid | AuthenticationEntryPoint initiates authentication |
| AccessDeniedException | Access permission denied | Anonymous: AuthenticationEntryPoint; authenticated: AccessDeniedHandler |

Examples:

- An unauthenticated user accesses a flow requiring authentication.
- A user logged in as USER tries to enter a state requiring MANAGER.
- A user allowed to view `review` tries to send `approve` without APPROVER.
- A user with APPROVER role is denied by the service because the booking belongs to another tenant.

In the last three cases, the user is already authenticated but lacks the necessary permission. Do not show a "session expired" message when they simply lack authority.

### 2.1. AccessDeniedException Does Not Create an HTTP Response by Itself

AccessDeniedException is a server-side exception. It is not yet an HTTP response. Spring Security uses **ExceptionTranslationFilter** to translate security exceptions into appropriate HTTP responses:

- If the current Authentication is anonymous, the filter invokes AuthenticationEntryPoint.
- If the user is authenticated, the filter invokes AccessDeniedHandler.
- Application configuration determines login redirects, status codes, HTML pages, or JSON responses.

For web apps using form login, anonymous users are typically redirected to the login page. For APIs, AuthenticationEntryPoint may return 401. For logged-in users lacking permissions, AccessDeniedHandler typically returns 403 or forwards to an access-denied page.

**ExceptionTranslationFilter does not make authorization decisions.** It is the bridge converting security exceptions into HTTP responses. Denial decisions are produced by authorization components such as SecurityFlowExecutionListener, request authorization, or method security.

## 3. Security Boundaries in a Spring Web Flow Request

In Servlet/Spring MVC applications, requests traverse the Spring Security filter chain before reaching DispatcherServlet. FlowHandlerAdapter and FlowExecutor handle the flow inside DispatcherServlet. SecurityFlowExecutionListener detects insufficient permissions while the flow runs.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Spring Security Filter Chain
    participant M as DispatcherServlet
    participant A as FlowHandlerAdapter
    participant E as FlowExecutor
    participant L as SecurityFlowExecutionListener

    B->>F: POST flow execution URL + event
    F->>F: ExceptionTranslationFilter wraps downstream chain
    F->>M: Continue request
    M->>A: Select FlowHandlerAdapter
    A->>E: Resume flow execution
    E->>L: Check state / transition
    L--xE: AccessDeniedException
    E--xA: Exception propagates out
    A--xM: Do not turn into business event
    M--xF: Exception exits downstream chain
    F->>F: ExceptionTranslationFilter classifies Authentication
    F-->>B: Login/401 or 403
~~~

This is a conceptual flow. Your application's actual servlet, filter chain, adapter, and exception resolver configurations determine integration specifics. What must hold true is that **the exception reaches the security handling mechanism wrapping the request**.

### 3.1. Why "Letting the Exception Propagate" Matters

The Spring Web Flow Reference Guide explicitly explains that when access to part of a flow is denied, AccessDeniedException is thrown and then handled by Spring Security. The guide emphasizes the exception must be allowed to travel up the execution stack unblocked; otherwise, the user may never be prompted to log in or may not receive the right security response.

A flow should not unilaterally decide that every permission error is just a normal business branch. Flows provide states and transitions, while final decisions on login/access denial belong to the security boundary.

## 4. Where Does SecurityFlowExecutionListener Check Permissions?

A flow definition can declare secured rules in three places:

- Flow: checks permissions before starting a flow session.
- State: checks permissions before entering a state.
- Transition: checks permissions before executing a transition.

These checks are enforced by **SecurityFlowExecutionListener** attached to FlowExecutor.

Flow example:

~~~xml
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
        <secured attributes="ROLE_MANAGER"/>

        <transition on="approve" to="approved">
            <secured attributes="ROLE_APPROVER"/>
            <evaluate expression="bookingService.approve(booking.id)"/>
        </transition>
    </view-state>

    <end-state id="approved"/>
</flow>
~~~

In this example:

- The user must hold ROLE_USER to start the flow.
- The user must hold ROLE_MANAGER to enter `review`.
- The user must hold ROLE_APPROVER to execute `approve`.

If permissions are missing at any point, the listener throws AccessDeniedException. It does not redirect the user to a business-error state on its own.

In the `approve` transition, the service action is placed after the secured rule. The listener verifies transition permission before the action runs; without ROLE_APPROVER, `bookingService.approve` is not invoked.

### 4.1. Registering the Listener with FlowExecutor

If a flow contains secured elements but the listener is not attached to the executor, those rules will not be processed as intended.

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

Ensure FlowHandlerAdapter uses the exact FlowExecutor carrying this listener. If the application has multiple executors or multiple DispatcherServlets, registering the listener on one executor does not protect flows running under another executor.

Regarding version differences: Spring Web Flow 2.x configurations typically used AccessDecisionManager; since SWF 3.0.1, the AccessDecisionManager APIs on the listener are deprecated in favor of AuthorizationManager via authorizationManagerInitializer. Use the API matching your actual dependency version. This difference changes how permission decisions are evaluated, not the requirement that AccessDeniedException propagate up to Spring Security.

### 4.2. Listener Callbacks

The SecurityFlowExecutionListener API performs checks at key lifecycle points:

| Callback | Timing | Meaning |
|---|---|---|
| sessionCreating | Before creating a new flow session | Flow-level permission check |
| stateEntering | After transition matched, before entering state | Target state permission check |
| transitionExecuting | When transition matched, before execution | Transition permission check |

If `stateEntering` or `transitionExecuting` denies permission, the corresponding transition is not executed. Never catch the exception and proceed to run actions or write data as if permission had been granted.

## 5. Spring Security Converts AccessDenied into HTTP Responses

A modern Spring Security configuration can declare protected flow URLs and a denial page:

~~~java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(
                    "/login",
                    "/access-denied",
                    "/assets/**"
                ).permitAll()
                .requestMatchers("/booking/**").authenticated()
                .anyRequest().denyAll()
            )
            .formLogin(form -> form
                .loginPage("/login")
                .permitAll()
            )
            .exceptionHandling(exceptions -> exceptions
                .accessDeniedPage("/access-denied")
            );

        return http.build();
    }
}
~~~

This example uses modern Spring Security's `SecurityFilterChain` and `authorizeHttpRequests`. Corresponding login and access-denied controllers/views are required. If your app's flow URLs do not sit under `/booking/**`, adjust matchers to the URLs the filter chain actually receives.

The `/access-denied` page must be publicly accessible; otherwise forwarding to it can cause a denial loop. Never redirect back to the exact protected flow/state being denied.

### 5.1. AccessDeniedHandler and AuthenticationEntryPoint

These two components have distinct responsibilities:

- **AuthenticationEntryPoint** begins the authentication process, such as redirecting to login or sending `WWW-Authenticate`.
- **AccessDeniedHandler** handles cases where the user is already authenticated but lacks sufficient permissions.

Example custom AccessDeniedHandler returning 403 for an API:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .anyRequest().authenticated()
        )
        .exceptionHandling(exceptions -> exceptions
            .accessDeniedHandler((request, response, denied) -> {
                response.sendError(
                    HttpServletResponse.SC_FORBIDDEN
                );
            })
        );

    return http.build();
}
~~~

This is an abbreviated example; the application must configure authentication mechanisms and CSRF suited to its client type. If an API uses bearer tokens, the authentication entry point typically returns 401 per API contract. If authenticated yet denied, AccessDeniedHandler returns 403.

### 5.2. Do Not Assume Every AccessDenied Requires Login

Spring Web Flow documentation notes that Spring Security handles the exception so the user can be prompted to authenticate. In modern Servlet Spring Security, the filter further distinguishes anonymous from authenticated users:

- Anonymous denied: invokes AuthenticationEntryPoint.
- Authenticated but missing permission: invokes AccessDeniedHandler.

Therefore, do not redirect every denied user to login. A logged-in account lacking APPROVER permission should receive a 403 response or an appropriate access-denied page.

## 6. Ways Actions Accidentally Swallow AccessDeniedException

A common mistake is catching all exceptions in an action so the flow always reaches an error state:

~~~java
public String approve(BookingDraft draft) {
    try {
        bookingService.approve(draft.getId());
        return "success";
    } catch (Exception ex) {
        return "error";
    }
}
~~~

This code catches AccessDeniedException too, because it is a runtime exception. The flow receives the `error` event and follows normal transitions. Spring Security never receives the original exception to invoke AuthenticationEntryPoint or AccessDeniedHandler.

A better approach is catching only business exceptions the flow can handle:

~~~java
public String approve(BookingDraft draft) {
    try {
        bookingService.approve(draft.getId());
        return "success";
    } catch (BookingConflictException ex) {
        return "conflict";
    }
}
~~~

If a booking conflict is an expected business outcome, the flow can declare a `conflict` transition to a `review-again` state. AccessDeniedException is uncaught and continues propagating outward.

### 6.1. If You Must Catch RuntimeException, Rethrow Security Exceptions

Best practice is avoiding catch-all blocks around service calls. If an adapter truly must catch broadly for logging or adding context, preserve security exceptions:

~~~java
try {
    bookingService.approve(draft.getId());
    return "success";
} catch (AccessDeniedException ex) {
    throw ex;
} catch (BookingConflictException ex) {
    return "conflict";
}
~~~

Never convert AccessDeniedException into:

- An event like `denied` or `error`.
- A validation message in MessageContext.
- A `flashScope` variable followed by re-rendering the form.
- A `false` or `null` return value that the flow interprets as action completion.
- An HTTP 200 response saying "unauthorized" if application policy expects Spring Security to handle it at the filter boundary.

## 7. Do Not Map AccessDeniedException to a Recovery State

Spring Web Flow provides **FlowExecutionExceptionHandler** to handle certain runtime exceptions inside an active flow execution. This is a flow control mechanism: handlers can transition execution to another state.

AccessDeniedException carries security semantics. Do not use an exception handler to turn it into a business transition.

Example suitable mapping for a specific business error:

~~~java
@Bean
FlowExecutionExceptionHandler bookingExceptionHandler() {
    return new TransitionExecutingFlowExecutionExceptionHandler()
        .add(BookingConflictException.class, "reviewAgain");
}
~~~

Do not add broad mappings such as:

~~~java
// Do not use broad mappings to catch everything:
handler.add(RuntimeException.class, "technicalError");
handler.add(Exception.class, "technicalError");
~~~

AccessDeniedException is a runtime exception. Mapping `RuntimeException` can intercept permission errors and send them to `technicalError`. Spring Security then never receives the exception.

### 7.1. TransitionExecutingFlowExecutionExceptionHandler May Inspect Cause Chains

The built-in TransitionExecutingFlowExecutionExceptionHandler maps exception classes to target states and may search causes along the cause chain. Consequently, mapping a broad parent class can catch a wrapped security exception.

Only map specific business exceptions that have safe recovery states. Never map AccessDeniedException, RuntimeException, Exception, or Throwable to a generic error state.

### 7.2. Custom FlowExecutionExceptionHandler Must Exclude Security Errors

If a custom handler receives FlowExecutionException and inspects the cause chain itself, ensure it rejects exceptions caused by AccessDeniedException.

Example logic inside `canHandle`:

~~~java
private boolean hasCause(
        Throwable exception,
        Class<? extends Throwable> expectedType) {

    Throwable current = exception;

    while (current != null) {
        if (expectedType.isInstance(current)) {
            return true;
        }

        Throwable next = current.getCause();
        if (next == current) {
            break;
        }
        current = next;
    }

    return false;
}

@Override
public boolean canHandle(FlowExecutionException exception) {
    if (hasCause(exception, AccessDeniedException.class)) {
        return false;
    }

    return hasCause(exception, BookingConflictException.class);
}
~~~

This illustrates exception selection criteria; a full implementation must also implement `handle` per the FlowExecutionExceptionHandler contract and execute a valid transition for accepted exceptions. Check other handlers in the same state so no trailing catch-all handler intercepts security exceptions.

## 8. Do Not Turn AccessDenied into Validation Errors or Business Results

Validation errors and authorization errors mean different things:

| Situation | Example | Handling |
|---|---|---|
| Validation | Malformed email | Stay on view-state, attach field error |
| Business rule | Booking already canceled so cannot approve | Business event or explanatory state |
| Authorization | User lacks ROLE_APPROVER | AccessDeniedException propagates to Spring Security |
| Authentication | Not logged in | AuthenticationEntryPoint |
| Infrastructure | Database timeout | Separate error/recovery policy |

For instance, "booking expired so cannot be confirmed" can be a business outcome. By contrast, "user is not allowed to confirm another tenant's booking" is an authorization denial. Never merge the two just because the UI might display a message for both.

If the service uses method security:

~~~java
@Service
public class BookingService {

    @PreAuthorize("hasAuthority('ROLE_APPROVER')")
    public void approve(UUID bookingId) {
        Booking booking = repository.findById(bookingId)
            .orElseThrow(BookingNotFoundException::new);

        authorization.checkCanApprove(
            SecurityContextHolder.getContext().getAuthentication(),
            booking
        );

        booking.approve();
    }
}
~~~

When authority is missing, method security may throw AccessDeniedException before the method body runs. If the action catches RuntimeException and returns an `error` event, it silently swallows the method security decision.

Using `@PreAuthorize` requires enabling method security via `@EnableMethodSecurity` in the application configuration. Method-level permissions complement flow security, especially when the same service is invoked from multiple entry points.

The service must also check resource-specific permissions such as owner, tenant, and record status. When policy denies access, the exception must still propagate outward across the security boundary.

## 9. Watch Out for `@ControllerAdvice` and HandlerExceptionResolver

Spring MVC has its own exception handling mechanisms, such as `@ExceptionHandler`, `@ControllerAdvice`, and `HandlerExceptionResolver`. These run inside DispatcherServlet.

If a `@ControllerAdvice` catches AccessDeniedException and returns a normal error view, DispatcherServlet has already handled the exception. The outer ExceptionTranslationFilter may no longer receive the exception to call AccessDeniedHandler.

Example to avoid if the app wants centralized Spring Security handling:

~~~java
@ExceptionHandler(AccessDeniedException.class)
public ModelAndView handleDenied(AccessDeniedException exception) {
    return new ModelAndView("booking/error");
}
~~~

This snippet can generate a Spring MVC response and bypass the configured AccessDeniedHandler policy.

Principles:

- Never catch AccessDeniedException in global MVC advice only to return HTTP 200.
- Never route the user to a flow error state.
- Never let a generic handler catch security exceptions and write a success response.
- Let Spring Security's AccessDeniedHandler handle it if you want centralized denial policies.
- If the app genuinely needs MVC-level handling, actively ensure the response preserves proper security semantics and test the entire path; never leave multiple layers competing for response ownership.

Similarly, custom servlet filters or interceptors must not catch all downstream exceptions and turn them into generic responses. A catch-all filter can block exceptions before they reach ExceptionTranslationFilter depending on filter chain order.

## 10. Access-Denied Pages Should Not Restart the Denied Flow

A faulty pattern is redirecting the user back to the exact protected flow, or starting a new flow execution hoping a different state will display the message.

Example:

~~~text
/booking/review
    ↓ AccessDeniedException
redirect /booking
    ↓ flow checks permissions again
    ↓ AccessDeniedException
redirect /booking
    ↓ infinite loop
~~~

The access-denied page should be an independent endpoint that does not enter the denied flow. It can:

- Return HTTP 403.
- Display instructions for contacting an administrator.
- Provide a correlation ID for support lookup.
- Let the user return to a safe page or dashboard.

Login and access-denied pages must be permitted by URL security rules. Never require the very role that was just denied to view the error page.

### 10.1. Do Not Leak Sensitive Information

Never expose on the error page:

- Internal role names or full authority lists.
- Policy details or another user's tenant.
- Stack traces or exception class names.
- Booking data the user is not permitted to view.
- Execution keys, session IDs, or tokens.

Display a generic message such as "You do not have permission to perform this action" along with a correlation ID. Internal logs can record enough detail for investigation per policy, without logging tokens/cookies or unnecessary data.

## 11. When Denied, Where Must the Flow and Business Logic Stop?

When the `approve` transition is denied by a secured rule, the flow must not execute that transition. If service authorization denies during an action's service call, the action must likewise never turn the exception into success or continue side effects.

A proper design ensures:

1. Security rules deny before privileged actions run, if the rule sits on the transition.
2. When services enforce object-level authorization, the service verifies permissions before writing.
3. No fake `success` or `business-error` event is emitted after denial.
4. No record, notification, or external side effect is created.
5. Spring Security receives the exception and generates a response matching current authentication.

**Never infer from an existing flow execution that the user retains permission to continue.** Roles can be revoked between requests; the listener checks at secured points, while the service must verify resource permissions before side effects.

## 12. Testing: Proving Exceptions Reach Spring Security

A unit test on a service or flow action is insufficient. You need integration tests including:

- Spring Security filter chain.
- Application's real FlowDefinitionRegistry and FlowExecutor.
- SecurityFlowExecutionListener attached to the right executor.
- FlowHandlerMapping and FlowHandlerAdapter.
- Authentication/authorities in SecurityContext.
- Real AccessDeniedHandler or AuthenticationEntryPoint.

### 12.1. Testing Anonymous Denial at Flow Start

With form login, anonymous requests to a protected URL typically redirect to login:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class BookingFlowSecurityIT {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousUserIsSentToLogin() throws Exception {
        mvc.perform(get("/booking"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrlPattern("**/login"));
    }
}
~~~

This example assumes form login and an entry point redirecting to `/login`. If the app is a REST API or uses HTTP Basic/Bearer, the result may be 401 instead of a redirect.

### 12.2. Testing Authenticated User Lacking State Permission

Suppose a flow requires ROLE_USER at the root and ROLE_MANAGER on the `review` state. A user with ROLE_USER but without ROLE_MANAGER can start the flow, yet is denied when transitioning into `review`.

Test scenario:

1. GET the flow entry URL as a ROLE_USER user.
2. Read the flow execution URL from the response/view.
3. POST the `next` event with the same session and a valid CSRF token.
4. Verify the response is denied per configuration, typically 403.
5. Verify the flow does not render `review`.
6. Verify no privileged `review` action was invoked.

Do not hardcode execution keys; extract the URL generated by SWF.

### 12.3. Testing Transition Denial

The user holds ROLE_USER and ROLE_MANAGER but lacks ROLE_APPROVER. They can enter `review` but cannot approve.

~~~java
@Test
@WithMockUser(roles = {"USER", "MANAGER"})
void managerWithoutApproverCannotApprove() throws Exception {
    MvcResult start = mvc.perform(get("/booking"))
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) start.getRequest().getSession(false);

    String nextUrl = flowExecutionUrlFrom(start);

    MvcResult review = mvc.perform(
            post(nextUrl)
                .session(session)
                .with(csrf())
                .param("_eventId_next", "")
        )
        .andReturn();

    String approveUrl = flowExecutionUrlFrom(review);

    mvc.perform(
            post(approveUrl)
                .session(session)
                .with(csrf())
                .param("_eventId_approve", "")
        )
        .andExpect(status().isForbidden());

    verify(bookingService, never()).approve(any());
}
~~~

This is an integration test skeleton; the helper `flowExecutionUrlFrom` must parse the execution URL rendered by the app's real view. Event names and paths must match the flow definition. The test must load the real filter chain and security listener; do not mock away the layer being verified.

### 12.4. Verifying Zero Side Effects

Beyond status codes, verify:

- `bookingService.approve` is never called if a transition-level secured rule denies before the action.
- If service-level authorization denies, the transaction writes nothing.
- The booking remains in its prior status.
- No emails, message broker events, or success notifications are sent.
- The flow does not transition to `approved` or `technicalError`.
- AccessDeniedHandler is invoked exactly once per application policy.

Returning 403 while the database still ends up with an approved record is a critical bug. Tests must observe both HTTP responses and business data.

### 12.5. Testing That Catch-All Handlers Do Not Swallow Exceptions

If the app has custom actions or FlowExecutionExceptionHandlers, write tests confirming:

- AccessDeniedException is not converted into an `error` event.
- Business handlers do not accept exceptions caused by AccessDeniedException.
- Exceptions are not routed to a `technicalError` state.
- Spring Security still produces a 403 response or login challenge.

## 13. Diagnosing When AccessDenied Does Not Reach the Right Place

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Routed to `technicalError` instead of 403 | Action or FlowExecutionExceptionHandler catches too broadly | Search for `catch Exception/RuntimeException` and catch-all mappings |
| Anonymous sees a 500 error page | Exception wrapped or mishandled by MVC resolver | Inspect stack trace and exception chain |
| Logged-in user stuck in login redirect loop | AccessDenied confused with authentication or access-denied page not public | Check AuthenticationTrustResolver, entry point, and URL rules |
| User lacking role still enters state | SecurityFlowExecutionListener not attached to right executor | Check which executor FlowHandlerAdapter uses |
| Has `secured` but no 403 | A layer caught/converted the exception before filter handled it | Check actions, handlers, `@ControllerAdvice`, and servlet filters |
| AccessDeniedHandler does not run | ExceptionTranslationFilter misses exception or request outside filter chain | Check filter chain, servlet mapping, and exception resolvers |
| 403 response yet action still writes data | Side effect occurred before authorization or transaction failed to roll back | Check ordering of authorization/service/transaction |
| Access-denied page loops redirects | Access-denied endpoint also protected or redirects to denied flow | Permit error page and use an independent endpoint |
| Tests pass but runtime fails | Tests bypass filter chain or use a different executor | Run full integration context matching deployment |

### 13.1. Checking Filter Order

Spring Security uses SecurityFilterChain to wrap requests. ExceptionTranslationFilter must be inside the chain handling the flow URL and wrap downstream execution. If a custom filter sits in the wrong order or catches downstream exceptions, it can block exceptions from reaching the security translation filter.

Enable DEBUG logging for Spring Security in development to inspect registered filter chains. Avoid enabling sensitive logging in production where logs might capture request data, cookies, or tokens.

### 13.2. Checking Exception Resolvers

If logs show DispatcherServlet already resolved AccessDeniedException into a view, ExceptionTranslationFilter may never receive the exception. Audit `@ControllerAdvice`, `@ExceptionHandler`, and `HandlerExceptionResolver` beans with catch-all scope.

### 13.3. Checking the Right FlowExecutor

An application may have multiple FlowExecutors or multiple web application contexts. Ensure the executor used by FlowHandlerAdapter has SecurityFlowExecutionListener. Do not just verify the bean exists; verify that bean is wired into the exact executor serving the URL.

## 14. Hands-On Exercise: Protecting the `approve` Operation

Create a `booking` flow consisting of `details`, `review`, and `approved`.

**Policy:**

- ROLE_USER can start the flow.
- ROLE_MANAGER can enter `review`.
- ROLE_APPROVER can execute `approve`.
- The service allows approvers to handle only bookings within their assigned scope.

**Implementation requirements:**

1. Configure SecurityFilterChain to protect the `/booking` URL.
2. Configure public access to login and access-denied pages.
3. Place secured rules on the root flow, `review` state, and `approve` transition.
4. Attach SecurityFlowExecutionListener to the FlowExecutor used by the MVC adapter.
5. In actions, catch only BookingConflictException or specific business exceptions.
6. Never catch AccessDeniedException to emit a `denied` event.
7. Never map RuntimeException or Exception to `technicalError`.
8. If a custom FlowExecutionExceptionHandler inspects cause chains, exclude AccessDeniedException.
9. Never let catch-all `@ControllerAdvice` turn AccessDenied into HTTP 200.
10. Write MockMvc tests for anonymous, USER lacking MANAGER, MANAGER lacking APPROVER, and valid APPROVER.
11. Send the `approve` event directly to prove server-side transition rules work.
12. Verify the service writes no data when permission is denied.
13. Verify AccessDeniedHandler returns 403 for authenticated users lacking permission.
14. Verify AuthenticationEntryPoint handles anonymous users per login/API policy.

### Self-Check Questions

**1. Why must AccessDeniedException exit the flow?** So Spring Security can recognize it and translate it into login/401 or access-denied/403 based on the current Authentication.

**2. How is a logged-in user lacking ROLE_APPROVER typically handled?** AccessDeniedHandler handles it, usually returning 403 or an access-denied page.

**3. What happens when an anonymous user is denied at a protected flow?** Spring Security normally invokes AuthenticationEntryPoint to prompt for authentication.

**4. Does ExceptionTranslationFilter decide whether a user can enter a state?** No. It translates security exceptions into HTTP responses; decisions are made by authorization components like SecurityFlowExecutionListener.

**5. Why is catching `Exception` in an action dangerous?** Because AccessDeniedException is a runtime exception and could be turned into a business event, preventing Spring Security from receiving it.

**6. Should RuntimeException be mapped to `technicalError`?** No. That mapping can catch AccessDeniedException and break the security boundary.

**7. Does FlowExecutionExceptionHandler replace AccessDeniedHandler?** No. One controls exceptions inside flow execution; the other handles security responses at the HTTP boundary.

**8. Why should tests send events directly?** Because hiding a button in the UI does not secure a transition; users can craft event requests themselves.

**9. What can happen if `@ControllerAdvice` catches AccessDeniedException?** Spring MVC may resolve the exception before it exits to the filter chain, preventing AccessDeniedHandler from running.

**10. Why check the database after a 403 response?** To ensure the denied operation produced no side effects before authorization completed.

## 15. Pre-Release Checklist

- [ ] SecurityFilterChain covers exact flow URLs and servlet mappings.
- [ ] The FlowExecutor used by FlowHandlerAdapter has SecurityFlowExecutionListener.
- [ ] Secured rules are placed properly on flows, states, and transitions.
- [ ] AccessDeniedException is not caught and converted into events or normal messages.
- [ ] Actions catch only specific business exceptions.
- [ ] FlowExecutionExceptionHandler does not map AccessDeniedException or overly broad parent classes.
- [ ] Custom handlers inspect cause chains and exclude security exceptions.
- [ ] `@ControllerAdvice` does not accidentally resolve AccessDeniedException before Spring Security.
- [ ] Custom servlet filters do not swallow downstream exceptions.
- [ ] Anonymous users are routed to AuthenticationEntryPoint per policy.
- [ ] Authenticated users lacking permissions are handled by AccessDeniedHandler.
- [ ] Login and access-denied pages are not protected in a way that causes redirect loops.
- [ ] Users are never sent to a denied flow state to display errors.
- [ ] Stack traces, internal authorities, tenant data, and execution keys are never leaked.
- [ ] Services check resource permissions before side effects.
- [ ] Tests cover anonymous, state denial, transition denial, and service-level denial.
- [ ] Tests send events directly and verify zero side effects.
- [ ] Tests use the real filter chain, flow executor, and listener matching runtime.
- [ ] Logs and audits provide investigation info without tokens/cookies.

**Key takeaway:** Spring Web Flow uses SecurityFlowExecutionListener to check permissions at flows, states, and transitions. When permission is denied, AccessDeniedException must propagate out of the execution stack for Spring Security to handle. Anonymous users typically go through AuthenticationEntryPoint; logged-in users lacking permissions go through AccessDeniedHandler. Do not catch this exception in actions, map it to error states, or let MVC catch-all handlers treat it as a normal error. Test both HTTP responses and the absence of side effects to guarantee the security boundary holds.

### References

- [Spring Web Flow 3.0 Reference — Securing Flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
- [Spring Web Flow 2.5.1 Reference — Securing Flows](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/)
- [Spring Web Flow 3.0.1 API — SecurityFlowExecutionListener](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/security/SecurityFlowExecutionListener.html)
- [Spring Web Flow 3.0 API — FlowExecutionExceptionHandler](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/engine/FlowExecutionExceptionHandler.html)
- [Spring Security Reference — Architecture and ExceptionTranslationFilter](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — ExceptionTranslationFilter API](https://docs.spring.io/spring-security/reference/7.1/api/java/org/springframework/security/web/access/ExceptionTranslationFilter.html)
- [Spring Security Reference — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
