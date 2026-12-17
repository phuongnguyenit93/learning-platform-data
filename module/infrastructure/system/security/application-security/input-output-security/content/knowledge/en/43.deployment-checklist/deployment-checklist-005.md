# CORS, CSP, Browser, and Error Handling Checklist

Before releasing a web application, you must simultaneously verify cross-origin resource sharing policies, browser content execution policies, browser protection headers, and how the application handles errors. These controls complement input validation, authorization, and output encoding. Misconfigurations can allow an untrusted website to read responses, allow unintended scripts to run, leak information via error pages, or cause fallback paths to bypass security checks.

The deployment checklist must be applied to every environment and every actual termination point: frontend, API, reverse proxy, CDN, gateway, and file-serving services. Never assume application-level configurations are automatically preserved after passing through a proxy or CDN. Inspect the final response received by the browser, including redirects, error responses, preflights, and cached content.

## 1. Pre-Deployment Preparation

Before inspecting individual headers, compile a list of origins, data flows, and output points:

- List origins of the frontend, API, identity provider, upload service, CDN, and third-party systems called directly by the browser.
- Distinguish origins by scheme, hostname, and port. `https://app.example.test` and `https://api.example.test` are two different origins; HTTP and HTTPS origins are also different.
- List endpoints using cookies/sessions, bearer tokens, personal data, uploads, downloads, and state-changing operations.
- Identify which endpoints require cross-origin browser calls and which are strictly server-to-server.
- Document development, staging, and production environments and how separate allowlists are configured for each.
- Identify which component emits each header: application, framework, ingress, reverse proxy, CDN, or API gateway.
- Identify error handlers, error pages, logging pipelines, telemetry systems, and fallback mechanisms.
- Record current headers and actual browser behavior before making changes to establish a baseline.

Never use test origins, broad wildcards, or production credentials in public test environments. Deployment configurations should be managed with version control, code review, and automated checks.

## 2. CORS Checklist

Cross-Origin Resource Sharing (CORS) is a browser mechanism used to decide whether JavaScript from one origin may read the response of a cross-origin request. CORS is not an authentication mechanism, does not grant resource access permissions, and does not replace server-side authorization. A non-browser client or a user calling the API directly can still send requests to the server; the server must independently authenticate and authorize requests.

### 2.1 Origin Allowlist

- [ ] Allow only approved origins with a documented business need.
- [ ] Match origins strictly by scheme, hostname, and port; do not use substring checks such as `endsWith("example.com")` without hostname boundaries.
- [ ] Do not arbitrarily reflect the request's `Origin` value into `Access-Control-Allow-Origin`.
- [ ] Do not use `Access-Control-Allow-Origin: *` on credentialed responses.
- [ ] Do not allow the `null` origin unless a specific use case is evaluated and separately controlled.
- [ ] Do not allow user-supplied `Origin` values into dynamic allowlists or configurations updated without review controls.
- [ ] Use HTTPS for production origins and remove development origins from production configurations.
- [ ] Explicitly define behavior for requests without an `Origin` header; do not rely on CORS to decide whether those requests may access resources.

If the application dynamically responds with an allowed origin, the response should include `Vary: Origin` so caches differentiate responses by the `Origin` header. Verify that CDNs and reverse proxies preserve the `Vary` header and use appropriate cache keys. Otherwise, a response generated for one origin could be served to another origin.

Allowlist configuration example:

~~~text
allowedOrigins = {
    "https://app.example.com",
    "https://admin.example.com"
}

if request.origin is in allowedOrigins:
    response.setHeader("Access-Control-Allow-Origin", request.origin)
    response.setHeader("Vary", "Origin")
else:
    do not grant cross-origin read access
~~~

This is illustrative pseudocode. Origin comparisons must use a standard parser or library; never split URL strings manually with regexes.

### 2.2 Credentials and Cookies

- [ ] Only enable `Access-Control-Allow-Credentials: true` for trusted origins that genuinely require browser cookies or credentials.
- [ ] When credentials are enabled, return the specific allowlisted origin; never use wildcard `*`.
- [ ] Session cookies use appropriate attributes: `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, and expiration.
- [ ] Test real cross-site flows with `SameSite=None; Secure` if required; separately assess CSRF risks.
- [ ] Do not treat CORS as CSRF protection. For state-changing requests using cookies, apply appropriate CSRF defenses such as tokens, policy-based `Origin`/`Referer` checks, and `SameSite`.
- [ ] Do not return credentials or tokens in response headers readable by any origin.
- [ ] Do not allow untrusted origins to read data simply because a request does not trigger a preflight.

`Access-Control-Allow-Credentials` only informs the browser that a response may be shared in a credentialed request under CORS policy. It does not prove the caller has permission to access the resource. Authorization must still be enforced per principal and resource at every endpoint.

### 2.3 Methods, Headers, and Preflight

- [ ] Declare only required methods in `Access-Control-Allow-Methods`.
- [ ] Permit only request headers that clients actually need in `Access-Control-Allow-Headers`.
- [ ] Do not use overly broad method/header lists for deployment convenience.
- [ ] Handle `OPTIONS` preflight consistently at the proper responsible layer; do not enforce authentication in a way that blocks legitimate preflights when browsers require preflight before credentialed requests.
- [ ] Do not allow preflight handling to bypass allowlist configuration checks.
- [ ] Never execute state-changing business operations on a preflight request alone.
- [ ] Set `Access-Control-Max-Age` appropriately for how quickly policies may need to change; keep in mind browsers can cache preflight results.
- [ ] Validate `Access-Control-Request-Method` and `Access-Control-Request-Headers` against the permitted lists.
- [ ] Do not reflect all requested headers without checking them.

Preflight is typically an `OPTIONS` request sent by the browser to ask the server whether the intended method and headers are allowed. Preflight does not replace the actual request and is not proof that the user is authenticated. Verify both the preflight response and the actual request response.

### 2.4 Response Headers and Caching

- [ ] `Access-Control-Allow-Origin` carries only policy-compliant values.
- [ ] `Access-Control-Allow-Credentials` is enabled only when needed.
- [ ] `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` do not exceed requirements.
- [ ] `Access-Control-Expose-Headers` exposes only response headers the client needs to read; never expose internal headers or credentials.
- [ ] `Vary: Origin` is applied whenever responses vary by `Origin`.
- [ ] CDN, proxy, and browser caches do not mix responses across origins, users, or tenants.
- [ ] Error responses also have defined CORS behavior; do not inadvertently allow error pages to leak data.
- [ ] Cross-origin redirects are evaluated separately; never infer read permissions at a redirect target from the initial endpoint's CORS headers.

## 3. Content Security Policy (CSP) Checklist

Content Security Policy restricts which sources the browser is allowed to use to load or execute resources. CSP can reduce the impact of certain injection and XSS bugs, but it does not replace output encoding, sanitization, dependency controls, or fixing the root XSS flaw.

### 3.1 Build a Minimal Policy

- [ ] Start from `default-src 'self'` or an equivalently strict baseline matching the architecture.
- [ ] Set `object-src 'none'` if the application does not need plugin objects/embeds.
- [ ] Set `base-uri 'self'` or `'none'` as needed to restrict modifying the base URL.
- [ ] Set `frame-ancestors` to control which websites may embed the application.
- [ ] Set `form-action` to constrain form submission targets.
- [ ] Define `script-src`, `style-src`, `img-src`, `font-src`, `connect-src`, `media-src`, `worker-src`, and `frame-src` according to actual resources.
- [ ] Restrict `connect-src` to approved APIs, WebSockets, and telemetry endpoints.
- [ ] Do not add `*`, `https:`, or broad domain lists merely to silence console errors.
- [ ] Only permit `data:` or `blob:` on directives that genuinely require them and assess the impact.
- [ ] Consider `upgrade-insecure-requests` when all resources must be served over HTTPS.

Example starter policy for an application with same-origin assets and a separate API:

~~~http
Content-Security-Policy:
  default-src 'self';
  base-uri 'self';
  object-src 'none';
  frame-ancestors 'none';
  form-action 'self';
  script-src 'self' 'nonce-{PER_RESPONSE_NONCE}';
  style-src 'self' 'nonce-{PER_RESPONSE_NONCE}';
  img-src 'self' data:;
  font-src 'self';
  connect-src 'self' https://api.example.com;
  frame-src 'none'
~~~

This is only a template requiring adjustment. `{PER_RESPONSE_NONCE}` is a placeholder, not a fixed value to copy verbatim into production. Nonces must be generated using a cryptographically secure random source per response and attached to both the CSP header and the corresponding legitimate scripts/styles. Never reuse nonces across responses or log nonces in public logs.

### 3.2 Scripts and Styles

- [ ] Eliminate unnecessary inline scripts; move code to same-origin files or use nonces/hashes by design.
- [ ] Avoid `unsafe-inline` in `script-src`; if it cannot yet be removed, document an exception, scope, and removal plan.
- [ ] Avoid `unsafe-eval`; verify build/runtime does not depend on `eval`, `new Function`, or similar mechanisms.
- [ ] Use per-response random nonces or exact hashes for static inline content.
- [ ] If using `strict-dynamic`, understand browser support and trust propagation implications; verify compatibility with target browsers.
- [ ] Never grant nonces to scripts supplied by users or untrusted upstreams.
- [ ] Never use a fixed nonce inside shared cached HTML templates.
- [ ] Verify CSP on SSR pages, login pages, error pages, admin pages, and rarely visited routes.
- [ ] Evaluate `style-src` separately; never relax script policy just to solve a styling issue.

A CSP nonce is not an authorization secret. It is a random token used to permit specific script/style blocks within a single response. If a nonce is reused, predictable, or attached to untrusted content, its protective value drops significantly.

### 3.3 Report-Only and Rollout

- [ ] Deploy `Content-Security-Policy-Report-Only` prior to enforcement if the application has many uninventoried resources or dependencies.
- [ ] Collect violation reports via a rate-limited endpoint protected against spam.
- [ ] Triage legitimately required violations vs. unexpected scripts or resources.
- [ ] Never automatically allowlist a domain simply because it appeared in a report.
- [ ] Check whether reports contain URLs, personal data, or sensitive information before storing them.
- [ ] Monitor frontend error rates and user behavior during the observation period.
- [ ] Switch to enforce mode once the policy is verified across critical flows.
- [ ] Maintain a clear rollback plan without rolling back to an unrestricted permissive policy.

Report-Only only reports violations; it does not block resources. Enabling Report-Only must never be counted as enforcing CSP. Once the policy is stable, deploy the enforcing header and verify the live response.

## 4. Browser Security Headers Checklist

The following headers add defense layers in the browser. Verify them on final responses, including `200`, `3xx`, `4xx`, `5xx`, file downloads, and error pages.

| Header | Purpose | Deployment Check |
|---|---|---|
| `Strict-Transport-Security` | Instructs the browser to use HTTPS for the published duration. | Enable only on domains reliably serving HTTPS; evaluate `includeSubDomains` and `preload` before applying. |
| `X-Content-Type-Options: nosniff` | Prevents browser MIME-type sniffing in supported cases. | Set accurate `Content-Type`; verify uploads/downloads and static assets. |
| `Referrer-Policy` | Limits `Referer` information sent to other destinations. | Choose an appropriate policy, commonly `strict-origin-when-cross-origin`; avoid URLs containing secrets. |
| `Permissions-Policy` | Restricts access to specific browser features. | Disable unused features or scope them to required origins. |
| `frame-ancestors` in CSP | Controls which pages may embed the application. | Use as the modern replacement for `X-Frame-Options` when CSP is present; retain compatibility if needed. |
| `X-Frame-Options` | Legacy compatibility layer against framing. | Use `DENY` or `SAMEORIGIN` where appropriate; ensure no conflict with the chosen framing policy. |
| `Cross-Origin-Opener-Policy` | Isolates the browsing context to an appropriate level. | Evaluate popup flows, login flows, and third-party integrations before choosing a value. |
| `Cross-Origin-Resource-Policy` | Restricts how resources are loaded cross-origin. | Choose `same-origin`, `same-site`, or `cross-origin` based on resource purpose. |
| `Cross-Origin-Embedder-Policy` | Enforces controls on embedded resources to achieve cross-origin isolation. | Enable only when required by the app and after verifying all third-party resources. |

Do not enable `includeSubDomains` or HSTS `preload` if any subdomain still requires HTTP or is unmanaged. Incorrect HSTS configuration can lock browsers out of subdomains for an extended period. For COOP, COEP, and CORP, test OAuth popups, payments, media, fonts, and third-party resources before enforcing.

## 5. Cookies, Sessions, and Browser State

- [ ] Session cookies have `Secure` enabled in production.
- [ ] Sensitive cookies have `HttpOnly` enabled when JavaScript does not need to read them.
- [ ] `SameSite` is selected according to actual same-site/cross-site flows and is not treated as the sole CSRF defense.
- [ ] `Domain` and `Path` are no broader than necessary.
- [ ] Sessions have reasonable lifetimes, rotate upon authentication or privilege changes, and support revocation.
- [ ] Logout invalidates the server-side session and clears cookies with matching attributes.
- [ ] Long-lived tokens, refresh tokens, and server credentials are never embedded into HTML, JavaScript bundles, or client state.
- [ ] Client state contains only necessary data authorized for disclosure to the current user.
- [ ] Never rely on client-side permission flags to make access control decisions.
- [ ] APIs enforce authentication and authorization on the server for every operation.
- [ ] CORS, `SameSite`, and CSRF are verified as independent layers; never substitute one for another.

When using a BFF (Backend for Frontend), the browser can hold a session cookie while the server holds access and refresh tokens. BFF endpoints must still validate input, enforce authorization, bound upstream requests, prevent SSRF, and filter responses. Keeping credentials on the server does not automatically make an endpoint safe.

## 6. Input/Output Checklist at the Browser Boundary

- [ ] All inputs from queries, forms, headers, cookies, JSON, multipart, and storage are treated as untrusted.
- [ ] Decode per protocol exactly once; reject invalid or ambiguous encodings per contract.
- [ ] Canonicalize before validation when fields require a standard form.
- [ ] Authorization and resource operations use the exact same validated value.
- [ ] HTML text and attributes are encoded for their exact context.
- [ ] URLs are parsed and checked for scheme/host before placing into `href` or `src`.
- [ ] JavaScript never interpolates untrusted strings into source code or event handlers.
- [ ] JSON is generated by a serializer with the proper `Content-Type`.
- [ ] User-supplied HTML content is permitted only through a maintained allowlist sanitizer.
- [ ] File uploads enforce size limits, format/content inspection, and storage outside the web root where appropriate.
- [ ] Client-supplied filenames are never used directly as write paths.
- [ ] Logs do not record tokens, passwords, cookies, private keys, or personal data outside policy.
- [ ] CR/LF and control characters are handled to prevent log injection.

CSP is defense-in-depth. If a string enters the wrong context, CSP may block some payloads but does not make that code path correct. Fix the sink using output encoding, safe DOM APIs, or a dedicated sanitizer when HTML is required.

## 7. Error Handling and Fallback Checklist

Error handling is part of the output surface. Error pages, JSON error responses, redirects, and logs can all expose untrusted data or internal information.

### 7.1 Safe Error Responses

- [ ] Clients receive only stable error codes, approved messages, and a correlation ID when needed.
- [ ] Never return stack traces, internal class names, filesystem paths, SQL queries, private hostnames, or configurations.
- [ ] Never return verbatim exception messages from upstreams; those messages can contain URLs, inputs, or credentials.
- [ ] Error responses use the proper `Content-Type` and standard serializers.
- [ ] HTML error pages use templates with auto-escaping; never concatenate request data or exceptions into HTML.
- [ ] Error pages contain no secrets in hidden fields, comments, inline scripts, or hydration payloads.
- [ ] Error redirects target only configured or allowlisted URLs; never trust client-supplied redirect targets.
- [ ] Status codes accurately reflect the error category; never turn authentication/authorization failures into success responses with default data.
- [ ] CORS and security headers are still applied consistently on `4xx`/`5xx` responses.

### 7.2 Error Classification and Fallbacks

- [ ] Only defined availability errors, such as timeouts or temporary service unavailability, trigger policy-governed fallbacks.
- [ ] Schema errors, validation failures, authentication errors, or authorization errors must never be used as reasons to bypass controls.
- [ ] Every candidate from cache, replicas, or defaults is still parsed, validated, and checked for provenance, freshness, and authorization.
- [ ] Fallbacks never assume broader permissions or default accounts when an identity provider fails.
- [ ] If data or permissions cannot be verified, fail closed or return a degraded state containing no sensitive data.
- [ ] Retries, timeouts, and circuit breakers are bounded; prevent fallback loops or resource exhaustion.
- [ ] Fallback data passes through the same DTO filtering, serializer, and output encoding as the primary path.

Never catch all exceptions and return a default object as though the request succeeded. Doing so hides programming bugs, masks validation failures, and corrupts business decisions. Trust boundaries must hold across both primary and fallback flows.

### 7.3 Logging and Telemetry

- [ ] Use structured logging with event type, status, source, duration, and correlation ID.
- [ ] Redact or omit access tokens, refresh tokens, cookies, passwords, API keys, private keys, and personal data.
- [ ] Escape or sanitize CR/LF per the log format.
- [ ] Do not log full request/response bodies by default.
- [ ] Error tracking and session replay do not capture sensitive form fields, headers, or state.
- [ ] Error logs provide sufficient detail for investigation without exposing information to clients or unauthorized personnel.
- [ ] Alert on unusual spikes in `4xx`/`5xx` rates, CORS denials, CSP violations, or fallbacks.
- [ ] Log and report endpoints enforce size limits, authentication/access control, and spam protection.

## 8. Pre-Release Testing

Do not check only configuration files or manifests. Test live responses along a production-like request path:

| Scenario | What to Verify |
|---|---|
| Valid origin | Browser can read needed responses; headers are accurate and caches differentiate by `Origin`. |
| Invalid origin | CORS read access is denied; API still enforces authentication/authorization independently. |
| `null` origin | Rejected unless covered by an approved exception. |
| Credentialed request | Specific origin, policy-compliant credentials, cookie attributes, and CSRF controls function properly. |
| Preflight | `OPTIONS` performs no business action; methods/headers are validated properly. |
| CSP enforce | Valid scripts/styles/resources work; disallowed inline or external resources are blocked. |
| CSP Report-Only | Violation reports are collected with controls; unknown domains are not auto-allowlisted. |
| HTML error page | No XSS, no secrets, auto-escaping active. |
| JSON error API | Stable schema, no stack traces or internal details. |
| Fallback/cache | Candidates are validated, authorized, and encoded like the primary path. |
| Download/upload | MIME, `nosniff`, `Content-Disposition`, permissions, and file limits are accurate. |
| CDN/shared cache | Private responses are never served to other users, tenants, or origins. |
| Logout/account switch | Sessions are revoked; cookies and client state are cleared per policy. |
| Browser compatibility | Headers and policies do not break login flows, popups, payments, or required resources. |

Use browser DevTools Network/Security panels and automated tests to inspect headers, the DOM, console CSP violations, cookies, and response bodies. Test at least `200`, redirects, `401`, `403`, `404`, `429`, and `500` responses. Errors generated at the ingress or CDN must also be tested because they may bypass the application's error handler.

## 9. Verifying Configurations via Live Responses

Example header inspection commands:

~~~bash
curl -sS -D - -o /dev/null https://app.example.com/
curl -sS -D - -o /dev/null -H "Origin: https://app.example.com" https://api.example.com/profile
curl -sS -D - -o /dev/null -H "Origin: https://untrusted.example" https://api.example.com/profile
~~~

These commands only inspect response headers; they do not replace browser testing because CORS is enforced by browsers. For preflight, send `OPTIONS` with `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`, then verify whether the response matches policy.

Inspecting CSP:

~~~bash
curl -sS -D - -o /dev/null https://app.example.com/
~~~

Read the full `Content-Security-Policy` or `Content-Security-Policy-Report-Only` header value, rather than merely confirming the header exists. Verify nonces change between responses and legitimate scripts carry the matching nonce. Never publish production nonces or cookies in public reports.

## 10. Rollout, Monitoring, and Rollback

### Pre-Rollout

- [ ] Policies are reviewed by application and security owners.
- [ ] CORS and CSP allowlists have owners, justifications, and review expiration dates.
- [ ] Exceptions are documented, scoped, and have removal plans.
- [ ] Staging mirrors production configuration without real production credentials.
- [ ] Automated tests verify headers and critical browser flows.
- [ ] Dashboards exist for CSP reports, CORS denials, error rates, and fallback rates.
- [ ] Rollback plans allow reverting individual headers/policies without stripping other controls.

### Post-Rollout

- [ ] Monitor CSP violations and identify violation sources before adjusting policy.
- [ ] Monitor CORS denials to spot missing legitimate origins or anomalous requests.
- [ ] Monitor `4xx`/`5xx` responses and frontend errors after enabling CSP or browser headers.
- [ ] Verify CDN, proxies, and ingress do not overwrite or strip headers.
- [ ] Verify cookies, sessions, and caching in real browsers.
- [ ] Re-review allowlists when adding new domains, APIs, vendors, or environments.
- [ ] Rotate credentials if secrets are discovered in responses, bundles, logs, or telemetry.

If a rollback is necessary, adjust only the problematic policy within the smallest scope and document the reason. Never disable CSP entirely or open CORS to a wildcard just to restore one flow without identifying the root cause.

## 11. Topic-by-Topic Summary Checklist

### CORS

- [ ] Exact origin allowlist; no arbitrary `Origin` reflection.
- [ ] No wildcards combined with credentials.
- [ ] Minimal methods, headers, preflight settings, and exposed headers.
- [ ] `Vary: Origin` and accurate cache keys when responding dynamically.
- [ ] CORS does not replace authentication, authorization, or CSRF protection.

### CSP

- [ ] Minimal policies for scripts, styles, images, connections, frames, and forms.
- [ ] `object-src`, `base-uri`, and `frame-ancestors` configured appropriately.
- [ ] No `unsafe-inline`/`unsafe-eval` without a reviewed exception.
- [ ] Secure per-response nonces or appropriate hashes.
- [ ] Report-Only used to observe before enforcing where needed.

### Browser

- [ ] HTTPS and HSTS deployed in a controlled manner.
- [ ] `nosniff`, `Referrer-Policy`, and `Permissions-Policy` aligned with requirements.
- [ ] COOP/COEP/CORP evaluated against real integrations.
- [ ] Cookies/sessions and client state contain no unnecessary secrets.
- [ ] Output encoding, URL validation, and sanitization match their contexts.

### Error Handling

- [ ] Error responses disclose no stack traces, secrets, or internal configurations.
- [ ] Error pages and JSON responses are properly serialized/encoded.
- [ ] Fallbacks never bypass validation, authorization, or encoding.
- [ ] Logs are structured, resilient to CR/LF injection, and redact sensitive data.
- [ ] Retries, timeouts, and fallbacks are bounded.

### Release Evidence

- [ ] Headers verified via live responses across every layer.
- [ ] Valid/invalid CORS and preflight tests PASSED.
- [ ] Enforced CSP verified across primary routes.
- [ ] Error responses and fallbacks tested.
- [ ] Caches/CDNs do not leak responses across users, tenants, or origins.
- [ ] Monitoring, policy owners, and review schedules established.

## 12. Deployment Conclusion

CORS defines which policies govern cross-origin response reads by browsers; CSP restricts which resource sources and execution behaviors the browser permits; browser security headers enforce additional transport, framing, MIME, and feature-access constraints; and error handling ensures failures neither leak data nor open a less secure processing path. These mechanisms are only effective when configured consistently across the application, gateway, proxy, and CDN, and verified on live responses.

Before release, prove that permitted origins are exact, CSP is not overly permissive, cookies and browser state do not expose credentials, error responses do not disclose internal information, and fallbacks preserve validation, authorization, and output encoding. Every exception must have a justification, an owner, and a review schedule.
