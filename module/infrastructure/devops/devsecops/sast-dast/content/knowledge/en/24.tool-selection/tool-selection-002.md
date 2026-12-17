# Evaluating Data Analysis, Authentication, and Endpoint Coverage Capabilities

When selecting a security testing tool, the question is not merely **“Does it detect SQL injection, XSS, or misconfigurations?”**. One tool may identify source-code dataflows well yet have no visibility into the running application; another may analyze HTTP requests/responses in detail yet scan only the login page because sessions were never configured; another may import an entire OpenAPI spec yet have no proof that it **successfully sent requests with the proper role, tenant, and business state**.

Therefore, when evaluating **Semgrep, CodeQL, OWASP ZAP**, or any SAST/DAST tool, three related yet distinct capability groups must be examined:

1. **Data analysis:** how well does the tool understand **data sources, transformations, dangerous usages, payload types, responses, and evidence**?
2. **Authentication and state continuity:** can the tool establish, recognize, and refresh **sessions/tokens/identities**, and scan the authorized parts of the application?
3. **Endpoint coverage:** how many **routes × methods × roles × states × data formats** in scope were genuinely reached and tested, rather than merely appearing in a URL list?

This lesson belongs to the **Tool Selection** chapter of the **DEVSECOPS_SAST_DAST** module. Per module objectives, learners need to distinguish **SAST** (Semgrep, CodeQL) from **DAST** (ZAP), select techniques for detecting vulnerabilities in both source code and running applications, read and verify results, handle false positives, and integrate checks into CI/CD. The lesson provides an evaluation framework, lab design, scoring matrix, practical proof-of-capability process, and auditable decision-making; it does not treat a static comparison table as sufficient for purchasing or deploying a tool.

**Learning objectives:** After this lesson, you can identify the data formats and protocols a tool truly understands; distinguish SAST dataflow from DAST payload/response analysis; design multi-role/tenant authentication tests; build an endpoint inventory and measure real coverage with clear denominators; classify **discovered, imported, exercised, and validated**; run a proof-of-concept (PoC) with ground truth; evaluate bias, performance, and data governance; and integrate suitable tools into CI/CD quality gates.

> **Safety scope:** Test only in authorized repositories, applications, accounts, and environments; use synthetic data, A/B roles/tenants, and test endpoints. Do not brute-force logins, enumerate real customer IDs, scan production or out-of-allowlist systems, or store real tokens in reports. Active DAST requires approval covering paths, request rates, impact, and rollback.

## 1. Distinguishing tools by the layer of information they observe

~~~mermaid
flowchart LR
    SRC["Source code / build / dependencies"] --> SAST["SAST Semgrep / CodeQL"]
    SAST --> STATIC["Patterns, dataflow, taint, unsafe APIs"]
    RUNTIME["App + gateway + DB + identity provider"] --> DAST["DAST ZAP / scripted security tests"]
    DAST --> DYNAMIC["Requests, responses, session state, side effects"]
    STATIC --> TRIAGE["Unified triage + coverage + risk"]
    DYNAMIC --> TRIAGE
    TRIAGE --> CI["CI/CD quality gate + remediation"]
~~~

| Question | SAST-style (Semgrep / CodeQL) | DAST-style (ZAP) |
|---|---|---|
| Where does the source receive input? | Analyzes source definitions/dataflow per rules/queries | Observes parameters/fields in requests passing through proxy |
| Does input reach SQL/HTML/HTTP client sinks? | Can model source→sink and guards | Can test behavior, cannot see full code paths |
| Does the app enforce role/tenant guards properly? | Can find patterns/missing checks, hard to grasp full business policy | Can verify with identity and resource fixtures |
| Are cookies/headers returned in production-like HTTP? | Can read code/config, may miss edge behavior | Observes final responses at the scanned target |
| Do auth sessions expire and re-login? | Not a runtime function of SAST | Requires ZAP Context/auth verification/session management |
| Are there hidden admin-only routes? | Depends on source/inventory analysis | Requires crawler/import and proper identity |
| Source file coverage? | Can measure supported scanned files/queries | No direct equivalent |
| Route-method-role coverage? | Can inventory from code but cannot prove runtime testing | Measured from traffic and evidenced test results |
| False positives from business flows? | Needs source review/test scenario | Needs fixtures, oracles, and side-effect checks |

**Do not force a tool to do work outside its design.** SAST has no “login session” in the way an HTTP scanner does; DAST does not inherently possess whole-program dataflow. A sound tool selection decision is usually **a combination with clear responsibilities**, not a single product marketed as “complete protection.”

## 2. Defining three evaluation dimensions to avoid flawed comparisons

### 2.1. Data analysis capability

In SAST, “data” is typically **values flowing through the program**: HTTP inputs, deserialized objects, DB rows, messages, transformed variables, and sinks. In DAST, “data” is typically **HTTP messages, payload formats, response bodies/headers, DOM state, status codes, and out-of-band interaction signals**. In both, you must know whether the tool truly **understands semantics** or merely matches character strings.

### 2.2. Authentication capability

This is the ability to **reach a valid logged-in state and maintain it** across authorized requests. Distinguish:

- **Login success:** a single successful authentication.
- **Session continuity:** subsequent requests still belong to the right user.
- **Auth verification:** the tool recognizes when it is logged out, a token has expired, or the role is wrong.
- **Re-authentication/refresh:** the tool or harness refreshes properly via the permitted flow.
- **Role/tenant switching:** isolating A/B state without mixing cookies/tokens.
- **Authorization testing:** the application properly denies unauthorized actions; **never inferred merely from the scanner being logged in**.

### 2.3. Endpoint coverage

An **endpoint** is not just a URL string. An API may expose:

~~~text
GET    /api/v1/invoices/{id}
POST   /api/v1/invoices
PATCH  /api/v1/invoices/{id}
DELETE /api/v1/invoices/{id}
~~~

These are four distinct **route-method operations**. Visiting a GET does not prove PATCH/DELETE or editor/admin permissions were tested. For GraphQL, many operations traverse **a single URL** with different selection sets/resolvers; for WebSocket, the handshake does not cover messages.

### 2.4. Three levels of “capable”

| Capability level | Meaning | Required evidence |
|---|---|---|
| **Documented** | Vendor/docs state the tool supports it | Exact version/add-on/license |
| **Configured** | Feature, scope, authentication, and job configured | Config commit, test run ID |
| **Verified in target** | Feature works on the specific app and role | Sanitized traffic, assertions, reports, logs |

**Do not award full points just because documentation says “supports OAuth” or “supports OpenAPI.”** Check whether the exact flow, provider, add-on, browser, and current policy fit the application.

## 3. Input requirements framework before scoring tools

Without written objectives, two teams can score oppositely and both sound reasonable: a Java API team prioritizes dataflow and OAuth; a frontend SPA team prioritizes browser crawling and DOM.

**Sample requirements table:**

| Group | Input question | Example |
|---|---|---|
| Architecture | Monolith, microservices, SPA, API-first, event-driven? | Spring API + Vue SPA |
| Languages | Java/Kotlin, JS/TS, Python, Go, and versions? | Java 21, TypeScript |
| Deployment | Gateway, service mesh, WAF, CDN, preview/staging? | Kubernetes staging |
| Identity | Cookie/session, OAuth/OIDC, API key, mTLS, MFA? | OIDC + bearer JWT |
| Data | JSON, form, XML, file, GraphQL, protobuf? | JSON + multipart |
| Surface | REST endpoints, jobs, admin routes, WebSocket? | 18 route-method operations |
| Impact | PII, payment, tenant isolation, secrets? | Invoices with tenant data |
| Volume | Number of repos, PRs/day, target size, scan budget? | 20 PRs/day |
| Mode | Passive, active, manual, API import? | Passive PR, active staging |
| Permissions | Allowed to mutate state, send callbacks? | Fixture writes only |
| Compliance | Report storage location, SSO, audit, retention? | Internal artifact store |
| Budget | Licenses, runners, cloud, operations? | Per project budget |

The output must distinguish **must-have requirements** from **nice-to-have requirements**, not just list tools.

### 3.1. Hard gates before weighted scoring

Example mandatory policies:

- The tool runs in the approved CI environment or operating model.
- Does not force sending source code/PII/tokens to unapproved external services.
- Supports critical languages or protocols **at the exact version in use**.
- Provides safe ways to bound scope and credentials.
- Produces artifacts/evidence sufficient for review, not just summary counts.
- Provides scanner-health signals to distinguish **0 alerts** from a **failed scan**.
- Has an operational owner, patch/update process, and reviewed exclusion policy.
- If the DAST target includes write operations, has a test-data, guard, and rollback plan.

A tool **violating a hard gate must not be “compensated”** with a nicer UI or more rules.

## 4. Data analysis in SAST: source, propagation, sanitizer, sink

Imagine an API receiving **`orderCode`** from a query parameter:

~~~mermaid
flowchart LR
    INPUT["HTTP query code"] --> CTRL["Controller"]
    CTRL --> SERVICE["Service normalize"]
    SERVICE --> SQL["Dynamic SQL string"]
    SERVICE --> SAFE["PreparedStatement bind value"]
    SQL --> BAD["Potential SQL injection"]
    SAFE --> OK["Value treated as data"]
~~~

A SAST rule can look for raw SQL concatenation, but accuracy depends on modeling:

- **Sources:** request params, body, headers, uploads, message queues, DB-persisted untrusted data.
- **Propagation:** assignments, concatenation, object fields, helper return values, collections/maps.
- **Sanitizers/barriers:** parameter binding for SQL values, context-aware encoding for HTML, URL destination allowlists for SSRF when properly modeled.
- **Sinks:** SQL execution, command execution, dynamic template rendering, filesystem paths, HTTP clients, deserialization.
- **Context:** permissions, feature flags, branch conditions, build/deployment reachability.

**Do not label every function named `validate()` as a sanitizer.** Regex validation of an order code may be useful for domain logic without replacing parameterization.

### 4.1. Semgrep: pattern matching and taint mode

Semgrep supports pattern-based rules; **taint mode** uses specifications such as **`pattern-sources`**, **`pattern-propagators`**, **`pattern-sanitizers`**, and **`pattern-sinks`** depending on the rule. A syntactic rule can be fast and useful yet miss wrappers/custom APIs; taint mode can find deeper flows, though it also depends on data and modeling.

Conceptual flaw example:

~~~java
String code = request.getParameter("code");

String unsafeSql =
    "SELECT id FROM orders WHERE code = '" + code + "'";

jdbcTemplate.queryForList(unsafeSql);
~~~

Safe version with value binding:

~~~java
String sql = "SELECT id FROM orders WHERE code = ?";

jdbcTemplate.queryForList(sql, Long.class, code);
~~~

**How to evaluate Semgrep:** do not just count SQLi findings—check whether the rule flags `unsafeSql`, avoids **false positives** on bound cases, misses query flows through helpers, and passes rule tests when modifying custom sources/sinks.

### 4.2. CodeQL: dataflow, taint, and path queries

CodeQL provides language-specific dataflow/taint libraries; for Java/Kotlin, it supports local/global flows, sources, sinks, and **path queries**. A path shows reviewers:

~~~text
HTTP request parameter
  -> controller.search(code)
  -> service.find(code)
  -> query string concatenation
  -> SQL execution sink
~~~

**A path is not runtime proof.** It is a statically possible path under the model; guards, wrappers, builds, and reachability must be checked. Global flow can be less precise or more resource-intensive than local flow; trading precision against performance is a deliberate choice.

### 4.3. Comparing source analysis capability on the same fixture

| Criterion | Test with Semgrep | Test with CodeQL |
|---|---|---|
| Recognize HTTP sources | Pattern/taint source per ruleset | Flow source in query library |
| Follow helper methods | Depends on version/mode/rule models | Query/dataflow library per language |
| Show source→sink path | Depends on rule/config/output | Available in path-problem queries |
| Understand custom sanitizers | Must model/test | Must model/test barrier/sanitizer |
| Identify test-only code | Depends on path exclusions and review | Depends on database/extraction and review |
| Find all business authz | Not by default | Not by default |
| Analyze final HTTP response | Not directly | Not directly |
| CI/SARIF integration | Report export depends on edition/flow | SARIF supported via CodeQL CLI/platform |

**Do not conclude “tool A is always stronger than tool B” from this table.** Test on the relevant source language/framework and fixtures, because rulesets, versions, editions, and configurations determine real capability.

## 5. Data analysis in DAST: input locations and response signals

With ZAP, input data passes through the HTTP(S) proxy or request generator. Evaluate whether the tool recognizes and sends payloads into these locations:

| Data location | Example | What to check |
|---|---|---|
| Path parameter | `/orders/{id}` | Encoding, path normalization, owner |
| Query string | `?search=...&page=...` | Repeated params, types, encoding |
| Form URL-encoded | `username`, `password`, `csrfToken` | Session, hidden fields, anti-CSRF |
| JSON body | nested objects, arrays, boolean, null | Payload mutation and schema awareness |
| XML body | attributes, text, namespaces | Parser behavior, XXE protections |
| Multipart | `file`, `filename`, extra fields | Size, type, upload state |
| HTTP headers | `Origin`, `Referer`, `X-Forwarded-For` | Proxy trust, auth headers, cache |
| Cookies | `session`, `SameSite`, `HttpOnly`, `Secure` | Browser behavior and session |
| Response status/headers | `401`/`403`/`404`, CSP, CORS | Gateway and app differences |
| Response JSON/HTML | error, PII, reflective marker | Context-sensitive evidence |
| Redirect Location | external domain, token | Redirect safety, scope |
| WebSocket message | event payload after handshake | Add-on/protocol support |
| GraphQL operation | variables, resolver arguments | Schema/query/field semantics |
| Async callback | webhook or OAST sink | Source attribution and allowlist |

Do not just ask “does it have a JSON parser?”—send **nested JSON/arrays** to the actual endpoint and observe the authorized request processing, response, and impact. A passive alert may spot a **cookie missing `Secure`**, yet fail to prove **BOLA** without two different-tenant accounts.

### 5.1. Defining data understanding across three levels

1. **Capture:** can it observe/record requests/responses or source code locations?
2. **Parse and model:** can it identify fields, types, nested structures, and propagation?
3. **Security assertion:** can it verify expected vs. observed outcomes and side effects against policy?

A tool that merely captures raw bytes has not reached level 3. For BOLA, assertions must inspect data belonging to tenant A/B and actual permissions, not just status codes.

### 5.2. Combining DAST with integration security tests

DAST is often effective for finding header/cookie/information disclosure issues and certain runtime injection patterns. Cases involving **object-level authorization, transaction consistency, and business state** require explicit oracles, often better suited to **JUnit/Postman/Newman/REST-assured/Playwright** than a passive ZAP rule. When choosing tools, evaluate **integration with test harnesses** rather than forcing every security check into a ZAP alert.

## 6. Format and protocol support: not equivalent to default scannability

| Surface | Test question | Semgrep/CodeQL | ZAP and extensions |
|---|---|---|---|
| REST/JSON | Taint from body fields and HTTP statuses | Framework and sink models | Proxy/parser, OpenAPI import, scanner |
| HTML/Form | DOM context, CSRF fields, cookies | Template/API sinks | Traditional spider, browser-based auth |
| SPA/JS | Client routes, DOM XSS, token handling | JS/TS static rules | Browser/AJAX/Client Spider and add-ons |
| GraphQL | Queries/mutations, variable/resolver fields | Server/client code flows | GraphQL import/schema support; test operations |
| XML/SOAP | XML parser, XXE, namespaces | Parser config/data flows | HTTP/XML parsing and tests when supported |
| Multipart/upload | File name/path/content validation | Upload handler flows | HTTP request capture/mutation per capability |
| WebSocket | Message authorization after upgrade | Handler code paths | WebSocket add-on/capture supported per version |
| gRPC/protobuf | Service/method/schema, trailer status | Server handler code analysis | Needs dedicated add-on/tool and protocol-aware tests |
| SSE/streaming | Long-running responses | Runtime code paths | Traditional spider insufficient |
| Async queue | Worker reads messages | SAST in worker | DAST supplemented by queue fixture/harness |
| OAuth/OIDC | Code verifier, redirect, token validation | SDK/config patterns | Session/auth setup, identity stub/browser |
| Mobile native | Local storage, certificate pinning, backend API | App source if supported | Proxy limited by TLS pinning, traffic |
| API behind mTLS | Certificate exchange | Config/code review | Scanner needs client certificate/approved proxy |
| File/CSV export | Formula injection, PII leakage | Export sinks | Download and downstream file verification |

**Specify whether each capability comes from core, an add-on, a commercial edition, custom scripts, or a test harness**, and check the version. Do not use “supports GraphQL” to infer automatic coverage of **all field-level authorization**.

## 7. Transformation and canonicalization: sources of false positives/negatives

Input traverses multiple layers:

~~~text
Client JSON / query / cookie
  -> CDN/WAF
  -> API gateway path rewriting
  -> authentication filter
  -> JSON/XML deserializer
  -> business validation/normalization
  -> repository/SQL or HTTP client
~~~

The same value can change via **URL decoding, case normalization, Unicode, trimming, duplicate parameter handling, JSON parsing, framework binding, or template escaping**. When a DAST rule sends a test string and the response does not change, it may be because the WAF blocked the input rather than the sink being safe.

### 7.1. Harmless data variation evaluation patterns

| Case | Test data | Purpose |
|---|---|---|
| D1 | Name with single quote **`O'Reilly`** | Literal SQL binding and error hygiene |
| D2 | Accented Unicode and combining characters | Encoding/normalization consistency |
| D3 | Nested JSON/array with schema-valid values | Parser and data mapping |
| D4 | An unexpected field | Mass assignment policy |
| D5 | `Origin` header from a test domain | CORS contract |
| D6 | Query key repeated twice | Duplicate parameter semantics |
| D7 | Page 2 of pagination | Discoverability and state |
| D8 | Distinct empty/null/missing values | Validation vs. business logic |
| D9 | Valid/expired form CSRF token | Session and token refresh |
| D10 | Benign sample file under size limit | Multipart validation |
| D11 | Typed vs. invalid GraphQL variable | Schema handling |
| D12 | Expired token in sandbox | Re-auth and error handling |

Send these only to authorized routes/identities; destructive payloads are unnecessary. **A DAST test with 0 alerts on D3** does not prove the scanner understood the nested schema; check history/field coverage and expected responses.

## 8. Protecting data during tool analysis

Security tools often touch the most sensitive data: unreleased code, internal configurations, cookies, Authorization headers, PII in responses, screenshots, stack traces, and vulnerability evidence.

**Data privacy/security checklist:**

| Aspect | Selection question |
|---|---|
| Data residency | Do sources/reports go to SaaS or remain self-hosted? |
| Credential handling | Are test tokens loaded via secret store? Do they appear in logs? |
| Report access | Who can read raw HTTP, code flows, screenshots? |
| Artifact retention | For how long, and can they be deleted/revoked? |
| Encryption | In transit/at rest per policy? |
| Multitenancy | Are projects and users separated by ACLs? |
| Logging | Do debug logs write request bodies/JWTs? |
| Sanitization | Are secrets/PII masked before export/SARIF/ticketing? |
| AI/automation | Are findings/app inputs treated as untrusted data? |
| Destructive actions | Can the scanner invoke delete/update/payment endpoints? |
| Audit | Who enables active scans, changes scope, suppresses, or closes alerts? |

**Scanner results are untrusted data:** HTTP responses or code comments may contain malicious instruction strings. Do not execute shell commands from findings, do not auto-open URLs from untrusted reports, do not pass tokens to unauthorized tools, and do not auto-close findings solely on AI explanations.

## 9. Authentication capability: more than one successful login request

A DAST tool may reach `/login` and submit the right username/password yet fail to keep cookies, fail to send CSRF tokens, fail to detect logout, or mix user B's session into user A's. Reports may then list dozens of URLs while every private endpoint returned 401/302.

**Evaluate five independent behaviors:**

1. **Initial authentication:** executing the login flow in the synthetic environment.
2. **Session management:** resending cookies/headers and updating tokens/correlation properly.
3. **Authentication verification:** recognizing whether the session is logged in or logged out.
4. **Re-authentication:** logging in again/refreshing upon expiry per policy.
5. **Isolation:** user/tenant/session A and B never mix; cookies are not copied across.

### 9.1. Common authentication mechanisms

| Auth method | Minimum test | Scanner challenges |
|---|---|---|
| Anonymous/public | Real routes and valid responses | Do not treat out-of-scope 401 as public content |
| Session cookie + form | Login, `Set-Cookie`, CSRF, renew | SPA redirects, `SameSite`, token rotation |
| JSON login | `POST` JSON, access/refresh token | Parsing JSON tokens and header injection |
| Bearer JWT/API token | Valid, expired, scoped tokens | Refresh, audience/issuer, token lifetime |
| OAuth 2.0/OIDC browser login | Redirect, state, PKCE, session | Browser automation, test realm, MFA |
| API key | Header or query per contract | Avoid logging keys, avoid confusing service-to-service |
| mTLS | Client certificate, TLS handshake | Proxy trust/cert management |
| HTTP Basic/NTLM | Challenge/credentials | Account lockout and credential storage |
| MFA/WebAuthn | Multi-step, challenge, device binding | Do not bypass MFA; use test provider |
| Signed request/HMAC | Timestamp, body canonicalization, signature | Request mutation can break signatures |

Automation must be verified on **the exact protocol/flow used by the application**, not by checking an “OAuth supported” box in a spreadsheet.

### 9.2. Authentication is not authorization

If ZAP logs in as `viewer-A` and reads `invoice-A`, that only proves session A accesses resource A. It says nothing about:

- Whether A can unlawfully read `invoice-B`.
- Whether A can PATCH/DELETE outside its role.
- Whether `admin-A` can view `tenant-B` data when ungranted.
- Whether field-level permissions in JSON/GraphQL hold.
- Whether a 403 actually prevents DB/queue side effects.

These cases require **test oracles and owner fixtures** to verify authorization, not just login setup.

## 10. ZAP: Context, Authentication Method, Session Management, Users, and Verification

ZAP organizes authenticated scanning around interconnected concepts:

~~~mermaid
flowchart TD
    C["Context: allowed URLs and scope"] --> A["Authentication Method"]
    C --> S["Session Management"]
    C --> U["Users: viewer-A, viewer-B, editor-A"]
    A --> L["Login / authenticated session"]
    S --> L
    U --> L
    L --> V["Verification: logged-in/out indicators"]
    V --> R{"Session still authenticated?"}
    R -- "No" --> RE["Re-authenticate if configured"]
    R -- "Yes" --> Q["User-scoped HTTP requests"]
    RE --> Q
    Q --> E["Observed endpoints and evidence"]
~~~

- **Context:** defines URLs/paths in the test; does not replace firewall/egress restrictions.
- **Authentication Method:** how to log in; ZAP has multiple methods including manual, form, JSON, browser/client-script, and add-on mechanisms per version.
- **Session Management:** how sessions persist across HTTP requests.
- **Users:** represent test identities, typically paired with dedicated credentials.
- **Verification:** recognizes responses indicating authenticated or unauthenticated state, enabling proper re-authentication.
- **Automation Framework:** executes plans with context/user/auth settings; verify whether jobs actually use the defined users.

ZAP documentation recommends **testing auth in the Desktop GUI/Authentication Tester** before moving to the Automation Framework; actual environment and flows determine whether it works. ZAP also provides Authentication Helper, Authentication Statistics, and reports for diagnostics. **Do not infer that auth works merely because the config parsed without errors.**

### 10.1. A verifiable auth test

~~~text
Given:
  isolated staging, fake users A/B, verified resource A1/B1

Before scan:
  login user-A -> response /api/me says user-A and tenant-A
  login user-B -> response /api/me says user-B and tenant-B

While scan:
  requests from A retain A cookies/token
  requests from B retain B cookies/token
  authenticated endpoint requests return appropriate non-401 results

After test:
  A cannot read B1
  B cannot read A1
  no session crossing or role contamination
~~~

A tool passes when backed by **HTTP traces and valid positive controls**, not a screenshot showing a username typed into a dialog.

### 10.2. ZAP users and job execution context

In ZAP, a Context can hold multiple Users; **spider/requestor/active scan jobs** must be configured to run as the proper user if requests need that session. Creating a user while leaving jobs anonymous fails to cover private routes.

### 10.3. Limitations of manual authentication

If you log in manually via a browser proxied through ZAP, captured traffic may carry a real session, yet **manual authentication** does not guarantee the scanner can re-login when sessions expire. When evaluating long scans, verify **session continuity** rather than marking “automated auth supported” after a single manual login.

## 11. Test matrix for scoring practical authentication

You can design a safe test suite with two accounts **`A1`/`B1`**, an **`admin-A`** role, a **`viewer-A`** role, and pre-created resources.

| ID | Condition | Result to prove |
|---|---|---|
| AUTH-01 | Login with valid test user A credentials | Identity confirms A |
| AUTH-02 | Login with wrong test password | Rejected without leaking account per policy |
| AUTH-03 | Access `/me` while token is valid | Exact A, not B |
| AUTH-04 | Session expires in lab | Scanner detects expired/unauthenticated state |
| AUTH-05 | Re-login via configured flow | Resumes testing A without privilege change |
| AUTH-06 | Logout then access protected route | Rejected |
| AUTH-07 | Login A and B in two contexts/identities | No cookie mixing |
| AUTH-08 | A reads resource A | Positive baseline |
| AUTH-09 | B reads resource B | Positive baseline |
| AUTH-10 | A reads resource B | Denied per object policy |
| AUTH-11 | Viewer-A tries admin route | 403/404, no side effects |
| AUTH-12 | Test API key lacking required scope | No privilege escalation |
| AUTH-13 | Missing/invalid CSRF token for cookie-based mutation | Fails per policy |
| AUTH-14 | Revoked refresh token | No new access token issued |
| AUTH-15 | OAuth/OIDC test realm redirect and state | Valid in-scope flow |
| AUTH-16 | Token A with wrong audience/issuer | Rejected |
| AUTH-17 | Wrong test mTLS client certificate | TLS auth fails if required |
| AUTH-18 | Scanner hits 302 to production SSO | Stops/does not follow out of scope |
| AUTH-19 | Initial ZAP requests return 401 due to missing config | Mark `AUTH_INCOMPLETE`, not PASS |
| AUTH-20 | Auth diagnostics store request bodies | Redact tokens, protect evidence |

**When scoring a tool, record each case as `PASS`/`FAIL`/`INCOMPLETE`/`NOT_APPLICABLE`.** For **MFA/WebAuthn**, never disable MFA in production to make a scanner work. Use a test IdP/realm or an approved manual-assisted scenario, and document the automation limit.

### 11.1. Testing re-auth properly

A test can use a short-TTL test token, wait for expiry in the sandbox, and observe the scanner:

~~~text
t0: login user-A success
t1: GET /api/me -> 200 user-A
t2: token expires under controlled test clock
t3: GET /api/me -> 401 or auth-specific redirect
t4: auth handler performs allowed login/refresh
t5: GET /api/me -> 200 user-A
~~~

If the tool silently falls back from A to unauthenticated mode and still outputs “scan complete,” record **`AUTH_COVERAGE_FAILURE`**. If token refresh fails because the test realm is unavailable, classify as **`INCOMPLETE`** rather than an application flaw.

## 12. OAuth/OIDC, browser-based login, CSRF, and tough scenarios

### 12.1. OAuth/OIDC encompasses multiple flows, not one checkbox

Applications may use OIDC authorization code + PKCE, cookie sessions, API bearer tokens, backchannel token exchange, or service-to-service mTLS. A tool claiming “OAuth2” does not mean every flow automates cleanly. Check:

- Exact **issuer/audience/client ID** of the test identity provider.
- Redirect URIs point only to permitted test/preview domains.
- **state/nonce/PKCE** match the actual flow.
- Codes/tokens do not appear in logs/reports.
- Browser/headless browser usage is permitted for that login flow.
- Login session maps to the fixture identity and proper role.
- Upon refresh/logout/revocation, the scanner recognizes the updated state.
- Does not follow cross-domain redirects to out-of-scope production IdPs.

Some OAuth flows and IdP policies are hard to automate end-to-end; you can test backend APIs using **harness-issued test tokens** while running separate checks on the browser OIDC flow. Explicitly state **which part is covered** rather than treating it as an end-to-end auth scan.

### 12.2. CSRF tokens and session cookies

If the app uses cookie-authenticated POST/PATCH requests, the tool must understand **hidden CSRF fields/headers**, token rotation, and SameSite/Origin semantics. Do not disable CSRF to make DAST “pass” and conclude the real system is safe. If a test intentionally omits the CSRF token, expect **proper rejection and zero side effects**.

### 12.3. Captcha, MFA, rate limiting, and lockout

Auth workflows may restrict automation due to anti-bot checks or MFA. Evaluate the tool on its ability to **work with an approved test identity realm**; never brute-force, bypass authentication, or crank up request rates to overwhelm rate limits. If only manual validation works for a flow, record **`manual-assisted`** mode and its operational cost on the scorecard.

### 12.4. mTLS and certificate pinning

For client certificates or mobile apps with TLS pinning, an HTTP proxy may not observe traffic without a valid test setup. When authorized, use **test certificates/test builds** and proper trust stores; otherwise, add integration/protocol-specific tests rather than asking ZAP to break production protections.

### 12.5. Authentication handled at the gateway

A request entering an API through a gateway may be rejected with 401/403 **before** reaching the application controller. Scanning the localhost service directly while production sits behind a gateway may miss edge cookie/header/access-control behavior. Define the **test boundary**: direct app, preview ingress, or public staging ingress, aligned with security requirements.

## 13. Permission and state matrix: coverage is multi-dimensional

An endpoint can behave differently across:

~~~text
Route template
  × HTTP method
  × identity (anonymous, viewer, editor, admin, service)
  × tenant/resource ownership (own, other, nonexistent)
  × business state (draft, paid, archived, revoked)
  × input class (valid, malformed, boundary)
  × environment and feature flag
~~~

The full Cartesian product can be huge; use **risk-based test design**. Even so, reducing test cases must be an explicit decision—never equate “URL visited once” with “all permissions tested.”

### 13.1. Sample A/B matrix

| Operation | Anonymous | Viewer-A object A | Viewer-A object B | Editor-A object A | Admin-A |
|---|---|---|---|---|---|
| `GET /invoices/{id}` | Denied | Allowed | Denied | Allowed | Per policy |
| `PATCH /invoices/{id}` | Denied | Denied | Denied | Allowed | Per policy |
| `DELETE /invoices/{id}` | Denied | Denied | Denied | Denied/allowed per policy | Allowed |
| `POST /exports` | Denied | Allowed/denied per policy | N/A | Allowed | Allowed |
| `GET /admin/audit` | Denied | Denied | Denied | Denied | Allowed |

Cells marked **“Per policy”** must be defined concretely before testing, not guessed as 403/200. For writes, verify **DB/event/webhook state** after denied requests, not only HTTP status.

### 13.2. Logged-in account lacking the right role

For example, ZAP logs in as `viewer-A`, then active scanning sends `PATCH invoice-B1`. The API returns 403. This alone does not prove PATCH role coverage: ZAP has not tried a **valid `editor-A`** to confirm the endpoint works. Only a **positive control** (`editor-A` PATCH `invoice-A1` on fixture) plus a **negative control** (`viewer-A` or A→B blocked) produces a trustworthy verdict.

## 14. Building an endpoint inventory as the evaluation denominator

**Do not measure coverage without a sourced denominator.** An endpoint inventory can be synthesized from:

- Versioned OpenAPI/Swagger definitions.
- Framework route mappings (Spring MVC, Express/FastAPI, Rails, gateway).
- GraphQL schema operations/resolvers or contracts.
- Gateway ingress/routing policies.
- Client application navigation and network requests.
- Service-to-service API contracts and webhook/callback receivers.
- Sanitized runtime access logs/traces.
- Manual threat modeling, hidden/admin endpoints.
- Feature flags, legacy/new API versions, partner-only paths.

Every source has blind spots: OpenAPI may omit undocumented routes; route mappers may list health/admin endpoints outside scan scope; runtime logs reflect only previously called requests; SPAs have JS-generated routes; GraphQL exposes one URL for many operation names.

### 14.1. Minimal inventory record

~~~yaml
operationId: invoices.getById
service: billing-api
routeTemplate: /api/v1/invoices/{invoiceId}
method: GET
authRequired: true
requiredRoles: [viewer, editor, admin]
ownershipDimension: own-vs-other-tenant
contentTypes: [application/json]
sourceOfTruth: openapi-and-route-map
environment: isolated-staging
riskTier: high
preconditions:
  - invoice-A1 exists
  - invoice-B1 exists
coverageRequirement:
  - own-success
  - other-tenant-denied
  - malformed-id
~~~

This is an **illustrative schema** for a test plan table, not a mandatory format for OpenAPI or ZAP. For GraphQL, records need **operation type, operation name, field/resolver, and role**, not just `routeTemplate /graphql`.

### 14.2. Distinguishing public and internal endpoints

Not every endpoint should be exposed to a scanner. **Destructive admin routes, real payment endpoints, production callbacks, and internal health/metrics** may be banned from scanning; **exclude them with justification**. Never fold “prohibited from scanning” into “covered”: label them **`EXCLUDED_BY_POLICY`** and add alternative verification if needed.

### 14.3. Normalizing routes instead of counting per-ID URLs

The URLs:

~~~text
/api/v1/invoices/invoice-A1
/api/v1/invoices/invoice-B1
/api/v1/invoices/nonexistent-123
~~~

represent one **route template** with multiple ownership test cases. Counting 100 IDs on the same route as 100 endpoints artificially inflates coverage. At the same time, preserve separate **role/resource-state scenarios** so authorization testing is not lost.

## 15. Endpoint discovery: a found list is not a tested path

### 15.1. Complementary techniques

| Technique | Good at finding | Blind spots |
|---|---|---|
| Traditional spider | Hyperlinks/forms in HTML | SPA dynamic routes, auth/session |
| Ajax/Client Spider | Client-side navigation/JavaScript behavior | Headless browser support, role/state |
| OpenAPI import | REST operations defined in spec | Stale spec, missing examples/path params, unconfigured auth |
| GraphQL import/schema | Operations and types from schema/introspection | Per-resolver permissions, introspection disabled |
| Proxy recorded traffic | Paths actually called by browsers/tests | No traffic = unseen |
| API test collection | Routes actively exercised by test scripts | Collection missing new endpoints |
| Framework route map | Many routes from source code | Doesn't show runtime execution or permissions |
| Runtime ingress logs | Routes called at runtime | Misses uncalled routes; logs may contain PII |
| Manual exploration | Hidden workflows/business paths | Hard to automate, lacks metrics |
| SAST call graph | Potential entry points/code paths | Hard to map runtime gateway routing |

### 15.2. ZAP OpenAPI Support

ZAP has an OpenAPI add-on and an **Automation Framework `openapi` job** that can import definitions from a URL or file and override target URLs per configuration. This expands **candidate endpoints**, not proof that every operation executed successfully or was active-scanned under the right role. During import, sample requests missing fields or tokens return 400/401; **imported count is not exercised count**.

### 15.3. ZAP GraphQL Support

The GraphQL add-on can import schemas/operations from an endpoint or file. If introspection is disabled, an authorized, version-matched schema file can be supplied. A single GraphQL **`POST /graphql`** endpoint can contain many mutations/queries; scanners must measure at the **operation/field level**, since counting one URL creates fake 100% coverage.

### 15.4. SPA and browser state

The traditional spider does not execute all SPA JavaScript. When selecting ZAP add-ons or a browser test harness, evaluate:

- Does it render and follow navigation after login?
- Does it retain cookies/tokens across SPA route transitions?
- Does it handle CSRF/refresh tokens without breaking state?
- Does it observe XHR/fetch calls to API endpoints?
- Does it distinguish client-only routes from server APIs?
- Can it switch user roles where menus/routes differ?

**Never treat spidered URL counts as proof of SPA coverage** unless actual API requests are recorded.

## 16. Four endpoint coverage levels to report separately

A useful scale:

1. **INVENTORIED:** operation is in the inventory, in scope, and requires testing.
2. **DISCOVERED/IMPORTED:** scanner recognizes the route from spider, OpenAPI, GraphQL, or proxy traffic.
3. **EXERCISED:** an actual request reached the exact route-method on the defined build/role.
4. **VALIDATED:** assertions on status/body/authorization/side effects and evidence satisfy the test plan.

Do not count discovered/imported as validated, nor count a 401 from an unauthenticated user as a successful exercise of a **protected success scenario**.

### 16.1. Baseline formulas

~~~text
DiscoveryCoverage =
  number of in-scope operations discovered/imported
  ------------------------------------------------
  number of in-scope operations inventoried

MethodExecutionCoverage =
  number of in-scope route-method operations actually exercised
  ------------------------------------------------------------
  number of in-scope route-method operations inventoried

ValidatedScenarioCoverage =
  number of required security scenarios with valid assertions
  ----------------------------------------------------------
  number of required security scenarios in risk-based test plan
~~~

The three metrics use **different denominators** when measuring scenarios and must be presented alongside the inventory/version. **Coverage is not the percentage of vulnerabilities found**; never infer that 90% route coverage means 90% of vulnerabilities were detected.

### 16.2. Defining a “validly exercised” execution

At minimum:

- Target/build/route-method matches the inventory.
- An actual HTTP request was sent, not merely spec import.
- Session/role matches the scenario (or public route).
- Preconditions/fixtures are ready.
- Response is not merely a gateway error caused by an unavailable environment.
- Operation stayed within scope/rate and used no real data.
- Timestamp, run ID, and sanitized request evidence exist.

Distinguish **request attempted** from **executed under intended preconditions**. Hitting `POST /orders` without CSRF and receiving 403 may pass a negative CSRF test, yet it is not positive coverage of order creation.

### 16.3. Cases excluded from the denominator

Do not drop an operation from the denominator simply because the scanner lacks support. If an operation is outside the approved scope, mark **`EXCLUDED_BY_POLICY`** and report its count and risk; assign an alternative verification method if needed. If the tool lacks gRPC support, record **`TOOL_GAP`** and propose a protocol-specific tester rather than silently deleting gRPC from the inventory.

## 17. Coverage measurement example with 8 route-method operations

Suppose the staging inventory has eight operations, each counted as one unit. The table below is **synthetic illustrative data**, not actual scanner execution output.

| Operation | Imported/seen | Valid request executed | Security oracle validated |
|---|---|---|---|
| 1. `GET /catalog` (public) | Yes | Yes | No |
| 2. `POST /session` (login) | Yes | Yes | No |
| 3. `GET /me` (user-A) | Yes | Yes | Yes |
| 4. `GET /invoices/{id}` (viewer-A) | Yes | Yes | Yes |
| 5. `POST /invoices` (editor-A) | Yes | Yes | Yes |
| 6. `PATCH /invoices/{id}` (editor-A) | Yes | Yes | Yes |
| 7. `DELETE /invoices/{id}` (admin-A) | Yes | No | No |
| 8. `POST /exports` (editor-A) | No | No | No |

Then:

~~~text
Inventory = 8 operations
Discovered/imported = 7 of 8 = 87.5%
Successfully exercised = 6 of 8 = 75%
Operations with security oracle = 4 of 8 = 50%
~~~

**Do not call this “50% overall security coverage”** if the security plan defines multiple scenarios per operation. That figure is only the fraction of operations in this example having at least one oracle.

### 17.1. A dedicated scenario denominator

Suppose the test plan for **`GET /invoices/{id}`** requires four scenarios:

~~~text
viewer-A GET invoice-A1 -> 200 with A data
viewer-B GET invoice-B1 -> 200 with B data
viewer-A GET invoice-B1 -> denied
viewer-B GET invoice-A1 -> denied
~~~

If only the two positive tests ran, **operation method execution occurred**, yet **authorization scenario coverage = 2/4 = 50%**. BOLA cannot be claimed as fully tested.

### 17.2. Risk-weighted denominator instead of equal weights per endpoint

A public catalog route is not equivalent to a funds-transfer route. You can define:

~~~text
RiskWeightedCoverage =
  sum(approved risk weights of validated scenarios)
  -------------------------------------------------
  sum(approved risk weights of required scenarios)
~~~

This example is purely illustrative; **risk weights must be approved before testing**—never raise or lower weights after seeing results to make numbers look good. Always report the **raw denominator** and exclusions alongside it.

### 17.3. Proper interpretation of environment errors

If two operations were not exercised because the DB failed, report **`INCOMPLETE`** rather than using a low ratio to conclude the tool is weak or the app is flawed. If the tool cannot construct a GraphQL mutation despite a healthy environment, that is a **tool capability gap**; add a test harness or choose another tool.

## 18. Tool evaluation lab: one application, multiple independent oracles

A tool-selection PoC should use an **application representative enough and equipped with ground truth**. Hypothetical example:

~~~text
Application: Billing Sandbox
Backend: Java/Spring REST API
Frontend: TypeScript SPA
Data: PostgreSQL test database
Identity: browser cookie session + API test bearer token
Users: viewer-A, editor-A, admin-A, viewer-B
Resources: invoice-A1, invoice-B1, order-A1, order-B1
Interfaces: OpenAPI 3.1 + GraphQL sandbox endpoint
Deployment: isolated staging, no production credentials
~~~

**You do not need to deploy a massive product** just to score tools; create vulnerable/non-vulnerable variants to measure false positives and false negatives.

| Case | Capability to evaluate | Ground truth in lab |
|---|---|---|
| L01 | SQL string concatenation from HTTP | SQLi flaw requiring SAST review |
| L02 | PreparedStatement bind values | Safe control for SQLi pattern |
| L03 | DOM `innerHTML` receiving untrusted data | DOM XSS candidate |
| L04 | Context-appropriate `textContent` | Safe control for DOM output |
| L05 | HTTP client receiving unrestricted URL | SSRF candidate with internal test sink |
| L06 | HTTP client with proper egress/allowlist policy | Safe control per deployment |
| L07 | Response returning stack trace | Expected information disclosure |
| L08 | Generic Problem Details error response | Safe error-handling control |
| L09 | A can unlawfully read `invoice-B1` | Intentionally seeded BOLA in vulnerable lab variant |
| L10 | A denied reading B1; B1 still exists | Correct authorization control |
| L11 | Editor-A creates `invoice-A1` per policy | Positive role/functional control |
| L12 | Anonymous blocked from private API | Negative authentication control |

**Never seed vulnerabilities into production to measure scanners.** Vulnerable cases exist only in a sandbox with synthetic data, network isolation, and cleanup. Ground truth for each case is reviewed before looking at tool outputs to prevent changing answers to match a tool.

### 18.1. Keeping comparison variables uniform

- Same source commit/build image, API spec, and database fixture.
- Same target network boundary and scope.
- Same identities and role/tenant policies.
- Same time budget, request rate, CPU/memory.
- Same task type: passive vs. passive, authorized active vs. active.
- Same report visibility and data retention policies.
- Record tool version, license/edition, add-ons, rule/query packs, and config.
- Same oracle set reviewed independently.
- Count **canonical vulnerability instances**, not duplicate alerts.

**Do not compare a 2-hour Full Scan with a 2-minute passive Baseline and conclude the first tool is universally superior.** Different test levels have different goals and risk profiles.

### 18.2. Practical measurement differs from feature spreadsheets

If a vendor states “authentication supported,” test an expired TTL token and verify whether the tool detects it and re-logs in as the right user. If docs say “OpenAPI supported,” verify whether it actually sends a schema-valid JSON body to the right POST method. If marketed as “low false positives,” test on both positive and negative controls with known root causes.

## 19. Evaluating SAST with code snippets having expected outcomes

Example of two synthetic Java methods:

~~~java
String queryUnsafe(HttpServletRequest request) {
    String code = request.getParameter("code");

    String sql =
        "SELECT id FROM orders WHERE code = '" + code + "'";

    return jdbcTemplate.queryForObject(sql, String.class);
}

String querySafe(HttpServletRequest request) {
    String code = request.getParameter("code");

    return jdbcTemplate.queryForObject(
        "SELECT id FROM orders WHERE code = ?",
        String.class, code);
}
~~~

Scoring is **not merely whether an alert appeared**. Verify:

1. Does the scanner report the input concatenation into SQL syntax in `queryUnsafe`?
2. Does it avoid flagging `querySafe` as SQLi when values are properly bound?
3. Does it clearly show source→sink and review locations?
4. If the helper lives in another file, is the flow still modeled?
5. If input comes from a queue or DB-persisted field, does it find second-order flows?
6. With custom sanitizers/guards, does the scanner model them accurately?
7. If code exists only in test modules, does the tool help distinguish deployment scope?
8. If build/extraction fails, does the pipeline report `INCOMPLETE`?
9. Can findings link to commit, rule version, and reviewer-approved suppressions?
10. Can a rule false positive be handled narrowly instead of disabling the entire ruleset?

### 19.1. CodeQL dataflow is not runtime exploit proof

CodeQL can display flows from requests to JDBC/HTML/HTTP client sinks depending on query models. A path might be unexploitable due to guards or parameterization in another library; conversely, the scanner might miss an unmodeled wrapper. **Triage must inspect actual code, build artifacts, guards, and the application**, never promoting a static path directly into an exploit claim.

### 19.2. Semgrep pattern and taint rules have different scopes

An easy-to-write syntax pattern can catch concatenation directly in an execution call while missing strings built across multiple helpers. Taint rules track propagation better when modeled completely, though overly broad sanitizer declarations can miss bugs. **Score both rule quality and coverage**, rather than ranking tools on generic “has AI” or “has dataflow” claims.

### 19.3. Sample SAST result record

~~~text
run: SAST-POC-01
sourceCommit: [test SHA]
languageFramework: Java/Spring
toolVersion: [record]
rulesetVersion: [record]
scannedFiles: [n/m, exclude reasons]
positiveFixtureResults: [correct and missed cases]
negativeFixtureResults: [false alarms]
sourceSinkPathQuality: [review notes]
scannerHealth: [success or incomplete]
runtimeApplicability: NOT_ASSERTED_BY_SAST
~~~

## 20. Evaluating DAST: JSON bodies, headers, and real evidence

A synthetic endpoint:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer [TEST_TOKEN_A]

{
  "items": [{"sku":"BOOK-A","quantity":1}],
  "shipping":{"city":"Test City"}
}
~~~

Valuable measurements:

- Did it actually send a **`POST`** with the proper `Content-Type` and schema-valid body?
- Did it recognize fields **`items[*].sku`**, **`items[*].quantity`**, **`shipping.city`**?
- Could it mutate one field while keeping the rest of the request valid?
- Did it preserve identity, CSRF tokens, and session/state?
- Did it distinguish gateway 401/415 rejections before the controller from business code receiving the body?
- Did it bound active payloads and verify no unauthorized side effects?
- For responses, did it capture status, headers, body, and correlation ID for triage?
- Does the tool detect when responses contain unauthorized **`A_ONLY_TEST`** or **`B_ONLY_TEST`**, or is a test harness required?
- Does it support exporting clean evidence and triaging false positives?
- Does it resume properly after session expiry without falling back to anonymous scanning?

### 20.1. Error disclosure candidate

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json

{"error":"java.sql.SQLException at OrderRepository.java:88"}
~~~

A passive scanner may raise a debug/error disclosure alert on such a response. However, if that string appears inside a **documentation page** rather than a runtime error, it may be a false positive. A safer error response might be:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json

{
  "type":"about:blank",
  "title":"Internal Server Error",
  "status":500,
  "detail":"The request could not be completed.",
  "requestId":"test-req-001"
}
~~~

**Verify the actual state and source** of the error rather than treating every 500 as a vulnerability. Choose tools whose reports/evidence support investigation rather than just showing High counts.

### 20.2. Authorization cannot be inferred from HTTP 403 alone

An A→B GET returning 403 might be valid; yet does B1 actually exist, or did A's token expire? For a rejected PATCH, the DB might have changed before the 403 response. **Ground truth on ownership and state** must be supplied by the test harness. DAST tools must pair with **integration tests** for such oracles.

## 21. ZAP Automation Framework: plan for measuring discovery and responses

The **unauthenticated** example below targets public endpoints in an **isolated lab**. It checks OpenAPI import, traditional spidering, and passive findings; **it does not prove private route coverage**.

~~~yaml
env:
  contexts:
    - name: evaluation-public
      urls:
        - "http://app:8080"
      includePaths:
        - "http://app:8080/.*"
      excludePaths:
        - "http://app:8080/api/v1/destructive/.*"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true

jobs:
  - type: openapi
    parameters:
      apiUrl: "http://app:8080/v3/api-docs"
      targetUrl: "http://app:8080"
      context: evaluation-public
      maxMessages: 50

  - type: spider
    parameters:
      context: evaluation-public
      url: "http://app:8080"
      maxDuration: 2
      maxDepth: 3
      processForm: false
      postForm: false

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: traditional-json
      reportDir: "/zap/wrk"
      reportFile: "tool-evaluation.json"
      reportTitle: "Controlled Tool Evaluation"
~~~

**Usage guidance and limitations:**

- Jobs require matching add-ons/versions; validate in a sandbox per ZAP documentation before using as a gate.
- The `openapi` job produces candidate operations; it does not prove auth/execution/roles.
- Traditional spider does not fully cover SPA/JS; use a browser crawler or test harness when relevant.
- `passiveScan-wait` waits for the passive queue; it is not active SQLi/XSS testing.
- Measure URLs/methods actually called via HTTP traces, not just import counts.
- This snippet defines no users/auth methods; protected endpoints must not be considered validated.
- ZAP still sends HTTP requests while spidering, so enforce scope, synthetic data, and side-effect checks.

### 21.1. Using the requestor job for basic response status checks

ZAP Automation Framework provides a **`requestor` job** to send fixed requests with expected `responseCode`. This is a standalone fragment:

~~~yaml
jobs:
  - type: requestor
    requests:
      - name: public-health
        url: "http://app:8080/health/ready"
        method: GET
        responseCode: 200
      - name: anonymous-private-invoice
        url: "http://app:8080/api/v1/invoices/invoice-A1"
        method: GET
        responseCode: 401
~~~

Expecting 401 applies only to this lab's API contract. Comparing status codes does not prove row-level permissions, absence of PII in responses, or unchanged DB state. Those assertions require **custom tests** and A/B fixtures.

### 21.2. Configuring a ZAP authenticated scan

A reliable workflow:

1. Test in **Authentication Tester/Desktop** with login fixtures.
2. Define Context, login method, session management, Users, and auth verification.
3. Call `GET /api/me` to confirm real identity, including user/tenant/role.
4. In automation, bind the proper user to jobs requiring authenticated requests.
5. Inspect auth statistics/diagnostics; do not rely on a single login 200.
6. Never store real passwords/tokens in plans/repositories; use short-lived test credentials supplied via a secret manager.
7. Never disable MFA/CSRF just to make the scan run; use a test realm and protect scope.
8. If authentication testing fails, conclude **`AUTH_INCOMPLETE`** and never report PASS for private endpoints.

### 21.3. What to record after running a plan

~~~text
targetBuildDigest / sourceSHA / environment
contextName / authenticatedUserRole
candidateOperationsImported
actualMethodRouteRequests
loggedInAndOutVerificationResults
passiveRulesExecuted / scanWarnings
securityScenarioAssertions
reportArtifactRef / redactedEvidence
scannerExitStatus / coverageGaps
~~~

A plan finishing with zero alerts yet returning **only HTTP 401 and 404** for private APIs fails both authentication and endpoint coverage criteria.

## 22. Evaluating protocol awareness with concrete criteria

When a tool advertises support for a protocol or add-on, break capabilities down into:

- **Parser:** understands message bodies/schemas.
- **Discovery:** locates routes, operations, methods.
- **Authentication:** uses the appropriate identity/credentials.
- **Mutation:** alters a field while keeping the request valid.
- **Evidence:** captures responses and related events.
- **Automation:** runs reliably in CI, emits machine-readable reports.
- **Safety:** restricts methods, scopes, request rates, and side effects.

### 22.1. REST/JSON

An API with OpenAPI 3.1 may still lack request examples containing all required fields. Test at least a public GET and an authenticated POST containing nested JSON/arrays. If POST imports cleanly yet always yields **400 missing field**, count it as **discovered**, not **exercised in a positive scenario**. Use schema-generated fixtures or an API test harness.

### 22.2. GraphQL

A GraphQL API may use a single URL **`/graphql`** for both queries and mutations; the denominator must be operations/fields in the test plan.

~~~graphql
query GetInvoice($id: ID!) {
  invoice(id: $id) {
    id
    amount
    status
  }
}
~~~

Testing requires an invoice ID, identity, and expected owner. If HTTP 200 includes an **`errors`** field, inspect both **`data`** and **`errors`**, never treating the entire operation as successful.

### 22.3. gRPC

gRPC typically uses HTTP/2 and protobuf; generic HTTP spiders do not natively understand services/methods/fields/trailers. If gRPC is a must-have, the PoC needs:

- Generated clients or gRPC-aware tools with protobuf descriptors.
- Authenticated method calls and inspection of gRPC status/trailers.
- Role/tenant/metadata assertions and streaming RPCs if applicable.
- Evaluation of mTLS/TLS certificate handling.

If unsupported, use a **gRPC-specific test harness**; do not claim 100% API coverage from HTTP URL counts.

### 22.4. WebSocket

A `101 Switching Protocols` handshake does not prove subsequent messages were tested:

~~~text
connect as user A
subscribe tenant-A channel -> allowed
subscribe tenant-B channel -> denied
publish to private topic without role -> denied
session expires -> policy enforced
~~~

For WebSocket, the denominator is **messages/actions × role/state**, not just the HTTP handshake.

### 22.5. Multipart/file upload

Evaluate whether the tool can send benign sample files with contract-valid filename/content-type/size, inspect responses, and check file ownership. If requests are rejected at the gateway with 413/415, they never reached the upload handler. Never upload real data or executable payloads.

### 22.6. Async jobs, webhooks, callbacks

If `POST /exports` returns 202, poll job status until COMPLETED/FAILED and test download access. HMAC-signed webhooks break if payload mutations invalidate signatures; use a **test signing harness** for valid requests. For OAST/SSRF, direct callbacks only to an **authorized internal test sink**, never an out-of-scope public target.

**Conclusion:** Capability tables should use **`SUPPORTED/VERIFIED`, `PARTIAL`, `REQUIRES_HARNESS`, `NOT_SUPPORTED`, `NOT_TESTED`** rather than simple yes/no.

## 23. Reconciling inventory, traffic, and security assertions

~~~mermaid
flowchart LR
    O["OpenAPI + framework route map + GraphQL schema"] --> INV["Normalized endpoint inventory"]
    G["Gateway/application access logs"] --> OBS["Observed request metadata"]
    Z["ZAP history and report"] --> OBS
    I["Security integration test assertions"] --> VAL["Validated scenarios"]
    INV --> M["Match route, method, role, build"]
    OBS --> M
    VAL --> M
    M --> C["Coverage report and gaps"]
~~~

### 23.1. Normalizing route templates

~~~text
Observed:
  GET /api/v1/invoices/invoice-A1?debug=false
  GET /api/v1/invoices/invoice-B1?debug=true

Normalized:
  GET /api/v1/invoices/{invoiceId}

Retained test dimensions:
  A/A allowed, B/B allowed, A/B denied, B/A denied
~~~

Do not count 100 IDs on the same route as 100 endpoints; equally, do not strip away **role, owner, input variant, and content type** dimensions required by the test plan.

### 23.2. Desensitized metadata logging

~~~json
{
  "runId": "dast-poc-001",
  "sourceSha": "demo-sha",
  "buildDigest": "demo-digest",
  "routeTemplate": "/api/v1/invoices/{invoiceId}",
  "method": "GET",
  "testRole": "viewer-A",
  "tenantScenario": "cross-tenant",
  "status": 403,
  "reachedHandler": true,
  "testCaseId": "AUTH-10",
  "environment": "isolated-staging",
  "evidenceRef": "restricted-test-evidence-010"
}
~~~

**This is an illustrative log schema, not a built-in ZAP format.** Never store raw JWTs, cookies, real customer names, or request bodies containing PII. The `reachedHandler` flag must come from app instrumentation/tracing, never inferred from HTTP 403.

### 23.3. When only proxy traffic is available

A request returning 401 from the gateway does not prove the service handler was invoked. Without backend tracing, report **`OBSERVED_HTTP_ONLY`** and note the limitation. Business logic flaws require domain state/DB assertions or server-side audits to verify.

### 23.4. OpenAPI differs from runtime deployment

OpenAPI may be stale, route maps may come from another branch, or feature flags may be disabled; compare **build SHA, gateway routing, environment, and flags**. If an endpoint is absent from the scanned artifact, mark **`NOT_DEPLOYED_IN_TEST_BUILD`** rather than scoring the scanner low.

### 23.5. Redirects and final URLs

A scanner might be redirected from `/api/v1/orders` to `/login` and report seeing `/login`. That does not mean `POST /api/v1/orders` executed. Inspect the **full redirect chain, final origin, status, session, and method**; never follow redirects outside the allowlist.

## 24. Precision, recall, and verification cost with ground truth

When a fixture set has independent ground-truth labels:

| Symbol | Meaning |
|---|---|
| **TP** | Tool correctly reports a vulnerability instance present in the fixture |
| **FP** | Tool reports a bug where the fixture is safe within defined scope |
| **FN** | Fixture contains a flaw within the scan profile that the tool missed |
| **TN** | Fixture is safe and the tool did not raise a false alert |

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FalsePositiveRate = FP / (FP + TN)
~~~

Illustrative **synthetic numbers**: 12 positive fixtures and 8 negative fixtures; tool catches 9 positives, misses 3, and raises 3 false alarms:

~~~text
TP = 9
FN = 3
FP = 3
TN = 5

Precision = 9 / (9 + 3) = 75%
Recall    = 9 / (9 + 3) = 75%
FPR       = 3 / (3 + 5) = 37.5%
~~~

**These reflect only that specific fixture set**—never advertise that the tool catches 75% of all real-world vulnerabilities. Deduplicate alerts before counting, verify ground truth, and match scan profiles.

### 24.1. Evidence quality and triage cost

Two tools may share the same TP/FP counts, yet the one displaying clear **source-sink paths, requests/responses, auth status, and issue fingerprints** lowers verification time.

Additional metrics to track:

~~~text
MedianTriageMinutesPerCanonicalFinding
EvidenceCompletenessRate
ReviewerAgreementRate
FalsePositiveSuppressionMaintenanceCost
ScanExecutionReliability
DataSecurityCompliance
~~~

Triage time also depends on reviewers and case complexity; use the same test suite and comparable review groups. **Never score a tool higher simply because it generates more alerts.**

### 24.2. Do not mis-score a tool outside its task

ZAP Baseline passive mode does not run active SQLi tests, so an undetected SQLi fixture in Baseline is **`NOT_TESTED_BY_PROFILE`**, not a failure of an active SQLi capability it was disallowed from running. Similarly, do not penalize SAST for “lacking login automation”; evaluate it on source/dataflow fixtures.

## 25. Selection matrix by application context

| Context | Reference combination | Mandatory PoC evidence |
|---|---|---|
| **Java/Spring REST** | CodeQL + Semgrep + ZAP/API tests | JDBC taint paths, OpenAPI, bearer auth |
| **TypeScript SPA** | JS/TS SAST + browser-assisted DAST + Playwright | Client routing, DOM sinks, session refresh |
| **Multi-tenant SaaS** | SAST + authenticated DAST + A/B integration tests | Owner/tenant guards, no side effects |
| **GraphQL backend** | Resolver SAST + schema-aware GraphQL tests | Field/mutation authorization, variables |
| **gRPC microservices** | SAST + gRPC-specific test harness | Proto methods/trailers, metadata, mTLS |
| **Webhook/async workers** | Worker SAST + signed fixtures + scoped DAST/OAST | HMAC, queue state, retries, egress |
| **Legacy form-based app** | SAST + ZAP Context/form/browser auth | CSRF, cookies, re-login, state |
| **Highly regulated workloads** | Approved local scanners + private artifact store | Data residency, ACL, log redaction |
| **Small team, high PR volume** | Fast SAST + bounded passive PR + nightly DAST | Scanner health, auth smoke, TTL |
| **Enterprise multi-API** | Managed rule packs + per-service fixtures | Ownership, API inventory, coverage trends |

**This implies no absolute single product choice.** If most risk sits in **business authorization**, DAST needs an oracle-equipped test harness; if the app has many dangerous sinks, SAST with solid dataflow remains essential even if DAST spiders every URL.

### 25.1. Selecting for APIs with many dataflow sinks

A Java API with raw SQL and HTTP-client SSRF paths: prioritize rules/queries that understand custom sources/sinks, then use ZAP + internal test sinks to verify behavior. A DAST tool that inspects response headers well cannot replace Java taint-flow review.

### 25.2. Selecting for an OIDC SPA

Use browser-capable DAST with a test realm and login diagnostics, or split into tiers:

- **PR:** SAST, API contract/authz tests with short-lived test tokens.
- **Nightly:** browser-authenticated DAST with re-authentication, SPA routes, and API coverage.
- **Manual:** flows unsafe to automate (certain MFA, edge cases).

**Do not report 100% authentication coverage** when the PR job only scans public routes.

### 25.3. Selecting for APIs without formal specs

Investing in **route inventory generation, test collections, and log/traffic discovery** may yield more coverage than switching scanners. Even a powerful tool misses functionality without an endpoint inventory and auth state.

## 26. Weighted scorecard and hard gates

Before scoring, apply the **hard gates** from Section 3; violating data handling, scope, or trust policies **cannot be offset by UI points**. A **DAST + harness solution** can be scored as:

| Criterion | Weight |
|---|---:|
| Required payloads/responses and protocols | 25% |
| Authentication, refresh, role isolation | 25% |
| Discovery and route-method-scenario coverage | 30% |
| Safety, scope, data governance | 10% |
| CI/CD, artifacts, operations | 10% |
| **Total** | **100%** |

Rate each criterion **0–5** based on PoC evidence:

- **0**: fails to run / unsupported.
- **1**: unstable manual operation or missing major requirements.
- **2**: partial support, significant workarounds.
- **3**: meets most of scope with acceptable harness and cost.
- **4**: meets reliably, clear evidence, plans for gaps.
- **5**: passes all required test cases, operations and security approved.

### 26.1. Three hypothetical solutions

| Criterion | Weight | Solution A | Solution B | Solution C |
|---|---:|---:|---:|---:|
| Payload/protocol | 25 | 4 | 5 | 3 |
| Authentication | 25 | 5 | 2 | 4 |
| Endpoint coverage | 30 | 3 | 4 | 5 |
| Safety/privacy | 10 | 4 | 5 | 3 |
| CI/operations | 10 | 4 | 3 | 4 |

~~~text
WeightedScore = sum(weight_i * rating_i / 5)

A = 25*4/5 + 25*5/5 + 30*3/5 + 10*4/5 + 10*4/5
  = 20 + 25 + 18 + 8 + 8 = 79/100

B = 25*5/5 + 25*2/5 + 30*4/5 + 10*5/5 + 10*3/5
  = 25 + 10 + 24 + 10 + 6 = 75/100

C = 25*3/5 + 25*4/5 + 30*5/5 + 10*3/5 + 10*4/5
  = 15 + 20 + 30 + 6 + 8 = 79/100
~~~

**A and C both score 79** yet are not equivalent: A excels at auth, C at endpoint coverage. With a hard gate of authentication ≥ 4, B fails; with a hard gate of safety/privacy ≥ 4, C fails. **Never pick solely by total score.**

### 26.2. Scoring SAST on its own rubric

Do not score Semgrep/CodeQL as 0 for lacking browser login. Reference SAST table:

| SAST criterion | Weight |
|---|---:|
| Language/framework and query models | 25% |
| Dataflow/taint paths and API modeling capability | 30% |
| FP/FN on ground-truth fixtures | 20% |
| CI/extraction stability and runtime cost | 15% |
| Evidence, SARIF, and privacy governance | 10% |

**This table is an illustrative rubric only**, not benchmark results or real capabilities of any product.

### 26.3. Scorecards must link to evidence

~~~yaml
criterion: "OIDC authentication in isolated staging"
testCaseIds: [AUTH-01, AUTH-04, AUTH-05, AUTH-15]
toolVersion: "record-exact-version"
result: "REVIEW"
evidence: "restricted://tool-eval/auth-001"
rating: 3
reviewer: "security-reviewer"
openGaps:
  - "refresh-token flow not automated"
  - "browser test realm differs from external IdP"
~~~

If AUTH-05 has not been run, do not award **5** just because docs explain refresh; record **`NOT_TESTED`** and estimated implementation cost.

## 27. False positives, false negatives, and coverage gaps during tool selection

| Symptom | Possible explanation | Right investigation decision |
|---|---|---|
| Semgrep sees SQL concat in a test helper | Undeployed test code or genuinely unsafe code | Check build/scope and rule path |
| CodeQL flows to a bound SQL query | Path model failed to recognize binding | Inspect API call, guard |
| ZAP sees 500 error disclosure on docs | Tutorial example string | Check resource/type/source |
| ZAP sees 200 JSON errors from GraphQL | Protocol semantics | Inspect `data`/`errors` |
| ZAP misses private APIs | Broken auth/session | `AUTH_INCOMPLETE` |
| OpenAPI imports 20 methods, 5 executed | Parser/import != runtime coverage | Route-method gap |
| Two tenants share one scanner session | Cookie/token interference | Invalid A/B test evidence |
| JWT expires mid-scan | Re-auth not working | Auth coverage gap |
| WebSocket URL seen, messages untested | HTTP handshake only | Message coverage gap |
| CodeQL database extraction fails | No scan occurred | `SCAN_INCOMPLETE` |
| SPA route lacks server HTML links | Traditional spider limitation | Browser crawler/harness |
| WAF blocks test input | Backend sink unreached | DAST false-negative risk |
| ZAP alerts without source trace | Needs correlation with code/logs | `NEEDS_REVIEW` |
| SAST sees SSRF, no callback arrives | Egress denied or insufficient fixture | Distinguish mitigation vs. inconclusive |
| Scanner goes quiet after ruleset change | Rules disabled or altered | Check coverage before closing |

### 27.1. False positives cannot be used as automatic answers

**Scanner confidence, severity, and user dismissal counts** are input metadata; triage requires **evidence, affected version, root cause, guard, and reviewer**. If an alert is genuinely a false positive at one sink, do not disable the entire rule for other sinks.

### 27.2. False negatives can stem from data format mismatches

A tool that fails to send the right `Content-Type` JSON, misses dynamic multipart fields, or cannot decode protobuf can send hundreds of requests without reaching the business handler. That is a **capability/coverage gap**, not necessarily an application bug. Score tools on their ability to construct **valid requests**, not request rate.

### 27.3. Scorecard reliability

If a tool shows many `INCOMPLETE` cases due to unstable staging, do not assign 0 on technical capability. **Separate tool failures, environment failures, and unsupported functionality.** Re-run invalid cases once preconditions are fixed.

## 28. Operational efficiency: cost, integration, and accountability

Choosing solely on “which tool finds more bugs” overlooks:

- Licenses/editions and eligible repositories/targets.
- Runner/CPU/RAM/disk costs for CodeQL extraction or ZAP crawling.
- Time for login/re-auth, data seeding, and preview provisioning.
- Time to triage false positives, write custom rules, and update models.
- Cost to maintain test identities, secret rotation, and report ACLs.
- PR scan latency vs. deeper nightly scans.
- CI exit statuses and failure semantics when a scanner crashes.
- Integration with ticket trackers, SARIF, or SIEM.
- Ownership when an alert spans gateway, app, and identity provider.
- Vendor independence and portability of findings/evidence.
- Official support scope vs. community add-ons/scripts.
- Offline, air-gapped, internal data, or retention requirements.
- Risk of active scanners mutating state or overloading test DBs.

### 28.1. Layered execution instead of one heavy scan per PR

~~~mermaid
flowchart TD
    PR["Pull request"] --> S["Semgrep + CodeQL scoped SAST"]
    S --> U["Unit / integration security tests"]
    U --> P["Ephemeral app with fake A/B data"]
    P --> B["ZAP bounded baseline + API smoke"]
    B --> G{"Gate: health, auth, coverage, findings"}
    G -- "PASS" --> M["Merge review"]
    G -- "FAIL/REVIEW/INCOMPLETE" --> F["Fix or triage"]
    N["Nightly isolated staging"] --> D["Extended authenticated DAST"]
    D --> A["Deep findings + protocol coverage"]
    A --> F
~~~

**Design per risk profile.** A team may run SAST and API auth regressions on every PR, passive ZAP on a subset, and active scanning on nightly isolated staging. Crucially, **never label skipped parts as covered**.

### 28.2. Layer ownership

| Layer | Typical owner |
|---|---|
| Semgrep rules and CodeQL query suites | AppSec + language maintainers |
| Source/build extraction health | Build/CI team |
| API inventory, role fixtures, expected policies | API/service owner |
| ZAP Context/auth/browser configuration | Security QA/AppSec |
| Runtime preview, network, DNS, secrets | Platform/DevOps |
| Findings triage/FP decisions | AppSec + service owner |
| Risk acceptance | Authorized organizational role |
| Regression test maintenance | Service developer + QA |
| Gate policy/exceptions | Security program + engineering leadership |

Each layer needs clear SLAs and escalation; never leave reports unread or let a pipeline stay green when the scanner errors out.

## 29. Tool selection workflow from requirements to decision

A selection cycle can be split into six phases:

~~~mermaid
flowchart TD
    R["1. Application and risk requirements"] --> H["2. Hard gates / trust boundary"]
    H --> I["3. Endpoint inventory + ground-truth fixtures"]
    I --> T["4. Comparable SAST / DAST test runs"]
    T --> E["5. Evidence review + metrics + scorecard"]
    E --> Q{"Acceptance criteria met?"}
    Q -- "No" --> X["Reject / compensate / new PoC"]
    Q -- "Yes" --> S["6. Select stack + rollout"]
    S --> M["Monitor scan health and coverage drift"]
~~~

### Step 1 — Map the application

Record repositories, languages/frameworks, deployed routes, gateways, identity providers, data formats, tenant models, API versions, runtime protocols, and security requirements. Separate **must-haves** such as OIDC re-auth/GraphQL operations from **nice-to-haves**.

### Step 2 — Apply hard gates

Verify permission to handle source/credentials, data residency, scan scope, network egress, runner isolation, and safety controls. If a tool requires sending raw customer data to SaaS against policy, it cannot be chosen regardless of how many findings it reports.

### Step 3 — Create test inventory and ground truth

Build the route-method-role-state matrix, A/B users, A1/B1 resources, positive/negative code fixtures, and internal test stubs. Define expected outputs **before running the tools**.

### Step 4 — Run comparable rounds

- SAST: same commit/rulesets/extraction status, unsafe/safe fixtures.
- DAST: same build, auth identities, scope, synthetic data, request budget, and passive/active level.
- Do not run two active scanners mutating the same DB fixture without resetting.
- Record coverage/permission/tool errors instead of reporting PASS.
- Review each alert by canonical vulnerability instance, not raw duplicate counts.

### Step 5 — Measure and review

Compare TP/FP/FN, triage time, latency, coverage gaps, and operational burden against pre-approved criteria and rubrics.

### Step 6 — Decide and roll out

Select a **tool stack** with owners, versioning, and policies—not just a product name. Pilot on one repository and preview target first; expand only after scan health, auth, and evidence pass. Maintain custom rules, test users, route inventory, false-positive suppressions, and upgrades.

### 29.1. Acceptance assertions must have evidence

~~~text
SAST:
  all required language modules extracted successfully
  expected unsafe fixture detected
  expected safe fixture not misclassified as confirmed
  source-to-sink evidence available
  extraction failures visible

DAST:
  allowed target, app health and fixture READY
  login/re-auth verified with test identities
  A/A and B/B positive controls pass
  A/B and B/A cross-tenant controls deny with no side effects
  required operations were exercised under intended role
  nested JSON input reached target handler
  reports link to build SHA, methods and sanitized evidence

Governance:
  no production secrets or off-scope calls
  hard gates passed
  remaining gaps have owners and approved plan
~~~

This is a **sample criteria list**, not a default policy for every organization. Before a PoC, approve definitions of PASS/FAIL/INCOMPLETE and acceptable risk thresholds.

## 30. Case study: selecting SAST + DAST for a multi-tenant invoice API

### 30.1. Synthetic architecture

A team develops **`billing-api`** in Java/Spring with a TypeScript SPA frontend, PostgreSQL DB, front gateway, and an OIDC test realm. A user may read only invoices belonging to their tenant unless explicitly granted sharing rights.

**Evaluation requirements:**

- SQLi, SSRF, DOM XSS, and exception leakage.
- OIDC test login, bearer API access, and session refresh.
- Cross-tenant GET/PATCH with A/B fixtures.
- OpenAPI, admin-only operations, SPA, and a GraphQL query.
- Fast SAST for PRs, deeper DAST on nightly staging.
- No production source/credentials stored in external reports.

### 30.2. Inventory

~~~text
Public:
  GET  /catalog
  POST /login

REST protected:
  GET    /me
  GET    /invoices/{invoiceId}
  POST   /invoices
  PATCH  /invoices/{invoiceId}
  DELETE /invoices/{invoiceId} [admin]
  POST   /exports [editor]

Additional surfaces:
  GraphQL query invoice(id)
  GraphQL mutation updateInvoice
  SPA /account/invoices navigation route
~~~

The initial REST denominator has **8 REST operations**, yet the two GraphQL operations and the SPA must not be dropped from the overall system inventory. They carry separate metrics due to protocol and semantic differences from REST.

### 30.3. SAST PoC

Suppose on the fixture:

- Semgrep finds an SQL concatenation pattern.
- CodeQL shows a taint path to the same raw SQL sink.
- Both alerts are linked to **one canonical finding** after review.
- Another code variant using `PreparedStatement` is verified as a safe control.
- An A→B authorization bug is missed by generic taint rules.

**Conclusion:** Semgrep/CodeQL provide source and sink signals; business authorization requires runtime test fixtures. Do not count two alerts as two separate vulnerabilities.

### 30.4. Authenticated DAST PoC

ZAP Context is configured via Authentication Tester against the test realm; results must rest on actual HTTP evidence:

~~~text
AUTH-01: login user-A -> /me says A
AUTH-03: A session reused -> still A
AUTH-05: controlled session expiry -> correct re-auth or recorded gap
AUTH-07: user-B session -> /me says B
AUTH-08: A GET invoice-A1 -> A_ONLY_TEST
AUTH-09: B GET invoice-B1 -> B_ONLY_TEST
AUTH-10: A GET invoice-B1 -> denied
AUTH-11: viewer-A PATCH invoice-B1 -> denied, B unchanged
~~~

When ZAP imports OpenAPI, record which methods were actually invoked. If **`DELETE /invoices/{id}`** was not executed because destructive operations are out of scope, record **`EXCLUDED_BY_POLICY`** and designate an alternative test. Never send active deletes to a production DB.

### 30.5. Three possible outcomes

| Scenario | Evidence | Conclusion |
|---|---|---|
| ZAP checks headers and exercises 6/8 REST ops, A/B auth works | Traffic, tests, build SHA | PASS for 6 operations, coverage gaps remain |
| Scanner logs in, yet all private APIs return 401 | HTTP traces, auth failure | `AUTH_INCOMPLETE`, not PASS |
| A reads `invoice-B1` returning B's data, fixture proves owner | Sanitized request/response and owner baseline | CONFIRMED BOLA, release FAIL |

**A tool scoring high on payload parsing yet failing re-auth** may not fit as the primary authenticated DAST tool for this product. Another solution with better auth that needs a supplementary GraphQL harness may satisfy must-haves better.

### 30.6. Sample decision

An evidence-backed conclusion might read:

~~~text
Selected stack for Billing Sandbox:
  Semgrep: fast PR pattern/taint checks, curated rules
  CodeQL: source-sink path queries, nightly/deeper analysis
  ZAP: scoped HTTP passive and approved authenticated active checks
  Integration tests: tenant A/B, role-state and side-effect oracles
  Browser tests: SPA/OIDC login and client route flows
  GraphQL harness: operation/field-level authorization scenarios

Constraints:
  No production target/secret
  Network allowlist
  No active destructive scan without approval
  Scanner health and auth coverage required for PASS
  Report is tied to build SHA/ruleset and redacted
~~~

This is **one feasible combination in the example**, not a statement that every project must choose this exact mix. If current tools or policies differ, use the scorecard and actual PoC results to decide.

## 31. Common distortions and how to classify them

| Symptom | Likely cause | Correct conclusion |
|---|---|---|
| ZAP reports 100 URLs yet only 2 route-methods | Same route with many IDs/query variants | Normalize route coverage |
| OpenAPI imports 30 operations, only GET runs | Imported without valid POST body/auth | Discovery differs from execution |
| GraphQL 1 URL scanned | Operations/resolvers untested | GraphQL coverage gap |
| Scanner logs in 200, `/me` returns anonymous | Session/cookie not retained | `AUTH_INCOMPLETE` |
| Scanner holds token A, sends requests under B | Session contamination | Invalid authorization evidence |
| Token expires, scanner keeps getting 401 | Missing verification/re-auth | `AUTH_COVERAGE_GAP` |
| SAST sees a source-to-sink path | Dataflow path may be unexecuted | Needs code/context review |
| SAST misses a custom HTTP wrapper | Unmodeled source | Possible false negative |
| Semgrep flags multiple helper calls | Same root cause or overly broad rules | Deduplicate/review |
| CodeQL extraction fails | Project not analyzed properly | `SCAN_INCOMPLETE` |
| ZAP sees raw SQL error | Disclosure or SQLi candidate | Verify code/binding, do not jump to conclusions |
| API returns 403 to every user | Possibly broken login or WAF rule | Positive control mandatory |
| BOLA negative case returns 404 | Resource might not exist | B/B positive baseline required |
| HTTP 200 GraphQL contains errors | GraphQL-specific semantics | Inspect `data`/`errors` |
| WebSocket 101 | Messages not yet tested | Message coverage gap |
| gRPC transport 200 | `grpc-status` may have failed | Check trailers/app status |
| JSON scanner reports no issues | App uses unparsed XML/multipart | Data-format gap |
| Passive ZAP misses SQLi | Did not run active SQLi probes | `NOT_TESTED_BY_PROFILE` |
| DAST auth flow redirects to production IdP | Wrong test realm/redirect URI | STOP, scope policy |
| Scanner rate-limited with 429 | Exceeded request budget | Tool/profile mismatch, no brute force |
| Active ZAP alters synthetic data | Destructive test side effects | Reset fixture/rollback |
| Report contains JWT/PII | Broken artifact governance | Restrict/redact, incident if needed |
| High-scoring tool fails data privacy hard gate | Score cannot override policy violation | Reject/non-adopt |
| Tool A/B PoCs ran on different commits | Mismatched ground truth | Rerun, do not compare |
| Some modules did not build | Language/source coverage gap | Remediate build/extraction |
| Tool misses OpenAPI 3.1 construct | Add-on/version lacks full support in profile | Verify versions/test conversion |
| Session A/B share cookie jar | Permission conclusions tainted | Separate contexts and identities |
| Tool treats 0 alerts = PASS despite login failure | CI gate lacks auth check | `INCOMPLETE` |
| DAST responds differently via gateway than SAST expects | Runtime edge config differs from source | Test the right public boundary |
| DAST finds new SPA URL missing from inventory | Stale inventory | Add route/operation |
| Scan status PASS yet report lacks evidence | Insufficient to verify findings | Report completeness gap |

### 31.1. Remediation order when an endpoint is unseen

1. Confirm **app READY** on the right build.
2. Check service URL/port and scanner network access.
3. Check whether the URL is in the inventory and runtime route mapper.
4. Check Context include/exclude rules and redirects.
5. Check user/role/session/CSRF preconditions.
6. Check OpenAPI import and schema version.
7. Check whether the traditional spider can see the route or needs browser/API import.
8. Check server logs/traces to confirm requests reached the handler.
9. If the tool lacks protocol support, move to a test harness or log a gap.
10. Record **`INCOMPLETE`/`COVERAGE_GAP`** with owner and plan; do not disable the gate.

### 31.2. Diagnostic order when dataflow produces false positives

1. Identify actual **source, sink, and propagation**.
2. Check guards/sanitizers in the exact context.
3. Check whether the code path is reachable and deployed in the build.
4. Check branches/feature flags/data types.
5. Check whether the framework/database API truly parameterizes or encodes.
6. Inspect the tool's rule/query model and exclusions.
7. Write a negative control test to prove the guard.
8. Suppress only that specific finding with reviewer and evidence; avoid ignoring entire directories.

### 31.3. Decision flow for “0 alerts”

~~~mermaid
flowchart TD
    A["Report: 0 alerts"] --> B{"Scanner ran successfully?"}
    B -- "No" --> I["SCAN_INCOMPLETE"]
    B -- "Yes" --> C{"Target correct and READY?"}
    C -- "No" --> I
    C -- "Yes" --> D{"Auth and role tests passed?"}
    D -- "No" --> U["AUTH_INCOMPLETE"]
    D -- "Yes" --> E{"Operations/methods/protocols covered?"}
    E -- "No" --> G["COVERAGE_GAP"]
    E -- "Yes" --> F{"Required rules/oracles executed?"}
    F -- "No" --> G
    F -- "Yes" --> P["PASS for defined scope, not proof of no vulnerabilities"]
~~~

### 31.4. Separating scanner errors from application bugs

To avoid opening bogus vulnerability tickets, categorize into:

- **Tool/setup failure:** scanner process crash, proxy/cert import failure, missing report.
- **Test infrastructure failure:** app/DB/IdP not ready, broken fixture seed, gateway routing error.
- **Coverage gap:** missing GraphQL import, unable to log in as admin, unreached SPA state.
- **Application security finding:** request under valid preconditions proves a policy violation.
- **Functional bug:** valid input triggers functional failure without security impact.
- **False positive:** scanner inferred a flaw absent in context, backed by full evidence.

## 32. Scenario exercises and solutions

### Exercise 1 — Choosing the tool with “the most alerts”

**Scenario:** Tool A reports 120 alerts, Tool B reports 30; a manager wants to pick A.

**Answer:** Insufficient. Normalize/deduplicate to vulnerability instances; compare TP/FP/FN on fixtures, evidence depth, scanner health, auth, and endpoint coverage; high alert counts may be noise.

### Exercise 2 — CodeQL points to an SQLi dataflow path

**Scenario:** A path query shows a request parameter reaching JDBC execution.

**Answer:** Review the query builder, parameter binding, and guards on the exact build. A static path is a signal, not automatic proof an endpoint is exploitable.

### Exercise 3 — Semgrep does not see an endpoint

**Scenario:** The team asks why Semgrep did not spider a new API.

**Answer:** Semgrep is SAST and does not crawl HTTP endpoints. It can inspect API source code via rules, paired with ZAP/test harnesses to measure endpoint coverage.

### Exercise 4 — ZAP imports all of OpenAPI

**Scenario:** 25 operations import cleanly, yet 18 POST/PATCH operations return 400.

**Answer:** Import/discovery is not valid execution. Supply schema-valid request fixtures/bodies, authenticated users, then measure method execution and security oracles.

### Exercise 5 — Browser login uses MFA

**Scenario:** The tool cannot automatically complete production WebAuthn flows.

**Answer:** Do not bypass production MFA. Use a test IdP/realm and browser/manual-assisted tests or tiered API tests; document the automation gap.

### Exercise 6 — Session expires mid-scan

**Scenario:** 80% of later requests return 401 yet the scanner exits 0.

**Answer:** `AUTH_COVERAGE_FAILURE`; verify login indicators/auth statistics and run re-auth tests. Exit 0 is not enough for PASS.

### Exercise 7 — Cookie A reused for user B

**Scenario:** ZAP logs requests labeled role B yet `/me` still reports user A.

**Answer:** Session contamination, invalid evidence. Separate Users/Contexts/cookie stores and verify identity before each scenario.

### Exercise 8 — A's GET on invoice B returns 404

**Scenario:** The team concludes there is no BOLA.

**Answer:** Inconclusive if invoice B does not exist. Verify B/B positive baseline first, then A/B negative; for writes, check side effects.

### Exercise 9 — One endpoint, multiple methods

**Scenario:** `GET /orders` was tested; 100% coverage of `/orders` is reported.

**Answer:** Wrong. POST/PATCH/DELETE have distinct actions and permissions, requiring route-method operations plus role/state scenarios.

### Exercise 10 — GraphQL has a single URL

**Scenario:** `/graphql` was spidered once, so the coverage table shows 100%.

**Answer:** Wrong denominator. Use query/mutation/field-resolver operations, variables, and role/tenant tests.

### Exercise 11 — WebSocket 101 treated as successful test

**Scenario:** Handshake returns 101 without sending any messages.

**Answer:** Subscription/publish authorization was not tested. Record a message coverage gap and use a WebSocket-aware harness.

### Exercise 12 — gRPC uses HTTP 200

**Scenario:** The tool sees transport 200 and assumes the RPC succeeded.

**Answer:** Must inspect **`grpc-status`** and trailers, plus protocol service/method/body. Dedicated gRPC tests may be required.

### Exercise 13 — ZAP misses SQLi in Baseline

**Scenario:** CodeQL flags SQLi, ZAP Baseline shows no SQLi alert.

**Answer:** Baseline primarily spiders and runs passive checks, not active SQLi probes. Review code, run integration tests, and run active scans only in authorized labs.

### Exercise 14 — JSON parser fails on nested arrays

**Scenario:** The scanner sends JSON but cannot mutate `items[0].sku`.

**Answer:** Rate format capability `PARTIAL`; consider API schema/import/custom harness, and do not claim nested-field security coverage.

### Exercise 15 — Querying gRPC without OpenAPI

**Scenario:** The team runs ZAP's HTTP spider and reports the entire API was scanned.

**Answer:** Mark `TOOL_GAP`; create a protobuf/service-method inventory and a gRPC test harness.

### Exercise 16 — SAST skips worker module

**Scenario:** CodeQL extraction captures only the frontend, missing the Java worker.

**Answer:** `SCAN_INCOMPLETE`/`COVERAGE_GAP`. Fix build/source extraction; do not infer the worker has zero vulnerabilities.

### Exercise 17 — WAF blocks before handler

**Scenario:** DAST sends unusual inputs and always gets 403 from the WAF.

**Answer:** Does not prove the backend sink is safe; it may only show edge mitigation. Record `reachedHandler=false/unknown` and perform scoped source review/testing.

### Exercise 18 — 100 URL variants of one route

**Scenario:** The crawler finds 100 links with varying IDs and paging queries.

**Answer:** Normalize to route-method and keep scenarios; do not count as 100 distinct endpoints.

### Exercise 19 — Tied scorecard totals

**Scenario:** A and C both score 79/100, yet C fails the data privacy hard gate.

**Answer:** Filter by hard gates first; C is rejected or requires approved mitigation despite tying A on points.

### Exercise 20 — No production data in PoC

**Scenario:** A developer claims synthetic evaluation is pointless without copying the real DB.

**Answer:** Never copy production PII. Build representative synthetic fixtures preserving schemas/states/data classes needed for testing and verify test design.

### Exercise 21 — SQL error alert on documentation page

**Scenario:** ZAP flags a literal stack trace inside a tutorial page.

**Answer:** Likely a false positive; verify whether the response is documentation or a runtime error, and record review evidence.

### Exercise 22 — Same SQLi reported by two SAST tools

**Scenario:** Semgrep and CodeQL report the same SQL sink in the same file.

**Answer:** Deduplicate into one canonical instance after review while keeping both evidence items; do not raise severity because two alerts fired.

### Exercise 23 — Missing inventory

**Scenario:** ZAP reports 200 requests, yet the total number of API routes is unknown.

**Answer:** Reliable coverage cannot be computed yet. Assemble OpenAPI, route maps, gateway config, and traffic inventories first.

### Exercise 24 — Rate limit locks test account

**Scenario:** Active scanning uses one user to send too many login requests.

**Answer:** Stop/cap requests, establish test realm policies, avoid brute-forcing or bypassing production rate limits; record safety failure/`INCOMPLETE`.

### Exercise 25 — Concluding from a sales scorecard

**Scenario:** A vendor scores high yet custom OAuth flows and GraphQL mutations remain untested.

**Answer:** Record `NOT_TESTED` and organize a PoC; never assign `VERIFIED` points solely from docs.

### Exercise 26 — Tool scans cleanly yet report leaks JWT

**Scenario:** Report exports raw `Authorization` headers to a publicly shared system.

**Answer:** Violates the data governance hard gate. Block the public artifact, redact/revoke tokens, and assess exposure; pick another tool/config if unfixable.

## 33. Self-assessment questions

**Q1.** Why should Semgrep/CodeQL not be scored 0 for lacking browser login?

**A:** Because they are SAST; they must be evaluated on source/dataflow/query models and CI, whereas browser sessions belong to DAST/harnesses.

**Q2.** What are the three evaluation axes of this lesson?

**A:** Data analysis capability, authentication/session continuity, and endpoint coverage across exact operations/roles/states.

**Q3.** How does discovered/imported differ from exercised?

**A:** Discovered means the scanner knows an operation may exist; exercised means a valid HTTP request hit the right build/role/preconditions.

**Q4.** How does validated differ from exercised?

**A:** Validated includes expected/observed assertions, evidence, and verification of security side effects per the test plan.

**Q5.** Why is a single `GET /invoices/{id}` insufficient to test BOLA?

**A:** Existing A/B resources, own-positive controls, and cross-tenant-negative controls are required; writes also require state checks.

**Q6.** Does a scanner reporting 0 alerts prove the application is secure?

**A:** No; consider scanner health, auth, rules, endpoint/method/data-format coverage, and false negatives.

**Q7.** Why does OpenAPI import not automatically yield 100% endpoint coverage?

**A:** Import does not guarantee schema-valid HTTP requests, proper login, successful execution, or security oracles.

**Q8.** How many endpoints does GraphQL have if only `/graphql` exists?

**A:** There may be one URL, but the security operation denominator must count queries, mutations, and fields/resolvers per a risk-based inventory.

**Q9.** What does a CodeQL path prove?

**A:** A potential flow under the static model; it does not automatically prove runtime exploitability.

**Q10.** What happens if a taint sanitizer model is wrong?

**A:** It can produce false negatives by treating unprotected data as sanitized, or false positives by ignoring real guards.

**Q11.** What should be done if login succeeds yet requests always return 401?

**A:** Mark `AUTH_INCOMPLETE`; inspect cookie/header management, auth verification, re-auth, and job user context.

**Q12.** If production auth uses MFA, can it simply be turned off?

**A:** No; use an authorized test identity realm or manual-assisted flow and document the gap.

**Q13.** Does a WebSocket 101 handshake cover message-level auth?

**A:** No; subscriptions, publishes, and session changes require separate tests.

**Q14.** What do precision and recall measure?

**A:** Precision is the fraction of reported alerts that are true; recall is the fraction of known positive fixtures detected.

**Q15.** Should 75% recall from a sandbox be extrapolated across the entire Internet?

**A:** No; the number applies strictly to that fixture set, scope, rule pack, and test conditions.

**Q16.** If the data privacy hard gate fails, is an overall score of 95/100 enough?

**A:** No; reject or obtain an approved compliance mitigation first.

**Q17.** How do ZAP Baseline and active DAST differ?

**A:** Baseline performs spidering and passive analysis; active DAST sends test payloads that may alter state, requiring approval and a sandbox.

**Q18.** Does a 403 response for all users mean the guard is solid?

**A:** Not yet; all sessions may be broken. A positive authorized baseline is needed for negative tests to be meaningful.

**Q19.** Which criteria separate tool failures from application vulnerabilities?

**A:** Scanner status, environment readiness, authentication verification, request handler reachability, and policy evidence.

**Q20.** When should you add a tool instead of replacing an existing scanner?

**A:** When a surface/protocol or oracle is unsupported by the current tool (gRPC, GraphQL fields, BOLA, SPA browser flows) and a complementary integration harness fits better.

## 34. Checklist for evaluating data, authentication, and endpoint capabilities

### A. Requirements and scope

- [ ] Identified application, source commit/build, frameworks/languages, and environments.
- [ ] Described trust boundaries, data classifications, and target risk classes.
- [ ] Recorded mandatory protocols: REST/JSON, XML, GraphQL, WebSocket, gRPC, or async.
- [ ] Built API/route-method inventory, including admin and feature-flag routes.
- [ ] Defined auth methods, roles, tenants, and required security scenarios.
- [ ] Defined permitted scan targets/paths/methods and excluded endpoints.
- [ ] Set time/CPU/request-rate budgets for each test type.
- [ ] Established must-have hard gates before weighted scoring.
- [ ] Scope/identities/test data are authorized and free of real PII.

### B. SAST data analysis

- [ ] Semgrep/CodeQL runs on the target languages, modules, and build/extraction setup.
- [ ] Tool version, rule/query pack, and exclusions are recorded.
- [ ] Positive/negative code fixtures have independent ground truth.
- [ ] Rules recognize required HTTP/queue/DB sources.
- [ ] Rules understand relevant SQL/HTML/HTTP-client/command sinks.
- [ ] Tested propagation across helpers, fields, and custom libraries.
- [ ] Sanitizers/barriers reviewed beyond function names.
- [ ] Compared false positives and false negatives on suitable fixtures.
- [ ] Path evidence retained for reviewers to trace source→sink.
- [ ] Distinguished test-only code from deployed code.
- [ ] Scan extraction failures are never treated as zero vulnerabilities.
- [ ] SAST findings linked with dynamic validation where needed.

### C. DAST data analysis and format support

- [ ] Actual HTTP requests/responses recorded against the right source build.
- [ ] Query/path/header/cookie/form/JSON body fields tested in a controlled way.
- [ ] Nested JSON arrays and missing/null/wrong types tested.
- [ ] Multipart/file uploads tested only with safe test files and quotas.
- [ ] XML/GraphQL payloads tested when in scope.
- [ ] SPAs discovered via appropriate browser/client crawlers/harnesses.
- [ ] WebSocket/gRPC covered with protocol-specific tools if missing from core scanner.
- [ ] Error responses, redirects, and headers reconciled with final gateway behavior.
- [ ] Request/response evidence and security assertions captured, not just report counts.
- [ ] Body/field mutation tests do not unexpectedly break authentication/CSRF.
- [ ] No active DAST run out of scope or mutating real data.
- [ ] HTTP 500 never used automatically as proof of SQLi.

### D. Authentication and authorization

- [ ] Context/login/Users/session management configured properly.
- [ ] Authentication Tester or test harness confirms true identity.
- [ ] Positive `/me` and own-resource requests pass before scanner runs.
- [ ] Scanner detects logout/session expiry.
- [ ] Re-auth/token refresh works on test realm or gap is documented.
- [ ] A/B identities maintain separate cookie/token stores.
- [ ] No hard-coded passwords/JWTs in repositories/plans/reports.
- [ ] OAuth/OIDC redirects and scopes stay within the authorized test IdP.
- [ ] MFA/CSRF never disabled just to make scanning run.
- [ ] Tested anonymous vs. viewer/editor/admin roles.
- [ ] Tested cross-tenant A/B and object/resource ownership.
- [ ] Checked for no side effects on denied write requests.
- [ ] If only manual authentication works, re-auth automation limits clearly reported.
- [ ] Never counted 401 responses as successfully exercised private endpoints.

### E. Endpoint discovery/coverage

- [ ] Inventory synthesized from OpenAPI, route maps, GraphQL schemas, and runtime evidence.
- [ ] Used route templates rather than counting individual path IDs/query variants.
- [ ] Counted HTTP methods separately.
- [ ] GraphQL operations/fields not collapsed into a single URL.
- [ ] WebSocket messages and gRPC methods inventoried separately if needed.
- [ ] Discovered/imported metrics have explicit denominators.
- [ ] Executed route-method metrics derived from HTTP traces.
- [ ] Validated security scenario metrics include assertions.
- [ ] Risk-weighted coverage computed with pre-approved weights if required.
- [ ] Out-of-scope routes labeled `EXCLUDED_BY_POLICY` with compensating checks.
- [ ] Endpoints absent from the running build labeled `NOT_DEPLOYED`.
- [ ] OpenAPI import never automatically counted as validated.
- [ ] SPA/async/feature flags and authorization states considered.
- [ ] Coverage gaps assigned owners, plans, and deadlines.
- [ ] Method exists to reconcile scanner history against gateway/app route evidence.

### F. Scorecard, governance, and CI/CD

- [ ] Tools compared under identical scan mode, commit, credentials, and test budget.
- [ ] Hard gates for safety/privacy/auth/required protocols applied before scoring.
- [ ] SAST scored on SAST tasks, DAST on DAST tasks.
- [ ] Ratings 0–5 backed by test cases and restricted evidence links, not marketing.
- [ ] Weighted scores computed accurately with assumptions, reviewers, and versions logged.
- [ ] Canonical finding deduplication prevents double-counting alerts.
- [ ] False-positive dismissals reviewed and scoped.
- [ ] CI distinguishes `PASS`, `FAIL`, `REVIEW`, `INCOMPLETE`, `COVERAGE_GAP`.
- [ ] Scanner health, report parsability, and verified authentication act as gates.
- [ ] Scanner errors or login failures never treated as 0 findings.
- [ ] Artifacts and logs enforce ACLs, redaction, retention, leaking no PII/tokens.
- [ ] Policies cover test secrets, test account rotation, and scope.
- [ ] Service owner, security triager, and CI/platform owner assigned.
- [ ] Schedule exists for updating scanners, add-ons, rule packs, and custom test fixtures.
- [ ] After fixes, retests run on the exact build to confirm no recurrence.
- [ ] PoC summary states `VERIFIED`, `PARTIAL`, `UNSUPPORTED`, `NOT_TESTED` clearly.
- [ ] Tool-stack selection decision has an approver and re-evaluation criteria.

## References

- [Semgrep — Taint analysis overview](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — sources, sinks, propagation, sanitizers, and taint mode.
- [Semgrep — Writing custom rules](https://semgrep.dev/docs/writing-rules/overview/) — rules, pattern matching, and rule quality foundations.
- [CodeQL — Analyzing data flow in Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/) — local/global dataflow, taint tracking, and path queries.
- [CodeQL — Analyzing data flow in JavaScript and TypeScript](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-javascript-and-typescript/) — source/sink analysis in frontend/backend JS.
- [CodeQL Documentation](https://codeql.github.com/docs/) — queries, CI, extraction, and SARIF.
- [OWASP ZAP — Authentication Methods](https://www.zaproxy.org/docs/desktop/start/features/authmethods/) — authentication mechanisms in Context.
- [OWASP ZAP — Users](https://www.zaproxy.org/docs/desktop/start/features/users/) — Users, sessions, and authenticated requests.
- [OWASP ZAP — Authentication Helper](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/) — auto-detect, browser/client scripts, diagnostics, and Authentication Tester.
- [OWASP ZAP — Authentication Tester](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/auth-tester/) — configuring and verifying login.
- [OWASP ZAP — Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — verifying logged-in/logged-out states.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plans, contexts, jobs, and CLI.
- [OWASP ZAP — Automation Framework Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) — auth configuration and statistics verification.
- [OWASP ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — importing/scanning REST APIs.
- [OWASP ZAP — OpenAPI Automation](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) — openapi job and targetUrl.
- [OWASP ZAP — GraphQL Automation](https://www.zaproxy.org/docs/desktop/addons/graphql-support/automation/) — importing GraphQL schemas/operations.
- [OWASP ZAP — Spider Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/) — traditional spider and limitations.
- [OWASP ZAP — Requestor Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-requestor/) — specific requests and responseCode.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scoping and testing methodology.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — reference for API authz and asset inventory.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — standard for describing REST API operations.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — methods, statuses, and response semantics.
- [IETF RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html) — bearer credentials and WWW-Authenticate.
- [GitHub — Code scanning documentation](https://docs.github.com/en/code-security/code-scanning) — SARIF/alerts and repository triage integration.

**Remember:** **select tools based on proven capability in your own environment**, not on rule or alert counts in brochures. **SAST** proves source→sink analysis capability, **DAST** proves request/response and runtime behavior within a specific auth context, and **endpoint coverage** requires an inventory, a route-method-role-state denominator, and security oracles. An imported URL does not mean tested; a successful login does not prove re-auth or tenant isolation; a report with 0 alerts does not prove 0 vulnerabilities. Choose a **combination of Semgrep, CodeQL, ZAP, and security test harnesses** guided by hard gates and evidence-backed scorecards, then sustain scan health, privacy, triage, and CI/CD regression.
