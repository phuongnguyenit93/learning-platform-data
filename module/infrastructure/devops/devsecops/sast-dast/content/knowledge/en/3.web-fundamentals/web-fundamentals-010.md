# Reverse Proxies, API Gateways, WAFs, and How They Affect Scan Observations

## 1. Why Understand the Layers in Front of an Application?

When testing a web application, testers commonly send requests to a URL like `https://staging.example.test/api/orders`. Yet the business service might not receive that request directly. Along the way, requests may pass through a **reverse proxy**, **API gateway**, **Web Application Firewall (WAF)**, and other network components.

These layers can rewrite paths, enforce authentication, apply rate limits, block requests, issue redirects, serve cached content, or generate their own HTTP responses. Consequently, a DAST alert tied to **observed URLs and responses** does not automatically reflect backend source code or backend behavior directly. Conversely, a WAF blocking a suspicious payload **does not prove the backend bug is fixed**.

This lesson belongs to the **Web Fundamentals** chapter of the **DEVSECOPS_SAST_DAST** module. Within the module, SAST performs static security analysis on source code, while DAST tests the running application; learners need to choose techniques, verify results, handle false positives, and integrate checks in CI/CD with tools such as **Semgrep, CodeQL, and OWASP ZAP**. Understanding intermediary architecture is essential for reading DAST results accurately.

**Learning objectives:**

1. Distinguish the roles of a reverse proxy, API gateway, and WAF, even when a single product performs multiple roles.
2. Explain request/response modifications that can skew scanner observations.
3. Interpret signals such as `301/302`, `401/403`, `429`, `502/504`, caching, headers, and block pages without hastily blaming the backend.
4. Design scan scope, authenticated sessions, correlated logging, and control checks to separate application bugs from intermediary behavior.
5. Combine SAST and DAST in CI/CD to verify both **bugs at the source** and **behavior at the live entry point**.

## 2. Picture of an HTTP Request Path

Illustrative architecture:

```mermaid
flowchart LR
    U["Browser / ZAP"] --> E["Public entry point"]
    E --> W["WAF"]
    W --> P["Reverse proxy"]
    P --> G["API gateway"]
    G --> A["Service A"]
    G --> B["Service B"]
    A --> DB[("Database")]
    B --> DB
```

This is **one example processing flow**, not a mandatory sequence. In real deployments, a WAF may be embedded in a CDN, load balancer, or reverse proxy; a gateway may handle routing, TLS, and security policies; simple apps may omit a gateway entirely.

A request crosses notable boundaries:

| Boundary | What Can Happen | Impact on Scanning |
|---|---|---|
| Client -> entry point | DNS, TLS, domain, path, cookies, and tokens are sent | The scanner sees only the endpoint it actually connects to and whose certificate it validates. |
| Entry point -> WAF | Rules inspect, log, allow, block, challenge, or rate-limit requests | DAST may observe the WAF's response before traffic reaches the app. |
| WAF/proxy -> gateway | Path rewrites, header edits, routing, auth, rate limiting, caching per config | Public URLs may differ from backend URLs; responses may originate from proxy/gateway. |
| Gateway -> service | Forwards identity/auth context, applies policies, timeouts, retries | Two externally identical requests may hit different services or versions. |
| Service -> database/other | Executes business logic, queries, data mutations | Source-code bugs may reside here while masked by outer layers. |
| Return path to client | Intermediaries may add/alter headers, compress, cache, remap status codes | Final HTTP evidence may not match the service's original response. |

**Observations from an external DAST scanner** capture end-to-end behavior between the scanner and the reachable URL. That helps evaluate exposure at the entry point, yet does not by itself identify which component produced each response.

## 3. What Is a Reverse Proxy and How Does It Affect Results?

A **reverse proxy** sits in front of one or more servers, accepting client requests and forwarding them to appropriate upstreams. Clients generally know only the proxy's domain name, not the backend's internal address.

Reverse proxies commonly handle:

- **Routing:** forwarding `/api/` to backend APIs and `/assets/` to static asset delivery.
- **TLS termination:** handling HTTPS at the edge; proxy-to-upstream traffic may be encrypted or plain depending on network design.
- **Load balancing:** distributing requests across multiple instances.
- **Request modification/normalization:** adding context headers, forwarding original host/scheme/client IP, or rewriting paths.
- **Response adjustments:** compression, cache headers, security headers, HTTP-to-HTTPS redirects, and mapping upstream errors to generic error pages.

Illustrative **Nginx configuration example** (not a complete production config):

```nginx
server {
    listen 443 ssl;
    server_name staging.example.test;

    # TLS certificates, upstream definitions, and trust policies
    # must be configured separately for real environments.
    location /api/ {
        proxy_pass http://internal-api-gateway;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Here, requests to `/api/orders` forward to upstream `internal-api-gateway`. Whether Nginx **preserves or rewrites the path** depends on `proxy_pass` and `location` syntax; verify the live config. Certificates, DNS, upstream access, and many mandatory settings are omitted.

### 3.1. Key Differences When Scanning Through a Proxy

**Redirects.** HTTP may return `301/308` redirecting to HTTPS. Scanners must follow the right URLs and avoid mixing HTTP and HTTPS alerts when assessing risk.

**Host/path rewrites.** `/public-api/v1/users` may be rewritten by the proxy to `/users` at the backend. If a spider takes internal paths from OpenAPI and calls them directly on the public host, many requests may return `404` even though the routes exist after proper rewriting.

**Proxy-injected headers.** `Strict-Transport-Security` may be configured at TLS termination; `Content-Security-Policy` may be added by the proxy on HTML pages. DAST results at the public URL must be attributed to the right layer. Evaluate CSP and other headers by content type and protection goal rather than demanding HTML-style headers on every JSON response.

**Substituted error pages.** Proxies may return `502 Bad Gateway` when upstream is unreachable, or serve `index.html` with `200 OK` for every unknown path in an SPA. Relying solely on HTTP status codes can lead to false conclusions.

**Caching.** Edge/proxy layers may serve cached content without calling the backend. When checking authorization flaws or sensitive data, verify what is cached, whether cache keys isolate users/tokens, and whether inspected responses actually hit the service.

### 3.2. Forwarding Headers and Trust Boundaries

Headers like `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` pass context from proxy to backend, yet **clients can also send identically named headers themselves**.

Backends must trust forwarding data only from **configured trusted proxies**; the edge layer must set or sanitize headers per policy. If an app blindly trusts `X-Forwarded-For` for access decisions or rate limits, clients can spoof source identity. If it trusts arbitrary `X-Forwarded-Host` values, it may generate unintended URLs or redirects.

SAST can catch some unsafe header usage in code, while DAST observes live proxy-chain behavior. Combine both perspectives to verify flaws.

## 4. What Is an API Gateway and How Does It Differ from a Reverse Proxy?

An **API gateway** is a managed entry point for APIs, typically sitting in front of multiple services. It may use reverse proxy capabilities while adding centralized API policies such as:

- Routing by API, version, tenant, or client type.
- **Authentication:** validating tokens/API keys, integrating identity providers, passing identity context upstream.
- **Authorization:** enforcing route-, scope-, or policy-level checks; resource-level checks may still reside in services.
- **Rate limiting and quotas:** throttling requests per API key, account, tenant, or policy.
- Schema validation, request/response transformation, and aggregating data from multiple services.
- Load balancing, retries, timeouts, monitoring, logging, and metrics export.

Calling something an "API gateway" does not guarantee all of these features are enabled. Inspect actual policies and live configuration.

### 4.1. Why Gateways Complicate DAST Inference

Example request:

```http
GET /api/v1/orders/123 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token>
Accept: application/json
```

If the gateway returns `401 Unauthorized` due to an expired token, the scanner **never tested** authorization logic inside the order service. If the gateway validates only the token while the service skips order ownership checks, **Broken Object Level Authorization (BOLA)** may exist undetected by the gateway.

Similarly, a gateway schema validator may reject anomalous types before the service receives the request. That shows a control is active on the scanned path, yet is insufficient to conclude backend code handles inputs safely on every path, especially when internal routes or alternate API versions exist.

### 4.2. Gateways Can Alter the Meaning of Status Codes

| Observed HTTP Code | Possible Origin | What to Check Before Concluding |
|---|---|---|
| `200/204` | Gateway serving cache, mock response, or backend success | Did the response come from the backend? Does the payload match policy? |
| `301/302/307/308` | Reverse proxy, gateway, app, or IdP login flow | Where does `Location` point? Did the scanner follow and keep its session? |
| `401` | Gateway auth, reverse proxy auth, service | Is the token valid? Did the request reach the service? |
| `403` | WAF, gateway authz, service authz | Which rule/policy blocked it? Are there matching request IDs and logs? |
| `404` | Gateway missing route, bad rewrite, service missing resource | Do public paths align with upstream paths? |
| `429` | WAF, gateway, or service rate limiter | Which threshold triggered? Did scan rate distort coverage? |
| `502/503/504` | Proxy/gateway on upstream failure/timeout, or service error | What do connectivity, health, retry, timeout, and upstream logs show? |

**Status codes are initial clues, not definitive origin signatures.** The same code can carry very different meanings depending on architecture, auth state, and response body.

## 5. What Is a WAF, and What Does It Detect and Block?

A **Web Application Firewall (WAF)** inspects HTTP/HTTPS traffic using rule sets or detection models to identify and act on request patterns deemed risky. Depending on configuration, a WAF can:

- Detect input strings resembling SQL injection, XSS, or path traversal patterns.
- Enforce block, log/monitor, challenge, rate-limit, or custom rules.
- Decide actions using IP, URI, headers, cookies, or anomaly scores.
- Log events by rule ID, action, timestamp, and request identifier for investigation.

Not all WAFs understand business logic, behave identically, or catch every attack variant. "Detect/log only" differs fundamentally from "block"; verify the **active mode and applied rule set**.

### 5.1. A WAF Is an Additional Defense Layer

Suppose a service contains unparameterized SQL string concatenation:

```python
# Illustrative example of unsafe implementation.
email = request.args.get("email", "")
sql = f"SELECT id FROM users WHERE email = '{email}'"
rows = db.execute(sql).fetchall()
```

If a SQL-injection-like payload is blocked by the WAF with `403`, an external tester observes only that **the WAF blocked that specific request under those conditions**. Internal code may remain vulnerable. Another call path (an internal API, a route outside WAF coverage, or a WAF policy change) can expose the flaw.

Fixing at the source with **parameterized queries** (driver placeholders and APIs) remains the core remediation. A WAF mitigates risk temporarily while fixes proceed, without replacing secure coding, authentication, and authorization.

### 5.2. WAFs and False Alerts

**WAF false positive:** a legitimate request is flagged as malicious—for example, a user enters special characters in a product description that a WAF misclassifies as a payload, breaking functionality.

**WAF false negative:** a malicious request slips past rules and reaches the application.

Those two terms describe **WAF decisions**, whereas **DAST scanner** false positives/negatives concern whether scan findings reflect real vulnerabilities. A WAF `403` can prevent a scanner from reproducing a real backend flaw; meanwhile, a block page can also be misclassified by a scanner as an application result.

## 6. How Intermediary Layers Alter DAST Observations

### 6.1. Scan Blocked Before Reaching the Application

Simplified log example:

```http
GET /api/search?q=probe-input HTTP/1.1
Host: staging.example.test
User-Agent: Security-Scan-Lab

HTTP/1.1 403 Forbidden
Content-Type: text/html
X-Request-ID: lab-203

<html><body>Request blocked</body></html>
```

`X-Request-ID` and the "Request blocked" page here are **illustrative data**, not universal signatures of every WAF. Correlate events across WAF, gateway, proxy, and backend logs (where authorized). If no backend entry exists alongside a matching WAF log, the request likely stopped at the intermediary layer.

Never conclude `403` means an injection bug is fixed. The accurate result is "this specific probe was blocked along this path"; code safety must be verified via SAST, review, and authorized testing in an appropriate environment.

### 6.2. Scan Rate-Limited

ZAP or other DAST tools can send bursts of requests quickly. Gateways/WAFs may begin returning `429 Too Many Requests` or challenges, leaving subsequent URLs untested.

Consequences include:

- The scanner discovers fewer endpoints than exist.
- Results fluctuate across runs as rate limits trigger at different points.
- The tool logs rate-limiter responses instead of real API responses.
- Findings vanish on the next run even though code never changed.

Address this by checking edge rate limits, tuning scan speed, and using dedicated test accounts/keys; record how many requests failed due to throttling. Any temporary WAF/rate-limit adjustments for testing must be intentional, documented, and strictly time-bound in authorized environments.

### 6.3. Redirected to Login or Challenges

An authenticated API may return `302` to a login page or `401` from a gateway. If the scanner lacks a valid context/session, it may repeatedly scan the login page instead of business endpoints.

Verify final URLs after redirects, cookies/tokens, session lifetimes, CSRF requirements, and test account roles. Never treat a spider discovering a path as proof it accessed authenticated state.

### 6.4. Caching and Responses That Never Hit the Backend

If a CDN/reverse proxy serves cached copies, the scanner may see `200` from stale data. Especially for user-specific APIs, misconfigured cache keys become a distinct risk (cross-session data exposure). However, seeing `Age` or `X-Cache` is merely a system-dependent clue, insufficient alone to prove a cache vulnerability.

To verify, check actual cache rules, isolation by user/token/tenant, `Cache-Control` headers, response bodies, and upstream access logs.

### 6.5. Proxy Returning Success for Non-Existent Paths

An SPA may configure fallback routing to `index.html` for all frontend paths. Requests to `/missing-path` receive `200 OK` even though the backend has no matching resource. Scanners relying solely on status codes may falsely report "sensitive path exists".

Compare **body**, `Content-Type`, length, app HTML markers, and a known non-existent URL. Avoid using HTTP `200` alone as proof that a sensitive resource exists.

### 6.6. Security Headers Added, Stripped, or Duplicated

Some headers are set by the backend and then overwritten or duplicated by a proxy. The final observation at the public URL reflects what browsers/clients receive, though fixes may belong in proxy or app config.

For instance, a "missing security header" finding must specify **which response** (HTML, JSON, redirect, WAF error page) and **which entry point**. A WAF-generated error page need not carry the same header set as an application page; assess each surface against its risk policy.

## 7. Separating Application Bugs, Config Bugs, and Scanner Noise

The goal of triage is moving from an external observation to an **evidence-backed root-cause hypothesis**.

| Scan Observation | Possibilities to Investigate | Verification Step |
|---|---|---|
| Suspicious payload gets `403` | WAF block, gateway authz denial, or app rejection | Cross-check request ID, WAF rule/action, and upstream route logs. |
| Every URL returns `200` with identical HTML | SPA fallback or proxy default page | Compare body/`Content-Type` against a guaranteed non-existent path. |
| Only certain endpoints return `404` | Bad rewrite, gateway missing route, wrong API version | Compare public path against gateway routes and upstream path. |
| Most requests return `401` | Missing/expired token, broken ZAP context, gateway auth | Check login flow and authenticated sample requests. |
| `200` initially, then `429` | Rate limiting or bot mitigation | Check timestamps, thresholds, and scanner request rate. |
| "Missing header" only on error pages | Header set at a different layer | Compare real app responses and separate error pages. |
| Content unchanged after deploying a fix | Stale cache, wrong backend, incomplete rollout | Log build IDs, inspect routing/caching, and check instance versions. |
| `502/504` during scan | Slow upstream, timeout, or network error | Check health, resources, retries, timeouts, and logs. |

A finding can have **multiple concurrent causes**. For example, a WAF returns `403` while the backend still holds a flaw; both "the WAF is blocking probes" and "the code needs fixing" can be true. Never dismiss a SAST finding solely because DAST cannot reproduce it past a WAF.

### 7.1. Recording Minimal Evidence

When analyzing an alert, save necessary details within authorized scope:

1. **Scan target:** public URL, environment, expected DNS/route, timestamp, and scanner vantage point.
2. **Identity:** role, auth type, test session; never record raw tokens/passwords in reports.
3. **Request:** method, path, query, and redacted body, plus relevant headers.
4. **Response:** status, redirect chain, body/content type, relevant headers, and latency.
5. **Correlation:** request/trace ID (if any), WAF/proxy/gateway/service logs, deployed build/version.
6. **Scoped conclusion:** whether traffic reached the service, which layer responded, what evidence is still missing, and next steps.

Do not treat headers like `Server`, `Via`, or `X-Request-ID` as infallible proof: they can be stripped, altered, or spoofed. Internal logs are more reliable when proper tracing and access controls are in place.

## 8. Hands-On Example: A WAF Masking Injection Test Results

**Hypothetical context:** an internal service exposes `GET /api/users?email=...` behind a gateway and WAF. Developers suspect SQL string concatenation. The lab environment is isolated staging with synthetic data and authorized scanning.

### 8.1. Three Perspectives Simultaneously

| Perspective | What It Sees | Valid Conclusion |
|---|---|---|
| Semgrep/CodeQL scanning source | Data path from `email` parameter to SQL creation/execution if rules/queries match | Code shows a suspicious pattern needing review and fix; does not need to bypass WAF to analyze. |
| ZAP calling public URL through WAF | Normal inputs get normal responses; WAF-matched inputs get `403` | Outer layer blocked specific requests; insufficient to declare backend safe. |
| Controlled testing in isolated integration env | Same backend version, synthetic data, test-only monitored entry point | Can verify backend behavior independently of WAF effects, if authorized and safely configured. |

**Never alter DNS, bypass to internal IPs, disable WAFs, or remove production policies just to "get real results".** If layer isolation is needed during investigation, operators must provision a dedicated test environment with proper scope, access controls, and test data. "Via external layers" and "inside integration zone" tests serve distinct purposes; do not conflate their reports.

### 8.2. Verification Workflow

1. **Capture baseline:** commit/build, staging URL, routing path, WAF rule version, and test account.
2. **Run SAST:** locate relevant code, check whether parameterized queries are used and whether rules cover the flow.
3. **Run DAST on public staging URL:** use a valid authenticated session, tracking status codes, bodies, and blocked requests.
4. **Correlate logs:** inspect WAF actions/rules and request IDs; verify whether the gateway/service received the request.
5. **Classify:** a WAF `403` is a finding about **edge defense efficacy**, not proof of fixed code. If data is missing, mark "unverified" rather than "no vulnerability".
6. **Fix at source:** replace SQL concatenation with driver/ORM parameterized queries; add regression tests.
7. **Rescan:** confirm SAST no longer flags the same flaw, staging endpoint functions properly, and the WAF does not false-block valid requests.

### 8.3. Sample Responsible Conclusion

> The DAST scanner received HTTP 403 for several test probes at `staging.example.test`. Logs show the WAF blocked requests before reaching the backend. This confirms a WAF rule is active under observed conditions, yet does not establish the safety of code handling `email`. SAST analysis and code review remain necessary evidence before closing the finding.

A good report separates **what was observed** from **what is inferred** and states scope explicitly.

## 9. Configuring DAST Scope with Proxies, Gateways, and WAFs

### 9.1. Define the Goal Before Scanning

There are at least two distinct questions:

**A. "What can external users see and interact with?"** Scan via the staging public URL with WAF/gateway/proxy matching expected production topology. This measures the integrated system and exposed surface.

**B. "How does the backend alone handle requests?"** Use SAST, code review, integration/API security tests, and where necessary, tests inside an isolated staging network. Results do not directly represent the public path, yet pinpoint root causes.

Test plans must state which question is being answered. Never label a scan touching few endpoints "complete" merely because the scanner exited cleanly.

### 9.2. Prepare Routing and Authentication Documentation

Before running, clarify:

- Public base URLs, API versions/prefixes, route rewrites, and matching OpenAPI/API specs.
- TLS termination points, HTTPS paths, trusted certificates, and authorized domains.
- Login/token-refresh flows, redirects, CSRF, cookies, session expiry, and test roles.
- WAF/gateway placement, rules/actions, rate-limit thresholds, challenges, and retries/timeouts.
- Data-mutating endpoints that must be restricted or excluded from active scans.
- Where to retrieve log/trace IDs and who has permission to investigate when scans do not reach the backend.

**Authorized scan scope** covers environment, URLs, accounts, schedule, test types, and load levels. Any WAF/rate-limit adjustments for testing must be intentional, logged, and aligned with test objectives.

### 9.3. ZAP Baseline Example on Staging

Using Docker and a POSIX-compatible shell, illustrative command:

```bash
# Scan an authorized staging target.
# Current directory is mounted to store the HTML report.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

`staging.example.test` is a hypothetical address; replace it with an authorized target reachable from the container. ZAP Baseline pairs discovery with **passive scanning**; it is not a full active scan. If the scanner cannot access token-protected APIs, results reflect only the requests actually sent and received.

For APIs hard to discover from HTML, supply OpenAPI/endpoint lists and configure authentication contexts, sessions, and users. When using active scans, prepare staging with synthetic data, rate limits, time windows, and approved scope; never run active scans blindly against production.

### 9.4. Cross-Check Before Trusting a Report

After running ZAP, look past alert counts. Check:

| Verification Question | Signals to Inspect |
|---|---|
| Did the scanner hit the right base URL? | Host, protocol, public path, and final redirects. |
| Did the scanner authenticate properly? | Test cookies/tokens, status codes on privileged endpoints. |
| Did the gateway route properly? | Request IDs and route/upstream logs. |
| Did the WAF block scan traffic? | Actions, rule IDs, ratio of 403/challenge responses. |
| Was traffic rate-limited? | `429` timeline, requests per interval, quota logs. |
| Did responses actually come from backend? | Service traces/logs, bodies, headers, and caching policy. |
| Was coverage adequate? | Key endpoints, methods, roles, business states, and API versions. |
| Were alerts verified? | Request/response pairs and independent evidence, not tool-assigned severity alone. |

For instance, if a report shows 0 alerts yet 90% of protected APIs returned `401`, that represents **missing coverage**, not a secure app. The 90% figure merely illustrates missing auth; teams must measure actual metrics per run.

## 10. What Does SAST See Behind Multiple Layers?

**Semgrep and CodeQL** inspect source code/program representations via rules and queries. They do not need to send requests through a gateway or WAF to spot risky patterns inside in-scope code.

Advantages:

- SQL concatenation, input handling flaws, or dangerous API calls remain detectable even when a WAF blocks external probes.
- Findings tie directly to files, lines, or flows for targeted remediation.
- Runs on PRs before deploying test environments.

Limitations of SAST:

- Scanning service code does not inspect infra-managed WAF configs or external gateway policies.
- A single line of code cannot reveal final user-visible TLS/headers/cache/routing behavior.
- Gateway auth checks do not guarantee service resource-level authorization is right; conversely, missing middleware in a service does not prove the public endpoint is unprotected.
- Rules, queries, frameworks, and build setups can produce false positives and false negatives.

When proxy/gateway/WAF configs are stored as code, **configuration/IaC scanning** or specialized rules can supplement app SAST. Always verify those rules' scope rather than assuming app SAST catches all infra issues.

### Example Signal Correlation

| Source | Finding | Appropriate Action |
|---|---|---|
| Semgrep/CodeQL | Data flow to unparameterized SQL | Review and fix code, write regression test. |
| ZAP via public staging | Probe receives 403 from WAF | Verify WAF rule/action; note potential DAST masking. |
| Gateway/proxy audit | Auth bypass route on legacy version path | Fix routing/policy, test all entry points. |
| Role-based API test | User A views user B's order | Confirm BOLA and fix object authorization in responsible service/layer. |

These results can coexist; they reflect **distinct control layers and testing goals**.

## 11. Bringing Multi-Layer Checks into CI/CD

The goal is **two complementary sets of evidence**: potential code flaws before runtime and live deployment behavior through real entry points afterward.

```mermaid
flowchart TD
    PR["Pull request"] --> SA["Semgrep / CodeQL"]
    SA --> B["Build and tests"]
    B --> DEP["Deploy staging with gateway/WAF"]
    DEP --> HF["Check health, routes, and auth"]
    HF --> ZA["ZAP Baseline + API tests"]
    ZA --> T{"Traffic reaching target endpoints?"}
    T -- "No" --> CFG["Investigate redirects, WAF, 401, 429, rewrites"]
    T -- "Yes" --> TRI["Triage findings + correlate logs"]
    CFG --> HF
    TRI --> G["Apply risk-based release gate"]
```

### 11.1. Splitting Checks by Stage

| Stage | Activity | Conditions to Monitor |
|---|---|---|
| PR | Semgrep/CodeQL; review proxy/gateway config changes if present | New findings, code context, managed rules, review policies. |
| Build/unit/integration | Unit tests, API authorization tests, data rule checks | Business invariants verified independently of WAF. |
| Staging deploy | Deploy app with expected edge route config | Routing, DNS, TLS, upstreams, build ID, and logging active. |
| Smoke test | Verify public URLs, auth, redirects, and one authorized endpoint | Confirms scanner will reach service with valid session. |
| DAST | ZAP Baseline/API tests; active scans in authorized jobs | Actual coverage, 401/403/429 rates, upstream arrival. |
| Triage/release | Correlate evidence, fix code or edge config | Critical issues resolved, testing gaps recorded. |

### 11.2. Gates Must Separate "Clean" from "Could Not Scan"

A pipeline should distinguish at least:

- **SCAN_ERROR:** connection failures, broken auth, proxy/gateway errors, tool misconfig.
- **NOT_COVERED:** critical routes, roles, or states never invoked cleanly.
- **FINDINGS_NEED_TRIAGE:** alerts present, origin and severity unverified.
- **VERIFIED_ISSUE:** confirmed evidence of flaws in code, gateway, WAF policy, or deployment.
- **TESTED_NO_FINDING:** specified scoped tests ran cleanly and found no issues in those cases.

Never turn `SCAN_ERROR` or `NOT_COVERED` into a pass simply because a report file is empty. Conversely, never equate every alert from a WAF block page with a backend vulnerability.

### 11.3. Managing Environment Differences

Staging and production may differ in DNS, gateway versions, WAF rule sets, rate limits, TLS termination, or caching. Record the **actual configs and versions** of the tested system. A staging PASS does not guarantee production parity; nor does a staging FAIL automatically imply production status when paths diverge.

When updating WAF policies, API gateways, or proxy routes, run regression tests with **valid requests** to prevent false blocks alongside **invalid requests** in authorized environments to verify expected defenses.

## 12. Practice Exercise: Investigating an Unusual ZAP Report

**Hypothetical scenario:** ZAP scans staging for a retail system. The report shows very few alerts. Request history includes:

```text
GET /api/items?category=books       -> 200
GET /api/orders                      -> 302 /login
GET /api/orders/123                  -> 302 /login
GET /api/search?q=sample             -> 200
GET /api/search?q=scan-marker        -> 403
GET /api/search?q=scan-marker        -> 403
GET /api/health                      -> 429
GET /api/nonexistent                 -> 200 (text/html, SPA page)
```

This is **simulated data**, insufficient to assert which request was an attack payload or which policy fired.

### 12.1. Analysis Prompts

1. Why can you not conclude "the orders API is secure" from the two `302 /login` responses?
2. For the `403` on `/api/search`, what additional information shows whether the WAF or backend returned it?
3. How does `429` reduce coverage of subsequent requests?
4. Why does `/api/nonexistent` returning 200 not prove that path exists on the backend?
5. How should you correlate a SAST finding if CodeQL/Semgrep flags injection risk in search code?

### 12.2. Sample Triage Table

| Observation | Test Status to Record | Additional Evidence Needed |
|---|---|---|
| `/api/items` returns 200 | Endpoint responded; not all rules necessarily tested | Inspect body, role, data, and targeted probes. |
| `/api/orders` redirects to login | **NOT_COVERED** for post-login logic | Configure auth session and test accounts. |
| `/api/search` returns 403 | **Needs triage**, backend safety unconfirmed | WAF action/rule, request ID, gateway/backend logs, source code. |
| `/api/health` returns 429 | **Throttled / rate limit hit** | Scan rate, quota/rate limit, controlled retry. |
| `/api/nonexistent` returns HTML 200 | **Suspected SPA fallback** | Compare body with `index.html` and upstream logs. |

### 12.3. Extended Practice

On team-managed staging, add a test account so ZAP reaches `/api/orders`. Record public vs. upstream paths, trace request IDs across layers, rerun the scan, and compare:

- Number of business endpoints reached cleanly.
- Number of responses generated by WAF/gateway.
- Number of findings with evidence of requests reaching the backend.
- Number of confirmed findings, false positives, or still-insufficient-data items.

The goal is not maximizing alerts at any cost, but **knowing precisely what was tested**.

## 13. Common Misconceptions

**"DAST got 403, so the backend is safe."** False. The response may come from a WAF, gateway, or service; one blocked request does not prove every path is blocked or the root bug is fixed.

**"DAST reported 0 alerts, so there are no vulnerabilities."** False. Inspect auth, redirects, WAF, rate limits, endpoint coverage, and rule coverage.

**"With an API gateway, the backend doesn't need authorization checks."** False. Gateways typically check identity/scopes/routes; resource ownership and business rules often require accurate checks in the service.

**"SAST finds every reverse proxy and WAF flaw."** False. SAST sees only in-scope code/representations/configs within rule capability. Runtime policies may sit outside that scope.

**"Disabling the WAF makes DAST accurate."** Not a universal rule. Changing the WAF changes the system under test. To isolate root causes, use an appropriate test environment and log results per path separately.

**"HTTP 200 always proves the request hit a business endpoint."** False. Caches, gateway mocks, or SPA fallbacks can return 200 without running intended logic.

## 14. Conclusion

A **reverse proxy** handles receiving, forwarding, and transforming traffic; an **API gateway** manages API entry points and centralized policies; a **WAF** inspects, monitors, and optionally blocks traffic per defensive rules. Capabilities often overlap or ship inside one product.

When reading test results, always ask **"which layers did the scanner traverse, did requests reach the backend, and who generated the response?"**. Assign findings to a component only after checking routes, auth, WAF/rate limits, caches, and logs. SAST with Semgrep/CodeQL surfaces risks in source code; DAST with ZAP probes live behavior at the running entry point. Combining both with authorization tests, business rules, and infrastructure checks leads to grounded conclusions, accurate root-cause fixes, and reliable CI/CD.
