# Third-party cookie policies and testing cookie transmission

> **Chapter:** Sessions and cookies  
> **Scope:** Authentication and CSRF cookies in Spring Security **Servlet** and **Reactive WebFlux**; SSO/OIDC journeys, iframes, embedded widgets, SPAs calling cross-site APIs, and browser-specific restrictions across Chromium, Firefox, and Safari.  
> **Objective:** Explain why `SameSite=None; Secure` still does not guarantee a cookie is sent; distinguish *first-party*, *third-party*, blocked cookies, and *partitioned cookies*; evaluate `Partitioned`/CHIPS, the Storage Access API, and architectures avoiding third-party cookies; write both HTTP and browser E2E tests proving whether a real request **carries or lacks the cookie** without leaking session IDs.

The `SPRING_SECURITY_HTTP_PROTECTION` module teaches Spring Security's HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session/cookie management for both Servlet and Reactive. This lesson connects Spring configuration to **real browser behavior**: an application may emit a completely valid cookie, yet an iframe or cross-site request **still fails to receive the session** due to anti-tracking policies and storage partitioning.

**Core message:** a valid `Set-Cookie` **does not prove** the cookie was stored; a stored cookie **does not prove** it will be sent on the request under test; a sent cookie **does not prove** the request is authenticated or authorized to perform the action.

## 1. Context: first-party, third-party, and cross-site

A **first-party context** occurs when the user directly visits a website in a top-level tab/page, such as `https://shop-one.test`. A **third-party context** occurs when that website loads resources/pages from another site, such as an iframe `https://widget.vendor.test` inside `shop-one.test`.

```mermaid
flowchart TD
    A["Top-level tab: https://shop-one.test"] --> B["Content of shop-one.test: first-party"]
    A --> C["iframe: https://widget.vendor.test"]
    A --> D["fetch/img/script: https://widget.vendor.test"]
    C --> E["Third-party context for vendor.test"]
    D --> E
    F["Top-level tab: https://widget.vendor.test"] --> G["Vendor is now first-party"]
```

A service can be **first-party when opened directly** yet **third-party when embedded**. This matters for login:

- While the user **has `widget.vendor.test` open in a tab**, vendor cookies can behave as first-party cookies.
- That exact same cookie, when the vendor is embedded under `shop-one.test`, may be **blocked** or **partitioned**.
- An OAuth2/OIDC redirect via **top-level navigation** from an IdP back to the app is a **cross-site navigation**, yet the callback app becomes the **top-level site**, **not** a third-party iframe. Cookie `SameSite=Lax/Strict` issues on callbacks **differ** from third-party cookie blocking inside iframes.

### 1.1. Site differs from origin

**Origin** is scheme + hostname + port. **Site** in modern calculations is normally scheme + registrable domain (based on the Public Suffix List). Therefore:

| Open page | Request target | Cross-origin? | Cross-site? |
| --- | --- | --- | --- |
| `https://app.example.test` | `https://app.example.test/api` | No | No |
| `https://app.example.test` | `https://api.example.test/me` | **Yes** | Usually **no** |
| `https://app.example.test` | `http://app.example.test/me` | **Yes** | Possibly **yes**, due to schemeful same-site |
| `https://shop-one.test` | `https://widget.vendor.test/frame` | **Yes** | **Yes** |
| `https://shop-two.test` | `https://widget.vendor.test/frame` | **Yes** | **Yes** |

An SPA calling an API on a **different subdomain of the same site** does not become a "third-party cookie" in the same sense as an iframe from an unrelated site. CORS is still required for cross-origin, yet do not switch to `SameSite=None` merely because two hostnames differ.

### 1.2. Basic headers

```http
# Response from widget.vendor.test when embedded under shop-one.test:
HTTP/1.1 200 OK
Set-Cookie: __Host-widget_session=opaque-test; Path=/; Secure; HttpOnly; SameSite=None

# A browser allowing third-party cookies may send:
GET /frame HTTP/1.1
Host: widget.vendor.test
Cookie: __Host-widget_session=opaque-test

# A browser BLOCKING third-party cookies may send the same request
# WITHOUT a Cookie header containing widget_session.
```

`SameSite=None` only asks **not to block due to SameSite rules** in cross-site contexts; it **does not override** browser policies blocking third-party cookies. `Secure` requires HTTPS; `HttpOnly` prevents JavaScript from reading the cookie while the browser can still send it automatically when all conditions permit.

## 2. Decision model: why isn't the cookie sent?

Browsers evaluate multiple layers:

```mermaid
flowchart TD
    A["Set-Cookie response"] --> B{"Does browser accept Set-Cookie?"}
    B -- "No: None missing Secure, bad prefix, bad Domain..." --> X["Cookie is not stored"]
    B -- "Yes" --> C["Cookie jar: unpartitioned or partitioned"]
    C --> D{"Does target request match host/Domain, Path, Secure, expiry?"}
    D -- "No" --> Y["Cookie is not selected"]
    D -- "Yes" --> E{"SameSite/third-party policy, top-level partition key?"}
    E -- "Block" --> Z["Request does not carry that cookie"]
    E -- "Allow / matching partition" --> F["Request Cookie: name=value"]
    F --> G["Server checks session ID, Authentication, CSRF, authorization"]
```

**Distinguish four states when diagnosing:**

1. **Rejected when set** (*rejected Set-Cookie*): e.g., `SameSite=None` without `Secure`, `__Host-` with `Domain`, setting a cookie on a public suffix, or from a disallowed hostname.
2. **Stored yet blocked when sending** (*blocked sending*): browser blocks third-party cookies, `SameSite=Lax` inside a cross-site iframe, mismatched `Path`/`Domain`, or a plain HTTP request with a `Secure` cookie.
3. **Stored in a different partition** (*partition mismatch*): vendor's cookie under `shop-one.test` is not the same session as vendor's cookie under `shop-two.test`.
4. **Sent yet unauthenticated**: session ID expired in Redis/container, Spring Security failed to load `SecurityContext`, or CSRF/authorization rejected the request.

Misdiagnosing the state leads to dangerous "fixes": disabling CSRF to deal with a blocked cookie, widening `Domain` org-wide when actually hitting partitioning, or enabling `SameSite=None` while the browser blocks third-party cookies.

## 3. SameSite and third-party blocking are two distinct filters

| Cookie policy | Same-site request | Cross-site top-level GET | Cross-site iframe/fetch | If browser blocks unpartitioned third-party cookies |
| --- | --- | --- | --- | --- |
| `SameSite=Strict` | May be sent | Not sent | Not sent | Still not sent in third-party context |
| Explicit `SameSite=Lax` | May be sent | **May be sent** on safe top-level navigation | Not sent | Still not sent in third-party context |
| `SameSite=None; Secure` | May be sent | May be sent | **May be sent** | **May still be blocked** if cookie is unpartitioned |
| `SameSite=None; Secure; Partitioned` | May be sent in matching partition | Per active partition | **May be sent in top-level site's partition** | May be allowed under policies supporting partitioned cookies |

"May be sent" still depends on `Domain`, `Path`, HTTPS, cookie age, privacy policies, user settings, and browser/version.

**Lax-by-default ≠ explicit Lax.** When `SameSite` is omitted, some browsers apply Lax with a short grace exception for top-level cross-site POSTs on newly set cookies (e.g., roughly two minutes). Never build SSO/callback journeys on top of that exception; declare `SameSite` explicitly and test real HTTP methods.

### 3.1. Distinguish OAuth2 GET redirects from iframes

```text
A. Top-level GET callback:
   User tab: IdP -> HTTP 302 -> https://app.example.test/login/oauth2/code/demo
   RP's Lax cookie can be sent on a cross-site top-level GET.
   This is NOT a third-party iframe of the app inside the IdP page.

B. Third-party iframe:
   Top-level: https://shop-one.test
   Iframe:    https://idp.identity.test/silent-check
   IdP's cookie, even None;Secure, may be blocked or partitioned.

C. Cross-site form_post:
   Top-level navigation from IdP POSTing to RP callback.
   RP's ordinary Lax cookie is NOT sent on a cross-site POST.
   This is a SameSite + callback-method issue, not necessarily
   the browser blocking third-party cookies in iframes.
```

**When implementing SSO:** never claim "Chrome/Safari blocked third-party cookies so the OAuth2 GET redirect failed" without inspecting the request. For OAuth2 authorization code GET redirects, the culprit is more likely `SameSite=Strict`, cookie `Path`/`Domain`, `state` mismatch, callback URL, proxy, or session store; third-party cookie blocking primarily breaks **iframe silent auth, embedded IdPs, and front-channel logout**.

## 4. Browser policies: do not hardcode one conclusion for all browsers

These policies evolve across versions, user settings, privacy modes, enterprise profiles, and extensions. The table below summarizes **trends/policies per documentation checked in November 2026**, not a guarantee for every user-agent:

| Browser/family | Policy to know | How to verify when testing |
| --- | --- | --- |
| **Safari/WebKit** | Intelligent Tracking Prevention (ITP) blocks **unpartitioned third-party cookies by default**; Storage Access API available for granted cases; includes additional tracking/bounce mitigations. | Test real Safari/WebKit with "Prevent Cross-Site Tracking" at target settings; inspect storage access + request cookies. |
| **Firefox** | Enhanced Tracking Protection/Total Cookie Protection **partitions cookies/state by top-level site** by default and blocks certain trackers; conditional exceptions/Storage Access API. | Test Firefox normal/private and ETP policies; inspect partitioned jars in DevTools. |
| **Chrome/Chromium** | In regular mode, behavior **depends on user-choice settings and enterprise policy**; Incognito blocks third-party cookies by default. Google is not pursuing a single uniform phaseout mandate from older plans. | Test clean profiles that **allow** and **block** third-party cookies, plus Incognito; verify live status in Settings/DevTools. |
| **Edge, Brave, and others** | Have their own tracking prevention/blocklists/strict settings; do not automatically assume identical behavior to Chromium. | Check exact browser, version, and active policy; run negative/recovery suites. |

See [MDN — Third-party cookies](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies), [Mozilla — Total Cookie Protection](https://support.mozilla.org/en-US/kb/total-cookie-protection-and-website-breakage-faq), [WebKit — Tracking Prevention](https://webkit.org/tracking-prevention/), and [Chrome — Privacy Sandbox next steps](https://privacysandbox.google.com/blog/privacy-sandbox-next-steps).

### 4.1. Do not claim "Chrome has blocked all third-party cookies"

In April 2025, Google announced it would **maintain its current approach to third-party cookie choice in Chrome** rather than rolling out a new standalone prompt for all users. Therefore **never write production policy assuming "by year X all Chrome instances block 3PC"**; verify real behavior across user profiles, Incognito, and enterprise policies.

Conversely, **never** assume that because your normal Chrome profile still sends unpartitioned cookies, Safari/Firefox users experience the same. A durable strategy is **not depending on unpartitioned third-party cookies for mandatory functionality**.

### 4.2. Blocking vs. partitioning

- **Blocked:** no session cookie is sent/read in that third-party context per policy; requests to the widget may appear anonymous.
- **Partitioned:** the browser maintains **separate cookie sessions** for the same vendor under different top-level sites. The widget works per site without sharing one ID to track users across sites.
- **Unpartitioned access granted:** an embed receives permission to use unpartitioned cookies via a dedicated mechanism like the Storage Access API; grants are scoped/time-bounded and not default.

Never conclude a cookie was sent just because it "appears in DevTools Storage." A partition visible under site A is unusable under site B; measure **actual requests** in each context.

## 5. CHIPS: how do `Partitioned` cookies work?

**CHIPS** (*Cookies Having Independent Partitioned State*) lets a server request storing a cookie in a **per-top-level-site partition** via the `Partitioned` attribute. It gives embedded widgets state without letting the same cookie ID track users across independent websites.

```http
# Widget's partitioned cookie, set while inside a cross-site iframe:
Set-Cookie: __Host-widget_session=opaque-demo; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

Key requirements:

- `Partitioned` **requires `Secure`**, necessitating HTTPS in real environments.
- In third-party iframes/fetches, `SameSite=None` is usually needed for the cookie to pass SameSite rules.
- The `__Host-` prefix is recommended when host-only cookies suffice: **`Secure; Path=/; no Domain`**.
- **The browser must support** Partitioned cookies; older browser versions or specific privacy modes may not behave identically.
- **Do not assume a partitioned session will carry over as an unpartitioned session in a top-level tab.**

Per [MDN — CHIPS](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies/Partitioned_cookies), the partition key is based on **the site (including scheme) of the top-level URL**, combined with the cookie scope of the site that set it.

### 5.1. Two shops, one widget, two separate sessions

```mermaid
flowchart TB
    A["Top-level: https://shop-one.test"] --> B["Iframe https://widget.vendor.test"]
    C["Top-level: https://shop-two.test"] --> D["Iframe https://widget.vendor.test"]
    B --> E["Partition key: https://shop-one.test"]
    D --> F["Partition key: https://shop-two.test"]
    E --> G["Vendor cookie ID=W_A"]
    F --> H["Vendor cookie ID=W_B"]
    G -. "No shared cookie state" .- H
```

| Context | Vendor's partitioned cookie |
| --- | --- |
| Vendor widget under `shop-one.test` | Uses session `W_A` in site A's partition. |
| Vendor widget under `shop-two.test` | Uses session `W_B` in site B's partition. |
| User opens `widget.vendor.test` in its own tab | Different top-level context; **does not inherit `W_A` or `W_B` by default**. |
| Two pages/paths on the same `shop-one.test` embed widget | Can share partition `W_A` if remaining conditions hold. |
| `http://shop-one.test` instead of `https://shop-one.test` | Schemeful site can create a **different partition**, and `Secure` cookies are withheld on plain HTTP. |

**Do not deploy CHIPS aiming to "log a widget into every website with one shared cookie."** CHIPS intentionally prevents cross-site state sharing; cross-site SSO should use proper auth protocols with top-level redirects/FedCM, or the Storage Access API when eligible, rather than reusing partitioned IDs.

### 5.2. Partitioned cookies vs. default-partitioned cookies

**`Partitioned`/CHIPS** is an explicit server opt-in in `Set-Cookie`. Firefox's **Total Cookie Protection** can automatically partition third-party state by browser policy **even when the cookie lacks `Partitioned`**. Safari ITP, meanwhile, generally **blocks** unpartitioned third-party cookies and manages storage differently.

Therefore, seeing "partitioned" in DevTools **does not itself prove the application emitted the `Partitioned` attribute**. Verify:

1. Does the `Set-Cookie` response actually include `Partitioned`?
2. Is the browser applying default browser partitioning or CHIPS?
3. Which site is bound as the top-level partition key?
4. Do widget requests under the **same** and **different** top-level sites send the cookie?

### 5.3. `Partitioned` does not make sessions automatically secure

Partitioning limits tracking/cross-site state sharing yet **does not replace**:

- Authentication and authorization: a partitioned cookie remains a bearer credential within that partition.
- CSRF: iframe/widget state-changing requests still require protection under the cookie-auth model.
- `HttpOnly` and `Secure`: mitigate session ID leakage via JavaScript/HTTP.
- Session fixation protection: when logging in/elevating privileges inside the widget, the old session ID must not carry new privileges.
- Session store isolation: an ID belonging to site A's partition **must never be arbitrarily bound to site B's account/tenant**.
- CSP `frame-ancestors` and `postMessage` origin checks: protect embedding/communication between host page and widget.

## 6. Storage Access API: requesting permission for unpartitioned cookies

When a cross-site iframe genuinely needs to read **unpartitioned cookies** that already exist from the user visiting the widget/IdP site directly, browsers may support the **Storage Access API**.

Two core methods on `document`:

```javascript
// Runs INSIDE the cross-site iframe, in a secure context.
const hasAccess = await document.hasStorageAccess();

if (!hasAccess) {
  // requestStorageAccess() usually requires user activation,
  // browser/permission policies, and prior first-party interaction.
  await document.requestStorageAccess();
}

// After permission is granted, resources inside the iframe can use
// unpartitioned cookies when permitted by the browser.
```

**Never call `requestStorageAccess()` unconditionally in `DOMContentLoaded` expecting automatic approval.** The call can reject; many browsers require user **interaction** with the embedded content, prior first-party visits to that site, a permissive `Permissions-Policy`, and no blocking sandbox restrictions.

### 6.1. Example permission request button inside an iframe

```html
<!-- Widget page at https://widget.vendor.test/embed -->
<button id="connect-account">Connect widget account</button>
<p id="access-message" role="status"></p>
<script>
  document.querySelector("#connect-account")
    .addEventListener("click", async () => {
      const message = document.querySelector("#access-message");
      if (!("requestStorageAccess" in document)) {
        message.textContent = "This browser does not support storage access.";
        return;
      }
      try {
        if (!(await document.hasStorageAccess())) {
          await document.requestStorageAccess();
        }
        message.textContent = "Permission granted; refreshing session.";
        // May need reload/re-fetch so subsequent requests carry the cookie.
        location.reload();
      } catch {
        message.textContent =
          "Permission denied. Please open the login page directly.";
      }
    });
</script>
```

This is a **UI flow illustration**, not a guarantee every browser will grant access. Some conditions/grants apply only to the calling embed or require **re-activation** in other iframes/tabs. **Never instruct users to disable all anti-tracking protections** as a mandatory login step; offer a safe fallback.

### 6.2. When the iframe has `sandbox`

For sandboxed iframes, scripts and the Storage Access API may require corresponding tokens:

```html
<!-- Host page should use this only after a trust review of the cross-origin widget. -->
<iframe
  src="https://widget.vendor.test/embed"
  sandbox="allow-scripts allow-same-origin allow-storage-access-by-user-activation"
  title="Account widget">
</iframe>
```

**Warning:** for an untrusted **same-origin** iframe, combining `allow-scripts` and `allow-same-origin` can weaken sandboxing; the example above assumes a **cross-origin** widget and still requires reviewing CSP `frame-ancestors`, `Permissions-Policy`, and origin messaging. Never blindly add every sandbox token.

### 6.3. Storage Access API does not bypass CSRF or browser privacy

If an embed receives unpartitioned access, its requests can carry privileged cookie credentials. The server must still:

1. Validate the session/token and enforce authorization.
2. Protect unsafe requests with CSRF tokens or appropriate anti-forgery defenses.
3. Verify the origin/tenant of sensitive data rather than trusting every embedding host.
4. Scope actions to user gestures; never abuse storage access for tracking.
5. Support session revocation and logout/expiry handling.

If the user denies the API, **do not weaken security policies** by moving session IDs into URLs/queries/localStorage or setting wildcard CORS; fall back to a trusted first-party flow instead.

## 7. Choosing architectures with minimal third-party cookie reliance

| Requirement | Recommended approach | When is a special API needed? |
| --- | --- | --- |
| Standard web app with form login | **First-party** session cookie `Secure; HttpOnly; SameSite=Lax` (or `Strict` when UX permits). | Usually **no third-party cookies needed**. |
| OAuth2/OIDC authorization code flow with cross-site IdP | **Top-level redirect** back to RP; keep RP session/correlation proper; check `state`/PKCE/nonce. | `Lax` usually suffices for GET callbacks; cross-site POST `form_post` needs dedicated policy/handlers. |
| Same-site SPA, cross-origin API | **Host-only API cookie** owned by the API, CORS credentials allowlist, and CSRF. | No need to widen `Domain` company-wide just for cross-origin. |
| Cross-**site** SPA needing sessions | **Backend-for-Frontend (BFF)** or reverse proxy so browser uses only first-party cookies; top-level IdP login. | If truly using cross-site cookie auth, `None; Secure` + browser restrictions + CSRF, plus fallbacks. |
| Embedded widget needing **separate state per top-level site** | `Partitioned`/CHIPS in supporting browsers. | Verify partition key, scope, and browser/version support. |
| Embedded widget needing **existing unpartitioned IdP session** | Storage Access API via user gesture and permission, with top-level login fallback. | Only when browser permits; never assume automatic grants. |
| Widget not needing persistent sessions | Short-lived scoped API token **issued by host backend to widget** via secure handshake, without host session cookies. | Threat-model token delivery, `postMessage` `targetOrigin`, replay, and expiry. |
| IdP seeking browser-mediated identity federation | Evaluate **FedCM** where IdP and browsers align. | Compatibility still varies; do not treat as a universal OIDC replacement yet. |
| SSO front-channel logout via IdP iframe | Prefer signed **back-channel logout** or server-side revocation. | Iframes may lack cookies due to privacy policies. |

**BFF** is a practical pattern: the browser holds only an `app.example.test` session cookie, while the app backend communicates with OAuth2/downstream APIs via server-to-server requests (instead of third-party iframe cookies). This cuts reliance on third-party cookies, though **the BFF must still enforce CSRF/XSS/authorization and manage tokens server-side**.

### 7.1. FedCM is not a Spring Security flag

The **Federated Credential Management API (FedCM)** lets the browser mediate certain federated login flows without relying on traditional third-party cookies. It is **not** a `Set-Cookie` attribute, does not activate automatically by adding `oauth2Login()` in Spring Security, and does not have uniform support across all browsers.

If your IdP supports FedCM, thoroughly assess browser compatibility, RP/IdP integration, `Permissions-Policy`, OIDC fallbacks, logout/revocation behavior, and threat models before adopting it. See [MDN — FedCM API](https://developer.mozilla.org/en-US/docs/Web/API/FedCM_API).

## 8. Login journeys: what breaks because of third-party cookies?

```mermaid
sequenceDiagram
    participant B as Browser
    participant RP as RP app.example.test
    participant IDP as IdP login.identity.test
    B->>RP: GET /login
    RP-->>B: 302 /oauth2/authorization/demo
    RP-->>B: 302 to IdP with state saved in RP session
    B->>IDP: Top-level navigation GET /authorize
    Note over IDP: IdP is first-party while open in this tab
    IDP-->>B: 302 GET callback to RP
    B->>RP: Top-level GET /login/oauth2/code/demo
    Note over RP: RP's Lax cookie can be sent: RP is the top-level destination
    RP->>RP: Verify state/PKCE/nonce, create RP session
    RP-->>B: Login complete + new RP cookie
```

**Do not conflate these flows:**

- **Top-level OAuth2 code GET redirect:** typically does not need IdP cookies inside a third-party iframe; the IdP is visited directly in the tab to authenticate. The RP's `Lax` cookie can be sent on the GET callback, while `state` and session store still must be verified.
- **`response_mode=form_post`:** a cross-site **top-level POST** to the RP may omit `Lax` cookies (even without an iframe). Requires designing the POST callback with `SameSite=None; Secure` when necessary and full protocol validation; never disable CSRF app-wide.
- **Silent auth via hidden IdP iframe:** a cross-site iframe may not receive IdP cookies due to third-party policies; without cookies, the IdP cannot tell the user has an IdP session. This is the classic scenario needing an architectural change.
- **SAML2 POST Binding / front-channel logout iframes:** governed by both method/SameSite rules and third-party/embedded contexts; inspect the protocol rather than broadly weakening security.

Never switch all session cookies to `SameSite=None` just because a silent-auth iframe fails. If the browser **blocks unpartitioned third-party cookies**, changing `Lax` to `None` will not restore it. To address it, evaluate CHIPS (per-site state), Storage Access API, FedCM, or switching to top-level/BFF depending on the goal.

## 9. Spring Boot Servlet: keep session cookies first-party by default

A typical Spring MVC site using form login or OIDC GET redirects should **start with first-party session cookies** without a broad `Domain`:

```yaml
# application.yml — example for Spring Boot Servlet production HTTPS.
server:
  servlet:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

**Why not set `None` immediately?** This session cookie serves the app's own top-level pages; for OAuth2 code GET callbacks, `Lax` is usually enough for the browser to send the RP cookie. `None` widens cookie transmission in third-party contexts without guaranteeing browser acceptance.

`__Host-SESSION` is valid when set over HTTPS with `Secure`, `Path=/`, and **no `Domain`**. Prefixes do not replace session validation or CSRF. If the application uses another context path/host, verify every real browser login, callback, and logout URL.

### 9.1. SecurityFilterChain for Servlet

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletCookieProtection {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .oauth2Login(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .build();
    }
}
```

The app must have a `ClientRegistration`/IdP and matching dependencies for `oauth2Login()` to work; if using only form login, omit the OAuth2 part. On modern Servlet stacks, session fixation protection already defaults to `changeSessionId()`. At login, the session ID rotates A→B so a previously known anonymous ID never holds authenticated privileges.

**Do not configure `SameSite` via `HttpSecurity.sessionManagement()`:** they are two independent layers. Security filters enforce authentication/authorization/CSRF, while the Servlet container or Spring Session serializer emits cookie policy.

### 9.2. When to use `same-site: none` in Servlet?

```yaml
# Alternative option ONLY after evaluating callbacks/iframes.
server:
  servlet:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: "none"
```

Choose this only when a **specific use case** requires the cookie in cross-site contexts, you understand third-party blocking/CHIPS/Storage Access API, and CSRF remains protected. **It does not bypass Safari/Firefox/Chrome cookie blocking or partitioning.**

An OIDC `response_mode=form_post` cross-site POST may require a `None; Secure` RP cookie to recover the authorization request; meanwhile the auth callback matcher, `state`/PKCE/nonce, and a CSRF exemption scoped **strictly to that protocol endpoint** must be integrated safely. Never call `csrf.disable()` app-wide just to fix POST callbacks.

## 10. Spring Session Servlet: cookie serializers can override Boot policy

When using Spring Session Redis/JDBC, cookies may be managed by `DefaultCookieSerializer`. **First-party** example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SessionCookieSerializerConfig {

    @Bean
    CookieSerializer cookieSerializer() {
        var serializer = new DefaultCookieSerializer();
        serializer.setCookieName("__Host-SESSION");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");
        // No Domain: __Host- requires host-only.
        return serializer;
    }
}
```

If the application defines a `CookieSerializer`, **do not assume Spring Boot properties will automatically override it**. Inspect the final `Set-Cookie` at the browser/edge.

### 10.1. `Partitioned` on Servlet is more than changing SameSite

In a Servlet container/Spring Session, emitting **`Partitioned` on real session cookies** depends on the **Servlet container, cookie processor, and Spring Session version**. Do not assume `DefaultCookieSerializer.setSameSite("None")` emits `Partitioned`; they are **two different attributes**.

If custom session infrastructure **does not support** `Partitioned`, **never** manually emit an extra `Set-Cookie` header with the same name/session ID in an application filter: that can create duplicate same-named cookies with conflicting scopes, overwrite policies, or break logout. Use cookie/session APIs supported by a compatible container version, configure a single writer, and test actual responses/browsers.

### 10.2. Never widen `Domain` merely because Redis is shared

Sharing Redis between websites A and B does not mean the browser should carry **one session cookie** to every subdomain. `Domain=example.test` widens credential exposure; other backends would also have to share session namespaces/serializers and security contexts. For independent apps, **per-host cookies + SSO/OIDC** are usually safer and easier to operate.

## 11. Reactive WebFlux: `CookieWebSessionIdResolver`

Spring WebFlux uses `WebSession`; Spring Security Reactive uses `ServerHttpSecurity` and `SecurityWebFilterChain`. Session cookies are managed via `WebSessionIdResolver`, not Servlet `HttpSession`.

### 11.1. First-party configuration via Spring Boot

```yaml
# application.yml — for Spring Boot Reactive supporting these properties.
server:
  reactive:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

Use `server.reactive.session.cookie.*` only with a supporting reactive stack; do not configure `server.servlet.session.cookie.*` expecting it to affect WebFlux. Spring Session Reactive may customize the manager/resolver; test the actual active bean.

### 11.2. Configuring via Java

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveFirstPartyCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));
        return resolver;
    }
}
```

This is an **alternative** to properties when direct customization is needed. Do not register two competing resolver beans. `CookieWebSessionIdResolver` defaults to `SESSION` if not renamed; keep the cookie name consistent across login/logout/tests.

### 11.3. Partitioned cookies for a WebFlux widget (Spring Framework 6.2+)

If an embedded widget **needs separate state per top-level site** and your version supports it, `ResponseCookie.ResponseCookieBuilder.partitioned(boolean)` is available since **Spring Framework 6.2**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveWidgetCookieConfig {

    @Bean
    WebSessionIdResolver widgetWebSessionIdResolver() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-WIDGET_SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("None")
            .partitioned(true)); // Only in Spring Framework 6.2+.
        return resolver;
    }
}
```

**Do not register both** `ReactiveFirstPartyCookieConfig` and `ReactiveWidgetCookieConfig` in the same WebFlux app expecting different resolvers per request; these are **two independent deployment configurations**. Use the widget configuration only when a real use case exists and verify browser CHIPS support.

`__Host-WIDGET_SESSION` requires HTTPS + `Secure` + `Path=/` + no `Domain`. Supporting browsers store the session keyed by top-level site partition key, **not** as a cross-site SSO cookie. The backend still needs per-tenant session isolation, CSRF, authorization, TTL, and session fixation protection.

On Spring Framework versions earlier than 6.2, **do not call `partitioned(true)`**. Upgrade the version/BOM or use a compatible session-cookie writer per architecture and test it, rather than blindly appending duplicate `Set-Cookie` headers.

### 11.4. Reactive SecurityWebFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveCookieProtection {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/public/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

**Do not use `HttpSecurity.sessionManagement().sessionFixation()` in WebFlux.** With `WebSessionServerSecurityContextRepository`, saving `SecurityContext` rotates the session ID to mitigate fixation. With a custom `ServerSecurityContextRepository`, test that the old ID does not retain `Authentication` after login.

### 11.5. When does `WebSession` actually emit a cookie?

Calling `exchange.getSession()` can produce an **unstarted** `Mono<WebSession>`. Without attributes or an explicit `start()`, the server may **not emit `Set-Cookie`** on public GETs. Tests must activate a real session with `session.start()` in a **test-only endpoint**, or consume a CSRF token causing the repository to create a session; never assume the browser blocked a cookie if the response never emitted one.

## 12. CORS, CSRF, and third-party cookies: tests must be independent

Suppose `https://shop-one.test` runs JavaScript calling `https://widget.vendor.test/api/checkout` with cookies:

```javascript
const response = await fetch("https://widget.vendor.test/api/checkout", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfTokenFromSupportedFlow
  },
  body: JSON.stringify({ sku: "DEMO-01", quantity: 1 })
});
```

There are three **distinct** questions:

1. **Cookie:** Is the browser sending the credential in the third-party context? `credentials: "include"` only **permits** `fetch` to send eligible credentials; it **does not override** SameSite, 3PC blocking, partition keys, expiry, or cookie scope.
2. **CORS:** Does the browser let `shop-one.test` JavaScript **read the response**? The API must configure an explicit origin allowlist with `Access-Control-Allow-Credentials: true` for credentialed cross-origin calls. `Access-Control-Allow-Origin: *` cannot be used with credentials.
3. **CSRF/authorization:** If the cookie is sent, the API must verify CSRF tokens/Origin and session/tenant permissions. A request whose response JS cannot read due to CORS **does not mean the server skipped executing side effects** on a simple non-preflighted request.

**Never disable CSRF** because the client runs in an iframe, uses a CORS allowlist, or uses `Partitioned` cookies. All of these are separate layers.

### 12.1. Preflight is not credentialed login

Browsers send an `OPTIONS` preflight when needed, such as with a custom `X-CSRF-TOKEN` header or JSON content type. Under CORS rules, preflights usually **do not carry session cookies like real requests**; Spring Security must process CORS before requiring authentication on `OPTIONS`.

If you see `401`/`403` on preflight, never manually attach session cookies to `OPTIONS` as a "fix." Configure CORS properly for allowed origins/methods/headers and let preflights pass through compatible handling.

### 12.2. `SameSite=None` widens the credential-bearing request surface

When browsers **allow** unpartitioned third-party cookies, `SameSite=None` lets cookies accompany cross-site requests. `POST/PUT/PATCH/DELETE` endpoints need CSRF protection per the proper repository/handler.

If the browser **blocks** the cookie, the request may arrive anonymous; do not treat that as "already CSRF-protected." Attackers can still exploit other browsers/policies or same-site requests where cookies are sent. **Server-side CSRF/authorization must be independent of browser privacy settings.**

## 13. Test fixture suite: three HTTPS sites and a non-leaking cookie probe

To test whether the browser **actually sends cookies**, use at least three HTTPS sites with distinct registrable domains:

```text
https://shop-one.test           (top-level site A)
https://shop-two.test           (top-level site B)
https://widget.vendor.test      (embedded third-party site)

shop-one.test/with-widget, shop-two.test/with-widget:
  Embeds iframe src=https://widget.vendor.test/test/widget

widget.vendor.test/test/widget:
  Receives probe cookie if sent by browser.
  If absent, generates a random probe cookie in Set-Cookie.
  Returns HTML state NEW or RETURNING, NEVER returning raw cookie ID.
```

`*.test` names are illustrative and **will not resolve automatically** without configuring DNS/hosts and matching HTTPS certificates. Use a real test browser with valid certificates. Avoid `localhost` so `Secure` exceptions do not skew conclusions.

Run two **independent profiles**, using the same cookie name without emitting duplicates in one response:

| Profile | `Set-Cookie` from widget | What to measure |
| --- | --- | --- |
| Unpartitioned | `__Host-widget_session=...; Path=/; Secure; HttpOnly; SameSite=None` | Does the browser allow or block unpartitioned third-party cookies? |
| CHIPS | `__Host-widget_session=...; Path=/; Secure; HttpOnly; SameSite=None; Partitioned` | Does the browser store separate state for A and B? |

### 13.1. Servlet test-only endpoint

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.security.SecureRandom;
import java.util.Base64;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

// Register this controller only in controlled test environments.
@RestController
class ThirdPartyCookieProbeServlet {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String NAME = "__Host-widget_session";

    @GetMapping(value = "/test/widget", produces = MediaType.TEXT_HTML_VALUE)
    String widget(HttpServletRequest request, HttpServletResponse response) {
        boolean present = false;
        if (request.getCookies() != null) {
            for (Cookie cookie : request.getCookies()) {
                if (NAME.equals(cookie.getName())) present = true;
            }
        }
        if (!present) {
            byte[] bytes = new byte[32];
            RNG.nextBytes(bytes);
            String value = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(bytes);

            // UNPARTITIONED profile; for CHIPS, use a compatible
            // cookie writer to emit the Partitioned attribute.
            response.addHeader("Set-Cookie", NAME + "=" + value
                + "; Path=/; Secure; HttpOnly; SameSite=None");
        }
        response.setHeader("Cache-Control", "no-store");
        return "<!doctype html><html><body>"
            + "<span data-testid='visit-status'>"
            + (present ? "RETURNING" : "NEW")
            + "</span></body></html>";
    }
}
```

This is a **simulated cookie probe**, not a production session credential; the endpoint never renders cookie values in HTML. Deploy only in test profiles, restrict fixture access, and do not reuse the production app's session cookie name. To test CHIPS on Servlet, configure **one** session/cookie writer supporting `Partitioned` for your container version rather than emitting two same-named `Set-Cookie` headers that cause shadowing.

### 13.2. WebFlux fixture independent of Authentication

```java
import java.security.SecureRandom;
import java.util.Base64;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ThirdPartyCookieProbeReactive {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String NAME = "__Host-widget_session";

    @GetMapping(value = "/test/widget", produces = MediaType.TEXT_HTML_VALUE)
    Mono<ResponseEntity<String>> widget(ServerWebExchange exchange) {
        boolean present =
            exchange.getRequest().getCookies().containsKey(NAME);
        if (!present) {
            byte[] bytes = new byte[32];
            RNG.nextBytes(bytes);
            String value = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(bytes);

            ResponseCookie cookie = ResponseCookie.from(NAME, value)
                .path("/")
                .secure(true)
                .httpOnly(true)
                .sameSite("None")
                .build(); // UNPARTITIONED.
            exchange.getResponse().addCookie(cookie);
        }
        String html = "<!doctype html><html><body>"
            + "<span data-testid='visit-status'>"
            + (present ? "RETURNING" : "NEW")
            + "</span></body></html>";

        return Mono.just(ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.TEXT_HTML)
            .body(html));
    }
}
```

In the **CHIPS profile using Spring Framework 6.2+**, replace `.sameSite("None").build()` with `.sameSite("None").partitioned(true).build()`. Do not call `partitioned(true)` on Spring Framework earlier than 6.2. The fixture does not use a real `WebSession`; real session/security tests must run independently.

### 13.3. Host page embedding the widget

```html
<!-- Served by shop-one.test/with-widget or shop-two.test/with-widget -->
<!doctype html>
<html lang="en">
<body>
  <h1>Widget host page</h1>
  <iframe
    data-testid="widget"
    title="Cookie test widget"
    src="https://widget.vendor.test/test/widget"></iframe>
</body>
</html>
```

An iframe can load **without CORS** in the way cross-origin `fetch` requires; host-page JavaScript **cannot read the iframe's DOM** due to the same-origin policy. Playwright offers `frameLocator` to test the fixture. When production requires `postMessage` communication, use an exact `targetOrigin`, validate `event.origin`, and never send session IDs in messages.

## 14. Unit and HTTP header tests before using a browser

### 14.1. `ResponseCookie` unit test for CHIPS (Spring Framework 6.2+)

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;

import static org.junit.jupiter.api.Assertions.*;

class PartitionedCookieHeaderTest {

    @Test
    void partitionedCookieIsSecureNoneAndHostOnly() {
        ResponseCookie cookie = ResponseCookie
            .from("__Host-widget_session", "opaque-test-value")
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("None")
            .partitioned(true)
            .build();

        assertTrue(cookie.isSecure());
        assertTrue(cookie.isHttpOnly());
        assertTrue(cookie.isPartitioned());
        assertEquals("None", cookie.getSameSite());
        assertEquals("/", cookie.getPath());
        assertNull(cookie.getDomain());
        assertTrue(cookie.toString().contains("Partitioned"));
    }
}
```

`partitioned(boolean)` and `isPartitioned()` exist since Spring Framework 6.2. A builder emitting the right header **does not** prove browsers accept the cookie or that partition keys work.

### 14.2. Testing `CookieWebSessionIdResolver` emitting CHIPS cookies

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.server.session.CookieWebSessionIdResolver;

import static org.junit.jupiter.api.Assertions.*;

class PartitionedWebSessionResolverTest {

    @Test
    void emitsPartitionedSessionCookie() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-WIDGET_SESSION");
        resolver.addCookieInitializer(builder -> builder
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("None")
            .partitioned(true));

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get(
                "https://widget.vendor.test/test/widget"));

        resolver.setSessionId(exchange, "opaque-test-value");

        ResponseCookie emitted = exchange.getResponse().getCookies()
            .getFirst("__Host-WIDGET_SESSION");

        assertNotNull(emitted);
        assertTrue(emitted.isPartitioned());
        assertTrue(emitted.isSecure());
        assertTrue(emitted.isHttpOnly());
        assertEquals("None", emitted.getSameSite());
        assertEquals("/", emitted.getPath());
        assertNull(emitted.getDomain());
    }
}
```

This test verifies only the **response cookie writer**, without simulating a browser. In projects with a custom `WebSessionIdResolver` bean or Spring Session Reactive, test the actual bean selected by the application context rather than only a freshly instantiated object in a test.

### 14.3. `WebTestClient` checking the fixture's `Set-Cookie`

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;

import static org.junit.jupiter.api.Assertions.*;

// Test body inside a class with WebTestClient client bound to the app.
@Test
void widgetResponseDeclaresPartitionedCookie() {
    var result = client.get().uri("/test/widget")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .returnResult();

    String header = result.getResponseHeaders()
        .getOrEmpty(HttpHeaders.SET_COOKIE)
        .stream()
        .filter(s -> s.startsWith("__Host-widget_session="))
        .findFirst().orElseThrow();

    assertTrue(header.contains("Secure"));
    assertTrue(header.contains("HttpOnly"));
    assertTrue(header.contains("SameSite=None"));
    assertTrue(header.contains("Path=/"));
    assertTrue(header.contains("Partitioned"));
    assertFalse(header.contains("Domain="));
}
```

This test **runs only against the CHIPS fixture** using `.partitioned(true)`; the unpartitioned profile must assert `Partitioned` is absent. Never log the raw `Set-Cookie`: it contains a credential/probe ID. Even if the HTTP test passes, **do not infer the browser will send the cookie inside an iframe**.

## 15. Playwright E2E: partitioning across two top-level sites

**This is the primary test** for whether the browser actually sends the cookie. Using the `/test/widget` fixture and the two `/with-widget` pages from section 13, run against a browser **confirmed to support CHIPS**:

```typescript
import { test, expect } from "@playwright/test";

test("CHIPS separates widget sessions by top-level site",
  async ({ browser }) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    const status = page.frameLocator('iframe[data-testid="widget"]')
      .getByTestId("visit-status");

    // Partition A: first request has no cookie; second request carries cookie.
    await page.goto("https://shop-one.test/with-widget");
    await expect(status).toHaveText("NEW");
    await page.reload();
    await expect(status).toHaveText("RETURNING");

    // Independent Partition B, does not use A's cookie.
    await page.goto("https://shop-two.test/with-widget");
    await expect(status).toHaveText("NEW");
    await page.reload();
    await expect(status).toHaveText("RETURNING");

    // Returning to A still uses A's partition.
    await page.goto("https://shop-one.test/with-widget");
    await expect(status).toHaveText("RETURNING");
    await context.close();
  }
);
```

**Conditions:** the widget profile must emit `Partitioned`, all three hosts must resolve with valid HTTPS certificates, and no leftover cookies may exist in the browser context. This test does not guarantee CHIPS exists in older browser versions; check compatibility and mark as *unsupported* rather than reporting an app "bug" if the target browser does not yet support it.

### 15.1. How to interpret results

| Observation | Possible cause | Next verification step |
| --- | --- | --- |
| A `NEW → RETURNING`, B `NEW → RETURNING` | CHIPS/partitioning works per top-level site. | Verify `Partitioned` in `Set-Cookie` and the partition key. |
| A always `NEW` | Cookie rejected, blocked, not saved, expired, or fixture bug. | DevTools blocked reasons, `Set-Cookie`, Path/Domain/HTTPS. |
| B immediately `RETURNING` on first visit | Browser sent an **unpartitioned** cookie or fixture used wrong profile. | Check `Partitioned` header, browser support/profile/clean context. |
| A already `RETURNING` on first visit | Dirty context, pre-existing cookie, or server fixture wasn't reset. | Use a fresh context and clear test data. |
| Iframe fails to load | CSP `frame-ancestors`/`X-Frame-Options`, TLS, DNS, authentication, server error. | Inspect navigation and console/network **before** checking cookies. |

### 15.2. Testing unpartitioned cookies under browser blocking mode

With the **unpartitioned** fixture (no `Partitioned`) and a browser **configured to block third-party cookies**, a negative test can be:

```typescript
test("blocked unpartitioned third-party cookie does not persist",
  async ({ browser }) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    const status = page.frameLocator('iframe[data-testid="widget"]')
      .getByTestId("visit-status");

    await page.goto("https://shop-one.test/with-widget");
    await expect(status).toHaveText("NEW");
    await page.reload();
    await expect(status).toHaveText("NEW");
    await context.close();
  }
);
```

**Do not run this test as a generic assertion on Firefox**: Total Cookie Protection can **partition by default** and return `RETURNING` within site A even without `Partitioned`. Do not run it on a normal Chrome profile without verifying blocking is active. `browser.newContext()` merely creates an isolated cookie jar and **does not automatically enable third-party cookie blocking**.

### 15.3. Browser policy test matrix

| Configured browser/profile | Unpartitioned cookie, iframe A 2nd load | Unpartitioned cookie, iframe B after A | `Partitioned` CHIPS |
| --- | --- | --- | --- |
| Browser **allows** unpartitioned third-party cookies | May be `RETURNING` | May share state as `RETURNING` | Expect separate A/B state if CHIPS is supported. |
| Browser **blocks** unpartitioned third-party cookies | Likely always `NEW` | Generally no shared state | Can work if policy supports CHIPS. |
| Firefox with Total Cookie Protection | May be `RETURNING` **inside partition A** | B may be `NEW` due to separate partition | Cross-check native partitioning; do not infer from one header. |
| Default Safari ITP | Unpartitioned cookie may be blocked | No state shared via unpartitioned cookie | Verify live CHIPS compatibility on exact browser/version. |
| Chrome Incognito | Third-party cookies blocked by default per Chrome policy | Do not assume shared state | CHIPS may be a valid exception if browser supports it. |

**Record browser versions and policies** in reports. Google Chrome Help and MDN evolve over time; every finding must specify browser name/build, normal/private mode, policies/extensions, top-level site, and whether the browser accepted the cookie.

### 15.4. Never use `curl -b` to "prove SameSite"

```text
curl https://widget.vendor.test/test/widget \
  -H "Cookie: __Host-widget_session=opaque-test-value"
```

The HTTP client above **attaches the cookie manually** and has no concept of browser partition keys for `shop-one.test` vs. `shop-two.test`. It is useful only for testing backend behavior **when a `Cookie` header is present or absent**. To conclude whether a browser sends it, you need **browser E2E**.

## 16. Using DevTools to pinpoint which step blocked the cookie

In a real browser, when an iframe stays unauthenticated:

1. **Network → iframe/widget load request:** inspect request URL, method, top-level site, and request headers; confirm whether the **cookie name** is present. Never copy raw cookie values.
2. **Response headers:** did the server emit `Set-Cookie`? Does it include `SameSite=None; Secure` and `Partitioned` if the profile expects them?
3. **Issues / Cookies / Storage:** did the browser report blocked/rejected due to missing `Secure`, 3PC policy, SameSite, prefix, Path/Domain, or partition mismatch?
4. **Storage by top-level site/partition:** is the vendor cookie stored under shop A's partition? Switching to shop B shows a separate partition?
5. **Second request:** reload the iframe and inspect whether the cookie is **actually attached**; `Set-Cookie` on the prior response does not prove this request sent it.
6. **Server authentication:** if the cookie was sent, did the session store load `SecurityContext`, or did it expire/log out? Was there a separate `403` CSRF/authorization error?

**Do not check only `document.cookie`.** With `HttpOnly`, JavaScript never sees the cookie even when the browser sends it properly. Moreover, `fetch(...).headers.get("Set-Cookie")` from regular JavaScript cannot read forbidden response headers. DevTools or server-side HTTP tests are where to inspect policy.

### 16.1. When the cookie is absent from the request, answer five questions

| Question | If wrong, what to fix? |
| --- | --- |
| Did the server **emit the cookie** on the session-creating response? | Create/start `HttpSession`/`WebSession` at the right time; consume reactive publishers; verify `Set-Cookie`. |
| Did the browser **accept the cookie**? | Fix HTTPS/`Secure`, `SameSite=None`, `__Host-` prefix, `Domain`/`Path`. |
| Is the request **same-site or third-party**? | Check top-level site, GET/POST method, iframe/fetch; do not confuse with CORS. |
| Is the browser **blocking, partitioning, or allowing**? | Pick the right first-party/BFF/CHIPS/Storage Access API architecture; do not merely tweak SameSite. |
| Cookie present yet server sees anonymous? | Check session ID rotation, Redis/Servlet/WebSession store, `SecurityContextRepository`, timeout/logout. |

### 16.2. Logging and privacy

Session cookies and OAuth tokens are credentials. Never log `Cookie`/`Set-Cookie`, raw session IDs, CSRF tokens, `Authorization` headers, or `state`/authorization codes into logs/APM/CI. Keep only:

```text
route=/test/widget
requestMethod=GET
topLevelSite=shop-one.test
thirdPartyContext=true
cookieName=__Host-widget_session
cookiePresent=false
cookiePolicy=Partitioned
responseStatus=200
requestId=non-secret-correlation-id
```

This log example **contains no cookie values**. If top-level site reveals sensitive browsing history or tenant identity, still apply data minimization and retention limits; never turn cookie-debug telemetry into user tracking.

## 17. Testing real login and logout, not just cookie probes

Cookie probes measure **transport**, yet do not prove an authenticated session or access rights. A Spring Security app can receive a cookie and still return `401` due to Redis TTL expiry, an out-of-sync context repository, or prior logout.

### 17.1. HTTP session lifecycle matrix

```text
Client A / app's first-party tab:
  GET /login or /csrf
      -> creates pre-login session A and CSRF token.

  POST /login (cookie A + valid credentials + CSRF)
      -> authentication succeeds; new session ID B.

  GET /me (cookie B)
      -> 200 with expected identity.

Client B / independent cookie jar trying to hold ID A:
  GET /me (old cookie A)
      -> unauthenticated (401 or 302 login, depending on app).

Client A:
  POST /logout (cookie B + valid CSRF)
      -> security context/session revoked per policy.

Client C / replaying old B:
  GET /me (old cookie B)
      -> no longer authenticated.
```

**Different IDs alone are not enough**: verify B holds privileges and A holds **none** of B's privileges, even across multiple session store nodes. This test requires **real session-based form login**, not merely `mockUser()`/`@WithMockUser`. `Secure`/`HttpOnly`/`SameSite`/`Partitioned` do not replace authentication lifecycle controls.

### 17.2. Cross-site iframe with auth: separate three layers in results

| Layer | Sample assertion | Must not conclude |
| --- | --- | --- |
| Cookie transport | Iframe request carries/lacks the session cookie name. | Sent cookie means user is authenticated. |
| Security context | `GET /me` inside iframe sees the right user when session is valid. | User has access across every embedding tenant/site. |
| Authorization/CSRF | Sensitive POST requires valid CSRF token and proper permissions. | SameSite/Partitioned automatically protects against CSRF. |

With CHIPS, a session in partition A must be treated as **an isolated session**. The widget must never rely on an unpartitioned cookie from site B to "restore" tenant B. If allowing users to link the same account across sites, use a **protocol with explicit consent/authorization**, never joining partitions via query-supplied IDs.

### 17.3. OIDC silent refresh and iframe logout

Two features commonly rely on IdP cookies inside iframes:

- **Silent auth/session refresh:** RP embeds an IdP page expecting the IdP to see an existing cookie and issue fresh codes/tokens. When browsers block third-party cookies, the IdP sees an anonymous request. Use top-level login/refresh-token rotation in a supported BFF/OIDC architecture, FedCM where suitable, or a re-authentication UX.
- **Front-channel logout:** IdP loads an iframe pointing to the RP to signal logout. If the iframe lacks the RP cookie, the RP does not know which session to clear. Consider back-channel logout using verified messages and server-side session/token revocation.

**Never accept a callback/iframe request based solely on a URL or handed-over cookie.** For OIDC/OAuth2, keep library `state`, nonce/PKCE, issuer, redirect URI, and token validation. For back-channel logout, verify the logout token, audience/issuer/signature, and anti-replay per specification.

## 18. 32-case regression matrix: sending/blocking/partitioning cookies

| ID | Test condition | Expectation / what to prove |
| --- | --- | --- |
| T01 | `SameSite=Strict` cookie, cross-site iframe | Not sent due to SameSite; distinguish from 3PC policy. |
| T02 | Explicit `SameSite=Lax` cookie, cross-site iframe | Not sent as it would be on top-level GET. |
| T03 | `SameSite=None` cookie missing `Secure` | Modern browsers reject the cookie. |
| T04 | `SameSite=None; Secure` in Chrome allow profile | Can be sent unpartitioned if browser policy/flags/scope permit. |
| T05 | `SameSite=None; Secure` in blocking profile | Do not depend on unpartitioned 3PC; confirm blocked reason. |
| T06 | Default Firefox Total Cookie Protection | State may exist in top-level partition A, not shared with B. |
| T07 | Default Safari ITP | Confirm unpartitioned third-party cookies are restricted; cross-check Storage Access API. |
| T08 | Chrome Incognito | Do not rely on unpartitioned 3PC; verify active policy. |
| T09 | Browser enterprise/user exceptions | Policy may differ from default profile; test independently. |
| T10 | `Partitioned` cookie missing `Secure` | Rejected per CHIPS requirements. |
| T11 | CHIPS `SameSite=None; Secure; Partitioned`, site A first visit | `NEW` inside partition A. |
| T12 | CHIPS same site A second visit | `RETURNING` if storage/transmission in A succeeded. |
| T13 | CHIPS first visit under site B | `NEW`, does not reuse A's partition cookie. |
| T14 | CHIPS site B second visit | `RETURNING` inside partition B. |
| T15 | Return to site A after B | Partition A state remains independent and active. |
| T16 | Open vendor widget in first-party tab | Does not automatically use partition A/B cookies. |
| T17 | Browser without `Partitioned` support | Report compatibility limit; do not assume cross-site state is safe. |
| T18 | Storage Access API without user activation | Permission may be rejected; provide fallback. |
| T19 | Storage Access API granted on valid embed | Test activation, reload, and actual request cookie; keep CSRF. |
| T20 | Iframe sandbox missing needed permissions | API may fail; inspect sandbox/`Permissions-Policy`. |
| T21 | Top-level OAuth2 code flow GET callback | Do not confuse with third-party iframe; check RP session/`state`. |
| T22 | OIDC `form_post` cross-site POST callback with Lax | RP Lax cookie normally omitted; fails closed if state unrecoverable. |
| T23 | IdP silent auth inside iframe | Verify behavior when IdP cookie is withheld. |
| T24 | Front-channel logout iframe | Verify failure when RP session is absent; evaluate back-channel. |
| T25 | Cross-origin yet same-site API call | Do not treat automatically as 3PC; CORS/credentials/CSRF still apply. |
| T26 | Cross-site fetch with `credentials: "include"` | Does not bypass 3PC blocks or SameSite; separate API CORS. |
| T27 | CORS allow-origin wildcard + credentials | Browser refuses to share credentialed response as valid policy. |
| T28 | POST request has cookie yet lacks CSRF token | Spring Security rejects even if cookie is `Partitioned`/`None`. |
| T29 | Session A before login → B after login | Old A has none of B's privileges; check store and rotation. |
| T30 | B after logout/timeout | Old B is no longer authenticated even if browser still holds cookie. |
| T31 | Cookie `Domain`/`Path` mismatch | Browser withholds cookie despite `SameSite=None` or `Partitioned`. |
| T32 | `Set-Cookie` emitted yet iframe lacks cookie | Investigate rejected/blocked/partition mismatch before altering server auth. |

### 18.1. Keep test conditions pinned

When comparing browsers/profiles, record:

- Browser family, **version/build**, normal/private mode, anti-tracking/user/enterprise settings.
- Exact **top-level URL** and **third-party URL**, scheme, host, path, and port.
- Server `Set-Cookie` response flags **without values**.
- Request type: top-level GET, top-level POST, iframe, img, `fetch`, preflight.
- Each test uses a clean context/profile and a cookie name separate from production session cookies.
- Outcomes for "header set", "browser stored", "request sent", and "server authenticated" **in separate columns**.

Do not mix unpartitioned and CHIPS test profiles in the same browser context if cookie names match; clear cookies/partitions before each run and verify fixture configuration. This prevents false "`RETURNING` on B" results caused by leftover unpartitioned cookies from an earlier run.

## 19. Troubleshooting when a widget fails to log in or an API returns 401/403

| Symptom | Causes to distinguish | Resolution |
| --- | --- | --- |
| `Set-Cookie` present in response yet browser doesn't store it | `SameSite=None` missing `Secure`, bad prefix, invalid Domain/Path, third-party policy. | Check blocked reason/DevTools, HTTPS, flags; never log IDs. |
| Cookie visible in Storage yet iframe request lacks it | Cookie in another partition, SameSite, browser 3PC block, Path/Domain, or expiry. | Compare top-level partition key and live requests. |
| Widget works under shop A yet shop B is anonymous | **CHIPS or Total Cookie Protection may be working as intended.** | Design per-site login/consent; never force-share IDs. |
| Unpartitioned cookie works in normal Chrome yet fails in Safari | Browser policy differences; ITP blocks by default. | First-party/BFF, conditional Storage Access API; test real Safari. |
| Firefox iframe keeps state on same site despite "third-party protection" | Total Cookie Protection **partitions**, rather than blocking everything. | Check whether a different top-level site gets isolated state. |
| Chrome Incognito withholds while normal mode sends | Default blocking in Incognito or differing settings. | Test both profiles; never drop security checks to compensate. |
| `Partitioned` in header yet widget always shows `NEW` | Missing browser support, rejected cookie, wrong HTTPS/Scope, misconfigured test profile. | Check compatibility, TLS, DevTools issues, and active writer. |
| B's first visit already shows `RETURNING` when partitioning was expected | Header lacks `Partitioned`, legacy unpartitioned cookie, or dirty context. | Switch fixture profile, clear old cookies, test clean browser. |
| Storage Access API `requestStorageAccess()` rejects | No user gesture, no first-party interaction, sandbox/permissions, user denial. | Clear permission UX, top-level login fallback; never spam prompts. |
| OAuth GET callback fails `state` | `SameSite=Strict`, callback Path/Domain, state store/TTL/PKCE, proxy. | Test top-level GET and RP session; never blame iframe 3PC without evidence. |
| OIDC `form_post` fails while GET callback works | `SameSite=Lax` omits cross-site POST; filter/CSRF matcher lacks POST support. | Design safe POST callback, evaluate `None; Secure` if needed, keep state checks. |
| API returns `401` yet cookie is present on request | Session ID lost state, security context repository didn't load, logout/timeout. | Check Redis/`WebSession`/`HttpSession`, rotation, auth filter. |
| API returns `403` yet cookie is present | Missing/wrong CSRF token or insufficient user permissions. | Test CSRF/authorization independently; never blindly flip SameSite. |
| CORS error before POST runs | Preflight/header/origin disallowed, or `OPTIONS` blocked by auth. | Configure CORS before security, allowlist origins; not a 3PC bypass. |
| Front-channel logout iframe fails to revoke | RP cookie withheld due to third-party policy/SameSite. | Use verified back-channel logout and server-side revocation. |
| Widget blocked from loading in iframe | `frame-ancestors`/`X-Frame-Options`, CSP, TLS/DNS, or sandbox. | Fix embedding policy before investigating cookies. |
| Session ID rotates continuously | Repeated `SecurityContext` repository saves, CSRF repo rotation, or custom code. | Trace call sites; never retain old aliases as a UX hack. |

### 19.1. Quick diagnostic checklist

1. **What is the top-level site?** Is the widget genuinely third-party on this request, or merely same-site cross-origin?
2. **Did the server set a cookie?** If there is no `Set-Cookie`, check unstarted/unsaved sessions or unsubscribed WebFlux pipelines.
3. **Did the browser accept it?** If not, locate the exact reason in DevTools.
4. **Is the cookie in the unpartitioned jar or a partition?** Test under top-level sites A and B.
5. **Did the request send the cookie name?** If not, check SameSite, 3PC policy, partition, Secure, Domain, Path, and expiry.
6. **Cookie sent yet no Authentication?** Check server session store/timeout, context repository, and login/logout.
7. **Authenticated yet POST blocked?** Check CSRF, Origin, CORS preflight, and authorization.
8. **SSO involved?** Distinguish top-level GET, `form_post` POST, silent iframes, and logout iframes; never lump them together.

**Never solve this by:** setting `SameSite=None` on every cookie, setting an org-wide `Domain`, disabling CSRF, putting session IDs in queries/localStorage, or telling users to disable all browser privacy protections. Those approaches either fail to overcome partitioning/blocking or introduce severe security vulnerabilities.

## 20. Ordered hands-on exercises

**Exercise 1 — Observe cookies across two websites.** Set up `shop-one.test` and `shop-two.test`, both embedding `widget.vendor.test`. Start with `SameSite=None; Secure; HttpOnly` **without `Partitioned`** and a test-only widget returning `NEW`/`RETURNING`. Run in normal Chromium, Incognito, and Firefox/Safari; record the active policy each time. Distinguish "blocked" from "partitioned."

**Exercise 2 — Switch to CHIPS.** Emit `Set-Cookie: __Host-widget_session=...; Path=/; Secure; HttpOnly; SameSite=None; Partitioned` in a separate profile (if supported by the browser). Prove:

- Site A first load `NEW`, second load `RETURNING`.
- Site B first load `NEW` without reusing A's cookie, second load `RETURNING`.
- Returning to A retains partition A.
- Never print/display raw IDs in HTML or CI logs.

**Exercise 3 — WebFlux.** Configure a `CookieWebSessionIdResolver` bean with `partitioned(true)` on Spring Framework 6.2+, then write `PartitionedWebSessionResolverTest` and a `WebTestClient` check on `Set-Cookie`. Explain why these two tests still do not replace browser E2E.

**Exercise 4 — Servlet and Spring Session.** Configure a first-party session cookie `Secure; HttpOnly; SameSite=Lax`. If using Spring Session `DefaultCookieSerializer`, verify the active cookie writer. Never manually append `Partitioned` to session cookies if the container/serializer does not support it; test via browser on a compatible version.

**Exercise 5 — Storage Access API.** Embed a widget with a "Connect account" button calling `document.hasStorageAccess()`/`requestStorageAccess()` from a user gesture. Test granted and denied cases, a sandboxed iframe missing permissions, and a user with zero prior first-party interaction. Keep a fallback opening the widget/IdP in a top-level tab; never use `window.postMessage("*")` for tokens.

**Exercise 6 — SSO.** Test an OAuth2 authorization code top-level GET callback with a `Lax` RP cookie; then simulate silent auth inside an IdP iframe and note the differing cookie behavior. If testing `form_post`, use a real POST with full `state`/CSRF protocol controls rather than substituting GET just to pass tests.

**Exercise 7 — Cross-origin fetch.** From the shop, call the vendor API carrying `SameSite=None` cookies with `credentials: "include"`. Separate three assertions: whether the cookie was sent, whether CORS shared the response with JS, and whether POST is rejected by CSRF/authorization when the token is invalid.

**Exercise 8 — Session fixation and logout.** With a real login session cookie, create anonymous session A and a CSRF token, POST login with valid test credentials, and observe new session ID B. GET a private resource with B (succeeds) and old A (no privileges). POST logout with B + CSRF, retry old B (no privileges left). Repeat on a multi-node session store if production uses Redis.

**Exercise 9 — Privacy regression.** Run Chromium, Firefox, and WebKit/Safari with real policies. Report not just PASS/FAIL, but browser policy type, cookie presence, partition key, security context, and blocked reason; never store credentials.

**Exercise 10 — Threat modeling.** List who may embed the iframe, who may set cookies, who may send `postMessage`, who may read API responses, and who may claim tenant data. Propose a BFF or top-level OIDC architecture when the application must support browsers blocking unpartitioned third-party cookies.

### Self-assessment questions

1. Why is `SameSite=None; Secure` a **necessary condition** for many cross-site cookies yet **insufficient** when browsers block third-party cookies?
2. Why isn't an OAuth2 **top-level GET callback** equivalent to a third-party iframe, even though the browser comes from a cross-site IdP?
3. When Firefox returns `RETURNING` under shop A yet `NEW` under shop B, is that necessarily a bug?
4. Which state-persistence problem does CHIPS `Partitioned` solve? Why doesn't it create a shared SSO session across all top-level sites?
5. Why shouldn't `document.requestStorageAccess()` be called automatically on page load? What fallback is needed?
6. How does `fetch(credentials: "include")` differ from `Access-Control-Allow-Credentials` and `SameSite`?
7. Why do `Set-Cookie` in the response and the cookie appearing in DevTools still fail to prove subsequent iframe requests will carry the cookie?
8. Why can't `curl -H "Cookie: ..."` verify browser third-party cookie policies?
9. When the cookie is sent yet the API returns `403`, should you check CSRF or `Partitioned` policy first?
10. Why must raw cookie values, `Authorization`, and OAuth `state` never be written into test result logs?

## 21. Summary

- **Third-party context** describes a site embedded/loaded inside another top-level site; not every cross-origin request is third-party. Same-site yet cross-origin still requires CORS.
- **`SameSite=None; Secure` does not bypass browser tracking prevention**. It only clears the SameSite gate for cross-site requests; browsers may still block or partition the cookie.
- **Safari ITP, Firefox Total Cookie Protection, and Chrome across normal/Incognito/enterprise settings enforce different policies.** Conclusions must cite the actual version/profile rather than historical phaseout forecasts.
- **`Partitioned`/CHIPS isolates cookies per top-level site**, letting widgets maintain local state while curbing cross-site sharing. It does not replace Authentication, CSRF, or session fixation protection.
- **Storage Access API** lets embeds request unpartitioned storage access under browser-permitted conditions, typically tied to user activation and permissions. Grants must never be assumed.
- **First-party/BFF and top-level OAuth2/OIDC architectures** are generally more resilient than treating third-party cookies as mandatory. FedCM may fit supporting IdPs/browsers, yet is not a generic Spring Security configuration flag.
- **Spring Boot Servlet, Spring Session, and WebFlux have distinct cookie writers**: Servlet properties, `DefaultCookieSerializer`, or `CookieWebSessionIdResolver`. Spring Framework 6.2+ supports `ResponseCookieBuilder.partitioned(...)`; do not copy that API into older versions.
- **CORS, CSRF, CSP, HTTPS/HSTS, cookie flags, session rotation, TTL, and authorization must still be right**. Whether a browser sends a cookie is only the first layer; the backend must still verify privileges and tokens.
- **Test across all four layers:** header unit tests → HTTP `Set-Cookie` → browser E2E with two top-level sites → real session store and `Authentication`. Only browser E2E directly verifies cookie transmission policy in third-party contexts.

## Official references

- [MDN — Third-party cookies: browser blocking and partitioning](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies)
- [MDN — Cookies Having Independent Partitioned State (CHIPS)](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies/Partitioned_cookies)
- [MDN — Set-Cookie: SameSite, Secure, HttpOnly, Partitioned and prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Storage Access API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_Access_API)
- [MDN — Using the Storage Access API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_Access_API/Using)
- [MDN — Document.requestStorageAccess()](https://developer.mozilla.org/en-US/docs/Web/API/Document/requestStorageAccess)
- [MDN — Federated Credential Management (FedCM) API](https://developer.mozilla.org/en-US/docs/Web/API/FedCM_API)
- [Mozilla Support — Total Cookie Protection and Website Breakage](https://support.mozilla.org/en-US/kb/total-cookie-protection-and-website-breakage-faq)
- [WebKit — Tracking Prevention and Intelligent Tracking Prevention](https://webkit.org/tracking-prevention/)
- [WebKit — Full Third-Party Cookie Blocking and More](https://webkit.org/blog/10218/full-third-party-cookie-blocking-and-more/)
- [Google Privacy Sandbox — Next steps for cookie choice in Chrome](https://privacysandbox.google.com/blog/privacy-sandbox-next-steps)
- [Google Chrome Help — Manage third-party cookies](https://support.google.com/chrome/answer/95647)
- [Chromium — Third-Party Cookie Testing and Debugging](https://www.chromium.org/Home/chromium-privacy/privacy-sandbox/third-party-cookie-phaseout/)
- [Spring Framework — ResponseCookie.ResponseCookieBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseCookie.ResponseCookieBuilder.html)
- [Spring Framework — CookieWebSessionIdResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html)
- [Spring Session — Common Configuration: Session Cookie and WebFlux](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring Security — Servlet Session Management and Fixation Protection](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Servlet CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [OpenID Foundation — OAuth 2.0 Form Post Response Mode](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
