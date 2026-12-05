# Server-Side Logout and Data Remaining on the Browser

## Lesson Objectives

Clicking **Sign out** does not mean every trace of the session has vanished. An application may successfully destroy the server session while the browser still displays data from the **DOM, page history, back-forward cache (BFCache), HTTP cache, localStorage, sessionStorage, IndexedDB, Cache Storage, or a service worker**. Conversely, deleting cookies on the browser without revoking the server session/token is also insufficient: a copied session ID or refresh token can remain valid.

This lesson belongs to the **Login and Logout** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. Its scope covers how Spring Security combines **logout, CSRF, CORS, sessions, security headers, CSP, HSTS, HTTP firewalls, and browser protections** across both **Servlet** and **Reactive/WebFlux**, while testing attack scenarios and troubleshooting deployment conflicts.

After this lesson, you can:

1. Distinguish **terminating authentication on the server**, **invalidating client credentials**, **cleaning up browser data**, and **logging out of an Identity Provider (IdP)**.
2. Explain **LogoutFilter, LogoutHandler, SecurityContextLogoutHandler, and LogoutSuccessHandler** in Spring Security Servlet and their equivalents **LogoutWebFilter, ServerLogoutHandler, and ServerLogoutSuccessHandler** in WebFlux.
3. Configure **CSRF-protected POST /logout**, session invalidation, SecurityContext clearing, cookie cleanup, and **303/204** responses matching HTML/SPA contracts.
4. Distinguish **session cookies, persistent remember-me cookies, access tokens, and refresh tokens**, and the consequences of removing only one credential type.
5. Verify **Domain/Path/Secure/SameSite/HttpOnly**, properly scoped cookie deletion, and the limits of JavaScript-based deletion.
6. Manage **HTTP caches, BFCache, browser history, service workers, Cache Storage, localStorage, sessionStorage, and IndexedDB**, recognizing un-revocable artifacts like downloads, screenshots, or off-device copies.
7. Evaluate **Clear-Site-Data** against browser policies, origin/site scope, and risks to apps/SSO sharing a domain.
8. Design **multi-tab logout synchronization**, SPA state cleanup, session timeouts, token revocation, SSO/back-channel logout, and offline/network-failure handling.
9. Write **MockMvc/WebTestClient/browser tests** proving old requests fail post-logout, client data is cleaned within controlled scopes, and caches never create false permissions.
10. Build checklists and runbooks for **"logged out yet data still visible,"** login/CSRF loops, undeleted cookies, and logout not propagating to other devices.

## 1. "Logout" Is a Set of Commitments, Not a Single Button

A working session spans at least **three state planes**:

~~~mermaid
flowchart LR
    B["Browser / client"] -->|"Cookie, token, request"| S["Spring Security + backend"]
    S --> SS["Session store / token registry"]
    B --> C["Cookie jar, tab DOM, storage, cache"]
    S --> I["IdP / SSO / upstream sessions"]
    B -->|"POST /logout + CSRF"| S
    S -->|"Clear context, invalidate, revoke"| SS
    S -->|"204 / 303, Set-Cookie, optional Clear-Site-Data"| B
    B -->|"Clear local state + notify tabs"| C
    S -.->|"Optional protocol logout"| I
~~~

**Three questions must be tested independently:**

1. **Does the server still accept the old credential?** For instance, any new request carrying the old session cookie or old token must be rejected per revocation policy.
2. **Does the browser still hold and render sensitive data?** Data may already have been rendered into the DOM or persisted to storage/cache prior to logout.
3. **Are other sessions affected?** Sessions on other devices, remember-me credentials, refresh tokens, or IdP login sessions may follow separate lifecycles.

If an application merely switches the UI from **Dashboard** to **Login** while the server still accepts the old session ID, that is **UI-only logout**. If the server destroys the session while an open tab keeps showing a cached profile, that is **server logout succeeded, browser display uncleaned**. Both issues require different fixes.

### 1.1. A Misleading Example: Clicking Back After Logout

~~~text
1. User logs in and views GET /app/account.
2. Browser renders name, email, and balance.
3. User sends POST /logout; backend invalidates HttpSession.
4. Browser navigates to /login?logout.
5. User presses Back.
6. Browser may display the rendered snapshot of /app/account.
~~~

Step 6 **does not prove the session is still active**. The browser may restore the DOM from **BFCache** without sending a new `GET /app/account`. Still, **data leakage on a shared device** remains a risk. Address UI lifecycle, cache policies, and server rejection of new requests together.

### 1.2. A More Dangerous Example: Cookie Deleted While Session Remains

~~~text
Browser deletes JSESSIONID.
Server session with the old ID still lives for 30 minutes.
Another party holding a copy of the old ID keeps making requests.
~~~

That is why **client-side cookie deletion never replaces server-side session invalidation**. For bearer access tokens, the same applies: deleting a token in the browser **does not invalidate an already-leaked copy** if the system only verifies signatures/exp without revocation checks.

### 1.3. Logout Scope Must Be Explicitly Defined

| Product goal | What may be needed | What must NOT be assumed |
| --- | --- | --- |
| **Log out current tab** | Clear UI state and credentials held in that tab. | Other tabs' sessions/tokens are automatically destroyed. |
| **Log out current browser** | Invalidate session, delete/expire cookies, coordinate tabs. | Other devices are logged out. |
| **Log out all devices** | Revoke all server sessions and refresh tokens per user/device policy. | All issued JWT access tokens instantly fail if verified purely offline. |
| **Log out of SSO/IdP** | Execute matching logout protocol and validate callbacks/redirects. | Local app logout alone terminates the IdP session. |
| **Clear browser data** | Clear origin/app storage/caches within browser-supported scope. | History, password managers, downloads, screenshots, or other devices are wiped. |

**Never show the exact same "You have signed out everywhere" message** when the system actually only invalidated one session on the current app.

## 2. Map of Artifacts Remaining After Logout

### 2.1. Each Storage Location Has Its Own Owner and Cleanup Path

| Storage location | Can contain | Controlled by | Vanishes automatically on server logout? |
| --- | --- | --- | --- |
| **Server HttpSession/WebSession** | SecurityContext, session ID mapping, workflow state. | Application/session store. | Only when invalidated/expired/revoked properly. |
| **Spring Session/Redis** | Multi-instance shared session. | Application + distributed store. | Does not vanish because the SPA changed route; needs explicit invalidation. |
| **Session cookie** | JSESSIONID or opaque ID. | Server emits Set-Cookie; browser stores. | Not necessarily; must expire cookie with matching scope. |
| **Remember-me persistent cookie** | Token to re-authenticate across browser restarts. | Server + token repository, browser. | No, unless logout cleans/revokes the remember-me token. |
| **Access token / refresh token** | Bearer credentials, token rotation state. | Auth server/issuer + client. | No, if only clearing an unrelated session's SecurityContext. |
| **DOM / JS memory** | Rendered profile, notifications, transaction tables. | Open tab. | Does not vanish when server invalidates session. |
| **sessionStorage** | Per-tab, per-origin state. | JavaScript in that tab. | Does not vanish on server logout. |
| **localStorage** | Preferences and sometimes app-written user details. | Origin JavaScript. | Does not vanish. |
| **IndexedDB** | Offline records, large per-origin data. | Origin JavaScript/service worker. | Does not vanish. |
| **Cache Storage** | Responses, assets, offline HTML/JSON. | Origin JS/service worker. | Does not vanish. |
| **HTTP cache** | Prior responses per browser/proxy caching rules. | Browser/proxy + cache headers. | Not necessarily; needs `no-store` policies. |
| **BFCache** | Document + JS runtime snapshot for Back/Forward. | Browser page lifecycle. | Server logout cannot be assumed to purge snapshots. |
| **Browser history** | Visited URLs and navigation history. | Browser/user. | Not cleared merely by logging out. |
| **Downloads/screenshots/clipboard** | Copies exported outside the app. | Device/user/external software. | **Cannot be reliably revoked by web logout.** |
| **IdP session** | Organization/provider SSO identity. | IdP. | No, unless a logout protocol terminates it. |

### 2.2. Separating Credentials from Displayed Information

- **Credentials** are bearer secrets/identifiers allowing the server to accept requests as the user, such as session IDs, remember-me tokens, and access/refresh tokens. They must be **revoked or rendered unacceptable**.
- **Rendered data** is previously authorized content residing in the DOM, caches, or screenshots. **Restrict caching and clean within controlled bounds**, while recognizing not every copy can be erased.
- **Identity state** is the frontend's "currently signed in" state, such as a Redux store or `isLoggedIn` flag in localStorage. Synchronize it with **actual server authentication state**, never using it to authorize actions.
- **Navigation state** covers post-logout routes, redirects/`returnTo`, and history entries. It is not authentication proof and can introduce redirect loops or open redirects if unchecked.

### 2.3. Threat Models: Personal Devices vs Shared Devices

On a personal device, UX priorities may focus on navigation, clearing tokens, syncing tabs, and hiding private views on Back. On a public kiosk or shared terminal, rules can be stricter: **never cache sensitive content offline**, use short session timeouts, require re-authentication before high-risk actions, and instruct users to close the browser session.

No HTTP header enables a website to **delete downloaded files, screenshots, or data copied outside the origin**. Never promise guarantees beyond what browsers can enforce.

## 3. Proper Logout Flow in Spring Security Servlet

Spring Security Servlet uses **LogoutFilter**, a chain of **LogoutHandlers**, and then a **LogoutSuccessHandler**. Standard logout should not be replaced by a hand-rolled controller calling `session.invalidate()` while skipping Spring Security's cleanup handlers.

### 3.1. Components

| Component | Role | Caution |
| --- | --- | --- |
| **LogoutFilter** | Matches logout requests and runs the logout chain. | URL/method matching must align with CSRF policy. |
| **SecurityContextLogoutHandler** | Clears authentication/context and optionally invalidates HttpSession. | Does not clear localStorage or Cache Storage. |
| **CsrfLogoutHandler** | Removes CSRF token from the repository per logout lifecycle. | Client must obtain a fresh token for the next session. |
| **RememberMeServices / logout handler** | Clears/revokes remember-me state per config. | Both persistent cookie and server token repository must be handled. |
| **CookieClearingLogoutHandler** | Sends cookie-expiration headers for configured names. | Domain/Path must match real cookies; may need tailored handling. |
| **LogoutSuccessHandler** | Returns 302/303 or 204 after cleanup. | Avoid open redirects from `returnTo`/Referer. |
| **SecurityContextRepository** | Saves/clears authentication context per config. | Does not revoke JWTs issued to other clients. |

### 3.2. Conceptual Sequence

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as CsrfFilter + LogoutFilter
    participant H as LogoutHandlers
    participant S as Session / token store
    participant U as LogoutSuccessHandler

    B->>F: POST /logout + CSRF + session cookie
    F->>F: Verify CSRF / logout matcher
    F->>H: Execute logout chain
    H->>S: Clear SecurityContext, invalidate session
    H->>S: Remove CSRF/remember-me/revocable credentials
    H->>B: Cookie expiration headers (if configured)
    F->>U: Logout success
    U-->>B: 303 /login?logout or 204
    B->>B: Clear app state/storage and sync tabs
~~~

Protecting **POST /logout with CSRF** matters in cookie/session apps because browsers attach cookies automatically, letting external sites trigger unintended logouts if an unsafe endpoint lacks protection. By default in Spring Security Servlet with CSRF enabled, logout requires POST in standard setups.

### 3.3. Why Never Use GET /logout for Mutations?

**GET must be safe per HTTP semantics.** If GET /logout invalidates the session, links, previews, prefetches, image tags, or cross-site navigations can trigger unintended logouts. To align with HTTP semantics and CSRF:

~~~html
<form method="post" action="/logout">
  <!-- App/template must inject a valid CSRF token here. -->
  <button type="submit">Sign out</button>
</form>
~~~

GET /logout may display a **confirmation page** in certain configurations, while the request executing logout must remain **POST with a token**. Never fix a POST 403 error by turning logout into a tokenless GET.

### 3.4. Session Invalidation Differs from Deleting Cookies

When the server invalidates HttpSession:

- The old session ID no longer maps to a **valid authenticated session** in the backing store under the implemented model.
- The browser may still retain the old cookie ID until expiration headers take effect or the browser expires it.
- Requests carrying the old ID must never authenticate as the user; the server may create a fresh anonymous session to serve login/CSRF.
- Spring Security may also clear SecurityContext from its repository per configuration; deleting cookies client-side does not guarantee that.
- If the app uses **JWTs/refresh tokens/remember-me/SSO**, run dedicated cleanup or revocation as required.

**Verify server-side logout with a follow-up request**, not merely by checking that a cookie vanished in DevTools.

## 4. Server-Side Logout: Terminating Credentials, Not Just Switching UI

### 4.1. Current-Session Logout Differs from All-Device Logout

An account may hold Session A in this browser, Session B on a phone, refresh token C in another client, and an SSO session at the IdP. Invalidating Session A **does not automatically terminate** Session B, refresh token C, or the IdP session.

If a product offers **"Sign out of all devices,"** the backend must revoke sessions/tokens per user/device or enforce credential-version/revocation registries. If access tokens are self-contained JWTs validated solely by signature and expiration without a denylist, introspection, or version check, **issued tokens stay accepted until expiration** even after the browser deletes its copy.

### 4.2. Minimum Guarantees

After a successful POST /logout, verify:

1. New requests carrying the **old session ID** are no longer authenticated.
2. The old SecurityContext is not reloaded from any repository.
3. Old-session CSRF state is handled properly.
4. Remember-me cookies/persistent tokens are revoked if present.
5. Refresh tokens or dedicated token registries follow the published logout scope.
6. The response exposes no privileged credentials or arbitrary redirects.
7. Invalidation propagates across all instances sharing a session store.
8. Requests already authenticated before logout follow an **in-flight request policy** rather than assuming concurrent work automatically aborted.

Testing only **`POST /logout → 204 → UI /login`** is insufficient. Also test:

~~~http
GET /api/me HTTP/1.1
Cookie: JSESSIONID=old-session-id
~~~

and expect no protected user data in response. If the backend issues a **new anonymous session** for login/CSRF, the presence of a fresh cookie does not mean logout failed.

### 4.3. SecurityContext and Custom Authentication Filters

SecurityContextLogoutHandler clears the context and invalidates the session, yet if the app still runs **remember-me cookies, API keys, bearer tokens, or custom auto-login filters**, post-logout requests might re-establish Authentication from unrevoked credentials.

**Identify every credential capable of authenticating a request.** Never treat clearing ThreadLocal SecurityContext or deleting one cookie as system-wide revocation.

### 4.4. LogoutHandler, LogoutSuccessHandler, and Partial Failures

**LogoutHandler** handles server state cleanup; **LogoutSuccessHandler** writes the HTTP response. Mandatory actions like invalidating the current session or revoking a refresh token need explicit failure handling if DB/Redis goes down. Multi-device fan-out can run asynchronously, provided you never report **global logout complete** without confirmation.

Design for idempotency: retrying POST logout after a timeout must not create new credentials, reset unexpected state, or revoke another user's sessions. Never log raw tokens or session IDs.

## 5. Spring Security Servlet: CSRF-Safe Logout

The snippets below target Spring Security Servlet/Spring MVC. **Pick one suitable configuration**; do not register multiple catch-all SecurityFilterChains expecting them to merge automatically.

### 5.1. HTML Form: POST /logout Returning to Login

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class FormLogoutSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/login", "/assets/**")
                            .permitAll()
                        .anyRequest().authenticated())
                .formLogin(form -> form
                        .loginPage("/login")
                        .permitAll())
                .csrf(Customizer.withDefaults())
                .logout(logout -> logout
                        .logoutUrl("/logout")
                        .logoutSuccessUrl("/login?logout")
                        .invalidateHttpSession(true)
                        .clearAuthentication(true)
                        .deleteCookies("JSESSIONID")
                        .permitAll())
                .build();
    }
}
~~~

- **invalidateHttpSession(true)**: destroys HttpSession per active logout strategy.
- **clearAuthentication(true)**: clears Authentication inside SecurityContext.
- **deleteCookies("JSESSIONID")**: instructs the browser to expire that cookie name. **Path/Domain must match the actual cookie**.
- **logoutSuccessUrl**: redirects the HTML form to a public page; does not clear localStorage.
- **permitAll**: adjusts authorization rules; **never skips CSRF on POST /logout**.

If using Spring Session or a custom cookie name (e.g., `__Host-APPSESSION`), do not blindly copy `"JSESSIONID"`. If using remember-me, verify Spring Security cleans both the token repository and cookie.

### 5.2. HTML Form with CSRF Field

~~~html
<form method="post" action="/logout">
  <input type="hidden" name="_csrf" value="TOKEN_FROM_SERVER">
  <button type="submit">Sign out</button>
</form>
~~~

**TOKEN_FROM_SERVER** is strictly a placeholder. Templates must supply a real CSRF token; with Thymeleaf/Spring MVC integration, `RequestDataValueProcessor` auto-inserts the hidden field for POST forms using `th:action`. Inspect rendered HTML rather than hardcoding tokens.

GET /logout may serve a **confirmation page** when configured that way; never convert GET into a mutating logout to dodge CSRF. Unsafe GET logouts can be triggered by prefetches, links, images, or third-party sites.

### 5.3. SPA: LogoutSuccessHandler Returning 204

For SPAs using fetch, returning **204 No Content** is usually cleaner than 302 because fetch redirects do not navigate the SPA router.

~~~java
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SpaLogoutSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/login", "/csrf", "/assets/**")
                            .permitAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .logout(logout -> logout
                        .logoutUrl("/logout")
                        .invalidateHttpSession(true)
                        .clearAuthentication(true)
                        .deleteCookies("JSESSIONID")
                        .logoutSuccessHandler(
                                (request, response, authentication) -> {
                                    response.setStatus(
                                            HttpServletResponse.SC_NO_CONTENT);
                                    response.setHeader(
                                            "Cache-Control", "no-store");
                                })
                        .permitAll())
                .build();
    }
}
~~~

This sample illustrates session-based logout responses only. Any out-of-session access/refresh tokens must be revoked separately. Cross-origin SPAs also need CORS allowlists/credentials/OPTIONS rules and matching SameSite/Secure cookies. Never read unvalidated `returnTo` parameters in logout success handlers, or you risk **post-logout open redirects**.

### 5.4. Revoking App Credentials via a Custom LogoutHandler

~~~java
import org.springframework.security.web.authentication.logout.LogoutHandler;

// tokenService is an application service, not a Spring Security API.
LogoutHandler revokeCurrentDevice = (request, response, authentication) -> {
    if (authentication != null) {
        tokenService.revokeCurrentDeviceCredentials(
                authentication, request);
    }
};

// Inside HttpSecurity.logout:
.logout(logout -> logout
        .addLogoutHandler(revokeCurrentDevice)
        .invalidateHttpSession(true)
        .clearAuthentication(true))
~~~

This shows the **integration hook**, not `tokenService` itself. The service must identify the current credential/device from trusted sources, ensure idempotency, handle store unavailability, and never log tokens. Never accept an arbitrary client-supplied device ID to revoke another user's tokens.

### 5.5. Post-Logout Status and Responses

| Client / scenario | Appropriate response | Notes |
| --- | --- | --- |
| Browser form POST | 302/303 to /login?logout. | Destination must be safe and controlled. |
| SPA fetch POST | 204 or short JSON. | Frontend clears UI/router state itself. |
| Invalid credentials/CSRF | 403/401 per contract. | Never disable CSRF. |
| Session already expired | Idempotent/no-op or defined response. | Never recreate an authenticated session. |
| Store/IdP revocation failed | Scoped error contract. | Never claim global revocation succeeded when incomplete. |

When a client hits a network timeout after POST logout, the server may already have invalidated the session **even though the client never received 204**. Handle state conservatively: hide local sensitive UI, mark global logout confirmation as uncertain, and avoid sending further sensitive actions.

### 5.6. Cookies May Still Appear After the Response

Cookies can remain due to mismatched Path/Domain, Spring Session using a different name, blocked Set-Cookie responses, concurrent in-flight responses issuing cookies, active remember-me cookies, or GET /login starting a new anonymous session.

**Test actual server permissions with a protected GET after logout**, paired with DevTools cookie inspection. Cookie deletion does not revoke copied sessions or valid bearer tokens.

### 5.7. CSRF Token Lifecycle After Logout

~~~text
POST /logout + current token
  → session/auth state invalidated, CSRF token cleared per policy
  → frontend discards old token

GET /login or GET /csrf
  → issues token for new anonymous session

POST /login + new token
  → authentication allowed to proceed
~~~

If re-login after logout returns 403, inspect the CSRF repository and session cookie before blaming credentials. Never persist old tokens indefinitely in localStorage to skip refreshing.

## 6. Spring Security Reactive/WebFlux: SecurityContext and WebSession

WebFlux uses **LogoutWebFilter, ServerLogoutHandler, and ServerLogoutSuccessHandler** instead of Servlet's LogoutFilter/LogoutHandler. WebSession is not HttpSession; session cleanup runs asynchronously inside the reactive pipeline.

### 6.1. Conceptual Flow

~~~text
POST /logout + CSRF token + WebSession cookie
  → CsrfWebFilter
  → LogoutWebFilter per matcher
  → ServerLogoutHandler clears SecurityContext
  → WebSession invalidated per policy
  → ServerLogoutSuccessHandler returns 204/redirect
  → Client clears origin/app data and syncs tabs
~~~

Never assume WebFlux automatically revokes **bearer JWTs, refresh tokens, or custom auth state** just because a logout handler clears SecurityContext. Inspect the exact handlers and repositories wired.

### 6.2. WebFlux SecurityWebFilterChain with Explicit Cleanup

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
        .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.logout
        .SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout
        .ServerLogoutHandler;
import org.springframework.web.server.WebSession;

@Configuration
@EnableWebFluxSecurity
class ReactiveLogoutSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {

        SecurityContextServerLogoutHandler clearContext =
                new SecurityContextServerLogoutHandler();

        ServerLogoutHandler clearContextAndSession =
                (webFilterExchange, authentication) ->
                        clearContext.logout(
                                webFilterExchange, authentication)
                        .then(webFilterExchange.getExchange()
                                .getSession()
                                .flatMap(WebSession::invalidate));

        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/login", "/csrf").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .logout(logout -> logout
                        .logoutHandler(clearContextAndSession)
                        .logoutSuccessHandler(
                                (webFilterExchange, authentication) -> {
                                    var response = webFilterExchange
                                            .getExchange().getResponse();
                                    response.setStatusCode(
                                            HttpStatus.NO_CONTENT);
                                    response.getHeaders()
                                            .setCacheControl("no-store");
                                    return response.setComplete();
                                }))
                .build();
    }
}
~~~

This snippet demonstrates **explicit SecurityContext cleanup and WebSession invalidation** for session-based form login. Do not blindly replace all default handlers without checking what else is needed: if the app relies on CSRF logout cleanup, remember-me/token revocation, or multiple ServerLogoutHandlers, **compose all required handlers** per your Spring Security version.

**Key points**:

- **WebSession::invalidate** is nonblocking; never call `block()`/`subscribe()` inside handlers.
- **`getSession()`** in WebFlux has distinct session semantics; test anonymous/no-session cases.
- Verify the logout matcher/method and CsrfWebFilter in the real security chain.
- With multiple SecurityWebFilterChains, ensure `/logout` hits the right chain.
- 204 suits SPAs; HTML forms may want a redirect success handler pointing to an allowlisted path.
- With reactive Redis/Spring Session, verify invalidation across instances and store-unavailability behavior.

### 6.3. WebSession Cookies May Not Be Named JSESSIONID

WebFlux uses its own WebSession cookie, often named **SESSION** or customized via **CookieWebSessionIdResolver**. Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session
        .CookieWebSessionIdResolver;
import org.springframework.web.server.session
        .WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
                new CookieWebSessionIdResolver();

        resolver.setCookieName("__Host-APPSESSION");
        resolver.addCookieInitializer(builder -> builder
                .path("/")
                .secure(true)
                .httpOnly(true)
                .sameSite("Lax"));

        return resolver;
    }
}
~~~

The **__Host-** prefix requires Secure, Path=/, and no Domain over real HTTPS. Inspect Set-Cookie/expiration responses through the browser/proxy rather than assuming invalidation from cookie names.

### 6.4. Token-Based Reactive APIs Are a Different Case

A resource server using **Authorization: Bearer** may not use WebSession for authentication at all. Invalidating WebSession does not affect issued JWTs or bearer tokens held by other clients.

Logout design must specify token **exp**, issuer/introspection, revocation stores, refresh token rotation, device scope, and whether IdP sessions need revocation. Never claim **JWTs are globally revoked** if resource servers validate offline solely via signature + expiration without checking revocation state.

## 7. Stateless Tokens, Remember-Me, and Multi-Device Logout

### 7.1. Session Cookies vs Bearer Tokens

A **Session ID** is a lookup key into a server-side session. Once the backend invalidates that entry, the old ID no longer resolves to an authenticated principal.

A **self-contained JWT access token** is normally validated by resource servers using signature, issuer, audience, and `exp`. Without checking revocation state, browser logout **cannot alter a signed JWT**; it stays valid until expiration or until the resource server changes acceptance rules.

An **opaque/reference token** can be introspected against an authorization server; revocation takes effect once introspection reflects the new state, subject to caching and consistency.

### 7.2. Revocation Strategy Options

| Strategy | Effect | Trade-offs |
| --- | --- | --- |
| **Server-side session invalidation** | Blocks old session IDs on subsequent requests. | Must invalidate across shared store properly. |
| **Reference/opaque token revocation** | Marks token inactive in registry/introspection. | Depends on store and cache TTLs. |
| **JWT denylist by jti** | Rejects unexpired tokens whose jti was revoked. | Requires registry lookup and TTL until `exp`. |
| **Credential version/epoch** | Rejects tokens minted before a security event. | Every token validation must verify version/epoch. |
| **Short-lived access + revoke refresh** | Caps remaining exposure window of access tokens. | Old access tokens still work until `exp`. |
| **Key rotation** | Invalidates entire batches of tokens. | Wide blast radius; unsuitable for routine single-user logout. |
| **Device/session registry** | Lets users inspect and revoke specific sessions/devices. | Requires authorization checks and distributed consistency. |

No option automatically **aborts requests already past authentication before revocation occurred**. Sensitive APIs may require authorization/re-authentication at mutation commit time.

### 7.3. Refresh Token Rotation and Logout

An SPA or mobile client may hold a **short-lived access token** and a **refresh token** capable of minting new tokens. On logout:

- Clear credentials from client storage appropriately.
- Have the backend revoke the **current refresh token or token family** per policy.
- Detect reuse of old refresh tokens when rotation/reuse detection is enabled.
- Distinguish **current-device** logout from **all-session** logout.
- Never log refresh tokens or Authorization headers.
- Test that old refresh tokens fail after logout, and verify unexpired access tokens behave per the chosen revocation commitment.

If only the access token is cleared while an HttpOnly refresh-token cookie stays valid, **subsequent refresh calls can log the user right back in**.

### 7.4. Remember-Me Is Not a Normal Session Cookie

Spring Security remember-me issues long-lived cookies, sometimes backed by a server-side persistent token repository. On logout:

1. Expire the remember-me cookie with exact name/Path/Domain.
2. Revoke the token or series in the persistent repository if used.
3. Verify the remember-me filter cannot auto-create an authenticated principal on the next request.
4. Avoid wiping all user devices if only logging out the current one.
5. Test across browser close/reopen, since remember-me is designed to survive browser sessions.

Logout can look successful in the UI yet auto-sign back in on protected pages if a **remember-me cookie stayed valid**.

### 7.5. "Sign Out of All Devices" Is Its Own Workflow

A global logout API typically executes:

~~~text
Authenticated user + re-authentication/step-up if needed
   → confirm intent to sign out of all devices
   → revoke user's server sessions
   → revoke refresh token families/device sessions
   → bump credential epoch if used
   → emit controlled logout/revocation events
   → clear local state on current device
   → return exact scope completed
~~~

When revoking all user sessions, the server **must never trust a client-supplied `userId` in the request body**. The authenticated principal and authorization policy determine whose sessions get revoked.

### 7.6. Do Not Confuse "Logout Succeeded" with "Every Copy Erased"

Even after JWTs and refresh tokens are invalidated, **a tab or device that already fetched data** can still hold offline copies, screenshots, or downloaded files. Token revocation prevents **future access**, not retroactively erasing data already delivered to clients.

## 8. Cookies: Deleting with Exact Name, Path, Domain, and Credential Type

### 8.1. Cookie Scope Directly Affects Logout

A cookie might be issued as:

~~~http
Set-Cookie: JSESSIONID=opaque; Path=/app; HttpOnly; Secure; SameSite=Lax
~~~

If logout responds with:

~~~http
Set-Cookie: JSESSIONID=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

then **`Path=/` differs from `Path=/app`**. The expiration header fails to clear the browser's stored cookie. Cookies set with **`Domain=example.com`** require the same Domain on deletion, whereas host-only cookies without Domain must be deleted as host-only.

**Cookies are keyed by name plus host/domain/path in the cookie jar**, not name alone. Deletion must match how the cookie was originally set; keep SameSite/HttpOnly/Secure consistent, while Path and Domain target the exact cookie entry.

### 8.2. Example Expiring a __Host-APPSESSION Cookie

If the app sets:

~~~http
Set-Cookie: __Host-APPSESSION=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

the server can send:

~~~http
Set-Cookie: __Host-APPSESSION=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

**__Host-** requires Secure, Path=/, and no Domain, sent from the matching host/scheme. If a differently scoped cookie shares a similar name, tailor deletion to reality — never add Domain to a `__Host-` cookie.

### 8.3. JavaScript Cannot Delete HttpOnly Cookies Directly

An **HttpOnly** cookie cannot be read or written via `document.cookie` in standard browsers. Hence:

~~~javascript
// Cannot use document.cookie to delete an HttpOnly session cookie
// when JavaScript has no access to that cookie.
document.cookie = "JSESSIONID=; Max-Age=0; Path=/";
~~~

This **does not replace server Set-Cookie/logout**. Nor does deleting a cookie in JavaScript invalidate the server session.

For non-HttpOnly cookies truly owned by the frontend, JS can expire them via `document.cookie` when matching name/Path/Domain and browser rules. Avoid deleting sibling applications' cookies sharing an origin/domain outside logout scope.

### 8.4. Deleting Cookies on One Subdomain Does Not Delete Every Cookie

Example:

~~~text
app.example.com:      __Host-APPSESSION (host-only)
accounts.example.com: SSO_SESSION       (host-only)
.example.com:         shared-preference (Domain=example.com)
~~~

A response from `app.example.com` **cannot arbitrarily delete `accounts.example.com`'s host-only cookie**. Broad Domain cookies can be touched by eligible hosts, affecting other applications, so plan deletion deliberately.

In particular, **`Clear-Site-Data: "cookies"`** can sweep wider than a single app expects (affecting cookies across registered domains and subdomains in supporting browsers). See section 11 before enabling it.

### 8.5. Same Cookie Name Across Multiple Paths

DevTools might show two `JSESSIONID` cookies:

~~~text
JSESSIONID=abc; Path=/
JSESSIONID=def; Path=/app
~~~

Clearing `Path=/` leaves `Path=/app` intact. Meanwhile, requests to `/app` send both same-named cookies, confusing the session resolver. Avoid overlapping configurations and test the **actual Cookie header sent to protected routes** after logout.

### 8.6. SameSite and Cross-Site Logout

If the frontend sits on `app.example.com` and the API/IdP sits on a different site, SameSite=Lax/Strict cookies may not travel on cross-site fetch POSTs depending on context. Ensure you:

- Verify whether **different origin** also means **different site**.
- Use `SameSite=None; Secure` only where cross-site cookies are truly required, factoring in privacy/third-party cookie blocking.
- Pass `credentials: "include"` on cross-origin credentialed fetches.
- Configure exact CORS allowlists and `Allow-Credentials`.
- Enforce CSRF tokens/correlation whenever cookies auto-attach.
- Test in real browsers; curl does not enforce SameSite/CORS like browsers.

A POST /logout sent without the right cookie may **only log out an anonymous request** while the authenticated cookie survives on another origin. Never report global logout succeeded if targeting the wrong cookie/site.

## 9. Client-Side Data: JavaScript Memory, Web Storage, IndexedDB, and Service Workers

An app may clear SecurityContext and destroy the server session while the **frontend already persisted data outside the session**. In SPAs and PWAs, that is often the largest source of leftover data.

### 9.1. JavaScript Memory and the DOM Hold Real Copies

User data can live inside:

- React/Vue/Angular component state.
- Redux/Pinia/NgRx stores or global singletons.
- JS variables holding access/refresh tokens.
- Rendered DOM nodes on dashboard views.
- Active Web Workers.
- Pending requests and callbacks waiting to update the UI.
- GraphQL/React Query/SWR/HTTP client in-memory caches.
- Browser form inputs holding typed values.

**Routing to `/login` does not automatically clear all of these**, especially in SPAs where the root app and stores stay alive. On logout, **reset auth-scoped state centrally**, abort pending requests, and block stale responses from re-populating the UI post-logout.

### 9.2. sessionStorage Is Per-Tab; localStorage Is Per-Origin

| API | Typical scope | Impact on logout |
| --- | --- | --- |
| **sessionStorage** | Per origin and top-level browsing context/tab (with nuances when tabs duplicate). | One tab cannot automatically wipe other tabs' sessionStorage. |
| **localStorage** | Per origin, shared across tabs on that origin. | Survives reloads/restarts unless explicitly cleared. |
| **IndexedDB** | Per origin, asynchronous, large capacity. | Offline records and user data persist. |
| **Cache Storage** | Per origin, controlled by app/service worker. | Offline HTML/JSON/responses may keep serving. |
| **Service worker registration** | Per origin + scope, runs separately from pages. | Can keep intercepting fetch/navigations unless caches are cleaned. |
| **In-memory state** | Page lifetime; may persist in BFCache. | Browser Back can restore old snapshots. |

**Origin** comprises scheme, host, and port. Two apps on different subdomains normally **do not share localStorage/IndexedDB**; one app cannot call `localStorage.clear()` for another origin. Never confuse **site** and **origin** when designing cleanup.

### 9.3. Do Not Store Bearer Tokens Arbitrarily in localStorage

If access/refresh tokens live in JS-readable storage, same-origin XSS can steal them. HttpOnly Secure cookies shield session tokens from direct JS reads while introducing **CSRF and SameSite** trade-offs; no single token storage choice fits every architecture.

On logout:

- Clear tokens from memory and app-owned storage.
- Revoke server-side refresh tokens/credentials wherever revocable.
- Never write tokens into logs, analytics, URLs, or exceptions.
- Never assume wiping localStorage stops **previously exfiltrated token copies**.
- In cookie-auth apps, never try to delete or un-protect HttpOnly cookies from JS; let server `Set-Cookie` and invalidation handle it.

### 9.4. Clear Namespaced Keys Rather Than Everything on the Origin

Example:

~~~javascript
function clearOwnStorage() {
  const ownedLocalKeys = [
    "myapp:profile",
    "myapp:permissions",
    "myapp:lastViewedOrder",
    "myapp:sessionHint"
  ];

  for (const key of ownedLocalKeys) {
    localStorage.removeItem(key);
  }

  const ownedTabKeys = [
    "myapp:activeWorkspace",
    "myapp:unsavedDraftPreview",
    "myapp:csrfToken"
  ];

  for (const key of ownedTabKeys) {
    sessionStorage.removeItem(key);
  }
}
~~~

**Do not blindly call `localStorage.clear()`** if multiple apps share the origin or unrelated keys exist; that wipes data belonging to other apps or users outside logout scope. Conversely, removing a few keys while leaving sensitive user data in other keys is incomplete — maintain a full **data inventory** instead of assuming cleanup is complete.

### 9.5. IndexedDB Requires Async Cleanup and Schema Control

Example deleting an **application-owned** database:

~~~javascript
function deleteOwnedIndexedDb(dbName) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase(dbName);

    request.onsuccess = () => resolve();
    request.onerror = () =>
      reject(request.error ?? new Error("IndexedDB delete failed"));

    request.onblocked = () =>
      reject(new Error("Other tabs still have the database open"));
  });
}

async function clearOwnedIndexedDb() {
  await deleteOwnedIndexedDb("myapp-offline-user-data");
}
~~~

Deletion can be **blocked** if another tab/worker keeps an open DB connection. Production apps must close connections before logout, notify sibling tabs, and handle retries/errors gracefully. **Never assume a Promise resolves immediately** before the browser finishes, nor expect to delete databases owned by other origins.

If a PWA retains non-sensitive offline catalog data, delete only **user-data tables/records** instead of the whole database per data classification, retention, and privacy policies.

### 9.6. Cache Storage Is Separate from HTTP Cache

Example deleting app-prefixed service worker caches:

~~~javascript
async function clearOwnedCacheStorage() {
  if (!("caches" in window)) return;

  const names = await caches.keys();
  const owned = names.filter(name =>
    name.startsWith("myapp-user-cache-")
  );

  await Promise.all(owned.map(name => caches.delete(name)));
}
~~~

**Cache Storage can hold authenticated JSON and offline pages** whenever a service worker/app called `cache.put`. `Cache-Control: no-store` **does not prevent a custom service worker from explicitly storing a copy** if your code caches it carelessly.

Never store user-specific content under a shared cache name across user A and user B. Either **partition caches by user/session** or better yet **never offline-cache sensitive responses**; when partitioning, never expose raw user IDs or tokens in cache names.

### 9.7. Service Workers Have Their Own Lifecycle

Service workers intercept requests and can serve **cached offline HTML or API data**. Even though the server returns 401 after logout, an offline browser's service worker could still serve stale private pages.

Defenses:

1. **Never cache authenticated API responses** unless an explicit offline threat model requires it.
2. When caching user data, partition + wipe on logout; never retain caches across account switches.
3. Enforce **network-only/no-store** rules for sensitive endpoints.
4. On logout, message the service worker if a controlled handler manages app cache cleanup.
5. Account for multiple tabs/clients controlled by the worker and dropped messages.
6. Never call `unregister()` blindly on every service worker on the origin if sibling apps exist; unregister only app-owned workers per policy.
7. Offline logout may only **clear local state** without revoking the server session; communicate that boundary honestly.
8. Test by toggling **Network → Offline**, refreshing protected routes, and pressing Back/Forward.

### 9.8. Never Use Browser Storage as an Authorization Source

A flag like:

~~~javascript
localStorage.setItem("myapp:isAuthenticated", "true");
~~~

is strictly **client state**. On every API call, Spring Security must validate the cookie/token and check authorization. Clear the flag on logout to update UI, yet never authorize API requests based on that flag.

### 9.9. Forms and Password Managers

Browsers may retain autofill values, typed emails, form state, or credentials in password managers. Websites cannot reliably **erase passwords saved in a user's password manager** upon logout. Never break password managers with anti-usability hacks that push users toward weaker passwords.

For shared terminals, instruct users to close tabs/browsers, sign out of the OS session, and avoid saving credentials in shared password managers per organizational policy. Web logout cannot substitute for device security.

## 10. HTTP Cache, BFCache, Back Button, and Rendered Data

Here we separate **server security state** from **content cached by the browser**.

### 10.1. Cache-Control: no-store for Sensitive Resources

Example authenticated response containing personal data:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Cache-Control: no-store

<html>... account details ...</html>
~~~

**no-store** instructs HTTP caches not to store the response under standard caching rules. It is stronger than **private** (allows browser-only caching) and distinct from **no-cache** (may cache, must revalidate before reuse).

| Cache directive | Core meaning | Sufficient to erase all browser data? |
| --- | --- | --- |
| **public** | Shared caches may store when eligible. | Unsuitable for most private responses. |
| **private** | Browser/private cache may store; restricts shared caches. | No. |
| **no-cache** | May store, requires revalidation before reuse. | No. |
| **no-store** | Instructs caches not to store response. | Does not erase screenshots, downloads, JS memory, or all BFCache snapshots. |
| **max-age=0, must-revalidate** | Controls freshness/revalidation. | Not equivalent to `no-store`. |

**Spring Security sets default cache-control headers on many responses**, yet never assume every response **across controllers, gateways, CDNs, service workers, and static assets** receives the policy you want. Verify actual HTTP headers, especially on user-data responses.

### 10.2. BFCache Is Not Just an HTTP Cache

**Back-forward cache (BFCache)** keeps a **snapshot of the document, DOM, and JavaScript runtime state** for instant Back/Forward navigation without network reloads. It is more than a standard HTTP cache entry.

Browsers apply their own BFCache eligibility rules. **Never promise `Cache-Control: no-store` always suppresses snapshots across every browser and version**; BFCache policies evolve across browsers.

After logout, pressing Back may display an account snapshot **even though a new `GET /api/me` would return 401**. Applications must handle both UI visibility and server authorization.

### 10.3. Revalidating When a Page Is Restored

Frontends can listen to the **pageshow** event — whose **persisted** property is true when restored from BFCache in supporting browsers — to re-check auth state:

~~~javascript
window.addEventListener("pageshow", event => {
  if (event.persisted) {
    void refreshAuthStateFromServer();
  }
});

async function refreshAuthStateFromServer() {
  try {
    const response = await fetch("/api/me", {
      credentials: "include",
      cache: "no-store"
    });

    if (response.status === 401) {
      clearSensitiveUiImmediately();
      navigateToLogin();
      return;
    }

    if (!response.ok) {
      hideSensitiveUiUntilVerified();
      return;
    }

    updatePrincipalState(await response.json());
  } catch {
    // Never treat a network error as proof the user is still authenticated.
    hideSensitiveUiUntilVerified();
  }
}
~~~

The UI helpers are **application functions**, not built-in browser APIs. In stricter designs, **hide sensitive UI immediately upon page reactivation** before the async fetch finishes so private screens never flash during network round-trips.

Note: `pageshow.persisted` misses **sibling-tab logouts, expired refresh tokens, already-visible pages, and service worker caches**. Combine **visibilitychange, logout broadcasts, route guards, and API 401 handlers** instead of relying on one event.

### 10.4. Never Reload Protected Data from Cache After Session Loss

SPA data-fetching libraries maintain in-memory caches. After logout, navigating to `/app/orders` can serve a cache hit before any API checks the session.

Defenses:

- Reset authenticated data stores/caches on logout.
- Never render account-specific content from cache before revalidation on sensitive views.
- Key data caches by **principal/session generation** and invalidate whenever identity changes.
- Abort/cancel pending queries and drop responses from pre-logout requests.
- Handle 401/403 API errors as **lost permissions or expired auth** per contract rather than displaying stale cached data.
- Never gate views solely on a local `isLoggedIn` flag.

### 10.5. Browser History, Address Bar, and Downloads

**History** retains visited URLs. Sites can use `history.replaceState` for the current navigation where appropriate, yet **cannot wipe the user's global browser history** or entries for other origins.

Therefore:

- Keep tokens, session IDs, and secrets out of URL queries/fragments.
- Set strict `Referrer-Policy` to curb URL leakage to third-party sites.
- Never treat navigating to `/login` as clearing browser history.
- Downloaded files, printed PDFs, clipboard entries, and screenshots **are never revoked by server logout**.
- On shared/kiosk machines, rely on workstation/kiosk policies and user hygiene rather than claiming web apps wipe the machine.

### 10.6. Offline PWAs and "Logged Out Yet Still Seeing Pages"

When a service worker serves cached HTML/JSON offline, no request reaches Spring Security. **Server-side authorization runs only when requests hit the server**; offline storage is simply a **local data copy**.

If product rules forbid holding sensitive data offline, **never cache it in the first place** rather than trying to delete it on logout. If offline sensitive data is permitted, model local encryption, key management, expiration, user switching, deletion reliability, and lost/stolen device risks.

## 11. Clear-Site-Data: Cleaning Browser Data via Response Headers

**Clear-Site-Data** is an HTTP response header supported by some browsers to clear origin/site-scoped data categories. It is a **supplementary** logout layer, not guaranteed across all browsers and never a substitute for server session/token invalidation.

### 11.1. Common Directives

~~~http
Clear-Site-Data: "cache", "cookies", "storage"
~~~

| Directive | Target data | Watch out for |
| --- | --- | --- |
| **"cache"** | Browser-managed caches for the applicable scope. | Does not wipe downloads, screenshots, or upstream proxy caches. |
| **"cookies"** | Cookies across the domain/site scope enforced by the browser. | Can affect **multiple subdomains/apps sharing a registrable domain**; evaluate first. |
| **"storage"** | Origin storage such as Web Storage, IndexedDB, Cache Storage, and potentially service worker registrations per browser. | Can wipe data **beyond the logout feature**, including sibling apps on the same origin. |
| **"executionContexts"** | Mechanism to reload/clear execution contexts in supporting browsers. | Support and behavior vary; never assume every tab closes or resets instantly. |

Not every browser/version supports every directive, and contexts may limit behavior. **Check browser compatibility for your audience and test directly**. Send the header in secure contexts, normally over **HTTPS**.

### 11.2. Risk of Over-Clearing on Shared Domains

Suppose:

~~~text
accounts.example.com   → SSO system
app.example.com        → main application
admin.example.com      → admin dashboard
other.example.com      → another application
~~~

If `app.example.com` sends **`Clear-Site-Data: "cookies"`**, cookie deletion can sweep across multiple hosts sharing the registrable domain in supporting browsers. Users may get **logged out of sibling apps** when they only meant to leave one app.

If multiple apps share the **same origin** under different paths, **`"storage"`** wipes shared localStorage/IndexedDB/Cache Storage, not just `/app`. It is origin-scoped, not path-scoped.

**Choose directives based on data ownership and SSO architecture; never blindly copy all three onto every logout response.**

### 11.3. Sample Logout Response with Intentional Headers

For a **dedicated app origin** after assessing impact:

~~~http
HTTP/1.1 204 No Content
Cache-Control: no-store
Clear-Site-Data: "cache", "storage"
Set-Cookie: __Host-APPSESSION=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

This **intentionally omits `"cookies"`**, because the app expires its own session cookie explicitly without wiping sibling apps' cookies on the parent domain. Other deployments may decide differently; also check whether proxies strip the header.

**Clear-Site-Data never erases tokens copied outside the browser**, nor does it revoke server sessions, JWTs, or IdP sessions. It only asks supporting browsers to clean local state.

### 11.4. Emit Only on Verified Logout Responses

Never put:

~~~http
Clear-Site-Data: "storage"
~~~

on **every 401/403 response** or every `/login` page, or a CSRF error, network glitch, or unexpected link could wipe a user's app/offline data without intentional logout.

Emit it strictly on **genuine server-processed logout responses**, not GET login-page renders. If POST /logout fails CSRF, do not send storage-wiping headers merely to make the UI "look logged out."

### 11.5. Servlet SuccessHandler Conditionally Sending Clear-Site-Data

~~~java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.authentication.logout
        .LogoutSuccessHandler;

// Illustrative for a dedicated origin after evaluating impact
// on browser caches and storage.
LogoutSuccessHandler clearOwnedBrowserData =
        (request, response, authentication) -> {
            response.setStatus(
                    HttpServletResponse.SC_NO_CONTENT);
            response.setHeader(
                    "Cache-Control", "no-store");
            response.setHeader(
                    "Clear-Site-Data", "\"cache\", \"storage\"");
        };

// Use inside HttpSecurity.logout(...):
// .logoutSuccessHandler(clearOwnedBrowserData)
~~~

If the product preserves user offline drafts, clearing `"storage"` wholesale may be too destructive; **namespaced client-side key/DB/cache deletion** plus server token revocation fits better.

Presence of the header in Network never proves a non-supporting browser obeyed it. Inspect **Storage/IndexedDB/Cache Storage** across tabs directly.

### 11.6. Clear-Site-Data Does Not Replace Script Cleanup

Even when sending Clear-Site-Data, applications still need to:

- **Clear sensitive in-memory state/DOM** in the active tab.
- **Broadcast logout** to sibling open tabs.
- **Cancel in-flight requests** and discard late responses.
- Enforce route guards and principal revalidation on restored tabs.
- Support browsers that ignore the directives.
- Verify new backend requests are rejected.

Conversely, **script cleanup never replaces server session invalidation or token revocation**.

## 12. SPA Logout: Multi-Tab, Async Requests, and Source of Truth

### 12.1. Goals of a Logout Coordinator

Suppose a user opens two same-origin tabs:

~~~text
Tab A: /app/account   → holds name and personal info in memory
Tab B: /app/orders    → holds orders in IndexedDB/React Query
Tab A: POST /logout   → server invalidates session
Tab B:                 still displaying orders
~~~

Tabs **share eligible cookies**, yet **never automatically wipe each other's memory or DOM**. One tab can keep displaying stale data even after APIs reject it.

Goals:

1. The logging-out tab immediately stops rendering sensitive data.
2. Sibling open same-origin tabs are notified to clear local state.
3. Pending pre-logout fetches cannot re-populate UI after logout.
4. Tabs reopened/restored via Back revalidate auth state.
5. If server logout is unconfirmed due to network failure, the client never falsely claims "logged out everywhere."
6. Data on other origins/IdPs **is never assumed cleared** without coordinated protocols.

### 12.2. Same-Origin BroadcastChannel

~~~javascript
const logoutChannel = "BroadcastChannel" in window
  ? new BroadcastChannel("myapp-auth-events")
  : null;

let authGeneration = 0;
let logoutPending = false;

function clearSensitiveClientState() {
  authGeneration += 1;
  logoutPending = true;

  // App-specific functions:
  cancelAuthenticatedRequests();
  clearAuthenticatedDataStores();
  clearOwnStorage();
  hidePrivateViews();
}

function onLogoutFromAnotherTab(event) {
  if (event.data?.type !== "LOGOUT") return;
  if (event.data?.version !== 1) return;

  clearSensitiveClientState();
  navigateToLogin();
}

logoutChannel?.addEventListener(
  "message", onLogoutFromAnotherTab);
~~~

**BroadcastChannel is not a device-wide wipe command**: it messages open same-origin contexts in supporting browsers, missing closed tabs, other origins, other browser profiles, and other devices.

Any same-origin script can post to BroadcastChannel; **never treat messages as authentication or authorization proof**, only as a cue to clear local UI. The server decides credential validity.

### 12.3. Proactive Logout: Clear Local First, Confirm Server Separately

~~~javascript
async function logoutCurrentBrowser() {
  // Hide sensitive UI immediately when user initiates logout.
  clearSensitiveClientState();

  // Sibling open tabs clear same-origin state.
  logoutChannel?.postMessage({
    type: "LOGOUT",
    version: 1
  });

  let confirmedByServer = false;

  try {
    const csrf = getCurrentCsrfToken();

    const response = await fetch("/logout", {
      method: "POST",
      credentials: "include",
      headers: { "X-CSRF-TOKEN": csrf },
      cache: "no-store"
    });

    confirmedByServer = response.status === 204;

  } catch {
    // Network error: server may or may not have logged out.
  } finally {
    await cleanupOwnedOfflineDataBestEffort();
    navigateToLogin();
  }

  if (!confirmedByServer) {
    showLogoutNotConfirmedNotice();
    // Never let UI auto-relogin just because a session cookie remains.
    // Enforce proper retry/reconciliation policy.
  }

  return confirmedByServer;
}
~~~

**`getCurrentCsrfToken`**, **`cleanupOwnedOfflineDataBestEffort`**, **`navigateToLogin`**, etc. are **application-defined functions**. This tracks **`logoutPending`** so the UI cannot accidentally re-display sensitive data if a network glitch leaves `GET /api/me` momentarily returning 200.

Production apps need explicit **retry/confirmation and status-code handling**, avoiding infinite retries or sending stale tokens post-invalidation. On CSRF 403, server logout likely didn't run; keep UI hidden and warn that logout is unconfirmed.

### 12.4. Preventing Stale Responses from Re-Populating UI

Suppose `GET /api/account` starts before logout, yet returns after logout finishes. If its callback still writes to React state, the profile **reappears in a logged-out tab**.

Generation-guard pattern:

~~~javascript
async function fetchPrivateProfile() {
  const requestGeneration = authGeneration;

  const response = await fetch("/api/me", {
    credentials: "include",
    cache: "no-store"
  });

  if (!response.ok) {
    if (response.status === 401) clearSensitiveClientState();
    return;
  }

  const profile = await response.json();

  // Drop results started before logout/account switch.
  if (requestGeneration !== authGeneration || logoutPending) {
    return;
  }

  updatePrincipalState(profile);
}
~~~

This **curbs UI race leaks** without replacing backend authorization. Even with AbortController, keep generation checks since abort does not always preempt already-resolved promise microtasks.

### 12.5. localStorage Storage Events and Fallbacks

The `localStorage` **`storage` event** can also signal sibling same-origin tabs, though it does not fire in the originating tab and depends on storage availability/browser settings. Never signal via a token-bearing key; use an **opaque non-sensitive marker**.

Example:

~~~javascript
localStorage.setItem(
  "myapp:logout-signal",
  String(Date.now())
);
~~~

If browsers block storage or Clear-Site-Data wipes it early, sibling tabs may miss the signal. Always back it up with **revalidation on `pageshow`/`visibilitychange`, route guards, and API 401 handling**.

### 12.6. Never Send Tokens Over BroadcastChannel

BroadcastChannel is an **event bus**, not a transport for session IDs, refresh tokens, CSRF tokens, or PII. A minimal logout signal suffices:

~~~json
{"type":"LOGOUT","version":1}
~~~

Passing tokens across tabs widens XSS exposure. Never use BroadcastChannel as an authentication or permission mechanism.

### 12.7. Cross-Origin Tabs Do Not Share BroadcastChannel

A tab at **`app.example.com`** will not receive BroadcastChannel messages from **`accounts.example.com`** because origins differ. To coordinate across origins:

- Rely on **shared server-side sessions/revocation** and revalidation.
- Use SSO front-channel/back-channel logout protocols with state/origin checks.
- If using `postMessage` across trusted windows, validate **`targetOrigin` and `event.origin`**; never use wildcards toward untrusted origins.
- Never broadcast access/refresh tokens in cross-origin messages.
- Never assume logging out of one sub-app logs out sibling subdomains holding their own cookies.

## 13. SSO, OAuth2/OIDC: App Logout Differs from IdP Logout

In enterprise setups, Spring Security often acts as an **OAuth2/OIDC client**. Users hold both an App A session and an **IdP SSO session**. Ending App A's session does not automatically terminate the IdP session.

### 13.1. Three Distinct Scopes

~~~mermaid
flowchart LR
    B["Browser: app.example.com"] --> A["Application A session"]
    B --> I["Identity Provider session"]
    B --> C["Application B session"]
    A -.->|"Local logout"| X["Invalidate A only"]
    I -.->|"RP-initiated logout (if configured)"| Y["IdP logout flow"]
    I -.->|"Back-channel event (if supported)"| Z["Revoke relying-party sessions"]
~~~

| Action | Typical scope affected | What is NOT guaranteed |
| --- | --- | --- |
| **Local app logout** | App's HttpSession/WebSession and credentials. | IdP and App B logout. |
| **RP-Initiated Logout (OIDC)** | Redirects browser/app through IdP logout endpoint per protocol. | Ending other relying parties or devices if provider lacks support. |
| **Front-channel logout** | Browser navigates/embeds logout requests to clients via IdP mechanism. | Fails when browsers block third-party cookies/iframes. |
| **Back-channel logout** | IdP sends server-to-server notification to RP to revoke matching sessions. | Instant localStorage/DOM cleanup without client revalidation. |
| **Global account session revocation** | Session/refresh-token registry per policy. | Erasing offline data, history, or downloads. |

### 13.2. Spring Security OAuth2 Login and OIDC Logout

On Servlet, Spring Security supports **OIDC client-initiated logout** via components like **OidcClientInitiatedLogoutSuccessHandler** when authenticating with OIDC alongside `ClientRegistrationRepository` and provider metadata.

Integration idea:

~~~java
import org.springframework.security.oauth2.client.registration
        .ClientRegistrationRepository;
import org.springframework.security.oauth2.client.oidc.web.logout
        .OidcClientInitiatedLogoutSuccessHandler;

OidcClientInitiatedLogoutSuccessHandler oidcLogout =
        new OidcClientInitiatedLogoutSuccessHandler(
                clientRegistrationRepository);

// URI must match client/provider registration and be strictly controlled.
oidcLogout.setPostLogoutRedirectUri("{baseUrl}/signed-out");

// Inside HttpSecurity.logout(...):
// .logoutSuccessHandler(oidcLogout)
~~~

**`clientRegistrationRepository`** is an app dependency; this snippet attaches the handler rather than showing full `oauth2Login` setup. Verify the IdP logout endpoint, `id_token_hint`, and protocol requirements for your Spring Security version.

**Never take `post_logout_redirect_uri` from arbitrary `returnTo` query parameters** and pass it to the IdP. Use only allowlisted/registered URIs per provider policy, and never redirect callback errors to client-supplied domains.

### 13.3. OIDC Logout Is Not OAuth2 Access Token Revocation

- **RP-Initiated Logout** ends the SSO session per protocol.
- **OAuth2 token revocation endpoints** invalidate eligible tokens where supported.
- **App session invalidation** ends the Spring Security session.
- **Browser cleanup** clears lingering tab/cache/storage data.
- **All-device logout** is a separate identity/device workflow combining multiple mechanisms.

Calling an IdP logout endpoint does not prove every access/refresh token was revoked or every app cookie expired. Verify provider semantics and test end-to-end.

### 13.4. Back-Channel Logout Requires Message Authentication

When an IdP sends a server-to-server **logout token**, the RP must validate it per protocol/policy:

- Signature, issuer, audience, and timestamps/expiration.
- Logout event structure and required claims.
- `sid` or `sub` matching relevant sessions/subjects.
- Anti-replay handling and tracking token/event IDs.
- Mapping strictly to the right user/client/tenant sessions without touching other accounts.
- Duplicate delivery idempotency and shared-store failure handling.

**Never accept an unsigned JSON POST from the internet saying "logout user 123" and wipe sessions by body `userId`**. Back-channel endpoints have strict trust boundaries that CORS or custom headers cannot replace.

Even after back-channel revocation, open tabs **may keep rendering stale DOM/caches**; pair with UI revalidation, API 401 handling, and browser cleanup once the browser learns the session ended.

### 13.5. Logout Callbacks and CSRF/CORS

Local form logout uses **POST + CSRF** under session cookies. OAuth2/OIDC/back-channel callbacks follow their own protocol methods and verification rules:

- Do not force form CSRF tokens onto protocol callbacks that do not use them.
- Grant narrow CSRF exceptions **only for the exact protocol endpoint** when backed by strong state/token/signature verification.
- Never disable CSRF site-wide to make a callback work.
- CORS never proves a callback came from an IdP; non-browser HTTP clients spoof Origin freely.
- Front-channel iframes often break under third-party cookie/tracking blocks; never assume completion across all browsers.

### 13.6. What Users Can Expect After SSO Logout

Depending on the provider, IdP logout forces re-login on the next protected access. Another app holding its own session may stay authenticated until notified by a matching logout flow.

Phrase UI accurately: **"Signed out of this application"** or **"SSO sign-out requested"** matching real scope, avoiding overpromising that all devices and local copies are wiped.

## 14. Concurrency, Distributed Sessions, and Post-Logout Races

### 14.1. Logout Does Not Travel Backward in Time

Example:

~~~text
T0: Tab B sends POST /api/transfer, passing authentication.
T1: Tab A sends POST /logout, server invalidates session.
T2: Tab B's POST /api/transfer commits the mutation.
T3: Browser receives 204 logout.
~~~

Because POST `/api/transfer` **authenticated at T0**, logout at T1 may not abort in-flight server work. Entry-point session checks do not automatically roll back running transactions.

Sensitive operations may need:

- Authorization/re-authentication checks near commit time.
- Idempotency and transaction isolation.
- Revocation checks on high-risk mutations.
- Rules canceling async jobs/background tasks upon session revocation.
- Auditing timestamps of logout arrival versus accepted requests.

**Never promise every request sent prior to logout is guaranteed aborted.**

### 14.2. Late Responses Can Issue Fresh Cookies

An in-flight GET/POST may return **`Set-Cookie`** after logout responds, or a pre-logout frontend callback may write into client state. The browser can end up holding cookies or rendered DOM right after reporting logout.

On the server, check whether session fixation or remember-me filters could mint a new authenticated session after invalidation, and verify cookie-writer ordering.

On the frontend, enforce **auth generation/version checks**, abort pending requests, and reject stale callbacks before mutating UI (section 12.4). A pre-logout request returning 200 at T2 must never restore private views.

### 14.3. Spring Session/Redis and Multiple Instances

~~~text
Browser → Load balancer
             ├── Spring A → shared session store
             ├── Spring B → shared session store
             └── Spring C → shared session store
~~~

A logout on Spring A must immediately take effect on Spring B/C. If pods cache authenticated state locally without sync or hold stale session caches, behavior diverges.

Verify:

- Session invalidation persists to the shared store.
- All instances share the same repository and session cookie resolver.
- TTLs, replication/failover, and cache-consistency rules.
- Consistent cookie Path/Domain/SameSite between gateway and instances.
- SecurityContext cannot reload from another source post-invalidation.
- Store-unavailability responses reflect policy cleanly.
- Global logout revokes sessions across nodes and token registries.
- Session IDs/tokens stay out of analytics logs.

### 14.4. Logout Succeeds on One Chain While APIs Use Another Chain

Apps often split SecurityFilterChains across web sessions, REST bearer APIs, actuators, and OAuth2. POST /logout might only hit the **web chain**, while `/api/**` keeps accepting old bearer tokens on another chain.

Verify:

1. Which chain routes the logout URL/method.
2. Which credential authenticated POST logout.
3. Whether protected resources under test use **session cookies or Authorization bearer**.
4. Whether tokens are revoked at the issuer/resource server.
5. Whether session/remember-me credentials can auto-login afterward.
6. Whether IdP/sibling-app logout policies apply separately.

Testing only web form sessions leaves bearer APIs untested.

### 14.5. Retrying Logout on Network Loss

**Network loss during POST /logout leaves the client uncertain whether the server processed it**. Leaving local UI visible exposes shared-device users, yet claiming "Signed out everywhere" may be false.

Safer strategy:

- Clear/hide sensitive UI and owned client storage immediately when the user clicks logout.
- Mark server revocation **unconfirmed** if the response fails or returns an unexpected status.
- Block further authenticated operations from that tab.
- Let users retry once online or reconcile via session/refresh-token revocation flows.
- Avoid infinite credential retries; check whether the CSRF token changed.
- Warn shared-device users to close tabs/browsers when logout is unconfirmed.
- Once online, verify old credentials are rejected if policy allows probing.

### 14.6. Account Switching and User-Specific Caches

When user A logs out and user B logs in immediately on the same browser/origin:

~~~text
A: /app/orders → cached A orders
A: POST /logout
B: POST /login
B: /app/orders → UI must never show cached A orders
~~~

Ensure you:

- Reset user-scoped state/caches/storage on logout and principal changes.
- Never store user A's offline data under shared cache keys.
- Never carry over old CSRF tokens, permissions, or userIds as identity state for user B.
- Revalidate the principal via a protected API before rendering private views.
- Enforce backend authorization for **actual user B**, regardless of cached routes from A.
- Never let BFCache/Back expose A's screens on shared devices without revalidation.

### 14.7. Protecting Logout URLs and Logs

A logout URL might carry `returnTo`:

~~~text
/logout?returnTo=https://outside.test
~~~

Using that directly as a redirect creates post-logout **open redirects** and phishing. Use fixed paths/route IDs or allowlists, never trusting Referer/Host/Forwarded outside trusted proxy policies.

Keep session IDs, refresh tokens, logout tokens, `id_token_hint`, and authorization codes out of uncontrolled URLs and logs. When OIDC requires protocol parameters, enforce tight scope, TLS, redaction, and provider registration.

## 15. Servlet/MockMvc: Proving Logout Actually Destroys the Session

Strong tests distinguish the **logout response** from **server session state**. Checking only 302/204 is incomplete, and injecting a mock user on post-logout checks accidentally **creates a fake Authentication**, invalidating the test.

### 15.1. Servlet Test Matrix

| Scenario | Expectation |
| --- | --- |
| POST /logout without CSRF. | Rejected per policy (typically 403); never treated as complete logout. |
| POST /logout with session CSRF. | Logout handlers run; response matches contract. |
| Authenticated session pre-logout. | GET protected resource returns user data. |
| Post-logout request carrying **old session ID**. | Returns no protected data (401/redirect per contract). |
| Cookie expiration uses exact name/Path/Domain. | Browser drops matching cookie; test via browser/HTTP integration. |
| Remember-me cookie/persistent token exists. | Does not auto-relogin when logout policy revokes remember-me. |
| HTTP Basic/Bearer still sent. | Governed by its own policy; session invalidation does not implicitly revoke it. |
| Logging out an expired session. | No-op/error per contract; never creates an authenticated principal. |
| Retried logout request. | Idempotent without creating new credentials. |
| Pre-logout CSRF token reused afterward. | Rejected on unsafe requests in the new phase. |
| Tab A logs out, Tab B GETs protected resource. | Blocked by server; UI state syncs separately. |
| Multi-instance shared Redis/Spring Session. | Invalidation on one instance rejects old session on all instances. |

### 15.2. MockMvc Testing HTML Logout

Example assuming **FormLogoutSecurityConfig** from section 5.1, test user **learner/test-secret**, CSRF enabled, and authenticated `GET /app/account`:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class ServletLogoutLifecycleMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void logoutInvalidatesAuthenticatedSession() throws Exception {
        MvcResult login = mvc.perform(post("/login")
                .with(csrf())
                .param("username", "learner")
                .param("password", "test-secret"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        MockHttpSession session = (MockHttpSession)
                login.getRequest().getSession(false);
        assertNotNull(session);

        mvc.perform(post("/logout")
                .session(session)
                .with(csrf()))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?logout"));

        assertTrue(session.isInvalid());
    }

    @Test
    void missingCsrfDoesNotPerformNormalLogout()
            throws Exception {

        mvc.perform(post("/logout"))
            .andExpect(status().isForbidden());
    }
}
~~~

**Test limitations:** MockMvc checks handler status and mock HttpSession invalidation; it **does not prove production instances reject the old session ID**. Add real HTTP integration tests with a cookie jar + shared session store. If using a 204 SPA handler instead of redirects, update assertions; custom auth entry points may also change error statuses.

Never pass **`with(user("learner"))`** on post-logout verification requests when proving a request is **unauthenticated**; that helper injects a session-independent principal and hides bugs.

### 15.3. Testing SPA 204 Logout Success

With **SpaLogoutSecurityConfig** and a user fixture:

~~~java
mvc.perform(post("/logout")
        .with(csrf()))
    .andExpect(status().isNoContent());
~~~

This checks the HTTP contract, **not session/token revocation**. Combine with a logged-in session as above and assert invalidation.

### 15.4. Integration Tests Preserving Real Cookies and Calling Protected APIs

An end-to-end test should:

~~~text
1. GET /login or GET /csrf to obtain cookie jar + CSRF token.
2. POST /login with same cookie jar + token + test credentials.
3. GET /api/me → returns authenticated principal.
4. Record the session cookie ID within test scope.
5. POST /logout with cookie jar + valid CSRF token.
6. GET /api/me with the old cookie/session ID:
       → 401 / redirect / response with no private data.
7. GET /login or GET /csrf may issue a fresh anonymous cookie.
8. Second POST /login must re-authenticate normally.
~~~

With **Remember-me**, send a request carrying only the old remember-me cookie to verify no silent auto-login occurs. With bearer access tokens, test per revocation scope: revoked immediately or still alive until `exp`?

Never print raw credentials, tokens, or session IDs in test reports. Purge/recreate test cookie jars afterward.

### 15.5. Testing Set-Cookie Scope in Responses

Verify exact cookie-expiration headers:

~~~http
Set-Cookie: JSESSIONID=; Max-Age=0; Path=/app; HttpOnly; Secure; SameSite=Lax
~~~

Yet **seeing Set-Cookie alone does not prove the cookie vanished**. Test with a real browser or cookie-jar engine implementing cookie matching rules, checking which `Cookie` header travels to protected paths post-logout.

If the backend issued both **`JSESSIONID Path=/`** and **`JSESSIONID Path=/app`**, confirm which cookie the session resolver reads. Expiring the wrong Path leaves the old credential behind.

### 15.6. Testing HTTP Headers on Protected Responses

Check headers on sensitive responses:

~~~java
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;

// On an authenticated GET protected endpoint:
mvc.perform(get("/app/account").with(authenticatedTestUser()))
    .andExpect(header().string(
            "Cache-Control", "no-store"));
~~~

**`authenticatedTestUser()`** is an illustrative fixture helper not defined here. Using a mock user **suits header assertions** while never proving session revocation. Many apps combine Cache-Control directives, so match your real policy (or assert header contains **`no-store`**).

Never assume this header clears BFCache, IndexedDB, or service worker caches; test each layer separately.

## 16. WebTestClient, Browser E2E, and Testing Leftover Data

### 16.1. WebFlux Logout Response Test

With **ReactiveLogoutSecurityConfig** from section 6 and WebTestClient bound with an authenticated test user:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

// Illustrative snippet inside a WebFlux test class.
// Configure authentication/CSRF/session fixtures appropriately.
webTestClient
    .mutateWith(csrf())
    .post().uri("/logout")
    .exchange()
    .expectStatus().isNoContent()
    .expectHeader().valueEquals(
        "Cache-Control", "no-store");
~~~

This verifies the HTTP success handler; it **does not prove** WebSession invalidation, browser cookie deletion, or bearer token revocation.

### 16.2. Reactive Integration Test for WebSession Continuity

Multi-request tests must carry the **WebSession cookie** across calls:

~~~text
GET /login or /csrf
   → WebSession cookie + token issued

POST /login + CSRF + cookie
   → Authentication succeeds

GET /api/me + same cookie
   → authenticated principal

POST /logout + CSRF + same cookie
   → 204 + session invalidation

GET /api/me + old cookie
   → returns no authenticated profile
~~~

Even if logout deletes the cookie or rotates IDs, intentionally **send the old session cookie** via an HTTP test client to confirm server-store invalidation. WebTestClient's `mutateWith(csrf())` **does not replicate full browser cookie/CORS rules**, so test against a real server/cookie jar when needed.

### 16.3. Browser Test: Back Button

Controlled browser test:

1. Sign into a test account in a clean browser profile.
2. Open **`/app/account`** and confirm test user data renders.
3. Click **Sign out** and confirm POST /logout carries a valid CSRF token.
4. Inspect the 204/redirect response and cookie expiration per policy.
5. Press **Back**.
6. Check whether the browser issued a new request or restored BFCache via **`pageshow.persisted`**.
7. Confirm private views hide/redirect upon revalidation with no privileged actions possible.
8. Refresh the protected route: must be rejected or return to login.
9. Test offline + Back if using a service worker/PWA.
10. Repeat across all supported target browsers.

A page may **briefly flash a snapshot** before `pageshow` callbacks run; sensitive apps need stronger UI hiding and stricter cache policies while understanding browser limits. Never assume logout failed solely because Back showed a snapshot, yet never ignore shared-device privacy risks either.

### 16.4. Browser Test: Before-and-After Storage Inventory

Seed dummy test data wherever the app persists state:

| Before logout | Expected after logout |
| --- | --- |
| localStorage `myapp:profile` | Key removed or user A's data gone. |
| sessionStorage `myapp:csrfToken` | Old token removed. |
| IndexedDB `myapp-offline-user-data` | Sensitive records cleared per policy. |
| Cache Storage `myapp-user-cache-v1` | Cache deleted or user records removed. |
| Service worker serving cached `/api/me` | Must not serve stale profile offline. |
| React Query/Redux user store | Reset on logout/account switch. |
| Tab B's DOM | Received logout signal or revalidated/hidden. |
| Session/remember-me cookies | Expired/invalid per scope. |
| `GET /api/me` with old cookie | No longer authenticated. |
| Password manager/downloads/history | **Never promised to be wiped by web logout.** |

Also test **browsers without Clear-Site-Data support** or ignoring chosen directives. Whenever privacy depends on the header, implement script cleanup fallbacks.

### 16.5. Multi-Tab Test

~~~text
Tab A: opens /app/account, loads A's data.
Tab B: opens /app/orders, loads A's data.
Tab A: logs out.
Tab B: receives BroadcastChannel event or revalidates.
Tab B: clears user A's DOM/store/caches, halts private calls.
Tab B: reload/GET /api/me → no longer authenticated.
~~~

Also test **suspended/BFCache** tabs, tabs opened after logout, and browsers lacking BroadcastChannel. Never test only `localStorage` events; per-tab `sessionStorage` and JS memory require dedicated cleanup.

### 16.6. Account-Switch Test

~~~text
User A logs in  → loads /api/orders/A
User A logs out → session invalidated, A state cleared
User B logs in  → loads /api/orders/B

Expected:
  UI never shows A's orders
  Cache/IndexedDB never serves A's orders to B
  GET /api/orders/A as B is denied if unauthorized
  CSRF token/permissions/session all belong to session B
~~~

Especially valuable for PWAs, offline caches, and apps sharing global query caches across routes.

### 16.7. curl Cannot Verify Browser Cleanup

curl can verify session invalidation and HTTP headers with a cookie jar, yet **lacks DOM, BFCache, localStorage, IndexedDB, service workers, and browser SameSite/CORS enforcement**.

Tokenless POST logouts normally return 403, so **never use that 403 to judge server logout logic**. Always fetch a valid token/cookie first, preserve the session, and inspect Set-Cookie.

### 16.8. Testing Offline Mode and Network Failures

Two critical tests:

- **Client offline before logout**: the app can wipe local UI/storage, yet must never claim the server session/refresh token was revoked. Once online, reconcile per policy without rendering stale private data.
- **Logout response lost after server cleanup**: server revoked the session, yet browser missed 204/Set-Cookie/Clear-Site-Data. UI must stay safe, allow idempotent retry, and clear cached data.

Also test **Redis/session-store outages**, in-flight requests returning 200 post-logout, and offline service worker responses.

## 17. Layer-by-Layer Logout Troubleshooting

### 17.1. Symptom Table

| Symptom | Layer to check | Fix |
| --- | --- | --- |
| **Clicked logout yet old session still accesses APIs.** | LogoutFilter/LogoutWebFilter, session repository, SecurityContext. | Verify POST /logout hits the right chain, invalidates, and updates shared store. |
| **UI shows login yet refreshing auto-logs back in.** | Remember-me, refresh token, or IdP SSO auto-login. | Revoke corresponding credentials; separate local vs SSO logout. |
| **Cookie deleted yet server still accepts old ID.** | Session invalidation and session store. | Invalidate server session, not merely Set-Cookie expiration. |
| **JSESSIONID still appears after logout.** | Cookie Path/Domain, cookie name, and new anonymous session. | Check Cookie/Set-Cookie and whether the old ID still grants access. |
| **Two same-named cookies remain.** | Cookie scope by Path/Domain. | Expire each app-owned cookie accurately; eliminate overlapping names/paths. |
| **Logout form POST returns 403.** | CsrfFilter/CsrfWebFilter or session cookie. | Supply session-matched CSRF token; keep POST; never disable CSRF. |
| **GET /logout logs out automatically.** | Logout matcher and unsafe GET semantics. | Move mutation to CSRF-protected POST; keep GET confirmation-only if needed. |
| **SPA fetch gets 302 yet doesn't go to login.** | fetch vs navigation. | Return 204 + client routing, or handle UI redirects explicitly. |
| **SPA logout throws CORS error.** | OPTIONS preflight, actual response, gateway. | Set CORS allowlist + credentials; never open wildcards improperly. |
| **Pressing Back after logout shows profile.** | BFCache/DOM/HTTP cache. | Verify server rejects new requests; revalidate on `pageshow` and hide UI. |
| **Reloading offline after logout shows old data.** | Service worker + Cache Storage. | Never cache private data; wipe owned caches; test offline. |
| **Tab B still shows orders after Tab A logs out.** | Memory state, multi-tab messaging. | BroadcastChannel + route revalidation + drop stale data. |
| **Tab B API fails 401 post-logout yet renders data.** | In-memory query cache. | Reset caches, handle 401, and check auth generation. |
| **Clear-Site-Data appears in Network yet localStorage stays.** | Browser support, origin, HTTPS context, shared apps. | Verify browser support and keep JS cleanup fallbacks over HTTPS. |
| **Clear-Site-Data wipes another app's settings.** | Origin/shared-domain scope. | Scope directives and app-owned keys; avoid blanket storage wipes. |
| **Logging out one app drops sibling subdomains' logins.** | Clear-Site-Data `"cookies"` / Domain cookies. | Assess registrable-domain blast radius and shared SSO cookies. |
| **Logged out of app yet re-enters without password.** | Active IdP SSO session. | Add RP-Initiated Logout if policy requires and provider supports it. |
| **Logged out at IdP yet App B still shows data.** | Separate RP sessions lacking back-channel revocation. | Wire logout protocols/registries and browser revalidation. |
| **Old JWT still calls APIs post-logout.** | Stateless bearer validator lacking revocation. | Tune access TTLs, revocation registries, or introspection per policy. |
| **Refresh token still works.** | Refresh rotation/store unrevoked. | Revoke token/family server-side; test refresh endpoint. |
| **Re-login after logout gets 403 CSRF.** | Stale CSRF token in SPA/DOM. | Fetch fresh token from the new session. |
| **Spring Session logout works inconsistently.** | Shared store/cluster consistency/chain mismatch. | Check repository across all nodes, TTLs, and cookies. |
| **API chain stays authenticated after web chain logout.** | Multiple SecurityFilterChains and bearer tokens. | Audit each auth mechanism and chain independently. |
| **Old request returns 200 after logout.** | In-flight request passed auth pre-invalidation. | Check timing; discard response in UI and consider commit-time checks. |
| **Logout response lost to network timeout.** | Client unsure whether server revoked session. | Hide local UI, mark unconfirmed, allow idempotent retry. |
| **Browser still has downloads/screenshots.** | Copies outside web-app control. | Cannot erase reliably; use device/privacy policies. |
| **History holds reset-token URL.** | Secret URL/referrer/history. | Keep secrets out of URLs; harden Referrer-Policy and reset flows. |
| **CSRF/SSO callback blocked after logout tweaks.** | Matchers/chains/protocol rules. | Keep CSRF on unsafe app actions; narrow exemptions strictly to protocol endpoints. |
| **Logout redirects to external site.** | Unvalidated `returnTo`/Referer/Host. | Use fixed routes/allowlists; check proxy headers. |
| **JavaScript cannot delete HttpOnly cookie.** | Browser cookie access rules. | Server Set-Cookie expiration plus server invalidation. |

### 17.2. Step-by-Step Debugging Order for Failed Logouts

1. Identify the **auth mechanism**: session cookie, remember-me, bearer JWT, opaque token, SSO, or hybrid.
2. Identify the **URL/method/security chain** handling logout.
3. Check **CSRF/CORS/preflight** if requests never reach the logout handler.
4. Confirm **status, Set-Cookie, Cache-Control, and Clear-Site-Data** in Network.
5. Verify the logout handler cleared SecurityContext and invalidated **the right session store**.
6. Send a **fresh request carrying the old credential** to a protected endpoint and inspect status/body.
7. If still accepted, trace remember-me/refresh/bearer filters or session-replication caches.
8. Inspect **browser cookies** for name/Path/Domain/Secure/SameSite and fresh anonymous sessions.
9. Inspect DOM, SPA stores, localStorage, sessionStorage, IndexedDB, Cache Storage, and service workers.
10. Test Back/Forward, BFCache, offline mode, and multiple tabs.
11. If using an IdP, separate local logout from IdP/front-channel/back-channel logout and token revocation.
12. Test concurrent/race requests and account switches.
13. Audit security headers, proxies, and redirect rules; never broaden CORS or disable CSRF to mask symptoms.
14. Document **server completion**, **origin cleanup**, and **unverified/un-revocable scopes** separately.

### 17.3. Checking HTTP Headers on Protected Pages

Reference header set for sensitive content:

~~~http
Cache-Control: no-store
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Strict-Transport-Security: max-age=31536000
~~~

This is an **illustrative policy**, not a universal template. CSP must permit legitimate scripts/assets/SSO flows and sit on **the protected HTML document**, not only JSON APIs. HSTS applies only to eligible HTTPS hosts; audit every subdomain before enabling `includeSubDomains`.

**No single header guarantees logout**. `Cache-Control` curbs HTTP caching; CSP curbs XSS/clickjacking; HSTS secures transport without destroying sessions or wiping JS memory.

### 17.4. HTTP Firewalls Are Not Logout Engines

Spring Security's HTTP firewall rejects abnormal URLs, methods, and paths — it does not revoke sessions or tokens. If proxy rewriting produces varied logout paths, align canonical paths and matchers rather than relaxing StrictHttpFirewall to accept abnormally encoded GET `/logout`.

### 17.5. User Messages Must State the Exact Scope

Appropriate messages:

| Actual state | Appropriate message |
| --- | --- |
| Server invalidated current session. | "Signed out of this session." |
| Local cleanup finished; server unconfirmed due to network loss. | "Data on this device has been hidden, though sign-out could not be confirmed with the server." |
| Global device revocation succeeded per policy. | "Selected active sessions have been revoked." |
| IdP logout initiated; callback not yet confirmed. | "Completing sign-out with your identity provider." |
| Offline cached artifacts may persist. | "Downloaded or offline-saved items may still remain on this device." |

Avoid saying **"All of your data has been wiped from this device"** when the app cannot inspect screenshots, downloads, password managers, browser history, or other apps.

## 18. Case Studies: Server Logout and Browser Traces

### Scenario A — Is Switching UI to Login Enough?

An SPA clears its `isLoggedIn` flag and navigates to `/login` without sending POST `/logout`. A subsequent request with the old cookie still fetches account data. Is this a valid logout?

**Answer:** No. That is **client-side-only UI state**. Server sessions/credentials remain active. Invalidate sessions or revoke credentials on the server and verify with a protected GET after logout.

### Scenario B — Deleting Only the Cookie

A developer deletes `JSESSIONID` in JavaScript without invalidating HttpSession. Someone holding a copied session ID keeps calling APIs. Why?

**Answer:** Browser cookie deletion does not revoke server sessions. Run **SecurityContextLogoutHandler/session invalidation** on the backend; furthermore, JavaScript cannot read or delete HttpOnly cookies normally.

### Scenario C — HttpSession Invalidated, Cookie Still Visible

After POST `/logout`, DevTools still shows `JSESSIONID`. A developer assumes the session wasn't destroyed. Correct?

**Answer:** Not conclusive. A cookie may linger from mismatched Path/Domain or because `GET /login` created a **fresh anonymous session**. Send a **new request with the old session ID** to a protected endpoint: if rejected, server invalidation succeeded.

### Scenario D — Same Cookie Name on Two Paths

The browser holds `JSESSIONID` on `Path=/` and `Path=/app`. Logout expires only `Path=/`. Visiting `/app` still sends the second cookie. How to fix?

**Answer:** Clean up the **exact cookie name and Path/Domain scope** actually used, eliminate overlapping cookie configs, and always invalidate sessions server-side since cookie expiration never replaces revocation.

### Scenario E — Logout via GET

An app binds session invalidation to GET `/logout` and skips CSRF because GET "doesn't change data." Any issue?

**Answer:** Yes. Logout mutates authentication state; GET must remain safe. Links, prefetches, or external sites can trigger GET logouts. Use **POST `/logout` with a CSRF token** in cookie/session apps.

### Scenario F — POST Logout Returns 403

A user clicks sign out and the backend returns 403. The team suggests disabling CSRF. Right approach?

**Answer:** Verify the CSRF token/header/field, session cookie, and matcher; supply a valid token on POST. **Never disable CSRF** simply because the UI omitted the token or the session changed.

### Scenario G — 204 Logout Yet SPA Still Displays Dashboard

The server returns 204 and rejects the old session, yet the tab's React store and DOM still display user data. Where is the bug?

**Answer:** **Client cleanup/UI lifecycle**. Clear stores, query caches, sensitive DOM, and pending requests, and navigate away. Server revocation never clears JavaScript memory automatically.

### Scenario H — Back Button Shows Profile

After logout, pressing Back flashes the profile page, while a fresh `GET /api/me` returns 401. Is the session necessarily alive?

**Answer:** No. **BFCache or in-memory snapshots** can display cached UI without hitting the server. Apply `Cache-Control` on sensitive responses, revalidate on `pageshow`/`visibilitychange`, and mask private views until verified.

### Scenario I — Does no-store Clear IndexedDB?

The backend sets `Cache-Control: no-store` on `/api/orders`, yet the PWA persisted orders into IndexedDB. After logout, orders remain. Why?

**Answer:** HTTP cache policies never wipe **IndexedDB** written by app code. Avoid storing user data offline unnecessarily, or wipe it by schema/namespace on logout and account switching.

### Scenario J — Service Worker Serves Profile Offline

The server already logged out, yet switching the browser Offline and opening `/app/account` shows a cached profile from the service worker. Did Spring Security skip authorization?

**Answer:** Not directly. The browser **never sent a request to the server** while the service worker served offline cache. Avoid caching private responses, clear service-worker-owned user caches on logout, and test offline mode.

### Scenario K — localStorage.clear() Wipes Sibling App Data

Two apps share an origin at `/app-a` and `/app-b`. App A calls `localStorage.clear()` on logout, erasing App B's preferences. Necessary?

**Answer:** Usually no. `localStorage` is scoped by **origin**, not path. Delete only **app-owned namespaced keys** or isolate origins when needed instead of wiping shared storage.

### Scenario L — IndexedDB Delete Gets Blocked

Tab A holds an offline DB open; Tab B logs out, calls `indexedDB.deleteDatabase`, and receives `onblocked`. Can it report "all offline data wiped"?

**Answer:** No. Close DB connections across tabs/workers, coordinate cleanup, and check completion. Until finished, the UI must not claim complete deletion.

### Scenario M — Clear-Site-Data Logs Out Multiple Subdomains

App A emits `Clear-Site-Data: "cookies"` on logout; users lose their SSO cookie for App B on the same parent domain. Why?

**Answer:** Supporting browsers can apply the `cookies` directive across the **registrable domain/subdomains**. Evaluate blast radius; consider expiring only app-owned cookies and using narrower directives.

### Scenario N — Browser Ignores Clear-Site-Data

An API sends `"storage"`, and the team assumes every browser wiped `localStorage`/IndexedDB. One browser ignores the directive, leaving data intact. What to do?

**Answer:** Never depend solely on a header with varying browser support. **Run explicit app-owned client cleanup** and test across target browsers; state limitations honestly where guarantees don't hold.

### Scenario O — Tab A Logs Out, Tab B Doesn't Know

Tab A logs out and wipes storage, yet Tab B keeps rendering account A while new API calls fail. What is missing?

**Answer:** **BroadcastChannel or same-origin synchronization**, route guards, `pageshow`/`visibilitychange` revalidation, and state resets in Tab B. Losing a cookie never wipes another tab's DOM automatically.

### Scenario P — Stale Response Arrives After Logout

Tab A logs out; afterward a pre-logout `GET /api/orders` finishes with 200 and updates the store, bringing data back. Best defense?

**Answer:** Abort pending requests and check an **auth generation/session version** before applying responses. Callbacks may update UI only when matching the active generation and authenticated client state.

### Scenario Q — Browser Offline When User Clicks Logout

An app wipes local UI and `localStorage`, yet POST `/logout` never reaches the server. The UI displays "Signed out everywhere." Accurate?

**Answer:** No. That is **unconfirmed local logout**. Hide private UI immediately, flag revocation pending, and retry/reconcile once online without making false global-logout claims.

### Scenario R — Remember-Me Signs Back In Automatically

A user logs out and HttpSession is destroyed; visiting a protected route still grants Authentication without a password prompt. Likely causes?

**Answer:** An unrevoked **remember-me persistent cookie/token** or an active SSO/refresh flow. Inspect authentication filters and repositories, cleaning up the exact credential per policy.

### Scenario S — Refresh Token Stays Valid

An SPA clears in-memory access tokens and the backend invalidates the web session, yet an HttpOnly refresh token stays valid and `/refresh` mints a new access token. What was missed?

**Answer:** **Revoking the refresh token/token family** and expiring its cookie with exact scope. Invalidating HttpSession does not automatically stop another token-issuance flow.

### Scenario T — Issued JWT Access Token Still Calls APIs

A user logs out and deletes the JWT from `localStorage`, yet a copied token still works until `exp`. Can this match expected architecture?

**Answer:** Yes, if resource servers validate JWTs offline **without revocation checks**. Document that limitation accurately, or add a denylist/reference/introspection/version check alongside short access lifetimes and refresh revocation per threat model.

### Scenario U — Local Logout Followed by Instant IdP Re-Login

App logout succeeds; reopening the app redirects to OIDC IdP and signs right back in without a password. Did local logout fail?

**Answer:** Not necessarily. The **IdP SSO session stayed active**. If IdP logout is required, implement OIDC RP-Initiated Logout or equivalent protocol, validate redirects, and understand provider constraints.

### Scenario V — Unsigned JSON Back-Channel Logout

A public endpoint accepts POST JSON containing `userId` and wipes all matching sessions without verifying signatures, issuer, or audience. Safe?

**Answer:** No. Back-channel logout is a **server-to-server protocol requiring cryptographic token verification** and policy-driven `sid`/`sub` mapping; unauthenticated JSON becomes a logout DoS vector.

### Scenario W — Multi-Node Spring Session

Logout hits Node A, yet the next request to Node B still sees an authenticated SecurityContext. What to inspect?

**Answer:** Shared session store/repository, replication consistency, stale local caches, cookie resolvers, and security chains. All nodes must reject the invalidated session per policy, not just Node A.

### Scenario X — Two Users Alternating on One Browser

User A logs out and User B logs in, yet Cache Storage or React Query serves A's orders to B. Impact and fix?

**Answer:** **Client-side cross-account data exposure**. Partition or avoid caching user-specific responses, wipe stores/IndexedDB/service-worker caches on logout and principal changes, and always enforce backend authorization.

### Scenario Y — App Wants to Erase Password Managers and Screenshots

A developer promises the website can erase every saved browser password, download, clipboard entry, and user screenshot on logout. Feasible?

**Answer:** Impossible to guarantee from a web app. Web logout governs server credentials and partial origin-owned browser data; off-origin or OS-level copies require **device-level controls and policies**.

### Scenario Z — Logout Test Only Checks Status 204

QA asserts `POST /logout` returns 204 and marks logout complete. What critical checks are missing?

**Answer:** Re-sending requests with **old credentials/session IDs**, testing remember-me/refresh/JWTs, multi-node session stores, scoped cookie expiration, localStorage/IndexedDB/Cache Storage, offline service workers, Back/BFCache, multi-tab sync, in-flight races, and IdP logout per product scope. **An HTTP 204 status never proves everything was revoked and wiped.**

## 19. Pre-Release Logout Implementation Checklist

### 19.1. Logout Scope and Contract

- [ ] Product docs distinguish **current-session logout**, **all-device logout**, **IdP logout**, and **browser-data cleanup**.
- [ ] Explicitly define which credentials revoke: server session, remember-me, refresh, access token, device sessions.
- [ ] Never promise instant global JWT invalidation without revocation-state checking.
- [ ] Never promise web logout wipes browser history, downloads, password managers, clipboard, or screenshots.
- [ ] UI distinguishes **server-confirmed logout** from **local cleanup with unconfirmed server revocation**.
- [ ] Logout defines a clear HTML 302/303 or SPA 204/JSON response contract.
- [ ] Post-logout redirects use safe fixed paths/allowlists, never arbitrary `returnTo`/Referer/Host.
- [ ] Logout retries/idempotency never mint a new authenticated session.
- [ ] Mandatory revocation steps define error policies when stores/IdPs are unavailable.
- [ ] Async/global logout events never report complete before verified per policy.

### 19.2. Spring Security Servlet

- [ ] Uses **LogoutFilter** and LogoutHandler chains in the right security chain.
- [ ] POST /logout requires a valid CSRF token in cookie/session models.
- [ ] GET /logout never runs unprotected mutating logout.
- [ ] **SecurityContextLogoutHandler** clears context and invalidates sessions as required.
- [ ] **CsrfLogoutHandler** / repository lifecycle is properly wired.
- [ ] Remember-me logout handlers and persistent token repositories are handled if used.
- [ ] Custom LogoutHandlers revoke app credentials strictly for the verified user/device.
- [ ] Custom token revocation never trusts arbitrary `deviceId`/`userId` from request bodies.
- [ ] LogoutSuccessHandler neither skips cleanup nor grants new permissions.
- [ ] `deleteCookies` / `Set-Cookie` expirations match exact name/Path/Domain.
- [ ] Multiple SecurityFilterChains do not route logout into the wrong chain.
- [ ] Post-logout login page is public and issues fresh CSRF tokens when needed.
- [ ] CSRF is never disabled site-wide just to make POST /logout pass.
- [ ] Bearer-token APIs enforce dedicated revocation rather than assuming form logout covers them.

### 19.3. Spring Security Reactive/WebFlux

- [ ] Uses **LogoutWebFilter/ServerLogoutHandler/ServerLogoutSuccessHandler**; never mixes Servlet APIs.
- [ ] Reactive SecurityContext clears from the appropriate repository.
- [ ] WebSession invalidates when policy demands, verified on subsequent requests.
- [ ] ServerLogoutHandlers return clean `Mono<Void>` without `block()` or manual `subscribe()`.
- [ ] Custom `logoutHandler` setups retain all required default cleanup tasks.
- [ ] WebFlux CSRF protects POST logout against the real matcher and token repository.
- [ ] WebSession cookies have exact name/scope (not assuming JSESSIONID).
- [ ] CookieWebSessionIdResolver sets proper Secure/HttpOnly/SameSite/Path.
- [ ] 204/redirect logout responses are verified via WebTestClient and browsers.
- [ ] Reactive token APIs revoke bearer/refresh credentials via dedicated mechanisms.
- [ ] Distributed WebSession stores invalidate cleanly across instances.
- [ ] Reactive Redis/clients never block the event loop during revocation.

### 19.4. Cookies and Authentication Credentials

- [ ] Protected GETs using the old session ID fail post-logout.
- [ ] Cookie expirations match **name/Path/Domain**, not name alone.
- [ ] `__Host-` cookies use Secure, Path=/, and no Domain.
- [ ] Session cookies match HTTPS, CSRF, and browser Secure/HttpOnly/SameSite rules.
- [ ] Never rely solely on `document.cookie` to delete HttpOnly credentials.
- [ ] Same-named cookies on different Paths/Domains are inventoried and cleared properly.
- [ ] Cookies on IdPs/other hosts are not assumed cleared by local app logout.
- [ ] Fresh post-logout anonymous sessions are not confused with lingering authenticated sessions.
- [ ] Remember-me cookies/repositories never unintentionally re-authenticate users.
- [ ] Current refresh tokens/families are revoked per scope and rotation rules.
- [ ] JWT access tokens document exact TTL/revocation semantics without overstating guarantees.
- [ ] Global logout targets strictly sessions/devices tied to the verified principal.
- [ ] Cookie/Authorization/Set-Cookie headers are never logged raw in audits.
- [ ] Session fixation protection and CSRF token rotation work cleanly on the next login.

### 19.5. Browser Storage, Offline, and UI

- [ ] Logout clears sensitive DOM and authenticated in-memory stores immediately on click.
- [ ] Query/GraphQL/Redux/Pinia caches holding user data reset cleanly.
- [ ] Pending requests cancel or drop results whenever `authGeneration` changes.
- [ ] App-owned `localStorage` keys delete cleanly without blanket-clearing shared origins.
- [ ] Per-tab `sessionStorage` keys delete cleanly without assuming sibling tabs auto-clear.
- [ ] User data in IndexedDB clears/partitions properly with connections closed when needed.
- [ ] `indexedDB.deleteDatabase` handles `onblocked` and errors without faking success.
- [ ] Cache Storage holding user-specific responses deletes by namespace.
- [ ] Service workers never serve stale private API/HTML offline post-logout.
- [ ] Sensitive responses are never cached when offline access is prohibited.
- [ ] Accounts for browser tab suspension and BFCache restoration.
- [ ] Uses `pageshow`/`visibilitychange` revalidation and hides private views until verified.
- [ ] Back button never enables resource access with a revoked session.
- [ ] User B signing in after User A on the same browser never sees A's cached data.
- [ ] Never authorize APIs using a client `isAuthenticated` flag.
- [ ] Downloads, screenshots, clipboard, and password managers are documented outside reliable web-app erasure.
- [ ] Browser history/queries contain no secrets in login/logout/recovery URLs.

### 19.6. Clear-Site-Data, Caching, and Security Headers

- [ ] Sensitive protected HTML/API responses include **`Cache-Control: no-store`** per policy.
- [ ] Distinguish `no-store` from `private` and `no-cache`, knowing it doesn't guarantee wiping BFCache.
- [ ] Clear-Site-Data is deployed with verified browser support and blast radius.
- [ ] Clear-Site-Data `"cookies"` is assessed for impact on sibling subdomains and SSO.
- [ ] Clear-Site-Data `"storage"` does not wipe sibling apps sharing the same origin.
- [ ] Site-data clearing headers emit strictly on **real logout responses**, not arbitrarily on every 401/403.
- [ ] Storage cleanup is verified directly in browsers rather than assuming header presence suffices.
- [ ] Client script cleanup fallbacks exist for browsers ignoring Clear-Site-Data.
- [ ] HTTPS/HSTS scope is valid; enable `includeSubDomains` only after full subdomain audit.
- [ ] Frontend HTML CSP curbs XSS/clickjacking without being mistaken for a logout mechanism.
- [ ] Cross-origin SPA CORS allowlists handle OPTIONS and actual responses alongside cookies cleanly.
- [ ] HTTP firewalls/matchers reject malformed logout URLs rather than relaxing rules to mask bugs.
- [ ] Referrer-Policy minimizes sensitive URL leakage; keep tokens out of Location.
- [ ] Shared CDNs/reverse proxies never cache personalized responses unintentionally.

### 19.7. Multi-Tab, SSO, and Concurrency

- [ ] BroadcastChannel or equivalent notifies sibling same-origin tabs on logout.
- [ ] Suspended/closed tabs revalidate on reopen/focus.
- [ ] Cross-origin tabs are not assumed to receive another origin's BroadcastChannel.
- [ ] Broadcast/logout messages never carry raw tokens or session IDs.
- [ ] Cross-origin `postMessage` checks `event.origin` and `targetOrigin` strictly.
- [ ] SSO/IdP sessions are clearly distinguished from local Spring sessions.
- [ ] OIDC RP-Initiated Logout uses provider-registered post-logout URIs.
- [ ] Front-channel logout is tested against browser third-party cookie restrictions.
- [ ] Back-channel logout tokens verify signature, issuer, audience, timestamps, events, and `sid`/`sub` per protocol.
- [ ] Back-channel endpoints never trust Origin/CORS or unverified `userId` JSON alone.
- [ ] Global revocation/device logout synchronizes via shared repositories.
- [ ] In-flight post-logout requests are analyzed without promising retroactive cancellation of running work.
- [ ] Late responses and concurrent `Set-Cookie` headers are tested against UI rehydration.
- [ ] Spring Session/Redis failovers, replication, and multi-chain auth are tested.
- [ ] Network timeouts during logout yield **unconfirmed** status rather than false global-success notices.

### 19.8. Testing and Operations

- [ ] MockMvc verifies POST logout with CSRF, session invalidation, and success redirect/status.
- [ ] MockMvc verifies missing/invalid CSRF on POST logout is rejected per policy.
- [ ] HTTP integration tests using a cookie jar prove old session IDs are rejected.
- [ ] WebTestClient verifies Reactive logout success and WebSession lifecycle.
- [ ] Verify remember-me does not auto-relogin post-logout when policy revokes it.
- [ ] Verify old refresh tokens fail and unexpired JWTs behave per revocation contract.
- [ ] Multi-instance tests confirm shared store/session repository propagation.
- [ ] Browser tests verify Back/BFCache via `pageshow.persisted` and fresh protected GETs.
- [ ] Offline tests inspect IndexedDB, Cache Storage, and service workers.
- [ ] Storage cleanup is tested on browsers lacking Clear-Site-Data support.
- [ ] Multi-tab and A→B account-switch tests confirm zero offline User A data leakage.
- [ ] Race tests confirm a late pre-logout 200 GET never re-renders private UI.
- [ ] Cross-origin logout tests verify CORS preflight and actual responses.
- [ ] Verify cookie name/Path/Domain, HttpOnly, SameSite, and Set-Cookie expiration.
- [ ] Test network failures before/after POST logout alongside retries and partial revocation.
- [ ] Test IdP logout/back-channel flows when SSO is enabled.
- [ ] Audits distinguish logout requested, server success, client cleanup, and global revocation completed.
- [ ] Logs/metrics exclude passwords, bearer/refresh tokens, session IDs, and out-of-scope PII.

## 20. Summary

1. **Secure logout is not merely changing UI or deleting cookies.** The server must terminate active credentials per policy, and the browser must clean up app-controlled copies of data.
2. **HttpSession/WebSession invalidation** and SecurityContext cleanup block future use of old sessions; verify with a **protected GET using old credentials**, not just HTTP 204/302.
3. **CSRF remains critical on POST /logout** in cookie/session apps. Never switch to unsafe GET or disable CSRF just to dodge 403s.
4. In **Servlet**, use LogoutFilter/LogoutHandlers/LogoutSuccessHandler with proper session invalidation, CSRF, remember-me, and cookie cleanup.
5. In **Reactive/WebFlux**, use LogoutWebFilter/ServerLogoutHandler/ServerLogoutSuccessHandler, asynchronous WebSession invalidation, and the right security chain.
6. **Cookie expiration must match name/Path/Domain**; JavaScript cannot replace server logout and cannot directly delete HttpOnly cookies.
7. **JWT access tokens, refresh tokens, remember-me, and IdP sessions** have separate lifecycles; server session logout does not revoke them all automatically.
8. **Browsers retain many data copies** across DOM/memory, localStorage/sessionStorage, IndexedDB, Cache Storage, service workers, HTTP caches, and BFCache. Logout does not erase these automatically.
9. **`Cache-Control: no-store`** is essential on many sensitive responses, yet never promises wiping BFCache, history, downloads, or screenshots.
10. **Clear-Site-Data** helps in supporting browsers, yet requires evaluating domain/origin blast radius, SSO, and shared-storage apps, paired with JS cleanup fallbacks.
11. **Multi-tab sync and generation-guarding stale responses** stop User A's data from reappearing after logout/account switches, while backend authorization stays decisive.
12. **OIDC/SSO logout is a dedicated protocol** requiring checks on logout URIs, token validation, back-channel security, and IdP session scope.
13. **Concurrent requests** may pass authentication before logout; never promise in-flight transactions roll back without explicit mechanisms.
14. **Network-failed logouts** must hide local data and warn that server confirmation failed rather than falsely claiming all sessions were revoked.
15. **Comprehensive testing** spans Servlet, WebFlux, cookie jars, browser Back/BFCache, offline PWAs, multi-tab sync, SSO, token revocation, and shared session stores.

## Guiding References

When applying these practices, consult the **Spring Security Reference and API docs matching your project version**, along with current browser docs on Clear-Site-Data and BFCache:

- [Spring Security Reference — Servlet Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Reference — Reactive Logout](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html)
- [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security Reference — OIDC Logout](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/logout.html)
- [MDN — Clear-Site-Data](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data)
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control)
- [MDN — Back/forward cache](https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/Back-forward-cache)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)

**Closing principle:** Logout can only be reported complete within **verified scopes**: the server rejects old credentials, the app cleans browser data under its control, and any sessions, tokens, or IdP state outside that scope are handled or communicated clearly. No single button or HTTP header can erase every copy of data that has already left the server.
