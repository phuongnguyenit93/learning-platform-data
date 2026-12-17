# Reading and Verifying Automated Findings with Real-World Context

A **Burp Scanner** report flags that a URL parameter shows signs of input reflection and assigns a risk rating. Does the application automatically have XSS? Not necessarily. The value might be rendered as **escaped text**; the result could come from the login page because the scanner's session expired; or the app might truly pass input into an unsafe HTML sink. One automated alert, three scenarios demanding three different decisions.

Another case: Burp reports "SQL injection" based on response differences or latency. The reviewer must verify whether responses are consistent, whether the server is under rate limiting, whether queries bind values via prepared statements, and whether measurements reproduce on synthetic data. **Looking at severity or confidence and automatically declaring exploitability is never enough.**

The lesson **"Reading and verifying automated findings with real-world context"** belongs to the **DAST with Burp Suite** chapter of the **DEVSECOPS_SAST_DAST** module. This is a practical triage-mindset lesson: reading Burp findings, cross-checking HTTP evidence, verifying within authorized scope, and coordinating with **SAST Semgrep/CodeQL** plus **OWASP ZAP** to pinpoint root causes, eliminate false positives, and build trustworthy CI/CD quality gates.

**After this lesson, you will be able to:**

1. Distinguish a **scanner signal** from a **verified vulnerability** and real risk to an asset.
2. Read **issue type, severity, confidence, Advisory, Request/Response, Path to issue, and audit activity** across relevant Burp views.
3. Verify the **exact scan, deployment, origin, actor, input parameter, and business state** before reproducing.
4. Use Burp Proxy/HTTP history, Repeater, and response comparisons **safely**, without leaking session tokens.
5. Design **positive controls, negative controls, and failure controls** to separate real flaws, false positives, and coverage-starved scans.
6. Verify scenarios involving **XSS/HTML injection, suspected SQLi, cookies/sessions, CORS, CSRF, redirects, SSRF, TLS, information disclosure, and authorization/BOLA**.
7. Classify **Confirmed, Needs verification, False positive, Accepted risk, Fixed candidate, and Fixed verified** with evidence.
8. Tune scope, auth, crawling, audit insertion points, retries, and scan settings without dropping critical areas.
9. Normalize findings, prevent duplicate issues, protect raw evidence, and reflect scan health in CI/CD.
10. Walk through a multi-account/multi-tenant Spring Boot + React/REST API case study using **synthetic data**.

> **Safety conditions:** Inspect, replay, or alter requests only on authorized systems, accounts, data, and time windows. Examples use `app.example.test`, `orders-api`, and synthetic accounts. Running Burp Scanner or Repeater still **sends real requests**; for `POST`, `PATCH`, `DELETE`, payments, email, approvals, or webhooks, require isolated staging and a reset plan. Never use destructive tests, guess real user IDs, pull sensitive data, or expose raw Burp projects/HTTP logs in broadly readable locations.

## 1. The Nature of an Automated Finding in Burp Scanner

Burp Scanner analyzes the HTTP surface of a **running** application. Depending on the check type, it can observe passive traffic, crawl and send active audit requests at **insertion points**, and infer potential issues from responses, browser behavior, timing deltas, or related techniques.

```mermaid
flowchart LR
    A["Staging deployment + scope"] --> B["Crawler / supplied requests"]
    B --> C["HTTP requests + insertion points"]
    C --> D["Scanner checks / observations"]
    D --> E["Automated issue candidate"]
    E --> F["Human review: context + controls"]
    F --> G{"Evidence sufficient?"}
    G -->|Flaw exists| H["Confirmed → fix"]
    G -->|Safe| I["False positive / not applicable"]
    G -->|Unclear| J["Needs verification + test"]
    H --> K["Regression + rescan"]
    I --> L["Record rationale + recheck trigger"]
    J --> F
```

**Burp Scanner does not understand every business invariant.** It can show that altering `orderId` changes server responses, yet deciding **whether buyer B is permitted to read buyer A's order** depends on fixtures, roles, tenant rules, and business state supplied by your team.

### Four Types of Evidence to Distinguish

| Source | What It Proves | What It Does Not Prove |
|---|---|---|
| Issue type + Advisory | Scanner recognized a risk pattern and general guidance | That the flaw actually manifests in the current product |
| HTTP request/response | How the server reacted to a given message | Correct identity/state, impact, or root cause |
| Browser/runtime reproduction | UI/DOM/session behavior under test conditions | That all other roles/routes share the flaw or are safe |
| Source/config review | SAST and developers pinpoint where input is handled | That every exploit path is reachable on deployment |

Reliable conclusions typically combine **at least two sources** whenever facts are ambiguous, especially for high-impact issues.

## 2. Burp Suite Professional vs. Burp Suite DAST: Do Not Confuse the UI

**Burp Suite Professional** is the desktop toolkit for interactive testing and triage; **Burp Suite DAST** is the product for operating scans at scale with result-management workflows. **Burp Scanner** is the underlying analysis engine across eligible scan modes. Features, licensing, statuses, tab names, and exports vary by **edition/version**.

| Purpose | Desktop Professional (per version) | Burp Suite DAST (per deployment) |
|---|---|---|
| Viewing detected issues | Dashboard, Scanner Issues, audit result details | Scans → Issues, site/folder/global issues |
| Issue details | Advisory, Request, Response, Path to issue if present | Advisory, issue details, request evidence, timeline per view |
| Editing/comparing requests | **Repeater**, Proxy HTTP history, Comparer | Use desktop / approved integration when manual replay is needed |
| Managing findings | Add comments, adjust severity/confidence, or manage issues per UI | Statuses such as False positive, Accepted risk, Verified risk, Fixed (unconfirmed) per instance |
| Checking scan progress | Crawl/audit tasks, issues, errors, insertion points | Scan Dashboard, Discovered URLs, statistics, issue history |
| CI/CD/reporting | Depends on approved integrations | Scan/report/API/issue management per deployment capabilities |

**Note:** An issue opened from a **single scan snapshot** may not show the full timeline of a site/global issue record. When auditing status changes, check the proper issue-management view in Burp Suite DAST.

### Practical Rule

In this lesson, if a tab or button differs in your team's version, follow the underlying intent—**"read advisory → inspect request/response evidence → controlled replay → record verdict"**—rather than inventing UI labels or installing unauthorized extensions.

## 3. Severity, Confidence, and Real Risk Are Three Separate Quantities

Burp Scanner can assign **severity** (such as High/Medium/Low/Information) and **confidence** (such as Certain/Firm/Tentative) depending on issue and product. These are **triage prioritization signals**, not final verdicts.

| Metric | Question Answered | Common Pitfall |
|---|---|---|
| **Scanner severity** | If the issue holds under the rule's model, how bad is typical impact? | Treating tool severity as proven product impact |
| **Scanner confidence** | How sure is the scanner about its inference from observed signals? | Treating Certain = every exploitation step was proven live |
| **Real likelihood** | Can an attacker reach source→sink given deployment, roles, and rate limits? | Ignoring network/role guards or blindly trusting "internal" |
| **Real impact** | Which data, privileges, or objects are affected? | Rating Critical purely by rule name without naming assets |
| **Triage confidence** | What evidence supports the reviewer's verdict? | Merging scanner confidence with human verification |

### Three Confidence Levels Used to Coordinate Review

- **Certain:** strong signal per Burp's check; still verify right scope, artifact, and impact.
- **Firm:** fairly clear evidence yet likely needs context/control correlation.
- **Tentative:** uncertain signal; requires extra verification, especially for unstable responses or blind techniques.

**Never "downgrade" confidence solely to turn a CI gate green.** For false positives, document conditions and evidence while keeping original tool ratings distinct from triage decisions.

### Simple Triage Priority Matrix

| Scanner Severity | Confidence | Next Step |
|---|---|---|
| High + Certain | High | Triage immediately: scan health, impact, root cause, fix |
| High + Tentative | High | Verify promptly; neither auto-confirm nor auto-dismiss |
| Low + Certain | Low | Check data classification/asset; backlog per policy |
| Information | N/A or rule-dependent | Useful for discovery; not automatically a vulnerability |

**Final severity** may differ from scanner severity due to business context, exposure, and compensating controls. Severity overrides require authorized roles, an audit trail, and clear rationale.

## 4. Reading an Issue Top-to-Bottom Without Jumping Straight to "Remediation"

A structured triage pass reads:

1. **Scan metadata:** scan ID, start/end times, site/origin, branch/deploy digest, profile.
2. **Issue identity:** issue type, rule/plugin check, URL, and input parameter/insertion point.
3. **Scanner assessment:** severity, confidence, category/CWE if present, issue description.
4. **Advisory:** why the pattern matters, conditions, general remediation guidance, and known caveats.
5. **Request evidence:** method, path, headers, body, host, auth, highlighted parameter.
6. **Response evidence:** status, location, reflections, headers, body, diffs, timings if provided.
7. **Path to issue / audit sequence:** steps the scanner took and prerequisites if recorded.
8. **Scan health:** did the request hit the right target? Any timeouts, WAF blocks, or login redirects?
9. **Context:** code path, actor, tenant, feature flags, trust boundaries, data classification.
10. **Controls:** validation, encoding, parameter binding, authZ, CSRF, network policy.
11. **Safe verification:** positive/negative/failure controls with authorized fixtures.
12. **Decision:** confirmed, FP, needs verification, root cause, owner, and regression.

### Seeing a Request Is the Starting Point, Not the Conclusion

A plausible-looking HTTP request whose response is `/login` or a generic error from an unready deployment means the scanner measured **something other than the target endpoint**. Conversely, an HTTP `200` does not guarantee unauthorized access failed, nor does it guarantee safety—check whether sensitive fields leaked in the body.

### Tabs and Evidence May Be Absent

Some issues lack highlighted requests or complex paths to issue. That can reflect passive findings (e.g., headers) or how a rule logs evidence. Reviewers should record **"evidence not provided / requires separate test"** rather than inventing non-existent attack paths.

## 5. Environmental Facts to Verify Before Confirming Anything

Many false positives and false negatives originate in the **scan environment**, not rule logic.

### Scan Context Inventory Template

```yaml
# Organizational manifest, NOT a Burp configuration.
scan_id: BURP-REVIEW-007
service: orders-api
source_commit: "approved-source-sha"
deployment_digest: "approved-staging-image"
target_origin: "https://app.example.test"
environment: "isolated-staging"
scan_product: "Burp Suite Professional or Burp Suite DAST"
scanner_version: "record-installed-version"
scan_profile_ref: "approved-scan-config"
scope:
  allowed_paths: ["/api/catalog", "/api/orders", "/account/settings"]
  forbidden_paths: ["/payments/charge", "/admin/delete", "/logout"]
identities:
  - anonymous
  - buyer-A
  - buyer-B
auth_health: NEEDS_VERIFICATION
crawl_health: NEEDS_VERIFICATION
audit_health: NEEDS_VERIFICATION
report_integrity: NEEDS_VERIFICATION
active_testing_authorized: false
evidence_storage: restricted
```

**All data above is illustrative.** Never flip `active_testing_authorized` to true casually. `app.example.test` is not a real target to scan from this lesson.

### Scan Context Checklist

- Do scheme, host, port, and origin match the target?
- Does staging inadvertently point to production DBs or external services?
- Did the scan run before or after app deployment finished?
- Did crawl/audit limits drop key routes or parameters?
- Does the API definition match the deployed version? Do `servers` point to the right host?
- Are test users, login workflows, session renewal, and valid ALLOW controls present?
- Were request quotas and throttling approved?
- Did proxies, CDNs, or WAFs rewrite responses and skew inference?
- Did the scanner actually audit the insertion point or skip it due to caps/filters?
- Do raw reports contain secrets, and who can read them?

**If scan health FAILS, never use "zero issues found" to claim the code is secure.** Retain any surfaced issues for triage, yet never certify the scan met its scope.

## 6. Reproduction Requires Controls: Base, Control, and Probe

An automated issue should be checked under **authorized conditions**, typically using three request groups.

| Group | Purpose | Example |
|---|---|---|
| **Base/ALLOW** | Prove the live endpoint works and the test actor has access | Buyer-A reads A's order |
| **Negative control** | Prove disallowed behavior is blocked/escaped | Buyer-B denied A's order; marker renders as text |
| **Safe probe** | Test one narrow input/context hypothesis | Harmless marker in search field |
| **Failure control** | Ensure broken setups aren't misread as "safe DENY" | Expired token → `AUTH_FAILURE` |
| **Regression** | Prove the fix on the new artifact | Same test ID with parameterized query |

### Avoiding "Only Re-Test the Failing Case" Bias

If a reviewer only replays the scanner's request and sees a difference, it's hard to tell a real flaw from natural response variation. **Control requests** rule out caching, CSRF rotation, rate limits, random IDs, network glitches, and unseeded data.

### Example in Practice

Suppose Burp flags an overly broad `Access-Control-Allow-Origin` header on a user-data endpoint. The reviewer needs:

- Base: valid request with an allowed origin and right actor.
- Negative: disallowed origin, same endpoint and actor.
- Failure: dropped session must log an auth failure, never "pass" the check.
- Browser assertion: can JavaScript from an unauthorized origin actually read the response under the browser CORS model?
- Server-side authZ: even when CORS blocks browser reads, the server must still enforce authorization.

Never draw conclusions solely from headers on a single `OPTIONS` request.

## 7. Repeater Is a Comparison Tool, Not Blanket Permission to Send Requests

In **Burp Repeater**, reviewers send a request from Proxy/Issues to Repeater, inspect the message, and resend with targeted tweaks. This works well for checking automated findings, yet Repeater **sends real requests**.

### Safe Repeater Workflow

1. Pick an **in-scope** request from Burp Issues or HTTP history.
2. Log scan ID, testcase ID, expected behavior, and target request.
3. Verify `Host`, SNI, scheme, path, and method match **staging**.
4. Strip/replace any real data with synthetic fixtures.
5. Verify the test session is still active before sending.
6. Change **only one factor at a time**, e.g., a text-field marker value.
7. Send slowly within approved limits.
8. Read status, headers, body, redirects, and side effects—not just one keyword.
9. Compare against base and negative controls.
10. Save **data-minimized evidence**; never copy full bearer tokens or cookies.
11. If errors, `429`, or `503` appear, halt per runbook.
12. Reset fixtures and secure/close evidence per policy.

### When Not to Jump Straight to Repeater

- Requests triggering payments, real emails, password resets, or account deletions.
- URLs pointing to out-of-scope hosts.
- Requests captured from production sessions holding real user data.
- Tokens of unknown privilege or overly broad scope.
- Tests needing before/after state oracles without rollback support.
- Issues occurring purely over WebSockets/custom protocols lacking safe replay setups.

**You do not need to "fully exploit" every alert to verify it.** Often source/config review plus a regression test is safer and sufficient compared to re-triggering side effects.

## 8. Comparing Requests and Responses Properly: Change One Variable at a Time

Two differing responses do not automatically prove a vulnerability. Normally volatile fields include:

- `Date`, request IDs, trace/span IDs, and response durations.
- Fresh `Set-Cookie` values and rotated CSRF tokens.
- Randomized list ordering, pagination, or timestamps.
- Load balancer routing to different backend nodes.
- Cache hit/miss states, CDN headers, or rate-limiter counters.
- Locale- or feature-flag-dependent frontend error codes.
- WAF challenges or maintenance pages.
- Fixture state mutated by an earlier request.

### Comparison Model

```text
Baseline A: valid login/session, input = "BLUE_MARKER_001"
Control  B: same session, input = "BLUE_MARKER_002"
Repeat   A: same conditions and data snapshot, input = "BLUE_MARKER_001"

Record:
  deployment_digest: verified
  route/method: identical
  HTTP status: observed
  content-type: observed
  parser context: HTML text / JSON / attribute / redirect ...
  normalized body: volatile fields stripped per contract
  side effects: none outside fixture
  result: consistent / inconsistent / needs more evidence
```

`BLUE_MARKER` strings are **harmless markers** that never execute. When diffing with Burp Comparer or internal scripts, **know what normalization stripped**; stripping a field that actually proves the flaw invalidates the diff.

### Writing Strong Conclusions

> "On the same artifact and buyer-A fixture, three controlled requests returned identical routes and Content-Types, with the marker reflected as escaped text. No unexpected DOM elements appeared. The HTML injection alert on this path is unconfirmed; check any separate consumer rendering raw HTML if applicable."

Never declare "no XSS anywhere in the app," as the check covered only one context.

## 9. Classifying Triage Outcomes

These internal canonical statuses help teams avoid confusing **scanner statuses** with **security decisions**.

| Normalized Status | When Used | Next Action |
|---|---|---|
| `DETECTED_UNVERIFIED` | New Burp-generated issue | Assign reviewer/testing |
| `NEEDS_VERIFICATION` | Evidence incomplete or inconsistent | Assign owner, deadline, and open questions |
| `CONFIRMED` | Evidence proves invariant violation | Prioritize and remediate |
| `FALSE_POSITIVE` | Detector wrong in verified context | Log rationale, scope, review trigger |
| `EXPECTED_BEHAVIOR` | Matches contract though scanner notes generic risk | Document controls and contract |
| `NOT_APPLICABLE` | Rule inapplicable to asset/software type | Document scope; never hide real issues |
| `MITIGATED` | Risk reduced by compensating controls | Track whether root cause remains |
| `ACCEPTED_RISK` | Real risk time-bound accepted by authority | Scope, expiry, compensating controls |
| `FIX_CANDIDATE` | Patch exists yet testing incomplete | Run regressions/rescan on right artifact |
| `FIXED_VERIFIED` | Fix proven on new artifact | Close per policy; monitor regressions |
| `SCAN_INCOMPLETE` | Auth/crawl/audit/coverage insufficient | Fix scan setup; never treat as TN |

**Do not equate these labels with UI menus in every Burp version.** In Burp Suite DAST, built-in statuses like **False positive, Accepted risk, Verified risk, and Fixed (unconfirmed)** carry tool-specific workflows; define and test mappings to canonical finding states explicitly.

### Why "Fixed (unconfirmed)" Is Not "Fixed verified"

A developer may report a fix, yet the scanner hasn't rescanned or regressions haven't run. Trusted workflows transition to **FIXED_VERIFIED** only after confirming **the root cause is fixed** and **reproduction conditions were retested on the right artifact**.

## 10. Burp Suite DAST: Issue Statuses and Blast Radius of Decisions

Burp Suite DAST may let reviewers mark **False positive, Accepted risk, Verified risk, Fixed (unconfirmed)**, or revert to scanner status alongside **notes/timelines**. Some actions apply to **one issue**, **same issue type at a URL**, or **same issue type across the entire site**.

### Never Over-Broaden Suppression Scopes

| Marking Scope | Advantage | Danger |
|---|---|---|
| Single occurrence | Exact to inspected evidence | Other occurrences still need review |
| Same issue type at one URL | Reduces duplicates if root cause matches | Other parameters or roles may remain vulnerable |
| Same issue type site-wide | Shrinks backlog rapidly | Can silently hide real flaws on other endpoints, especially future ones |

**Example:** A preference cookie missing `HttpOnly` on `/public/catalog` does not justify marking **all cookie issues site-wide** False positive. `/account` may issue sensitive session cookies under the exact same alert type.

### CI/CD Gate Risk

Certain Burp Suite DAST setups **exclude false positives and accepted risks from pipeline fail criteria**. Overly broad suppressions or accepted risks don't just tidy dashboards—they **can silently alter release gates**. Every decision needs an authorized approver, narrow scope, rationale, and expiry.

### Decision Record Template

```yaml
review:
  issue_ref: BURP-ISSUE-SEC-017
  site: orders-staging
  occurrence_scope: "one issue at GET /api/catalog"
  scanner_severity: Medium
  scanner_confidence: Tentative
  decision: FALSE_POSITIVE
  justification: "Public data; expected header behavior verified"
  evidence_ref: "restricted-test-BURP-SEC-017"
  reviewer: "authorized-reviewer"
  reviewed_artifact: "approved-image-digest"
  date: "YYYY-MM-DD"
  recheck_on: "session or routing contract changes"
```

**Synthetic data.** Never consider this record genuinely reviewed while `evidence_ref` lacks a real check.

## 11. Case A — Reflected Input, HTML Injection, and XSS

A Burp issue involving reflected input or potential XSS must be evaluated in its **exact response context**.

### Same Input, Two Different Outputs

```html
<!-- Backend/SSR: HTML text context, must escape text. -->
<p th:text="${searchTerm}">Search result</p>

<!-- LAB ONLY: raw HTML output requiring strict controls. -->
<div th:utext="${searchTerm}"></div>
```

In Spring/Thymeleaf, `th:text` escapes text safely, whereas `th:utext` renders raw HTML. If `searchTerm` is user-controlled, a raw HTML sink demands serious scrutiny.

### Harmless Marker

```text
<em data-security-probe="burp-case-a">TEST_ONLY</em>
```

If an input field is meant purely as plain text, expected behavior is:

- Marker renders literally as text rather than creating an `em[data-security-probe="burp-case-a"]` element.
- Browser is on the exact route and logged in if protected.
- Zero side effects.
- Response `Content-Type` and DOM context match contract.
- Alert does not stem from an error or login page instead of the target page.

If the DOM creates an `em` element against contract, you have evidence of **HTML injection in a text-only sink**, though this marker **does not prove JavaScript execution**. Confirming XSS requires checking context and authorized verification steps.

### What to Check When Burp Provides Browser/DOM Evidence

- Did data come from a URL, JSON response, or DOM source?
- Where did it land: `textContent`, `innerHTML`, raw template output, attribute, or JavaScript string?
- Is a context-aware rich HTML sanitizer applied?
- Does CSP mitigate impact? CSP **never replaces fixing the root cause**.
- Are there secondary contexts like modals, error toasts, or locale/role-specific views?
- Is the source actually a fully server-controlled trusted constant?

### Escalating to Semgrep/CodeQL

When Burp proves input creates unintended HTML, use Semgrep rulesets or CodeQL dataflow to trace source → sink and pinpoint where to fix. If SAST stays silent, check wrappers, parsers, and rulesets; **SAST silence never refutes verified runtime behavior**.

## 12. Case B — SQL Injection Reported via Differential Responses

Burp flags suspected SQL injection via error messages, boolean/differential responses, time-based behavior, or other check signals. Not all signals carry equal confidence.

### Hypothetical Scenario

Staging order-search API:

```http
GET /api/orders/search?q=BLUE_MARKER_001 HTTP/1.1
Host: app.example.test
Accept: application/json
Cookie: SESSION=REDACTED_TEST_ONLY
```

This is an **illustrative request**, containing no exploit payload. If Burp flags SQLi on `q`, ask:

1. Did the request reach the `search` handler, or get redirected by a proxy/WAF?
2. Were differential responses real API bodies or generic error pages?
3. Did `429`/`503`/load spikes distort measurements?
4. Did comparison requests share the exact same session, tenant, and fixture?
5. Does input enter SQL syntax, or get bound as a parameter?
6. Do the database backend and ORM match the Burp rule's assumptions?
7. Do filters or feature flags trigger different code paths?
8. Does behavior reproduce without side effects?

### Cross-Checking Source (Lab Reference Only)

```java
// LAB ONLY - risk when request input concatenates directly into SQL.
String sql =
    "SELECT id FROM orders WHERE name = '" + userInput + "'";
return jdbcTemplate.queryForList(sql);
```

```java
// User value is bound as data, never SQL syntax.
return jdbcTemplate.queryForList(
    "SELECT id FROM orders WHERE name = ?",
    userInput
);
```

Finding **raw SQL concatenation** gives reviewers direct root-cause proof in source without ever firing destructive payloads at production. For prepared statements, inspect the exact overload to verify parameter binding actually happens rather than trusting method names.

### Verdict States

- **Confirmed:** scanner evidence + source/runtime context prove input alters SQL syntax without authorization.
- **Needs verification:** Burp relied on unreproduced diffs or noisy environment conditions.
- **False positive:** query is safely bound and response differences stem from a proven benign cause.
- **Scan incomplete:** handler unreachable, all-401s, or unstable backend.
- **Fixed verified:** refactored to parameter binding with passing unit/integration tests and clean rescan on the new artifact.

## 13. Case C — Blind/Time-Based Findings: Never Conclude from One Delay

Some findings rely strictly on **blind signals**, e.g., the server responds slower on a given probe. These demand **extra care around noise and variance**.

### Non-Vulnerability Causes of Latency Differences

- Cold starts or Java JIT warmup.
- Database query cache hits/misses or exhausted connection pools.
- Autoscaling replica churn or GC pauses.
- WAF challenges or network congestion.
- Upstream service timeouts.
- Rate limits or anti-automation delays.
- Asynchronous work differing across fixtures.
- Earlier requests mutating state for later ones.

### Safe Evaluation Steps

1. Verify right artifact, route, role, and session.
2. Inspect raw timing evidence and scanner audit retries (if logged) inside the restricted report.
3. Record staging load conditions during the test window.
4. Run non-harmful control requests.
5. Check consistency across multiple samples **within approved rate budgets**.
6. Inspect `429`s, timeouts, WAF logs, and redacted backend traces.
7. Check source/sink paths with Semgrep/CodeQL where fitting.
8. If evidence remains inconclusive, keep `NEEDS_VERIFICATION` rather than escalating probes.

### Do Not Default to "Just Scan Harder"

Burp offers **audit accuracy** settings controlling probe repetitions; more retries can reduce false positives yet increase load, runtime, and state drift. Balance **FP/FN, request budgets, and environmental limits**. Clean delay curves never compensate for expired sessions or backend error pages.

## 14. Case D — Authentication, Sessions, and BOLA/IDOR

Generic scanners rarely know which object belongs to which user. Verifying access controls requires concrete **actor, object, operation, and state**.

### Illustrative Fixture

```text
tenant: TEST_T1
buyer-A: owns order-test-A
buyer-B: owns order-test-B
support-S: read-only support role

Operations:
  GET /api/orders/{id}
  PATCH /api/orders/{id}/note
  POST /api/orders/{id}/submit

ALLOW control:
  A reads A -> expected 200 with synthetic A record
  B reads B -> expected 200 with synthetic B record

DENY control:
  B reads A -> expected 403/404 per contract
  B changes A -> expected no data change / no side effect

Failure control:
  B session expired -> 401 AUTH_FAILURE, NOT evidence of safe BOLA
```

**Never guess real user IDs.** Use fixture-created objects and accounts on authorized staging. Test mutating operations only with rollback support.

### Key Questions for Access-Control Issues

- Are requests backed by **two independent test users**?
- Did session cookies/tokens mix across Repeater tabs?
- Did `403` stem from authorization, or from CSRF/authentication failure?
- Did `404` stem from missing objects, or a resource-hiding policy?
- Did a `200` expose A's sensitive data or merely public metadata?
- Did the handler mutate state before returning deny?
- Is there a documented "support reads all tenant records" policy?
- Was own-object ALLOW checked within the exact same run?
- Does a service mesh/gateway guard before the backend, and are there bypass paths?
- If Burp flagged nothing, do API regression tests cover the role matrix?

A single `GET /api/orders/123` never proves BOLA even if `123` looks like another user's ID; you need a **known ownership oracle**. Never read "0 access-control alerts" from a scanner as proof every object enforces permissions.

## 15. Case E — CSRF: Having a Token Does Not Mean the Control Works

A **cross-site request forgery (CSRF)** issue on a state-changing request must distinguish **automatic browser credential submission** from other auth models.

### When Must CSRF Be Evaluated?

- Endpoints performing `POST`, `PATCH`, `PUT`, `DELETE`, or state-changing actions via other methods.
- Browsers automatically attaching session cookies/auth.
- Apps allowing state transitions tied to a logged-in user's session.
- Presence or absence of CSRF tokens, SameSite policies, or Origin/Referer checks.
- Whether cross-origin browser requests can reach the endpoint.
- Sensitive state operations like changing emails, placing orders, or transferring funds.

### Distinct Security Models

| Design | What to Verify |
|---|---|
| Cookie session + form mutation | CSRF token/Origin checks and SameSite aligned with threat model |
| API using explicit JS-sent Bearer headers | Token storage/acquisition plus CORS/XSS; do not equate directly with cookie sessions |
| Public read-only GET | Confirm endpoint truly causes zero state changes |
| Badly designed "GET" creating an order | Side effects, browser navigation, and CSRF exposure |
| Form with hidden token | Token bound to session and validated server-side—not merely present in HTML |

### Non-Destructive Verification Method

Use **fixture-backed staging** and an authorized API operation. Capture a valid ALLOW baseline; test a request **missing or holding an invalid protection token** per test policy, then check **before-and-after fixture state**. A `403` can reflect CSRF, auth/session failure, or schema validation; differentiate using session health and server logs.

**Never generalize one CSRF alert into "no forms are protected."** Frameworks may validate Origin, enforce SameSite, or read another header; conversely, rendering a hidden field without server validation still fails.

## 16. Case F — CORS: Interpret Headers in Browser and Auth Context

Burp may flag permissive CORS headers like **reflected origins** or combinations appearing to allow unauthorized origins. Confirming risk depends on what data and credentials are exposed.

### Mandatory Questions

1. Is `Access-Control-Allow-Origin` `*`, a fixed origin, or echoed from `Origin`?
2. Does `Access-Control-Allow-Credentials` permit credentials?
3. Does the server authenticate and authorize before returning sensitive data?
4. Is the call a simple cross-origin request, preflighted, or an opaque/browser-limited context?
5. Does the response return public data or PII/session-specific fields?
6. Is `Vary: Origin` present, and how do caches/CDNs behave?
7. Are origins allowlisted with strict scheme/host/port checks?
8. Does the browser actually allow **JS on an unauthorized origin to read the response**?
9. Does behavior differ across local, staging, and production?
10. Is CORS mistakenly used in place of server-side authorization?

### Configuration Requiring Review

```java
// LAB ONLY: illustrates a pattern needing data-exposure review.
CorsConfiguration cors = new CorsConfiguration();
cors.setAllowedOriginPatterns(List.of("*"));
cors.setAllowCredentials(true);
```

Broad origin patterns combined with credentials **can create risk**, yet impact depends on framework behavior, response headers, origins, cookie policies, and returned data. Never treat `setAllowedOrigins("*")` and `setAllowedOriginPatterns("*")` as identical semantics across all Spring versions.

### Safe Controls

| Test | Origin | Actor | Expected |
|---|---|---|---|
| `CORS-A` | Approved frontend origin | Buyer-A | Valid CORS headers + data per authZ |
| `CORS-B` | Unallowlisted origin | Buyer-A | Browser blocked from reading private response |
| `CORS-C` | Approved origin | Buyer-B targeting A's order | Denied per authZ |
| `CORS-F` | Invalid session | Buyer-A alias | `AUTH_FAILURE`, not CORS proof |

**CORS does not block HTTP clients from issuing requests.** Never cite Repeater or curl reading a response as proof of cross-origin browser exfiltration. Run a lab browser check or standard header analysis.

## 17. Case G — Cookie Flags and Session Handling

Burp Scanner often reports cookies missing `Secure`, `HttpOnly`, `SameSite`, or having overly broad scope. **Not all cookies carry equal risk.**

### Three Cookie Classes

| Class | Example Purpose | What to Evaluate |
|---|---|---|
| **Session/auth cookie** | Maintains login and user privileges | `Secure`, `HttpOnly`, `SameSite`, `Domain`/`Path`, expiry |
| **CSRF cookie/token** | Supports anti-CSRF design | Double-submit model, intentional JS-readability, integrity |
| **UI preference** | Non-sensitive theme/language | Do not label missing `HttpOnly` an exploitable session leak |

### Step-by-Step Triage

1. Confirm the cookie actually belongs to the app and identify which responses set it.
2. Inspect `Set-Cookie` over **HTTPS**, checking proxy TLS termination and hostnames.
3. Determine whether it carries a session/bearer secret or non-sensitive public state.
4. Check `Secure`, `HttpOnly`, `SameSite`, and domain/path against policy.
5. Check whether JavaScript intentionally reads the cookie for legitimate functionality.
6. Check session rotation on login/logout and invalidation (if flagged).
7. Confirm logs/reports do not leak raw cookie values.
8. Use a canary/fixture; **never** paste real cookies into tickets.
9. Rate risk by data class and trust boundary.
10. If a credential leaked, follow incident rotation; fixing flags alone doesn't revoke leaked copies.

### Do Not Read a Missing Flag as "Already Compromised"

Missing `HttpOnly` raises impact if XSS occurs; it **does not prove** XSS exists. Missing `Secure` depends on transport and cookie scope—distinguish HTTP dev setups from HTTPS production. **True severity** hinges on what the cookie protects and surrounding defenses.

## 18. Case H — Security Headers, Caching, and Information Disclosure

Other frequent alerts involve CSP, framing protections, MIME sniffing, caching, and version/framework banners.

### Verification Table

| Signal | Context Where It Matters | When to Be Careful |
|---|---|---|
| Missing `Content-Security-Policy` | Pages rendering HTML/JS at risk of script injection | CSP never replaces escaping, and JSON APIs don't share HTML CSP needs |
| Missing `X-Content-Type-Options` | Browsers MIME-sniffing responses | Check response Content-Type and asset context |
| Missing anti-framing controls | Sensitive UI pages vulnerable to clickjacking | Check `frame-ancestors` and actual browser framing |
| Misconfigured cache headers | Responses with PII/session data cached unintentionally | Public static assets have separate caching policies |
| Server/version banner | Exposes stack/version | Does not automatically mean an exploitable CVE exists |
| Stack trace in error | Leaks file paths/internals | Check who can trigger it and whether production-like profiles emit it |
| Debug endpoint | Can expose config/secrets | Verify authZ and deployment profile |
| Cookie flags | Session/auth protection | Exact cookie data class |

### Why One Missing Header Spawns Dozens of Issues

A reverse proxy omitting CSP/anti-framing across 80 pages generates dozens of Burp occurrences from **one proxy-template root cause**. When deduplicating, preserve **all affected routes** and true exceptions—never spawn 80 separate tickets nor ignore the other 79 routes.

### Triage Order

1. Check exact header, status, and content-type on the **target route**.
2. Separate public, authenticated, error, redirect, and static responses.
3. Identify whether the origin, proxy, or gateway owns the header.
4. Identify the right security invariant for the content type.
5. Check interacting controls (CSP + escaping; frame policies).
6. Propose fixes at the **shared layer** when the root cause is shared.
7. Retest representative responses across roles and routes after fixing.
8. Keep synthetic canaries/fixtures rather than exporting raw PII.

## 19. Case I — SSRF and Out-of-Band Evidence

Features fetching remote images, importing webhooks, or checking URLs can cause servers to connect to client-influenced destinations. Burp Scanner detects server-side interaction hints, often via **out-of-band interactions**.

**Never target cloud metadata services, sensitive internal IPs, or unauthorized third-party systems** to "prove SSRF." Those probes can leak credentials or cause out-of-scope impact.

### Valid Evidence in a Lab

- Server accepts a test URL pointing to a **team-owned/authorized test domain**.
- Egress reaches only the team-managed canary host permitted by staging networking.
- Logs/telemetry prove the request came from the tested server component.
- Zero tokens, passwords, or sensitive headers are sent to the canary.
- Baseline **server-controlled allowlist URL** works as designed.
- Negative control with an unallowlisted URL is properly rejected.
- Proof confirms the service **blocks internal/private IP ranges** per policy.
- Redirect prevention or post-redirect re-validation works per design.

### Interpreting Out-of-Band Evidence

A callback to a test receiver shows the server or an intermediary made a request. It **does not automatically prove** an attacker can read responses, hit arbitrary internal IPs, or reach metadata services. Verify request origin, scope, rate, data leakage, and business impact.

### Remediation Controls

- Server-side URL/scheme/host allowlists.
- DNS/IP resolution validation and network restrictions across redirects.
- Egress segmentation blocking private and metadata destinations.
- Strip default credentials/headers on outbound calls to external hosts.
- Cap redirects, response sizes, timeouts, and content types.
- Isolate URL fetchers outside private networks where possible.

**Never reproduce blind SSRF using random outbound hosts** without owner and network-team sign-off. Without an approved canary/evidence, mark `NEEDS_VERIFICATION`.

## 20. Case J — Open Redirects and URL Construction

An **open redirect** issue must distinguish caller-controlled arbitrary destinations from server-mapped route allowlists.

### Input URL and Output

```java
// LAB ONLY - raw redirect target from query requires review.
@GetMapping("/continue")
String nextPage(@RequestParam String next) {
    return "redirect:" + next;
}
```

```java
// Route selected from a server-defined enum/allowlist.
String nextPageSafe(String target) {
    return switch (target) {
        case "orders" -> "redirect:/orders";
        case "profile" -> "redirect:/profile";
        default -> "redirect:/home";
    };
}
```

### What to Inspect in Evidence

- `Location` header or JavaScript navigation?
- Arbitrary user-supplied URL or mapped to server-defined routes?
- Scheme/host/port allowlisting and proper parsing/normalization?
- Does following redirects leave scope?
- Does the URL carry auth codes, tokens, or query secrets, or aid phishing?
- Is it a post-login/OAuth redirect requiring exact redirect URI matching?
- Or is it actually a **server-side fetch URL** (SSRF) rather than a redirect?

### Verifying with a Team-Owned Dummy Destination

Use only an approved test origin—never out-of-scope targets. Source review plus inspecting the `Location` response header often suffices without letting browsers follow redirects to external domains. **Never place real tokens** in test URLs.

## 21. Case K — Uploads, Path Handling, and Deserialization

Alerts touching file paths, uploads, or deserialization carry higher stakes than missing headers; verify via **dataflow and safe side-effect checks**, never dangerous payloads.

### File Uploads

- Which file types are accepted? Are MIME types and extensions validated and re-served safely?
- Are files saved under user-supplied names or server-generated names?
- Are uploads stored outside executable web roots?
- Does antivirus/content validation run where required?
- Can uploaded files be served publicly on an origin carrying session cookies?
- Are file sizes capped and quarantine enforced?
- Is object-level access control enforced on uploaded files?

**Safe testing** uses a tiny harmless text canary (`TEST_ONLY_FILE`) inside a fixture namespace—never malware or web shells.

### Path Traversal

- Does path/query/body/header input reach filesystem APIs?
- Are paths canonicalized/normalized and strictly confined inside an **approved base directory**?
- Does the server reject symlinks and platform-specific path quirks where needed?
- Does the endpoint enforce owner/tenant permissions before reading files?
- Can it be verified via source inspection plus secret-free sandbox fixtures?

Never read real out-of-bounds files to prove traversal. Tests can use **two dummy sandbox files** verifying expected access boundaries.

### Deserialization

- What type allowlist governs incoming bytes/JSON/XML?
- Is native/object deserialization enabled?
- Are messages signed/trusted, or do clients supply dynamic type metadata?
- Are XML parsers locking down external entities and network lookups?
- Do unit tests prove disallowed types/constructs fail?

For this group, **Semgrep/CodeQL SAST and code review** effectively pinpoint APIs and guards, while DAST uses safe fixtures under approval. Never send code-executing or destructive payloads to live targets.

## 22. APIs, GraphQL, and SPAs: The Challenge Is Coverage

A Burp scan may crawl HTML while missing REST APIs or GraphQL fields. **One `/graphql` URL never equates to testing all operations and resolver permissions.**

### For REST / OpenAPI Apps

Verify:

- Does the spec match the deployed version under scan?
- Which HTTP methods and path templates were actually audited?
- Were required parameters and valid request bodies generated?
- Do endpoints require seeded workflow state first?
- Did 400/401/404 responses cause the scanner to skip target inputs?
- Did it hit GET list/pagination while missing detail operations?
- Were different authenticated roles tested?
- Were mutating operations excluded from active scanning per safety policy?

### For GraphQL Apps

- Which queries and mutations actually ran?
- Do variables flow to resolver sources/sinks?
- Were field-level and object-level authorizations tested?
- Are deeply nested query loads/complexities bounded?
- Is introspection/schema available in authorized staging?
- Are errors security-relevant or merely schema rejections?
- Is the scanner prevented from firing mutating side effects?

### SPAs and DOM Paths

Crawling `/dashboard` may miss modals, lazy routes, error toasts, or admin panels. Inspect browser-driven traffic and **UI state-specific test cases** where relevant. A Burp finding inside an error toast might trigger only after a specific business sequence—record that sequence.

### Bottom Line

**Measure coverage by `method + normalized path + actor + state + parameter`**, not scanner URL counts. Hitting 300 paginated URLs cannot substitute for verifying 12 critical API operations.

## 23. Business Logic and Workflows: What Burp Cannot Guess

Many vulnerabilities stem from business semantics, such as:

- Buyer misapplying discount codes against policy.
- Support reading records outside their assigned tenant.
- Modifying an already-approved order via an older endpoint.
- Double-submit race/replay bugs on API calls.
- Authorized downloads exceeding owner quotas.
- Password reset links staying valid after completion.
- Bypassing workflow steps to skip quota checks.

These require an **expected state machine** from the product/service owner.

### Hypothetical Workflow Matrix

| Actor | Object State | Operation | Expected |
|---|---|---|---|
| Buyer-A owner | Draft | Add note | ALLOW |
| Buyer-A owner | Submitted | Add note | Per business rule |
| Buyer-B non-owner | A's Draft | Add note | DENY |
| Tenant Support-S | Submitted | Read | Per support policy |
| Anonymous | Any | Read/private | DENY |
| Buyer-A owner | Approved | Resubmit | DENY or idempotent per contract |

A scanner can poke every endpoint yet **cannot know** that "Approved cannot be edited" without an oracle. Thus Burp provides runtime HTTP evidence while APIs/test harnesses assert expected vs. actual state.

### Verifying Side Effects

Look past HTTP status codes. On fixture mutations, check **before/after object state**, event queues/mocks, and downstream effects. A `403` returned after writing to the database is still an authorization bug.

## 24. Scan Health: Individual Issues Can Be Real While Reports Remain Incomplete

Before aggregating results, check **what the scanner actually accomplished**. One valid bug on `/catalog` does not mean `/account` was scanned.

### Health Matrix

| Layer | Check | Missing State |
|---|---|---|
| Target | Right origin, artifact, environment | `TARGET_MISMATCH` |
| Authentication | Test identity works; no login loops | `AUTH_FAILURE` |
| Discovery | Critical routes/operations reached | `DISCOVERY_GAP` |
| Audit | Mandatory insertion points checked | `AUDIT_GAP` |
| Request safety | Within scope, rates, and side-effect bounds | `SCOPE_VIOLATION` |
| Error tolerance | Timeouts/aborts didn't drop required coverage | `SCAN_INCOMPLETE` |
| Reporting | Issues/evidence/exports parse cleanly | `REPORT_UNVERIFIED` |
| Publication | No raw secrets or PII leaked | `PUBLICATION_BLOCKED` |

Statuses in this table are **illustrative organizational enums**, not literal Burp outputs.

### Warning Signs of a "False-Green Scan"

- 0 issues after shrinking scan scope to just the public home page.
- 0 issues after login failed and the crawler saw only `/login`.
- 0 SQLi alerts because SQLi audit checks were disabled.
- New code deployed while the scanner hit a stale staging image.
- Burp Scanner skipped an insertion point due to limits or rule filters.
- WAF returned `403` to nearly every probe.
- Excess timeouts caused Burp to skip requests/audit items.
- Imported API spec lacked valid bodies so every request returned `400`.
- SSO redirected out of scope, blocking authenticated crawling.
- Report generator failed while CI uploaded an old cached artifact.

**Never claim a "Burp false negative" until proving the target, identity, and parameter were actually audited.**

## 25. Insertion Points: Source of Both Coverage and False Negatives

An **insertion point** is any input location Burp Scanner identifies for injecting test values—query/body parameters, cookies, HTTP headers, URL path segments, or nested JSON/XML parameters per scan config.

### Why Inspect Insertion Point Statuses?

- Input exists in the request, yet the scanner **did not audit** it because its type was excluded.
- A parameter was skipped due to limits or timeouts.
- Repeated parameters across requests were deduplicated/optimized by the scanner.
- Nested JSON fields were skipped by the active profile.
- An input appears only after completing a prerequisite workflow the crawler missed.
- An input sits inside a custom protocol/encoding unsupported by the scanner.
- A "fast" scan profile intentionally omitted deeper checks.

Per current PortSwigger docs, audit item views can show insertion points marked **Skipped** alongside reasons like hitting limits, disabled parameter types, or disabled checks. Always inspect **real run/edition telemetry** rather than guessing from HTTP history.

### Investigation Matrix

| Evidence | Valid Interpretation |
|---|---|
| Request contains `q` | Proves only that parameter `q` exists |
| Burp lists `q` as an insertion point | Proves scanner recognized the input location |
| Insertion point ran audited checks | Results of those checks can be evaluated |
| `q` skipped due to max limits | `COVERAGE_GAP`, not a true negative |
| Query insertion points disabled | `RULE_COVERAGE_GAP` |
| Scanner timed out on `q` | `SCAN_INCOMPLETE` / retry per policy |
| Audit completed with no alerts | Clean within enabled checks/model; not an absolute guarantee |

### Do Not Raise All Limits Blindly

Deeper audits increase request volume, timeouts, and side-effect risk. Changing scan limits requires owner sign-off, budget checks, and an appropriate lab target—never fix coverage gaps by blasting production.

## 26. Handling WAFs, 429s, Network Errors, and Session Drift

### WAF / Anti-Automation Interference

A WAF can block audit probes. If every probe gets the same block page, scanners miss bugs or misread diff responses as vulnerabilities. Never try bypassing a WAF by ramping up load; coordinate with the owner for a **staging test-safe allowlist/window**.

### Rate Limits

`429 Too Many Requests` can be a working defense. When 429s spike, reduce rate/concurrency and mark unaudited items **incomplete**—never treat 429 as "proof the app is secure." Rate-limit testing requires its own approved load plan.

### Connection Errors / Timeouts

Occasional transient errors are normal. Repeated failures cause Burp to skip checks, insertion points, or whole requests, or abort scans per policy. Inspect **scan errors** and skipped surfaces rather than looking solely at Issues.

### Session Expiry

If a session expires mid-scan, early requests run authenticated while later ones hit login redirects. Monitor **scan time windows and continuous auth verification** throughout the run rather than checking auth only at the start.

### Version / Profile Drift

Upgrading Burp Scanner can change scan speed, accuracy, crawl logic, or check coverage. When alert counts shift, compare **profile, version, source/deploy digest, and scope** before declaring a regression or fix.

## 27. Concluding a Finding: Auditable Decision Template

Every finding promoted to a backlog should carry enough metadata for another reviewer to re-evaluate independently.

```yaml
finding_id: SEC-ORD-017
source_tool: BurpScanner
original_issue_ref: "restricted-burp-issue-ref"
scan_ref: "BURP-REVIEW-007"
issue_category: "Potential reflected HTML injection"
original_severity: Medium
original_confidence: Tentative
service: orders-api
environment: isolated-staging
artifact_ref: approved-deploy-digest
route_template: "GET /api/orders/search"
method: GET
parameter: q
actor: buyer-A
test_fixture: "TEST_T1 / synthetic order data"
expected_behavior: "Plain text output; no HTML parsing"
observed_behavior: "PENDING"
control_tests:
  allow: "HTTP-BASE-01"
  negative: "HTTP-NEG-01"
  failure: "AUTH-FAIL-01"
review:
  state: NEEDS_VERIFICATION
  risk: UNRATED
  rationale: "Awaiting controlled browser/DOM comparison"
  reviewer: appsec-reviewer
  reviewed_at: "YYYY-MM-DD"
remediation:
  owner: orders-team
  target_date: PENDING
  fixed_verified: false
evidence:
  raw_ref: "restricted-artifact-only"
  public_summary: "no raw requests/cookies"
```

**Synthetic data.** `PENDING` fields must never silently flip to `CONFIRMED`. Never record real tokens, cookies, or emails in reports. Control any URI or internal path fields that could disclose internal infrastructure before publishing.

### How to Write Rationale

**Insufficient:** "Looks harmless, false positive."

**Strong:** "On build X, `q` from buyer-A's request passes through Thymeleaf `th:text` (HTML text escaping); the browser fixture marker rendered literally with no extra DOM element created; test `NEG-01` passed, `ALLOW` control passed, and session stayed healthy. HTML injection is unconfirmed on this route. Re-review if switched to `th:utext` or moved into a JS/attribute context."

**Needs fix:** "An authenticated route takes `q` and passes it to `th:utext` despite a plain-text contract; the DOM fixture confirmed an unauthorized element. Switch to text escaping and add a regression test; do not mark fixed verified prior to deployment verification."

## 28. Issue Management in Burp Suite DAST: Avoid Unjustified "Bulk Marking"

When dozens of similar alerts appear, reviewers are tempted to mark **False positive everywhere**. That is risky because the same scanner rule can be false on one endpoint and true on another.

### Post-Scan Management Workflow

1. Select the exact **scan snapshot** and open issue details.
2. Read Advisory, Request/Response, and the issue's **Timeline** if available.
3. Verify actor, URL, type, and root cause.
4. When overriding severity/status, document why business impact differs from tool defaults.
5. Scope decisions narrowly: **one issue** first, widening only with proof.
6. Add secret-free comments linking restricted evidence.
7. For accepted risks, link external approval and expiry dates.
8. Create remediation tickets with owners and SLAs for real risks.
9. Check impact on CI/CD statuses and dashboards.
10. On subsequent scans, track new issues, resolved issues, and regressions by **artifact**.

### Statuses Never to Conflate

- **False positive:** evidence proves the detector does not describe a real flaw here.
- **Accepted risk:** a real vulnerability accepted **for a bounded period** by risk owners.
- **Verified risk:** confirmed by a reviewer; not yet remediated.
- **Fixed (unconfirmed):** developer reported fixed, awaiting scanner/QA verification.
- **Fixed verified (internal policy):** fixed and regression-verified on the exact target deployment.

**Never turn "False positive" into "code is forever secure."** Reopen reviews whenever routes, roles, session models, or sources/sinks change. Audit site-wide suppression rules so they don't hide future genuine issues on other URLs.

## 29. Deduplication: One Misconfiguration Can Trigger Hundreds of Occurrences

### Three Forms of Duplication

1. **Same root cause, many URLs:** missing header in a reverse proxy.
2. **Same code sink, many scanners:** Burp XSS alert + Semgrep/CodeQL flagging raw HTML in the same component.
3. **Same issue type, different root causes:** cookie flags on a session cookie vs. a UI preference cookie.

### Choosing Canonical Keys

A canonical finding can key on:

- Service and root-cause owner.
- Issue type/CWE and affected component/layer.
- Route template/method/actor **when impacts differ**.
- Source sink, helper, or config reference (restricted).
- First seen, last verified, and artifact references.
- Remediation ticket and regression tests.

**Never key on raw URLs holding query tokens.** Line numbers and dynamic IDs are similarly unstable. Deduplication must preserve **distinct impact paths**—never collapse independent SQLi sinks across a site into a single ticket.

### Example

Burp reports missing `X-Content-Type-Options` across 40 endpoints; code/config review shows the API gateway lacks a global header. One gateway config ticket fits, paired with tests across multiple response types. Conversely, if `/admin/report` has custom caching/header overrides, keep a separate test/context rather than assuming the gateway fix covers everything.

## 30. Fixing Root Causes and Proving "Fixed Verified"

Never close a confirmed issue merely because a developer changed one line and **the alert vanished from the dashboard**. An alert can disappear because the scanner lost auth, scope excluded the route, the test account lost rights, or an endpoint went offline.

### Fix Verification Lifecycle

```mermaid
flowchart TD
    A["Confirmed issue + artifact X"] --> B["Find root cause in code/config"]
    B --> C["Create patch + security regression test"]
    C --> D["Code review / build artifact Y"]
    D --> E["Test baseline ALLOW"]
    E --> F["Re-run negative/probe test"]
    F --> G["Compatible SAST + DAST profile"]
    G --> H{"Scope/health clean and flaw gone?"}
    H -->|No| I["Investigate and reopen"]
    I --> B
    H -->|Yes| J["FIXED_VERIFIED + evidence"]
    J --> K["Monitor regression"]
```

### Variables to Hold Constant Before vs. After

- Same rule/issue type (or document rule version migration).
- Same route, method, actor, fixture, and state.
- Equivalent scanner audit profile and insertion points.
- Same expected behavior and security invariant.
- Exact post-fix build/deploy digest.
- No unintended changes to auth, CORS, or network rules.
- Never alter scope merely to "make the finding vanish."

### Examples of "Insufficient Fixes"

| Issue | Weak Patch | Trustworthy Fix & Test |
|---|---|---|
| SQLi | Blacklisting quote characters | Parameter binding + regression test |
| Reflected/DOM XSS | Enabling CSP alone | Context encoding / safe DOM APIs + DOM assertions |
| BOLA | Hiding a frontend button | Server-side object authorization + role matrix |
| Missing cookie flags | Fixed locally while prod proxy strips/overrides | Test `Set-Cookie` on production-like deploy profile |
| SSRF | Blocking one known hostname | Allowlists, network egress blocks, redirect validation |
| Open redirect | URL-encoding raw targets | Server-controlled route/origin allowlist |
| Sensitive logging | Masking output in UI | Stop logging secrets + assess exposure incident |
| CSRF | Adding a hidden form input | Server verifies token/origin and state checks |

**You do not need to re-run harmful exploits** to close findings: code review, unit tests, and fixture-based runtime checks suffice depending on issue class and risk.

## 31. Cross-Checking Burp with Semgrep, CodeQL, and ZAP

A Burp finding can **surface runtime behavior** without pinpointing which source file needs fixing. SAST supplies root-cause localization; ZAP or API test suites cross-verify in other pipelines.

| Need | Burp Suite / Burp Scanner | Semgrep | CodeQL | OWASP ZAP / API Tests |
|---|---|---|---|---|
| Prove cookie flags in response | Inspects live HTTP response | Config/code patterns per rules | Config/API misuse queries per model | Passive HTTP evidence |
| Java/Spring SQLi | Runtime HTTP behavior in staging | Raw query patterns/taint | Source-to-sink dataflow | DAST/API fixture tests |
| XSS / HTML injection | Browser/response evidence | Unsafe template/DOM sinks | Dataflow into sinks where modeled | Browser DOM assertions |
| Cross-owner BOLA | Fixture-driven traffic/replay | Limited custom auth rules | Custom models where written | API ALLOW/DENY oracles |
| SSRF | Authorized HTTP/OOB checks | URL construction patterns | Source-to-sink into HTTP clients | Network egress / canary tests |
| Open redirect | `Location`/navigation responses | Redirect API patterns | Path analysis with queries | HTTP `Location` tests |
| Secret logging | DAST rarely sees internal logs | Sensitive logger patterns | Dataflow into log sinks | Unit/integration log canaries |
| Scan completeness | Crawl/audit/auth diagnostics | Target/parser/rule diagnostics | Extraction/query diagnostics | Discovery/auth/scan health |

**Never assume every tool supports every row unconditionally.** Detection depends on version, edition, rulesets, query packs, and app architecture. SAST never replaces runtime evidence; DAST never replaces source review or business-logic assertions.

### Coordinating by Scenario

1. Burp reports Tentative XSS on a search route.
2. Reviewer confirms Burp actually reached the authenticated page.
3. Browser fixture shows an unexpected HTML element violating the text contract.
4. Semgrep/CodeQL locates a helper using raw template output.
5. Developer switches to text escaping; unit/DOM regressions pass.
6. Burp/ZAP retests on the new artifact and sees proper escaping.
7. Maintain one canonical finding with restricted links and state `FIXED_VERIFIED`.

**Never open three separate tickets for one root cause** simply because three scanners alerted on it. Conversely, never merge distinct HTML sinks if inputs, routes, and guards differ.

## 32. Feeding Conclusions into CI/CD: Scanner Status ≠ Policy Gate

Burp Suite DAST integrates with CI/CD pipelines, yet a finished scan and a policy-compliant release are **two separate checks**.

### Layer 1 — Scan Integrity Gate

- Authorization confirmed for origins, paths, scan mode, and time window.
- Right artifact/deployment scanned.
- Auth healthy, verified with a protected ALLOW control.
- Crawl reached critical routes/operations, roles, and states.
- Audit checked required insertion points.
- No timeouts or WAF blocks dropped mandatory regions.
- Results/reports parsed cleanly for the active version.
- Evidence and issue statuses came from an authorized source.
- No raw credentials, cookies, or full requests leaked.

### Layer 2 — Finding Policy Gate

- Any **new confirmed** high/critical violations?
- Any regressed previously fixed findings?
- Any Tentative issues touching critical assets needing review?
- Any confirmed backlog items past SLA?
- Are accepted risks unexpired with valid scope and approvers?
- Were false positives scoped per occurrence rather than overly broad?
- Did scanner/rule version updates introduce "new" issues without code changes?
- Is the latest full scan still fresh for the release candidate?

### Proposed Gate Statuses

| Status | Condition | Decision |
|---|---|---|
| `PASS_WITHIN_SCOPE` | Integrity, coverage, publication, and finding policies pass | May proceed |
| `SCAN_FAILED` | Tool/runner/scan did not complete | Do not mark security PASS |
| `SCAN_INCOMPLETE` | Auth/crawl/audit lacks required coverage | Fix setup and rescan |
| `REVIEW_REQUIRED` | Evidence lacking or triage unfinished | Assign owner |
| `BLOCK_SECURITY` | New confirmed finding violates policy | Fix or obtain authorized exception |
| `EXCEPTION_EXPIRED` | Accepted risk expired or out of scope | Risk review required; no auto-pass |
| `PUBLICATION_BLOCKED` | Evidence leaks tokens/PII or unsafe schema | Block publication |
| `SCOPE_VIOLATION` | Out-of-scope calls or unapproved active probes | Stop and investigate |

These are **organizational conventions**, not verbatim Burp enums.

### Why Not Gate Directly on Raw Severity of Every Issue?

- Tool severity reflects generic rule assumptions without business impact.
- Blind-issue confidence can be low.
- Validated false positives are legitimately excluded.
- Unreviewed high-risk issues shouldn't silently pass; they need `REVIEW_REQUIRED` with an SLA.
- A scan showing 0 issues with broken auth is incomplete, not PASS.
- Site-wide "Accepted risk" rules can mask new flaws; enforce strict policy checks.

**Never default to "block everything" or "ignore everything."** Sound gates combine scan health, evidence, and triage authority.

## 33. Reporting and Protecting Evidence: Minimal Data, Re-Verifiable

Raw Burp projects, HTTP history, raw requests/responses, and detailed reports can expose highly sensitive data.

### Data Requiring Protection

- Session cookies and bearer/access/refresh tokens.
- Password reset URLs, API keys, OAuth codes, anti-CSRF values.
- Query parameters holding emails/PII or object identifiers.
- Form bodies and JSON holding user profiles.
- Customer addresses, payment metadata, and internal hostnames.
- Logged-in screenshots, dashboards, or browser traces.
- Source snippets, stack traces, and internal file paths.
- Reports logging **actual probe values** inside evidence blocks.

### Two-Tier Report Model

**Restricted evidence** (authorized AppSec / service owners): secret-minimized request/response, scanner issue ID, route, actor, scan ID, and steps needed to reproduce.

**Sanitized summary** (PR/release gates): service, category, counts, reviewed severity, confidence/state, canonical finding ID, scan health, and a restricted link—never paste raw HTTP messages.

### Sample Summary

```json
{
  "schema": "security-findings-summary-v1",
  "service": "orders-api",
  "scanner": "BurpScanner",
  "environment": "isolated-staging",
  "artifact": "approved-image-digest",
  "scan_health": "PASS",
  "required_operations": 18,
  "verified_operations": 17,
  "coverage": "INCOMPLETE",
  "findings": {
    "confirmed_high": 1,
    "needs_verification_high": 1,
    "false_positive_reviewed": 2
  },
  "overall_gate": "SCAN_INCOMPLETE",
  "restricted_evidence_ref": "approved-internal-reference"
}
```

**Synthetic data.** With 17/18 required operations, **coverage is INCOMPLETE** if the missing operation is mandatory. A healthy scanner run can still miss required coverage.

### Never Rely Solely on Blacklist/Regex Token Stripping

A script stripping only `Authorization: Bearer` misses cookies, tokens in URLs, JSON fields, snapshots, or alternate encodings. **Build summaries from an allowlist of fields** with schema validation. On export failures or unexpected fields, **block publication**, keep raw artifacts restricted, and alert an authorized owner.

### Retention and Access Controls

- Enforce artifact retention per data classification and legal policy.
- Restrict raw report access strictly to service owners and AppSec.
- Share via permissioned links; never attach raw evidence to public tickets.
- If real tokens leak, trigger incident revocation/rotation per policy.
- Maintain audit trails for all status changes and suppressions.

## 34. Case Study: 7 Burp Issues on an Ordering Service

**Hypothetical context:** `orders-platform` uses Spring Boot, React SPA, and REST APIs, with two multi-tenant users and a support role on isolated staging exposing 18 required operations. Burp Scanner ran within approved scope.

### Initial Alert List

| ID | Scanner Alert | Illustrative Severity/Confidence | Open Questions |
|---|---|---|---|
| `B-01` | Reflected XSS possible at `q` | Medium / Tentative | Is input escaped or raw HTML? |
| `B-02` | SQL injection possible at `filter` | High / Firm | Parameterized query? Stable response? |
| `B-03` | Cookie missing `HttpOnly` | Low / Certain | Session cookie or UI preference? |
| `B-04` | Permissive CORS | Medium / Firm | Public or private route? Browser-readable? |
| `B-05` | Open redirect at `next` | Medium / Certain | Are destinations allowlisted? |
| `B-06` | Missing anti-framing header | Low / Certain | Does CSP `frame-ancestors` cover it? |
| `B-07` | Information disclosure stack trace | Medium / Firm | Does production-like profile emit errors? |

**All IDs and ratings are synthetic**, illustrating how not to turn scanner labels straight into verdicts.

### Phase 1 — Verify Environment

- Scan ID, deploy digest, and config profile match.
- Test account buyer-A logged in; owned order A exists.
- Browser route `/orders` and API `/api/orders/search` reachable.
- Scanner was not blocked by WAF or frequent timeouts.
- Recorded exact number of mandatory operations audited.
- Active checks authorized strictly in this staging environment without calling mutating endpoints.

### Phase 2 — Evaluate Each Alert

**B-01 (XSS):** `q` echoes as plain text; DOM marker produces no unauthorized element. Confirm `th:text` or React text interpolation, yet inspect other error toasts if present. **Candidate False positive / expected behavior in tested context** with evidence recorded; never declare the whole UI XSS-free.

**B-02 (SQLi):** differential responses fluctuated while the backend hit rate limits. Unconfirmed; inspect source. If the repository uses genuine prepared statements, likely FP; if raw concatenation, fix it. **Keep `Needs verification`** until resolved.

**B-03 (cookie):** if the cookie only stores a non-sensitive UI theme intentionally read by JS, it may match policy. If it is a session cookie, escalate review. Check `Set-Cookie` on the exact route—never suppress site-wide.

**B-04 (CORS):** `/public/catalog` serves public data without credentials; open CORS may be intentional. `/account` serves private data; the same policy there poses real risk. **Separate occurrences by route and data classification.**

**B-05 (redirect):** `next` maps to fixed server routes; inspect source and `Location`. If arbitrary external URLs are permitted, enforce allowlists per business flow; never follow redirects out of scope just to "prove" it.

**B-06 (anti-framing):** some pages already enforce CSP `frame-ancestors`; inspect browser responses. Do not judge from a single header alone, nor overlook special routes with custom frame policies.

**B-07 (stack trace):** lab error responses expose debug details for devs, yet production profiles must hide them. Verify right config/build and test on production-like staging without pasting secret-bearing traces into tickets.

### Phase 3 — Learning Output

```yaml
case_study: BURP-REVIEW-LAB-007
status: EXERCISE_NOT_EXECUTED
findings:
  B-01: FALSE_POSITIVE_CANDIDATE
  B-02: NEEDS_VERIFICATION
  B-03: DEPENDS_ON_COOKIE_CLASS
  B-04: REVIEW_SEPARATELY_BY_ROUTE
  B-05: NEEDS_URL_POLICY_REVIEW
  B-06: NEEDS_BROWSER_POLICY_CHECK
  B-07: NEEDS_DEPLOYMENT_PROFILE_CHECK
scan_integrity: NOT_VERIFIED
security_gate: NOT_EVALUATED
evidence: restricted-only
```

These are **expected triage directions**, not verified findings. Learners must gather real expected/observed controls from an authorized lab rather than blindly flipping everything to `CONFIRMED` or `FALSE_POSITIVE`.

## 35. Capstone Practice: Independently Verifying an Automated Issue

### Task 1 — Pick a Finding

Select a **reflected input/XSS**, **cookie flag**, or **CORS** issue on an authorized lab app. Do not start with SSRF/internal metadata, destructive uploads, or blind exploits in shared environments.

### Task 2 — Record Full Context

```yaml
lab_id: BURP-TRIAGE-007
project: orders-platform
target: isolated-staging
artifact_ref: approved-lab-deployment
burp_product: "record-edition-and-version"
scan_ref: "record-scan-id"
issue_ref: "record-issue-id"
issue_type: "record-actual-type"
scanner_severity: "record-original-severity"
scanner_confidence: "record-original-confidence"
route_template: "GET /api/orders/search"
actor: buyer-A
tenant: TEST_T1
source_parameter: q
sink_or_response_context: "HTML_TEXT"
initial_review_state: DETECTED_UNVERIFIED
```

### Task 3 — Verify Scan Validity

- Confirm target origin, scan date, and deployment digest.
- Verify scanner authentication using an ALLOW test.
- Inspect Request/Response/Advisory and steps if supplied.
- Check whether the insertion point was audited or skipped.
- Log route coverage and status errors.
- Confirm zero out-of-scope requests or side effects occurred.

### Task 4 — Design Control Cases

| ID | Description | Expected |
|---|---|---|
| `BASE-01` | Valid input, buyer-A session active | Route returns real fixture data |
| `NEG-01` | Harmless HTML marker in text field | Marker creates no DOM element |
| `FAIL-01` | Expired session | `AUTH_FAILURE`; never scored as security DENY |
| `CHECK-01` | Cross-check config/source code | Control satisfies invariant |
| `FIX-01` | Post-patch regression if needed | Same contract on new artifact |

### Task 5 — Use Repeater or Controlled API Harness

- Use only approved targets and fixtures.
- Verify target host and session.
- Alter only the specific field under test.
- Send no out-of-scope mutations.
- Compare raw and normalized responses, noting meaningful deltas.
- Never copy bearer tokens, cookies, or PII into reports.

### Task 6 — Classify Outcome

Select **Confirmed / False positive / Needs verification / Scan incomplete** and justify with evidence. If any mandatory check is missing, never mark False positive.

### Task 7 — Coordinate with SAST If Needed

When a code sink is relevant, check Semgrep/CodeQL findings on that commit, inspect source-to-sink paths, and rule out false positives. Never let SAST silence override verified runtime evidence.

### Task 8 — Record Risk/Remediation

Include owner, business impact, exposure, test IDs, target date, accepted-risk ref if applicable, and fixed-verified conditions.

### Task 9 — Evaluate CI Quality Gate

Check scan health, coverage, new confirmed findings, and publication safety **before** deciding PASS/BLOCK/REVIEW.

### Task 10 — Submit Report

```yaml
exercise_id: BURP-TRIAGE-007
status: DESIGN_ONLY
burp_scan: NOT_RUN
health:
  authorization: NOT_VERIFIED
  authentication: NOT_VERIFIED
  crawl: NOT_VERIFIED
  audit_insertion_points: NOT_VERIFIED
  critical_operations: NOT_VERIFIED
evidence:
  original_issue: NOT_CAPTURED
  baseline: NOT_RUN
  negative_control: NOT_RUN
  failure_control: NOT_RUN
  restricted_reference: null
triage:
  decision: NEEDS_VERIFICATION
  rationale: PENDING
  reviewer: PENDING
ci_gate: NOT_EVALUATED
owner: appsec-and-service-team
```

**`DESIGN_ONLY` is not a passing scan.** Replace `NOT_RUN`/`PENDING` only with live observations from an authorized environment.

## 36. Self-Check Questions

1. **Does a High/Certain Burp Scanner alert prove exploitability in every context?** No; scan health, deployment, source, controls, and business impact still apply.
2. **Are severity and confidence the same?** No. One rates typical rule impact; the other rates signal certainty.
3. **Why read the Advisory?** Understand detector mechanics, conditions, remediation, and finding limits.
4. **Does request evidence alone prove the right actor?** No; sessions may be expired or identities mixed.
5. **Is HTTP 200 proof authZ succeeded?** No; check response data and side effects.
6. **Do all-401s with 0 alerts mean the app is secure?** No; that signals `AUTH_FAILURE` or `SCAN_INCOMPLETE`.
7. **Does Repeater send real requests?** Yes, requiring permission and side-effect controls.
8. **Is changing two variables across two requests good for comparison?** No; it obscures which factor caused differences.
9. **What does an HTML marker creating an element prove?** HTML injection in that test context, not automatically JS execution.
10. **Is reflected input always XSS?** No; it may be properly context-escaped.
11. **Does a 500 response prove SQL injection?** No; other server errors can cause 500s.
12. **Does a single long delay prove blind SQLi?** No; noise controls and source evidence are needed.
13. **How do prepared statements prevent SQLi?** They separate user data from SQL syntax.
14. **Is Buyer-B getting 403 while unauthenticated proof of safe BOLA?** No; session health failed.
15. **Does a hidden CSRF form field prove server validation?** No; test against contract.
16. **Does CORS block HTTP clients from sending requests?** No; it primarily restricts browser cross-origin reads.
17. **Is every cookie missing HttpOnly a session credential leak?** No; classify the cookie's purpose first.
18. **Does missing CSP alone prove XSS?** No; CSP is a defense-in-depth layer.
19. **Does an out-of-band callback prove SSRF can read any host?** No; it proves only the observed interaction occurred.
20. **May you test SSRF against unauthorized internal metadata IPs?** No.
21. **Are open redirects and SSRF identical?** No; browser redirects differ from server-side URL fetches.
22. **Should an upload finding be verified with a web shell on production?** No; use safe fixtures and source/lab tests.
23. **Does hitting `/graphql` once test all operations?** No; count fields, queries, mutations, and roles.
24. **Can Burp infer every business rule automatically?** No; owners and API test oracles define them.
25. **Does an input in HTTP history mean Burp audited it?** No; inspect insertion point status.
26. **Do skipped insertion points count as true negatives?** No; coverage gaps.
27. **Does WAF 403 on all probes mean the app is secure?** No; the scan may be incomplete.
28. **How does false positive differ from accepted risk?** One proves the alert invalid; the other acknowledges a real risk.
29. **Can marking False positive site-wide impact CI?** Yes; overly broad suppression can hide new flaws.
30. **Does an alert vanishing after scope edits mean fixed?** No; verify via regressions on the new artifact.
31. **Do two scanners flagging the same root cause need two tickets?** Not necessarily; deduplicate canonically while keeping both evidence trails.
32. **Can raw HTTP reports be uploaded as public artifacts?** Not safely; they risk leaking secrets.
33. **Can a completed scan missing critical routes PASS full scope?** No.
34. **Does SAST silence refute a verified Burp runtime finding?** No.
35. **What is required before closing `FIXED_VERIFIED`?** Code/config fix, passing expected/actual regressions, and healthy scan checks on the exact new artifact.
36. **What is the ultimate goal of triage?** An evidenced, context-accurate decision with clear ownership and safe data handling.

## 37. Checklist for Reviewing a Burp Finding Before Handoff

- [ ] Verified Burp edition/version, scan ID, timestamp, origin, scope, and artifact.
- [ ] Read issue type, original severity, confidence, and Advisory.
- [ ] Attached request/response/path-to-issue when provided; never fabricated evidence.
- [ ] Inspected `Host`, method, path, headers, auth, insertion point, and status/body.
- [ ] Used right identity/tenant/role with a valid ALLOW fixture.
- [ ] Included appropriate baseline, negative, and failure controls.
- [ ] Avoided confusing login redirects or all-401s with authZ/CORS/CSRF evidence.
- [ ] Checked that scanner crawled/audited critical operations and insertion points.
- [ ] Logged timeouts, WAF blocks, rate limits, and errors and assessed coverage impact.
- [ ] Every Repeater check had authorization, request caps, and side-effect limits.
- [ ] Never used real user data or destructive payloads to prove findings.
- [ ] Separated HTML text, attribute, JS/DOM, URL, SQL, and header contexts.
- [ ] Never auto-labeled reflection as XSS or 500 as SQLi.
- [ ] Classified cookies by purpose and auth/session sensitivity.
- [ ] Evaluated CORS in browser, origin, credential, and data-exposure context.
- [ ] Evaluated CSRF against browser auth mechanics and state transitions.
- [ ] Used authorized test canaries for SSRF; never hit out-of-scope internal targets.
- [ ] Checked URL allowlists and follow-redirect boundaries for open redirects.
- [ ] Tested BOLA via actor/object ownership oracles without guessing real user IDs.
- [ ] Paired with Semgrep/CodeQL source/config review when tracing root causes.
- [ ] Assigned canonical finding ID, contextual severity/impact, and owner.
- [ ] Scoped evidenced false positives strictly to relevant occurrences.
- [ ] Linked accepted risks to independent approvers, expiry, and compensating controls.
- [ ] Never altered severity or FP flags arbitrarily to turn CI gates green.
- [ ] Never closed issues as fixed merely because scope changes hid alerts.
- [ ] Verified regressions and deployment evidence before closing `FIXED_VERIFIED`.
- [ ] Separated scan health and coverage gates from finding policy gates.
- [ ] Prevented raw Burp requests, cookies, bearer tokens, or PII from leaking in uploads.
- [ ] Built summaries from allowlisted fields linking restricted evidence.
- [ ] Documented re-review triggers for framework, route, role, rule, or version changes.
- [ ] Owners monitor scheduled scan freshness and backlogs.
- [ ] Note: this lesson has not undergone STEP 6 academic Content QA and does not replace testing approval.

## 38. Official Documentation to Cross-Check

These **PortSwigger** resources help verify exact tab names, workflows, and conditions for your running **Burp Suite Professional / Burp Suite DAST** version:

- [Issues in Burp Suite desktop](https://portswigger.net/burp/documentation/desktop/running-scans/results/issues): Advisory, Request, Response, Path to issue, and issue actions.
- [Viewing scan results in Burp Suite DAST](https://portswigger.net/burp/documentation/dast/user-guide/work-with-scan-results/viewing-scan-results): Dashboard, Issues, Discovered URLs, Scan statistics.
- [Viewing issue details](https://portswigger.net/burp/documentation/dast/user-guide/work-with-scan-results/viewing-issues): issue/Advisory details and Timeline.
- [Best practices for managing false positives](https://portswigger.net/burp/documentation/dast/user-guide/working-with-scans/false-positives-best-practice): confidence and verifying issue classes.
- [Managing issues](https://portswigger.net/burp/documentation/dast/user-guide/work-with-scan-results/managing-issues): statuses, scope of application, and workflow effects.
- [Burp Repeater](https://portswigger.net/burp/documentation/desktop/tools/repeater): resending requests and comparing responses.
- [Audit settings](https://portswigger.net/burp/documentation/scanner/scan-configurations/audit-settings): speed/accuracy, insertion points, timeouts.
- [Viewing insertion points](https://portswigger.net/burp/documentation/desktop/running-scans/results/audit-items/insertion-points): skip reasons and coverage limits.
- [Crawl settings](https://portswigger.net/burp/documentation/scanner/scan-configurations/crawl-settings): authentication, crawl limits, and sessions.
- [Burp Scanner error reference](https://portswigger.net/burp/documentation/scanner/burp-scanner-error-reference): timeouts, failures, and skips.
- [Recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences): testing complex authenticated workflows.
- [Burp Suite DAST reports](https://portswigger.net/burp/documentation/dast/user-guide/reference/reports): report constraints and evidence.
- [API scanning requirements](https://portswigger.net/burp/documentation/scanner/api-scanning-reqs): supported API inputs and scope.

**Note:** Documentation evolves by version and edition. Whenever UI labels differ from this lesson, anchor on **verification intent and evidence semantics**, check your live release/instance, and never invent capabilities or entitlements.

**Conclusion:** Triaging automated Burp findings is not a binary "accept or delete alert" step. A trustworthy workflow is **confirm scan scope and health → read severity, confidence, Advisory, and request/response → verify actor, tenant, state, and security invariant → reproduce via safe controls → pinpoint root cause in source/config when needed → record evidenced decisions → fix and run regression tests on the right artifact**. Burp provides valuable DAST evidence; **Semgrep/CodeQL** add source analysis, while **ZAP/API/browser tests** cross-verify behavior. Only by cleanly separating **false positives, insufficient evidence, incomplete scans, and confirmed risk** can DevSecOps teams drive CI/CD gates without creating false confidence or exposing sensitive data.
