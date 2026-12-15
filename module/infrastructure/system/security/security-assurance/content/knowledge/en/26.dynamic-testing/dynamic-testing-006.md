# False positive results in Dynamic Testing

## 1. Why must false positive results be understood accurately?

**Dynamic Testing** observes an application while it is running: a tool sends requests to endpoints and monitors actual responses and behaviors for signs of security requirement violations. In web application security testing, this approach is commonly called **DAST (Dynamic Application Security Testing)**.

DAST is valuable because it inspects deployed applications, including routing, authentication, authorization, data handling, and certain runtime configurations. However, a tool sees only the behavior it observes and often infers from indirect signals. Consequently, **an alert does not automatically equate to a confirmed vulnerability**.

A **false positive** is a finding flagged by a tool as a security issue where, after evidence-backed verification, the condition causing that issue **does not exist within the tested scope**. Misclassification wastes engineering time fixing non-existent bugs, erodes trust in tooling, or leads teams to ignore genuine vulnerabilities as mere "noise."

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is building an evidence-based evaluation that a system satisfies security objectives: from risks, requirements, and security controls to testing, auditing, and finding remediation. A false positive conclusion must therefore be **reproducible, owned, and traceable**—never just clicking "Ignore" on a dashboard.

After this lesson, learners will be able to:

1. Distinguish false positives from true positives, inconclusive results, false negatives, and accepted risks.
2. Identify common causes of false alerts in DAST.
3. Design controlled verification workflows that minimize impact on target systems.
4. Document evidence and triage decisions suitable for review and audit.
5. Measure and reduce tool noise without creating blind spots for security assurance.

## 2. Concepts to distinguish

Suppose a DAST tool reports that an endpoint may be vulnerable to reflected XSS. At least four distinct situations exist: the input genuinely executes script; the input renders strictly as encoded text; information is insufficient to verify; or testing was blocked by login errors or environment constraints. Only the second situation—after verifying the output context—justifies concluding a false positive for that specific finding.

| Classification | Meaning | Appropriate handling |
|---|---|---|
| **True positive (TP)** | Reported issue is verified to exist | Assess risk, create ticket, remediate, and retest |
| **False positive (FP)** | Tool flagged an issue, yet verification proves the alert condition does not hold | Preserve evidence, record decision, add scoped exclusion if warranted |
| **Inconclusive** | Missing data, unmet test preconditions, or conflicting outcomes | Gather logs and run supplemental tests; never auto-close |
| **False negative (FN)** | Issue exists in reality, yet the tool failed to report it | Expand coverage, add test cases, tune rules |
| **Accepted risk** | Issue is real, yet an authorized owner accepts the residual risk | Record approval, compensating controls, expiry, and review terms |
| **Not applicable** | Rule or test does not apply to the target asset/scope | State policy, asset, and rationale for inapplicability |

**Key distinction:** false positive is a verdict on **finding validity**, whereas accepted risk is a decision on **how to treat a real risk**. The two states never substitute for each other. Likewise, "failed to exploit on one attempt" is insufficient to declare a false positive.

DAST tools may also report **potential vulnerability** or **needs review**. These are signals requiring investigation, neither final security verdicts nor proof of a false positive.

### False positive differs from "not yet exploited"

For example, a tool suspects SQL injection, yet a re-test hits **HTTP 403** from a WAF. That proves only that the specific probe was blocked along that path; it proves neither that the application uses parameterized queries nor that all dangerous variants are blocked. The right conclusion is *needs further verification in an authorized environment or via code/log inspection*, not automatically marking FP.

Similarly, if CSP blocks an XSS payload, that acts as an impact-mitigating control, not proof that data enters the DOM safely. Evaluate the underlying flaw, exploitability, and residual risk separately.

## 3. Why do dynamic testing tools produce false positives?

DAST often infers defects by comparing **request → response** pairs or runtime behavior diffs. Noisy signals can mislead detectors into misattributing causes:

| Cause category | Manifestation in results | What to verify |
|---|---|---|
| **Overbroad heuristic matching** | Input appears in HTML so the tool flags XSS | In what context does data render, is it contextually encoded, does it reach an executable sink? |
| **Latency and infrastructure jitter** | Payload request took longer, triggering timing-based SQLi suspicion | Latency distribution across multiple samples, system load, cache, backend, and query logs |
| **Dynamic responses** | Content, status, or size varies across scans | Sessions, A/B testing, nonces, timestamps, ads, pagination, non-deterministic data |
| **Broken authentication/session** | Tool failed to stay logged in yet inferred authorization defects | Cookies, tokens, roles, session expiry, login error pages, returned payloads |
| **Proxy, CDN, WAF, gateway** | Status codes, redirects, or headers do not directly reflect the backend app | Which layer generated the response; which controls apply on real traffic paths |
| **Scan config and environment mismatch** | Staging alert absent in prod; or wrong port/host scanned | Target environment, build, ingress, TLS termination, feature flags, config versions |
| **Crawler misidentifying endpoints** | Probing a static/mock URL and inferring a live API defect | Actual route, HTTP method, business state, content, and access permissions |
| **Context-blind rule definitions** | Flagging missing headers or cookie flags despite valid implementation constraints | Applicable policy, usage context, cookie/header scope, compensating protections |

A false positive is not necessarily a scanner bug. Sometimes it reflects limited observability, coarse rule heuristics, incomplete test data, or divergence between test setups and real user behavior.

## 4. The DAST finding triage cycle

Triage turns a raw scanner signal into a verifiable conclusion and appropriate action.

```mermaid
flowchart TD
    A["DAST generates finding"] --> B["Preserve original evidence and scan scope"]
    B --> C{"Valid login session, data, and reproducibility?"}
    C -->|No| D["Inconclusive: add context and tests"]
    D --> C
    C -->|Yes| E["Controlled re-test, check logs and behavior"]
    E --> F{"Does the security defect condition exist?"}
    F -->|Yes| G["True positive: assess risk, fix, and retest"]
    F -->|No, with proof| H["False positive: review and record decision"]
    F -->|Unclear| D
    G --> I["Track in CI / assurance report"]
    H --> I
```

Note: this diagram illustrates **technical verdicts**. A true positive can still proceed to an authorized accepted-risk decision, yet risk acceptance never converts a technical verdict into a false positive.

### Step 1 — Preserve original artifacts

Before re-testing, save at minimum:

- Finding ID, vulnerability class, rule ID, tool-assigned severity/certainty, detection timestamp.
- Scanner name and version, policy/config, crawl scope, and scan mode.
- Environment, hostname, build/commit, access path (via gateway or direct), test account role.
- HTTP method, URL/path/parameter, relevant requests and responses, response times, redirect chains if any.
- Supplemental evidence: screenshots, traces, app logs, proxy logs, correlation/request IDs, tickets, and job links.

**Protect data:** preserve only necessary fields; mask tokens, cookies, passwords, personal data, API keys, and customer records. When redacting, keep request structure, header/parameter names, and sufficient context to justify the conclusion.

### Step 2 — Identify preconditions

Ask: what conditions **must hold** for the rule's issue to occur? Examples:

- **XSS:** attacker-controlled data must land in an executable context or reach a dangerous DOM sink.
- **SQL injection:** input must alter query syntax/structure, not merely slow responses or trigger generic errors.
- **Broken access control:** an unauthorized user must access another owner's/role's data or actions.
- **CSRF:** requires browser-auto-attached credentials, missing anti-forgery controls, and a sensitive action.
- **Security header/config:** evaluate HTTP responses on real access paths against applicable security policy.

If the scanner lacked prerequisites (e.g., lacked two roles or valid stateful fixtures), classify the result as **inconclusive**.

### Step 3 — Reproduce in an authorized environment

Test using authorized test accounts and non-sensitive data on the exact build and config that produced the finding. Prefer **isolated staging** matching production security configs. For state-mutating APIs, use synthetic resources and reversible actions; avoid payload loops that degrade the service.

Before comparing diffs, confirm the session is valid, the role is right, data state matches, reverse proxy/WAF rules behave as expected, and requests truly hit the target endpoint. Log both successful and failed attempts rather than keeping only trials supporting the initial hunch.

### Step 4 — Compare against control requests

Run paired trials using identical method, endpoint, user, and data state:

1. **Baseline:** valid input carrying no rule trigger.
2. **Test case:** the input that triggered the finding, holding all else equal.
3. **Negative control:** another benign input checking for natural response variance.
4. **Repeat:** repeat enough times to rule out random jitter when needed and permitted.

The goal is proving **a security-caused difference**, not cache, session, data, or network jitter. For timing rules, small samples under uncontrolled load rarely suffice.

### Step 5 — Correlate application-layer behavior

Where feasible, collaborate with developers/SRE/AppSec to inspect processing logs, backend errors, parameterized queries, authorization decisions, DOM rendering, proxy configs, and security control execution. Dynamic testing remains runtime observation; consulting code or logs **strengthens evidence** without turning it into a different test.

Distinguish responses returned by the app from those generated by a WAF/CDN. Never use tool failures, `429`s, timeouts, or login redirects to claim the application is clean.

### Step 6 — Decide and assign accountability

The reviewer records **TP / FP / Inconclusive / Not applicable** with confidence level and validity scope. Residual-risk acceptance follows a separate approval workflow. High-impact findings require independent review per team policy.

Never close a finding solely because "could not reproduce," "blocked by WAF," "one test saw no error," or "dev team thinks it's safe."

## 5. Example 1 — Reflected XSS alert due to harmless string reflection

**Scenario:** a tool sends HTML-like characters in a search parameter, sees the string reflected in the response, and flags `Potential reflected XSS`.

Illustrative test request:

```http
GET /search?q=%3Cprobe-541%3E HTTP/1.1
Host: staging.example.test
Accept: text/html
```

HTML snippet returned by the app:

```html
<p>Search results for: &lt;probe-541&gt;</p>
```

Here, `<` and `>` from input were converted into HTML entities inside a **plain text context**. Reflection alone does not prove script execution. If inspection confirms the value renders strictly as text, no route leads to a dangerous DOM sink, and the XSS rule triggered purely on "reflection," there is basis for a **false positive for this finding within verified scope**.

**Checks required before confirming FP:**

- Inspect the **render context**: HTML text nodes, HTML attributes, JavaScript strings, URLs, and CSS each require different encoding rules. HTML encoding in one spot does not protect all contexts.
- Inspect the **final DOM** after client-side JavaScript runs. Payloads may be read back and passed into `innerHTML`, `document.write`, or other sinks; safe initial HTML does not guarantee safe runtime DOM.
- Check related views, user states, and stored records if stored XSS is implicated; conclusions apply strictly to tested paths.
- Archive sanitized requests/responses, screenshots or DOM snapshots, build versions, and why script execution cannot occur.

**Counterexample:** if data lands inside an inline `<script>` in a way that can break out of a JS string or flow into an unsafe HTML parser, "looks encoded" is insufficient. Verify the exact context and data flow.

## 6. Example 2 — Suspected SQL injection from slow responses

**Scenario:** a timing rule flags `Possible SQL injection` because a probe request took ~4 seconds while the initial baseline took 200 ms. A common fallacy is assuming every timing delta reflects SQL manipulation.

Alternative causes include cache misses, cold starts, legitimately slow queries on specific data, database contention, rate limiting, and network/proxy latency.

A sound verification sequence should:

1. Use the same account and data state across baseline, test case, and negative control.
2. Record multiple timing samples, interleaving request order to reduce time and cache bias.
3. Compare latency distributions rather than a single pair of numbers.
4. Correlate request IDs with query logs, timeouts, and resource health.
5. Where authorized and in scope, confirm the data path uses parameterized queries.

**Illustrative conclusion:** if every input group shows similar spikes matching cache misses or load bursts in logs, and no input alters SQL structure on the flagged path, there is basis to dismiss **the specific timing-based alert**. Do not extrapolate that the entire endpoint is immune to SQL injection; other variants or parameters may remain untested.

Conversely, if timing variance simply fails to reproduce due to an unstable test environment, mark it **inconclusive**.

## 7. Example 3 — Authorization alert from misreading HTTP 200

**Scenario:** the tool calls `GET /api/orders/816` using account B with an order ID owned by account A, receives HTTP `200`, and infers broken access control. Inspecting the response body shows only:

```json
{
  "orders": []
}
```

Status `200` alone does not prove A's order data leaked. Test with at least two accounts holding distinct data, verify ownership and IDs for each order, and compare owner vs. non-owner responses.

If account B receives strictly an empty list, sees zero sensitive fields, cannot perform A's actions, and this holds on the exact endpoint/build, the **unauthorized data disclosure** claim based solely on HTTP 200 may be FP. However:

- Returning `200` instead of `403`/`404` may still violate API contracts, observability, or design guidelines; log that separately if policy requires.
- Confirm the empty response was not caused by a dropped session, missing fixture data, or caching.
- Test related operation variants (read/update/delete) in scope. Never generalize one request's FP verdict across the entire authorization model.

For authorization flaws, **returned content and state effects** outweigh a single status code.

## 8. What evidence suffices to conclude false positive?

A solid FP record lets another reviewer understand preconditions, reproduce cleanly, and recognize when to reopen.

| Record element | Required contents |
|---|---|
| Identifier | Finding ID, rule, scanner name, version, run date |
| Scope | Service, endpoint, HTTP method, parameter, environment, build/commit, role |
| Scanner hypothesis | Defect the tool claimed and the signal it relied on |
| Verification method | Baseline, test case, controls, reproduction steps, trial count where relevant |
| Evidence | Sanitized request/response, DOM/logs/traces, or relevant config artifacts |
| Technical rationale | Why the defect condition **does not exist** in tested scope; assumptions and limits |
| Decision | TP/FP/inconclusive, reviewer, and approver if required by policy |
| Tracking | Ticket, re-scan link, suppression scope, review deadline, reopen triggers |

Abbreviated triage record example:

```yaml
finding_id: DAST-DEMO-042
rule: potential-reflected-xss
status: false_positive
scope:
  environment: staging
  build: example-commit-abc123
  endpoint: "GET /search?q=..."
  role: anonymous
observed:
  - "Test string renders as HTML-encoded text"
  - "No path found from parameter q to an executable DOM sink in tested flow"
evidence:
  - "request-response-redacted"
  - "dom-verification"
decision:
  reason: "XSS execution conditions unmet in tested context"
  reviewer: "AppSec reviewer"
  review_on_change: "When template, frontend renderer, or ruleset changes"
```

This is an **illustrative example**, not a real system scan. Real records should reference appropriately access-controlled artifacts/tickets instead of embedding full cookies, tokens, or user data.

### Precision of proof

Phrase FP conclusions **conditionally with clear scope bounds**, e.g.: "Finding DAST-DEMO-042 is a false positive on build abc123, route `GET /search`, parameter `q` in the verified HTML text context; other pages and sinks remain unassessed."

This phrasing holds far greater audit value than "XSS does not exist" because it honestly reflects what testing actually observed.

## 9. Managing false positives in workflows and CI/CD

DAST commonly runs on schedules, pre-release, or inside CI pipelines. Unmanaged recurring FPs cause "alert fatigue." Conversely, disabling whole rules or excluding URL groups blinds pipelines to newly introduced flaws.

Handling principles:

1. **Triage before suppressing:** never suppress merely because a rule is noisy; require evidence and an owner.
2. **Narrow scope:** where tools permit, bind suppressions to finding/rule + endpoint/parameter + environment or specific fingerprint; avoid disabling entire categories.
3. **Attach expiry or review triggers:** edits to code, routes, permissions, templates, scanner/ruleset versions, or reverse proxies can invalidate prior verdicts.
4. **Preserve decision provenance:** link tickets, builds, and triage evidence; keep *dismissed as FP* separate from *risk accepted*.
5. **Keep quality gates honest:** scanner errors, incomplete scope, or failed logins need distinct states—never display as "0 findings."

Example policy: new High+ findings cannot be auto-ignored; confirmed TPs follow SLA remediation or risk-acceptance governance; confirmed FPs store evidence and narrow suppressions. Exact severities, SLAs, and approvers follow organizational policy rather than universal defaults.

### Triggers to reopen an FP

- Endpoint, parameter, frontend template, or data flow changed.
- Newer scanner or ruleset version adds deeper analysis.
- WAF/CDN/CSP, authentication, or authorization configs changed.
- Fresh signals emerge from pentests, incidents, logs, bug bounty, or independent tests.
- Production behavior diverges from assumptions used during triage.

Never let an FP verdict become a "permanent exemption" regardless of code and context evolution.

## 10. Measuring DAST result quality

Counting total alerts is insufficient. Two scans with identical alert counts can differ drastically in confidence, coverage, and triage status.

Over **verified** findings, teams can track:

\[
\text{FP rate among classified findings}
=\frac{FP}{TP+FP}\times100\%
\]

\[
\text{Precision of classified alerts}
=\frac{TP}{TP+FP}
\]

Illustrative example: 40 classified findings comprising 30 TP and 10 FP. The FP share is 25%; precision is 75%. If 20 findings remain *inconclusive*, keep them out of the denominator rather than forcing them into classified counts; report inconclusive totals separately.

In classification statistics, **false positive rate (FPR)** is defined differently:

\[
\mathrm{FPR}=\frac{FP}{FP+TN}
\]

`TN` represents truly non-vulnerable cases not flagged by the scanner. In real DAST runs, total true negatives are hard to enumerate, so never mislabel `FP/(TP+FP)` as statistical FPR. Name KPIs accurately, e.g., "share of verified alerts classified as FP."

Companion metrics to track:

| Metric | Purpose | Caveat |
|---|---|---|
| TP/FP ratio in triaged set | Gauges alert usefulness | Skewed if only High or easy alerts are triaged |
| Inconclusive count | Surfaces context and data gaps | Never force into TP or FP to tidy dashboards |
| Median time to triage | Measures decision speed | Segment by priority and complexity |
| Reopened FP count | Flags stale verdicts or overly broad suppressions | Track reasons for reopening |
| Scan coverage | Endpoints, roles, API flows, and business states tested | Low alerts from shallow scans do not equal quality |
| Findings with complete evidence | Audits assurance traceability | Watch access controls and data redaction |

A practical improvement is maintaining a **regression suite** of verified TP and FP cases. After upgrading tools or rulesets, run it in an authorized lab to measure whether precision improved or regressed.

## 11. Hands-on exercise: verifying a data reflection alert

**Context:** DAST scanned a test app and flagged reflected XSS on `GET /search?q=...` after spotting `q`'s value in the response. Learners receive a finding containing the request, response, rule ID, scan timestamp, test account, and environment.

Tasks:

1. State the tool's hypothesis and the preconditions required for XSS execution.
2. Identify exactly where input appears in HTML and in the DOM after JavaScript executes.
3. Compare responses for normal input, HTML-like characters, and a neutral control input.
4. Verify route, session, build, and fixture data; archive redacted requests/responses.
5. Issue one of **TP, FP, or inconclusive** backed by evidence and validity scope.
6. Recommend pipeline/dashboard handling: code fix, extra tests, or narrow suppression with explicit re-review triggers.

**Passing criteria:** reasoning ties directly to concrete execution conditions; avoids mechanical presence/absence checks; conclusions are re-testable; artifacts leak zero secrets; and inconclusive results never get labeled "safe."

### Self-check scenarios

| Observation | Sensible initial status | Why? |
|---|---|---|
| Input renders in text node as HTML entities; runtime DOM has no dangerous sink in tested flow | Confirmable as FP after review | Execution conditions for XSS absent on verified path |
| Suspected injection blocked by WAF; no app-side logs | Inconclusive | Proves payload was blocked, not that app data path is safe |
| User B downloads User A's real order contents | TP | Proven unauthorized privilege/data access |
| One request took 5s, subsequent ones 200ms under fluctuating load | Inconclusive | Lacks controlled comparisons to isolate latency cause |
| Proven vulnerability, yet product owner approves deployment with sign-off | TP + accepted risk | Risk-governance decision does not alter technical defect |

## 12. Common mistakes and how to avoid them

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating hard-to-exploit alerts as FP | Real vulnerabilities closed wrongly | Separate defect presence from exploitability/impact |
| Clicking "Ignore" on someone's verbal assurance | Loss of evidence and accountability | Mandate rationale, proof, and named reviewer |
| Concluding from a single request | Skewed by caches, load, or sessions | Use control pairs and repeat trials when needed |
| Conflating WAF behavior with app logic | False confidence in backend validation | Cross-check logs, proxies, and compensating assumptions |
| Using one account for authorization tests | Fails to reproduce privilege boundaries | Provision distinct test accounts, roles, and fixtures |
| Suppressing entire rules/categories to cut noise | Masks future real flaws elsewhere | Use narrow, expiring suppressions with change triggers |
| Pasting real tokens/data into tickets | Data leaks via issue trackers | Redact data, use synthetic accounts, restrict access |
| Reporting failed scans as "0 findings" | Distorted assurance posture | Track run errors, coverage, and session health |

## 13. Summary

In **Dynamic Testing**, a false positive is a **technical verdict requiring proof** for a specific finding and scope. Moving from raw alert to reliable decision demands preserving original inputs, controlled reproduction, checking defect conditions, correlating logs/context, and recording accountable reviewers.

A sound security assurance program never chases zero alerts through arbitrary ignores or broad suppressions. Instead, it separates genuine vulnerabilities, false alarms, and inconclusive gaps—reducing wasted triage effort while preserving detection and remediation rigor across development and operations.
