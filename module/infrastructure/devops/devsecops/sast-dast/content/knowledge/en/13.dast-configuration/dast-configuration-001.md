# Choosing Passive, Quick, and Deep Scan Configurations

Not every dynamic security test should run all rules across the entire application. A pull request needs early feedback; a pre-release assessment needs deep testing; and an environment containing sensitive data may only permit observing existing traffic. **Choosing a DAST configuration** is a simultaneous decision about **traffic generation, check types, permissions, coverage, time budget, operational impact, and required evidence**.

This lesson belongs to the **DAST Configuration** chapter of the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish **SAST** (static security analysis) from **DAST** (testing a running application), select techniques based on risk, read and verify results, handle false positives, and integrate **Semgrep, CodeQL, and OWASP ZAP** checks into CI/CD. This lesson focuses on three scan profiles—**passive**, **quick**, and **deep**—using OWASP ZAP as an illustrative tool.

**Learning objectives:**

- Distinguish **passive scanning**, **spider/crawling**, and **active scanning**, without conflating all forms of traffic generation.
- Compare **ZAP Baseline Scan, Full Scan, API Scan**, and **Automation Framework** jobs.
- Select a profile based on permissions, environment, coverage, impact risk, time budget, and detection needs.
- Configure Context, Scope, exclusions, session, authentication, policy, duration, concurrency, delay, and reporting.
- Read and apply example commands and passive/baseline/active scan YAML with clear boundaries.
- Evaluate coverage, alerts, false positives/false negatives, scanner completeness, and design CI/CD quality gates.

> **Principle:** “Quick scan” does not automatically mean “passive scan”; “passive scan” does not guarantee the entire pipeline sends zero requests if a spider or other test suites are running. Every active request, including discovery, must stay within the authorized scope.

## 1. Three Types of Behavior to Distinguish Before Choosing a Configuration

### 1.1. Passive scanning: analyzing existing requests and responses

In ZAP, a **passive scan** analyzes messages fed through the proxy or other tools, **without modifying messages to send active test payloads**. It typically detects indicators in headers, cookies, cache directives, disclosures, configuration, and certain response patterns.

Examples:

- Session cookies missing **Secure/HttpOnly/SameSite** attributes according to rules and context.
- Responses missing certain required security headers.
- Debug information/stack traces or technical details exposed in public responses.
- Indicators of information leakage in URLs, HTTP headers, or response bodies.
- Certain external resource usages, mixed content, or problematic cache declarations.

**Passive coverage depends on the observed traffic.** If no request hits an endpoint, you must not conclude that the endpoint has been tested. If ZAP only sees the login page, an empty passive report does not prove that APIs behind login are safe.

### 1.2. Spider/crawling: actively discovering URLs

A **spider** follows links, resources, forms, or browser interactions to discover new URLs. During this process, it **sends real requests**. Even a crawler that does not send injection payloads can cause impact if the application implements GET improperly, has endpoints with side effects, redirects to other services, or has very low rate limits.

- **Traditional Spider:** suitable for MPAs and HTML links, but may miss SPAs.
- **AJAX/Client Spider:** can see more JavaScript-generated routes, at the cost of higher resource usage and session requirements.
- **Manual Explore/browser automation:** intentionally triggers workflows using synthetic data.
- **OpenAPI/GraphQL import:** adds operations from a contract, but does not by itself prove each operation was executed.

### 1.3. Active scanning: sending probe requests to detect vulnerability indicators

An **active scan** alters or generates test requests to detect defect classes such as injection or unsafe input handling. It can increase load, trigger errors, cause side effects, or invoke external integrations. Some rules with high **strength** send more request variants. Therefore, it requires an isolated staging environment, explicit testing authorization, data reset capabilities, rate limiting, and server monitoring.

According to official documentation, **ZAP Full Scan** runs a spider followed by an **active scan**. Setting a short timeout does not turn a full scan into a passive scan.

~~~mermaid
flowchart TD
    A["Traffic sources: browser, tests, spider"] --> B["HTTP messages"]
    B --> C["Passive rules inspect messages"]
    A --> D{"Active testing permitted?"}
    D -- "No" --> E["Passive report + coverage"]
    D -- "Yes, isolated environment" --> F["Active scan: controlled input probing"]
    F --> B
    C --> G["Alerts requiring triage"]
    E --> G
~~~

**Key distinction:** Passive rules do not generate payloads themselves, but **a spider acting as a traffic source for passive rules** still sends requests. Therefore, Baseline Scan uses a spider + passive rules—it is not a “zero-request” model.

## 2. Three Scan Profiles by Operational Purpose

| Criterion | **Passive (passive-only)** | **Quick (baseline/quick)** | **Deep (deep/active)** |
|---|---|---|---|
| Goal | Inspect existing messages | Early signal on new builds | Deep investigation of critical surfaces |
| Data source | Traffic from authorized tests/browser | Time-limited spider + valid traffic | Crawler/API tests + active requests |
| Passive rules | Yes | Yes | Yes |
| Active rules | No | No for pure baseline | Yes, selected by policy |
| New requests sent by ZAP? | No if only waiting on existing traffic | Yes, because of spider | Yes, because of spider and active scan |
| Relative speed | Depends on traffic volume | Fast, bounded | Slower, potentially resource-intensive |
| Impact risk | Usually low if source traffic is safe | Discovery/redirect risks exist | Higher, requires strict controls |
| Coverage | Paths traversed by tests | URLs found by the crawler | URLs, data, and rules actually probed |
| CI/CD | Passive after API tests | PR smoke or nightly | Release/staging/scheduled assessments |
| Limitations | Cannot find unseen endpoints | Does not deeply test injection flaws | Cannot automatically infer all business logic |

**These are three design profiles, not three identical buttons across every ZAP version.** You must inspect the exact jobs enabled.

### 2.1. Baseline differs from passive-only

ZAP **zap-baseline.py** typically runs the spider for **about one minute by default**, then waits for the passive scanner to finish and outputs a report. The script does not perform active scanning, but the spider makes network requests. Therefore:

- If policy allows **analyzing only pre-generated traffic**, choose passive-only without a spider.
- If policy allows **time-bounded discovery on a staging host without active payloads**, Baseline is a better fit.

### 2.2. Full Scan differs from Baseline

ZAP **zap-full-scan.py** runs the Traditional Spider, optionally a modern spider, and then an **active scan**. It is not simply Baseline with a longer duration. Using Full Scan requires **active testing** authorization, an exclusion list, and resettable data.

### 2.3. API Scan requires checking script defaults

ZAP **zap-api-scan.py** can test operations described by **OpenAPI/GraphQL** and includes active scanning mode. To run in a baseline-like manner, the documentation describes the **-S** flag to skip active scanning. Do not assume an “API specification” scan is passive by default.

### 2.4. Quick Start in the GUI does not mean passive scanning

An **Automated Scan** feature can configure both spider and active scan depending on ZAP options. The name “quick/automated” alone does not indicate which payloads are sent. Check the plan and policy before execution.

## 3. Selecting a Profile Using Five Factors

1. **Permission:** Are new requests allowed? Are active payloads allowed? Are state changes permitted?
2. **Environment:** Production, staging, or sandbox? Is it isolated from real email/payment and real data?
3. **Coverage:** Do you need header/cookie checks, or injection, A/B authorization, business logic? Are sufficient roles/states available?
4. **Time/resource:** A few minutes on PR, hours nightly, or a deep pre-release assessment? Are there CPU/DB/traffic limits?
5. **Confidence/evidence:** Do you need an early signal or reproducible evidence with requests/responses and synthetic data?

| Condition | Better-suited configuration | Reason |
|---|---|---|
| No requests permitted beyond existing traffic | Passive-only | Respects boundary |
| Only checking headers/cookies after browser tests | Passive-only | Spider not needed |
| Staging MPA permitting safe GET spidering | Quick Baseline | Discovers links then runs passive scan |
| SPA with dynamic JS routes | Quick + scoped browser/AJAX | Traditional Spider often misses routes |
| API without HTML | OpenAPI/import + API tests | HTML spider is insufficient |
| Pre-release with isolated staging and active authorization | Selective Deep | Verification environment available |
| Need to test BOLA between users A/B | Security tests with assertions + passive/DAST | Automated active scanners do not know ownership |
| Payment endpoint calling external service | Authorized mock/integration, exclude from active | Avoids real-world impact |
| Missing login accounts | INCOMPLETE/AUTH_GAP | Do not pick deep to mask coverage gaps |

## 4. Mandatory Baseline Configuration for Every Scan Level

### 4.1. Scope and Context

In ZAP:

- **Context** groups URLs sharing include/exclude rules, authentication, and session settings.
- **Scope** defines which Contexts/URLs are marked **in scope**.
- **Safe Mode:** blocks potentially dangerous actions.
- **Protected Mode:** only allows potentially dangerous actions on URLs within Scope.
- **Standard Mode:** lacks Protected Mode restrictions.
- **ATTACK Mode:** can automatically active-scan newly discovered in-scope nodes; do not use as default for learning/CI.

Protected Mode is a good guardrail, but it **does not replace an egress firewall** and does not block requests sent by browsers or scripts outside ZAP.

Suppose only these are authorized:

~~~text
https://shop.staging.example.test/
https://api.staging.example.test/api/
~~~

**.test** hostnames are placeholders only, not public targets to probe.

Example host-constrained regex for the web app:

~~~regex
^https://shop\.staging\.example\.test(?:/.*)?$
~~~

API regex:

~~~regex
^https://api\.staging\.example\.test/api(?:/.*)?$
~~~

Do not use **.*example.test.*** or **contains("staging")**: they can match unintended hosts or production. Check scheme/port/path, userinfo, redirects, URLs with queries, and route equivalence according to the actual parser.

### 4.2. Behavior-based exclusions, not just URL-based

| Endpoint/action | Reason to exclude or require separate authorization |
|---|---|
| /payments/charge | Performs financial transactions |
| /admin/reset-all | Bulk deletion or modification |
| /notifications/send | Sends real email/SMS |
| /logout | Terminates the active scan session |
| /bulk-import | Generates heavy load and large data |
| /webhooks/trigger | Calls external services |
| /exports/large | Heavy data transfer/resource usage |
| /migrations/run | Modifies system state |

Distinguish **excluding from Context/spider/active scan** from **excluding an alert**: hiding an alert does not stop requests from reaching that endpoint. For operations that must never be invoked, request-generation controls and network egress policies must enforce the boundary.

### 4.3. Redirects

A **30x** response may point to an IdP, CDN, or out-of-scope production host. Re-check the destination URL at every hop; limiting hop count **does not replace destination validation**. If unauthorized, stop rather than automatically active-scanning the redirect target.

### 4.4. Authentication/session

You need:

- Test accounts with proper roles, never real production credentials.
- Appropriate login method and session management.
- A verification endpoint or reliable indicator that the scanner remains logged in.
- Fixture resources for owners A/B and business states.
- A token renewal mechanism if the session expires.
- Redaction of Cookie/Authorization/CSRF tokens from reports, HARs, and logs.

A scan capturing 100 URLs that are mostly **/login** and **401** responses does not prove post-login endpoints were tested.

## 5. Passive Profile: Configuring Passive Rules on Existing Traffic

### 5.1. Goals and limitations

The passive-only profile fits when test suites already generate valid requests, or when observing manual traffic within an authorized scope. **Do not run spider, requestor, or activeScan** in the ZAP job solely to generate more traffic.

~~~mermaid
flowchart LR
    A["Authorized browser/API tests"] --> B["ZAP proxy receives requests/responses"]
    B --> C["Passive scanner analyzes"]
    C --> D["Wait for queue completion"]
    D --> E["Report alerts + coverage"]
~~~

What this profile **does not verify on its own**: BOLA/IDOR between two owners; SQL injection requiring special inputs; SSRF where the backend makes outbound requests; unobserved routes; logic branches without traffic.

### 5.2. Illustrative Automation Framework YAML

The following plan **only processes messages that already passed through the same ZAP session**. It generates no traffic if run standalone without tests or a browser sending requests.

~~~yaml
env:
  contexts:
    - name: "staging-passive"
      urls:
        - "https://shop.staging.example.test"
      includePaths:
        - "^https://shop\\.staging\\.example\\.test(?:/.*)?$"
      excludePaths:
        - "^https://shop\\.staging\\.example\\.test/(?:payments|admin/reset-all)(?:/.*)?$"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true
      maxAlertsPerRule: 20

  # This plan assumes traffic is already present in the ZAP session.
  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: "traditional-json"
      reportDir: "/zap/wrk"
      reportFile: "passive-report.json"
      reportTitle: "Passive Staging DAST"
~~~

**Notes:**

- **passiveScan-config** should be placed before jobs that generate traffic.
- **passiveScan-wait** waits for the queue; it does not emit requests.
- **report** only reflects observed data; without requests, there is no real coverage.
- The **/zap/wrk** path must be mounted/writable in the runner to persist artifacts.
- Job names, templates, and parameters must be checked against your ZAP version, for example with **-autocheck**.
- For true passive-only in CI, orchestrate the **traffic-generating test suite** and the **passive-scan wait job** within the same ZAP session rather than running disconnected segments and expecting traffic to appear.

### 5.3. Verifying passive profile completion

A justified PASS requires:

- Browser/API test suites executed successfully.
- ZAP observed requests within Scope, matching the right build and accounts.
- The passive queue finished processing within limits.
- Reports were generated and secrets handled according to policy.
- Required routes/methods/roles received traffic or were recorded as a **coverage gap**.

**Zero alerts does not mean zero defects** if incoming requests were nearly empty.

## 6. Quick Profile: ZAP Baseline Scan

**Baseline Scan** is a practical approach for PR/nightly smoke checks: time-bounded spider, followed by passive scan.

### 6.1. Workflow

~~~mermaid
flowchart TD
    A["Staging seed URL"] --> B["Bounded Traditional Spider"]
    B --> C["Record requests/responses"]
    C --> D["Passive scanner"]
    D --> E["Wait for queue"]
    E --> F["Report WARN / FAIL / INFO"]
    F --> G["Triage + coverage"]
~~~

**Do not interpret “Baseline has no active scan” as “Baseline sends no requests.”** The spider is active network activity and still requires discovery authorization.

### 6.2. Illustrative container command on a test environment

Assuming Docker network **zap-test-net** already exists and resolves the test host to an isolated staging service, and the reports directory has been created beforehand:

~~~bash
docker run --rm \
  --network zap-test-net \
  -v "$PWD/reports:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://shop.staging.example.test \
  -m 1 \
  -T 6 \
  -J baseline.json \
  -r baseline.html
~~~

**Explanation:**

| Option | Meaning |
|---|---|
| **-t** | Target URL including scheme |
| **-m** | Spider duration in minutes; Baseline default is typically 1 minute |
| **-T** | Maximum time to wait for ZAP startup and passive scan per script |
| **-D** | Seconds to wait for passive scanning per packaged script |
| **-r** | HTML report file |
| **-J** | JSON report file |
| **-c** | Rule config for WARN/FAIL/IGNORE |
| **-n, -U** | Context and user for authenticated scans |
| **-j** | Enables modern spider depending on the ZAP version features |

**Important:** Examples use **.test** hosts and are strictly for test networks. The **stable** image tag changes over time; in CI, pin a version or digest. The **-m** duration is not a pipeline-wide timeout; a runner timeout is also needed. Run the script only when host/method/path and environment are authorized.

### 6.3. Baseline and Full Scan packaged script exit codes

| Exit code | Meaning |
|---|---|
| **0** | No WARN/FAIL per script config rules |
| **1** | At least one alert classified as **FAIL** |
| **2** | WARN present but no FAIL |
| **3** | Other error |

**This is not CVSS vulnerability severity.** A packaged scan config file can promote an alert ID to FAIL or demote it to WARN/IGNORE; decisions must rely on triage and policy. Code **3** must never be treated as “no issues found.”

### 6.4. Managing rules

Example script config format; generate an actual template with **-g** to get exact syntax and rule IDs for your version:

~~~text
10010    WARN    (Cookie No HttpOnly Flag)
10015    WARN    (Cache-control configuration)
10020    FAIL    (Review framing policy)
~~~

Spaces above are for readability only; actual script configs use the appropriate field delimiter, best generated via **-g** and edited. Do not mark every untriaged alert as FAIL; an app with a valid CSP framing policy may not need the same header style as another app.

## 7. Quick Profile via Automation Framework: Spider + Passive

If you want version-controlled YAML plan management, you can use:

~~~yaml
env:
  contexts:
    - name: "staging-quick"
      urls:
        - "https://shop.staging.example.test"
      includePaths:
        - "^https://shop\\.staging\\.example\\.test(?:/.*)?$"
      excludePaths:
        - "^https://shop\\.staging\\.example\\.test/(?:payments|notifications/send|admin/reset-all)(?:/.*)?$"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true
      maxAlertsPerRule: 20

  - type: spider
    parameters:
      context: "staging-quick"
      url: "https://shop.staging.example.test/"
      maxDuration: 1

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: "traditional-json"
      reportDir: "/zap/wrk"
      reportFile: "quick-report.json"
      reportTitle: "Quick Staging DAST"
~~~

**Explanation:**

1. Includes **spider**, meaning ZAP sends discovery requests.
2. Has no **activeScan** job, so this plan does not execute active scanning from its declared jobs.
3. Spider **maxDuration** limits discovery time; it does not replace a total request quota and does not automatically discover a full SPA.
4. **passiveScan-wait** must run after the spider so the report is not exported while the queue still has items.
5. If no URLs match the Context, the report may be empty; check coverage before PASS.
6. If the environment has sensitive endpoints, configure exclusions at the **request source** and network policy, not only by hiding alerts.

### 7.1. Validating the plan before running

With the ZAP CLI installed in an appropriate environment:

~~~bash
./zap.sh -cmd -autocheck quick.yaml
~~~

The **-autocheck** option validates the plan against the Automation Framework; it does not send active payloads and **does not prove the app is secure**. Once testing authorization and staging connectivity are in place:

~~~bash
./zap.sh -cmd -autorun quick.yaml
~~~

**Automation Framework exit codes** differ from packaged scan scripts when using the framework's own conditions and the **exitStatus job**. Do not mechanically apply the Baseline exit code table to every YAML plan.

## 8. Deep Profile: Selective Active Scanning

Deep scanning helps verify risks that require crafting probe inputs and observing runtime behavior. It should only be chosen when **isolated staging, active scan authorization, and state recovery** are in place.

### 8.1. Preconditions

1. Application owner approves host, path, method, payload/check types, and schedule.
2. Environment contains no real customer data and triggers no real financial transactions/emails.
3. Test accounts, role-based permissions, fixtures, and reset procedures exist.
4. Context/Scope, exclusions, and redirect/egress policies are configured.
5. Limits on duration, rules, threads, delay, and a monitoring owner are assigned.
6. Logs and CPU/DB/network metrics are available to detect abnormal load.
7. Stop conditions are defined if requests exceed authority or cause abnormal side effects.
8. Verified that the scanner is not stuck on login/401/403.
9. Pre-scan baseline/integration test results are recorded for comparison.
10. Qualified reviewers are assigned for false positives/negatives and recovery checks.

### 8.2. Strength vs. Threshold

ZAP **Active Scan Policy** includes:

- **Attack Strength (Low, Medium, High, Insane):** changes the intensity and number of probes per rule, heavily impacting requests/time.
- **Alert Threshold (Off, Low, Medium, High):** sets how sensitive a rule is before raising a finding; **not CVSS severity**.
- **Threshold Off:** disables the rule in the policy.
- **Strength Low:** does not guarantee safety for every endpoint.
- **Threshold High:** can reduce false positives, but may cause false negatives when evidence is weaker.

Do not pick **Insane** just to be “most thorough,” as it can generate huge request volumes. For endpoints with side effects, **rule selection** and authorization matter more than Strength.

### 8.3. Selecting endpoints by impact

| Surface | Testing approach |
|---|---|
| Search/read-only API with synthetic data | Selective authorized active scan |
| Draft order update API | Integration/manual tests with assertions, data reset |
| Payment API | Mock/test partner, exclude from broad active scan |
| Admin pages | Role/authorization testing, do not rely on a single session |
| GraphQL mutations | Only operations with fixtures and explicit approval |
| Webhook/SSRF | HTTP stub, egress logs; do not call external networks |
| Upload/large export | Size limits and dedicated tests |
| Login/logout | Dedicated auth scenarios; avoid breaking the scan session |

## 9. Deep Automation Framework with Bounded Policy

The following plan is a **reference template only** for a **search endpoint on staging approved for active scanning**. It contains no real credentials, DNS, or network setup; do not use the template as-is against production.

~~~yaml
env:
  contexts:
    - name: "staging-deep"
      urls:
        - "https://api.staging.example.test"
      includePaths:
        - "^https://api\\.staging\\.example\\.test/api/v1/search(?:\\?.*)?$"
      excludePaths:
        - "^https://api\\.staging\\.example\\.test/api/v1/(?:payments|bulk-delete|messages/send)(?:/.*)?$"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true
    maxDuration: 1800

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true

  - type: spider
    parameters:
      context: "staging-deep"
      url: "https://api.staging.example.test/api/v1/search"
      maxDuration: 1

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: activeScan
    parameters:
      context: "staging-deep"
      url: "https://api.staging.example.test/api/v1/search"
      defaultStrength: "Low"
      defaultThreshold: "Medium"
      maxScanDurationInMins: 15
      maxRuleDurationInMins: 2
      delayInMs: 250
      threadPerHost: 1

  - type: report
    parameters:
      template: "traditional-json"
      reportDir: "/zap/wrk"
      reportFile: "deep-report.json"
      reportTitle: "Focused Active Staging DAST"
~~~

**Read this template with the following conditions:**

- **activeScan definitely sends active requests** and must only run when authorized.
- The regex constrains a search path, yet you must verify actual URLs, queries, redirects, and generated requests.
- **defaultStrength Low** and **threadPerHost 1** reduce load, but do not completely prevent a payload from causing side effects.
- Environment **maxDuration** and **maxScanDurationInMins** are different limits; the CI runner still needs its own timeout.
- When narrow rule control is required, use **activeScan-policy** with **Threshold Off** for disallowed rules, then enable only approved rules.
- If the endpoint requires login, add auth/user/verification and test session validity. Never treat 401/403 as PASS.
- **Network egress** must block out-of-scope destinations, because ZAP Scope does not protect all request sources or auxiliary services.
- Store reports with secrets redacted; never commit tokens to the repository.

### 9.1. Full Scan packaged script

ZAP also provides:

~~~bash
# Command name example only; do not run without active testing authorization.
zap-full-scan.py -t https://shop.staging.example.test
~~~

According to official documentation, this script **runs an active scan** after the spider. It cannot be turned into passive-only simply by reducing spider duration. When tighter context/operation control is needed, the **Automation Framework** may be more suitable.

## 10. Authentication and Functional Coverage

A “deep” scan that fails to authenticate usually only scans the login page and public assets. A high request count alone is not sufficient evidence.

### 10.1. Common authentication scenarios

| Indicator | Possible cause | Handling |
|---|---|---|
| All APIs return 401 | Wrong/expired token | Verify session, run login test |
| Only login page seen | Crawler lacks auth workflow | Browser auth or API tests |
| Admin page returns 403 as reader | Wrong role | Mark AUTH_GAP, request test account |
| Repeated 302 to SSO | Unauthorized IdP/redirect or broken login | Mock/test IdP, do not scan out of scope |
| CSRF token invalid | Token not refreshed | Inspect framework/CSRF flow |
| Real requests use one tenant only | Missing multi-tenant coverage | Test A/B with synthetic fixtures |
| Login form has CAPTCHA | Automation not approved for bypass | Use owner-designed test-only flow |

### 10.2. BOLA/IDOR is not fully detectable by generic scanners

To test **whether A can view B's resource**, you need at least **two test accounts**, pre-created A/B data, and authorization assertions. An automated active scanner with one session cannot infer this business requirement. Separate targeted authorization tests from automated injection scanning.

## 11. Setting Time, Load, and Safe Stop Thresholds

| Parameter/mechanism | What it limits | What it does NOT limit |
|---|---|---|
| Spider maxDuration | Discovery time | Requests from other tests |
| Passive wait maxDuration | Passive queue wait time | Endpoint coverage |
| Active maxScanDurationInMins | Active job duration | Impact of the first request |
| maxRuleDurationInMins | Duration of a single rule | All rules combined |
| threadPerHost | Concurrent workers per host | Strict requests/second |
| delayInMs | Pause between certain requests | Total application traffic |
| Attack Strength | Rule probing intensity | Endpoint authorization |
| Threshold Off | Prevents that rule from running | Other rules |
| Exclude Paths | URLs within configured control | External browsers/third-party/egress |
| Runner timeout | Entire CI job duration | Requests already sent |

**Define stop rules before running:** if unauthorized requests occur, real data is affected, 5xx/resource spikes cross agreed thresholds, or monitoring visibility is lost, **stop**, preserve minimal evidence, and notify the owner. Never increase Strength or threads while the system is unstable.

## 12. Quick Scanning an MPA vs. an SPA or API

### 12.1. Multi-page website

You can start with Traditional Spider + passive, inspecting forms and links within Scope. Still exclude logout, payments, and data deletion, and do not assume GET is always side-effect free.

### 12.2. Single-Page Application

An SPA may return only an HTML shell and invoke APIs via **fetch/XHR** upon user interaction. Authorized browser automation or AJAX/Client Spider is needed to generate traffic. Cached/service-worker requests or post-login routes also affect coverage.

### 12.3. REST API and OpenAPI

Importing OpenAPI reveals methods/paths/schemas, but **does not automatically mean operations were executed**. Quick scans should combine read-only API tests, appropriate roles, and synthetic data. Side-effecting POST/PATCH/DELETE calls need separate approved tests.

### 12.4. GraphQL and WebSocket

A single POST **/graphql** can carry many queries/mutations; a WebSocket handshake can carry many message types. Counting one URL does not represent all behaviors. For deep scanning, partition by **operation/message**, role, and state, excluding impactful mutations.

## 13. Combining Semgrep/CodeQL with ZAP: Covering DAST Blind Spots

**SAST** reads code and traces data paths to sinks, providing immediate feedback on pull requests. **DAST** observes the deployed application and tests request/response behavior. Never use one tool's result to automatically dismiss the other.

| Scenario | How SAST helps | How DAST helps |
|---|---|---|
| SQLi in helper | Finds source→SQL sink | Tests valid request path and query handling |
| XSS | Finds suspicious DOM/HTML sinks | Verifies response/browser rendering in context |
| SSRF | Finds URL input→HTTP client | Stub/egress logs verify outbound calls |
| BOLA/IDOR | Inspects auth logic in code | A/B tests with synthetic resources |
| Security headers | Can inspect some configs | Easier to observe runtime headers |
| Hidden routes | Finds controllers/routers in source | Checks if crawler actually reaches the route |
| Feature flags | Reads code branches | Verifies runtime flags and state |
| False positives | Inspects guards/sanitizers | Verifies behavior and side effects |

**Example:** CodeQL flags request data reaching a SQL string-concatenation helper. ZAP Baseline reporting no alerts does not mean CodeQL is a false positive: Baseline does not perform active injection, may not have logged in, or may not have reached that code path. Code review, integration tests, and targeted DAST are required.

## 14. Reading Reports, Handling False Positives and False Negatives

### 14.1. An alert is not a verified vulnerability

A passive rule may warn about a missing **X-Frame-Options** header, even when the application sets an appropriate **CSP frame-ancestors** directive on that page. This could be a false positive, not applicable, or a differing policy requirement; inspect the headers and response purpose.

An active rule may flag an injection indicator from an unusual response; inspect the input, branch, role, server logs, and post-action data. A single HTTP 500 does not prove exploitation.

### 14.2. Causes of false negatives

- Scanner never reached endpoints requiring auth/roles.
- Traditional Spider missed SPA routes or GraphQL operations.
- Baseline only ran passive checks without suitable payloads.
- Active policy disabled the relevant rule.
- Scanner terminated early or overloaded the target.
- Missing test data caused endpoints to return 404/409.
- CSRF token or session expired.
- Multi-step business flow lacked state-creating tests.
- DAST cannot observe outbound backend flows.
- New APIs exist in source code but were not added to inventory.

**Zero alerts** must not be used as a PASS condition without evidence of **scan health** and **coverage**.

### 14.3. Triage table

| Verdict | When | Action |
|---|---|---|
| **Confirmed** | Evidence of feasible risk violating policy | Fix, add regression test |
| **False positive** | Technical proof the alert does not apply | Record evidence, tune rule |
| **Needs investigation** | Missing source/state/role/logs | Keep open, add tests |
| **Not applicable** | Rule irrelevant to architecture/context | Document conditions |
| **Coverage gap** | Operation/role/state not yet exercised | Improve discovery/tests |
| **Scanner incomplete** | Job error, timeout, auth failure | Do not treat as PASS |
| **Accepted risk** | Risk has approved exception | Assign owner, expiry, compensating controls |

## 15. Measuring Coverage Instead of Just Counting Alerts

Track at least these layers:

1. **Inventory** — operations known from OpenAPI/routers/gateways.
2. **Discovered** — URLs/operations found by crawlers or imported.
3. **Observed** — actual requests/responses in History.
4. **Exercised** — operations run with appropriate roles/states.
5. **Security-tested** — explicit permission/validation/injection assertions executed.
6. **Finding-confirmed** — evidence of security requirement violation verified.

Suppose an illustrative system has **20 operations**, with **3 excluded** from automation. If 12 operations are observed: **12/17 ≈ 70.6% observed coverage**. Yet only 7 have security assertions; never report “the system is 70.6% secure.”

### 15.1. Pipeline matrix

| Operation | Role | State | Profile | Request sent? | Assertion | Status |
|---|---|---|---|---|---|---|
| GET /api/me | user A | logged-in | Quick | Yes | Verify login | PASS test |
| GET /api/orders/{id} | owner A | order-A | Quick | Yes | A views A | PASS test |
| GET /api/orders/{id} | user A | order-B | Manual/deep | No | A cannot view B | AUTH_GAP |
| GET /api/admin/reports | admin | test session | Deep | No | Admin only | AUTH_GAP |
| GET /api/search | user | query data | Deep | Yes | Input handled safely | REVIEW |
| POST /payments/charge | None | None | Excluded | No | Not executed | OUT_OF_SCOPE |

**Coverage** must evaluate **method × route × role × state × security assertion**. Calling the same GET hundreds of times does not equal testing hundreds of operations.

## 16. Three-Tier CI/CD Workflow

~~~mermaid
flowchart TD
    P["Pull request"] --> U["Build + unit/integration tests"]
    U --> S["SAST: Semgrep/CodeQL"]
    S --> Q["Quick/passive DAST on staging"]
    Q --> R["Triage alerts + coverage"]
    R --> M["Merge if policy passes"]
    M --> N["Nightly: add browser/API workflows"]
    N --> D["Pre-release: deep active on approved endpoints"]
    D --> T["Manual logic/authz tests + side-effect check"]
    T --> G["Release quality gate"]
~~~

**Example cadence:** PRs run narrow passive/baseline scans; nightly runs expand discovery with browser/API tests; pre-release runs selective active scans. Cadence depends on risk and cost, not a rigid rule.

### 16.1. Separating pipeline statuses

| Status | Meaning | Action |
|---|---|---|
| **PASS** | Scanner ran on intended build/scope; required assertions passed | Archive artifacts |
| **FAIL** | Confirmed policy-violating finding/test failure | Fix before next stage |
| **WARN/REVIEW** | Alerts require triage | Assign owner and due date |
| **INCOMPLETE** | Tool error, auth failure, missing routes/tests | Do not count as PASS |
| **OUT_OF_SCOPE** | Testing not yet authorized | Log exception, do not expand scan |
| **ACCEPTED_RISK** | Approved real risk | Track expiry and re-evaluation terms |

### 16.2. Artifacts to retain

- Build/commit and environment.
- Image/ZAP/add-ons versions, policy, and Automation Framework YAML.
- URL Scope and exclusions, job types, duration, rate, and auth roles without credentials.
- Scanner exit status, timeouts, request counts, endpoints/methods/roles covered.
- Alert reports with rule ID, risk/confidence, and secret-redacted evidence.
- Test assertion results, coverage gaps, and scan errors.
- Triage decisions, linked issues, and owners.

**Never commit real HARs/sessions/cookies/tokens** to the repository. Pin image digests and plan versions so results remain comparable across runs.

## 17. Troubleshooting Common Configuration Errors

| Symptom | Likely cause | Resolution |
|---|---|---|
| Empty passive report | No traffic or queue not drained | Check History and passiveScan-wait |
| Baseline finds few URLs | Time-limited spider, SPA, missing auth | Scoped browser/API import |
| Only /login seen | Session not working | Check auth verification |
| Active scan returns 401/403 | Expired token or wrong role | Create test account, verify permissions |
| No URLs in scope | Wrong regex, port/default scheme | Test positive/negative URLs |
| Spider follows redirect to SSO | Out-of-scope redirect | Block out-of-scope hops, mock IdP |
| Scan takes too long | Too many URLs, rules, retries | Narrow scope, policy, timeouts |
| Scan modifies data | Endpoint with side effects | Stop, rollback, exclude, test separately |
| Full Scan enables unwanted rules | Default policy too broad | Create explicit scan policy |
| Report write permission error | /zap/wrk unmounted or read-only | Check runner output path |
| Job times out before passive queue | Wait/timeout insufficient or high traffic | Distinguish timeout, mark INCOMPLETE |
| Threshold change drops alerts abruptly | Higher finding reporting threshold | Check regression for both TP and FP |
| “Quick” API scan sends active requests | Script defaults to active | Use safe mode/explicit plan |
| ZAP logs contain production URLs | Wrong Scope/redirect/source traffic | Stop, inspect egress and approvals |

## 18. Scenario Exercises

### A. Production allows observation only

**Given:** production forbids spidering or active scanning, while QA already generates valid traffic in an authorized environment.

**What to choose?** Passive-only on existing traffic. Do not run Baseline against production just because it is labeled “non-attacking”: the spider still sends requests.

### B. PR needs feedback within minutes

**Given:** staging MPA allows spidering certain non-mutating GETs; active payloads are prohibited.

**What to choose?** Quick Baseline, narrow scope, timeboxed spider, and passive queue; record coverage without promising full application coverage.

### C. Detecting injection in a search API

**Given:** isolated staging, fixtures, active authorization, and service owner requests deep testing on one route.

**What to choose?** Selective Deep, rule-specific policy, thread/delay/duration caps, log and side-effect monitoring, combined with SAST.

### D. Full Scan has zero alerts because it only hit /login

**Conclusion?** INCOMPLETE/AUTH_GAP, not a secure application.

### E. Threshold increased, Strength also increased

**What happens?** Higher Strength typically increases probes/requests; a higher Threshold can reduce reported findings, risking missed issues. You cannot conclude alerts must increase.

### F. ZAP Baseline returns exit code 2

**Explanation?** Packaged script found WARN and no FAIL per policy; not proof of CVSS severity. Inspect the report, triage, and apply CI policy.

### G. API Scan based on OpenAPI

**Guaranteed passive?** No. Inspect API Scan options and use the appropriate safe mode if active is unauthorized; importing a spec does not mean all operations were tested.

### H. Active scan spikes 5xx errors and DB load

**What to do?** Stop per agreed stop rules, capture logs, notify owner, restore data. Do not increase duration/threads to force coverage.

### I. SAST flags SQLi but quick scan misses it

**Conclude SAST is a false positive?** Not yet. Baseline is not an active injection scanner and may not have reached the branch; perform code review and targeted testing.

### J. Traditional Spider on an SPA only sees root

**Action?** Use authorized browser/AJAX exploration or API import/tests, preserve Scope/auth, measure actual requests, and never treat root as the whole app.

## 19. Self-Assessment Questions

**Q1.** Do passive rules actively send attack payloads?

**Answer:** No. However, browsers/tests/spiders can still send requests as the traffic source.

**Q2.** Does Baseline generate zero new requests?

**Answer:** No, because it runs a spider.

**Q3.** Can a quick scan replace pre-release active scanning?

**Answer:** Not in all cases; it mainly provides early signals and passive findings.

**Q4.** When is deep scanning appropriate?

**Answer:** When isolated staging, active authorization, approved targets/rules, fixtures, load limits, and triage capacity are available.

**Q5.** How do Strength and Threshold differ?

**Answer:** Strength controls how aggressively a rule probes; Threshold sets the sensitivity for reporting an alert.

**Q6.** Why does passiveScan-wait follow the spider?

**Answer:** Because passive scanning processes queued messages; reporting too early may miss findings.

**Q7.** Can Full Scan be converted to passive by reducing spider duration?

**Answer:** No, Full Scan still runs an active scan unless configured/executed differently per documentation.

**Q8.** Does 200 URLs in History mean 200 security tests?

**Answer:** No, they may be assets or repeated requests to the same route; methods, roles, states, and assertions are required.

**Q9.** Does 0 alerts in a DAST report mean SAST findings don't exist?

**Answer:** No. DAST may miss routes/inputs/roles and does not inspect every source→sink path.

**Q10.** What forces a pipeline status to INCOMPLETE?

**Answer:** Tool error, broken auth, missing required coverage, timeout, wrong scope, or insufficient evidence.

## 20. Pre-Run DAST Checklist

- [ ] Authorization covers host/scheme/port/path/method and activity type.
- [ ] Explicitly selected passive-only, baseline/quick, or deep/active.
- [ ] Baseline is not used when only observing existing traffic is permitted.
- [ ] activeScan is not enabled without approval and isolated staging.
- [ ] Context and Scope tested with positive/negative URLs.
- [ ] Redirects to external IdPs/CDNs/production outside Scope are controlled.
- [ ] Side-effecting endpoints have exclusions and separate tests.
- [ ] Authentication/session and roles verified before scanning.
- [ ] Fixtures and data reset mechanisms exist; no real accounts used.
- [ ] Traffic generation matches MPA/SPA/REST/GraphQL architecture.
- [ ] Imported/discovered/observed/exercised/tested layers are distinguished.
- [ ] Appropriate scan duration, rule duration, delay, threads, and CI timeout set.
- [ ] Active policy enables only approved rules.
- [ ] Passive queue drained before report generation.
- [ ] YAML plan validated with -autocheck.
- [ ] Reports/History redact cookies/tokens/sensitive data.
- [ ] Logs/metrics and stop conditions configured for abnormal load.
- [ ] Exit codes, alert severity, confidence, and policy are not conflated.
- [ ] Distinct PASS/FAIL/WARN/INCOMPLETE/COVERAGE_GAP statuses defined.
- [ ] Results tied to commit, ZAP version, plan version, and environment.
- [ ] Semgrep/CodeQL SAST findings cross-checked with targeted DAST.
- [ ] Zero requests sent outside the authorized scope.

## References

- [OWASP ZAP — Passive Scanner](https://www.zaproxy.org/docs/desktop/addons/passive-scanner/) — how messages are processed and passive scan limitations.
- [OWASP ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — bounded spider, passive scan, and exit codes.
- [OWASP ZAP — Full Scan](https://www.zaproxy.org/docs/docker/full-scan/) — spider and active scan workflow.
- [OWASP ZAP — API Scan](https://www.zaproxy.org/docs/docker/api-scan/) — API import/active scanning and safe mode options.
- [OWASP ZAP — Modes](https://www.zaproxy.org/docs/desktop/start/features/modes/) — Safe, Protected, Standard, ATTACK.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — YAML plans, CLI, and job ordering.
- [OWASP ZAP — Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) — Context, includePaths/excludePaths, and sessions.
- [OWASP ZAP — passiveScan-config](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanconf/) and [passiveScan-wait](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/) — configuration and queue draining.
- [OWASP ZAP — spider Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/) — discovery duration limits.
- [OWASP ZAP — activeScan Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/) — active scan, delay, threads, duration.
- [OWASP ZAP — Scan Policy](https://www.zaproxy.org/docs/desktop/ui/dialogs/scanpolicy/) — meaning of Strength and Alert Threshold.
- [OWASP ZAP — Report Generation](https://www.zaproxy.org/docs/desktop/addons/report-generation/automation/) — generating reports from a plan.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — web testing methodology and scoping.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — source-to-sink analysis complementing DAST.

**Key takeaway:** **Passive** analyzes existing messages, **quick** typically adds a bounded spider followed by passive scan, and **deep** runs active scanning under approved permissions and policies. Choose configurations based on **permissions, environment, data, coverage, time, side-effect risk, and verification capability**, rather than profile names or alert counts alone. DAST results are only trustworthy when paired with evidence of **scope, authenticated coverage, scanner health, and executed checks**, then correlated with Semgrep/CodeQL and CI/CD quality gates.
