# HPKP, Feature-Policy, and Browser Policies That Have Changed

> **Chapter:** Upgrades and Compatibility  
> **Scope:** HTTP and browser protection in Spring Security (Servlet and Reactive/WebFlux).  
> **Goal:** Identify obsolete mechanisms, understand syntax and behavioral differences of replacement policies, migrate configurations safely, and verify real browser behavior.

## 1. Why Must a Spring Security Upgrade Also Inspect Browser Policies?

An application may still start cleanly after upgrading Spring Security while its HTTP response headers no longer carry the same meaning. Some browsers **dropped support** for legacy mechanisms; some headers were **renamed along with syntax changes**; other mechanisms still exist yet are not auto-configured by Spring Security because they depend on application specifics.

Three layers must be separated:

1. **Server emits headers:** Spring Security, reverse proxies, CDNs, or gateways may all contribute to the response.
2. **Browser parses and enforces:** seeing a header in the Network tab is not enough to prove the browser enforces the policy.
3. **Application functions properly:** an overly strict policy can block cameras, embedded maps, payments, scripts, iframes, or break login flows.

The table below guides triage when auditing legacy configurations:

| Mechanism | Current status and meaning | Action |
|---|---|---|
| `Public-Key-Pins` (HPKP) and `Public-Key-Pins-Report-Only` | HTTP public-key pinning is obsolete; Chrome removed support and Firefox removed it in version 72. | Stop emitting the header; manage certificates, HTTPS/HSTS, Certificate Transparency (CT), and certificate issuance monitoring. |
| `Feature-Policy` | Replaced by **Permissions Policy**; HTTP header syntax also changed. | Migrate to `Permissions-Policy` and check directive support on target browsers. |
| `Expect-CT` | Obsolete; Chromium removed it in version 107 once CT enforcement moved to browser policy. | Do not deploy newly; monitor CT and certificate issuance/revocation processes. |
| `X-XSS-Protection` | Legacy XSS filters can cause side effects; modern browsers do not rely on this mechanism. | Use output encoding/escaping and appropriate CSP. `X-XSS-Protection: 0` in modern Spring Security defaults is intentional. |
| `X-Frame-Options` | Still useful for compatibility; CSP `frame-ancestors` expresses embedding policy more flexibly. | Keep the mechanism suited to target browsers, aligned with `frame-ancestors`. |
| `Referrer-Policy`, CSP, COOP/COEP/CORP | Active policies controlling information leaks, resource loading, and context isolation. | Design per business requirements and browser support; test before enabling strict restrictions. |

**No single new header replaces HPKP, Feature-Policy, and all legacy headers wholesale.** Each policy protects a distinct boundary.

## 2. HPKP: Why Was Public-Key Pinning Removed?

### 2.1. What Problem Did HPKP Try to Solve?

In standard HTTPS, a browser trusts a certificate when its chain leads to a trusted CA and satisfies TLS rules. HPKP (RFC 7469) added a constraint: after receiving the `Public-Key-Pins` header over a valid HTTPS connection, the browser cached accepted public-key (SPKI) hashes for the host for `max-age`.

The intent was to reduce risk from mis-issued certificates signed by a trusted CA. However, pinning the wrong key or losing access to backup keys could **lock users out of the website**, even when the server held a valid TLS certificate. It also created a *hostile pinning* risk: an attacker with temporary control over a server could cause browsers to cache pins causing prolonged outages.

Due to low adoption and operational hazards, Chrome removed HPKP; Firefox 72 (January 7, 2020) also stopped honoring both `Public-Key-Pins` and `Public-Key-Pins-Report-Only`.

### 2.2. Migrating Off HPKP

**Do not copy legacy HPKP configs into newer Spring Security projects.** Spring Security's reference docs may still show Servlet HPKP APIs for legacy compatibility, yet Spring Security itself advises against using them. The mere existence of a configuration method **does not mean browsers enforce the header**.

Measures to combine instead:

- **HTTPS and HSTS:** redirect HTTP to HTTPS; use `Strict-Transport-Security` so browsers avoid HTTP on future visits. HSTS prevents protocol downgrade—it does **not** pin certificates and does **not** replace HPKP 1:1.
- **Certificate management:** automated renewal, private-key hygiene, checking expiration, CA chains, hostnames, and key-rotation plans; rapid revocation response.
- **Certificate Transparency:** monitor CT logs to detect unexpected certificates issued for your domain. This is monitoring/detection, **not** client-side key pinning.
- **DNS CAA (where appropriate):** restrict which CAs may issue certificates via DNS policy; does not replace CT or browser certificate checks.
- **Remove `Expect-CT` if still present:** older docs once recommended `Expect-CT` as an HPKP replacement; that header is now obsolete too and should not be a new migration target.

Example HSTS typically emitted by Spring Security on **HTTPS responses**:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

`includeSubDomains` is appropriate only when **every related subdomain properly serves HTTPS**. For HSTS preload, evaluate enrollment requirements and rollback difficulty before enabling mechanically. Plain HTTP responses are never where browsers learn trustworthy HSTS policies.

## 3. From Feature-Policy to Permissions-Policy

### 3.1. Header Syntax Changed

`Feature-Policy` previously governed browser API permissions such as geolocation, camera, microphone, autoplay, or fullscreen. Its successor is **Permissions Policy**, using a new HTTP header syntax of the form `directive=(allowlist)`.

**Old (for recognizing during system audits only):**

```http
Feature-Policy: geolocation 'self'; camera 'none'; microphone 'none'
```

**New:**

```http
Permissions-Policy: geolocation=(self), camera=(), microphone=()
```

Key syntax rules:

| New syntax | Meaning |
|---|---|
| `geolocation=()` | Grants geolocation API access to no origins within policy scope. |
| `geolocation=(self)` | Allows only the current origin under this policy. |
| `geolocation=(self "https://maps.example")` | Allows the current origin and the listed origin to use the feature, if other conditions permit. |
| `camera=*` | Does not restrict camera by origin via this directive; **does not** auto-grant user permission. |
| `camera=(), microphone=()` | Blocks both camera and microphone via Permissions Policy. |

The new header uses **commas** to separate directives; URL origins are **quoted** inside allowlists. You cannot simply rename the header while keeping `geolocation 'self'` from the old syntax.

Directive names and support levels vary across browsers and versions. Never treat one sample header as an exhaustive list of lockable APIs; confirm specific directives on supported browsers.

### 3.2. The Header Does Not Auto-Grant Permissions to JavaScript

Permissions Policy sets only an **upper bound** on whether a feature may be used. For example, `geolocation=(self)` neither bypasses user permission prompts nor overrides HTTPS/secure-context requirements.

For cross-origin iframes, consider all of the following together:

- The parent document's `Permissions-Policy` header: the iframe's origin must fall within the allowed scope.
- The `allow` attribute on the `<iframe>` element itself: must grant the corresponding permission to the iframe.
- The inner iframe document's headers, user consent, and relevant API conditions.

Example of a page explicitly allowing an embedded map iframe to use geolocation:

```http
Permissions-Policy: geolocation=(self "https://maps.example"), camera=(), microphone=()
```

```html
<iframe
  src="https://maps.example/widget"
  title="Delivery pickup map"
  allow="geolocation https://maps.example">
</iframe>
```

This example uses a placeholder domain; real apps must substitute a verified provider origin. An iframe cannot exceed the parent page's header policy. **Notable detail:** the HTML `allow` attribute still uses the older space-separated style, differing from the `Permissions-Policy` HTTP header syntax.

### 3.3. Why Is It Dangerous When Browsers Ignore Legacy Headers?

An app may emit `Feature-Policy: camera 'none'` and show it in DevTools while target browsers fail to block the feature as expected. Conversely, an app embedding iframes can break when switching to `Permissions-Policy: geolocation=()` if all child frames are blocked.

Upgrades must therefore verify **two types of outcomes**: accurate response header values and real API behavior tests in browsers.

## 4. Spring Security Configuration for Servlet and Reactive

### 4.1. Know Which Defaults Are Already Included

In its default headers configuration, Spring Security emits headers such as:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Frame-Options: DENY
X-XSS-Protection: 0
```

HSTS is added only on HTTPS responses. This is an **example of defaults per Spring Security docs**; verify real responses because proxies, multiple filter chains, or customizations can alter outputs.

Spring Security **does not auto-select** `Permissions-Policy` or CSP for an app: those depend on camera, location, iframe, script source, and asset requirements. Keep safe defaults; add or adjust only the needed directives, and avoid disabling all security headers to resolve one conflict.

### 4.2. Servlet: `HttpSecurity`

The Java snippet below illustrates header configuration inside an existing `SecurityFilterChain` (using the lambda API of modern Spring Security releases):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BrowserPolicyServletConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        // Retain the application's authentication, authorization, CSRF, and session config.
        http.headers(headers -> headers
            .permissionsPolicy(permissions -> permissions
                .policy("geolocation=(self), camera=(), microphone=()")
            )
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'none'"
                )
            )
        );

        return http.build();
    }
}
```

This illustrative policy forbids embedding the page in iframes and permits scripts only from self-origin. Before deploying with CDNs, payment widgets, or inline scripts, build CSP from actual asset inventories and consider starting in `Content-Security-Policy-Report-Only` mode. When an application already defines a `SecurityFilterChain`, integrate `headers(...)` into the existing bean rather than adding an unintended overlapping filter chain.

### 4.3. Reactive/WebFlux: `ServerHttpSecurity`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class BrowserPolicyWebFluxConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        // Retain the WebFlux app's authentication, authorization, and CSRF config.
        http.headers(headers -> headers
            .permissionsPolicy(permissions -> permissions
                .policy("geolocation=(self), camera=(), microphone=()")
            )
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'none'"
                )
            )
        );

        return http.build();
    }
}
```

Servlet uses `SecurityFilterChain`/`HttpSecurity`, whereas WebFlux uses `SecurityWebFilterChain`/`ServerHttpSecurity`. Although the header DSLs look similar, never mix types, filters, or testing tools across stacks. The `permissionsPolicy(...).policy(...)` API is documented in Spring Security for both stacks.

**Reverse proxy note:** if Nginx, an API gateway, or a CDN also writes `Permissions-Policy`/CSP, audit responses at the public edge. Duplicate or overwritten headers can produce an unintended effective policy even when the application config is exact.

## 5. Related Policies to Review During Upgrades

Do not lump every HTTP security header into a single vague “browser protection” bucket:

| Policy | Primary defense | Upgrade notes |
|---|---|---|
| `Strict-Transport-Security` (HSTS) | Reduces risk of HTTP downgrade after a host is known HTTPS. | Meaningful only over trusted HTTPS; watch subdomains and preload. |
| `Content-Security-Policy` (CSP) | Restricts script sources, resources, objects, and framing. | Start with `Report-Only`, then enforce; CSP does not replace output encoding/escaping or app-level XSS fixes. |
| CSP `frame-ancestors` | Restricts origins permitted to embed the page. | Can pair with `X-Frame-Options` for older browsers; keep policies consistent. `frame-ancestors` is unsupported in `<meta http-equiv>`. |
| `Referrer-Policy` | Limits URL info sent in `Referer`. | E.g., `strict-origin-when-cross-origin`; choose a level fitting SSO/analytics rather than relying on browser defaults. |
| `X-Content-Type-Options: nosniff` | Prevents browsers from MIME-sniffing certain resources. | Serve JS/CSS/files with accurate `Content-Type`; wrong MIME types can block assets. |
| `Cross-Origin-Opener-Policy` (COOP) | Isolates browsing context groups/window relationships across origins. | Test SSO/OAuth popups, payment windows, and features needing `window.opener`. |
| `Cross-Origin-Embedder-Policy` (COEP) and `Cross-Origin-Resource-Policy` (CORP) | Governs loading/embedding cross-origin assets under isolation. | Can break third-party images, fonts, and scripts; pair with CORS and test on real assets. |

### Common Misconceptions

- **“Enabling `Permissions-Policy` removes the need for CORS.”** False: CORS controls cross-origin JavaScript reads; Permissions Policy limits browser feature access. They are independent decisions.
- **“CSP `frame-ancestors 'none'` equals `camera=()`.”** False: one controls page framing; the other controls camera access.
- **“HSTS replaces HPKP.”** False: HSTS enforces HTTPS transport in browsers; HPKP pinned accepted public keys.
- **“Re-add `X-XSS-Protection: 1; mode=block` for extra security.”** Advised against: legacy XSS filters had compatibility flaws and occasionally introduced vulnerabilities. Spring Security emits `0` by default; CSP and output encoding are the primary path.
- **“The server emitted the header so we are protected.”** False: confirm browser support for the directive, absence of conflicting policies, and that behavior is actually constrained.

## 6. Migrating a Real-World Application

Suppose an admin portal previously used HPKP, `Feature-Policy`, an embedded map iframe, and CDN-hosted JavaScript.

**Step 1 — Inventory responses outside the app.** Inspect representative URLs: HTML pages, login, APIs, redirects, 403/500 responses, static files, and proxy responses. Record present headers and which layer emits them. For example:

```bash
curl -sSI https://app.example.test/
curl -sSI https://app.example.test/login
```

`-I` sends a HEAD request: if an endpoint behaves differently on GET, use GET with `-D -` to inspect headers. `example.test` is illustrative only; use real staging URLs when testing.

**Step 2 — Classify and update policies.** Remove obsolete HPKP/`Expect-CT` headers across every layer; convert `Feature-Policy` syntax to `Permissions-Policy`. Allow geolocation only for approved origins; enable camera/microphone only where genuinely needed. Do not accidentally drop defaults like HSTS and `nosniff`.

**Step 3 — Verify business impact.** Map widgets need matching iframe `allow` attributes. Login pages and OAuth flows can be affected by COOP or `frame-ancestors`; systems requiring third-party embedding will break under `frame-ancestors 'none'`. Adjust policies to real workflows.

**Step 4 — Observe before enforcing strictly.** For new CSPs, consider `Report-Only` and triage violations from critical pages before enforcing. There is no universal “report-only mode” across every header: `Permissions-Policy` must be evaluated via browser scenarios and API behavior.

**Step 5 — Roll out incrementally and measure errors.** Watch console violations (permissions policy, CSP), frontend error rates, iframe/camera/geolocation behavior, and CDN/proxy overrides. Maintain a rollback plan if a policy breaks essential features.

### Minimal Test Suite

| Scenario | Verification required |
|---|---|
| Normal HTTPS page | `Permissions-Policy` has valid syntax; HSTS, `nosniff`, and expected defaults remain intact. |
| Initial HTTP request | Redirects to HTTPS per deployment architecture; do not expect browsers to learn HSTS from HTTP responses. |
| Blocked camera | Page JavaScript cannot access camera due to policy; test on browsers supporting the directive. |
| Same-origin geolocation | Still works when user consents and API conditions are met; do not confuse user denial with policy blocks. |
| Cross-origin map in iframe | Allowed origin appears in both parent header and `allow`; geolocation verified directly. |
| Unauthorized framing attempt | `frame-ancestors`/`X-Frame-Options` blocks unauthorized embedders. |
| Pages using CDNs, SSO/OAuth popups | Scripts, images, popups, and login still work under chosen CSP/COOP. |
| Target Firefox and Chromium | Do not expect HPKP; test both header values and actual behavior rather than responses alone. |

Example Servlet response header check with Spring Security Test / MockMvc:

```java
mvc.perform(get("/"))
    .andExpect(header().string(
        "Permissions-Policy",
        "geolocation=(self), camera=(), microphone=()"
    ));
```

In WebFlux, use `WebTestClient` to verify the equivalent header. These HTTP tests **verify only that the server emits the header**, since MockMvc/`WebTestClient` do not execute browser APIs; add real browser tests whenever camera, geolocation, or iframe rules affect features.

## 7. Quick Diagnosis When Policies Cause Errors

| Symptom | Cause to investigate | How to verify |
|---|---|---|
| `Feature-Policy` still in response yet Chrome/Firefox ignore it | Obsolete syntax / differing support. | Check `Permissions-Policy` in Network, verify directive compatibility, test API behavior. |
| Geolocation in iframe fails | Parent header omits iframe origin, missing `allow`, or user denied permission. | Inspect parent header, `allow`, console, and browser permission prompts together. |
| Browser reports `script-src` violation after upgrade | CSP too strict for inline scripts, nonces, or CDNs. | Check actual script sources, log `Report-Only`, apply nonces/hashes where appropriate. |
| Page cannot be embedded | `frame-ancestors 'none'` or `X-Frame-Options: DENY`. | Review valid embedding requirements and align both policies. |
| Multiple differing `Permissions-Policy` headers | Both app and proxy/CDN emit the header. | Compare internal app responses with public responses; designate one owner and merge rules. |
| Scanner warns about missing HPKP/`Expect-CT` | Outdated scanner ruleset. | Cross-check browser support status and Spring Security docs; document removal rationale. |

## 8. Applied Exercise

A legacy Spring MVC application returns:

```http
Public-Key-Pins: pin-sha256="(old-value)"; max-age=5184000
Feature-Policy: geolocation 'self'; camera 'none'
X-XSS-Protection: 1; mode=block
```

New requirement: an embedded map from `https://maps.example` is allowed to use geolocation after user consent; camera must remain blocked; the system serves over HTTPS.

**Sound approach:**

1. Remove `Public-Key-Pins` emission and audit gateway/CDN header rules; strengthen TLS, HSTS, and CT monitoring.
2. Replace the legacy header with `Permissions-Policy: geolocation=(self "https://maps.example"), camera=()`.
3. Add `allow="geolocation https://maps.example"` to the map iframe and test in real browsers; the header does not waive user location prompts.
4. Verify Spring Security's `X-XSS-Protection: 0` default and deploy an appropriate CSP rather than retaining legacy XSS filter settings out of habit.
5. Test public responses across both success and error paths, plus iframe behavior after deploying to staging.

**Self-check question:** If an iframe has `allow="geolocation"` while the parent page returns `Permissions-Policy: geolocation=()`, can the iframe use geolocation? **No.** An iframe's `allow` attribute cannot re-open a feature already blocked by the parent header.

## 9. Pre-Completion Upgrade Checklist

- [ ] No longer emitting HPKP or `Expect-CT` solely to satisfy legacy config checkers.
- [ ] Migrated required `Feature-Policy` rules to valid `Permissions-Policy` syntax.
- [ ] Confirmed features needed inside iframes are permitted in both the header and `allow`.
- [ ] Preserved or intentionally tuned Spring Security defaults.
- [ ] Verified CSP, HSTS, frame policies, and isolation headers do not break critical workflows.
- [ ] Compared internal responses against public responses through proxies/CDNs.
- [ ] Tested actual behavior in supported browsers, not just header presence.
- [ ] Prepared monitoring and a rollback path to the prior safe configuration.

## References

- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default header set and HPKP evaluation.
- [Spring Security — Servlet security headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuration DSL for `HttpSecurity`.
- [Spring Security — Reactive security headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): configuration DSL for `ServerHttpSecurity`.
- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy): header syntax, iframes, and policy inheritance.
- [MDN — HPKP](https://developer.mozilla.org/en-US/docs/Glossary/HPKP) and [Firefox 72 release notes](https://developer.mozilla.org/en-US/docs/Mozilla/Firefox/Releases/72): legacy mechanism and removal.
- [MDN — Expect-CT](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Expect-CT) and [X-XSS-Protection](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-XSS-Protection): deprecation status and risks.
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy): `frame-ancestors`, resource-loading policies, and report-only testing.
