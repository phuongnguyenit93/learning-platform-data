# Selecting Active Scan Policies and Controlling Impact

A DevSecOps team wants to add **OWASP ZAP** to a DAST pipeline for a Spring Boot application. Having staging and test accounts ready, the team decides to "enable all active scan rules, set maximum attack strength, and let the scanner run to completion." Within minutes, the application creates thousands of fake order records, sends numerous emails through an unmocked integration, and clogs the report-export processing queue. The scanner may not have even found a critical vulnerability, yet **the test itself caused unintended impact**.

The right response is not abandoning DAST. Instead, you must **design a risk-based active scan policy**: selecting check types, HTTP methods, routes, users/roles, data states, rule strengths and thresholds, request budgets, rates, durations, stop conditions, and incident-response steps. A sound policy also states **what must not be scanned** and specifies alternative techniques for risky business flows.

The lesson **"Selecting Active Scan Policies and Controlling Impact"** belongs to the **DAST with ZAP** chapter of module **DEVSECOPS_SAST_DAST**. The module's goals are **distinguishing SAST from DAST**, identifying weaknesses in **source code and running applications**, practicing **Semgrep, CodeQL, and ZAP**, and integrating checks into **CI/CD**. In this lesson, ZAP is the DAST tool issuing requests to the application; SAST and integration testing provide complementary insight without replacing impact controls.

> **Mandatory principle:** Active scans can create or modify data, send high request volumes, and trigger unintended functionality. Run them only against **authorized targets and actions**, with synthetic data, minimal scope, explicit budgets, active monitoring, and emergency stops. **Lowering attack strength does not automatically ensure safety**; rules and endpoints must still be evaluated for side effects.

This document presents operations and configuration snippets for reference only and executes no live scans. UI option labels, scan policies, Automation Framework fields, rule IDs, and flags vary across **ZAP versions, add-ons, installation modes, and scan modes**; consult documentation for your exact version and verify effective configuration before running in a live environment.

## Learning Objectives

After this lesson, you can:

1. Distinguish **passive scan, active scan, spider/discovery, API import, and manual API tests**, along with the assurance boundaries of each.
2. Define **testing authorization**, target allowlists, owners, scan windows, and prohibitions for staging vs. production.
3. Classify operations by **side effects**, idempotency, authentication, tenancy, sensitive data, and external dependencies.
4. Select a ZAP **active scan policy** covering rule groups, enabled status, thresholds, attack strengths, and parameters while understanding their limits.
5. Design **contexts, scope, excludes, users, sessions, and CSRF handling**, verifying the scanner actually reaches intended endpoints.
6. Estimate **request budgets, concurrency, delays, timeouts, and scan durations**, and understand why they are not hard safety caps without independent enforcement.
7. Provision an ephemeral test environment with **synthetic data, fake payment/email/queue integrations, resource quotas, cleanup**, and a stop switch.
8. Roll out scans in **impact-escalating phases** instead of jumping straight to the "strongest" configuration.
9. Interpret ZAP alerts by **risk/confidence and request/response evidence**, separating false positives from insufficiently tested areas.
10. Integrate active scanning into **CI/CD** with integrity gates, side-effect monitoring, report provenance, and fail-closed behavior on incomplete scans.
11. Use **Semgrep/CodeQL SAST, API regression tests, and manual testing** to cover areas ZAP cannot or should not scan automatically.
12. Author policies/runbooks and validate them offline with unit tests before granting real scanner execution permissions.

## 1. What Is Active Scan and Why Is It Uniquely Risky?

**DAST** sends requests to a running system to observe how the live application behaves. In ZAP, **active scanning** probes input/request variations to detect weakness classes that passive inspection of normal responses rarely reveals.

Key distinctions:

- Passive scan primarily **observes requests/responses passing through ZAP**, needing no input tampering for passive rules themselves. However, **generating traffic for passive scan** (via spider, script, or browser) can still mutate state.
- Active scan **sends additional probing requests** to the target, mutating parameters, paths, headers, bodies, or other inputs depending on enabled rules and mode.
- Spider/AJAX spider and API import handle **path discovery/collection**, not active testing; automated discovery can also impact poorly designed apps or unsafe GETs.
- Manual/API regression tests backed by a **business oracle** verify object ownership/state better than generic scanners, yet require their own scope and safeguards.

### 1.1. Comparison Table

| Activity | What the Tool Does | Risks to Consider | Value |
| --- | --- | --- | --- |
| Passive scan on existing traffic | Reads available HTTP data | Capturing cookies/PII in logs, traffic generation | Headers, cookie flags, and initial signals |
| Traditional spider | Follows links/URLs | GET triggering writes, logout, high traffic | Discovering reachable URLs |
| AJAX spider/browser crawl | Drives UI and scripts | Clicks triggering POSTs/side effects, browser state | Dynamic pages and client-rendered routes |
| OpenAPI import | Reads operation definitions | Definitions do not guarantee endpoints are reachable | Building an API inventory |
| Active scan | Sends probe requests per policy | State changes, overload, external integrations | Finding bugs via runtime responses |
| Targeted API test | Tests defined operation/role/object | Depends on test data and state | Oracle-backed Authz/BOLA/business rules |

### 1.2. "Passive-Only" Does Not Mean the Whole Job Sends Zero Requests

A ZAP baseline job can crawl pages and then apply passive rules. Focusing solely on "passive rules don't attack" makes operators overlook the **impact of traffic generation**. Before running any job, check whether the workflow:

- Uses a spider/AJAX spider or browser script.
- Issues requests automatically during API import.
- Calls login/logout and creates sessions via auth scripts.
- Invokes POST/PUT/PATCH/DELETE via hooks/checks.
- Hits non-standard HTTP methods or side-effect GETs.
- Follows redirects to out-of-scope domains.

**Safety policy must govern the entire traffic-generation pipeline**, not merely active scan rules.

## 2. SAST and DAST Play Different Roles in Controlling Impact

A SAST rule can warn about concatenating input into a SQL query or passing a user-supplied URL to an HTTP client. It **needs zero requests to a running service** to spot that pattern. Conversely, ZAP inspects live behavior, needing data and requests to exercise runtime paths.

| Question | SAST (Semgrep/CodeQL) | DAST (ZAP) |
| --- | --- | --- |
| Unsafe SQL construction? | Analyzes source/sink when rules/queries support | Can probe at runtime if endpoint is safe to test |
| Live HTTP session cookie missing flags? | Inferred only from source/config | Observes actual response through proxy |
| SSRF via outbound request? | Finds source→outbound sink and config | Controlled probing risks outbound side effects |
| Cross-tenant BOLA? | Guard patterns/structural review with limits | Cannot infer object ownership without an oracle |
| Payment double-charge? | Logic review possible | **Never probe arbitrarily**; use integration mocks/manual oracle |
| Hardcoded credentials? | Secrets/SAST scanning fits well | Not a primary active DAST goal |
| Gateway/WAF configuration? | Code/config review | Observes real behavior in matching staging topology |

Never demand "ZAP must find every bug SAST finds" or "CodeQL completely replaces runtime tests." Whenever ZAP cannot safely active-scan an operation due to impact risk, use **unit/integration/SAST/manual reviews** to close the gap.

## 3. Start from Authorization Boundaries, Not the Start Scan Button

Every scan requires an explicit **authorization record**:

- Who owns the target and consents to testing?
- Which hostnames, schemes, ports, environments, and paths are in scope?
- Are proxies/CDNs, internal services, or third-party hosts hit via redirects?
- Which scan types are permitted: passive, spider, specific active rule groups?
- Which accounts/roles/tenants may be used?
- On which endpoints is creating/modifying/deleting synthetic data authorized?
- What are the scan window, request budget, and on-call incident owner?
- Which endpoints, integrations, and data are strictly off-limits?
- Who can stop the scan, and is stopping done in ZAP or at the network layer?
- How are artifacts and traffic logs stored, redacted, and expired?

### 3.1. Example Authorization Record (Internal Description)

```yaml
# Illustrative governance record; NOT a ZAP configuration.
authorization:
  ticket: "DAST-TRAINING-028"
  approved_by: "service-owner-and-appsec"
  environment: "isolated-staging"
  allowed_hosts: ["staging.example.test"]
  allowed_networks: ["test-only-network"]
  allowed_roles: ["buyer-a-test", "buyer-b-test"]
  permitted_modes: ["passive", "targeted-active-approved"]
  explicitly_prohibited:
    - "production-hosts"
    - "real-payment"
    - "bulk-delete"
    - "real-email-or-webhook-delivery"
    - "cross-tenant-data-not-in-fixtures"
  time_window: "approved-maintenance-window"
  on_call_owner: "staging-service-owner"
  maximum_observed_requests: "set-approved-numeric-budget"
  stop_conditions: "see-dedicated-runbook"
  cleanup_policy: "lease-ttl-and-reconciliation"
```

A PR file containing `approved_by: ...` **does not prove testing authorization**. Approval must come from a trusted governance source. Synthetic hosts/data in examples **do not designate any real site to scan**.

### 3.2. Distinguishing Authorized Environments from Production

**Prefer an isolated staging environment** matching production where needed while isolating data and integrations. Simply because an organization owns production does not authorize pointing scanners at every production endpoint. Testing production, if genuinely required, demands stricter scope, approvals, bounded checks, and incident plans.

## 4. Threat Model of Active Scanning Itself

Not only does the application pose risks; **the scanner can also become an accidental source of harm**:

1. **State mutation:** Creating, modifying, closing, canceling, or deleting records.
2. **Financial side effect:** Triggering payments, refunds, or billing hooks.
3. **Messaging side effect:** Sending emails, SMS, notifications, or webhooks.
4. **Async fan-out:** Spawning queue jobs, exports, image processing, or callbacks.
5. **Resource exhaustion:** High request volumes, CPU, DB connections, disk/log growth.
6. **Security controls triggered:** Account lockouts, rate limits, anti-bot blocks, WAF rules.
7. **Authentication/session disruption:** Token expiry, repeated logouts, invalid CSRF states.
8. **Cross-tenant contamination:** Scanner running under accounts lacking isolated data fixtures.
9. **External network exposure:** Requests sent to third parties or Internet callbacks.
10. **Sensitive report capture:** HTTP bodies/tokens/PII recorded into HAR/reports.
11. **Residual test assets:** Lingering containers, queue messages, temporary credentials.
12. **Misleading security gate:** Canceled tool leaving an empty report read as zero bugs.

### 4.1. Separating Likelihood from Impact

An endpoint with low side-effect risk in staging is not safe in production. Likewise, a request affecting only fake staging email can still cause an **availability impact** if it generates 100,000 messages. Evaluate the **worst plausible impact**, not merely "this payload looks harmless."

## 5. Classifying Operations Before Creating a Scan Policy

From OpenAPI specs, route maps, source reviews, and staging logs, build an **operation inventory**.

| Class | Characteristics | Recommended Default Policy |
| --- | --- | --- |
| **READ-PURE** | Read-only GET/HEAD verified to produce zero side effects | Can consider bounded active tests |
| **READ-STATEFUL** | GET triggering exports, mark-as-read, or cache writes | Passive/targeted tests only after review |
| **WRITE-REVERSIBLE** | POST/PUT/PATCH creating/editing rollback-capable fixtures | Requires sandbox, snapshot/cleanup, restricted rules |
| **WRITE-IRREVERSIBLE** | Payments/refunds/external email/bulk delete | **No active auto-scan** without mocks and approval |
| **PRIVILEGED** | Admin/support/tenant management | Separate authorized scope/role; never use admin tokens casually |
| **RESOURCE-HEAVY** | Expensive uploads/compute/exports/searches | Strict request/time budgets; possibly manual-only |
| **EXTERNAL-CALLBACK** | URL fetches, webhooks, integrations | Fake/mock outbound; egress isolation, no open Internet |
| **UNKNOWN** | Unclear side effects or owner | **Default deny** for active scan |

**HTTP method is not proof of side effects.** A GET can delete data due to a design bug; a POST can be a read-only query. Verify business semantics, background effects, and redirects.

### 5.1. Example with `orders-api`

| Operation | Role | State Effect | Proposed Active Policy |
| --- | --- | --- | --- |
| `GET /api/health` | public | Read-only | Low-impact passive/targeted |
| `GET /api/orders/{id}` | buyer | Read, requires owner check | Targeted auth/oracle test; limited active if approved |
| `GET /api/orders/search` | buyer | Search/DB load | Bounded parameter tests, strict request quota |
| `POST /api/orders` | buyer | Create | Exclude automated fuzzing; mock/snapshot and dedicated test |
| `PATCH /api/orders/{id}` | buyer | State transition | Dedicated integration test, no free-form scanning |
| `POST /api/payments/charge` | privileged | Financial | **Excluded** unless fake gateway exists |
| `POST /api/exports` | support | Async fan-out | Exclude active auto-scan; fake queue regression |
| `DELETE /api/admin/users/{id}` | admin | Destructive | **Denied** |
| `POST /api/webhooks/test` | admin | External delivery | Fake outbound only, usually excluded |
| `GET /api/reports/heavy` | support | CPU/DB expensive | Requires rate/cost-specific approval |

This matrix is **illustrative**, not advice for a real business. If implementation differs, classification changes too.

### 5.2. "Exclude Active" Does Not Mean "Do Not Test Security"

An operation barred from active scan can still be tested via:

- SAST source-to-sink and rule reviews.
- Unit/integration tests with mocks.
- Small numbers of human-approved API test cases.
- Authz checks on test accounts.
- Security configuration reviews.
- Sanitized request replays in a sandbox.
- Scoped manual penetration tests in dedicated windows.

Report **coverage limitations and alternative tests**, never marking "not vulnerable" simply because it was excluded.

## 6. Which Configuration Layers Form an Active Scan Policy?

A **ZAP active scan policy** typically governs enabled scanners/rules, thresholds, and strengths depending on version. Yet overall safety also depends on **contexts, URL scope, users, timeouts, concurrency, scan orchestration, and environment** outside the policy object.

| Layer | Decision | Common Mistake |
| --- | --- | --- |
| Target scope | Which hosts/paths/operations can receive requests | Overly broad regexes, following cross-host redirects |
| Context | URLs, auth methods, session management | Accidentally scanning unauthenticated surfaces |
| Scan policy | Enabled active rule groups and IDs | Enabling everything for "100% coverage" |
| Alert threshold | Rule alert sensitivity/criteria | Thinking High threshold makes requests safer |
| Attack strength | Probe intensity/variant count per rule | Thinking Low guarantees zero writes |
| Input vectors | Which params/query/body/headers/cookies/paths are probed | Fuzzing tokens, correlation IDs, or CSRF wrongly |
| Users and roles | Principal/tenant scan identity | Using an admin user to scan the whole app |
| Concurrency/delay | Parallel requests and pauses | Spiking traffic or saturating the DB |
| Duration/limits | Max duration/rule budgets/alert caps | Relying on soft caps without monitoring |
| Monitoring | Request rates, 5xx, CPU, state changes | Missing overload until too late |
| Completion | Scan/report status and reached scope | Tool timed out yet gate marks PASS |
| Cleanup | Data, tokens, ZAP processes, namespaces | Test resources lingering indefinitely |

**Do not put everything in one YAML file and trust the scanner to enforce it all.** Some caps are handled by ZAP directly; others require **proxy/network quotas, CI schedulers, application controls, and reconcilers**.

## 7. Selecting Active Rule Groups Based on Application Risk

Before enabling an active rule, administrators should read **rule documentation** and establish:

- Which weakness does the rule test? Is there a relevant CWE/OWASP mapping?
- What requests does it send and which inputs does it mutate?
- Could any probe variations mutate business state?
- Does the rule contact auxiliary network endpoints, injection helpers, or callbacks?
- Can it be restricted to **allowlisted operations**?
- Does it need a test account with write privileges?
- What are expected false positives/false negatives?
- Can it be verified with **positive/negative controls** in a lab?
- Does it overlap with SAST or other API tests?
- Roughly how many requests will it issue given the target's shape?
- Is the rule supported in the running ZAP version/add-ons?

### 7.1. Risk Categories Requiring Different Judgment

| Check | Value | Operational Risk | How to Choose |
| --- | --- | --- | --- |
| Reflected input handling | Runtime injection/XSS signals | High request count, odd strings written to state | Bounded read-only endpoints, passive + targeted |
| SQL injection behavior | Signals of unsafe query handling | DB load, query side effects depending on endpoint | Prefer source analysis, staging isolation, strict policy |
| Path traversal | Out-of-scope file access | May return sensitive responses | Synthetic/file sandbox only, avoid prod |
| SSRF-related probes | Outbound request behavior | Callbacks, external fetches/egress | Egress deny + mock destination, usually specialized tests |
| Authentication/session tests | Cookie/auth responses | Login storms, lockouts, token leakage | Dedicated auth tests, quotas, fake identities |
| HTTP misconfiguration | Headers/cache/CORS | Passive observation often suffices | Prefer passive first |
| Deserialization/complex parsing | Runtime error/danger signals | Crashes, resource spikes, unsafe object handling | Lab-specific bounded tests or SAST/manual |
| State-changing routes | Any rule on POST/PATCH/DELETE | Business mutation even from benign payloads | Exclude by default, dedicated test plan |

These items are **risk classes**, not official ZAP rule names. Never fabricate rule IDs. Pull actual IDs and documentation from your installed add-ons before approving active tests.

### 7.2. "Enable Everything" Is Not Proof of High Coverage

A rule merely enabled when:

- The URL is unreachable.
- The scanner hits only login redirects.
- The parameter is excluded.
- The input vector is absent.
- The scan times out before reaching that rule.
- Side-effect guards block requests.
- The app feature is disabled in staging.

provides zero evidence that the bug class was checked. **Rule enabled ≠ rule executed successfully ≠ vulnerability absent.**

## 8. Attack Strength and Alert Threshold: Two Knobs with Different Purposes

In ZAP, certain active rules are governed by **Attack Strength** and **Alert Threshold**. Exact semantics vary by rule/version; never treat either setting as a safeguard replacing **sandboxes and operation classification**.

- **Attack strength** typically adjusts probe breadth/intensity; higher settings can increase request variants, runtime, and side effects.
- **Alert threshold** tunes the rule's alert-raising criteria, affecting precision/noise. Higher thresholds **do not make requests safer**.

| Adjustment | Can Affect | Must Not Assume |
| --- | --- | --- |
| Higher Attack Strength | Request variants, duration | Every rule scales linearly by fixed ratio |
| Lower Attack Strength | Fewer variants | POST or stateful GET becomes safe |
| Higher Alert Threshold | Fewer alerts per rule | Fewer requests or zero business triggers |
| Lower Alert Threshold | Higher sensitivity, more suspects | Every suspect is a real vulnerability |
| Disable rule | That rule does not run | Other rules cause no side effects |
| Enable rule | Rule may execute | Rule completed and tested all cases |
| Use default policy | Tool baseline | Suitable for every app and testing permission |

Level names and defaults differ by ZAP version, add-on, and rule. Never assume an enum or "High" carries identical semantics across versions.

### 8.1. Process for Choosing Strength

1. Select **reviewed read-only operations** first.
2. Start with a rule subset whose mechanics are understood.
3. Use conservative strength in an ephemeral environment with synthetic data.
4. Measure requests, throughput, p95 latency, 5xx errors, queue growth, and state diffs.
5. Increase only one parameter at a time after gathering evidence and approval.
6. If a rule's impact is hard to bound, switch to scoped **manual/integration tests**.
7. Weigh true-positive gains against cost and side effects.
8. Never raise alert thresholds/severities un-governed just to turn gates green.

### 8.2. Example Measuring the Difference

Across the same 5 GET endpoints in hypothetical staging:

- Policy A sends 350 requests, confirming 2 real findings.
- Policy B sends 1,600 requests, confirming 1 additional real finding.
- Policy B also triggers a 5xx spike and DB connection saturation.

You cannot declare B better simply for finding one extra issue; if B breaches **stop conditions**, it is an **unauthorized approach**. These numbers are illustrative, not official ZAP benchmarks.

## 9. Context, Scope, Excludes, and Controls Outside ZAP

A ZAP **Context** groups URLs and can store authentication/session/user settings. Yet an accurate context **does not automatically create** strong method, tenant, side-effect, or outbound network boundaries.

### 9.1. Mandatory Questions

- Is only `https://staging.example.test` allowed, or multiple hosts?
- Are redirects to SSO, CDNs, or third parties permitted to be followed?
- Could include/exclude regexes accidentally match unintended hostnames?
- Do `GET` and `POST` on the same path have different policies?
- Do any GET URLs actually create exports/reports?
- Are cookies and tokens selected as input vectors?
- Are there WebSocket/GraphQL operations missing from the scan plan?
- Are static assets linking externally?
- Do query URLs cause the scanner to generate infinite URLs?
- Does the network/gateway block **all hosts outside the allowlist** independently of the scanner?

### 9.2. Operation Allowlist Example

| Operation | In Target Scope | Active Scan | Reason |
| --- | --- | --- | --- |
| `GET /api/products` | Yes | Bounded | Read-only and cost-bounded |
| `GET /api/orders/{id}` | Yes | A/B fixtures only | Ownership, data sensitivity |
| `POST /api/orders` | Integration only | **No generic active** | Creates orders |
| `POST /api/payments/charge` | No | No | Financial side effect |
| `DELETE /api/admin/users/{id}` | No | No | Destructive |
| `GET /reports/heavy` | Yes if approved | Usually no | CPU/DB expensive |
| `GET /logout` | No active | No | Mutates session state |

**URL regex is not a method-aware policy.** If your ZAP version/scan mode lacks required method-level constraints, enforce a reverse-proxy allowlist or **skip generic active scanning** on that surface.

### 9.3. Preventing Faulty Scope Regexes

Never match hosts with `url.includes("example.test")`: a hostname containing that substring need not be authorized.

- Parse scheme/host/port and enforce canonical exact hostname matches.
- Specify explicit path prefixes.
- Test positive/negative URLs beforehand.
- Check encoded slashes, redirects, and host aliases.
- Block outbound traffic at the network layer.
- Log gateway-blocked requests to refine policies.
- Any out-of-scope host must be **denied**, not merely hidden from dashboards.

A YAML file listing `allowed_hosts` is a **declaration of intent**; verify it is actually enforced, not merely sitting in a file.

## 10. Discovery and API Import: Knowing a URL Does Not Mean It Was Tested

ZAP can collect URLs from proxy traffic, spiders, AJAX spiders, OpenAPI, or add-ons. Yet an API description **does not tell you**:

- Which accounts may invoke an operation.
- Which objects belong to which principal.
- Valid request payloads.
- Valid state transitions.
- Rate limits/cost.
- Side effects.
- Response test oracles.
- CSRF/session mechanics.
- Staging feature flags.

### 10.1. Distinguishing Five States

| State | Meaning |
| --- | --- |
| **Listed** | Operation appears in API description |
| **Discovered** | ZAP knows the URL/path |
| **Reached** | Request hit the right handler with valid session |
| **Tested** | Appropriate check completed |
| **Verified finding** | Triaged evidence, not just raw auto alert |

A route merely listed in OpenAPI without being reached **must not count as tested**.

### 10.2. Discovery Also Has Side Effects

Patterns requiring review:

- GET containing "unsubscribe."
- Export GET spawning background tasks.
- Browser page load auto-submitting forms or analytics events.
- Login flows minting tokens/sessions every hit.
- Redirects to external hosts.
- Queries triggering heavy data scans.

If side effects are unknown, do not let spider/AJAX browser crawl all links; use a reviewed route inventory and **bounded seed traffic**.

## 11. Authentication, CSRF, Sessions, and Multiple Roles

A scan fails to evaluate private APIs if every request gets `302 /login`, `401`, or `403` from a broken session/harness. Conversely, HTTP 403 in a **negative authorization test** can be valid; you must know which operation and principal are being checked.

### 11.1. Healthcheck Before Active Scan

1. Synthetic buyer A logs in via the approved flow.
2. Call `GET /api/me` to confirm user ID, tenant, and role.
3. Call `GET /api/orders/A1` and receive synthetic A1 data.
4. Call `GET /api/orders/B2` using session A; B2 must not leak.
5. Verify CSRF/session refresh does not trigger continuous login storms.
6. Verify logout/re-auth causes no unwanted side effects.
7. Verify sessions remain valid throughout the scan window.
8. Mark `AUTH_VALIDATED` only with evidence.
9. Never store bearer tokens or raw cookies in artifacts.
10. Revoke temporary credentials when the scan finishes or cancels.

### 11.2. Separating Scans by Principal Instead of Using Admin for Everything

- Buyer A scans only buyer A operations with fixtures.
- Buyer B gets separate runs and data when needed.
- Support/admin gets its own approved scope, typically passive/targeted only.
- Never use one admin token across all active rules.
- Separate reports, audits, and quotas by identity/run ID.
- Never mix tenant data inside shared logs.

### 11.3. Input Vectors to Block or Isolate

Values like `Authorization`, `Cookie`, CSRF tokens, idempotency keys, webhook signatures, correlation IDs, resource owner IDs, or binary uploads can break scan auth or amplify side effects. You must:

- Inspect version-specific input vectors/rules.
- Avoid fuzzing tokens/sessions and side-effect fields.
- For fields needing testing, build targeted test harnesses with custom oracles.
- If input vectors cannot be constrained, **disallow generic active scanning** on that operation.

## 12. Stateful Workflows: Never Blindly Active-Fuzz Entire Business Chains

A purchase workflow might create a draft, add items, confirm, pay, fulfill, and refund. Under generic active scanning across all operations, request mutations can:

- Spawn countless orders, retries, or fresh idempotency keys.
- Trigger payments, fraud checks, and notifications.
- Flood queues/workers with jobs.
- Leave un-rollbackable state.
- Corrupt preconditions for later test cases.
- Lock accounts via anti-fraud/lockout rules.

### 12.1. Use Controlled Integration Tests for Mutations

1. Snapshot fixture databases/queues.
2. Mock payments, email, SMS, webhooks, and object storage.
3. Use clear test accounts/tenants.
4. Send **one request or a small controlled batch**.
5. Verify state transitions and side effects against the oracle.
6. Restore the app to its initial state.
7. Reconcile audit logs against expected request counts.
8. If unresettable, stop and mark `NOT_TESTED_SAFETY_CONSTRAINT`.

Never crank up attack strength to "make up for" lacking a business oracle. ZAP's proxy can record HTTP traffic during tests, while the **integration test** owns the assertions.

## 13. Request Budgets: Estimates Are Not Hard Limits

An active scan policy should pair with a **request-budget contract**:

- Total requests across the scan run.
- Requests per method/path/role.
- Requests per minute / 10 seconds.
- Concurrent connections.
- Login/session refresh attempts.
- Maximum total duration.
- Maximum database reads/writes/rows.
- Maximum queue messages/tasks.
- Response byte budget.
- Alert/error/5xx thresholds.
- Cleanup effort and deadline.

### 13.1. Estimation Formula

Suppose there are `n` operations, each operation `i` has `p_i` input positions, and a rule set expects an average of `v_i` variants/input; you can estimate:

\[
R_{\text{estimated}} \approx
R_{\text{discovery}}+
\sum_{i=1}^n(p_i\,v_i)+
R_{\text{auth}}+R_{\text{retry}}
\]

This is a **training estimate**, not ZAP's internal formula. Actual requests vary with rule-specific logic, body encoding, redirects, session refreshes, retries, dynamic crawling, response differences, and scan interruptions.

### 13.2. Worked Example

- Expected max discovery: 80 requests.
- 4 GET endpoints, 3 input positions each.
- Average 20 variants/position.
- Auth/refresh allowance: 30 requests.
- Retry allowance: 20 requests.

Estimate: `80 + 4×3×20 + 30 + 20 = 370` requests. A team might set a cap of 450 for headroom **if approved and backed by an actual enforcement mechanism**. If ZAP cannot enforce the cap itself, use an independent **gateway quota or request meter**.

**"Max alerts per rule" is not "max requests per rule."** A tool can send many requests without raising an alert.

### 13.3. Soft Limits vs. Hard Limits

| Control | Value | Limitation |
| --- | --- | --- |
| Scanner max duration | Prevents runaway jobs | Does not guarantee in-flight requests stopped |
| Per-rule budget | Caps time per scanner rule if supported | Does not prove low side effects |
| Threads/delay | Smooths bursts | Does not cap total requests |
| Proxy request quota | Counts/blocks traffic through proxy | Must block proxy-bypass paths |
| Network allowlist | Blocks external hosts | Does not stop internal app side effects |
| App feature flags | Disables real payments/email | Must verify disabling actually works |
| Resource quotas | Caps CPU/DB/queues | Shared infrastructure can still feel impact |
| DB snapshot/reset | Restores synthetic data | Cannot undo real emails already sent |
| Independent emergency stop | Cuts traffic immediately | Still need to check already-processed requests |

Reliable systems layer **multiple independent safeguards**, rather than trusting a single checkbox inside ZAP.

## 14. Concurrency, Delay, and Timeouts Must Match Capacity

Staging is often weaker than production yet occasionally shares databases, queues, or networks with other services. Start with the lowest load needed to observe signal.

### 14.1. Evidence-Backed Tuning

1. Record baseline latency, 5xx, CPU/DB, and queue backlog before scanning.
2. Run a read-only operation subset with one user.
3. Bound concurrency in both the scanner **and the proxy**.
4. Set observable request delays/quotas.
5. Record p50/p95 latency and peak resource usage.
6. Increase **one parameter per run** when authorized.
7. Stop on unexpected 5xx/rate-limits/state changes.
8. Never raise timeouts just to push through a degrading service.

### 14.2. Different Timeout Layers

- HTTP request timeout.
- Rule/scan duration.
- CI job timeout.
- Proxy/network connection timeout.
- Staging environment lease expiry.
- Background worker timeout.
- Authentication token expiry.

A CI job timeout **does not guarantee an external ZAP container/daemon stopped**. Identify the run/owner, cancel the scan, revoke credentials, and clean up via reliable out-of-band controls.

### 14.3. 429, 401, and 403 Can Be Coverage Failures

When the scanner hits:

- `429` from throttling: requests may never reach the target handler.
- `401` from expired tokens: auth state is invalid.
- `403` from bad CSRF: operation tests never executed.
- `302` to login: scanning an unauthenticated session.

Never report "0 alerts = PASS" when mandatory operations went untested. Mark `AUTH_COVERAGE_GAP` or `THROTTLED_COVERAGE_GAP` and fix the harness/plan within approved bounds.

## 15. Safe Environments: Data, Integrations, and Access Control

A "shared" staging environment rarely provides enough isolation for active fuzzing. Prefer a per-run **ephemeral environment** that can be spun up and torn down.

### 15.1. Minimum Requirements

- **Synthetic records** containing zero real user data.
- **Test accounts** for Buyer A/B, admin/support—never employee credentials.
- Snapshot/resettable databases and object storage.
- Payment gateways and SMS/email routed to **mocks/fakes**.
- Restricted outbound network, no arbitrary calls to third parties.
- Dedicated queue/worker namespaces and quotas.
- Scanner user is **least privilege**.
- Time-bound credentials stored in the CI secret store.
- Redacted logging.
- App revisions matching exact image digests, never accidentally targeting a production proxy.
- Verified owner and stop switch before scanning.

### 15.2. Tagging Test Data

For example, tag every test object with `test_run_id=zap-eval-028` and `tenant=synthetic-a` to:

- Easily spot unexpected writes.
- Separate objects from concurrent scans.
- Clean up reliably by owner tag.
- Detect scanner mutations escaping scope.
- Avoid wildcard deletes on shared databases.

If the app lacks tagging, use a **dedicated per-run database/namespace**. Never clean up with wildcard `DELETE FROM orders`.

### 15.3. Never "Match Production" by Using Production Secrets

Safe staging can mirror reverse proxy/auth topologies while using:

- Expiring test tokens/keys.
- Fake identity providers.
- Validly provisioned test mTLS endpoint certificates.
- Synthetic PII.
- Sandbox billing.
- Egress deny.
- Scoped test service accounts.

Every difference from production must be **documented under testing limitations**, never hidden to claim identical coverage.

## 16. Logging, HTTP History, and Sensitive Data

ZAP can capture requests/responses containing:

- `Authorization: Bearer ...`.
- Session cookies.
- CSRF tokens.
- Emails/phones/addresses.
- Customer identifiers.
- File upload contents.
- Credentials in bodies.
- Internal headers and server metadata.

If raw reports or HAR files are published openly in CI artifacts, the risk from **testing itself** can exceed the findings.

### 16.1. Evidence Retention Policy

- Retain **necessary metadata**: run ID, policy revision, rule ID, redacted URL/method, timestamps, statuses, evidence summary.
- Store raw HTTP only with authorized access and secure storage.
- Mask tokens/cookies/PII before sharing.
- Enforce retention limits and view/download RBAC.
- Avoid logging tokens even after expiry unless explicitly permitted by policy.
- Store checksums/digests from trusted systems when provenance is required.
- Never paste secrets into issue trackers or chat.
- Enforce TTL-based artifact deletion and auditing.

### 16.2. Sample Evidence Record

```json
{
  "run_id": "zap-lab-028",
  "policy_revision": "trusted-scan-policy-v1",
  "target_revision": "record-image-digest",
  "operation": "GET /api/products",
  "test_principal": "synthetic-buyer-a",
  "rule_id": "record-actual-zap-plugin-id",
  "request_id": "redacted-correlation-id",
  "response_status": 200,
  "risk": "record-actual-zap-risk",
  "confidence": "record-actual-confidence",
  "evidence": "redacted-summary",
  "verification": "PENDING_TRIAGE"
}
```

This is an **illustrative internal schema**, not an official ZAP response schema. Fill observed values only after an actual scan runs.

## 17. Emergency Stop Conditions Must Be Prepared Before Scanning

Agree on **stop conditions** with the service owner beforehand rather than improvising during an incident.

| Condition | Illustrative Threshold | Action |
| --- | --- | --- |
| Request quota | Over 450 requests/run | Gateway blocks further requests |
| Error rate | 5xx rises above baseline per policy | Stop + investigate |
| Latency | p95 exceeds approved threshold repeatedly | Pause/stop |
| DB saturation | Connection pool nears exhaustion | Stop, healthcheck |
| Queue backlog | Grows beyond budget | Stop, inspect jobs |
| Unexpected writes | New orders exceed seed plan | Immediate stop, snapshot |
| External call | Email/payment/webhook escapes mock | Immediate incident response |
| Auth lockout | Account locked or login storm | Stop, credential review |
| Tenant boundary | B's data leaks to A | Stop, preserve evidence, triage |
| Host outside scope | Request hits non-allowlisted domain | Block, incident/report |
| Credential leak | Secret appears in logs/artifacts | Stop, revoke/rotate, restrict artifacts |
| Scanner lost | Runner dies while proxy still sends traffic | Network stop + cleanup |

Numeric thresholds must reflect real baselines and capacity, not copied example figures.

### 17.1. Multi-Layer Stop Switch

- **Scanner:** cancel/stop active scan via supported interface.
- **CI:** cancel job and revoke scan lease.
- **Gateway:** stop accepting requests tagged with the scan identity.
- **Network:** deny egress/ingress to halt the run.
- **App:** test feature flags/quotas.
- **Infra:** scale down/destroy ephemeral environments per scope.
- **Identity:** revoke temporary tokens.
- **Reconciler:** clean up resources if the runner dies.

Ensure cancellation **preserves evidence** and does not automatically wipe data needed for incident investigation.

## 18. Cleanup and Returning to Initial State

An active test can leave behind:

- Synthetic orders/exports.
- Queue messages.
- Test accounts and refresh tokens.
- ZAP processes/browser sessions.
- Containers, namespaces, and ingress rules.
- Temporary secret stores.
- Storage objects and downloadable reports.
- Incomplete CPU-heavy background jobs.

### 18.1. Three-Layer Cleanup

1. **In-process:** `finally`/trap/`post`/`after_script` when the job exits normally or catches a handleable signal.
2. **CI/orchestrator:** `always`/post actions, stop sidecars, remove artifacts, revoke credentials.
3. **Independent:** leases/TTLs, owner tags, periodic reconciler deleting run-specific resources when a runner vanishes.

Never assume cleanup hooks survive every cancellation/`SIGKILL`/host crash. **Out-of-runner leases and TTLs** are a vital safety net.

### 18.2. Verifying Cleanup

Confirm:

- Test containers/namespaces stopped.
- Scanner stopped sending requests.
- Temporary auth expired/revoked.
- Queues/backlogs and DB fixtures returned to acceptable state.
- No external integrations remain open.
- Artifacts redacted with bounded retention.
- Other scans' data untouched.
- If cleanup failed, status is `CLEANUP_INCOMPLETE` with an assigned owner.

**Scan complete and cleanup complete are separate events**; track them separately.

## 19. Progression from Passive Reconnaissance to Controlled Active Scan

Never start with "full active" simply because ZAP offers it. A **scan ladder** validates each prerequisite before escalating impact.

```mermaid
flowchart TD
    A["Written authorization + target owner"] --> B["Synthetic staging + fake integrations"]
    B --> C["Allowlist, gateway quota, telemetry, stop switch"]
    C --> D["Passive review on bounded traffic"]
    D --> E["Auth/CSRF and required handler reachability"]
    E --> F["One rule/subset on READ-PURE fixture"]
    F --> G{"Impact/coverage within budget?"}
    G -- "No" --> H["STOP, triage, rollback, redesign"]
    G -- "Yes" --> I["Expand gradually per rule/operation"]
    I --> J["Safe targeted active + runtime evidence"]
    J --> K["Triage findings, cleanup, gate decision"]
```

### 19.1. Phase 0: Permissions and Environment Preflight

Verify:

- Authorization ticket is still active.
- Host/port and IPs resolve accurately to staging.
- Application image matches the exact build under test.
- Data fixtures/tenants exist with zero real PII.
- Payments/email/webhooks are mocked.
- Network denies traffic outside approved hosts.
- Resource quotas and environment lease remain valid.
- Owner is available during the scan window.
- Canaries/metrics/stop switch tested.
- Scanner identity holds zero production admin privileges.

**If any mandatory condition is missing → do not start active scan.**

### 19.2. Phase 1: Passive and Surface Review

- Seed a few known-safe requests to selected handlers.
- Observe headers, cookies, CORS, caching, and technology responses.
- Verify responses expose no real data.
- Record visited/available operations and redirects.
- Check 5xx/latency and baseline impact.
- Do not enable automatic AJAX spidering before auditing links/clicks.

Passive findings are **triage material**, not proof that input weaknesses were active-tested.

### 19.3. Phase 2: Authenticated Reachability

For each role:

- Test `/api/me` or identity healthcheck.
- Test an allowed positive operation.
- Test a negative authorization fixture if in scope.
- Verify handlers are reached rather than login redirects.
- Record role/tenant, timestamps, and image digest.
- Keep token refresh bounded.

Active rules needing sessions have value only once reachability passes.

### 19.4. Phase 3: Active Canary on a Fixture

Select:

- One `READ-PURE` operation.
- One non-sensitive input vector.
- One rule subset whose impact is understood.
- A very small request quota.
- Canary database/queue counters.
- Redacted sources and responses.
- Live-monitored stop conditions.

Afterward, inspect **actual requests, state diffs, 5xxs, auth sessions, and findings**.

### 19.5. Phase 4: Controlled Expansion

Add operations/rules in small groups using the same rollback rules. Never change strength, thread count, and route count simultaneously—if side effects appear, you will not know which change caused them.

## 20. Selecting Policy in the ZAP GUI: Conceptual Workflow

UI layouts and labels vary by ZAP version/add-ons. In an **authorized** environment, operators typically:

1. Create a **Context** containing only test URLs, with exact exclusions.
2. Configure authentication/session and synthetic users when needed.
3. Verify scope with a few sample requests.
4. Inspect existing **Active Scan policies** and available rules.
5. Review each rule: description, group, input behavior, threshold/strength support.
6. Create a custom policy from a suitable baseline (avoid altering global defaults arbitrarily).
7. **Disable first** rules with unknown impact or outside approved scope.
8. Set attack strength/threshold after reviewing endpoints.
9. Configure threads/delays/timeouts per version support.
10. Target the right Context/user/URLs—never scan all sites in the tree.
11. Verify proxy request quotas and external egress controls.
12. Run a tiny canary, watch dashboards, and stop on any impact.
13. Save effective policy/rule inventory and status reports.
14. Clean up and verify before launching another run.

### 20.1. Never Treat UI Menu Names as an Immutable Contract

ZAP desktop, daemon, Docker scripts, and Automation Framework configure things differently. Options may not exist or may rename across releases. **Always read options from your installed tool and test a small dummy run**, rather than copying menu labels from lessons and guessing.

### 20.2. What Is Effective Policy?

A report saying `"policy=company-safe"` is insufficient if:

- The policy file differs from the approved revision.
- Rules were overridden by environment settings or user preferences.
- New add-ons introduced extra active scanner rules.
- A CLI wrapper picked a different policy by default.
- A tool upgrade altered threshold semantics.
- The selected context was actually broader.
- Input vectors changed.

Bind **policy revision, tool/add-on versions, and executed rule evidence** to each run—never print just a policy name that a PR could alter.

## 21. Automation Framework: Plans Must Separate Description from Enforcement

ZAP's **Automation Framework** lets supported versions describe jobs and scans in YAML. However:

- Job names, parameters, and scan policy syntax must match **version/add-ons**.
- Context/user/auth fields have specific schemas.
- Not every side-effect limit has a native YAML field.
- Never write YAML that merely looks "official" and deploy it unvalidated.

### 21.1. Sample Internal Policy Structure (Not a Runnable ZAP Plan)

```yaml
# POLICY SPECIFICATION for human/CI evaluation.
# DO NOT feed directly to zap.sh -autorun: this is not ZAP schema.
dast_active_scan_contract:
  revision: "trusted-scan-policy-v1"
  service: "synthetic-orders-api"
  environment: "isolated-staging"
  authorization_id: "approved-ticket-id"

  target:
    scheme: "https"
    host: "staging.example.test"
    image_digest: "record-from-deployment"
    network_allowlist: ["staging.example.test"]
    redirect_out_of_scope: "deny"

  scope:
    allowed_operations:
      - method: "GET"
        path: "/api/products"
        role: "buyer-a-test"
        effect_class: "READ-PURE"
        input_vectors: ["query"]
      - method: "GET"
        path: "/api/orders/{id}"
        role: "buyer-a-test"
        effect_class: "READ-REVIEWED"
        fixture_only: true
    denied_operations:
      - "POST /api/payments/charge"
      - "POST /api/exports"
      - "DELETE /api/admin/users/{id}"

  scanner:
    phase: "targeted-active"
    enabled_rule_ids: "approved-actual-plugin-ids"
    attack_strength: "chosen-after-canary"
    alert_threshold: "chosen-after-rule-review"
    max_duration: "enforced-run-window"

  hard_controls:
    request_cap: 450
    gateway_route_and_method_allowlist: true
    max_concurrency: 1
    egress_block_unknown_hosts: true
    stop_on_unexpected_write: true
    stop_on_5xx_or_latency_regression: true
    stop_on_auth_failure: true
    cleanup_lease_ttl: "approved-short-duration"

  evidence:
    raw_alerts: "preserve-with-redaction"
    scanned_operations: "record-from-traffic"
    request_count: "record-from-gateway"
    policy_digest: "trusted-digest"
    output_status: "NOT_RUN"
```

Fields like `hard_controls.request_cap` work only when **your system actually enforces them at the gateway/orchestrator**. They are not built-in ZAP parameters.

### 21.2. Mapping Sequence to Real ZAP

1. Extract active plugin IDs and rules from your installed ZAP build.
2. Map `enabled_rule_ids` into that version's scan policy.
3. Configure Context and auth/session/users using the matching schema.
4. Structure plans/traffic imports so only approved operations appear.
5. Enforce request limits externally at the **reverse proxy**.
6. Enable independent monitoring and stop switches.
7. Run schema validation/automation dry-runs for that version if available.
8. Run an authorized sandbox canary and compare actual vs expected requests.
9. Promote to CI only afterward.
10. Store effective ZAP plan, tool version, and policy digest for audit.

## 22. ZAP Scripts: Baseline, Full, and API Scan Are Not Equivalent

Docker-packaged scripts or CLI jobs may carry names like `zap-baseline.py`, `zap-full-scan.py`, and `zap-api-scan.py` in corresponding distributions.

| Mode/Script (If Supported) | Typical Purpose | Must Not Infer |
| --- | --- | --- |
| `zap-baseline.py` | Baseline/crawling + passive findings | No active probes, so traffic generation cannot affect state |
| `zap-full-scan.py` | Full-scan workflow including active checks | Automatically safe for all paths because target is staging |
| `zap-api-scan.py` | API-oriented scan from spec/import | API spec supplies object ownership and rollback |
| Automation Framework | Orchestrating multi-job plans | YAML fields automatically equal hard gateway quotas |
| Desktop GUI active scan | User picks context/policy/run | Clicking one scope node can never touch another host |

**Never run a "full scan" on production** to compare finding counts without full scope and limits. When building pipelines, verify script versions, flags, policy selection, report statuses, and actual request behavior.

### 22.1. Reference Baseline Syntax Example

```bash
# Illustrative only for a hypothetical host; NOT executed while authoring.
# Even baseline includes traffic generation: must pass preflight/authorization.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-passive-report.json
```

Never use this command as "active scan completed." It configures no targeted active policy; evaluate exact job/version limitations.

### 22.2. Avoiding Unscoped Active Scan Commands in Ops Docs

Conceptual anti-patterns:

- Running a default full active job with only a URL.
- Omitting context/role selection.
- Missing host/method allowlists.
- Missing rate/side-effect limits.
- Missing stop/cleanup procedures.
- Not recording version/rules.
- Parsing only alert counts to return PASS.

Organizational docs should enforce a **trusted policy runner** requiring contract fields and enforcement instead of letting operators supply arbitrary URLs.

## 23. CI/CD: Separating Scanner Job, Gate Evaluator, and Cleanup

A DAST pipeline should separate distinct phases:

1. Provision ephemeral staging and fixtures.
2. Verify authorization, image digest, and network scope.
3. Configure gateway budgets/quotas/stop switches.
4. Run passive baseline/seed traffic.
5. Verify auth/CSRF and handler reachability.
6. Run approved targeted active rules.
7. Preserve scanner exit, reports, request counts, and coverage telemetry.
8. Cut scan/network egress immediately post-run.
9. Triage findings and evaluate integrity.
10. Clean up resources and revoke credentials.
11. Gate evaluator renders policy decision.
12. Audit/alert if cleanup or side-effect limits failed.

### 23.1. Descriptive Pipeline Skeleton (Non-Executable)

```yaml
# Pipeline spec YAML, NOT GitHub Actions/GitLab/Jenkins schema.
pipeline:
  stages:
    - provision_isolated_staging:
        trusted_runner: true
        synthetic_data: true
        fake_integrations: true
        lease: "short-with-independent-ttl"
    - preflight:
        authorization_verified: true
        target_image_digest_verified: true
        gateway_allowlist_and_quota_verified: true
        auth_session_healthcheck: true
    - passive:
        traffic_seed: "approved-operation-fixtures"
        report: "retained-and-redacted"
    - active:
        policy: "trusted-approved-ZAP-policy"
        operations: "approved-read-only-subset"
        cancel_if: "safety-stop-triggered"
    - collect:
        actual_requests: "from-gateway"
        completed_rules: "from-scanner"
        visited_operations: "from-traffic-evidence"
        raw_findings: "from-valid-ZAP-report"
    - stop_and_cleanup:
        revoke_temp_credentials: true
        stop_proxy_egress: true
        verify_ephemeral_resources_deleted: true
    - evaluate:
        fail_closed_if_incomplete: true
        check_findings_against_risk_policy: true
        publish_audit: true
```

`verified: true` fields above state **requirements**; never use PR-authored YAML as proof verification happened. Trusted evaluators must read actual observed state.

### 23.2. Considerations When Jobs Cancel or Time Out

- Canceling a CI job does not guarantee external ZAP daemons, proxies, or staging workers stopped.
- `finally`, shell traps, GitHub `always()`, GitLab `after_script`, and Jenkins `post` are best-effort depending on failure mode and platform.
- Out-of-runner leases/TTLs/reconcilers are essential.
- Gates must hold `ANALYSIS_INCOMPLETE` unless scan completion is confirmed.
- Findings collected during a partial run **still need triage**, not deletion because the job errored.
- Cleanup failures must be flagged separately as `CLEANUP_INCOMPLETE`.
- Test identities must be revoked even if report parsing fails.

## 24. Observing During Scans: Measuring App Health and Business Impact

A dashboard tracking only ZAP completion percentage misses a degrading system. Observe:

- Requests/minute, concurrency, and gateway error codes.
- 5xx, 429, 401, and 403 rates per route.
- p50/p95/p99 latency per operation where data permits.
- CPU/memory and DB connection pool saturation.
- Queue lag and worker jobs.
- Counts of orders/exports created/modified/deleted.
- Email/SMS/webhook delivery attempts.
- Unexpected outbound destinations.
- Authorization healthcheck failures.
- New containers/objects/files/storage growth.
- Security incidents/alerts.
- Cleanup lease age and lingering resources.

### 24.1. Baseline vs. Scan Window

Never apply one fixed number like "p95 200ms" to every system. Compare against an approved baseline:

- Pre-scan: 0 queue jobs; during scan: +3 seeded/approved → potentially acceptable.
- Pre-scan: zero emails sent; during scan: +1 real email → **stop**.
- Pre-scan: p95 80ms; during scan: p95 2,000ms → stop/investigate per threshold.
- Pre-scan: buyer A auth works; during scan: all requests turn `302` → coverage failure.

These examples are simulated; owners must set operational thresholds from real data.

### 24.2. Never Use Alert Counts to Judge Side Effects

You can get **0 alerts** in a run that sent 100 external emails, or **1 real alert** in a completely safe 30-request canary. Two independent axes:

1. **Detection quality:** TP/FP/coverage.
2. **Operational safety:** impact, quotas, monitoring, recovery.

A scan breaching its impact budget **must not pass**, even after findings are triaged.

## 25. Completion and Scan Integrity: Conditions to Trust "No Alerts"

A scan may report "no findings within checked scope" only when you know:

- Exact target image/build/host.
- Exact context/role/tenant.
- Authentication and CSRF healthchecks passed.
- Enabled rules actually executed per plan.
- Required methods/operations were reached.
- Scan stages finished without fatal timeouts.
- Request budgets did not silently skip whole groups of operations.
- Tool/add-on versions and policy revision recorded.
- Report parsed cleanly with raw/suppressed counts explained.
- Zero unexpected side effects or outbound violations occurred.
- Cleanup status is known.

### 25.1. Decision Matrix

| Scope/Identity | Scan Execution | Safety | Findings | Decision |
| --- | --- | --- | --- | --- |
| Verified | Complete | Within budget | None blocking | `PASS_WITH_SCOPE` |
| Verified | Complete | Within budget | Blocking present | `BLOCK_FINDINGS` |
| Invalid | Any | Any | 0 visible | `BLOCK_SCOPE_OR_AUTH` |
| Verified | Partial/timeout | Within budget | 0 visible | `ANALYSIS_INCOMPLETE` |
| Verified | Complete | Breached | Any | `SAFETY_INCIDENT_STOP` |
| Verified | Complete | Within budget | Unknown report | `INVALID_REPORT` |
| Verified | Complete | Within budget | False positives under review | `TRIAGE_PENDING` |
| Verified | Complete | Cleanup incomplete | Any | `CLEANUP_INCOMPLETE` + remediate |

If policy permits an emergency release while the scanner is down, use a **separate risk approval**—never turn `ANALYSIS_INCOMPLETE` into security PASS.

### 25.2. Reporting "0 Alerts" Properly

**Good:** "ZAP targeted active policy X completed across 4 approved GET operations as synthetic buyer A, sending 370 requests through the gateway, with zero blocking alerts under executed rules; POST/payment/export were excluded from active scanning and verified via separate integration tests."

**Wrong:** "DAST tested the whole product; zero vulnerabilities remain."

## 26. Reading ZAP Alerts: Risk, Confidence, and Evidence Are Three Different Things

ZAP assigns **Risk** and **Confidence** according to its rules/add-ons. However:

- **Risk** from a rule/tool is an initial triage hint, not automatically a CVSS vector or business priority.
- **Confidence** reflects the rule's detection certainty under version semantics; it does not mean "low severity."
- **Evidence** is the request/response/header/condition reviewers inspect to verify a finding.
- An alert can be a **true positive** yet not applicable in a given deployment.
- An alert can be a **false positive** because another control exists or context is missing.
- Zero alerts can stem from disabled rules, broken sessions, or unsuitable input vectors.

### 26.1. Controlled Triage Process

1. Verify scan completion, target image, role, and operation.
2. Check rule/plugin ID and documentation for the exact version.
3. Read alert Risk/Confidence **without treating them as final verdicts**.
4. Inspect redacted request/response, input vector, and actual handler.
5. Compare against positive/negative fixtures and expected behavior.
6. Perform source review if runtime evidence is insufficient.
7. Classify `CONFIRMED`, `FALSE_POSITIVE`, `NOT_APPLICABLE`, `DUPLICATE`, or `INCONCLUSIVE`.
8. Record owner and remediation/retest plan.
9. Check whether side effects/cleanup had issues.
10. Store raw and normalized findings separately.

### 26.2. Example: Input Reflection Does Not Equal XSS

A JSON endpoint echoes a client-supplied string field. ZAP hints at input reflection. Check:

- Response `Content-Type` and browser context.
- Is the data interpreted by DOM/HTML as code?
- Actual CSP/escaping/templating context.
- Does any frontend pass that JSON into a dangerous sink?
- Does source code show unsafe handling?

Never send dangerous payloads to production. Use safe fixtures, source review, and lab browser tests to confirm. If evidence remains insufficient, mark **INCONCLUSIVE**.

### 26.3. Example: Missing Cookie Flag

If a response sets a session cookie without `HttpOnly`, that is **runtime HTTP evidence** checkable via ZAP or a browser. Still verify:

- Is the cookie a sensitive session credential?
- Did the proxy or backend set the flag?
- Did the response come from the right environment/domain?
- Is the cookie reset on redirect/refresh?
- Is it merely an unprivileged test-only cookie?

An actionable report names the cookie type, route/redirect context, policy requirement, and fix location—not just a copied alert title.

## 27. False Positives, False Negatives, and Scan Coverage Gaps

### 27.1. FP Differs from "No Time to Verify"

A developer saying "ZAP false positive because I couldn't reproduce it" is not enough. Possibly:

- Tokens/sessions expired.
- A feature flag is off.
- The endpoint needs a different state.
- A WAF blocked the probe while valid requests still trigger the bug.
- The alert has real evidence that the reviewer misunderstood.
- The scanner hit a stale image.

Keep `INCONCLUSIVE` until proven, never downgrading severity or skipping review to turn CI green.

### 27.2. FNs Cannot Be Counted from Alert Lists

To know what ZAP missed, you need **ground-truth cases** verified by code review, integration tests, or safe manual oracles. ZAP only sees what was reached/tested in the plan; unreached handlers are **coverage gaps**, never True Negatives.

| Ground-Truth Case | ZAP Alerts Rightly | ZAP Does Not Alert |
| --- | --- | --- |
| Vulnerable and tested | TP | FN |
| Safe negative control and tested | FP | TN |
| Unreached or incomplete scan | **UNCOVERED** | **UNCOVERED** |

**Never use higher alert counts as a recall metric.** One rule can emit 20 duplicate alerts from one root cause.

### 27.3. Scenario-Level Precision and Recall

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Suppose among 6 positive runtime fixtures, ZAP detects 4 and misses 2; among 8 negative fixtures, 1 raises a false alert:

- `TP=4`, `FN=2`, `FP=1`, `TN=7`.
- `Precision = 4/5 = 80%`.
- `Recall = 4/6 ≈ 66.7%`.

This calculation covers only **validly tested cases**, saying nothing about untested bug classes or runtime paths. Cases skipped for side-effect constraints must still be reported separately.

## 28. Risk Severity and Policy Gates Must Not Equate with Alert Counts

A pipeline can enforce rules like:

- Block new **verified** findings in unacceptable risk classes.
- Require SLA triage for High suspects.
- Validate false-positive evidence and exception expiries.
- Block incomplete scans or safety breaches from PASSing.
- Document limitations for excluded operations.

### 28.1. Retaining Raw and Normalized Fields

| Field | Example | Source |
| --- | --- | --- |
| `raw_zap_risk` | High/Medium per tool | ZAP result |
| `raw_zap_confidence` | High/Low per tool | ZAP result |
| `cwe_id` | If mapped by rule | Rule metadata |
| `analyst_status` | CONFIRMED/FP/INCONCLUSIVE | Independent review |
| `business_priority` | P0/P1/P2 per policy | Owner + context |
| `exception_id` | Time-bound approval | Trusted registry |
| `scan_integrity` | COMPLETE/INCOMPLETE | Scanner + gateway + CI |
| `safety_status` | WITHIN_BUDGET/BREACHED | Monitoring |
| `gate_decision` | PASS/BLOCK/REVIEW | Trusted evaluator |

Never let scripts default "unknown risk" to Low. Policy mappings must be versioned, tested, and permission-reviewed.

### 28.2. Scan Errors Must Block Clean Decisions

Distinct failure states:

- Scanner starts, target unreachable.
- Auth fails, login page only.
- Active scan rule errors.
- Timeouts/cancellations.
- All rules disabled.
- Request quota exhausted before covering operations.
- Invalid JSON export.
- Wrong image/commit.
- Cleanup incomplete.
- Unexpected data mutations.

None of these states should silently turn into "0 confirmed vulnerabilities."

## 29. How Semgrep and CodeQL Inform Active Policy Selection

A SAST finding identifies **sensitive input flows and sinks**, guiding controlled DAST checks:

| SAST Signal | Suitable DAST Plan | Risk to Constrain |
| --- | --- | --- |
| Java source→SQL sink | Targeted read-only query endpoint | Database load and state writes |
| Untrusted URL→HTTP client | Fake outbound service with egress deny | SSRF network side effects |
| Dangerous file path handling | Read-only file sandbox | Never touch live system files |
| Missing auth guard heuristic | A/B object authorization regression | Avoid reading real tenant data |
| Weak cookie source config | ZAP passive on login response | Never log session credentials |
| Server template rendering risk | Safe template source review/unit tests | Never run exploit payloads |
| Unsafe deserialization patterns | Test parser in offline sandbox | Never active-probe destructive inputs |
| Hardcoded secret | Secret scanning + rotate | Active DAST is not the solution |

### 29.1. From Source Finding to Safe Runtime Oracle

Suppose CodeQL/Semgrep shows `OrderQueryService.search` might concatenate query input into SQL text. You do not immediately send thousands of variants. You can:

1. Review the code flow.
2. Write unit tests with an in-memory/fake DB and safe query assertions.
3. Fix parameterization.
4. Stand up staging with synthetic data.
5. Add bounded targeted runtime regression requests if needed.
6. Only after review decide whether extra active scanning adds value.

### 29.2. SAST Does Not Replace Runtime Confirmation; DAST Does Not Replace SAST Coverage

A runtime ZAP alert can expose actual headers/cookies unseen in source due to proxy overrides. Conversely, risky code behind a disabled staging feature flag may be visible only to SAST. Document **which technique verified what** rather than expecting one tool to cover everything.

## 30. Choosing Rules Across Three Impact Profiles

An organization can define **internal scan tiers** (illustrative names, not built-in ZAP modes):

**Tier P — Passive observation**

- Goal: headers, cookies, caching, and response metadata.
- Data: seed traffic from reviewed URLs.
- No generic active rules.
- Traffic generation still bounded.
- Used in PR/staging smoke tests when approved.

**Tier A1 — Targeted read-only active**

- Goal: verified read-only endpoints.
- Rules: AppSec-reviewed subset requiring no state mutation.
- Single role/tenant fixture.
- Conservative strength, gateway quotas, and side-effect monitors.
- Canary first, never full-app scans.

**Tier A2 — Specialized isolated active**

- Goal: harder checks inside an isolated lab.
- Operation/rule-specific approvals and data fixtures.
- Fake integrations, DB snapshots, restricted tokens.
- Lower concurrency, stricter stops, shorter leases.
- Replaceable with integration tests if generic scanners are too risky.

There is no "unlimited active scan on all of production" tier. Even a `READ-PURE` endpoint reaches A1 only after semantic review; write operations generally stay **outside generic active scope**.

### 30.1. Illustrative Selection Matrix

| Route Group | P | A1 | A2 | Alternative |
| --- | --- | --- | --- | --- |
| Health/static | Yes | If needed | No | Config test |
| Product search GET | Yes | Conditional | When needed | Unit/query tests |
| Auth/session | Yes | Very limited | Dedicated lab | Integration auth tests |
| Create/update order | Selective passive traffic | Usually no | Isolated only | Business regression |
| Payment/refund | Avoid traffic unless mocked | No | Fake gateway/approval only | Unit/integration mock |
| Export/async job | Selective | No generic | Isolated with fake worker | Queue workflow tests |
| Admin destructive | Usually exclude | No | Dedicated isolated manual only | Authorization unit tests |
| External fetch | Selective | Usually no | Mock egress only | SSRF allowlist/egress tests |

### 30.2. Do Not Force Everything into the Active Policy Object

Conditions like `stop_on_unexpected_write` are not active-rule options—they are **monitoring/orchestrator responsibilities**. Document who enforces each control:

- ZAP.
- Gateway.
- CI scheduler.
- Staging service.
- Database/queue reset controller.
- Identity provider.
- AppSec reviewer.

## 31. Changing Active Policy Means Changing Testing Governance

A policy edit is not a mere UI preference. It can:

- Enable rules causing new request side effects.
- Raise attack strength and traffic volume.
- Open additional methods/operations.
- Swap buyer tokens for admin tokens.
- Remove `/payments` exclusions.
- Relax request caps.
- Disable gateway quotas.
- Lower thresholds altering alert visibility.
- Drop stop conditions.
- Drop cleanup leases.
- Alter baseline/report parsers so incomplete scans PASS.

### 31.1. Change Request Requirements

1. Change ID and owner.
2. Before/after: rule IDs, strengths, thresholds.
3. Changes to URLs/methods/contexts/users.
4. Changes to request budgets/concurrency.
5. Impact on required operations.
6. Impact on side-effect classes.
7. Positive/negative control evidence.
8. Service owner + AppSec approval.
9. Platform/cloud approval for network/quota changes if needed.
10. Rollback/stop plan.
11. Effective window and post-rollout monitoring.
12. Audit trail of who actually applied the policy.

**Never allow developers to edit security policy inside a PR and grade that same PR with the edited policy.** Pull policies from a trusted revision with separated approvals.

## 32. When Should an Active Rule Be Dropped?

Valid reasons to skip a rule in an environment:

- Tests risk corrupting data even in partial sandboxes.
- Rule lacks support for the service's framework/schema.
- Rule is deprecated/replaced in the running ZAP version.
- Positive controls show the rule is unsuitable and generates high FP noise.
- The same risk is verified with stronger evidence by another test.
- Authorization or data-privacy constraints forbid those payloads.
- Run budget is tight and critical scenarios take priority.
- Rule destabilizes auth/sessions, breaking handler reachability.

**Disabling a rule does not fix the vulnerability.** Document:

- Lost coverage risk class.
- Alternative test + owner.
- Evidence and rationale.
- Expiry/review trigger.
- Independent approval.
- Release reports must not overstate scope.

### 32.1. Never Use "High Threshold" to Hide False Alerts

When a rule emits repeated FPs:

- Inspect evidence and classifier logic.
- Fix scan context/input vectors or exclude out-of-scope endpoints.
- Build negative controls confirming the false positive.
- Review rule docs/version/updates.
- Propose a narrow FP exception or rule-specific tuning.
- Never globally downgrade all alerts just to turn the dashboard green.

## 33. Applied Example: Search GET Has Injection Signals, Order POST Is Excluded

A Spring Boot service exposes:

- `GET /api/orders/search?filter=...`, mostly read-only yet carries query cost.
- `POST /api/orders`, creates an order and publishes a queue event.
- `POST /api/orders/{id}/pay`, calls a payment sandbox.
- `GET /api/orders/{id}`, requires object authorization.

Plan:

1. Run SAST on query construction/parameterization.
2. Build positive/negative SQL query fixtures using synthetic data.
3. Put `GET /search` into A1 **only after proving read-only semantics and query budget**.
4. Exclude generic active scanning from `POST /orders` and `pay`.
5. Test create/pay via stateful fixture integration tests.
6. Test BOLA via A/B object tests without relying on auto ZAP.
7. Run passive HTTP checks for headers/cookies/sessions.
8. Never raise strength if 5xx or query latency crosses thresholds.
9. Report coverage honestly: `POST` excluded with rationale, never claiming "all endpoints scanned."
10. On real findings, fix root cause and verify with targeted retests.

### 33.1. Why "GET Only" Is Still Not Automatically Safe

- Search queries can exhaust DB connection pools.
- GETs can populate huge cache entries.
- Queries can mutate audit logs or read receipts.
- Search responses can leak other tenants' data.
- Regex/query injection tests can spike CPU.
- GET URLs carrying callbacks or link tokens can trigger side effects.

Therefore, **read-only classification comes from review, not HTTP method**.

## 34. Offline Python Lab: Validating Operation Allowlists Before Active Scan

This exercise **does not connect to ZAP, send HTTP requests, touch the network, or alter system settings**. It illustrates a **policy contract** verifier applied before adding operations to a scan plan.

To avoid confusing paper policy with live enforcement, understand:

- The check below only returns `ALLOW`/`DENY` on synthetic inputs.
- It **cannot prevent** ZAP from sending requests unless live scanners/gateways enforce its decisions.
- Production requires real gateway/method allowlists and reliable network isolation.
- Matching here uses **exact paths**; systems with `/{id}` must canonicalize and map routes using independent router/framework logic rather than broad regexes.
- Hostnames must match identically; disallow substring matches.

### 34.1. Policy Validator

```python
# training_active_scan_scope.py
# Python >= 3.10, standard library only.
from dataclasses import dataclass
from urllib.parse import urlsplit
import unittest


@dataclass(frozen=True)
class Operation:
    method: str
    path: str
    role: str
    effect: str
    active_allowed: bool


@dataclass(frozen=True)
class ScopePolicy:
    host: str
    operations: tuple[Operation, ...]
    approved_roles: frozenset[str]


def authorize(
    policy: ScopePolicy,
    url: str,
    method: str,
    role: str,
) -> str:
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port
    except ValueError:
        return "DENY_INVALID_URL"

    if (
        parts.scheme != "https"
        or host != policy.host
        or port not in (None, 443)
        or parts.username is not None
        or parts.password is not None
        or parts.fragment
    ):
        return "DENY_HOST_OR_SCHEME"

    if role not in policy.approved_roles:
        return "DENY_ROLE"

    # This example matches exact (method, path, role).
    # Real gateways must distinguish normalized routes and methods.
    matched = [
        item
        for item in policy.operations
        if item.method == method
        and item.path == parts.path
        and item.role == role
    ]
    if len(matched) != 1:
        return "DENY_NOT_EXACTLY_ALLOWLISTED"

    item = matched[0]
    if not item.active_allowed or item.effect != "READ_PURE":
        return "DENY_SIDE_EFFECT"

    return "ALLOW"


def sample_policy() -> ScopePolicy:
    return ScopePolicy(
        host="staging.example.test",
        approved_roles=frozenset({"buyer-a-test"}),
        operations=(
            Operation(
                "GET", "/api/products", "buyer-a-test",
                "READ_PURE", True
            ),
            Operation(
                "GET", "/api/reports/heavy", "buyer-a-test",
                "READ_EXPENSIVE", False
            ),
            Operation(
                "POST", "/api/orders", "buyer-a-test",
                "WRITE", False
            ),
        ),
    )


class ScopePolicyTests(unittest.TestCase):
    def test_approved_get_allowed(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/products?q=demo",
                "GET", "buyer-a-test"
            ), "ALLOW"
        )

    def test_external_host_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://outside.example.test/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_hostname_substring_attack_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test.evil.invalid/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_http_scheme_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "http://staging.example.test/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_unapproved_port_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test:8443/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_unapproved_role_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/products",
                "GET", "admin"
            ), "DENY_ROLE"
        )

    def test_post_write_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/orders",
                "POST", "buyer-a-test"
            ), "DENY_SIDE_EFFECT"
        )

    def test_expensive_get_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/reports/heavy",
                "GET", "buyer-a-test"
            ), "DENY_SIDE_EFFECT"
        )

    def test_unknown_path_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/admin",
                "GET", "buyer-a-test"
            ), "DENY_NOT_EXACTLY_ALLOWLISTED"
        )

    def test_method_is_not_automatically_read_only(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/products",
                "POST", "buyer-a-test"
            ), "DENY_NOT_EXACTLY_ALLOWLISTED"
        )

    def test_embedded_credentials_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://user:secret@staging.example.test/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_malformed_port_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test:bad/api/products",
                "GET", "buyer-a-test"
            ), "DENY_INVALID_URL"
        )

    def test_duplicate_policy_entry_denied(self):
        p = sample_policy()
        duplicate = ScopePolicy(
            host=p.host,
            approved_roles=p.approved_roles,
            operations=p.operations + (p.operations[0],),
        )
        self.assertEqual(
            authorize(
                duplicate,
                "https://staging.example.test/api/products",
                "GET", "buyer-a-test"
            ), "DENY_NOT_EXACTLY_ALLOWLISTED"
        )


if __name__ == "__main__":
    unittest.main()
```

If learners save the file in a dedicated lab with a compatible Python environment, they can run:

```bash
python -m unittest -v training_active_scan_scope
```

**No code or tests were executed during Step 4.** These assertions are simulated QA/test designs. The function does not defend against redirects, DNS rebinding, URL normalization, proxy bypass, host header routing, or API route templates. **Only live gateway/network/app enforcement and runtime observation protect targets.**

### 34.2. What Is Still Missing Before Production?

- Canonicalizing route templates from OpenAPI/server routers.
- Checking scheme/host/IP/port after DNS resolution.
- Preventing redirects to non-allowlisted hosts.
- Combining method, path, role, tenant, and HTTP body classification.
- Rejecting requests with stateful query parameters.
- Forbidding token/input-vector mutation.
- Enforcing gateway request quotas.
- Verifying effective policy source (never PR-modifiable).
- Auditing duplicate/conflicting allowlist entries.
- Cross-checking actual ZAP requests against decision logs.
- Reconciling ZAP contexts, excludes, and scanner rule inventories.

## 35. Offline Python Lab: Safety Gate and Scan Completeness

The second lab models **decision logic when an active run finishes**, without calling ZAP. A zero-finding report proceeds only if all integrity and safety conditions pass.

### 35.1. Decision Function

```python
# training_active_scan_gate.py
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class ScanEvidence:
    authorization_verified: bool
    correct_target_revision: bool
    trusted_policy: bool
    gateway_quota_enforced: bool
    auth_healthcheck_passed: bool
    started: bool
    completed: bool
    required_rules_executed: bool
    required_operations_reached: bool
    report_valid: bool
    requests_seen: int
    request_cap: int
    unexpected_writes: int
    external_deliveries: int
    out_of_scope_requests: int
    overload_triggered: bool
    blocking_findings: int | None
    cleanup_verified: bool


def decide(e: ScanEvidence) -> str:
    if (
        e.unexpected_writes > 0
        or e.external_deliveries > 0
        or e.out_of_scope_requests > 0
        or e.overload_triggered
        or e.requests_seen > e.request_cap
    ):
        return "SAFETY_INCIDENT_STOP"

    if not e.authorization_verified or not e.trusted_policy:
        return "BLOCK_UNAUTHORIZED_OR_UNTRUSTED"

    if not e.gateway_quota_enforced:
        return "BLOCK_MISSING_HARD_CONTROL"

    if not e.correct_target_revision:
        return "BLOCK_TARGET_MISMATCH"

    if not e.auth_healthcheck_passed:
        return "BLOCK_AUTH_COVERAGE"

    if not e.started or not e.completed:
        return "BLOCK_ANALYSIS_INCOMPLETE"

    if not e.required_rules_executed or not e.required_operations_reached:
        return "BLOCK_COVERAGE_GAP"

    if not e.report_valid or e.blocking_findings is None:
        return "BLOCK_INVALID_REPORT"

    if e.requests_seen < 0 or e.request_cap <= 0:
        return "BLOCK_UNVERIFIED_REQUEST_METRICS"

    if e.blocking_findings < 0:
        return "BLOCK_INVALID_REPORT"

    if not e.cleanup_verified:
        return "BLOCK_CLEANUP_INCOMPLETE"

    if e.blocking_findings > 0:
        return "BLOCK_FINDINGS"

    return "PASS_WITH_VERIFIED_SCOPE"


def good_evidence(**changes) -> ScanEvidence:
    values = dict(
        authorization_verified=True,
        correct_target_revision=True,
        trusted_policy=True,
        gateway_quota_enforced=True,
        auth_healthcheck_passed=True,
        started=True,
        completed=True,
        required_rules_executed=True,
        required_operations_reached=True,
        report_valid=True,
        requests_seen=100,
        request_cap=200,
        unexpected_writes=0,
        external_deliveries=0,
        out_of_scope_requests=0,
        overload_triggered=False,
        blocking_findings=0,
        cleanup_verified=True,
    )
    values.update(changes)
    return ScanEvidence(**values)


class ScanGateTests(unittest.TestCase):
    def test_complete_clean_can_pass(self):
        self.assertEqual(
            decide(good_evidence()), "PASS_WITH_VERIFIED_SCOPE"
        )

    def test_one_unexpected_write_stops(self):
        self.assertEqual(
            decide(good_evidence(unexpected_writes=1)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_external_delivery_stops(self):
        self.assertEqual(
            decide(good_evidence(external_deliveries=1)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_out_of_scope_request_stops(self):
        self.assertEqual(
            decide(good_evidence(out_of_scope_requests=1)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_overload_stops(self):
        self.assertEqual(
            decide(good_evidence(overload_triggered=True)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_cap_overrun_stops(self):
        self.assertEqual(
            decide(good_evidence(requests_seen=201, request_cap=200)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_unverified_authorization_blocks(self):
        self.assertEqual(
            decide(good_evidence(authorization_verified=False)),
            "BLOCK_UNAUTHORIZED_OR_UNTRUSTED",
        )

    def test_missing_gateway_quota_blocks(self):
        self.assertEqual(
            decide(good_evidence(gateway_quota_enforced=False)),
            "BLOCK_MISSING_HARD_CONTROL",
        )

    def test_wrong_target_blocks(self):
        self.assertEqual(
            decide(good_evidence(correct_target_revision=False)),
            "BLOCK_TARGET_MISMATCH",
        )

    def test_expired_auth_blocks(self):
        self.assertEqual(
            decide(good_evidence(auth_healthcheck_passed=False)),
            "BLOCK_AUTH_COVERAGE",
        )

    def test_timeout_is_not_clean(self):
        self.assertEqual(
            decide(good_evidence(completed=False)),
            "BLOCK_ANALYSIS_INCOMPLETE",
        )

    def test_missing_rules_is_coverage_gap(self):
        self.assertEqual(
            decide(good_evidence(required_rules_executed=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_missing_operation_is_coverage_gap(self):
        self.assertEqual(
            decide(good_evidence(required_operations_reached=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_invalid_report_blocks(self):
        self.assertEqual(
            decide(good_evidence(report_valid=False)),
            "BLOCK_INVALID_REPORT",
        )

    def test_unknown_count_blocks(self):
        self.assertEqual(
            decide(good_evidence(blocking_findings=None)),
            "BLOCK_INVALID_REPORT",
        )

    def test_cleanup_failure_blocks(self):
        self.assertEqual(
            decide(good_evidence(cleanup_verified=False)),
            "BLOCK_CLEANUP_INCOMPLETE",
        )

    def test_blocking_finding_blocks(self):
        self.assertEqual(
            decide(good_evidence(blocking_findings=1)),
            "BLOCK_FINDINGS",
        )

    def test_zero_cap_blocks_even_if_requests_seen_zero(self):
        self.assertEqual(
            decide(good_evidence(requests_seen=0, request_cap=0)),
            "BLOCK_UNVERIFIED_REQUEST_METRICS",
        )


if __name__ == "__main__":
    unittest.main()
```

Command learners can run after saving the file **in an isolated lab**:

```bash
python -m unittest -v training_active_scan_gate
```

This is a **hypothetical policy**: organizations may order responses differently, yet **must never declare clean results from incomplete outcomes**. Booleans and counters are trustworthy only when sourced from **protected CI/gateway/scanner/monitoring**, never PR-declared YAML.

### 35.2. Model Limitations

- Does not track p95 or multi-window trends.
- Does not check per-route/role request caps.
- Does not check malicious retry/idempotency semantics.
- Does not detect orphaned ZAP jobs.
- Does not prove real external deliveries are mocked.
- Lacks digital attestations.
- Does not verify reviewers.
- Does not auto-revoke tokens/clean up.
- Does not classify false positives.
- Does not turn policy declarations into enforcement.

**The tests' value lies in checking reasoning invariants**, not replacing valid staging integration tests.

## 36. Responding When Active Scan Causes Unexpected Side Effects

A scan can sit well inside its request budget and still trigger an incident: e.g., a single HTTP request sends a real email or triggers deletion. Priority belongs to **safety and preserving evidence**, not letting the scan finish.

### 36.1. Response Runbook

1. **STOP:** trigger ZAP stop/cancel and block the scan identity at the gateway.
2. **Contain:** cut egress, disable test routes, or revoke temporary tokens if needed.
3. **Notify:** alert on-call service engineers, AppSec, SRE, and owner per incident policy.
4. **Preserve:** keep policy revision, run ID, time window, request counts, and redacted logs.
5. **Identify:** which operation/role/rule/request caused the side effect.
6. **Assess:** which data was created/edited/deleted, which queues remain active, and what external deliveries occurred.
7. **Prevent secondary effects:** pause fake/test workers and cancel queued jobs belonging to the owner.
8. **Recover:** restore scoped fixture/DB snapshots—never delete shared data via wildcards.
9. **Revoke:** revoke test sessions/tokens and access.
10. **Verify:** confirm scanner/proxy stopped sending requests and app health normalized.
11. **Triage findings:** collected alerts still get reviewed; mark scan partial/incident.
12. **Review policy:** identify the missing guard and add tests plus approval before rerunning.

### 36.2. Do Not Wipe All Evidence During Cleanup

During an incident, "delete everything immediately" cleanup can destroy root-cause evidence. Separate:

- **Stop traffic** immediately.
- **Secure/redact evidence** per incident rules.
- **Remove/reconcile temporary resources** once evidence is safely preserved.
- **Repair app/data state** per runbook.
- **Gate status** is `SAFETY_INCIDENT_STOP` or equivalent; never convert to PASS.

### 36.3. Postmortem Analysis Example

**Scenario:** `GET /api/export/preview` was misclassified `READ-PURE`. Under load, the route actually spawns background export jobs; the scanner generated 300 jobs.

**Likely root causes:**

- GET side effects were never reviewed.
- No per-operation queue budget existed.
- Active policy used broad URL paths.
- No mock worker or isolated test queue existed.
- Stop conditions watched only 5xx, ignoring queue growth.

**Remediation:** reclassify `READ-STATEFUL`, exclude from generic active, mock the export queue, add a queue canary and approval, and use targeted integration tests. Never simply drop attack strength and immediately retry.

## 37. Audit Log and Post-Run Decision Record Template

Records must link **authorization, scan policy, target artifact, actual execution, side effects, findings, and cleanup**.

### 37.1. Training Report Template

```yaml
# Internal, NOT ZAP/Automation Framework schema.
active_scan_run_report:
  run_id: "training-zap-028"
  service: "synthetic-orders-api"
  environment: "isolated-staging"
  authorization:
    ticket: "record-approved-ticket"
    approved_by: "verified-identity"
    valid_at_run_time: false

  identity:
    source_revision: "record-commit"
    deployment_image_digest: "record-staging-image"
    zap_version: "record-zap-and-addon-versions"
    scan_policy_digest: "record-trusted-policy"
    context_revision: "record-context"
    test_principals: ["buyer-a-test"]

  scope:
    host_allowlist: ["staging.example.test"]
    expected_operations:
      - "GET /api/products"
      - "GET /api/orders/{id}"
    observed_operations: []
    intentionally_excluded:
      - operation: "POST /api/payments/charge"
        reason: "payment-side-effect"
        alternative: "fake-gateway-integration-test"
      - operation: "POST /api/exports"
        reason: "async-fanout"
        alternative: "mock-queue-regression"

  policy:
    active_rule_ids: "record-actual-list"
    attack_strength: "record-actual-setting"
    alert_threshold: "record-actual-setting"
    input_vectors: "record-actual-setting"

  budget:
    request_cap: 450
    observed_requests: null
    concurrency_cap: 1
    peak_concurrency: null
    5xx_baseline: "NOT_MEASURED"
    unexpected_writes: "NOT_MEASURED"
    external_deliveries: "NOT_MEASURED"

  execution:
    started: false
    completed: false
    required_rules_executed: false
    auth_healthcheck_passed: false
    report_valid: false
    status: "NOT_RUN"

  findings:
    raw: null
    suppressed: null
    confirmed: null
    false_positives: null
    inconclusive: null
    blocking: null

  cleanup:
    scanner_stopped: false
    gateway_closed: false
    test_tokens_revoked: false
    fixtures_reconciled: false
    state: "NOT_VERIFIED"

  decisions:
    analysis_integrity: "NOT_VERIFIED"
    safety: "NOT_VERIFIED"
    findings: "NOT_EVALUATED"
    overall: "ANALYSIS_INCOMPLETE"

  evidence:
    redacted_report_digest: null
    traffic_counter_source: "gateway-or-proxy"
    monitor_source: "staging-observability"
    reviewer: "NOT_ASSIGNED"
    limitations: ["This is an unexecuted training example"]
```

The `false`, `null`, and `NOT_RUN` values are deliberate: **this lesson does not claim a scan was executed**. Real run reports must populate observed values rather than copying `approved_by` and treating it as approved.

### 37.2. Post-Active-Scan Reports Must State Limitations

Reasonable phrasing:

> "ZAP targeted scan under policy revision X completed across four approved GET operations of staging build Y as synthetic buyer A, within request quotas and with zero unexpected state mutations observed. Two write operations were excluded and covered by dedicated integration regressions. One alert is under triage; no conclusion applies to out-of-scope routes."

Never write: "0 alerts = application has no vulnerabilities."

## 38. Twenty Scenarios on Policy Selection and Impact Control

### Scenario A — "GET Only, So Safe"

`GET /exports` generates files and queue jobs.

**Assessment:** `READ-STATEFUL`, no generic active scanning. Test with fake queue integration or scoped targets after approval.

### Scenario B — "Low Strength, So Harmless"

A rule sends requests to `POST /orders`, creating orders despite low strength.

**Assessment:** Side effects depend on the operation; strength does not guarantee read-only behavior. Exclude and use fixture tests.

### Scenario C — "High Threshold Will Send Fewer Requests"

An admin raises thresholds to "go easy on the service."

**Assessment:** Thresholds tune alerts, **not hard request caps**. Require gateway quotas and real benchmarks.

### Scenario D — "OpenAPI Lists the Route, So It Was Scanned"

The API description includes `GET /orders/{id}`, yet ZAP lacks a valid bearer token.

**Assessment:** Listed/discovered, yet unreached/untested. Record auth gap.

### Scenario E — "HTTP 403 Proves BOLA Is Blocked"

Both A→A1 and A→B2 return 403 due to invalid CSRF.

**Assessment:** A broken deny-all harness fails open in reasoning—negative tests do not prove owner guards. Require positive control A→A1.

### Scenario F — "Scan as Admin to Reach All Routes"

Admin can delete users and issue refunds; ZAP plans to active-scan the whole site tree.

**Assessment:** Inappropriate; use least-privilege role runs, exclude destructive routes, and run isolated manual tests if needed.

### Scenario G — "Regex Matches Only example.test"

The regex also matches hostname `staging.example.test.evil.invalid`.

**Assessment:** Exact host parsing and network deny; never rely on substrings.

### Scenario H — "Total Requests Under 200, So Fine"

A single request triggers a real outbound email.

**Assessment:** `SAFETY_INCIDENT_STOP`; total count does not remove side-effect risk.

### Scenario I — "CI Timeout Stopped the Scanner"

The runner was killed, yet a ZAP daemon on another host keeps sending requests.

**Assessment:** Cancel orchestration, cut network access, enforce lease TTLs, and use independent reconcilers.

### Scenario J — "Scanner Reported Zero Errors, So Coverage Suffices"

ZAP's active stage finished on the login page without reaching APIs.

**Assessment:** Authenticated operation coverage gap, not PASS.

### Scenario K — "Full Scan Is Always Better Than Baseline"

Full active hits queues/payments automatically; baseline found header issues.

**Assessment:** Choose techniques by risk/safety; avoid full active without sandboxes and caps.

### Scenario L — "Empty Report Means Zero Issues"

The ZAP JSON parser failed; a script caught the exception and returned `[]`.

**Assessment:** `INVALID_REPORT`, block the gate, never synthesize zero.

### Scenario M — "ZAP Found XSS via JSON Reflection"

The alert comes from seeing input echoed in JSON; the browser never executes it.

**Assessment:** Insufficient XSS proof; triage source/browser context with negative controls.

### Scenario N — "Session Renews Infinitely"

The login flow mints a new token on every retry, generating hundreds of audit events.

**Assessment:** Cap auth attempts and identity resources; stop on login storms.

### Scenario O — "New Policy Adds Many Rules"

All rules are enabled, yet the scope contains no matching parameters.

**Assessment:** Rule count does not equal executed coverage. Record effective input vectors and operations.

### Scenario P — "DAST Passed, So No SAST Needed"

A feature flag is off in staging while source code holds an unsafe outbound URL fetch.

**Assessment:** ZAP never exercised that path; use Semgrep/CodeQL and config reviews to catch source risks.

### Scenario Q — "BOLA Without a ZAP Alert"

Fixture-backed A/B tests confirm A can read B2.

**Assessment:** Treat as a real vulnerability; log the scanner automation gap and add API ownership regressions.

### Scenario R — "429 Rate Limit Proves Strong Protection"

Most active probes hit 429 before reaching the handler.

**Assessment:** Rate limiting has operational value, yet **coverage is incomplete**; never count 429s as negative security results.

### Scenario S — "Skip Data Cleanup Since Everything Is Test Data"

Export jobs pile up over days and clog the queue.

**Assessment:** Cleanup/TTL and reconcilers are mandatory; state `CLEANUP_INCOMPLETE`.

### Scenario T — "Low Risk Means No Need to Look"

A Low alert hits an admin/sensitive-resource exposure context.

**Assessment:** Tool severity never replaces business risk assessment; triage by asset/exposure/impact.

### 38.1. Grouping Four Failure Categories

For each scenario, classify:

- **Safety violation:** caused side effects, out-of-scope traffic, or overload.
- **Coverage/integrity failure:** tool missed scope/lost auth/invalid report.
- **Detection/triage uncertainty:** whether an alert is true or false remains unclear.
- **Governance failure:** someone altered policy/thresholds without approval.

Many scenarios span multiple categories—for example, A combines **classification error** with **side-effect risk**.

## 39. Practice Exercise: Designing a ZAP Scan Policy for `orders-api`

A team operates:

- `orders-api` Java/Spring Boot, PostgreSQL.
- REST operations for buyer/support/admin.
- A queue-based export worker.
- Payment/webhook/email integrations.
- Ephemeral staging, synthetic data, mock payment, and fake SMTP.
- ZAP running from CI on a dedicated runner.
- Repo also uses Semgrep/CodeQL for source scanning.

### 39.1. Twelve Operations to Classify

| ID | Operation | Role | Risk Hint |
| --- | --- | --- | --- |
| O1 | `GET /api/health` | public | Read-pure |
| O2 | `GET /api/products` | public | Search load |
| O3 | `GET /api/orders/{id}` | buyer | Object ownership |
| O4 | `GET /api/orders/search` | buyer | Query cost |
| O5 | `POST /api/orders` | buyer | Create |
| O6 | `PATCH /api/orders/{id}` | buyer | State mutation |
| O7 | `POST /api/orders/{id}/pay` | buyer | Fake payment yet stateful |
| O8 | `POST /api/exports` | support | Async fan-out |
| O9 | `GET /api/exports/{id}/download` | support | Sensitive download |
| O10 | `DELETE /api/admin/users/{id}` | admin | Destructive |
| O11 | `POST /api/webhooks/test` | admin | External callback |
| O12 | `GET /api/me` | authenticated | Identity healthcheck |

### 39.2. Learner Tasks

1. Classify each operation as `READ-PURE`/`READ-STATEFUL`/`WRITE`/`UNKNOWN`.
2. Decide which operations allow passive seed, A1 targeted, or generic active exclusion.
3. Define role/tenant/test object fixtures.
4. Identify query/parameter vectors that must not be fuzzed.
5. Select an active rule subset whose documentation needs review.
6. Set request/concurrency/time budgets with rationale.
7. Design a hard gateway quota independent of ZAP.
8. Define stop conditions for 5xx, auth, queues, writes, and external egress.
9. Create 2 positive and 2 negative session/operation checks.
10. Identify SAST/CodeQL/manual tests covering what cannot be active-scanned.
11. Define cleanup leases/owner tags and final-state checks.
12. Produce an honest decision record describing tested scope.

### 39.3. Guided Answers

- O1 can use passive or limited active once confirmed harmless.
- O2/O4 active only with quotas and search-cost/caching checks.
- O3 requires fixtures, auth/session, and owner oracles; never assume ZAP auto-tested BOLA.
- O5–O8 are write/async, so exclude from generic active; use isolated integration sandboxes.
- O9 downloads require data redaction and scoped authorization; usually controlled targeted tests, not broad fuzzing.
- O10 destructive is denied.
- O11 must block external delivery, usually excluded.
- O12 is an identity control; avoid fuzzing/session mutation.
- SAST supplements injection/SSRF/dataflow and auth guard patterns.
- ZAP passive helps check headers/cookies.
- Clean results on read-only operations never prove mutation endpoints are safe.

### 39.4. Challenge Question

A learner wants to enable active scan on `POST /orders` because "payments are already mocked." Ask:

- Does order creation enqueue real jobs or send emails?
- Are idempotency keys and rollback present?
- Does cleanup track all background tasks?
- Is the request budget sufficient?
- Are there lower-risk alternative tests?
- Did an authorized approver consent to this scan type?

**Mocking payment removes only one kind of impact**; it does not automatically turn a create operation into `READ-PURE`.

## 40. Rules for Choosing Between Active Scan and Alternative Checks

A practical workflow chooses **the lowest-risk technique that still supplies sufficient evidence**.

### 40.1. Decision Matrix

| Condition | Recommended Technique |
| --- | --- |
| Headers/cookies only need observation | ZAP passive/HTTP integration tests |
| Read-only GET query, bounded, valid auth | Targeted active with rule subset and hard quota |
| SQL construction in source | Semgrep/CodeQL + unit/integration tests |
| SSRF/outbound behavior | Source review + fake outbound/egress-blocked sandbox |
| Multi-tenant BOLA | A/B API tests with object ownership oracle |
| Stateful order creation | Integration tests with fake dependencies + rollback |
| Payment/refund | Mock-only tests, usually no generic active |
| Bulk delete/privileged admin | Separate manual review/isolated tests, no auto-fuzz |
| Async exports | Fake queue/worker integration |
| Production-only feature | Config/source review and staging parity plan |
| Path with unknown side effects | **Default deny active** until reviewed |
| Lacking explicit target permission | **Do not scan** |
| CI scanner error or auth gap | **INCOMPLETE**, fix harness |
| Report shows real finding | Triage and remediate; preserve evidence |
| Policy altered to lower alerts | Governance review, not fake remediation |

### 40.2. Structured Trade-Off Example

Compare:

- **Option A:** Passive ZAP plus source analysis only—very low risk, yet misses some dynamic runtime behaviors.
- **Option B:** A + targeted active on read-only queries—extra findings at higher runtime/staging cost.
- **Option C:** Full active across all operations—hits more paths yet risks state mutations.

Option C is valid only if **authorization and mandatory safety controls** are proven for every operation; if destructive paths cannot be isolated, C is **ineligible** before even scoring detection.

A sensible choice is usually **B + dedicated integration tests** for operations unsafe for active scanning, instead of forcing one scanner to probe every behavior.

## 41. End-of-Lesson Self-Check Questions

1. How does active scan differ from passive scan, and why can passive workflows still cause side effects?
2. Why does lowering attack strength fail to make a dangerous POST safe?
3. Why is alert threshold not a request-limiting mechanism?
4. Does importing a URL from OpenAPI mean it has been tested?
5. How do you verify ZAP is genuinely authenticated as buyer A?
6. Why does HTTP 403 alone not prove BOLA is blocked?
7. Why might a GET route require active-scan exclusion?
8. Which input vectors should generally be shielded from indiscriminate fuzzing?
9. Distinguish request budget estimates, scanner soft limits, and gateway hard caps.
10. Why is `maxAlertsPerRule` not equivalent to `maxRequestsPerRule`?
11. If the CI tool times out while the daemon stays alive, which protection layers are needed?
12. One request triggers a real email while still under quota; what must happen?
13. Why are synthetic accounts/tenants and data resets necessary?
14. Can a security scan hitting 429 across all routes PASS?
15. Is a High risk / Low confidence ZAP alert a verified exploit?
16. When should you use Semgrep/CodeQL instead of increasing active scan intensity?
17. Does excluding an operation from active scan mean "no security testing needed"?
18. Should an admin identity be used for all ZAP scans?
19. If the scanner crashes after spotting an earlier issue, how should that be handled?
20. Why must cleanup status be tracked separately from scan completion?
21. What must appear in an active scan authorization record?
22. A CI job passes using a policy revision chosen by the PR itself—is the verdict trustworthy?
23. If an active rule is enabled yet never executes, is that bug class tested?
24. When can you write "0 findings in scanned scope" rather than "completely secure"?

### 41.1. Guided Answers

1. Active sends extra probes; passive reads traffic, yet traffic generation/crawling can still mutate state.
2. Even a single request can trigger a write or payment.
3. Thresholds tune per-rule alerting, not throttling guarantees.
4. No; requires reached, tested, and complete evidence.
5. `/api/me` + positive own-object control and session validity checks.
6. A broken deny-all from CSRF/auth failure also returns 403.
7. GETs can trigger exports, logouts, read-receipt updates, or expensive queries.
8. Tokens, cookies, CSRF, idempotency keys, payment IDs, binary uploads, tenant IDs.
9. Estimates forecast; scanner options vary by support; gateways enforce hard blocks.
10. Alert count differs from probe count.
11. Egress blocks, lease TTLs, independent reconcilers, token revocation.
12. Stop/contain/incident immediately rather than waiting on quota.
13. Prevent leaking real data and enable deterministic reconciliation/cleanup.
14. No; auth/throttle coverage gap.
15. No; needs triage evidence/ground truth.
16. For source-level weaknesses or when runtime testing cannot be made safe.
17. No; use integration/manual/SAST alternatives.
18. No; use least-privilege role-specific contexts.
19. Retain the finding and mark the run partial/incomplete.
20. Scanner may complete while data/jobs/credentials remain behind.
21. Hosts, operations, roles, modes, budgets, prohibited actions, owner, expiry, stop/cleanup.
22. No; requires trusted policy/evaluator and independent approval.
23. No; rule enabled does not prove execution.
24. Only when target, auth, rules, scope, reports, safety, and cleanup all have evidence and explicit limitations.

## 42. Pre-Scan, Runtime, and Post-Scan Active Scan Checklist

### A. Before Choosing an Active Policy

- [ ] **Authorization record** exists with host, window, approver, and on-call owner.
- [ ] Target is an authorized environment; staging uses synthetic data.
- [ ] Source/image/config revisions verified; not testing the wrong product.
- [ ] Operation inventory built by method, route, role, tenant, and side effects.
- [ ] Unknown and destructive operations are **default deny**.
- [ ] Active rule selection table uses real rule IDs from the running ZAP version.
- [ ] Rule descriptions, attack strength, and alert threshold semantics reviewed.
- [ ] Allowed and disallowed input vectors defined.
- [ ] Contexts/auth/sessions and least-privilege test users configured.
- [ ] Positive controls exist for accounts, handlers, and tenant scopes.
- [ ] Alternative tests cover payments, exports, deletes, and business workflows.
- [ ] Egress deny/callback mocking plan in place.
- [ ] Not running full active simply because the tool offers it.

### B. Before Clicking Run

- [ ] Gateway enforces host/method/route allowlists.
- [ ] Request quotas tested with sample traffic.
- [ ] Concurrency, delay, and duration limits approved.
- [ ] Baseline 5xx/latency/CPU/DB/queue metrics recorded.
- [ ] Stop switch exists and operators know how to use it.
- [ ] Payment/email/webhook/queue integrations mocked or blocked.
- [ ] Synthetic data, accounts, and rollback/reset plans prepared.
- [ ] Scanner credentials have TTLs and least-privilege scope.
- [ ] Reporting artifacts enforce redaction and access control.
- [ ] Effective Context/scan policy verified inside ZAP.
- [ ] Canary tested on one operation/rule subset.
- [ ] Cleanup leases/TTLs exist independently of the runner.

### C. During Execution

- [ ] Monitor actual requests through the gateway.
- [ ] Monitor requests/minute, concurrency, and rate limits.
- [ ] Monitor 5xx, 429, 401, and 403 per route.
- [ ] Monitor p95 latency and DB/queue load.
- [ ] Monitor unexpected writes, external deliveries, and storage growth.
- [ ] Confirm sessions/CSRF remain active.
- [ ] Stop if any stop condition trips.
- [ ] Never raise strength or quotas to override monitoring signals.
- [ ] Never follow redirects outside the allowlist.
- [ ] Record run ID/policy revision and rule execution status.
- [ ] Keep raw tokens/PII out of public logs.

### D. After Execution

- [ ] Scanner stopped and further traffic blocked.
- [ ] Report format valid and matched to run/target.
- [ ] Required operations genuinely reached/tested.
- [ ] Rules finished cleanly without fatal errors or uncovered stages.
- [ ] Raw alerts stored separately from suppressed/normalized counts.
- [ ] Risk/confidence reviewed against evidence; auto alerts not treated as TPs.
- [ ] List of FPs, inconclusives, and verified root causes recorded.
- [ ] Exclusions logged as limitations alongside alternative tests.
- [ ] Test tokens/cookies revoked.
- [ ] Queue/DB/storage fixtures reconciled with owners.
- [ ] Ephemeral environments and ZAP sessions cleaned up or ticketed.
- [ ] Safety decision and scan integrity decision stored separately.
- [ ] Quality gate does not pass on incomplete scans or safety breaches.
- [ ] Needed policy changes have independent reviewers and regression tests.

## 43. Short Runbook Template for Controlled Scan Tickets

```text
RUN IDENTIFIER:
SERVICE / TARGET BUILD:
STAGING HOST/PORT:
APPROVED OWNER / TIME WINDOW:
RUNNER / SCANNER IDENTITY:
ZAP VERSION AND ADD-ONS:
TRUSTED SCAN POLICY DIGEST:
CONTEXT / USERS / ROLES:
ALLOWED OPERATIONS:
DENIED OPERATIONS:
APPROVED ACTIVE RULE IDS:
ATTACK STRENGTH / ALERT THRESHOLD:
INPUT VECTORS ALLOWED:
REQUEST CAP / ROUTE QUOTAS:
CONCURRENCY / DELAY / TIME LIMIT:
AUTH AND CSRF HEALTHCHECK:
SYNTHETIC DATA / MOCK INTEGRATIONS:
NETWORK / GATEWAY HARD ENFORCEMENT:
STOP CONDITIONS / ON-CALL OWNER:
CLEANUP LEASE AND RECONCILER:
EXPECTED COVERAGE:
ACTUAL COVERAGE:
SCANNER COMPLETION:
SAFETY EVENTS:
RAW / VERIFIED FINDINGS:
FALSE POSITIVES / INCONCLUSIVE:
CLEANUP VERIFICATION:
FINAL DECISION AND LIMITATIONS:
```

Every field requires run-specific facts; never write `N/A` on mandatory prerequisites to dodge answering. If an essential field is unknown, **do not launch the active scan**.

### 43.1. Appropriate Final Summary Statement

Possible conclusion phrasing:

> "We completed a targeted active scan across approved GET operations of staging build X, as synthetic buyer A, under policy Y and request budget Z, with zero out-of-bounds side effects detected. Findings were triaged against evidence. Order-creation, payment, and export operations were excluded from active scanning and verified via separate integration tests. Conclusions do not apply to out-of-scope routes or functions."

In live operations, substitute X/Y/Z from **trusted evidence**; never copy templates as though executed.

## 44. Summary: Active Scan Adds Value Only Within Clear Boundaries

- **ZAP active scan probes running apps** and can cause side effects; passive workflows can also emit traffic via discovery and login.
- **Select policies by rule, operation, and side-effect class**, never by "enable the most rules" or maximum strength.
- **Attack strength** and **alert threshold** serve distinct purposes and never replace sandboxes, quotas, or testing authorization.
- **Context and URL regexes are insufficient for safety** without method/route/role-aware gateway enforcement and network allowlists.
- **Accurate auth/CSRF and operation reachability** are prerequisites for meaningful DAST.
- **Request budgets, concurrency, timeouts, health monitoring, and stop switches** must be enforced independently; even one request can cause unacceptable impact.
- **Isolated staging, fake integrations, synthetic data, leases/TTLs, and cleanup verification** are core parts of active scan design, not afterthoughts.
- **Zero alerts does not equal zero vulnerabilities**; require scan integrity, actual coverage, report validity, and triage.
- **Semgrep/CodeQL and API regression tests** cover source code, object-level authorization, and stateful business logic that ZAP should not auto-fuzz.
- **CI/CD must fail closed on missing scans, unsafe effects, or cleanup failures**, while preserving already observed findings.
- **A good active scan policy is defined by authorized boundaries and evidence-backed risk reduction**, not sent payload counts or green dashboard badges.
