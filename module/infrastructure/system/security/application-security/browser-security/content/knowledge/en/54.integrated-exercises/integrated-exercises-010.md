# Completing the Browser Security Dossier

A browser security dossier describes how a web application relies on browser security boundaries, what data crosses each boundary, which mechanisms protect it, and what evidence proves those mechanisms work. The dossier must be clear enough for development, operations, and security teams to align on which origins are trusted, which cookies are sent, which resources are loaded, which iframes are embedded, and which requests can modify data.

This capstone exercise uses a simulated online store. You will draw the architecture diagram, inventory origins and data, build a threat model, design controls, execute test cases, collect evidence, and finalize a risk register with a remediation plan. The result is a dossier ready for security reviews, pre-release gates, and operational handoff.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`, focusing on security boundaries between browsers, origins, cookies, and web applications. The exercise integrates Same-Origin Policy, CORS, cookies, storage, CSP, Trusted Types, CSRF, clickjacking, iframe sandboxing, security headers, service workers, and live behavioral monitoring.

## Objectives

After this lesson, you will be able to:

- Inventory an application's assets, origins, sites, browsing contexts, cookies, storage, and data flows.
- Draw trust boundaries and identify which components may read, send, or alter data.
- Build a threat model covering XSS, CSRF, clickjacking, CORS misconfigurations, iframes, and third-party content.
- Design a consistent set of security controls across frontend, browser, and backend.
- Build a test matrix covering positive, negative, and cross-browser regression cases.
- Collect reproducible evidence without leaking cookies, tokens, or personal data.
- Finalize a risk register, risk acceptance decisions, and remediation plan.

## 1. Scenario and Scope of the Exercise

You are a security team member tasked with reviewing an online store featuring account pages, a shopping cart, checkout, content administration, and a preview feature for user-uploaded files.

The application currently comprises these components:

| Component | Host or Location | Role |
|---|---|---|
| Web frontend | `https://shop.example.test` | Product pages, shopping cart, account, and checkout |
| Browser-facing API/BFF | `https://shop.example.test/api/*` | Receives browser requests, validates sessions, and calls internal services |
| Admin portal | `https://admin.example.test` | Catalog and content administration |
| Untrusted content preview | `https://shop-preview.exampleusercontent.test` | Displays user-uploaded HTML or files |
| Payment provider | `https://pay.partner.invalid` | Third-party payment gateway |
| Same-site test page | `https://evil.example.test` | Simulates an untrusted sibling subdomain in the lab |
| Cross-site test page | `https://attacker.invalid` | Simulates an external website in the lab |

The `.test` and `.invalid` hosts are illustrative names for testing environments. Never point them at real systems or use production data. When deploying the lab, use local DNS or hosts files along with HTTPS certificates trusted by the browser.

### Business Rules

- Users log in using session cookies.
- Users can update profiles, shipping addresses, and create orders.
- The checkout page transitions users to the payment provider and receives results via a backend-verified callback.
- Administrators can edit products and content.
- Users can upload images, PDFs, or documents for preview.
- The frontend includes third-party analytics scripts and widgets.
- Browsers must support core flows on Chromium, Firefox, and WebKit; real Safari is tested if within product scope.

### Assumptions and Limitations

The dossier must explicitly document unverified items. If there is no evidence of how cookies are configured, do not write "cookies are secure." If real Safari was not tested, do not write "Safari supported." If an endpoint has not been checked, record "not tested" rather than inferring from intended configuration.

Use only accounts, hosts, cookies, files, and mock data controlled by the team. Every request with side effects in the lab must use data of no real value.

## 2. Deliverable: Browser Security Dossier

A complete dossier must include the following sections:

| Section | Content | Minimum Evidence |
|---|---|---|
| System context | Components, owners, supported browsers, and environments | Architecture diagram and system description |
| Asset inventory | Cookies, tokens, personal data, files, and sensitive functions | Asset list with owners |
| Origin inventory | Scheme, host, port, site, purpose, and trust level | Verified origin table |
| Trust boundaries | Browser, frontend, API, iframes, third parties, and storage | Data flow diagram |
| Threat model | Threats, attack paths, impact, and controls | Risk register |
| Security controls | Cookies, SOP/CORS, CSP, CSRF, sandbox, and headers | Actual configs and rationale |
| Test evidence | Test cases, browsers, results, and evidence | Test matrix and redacted traces |
| Monitoring | CSP reports, server logs, and alerts | Dashboard or sample events |
| Remediation | Owners, priorities, due dates, and verification methods | Action plan |
| Residual risk | Remaining risks and approvers | Decisions with owner and review date |

A strong dossier distinguishes three states:

- **Designed:** control has been designed or proposed.
- **Implemented:** control has been configured in the system.
- **Verified:** test evidence confirms the control operates within the documented scope.

Never promote a status from Designed to Verified merely because a header appears in a config file. Actual responses and browser behavior must be verified.

## 3. Inventorying Assets and Data Flows

### Identifying Assets to Protect

Start with valuable data and actions:

| ID | Asset | Location or Principal | Impact if Leaked or Modified |
|---|---|---|---|
| AST-01 | Session cookie | Browser and shop backend | Session hijacking |
| AST-02 | CSRF token | HTML/SPA state and backend session | Request forgery if validation fails |
| AST-03 | User profile | API and database | Personal data exposure |
| AST-04 | Shipping address | API and database | Personal data exposure, order redirection |
| AST-05 | Cart and orders | Frontend state and backend | Unauthorized content edits or transactions |
| AST-06 | Admin privileges | Admin portal and backend | Unauthorized catalog or content changes |
| AST-07 | Uploaded files | Object storage and preview origin | Stored XSS, malware, or parser abuse |
| AST-08 | Payment state | Backend and payment provider | Payment status spoofing |
| AST-09 | Access logs and CSP reports | Monitoring pipeline | URL, identifier, or sensitive data exposure |

Assign an owner to each asset. For example, the Identity team owns session lifecycle, Commerce owns orders, Platform owns reverse proxies and security headers, and Content owns upload/preview.

### Describing Data Flows

For each feature, record:

1. Who initiates the action?
2. To which host does the browser send the request?
3. Which cookies or tokens are sent?
4. Where does the server authenticate and authorize?
5. What data is returned to the browser?
6. Are iframes, redirects, or third-party scripts involved?
7. Is data stored in cookies, `localStorage`, `IndexedDB`, `Cache Storage`, or server sessions?
8. Does the action modify state?

Example flow for updating an address:

- The user opens the account page on `shop.example.test`.
- The frontend sends `POST /api/profile/address` with the session cookie and CSRF token.
- The BFF verifies the session, CSRF token, and profile ownership.
- The BFF calls the internal profile service.
- The browser receives the status and scoped data.
- The server logs an audit event containing no cookies or tokens.

This flow should use the same origin for browser-facing APIs when architecture permits. The BFF can call internal services from the server, avoiding keeping service tokens in the browser or opening broad CORS to multiple backends.

## 4. Inventorying Origins, Sites, and Browsing Contexts

### Origin Inventory Table

An origin comprises scheme, host, and effective port. Site governs other policies such as `SameSite` cookies and can encompass multiple distinct origins.

| ID | Origin | Relationship | Trust Level | Purpose |
|---|---|---|---|---|
| ORG-01 | `https://shop.example.test` | Primary origin | Trusted within app scope | Frontend and BFF |
| ORG-02 | `https://admin.example.test` | Different origin, usually same site as shop | Conditionally trusted | Administration |
| ORG-03 | `https://evil.example.test` | Different origin, usually same site | Untrusted in lab | Sibling subdomain testing |
| ORG-04 | `https://shop-preview.exampleusercontent.test` | Different site | Untrusted content | File preview |
| ORG-05 | `https://pay.partner.invalid` | Cross-site | Integrated third party | Payment |
| ORG-06 | `https://attacker.invalid` | Cross-site | Untrusted | CSRF and embedding tests |

Never use "same domain" as a security label. `shop.example.test` and `admin.example.test` have different origins even though they are usually same-site. `SameSite` cookies may treat those two hosts as same-site while SOP treats them as cross-origin.

### Boundaries to Draw

- **Origin boundary:** determines DOM, storage, and response reading privileges under SOP/CORS.
- **Site boundary:** affects `SameSite` and certain privacy policies.
- **Cookie boundary:** host/domain, path, `Secure`, `HttpOnly`, and `SameSite`.
- **Browsing context boundary:** tabs, popups, iframes, and openers.
- **Storage boundary:** `localStorage`, `sessionStorage`, `IndexedDB`, `Cache Storage`, and partitioning.
- **Process boundary:** renderer sandbox and site isolation implemented by the browser.
- **Network boundary:** requests, responses, redirects, CORS, CORP, and CSP.
- **Application boundary:** backend authentication, authorization, and business validation.

~~~mermaid
flowchart TB
    subgraph Browser["Browser session"]
        subgraph Shop["shop.example.test - trusted app"]
            UI["Frontend DOM / JavaScript"]
            Cookie["Host-only session cookie"]
            State["CSRF token / transient state"]
            BFF["Same-origin BFF /api"]
        end
        subgraph Admin["admin.example.test - separate origin"]
            AdminUI["Admin UI"]
        end
        subgraph Preview["Isolated preview site"]
            FileFrame["Sandboxed preview"]
        end
        Payment["Payment provider page"]
    end
    Services["Internal services / database"]
    Monitoring["Security monitoring"]
    UI --> Cookie
    UI --> State
    UI --> BFF
    BFF --> Services
    AdminUI --> Services
    UI -->|Top-level redirect| Payment
    UI -->|Sandbox / postMessage| FileFrame
    BFF --> Monitoring
    Shop --> Monitoring
~~~

The diagram is a logical model. Browsers may partition processes and storage in their own ways; do not infer that each box maps one-to-one to an OS process or physical storage area.

### Auditing Cookie and Storage Inventory

Specify which cookies are set by which host and which servers must receive them:

| Cookie | Setting Host | Expected Attributes | Purpose |
|---|---|---|---|
| `__Host-session` | `shop.example.test` | `Secure`, `HttpOnly`, `Path=/`, `SameSite=Lax`, no `Domain` | User session |
| `__Host-admin-session` | `admin.example.test` | `Secure`, `HttpOnly`, `Path=/`, `SameSite=Strict` or `Lax` per flow | Admin session |
| CSRF token | Server-side session and form/header | Not a session cookie | Verify state-changing requests |
| Payment state | Backend | Time-limited state/nonce | Bind callback to checkout session |

Cookies are not isolated by port. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` on supporting browsers. Host-only cookies restrict which host receives the cookie; they do not replace CSRF protection against sibling subdomains.

Document what data is stored in `localStorage` or `IndexedDB`. Never store long-lived session secrets or refresh tokens in storage readable by same-origin JavaScript if the architecture has a safer option. Never treat `Cache Storage` as a long-term authorized data store; caches can persist after sessions change.

## 5. Comprehensive Threat Model

### Identifying Attackers and Capabilities

| Actor | Assumed Capability | Should Never Assume |
|---|---|---|
| Cross-site website | Sends forms/navigations and certain requests | Cannot read cross-origin responses by default |
| Compromised sibling subdomain | Sends requests to same-site hosts, can host content on that subdomain | SameSite will always block requests |
| XSS script in shop origin | Runs with main origin privileges, manipulates DOM and calls APIs | HttpOnly or SOP will stop same-origin scripts |
| Third-party script | Runs with document privileges if embedded directly | CDN or vendor is always safe |
| Malicious file uploader | Uploads HTML/SVG or parser-interpreted files | Client-sent MIME type is trustworthy |
| Extension | Can read/modify pages per granted permissions | Browser policies apply identically to website scripts |
| Network attacker | Can attack insecure connections or downgrade if weakly configured | HTTPS by itself proves app content is safe |

### Attack Paths and Controls

| ID | Attack Path | Affected Asset | Primary Controls |
|---|---|---|---|
| TH-01 | Stored/reflected XSS in product page | DOM, session, and account data | Output encoding, safe DOM, CSP, Trusted Types |
| TH-02 | CSRF to address update endpoint | User profile | Synchronizer token, Origin check, SameSite |
| TH-03 | Clickjacking checkout or admin page | Sensitive actions | `frame-ancestors`, compatible `X-Frame-Options` |
| TH-04 | CORS allowlist reflects arbitrary origin | Session-scoped API responses | Exact allowlist, credentials policy, `Vary: Origin` |
| TH-05 | Sibling subdomain sends same-site request | Cookie-authenticated endpoints | CSRF token, Origin validation, Fetch Metadata |
| TH-06 | Uploaded HTML/SVG runs in main origin | Cookies, DOM, and shop data | Isolated preview origin, sandbox, MIME/nosniff |
| TH-07 | `postMessage` listener trusts spoofed message | Frontend state and actions | Validate origin, source, and schema |
| TH-08 | Altered service worker or stale cached response | Page content and state | Narrow scope, deploy controls, cache versioning |
| TH-09 | Compromised third-party script | Same-origin DOM and data | Minimize scripts, SRI where applicable, CSP, vendor review |
| TH-10 | Spoofed payment redirect/callback | Payment state and orders | State/nonce, callback signature, server-to-server verification |

### Assessing Likelihood and Impact

Use your organization's consistent scoring scale. If no internal standard exists, use an illustrative matrix:

- Likelihood: 1 = rare, 2 = unlikely, 3 = possible, 4 = likely, 5 = very likely.
- Impact: 1 = low, 2 = limited, 3 = significant, 4 = severe, 5 = critical.
- Risk score = Likelihood × Impact.

| Score | Reference Level | Action |
|---|---|---|
| 1–4 | Low | Monitor and address on schedule |
| 5–9 | Medium | Assign owner and due date |
| 10–16 | High | Prioritize remediation before release if sensitive data is involved |
| 17–25 | Very High | Block release or apply emergency mitigations per process |

Scores are solely a prioritization aid. A risk with very high impact must not be downplayed merely because likelihood is unclear. Record both assessment confidence and missing assumptions.

## 6. Designing the Control Suite

### Session Cookies and Session Lifecycle

Shop session cookies should be host-only, `Secure`, `HttpOnly`, and `SameSite` matched to business flows:

~~~http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Design requirements:

- Omit `Domain` unless cookie sharing across subdomains is required.
- Rotate session IDs after login and upon privilege changes.
- Invalidate server-side sessions on logout or expiration.
- Never write cookie values to logs, traces, or frontend telemetry.
- Configure idle and absolute lifetimes per threat model.
- Verify redirect and SSO behavior if `SameSite` impacts flows.

The admin portal should have a separate session and authentication policy tailored to its higher privileges. Never share session cookies between shop and admin merely because both hosts are same-site.

### CSRF Protection

For state-changing requests using session cookies:

- Use a session-bound synchronizer token.
- Validate the token before executing side effects.
- Validate exact `Origin`; use `Referer` fallback per policy.
- Use Fetch Metadata as defense in depth.
- Declare `SameSite` explicitly.
- Never execute side effects over GET.
- Enforce authorization and data validation on the backend.

Origin verification example:

~~~js
const trustedOrigin = "https://shop.example.test";

function requireTrustedOrigin(req, res, next) {
  const origin = req.get("Origin");

  if (origin !== trustedOrigin) {
    return res.sendStatus(403);
  }

  next();
}
~~~

This is an illustrative control layer. Production endpoints must explicitly handle requests lacking `Origin`, `Referer`, and non-browser clients. Origin is not proof of user authentication; sessions, CSRF tokens, and authorization are still required.

### CORS for Browser-Facing APIs

The recommended architecture uses a same-origin BFF at `/api`, so the browser does not need CORS for primary API requests. If a cross-origin endpoint is genuinely needed for a web client, configure a specific allowlist:

~~~http
Access-Control-Allow-Origin: https://admin.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Never reflect arbitrary `Origin` headers. Never use wildcards when responses require credentials. Permit only required methods and headers. Test both preflight and main requests; remember simple requests can reach the server even when the browser does not expose responses to JavaScript.

### CSP and Trusted Types

An initial policy for the shop page may look like:

~~~http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; style-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; img-src 'self' https://images.example-cdn.test; connect-src 'self'; font-src 'self'; frame-src https://pay.partner.invalid; upgrade-insecure-requests
~~~

This example must be tailored to real resources. Nonces must be generated randomly per response and attached strictly to authorized scripts/styles. Never use placeholder strings as production nonces. If checkout performs a top-level redirect to the payment provider, do not open `frame-src` for the provider unless embedding it in an iframe.

For supporting browsers and applications, consider Trusted Types:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types shop-app
~~~

Trusted Types helps control specific DOM injection sinks. Verify target browser support and design safe fallbacks. It does not replace output encoding, safe DOM APIs, or XSS testing.

### Clickjacking and Iframes

If the shop does not need to be embedded, set:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

If a specific route needs embedding, allow only verified partner origins via `frame-ancestors`. Never open the entire site to arbitrary frames.

File previews should be served from a separate site such as `exampleusercontent.test`, never the shop origin. Use a sandboxed iframe with minimal privileges:

~~~html
<iframe
  src="https://shop-preview.exampleusercontent.test/file/preview-001"
  sandbox=""
  referrerpolicy="no-referrer"
  title="File preview">
</iframe>
~~~

If scripts are needed in previews, grant `allow-scripts` only after evaluation; never combine `allow-scripts` and `allow-same-origin` for untrusted content same-origin with the application. Never send shop session cookies to the preview host.

### Supplementary Security Headers

| Header | Reference Value | Purpose |
|---|---|---|
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` once all subdomains are HTTPS-ready | Mitigates HTTP downgrades |
| `X-Content-Type-Options` | `nosniff` | Prevents unintended MIME sniffing |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Limits outbound referrer data |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=()` if unused | Restricts device APIs |
| `Cross-Origin-Opener-Policy` | `same-origin` if compatible | Isolates opener/browsing contexts |
| `Cross-Origin-Embedder-Policy` | `require-corp` if cross-origin isolation is needed | Requires cross-origin resources to satisfy policy |
| `Cross-Origin-Resource-Policy` | `same-origin` for applicable sensitive assets | Limits embedding resources from other contexts |

Never enable COEP mechanically. It can break cross-origin images, fonts, scripts, or workers if CDNs lack proper CORS/CORP headers. Enable HSTS `includeSubDomains` only when all relevant subdomains are HTTPS-ready and actively managed.

## 7. Designing Controls for Special Integrations

### Payment Provider

Prefer top-level redirects to the payment provider instead of embedding payment pages when business flows permit. The backend creates a payment intent linked to the order ID and a short-lived random state. When the browser returns, the backend verifies the state and retrieves transaction status over a server-to-server channel or verifies signatures per provider protocol.

Never trust browser-sent query parameters like `status=success`. Never treat the browser returning to a success page as proof of payment.

### File Upload and Preview

- Validate files server-side; never trust client-sent `Content-Type`.
- Validate size, file type, and applicable format signatures.
- Never serve untrusted HTML/SVG from the shop origin.
- Use `attachment` disposition for file types not needing inline rendering.
- When previewing, use a separate origin, CSP, and sandbox.
- Bound parser execution, timeouts, and processing resources.
- Prevent previews from accessing shop cookies or sensitive APIs.

### postMessage

If a widget or iframe needs to communicate, design a narrow message schema:

~~~js
const trustedFrameOrigin = "https://pay.partner.invalid";
const frame = document.querySelector("#payment-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== trustedFrameOrigin) return;
  if (event.source !== frame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return;
  if (data.type !== "PAYMENT_UI_READY") return;

  notifyPaymentUiReady();
});
~~~

Never accept generic commands like `EXECUTE`, `NAVIGATE`, or arbitrary payloads. Never let messages determine payment status or authorization; the backend must verify the transaction.

### Service Workers and Caching

If the shop uses a service worker:

- Register the worker from the primary origin in a secure context.
- Keep scope narrow and control the script path.
- Do not cache responses containing personal data or account state without an explicit strategy.
- Clear or invalidate caches appropriately on logout.
- Ensure updates do not retain stale workers unexpectedly.
- Never treat a cache hit as proof that a session remains valid.
- Verify worker control and cache versions after deployment.

## 8. Building the Consolidated Test Matrix

Each case requires an ID, objective, preconditions, reproduction steps, expected result, actual result, browser/version, evidence, and status. Group cases for easy execution against changes.

### Origin, SOP, and CORS

| ID | Scenario | Expected Result |
|---|---|---|
| BR-01 | Origin with different scheme, host, or port reads shop DOM | SOP blocks |
| BR-02 | Sibling subdomain accesses shop DOM | SOP blocks even though usually same-site |
| BR-03 | Allowlisted origin reads API | Only permitted responses are exposed |
| BR-04 | Unknown origin reads API | JavaScript cannot read response |
| BR-05 | CORS credentials combined with wildcard | Browser refuses to expose response |
| BR-06 | Simple request with side effects | Backend still verifies CSRF and authorization |
| BR-07 | Preflight with disallowed method/header | Main request is not sent via that preflight flow |

### Cookies, CSRF, and Sessions

| ID | Scenario | Expected Result |
|---|---|---|
| BR-08 | Session cookie missing CSRF token | State-changing request rejected |
| BR-09 | Valid CSRF token in session | Request accepted if authorization is valid |
| BR-10 | Token belonging to another session | Rejected |
| BR-11 | Request from same-site sibling subdomain | Origin/token validation blocks forgery |
| BR-12 | GET triggers data modification | No side effects |
| BR-13 | HttpOnly cookie | JavaScript cannot read cookie |
| BR-14 | Secure cookie over HTTP | Not sent per Secure rule |
| BR-15 | Logout and session rotation | Old session is no longer accepted |
| BR-16 | SameSite in top-level navigation and iframes | Behavior matches documented policy |

### XSS, CSP, and Clickjacking

| ID | Scenario | Expected Result |
|---|---|---|
| BR-17 | Inline script without nonce/hash | Enforced CSP blocks |
| BR-18 | Script from host outside allowlist | Blocked |
| BR-19 | DOM sink receives untrusted string | Safe API/Trusted Types blocks injection per design |
| BR-20 | Disallowed origin embeds shop | `frame-ancestors` blocks |
| BR-21 | CSP Report-Only logs violations | Report generated; that policy does not block |
| BR-22 | Dashboard displays CSP reports | Data is encoded and minimized |

### Iframes, Files, and Integrations

| ID | Scenario | Expected Result |
|---|---|---|
| BR-23 | Cross-site preview origin | Cannot read shop cookies or DOM |
| BR-24 | Sandboxed iframe without script permission | Preview scripts do not run |
| BR-25 | `postMessage` from unknown origin | Listener ignores |
| BR-26 | `postMessage` valid origin but wrong source/schema | Listener rejects |
| BR-27 | User-uploaded HTML/SVG file | Does not execute in shop origin |
| BR-28 | Payment callback has invalid state | Backend rejects |
| BR-29 | Cache after logout | Does not display old account data |
| BR-30 | Service worker update | Worker and cache match expected version |

### Browsers and Platforms

| ID | Environment | Scope |
|---|---|---|
| BR-31 | Chromium desktop | Primary test suite |
| BR-32 | Firefox desktop | SOP, CORS, cookies, CSP |
| BR-33 | WebKit automation | Engine-specific behavior |
| BR-34 | Real Safari if supported | Cookies, storage, permissions, iframes |
| BR-35 | Mobile browsers if supported | Navigation, viewport, cookies, and permissions |
| BR-36 | Private / third-party-cookie-restricted profile | Storage partitioning and login flows |

Not every case needs to run on every combination. Define test tiers: smoke across engines after security changes, full regression before release, and manual/device tests for platform-dependent features.

## 9. Collecting Evidence

Evidence must tell reviewers where the test ran, under what conditions, what actions were taken, and what result proves the conclusion.

### Minimum Evidence Package

| Type | Content | How to Sanitize |
|---|---|---|
| HTTP response headers | CSP, CORS, cookie policy, and security headers | Omit `Set-Cookie` values |
| Network trace | Request URL, method, status, and relevant headers | Strip `Cookie`, `Authorization`, and sensitive queries |
| Console | CSP violations and browser exceptions | Remove entries potentially containing tokens or personal data |
| Screenshots | UI state and error messages | Redact real emails, addresses, order IDs |
| Server logs | CSRF validation, authorization, and business outcomes | Use pseudonymized request IDs |
| Browser metadata | Name, version, engine, and OS | Collect only necessary level |
| Test output | Expected/actual, assertions, and test ID | Do not print tokens/cookies or raw payloads |

### Evidence Rules

- Use mock data and test accounts.
- Never store session cookies, CSRF tokens, access tokens, or passwords in artifacts.
- Redact query strings that may contain emails, order IDs, or state.
- Never attach raw CSP reports before stripping sensitive data.
- Record timestamp and timezone.
- Record commit/build ID to link to releases.
- Clearly note whether tests ran automatically or manually.
- Clearly note untested environments.

### Sample Evidence Record

| Field | Sample Value |
|---|---|
| Test ID | BR-08 |
| Build | `web-2026.11.22.1` |
| Browser | Chromium, version recorded from test runner |
| Source origin | `https://attacker.invalid` |
| Target origin | `https://shop.example.test` |
| Precondition | Logged in with lab account |
| Action | Send form POST missing CSRF token |
| Expected | Backend returns 403, makes no changes |
| Actual | Record status and result from server |
| Evidence | Redacted network trace and request ID |
| Status | Pass / Fail / Blocked / Not run |

Never mark a case Pass merely because the page displayed no error. Verify backend state or the corresponding response.

## 10. Monitoring and Operations

### CSP Violation Reporting

Use Report-Only to observe new policies before enforcing. Example reporting configuration:

~~~http
Reporting-Endpoints: csp="https://shop.example.test/csp-reports"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp; report-uri /csp-reports
~~~

The report endpoint must:

- Cap body size and number of reports per request.
- Support formats sent by target browsers.
- Validate JSON, normalize fields, and cap field lengths.
- Strip sensitive query/fragment parameters before storing.
- Never fetch `blocked-uri` or render reports as HTML.
- Rate-limit and process asynchronously.
- Track parse errors, dropped reports, and queue latency.

Never automatically add hosts from CSP reports to allowlists. Every source must be verified and reviewed.

### Security Event Logging

Monitor aggregated events:

- CSRF rejections by route and reason.
- CORS denials and preflight failures.
- CSP violations by policy ID, directive, and release.
- Clickjacking or iframe blocks in appropriate tests/telemetry.
- Session rotation, logout, and authentication failures.
- File preview rejections and MIME mismatches.
- Service worker/cache version mismatches.

Never log cookie values, tokens, `Authorization` headers, or sensitive bodies. Use pseudonymized request IDs and correlation IDs.

### Alerting

Alert on meaningful changes:

- Sudden spike in CSRF rejections on sensitive routes.
- New CSP violations appearing after a release.
- Non-allowlisted origins attempting to read APIs or trigger state-changing requests.
- Persistent errors on the report endpoint.
- Unexpected MIME types or behaviors in file previews.
- Stale caches continuing to serve data after logout.

Never alert solely because CSP report count is zero. The reporting pipeline might be down or browsers might not be sending reports. Maintain a dedicated health check for the endpoint.

## 11. Remediation Plan and Risk Register

Each finding requires an owner, severity, deadline, interim mitigation, permanent fix, and verification method.

| ID | Sample Finding | Reference Severity | Remediation | Closing Evidence |
|---|---|---|---|---|
| R-01 | State-changing endpoint missing CSRF token | High | Add token, Origin, and Fetch Metadata checks | Tests BR-08 to BR-12 |
| R-02 | CSP allows `unsafe-inline` without justification | High | Refactor inline scripts, use nonces/hashes | Tests BR-17, BR-19 |
| R-03 | File preview shares shop origin | Very High | Isolate preview to separate site and sandbox | Tests BR-23 to BR-27 |
| R-04 | CORS reflects arbitrary Origins | High | Exact allowlist, credentials policy | Tests BR-03 to BR-07 |
| R-05 | Admin and shop share broad Domain cookie | High | Separate host-only session cookies | Tests BR-13 to BR-16 |
| R-06 | Missing CSP report pipeline | Medium | Add endpoint, parser, dashboard, and alerts | Tests BR-21, BR-22 |

### Risk Register Template

| Field | Content |
|---|---|
| Finding ID | Unique finding identifier |
| Asset | Affected asset |
| Threat | Attack scenario |
| Boundary | Bypassed or misconfigured boundary |
| Likelihood | Score and rationale |
| Impact | Score and rationale |
| Risk score | Likelihood × Impact or organizational method |
| Existing control | Current control and status |
| Remediation | Concrete action |
| Owner | Responsible person/team |
| Due date | Target deadline |
| Verification | Test ID and closing evidence |
| Residual risk | Remaining risk |
| Acceptance | Approver, rationale, and review date |

Never close a finding merely because code was merged. Re-run tests and inspect the actually deployed configuration. If accepting a risk, record scope, expiration, approver, and re-evaluation triggers.

## 12. Pre-Release Review Process

### Gate 1: Architecture

- Origin inventory has owners and purposes.
- Cookie scope matches the architecture.
- Third-party scripts and iframes have clear trust boundaries.
- Uploads/previews are isolated.
- APIs enforce server-side authentication and authorization.

### Gate 2: Security Controls

- CSP and security headers are verified on live responses.
- CSRF protection applies to all cookie-authenticated state-changing operations.
- CORS permits only necessary origins.
- Cookies have appropriate `Secure`, `HttpOnly`, and `SameSite`.
- `postMessage` validates origin, source, and schema.
- Service workers and caches have clear lifecycles.

### Gate 3: Verification

- Test matrix has Pass/Fail/Blocked/Not run statuses.
- Tests ran on target engines.
- Safari/device tests completed if within scope.
- Evidence has been sanitized.
- High-severity findings have remediation plans or risk acceptance decisions.

### Gate 4: Operations

- CSP report endpoint has a health check.
- CSRF/CORS/security events have appropriate metrics.
- Owners receive alerts and know response runbooks.
- Security policy rollback plan has been reviewed.
- Dossier includes update date and responsible owner.

Never use an aggregate score to mask a critical finding. Release gates must evaluate impact, evidence, and residual risk.

## 13. Capstone Exercise

Complete the dossier for the simulated shop application following these steps.

### Part A: System Context and Asset Inventory

1. Document frontend, BFF, admin, preview, payment, and monitoring components.
2. Inventory session cookies, CSRF tokens, profiles, orders, uploaded files, and payment state.
3. Assign an owner and sensitivity level to each asset.
4. Describe at least three data flows: profile update, checkout, and file preview.

### Part B: Origins and Trust Boundaries

1. Complete the origin inventory with scheme, host, port, site, purpose, and trust level.
2. Mark pairs that are same-site yet cross-origin.
3. Document which cookies are sent to which hosts.
4. Identify storage scopes and partitioning behavior.
5. Draw the diagram covering browser, backend, iframes, payment, and third parties.

### Part C: Threat Model

1. Write at least six attack paths.
2. Specify affected assets, attacker capabilities, and relevant boundaries.
3. Assess likelihood, impact, and confidence.
4. Select three risks requiring immediate remediation first.
5. List assumptions needing test verification.

### Part D: Security Controls

1. Propose host-only session cookies and `SameSite`.
2. Design CSRF tokens and Origin validation.
3. Define CORS allowlists or explain why a same-origin BFF eliminates CORS requirements.
4. Write a CSP matching the inventoried resources.
5. Define `frame-ancestors`, iframe sandbox, and `postMessage` schemas.
6. Propose security headers, service worker, and cache policies.
7. Define fallbacks when browsers lack Trusted Types support or enforce third-party cookie blocking.

### Part E: Testing and Evidence

1. Select test cases from the BR-01 to BR-36 matrix.
2. Execute them in the lab environment and target browsers.
3. Record expected/actual results, request IDs, and sanitized evidence.
4. Classify each as Pass, Fail, Blocked, or Not run.
5. Create findings for every bug with real impact.

### Part F: Monitoring and Remediation

1. Define events for CSP, CSRF, CORS, and file previews.
2. Identify permitted log fields and fields that must be stripped.
3. Set alert thresholds and owners.
4. Populate the risk register.
5. Build a prioritized remediation plan.
6. Write the release decision: Ready, Ready with accepted risk, or Not ready, backed by evidence.

### Final Summary Table

| Item | Status | Evidence or Notes |
|---|---|---|
| Asset inventory | | |
| Origin inventory | | |
| Trust boundary diagram | | |
| Threat model | | |
| Cookie/session design | | |
| CSRF/CORS controls | | |
| CSP/Trusted Types | | |
| Iframe/file isolation | | |
| Security headers | | |
| Browser test matrix | | |
| Monitoring/alerting | | |
| Risk register | | |
| Remediation owners | | |
| Residual risk approval | | |
| Release decision | | |

## 14. Completion Criteria

The dossier is considered complete when:

- Every origin has a clearly documented owner, purpose, trust level, and site relationship.
- Cookies and storage are mapped to hosts, contexts, and consumed data.
- Sensitive flows have threat models and server-side controls.
- CORS, CSRF, CSP, iframes, and file previews have documented configurations or design decisions.
- Every finding has a severity, owner, remediation, and verification method.
- Test evidence records browser/version and contains no secrets.
- Unexecuted cases are clearly marked; never assumed Pass.
- Residual risks have an approver and review date.
- Release decision is grounded in evidence and residual risk levels.

If a section still lacks data, the dossier may still be handed over marked unverified with follow-up actions. Never fabricate completion by filling expected results into actual-result columns.

## 15. Key Takeaways

- Browser security is a system of multiple boundaries: process, site, origin, browsing context, cookie, storage, and network.
- Origin consists of scheme, host, and port; site can group multiple origins and affects SameSite.
- SOP restricts cross-origin data reading; CORS opens controlled response reading.
- Cookies are sent based on host/domain, path, `Secure`, `HttpOnly`, `SameSite`, and browser policies; cookies are not isolated by port.
- CSRF requires tokens and server-side request checks; CORS or SameSite alone is insufficient.
- XSS can execute with the privileges of the affected origin; CSP and Trusted Types serve as mitigation layers alongside output encoding.
- Clickjacking must be controlled with `frame-ancestors` and proper iframe configuration.
- Untrusted content requires a separate origin, sandboxing, and safe file handling.
- Evidence must be reproducible, sanitized, and tied to a specific browser/build.
- A security dossier is valuable only when it clearly separates Designed, Implemented, and Verified, and tracks residual risks with owners.
