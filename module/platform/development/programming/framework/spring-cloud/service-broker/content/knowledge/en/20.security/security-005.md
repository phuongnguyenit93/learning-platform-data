# Choosing the Right CSRF Policy for APIs and Browser Interfaces

A service broker provides an API for the platform to invoke provision, update, deprovision, and binding operations. Some systems also include a browser-based management UI for staff to inspect instances, check operations, or modify configurations. These two client types have different authentication models, so Cross-Site Request Forgery (CSRF) protection policies must be chosen according to how credentials are sent and whether a browser can attach them automatically.

CSRF occurs when an untrusted website causes a user's browser to send a request to an application where the user is already logged in. If the browser automatically sends session cookies or other authentication credentials, the server may mistake the attacker-initiated request for a legitimate user action. The attacker usually does not need to read the response; merely causing the server to perform a state-changing action is enough to cause damage.

In the `SPRING_CLOUD_SERVICE_BROKER` module, the Open Service Broker API (OSB API) is primarily called by the platform in a server-to-server model, whereas an admin UI may use browser session cookies. This lesson helps distinguish between the two threat models, preserve CSRF protection for browser flows, and limit CSRF exemptions strictly to API routes where the authentication conditions truly warrant it.

## Learning Objectives

After this lesson, you will be able to:

- Explain CSRF and the conditions that make a request exploitable.
- Distinguish server-to-server APIs from browser interfaces using session cookies.
- Assess CSRF risks when using cookies, HTTP Basic, and the Authorization header.
- Select separate CSRF policies for OSB endpoints and browser UIs in Spring Security.
- Use CSRF tokens for HTML forms or Single Page Applications (SPAs).
- Understand the roles and limitations of SameSite, CORS, Origin/Referer, and Fetch Metadata.
- Test valid requests, missing tokens, and invalid tokens.
- Avoid disabling CSRF across the entire application merely because it exposes an API.

## 1. What Is CSRF?

Suppose an administrator is logged into the broker UI at `https://broker.example.com`. The browser holds a `JSESSIONID` session cookie. Later, the administrator opens a malicious webpage in another tab. That page can attempt to send a request to the broker:

```html
<form action="https://broker.example.com/admin/instances/instance-123/deprovision"
      method="post">
  <input type="hidden" name="confirm" value="true">
</form>
<script>
  document.forms[0].submit();
</script>
```

If the browser automatically attaches the session cookie and the server does not verify that the request originated from a legitimate UI, the action may be executed with the administrator's privileges. The malicious page normally cannot read the response due to the Same-Origin Policy, but reading the response is not required to inflict CSRF damage.

### 1.1. Conditions for CSRF to Occur

A request typically carries CSRF risk when all of the following conditions hold simultaneously:

1. The user is authenticated with the application.
2. The browser automatically sends credentials with the request, typically session cookies or cached HTTP authentication.
3. An attacker can cause the browser to send a state-changing request.
4. The server lacks a sufficiently reliable mechanism to verify that the request originated from a legitimate page/application.

If a request only uses a bearer token explicitly attached by JavaScript to the `Authorization` header, and the token does not reside in a cookie or another auto-sent mechanism, another site normally cannot retrieve that token to forge a request. However, token storage, browser client behavior, and XSS risks must still be evaluated. A stateless application can still suffer from CSRF if it relies on cookies or credentials automatically sent by the browser.

### 1.2. How CSRF Differs from XSS and Authentication

| Concept | Core Issue | Example |
|---|---|---|
| CSRF | Attacker exploits credentials automatically sent by the browser to perform actions | An external page submits a request to delete a binding while the administrator is logged in. |
| XSS | Attacker executes script inside a trusted origin | Malicious script reads UI data and performs same-origin requests. |
| Authentication | Identifies who the client/user is | Verifies Basic credentials or a session. |
| Authorization | Determines what the client/user is allowed to do | Tenant A must not deprovision Tenant B's instance. |

CSRF tokens do not replace authentication, authorization, input validation, or XSS protection. If an attacker already executes JavaScript inside the admin UI's origin via XSS, the script can usually read or use CSRF tokens just like the legitimate application.

## 2. Distinguishing the OSB API from Browser UIs

A service broker may serve two groups of clients:

| Client | How It Calls | Typical Credentials | CSRF Policy |
|---|---|---|---|
| Platform such as Cloud Foundry or an orchestrator | Server-to-server HTTP requests to OSB endpoints | `Authorization` header, HTTP Basic, mTLS, or configured auth mechanism | Can bypass CSRF on the exact API routes if browser-ambient credentials are not used and the threat model permits. |
| Browser-based admin UI | Form submissions or JavaScript `fetch` | Session cookie or auth cookie | Keep CSRF protection for all state-changing requests. |
| Operational CLI/scripts calling APIs | Client explicitly sets the Authorization header | Token/API credentials in header | Usually does not need a CSRF token if not relying on browser auto-sent credentials; still requires authn/authz. |
| Webhooks from external systems | Server-to-server callbacks | Request signatures, mTLS, or header tokens | Verify signature/sender origin; browser CSRF tokens are generally inappropriate. |

The OSB API defines state-changing operations, for example:

- Provision: `PUT /v2/service_instances/{instance_id}`.
- Update: `PATCH /v2/service_instances/{instance_id}`.
- Deprovision: `DELETE /v2/service_instances/{instance_id}`.
- Bind: `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}`.
- Unbind: `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}`.

These are mutating operations. If they were invoked via browser session cookies, CSRF would have to be addressed. In a typical OSB deployment, the platform calls the broker using credentials configured in the platform via server-to-server requests. The broker may exempt those exact API endpoints from CSRF if the API does not rely on session cookies or credentials automatically attached by browsers.

### 2.1. HTTP Basic Must Also Be Evaluated by How Browsers Send Credentials

Do not conclude that simply using HTTP Basic makes CSRF impossible. When a user enters Basic credentials into a browser, the browser can cache and automatically send them to the same origin on subsequent requests. If a browser authenticated this way can reach state-changing endpoints, forged requests still belong in the threat model.

Therefore, exempting the OSB API from CSRF must rely on real client boundaries: endpoints dedicated to platform/service clients, not using browser session cookies, not accessed interactively by admins in browsers with auto-attached credentials, and protected by proper authentication, authorization, TLS, and network controls.

### 2.2. Do Not Apply One Blanket Policy to All Routes

Configuring "the API does not need CSRF" does not mean the entire application does not need CSRF. If the same application serves `/v2/**` for platforms and `/admin/**` for browsers, separate their scopes explicitly. A request to `/admin/instances/...` must never be exempted from CSRF tokens merely because the application also hosts API endpoints.

## 3. Policy for Server-to-Server APIs

CSRF protects against forged requests carrying credentials automatically attached by a browser. For OSB endpoints receiving requests exclusively from platform/service clients—authenticating via explicitly supplied header credentials or mTLS without cookies/sessions—the broker may disable CSRF for those specific API routes.

Conditions to verify before disabling CSRF:

- The API does not authenticate via browser session cookies.
- The API does not rely on login cookies or "remember me" cookies.
- Credentials are actively sent by server-to-server clients via the `Authorization` header or mTLS.
- The API is not used as a browser-based admin UI with cached credentials.
- State-changing HTTP methods remain protected by authentication and authorization.
- The API accepts only contract-defined content types and request formats; no hidden mutations occur over GET.
- TLS is enabled and credentials can be rotated/revoked.
- Network policies or gateways restrict which clients may connect when appropriate.

`SessionCreationPolicy.STATELESS` prevents the application from creating sessions for the API chain, but stateless configuration alone does not prove requests are immune to CSRF. If the application still reads cookies or browsers automatically send HTTP credentials, re-evaluate the model.

## 4. Policy for Browser Interfaces

Admin interfaces commonly use session cookies to maintain login state. Because browsers automatically send cookies to the same site, state-changing requests require CSRF tokens.

Examples of actions requiring protection:

- Creating or deleting a service instance.
- Changing a plan or parameters.
- Creating or revoking a binding.
- Modifying provider configurations or credential references.
- Changing tenant permissions, roles, or users.

Read-only requests should use safe methods such as `GET` and produce no side effects. Never use `GET` to deprovision, delete bindings, or update configurations. Spring Security skips CSRF by default for safe methods such as `GET`, `HEAD`, `TRACE`, and `OPTIONS`; the application must preserve these semantics and never turn read requests into state-changing operations.

### 4.1. Synchronizer Token Pattern

In a session-based UI, the server generates a CSRF token tied to the session. Legitimate pages/forms receive the token and send it back with state-changing requests. The server compares the received token against the expected token.

Basic flow:

1. The user loads an admin page and receives a session.
2. The server provides a CSRF token in the form or via a safe mechanism for the frontend.
3. When the user submits POST/PUT/PATCH/DELETE, the form/JavaScript attaches the token.
4. Spring Security validates the token before allowing the request to reach the controller.
5. If the token is missing or invalid, the request is rejected, typically with `403 Forbidden`.

The token must remain secret within the session scope and never appear in URLs, logs, or analytics. Never reuse a single static token across all users.

### 4.2. HTML Forms with Spring Security

With template engines such as Thymeleaf, CSRF tokens can be embedded into forms. When Spring Security and Thymeleaf are integrated properly, POST forms can automatically include a hidden `_csrf` input.

Illustrative HTML example:

```html
<form method="post" action="/admin/instances/instance-123/deprovision">
  <input type="hidden" name="_csrf" value="${_csrf.token}">
  <button type="submit">Deprovision instance</button>
</form>
```

Variable names and token rendering depend on the template engine and configuration. Do not copy `${_csrf.token}` literally into static HTML expecting the server to substitute it automatically; use the framework integration or have a controller provide the token properly.

### 4.3. SPAs Using Cookies and Request Headers

An SPA can use `CookieCsrfTokenRepository` so the server stores the token in an `XSRF-TOKEN` cookie, which JavaScript reads and sends back in the `X-XSRF-TOKEN` header on mutating requests. Because JavaScript needs to read the cookie, the token cookie usually must be configured with `HttpOnly=false`; the authentication session cookie should still remain `HttpOnly=true`.

Repository configuration example:

```java
CookieCsrfTokenRepository repository =
        CookieCsrfTokenRepository.withHttpOnlyFalse();

http.csrf(csrf -> csrf
        .csrfTokenRepository(repository));
```

This is only the repository configuration. With Spring Security 6, resolving tokens in SPAs may require a `CsrfTokenRequestHandler` compatible with the active version's XOR/BREACH protection mechanism. Follow the current Spring Security SPA guidance rather than replacing the handler with a simplified implementation without understanding its security impact.

## 5. Configuring Spring Security by Endpoint Group

A clean approach is creating separate filter chains for the OSB API and the browser UI. The example below assumes:

- The OSB API is mounted at `/v2/**`.
- The API uses HTTP Basic from the platform, without session cookies or login cookies.
- The browser UI and remaining routes use session/form login.
- Both chains use authentication/authorization infrastructure suited to the application.

```java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain osbApiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/v2/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserSecurity(HttpSecurity http) throws Exception {
        http
            // This chain is the fallback for remaining routes.
            // Default CSRF protection remains enabled.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

In the configuration above, the first chain matches only `/v2/**` and disables CSRF within that scope. The second chain acts as the fallback and retains default CSRF protection for the browser interface. If OSB endpoints are mounted under a context path or different prefix, the matcher must match the actual routes. Never use an overly broad matcher like `/**` on a chain that disables CSRF.

Imports and authentication provider configuration were omitted to focus on the CSRF boundary. Configure authorization by platform identity, tenant, and actual permissions. Never treat `authenticated()` as sufficient if the broker must isolate service instances by tenant.

### 5.1. Simpler Configuration Within a Single Filter Chain

If the application has only one filter chain, you can ignore CSRF for the exact API matcher while keeping CSRF enabled on other routes:

```java
http.csrf(csrf -> csrf
        .ignoringRequestMatchers("/v2/**"));
```

Use this approach only when `/v2/**` endpoints meet the server-to-server criteria described earlier. Verify matcher ordering and scope across the entire `SecurityFilterChain` configuration. An incorrect matcher could accidentally disable CSRF for the admin UI.

### 5.2. Why Not Disable CSRF Globally?

Do not configure:

```java
http.csrf(AbstractHttpConfigurer::disable);
```

for the entire application just because the broker has an API. That configuration also strips protection from forms and browser endpoints using session cookies. When an admin UI is added later, developers might not realize CSRF was disabled earlier.

## 6. SameSite Cookies: An Additional Defense Layer

The `SameSite` attribute instructs the browser when to send cookies on cross-site requests:

| Value | General Behavior | Notes |
|---|---|---|
| `Strict` | Restricts sending cookies on most cross-site navigations/requests. | Stronger protection, but may affect UX when users arrive via external links. |
| `Lax` | Allows cookies on some safe top-level navigations, typically GET; restricts many other cross-site requests. | Common default choice, but does not replace CSRF tokens. |
| `None` | Allows cookies in cross-site contexts. | Browsers require `Secure`; requires clear justification and CSRF tokens remain critical. |

SameSite is based on the concept of a site, which is not identical to an origin. Subdomains can share a site while having different origins. If an untrusted subdomain is compromised, relying solely on SameSite may not suffice.

Spring Boot can configure session cookies via `server.servlet.session.cookie.same-site` depending on version and environment. Example `Lax` configuration:

```yaml
server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax
```

Ensure `secure: true` when deploying over HTTPS and verify proxy/load balancer settings so the application detects the scheme properly. Never set `SameSite=None` solely to make cross-site requests work without evaluating authentication and CSRF flows.

## 7. CORS Does Not Replace CSRF Protection

Cross-Origin Resource Sharing (CORS) determines whether JavaScript from another origin is allowed to read responses or execute certain cross-origin requests. CORS is not a user authentication mechanism and does not guarantee all cross-site requests are blocked.

An HTML form can submit a simple request with a content type such as `application/x-www-form-urlencoded` without triggering a CORS preflight. The server can receive and process the request even though the attacking page cannot read the response. Therefore, configuring CORS alone does not prevent CSRF.

For browser UIs:

- Use CSRF tokens for mutating requests carrying cookie sessions.
- Allow only required origins in CORS.
- Never combine `Access-Control-Allow-Credentials: true` with the wildcard origin `*`.
- Allow only necessary methods/headers.
- Never blindly reflect the request's `Origin` header into the response.

For a server-to-server OSB API, opening CORS to arbitrary websites is usually unnecessary. If a browser-based admin client makes cross-origin API calls, design CORS, authentication, and CSRF around how credentials are sent; never apply broad CORS rules just to get the frontend working.

## 8. Origin, Referer, and Fetch Metadata

The server can inspect `Origin` or `Referer` on mutating requests to determine the initiating source. If the header is present and not in the trusted origin list, the broker can reject the request. Some legitimate requests may omit `Referer` due to privacy policies, so decide explicitly how to handle missing headers.

Fetch Metadata headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` provide additional context about how a browser initiated a request. For example, a request with `Sec-Fetch-Site: cross-site` to an admin endpoint can be rejected. This is defense-in-depth; non-browser clients might not send these headers, so never rely on them as the sole authentication mechanism for the OSB API.

An Origin checking policy should:

1. Define the exact list of origins for the admin interface.
2. Compare scheme, host, and port per origin rules, not simple substring checks.
3. Explicitly handle requests missing `Origin`/`Referer`.
4. Never trust the `Origin` header as proof of authentication; an attacker can forge headers from a non-browser HTTP client.
5. Combine with CSRF tokens and session authentication for browser UIs.

## 9. CSRF Across Service Broker Endpoints

Mutating OSB endpoints must be evaluated individually by client and authentication method:

| Endpoint | Side Effect | Typical Client | CSRF Decision |
|---|---|---|---|
| `PUT /v2/service_instances/{id}` | Provision instance | Platform server | Token can be skipped if using only actively sent server credentials without browser cookie auth. |
| `PATCH /v2/service_instances/{id}` | Update instance | Platform server | Same conditions as provision; must preserve authn/authz. |
| `DELETE /v2/service_instances/{id}` | Deprovision instance | Platform server | Same conditions; destructive endpoint requires strict authorization. |
| `PUT .../service_bindings/{binding_id}` | Create binding/credentials | Platform server | Same conditions; do not use cookie sessions on the API chain. |
| `DELETE .../service_bindings/{binding_id}` | Unbind | Platform server | Same conditions. |
| `/admin/**` mutations | Changes via UI | Browser session | Requires CSRF tokens and authorization. |

If an admin UI calls OSB endpoints directly using a session cookie, never apply the platform-server CSRF exemption. Use a separate admin API route protected by CSRF tokens or an thoroughly evaluated authentication design that does not rely on browser auto-sent credentials.

### 9.1. Do Not Allow Mutations Over GET

Some legacy systems use `GET /admin/delete?id=...` or `GET /action?deprovision=true`. This is a dangerous design because GET requests can be triggered by links, images, prefetching, or crawlers. Use appropriate POST/DELETE/PATCH methods and protect them with CSRF tokens when browsers send session cookies.

### 9.2. Method Override and Content Type

If the application supports `_method` to convert POST into PUT/PATCH/DELETE, ensure the CSRF filter validates tokens on the resolved request per the filter chain configuration. Never allow a form request without a token to slip past via method override to perform a mutation.

JSON APIs can reject unsupported form content types, though content-type checking is only a secondary layer. If browsers can still send credentials automatically and the server accepts any cross-site request format, proper CSRF protection is still required.

## 10. Authentication and Authorization Remain Mandatory

Exempting an API route from CSRF does not make that route public. The OSB API still requires:

- Authentication for authorized platforms or clients.
- Authorization by service, instance, tenant, and operation.
- TLS to protect credentials in transit.
- Secret rotation and least-privilege scopes for broker credentials.
- Rate limiting and auditing for sensitive operations.
- Data validation and idempotency for repeated requests.

For instance, a request with valid Basic credentials still must not be allowed to deprovision an instance belonging to another tenant. CSRF protects browser request origin; authorization protects action scope. The two layers solve two different problems.

## 11. Testing CSRF with Spring Security

Tests should verify both directions: browser UIs require tokens, while the server-to-server OSB API operates under its defined policy.

### 11.1. Browser Mutations Missing Tokens Must Be Rejected

Example with MockMvc:

```java
@Test
void adminMutationWithoutCsrfIsForbidden() throws Exception {
    mockMvc.perform(post("/admin/instances/instance-123/deprovision")
            .with(user("operator").roles("ADMIN")))
        .andExpect(status().isForbidden());
}
```

### 11.2. Browser Mutations With Valid Tokens Are Processed

```java
@Test
void adminMutationWithCsrfIsAccepted() throws Exception {
    mockMvc.perform(post("/admin/instances/instance-123/deprovision")
            .with(user("operator").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().is2xxSuccessful());
}
```

This test assumes the instance, permissions, and service mocks are configured for the operation to succeed. If authorization denies it, the status may differ; the goal is verifying that a request with a CSRF token passes the CSRF filter.

### 11.3. Invalid Tokens Must Be Rejected

```java
@Test
void adminMutationWithInvalidCsrfIsForbidden() throws Exception {
    mockMvc.perform(post("/admin/instances/instance-123/deprovision")
            .with(user("operator").roles("ADMIN"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

### 11.4. OSB API Does Not Require CSRF Under Server-to-Server Threat Model

If the API chain is configured without CSRF and uses Basic authentication, tests must verify that requests without a CSRF token still pass the CSRF filter yet still require authentication:

```java
@Test
void osbApiRequiresAuthenticationButNotBrowserCsrfToken() throws Exception {
    mockMvc.perform(put("/v2/service_instances/instance-123")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"service_id\":\"postgres\",\"plan_id\":\"standard\"}"))
        .andExpect(status().isUnauthorized());
}
```

The test above verifies that unauthenticated requests are rejected due to authentication. Add tests with valid Basic credentials to confirm requests proceed per contract. Do not stop at checking that the API returns 401; also verify that the API route is not accidentally subjected to CSRF by the browser chain.

### 11.5. Testing Matchers and Filter Chains

Include tests verifying that:

- `/v2/**` matches the API chain and creates no session if configured stateless.
- `/admin/**` matches the browser chain and requires CSRF tokens for mutations.
- Routes outside the API matcher are not accidentally exempted from CSRF.
- POST/PUT/PATCH/DELETE are protected; GET/HEAD produce no side effects.
- Form requests, JSON, method override, and CORS preflight are handled properly.
- Authentication and authorization are still enforced after the CSRF filter passes a request.

## 12. Error Handling and Operations

When a CSRF token is missing or invalid, Spring Security typically returns `403 Forbidden`. Do not automatically retry that request; the client needs to reload the page/token or fix frontend configuration. Retrying will not produce a valid token and will repeat the same failure.

Security logs should capture the route, method, authenticated user/client identity if present, correlation ID, and CSRF failure category. Never log the actual token or session cookie. Distinguish CSRF rejections from authentication failures and authorization denials so operations teams can diagnose issues accurately.

If the browser UI runs behind a reverse proxy, configure forwarded headers, HTTPS, and cookie flags accurately. If the scheme is detected incorrectly, `Secure` cookies, redirects, or origin validation may behave unexpectedly.

When modifying filter chains, verify all effective routes after context paths, servlet mappings, and API prefixes. Moving endpoints from `/v2/**` to a new prefix without updating matchers could unintentionally apply CSRF to the API or strip protection from browser routes.

## 13. Common Configuration Mistakes

- **Disabling CSRF for the entire application:** Leaves admin forms using session cookies unprotected.
- **Assuming stateless means immune to CSRF:** Stateless APIs can still rely on cookies or browser auto-sent credentials.
- **Assuming Basic Auth is always safe from CSRF:** Browsers can cache and automatically send HTTP Basic credentials.
- **Using CORS instead of CSRF tokens:** Cross-site forms can still submit requests even if attackers cannot read responses.
- **Relying solely on SameSite:** This is defense-in-depth and depends on site/browser context.
- **Overly broad matchers:** Unintentionally exempting admin routes from CSRF.
- **Using GET to mutate state:** Requests can be triggered by links or prefetching.
- **Not testing requests missing tokens:** Configuration might silently allow mutations through.
- **Letting the admin UI call an API using session cookies when that API is CSRF-exempt:** Client boundaries no longer match the original threat model.
- **Missing a fallback filter chain:** Routes not matching the API chain may lack expected security policies.
- **Logging CSRF tokens or cookies:** Creates another leak path for credentials.

## 14. CSRF Policy Selection Checklist

- [ ] List OSB API routes, browser UI routes, and webhook routes.
- [ ] Identify which credentials are sent automatically by browsers.
- [ ] Verify the OSB API does not use session cookies or login cookies.
- [ ] Evaluate HTTP Basic risk if endpoints might be accessed via browsers.
- [ ] Exempt only exact server-to-server API matchers from CSRF.
- [ ] Retain CSRF tokens for forms/SPAs using session cookies.
- [ ] Configure SameSite, Secure, and HttpOnly appropriately.
- [ ] Never treat CORS, Origin, or Fetch Metadata as the sole replacement for tokens.
- [ ] Ensure no mutations occur over GET.
- [ ] Keep authentication and authorization protecting every API mutation.
- [ ] Check method override and content types.
- [ ] Maintain tests for valid tokens, missing tokens, invalid tokens, and route matchers.
- [ ] Log rejections without recording tokens/cookies.
- [ ] Verify filter chains after context paths and reverse proxies.

## Conclusion

CSRF policies must be grounded in how clients authenticate and how browsers transmit credentials. A server-to-server OSB API can skip CSRF on its exact routes when it does not rely on cookies/sessions or browser auto-sent credentials, while still enforcing authentication and authorization. Browser admin interfaces using session cookies require CSRF tokens on every state-changing operation. Separating filter chains in Spring Security, combining tokens, SameSite, and CORS in their proper roles, and testing both valid and forged requests enables the broker to protect browser interfaces while keeping platform APIs operating properly.

## References

- [Spring Security Reference — Cross Site Request Forgery (CSRF)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html)
- [Spring Security Reference — CSRF and Single Page Applications](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html#csrf-integration-javascript)
- [OWASP Cheat Sheet — Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [MDN — Set-Cookie: SameSite](https://developer.mozilla.org/docs/Web/HTTP/Headers/Set-Cookie#samesitesamesite-value)
