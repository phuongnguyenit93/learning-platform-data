# Diagnosing Missing Coverage, Lost Sessions, and False Positives

## 1. Scenario: A ZAP Report with Zero High Alerts Does Not Guarantee a Secure App

A team operates an Orders service consisting of an SPA, a REST API, and an authentication gateway. In CI, **OWASP ZAP** runs for 20 minutes and produces an HTML report with 0 High alerts. The team prepares to release. However, upon inspecting the traffic:

- Over half of the requests to `/api/orders/*` received `401 Unauthorized` because the test user's access token expired.
- Several requests returned `200 OK`, yet the body was the login page HTML rather than JSON from the API endpoint.
- OpenAPI defines 42 operations, while ZAP History recorded only 19 **method + path** combinations.
- Some requests hit internal routes outside the approved scope because the Context regex was overly broad.
- The report contains a "Cookie Without HttpOnly" alert on the `ui-theme` cookie storing only UI preferences, whereas a real admin route was never scanned.

Can you conclude "ZAP detected no High alerts"? **Yes, but only for the traffic and rules that actually ran.** Can you conclude "the API underwent thorough security testing"? **No.** Lost authentication, missing discovery, and unverified alerts are three distinct problems.

This lesson belongs to the **DAST with ZAP** chapter of the **DEVSECOPS_SAST_DAST** module. The module teaches how to distinguish **SAST** from **DAST**, analyze source code and running applications, and use **Semgrep, CodeQL, and ZAP** in CI/CD. This lesson focuses on **diagnosing missing coverage, lost sessions, and false positives** so that a "green job" or "0 alerts" is never mistaken for false assurance.

> **Safety Scope:** Only test applications and environments authorized by the owner, preferring lab/staging with synthetic data. Never run active scans against production, payment endpoints, email senders, account mutations, or data deletion without explicit controls and approval. All URLs, accounts, organizations, and logs below are illustrative examples.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authorized scope**, **discovered**, **actually requested**, **validly authenticated**, and **tested by rules**.
2. Build a coverage matrix by host, scheme, operation, role, tenant, session state, and test case.
3. Diagnose missing endpoints caused by **Context regexes**, OpenAPI imports, spiders, Client Spider, browser state, proxies, or generated URLs.
4. Distinguish lost sessions from **legitimate authorization 403s**, expected redirects, WAF blocks, CSRF errors, and application errors.
5. Configure the **Context → Authentication → Session Management → Verification → Users** model and confirm reauthentication.
6. Read **Risk**, **Confidence**, **Evidence**, **Attack**, and HTTP request/response details of a ZAP alert; re-verify false positives.
7. Distinguish false positives from verified findings, risk acceptance, incomplete scans, and **false negatives from missing coverage**.
8. Use Automation Framework jobs, tests, `passiveScan-wait`, and `exitStatus` without turning scanner failures into PASS.
9. Enforce **scan health, authenticated coverage, and finding triage** as separate quality gates in CI/CD.
10. Produce reports with evidence, limitations, owners, and regression tests.

## 2. Three Quality Axes That Must Be Evaluated Independently

| Axis | Question | Required Result |
|---|---|---|
| **Coverage** | Which routes, methods, roles, states, and data did we traverse? | Expected vs. observed inventory, with gaps explained. |
| **Authentication/session health** | Were requests sent as the right test principal with a valid session? | Positive controls, login detection, renewal metrics, backend evidence. |
| **Finding validity** | Does the alert reflect a real issue? Are confidence/impact classified accurately? | HTTP evidence, reproduction, FP/TP/unknown triage. |

A run can have **0 verified findings** yet **FAIL coverage**. A run can **pass coverage** yet still have a **High finding**. A run can also contain a **legitimate FP alert** alongside an **untested real vulnerability**; suppressing the FP does not fix coverage.

### 2.1. Suggested internal reporting statuses

```text
SCAN_READY
DISCOVERY_INCOMPLETE
AUTH_NOT_READY
SESSION_LOST
REQUIRED_COVERAGE_MISSING
SCANNER_OR_ADDON_ERROR
PASSIVE_SCAN_QUEUE_NOT_DRAINED
ACTIVE_SCAN_NOT_AUTHORIZED
FINDING_UNVERIFIED
VERIFIED_FINDING
FALSE_POSITIVE_CONFIRMED
SCAN_COMPLETED_WITH_LIMITATIONS
PASS_WITHIN_VERIFIED_SCOPE
```

These are **illustrative internal labels**, not an official ZAP enum. When unverified, use `UNKNOWN/REVIEW_REQUIRED` rather than defaulting to PASS.

## 3. What Does ZAP DAST Actually Observe?

**DAST** observes requests/responses and behavior of a deployed application within reachable boundaries. ZAP can use:

- **Manual proxy:** a developer browses pages or calls APIs through the proxy.
- **Traditional Spider:** follows HTML links and supported URL sources.
- **Client Spider:** assists with discovering modern applications relying on client-side state.
- **AJAX Spider:** legacy browser crawler, still used in some workflows.
- **OpenAPI/GraphQL import:** feeds operation/schema definitions into the target tree.
- **Passive scanning:** analyzes observed traffic without altering requests.
- **Active scanning:** actively sends probe requests that can have side effects.
- **Scripts/Authentication Helper/Automation Framework:** supports login, sessions, contexts, sequencing, and checks.

**Not every engine/add-on is bundled in every ZAP image.** Always record the core version, add-on IDs/versions, scan policy, and actual job configuration.

### 3.1. Distinguishing "discovery" from "testing"

```mermaid
flowchart LR
    A["API inventory / routes / roles"] --> B["Discover/import URLs"]
    B --> C["Request reaches intended backend"]
    C --> D["Correct authenticated principal"]
    D --> E["Relevant rule or assertion executed"]
    E --> F["Evidence / finding / coverage"]
```

OpenAPI may declare `DELETE /orders/{id}`, which does not mean ZAP sent DELETE, used an authenticated user, reached the handler, or tested authorization. Similarly, a `200` on an SPA page does not verify business API routes.

## 4. Define the Scope Contract Before Starting ZAP

Valid scope must be approved by the system owner prior to scanning:

| Component | Lab Example | Rationale |
|---|---|---|
| Host/scheme/port | `https://staging.example.test` | Avoid scanning production or third parties. |
| Path allowlist | `/api/v1/orders/*`, `/health` | Prevent the scanner from drifting arbitrarily. |
| Path denylist | `/api/payments/charge`, `/admin/delete-all` | Prevent dangerous side effects. |
| Methods | GET/HEAD passive; PATCH on fixtures with cleanup | Separate safe methods from mutating actions. |
| Test identities | Distinct accounts A, B, and C with defined roles | Test authentication and role-based authorization. |
| Fixtures | Orders A-101, B-201, project P-01 | Establish expected ownership/state. |
| Rate limits | Budgets matched to service/gateway capacity | Avoid overloading the environment. |
| Scan time window | Approved hours with on-call awareness | Enable emergency stop if needed. |
| Logging/correlation | `test-run-id` header, backend traces | Confirm requests reached the application. |
| Cleanup | Reset test DB, revoke tokens | Prevent stale synthetic data buildup. |

**Permission to crawl does not imply permission to actively attack.** ZAP active scanning sends payloads that can alter application state; it requires a separate decision and clear kill switches.

## 5. Context and Scope: Missing Coverage From a Single Regex

A ZAP **Context** groups URLs belonging to an application. Per documentation, **include/exclude regexes match against the full URL**, not just the path. A wrong scheme, host, port, or anchor can exclude every endpoint from scope.

Illustrative Context configuration for staging:

```yaml
# Conceptual Context config; validate against your actual ZAP add-on/version.
env:
  contexts:
    - name: "orders-staging"
      urls:
        - "https://staging.example.test"
      includePaths:
        - "https://staging\\.example\\.test/api/v1/.*"
      excludePaths:
        - "https://staging\\.example\\.test/api/v1/payments/charge.*"
        - "https://staging\\.example\\.test/api/v1/admin/delete-all.*"
```

### 5.1. Four common regex mistakes

1. **Too narrow:** matching `/api/v1/orders` without matching `/api/v1/orders/123`.
2. **Too broad:** using `.*example.*`, accidentally allowing `attacker-example.test` or out-of-scope assets.
3. **Wrong scheme/port:** regex expects `http://` when the target uses `https://`; default ports are often omitted in canonical URLs.
4. **Unescaped dots:** dots in a hostname act as wildcards without `\\.`.

### 5.2. Testing regexes must be part of preflight

```text
ALLOW: https://staging.example.test/api/v1/orders/101
ALLOW: https://staging.example.test/api/v1/projects/1/tasks
DENY:  https://staging.example.test/api/v1/payments/charge
DENY:  https://production.example.test/api/v1/orders/101
DENY:  https://staging.example.test.evil.test/api/v1/orders
DENY:  https://auth.external-idp.test/admin
```

Verify allow/deny behavior in the Context/Sites Tree view and request history rather than trusting YAML on sight. Redirects to an identity provider may need a **separately managed login flow**, without putting the entire IdP into active scan scope.

## 6. Coverage Needs an Independent Inventory Denominator

Counting URLs in ZAP History only shows **what appeared**, not whether all required APIs were covered. Build an inventory from:

- Audited OpenAPI/specs matching the staging deployment.
- Route registries or API gateway mappings owned by the team.
- Test cases and permission matrices from the service owner.
- Approved SPA navigation/state flows.
- In-scope WebSocket/GraphQL operations.
- Async workflows and callback behaviors when a test harness exists.
- Versioned routes, methods, content types, and roles.

### 6.1. Expected operation matrix example

| Operation | Guest | User A | User B | Test Admin | Required Evidence |
|---|---|---|---|---|---|
| `GET /health` | 200 | N/A | N/A | N/A | Public endpoint. |
| `GET /orders/{idA}` | 401/403 | 200 own A | 403/404 per policy | Per policy | A→A positive, B→A negative. |
| `POST /orders` | 401 | 201 on fixture | 201 on fixture | N/A | Create + readback + cleanup. |
| `PATCH /orders/{idA}` | 401 | 200/204 | 403/404 | Per policy | State mutation + backend audit. |
| `GET /projects/{pA}/tasks/{tA}` | 401 | 200 | 403/404 | Per policy | Parent-child ownership. |
| `POST /payments/charge` | Out of active scope | Out | Out | Out | Separate isolated sandbox test. |

**HTTP codes in this table are illustrative expectations**; applications may mask resource existence with 404 instead of 403. Apply your real policy rather than claiming every 404 means missing authorization.

### 6.2. Computing a meaningful coverage ratio

\[
Coverage_{required} =
\frac{\text{Observed and verified mandatory cells}}{\text{Total mandatory cells in inventory}}
\]

For example, out of 50 operation×role×state cells, if valid evidence exists for 32 cells:

\[
Coverage_{required}=32/50=64\%
\]

This is a **team inventory ratio**, not a built-in ZAP metric. A `401` caused by an expired token **must never count** as verifying authorization logic inside the route.

## 7. Multiple Coverage Layers Must Be Measured Separately

| Layer | Denominator / Evidence | Common Pitfall |
|---|---|---|
| **Host** | Approved host/port inventory | Scanning the wrong host/cluster. |
| **Route** | Route templates | Seeing only the home page. |
| **HTTP method** | Method×path | Missing PATCH/DELETE. |
| **Content type** | JSON/form/multipart | Testing query params only. |
| **Principal/role** | Guest/A/B/Admin test | Logging in only as admin. |
| **Tenant/object** | A→A, B→A, tenant A/B | BOLA remains untested. |
| **Workflow state** | Draft/approved/archived | Fixtures cover only one state. |
| **Authentication validity** | Identity probe at request time | Session already expired. |
| **Rule coverage** | Passive/active policy & add-ons | Critical rules disabled or skipped. |
| **Scan health** | Jobs complete, errors, passive queue | Report generated before completion. |

### 7.1. Do not chase "100%" by shrinking the denominator

Removing all admin routes from the expected inventory inflates percentages while weakening security assurance. Every scope change needs an owner, rationale, and audit record. For operations unsafe to active scan, mark them **NOT_TESTED_BY_ACTIVE_SCAN** and document compensating tests rather than deleting them from inventory.

## 8. OpenAPI Import Does Not Equal API Coverage

The ZAP OpenAPI add-on can import operations from a spec, and the Automation Framework provides the `openapi` job. However:

- The spec may be **stale** relative to the staging build.
- `servers` may point to production; override with the staging target URL.
- Dynamic path parameters require valid fixture IDs.
- Optional request bodies/query params might not be populated.
- Auth contexts/users might not be wired to operations.
- Certain requests create resources, change state, or call third parties.
- Redirects, gateways, and WAFs can divert requests away from the target.
- OpenAPI describes endpoints without generating the business sequence needed to reach valid states.

### 8.1. Post-import checks

```text
OpenAPI spec:
  45 operations (GET/POST/PATCH/DELETE grouped)

ZAP imported:
  43 operation templates

ZAP actual requests hitting intended API:
  29 distinct method + route templates

Authenticated, expected JSON and correct user:
  21 combinations

Required negative authorization tests with verified readback:
  9 cases

=> Never report "45/45 endpoints tested" merely because the spec imported.
```

### 8.2. Remediation plan for missing operations

1. Diff operation IDs/methods between the spec and ZAP Sites/History.
2. Verify spec version and `targetUrl`.
3. Provide real fixture IDs to avoid 404s from dummy placeholders.
4. Run authenticated requestor/API tests for the relevant roles.
5. Exclude side-effecting operations from active scans unless approved.
6. Record remaining gaps with an owner and deadline.

## 9. Traditional Spider, Client Spider, AJAX Spider: Choosing the Right Tool

**Traditional Spider** is fast but struggles to discover routes requiring client-side JavaScript. **Client Spider** is ZAP's newer recommended option for modern web apps; **AJAX Spider** still exists and remains usable depending on add-on/version.

| Technique | Best Suited For | Limitations |
|---|---|---|
| Traditional Spider | HTML links, sitemaps, explicit URL patterns. | Misses states revealed only via JS interactions. |
| Client Spider | SPAs/browser navigation, client-side routes. | Consumes browser resources; unaware of business preconditions. |
| AJAX Spider | Legacy JS-heavy browser crawling. | Slower; no longer the primary modern option per docs. |
| OpenAPI import | Contracted REST operations. | May not send valid payloads; lacks auth/fixtures on its own. |
| Manual proxy / scripted requests | Stateful business workflows. | Depends on scripts, fixtures, and coverage design. |

### 9.1. Symptoms of missing discovery

- ZAP only contains `/` and `/login` even though the app has dozens of views.
- Client Spider only captures a loading spinner because APIs return 401.
- Browser navigation works visually, yet ZAP fails to proxy browser traffic.
- Crawling is blocked by robots/policies/anti-automation controls.
- SPA routes appear only after user events the spider never triggers.
- UI action buttons appear only when account state (e.g., an existing order) exists.
- OpenAPI import targets the wrong staging base path.
- Browser workers lack CA trust/certificates or break on CSP/SSO redirects.

**Pinpoint the exact root cause** instead of blindly raising scan duration expecting the crawler to "eventually find everything."

## 10. Authentication Architecture in ZAP

Per official design, these components interact as follows:

```mermaid
flowchart TD
    C["Context + Scope"] --> A["Authentication Method"]
    C --> S["Session Management"]
    C --> V["Verification Strategy"]
    C --> U["Users + Credentials"]
    A --> L["Login / re-login"]
    U --> L
    L --> S
    S --> R["Authenticated HTTP request"]
    R --> V
    V -->|"logged out"| L
    V -->|"logged in"| T["Proceed with expected principal"]
```

- **Authentication Method:** how to authenticate/obtain a token.
- **Session Management:** attaches valid cookies/headers/session tokens to requests.
- **Verification:** determines whether the user is still logged in or logged out.
- **Users:** identities/credentials of each test principal.
- **Context:** application boundaries where these mechanisms apply.

ZAP can automatically re-authenticate when the **Verification Strategy detects logout**; without reliable indicators, the tool may keep sending expired tokens and "scan" error pages.

## 11. Why HTTP 200 Is Not Proof of Being Logged In

Many applications return `200 OK` even without a valid session:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<html><body><form action="/login">...</form></body></html>
```

A genuine API endpoint should return JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"A-101","owner":"user-A","tenant":"tenant-alpha"}
```

Both responses are 200, yet **only the second JSON response** demonstrates the backend returned data for the expected role. Even then, confirm the ID matches your fixture rather than trusting arbitrary strings.

### 11.1. A stronger authentication probe

```text
GET /api/v1/me
Expected with user A:
  HTTP 200
  Content-Type application/json
  body.userId == "user-A"
  body.tenantId == "tenant-alpha"

Expected without session:
  HTTP 401 (or application-specific denied response)
```

**Status code + content type + principal + tenant + backend trace** beats checking HTTP 200 alone. A `200` from a health or public endpoint is not proof of a valid authenticated session.

## 12. Official Verification Strategies and How to Choose

ZAP provides four authentication verification strategies:

| Strategy | Mechanism | When Suitable |
|---|---|---|
| **Check every Response** | Matches logged-in/out regexes on every response. | HTML apps with clear session markers. |
| **Check every Request** | Matches regexes on request headers/body. | Token/session state sent explicitly in requests, though it does not prove the server still accepts it. |
| **Check every Request or Response** | Inspects both requests and responses. | Flows carrying indicators in both directions. |
| **Poll the Specified URL** | Periodically requests a verification URL and checks its response. | APIs offering `/me` or a self-identifying principal endpoint. |

**Never treat the mere presence of an Authorization header as authenticated.** An expired or revoked token still appears in outgoing headers; verifying via a protected endpoint's response proves true validity.

### 12.1. Logged-in/out regexes can misfire

For instance, a logged-in indicator checking only `Welcome` might match a public landing page, tricking ZAP into thinking a session is valid. A logged-out regex matching `login` could trigger on a help article titled "how to login" inside an authenticated page. **Validate regexes against both positive and negative responses.**

### 12.2. Controlling the poll endpoint

- Choose a read-only endpoint with zero side effects.
- Ensure it returns consistent principal/tenant info without shared caching.
- Send requests using the exact cookies/tokens of the user under test.
- Configure a reasonable poll interval to avoid overloading the backend.
- If the probe suffers network errors/5xx/timeouts, record **AUTH_UNKNOWN** and investigate; never assume logged-in.
- Prevent redirects from leaking credentials to other hosts.

## 13. Detecting Lost Sessions: Five Common Response Patterns

| Observation | Likely Cause | What to Check |
|---|---|---|
| Spike in `401 Unauthorized` after 15 minutes | Token expired / refresh failed. | Issuer, expiry, verification, reauth logs. |
| `302 Location: /login` | Cookie/session lost or gateway redirect. | Redirect chain, Set-Cookie, principal. |
| `200 text/html` on a JSON API | SPA/login fallback serving HTML. | Content-Type/body, upstream route. |
| `403 Forbidden` | Insufficient privilege **or** CSRF/WAF/other policy. | User role, CSRF token, WAF event, backend. |
| `429 Too Many Requests` | Rate limiting blocking the scanner. | Throttle, Retry-After, traffic budget. |
| `5xx`/timeouts | Backend/proxy overload or dependency failure. | Logs, health, circuit breakers. |

**There is no universal rule that "every 403 = lost session" or "every 401 = scanner bug."** A 401 for an unauthenticated guest **can be a positive security assertion**, whereas a 401 caused by an expired token when user A expects 200 **is a coverage failure**.

## 14. Specific Causes of Session Timeouts and Refresh Failures

- Access token TTL is shorter than scan duration.
- Refresh token is not updated after token rotation.
- Clock skew between runner, IdP, and API.
- Cookies lack proper `Domain`, `Path`, `Secure`, or `SameSite` attributes in the flow.
- Browser and ZAP do not share the cookie jar/context as expected.
- Login/IdP redirects cross hosts outside the allowlist or get blocked by a proxy.
- Single-use CSRF tokens are replayed by the scanner.
- MFA/CAPTCHA/SSO requires an authorized test-account arrangement rather than raw automation.
- WAF/session anomaly detection blocks the scanner's user-agent or request rate.
- Tokens get revoked when another concurrent session logs in or triggers logout.
- Multiple test users accidentally share one cookie/header state.
- OAuth audience/scopes do not match the API.
- Gateway/BFF authentication differs from internal services; proxy bypass skips an intended verification layer.

### 14.1. Build a timeline during incidents

```text
00:00 Login A succeeds -> /me returns user-A
00:03 Orders GET A-101 -> 200 JSON
00:14 /me -> 200 user-A
00:16 /me -> 401 token expired
00:17 ZAP continues 401 for 180 operations
00:20 Report generated, zero High

Root question:
  Did ZAP detect logout and reauthenticate?
  If not, how many required operations were never reached?
```

Never count 180 `401` requests as 180 completed business-logic checks.

## 15. JWT/OAuth2: Distinguish Having a Token From Having a Valid Token

A JWT sent inside `Authorization: Bearer ...` can still be present even when:

- `exp` has elapsed.
- Issuer/audience/scopes are rejected by the API.
- Signing keys/algorithms mismatch.
- The account is locked or the session was revoked.
- Gateway and backend enforce differing policies.
- Requests hit the wrong tenant or environment.

### 15.1. OAuth2 in ZAP

ZAP supports **OAuth2 Authentication** via its current authentication helper add-on, handling tokens and refresh tokens depending on grant type and configuration. Per ZAP documentation, OAuth2 handling **does not proactively track when an access token expires**; ZAP relies on verification to detect logout and re-authenticate. Auto-detect may use `200`/`401`, though checking principal/tenant accurately warrants an explicit verification endpoint where needed.

**Never hardcode client secrets or refresh tokens directly into committed automation YAML.** Use CI secrets/environment variable substitution per verified ZAP/runner features and tightly scope test accounts.

### 15.2. Separate Authentication Method from Session Management

- **OAuth2/Bearer login:** how an access token is acquired.
- **Header Based Session Management:** attaching the Bearer token to requests.
- **Verification:** detecting 401/invalid tokens and triggering re-login.
- **Application authorization:** whether user A/B is permitted on a given object.

Getting one layer right does not prove the others work.

## 16. Two Users A/B: Valid Authentication Is Not Enough for Authorization Testing

To evaluate BOLA/IDOR, you must know **who owns each object**:

```text
Tenant Alpha: user-A, order A-101, project PA-01, task TA-01
Tenant Beta:  user-B, order B-201, project PB-01, task TB-01

A -> GET order A-101   expect own data (positive control)
B -> GET order A-101   expect no data from A (negative control)
B -> GET order B-201   expect own data (positive control)
Guest -> GET order A-101 expect unauthenticated denial
```

### 16.1. Analyzing a `403` response

If B requests A-101 and gets 403, the policy might be working—but check:

- Was B genuinely logged in with `/me` returning `user-B`?
- Does A-101 exist and can A read it?
- Did the request reach the real backend handler or get blocked generically by a WAF?
- Does the response leak data via body, headers, or async side channels?
- Does policy expect 403 or 404 to avoid leaking object existence?

### 16.2. The "re-logged in as another user" trap

If ZAP session/user contexts share headers or a script sets a global token, a request labeled user B might actually carry user A's token. In that case, B→A returning 200 **does not prove BOLA**. Verify the effective principal via `/me` or backend auth logs **immediately around the request timestamp**.

## 17. Lost Sessions Distort Coverage Denominators, Not Just Alerts

Suppose:

```text
Expected protected operation-role cases: 60
Requests sent: 60
Server returned:
  20 x 200 JSON from intended backend, correct role
  10 x expected 403/404 with valid wrong-owner identity
  25 x 401 due expired token on requests expected 200
   5 x 200 HTML login fallback

Eligible verified cases: 30 / 60 = 50%.
Missing/invalid: 30 / 60 = 50%.
```

Here, the 10 denied cases count because they have **valid authenticated negative controls and policy evidence**. The 25 expired-token 401s and 5 HTML fallbacks **cannot count** toward business-logic coverage. These percentages reflect an illustrative **case inventory**, not a built-in ZAP metric.

### 17.1. Proper remediation steps

1. Mark missing cases as `AUTH_NOT_READY`.
2. Fix verification, token refresh, or session propagation.
3. Re-run **only the missing cases** on fresh fixtures or idempotent state.
4. Record run ID/commit/role/endpoint and clean up afterward.
5. Never merge pre/post results if the build or tenant fixtures changed without reconciliation.

## 18. Authentication Statistics: Rely on Metrics Rather Than Gut Feel

The ZAP Authentication Statistics add-on tracks Context/component state metrics such as:

- `stats.auth.component.state.loggedin`
- `stats.auth.component.state.loggedout`
- `stats.auth.component.state.unknown`
- `stats.auth.component.state.noindicator`
- `stats.auth.component.state.loggedinandout`

Statistic keys and component names can vary across add-ons/versions; verify against your installed inventory and docs. These metrics are useful for spotting:

- Large numbers of unclassified login/logout responses.
- Anomalies aligning with token TTL expiration.
- Missing logged-in indicators in a Context.
- "Authenticated" scans where most traffic was actually logged out.

### 18.1. Do not use counters as sole proof

A rising `loggedin` counter does not prove the user has the right role or tenant. Combine counters with:

- Verification endpoint returning the principal.
- Expected paths/methods observed in requests.
- HTTP status, Content-Type, and response shape.
- Backend traces / test-run correlation IDs.
- Test fixture owner and state.

## 19. Ordered Runbook for Investigating Lost Sessions

```mermaid
flowchart TD
    A["Observed 401/302/login HTML or auth unknown"] --> B{"Target/scope accurate?"}
    B -- "No" --> C["Fix Context, proxy, base URL"]
    B -- "Yes" --> D{"Pre-scan /me for user A/B valid?"}
    D -- "No" --> E["Fix login/session/token/IdP"]
    D -- "Yes" --> F{"Logged-in verification working?"}
    F -- "No" --> G["Fix indicators / poll URL"]
    F -- "Yes" --> H{"Session lost after TTL?"}
    H -- "Yes" --> I["Check token refresh/relogin/rotation"]
    H -- "No" --> J["Check CSRF/WAF/role/clock/network"]
    E --> K["Retest login control"]
    G --> K
    I --> K
    J --> K
    K --> L{"Correct principal + backend reached?"}
    L -- "No" --> M["AUTH_NOT_READY, keep gate"]
    L -- "Yes" --> N["Retry missing case and update coverage"]
```

### 19.1. Diagnostic evidence bundle

- Timestamp and run ID.
- ZAP core/add-on versions and Context ID.
- Test user alias (never log passwords or raw tokens).
- Path/method, expected vs. actual.
- Redacted request/response status, Content-Type, Location, masked auth headers.
- `/me` checks and auth stats around the error window.
- Gateway/WAF/backend traces.
- Build digest and environment.
- Root cause determination, fix, and post-fix verification test.

## 20. When Crawling Succeeds Yet Active Scanning Remains Insufficient

Even when an operation was **discovered and requested**, active scanning may still be invalid or incomplete:

- Rule policy does not enable the relevant input/risk checks.
- The active scan job was disabled or timed out.
- Context user lost authentication while sending mutated requests.
- Endpoints returned login HTML instead of business responses.
- Parameters were unrecognized (nested JSON/GraphQL/file uploads).
- Routes unlock only after specific business preconditions.
- WAF/rate-limiting blocked payloads before reaching the backend.
- Active scan aborted due to safety thresholds (rate/CPU/side effects).
- Stateful mutations were **not authorized for active scanning**.
- Installed add-ons lack the required scanner or differ in version.
- Thresholds set too high suppressed alerts without improving detection.

### 20.1. Four distinct states

```text
DISCOVERED_ONLY
REQUESTED_WITH_VALID_AUTH
ACTIVE_RULES_EXECUTED_WITHIN_ALLOWED_SCOPE
VERIFIED_SECURITY_TEST_RESULT
```

**Never collapse these four states into TESTED merely because an endpoint appears in the Sites Tree.**

## 21. Passive Scan: Inspects Observed Traffic, Does Not Generate Coverage

Per ZAP documentation, the **Passive Scanner** observes requests/responses passing through ZAP without modifying traffic. It excels at inspecting response headers, cookies, and information disclosure in observed responses. However:

- It cannot evaluate responses for routes never requested.
- A request to `/login` does not represent `/orders`.
- A `401` response provides none of the protected business data needing inspection.
- Passive scanning runs asynchronously; generating reports early misses queued items.
- `scanOnlyInScope` settings control which requests get analyzed.
- Installed passive rules and add-on versions govern which alerts can fire.

### 21.1. Waiting for the passive scan queue

The Automation Framework provides `passiveScan-wait` to drain the queue; documentation recommends placing it **after** spiders, imports, and requestors. Sending more traffic afterward refills the queue. Therefore:

```text
discover/import and send safe traffic
 -> passiveScan-wait
 -> evaluate alerts + coverage
 -> generate reports
 -> exitStatus / trusted policy gate
```

A report generated with many items still in the queue must be recorded as `PASSIVE_SCAN_INCOMPLETE` or reprocessed per policy, never treated as a full passive assessment.

## 22. Active Scan: Authorization and Side Effects Matter More Than Coverage

**Active Scan** actively sends probe requests and can mutate data. Run it only against authorized targets with fixtures/cleanup, load caps, and approved time windows.

| Control | Example |
|---|---|
| Allowlist | Only `https://staging.example.test/api/v1/fixtures/*`. |
| Denylist | Never scan payment charging, delete-all, or bulk email endpoints. |
| User | Dedicated test user with minimal required privileges. |
| Rate | Delays/threads sized to target capacity budgets. |
| Duration | `maxScanDurationInMins` and job-level timeouts. |
| Scanner rules | Reviewed rule policy; avoid destructive payload rules unless approved. |
| Observation | WAF/gateway/backend logs and an emergency kill switch. |
| Cleanup | Reset fixture state after testing. |
| Evidence | Which requests truly reached the backend while authenticated. |

**Expanding scope merely to "boost coverage" can violate authorization or cause damage.** Where test permissions are absent, record a coverage gap and request approval or sandbox design instead of self-expanding scope.

## 23. Reading a ZAP Alert Properly Before Calling It a Vulnerability

Per ZAP, each alert links to a request and includes fields such as:

| Field | Example | How to Use It |
|---|---|---|
| `Name / Plugin ID / Alert Reference` | Cookie flag issue / illustrative ID | Identify exact rule and add-on version. |
| `Risk` | Info/Low/Medium/High | Severity assigned by the rule or reviewer. |
| `Confidence` | Low/Medium/High; assignable as FP/Confirmed | Detection certainty, **distinct from Risk**. |
| `URL / Method` | `GET /preferences` | Verify origin/path/method. |
| `Parameter` | `theme` | Input evaluated by the rule. |
| `Attack` | Input value sent during active scan | Not standalone proof of impact. |
| `Evidence` | Header/body snippet | Verify the response actually shows the issue. |
| `History Ref` | Specific HTTP message | Inspect full redacted request/response. |
| `CWE / Reference / Solution` | Risk docs and remediation | Understand rule intent; do not copy fixes blindly. |

### 23.1. Risk vs. Confidence

- **High Risk, Low Confidence:** potential impact is severe, though evidence is weak.
- **Medium Risk, High Confidence:** reliable signal, lower rated severity.
- **False Positive Confidence:** reviewer/filter determined this instance is not a vulnerability.
- **Confirmed Confidence:** verified, though impact/context still must be documented.

ZAP does not emit alerts with Confidence `False Positive` or `Confirmed` on its own; users or filters assign them. Never equate `High Risk` with "successfully exploited."

## 24. False Positive Verification Workflow

An **FP** alert is a rule signal that does not represent a vulnerability in the **specific context**. Distinguish an FP from "a real issue we cannot fix yet."

### 24.1. Eight-step workflow

1. Record alert ID, rule/add-on version, URL/method/parameter, and risk/confidence.
2. Open the raw HTTP request and **original response**; verify target/role/version.
3. Read the official rule documentation, preconditions, and known exceptions.
4. Reproduce **on authorized lab/staging** with harmless inputs, avoiding destructive payloads.
5. Check whether a proxy/gateway/cache/WAF/Content-Type transformed the response.
6. Compare negative and positive controls to confirm real policy behavior.
7. Classify as `TRUE_POSITIVE`, `FALSE_POSITIVE`, `RISK_ACCEPTED`, or `NEEDS_MORE_EVIDENCE`.
8. Record the decision, reviewer, redacted evidence, and regression test; filter only the exact instance with approval.

**Never mark an alert FP simply because it failed to reproduce in a different environment.** Build, session, role, WAF, or request differences may explain the discrepancy.

## 25. FP Example: UI Preference Cookie vs. Session Cookie

Suppose a response returns:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: ui-theme=dark; Secure; SameSite=Lax; Path=/
Set-Cookie: __Host-session=<redacted>; Secure; HttpOnly; SameSite=Lax; Path=/
```

ZAP flags "Cookie Without HttpOnly" on `ui-theme`.

### 25.1. Analysis

- `ui-theme` only stores dark/light UI selection, which frontend JavaScript may need to read.
- `__Host-session` used for authentication already carries `HttpOnly`.
- If `ui-theme` holds no tokens, PII, or security function and policy permits it, the reviewer may treat this alert as **not applicable as a security vulnerability** in this instance.
- However, **never suppress all cookies on the host**, because a new session cookie might genuinely omit the flag.
- If `ui-theme` is ever repurposed to store a session ID, the prior FP decision becomes invalid.

### 25.2. Evidence to record

```yaml
# Illustrative triage record, not a native ZAP schema.
finding:
  tool: ZAP
  rule: "Cookie Without HttpOnly Flag"
  url: "https://staging.example.test/preferences"
  cookie: "ui-theme"
  classification: "FALSE_POSITIVE_REVIEWED"
  rationale: "non-sensitive UI preference; read by JS"
  session_cookie_separate: true
  reviewer: "security-reviewer"
  evidence_ref: "redacted-http-headers-017"
  recheck_if: ["cookie purpose changes", "session flow changes"]
```

## 26. Context-Dependent Alert Example: CSP and Content-Type

A rule fires `Content Security Policy Header Not Set` across:

- `GET /login` returning an **HTML document** with user inputs and scripts.
- `GET /api/orders` returning **JSON**, never rendered as HTML by contract.
- `GET /static/app.js` serving JavaScript assets via another CDN.

Do not assume all three share identical impact, nor declare "CSP does not matter" host-wide. Verify:

1. Actual Content-Type and `X-Content-Type-Options`/sniffing behavior.
2. Whether the response is a top-level document or a subresource/API payload.
3. Whether browsers render or execute untrusted scripts from the response.
4. Whether gateways/CDNs inject the header or routes bypass them.
5. Whether rule scope/path/scan policy aligns with intent.
6. How organizational security policy applies to each response class.

This may be a **true issue on HTML**, while JSON warrants specific impact assessment. **Never use a JSON exception to disable the login page's CSP finding.**

## 27. Why a Single Reflected Response Is Not Enough to Verify XSS

Consider an alert reflecting input inside JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"query":"<redacted-test-marker>"}
```

Reflecting a string in JSON does not automatically produce browser-executable XSS; verify:

- Is the JSON parsed safely or inserted into the DOM via `innerHTML`?
- Is Content-Type strict enough to prevent browser content sniffing?
- Is the response loaded via top-level navigation or XHR/fetch?
- Are there client-side HTML template/DOM sinks?
- Are CSP/sanitizers/framework escaping enforced?
- Does the request/response belong to a valid authenticated business flow?

ZAP DAST captures runtime signals, while **Semgrep/CodeQL SAST** helps trace frontend/backend dataflows alongside it. Neither declare permanent FP based solely on failing to exploit one browser, nor confirm XSS from a single reflected string alone.

## 28. False Negatives From Missing Code/Routes Differ From False Positives

| Case | Interpretation |
|---|---|
| ZAP alerts on a non-sensitive UI cookie | Possible FP after triage. |
| Zero alerts because token expired after 10 minutes | **False negative risk due to `AUTH_NOT_READY`**, not a secure app. |
| Zero alerts because OpenAPI skipped a new route | **Coverage gap**. |
| Zero alerts because active rules were disabled | **Rule coverage gap**. |
| Zero alerts because a WAF blocked the scanner before the backend | **Limited runtime evidence**. |
| Zero alerts even though a known-vulnerable fixture reached the sink | Investigate **rule FN/threshold/config**. |
| Real alert that the business decides not to fix yet | **Risk acceptance**, not FP. |

### 28.1. Precision and recall require ground truth

\[
Precision=\frac{TP}{TP+FP}
\qquad
Recall=\frac{TP}{TP+FN}
\]

Only compute these on **labeled test corpora with verified coverage**. When missed vulnerabilities are unknown, you cannot invent recall from `alerts=0`. For DAST, explicitly state the **environment, auth state, input types, and scanner policy** used.

## 29. Configuring Tightly Scoped Alert Filters

ZAP provides **Alert Filters** to adjust Risk or mark matching alerts as False Positive. Documentation covers Context filters and Global filters; the Automation Framework supports the `alertFilter` job with criteria such as:

- `ruleId`, `context`.
- `url` or `urlRegex`.
- `parameter`, `attack`, `evidence`.
- `methods`.
- `newRisk`, which accepts `False Positive` per the add-on schema.

### 29.1. Dangerous anti-pattern

```yaml
# ANTI-PATTERN — DO NOT USE:
jobs:
  - type: alertFilter
    alertFilters:
      - ruleId: "<all-header-rules>"    # Not a valid ruleId
        newRisk: False Positive
        # Missing URL/context/parameter scope.
```

Never bulk-suppress an entire host simply because one rule triggered an FP on a single cookie or endpoint.

### 29.2. Narrowly scoped example, still requiring review

```yaml
# Illustrative fragment; replace with a real rule ID.
# Untested/unapproved here: verify IDs and semantics per add-on version.
jobs:
  - type: alertFilter
    alertFilters:
      - ruleId: "<specific-rule-id>"
        newRisk: "False Positive"
        context: "orders-staging"
        url: "https://staging.example.test/preferences"
        parameter: "ui-theme"
        methods: ["GET"]
```

Not every rule populates `parameter` with the cookie name, and actual `url` values can vary. **Test the filter against a real alert** and inspect `History Ref`; if it does not match cleanly, do not force FP generation broadly. Triage decisions require audit trails and owners; reviewed filter configs must be protected from edits by untrusted PRs.

### 29.3. Job order matters

Alert filters typically apply to **alerts raised after the filter is configured**. Therefore, in the Automation Framework, place `alertFilter` **before** passive/active scan jobs if the goal is to affect newly raised alerts. Placing it afterward and expecting existing alerts to vanish is an operational error.

## 30. Decision-Tree Runbook for FP/TP Triage

```mermaid
flowchart TD
    A["ZAP alert raised"] --> B{"Request in scope & right build?"}
    B -- "No" --> X["Fix scope/retest; do not classify vulnerability"]
    B -- "Yes" --> C{"Request actually reached intended handler?"}
    C -- "No" --> Y["Fix auth/WAF/network/coverage"]
    C -- "Yes" --> D["Read Risk, Confidence, Evidence, Rule docs"]
    D --> E{"Can verify in safe staging fixture?"}
    E -- "No" --> F["NEEDS_MORE_EVIDENCE"]
    E -- "Yes" --> G{"Security property violated?"}
    G -- "Yes" --> H["TRUE_POSITIVE -> fix/retest"]
    G -- "No" --> I["FALSE_POSITIVE -> narrow filter + audit"]
    H --> J["Regression test and CI gate"]
    I --> J
```

### 30.1. Never reclassify a TP as FP just to pass a gate

A verified authorization bypass remains an issue even if a WAF temporarily mitigates exploitation. If releasing before a fix is unavoidable, use a **time-bound risk acceptance** with formal approval and mitigations under dedicated policy rather than hiding real findings with ZAP filters.

## 31. Automation Framework: Designing a Sequence That Avoids Empty Reports

ZAP Automation Framework reads a YAML plan and runs jobs **top to bottom**. A sensible sequence looks like:

```text
1. Load scoped context + users + auth session/verification
2. Validate environment and safe test data
3. Import OpenAPI / crawl approved routes
4. Perform authenticated requestor smoke tests
5. Wait for passive scan queue
6. (Optional) approved active scan only on safe subset
7. Wait for any remaining passive work
8. Assert coverage / auth stats / job tests
9. Generate redacted report
10. exitStatus + trusted external quality gate
```

**Important:** ZAP jobs/CLI can emit warnings or errors per config, yet **exit code 0 does not prove operation-role-state coverage**. Independent tests and an inventory evaluator are required.

### 31.1. Running a plan

```bash
# Example when ZAP is installed and the lab environment is authorized.
# Do not run against production or hosts outside the allowlist.
./zap.sh -cmd -autorun ./zap-plan.yaml
```

Adjust the launcher per image/OS; `-cmd` runs without a GUI and `-autorun` executes the plan. Pin core/add-on versions; avoid pulling `latest` arbitrarily for CI blocking gates.

## 32. Automation Framework Example for Controlled Passive Scanning

The minimal example below **uses only safe requests to illustrate structure**, without login accounts or active scans. `staging.example.test` is an illustrative hostname; replace it with an authorized environment and matching add-ons to execute.

```yaml
env:
  contexts:
    - name: "orders-staging"
      urls:
        - "https://staging.example.test"
      includePaths:
        - "https://staging\\.example\\.test/api/v1/.*"
      excludePaths:
        - "https://staging\\.example\\.test/api/v1/payments/charge.*"
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true

  - type: requestor
    requests:
      - name: "Public health baseline"
        url: "https://staging.example.test/api/v1/health"
        method: "GET"
        responseCode: 200
    tests:
      - name: "Health API JSON not login HTML"
        type: url
        url: "https://staging.example.test/api/v1/health"
        responseBodyRegex: '"status"'
        onFail: error

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: exitStatus
    parameters:
      errorLevel: High
      warnLevel: Medium
```

### 32.1. What this example accomplishes

- Defines a narrow Context for host and paths.
- Sends a single defined GET health request.
- Feeds the response into the passive scanner queue.
- Waits for passive scanning to finish within a time budget.
- Runs a URL test distinguishing JSON responses from login HTML fallbacks.
- Sets exit status according to alert severity thresholds in the plan.

### 32.2. What this example does **not** do

- Does not configure authenticated users A/B.
- Does not test protected operations, BOLA, GraphQL, or SPAs.
- Does not ensure all JSON endpoints entered history.
- Does not verify responses came from the intended backend service.
- Does not bound side effects if additional jobs are added later.
- Does not replace a regression corpus, coverage ledger, or release policy.
- Does not replace validating YAML/add-on compatibility via `-autocheck` or appropriate ZAP checks.

**Avoid treating alert-threshold exit status as the sole condition for "DAST done."** Scanner errors, missing coverage, and auth failures must be evaluated separately.

## 33. OpenAPI Import in Plans: Controlling Target URLs

Illustrative fragment:

```yaml
jobs:
  - type: openapi
    parameters:
      apiFile: "./contracts/orders-openapi.yaml"
      targetUrl: "https://staging.example.test"
      context: "orders-staging"
      maxMessages: 50
```

Filename, host, and `maxMessages` are illustrative; **when supplying a spec file**, pin it to the exact build and point `targetUrl` strictly at an authorized environment. Per docs, `maxMessages` is a **soft limit** because redirects can increase total messages; do not treat it as a hard safety fuse. Importing also does not guarantee every method ran with the right user and data.

### 33.1. Post-import verification checks

- `servers` target was properly overridden.
- Versioned base paths like `/api/v1` were not duplicated.
- Path parameters received real fixture IDs.
- Request bodies are valid without causing out-of-scope side effects.
- User context/credentials are attached when authentication is required.
- Unexpected redirects do not leak tokens to external hosts.
- HTTP History shows the expected methods and response types.

## 34. Requestor Job and URL Tests: Stepping Stones for Health Checks

ZAP Automation Framework supports `requestor` to send defined HTTP requests with expected `responseCode`s. Additionally, **Job Tests** can assert regex patterns on URLs/requests/responses or evaluate statistics.

### 34.1. Do not make expectations too weak

```yaml
# Illustrative fragment on a non-sensitive API with existing test accounts.
- type: requestor
  parameters:
    user: "user-A"
  requests:
    - name: "A reads own fixture"
      url: "https://staging.example.test/api/v1/orders/A-101"
      method: "GET"
      responseCode: 200
  tests:
    - name: "Expected owner present"
      type: url
      url: "https://staging.example.test/api/v1/orders/A-101"
      responseBodyRegex: '"owner":"user-A"'
      onFail: error
```

This is a **fragment**, not a standalone plan. `user-A` must be defined in the Context with verified auth; real JSON formatting/whitespace may vary, requiring regex adjustments. Even if the test matches, confirm the intended upstream/backend returned the fixture.

### 34.2. Negative authorization cases

Requestor tests assist with basic status/response assertions, yet **do not replace integration test assertions performing owner readback and backend identity checks**. On B→A, observing 403 proves nothing if user B was already logged out. Combine positive B→B, negative B→A, token/tenant verification, and correlated logs.

## 35. Job Tests and `exitStatus`: Understanding the Gates

Per Automation Framework documentation:

- **URL presence tests:** check URLs and request/response regexes.
- **Stats tests:** assert ZAP internal statistics.
- **Alert tests:** assert presence or absence of specific alerts.
- **Monitor tests:** abort or govern jobs based on statistics.

The `exitStatus` job configures `warnLevel`/`errorLevel` and exit codes. With `-cmd -autorun`, docs describe defaults of error → 1, warning → 2, and OK → 0 under matching configuration.

### 35.1. Distinguishing scan status from coverage status

| Signal | Valid Conclusion |
|---|---|
| `exitStatus=0` | Plan raised no errors/warnings per configured thresholds. |
| `alerts High=0` | No High alerts among the traffic and rules actually processed. |
| `passiveScan-wait` finished | Current queue drained (if the job completed). |
| `stats loggedin > 0` | Some messages were classified as authenticated. |
| `/me` returned A just before testing | Session A was likely valid at probe time. |
| Coverage ledger passed + auth smoke + assertions | Evidence exists that mandatory cases were tested. |

**No single row proves full coverage.** Combine signals rather than substituting one for another.

## 36. CI/CD: Health Gates Must Precede Finding Gates

Recommended flow:

```mermaid
flowchart TD
    A["Approved build and staging target"] --> B["Context/scope allowlist validation"]
    B --> C["Authentication smoke for A/B"]
    C --> D{"Correct principal + response type?"}
    D -- "No" --> X["BLOCK_AUTH_NOT_READY"]
    D -- "Yes" --> E["ZAP safe jobs / passive active as approved"]
    E --> F{"Scanner and jobs completed?"}
    F -- "No" --> Y["BLOCK_SCAN_ERROR"]
    F -- "Yes" --> G["Evaluate expected operation-role coverage"]
    G --> H{"Coverage obligations met?"}
    H -- "No" --> Z["BLOCK_REQUIRED_COVERAGE_MISSING"]
    H -- "Yes" --> I["Triage alerts + risk policy"]
    I --> J{"Unwaived verified blockers?"}
    J -- "Yes" --> K["BLOCK_VERIFIED_FINDINGS"]
    J -- "No" --> L["PASS_WITHIN_VERIFIED_SCOPE"]
```

### 36.1. Why you must not set `continue-on-error: true` on the DAST gate

Ignoring exit status allows pipelines to stay green when ZAP never ran, auth smoke failed, or the passive queue never drained. If you need artifacts even when scanning fails, split **collect artifacts** from the **trusted evaluator**; preserve raw exit status, scan health, and coverage without converting failures into zero findings.

## 37. Machine-Readable Result Record Template

```yaml
# Illustrative INTERNAL report schema; not native ZAP output.
dast_run:
  run_id: "DAST-ZAP-010"
  build_digest: "<approved-staging-build>"
  target: "https://staging.example.test"
  scope_review: "PASS"
  zap:
    core_version: "<captured-from-run>"
    addons_digest: "<approved-inventory-id>"
    automation_status: "COMPLETED"
    passive_queue: "DRAINED"
  authentication:
    user_A: "VERIFIED_AT_TEST_TIME"
    user_B: "VERIFIED_AT_TEST_TIME"
    expired_session_cases: 0
  coverage:
    expected_cases: 50
    verified_cases: 41
    missing_cases: 9
    state: "REQUIRED_COVERAGE_MISSING"
  findings:
    verified_blocking: 0
    triage_pending: 2
    false_positive_reviewed: 1
  decision: "BLOCK_REQUIRED_COVERAGE_MISSING"
  owner: "team-appsec"
  evidence_link: "<restricted-artifact>"
```

Even with `verified_blocking: 0`, the decision must **BLOCK** because 9 mandatory cases lack evidence. These figures are exercise values, not real run outputs.

## 38. Securing Artifacts and Logs While Debugging ZAP

HTTP History, ZAP sessions, HAR files, authenticated requests, and HTML reports can contain:

- Access/refresh tokens, cookies, CSRF tokens.
- Personal data, emails, addresses, or near-production test data.
- Authorization headers and internal endpoints.
- Request bodies, uploaded file contents, and object IDs.
- WAF/server trace IDs and infrastructure metadata.
- Session management scripts, credential placeholders, or secret references.

### 38.1. Retention rules

1. Prefer synthetic data and dedicated test accounts.
2. Redact headers/cookies/passwords before attaching reports.
3. Enforce role-based artifact ACLs and short retention TTLs.
4. Never commit raw ZAP sessions or HAR files to Git.
5. Never paste payloads containing tokens into public issue trackers.
6. Never enable verbose CI debug logging in production-like setups where secrets could leak.
7. Separate user A/B credentials and reset/revoke them post-test.
8. Share links and case IDs instead of copying responses holding sensitive data.

**Fixing scanner auth by cranking up log verbosity can turn an operational bug into a credential leak.**

## 39. Diagnosing Proxy, Gateway, and WAF Failures

A request failing to reach the application may stem from:

| Symptom | Possibility | Evidence to Inspect |
|---|---|---|
| TLS handshake fails | CA/cert/proxy mismatch. | Cert chain/SNI/proxy config; do not disable TLS. |
| Request absent from backend logs | Gateway/WAF/route mismatch. | Edge traces and `X-Request-ID`. |
| Immediate `403` at edge | WAF/role/gateway policy. | WAF rule ID, principal, upstream flag. |
| Spike in `429` | Throttle/rate limiting. | Gateway counters, `Retry-After`. |
| `200` HTML SPA on API call | Catch-all route or redirect. | Content-Type, response body, gateway route. |
| Unknown host in redirect | IdP/SSO/untrusted redirect. | Location chain and authorization scope. |
| ZAP sees only localhost | Browser proxy unconfigured. | Proxy settings, PAC/`no_proxy`, History requests. |
| WebSockets missing | Add-on/protocol/client discovery gap. | Actual WS handshakes/messages, supported scanners. |

### 39.1. Never treat WAF 403 as "SQLi proved impossible"

A WAF can provide valuable **compensating control**, yet it only proves that specific probe was blocked at the edge. It does not prove the backend sink was fixed or that alternate paths cannot bypass the WAF. Pair SAST (CodeQL/Semgrep) with sandbox runtime tests under risk policy.

## 40. Case Study 1 — 70% of Requests Return 401 After 15 Minutes

### 40.1. Context

ZAP Automation Framework runs with user A across 40 OpenAPI operations. Token A lives 15 minutes; the scan takes 35 minutes. After minute 15, `401` accounts for 70% of traffic. The report shows zero High alerts.

### 40.2. Proper investigation

1. Align login/expiry timestamps against the ZAP timeline.
2. Probe `/me` before and mid-scan to verify user A.
3. Check whether the Verification Strategy defines a logged-out indicator or poll URL.
4. Check whether Session Management updates and sends the new token after re-login.
5. Inspect refresh token rotation and IdP audit logs.
6. Rerun in the sandbox with a valid session, or split the scan into shorter windows.
7. Compare expected operations verified before vs. after expiry.
8. Keep valid pre-expiry findings while marking remaining coverage as **missing**.
9. Update the CI gate so it never passes when auth probes fail.

### 40.3. Conclusion

This is not "DAST passed with 0 High"; report **AUTH_NOT_READY + REQUIRED_COVERAGE_MISSING** for everything post-expiry. If IdP limits block automatic refresh, plan an owner-assigned compensating test rather than suppressing errors.

## 41. Case Study 2 — SPA Returns 200 Yet Only the Login Page Appears

A browser crawler visits `/orders`, receiving `200 text/html` with the SPA shell; the JS request to `/api/v1/orders` receives `302` to `/login`. Seeing two paths in ZAP's Sites Tree, the team assumes Orders was explored.

**Diagnosis:**

- Inspect individual API requests in HTTP History, not just page loads.
- Follow the redirect chain and cookie/session state.
- Probe `/api/v1/me` to verify user A.
- Check client-side navigation, Browser-based Auth, and CSRF handling.
- Use Client Spider with a valid test account where version-appropriate and authorized.
- If the browser bypasses the ZAP proxy, fix network/CA trust and verify captured traffic.
- Count an API endpoint toward coverage only when it returns the expected JSON or policy denial.

Never turn `302` into PASS simply because "the login page loaded."

## 42. Case Study 3 — UI Cookie FP Reported Alongside a Real Session Issue

The report lists:

```text
Alert 1: ui-theme cookie without HttpOnly
Alert 2: session cookie missing Secure flag on a legacy HTTP path
```

The reviewer proves `ui-theme` is non-sensitive and read by JS, while `session` is a real login token exposed to plaintext HTTP transmission.

**Right decision:**

- Alert 1 may become a narrowly scoped FP/policy exception after review.
- Alert 2 is a finding requiring remediation per risk/context, never inheriting Alert 1's FP status.
- Never apply a Global Alert Filter disabling all cookie flag rules.
- Inspect `Set-Cookie` at the public origin and reverse proxy, not just the app server.
- After remediation, retest HTTP→HTTPS redirects, secure cookies, and session flows in staging.
- Keep coverage and scan health independent.

## 43. Case Study 4 — OpenAPI Has 60 Routes, ZAP Only Reaches 25

Suppose OpenAPI declares 60 method×path pairs; post-import, the ZAP Sites Tree lists 58 templates, yet History shows only 25 valid API responses. 18 returned 404 due to non-existent path IDs, and 15 failed because flows lacked authentication.

### 43.1. Questions to answer

1. Does the spec match the deployed build?
2. Does `targetUrl` point to the right staging host?
3. Are path IDs backed by real fixtures?
4. Are the 404s expected negative tests or bad inputs?
5. Do stateful operations require creating parent resources first?
6. Which probes are approved for active scanning vs. alternative tests?
7. Did auth context reset between roles?
8. Did missing routes fall outside Context regexes?

### 43.2. Conclusion

Never claim 58/60 tested. Report **25 valid observed operations** plus the gap list of 35 cases with reasons, owners, and remediation plans. After fixing fixtures and auth, re-run the targeted subset under control.

## 44. Exercise A — Symptom Classification

| ID | Observation | Classify It |
|---|---|---|
| A01 | User A reads A-101; valid principal B attempting A-101 gets 403. | Positive/negative control matching policy. |
| A02 | User A reads A-101, yet `/me` in the same session returns 401. | Lost session / auth health failure. |
| A03 | API returns `200` with login fallback HTML. | Business route unverified. |
| A04 | `ui-theme` cookie lacks HttpOnly; stores only UI preference. | Candidate FP pending review. |
| A05 | Admin route omitted from OpenAPI/spec. | Inventory/discovery gap. |
| A06 | ZAP flags High on a route blocked by WAF before the backend. | Requires impact/risk verification; not automatic FP. |
| A07 | Passive scan queue unfinished when report was exported. | Incomplete scan. |
| A08 | ZAP body mutation triggers synthetic sandbox billing and cleanup fails. | Side-effect/safety incident. |
| A09 | Real session-flag alert labeled FP by developer due to deadline. | Not FP; needs remediation or formal risk acceptance. |
| A10 | One rule filtered across entire domain due to FP on one parameter. | Overbroad suppression; narrow scope. |

### 44.1. Suggested answers

A01 provides denial coverage evidence if policy/fixtures are valid. A02/A03 are auth health/coverage gaps. A04 needs evidence before marking FP. A05 is missing discovery. A06 requires backend/WAF/SAST correlation. A07 is an incomplete passive queue. A08 requires planned stop/cleanup and incident review. A09 is a genuine risk finding. A10 is a filter governance failure.

## 45. Exercise B — Writing a Lost-Session Runbook

### Prompt

A scan has 50 mandatory operation-role cases. Only 20 returned correct authenticated JSON; 15 returned unexpected `401`, 10 returned `302 /login`, and 5 were never sent. Test users A/B have separate refresh tokens.

**Tasks:**

1. Compute the verified case rate.
2. Assign the overall status.
3. List five checks distinguishing token, Context, proxy, CSRF, and WAF failures.
4. Design a pre/mid/post-scan auth probe timeline.
5. Describe how to verify the effective principal for A/B.
6. Design a refresh-token rotation test without leaking refresh tokens in logs.
7. Define readiness criteria for re-running the missing 30 cases.
8. Select a strategy to verify automatic reauthentication.
9. If only GET is permitted, how should PATCH/DELETE coverage be handled?
10. State the appropriate release decision.

### Solution hints

\[
Coverage=20/50=40\%
\]

Status is **AUTH_NOT_READY + REQUIRED_COVERAGE_MISSING**; there is no basis to PASS. Unsent requests need discovery/fixture additions. For 401/302 responses, fix verification/refresh/network and re-run with evidenced principals. PATCH/DELETE lacking scan approval require a **safe alternative test workflow or formal coverage waiver**, never counted as tested.

## 46. Exercise C — Evaluating a Suspected FP Alert

Hypothetical ZAP finding:

```text
Rule: Cookie Without HttpOnly Flag
URL: https://staging.example.test/preferences
Cookie: ui-theme=light
Risk: Low
Confidence: Medium
Evidence: Set-Cookie header
Owner comment: "False positive, ignore all cookie rules"
```

**Requirements:**

1. Verify the cookie's purpose via code/traffic without reading real user data.
2. Check whether the session cookie appears in the same response.
3. Distinguish Risk from Confidence.
4. Inspect request/response and confirm Content-Type and origin.
5. Draft an FP decision with evidence and approver.
6. Design a narrow filter scoped by rule, context, URL, and parameter.
7. Specify conditions requiring re-review.
8. Explain why "ignore all cookie rules" is unacceptable.
9. Verify that a new alert on the `session` cookie still triggers with the filter active.
10. Wire into the CI gate without erasing findings.

**Key Answer:** If strictly a UI cookie permitted by policy, a targeted FP can be confirmed; the filter must preserve all alerts on session cookies. If the cookie carries auth tokens or PII, it is not FP. Triaging must never erase health/coverage evidence.

## 47. Exercise D — Designing a CI Gate Immune to "False Green"

A team proposes:

```yaml
# ANTI-PATTERN: pipeline turns green even if scanner/auth fails.
zap:
  allow_failure: true
  script:
    - zap.sh -cmd -autorun zap-plan.yaml
```

**Tasks:**

1. Separate ZAP exit code from coverage.
2. Propose CI jobs: `prepare-fixtures`, `auth-smoke`, `zap-scan`, `coverage-evaluator`, `triage-gate`.
3. Define success criteria for each job.
4. Prevent jobs from being skipped due to incomplete MR/branch triggers.
5. Store redacted artifacts and verify tool/add-on versions.
6. Block release when user B is logged out.
7. Block when 10 mandatory operation-role cases are missing.
8. If 1 audited FP and 1 real High finding exist, what is the decision?
9. How do you allow lightweight PR scans and full nightly staging scans without making false coverage claims?
10. Require regression tests enforcing negative controls.

### Suggested approach

A sound design follows:

```text
approved build + fixtures
    -> auth smoke for A and B
    -> ZAP safe passive/approved active scans
    -> read scan health + passive queue + traffic
    -> compare operation-role inventory
    -> verify findings and exceptions
    -> protected release gate
```

If **auth smoke fails** or **required coverage is missing**, the outcome is **BLOCK/REVIEW_REQUIRED**, even when `High alerts=0`. A verified High finding without a valid approved exception blocks release per policy.

## 48. ZAP Acceptance Checklist Before Trusting Results

| Group | Verification Question |
|---|---|
| **Authorization** | Is written scan approval on file for the exact target/staging environment? |
| **Host/Context** | Have include/exclude regexes been allow/deny tested against full URLs? |
| **Build version** | Which app image/commit and API spec versions were tested? |
| **Discovery** | Did OpenAPI/Spider/Client Spider cover the required routes? |
| **Operation coverage** | Was the method×route×role×state inventory reconciled? |
| **Fixtures** | Are A/B IDs/resources valid and safely reset/cleaned up? |
| **Positive auth** | Did A→A and B→B work as the exact principals at test time? |
| **Negative authz** | Did B→A deny per policy rather than because B was logged out? |
| **Auth Method** | Are login/IdP/header/session flows accurate? |
| **Verification** | Were logged-in/out indicators and poll URLs positive/negative tested? |
| **Refresh/re-login** | Were token expiry, rotation, and reauthentication verified? |
| **Status/Content type** | Are `200` login HTML fallbacks distinguished from `200` API JSON? |
| **Gateway/WAF** | Did requests reach the backend rather than stopping at the edge? |
| **Session isolation** | Do A and B keep separate cookie/header states? |
| **Rate/scope safety** | Do active scans enforce limits, kill switches, and denylists? |
| **Scanner core/add-ons** | Are versions, enabled rules, policies, and job support pinned? |
| **Passive wait** | Did the passive queue drain completely before report generation? |
| **Active scan** | Did it run only on authorized scope with zero out-of-scope side effects? |
| **Alerts** | Were Risk, Confidence, Evidence, and HistoryRef reviewed? |
| **False positives** | Do they have reproduction, reviewers, and narrowly scoped filters? |
| **Risk acceptance** | Are real findings never disguised as FP to bypass gates? |
| **Coverage gaps** | Do missing cases carry owners, reasons, and retest/waiver tracking? |
| **Report integrity** | Do ZAP run ID, app build, user aliases, timestamps, and evidence align? |
| **Secrets** | Are HTTP histories/credentials redacted with proper ACLs/retention? |
| **CI failure** | Are scanner errors, auth failures, and gaps blocked from turning into PASS? |
| **Regression** | Do positive/negative controls and post-fix reruns pass? |
| **SAST complement** | Are Semgrep/CodeQL findings correlated without replacing DAST coverage? |

## 49. Official ZAP Sources to Verify by Version

The official technical references below should be consulted to verify ZAP/add-on behavior in real projects:

| Source | What to Verify |
|---|---|
| [ZAP Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) | Include/exclude regexes, full URL matching. |
| [ZAP Scope](https://www.zaproxy.org/docs/desktop/start/features/scope/) | Scope definition and protected mode. |
| [ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) | Context, authentication methods, verification, users. |
| [Authentication Verification Strategies](https://www.zaproxy.org/docs/desktop/start/features/authstrategies/) | Checking requests/responses and polling URLs. |
| [Session Handling](https://www.zaproxy.org/docs/authentication/session-handling/) | Cookie/header/browser sessions. |
| [ZAP OAuth2 Authentication](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/oauth2-auth/) | Tokens/sessions/refresh and verification limits. |
| [ZAP Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) | loggedin/loggedout/unknown counters. |
| [ZAP Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/) | Risk, Confidence, Evidence, Attack. |
| [ZAP False Positive FAQ](https://www.zaproxy.org/faq/how-do-i-handle-a-false-positive/) | Triaging and reporting FPs. |
| [ZAP Alert Filters](https://www.zaproxy.org/docs/desktop/addons/alert-filters/automation/) | Context-specific `alertFilter` schema. |
| [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Job ordering, configs, CLI. |
| [OpenAPI Automation](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) | `openapi` job, `targetUrl`, `maxMessages`. |
| [ZAP Requestor Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-requestor/) | HTTP smoke requests and expected statuses. |
| [ZAP URL Tests](https://www.zaproxy.org/docs/desktop/addons/automation-framework/test-url/) | Request/response pattern assertions. |
| [PassiveScan Wait](https://www.zaproxy.org/docs/desktop/addons/passive-scanner/job-pscanwait/) | Draining the passive scan queue. |
| [Automation exitStatus](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/) | Alert thresholds and exit codes. |
| [Client Spider](https://www.zaproxy.org/docs/desktop/addons/client-side-integration/automation/) | Modern client-side app discovery. |
| [AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) | Legacy browser crawling and limitations. |

**Note:** ZAP core and add-ons update independently. Syntax, job names, methods, and scanner capabilities must be confirmed against your **installed versions**; this lesson does not claim to have executed the YAML fragments or verified them against a live target.

## 50. Summary

**Diagnosing ZAP never starts with the alert count; it starts by asking where the scanner actually went, under which identity, and with what evidence.** A run showing 0 High alerts while most requests return `401` due to an expired token or `200 HTML` login fallbacks **has not tested protected application logic**. Even importing OpenAPI, running spiders, or filling a Sites Tree with URLs does not prove that method×role×tenant×state combinations were actually executed and validated.

Three core principles apply: **(1)** evaluate **coverage**, **authentication/session health**, and **finding validity** independently; **(2)** pair Context/Auth/Session/Verification/Users with positive and negative controls to distinguish logout from legitimate authorization denials; **(3)** inspect Risk, Confidence, Evidence, and raw requests/responses before marking a false positive, then filter only approved specific instances.

Within the **DEVSECOPS_SAST_DAST** module, combine **ZAP DAST** for HTTP/runtime checks with **Semgrep and CodeQL** for source/dataflow analysis. In CI/CD, **scan health and required coverage must pass before interpreting the findings gate**. Scanner errors, expired sessions, out-of-scope probes, undrained passive queues, or unverified alerts must be reported honestly with owners and remediation plans—never converted into "no vulnerabilities." Only then can a ZAP report support security decisions grounded in **evidence, explicit boundaries, and reproducibility**.
