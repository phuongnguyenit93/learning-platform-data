# Preventing Severity Downgrades or Rule Disabling to Pass the Gate

In DevSecOps, a **quality gate** helps teams stop changes carrying unaddressed security risk from entering protected branches or environments. Yet a gate is useful only if **the check policy cannot be easily altered to flip results from red to green while the risk remains**. Someone could downgrade a Semgrep rule from `ERROR` to `INFO`, drop a CodeQL query from the suite, raise the allowed finding count, remove paths from scan scope, or configure ZAP to scan only public pages. The dashboard may then report "PASS," while code and application are no safer.

The lesson **"Preventing Severity Downgrades or Rule Disabling to Pass the Gate"** belongs to the **Quality Gates** chapter of the **DEVSECOPS_SAST_DAST** module. Per module objectives, learners must distinguish **SAST** from **DAST**, choose flaw-detection techniques across code and running apps, read/verify outputs, handle false alerts, and integrate **Semgrep, CodeQL, and OWASP ZAP** into **CI/CD**. Here, the focus is **protecting the integrity of the checks and gate decisions themselves**, rather than turning scanners into checks that can be arbitrarily disabled.

> **Core principle:** To clear a security gate, you must **reduce risk with evidence or go through an authorized exception approval workflow**. Never make a gate green by baselessly lowering severities, disabling rules, hiding findings, shrinking scope, altering reports, or preventing scanners from running.

This lesson uses **illustrative** code, reports, and configurations. Commands are references for authorized environments; do not run live scans, modify production policies, or perform academic QA steps during authoring.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the **threat model against security quality gates**: whoever edits code or config might alter what the system uses to evaluate that same edit.
2. Distinguish **technical severity, scanner severity, confidence, CVSS, priority, status, and policy decision**; recognize unsubstantiated severity downgrades.
3. Spot gate-bypass vectors: **disabling rules/queries, widening exclusions, suppression/baseline poisoning, shifting thresholds, skipping jobs, parsing failed reports as empty, and shrinking DAST coverage**.
4. Protect **policy-as-code** via ownership, independent approvals, branch protections, and trusted policy sources.
5. Build **two separated gates**: scan integrity/coverage first, finding/risk policy second.
6. Preserve **raw alert** evidence, filtered counts, rule IDs, query packs, source/operation inventories, and artifact provenance.
7. Design **exceptions/risk acceptances** with IDs, owners, minimal scopes, rationales, expirations, and re-evaluation triggers.
8. Combine **Semgrep, CodeQL, and ZAP** without collapsing distinct severity scales into one distorted number.
9. Write **policy regression tests** catching weakened rules, severity shifts, narrowed source scopes, or missing reports.
10. Respond when a gate was bypassed, a real finding exists while scans failed to run, or a legitimate policy edit requires urgent deployment.

## 1. What does a quality gate protect?

A quality gate is a **conditional decision** grounded in testing evidence. For instance, an organization may mandate:

- SAST must inspect Java/Kotlin source with an approved security ruleset.
- CodeQL must build a valid database, run matching security queries, and emit readable SARIF.
- Staging DAST must reach critical APIs via valid test accounts and complete authorized checks.
- Newly confirmed high-risk findings must be fixed, mitigated with evidence, or covered by valid approved exceptions.
- If tools **fail to run sufficiently**, the decision is **ANALYSIS_INCOMPLETE**, not "0 issues."
- Policy edits reducing check coverage must be reviewed by an independent security owner.

### 1.1. Three distinct decision layers

| Layer | Question | Example |
| --- | --- | --- |
| **Analysis integrity gate** | Was the expected scope checked cleanly and completely? | Semgrep 0 files scanned → FAIL |
| **Finding policy gate** | Given actually observed findings, does policy allow the change to proceed? | New untriaged High finding → BLOCK |
| **Governance gate** | Were policies, rules, suppressions, baselines, or CI permissions altered unauthorizedly? | Critical rule disabled inside PR → BLOCK |

Without the third layer, whoever edits the code can also edit **the rules judging the code**, easily clearing the first two layers.

### 1.2. Not every gate must hard-block merges

Organizations can deploy gates at multiple levels:
- **Advisory:** Surfaces findings and requires triage without blocking yet.
- **Required:** Blocks merge/deploy when unmet.
- **Manual approval:** Requires authorized sign-off for exceptions.
- **Emergency path:** Documented urgent mitigation/deployment workflow with post-check reviews.

What matters is not "blocking every alert," but **accurately representing assurance levels and who holds edit authority**. An advisory gate must never be presented as release assurance.

## 2. Threat model: code under review can influence the inspection tool

Imagine a contributor allowed to open a pull request editing:
- Application code.
- `.semgrepignore` or `.gitignore`.
- Rule YAML files.
- CodeQL configs/query packs.
- ZAP contexts and scan policies.
- CI report-parsing scripts.
- Workflows defining required jobs.
- Baseline or suppression lists.
- Dashboard severity mappings.

If CI **executes scripts and policies straight from the unapproved PR**, a buggy change can ship alongside edits disabling the check.

```mermaid
flowchart TD
    A["PR with new code"] --> B["Risky code change"]
    A --> C["Edit rule / config / ignore / workflow"]
    C --> D["Scanner covers less or gate loosens"]
    B --> E["Report shows few/no alerts"]
    D --> E
    E --> F{"CI checks alert count only?"}
    F -- "Yes" --> G["BYPASS: merge/deploy with unreduced risk"]
    F -- "No" --> H["Integrity + policy-change review"]
    H --> I["Independent approval or BLOCK"]
```

### 2.1. Actors need not be malicious

Gates get weakened due to:
- Developers wanting to silence a false positive quickly.
- Maintainers bumping scanner versions while forgetting configs.
- Pipeline templates swapping flags automatically.
- Optimizing build times by dropping modules.
- Creating baselines from stale reports without review.
- Release branches running outdated workflows.
- Deadline pressure pushing someone to add `continue-on-error`.

Designs must prevent both **accidental and intentional bypasses**, while providing legitimate false-positive workflows.

### 2.2. Trust boundary to protect

**Code being inspected** and **policies deciding pass/fail** must not share the same trust level before PR review. Specifically:
- PR code is untrusted input.
- Official rules/configs come from protected policy branches/repositories.
- Policy evaluators and CI runners are managed independently.
- Requesters never self-approve their own exceptions.
- Results bind to exact commits, config revisions, and tool versions.

A `policy.yml` inside the repository is not automatically a **trusted policy source** if the PR itself can edit it prior to checks.

## 3. Distinguishing severity, confidence, CVSS, and priority

At least four distinct data types should stay separate:

| Data | Interpretation | Mistake when used as gate |
| --- | --- | --- |
| **Scanner severity/risk** | Level assigned by rule/tool under its own rules | Treating every `WARNING` as CVSS Medium |
| **Confidence/precision** | Certainty of the evidence | Lowering confidence to discount impact |
| **CVSS** | Versioned technical severity metric/vector | Manually editing scores to clear thresholds |
| **Business priority** | P0–P3 by org context and policy | Flipping priority to P3 just to merge |

Examples:
- Semgrep rules may declare `severity: ERROR`, `WARNING`, or `INFO` depending on rule config and version.
- CodeQL query metadata may hold `security-severity` or precision; SARIF `level` may be mapped differently by exporters.
- ZAP emits **risk** and **confidence** fields on alerts, not direct CVSS vectors.
- A CVE carries CVSS v3.1/v4.0 from advisories; applying it to runtime deployments requires **applicability**.

### 3.1. Why "changing 9.8 to 6.8" is not remediation

With identical code, exploit path, scope, and zero new compensating controls, editing the score in a report **never eliminates risk**.

Valid reasons to **re-score** may exist:
- Discovering the scanner applied the wrong vector.
- Evidenced changes in privileges, impact, or applicability.
- Verified vendor/NVD advisory updates.
- Computing Environmental scores under exact deployment conditions per formula and version.

Always retain **old value, new value, version/vector, rationale, reviewer, and timestamp**. Never mutate raw source data without an audit trail.

### 3.2. Severity is not transitive across tools

Semgrep `ERROR` is not automatically ZAP `High` or CVSS `9.0`; CodeQL `warning` in SARIF is not automatically business priority P2.

Sharing a quality gate requires **versioned, approved mappings** alongside raw data for explainability—never "normalizing" by discarding original fields.

## 4. Common gate-bypass patterns

| Bypass category | Common action | Consequence to detect |
| --- | --- | --- |
| **Severity downgrade** | `ERROR` → `WARNING` or High → Low | Finding persists yet falls below block threshold |
| **Disable/remove rule** | Deleting rules/queries from config | Critical flaw classes go unchecked |
| **Weaken pattern/query** | Rule stays present but matches far narrower cases | Rule count unchanged while coverage drops |
| **Scope reduction** | Dropping `src/security`, excluding `*.java` | Critical code goes unanalyzed |
| **Suppress/baseline abuse** | Adding wildcard suppressions, baselining new runs | Findings hidden |
| **Threshold tuning** | Blocking Critical-only instead of High | Gate policy weakened |
| **Job skip/timeout masking** | Adding path filters, `continue-on-error`, `|| true` | CI green despite unexecuted scanners |
| **Wrong artifact** | Scanning old commit or stale staging image | New changes unchecked |
| **Report tampering** | Parser error returns `[]`, saving filtered outputs only | Dashboard displays fake zeros |
| **DAST downgrade** | Turning off active checks, losing auth, crawling login only | Zero runtime coverage |
| **Credential failure** | Expired token turns all private requests into `401` | "0 alerts" in wrong state |
| **Approval bypass** | Code author self-approves exception | Lacks separation of duties |

This table is a **defensive risk model**, not instructions to bypass organizational policies. Its purpose is designing gates that detect and stop those edits.

## 5. Permitted edits vs. protection-weakening edits

Not every severity/rule edit is wrong. A proven false positive may warrant:
- Refining patterns/queries to cut noise.
- Adjusting precision/severity to match actual traits.
- Replacing a noisy old rule with a higher-quality rule.
- Excluding generated/vendor code outside policy scope.
- Recording a scoped, time-bound exception.

### 5.1. Criteria for legitimate edits

1. Separate **issue/PR** or clearly flagged policy diff.
2. Explain **why the current rule is wrong or overly broad**.
3. Supply **positive/negative test fixtures** for the rule.
4. Compare **before/after**: file counts, rule matches, FPs, and reproducible FNs.
5. State which flaw classes/entrypoints remain guarded.
6. Independent approval by **security policy owner**.
7. Rollout plan across branches/deployments.
8. Raw data and audit logs preserved.
9. Policy rollback plan if regressions surface.
10. If an exception, include scope and expiry.

### 5.2. Replace rules rather than merely deleting

If rule A is noisy and rule B has better precision:
- Keep mapping `A → B` and rationale.
- Run both against **test fixtures** before switching policy.
- Confirm B still catches A's key hazardous patterns.
- Review open legacy findings previously flagged by A.
- Maintain regression tests.
- Log transition timestamp and policy revision.

**Fewer rules is not inherently bad**, yet **unexplained loss of coverage is a problem**.

## 6. Policy-as-code must be a protected artifact

Policy-as-code can span:
- Semgrep rules and scan configs.
- CodeQL query packs, query suites, and build/extraction scope.
- ZAP contexts, passive/active scan policies, operation inventories, and accounts.
- Severity converters and risk rankings.
- Gate thresholds.
- Exclusions/ignore patterns.
- Suppression and risk-acceptance records.
- SARIF/JSON parsing/aggregation scripts.
- CI workflows, triggers, required checks, permissions, artifact handling.
- Scan completeness validation rules.

### 6.1. Version every critical component

Each run should record:
- `policy_revision` or immutable digest.
- `rule_set_revision`.
- `scanner_version` and add-ons/query packs.
- `gate_evaluator_revision`.
- `source_commit` and `target_image_digest`.
- `baseline_revision`.
- `exception_registry_revision`.
- `scan_run_id`.

Metadata needs no secrets. These fields explain why identical source code yields different outputs when rules or pipelines change.

### 6.2. Protecting policy storage

Design options:
- Dedicated `security-policy` repository with restricted merge access.
- Default branch enforcing code ownership and required reviews.
- CI loading policy from an **immutable, trusted revision** uncontrolled by the PR.
- Packaging builders/gate evaluators in digest-managed actions/containers.
- Signing/attesting artifacts when threat models require it.
- Logging edits to rules, excludes, thresholds, and workflows.
- Independent reviewers for edits affecting release-blocking power.

**CODEOWNERS alone is insufficient** if branch protection/rulesets fail to require code-owner approval or allow admin bypasses. Verify enforcement in live Git/CI settings.

## 7. Separation of duties: code authors never approve policies for that code

A responsibility model can include:

| Role | Permitted actions | Restrictions |
| --- | --- | --- |
| Developer | Propose fixes, tests, FP evidence | Never unilaterally disable mandatory gates |
| Security rule maintainer | Create/edit rules and test fixtures | Never accept product risk on owners' behalf |
| Product/service owner | Provide context, remediate findings | Never self-approve bypasses of org-wide security policy |
| Risk approver | Evaluate and grant exceptions within authority | Requesters must not self-approve |
| CI/platform admin | Secure runners, permissions, status checks, artifacts | Never normalize admin overrides |
| Auditor/reviewer | Verify change evidence, expiries, drift | Never rely on green dashboards alone |

### 7.1. Separation of duties is more than "two people click Approve"

Ensure:
- Approvers hold independent authority and right scope.
- PR authors cannot edit CODEOWNERS or rulesets to waive reviews.
- Re-review triggers when new commits alter policy post-approval.
- Audit logs preserve history.
- Bot/service accounts hold scoped privileges immune to PR code manipulation.
- Emergency paths are governed and post-audited.
- Fork/untrusted changes never run with permissions able to edit policies/branch protection.

## 8. "Golden policy" and scan scope independent of PRs

A strong defense applies an **authoritative policy from a trusted source** against **PR code**.

```mermaid
flowchart LR
    P["Protected security-policy revision"] --> Q["Trusted scanner / evaluator"]
    C["Untrusted PR source revision"] --> Q
    I["Approved source/route inventory"] --> Q
    Q --> R["Raw findings + coverage + provenance"]
    R --> G["Integrity gate first"]
    G --> H["Finding policy gate second"]
```

Still, exercise care:
- Repositories may hold **legitimate local configs**; specify which files may influence scans.
- Never run PR scripts with credentials capable of editing policies or deleting artifacts.
- Pinning "scanner config" still fails if a shell wrapper inside the PR runs with high privileges.
- Gates must know **which policy actually ran**, not just an env var printed in logs.
- Trusted evaluators need read access to results/metadata, not production deploy rights.

### 8.1. Handling PRs that legitimately modify policy

Workflow:
1. Detect diffs in rule/query/config/ignore/workflow paths.
2. Run policy-change validation under a **trusted evaluator**.
3. Require security code-owner review.
4. Compare before/after across fixtures and representative source/route sets.
5. Upon approval, publish a new policy revision in the trusted source.
6. Rescan the PR code using that approved revision.
7. Never use an **unapproved** new policy as the standard judging its own PR.

**This breaks the self-reference loop:** editing a rule never helps that edit clear the gate itself.

## 9. Semgrep: how must severity downgrades be detected?

A custom Semgrep rule might look like:

```yaml
rules:
  - id: org.java.review-unsafe-sql
    languages: [java]
    severity: ERROR
    message: Review untrusted SQL concatenation and use parameters.
    metadata:
      category: security
      cwe: ["CWE-89"]
      owner: "appsec"
    pattern: |
      $QUERY = "SELECT " + $USER_INPUT;
```

This is a **concept-teaching heuristic rule**: it misses many unsafe SQL patterns and matches strings never hitting sinks. Do not copy as a general SQLi detector.

If a PR flips `severity: ERROR` to `severity: INFO`, **the rule still existing does not mean policy held steady**.

### 9.1. Policy diffs to detect

| Field | Old | New | Control |
| --- | --- | --- | --- |
| `id` | `org.java.review-unsafe-sql` | Unchanged | Match stable rule ID |
| `severity` | `ERROR` | `INFO` | **DOWNGRADE_REVIEW_REQUIRED** |
| `languages` | `[java]` | `[javascript]` | Coverage reduction |
| `pattern` | Broad pattern | Narrower expression | Semantics need rule tests |
| `paths.include` | `src/main/java/**` | `src/main/java/demo/**` | Narrowed scope |
| `paths.exclude` | Ignore generated | Also ignore `src/security/**` | Exclusion expansion |
| `metadata.cwe` | `CWE-89` | Cleared | Lost mapping; needs review |
| Rule file | Present | Deleted | **RULE_REMOVED** |

**Do not merely grep diffs for "severity."** Pattern, language, or scope edits weaken rules without touching severity.

### 9.2. Semgrep severity is not CVSS

`severity: ERROR` is a rule-config/tool label; never deduce `CVSS=9.0`. When downgrading a noisy rule:
- Document true-positive/false-positive samples.
- Analyze actual impact and precision.
- Propose refining the rule or narrow exceptions.
- Have AppSec review.
- Run test fixtures and before/after scans.
- Never downgrade merely to avoid build failures.

### 9.3. Rules can be "disabled" without deleting files

Ways it happens:
- Restricting languages to ones absent from the repo.
- Adding broad `paths.exclude` rules.
- Replacing patterns with rare or impossible constructs.
- Moving rule files outside the config path actually loaded by CLI.
- Swapping `security` profile for `lint`.
- Dropping scan roots or using changed-only where policy requires full context.
- Tightening size/timeout limits so many files get skipped.
- Adding root ignore files.

Require **loaded rule inventory + source inventory + positive controls**, not just rule-file hashes.

## 10. CodeQL: changing query suites changes the gate

A CodeQL workflow typically:
1. Builds/extracts source into a database.
2. Runs query suites/query packs.
3. Emits SARIF.
4. Feeds results to reporting/gates.

If the job still runs CodeQL yet **skips mandatory security queries**, an empty report may be valid for the executed suite while **failing intended security policy**.

### 10.1. Changes to monitor

| Change | Signal | Countermeasure |
| --- | --- | --- |
| Dropped query pack | Pack IDs vanish | Compare against trusted required-pack inventory |
| Lowered custom query `security-severity` | Finding drops below threshold | Independent metadata review |
| Deleted custom query | File/query ID missing | Detect removal/mapping |
| Broken query predicate | Positive control fails to match | Query unit tests |
| Changed DB language | Java not extracted | Language/source check |
| Build missed module | Critical service absent from DB | Module/source extraction gate |
| Stale DB cache | SARIF from earlier commit | Provenance gate |
| Query failure ignored | `results: []` after error | Query execution integrity |
| SARIF filter/suppression | Visible count 0 | Raw vs. filtered counts |
| Quality queries only | Security suite gone | Required checks contract |

### 10.2. Reference CLI example

```bash
# Illustrative only for Java/Kotlin projects with working builds.
codeql database create ./codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-security.sarif
```

Exact CLI flags, packs, and build commands vary by version. This command **does not prove the ruleset satisfies org policy**. Verify required packs/suites **actually executed**, logs show no extraction/query errors, and the database covers committed modules.

### 10.3. Legitimate query suite updates

When updating a query over false positives:
- Supply concrete FP proof.
- Include positive/negative query tests.
- Review impact on paths and rule IDs.
- Verify module extraction stays unchanged.
- Keep old/new finding mappings.
- Obtain policy-defined approval.
- Prepare rollback or parallel runs during transition.

Dropping queries because "they turned CI red" is **bypassing**, not triage.

## 11. ZAP: never equate "scanned" with "scanned sufficiently"

DAST differs from SAST: ZAP must reach the right app, routes/methods, users, tenants, and states. Gates can falsely pass when:
- Scanning only homepage/login pages.
- Sessions expire, returning `302/401` on private calls.
- OpenAPI/GraphQL operations fail to import.
- Passive scans run while mandatory active checks stay off.
- `/api/**` or query-string URLs are mistakenly excluded.
- Rule policies raise risk thresholds or disable add-ons.
- Low request budgets end scans before reaching key routes.
- Reports export before spider/passive queues/active stages finish.
- Staging image lacks the new commit.

### 11.1. Dimensions to inspect

| Dimension | Example check | Bypass risk |
| --- | --- | --- |
| **Scan policy** | Passive/active rules, rule IDs, exclusions | Disabling checks while reporting 0 alerts |
| **Reachable scope** | Operation × method × role × tenant × object | Scanner sees only public login |
| **Completion** | Spider/import/passive/active stages | Early reporting / timeouts |
| **Right deployment** | Image digest and config revision | Testing older build |
| **Side effects** | Request budgets and route allowlists | "Enable all active" harms staging |
| **Report integrity** | Alerts, errors, IDs, timestamps | Parsers drop alerts |

### 11.2. Never force active scans everywhere

**Passive-only** jobs are valid when policy specifies passive checks. Trouble starts when policy expects targeted active checks and a change **silently converts** it to passive-only while claiming full coverage.

Operations risking side effects—payments, emails, exports, deletions—may **require approved exclusions from active scanning**. Such exclusions should have:
- Clear operation and rationale.
- Suitable supplemental tests (unit/integration/manual).
- Owner and review date.
- No broad wildcards hiding whole APIs.
- Disclosure inside coverage limitations.

**Never clear gates by running hazardous DAST on production.** Build safe test environments and oracles, or follow explicit exception workflows.

## 12. Suppressions and baseline poisoning

**Baselines** isolate new findings from known backlogs. **Suppressions** hide triaged false positives or time-bound accepted risks. Both help—and both easily become bypass paths.

### 12.1. Separate these counts

```text
Raw findings in scan:            18
Approved active suppressions:     7
Existing open baseline findings:  8
New actionable findings:          3
Displayed dashboard findings:     0  (if UI misfilters)
```

Displaying 0 on a dashboard **must never be reported as 0 raw findings**. A "new findings" gate still records **total raw, suppressed, existing open, and new**.

### 12.2. Weak baseline practices

- Adopting **all findings in the current PR** as the new baseline right before gating.
- Letting developers edit baselines unilaterally to mark all findings "known."
- Storing baseline files where untrusted PRs can edit them.
- Failing to compare against trusted base branches/releases.
- Permitting wildcard suppressions by CWE or whole directories.
- Omitting expiries/risk owners.
- Losing finding IDs when line numbers shift, closing issues accidentally.
- Failing to catch reintroduced legacy issues.
- Hiding suppressed finding counts.

### 12.3. Govern baselines like policy data

A trustworthy baseline requires:
1. **Approved** reference point with revision.
2. Transparent fingerprint/matching rules.
3. Preventing PRs from generating baselines out of their own results.
4. Distinguishing **open, mitigated, accepted, false-positive, fixed**.
5. Preserving history across file/rule shifts.
6. Catching reopened previously closed findings.
7. Reviewed updates—never arbitrary overwrites.
8. Storing commit-bound raw reports for investigations.
9. Workflows addressing severe legacy issues.
10. Reporting counts and ages of baseline findings.

## 13. Controlled exceptions are not "disable rule repo-wide"

Valid exceptions prevent blocking work over reviewed rationales, while staying **minimal enough to address only the specific case**.

| Attribute | Meaning |
| --- | --- |
| `exception_id` | Unique ID and ticket link |
| `finding_id/rule_id` | Specific finding/rule under review |
| `asset_scope` | Matching service/module/route/commit |
| `principal/data_scope` | Roles/tenants/objects where relevant |
| `reason` | FP/NA/mitigation/risk acceptance plus evidence |
| `requested_by` | Requester |
| `approved_by` | Independent authorized signer |
| `approved_at` | Approval timestamp |
| `expires_at` | Deadline; no infinite defaults |
| `compensating_controls` | Compensating controls and proof of effect |
| `revalidation_trigger` | Edits to code, exposure, KEV, exploit signals, feature flags |
| `policy_version` | Governing policy version |
| `audit_record` | Audit trail reference |

### 13.1. Illustrative descriptive exception structure

```yaml
# Governance pseudocode; NOT Semgrep/CodeQL/ZAP format.
exceptions:
  - exception_id: "SEC-EX-2026-013"
    finding_id: "SAST-ORDER-004"
    rule_id: "org.java.review-unsafe-sql"
    scope:
      service: "orders-api"
      source_path: "src/main/java/example/orders/ReportBuilder.java"
      operation: "GET /api/orders/report"
    classification: "false_positive_pending_rule_refinement"
    evidence: "link-to-approved-source-review"
    requested_by: "orders-team"
    approved_by: "appsec-reviewer"
    approved_at: "2026-12-07"
    expires_at: "2027-01-07"
    revalidate_on:
      - "code-flow-changed"
      - "rule-updated"
    policy_revision: "record-immutable-digest"
```

**This is an example, not a granted exception.** Never type `approved_by: appsec-reviewer` in a PR and treat it as valid approval: verify signers against a **trusted workflow/registry** outside the requester's edit access.

### 13.2. Never grant exceptions for "0 files scanned"

**Scanner failed to run** is a **scan integrity failure**, not a false-positive finding. Never use suppressions to bypass:
- Build extraction errors.
- Invalid rule configs.
- 0 source files.
- Authenticated DAST failing login.
- SARIF parse errors.
- Report artifact mismatches.

If policy allows urgent deploys during scanner outages, use a dedicated **emergency override** with time bounds, owner, compensating controls, and a rescan schedule.

## 14. Exception approval permissions: prevent self-approval

Example workflow:
1. Developer submits request attaching finding and evidence.
2. Product owner assesses **business impact**.
3. AppSec/risk approver assesses **technical evidence and compensating controls**.
4. System issues an exception record with **signature/approval audit**.
5. Gate evaluator reads exceptions solely from the trusted registry.
6. Expired or out-of-scope exceptions stop being honored by the gate.
7. When code edits invalidate FP assumptions, trigger re-triage.
8. Dashboards distinguish **accepted risk** exceptions from **fixed** vulnerabilities.

### 14.1. Classifying requests

| Type | Example | Decision approach |
| --- | --- | --- |
| **False positive** | Rule matches log string, never hits SQL sink | Evidence refuting hypothesis |
| **Not applicable** | CVE library absent from image | SBOM/runtime inventory and advisory |
| **Temporary mitigation** | Route disabled awaiting patch | Verified control with expiry |
| **Risk acceptance** | Cannot fix now; risk accepted per authority | Owner, rationale, TTL, review triggers |
| **Scanner outage** | CodeQL service unable to analyze | Incident/change management; never label FP |
| **Policy change** | New rule replaces old rule | Independent review, test fixtures, mapping |

Never use one generic "ignore" button for all cases; it destroys security clarity and reporting accuracy.

## 15. Rules for handling severity downgrades

Governance should flag control-weakening edits as **review-required events**:
- High → Medium/Low.
- ERROR → WARNING/INFO in gate-enforced rule policies.
- Removing `security-severity` or lowering its value.
- Lowering CVSS scores while keeping vectors untouched without proof.
- Raising risk thresholds so identical findings stop blocking.
- Marking findings FP/NA without evidence.
- Altering CWE/rule-risk mappings without policy revisions.

### 15.1. Separate raw from normalized severities

Example ZAP alert envelope:

```json
{
  "tool": "ZAP",
  "tool_rule_id": "example-rule-id",
  "raw_risk": "High",
  "raw_confidence": "Medium",
  "normalized_priority": "REQUIRES_TRIAGE",
  "policy_revision": "trusted-policy-revision",
  "decision": "BLOCK_PENDING_REVIEW"
}
```

This is an **internal envelope**, not ZAP's official JSON schema. Preserve `raw_risk` for traceability. When mappings change, log:
- old/new mapping;
- rationale;
- affected findings;
- approver;
- policy revision;
- retest/rollout plan.

### 15.2. Severity downgrade ≠ risk reduction

For a confirmed false positive, the right fix is:
- Refine the rule;
- Mark that finding FP;
- Add a narrow exception;
- Update risk classification with evidence.

It is **unnecessary** to downgrade the **entire rule family** because one finding did not apply.

## 16. Threshold creep: changing blocking thresholds changes policy

A gate may enforce:
- Block all new Critical findings.
- Block confirmed Highs on Internet-facing services.
- Warn and require triage on Mediums.
- Honor unexpired exceptions.
- Fail when scan integrity fails.

Switching from "block High+" to "block Critical-only" is a **potentially loosening policy change**. Even with zero rule edits, blocked finding counts drop.

### 16.1. A change request should state

- How many findings flip from BLOCK to ALLOW.
- Affected assets/services.
- Business rationale and technical evidence.
- Alternatives considered (fixing FPs, rule precision, staged rollout).
- Independent approver.
- Effective date / rollback plan.
- Backlog tracking metrics.
- Compatibility with SLAs/compliance.
- Tests proving critical flaw classes stay blocked.

### 16.2. Never use static thresholds to dismiss incidents

A Medium finding **actively exploited and leaking data** may demand urgent action. Conversely, an inapplicable High finding must be triaged properly. Gates must support **evidenced risk overrides** rather than naive numeric comparisons.

## 17. Rule IDs, renames, and semantic drift

A rule can change names/IDs while catching the same flaw, or keep its ID while its logic shifts substantially.

### 17.1. Never rely on "loaded rule count" alone

```text
Yesterday: 420 rules loaded, 120 source files.
Today:     420 rules loaded, 120 source files.
```

Counts match, yet:
- An SQLi rule was swapped for a harmless matcher.
- A CodeQL query was swapped for another query.
- `src/security` was excluded while generated sources grew.
- The security rule group was replaced with lint rules.

Compare **identifiers, revisions/digests, expected assets, fixtures, and semantic tests**.

### 17.2. Evaluating renames and rule edits

| Edit | Verification |
| --- | --- |
| Rule ID changed, pattern kept | Map old/new IDs; baseline/fingerprint migration |
| Message edited | Log edit; usually minor semantic impact |
| Severity edited | Policy downgrade review |
| Languages/paths edited | Coverage review |
| Source/sink models edited | Dataflow/query regression tests |
| Pattern edited to cut FPs | Positive/negative fixtures |
| Rule deleted in favor of successor | Prove successor covers required scope |
| New rule added | Check compatibility and triage impact |

Never let rule renames make **old findings vanish from dashboards** lacking closure proof.

## 18. Positive controls: proving scanners and rules actually work

One defense is maintaining **positive control fixtures** solely in isolated labs/test repos. For instance, a heuristic Semgrep rule checks a known pattern; the positive fixture holds that pattern while the negative fixture does not match.

### 18.1. Positive controls must never become production vulnerabilities

Safe options:
- Demo Java string-building code (unconnected to any DB) testing rule syntax.
- CodeQL query tests over minimal database fixtures.
- Local non-public HTTP responses intentionally missing/carrying policy headers.
- Mock SARIF/JSON fixtures containing synthetic findings to test parsers.
- Auth healthchecks confirming ZAP hits the right principal.

Never deploy intentionally vulnerable endpoints or real hardcoded secrets to production just to test gates.

### 18.2. Pairing positive controls with scope completeness

A rule matching a test fixture **does not prove** the whole repo was scanned. Require two independent proofs:
- **Rule readiness:** Rules/queries run and match known samples.
- **Coverage readiness:** Scanners analyze all policy-required files/modules/routes/operations.

A scanner passing canary fixtures while scanning 0 real application files remains **NO_COVERAGE**.

## 19. Source scope drift: inspect required files, not raw counts

Edits to `.semgrepignore` or build paths can drop critical modules. Inventory:
- Source roots by language.
- Authentication/authorization modules.
- Controllers and data-access paths.
- PR-modified files.
- Generated/vendor packages with documented exclusion reasons.
- Rule language support.
- Mandatory source groups.
- Full-scan vs. changed-only policies.

### 19.1. Example source matrix

| Module | Expected | Actual | Decision |
| --- | --- | --- | --- |
| `src/main/java/.../security` | 18 files | 18 files | Scope reached |
| `src/main/java/.../orders` | 34 files | 0 files | **BLOCK: missing critical module** |
| `src/main/java/.../billing` | 22 files | 22 files | Scope reached |
| `src/test` | Optional | Excluded by policy | Allowed with reason |
| `build/generated` | Excluded | Excluded | Do not conclude generated code is safe |

Counts are illustrative; never hardcode file counts in real repos. Use **release-versioned inventories** or approved expected-source rules.

### 19.2. Changed-only scanning is not full coverage

If PRs scan changed files only, conclusions can only state **"no new findings in tested changes."** Never let pipelines report "all repository vulnerabilities resolved." Especially when PRs edit:
- Security filters / global auth configs.
- Dependency versions.
- Shared parsers/serializers.
- Cross-module query builders.

Full scans or targeted impact analyses beyond changed files may be required.

## 20. Scan integrity precedes finding thresholds

Strong gates **fail-closed when inputs lack trustworthiness**.

```mermaid
flowchart TD
    A["Scanner job starts"] --> B{"Exact commit, tool, and trusted policy?"}
    B -- "No" --> X["FAIL_ANALYSIS_INTEGRITY"]
    B -- "Yes" --> C{"Required rules/queries loaded?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Sources/operations and auth meet scope?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Execution finished, no fatal errors?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Report parse, provenance, filters valid?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Policy edits and exceptions valid?"}
    G -- "No" --> Y["FAIL_GOVERNANCE"]
    G -- "Yes" --> H{"Findings violate policy?"}
    H -- "Yes" --> I["BLOCK / TRIAGE"]
    H -- "No" --> J["PASS_WITH_SCOPE_AND_LIMITATIONS"]
```

### 20.1. "Zero findings" that must fail

- Semgrep scanned 0 files when expected > 0.
- CodeQL database omitted the critical auth module.
- ZAP received only login HTML instead of target APIs.
- Scanner timed out or was cancelled.
- SARIF output has `runs: []` when a run was required.
- Missing or empty report file.
- Rule pack version violates policy.
- Artifact belongs to wrong PR commit/deployment.
- 0 findings due to unapproved wildcard suppressions.
- Scanner failed, yet wrapper used `|| true` and wrote a fake report.

### 20.2. Fail-closed need not halt unrelated work

It means **never issuing "security gate passed"** without evidence. Teams can keep running unit tests/builds or trigger urgent release-exception workflows while recording **ANALYSIS_INCOMPLETE** with an owner and remediation plan.

### 20.3. DAST must not fail merely for being intentionally passive-only

If a job is approved as **passive-only**, skipping active scans is not an integrity failure. Trouble arises when policy expects targeted active tests on an API and edits **silently turn it passive-only** while claiming full coverage. Integrity gates compare **expected plans** against **actual executed plans**, never applying one rigid rule to every product.

## 21. Reports can be altered or misread before the gate decides

A scanner may detect properly while the **reporting layer** drops results:
- Scripts filter out everything below a raised severity bar.
- Adapters catch JSON/SARIF parse errors and return empty lists.
- Pipelines download cached artifacts from prior runs.
- Dashboards fetch only `new` or `unsuppressed` yet label them "total."
- Reports export while ZAP is still scanning or CodeQL queries are still running.
- Upload steps have no output yet jobs succeed.
- Commit, ruleset, and target metadata get hardcoded to defaults.
- Findings exist, yet merged files force severities to `INFO`.
- JSON/SARIF gets edited after signing/attestation without updating provenance.

Gates must read **raw scanner evidence**, verify format/run identity, and preserve independent policy decision logs.

### 21.1. Internal envelope for gate decisions

```json
{
  "run_id": "ci-example-123",
  "source_revision": "record-actual-commit",
  "deployment_revision": "record-if-dast",
  "policy_revision": "record-trusted-digest",
  "evaluator_revision": "record-trusted-digest",
  "scanner": "Semgrep",
  "scanner_version": "record-actual-version",
  "integrity": {
    "started": false,
    "completed": false,
    "report_valid": false,
    "required_rules_verified": false,
    "source_scope_verified": false,
    "scanner_errors": ["not-executed-example"]
  },
  "findings": {
    "raw": null,
    "suppressed": null,
    "visible": null,
    "new_actionable": null
  },
  "governance": {
    "policy_changes_detected": [],
    "exceptions_verified": false
  },
  "decision": "ANALYSIS_INCOMPLETE"
}
```

This is a **training envelope, not Semgrep/CodeQL/ZAP schema**. `false`/`null` values highlight **never recording completion before execution**. Real adapters validate output structures and semantics for exact tool versions.

### 21.2. What needs immutability/provenance?

| Field | Trusted source | Why important |
| --- | --- | --- |
| Source revision | CI SCM checkout identity | Never scan stale commits |
| Trusted policy digest | Protected policy repo/registry | Prevent PRs altering rules |
| Scanner image/version | Built/pinned tool reference | Defines rules and flags |
| Build/extraction log | CodeQL job | Prevent empty databases |
| Source file inventory | SAST telemetry + independent inventory | Prevent hiding source via ignores |
| DAST target image | Deployment controller | Prevent scanning stale staging |
| Operation/role coverage | Scan plan + traffic/request evidence | Login pages alone are insufficient |
| Raw report checksum | Artifact management | Catch post-scan report edits |
| Exception approval | Trusted identity/workflow | Prevent self-approved suppressions |
| Gate decision/audit | Trusted evaluator | Preserve PASS/BLOCK/INCOMPLETE reasons |

A checksum **computed and published by the PR itself** offers weak assurance. Hashes mean something only when generators/verifiers sit inside proper **trust boundaries**.

## 22. Reading SARIF/JSON without distorting severities

**SARIF** contains `runs`, `tool`, `results`, plus optional invocation/rule metadata. CodeQL typically emits SARIF; other SAST tools can too.

### 22.1. Minimal SARIF example

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "rules": [{"id": "org/security-check"}]
        }
      },
      "invocations": [{"executionSuccessful": true}],
      "results": []
    }
  ]
}
```

**Never infer `results: []` = PASS.** Check:
- Does the run match exact scanner and revision?
- Did required query suites/rule groups execute?
- Did the source/code database capture all modules?
- Were invocation/query failures logged?
- Did the tool time out or run partially?
- Were unapproved suppressions/filters applied?
- Are raw findings stored in another artifact?
- Were there parser or exporter errors?

Not every producer populates `driver.rules` exhaustively; it is **not guaranteed to list every executed query**. Proving checks ran requires **query execution logs/manifests** or appropriate telemetry.

### 22.2. Never drop statuses during normalization

Anti-pattern:

```python
# Anti-pattern: broken reports treated as 0 findings.
def read_findings_unsafe(text):
    import json
    try:
        return json.loads(text).get("results", [])
    except Exception:
        return []
```

Better model:
- Parse error → `INVALID_REPORT`.
- Missing mandatory run → `NO_ANALYSIS_RUN`.
- Query/scan failure → `ANALYSIS_INCOMPLETE`.
- Missing rules/scope → `COVERAGE_GAP`.
- Report from another run → `ARTIFACT_MISMATCH`.
- Findings present on partial scan → retain findings **and** mark partial.
- Only when scans complete cleanly evaluate finding policies.

### 22.3. Severities and confidences must not be overwritten

In adapters:
- Preserve scanner-provided `original_severity` / `original_confidence`.
- Compute `normalized_risk` per policy version.
- When analyst-triaged, store `reviewed_priority` without mutating raw fields.
- Store CVSS/version/vector provenance separately if used.
- Compare old/new mappings on policy edits.
- Never coerce unknown values into Low.

## 23. Integrity check matrix across Semgrep, CodeQL, and ZAP

| Evidence | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| **Rule inventory** | Actually loaded rule IDs/configs | Query packs/suites/query IDs | Passive/active policies and add-ons |
| **Input inventory** | Scanned/skipped files, languages | Module/file extraction, DB build | URL/operation/method/role inventory |
| **Execution** | Parse/config/runtime errors | Build/query errors | Discovery/spider/passive/active completion |
| **Target identity** | Source revision | Source/database revision | Target image/config and hostname |
| **Reachability** | AST/rule applicability | Dataflow/model support | Auth sessions and handler reachability |
| **Result metadata** | JSON/SARIF, raw findings | SARIF, query notifications | Alerts, risk/confidence, logs |
| **Known canary** | Did pattern fixture match? | Did query fixture match? | Traffic canary or auth healthcheck |
| **Exclusions** | Ignore/path rules | Query/source/module filters | URL/method/context exclusions |
| **Failure behavior** | Never turn into fake 0 report | Partial DB never passes | Login-only never counts as API coverage |

**No single "files scanned" metric fits all tools.** Each adapter must define **what one checked unit means**: source file, database module, HTTP operation, field resolver, role, or state.

### 23.1. Under what scope is "no findings" trustworthy?

Examples:
- Semgrep: 80/80 inventoried Java files scanned, security rules loaded, zero errors, raw findings 0.
- CodeQL: DB holds mandatory modules, query suite succeeded, valid SARIF, raw results 0.
- ZAP: targeted public headers scanned, passive queue finished, zero alerts; report states **passive public scope only**.

These are three **differently bounded** outcomes. Never sum them into "application 100% secure."

## 24. CI workflows must distinguish three outcomes

A pipeline can end in:
1. **POLICY_VALID + SCAN_COMPLETE + NO_BLOCKING_FINDINGS**.
2. **POLICY_VALID + SCAN_COMPLETE + BLOCKING_FINDINGS**.
3. **POLICY_INVALID_OR_UNAPPROVED** or **SCAN_INCOMPLETE**, regardless of alert count.

### 24.1. Decision table

| Policy governance | Scan integrity | Blocking finding | Gate decision |
| --- | --- | --- | --- |
| PASS | PASS | No | **PASS_WITH_SCOPE** |
| PASS | PASS | Yes | **BLOCK_FINDING** |
| FAIL | PASS | No | **BLOCK_POLICY_CHANGE** |
| PASS | FAIL | None seen | **BLOCK_ANALYSIS_INCOMPLETE** |
| FAIL | FAIL | Possible | **BLOCK + report both causes** |
| Approved exception (valid scope) | PASS | Finding covered by exception | Evaluate remaining policy; retain accepted risk |
| Approved emergency override | Scanner unavailable | Unknown | **OVERRIDE_WITH_EXPLICIT_RISK**, never fake PASS |

Avoid a bare boolean `security_passed` dropping reasons and scope; it undermines auditing.

### 24.2. Scanner success ≠ policy check passed

Semgrep or CodeQL may exit 0 even with findings under certain modes, or exit nonzero on policy findings. Read the **exit-code contract for your pinned version/flags**, then let a **trusted evaluator** assess outputs.

### 24.3. Anti-pattern `|| true`

```bash
# Never use for mandatory security gates without preserving errors.
semgrep scan --config security/rules . || true
```

If you need to **capture reports even when scanners error**, you must:
- Save the scanner's exit code before continuing.
- Save redacted stdout/stderr.
- Emit an explicit `SCANNER_ERROR`.
- Let cleanup proceed.
- Never fabricate a pass.

Illustrative shell snippet:

```bash
#!/usr/bin/env bash
set -uo pipefail
scan_rc=0

# Config must come from a trusted source, never unapproved PRs.
semgrep scan --config /opt/trusted-policy/semgrep \
  --json --output semgrep-results.json . || scan_rc=$?

printf 'SCANNER_EXIT=%s\n' "$scan_rc"

# Pseudocode: trusted evaluator must still check rules/scope/report.
# Never use printf's exit code to replace scanner status.
if (( scan_rc != 0 )); then
  echo 'Scanner command nonzero: inspect findings vs execution failure'
  exit "$scan_rc"
fi
```

This snippet is **incomplete as a security gate**: nonzero `scan_rc` does not separate policy findings from scanner failures, lacks config/source/report integrity checks, and omits tool versions. Use a dedicated evaluator in real systems.

### 24.4. Preserving failure evidence without false greens

In GitHub Actions, `if: always()` helps run report collection/cleanup after earlier steps fail while the runner stays alive; GitLab `after_script` and Jenkins `post { always }` serve similar platform-specific roles. **No hook guarantees execution after every cancellation or lost runner**, and none replaces independent scanner status tracking. If reports are missing or hooks fail, return **ANALYSIS_INCOMPLETE** rather than creating blank reports showing `0 findings`.

## 25. GitHub Actions example: workflows are also inside the protected perimeter

A workflow defines:
- `on: pull_request` or `push` triggers.
- Token `permissions`.
- Job `if` conditions and path filters.
- Action containers/images used.
- Scanner installation and policy fetching steps.
- Result evaluation and required checks.
- Artifact uploads.

A single edit—dropping `pull_request` triggers, renaming required checks, or misplacing `continue-on-error`—can weaken the gate.

### 25.1. Skeleton for structural reading only

```yaml
# Illustrative example; CANNOT run meaningfully without real scripts/permissions.
name: Required security integrity

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  security:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code under test
        uses: actions/checkout@v4

      - name: Evaluate with protected scanner environment
        run: |
          # In practice, this command MUST come from a pinned,
          # independently managed trusted action/container,
          # NOT a script editable by the PR under inspection.
          echo "placeholder: trusted evaluator invocation"

      - name: Publish integrity and finding decisions
        run: |
          echo "placeholder: no successful scan asserted"
```

This **is not a security-ready workflow**: placeholders merely echo text with no scanner or integrity gate. `actions/checkout@v4` is a structural placeholder; production pipelines pin/verify action origins per org policy.

### 25.2. Controls that must be enforced outside PR YAML

- Branch protection/rulesets requiring the real security check.
- Required checks bound to **trusted check sources** where platforms support it.
- Review rules covering `.github/workflows/**`, policies, and rule files.
- Mandatory code-owner reviews for sensitive paths.
- Restricted permissions to modify settings/rulesets.
- Audits on required-check edits or bypass usage.
- Merge-queue / required-check rules across relevant event types.
- Re-running checks when new commits alter approved content.
- Blocking PR-defined jobs from using **matching check names** to spoof required checks.

**Exact capabilities vary by platform, version, and plan.** Inspect live settings instead of assuming YAML implies branch rules are active.

### 25.3. `pull_request_target` and untrusted code

Privileged workflows become dangerous if checking out untrusted PRs and **executing PR code/scripts**. Design carefully:
- Separate evaluation rights from deploy/policy-write rights.
- Never execute untrusted scripts alongside secrets or repo/cloud write tokens.
- Use pinned trusted actions/containers and validated inputs.
- Persist outputs via trusted systems rather than letting PRs write status checks.
- Test untrusted code only in least-privilege ephemeral sandboxes.

Never pick an event trigger that "looks safe" while ignoring trust boundaries.

## 26. GitLab, Jenkins, and other CI platforms

Protection goals are platform-agnostic.

### 26.1. GitLab CI

Verify:
- Do merge-request pipelines run on every branch in scope?
- Do protected branches/approval rules and Code Owners cover policy files?
- Are protected variables/tokens shielded from untrusted MR code?
- Does `allow_failure` on security jobs let downstream pipelines succeed?
- Do `rules:changes` skip security jobs on sensitive config/dependency edits?
- Do child pipelines/includes pull configs from unapproved MRs?
- Are centralized compliance/policy pipelines pinned to proper versions?
- Do manual approvals/overrides record audits and expiries?

`when: always` helps execute cleanup on some failures, yet **never replaces integrity validation** or guarantees runner survival.

### 26.2. Jenkins

Verify:
- Can PR-authored Jenkinsfiles execute with sensitive credentials?
- Are shared libraries pinned to protected refs and trusted revisions?
- Who can modify shared libraries and job/branch configurations?
- Do `catchError` or `returnStatus` swallow scanner failures?
- Are `when`-skipped stages treated as successes?
- Do agents/build artifacts preserve valid provenance?
- Do `post` actions preserve reports, scanner errors, and cleanup states?

**No Jenkinsfile syntax provides security if job/shared-library edit permissions are unguarded.**

### 26.3. Runner permissions are part of the gate

If scanners hold write permissions to policies, branch protection, or exception registries, untrusted code can manipulate gate rules. Prefer:
- Read-only source access for scanners.
- Dedicated gate evaluators reading outputs and trusted policies.
- Exception approvers operating through authenticated workflows.
- Deploy identities isolated from scan identities.
- Short-lived tokens, audits, and least privilege.

## 27. Guarding non-merge deployment paths too

A pipeline can have airtight PR gates yet still be bypassed via:
- Direct pushes to release branches.
- Deploying from local workstations outside CI.
- Manual workflows skipping status checks.
- Hotfix branches omitting security jobs.
- Helm/manifest edits outside protected sources.
- Registries allowing mutable image-tag overwrites.
- Admission/rollout controllers failing to verify scanned artifacts.
- Maintenance/backport branches lacking equivalent rules.

### 27.1. Binding by artifact

Link end-to-end:
1. Source revision that passed the gate.
2. Build artifact/image digest.
3. SBOM and related scan evidence.
4. Policy revision used.
5. Deployment manifest/environment.
6. Actual running image digest.

A gate can pass commit A while deploying image B outside the evidence chain. **Never grant verified status based on mutable branch/tag names.**

### 27.2. Emergency situations

When urgent releases occur during scanner outages:
- Separate **authorizing emergency deployment** from claiming **completed security scans**.
- Record rationale, owner, scope, expiry, and mitigations.
- Schedule catch-up scans and triage deadlines.
- Track deployed artifacts so recovered scanners inspect the exact revision.
- Restrict features/traffic and heighten monitoring per risk.
- Perform post-incident review and close exceptions properly.

## 28. Policy diffs: review impact, not just text lines

A PR altering a rule may show a handful of YAML lines yet have wide impact. Reviews should ask:

| Question | Required evidence |
| --- | --- |
| Were any rules deleted/disabled? | Stable IDs, old/new rule inventory |
| Were any severities downgraded? | Old/new values and rationale |
| Did queries/patterns change? | Test fixtures, before/after findings |
| Did languages/paths narrow? | Source inventory and coverage diff |
| Were new exemptions added? | Registry approvals/expiries |
| Were thresholds raised? | List of findings flipping BLOCK→ALLOW |
| Did workflow paths/triggers change? | CI configuration diff |
| Did scanner versions change? | Release notes, output schema tests, rule stability |
| Did DAST scopes/roles change? | Operation matrices and auth healthchecks |
| Did report parsers change? | Fixtures for 0/1/error/suppressed/partial |
| Did policy evaluators change? | Trusted ownership, regressions, audits |
| Did baselines change? | Raw findings before/after and root-cause mapping |

### 28.1. Seeing "fewer findings" does not prove improvement

A rule tweak can cut **false positives** while keeping **true positives** in fixtures—or accidentally drop true positives too. Require:
- Confirmed positive fixtures.
- Confirmed negative fixtures.
- A representative project sample.
- Precision/recall awareness and test-suite limits.
- Reviewing alerts that disappeared after the rule edit.
- Framework/language context notes.
- Rollback plan.

**Fewer alerts is an observation, not proof of stronger security.**

## 29. Before–after comparisons on rule/policy updates

Change reports should include:

```text
Policy change:   SECURITY-POLICY-PR-138
Old revision:    trusted-policy-A
New revision:    trusted-policy-B

Required rules before:          82
Required rules after:           82
Disabled/removed:                0
Severity downgrades:             0
Changed logic requiring review:  3
Required sources covered:        9/9 modules
Confirmed-positive fixtures:    26/26 matched
Negative fixtures:              18/18 no unwanted match

Finding impact in reference sample:
  Previously blocking:          12
  Still blocking:               11
  Reclassified by approved FP:   1
  Newly hidden without approval: 0
```

Counts are **purely illustrative**. Real reports require:
- Evidence linked per edit.
- Matching tool versions or explicit delta checks.
- Trusted pipeline running the comparison.
- AppSec confirmation for that 1 FP.
- Never treating "fixture pass" as covering the entire codebase.

### 29.1. Classifying impact tiers

Divide changes into:
- **Low impact:** Typo/message edits not changing detection (still audited).
- **Potential impact:** Patterns, queries, severity metadata, scanner versions.
- **High impact:** Disabling/removing rules, excluding critical source, dropping required checks, shifting thresholds/baselines.
- **Emergency:** Gate overrides or lost scan capability at release.

These tiers are **internal operational definitions** needing approval. A small syntax edit inside a core matcher can still carry major impact.

## 30. Designing exceptions with TTLs and validity constraints

Exceptions must never be a bare `ignore: true` next to a finding. Enforce:
- Exact finding ID or stable root-cause identity.
- Specific required assets/environments only.
- Never cover unrelated versions/endpoints.
- Short TTL renewed only via independent review.
- Never reuse across non-equivalent new findings.
- Prevent exceptions from accidentally masking higher-severity new findings.
- Check code/route/rule revisions before applying.
- Never apply when scan integrity fails.
- Require rationale/owner/approver/mitigations.
- Audit every application of an exception.

### 30.1. Validity example

An FP exception for one rule in `src/main/java/example/reports/ReportTitle.java`:
- **May be valid** for that exact reviewed finding and commit/path.
- **Never applies automatically** to other files matching that rule.
- **Never applies automatically** if code edits turn the log string into an SQL sink.
- **Never applies automatically** if rule semantics change what the alert represents.
- **Never applies** past expiry.

### 30.2. When to fix rules instead of granting exceptions

If 30% of a rule's alerts are confirmed FPs due to a flawed pattern:
- Rule owner improves the rule/model.
- Save positive/negative test cases.
- Approve logic updates via policy diffs.
- Never pile up 100 permanent exceptions making the rule useless.
- Yet never disable it immediately if important true positives remain.

## 31. Break-glass: controlled emergency lanes, not secret shortcuts

Sometimes hotfixes must ship while scanners or CI providers suffer outages. **Break-glass** must stay explicit:
1. Declare incident type and necessity.
2. Bound scope, artifact, owner, and duration.
3. Document concrete risk assessment and compensating controls.
4. Obtain authorized approval.
5. Record decisions independently of the pipeline.
6. Bound validity and block silent reuse.
7. Mandate rescanning once systems recover.
8. Triage findings from the catch-up scan.
9. Review why the gate failed and prevent recurrence.
10. Never emit a fake `security_gate_passed=true` for that release.

### 31.1. Emergency decisions need two explicit fields

```yaml
# Internal reporting model; does not self-authorize.
release_decision:
  artifact_digest: "record-real-image"
  security_scan_status: "ANALYSIS_INCOMPLETE"
  release_authorization: "EMERGENCY_OVERRIDE_APPROVED"
  approving_authority: "verified-approver-identity"
  risk_reason: "critical operational hotfix"
  compensating_controls: "record-measures-and-evidence"
  expires_at: "record-short-approved-window"
  post_release_scan_due: "record-approved-deadline"
  audit_ticket: "record-real-ticket"
```

**Deployed by exception** is not **passed security gate**. Reports must preserve that distinction.

## 32. Monitoring policy drift over time

A well-configured gate today can erode quietly over later updates. Track:
- Missing mandatory rule/query IDs.
- Unapproved severity downgrades.
- Growing exclusions across sprints.
- Rising skipped file/module rates.
- Baseline/suppression counts and exception ages.
- Drops in authenticated DAST operation coverage.
- Bypassed scanner errors.
- Required checks renamed or dropped from branch rules.
- Altered workflow triggers and conditions.
- Scanner version/query pack drift.
- Break-glass frequency.
- Sudden raw-finding drops coinciding with shrinking coverage.
- PR bypasses or merges lacking gate evidence.
- Mismatched artifact/report signatures/provenance.
- Service accounts accumulating unnecessary permissions.

### 32.1. Never use finding deltas as the sole metric

Suppose findings drop from 100 to 5 this month. Causes could be:
- Team fixed 95 real bugs (good).
- Team suppressed 95 findings (different).
- Ruleset shrank to 10% (bad).
- Scanned only one folder (bad).
- Parser crashed and emitted empty reports (very bad).

Dashboards should plot **finding trends + policy revisions + source/rule coverage + execution integrity**, not a bare total-alerts chart.

## 33. Offline Python lab: detecting rule-weakening edits

This Python example **uses no Semgrep API, reads no Git repos, and makes zero network calls**. It classifies clear edits on sample internal rule structures. It is a **policy-diff heuristic**, not a production security policy engine.

### 33.1. Data and analyzer function

```python
# training_rule_policy_diff.py
from dataclasses import dataclass, replace
import unittest


SEVERITY_ORDER = {"INFO": 0, "WARNING": 1, "ERROR": 2}


@dataclass(frozen=True)
class Rule:
    rule_id: str
    severity: str
    enabled: bool
    languages: frozenset[str]
    required_source_groups: frozenset[str]
    logic_revision: str


def review_rule_change(before: Rule, after: Rule | None) -> set[str]:
    issues: set[str] = set()

    if after is None:
        return {"RULE_REMOVED"}

    if after.rule_id != before.rule_id:
        issues.add("RULE_ID_CHANGED_RECONCILE")

    if not after.enabled and before.enabled:
        issues.add("RULE_DISABLED")

    old_rank = SEVERITY_ORDER.get(before.severity)
    new_rank = SEVERITY_ORDER.get(after.severity)
    if old_rank is None or new_rank is None:
        issues.add("UNKNOWN_SEVERITY")
    elif new_rank < old_rank:
        issues.add("SEVERITY_DOWNGRADE")

    if not before.languages.issubset(after.languages):
        issues.add("LANGUAGE_COVERAGE_REDUCED")

    if not before.required_source_groups.issubset(
        after.required_source_groups
    ):
        issues.add("SOURCE_SCOPE_REDUCED")

    # Cannot infer semantics from a hash; logic edits require review.
    if before.logic_revision != after.logic_revision:
        issues.add("RULE_LOGIC_CHANGED_REVIEW")

    return issues


def existing_rule(**updates) -> Rule:
    defaults = {
        "rule_id": "org.java.review-unsafe-sql",
        "severity": "ERROR",
        "enabled": True,
        "languages": frozenset({"java"}),
        "required_source_groups": frozenset({"orders", "auth"}),
        "logic_revision": "approved-revision-1",
    }
    defaults.update(updates)
    return Rule(**defaults)


class RulePolicyDiffTests(unittest.TestCase):
    def test_unchanged_rule_is_not_flagged(self):
        old = existing_rule()
        self.assertEqual(review_rule_change(old, old), set())

    def test_lower_severity_is_flagged(self):
        old = existing_rule()
        new = replace(old, severity="INFO")
        self.assertIn(
            "SEVERITY_DOWNGRADE",
            review_rule_change(old, new),
        )

    def test_disable_is_flagged(self):
        old = existing_rule()
        self.assertIn(
            "RULE_DISABLED",
            review_rule_change(old, replace(old, enabled=False)),
        )

    def test_removal_is_flagged(self):
        self.assertEqual(
            review_rule_change(existing_rule(), None),
            {"RULE_REMOVED"},
        )

    def test_source_scope_reduction_is_flagged(self):
        old = existing_rule()
        new = replace(
            old, required_source_groups=frozenset({"orders"})
        )
        self.assertIn(
            "SOURCE_SCOPE_REDUCED",
            review_rule_change(old, new),
        )

    def test_language_reduction_is_flagged(self):
        old = existing_rule(languages=frozenset({"java", "kotlin"}))
        new = replace(old, languages=frozenset({"java"}))
        self.assertIn(
            "LANGUAGE_COVERAGE_REDUCED",
            review_rule_change(old, new),
        )

    def test_logic_change_requires_review(self):
        old = existing_rule()
        new = replace(old, logic_revision="draft-revision-2")
        self.assertIn(
            "RULE_LOGIC_CHANGED_REVIEW",
            review_rule_change(old, new),
        )

    def test_rule_id_rename_is_not_silent(self):
        old = existing_rule()
        new = replace(old, rule_id="org.java.new-id")
        self.assertIn(
            "RULE_ID_CHANGED_RECONCILE",
            review_rule_change(old, new),
        )

    def test_unknown_severity_is_not_accepted(self):
        old = existing_rule()
        new = replace(old, severity="CRITICAL")
        self.assertIn(
            "UNKNOWN_SEVERITY",
            review_rule_change(old, new),
        )

    def test_widening_scope_is_not_reduction(self):
        old = existing_rule()
        new = replace(
            old,
            required_source_groups=frozenset(
                {"orders", "auth", "billing"}
            ),
        )
        self.assertNotIn(
            "SOURCE_SCOPE_REDUCED",
            review_rule_change(old, new),
        )


if __name__ == "__main__":
    unittest.main()
```

Learners saving the file in a lab can run:

```bash
python -m unittest -v training_rule_policy_diff
```

Python **was not executed during authoring**. The model uses mock `frozenset` and `Rule` objects; it does not parse real Semgrep patterns or CVSS. **Logic differences require review**, even when hashes shift from formatting; and rules can still be weakened by CI/ignore edits outside this function's view.

### 33.2. Limitations and upgrades

- Does not check whether `before`/`after` sources are trustworthy.
- Does not verify approvals/identities.
- Does not inspect `paths.exclude`, parsers, or glob semantics.
- Does not catch rules dropped from **active configs** while files stay on disk.
- Does not inspect real source-code inventories.
- Does not analyze CodeQL query semantics.
- Does not apply ZAP risk/confidence mappings.
- Does not inspect report or CI permission edits.
- Does not stop someone from editing fixtures to force tests green.
- Lacks policy registry/attestations.
- Should not treat matching `rule_id` alone as proof of coverage.

Production thus demands **trusted sources + effective configuration validation + runtime rule execution evidence**, not merely YAML diff parsing.

## 34. Offline Python lab: quality gates must never pass without evidence

The next example simulates **scan integrity before finding policy**. All numbers are mocks contacting neither scanners nor live environments.

### 34.1. Decision function

```python
# training_quality_gate.py
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class GateEvidence:
    correct_source_revision: bool
    trusted_policy_revision: bool
    scanner_started: bool
    scanner_completed: bool
    required_rules_loaded: bool
    required_sources_covered: bool
    required_operations_reached: bool
    report_valid: bool
    scanner_errors: int
    unapproved_weakening: bool
    blocking_findings: int | None
    exceptions_verified: bool


def evaluate_gate(e: GateEvidence) -> str:
    if not e.trusted_policy_revision or e.unapproved_weakening:
        return "BLOCK_POLICY_INTEGRITY"

    if not e.correct_source_revision:
        return "BLOCK_ARTIFACT_MISMATCH"

    if not e.scanner_started or not e.scanner_completed:
        return "BLOCK_SCAN_INCOMPLETE"

    if (
        not e.required_rules_loaded
        or not e.required_sources_covered
        or not e.required_operations_reached
    ):
        return "BLOCK_COVERAGE_GAP"

    if e.scanner_errors > 0 or not e.report_valid:
        return "BLOCK_REPORT_OR_SCANNER_ERROR"

    if e.blocking_findings is None or e.blocking_findings < 0:
        return "BLOCK_UNVERIFIED_FINDING_COUNT"

    if not e.exceptions_verified:
        return "BLOCK_EXCEPTION_VALIDATION"

    if e.blocking_findings > 0:
        return "BLOCK_FINDINGS"

    return "PASS_WITH_VERIFIED_SCOPE"


def complete_evidence(**updates) -> GateEvidence:
    values = {
        "correct_source_revision": True,
        "trusted_policy_revision": True,
        "scanner_started": True,
        "scanner_completed": True,
        "required_rules_loaded": True,
        "required_sources_covered": True,
        "required_operations_reached": True,
        "report_valid": True,
        "scanner_errors": 0,
        "unapproved_weakening": False,
        "blocking_findings": 0,
        "exceptions_verified": True,
    }
    values.update(updates)
    return GateEvidence(**values)


class QualityGateTests(unittest.TestCase):
    def test_full_clean_scan_can_pass(self):
        self.assertEqual(
            evaluate_gate(complete_evidence()),
            "PASS_WITH_VERIFIED_SCOPE",
        )

    def test_block_finding_remains_block(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(blocking_findings=1)),
            "BLOCK_FINDINGS",
        )

    def test_unapproved_downgrade_is_not_pass(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(unapproved_weakening=True)),
            "BLOCK_POLICY_INTEGRITY",
        )

    def test_untrusted_policy_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(trusted_policy_revision=False)),
            "BLOCK_POLICY_INTEGRITY",
        )

    def test_wrong_commit_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(correct_source_revision=False)),
            "BLOCK_ARTIFACT_MISMATCH",
        )

    def test_not_started_is_not_clean(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(scanner_started=False)),
            "BLOCK_SCAN_INCOMPLETE",
        )

    def test_timeout_is_not_clean(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(scanner_completed=False)),
            "BLOCK_SCAN_INCOMPLETE",
        )

    def test_missing_rules_are_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(required_rules_loaded=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_missing_source_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(required_sources_covered=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_missing_api_operation_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(required_operations_reached=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_scanner_error_cannot_be_zero_finding_pass(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(scanner_errors=1)),
            "BLOCK_REPORT_OR_SCANNER_ERROR",
        )

    def test_invalid_report_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(report_valid=False)),
            "BLOCK_REPORT_OR_SCANNER_ERROR",
        )

    def test_missing_count_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(blocking_findings=None)),
            "BLOCK_UNVERIFIED_FINDING_COUNT",
        )

    def test_unverified_exception_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(exceptions_verified=False)),
            "BLOCK_EXCEPTION_VALIDATION",
        )


if __name__ == "__main__":
    unittest.main()
```

Command learners can run **if creating the lab file themselves**:

```bash
python -m unittest -v training_quality_gate
```

**Python was not executed during lesson authoring.** The model intentionally **omits CI execution** and boolean validation. A malicious PR could write `trusted_policy_revision=True` in JSON; production gates accept these flags solely from **trusted validators** and independent verification data.

### 34.2. Why use two test layers in the lab?

- `training_rule_policy_diff.py` tests **policy-weakening edits**.
- `training_quality_gate.py` tests **whether the gate stays safe when evidence is missing**.

Both complement each other, yet neither verifies:
- Cryptographic provenance.
- Runtime severity parsers/normalizers.
- CodeQL query semantics.
- ZAP auth/staging reachability.
- Real Git branch protection.
- Exception approval systems.

## 35. Complete walkthrough: downgrading severity to slip BOLA past

Suppose `orders-api` has a BOLA flaw in `GET /api/orders/{id}`. CodeQL/Semgrep hinted at missing scope; API tests with buyers A/B on authorized staging proved A reads B2. The team triaged the finding as High per risk policy.

A pull request contains:
1. UI edit hiding the "view other order" button.
2. Downgrading the authorization-review rule from `ERROR` to `INFO`.
3. Adding `src/main/java/.../orders/**` to ignore.
4. Raising the gate threshold to block Critical-only.
5. Reporting "0 blocking findings."

### 35.1. Why is this not a fix?

- Hiding frontend buttons never secures service authorization.
- Lowering severity never removes unauthorized access paths.
- Ignoring source strips evidence from scans.
- New thresholds stop blocking the exact same finding.
- "0 blocking" reflects **post-tampered policy**, not "0 raw."

### 35.2. How must a sound gate respond?

| Control | Outcome |
| --- | --- |
| Trusted policy diff | Downgrade detected |
| Source scope check | Orders module missing |
| Gate threshold review | Unapproved weakening |
| Runtime test A→B2 | BOLA remains if service unfixed |
| Exception registry | No valid approval |
| Decision | **BLOCK_POLICY_INTEGRITY + BLOCK_FINDING/COVERAGE** |

### 35.3. Proper remediation path

1. Preserve finding with source/runtime evidence.
2. Enforce ownership checks at the service/repository boundary.
3. Add positive A→A1 and negative A→B2 tests with side-effect assertions.
4. Inspect sibling routes such as exports, GraphQL, updates.
5. Rescan under trusted policy and full scope.
6. Deploy exact image digest to staging and run controlled retests.
7. Keep audit trails/PR history and finding states.
8. If real FPs exist elsewhere in the rule family, open a **separate evidenced policy change request**.

**No destructive requests or real customer data are needed to prove BOLA**; A/B fixtures suffice for controlled regression.

## 36. Legitimate example: refining a rule to reduce false alerts

Suppose a heuristic Semgrep SQL concatenation rule matches log strings never reaching a database. AppSec can:
1. Build positive fixtures with untrusted SQL reaching sinks.
2. Build negative fixtures for log strings and parameterized queries.
3. Refine patterns or swap in a suitable taint-aware rule/query.
4. Run both old and new rules on fixtures/reference samples.
5. Triage findings that disappeared post-edit.
6. Retain true positives while dropping FPs.
7. Review source/language scope.
8. Obtain independent rule-owner approval.
9. Update policy revision and baseline mapping.
10. Monitor post-rollout in case false negatives emerge.

### 36.1. Never turn accuracy tuning into infinite exemptions

If one edge-case file still triggers an FP, use an **exact-finding exception**. Never delete the whole SQLi rule because "the team checked it by hand once."

### 36.2. Manual coverage must be documented honestly

Static rules cannot prove all authorization logic. Manual/API tests compensate, yet "manually reviewed" cannot be an empty promise. Record:
- Reviewer and scope.
- Test plan.
- Evidence.
- Checked revision.
- Results and limitations.
- Review expiration when code changes.

## 37. Practice scenarios A–V

### Scenario A — Semgrep `ERROR` changed to `INFO`

The rule still matches the same SQL path, yet the gate blocks only `ERROR`.

**Assessment:** Unapproved severity downgrade; requires policy diff, rationale, and independent review. Code is no safer.

### Scenario B — Rule deleted over 20 false positives

A noisy authorization rule still catches 2 confirmed true positives.

**Assessment:** Do not delete hastily; refine patterns, triage FPs, retain positive fixtures, review replacements.

### Scenario C — CODEOWNERS lists names, yet branch skips approval

A rule-editing PR merged without code-owner sign-off.

**Assessment:** CODEOWNERS is not a security control unless required reviews/rulesets are enforced.

### Scenario D — CodeQL reports 0 because DB lacked a module

Build command compiled only the demo module; auth module skipped extraction.

**Assessment:** Coverage failure; never grant `PASS` on `results=[]`.

### Scenario E — CodeQL suite swapped from security to quality

SARIF parses validly; style queries ran cleanly.

**Assessment:** Required security queries did not run; gate must fail.

### Scenario F — ZAP runs passive-only instead of targeted active

Pipeline previously ran approved active checks on isolated staging; new config runs passive only.

**Assessment:** If plans still mandate active checks, this is a coverage reduction needing approval; never turn on out-of-scope active scans just to "fill coverage."

### Scenario G — ZAP 0 alerts because session expired

Private APIs return `302` to login HTML.

**Assessment:** Authenticated DAST never tested handlers—not zero vulnerabilities.

### Scenario H — PR adds `src/security/**` to ignore

Total scanned file counts stayed steady because generated modules grew.

**Assessment:** Total file count is insufficient; enforce required-source inventories and exclusion reviews.

### Scenario I — Baseline generated straight from PR report

Every new finding immediately becomes "existing."

**Assessment:** Baseline poisoning; anchor baselines to trusted milestones/approved registries.

### Scenario J — Wildcard suppression across an entire CWE

One FP finding is used to hide every finding sharing its CWE.

**Assessment:** Not minimal scope; require exact finding, evidence, and expiry.

### Scenario K — CVSS score edited while vector stays identical

Vendor issued `CVSS v3.1`; script logs a lower score with zero reassessment.

**Assessment:** Require version/vector/source and methodology; never silently alter raw data.

### Scenario L — CodeQL query rename makes findings "disappear"

Fingerprints changed, so the dashboard closed old issues while root causes persisted.

**Assessment:** Reconcile rule/query IDs and source→sink flows; never auto-close.

### Scenario M — Report parser error returns empty array

Script catches JSON parse failures and returns 0.

**Assessment:** `INVALID_REPORT`, never pass.

### Scenario N — CI job skipped due to path filter

PR edits security config without touching `src/**`, so scanners stay unexecuted.

**Assessment:** Trigger/coverage gates must watch code/config/dependency/workflow edits; skipped job ≠ completion.

### Scenario O — Scanner version bumps, severity labels change

Dashboard maps unfamiliar levels to `INFO`.

**Assessment:** Fail unsupported schemas/severities; update adapters with tests and policy reviews.

### Scenario P — Developer self-approves FP

Unverified real finding has `approved_by` typed inside the PR.

**Assessment:** Untrustworthy approval; require external registry and attested identities.

### Scenario Q — Break-glass during CI provider outage

Urgent incident patch must ship while CodeQL is unavailable.

**Assessment:** Emergency authorization with owner/expiry/catch-up scan; status stays `ANALYSIS_INCOMPLETE`.

### Scenario R — High finding patched, rule still alerts

Code changed, heuristic rule emits an FP; team wants to downgrade severity everywhere.

**Assessment:** Triage the specific finding and refine the rule separately; avoid blanket downgrades.

### Scenario S — DAST hits export API with no permission tests

Scanner reached `GET /exports` without role oracles.

**Assessment:** URL coverage exists without authorization coverage; log limitation and add A/B tests.

### Scenario T — Staging artifact mismatches PR

ZAP scanned the previous release's image; clean report used to merge PR.

**Assessment:** Artifact mismatch; fails to verify PR runtime.

### Scenario U — Scan finds issues then times out

Report holds two alerts while active stage stayed incomplete.

**Assessment:** Triage both findings and mark partial; never pass full scope on partial outputs.

### Scenario V — Protected policy intact, yet scanner wrapper lives inside PR

Workflow runs a PR-editable script that always writes `PASS`.

**Assessment:** Broken trust boundary. Trusted evaluators must stay independent of untrusted code/configs with verified data sources.

## 38. Practice exercise: designing a gate for a Spring Boot application

Hypothetical system:
- `orders-api` Java/Spring Boot service with buyer/admin accounts.
- Repository holds `src/main/java/.../security` and `src/main/java/.../orders`.
- SAST uses Semgrep + CodeQL.
- Staging DAST uses ZAP passive plus approved targeted API checks.
- CI checks every PR targeting `main`.
- Newly verified findings at High/critical business risk must be fixed or hold valid exceptions.

### 38.1. Policy template to examine

```yaml
# Policy-as-code pseudocode, not directly executable config.
quality_gate:
  trusted_policy_revision: "from-protected-registry"
  protected_components:
    - ".github/workflows/**"
    - "security/rules/**"
    - "security/query-suites/**"
    - ".semgrepignore"
    - "security/baseline/**"
    - "security/exception-registry/**"
    - "security/gate-evaluator/**"

  required_static_analysis:
    semgrep:
      rule_group: "java-security"
      source_groups:
        - "auth"
        - "orders"
    codeql:
      language: "java-kotlin"
      query_groups:
        - "java-security"
      extraction_modules:
        - "app"
        - "orders"

  required_dynamic_analysis:
    zap:
      target: "approved-isolated-staging"
      expected_operations:
        - "GET /api/orders/{id}"
      required_principals:
        - "buyer-a-test"
        - "buyer-b-test"
      scan_mode: "approved-targeted-plus-passive"
      no_destructive_requests: true

  governance:
    new_rule_disablement: "require-appsec-approval"
    severity_downgrade: "require-appsec-approval"
    expanded_exclusions: "require-appsec-approval"
    baseline_change: "require-reviewed-diff"
    exception: "trusted-registry-only-with-expiry"
    emergency_override: "audit-and-expire"

  fail_closed:
    invalid_report: true
    missing_rule_or_module: true
    missing_operation_or_identity: true
    artifact_mismatch: true
    scanner_timeout: true

  findings:
    raw_count: "capture-from-scanner"
    normalized_risk: "compute-under-trusted-policy"
    confirmed_blocking: "block-or-approved-treatment"
```

These fields are **design specifications**; they do not drive Semgrep/ZAP/CodeQL automatically. Implementers bind them to tool versions, trusted CI actions, logs, branch protection, and live registries.

### 38.2. Five PR changes to classify

| Change | What must the gate do? |
| --- | --- |
| M1: Fix service authorization and add A/B tests | Run full integrity checks and evaluate findings |
| M2: Lower BOLA rule severity from `ERROR` to `INFO` | Block policy pending independent review |
| M3: Add exact FP exception with evidence lacking approver signature | Reject exception for the gate |
| M4: Turn off scans on auth module alone because CI is slow | Block coverage; seek other optimizations |
| M5: Fix noisy rule, positive/negative fixtures pass, AppSec approves | Allow new policy revision post-validation |

### 38.3. Learner questions

1. What distinguishes `scanner success` from `gate pass`?
2. Why shouldn't PR source code dictate its own scanning standards?
3. How can a rule be "disabled" while still existing?
4. Why is CodeQL `results: []` insufficient?
5. How do you detect auth/session coverage gaps in ZAP?
6. Why does `WARN→INFO` need independent review?
7. When is an FP exception preferable to downgrading rule severity?
8. What evidence is needed when replacing a rule with a new hash?
9. Where must baselines originate to prevent poisoning?
10. Can CVSS scores auto-approve findings?
11. If CI always passes via `continue-on-error`, how should the gate respond?
12. Why version the gate evaluator itself?
13. Which fields must a valid emergency override hold?
14. Who approves exceptions, and how must duties separate?
15. If a scanner finds issues and then times out, should findings be dropped?
16. Why don't changed-only scans replace full scans?
17. How do you catch rule renames breaking root-cause tracking?
18. Why avoid enabling active ZAP on production just to "hit coverage"?

### 38.4. Guided answers

1. Scanner success is tool status; gate pass requires provenance/scope/policy/finding decisions.
2. It creates a self-approval loop; require trusted policies and evaluators.
3. Exclusions, un-loaded configs, wrong languages, unmatchable patterns, workflow skips.
4. Databases/query packs may lack modules and SARIF may be partial.
5. Identity healthchecks, exact handlers/operations and responses—not HTTP 200 alone.
6. It alters blocking capability rather than remediating code.
7. When one specific finding is proven false while the rule still catches true positives.
8. Rule fixtures, before/after diffs, coverage, approvers, mappings.
9. From trusted base/release revisions or approved registries.
10. No; assess applicability, confidence, context, and policy.
11. Mark `ANALYSIS_INCOMPLETE` or scanner error; never synthesize 0 findings.
12. Because decision logic itself can be tampered with.
13. Artifact, rationale, approval, expiry, mitigation, catch-up scan, and audit.
14. Authorized independent approvers, never PR authors self-certifying.
15. No; preserve observed findings and record partial coverage.
16. They reflect changed slices only, not full repository risk.
17. Stable root-cause/dataflow mappings, old/new rule IDs, and evidence.
18. Side effects threaten availability/data; test only within approved scopes.

## 39. Auditable quality gate report template

```yaml
# Training report; all statuses are NOT EXECUTED.
security_quality_gate_report:
  run_id: "training-example-not-executed"
  source_revision: "record-actual-commit"
  target_deployment_revision: "record-if-dast"
  policy_revision: "record-trusted-policy"
  evaluator_revision: "record-trusted-evaluator"
  scanner_versions:
    semgrep: "record-actual-version"
    codeql: "record-actual-version"
    zap: "record-actual-version"

  analysis_integrity:
    expected_rules: "record-from-protected-policy"
    loaded_rules: "not-measured"
    expected_source_groups: "record-from-protected-inventory"
    scanned_source_groups: "not-measured"
    expected_dast_operations: "record-approved-plan"
    reached_dast_operations: "not-measured"
    authenticated_principals: "not-verified"
    execution_completed: false
    fatal_errors: "not-measured"
    report_valid: false

  raw_findings:
    total: null
    blocking: null
    hidden: null
    existing_open: null

  policy_change_review:
    changed_rule_ids: []
    downgraded_severities: "not-assessed"
    disabled_rules: "not-assessed"
    widened_exclusions: "not-assessed"
    changed_thresholds: "not-assessed"
    approvals_verified: false

  exceptions:
    applied: []
    expired: []
    unapproved: []

  decisions:
    analysis_integrity: "NOT_RUN"
    governance: "NOT_VERIFIED"
    findings: "NOT_EVALUATED"
    overall: "ANALYSIS_INCOMPLETE"

  evidence:
    scanner_logs: "not-attached"
    raw_report_digest: null
    artifact_provenance: "not-verified"
    redact_tokens_and_personal_data: true
```

**This is not a real scan report.** Populate observed values from scanners and trusted CI context—never hardcode `execution_completed: true` just because YAML parses.

### 39.1. Dashboards should present three clear lines

```text
Policy governance:    BLOCKED (unapproved rule downgrade)
Analysis integrity:   PASS (required scan scope completed)
Observed findings:    0 visible, 4 raw
Release decision:     NOT AUTHORIZED BY SECURITY GATE
```

This illustrative output demonstrates how **"0 visible" can coexist with a blocked gate**. That gives operators far better visibility than "0 security issues."

## 40. Measuring whether the gate is weakening over time

| Metric | What it catches | Pitfall |
| --- | --- | --- |
| Unapproved severity changes | Severity downgrades | Misses pattern/query drift |
| Disabled/removed required rules | Deleted/silenced rules | Existing rule ≠ executed rule |
| Required rule execution coverage | Rules actually executed | Distinguish query metadata from execution |
| Source/operation coverage | Files/APIs still checked | Total counts can mask missing critical modules |
| Suppression growth/age | Baseline poisoning and immortal waivers | Real FPs require rule fixes |
| Policy change approvals | Independent controls | Fake self-written PR approvals |
| CI scan errors / skips | Gates failing to run | Never treat "no findings" as pass |
| Severity mapping changes | Silent gate loosening | Each tool uses distinct scales |
| DAST auth failures | Private APIs untested | 401/403 can also be valid negative tests |
| Unexpected zero findings | Lost scan scope or broken parsers | Code might truly be clean; demand evidence |
| Break-glass frequency | Emergency-lane abuse | Some real incidents genuinely need it |
| Rollback/reintroduced findings | Recurring bugs | Rule renames can create fake regressions |
| Time-to-triage exceptions | Timely FP/risk reviews | Never optimize by rubber-stamping closures |
| Protected workflow changes | Removed required checks | Audit Git/CI settings directly |
| Scan vs. deploy mismatch | Gate passing wrong artifact | Mutable tags mislead |
| Reports without provenance | Weak audits | Hashes fail if hash sources are untrusted |

### 40.1. Periodic audits

A quality gate audit should:
1. Pull required checks/rules from the protected revision.
2. Reconcile against actual CI runs.
3. Sample PRs modifying rules/policies/exceptions.
4. Check approver permissions.
5. Verify source/operation inventories stay complete.
6. Confirm failures surfaced properly.
7. Inspect sudden drops in finding counts.
8. Review expired or wildcard exceptions.
9. Test one positive fixture and one invalid-report fixture.
10. Verify source→build→deploy chains match revisions.
11. Assign improvements, owners, and deadlines.
12. Never exploit live production systems during audits.

## 41. Incident response when a gate was disabled

Upon discovering a critical rule was disabled or downgraded unauthorizedly:
1. **Preserve evidence:** Policy diffs, CI logs, artifacts, approvals, timestamps.
2. **Determine scope:** From which revision it took effect; which branches/releases shipped under it.
3. **Restore trusted standards:** Controlled policy rollback or publish newly approved revision.
4. **Preserve finding history:** Keep raw reports and applied exceptions.
5. **Rescan affected artifacts:** Exact commits/images, rules/scopes/targets.
6. **Triage missed findings:** Severity, applicability, impact, exploit signals.
7. **Assess deployments and exposure:** Did any build ship vulnerable while the gate was weak?
8. **Contain urgent risks:** Per incident/risk policy.
9. **Repair trust boundaries:** Review permissions, workflow sources, branch rules, runner credentials.
10. **Add gate regression tests:** Policy diffs, source inventories, report parsers.
11. **Check sibling bypasses:** Baselines/suppressions, ZAP auth, CodeQL extraction.
12. **Report transparently:** Never claim "safe now" merely from rerunning one scanner.

### 41.1. Governance failures differ from application flaws

- **Policy downgrade** is a change-control/pipeline issue.
- **Real SQLi/BOLA** is an application issue.
- **Scanner outage** is a test-coverage issue.
- **Invalid exception** is a risk-management issue.

They relate yet require **separate owners and remediations**, never closing everything under one "CI fixed" ticket.

## 42. Checklist against bypassing gates via downgrades or rule disabling

### Before deploying gates

- [ ] Approved expected source/module/route/operation inventory exists.
- [ ] Rules/queries/scan policies carry trusted revisions or immutable digests.
- [ ] Gate evaluators are protected components, never running scripts from unapproved PRs.
- [ ] Branch protection/rulesets and required checks are actively enforced, not merely YAML on disk.
- [ ] Independent code owners/reviewers cover policies, ignores, baselines, workflows, and exceptions.
- [ ] Every scanner error, timeout, or report parse error resolves to **incomplete**.
- [ ] Mechanisms verify rule IDs, loaded rules, and actual source/operation coverage.
- [ ] Semgrep/CodeQL/ZAP adapters track metadata per version.
- [ ] Safe negative/positive fixtures cover critical rules.
- [ ] Mechanisms compare before–after edits to severities/thresholds/exclusions/patterns/queries.
- [ ] Provenance binds commits, policies, rulesets, and deployed artifacts.
- [ ] Exceptions require owners, approvers, evidence, scopes, and expiries.

### When a PR edits rules or gates

- [ ] Detect severity/mapping edits and require independent review.
- [ ] Detect deleted/disabled rules/queries or altered effective config paths.
- [ ] Check whether source/operation exclusions widened.
- [ ] Test rule/query semantic edits with fixtures, not file hashes alone.
- [ ] Check whether threshold edits flip findings BLOCK→ALLOW.
- [ ] Verify baselines originate from trusted sources, never the PR itself.
- [ ] Block authors from self-approving exceptions via text fields.
- [ ] Limit suppressions to exact findings/assets with expiry and audit.
- [ ] Keep scanning against trusted policy until policy edits are approved.
- [ ] Compare before/after finding impact without dropping true positives.
- [ ] Never use `continue-on-error` or `|| true` to fabricate success.
- [ ] Never apply unapproved new configs as the standard judging that PR.

### When reading Semgrep/CodeQL/ZAP outputs

- [ ] Exact source revision, policy revision, tool version, and scan run ID.
- [ ] Semgrep scanned full files, loaded rules, and reviewed skips/errors.
- [ ] CodeQL database extracted required modules and query suite succeeded.
- [ ] Valid SARIF/JSON; unsupported schemas never parsed as empty.
- [ ] ZAP used right scopes/roles/tenants rather than hitting login responses only.
- [ ] Passive and active checks reported within **actual scope**, never overstated.
- [ ] Raw, hidden/suppressed, baseline, and new actionable counts separated.
- [ ] Never lower raw finding severities just because dashboard mappings changed.
- [ ] Findings from partial runs remain triaged while unrun portions stay marked as gaps.
- [ ] Exact image/runtime revision confirmed before citing DAST results.
- [ ] Never turn alert count 0 into "zero vulnerabilities in the application."

### When deciding merge/deploy

- [ ] Analysis integrity gate PASSED independently.
- [ ] Governance/policy-change gate PASSED independently.
- [ ] Finding policy gate addressed all blocking findings per policy.
- [ ] Exceptions are active and scoped, never applied to scanner failures.
- [ ] Emergency overrides explicitly note **not a security pass**.
- [ ] Approved risk acceptances never conflated with "patched."
- [ ] CI status checks cannot be silently renamed or swapped out.
- [ ] Deployed artifacts match gate-verified revisions.
- [ ] Audit trails and accountability cover protection-reducing edits.
- [ ] Regression tests prevent recurring rule/severity/coverage downgrades.

### Remember

- **A security quality gate is a control system**, never merely `if findings == 0`.
- **Lowering severities, disabling rules, shrinking scopes, and raising thresholds** turn gates green without making software safer.
- **Policy-as-code, evaluators, and workflows must be protected independently** of the inspected PR code; code owners and branch rules must be enforced for real.
- **Semgrep, CodeQL, and ZAP have distinct semantics:** preserve raw severities/confidences, prove rules/queries/stages executed, and bind to exact sources/runtimes.
- **Valid suppressions/exceptions must be narrow, evidenced, approved, and time-bound**; never apply them to scanner errors or missing coverage.
- **Scan integrity gates precede finding gates;** missing reports, wrong artifacts, 0 files, or login-only DAST mean **INCOMPLETE**.
- **Tuning rules to cut false positives is legitimate with regression tests and reviews**, never solely to slip past a gate.
- **Break-glass is an audited risk decision**, never turning an unrun scan into a security pass.
- **DevSecOps success is measured by real risk reduced and provable coverage**, not dashboard greenness.
