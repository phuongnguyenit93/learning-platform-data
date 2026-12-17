# Defining Blocking Criteria Based on Risk and Confidence

## 1. A security quality gate is more than counting alerts

A **security quality gate** is a set of conditions checked before permitting an action such as merging a pull request (PR), cutting a release, or deploying an application. In DevSecOps, a gate typically ingests results from **SAST (Static Application Security Testing)** tools such as **Semgrep and CodeQL**, from **DAST (Dynamic Application Security Testing)** tools such as **OWASP ZAP**, alongside review evidence, security functional tests, and environment state.

A policy like *"block if there is at least one High alert; otherwise pass"* is simple, yet easily wrong in both directions:

- **False blocking:** A rule assigns High to an `innerHTML` that only uses a constant string, or ZAP warns on a header on a public resource without the described impact.
- **False passing:** A scan returns `0 alerts` due to failed login, missing CodeQL modules, Semgrep scanning only half the repository, or DAST pointing at an older deployment.
- **Masking backlog debt:** A team silences or baselines all alerts to avoid red CI, including verified severe vulnerabilities.
- **Equating certainty with severity:** Low rule confidence does not mean impact upon exploitation is low; conversely, high confidence on a minor configuration finding does not automatically make it an urgent priority.

In the **Quality Gates** chapter of **DEVSECOPS_SAST_DAST**, the goal is to design a **risk- and confidence-based** gate: distinguishing flaw nature, exposure, asset impact, actual evidence, triage state, coverage, and tool limitations. A good gate not only says **PASS/FAIL**—it states **why**, **what was checked**, **what was not checked**, and **who is accountable**.

**After this lesson, learners can:**

1. Distinguish **risk, severity, impact, exploitability, exposure, confidence, priority**, and **scan coverage**.
2. Build a decision table for **PASS, FAIL, NEEDS_REVIEW, BLOCKED** across PRs and releases under transparent policy.
3. Evaluate SAST/DAST findings based on evidence rather than trusting scanner labels alone.
4. Control **source commit, artifact digest, deployment, ruleset, and environment** before applying a risk gate.
5. Handle legacy baselines, false positives, accepted risk, and time-bound exceptions.
6. Design test cases, decision logs, and CI/CD integrations for **Semgrep, CodeQL, and ZAP** without producing "false greens."

## 2. Terminology: non-interchangeable decision axes

| Concept | Question to answer | Example |
|---|---|---|
| **Finding/alert** | What signal did the scanner observe? | Semgrep reports an `innerHTML` assignment |
| **Vulnerability** | Is there a real weakness violating policy? | Untrusted query data reaches a DOM sink |
| **Technical severity** | Given suitable conditions, what is the technical severity? | High due to bypassing document read access controls |
| **Business impact** | Which data, accounts, or operations are affected? | Reading customer records from another tenant |
| **Exploitability** | What preconditions does the attack path require? | Regular user must log in and know an object ID |
| **Exposure** | How broadly reachable is the surface? | Internet, VPN, staging, or internal job only |
| **Confidence** | How strong is the evidence for a specific conclusion? | Cross-tenant marker observed in an API test |
| **Risk** | Actual danger given asset, threat, and controls? | High impact, common access path |
| **Priority** | What must be done first, by whom, and when? | Block release and fix guard before deployment |
| **Coverage** | Which routes/files/roles/states were actually checked? | CodeQL covers all modules; ZAP reached authenticated APIs |
| **Policy exception** | Who may accept which risk, and until when? | Approved exception scoped to service with expiry |

**High confidence does not equal high risk.** A missing header on a public static page may be confirmed with certainty yet carry low impact. **Low confidence also does not equal low risk.** A flow from untrusted input to system command execution may require urgent verification even if the rule cannot model every guard.

### 2.1. Proper order of reasoning

Ask: *"What weakness exists, what conditions does it require, which assets does it affect, how far has it been proven, and how should the gate respond?"* Do not use an arbitrary `risk_score` to obscure all those questions. A system may use CVSS or an internal quantitative method, but it **must explain value sources and unknown fields**.

## 3. Two primary axes: risk level and evidence certainty

An understandable design places **risk tier** and **evidence confidence** as two separate fields:

| Illustrative risk tier | Practical meaning | Examples to examine |
|---|---|---|
| **CRITICAL** | Severe impact on critical assets, trust boundaries, or core business workflows | Multi-tenant data reads, admin role tampering, unauthorized payment processing |
| **HIGH** | Significant impact or strong attack path with more bounded blast radius | Injection to private data, unauthorized workflow state transition |
| **MEDIUM** | Conditional risk, limited assets, or important defense-in-depth | Missing secondary guard on a route already protected by another layer |
| **LOW** | Minor impact within the current threat model | Header hardening on public resources with no sensitive data |
| **UNASSESSED** | Insufficient information to score the risk tier | Unknown what data the response contains or which actors can invoke it |

These tiers are **illustrative categories**, not CVSS scores or formally published standards. Organizations must tie them to data classification, scoring methodology, legal/contractual obligations, and SLAs.

| Illustrative confidence tier | Evidence | What **cannot** yet be claimed |
|---|---|---|
| **CONFIRMED** | Runtime test or code+invariant proves policy-violating behavior in specific scope | Cannot automatically infer every tenant/route is affected |
| **HIGH_CONFIDENCE** | Source–sink and preconditions well reviewed, but lacking a full impact oracle | Do not record "loss has occurred" |
| **NEEDS_VALIDATION** | Suspicious rule/pattern or response, lacking guard/role/context | Do not assert a real vulnerability |
| **DISPROVED_IN_SCOPE** | Evidence proves the alert's assumption is false in the evaluated path and build | Cannot conclude other code or versions are safe |

**Do not equate scanner-emitted confidence with post-triage confidence.** A high-precision CodeQL query may still depend on an unenabled feature flag; ZAP reporting "High confidence" on a real header does not confirm business impact.

### 3.1. Interpreting both dimensions together

A `CRITICAL + NEEDS_VALIDATION` alert typically leads to **mandatory time-bound review or temporary gate blocking per policy**, never passing automatically just because confidence is not yet high. A `LOW + CONFIRMED` finding is usually logged as a hardening ticket and may pass a PR if it does not violate a mandatory baseline. A `CRITICAL + CONFIRMED` finding is a strong blocking candidate, even if it resides in legacy code.

## 4. From scanner signal to security decision

```mermaid
flowchart TD
    A["Semgrep / CodeQL / ZAP alert"] --> B["Verify scan identity and coverage"]
    B --> C{"Scan valid and on right target?"}
    C -- "No" --> X["BLOCKED / INCOMPLETE"]
    C -- "Yes" --> D["Identify asset, actor, source, sink"]
    D --> E["Exploit preconditions + guards + impact"]
    E --> F["Assign risk tier and confidence separately"]
    F --> G{"Sufficient evidence per policy?"}
    G -- "Not yet" --> R["NEEDS_REVIEW + owner + deadline"]
    G -- "Sufficient" --> H{"Exceeds blocking threshold?"}
    H -- "Yes" --> I["FAIL: fix or containment / approved exception"]
    H -- "No" --> J["PASS within scope, store tracked finding"]
```

In this diagram, **NEEDS_REVIEW is not an implicit PASS**: release mechanics must specify whether the review temporarily blocks, requires an approver, or can be tracked later with a deadline. **BLOCKED** means the gate lacks trustworthy evidence to decide, unlike **FAIL** where an issue has been verified.

## 5. Impact: identifying what actually needs protection

Use the **Confidentiality–Integrity–Availability (CIA)** model alongside business assets:

| Asset | Confidentiality | Integrity | Availability |
|---|---|---|---|
| **Customer data** | Unauthorized reading of profiles/orders | Altering personal data, prices, or owners | Unable to access/recover data |
| **Accounts/sessions** | Leaking session tokens or recovery data | Unauthorized role/MFA/email change | Legitimate users locked out |
| **Business workflows** | Leaking contracts, internal pricing | Bypassing payment/refund approval | Halting order intake/reconciliation |
| **Infrastructure/ops** | Leaking secrets/configs | Unauthorized deployment/config edits | Partial outage of critical service |

Minimum questions:

1. Is the **data** public, internal, customer confidential, or secret?
2. Is the **actor** anonymous, regular user, another tenant, support/admin, or internal job?
3. Is the proven **blast radius** one record, one user, multiple tenants, or the entire service?
4. Is there a confirmed **side effect** in the database, queue, or state machine, or only an HTTP response?
5. Has the data/application owner confirmed **business impact**, or is it still a hypothesis?
6. Are there **enforced compensating controls** (authz, CSP, WAF, rate limits, isolation)?

**Use synthetic markers to prove impact**, never collecting real out-of-scope data. If Alice reads Carol's order marker from another tenant, there is evidence of a confidentiality breach *in the fixture*. Do not assert that all production data was exfiltrated.

## 6. Exploitability and exposure: looking beyond CVSS

For a gate to be meaningful, distinguish **technical feasibility** from **current exposure**.

| Factor | Examples that may raise risk | Examples that bound risk |
|---|---|---|
| **Required privileges** | Anonymous or regular user | Strictly controlled admin only |
| **Attack path** | Public endpoint feeds input to sink | Code runs only in a one-off migration |
| **Victim interaction** | Zero user action needed | Requires user click in a rare flow |
| **Feature availability** | Flag enabled for all tenants | Flag disabled in current deployment |
| **Data exposure** | Returns private data or secrets | Returns public catalog only |
| **Compensating control** | Guard bypassed or missing | Verified authentication + object policy |
| **Deployment reachability** | Internet-facing production | Lab-only, absent from releases |
| **Threat activity** | Evidence of active exploitation on related product | No intel yet; does not mean 0 |

**Be cautious of "internal network only."** Private networks may reduce exposure but do not replace authorization checks. Assess insider risk, compromised services, service-to-service auth, and actual network reachability.

### 6.1. Do not multiply labels into pseudo-precise scores

A naive formula `risk = impact × likelihood × confidence` can mislead when values are **qualitative labels**. Low confidence can push an extremely dangerous flaw down to a low score; the right action is usually **escalate verification** rather than automatically discounting potential consequences.

If an organization uses a risk score, it must define scales, sources, and handling of *unknowns*, test edge cases, and allow reviewer explanations. **Confidence should govern verification depth/action**, not erase impact automatically.

## 7. Technical severity, CVSS, CWE, and EPSS: distinct roles

- **CWE** describes a **weakness class**, not a risk score or exploitation conclusion.
- **CVSS** is a versioned technical severity framework with defined metrics; ratings must reflect preconditions, impact, and environment per the chosen methodology. **Do not invent exact vectors** when facts are missing.
- **EPSS** models the likelihood a matched identified vulnerability will be exploited; it **does not measure business impact** and should not be mechanically applied to custom findings lacking a matching CVE.
- **Scanner severity** is an initial rule/result label that may be independent of business assets or environment.
- A **risk-based gate** combines technical signals, assets, exposure, evidence, and release policy.

| Input | Useful for | Should not be used for |
|---|---|---|
| `ruleId`, CWE | Routing reviews by root-cause type | Setting a fixed dollar loss |
| Grounded CVSS/vector | Consistent relative technical severity | Replacing business owner impact confirmation |
| EPSS/KEV/relevant threat intel | Raising remediation urgency | Dropping severity to 0 when signals are absent |
| Business criticality | Setting SLA/priority | Claiming exploitability without evidence |
| Tool confidence | Choosing triage depth | Assuming the scanner is always right |

A new object authorization flaw on a system holding customer data can be blocked by policy **even without a CVE**, since custom application bugs rarely have dedicated CVEs/EPSS scores.

## 8. Evidence ladder and conditions to raise confidence

| Evidence level | Example | Valid conclusion | Next step |
|---|---|---|---|
| **E0 — alert/config** | Semgrep sees raw SQL string; ZAP sees missing CSP | Issue worth reviewing | Trace source, guard, endpoint, data |
| **E1 — reachable path** | Route is deployed; input reaches SQL/DOM sink | Path is reachable | Verify guards and behavior |
| **E2 — controlled behavior** | Test input alters output violating policy; HTML marker enters DOM | Abnormal behavior in lab | Determine actual impact and security invariant |
| **E3 — impact proof** | Alice reads Carol's order marker; unauthorized role takes effect | Impact verified in scope | Fix, scope review, regression |
| **E4 — verified remediation** | Fix on exact build; positive/negative controls PASS | Specific issue fixed within test scope | Track variants sharing root cause |

This is an **educational** ladder for illustration, not a default scanner standard. No real exploitation or harm is needed to move from E1 to E3: use **synthetic fixtures and harmless oracles** to prove invariant violations.

### 8.1. Insufficient evidence

- `200 OK` on a URL without knowing user, role, or returned data.
- `403` caused by a CSRF guard or expired token before reaching object authorization.
- `innerHTML` present, but data is strictly a non-attacker-controlled constant.
- ZAP reports wildcard CORS without checking origin, credentials, and browser readability.
- A `500` response interpreted as system-wide DoS without resource measurements.
- CodeQL query stops alerting, but database lacked a module or the query pack changed.

When preconditions are missing or unreproduced, the right status may be `NEEDS_REVIEW` or `BLOCKED`, **not automatically FALSE_POSITIVE**.

## 9. Gate prerequisite: scan identity must be right

Before weighing risk levels, CI must know **exactly what was tested**:

| Identity | SAST | DAST |
|---|---|---|
| **Source commit SHA** | Exact commit/tree read by Semgrep/CodeQL | Commit linked to image via build provenance |
| **Ruleset/query pack** | Approved version/ref/digest | ZAP version, add-ons, scan config |
| **Build artifact digest** | Linked to CI build if needed | Actual runtime image/artifact deployed |
| **Deployment ID/config** | Insufficient to determine from source alone | Staging URL, rollout, feature flags, auth config |
| **Scan run/window** | Run ID, start/end, completion status | Run ID, timestamp, target origin/scope |
| **Evidence artifact** | SARIF/JSON hash, scanner exit status | ZAP report/API tests, sanitized evidence |

**Image tags are mutable**, so DAST verification must prefer immutable digests and deployment identities reconciled via the deploy system/registry. A self-declared `BUILD_SHA` in a report does not prove runtime actually runs that SHA. When canary/rolling deployments hold replicas with mixed digests, pin the target or record request-level version evidence.

### 9.1. Three mismatches to block before risk scoring

1. **SAST source mismatch:** Scan ran on a stale PR head, while the merge commit pulled in changes from main.
2. **DAST target mismatch:** PR built a new image, but staging still runs the previous build.
3. **Policy mismatch:** Ruleset, exclusions, or scan context changed unreviewed, causing the gate to compare non-equivalent results.

These cases must return **BLOCKED/UNVERIFIED** per policy rather than turning into PASS over an empty report.

## 10. Second prerequisite: coverage sufficient for the decision

A quality gate must not merely assert "scanner exit code equals 0." Inspect **what was actually scanned**:

| Check type | Coverage to record | If missing |
|---|---|---|
| Semgrep | Files/languages/modules, config paths, exclusions, rule execution | `INCOMPLETE/BLOCKED` for required areas |
| CodeQL | Database source/build, languages, queries, skipped modules, analysis status | Do not pass on `0 findings` from an incomplete DB |
| ZAP | Target URL, context, auth roles, endpoints, HTTP methods, forms, scan window | Do not declare auth APIs safe after crawling login only |
| Browser E2E | Browser/version, origin, DOM workflows, session/role | Do not assume DOM XSS is covered by HTTP spidering |
| API authorization | Actor/tenant/owner fixtures, positive/negative controls | Do not rule out BOLA without a second account |
| Secrets/config | Repo/IaC/CI paths and policy source | Do not inspect application source code alone |

### 10.1. Coverage is a condition for conclusions, not dashboard decoration

A required route skipped for lack of a token is **untested**, even if the tool ran for 5 minutes. If CodeQL database creation fails for `billing-api` while `orders-api` succeeds, report **per module**; never merge into a "monorepo PASS" when a critical service went unassessed.

You do not need to claim "100% of URLs" if an app has infinite states; instead, define an **inventory and mandatory workflows/roles**, along with ratios and owned gaps.

## 11. Gate statuses must have explicit meaning

| Status | Meaning | Illustrative default action |
|---|---|---|
| **PASS** | Required evidence conditions met and no unapproved blocking findings remain | Proceed per policy; keep tracking debt |
| **FAIL** | Verified clear threshold/rule violation or blocking finding needing fix | Block step, create remediation ticket |
| **NEEDS_REVIEW** | Evidence/risk classification insufficient to auto-decide, though scanner is healthy | Route to owner, deadline, release hold per policy |
| **BLOCKED** | Missing scan identity, coverage, auth, fixture, report integrity, or tool failed to run | Do not use results to grant PASS |
| **WAIVED/EXCEPTION** | Properly scoped, unexpired approved exception | Conditional pass only; does not change finding to FIXED |
| **NOT_ASSESSED** | Component was not tested in this run | Surface as a gap; do not treat as bug-free |

**PR gate PASS differs from release gate PASS.** A PR introducing no new blocking findings may merge against a baseline, yet a release may still be blocked by verified unresolved Critical debt or insufficient runtime DAST context.

### 11.1. Policy must define how `NEEDS_REVIEW` is handled

Organizations may require **AppSec approval before merge** for `HIGH + NEEDS_VALIDATION`, or allow small PR merges while barring production deployment while reviews remain open. This requires **explicit rules and audit**, never auto-passing every `NEEDS_REVIEW`.

## 12. Risk × confidence decision matrix

After preflight/coverage PASS, an **illustrative** matrix:

| Risk tier \ Confidence | CONFIRMED | HIGH_CONFIDENCE | NEEDS_VALIDATION | DISPROVED_IN_SCOPE |
|---|---|---|---|---|
| **CRITICAL** | **FAIL / escalate** | **FAIL or mandatory security approval** | **HOLD for urgent review** | Close only with evidence and reviewer |
| **HIGH** | **FAIL** if within gate threshold | **FAIL / mandatory review** | **NEEDS_REVIEW**, no auto-PASS | Scoped false positive |
| **MEDIUM** | **Review / FAIL** per policy and criticality | Review with SLA | Triage per owner | Dismissible with evidence |
| **LOW** | Record + hardening SLA; FAIL on hard policy breach | Record/review | Triage as capacity allows | Dismiss with rationale |
| **UNASSESSED** | Re-classify impact before gate | Review asset | **BLOCKED/NEEDS_REVIEW** | Review rule/asset |

This is **not a universal standard**; strict organizations may enforce FAIL on `HIGH + HIGH_CONFIDENCE`, and a hard policy like "never deploy active valid secrets" may FAIL as soon as evidence suffices. Conversely, low scanner confidence **never turns a Critical flaw into Low**.

### 12.1. Example: difference between `CONFIRMED` and `NEEDS_VALIDATION`

- **Cross-tenant BOLA:** Alice receives Carol's marker on the exact user/tenant, build, method, and route → proven impact; blocking gate.
- **CodeQL SQLi:** HTTP data reaches `Statement.executeQuery` via concatenation, yet a guard/branch remains unchecked → confidence follows evidence review, potentially mandatory validation rather than concluding an exploit occurred.
- **Missing CSP:** ZAP confirms header absence on a public HTML page; configuration is CONFIRMED, but XSS impact is **not** proven solely from missing CSP.

## 13. Gate execution order: tool faults are not security passes

```mermaid
flowchart TD
    A["PR / release candidate"] --> B["Identity: SHA, digest, config, scan manifests"]
    B --> C{"Exact target?"}
    C -- "No" --> X["BLOCKED: fix evidence source"]
    C -- "Yes" --> D["Tool health + report integrity"]
    D --> E{"Tools ran and reports valid?"}
    E -- "No" --> X
    E -- "Yes" --> F["Coverage: files, endpoints, actors, workflows"]
    F --> G{"Required coverage met?"}
    G -- "No" --> X
    G -- "Yes" --> H["Triage risk, evidence confidence, baseline"]
    H --> I{"Finding blocked per policy?"}
    I -- "Yes" --> J["FAIL: remediation/containment"]
    I -- "Unclear" --> K["NEEDS_REVIEW: owner, deadline"]
    I -- "No" --> L["PASS for specific check scope"]
```

The diagram stresses **order**: without knowing the scanner ran on the right input and scope, summing/subtracting finding severities is **unreliable**. A crashed scanner may emit zero findings; that is **BLOCKED**, not PASS.

## 14. Case 1 — BOLA: verify authorization boundaries before blocking

A hypothetical staging app has three synthetic accounts:

| Account | Role | Tenant | Resource |
|---|---|---|---|
| `alice-blue` | CUSTOMER | tenant-blue | `order-a`, marker `SYNTHETIC_ORDER_A` |
| `bob-blue` | CUSTOMER | tenant-blue | `order-b`, marker `SYNTHETIC_ORDER_B` |
| `carol-red` | CUSTOMER | tenant-red | `order-c`, marker `SYNTHETIC_ORDER_C` |

Testing `GET /api/orders/order-c` uses **Alice's session**, after a positive control confirms Carol can read her own `order-c`. If Alice gets status `200` with marker C, that is a **cross-tenant confidentiality violation** in the fixture.

```http
GET /api/orders/order-c HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_ALICE_TOKEN>
Accept: application/json
```

**Gate decision:** If the app holds customer data and tenant boundaries are critical controls, such a verified finding is typically `CRITICAL/HIGH + CONFIRMED` per policy, a candidate to **FAIL release** and escalate. No bulk collection of real data is needed to prove the flaw.

**Evidence limit:** One fixture proves the flaw on one resource, not that all tenants are exposed. Note other routes sharing the guard for review without inflating the observed scope.

### 14.1. SAST assists but does not replace authorization tests

CodeQL or Semgrep may spot a repository lookup lacking a guard near a controller, while a service/filter might enforce authorization elsewhere. **Source-to-policy review and API positive/negative controls** are required. A rule failing to see a guard does not by itself prove BOLA.

## 15. Case 2 — SQL Injection: suspicious code paths and certainty

Intentionally unsafe Java example:

```java
// Unsafe: input is concatenated directly into SQL text.
String sql = "SELECT id FROM orders WHERE reference = '" + reference + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

**Semgrep** can flag string concatenation patterns; **CodeQL** can trace dataflow from HTTP source to SQL sink if modeled. Evaluating confidence still requires checking:

1. Is `reference` truly attacker-controlled on a deployed route?
2. Are there intermediate guards/allowlists/data separation?
3. Does the SQL query execute on the evaluated version, or is it dead code?
4. What DB privileges does the app account hold; what data could be affected?
5. Does the fix use **prepared statements/bind parameters** for values and allowlists for identifiers?

With a clearly reviewed path HTTP input → raw concat → executable SQL, confidence can be high **without** sending destructive payloads. The gate can block if risk criteria are met. A harmless test with synthetic data adds runtime evidence; no real database exploitation is needed.

### 15.1. Fix the root cause, not just silence the scanner

```java
String sql = "SELECT id FROM orders WHERE reference = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, reference);
    try (ResultSet result = ps.executeQuery()) {
        // Process authorized results.
    }
}
```

A `nosemgrep` comment, wrapper rename, or WAF rule blocking a few inputs **is not proof of a fix**. After fixing, verify source–sink and behavior on the exact build while confirming tenant authorization remains enforced.

## 16. Case 3 — CORS: misconfiguration vs. readable data are distinct conclusions

A ZAP alert may cite the response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Content-Type: application/json
```

To assess **browser-based private data reading**, determine:

- Does the endpoint return **public data** or authenticated information?
- Does the server allow origins outside an allowlist, and does it reflect arbitrary origins?
- Does the browser **send cookies/credentials** given `SameSite`, fetch `credentials`, and browser rules?
- Does the browser allow cross-origin JavaScript to **read the response body**?
- Is sensitive data present in a test user's response?

**Specifically:** `Access-Control-Allow-Origin: *` **does not allow JavaScript to read credentialed responses** when requests carry credentials with wildcard under browser CORS rules. Thus, never record "private session data read" solely from this header. Still, wildcard may be inappropriate for endpoints returning sensitive uncredentialed data or other designs; test against the threat model.

**Gate decision:** Can **FAIL** if a sensitive endpoint breaches a verified hard security policy; if the goal is proving browser exfiltration without browser evidence yet, record **NEEDS_REVIEW** rather than assuming successful exploitation. Verify using synthetic markers across two team-owned staging origins.

## 17. Case 4 — Cookie/header findings and account risk

| ZAP finding | Actual evidence | Impact to inspect | Suggested decision |
|---|---|---|---|
| Cookie `preference_theme` lacks HttpOnly | Clear cookie header | Is it a secret/session? | Hardening/review; do not auto-label ATO |
| Session cookie lacks `Secure` | Sensitive auth cookie | Transport, browser, and TLS/proxy | May violate hard policy → FAIL |
| Cookie lacks `SameSite` | Missing attribute | CSRF workflows, token/Origin guards | Review by auth use case; do not infer exploited CSRF |
| Missing CSP | Response lacks enforced CSP | Are there XSS source–sinks? | Defense-in-depth; block threshold per policy |
| Missing frame protection | Missing `X-Frame-Options` | Is `frame-ancestors` enforced; sensitive actions on page? | Browser test and policy review |
| `Cache-Control: private` on profile | Allows private cache, not shared | Does policy require `no-store`? | FAIL if violating no-store mandate |

A **hard-policy gate** may block missing configurations even without proving an exploit, provided requirements are pre-written, justified, and scoped to the right responses/assets. That **differs from** claiming a vulnerability was exploited. Reports should separate `policy_violation_confirmed` from `exploit_impact_confirmed`.

## 18. Case 5 — Availability: avoid overload testing

Semgrep/CodeQL may point to a route letting clients supply an unbounded `limit`, or ZAP may trigger a `500` on malformed input. **That is insufficient to label critical DoS** without knowing DB/worker caps, timeouts, rate limits, and exposure.

Safe verification should:

1. Use **isolated staging** with synthetic datasets and resource caps.
2. Review code/query complexity without sending unbounded request volumes.
3. Verify server-side validation on `limit`, pagination, timeouts, and quotas.
4. Confirm resources release cleanly, abusive requests reject properly, and valid functions keep working.
5. Have SRE/data owners confirm criticality, SLOs, and permitted test load bounds.

A `429` response may indicate the rate limiter works, not that the system crashed. If CI cannot run safe load tests, use **static review and bounded integration tests**, recording residual uncertainty; never attempt DoS on production to raise confidence.

## 19. Legacy baselines: neither block every PR nor exempt risk

For repositories with large security debt, teams can build an **approved SAST debt baseline** for inventoried findings and block **newly introduced** issues per policy. However:

- A baseline is a **list of known debt**, **not an `ACCEPTED_RISK` decision for every finding**.
- It must include source SHA, ruleset/query versions, scan scope, report hash, owner, and review date.
- A **verified Critical/High** finding may still block a release despite pre-existing.
- Alerts **newly detected** due to ruleset upgrades differ from issues **newly introduced** by a PR; triage both properly.
- Findings vanishing due to exclusions/unscanned modules must never be marked `FIXED`.
- New code can make a **legacy flaw reachable** from a public API; review increased exposure even when fingerprints match.

### 19.1. PR gates differ from release gates

| Decision | PR gate | Release gate |
|---|---|---|
| New blocking SAST finding | Block/mandatory review | Usually must also be resolved |
| Existing debt with owner/SLA | May merge if PR does not raise risk | May block if asset/criticality requires |
| DAST not yet run | May not apply at PR phase | `BLOCKED` if DAST is a release condition |
| Artifact digest unverified | Inapplicable if source-only check | `BLOCKED` when runtime proof is required |
| Unexpired accepted risk | Valid only within exact scope/decision | Check whether release/environment is in scope |

Do not auto-update the baseline from main after every merge: doing so turns slipped new bugs into unreviewed "legacy debt."

## 20. Semgrep in the gate: separate reports, separate policy

Semgrep spots patterns/taint and exports JSON/SARIF. Never make **exit code or raw finding count** the sole gate decision. Separate:

1. **Scan execution:** Exact source SHA, config version, modules, and valid output.
2. **Result normalization:** Rule ID, path, line, fingerprint (if present), severity/confidence, and code context.
3. **Baseline correlation:** New/existing/newly detected/reopened, with reviewer checks on ambiguous matches.
4. **Risk triage:** Impact, exposure, guards, and evidence.
5. **Policy evaluation:** PASS/FAIL/NEEDS_REVIEW/BLOCKED per approved rules.

```bash
# Full scan; policy engine processes JSON after verifying exit status.
semgrep scan --config rules/security.yml \
  --json --output semgrep-results.json .
```

Example of diff-aware scanning on Semgrep CLI versions that support it:

```bash
# <MERGE_BASE_SHA> must exist in the checkout's Git history.
semgrep scan --config rules/security.yml \
  --baseline-commit <MERGE_BASE_SHA> \
  --json --output semgrep-pr-diff.json .
```

**Do not treat 0 findings in a diff scan as a full security pass**: old vulnerable functions can be called by new code, rulesets may change, and files may be mistakenly excluded. Verify flags for your pinned CLI version; jobs must distinguish **scanner failure** from "findings below threshold."

### 20.1. Do not hide flaws with automatic suppressions

```javascript
// Anti-pattern: turns userInput into HTML, while merely silencing the scanner rule.
// nosemgrep: javascript.lang.security.audit.unsafe-innerhtml
element.innerHTML = userInput;
```

That comment **does not make the source–sink safe**. Suppress only false positives with evidence, scope, and a reviewer. Broad suppressions or disabled rules create false green CI; policy edits require independent review.

## 21. CodeQL in the gate: treat database and query coverage as part of the result

CodeQL analyzes source/dataflow depending on language/framework/query packs. For Java/Spring, a database missing source code or failing to run the intended query packs provides zero evidence for those modules.

```bash
# Database must be built from the right source/build with full language/module coverage.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

When importing SARIF, extract **tool/query version, rule ID, locations, code flows/fingerprints** where available and bind to the run's **commit SHA**. Do not assume every SARIF result carries reliable fingerprints or `baselineState` for internal debt snapshots. Identical rule IDs do not guarantee identical root causes.

### 21.1. Failures requiring BLOCKED instead of PASS

- CodeQL database build failed or captured only one module in a monorepo.
- Query suite missing, silently altered, or skipped required security queries.
- Query timeouts or partial analysis where the pipeline still emits an empty SARIF file.
- CI pulls SARIF from a different commit or stale cached artifact.
- PR modifies an unsupported language/service while the gate claims full coverage.

Never add `0 CodeQL alerts` on an unscanned module to `0 vulnerabilities`. Record the gap, owner, and approved alternative controls if needed.

## 22. OWASP ZAP in the gate: runtime truth needs preconditions

ZAP dynamically tests HTTP/browser workflows and headers, but can emit preliminary alerts unaware of data classification or business rules.

```bash
# Example ZAP Baseline on authorized staging, only after scope/preflight checks.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

ZAP Baseline relies primarily on spidering and **passive scanning**; it does not automatically verify multi-role/tenant BOLA or mass assignment, does not cover full SPA workflows, and is not a full active DAST scan. Spidering can cause side effects if GET endpoints are poorly designed. Run only against authorized hosts with exclusions, time/request bounds, and synthetic fixtures.

### 22.1. Minimum DAST preflight

1. Verify target staging URL/host, artifact digest, and config revision.
2. Verify rollout stability (no mixed old/new replicas).
3. Confirm synthetic accounts hold expected roles/tenants via `/api/me` or an oracle.
4. Confirm inventoried routes/methods succeed with expected contract responses.
5. Record context, excluded paths, auth states, session handling, and crawl/API coverage.
6. Separate **passive alerts**, **authorized active findings**, **API negative tests**, and **browser observations**.

If ZAP receives only `401` on required routes, the gate is **BLOCKED/INCOMPLETE**, not PASS. SPAs may require a browser crawler or E2E automation; never treat spidered URL count as complete coverage certification.

## 23. Correlating SAST and DAST without double-counting flaws

A CodeQL path shows `request.orderId → repository.findById` lacks a guard; a runtime API test shows Alice reading Bob's order. Both findings may share one root cause, but must be reconciled:

| Factor | SAST | DAST |
|---|---|---|
| Code/source identity | Full commit SHA, symbol, query/ruleset | Build artifact tied to that SHA |
| Execution path | Static call/dataflow | Request method, URL, actor, state |
| Evidence | Source/sink/guard review | Response marker, DB/side-effect oracle |
| Conditions | Feature flags, branch/path feasibility | Login, role, tenant, session, environment |
| Impact | Code-based hypothesis | Verifiable in fixture tests |

**Do not double severity simply because both Semgrep and ZAP alerted.** One logical issue can have multiple occurrences kept separately for traceability. Conversely, two distinct flows into the same sink may need two fixes or one policy tested across every entrypoint.

## 24. Policy-as-code: rules must be visible, testable, and versioned

A good gate should not hide unexplained `if` chains inside pipeline scripts. **Policy-as-code** should have:

- **Versioned policy:** Commit/digest, owner, reviewer, effective window.
- **Input schema:** Scan metadata, finding triage, baseline relation, exception status.
- **Decision rules:** Conditions for FAIL/NEEDS_REVIEW/BLOCKED/PASS.
- **Required checks:** Which preflights are mandatory at PR, staging, release.
- **Audit trail:** Reasons, findings, test IDs, and evidence.
- **Test fixtures:** Unit tests for policy before CI rollout.

### 24.1. Illustrative policy YAML, not Semgrep/ZAP syntax

```yaml
policy_id: devsecops-quality-gate
revision: security-policy-12
scope: release
required_preflight:
  - exact_source_sha
  - source_to_artifact_provenance
  - deployed_artifact_digest_verified
  - stable_rollout
  - valid_sast_and_dast_reports
  - mandatory_module_and_api_coverage
blocking_findings:
  - risk_tier: CRITICAL
    evidence: [CONFIRMED, HIGH_CONFIDENCE]
    exception: approved_scoped_unexpired_only
  - risk_tier: HIGH
    evidence: [CONFIRMED]
    exception: approved_scoped_unexpired_only
mandatory_review:
  - risk_tier: CRITICAL
    evidence: [NEEDS_VALIDATION]
    release_hold_until_decision: true
  - risk_tier: HIGH
    evidence: [HIGH_CONFIDENCE, NEEDS_VALIDATION]
    release_hold_until_decision: true
scan_failure: BLOCKED
missing_required_coverage: BLOCKED
unknown_target_digest: BLOCKED
false_positive_requires:
  - evidence_ref
  - reviewer
  - scope
  - review_expiry
accepted_risk_requires:
  - authorized_owner
  - scoped_finding_and_deployment
  - residual_risk
  - expiration
  - audit_reference
```

This is a **sample contract** and is not self-enforcing just by existing as YAML. A policy evaluator and tests are required. CRITICAL/HIGH/MEDIUM thresholds vary by asset and regulation; `release_hold_until_decision` needs explicit implementation so `NEEDS_REVIEW` is not ignored.

### 24.2. Writing rules from invariants rather than payload lists

Example **hard policy**: *"Do not expose customer profile responses to shared CDN caches."* Staging tests can assert `Cache-Control` and A/B markers even if ZAP emitted no matching alert. Gates should enforce **business/security invariants** alongside scanner findings.

## 25. Triage dataset for gate evaluation

An illustrative finding record, not a default tool format:

```json
{
  "logicalFindingId": "SEC-201",
  "occurrenceIds": ["semgrep-1042-07", "zap-1044-03"],
  "service": "orders-api",
  "sourceCommit": "<SOURCE_SHA>",
  "artifactDigest": "sha256:<IMAGE_DIGEST>",
  "environment": "isolated-staging",
  "category": "object-authorization",
  "riskTier": "CRITICAL",
  "confidence": "CONFIRMED",
  "baselineRelation": "NEWLY_INTRODUCED",
  "asset": "synthetic-cross-tenant-order",
  "actor": "alice-blue",
  "evidence": ["api-test/AUTH-04", "sanitized-zap-observation"],
  "owner": "order-service-team",
  "triageState": "OPEN",
  "exceptionRef": null
}
```

To decide, the gate also needs a **trusted scan manifest** confirming SHA/digest/ruleset/coverage rather than trusting self-reported fields inside JSON alone. A finding declaring `riskTier=CRITICAL` without a data owner or policy criteria may require review; evaluators must not treat client-supplied fields as ground truth.

### 25.1. Minimum fields of a scan manifest

| Field | Role |
|---|---|
| `scanRunId` | Distinguish scan runs |
| `sourceSha` | Identify code tree |
| `artifactDigest/deploymentId` | Required when gating runtime checks |
| `environment/configRevision` | Identify runtime context |
| `toolVersion/rulesetVersion` | Explain detection shifts |
| `scope/coverage` | Define what was actually checked |
| `scanStatus` | completed, partial, failed |
| `reportSha256` | Verify report bytes did not change |
| `startedAt/endedAt` | Reconcile against rollout and config updates |
| `authFixtureVersion` | Know which roles/tenants/markers were used |

A report hash is only an **integrity check**; it does not replace signatures/attestation or protect the artifact store if an attacker can alter both report and manifest.

## 26. Policy evaluator pseudocode: preflight before risk

The snippet below illustrates **processing logic**, not a ready-to-run CI library or script. Inputs are normalized/validated by trusted components; exceptions must be checked against an approval store.

```python
from dataclasses import dataclass

@dataclass
class Decision:
    status: str
    reasons: list[str]
    relevant_findings: list[str]

def evaluate_release_gate(scan_context, findings, policy, approvals):
    # Essential preflights must never be inferred from an empty report.
    if not scan_context.identity_verified:
        return Decision("BLOCKED", ["target identity not verified"], [])
    if not scan_context.required_reports_valid:
        return Decision("BLOCKED", ["invalid/missing scanner output"], [])
    if not scan_context.mandatory_coverage_met:
        return Decision("BLOCKED", ["mandatory coverage incomplete"], [])

    failures = []
    reviews = []

    for finding in findings:
        if finding.triage_state == "FALSE_POSITIVE":
            if approvals.false_positive_valid(finding, scan_context):
                continue
            reviews.append(finding.id)
            continue

        if approvals.accepted_risk_valid(finding, scan_context):
            # Exceptions apply only within exact scope and active validity window.
            continue

        if finding.risk_tier == "CRITICAL":
            if finding.confidence in {"CONFIRMED", "HIGH_CONFIDENCE"}:
                failures.append(finding.id)
            else:
                reviews.append(finding.id)
        elif finding.risk_tier == "HIGH":
            if finding.confidence == "CONFIRMED":
                failures.append(finding.id)
            else:
                reviews.append(finding.id)
        elif finding.risk_tier == "UNASSESSED":
            reviews.append(finding.id)

    if failures:
        return Decision("FAIL", ["unaccepted blocking finding"], failures)
    if reviews:
        return Decision("NEEDS_REVIEW", ["risk validation required"], reviews)
    return Decision("PASS", ["required evidence met under policy"], [])
```

**Understand the exact limits of this example:**

- This is **pseudocode** only—lacking `Finding`, `ScanContext`, and `ApprovalStore` definitions, and skipping checks on signatures, deadlines, stale policies, scan windows, or exception approval permissions.
- `policy` is an illustrative parameter while thresholds are hardcoded above; **real implementations must read and test the policy revision** so they cannot diverge.
- A `MEDIUM` finding omitted from blocking above is not ignored operationally; real policies need tickets/SLAs and may block on critical assets or hard rules.
- `NEEDS_REVIEW` does not auto-release; **the caller must place a hold on the environment** if rules demand it.
- Precedence between `FAIL` and `BLOCKED` is a design choice: **BLOCKED preflights** precede risk conclusions, though multiple findings may still be reported. Never use this result to claim "zero vulnerabilities."

### 26.1. Do not let policy evaluators trust untrusted input

PRs must not be able to edit `risk_tier`, `approved_by`, or `scan_status` in a self-declared file to pass themselves. Store triage/approvals in an access-controlled system, reconcile scan manifests with CI/registry/deployment, and protect policies via code review.

## 27. Mandatory policy engine test matrix

| ID | Scenario | Key input | Expected |
|---|---|---|---|
| `GATE-01` | Confirmed cross-tenant BOLA | CRITICAL + CONFIRMED, no exception | **FAIL** |
| `GATE-02` | Suspected critical sink | CRITICAL + NEEDS_VALIDATION | **NEEDS_REVIEW/hold** |
| `GATE-03` | Confirmed minor hardening | LOW + CONFIRMED, no hard-rule breach | **PASS + ticket** per policy |
| `GATE-04` | Scan missing module | Required CodeQL module unscanned | **BLOCKED** |
| `GATE-05` | Wrong runtime digest | ZAP scanned older image | **BLOCKED** |
| `GATE-06` | Evidenced false positive | Valid reviewer and matching scope | Finding non-blocking, still audited |
| `GATE-07` | Expired suppression | Expired/unauthorized owner | **NEEDS_REVIEW** or FAIL per policy |
| `GATE-08` | Active accepted risk | Policy permits for exact finding/env | Gate may proceed; finding stays **OPEN/ACCEPTED_RISK** |
| `GATE-09` | Confirmed legacy Critical | Legacy baseline, unapproved risk | **FAIL release** if policy requires |
| `GATE-10` | Rule upgrade new detections | NEWLY_DETECTED on legacy code | **Triage**, do not auto-label newly introduced |
| `GATE-11` | Scanner crash, empty JSON | Tool exit fail / invalid report | **BLOCKED** |
| `GATE-12` | Broken positive control | API always returns 401, bad auth fixture | **BLOCKED**, not security PASS |

**To test the aggregator**, add cases with **multiple findings** of mixed severities, status ordering, and fail-closed logic when the triage/approval store is unreachable. Real systems need tests for policy revision changes, expired exceptions, and attacker-modified inputs.

## 28. Managing exceptions: who may pass what, under which conditions?

Real quality gates sometimes need exceptions, but they must differ from disabling tools:

| Decision type | Valid when | Mandatory requirements |
|---|---|---|
| **FALSE_POSITIVE** | Rule assumption proven false | Code/path/runtime evidence, reviewer, scope, expiry/recheck |
| **ACCEPTED_RISK** | Real flaw temporarily accepted by risk owner per policy | Authorized owner, impact, mitigation, expiry, audit |
| **TEMPORARY_BYPASS** | Ops incident makes a scan infeasible | Emergency workflow only, target release/scope, expiry, and retest |
| **MITIGATED** | WAF, disabled feature, or narrowed perms reduce risk | Never mark FIXED; root-cause fix ticket and residual risk |
| **FIXED_VERIFIED** | Root cause fixed on exact build, tests pass | Link to fix commit, artifact, scan/test evidence |

### 28.1. Auditable exception template

```yaml
exception_id: EX-2026-041
finding_id: SEC-417
decision: ACCEPTED_RISK
scope:
  service: orders-api
  environment: isolated-staging
  artifact_family: "orders-api signed release channel"
reason: "Legacy function is isolated; replacement is scheduled."
residual_risk: "Confirmed issue remains in restricted workflow."
mitigations:
  - "feature disabled for unapproved users"
approver: security-risk-owner
approved_at: "2026-12-01T09:00:00Z"
expires_at: "2027-01-15T09:00:00Z"
evidence_ref: "reviews/SEC-417"
revalidate_if:
  - "feature_flag_changed"
  - "new_external_route"
  - "asset_classification_changed"
```

This is an **illustrative data model**, not a real granted exception. **Never store secrets or tokens** in exceptions. Validate approvals from an authoritative source rather than trusting an `approver` string self-written in a PR.

### 28.2. Expired exceptions never auto-renew

Once expired or out of scope, the gate must re-evaluate the finding per policy. Reminders/owner alerts help stop exceptions from turning into permanent ignores. When a flaw's exposure rises, re-triage even before `expires_at`.

## 29. PR gates and release gates must separate scope

A practical CI/CD architecture has two main layers:

```mermaid
flowchart TD
    A["Pull request"] --> B["SAST Semgrep/CodeQL + unit security tests"]
    B --> C["PR identity/coverage + new-finding policy"]
    C --> D{"PR gate passed?"}
    D -- "No" --> X["FAIL / HOLD / BLOCKED"]
    D -- "Yes" --> E["Merge / build immutable artifact"]
    E --> F["Deploy isolated staging, verify digest"]
    F --> G["DAST ZAP + API/browser tests"]
    G --> H["Release identity/coverage + impact/exception policy"]
    H --> I{"Release gate passed?"}
    I -- "No" --> Y["FAIL / HOLD / BLOCKED"]
    I -- "Yes" --> J["Release approval + audit evidence"]
    K["Scheduled full SAST main scan"] --> L["Legacy backlog, risk/owner/SLA"]
    L --> C
    L --> H
```

### 29.1. PR gate

Goal: **prevent new code from introducing prohibited risks**, check hot paths, and never hide scan failures. Typically focuses on source commit, Semgrep/CodeQL, and unit/integration regressions; uses a controlled baseline when legacy debt is large.

### 29.2. Release gate

Goal: verify **built artifacts and deployment environments**, DAST/API/browser flows, sensitive assets, exceptions, and severe legacy bugs. It can block a release even when PR SAST passed.

### 29.3. Gates do not replace threat modeling

A PR modifying only identity provider configs, proxy/CDN rules, tenant models, or feature flags can open new attack paths SAST scanners miss. Policy must trigger extra review/DAST based on **change risk**, not solely new alert counts.

## 30. CI/CD integration: separate scanning, normalization, review, and decision

An illustrative workflow—**not runnable YAML** for any specific CI provider:

```yaml
workflow: risk-confidence-security-gates
policy_revision: security-policy-12
stages:
  - name: checkout_and_identity
    require_exact_commit: true
    require_clean_tree: true
    outputs: [source_sha, dependency_lock_refs]
  - name: sast
    tools: [Semgrep, CodeQL]
    required_modules: [orders-api, billing-api, customer-ui]
    outputs: [json_reports, sarif_reports, tool_versions, ruleset_versions]
    on_failure: BLOCKED
  - name: normalize_and_triage
    inputs: [scan_manifests, approved_baseline, risk_policy]
    outputs: [normalized_findings, risk_tiers, confidence, review_queue]
  - name: pr_gate
    require_valid_reports: true
    require_mandatory_coverage: true
    fail_on_unaccepted_new_blocking_findings: true
  - name: deploy_staging
    require_artifact_digest: true
    require_stable_rollout: true
    outputs: [deployment_id, artifact_digest, config_revision]
  - name: dast
    tools: [OWASP_ZAP, api_authorization_tests, browser_tests]
    synthetic_fixtures_only: true
    require_auth_preflight: true
    output: sanitized_runtime_evidence
    on_failure: BLOCKED
  - name: release_gate
    require_runtime_identity_and_coverage: true
    enforce_risk_and_confidence_policy: true
    respect_only_approved_unexpired_exceptions: true
  - name: publish_audit
    outputs: [decision, reasons, scan_manifest, report_hashes, owner]
```

Real deployment requires a **policy evaluation engine**, concrete jobs, artifact signing/verification, secret permissions, and status reporting. Putting `on_failure: BLOCKED` in a file with no consumer does not secure a pipeline.

### 30.1. Three shell/CI anti-patterns to avoid

```bash
# Anti-pattern 1: masks all scanner failures, including crashes and config errors.
semgrep scan --config rules/security.yml . || true

# Anti-pattern 2: scans without checking source SHA and report validity.
# Anti-pattern 3: treats empty JSON from a timed-out scanner as "0 findings."
```

A proper design **distinguishes a successful scan with findings** from **a failed scanner**, passing only validated data to the policy evaluator. CLI flags and exit-code behavior vary across versions/tools, so test them on your pinned versions.

## 31. Controlling policy sources and preventing PR tampering

An untrusted PR might try editing `rules/security.yml`, `exclude` rules, report normalization scripts, exception lists, or job names to force a "green" gate. Therefore:

- Separate **policy repository/approved revision** from arbitrary PR modification rights where needed.
- Require **security-owner code review** when rulesets or allowlists change.
- Restrict secrets in untrusted PRs; never expose production credentials to arbitrary code.
- Accept reports into the approval engine only from **trusted scanner jobs**; verify hashes and source SHAs.
- Record all policy/version/exception edits in an access-controlled audit trail.
- When tools or triage endpoints are unavailable, use **BLOCKED** or governed emergency exceptions, never `allow all`.
- Protect sensitive data in SARIF/JSON/ZAP evidence: snippets, paths, headers, and tokens require redaction and retention policies.

**Do not allow a developer account to self-approve exceptions on its own PR** when policy mandates separation of duties. Manual overrides require evidence and time limits.

## 32. Gate results must be explainable to developers and stakeholders

A good decision output returns:

```json
{
  "gate": "release-security",
  "status": "FAIL",
  "policyRevision": "security-policy-12",
  "sourceSha": "<SOURCE_SHA>",
  "artifactDigest": "sha256:<IMAGE_DIGEST>",
  "environment": "isolated-staging",
  "scanStatus": "complete",
  "requiredCoverageMet": true,
  "blockingFindings": [
    {
      "id": "SEC-201",
      "riskTier": "CRITICAL",
      "confidence": "CONFIRMED",
      "reason": "Cross-tenant order read with synthetic fixture",
      "evidenceRef": "api-test/AUTH-04",
      "owner": "order-service-team"
    }
  ],
  "nextAction": "Fix tenant guard; rebuild and retest on exact digest."
}
```

**This is an illustrative result**, not a real scan. On `PASS`, still record **scope and active exceptions**. On `BLOCKED`, record technical causes, unscanned modules/routes, owner, and rerun conditions—never just a red/green icon without evidence.

### 32.1. Avoid leaking secrets through artifacts

Never put raw `Authorization`/`Cookie` headers, JWTs, private data, signed URLs, or PII payloads into job summaries. Use synthetic test accounts/markers and sanitized evidence. Keep raw evidence needed for investigations in a separate access-controlled store with retention and auditing.

## 33. Metrics to measure gate effectiveness

| Metric | Meaning | Pitfall |
|---|---|---|
| **Gate pass rate** | Share of runs with valid evidence meeting policy | Do not read higher PASS as safer if coverage dropped |
| **Blocked scans** | Runs lacking trustworthy results | Never fold into PASS |
| **Time to triage** | Latency resolving `NEEDS_REVIEW` | Do not let reviews sit forever |
| **Confirmed blocking findings** | Issues requiring fixes/escalation | Do not count raw alerts alone |
| **New vs existing findings** | New debt vs. backlog | Noisy when rulesets change |
| **False-positive rate by rule** | Detector quality and triage burden | Requires evidenced reviews, not baseless dismissals |
| **Coverage by module/role** | What was actually scanned | `0 alerts` on untested routes does not mean safe |
| **Exception expiration** | Share of active vs. overdue waivers | Never allow auto-renewal |
| **Verified remediation time** | Time from confirmation to retested fix | Do not stop measuring at PR merge |
| **Reopened findings** | Recurring issues or matcher flaws | Check causes, versions, and controls |

### 33.1. Weekly reporting template

Present three numbers **side by side**: verified blocks, overdue `NEEDS_REVIEW` items, and `BLOCKED` runs from tool/coverage faults. A dashboard showing few alerts alongside many blocked scans is a stronger warning than a pipeline transparently triaging more findings.

## 34. Practice exercise: deciding without relying on scanner colors

An organization uses the illustrative policy from Section 24. Below are **mock staging results**:

| Case | Signal | Confidence | Context |
|---|---|---|---|
| **A** | CodeQL SQL concatenation, potential HIGH risk | NEEDS_VALIDATION | Unclear whether HTTP client controls input |
| **B** | ZAP/API test Alice reads Carol's marker | CONFIRMED | Cross-tenant test data, exact digest |
| **C** | Semgrep flags `innerHTML`, High rule | DISPROVED_IN_SCOPE | Assigns server-controlled HTML constant, reviewed |
| **D** | Semgrep/CodeQL reports empty | N/A | CodeQL database missing `billing-api` |
| **E** | ZAP CSP header missing on catalog page | CONFIRMED for header | No private data; XSS unproven |
| **F** | Existing Critical finding with owner | CONFIRMED | In debt baseline, no accepted risk |
| **G** | High finding has accepted risk | CONFIRMED | Valid exception, staging only; PR targets production deploy |
| **H** | Semgrep newly reports 20 findings | NEEDS_REVIEW | Ruleset just upgraded; source unchanged |

### 34.1. Tasks

1. Choose `PASS/FAIL/NEEDS_REVIEW/BLOCKED` for A–H at the **PR gate** and **release gate**, stating unknown conditions.
2. Why does B carry stronger blocking grounds than A even though A is High from a static tool?
3. Why can D **not PASS** even though alerts equal 0?
4. Distinguish **proven policy violation** from **proven XSS exploit** in E.
5. Since F has existed for a long time, why doesn't the baseline automatically permit release?
6. Why doesn't G's exception apply to production even though it hasn't expired?
7. For H, design a dual-run on the same commit with old/new rulesets and triage the newly detected findings.
8. Write at least three policy evaluator test cases and one example decision log with an owner.

### 34.2. Reference solutions

| Case | Correct action per facts | Reason |
|---|---|---|
| **A** | **NEEDS_REVIEW**, hold if policy requires | Missing HTTP source→sink/guard proof; do not auto-FAIL as confirmed exploit |
| **B** | **FAIL release/escalate** | Cross-tenant confidentiality violation verified |
| **C** | Dismiss within exact scope after review | Evidenced false positive; keep reviewing other `innerHTML` uses |
| **D** | **BLOCKED** | Required module unanalyzed |
| **E** | Hard-policy fix/review per asset; do not label XSS | Missing CSP ≠ script execution |
| **F** | Check release threshold: may **FAIL** per policy | Legacy finding ≠ accepted risk |
| **G** | **Do not apply exception** to production; review/FAIL per risk | Environment outside approved scope |
| **H** | **Rule-migration triage** | Newly detected ≠ PR introduced the flaw |

These follow the example policy. A PR gate may not run DAST yet; do not require a ZAP report on PRs if the workflow schedules DAST at release, though release gates require runtime evidence when mandated.

## 35. Gherkin acceptance criteria for a risk-based quality gate

```gherkin
Feature: Quality gate based on risk and confidence

  Scenario: Block a verified cross-tenant vulnerability
    Given staging runs the exact artifact digest of the release candidate
    And actors Alice and Carol have valid synthetic sessions/tenants
    And an API test verifies Alice reads Carol's private marker
    When the release gate evaluates a CRITICAL and CONFIRMED finding
    Then the gate result is FAIL
    And the report records finding ID, asset, scope, evidence, and owner

  Scenario: High finding lacking sufficient evidence goes to review
    Given CodeQL reports an SQL sink with unclear preconditions
    And the finding is triaged as HIGH and NEEDS_VALIDATION
    When the PR gate runs under policy requiring review
    Then the finding is routed to an AppSec reviewer with a deadline
    And the pipeline does not auto-convert to PASS due to low confidence

  Scenario: Scan missing a critical module must be blocked
    Given billing-api is in the required modules list
    And the CodeQL database omits billing-api
    When the SAST report returns zero alerts in billing-api
    Then the scan status is BLOCKED
    And the release must not treat billing-api as vulnerability-free

  Scenario: Exceptions apply only within their exact scope
    Given finding SEC-417 has an accepted risk for isolated-staging
    And the approval has not expired
    When the policy evaluator checks a production release
    Then the exception is not applied to production
    And the finding remains subject to production blocking criteria

  Scenario: Excluded legacy issues are not marked fixed
    Given the baseline contains a finding in orders-api
    And the current scan excludes orders-api from scope
    When the comparator no longer sees the finding in the new report
    Then the finding is recorded as NOT_ASSESSED
    And the gate does not mark it FIXED_VERIFIED

  Scenario: Scanner failure never turns pipeline green
    Given Semgrep or CodeQL fails to produce a valid report
    When the policy evaluator processes the job
    Then the gate reports BLOCKED with tool/report cause
    And never treats an empty result file as 0 security bugs

  Scenario: Fixes must be verified on the exact deployed build
    Given the fix is in commit c2 and image digest d2
    And staging still runs digest d1
    When a ZAP scan of staging stops seeing the alert
    Then runtime verification for d2 is BLOCKED
    And the finding is not closed as FIXED_VERIFIED
```

Gherkin scenarios are **acceptance criteria** only. Real CI needs step definitions, fixtures, trusted scan manifests, a policy evaluator, and executable assertions. A YAML file self-declaring `PASS` is not an executed check.

## 36. Pre-production checklist for quality gates

- [ ] Separate definitions exist for **risk tier**, **confidence tier**, severity, exposure, and business impact.
- [ ] Policy separates **pattern/config findings** from **verified behavior/impact**.
- [ ] Data/service owners confirm tenant boundaries, sensitive data, and critical business workflows.
- [ ] High risk with low confidence never degrades to Low; has owner and verification deadline.
- [ ] Scanner confidence is separated from triage evidence confidence.
- [ ] CVSS/CWE/EPSS are used only for intended purposes, never replacing business decisions.
- [ ] Source SHA, ruleset/query packs, and tool versions are pinned/recorded in manifests.
- [ ] DAST binds to exact image digest, deployment ID, config revision, and stable rollout.
- [ ] Scan health, report integrity, and coverage are checked **before** risk evaluation.
- [ ] Missing required module scans, failed auth preflights, or unreachable APIs in ZAP return `BLOCKED`.
- [ ] PASS/FAIL/NEEDS_REVIEW/BLOCKED are defined alongside release-hold behavior.
- [ ] PR gates and release gates have separate goals, scopes, and policies.
- [ ] Legacy baselines do not auto-convert existing findings into accepted risks.
- [ ] Findings newly detected from ruleset upgrades are separated from newly introduced ones.
- [ ] Paths whose reachability increases from new code are reviewed even if legacy.
- [ ] Semgrep/CodeQL outputs are triaged by source–sink, scope, and model coverage.
- [ ] ZAP/passive alerts and business/API tests are separated; spidering never replaces authz tests.
- [ ] Positive controls prove legitimate functionality continues working.
- [ ] Negative controls use synthetic markers and pre/post state for confidentiality/integrity.
- [ ] Availability tests enforce budgets/stop conditions and never overload production.
- [ ] False positives have a reviewer, evidence, scope, and recheck expiration.
- [ ] Accepted risks are valid only for exact owner, environment, artifact/scope, and expiry.
- [ ] Never use suppressions or `|| true` to turn scanner crashes into PASS.
- [ ] Policy repositories and approval stores cannot be edited by untrusted PRs to self-approve.
- [ ] Gate decisions include reasons, IDs, links, remediation/retest actions, and audit trails.
- [ ] No real tokens/cookies/secrets/PII are saved in scan artifacts or CI summaries.
- [ ] Policy unit tests cover missing coverage, expired exceptions, wrong digests, and multiple findings.
- [ ] Gate was tested against mock findings to confirm designed fail-open/fail-closed behavior.
- [ ] Metrics surface verified findings, review backlogs, blocked scans, and scan coverage.
- [ ] Issues close only when source/runtime fixes are verified on the exact build per policy.

## 37. Summary

**Defining blocking criteria based on risk and confidence** is not picking a High/Critical threshold and letting the scanner decide everything. You must evaluate **assets and impact, exploit paths, exposure, guards, and evidence strength**, while ensuring **source/build/environment and scan coverage are right**. Verified findings with severe impact may require FAIL, dangerous findings lacking evidence need time-bound review, and missing scan/target identity must return BLOCKED—never PASS over an empty report.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to trace sources–sinks and guard new code; use **OWASP ZAP with API/browser tests** to verify runtime behavior on the exact artifact with synthetic data. Govern baselines, false positives, mitigations, and exceptions via owners/approvals/expiries, separate **PR gates** from **release gates**, and enforce tested policy-as-code with explainable reports. **A trustworthy quality gate blocks grounded risks, forces clarity on uncertainties, and never turns testing gaps into proof of safety.**
