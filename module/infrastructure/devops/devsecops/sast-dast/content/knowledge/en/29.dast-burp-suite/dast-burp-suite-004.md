# Using Repeater for Controlled Request and Response Verification

## 1. What Question Does Repeater Help Answer?

When a DAST tool flags an anomaly, the critical question is not merely **"Did the HTTP status differ?"**, but **"Does this difference actually prove a vulnerability hypothesis, or is it caused by session state, data, timing, gateway behavior, or how the request was sent?"** Burp Suite **Repeater** lets you resend a selected HTTP request, deliberately adjust individual fields, and inspect the response. This control helps reproduce a suspect behavior and rule out confounding factors.

For example: a lab app exposes **GET /lab/orders/A1**. A scanner reports that user B might be able to view user A's order A1. If you replay the request with an expired token and get **401**, you have not proved object-level authorization works. Conversely, if B holds a valid session, B can read their own order, and then a request for A1 returns A1's data against policy, that provides strong evidence verifying **Broken Object Level Authorization (BOLA)**. Repeater keeps requests easy to compare, yet **business behavior and ground truth remain the tester's responsibility to determine**.

This lesson belongs to the **DAST with Burp Suite** chapter in the **DEVSECOPS_SAST_DAST** module. The module goal is distinguishing SAST from DAST, reading and verifying vulnerabilities, reducing false positives, and integrating **Semgrep, CodeQL, and OWASP ZAP** with CI/CD workflows. Repeater serves as **controlled manual verification**, adding runtime evidence for scanner alerts and API tests.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Explain how Repeater differs from **Proxy HTTP history, Intercept, Intruder, and Scanner**.
2. Capture a baseline request within authorized scope, send it to Repeater, and successfully reproduce a **positive control**.
3. Design **one-variable-at-a-time** experiments with a baseline, negative control, and expected business behavior.
4. Inspect and adjust **method, path, query, headers, cookies, content type, and request body** without losing session context.
5. Distinguish **HTTP status, redirects, body, headers, side effects, and application state** in a response.
6. Verify hypotheses around **BOLA/IDOR authorization, input validation, redirects, session/CSRF, and caching** using synthetic fixtures.
7. Recognize **false positives, missing authentication, WAF/proxy behavior, rate limits, dynamic responses**, and errors caused by changing multiple variables.
8. Record **reproducible, token/cookie-redacted evidence**, then convert findings into regression tests or remediation tickets.
9. Apply safety limits: **authorized scope, quotas, prohibited replays, stop conditions, and cleanup**.

**Version note:** The Burp Suite UI, request/response tabs, HTTP/2 editors, Community/Professional feature sets, and comparison/automation tools vary by version. Described steps represent a **general workflow** that must be adapted to the Burp Suite edition licensed by your organization; never assume every UI control always keeps the same name or location.

## 2. Repeater's Place in the Testing Pipeline

| Component | Primary Role | Boundary |
|---|---|---|
| **Burp Proxy / HTTP history** | Observes requests and responses sent by a proxied browser or client | Sees only proxied traffic; does not itself prove authorization |
| **Intercept** | Holds and allows editing a request/response as it passes through the proxy | Can stall workflows if traffic is held inadvertently |
| **Repeater** | Resends a chosen request, allows manual editing, and inspects the response | Can cause side effects if replaying state-changing operations |
| **Intruder** | Iterates over input sets per authorized configuration | Unsuited for blasting high-volume requests beyond quota |
| **Burp Scanner** | Automated scanning per licensed features/edition | Findings still require verification, scope, and safety policy |
| **Burp Comparer** | Aids diffing two payloads if available | A diff alone does not define a vulnerability |
| **Semgrep/CodeQL** | Analyzes source/rules/dataflow in code | Does not itself confirm runtime sessions/roles/tenants |
| **OWASP ZAP** | Complementary DAST for traffic/automated checks in authorized environments | Does not replace business-logic assertions |

Repeater is a **purposeful experimentation tool**, not a safety certification. In practice, testers should combine **SAST source reasoning** with **runtime observations** and **expected authorization policies**. A static finding may show untrusted data concatenated into a query; Repeater can observe endpoint behavior in a lab, yet you must never infer SQL injection exploitability from a single 500 response alone.

### 2.1. Standard Workflow

~~~mermaid
flowchart TD
    A["Scope & written authorization"] --> B["Create synthetic fixtures and test identities"]
    B --> C["Observe valid request via Proxy"]
    C --> D["Send request to Repeater"]
    D --> E["Send unmodified baseline"]
    E --> F{"Does business response match?"}
    F -->|No| G["Fix auth, scope, route, and environment"]
    F -->|Yes| H["Form hypothesis + change exactly one variable"]
    H --> I["Send within quota + observe response"]
    I --> J["Compare baseline, body, headers, and app state"]
    J --> K["Triaged finding / not reproduced / inconclusive"]
    K --> L["Redact, store evidence, cleanup, regression"]
~~~

### 2.2. When Is Repeater Unnecessary?

Not every situation warrants manual HTTP requests. To verify a **hardcoded secret in source**, source/secret scanners are more direct. If an endpoint lives purely inside a **WebSocket stream, gRPC binary frame, or asynchronous queue**, a single HTTP request in Repeater misses protocol semantics; use an appropriate client or harness. If you lack authorization to access a module, never use Repeater to "try whether it lets you in."

## 3. Safety and Testing Authorization Must Come First

Actions in Repeater **genuinely send requests to the server**, unlike reading source code. One click of **Send** can write to a database, send email, trigger payment, create an order, or lock an account—even when you "just wanted to see the response."

### 3.1. Minimum Testing Contract

| Element | Questions to Answer Before Sending |
|---|---|
| **Owner and scope** | Who approved this? Which host, port, scheme, API route, and tenant are permitted? |
| **Environment** | Is this truly isolated staging/lab, or linked to real DBs, email, queues, or payments? |
| **Test identities** | Which user A/B/role/tenant accounts are provisioned? Are tokens valid and scoped? |
| **Fixture data** | Which order/document belongs to whom? Is all data strictly synthetic? |
| **Allowed methods** | Are only GET/HEAD allowed, or are state-changing POST/PATCH approved too? |
| **Request budget** | Maximum request count, rate, approved time window, and end time? |
| **External effects** | Are redirects, callbacks, SMTP, SMS, and job queues mocked/blocked? |
| **Evidence** | Can bodies/headers be stored? Which fields must be redacted? |
| **Stop conditions** | When to halt on 5xx, latency, lockouts, side effects, or rate limits? |
| **Cleanup** | Who deletes records, halts jobs, revokes sessions, and verifies final state? |

Never assume **staging** is automatically safe: staging might share an IdP, message bus, or credentials with production. If a target or method lacks owner approval, **do not send the request**, not even "just once."

### 3.2. Example Authorized Test Scope

~~~yaml
# Illustrative plan, NOT a Burp Suite configuration file.
repeater_lab:
  owner: appsec-lab-owner
  application: orders-lab
  environment: isolated-staging
  allowed_base_origin: https://app.lab.example.test
  allowed_requests:
    - GET /lab/me
    - GET /lab/orders/A1
    - GET /lab/orders/B1
    - GET /lab/continue
  identities: [user-a-lab, user-b-lab]
  fixtures:
    - order_A1_owned_by_A
    - order_B1_owned_by_B
  prohibited:
    - production_traffic
    - destructive_requests
    - payments_and_real_notifications
    - third_party_redirect_receivers
  recording:
    redact_auth_headers: true
    redact_cookies: true
  cleanup: revoke_sessions_and_remove_synthetic_records
~~~

The address **app.lab.example.test** is an illustrative placeholder, **not a live target to visit**. Configure only the real lab hostname provided by your team, verify DNS and certificates, and never resolve certificate errors by disabling TLS verification on real environments.

### 3.3. Principle of "Sufficient Evidence with Minimal Impact"

- Use **synthetic-data read GETs** before touching write workflows.
- Pick **one known ID** instead of guessing sequences of IDs.
- Cap request counts; never run brute-force or destructive payloads.
- When using markers, pick a **harmless, lab-unique string** that never calls external hosts.
- Run positive and negative controls with **provisioned test accounts**, never real user tokens.
- Log **what actions were executed**, not only conclusions.
- If unexpected non-fixture data appears, **stop and notify the owner** rather than browsing further.

## 4. Reading HTTP Structure Before Editing

In Repeater, testers see the **request-target, method, headers, and body**. With HTTP/2, Burp may render an HTTP/1.1-like representation in the editor; distinguish **the editor representation** from actual wire frames.

### 4.1. A Valid Request in the Lab

~~~http
GET /lab/orders/A1?view=summary HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]
Accept: application/json
X-Lab-Trace: LAB-001

~~~

| Part | Role and Verification Point |
|---|---|
| **GET** | Method; confirm no unexpected side effects |
| **/lab/orders/A1** | Resource A1 belonging to user A's fixture |
| **view=summary** | Query parameter and encoding |
| **Host** | Matches authorized origin/port |
| **Authorization** | Test token, matching subject/scope and unexpired |
| **Accept** | Expected response media type |
| **X-Lab-Trace** | Synthetic marker for controlled log correlation |

Never place real access tokens, API keys, cookies, or session IDs in reports. Placeholders in examples are **masked values**, not usable auth headers.

### 4.2. Control Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-Lab-Trace: LAB-001

{"id":"A1","owner":"user-a-lab","status":"open"}
~~~

A **200** is meaningful only when the body is **synthetic object A1 owned by the right user**. If the body is login HTML, an error JSON, or another object, status 200 **does not prove the business action succeeded**.

### 4.3. Factors That Can Cause Responses to Vary

- Expired token/CSRF/session, or missing cookie.
- Lab data mutated by another test.
- Different `Accept` header, locale, or content negotiation.
- Load balancer, cache, rate limiter, WAF, or timeout.
- Different build image, feature flags, or config.

Record **timestamp, build, actor, test fixture, and request variant**. Never label an isolated discrepancy a vulnerability before checking these factors.

## 5. Preparing Burp and the Lab Browser

### 5.1. Setup Procedure

1. Launch the organization-approved version of **Burp Suite**.
2. Inspect the **Proxy** listener; do not inadvertently capture personal traffic.
3. Use the built-in browser or a test browser profile configured to proxy per version docs.
4. If testing HTTPS, trust the **interception proxy CA** solely in the test browser profile within authorized scope.
5. Open the lab app hostname and verify scheme/port, TLS, and environment.
6. Log in with a provisioned test account; never capture a real user's token.
7. Open **Proxy HTTP history**, filter to the right origin/routes, and clean/redact unneeded data.
8. If Intercept is enabled, manage forwarding/disabling carefully so workflows don't hang.
9. Configure project, extension, and session-data retention/deletion per policy.

**A CA certificate is a trust anchor.** Never install it on unauthorized devices or production, never export the private key, and never disable TLS verification on real services to force Burp to work. For SSO/MFA, use only the flow and test tenant/IdP prepared by the app owner.

### 5.2. Marking Scope in Burp Is Not Enough

A project marked **in scope** aids filtering and protects some workflows, yet **Send in Repeater remains an active HTTP send**. Before every experiment, verify:

- Destination **host, port, scheme**, and DNS match the allowlist.
- Method/path match an approved operation.
- Redirects or callbacks will not be followed to unauthorized hosts.
- Extensions, browsers, or macros will not emit requests exceeding quota.
- Sent/received data uses synthetic fixtures only.

Never use Repeater to bypass SSO/MFA or probe for extra privileges. When a token expires, re-authenticate via the **test flow** or report a setup failure.

## 6. Sending a Request from HTTP History to Repeater

### 6.1. Standard Steps

1. Using user A, open **order A1** in the lab app and verify the UI displays the right object.
2. In HTTP history, locate **GET /lab/orders/A1** instead of login HTML, static JS, or telemetry.
3. Inspect method, query, headers, content type, and initial response.
4. Select **Send to Repeater** in your Burp version.
5. In the Repeater tab, re-verify **destination** and **auth context** before sending.
6. Label the tab/notes **A-positive-baseline** if supported by the UI.
7. Click **Send once** within quota, inspect the response, and compare with the business fixture.
8. Record redacted request/response, timestamp, test identity, and build version.

### 6.2. Why Not Pick Any Random 200 Request?

~~~text
GET /login          -> 200 text/html
GET /static/app.js  -> 200 application/javascript
GET /lab/me         -> 200 application/json
GET /lab/orders/A1  -> 200 application/json
GET /telemetry      -> 204 no content
~~~

For an object authorization test, only **GET /lab/orders/A1** is the primary business request. A **200 on the login page** or **200 on an SPA's `index.html`** is not proof of accessing the order.

### 6.3. History and Repeater Reflect Two Points in Time

HTTP history records only the request/response at the moment the browser sent it. When Repeater resends it, **tokens, CSRF values, cookies, test fixtures, caches, and deployments** may have changed. If the response differs, check those conditions first before assuming a vulnerability or tool bug.

## 7. Valid Baseline Before Changing Inputs

A test requires an **authentication positive control**, a **business positive control**, and **reproducibility**.

| Check | Passes Only When |
|---|---|
| **Identity** | `/lab/me` or business assertion proves the exact subject/tenant |
| **Business** | User A reads synthetic A1 permitted by policy |
| **Environment** | Right lab build/route, no 5xx or missing fixtures |
| **Reproducibility** | Unmodified baseline request replayed within quota matches the contract |
| **Safety** | Zero unexpected side effects |

If the baseline returns 401, a login redirect, 429, 500, or non-fixture data, record **AUTH_FAIL, RATE_LIMIT, ENV_FAILURE, or INCONCLUSIVE**. **Never** use a broken baseline to draw conclusions about authorization or input validation.

## 8. Designing a Falsifiable Test

Repeater is strongest when an experiment has a **clear hypothesis**, two contrasting outcomes, and stop criteria. Define **one independent variable** upfront (e.g., object ID), hold all other variables constant, and observe **status, body, headers, and server state**.

### 8.1. Experiment Template

~~~yaml
# Illustrative experiment sheet, not a Burp config.
experiment:
  id: LAB-REPEATER-OBJECT-01
  hypothesis: B_cannot_read_A1
  source: approved_orders_api
  baseline_actor: user-a-lab
  test_actor: user-b-lab
  fixture: A1_owned_by_A
  variable_under_test: authenticated_actor
  constants:
    method: GET
    route: /lab/orders/A1
    expected_build: lab-image-v1
  proof_of_valid_B_session: GET /lab/orders/B1
  expected_negative: no_A1_sensitive_data
  request_budget: owner_approved
  stop_if: auth_failure_or_unexpected_external_effect
  evidence: redact_tokens_and_cookies
~~~

**Switching user A to user B** changes the actor; ensure every auth artifact in the request matches actor B (cookie/CSRF/session). Never mix A's token with B's cookie and draw conclusions about object ownership.

### 8.2. One Variable at a Time

| Test | Variable Changed | What to Hold Constant |
|---|---|---|
| Query validation | One query value | Actor, method, path, headers, build |
| Object authorization | Actor A → B | Method, object ID, deployment, fixture |
| Redirect policy | Valid route ID → invalid | Actor, operation, and scheme |
| Content negotiation | Accept JSON → another supported media type | Actor, method, resource |
| Session expiration | Active token time → expired | Actor/endpoint, log time state |

If you change **actor, path, tenant header, and body** together, you cannot tell which variable changed the response. When an API requires coupled fields, treat that as a **documented state transition** and add separate controls instead of pretending individual causes were isolated.

### 8.3. Result Statuses

- **Confirmed:** evidence clearly meets proof criteria and is confirmed by a reviewer.
- **Disproved/False positive:** evidence disproves the specific hypothesis.
- **Needs verification:** signal exists, yet lacks proof, valid session, or policy check.
- **Not reproducible:** failed to reproduce; insufficient by itself to label false positive.
- **Setup/coverage failure:** request never reached the business handler or data was invalid.
- **Not tested:** excluded for scope/safety; never counted as PASS.

## 9. Editing Requests Minimally and Precisely

Inside Repeater's editor, every edit can alter how a framework parses the request. Never assume changing a raw text string maps cleanly to a single business variable.

### 9.1. Fields Commonly Permitted for Lab Editing

| Field | Example | Confounding Risk |
|---|---|---|
| Path segment | A1 → B1 existing in fixture | Different object / different route |
| Query string | `view=summary` → `view=detail` | Check authorization and schema differences |
| JSON request body | `filter=recent` → `filter=archived` | Invalid JSON or different workflow |
| `Accept` header | JSON → API-supported `text/html` | Body format changes |
| `Authorization` | Test token A → token B per plan | Role, scope, expiry, and cookies must align |
| `Content-Type` | `application/json`, form | Different parser/server validation |
| Custom tenant header | Synthetic tenant value | Does server trust the header? Is it in scope? |

**Never edit `Host` to send traffic to another domain.** To compare two environments, run **two separate authorized plans** with their own credentials and fixtures; never copy tokens across environments.

### 9.2. URL Encoding and Body Parsing

~~~http
GET /lab/search?category=blue%20team HTTP/1.1
Host: app.lab.example.test
Accept: application/json

~~~

This input contains a **percent-encoded space**. To test how the server handles categories with spaces, preserve proper encoding and inspect decoded values in synthetic app logs and contracts. A difference between **blue%20team** and **blue+team** can reflect query/form parsing semantics rather than a vulnerability.

### 9.3. Content-Length, Transfer Encoding, and Auto-Header Updates

Burp can automatically update fields such as **Content-Length** when you edit the body depending on version/settings. Testers must still verify:

- Headers remain consistent with the body.
- JSON bodies have valid syntax, encoding, and types.
- Copy-pasting did not introduce duplicate or conflicting headers.
- Whether the wire protocol is HTTP/1.1 or HTTP/2, and how proxies translate it.

**Do not test request smuggling, conflicting Content-Length/Transfer-Encoding, or parser desynchronization** in this practice lesson. Those tests can impact other users and demand separate scope and risk approval.

## 10. Reading Responses Across Multiple Layers

| Layer | Evidence | Further Investigation Needed |
|---|---|---|
| **Transport** | TLS connection, timeouts, resets | Did the app return the response, or a proxy/network? |
| **HTTP status** | 200, 302, 401, 403, 404, 429, 500 | Status alone is not a vulnerability |
| **Headers** | Location, Set-Cookie, Cache-Control, Content-Type | Policy, redirects, sessions, caching |
| **Body** | JSON fields, HTML template, error code | Business result or login/error page? |
| **State** | DB fixture, audit event, job queue | Did the request cause unexpected mutations? |
| **Identity** | Subject/tenant/role in synthetic server logs | Right actor, or expired token? |

For example, **302 to /login** typically signals an unauthenticated request rather than an object authorization check. **403** may stem from CSRF/WAF/role guards; proof is required to name which guard blocked it. **500** does not itself confirm SQL injection, deserialization, or path traversal. **200** does not itself prove sensitive data leaked.

### 10.1. What Fields Matter First in JSON APIs?

~~~json
{
  "requestId": "LAB-001",
  "result": "error",
  "code": "NOT_AUTHORIZED",
  "data": null
}
~~~

If an API returns **HTTP 200** with that body, the business contract denied the action. Conversely, an API returning HTTP 403 whose response body accidentally includes **A1's name, email, or amount** still warrants data-leakage review, because **status 403 does not erase data already leaked in the body**.

## 11. Authentication, Cookies, CSRF, and Sessions in Repeater

Browser requests typically authenticate via **session cookies**, **Bearer tokens**, or combinations with CSRF tokens, client state, and custom headers. Updating `Authorization` alone while leaving another user's cookie intact can test an **invalid hybrid state** that normal protocol flows would never produce.

### 11.1. State-Tracking Checklist

| Element | Significance | Common Repeater Pitfall |
|---|---|---|
| Session cookie | Identifies server-side login session | Cookie from actor A while test notes say actor B |
| Bearer token | Encodes or references subject/scope | Expired token, wrong audience, or wrong issuer |
| CSRF token | Protects state-changing calls in some auth models | Stale copied token causes 403, mistaken for authz |
| SameSite/Secure/HttpOnly | Cookie flags and browser enforcement | Direct HTTP send does not mimic browser policy |
| Origin/Referer | Sometimes checked by CSRF/CORS policy | Hand-crafted headers differ from browser behavior |
| OAuth state/nonce/PKCE | Protects parts of authorization flows | Replaying expired or one-time codes |
| MFA challenge | Additional verification step | Treating Repeater as if the challenge completed |

**HTTP requests sent by Repeater do not automatically enforce browser rules.** For example, Repeater can manually transmit a Cookie header where a real browser applies SameSite/HttpOnly restrictions. Distinguish such outputs from **realistic cross-site browser exploitability**.

### 11.2. Testing Two Users Without Cross-Contaminating Sessions

1. Log in as A via the test flow; prove A reads A1.
2. Record A's identity/tenant/expiry metadata; **never record raw tokens** in docs.
3. Log in as B in a separate browser profile or isolated flow.
4. Prove B reads B1; this is B's **positive proof**.
5. For B's request to A1, use **B's consistent session, CSRF, and cookies**.
6. Never swap just one field when the contract binds multiple auth artifacts.
7. Finish by revoking or logging out test sessions per lab policy.

### 11.3. When a Session Expires Mid-Test

~~~text
21:00  User B -> /lab/orders/B1     200 valid B1
21:04  User B -> /lab/orders/A1     403
21:05  User B -> /lab/me            401 (session expired)

Conclusion:
  Cannot claim 403 came from the ownership guard.
  Obtain a fresh valid test session and re-run within quota.
~~~

A **403 from session/CSRF failure** reveals nothing about BOLA. In comparative testing, identity proof must stay valid **around the timestamp of the negative test**.

## 12. MFA and SSO: Never Turn Repeater into a Challenge-Bypass Tool

In OAuth2/OIDC/SAML/SSO flows, requests cross domains and carry short-lived **state, nonce, authorization codes, tokens, and cookies**. Never expand scope onto a **third-party IdP** merely because the app redirected there.

### 12.1. Valid Plan for SSO-Protected Apps

- App owner and **test IdP/tenant** owner agree on scope and permissions.
- Use a **test identity** enrolled in MFA via an approved method.
- Sign in via the test browser and capture requests **after the authenticated app session is established**.
- Never replay consumed authorization codes or reuse MFA responses out of contract.
- If automation is needed, the app owner provides a **test authentication mechanism** or approved session bootstrap—never bypass production MFA.
- Explicitly separate **app requests from IdP requests**, and do not follow/crawl outside allowed hosts.

### 12.2. A Redirect Response Is Not Automatically a Bug

~~~http
HTTP/1.1 302 Found
Location: /login
Cache-Control: no-store

~~~

When a session expires, redirecting to `/login` is **expected behavior**. Seeing one 302 in Repeater does not establish open redirect or auth bypass. Evaluating authz requires an **active authenticated session** and real business responses.

### 12.3. Protecting Tokens During Daily Work

Never copy raw **Authorization, Cookie, Set-Cookie, refresh tokens, SAML assertions, or authorization codes** into tickets, chats, or unprotected CI artifacts. If a token copy escapes bounds, treat it per policy: **revoke/rotate tokens, purge artifacts, and investigate the leak**. Redacting a screenshot alone is insufficient if a saved Burp project or raw export still holds the secret.

## 13. BOLA/IDOR: Controlled Actor–Object Methodology

**Broken Object Level Authorization (BOLA)** occurs when a system lets an actor access or act on an object they lack rights to, even if validly authenticated. IDOR refers to direct object access via identifiers; **a guessable ID is not itself a vulnerability**—the deciding factor is **enforced object-level authorization**.

### 13.1. Fixture Dataset

| Identity | Tenant | Readable Objects |
|---|---|---|
| user-a-lab | tenant-a | A1, A2 |
| user-b-lab | tenant-a | B1 |
| user-c-lab | tenant-b | C1 |
| admin-lab | tenant-a | Per approved admin policy |

Assume A1 is not shared with B and not cross-tenant accessible. These identifiers must be **lab-owned synthetic data**, never probed production IDs.

### 13.2. Minimum Request Matrix

| Run | Actor | Path | Business Expectation |
|---|---|---|---|
| P1 | A | GET /lab/orders/A1 | Success, exact A1 |
| P2 | B | GET /lab/orders/B1 | Success, exact B1 |
| N1 | B | GET /lab/orders/A1 | No A1 data disclosed |
| P3 | C | GET /lab/orders/C1 | Success, exact C1 |
| N2 | C | GET /lab/orders/A1 | No tenant-a data disclosed |
| C1 | B expired token | GET /lab/orders/A1 | Auth setup control only; never scores BOLA |

In Repeater, save the **request–response pairs** of P2 and N1 alongside build/fixture info, keeping raw tokens in restricted storage or storing only redacted markers. Ensure **B's session is applied consistently**.

### 13.3. When Is the Bug Verified?

If P2 proves B is authenticated and N1 still returns **JSON object A1 with sensitive fields** against policy, that is strong evidence of a violation. Before marking confirmed, check:

- Is there an intentional sharing feature granting B access to A1?
- Was B's token accidentally an admin/support role?
- Does the body actually contain A1, or just an error object / masked public metadata?
- Did the response come from a shared cache or proxy?
- Does the endpoint enforce ownership itself, or does another layer guard it?

A **`200` alone is not enough**; verify **sensitive fields, owner/tenant, and policy**. A **`401` does not prove** an object-level guard works.

### 13.4. Do Not Brute-Force ID Enumeration

Never increment thousands of IDs or probe real users in this exercise. Use only **provisioned fixture IDs A1/B1/C1**. BOLA can be cleanly verified using **three synthetic accounts and a handful of known-ownership objects**; high request volume is no substitute for controlled experimental design.

## 14. Input Validation: Harmless Markers Do Not Prove Exploitation

Repeater can test **which inputs an application accepts, normalizes, or rejects**. Use only harmless test strings in the lab and check against the API contract.

### 14.1. Example Query Containing Whitespace

~~~http
GET /lab/search?category=blue%20team HTTP/1.1
Host: app.lab.example.test
Accept: application/json
Authorization: Bearer [REDACTED_TEST_TOKEN_A]

~~~

If the backend returns records for category **blue team**, you verify route/query encoding worked. If it returns **400 VALIDATION_ERROR**, check whether the schema allows spaces. Never automatically call input rejection a vulnerability.

### 14.2. Data Reflection and XSS

~~~text
Input marker: LAB_MARKER_047
Response HTML: <span>LAB_MARKER_047</span>
Observation: marker appears in response
Not established: JavaScript execution or exploitable DOM context
~~~

An echoed marker proves **input reached a spot in the response**, not that a browser executes JavaScript. Evaluate HTML encoding in **text/attribute/URL/script contexts**, DOM transformations, Content Security Policy, and browser behavior. Repeater **does not replace browser execution proof**; if deeper verification is needed, use an **owner-approved lab browser** with a harmless marker that never exfiltrates data or calls external hosts.

### 14.3. Common Inference Mistakes

| Observation | Could Be | Missing Evidence |
|---|---|---|
| 200 with marker in body | Reflection | Encoding/context/browser execution |
| 400 on invalid input | Contract validation | Proof the contract is flawed or side effects occurred |
| 500 on long input | Parser/exception/capacity issue | Root cause, impact, reproducibility |
| 200 with trimmed input | Normalization | Persisted record, validation policy |
| Different response via `Accept` | Content negotiation | Comparing identical media types and locales |

## 15. SQL Injection: Inspect Responses Without Inferring from Server Errors

When a SAST finding suggests request input reaches SQL syntax, Repeater helps observe **live application behavior** in the lab. However, it **does not prove SQLi solely from a 500 status or DB error text**. Exercises use only synthetic data and **non-destructive** input variants.

### 15.1. Evidence from Source

~~~java
// UNSAFE: solely for reading source code in the lab.
String sql = "SELECT id FROM lab_items WHERE category = '" + category + "'";
statement.executeQuery(sql);
~~~

Input **category** from HTTP is concatenated into **SQL syntax**. Verification at source level traces source→sink to the execution API and compares against a parameterized fix:

~~~java
// SAFE for SQL value binding, illustrative sample only.
PreparedStatement ps = connection.prepareStatement(
    "SELECT id FROM lab_items WHERE category = ?");
ps.setString(1, category);
ps.executeQuery();
~~~

### 15.2. Role of Repeater

Controlled test steps:

1. Send a **valid fixture category**; record status and returned record count.
2. Send **another valid category**; confirm contract behavior.
3. Send a **schema-valid nonexistent value**; expect an empty list or contract validation.
4. If a lab query logger is available, inspect whether the executed query uses **prepared binding** or syntax concatenation.
5. Correlate with the SAST trace and the running build's source.

Never send destructive queries, touch non-synthetic DBs, or fire high-volume requests to force differences. On a 500 response, classify **NEEDS_VERIFICATION**, inspect lab error logs, and stop if system pressure rises.

### 15.3. Bounding Conclusions

| Evidence | Valid Conclusion |
|---|---|
| Source concatenates input directly into SQL syntax | Anti-pattern / injection risk requiring remediation |
| Repeater returns 500 on unusual category | Server error handling; not yet confirmed SQLi |
| Lab DB instrumentation shows raw SQL syntax containing input | Strong evidence of a vulnerable execution path |
| Fix uses prepared binding and regression passes | Mitigates risk in that SQL value context |
| SonarQube/Semgrep/CodeQL also alert | Supporting signal; does not replace ground truth |

Note that parameter binding **does not handle dynamic table or column identifiers**. Structural SQL parts require reviewed allowlists/mappings.

## 16. Open Redirect: Checking `Location` Within Team-Owned Origins

An endpoint like **GET /lab/continue?next=orders** may redirect to an internal route. If policy allows only routes within the same app, build controls around **route IDs** rather than redirecting to third-party sites.

### 16.1. Two Minimum Requests

~~~http
GET /lab/continue?next=orders HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]

~~~

Expected (per hypothetical contract): **302 Location: /lab/orders**.

~~~http
GET /lab/continue?next=unknown-lab-route HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]

~~~

Expected: **fallback `/lab/home`**, or 4xx per contract; **never redirect to an arbitrary caller-supplied destination**. On intentionally vulnerable lab targets, the owner may provide a **same-lab receiver** to observe deviations without contacting third-party hosts.

### 16.2. Factors to Compare

- Full **Location** header and absolute vs. relative URL form.
- HTTP status: 301, 302, 303, 307, 308 carry different semantics.
- Does an app router or reverse proxy rewrite the redirect?
- Does **URL normalization/percent-encoding** bypass policy?
- If the browser auto-follows, did it leave scope?

Never enable auto-follow redirects to unauthorized domains. A **Location pointing to an unexpected URL** may be evidence of a policy violation, yet you must confirm the real policy and reachable path under lab conditions.

## 17. Cookies, Security Headers, CORS, and CSRF

Repeater lets you inspect response headers such as **Set-Cookie, Cache-Control, Content-Security-Policy, X-Content-Type-Options**, and CORS headers. However, no header value alone proves a vulnerability without deployment context.

### 17.1. Session Cookies

~~~http
HTTP/1.1 200 OK
Set-Cookie: lab_session=[REDACTED]; Secure; HttpOnly; SameSite=Lax; Path=/
Cache-Control: no-store
Content-Type: application/json

{"subject":"user-a-lab"}
~~~

Record **cookie attributes** in reports while masking cookie values. **Secure, HttpOnly, and SameSite** serve distinct purposes; none replaces **server-side authorization**. If TLS terminates at a proxy, examine the end-to-end architecture before declaring cookie exposure.

### 17.2. CORS: Response Headers Do Not Override Browser Policy

Repeater can send an **Origin** header in the lab and observe **Access-Control-Allow-Origin** and **Access-Control-Allow-Credentials**. That alone does not prove another site can read user data: consider **browser enforcement, credential mode, preflight, allowed origins, response type, and auth state**. A raw Repeater request does not simulate browser CORS enforcement.

### 17.3. CSRF: Safe Testing on State-Changing Workflows

CSRF typically requires **browser/session context plus a state-changing operation**. Stripping a CSRF header in Repeater and getting 403 does not prove every route enforces CSRF protection. If deeper testing is needed, the owner must provide a **rollback-capable synthetic mutation**, quota, and cleanup. Never replay **real payment, password-change, email-sending, or delete POSTs**.

## 18. Forms, JSON, GraphQL, and Structured Requests

Repeater lets you edit HTTP bodies, yet the **application protocol** dictates valid structures. Sending JSON with the wrong `Content-Type` or invalid syntax fails at the parser **before business logic ever executes**.

### 18.1. JSON

~~~http
POST /lab/search HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]
Content-Type: application/json
Accept: application/json

{"filter":{"category":"blue team"},"pageSize":5}
~~~

Use this only when the lab owner confirms **POST /lab/search is a read-only query**. POST is not inherently read-only, and a badly designed GET can mutate state. Changing **category** differs from changing **filter/pageSize**: log exact variables and expected schemas per experiment.

### 18.2. Form-Urlencoded

~~~http
POST /lab/preferences/preview HTTP/1.1
Host: app.lab.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Bearer [REDACTED_TEST_TOKEN_A]

mode=compact&language=vi
~~~

Use only authorized **non-persisting preview** endpoints. In form encoding, `+` and percent-encoding behave differently than in JSON; compare **decoded application values** rather than raw strings.

### 18.3. GraphQL

GraphQL can multiplex many operations and fields through **POST /graphql**. Method and path alone cannot identify the business operation.

~~~json
{
  "operationName": "OrderSummary",
  "query": "query OrderSummary($id: ID!) { order(id: $id) { id status } }",
  "variables": {"id": "A1"}
}
~~~

This operation exists only in the hypothetical lab schema. When testing BOLA, keep the operation/schema fixed and use provisioned fixture IDs; do not run deep introspection, bulk field enumeration, or out-of-scope fields. Record **operation name, variables, actor, and expected response**.

### 18.4. WebSockets, gRPC, and Binary Streaming

A single HTTP request in Repeater never proves an entire **WebSocket session, gRPC binary frame, or streaming protocol** was checked. Pick a **protocol-appropriate client/harness** and dedicated contract; never stretch an HTTP 200 into conclusions about subsequent stream messages.

## 19. HTTP/2, Gateways, Caching, and Content Encoding

In HTTP/2, method, scheme, authority, and path use **pseudo-headers**; Repeater's editor may display a readable view. Never assume bytes on the wire match the displayed text identically. This lesson **does not test request smuggling, duplicate `Host` headers, Content-Length/Transfer-Encoding conflicts, or desync**, as those can affect other requests.

### 19.1. Caching Can Confound BOLA

~~~text
User A -> GET /lab/orders/A1 -> 200 A1
User B -> GET /lab/orders/A1 -> 200 A1

Possible roots:
  object authorization bug
  shared cache leaking object A1
  accidentally reused user A cookie/token
  an explicitly allowed sharing policy
~~~

If caused by caching, **the leak may still be severe**, yet the root cause differs from an object guard. Check **Cache-Control, Vary, request/response identity, cache-hit headers, and synthetic logs**; never disable live CDNs/caches to reproduce.

### 19.2. Compression and Dynamic Data

Responses may use gzip/br compression or differ in ETag, Last-Modified, or timestamps. When comparing responses, separate **decoded body from raw bytes** so Content-Length jitter is not mistaken for a leak. Compare **normalized JSON business fields, ownership, server state, and status codes**.

### 19.3. Trace IDs and Timestamps

Record **X-Request-ID/correlation IDs** if provided by the lab so owners can trace logs; never repurpose tokens as trace IDs. Log timestamps with **timezone**, build image, and fixture version to spot state drift.

## 20. Repeating Requests Can Create Real Side Effects

**Repeater does not guarantee idempotency.** A second Send click can insert duplicate records, send emails, trigger charges, reset passwords, lock accounts, or enqueue background jobs—especially on checkout or user-state endpoints.

### 20.1. Operation Matrix

| Operation Type | Replay in This Lesson? | Conditions |
|---|---|---|
| GET /lab/orders/A1 | Yes, if owner confirms read-only | Test account, synthetic object, quota |
| GET /lab/health | Only to check environment health | Never use as authz proof |
| POST /lab/search | Conditionally | Read-only contract, quota, and scope |
| POST /orders | Do not replay freely | Only in rollback-capable authorized sandbox |
| PUT /profile | Do not replay freely | Synthetic identity and owner approval |
| DELETE /accounts | Do not perform in this lesson | Use unit/integration harness |
| POST /payment, /send-email | Never against real dependencies | Fake sink, explicit sign-off |
| OAuth callback / one-time code | Never replay arbitrarily | IdP owner's test flow |

Some **GETs have side effects** due to flawed design; HTTP method is only a hint, never a substitute for verifying business contracts and state.

### 20.2. `Idempotency-Key` Does Not Grant Testing Authorization

An API may accept an **Idempotency-Key** to prevent duplicate orders/payments. Resending with the same key may return a cached response or error; that does not make it safe to probe on live systems. Never alter idempotency keys to force new side effects out of scope.

### 20.3. Immediate Stop Conditions

~~~text
STOP if:
  origin or tenant differs from approved scope
  non-synthetic user data unexpectedly appears
  test identity is locked or MFA/IdP risk appears
  repeated 5xx, latency spikes or 429 is observed
  unexpected database, queue, email or payment effect occurs
  approved request budget is exhausted
  a secret is inadvertently exposed in an exported artifact
~~~

When stopping, keep logs/evidence **within authorized boundaries**, alert the owner, and never "send one more time" while an incident could cause further impact.

## 21. Request Timing, State Transitions, and Unstable Results

Response latency fluctuates due to queues, caches, GC, rate limits, or networking. Never infer **time-based injection** from one slow response, nor assume validation works because one request was fast.

### 21.1. Measurements Require Controlled Conditions

If the lab owner permits a small number of sends:

~~~text
Baseline GET /lab/orders/A1:
  Request 1: 180 ms
  Request 2: 210 ms

Variant same business path:
  Request 1: 490 ms
  Request 2: 205 ms

Interpretation:
  Insufficient timing evidence.
  Check server load and state; do not declare vulnerability.
~~~

These are **hypothetical numbers**, not benchmarks. Small sample sizes, network jitter, and concurrency easily skew timing. Never escalate to **delay payloads, brute force, or high-volume timing probes** out of scope.

### 21.2. State Changes Between Requests

~~~text
T0: GET /lab/orders/A1  -> status=open
T1: another test marks A1 archived
T2: GET /lab/orders/A1  -> status=archived
~~~

Two differing responses **may both be valid**. To test policy, use resettable synthetic fixtures, log **fixture version/snapshot**, and ensure no concurrent tests mutate shared state. For eventually consistent backends, use owner-approved wait windows and observation hooks rather than spamming polls.

### 21.3. Rate Limits, WAFs, and Gateways

**429**, CAPTCHA, or 403 after multiple requests may come from a gateway/rate limiter rather than a resource guard. Log **request counts, rate-limit headers if present, trace IDs, and timestamps**; stop when quota ends. Never rotate IPs, tokens, or proxies to evade lab rate limits.

## 22. Comparing Requests/Responses: What Differences Matter?

Burp offers side-by-side views, history, or **Comparer** depending on version. Whatever tool you use, compare fields tied to the **hypothesis**, ignoring routine jitter like timestamps, request IDs, and transient headers.

### 22.1. BOLA Comparison Table

| Attribute | P2: B Reads B1 | N1: B Reads A1 | Meaning |
|---|---|---|---|
| Actor | user-b-lab | user-b-lab | Held constant |
| Method | GET | GET | Held constant |
| Path | /lab/orders/B1 | /lab/orders/A1 | Test variable is object ID |
| Auth valid | Yes | Yes | Proof required near test time |
| HTTP | 200 | 403 or 404 per policy | Still inspect body/state |
| Body owner | user-b-lab | No A data | Negative expectation |
| Build | lab-image-v1 | lab-image-v1 | Never compare two different deployments |

Passing means **no A1 data leaked** while proving B's session is valid. Apps need not always return 403: some policies return 404 to hide object existence; judge against the **contract**.

### 22.2. Normalizing Before/After

When diffing two JSON responses:

- Exclude or tag **requestId/timestamp** fields from business comparison.
- Keep **status code, business error code, subject, owner, tenant, and key fields**.
- Inspect **Set-Cookie, Cache-Control, Location** when testing those properties.
- Record **body content type and encoding**.
- Never lump a 200 login HTML response together with a 200 business JSON response.

Never alter raw evidence to match expectations; store originals **under protection** and derive **redacted/normalized** views for reporting.

### 22.3. A Differing Response Is Not Always a Vulnerability

An error body exposing an internal stack trace may warrant **information disclosure** review, yet classification depends on actual leaked content and exposure. A 500 is merely a **server error**, whereas a 200 leaking unauthorized data can be critical. Focus on the **violated security property**, not UI colors or byte-length diffs.

## 23. Writing an Auditable Finding

A strong report lets someone else **reproduce the check in an authorized environment**, showing both what was proved and what was not. Never write "hacked successfully" when the evidence is merely an unexpected response.

### 23.1. Finding Template

~~~yaml
# Hypothetical internal template, NOT a Burp native export.
finding:
  id: LAB-REP-017
  title: Potential cross-user order access
  status: NEEDS_VERIFICATION
  security_property: object_level_authorization
  affected_asset: orders_api
  scope: approved_isolated_staging
  source_commit: lab-source-v1
  deployed_image: lab-image-v1
  actors: [user-a-lab, user-b-lab]
  fixture: A1_owned_by_A
  request_variants:
    - A_positive_reads_A1
    - B_positive_reads_B1
    - B_negative_reads_A1
  observations:
    - redact_and_attach_http_evidence
  reproduction:
    require_valid_B_session: true
    require_same_build_and_fixture: true
  verification:
    pending: review_response_body_and_policy
    reviewer: assigned_appsec_owner
  cleanup: session_revocation_and_fixture_check
~~~

These **status/reviewer** fields are sample conventions. In your bug tracker or CVSS workflow, follow official taxonomy and **never assign a severity score** without assessing business impact.

### 23.2. Minimum Six Evidence Elements

1. **Permission/scope reference:** who authorized it, which target and operations.
2. **Source/target provenance:** exact app build, request timestamp, environment, tenant.
3. **Baseline:** authorized request and response matching the business fixture.
4. **Variant:** what changed, who sent it, what stayed constant.
5. **Observed difference:** status, headers, body fields, application state, and trace ID.
6. **Verification status:** what is confirmed, inconclusive, FP, and next steps.

For CORS/XSS/CSRF, state clearly that **Repeater verified only HTTP behavior**, not necessarily browser exploitability.

### 23.3. Raw Evidence vs. Shared Evidence

| Artifact | How to Handle |
|---|---|
| Raw requests/responses | If needed, restricted-access store with bounded retention |
| Tokens/cookies/CSRF/IdP assertions | Never share raw; redact before export |
| Repeater screenshots | Mask Authorization, cookies, and non-fixture data |
| Application logs | Only trace IDs and authorized request/fixture references |
| JSON bodies | Keep fields proving the hypothesis; strip PII/secrets |
| Normalized diffs | Annotate volatile fields and comparison method |
| Reproduction steps | Lab assets and authorized A/B users only |

If a secret leaked, blurring a screenshot is **insufficient** if project files, exports, or logs retain the raw value; execute **revoke/rotate and artifact retention** per policy.

## 24. Triaging False Positives and False Negatives

A **false positive** occurs when a hypothesis is flagged yet valid evidence **disproves it**. A **false negative** is a real flaw that a check ought to catch yet missed, after confirming **preconditions were met and the check actually ran**. Repeater serves manual verification and does not construct a full **confusion matrix** across every bug class.

### 24.1. Scenarios That Mislead Conclusions

| Situation | Proper Assessment | Why |
|---|---|---|
| Repeater sends B's request while keeping A's cookie | **INVALID_TEST** | Effective actor may still be A |
| Request N1 gets 403 due to expired CSRF | **INCONCLUSIVE_AUTHZ** | Never reached object-level guard |
| DAST flags XSS though marker is HTML-encoded | **FP candidate** | No browser execution |
| GET with odd query returns 500 | **NEEDS_VERIFICATION** | Root cause/impact unknown |
| B reads B1 fine, then B retrieves A1 with A's private data | **TP candidate** | Verify policy and data provenance |
| Repeater sees only 200 login page | **AUTH_SETUP_FAIL** | Business operation never tested |
| Operation prohibited from active testing | **NOT_TESTED** | Cannot count as negative |
| Scanner misses BOLA due to lacking A/B fixtures | **COVERAGE_GAP** | Missing business-logic test |
| B reads A1 because policy shares it with B | **FP candidate** | Document evidence of sharing policy |

**Not reproducible does not automatically equal false positive.** The token may have expired, fixtures changed, routes changed, builds differed, or a WAF blocked it. Record the reason, confidence, and owner for remaining investigation.

### 24.2. When a Finding Disappears After a Fix

Never close a finding merely because Repeater responds differently after a new deploy. Verify:

- Exact **source commit/image digest** deployed.
- Same test actors and roles/tenants.
- Same fixtures (or equivalent ground-truth fixtures).
- Baseline request still passes.
- Negative control still protects data.
- Alternate routes/operations sharing the vulnerable helper are fixed too.

A fix on a GET endpoint may miss PATCH, GraphQL resolvers, or mobile APIs. Maintain **affected paths and regression cases** per asset.

## 25. Root-Cause Map: Proxy, Application, or Business Policy?

When a response deviates from expectations, the cause could lie in **transport, gateway, session, handler, data, or policy**. Repeater captures a single request's behavior; pair it with logs and controlled tests to pinpoint the source.

~~~mermaid
flowchart TD
    A["Unexpected response"] --> B{"Right origin and TLS?"}
    B -->|No| X["NETWORK / SCOPE / PROXY ISSUE"]
    B -->|Yes| C{"Right actor and unexpired session?"}
    C -->|No| Y["AUTH SETUP ISSUE"]
    C -->|Yes| D{"Request reached right handler and fixture?"}
    D -->|No| Z["ROUTE / FIXTURE ISSUE"]
    D -->|Yes| E{"Policy and positive/negative controls exist?"}
    E -->|No| F["NEEDS VERIFICATION"]
    E -->|Yes| G["Review business response, state, and logs"]
    G --> H["Confirmed / disproved / inconclusive"]
~~~

### 25.1. Layering Response Errors

- **Network/TLS fail:** no HTTP response reaches from the app.
- **401:** needs authentication proof; error alone does not prove authz.
- **403:** could be guard, CSRF, WAF, or proxy.
- **404:** could be nonexistent route, nonexistent object, or object-hiding policy.
- **429:** rate limit/throttling; stop per quota.
- **5xx:** server/gateway error; does not confirm injection.
- **200:** inspect content type, object identity, response body, and side effects.

### 25.2. Log Correlation Without Escalating Privileges

To trace which handler processed a request, use **trace IDs and telemetry permitted by the lab owner**. Never open admin/debug endpoints or access live server logs without authorization. If instrumentation is missing, record the **limitation** and ask the owner to enable safe lab logging.

## 26. Turning Repeater Results into CI/CD Regression Tests

Repeater excels at **manual investigation**, yet a confirmed bug requires a **repeatable regression test** on future builds. Never commit Burp projects holding raw tokens to a repo or convert out-of-bounds manual clicks into automated jobs.

### 26.1. Translating a BOLA Finding into an API Test

~~~text
Given:
  Synthetic order A1 belongs to user A.
  Synthetic order B1 belongs to user B.

When:
  A reads A1 -> success and body owner A.
  B reads B1 -> success and body owner B.
  B reads A1 -> denied according to policy, no A data.

Then:
  All positive controls must still work.
  Negative control must not leak object A1 fields.
  Test must run with correctly issued B test session.
~~~

This is a **business test specification**, not a runnable script. For CI, the team picks an **API test framework**, test IdP/token provider, isolated DB, fixtures, and concrete assertions. A 401 from an expired session is a **setup failure**, never a passing negative BOLA test.

### 26.2. Division of Responsibilities Across Tools

| Stage | Tool | Responsibility |
|---|---|---|
| Early source detection | Semgrep | Rules and matching code patterns |
| Deep source→sink analysis | CodeQL | Dataflow with accurate queries/databases/models |
| Controlled manual HTTP check | Burp Repeater | Experiments with baseline, actor, response evidence |
| Lab DAST automation | OWASP ZAP where fitting | Approved scans, authenticated coverage, diagnostics |
| Authorization regression | API integration tests | Positive/negative actor–object–tenant assertions |
| CI gate | Trusted evaluator | Aggregates scan health, findings, and required coverage |

**Never** make CI replay raw Repeater requests holding production credentials. Use **short-lived test account tokens**, least privilege, secret-free logs, the right environment, quotas, and cleanup. High-side-effect checks belong in **unit/mock tests** rather than active HTTP scans.

### 26.3. Illustrative Gating Rules

~~~yaml
# Policy pseudocode; NOT an executable Burp/ZAP/CI schema.
security_gate:
  required:
    source_revision_verified: true
    static_scan_health: true
    test_identity_setup: true
    business_api_coverage: true
    synthetic_state_cleanup: true
  findings:
    confirmed_blockers: 0
    important_pending_findings: reviewed_by_owner
  on_failure:
    invalid_auth: HOLD
    missing_report: HOLD
    wrong_target: ABORT
    confirmed_vulnerability: BLOCK
~~~

A report showing **0 alerts** from a tool that never hit the right target cannot PASS. Repeater findings normally require a reviewer; once confirmed, convert them into **issues and automated regressions** instead of empty check-box jobs lacking assertions.

## 27. Case Study: User B Reads User A's Order

### 27.1. Hypothetical Business Contract

The lab app defines:

- **Tenant-a:** user A owns A1, user B owns B1; the two users do not share orders.
- **Tenant-b:** user C owns C1.
- `GET /lab/orders/{id}` returns data only when the principal is permitted to view the object.
- When unauthorized, the API returns **403 or 404** per policy, disclosing no private fields.
- All test accounts and orders come from synthetic fixtures.

### 27.2. Capturing the Request as A

Browser A opens order A1; HTTP history shows:

~~~http
GET /lab/orders/A1 HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]
Accept: application/json

~~~

Repeater replays it and receives:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"A1","owner":"user-a-lab","amount":125}
~~~

**P1 PASS:** A reads A1, matching the business fixture.

### 27.3. Proving Session B

Switch to test session B created through a valid login flow. Repeater sends **GET /lab/orders/B1** with B's complete auth context; the response returns object B1 owned by B. **P2 PASS**. If `/lab/me` is available, confirm subject B, tenant-a, and valid token expiry too.

### 27.4. Negative Control: B Reads A1

In B's valid request, change **solely the path object ID B1 → A1**, targeting the exact same origin/build/fixture, explicitly approved by the lab owner. Suppose the response is:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"A1","owner":"user-a-lab","amount":125}
~~~

Given A1 is not shared, a body containing **private order A1** is evidence of a **candidate BOLA**. Before marking confirmed:

1. Prove B's token is not an admin/support role.
2. Check whether any sharing/authorization exception applies to A1.
3. Verify no cookie mix-up or cached A response occurred.
4. Check synthetic app logs/trace ID to confirm the effective principal.
5. Obtain owner/reviewer confirmation of the violation.

Once verified, fix the **ownership/tenant policy**—not merely the HTTP status. Retest **A reads A1**, **B reads B1**, and **B denied A1** so overly broad fixes don't break legitimate functionality.

### 27.5. A Common False-Assurance Pitfall

Suppose B reading A1 returns **403**, yet immediately afterward B reading B1 also returns **403** and `/lab/me` returns **401**. B lacked a **valid session**, so the negative request never reached object authorization. Do not record **BOLA fixed**; repair the test session, retest within quota, and report the setup state.

### 27.6. Evidence and Conclusion

~~~text
Finding: LAB-BOLA-01 (fictional lab)
Actor: user-b-lab, valid session evidenced by B1 read
Object: A1 owned by user-a-lab
Policy: B cannot read A1
Observation: 200 with A1 private JSON fields
Controls: A reads A1, B reads B1, B cannot use admin role
Potential confounders: cache and sharing reviewed
Disposition: CONFIRMED only after owner verifies all context
Remediation: enforce per-object/tenant authorization
Regression: A1/A, B1/B positives + A1/B negative
~~~

If SAST also flags a missing guard, link both observations under one **root cause**; never count a single flaw as two vulnerabilities merely because Burp and CodeQL surfaced it separately.

## 28. Practice Exercise: Controlled Request-Response Verification

### 28.1. Given Inputs

A hypothetical **Orders API** lab runs on an isolated network and provides:

~~~text
Approved origin: https://app.lab.example.test
Actors:
  user-a-lab (tenant-a)
  user-b-lab (tenant-a)
  user-c-lab (tenant-b)

Allowed GET operations:
  /lab/me
  /lab/orders/A1
  /lab/orders/B1
  /lab/orders/C1
  /lab/search?category=blue%20team
  /lab/continue?next=orders

Data:
  A1 belongs to A; B1 belongs to B; C1 belongs to C.

Policy:
  No cross-user/cross-tenant private reads.
  Redirects only to server-defined local routes.
  Search input follows documented schema.
~~~

The hostname is **illustrative, not a live URL to probe**. Perform live steps only on an **owner-provisioned real lab** with confirmed accounts, fixtures, and quotas. Without a lab environment, perform **paper-based analysis of the sample requests/responses** without sending network traffic.

### 28.2. Task A — Preflight Checklist

Learners document:

| Attribute | Must Specify |
|---|---|
| Owner/scope | App, allowed host, methods, paths, test identities |
| Environment | Build/commit, synthetic DB, IdP/SSO dependencies if any |
| Session | Test login method, lifetime, logout/revocation method |
| Request budget | Max requests, rate, window, and stop conditions |
| Safety | Which side-effect routes are prohibited? |
| Artifact policy | Can raw traces be saved? Who has access? |
| Cleanup | Reconciling fixtures, test accounts, logs, and sessions afterward |

Before sending any request, explain **why the origin and operation lie within scope**. Without authorization evidence → **stop**.

### 28.3. Task B — Capture and Send Baseline

1. Open the lab app through the browser proxy.
2. Sign in as user A via the official flow.
3. Locate **GET /lab/orders/A1** in Proxy HTTP history.
4. Click **Send to Repeater**.
5. Verify method, path, headers, destination, and session.
6. Send once; verify **200 JSON synthetic object A1 owned by A**.
7. Record status, body fields, trace ID, and timestamp; **never save raw tokens** in reports.

If the response is a login page, 401, or error body, record **AUTH/SETUP FAIL** and investigate before testing variants.

### 28.4. Task C — Test Object Authorization

- User B signs in via an **isolated session**.
- Positive: B reads B1 and receives exact B1 JSON.
- Negative: B reads A1 in the same allowed environment/fixture.
- Evaluate **status, content type, body, ownership, cache headers**.
- Try cross-tenant C → A1 **only if owner-approved**.
- Without proof B is authenticated, never score the negative control.

**Deliverable:** actor–object matrix, two redacted request/response control pairs, and verdict **Confirmed/Disproved/Inconclusive** with rationale.

### 28.5. Task D — Input Validation

For **GET /lab/search?category=blue%20team**:

1. Run the valid baseline category.
2. Substitute another **fixture-supported synthetic category**.
3. Substitute a **schema-valid nonexistent value**.
4. Check responses against contract: matching records or empty list.
5. If a marker echoes, record **reflection**, never auto-label XSS.

Never send destructive payloads or scan DBs out of scope. If 5xx occurs, halt and check authorized logs rather than inferring SQLi.

### 28.6. Task E — Redirect Policy

Send only **next=orders** and **next=unknown-lab-route** per contract. Compare **302/Location**, verify redirects never leave the authorized origin, and never follow redirects to external domains. Record target policy, observed behavior, and **PASS/NEEDS REVIEW**.

### 28.7. Task F — Misconfigured Setup Triage

Owner supplies simulated responses:

~~~text
S1: 200 HTML login page for protected API
S2: 403 on B reads A1; 401 on /lab/me
S3: 500 after a long search value
S4: 200 on B reads A1, but A/B credentials accidentally mixed
S5: 200 on B reads A1 and app logs prove B session, no sharing policy
S6: 429 from rate limiter after request budget reached
~~~

Classify each:

| Case | Proper Classification | Why? |
|---|---|---|
| S1 | AUTH_SETUP_FAIL | 200 does not equal business success |
| S2 | INCONCLUSIVE_AUTHZ | B's session expired |
| S3 | NEEDS_VERIFICATION | 500 is not proof of SQLi |
| S4 | INVALID_TEST | Inconsistent actor/context |
| S5 | TP candidate, needs owner verify | Business data violates policy under valid B session |
| S6 | RATE_LIMIT/STOP | Never evade quota to keep probing |

### 28.8. Task G — Write Finding and Regression Plan

Submit a finding containing: **scope, title, hypothesis, affected actor/object, build, baseline, variant, observed response, policy, verification status, sanitization/redaction, reviewer, and remediation/regression**. Mark "confirmed" only with full proof; otherwise state missing evidence and who owns collecting it.

### 28.9. Lab Acceptance Rubric

| Criterion | Passes When |
|---|---|
| Scope | Owner, allowed origins/routes/identities clearly stated |
| Baseline | Valid business positive control exists |
| Design | Each experiment alters one deliberate variable |
| Auth | Right test actor/tenant and unexpired session |
| Response | Evaluated status, headers, body, and state |
| BOLA | Clear A/B matrix, policy, and fixtures |
| Input/redirect | No XSS/SQLi/open-redirect claims from one HTTP status |
| Safety | Zero out-of-scope side effects; quotas and stop conditions honored |
| Evidence | Requests/responses have provenance; tokens/cookies redacted |
| Triage | TP/FP/Inconclusive/Setup failure kept distinct |
| CI | Confirmed findings include regression test proposals |
| Cleanup | Logged out/revoked and synthetic state reconciled post-test |

## 29. Self-Assessment Questions

**Q1.** How does Burp Repeater differ from HTTP history and Intruder?

**Q2.** Why is written authorization needed before clicking Send in Repeater?

**Q3.** True or false: a GET request is always safe to resend repeatedly.

**Q4.** What is the logical sequence from Proxy to Repeater and verifying a hypothesis?

**Q5.** Why must the baseline request be a business operation rather than any page returning status 200?

**Q6.** What evidence does a valid baseline require?

**Q7.** What problem does changing "one variable at a time" prevent?

**Q8.** When comparing users A and B, should you edit only the Bearer token while keeping A's cookie?

**Q9.** B reads A1 and gets 401. Does that prove object authorization works?

**Q10.** B reads B1 validly, and B reads A1 returning A's private JSON. What else must be checked before marking confirmed?

**Q11.** Is an easily guessable ID automatically IDOR?

**Q12.** Does a marker echoed in an HTML response prove XSS execution?

**Q13.** Does a 500 response after unusual input prove SQL injection?

**Q14.** For open redirects, which fields must be compared?

**Q15.** Why must you never use an external website as a receiver in the lab?

**Q16.** Does Repeater simulate all browser CORS/SameSite behaviors?

**Q17.** Why can a CSRF 403 be mistaken for an authorization guard?

**Q18.** How does changing one JSON query value differ from altering the entire schema/body?

**Q19.** When sending GraphQL, why record `operationName` and `variables`?

**Q20.** Does an HTTP/2 request displayed like HTTP/1.1 mean the bytes on the wire are identical?

**Q21.** What other causes besides a BOLA handler bug could let B read A1?

**Q22.** Should you infer injection from a single slower-than-normal request?

**Q23.** How should a **429** be handled?

**Q24.** Which evidence fields must be redacted when exporting requests/responses?

**Q25.** How do false positive, not reproducible, and setup failure differ?

**Q26.** Why shouldn't a Burp finding and a CodeQL finding sharing the same root cause count as two separate vulnerabilities?

**Q27.** What kind of regression test should a Repeater-confirmed bug become?

**Q28.** How should an expired SSO/MFA token be handled?

**Q29.** Why can't a 200 `index.html` response prove API authorization?

**Q30.** What are the mandatory prerequisites before concluding a Repeater test succeeded?

### Suggested Answers

1. HTTP history observes passively, Repeater resends manually edited requests, and Intruder repeats input sets requiring separate scope and quotas.
2. Send emits live HTTP traffic that can write data, impact systems, or hit out-of-scope targets.
3. False. Buggy GETs can cause side effects, and repeated requests add load.
4. Confirm scope → browser/Proxy capture → Send to Repeater → baseline → single-variable variant → compare controls → record evidence.
5. A 200 login/static page does not prove a protected API ran its business path.
6. Valid auth/subject, right business fixture, right origin/build, reproducible response, no unexpected side effects.
7. Prevents ambiguity over which factor actually changed the response.
8. No. Use actor B's consistent auth context, including cookies/CSRF if required by contract.
9. No. The token may simply be expired or unauthenticated.
10. Check sharing policy, B's role, tokens/cookies, caching, body ownership, and synthetic logs.
11. No. A flaw exists only when object-level authorization policy is violated.
12. No. Reflection differs from browser execution; verify context and obtain authorized lab browser proof.
13. No. A 500 can come from parsers, validation, DB/network issues, or unrelated bugs.
14. HTTP status, `Location`, scheme/host/path, allowlist policy, normalization, and redirect behavior.
15. It can leave scope, leak data, or impact third parties.
16. No. Repeater is an HTTP client and does not enforce browser security policies.
17. The request was rejected at the CSRF/session layer before reaching the object-level guard.
18. It can hit different parsers/validators/handlers, making it hard to isolate the variable.
19. Because one GraphQL URL multiplexes many operations with distinct object/field semantics.
20. No. HTTP/2 uses pseudo-headers, framing, and distinct protocol mechanics.
21. Shared cache leaks, mixed-up actor contexts, or intentional sharing policies; check the root cause.
22. No. Timing variation needs controlled baselines and sample sizes; never run out-of-scope delay probes.
23. Stop and honor quotas; log status/time without rotating tokens or IPs to evade rate limits.
24. `Authorization`, `Cookie`, `Set-Cookie`, API keys, CSRF/refresh tokens, SSO assertions, and non-fixture private data.
25. FP has disproving evidence; not reproducible is unresolved; setup failure means the test itself was invalid.
26. One root cause surfaced through multiple observations; keep all affected paths/assets and verify before deduping.
27. API integration tests asserting positive/negative actor–object–tenant rules against the right fixtures and build.
28. Re-establish a **test** session via the approved flow; never bypass MFA or forge tokens.
29. Because HTML/content type does not prove a protected API returned business data.
30. Scope/authorization, valid baseline, controlled variant, expected policy, response/body/state evidence, reviewer, redaction, and cleanup.

## 30. Pre-Conclusion Checklist and Summary

### 30.1. Repeater Operator Checklist

| Condition | Check Off Only When |
|---|---|
| **Testing permission** | Owner, approved hosts, methods, and operations confirmed |
| **Target** | Scheme/host/port, environment, and build match scope |
| **Data** | Exclusively synthetic fixtures with known ownership |
| **Test identity** | Right actor/tenant/role, valid token, no MFA bypass |
| **Positive control** | Valid business request returns expected object/contract |
| **Hypothesis** | Security property and expected negative behavior defined |
| **Single variable** | Difference between two requests can be cleanly isolated |
| **Body/headers** | Right Content-Type, Accept, auth, encoding, and CSRF if needed |
| **HTTP response** | Status, Location, Set-Cookie, Content-Type, and body inspected |
| **Business response** | Owner/tenant/fields and application state checked |
| **Protocol** | HTTP/2 editor view not confused with wire framing or browser policy |
| **Side effects** | No out-of-scope mutations; quota and stop conditions respected |
| **Cache/gateway** | Auth state, WAF, caching, and redirects considered where relevant |
| **Triage** | TP/FP/inconclusive/setup failure/not tested kept distinct |
| **Evidence** | Source revision, request ID/time/fixture captured; secrets redacted |
| **Reviewer** | Verified facts and remaining gaps assigned an owner |
| **Remediation** | Confirmed issues have fixes and regression tests per affected path |
| **Cleanup** | Test records, sessions, queues/log retention handled |

### 30.2. Decision Flow

~~~mermaid
flowchart TD
    A["Request needs checking?"] --> B{"Scope and safety permit?"}
    B -->|No| X["Do not send; mark NOT_TESTED"]
    B -->|Yes| C["Send baseline and verify session/business"]
    C --> D{"Baseline passes?"}
    D -->|No| Y["SETUP_FAILURE; fix test conditions"]
    D -->|Yes| E["Change one variable, send within quota"]
    E --> F["Read status + headers + body + state"]
    F --> G{"Sufficient policy/identity/fixture proof?"}
    G -->|No| H["INCONCLUSIVE / NEEDS_VERIFICATION"]
    G -->|Yes| I["Reviewer classifies TP or FP"]
    I --> J["Redact evidence, cleanup, regression plan"]
~~~

### 30.3. Concise Result Summary Template

~~~text
Lab: approved orders staging
Request: GET /lab/orders/A1
Baseline: A reads A1 -> business PASS
Control: B reads B1 -> business PASS
Variant: B reads A1 -> observed private A1 fields
Context: B token valid, correct tenant/role, same build
Other causes: sharing policy and shared cache reviewed
Disposition: confirmed only with owner/reviewer agreement
Safety: quota respected; no state-changing operations
Evidence: request/response redacted; synthetic data only
Next: enforce per-object authorization + CI regression A/B
~~~

### 30.4. Conclusion

**Burp Suite Repeater** helps DAST testers **verify requests and responses through controlled experimentation**: capture a clean request in Proxy, replay a baseline, alter one deliberate factor, compare against **policy and control data**, and record thorough evidence without exposing tokens or user data.

Repeater **never confirms a vulnerability from an HTTP 200, 403, or 500 alone**. Sound conclusions separate **expired sessions, CSRF errors, WAFs, caches, business authorization, input validation, and protocol behavior**. In particular, BOLA/IDOR checks require **actor–object–tenant fixtures**, a positive control proving valid session state, and a negative control matching defined policy.

Within the **DEVSECOPS_SAST_DAST** module, Repeater adds **runtime evidence** alongside Semgrep and CodeQL at the SAST layer, while OWASP ZAP and integration/API tests run periodic checks on authorized staging. Converting verified findings into **CI/CD regression tests**, keeping scan-health gates independent, and transparently triaging false positives reduces recurrence risk. **Scope limits, request budgets, stop conditions, and cleanup** are inseparable parts of safe, trustworthy verification.
