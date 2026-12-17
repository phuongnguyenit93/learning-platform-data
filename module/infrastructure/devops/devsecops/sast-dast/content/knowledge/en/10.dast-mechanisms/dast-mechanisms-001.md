# Dynamic Testing Through the Interfaces of a Running Application

## Lesson Objectives

**DAST (Dynamic Application Security Testing)** evaluates the security of an application **once the application has been deployed and is handling real interactions**. Instead of only reading source code, the tool sends requests to the interfaces that the application exposes, observes the responses, and looks for signs of insecure behavior. Interfaces here can be web pages in a browser, forms, HTTP APIs, login flows, upload features, or endpoints serving mobile apps; not just buttons visible on the screen.

This lesson belongs to the **DAST Mechanisms** chapter of the **DEVSECOPS_SAST_DAST** module. The module guides learners on distinguishing **SAST** (source code analysis with Semgrep, CodeQL) from **DAST** (testing a running application, typically with OWASP ZAP), verifying alerts, handling false positives, and integrating checks into CI/CD.

After completing this lesson, you can:

- Explain how DAST tests through **requests, responses, login sessions, and application state**.
- Distinguish between application surface discovery, **passive scanning**, and **active scanning**.
- Build testing flows for web UIs and APIs, including when JavaScript or authentication is required.
- Read DAST evidence and evaluate when a result is a true finding, a suspected issue, or caused by environment configuration.
- Set scope, data, and load limits for safe testing.
- Coordinate ZAP with SAST and CI/CD without mistaking a single scan pass for an absolute guarantee of security.

## 1. DAST Views the Application from the Outside

Imagine an e-commerce application already running on staging. Customers visit the search page, submit login requests, view their cart, and then create an order. DAST approaches those **active entry points** and observes how the system processes data.

| Perspective | SAST | DAST |
| --- | --- | --- |
| Direct target | Source code, configuration, and program models | Running application along with authorized interfaces |
| Inputs | Repository, commits, rules, build/extraction process | URLs/APIs, test accounts, parameters, requests, sessions, and test data |
| Primary analysis | Dangerous code patterns and data paths in code | HTTP responses, cookies, headers, redirects, and observable behavior |
| Prerequisites | Access to code in scope; some tools require a build | Application reachable from the scanner; clear target and testing authorization |
| Strengths | Finds root causes in code, including paths not yet invoked | Detects issues manifested in configuration and runtime behavior |
| Limitations | May lack deployment or environment context | Does not inherently know all internal code, databases, or processing paths |
| Example tools | Semgrep, CodeQL | OWASP ZAP |

DAST is often called a **black-box** approach because it does not require permission to read source code. When testers have additional information about APIs, accounts, or architecture, it can also be deployed in a **gray-box** manner. What matters is not the black-box label, but that **results are based on behavior observed through the interfaces of the deployed application**.

**No findings** does not prove an application is secure: the scanner may not have discovered the path, may not have logged in with the right role, may not have reached the feature, or may not have run the appropriate checks.

## 2. What Do "Application Interfaces" Include?

DAST interacts with the places where an application receives or returns data:

| Interface | Example | What to observe |
| --- | --- | --- |
| HTML pages | Search page, product details | Returned content, data encoding, security headers |
| Forms | Login, profile update, search | Parameters, cookies, CSRF, validation, redirects |
| REST APIs | GET /api/items, POST /api/cart | JSON, status, authentication, authorization, input handling |
| Other APIs | GraphQL, SOAP, or custom APIs | Schema, operations, nested data, auth mechanisms |
| SPA applications | React, Vue, Angular with client-side routes | APIs called via JavaScript, UI state, dynamic behavior |
| WebSocket / tool-supported protocols | Real-time events | Sessions, sent/received data, and actual observability |
| File upload/download | Avatar images, reports | File types, access permissions, how the app processes and returns content |
| Multi-step flows | Shopping cart, MFA, sandbox checkout | State, tokens, permissions, and business impact |

One should not infer that a tool can automatically test all of the interface types above in full. **Support depends on the version, add-ons, configuration, and how the application is deployed**. If a scanner primarily works over HTTP but a feature operates only over a specialized channel, appropriate tools or tests must be added.

### Interfaces Are Not Synonymous with the Visual Surface

A web page may have only a single "Lookup" button, yet when clicked, the browser sends requests to multiple API endpoints. Conversely, an internal API endpoint may have no button in the UI but still be called by a mobile app. **DAST scope must account for endpoints serving the application**, not only URLs discovered by clicking menus.

## 3. How a DAST Run Works

A controlled scan typically includes the following steps:

~~~mermaid
flowchart TD
    A["Confirm authorization, URLs, environment, and limits"] --> B["Start staging application and check health"]
    B --> C["Create sessions and test data"]
    C --> D["Discover interfaces: crawl, API spec, known flows"]
    D --> E["Observe requests/responses and passive scan"]
    E --> F{"Is active scan permitted?"}
    F -->|No| H["Summarize evidence and coverage"]
    F -->|Yes, within scope| G["Send active probes with limits"]
    G --> H
    H --> I["Verify findings, false positives, and risks"]
    I --> J["Fix, regression test, and report to CI/CD"]
~~~

These stages **differ in their level of interaction**:

1. **Preparation:** define the permitted scope, synthetic data, test accounts, rate, and stop conditions.
2. **Discovery:** collect paths and parameters through links, forms, API documentation, or legitimate usage flows.
3. **Passive observation:** analyze collected HTTP messages to identify notable configurations or responses.
4. **Active testing:** send additional test requests to observe reactions when inputs or state change; perform only when approved.
5. **Verification and remediation:** review evidence, reproducibility, impact, confidence level, and technical root cause.

**Passive scan does not mean zero traffic is generated for the entire job.** The passive analysis step itself does not need to send active payloads, but **the spider/crawler used to collect requests still generates HTTP traffic**; if an automated browser is used, it can also trigger behaviors executed by JavaScript.

## 4. DAST's Unit of Observation: HTTP Requests and Responses

When a user submits a search query, the scanner can observe a request:

~~~http
GET /search?q=training HTTP/1.1
Host: staging-shop.example.test
Accept: text/html
Cookie: session=REDACTED_TEST_SESSION
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: no-store

<html>
  <body>
    <p>Results for: training</p>
  </body>
</html>
~~~

This is a hypothetical example; the hostname uses the **.test** domain for illustration and is not a target to scan. From the request/response pair, the reader can deduce:

- **The path** `/search` and **parameter** `q` are entry points that the scanner can test.
- **The session cookie** determines which user the server identifies; real tokens must not be recorded in widely shared documents or logs.
- **Status 200** indicates the request was processed at the protocol level; it does **not** prove the feature is secure.
- **Content-Type** helps determine how the browser interprets the returned data.
- **The response HTML** may reflect input data; string reflection alone does not prove XSS.

Another request might send JSON:

~~~http
POST /api/cart/items HTTP/1.1
Host: staging-shop.example.test
Content-Type: application/json
Authorization: Bearer REDACTED_TEST_TOKEN

{"productId":"test-product-01","quantity":1}
~~~

This case **mutates the state** of the shopping cart. Scanners or crawlers must not assume every POST is harmless. If resent multiple times, item quantities or record counts can change. Therefore, for data-mutating features, dedicated accounts, cleanable fixtures, and a total request cap must be used.

### What Should Be Read in a Response?

| Signal | Useful interpretation |
| --- | --- |
| Status 200, 201, 204 | Operation may have succeeded; inspect content and state |
| Status 301, 302, 307, 308 | Redirect present; check whether the destination is within scope |
| Status 401 | Unauthenticated or invalid authentication; session may be lost |
| Status 403 | Unauthorized according to endpoint checks; test with the right role and flow |
| Status 429 | Rate limiting active; slow down and honor Retry-After when present |
| Status 5xx | Server-side or intermediary error; verify repeatability and impact |
| Set-Cookie | Check attributes such as Secure, HttpOnly, SameSite according to functionality |
| Security headers | Check appropriate configuration such as CSP, HSTS in an HTTPS context |
| Body/JSON | Check returned data, error structure, and sensitive information |

Do not draw security conclusions from **a single status code**: an HTTP 403 does not guarantee every endpoint enforces permissions properly; an HTTP 500 may also stem from an ordinary application bug, not necessarily a vulnerability.

## 5. Discovering Paths Before Testing

DAST can only test interfaces that the scanner **knows about and can reach**. Therefore, the discovered surface significantly determines the value of the results.

### 5.1. Crawling from Links and Forms

A traditional crawler typically starts from a specified URL and follows matching links and forms within scope. It may find paths such as:

~~~text
/
/products
/products/123
/search?q=training
/login
/account/profile
~~~

Common limitations:

- Paths that do not appear in HTML links are not discovered.
- Pages requiring login may return the login form instead of business content.
- An SPA application may generate paths when JavaScript executes; a simple HTML crawler will miss them.
- Flows requiring multiple actions or anti-CSRF tokens are not easily discovered automatically.
- Administrative endpoints, internal APIs, and legacy API versions may not appear in normal navigation.

### 5.2. Discovery Using a Browser and JavaScript

For SPAs, browser actions must be simulated or recorded in an environment authorized for testing. OWASP ZAP provides mechanisms/addons for discovering dynamic applications, including **AJAX Spider**; actual capabilities depend on installation and tool version.

An automated browser can trigger:

- Fetch/XHR calls to APIs after the page finishes loading.
- Logging in, obtaining new tokens, updating session state.
- Submitting forms or clicking buttons that mutate data.
- Navigating to third-party domains.

Therefore, **unbounded JavaScript crawlers should not be run on production**. Pre-select permitted flows and set action, data, and time limits.

### 5.3. Importing API Specifications and Adding Known URLs

For APIs, documentation such as **OpenAPI** can supply routes, methods, parameters, and schemas that an HTML crawler cannot find. Some tools support importing OpenAPI, GraphQL, or corresponding specifications.

Importing an API spec does not mean the scanner has successfully accessed all endpoints:

1. Verify that the base URL points to authorized staging, not unplanned production.
2. Provide test accounts/tokens for operations requiring authentication.
3. Prepare prerequisite data: product IDs, test orders, appropriate tenants.
4. Check which requests are actually sent and which receive 401/403 or schema errors.
5. Exclude destructive features and real transactions from active testing.

### Discovery Results Should Be Measured

| Metric | Meaning |
| --- | --- |
| Known in-scope URLs/routes | Expected surface size |
| URLs/routes found by crawler | Preliminary discovery coverage |
| Successful requests per role | Did it traverse sessions and permission boundaries? |
| OpenAPI operations validly invoked | Portion of the API the scanner actually touched |
| URLs returning 401/403/out-of-scope redirects | Areas needing improved auth or configuration |
| Special business flows tested | Coverage of critical functionality beyond URL counts |

More URLs counted is not automatically better: an API with many parameter values can generate thousands of distinct URLs while still testing only one type of behavior.

## 6. Passive Scanning and Active Scanning

These are two mechanisms that must be clearly distinguished before configuring ZAP:

| Aspect | Passive scanning | Active scanning |
| --- | --- | --- |
| Principle | Analyzes already-observed messages | Sends additional test requests or payloads |
| Requires extra interaction? | The passive analyzer itself does not actively send tests | Yes |
| Example signals | Missing headers, cookie attributes, misconfigurations exposed via responses | Checks how the application reacts to input changes |
| Operational risk | Low during analysis; however, the source crawler/traffic still has impact | Can generate load, mutate data, trigger background processing |
| Authorization to run | Still requires permission to observe and crawl the target | Requires explicitly approved scope and active test level |
| Conclusive power | Limited by available responses | Provides additional runtime evidence but still has false positives/negatives |

### 6.1. Passive Example: Cookie Attributes

Suppose an API returns:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=REDACTED_TEST_SESSION; Path=/; HttpOnly
~~~

This cookie lacks the **Secure** attribute in the example. The scanner may raise an alert. The triager needs to check:

- Is this cookie used for a **sensitive session**?
- Is the URL served over HTTPS? Does a reverse proxy or gateway attach/modify cookie attributes before reaching the browser?
- At which layer of the system was the response data in the report observed?
- Does the same issue exist in the release environment or only on staging?

If this is an authentication cookie sent to browsers over HTTPS and lacks Secure along the real response path, adding the Secure attribute is usually the appropriate remediation. However, **a cookie alert does not prove session hijacking has occurred**.

### 6.2. Active Example: Testing Input Handling

For a search endpoint, the scanner may alter test parameter values, observe responses, and compare how the application handles unusual data. Indicators such as input data appearing in an unencoded location, abnormal server errors, or improper behavior can lead to alerts requiring verification.

An **exploratory** probe is not sufficient to conclude exploitability. For example:

- A value reflected in HTML may already be properly encoded and **does not create XSS**.
- A database error may reflect an input-handling bug without proving **SQL injection** by itself.
- Merely seeing different behavior between two requests does not prove **authorization bypass** by itself.

It is necessary to inspect the request, response, page context, data type, confidence level, and appropriate reproduction steps. Do not use destructive payloads or real customer data to "prove" an alert.

## 7. Authentication, Sessions, and Authorization Affect Coverage

An unauthenticated scanner typically sees only public pages. However, vulnerabilities may reside in the shopping cart, account management, reports, or role-specific APIs. For valid testing, **test identities** and session control must be prepared.

### 7.1. States to Consider

| State | Typical functional scope | Useful checks |
| --- | --- | --- |
| Anonymous | Public pages, login, registration | Headers, public inputs, redirects, exposed information |
| User A | Tenant/user A's profile and orders | Authorization and access limited to A's permitted data |
| User B | Profile and orders different from A | Cross-check ownership boundaries between A/B with synthetic data |
| Test Staff / Admin | Approved administrative functions | Verify permission policies without touching real data |
| Expired session | Endpoints requiring login | 401/redirect handling; must not continue with old privileges |

To verify permissions, at least two test accounts with distinct relationships are usually needed—not simply changing an ID value using a single fully privileged account.

### 7.2. Maintaining a Session for the Scanner

In real applications, authentication may involve session cookies, Bearer tokens, CSRF tokens, OAuth/OIDC, or MFA. ZAP and orchestration tools may need configuration of **context, users, authentication method, logged-in/logged-out state detection**, and token refresh mechanisms when needed.

Common configuration mistakes:

- Token expires, all requests return to login, yet the job still reports success.
- Scanner omits the CSRF token, receives many HTTP 403s, and never reaches business logic.
- Using an admin account to scan everything misses authorization flaws for lower-privilege roles.
- Sharing one account across multiple jobs causes self-lockouts or state overwrites.
- After login, the application redirects to a third-party IdP outside the approved scope.

**Do not dismiss 401/403 as ordinary noise.** Verify whether the request was blocked as expected or because the scanner lost its session. Do not put real usernames/passwords or tokens into committed configuration files; use a secret store and dedicated test data.

### 7.3. Stateful Business Flows

Testing an add-to-cart API may require a valid session, an existing product ID, and a valid quantity. If the scanner sends stateless random requests, the results reflect only **input error paths**, not real purchasing functionality.

A sound plan is:

1. Create a test tenant and test accounts.
2. Log in via the approved flow.
3. Create or select appropriate fixture data.
4. Execute a valid request to confirm the function works.
5. Run the approved checks and monitor impact.
6. Delete test data or reset the environment according to the runbook.

Do not automatically execute real payment steps, send SMS/emails to users, or delete production accounts.

## 8. Deployment Context Produces DAST Findings That Differ from SAST

DAST tests the combination of **application code + deployment configuration + middleware + runtime data and state**.

| Component | Example risk revealed only at runtime | Why SAST alone may not suffice |
| --- | --- | --- |
| API gateway / reverse proxy | Missing or misconfigured security headers | Production config may live outside the app repository |
| Session and cookies | Issued cookies lack proper attributes | May be set or overridden at the gateway |
| TLS and redirects | Incorrect HTTP-to-HTTPS redirects, cross-scheme endpoints | Depends on ingress, CDN, certificates, and routing |
| Debug / error configuration | Response leaks stack traces or unnecessary details | Appears only with specific profiles, data, or runtime state |
| Authorization | A real role accesses the wrong resource | Depends on accounts, tenants, data state, and services |
| Service interactions | Input processed across multiple backends causes errors | May depend on deployed versions or real data |

That **does not mean DAST always sees the full root cause**. For instance, if a missing security header is detected, determine whether the configuration belongs in Spring, nginx, the API gateway, or the CDN before fixing it. If indicators of SQL injection are found, read the code and query or run appropriate tests to confirm the root cause.

## 9. Limits, Authorization, and a Safe Testing Environment

DAST sends requests to active services, so it must adhere to **testing authorization**. Seeing a hostname in source code, DNS, or an HTML page does not grant permission to scan that hostname.

### 9.1. Scope That Must Be Explicitly Documented

- **Scheme/host/port**: e.g., HTTPS on a defined staging hostname.
- **Paths and methods**: which GET/POST operations are permitted on which features.
- **Environment and timing**: isolated staging/test; agreed testing window.
- **Identities**: test accounts and roles, dedicated tenant.
- **Test types**: crawl, passive, active, and excluded rules.
- **Budget**: RPS, concurrency, maximum requests, timeouts, retries.
- **Prohibited data and actions**: real payments, sending notifications, data deletion, or unauthorized partner APIs.
- **Approver and stop-scan contact**.

### 9.2. Redirects and External Resources

A login flow may redirect to an IdP domain; a checkout page may point to a provider's API; a CDN may use multi-tenant infrastructure. The scanner must **stop discovering or sending probes at unapproved boundaries**, even when that URL is referenced by the application.

Separate:

1. Interfaces owned by the organization and authorized for testing.
2. Third-party services where only integration from the application is observed.
3. Separately approved vendor sandboxes, if any.

Do not automatically expand scope from a redirect URL or wildcard to other IPs, subdomains, or infrastructure.

### 9.3. Stop Conditions

| Signal | Safe reaction |
| --- | --- |
| Scanner touches an out-of-scope host or endpoint | Stop/restrict immediately, review logs, and notify the owner |
| Many HTTP 429s or Retry-After responses | Throttle down/pause; do not increase workers |
| Abnormal spike in 5xx or p95 latency | Reduce load, check metrics, stop if sustained |
| CPU, database connections, or queues exceed thresholds | Stop per runbook to protect the service |
| Real transactions, unintended data changes, or account lockouts occur | Stop immediately and handle via incident procedure |
| Total requests, time, or budget exhausted | Terminate and clearly record incomplete scan coverage |

Concurrency limits differ from RPS limits. With multiple scanners or multiple runners, each job limiting itself to 2 RPS can still accumulate excessively. A shared scheduler or sequential execution is required.

## 10. Guided Practice with OWASP ZAP

**OWASP ZAP** is a web security proxy and testing platform. It can observe traffic when a browser or application sends requests through the proxy, discover URLs, perform passive scanning, and run configured active scanning checks.

### 10.1. Observing via Proxy in a Test Environment

A sound workflow:

1. Start the **staging application** and verify health.
2. Open ZAP or a runner environment with ZAP integrated; configure the proxy only for the **test browser/account**.
3. Log in with a test identity; exercise approved features.
4. Inspect the Sites tree, requests, responses, cookies, and headers.
5. Review passive alerts and confirm the corresponding URLs/roles.
6. If permitted, run a **bounded** crawl or active scan on the proper context.
7. Export the report, store evidence with sensitive data redacted, and clean up the environment.

For HTTPS traffic passing through the proxy, inspecting content requires the test browser or client to trust the proxy's CA according to proper procedure. **Do not install a test CA on real users' machines**, do not broadly disable TLS verification, and do not use production user sessions for scanning.

### 10.2. Conceptual Example of a Baseline Command

Some ZAP distributions provide the **zap-baseline.py** script to spider a target, analyze passive findings, and output a report. Illustrative example:

~~~bash
# ILLUSTRATION ONLY: replace host with an authorized staging target.
# Verify ZAP CLI/version, network, and report output location before running.
zap-baseline.py -t https://staging-shop.example.test -r zap-report.html
~~~

The command above is meaningful only in an environment where the script is installed and the target is reachable. The host **example.test** is a fictional placeholder. **Baseline does not mean "zero traffic"**: the spider step still sends requests. Likewise, a baseline scan is not equivalent to a full active scan. Depending on version and organizational policy, the **ZAP Automation Framework** can be used to configure contexts, crawling, authentication, passive/active scanning, and reporting.

### 10.3. Defining Scan Policy Before Running

The following manifest is an **internal governance template**, not a configuration that ZAP natively understands. The pipeline or operator must map these values to the tool according to the version in use.

~~~yaml
test_plan:
  application: demo-shop
  environment: isolated-staging
  owner: shop-platform
  approval: SEC-DAST-EXAMPLE
  target:
    scheme: https
    host: staging-shop.example.test
    allowed_paths: ["/", "/search", "/api/products", "/api/cart"]
    excluded_paths: ["/api/payment/live", "/admin/delete"]
    follow_redirects_outside_scope: false

  identity:
    role: test-customer
    account_source: ci-secret-store
    data_scope: synthetic-tenant

  discovery:
    sources: [browser-recorded-flow, approved-openapi]
    javascript_crawl: "only-approved-user-flows"

  scanning:
    passive: true
    active: "requires-separate-approval"
    max_requests_per_second: 2
    max_in_flight: 2
    max_total_requests: 500
    max_duration_minutes: 15

  stop_if:
    - out_of_scope_request
    - unexpected_real_transaction
    - service_health_regression

  reports:
    evidence: redact-secrets
    include_coverage: true
    retention: follow-organization-policy
~~~

The template only describes **testing intent**. Do not use a YAML key unsupported by the tool and assume it guarantees request limits. Verify via logs/gateway that the scanner actually respected scope and quotas.

## 11. Reading and Verifying a DAST Alert

Suppose ZAP reports a session cookie missing the Secure attribute on staging. A verification ticket should contain:

~~~text
Tool           : OWASP ZAP
Environment    : staging
Target         : https://staging-shop.example.test/account
Rule           : Cookie without Secure attribute (illustrative)
Request        : GET /account with test session
Response       : Set-Cookie: session=REDACTED; Path=/; HttpOnly
Observed role  : test-customer
Status         : Needs verification
Evidence       : redacted request/response, timestamp, deploy version
~~~

Verification workflow:

1. **Confirm location:** are the hostname, path, environment, and timestamp within scope?
2. **Read the evidence:** does the response actually issue a sensitive cookie missing Secure, or just an unrelated functional cookie?
3. **Verify the serving path:** does the request pass through a CDN, ingress, reverse proxy, or gateway that modifies headers?
4. **Assess risk:** what session is the cookie used for, and can a client send it over an unprotected connection in the actual configuration?
5. **Assign the fix location:** should the application, middleware, or gateway layer set the proper attribute?
6. **Retest:** deploy the fix to staging, use a new test session, and inspect the actual response again.
7. **Record status:** true positive, false positive, needs information, duplicate, or accepted risk, with an owner and evidence.

### Two Easily Confused DAST Alerts

**Reflected data alert:** the application returns a user-supplied string in HTML. That is **not automatically XSS** if the data is escaped and the browser does not interpret it as executable code. Inspect the HTML/attribute/JavaScript context and rendering mechanism.

**Error response alert:** a test request returns HTTP 500. That is a signal requiring investigation, not sufficient proof of SQL injection or sensitive data exposure. Check application logs, error-triggering conditions, and controlled reproducibility.

### False Positives and False Negatives

- **False positive:** the alert describes a condition, yet the evidence shows that condition does not occur along the tested serving path.
- **True positive:** the condition is observed and accurately verified; priority still depends on impact/exploitability.
- **False negative:** an issue exists but the scanner did not detect it, e.g., due to missing login, missing rules, or unreachable APIs.
- **Needs information:** insufficient evidence to reach a conclusion.

Do not treat "scanner reported High" as an automatic verdict. Distinguish **rule-assigned severity** from **post-verification risk** and the owner responsible for remediation.

## 12. Integrating DAST into CI/CD Without Breaking Environments

A DevSecOps pipeline can combine static and dynamic analysis in sequence:

~~~mermaid
flowchart LR
    PR["Commit/PR"] --> SAST["Semgrep / CodeQL"]
    SAST --> BUILD["Build and functional tests"]
    BUILD --> DEPLOY["Deploy to isolated staging"]
    DEPLOY --> HEALTH["Health check, fixtures, test accounts"]
    HEALTH --> DAST["ZAP: discovery + passive; active if approved"]
    DAST --> REVIEW["Report findings and coverage"]
    REVIEW --> GATE["Decision per security policy"]
~~~

Each step requires input and failure controls:

| Stage | Critical check |
| --- | --- |
| Pre-deploy | SAST runs on the right commit with no missing modules; build and baseline tests complete |
| Deployment | Uses approved staging/preview, never misdirected to production |
| DAST prep | Health passes, synthetic data available, test accounts valid and unlocked |
| Discovery | In-scope URLs and APIs; logs available to measure coverage |
| Passive scan | Captures and analyzes responses; also records crawler status |
| Active scan | Enabled only for approved scope, profile, duration, and budget |
| Completion | Stores redacted report, scan completion rate, and stop reason |
| Gate | Never treats a job timeout or login failure as a security pass |

### Statuses to Distinguish

- **Scan completed, findings found:** completed within scope with alerts requiring triage.
- **Scan completed, no findings:** completed the scope and rules executed without spotting issues; does not equate to a security guarantee.
- **Scan incomplete:** missing URLs, roles, time, or budget; actual coverage must be recorded.
- **Scan failed:** network, configuration, token, ZAP, or environment error; must not be recorded as pass.
- **Scan stopped for safety:** halted due to service health, scope violation, or data impact; must be resolved before retrying.

A lightweight discovery/passive pass after deployment can be prioritized, paired with scheduled active scanning or active scanning in approved staging. There is no universal rule that every pull request must run a full active scan.

## 13. Scenario Exercise

A demo-shop system is deployed on staging:

- Public pages: `/`, `/products`, and `/search`.
- Authenticated shoppers: `/account` and `/api/cart`.
- Test administrators: `/admin/reports`.
- Checkout redirects to a service provider's domain.
- Source code includes a Java/Spring backend and TypeScript frontend, scanned by Semgrep/CodeQL.

An operator runs ZAP spider from the homepage **without logging in**. The report shows no critical findings, yet only 12 public URLs were seen.

**Question 1:** Can we conclude DAST tested the entire application?

**Answer:** No. There is no evidence of coverage for account pages, cart, admin functions, or flows requiring different roles. Record **unauthenticated crawl** and the actual URL/role scope.

**Question 2:** How can coverage be expanded safely?

**Answer:** Add test accounts for user and admin per approved permissions, configure authentication/session handling, import OpenAPI if applicable, record necessary browser flows, prepare synthetic data, and run with request limits.

**Question 3:** Should ZAP automatically follow redirects to the payment provider's domain?

**Answer:** No, unless separate vendor approval and explicit scope exist. Stop at the boundary, use a payment sandbox if appropriate, and test the integration managed by the organization.

**Question 4:** ZAP reports missing Secure on the session cookie at `/account`. Where should it be fixed?

**Answer:** First verify the cookie/session and request-response pair on the exact staging environment. Check where the cookie is created or modified across Spring, ingress, reverse proxy, or gateway. Fix the responsible layer and re-verify through a browser/proxy.

**Question 5:** Semgrep/CodeQL reports dangerous input handling, but ZAP finds no issue at `/search`. Conclusion?

**Answer:** The two results are not mutually exclusive. DAST may not have reached the exact handling path, the environment may be configured differently, or SAST may have flagged an infeasible data path. Cross-check commit, deployed version, request flow, source/sink, and run valid tests before deciding.

## 14. Checklist Before, During, and After a DAST Run

**Before running**

- [ ] Clear testing authorization, owner, environment, and host/port/path/method scope.
- [ ] Application is running the exact version to test; health and background functions are operational.
- [ ] Appropriate test accounts, roles, tenants, and test data; no real user sessions used.
- [ ] Stateful flows, off-menu APIs, and excluded endpoints listed.
- [ ] Rate limits, concurrency, duration, total request caps, and stop mechanism configured.

**During execution**

- [ ] Crawler/browser traffic distinguished from passive scanning and active scanning.
- [ ] Out-of-scope redirects and URLs not automatically added to targets.
- [ ] HTTP 401/403/429/5xx, p95 latency, resources, and data impact monitored.
- [ ] Session validity, role coverage, and requests using proper fixture data verified.
- [ ] Upon signs of overload or unauthorized data changes, stop per runbook.

**After execution**

- [ ] Application/scanner versions, scope, timestamp, account roles, and completion level saved.
- [ ] Actual routes/operations/flows tested recorded; not just URLs discovered.
- [ ] Alerts verified using request/response evidence and deployment context.
- [ ] False positives, duplicates, or inconclusive items have documented reasons and owners.
- [ ] Root causes fixed, re-run, and results compared on the new release.
- [ ] Reports contain no real tokens, cookies, or sensitive data.

## Key Takeaways

DAST tests **a running application through its interactive interfaces**: the tool discovers entry points, sends requests, receives responses, performs passive analysis, and—when permitted—sends active probes. The value of results depends heavily on **scope, login sessions, data, and actual coverage**, not merely the scanner name or alert count. OWASP ZAP helps observe and test web/API behavior; Semgrep and CodeQL help trace back to root causes in code. Combining both approaches with clear testing authorization, safety guardrails, and an alert verification workflow creates a reliable DevSecOps control in CI/CD.
