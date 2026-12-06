# Testing CSRF Tokens for State-Changing Requests

A Spring Web Flow application typically processes data across multiple requests: a user opens a screen, fills out a form, moves between steps, confirms, or cancels. When an application uses session/cookie-based authentication, the browser can automatically send credentials along with requests. An attacker can exploit this behavior to trick the browser into sending an unintended state-changing request. This attack is **Cross-Site Request Forgery (CSRF)**.

Spring Security protects state-changing requests with a **CSRF token**. In Spring Web Flow, every POST/PUT/PATCH/DELETE reaching FlowExecutor that can alter the execution or business data must go through token verification. A flow execution key, event ID, or flow continuation URL does not replace a CSRF token.

This lesson belongs to the **Integration Testing** chapter of the **SPRING_WEB_FLOW** module. It ties together states, events, transitions, form binding, validation, scopes, Spring MVC, subflows, and flow execution recovery. You will configure protection, include tokens in form/Ajax requests, test the filter chain, and write integration tests for missing, invalid, and valid tokens.

After this lesson, you will be able to:

1. Explain why flow continuation requests need CSRF protection when using session/cookie authentication.
2. Distinguish a CSRF token from a flow execution key, event ID, session ID, and authentication.
3. Ensure JSP/Spring Form Tags submit the token when firing Web Flow events.
4. Send the token via header or form data when using Ajax.
5. Maintain CSRF protection across parent flows, subflows, and FlowExecutor URLs.
6. Test missing, invalid, and valid tokens, safe requests, and Ajax requests using Spring Security Test/MockMvc.
7. Handle expired tokens, session changes, and 403 responses without accidentally re-executing write operations.

## 1. How Does CSRF Happen in a Multi-Step Flow?

Suppose a user is logged into an ordering application. The browser holds the session cookie and automatically sends it to the application's domain. The user opens a malicious external page. That page attempts to send a POST to the endpoint handling the checkout flow, such as an order-confirmation event.

If the server only checks the session cookie, the request may look like it came from the authenticated user. The browser sends cookies automatically; it does not prove the user intentionally clicked the confirm button inside the application.

A CSRF token adds an unpredictable value that an external page cannot read across origins. The server compares the received token against the valid token bound to the request/session or configured repository. Requests missing or carrying an invalid token are rejected before any Web Flow event is processed.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Spring App
    participant S as Spring Security
    participant W as Spring Web Flow

    U->>B: Log in and open checkout flow
    B->>A: GET flow screen
    A-->>B: HTML + CSRF token + flowExecutionUrl
    U->>B: Click Confirm
    B->>S: POST flowExecutionUrl + event + CSRF token
    S->>S: Validate token
    alt Valid token
        S->>W: Allow request to continue
        W->>W: Process confirm event
        W-->>B: Flow response
    else Missing or invalid token
        S-->>B: 403 Forbidden
        Note over W: Flow event is not processed
    end
```

The enforcement point usually sits in the Spring Security filter chain, before the request reaches Spring MVC/FlowExecutor. Thus, with an invalid token, the confirm transition and order-placement action never execute.

### Why Do Multi-Step Flows Still Need Tokens?

Each form submission can:

- Update the model in flowScope or viewScope.
- Transition to another view-state.
- Invoke a subflow.
- Persist data or trigger side effects.
- End the flow execution.

A request might only change states yet still mutate execution state. Protect those requests whenever they rely on automatic browser credentials.

## 2. Distinguishing the CSRF Token from Other Identifiers

The values below frequently appear together in a Web Flow request, yet serve distinct purposes:

| Value | Purpose | Replaces CSRF Token? |
| --- | --- | --- |
| CSRF token | Proves the request carries a token issued to a valid app page | This is the value checked for CSRF |
| Flow execution key/URL | Identifies which execution to resume | No |
| Event ID, e.g. _eventId_confirm | Selects a transition/event in the flow | No |
| Session cookie | Identifies the authenticated session | No |
| Authentication principal | Identifies the logged-in user | No |
| Authorization check | Determines whether the user has permission to act | No |

A URL like flowExecutionUrl may contain an execution key. While attackers cannot read same-origin page content without another vulnerability, you must not treat an execution key as a CSRF mechanism. URLs can leak through logs, browser history, referrers, or shared links; CSRF tokens must travel via their own mechanism.

CSRF also does not replace authorization. A request with a valid token must still verify the user is authorized to confirm that specific order.

## 3. HTTP Methods and State-Changing Principles

Under Spring Security's standard default CSRF configuration, safe methods GET, HEAD, TRACE, and OPTIONS normally do not require a CSRF token; state-changing methods such as POST, PUT, PATCH, and DELETE are checked.

Accordingly, flow design should follow:

- GET is used to open pages, render views, or read data.
- POST is used to submit events that alter execution or business data.
- PUT, PATCH, and DELETE, if used by the app, also require tokens per security configuration.
- Never place confirmation, booking cancellation, payment, or data mutation operations on GET.

Flow example:

```xml
<view-state id="reviewOrder" view="checkout/review">
    <transition on="edit" to="enterDetails"/>
    <transition on="confirm" to="submitOrder"/>
    <transition on="cancel" to="cancelled"/>
</view-state>

<action-state id="submitOrder">
    <evaluate expression="orderService.submit(order)"/>
    <transition on="success" to="completed"/>
</action-state>
```

The confirm and cancel events are sent via POST from a form. Rendering the reviewOrder screen via GET must never auto-submit or auto-cancel an order.

**Note:** Spring Security decides which requests need a token based on the HTTP method and matcher configuration, not by inspecting which XML events mutate business state. If an app uses GET to send side-effecting events, the default filter will not protect those events. Fix the HTTP method design rather than relying on event names.

## 4. Enabling CSRF Protection in Spring Security

In modern Spring Security applications, CSRF protection is enabled by default for standard web configurations. You can configure it explicitly so the policy is clear to readers:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/assets/**").permitAll()
            .anyRequest().authenticated()
        )
        .csrf(Customizer.withDefaults());

    return http.build();
}
```

This is an illustrative configuration for Spring Security 6.x. Applications must add login policies, authorization rules, and matchers fitting real URLs. In older versions or XML namespace configs, syntax differs, yet the principle remains letting the CSRF filter guard endpoints receiving flow requests.

### Do Not Exclude FlowExecutor from the CSRF Matcher

A dangerous mistake is adding a broad exception ignoring all `/flows/**`, `/webflow/**`, or event-handling endpoints because "Web Flow already has an execution key." Execution keys do not stop CSRF. If FlowExecutor accepts POSTs authenticated via session cookies, those requests still need tokens.

Only exclude an endpoint for a concrete architectural reason—such as a stateless API that does not rely on browser-sent credentials and uses a proper alternative auth scheme. Never create app-wide exemptions just to silence a 403 on a form.

### The Filter Chain Must Cover Actual URLs

Check mappings for DispatcherServlet, FlowHandlerMapping, and FlowExecutor in the application. Spring Security must apply to the URL the browser actually POSTs to, not only the display page URL. If requests enter a different servlet path or a separate filter chain, inspect ordering and matchers accordingly.

## 5. How Are Tokens Stored and Verified?

Spring Security uses CsrfTokenRepository to save and load tokens. The default configuration relies on the HTTP session (HttpSessionCsrfTokenRepository) in many traditional servlet setups. When rendering forms, the app embeds the token into HTML; on submit, the browser returns it in a parameter or header per policy.

Two common models:

| Repository | Token Storage | Typical Browser Submission |
| --- | --- | --- |
| HttpSessionCsrfTokenRepository | Server-side HTTP session | Hidden form parameter or request header |
| CookieCsrfTokenRepository | CSRF cookie, often named XSRF-TOKEN | X-XSRF-TOKEN header or configured parameter |

CookieCsrfTokenRepository is helpful for SPAs/Ajax because JavaScript can read the token cookie to populate a header. Cookies must be configured carefully; if JavaScript must read the cookie, it cannot be marked HttpOnly. Never expose the session cookie to JavaScript merely to handle CSRF.

### Tokens May Be Deferred or Rotated

Some modern Spring Security versions use deferred tokens and token masking to mitigate BREACH attacks. Consequently, how tokens appear in request attributes/HTML can vary across versions. Rely on Spring Security's integration with Spring MVC form tags or fetch CsrfToken via version-appropriate APIs rather than reconstructing tokens manually.

After login, logout, or session changes, tokens may be cleared and regenerated. Pages/JavaScript holding stale tokens will receive 403 on the next request. Re-render or fetch a fresh token following the app's auth flow.

## 6. Including Tokens in JSP Using Spring Form Tags

For JSPs using Spring Form Tags, Spring MVC provides RequestDataValueProcessor. When Spring Security's CsrfRequestDataValueProcessor is properly integrated, `<form:form>` automatically injects a hidden CSRF field into the form.

Example:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="order"
           action="${flowExecutionUrl}"
           method="post">

    <form:input path="deliveryNote"/>

    <button type="submit" name="_eventId_confirm" value="">
        Confirm Order
    </button>

    <button type="submit" name="_eventId_cancel" value="">
        Cancel
    </button>
</form:form>
```

In the example, flowExecutionUrl is the execution continuation URL; _eventId_confirm and _eventId_cancel choose the event. The CSRF token is a separate field inserted by Spring Security/MVC integration.

**Do not look only at JSP source to assume the token is sent.** Inspect rendered HTML or Network requests to verify the actual form contains the hidden token field. If RequestDataValueProcessor is not wired or the view skips Spring Form Tags, the token may not appear automatically.

### Plain HTML Forms

For hand-written HTML forms, add a hidden field from the CsrfToken exposed by Spring Security in the request:

```jsp
<form action="${flowExecutionUrl}" method="post">
    <input type="hidden"
           name="${_csrf.parameterName}"
           value="${_csrf.token}"/>

    <input name="deliveryNote" type="text"/>

    <button type="submit" name="_eventId_confirm" value="">
        Confirm
    </button>
</form>
```

In production JSPs, escape values placed inside HTML attributes using `c:out` or an appropriate escaping mechanism. Check the exact `_csrf` attribute name and exposure behavior against your running Spring Security version.

If `form:form` already inserts the token automatically, do not blindly add a second hidden field with the same name. A form only needs to send a valid token matching the configured contract.

## 7. Combining flowExecutionUrl, Event ID, and Token

A Web Flow POST request typically needs all three parts:

1. **Current execution URL** so FlowExecutor resumes the right flow execution.
2. **Event parameter** so Web Flow selects the transition.
3. **CSRF token** so Spring Security validates the request.

Conceptual payload example:

```text
POST /app/flowExecution?execution=e1s4

deliveryNote=Deliver+during+business+hours
_eventId_confirm=
_csrf=<token>
```

The default CSRF parameter name is commonly `_csrf`, though it can change per repository/configuration. `execution=e1s4` is illustrative only; real URLs must come from the rendered view.

If the execution key is missing, the flow may fail to resume the right execution. If the event ID is missing, Web Flow does not know which event was fired. If the CSRF token is missing, Spring Security rejects the request before Web Flow handles it. These are three distinct failures requiring separate diagnosis.

## 8. Sending CSRF Tokens in Ajax/fetch

When using Ajax to submit a Web Flow event, send the token in one of two ways: inside FormData like a hidden form field, or via a server-accepted HTTP header.

### Option A: Send Hidden Field Inside FormData

If the form already includes the hidden token, `new FormData(form)` includes it in the payload:

```javascript
async function submitFlowEvent(form, eventName) {
    const body = new FormData(form);
    body.set("_eventId_" + eventName, "");

    const response = await fetch(form.action, {
        method: "POST",
        credentials: "same-origin",
        body
    });

    return response;
}
```

This example assumes the token parameter is already inside the form (such as `_csrf`). Do not manually set `Content-Type` when sending `FormData`; the browser must add the multipart boundary itself.

### Option B: Send Token via Header

A page can render the token and header name as meta tags:

```jsp
<meta name="_csrf" content="${_csrf.token}"/>
<meta name="_csrf_header" content="${_csrf.headerName}"/>
```

JavaScript reads both values and sends the header:

```javascript
async function postFlowEvent(form, eventName) {
    const tokenElement =
        document.querySelector('meta[name="_csrf"]');
    const headerElement =
        document.querySelector('meta[name="_csrf_header"]');

    if (!tokenElement || !headerElement) {
        throw new Error("Page did not provide a CSRF token");
    }

    const headers = {};
    headers[headerElement.content] = tokenElement.content;

    const body = new FormData(form);
    body.set("_eventId_" + eventName, "");

    return fetch(form.action, {
        method: "POST",
        credentials: "same-origin",
        headers,
        body
    });
}
```

The header name depends on CsrfTokenRepository and configuration. With CookieCsrfTokenRepository, it is commonly `X-XSRF-TOKEN`; with the session repository, the default header is commonly `X-CSRF-TOKEN`. Read the exposed `headerName` rather than hardcoding whenever possible.

If the token is already inside FormData, Option A works without adding a header. If using headers, make sure header name and token match server config. Never put tokens in query strings or URLs.

### Handling 403 Responses

Ajax clients must distinguish a 403 CSRF/authentication/authorization error from a successful fragment response:

```javascript
const response = await postFlowEvent(form, "confirm");

if (response.status === 403) {
    // Show message and ask user to reload/sync token.
    // Do not automatically resend the confirm operation.
    throw new Error("Request rejected; please reload the page and try again.");
}

if (!response.ok) {
    throw new Error("Unable to process flow request.");
}
```

Never parse a 403 error page or login page into a resultsPanel. Never auto-retry a confirm event with an old token; side-effecting operations require explicit re-confirmation by the user after token/session refresh.

## 9. Cookie Repository, SameSite, and Defense in Depth

For SPAs or JavaScript-heavy apps, you may choose CookieCsrfTokenRepository. Illustrative configuration:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Bean
SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
    CookieCsrfTokenRepository repository =
        CookieCsrfTokenRepository.withHttpOnlyFalse();

    http
        .authorizeHttpRequests(authorize -> authorize
            .anyRequest().authenticated()
        )
        .csrf(csrf -> csrf
            .csrfTokenRepository(repository)
        );

    return http.build();
}
```

`withHttpOnlyFalse()` lets JavaScript read the CSRF cookie to set headers. Use this option only when clients need to read the cookie and you understand XSS risks: if an XSS vulnerability exists, malicious same-origin scripts can read the token. CSRF tokens do not defend against XSS.

SameSite cookies reduce certain cross-site requests, yet serve only as a supplemental defense. They do not replace tokens because browser behavior, navigation paths, subdomains, and integration needs vary. CORS also does not replace CSRF: CORS governs cross-origin response reading/sharing, whereas CSRF focuses on requests sent by browsers with ambient credentials.

Beyond tokens, apps still need HTTPS for authenticated sessions; properly configured Secure, HttpOnly, and SameSite session cookies; output encoding and XSS defenses; per-order/resource authorization; Origin/Referer checks as extra defense if appropriate; and never logging CSRF tokens or putting them in URLs.

## 10. Protecting Every State-Changing Event, Including Subflows

When a parent flow calls a subflow, browser requests still target the flow execution endpoint. Events inside the child such as continue, confirm, and cancel are also typically sent via POST to the active execution URL.

Example:

```xml
<subflow-state id="payment" subflow="payment">
    <input name="orderId" value="flowScope.order.id"/>
    <transition on="approved" to="completeOrder"/>
    <transition on="cancelled" to="paymentCancelled"/>
</subflow-state>
```

Forms inside the child flow must also send CSRF tokens. There is no separate token per child unless custom-built; normally requests are checked by Spring Security using the active repository/token.

Review: forms in the initial view-state; forms in review/confirm view-states; cancel and back buttons if sent via POST; events inside subflows; Ajax pagination/filtering requests that mutate flow execution; upload endpoints or flow helper endpoints if any; and POST flow-launch requests if that endpoint alters state.

An internal transition might not write to a database yet still mutates flow execution. If the request uses POST inside the security filter chain, it must still send the token.

## 11. Avoiding Broad CSRF Exclusions for FlowExecutor

When hitting a 403, developers sometimes add a matcher ignoring CSRF across all flow URLs. That removes protection right where it is needed.

Avoid configurations like:

```java
// Do not use broad exemptions like this for session-backed flow endpoints.
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/flow/**")
);
```

If an endpoint genuinely needs CSRF exemption, prove it does not rely on browser-sent ambient credentials and has alternative protection. For session-cookie-based Web MVC flows, form events should remain protected.

If the app has stateless APIs using bearer tokens in the Authorization header where browsers do not attach credentials automatically, evaluate those endpoints separately under your threat model. Never generalize that reasoning to session-backed Web Flow forms.

## 12. CSRF and Validation/Binding Are Two Separate Layers

The CSRF filter runs before Web Flow binds forms or processes events. Therefore:

| Situation | Processing Layer | Typical Outcome |
| --- | --- | --- |
| Missing/invalid token | Spring Security CSRF filter | 403; flow event does not run |
| Valid token but wrong field type | Web Flow binding/conversion | Binding error; view may re-render |
| Valid token but data breaks rules | Web Flow validation | Validation message; transition may not complete |
| Valid token and data, user lacks permission | Authorization/service | 403 or denial outcome per policy |
| Valid token, valid data, service succeeds | Flow/action/service | Transition and side effects per design |

Never fix binding bugs by disabling CSRF. Never fix CSRF 403 errors by swapping validators. Read response statuses and filter chain logs to see which layer blocked the request.

### Validation Failure Is No Reason to Skip Tokens

When a user submits invalid form data, the request is still a POST and needs a token. The token proves the request came from a legitimate page; validation checks whether the data meets rules. Both checks serve distinct purposes.

## 13. Integration Testing with MockMvc and Spring Security Test

Unit tests on actions or transitions cannot prove the CSRF filter works. You must test requests passing through **the real security filter chain** before reaching FlowExecutor.

Spring Security Test provides the `csrf()` request post-processor to attach a valid token in MockMvc. You can use `csrf().useInvalidToken()` to simulate a bad token and `csrf().asHeader()` to test header submission. Verify exact APIs against your project's `spring-security-test` version.

Example testing a POST event:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@Test
void confirmRequiresValidCsrfToken() throws Exception {
    mockMvc.perform(post(flowExecutionUrl)
            .param("_eventId_confirm", ""))
        .andExpect(status().isForbidden());

    mockMvc.perform(post(flowExecutionUrl)
            .param("_eventId_confirm", "")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());

    MvcResult accepted = mockMvc.perform(post(flowExecutionUrl)
            .param("_eventId_confirm", "")
            .with(csrf()))
        .andReturn();

    // Assert response/state per the app's PRG and view strategy.
    assertThat(accepted.getResponse().getStatus()).isNotEqualTo(403);
}
```

The final assertion illustrates the concept; actual Web Flow response status may be a redirect or another status depending on view/PRG settings. In project tests, assert outcomes matching the flow, inspecting state/actions rather than assuming every valid POST returns 200.

### Testing Header Submission for Ajax

```java
@Test
void ajaxEventAcceptsConfiguredCsrfHeader() throws Exception {
    MvcResult result = mockMvc.perform(post(flowExecutionUrl)
            .param("_eventId_search", "")
            .with(csrf().asHeader()))
        .andReturn();

    assertThat(result.getResponse().getStatus()).isNotEqualTo(403);
}
```

This test assumes the test post-processor's default header matches repository/configuration. If the app uses a custom header or cookie repository, verify exact header names and cookies in the request.

### Keeping Session and Execution URL Consistent

A realistic integration test should:

1. Send GET to open the flow.
2. Extract the session and flowExecutionUrl from the rendered response/view.
3. Extract the real CSRF token from HTML or request attributes.
4. Send POST with the same session, execution URL, and event ID.
5. Resend without a token to confirm 403.
6. Assert actions/services are not invoked when the token is invalid.
7. Send a valid token and assert the flow transitions or the service runs exactly once.

Never use a fabricated execution URL or a fresh session per step when testing a single flow execution.

## 14. Mandatory Test Suite for CSRF Tokens

| ID | Scenario | What Must Be Verified |
| --- | --- | --- |
| T1 | GET opens flow | Page renders; token is generated/exposed per config |
| T2 | GET without token | Safe read/render request is not blocked by CSRF filter |
| T3 | POST event missing token | 403; transition does not run |
| T4 | POST event with invalid token | 403; action/service is not called |
| T5 | POST event with valid token | Request passes filter and Web Flow processes event |
| T6 | POST confirm | Token checked before order-writing action |
| T7 | POST cancel | Token still required if request uses session |
| T8 | POST event inside subflow | Child events are protected |
| T9 | Ajax sends token parameter | Filter accepts valid token |
| T10 | Ajax sends token header | Filter accepts right header per repository |
| T11 | Stale token after login/logout | Client fetches fresh token or handles 403 |
| T12 | Expired session | Does not auto-reconfirm with stale execution/token |
| T13 | Flow URL outside expected matcher | Test detects filter chain does not cover endpoint |
| T14 | Custom matcher/ignore rule | Does not accidentally exempt FlowExecutor from CSRF |
| T15 | GET with side effects | Architecture/test catches state mutation on wrong method |
| T16 | Two distinct executions | Tokens/sessions are not cross-mixed |
| T17 | Valid token yet user lacks permission | Authorization still rejects |
| T18 | Valid token yet binding error | Binding error handled separately, not CSRF 403 |
| T19 | 403 response in Ajax | Client displays error, does not parse as fragment |
| T20 | Retry after 403 | Does not auto-repeat write business event |

### Asserting Side Effects Do Not Run on Invalid Tokens

Checking status 403 alone may be insufficient if filter chain setup or test wiring bypasses the intended action. Mock the service and verify it was never called:

```java
verify(orderService, never()).submit(any());
```

For requests with a valid token, assert the service runs exactly once when the flow reaches the action-state. This is strong evidence that the CSRF filter stands ahead of business logic.

## 15. Testing Rendered HTML Forms

Server-side token processor tests should inspect actual HTML:

- Form action is the current flowExecutionUrl.
- Form uses POST method for state-changing events.
- A hidden input carries the right CSRF parameter name.
- Event submitters are named `_eventId_<event>`.
- No conflicting duplicate CSRF hidden fields exist.
- Token is not placed inside URLs.
- When using Spring Form Tags, verify RequestDataValueProcessor actually inserts the token.

For plain HTML views, verify the hidden input generated from CsrfToken. For JSF views, verify how JSF forms/Ajax requests integrate tokens with Spring Security; never assume Spring Form Tags and JSF behave identically.

HTML snapshot checks are useful, yet real HTTP integration tests remain essential to prove the server rejects bad tokens.

## 16. Expired Tokens, Login/Logout, and Flow Recovery

CSRF tokens can become invalid after session invalidation, logout/login, or token rotation. Flow executions can also expire independently. These states are not identical:

| Error | Symptom | Recovery Approach |
| --- | --- | --- |
| Missing/invalid CSRF token | 403 from security filter | Reload page / refresh token per app mechanism |
| Expired session | May redirect to login or return 401/403 per config | Re-authenticate; launch or recover flow per policy |
| Expired execution | FlowExecutor cannot resume execution | Launch fresh flow or restore durable draft |
| Invalid event | Flow finds no matching transition | Display flow/event error and inspect state |
| Authorization failure | User lacks permission on resource | Deny access; do not merely refresh token |

When Ajax receives 403, never auto-resend confirm with the old token. Display a notice, reload the page or fetch a new token, confirm the execution is still valid, and ask the user to retry. For critical write operations, the service still needs idempotency to prevent duplicates from refreshes or double-clicks.

If the session expires after an earlier request already created the order, retries must query order status by an idempotency/correlation key before creating a new one. CSRF protection does not replace transactions or idempotency.

## 17. Step-by-Step Diagnosis of 403 Errors

When a Web Flow request receives 403, pinpoint which layer rejected it.

```mermaid
flowchart TD
    A["Web Flow POST event gets 403"] --> B{"Did request hit the right SecurityFilterChain?"}
    B -->|No| C["Check servlet mapping and filter chain matchers"]
    B -->|Yes| D{"Was a CSRF token sent?"}
    D -->|No| E["Check hidden field, RequestDataValueProcessor, or Ajax"]
    D -->|Yes| F{"Do parameter/header match repository?"}
    F -->|No| G["Compare parameterName, headerName, and cookie"]
    F -->|Yes| H{"Are token and session still valid?"}
    H -->|No| I["Refresh token/session; handle expired execution"]
    H -->|Yes| J["Check authorization, access denied handler, and logs"]
```

Diagnostic checklist:

1. Confirm request method is POST/PUT/PATCH/DELETE as expected.
2. Confirm the actual URL is protected by the Spring Security filter chain.
3. Check Network requests for a token parameter or header.
4. Compare parameter/header names against CsrfToken.
5. Verify the session cookie was sent and the session still exists.
6. Check whether the token became stale after login/logout.
7. Check for any custom CsrfTokenRepository or RequestMatcher.
8. Inspect logs/access denied handler to distinguish CSRF from authorization.
9. Verify JavaScript didn't accidentally construct FormData without the token.
10. Only after the filter accepts the request should you investigate Web Flow events/transitions.

Never log full token values. For correlation, log safe metadata such as request ID, endpoint, method, CSRF validation outcome, and session status.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking flow execution key is a CSRF token | Cross-site requests can still leverage session cookies | Send and verify a dedicated CSRF token |
| Putting confirm event on GET | Default filter may skip token checks on GET | Use POST for state-changing events |
| Ignoring CSRF on all FlowExecutor URLs | All session-backed events lose protection | Keep filter protecting flow endpoints |
| Assuming form:form always emits tokens in every setup | Requests miss token and receive 403 | Verify RequestDataValueProcessor and rendered HTML |
| Using plain HTML form without hidden input | POST lacks token | Add hidden field from CsrfToken |
| Ajax sends only execution URL and event | Missing token header/parameter | Add token to FormData or header |
| Hardcoding header mismatched with repository | Server cannot locate token | Use actual headerName/config |
| Treating SameSite or CORS as CSRF replacements | Unprotected cross-site request paths remain | Use tokens plus layered defenses |
| Disabling CSRF to fix 403 errors | Removes protection for session requests | Fix form, token, and filter chain |
| Auto-retrying confirm after 403 | May repeat side effects when state is unclear | Refresh token and confirm deliberately |
| Testing only valid tokens | Fails to catch disabled filters | Test missing, invalid, and valid tokens |
| Testing filter without testing FlowExecutor | Fails to prove event/action didn't run on bad token | Assert state and service invocations |

## 19. Practice Exercise: Protecting a Checkout Flow and Payment Subflow

Build an integration test for a checkout flow that invokes a payment subflow.

Requests to protect:

1. POST continue from the shipping address screen.
2. POST choosePayment to launch the subflow.
3. POST confirm inside the payment child flow.
4. POST cancel or back inside the child flow.
5. POST placeOrder in the parent flow.
6. Ajax POST search or refresh if that event mutates flow execution.

Requirements:

- Configure Spring Security to protect FlowExecutor URLs.
- Forms use flowExecutionUrl and submit the CSRF token.
- Ajax sends the token parameter or header per repository.
- Write tests for missing token, invalid token, and valid token.
- With an invalid token, assert payment/order services are never called.
- With a valid token, assert the right transition and service invocation occur.
- Verify 403 responses are not parsed as UI fragments by the client.
- Test token behavior after login/logout and session timeout.
- Confirm GET events trigger no side effects.
- Do not add broad ignore matchers for flow endpoints.

Expected deliverables include SecurityFilterChain configuration, a JSP or HTML view, an Ajax helper, MockMvc tests, and a test results table. Note the Spring Security/Spring Web Flow versions for API alignment.

## 20. Pre-Completion Checklist

- [ ] CSRF protection is enabled for session/cookie-authenticated apps.
- [ ] Actual FlowExecutor URLs are covered by SecurityFilterChain.
- [ ] Flow endpoints are not exempted from CSRF merely because they use execution keys.
- [ ] State-changing requests use POST/PUT/PATCH/DELETE appropriately.
- [ ] GET only renders/reads and causes no side effects.
- [ ] JSP/Spring Form Tags submit tokens via RequestDataValueProcessor or hidden fields.
- [ ] Plain HTML forms contain a hidden token with the exact parameter name.
- [ ] Ajax sends tokens via FormData or header matching the repository.
- [ ] flowExecutionUrl, event ID, and CSRF token are handled as three distinct values.
- [ ] Subflow events and cancel/back events are also protected.
- [ ] CSRF 403 is distinguished from binding, validation, authentication, and authorization.
- [ ] Clients do not auto-retry write events after 403 using stale tokens.
- [ ] Tests cover missing, invalid, and valid tokens, headers, form parameters, and GET requests.
- [ ] Tests confirm actions/services do not execute when tokens are invalid.
- [ ] Tokens never appear in URLs, logs, or shared data.
- [ ] Session/token rotation and execution expiry have clear recovery paths.

**Conclusion:** In Spring Web Flow, CSRF tokens protect requests that browsers send with session/cookie credentials to resume executions and fire events. Keep **flow execution URL**, **event ID**, and **CSRF token** distinct; use POST for state-changing actions; include tokens in forms and Ajax requests; and test the filter chain before events reach FlowExecutor. When a token is missing or invalid, the request must be rejected prior to business actions. When the token is valid, Web Flow still requires binding, validation, authorization, and idempotency according to each layer's responsibility.
