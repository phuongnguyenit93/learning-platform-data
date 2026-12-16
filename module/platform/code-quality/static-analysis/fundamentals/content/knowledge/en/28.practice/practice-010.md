# Creating Narrow Waivers, Reviewed Baselines, and Verifiable Quality Gates

In this practice lesson, you will take a legacy Java module from "has a report yet cannot be trusted" to a verifiable workflow: findings are triaged, the baseline retains only reviewed legacy debt, waivers bind to a single exact logical finding, and the quality gate clearly separates **PASS**, **FAIL**, and **INCOMPLETE**.

The exercise simulates a team enabling static analysis for a `billing` module. The initial scan contains old findings, a proven false-positive nullness warning, a resource warning requiring ownership verification, and a SQL taint finding that may be a real bug. You will assemble evidence, create a selective baseline, write a narrow waiver for an eligible case, and test the gate with simulated runs.

This is a comprehensive practice lesson in the **Comprehensive Practice** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It uses Java examples and illustrative metadata structures independent of any specific analyzer product. Replace task names, rule IDs, and report fields with your project's actual tool/version equivalents.

> **Expected Deliverables:** a scan evidence bundle, an adjudicated baseline list, at most one narrow sample waiver, a gate policy with clear statuses, and a test suite proving the gate neither lets new findings slip through nor treats an incomplete scan as clean.

## Practice Objectives

After this lesson, you will be able to:

1. Read logs and reports to verify whether a scan completed within the right scope.
2. Distinguish finding instances from logical defects and link duplicates with evidence.
3. Classify findings into confirmed bugs, false positives, accepted risks, or needs investigation.
4. Build a baseline from reviewed legacy findings tied to commit and ruleset.
5. Write a waiver applying only to one exact logical finding, with owner, approver, evidence, mitigation, and expiry.
6. Verify suppressions do not hide new findings in the same file or under the same rule.
7. Build gate logic handling new findings, old findings, expired waivers, and incomplete scans.
8. Design a test matrix for `PASS`, `FAIL`, `INCOMPLETE`, and `REQUIRE_TRIAGE`.
9. Archive raw reports, normalized reports, configs, and source inventories for reviewer reproducibility.
10. Write a grounded rollout decision explicitly stating remaining limitations.

## 1. Lab Context and Conventions

You own the `billing` module in a multi-module Java application. The repository has `main` and `test` source sets; CI runs the analyzer after compilation. The team wants to block high-risk new findings while gradually managing legacy debt.

Simulated lab details:

| Attribute | Value |
|---|---|
| Repository | `shop-platform` |
| Module | `billing` |
| Baseline commit | `C0 = 7a91c2e` |
| Candidate commit | `C1 = 8b42d10` |
| Java target | `17` |
| Build | Repository Gradle wrapper |
| Analyzer | `ExampleAnalyzer 4.2` |
| Ruleset | `config/static-analysis/rules.xml` |
| Required groups | `nullness`, `taint`, `resource` |
| Expected scope | `billing/main` |
| Gate target | PR validation |

Names, commits, and metrics in this lesson are simulated training data. Do not copy them into real projects.

### 1.1. Lab Status Definitions

| Status | Meaning in this lesson |
|---|---|
| `NEW` | Does not match any known finding in the baseline |
| `UNCHANGED_BASELINE` | Matches an old logical finding tracked under baseline policy |
| `UPDATED` | Location, trace, sink, severity, or context changed and needs triage |
| `RESOLVED_CANDIDATE` | No longer appears in current scan; awaiting scope and fix verification |
| `FALSE_POSITIVE` | Rule reported inaccurately per reviewed evidence |
| `WAIVED` | Risk remains present yet temporarily approved with expiry |
| `EXPIRED_WAIVER` | Waiver expired or no longer meets conditions |
| `INCOMPLETE` | Scan missed scope, failed, or did not complete |
| `DUPLICATE` | Finding sharing the same logical defect as a primary finding |

These statuses belong to the lab model. Tools may use different names; map them explicitly instead of assuming identical field names.

## 2. Initial Dataset

Suppose the scan at `C0` completes on `billing/main` with six findings:

| Temp ID | Rule | Location | Description | Initial assessment |
|---|---|---|---|---|
| F-01 | `NULL_DEREF` | `NameFormatter.java:18` | Possible null dereference | Possibly false positive |
| F-02 | `RESOURCE_LEAK` | `LegacyStreamFactory.java:27` | Stream unclosed at return | Needs ownership verification |
| F-03 | `SQL_TAINT` | `InvoiceRepository.java:61` | Input may reach SQL sink | Critical, needs investigation |
| F-04 | `NULL_DEREF` | `InvoiceService.java:104` | Dereference nullable result | Looks like a real bug |
| F-05 | `RESOURCE_LEAK` | `LegacyStreamFactory.java:27` | Same path as F-02 | Possible duplicate |
| F-06 | `EMPTY_CATCH` | `InvoiceMapper.java:39` | Catch block does not handle exception | Maintainability/correctness |

Before creating a baseline, you must classify each finding with evidence. Do not treat all six findings as "legacy noise".

### 2.1. Labeling Rules

Use these labels:

- `CONFIRMED_BUG`: verified violating path or condition.
- `CONFIRMED_NOT_BUG`: sufficient evidence showing the rule does not apply here.
- `DUPLICATE_OF:F-xx`: same logical defect, linked to the primary finding.
- `UNDETERMINED`: insufficient evidence to conclude.
- `ACCEPTED_RISK`: real or unruled-out issue temporarily approved via a waiver.

Do not force `UNDETERMINED` into false positive. Do not turn `CONFIRMED_BUG` into `ACCEPTED_RISK` without risk owner approval.

## 3. Collecting Evidence for Scan `C0`

Before modifying code, rulesets, or baselines, archive an evidence bundle:

```text
evidence/C0/
  run-summary.txt
  build.log
  analyzer.log
  command.txt
  expected-sources.csv
  observed-sources.csv
  effective-config.yml
  ruleset.xml
  raw-report.sarif
  normalized-findings.csv
  dependency-resolution.txt
  artifact-checksums.txt
```

Not every tool produces all of these files. If missing, record `UNAVAILABLE` and the reason. Do not fabricate numbers to fill out a form.

### 3.1. Sample Run Summary

```yaml
runId: "billing-C0-001"
commit: "7a91c2e"
module: "billing"
sourceSet: "main"
jdk: "17"
analyzer:
  name: "ExampleAnalyzer"
  version: "4.2"
rulesetHash: "sha256:example-rules"
execution:
  status: "COMPLETE"
  expectedFiles: 184
  analyzedFiles: 184
  skippedFiles: 0
  unresolvedTypes: 0
report:
  format: "SARIF"
  path: "build/reports/static-analysis/billing.sarif"
```

This is a self-defined manifest for the exercise, not a SARIF schema. `COMPLETE` is recorded only when logs and inventories both confirm all required units ran.

### 3.2. Run Commands

Use the repository wrapper and real tasks. Simulated task names example:

```bash
./gradlew :billing:compileJava
./gradlew :billing:staticAnalysisMain --info
```

After running, record the command, working directory, exit code, task outcome, and report path. If a task finishes with exit code 0 yet logs timeouts or skipped sources, mark `INCOMPLETE`.

## 4. Practice Adjudicating Findings

Read the code snippets below and decide the label for each finding. Write concise reasoning rather than just "tool wrong" or "legacy code".

### 4.1. F-01: Guarded Nullness

```java
final class NameFormatter {
    static int safeLength(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

Assume `value` is a local parameter, not reassigned between guard and dereference. No callback or alias mutates the local reference.

**Expected conclusion:** `CONFIRMED_NOT_BUG` for this finding if the trace points to that exact local at the dereference line. Evidence includes the guard, the null branch ending in `return`, and the local remaining unchanged after the guard. If the analyzer is reporting on a mutable field or a getter invoked again, this conclusion does not apply.

### 4.2. F-02: Unclear Resource Ownership

```java
final class LegacyStreamFactory {
    static InputStream openForCaller(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
```

The method returns the stream to the caller. Not closing before return may be valid if the contract transfers ownership to the caller. Yet looking only at this method does not prove callers close it.

**Expected conclusion:** `UNDETERMINED` until contract and callers are verified. If the API contract assigns ownership to the caller and callers pass lifecycle verification, the finding may be a false positive within the verified scope. Otherwise, fix or evaluate risk.

### 4.3. F-03: SQL Taint

```java
final class InvoiceRepository {
    ResultSet findByOwner(Connection connection, String owner)
            throws SQLException {
        String sql = "SELECT id FROM invoice WHERE owner = '" + owner + "'";
        Statement statement = connection.createStatement();
        return statement.executeQuery(sql);
    }
}
```

Assume `owner` comes from an untrusted request and the trace shows the value concatenated into command text.

**Expected conclusion:** `CONFIRMED_BUG` once source, propagation, sink, and path are verified. Typical remediation is a parameterized query with `PreparedStatement`. This is not eligible for a free baseline exemption merely because it existed at `C0`.

### 4.4. F-04: Unguarded Nullness

```java
static String invoiceLabel(Invoice invoice) {
    return invoice.getCustomer().getDisplayName().trim();
}
```

If contracts permit `getCustomer()` or `getDisplayName()` to return null, verify against contracts and call paths. If null can genuinely reach the receiver, classify `CONFIRMED_BUG`; if contracts are missing, `UNDETERMINED`.

### 4.5. F-05: Duplicate

If F-05 shares the same rule, source-to-sink/resource path, and logical root cause as F-02, link `DUPLICATE_OF:F-02`. Do not count it as a second defect. Keep the raw finding for traceability.

### 4.6. F-06: Empty Catch

```java
try {
    mapper.copy(source, target);
} catch (MappingException ignored) {
    // Continue with partially populated target.
}
```

You must understand `mapper.copy`'s contract, `target`'s state after the exception, and whether continuing corrupts data. It could be a correctness bug or intended behavior lacking logging/contract. Without evidence, keep `UNDETERMINED`.

### 4.7. Adjudication Table to Complete

| Finding | Label | Required evidence | Owner | Next action |
|---|---|---|---|---|
| F-01 |  | Guard/path review |  |  |
| F-02 |  | Ownership contract + caller lifecycle |  |  |
| F-03 |  | Source/propagation/sink/path |  |  |
| F-04 |  | Nullness contract + call path |  |  |
| F-05 |  | Logical fingerprint/trace comparison |  |  |
| F-06 |  | Exception semantics + target state |  |  |

Do not create a baseline until this table has a label and owner for every finding. Keep `UNDETERMINED` findings in the investigation backlog.

## 5. Creating a Reviewed Baseline

A baseline is a snapshot of logical findings permitted to remain tracked under adoption policy. It is not a dump of every warning from the first run, nor does it certify those findings as safe.

### 5.1. Criteria to Admit a Finding into the Baseline

A finding may enter the baseline only if:

1. It belongs to the recorded baseline commit.
2. It falls within verified module/rule scope.
3. It has a sufficiently stable logical identity.
4. It has a clear disposition.
5. It has an owner and backlog/decision link.
6. It does not violate mandatory risk overrides.
7. It is not an unlinked duplicate.
8. It is not the output of an incomplete scan.

A `CONFIRMED_BUG` may be tracked as legacy debt in a baseline if policy allows, yet it still requires an owner, priority, and deadline. Security-critical findings may trigger a risk override and require immediate handling.

### 5.2. Sample Baseline Record

```yaml
baseline:
  repository: "shop-platform"
  module: "billing"
  commit: "7a91c2e"
  analyzerVersion: "4.2"
  rulesetHash: "sha256:example-rules"
  scope:
    sourceSets:
      - "main"
    expectedFiles: 184
    analyzedFiles: 184
  findings:
    - id: "BASE-NULL-001"
      ruleId: "NULL_DEREF"
      logicalLocation: "billing.NameFormatter#safeLength"
      fingerprint: "fp-null-001"
      disposition: "FALSE_POSITIVE"
      evidenceRef: "review/F-01.md"
      owner: "billing-team"
    - id: "BASE-RESOURCE-001"
      ruleId: "RESOURCE_LEAK"
      logicalLocation: "billing.LegacyStreamFactory#openForCaller"
      fingerprint: "fp-resource-001"
      disposition: "NEEDS_INVESTIGATION"
      evidenceRef: "review/F-02.md"
      owner: "billing-team"
```

The example above illustrates the record format; if F-02 is still `NEEDS_INVESTIGATION`, policy may require keeping it in an investigation backlog rather than using the baseline to exempt it from the gate. That decision must be explicitly documented.

### 5.3. Do Not Silently Baseline F-03

F-03 is SQL taint with a path to a sink. If confirmed, it must be fixed or escalated under security policy. Existed-at-`C0` status does not turn it into an exemption. If the organization has a risk acceptance process, a separate waiver must be created and approved by the proper authority.

### 5.4. Fingerprints Must Be Narrow Enough

Do not use `ruleId + filePath` alone as identity. A new finding can appear in the same file. Identity should combine stable tool-provided fields: rule ID, logical symbol/location, source/sink or resource trace identity, fingerprint, and provenance. When matching is ambiguous, status is `REQUIRE_TRIAGE`, not automatically matched as an old finding.

## 6. Creating a Narrow Waiver

In the lab, suppose independent review confirms F-02 is a valid API ownership transfer:

- `openForCaller`'s contract states the caller owns the stream after return.
- Production callers were inspected.
- Callers close the stream on both normal and exceptional paths.
- Lifecycle tests verify the contract.
- No callers exist outside the inspected scope.

If these conditions lack evidence, do not create an assumed waiver; keep `UNDETERMINED`.

### 6.1. Waiver Record

```yaml
waiverId: "WAIVER-BILLING-RESOURCE-001"
status: "APPROVED"
finding:
  tool: "ExampleAnalyzer"
  ruleId: "RESOURCE_LEAK"
  module: "billing"
  logicalLocation: "billing.LegacyStreamFactory#openForCaller"
  fingerprint: "fp-resource-001"
decision:
  disposition: "FALSE_POSITIVE"
  justification: "Ownership is transferred to the caller by the documented API contract."
  evidence:
    - "docs/api/stream-ownership.md"
    - "tests/LegacyStreamFactoryLifecycleTest.java"
owner: "billing-module-owner"
approver: "designated-code-quality-reviewer"
createdAt: "2026-12-14"
expiresAt: "2027-03-31"
mitigation: "Caller lifecycle tests cover all production call sites."
reviewTriggers:
  - "A new production caller is added."
  - "The ownership contract changes."
  - "The analyzer model or rule version changes."
```

This schema is an internal example. `FALSE_POSITIVE` is the post-review disposition; a waiver does not by itself turn a confirmed bug into a false positive. If a finding is a real risk temporarily accepted, use disposition `ACCEPTED_RISK` and document the mitigation/remediation plan.

### 6.2. Waiver Scope Must Be One Logical Finding

A waiver must not apply to all of `billing`, all `RESOURCE_LEAK` findings, all findings in `LegacyStreamFactory.java`, findings with different fingerprints, or findings emerging after callers/contracts change.

If the tool supports suppression only at class/package scope, maintain the waiver in an external policy system and write a gate adapter checking exact fingerprints. Do not widen suppressions to work around tool limitations.

### 6.3. Checking Waiver Validity

A waiver is valid when all of the following hold:

- Status is approved.
- Finding identity matches.
- Tool/rule mapping remains compatible.
- Current date has not passed expiry.
- Owner and approver remain valid per policy.
- Evidence/mitigation has not been invalidated by code changes.
- No review trigger remains unresolved.

An expired waiver or mismatched fingerprint must be treated as a finding requiring triage/gating per policy.

## 7. Writing the Quality Gate Policy

The gate must distinguish three core outcomes:

- `PASS`: scan complete, matching commit/scope/ruleset, no new policy-violating findings, valid waivers.
- `FAIL`: new finding or high-risk finding violates policy without a valid exception.
- `INCOMPLETE`: task did not run, missing module/source set, timeout, major parser errors, report from wrong commit, or scope unverifiable.

You may add `REQUIRE_TRIAGE` when fingerprint matching is ambiguous or an existing finding's trace/severity changed.

### 7.1. Gate Inputs

The gate should not accept only a single report file. It needs the run manifest, expected scope inventory, observed scope inventory, effective ruleset/config hash, raw/normalized findings, reviewed baseline, approved waiver registry, severity/rule/risk-override policy, commit SHA, and artifact provenance.

### 7.2. Reference Logic

```text
evaluate(scan, expectedScope, baseline, waivers, policy):

    if scan.commit is missing:
        return INCOMPLETE

    if scan.commit != expectedScope.commit:
        return INCOMPLETE

    if scan.status != COMPLETE:
        return INCOMPLETE

    if observedScope does not cover expectedScope:
        return INCOMPLETE

    if requiredRules are missing or disabled:
        return INCOMPLETE

    for finding in scan.findings:
        match = matchLogicalFinding(finding, baseline)

        if match is ambiguous:
            return REQUIRE_TRIAGE

        if hasValidExactWaiver(finding, waivers):
            continue

        if violatesPolicy(finding, policy):
            return FAIL

        if match is unchanged baseline:
            continue

    return PASS
```

This is pseudocode describing policy, not runnable code. In a real implementation, define precedence clearly: critical risk overrides must be checked before baseline exemptions so a baseline cannot mask risks requiring escalation.

### 7.3. Safe Precedence Order

1. Verify provenance and completeness.
2. Check mandatory risk overrides.
3. Check exact-match waivers and expiry.
4. Match findings against baseline.
5. Apply policy to new/updated findings.
6. Return `PASS` only when all mandatory conditions are satisfied.

Never allow a waiver or baseline to turn an incomplete scan into `PASS`.

## 8. Gate Test Suite

Create a test table before enabling the gate in CI:

| Case | Scan | Finding | Baseline/waiver | Expected outcome |
|---|---|---|---|---|
| G-01 | Complete, full scope | No findings | Valid baseline | `PASS` |
| G-02 | Complete, full scope | New High finding | No waiver | `FAIL` |
| G-03 | Complete, full scope | Old unchanged finding | Baseline match | `PASS` or advisory per policy |
| G-04 | Complete, full scope | Exact waived finding | Approved, unexpired waiver | `PASS` per policy |
| G-05 | Complete, full scope | Different finding, same file/rule | Waiver for old finding | `FAIL` if policy violated |
| G-06 | Complete, full scope | Expired waiver | Expired waiver | `FAIL` or `REQUIRE_TRIAGE` |
| G-07 | Partial/timeout | Empty report | Baseline present | `INCOMPLETE` |
| G-08 | Complete yet missing module | No findings in missing module | Valid baseline | `INCOMPLETE` |
| G-09 | Commit mismatch | Any | Any | `INCOMPLETE` |
| G-10 | Complete, full scope | Ambiguous fingerprint finding | Baseline candidate | `REQUIRE_TRIAGE` |
| G-11 | Complete | Critical risk in baseline | No approved risk waiver | `FAIL`/escalate |
| G-12 | Complete, full scope | Fixed finding gone | Old baseline | `RESOLVED_CANDIDATE`, verify before closing |

G-03 returns `PASS` only if policy allows unchanged baseline items and no risk override applies. G-04 returns `PASS` only if the waiver is genuinely valid. Do not hard-code `PASS` merely because a report mentions a waiver ID.

### 8.1. Negative Tests Are Mandatory

Tests G-05, G-06, G-07, G-08, and G-11 prove the gate does not erroneously exempt new findings, expired waivers, incomplete scans, missing modules, or critical risks. Testing only happy paths G-01/G-04 is insufficient.

## 9. Testing Against Commit `C1` Changes

Suppose `C1` introduces these changes:

1. F-01 is no longer reported because the analyzer recognizes the guard.
2. F-02 is still reported, yet its exact waiver remains valid.
3. F-03 still reports SQL taint.
4. F-04 was fixed with a null check and test.
5. F-05 remains a duplicate of F-02.
6. A new finding F-07 appears in `InvoiceRepository.java` under the same SQL rule from a different source.
7. Scan completes on `billing/main`.

Expected outcomes:

- F-01: `RESOLVED_CANDIDATE` or stored false-positive disposition, depending on finding management.
- F-02: exempted for that exact finding while the exact-match waiver remains valid.
- F-03: gate `FAIL`s or escalates per security policy.
- F-04: closed only after tests/rerun and scope verification.
- F-05: linked duplicate, not counted as a separate defect.
- F-07: new finding; F-02's waiver must not apply even in the same file or rule.

`C1`'s gate must **FAIL** due to F-03 and/or F-07 if they violate policy. F-01/F-04 disappearing does not offset new findings.

## 10. Testing Scope Loss and Incomplete Scans

Create three run variants:

### Variant A — Skipped Module

Expected scope includes `billing/main` and `identity/main`, yet observed includes only `billing/main`.

Result: `INCOMPLETE`. A report with zero findings in `identity` is not proof that `identity` is clean.

### Variant B — Taint Rule Timeout

The task finishes with exit code 0, yet taint analysis logs a timeout and completion is `PARTIAL`.

Result: `INCOMPLETE`. Do not let baselines or waivers turn the status into `PASS`.

### Variant C — Narrowed Include Pattern

The ruleset stays enabled, yet the source manifest shows only package `billing/shared` was scanned instead of all of `billing/main`.

Result: `INCOMPLETE` because observed scope does not cover expected scope. A PR modifying include patterns must be reviewed as a coverage-reducing change.

## 11. Testing That Waivers Do Not Bleed into New Findings

Create a simulated finding with the same rule/file yet a different method or source:

```java
final class LegacyStreamFactory {
    static InputStream openForCaller(Path path) throws IOException {
        return Files.newInputStream(path);
    }

    static int readAndCount(Path path) throws IOException {
        InputStream input = Files.newInputStream(path);
        int count = input.read();
        input.close();
        return count;
    }
}
```

If `read` throws an exception, `close` never executes. The resource leak finding in `readAndCount` is a different logical issue from ownership transfer in `openForCaller`.

Mandatory tests:

- Waiver for `openForCaller` does not match `readAndCount`.
- Same rule ID is insufficient to exempt.
- Same file path is insufficient to exempt.
- Same class is insufficient to exempt.
- Only the exact reviewed logical finding is waived.

## 12. Practicing Narrow Suppressions

If the analyzer supports method-level suppression, suppress only the exact method after contract and callers are reviewed. If the tool supports only class-level annotations, do not use them when the class has other findings; switch to external waiver matching or fix the model.

Illustrative example—syntax must be verified with your tool:

```java
@SuppressWarnings("ExampleAnalyzer:RESOURCE_LEAK")
static InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Do not copy this annotation if your analyzer does not support it. The exercise's goal is verifying **effective scope**, not memorizing one suppression syntax.

After adding the suppression, run test G-05 to prove other findings in the same file are still detected. If you cannot prove it, the suppression is not safe enough to merge.

## 13. PR Review Process for Baseline/Waiver/Gate Changes

A PR of this kind must include baseline commit and ruleset hash, list of added/removed/changed dispositions, evidence links for false positives/duplicates, waiver ID/fingerprint/owner/approver/expiry, expected/observed scope, completion status, test matrix, before/after raw reports, rationale and impact of policy changes, an independent reviewer, and a rollback plan.

### 13.1. Reviewer Checklist

- [ ] Baseline contains no unadjudicated findings.
- [ ] Critical/security findings are not exempted merely for being old.
- [ ] False positives have path/contract evidence.
- [ ] Duplicates link back to the primary finding.
- [ ] Waivers are exact-match, with expiry and approver.
- [ ] Waivers do not apply broadly by rule/file.
- [ ] New findings in the same file are still detected.
- [ ] Incomplete scans return `INCOMPLETE`.
- [ ] Module/rule inventory covers expected scope.
- [ ] Raw reports and normalized reports include provenance.
- [ ] Negative tests prove the gate rejects risky cases.
- [ ] Baseline/config changes are reviewed by the right owners.

## 14. Handover Evidence Bundle

When the lab finishes, the deliverable bundle may include:

```text
practice-result/
  C0/
    run-summary.yml
    build.log
    analyzer.log
    expected-sources.csv
    observed-sources.csv
    effective-config.yml
    raw-report.sarif
  review/
    adjudication.csv
    F-01-nullness-review.md
    F-02-ownership-review.md
    F-03-sql-taint-review.md
    duplicate-links.csv
  policy/
    baseline.yml
    waivers.yml
    quality-gate-policy.yml
  tests/
    gate-test-matrix.csv
    G-01-pass.txt
    G-05-new-finding.txt
    G-07-incomplete.txt
  C1/
    run-summary.yml
    raw-report.sarif
    normalized-findings.csv
  decision/
    rollout-decision.md
```

This is a suggested structure. Retain raw reports and logs per retention/access policy. Redact secrets before putting evidence into PRs or widely shared locations.

## 15. Rollout Decision Template

A rollout decision should answer:

1. Which modules and rule groups were verified?
2. Was the expected scope fully analyzed?
3. How many logical findings are in the baseline, by disposition?
4. Are any critical findings still open?
5. Which waivers are active, expiring soon, or expired?
6. Which positive and negative tests did the gate pass?
7. Who is responsible for maintaining the baseline, waivers, and policy?
8. What conditions trigger `INCOMPLETE` or rollback of the gate?

Example decision:

```text
Decision: PILOT_ONLY
Scope: billing/main
Required groups: nullness, taint, resource
Analysis completion: verified
Baseline: reviewed; unresolved findings remain assigned
Waivers: one exact finding waiver, expires 2027-03-31
Gate tests: positive and negative cases executed
Open critical findings: one SQL taint finding
Next action: fix or escalate critical finding before enforcement
Owner: billing module owner
Review: security reviewer + platform owner
```

With an open critical finding, the right decision in this example is not enabling broad enforcement yet. Keep advisory/pilot mode until risk policy is satisfied.

## 16. Self-Directed Exercises

Complete the following on paper, fixtures, or a lab repository:

### Task A — Adjudicate

Label F-01 through F-06. For each finding, record rule, logical location, evidence, owner, and next action. Flag which cases are ineligible for baseline admission.

### Task B — Baseline

Create a baseline for `C0` with commit, tool version, ruleset hash, scope, logical fingerprints, and dispositions. Explain why each finding was admitted or excluded.

### Task C — Waiver

Create one waiver for an eligible proven finding. Record exact identity, justification, evidence, owner, approver, mitigation, expiry, and review triggers.

### Task D — Gate

Write policy or pseudocode distinguishing `PASS`, `FAIL`, `INCOMPLETE`, `REQUIRE_TRIAGE`. Ensure risk overrides run before baseline exemptions.

### Task E — Negative Tests

Run or simulate G-05, G-06, G-07, G-08, and G-11. Record expected and observed outcomes. If lacking a real analyzer, use structured simulated fixtures/reports and explicitly mark them as simulated.

### Task F — `C1` Review

Compare `C1` against baseline `C0`. Identify which findings are resolved candidates, unchanged, waived, duplicates, updated, and new. Deliver the final gate decision.

### Task G — Handover

Produce the evidence bundle and a short rollout decision with owner, scope, limitations, blockers, and next steps.

## 17. Suggested Answers and Grading Criteria

| Task | Satisfactory answer/output |
|---|---|
| A | F-01 can be `CONFIRMED_NOT_BUG`; F-02 initially `UNDETERMINED`; F-03 `CONFIRMED_BUG` once source/sink verified; F-04 needs contract/path review; F-05 duplicate of F-02 if trace/root cause match; F-06 needs exception semantics review |
| B | Baseline has commit `C0`, complete scope, rule/config hash, and logical identity; does not automatically grant gate exemptions to unknowns or critical risks |
| C | Waiver only for exact F-02 after caller ownership is proven; includes expiry, approver, and review triggers |
| D | Provenance/completeness first; risk overrides; exact waiver validity; baseline matching; policy for new/updated; `PASS` only when all conditions hold |
| E | New finding in same file is not waived; expired waiver has no effect; timeout/missing module returns `INCOMPLETE`; critical baseline finding still escalates |
| F | F-03 and F-07 cause gate `FAIL` if policy blocks SQL taint; F-02 waived only at exact identity; F-04 verified before closing |
| G | Contains raw reports, logs, source inventories, effective config, baseline, waiver, gate tests, and an owned rollout decision |

### 17.1. Scoring Scale

Score each criterion 0–2 points:

| Criterion | 0 points | 1 point | 2 points |
|---|---|---|---|
| Evidence | None | Present yet lacks provenance | Complete, reproducible |
| Adjudication | Arbitrary labels | Partial reasoning | Label + evidence + owner |
| Baseline | Includes all warnings | Filtered yet weak identity | Reviewed findings only, clear identity |
| Waiver | Broad or lacks expiry | Has owner yet lacks conditions | Exact match, approver, expiry, mitigation |
| Gate logic | Inspects report only | Checks scope yet misses completeness | `PASS`/`FAIL`/`INCOMPLETE` and risk override |
| Negative tests | None | Happy path only | Tests scope loss, expiry, new findings |
| Handover | None | Short summary only | Bundle, decision, and clear accountability |

Maximum total is 14 points. Target 11 or above with **no critical failures** in waiver scoping or incomplete handling. If the gate lets a partial scan `PASS` or a broad waiver exempt new findings, the exercise fails regardless of total score.

## 18. Common Mistakes in the Practice

1. Putting all `C0` findings into the baseline without triage.
2. Calling `UNDETERMINED` a false positive.
3. Using a baseline to exempt critical SQL injection.
4. Binding a waiver to a rule ID or file path instead of a logical finding.
5. Forgetting expiry or failing to check review triggers.
6. Testing only `PASS` without testing expired waivers and scope loss.
7. Treating exit code 0 as a complete scan.
8. Failing to compare expected vs. observed source inventories.
9. Using class-level suppressions when the class has other findings.
10. Closing a finding merely because it vanished after excluding sources.
11. Refreshing a baseline right after a tool upgrade without checking rule semantics.
12. Failing to keep raw reports and logs.
13. Letting the waiver author self-approve risks outside their authority.
14. Merging duplicates in a way that loses links to the primary finding.

## 19. Lab Completion Checklist

- [ ] Run manifests present for `C0` and `C1`.
- [ ] Commands, logs, exit codes, report paths, and toolchain provenance recorded.
- [ ] Expected and observed source inventories compared.
- [ ] `C0` scan confirmed complete.
- [ ] F-01 through F-06 adjudicated or tracked in investigation status.
- [ ] Duplicates linked, not counted as new defects.
- [ ] Baseline contains only reviewed, owned logical findings.
- [ ] Critical risks are not automatically exempted by baseline.
- [ ] Waiver has exact fingerprint/location, justification, and evidence.
- [ ] Waiver has owner, approver, mitigation, expiry, and review triggers.
- [ ] New findings in the same file/rule are not masked by old waivers.
- [ ] Gate separates `PASS`, `FAIL`, `INCOMPLETE`, and `REQUIRE_TRIAGE`.
- [ ] Risk overrides execute before baseline exemptions.
- [ ] Tests cover expired waivers, partial scans, missing modules, and commit mismatches.
- [ ] `C1` compared against `C0` with a gate decision.
- [ ] Raw reports, normalized reports, and configs stored with provenance.
- [ ] Evidence has secrets redacted.
- [ ] Rollout decision has owner, scope, limitations, and next steps.

## 20. Summary

This lab brings three commonly conflated mechanisms into one verifiable workflow. A **baseline** manages findings already present at a commit; a **waiver** approves a specific risk or exception within defined scope and duration; a **quality gate** decides whether current changes satisfy policy. They do not replace one another.

Baselines must be created only after adjudication and must carry logical identities, provenance, and owners. Waivers must be exact-match, with evidence, approver, mitigation, expiry, and review triggers. Gates must check completeness and risk overrides before exempting legacy findings. An empty report, skipped task, or rule timeout must always be treated as insufficient evidence.

Upon completing this lesson, you should be able to prove via tests that new findings are not masked by old waivers, expired waivers no longer apply, critical findings do not vanish into baselines, and scans missing scope cannot return `PASS`. That is the standard for turning narrow exceptions, reviewed baselines, and quality gates into a reviewable, reproducible, and maintainable process.
