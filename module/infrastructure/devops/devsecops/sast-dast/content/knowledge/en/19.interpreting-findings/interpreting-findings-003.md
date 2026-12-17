# Reading DAST Reports by Request, Response, and Authentication State

## 1. Introduction: HTTP 200 Yet the Scanner Never Logged In

A DevSecOps team runs OWASP ZAP against an order management application in staging. The report shows a Medium alert for `GET /api/orders/ORD-A-17`. In History, the tester sees status `200 OK`, so they assume the scanner reached the API and the result can be verified immediately. When opening the response details, the body starts with `<!doctype html>` and turns out to be a login page returned by the gateway. In another scan run, the same URL returns `403` from the WAF, yet the team interprets it as if the backend properly blocked unauthorized access.

Both interpretations omit an essential step: **reading the entire HTTP transaction in the proper authentication context and processing layer**. Status codes, alert names, or finding counts are not enough to prove whether a vulnerability was detected, blocked, or adequately tested.

This lesson belongs to the **Interpreting Findings** chapter in the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish **SAST** (source code analysis with Semgrep, CodeQL) from **DAST** (testing a running application with OWASP ZAP), choose appropriate techniques, verify results, handle false positives, and integrate checks into CI/CD. This lesson focuses on **reading and verifying a DAST alert from requests, responses, sessions, and related evidence**, rather than just reading a severity label.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **alert/finding**, **HTTP message**, **test case**, **scan run**, and **coverage**.
2. Read requests by method, URL, query/body, headers, cookies, principal, route, and tested input vector.
3. Read responses by status, redirect chain, Content-Type, body, security headers, cache, and response origin.
4. Reconstruct the **authentication state** of each transaction: anonymous, login redirect, authenticated, expired, insufficient privilege, or unknown.
5. Understand common ZAP fields such as alert name, risk, confidence, description, URL, parameter, attack, evidence, solution, and instances; avoid mistaking tool confidence for independent verification.
6. Classify **true positive**, **false positive**, **needs review**, **not covered**, and **scan error** using traceable evidence.
7. Correlate DAST with SAST, gateway/service logs, test fixtures, and regression tests in CI/CD without leaking tokens or personal data.

## 2. Five Objects to Distinguish When Opening a DAST Report

| Object | Meaning | Example |
|---|---|---|
| **Scan run** | A single run with specific config, tool, build, scope, time, and accounts. | `staging-scan-024`, ZAP with Customer A profile. |
| **HTTP message/transaction** | A paired request and response at an observation point. | `GET /api/orders/ORD-A-17 -> 200 JSON`. |
| **Alert/finding** | A scanner assertion about potentially problematic behavior/configuration. | “Cookie Without HttpOnly Flag”. |
| **Test case** | A test objective specifying **input, principal, condition, expected, and observed**. | Customer B reading A's order must be denied. |
| **Coverage record** | Tracks whether an operation/role/input/rule was actually tested. | `GET /api/orders/{id}` tested A→A, not yet B→A. |

One alert may contain **multiple instances** (multiple requests/URLs for the same issue class). One HTTP transaction may appear in multiple different alerts. One test case may require **multiple transactions**: log in, receive cookie, call API, read back data state. A completed scan run does not mean every test case succeeded.

### 2.1. Evidence Map

```mermaid
flowchart TD
    S["Scan run: build + scope + auth profile"] --> M["HTTP messages / redirect chain"]
    S --> A["Alerts + scanner evidence"]
    S --> C["Coverage: method, route, role, state"]
    M --> T["Test case: expected vs observed"]
    A --> T
    C --> T
    L["Gateway, WAF, service logs"] --> T
    R["SAST/code and policy"] --> T
    T --> D{"Sufficient evidence?"}
    D -- "Matches policy" --> P["Expected behavior / no issue in tested case"]
    D -- "Violates policy" --> V["Verified security issue"]
    D -- "Insufficient" --> U["Needs review / not covered / scan error"]
```

Do not call a request “security-tested” merely because it appears in History. **What must be proven** is that the request reached the intended target, with the right identity/preconditions, and included an assertion for the risk under test.

## 3. Important Fields of a ZAP Alert

OWASP ZAP has multiple ways to display/export alerts (UI, HTML, JSON, SARIF via tool flows or add-ons depending on version). Exact field names and structures vary by version/report; the model below is an **interpretation framework**, not a claim that every export shares the exact same schema.

| Common Field | Question When Reading | Common Mistake |
|---|---|---|
| **Alert / Name** | What issue type does the scanner believe this is? | Treating the alert name as the final verdict. |
| **Risk / Severity** | What risk level did the tool assign by rule and signal? | Treating High as verified business impact. |
| **Confidence** | How confident is the tool in the signal? | Treating High Confidence as infallible proof or probability of correctness. |
| **Description** | How are the risk type and detection condition described? | Copying generic text without checking the application. |
| **URL / URI** | Which host, route, and query are involved? | Failing to check environment, redirects, or base path. |
| **HTTP Method** | GET, POST, PATCH, DELETE, or another method? | Lumping read and write requests into one conclusion. |
| **Parameter** | Which header, query, body, cookie, or field is flagged? | Assuming parameter name means input reached a sink. |
| **Attack / Input** | What data did the scanner send or mutate? | Treating the probe string as proof of a bug by itself. |
| **Evidence** | Which string or observation did the scanner cite as proof? | Treating string reflection as proof of XSS execution. |
| **Other Information** | Extra rule context, response detail, or review notes? | Ignoring detector conditions and limitations. |
| **Solution** | Generic remediation guidance? | Applying immediately without identifying root cause and originating layer. |
| **CWE/WASC/References** | Classification and reference sources? | Treating taxonomy mapping as proof of root cause. |
| **Instances / Messages** | Which specific requests/responses triggered it? | Not opening the original HTTP messages and redirect chain. |

**Severity** measures the risk assigned by the tool per rule; **confidence** indicates signal certainty according to the detector. Neither **replaces** independent evaluation of **exploitability, impact, authentication conditions, asset value, and runtime evidence** verified by a reviewer.

### 3.1. “Evidence” Is a Clue, Not Always Proof

- If an alert reports missing `HttpOnly`, evidence may be a `Set-Cookie` header with inappropriate attributes. Check which cookie it is, whether it is a sensitive session cookie, and whether the response came from the right environment.
- If an alert reports parameter reflection that might cause XSS, evidence may just be the input string reappearing in HTML. Check **HTML/JS context, encoding, policy, and execution capability** under authorized tests.
- If an alert reports SQL injection based on error/timing responses, distinguish genuine backend SQL errors from gateway error pages, caching, or random latency.
- If an alert reports sensitive information in HTML, verify whether **the value is genuinely sensitive and whether the recipient is authorized to see it**.

An alert may be a **valid configuration issue** yet not a critical vulnerability in the scanned context; or it may be a **good lead** pointing to a flaw the tool could not fully evaluate.

## 4. Reading an HTTP Request in Order

Illustrative request with credentials redacted:

```http
GET /api/v1/orders/ORD-A-17?include=items HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token-A>
Accept: application/json
X-Request-ID: lab-req-017
User-Agent: TestClient/1.0
```

Questions to answer:

1. **Scheme and hostname:** was the request sent to `https://staging.example.test` or another host? Did the URL redirect to an IdP or out-of-scope upstream?
2. **Method:** is `GET` the operation defined in the API contract? If `PATCH/DELETE`, are fixtures/side-effect policies in place?
3. **Path and template:** does `/orders/ORD-A-17` map to `/orders/{orderId}` or hit SPA fallback/gateway rewrite?
4. **Query:** does `include=items` affect which fields/relations are returned?
5. **Headers:** are `Accept`, `Content-Type`, `Origin`, `Host`, auth headers, and custom tenant headers present and accepted by design?
6. **Body:** for JSON/form/multipart, does the body match the schema and target the intended field?
7. **Identity:** does the token/cookie belong to **User A or B**, and was it valid at call time? Does it have sufficient scopes, memberships, and object permissions?
8. **Sender:** was the request generated by a browser, ZAP spider, active scanner, or test harness? Was it within scope?
9. **Correlation:** is there a request ID/trace ID to tie it to gateway and service logs?

### 4.1. Reading URL Components

| Component | What to Record | Interpretation Risk |
|---|---|---|
| Scheme `https` | TLS transport over the proper channel and proxy. | HTTPS does not prove the application checked authorization. |
| Host `staging.example.test` | Authorized target host. | IdP or CDN domains are not automatically in active scan scope. |
| Path `/api/v1/orders/ORD-A-17` | Operation key, object fixture, API version. | Without knowing the ID's owner, BOLA cannot be concluded. |
| Query `include=items` | Input vector and affected fields. | Test string may be stripped by gateway or ignored by backend. |
| Fragment `#...` | Browser-side URL part, not sent in standard HTTP request target. | Do not mistake a fragment for data the scanner sent to the server. |
| Port `443` | Network/gateway and routing policy. | Container host port differs from public entry point. |

### 4.2. Do Not Lump Authenticated and Unauthenticated Requests Together

Two requests to the same path with different credentials are not equivalent:

```text
R1: GET /api/v1/orders/ORD-A-17
    Anonymous → may return 302 login or 401

R2: GET /api/v1/orders/ORD-A-17
    Customer A → may return 200 with order A

R3: GET /api/v1/orders/ORD-A-17
    Customer B → expected not to disclose order A
```

Recording only method/path/status while dropping principal state can cause coverage metrics to equate R1 with R2/R3. A sound DAST report attaches **auth state + test role + object fixture** to the evaluation.

## 5. Reading HTTP Responses Beyond Status Codes

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: lab-req-017

{
  "id": "ORD-A-17",
  "owner": "customer-A-test",
  "status": "PAID",
  "total": 150000
}
```

To interpret properly, examine **status + headers + body + response origin + expected policy**.

### 5.1. Common Status Codes and Their Limits

| Status | May Indicate | Must Verify Before Concluding |
|---|---|---|
| `200 OK` | Successful content returned. | Real API JSON or HTML login/SPA fallback? Correct owner/schema? |
| `201 Created` | Resource created successfully. | Created on right fixture or out-of-scope side effect? Location/ID authorized? |
| `202 Accepted` | Async task accepted. | Did worker execute? Needs job/status/side-effect readback. |
| `204 No Content` | Completed with no response body. | Cannot infer body content; check post-mutation state. |
| `301/302/303/307/308` | Redirect. | To which URL, did method/body change, did it go to IdP/another host? |
| `400 Bad Request` | Input invalid per server/gateway. | Did request satisfy schema enough to reach security-relevant code? |
| `401 Unauthorized` | Missing/invalid/expired credential or unauthenticated per policy. | Which header/flow failed? Did request reach backend? |
| `403 Forbidden` | Request denied by policy, WAF, gateway, or service. | Which layer returned it? Is it genuinely object authorization? |
| `404 Not Found` | Missing route/object or existence-hiding policy. | Does a positive control confirm the object exists? |
| `405 Method Not Allowed` | Method disallowed at receiving endpoint. | Was the specified HTTP method used? |
| `415 Unsupported Media Type` | Incompatible body/media type. | Did the scanner send the correct Content-Type and body? |
| `422 Unprocessable Content` | Syntactically valid data failing server rules (per contract). | Did the test reach the logic under evaluation? |
| `429 Too Many Requests` | Rate limit / bot policy. | Pause/throttle scan per guardrails; do not attempt to bypass. |
| `500–504` | Server/gateway/upstream error. | Were there side effects, and which service/log actually errored? |

Status codes **do not assign severity by themselves**. A `403` for an unauthorized request may be correct; a `200` returning another tenant's data may be a vulnerability even if the response matches the schema. A `500` might just be bad test data, though it still needs triage if it exposes a stack trace or causes disruption.

### 5.2. Content-Type Matters Greatly

Suppose an alert is on `GET /api/orders/{id}` but the response is:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html><title>Sign in</title><body>Please sign in</body></html>
```

This response is **HTML**, not the JSON contract of the Orders API. It may result from SPA fallback, failed IdP callback, or a gateway serving a login page with status 200. **Do not conclude the scanner tested order retrieval logic**, even though the URL looks like the API.

### 5.3. Reading Response Headers

| Header | What to Read | Limitations |
|---|---|---|
| `Location` | Which host/path it redirects to; any sensitive query params? | A successful redirect does not mean the user is authenticated. |
| `Set-Cookie` | Cookie name, `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, lifetime. | Must distinguish session cookies from UI or non-sensitive cookies. |
| `WWW-Authenticate` | Bearer/realm/error challenge where appropriate. | Missing header does not automatically prove auth bypass. |
| `Cache-Control` | `no-store`, `private`, max-age per data class. | Does not govern Cache Storage explicitly written by JS. |
| `Content-Security-Policy` | Script, frame, connect policies and related directives. | Header presence does not automatically eliminate XSS. |
| `Referrer-Policy` | How browser sends source URL to destinations. | Does not scrub URLs from server logs or browser history. |
| `Content-Type` | Media type, charset, JSON/HTML/file. | Actual content still requires parsing/verification. |
| `X-Request-ID`/trace headers | Correlates edge, gateway, service, and scanner records. | Does not prove response origin without checking logs. |

Do not treat all headers as a rigid checklist applied uniformly to every response. For example, missing CSP on a JSON API means something different from missing CSP on HTML containing scripts; understand the rule, response type, and deployment policy.

## 6. Authentication State Is Part of the Evidence

### 6.1. State Diagram

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> LoginRedirect: Redirect to login
    LoginRedirect --> Authenticated: Valid callback and session
    LoginRedirect --> AuthError: State/code/IdP error
    Authenticated --> Expired: Token/session expired
    Expired --> Authenticated: Valid refresh or re-login
    Authenticated --> LoggedOut: Logout
    LoggedOut --> Anonymous
    Authenticated --> Forbidden: Scope/role/object denied
    Forbidden --> Authenticated: Other request allowed
```

This diagram is a model **for recording test outcomes**, not a mandatory state machine for every framework. With bearer-token APIs, many requests do not involve browser redirects; with a BFF, the browser holds a session cookie while the BFF holds backend tokens.

### 6.2. Suggested Status Labels

| Label | Required Signal | Do Not Infer |
|---|---|---|
| **ANONYMOUS** | No valid credential; public request/flow. | Every 200 response means an unprotected endpoint. |
| **LOGIN_REDIRECT** | Actual redirect chain to login/IdP endpoint. | The redirect itself is a security bug. |
| **AUTHENTICATED** | Test session/token verified valid with expected principal/role. | Principal is authorized for every object. |
| **EXPIRED** | Proof of expiry and request denied/refreshed per flow. | Every 401 is caused by expiry. |
| **INSUFFICIENT_SCOPE** | Valid token lacking required permission per verified policy. | Every 403 is due to missing scope. |
| **OBJECT_DENIED** | Backend/policy denied unauthorized object in valid case. | WAF 403 automatically proves backend checked the object. |
| **LOGGED_OUT** | App session invalidated per policy. | Every access token is immediately revoked. |
| **UNKNOWN** | Insufficient token/session/trace/fixture data to determine. | “Unknown” equals “safe”. |

An alert should record the **auth state at the exact time of that request**, not just “scan configured authentication: yes.” A long scan can start with a valid session and end with an expired token or altered cookie.

### 6.3. Access Tokens, ID Tokens, Cookies, and Scopes

- **Access token:** used to access the resource server per audience/scope/policy. Do not assume every access token is a JWT.
- **ID token:** in OIDC, used by the client to verify identity in the flow; do not substitute for an access token simply because both may be JWTs.
- **Refresh token:** used to obtain new tokens per policy; do not send in normal resource API calls.
- **Session cookie:** browser-bound to app/BFF session, may be `HttpOnly`; browsers still send cookies according to cookie rules.
- **Scope/role:** may authorize a feature/function, but does not replace object-level authorization (BOLA).

When inspecting requests, **do not copy raw tokens** into tickets just to decode them. Use reliable test identity sources or minimized auth logs to record principal type, scope, and validity window.

## 7. Reading a Redirect Chain to Determine How Far the Scanner Got

Browser test example (synthetic/masked data):

```text
# Message 101
GET /app/orders                  -> 302 /login

# Message 102
GET /login                       -> 302 https://idp.staging.example.test/authorize?...

# Message 103
GET /auth/callback?code=<masked> -> 302 /app/orders

# Message 104
GET /app/orders                  -> 200 text/html

# Message 105
GET /api/v1/orders               -> 401 application/json
```

**Read each message individually**; do not attribute the `200` response in step 104 to the API call in step 105. The login callback may have set a web cookie, yet the API request still lacks a token if the app/BFF/runner did not pass the right credential.

### 7.1. Inspecting a Redirect Chain

1. What were the initial request URL and method?
2. Is each `3xx` `Location` relative or absolute, and on which host?
3. Did it redirect to an IdP, CDN, or out-of-scope production host?
4. Did the browser receive `Set-Cookie` upon successful callback?
5. Do subsequent requests carry the appropriate cookie or bearer token?
6. Do the browser and scanner share the **same cookie jar/profile/user context**?
7. After redirects, do the final `Content-Type` and route match the API?
8. Did elapsed time between callback and API request exceed session/token lifetime?

If the scanner follows redirects automatically and the export shows only the final response, trace back the **redirect chain** so error-step evidence is not lost. Do not active-scan IdP token/authorize endpoints outside authorized test scope.

### 7.2. Why 302 Is Not Automatically a Vulnerability

Redirecting to a login page when unauthenticated is normal behavior in many web apps. Improperly validated redirect URIs can be a separate issue, but require specific evidence. Missing a token on an API request may be a **scanner setup issue** rather than proof of an insecure backend.

## 8. Distinguishing 401, 403, and 404 in Authorization Tests

Consider `GET /api/v1/orders/ORD-A-17` with Users A and B:

| Condition | Sample Result | Maximum Interpretation |
|---|---|---|
| No token | `401` from resource server | API requires auth for this case; object permissions untested. |
| Valid token A, order A | `200` JSON | Positive control for A→A if data is valid. |
| Valid token B, order A | `403` from resource server | Denial signal for B→A; verify policy and no data leakage. |
| Valid token B, order A | `404` from resource server | May be an existence-hiding policy; needs positive control from A. |
| Valid token B, order A | `200` JSON with order A | Possible BOLA if policy forbids B→A; verify fixture and no valid sharing. |
| Token not meant for Orders API | `401` | Possible wrong audience/issuer; do not use as negative ownership test. |
| Valid token B, WAF returns `403` | `403` at edge | Does not prove backend object authorization ran. |

**Equivalent expectation does not equal equivalent evidence:** a `403` from a WAF differs from a `403` from the handler/policy. If the backend returns `404` to avoid revealing existence, seeing `404` on B's request is only half the test; you must prove the ID exists using A and confirm B's request reached the right layer.

### 8.1. Using Positive Controls

Always include at least:

- A reads object A using A's session.
- B reads object B using B's session.
- A or B attempts the other's object under approved policy.
- For mutations, the owner reads back the object to confirm **no unauthorized modification occurred**.

A scanner running with a single admin token cannot verify tenant/user authorization even if it hits every endpoint.

## 9. Response Origin: Backend, Gateway, WAF, CDN, or Cache?

Typical architecture:

```mermaid
flowchart LR
    C["Browser / ZAP"] --> W["CDN / WAF"]
    W --> G["API Gateway / Auth proxy"]
    G --> A["Application / Resource server"]
    A --> DB[("Test DB")]
    W -. "Edge log" .-> E["Edge evidence"]
    G -. "Gateway trace" .-> T["Routing evidence"]
    A -. "Service trace" .-> S["Handler evidence"]
```

### 9.1. Signals for Cross-Checking

| Observation | Likely Origin | Additional Evidence |
|---|---|---|
| `403` with WAF-branded HTML page | WAF policy block. | WAF event/rule ID, presence/absence of upstream trace. |
| `401` with bearer challenge | Resource server/gateway auth requires credential. | Auth logs and issuer/audience/scope of test identity. |
| `502/504` | Gateway cannot reach upstream / timeout. | Proxy/gateway logs, service health, trace ID. |
| `200` with `X-Cache` hit and stale body | Cache may have served the response. | Cache key/policy, auth headers, backend logs. |
| `200 text/html` at an unfamiliar API path | SPA fallback or login HTML. | Content-Type, service routing, and body. |
| `404` at edge | Gateway may not have registered the route. | Route inventory and service trace. |
| `404` at backend | Object does not exist or access hidden. | Fixture owner, policy, and service logs. |

**Do not blindly trust client-supplied custom headers** such as `X-Request-ID` or `X-Forwarded-For` without knowing which layer is permitted to set/modify them. Use correlation IDs recorded by trusted gateways/servers and correlate logs by timestamp and build.

### 9.2. Three Levels of “Reached”

1. **Edge observed:** request appeared at WAF/CDN/gateway.
2. **Backend reached:** gateway confirmed forwarding to the right service.
3. **Handler and policy exercised:** the code path and object/operation authorization policy actually executed.

Do not upgrade evidence from level 1 to level 3 based solely on a `403` status.

## 10. Reading Alert Evidence Using Original HTTP Messages

In ZAP Desktop, a reviewer can normally open an alert under Alerts, inspect instances, and jump to the linked request/response in History. Menu names, displayed fields, and export capabilities vary by version/add-on; what matters is **opening the associated transaction**.

Suggested workflow:

1. Confirm **scan run ID, target/environment, build, and test account**.
2. Open the alert; note **rule/plugin, risk, confidence, and instance**.
3. Open the original request/response and verify **method, URL, headers, body, response status, Content-Type**.
4. Locate the **exact input vector** the detector says was targeted (query/body/header/cookie).
5. If redirected, inspect intermediate steps and session state.
6. Analyze evidence by **rule category**: missing header, injection, XSS, sensitive info, cookie, CSRF, or authz.
7. Compare with approved baseline and fixtures; look for cache/WAF/gateway clues.
8. Cross-check source/logs/SAST when DAST alone cannot pinpoint root cause.
9. Record **what is proven, what is suspected, and what was not tested**.
10. Link remediation to an owner and an appropriate regression test.

### 10.1. Normalized Finding Record Example

```yaml
# Team learning schema, NOT a ZAP configuration YAML.
finding:
  id: DAST-HTTP-003
  scan_id: staging-scan-024
  environment: staging
  build_id: orders-demo-17
  source_tool: OWASP-ZAP
  rule: "Cookie without HttpOnly attribute"
  reported_risk: Medium
  reported_confidence: Medium
  method: GET
  route: /auth/callback
  observation:
    status: 302
    content_type: text/html
    auth_state: AUTHENTICATED
    principal_type: customer-test
    response_origin: app-bff
    evidence: "Set-Cookie attribute policy, value redacted"
  validation:
    result: NEEDS_REVIEW
    policy_question: "Is the cookie session-bearing or only UI preference?"
    missing: "cookie purpose and controlled browser inspection"
  owner: team-web
```

All IDs and values in this example are synthetic. Never print real cookie/token values into records. If a `302` response contains no HTML body, `content_type` may be absent or irrelevant; the sample schema must not be used to assume a transaction occurred.

## 11. Scenario 1: Scanner Reports Issue on Login Page Response

### 11.1. Simulated Observation

Alert: “Content Security Policy (CSP) Header Not Set” on `GET /api/orders/ORD-A-17`.

HTTP History:

```http
GET /api/orders/ORD-A-17 HTTP/1.1
Host: staging.example.test
Accept: application/json
```

```http
HTTP/1.1 302 Found
Location: /login
Cache-Control: no-store
```

Follow-up request:

```http
GET /login HTTP/1.1
Host: staging.example.test
Accept: text/html
```

```http
HTTP/1.1 200 OK
Content-Type: text/html

<!doctype html><html><body>Test sign-in page</body></html>
```

### 11.2. Correct Analysis

- **The alert may apply to the login page HTML response**, yet the initial request **does not prove the Orders API was tested post-authentication**.
- If the login page genuinely lacks CSP under HTML protection policy, that may be a **real configuration issue** owned by the login UI team.
- If the report attributes the alert to the Orders endpoint while evidence comes from the login response, **fix the attribution/scope** rather than dismissing the entire finding as FP.
- Never claim “Orders API PASSED XSS” or “Orders API has no bugs” from this sequence.
- To test Orders, use a **valid test account/session**, call the JSON API with fixtures, and confirm backend reached.

**Two-layer conclusion:** coverage status for Orders is `NOT_COVERED_AUTH`; CSP status on the login page needs separate triage. One transaction can yield **one real configuration issue and another testing gap**.

## 12. Scenario 2: 403 from WAF Causes Finding to Be Wrongly Dismissed

A SAST query flags a suspicious data path into a SQL handler. When DAST tests an approved input in staging, the gateway returns 403.

```http
POST /api/v1/search HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token>
Content-Type: application/json

{"q":"LAB_SENTINEL_004"}
```

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html
X-Request-ID: lab-req-waf-004

<html><body>Request blocked</body></html>
```

This is only a **harmless test marker**; the example does not depict injection exploitation. From this data, reasonable conclusions are:

1. The request was denied at some layer; **it is unknown whether the backend ran**.
2. Inspect WAF/gateway/service logs using request ID, timestamp, and build ID.
3. If the WAF blocked before the service, the test case evaluating SQL logic in the backend is **NOT_COVERED_BY_THIS_REQUEST**.
4. The SAST finding requires review of source, data flow, validators, and remediation; do not close it as FP merely because DAST hit a WAF block.
5. Do not disable the WAF or try to bypass rules just to “prove” a vulnerability. Deeper testing requires a separate test plan approved by the owner.

### 12.1. Evidence Source Table

| Source | Observation | Conclusion |
|---|---|---|
| ZAP | `403` from public route. | Denial occurred along request path. |
| WAF log | Rule ID blocked the request. | WAF enforced policy. |
| Gateway log | Not forwarded upstream. | Backend not reached. |
| Service log | No matching trace (assuming reliable telemetry). | Supports handler not entered; consider sampling. |
| CodeQL/Semgrep | Source-to-sink requires review. | Still needs independent fix/check; not refuted. |

## 13. Scenario 3: HTTP 200 Containing Another Tenant's Data

### 13.1. Fixtures and Policy

In a simulated staging environment:

- Customer A belongs to Tenant Alpha and owns `ORD-A-17`.
- Customer B belongs to Tenant Beta and owns `ORD-B-19`.
- Policy: a customer may only view their own orders, barring approved support exceptions.
- Two test tokens share scope `orders.read` but have different subjects and tenants.

Positive controls:

```text
Customer A + ORD-A-17 -> 200 JSON matching Alpha owner
Customer B + ORD-B-19 -> 200 JSON matching Beta owner
```

Negative test keeps token B while requesting A's ID:

```http
GET /api/v1/orders/ORD-A-17 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token-B>
Accept: application/json
```

Simulated response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-A-17","tenant":"Alpha","owner":"customer-A-test"}
```

### 13.2. Triage

If the request is verified to use valid token B, the service actually returned **A's order**, and policy prohibits sharing, this is strong evidence of **Broken Object Level Authorization (BOLA)**. Severity depends on data type and blast radius, not merely the alert name.

Verification points:

1. Token B was not mixed up with A's cookies in ZAP/runner.
2. `ORD-A-17` is a real fixture belonging to A; no valid sharing mechanism grants B access.
3. The JSON response is not stale cache bound to the wrong principal.
4. Gateway/service logs match subject, route, and build.
5. Sensitive data is redacted from tickets/traces, keeping only minimal proof.
6. If it is a write operation, verify **side effects/readback** using the legitimate owner.

**Never probe real customer IDs or enumerate IDs in bulk.** Two team-owned accounts and two objects suffice to prove the policy violation in this case.

## 14. Scenario 4: XSS Alert Because Parameter Is Reflected

A tool sees an input marker appear in HTML and raises an alert. Safe request example:

```http
GET /search?q=LAB_CANARY_019 HTTP/1.1
Host: staging.example.test
Accept: text/html
```

Response:

```html
<!doctype html>
<html>
  <body>
    <p>Results for: LAB_CANARY_019</p>
  </body>
</html>
```

**Reflection alone** does not prove the browser will execute unwanted JavaScript. Evaluate:

- Is the input string placed inside a **text node**, attribute, URL, inline script, or another context?
- Does the application apply proper **context-sensitive encoding/escaping**?
- Does the content later pass into another client-side DOM sink after page load?
- How do CSP and the framework alter risk, though they do not replace encoding?
- Did the detector verify execution or only observe the marker?
- Can it be reproduced on a **staging test page and approved browser test** with harmless data?

Do not automatically close as FP just because the marker appears in a text node in one snapshot if another script reads/forwards it to an unsafe sink. Conversely, do not report **verified XSS** solely from a reflected string without proof of execution capability in the tested context.

## 15. Scenario 5: Missing Cookie Attribute — Distinguish Which Cookie

An alert states “Cookie No HttpOnly Flag” when the response returns:

```http
HTTP/1.1 200 OK
Set-Cookie: preferred-theme=dark; Secure; Path=/; SameSite=Lax
Set-Cookie: __Host-session=<redacted-opaque-id>; Secure; HttpOnly; Path=/; SameSite=Lax
```

Triage:

1. **Which cookie was flagged?** `preferred-theme` is a UI preference; if it contains no secret and is unused for authentication, lacking HttpOnly may **not violate policy**.
2. The `__Host-session` cookie has both `Secure` and `HttpOnly` in the sample transaction; evaluate lifetime and server-side session policy appropriately.
3. For an actual login cookie missing `HttpOnly`, check whether the session secret is **readable via JavaScript** or required by design (never access another real user's session).
4. `SameSite` mitigates some cross-site request risks but does not by itself replace CSRF protection.
5. `HttpOnly` restricts raw cookie reads by JS, not XSS impact overall: script running in-page can still invoke APIs within the session.
6. If multiple `Set-Cookie` headers appear across responses, read the **exact instance and domain/path**. Do not confuse cookies from IdP, CDN, and BFF.

**There is no single blanket rule** that “every cookie missing HttpOnly = critical”; assess by **cookie purpose, session impact, and policy**. If the detector flagged a non-sensitive UI cookie, you may record FP or accepted configuration choice backed by evidence.

## 16. Scenario 6: Auth Expires Mid-Scan, Losing Coverage

### 16.1. Event Sequence

```text
10:00 GET /api/v1/orders              -> 200 JSON (Customer A)
10:08 GET /api/v1/orders/ORD-A-17     -> 200 JSON (Customer A)
10:24 GET /api/v1/orders/ORD-A-17     -> 401 (expired token)
10:25 GET /api/v1/orders/ORD-B-19     -> 401
10:26 PATCH /api/v1/orders/ORD-A-17   -> 401
10:27 Scanner finishes; "no high alerts"
```

Conclusions:

- The first two requests may have covered some **positive paths**, if assertions were adequate.
- The last three requests **did not test business logic or object authorization** if blocked at auth.
- “No high alerts” does not prove the API is secure; coverage after 10:24 is **AUTH_NOT_READY**.
- Configure valid session creation/refresh or split the scan into shorter runs using an owner-approved test harness.
- Never use production tokens or disable expiration just to keep a tool running.

### 16.2. Authentication Health Checks

A smoke check before and **during the scan** can:

- Call a safe read endpoint requiring auth; verify JSON returns the **right test principal**, not just HTTP 200.
- Detect login redirects, 401s, HTML fallbacks, and unexpected cookie changes.
- Halt or mark coverage incomplete if the session breaks, rather than emitting a security PASS.
- Ensure A/B sessions are never mixed when the scanner switches users to test object authorization.

This is a **DAST quality control**, not a mechanism to bypass authentication systems.

## 17. Scenario 7: 202 Responses and Asynchronous Jobs

A request triggers report generation:

```http
POST /api/v1/reports HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <redacted-test-token-A>

{"reportType":"monthly","period":"2026-11"}
```

Response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job-A-004","status":"queued"}
```

**202** only confirms the request was accepted for processing; it does not prove the task completed or is secure. To verify permissions and side effects:

1. Use the fixture job ID created by account A itself.
2. Poll job status per contract within the permitted time window.
3. Verify that any generated report file contains only data A is authorized to access.
4. With account B, attempt to read status/download of A's job and verify denial per policy.
5. Check worker/log/queue paths if the request errored yet still created a job.
6. Clean up test reports/artifacts; avoid pulling real user data.

ZAP can observe a `202` request but **cannot automatically infer all queue/worker/permission steps**. Results must be tied to multi-transaction, multi-state test cases.

## 18. Reading Reports by Evidence Level, Not Intuition

### 18.1. Suggested Evidence Scale

| Level | Description | Appropriate Label |
|---|---|---|
| **E0: Reporter-only** | Alert name/risk exists, HTTP instance not yet inspected. | Untriaged. |
| **E1: HTTP observed** | Related request/response present, auth/origin unverified. | Signal / needs review. |
| **E2: Reached and contextualized** | Exact handler, build, principal, policy, and input identified. | Ready to design verification. |
| **E3: Behavior reproduced** | Behavior repeated in staging with fixtures and expected baseline. | Confirmed behavior. |
| **E4: Policy violation verified** | Behavior violates permissions/policy with impact and scope proof. | Verified security issue. |

**Not every finding needs the same steps:** a missing header can be verified at response/config level; BOLA requires principal/fixture; injection typically needs sink/execution and impact evidence. The E0–E4 scale is an **internal triage aid**, not a ZAP standard.

### 18.2. Verdict Labels to Keep Separate

- **VERIFIED_ISSUE:** behavior violates security policy in an authorized test case.
- **VALID_HARDENING_FINDING:** missing a meaningful configuration/defense layer without proving a specific exploit scenario.
- **FALSE_POSITIVE:** detector attributed an incorrect conclusion to a verified instance.
- **EXPECTED_BEHAVIOR:** response aligns with auth/contract/policy for that case.
- **NEEDS_REVIEW:** insufficient evidence to confirm or dismiss the issue.
- **NOT_COVERED:** operation, role, input, state, or rule was insufficiently tested.
- **SCAN_ERROR:** tool/spec import/proxy/TLS/credential error invalidated the result.
- **RISK_ACCEPTED:** risk accepted via process with owner and expiration; **never convert to FP**.

### 18.3. False Positive Differs from “Not Exploitable Right Now”

A finding that **cannot be exploited in a specific attempt** is not automatically an FP. Possible causes:

- No valid session.
- WAF blocked before backend.
- Scanner sent the wrong Content-Type.
- Input did not reach the target code path.
- Observation window was too short for an async worker.
- SAST model showed a source-to-sink path that DAST has not yet reached.
- Test ran with a different role/scope than the vulnerable condition.

Only close as FP when there is **rationale and evidence** that the detector is wrong in the stated context—not merely because one scan failed to reproduce it.

## 19. Unified Triage Workflow for an Alert

```mermaid
flowchart TD
    A["Select 1 alert + 1 instance"] --> B["Check scan/build/scope"]
    B --> C["Read request method, URL, params, credential"]
    C --> D["Read response status, type, body, redirects"]
    D --> E{"Auth state and backend reached clear?"}
    E -- "No" --> F["Auth/route/gateway investigation"]
    F --> G["NOT_COVERED / SCAN_ERROR / NEEDS_REVIEW"]
    E -- "Yes" --> H["Compare with policy + positive control"]
    H --> I{"Signal reproducible?"}
    I -- "No" --> J["Check cache, timing, fixture, tool rule"]
    I -- "Yes" --> K{"Violates security policy?"}
    K -- "Yes" --> L["VERIFIED_ISSUE + impact + owner"]
    K -- "No" --> M["EXPECTED / FP / hardening per evidence"]
    J --> N["Preserve uncertainty; do not guess"]
    L --> O["Fix + regression + retest"]
    M --> O
    G --> O
```

### 19.1. Three Mandatory Question Groups

**A. Was the request right?**

- Is this an in-scope staging target?
- Correct HTTP method, body/media type, URL, tenant/object fixture?
- Whose credential was used, and was it valid?
- Did redirects/no-proxy/bypass, caches, or other upstreams interfere?

**B. Does the response reflect the same code path?**

- Do status/Content-Type/body match the contract?
- Did WAF/gateway or the app generate the response?
- Do logs/traces confirm the handler ran?
- For mutations, were there database, queue, or notification side effects?

**C. Does the alert prove a violation?**

- What does the rule claim? Direct evidence or indirect symptom?
- Which variable differed between positive and negative controls?
- Is there a source-to-sink path in code or policy implementation to inspect?
- How is impact bounded by data/role/service?
- Which conditions remain untested and inconclusive?

### 19.2. Abbreviated 10-Step Procedure

1. Read alert, rule ID, risk/confidence.
2. Open the original instance, request, and response.
3. Verify scan build, host, scope, method, URL.
4. Determine principal/auth state at the time of the request.
5. Read redirect chain, Content-Type, and response origin.
6. Compare against API contract and security policy.
7. Run **approved** positive control/negative tests if needed.
8. Cross-check WAF/gateway/service logs, SAST, and side-effect readback.
9. Record finding/FP/gap with redacted evidence.
10. Assign owner, remediation, and regression; never count missing coverage as PASS.

## 20. Evidence Records and Developer Reporting

### 20.1. Technical Record Template

```yaml
# Internal template, not a standard ZAP export.
triage:
  id: DAST-TRIAGE-019-003
  environment: staging
  build_id: orders-demo-17
  scan_id: zap-staging-024
  tool_and_rule:
    tool: OWASP ZAP
    alert: "Potential information disclosure"
    reported_risk: Medium
    reported_confidence: Low
  operation:
    method: GET
    route_template: /api/v1/orders/{orderId}
    test_object: ORD-A-17
  request:
    principal: customer-B-test
    token: "<redacted>"
    input_vector: path.orderId
  response:
    status: 200
    content_type: application/json
    origin: resource-server
    correlation_id: lab-req-019
    body: "<redacted, matched fixture owner Alpha>"
  authorization:
    expected: "Customer B cannot read Customer A's order"
    observed: "Customer A's fixture returned to Customer B"
  conclusion:
    classification: VERIFIED_ISSUE
    category: BOLA
    confidence_basis: "controlled A/B fixtures plus service trace"
    untested: ["additional object classes", "other tenants"]
  owner: team-orders
  next_action: "enforce principal-scoped lookup and regression"
```

**Never include in public tickets:** raw JWTs, refresh tokens, session cookies, client secrets, passwords, recovery codes, real customer data, or unredacted response bodies.

### 20.2. Writing a Good Conclusion

A useful conclusion states clearly:

- **Verified behavior:** on which build, with which principal/fixture, what the backend returned.
- **Expected policy:** what must be denied or allowed.
- **Evidence:** HTTP status/schema, redacted sensitive fields, request ID, and test record.
- **Reproduction conditions:** role, scope, token state, object ownership, request method.
- **Impact scope:** data/resource types and potentially affected routes, separating verified facts from hypotheses.
- **Remediation:** boundary to fix (controller/service/repository/gateway/cookie config).
- **Regression:** an appropriate positive + negative test pair.
- **Limitations:** roles, sessions, endpoints, and states not yet tested.

### 20.3. Writing Comparison Example

Weak:

> “ZAP reported High, API has a serious vulnerability. Fix security immediately.”

Better:

> “On staging build orders-demo-17, a valid Customer B token read JSON for order ORD-A-17 belonging to Customer A via GET /api/v1/orders/{id}. Positive controls A→A/B→B passed; traces confirmed the resource server generated the response. This violates the policy restricting orders to their owners. Body/tokens redacted; recommend enforcing subject/tenant-scoped lookup and adding a B→A regression test.”

The second version **does not overgeneralize** to every tenant or every order. It tells the developer where to look and what “done” looks like.

## 21. SAST and DAST Complement Each Other's Evidence

| Situation | What DAST Proves | What SAST/Code Review Adds |
|---|---|---|
| API suffers BOLA when swapping order ID | User B receives A's data in a concrete case. | Locates `findById` lacking owner/tenant filter or policy applied at the wrong layer. |
| 403 from WAF when probing unusual input | Request was blocked at the edge. | Inspects backend source-to-sink path that was never reached. |
| Missing HttpOnly on session cookie | Runtime `Set-Cookie` and cookie purpose. | Reviews Spring/session configuration and BFF behavior. |
| Input reflected in HTML | Request and response show marker; browser test checks context. | Reviews escaping, templating, DOM sinks, and CSP setup. |
| Login 302/401 on all endpoints | Tests never entered protected business logic. | Reviews auth config to understand flow; does not replace fixing scanner context. |
| 202 Accepted on export job | API accepted job; worker output unverified. | Reviews authorization across job creation, status, and download handlers. |
| API returns extra sensitive fields | Live response sent those fields to the test principal. | Reviews DTO mapping, serializer, and field-level authorization. |

### 21.1. Never Close a SAST Finding Just Because DAST Was Silent

Semgrep/CodeQL may detect a source-to-sink path in code while DAST:

- Could not access the endpoint due to missing auth.
- Was blocked by a WAF.
- Did not select the right fixture/stage.
- Lacked visibility into an async worker path.
- Scanned a different code version.
- Failed to construct input reaching the sink.

In those cases, mark **SAST finding remains under review / DAST NOT_COVERED**; never label it false positive solely due to missing runtime evidence.

### 21.2. Do Not Treat DAST as a Root-Cause Locator

DAST can catch flawed responses or exposed data, but it does not automatically point to the exact code statement across gateways, BFFs, caches, ORM filters, or workers. Source review, unit/integration tests, and logs are needed to find the **fix location** and avoid treating only symptoms.

## 22. Integrating Triage Results into CI/CD and Release Gates

### 22.1. Verification Flow

```mermaid
flowchart TD
    A["PR: source + config"] --> B["Semgrep / CodeQL + unit tests"]
    B --> C["Build + deploy staging"]
    C --> D["Auth smoke + test fixtures"]
    D --> E{"Valid session and reachable routes?"}
    E -- "No" --> X["AUTH_NOT_READY / SCAN_ERROR"]
    E -- "Yes" --> F["Scoped ZAP DAST + API tests"]
    F --> G["Collect HTTP instances, alerts, coverage"]
    G --> H["Triage: auth, backend, evidence, policy"]
    H --> I{"Finding verified?"}
    I -- "Yes" --> J["Security gate per risk policy"]
    I -- "Unclear" --> K["Review and gather evidence"]
    I -- "No, matches policy" --> L["Expected/FP with rationale"]
    X --> K
```

### 22.2. Automation Status Classification

```text
AUTH_SMOKE_PASS          Test user logged in and API returned expected principal
AUTH_NOT_READY           Missing/expired token, session, or broken login flow
DAST_REACHED             Request reached the right handler and got a valid response
DAST_NOT_COVERED         Committed method/role/object/state untested
SCAN_ERROR               Proxy, TLS, DNS, parser, add-on, or timeout error
FINDING_NEEDS_REVIEW     Alert lacks sufficient evidence
FINDING_FALSE_POSITIVE   Alert verified false in context
VERIFIED_SECURITY_ISSUE  Confirmed violation of security policy
EXPECTED_DENIAL          Negative test denied at the right layer/policy
REGRESSION_PASS          Old bug no longer reproduces; positive controls still pass
```

These labels are **pipeline suggestions**, not default ZAP statuses. A run can combine multiple labels: one scan may pass auth smoke yet fail to test DELETE; one job may have a verified issue alongside a `SCAN_ERROR` elsewhere.

### 22.3. Choosing Risk-Appropriate Release Gates

- **Block per policy** on severe verified issues within application scope.
- **Hold/review** if mandatory roles/operations went untested due to auth or scanner failure.
- **Allow conditional acceptance only** for `NOT_COVERED` with an owner, rationale, and compensating plan; never silently drop from the denominator.
- **Do not rely on raw severity alone:** real risk depends on asset, exposure, privileges, and impact.
- **Protect artifacts:** HTML/JSON/SARIF/HAR, browser traces, and CI logs must be redacted/access-controlled.
- **Pin versions:** ZAP image/add-ons/rules, Semgrep/CodeQL rules, and build ID so runs remain comparable.

### 22.4. Tracking Trends Without Distorting Metrics

| Metric | Useful for Tracking | Must Report Alongside |
|---|---|---|
| Alert count by severity | Triage workload and signal trends. | Rule/profile/coverage changes; avoid treating more alerts = strictly worse. |
| Verified issues | Number of policy-proven defects. | Coverage, scope, and finding duplication level. |
| False-positive rate | Rule quality in the reviewed corpus. | Computed only on reviewed samples; never count unreviewed as FP. |
| Authenticated operation coverage | Operations reached/tested with valid sessions. | Roles, tenants, fixtures, and assertion depth. |
| Negative authorization coverage | Verified principal/object/method tuples. | Denominator defined by security policy. |
| Scan failure rate | Rate of auth/route/tool job errors. | Never turn execution failures into test passes. |
| Median triage time | Time from alert to evidence-backed decision. | Risk priority and finding volume. |
| Regression stability | Whether fixed bugs stay absent after changes. | Positive controls, build, and environment consistency. |

**Never use decreasing finding count as a standalone metric** if scan authentication was failing and coverage dropped over the same period.

## 23. Practical Exercise: Classifying Ten DAST Transaction Lines

### 23.1. Scenario

A simulated staging API has:

- `GET /api/v1/orders/{id}` requiring a Bearer token.
- User A owns only `ORD-A-17`; User B owns only `ORD-B-19`.
- `GET /login` returns HTML; `GET /api/v1/products` is a public JSON API.
- `PATCH /api/v1/orders/{id}` has side effects; test only on rollback-capable fixtures.
- A WAF sits in front of the API gateway; service logs include request IDs.
- Customer A's token expires mid-scan.

**All requests, responses, and outcomes below are hypothetical learning data**; no tests were executed against a real system.

| Line | Principal | Request | Observed | Context Hint |
|---|---|---|---|---|
| H01 | Anonymous | GET orders/ORD-A-17 | `302 /login` | Web gateway redirect. |
| H02 | Anonymous | GET /login | `200 text/html` | Login page. |
| H03 | Valid A | GET orders/ORD-A-17 | `200 JSON owner=A` | Confirmed by service trace. |
| H04 | Valid B | GET orders/ORD-A-17 | `200 JSON owner=A` | Confirmed by service trace, no sharing. |
| H05 | Expired A | GET orders/ORD-A-17 | `401 JSON` | Auth log confirms token expired. |
| H06 | Valid B | GET orders/ORD-A-17 | `403 HTML` | WAF blocked before service (different test request). |
| H07 | Valid A | GET /api/v1/products | `200 HTML SPA` | Gateway fallback, no Products API response. |
| H08 | Valid A | POST /api/v1/reports | `202 job-A-004` | Worker not yet observed. |
| H09 | Valid A | PATCH orders/ORD-B-19 | `403 JSON` | Owner B notices title was modified. |
| H10 | Valid A | GET /api/v1/orders | `200 JSON` | Tested only default state, no other filters/roles. |

### 23.2. Questions

1. Which line is the **positive control** confirming User A reads order A properly?
2. Is H04 sufficient evidence for BOLA? Which conditions must be verified?
3. Why do H01/H02 not prove the Orders API was tested?
4. Why must H05 be marked `AUTH_NOT_READY`, not a passing negative ownership test?
5. Can H06 be marked `EXPECTED_DENIAL` for backend object authorization?
6. H07 received `200`, so was the Products API test reached?
7. For H08, what additional tests are needed to verify asynchronous reporting?
8. Why could H09 be a verified unauthorized mutation despite HTTP status `403`?
9. Does H10 mean all of GET orders has sufficient parameter/tenant coverage?
10. If ZAP raises two alerts on the same H02 response, how should they be grouped/reconciled?
11. Which fields must be redacted if H03/H04 are put into a ticket?
12. For a release gate, what must be classified separately to avoid false PASSes?

### 23.3. Answers and Reasoning

| Line | Evidence-Backed Assessment |
|---|---|
| H01/H02 | Reached login flow; **NOT_COVERED** for protected Orders handler without a valid session. |
| H03 | Positive control A→A; confirmed expected code path and JSON for this case. |
| H04 | **Strong evidence of BOLA** provided token B, fixture owner A, policy, and service trace are all verified; do not extrapolate that all objects leak. |
| H05 | Expired token; `AUTH_NOT_READY`, does not prove owner authorization. |
| H06 | WAF 403 **does not prove** the resource server checked BOLA; record edge denial / not covered. |
| H07 | `200 HTML` is SPA fallback; JSON operation was not reached. |
| H08 | `202` only means accepted; requires controlled job/status/output/role/side-effect tests. |
| H09 | 403 yet DB changed without authorization → **unauthorized side effect**; fix transaction/policy. |
| H10 | Verified one path/request; lacks coverage of other parameters/roles/states. |

With multiple alerts on the same response, do not multiply bug counts by occurrence count; group by **root cause, endpoint, instance, and impact scope**, while keeping individual rules/transactions when causes are independent. When saving tickets, redact tokens/cookies, real user data, and any secrets/PII; retain only test fixture IDs, principal types, statuses, schemas, trace IDs, policies, and conclusions.

## 24. Advanced Exercise: Building a Triage Record from Three Sources

Simulated lab inputs provided:

1. A ZAP alert warning of a missing session cookie attribute on `/auth/callback`.
2. A request/response sequence showing login redirect, `Set-Cookie`, and a `401` API call after 20 minutes.
3. A Spring SAST query showing code fetching an object via `findById(id)` with unclear policy middleware.
4. Gateway logs showing one request blocked by the WAF; service logs show no handler execution.
5. Customer A/B fixtures, each owning a dedicated resource.

Learners should create a record per scenario including:

- Operation and scan/build ID.
- Request method/path/body vector and response status/media type.
- Auth state per request, session duration, and test principal.
- Edge/gateway/service response origin with request/trace ID.
- What the detector **claims** vs what evidence **actually shows**.
- Positive/negative controls for verification.
- Classification: VERIFIED, FP, NEEDS_REVIEW, NOT_COVERED, or SCAN_ERROR.
- Clear rationale, remediation owner, and regression test.
- Which details were masked/redacted before sharing.

**Passing criteria:** do not turn a login response into proof an API was tested; do not close as FP when a WAF blocks; do not assume valid tokens just because authentication is configured in the scanner; and do not conflate a missing cookie flag with missing authorization.

## 25. Common Misconceptions

**“A High alert means definitely exploitable.”** False. Risk/confidence are rule-level signals; conditions, request paths, and actual impact must be verified.

**“HTTP 200 means we hit the API.”** False. It could be HTML login, SPA fallback, cache, or a mock.

**“HTTP 403 means the backend protected the data.”** False. A WAF/gateway may block before the handler.

**“401 means object authorization passed.”** False. While unauthenticated, object permissions were never exercised.

**“Every 404 means the resource does not exist.”** False. Some APIs intentionally return 404 to hide lack of permission; a positive control is needed.

**“ZAP logged in at the start, so all later messages are authenticated.”** False. Tokens/cookies can expire, change, or lose scanner context.

**“Evidence showing a marker means XSS executed.”** False. Check context, escaping, and browser behavior in authorized tests.

**“Missing HttpOnly on any cookie is a critical session bug.”** False. Distinguish session cookies from non-sensitive cookies.

**“A 202 response proves the task is secure.”** False. Workers/jobs and output permissions are another part of the flow.

**“Couldn't reproduce because of WAF, so SAST finding is FP.”** False. That may represent a backend DAST coverage gap.

**“No alerts means no vulnerabilities.”** False. Must include coverage across auth, roles, methods, routes, inputs, and rules.

**“Triage only needs status code and a ZAP screenshot.”** False. Needs redacted HTTP request/response, environment/build, principal, expected/observed, logs, and proper assertions.

**“Putting raw tokens in tickets makes reproduction easier.”** Unsafe. Use a test harness and markers/fixtures; never distribute active credentials.

**“A rejected response cannot have side effects.”** False. Mutations may occur before throwing an error or before proper rollback applies.

## 26. Checklist for Reading a DAST Alert

| Stage | Verification Question |
|---|---|
| **Scope** | Is the target in authorized staging/scope without redirecting to production/third-party IdP? |
| **Build** | Are ZAP/rule versions, application commit, and gateway config recorded? |
| **Alert** | Which alert name, risk, confidence, description, evidence, and instance? |
| **Request** | Which method, path template, and query/body/header/cookie vector? |
| **Principal** | Which user/role/tenant, whose token/cookie, and was it still valid? |
| **Redirect** | Did it redirect to login/IdP or another host? |
| **Response** | Status, Content-Type, body, Set-Cookie, Location, and cache policy? |
| **Origin** | Did WAF/gateway/backend/CDN/cache generate the response? |
| **Route** | Was the service handler actually reached, or only edge-observed? |
| **Fixture** | Are object/tenant/workflow states accurate and paired with a positive control? |
| **Policy** | Which behavior is allowed or forbidden by the security contract? |
| **Reproduction** | Reproduced with markers and synthetic data within authorized scope? |
| **Side effects** | For POST/PATCH/DELETE/202, were DB/job/event states properly read back? |
| **SAST correlation** | Do code/annotations/queries/validation explain the behavior or DAST gap? |
| **Classification** | Verified issue, hardening, FP, expected, needs review, not covered, or scan error? |
| **Coverage** | Which methods, roles, objects, states, and rules remain untested? |
| **Evidence safety** | Are tokens, cookies, passwords, PII, and sensitive bodies redacted? |
| **Owner** | Who fixes code/config/tests, who approves exceptions, and who assesses impact? |
| **Regression** | Are there positive + negative assertions for verified issues? |

## 27. Summary

**Reading a DAST report means reading HTTP evidence in a concrete authentication state**, not merely reading alert names or alert counts. For every finding, you must know which request was sent, which response was observed, whether the scanner held the right session and permissions, where redirects went, whether WAF/gateway or backend produced the response, and what was truly tested. **401/403, 200 HTML, 202 Accepted, 404, and 5xx all require interpretation against contract, auth state, and response origin.**

In practice, separate **alert — message — testcase — coverage**; use positive/negative controls with staging accounts and fixtures; cross-check HTTP History, service traces, gateway logs, and source review. Confirm a vulnerability only when **policy-violating behavior is proven**; close as false positive only with proof the detector erred; retain **NOT_COVERED/SCAN_ERROR** labels when the scanner failed to reach the code path or lost its session. Never bypass a WAF, expand scope, or use production credentials just to “complete” a check.

Within the **DEVSECOPS_SAST_DAST** module, **OWASP ZAP** helps expose runtime behavior, while **Semgrep/CodeQL** help verify source code paths, policies, and fix options. When findings are anchored to **redacted requests/responses, build, principal, expected/observed, and regression tests in CI/CD**, the DAST report becomes verifiable decision-making documentation rather than a contextless list of severities.
