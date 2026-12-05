# Distinct Roles of CORS, CSRF, and Server-Side Authorization

## 1. One API has three independent security questions

Suppose a transaction application has:

- Official frontend: `https://app.example.com`.
- Spring Security API: `https://api.example.com`.
- Untrusted site: `https://evil.example.org`.
- Users Alice and Bob, each owning a separate account.

Alice logs into the API and the browser stores a session cookie. JavaScript on the official frontend needs to read balances, while an attacker-controlled page might attempt to alter data or read Alice's information.

Three questions arise:

1. **CORS — whom does the browser share responses with?** May JavaScript running at a given origin read cross-origin responses from the API?
2. **CSRF — was the action genuinely initiated by a legitimate user/program?** Can an unfamiliar page abuse credentials automatically sent by the browser to trigger `POST`/`PUT`/`DELETE`?
3. **Authorization — which resources may the user/client act on?** Does Alice have permission to view or modify Bob's account, even when the request comes from the official frontend?

These are three separate boundaries. A flawless CORS configuration does not replace a CSRF token. A valid CSRF token does not grant a user permission to modify someone else's data. Nor should a backend with proper authorization grant overly broad CORS credential permissions that let JavaScript on untrusted origins read session data.

In the **SPRING_SECURITY_HTTP_PROTECTION** module, these checks must coordinate with authentication, security headers, CSP, HSTS, HTTP firewall, and session protection across both **Servlet** and **Reactive/WebFlux**.

### Learning Outcomes

After this lesson, you will be able to:

- Clearly explain which aspects **CORS, CSRF, authentication, and authorization** protect, at the browser or server layer.
- Show why an unfamiliar page can still trigger requests to the API even when CORS denies response read permissions.
- Analyze the roles of `SameSite`, `HttpOnly`, `Secure`, `credentials: "include"`, and preflights in cookie-based scenarios.
- Spot **Broken Object Level Authorization (BOLA)/IDOR** vulnerabilities regardless of valid origin or CSRF token.
- Configure Spring Security Servlet/Reactive so preflights are handled properly while actual requests still pass CSRF and authorization.
- Write tests simulating three separate failure modes: CORS rejected, request blocked by CSRF, and user lacking resource permissions.

Addresses under `example.com` and `example.org` are example domains.

## 2. Quick comparison of the three defense layers

| Question | CORS | CSRF protection | Server-side authorization |
| --- | --- | --- | --- |
| What is controlled | Permission to expose **responses** to JavaScript at another origin; preflight permission for actual requests | Legitimacy of **state-changing operations** in CSRF-prone auth contexts | Access rights to **endpoints, actions, records/resources** |
| Where final enforcement happens | Server emits CORS headers; **browser enforces** read permissions | **Server validates** tokens or anti-CSRF measures | **Server checks** principal, role, scope, ownership, and policy |
| Typical signals used | `Origin`, method, request headers, allowlist | CSRF token, session/request, Origin/Referer when applicable, cookie policy | Authentication, resource identity, business permissions |
| If missing | Another origin may **fail to read responses**, yet some requests still reach server | Untrusted pages can trigger actions using auto-attached credentials | Authenticated users can read/modify resources not belonging to them |
| Replaces authentication? | No | No | No; authorization requires a properly authenticated principal |
| Blocks arbitrary `curl`/HTTP clients? | No; non-browser clients do not enforce SOP | Depends on server mechanism; not a general client auth control | Can reject requests if permissions are checked properly |
| Example error | Browser reports ACAO mismatch | Actual `POST` gets 403 for missing CSRF token | Alice calling `/accounts/bob` gets 403 |
| Test focus | Allowed/rejected origins; `OPTIONS` and actual responses | `POST`/`PUT`/`PATCH`/`DELETE` with/without valid tokens | User A/B, roles, ownership, tenant, and object IDs |

**Authentication** answers "who is sending the request," whereas **authorization** answers "what is that identity allowed to do." These two concepts must also stay distinct: succeeding at authentication does not mean a user has unrestricted rights.

### 2.1. Visualizing three gates

~~~mermaid
flowchart TD
    A["Web page or HTTP client sends request"] --> B["Browser: does it need CORS preflight?"]
    B --> C["Server: process preflight per CORS policy"]
    C --> D["Actual request arrives at API"]
    D --> E["Authentication: identify principal"]
    E --> F["CSRF protection: validate operation when required"]
    F --> G["Authorization: permissions on action and resource"]
    G --> H["Business handler can execute"]
    H --> I["Response returns to browser"]
    I --> J["Browser: check CORS before allowing JS to read"]
~~~

The diagram illustrates **logical responsibilities**, not a rigid execution order across all Spring Security filters. An actual request requiring no preflight still reaches the API; failing requests can be halted before handlers; different authentication and CSRF setups have specific ordering details. The core point: each layer answers its own question and must be tested independently.

## 3. CORS protects response reading, not the entire endpoint

Browsers enforce the **Same-Origin Policy (SOP)** on JavaScript. An origin is defined by `scheme + host + port`:

- `https://app.example.com` and `https://api.example.com`: cross-origin.
- `https://app.example.com` and `https://app.example.com:8443`: cross-origin.
- `https://app.example.com/one` and `https://app.example.com/two`: same-origin.

When JavaScript at `https://app.example.com` calls the API:

~~~javascript
const res = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
const profile = await res.json();
~~~

An API wanting the browser to expose the response under credentials mode `include` must return matching CORS permissions:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"username":"alice"}
~~~

`Access-Control-Allow-Origin` grants read access to an **explicit frontend origin**. `Access-Control-Allow-Credentials: true` is an additional requirement when requests use credentials mode `include`. `Vary: Origin` matters for HTTP caches when ACAO is chosen dynamically by `Origin`.

### 3.1. CORS does not say a user is authorized to view data

If Alice's request asks for Bob's account, the server must reject it due to **authorization**, even though `Origin: https://app.example.com` is valid.

~~~http
GET /api/accounts/2002 HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: SESSION=<alice-session>
~~~

The response can be:

~~~http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"error":"forbidden"}
~~~

This is the **right** behavior: the browser lets the trusted frontend read status 403, while the server never hands Bob's account data to Alice.

### 3.2. CORS rejection does not mean the request never reached the server

JavaScript from an unfamiliar origin can send an ordinary `GET`. The API processes the request and returns 200/401/403; only afterward does the browser decide **not to expose the response** to JavaScript if CORS permissions are missing.

Example response without ACAO for `https://evil.example.org`:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"value":"..."}
~~~

JavaScript at the unfamiliar origin cannot read that content under SOP/CORS. Yet you cannot conclude the server blocked the request prior to processing.

**Rule:** never rely on CORS to prevent a state-changing operation from executing. Lack of ACAO does not mean lack of business side effects.

### 3.3. Wildcard with credentials

The following combination is invalid for JavaScript to read responses under credentials mode `include`:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Browsers require an explicit origin. However, merely replacing `*` with **reflecting any incoming `Origin`** is also unsafe:

~~~java
// Anti-pattern: DO NOT use for an API with session data.
response.setHeader(
    "Access-Control-Allow-Origin",
    request.getHeader("Origin")
);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

If an attacker's origin is granted permission to read responses with user cookies, CORS becomes a data exfiltration path. Always use an allowlist of genuinely trusted frontends.

### 3.4. Origin is not proof of authentication

Normal browser scripts cannot arbitrarily spoof another page's origin, yet `curl` or a non-browser HTTP client can freely send:

~~~bash
curl -i "https://api.example.com/api/me" \
  -H "Origin: https://app.example.com"
~~~

The server must never treat this header as proof that the caller is Alice, or that the request originated from a securely operated frontend. **CORS is not a server-side authentication or authorization mechanism.**

## 4. CSRF: when the browser automatically attaches credentials to the server

**Cross-Site Request Forgery (CSRF)** is the risk that an untrusted website causes a victim's browser to send a state-changing request to a service where the victim is logged in.

A crucial trait: the browser can automatically attach **session cookies** on eligible requests without the sending page knowing the cookie value. Attackers exploit that mechanism so the server treats the request as belonging to the victim's session.

### 4.1. Example: a form can submit without CORS

Suppose the user is logged into the API and the browser is permitted to send the cookie in this context. An unfamiliar page embeds:

~~~html
<form method="POST"
      action="https://api.example.com/api/profile/email">
  <input type="hidden" name="email" value="attacker@example.org">
  <button type="submit">Continue</button>
</form>
~~~

The browser can submit the cross-origin form `POST` without the server granting CORS read permission to JavaScript:

~~~http
POST /api/profile/email HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded
Cookie: SESSION=<victim-session-if-allowed>

email=attacker%40example.org
~~~

The **"if allowed"** condition is crucial. `SameSite=Lax` or `Strict`, `Secure`, Domain/Path, and third-party cookie policies may block or restrict attaching cookies depending on context. Still, **CORS itself does not block form submissions**. If the backend accepts the action relying solely on the session cookie without CSRF protection, the change can occur even though the unfamiliar site cannot read the response.

In practice, the browser performs a navigation for the form submission, and the response is a page navigation rather than a body exposed to JavaScript via Fetch.

### 4.2. SameSite helps, yet does not replace CSRF checks

A cookie may be issued as:

~~~http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `HttpOnly` prevents JavaScript from reading the cookie directly via `document.cookie`.
- `Secure` restricts sending the cookie to secure connections per browser rules.
- `SameSite=Lax` reduces unwanted cross-site cookie transmissions.
- `SameSite=Strict` is stricter; `SameSite=None; Secure` permits more cross-site contexts while remaining subject to browser cookie policies.

**Cross-origin does not equal cross-site.** `https://app.example.com` and `https://api.example.com` are two different origins yet usually same-site; differing ports do not create a cross-site boundary either. Specifically, an attacker-controlled page at `https://evil-subdomain.example.com` may still be **same-site** with the API, even though it is an untrusted origin.

Therefore, `SameSite=Lax` cookies are not an absolute shield against compromised subdomains, user-controlled hosting, or XSS. Never treat enabling `SameSite` as a reason to strip all CSRF protection from a session-authenticated application.

### 4.3. What does a CSRF token solve?

In the common **synchronizer CSRF token** pattern, the server generates an unpredictable token bound to the appropriate session or protected state. Legitimate clients obtain the token via a permitted channel and submit it on state-changing requests.

Example actual PUT:

~~~http
PUT /api/profile HTTP/1.1
Host: api.example.com
Cookie: SESSION=<session-id>
Content-Type: application/json
X-CSRF-TOKEN: <valid-token>

{"displayName":"Lan"}
~~~

The backend validates the token **alongside** the valid session/context per the configured mechanism. Untrusted sites should have no way to read the token from the API under SOP/CORS. If the token is missing or invalid, the actual request is rejected.

Other anti-CSRF strategies can rely on properly bound double-submit cookies or supplementary Origin/Referer/Fetch Metadata validation. Understand and implement the chosen model properly rather than checking only for the existence of a header named `X-CSRF-TOKEN`.

### 4.4. Why is preflight not a CSRF token?

The browser may send:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

The preflight **carries only the header name** `x-csrf-token`, not the actual token value. Browsers normally do not attach the actual request's credentials to preflights. Even if `OPTIONS` is accepted, the actual `PUT` must still carry a valid CSRF token when the backend requires it.

Certain HTML form requests or `POST` calls with safelisted content types do not even trigger a preflight. Thus the claim "every dangerous request is checked by preflight" is false.

## 5. Authorization: identity and ownership do not depend on the browser

**Authentication** verifies the principal—for example, that Alice is logged in. **Authorization** decides which data Alice is allowed to view or edit. CORS and CSRF do not enforce this check on their own.

A common flaw is Broken Object Level Authorization (BOLA), also frequently called IDOR: an endpoint fetches an object by ID without verifying that the current user has rights to that object.

### 5.1. Business code lacking permission checks

This is an **anti-pattern**:

~~~java
@PutMapping("/api/accounts/{accountId}/name")
public void rename(
    @PathVariable long accountId,
    @RequestBody RenameRequest request
) {
    // WRONG: looks up by ID only without checking who owns the account.
    accountService.renameWithoutOwnershipCheck(
        accountId, request.newName()
    );
}
~~~

Even when the request originates from `https://app.example.com` with a valid session and valid CSRF token, Alice can change `accountId` to Bob's ID if the backend does not verify ownership. **No CORS or CSRF layer prevents BOLA automatically.**

### 5.2. Server-side permission checks bound to the principal

Safer design pattern:

~~~java
@PutMapping("/api/accounts/{accountId}/name")
public void rename(
    @PathVariable long accountId,
    @RequestBody RenameRequest request,
    Authentication authentication
) {
    // Must verify account against the authenticated principal.
    accountService.renameOwnedAccount(
        authentication.getName(), accountId, request.newName()
    );
}
~~~

And at the service layer, business logic must enforce an explicit permission check:

~~~java
// Business pseudocode; repository/entity names depend on project.
void renameOwnedAccount(
    String authenticatedUsername,
    long accountId,
    String newName
) {
    Account account = accountRepository.findById(accountId)
        .orElseThrow(() -> new NotFoundException());

    if (!account.ownerUsername()
            .equals(authenticatedUsername)) {
        throw new AccessDeniedException("Forbidden");
    }

    account.rename(newName);
    accountRepository.save(account);
}
~~~

This example demonstrates the **mandatory ownership check point**, not a full repository/entity implementation. Real applications also handle tenants, account state, functional permissions, transactions, race conditions, and auditing.

`@PreAuthorize` and method security can serve as an additional layer, yet role-level rules (such as `hasRole('USER')`) are usually **insufficient** to verify whether a specific account belongs to the calling user.

### 5.3. Authorization must never rely on Origin

An `Origin: https://admin.example.com` header does not prove the caller is an administrator. The admin frontend may have users lacking a given role, and non-browser clients can spoof `Origin`. Therefore:

- Admin CORS allowlists control which browser may read responses.
- Authentication identifies the user/client.
- Authorization checks that the user holds the right role/scope and ownership on the specific object.
- CSRF validates operations backed by auto-sent credentials when required by the application model.

## 6. Attack matrix: what will each of the three mechanisms do?

| Scenario | CORS | CSRF | Authorization |
| --- | --- | --- | --- |
| Unfamiliar page runs `fetch` to read `GET /api/me` | Blocks JavaScript from reading if origin is disallowed | Usually not an operation needing CSRF | Requires authenticated principal if endpoint is private |
| Unfamiliar page submits form POST changing email using cookies | Does not stop form submission merely because ACAO is absent | Must reject missing valid token/proof in CSRF-protected models | Must verify target account belongs to user |
| Official frontend POSTs email change, missing CSRF token | Origin is permitted | Rejects actual request | Even if user has permissions, CSRF must not be skipped |
| Official frontend sends PUT with CSRF token yet edits Bob's account | May allow reading response | Token may be valid | Rejects for lack of ownership |
| Unauthenticated user calls `GET /api/me` from valid origin | May allow JS to read error response | Usually irrelevant | Authentication must reject |
| Untrusted origin yet HTTP client sets valid `Origin` | CORS does not block arbitrary HTTP clients | Depends on server-side CSRF mechanism | Authentication/authorization still required |
| Same-site cross-origin page controlled by attacker | Must not grant CORS data read access | SameSite may not block cookies; CSRF still needed | Checks operation permissions |
| XSS running inside official frontend | Origin is valid so CORS may allow reading | XSS can use tokens with script privileges | Backend still needs authorization; CSP/XSS defense is a separate layer |
| `OPTIONS` preflight without cookies | Checks origin/method/headers | Must not demand actual request's CSRF token | Must not demand user session for preflight |
| Actual PUT gets 403 after valid OPTIONS | Preflight passed; actual response needs valid ACAO | Could be invalid token | Or user lacks permissions |
| API returns `Access-Control-Allow-Origin: *` with `credentials: "include"` | Browser refuses to expose response | Does not check CSRF | Does not check permissions |
| CDN mis-caches private response between Alice and Bob | CORS may still match Origin | Does not solve data caching | Authorization was bypassed by bad caching; proper cache control needed |

**A passing CORS test is never proof that CSRF/authorization pass.** Test each boundary separately.

## 7. Preflight and actual request are two independent steps

Frontend sends:

~~~javascript
const res = await fetch("https://api.example.com/api/accounts/1001", {
  method: "PUT",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ displayName: "Alice" })
});
~~~

The browser typically generates a preflight:

~~~http
OPTIONS /api/accounts/1001 HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Valid response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Then the browser sends the actual request with credentials if cookie policy permits:

~~~http
PUT /api/accounts/1001 HTTP/1.1
Origin: https://app.example.com
Cookie: SESSION=<alice-session>
Content-Type: application/json
X-CSRF-TOKEN: <valid-token>

{"displayName":"Alice"}
~~~

Logical sequence:

1. **CORS** replies to the preflight if origin, method, headers, and path match; this step usually **has no actual-request cookie/token**.
2. **Browser** then dispatches the actual `PUT`.
3. **Authentication** verifies Alice's session.
4. **CSRF** checks the actual `PUT`'s token when policy requires it.
5. **Authorization** verifies Alice has permission to modify account 1001.
6. **Business logic** updates or denies; actual response carries CORS headers if the trusted frontend needs to read status/body.

Server steps may run in varying filter orders or short-circuit on failure. The invariant requirement is **never using a passing preflight to skip checks on the actual request**.

### 7.1. Why does permitAll on OPTIONS not solve CORS by itself?

A rule:

~~~java
.requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
~~~

only tells authorization that `OPTIONS` is allowed through within that rule's scope. It **does not generate** `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, or `Access-Control-Allow-Headers`. If a preflight returns HTTP 200 without CORS headers, the browser still refuses to send the actual request.

The proper approach is **enabling CORS processing ahead of filters requiring authentication**, while still validating origin/method/header allowlists.

## 8. Designing with session cookies

### 8.1. CORS does not create cookies

Fetch defaults to `credentials: "same-origin"`. When a frontend at `https://app.example.com` calls an API at `https://api.example.com` and wants the browser to send session cookies:

~~~javascript
await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

This only allows the browser to **consider** sending cookies; cookies must still satisfy Domain/Path, `Secure`, `SameSite`, and privacy policies.

CORS responses for credentials mode `include` must use a specific origin and `Access-Control-Allow-Credentials: true` for JS to read them. `Set-Cookie` never becomes readable by JavaScript merely by adding `Access-Control-Expose-Headers`.

### 8.2. Issuing and receiving CSRF tokens for an SPA

One deployment model can work as follows:

1. User is authenticated via a session cookie.
2. Trusted frontend fetches the CSRF token from a protected endpoint or server-rendered HTML per the application's CSRF design.
3. Frontend sends that token in the request header of state-changing operations.
4. Backend validates the token against the session/context state.
5. CORS allows only trusted frontend origins to read the token-issuing response; attackers on other origins cannot read the token simply by knowing the URL.

Frontend example when the API provides a token endpoint by design:

~~~javascript
async function loadCsrfToken() {
  const res = await fetch("https://api.example.com/api/csrf", {
    credentials: "include"
  });

  if (!res.ok) {
    throw new Error("Failed to load CSRF token");
  }

  const body = await res.json();
  return body.token;
}

async function updateProfile(csrfToken, displayName) {
  const res = await fetch("https://api.example.com/api/profile", {
    method: "PUT",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": csrfToken
    },
    body: JSON.stringify({ displayName })
  });

  return res;
}
~~~

This is an **illustrative API convention**: the `/api/csrf` endpoint and JSON `token` field must be implemented explicitly; Spring does not auto-expose that endpoint out of the box. Store CSRF tokens in application memory or an appropriate mechanism, avoiding logging or exposing them to untrusted origins. On newer Spring Security versions using deferred CSRF tokens/BREACH protection, token generation and resolution for SPAs must match the chosen `CsrfTokenRequestHandler`/repository.

**Do not confuse this**: the `app.example.com` frontend generally cannot read an `api.example.com` host-only cookie via `document.cookie`. Never widen the session cookie's `Domain` just so scripts can read it; session cookies should use `HttpOnly` where appropriate. CSRF tokens can be delivered via a separate channel.

### 8.3. SameSite and subdomain boundaries

A subdomain `https://user-content.example.com` may host user-uploaded JavaScript. It is cross-origin from `https://api.example.com` yet still same-site under schemeful same-site rules. Thus `SameSite=Lax` may not prevent the browser from sending cookies to the API on matching same-site requests.

Defense in depth:

- Never allow user-controlled origins to read credentialed CORS responses.
- Maintain CSRF protection for session-based state-changing actions.
- Enforce resource authorization on the server.
- Configure host-only, `Secure`, `HttpOnly`, and `SameSite` cookie attributes properly.
- Prevent XSS and apply CSP matching the frontend model.

### 8.4. Do not rely on CSRF to protect sensitive GETs

CSRF targets **state changes**, not keeping all `GET` responses confidential. Private `GET` endpoints need authentication/authorization, no public caching, and CORS read access restricted to trusted origins.

At the same time, `GET` endpoints **must not mutate business state**. If a `GET` triggers money transfers or deletes data, the application breaks safe-method assumptions, making CSRF protection and browser behavior unpredictable.

## 9. When using bearer tokens instead of cookies

An SPA may send:

~~~javascript
await fetch("https://api.example.com/api/me", {
  method: "GET",
  credentials: "omit",
  headers: {
    "Authorization": "Bearer <access-token>"
  }
});
~~~

Here the `Authorization` header set explicitly by JavaScript typically triggers a **preflight**. CORS must allow the `Authorization` header name on cross-origin calls. The API must still validate the token and enforce scopes/roles/ownership.

Regarding CSRF:

- If authenticating **exclusively** via bearer tokens explicitly sent by JavaScript and the browser attaches no equivalent ambient credentials, traditional cookie-based CSRF risks diminish significantly or do not apply in the same way.
- However, if the application **also accepts session cookies, browser-managed HTTP authentication, or other auto-sent credentials**, CSRF must still be evaluated.
- XSS and token leakage can be primary risks in bearer-token models; never assume disabling CSRF addresses XSS.
- Valid tokens still require authorization by scope, role, and individual object.

Never configure `csrf.disable()` blindly on the slogan "REST APIs turn off CSRF." Base that decision on **actual authentication mechanisms** and which requests a browser can dispatch automatically on a user's behalf.

## 10. Spring Security Servlet configuration: keeping the three layers distinct

Spring MVC and Spring Security example with an explicit CORS allowlist, API authentication requirements, and CSRF **kept enabled**:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletProtectionConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example.com"
        ));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "DELETE"
        ));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "Authorization"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        CorsConfigurationSource corsConfigurationSource
    ) throws Exception {
        return http
            // CORS preflight is checked before auth requiring session/token.
            .cors(cors -> cors.configurationSource(corsConfigurationSource))
            // Keep CSRF protection for cookie/session model.
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .build();
    }
}
~~~

**Points to understand:**

1. `CorsConfigurationSource` tells the browser which frontends/methods/headers are permitted for response sharing.
2. `http.cors(...)` integrates CORS early enough so preflights are not blocked by auth solely for lacking cookies.
3. `csrf(Customizer.withDefaults())` keeps CSRF protection enabled rather than turning it off to let `POST` pass.
4. `authenticated()` protects private endpoints yet **does not replace per-object authorization**.
5. Real APIs must add login/session or resource-server setup and appropriate permission rules. The code above illustrates **configuration layers**, not a complete authenticated application.

### 10.1. Issuing tokens in Spring MVC: illustrative endpoint

With the default CSRF mechanism properly configured, you can expose an endpoint returning the token to a trusted frontend:

~~~java
import java.util.Map;

import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenController {

    @GetMapping("/api/csrf")
    Map<String, String> csrf(
        @RequestAttribute("_csrf") CsrfToken csrfToken
    ) {
        return Map.of(
            "headerName", csrfToken.getHeaderName(),
            "token", csrfToken.getToken()
        );
    }
}
~~~

This illustrates **one token distribution mechanism**. Test against your actual Spring Security version, repository, and request handler, especially when CSRF tokens are deferred or BREACH-randomized. The endpoint is protected by the `/api/**` security chain; cross-origin frontends can read the JSON only if CORS permits them. Never treat `GET /api/csrf` as necessary for every application type.

### 10.2. Object-level authorization in services

An `/api/accounts/{id}` endpoint must check `id` against the principal; you can use `@PreAuthorize` with method security enabled or implement explicit checks in the service.

~~~java
// Illustrative code for business interface and authorization context.
void updateAccount(
    Authentication principal,
    long targetAccountId,
    UpdateAccountRequest request
) {
    Account account = repository.findById(targetAccountId)
        .orElseThrow(NotFoundException::new);

    if (!authorizationService.canEdit(principal, account)) {
        throw new AccessDeniedException("Forbidden");
    }

    account.applyChanges(request);
    repository.save(account);
}
~~~

`Account`, `UpdateAccountRequest`, `NotFoundException`, and the repository are defined by your project. The core point is that **authorization must verify the target resource on the server**, never trusting a frontend-supplied `accountId` or role claim as truth.

### 10.3. Do not disable CSRF due to preflight errors

If `OPTIONS` receives 401/403:

- Check `http.cors(...)` and the active CORS source.
- Check `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
- Check whether a proxy/gateway or custom filter blocks before Spring Security.
- **Never** remove `csrf()` on actual `POST`/`PUT` calls just to fix a preflight.

Only if `OPTIONS` succeeds while the actual `PUT` returns 403 should you investigate CSRF tokens and authorization separately.

## 11. Spring Security Reactive / WebFlux configuration

With WebFlux, the equivalent configuration uses `ServerHttpSecurity` and the reactive CORS source:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveProtectionConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example.com"
        ));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "DELETE"
        ));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "Authorization"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);

        return http
            .cors(spec -> spec.configurationSource(source))
            .csrf(Customizer.withDefaults())
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/public/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

Here `UrlBasedCorsConfigurationSource` comes from `org.springframework.web.cors.reactive`, distinct from the similarly named Servlet class. Spring Security Reactive uses `SecurityWebFilterChain`; if choosing a standalone `CorsWebFilter`, ensure it runs early enough relative to authentication and does not duplicate `ServerHttpSecurity.cors(...)`.

CSRF in Reactive uses mechanisms/token repositories suitable for WebFlux; never copy Servlet's `HttpSessionCsrfTokenRepository` assuming it works with `WebSession`. This example keeps CSRF enabled, without detailing the full Reactive token-retrieval flow for your specific application version.

**Object-level authorization must still happen on the server**, such as a reactive service checking ownership using the principal and resource data before updating. Neither CORS nor CSRF checks tenant or object IDs on behalf of business code.

## 12. Testing: proving each layer works independently

Build tests for **both boundary classes**: browser CORS and actual-request security checks.

### 12.1. Mandatory test matrix

| Test | Origin | Auth | CSRF token | Object permission | Expectation |
| --- | --- | --- | --- | --- | --- |
| `OPTIONS` for JSON `PUT` | Trusted app | Does not send actual credentials | Does not send real token value | N/A at preflight | CORS preflight succeeds |
| `OPTIONS` from unfamiliar origin | Untrusted | No auth required | None | N/A | Rejected by CORS |
| Alice's actual `PUT`, no session | Trusted app | Missing | Missing | Not evaluated yet | Rejected by Security |
| Alice's actual `PUT`, valid session, missing CSRF | Trusted app | Present | Missing | Permitted | Rejected by CSRF |
| Alice's actual `PUT`, valid session + CSRF, edits Bob's account | Trusted app | Present | Valid | Not permitted | Rejected by authorization |
| Alice's actual `PUT`, valid tokens, edits Alice's account | Trusted app | Present | Valid | Permitted | Processed if business rules pass |
| Private actual `GET` from unfamiliar origin | Untrusted | May have cookie | N/A | May have permission | JS cannot read if CORS denies permission |
| HTTP client spoofing app Origin | Arbitrary | Missing or bad token | Endpoint-dependent | Lacks permission | Server must still reject |
| Actual 403 response to trusted app | Trusted app | Present | May be wrong | May lack permission | JS can read status 403 if CORS passes |

Never treat a 200 on preflight as proof that the actual request was authenticated. Nor treat every 403 as a CORS error: inspect the **method of the rejected request** along with status/body/logs.

### 12.2. MockMvc: preflight and CSRF are two separate tests

With Spring Boot, Spring Security, and the Servlet CORS configuration from section 10:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsCsrfSecurityBoundaryTest {

    @Autowired
    MockMvc mvc;

    @Test
    void preflightDoesNotRequireSessionOrCsrfToken() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "PUT")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", "https://app.example.com"));
    }

    @Test
    void preflightRejectsUntrustedOrigin() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://evil.example.org")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }

    @Test
    void actualPutNeedsCsrfEvenWhenAuthenticated() throws Exception {
        mvc.perform(put("/api/profile")
                .with(user("alice"))
                .header("Origin", "https://app.example.com")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

The third test sends an actual `PUT` with a mocked principal yet **no CSRF token**, expecting `403` when CSRF is enabled. That outcome depends on an appropriate context and Security filters; this example has **not been executed** against a specific project.

To test the success path, you can use `.with(csrf())` from `spring-security-test` with an existing business endpoint. Yet a valid CSRF token alone **is not enough** to prove the request will succeed; the handler must still evaluate ownership and business conditions.

### 12.3. Testing object-ID authorization

This is an **additional scenario pattern to implement** in applications with real repositories and accounts:

~~~java
// Business test pseudocode:
//
// Given: user alice owns account 1001; user bob owns 2002.
// When: alice sends PUT /api/accounts/2002/name
//       with valid session and valid CSRF token.
// Then: HTTP 403 or appropriate denial result;
//       account 2002 data remains unchanged.
//
// When target changes to 1001 and business conditions are valid,
// the request is processed. CORS Origin does not change ownership.
~~~

Depending on architecture, this test can live at the service layer, method security tests, or integration tests; verify that data **remains unchanged** rather than checking status codes alone.

### 12.4. WebTestClient: preflight and actual requests on Reactive

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.http.HttpHeaders.*;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsCsrfBoundaryTest {

    @Autowired
    WebTestClient client;

    @Test
    void preflightAllowedWithoutAuthentication() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://app.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "PUT")
            .header(ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-csrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                ACCESS_CONTROL_ALLOW_ORIGIN, "https://app.example.com");
    }

    @Test
    void actualPutWithoutCsrfIsForbidden() {
        client.mutateWith(mockUser("alice"))
            .put()
            .uri("/api/profile")
            .header(ORIGIN, "https://app.example.com")
            .bodyValue("{\"displayName\":\"Alice\"}")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

These tests are illustrative and must be adapted to your real WebFlux setup, `spring-security-test` dependency, endpoints, and principal creation. `WebTestClient`/`MockMvc` do not fully emulate browser SOP, `SameSite` cookies, or third-party-cookie restrictions; proving real response readability requires browser testing too.

## 13. Experimenting with curl and DevTools

### 13.1. Checking preflight separately

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Attach neither cookies nor bearer tokens to this command. This verifies preflights require no actual-request authentication credentials.

Another origin:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://evil.example.org" \
  -H "Access-Control-Request-Method: PUT"
~~~

CORS should reject untrusted origins. With Spring's default processor, invalid preflights usually return `403 Invalid CORS request`.

### 13.2. Checking actual requests and server security

~~~bash
curl -i -X PUT "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Content-Type: application/json" \
  --data '{"displayName":"Alice"}'
~~~

Without a login session/CSRF token, private endpoints must be rejected per security policy. If sending a test session, avoid leaking session IDs into shell history, logs, and public transcripts.

If the actual response is 401/403 yet lacks CORS headers for an allowed app, the browser may report a CORS error and fail to read the status. Those are **two separate issues**: security rejected the request, and CORS headers were not consistently applied to error responses.

### 13.3. DevTools helps categorize failures

1. Identify the **Origin** of the running page and the API URL.
2. Check whether an `OPTIONS` preflight appears; if so, inspect `Access-Control-Request-Method` and `Access-Control-Request-Headers`.
3. If `OPTIONS` gets 401/403, inspect the CORS source, filter ordering, gateway, and security chain before altering CSRF.
4. If `OPTIONS` succeeds, verify whether the actual `PUT`/`POST` appears.
5. If the actual call gets 401, inspect session/token and authentication.
6. If the actual call gets 403, inspect CSRF token, role/scope, ownership, and tenant.
7. If the actual call gets 200 yet JS sees a CORS error, inspect ACAO/ACAC and the final response through proxies.
8. Check blocked cookies in the Cookies tab when using `credentials: "include"`.
9. If suspicious requests come from a same-site subdomain, audit CSRF and CORS permissions on any origins capable of running untrusted JavaScript.

`curl` does not enforce browser CORS/SOP; it only shows HTTP responses. Never use `mode: "no-cors"` to "fix" the frontend: that mode creates opaque responses and stops JS from reading JSON as intended.

## 14. Common design misconceptions

| Misconception | Why is it wrong? | Right approach |
| --- | --- | --- |
| "With CORS off, the API is immune to CSRF" | Forms/navigations can still send requests; CORS mainly controls response reading | Maintain CSRF protection for applicable operations |
| "Preflight passed so PUT is definitely allowed" | Preflight checks Origin/method/headers only; not user ownership | Enforce auth, CSRF, and authorization on actual requests |
| "Valid CSRF token lets the user edit any record" | Tokens carry no resource ownership rights | Enforce object-level authorization in services |
| "Origin is the official app so the request is admin" | Origin is not a principal; non-browser clients can spoof Origin | Server-side authentication and role/scope/ownership checks |
| "Using `SameSite=Lax` eliminates all CSRF" | Same-site cross-origin pages can still send cookies; other browser edge cases exist | SameSite is defense-in-depth, not a CSRF replacement |
| "`HttpOnly` stops browsers from sending cookies in forged requests" | HttpOnly blocks JS reads, not automatic browser transmission | Use CSRF tokens, SameSite, and appropriate policies |
| "REST APIs can always disable CSRF" | Depends on whether browser-managed credentials exist | Audit every authentication path |
| "`allowedOrigins("*")` + credentials is convenient" | Invalid for `credentials: "include"` responses | Explicit origin allowlist |
| "Reflecting all Origins is safe because CSRF is on" | Lets unfamiliar pages read private GET data | Tight CORS allowlist plus separate auth |
| "OPTIONS 403 means turn off CSRF" | CORS processor or gateway may be rejecting preflight | Inspect actual method/headers/chain |
| "Hiding the delete button on the frontend is enough" | Clients can craft requests or tamper with IDs | Server enforces action permissions |
| "`GET /api/delete` is convenient" | GET must not trigger state-changing side effects | Use proper HTTP methods with CSRF/authorization |
| "Browser reports CORS means backend did nothing" | Actual request may have executed before browser blocked response reading | Check Network and server audit logs |
| "No extra protection needed if CSP exists" | CSP limits script/resource origins, not auth/CSRF/authorization | Defense in depth |

## 15. Combining with other HTTP protection layers

In Spring Security's architecture, CORS, CSRF, and authorization never operate in isolation.

| Additional layer | Goal |
| --- | --- |
| **TLS + HSTS** | Reduces insecure access risks; preserves `Secure` cookies and HTTPS transport |
| **Session fixation protection** | Limits the risk of attackers forcing a session ID before login |
| **Cookie attributes** | `HttpOnly`, `Secure`, `SameSite`, Domain/Path narrow how cookies are used |
| **CSP** | Restricts where scripts load/run and allowed connections via `connect-src`, reducing some XSS paths |
| **HTTP firewall and request validation** | Rejects malformed requests before routing/security layers when appropriate |
| **Object/tenant-level authorization** | Blocks BOLA/IDOR, enforcing real permissions over server data |
| **Cache-Control and CDN policy** | Prevents shared caches from leaking one user's data to another |
| **Logging/audit** | Distinguishes blocked preflights, CSRF failures, unauthorized requests, and successful actions |

**XSS is especially critical.** If an attacker runs JavaScript inside a frontend **trusted by CORS**, that script can leverage all APIs and CSRF tokens accessible to the frontend. CSP and XSS defenses are separate protections; CORS/CSRF do not replace them. Authorization must still limit impact at the user/role/resource level.

## 16. Scenario exercises and solutions

**Scenario 1 — Form requiring no CORS.** An unfamiliar page embeds a POST form targeting `https://api.example.com/api/profile/email`. The server has not enabled CORS for that page. Does this guarantee the email cannot be modified?

**Solution:** No. Browsers can submit cross-origin forms without CORS response-read permission. If cookies are attached and the backend lacks CSRF protection, the change can happen. The server must check CSRF and action permissions.

**Scenario 2 — Preflight succeeds, PUT gets 403.** `OPTIONS` from the app returns 200 with valid ACAO/ACAC/Allow-Methods/Allow-Headers. Alice's actual `PUT` gets 403. Should CORS be widened?

**Solution:** No. CORS already passed; inspect authentication, CSRF token, and authorization/ownership on the actual request.

**Scenario 3 — Valid CSRF token, wrong resource owner.** Alice sends a valid token yet changes the account ID from 1001 to Bob's 2002. The server checks CSRF and immediately updates. Which vulnerability layer is this?

**Solution:** **Broken Object Level Authorization/IDOR**. The backend failed to verify ownership of account 2002 against Alice's principal.

**Scenario 4 — Untrusted same-site subdomain.** A page at `https://usercontent.example.com` is customer-controlled. The API session cookie uses `SameSite=Lax`. Can CSRF be removed because all cross-origin pages are blocked by CORS?

**Solution:** No. HTTPS subdomains can be same-site; SameSite is not a boundary between trusted origins and user-controlled origins. CORS does not block all form requests. Keep CSRF enabled and never grant credentialed CORS permissions to untrusted subdomains.

**Scenario 5 — Bearer tokens.** The API accepts only bearer tokens explicitly placed in `Authorization` by an SPA; no browser-auto-attached authentication mechanism exists. Does it face the exact same CSRF risk as session cookies?

**Solution:** Not necessarily. Traditional CSRF risks can differ significantly; still check whether any browser-managed authentication paths exist, and thoroughly address XSS, token storage, CORS, and authorization.

**Scenario 6 — Spoofed Origin.** Curl sends `Origin: https://admin.example.com` with a delete-user request. Can this be allowed because the header says "admin"?

**Solution:** No. `Origin` does not authenticate identity and non-browser clients can forge it. The server must verify user/role/scope/operation permissions.

**Scenario 7 — CORS error masking 403.** The API rejects `PUT` due to CSRF, yet the frontend sees `TypeError: Failed to fetch`. Why?

**Solution:** The actual error response may lack appropriate ACAO/ACAC headers, or a gateway/filter altered headers. Check actual status via Network/logs and configure CORS on error responses as well.

**Scenario 8 — Hiding admin buttons.** The frontend hides the delete-user button for role USER, yet `DELETE /admin/users/{id}` checks no role on the server. CORS allows only the admin origin. Is that safe enough?

**Solution:** No. Clients can call endpoints directly or tamper with requests, and CORS does not protect against non-browser HTTP clients. The server must enforce admin permissions.

**Scenario 9 — OPTIONS 401.** Browser sends `OPTIONS` for JSON `PUT`; the API demands a session directly on `OPTIONS` and returns 401. Should a CSRF token be added to the preflight?

**Solution:** No. Browsers construct preflights separately and typically omit actual-request credentials/tokens. Integrate CORS early enough before authentication; the actual `PUT` still checks CSRF.

**Scenario 10 — Confidential GET.** Endpoint `GET /api/me` requires login, yet allows all Origins by echoing ACAO with `Access-Control-Allow-Credentials: true`. Does CSRF prevent unfamiliar pages from reading the data?

**Solution:** No. CSRF generally protects state-changing actions, not the confidentiality of `GET` responses. When the browser sends cookies and CORS grants permission to an unfamiliar origin, JavaScript on that site can read the data. Tighten the CORS allowlist.

---

**Remember:** **CORS governs browser sharing of cross-origin responses; CSRF protects operations vulnerable to unintended triggers via auto-sent credentials; authorization controls which resources a user may act on.** None of these three replaces another. In Spring Security, let preflights pass through CORS in the right order, keep CSRF aligned with your session/bearer model, and enforce permissions **server-side per object/tenant**. Combine cookie security, CSP, TLS/HSTS, HTTP firewall, and independent tests on both Servlet and WebFlux.
