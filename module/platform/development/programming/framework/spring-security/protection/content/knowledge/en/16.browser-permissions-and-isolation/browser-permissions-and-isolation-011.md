# Choosing Policies Based on Data and Actual Application Features Needed

## 1. The Core Problem: The Strictest Configuration Is Not Always the Right Configuration

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners implement Spring Security's HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, session protection, and defenses for both **Servlet** and **Reactive/WebFlux**. In the **Browser Permissions and Isolation** chapter, the most important question is not "how many headers can we turn on?", but rather:

> **Which data needs protection, which features genuinely must work, and which browser interactions are allowed to achieve that goal?**

Consider the online learning platform `https://learn.example.com`:

1. `/account/profile` displays personal information, learning progress, and private learner materials.
2. `/courses/42` displays content alongside public illustration images from a CDN.
3. `/classroom/live` embeds a video-conferencing service needing camera/microphone, yet **not** geolocation.
4. `/auth/popup-launcher` opens an OAuth popup to a cross-origin identity provider.
5. `/isolated/simulator` runs a simulation with a multi-threaded mode requiring *cross-origin isolation*.
6. API `/api/me` returns session-scoped user data; API `/api/public/catalog` provides a public catalog for an identified partner frontend.

If you apply system-wide:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
Permissions-Policy: camera=(), microphone=(), geolocation=()
Cross-Origin-Resource-Policy: cross-origin
Access-Control-Allow-Origin: *
```

you could simultaneously **break OAuth popups, block CDN assets, disable classroom cameras**, and open embedding/sharing mechanisms beyond what private responses need. Conversely, dropping all headers just to make features run is unacceptable too.

This lesson builds a **data- and feature-driven policy selection workflow**, rather than copying a header set from another example.

### Outcomes to Achieve

After this lesson, you will be able to:

- Classify data into **public, internal, personal/tenant, and sensitive**, while identifying real access flows.
- Inventory feature requirements: popups, iframes, cameras, cross-origin APIs, CDNs, WebAssembly/SharedArrayBuffer.
- Place **COOP, COEP, CORP, CORS, Permissions-Policy, Referrer-Policy, and CSP** on the right responses and URL scopes.
- Distinguish **browser loading/embedding capabilities** from server-side **authentication, authorization, CSRF, sessions, and caching**.
- Implement a route-scoped design in **Spring Security Servlet and WebFlux**, including HTTP and browser-behavior tests.
- Analyze justified exceptions, rollout control, browser compatibility, and safe functional degradation.

## 2. Start from Data Assets, Not Header Names

A sound policy must begin with **what valuable information exists, who owns it, and where it is permitted to appear**.

### 2.1. Classifying Data by Sensitivity

| Data tier | Examples in the app | Who may read it | Initial protection direction |
| --- | --- | --- | --- |
| **Public** | Logos, tutorial images, public catalog | Anyone per business rules | Allow sharing per need; still protect integrity, caching, and CSP. |
| **Organizational internal** | Support dashboards, employee training content | Approved users/roles | Authentication, authorization; do not allow cross-origin embedding merely because it is the same company. |
| **Personal data** | Learner profiles, grades, private avatars | Data owner and authorized staff | Object-level authorization, sessions, private caching; reduce cross-origin embedding surface. |
| **Tenant-scoped data** | Enterprise A/B reports | Users in the valid tenant | Enforce tenant checks in the backend; never trust paths or browser headers as tenant boundaries. |
| **Highly sensitive data** | Tokens, OAuth callbacks, payment info, admin secrets | Strictly authorized actors/components | Keep out of URLs/DOM, use `no-store` where appropriate, enforce access control and logging hygiene. |

**CORP does not verify user roles.** A resource with `Cross-Origin-Resource-Policy: same-origin` still needs controller/service permission checks. Similarly, a resource with `CORP: cross-origin` is not necessarily public data: if the server still requires authentication, read rights remain server-enforced. Nevertheless, putting `cross-origin` on private resources can widen embedding capabilities and create unintended inference surfaces.

### 2.2. Classifying by Data Path

An avatar image might travel through:

```text
Logged-in user
  → GET /account/avatar/123
  → Spring Security checks session
  → Service checks owner / tenant
  → Storage returns image
  → HTTP response includes cache headers and CORP
  → Browser renders image in permitted page
```

For any given URL, identify:

- **Final response producer:** Spring Boot, proxy, gateway, CDN, or object storage?
- **Per-user/tenant variance:** does the response vary by cookie, token, or session?
- **Caching:** may it be shared across users, or must it use `Cache-Control: private, no-store` per sensitivity?
- **Intended consumers:** same-origin website, same-site subdomain, or a partner origin genuinely needing it?
- **Request type:** `fetch`, `<img>`, `<script>`, iframe, or window popup?

Without knowing **which server emits the resource response**, adding CORP/CORS to the parent HTML response is usually fixing the wrong layer.

## 3. Which Features Are Truly Mandatory?

After data, build a **feature inventory**. Each feature must answer: who uses it, which browser APIs it needs, which origins it may connect to, and whether alternatives exist.

| Feature | Technical requirements | Related data assets | Can the feature degrade? |
| --- | --- | --- | --- |
| View profile and grades | Session, per-user authorization, DOM | Personal/tenant | Permission checks must never degrade. |
| Display public materials | Images/CDN, CSP `img-src` | Public | May fall back to internal assets or text content. |
| Video meeting iframe | CSP framing, COEP if present, Permissions-Policy, iframe `allow`, HTTPS, user consent | Audio/video | May fall back to passive viewing/chat if business permits. |
| OAuth popup | `window.open`, COOP, callback, `postMessage`, or backend status | Auth/session data | May use top-level redirect or opener-independent completion. |
| Multi-threaded simulation | `crossOriginIsolated`, `SharedArrayBuffer`, and related APIs | Simulation content | May use basic mode if an accurate, safe algorithm exists. |
| Catalog API for partner | CORS, exact origin allowlist, GET | Public | May omit CORS for unapproved origins. |
| `/api/me` API | Authentication, authorization, CSRF for mutations | Personal | Must never loosen CORS/cookies just to let external clients access it. |

### Distinguishing "Mandatory" from "Convenient"

An analytics library failing to load under COEP is an **optional dependency issue**, not a valid reason to turn off COEP on a simulation page needing isolation. Conversely, if live online classes genuinely need a microphone, `microphone=()` on that page contradicts business requirements.

When requirements conflict, there are three paths:

1. **Separate pages/functions:** dedicated isolated page, dedicated video page, dedicated OAuth launcher.
2. **Replace tech/flow:** drop opener-dependent popups; host assets same-origin; update SDKs for COEP/CORS compliance.
3. **Grant a narrow, tested exception:** strictly on the approved opener page or iframe origin, never site-wide.

## 4. Five-Step Decision Model

A repeatable way to choose policies:

```mermaid
flowchart TD
    A["1. Classify data and owners"] --> B["2. List browser features/flows"]
    B --> C["3. Identify origin, site, request mode,<br/>response owner, and trust level"]
    C --> D{"4. Can cross-origin sharing<br/>be avoided?"}
    D -- "Yes" --> E["Prefer same-origin or<br/>opener-independent flows"]
    D -- "No" --> F["Pick justified narrow exception:<br/>CORS/CORP/COOP/Permissions-Policy"]
    E --> G["5. Test server + browser,<br/>keep authorization/CSRF/session"]
    F --> G
    G --> H{"Are both business and<br/>security satisfied?"}
    H -- "Yes" --> I["Monitored rollout"]
    H -- "No" --> J["Fix the right layer or<br/>degrade feature safely"]
```

### Five Decision Questions

1. **Is the data genuinely permitted to leave?** If not, never use a browser policy in place of server permissions.
2. **Which interactions does the feature need?** Top-level popups, iframes, `no-cors` images, and JavaScript `fetch` are distinct problems.
3. **Which origins are trusted?** Same company does not mean same origin or equal trust; a user-upload subdomain may be untrusted.
4. **Is there a safe alternative?** Top-level redirects, same-origin assets, basic mode, tables replacing charts.
5. **Who owns changes and testing?** The app, resource services, IdP, partner iframes, and CDNs may be managed by different teams.

**The principle of "least privilege" applies to browser features too:** enable camera only on pages needing camera, let external popups keep `opener` only when flows truly require it, and open resources `cross-origin` only when designed for sharing.

## 5. Placing the Right Policy on the Right Response

| Policy | Example header/config | Where placed | Does not replace |
| --- | --- | --- | --- |
| **COOP** | `Cross-Origin-Opener-Policy: same-origin` | Top-level documents participating in window relationships | SOP, OAuth validation, authorization. |
| **COEP** | `Cross-Origin-Embedder-Policy: require-corp` | Documents requesting/embedding resources | CORP/CORS on resources, CSP. |
| **CORP** | `Cross-Origin-Resource-Policy: same-origin` | **Resource response** | Backend permissions, CORS for `fetch`. |
| **CORS** | `Access-Control-Allow-Origin: https://dashboard.partner.example` | Target API or resource of `cors` requests | Authentication, CSRF, COOP. |
| **Permissions-Policy** | `camera=(), microphone=()` | Document controlling browser features and inherited policy | User consent, OS permissions. |
| **Referrer-Policy** | `strict-origin-when-cross-origin` or `no-referrer` | Response of page initiating navigations/loads | Designing URLs free of secrets. |
| **CSP resource sources** | `script-src`, `img-src`, `connect-src`, `frame-src` | Response of page requesting resources | CORP/CORS on destination response. |
| **CSP framing/XFO** | `frame-ancestors 'none'`, `X-Frame-Options: DENY` | Response of the **embedded page** | Permissions-Policy and popup COOP. |
| **HSTS** | `Strict-Transport-Security` | HTTPS responses per host policy | TLS, Secure cookies, authentication. |

### Browser Policies Do Not Replace Server Controls

A backend must **check permissions itself** before returning profiles, grades, tenant documents, or transaction results. `CORS` can stop JavaScript on another origin from reading responses, yet does not stop every way of sending requests. `CORP` governs how browsers consume certain `no-cors` responses; direct HTTP clients can still fetch URLs. `COOP` and `COEP` do not protect against CSRF or session flaws.

Therefore:

```text
Authentication + authorization + CSRF/session + data isolation
                           │
                           ▼
             Supplementary HTTP/browser layers
      CSP, CORS, CORP, COEP, COOP, Permissions-Policy
                           │
                           ▼
               Feature permitted to execute
```

Never invert this to "we have headers, so we don't need authorization".

## 6. Decision Matrix by Data and Feature

| Real-world scenario | Primary policies to consider | What to avoid | Acceptance evidence |
| --- | --- | --- | --- |
| Profile page same-origin only | `COOP: same-origin` when opener unneeded, CSP/referrer, server auth; narrow CORP on private images | `Access-Control-Allow-Origin: *` on user data | Unauthorized users cannot read; cross-origin `no-cors` cannot use private images. |
| Public logo served to external sites | `CORP: cross-origin` **on the image**, CSP on pages using the image | Putting `CORP: cross-origin` across all private APIs | Public image loads from external origins in expected mode. |
| Charts shared across subdomains | `CORP: same-site` **only if** all same-site origins are sufficiently trusted | Equating same-site with same-origin and trusted | Test from allowed subdomains and cross-site origins. |
| JSON catalog API via `fetch` | CORS exact allowlist, preflight if needed, CSP `connect-src` | Using CORP instead of CORS; switching `fetch` to `no-cors` | Approved origin reads JSON; unapproved origins rejected. |
| Session-authenticated `/api/me` | Authorization, cookies, CSRF for mutations, restricted CORS | Reflecting arbitrary `Origin`, wildcard credentials | Unauthorized users/tenants rejected even via direct HTTP clients. |
| Cross-origin OAuth popup needing opener | `COOP: same-origin-allow-popups` **on opener page**, if compatible | `COOP: unsafe-none` app-wide; dropping `state`/PKCE | Callback genuinely completes and backend validates session. |
| Read-only outbound links | `rel="noopener"`, consider `noreferrer` | Passing `window.opener` needlessly | Link opens safely without opener reliance. |
| Classroom iframe needing camera/mic | Parent CSP `frame-src`, child `frame-ancestors`, specific-origin Permissions-Policy + `allow` | Parent `camera=()` expecting iframe `allow` to unlock it | Widget loads and browser prompts on user interaction. |
| Simulation needing isolation | `COOP: same-origin` + `COEP: require-corp` or browser-supported option | Applying COEP app-wide before auditing CDNs/SDKs | `crossOriginIsolated` true where needed, algorithm accurate; safe fallback. |
| CDN assets in isolated page | CORP opt-in for `no-cors` or CORS when requesting `cors` | Adding ACAO alone without switching `no-cors` mode | Test valid assets and CDN response headers. |
| URL with sensitive info | Appropriate `Referrer-Policy`, **keep secrets out of URLs** | Expecting headers to fix all URL token leaks | Measure `Referer` in browser and keep secrets out of links. |

This table is a **starting recommendation**. For instance, `CORP: same-site` must account for *schemeful site* rules and genuinely trusted subdomains; it is not automatically safe for every subdomain in an organization.

## 7. Decision 1: Personal Data and the Same-Origin Boundary

A personal avatar may be rendered by the browser via:

```html
<img src="/account/avatar/me" alt="Avatar">
```

Recommended response for sensitive content:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cache-Control: private, no-store
Cross-Origin-Resource-Policy: same-origin
X-Content-Type-Options: nosniff
```

Here:

1. **The backend validates session and permissions** for user/tenant-owned images.
2. `Cache-Control` prevents unintended caching per business requirements; exact strictness depends on data and infrastructure.
3. `CORP: same-origin` reduces usage of the image response in cross-origin `no-cors` requests.
4. `nosniff` adds content-type protection.

**Never treat CORP as an ACL.** An attacker page cannot read cross-origin DOM freely thanks to Same-Origin Policy; CORP is an extra layer against certain embedding/inference surfaces. However, if the backend returns the image to an unauthorized caller, attaching CORP does not fix that authorization flaw.

### Why Can `same-site` Be Too Broad?

```text
https://learn.example.com      # main app
https://static.example.com     # official CDN
https://uploads.example.com    # user-uploaded content
```

These origins differ; depending on scheme and registrable domain they may be **same-site**. If `uploads.example.com` allows user-posted HTML/JavaScript, `CORP: same-site` may be broader than desired. For personal data, **same-origin + authorization** is usually a more controllable starting point.

## 8. Decision 2: Sharing Cross-Origin Data with the Right Mechanism

### 8.1. `no-cors` Image Resources

A page from `https://dashboard.partner.example` uses a public logo:

```html
<img
  src="https://learn.example.com/assets/public/logo.png"
  alt="Learning logo">
```

If the partner page enables `COEP: require-corp`, a `no-cors` image typically needs the resource server to permit it via:

```http
Cross-Origin-Resource-Policy: cross-origin
```

This header belongs on the **image response**, not solely on the partner page's HTML.

### 8.2. `cors` JSON APIs

Partner JavaScript:

```javascript
const response = await fetch(
  "https://learn.example.com/api/public/catalog"
);
const catalog = await response.json();
```

This is a classic **CORS-mode** request. The API server can allow a specific origin:

```http
Access-Control-Allow-Origin: https://dashboard.partner.example
Vary: Origin
```

If an API was not designed for cross-origin calls, **do not configure CORS merely because a cross-origin frontend hit an error**. Evaluate moving behind a same-origin BFF or establishing a partner contract with a dedicated endpoint.

**Never fix `fetch` errors with `mode: "no-cors"`**: JavaScript typically gets an opaque response and cannot read JSON. `CORP: cross-origin` also does not grant JavaScript permission to read CORS-rejected responses.

### 8.3. APIs Requiring Credentials Are a Special Case

If a business flow **genuinely needs cross-origin cookies**, requests might use:

```javascript
fetch("https://api.partner.example/private/report", {
  credentials: "include"
});
```

The server must enforce **explicit allowed origins**, `Access-Control-Allow-Credentials: true` where appropriate, `SameSite`, `Secure`, third-party cookie policies, authorization, and CSRF defenses. Never return `Access-Control-Allow-Origin: *` for credentialed CORS requests. Never arbitrarily reflect any `Origin` with credentials.

If a partner only needs a public catalog, **do not enable credentials** just "to be safe".

## 9. Decision 3: OAuth Popup vs. Window Isolation?

`COOP: same-origin` helps top-level documents restrict relationships with cross-origin windows, yet older popup login SDKs sometimes rely on `window.opener`.

```mermaid
flowchart TD
    A["Page wants external login"] --> B{"Is a popup truly required?"}
    B -- "No" --> C["Top-level redirect to IdP;<br/>backend handles state + PKCE"]
    B -- "Yes" --> D{"Does callback need window.opener?"}
    D -- "No" --> E["Popup + backend completion<br/>without relying on opener"]
    D -- "Yes" --> F["Try COOP same-origin-allow-popups<br/>on the exact opener page"]
    F --> G{"Do IdP/popup/redirects<br/>have compatible policies?"}
    G -- "Yes" --> H["Validate postMessage origin/source<br/>and backend authentication"]
    G -- "No" --> C
    C --> I["Maintain account and session protection"]
    E --> I
    H --> I
```

### When to Use `same-origin-allow-popups`?

Only when:

- The page **genuinely acts as the opener**, not a callback URL given a policy arbitrarily.
- The popup/IdP generally has policies compatible with this exception.
- Redirects, browsers/versions, and blocked-popup cases are thoroughly tested.
- The backend still validates `state`, PKCE, redirect URI, session, and permissions.
- Every `postMessage` validates `origin`, `source`, and schema.

```http
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

does not mean cross-origin popups may freely read the DOM or are guaranteed to retain `opener`. Same-Origin Policy still applies, and a popup emitting an incompatible COOP can split its group anyway.

### A Better Path When Feasible

Where the SDK permits, migrate to **top-level redirects** or **backend completion** so `window.opener` is unnecessary. An application should not sacrifice COOP across sensitive pages just to preserve a replaceable popup pattern.

## 10. Decision 4: Classrooms Using Cameras Do Not Mean Opening Every Feature

A classroom iframe:

```html
<iframe
  src="https://meeting.partner.example/room/42"
  title="Online Classroom"
  allow="camera; microphone; fullscreen"
  width="960"
  height="600"></iframe>
```

For camera/microphone to work, distinguish:

1. **Parent page allowed to load iframe** from the partner via CSP `frame-src`.
2. **Child document permits embedding** via the **partner's own** `frame-ancestors`/XFO policy.
3. Parent **`Permissions-Policy`** does not block features for the iframe's origin.
4. The iframe `allow` attribute delegates required features within what the parent allows.
5. Browser is in a secure context, user consents, and OS/devices function.
6. Login/widget sessions and cookie constraints remain valid.

Example on the **classroom parent page**:

```http
Permissions-Policy: camera=(self "https://meeting.partner.example"), microphone=(self "https://meeting.partner.example"), geolocation=()
Content-Security-Policy: frame-src https://meeting.partner.example; object-src 'none'
```

**Do not assume this is a complete production CSP**: add `default-src`, `script-src`, `connect-src`, `img-src`, and other directives per application needs. The headers above cannot override `frame-ancestors`/XFO on the child page.

For **pages not needing cameras**:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

This is far more appropriate than opening camera system-wide. An `allow="camera"` iframe cannot override `camera=()` set on an ancestor.

**Permissions-Policy does not grant user consent.** It sets limits enforced by supporting browsers; even when permitted by policy, users can still deny `getUserMedia` or hardware may be absent.

## 11. Decision 5: How Much Cross-Origin Isolation Is Needed?

A page running specialized capabilities may need an isolated environment to use APIs such as `SharedArrayBuffer`.

A common top-level document configuration:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

In supporting browsers, a **secure context**, compatible frame/ancestor policies, and related conditions are also required. Check in the browser:

```javascript
const capability = {
  secure: window.isSecureContext === true,
  isolated: window.crossOriginIsolated === true,
  sharedBuffer: typeof SharedArrayBuffer === "function",
  worker: typeof Worker === "function"
};
console.table(capability);
```

**Having two headers does not guarantee `crossOriginIsolated` is always `true`**; nor does it guarantee CDN resources will load automatically.

### Why Does `COEP: require-corp` Block Subresources?

If an isolated page loads:

```html
<img src="https://cdn.partner.example/public/chart.png" alt="Chart">
```

and the request is cross-origin `no-cors`, the image response needs appropriate opt-in via `Cross-Origin-Resource-Policy`, such as `cross-origin` for **public images**. If switching the image to CORS mode with `crossorigin="anonymous"`, the image server must respond with valid CORS.

A page with `COEP: require-corp` should not depend on a library whose full graph of assets, workers, fonts, and module imports has not been audited and tested.

### When to Consider `credentialless`?

```http
Cross-Origin-Embedder-Policy: credentialless
```

In supporting browsers, this value allows certain cross-origin `no-cors` resources to load **without credentials** and without `require-corp`-style CORP opt-in. Yet `cors` requests still need CORS, and cookie-authenticated assets may fail. Never use `credentialless` to bypass a resource's `CORP: same-origin`.

### When Isolation Is Unnecessary

An ordinary page not using isolation-gated APIs **has no default reason to enable `require-corp`**, especially if it integrates multiple cross-origin SDKs, iframes, or popups. Apply it **only on routes genuinely needing it** rather than applying globally and fighting breakages afterward.

## 12. Referrer-Policy and CSP: Reducing Indirect Data Leaks

Even when an API is CORS-protected, sensitive data can still leak via:

- URLs containing tokens or transaction IDs.
- Outbound navigation links carrying overly detailed `Referer` headers.
- Third-party scripts running in the DOM reading whatever data they can access.
- Images/CDNs, proxy logs, and analytics receiving query parameters.

**First: keep secrets out of URLs.** Referrer-Policy is a supplementary layer and cannot plug every leak path.

Common policy:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

For an especially sensitive page, choose:

```http
Referrer-Policy: no-referrer
```

When an outbound link needs no referrer sharing:

```html
<a
  href="https://docs.partner.example"
  target="_blank"
  rel="noopener noreferrer">
  Partner documentation
</a>
```

**Distinguish the two roles:** `noopener` prevents unnecessary opener relationships; `noreferrer` stops sending referrer metadata per link click and also implies `noopener` in supporting contexts.

### CSP Does Not Replace CORS/CORP

Example for an isolated page:

```http
Content-Security-Policy: img-src 'self' https://cdn.partner.example; connect-src 'self' https://api.partner.example; object-src 'none'
```

`img-src` allows the **image URL**, yet if a cross-origin `no-cors` image lacks CORP under `COEP: require-corp`, the browser can still block it. `connect-src` allows making requests to the API, yet **the API must still return valid CORS** if JavaScript needs to read cross-origin JSON.

**Policies complement each other**; never treat CSP `img-src` as forcing a resource server to permit image sharing.

## 13. Sample Policy Map by Route, Data, and Responsibility

From the classification table, derive a policy map such as:

| Route | Response / data type | Target headers | Additional controls |
| --- | --- | --- | --- |
| `/isolated/**` | HTML needing isolated context | `COOP: same-origin`, `COEP: require-corp`, `Referrer-Policy` | Authorization; inventory scripts/images/workers; fallback. |
| `/classroom/live` | HTML containing classroom iframe | Partner-allowlisted `Permissions-Policy`, CSP `frame-src` | Authentication, user consent, remaining CSP directives; omit COEP if widget is incompatible. |
| `/auth/popup-launcher` | HTML opening OAuth popup | `COOP: same-origin-allow-popups` when needed | OAuth `state`/PKCE; test IdP; redirect fallback. |
| `/assets/public/**` | Genuinely public assets | `CORP: cross-origin` when sharing is needed | Caching and integrity; no user data. |
| `/assets/private/**` | Private files/images | `CORP: same-origin` | Per-user/tenant authorization; private caching. |
| `/api/public/**` | Public JSON catalog | CORS origin allowlist | Truly public GETs; proper preflight; no cookie credentials. |
| `/account/**` | Account pages | `COOP: same-origin`, appropriate referrer policy | Authorization/CSRF/sessions; avoid COEP when unneeded. |
| Remaining routes | Other features | Appropriate baseline `Referrer-Policy`, `Permissions-Policy` | Default security headers; per-data-tier controls. |

### Notes on Multiple Security Chains

A request normally traverses the **first matching security chain**, not an aggregate of multiple chains. Hence **baseline headers on a fallback chain do not automatically appear on specific chains**. Configure baselines on each relevant chain or via an explicitly designed and tested central layer—never assume automatic "inheritance".

For routes like OAuth callbacks, **never create a narrow chain that accidentally drops callback-processing filters**. Integrate with the project's actual authentication configuration.

## 14. Spring Security Servlet: Implementing Policies by Function

The example below illustrates **how to partition chains and write headers** in a Servlet app using modern Spring Security. It is **not** a complete production OAuth and authorization configuration; learners must integrate login, `oauth2Login`, tenant permissions, CSRF, sessions, and full CSP for their app.

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebSecurity
public class RiskBasedServletSecurityConfig {

    @Bean
    CorsConfigurationSource publicCatalogCors() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://dashboard.partner.example"));
        cors.setAllowedMethods(List.of("GET", "OPTIONS"));
        cors.setAllowedHeaders(List.of("X-Client-Version"));
        cors.setAllowCredentials(false);
        cors.setMaxAge(3600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/public/**", cors);
        return source;
    }

    @Bean
    @Order(1)
    SecurityFilterChain isolated(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/isolated/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Embedder-Policy", "require-corp"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain classroom(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/classroom/live")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Permissions-Policy",
                    "camera=(self \"https://meeting.partner.example\"), " +
                    "microphone=(self \"https://meeting.partner.example\"), " +
                    "geolocation=()"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Content-Security-Policy",
                    "frame-src https://meeting.partner.example; " +
                    "object-src 'none'")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain popupLauncher(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/auth/popup-launcher")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin-allow-popups")))
            .build();
    }

    @Bean
    @Order(4)
    SecurityFilterChain publicAssets(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/assets/public/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/assets/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.HEAD, "/assets/public/**")
                    .permitAll()
                .anyRequest().denyAll())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Resource-Policy", "cross-origin")))
            .build();
    }

    @Bean
    @Order(5)
    SecurityFilterChain publicApi(HttpSecurity http,
                                  CorsConfigurationSource publicCatalogCors)
            throws Exception {
        return http
            .securityMatcher("/api/public/**")
            .cors(cors -> cors.configurationSource(publicCatalogCors))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.OPTIONS, "/api/public/**")
                    .permitAll()
                .anyRequest().denyAll())
            .build();
    }

    @Bean
    @Order(6)
    SecurityFilterChain remaining(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Permissions-Policy",
                    "camera=(), microphone=(), geolocation=()")))
            .build();
    }
}
```

### Design Rationale

- `securityMatcher` picks **the chain emitting headers**; `requestMatchers` inside `authorizeHttpRequests` controls **HTTP access rights**.
- The `isolated` chain targets only features needing isolation, rather than forcing `COEP: require-corp` on every page.
- `classroom` enables camera/microphone **only for the approved partner origin**, while user permissions and iframe policies still apply.
- `popupLauncher` grants the opener exception **on the exact page**; to actually initiate OAuth it must integrate with matching authentication configuration and handlers.
- `publicAssets` uses `permitAll()` solely because the example assumes completely **public** content; never use this config if the path holds private files.
- `publicApi` uses the **CORS processor** rather than a static ACAO, permitting only one origin without credentials. Apply only to genuinely public catalogs.
- `remaining` is only an illustrative baseline; real apps need dedicated chains for private assets or sensitive data routes if custom CORP/caching is desired.

### Two Important Warnings

**First:** the example adds no object/tenant-level authorization automatically. `authenticated()` differs from `hasAuthority(...)` or service-level ownership checks. Whenever returning private data, enforce authorization after authentication.

**Second:** Spring Security's default security headers also depend on version/configuration. Never use `headers(headers -> headers.disable())` to fix a camera/CDN/popup error; that turns off unrelated defense layers.

### If Private Assets Need Dedicated CORP

An `/assets/private/**` chain must be placed **before** the fallback chain and combine:

```java
// Excerpt of a chain dedicated to private resources.
.securityMatcher("/assets/private/**")
.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated())
.headers(headers -> headers
    .addHeaderWriter(new StaticHeadersWriter(
        "Cross-Origin-Resource-Policy", "same-origin")))
```

At the same time, controllers must verify per-resource user permissions and consider private caching. This excerpt is **not a complete bean**; it merely illustrates adding the appropriate policy to a resource chain.

## 15. Spring Security Reactive/WebFlux: Keep the Decisions, Swap the API

With WebFlux, policy choices match Servlet, using `ServerHttpSecurity`, `SecurityWebFilterChain`, `StaticServerHttpHeadersWriter`, and Reactive `CorsConfigurationSource`. The **alternative** example below focuses on four route groups; public asset and API routes can be added similarly after verifying your Spring Security version:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class RiskBasedReactiveSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain isolated(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/isolated/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Embedder-Policy", "require-corp"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain classroom(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/classroom/live"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Permissions-Policy",
                    "camera=(self \"https://meeting.partner.example\"), " +
                    "microphone=(self \"https://meeting.partner.example\"), " +
                    "geolocation=()"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Content-Security-Policy",
                    "frame-src https://meeting.partner.example; " +
                    "object-src 'none'")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityWebFilterChain popup(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/auth/popup-launcher"))
            .authorizeExchange(auth -> auth
                .anyExchange().permitAll())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin-allow-popups")))
            .build();
    }

    @Bean
    @Order(4)
    SecurityWebFilterChain publicAssets(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/assets/public/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().permitAll())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Resource-Policy", "cross-origin")))
            .build();
    }

    @Bean
    @Order(5)
    SecurityWebFilterChain remaining(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Permissions-Policy",
                    "camera=(), microphone=(), geolocation=()")))
            .build();
    }
}
```

### Reactive Public APIs with CORS Need a Dedicated Chain/Configuration

If the WebFlux API has `/api/public/**` called via `fetch` from a partner origin, never use `StaticServerHttpHeadersWriter("Access-Control-Allow-Origin", "*")` as a substitute for the CORS processor.

In Reactive projects, configure `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource` and `org.springframework.web.cors.reactive.CorsConfigurationSource`, and wire them into `ServerHttpSecurity.cors(...)` on the designated API chain:

```java
// Illustrating API CORS inside the Reactive /api/public/** chain.
.cors(cors -> cors.configurationSource(reactiveCorsSource))
```

Here `reactiveCorsSource` is an application-provided Reactive configuration bean/variable with approved origins and methods. `CorsConfiguration` must still specify allowed origins, methods, headers, credentials, and preflight max-age. **Never use a Servlet CORS source in place of a Reactive source.**

Similarly, if public assets only allow GET/HEAD, add appropriate method matchers/authorization; `anyExchange().permitAll()` in the condensed example suits only **public resource routes with no state-changing operations** and should be narrowed for deployment.

**Invariant:** browsers do not know whether the server runs Servlet or Reactive; they evaluate only final responses, origins, request modes, and browser conditions. Configuration patterns must preserve identical policy behavior across both stacks.

## 16. Server Testing: Verifying the Right Headers, Routes, and Permissions

**MockMvc** and **WebTestClient** verify that Spring Security emits headers per matcher, yet do not execute full browser COOP/COEP/CORP/CORS semantics.

### 16.1. Servlet — MockMvc

Assume fixtures have handlers for `/isolated/demo`, `/classroom/live`, `/auth/popup-launcher`, and `/assets/public/logo.png`; user `learner` has class viewing access:

```java
mockMvc.perform(get("/isolated/demo").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin"))
    .andExpect(header().string(
        "Cross-Origin-Embedder-Policy", "require-corp"));

mockMvc.perform(get("/classroom/live").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Permissions-Policy",
        "camera=(self \"https://meeting.partner.example\"), " +
        "microphone=(self \"https://meeting.partner.example\"), " +
        "geolocation=()"))
    .andExpect(header().doesNotExist(
        "Cross-Origin-Embedder-Policy"));

mockMvc.perform(get("/auth/popup-launcher"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy",
        "same-origin-allow-popups"));

mockMvc.perform(get("/assets/public/logo.png"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Resource-Policy", "cross-origin"));
```

These are **illustrative test bodies**, requiring `MockMvc`, `spring-security-test`, controller/asset fixtures, and static imports `get`, `user`, `status`, and `header`. `doesNotExist` checks only hold when no shared layer/proxy injects COEP in the test environment.

### 16.2. Testing CORS and Access Control Separately

```java
mockMvc.perform(get("/api/public/catalog")
        .header("Origin", "https://dashboard.partner.example"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Access-Control-Allow-Origin",
        "https://dashboard.partner.example"));
```

For **unapproved origins**, tests must verify the API **does not grant** ACAO to that origin; exact status codes depend on the CORS processor, so avoid hard-coding one error status when the fixture has not fixed it.

For `/api/me`, write **dedicated authentication/authorization tests**: unauthenticated requests receive no personal data, and user A cannot read user B's or another tenant's resources. Never treat a `CORP: same-origin` header test as a substitute for permission testing.

### 16.3. Reactive — WebTestClient

```java
webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/isolated/demo")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin")
    .expectHeader().valueEquals(
        "Cross-Origin-Embedder-Policy", "require-corp");

webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/classroom/live")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().doesNotExist(
        "Cross-Origin-Embedder-Policy");

webTestClient.get().uri("/assets/public/logo.png")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Resource-Policy", "cross-origin");
```

`mockUser` can be imported from `SecurityMockServerConfigurers` in `spring-security-test`. Add tests verifying `/isolated/**` does not accidentally match `/isolated-legacy/**`, and that pages with no real need **do not inadvertently receive strict COEP**.

## 17. Browser Testing: Real Behavior Differs from HTTP Responses

HTTP tests prove headers are emitted, yet a valid-looking policy can still:

- Lack support in a given browser/version.
- Conflict with SDKs, iframes, popups, cookies, or caching.
- Cause functional failures while the backend still returns `200 OK`.

Therefore, test in target browsers (Chromium, Firefox, WebKit, and real Safari/devices when within product scope).

### 17.1. Public Resources from Two Origins

Lab under your control:

- Page `http://localhost:8080/isolated/demo` with `COOP: same-origin` and `COEP: require-corp`.
- Image `http://localhost:9090/public/chart.png` served by server B.

Page A loads:

```html
<img
  id="plain"
  src="http://localhost:9090/public/chart.png"
  alt="Plain image">

<img
  id="cors"
  src="http://localhost:9090/public/chart.png"
  crossorigin="anonymous"
  alt="Image via CORS">
```

| Headers on resource B | `plain` (`no-cors`) | `cors` (`cors`) |
| --- | --- | --- |
| No CORP, no CORS | May be blocked by COEP | Blocked by CORS. |
| `CORP: cross-origin`, no ACAO | Can load | Still needs CORS. |
| Valid ACAO, no CORP | May still be blocked by COEP | Can load. |
| Both CORP and CORS valid | Can load | Can load. |

**A positive control is mandatory.** A `404` image also has `naturalWidth === 0`. Before concluding the browser blocked due to COEP, verify a valid PNG, status/headers on the **image response**, and Console output naming the right mechanism.

### 17.2. OAuth Popups

Inspect the page actually calling `window.open`, the IdP/popup's policies across redirects, and `window.opener` state. If `window.open()` returns `null`, it could be a popup blocker or `noopener` rather than COOP alone.

When popups fail, test **top-level redirect** or backend-completion fallbacks. Never drop `state`/PKCE or send tokens via `postMessage("*")` just to make tests pass.

### 17.3. Camera/Microphone

Check:

```javascript
const policy = document.permissionsPolicy ?? document.featurePolicy;
const canAskCamera =
  policy && typeof policy.allowsFeature === "function"
    ? policy.allowsFeature("camera")
    : null;

console.log("Camera policy:", canAskCamera);
```

`null` means **undetermined via the current inspection API**, not "allowed". `true` only means the policy does not block; the user must still consent and the browser/OS must support the hardware. Never automatically activate real cameras or microphones in CI without explicit test/permission setup.

### 17.4. Cross-Origin Isolation

```javascript
console.table({
  secureContext: window.isSecureContext,
  isolated: window.crossOriginIsolated,
  sharedArrayBuffer:
    typeof SharedArrayBuffer === "function"
});
```

Run the SharedArrayBuffer-dependent engine only when **all required capabilities are present**; if a verified basic mode exists, fall back to it. Never let the server return private data merely because JS reports `isolated: true`.

## 18. Playwright: Testing the Functional Contract

Playwright TypeScript example for a simulation page with engine selection:

```typescript
import { test, expect } from "@playwright/test";

test("selects engine according to real browser capabilities", async ({ page }) => {
  await page.goto("http://localhost:8080/isolated/demo");

  const capability = await page.evaluate(() => ({
    secure: window.isSecureContext === true,
    isolated: window.crossOriginIsolated === true,
    sab: typeof SharedArrayBuffer === "function",
    worker: typeof Worker === "function"
  }));

  const advanced =
    capability.secure &&
    capability.isolated &&
    capability.sab &&
    capability.worker;

  await expect(page.locator("#engine-mode"))
    .toHaveText(advanced ? "parallel" : "basic");
});
```

The test assumes the UI renders `#engine-mode` with `parallel` or `basic`. **Satisfying this prerequisite does not guarantee the algorithm executes accurately.** Verify simulation outputs against known test inputs, compare basic vs. parallel modes, and check error handling.

If an environment commits to **mandatory isolation**, add a dedicated assertion that `crossOriginIsolated === true`. Do not let a fallback make misconfigured environments pass silently.

### Testing Camera and Iframe Scenarios

Split into three assertion groups:

1. Parent page has **`Permissions-Policy` and CSP `frame-src`** matching the HTTP contract.
2. Browser actually **renders the iframe** and loads permitted scripts/resources.
3. In a controlled environment with fake media devices / pre-granted test permissions, the widget can use media; when the user denies, the UI displays the appropriate state.

**Do not treat an "iframe visible" test as proof that camera permissions work.** Nor activate real user hardware during test runs.

## 19. Layer-by-Layer Debugging Instead of Loosening Policies Indiscriminately

| Symptom | First step to inspect | Appropriate fix |
| --- | --- | --- |
| Popup opens yet callback cannot message back | Opener/popup COOP, `noopener`, redirects, `window.opener` | Narrow exception or remove opener reliance. |
| `window.crossOriginIsolated` is `false` | Top-level COOP/COEP, HTTPS, iframes/ancestors, browser support | Fix policy/preconditions of the page needing isolation. |
| CDN image returns `200` yet fails to render | Page COEP, image response CORP, request mode, CSP `img-src` | Proper CORP on public asset or valid CORS mode. |
| JSON `fetch` fails CORS | ACAO, `Origin`, preflight, credentials, CSP `connect-src` | Route-scoped CORS processor; keep authorization. |
| Meeting iframe is blank | CSP `frame-src`, `frame-ancestors`/XFO, COEP, redirects | Determine framing vs. resource blocking. |
| Iframe renders yet mic does not work | `Permissions-Policy`, iframe `allow`, HTTPS, user/OS permissions | Permit exact origin/feature and request permission on user gesture. |
| Account page displays on an external origin | Backend auth, CSP `frame-ancestors`/XFO, image CORP, caching | Fix authorization first; pick targeted headers. |
| Java tests pass yet production fails | Gateway/CDN/proxy, duplicate headers, caching, path rewrites | Inspect final responses received by browsers. |
| UI demands loosening CORS on private API | Business need and actual trust boundaries | Split approved endpoints or use BFF; never reflect arbitrary Origin. |

### HTTP `200` and "Usable" Are Two Different Outcomes

With COEP/CORP/CORS/CSP, browsers can receive HTTP `200 OK` yet refuse to expose the response to the document. Conversely, a `404` or MIME error can keep a resource from rendering **for reasons unrelated to policy**.

To prove enforcement:

- Have a valid resource and a scenario **permitted to load successfully**.
- Have a **blocked** case with clear comparative headers/conditions.
- DevTools Network and Console confirm the exact cause.
- Tests never rely on flaky CDNs or nonexistent sample URLs.

## 20. Exception Governance: Evidence, Expiration, and Ownership

A policy exception is a **deliberate security decision**, not a config line copied and forgotten.

Sample exception record:

```text
ID: WEB-POLICY-EXAMPLE-01
Feature: Partner A OAuth popup
Opener route: /auth/popup-launcher
Related data: auth session, no tokens sent via postMessage
Baseline policy: COOP same-origin on sensitive pages
Proposed exception: COOP same-origin-allow-popups on exact opener
Reason: Current SDK requires opener relationship
Partner origin: <actual approved origin>
Mitigations: state + PKCE + backend validation + event.origin/source
Testing: browser matrix, redirects/callback, rejected origins
Owner: <responsible team>
Review date: <specific milestone>
Revocation condition: migrate to top-level redirect / backend completion
```

**Never treat exceptions as permanent.** Once a library is replaced or a feature is retired, revoke the broader config and verify routes no longer depend on it.

### Partners and Resource Contracts

If a partner CDN must serve an image for a `COEP: require-corp` page, agreements should clarify:

- Which URLs/prefixes are **public assets**.
- For `no-cors` requests, which resource responses emit `Cross-Origin-Resource-Policy: cross-origin`.
- For `cors`, which origins ACAO permits.
- Whether caching, redirects, or error statuses alter headers.
- When changing CDN hosts or SDK versions, who re-runs browser regressions.

You cannot satisfy COEP solely by editing Spring code on the **HTML page** when target resources are managed by a partner.

## 21. Phased Rollout and Impact Measurement

Recommended deployment workflow:

1. **Data inventory:** public, internal, user/tenant, secrets; identify response owners.
2. **Feature inventory:** OAuth popups, camera/mic, iframes, APIs, CDNs, workers, simulations.
3. **Map trust boundaries:** top-level, iframes, API origins, site/subdomains, CDNs, IdPs.
4. **Design policy map:** which routes emit which headers, why, and which features may degrade.
5. **Write server tests:** Spring Security matchers, headers, access controls, CSRF, and caching as required.
6. **Browser tests:** Chromium/Firefox/WebKit; real Safari/iOS/devices if within committed support scope.
7. **Verify across infrastructure:** ingress, reverse proxies, CDNs, redirects, error responses, caches, duplicate headers.
8. **Canary and monitor:** track aggregate popup login success rates, asset load errors, `crossOriginIsolated`, and hardware error rates.
9. **Re-evaluate exceptions:** fix the right route or resource owner; never turn off all security headers.

### What Telemetry Should and Should Not Record

**Record appropriately while respecting privacy:** browser engine/version, functional route group, feature detection flags, counts of COEP/CORP/CORS errors, basic-mode fallback counts, OAuth completion rates.

**Do not record:** tokens, verification codes, cookies, session IDs, URLs/queries holding private data, or user audio/video. Telemetry collection must comply with the system's data protection policy.

### Narrow Rollback

If an optional CDN library is incompatible with `require-corp`, fix the resource or drop that library individually. If a **feature strictly requires isolation**, never roll back by deleting COEP while still running the isolation-dependent engine; fall back to a safe basic mode or suspend that feature.

If an OAuth popup loses its opener, fix only the **opener page/flow** rather than lowering COOP across all account and admin pages.

## 22. Anti-Patterns to Avoid

### "Enable every strict policy on every URL"

This can break video/iframes/popups and SDKs while **making personal data no safer** if backend authorization remains flawed. Always start from the data/feature map.

### "Use `CORP: cross-origin` to fix `fetch` CORS errors"

CORP primarily affects certain `no-cors` requests; CORS `fetch` still requires valid CORS. Never substitute CORP for ACAO.

### "Set `Permissions-Policy: camera=()` and expect `allow="camera"` to work"

Iframes cannot override ancestor prohibitions. Allow the **exact origin and feature** on the parent page, while still requiring user consent.

### "Allow `Access-Control-Allow-Origin: *` and credentials on private APIs"

Credentialed CORS forbids wildcard ACAO, and widening origins creates risk. CORS does not replace authorization; use explicit endpoints/methods/origins plus proper CSRF/sessions.

### "COOP+COEP alone makes all CDN resources load"

`COEP: require-corp` requires cross-origin resources to opt in properly (via CORP or CORS where applicable). Inspect **resource responses** and request modes.

### "Browser supports the header, so the feature is secure"

Browsers still depend on HTTPS, cookies, permissions, API availability, iframe policies, and JS behavior. HTTP header tests do not replace browser tests.

### "On error, call `disable()` on all security headers"

Inappropriate. `headers(...disable())` can disable HSTS, XFO, `nosniff`, and other protections. Fix the **right header, right route, or right resource owner**.

## 23. Scenario Exercises

**Exercise A — Classification and scoping.** A platform has public logos, user avatars, tenant reports, and a partner JSON catalog. Choose CORP/CORS for each, and identify where authorization and private caching are mandatory.

**Exercise B — OAuth vs. isolation conflict.** `/isolated/simulator` needs `COOP: same-origin`, yet a button on that page calls `window.open` to log in via a cross-origin IdP. Why does putting `same-origin-allow-popups` only on the callback URL fail to restore the opener? Propose architectural or flow changes.

**Exercise C — Classroom camera.** Parent page sends `Permissions-Policy: camera=()` and embeds an iframe with `allow="camera"`. Why can't the widget use the camera under this policy? Write an allowlist header for the partner origin and list remaining checks.

**Exercise D — CDN under COEP.** An isolated page loads a cross-origin `no-cors` PNG; the CDN returns only `Access-Control-Allow-Origin`. Explain the error and two proper fixes. Why must `CORP: cross-origin` never be added across all account APIs?

**Exercise E — Session-based API.** A partner SPA wants to call `/api/me` using cookies. List the questions about data, trust boundaries, cookies, CORS credentials, CSRF, and authorization to evaluate before approving.

**Exercise F — Is `same-site` safe?** A system has `static.example.com` and `uploads.example.com`; the uploads subdomain lets users upload arbitrary HTML. For account images, why might `CORP: same-site` be broader than desired?

**Exercise G — Testing.** MockMvc confirms `COEP: require-corp` on `/isolated/**`, yet browsers still report a CDN image blocked. Design positive/negative tests and identify which server needs changes.

**Exercise H — Servlet/Reactive architecture.** A Servlet module sets `COOP: same-origin-allow-popups` on `/auth/popup-launcher`. Port the intent to WebFlux using the matching components; distinguish header writers and matchers.

**Exercise I — Rollback.** After enabling COEP, an analytics SDK breaks across all browsers while the isolation-dependent simulation still runs. What mitigation plan protects the primary feature without turning off COEP site-wide?

### Solution Hints

- **A:** public logos can use `CORP: cross-origin`; avatars/reports can use `same-origin` and must check user/tenant permissions and appropriate caching; catalog uses a CORS allowlist for `fetch`.
- **B:** COOP on the page **actually acting as opener** governs window relationships; move to top-level OAuth redirect, backend completion, or a separately evaluated launcher page.
- **C:** ancestor `camera=()` blocks the iframe; use allowlist `camera=(self "https://meeting.partner.example")` and `allow`, checking HTTPS and user/OS permissions.
- **D:** `no-cors` needs permitting CORP on the PNG response, or switching to `cors` with `crossorigin` and valid ACAO; never expose private APIs.
- **E:** personal data needs backend authorization; explicit CORS origin and credentials only if truly required; check `SameSite`, third-party cookies, `Secure`, and CSRF.
- **F:** same-site can include less-trusted subdomains; private data prefers `same-origin` and server authorization.
- **G:** verify valid PNG, HTTP 200, CDN response, mode, and Console; add a control case loading successfully with proper CORP/CORS.
- **H:** use `ServerHttpSecurity`, `SecurityWebFilterChain`, `StaticServerHttpHeadersWriter`, and `PathPatternParserServerWebExchangeMatcher`.
- **I:** remove/swap only the analytics SDK, migrate assets to CORP/CORS compatibility, or degrade non-essential features; keep isolation where genuinely required.

## 24. Policy Acceptance Checklist

| Condition | Required evidence |
| --- | --- |
| Data classified | Owners, sensitivity, tenant/user scope, and response emission points. |
| Features identified | Needs for popups, iframes, APIs, cameras, CDNs, workers, isolation, and fallbacks. |
| Policies placed properly | COOP/COEP on documents; CORP on resources; CORS on APIs; Permissions-Policy on relevant pages. |
| Not overly broad | No wildcard credentialed CORS; no indiscriminate `CORP: cross-origin` on private assets; no site-wide camera access. |
| Backend remains the permission boundary | Object/tenant authorization, CSRF, sessions, and caching tested independently. |
| Chains match accurately | Matchers, ordering, and response headers verified with MockMvc/WebTestClient. |
| Browser behavior verified | Popups/callbacks, iframes, cameras, `crossOriginIsolated`, and CDN resources across target browsers. |
| Positive/negative tests included | Never use 404 images or popup blockers as proof of policy blocking. |
| Compatibility decisions recorded | Supported browsers/versions, fallbacks, or fail-closed behaviors defined. |
| Exception owners assigned | Rationale, URL/origin scope, tests, review dates, and revocation criteria. |
| Proxies/CDNs consistent | Final responses verified after redirects, caches, and CDNs with no unintended duplicates. |
| Narrow rollback | Capable of adjusting the exact feature/route without turning off core defenses. |

## 25. Conclusion

**Choosing security policies based on actual data and needed features is a far more important security design step than copying a header list.**

One system might need `COOP: same-origin` for a simulation page, a `same-origin-allow-popups` exception for one OAuth launcher page, `COEP: require-corp` for isolated areas, `CORP: cross-origin` for public images, `CORP: same-origin` for private images, a CORS origin allowlist for a catalog API, and `Permissions-Policy` for camera/microphone **only in the classroom**. There is no reason to apply all of those values to every URL.

With **Spring Security Servlet and Reactive/WebFlux**, follow the chain: **classify data → identify flows and origins → choose minimal per-response policies → configure the right security chains → maintain authentication/authorization/CSRF/sessions → test HTTP and browsers → monitor and narrow exceptions**.

What never changes in any case: **browser headers are supplementary defense layers; they never replace server access controls and never justify skipping core security steps to fix a functional bug**.

### References

- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): security headers and configuring with `HttpSecurity`.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): header writers and `ServerHttpSecurity` configuration.
- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): relationships between top-level windows.
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): cross-origin resources and isolation.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): policies on resource responses.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): `cors` requests, preflight, and credentials.
- [MDN — Permissions-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy): controlling browser features per document/iframe.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): limiting source URL disclosure.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): script, image, frame, connect, and context-based policies.
- [MDN — Window.crossOriginIsolated](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated): inspecting isolation conditions in browsers.
