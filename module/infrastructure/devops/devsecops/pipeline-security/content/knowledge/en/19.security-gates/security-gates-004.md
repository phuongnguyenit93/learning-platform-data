# Distinguishing New Findings from Existing Backlog

Within the `DEVSECOPS_PIPELINE_SECURITY` module, security gates must detect new risks introduced into the pipeline while maintaining visibility and remediation tracking for pre-existing issues. If every run blocks on the entire backlog, development teams can lose the ability to ship and gradually seek ways to bypass the gate. If the pipeline automatically ignores every previously seen finding, severe vulnerabilities can persist indefinitely. Both extremes weaken control effectiveness.

To solve this, pipelines must compare current results against a baseline with a trusted provenance, recognize the same finding across scans, classify states clearly, and apply distinct policies for new, backlog, reopened, or risk-changed findings. A baseline only distinguishes history; it is not a license to accept all old issues.

The guiding principle is that **new findings must be addressed immediately at the gate; backlog items must have an owner, risk level, deadline, and remediation status; any change that increases risk must be re-evaluated**. An old finding can still block a release if it is overdue, actively exploited, increases in severity, or violates current policy.

## 1. Why Distinguish New Findings from Backlog?

Security scanners can return hundreds or thousands of findings in a mature repository. When a gate merely counts total findings, a minor change can be blocked by pre-existing issues not introduced by the pull request. Conversely, if teams look only at totals without comparison, a new vulnerability can be obscured inside a large backlog.

Baseline-based classification answers different questions:

- Was the finding introduced by the current change?
- Did the finding already exist in the base source revision, or was it newly surfaced because scanners/databases/policies were updated?
- Was an old finding fixed, reopened, or elevated in severity?
- Which findings have approved, valid exceptions?
- Which backlog items have exceeded their SLA or become unacceptable risks?

| Evaluation approach | Advantages | Limitations |
|---|---|---|
| Block on total findings | Simple, easy to implement | Old backlog can make the gate unusable; hard to spot new risk |
| Block only on findings in changed lines | Focused on the diff | Can miss dependencies, configuration, data flow, or indirect issues |
| Compare against trusted baseline | Surfaces new/fixed/reopened and backlog | Requires stable fingerprints, accurate source baseline, and clear policy |
| Manual suppressions only | Can handle false positives/accepted risk | Tends to create permanent exceptions and hide risk if lacking owners/expirations |

Baseline comparison is generally the most useful mechanism, provided it is paired with periodic full scans, diff-aware analysis, triage, and SLAs. "No new findings" should never be equated with "the artifact is safe."

## 2. Defining a Baseline and Trusted Sources

A baseline is a set of findings recorded at a specific source revision and under defined scanning conditions. A baseline must include origin, timestamp, scanner/configuration, and coverage scope so comparisons are meaningful.

At minimum, a baseline should store:

- Repository/project and source commit SHA.
- Base branch/ref, merge base, or selected release revision.
- Scanner name, version, plugins, and ruleset/configuration digest.
- Vulnerability/advisory database snapshot or timestamp, if the scanner depends on time-varying data.
- Scanned scope: directories, languages, dependency graphs, image digests, IaC targets, or secret history.
- Finding IDs/fingerprints and metadata needed for classification.
- Scan timestamp, invocation ID, builder/scanner identity, and completion status.
- Policy version and status of relevant exceptions.
- Signature or access controls protecting the baseline from unauthorized modification.

Baselines should be generated from protected branches/releases or verified scans. Never take results from untrusted pull requests as the baseline for the main branch. If a baseline can be written by a contributor able to alter workflows or forge reports, they can inject new findings into the "existing" list to evade the gate.

### A baseline is a comparison point, not an accepted list

A finding appearing in the baseline only means it was observed at that snapshot. It is not automatically exempted from policy. For example, a critical vulnerability may have existed for months yet still block a new release; an active secret may require immediate revocation even if already in the baseline. Accepting backlog items requires a separate record with an owner, rationale, mitigations, and remediation deadline.

## 3. Selecting the Right Revision for Comparison

Comparison results depend on the base source revision. For pull requests, the baseline is typically the target branch commit at the merge base or a controlled target-branch snapshot; the current result is the source revision or merge result checked by the pipeline. This choice must be explicitly defined and kept consistent.

Common reference points:

| Purpose | Appropriate baseline | Current result |
|---|---|---|
| Pull request evaluation | Merge base or pre-change target branch snapshot | PR head or merge result per policy |
| Tracking `main` backlog | Most recent verified baseline on `main` | Latest `main` commit |
| Release evaluation | Prior release baseline or approved snapshot | Release candidate commit/digest |
| Image comparison | Findings of baseline image digest | Findings of candidate image digest |
| Dependency comparison | Resolved baseline dependency graph | Current graph from lockfile/registry |
| Periodic assessment | Stored baseline with scanner/policy metadata | Current full scan with updated data |

Never use branch names as the sole identifier because branches move. Record the commit SHA, ref, and how the merge base was chosen. If a pull request alters workflows, scanner configs, or policies, review those changes and consider requiring a full scan rather than trusting diff-only comparison.

### PR head vs. merge result

Some platforms run pull requests against a temporary merge ref to test the post-merge outcome. Findings may then stem from PR changes, recent target branch updates, or interactions between both. Reports must record base SHA, head SHA, and merge SHA if present. Recording only a branch name makes investigating the finding's origin difficult.

## 4. Identifying the Same Finding Across Scans

To classify findings as new/existing/fixed, scanners or comparators must know whether two results represent the same issue. This typically relies on a finding ID or stable fingerprint.

A fingerprint can combine attributes such as:

- Scanner/rule ID or vulnerability identifier.
- Repository and resource type.
- File/path or package/component identity.
- Code fingerprint, function/symbol, or normalized location.
- Dependency PURL, package version, dependency path, or image layer.
- Resource address/identifier for IaC/cloud configurations.
- Secret type and detection location, without storing the secret value.
- Finding category and required semantic attributes.

Do not rely solely on line numbers. Inserting a few lines of code shifts line numbers even though the bug is the same; renaming files or refactoring can cause old fingerprints to vanish. Conversely, an overly broad fingerprint can merge two distinct issues into one finding.

### Stable IDs and fallback fingerprints

If the scanner provides stable IDs across scans, prefer them alongside needed metadata. Otherwise, generate a normalized fingerprint by finding type. Version the fingerprint algorithm because changing how it is computed can suddenly mark the entire backlog as new or fixed.

Example normalized record:

```json
{
  "fingerprint_version": 2,
  "scanner": "sast-engine",
  "rule_id": "SQL_INJECTION",
  "category": "sast",
  "resource": "src/api/orders.ts",
  "code_fingerprint": "<NORMALIZED_CODE_DIGEST>",
  "symbol": "createOrder",
  "severity": "high",
  "source_commit": "<COMMIT_SHA>"
}
```

This example contains no real code or secrets. Fingerprints should be derived only from data needed to identify the finding; never put tokens or secret values in the record. For secret scans, store only the secret type, location, and an appropriate one-way fingerprint—never the detected value.

### Moves and refactors

When files or code move, matchers may need code fingerprints, symbols, or git rename mappings to avoid flagging old findings as new. If data is insufficient for confident linking, classify as `UNMATCHED/NEEDS_TRIAGE` and require review rather than auto-marking as accepted. Fingerprint accuracy should be measured and improved using test fixtures.

## 5. Finding States to Distinguish

Using only `new` and `existing` is usually insufficient. A finding can disappear, reappear, change severity, or be conditionally accepted.

| State | Meaning | Common action |
|---|---|---|
| `NEW` | No corresponding finding in the trusted baseline | Evaluate against policy; typically block if exceeding threshold |
| `EXISTING` | Present in baseline and still present | Track backlog, SLA, and owner |
| `FIXED` | Present in baseline but absent in current scan | Verify coverage and close finding |
| `REOPENED` | Previously confirmed fixed but reappeared | Treat as new or regression; typically block |
| `CHANGED` | Still present, but severity, scope, or exploitability changed | Re-evaluate under current risk |
| `NEWLY_DISCLOSED` | Component/issue pre-existed, but a new advisory or rule made it actionable | Compute SLA from disclosure time and risk level |
| `ACCEPTED` | Has an approved, valid, in-scope exception | Track expiration and mitigation conditions |
| `EXPIRED_EXCEPTION` | Exception expired or conditions no longer hold | Re-evaluate; may block gate |
| `UNMATCHED` | Insufficient data to tell if it is the same finding | Manual triage or re-run with better metadata |

These states are classification results. Gate policy determines which states may proceed. For example, `EXISTING` may proceed in dev environments yet block when past SLA or when a public exploit appears.

## 6. Distinguishing Change-Introduced Findings from Newly Disclosed Findings

This distinction is critical in SCA, container scanning, and vulnerability management.

- **Introduced finding:** changes in source, dependencies, images, IaC, or workflows introduced a new issue compared to the baseline.
- **Newly disclosed finding:** the dependency or code already existed, but an updated scanner/database/rule surfaced a previously unknown or unrecognized vulnerability.
- **Newly actionable finding:** an old finding now crosses the threshold because an exploit was published, severity rose, a package was banned, or policy changed.

For example, a package has been in a lockfile for six months. A new advisory publishes a CVE affecting that version. Relative to the older scanner baseline, the finding might not appear; however, that is no reason to call it "not new" and ignore it. It is newly disclosed/actionable and must be handled under current risk policies.

To avoid confusion, records should capture at least two dimensions:

1. **Origin:** introduced, pre-existing, newly disclosed, or unknown.
2. **Lifecycle status:** open, accepted, fixed, reopened, or expired.

Do not collapse both dimensions into one label that hides newly disclosed findings inside the old backlog.

## 7. Fair Baseline Comparison When Scanners or Data Change

If the scanner version, ruleset, or vulnerability database changes between scans, finding counts may rise or fall due to tooling changes rather than source changes. Comparisons must record and handle those differences.

Approaches:

- Use the same scanner/rule/database snapshot to enable pure introduction comparisons, when snapshots are reproducible.
- Simultaneously run scans with the latest data to uncover newly disclosed risks.
- Classify findings caused by scanner/database/policy updates separately.
- Version rules/configurations and fingerprint algorithms.
- During major engine or ruleset upgrades, execute a reviewed baseline migration; do not automatically turn all new findings into old backlog.
- Preserve raw reports to explain why finding states changed.

### Two complementary evaluations

An effective model runs two assessments:

1. **Source delta:** compare current and baseline using equivalent scanner/config/data to spot issues caused by code/dependency edits.
2. **Current threat/policy reassessment:** scan the current subject with the latest database/rules/policy to find newly disclosed or newly threshold-breaching risks.

The second assessment may transition an old finding to `NEWLY_DISCLOSED` or `CHANGED`, without misattributing it to the PR author. Both evaluations can affect the gate depending on severity and release policy.

## 8. Gate Policy for New Findings

New findings must be evaluated based on severity, exploitability, exposure, asset criticality, and pipeline type. Never rely on a single generic severity threshold across all repositories.

Example policy matrix:

| New finding type | PR check | Release/deploy |
|---|---|---|
| Critical, active exploit | Block | Block |
| High, affects production execution path | Block or require security review | Block until fixed or valid exception |
| Medium, exploitable in current context | Require owner/triage; may block per policy | Block if exceeding SLA or release policy |
| Low, no identified practical exploit path | Record and create time-bound backlog | Track per policy |
| Potentially active secret | Block and revoke/rotate | Block; verify credential disabled |
| Prohibited license/package | Block per compliance policy | Block |
| Verified false positive | May suppress with expiration and audit | Ignore only within approved scope |

This matrix is illustrative. Organizations must define thresholds by asset type, environment, and regulations. A medium finding in a public library does not carry the same meaning as a medium finding on a production authentication endpoint.

### Blocking on relevant changes

Gates can use diff-aware analysis to block only new findings in changed regions, yet must still perform periodic full scans and inspect indirect changes. Dependency updates, build scripts, workflows, Dockerfiles, policies, and IaC can introduce risk outside directly edited code lines. Never restrict gates to line diffs if the scanner cannot accurately map root causes.

## 9. Policy for Backlog Findings

Backlogs require dedicated governance rules. If old findings are allowed to remain, it must be clear who is accountable, which risks are accepted, and when they must be fixed.

Every backlog finding should track:

- Accountable owner or team.
- Current severity and risk rating.
- First-seen date and confirmation date.
- SLA/remediation deadline.
- Description of impact, exploitability, and affected assets/environments.
- Remediation status, ticket/reference, and fix plan.
- Exception ID, approver, rationale, and expiration date if accepted.
- Temporary mitigations and re-evaluation conditions.

### Do not turn backlog into permanent exemptions

Conditions that can cause an old finding to block a gate:

- Exceeding remediation SLA.
- Increased severity or exploitability.
- New public exploit or threat intelligence.
- Finding appearing on a more sensitive asset/environment.
- Expired exception, owner departure, or mitigation removal.
- Finding reopened after being marked fixed.
- New policy prohibiting that package, license, or configuration.

If an organization allows an old finding to proceed in certain environments, scope must be restricted. A staging exception does not automatically permit production.

## 10. SLAs and Backlog Remediation Priority

SLAs should be based on risk level rather than raw finding counts. Deadlines must be approved under organizational standards and backed by escalation paths.

Illustrative reference framework:

| Risk level | Action | Example target timeframe |
|---|---|---|
| Critical/actively exploited | Block release, isolate/mitigate, urgent remediation | Immediately or within days per incident policy |
| High | Assign owner, prioritize fix, track daily | Days to weeks |
| Medium | Schedule into sprint, monitor backlog age | One to two sprint cycles |
| Low | Batch into planned work and periodic reviews | Quarterly or per internal standard |

These milestones are examples for process design; replace them with organizationally approved SLAs. Do not apply a single global number across all assets. Findings exploited in the wild require incident response, not merely backlog tickets.

### Age does not replace risk

A long-lived finding is not necessarily low-risk. Age is a governance signal for escalation. Risk still depends on exploitability, exposure, data, privileges, compensating controls, and potential impact.

## 11. Handling False Positives and Exceptions

A false positive is a finding that does not reflect an actual issue in the inspected context. An exception is a decision to accept a real risk or one that cannot be fixed immediately. These two cases require separate workflows.

**False positives** require technical evidence: data flow cannot reach the sink, code path is uninvoked, dependency is unused, resource does not exist, or the scanner misread context. Record rule ID, fingerprint, scope, rationale, and reviewer. Never apply the false-positive label merely to reduce gate failures.

**Risk acceptance** must state residual risk, impact, mitigations, owner, approver, and expiration. For example, a package cannot be upgraded yet due to compatibility, but is isolated from untrusted inputs. Exceptions must be revisited when packages, architectures, or environments change.

### Suppressions must have scope and expiration

- Suppress the exact fingerprint or resource; never disable an entire rule/repository.
- Record rationale and ticket reference.
- Assign an owner and appropriate approver.
- Set an expiration date or auto-reopen condition.
- Never allow a pull request to add a suppression for its own finding without independent review.
- Monitor suppression drift and invalid exceptions.

Suppressions do not erase finding history. Reports should retain status and suppression decisions for auditing.

## 12. Preventing Baseline Poisoning

Baseline poisoning occurs when new findings are injected into the baseline as if pre-existing, or when the baseline is edited to strip findings before gate comparison. This is a common bypass if pipelines trust artifacts generated by the PR itself.

Controls:

- Generate baselines only from protected branches/releases and pipelines with trusted identities.
- Store baselines as immutable artifacts/evidence bound to commit SHA, scanner/policy version, and timestamp.
- Protect baseline write permissions with a separate role; PRs must not update trusted baselines.
- Require independent review when baselines change, especially when finding counts drop abruptly.
- Record diffs between old and new baselines, including added, removed, suppressed, or re-fingerprinted findings.
- Do not automatically update baselines simply because a scan job succeeded.
- Verify scanner coverage and completion before accepting a new baseline.
- Maintain the ability to restore prior baselines and audit approvers.

### Signals of anomalous baseline modification

- Finding counts drop sharply without corresponding source changes.
- Many findings flip from NEW to EXISTING after a single PR.
- Scanner scope narrowed, rules disabled, or paths excluded.
- Baseline generated from a fork or unprotected branch.
- Fingerprint version changed without a migration plan.
- Report missing scan sections or marked partial/incomplete.

If baseline poisoning is suspected, stop classifying against it, restore a trusted snapshot, and run an independent full scan.

## 13. Tracking Finding State Across the Lifecycle

Findings need a lifecycle to track when they appear, get resolved, recur, or are accepted.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> OPEN: triage confirmed
    OPEN --> ACCEPTED: exception approved
    OPEN --> FIXED: remediated and verified
    ACCEPTED --> OPEN: exception expired or conditions changed
    FIXED --> REOPENED: reappeared
    REOPENED --> OPEN: triaged
    REOPENED --> FIXED: re-remediated and verified
    OPEN --> OPEN: still present, track SLA
```

`EXISTING` is a relative classification against a baseline, whereas `OPEN/ACCEPTED/FIXED` are lifecycle states. Store these as two separate dimensions instead of one field. That way, a finding can be `EXISTING + OPEN`, `NEW + OPEN`, or `EXISTING + ACCEPTED` without losing context.

### When can a finding be marked fixed?

Never mark a finding fixed solely because a scanner stopped reporting it. Verify first:

- The scan completed with coverage equivalent to or better than the baseline.
- The file/resource/package remains within scan scope.
- The rule was not disabled or newly suppressed.
- The fingerprint did not simply shift due to refactoring/renaming.
- The dependency/image was genuinely updated or removed.
- Remediation verification tests or checks passed.

If uncertain, use `NOT_OBSERVED/UNCONFIRMED` or require triage rather than auto-closing the finding.

## 14. Applying Across Scanner Types

Baselines and fingerprints differ by finding type. Never force one algorithm across SAST, SCA, secret, IaC, and image scanning.

| Scan type | Suitable comparison identifier | Key considerations |
|---|---|---|
| SAST | Rule ID, code fingerprint, symbol, normalized path | Line numbers shift during refactors; handle renames and code movement |
| Secret scan | Secret type, location, safe fingerprint | Never store secret values; active exposed secrets require revocation even if pre-existing |
| SCA | Package URL/PURL, version, advisory/CVE, dependency path | Advisory DB changes can create newly disclosed findings |
| Container | Image digest, package identity, layer/platform, CVE | Mutable tags and multi-arch manifests need special handling |
| IaC | Rule ID, resource address, module/path, config fingerprint | Module/version/environment changes can alter outputs |
| License | Package identity, license expression, policy version | Prohibited license policies or lists can change |
| DAST/API | Endpoint, parameter, vulnerability class, environment | Test data, deployment version, and service state affect results |
| Cloud posture | Account/project, resource ID, control ID | Resources may be created/deleted/modified outside source control |

### SAST

A SAST finding's line number can shift when lines are inserted above it. Matchers should rely on code fingerprints, rules, symbols, and path normalization. When a method moves to another file, use rename/copy mapping or triage. If the rule engine changes, explicitly flag it as a scanner/rule change and run a baseline migration when necessary.

### SCA

Dependency graphs must be resolved from actual lockfiles and registries. A package may exist in the baseline while a new CVE is published later; classify it as newly disclosed. If a PR adds a package or upgrades to a vulnerable version, that is an introduced finding. Dependency paths help determine direct vs. transitive packages and remediation options.

### Secret scanning

Secrets can appear in commit history, branches, generated files, or configs. Never store raw secret values in the baseline. When a secret remains active, treat it as an incident/credential exposure; being pre-existing does not make an exposed credential safe. Once revoked and removed everywhere required, close the finding after policy-compliant verification.

### Container and IaC

For containers, compare by image digest and package identity, not tag. For IaC, findings may tie to resource addresses or module configurations; when cloud resources exist out-of-band without remaining in the repo, reconcile runtime inventory rather than treating disappeared files as fixed.

## 15. Designing Finding and Baseline Data Schemas

A normalized schema allows consistent comparison across different scanners. Illustrative structure:

```yaml
finding:
  fingerprint: "<STABLE_FINGERPRINT>"
  fingerprint_version: 2
  scanner: "dependency-scanner"
  scanner_version: "<VERSION>"
  rule_or_advisory: "CVE-20XX-XXXXX"
  category: "sca"
  resource: "pkg:npm/example-library@1.2.3"
  severity: "high"
  first_seen_at: "<UTC_TIMESTAMP>"
  last_seen_at: "<UTC_TIMESTAMP>"
  source_commit: "<COMMIT_SHA>"
  artifact_digest: "sha256:<DIGEST>"
  baseline_id: "<BASELINE_ID>"
  introduction_state: "NEWLY_DISCLOSED"
  lifecycle_state: "OPEN"
  owner: "team-payments"
  remediation_due: "<DATE>"
```

This is an illustrative schema, not a standard scanner format. Define required fields, data types, timezones, enums, and versions. Never store secret values or unnecessary personal data. `first_seen_at` marks when the system first observed the finding, not necessarily when the vulnerability entered the source.

### Keep both raw and normalized data

Store raw scanner reports for investigation and normalized findings for comparison. Record the adapter/mapping version used during normalization. Never alter raw reports to force baseline alignment. If a scanner changes schema, transform via versioned adapters and test migration results.

## 16. Pull Request Processing Workflow

A PR flow can be implemented in these steps:

1. Determine base SHA, head SHA, and merge result (if applicable).
2. Retrieve the verified baseline from the target branch or matching baseline snapshot.
3. Run scanners on current source/dependencies/config with full policy-required scope.
4. Normalize findings using the chosen fingerprint version.
5. Compare current findings with the baseline and lifecycle database.
6. Classify NEW, EXISTING, FIXED, REOPENED, CHANGED, and NEWLY_DISCLOSED.
7. Enforce policy on new/actionable findings, backlog SLAs, and active exceptions.
8. Output a report with summary, finding IDs, source/baseline IDs, and policy version.
9. Required checks succeed only when scanners complete and gate policy passes.
10. Update statuses/tickets/baselines through a separately privileged workflow after review.

Never allow PRs to write trusted baselines. If a PR changes rules, scanner configs, or suppressions, require policy-owner review and consider running a full scan in a controlled environment.

## 17. Policy-as-Code Example for New Findings and Backlog

Policies should clearly separate classification rules from decision rules. Example:

```yaml
security_gate:
  baseline:
    source: protected-target-branch
    require_commit_sha: true
    require_complete_scan: true
    allow_pull_request_writer: false

  new_findings:
    block_severities:
      - critical
      - high
    block_secret_exposure: true
    block_prohibited_license: true
    require_triage_for_medium: true

  existing_findings:
    enforce_remediation_sla: true
    block_if_overdue: true
    block_if_exploited: true
    block_if_severity_increased: true

  exceptions:
    require_owner: true
    require_approver: true
    require_reason: true
    require_expiry: true

  baseline_update:
    require_security_owner_review: true
    require_change_report: true
```

This is an illustrative configuration; your parser and policy engine must define exact semantics. `protected-target-branch` must resolve to an immutable snapshot rather than reading a mutable branch at arbitrary times without recording the SHA. Thresholds must align with assets, environments, and approved SLAs.

### Classification pseudocode

```python
def classify(current, baseline, lifecycle):
    if current.fingerprint not in baseline:
        if lifecycle.was_fixed(current.fingerprint):
            return "REOPENED"
        if lifecycle.is_newly_disclosed(current):
            return "NEWLY_DISCLOSED"
        return "NEW"

    previous = baseline[current.fingerprint]
    if current.risk_changed_from(previous):
        return "CHANGED"
    return "EXISTING"

def gate_decision(finding, policy, now):
    if finding.is_secret_exposure and finding.credential_active:
        return "BLOCK"
    if finding.severity in policy.block_severities and finding.is_actionable:
        return "BLOCK"
    if finding.lifecycle_state == "EXISTING":
        if finding.is_exploited or finding.is_overdue(now):
            return "BLOCK"
    if finding.exception_is_valid(now) and finding.within_exception_scope:
        return "ALLOW_WITH_TRACKING"
    return "ALLOW_OR_TRIAGE"
```

This pseudocode illustrates the logic, not a production implementation. Production systems must verify fingerprints, lifecycle states, exceptions, and timestamps from authoritative data sources. Specifically, never trust `credential_active`, `is_exploited`, or `exception_is_valid` if self-declared by a scanner or pull request.

## 18. CI Integration Example

A workflow can run scanners, compare against a baseline, and output gate results. The `scan`, `compare`, and `evaluate` commands below are illustrative internal scripts; implement them using organizational scanners, APIs, and policy engines.

```yaml
name: security-delta-gate

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  security-delta:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          fetch-depth: 0

      - name: Resolve source and baseline revisions
        run: ./ci/resolve-security-revisions.sh

      - name: Run current security scans
        run: ./ci/security-scan.sh --output current-findings.json

      - name: Retrieve verified baseline
        run: ./ci/fetch-baseline.sh --output baseline-findings.json

      - name: Compare findings
        run: ./ci/compare-findings.sh baseline-findings.json current-findings.json --output delta.json

      - name: Evaluate gate policy
        run: ./ci/evaluate-security-gate.sh delta.json --policy policy/security-gate.yml

      - name: Upload reports
        if: always()
        uses: actions/upload-artifact@<FULL_COMMIT_SHA>
        with:
          name: security-delta-${{ github.run_id }}
          path: |
            current-findings.json
            delta.json
```

Action SHAs are placeholders that must be replaced with verified commit SHAs. The example prevents PRs from writing baselines; the fetch step must verify signatures/origins and select the exact base SHA. Uploading reports after a gate fails aids investigation, but artifacts must have appropriate retention/access controls and contain no secrets. In practice, `always()` can be used to collect reports; never use it to turn a failed gate into a pass.

### Protecting baseline updates

Baseline updates should reside in a separate workflow running only after merging to a protected branch, or via an action approved by a security owner. That workflow must:

- Run a complete scan and verify coverage.
- Generate an old/new baseline diff.
- Preserve unresolved findings and exception metadata.
- Require review when findings are removed, suppressed, or changed in bulk.
- Record commit SHA, scanner/rule/database versions, and policy version.
- Sign or store the snapshot in an access-controlled, audited store.

Do not automatically overwrite the baseline with the output of a newly merged PR without triage. Doing so immediately turns new findings into existing ones and removes gate blocking.

## 19. Handling Missing or Untrusted Baselines

If a baseline is missing, corrupted, unverifiable, or lacks equivalent scanner coverage, the pipeline must not automatically treat all findings as existing.

Safe options:

- Run a full scan and apply strict policy to current findings.
- Use an approved fallback baseline, recording its source SHA and age.
- Block releases/deployments until the baseline is regenerated if risk requires it.
- Allow PR checks in a time-bound report-only mode without granting publish/deploy permissions and with owner/approval.
- Explicitly record `BASELINE_UNAVAILABLE`; never turn it into `PASS`.

### Stale baselines

An old baseline can miss findings discovered long ago but never scanned. Enforce freshness requirements on baselines and run periodic full scans. When a baseline exceeds policy age, generate a new reviewed baseline; do not merely extend TTLs to avoid gate failures.

### Non-equivalent scanner coverage

If the current scanner omits a directory or language included in the baseline, a disappearing finding is not evidence of a fix. Comparisons must inspect coverage metadata; when coverage is missing, mark findings `UNKNOWN/UNCONFIRMED`, not `FIXED`.

## 20. Backlog Burn-Down and Governance Reporting

Separating new from existing allows teams to keep gates effective while burning down backlog as planned. Dashboards should show:

- New findings by severity/category/team.
- Newly disclosed or risk-changed findings.
- Current backlog by age, SLA, and owner.
- Fixed and reopened findings.
- Accepted/suppressed findings with expiration dates.
- Overdue SLA rate and actively exploited counts.
- Trends by repository, service, release, and environment.
- Scanner coverage, baseline freshness, and incomplete scan rates.

Do not measure only total finding reduction. Backlogs can appear to shrink artificially when scanners are disabled, scopes narrowed, fingerprints altered, or baselines updated without control. Dashboards must expose suppressed counts, lost coverage, and unknown states to discourage gaming metrics.

### Classification quality metrics

- Rate of findings stably matched against the baseline.
- Rate of `UNMATCHED` requiring triage.
- Rate of false positives confirmed via review.
- Findings flagged as new due to scanner migrations.
- Findings reopened after being marked fixed.
- Expired exceptions remaining effective in pipelines.
- Time from new finding to owner assignment and remediation.

## 21. Testing Baselines and Gates

Before enforcing a gate as a required status, test both allow and deny paths.

| Scenario | Expected classification | Sample decision |
|---|---|---|
| Finding appears for the first time in PR | NEW | Block per severity/policy |
| Finding present in baseline and still exists | EXISTING | Track SLA; may block if overdue/high risk |
| Finding present in baseline and remediated | FIXED | Close after coverage confirmation |
| Fixed finding reappears | REOPENED | Block or triage as new finding |
| Newly published CVE for old dependency | NEWLY_DISCLOSED | Evaluate under current risk; may block |
| Severity increased due to new exploit | CHANGED | Re-evaluate and apply updated gate |
| Line numbers shifted but code fingerprint unchanged | EXISTING | Do not generate false new findings |
| Finding moved files via rename | EXISTING or UNMATCHED | Use rename/code mapping; triage if unsure |
| Scanner version changed and fingerprints shifted en masse | MIGRATION/UNMATCHED | Do not treat all as NEW or FIXED |
| Baseline generated from untrusted PR | BASELINE_UNTRUSTED | Reject baseline |
| Missing baseline or incomplete scan | BASELINE_UNAVAILABLE/INCOMPLETE | Do not pass gate by default |
| Expired exception | EXPIRED_EXCEPTION | Re-evaluate; may block |
| Secret revoked but still present in history | EXISTING/REMEDIATION_PENDING | Verify revocation and handle history per policy |

### Testing fingerprints

- Insert lines above a finding; fingerprint must not change solely due to line numbers.
- Rename files or move functions; verify matcher and `UNMATCHED` state.
- Create two bugs of the same rule in one file; ensure they do not merge erroneously.
- Change package version or dependency path; confirm PURL/version is factored in.
- Change scanner/rule version; test migration and mapping.
- Remove and re-add a finding; verify reopened state detection.

### Testing baseline integrity

- Attempt to use a fork/PR-created baseline; must be rejected.
- Tamper with baseline artifact; signature/digest check must fail.
- Attempt baseline update without security approval; must be blocked.
- Attempt bulk deletion of findings from baseline; must alert/require review.
- Test stale baseline or partial scan; must return invalid state.

## 22. Auditing and Gate Decision Evidence

Every decision must be explainable: which findings were deemed new, which were backlog, which baseline was used, and which policy dictated the outcome.

Audit records should include:

- Repository ID/URI, base SHA, head SHA, merge SHA, and invocation ID.
- Baseline ID, digest, source revision, scanner/rule/database versions, and creation time.
- Current scan ID, coverage, scanner identity, and completion status.
- Fingerprint version, finding IDs, and classification states.
- Severity, exploitability, asset/environment, and SLA.
- Exception ID, approver, scope, rationale, and expiration.
- Policy version/digest and each pass/fail condition.
- Gate result, override actor if any, and rationale.
- Baseline update diff, reviewer, and approval timestamp.

Never store secret values or sensitive data in finding records. Protect audit logs and baseline snapshots from unauthorized modification/deletion. Keep links to raw reports for investigation; normalized findings should not be the only copy.

### Controlled overrides

If an emergency override process exists, record who approved it, which artifact/source, which environment, rationale, residual risk, and expiration. Overrides must emit dedicated audit events; never alter scanner results or baselines to simulate a pass.

## 23. Common Implementation Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating all baseline findings as safe | Critical backlog persists indefinitely | Enforce SLA, exploitability, and current policy |
| Auto-updating baseline after every PR | New findings get absorbed as existing | Update only via trusted workflow and review |
| Taking baseline from unprotected branch/fork | Baseline poisoning | Verify source, signer, and writer permissions |
| Fingerprinting solely by line number | Refactors spawn false new findings | Use stable ID/code/resource fingerprints |
| Overly broad fingerprints | Two distinct issues get merged | Combine rule, resource, code/package identity |
| Comparing across scanner versions without migration | Bulk skew in new/fixed counts | Version scanners/rules/fingerprints and migrate |
| Ignoring updated advisory databases | New CVEs stay hidden in backlog | Reassess against current threat data |
| Treating missing findings as fixed | Could be caused by narrowed scan scope | Verify coverage and remediation |
| Suppressions without expiration | Risk remains hidden long term | Owner, approver, rationale, and expiration |
| Blocking only findings in diff lines | Misses indirect dependency/IaC/flow changes | Combine full scans and category-specific analysis |
| Passing when baseline is missing | Gate loses classification capability | Unavailable state and fail/controlled report-only |
| Dashboard counts only total findings | Hides new/reopened/overdue items | Report by state, age, risk, and coverage |

## 24. Security Gate Design Checklist

- [ ] Baseline comes from a protected source revision with an immutable commit SHA.
- [ ] Baseline records scanner, rules, database, scope, fingerprint version, and timestamp.
- [ ] Baseline is protected by access control/signature; PRs cannot write trusted baselines.
- [ ] Current scan completes and coverage meets policy before comparison.
- [ ] Fingerprints are stable and do not depend solely on line numbers.
- [ ] States NEW, EXISTING, FIXED, REOPENED, CHANGED, and NEWLY_DISCLOSED exist.
- [ ] Origin is stored separately from lifecycle state.
- [ ] New/actionable findings are evaluated by severity, exploitability, and asset context.
- [ ] Backlog has owners, SLAs, remediation plans, and escalations.
- [ ] Overdue, exploited, or severity-increased backlog items can still block gates.
- [ ] False positives and risk acceptances include review, scope, and expiration.
- [ ] Baseline updates include diffs, security owner reviews, and auditing.
- [ ] Scanner/rule/database migrations do not silently convert findings to existing or fixed.
- [ ] Unavailable/incomplete baselines do not auto-pass.
- [ ] Tests cover fingerprints, renames, reopens, new advisories, poisoning, and exception expirations.
- [ ] Gate decisions record baseline ID, source SHA, policy version, and finding classifications.

## 25. Self-Assessment Questions

1. From which commit and workflow was the current baseline created, and who can update it?
2. Can a pull request alter the baseline or suppressions to turn a new finding into backlog?
3. Do fingerprints stay stable when line numbers shift or files are renamed?
4. How does the pipeline distinguish findings introduced by new code/dependencies from newly disclosed vulnerabilities?
5. How do scanner/database/policy updates affect comparison results and get recorded?
6. Which existing findings must still block due to severity, exploitability, or SLA?
7. How do you prove a finding disappeared because it was fixed rather than dropped from scanner scope?
8. Do exceptions include owners, approvers, scopes, and expirations?
9. When the baseline is missing, corrupted, or suspected of poisoning, how does the gate respond?
10. Can audits explain why a finding was classified as new, existing, fixed, or reopened?

Distinguishing new findings from existing backlog enables security gates to focus on introduced risk changes while preserving accountability for backlog remediation. When baselines come from trusted origins, fingerprints are stable, lifecycle states are clear, and policies still evaluate current severity/SLAs, pipelines can block new issues without turning backlog into permanent exemptions.
