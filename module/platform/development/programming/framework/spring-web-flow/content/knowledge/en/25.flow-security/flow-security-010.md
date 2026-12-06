# Integrating CSRF into Forms and Event-Firing Requests

In Spring Web Flow, a form typically sends an event to move from one state to another: continue, confirm, save, or cancel. State-changing requests must be protected against Cross-Site Request Forgery (CSRF). If an attacker tricks a logged-in user's browser into sending an unintended POST, that request could attempt to trigger an event on the active flow execution.

This lesson belongs to the **Flow Security** chapter of the **SPRING_WEB_FLOW** module. You will integrate Spring Security CSRF tokens into Web Flow forms, understand the execution order between security filters and `FlowHandlerAdapter`, handle missing or expired tokens, and test protected events. The goal is for every data-modifying request to have its origin verified before the flow processes the event.

## Learning Outcomes

After this lesson, you will be able to:

- Explain CSRF and why POST-based flow events require protection tokens.
- Enable CSRF protection in Spring Security for Spring MVC/Web Flow applications.
- Submit tokens via hidden form fields or AJAX request headers.
- Preserve the flow execution URL when firing events.
- Distinguish CSRF 403 errors from Spring Web Flow event or transition errors.
- Design forms so tokens are never bound into business data.
- Test requests with valid tokens, missing tokens, and invalid tokens.

## 1. How Can CSRF Affect a Flow?

Browsers automatically attach session cookies to sites where the user is logged in. An attacker can exploit that behavior to make the browser send requests to the site even when the user is not intentionally interacting with it. If the application relies solely on session cookies to identify the user, a forged POST may be processed like a legitimate user request.

In Spring Web Flow, a POST request typically carries two distinct pieces of information:

- **Execution key** identifies the flow execution and snapshot the request intends to resume.
- **Event ID** indicates which action the user wants the flow to perform, such as `continue` or `confirm`.

Neither piece proves the request originated from a legitimate form served by the application. A CSRF token adds proof that the request carries a server-issued token tied to the user's current context.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Application Website
    participant S as Spring Security
    participant F as Spring Web Flow

    U->>A: Open flow form
    A->>B: HTML + CSRF token + flowExecutionUrl
    U->>B: Submit continue event
    B->>A: POST execution key + event + token
    A->>S: Pass through security filter chain
    S->>S: Verify CSRF token
    alt Valid token
        S->>F: Forward request to FlowHandlerAdapter
        F->>F: Process event and transition
        F-->>B: Redirect to next execution URL
    else Missing or invalid token
        S-->>B: 403 Forbidden
    end
~~~

Only when the token is valid does the request proceed to Spring Web Flow for event handling. When the token is missing or invalid, Spring Security rejects the request before `FlowHandlerAdapter` processes the flow. Consequently, a CSRF failure is not a transition error and should never be "fixed" by adding a transition named `csrf` to flow XML.

## 2. Enabling CSRF Protection in Spring Security

In modern Java configuration, CSRF protection is enabled by default in Spring Security for state-changing HTTP methods. You can state the configuration explicitly as follows:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/assets/**").permitAll()
                        .anyRequest().authenticated())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
~~~

This configuration requires authenticated users for remaining URLs and retains default CSRF protection. In real applications, pair appropriate authorization rules with each flow and feature. **Never disable CSRF protection just to make Web Flow forms work.**

By default, Spring Security does not require tokens for safe methods like GET, HEAD, OPTIONS, and TRACE; tokens are checked for state-changing methods like POST, PUT, PATCH, and DELETE. Therefore, events that modify data should be submitted via POST. Never use GET to confirm transactions, cancel records, or mutate business state.

A flow typically uses GET to launch or render screens, then POST to send events. For example:

| Request | Purpose | CSRF Token |
|---|---|---|
| `GET /checkout` | Launch flow or display initial screen | Not required by default |
| `GET /checkout?execution=e1s2` | Render current snapshot | Not required by default |
| `POST /checkout?execution=e1s2` | Send `continue` or `confirm` event | Required |
| `POST /checkout?execution=e1s2` | Send cancel or data-update event | Required |

CSRF protects request origin within a browser context; it does not replace user authentication, record-level authorization, or business validation. Every action must still verify the user is allowed to operate on the object the flow is handling.

## 3. Including the Token in Web Flow Forms

A Web Flow form needs to submit requests to the current execution URL, typically provided via `flowExecutionUrl`. When using plain HTML forms, add a hidden input carrying the CSRF token:

~~~jsp
<form method="post" action="${flowExecutionUrl}">
    <input type="hidden"
           name="${_csrf.parameterName}"
           value="${_csrf.token}"/>

    <label for="recipient">Recipient</label>
    <input id="recipient" name="recipient" type="text"/>

    <button type="submit"
            name="_eventId_continue"
            value="continue">Continue</button>
</form>
~~~

Each value serves a distinct role:

- `flowExecutionUrl` submits the request to the current flow execution, telling Spring Web Flow which journey to resume.
- `_csrf.parameterName` supplies the token parameter name configured in Spring Security.
- `_csrf.token` is the server-issued token for the current form.
- `_eventId_continue` fires the `continue` event for the corresponding transition in the flow.

Do not hardcode parameter names or tokens when you can read them from the `_csrf` request attribute. That way the form adapts automatically to the parameter/header names configured for the application.

Example flow XML:

~~~xml
<view-state id="edit" view="checkout/edit" model="checkout">
    <transition on="continue" to="review"/>
    <transition on="cancel" to="cancelled"/>
</view-state>

<view-state id="review" view="checkout/review">
    <transition on="confirm" to="completed"/>
    <transition on="back" to="edit"/>
</view-state>

<end-state id="completed" view="checkout/completed"/>
<end-state id="cancelled" view="checkout/cancelled"/>
~~~

Transitions still accept events by their declared names. The CSRF filter checks the request before the event reaches the flow. If the token is invalid, the `continue`, `cancel`, or `confirm` transitions never execute.

### When Using Spring Form Tags

In JSP using the Spring form tag library, Spring MVC integration can automatically inject the hidden CSRF field via the `RequestDataValueProcessor` provided by Spring Security. Example:

~~~jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="checkout"
           action="${flowExecutionUrl}"
           method="post">

    <form:input path="recipient"/>

    <button type="submit"
            name="_eventId_continue"
            value="continue">Continue</button>
</form:form>
~~~

In this integrated setup, do not add a second hidden token field if Spring form tags already insert one automatically. When using plain HTML forms, add the hidden input manually as shown earlier. Inspect rendered HTML in the browser to confirm only one valid token field is present.

If the application uses another template engine, use that engine's CSRF integration or render the hidden field explicitly. What matters is that the token actually travels inside the request sent to the execution URL.

## 4. Sending Tokens via Headers for AJAX

If a view fires events via JavaScript instead of traditional form submission, the token can be sent in a header. Spring Security exposes both the header name and token value in the `_csrf` request attribute.

Example JSP outputting tokens into meta tags:

~~~jsp
<meta name="csrf-header" content="${_csrf.headerName}"/>
<meta name="csrf-token" content="${_csrf.token}"/>
~~~

JavaScript reads those values and sends the request:

~~~javascript
const csrfHeader = document.querySelector(
    'meta[name="csrf-header"]'
).content;

const csrfToken = document.querySelector(
    'meta[name="csrf-token"]'
).content;

const response = await fetch(flowExecutionUrl, {
    method: "POST",
    headers: {
        "Content-Type": "application/x-www-form-urlencoded",
        [csrfHeader]: csrfToken
    },
    body: new URLSearchParams({
        "_eventId_continue": "continue"
    })
});
~~~

`flowExecutionUrl` in the example is the URL supplied by the Web Flow view. The request must carry the same-origin session cookie; with `fetch` defaults, credentials are sent for same-origin requests. For cross-origin calls, configure CORS and credentials deliberately, and never treat CORS as a replacement for CSRF.

Never put the token in a query string or URL. URLs can appear in access logs, browser history, analytics, or `Referer` headers. Tokens should travel in the request body or headers. Avoid logging tokens and do not persist tokens long-term in local storage when session-scoped token issuance can be used.

## 5. Keeping Tokens Separate from Flow Binding Data

A CSRF token is request-protection metadata, not a business property on a form object. Never add a `csrfToken` property to your form model just to receive the token, and never store tokens in `flowScope`.

If the flow uses a binding allowlist, permit only required business fields such as `recipient`, `address`, or `deliveryOption`. Control parameters like `_eventId_continue` and CSRF tokens are handled by Web Flow/Spring Security mechanics, not treated as user data to store on business objects.

Example form object containing only business data:

~~~java
public class CheckoutForm {

    private String recipient;
    private String deliveryOption;

    public String getRecipient() {
        return recipient;
    }

    public void setRecipient(String recipient) {
        this.recipient = recipient;
    }

    public String getDeliveryOption() {
        return deliveryOption;
    }

    public void setDeliveryOption(String deliveryOption) {
        this.deliveryOption = deliveryOption;
    }
}
~~~

This separation clarifies responsibilities: Spring Security verifies the token, Spring Web Flow routes events and binds form data, and business services validate and persist data. Never treat a CSRF token as a flow identifier, access right, or proof that a user is allowed to confirm a transaction.

## 6. Handling Missing, Invalid, or Expired Tokens

If a POST request lacks a token or sends a token that does not match what the server expects, Spring Security rejects the request with **403 Forbidden**. Because the filter runs before `FlowHandlerAdapter`, flow actions and transitions have not executed yet.

Common causes:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Form POST returns 403 | Hidden token not rendered or missing on submit | Inspect rendered HTML, form action, and token field. |
| AJAX returns 403 | Wrong header name or token | Read `_csrf.headerName` and `_csrf.token` from current page. |
| Stale form suddenly fails to submit | Session expired or token rotated after login/logout | Reload form to get a fresh token and restart/resume flow per app policy. |
| Spring form tag outputs two token fields | Using auto-injection plus manual hidden input | Pick only one token insertion method. |
| Flow does not receive event | Request blocked at security filter or wrong execution URL | Distinguish security 403 responses from Web Flow mapping/event errors. |
| Multipart upload returns 403 | Token not sent where filter can read it before multipart parsing | Use header token for AJAX upload or configure multipart/security ordering carefully. |

A 403 message shown to the user should be concise, such as asking them to reload the form because the security session expired. Never expose tokens, stack traces, or internal details. For critical operations, check business state before allowing resubmission to avoid duplicating an already-processed transaction.

### Special Note on Multipart Requests

For multipart requests, request parsing order matters. The CSRF filter may run before Spring MVC's multipart resolver; in that case, a token inside a multipart field cannot be read yet when the filter checks it. Do not assume hidden fields always behave identically to URL-encoded forms.

For JavaScript uploads, the common approach is sending the token in the CSRF header. With traditional multipart forms, configure multipart parsing before the security filter per your Spring Security/Servlet container guide, after evaluating the risk that unauthenticated requests could write temporary files to disk. Never move the token into the query string to work around filter ordering.

## 7. Protecting All State-Changing Events

Audit all flow events and ensure every data-modifying operation originates from a CSRF-protected request. For example:

| Event | Effect | How to Send |
|---|---|---|
| `continue` | Saves form data and advances to next step | POST with token |
| `back` | Moves state to previous step; even if navigation-only, POST keeps forms consistent | POST with token |
| `confirm` | Confirms or records transaction | POST with token |
| `cancel` | Cancels workflow or releases resources | POST with token |
| `delete` | Deletes business data | POST/DELETE with token |

Do not infer safety from an event's name. If a GET URL can fire an event that modifies data, default CSRF protection will not check tokens for that request. Design GET strictly for reading or rendering; operations with side effects must use unsafe HTTP methods and be protected.

CSRF also does not stop a legitimate user from firing a business-unauthorized event. Actions must still verify object permissions, current status, and transition preconditions. For instance, a valid token does not mean the user is allowed to confirm someone else's record.

## 8. Testing with MockMvc

Spring Security Test provides the `csrf()` request post-processor to construct requests with valid tokens in `MockMvc` tests. You can verify both valid and invalid token scenarios.

Example event request test:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.util.UriComponentsBuilder;

class CheckoutCsrfTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void acceptsFlowEventWithValidCsrfToken() throws Exception {
        MvcResult started = mockMvc.perform(get("/checkout"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        MockHttpSession session = (MockHttpSession)
                started.getRequest().getSession(false);
        String location = started.getResponse().getHeader("Location");
        String executionKey = UriComponentsBuilder
                .fromUriString(location)
                .build()
                .getQueryParams()
                .getFirst("execution");

        mockMvc.perform(post("/checkout")
                        .session(session)
                        .param("execution", executionKey)
                        .param("_eventId_continue", "continue")
                        .with(csrf()))
                .andExpect(status().is3xxRedirection());
    }

    @Test
    void rejectsFlowEventWithoutCsrfToken() throws Exception {
        mockMvc.perform(post("/checkout")
                        .param("execution", "key-is-not-validated-before-csrf")
                        .param("_eventId_continue", "continue"))
                .andExpect(status().isForbidden());
    }

    @Test
    void rejectsFlowEventWithInvalidCsrfToken() throws Exception {
        mockMvc.perform(post("/checkout")
                        .param("execution", "key-is-not-validated-before-csrf")
                        .param("_eventId_continue", "continue")
                        .with(csrf().useInvalidToken()))
                .andExpect(status().isForbidden());
    }
}
~~~

This is an illustrative skeleton; in real integration tests, `execution` must be a valid key obtained from launching the flow in the same session. Do not hardcode a fake key and expect flow transitions to succeed. You can separate security filter tests from full flow tests: filter tests assert 403 when tokens are missing/invalid, while flow tests launch a real execution, extract the returned URL or key, send a POST with a valid token, and verify the transition executes.

To verify a request is rejected before the flow runs, mock or spy on the service/action and assert it is never invoked when the token is missing. For valid requests, verify the action is called and the response redirects according to the configured flow behavior.

Test dependencies must include `spring-security-test` at a version compatible with your application's Spring Security. When testing with `MockMvc`, apply the Spring Security filter chain to `MockMvc`; otherwise request post-processors cannot verify real filter behavior.

## 9. Long-Term Operating Principles

Keep CSRF protection enabled in Spring Security and include tokens in every form POST or AJAX request firing state-changing events. Web Flow forms must submit the right execution URL alongside both the event ID and the CSRF token. Tokens do not replace execution keys, are not business data, and do not prove record access permissions.

When encountering 403, check tokens and sessions before examining flow XML. If a request is blocked at the security filter, actions and transitions have not run yet. For multipart requests, inspect parsing order and prefer header tokens for AJAX uploads. Finally, test both valid requests and missing/invalid token requests, confirming zero side effects occur when security rejects a request.

This integration ensures Spring Security verifies request origin before Spring Web Flow processes events, keeping multi-step journeys safer while preserving the application's state, transition, and subflow mechanics.
