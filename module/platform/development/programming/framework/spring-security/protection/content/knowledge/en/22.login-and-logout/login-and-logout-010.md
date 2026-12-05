# Browser Support Boundaries and Secure Connection Requirements

## Lesson Objectives

Login and logout in a Spring Security application depend on more than `SecurityFilterChain`. Passwords, session cookies, CSRF tokens, and redirect pages pass through browsers, HTTPS, load balancers, and sometimes centralized identity systems. A flow working smoothly on a developer laptop can still fail in Safari when the browser restricts cookies, or loop endlessly when a reverse proxy misreports the protocol.

This lesson belongs to the **Login and Logout** chapter and focuses on two questions:

1. How should an application define **browser support boundaries** so it never promises behaviors that browsers or devices cannot guarantee?
2. Which **secure connection requirements** must be satisfied for Spring Security to handle login/logout sessions accurately and protect credentials?

After this lesson, you can define a browser support policy, configure the HTTPS baseline for Servlet apps, evaluate cookie/CSRF/SSO risks, and design compatibility tests. The primary examples use Spring Boot 3.x and Spring Security 6.x on **Servlet**. For WebFlux/Reactive, the same principles for TLS, cookies, CSRF, Origin, and sessions apply, though configuration uses `SecurityWebFilterChain` and `ServerHttpSecurity` rather than copying Servlet `HttpSecurity`.

## 1. Defining the Defense Boundary

Suppose an internal application serves `/login`, `/account`, and `/logout`. Users connect to `https://app.example.com`; TLS terminates at a reverse proxy before requests reach Spring Boot.

```mermaid
flowchart LR
    U[Browser] -->|HTTPS: TLS, cookie, form POST| P[Reverse proxy]
    P -->|Internal HTTP or HTTPS per infra| S[Spring Boot and Spring Security]
    S --> A[Authentication and session store]
    S --> D[Pages and APIs requiring login]
```

Defense layers collaborate while solving distinct problems:

| Layer | What does it protect? | What must **NOT** be inferred |
| --- | --- | --- |
| TLS/HTTPS | Encrypts request/response payloads in transit and authenticates the server via certificate | TLS does not decide which resources a user may view |
| HTTP redirect and HSTS | Steers browsers to HTTPS; HSTS lets policy-aware browsers auto-upgrade connections | HSTS cannot fix invalid certificates, nor protect the very first HTTP visit before the browser learns the policy |
| `Secure` cookie flag | Prevents sending the cookie over plain HTTP | The cookie still needs `HttpOnly`, `SameSite`, and a valid server session |
| `HttpOnly` cookie flag | Stops page JavaScript from reading the cookie directly | Does not stop XSS from sending requests under an active session |
| `SameSite` cookie flag | Reduces sending cookies on many cross-site requests | Does not replace CSRF tokens or authorization checks |
| CSRF protection | Blocks state-changing requests forced by other sites using existing browser sessions | Does not replace user authentication or protect against all XSS |
| Session invalidation | Terminates the server session upon logout | Does not automatically log out of SSO providers or wipe all cached data |

**Distinguishing "origin" and "site":** an origin consists of scheme, host, and port; "site" in cookie rules usually refers to scheme plus registrable domain. Two apps on different **origins** can still be **same-site**. Hence CORS, `SameSite` cookies, and CSRF are three separate mechanisms; configuring only one never secures cross-origin login flows.

## 2. Choosing a Verifiable Browser Support Policy

Spring Security processes HTTP requests server-side; it cannot force every browser to retain cookies or permit every frontend auth API. A support matrix should combine **browser versions**, **operating systems**, **login models**, and **privacy restrictions**.

| Environment group | Baseline expectation | Extra checks needed |
| --- | --- | --- |
| Modern Chrome and Edge on desktop/Android | HTTPS forms, session cookies, CSRF, redirects | Restricted cookies, extensions, incognito mode, embedded frames |
| Modern Firefox | Standard flows with same-site cookies | Enhanced Tracking Protection, cookie-blocking settings, cross-site redirects |
| Safari on macOS/iOS | Direct first-party HTTPS login and first-party cookies | Intelligent Tracking Prevention, post-SSO-redirect sessions, WebViews |
| In-app browsers / WebViews | Supported only when explicitly tested by the product | Isolated cookie stores, app switching, popups, handoffs to system browsers |
| Legacy browsers or outdated-TLS devices | Publish support level or explicit deprecation notice | TLS, cipher suites, SameSite, JS APIs, and security patches |
| Devices blocking cookies completely | HTTP session-based login usually cannot persist | Clear error messaging or an alternative securely designed auth flow |

Publish a **supported version matrix** aligned with product release cycles (e.g., current browsers plus N prior versions if QA genuinely tests them). Never promise "all browsers" or hard-freeze a single version forever: cookie restrictions, APIs, and security rules shift across browser updates.

Durable design principles:

- Basic login forms should use standard HTML `<form method="post">` without strictly requiring JavaScript unless special capabilities demand it. Features requiring JavaScript should state their support scope clearly.
- Feature-detect when needed, such as `window.isSecureContext` or `PublicKeyCredential` before offering WebAuthn/passkeys; never rely solely on User-Agent strings.
- For passkeys/WebAuthn, a **secure context** is required by the browser API (HTTPS and development exceptions like `localhost`). Support and UI depend on browser, OS, and authenticators; if passkeys are mandatory, define a concrete device support policy.
- Keep login flows same-origin whenever possible; avoid embedding login pages inside cross-site iframes where third-party cookies get blocked even with valid headers.
- When routing through an Identity Provider (OIDC/SAML), test redirect loops and cookies across every supported browser. GET redirects, form POST callbacks, and popups can trigger different cookie rules.

**Key point:** `SameSite=None; Secure` permits certain cross-site cookie scenarios per standard, yet cannot force browsers to ignore third-party cookie blocking or tracking prevention. When iframe-embedded login fails, the better fix is switching to first-party top-level navigation login rather than asking users to disable browser privacy protections.

## 3. HTTPS/TLS Requirements for Login and Logout

### 3.1 Passwords and Sessions Must Never Cross Public HTTP

Production apps must serve login pages and every session-bearing action over **HTTPS with a valid hostname-matching certificate**, trusted certificate chain, and modern TLS configuration. Standard infrastructure uses TLS 1.2/1.3; specific cipher policies, certificate renewals, and protocol tuning belong in reverse proxy/web server configuration.

It is not only `POST /login` that needs HTTPS. If the form itself loads over HTTP, an on-path attacker can alter HTML, JavaScript, or the form's `action` **before the browser submits the password**. Therefore, the login page, loaded assets, redirects, callbacks, and post-login pages must all use HTTPS.

Configure HTTP strictly to redirect to HTTPS; never execute sensitive operations over HTTP. Redirecting alone does not protect a form already fetched over HTTP on the initial visit. HSTS and domain preconfiguration reduce that window, working only once the browser knows the policy or the domain is preloaded.

```text
Good:
  GET  https://app.example.com/login
  POST https://app.example.com/login
  POST https://app.example.com/logout

Avoid:
  GET  http://app.example.com/login   -> serves password form over HTTP
  POST http://app.example.com/login   -> browser already transmitted sensitive data
  GET  https://app.example.com/logout -> mutates state via GET
```

Keep passwords, recovery codes, session IDs, and access tokens out of query strings; URLs leak via history, Referer, logs, telemetry, and screenshots. Using HTTPS never makes URLs a safe place for secrets.

### 3.2 Ensuring the App Knows the Real Protocol Behind a Reverse Proxy

In TLS-termination setups, browser → proxy runs HTTPS while proxy → Spring Boot uses internal HTTP. If the app sees `request.isSecure() == false`, it can generate bad redirects, drop `Secure`, or build `http://...` callbacks.

```properties
# application-prod.properties — illustrative for Spring Boot 3.x only.
# Use ONLY behind a trusted reverse proxy normalizing Forwarded/X-Forwarded-* headers.
server.forward-headers-strategy=framework

# Production HTTPS session cookie settings.
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
server.servlet.session.cookie.path=/
```

`server.forward-headers-strategy=framework` enables framework handling of forwarded headers. Depending on the platform, `native` may be used; test against the real proxy. **Trust `Forwarded` or `X-Forwarded-Proto` strictly from controlled proxies**, and strip client-injected headers at the edge. Trusting arbitrary headers from the internet lets attackers spoof scheme, host, or redirect URLs.

When TLS terminates at the proxy, also secure the proxy → app hop per your threat model (e.g., controlled private network or TLS/mTLS). `server.forward-headers-strategy` only updates request metadata parsing; it does not encrypt traffic behind the proxy.

Signs of proxy misconfiguration:

- Login loops endlessly between `http://` and `https://`.
- OAuth2/OIDC callbacks show the wrong scheme or port, causing the IdP to reject `redirect_uri`.
- `Secure` cookies fail to appear as expected, or sessions vanish after redirects.
- The server keeps emitting HTTPS redirects even when the browser is already on HTTPS.

### 3.3 HTTPS Enforcement and HSTS in Spring Security

Illustrative example requiring HTTPS in a Spring Security 6.x Servlet app. This assumes default Spring Security login and a reverse proxy accurately handling scheme forwarding:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class LoginHttpSecurityConfig {

    @Bean
    SecurityFilterChain loginFilterChain(HttpSecurity http) throws Exception {
        http
            .requiresChannel(channel -> channel
                .anyRequest().requiresSecure())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID"))
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    // Short max-age for testing before long-term rollout.
                    .maxAgeInSeconds(86400)
                    .includeSubDomains(false)));

        // Keep default CSRF protection; login/logout POSTs must send valid tokens.
        return http.build();
    }
}
```

`requiresSecure()` evaluates the request's perceived security state to trigger redirects. In production, also configure TLS and HTTP→HTTPS redirects directly at the reverse proxy/ingress, which sees public HTTP first. Never enforce HTTPS on an internal HTTP port without forwarded-header handling, or redirect loops will occur.

**HSTS** (`Strict-Transport-Security`) instructs browsers to prefer HTTPS on future visits. Spring Security emits HSTS on requests recognized as secure; headers sent over plain HTTP do not establish valid HSTS policies in browsers. Test real HTTPS behavior before raising `max-age`. Enable `includeSubDomains` only once **all related subdomains** reliably serve HTTPS. `preload` is a long-term operational commitment with strict eligibility criteria; never enable it just to "boost a security score."

Above, `deleteCookies("JSESSIONID")` assumes the session cookie has that exact name and default domain/path. If renaming cookies (e.g., `__Host-` prefix), switching session stores, or changing path/domain, align cookie deletion with the actual cookie.

## 4. Session Cookies: Compatibility and Security Must Both Be Right

### 4.1 Attributes to Verify

In form-login apps using `HttpSession`, the session cookie is commonly named `JSESSIONID`. Proper configuration means more than "the browser got a cookie"; verify every attribute in responses and browser behavior.

| Attribute | Common recommendation | Why it matters |
| --- | --- | --- |
| `Secure` | `true` in production HTTPS | Never transmits cookie over plain HTTP |
| `HttpOnly` | `true` for session cookies | Prevents JavaScript from reading the session ID directly |
| `SameSite` | Often starts with `Lax` when flows allow | Restricts cookies on many cross-site requests |
| `Path` | Scoped reasonably to the app; `/` if site-wide needed | Browsers send cookies only when paths match |
| `Domain` | Prefer omitting so cookie binds to exact host | Avoids needlessly sharing sessions across subdomains |
| `Max-Age/Expires` | Use session cookies unless intentional persistence is needed | Long-lived sessions require dedicated timeout/remember-me policies |
| Cookie name | Consider `__Host-` prefix where appropriate | Enforces `Secure`, `Path=/`, and no `Domain` per cookie spec |

`HttpOnly` does not stop browsers from automatically attaching cookies to requests. Malicious JavaScript can still issue requests under the user's session if XSS exists; therefore CSP, output encoding, and authorization remain mandatory. `SameSite` helps mitigate CSRF without replacing Spring Security's CSRF protection.

Example expected header over HTTPS:

```http
Set-Cookie: JSESSIONID=<opaque-session-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is illustrative; session IDs are secrets and must never be pasted into docs, logs, or test snapshots. `Set-Cookie` is a response header; browser JavaScript cannot read it directly like ordinary headers.

### 4.2 When Does `SameSite=Lax` Cause Friction?

Suppose a user clicks a link in an external email to `https://app.example.com/account`. Top-level GET navigations normally work with `SameSite=Lax`. However, an IdP login callback sending a **cross-site POST** to the app may omit `Lax` cookies under browser rules, causing lost state/session and login errors.

Pinpoint:

1. Which origins and sites does the browser traverse?
2. Does the IdP callback use GET redirect, POST form, or JavaScript?
3. Which cookie holds the session, and on which host/path was it issued?
4. Is the browser enforcing third-party cookie blocking, tracking protection, or private browsing rules?

Never switch every cookie to `SameSite=None` just to fix one case: `None` cookies require `Secure` and still face third-party blocking in browsers. For SSO, pick and test an appropriate flow with `state`/`nonce` and provider-aligned cookie handling. For cross-site iframe logins, redesign around top-level navigation whenever feasible.

### 4.3 Rotating the Session After Login

Spring Security protects against session fixation in standard session configs; on modern Servlet containers, it rotates the session ID upon successful authentication. When testing login, never assume pre-login and post-login session IDs stay identical, and never put session IDs into URLs to "maintain sessions."

Session timeouts, concurrency limits, remember-me, and multi-device logout are **distinct features**. Client-side cookie deletion never replaces server-side session/token invalidation. If using remember-me, verify both its cookie and persistent token in real logout tests.

## 5. CSRF and Safe Login/Logout Sequencing

### 5.1 Login Is a CSRF-Protected POST

In cookie/session form login, Spring Security enforces CSRF by default on state-changing HTTP methods, including `POST /login` and `POST /logout` under default logout config. Forms must include a server-generated CSRF token matching configuration; with Thymeleaf/Spring MVC, template integration injects the token automatically.

Illustrative server-rendered HTML:

```html
<form method="post" action="/login">
  <label for="username">Username</label>
  <input id="username" name="username" autocomplete="username" required>

  <label for="password">Password</label>
  <input id="password" type="password" name="password"
         autocomplete="current-password" required>

  <!-- Value is a real token bound to the current session/request by the server. -->
  <input type="hidden" name="_csrf" value="SERVER_RENDERED_CSRF_TOKEN">

  <button type="submit">Sign in</button>
</form>
```

`SERVER_RENDERED_CSRF_TOKEN` is only an explanatory placeholder; never hardcode tokens in source code. For SPAs or separate-origin frontends, design token/cookie exchange cleanly—such as a token endpoint or `CookieCsrfTokenRepository` paired with CORS and cookie policies. Never disable CSRF globally just because a form missed the token.

On the login endpoint, avoid overly detailed error messages revealing whether an account exists. Browser caches should not store pages containing sensitive data or session info; check redirect responses and post-login pages too.

### 5.2 Logout Must Mutate State via POST

A logout page typically uses a POST form:

```html
<form method="post" action="/logout">
  <input type="hidden" name="_csrf" value="SERVER_RENDERED_CSRF_TOKEN">
  <button type="submit">Sign out</button>
</form>
```

With CSRF enabled under standard configuration, Spring Security executes valid logout via POST carrying a valid CSRF token. `GET /logout` may render a confirmation page when defaults are active; never treat a single GET as proof the session ended. Never design `<a href="/logout">` where GET mutates state, because links can be clicked unintentionally, prefetched, or triggered cross-site.

A reliable logout flow must prove:

- Valid logout requests invalidate `HttpSession`/`SecurityContext` per policy and clean up session/remember-me cookies properly.
- Subsequent requests to protected resources require re-authentication or are rejected.
- Sensitive documents are inaccessible on new requests using the old session. The **Back** button may show a snapshot from browser bfcache/history; test refresh/revalidation and apply `Cache-Control` appropriately on sensitive content.
- With SSO, local app logout may not log out of the IdP. Clarify whether users expect "app logout," "all-session logout," or "provider logout."
- If WebSocket or SSE connections were opened before logout, enforce a policy to close/restrict active connections; invalidating the HTTP session alone does not guarantee realtime sockets stop immediately.

`Clear-Site-Data` can assist in clearing certain browser-stored data in supporting environments, though browser support varies and its impact scope can be broad. Never substitute it for server-side session/token revocation.

## 6. Browser Scenarios That Easily Break Flows

| Symptom | Common causes | How to inspect and fix |
| --- | --- | --- |
| Login succeeds, then immediately returns to `/login` | Wrong cookie `Secure`/`SameSite`/Domain/Path; proxy wrong scheme; unshared session store | Check `Set-Cookie`, browser cookie-blocked reasons, redirect chain, server sessions |
| Works in Chrome, fails to keep session inside Safari iframe | Third-party cookie / tracking prevention | Switch to first-party top-level login; test on Safari/iOS |
| SSO returns "invalid state" after callback | Session cookie dropped on cross-site callback or host/scheme changed | Compare callback method, origin, `SameSite`, cookie, and state |
| Browser warns "not secure" | HTTP URL, expired certificate, hostname mismatch, untrusted CA chain | Fix TLS/certificates at HTTPS termination; check mixed content |
| Infinite HTTP ↔ HTTPS redirect loop | Reverse proxy omits or app misreads scheme | Check trusted proxy forwarded headers, `requiresSecure`, and port mapping |
| Logout redirects yet session still works | Session/token not invalidated, duplicate cookie on different Path, SSO auto-login | Test new protected GET, inspect server session store, cookies, and IdP |
| Browser Back reveals info after logout | Old page restored from cache/bfcache | Check cache policy, revalidate on server; distinguish cached snapshot from real access |
| `POST /login` or `POST /logout` returns 403 | Missing/wrong CSRF token; token from different session; proxy cookie mismatch | Trace session cookie alongside hidden CSRF field/header |
| Passkeys work locally but fail on target device | Missing secure context or differing browser/OS/authenticator support | Verify HTTPS, `isSecureContext`, `PublicKeyCredential`, and device matrix |

In DevTools' **Network** tab, inspect status codes, redirect `Location`, response `Set-Cookie`, request `Cookie`, `Origin`/`Referer` (if present), HSTS, and CSRF. In **Application/Storage**, inspect cookie attributes and reasons browsers refused to store or send cookies. Never paste passwords, session IDs, CSRF tokens, or authorization headers into public tickets.

## 7. Testing at Three Layers: Server, Infrastructure, and Real Browsers

Spring MVC test suites like `MockMvc` are valuable for testing filter chains, CSRF, and redirects. However, they **cannot replace browsers** deciding whether to attach cookies cross-site or reject TLS certificates. Test in deployed environments with real HTTPS, proxies, domains, and browsers.

### 7.1 Testing Spring Security with MockMvc

The example below assumes section 3's `SecurityFilterChain` and `spring-security-test`. `secure(true)` simulates HTTPS at the Servlet layer so the HTTPS redirect filter does not intercept before CSRF checks run:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.hamcrest.Matchers.containsString;

@SpringBootTest
@AutoConfigureMockMvc
class LoginTransportSecurityTest {

    @Autowired MockMvc mvc;

    @Test
    void httpRequestRedirectsToHttps() throws Exception {
        mvc.perform(get("/account").secure(false))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void secureResponseIncludesHsts() throws Exception {
        mvc.perform(get("/login").secure(true))
            .andExpect(header().string(
                "Strict-Transport-Security", containsString("max-age=")));
    }

    @Test
    void logoutWithoutCsrfIsRejected() throws Exception {
        mvc.perform(post("/logout").secure(true).with(user("alice")))
            .andExpect(status().isForbidden());
    }

    @Test
    void logoutWithCsrfRedirects() throws Exception {
        mvc.perform(post("/logout").secure(true)
                .with(user("alice")).with(csrf()))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?logout"));
    }
}
```

Add assertions verifying redirects target the **exact HTTPS host/port** per deployment topology; asserting 3xx alone is insufficient. When apps use multiple `SecurityFilterChain` beans or non-default settings, adjust endpoints and test principals accordingly. MockMvc cannot prove whether browsers preserve sessions across redirects, cache HSTS, or block cookies under privacy rules.

### 7.2 Browser Testing with Playwright

Illustrative skeleton for an app with a login form and logout UI button. Substitute your real hostname, **test** account data, and selectors; run against valid HTTPS certificates without setting `ignoreHTTPSErrors` to mask TLS errors:

```typescript
import { test, expect } from '@playwright/test';

test('login/logout over HTTPS with secure session cookie', async ({ browser }) => {
  const context = await browser.newContext({
    ignoreHTTPSErrors: false
  });
  const page = await context.newPage();

  await page.goto('https://app.example.test/account');
  await expect(page).toHaveURL(/\/login/);
  expect(await page.evaluate(() => window.isSecureContext)).toBe(true);

  await page.locator('input[name="username"]').fill('alice');
  await page.locator('input[name="password"]').fill('test-only-password');
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/account/);

  const cookies = await context.cookies('https://app.example.test');
  const session = cookies.find(cookie => cookie.name === 'JSESSIONID');

  expect(session).toBeDefined();
  expect(session?.secure).toBe(true);
  expect(session?.httpOnly).toBe(true);
  expect(session?.sameSite).toBe('Lax');

  await page.getByRole('button', { name: 'Sign out' }).click();
  await page.goto('https://app.example.test/account');
  await expect(page).toHaveURL(/\/login/);

  await context.close();
});
```

Checking `SameSite=Lax` here reflects an **example policy**, not a requirement for every app to pick Lax. If using Spring Security's default login/logout UI, update selectors and the sign-out button accordingly. If SSO auto-reauthentication exists, evaluate post-logout behavior against the logout contract defined in section 5.

Browser suites need at least two controls: one valid HTTPS/first-party flow succeeding, and one blocked flow failing for a specific reason (such as cookie rejection or missing CSRF). Never conclude "secure" merely because a login failed; the test environment itself might be broken.

### 7.3 Integration Test Matrix to Execute

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Open `http://app.example.com/login` | Redirects to HTTPS at edge; never serves sensitive form over HTTP |
| T02 | Open HTTPS with valid certificate | Normal login without certificate warnings |
| T03 | Expired certificate or wrong hostname | Browser warns/blocks properly; system never tells users to bypass warnings |
| T04 | Valid HTTPS login | Session cookie carries `Secure`/`HttpOnly` and `SameSite` per policy |
| T05 | Visit HTTP after browser receives HSTS | Browser auto-upgrades to HTTPS within HSTS scope |
| T06 | `POST /login` missing/wrong CSRF | Rejected when CSRF is enabled; no authentication created |
| T07 | `POST /logout` missing/wrong CSRF | Logout does not succeed |
| T08 | Valid `POST /logout`, then access protected resource | Old session rejected; re-authentication required |
| T09 | Press Back after logout, then refresh | Sensitive content inaccessible on fresh requests |
| T10 | Repeat login/logout across supported Chrome/Edge, Firefox, Safari, and mobile | Consistent security and redirect behavior |
| T11 | Cookies blocked or private browsing mode | App displays clear error without faking logged-in state |
| T12 | Cross-site SSO callback | Cookies and `state` work as designed in target browsers |
| T13 | Reverse proxy transforms `X-Forwarded-Proto`, host, or port | No redirect loops; app uses valid scheme/host from trusted proxies |
| T14 | Active session tries `GET /logout` | Session is not invalidated by a plain GET |
| T15 | Login/logout with two open tabs | Post-logout state stays consistent when the second tab sends new requests |

For HSTS, use an isolated test domain: browsers remember HSTS across runs and block reverting to HTTP, "pinning" test environments. Never test broken HSTS policies or invalid certificates on a production domain.

## 8. Pre-Release Checklist

1. **TLS:** All login pages, callbacks, post-login APIs, and logouts run over HTTPS with valid, unexpired hostname-matching certificates and zero dangerous mixed content.
2. **Proxy:** App observes accurate scheme/host from trusted proxies; zero redirect loops; proxy → app hop secured per infrastructure policy.
3. **Cookies:** Verify `Secure`, `HttpOnly`, `SameSite`, Path/Domain, and timeouts; cookie names match deletion logic.
4. **CSRF:** Keep CSRF enabled for session-based auth; login/logout POSTs send valid tokens; never disable CSRF to mask browser bugs.
5. **Logout:** Target sessions/tokens are invalidated; post-logout requests are rejected; clearly separate app logout from IdP/remember-me logout.
6. **HSTS:** Observe header over HTTPS, plan `max-age` rollout, and enable `includeSubDomains`/preload only after auditing all infrastructure.
7. **Browsers:** Maintain a supported browser/device matrix and test cross-site cookies, Safari/iOS, and WebViews if supported.
8. **Monitoring:** Track TLS errors, login loops, CSRF 403s, and anomalous login/logout rates without logging passwords, tokens, or session IDs.

## Practice Exercise

An application is deployed at `https://app.example.com` behind an ingress. Users can log in on desktop Chrome, yet iOS Safari always bounces back to `/login` after returning from the IdP; meanwhile, some users hit an `http` ↔ `https` redirect loop.

Design an ordered investigation plan:

1. Diagram the full browser → ingress → app → IdP flow, noting scheme, host, callback HTTP method, and required cookies.
2. Inspect `Set-Cookie` and why Safari omitted the cookie; compare `SameSite` against the callback method rather than blindly switching every cookie to `None`.
3. Check whether the ingress normalizes `X-Forwarded-Proto`/`Forwarded` and whether Spring Boot trusts headers strictly from that proxy.
4. Add an integration test on supported Safari/iOS plus a test behind the real proxy infrastructure, observing both positive controls and exact rejection causes.

A strong answer separates **browser cookie rules**, **proxy config errors**, **CSRF/state errors**, and **session store issues** using evidence from each layer. Two symptoms can stem from two independent root causes.

## References

- [Spring Security Reference — Servlet authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/index.html): Servlet authentication and session mechanics.
- [Spring Security Reference — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): logout endpoints, handlers, and default behaviors.
- [Spring Security Reference — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens and protecting state-changing requests.
- [Spring Security Reference — Security HTTP response headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HSTS, caching, and other protective headers.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Secure`, `HttpOnly`, `SameSite`, Path, and Domain attributes.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): max-age, scope, and browser HSTS behavior.
- [MDN — Secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts): secure-context requirements for Web APIs.
