# Sustaining Exception Reviews, Tool Updates, and Periodic Improvement

## Lesson Objectives

A DevSecOps team can integrate **Semgrep** and **CodeQL** into pull requests (PRs), run **OWASP ZAP** on staging, configure Quality Gates, and consider the job finished. Yet detection rules evolve over time, frameworks and APIs grow, test accounts expire, rules produce false positives, scanners receive security patches, and previously reasonable exceptions can turn invalid after exposing a service to the internet. Without ongoing maintenance, a **green CI** status tells you less and less about real security quality.

This lesson belongs to the **Adoption Roadmap** chapter of the **DEVSECOPS_SAST_DAST** module: distinguishing static analysis **SAST** from dynamic testing **DAST**, verifying results, and operating **Semgrep, CodeQL, and OWASP ZAP** in CI/CD and real-world workflows. The focus is not how to click run on day one, but **operating the security testing program as a system with owners, evidence, review cadences, and continuous improvement**.

After this lesson, you will be able to:

- Keep **false positive**, **accepted risk**, **suppression**, **remediation deferral**, **coverage gap exception**, and **scan failure** strictly separated as non-interchangeable states.
- Design an exception register enforcing **minimal scope, owners, approvers, evidence, expiry conditions, and re-evaluation triggers**.
- Structure exception reviews across PRs, releases, periodic cadences, code/architecture changes, and emerging risk signals.
- Plan reproducible, rollback-capable upgrades for **scanner versions, rule/query packs, add-ons, runners, and container images**.
- Compare **same code–different tool** versus **same tool–different code** to separate newly detected findings from newly introduced bugs.
- Build Quality Gates that **verify run completeness before evaluating findings**, preventing "0 bugs" reports when scanners crash or lack coverage.
- Measure effectiveness using **coverage, handling time, false-positive workload, exception expiry, runtime, and regression tests** instead of raw alert counts alone.
- Establish a continuous operating cadence and practice making decisions from hypothetical data without turning exceptions into ways to hide risk.

> **Scope:** All tools, numbers, service names, URLs, tickets, accounts, and example processes in this lesson are illustrative. In live operations, follow organizational policy, approval authorities, and scan scopes; never run DAST outside authorized environments.

## 1. From "Scanners Installed" to "Governing Security Testing"

A mature program operates at least **four feedback loops**:

~~~mermaid
flowchart TD
    A["Code/architecture & runtime surface changes"] --> B["Provenance-backed SAST/DAST"]
    B --> C["Verify scan completion and coverage"]
    C --> D["Triage findings and decide fix/exception"]
    D --> E["Remediation + regression verification"]
    E --> F["Metrics, lessons learned, rule/tool upgrades"]
    F --> A
    D --> G["Exception register + expiry/review triggers"]
    G --> F
~~~

When teams run only a **code → scanner → dashboard** loop, familiar failures appear:

1. An old finding is **suppressed** forever because it is "known."
2. Newly added rules fire hundreds of alerts, yet nobody classifies them.
3. A scanner upgrade drops alert counts while a critical security directory was silently excluded.
4. ZAP fails to log in and scans only public pages, yet still emits few or zero alerts.
5. CI reports PASS because a wrapper script writes an empty report when the scanner times out.
6. A risk accepted on an internal network stays accepted after the API becomes public-facing.

Thus, **technically completing a scan** and **having grounds to accept risk at release** are separate decisions. Connecting them reliably requires capturing context and evidence on every run.

## 2. Terminology: Which Exceptions Are Valid, Which Are Not?

| Operational Label | Nature | Example | Counts as Fixed? |
| --- | --- | --- | --- |
| **False positive (FP)** | Tool flagged a condition that is not a genuine bug per rule contract and verified context | Values are bound, yet a rule matches only the query function name | **No non-existent bug to fix**, though evidence is required |
| **Accepted risk** | Real weakness accepted by an authorized risk owner within scope/expiry | Legacy endpoint remains weak, backed by replacement plan & compensating controls | **No** |
| **Remediation deferral** | Extended time granted to fix a genuine finding | Waiting for a compatible schema release | **No**, and never implies indefinite accepted risk |
| **Suppression/ignore** | Tool/pipeline config hides or stops blocking a finding/rule within selected scope | Ignoring an alert proven FP | **Not automatically** |
| **Scope/coverage exception** | Required scan target wasn't analyzed or couldn't run | CodeQL misses Kotlin module; ZAP misses private API | **No**; result remains **INCOMPLETE** |
| **Scanner failure** | Tool, build, auth, parser, report, or job errored | ZAP 401; CodeQL DB error; Semgrep failed to load rules | **Not a finding exception** |
| **Verified fixed** | Root cause repaired with unit/scan/DAST retesting on exact version | SQL parameterized and retested on deployed build | **Yes, within scope of evidence** |

**Distinguish states from actions:** clicking "Dismiss," "Ignore," adding a `nosemgrep` comment, or filtering baseline alerts is a **technical mechanism**. It never replaces an owned **false positive** or **risk acceptance** decision.

### Four Questions Before Recording Any Exception

1. **Is there a real vulnerability?** If unclear, keep `NEEDS_INFORMATION` rather than guessing FP.
2. **Which code/endpoints are affected?** Scope tightly by finding, rule, symbol, file, API, principal, environment, and release where applicable.
3. **Who holds decision authority?** Developers supply evidence; risk owners, AppSec, and release owners may hold distinct approval rights.
4. **When must it be revisited?** Expiry date, exposure shift, code change, new exploit evidence, scanner/rule upgrade, or business policy change.

If any answer is missing, use **PENDING_REVIEW** or **INCOMPLETE_EVIDENCE**—never assume approval.

## 3. Establishing Exception Policy Before the First Request Arrives

Policy must clearly define **decision rights, scope, and non-waivable boundaries**:

| Policy Element | Decisions Required |
| --- | --- |
| Eligibility | Which findings/risks qualify for exceptions vs. mandatory remediation? |
| Approval authority | How do service owners, AppSec, risk owners, and release approvers differ? |
| Required evidence | Source/HTTP proof, exploitability, compensating controls, impact, owner, scope |
| Duration | Maximum TTL by risk tier, renewal workflows, and auto-expiry |
| Re-evaluation triggers | Internet exposure, data class, auth/tenant, scanner/ruleset version, dependencies |
| Gate behavior | Which finding gates exceptions affect—**never overriding scan completeness** |
| Audit | Who created/edited/approved, timestamp, rationale, before/after diffs |
| Retention/privacy | Protecting code snippets, request headers, identities, tokens, and PII |

**There is no universal TTL, severity threshold, or approver count across all organizations.** Figures in this lesson are policy examples, not mandatory standards.

### Suggested Authority Matrix

| Role | Propose | Technical Triage | Accept Risk | Change Gate/Rule |
| --- | --- | --- | --- | --- |
| Developer | Yes | Supplies evidence | Never self-approves | Never unilaterally |
| Service owner | Yes | Confirms behavior/exposure | Per policy | Proposes |
| AppSec | Reviews | Primary | Reviews/challenges | Security review |
| Authorized risk owner | Reviews | Collaborates | Approves within authority | Per governance |
| CI/platform owner | Collaborates | Tool/coverage health | Never replaces risk owner | Implements post-approval |
| Release approver | Collaborates | Confirms gate state | Within release authority | Decides release per policy |

Ideally, never allow the same person to **both create an exception and approve it** on high-impact findings. Small organizations must still maintain compensating controls and conflict-of-interest oversight.

## 4. The Exception Register — Auditable by Others

Example **team-designed internal schema**, not a native Semgrep, CodeQL, or ZAP format:

~~~yaml
exception:
  id: "sec-exception-demo-017"
  kind: "accepted-risk"
  status: "approved"
  finding:
    canonical_id: "risk-root-cause-017"
    tool_observations: ["semgrep-observation-demo", "codeql-observation-demo"]
    weakness: "unsafe dynamic query construction"
    source_revision: "sample-commit-C1"
  scope:
    service: "synthetic-orders"
    module: "reports-api"
    endpoint: "GET /api/reports"
    environment: "isolated-staging-and-defined-release"
    affected_release: "candidate-v3"
  assessment:
    security_impact: "reviewed-example-high"
    exposure: "limited-by-approved-control"
    justification: "temporary migration constraint"
    compensating_controls:
      - "Server-owned allowlist in upstream gateway during migration"
      - "Restricted test/prod access by service policy"
    validation_evidence: "restricted://risk/demo-017/evidence"
  governance:
    requestor: "reports-team"
    technical_reviewer: "appsec-reviewer"
    risk_owner: "authorized-risk-owner"
    approved_on: "2026-12-07"
    expires_on: "2027-01-15"
    next_review_on: "2026-12-21"
    renewal_requires_new_review: true
  triggers:
    - "Service becomes publicly reachable"
    - "Authorization/tenant model changes"
    - "Scanner/query pack changes relevant to weakness"
    - "Evidence of active exploitation becomes available"
  remediation:
    ticket: "SEC-DEMO-017"
    target: "replace dynamic query with server-controlled mapping"
    retest_required: true
  audit:
    record_version: 1
    evidence_access: "restricted"
~~~

**This record is purely for learning modeling.** No real risk acceptance was created; `"approved"` in this example **authorizes nothing**, and hypothetical compensating controls require real verification if applied.

### Non-Negotiable Fields

- **Canonical finding/root cause:** avoids merging two distinct bugs sharing a CWE or splitting one bug into duplicate exceptions because multiple scanners flagged it.
- **Source/deploy scope:** an exception for an old release does not carry over automatically to a new release with different exposure.
- **Business context:** sensitive data, caller privileges, tenants, impact, and exploitability.
- **Evidence ref:** link to redacted, access-controlled evidence; never paste credentials into tickets.
- **Owner/approver/expiry:** if ownership is lost or expiry passes, flip immediately to **REVIEW_REQUIRED/EXPIRED**.
- **Compensating controls:** verify regularly—never write a control name on paper and trust it forever.

## 5. Exception Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> NEEDS_INFORMATION: Insufficient evidence
    NEEDS_INFORMATION --> REQUESTED: Evidence added
    REQUESTED --> REJECTED: Fails policy
    REQUESTED --> APPROVED: Signed by authority
    APPROVED --> REVIEW_DUE: Expiry / trigger changed
    REVIEW_DUE --> RENEWED: Re-evaluated + newly approved
    RENEWED --> REVIEW_DUE: Next cycle due
    REVIEW_DUE --> EXPIRED: Not renewed
    APPROVED --> CLOSED_FIXED: Fix + retest evidence
    RENEWED --> CLOSED_FIXED: Fix + retest evidence
    REJECTED --> [*]
    EXPIRED --> [*]
    CLOSED_FIXED --> [*]
~~~

### Rules at Each Step

1. **REQUESTED:** requestor documents root cause, impact, narrow scope, evidence, and remediation plan.
2. **NEEDS_INFORMATION:** never let "waiting for someone's reply" default to bypassing the gate.
3. **APPROVED:** requires valid authority and applies strictly within defined scope.
4. **REVIEW_DUE:** triggered by schedule or changed risk/exposure; never auto-renews.
5. **EXPIRED:** without fresh valid approval, gates/triage revert to normal blocking/handling policy.
6. **CLOSED_FIXED:** requires fix evidence, tests, scan retests, and matching deployments—never close solely because an alert vanished.

**Renewal is not just bumping a date in YAML.** Approvers must re-verify risk levels, confirm compensating controls work, check for new exploit intel, and review remediation progress.

## 6. Separating Display Mechanisms from Security Decisions

An issue can hold distinct statuses across **scanners**, **issue trackers**, and **risk registers**:

| Source | Example Statuses | What It Tells You |
| --- | --- | --- |
| Semgrep/CodeQL/SonarQube | Open, dismissed, suppressed, fixed per feature/version | How the tool/platform presents the finding |
| ZAP | Alert, confidence, risk, rule/plugin ID | Observation on HTTP requests/responses |
| AppSec triage | TP, FP, needs-information, duplicate | Technical analysis conclusion |
| Risk register | Accepted, rejected, due, expired | Authorized risk-acceptance decision |
| CI/CD gate | PASS, BLOCK, REVIEW_REQUIRED, INCOMPLETE | Policy verdict on exact commit/deployment |

**Never blindly sync "dismissed = fixed" or "suppressed = safe."** If Semgrep and CodeQL flag the same source–sink, the risk register can track **one canonical issue** while keeping **two tool observations** and separate fingerprints/versions; cross-tool matching belongs in triage.

## 7. Reviewing SAST False Positives Must Inspect Data Flows

Suppose Semgrep or CodeQL flags **SQL injection** in a Java/Spring service. Reviewers must never mark FP merely because "the service uses JDBC" or "validation exists."

### Example with Bound Values

~~~java
// SAFE example for data values: SQL text is a literal,
// user input is passed via bind parameter.
@GetMapping("/search")
public List<Map<String, Object>> search(@RequestParam String name) {
    return jdbc.queryForList(
        "SELECT id, name FROM synthetic_items WHERE name = ?",
        name);
}
~~~

If an overly broad rule flags SQLi solely on **jdbc.queryForList**, the reviewer must verify the **HTTP source**, SQL literal string, presence of the **bind parameter**, and query semantics. Only once rule assumptions are refuted can **FP** be recorded with evidence.

### Example That Remains Unsafe

~~~java
// INTENTIONALLY VULNERABLE, illustrating why "bind params exist" is insufficient.
String query =
    "SELECT id, name FROM synthetic_items ORDER BY " + sortBy;
return jdbc.queryForList(query);
~~~

For **SQL identifiers** like `ORDER BY` column names, JDBC placeholders cannot parameterize SQL grammar. The fix is a **server-controlled mapping/allowlist**, not "escaping a few characters" and dismissing the alert.

### Minimum Evidence Package When Concluding FP

- **Rule ID, version**, source revision, and flagged location.
- Source–sink path (if provided by the tool) and actual implementation.
- Why the rule's hypothesis fails in context, noting exact guards/validations.
- **Positive/negative tests** or unit tests where applicable.
- Reviewer, date, and **re-review trigger** if wrappers, frameworks, or query models change.

An **FP verified on commit C1** can become a real bug on C2 if someone deletes validation or alters dataflow. Never suppress an entire rule repo-wide over a single false observation.

## 8. Reviewing DAST False Positives Needs Exact Target, Session, and Workflow

A ZAP alert describes behavior on a **running app**, heavily dependent on **staging config, authentication state, role, reverse proxy, response headers, or fixtures**.

| Signal | What to Verify | Premature Conclusion to Avoid |
| --- | --- | --- |
| ZAP flags missing security header | Which route, resource, and deployment? Where does policy require headers? | All responses share the same impact |
| ZAP sees reflected content | HTML/JS/attribute context, encoding, content type, CSP? | Reflected XSS executed |
| ZAP sees HTTP 200 | Is body the private app or login page? Which principal? | Authenticated scan succeeded |
| API returns 403/404 | Did the request carry valid tokens, roles, and fixtures/state? | Authorization verified |
| ZAP sees only public URLs | Are logins, crawlers, and allowlists still working? | Zero private API vulnerabilities |

### DAST False-Assurance Example

~~~text
R0:
  Scope: 14 required API operations
  Authenticated valid baselines: 12
  Security-tested: 10
  Findings: 6

R1:
  Scope: 14 required API operations
  Authenticated valid baselines: 3
  Security-tested: 2
  Findings: 0
  Evidence: token refresh failed, remaining endpoints returned 401
~~~

**R1 is not "clean"**; it is **INCOMPLETE_DAST_AUTH/COVERAGE**. You cannot file a "0 findings" exception to skip private APIs. Restore test identities, contexts, session handling, and fixtures, then re-run across the authorization/operation matrix.

### When a ZAP Alert Is Genuinely an FP

Suppose a rule flags a header irrelevant to a **pure JSON API** per AppSec policy. The reviewer inspects the **exact request/response**, verifies which security property applies, cites the policy reference, and documents why the **alert is inapplicable in context**. If that API later serves HTML, the exception must be **re-evaluated**.

## 9. Accepting Genuine Risk: Evaluating Impact and Compensating Controls

A **true positive** that cannot be patched in the current release demands an accountable decision, not a casual "won't fix" checkbox.

### Suggested Evaluation Matrix

| Dimension | Question |
| --- | --- |
| **Exposure** | Internet-facing or internal, and under what access controls? |
| **Data sensitivity** | PII, secrets, internal docs, or aggregated data? |
| **Privilege** | Anonymous, user, admin, or service-to-service? |
| **Exploit preconditions** | Which features, roles, states, or timings are needed? |
| **Impact** | Confidentiality/integrity/availability and business consequences? |
| **Evidence quality** | Static path or dynamic proof, root cause confirmed? |
| **Compensating controls** | Actively enforced, monitored/tested for effectiveness, and owned? |
| **Timeframe** | When will it be fixed, and how long is the exception? |
| **Change triggers** | What happens when architecture, auth, tools, or exploit intel change? |

**CVSS, CWE, and tool severity** help categorize issues, yet never replace assessing exploit preconditions and business impact. "Tool High" does not automatically equate to a formal business risk rating.

### Consequences of Over-Broad Suppressions

~~~yaml
# Illustrates an anti-pattern: DO NOT apply.
ignore:
  - "*"
reason: "too many security alerts this sprint"
expiry: "never"
~~~

This is not valid Semgrep/CodeQL/ZAP syntax; it illustrates the **wrong mindset**. The right rule is **narrowest verifiable scope**—such as one canonical finding ID, file/symbol, release context, rationale, and explicit expiry. If a tool's native suppression lacks granularity, enforce **tracking/risk gates at the governance layer** rather than blinding detection.

## 10. Periodic Review Cadence: Risk- and Event-Driven, Not Calendar-Only

A maintenance program requires **two trigger types**: *cadence-based* and *event-based*. The schedule below is an **operational example** adaptable to risk tier and staffing:

| When | Activity | Deliverable and Owner |
| --- | --- | --- |
| **Every PR** | Verify required checks, diff findings, new/edited suppressions | PR evidence; developer + CI/AppSec policy |
| **Every release** | Review accepted risks touching build/deploy, valid DAST baselines, and scope | Release risk summary; service/release owner |
| **Weekly** | Triage queue, expiring exceptions, scanner failures, FP clusters | Triage board, overdue list; AppSec |
| **Monthly** | Review rule/config drift, FP trends, DAST auth/fixture coverage | Coverage & tuning report; AppSec + platform |
| **Quarterly** | Evaluate tool versions, rule suites, risk trends, backlogs, maturity roadmap | Quarterly improvement plan; security steering |
| **Immediately on major change** | Rebaseline after framework migrations, API/auth shifts, major scanner updates | Comparison report and approval |
| **Immediately on new signal** | Advisories, exploit evidence, security incidents, critical exposure changes | Reassessment ticket; risk owner |

**Do not treat weekly/monthly/quarterly cadences as mandatory SLAs.** High-exposure systems may need instant event-triggered action; smaller teams need realistic cadences that prevent unmanaged exception pileups.

### Reviewing Exceptions by "Due Date" and "Changed Context"

An exception approved until **2027-01-15** is not immune to earlier review. If the service moves from private to public on **2026-12-20**, the **exposure changed** trigger must force immediate reassessment before expiry. If the risk owner leaves the team, **transfer ownership and re-approve per policy** rather than leaving orphaned exceptions.

## 11. Automatically Detecting Expiring Exceptions

Teams can run an exception-register checker job:

~~~text
Daily exception-review job (pseudocode):
  read versioned exception register
  validate schema and approval provenance
  for each approved/renewed record:
      if owner missing or approver invalid:
          mark REVIEW_REQUIRED and notify owners
      else if risk/exposure trigger fired:
          mark REVIEW_DUE and notify risk owner
      else if expiry date passed:
          mark EXPIRED and apply risk gate policy
      else if expiry within review lead-time:
          create/refresh review ticket
  publish summary without secrets
  preserve immutable audit history
~~~

Automation should **alert and support decisions**, never **auto-renew**. Enforce explicit timezones and standardized date formats, especially across distributed teams.

### Required Outputs

- Counts of **APPROVED, REVIEW_DUE, EXPIRED** exceptions broken down by owner and risk tier.
- Lists of records **missing owners or evidence**, not just raw totals.
- Cases **auto-suppressed** without matching valid governance decisions.
- Exceptions that lost links to **finding fingerprints/root causes/source versions** after scanner upgrades.
- Action items per owner; dashboards never expose raw credentials, HTTP tokens, or user data.

**Never lump unexpired exceptions into "vulnerabilities fixed" on dashboards.** Display *known accepted* backlogs separately so leadership never misreads security posture.

## 12. "Tool Updates" Span More Layers Than a Version Bump

In DevSecOps, a scanner is never a single standalone binary. Independent layers shift:

| Layer | Semgrep Example | CodeQL Example | ZAP Example |
| --- | --- | --- | --- |
| **Engine/CLI** | Semgrep CLI/engine version | CodeQL CLI/extractor | ZAP core version |
| **Detection content** | Registry/custom YAML rules, taint rules | Query packs/libraries/suites | Passive/active scan rules, add-ons |
| **Analysis context** | Languages, ignores, path filters, diff/full | Build mode, database, source mapping | Context, users, session/auth, API spec |
| **Execution environment** | Image/runner, Git checkout | JDK/compiler, build cache | Staging target, proxy/network, resource limits |
| **Reporting** | JSON/SARIF schema, fingerprints | SARIF and analysis categories | JSON/HTML/alerts, normalization |
| **Gate/policy** | Rule severity/CI blocking | Code scanning alert configuration | Risk/confidence thresholds, automation jobs |

An engine upgrade **may** improve parsing or dataflow, yet it can also alter fingerprints/locations, consume more RAM/CPU, or spike FPs. Upgrading a ZAP add-on can send new request types unless scan profiles stay controlled.

### Pinning at the Right Granularity

- Pin **tool versions** and, where supported, **container image digests**.
- Pin **rule/query pack revisions/digests**—never rely on "default."
- Record **CI action versions**, runner/JDK/build profiles, and flags affecting analysis.
- For ZAP, record **core/add-on versions**, profiles, contexts, auth, APIs/fixtures, and budgets.
- Record the **source commit/deployment digest** under analysis.
- Record **normalizer/dedup policy versions** when outputs pass through aggregators.

**Pinning versions** aids reproducibility, not perpetual freezing. Patch scanners on advisories and check compatibility—especially because scanners/runners read sensitive source and HTTP traffic.

## 13. Seven-Stage Safe Upgrade Process

~~~mermaid
flowchart TD
    A["1. Discover & approve change"] --> B["2. Pin old S0 / candidate S1"]
    B --> C["3. Golden tests + representative projects"]
    C --> D["4. Shadow dual-run on same code"]
    D --> E["5. Diff findings, coverage, runtime, errors"]
    E --> F{"Acceptance criteria satisfied?"}
    F -->|No| G["Tune / defer / rollback candidate"]
    G --> C
    F -->|Yes| H["6. Warn rollout + triage"]
    H --> I["7. Enforce + monitor drift"]
~~~

### Step 1 — Propose Change

Drivers include **security advisories, support lifecycles, rule enhancements, framework compatibility, scan performance**, or coverage regressions. Document owners, scope, planned edits, and **explicit non-changes** to avoid shifting multiple variables at once.

### Step 2 — Freeze Old Baseline

Save report **R0**, scanner **S0**, ruleset **Q0**, commit/deploy **C0**, scan roots, languages, policies, managed source/build/DAST credentials, and artifact checksums. If the old baseline was **INCOMPLETE**, state where—never retroactively polish it.

### Step 3 — Run Labeled Regression Suite

Maintain independent **positive** and **negative fixtures** for priority bug patterns. For ZAP, run **synthetic HTTP flows** against authorized staging—never fire payloads at production.

### Step 4 — Shadow Dual-Run on Identical Inputs

Hold **source C0** and staging runtime/fixtures constant:

~~~text
R00 = C0 + Scanner S0 + Rules Q0
R01 = C0 + Scanner S1 + Rules Q1

R00 → R01 = detector/config/engine delta
NOT automatically code-introduced regressions
~~~

To measure code changes separately, add **C1** under identical scanner/rules:

~~~text
R11 = C1 + Scanner S1 + Rules Q1
R01 → R11 = code/deployment delta under same detector
~~~

For DAST, verify identical **base URLs, deployment digests, roles/tenants, endpoint inventories, fixture states, valid scanner sessions, and request budgets**. If targets differ, mark **NOT_COMPARABLE** before looking at alert counts.

### Step 5 — Evaluate Delta

Verify **coverage, query/rule execution, parser/build/auth failures, performance, duplicate matching, FP rates, and confirmed TPs**. Changing a rule's severity can alter gate outcomes without spawning new findings; a new rule spotting an old bug is **newly detected**.

### Step 6 — Warn Rollout

Use **shadow or warn** modes with defined scope/duration and triage owners; never mass-suppress just to keep CI green. **High-impact TPs** uncovered in shadow still require risk-policy action.

### Step 7 — Enforce and Monitor

Post-acceptance and approval, enable **required checks**, log transition records, and monitor runtime, coverage, and exceptions. Keep a **rollback plan**, remembering that rolling back a scanner never absolves fixing genuine vulnerabilities it already found.

## 14. Controlling Semgrep Changes

Semgrep runs via **scan**, **ci**, and policy configurations depending on organizational setup. Different modes do not automatically match in **finding counts, blocking verdicts, or diff-aware presentation**.

### Semgrep Update Technical Checklist

1. Record **Semgrep CLI/engine versions** before/after and install source.
2. Pin **rule YAML/registry pack revisions**; flag added, removed, renamed, and re-severity rules.
3. Reconcile CLI `--config`, includes/excludes, `.semgrepignore`/`.gitignore`, and rule `paths`.
4. Verify complete coverage of **Java, TypeScript, or required languages**—never assume "scanner installed" = all languages covered.
5. For custom rules, run **Semgrep rule tests** across positive/negative fixtures.
6. Inspect **parser errors, skipped files**, scan roots, and working directories.
7. Triage shifted alerts by **source/sink/sanitizer semantics**, not just line numbers.
8. If switching from full to PR/diff mode, document **historical code coverage policy** and full-scan schedules.

### Reference CLI Example

~~~bash
# On HYPOTHETICAL source with reviewed rules; illustrative only.
# Pin Semgrep CLI and configs in real CI; avoid vague "latest".
semgrep --version
semgrep scan \
  --config ./security/semgrep-policy.yml \
  --json \
  --output semgrep-full.json \
  ./services ./apps
~~~

The command shows only the **specified target scan structure**; achieving required coverage still depends on **ignore rules, languages, parsing, resource limits, and execution status**. `semgrep-full.json` may capture only findings and metadata rather than a full inventory of scanned files; pair with target/skip diagnostics.

### Tuning Down False Positives Without Creating False Negatives

Before disabling a noisy rule:

- Collect **reviewer-verified TPs/FPs** across multiple projects/contexts.
- Write **negative fixtures** for safe patterns and **positive fixtures** for dangerous paths.
- Narrow matching or improve taint modeling along **real sources and sinks**, rather than adding `services/` to ignores.
- Validate on a **holdout set not used during tuning** to confirm coverage stays intact.
- Record **rule version + rationale + reviewers + re-review triggers**.

**Rule tuning is a detector change**, so vanished findings classify as **resolved by detector change** or **verified FP**, never **verified fixed in code**.

## 15. Controlling CodeQL Changes

CodeQL outcomes shift across **CLI/extractors, database build modes, JDKs/build tools, dependency graphs, query packs/libraries, and SARIF uploads**.

### Five Common Risks

| Change | Risk | Verification |
| --- | --- | --- |
| New CLI/extractor | Different AST/dataflow or fingerprints | Same-code dual-run, regression queries |
| New query suite/pack | Rules/models add or drop source–sink paths | Positive/negative fixtures + root-cause mapping |
| Build command changed | Database omits critical modules | Build logs, source archives, extraction diagnostics |
| Build mode changed | Java/Kotlin support levels differ | Verify language-specific support and coverage |
| SARIF/upload config changed | Duplicate/stale analyses or shifted alert display | Analysis origin/category/branch/source SHA |

### Java/Kotlin Note

Under **build-mode none**, CodeQL analyzes **Java** yet skips **Kotlin** per official build-options docs. Whenever Kotlin is mandatory in scope, select **autobuild or manual** with proper build commands and verify database source coverage. Never apply the same logic blindly to `javascript-typescript`, which uses separate profiling/extraction.

### Illustrative Query Suite Regression

~~~text
Given known Java/Spring SQL path:
  HTTP request parameter → helper → dynamic SQL sink

Old CodeQL Q0:
  verified detection = true

Candidate CodeQL Q1:
  no finding

Decision:
  DO NOT call issue fixed.
  Confirm code/source revision and database extracted source.
  Check query pack models and suppression.
  Investigate detection regression before enforcing Q1.
~~~

A **CodeQL path-problem** is a static modeled data path, **not an HTTP trace or exploit proof**. Confirm runtime impact with authorized review/test harnesses and appropriate DAST.

Official documentation references: [CodeQL CLI documentation](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual), [CodeQL build modes](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages), and [CodeQL query packs](https://codeql.github.com/docs/codeql-cli/using-codeql-packs/).

## 16. Controlling OWASP ZAP Changes

ZAP spans **core**, **add-ons/scan rules**, **contexts**, **users/authentication**, **automation jobs**, and **scan policies**. Upgrading one layer can alter both coverage and staging load.

### What to Record Before and After

- **ZAP core version**, key add-on versions, and report templates/schemas.
- Scope includes/excludes, **target base URLs**, redirects, and egress allowlists.
- Discovery mechanisms: **manual Proxy History, Spider, Ajax/Client Spider, OpenAPI import** if used.
- **Passive rules** and **active rules**, policy rule IDs, thresholds, confidences, max requests.
- Test accounts, principals/roles/tenants, session refreshes, CSRF tokens, fixtures, and API methods.
- **RPS/concurrency, spider depth/duration, overall timeouts, 429/5xx stop criteria**.
- Recorded run evidence, redacted HTTP observations, and tested operations list.

### Passive Scans Are Not Active Scans

ZAP **Baseline Scan** is a packaged workflow pairing spidering with passive analysis; it does not equal a Full/Active Scan. **Spiders still emit HTTP requests**, so authorize and bound them wherever endpoints have side effects or sensitive data.

A newer add-on may raise passive alerts on unchanged code. **Newly detected** alerts need triage rather than blaming developers for regressions. Conversely, falling alert counts caused by expired sessions represent a **coverage regression**, not reduced risk.

### Post-Upgrade Verification Sequence

1. Deploy target to **isolated staging with identical deployment digest** and synthetic data.
2. Verify **/health** and at least one private read-only endpoint under the right principal.
3. Compare **API operations discovered** and **valid baseline** operations against the previous run.
4. Diff enabled/disabled rule/plugin IDs and verify zero out-of-scope requests.
5. Run **passive observation** first; invoke approved active profiles only if required.
6. Enforce rate/concurrency caps and stop on login loops, 429s, 5xx/load spikes, or side effects.
7. Triage new and vanished outputs under identical roles, fixtures, and states.
8. Confirm cleanup, redacted reports, and version rollout verdict.

Official references: [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/), [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/), and [ZAP Scan Policy](https://www.zaproxy.org/docs/desktop/addons/active-scan/).

## 17. You Cannot Judge ZAP by Alert Counts Without Authenticated Coverage

An API with 10 operations may require 20+ test cases because each must test **anonymous, USER-A, USER-B, owner-A/owner-B, and CREATED/EXPIRED**. Counting URLs misses authorization logic.

### Example Mandatory Matrix

| Case | Principal | Resource Owner | State | Expected |
| --- | --- | --- | --- | --- |
| `GET /orders/A` | USER-A | A | ACTIVE | 200 with A's data |
| `GET /orders/B` | USER-A | B | ACTIVE | 403/404, no leak of B's data |
| `GET /orders/B` | USER-B | B | ACTIVE | 200 with B's data |
| `GET /orders/A` | Anonymous | A | ACTIVE | 401 |
| `POST /orders/A/preview` | USER-A | A | CREATED | Succeeds per contract/nonce |
| `POST /orders/A/preview` | USER-A | A | EXPIRED | Rejected, zero side effects |

When upgrading ZAP, a **valid-baseline case** must confirm the request cleared authentication/schema/fixtures and reached the target business state; only then measure **security-tested cases**. Returning **401** because the scanner dropped its token is **not the intended authorization test outcome**.

### Why Track Fixtures and Sessions?

~~~text
R0: USER-A + order-A + ACTIVE state
R1: anonymous + order-A + EXPIRED state

R0 alert = 2
R1 alert = 0

Conclusion: NOT_COMPARABLE.
Action: restore identity/fixture/state, rerun with same profile.
~~~

For multi-step workflows, validate **CSRF/nonces/state**; macros or fixture-reset harnesses must never silently switch user roles or submit live money transfers/data deletions during tests.

## 18. Backward Compatibility and Report Stability

Upgrades can shift **fingerprints, locations, deduplication, or severity labels** without altering root causes. Never rely solely on **raw count** diffs:

| R0 | R1 | Likely Cause | Action |
| --- | --- | --- | --- |
| Rule ID A at file X:75 | Rule ID B at file X:102 | Rule renamed + lines added | Compare semantics/source–sink |
| One query path | Three query paths to same sink | Split/dedup shifted | Review root-cause count |
| Five ZAP alerts | One ZAP alert | Scanner profile/role changed | Inspect operations and rules |
| Finding disappeared | Scanner excluded directory | Coverage loss | Never close as fixed |
| Finding disappeared | Code added guard & tests PASS | Potentially fixed | Retest full source/deploy |
| FP dismissed on C0 | Finding returns post rule update | Fingerprint/logic shifted | Re-review context; no auto-suppress |

### Aggregation System Rules

- Preserve **raw tool reports** linked to canonical issues rather than keeping only normalized counts.
- Store **normalizer/matcher versions** and mapping confidence.
- Never use **CWE** or severity as a finding's unique identifier.
- Across source renames, inspect **symbols, source–sink paths, API contexts, and fix diffs**.
- When matching confidence is low, hold as **UNMATCHED/NEEDS_REVIEW** rather than auto-creating new bugs or marking fixed.

## 19. Criteria to Approve or Roll Back an Upgrade

| Status | Example Condition | Decision |
| --- | --- | --- |
| **APPROVE** | Required scope met, golden tests pass, key output deltas triaged | Enforce per policy |
| **SHADOW_ONLY** | Higher coverage, yet FPs need owned/deadlined tuning | Observe; fix genuine TPs immediately |
| **REVIEW_REQUIRED** | Widespread fingerprint shifts, unmapped risks | Review before enforcement |
| **REJECT/ROLLBACK** | Missing required modules or regression misses known TPs | Restore previously verified version |
| **INCOMPLETE** | Scanner/build/auth failed, missing source/archive, missing artifacts | Re-run; draw no conclusion |
| **STOPPED_FOR_SAFETY** | DAST out of scope, login loops, 429/5xx, or side effects | Halt and investigate |

### Rollback Does Not Resolve Discovered Risks

If CodeQL query pack S1 uncovers a genuine command injection in C0 before rolling back due to a parser bug, that finding remains a **known risk**. Keep the ticket and evidence; reverting to S0 for stability never turns S1's true findings into false positives.

### How Long Should Old Versions Be Retained?

Keep **reproducible artifacts and configs for the policy retention period** alongside rollback plans, yet never freeze outdated scanners **indefinitely** out of fear of alert spikes. If an older tool carries security advisories or lacks support for new languages, plan isolation or rule migration rather than assuming full protection continues.

## 20. When Must Exceptions Be Re-Reviewed Immediately After Upgrades?

Not every exception needs re-approval on every patch bump, yet you must catch exceptions impacted by:

1. **Changed finding fingerprint/rule ID** breaking mapping certainty.
2. **Changed severity or source–sink model** for the same issue.
3. Previously ignored rule now catches **different paths/sinks**.
4. Framework upgrade invalidating **assumed guards/validations**.
5. ZAP begins covering new roles/routes, altering **exposure**.
6. Exception scoped to **internal networks** while service becomes Internet-facing.
7. **Compensating controls** removed, mis-scoped, unowned, or failing effectiveness checks.
8. **Expiry approaching** with stalled remediation or changing exploit intelligence.

### Example New-Rule Impact

~~~text
Original FP decision:
  Query Q0 reported SQL injection on fixed literal SQL;
  human review confirmed all dynamic values use bind parameters.

New query Q1:
  Identifies a different flow into ORDER BY identifier expression.

DO NOT:
  Reuse Q0 dismissal blindly because both are "SQL injection".

DO:
  Review Q1 source–sink and identifier mapping,
  classify as TP/FP/NEEDS_INFORMATION,
  update canonical issue linkage and decision.
~~~

**Re-reviews depend on semantic and risk-context shifts**, not merely alerts firing on upgrade day.

## 21. Quality Gate: Run Completeness First, Risk Evaluation Second

A trustworthy gate separates **process outcome**, **coverage outcome**, and **security verdict**.

~~~mermaid
flowchart TD
    A["CI security run"] --> B{"Exact commit/deploy, version, report?"}
    B -->|No| X["INCOMPLETE: fix execution/evidence"]
    B -->|Yes| C{"Required files, languages, API roles/states tested?"}
    C -->|No| X
    C -->|Yes| D{"Scanner/parser/build/auth errors?"}
    D -->|Yes| X
    D -->|No| E["Normalize + triage observations"]
    E --> F{"Exceptions valid, scoped, not expired?"}
    F -->|No| G["REVIEW_REQUIRED / BLOCK"]
    F -->|Yes| H{"Blocking risk per policy?"}
    H -->|Yes| G
    H -->|No| I["PASS within documented scope"]
~~~

### Mandatory Outcome Matrix

| Status | Meaning | Action |
| --- | --- | --- |
| **COMPLETED_NO_FINDINGS** | Scanner finished within declared scope with zero rule matches | May PASS **per policy, never absolute guarantee** |
| **COMPLETED_WITH_FINDINGS** | Scanner finished with observations | Triage and apply risk gates |
| **REVIEW_REQUIRED** | Insufficiently reviewed issues or exceptions | Owner & deadline; typically blocks required stages |
| **INCOMPLETE_SCANNER** | Tool crash, bad config, unreadable report | Never fabricate empty reports |
| **INCOMPLETE_COVERAGE** | Missing files/modules/rules/operations/roles/fixtures | Restore coverage or authorized exception while flagging gap |
| **TIMED_OUT** | Scan failed to finish | Adjust budgets/performance; never mark clean |
| **STOPPED_FOR_SAFETY** | DAST caused abnormal impact or left scope | Halt immediately, notify owner |
| **BLOCKING_RISK** | Policy-blocking issue without valid exception | Block/mitigate per policy |

**0 findings in raw JSON** can be valid **or** mean the scanner skipped the real target. CI must prove scan, source, and coverage validity before interpreting zero.

### Specific Rule for Exceptions

**Exceptions never convert `INCOMPLETE_SCANNER` into `COMPLETED_NO_FINDINGS`.** A coverage exception may permit release under organizational risk review, yet **test records must still disclose the untested portion**. Risk owners accept the risk of missing evidence—they do not manufacture evidence.

## 22. Gate Pseudocode Checking Exceptions and Expiries

~~~text
function decide(securityRun, requiredScope, register, policy):
    if securityRun.safetyStop:
        return STOPPED_FOR_SAFETY
    if not securityRun.matchesSourceAndDeployment:
        return INCOMPLETE
    if not securityRun.scannersCompleted or not securityRun.reportsReadable:
        return INCOMPLETE
    if not securityRun.covers(requiredScope):
        return INCOMPLETE_COVERAGE

    findings = reviewAndCorrelate(securityRun.observations)
    for finding in findings:
        exception = register.findApplicableException(finding)
        if exception exists:
            if not exception.hasValidApproval:
                return REVIEW_REQUIRED
            if exception.isExpired or exception.contextChanged:
                return REVIEW_REQUIRED
            if not exception.scopeContains(finding, securityRun):
                return REVIEW_REQUIRED
        else if policy.isBlocking(finding):
            return BLOCKING_RISK

    if findings.anyCriticalUnknownUnderBlockingPolicy:
        return REVIEW_REQUIRED

    return PASS_WITH_DOCUMENTED_SCOPE
~~~

**Pseudocode does not implement** root-cause matching, approver verification, or build-coverage inspection by itself. Those functions require reviewed **schemas, tests, and sources of truth**. If policy mandates immediate blocking on critical unknowns, return **BLOCK** rather than `REVIEW_REQUIRED`. Never store the exception register inside the repository where untrusted PRs can edit it to bypass their own gate.

## 23. Illustrative CI/CD Workflow for Continuous Maintenance

Implementation varies by environment. A GitHub Actions skeleton illustrating **separated responsibilities**:

~~~yaml
# ARCHITECTURAL EXAMPLE, NOT A READY-TO-RUN WORKFLOW:
# the scripts below must be implemented and tested by the team.
name: devsecops-maintenance

on:
  workflow_dispatch:
  pull_request:
  schedule:
    - cron: "17 3 * * 1"

permissions:
  contents: read

jobs:
  scan-and-evaluate:
    runs-on: ubuntu-latest
    timeout-minutes: 50
    steps:
      - uses: actions/checkout@v4
      - name: Verify approved scanner/ruleset manifests
        run: ./ci/security/verify-toolchain-and-source.sh
      - name: Run approved SAST profiles
        run: ./ci/security/run-pinned-sast.sh
      - name: Check required source/rule execution evidence
        if: always()
        run: ./ci/security/verify-sast-completeness.sh
      - name: Check exception approvals and expiry
        if: always()
        run: ./ci/security/verify-exception-register.sh
      - name: Evaluate and publish redacted gate results
        if: always()
        run: ./ci/security/evaluate-and-publish.sh
~~~

This is a **workflow skeleton**—no `./ci/security/` scripts, Semgrep/CodeQL installations, or approval backends exist here. In real CI, pin actions to **reviewed SHAs** rather than floating tags, and enforce PR permissions and trust boundaries. Scripts running after failures must **distinguish missing artifacts from valid empty findings**, never emitting empty JSON to turn gates green.

### Why Not Put Active ZAP on Every PR?

DAST needs a **running deployment, target authorization, test identities, fixtures, network policies, and resource budgets**. A PR source-build job rarely provides a safe environment for active scanning. Run DAST on **release-candidate/scheduled staging** per policy, referencing the **deployment digest** rather than just commit SHAs.

### Two Control Tiers

- **Local/PR feedback:** affordable rules, early detection, new-finding triage, scanner status checks.
- **Scheduled/release assurance:** full/deep analysis, role/state DAST, coverage/exception expiry reviews, and dashboard improvements.

Never assume a deep scan yielding fewer findings is safer; **broken auth or shrunken scope** can cause it. Trust results only after confirming coverage.

### Limitations of `if: always()`

`if: always()` helps upload reports after prior step failures, yet **does not guarantee execution if the runner crashes, cancels, times out, or drops network**. Missing evidence must yield **INCOMPLETE** in an external required check—never auto-PASS. For staging data, run **independent TTL/cleanup jobs** in case runners terminate abruptly.

## 24. Sample Evidence Record for a Tool Upgrade

~~~yaml
# ILLUSTRATIVE INTERNAL SCHEMA, not a Semgrep/CodeQL/ZAP report.
scanner_change:
  change_id: "sec-tool-upgrade-demo-024"
  reason: "Update CodeQL query suite and ZAP passive add-ons"
  scope: "synthetic-orders-service"
  owner: "appsec-tooling"
  old_baseline: "security-run-R00"
  candidate_run: "security-run-R01"

  source:
    revision: "same-source-C0"
    staging_deployment: "same-approved-image-D0"
    required_modules: ["api", "auth"]
    required_api_cases: 12

  toolchain:
    codeql_old: "Q0-with-pinned-version"
    codeql_candidate: "Q1-with-pinned-version"
    zap_old: "Z0-with-pinned-addons"
    zap_candidate: "Z1-with-pinned-addons"

  validation:
    sast_completed: true
    analyzed_modules_before: 2
    analyzed_modules_after: 2
    dast_auth_valid_baselines_before: 12
    dast_auth_valid_baselines_after: 12
    parser_or_build_errors: false
    scan_safety_stop: false
    regression_fixtures: "reviewed-fixture-run"

  findings:
    newly_detected_candidates: 8
    confirmed_true_positives: 3
    false_positives: 2
    needs_information: 3
    mapping_evidence: "restricted://demo-024/mapping"

  exceptions:
    register_snapshot: "restricted://demo-024/exceptions"
    affected_records_re_reviewed: "record-actual-reviewed-count"

  decision:
    status: "SHADOW_ONLY"
    reason: "Three candidates await technical review"
    proposed_enforcement: "after-required-triage"
    authorized_reviewer: "appsec-lead"
  evidence:
    reports: "restricted://demo-024/raw-reports"
    run_manifest: "restricted://demo-024/manifest"
    hashes: "restricted://demo-024/checksums"
~~~

**All figures are hypothetical.** `SHADOW_ONLY` never permits ignoring the 3 confirmed TPs; they still follow risk policy. In real records, keep token-bearing URLs or raw HTTP out of broad-access files; use access-controlled references and redacted summaries.

## 25. Improvement Metrics: Measuring Quality, Speed, and Cost Together

A dashboard showing only alert counts creates bad incentives: teams turn off rules to drive charts down. Metrics must reflect **coverage, correctness, handling time, and operations**.

| Metric | Definition | Pitfalls |
| --- | --- | --- |
| **Required SAST coverage** | Required source units/sections validly analyzed | One file scanned by two tools is not counted twice |
| **DAST valid-baseline coverage** | Required operations/roles/states with valid requests | 401 from broken login is not a valid baseline |
| **Security-tested coverage** | Cases passing full security assertions / required | Not the same as spidered URLs |
| **Triaged findings ratio** | Findings needing review with verdicts / findings needing review | Never assign unknowns to FP |
| **FP rate on reviewed sample** | FP/(TP+FP) in reviewed set | Do not extrapolate across whole scanner if sample skewed |
| **Exception expiry compliance** | Overdue records resolved on time | Never auto-renew to polish metrics |
| **Median/p95 triage time** | Time from observation to verdict | Inspect high-risk priorities separately |
| **Fix verification time** | From fix to retest on exact deployment | Never close because alert disappeared |
| **Scanner failure rate** | Failed/incomplete runs / required runs | Never drop failed runs from denominators |
| **Ruleset drift** | Tools/rules/configs diverging from approved versions | "Latest" can change silently |
| **Scanner runtime/cost** | CPU, RAM, CI minutes, DAST request budgets | Never optimize by dropping coverage |
| **Risk backlog by age** | Verified open issues by age, exposure, and priority | Never mix accepted risks with fixed |

### Calculating Coverage with Clear Denominators

Suppose a project requires **30 DAST scenarios**; 27 achieve valid baseline requests, and 21 complete security assertions:

\[
\text{Valid-baseline coverage}=\frac{27}{30}=90\%
\]

\[
\text{Security-tested coverage}=\frac{21}{30}=70\%
\]

Thus, stating "100% of ZAP jobs succeeded" is insufficient; disclose **21/30 security-tested**, 3 lacking valid baselines, and 6 awaiting security assertions. These numbers are **math practice**, not live KPIs.

### Precision Needs Independent Labels

On a **sample evaluated TP/FP**, compute:

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

Computing **recall** requires knowing **FNs** from an independent ground-truth corpus:

\[
\text{Recall}=\frac{TP}{TP+FN}
\]

**You cannot estimate recall solely from scanner findings**: missed issues never show up in that list. When sampling only fired alerts, report honestly as **precision on reviewed alerts** rather than extrapolating to the entire detector. When a denominator is 0, the metric is **undefined**—never fill in 100%.

## 26. Evidence-Based Improvement Cycles

Each review cycle should yield a **small improvement backlog with owners, deadlines, and acceptance criteria**, not just a KPI slide deck.

### Action Review Examples

| Observation | Root-Cause Question | Action | Acceptance Criteria |
| --- | --- | --- | --- |
| Java query rule FPs spike | Model misinterprets JDBC binding? | Rule tests + negative fixtures | TP fixtures retained, sample FPs fall |
| CodeQL misses Kotlin | Build mode or extractor? | Use fitting build + inspect DB | Required Kotlin source appears in DB |
| ZAP private case coverage drops | Token, fixture, or state? | Fix authenticated test harness | Required cases match principal & response |
| 10 exceptions expiring soon | Do owners have bandwidth? | Triage/renew/fix with approvals | Zero expired exceptions lacking decisions |
| SAST runtime doubles | New rulepack, cache, or build? | Profile and set resource limits | Cut runtime **without losing coverage/TPs** |
| Scanner image advisory | Dependency or permissions? | Upgrade + dual-run + pin | New version approved, artifacts valid |

### Simplified DevSecOps A3/PDSA

1. **Problem:** define using metrics with denominators and context.
2. **Cause hypothesis:** connect tool configs, workflows, source shifts, and coverage.
3. **Experiment:** change one controlled variable using same-code tests and fixtures.
4. **Evidence:** before/after raw outputs, run manifests, statuses, and reviewers.
5. **Decision:** adopt, adjust, or roll back per pre-set criteria.
6. **Standardize:** update SOPs, required checks, onboarding templates, and metrics.

**Do not turn every meeting into a policy rewrite.** Without evidence, keep hypotheses as tests. When security-critical signals drop, prioritize restoring scanner/authorization coverage over shaving job seconds.

## 27. Securing Scanner Infrastructure Is Part of the Roadmap

SAST tools read **source code and sometimes execute build scripts**; DAST tools observe **HTTP requests, cookies, tokens, and app data**. They form part of your supply chain and trust boundaries.

### Risks to Review Periodically

- CI checkouts/builds from **untrusted PRs** must never access production secrets or privileged networks.
- CodeQL/manual builds can **execute repo scripts**; restrict runner privileges.
- Semgrep/CodeQL remote analysis, SaaS integrations, or extensions may transmit code/metadata; verify organizational policy.
- ZAP credentials hold **least privilege** for staging and follow lifecycle rotation/revocation.
- DAST scope enforces **allowlists for hosts, methods, paths, RPS/concurrency, timeouts, and redirects**.
- Never store raw **Authorization, Cookie, Set-Cookie, session tokens, reset links, or PII** in public artifacts.
- Tool images/actions require **provenance, version pins, advisory reviews**, and rollbacks.
- Exception registers and Quality Gate policies must resist unauthorized edits and keep **audit trails**.
- Log/report retention must match risk; source code inside SARIF/CodeQL archives can be sensitive.

### A Dangerous Mistake Disguised as "Optimization"

Granting scanners admin privileges, disabling TLS checks, opening staging DAST to the internet, or turning off MFA/CSRF in production **is never a valid fix** to boost scan success. When automation hits friction, use **test identities, isolated staging, mocks, or reviewed API harnesses**—and report untested areas honestly if blocks remain.

## 28. Integrated Operations Scenario: Three Signals Firing Together

Suppose a late-quarter sprint shows:

~~~text
SERVICE: synthetic-orders-api
EVENT A:
  Risk exception E-17 expires in 5 days.
  Original exposure: internal only.
  New release exposes reporting API through public gateway.

EVENT B:
  Semgrep S1 candidate introduces 18 raw alerts on unchanged source C0.
  Reviewed so far: 7 TP, 6 FP, 5 needs-information.
  Scanner S1 target coverage matches S0.

EVENT C:
  ZAP Z1 candidate reports 0 alerts (old Z0 reported 4).
  Valid authenticated cases: Z0=11/12, Z1=3/12.
  Cause: token refresh fails on private APIs.

RELEASE: candidate R3 is awaiting gate decision.
~~~

### Decisions per Event

| Event | Assessment | Required Action |
| --- | --- | --- |
| **E-17** | Public exposure alters risk context, needs review **before expiry** | Trigger REASSESSMENT now; owner verifies compensating controls/permissions |
| **18 Semgrep alerts** | Same source, new detector; not 18 code-new bugs | Triage 7 TPs by risk, 6 FPs with evidence, 5 unknowns |
| **ZAP 0 alerts** | Auth coverage collapsed, **incomparable** to Z0 | Fix auth/fixtures and re-run; never mark private surface clean |
| **Release R3** | Exposure-shifted exception, unknowns, and DAST gap | BLOCK/REVIEW_REQUIRED per policy, never auto-PASS |

### Subsequent Steps

1. Service owner verifies whether E-17 remains valid under **public exposure** or must be fixed pre-release.
2. AppSec maps the 7 TPs to root causes and flags blocking risks; never ignore TPs due to FP rates.
3. Platform fixes ZAP token refresh and re-runs all 12 cases.
4. Once coverage aligns, compare **Z0 → Z1** on the same staging build.
5. Authorized committee approves tool rollouts and exceptions while preserving old decision audits.

**This data is synthetic.** No real accounts, websites, or apps were touched; this scenario trains **status classification and operational judgment**, not vulnerability exploitation.

## 29. Practice Exercise 1 — Classifying Exception Statuses

### Prompt

Six requests arrive in one review cycle:

| Ticket | Description |
| --- | --- |
| A | CodeQL flags SQL injection, yet the reviewer verifies values are bound and input never enters SQL syntax |
| B | Endpoint has genuine BOLA; service owner wants to keep it until after a migration |
| C | ZAP scanned only public APIs because USER-A's session expired; reviewer wants to log 0 alerts |
| D | Semgrep flagged an old issue in file X; code is fixed, post-fix tests pass, and rescan on exact revision clears |
| E | A finding was suppressed under an approved ticket that is now past expiry |
| F | CodeQL extraction omitted the `auth` module; an engineer wants to mark the whole module false positive |

### Questions

1. Classify A–F as FP, accepted-risk request, incomplete, verified fixed, or expired.
2. Which ticket(s) can be **closed as fixed**?
3. For B, which additional fields are needed before approval?
4. For C and F, can an exception replace missing evidence?
5. What workflow must Ticket E pass through?

### Reference Answers

**A:** Likely **FP** after recording rule/version, source–sink evidence, guard/binding proof, and reviewer sign-off; never assume just because JDBC is used.

**B:** **Accepted-risk/deferral request**, not yet approved. Requires impact/exposure, object policy, verified compensating controls, owner, approver, expiry, remediation ticket, and triggers.

**C:** **INCOMPLETE_DAST_AUTH/COVERAGE**. Never treat 0 alerts as no issues; fix test identities/fixtures and re-run.

**D:** **VERIFIED_FIXED** provided tests and scanner match the exact code/deployment and root cause. This one can close as fixed.

**E:** **EXPIRED/REVIEW_REQUIRED**; never auto-renew. Re-evaluate evidence, exposure, compensating control effectiveness, and secure fresh approval or remediate.

**F:** **INCOMPLETE_SAST_COVERAGE**. False positive is a verdict on a **specific observation**, never unanalyzed code. For C and F, an exception can document **governance of the gap**, never manufacture missing coverage.

## 30. Practice Exercise 2 — Calculating Metrics Without Inflating Numbers

### Prompt

Monthly numbers:

~~~text
Total required SAST runs: 40
Runs completed with required scope: 35
Runs incomplete (scanner/coverage): 5

Triaged candidate findings on a reviewed sample:
  True positives: 18
  False positives: 12
  Needs information: 5

DAST scenarios:
  Required: 30
  Valid baseline: 27
  Security-tested: 21

Approved exception register:
  Total active/overdue records in review scope: 16
  Approved and still valid: 13
  Expired: 2
  Missing risk owner: 1
~~~

### Questions

1. Compute the **completed required SAST run rate**.
2. Compute **precision on the TP/FP-concluded sample**; can it represent the whole scanner?
3. Compute DAST valid-baseline and security-tested rates.
4. How many exceptions require immediate action by status?
5. Can the five incomplete SAST runs be dropped from the denominator to report 100% success?

### Answers

**1.** 35/40 = **87.5%**. All five incomplete runs stay in the denominator.

**2.** 18/(18+12) = **60%** across **30 cases with TP/FP verdicts**. The five unknowns **cannot be forced into FP/TP**, and the figure does not automatically represent every rule/language/project.

**3.** DAST valid baseline = 27/30 = **90%**; security-tested = 21/30 = **70%**.

**4.** **3 records** need immediate action: two expired and one missing an owner. Additionally, the 13 valid records still trigger reviews on event changes.

**5.** No. Report 35 completed and 5 incomplete; never remove failed runs merely for "lacking data."

### Example Strong KPI Summary

> "This period, 87.5% of required SAST runs completed full scope; DAST security-tested coverage reached 70%; three exceptions require action. The 60% precision reflects 30 adjudicated observations."

That message beats "security scans pass 100%" and pinpoints next actions.

## 31. Practice Exercise 3 — Deciding on a CodeQL Upgrade

### Prompt

CodeQL query pack **Q1** is tested on the same commit against **Q0**:

~~~text
Q0:
  Required modules analyzed: 5/5
  Golden positive fixtures detected: 14/15
  Golden negative fixture false alarms: 3
  Runtime: 12 minutes

Q1:
  Required modules analyzed: 4/5
  Golden positive fixtures detected: 15/15 in analyzed modules
  Golden negative fixture false alarms: 5
  Runtime: 10 minutes
  Missing module: shared-auth
~~~

### Questions

1. Can Q1 be enforced immediately since it caught 15/15 positives?
2. Why doesn't the 10-minute runtime prove successful optimization?
3. Which technical causes should be checked for missing `shared-auth`?
4. Should the priority be fixing scanner/config or suppressing findings?
5. When can Q1 be approved?

### Answers

**1.** No. **Required coverage is 4/5**; golden detection lacks a common denominator, and `shared-auth` is security-critical.

**2.** Lower runtime likely came from **skipping a module**. Compare runtimes over identical scope.

**3.** Check build tasks, CodeQL extractor, database source archives, build mode, compiler/JDK, caches, generated code, working directories, and error/warning logs.

**4.** **Restore coverage**, never suppress to turn gates green; afterwards triage new FPs and check false negatives.

**5.** Once 5/5 modules have verified analysis, regression fixtures/quality are reviewed, key issue deltas are triaged, runtime/resource budgets pass, and authorized approvers sign rollout/rollback plans.

## 32. Practice Exercise 4 — ZAP Add-On Upgraded While Session Expired

### Prompt

A ZAP upgrade produces:

| Metric | Z0 | Z1 |
| --- | ---: | ---: |
| Required operations | 12 | 12 |
| Valid authenticated cases | 11 | 3 |
| Security-tested cases | 9 | 2 |
| Raw alerts | 4 | 0 |
| Scanner process result | Success | Success |

Z1 request history shows private endpoints returned 401 after a broken token refresh.

### Questions

1. Can you conclude Z1 has fewer false positives than Z0?
2. What must be fixed before comparing security finding diffs?
3. Should you enable Active Scan to push past 401s?
4. Which status applies to Z1, and are all Z0 alerts fixed?
5. Can **0 alerts** justify renewing a private API exception?

### Answers

**1.** No. The two scans are **not comparable** because authenticated coverage collapsed.

**2.** Fix test identities, session refresh, contexts, fixtures, and request authorization; verify valid baselines under exact principals and re-run within proper scope/rate budgets.

**3.** No. Active Scan never fixes broken auth and risks load/side effects.

**4.** **INCOMPLETE_DAST_AUTH/COVERAGE**. Keep Z0 findings in the observation/risk backlog until verified fixed or independently reviewed.

**5.** No. Renewals require valid risk/exposure/compensating controls and approvals, never an under-covered report.

## 33. Practice Exercise 5 — Decision Before a Critical Release

### Prompt

A team prepares to expose its report API via a public gateway. Three points arise:

- **E1:** accepted risk approved while the API was internal-only; 20 days left before expiry.
- **F1:** Semgrep rule upgrade catches a query injection on older source, verified TP by reviewer.
- **DAST:** ZAP job succeeded, yet only 6/10 required private cases ran due to session errors.

The product owner asks to "release first, clean up risk approvals and scanner fixes later."

### Questions

1. Does E1 still automatically apply once exposure shifts?
2. Should F1 be tagged newly detected or newly introduced? Does that exempt fixing it?
3. Can the DAST run certify private routes are clean?
4. What is the right release decision under this governance model?
5. Post-fix, what evidence is needed to revisit the decision?

### Answers

**1.** Not automatically. Changed exposure is an **event trigger** requiring risk owner and AppSec re-review before relying on E1.

**2.** F1 is **newly detected** if proven present in prior source and surfaced by the new rule. That label **does not lower risk**; triage/remediate by impact.

**3.** No. Only 6/10 cases ran; restore sessions and re-run with right identities/fixtures.

**4.** **BLOCK/REVIEW_REQUIRED per policy** due to changed risk context, an open TP, and a DAST coverage gap—never auto-PASS just because E1's date hasn't expired. If policy allows a risk-based release exception, authorized leaders must decide transparently while **explicitly documenting the coverage gap**, never faking PASS.

**5.** Fresh approval matching public exposure, remediation plan/compensating controls, source/deploy fix evidence for F1, Semgrep/CodeQL retests, full authenticated ZAP coverage, redacted reports, and traceable CI gates.

## 34. Practice Exercise 6 — Designing a Small, Measurable Improvement Sprint

### Prompt

A team has 6 engineering hours for improvements this sprint. Three proposals:

1. **A:** tweak dashboard colors without changing displayed data.
2. **B:** fix CodeQL build/source coverage checks because 20% of runs omit a module.
3. **C:** add negative fixtures for a Semgrep rule showing 40% FPs in reviewed samples.

### Questions

1. How should you prioritize when required coverage is missing?
2. How do you set acceptance criteria for B without relying on "green job"?
3. How do you set acceptance criteria for C without degrading detection?
4. If 6 hours aren't enough for both B and C, what must the team record?

### Reference Answers

**1.** Prioritize **B before C**, because missing required coverage undermines finding gates; C follows to cut triage load while preserving TPs. A comes last or outside the sprint.

**2.** Cut incomplete runs, enforce source archive/build evidence for the module, and verify via a test missing the module that the gate **fails safely** rather than returning PASS.

**3.** Positive fixtures **still trigger**, negative fixtures stop false-alarming; verify on a holdout sample and measure reviewer effort/FPs with clear denominators.

**4.** Log a **deferred improvement ticket with owner, priority, risk impact, and review date**. Never claim "optimized" before acceptance criteria pass.

## 35. Adoption Roadmap for a Team New to Operating SAST/DAST

Alongside ongoing reviews, teams need a **maturity-based adoption roadmap**. These 30/60/90-day markers are **planning examples**, not mandatory deadlines:

| Phase | Goal | Tasks | Completion Evidence |
| --- | --- | --- | --- |
| **Days 1–30: Controlled** | Know what tools scan and what exceptions exist | Inventory services/roles, build scope contracts, standardize statuses, owners, and source revisions; gather existing waivers | Reviewed inventory, live register, visible scanner statuses/coverage |
| **Days 31–60: Sustainable** | End fail-open gates and perpetual exceptions | CI checks completeness, expiry alerts, PR suppression reviews, positive/negative ruleset fixtures, staging DAST preflight | Missing artifacts/modules or expired waivers require action |
| **Days 61–90: Safely Upgradeable** | Dual-run, measure impact, roll back | Pin versions, golden tests, shadow/warn candidates, baseline manifests, rollback drills, KPI reviews | Signed transition records and owned findings/gaps |
| **Post-Day 90: Continuous Improvement** | Steady release/scheduled cadences | Periodic full scans, exposure-change reviews, tool advisories, FN fixtures, and risk backlogs | Audit trails, issue SLAs, coverage/risk trends, accepted improvements |

### Maturity Levels

**Level 0 — Tooling present:** pipelines run scan commands without clear scope, status, or governance.

**Level 1 — Measurable:** team knows required files/modules/operations, whether scans covered them, and triages findings.

**Level 2 — Governed:** exception register has owners/expiries, fail-safe gates, DAST auth/fixture controls, and traceable reports.

**Level 3 — Upgradeable:** version pins, positive/negative fixtures, same-source comparisons, shadow/warn/enforce, and rollbacks.

**Level 4 — Improvable:** denominator-backed metrics, FP reduction without losing TPs, event-triggered reviews, productive audits, and integrated training/onboarding.

This is an **instructional rubric**, not an official agency certification or standard. A team may be more mature in SAST than DAST; score each capability separately instead of forcing an arbitrary single grade.

### Roadmaps Must Never Become "Wait Until Day 90 to Fix Criticals"

Phased process-building never delays **handling genuine high-impact issues**. If a system faces an active critical flaw or a scanner leaks credentials, execute **incident/security response immediately** rather than waiting for the next review cycle.

## 36. Common Pitfalls When Sustaining Programs

| Pitfall | Why Dangerous | Correction |
| --- | --- | --- |
| Dismissed in tool = fixed | Real findings get hidden | Separate triage from fix verification |
| "No alerts" from broken scanner | False assurance | Gates must verify completion/coverage |
| Suppress whole folder over FPs | Hides real flaws inside | Narrow scope; tune rule with negative fixtures |
| Accepted risk without expiry | Forgotten flaws linger | Owners, TTLs, and event-triggered reviews |
| Owner leaves while waiver stays active | Nobody accountable | Reassign and re-verify authority |
| Exposure shifts without exception review | Old acceptance terms voided | Open REASSESSMENT pre-release |
| Auto-renewing via automation | Zero risk oversight | Automation alerts only; humans approve |
| Renewing FPs as accepted risks | Corrupts verdicts | FPs use technical evidence; risk acceptance is for TPs |
| One CWE = one issue | Over-merges separate causes | Correlate source–sink/context with human review |
| Raw alerts used to measure success | Easy to "win" by disabling rules | Coverage + precision + validated risk |
| Unpinned rulepacks during CLI bumps | Unreproducible deltas | Pin engines/rules/images/configs and manifests |
| Unreviewed Semgrep ignores | Missing source coverage | Log selected/skipped paths and inventories |
| CodeQL `none` when Kotlin required | Kotlin skipped silently | Use right build mode, verify DB sources |
| Green CodeQL build = complete source | Manual builds can skip modules | Check extraction/source archives |
| Authenticated ZAP hits only login page | Private APIs unscanned | Check principals/statuses + valid baselines |
| Running active ZAP on prod to debug | Load and side-effect risk | Authorized staging + budgets + mocks |
| Comparing S0 and S1 on different source/deploy | Deltas unattributable | Same-code dual-runs; mark `NOT_COMPARABLE` |
| New rule catches old bug = dev just broke it | Misassigns blame/history | Newly detected vs. newly introduced |
| New rule stops catching old bug = fixed | Masks detection regression | Golden fixtures and source reviews |
| Dropping failed scans to lift pass rate | Hides broken scanners | Retain all required runs in denominators |
| One canary parser pass = 100% coverage | Canaries miss varied paths | Inventories + analyzed files + rule coverage |
| Ignoring runtime/CI cost during upgrades | Slow scans get bypassed | Profile across identical coverage |
| Rolling back tool and erasing new findings | Loses known risks | Preserve TPs and triage backlogs |
| Publishing raw report artifacts publicly | Leaks source, URLs, tokens | RBAC, redaction, and retention |
| PRs allowed to edit own gates/waivers | Easy policy bypass | Separate authority and protect configs |
| Auto-updating `latest` scanners in prod | Uncontrolled semantics/versions | Candidate → compare → approve → enforce |
| QA evaluates tool integration only once | Silent drift accumulates | Event triggers + periodic regressions |

**The most vital control is not a severity number**, but knowing **whether the right targets were tested, whether evidence is complete, and who accepted any remaining risk**.

## 37. Periodic Checklists for Service Owners, AppSec, and CI/Platform

**Governing Exceptions and Findings**

- [ ] Separate FP, TP, accepted risk, suppression, deferral, coverage gap, and scanner failure.
- [ ] Maintain **canonical finding/root-cause IDs**, never grouping solely by CWE or raw alert.
- [ ] Every exception names **requestor, reviewer, authorized approver, owner, scope, justification, and evidence**.
- [ ] Every exception carries **`expires_on`** and **event-driven re-review triggers**.
- [ ] **Expired, ownerless, or invalidly approved** records handled per gate policy.
- [ ] Internal-service risk acceptances re-reviewed if the service turns public.
- [ ] Verify **compensating controls** remain effective rather than existing only on paper.
- [ ] Zero policy-violating **repo-wide or rule-wide suppressions** used solely to cut alerts.
- [ ] Never assign FP labels to **unscanned** modules or endpoints.
- [ ] When queries/fingerprints shift, affected suppressions undergo dedicated review.
- [ ] Scheduled jobs never auto-renew exceptions.
- [ ] Fixed findings backed by **code diffs, regression tests, and retests** on exact source/deployments.

**Updating Semgrep**

- [ ] Semgrep CLI/engine versions, image digests, and rulepack revisions recorded.
- [ ] Scan roots, working directories, includes/excludes, and **`.semgrepignore`/`.gitignore`** reviewed.
- [ ] Evidence captures **selected/parsed/skipped** files rather than inferring from raw findings.
- [ ] Rules support languages/frameworks within required scope.
- [ ] Custom rules backed by **positive/negative/holdout tests** checking FPs and FNs.
- [ ] Diff-aware/PR checks never advertised as full codebase scans.
- [ ] Findings emerging during rule upgrades separated into **newly detected** vs. code-new.

**Updating CodeQL**

- [ ] CLI/extractor/query suite/pack/library versions pinned or digest-recorded.
- [ ] Build modes fit Java/Kotlin, dependencies, and generated sources.
- [ ] CodeQL database **genuinely includes mandatory modules**, not merely build exit 0.
- [ ] Extraction logs/DB source evidence verified for sensitive code paths.
- [ ] Query fixtures confirm legacy detections did not vanish silently.
- [ ] SARIF/results match exact commit/branch/analysis configurations.
- [ ] Duplicate or stale alerts never counted as newly introduced root causes.

**Updating ZAP/DAST**

- [ ] ZAP core/add-on/rule versions, scan policies/contexts, and report schemas recorded.
- [ ] Targets restricted to **approved staging** with egress/scope guards.
- [ ] Test identities, roles/tenants, sessions/CSRF, and fixtures/states verified.
- [ ] Required API operations and **valid-baseline / security-tested cases** carry denominators.
- [ ] Never treat spider/URL lists as completed authorization testing.
- [ ] Passive vs. active scans separated; active profiles enforce RPS/concurrency/time budgets.
- [ ] Stop criteria include **out-of-scope requests, abnormal 429/5xx, login loops, and side effects**.
- [ ] HTTP artifacts/redacted evidence enforce retention and access controls.
- [ ] Compare before/after on identical deployments/roles/states, or mark `NOT_COMPARABLE`.

**CI/CD and Governance**

- [ ] Scanner/report/source revisions match the exact run ID before evaluating risk policy.
- [ ] Missing build/scan/parsing/auth/coverage returns **INCOMPLETE**, never fail-open.
- [ ] Real findings caught during shadow mode still follow risk SLAs.
- [ ] Clear owners/approvers exist for scanner edits, exception renewals, and gate changes.
- [ ] Candidate scanners undergo dual-runs/representative golden tests where suitable.
- [ ] **Rollback plan** exists and preserves findings caught by newer versions.
- [ ] Protected CI policies and exception registers cannot be bypassed by untrusted PRs.
- [ ] CI runners lack unnecessary production secrets or privileged egress.
- [ ] Metrics publish denominators and separate incomplete, unknown, accepted risk, and fixed.
- [ ] Every review produces an action backlog with acceptance criteria and deadlines.
- [ ] Reports preserve **immutable R0/R1** markers, approval states, and change/decision logs.

### Criteria to Close a Review Cycle

A review cycle succeeds when the facilitator can answer with **evidence**:

1. Which exceptions **expired, lost owners, or experienced shifted risk contexts**?
2. Which scanners/rulesets/DAST profiles **changed**, who approved them, and were they compared on identical inputs?
3. Which sources/roles/operations remain **insufficiently tested**?
4. Which new findings are **code-new** versus **newly detected/newly covered**?
5. Which genuine risks must be **fixed, mitigated, time-bound accepted, or block release**?
6. Which changes can **boost coverage, cut FP costs, or lower scan failures** next cycle?

If any question goes unanswered, never mark that area PASS—open an appropriate **NEEDS_INFORMATION, INCOMPLETE, or action ticket**.

## 38. Key Takeaways and Official References

**Sustaining DevSecOps does not mean keeping dashboards green.** A durable SAST/DAST program requires **re-evaluating time-bound, owned exceptions**, upgrading Semgrep/CodeQL/ZAP via **version pinning and controlled dual-runs**, logging **source/deployment/coverage evidence**, and checking **scan completeness before finding policies**. Approved exceptions **do not make vulnerabilities disappear**; fewer alerts **do not mean safer code** if rules, languages, roles, or runtime states were dropped. Every improvement cycle needs **metrics with denominators, concrete actions, owners, acceptance criteria**, and rollback paths when regressions surface.

Keep the distinction between **SAST** and **DAST** sharp: SAST reasons over static code and modeled data flows; DAST observes applications **running** under specific authentication and state contexts. **Semgrep**, **CodeQL**, and **OWASP ZAP** supply complementary viewpoints; no tool removes the responsibility to read evidence, verify root causes, patch code, and retest on the exact deployment.

### Official Documentation for Version-Specific Verification

- [Semgrep — Documentation](https://semgrep.dev/docs/): configuration, CI, and result analysis.
- [Semgrep — Ignore files, folders, and code](https://semgrep.dev/docs/ignoring-files-folders-code): file selection/exclusion and suppression rules.
- [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference): `scan`/`ci` flags and outputs.
- [CodeQL — Documentation](https://codeql.github.com/docs/): query language, packs, tests, and dataflow.
- [GitHub — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts): alerts and reviews in code scanning.
- [GitHub — CodeQL build options](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages): `none`, `autobuild`, `manual`, and compiled languages.
- [GitHub — CodeQL CLI manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual): managing databases and analysis.
- [ZAP — Documentation](https://www.zaproxy.org/docs/): Proxy, Context, scanning, alerts, and automation.
- [ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/): orchestrating profiles and jobs.
- [ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/): scope of packaged baseline/passive scans.
- [OWASP SAMM](https://owaspsamm.org/): reference framework for building and measuring application security programs.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): application security requirements and verification framework.

**All snippets, tickets, user data, dates, tool outputs, and metrics in this lesson are synthetic examples.** Neither Semgrep, CodeQL, ZAP, nor live targets were executed while authoring this document. In production systems, verify tool/version/edition details, scan permissions, risk approval flows, and retention against organizational policy; never introduce secrets, customer data, or impactful payloads into unauthorized environments.
