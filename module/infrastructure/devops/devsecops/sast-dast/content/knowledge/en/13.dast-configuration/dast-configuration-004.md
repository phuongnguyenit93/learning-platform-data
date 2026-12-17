# Setting Limits on Duration, Depth, and Request Count

## Lesson Objectives

**DAST (Dynamic Application Security Testing)** tests a running application by discovering URLs, sending HTTP requests, and observing responses. For an application with many routes, pagination, search filters, APIs, and login flows, the number of requests a scanner can generate far exceeds the initial page count. Without limits, a crawl or active scan can drag on, generate unnecessary traffic, mutate test data, or degrade service health.

Within the **DAST Configuration** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson explains how to set and verify three core limits: **duration**, **discovery depth**, and **request count**. Examples focus on **OWASP ZAP** and CI/CD. DAST results are paired with **SAST via Semgrep and CodeQL**: fast, safe scanning must still state clearly what was tested and which gaps remain.

After completing this lesson, you will be able to:

- Distinguish **total duration**, per-phase duration, **crawler depth**, and **HTTP request budget**.
- Explain why these limits relate to each other yet **do not replace one another**.
- Estimate scan load for web apps, SPAs, and paginated or multi-parameter APIs.
- Choose separate limits for the spider, AJAX Spider, passive scan, and active scan.
- Define stop conditions for scope violations, overload, data mutation, or authentication failure.
- Measure actual requests and coverage without mistaking a green job for a fully tested app.
- Document policies and reports to run controlled DAST in CI/CD.

## 1. Three Types of Limits Solve Three Different Problems

| Limit type | Question answered | Example | What the limit **does NOT** guarantee |
| --- | --- | --- | --- |
| **Duration** | Until when is the scanner allowed to run? | Crawl max 5 minutes; total job max 20 minutes | Does not prevent a huge burst of requests in seconds |
| **Depth** | How many link or expansion steps may the crawler follow from the start? | Explore at most 3 levels deep | Does not cap the number of URLs at each level |
| **Request count** | How many total HTTP requests may be sent? | At most 800 requests in the test run | Does not guarantee instantaneous rate or safety of individual requests |

Beyond these three limits, configure **request rate (RPS)**, **concurrency**, **per-request timeout**, **retry count**, **scope allowlist**, and **emergency stop conditions**.

For example, a spider with depth 1 can still discover 20,000 URLs on a catalog page. Conversely, firing 500 requests in 10 seconds can overwhelm a staging environment. A 15-minute limit will not stop the scanner from hitting a data-deletion endpoint in the first minute.

**Principle:** enforce **duration + depth + total requests + rate/concurrency + scope/action policy** together, then measure how closely the tool honors them.

## 2. Understanding the Lifecycle of a DAST Run

Not all DAST duration or requests come from a single step. A typical pipeline includes:

~~~mermaid
flowchart TD
    A["Confirm scope, authorization, and budget"] --> B["Deploy staging and health check"]
    B --> C["Prepare session, data, and test accounts"]
    C --> D["HTML / AJAX crawl / OpenAPI import"]
    D --> E["Passive scan on observed traffic"]
    E --> F{"Active scan permitted?"}
    F -->|No| G["Summarize coverage and findings"]
    F -->|Yes| H["Active scan on approved endpoints"]
    H --> G
    G --> I["Triage, retest, cleanup, and CI/CD report"]
~~~

Each phase behaves differently:

| Phase | Sends HTTP requests? | Budget items to watch |
| --- | --- | --- |
| Health check, login, fixture setup | Yes | Setup time, request count, and permissions |
| Traditional Spider / HTML crawler | Yes | Depth, link/URL count, duration, request count, and RPS |
| AJAX Spider / browser-driven crawl | Yes | Browser time, actions, URLs, state changes, and request count |
| OpenAPI import | Reading the spec may not immediately send business API requests | Number of operations brought into scope and impact when requests actually run |
| Passive scan | Analyzing collected messages does not send active test payloads | Queue drain time, memory, and message count |
| Active scan | Yes, can send many request variants | Total requests, duration, rules, concurrency, rate, and permitted endpoints |
| Retest and reporting | May send verification requests | Dedicated budget for verification, cleanup, and logs |

**Key distinction:** passive scanners analyze collected data without emitting active probes, yet **the spider/proxy collecting that data** still generates traffic. When ZAP Automation Framework marks a job complete, do not assume all load stopped if browsers, parallel jobs, async requests, or passive queues remain active. Check the status of the entire pipeline.

## 3. Duration Limits: Multiple Clocks, Not Just CI Timeout

A test run typically has multiple time boundaries:

1. **Request timeout:** max wait for a single TCP connection or HTTP response.
2. **Crawl time limit:** duration allotted to URL discovery.
3. **Active scan time limit:** duration allotted to active probes.
4. **Passive scan wait time:** time allowed for queued messages to finish analysis.
5. **Overall job deadline:** covers tool startup, login, discovery, scanning, reporting, and cleanup.

### 3.1. Setting an overall deadline

Suppose a CI job has a **25-minute** maximum budget. Never allocate all 25 minutes to active scanning alone and hope reporting still fits. Illustrative plan:

| Phase | Max budget |
| --- | ---: |
| Health check and test session | 3 minutes |
| Spider and API collection | 6 minutes |
| Passive scan and queue drain | 3 minutes |
| Approved active scan | 8 minutes |
| Report export, cleanup, and buffer | 5 minutes |
| **Total** | **25 minutes** |

These are hypothetical numbers for a small test system, **not universal defaults for every application or ZAP setup**. If crawling finishes early, policy may allow reallocating spare time; upon hitting a hard deadline, stop safely and mark unfinished phases as **scan incomplete**.

### 3.2. Per-request timeout

Too short a timeout makes the scanner log connection errors while the app is working normally; too long lets a hung endpoint tie up workers and stall the job. Measure normal response times, p95/p99 percentiles, and endpoint traits. Timeout is also not an overload control: many concurrent requests waiting 30 seconds can still exhaust connections/databases.

**States to distinguish:**

- **Completed:** phase finished all planned tasks within limits.
- **Time-limited:** stopped due to time limit; partial work may exist.
- **Timeout error:** a request or step failed waiting too long.
- **Stopped for safety:** halted early due to service health, scope breach, or data impact.
- **Authentication failed:** scan never entered protected flows even as the clock kept ticking.

Never report “no vulnerabilities” if active scanning stopped at minute two before covering critical endpoints.

## 4. Discovery Depth: Understand How Your Crawler Defines It

**Crawl depth** usually refers to expansion steps from a starting point in the link/discovery graph, though exact counting and semantics depend on the crawler type and tool version.

Conceptual example:

~~~mermaid
flowchart TD
    H["Homepage: level 0"] --> P["/products: level 1"]
    H --> A["/account: level 1"]
    P --> D["/products/42: level 2"]
    P --> S["/search: level 2"]
    A --> O["/orders: level 2"]
    D --> R["/reviews/42: level 3"]
    O --> X["/orders/1001: level 3"]
~~~

If policy caps discovery at **depth 2** in this model, level 3 URLs are not expanded. However, different tools count differently or treat redirects/forms/actions by their own rules, so **verify logs and docs for your exact version**.

### Link depth differs from URL path depth

You cannot use the number of slashes in a path as crawl depth:

- The homepage may link straight to **/api/v1/orders/1001/lines/3**—long path, yet one discovery hop.
- `/shop` may step through endless pagination on the same path **/search?page=n**; link depth rises even though path structure stays flat.
- APIs lack HTML links, so link crawlers may **miss them completely**, even one segment beneath root.

### Depth and breadth are separate dimensions

`/products` may link to 1,000 product pages. A depth limit of 2 still allows discovering 1,000 pages at the next tier. To control volume, add:

- Maximum total URLs/operations or total requests.
- Max child URLs or actions per page, if supported by the crawler.
- Exclusions for parameters generating infinite states (session IDs, timestamps, unbounded filters).
- Verified canonicalization, avoiding collapsing routes with distinct permission semantics.
- Representative sample pages per feature category.

**Never slash depth just to keep CI green** if vital functionality gets dropped. When a limit hides valid deeper paths, **seed approved endpoints directly or supply OpenAPI/browser flows** instead of blindly increasing global depth.

## 5. Risk of URL Explosion and Crawl Loops

Some applications generate near-infinite URLs:

~~~text
/catalog?page=1
/catalog?page=2
/catalog?page=3
...
/search?q=a&sort=price&currency=VND
/search?q=a&sort=rating&currency=VND
/search?q=b&sort=price&currency=VND
...
/calendar?day=2026-01-01
/calendar?day=2026-01-02
...
~~~

Session states, random query tokens, or combinatorial filters can turn a few routes into tens of thousands of URLs. Crawlers can also loop on canonicalization quirks, redirects, parameter reordering, or frontend-generated timestamped URLs.

| Symptom | Likely cause | Control |
| --- | --- | --- |
| URL count grows continuously with few new routes | Pagination or combinatorial queries | Cap parameter samples, page counts, and URL budget |
| URLs contain differing session/token values | Session ID embedded in URL | Exclude volatile keys from expansion if business-safe; never log secrets |
| Duplicate URLs from query parameter order | Weak canonicalization | Verified normalization while preserving raw evidence |
| Redirect loops | Broken login/session/HTTPS config | Limit redirects, fix auth, break loops |
| Browser continuously calls polling APIs | SPA auto-refreshing data | Limit time/actions, filter background noise when appropriate |
| Unbounded calendars/dates | Crawler walks infinite date links | Constrain date range, pick sample fixtures |
| Huge volume of static files/images | Spider fetches assets not needing deep DAST | Filter resource types when objectives permit |

Avoid stripping all query parameters blindly: **?owner=A** and **?owner=B** can alter authorization behavior. You may normalize for route coverage metrics while retaining critical variants for authorization and input validation tests.

## 6. Request Budget: Counting What Is Actually Sent

A **request budget** is the total number of HTTP requests the program is permitted to send to the target during a campaign. Before enforcing it, define **how requests are counted**:

- Do health check and login requests count toward the total?
- Does each retry count as a new request?
- Does each redirect hop to a new URL count? Must it stop if out of scope?
- Do browser-loaded images, JS, fonts, and API polling count?
- Does one active check emitting 20 test payloads count as 1 check or 20 requests?
- When multiple runners/scanners hit the same target, how are budgets aggregated?

To protect services, the practical rule is **counting every actual request sent to the target**, including retries and auxiliary calls, measured at a proxy/gateway or enforcing orchestrator. Break out counts per phase separately for efficiency analysis.

### Example 900-request total budget

| Category | Max allocation |
| --- | ---: |
| Health, auth, and fixtures | 80 |
| Traditional Spider | 250 |
| Browser/AJAX exploration | 170 |
| Approved active scan | 300 |
| Retest, cleanup, and reserve | 100 |
| **Total** | **900** |

If the traditional spider burns 250 requests finding very few new routes, do not raise the budget blindly without investigating: it may be looping on filters or hitting login pages. Switching to OpenAPI import or scripted flows is often more effective.

### Relationship between RPS, time, and total requests

Let **R** be the maximum requests/second and **T** the sending duration (seconds). At steady rate R, maximum requests sent are roughly:

\[
N_{\mathrm{rate}} \approx R \times T
\]

For instance, 2 requests/second over 300 seconds allows **about 600 requests** at steady state. Yet this math does not replace a **hard cap N**: rate limiter internals, bursts, retries, multiple workers, or browser traffic can alter actual totals. If policy sets N = 400, the orchestrator must halt at 400 even if time remains.

Clear stop-condition model:

~~~text
Stop when ANY of the following is true:
  now >= absolute_deadline
  requests_sent >= global_request_budget
  health_or_error_threshold_breached
  target_outside_allowlist
  unexpected_state_change
  operator_cancel_requested
~~~

This is policy pseudocode, **not configuration keys automatically understood by ZAP**.

### RPS is not concurrency

If each request averages 2 seconds:

- A limit of **1 concurrent request** keeps throughput below 1 request/second.
- **10 concurrent requests** can still create heavy load if each request is resource-intensive.
- **2 requests/second** does not guarantee only 2 requests are in flight at once.

Set **RPS, concurrency, timeout, and request budget** together while monitoring system health. With multiple runners, enforce an **aggregate** environment-level cap, not just per-ZAP-container settings.

## 7. Each Scanner Type Needs Its Own Limits

### 7.1. ZAP Traditional Spider

Link-based spiders may need **depth, duration, child URL/page count, scope, and authentication flow** limits depending on version. Read docs for your ZAP/Automation Framework version to select exact fields, since parameter names and counting differ across GUI, API, scripts, and add-ons.

**Scenario:** from `/catalog`, the spider hits thousands of products. Rather than crawling everything, permit a few representative sample URLs on staging and supply an API spec for unlinked routes.

### 7.2. AJAX Spider or browser-driven crawl

Browser crawlers must be bounded by **duration, actions/states, and request scope**. A single page load can fire dozens of APIs plus background polling; thus, “one action” does not equal “one HTTP request.”

Watch for:

- Client-side SPA route transitions where network URLs may look static.
- Login and token refresh generating extra requests.
- Button clicks triggering POST or DELETE.
- JavaScript fetching out-of-scope third-party origins.
- Browser background requests still in flight after clicking stops.

If browser automation lacks a global request hard cap, use a **proxy or gateway to meter and block** at the true budget.

### 7.3. Passive scan

Passive scanning analyzes collected traffic. Under high message volumes, the passive queue keeps draining after the spider stops. Cap the **queue drain wait timeout** and check whether all intended messages finished analysis.

**Never report passive scan complete** if the job terminated before queue drain without coverage evidence. Reports should separate “requests collected” from “messages processed by passive analyzer.”

### 7.4. Active scan

Active scanning sends multiple request variants per endpoint. Request counts depend on rules, parameters, methods, sessions, config, and retries. Hence never deduce **10 endpoints × 5 rules = 50 requests**.

Best practices:

1. Scan only allowlisted endpoints/methods.
2. Exclude actions creating real transactions, deleting resources, or sending unintended notifications.
3. Scope rules/probes to risk and goals instead of enabling everything by default.
4. Set maximum duration and monitored request counts specifically for active scan.
5. Lower concurrency and rate on heavy endpoints; use fixtures and isolated environments.
6. Halt on rising HTTP 429/5xx, state risks, or breached health thresholds.
7. Record **which rules actually finished**, avoiding claims of “full active scan complete.”

**Important:** a ZAP job duration setting is not automatically a total request hard cap. Verify what your tool version truly enforces and add external controls where needed.

## 8. Designing Verifiable Budget Policies

A strong policy defines **both intent and enforcement mechanisms**:

| Policy group | Illustrative value | Mechanism to verify |
| --- | --- | --- |
| Environment | Isolated staging | Scanner configured with exact base URL and DNS |
| Host/path/method | Approved hosts only; exclude payments and deletes | Context/allowlist and redirect validation |
| Total duration | 25 minutes | Orchestrator deadline with backup cleanup |
| Crawl timeout | 6 minutes | Spider/browser config and watchdog |
| Active timeout | 8 minutes | Scan config and stop-state check |
| Max crawl depth | 3 levels per crawler | Inspect actual crawled URLs in history |
| Max total requests | 900 | True HTTP counter and hard stop |
| Rate | 2 RPS to target | Throttle/proxy/gateway across all workers |
| In flight | At most 2 | Semaphore or global concurrency cap |
| Retry | Low, eligible requests only | Retry policy, backoff, counted in budget |
| Abort | Sustained 429, 5xx, latency, out-of-scope | Monitoring and kill/stop mechanism |

### Illustrative internal governance YAML

~~~yaml
dast_budget_plan:
  application: demo-shop
  environment: isolated-staging
  approval: SEC-DAST-EXAMPLE
  owner: shop-platform

  scope:
    base_url: https://staging-shop.example.test
    allowed_paths:
      - /
      - /search
      - /api/products
      - /api/cart
    excluded_paths:
      - /api/payments/live
      - /admin/delete
    follow_external_redirects: false

  hard_limits:
    overall_minutes: 25
    max_total_http_requests: 900
    requests_per_second: 2
    max_in_flight: 2

  phase_limits:
    setup_minutes: 3
    spider_minutes: 6
    max_spider_depth: 3
    passive_drain_minutes: 3
    active_minutes: 8
    cleanup_and_reporting_minutes: 5

  safety:
    data: synthetic-only
    stop_on_out_of_scope: true
    stop_on_unexpected_write: true
    stop_on_health_regression: true
    retry_budget_included: true

  evidence:
    count_requests_at: controlled-proxy-or-gateway
    record_scan_coverage: true
    redact_auth_headers: true
~~~

**This is an illustrative policy format only**, not runnable ZAP Automation Framework YAML. Fields like `max_total_http_requests`, `max_in_flight`, or `max_spider_depth` **are not guaranteed to share these names or native ZAP support**. A real pipeline must map each item to supported options or an external orchestrator/proxy, then test stop enforcement.

## 9. Applying in OWASP ZAP: Separating Parameters from Real Guarantees

ZAP can be driven via UI, API, scripts, or the **Automation Framework**, using jobs like spider, passive scan wait, active scan, and report. Exact parameter names and options vary by version and add-ons; never assume a field exists merely because it appears in internal policy.

### Safe configuration workflow

1. Create a **context** containing only approved hosts/paths; test excluded URLs.
2. Configure test accounts, logged-in state, and session-expiry detection.
3. Choose discovery method: traditional spider, browser/AJAX, or OpenAPI import.
4. Set tool-supported crawl limits: **duration and depth**, plus extra limits if available.
5. Define when to wait for passive scan completion and the **drain timeout**.
6. If authorized, configure active scan with appropriate rules/endpoints, duration, and load.
7. Enforce **hard request caps, RPS, and concurrency** at an observable/enforcing layer if ZAP lacks direct support.
8. Run a very short smoke test and inspect HTTP history, gateway logs, and stop conditions.
9. Only then promote into CI/CD pipelines with monitoring, reporting, and cleanup.

### Example baseline command in an authorized environment

Some ZAP distributions provide **zap-baseline.py** to run a time-limited spider followed by passive scanning. Example:

~~~bash
# Illustration only for authorized staging.
# Verify -m semantics on your exact ZAP version.
zap-baseline.py -t https://staging-shop.example.test -m 3 -r baseline-report.html
~~~

In common script versions, **-m** sets spider duration in minutes; it is **not an absolute request count cap** and must not be treated as a **hard container/pipeline deadline**. Baseline is also **not equivalent to an active scan**. Check `--help` and documentation for your ZAP version before running and adapt to organizational policy.

Never run examples against production or unauthorized hosts. Domains ending in **example.test** are placeholders only.

### Why sufficient config does not guarantee limits took effect

A job may specify “max duration 5 minutes,” yet:

- A browser keeps firing background requests after a step finishes.
- Multiple runners scan the same host concurrently, exceeding total limits.
- A scanner retries errors automatically without counting them toward internal quotas.
- Another proxy or integration test layer generates extra requests.
- The crawler already dispatched a burst of requests before receiving a stop signal.

Therefore, verify at the point **observing actual requests** (e.g., authorized proxy/gateway/logs). If a strict hard cap is needed, enforcement must block new requests *before* dispatch; a lagging counter only detects breaches after the fact.

## 10. Managing Errors, Retries, and Rate-Limit Responses

### 10.1. HTTP 429 and Retry-After

When a target returns **429 Too Many Requests**, it usually signals rate limiting/quota enforcement. If **Retry-After** is present, honor the server's wait directive and lower load; never add threads to “finish on time.” Repeated 429s indicate budget/config must be reduced or testing halted.

### 10.2. Retries must count against the budget

Suppose request A times out and the scanner retries twice; server load actually saw **three requests**, even if the client logs one “test case.” Cap retries, use backoff, and never auto-retry POST/DELETE operations that may have caused side effects.

A client-side timeout **does not prove the server failed to process the request**. Before retrying writes, verify idempotency, request IDs, and resource state.

### 10.3. Stopping for service health

Stop thresholds should be approved by the service owner and measured on staging:

| Signal | Response |
| --- | --- |
| Sustained increase in HTTP 429 | Slow down/pause; never compensate with retries |
| Rising 5xx rate or latency above baseline | Reduce load, inspect logs, and halt if policy breached |
| CPU, memory, connection pool, or queue over threshold | Stop per runbook and notify owner |
| Expired tokens, unexpected repeated 401/403 | Pause discovery, fix session; do not scan blindly |
| Request sent to host outside allowlist | Abort immediately; audit redirects and header/secret rules |
| Unexpected orders/transactions/emails created | Stop immediately and inspect data/test accounts |
| Hit deadline or request budget | Stop and export results for completed portion |

### 10.4. Caution with depth and third-party API requests

A website link can point to payment processors, IdPs, analytics, CDNs, or vendor environments. **Never increase depth or follow external redirects** into those systems without explicit authorization. If an internal endpoint calls partner APIs, use an approved stub/sandbox to prevent out-of-scope side effects.

## 11. Tracking Actual Counts and Coverage

A credible DAST report separates **allocated budget**, **consumed budget**, and **analyzed scope**.

| Metric | Example | Meaning |
| --- | --- | --- |
| Planned max requests | 900 | Permitted ceiling |
| Actual HTTP requests | 720 | Real requests recorded at proxy/gateway |
| Crawler URLs discovered | 120 | Newly found URLs |
| Distinct method + route | 36 | Normalized operations observed |
| Authenticated operations | 22/30 planned | Subset with valid requests under test roles |
| Active tested operations | 12 | Units that received appropriate active probes |
| Max observed crawl depth | 3 | Depth recorded by the crawler |
| Elapsed time | 18 minutes | Job runtime |
| Passive queue remaining | 0 | Whether queue drained completely |
| Incomplete/excluded operations | 18 | Gaps from limits, scope, or errors |

### Why URL count and request count differ

One URL can receive multiple requests for login, data reads, parameter variants, or multiple active rules. One route can also expose GET, POST, and DELETE with totally different impacts. Discovered URL count **does not** show request volume or testing depth per operation.

### Calculating operation coverage

If inventory lists 40 operations **authorized** for testing in the cycle and DAST tested 28 per agreed criteria:

\[
Coverage_{operation} = \frac{28}{40} \times 100\% = 70\%
\]

A 70% rate **does not** mean the system is 70% secure. Explicitly document why the remaining 12 operations went untested—role, data preconditions, budget, exclusions, or missing tool support.

Measure multiple levels:

- **Discovered:** scanner knows the operation/URL.
- **Reached:** request sent and real app response received, not just a login page.
- **Passive-analyzed:** message processed by passive scanner.
- **Active-tested:** appropriate active probes ran to completion.
- **Verified:** finding triaged or test verified.

**Never collapse these states** into a single “DAST passed” box.

## 12. Prioritizing Budgets by Risk

With finite budgets, prioritize by risk and business coverage rather than arbitrary URL discovery order.

### Example: 4 route groups

| Route group | Importance | Strategy under tight budgets |
| --- | --- | --- |
| Login, authentication, authorization | High | Prepare test accounts/roles; reserve budget for valid negative cases |
| Data-input and upload APIs | High | Pick sample requests, relevant rules, and synthetic data |
| Public content and search pages | Medium | Sample crawl; avoid infinite filter/pagination loops |
| Static assets | Low if free of sensitive logic | Check relevant config/headers, minimize deep crawling |

One design uses **2 tiers**:

1. **Fast PR tier:** a few minutes, scoped to changed endpoints and critical samples, focusing on startup, config/auth, and passive checks; any active checks require approval and low impact.
2. **Deep post-merge/periodic tier:** longer budget, full roles, API specs, and approved rule sets with tight monitoring.

Checking only “changed paths” can miss issues in gateway configs, shared libraries, or cross-service flows. Combine SAST results and periodic full-scope schedules to close unverified gaps.

### Allocate by goal, not by tool

If an admin reporting API is high-risk yet the crawler cannot authenticate, giving extra runtime to an anonymous spider accomplishes little. Fix the auth profile or import valid requests first, then direct budget to priority endpoints.

## 13. CI/CD: Completion Criteria and Required Status Reporting

Example diagram:

~~~mermaid
flowchart LR
    A["PR / merge"] --> S["SAST: Semgrep + CodeQL"]
    S --> B["Build + deploy staging"]
    B --> H["Health/auth + budget check"]
    H --> D["ZAP discovery with depth/time/request limits"]
    D --> P["Passive scan + queue drain"]
    P --> Q{"Active scan permitted?"}
    Q -->|Yes| X["Active scan within budget"]
    Q -->|No| R["Coverage + findings"]
    X --> R
    R --> G{"Completed / incomplete / safety stop?"}
    G --> F["Policy gate and evidence-backed tickets"]
~~~

A CI system should distinguish at least:

| Status | Meaning | Action |
| --- | --- | --- |
| **COMPLETED_NO_FINDINGS** | Planned checks finished with no findings | Report scope and limits; do not call it a security certification |
| **COMPLETED_WITH_FINDINGS** | Finished with alerts | Triage per rules and policy |
| **INCOMPLETE_TIME_LIMIT** | Timed out before required jobs finished | Report missing coverage, schedule follow-up, or adjust plan |
| **INCOMPLETE_REQUEST_LIMIT** | Hit request ceiling | Service protection worked; log unscanned parts |
| **INCOMPLETE_AUTH** | Invalid session/token, missing roles | Fix config; never treat 401/403 as safe |
| **FAILED_TOOL_OR_ENV** | Tool, network, API, or environment failure | Separate from security findings, investigate pipeline |
| **STOPPED_FOR_SAFETY** | Overload/out-of-scope/data-impact trigger fired | Do not auto-retry; notify owner and follow runbook |

**Finishing within limits** and **achieving sufficient scope coverage** are two distinct criteria. If depth=2 hides an important deeper business step, even a clean crawler exit must record a **coverage gap**.

### Minimum evidence in artifacts

- Repository/commit, deployment build, target URL, and approved environment.
- ZAP version, add-on/automation config revision, and auth profile.
- Start/end timestamps, per-phase time limits, and termination reason.
- Configured vs. observed depth, and observed URLs/routes/methods.
- Actual total requests, observed RPS/concurrency, and 401/403/429/5xx counts.
- Expected vs. tested operations/roles ratio and missing items.
- Enabled passive/active rules and completion status.
- Findings with **cookie/token/secret-scrubbed** requests/responses and triage verdicts.

## 14. Calculation and Configuration Selection Exercise

Suppose an application's staging environment has:

- 1 homepage linking to 25 category pages.
- Each category page linking to 40 distinct product pages.
- 12 authenticated API operations listed in OpenAPI.
- Tool limits: max 15 minutes, hard cap 500 HTTP requests, and 2 RPS rate limit across the **entire target**.

**Question 1:** If the crawler reaches product pages (level 2 in the example) and each URL takes one request, how many requests are theoretically needed just to fetch the HTML pages before redirects/subresources?

Minimum total in this model: **1 + 25 + 25 × 40 = 1,026 requests**. This exceeds the 500 hard cap even though depth is only 2—showing that **a depth cap is not a request cap**.

**Question 2:** With only a 2 RPS limit, is staying under 500 requests in 15 minutes guaranteed?

No. 15 minutes = 900 seconds; steady 2 RPS can emit **roughly 1,800 requests**, far above 500. You need the **500 hard cap** shared across crawler, auth, API, and scan. True counters must include auxiliary requests.

**Question 3:** How should operation coverage be prioritized?

A sensible approach limits crawling to a few representative product pages, imports the **12 OpenAPI operations**, and uses a valid test account to issue sample requests. Record evidence that product URLs were sampled rather than exhaustively crawled. Never auto-send dangerous POST/DELETE calls simply because OpenAPI lists them.

**Question 4:** The scanner hits 500 requests after 8 minutes with 3 findings. What should the status be?

Do not mark the entire plan “scan completed.” Mark **INCOMPLETE_REQUEST_LIMIT**, list the tested scope, the three findings needing verification, and unscanned operations. The safety cap worked, yet coverage remains incomplete.

**Question 5:** Why might raising depth to 5 not help?

If the app paginates or loops on query strings, higher depth may only generate extra URL variants without reaching critical routes. First inspect missing operations/roles, choose better seed URLs/API specs, and reallocate budget by risk.

## 15. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting only a CI timeout | Scanner can flood requests before deadline | Add request cap, RPS, concurrency, and stop rules |
| Setting only depth | One level can hold thousands of URLs | Cap total URLs/requests and prevent loops |
| Treating path length as crawl depth | Misunderstands discovery behavior | Check actual crawler depth semantics and logs |
| Sharing budgets across uncoordinated runners | Aggregate traffic exceeds ceiling | Global counter/enforcer, serialize when needed |
| Ignoring retries, redirects, and browser traffic | Actual load exceeds client stats | Measure true requests at proxy/gateway |
| Adding workers to offset HTTP 429 | Worsens load and risks account lockout | Back off, throttle down, and stop per policy |
| Active-scanning all endpoints | Creates orders, deletes data, or hits third parties | Restrict methods/paths/rules, use sandboxes and fixtures |
| Stopping passive scan while queue is full | Collected messages go unanalyzed | Drain queue with timeout and report gaps |
| Unnoticed login session expiry | Only scans 401/403 or login pages | Auth smoke tests and health checks per role |
| Treating scan timeout as “0 defects” | False negative reporting | Classify incomplete/failed and report coverage |
| Not versioning ZAP config | Cannot reproduce request counts | Version-control policies, tools, and add-ons |

## 16. Pre-Deployment DAST Configuration Checklist

**Scope and safety**

- [ ] Only approved hosts, paths, methods, and environments are included.
- [ ] High-impact endpoints, third-party services, and out-of-scope redirects excluded.
- [ ] Test accounts/tenants and synthetic data used; an owner can halt scans.
- [ ] Session state, rate, resources, and stop conditions are monitored.

**Budgets and tooling**

- [ ] Overall deadline plus dedicated budgets for crawl, passive queue, active scan, and reporting.
- [ ] Depth defined per actual crawler; not confused with path depth.
- [ ] True request hard cap counting retries, redirects, and browser traffic.
- [ ] RPS, concurrency, timeouts, and retries capped—not relying on depth/time alone.
- [ ] Verified which settings your ZAP/Automation Framework version enforces; unsupported caps enforced externally.
- [ ] Counters/monitors alert on out-of-scope requests, 429/5xx, and data mutations.

**Results and CI/CD**

- [ ] Reports actual requests/URLs/operations and elapsed duration/depth.
- [ ] Distinguishes discovered, reached, passive-analyzed, active-tested, and verified.
- [ ] Any phase truncated by budget reports incomplete, never automatic pass.
- [ ] Secret-redacted request/response evidence, tool/rule versions, and commit/deploy attached.
- [ ] Follow-up plan exists for unreached operations.
- [ ] Retests and remediation obey the same scope—never loosen safety limits when findings appear.

## Key Takeaway

**Duration** limits protect schedules, **depth** controls link expansion, and **request count** protects interaction budgets. These three limits **complement rather than replace each other**: you still need rate limits, concurrency caps, strict scope, valid auth, and health-based stop conditions. In ZAP, verify real parameters for your version and meter requests where limits can be enforced. When a budget runs out, stop per policy and report **scanned scope alongside gaps**; never equate “scan finished” with “fully tested.” That transparency lets DAST combine effectively with SAST in CI/CD.
