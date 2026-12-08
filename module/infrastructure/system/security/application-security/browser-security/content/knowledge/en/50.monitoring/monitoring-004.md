# CSRF detection

## Learning Objectives

After this lesson, you will be able to:

- Build monitoring mechanisms to detect requests showing signs of Cross-Site Request Forgery (CSRF).
- Distinguish signals from CSRF tokens, `Origin`, `Referer`, Fetch Metadata, and `SameSite` cookies.
- Design server-side telemetry for rejected requests and accepted sensitive actions.
- Identify anomalous behavior by route, method, session, account, tenant, and request source.
- Reduce false positives caused by browser privacy policies, SSO flows, payments, iframes, or legacy clients.
- Create dashboards, alerts, and response workflows when CSRF indicators appear.
- Test detection using multi-origin fixtures and verify logs do not contain tokens, cookies, or sensitive data.

## 1. What is CSRF detection?

Cross-Site Request Forgery (CSRF) is an attack type that causes a user's browser to send a request to an application where the user is already authenticated. Because browsers may automatically attach cookies or other credentials, the server can mistake a request triggered by an external site for a legitimate user action.

CSRF detection is the collection and analysis of server-side signals to recognize requests likely initiated from an untrusted site or lacking anti-CSRF proof. Detection supports attack identification, investigation, and measuring control effectiveness. It does not replace verifying CSRF tokens, checking `Origin`, Fetch Metadata, or authorization before executing an action.

A request rejected for a missing token might be an attack, or it could be a stale form, a recently rotated session, a long-open tab, or a client that failed to refresh its token. A request with `Sec-Fetch-Site: cross-site` might be malicious, or it could belong to an SSO login flow or a valid callback. Therefore, detection must combine multiple signals with the context of the endpoint and action.

Operational goals are to answer:

- Which requests are attempting to change state using browser credentials?
- Did the request arrive from the expected origin/site?
- Is the CSRF proof valid and bound to the current session?
- What Fetch Metadata did the browser send?
- Which endpoints are experiencing an abnormal spike in CSRF rejections?
- Did any sensitive action succeed within a suspicious context?
- Are rejected requests attacks or integration/client errors?

## 2. Identifying surfaces to monitor

Not all requests carry the same CSRF risk. Inventory endpoints capable of changing state or producing meaningful side effects.

| Endpoint group | Example | Monitoring priority |
| --- | --- | --- |
| Account | Change email, password, MFA, address, or profile details. | Very high |
| Financial | Create transaction, transfer funds, update payment method. | Very high |
| Administrative | Change roles, invite users, delete members, modify tenant settings. | Very high |
| Session/identity | Login, logout, link accounts, change authentication method. | High |
| Business data | Create, edit, or delete documents, orders, or configurations. | High |
| Auxiliary actions | Mark as read, update preferences, switch theme. | Medium |
| Data reads | GET/HEAD fetching lists or viewing pages. | Lower for CSRF side effects, though still needs leak and authorization checks |

State-changing endpoints must not use `GET`, `HEAD`, or `OPTIONS`. If a GET request mutates data, browsers can trigger it automatically via links, images, prefetches, or navigation. Detection can surface anomalies, but the endpoint semantics must be fixed.

### 2.1. Building a route inventory

For each route, record:

- Route template, method, and type of data modified.
- Whether it relies on cookies/sessions or automatically attached credentials.
- Which CSRF defenses are enforced.
- Whether valid cross-origin requests are accepted, e.g., SSO or payment callbacks.
- Allowed origins/hosts and supported browser/client types.
- Impact severity if executed without authorization.
- Owner and request ID/log fields needed for investigation.

Prioritize monitoring routes that use session cookies and change state. APIs using solely bearer tokens explicitly attached by JavaScript in the `Authorization` header have a different CSRF model than auto-sent cookies, yet still require protecting tokens from XSS and verifying authorization. If a bearer token is stored in a cookie, requests remain vulnerable to CSRF.

## 3. CSRF detection signals

No single header suffices to conclude a request is CSRF. Each signal has its own reliability, scope, and limitations.

### 3.1. CSRF token validation

CSRF tokens are a primary direct signal. The server can use a session-bound synchronizer token or a signed double-submit cookie securely bound to the session. Tokens must be unpredictable, verified server-side, and never accepted merely because the client sent a well-formed string.

Detection should log validation outcomes using reason codes:

| Outcome | Meaning | How to analyze |
| --- | --- | --- |
| `valid` | Token valid for session/request context. | Does not prove the entire request is safe; still check authorization and other signals. |
| `missing` | Request requires a token but none was provided. | Could be a cross-site request or a stale client/form. |
| `invalid` | Token mismatch, invalid signature, or malformed. | Notable signal; check session binding and client behavior. |
| `expired` | Token expired or session/token rotated. | Could be a stale tab, session refresh, or replay per policy. |
| `session_mismatch` | Token not bound to current session. | Stronger signal; investigate account/session and account-switching flows. |
| `not_required` | Route does not require a CSRF token by design. | Must have a clear justification; do not apply to cookie-backed state-changing endpoints without equivalent controls. |

Never log the token value. Log only the reason code, route template, method, request ID, and pseudonymized identifiers if needed for correlation.

### 3.2. Origin header

The `Origin` header indicates the initiating origin for certain requests. For state-changing requests sent by browsers, `Origin` is often a useful signal to match against an allowlist.

Example:

```http
POST /api/profile/email HTTP/1.1
Origin: https://app.example.com
Content-Type: application/json
```

If the endpoint only accepts requests from `https://app.example.com`, any other origin is a signal to inspect. The server should parse and compare scheme, host, and port strictly against the allowlist; never use substring checks like `origin.includes("example.com")`.

Limitations to note:

- `Origin` may be absent in certain requests/contexts or non-browser clients.
- The value `null` can appear with opaque origins, sandboxed documents, or special contexts.
- Non-browser HTTP clients can set `Origin` arbitrarily; this header is not proof of identity authentication.
- SSO, payment, or cross-origin integrations may require separate allowlists.

Do not allow `Origin: null` globally. If a legitimate flow requires an opaque origin, design a separate, narrow, well-tested verification mechanism.

### 3.3. Referer header

`Referer` can provide the source document URL, useful when `Origin` is absent. However, `Referrer-Policy`, browser privacy settings, redirects, and HTTPS-to-HTTP downgrades can truncate or strip the header.

When using it:

- Parse the URL and compare the exact origin.
- Do not require path/query to always be present since policies often send only the origin cross-origin.
- Do not treat a missing `Referer` as proof of attack.
- Never log raw queries or fragments; they may contain tokens or personal data.
- Prefer `Origin` when present and use `Referer` as a supplementary/fallback signal per endpoint policy.

A request without `Referer` can be completely legitimate. Detection should only raise risk when combined with a missing token, suspicious `Sec-Fetch-Site`, or high-impact endpoint.

### 3.4. Fetch Metadata

Modern browsers can send `Sec-Fetch-*` headers describing the request context. Common headers:

| Header | Values/meaning | Detection support |
| --- | --- | --- |
| `Sec-Fetch-Site` | `same-origin`, `same-site`, `cross-site`, `none`. | Key signal on relationship between initiator and target. |
| `Sec-Fetch-Mode` | `navigate`, `cors`, `no-cors`, `same-origin`, `websocket`. | Indicates request mode. |
| `Sec-Fetch-Dest` | `document`, `iframe`, `image`, `script`, `empty`, and other destinations. | Helps identify navigation, subresource, or Fetch/XHR requests. |
| `Sec-Fetch-User` | Typically `?1` when navigation is user-activated. | Secondary signal to distinguish certain top-level navigations. |

Example request initiated by another site:

```http
POST /account/change-email HTTP/1.1
Origin: https://attacker.example
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
Cookie: [redacted]
```

For state-changing endpoints, `Sec-Fetch-Site: cross-site` is usually notable. However, `same-site` does not mean `same-origin`: another subdomain could be compromised or managed by a third party. If an endpoint is restricted to the app origin, verify the exact origin rather than trusting `same-site`.

Limitations:

- Older browsers or non-browser clients may not send Fetch Metadata.
- Non-browser clients can spoof headers.
- `Sec-Fetch-User` is not proof of user authentication or business consent.
- SSO flows, top-level navigations, and designed integrations can legitimately produce cross-site requests.
- Headers describe request context; they do not prove genuine user intent to perform the action.

Use Fetch Metadata as a supplementary signal and policy layer, not an authorization source.

### 3.5. Cookies and SameSite

Cookie `SameSite` affects whether browsers send cookies in cross-site contexts:

- `Strict`: restricts cookies more tightly to same-site contexts.
- `Lax`: permits certain top-level safe navigations, while restricting many other cross-site requests.
- `None`: permits cookies in cross-site contexts per browser rules and requires `Secure`.

Server-side detection cannot always tell whether the browser omitted a cookie due to `SameSite`, third-party cookie policies, or other reasons. You can log session cookie presence/absence as a boolean, but never log the value. Do not infer "missing cookie = CSRF" because expired sessions, unauthenticated users, or browser privacy policies can also cause it.

SameSite is a defense-in-depth layer, not a replacement for CSRF tokens or authorization. Top-level GET flows and endpoints using improper methods can still pose issues if the application mutates state via safe methods.

## 4. Distinguishing CSRF from CORS and XSS

These mechanisms frequently appear together in logs, yet must not be conflated.

| Mechanism | Core issue | Implications for detection |
| --- | --- | --- |
| CSRF | Browser sends credentialed request to app without valid user intent. | Monitor tokens, origin, Fetch Metadata, and state-changing behavior. |
| CORS | Which JavaScript origins may read cross-origin responses. | A CORS error does not prove CSRF; simple form requests can still be sent. |
| SOP | Restricts reading across origins/browsing contexts. | Attackers can trigger certain requests even without reading responses. |
| XSS | Untrusted script runs within the application origin. | XSS can read CSRF tokens and issue same-origin requests; CSRF tokens do not protect against same-origin XSS. |
| Authorization | What actions a principal is permitted on a resource. | A request with valid CSRF proof must still pass authorization. |

CORS is not CSRF protection. A cross-site HTML form can submit certain simple requests without preflight; the browser blocks the attacker from reading the response, yet the request can still cause side effects. Conversely, if a cross-origin Fetch requires preflight and preflight fails, the browser typically does not send the actual request. Do not assume all cross-site requests are blocked by CORS.

XSS can bypass many CSRF defenses because scripts running in the legitimate origin can read tokens placed in the DOM or responses. Hence, concurrently defend against XSS using safe DOM APIs, CSP, Trusted Types, and dependency controls.

## 5. Designing telemetry for CSRF

Detection is only useful if the server records enough data for analysis without collecting credentials or unnecessary content.

### 5.1. Event schema

An event can include:

| Field | Example | Notes |
| --- | --- | --- |
| `event_name` | `csrf.validation.rejected` | Stable event name. |
| `timestamp` | ISO-8601 UTC | Synchronized time across app, gateway, and SIEM. |
| `request_id` | `req-7f31-demo` | Correlation ID managed by gateway/app. |
| `route_template` | `/account/:accountId/email` | Never log raw URLs or query strings. |
| `method` | `POST` | Distinguish safe and state-changing methods. |
| `csrf_result` | `missing`, `invalid`, `expired` | Reason code, no token value. |
| `origin_class` | `allowed`, `mismatch`, `null`, `missing` | No need to log full origin unless required; if needed, normalize and allowlist. |
| `fetch_site` | `cross-site`, `same-site`, `same-origin`, `none`, `missing`, `other` | Normalized value. |
| `fetch_mode` | `navigate`, `cors`, `no-cors`, `same-origin`, `missing` | Do not trust as client identity. |
| `fetch_dest` | `document`, `empty`, `iframe`, `missing` | Context signal. |
| `referer_class` | `same-origin`, `external`, `missing`, `invalid` | Do not log full URL. |
| `session_present` | `true`/`false` | Boolean; never log raw session cookie/ID. |
| `principal_key` | pseudonymous identifier | Use only when correlation is needed and access is controlled. |
| `tenant_key` | pseudonymous tenant ID | Restrict access and retention. |
| `action_risk` | `high`, `medium`, `low` | Classified per route inventory. |
| `decision` | `blocked`, `allowed`, `challenge` | Policy outcome. |

Do not log:

- CSRF tokens, session IDs, cookie values, Authorization headers, or refresh tokens.
- Passwords, payment details, form contents, or request/response bodies by default.
- Full URLs with queries/fragments as they may contain tokens, emails, or personal data.
- Coordinates, clipboard contents, media info, or unrelated business data.

If IP storage is needed to detect abuse, define purpose, access controls, retention, and appropriate pseudonymization. Do not treat unsalted IP hashes as strictly anonymous data.

### 5.2. Logging rejected and accepted requests

Logging rejections alone misses suspicious requests that bypassed controls. Logging accepted requests alone makes distinguishing valid requests from blocked ones difficult.

Emit two event types:

- **Validation event:** outcome of checking token, Origin, Fetch Metadata, and policy decision.
- **Sensitive action event:** sensitive action executed after passing CSRF validation and authorization.

Join both events via `request_id`, pseudonymous principal key, and route template. For critical operations, the success event should record action code, resource class, result, and correlation ID—never the full payload.

### 5.3. Normalizing reason codes

Avoid using free-form exception messages as primary dimensions since text changes across versions and may contain data. Normalize codes like:

```text
csrf_token_missing
csrf_token_invalid
csrf_token_expired
csrf_session_mismatch
origin_mismatch
origin_null_not_allowed
fetch_metadata_cross_site
fetch_metadata_invalid
referer_origin_mismatch
csrf_policy_exception
```

A single request may carry multiple signals. Store the primary reason and a list of normalized signal codes if needed, without turning one request into multiple duplicate-counted events on dashboards.

## 6. Detection pipeline

A CSRF monitoring pipeline can be structured as follows:

```mermaid
flowchart TD
  R[Incoming browser request] --> C[Classify route and method]
  C --> H[Collect Origin, Referer, Fetch Metadata]
  H --> T[Validate CSRF token and session binding]
  T --> A[Apply route-specific policy]
  A --> D{Decision}
  D -->|Blocked| B[Return safe error]
  D -->|Allowed| S[Run authorization and business logic]
  B --> E[Emit sanitized security event]
  S --> E
  E --> M[Metrics, dashboard and SIEM]
  M --> L[Alert triage and incident response]
```

Processing order must ensure requests do not execute business logic before CSRF validation and authorization complete. Events can be emitted synchronously or via queues depending on reliability requirements; if using async logging, ensure mechanisms exist to avoid losing all events during outages.

### 6.1. Route-based evaluation

Do not apply the exact same policy to every endpoint. For example:

- State-changing APIs restricted to the app origin: require valid token; check Origin when present; use Fetch Metadata to reject cross-site contexts per policy.
- OAuth/SSO callbacks: verify `state`, PKCE, and redirect binding per protocol; do not skip protection just because the route is a callback.
- Payment returns: verify signatures/server-to-server events and transaction status; do not trust query parameters or browser navigations as proof of payment.
- Webhooks: authenticate signatures and sources per webhook protocol; Fetch Metadata is not a primary signal.
- Public endpoints without cookies/sessions: evaluate separate threat models; do not mechanically apply CSRF tokens.

Every exception must have an owner, justification, scope, review expiration, and verifying tests.

## 7. Detection rules and correlation

### 7.1. Cross-site requests on state-changing endpoints

Signals:

- Method is `POST`, `PUT`, `PATCH`, or `DELETE`.
- Route uses session cookies or auto-sent credentials.
- `Sec-Fetch-Site: cross-site`.
- Origin is outside the allowlist or mismatches the application.
- CSRF token is missing/invalid.

When multiple signals coincide on a sensitive route, treat it as a high-priority event. If the token is valid while Fetch Metadata is cross-site, do not automatically conclude an attack; it may be an intentional flow. Cross-reference route policy and session.

### 7.2. Token failure bursts

A source or multiple sessions may send many requests with missing/bad tokens to the same route. Track:

- Rejection count within a time window.
- Distinct pseudonymous principals/sessions.
- Number of targeted routes.
- Rejection ratio relative to total state-changing requests.
- Whether anomalous successful requests immediately follow a burst of rejections.

Bursts can come from bots, scanners, or deployment bugs where tokens fail to render. Combine browser family, release ID, route, and deployment timing to distinguish them.

### 7.3. Repeated origin mismatches

Track invalid origin classes by route. A single unfamiliar origin occurrence may be a scanner or unregistered integration; an origin repeating across many users and sensitive routes warrants investigation.

Do not place raw origins into metric labels if cardinality risk is high. Use groups like `allowlisted`, `known_partner`, `unknown`, `null`, `missing` and store normalized values in access-controlled security events when needed for investigation.

### 7.4. Anomalous Fetch Metadata

Examples:

- State-changing request with `Sec-Fetch-Site: cross-site` and `Sec-Fetch-Dest: document`.
- Route restricted to app origin receiving `same-site` requests from an untrusted subdomain.
- Sensitive endpoint receiving `Sec-Fetch-Mode: no-cors` while normal clients use Fetch/XHR.
- Requests suddenly missing Fetch Metadata headers after a browser/client change.

Do not use a single `Sec-Fetch-*` value as the sole condition for all endpoints. Headers may be absent on legacy browsers, non-browser clients, or special flows. Track coverage by browser family and route.

### 7.5. Successful actions in suspicious contexts

This group deserves priority because the request bypassed controls or used exceptions. Examples:

- Sensitive action succeeds after a sequence of CSRF rejections in the same session.
- User/tenant receives an action with no prior corresponding UI activity in telemetry (secondary signal only, as not all UI events are logged).
- Request succeeds from an origin class not normally used for the route.
- Multiple accounts perform the same action from one source within a short period.

Do not treat missing client-side click telemetry as proof of CSRF. Client telemetry may be blocked, dropped on the network, or disabled. Use backend action logs and policy decisions as the source of truth.

## 8. Example middleware recording CSRF rejections

This Express example illustrates a policy layer for routes using session cookies. The functions `verifyCsrfToken`, `audit.emit`, and `getPseudonymousPrincipal` are application abstractions to be implemented per the real system.

```js
const APP_ORIGIN = "https://app.example.com";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

function normalizeFetchSite(value) {
  const allowed = new Set([
    "same-origin",
    "same-site",
    "cross-site",
    "none"
  ]);
  return allowed.has(value) ? value : value ? "other" : "missing";
}

function csrfReject(req, res, reason) {
  audit.emit({
    event_name: "csrf.validation.rejected",
    request_id: req.id,
    route_template: req.route?.path ?? "unmatched",
    method: req.method,
    reason,
    fetch_site: normalizeFetchSite(req.get("Sec-Fetch-Site")),
    fetch_mode: req.get("Sec-Fetch-Mode") ?? "missing",
    fetch_dest: req.get("Sec-Fetch-Dest") ?? "missing",
    origin_class: classifyOrigin(req.get("Origin"), APP_ORIGIN),
    session_present: Boolean(req.session),
    principal_key: getPseudonymousPrincipal(req.user),
    action_risk: req.securityRouteRisk ?? "unknown",
    decision: "blocked"
  });

  return res.status(403).json({ error: "request_rejected" });
}

function csrfMonitoringAndProtection(req, res, next) {
  if (SAFE_METHODS.has(req.method)) return next();

  const origin = req.get("Origin");
  const fetchSite = normalizeFetchSite(req.get("Sec-Fetch-Site"));

  if (origin === "null") {
    return csrfReject(req, res, "origin_null_not_allowed");
  }

  if (origin && origin !== APP_ORIGIN) {
    return csrfReject(req, res, "origin_mismatch");
  }

  if (fetchSite === "cross-site") {
    return csrfReject(req, res, "fetch_metadata_cross_site");
  }

  const tokenResult = verifyCsrfToken(req);
  if (!tokenResult.valid) {
    return csrfReject(req, res, tokenResult.reason);
  }

  return next();
}
```

This example targets an application accepting unsafe requests solely from the app origin with no cross-site exceptions. In production, handle missing `Origin` per explicit policy, check `Referer` as a fallback if design requires, and configure dedicated exceptions for SSO/payment callbacks. Never assume all requests without `Origin` are valid.

In real middleware, `req.route` may not be populated prior to router matching; obtain the route template post-routing or via route metadata attached by the router. Never use `req.originalUrl` as a route label since it may contain sensitive query parameters. If the app supports multiple origins, compare against a configured allowlist and parse origins using a URL parser.

The snippet uses `Sec-Fetch-Site` as a rejection condition for protected routes. Apply this only after confirming all valid flows for the route are same-origin/site per policy. If SSO or partner flows exist, define dedicated rules rather than disabling validation globally.

## 9. Dashboards and metrics

Dashboards should help operators identify trends, targeted routes, and impact on legitimate users.

Recommended metrics:

| Metric | Suitable dimensions | Question |
| --- | --- | --- |
| `csrf_validation_total` | route template, method, result | Total requests checked. |
| `csrf_rejected_total` | route template, reason, browser family | Which routes or browsers show rising rejections? |
| `csrf_origin_mismatch_total` | route, origin class | Are sources outside the allowlist attempting requests? |
| `csrf_fetch_site_total` | route, fetch site, decision | How are cross-site requests being handled? |
| `csrf_token_failure_ratio` | route, release, reason | Did a deployment break token validation widely? |
| `sensitive_action_allowed_total` | action class, route, risk | Are sensitive actions succeeding abnormally? |
| `csrf_exception_total` | route, exception ID | Which exceptions are active and at what frequency? |

Do not use raw URLs, session IDs, tokens, user IDs, or arbitrary origins as metric labels to avoid high cardinality and data leaks. Use route templates and origin classes. Investigative details belong in access-controlled security events.

### 9.1. Essential charts

- CSRF validations and rejections over time.
- Rejections by reason code and route risk.
- Token failure ratio by release/build.
- Fetch Metadata `cross-site` on unsafe methods.
- Origin mismatches by origin class.
- Sensitive action successes/rejections by action class.
- Top routes with rapidly rising rejection rates.
- Aggregate distribution by browser family/version.

Always show absolute counts alongside rates. A 100% rate over one request does not carry the same meaning as 10,000 rejected requests in one minute.

## 10. Alerting and detection thresholds

Do not alert on every request missing a token. Combine route risk, volume, rate of increase, and multiple independent signals.

Suggested rules:

| Rule | Example condition | Priority |
| --- | --- | --- |
| CSRF high-risk attempt | Financial/admin route + invalid/missing token + Origin mismatch or `cross-site`. | High |
| CSRF rejection burst | Rejections exceed baseline and minimum count threshold in a short window. | Medium to high |
| Token failures after deploy | Token failures spike across multiple browsers after a release. | High, potential regression |
| Origin spray | Multiple unfamiliar origins probing the same sensitive route. | High if clear pattern |
| Cross-site action accepted | Sensitive action allowed in cross-site context outside approved exceptions. | Very high |
| Exception usage spike | Exception route receives higher traffic than baseline. | Medium to high |

Specific numerical thresholds must be calibrated to system traffic and baselines. One approach requires simultaneously:

- Minimum request floor to avoid alerting on a single event.
- Rejection ratio higher than the route's baseline.
- Significant spike within a 5–15 minute window.
- At least two independent signals, e.g., invalid token plus origin mismatch.
- Route with high action risk or multiple affected principals.

Alerts for sensitive actions succeeding in cross-site contexts or out-of-allowlist origin mismatches may need lower thresholds due to high impact. However, verify against approved exceptions before paging.

### 10.1. Distinguishing attacks from deployment errors

A surge in `csrf_token_missing` can be caused by:

- Frontend deployment failing to send the hidden token or header.
- Backend rotating sessions while old pages remain open.
- CDN caching HTML containing stale or improperly shared tokens.
- A browser update altering cookie behavior.
- A legitimate integration omitted from the allowlist.
- Automated attacks sending tokenless requests.

Correlate deployment times, release IDs, browser families, routes, and user impact before concluding. If rejections spike simultaneously right after a release and cluster on one frontend version, prioritize checking for a regression. If unfamiliar origins and token failures concentrate on a sensitive route across many accounts, raise attack suspicion.

## 11. False positives and legitimate exceptions

CSRF detection can produce false positives if integration contexts are ignored.

### 11.1. SSO and OAuth/OIDC callbacks

Login flows may navigate cross-site between the identity provider and the application. Protect callbacks using protocol mechanisms:

- Random `state` bound to the initiating session.
- PKCE for authorization code flows when applicable.
- Verify issuer, audience, redirect URI, and nonce per protocol.
- Never skip checks simply because the callback originates from an identity provider.

Callbacks may use top-level navigations and exhibit different cookie behaviors than Fetch/XHR. Create dedicated rules for callback endpoints, document exception IDs, and test both valid and forged callbacks.

### 11.2. Payment providers

Payment return URLs may be navigated by the browser from the provider's site. Never treat that navigation as proof that a transaction succeeded. Verify payment status via signed/credentialed server-to-server notifications or APIs, checking transaction IDs and idempotency.

If a provider sends a cross-site form POST, use protocol-supported callback authentication. Do not disable CSRF protection across all payment routes merely to make the callback work.

### 11.3. Browser privacy and Referrer-Policy

`Referer` may be absent or trimmed to origin due to policy. Third-party cookie restrictions may prevent cookies from being sent inside iframes. These cases do not prove CSRF on their own.

Detection must prioritize token validation and route policy; treat missing headers as `missing` to monitor coverage rather than automatically labeling them `attack`.

### 11.4. Legacy clients and non-browser clients

Older browsers may not send Fetch Metadata. Native apps, CLIs, or service integrations may lack `Sec-Fetch-*`. If an endpoint supports these clients, define separate authentication mechanisms such as bearer tokens or mutual authentication, and never rely on browser headers as sole proof.

Non-browser clients can spoof `Origin` and `Sec-Fetch-*`. Never use them to authenticate clients or bypass CSRF tokens for cookie-authenticated endpoints.

## 12. Responding to CSRF detections

When detection triggers an alert, the response workflow should start from the actual request and action.

1. Identify route, method, action risk, request ID, and timestamp.
2. Inspect CSRF token result, Origin class, Referer class, and normalized Fetch Metadata.
3. Check whether the request carried a session cookie or authenticated principal; never view or copy raw credential values.
4. Cross-reference sensitive action logs to confirm whether the request changed state or was blocked.
5. Inspect request sources, affected accounts/tenants, and related requests in the same timeframe.
6. Correlate deployments, feature flags, SSO/payment exceptions, and browser updates to rule out regressions.
7. If an unauthorized action succeeded, follow incident response: lock/revoke affected sessions, reverse transactions if permitted by process, preserve logs securely, and assess blast radius.
8. Remediate root cause in server-side validation, cookie policy, route semantics, or exception scope.
9. Add regression tests and monitor metrics post-deployment.

Never block an entire country, ASN, or browser family based on a single CSRF signal. If rate limiting or blocking is required, apply it by route/session/account with clear justification and duration; avoid broad disruption to legitimate users.

### 12.1. Incident severity levels

| Severity | Example | Action |
| --- | --- | --- |
| Informational | Single request missing Referer, valid token, low-risk route. | Log, do not page. |
| Low | A few token failures on standard routes, no succeeded actions. | Monitor trend and check client behavior. |
| Medium | Rejection burst or repeated origin mismatches on state-changing routes. | Investigate source, check accounts/tenants and related rules. |
| High | Multiple strong signals on financial/admin routes or multiple principals targeted. | Page security on-call and evaluate containment. |
| Critical | Unauthorized sensitive action succeeded or evidence of data modification. | Incident response, revoke/contain, assess impact, and notify per organizational procedure. |

Final severity must account for actual impact, affected user/resource counts, and reversibility.

## 13. Integrating WAF, gateway, and SIEM

A WAF or API gateway can detect request patterns, rate anomalies, and certain anomalous headers. However, CSRF tokens are typically bound to sessions and business logic, so the application must still perform server-side validation.

Integration checklist:

- Does the reverse proxy preserve `Origin`, `Referer`, and `Sec-Fetch-*` intact?
- Are client-sent headers overwritten or mis-normalized by the proxy?
- Are `X-Forwarded-*` headers trusted strictly from trusted proxies?
- Does the gateway generate request IDs and propagate them consistently to application logs?
- Do WAF rules mistakenly block SSO/payment callbacks?
- Does the SIEM normalize events and strip credentials before ingestion?
- Do metric labels bound cardinality and avoid raw tokens/URLs?

If the application trusts proxy-added headers, accept them only when requests arrive from trusted proxies and ensure the proxy strips any client-supplied values before injecting new ones. Never use `X-Forwarded-Origin` or custom client-settable headers as origin proof without a clear trust boundary.

## 14. Testing CSRF detection

Detection testing must verify both the protection decision and the emitted events. Checking a `403` status alone is insufficient if logs omit reasons or events leak sensitive data.

| Scenario | Test method | Expected outcome |
| --- | --- | --- |
| Valid token, same-origin | Send state-changing request from test app with valid token. | Request processed; validation event logs `valid` or corresponding metric. |
| Missing token | Send fixture request lacking CSRF token. | Request rejected prior to business logic; event reason `csrf_token_missing`. |
| Invalid token | Send fake token in test environment. | Request rejected; event `csrf_token_invalid`; token not logged. |
| Origin mismatch | Send from attacker test origin. | Route policy rejects; event origin class `mismatch`. |
| Fetch Metadata cross-site | Send browser request from attacker origin. | Protected route rejects per policy; event `cross-site`. |
| Stripped Referer | Use `no-referrer` policy on fixture. | Does not conclude attack solely from missing Referer; token and policy still checked. |
| SameSite cookie omitted | Use cross-site context and cookie policy test. | Request unauthenticated or rejected; cookie absence alone not treated as CSRF. |
| Valid SSO callback | Run test callback flow with valid state/PKCE. | Callback processed via narrow exception and properly logged. |
| Invalid SSO state | Tamper with state in callback test. | Callback rejected with dedicated reason event. |
| Sensitive action succeeded | Send valid request from test app. | Action audit event emitted with request ID; no sensitive payload. |
| Burst rejection | Emit small controlled burst of test requests. | Metric increases and lab alert rule triggers at threshold. |
| Telemetry privacy | Inspect emitted events/logs. | No cookies, tokens, bodies, or raw queries/fragments. |

### 14.1. Multi-origin browser test

Set up three HTTPS origins in staging:

```text
https://app.example.test       Application and state-changing endpoints
https://attacker.test          Site generating cross-site requests
https://idp.example.test       Mock identity provider for SSO tests
```

From `attacker.test`, submit a POST form to the test endpoint using a logged-in test user at `app.example.test`. Confirm the server rejects due to missing CSRF proof or invalid origin, state remains unchanged, and the detection event records the reason code.

Then run valid same-origin app flows and mock SSO callbacks to ensure rules do not block legitimate traffic. Never use production endpoints or data in the lab.

### 14.2. Testing log schemas

Automated tests should read security events from a test sink and assert:

- Presence of `request_id`, route template, method, decision, and reason code.
- Normalized Fetch Metadata.
- Pseudonymized principal identifiers per standards.
- Absence of fields named `cookie`, `authorization`, `csrf_token`, `session_id`, or body.
- URLs free of sensitive queries/fragments.
- One request emits events per convention without double-counting metrics.

Do not check field names alone; inspect nested objects and message strings so tokens are not embedded inside error text.

## 15. Example log analysis queries

SQL examples assuming a `security_events` table storing sanitized events:

```sql
SELECT
  route_template,
  reason,
  COUNT(*) AS rejected_requests,
  COUNT(DISTINCT principal_key) AS affected_principals
FROM security_events
WHERE event_name = 'csrf.validation.rejected'
  AND timestamp >= CURRENT_TIMESTAMP - INTERVAL '15 minutes'
GROUP BY route_template, reason
ORDER BY rejected_requests DESC;
```

This query finds routes and reasons with rising rejections over the last 15 minutes. Adapt interval syntax and column names to your log/database engine. `principal_key` should be a pseudonymous identifier; never use raw session IDs as dimensions.

Example query for requests with multiple signals:

```sql
SELECT
  route_template,
  method,
  COUNT(*) AS suspicious_requests
FROM security_events
WHERE event_name = 'csrf.validation.rejected'
  AND method IN ('POST', 'PUT', 'PATCH', 'DELETE')
  AND reason IN (
    'csrf_token_invalid',
    'csrf_session_mismatch',
    'origin_mismatch',
    'fetch_metadata_cross_site'
  )
  AND action_risk = 'high'
  AND timestamp >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY route_template, method
ORDER BY suspicious_requests DESC;
```

This is an investigative query, not a complete alert rule. Add baselines, minimum floors, exception IDs, and false-positive filters before paging.

## 16. Common mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Logging only bad CSRF tokens | Misses origin mismatches, Fetch Metadata, and succeeded sensitive actions. | Log validation events alongside sensitive action audit events. |
| Logging tokens/session cookies | Credentials can be replayed if logs leak. | Log only reason codes and pseudonymous identifiers. |
| Treating missing Referer as an attack | False positives due to Referrer-Policy or browser privacy. | Use as secondary signal; combine with tokens and context. |
| Trusting `Sec-Fetch-Site` as client identity | Non-browser clients can spoof headers. | Use as a browser context signal, not an authentication substitute. |
| Treating `same-site` as `same-origin` | Other subdomains may be compromised or untrusted. | Compare exact origins for routes restricted to app origin. |
| Using CORS instead of CSRF protection | Cross-site forms can still send simple requests. | Validate tokens/Origin/Fetch Metadata and server-side authorization. |
| Blocking all cross-site requests | Breaks SSO, payments, and valid integrations. | Per-route policies, narrow exceptions, and test both allow/deny. |
| Alerting on individual token failures | Alert fatigue from stale forms or buggy deploys. | Baselines, thresholds, correlation, and route risk. |
| Not logging successful requests | Fails to detect unauthorized actions that bypassed controls. | Audit sensitive actions with request IDs. |
| Using raw URLs as metric labels | High cardinality and potential query token leaks. | Use route templates and origin classes. |
| Relying solely on WAF | WAF lacks full session/token and business context. | Validate CSRF in the application; WAF is an extra layer. |
| Not separating deploy bugs from attacks | Risk of blocking legitimate users or missing attacks. | Correlate releases, browsers, routes, and multiple signals. |

## 17. CSRF detection operational checklist

### Coverage

- [ ] Inventory all state-changing endpoints using cookies/sessions.
- [ ] GET/HEAD/OPTIONS perform no business side effects.
- [ ] Sensitive routes have appropriate CSRF protection and independent authorization.
- [ ] SSO, payment, and partner callbacks have narrow exceptions, owners, and dedicated tests.

### Detection signals

- [ ] CSRF token validation emits normalized reason codes.
- [ ] Origin is parsed and compared strictly against an allowlist.
- [ ] Referer is handled as a supplementary signal, not mandatory in all contexts.
- [ ] Fetch Metadata is collected and analyzed by route/browser support.
- [ ] Cookie presence is logged only as a boolean when needed; values are never logged.
- [ ] `same-site` is never treated as equivalent to `same-origin`.

### Telemetry and alerting

- [ ] Rejection events and sensitive action events share a correlation ID.
- [ ] Logs contain no tokens, cookies, Authorization headers, bodies, or sensitive queries.
- [ ] Dashboards include absolute counts, rates, route risk, and browser breakdown.
- [ ] Alerts have baselines, minimum floors, and false-positive controls.
- [ ] Metric labels use route templates/origin classes, avoiding high cardinality.
- [ ] SIEM/WAF/gateway preserve headers and request IDs across clear trust boundaries.

### Response

- [ ] Process exists to verify whether a request caused side effects.
- [ ] Mechanism exists to revoke sessions and remediate unauthorized resource changes.
- [ ] Steps exist to distinguish attacks from deploy/client regressions.
- [ ] Regression tests exist for each finding and exception.

## 18. Practice lab

Build a staging app with session cookies, a mock email-change endpoint, an attacker page, and a mock identity provider. Use test data.

1. Inventory state-changing endpoints and determine route risk.
2. Add CSRF token validation and an Origin allowlist to the email-change endpoint.
3. Collect `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`, and Referer class on the server.
4. Emit `csrf.validation.rejected` events with reason codes when requests are rejected.
5. Emit separate events for succeeded sensitive actions linked by request ID.
6. Send valid same-origin requests, tokenless requests, and cross-site requests from the attacker origin.
7. Send valid SSO callbacks and callbacks with invalid state; confirm exceptions do not weaken other routes.
8. Generate a small bounded burst to verify metrics, dashboards, and alert thresholds.
9. Test false positives when Referer is stripped or Fetch Metadata is absent.
10. Verify logs/events contain no cookies, tokens, Authorization headers, raw queries, or bodies.
11. Write a query finding routes with rising rejections and verify results against fixture requests.
12. Write a report detailing signals, decisions, action outcomes, excluded false positives, and response steps.

You complete the lab when you can detect suspicious cross-site requests, prove the request was blocked prior to business logic, capture reason codes and action outcomes via sanitized telemetry, and avoid false alerts on valid SSO or browser privacy flows.
