# Proxy, HTTPS, Cookies, and Redirects in Pre-Production Environments

A Spring Security test can pass with `MockMvc` or `WebTestClient` on `http://localhost`, yet login still fails once the application is placed behind a reverse proxy. Real browsers visit `https://portal.example.test`, while the backend sees HTTP connections from the proxy; session cookies lack `Secure` or have the wrong `SameSite`; the OAuth2/OIDC `redirect_uri` points to `http://app:8080`; or the callback lacks the cookie holding the authorization request, causing `state` validation to fail.

These are not necessarily bugs in `@WithMockUser`, `jwt()`, `oidcLogin()`, or controllers. They are **integration bugs at the boundary across browser, TLS, proxy, Spring Security, and the Identity Provider**. To catch them, tests must move closer to the real deployment topology rather than only injecting a mock principal and asserting 200.

This lesson belongs to the **End-to-End Integration** chapter of the **SPRING_SECURITY_TESTING** module. The module's scope is verifying real authentication, authorization, and HTTP protection using `spring-security-test` on **Servlet** and **Reactive** stacks: `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and permitted/rejected cases. In this lesson, we add **pre-production-like** testing to verify public URLs, HTTPS, cookies, callbacks, sessions, and redirect behavior.

## 1. What Assumptions Does Real Topology Change?

Suppose the system follows this path:

```mermaid
flowchart LR
    Browser["Real Browser: https://portal.example.test"] -->|"TLS"| Proxy["Ingress / reverse proxy"]
    Proxy -->|"HTTP inside trusted network"| App["Spring Boot: http://app:8080"]
    App -->|"Back-channel HTTPS"| IdP["OIDC Identity Provider: https://id.example.test"]
    Browser <-->|"Front-channel redirect"| IdP
    Proxy -.->|"Controlled Forwarded / X-Forwarded-*"| App
```

In this topology, there are **two views of the URL**:

| Property | Browser view | Backend view |
|---|---|---|
| Scheme | `https` | May be `http` |
| Host | `portal.example.test` | `app` or `localhost` |
| Port | Default 443 | 8080 |
| Public path | E.g., `/portal/login` | May be `/login` if proxy strips prefix |
| Cookies | Browser enforces `Domain`, `Path`, `Secure`, `SameSite` | App/proxy emits `Set-Cookie` |
| OIDC callback | IdP redirects browser to public URL | Filter handles request behind proxy |

If the application uses internal addresses to construct absolute URLs, a redirect may be syntactically valid yet **unreachable from the browser** or **absent from the IdP's allowlist**.

We must independently verify:

1. The proxy forwards the right public scheme, host, port, and path **through a trusted mechanism**.
2. Spring Security generates redirect/callback URIs using the public origin.
3. Cookies carry appropriate protective attributes and the browser sends them at required steps.
4. Sessions and OAuth2 authorization requests survive the redirect out to the IdP and back.
5. Real authentication and authorization still reject requests missing credentials/authorities.
6. Client-supplied paths/hosts cannot turn into open redirects or arbitrary trusted issuers.

## 2. Reverse Proxy, TLS Termination, and Canonical Public Origin

**TLS termination** means the browser connects over HTTPS to the proxy, while the proxy may connect over HTTP to the application inside a protected network.

```text
Browser URL  : https://portal.example.test/account
Proxy        : receives TLS on port 443
Backend URL  : http://app:8080/account
Public origin: https://portal.example.test
```

The backend needs to know the public origin when constructing `redirect_uri` for OAuth2/OIDC Login, login page redirects, absolute URLs, secure-channel policies, and cookies.

Reverse proxies typically forward metadata from the original pre-proxy request:

| Header | Typical meaning | Risk |
|---|---|---|
| `Forwarded: proto=https;host=portal.example.test` | Standard scheme/host descriptor | Spoofable by clients if proxy does not sanitize |
| `X-Forwarded-Proto: https` | Scheme used by browser | Wrongly `http` breaks callbacks/HTTPS redirects |
| `X-Forwarded-Host: portal.example.test` | Public host | Unchecked host enables host-header poisoning |
| `X-Forwarded-Port: 443` | Public port | Wrongly 8080 causes callback mismatch |
| `X-Forwarded-Prefix: /portal` | Public prefix when proxy rewrites | Prefix gets duplicated or dropped |
| `X-Forwarded-For` | IP chain across proxies | Client can spoof IP if trust chain is misconfigured |

**Trust boundary:** A request carrying `X-Forwarded-Proto: https` does not automatically mean the browser used TLS. Headers are trustworthy only when the reverse proxy **strips/overwrites untrusted incoming headers**, the application has no arbitrarily exposed internal ports, and it trusts only system-managed proxies.

If the application uses a host allowlist or fixed canonical external URL, treat that as an **independent constraint** alongside forwarded header processing. Never allow an arbitrary `X-Forwarded-Host` to generate redirects to an attacker-controlled host.

## 3. Configuring Spring Boot to Understand Forwarded Headers

A common Spring Boot option when running behind a reverse proxy:

```yaml
server:
  forward-headers-strategy: framework
```

When this mode is chosen, Spring Framework processes forwarding metadata for the corresponding Servlet/Reactive stack. Some environments use `native`, relying on the container or infrastructure. **Do not stack multiple header-processing layers** without verification; URLs may get double-rewritten.

Required deployment safeguards:

- Only trusted ingress or gateways may send forwarded metadata to the backend.
- The proxy strips original `Forwarded`/`X-Forwarded-*` headers sent by untrusted clients and sets the accurate values.
- Backend ports are not directly publicly exposed, or are protected by equivalent network policies.
- HTTPS redirects are handled explicitly at either the edge or the app to avoid infinite redirect loops between them.
- Verify what the browser observes through the real proxy; do not rely solely on backend logs.

Do not fix a broken redirect by hard-coding a URL in a controller when the root cause is ignored trusted proxy headers. Nor should you trust all forwarded headers just to make tests pass.

Example HTTP request **received by the backend from the proxy**:

```http
GET /oauth2/authorization/corporate HTTP/1.1
Host: app:8080
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 443
```

In tests, explicitly sending those headers simulates proxy-supplied metadata. It **does not yet prove the real proxy sanitizes headers or that the browser actually used TLS**.

## 4. OAuth2/OIDC: Redirect URI Must Use the Public Origin

Suppose the application registers the `corporate` client:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          corporate:
            provider: company-idp
            client-id: ${OIDC_CLIENT_ID}
            client-secret: ${OIDC_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: [openid, profile, email]
        provider:
          company-idp:
            issuer-uri: https://id.example.test/realms/staff
```

With the right public origin:

```text
Login start:
  https://portal.example.test/oauth2/authorization/corporate
Public callback registered at IdP:
  https://portal.example.test/login/oauth2/code/corporate
Backend behind proxy receives:
  http://app:8080/login/oauth2/code/corporate?code=...&state=...
```

**Public redirect URI and backend URL are not the same.** The IdP must accept the URI visited by the browser, not `http://app:8080/...`. A wrong scheme, hostname, port, or path can trigger `redirect_uri_mismatch`.

```mermaid
sequenceDiagram
    actor Browser
    participant Proxy as HTTPS Reverse Proxy
    participant App as Spring Security Client
    participant IdP as OIDC Provider
    Browser->>Proxy: GET /oauth2/authorization/corporate over HTTPS
    Proxy->>App: HTTP + controlled forwarded origin
    App->>App: Select ClientRegistration, generate state and authorization request
    App-->>Proxy: 302 Location: IdP /authorize with public redirect_uri
    Proxy-->>Browser: Redirect and session cookie if any
    Browser->>IdP: Front-channel request /authorize
    IdP-->>Browser: Redirect to public callback with code and state
    Browser->>Proxy: GET callback + session cookie if policy permits
    Proxy->>App: HTTP callback, forwarding cookie
    App->>App: Match state against saved authorization request
    App->>IdP: HTTPS POST token endpoint
    IdP-->>App: Token response, ID token for OIDC
    App->>App: Verify ID token, build Authentication, save SecurityContext
    App-->>Browser: Redirect to post-login page
```

Diagnostic clues:

| Symptom | Where to investigate |
|---|---|
| IdP reports `redirect_uri_mismatch` | Public URI in authorize request and IdP allowlist |
| Redirect points to `http://app:8080` | Forwarded scheme/host/port, base URL |
| Callback URL is right but `invalid_state` | Session/cookie, SameSite, path/domain, or replicas |
| State matches but token exchange fails | Code, client authentication, PKCE, back-channel TLS |
| Token issued but login fails | ID token, nonce, issuer/audience/JWKS, UserInfo |
| Login succeeds but resource gets 403 | Authority/role mapping, HTTP/method security |

Do not treat a `302` as proof that OIDC login completed. The first `302` merely initiates the authorization request; the `302` after the callback could be either success **or an error page**, depending on `Location`.

## 5. Path Prefixes and Rewrites: Bugs Are Not Limited to Scheme/Host

A deployment may publish an application under `https://portal.example.test/app` while the proxy strips the `/app` prefix when calling the backend:

```text
Browser GET : /app/oauth2/authorization/corporate
Proxy       : rewrite /app/... -> /...
Backend GET : /oauth2/authorization/corporate
Expected public callback:
  https://portal.example.test/app/login/oauth2/code/corporate
```

If Spring Security does not know the external prefix, callbacks can be generated missing `/app`. Conversely, if the proxy does not strip the prefix and the app also configures context path `/app`, adding `X-Forwarded-Prefix: /app` can produce `/app/app/...`.

Before changing configuration, determine:

1. What path does the browser send?
2. Does the proxy preserve or strip the prefix?
3. Does the application already have `server.servlet.context-path`, WebFlux base path, or a router prefix?
4. Does the proxy emit `X-Forwarded-Prefix`, and how does the framework interpret it?
5. What callback path is configured in `ClientRegistration` and registered at the IdP?

**Do not assume all three mechanisms**—proxy rewriting, app context path, and `X-Forwarded-Prefix`—need to be enabled together. Choose one consistent configuration and test real public URLs. WebFlux base path details depend on router wiring and version; observe `Location` rather than inferring from a single property.

## 6. Session Cookies: Secure, HttpOnly, SameSite, Domain, and Path

In session-based login flows, Spring Security needs to retrieve the saved authorization request when the browser returns to the callback. Sessions may be identified by cookies such as `JSESSIONID` on Servlet containers, `SESSION` in some Spring Session/WebFlux setups, or a custom name. **Do not hard-code the cookie name** if the application supports multiple deployments.

| Attribute | Effect | What to verify |
|---|---|---|
| `Secure` | Browser sends cookie only over appropriate secure connections | Production session cookies on HTTPS require Secure |
| `HttpOnly` | Ordinary JavaScript cannot read the cookie | Session cookies unneeded by JavaScript must be HttpOnly |
| `SameSite=Lax` | Restricts cross-site cookie sending, typically allowing top-level safe navigation | Suits many OIDC GET callbacks |
| `SameSite=Strict` | Stronger cross-site restriction | May withhold cookie on callback from IdP |
| `SameSite=None` | Allows use across cross-site contexts | Requires Secure; assess CSRF/third-party-cookie policies |
| `Path` | Restricts URL paths receiving the cookie | Must cover both callback and session-protected pages |
| `Domain` | Host/subdomain scope for sending cookie | Prefer host-only unless subdomain sharing is required |
| `Max-Age`/`Expires` | How long the browser retains the cookie | Should align with timeout/logout policy |

Example response header:

```http
Set-Cookie: JSESSIONID=test-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is a **synthetic session ID for illustration**. Never put real cookies/sessions into logs, screenshots, CI artifacts, or documentation. A cookie can be rejected by a browser even if `Set-Cookie` looks valid, depending on context policies and client settings.

### SameSite and OIDC callbacks

A standard login round-trip takes the browser from the app to the IdP and back:

- With a **GET** callback via top-level navigation, `SameSite=Lax` usually sends the session cookie back; the app locates the authorization request matching `state`.
- If the IdP uses `response_mode=form_post`, the callback is a **cross-site POST** initiated by the IdP's page. `SameSite=Lax` may cause the browser **not to send the cookie**, preventing Spring from finding the state/session.
- `SameSite=None; Secure` may be needed for certain cross-site POST flows, but evaluate the risks, CSRF, and browser cookie rules. Never relax the entire session cookie just because one test failed.
- Two different origins can share the same site, while an HTTPS and HTTP URL on the same hostname can be treated as cross-site under schemeful same-site rules. **Same-origin and same-site are not identical.**
- Browsers may block third-party cookies or cookies inside iframes even when the server sets `SameSite=None`.

A simple HTTP client can send cookies on any request when programmed to do so, yet **does not fully simulate a real browser's SameSite policy**. Testing cookie attributes at the HTTP layer and testing redirects in a real browser provide two distinct pieces of evidence.

## 7. Cookie Configuration in Servlet and Reactive

A Spring Boot option for Servlet:

```yaml
server:
  forward-headers-strategy: framework
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
```

Verify exact property names and behavior on **your project's Spring Boot version**. With Spring Session, external session stores, gateways, and custom containers, where `Set-Cookie` is emitted or serialized may vary.

Setting `secure: true` **does not by itself prove the browser used TLS**. It only instructs the server to emit the cookie with the Secure flag. Verify the public TLS path, HTTP→HTTPS redirect, and the actual cookie received by the browser.

In WebFlux, session cookies can be customized via `WebSessionIdResolver`, such as `CookieWebSessionIdResolver` with matching cookie configuration. Do not copy properties under `server.servlet.*` expecting them to configure Reactive sessions; the two stacks use different session mechanisms.

### Session cookies vs. CSRF cookies

An application may also issue `XSRF-TOKEN` when using `CookieCsrfTokenRepository`. An SPA might need JavaScript to read the CSRF token value and send it back in a header; in that case, the `HttpOnly` policy for the **CSRF cookie** may differ from the **session cookie**.

Do not strip `HttpOnly` from the session cookie simply because an SPA needs to read the CSRF cookie. `SameSite` is an additional defense layer, not a complete replacement for CSRF checks. Cookie prefixes like `__Host-` also carry strict requirements (Secure, Path=/, no Domain, HTTPS context) and must be tested in a browser if adopted.

## 8. Sessions, State, and SecurityContext Across Multiple Redirects

For an OAuth2 Login configuration storing authorization requests in an HTTP session, each step relies on different data:

| Step | What browser/app must retain | Common failure |
|---|---|---|
| GET login start | App creates authorization request with `state` and possibly PKCE/nonce | Session not created when needed |
| Redirect to IdP | Browser saves session cookie from app | Cookie rejected by browser due to Domain/Path/Secure |
| Callback to app | **Old** session cookie + `code`/`state` from IdP | Session mismatch, `invalid_state` |
| Token exchange | ClientRegistration, code, redirect URI, PKCE verifier | `invalid_grant`/`invalid_client` |
| Login completion | Authentication/authorized client/SecurityContext per policy | Session fixation, new cookie rejected by browser |
| Post-login requests | Post-login cookie or credentials | User appears anonymous again, redirect loop |

With session-based authentication, the cookie may **be rotated** upon successful login due to session fixation protection. Therefore, tests must not assert that a single session ID remains identical from start to finish. The proper expectation is that **the user remains authenticated with the new cookie received by the browser**.

Conversely, the callback request **before login completes** must correlate with the original authorization request to verify `state`. If a proxy/load balancer routes requests to two replicas whose session data lives in local memory without sticky sessions or a shared store, the callback may fail to find the authorization request.

### Multiple replicas and shared sessions

```mermaid
flowchart TD
    B["Browser sends session cookie"] --> P["Load balancer"]
    P --> A["App replica A"]
    P --> C["App replica B"]
    A --> S["Shared session store"]
    C --> S
    A --> I["IdP"]
    C --> I
```

Multi-replica environments require a consistent state strategy: a shared session store, properly constrained sticky sessions, or another controlled authorization request repository design. Testing against a single instance on a developer machine cannot catch this bug.

With stateless Bearer JWT APIs, browsers might not use session cookies, yet that **does not mean OAuth2 browser login needs no state**. Never disable authorization request storage or state verification just to make the flow "stateless."

## 9. Distinguishing 302, 303, 307 Redirects and HTTPS Upgrades

Different redirect status codes carry different semantics:

| Code | Typical handling | What to watch out for |
|---|---|---|
| `301` | Permanent relocation; may be cached | Be careful when changing environments |
| `302` | Common redirect during login | Browsers have historical rules around method changes |
| `303` | Browser performs GET to target, useful after POST | Helps avoid duplicate POSTs on navigation success |
| `307` | Preserves original method and body | Avoid accidentally redirecting POSTs containing credentials to another host |
| `308` | Permanent redirect preserving method/body | Requires extra care when changing scheme/host |

Not every `302` is an OAuth2 authorization redirect; `Location` could point to the login page, callback, an error page, or a page requested before login. **Assert status + Location + session state**, not merely `is3xxRedirection()`.

HTTPS upgrades are typically handled at the ingress (HTTP → HTTPS). If the application also enforces HTTPS based on its backend HTTP connection without honoring a proxy-verified `X-Forwarded-Proto: https`, external browser HTTPS requests can enter an infinite redirect loop. Verify:

1. Public HTTP requests are upgraded to HTTPS per policy.
2. Public HTTPS requests are **not** redirected back onto themselves.
3. `Location` contains no internal host/port and does not redirect to arbitrary hosts.
4. Session cookies are only sent by the browser over HTTPS per policy.
5. HSTS is emitted appropriately once HTTPS infrastructure is ready (do not introduce HSTS in tests as a substitute for TLS).

### Saved requests and post-login destinations

When a user visits `/reports` while unauthenticated, Spring Security may save the original request before sending the browser through login. After a successful callback, a success handler may navigate back to `/reports`. This is a legitimate redirect distinct from the IdP's URL.

If the application accepts a `next` or `returnUrl` parameter, **never redirect directly to an arbitrary client-supplied absolute URL**. Constrain destinations with an allowlist/relative-path policy to prevent open redirects. Tests must cover both valid paths and malicious cases like `next=https://evil.example.test` being rejected/normalized per contract; never let `Location` contain an attacker-chosen domain.

## 10. Designing Test Layers: One Helper Does Not Prove Everything

| Layer | Example tools | Suitable to verify | Does not prove on its own |
|---|---|---|---|
| Unit | URL builder, cookie policy, redirect validator tests | Policies on deterministic inputs | Proxy TLS, browser cookies |
| Servlet HTTP integration | `MockMvc` + security filters | Redirects from forwarded metadata, request state | Reverse proxy sanitized headers |
| Reactive HTTP integration | `WebTestClient` bound to application context | WebFilterChain, Reactor Context, redirects | Browser enforcing SameSite |
| OAuth2/OIDC callback integration | Mock IdP/token/JWKS server | State, callback, code exchange, ID token validation | Real TLS/browser if context is still mocked |
| Live HTTPS integration | App behind proxy + HTTP client | Certificates, public Location, Set-Cookie, topology | Full browser cookie policies |
| Browser end-to-end | Browser automation + test IdP | Cookies stored/sent by browser, cross-site redirects, login/logout | Every production IdP and browser version |

This layering keeps low-level tests fast while still providing evidence for risks that only surface in deployment. Not every unit test needs to spin up a proxy; critical URL/cookie flows need at least one pre-production-like integration pass.

`@WithMockUser`, `jwt()`/`mockJwt()`, and `oidcLogin()`/`mockOidcLogin()` test **authorization with a mock principal**. They **do not** run browser redirects, persist sessions across an IdP, call token/JWKS endpoints, or verify Secure/SameSite cookies from a browser. A 200 test using `oidcLogin()` is not proof that OIDC callbacks work behind an HTTPS proxy.

## 11. MockMvc: Verifying Public Redirect URIs with Forwarded Metadata

Assume the test context has:

- A Servlet `SecurityFilterChain` enabling `oauth2Login()`.
- A `ClientRegistrationRepository` registering `corporate` with a fixed test `authorizationUri`, avoiding network discovery.
- `server.forward-headers-strategy=framework` or a `ForwardedHeaderFilter` registered **exactly once**, so MockMvc requests are genuinely interpreted using forwarded headers.

Checking the public URI in the authorization request:

```java
import java.net.URI;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest(properties = {
    "server.forward-headers-strategy=framework"
})
@AutoConfigureMockMvc
class ForwardedOAuth2RedirectMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void authorizationRedirectUsesPublicHttpsOrigin()
            throws Exception {
        MvcResult result = mvc.perform(
                get("/oauth2/authorization/corporate")
                    .header("X-Forwarded-Proto", "https")
                    .header("X-Forwarded-Host", "portal.example.test")
                    .header("X-Forwarded-Port", "443"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        String location = result.getResponse().getRedirectedUrl();
        assertThat(location).isNotNull();
        assertThat(location)
                .startsWith("https://id.example.test/");

        Map<String, String> query = queryForm(
                URI.create(location).getRawQuery());

        assertThat(query)
            .containsEntry("response_type", "code")
            .containsEntry("client_id", "portal-client")
            .containsEntry("redirect_uri",
                "https://portal.example.test/login/oauth2/code/corporate");
        assertThat(query.get("state")).isNotBlank();
    }

    private static Map<String, String> queryForm(String rawQuery) {
        Map<String, String> result = new LinkedHashMap<>();
        for (String parameter : rawQuery.split("&")) {
            String[] pair = parameter.split("=", 2);
            String key = URLDecoder.decode(
                pair[0], StandardCharsets.UTF_8);
            String value = URLDecoder.decode(
                pair.length == 2 ? pair[1] : "",
                StandardCharsets.UTF_8);
            result.put(key, value);
        }
        return result;
    }
}
```

This is a **test snippet wired into an application holding the client registration and security chain described above**: `portal-client`, `https://id.example.test/`, and the callback must be configured in the fixture. To keep the context from calling a production IdP, build the registration in Java pointing to test endpoints or a mocked metadata server.

The `queryForm(...)` helper decodes the raw query to compare percent-encoded URIs rather than asserting parameter ordering in `Location`. This parser retains only the last value for duplicate parameter names; use `MultiValueMap` if duplicate parameters must be inspected. Never decode the query twice, as `%` or `+` characters can be altered unexpectedly.

Sending `X-Forwarded-Proto: https` directly from MockMvc only proves the application **accepts and interprets** the header in tests. It **does not** prove the production proxy generated the header from real TLS, stripped forged headers, or enforced a host allowlist. Send forged headers through **a public proxy entrypoint in a test environment** to verify sanitization; never treat MockMvc as proof of ingress security policies.

## 12. MockMvc: Preserving the Same Session and State at Callback

An OAuth2/OIDC integration test must start with the login-initiation request, retain session and state, and pass **the same session** into the callback:

```java
MvcResult start = mvc.perform(
        get("/oauth2/authorization/corporate")
            .header("X-Forwarded-Proto", "https")
            .header("X-Forwarded-Host", "portal.example.test"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

String location = start.getResponse().getRedirectedUrl();
String state = queryForm(URI.create(location).getRawQuery())
        .get("state");
assertThat(state).isNotBlank();

MockHttpSession session =
        (MockHttpSession) start.getRequest().getSession(false);
assertThat(session).isNotNull();

// Before the callback, the mock IdP must be prepared:
// 1. Accept the fixture authorization code.
// 2. Return a valid token response (OIDC needs a signed ID token and test JWKS).
// 3. Provide UserInfo when the login configuration requires it.
MvcResult callback = mvc.perform(
        get("/login/oauth2/code/corporate")
            .param("code", "test-code-001")
            .param("state", state)
            .session(session)
            .header("X-Forwarded-Proto", "https")
            .header("X-Forwarded-Host", "portal.example.test"))
    .andReturn();

// Assert success/failure handler per the configured application.
// After login, use the fixture's actual session/cookie to GET protected resources.
```

This is a **test skeleton**, not a full mock IdP setup. A test IdP must return valid tokens/UserInfo/ID tokens, and the callback must traverse the right security filter chain. Never conclude login succeeded solely because the callback returned `302`.

Required control cases:

| Case | Changed input | Expected |
|---|---|---|
| Valid callback | Same session, matching state, valid code | Creates Authentication and session once token/ID token validates |
| Callback missing session | Authorization request no longer present | Does not log in |
| Callback wrong state | State altered | Does not exchange code as a valid request |
| Valid state, token endpoint returns `invalid_grant` | Code rejected | Login fails, no authorities granted |
| ID token wrong issuer/signature/audience/nonce | Invalid OIDC token response | Does not log in |
| Has session but lacks role | User authenticated, insufficient authority | Cannot access protected resource |

Verify `SecurityContext` via an endpoint that only returns data when a valid Authentication exists, or read the matching session in the test context. Never inspect `SecurityContextHolder` on the **test thread** assuming it reflects the server request's context. When the mock IdP enforces single-use codes, also test authorization code replay.

### Session fixation protection rotates cookies after login

Spring Security may rotate the session ID upon successful authentication to mitigate session fixation. Therefore, never assert that a session ID must **remain identical** from flow start through post-login. Assert that the new cookie (if issued) is accepted by the browser and subsequent requests remain authenticated. When integrating with Spring Session or other containers, ID/cookie rotation behavior may vary.

## 13. Reactive: WebTestClient and WebSession Are Not MockHttpSession

In WebFlux, Spring Security uses `SecurityWebFilterChain` and `WebSession`. Testing redirects with forwarded metadata:

```java
@Test
void reactiveLoginRedirectUsesExternalHttpsOrigin() {
    var response = webTestClient.get()
        .uri("/oauth2/authorization/corporate")
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "portal.example.test")
        .header("X-Forwarded-Port", "443")
        .exchange()
        .expectStatus().is3xxRedirection()
        .returnResult(Void.class);

    URI location = response.getResponseHeaders().getLocation();
    assertThat(location).isNotNull();
    assertThat(location.getHost()).isEqualTo("id.example.test");

    Map<String, String> params = queryForm(location.getRawQuery());
    assertThat(params.get("redirect_uri")).isEqualTo(
        "https://portal.example.test/login/oauth2/code/corporate");
}
```

The method above is a **snippet for a WebFlux test** configured with `ReactiveClientRegistrationRepository`, security web filters, and appropriate forwarding configuration; it reuses `queryForm(...)` from section 11. It does not use Servlet `MockMvc`. When building `WebTestClient` manually from an application context, attach Spring Security via the appropriate configurer like `springSecurity()`; a client bound directly to a controller may bypass security.

### Preserving the WebSession cookie across two HTTP exchanges

```java
var startResult = webTestClient.get()
        .uri("/oauth2/authorization/corporate")
        .exchange()
        .expectStatus().is3xxRedirection()
        .returnResult(Void.class);

String state = queryForm(
        startResult.getResponseHeaders().getLocation().getRawQuery())
        .get("state");

ResponseCookie sessionCookie =
        startResult.getResponseCookies().getFirst("SESSION");
assertThat(sessionCookie).isNotNull();

// The mock IdP has queued a valid token response / UserInfo / ID token.
webTestClient.get()
        .uri(builder -> builder
            .path("/login/oauth2/code/corporate")
            .queryParam("code", "code-reactive-001")
            .queryParam("state", state)
            .build())
        .cookie(sessionCookie.getName(), sessionCookie.getValue())
        .exchange();
```

`SESSION` is the common default name for WebSession, **not mandatory for every project**; if a custom cookie name is configured, extract the exact name from the response. Import `org.springframework.http.ResponseCookie`, `java.net.URI`, and the corresponding test classes.

If the test client holds a cookie jar or is reused across multiple tests, isolate state so one test never picks up another's session. After the callback, check the success handler, `SecurityContext`, and protected endpoints rather than only inspecting the returned status code.

`webTestClient.mutateWith(mockOidcLogin())` attaches a mock Authentication and **bypasses the callback**, so it cannot be used to conclude cookies or state survived an IdP round-trip. Nor does `WebTestClient` itself fully simulate a real browser's `SameSite` cookie-sending decisions.

## 14. Live HTTPS Integration: Inspecting Exact Responses Through the Proxy

When testing the real deployment path, connect to **the test environment's public address** over HTTPS rather than calling an internal port. An HTTP client that lets you inspect each redirect and header individually:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest startRequest = HttpRequest.newBuilder(
        URI.create(
            "https://portal.example.test/oauth2/authorization/corporate"))
        .GET()
        .build();

HttpResponse<Void> response = client.send(
        startRequest,
        HttpResponse.BodyHandlers.discarding());

assertThat(response.statusCode()).isBetween(300, 399);

String location = response.headers()
        .firstValue("Location")
        .orElseThrow();
assertThat(location).startsWith(
        "https://id.example.test/");

List<String> cookies =
        response.headers().allValues("Set-Cookie");
// If a session cookie is issued at this step,
// verify Secure, HttpOnly, SameSite, and Path/Domain against the contract.
```

This is a **smoke test template**; it cannot run against `example.test` without DNS, TLS certificates, and a mock IdP set up for the test environment. Since real TLS must be verified, never "fix" certificate errors by disabling TLS hostname/certificate verification in the HTTP client. Use an internal CA trusted in the test environment.

Intentionally use `Redirect.NEVER` to inspect `Location` and `Set-Cookie` at every step. If an HTTP client automatically follows all redirects, it is easy to see only the final page and miss a wrong-origin redirect, a cookie issued at an early step, or a redirect loop.

### Testing Secure/HttpOnly/SameSite cookies through the proxy

When an endpoint creates a session and the response genuinely emits a cookie:

```java
assertThat(cookies).anySatisfy(setCookie -> {
    assertThat(setCookie).contains("Secure");
    assertThat(setCookie).contains("HttpOnly");
    assertThat(setCookie).contains("SameSite=Lax");
});
```

This is an illustrative assertion for a **SameSite=Lax** contract; if the app uses a different cookie or a flow requires `SameSite=None; Secure`, update expectations to match the approved policy. Parse cookie attributes properly in rigorous tests; simple substring checks can yield false positives if the cookie name and individual attributes are not explicitly verified.

Some containers/session managers only emit cookies when a session is created, not on every request. Before asserting `Set-Cookie`, pick a request that actually creates/updates a session; a cookie-less response on a public endpoint is not automatically an error.

What a live HTTP client still **does not** prove: whether a browser sends cookies on cross-site redirects per `SameSite`, whether the login UI works, JavaScript/cookie policies in Chrome/Firefox/Safari, or whether the IdP renders in an iframe. Those cases require browser end-to-end tests.

## 15. Browser-Level E2E: Verifying Behaviors MockMvc Cannot Simulate

A high-level browser test using a real browser or browser automation can observe:

1. The browser visits `https://portal.example.test/reports` while unauthenticated.
2. Spring Security saves the request if configured and redirects the user to login/IdP.
3. The test IdP displays its login UI, and the test user logs in.
4. The browser returns to the exact public callback with authorization code and state.
5. The browser **genuinely sends the session cookie** to the callback; the request targets the right Host/Path/Scheme.
6. The server exchanges the code for tokens, verifies the ID token if OIDC, and builds Authentication.
7. The browser receives the post-login cookie and follows the redirect to the saved page.
8. `GET /reports` returns the logged-in user's content.
9. An unauthorized request to a sensitive endpoint is rejected (403 or an appropriate access-denied page).
10. After logout, the same browser can no longer access protected content using the old session.

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant Proxy as Reverse Proxy
    participant App as Spring Security
    participant IdP as Test IdP
    User->>Browser: Open /reports over HTTPS
    Browser->>Proxy: GET /reports (unauthenticated)
    Proxy->>App: Request via trusted forwarding
    App-->>Browser: Login / authorization redirect + cookie
    Browser->>IdP: Navigate and sign in
    IdP-->>Browser: Callback GET code/state
    Browser->>Proxy: Callback + cookie per browser policy
    Proxy->>App: Callback, cookie remains valid
    App->>IdP: HTTPS token exchange
    IdP-->>App: Token / ID token
    App-->>Browser: Login success + session cookie/redirect
    Browser->>Proxy: GET /reports
    Proxy->>App: Authenticated, sufficient authority
    App-->>Browser: 200 authorized data
```

Inspect **network traces** and the browser's cookie store in the test environment, while **never exporting real tokens, session IDs, or authorization codes into public artifacts**. In test automation, retain only sanitized metadata: request paths, redirect hosts/paths, cookie attributes, and authenticated/unauthenticated state.

A browser test must use **the public address through the proxy**, never navigating directly to `http://app:8080`. If a test "passes" only by manually injecting a cookie that a real browser would never accept under SameSite/Domain/Secure policies, that result only validates the backend path, not the browser flow.

### Isolating test browsers and test IdPs from production

Use a controlled IdP with dedicated client registrations, signing keys, and test accounts. Production accounts, production client secrets, and real user access tokens are unnecessary for tests. In browser automation environments, pass test secrets via secret managers/CI variables; never embed them in screenshots or traces.

When the test IdP supports multiple response modes, create two independent tests:

- **Authorization Code + GET callback:** expect the session cookie to be sent under the right SameSite policy; `state` matches.
- **form_post callback:** observe whether the browser sends the session cookie in a cross-site POST; if not, identify the root cause and adopt an approved solution rather than disabling state checks.

## 16. Modeling Bugs That Localhost Environments Hide

| Scenario | What localhost tests easily miss | Evidence needed close to production |
|---|---|---|
| TLS terminated at proxy | App thinks requests use HTTP | Browser HTTPS and HTTPS `redirect_uri` |
| Missing forwarded proto | `http://localhost` still works | Public `Location` does not downgrade to HTTP |
| Spoofed forwarded host | Direct MockMvc accepts arbitrary headers | Proxy strips/overwrites headers, no open redirect |
| Wrong forwarded prefix | App runs at root path | Callback path matches external prefix |
| Wrong host/port | Local IdP accepts localhost | IdP allowlist matches exact public URI |
| Cookie missing Secure | Local HTTP still accepts cookie | Real `Set-Cookie` over HTTPS and browser sends securely |
| Cookie wrong Domain/Path | Local endpoints share host/path | Cookie appears on callback request at the exact path |
| SameSite=Strict | Direct callback test manually attaches session | Browser cross-site GET callback retains state |
| SameSite=Lax with form_post | HTTP test client forces cookie in POST | Whether browser sends cookie on cross-site POST |
| Session only in replica A's memory | Only one instance running | Callback routed to replica B still finds state |
| Session fixation/rotation | Test pins a fixed session ID | Browser receives and uses the new ID after login |
| HTTP→HTTPS redirect loop | Mock requests bypass edge | Public HTTPS requests stay stable without infinite 302s |
| Saved request wrong path | Visiting login page directly | Post-login returns to the allowed original path |
| Open redirect via `next` | Only tested internal redirects | Malicious external URLs are blocked |
| Token/JWKS networking | `mockOidcLogin()` skips IdP | Test tokens/JWKS verified over back-channel |
| Logout cookie wrong Path | Unit test only clears in-memory session | Browser stops sending old session after logout |

### Do not confuse CORS with browser redirects

OAuth2 Authorization Code typically uses **top-level browser navigation** between the application and the IdP, not a cross-origin `fetch()` from JavaScript. Consequently, a browser failing to send cookies on a redirect is **not automatically a CORS error**.

CORS governs cross-origin HTTP requests initiated by scripts/APIs and preflight checks where applicable. Opening `Access-Control-Allow-Origin: *` will not make a `SameSite=Lax` cookie get sent in a cross-site POST callback, nor will it fix a redirect URI mismatch. For APIs using credentials/cookies via XHR, configure CORS intentionally and never combine wildcard origins with credentials carelessly.

## 17. Testing Post-Login Authorization: Distinguishing 401, 403, and Redirects

Proxy/HTTPS/cookies are only the **transport path**. That path working properly does not guarantee endpoints are authorized correctly. When testing close to production, include at least these cases:

| User state | Request | Expected per configuration |
|---|---|---|
| Anonymous | `GET /reports` requiring login | Redirect to login/IdP or 401 depending on entry point |
| Logged in, missing `ROLE_REPORTS` | `GET /reports` | 403 or equivalent access-denied page |
| Logged in, has `ROLE_REPORTS` | `GET /reports` | 200, returns the right user's data |
| Logged in as tenant A | `GET /tenants/B/reports` | Rejected or hidden 404 per domain policy |
| Expired session | `GET /reports` with old cookie | Cannot retrieve protected data |
| Logged out | `GET /reports` with old cookie | No longer treated as authenticated |
| Resource Server API with invalid-signature JWT | Bearer request | 401 at authentication layer |
| Resource Server API with valid JWT lacking scope | Bearer request | 403 per authority policy |

A browser request to a UI may receive a **302 to the login page** when unauthenticated, whereas a REST API using Basic/Bearer entry points typically returns **401**. Both are valid policies. What must be proven is that unauthenticated users cannot access protected resources, and missing authority is never confused with a network/redirect error.

`MockMvc`/`WebTestClient` remain very useful at the authorization layer: use `@WithMockUser`, `jwt()`/`mockJwt()`, and `oidcLogin()`/`mockOidcLogin()` to supply principals with and without authorities. Still, follow up with an integration test through the proxy/cookie path to prove **real principals are created and maintained properly**.

### CSRF and browser sessions

For an application relying on cookies as the browser's automatic authentication mechanism, verify CSRF policies for state-changing requests:

- A valid session and sufficient authority do **not automatically** include a valid CSRF token.
- A POST missing a CSRF token can be rejected with 403 before reaching the controller.
- A valid POST requires both the right authority **and** a CSRF token per the application's mechanism.
- Stateless Bearer APIs whose credentials are never automatically attached by browsers have a different threat model; do not assume every API must share the same CSRF configuration.

`SameSite` cookies do not replace CSRF checks for all architectures; a successful login test does not prove POST endpoints are protected.

## 18. Investigation Workflow When Bugs Only Appear After Deployment

When local tests pass but staging/production fails, gather evidence in sequence:

1. **Draw the topology:** browser → edge TLS → proxy → backend → IdP. Record public scheme/host/path and backend URLs.
2. **Inspect the first Location:** which host does the browser start login at, which IdP is it redirected to, and what exact encoded value is in `redirect_uri`?
3. **Compare against allowlist:** the URI sent to the IdP must match the approved client registration.
4. **Inspect cookies at initiation:** did the browser receive a session cookie; are there Secure/SameSite/Domain/Path warnings?
5. **Inspect the callback:** is the method GET or POST; which cookies were sent; does `state` match the original authorization request?
6. **Check sessions across replicas:** do the authorization request and context exist on the backend instance handling the callback?
7. **Check the back-channel:** token endpoint, TLS, client authentication, PKCE, and ID token/JWKS/issuer; do not blame every failure on cookies.
8. **Check post-login behavior:** success `Location`, new session cookie, SecurityContext, authorities, saved requests, and redirect loops.
9. **Check negative cases:** anonymous/missing-authority/cross-tenant requests, mismatched-state callbacks, and expired cookies still get rejected.
10. **Check trust boundaries:** external spoofed forwarding headers cannot alter the public origin or redirect target; the app is not reachable directly via internal hostnames.

Never log full `Cookie`, `Authorization`, `code`, `id_token`, or `client_secret` values while debugging. Log correlation IDs, `registrationId`, cookie presence/absence, HTTP status codes, normalized public hosts, and the exact failure stage in the flow.

## 19. Pre-Production Environment Sign-Off Checklist

Before declaring the login flow ready:

1. Public HTTPS endpoints use certificates trusted by browsers/test clients; certificate validation is never disabled.
2. Proxies trust only sanitized forwarding headers, and backends expose no direct ports bypassing policy.
3. `redirect_uri` uses the exact public scheme/host/port/prefix and is registered at the IdP.
4. There is a single clear layer interpreting forwarded headers, with no double-rewriting.
5. Login initiation includes `state`, PKCE when applicable, and the authorization request stays stored long enough for the callback.
6. Session cookies carry `Secure`, `HttpOnly`, `Path`, `Domain`, and `SameSite` per policy; real browsers accept and resend them.
7. GET callbacks and `form_post` callbacks (if used) are tested against real browser cookie behavior.
8. Callbacks with wrong `state`/missing sessions do not create authentication.
9. Token endpoint/JWKS/ID tokens are tested via a mock IdP or real test IdP, not replaced entirely with `mockOidcLogin()`.
10. Sessions work across replicas or follow a verified state-storage strategy.
11. Post-login redirects do not fall back to HTTP/internal hostnames; no redirect loops or open redirects exist.
12. Successful login grants the right authorities; anonymous, insufficient-authority, and cross-tenant requests are rejected.
13. Logout/session expiry prevents old cookies from opening protected resources.
14. Browser traces, logs, and CI artifacts contain no real secrets/tokens/cookie values.

## 20. Comprehensive Practice Exercise

A reporting service has a browser UI using OIDC Login and an API accepting Bearer JWTs. Externally it is served at `https://portal.example.test/app`; internally, one or two replicas run HTTP behind a proxy. The test IdP is `https://id.example.test`, OIDC scopes include `openid`, and the public callback must be `https://portal.example.test/app/login/oauth2/code/corporate`.

Complete the following:

1. Draw the topology and identify where TLS terminates; document the public path prefix, backend path, and trusted forwarding policy.
2. Configure `ClientRegistration.redirectUri` and consistent proxy/base-path settings. Write a `MockMvc` test parsing `Location` and asserting `redirect_uri` matches the exact public URL.
3. Port the test to WebFlux/WebTestClient if the application is Reactive; explain the difference between `MockHttpSession` and `WebSession`.
4. Initiate login through the real proxy using an HTTP client that does not auto-follow redirects, inspecting public `Location`, HTTPS certificates, and cookie attributes.
5. Use a real browser or automation to sign in through the test IdP; verify the cookie is sent on the callback and the post-login session works. Do not disable `state` checks.
6. Set up one IdP configuration using a GET callback and another using `form_post` if supported; observe the impact of `SameSite=Lax` and the chosen cookie policy.
7. Run two replicas and route the callback to the other replica to catch local in-memory session storage.
8. Verify anonymous requests are redirected/blocked, logged-in users lacking authority are rejected, authorized users succeed, invalid-signature JWTs are rejected, and cross-tenant access is blocked.
9. Send requests with a spoofed `X-Forwarded-Host` from outside **through the test proxy**, confirming the proxy prevents it from altering the public redirect host; test an external `next` parameter to verify open-redirect protection.
10. Test HTTP→HTTPS upgrades, absence of redirect loops, logout, cookie/session expiry, and saved-URL re-entry.
11. Compile a results table containing public URL, decoded redirect URI, TLS status, cookie flags, callback method, session persistence, HTTP status, and failure points. Never record real cookie values or authorization codes.

**Completion criteria:** Independent proof exists for **exact public origin via trusted proxy**, **real HTTPS and browser cookies**, **session/state across callbacks**, **login/token verification**, and **post-login request authorization**. Localhost tests with `@WithMockUser`, `oidcLogin()`, or `mockJwt()` are helpful at lower layers, but **insufficient** to declare the proxy–HTTPS–cookie–redirect flow production-ready.
