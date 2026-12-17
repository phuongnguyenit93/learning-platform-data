# Detecting WAF Responses, Rate Limits, and Infrastructure Errors That Skew Results

## Lesson Objectives

A **DAST (Dynamic Application Security Testing)** scan using **ZAP** can finish with very few alerts yet leave most of the application untested: requests blocked by a **WAF (Web Application Firewall)**, APIs returning **429 Too Many Requests**, expired login sessions, reverse proxies returning **502/503/504**, or servers returning generic error pages instead of business logic. If a scanner treats those responses as valid outcomes, teams risk **false negatives**, **false positives**, or metrics misrepresenting actual tested coverage.

This lesson belongs to the **DAST Configuration** chapter of the **DEVSECOPS_SAST_DAST** module. Within this module, **SAST** analyzes source code or configuration with tools like **Semgrep** and **CodeQL**; **DAST** inspects a running deployment, e.g., using **ZAP**. Learners must read and verify results, triage false positives, and integrate checks into **CI/CD**. This lesson focuses on **detecting and classifying WAF, rate-limit, and infrastructure signals before interpreting DAST results**—not on evading defensive controls.

After completing this lesson, you will be able to:

1. Distinguish responses from the **application**, **WAF/CDN/API gateway**, **rate limiter**, and **infrastructure** using multiple evidence sources.
2. Establish a **valid baseline** confirming the scanner actually reaches target business functionality.
3. Interpret HTTP status codes, bodies, headers, latency, request IDs, and logs carefully without inferring causes from a single signal.
4. Configure ZAP scope, pacing, authentication, stop conditions, and evidence in authorized environments.
5. Report valid coverage, blocked/throttled/failed cases, impacts on TP/FP/FN, and CI/CD quality gates.

> **Practice rule:** Test only assets, accounts, and time windows authorized by the system owner. Never disable WAFs, rotate IPs, cycle accounts, distribute traffic, or obfuscate requests to bypass rate limits. When defenses block a scanner, coordinate with the owner for an **approved test scenario**; never treat blocked responses as proof of application security.

## 1. Why Are DAST Results Easily Distorted?

In SAST, tools inspect source code or program representations. In DAST, scanners send requests to a **running application**, traversing multiple layers before reaching business code.

~~~mermaid
flowchart LR
    A["ZAP / browser test"] --> B["DNS, TLS, CDN, load balancer"]
    B --> C["WAF / bot protection"]
    C --> D["API gateway / rate limiter"]
    D --> E["Authentication / session"]
    E --> F["Application routes"]
    F --> G["Services / database"]
    G --> F
    F --> A
    C -. "Block/challenge" .-> A
    D -. "429/503" .-> A
    B -. "502/504/TLS error" .-> A
~~~

Depending on architecture, these layers may be reordered, combined, or bundled into one appliance. Systems can also enforce **multiple rate-limit tiers**: CDN, API gateway, middleware, and application code.

### 1.1. Three critical distortions

| Distortion | What happens | Consequence |
| --- | --- | --- |
| **False negatives from never reaching the app** | Probes blocked by WAF before reaching handler | Scanner cannot observe risky code behavior |
| **False positives from intermediary responses** | Block or generic error page parsed as app content | Alerts wrongly attributed to endpoint logic |
| **Coverage/performance distortion** | 429s, timeouts, login redirects, or 5xx skip actions | Job reports “completed” despite many unevaluated test cases |

For instance, scanning 100 URLs where 70 return the same gateway `403 Access Denied` page **does not equal** 100 evaluated endpoints. Distinguish requests **sent**, **reaching the app**, and **validly evaluated**.

### 1.2. Five diagnostic questions

1. Is the scanner hitting the right **host, scheme, path, method, session, role, and build**?
2. Is the application healthy, and what do **normal responses** look like?
3. Did the response come from the application or an **upstream layer**?
4. Is there confirming evidence of **WAF block, quota, infra outage, session loss**, or business error?
5. Which findings remain valid, and which need an **authorized rerun** or **coverage gap** entry?

The goal is **not** mutating requests until filters pass. Any scope, policy, or test-environment adjustments require owner review.

## 2. Distinguishing WAF, Rate Limits, and Infrastructure Errors

### 2.1. WAF and bot protection

A **WAF** evaluates requests via policies, signatures, behavior, or context at an intermediate layer. Depending on product, it may allow, log, block, challenge, or return a substitute page. Indicators include:

- `403`, sometimes `406`, `429`, `503`, or custom codes depending on deployment.
- HTML/JSON messages like “Request blocked”, “Access denied”, challenge pages, or event references.
- Edge/gateway request ID headers, though **not universal** or consistent across vendors.
- Identical block pages across unrelated routes that normally return distinct payloads.
- WAF event logs showing `action`, policy/rule ID, hostname, timestamp, and correlation ID.

**No HTTP status code alone proves a WAF block.** `403` is also standard for authorization denial; `503` can mean maintenance; `429` can stem from API quotas. Logos or headers may be rewritten by proxies, requiring log and context correlation.

### 2.2. Rate limits, quotas, and load shedding

**Rate limiting** caps operations per time window or resource tier. Limits may key on **user, session, tenant, API key, IP, route, operation group**, or whole service. Login, search, and export endpoints often carry stricter limits than standard reads.

`429 Too Many Requests` is common, yet **not every limiter returns 429**. Systems may return `503`, custom JSON errors, artificial delays, or dropped connections per policy.

### 2.3. Infrastructure, network, and upstreams

| Symptom | Likely cause group | Check |
| --- | --- | --- |
| DNS fails to resolve | Hostname, DNS, VPN, runner config | Authorized host and resolver |
| TLS/certificate error | CA chain, hostname, SNI, proxy, mTLS | Certificates and truststores; never disable TLS checks |
| `502 Bad Gateway` | Gateway received invalid upstream response | Health, rollout, proxy/upstream logs |
| `503 Service Unavailable` | Maintenance, overload, rate limit, or WAF per system | Health, owner logs, `Retry-After` if present |
| `504 Gateway Timeout` | Gateway timed out waiting on upstream | Traces, latency, dependencies, timeouts |
| `408 Request Timeout` | Server timed out receiving client request | Server/proxy logs; distinguish client timeout |
| Connection reset / client timeout | Network, capacity, slow backend, or policy | Time distribution and layer-specific logs |
| HTTP 200 returning HTML login | Expired session, redirect, or fallback | Response shape, final URL, cookies/sessions |
| `403` with business JSON | Authz, CSRF, or application code | Role, token, app traces, and WAF events |

Some reverse proxies log non-standard codes like `499` on client disconnects; **do not assume scanners receive `499` as a standard HTTP status**.

## 3. Reading Status, Headers, and Body Together

### 3.1. First-pass signal table

| Signal | Hypothesis | Additional evidence needed |
| --- | --- | --- |
| `200` with contract-valid JSON | Handler likely processed request | Schema, fixtures, and matching traces |
| `200` with identical error HTML across URLs | SPA fallback, login, cache, or block page | Content-Type, redirects, request IDs |
| `302`/`303` to `/login` | Expired session or wrong auth setup | Logged-in check, cookies/sessions |
| `401` | Unauthenticated / invalid credentials | Test account setup and auth config |
| `403` | WAF, authz, CSRF, or other policy | WAF events, app traces, roles/tokens |
| `404` | Missing route, path rewrite, or version mismatch | Backend route mapping/deploy |
| `429` | Quota or rate limiter | Quota scope, headers, and owner logs |
| `500` | Application or intermediary error | Error ID and server-side logs |
| `502`/`504` | Gateway–upstream failure | Health and distributed tracing |
| `503` | Service unavailable, load shedding, or defense | Health, WAF action, maintenance, retries |

HTTP status is a **signal**, not a security verdict. `200 OK` can wrap a generic error JSON; `403` on an admin endpoint for an unprivileged user can be **intended behavior**.

### 3.2. Interpreting `Retry-After` accurately

`Retry-After` can be **seconds** or an **HTTP-date**. Examples:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 120

{"error":"rate_limited","message":"Request quota reached"}
~~~

Here `120` illustrates a minimum 120-second wait. It **does not** authorize resuming bulk scans immediately afterward; rate caps and authorized scope still govern.

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 09 Dec 2026 03:00:00 GMT
Content-Type: text/html

<html><body>Service temporarily unavailable</body></html>
~~~

A `503` with `Retry-After` **does not prove rate limiting**, as it may indicate scheduled maintenance. Dates are illustrative only, not real schedules.

### 3.3. Quota headers and correlation IDs

Some gateways emit `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`, or `X-RateLimit-*`. Others attach `X-Request-ID`, `traceparent`, or event/block references. **No uniform header set exists across vendors**, and headers can be stripped or altered.

Store timestamps, sanitized request IDs, method/path patterns, roles, response types, response shapes, latency, and owner-confirmed source components. Never rely on a `Server` header or HTML logo as sole proof of which layer responded.

## 4. Valid Baseline: Confirming the Scanner Reaches Business Logic

A **baseline** is a **known-valid control request or flow** with valid session, role, and synthetic data. Without a baseline, error responses may simply reflect scanner misconfiguration.

### 4.1. Low-risk control patterns

| Pattern | Condition | Expected |
| --- | --- | --- |
| **CTRL-PUBLIC** | In-scope public page | Public content matching contract |
| **CTRL-AUTH** | Fixture-reading API with test account | Schema-valid JSON, matching role and data |
| **CTRL-ROLE** | Read within granted privileges | Outcome/denial per defined policy |
| **CTRL-VALIDATION** | Benign schema-invalid input on permitted endpoint | Known application validation error |
| **CTRL-HEALTH** | Authorized health endpoint | Health signal, **does not replace business baseline** |

Never use password changes, deletions, payments, large exports, or real notifications as automated baselines. A `/health` returning 200 does not guarantee business databases, sessions, or other routes work.

### 4.2. API example with synthetic fixture

~~~http
GET /api/orders?limit=1 HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: SESSION=<REDACTED_TEST_COOKIE>
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: example-run-004

{"items":[{"id":"fixture-order-1","status":"DRAFT"}],"total":1}
~~~

This is a **theoretical template**. In real runs, check **exact test data and schema**, not just 200. Returning `<html>Sign in</html>` with status 200 signals an **auth/session setup failure**.

### 4.3. Hold conditions steady when comparing

Compare against matching **build/commit, host, region, method, endpoint, valid role/session, fixtures, system load, and time window**. For requests needing CSRF tokens, nonces, flow IDs, ETags, or dynamic versions, fetch them through the **official flow** per contract.

Rejections caused by reused nonces or stale `If-Match` headers may have nothing to do with a WAF. Never forge dummy tokens to force scanners past auth checks.

## 5. Confirming WAF Interference via Multiple Sources

### 5.1. Signals stronger than a single status code

1. Response displays a **block/challenge page** or JSON violating the app's schema.
2. Presence of an **edge event ID** or correlation ID.
3. Identical **response signature across diverse routes** instead of route-specific content.
4. WAF/CDN logs record `block`, `challenge`, or similar action at the exact timestamp.
5. Reliable tracing shows the app never received the request (after ruling out log sampling/drops).
6. Owner confirms a relevant policy or config change.

**No single signal is absolute proof.** Missing app logs can reflect observability failure; an “Access denied” page can reflect app authorization.

### 5.2. Simulated block response

~~~http
HTTP/1.1 403 Forbidden
Content-Type: text/html
X-Request-ID: test-edge-abc42

<html><body>
  <h1>Request not processed</h1>
  <p>Contact support with reference test-edge-abc42.</p>
</body></html>
~~~

This **suggests** an intermediary block yet does not prove it alone. The owner can look up `test-edge-abc42` in access-controlled logs to confirm the exact component and action.

### 5.3. Owner correlation table

| Question | Evidence source | What to record |
| --- | --- | --- |
| Did request reach CDN/WAF? | Edge access/event logs | Timestamp, ID, action |
| Did WAF block/challenge? | WAF policy events | Action and matching rule/policy ID |
| Did request reach gateway/app? | Gateway traces, app access logs | Confirm responding layer |
| Was there a deploy or policy change? | Deployment/change timeline | Overlap with scan window? |
| Did account retain permissions? | Redacted auth logs | Avoid confusing authz with WAF |
| Was system overloaded? | Error rates, queues, resource metrics | Check outage/throttling |

Testers do not need access to raw internal WAF rules or secrets; owners can provide **redacted confirmations** keyed by request ID.

### 5.4. When a WAF blocks authorized tests

The safe response is to **pause affected flows, contact the owner**, and agree on an approved test path—such as isolated staging with synthetic data, bounded test windows, or splitting evaluation into edge-protection verification vs. backend-logic testing in an owner-prepared environment.

**Never** evade WAF signatures, rotate source IPs, or disable production policies. Without an approved path, mark `BLOCKED_BY_WAF / NOT_EVALUATED` and publish the testing gap.

## 6. Rate Limits and Effective Total Traffic

### 6.1. RPS depends on more than one thread setting

~~~text
Effective request pressure may include:
  ZAP spider/crawler requests
  + authorized active scan requests
  + browser AJAX and polling
  + login/session refreshes
  + configured retries
  + other parallel jobs
~~~

This conceptual model highlights overlapping, time-varying traffic sources; measure **actual traffic at the gateway**. Even “2 threads” can generate high volume when dynamic browser fetches, sibling runners, and retries stack up.

### 6.2. Signs rate limits are affecting the scanner

| Observation | What to verify |
| --- | --- |
| Rising 429s over time | Is quota scoped per account, IP, route, or whole service? |
| `Retry-After` or quota headers present | Issuing layer and owner-documented semantics |
| Valid baseline passes early, fails later | Rate limit, session expiry, or shifting policy? |
| Results change under parallel runs | Are jobs sharing one quota? |
| 503/timeouts alongside rising latency | Overload, load shedding, slow upstreams |
| Repeated logins leading to lockouts | Broken auth flow or auth-specific rate limits |

Never ramp load intentionally just to probe rate-limit thresholds during vulnerability scans. Load/DoS testing requires dedicated goals and separate approval.

### 6.3. Runbook on 429 or quota warnings

1. **Pause/stop** flows per approved policy; never burst-retry.
2. Record timestamp, path pattern, role, request count, request IDs, and redacted headers.
3. Inspect `Retry-After`, owner quotas, and gateway logs; an absent header does not authorize immediate retries.
4. Identify limit scope: user, tenant, IP, API key, or endpoint.
5. Adjust pacing/total concurrency **per owner-approved plan**, or reschedule.
6. Before resuming, re-verify baseline, session, and synthetic data.
7. Tag unevaluated cases `RATE_LIMITED_NOT_EVALUATED`, never negative.

Throttling down means **respecting limits**, not evading controls. Never distribute scans across multiple IPs or accounts to multiply quotas.

### 6.4. Retries and dynamic parameters

Requests may carry single-use nonces, CSRF tokens, `If-Match` versions, or idempotency keys. Replaying an identical old request can fail state checks or repeat side effects:

- **Read** requests may use bounded retries per API contract when authorized.
- **Write** requests require verified idempotency and rollback; never auto-replay purchases, deletions, or notifications.
- Tokens/nonces must come from official flows; never fabricate random tokens.
- Honor `Retry-After` and ROE; never build infinite retry loops.

If a tool cannot maintain a multi-step flow, mark `DYNAMIC_STATE_NOT_SUPPORTED` or use an owner-approved integration test instead of forcing the scanner forward.

## 7. Infrastructure Errors Can Mask or Mimic Findings

### 7.1. 5xx errors do not automatically prove vulnerabilities

| Situation | Initial assessment | Action |
| --- | --- | --- |
| 500 exposing confirmed secrets/stack traces | Potential real finding | Triage content/impact, redact secrets |
| Widespread 502/504 across endpoints | Suspected proxy/upstream outage | Stop, check health and traces |
| 503 during announced maintenance | Environment unavailable | Do not draw security conclusions from run |
| 500 tied to a specific stateful flow | App bug or invalid test case | Compare baseline/fixtures and logs under approved tests |
| Client timeouts on large payloads | Timeout config, network, or slow backend | Measure latency, capacity, and time limits |

Availability can be a security property, yet load/DoS testing follows its own process; never “retry harder” against a 503.

### 7.2. Proxies, redirects, SPAs, and caches

Common traps: proxy returns generic HTML on API 404s; SPA fallback serves `index.html` with `200`; expired sessions bounce APIs to login; gateway rewrites base paths wrong; CDN serves stale cached errors; bot challenges trigger intermittently; services return `200` with an `error` JSON body. Inspect **content type, schema, final URL, traces, and build/version**, not status codes alone.

### 7.3. Never disable TLS checks to make scans run

If ZAP encounters TLS errors, check hostnames, SAN/CA chains, SNI, DNS, VPNs, proxy chains, mTLS, and runner clocks. Fix via authorized environments/truststores/client certs. **Never disable hostname or certificate verification** as a generic workaround, and never print private keys in CI logs.

## 8. Step-by-Step DAST Diagnostic Workflow

~~~mermaid
flowchart TD
    A["DAST shows few findings or odd responses"] --> B["Verify scope, build, auth/session, and baseline"]
    B --> C{"Business baseline valid?"}
    C -->|No| D["Fix setup or halt; no security conclusion yet"]
    C -->|Yes| E["Collect status/shape/timing + correlation IDs"]
    E --> F{"Response matches app contract?"}
    F -->|Yes| G["Evaluate findings on valid app responses"]
    F -->|No| H["Correlate WAF/CDN/gateway/app logs"]
    H --> I{"Distortion source verified?"}
    I -->|WAF| J["BLOCKED_BY_WAF; coordinate with owner"]
    I -->|Rate limit| K["RATE_LIMITED; stop/pace down per ROE"]
    I -->|Infrastructure| L["INFRA_FAILED; stabilize environment"]
    I -->|Auth/session| M["AUTH_SETUP_FAILED; refresh valid flow"]
    I -->|Unknown| N["NEEDS_INVESTIGATION"]
    J --> O["List unevaluated test cases"]
    K --> O
    L --> O
    M --> O
    N --> O
    G --> P["Triage TP/FP on evaluated cases"]
    O --> Q["Authorized rerun or record coverage gap"]
~~~

### Step 1 — Verify operational conditions

Confirm:

- **ROE (Rules of Engagement):** hostnames/paths/origins, schedule, roles, max traffic, permitted probe types, exclusions, and incident contacts.
- **Code/deployment source:** exact build, commit, environment, and gateway config.
- **Authentication:** fixture accounts, cookies/sessions, CSRF tokens, nonces, and roles.
- **Traffic sources:** whether sibling scanners, browsers, or runners share the quota.
- **Test data:** read-only actions or rollback-capable fixtures.
- **Health:** app readiness before and during the scan, and no concurrent deploys/maintenance.

If unsure whether a rollout or outage is underway, coordinate with the owner instead of sending bursts of requests to “see if it still fails.”

### Step 2 — Verify baseline before deep probing

Sample observation record:

~~~text
baseline_id: CTRL-AUTH-01
source_build: staging-commit-abc1234
role: reader-test
request: GET /api/orders?limit=1
expected: HTTP 200 + application/json + fixture item
observed: HTTP 200 + application/json + fixture item
timestamp: <from authorized run>
request_id: <redacted reference>
verdict: BASELINE_VALID
~~~

This is a **hypothetical record**, not actual measurements. If the baseline fails, **halt vulnerability evaluation** on routes sharing that session or environment. Fix setup and health first.

### Step 3 — Use existing collected data before generating extra load

From the **existing scan**, gather:

- Total requests/test cases, path patterns, methods, statuses, content types, and body shapes.
- Timestamps, latencies, timeouts, and network errors.
- Routes hitting block pages, challenges, 429s, or generic errors.
- Redirect chains, logged-in states, and token/session lifetimes.
- Correlation IDs for owner lookups in WAF/gateway/app logs.
- Scan mode, threads/concurrency, request budgets, timeouts, and failure phase.

Do not replay massive request volumes just to collect more error examples. If evidence is missing, run **one approved benign control** while watching system health.

### Step 4 — Pinpoint where requests stopped

Check in sequence:

1. Any **DNS/TLS/network** error before HTTP?
2. Did requests hit **WAF/CDN/gateway**? What action was logged?
3. Did the gateway forward to **upstream/app**?
4. Inside the app, how did **auth, authorization, and CSRF** middleware respond?
5. Were there **database/service dependency** errors, timeouts, or capacity limits?
6. Did the scanner send valid **sessions, roles, versions, CSRF/nonces**, and inputs?

One person does not need raw log access across all layers; owners can confirm redacted facts keyed by correlation ID.

### Step 5 — Assign an explicit status to each test case

| Status | Definition | Usable for app finding conclusions? |
| --- | --- | --- |
| **EVALUATED_APP_RESPONSE** | Valid request and response from intended app handler | Yes, within scope of that case and rule |
| **BLOCKED_BY_WAF** | WAF/bot layer intercepted before handler | No; record coverage gap |
| **RATE_LIMITED** | Quota prevented test case completion | No; stop per policy |
| **INFRA_FAILED** | DNS/TLS/proxy/upstream/health unavailable | No; fix environment |
| **AUTH_OR_SESSION_FAILED** | Invalid session, role, CSRF/nonce, or login flow | No; fix setup or use separate authz case |
| **NOT_EXECUTED** | Unauthorized or out of scope | No; never infer safety |
| **UNDETERMINED** | Insufficient evidence to identify layer/failure | Never count toward negative results |

A `403` can still be **EVALUATED_APP_RESPONSE** when the test case **explicitly verifies unauthorized access denial** and app middleware is confirmed. Yet a WAF `403` during an SQL injection test **never** proves the handler is secure.

### Step 6 — Fix root causes rather than bypassing defenses

- **WAF:** verify policy/events, align test environment and authorized test window.
- **Rate limit:** stop exceeding quotas, review aggregate RPS, schedule an owner-approved lower rate.
- **Infrastructure:** stabilize DNS/TLS/upstreams/health before resuming.
- **Auth/session:** repair login flows, token refresh, and test role permissions.
- **Genuine app findings:** triage source/sink, runtime behavior, and add regression tests.
- **Unknown:** keep as `needs-investigation`; never guess TP/FP/“safe.”

### Step 7 — Rerun affected scope only when authorized

1. Target only **affected routes/test cases**, not blindly the entire site.
2. Hold build/commit, roles, fixtures, and policies constant for valid comparison.
3. Enforce stop conditions; monitor error rates, latency, and quotas.
4. Confirm responses come from the **actual app**, not generic block pages.
5. Avoid mixing findings from **two different builds or WAF configs** into one assessment.

### Step 8 — Restore state and archive reports

Clean up test fixtures, jobs, sessions, and accounts per ROE; protect logs and reports with redaction and retention rules. Document all unevaluated test cases, causes, owners, rerun plans, and unassessed risks.

## 9. Configuring ZAP for Trustworthy Outcomes

ZAP offers proxies, traditional spidering, browser/AJAX crawling, passive scanning, active scanning, contexts, and the Automation Framework. **Exact option names, configs, and behavior vary by ZAP/add-on version.** This lesson covers principles and pseudocode rather than assuming one universal CLI flag works everywhere.

### 9.1. Scoping and execution order

1. Configure **Context** with exact authorized hostnames, paths, and origins.
2. Exclude side-effecting features, partner resources, and unauthorized paths.
3. Set up auth/session handling, logged-in/logged-out indicators, and dynamic CSRF/nonce handling.
4. Run browser workflows or light discovery **per ROE** to confirm observed routes.
5. Run **passive scanning** on collected messages without mistaking crawlers for zero-traffic tools.
6. Run **active scanning** only with explicit approval; cap threads, rate, depth, duration, and scope using options supported by your version.
7. Collect redacted diagnostics; track 403/429/5xx, health, and stop conditions.
8. Export reports **including coverage, log references, and execution status**, not just alert lists.

**Passive scanning** inspects recorded messages; **crawlers** still send requests; **active scanning** actively probes behavior. Both crawlers and active scans can trigger mutations on stateful endpoints.

### 9.2. Settings to align with system owners

| Group | What to confirm | Why |
| --- | --- | --- |
| Target/context | Scheme/host/path and origins | Prevents hitting production/partners |
| Authentication | Session/cookies, tokens, logout detection | Avoids scanning login pages instead of app |
| Rate/concurrency | Total request budget, parallel jobs | Prevents 429s, overload, or WAF blocks |
| Timeouts | Normal client and upstream latency | Avoids false errors or stalled jobs |
| Spider/crawl | Depth, pagination, exclusions | Cuts redundant requests and side effects |
| Active scan | Probe permissions, test types, impact level | Protects data and services |
| Retries | Eligible read/idempotent requests only | Prevents duplicating write operations |
| Reports | Redaction, access control, retention | Prevents leaking credentials/PII |
| Stop conditions | Quotas, WAF blocks, health, or owner abort | Halts promptly when testing becomes invalid |

**Lowering request count does not make a dangerous operation harmless.** One request deleting data or sending real email causes damage even on the first call.

### 9.3. CI guardrail pseudocode

~~~text
approved_scope = load_rules_of_engagement()
baseline = check_authorized_read_only_controls()

if not baseline.valid:
    stop("BASELINE_INVALID")

run = start_zap_jobs_with_approved_scope_and_limits()

for item in observe_redacted_metadata(run):
    finding_source = classify_with_baseline_and_owner_evidence(item)

    if finding_source == "RATE_LIMITED":
        pause_or_stop_per_approved_policy()
        record_gap(item, "RATE_LIMITED")

    if finding_source == "BLOCKED_BY_WAF":
        stop_affected_test_and_notify_owner()
        record_gap(item, "BLOCKED_BY_WAF")

    if finding_source == "INFRA_FAILED":
        stop_if_health_degraded()
        record_gap(item, "INFRA_FAILED")

    if finding_source == "AUTH_OR_SESSION_FAILED":
        stop_flow_and_reinitialize_using_approved_auth_method()
        record_gap(item, "AUTH_OR_SESSION_FAILED")

publish_findings_with_valid_coverage_and_execution_status()
~~~

This is **pseudocode**, not runnable ZAP Automation Framework syntax. Verify pause/stop mechanisms work in your ZAP version, and never classify purely from a single HTTP status code.

### 9.4. Increasing timeouts does not fix root causes

Raising timeouts helps when APIs have known high latency, yet it:

- Cannot resolve WAF blocks or expired sessions.
- Cannot remove rate limits; it merely keeps the scanner waiting longer.
- Can stretch jobs while upstreams are down.
- Easily masks excessive request volume or broken retries.

Measure baseline latency and check proxy/app timeout budgets before raising timeouts. Always enforce **total duration and resource caps**.

## 10. False Positives, False Negatives, and Unevaluated States

### 10.1. A WAF can mask a real vulnerability

Suppose SAST traces request input into dynamic SQL construction. ZAP probes the endpoint, yet every probe is blocked upstream by the WAF returning `403`.

Proper conclusions:

- **The SAST finding still requires triage** via code review, source/sink inspection, and parameterization checks.
- DAST **never observed** the SQL handler's behavior.
- A WAF `403` **does not prove** the code is vulnerability-free.
- Record `BLOCKED_BY_WAF`; never classify as an application true negative.
- Verify via unit/integration tests with fixtures or an owner-prepared staging setup—never evade production WAFs.

### 10.2. Error pages can trigger false positives

The scanner spots a suspicious string in returned HTML and attaches a finding to `/api/orders`. Yet the WAF returned the **same block template** across multiple endpoints and logs confirm the app never received requests. Then:

- The finding is likely an **FP for `/api/orders` logic**.
- The block page **itself may carry defects** if it truly leaks secrets, stack traces, or improper data; still review it.
- The application test case received no valid response, so mark **NOT_EVALUATED**.

Never use this reasoning to silence error-handling rules globally or dismiss findings backed by genuine app evidence.

### 10.3. Diagnostic matrix

| Observation | Possible classification | Evidence |
| --- | --- | --- |
| 403 before handler, WAF block log | WAF block; test case unevaluated | Event ID, app traces |
| 403 due to insufficient role | Authorization denial; possibly valid authz pass | Role, auth config, baseline |
| 429 from API quota | Rate-limited | Gateway logs / quota contract |
| 503 during deploy/upstream issue | Infra failure | Health / change logs |
| 200 login HTML instead of JSON | Auth/session setup failure | Redirects, logged-in signal |
| 500 with verified security exception | Finding or bug needing triage | Redacted errors/traces |
| Zero findings when most requests hit WAF | Incomplete coverage | Planned vs. valid app responses |
| Alert raised on block page instead of handler | Likely FP for endpoint | Responding layer and content semantics |

### 10.4. Scan status is not a false-positive label

A **false positive** is a scanner alert contradicting ground truth and detection criteria. **WAF_BLOCKED**, **RATE_LIMITED**, **INFRA_FAILED**, and **SCAN_FAILED** are **execution/coverage statuses**, not FPs.

~~~text
wrong:
  blocked_test -> true_negative
  rate_limited_test -> false_positive
  scanner_finished -> no_vulnerabilities

correct:
  blocked_test -> NOT_EVALUATED / COVERAGE_GAP
  rate_limited_test -> NOT_EVALUATED / COVERAGE_GAP
  scanner_finished -> report findings AND scan quality separately
~~~

`NOT_EVALUATED` simply means insufficient evidence to judge. It implies neither security nor insecurity for the endpoint. **Risk acceptance** is also not an FP: it is an authorized decision accepting a known risk.

## 11. Measuring Coverage and Confidence Accurately

### 11.1. Use consistent test-case denominators

Suppose an authorized campaign plans **100 test cases** across specific routes/roles. **Illustrative** breakdown:

| Status | Test cases | Meaning |
| --- | ---: | --- |
| App evaluated with valid baseline and preconditions | 62 | Valid data for finding triage |
| WAF intercepted before handler | 18 | App unevaluated |
| Rate-limited | 10 | Needs approved schedule/pacing |
| Infrastructure error or timeout | 6 | Incomplete test |
| Invalid auth/session | 4 | Needs setup fix |
| **Total** | **100** | Consistent unit: **test cases** |

\[
\text{Valid evaluation coverage} = \frac{62}{100}\times100\% = 62\%.
\]

These figures are **not industry benchmarks**. `62%` reflects only valid test cases out of **100 planned**, not 62% of the **entire attack surface**. With zero findings across those 62, report **“0 findings across 62 evaluated test cases; 38 test cases lacked valid evaluation conditions.”**

### 11.2. Metrics to track separately

| Metric | Measurement | Limitation |
| --- | --- | --- |
| **Baseline pass rate** | Valid baselines / planned baselines | Measures environment and auth readiness |
| **Valid evaluation coverage** | Evaluated test cases / planned test cases | Does not capture uninventoried surface |
| **WAF-blocked rate** | Confirmed-blocked cases / attempted cases | Requires log/owner evidence |
| **Rate-limited rate** | Quota-failed cases / attempted cases | Does not necessarily equal HTTP 429 count |
| **Infrastructure failure rate** | Infra-failed cases / attempted cases | Needs time-window context |
| **Auth/session failure rate** | Precondition-failed cases / attempted cases | Usually setup bugs |
| **HTTP error rate** | Error responses / total HTTP responses | Denominator is **requests**, not test cases |
| **Time-to-triage** | Time to collect verdict evidence | Says nothing about overall app safety |

One test case may span multiple requests. If 1 of 8 requests hits `429` and aborts the flow, count **one incomplete test case** and **one 429 response** in separate metrics—never count 8 vulnerabilities.

### 11.3. Interpreting finding counts over time

If the scanner reaches valid APIs early in a run and hits rising 429s later, new findings can drop sharply simply because **requests stopped reaching the app**, not because the code suddenly became secure.

Compare time windows side by side: 403/429/5xx rates, latency, logged-in status, total request volume, WAF policy/deploy timelines, and baseline checks. Never increase load to “probe limits” during routine DAST runs.

## 12. CI/CD Quality Gates Must Check Environment Health

ZAP exiting cleanly as a process does not prove the planned scope was tested. Separate:

1. **Environment readiness:** right build, health, and valid baseline.
2. **Scan execution:** approved scope, auth, time budget, and method.
3. **Valid coverage:** evaluated cases, gaps, and mandatory routes.
4. **Security findings:** TP/FP, severity, remediation state, and release policy.

~~~mermaid
flowchart TD
    A["CI deploys right build to staging"] --> B["Health + authorized baseline"]
    B --> C{"Baseline passes?"}
    C -->|No| D["TEST_ENV_FAILED; never claim no findings"]
    C -->|Yes| E["ZAP DAST within scope and rate budget"]
    E --> F["Collect status, WAF/rate/infra signals, and coverage"]
    F --> G{"Significant gaps?"}
    G -->|Yes| H["DAST_INCOMPLETE; stop/triage and schedule"]
    G -->|No| I["Triage findings on valid app responses"]
    I --> J["Apply finding policy + store evidence"]
    D --> K["Owner fixes environment"]
    H --> K
~~~

### 12.1. Illustrative policy, not ZAP syntax

~~~yaml
# Conceptual quality gate template. Do not feed directly into ZAP.
dast_quality_gate:
  target_environment: "authorized-staging"
  require_valid_baseline: true
  allowed_operations: "reviewed test cases only"
  fail_on_out_of_scope_request: true
  stop_on_confirmed_waf_block: true
  stop_on_rate_limit_per_roe: true
  minimum_valid_case_coverage_percent: 90
  require_owner_review_for_coverage_gaps: true
  separate_findings_from_execution_errors: true
  store_redacted_request_metadata: true
~~~

The `90%` threshold is **strictly illustrative**. One unevaluated payment or authorization test case outweighs hundreds of read cases. Real gates must weigh **critical paths** and exception approvals.

### 12.2. Recommended pipeline statuses

| Status | Meaning | Next step |
| --- | --- | --- |
| **DAST_COMPLETED** | Required cases sufficiently evaluated | Triage findings |
| **DAST_COMPLETED_WITH_GAPS** | Gaps logged and policy allows progression | Owner, rerun deadline, approval |
| **DAST_BLOCKED_BY_WAF** | WAF blocked critical cases | Coordinate with owner; never infer safety |
| **DAST_RATE_LIMITED** | Quotas blocked completion | Pause, schedule authorized rerun |
| **DAST_INFRA_FAILED** | Network/proxy/upstreams unready | Restore environment and baseline |
| **DAST_AUTH_FAILED** | Session/login/token invalid | Fix setup |
| **DAST_NOT_EXECUTED** | Unauthorized or out of scope | Log reason; never treat findings = 0 |

**Scan quality** and **risk/findings** must remain two separate status axes. `DAST_COMPLETED` can still carry critical findings; `DAST_BLOCKED_BY_WAF` can still uncover valid findings on unblocked routes while remaining incomplete overall.

### 12.3. Causes of “false green” pipelines

- Scripts checking only exit code 0 and finding count.
- WAF 403s counted as verified authorization enforcement.
- Scans bouncing to login yet aggregating 0 findings.
- 429s and auto-retries shrinking coverage while spiking load.
- Crawlers looping on login/challenge pages.
- Reports mixing results across differing builds and WAF policies.
- Jobs ignoring threshold breaches and reporting PASSED without disclosing gaps.

For meaningful security interpretation, **execution/coverage quality gates are prerequisites**, not decorative metadata.

## 13. How SAST and DAST Support Each Other When WAFs Block Tests

SAST inspects source code/configs and is generally **unaffected by runtime WAF responses**, though it cannot prove a live deployment behaves correctly or that a WAF covers every route.

| Question | SAST: Semgrep/CodeQL/review | DAST: ZAP/browser/integration |
| --- | --- | --- |
| Does input reach SQL/command/template sinks? | Traces source–sink if model covers scope | Observes behavior when request reaches handler |
| Hardcoded secrets, weak crypto? | Detectable in scanned code | May not surface over HTTP |
| Runtime cookies/sessions/HTTP headers? | Reviews config only | Observes live runtime values |
| Did a WAF block a request? | Cannot prove from app source alone | Responses + edge/WAF events |
| Is rate limiting enforced? | Inspects code/config if in repo | Quotas/responses and logs in scope |
| WAF blocked probes, yet code is flawed? | Can still flag real defect to fix | Runtime blocked; needs authorized test setup |
| Did the scan cover enough? | Checks parse/extract/query scope | Checks live routes/flows/responses |

WAFs reduce exposure partially, yet **never replace fixing verified code flaws**. Conversely, fixing code does not eliminate the need to verify auth/session, rate limits, and edge policies at runtime.

### 13.1. Response ownership

- **AppSec:** triages findings, documents TP/FP/FN and DAST limits; tunes SAST rules with evidence.
- **WAF/gateway owner:** confirms request events, policy changes, and approved test setups.
- **Backend owner:** verifies routes, auth, side effects, health, and integration tests.
- **CI owner:** maintains quality gates, redaction, retry/stop rules, and artifact storage.

Avoid oversimplifications like “WAF blocked it so delete the finding” or “DAST failed so turn off the WAF.”

## 14. Traceable Investigation Records and Reporting

### 14.1. Redacted case template

~~~yaml
# Hypothetical study record. Not ZAP config.
diagnostic_case:
  id: "DAST-CONFIG-008"
  app: "orders-api"
  environment: "authorized-staging"
  source_commit: "abc1234"
  scanner: "ZAP"
  scanner_version: "<actual version>"
  user_role: "read-only-test"
  route_pattern: "GET /api/orders"
  observed_response:
    status: 429
    content_type: "application/json"
    request_id_ref: "REDACTED-REQUEST-ID"
    retry_after: "provided by server; raw value omitted"
  baseline:
    status: "VALID_AT_START"
    expected_contract: "HTTP 200 + fixture JSON"
  evidence:
    - "REDACTED-GATEWAY-LOG-REF"
    - "REDACTED-SCAN-RUN-REF"
  suspected_layer: "gateway rate limiter"
  verified_by: "API owner + gateway owner"
  verdict: "RATE_LIMITED_NOT_EVALUATED"
  next_step: "owner-approved low-rate rerun on staging"
  owner: "AppSec + API operations"
~~~

All values are **hypothetical**. In real cases, populate `verified_by` only after owner confirmation; until confirmed, mark **SUSPECTED/UNDETERMINED**. Never put cookies, tokens, payloads, or PII in public YAML/reports.

### 14.2. Illustrative scan summary

~~~text
DAST run: run-2026-12-example
Target: authorized staging, commit abc1234
Planned test cases: 100
Evaluated app cases: 62
Blocked by WAF: 18 (confirmed by owner)
Rate-limited: 10 (gateway quota confirmed)
Infrastructure failures: 6
Auth/session invalid: 4
Security findings: <report separately on evaluated cases>
Scan quality verdict: DAST_INCOMPLETE
Owner action: stabilize and authorize rerun of affected cases
Unresolved risk: untested endpoints remain unknown
~~~

Never treat raw 403 counts seen by the scanner as WAF blocks before distinguishing authorization denials. Never report “0 vulnerabilities” while 38 test cases remain unevaluated.

## 15. Practice Exercises

### Scenario A — Is 403 a WAF?

ZAP receives `403` on `GET /api/admin/reports` with a standard-role account. App logs show authorization middleware rejecting per policy; WAF logs show no block event.

**Task:** classify the response and test outcome.

**Hint:** this is an **authorization rejection**. If the case tests denying standard users access to admin reports, it evaluates denial behavior. If the case aims to scan report logic as an admin, the current session/role **is invalid for that goal**—record a gap rather than a WAF block.

### Scenario B — 429 across four runners

Each job uses two threads, yet four runners share one test API key; after minutes, `429` and `Retry-After` appear.

**Task:** explain why lowering threads on one runner is insufficient.

**Hint:** quotas may aggregate **total traffic** per API key, including browser requests and retries. Coordinate with the owner to pause/lower aggregate concurrency or schedule within approved budgets; never rotate keys/IPs to bypass quotas.

### Scenario C — 502 on every endpoint

Staging just deployed. Both public and API baselines return 502; gateway logs report unhealthy upstreams.

**Task:** should active scanning continue and report findings=0?

**Hint:** no. Report **DAST_INFRA_FAILED**, halt the scan, fix the upstream, and re-verify baseline. 502s never justify concluding app code is safe.

### Scenario D — WAF page mistaken for endpoint response

The scanner sees a reflected string in HTML returned at `/api/search`. The same template appears on 20 other APIs, WAF logs show `block`, and the app received zero requests.

**Task:** can we conclude the search endpoint is vulnerable?

**Hint:** not yet. The analyzed response is a **block page**, not the search handler. Check whether the block page itself has issues; mark the search endpoint **NOT_EVALUATED_WAF**, and do not suppress independently evidenced SAST findings.

### Scenario E — 200 returning the login page

After 15 minutes of scanning, all API paths return HTTP 200 with HTML “Please sign in” instead of JSON; the test cookie expired.

**Task:** which status applies and how is coverage calculated?

**Hint:** **AUTH_OR_SESSION_FAILED**. Do not count login HTML as evaluated API cases; fix logged-in detection/session handling, re-verify baseline, and rerun affected scope.

### Scenario F — SAST finding vs. WAF block

CodeQL flags an input flow reaching a risky SQL API. ZAP fails to reproduce because the WAF blocks every probe.

**Task:** may we suppress the SAST finding because “DAST passed”?

**Hint:** no. DAST **never evaluated** that code path. Use code review, unit/integration tests, or an owner-prepared test environment; if the code flaw is real, fix the root cause.

### Scenario G — Wrong coverage denominator

A report states “1,000 requests, 700 HTTP 200s, therefore 70% coverage.” Many requests hit the same endpoint, caching, or login redirects; planned scope has 80 test cases.

**Task:** is 70% valid?

**Hint:** no. Count **validly evaluated test cases** out of 80 across roles, paths, preconditions, and expected behaviors; report request-level errors separately. A 200 response does not equal a passed test case.

### Scenario H — Staging vs. production WAF policies

Authorized staging DAST tests backend logic, while production enforces a stricter WAF policy. A teammate claims “staging ran cleanly, proving production's WAF protects everything.”

**Task:** identify the flaw in reasoning.

**Hint:** staging under a different policy **does not test** production's WAF. Document config differences, separate app testing from edge-policy evaluation, and remember any production testing needs separate ROE—never active-scan out of scope.

## 16. Checklist Before Finalizing DAST Results

### Scope, environment, and baseline

- [ ] ROE covers targets/origins, window, methods, load, and accounts.
- [ ] Build/commit, WAF/gateway policies, and test environment recorded.
- [ ] Public and authenticated baselines pass with exact schemas, roles, and fixtures.
- [ ] Scanner does not mistake login HTML, SPA fallbacks, or caches for API responses.
- [ ] DNS/TLS, upstreams/health, and timeouts reviewed safely.

### Detecting WAF, quotas, and errors

- [ ] HTTP codes read alongside response shapes, redirects, timing, and correlation IDs.
- [ ] WAF blocks confirmed via logs/events/owners, not status 403 alone.
- [ ] Rate limits backed by quota/scope evidence; `Retry-After`/ROE honored.
- [ ] Aggregate traffic counted across parallel runners, browsers, logins, and retries.
- [ ] 502/503/504, timeouts, auth, and CSRF/nonce failures properly separated.
- [ ] Stop conditions defined; no infinite retries, policy evasion, or out-of-scope requests.

### Outcomes, coverage, and coordination

- [ ] Every test case tagged EVALUATED, WAF_BLOCKED, RATE_LIMITED, INFRA_FAILED, AUTH_FAILED, or NOT_EXECUTED accurately.
- [ ] Planned scope, valid observed scope, missing cases, and gap owners reported.
- [ ] TP/FP/FN findings separated from scanner errors and coverage gaps.
- [ ] Zero findings never reported as “app is safe” while many cases remain unevaluated.
- [ ] Reruns target affected scope under identical build/policy, only when approved.
- [ ] Semgrep/CodeQL SAST cross-checked whenever DAST cannot reach code paths.
- [ ] Reports and logs redacted, access-controlled, and retained per policy.
- [ ] Test fixtures, accounts, and side effects cleaned up/restored.

## Key Takeaway

**DAST is trustworthy only when the scanner observes genuine application behavior under valid test conditions.** WAF responses, rate limits, and infrastructure failures can induce false negatives, false positives, or inflated coverage metrics. Always start from **a baseline matching the intended build and role/session**, inspect **status + response shape + timing + correlation IDs + relevant logs**, and explicitly classify **evaluated**, **WAF-blocked**, **rate-limited**, **infrastructure-failed**, **session-failed**, and **not-executed** cases. With ZAP, manage scope, pacing, stop conditions, and ROE-compliant evidence; when gaps occur, coordinate with owners or supplement with SAST/integration tests rather than evading defenses. In CI/CD, **findings and scan quality/coverage must be reported separately** so security decisions rest on evidence rather than a green pipeline badge.
