# Designing Test Cases with Valid, Missing, and Invalid Tokens

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Design test cases covering **valid, missing, invalid, cross-session, and wrong-channel CSRF tokens** for state-changing HTTP requests.
- Define **preconditions, test data, requests, expected outcomes**, and proof that zero business side effects occurred when the server rejected a request.
- Understand the difference between **expected tokens managed by the repository** and **submitted tokens sent by the client**, including **XOR-masked** rendered tokens.
- Test both **hidden form fields** and **HTTP headers**, session/cookie changes, login/logout, SPA cookie repositories, expired tokens, and safe HTTP operations.
- Use `MockMvc` with `spring-security-test` for **Spring Security Servlet** and `WebTestClient` for **Reactive/WebFlux**, while recognizing the limitations of the `csrf()` helper.
- Build **end-to-end tests that fetch real tokens via GET, preserve the exact session, and submit back**, instead of relying solely on mock principals.
- Distinguish CSRF failures from **authentication, authorization, CORS, `SameSite`, HTTP firewall, and validation** when encountering `401`, `403`, or redirects.
- Integrate critical test cases into a regression suite to detect disabled CSRF configs, bypassed matchers, or breakage after frontend/API changes.

## 1. Problem Statement: What Must We Prove When Saying "CSRF Is Protected"?

Suppose an application exposes an email-change endpoint:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=alice@example.test
~~~

If the request lacks a CSRF token yet the server still updates Alice's session email, the application can suffer **Cross-Site Request Forgery** when the browser automatically attaches authentication cookies in an attacker-triggered context.

CSRF protection requires **a client-actively-submitted value** matching the expected token and policy:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=new@example.test&_csrf=VALID_TOKEN_FOR_A
~~~

At minimum, the test suite must prove:

1. **Valid token:** The request clears the **CSRF layer** (without automatically guaranteeing authorization or valid input).
2. **Missing token:** Requests within CSRF scope are rejected **before business logic completes**.
3. **Invalid token:** Random, altered, or cross-context tokens are rejected.
4. **Zero side effects upon rejection:** Email, orders, permissions, business events, or persisted state remain unchanged.
5. **No bypass paths:** Forms, JSON endpoints, headers, login/logout endpoints, alternate HTTP methods, and other security chains do not accidentally bypass the policy.

> **Definition of a strong test case:** Do not look only at HTTP status codes; specify **which credentials the request carries, where the expected token lives, where the submitted token is placed, which layer rejects it, and whether business state changed**.

This is a foundational skill of the **SPRING_SECURITY_HTTP_PROTECTION** module, combining CSRF with CORS, security headers, CSP, HSTS, HTTP firewall, and session protection across both Spring Security **Servlet** and **Reactive**.

## 2. Understanding Both Values Before Writing Tests

### 2.1. Expected Token and Submitted Token

In the **synchronizer token** pattern:

- **Expected token:** Value generated/loaded by the server from a repository—such as `HttpSessionCsrfTokenRepository` or `WebSessionServerCsrfTokenRepository`—bound to the active session.
- **Submitted token:** Value transmitted in an HTTP request's form parameter or header.
- **Request handler:** Determines parameter/header names, token representation, and unmasking when needed.
- **CSRF filter:** Determines whether a request requires protection, loads expected and submitted values, and rejects policy violations.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as Spring Security
    participant R as CSRF Repository
    participant C as Controller

    B->>S: GET /profile/edit
    S->>R: Load or generate expected token when needed
    R-->>S: Session A's token
    S-->>B: HTML containing form token
    U->>B: Click save changes
    B->>S: POST + session A cookie + submitted token
    S->>R: Look up expected token for session A
    S->>S: Resolve submitted, unmask if needed, compare
    alt Valid
        S->>C: Allow request to proceed
        C-->>B: Business result
    else Missing or invalid
        S-->>B: Reject, usually HTTP 403
    end
~~~

When the repository is cookie-based (double-submit), the expected token comes from the repository cookie rather than a server session; if an app uses a signed/session-bound HMAC variant, tests must verify **signatures and bindings matching that custom design**. Never assume plain `CookieCsrfTokenRepository` automatically implements signed double-submit.

### 2.2. HTML-Displayed Tokens Are Not Always Equal to Raw Tokens

In modern Spring Security Servlet, `XorCsrfTokenRequestAttributeHandler` can emit **XOR-masked** CSRF tokens when rendering HTML to mitigate response-compression side channels such as BREACH.

~~~text
Raw expected token in session: R

Render 1: submitted form token = M1 = mask(R, random1)
Render 2: submitted form token = M2 = mask(R, random2)

M1 differs from M2, yet both can be unmasked by the handler back to R.
~~~

Therefore, tests must not assert "tokens in two forms must be identical strings". Verify that **tokens rendered by the application itself succeed upon resubmission**, while tampered or cross-session tokens fail.

For SPAs using the `XSRF-TOKEN` cookie, the frontend may submit the **raw token** via `X-XSRF-TOKEN`. If the request handler accepts only masked tokens, requests may fail with `403` even when cookie and header visually match. This is a **handler mismatch**, not evidence that CSRF principles fail.

### 2.3. A Valid Token Does Not Replace Authentication and Authorization

A `POST` with a valid token yet unauthenticated or lacking roles can still return `401`, `403`, or a login redirect. When designing tests, give **the test user proper authorization** for positive cases to avoid falsely concluding the CSRF token failed.

Likewise, a positive case with an invalid request body can return `400` or validation errors. To prove **CSRF passed**, keep the payload valid or assert clear evidence that the request cleared the CSRF layer.

## 3. Defining Scope and Test Assumptions

### 3.1. What Must Be Clarified Before Running Tests

| Condition Group | Questions to Answer |
|---|---|
| **Path** | Is the endpoint `/profile/email`, `/api/profile`, `/login`, or `/logout`? |
| **HTTP method** | Read-only `GET`, or state-changing `POST`/`PUT`/`PATCH`/`DELETE`? |
| **Credential** | Session cookie, `WebSession` cookie, JWT cookie, Bearer header, Basic, or BFF cookie? |
| **Security chain** | Does the request hit the intended `SecurityFilterChain`/`SecurityWebFilterChain`? |
| **CSRF repository** | Token stored in `HttpSession`/`WebSession` or cookie? |
| **Request handler** | Reads `_csrf`, `X-CSRF-TOKEN`, `X-XSRF-TOKEN`, raw or masked? |
| **Token source** | Does the client acquire tokens from HTML, meta tags, JSON endpoint, or `XSRF-TOKEN` cookie? |
| **Sessions** | Are sessions A and B isolated? Does the token stay valid after login/logout? |
| **Outcome** | Expected status/redirect and which business state must or must not change? |
| **Environment** | Mocked security filter test or integrated browser with real cookies and CORS? |

### 3.2. Defining an Example Endpoint Contract

So the test snippets below produce deterministic outcomes, assume the application implements:

- `GET /csrf`: illustrative endpoint returning the form parameter name, header name, and CSRF token **for the current request**; usable before and after login if policy allows.
- `GET /profile/edit`: renders a form with hidden `_csrf`.
- `POST /profile/email`: accepts form field `email`, updates the logged-in user, and returns `204 No Content` when valid.
- `POST /api/preferences`: accepts JSON, updates theme, and returns `204`.
- `POST /login` and `POST /logout`: use standard Spring Security form login/logout flows with CSRF enabled.

This is an **example contract**, not endpoints auto-generated in full by Spring Security. Real projects need appropriate controllers/services, security configs, authorization checks, email validation, and business logic.

**Test data rule:** Use test users with isolated sessions, resettable resources/data, and an inspectable store after requests. Never execute tests mutating money, private data, or permissions outside authorized environments.

## 4. Minimum Matrix: Valid, Missing, and Invalid

| ID | Request | Submitted Token | Expected CSRF Layer Result | Expected Business Result |
|---|---|---|---|---|
| **CSRF-01** | Form `POST` with session A cookie | Valid token for A | **Passes CSRF check** | Updates successfully with proper permissions & valid input |
| **CSRF-02** | Form `POST` with session A cookie | **Missing** `_csrf` field | **Rejected** | Data unchanged |
| **CSRF-03** | Form `POST` with session A cookie | **Wrong** or tampered string | **Rejected** | Data unchanged |
| **CSRF-04** | JSON `POST` with session A cookie | Configured CSRF header | **Passes CSRF check** | Performs update if authorized |
| **CSRF-05** | JSON `POST` with session A cookie | **Missing** CSRF header | **Rejected** | Data unchanged |
| **CSRF-06** | JSON `POST` with session A cookie | **Wrong** header token | **Rejected** | Data unchanged |
| **CSRF-07** | `POST` under session A | Token from session **B** | **Rejected** with per-session synchronizer token | Data unchanged |
| **CSRF-08** | `POST` under session A | Valid token under **wrong field/header name** | Typically treated as **missing** | Data unchanged |
| **CSRF-09** | Read-only `GET` under session A | No CSRF token | **No CSRF required** by default | Read-only, zero writes |
| **CSRF-10** | Valid `POST`, user lacks permissions | Valid token | Passes CSRF check | **Rejected by authorization** |
| **CSRF-11** | Unauthenticated `POST` login | Missing/wrong token | Rejected if login is CSRF-protected | No new login session created |
| **CSRF-12** | Authenticated `POST` logout | Missing/wrong token | Rejected | Does not log out; session remains active |
| **CSRF-13** | `POST` after login/logout rotated session | Invalidated **old** token | Rejected | No side effect executed |
| **CSRF-14** | `POST` after fetching fresh token | Context-valid new token | Passes CSRF check | Succeeds when authorized |
| **CSRF-15** | Unsafe request hitting another chain | No token | Must obey **that chain's policy** | No unintended bypass path |

A baseline test suite needs at least **CSRF-01, 02, 03, 04, 05, 06**. The remaining cases catch design bugs, security-chain shifts, and session-lifecycle issues missed by simple helper tests.

### 4.1. Three Token States Have Distinct Technical Meanings

- **Valid:** Token issued by the application matching the **right repository, request handler, and context**. Not synonymous with the HTML string equaling the raw session token.
- **Missing:** No header or form field expected by the handler. An empty string may be treated as missing or invalid depending on handler; test both if business-critical.
- **Invalid:** A token is supplied yet altered, belongs to the wrong session, expired, or mismatches raw/masked format. Triggers `InvalidCsrfTokenException` or equivalent stack rejection.

Avoid testing positive cases with **valid tokens yet missing authentication credentials**, as that introduces an authentication variable.

### 4.2. Do Not Assert HTTP 403 Alone

A negative case must demonstrate:

~~~text
Before request: email(Alice) = alice@example.test
Send POST /profile/email with session A cookie, missing CSRF token
Response: usually HTTP 403 (or configured AccessDeniedHandler response)
After request: email(Alice) = alice@example.test
EmailChanged event: none
Success audit record: none
~~~

A controller could return an error *after* writing to a database if filters are misconfigured. Asserting status **and post-request state** truly proves business protection.

## 5. Partitioning Invalid Token Cases

An **invalid** token is more than one random string. Partition cases clearly:

| Variant | How to Build Test Data | What It Proves |
|---|---|---|
| Arbitrary bogus string | Send `not-the-issued-token` | Server rejects unissued values |
| Single-character mutation | Flip one character of submitted token | Detects tampering |
| Empty token | Header or parameter present with empty string | Rejects blank tokens |
| Session B's token | Fetch real token from session B, submit with session A | **Session binding** |
| Stale token | Log in/out or invalidate token, then reuse it | Token lifecycle enforced |
| Wrong-channel token | Send `X-CSRF-TOKEN` when config reads only `X-XSRF-TOKEN` | Does not accept arbitrary headers |
| Raw/masked mismatch | SPA sends raw cookie token to masked-only handler | Catches request-handler mismatch |
| Duplicate field/header | Send two identically named values if special parser exists | Catches ambiguity; no assumptions on precedence |
| Valid session token, unauthorized payload | Valid token, unauthorized user | CSRF does not replace authorization |
| Valid token, invalid body | Valid token, malformed JSON/form | Clearing CSRF does not validate business payloads |

**Note:** Not every repository provides **session binding**. A plain double-submit cookie comparing cookie and header behaves differently from a session-stored synchronizer token; if tests expect session-bound HMAC, implement and test that specific variant rather than assuming every repository enforces "token B wrong session" identically.

## 6. Two Transport Channels: Form Fields and Headers

### 6.1. HTML Forms

~~~html
<form action="/profile/email" method="post">
  <label for="email">New email</label>
  <input id="email" type="email" name="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Save</button>
</form>
~~~

With Spring MVC + Thymeleaf, `th:name` and `th:value` pull exact names/values from Spring Security's `CsrfToken`. When using integrations that auto-insert hidden fields via `th:action`, inspect final HTML to avoid duplicate `_csrf` fields.

**Positive tests** should use tokens extracted from real forms; **negative tests** drop the field or alter its value while keeping the same session.

### 6.2. HTTP Headers in Ajax/JSON

~~~http
POST /api/preferences HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/json
X-CSRF-TOKEN: VALID_CSRF_TOKEN

{"theme":"dark"}
~~~

Standard CSRF filters **do not automatically read an arbitrary `"_csrf"` property inside a JSON body**. For JSON requests, send the header expected by the handler.

The header name may be `X-CSRF-TOKEN` with a session repository or `X-XSRF-TOKEN` with a cookie repository; match your actual configuration. Testing **wrong header name** differs from **right name, wrong value**—test both.

### 6.3. Neither Form Field Nor Header Is Needed Simultaneously

When a server supports both, each valid request normally needs only **one valid channel**. Sending both with conflicting values subjects behavior to request-handler precedence rules. Test "both present" only if the application explicitly supports and specifies it.

## 7. Spring Security Servlet: Setting Up the Test Environment

### 7.1. `SecurityFilterChain` Using Session-Based CSRF

Common Spring Security Servlet configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/csrf", "/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository()))
            .build();
    }
}
~~~

`HttpSessionCsrfTokenRepository` stores expected tokens per session; `CsrfFilter` checks unsafe requests. CSRF is enabled by default in standard Spring Security web setups; the repository is written explicitly here to highlight expected vs. submitted matching.

**Sample code limits:** This is an illustrative configuration; real projects require a user source, `/profile/email` endpoint, web/security/test dependencies, and real policies. Avoid loading conflicting alternative config classes with duplicate beans into the same app context.

### 7.2. Token-Issuing Endpoint Dedicated to Tests or SPAs

A same-origin `GET` endpoint can expose the current request's token so tests fetch the exact value before `POST`ing:

~~~java
import java.util.Map;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenEndpoint {

    @GetMapping("/csrf")
    Map<String, String> csrf(CsrfToken token) {
        return Map.of(
            "parameterName", token.getParameterName(),
            "headerName", token.getHeaderName(),
            "token", token.getToken()
        );
    }
}
~~~

This is an **application-implemented endpoint**, not auto-generated by Spring Security. With Spring MVC and Spring Security integration, `CsrfToken` resolves as a method argument.

**Security requirements for this endpoint:**

- Return tokens only in allowed contexts and **never enable credentialed CORS for arbitrary origins**; if external origins can read session tokens, CSRF defense weakens.
- Never write tokens into access logs, tracing, analytics, or URLs.
- Apply appropriate caching policies, typically avoiding caching per-session token responses (e.g., `Cache-Control: no-store`).
- When frontends use session cookies, tests must preserve **the same session** between the token `GET` and the `POST`.

### 7.3. Sample Business Controller

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
class ProfileController {

    private final ProfileService profiles;

    ProfileController(ProfileService profiles) {
        this.profiles = profiles;
    }

    @PostMapping("/profile/email")
    ResponseEntity<Void> changeEmail(
            java.security.Principal principal,
            @RequestParam String email) {

        profiles.changeEmail(principal.getName(), email);
        return ResponseEntity.noContent().build();
    }
}
~~~

`ProfileService` here is an **assumed application interface/service**: real apps must enforce update permissions, email validation, transactions, and auditing. Tests can use a fake service or in-memory database to assert requests lacking CSRF tokens never invoke `changeEmail`.

## 8. `MockMvc`: Three Baseline Tests with Valid, Missing, and Invalid Tokens

Using `spring-security-test`, `MockMvc` runs with security filters against a `POST /profile/email` endpoint returning `204` when valid.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfBasicServletTests {

    @Autowired MockMvc mvc;

    @Test
    void validTokenPassesCsrfCheck() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf())
                .param("email", "new@example.test"))
            .andExpect(status().isNoContent());
    }

    @Test
    void missingTokenIsRejected() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidTokenIsRejected() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }
}
~~~

`with(user("alice"))` supplies mock authentication for test requests, preventing unauthenticated errors from masking CSRF checks. `with(csrf())` supplies a valid test CSRF token; `useInvalidToken()` supplies an invalid value; omitting `with(csrf())` tests the missing-token path.

**Know the limits:** These helpers **do not prove** the frontend actually renders real tokens, browsers send cookies under `SameSite`, or SPA raw/masked handlers match. They verify only the baseline security filter behavior in tests.

### 8.1. Testing Headers and Forms Separately

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

@Test
void formParameterTokenWorks() throws Exception {
    mvc.perform(post("/profile/email")
            .with(user("alice"))
            .with(csrf())
            .param("email", "new@example.test"))
        .andExpect(status().isNoContent());
}

@Test
void headerTokenWorks() throws Exception {
    mvc.perform(post("/profile/email")
            .with(user("alice"))
            .with(csrf().asHeader())
            .param("email", "new@example.test"))
        .andExpect(status().isNoContent());
}

@Test
void invalidHeaderTokenIsRejected() throws Exception {
    mvc.perform(post("/profile/email")
            .with(user("alice"))
            .with(csrf().asHeader().useInvalidToken())
            .param("email", "new@example.test"))
        .andExpect(status().isForbidden());
}
~~~

These three methods belong **inside a test class with configured `mvc`**, not as a standalone Java file. `csrf().asHeader()` tests submitted tokens via headers; it does not prove an SPA knows the header name and sends raw tokens compatible with a custom request handler.

### 8.2. Do Not Let Authorization Mask CSRF Failures

The following test is **insufficient** as a "missing CSRF" test if the endpoint requires login:

~~~java
// May be blocked due to unauthenticated status before or after CSRF check.
mvc.perform(post("/profile/email")
        .param("email", "new@example.test"))
    .andExpect(status().isForbidden());
~~~

To attribute a failure specifically to CSRF, authenticate the request and control other policies, or observe exceptions/filters in tests. In clean designs, run both positive `with(csrf())` and negative tests **using the exact same principal, permissions, and payload**.

## 9. Integrated `MockMvc`: Fetching Real Tokens via `GET` and Submitting per Session

Tests using `csrf()` verify filters well yet omit **the full client round-trip of receiving a token and submitting it back**. For apps using `HttpSessionCsrfTokenRepository`, design tests that fetch a token via `GET /csrf`, retain `MockHttpSession`, and then `POST`.

### 9.1. Single-Session Flow

~~~text
GET /csrf (unauthenticated session or user A)
    -> server creates/loads expected token
    -> response returns parameterName/headerName/token
    -> browser receives JSESSIONID cookie for that session

POST /profile/email (same JSESSIONID)
    -> send the token just returned by GET via form/header
    -> must pass CSRF layer

POST /profile/email (same JSESSIONID)
    -> omit token or replace with a wrong string
    -> must be rejected
~~~

In tests, creating a fresh session per request causes the positive case to fail **not because of a wrong token**, but because the expected token lives in a different session. Explicitly **preserve the same cookie/session across both steps**.

### 9.2. `MockMvc` Example Preserving Session and Testing Real Tokens

The test below assumes `GET /csrf` from Section 7.2, `HttpSessionCsrfTokenRepository` on the backend, and a `204` `POST` endpoint.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpSession;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfRoundTripServletTests {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    @Test
    void issuedTokenWorksOnlyWithMatchingSession() throws Exception {
        MvcResult issueA = mvc.perform(get("/csrf").with(user("alice")))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode payloadA = json.readTree(
            issueA.getResponse().getContentAsString());

        String field = payloadA.get("parameterName").asText();
        String tokenA = payloadA.get("token").asText();
        HttpSession rawSessionA = issueA.getRequest().getSession(false);
        MockHttpSession sessionA = (MockHttpSession) rawSessionA;

        // Token issued by the application itself for session A.
        mvc.perform(post("/profile/email")
                .session(sessionA)
                .with(user("alice"))
                .param("email", "new@example.test")
                .param(field, tokenA))
            .andExpect(status().isNoContent());

        // Same session A, omitting token.
        mvc.perform(post("/profile/email")
                .session(sessionA)
                .with(user("alice"))
                .param("email", "wrong@example.test"))
            .andExpect(status().isForbidden());

        // Same session A with an unissued value.
        mvc.perform(post("/profile/email")
                .session(sessionA)
                .with(user("alice"))
                .param("email", "wrong@example.test")
                .param(field, "invalid-token"))
            .andExpect(status().isForbidden());
    }
}
~~~

**Points to watch:**

- `getSession(false)` must return a session after the endpoint accesses the token; if `null`, verify whether a token was generated and persisted by the repository.
- `@Autowired ObjectMapper` assumes appropriate Jackson/JSON support in the project.
- `with(user("alice"))` remains a **mock principal**; this tests repository/session token lifecycle in `MockMvc`, not a real browser login.
- If the app has a real email-updating endpoint, use isolated test data and check the service/database to prove both negative requests left the email unchanged.
- If tokens render as XOR-masked, submit the exact `token` returned by the handler; **never swap it for a raw token** read from internal session state.

### 9.3. Testing Token Swapping Between Two Sessions

With an **`HttpSession` synchronizer token**, a token issued for session B must fail in session A. Extending the example above:

~~~java
@Test
void tokenFromSessionBCannotAuthorizeSessionA() throws Exception {
    MvcResult getA = mvc.perform(get("/csrf").with(user("alice")))
        .andReturn();
    MvcResult getB = mvc.perform(get("/csrf").with(user("bob")))
        .andReturn();

    String tokenB = json.readTree(
        getB.getResponse().getContentAsString())
        .get("token").asText();

    String field = json.readTree(
        getA.getResponse().getContentAsString())
        .get("parameterName").asText();

    MockHttpSession sessionA =
        (MockHttpSession) getA.getRequest().getSession(false);

    mvc.perform(post("/profile/email")
            .session(sessionA)
            .with(user("alice"))
            .param("email", "wrong@example.test")
            .param(field, tokenB))
        .andExpect(status().isForbidden());
}
~~~

This test method belongs **inside `CsrfRoundTripServletTests` where `mvc`/`json` are declared**. Under this setup, two separate `GET`s create two distinct sessions. To test session binding end-to-end, use **two separate browser contexts** or independent cookie jars.

**Do not mechanically apply this expectation to unbound double-submit cookie repositories.** For custom signed double-submit, write HMAC/session-binding tests matching that repository's design.

### 9.4. Proving Zero Side Effects

Rejecting a request is not enough if the service mutates data before returning an error. In negative tests, include one of these checks:

- Re-read the repository/database after the `POST` and compare against pre-request state.
- Use a fake service counting `changeEmail` invocations and assert zero calls.
- Verify **zero** business events, queued messages, or external system calls occurred.
- In transactional flows, verify commit/rollback behavior after the request.

**Pseudo-assertion** example to adapt for real repository tests:

~~~java
String original = profileRepository.emailOf("alice");

performPostWithMissingCsrfToken();

assertThat(profileRepository.emailOf("alice")).isEqualTo(original);
assertThat(eventRecorder.count("EmailChanged")).isZero();
~~~

If tests run in parallel or share data, assign **a dedicated user/resource per test** or reset fixtures. Never rely on test method execution order.

## 10. Reactive/WebFlux: Equivalent Testing with `WebTestClient`

### 10.1. `SecurityWebFilterChain` with `WebSession`-Backed CSRF Tokens

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class ReactiveWebSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/csrf", "/login").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
~~~

`CsrfWebFilter` is Reactive's CSRF enforcement layer; `WebSessionServerCsrfTokenRepository` stores expected tokens in `WebSession`. Tests should traverse the security web filter chain rather than invoking controller methods directly.

### 10.2. Three Baseline Tests on `WebTestClient`

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class CsrfBasicReactiveTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void validTokenCanPassCsrf() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/profile/email")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void missingTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/profile/email")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void incorrectTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/profile/email")
            .header("X-CSRF-TOKEN", "invalid-token")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

This assumes a `POST /profile/email` test endpoint **requiring no body** (or supplied via fixture) returning `204` when valid. If the real controller requires form fields or JSON, **include a valid body in all three tests**; otherwise the positive test may return `400` due to a missing body rather than CSRF.

Here:

- `mutateWith(csrf())` supplies a valid token under `spring-security-test`.
- Omitting `mutateWith(csrf())` exercises **missing token**.
- Supplying a wrong header string exercises **wrong submitted token**, assuming the handler reads `X-CSRF-TOKEN`.
- Reactive helpers do not necessarily mirror every fluent method of Servlet `MockMvc`; avoid copying Servlet's `csrf().useInvalidToken()` into Reactive without checking your version.

### 10.3. Reactive Token-Issuing Endpoint for E2E

To test **real server-issued tokens**, an illustrative endpoint:

~~~java
import java.util.Map;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfTokenEndpoint {

    @GetMapping("/csrf")
    Mono<Map<String, String>> token(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());

        return publisher.map(csrf -> Map.of(
            "parameterName", csrf.getParameterName(),
            "headerName", csrf.getHeaderName(),
            "token", csrf.getToken()
        ));
    }
}
~~~

Assumes the exchange passed through `CsrfWebFilter` and the attribute contains `Mono<CsrfToken>`. With deferred tokens, subscribing to the publisher triggers loading/issuance when needed. Adjust to match your actual API if custom handlers or framework versions pass tokens differently.

### 10.4. E2E with `SESSION` Cookie and `WebSession` Token

With WebFlux's session repository, tests must preserve the **`WebSession` cookie** between `GET` and `POST`:

~~~text
Client A:
  GET /csrf
    -> record cookie SESSION=A
    -> record headerName, tokenA
  POST /profile/email
    Cookie: SESSION=A
    CSRF headerName: tokenA
    -> passes CSRF if token/handler match

  POST /profile/email
    Cookie: SESSION=A
    omit CSRF header
    -> rejected

Client B:
  GET /csrf
    -> SESSION=B, tokenB

Client A:
  POST /profile/email
    Cookie: SESSION=A
    CSRF headerName: tokenB
    -> rejected by WebSession-bound token repository
~~~

A `WebTestClient` bound to the application context is a server test client and **does not automatically remember and resend all cookies like a browser**. Multi-step tests must explicitly track cookies/state or forward cookies from prior responses. With browser automation, use **separate browser contexts for A and B** to avoid sharing sessions.

## 11. Complete Test Suites Must Include Login/Logout

### 11.1. `POST` Login Can Require CSRF Before Authentication

Login CSRF can force a browser into **an attacker-controlled account**. In standard Spring Security form login, `POST /login` must carry a CSRF token even before authentication.

| Request | Pre-Request Credential | Submitted Token | What to Verify |
|---|---|---|---|
| `GET /login` | Unauthenticated | No token needed for `GET` | Form renders with a valid token |
| `POST /login` with valid credentials | Pre-auth session | **Valid** | Passes CSRF; logs in per policy |
| `POST /login` with valid credentials | Pre-auth session | **Missing** | Must not create a login session |
| `POST /login` with valid credentials | Pre-auth session | **Invalid** | Must not create a login session |
| `POST /login` with wrong credentials | Pre-auth session | **Valid** | Passes CSRF yet fails authentication |

A login request returning a redirect does not by itself prove authentication succeeded. Inspect **the redirect target and post-request authentication state**. Testing wrong credentials with a valid token cleanly separates "CSRF rejection" from "authentication rejection".

### 11.2. `POST` Logout: Missing Token Must Not Log Out

| Request | Current Session | Token | What to Verify |
|---|---|---|---|
| `POST /logout` | User A logged in | Valid | Logout executes per config |
| `POST /logout` | User A logged in | Missing | Request blocked; session A remains authenticated |
| `POST /logout` | User A logged in | Invalid | Request blocked; session A remains authenticated |
| `GET /logout` | User A logged in | None | In standard setups, shows confirmation page; **does not log out immediately** |

In WebFlux, default logout clears the security context yet may not invalidate **the entire `WebSession`** in all configurations. Therefore **verify actual logout effect** (attempting to access a protected endpoint after logout, checking session policy) rather than watching redirects alone.

### 11.3. Stale Tokens After Login/Logout

Spring Security clears CSRF tokens at authentication boundaries. With deferred tokens, an SPA may experience:

1. Fetch token `T_before` on the login page.
2. Submit `POST` login with `T_before` and succeed.
3. The session/token repository clears the old expected token.
4. SPA immediately submits a business `POST` using `T_before` and gets `403`.
5. SPA fetches a new `T_after` and succeeds.

**Accurate tests check the full lifecycle**, not "stale tokens always fail in every config". If your app does not rotate tokens as assumed above, inspect the active repository and authentication strategy before writing assertions.

## 12. When the Repository Is Cookie-Based: Also Test Raw/Masked and Cookie Scope

SPAs may use `CookieCsrfTokenRepository` (Servlet) or `CookieServerCsrfTokenRepository` (Reactive). For instance, the browser receives `XSRF-TOKEN` and JavaScript sends `X-XSRF-TOKEN`.

### 12.1. Additional Test Cases

| ID | CSRF Cookie | CSRF Header | Expected Outcome to Verify |
|---|---|---|---|
| **SPA-01** | Server-issued token | Valid raw header, matching handler | Request passes CSRF |
| **SPA-02** | Cookie has token | Header **missing** | Request rejected |
| **SPA-03** | Cookie has token | Header **wrong** | Request rejected |
| **SPA-04** | No CSRF cookie | Fabricated header | Rejected per repository/policy |
| **SPA-05** | Cookie and header match | Handler expects masked form token | May be rejected if config mismatches |
| **SPA-06** | Old token after login/logout | Header still carries old token | Must follow token lifecycle; client fetches fresh token once invalidated |
| **SPA-07** | Cookie overwritten from less-trusted subdomain | Matching header | Evaluate cookie injection/duplicate cookies and signed session binding if present |
| **SPA-08** | CSRF cookie `Domain`/`Path` differs from session cookie | Valid header | Verify browser sends cookie on matching requests |

### 12.2. Do Not Apply Identical Cookie Attributes Mechanically

- **Authentication session cookie:** Typically `HttpOnly; Secure` with appropriate `SameSite` and scope.
- **CSRF cookie read by SPA JavaScript:** May need **no `HttpOnly`**, yet requires tight host/path scoping, XSS controls, and safe token issuance.
- **CSRF header:** Explicitly set by app JavaScript, **unlike** browser-auto-attached cookies.
- **Raw vs. masked:** Right header name with wrong representation can return `403`; tests must match the active handler.
- **HMAC signed double-submit:** A custom design verifying signatures and session binding; standard `CookieCsrfTokenRepository` does not implement that entire model automatically.

Never "fix" SPA CSRF errors by disabling filters on `/api/**` while APIs still accept cookie credentials.

## 13. Real Browser Testing: Distinct from Framework Helpers

### 13.1. What Steps Does Browser E2E Need?

In an authorized environment:

1. **Log in or establish pre-auth session A.** Record real cookies from `Set-Cookie`; verify `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path`.
2. **`GET` the form page or `/csrf`.** Extract the submitted token and field/header names from **the real response**; never copy tokens from a previous run.
3. **`POST` with the same browser session A + valid token.** Confirm the action executes exactly once when authorized.
4. **`POST` with session A omitting the token.** Confirm rejection and **zero side effects**.
5. **`POST` with session A and wrong token.** Confirm rejection and unchanged data state.
6. **Create an independent session B.** Fetch token B, submit token B under session A, and confirm rejection when the repository binds to sessions.
7. **Test JSON/headers separately from forms/parameters.** Record header names, raw/masked format, and any CSRF cookies.
8. **Test `POST` after login/logout/timeout.** Old tokens obey lifecycle rules and the frontend knows how to obtain fresh tokens.
9. **Test routes on other security chains** and side-effecting endpoints using `PUT`/`PATCH`/`DELETE`.
10. **Observe from other origins:** Distinguish same-site cross-origin from cross-site, auto-sent cookies, and CORS preflights; tokenless requests reaching the server with credentials must still be controlled.

Test steps must use **dummy accounts and test data**, never executing mutating requests on production. Redact tokens and cookies in HAR captures before sharing.

### 13.2. Distinguishing Browser Cookie Sending from Client-Injected Cookies

cURL or Postman can manually write:

~~~http
Cookie: JSESSIONID=SESSION_A
~~~

That is great for verifying **server-side token logic**, yet **does not prove** browsers will send the cookie in a specific cross-site request. `SameSite` depends on browser behavior, navigation context, and cookie policies. E2E checks require a real browser or proper browser automation.

### 13.3. Sketch of a Test Using Isolated Browser Contexts

~~~text
Browser Context A:
    GET /login or /csrf -> save session A cookie, token A
    POST protected endpoint + token A -> expect pass CSRF
    POST protected endpoint without token -> expect rejection

Browser Context B:
    GET /login or /csrf -> session B cookie, token B

Browser Context A:
    POST protected endpoint + token B -> expect rejection

After each negative case:
    GET/DB check -> email/theme/roles/balance unchanged
~~~

Both browser contexts must **share zero cookie jars or storage state**. Using two tabs in the **same** browser context shares session cookies, meaning "token A and token B" may not actually belong to separate sessions.

## 14. Designing Test Outcomes to Catch Configuration Mistakes

A valuable test suite must fail if a developer:

- Sets `csrf(csrf -> csrf.disable())` on a cookie-authenticated chain.
- Adds `ignoringRequestMatchers("/api/**")` covering endpoints that accept cookies.
- Changes `POST /logout` into an immediate-action `GET /logout`.
- Renames `_csrf`/`X-CSRF-TOKEN` without updating the frontend.
- Switches from `HttpSessionCsrfTokenRepository` to a cookie repo without configuring an SPA handler.
- Fails to reissue fresh CSRF tokens after authentication or invalidates old ones improperly.
- Introduces a side-effecting `GET` endpoint.
- Places an API security chain with an overly broad matcher ahead of the web chain.
- Accepts Bearer and cookie fallbacks while disabling CSRF assuming the API is "stateless".
- Configures overly permissive Origin/CORS allowing external sites to read tokens from a token endpoint.

**Regression rule:** Every security change should re-run not only positive cases, but also **missing, wrong, wrong-session, wrong-channel, and off-main-route endpoints**.

## 15. Debugging: Why Did a Test Return 403?

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| `POST` with valid token gets `403` | Authentication/authorization failed | Inspect principal, roles, security chain, `AccessDeniedHandler` |
| `POST` missing token returns login redirect | Authentication entry point ran earlier/mid-flow | Use an authenticated test user and inspect security filters |
| Header carries token yet `403` | Wrong header name or raw/masked handler mismatch | Check `CsrfToken.getHeaderName()` and request handler |
| Form token from `GET` fails on `POST` with `403` | `GET` and `POST` used **two different sessions** | Compare `JSESSIONID`/`SESSION` cookies between both steps |
| Fails only after login/logout | Old token cleared or rotated | Fetch fresh token and inspect actual request |
| Fails only for SPA | `XSRF-TOKEN` cookie not issued, JS cannot read it, or wrong header | Check cookie scope, deferred token, handler, and headers |
| Tokenless `POST` still succeeds | CSRF disabled, ignored by matcher, or matched another chain | Inspect chains/matchers, endpoint/method, and business effects |
| Tokenless `GET` succeeds | `GET` is a **safe method** by default | Confirm `GET` is read-only; not a CSRF bug if semantically sound |
| JSON includes `_csrf` yet `403` | Request handler does not extract tokens from JSON properties | Send via proper CSRF header |
| Browser reports CORS error | Preflight/credentials/origin policy | Check whether real `POST` reached server; do not equate CORS with CSRF |
| HTTP client test passes while browser has no cookie | `SameSite`, `Secure`, `Domain`, `Path`, third-party cookie policy | Use Network DevTools |
| `MockMvc` passes while E2E fails | Test helper skips real token rendering/cookie steps | Add `GET` → fetch token → keep session → real `POST` |
| Token A accepted in session B | Repository/token design lacks session binding, or test did not isolate sessions | Check repository, separate cookie jars, and binding requirements |

**Never log raw values of session IDs, CSRF tokens, or access tokens while debugging.** Safer diagnostics include: request method/path, filter chain, token presence/absence, header/parameter name, cookie presence/absence, exception class, and error code.

### 15.1. `MissingCsrfTokenException` and `InvalidCsrfTokenException`

In Spring Security Servlet, you may encounter:

- `MissingCsrfTokenException` when the token is absent in relevant contexts;
- `InvalidCsrfTokenException` when a submitted token is present yet invalid.

Avoid relying on **a single exception class** in place of behavioral checks, as repositories, handlers, and error handling can vary by version and config. On Reactive, trace `CsrfWebFilter` and corresponding access-denied handling.

### 15.2. Do Not Hard-Force Status 403 Across Every Config

`403 Forbidden` is the typical outcome for invalid CSRF, yet apps may configure a custom `AccessDeniedHandler`, authentication entry point, or JSON error body with custom status codes. Tests should:

- Establish the agreed response policy (normally `403`);
- Assert responses against that contract;
- **Always** assert zero side effects when CSRF rejects;
- Never blur the distinction between CSRF failures and authorization failures.

## 16. Layered Test Suite Architecture

| Layer | Tooling | Tests Best | Cannot Prove Alone |
|---|---|---|---|
| **Security filter test** | `MockMvc` + `spring-security-test` | Valid/missing/invalid form/header, matchers, chains | Cookie `SameSite` and real frontend token rendering |
| **Reactive security test** | `WebTestClient` + `spring-security-test` | CSRF `WebFilter`, authorization, and HTTP statuses | Browser auto-sending cookies per `SameSite` |
| **HTTP integration** | Client with explicit cookie jar | `GET` token → `POST` same session, session binding, invalidation | Browser cross-site policy if manually injecting `Cookie` |
| **Browser E2E** | Browser DevTools / automation | Real forms, cookies, CORS, SPA raw/masked, login/logout | Internal HMAC/signature checks without dedicated server tests |
| **Service/repository integration** | Test database / fake service | Zero data writes or events after negative cases | Real frontend rendering/behavior |
| **Security review** | Config inspection & auth flow audit | CSRF exemptions, BFF/cookie fallbacks, trusted origins | Runtime policy enforcement without regression tests |

### 16.1. Suggested Regression Suite Structure

~~~text
csrf/
  expected-value/
    valid-form
    valid-header
  missing/
    missing-form
    missing-header
    empty-value
  invalid/
    random-value
    mutated-value
    wrong-session
    wrong-format
  lifecycle/
    after-login
    after-logout
    expired-session
  routes/
    protected-post-put-patch-delete
    safe-get-no-side-effect
    login-logout
    chain-boundary
  browser/
    same-site-subdomain
    cross-site-form
    spa-cookie-header
    cors-preflight
~~~

This is a **suggested test-case organization**, not mandatory filenames or classes. Within each group, keep test data clear, integration depth appropriate, and failure messages easy to trace.

## 17. Hands-On Exercises

### Exercise 1: Building a Matrix for a Form Application

An app has `GET /account/edit` and `POST /account/email`, authenticating via `JSESSIONID` and storing CSRF tokens in `HttpSession`.

Write at least six tests: valid form, missing token, invalid token, token from another session, read-only `GET`, and `POST` with valid token by an unauthorized user. For negative cases, assert **before/after email**.

**Answer hint:** The token from `GET` must use the same session; missing and invalid must be rejected; token B with session A must be rejected; `GET` must not alter email; a valid CSRF token does not bypass authorization.

### Exercise 2: Diagnosing Why a Header Token Was Rejected

An SPA reads the `XSRF-TOKEN` cookie and sends the `X-XSRF-TOKEN` header, yet the server returns `403`. What must you observe and check?

**Answer hint:** Was the CSRF cookie issued, do scope/`HttpOnly` allow JS reading, is the header name exact, does the handler expect raw or masked tokens, does the request carry the right session cookie, was the token invalidated after login/logout, and did the error genuinely originate from the CSRF filter?

### Exercise 3: Catching Mistakes When an API Switches to JWT

A team migrates their backend to JWT. Initially the SPA attaches the access token in `Authorization`; later they move it into an `HttpOnly` cookie to reduce JS token-reading exposure and disable CSRF claiming "JWT is stateless".

**Answer hint:** Credential transport changed: the browser can now auto-attach the JWT cookie. Re-evaluate CSRF, apply appropriate tokens/defenses for unsafe requests, test cookie-only missing/wrong-token cases, and maintain XSS/session protections.

### Exercise 4: Positive Test Clears CSRF Yet Still Returns 403

A test with `with(csrf())` returns `403` on an endpoint requiring `ROLE_ADMIN`; the mock principal only holds `ROLE_USER`. Can we conclude the CSRF filter is broken?

**Answer hint:** No. The valid CSRF token likely cleared the filter and authorization subsequently blocked it. Grant appropriate roles in the positive test and keep a separate test verifying authorization rejection.

### Exercise 5: Designing an A/B Session Test in Reactive

Use WebFlux's `GET /csrf` to fetch two tokens across two independent `WebSession`s, then `POST` with cookie A and token B. If expected tokens are stored in `WebSession`, what must happen?

**Answer hint:** The request must be rejected with zero side effects. Ensure sessions A and B are genuinely distinct (two cookie jars/browser contexts), not two tabs sharing one session.

## Conclusion

For meaningful CSRF testing, **the three token states—valid, missing, and invalid—are necessary yet not sufficient**. Tests must verify where the repository stores expected tokens, how forms/headers send submitted tokens, how request handlers treat masked/raw tokens, and which session/credentials the browser uses. With synchronizer tokens, A/B session-swapping tests are particularly critical.

Spring Security **Servlet** enables fast tests via `MockMvc`, `csrf()`, `csrf().asHeader()`, and `csrf().useInvalidToken()`. **Reactive/WebFlux** uses `WebTestClient` with `springSecurity()`, `mockUser()`, and `csrf()` to test the web filter. Yet helpers **never replace** E2E flows that fetch real tokens via `GET`, preserve cookies/sessions, and test login/logout, SPAs, and CORS in browsers.

**The invariant guarantee is that write requests missing or carrying invalid tokens cannot cause business side effects**, while valid-token authorized requests continue to work. Combining this test suite with HTTP method controls, session security, CORS, CSP, HSTS, security headers, and HTTP firewall gives **SPRING_SECURITY_HTTP_PROTECTION** verifiable, maintainable defense in depth.

## References

- [Spring Security — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): token repositories, request handlers, masking, SPAs, and matchers.
- [Spring Security — CSRF Testing (Servlet)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()`, `asHeader()`, and `useInvalidToken()`.
- [Spring Security — CSRF Protection (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): Reactive CSRF web filter and token repositories.
- [Spring Security — WebTestClient CSRF Test](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `SecurityMockServerConfigurers.csrf()`.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): threat models, synchronizer/double-submit, `SameSite`, and supporting defenses.
