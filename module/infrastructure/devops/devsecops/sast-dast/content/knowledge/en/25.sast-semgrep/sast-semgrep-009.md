# Managing Justified Alert Suppressions and Re-Validating Exceptions

A Java/Spring team enables Semgrep on pull requests. A rule flags a query string containing a question mark and reports SQL injection at a JDBC call. The developer inspects it and confirms the value is properly passed through a bind parameter, though the internal rule has not modeled that wrapper. To keep the PR moving, the developer adds a **nosemgrep** comment to the line. CI turns green immediately. A few weeks later, a teammate copies that pattern onto a different query—this time concatenating untrusted input directly into the SQL text. A dangerous alert gets silenced with no one noticing.

This is why **suppressing or ignoring an alert must be an evidence-backed, tightly scoped decision subject to re-review**. Suppression can be a helpful tool for verified false positives or temporary technical exceptions. Yet adding a comment purely to turn CI green, with no accountable owner and no review date, turns suppression into a shortcut that conceals vulnerabilities.

In the **DEVSECOPS_SAST_DAST** module, learners distinguish SAST from DAST, choose appropriate techniques to uncover weaknesses in source code and running applications, read and verify results, handle false positives, and integrate Semgrep/CodeQL/ZAP into CI/CD. This lesson belongs to the **SAST with Semgrep** chapter and focuses on **managing justified alert suppressions and re-validating exceptions** in SAST workflows, especially with Semgrep.

> **Principle:** Suppression never deletes original evidence, never fixes the root cause, never proves the application is safe, and must never persist indefinitely without an owner. Verify the finding first, choose the narrowest suppression scope, document auditable rationale, and enforce reminders/re-review triggers.

The examples below use pseudocode or fixtures in an authorized lab repository. Rule names, paths, finding IDs, and expiration dates are illustrative values and must be replaced with real project data. Suppression syntax can depend on language and Semgrep version, so verify it using the exact engine/ruleset pinned in CI.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **false positive, accepted risk, not applicable, duplicate, fixed, not tested, and analysis incomplete**.
2. Verify a Semgrep finding from its rule ID, location, source/sink, code flow, and framework context.
3. Choose the appropriate action: fix code, refine the rule, narrow suppression, controlled file/rule exclusion, or time-bound policy exception.
4. Use rule-specific **nosemgrep** comments in the right position when justified, while understanding the limits of inline suppression.
5. Record rationale, owner, issue reference, expiry, and evidence so an independent reviewer can verify the decision.
6. Separate inline suppressions from structured exception registries and formally approved risk acceptances.
7. Design CI checks to validate suppression metadata, detect expired exceptions, and never turn scanner errors into PASS.
8. Re-validate suppressions whenever source code, rulepacks, frameworks, the Semgrep engine, or the threat model changes.
9. Track suppression volume, age, scope, and quality to prevent security debt from growing silently.
10. Handle suppression requests consistently, auditably, and without masking newly introduced findings.

## 2. What Suppression Is—and What It Is Not

### 2.1. Operational Definition

**Suppression** is a directive or decision preventing a specific finding from appearing in an output, blocking a gate, or advancing to a particular triage stage. In Semgrep, the common inline mechanism is a **nosemgrep** comment in source code; organizations may also use file/rule exclusion configs or a downstream policy/triage layer.

Suppression changes only **how systems handle or display a finding**. On its own, it never:

- alters the application's runtime behavior;
- proves a source/sink path is safe;
- fixes an injection, XSS, or authorization bug;
- proves CodeQL or ZAP would not flag the same underlying issue;
- erases the raw report originally produced by the scanner;
- approves an ongoing risk;
- guarantees the code path will remain safe after the next refactor.

### 2.2. Distinguishing Statuses Often Mislabeled as "Ignore"

| Status | Meaning | Evidence required |
| --- | --- | --- |
| **FALSE_POSITIVE** | The rule's hypothesis is false at the evaluated location | Code path, framework semantics, barrier, and reviewer |
| **ACCEPTED_RISK** | Finding is confirmed or plausible, yet conditionally approved | Risk owner, impact, controls, approval, expiry |
| **NOT_APPLICABLE** | Rule does not apply to the asset/architecture or defined scope | Design, source/runtime scope, and owner |
| **DUPLICATE** | Multiple alerts sharing one root cause have been linked | Logical finding ID and raw alert references |
| **FIXED_PENDING_VERIFICATION** | Code/config patched, not yet sufficiently retested | Fix commit and verification plan |
| **VERIFIED_FIXED** | Fix verified on the matching revision/build | Code evidence, regression tests, scanner/runtime retest |
| **NOT_TESTED** | Should be in scope, yet has not been checked | Reason, owner, and schedule |
| **ANALYSIS_INCOMPLETE** | Scanner failed to finish or coverage is invalid | Execution logs, parse/extraction/scope errors |
| **SUPPRESSED** | Finding hidden/excluded from an output or gate via recorded mechanism | Suppression ref, scope, rationale, review state |

**SUPPRESSED** is a handling state, not a security verdict. A false positive may be suppressed; an accepted risk may be exempted from blocking by policy yet must remain visible in the risk inventory. An incomplete scan must never become a false positive simply because the scanner emitted no alerts.

### 2.3. Decision Tree Before Suppressing

```mermaid
flowchart TD
    A[Semgrep finding] --> B{Verified exact source/revision/rule?}
    B -->|No| C[INVALID / NEEDS_REVIEW]
    B -->|Yes| D{Is hypothesis true on this code path?}
    D -->|Yes| E{Can root cause be fixed?}
    E -->|Yes| F[FIX + regression test + rerun]
    E -->|Not yet| G[Risk review / compensating control / expiry]
    D -->|No| H{Evidence of false positive or N/A?}
    H -->|Yes| I[Narrow suppression + rationale + owner]
    H -->|Unclear| J[NEEDS_REVIEW, do not suppress hastily]
    I --> K[CI metadata validation + periodic review]
    G --> K
```

When it is not yet clear whether an alert is real, the right status is **NEEDS_REVIEW**. Never turn "not enough time to investigate" into "false positive."

## 3. Verifying a Semgrep Finding Before Adding Suppression

### 3.1. Read the Original Finding

Before editing source code, collect at least:

- **Rule ID** and rule message;
- severity/metadata declared by the rule;
- file, line, and flagged code region;
- relevant source/sink or pattern;
- code flow / taint trace if supported by the rule;
- engine version, ruleset/config, and source commit;
- scan status, parse errors, file exclusions, and coverage;
- finding fingerprint/identifier if available;
- prior triage state and existing suppressions.

An alert on **queryForList** does not prove SQL injection; you must know how the SQL text is built and whether input goes into bind parameters or statement text. Conversely, a method named **safeQuery**, a comment saying "sanitized," or a test checking only HTTP 200 proves nothing about safety.

### 3.2. Inspect Source, Transforms, and Sink

For a taint finding:

1. Identify the **source**: does data come from a request, queue, file, environment, or trusted source?
2. Trace transforms: what validation, normalization, encoding, parameter binding, or wrappers apply?
3. Identify the **sink**: SQL execution, HTML/DOM output, file path, shell command, URL redirect, or privileged API.
4. Locate the barrier and check whether it covers every call path.
5. Verify framework/driver semantics in the exact version used.
6. Check other callsites sharing the same helper or data.
7. Confirm existing tests prove the invariant rather than hitting a different branch.

SQL example:

```java
// Input value is bound as a parameter value.
String sql = "SELECT id, name FROM catalog WHERE item_id = ?";
return jdbcTemplate.query(sql, rowMapper, itemId);
```

If an internal rule matches **query(...)** near input without modeling parameter-binding overloads, it may false-alert. Reviewers must inspect the **actual signature, overload, driver, and whether SQL text had input concatenated beforehand**. If `itemId` was already concatenated into the SQL string earlier, a suppression comment hides a real bug.

### 3.3. Separate Code Evidence from Runtime Evidence

SAST reveals patterns or taint paths in source. DAST tests runtime behavior—but only for the matching artifact, session, role, route, and fixture.

Examples:

- Semgrep reports SQL injection; ZAP stays silent because ZAP failed to log in. That is a **DAST coverage gap**, not proof of a false positive.
- Semgrep flags a query-binding wrapper; code review confirms parameter binding and integration tests verify the driver call. That is stronger evidence refuting the hypothesis at that sink.
- Semgrep goes silent after a module is excluded. That cannot be marked fixed or false positive; it is a **coverage regression**.

### 3.4. Verify Reproducibility Before Suppressing

Re-run with the identical scanner version, rulepack, config, and source revision where possible. Record:

```text
Finding: F-SEM-042
Source commit: <full-commit-sha>
Semgrep engine: <captured-version>
Ruleset/config digest: <actual-digest>
Rule ID: company.java.sql-query-pattern
Location: src/main/java/.../CatalogRepository.java
Raw report: <restricted-artifact-reference>
Execution/analysis validity: VALID
Reviewer: <reviewer-reference>
```

Values in this block are placeholders, not real scan outputs. If a finding fails to reproduce due to version/config differences, separate **rule drift** from false positives. Never suppress based on an old log without knowing the commit and rule ID.

## 4. Choosing the Smallest Suppression Scope

### 4.1. Order of Preference

A sound priority order:

1. **Fix the code** if a real weakness exists.
2. **Fix or refine the rule** if it lacks framework/model semantics causing systematic false positives.
3. **Suppress one specific finding** when a false positive is verified at one location and the rule cannot yet be updated.
4. **Exclude a rule/file/path** only when non-applicability is proven, narrow, and approved.
5. **Accepted-risk exception** if real risk remains yet authorized leadership approves it under policy.

Never apply a global ignore for a single finding. If one rule repeatedly misfires across many callsites, fix the rule, test corpus, and framework model instead of sprinkling dozens of inline comments.

### 4.2. Suppression Scopes

| Scope | Example mechanism | Risk | When to consider |
| --- | --- | --- | --- |
| **Specific finding/line** | Inline `nosemgrep` with rule ID | Lower if line and rule ID are exact | Verified local false positive |
| **One rule on a file/path** | Rule-specific path filtering per supported config | Can miss future findings from that rule in the file | File/section proven non-applicable |
| **File from scan** | Semgrep ignore file or configured exclusion | Every rule loses coverage on that file | Generated/vendor code or justified asset |
| **Rule from a scope** | Config restricting rule/path scope per version | Entire detection class disappears in that area | Rule unsuitable for a specific component |
| **Org-wide rule disable** | Global policy/ruleset | Very high risk; affects every repo | Only after senior review with compensating controls |
| **Risk acceptance** | Policy gate exception | Risk remains and requires monitoring | Approved owner, expiry, compensating controls |

Exact filenames and config syntax can vary by Semgrep engine and ruleset setup. Verify with **the exact version and tests**. Whatever mechanism is used, record the affected **paths/rules/commits/scopes** so reviewers see where coverage dropped.

### 4.3. Rule-Specific Inline Suppression

Semgrep supports language-appropriate comment suppressions. The common form is a **nosemgrep** comment on the flagged line, scoped with a rule ID. Illustrative example:

```java
// An internal rule matches a broad pattern, yet reviewer verified this is a bind API.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat
```

In Python:

```python
# Query uses placeholders and passes values separately via DB-API.
cursor.execute(
    "SELECT id FROM catalog WHERE item_id = %s",
    (item_id,),
)  # nosemgrep: company.python.sql-string-format
```

Both rule IDs are **synthetic examples**. Use the exact ID from the real finding. Never copy a comment onto a different line merely because code was reformatted; after lines shift, verify the scanner still suppresses only the intended finding.

**Prefer rule-specific suppressions** over bare comments without a rule ID. Bare comments can silence multiple rules firing on the same line. When one line triggers multiple independent findings, evaluate each rule and hypothesis separately.

### 4.4. Comment Placement Must Be Tested on the Exact Engine

Where Semgrep anchors a finding and where the comment sits both matter—especially for multi-line patterns or taint flows. Never guess that placing a comment at the top of a file, top of a method, or on an arbitrary line will suppress the right alert.

Workflow:

1. Read the line/range from the report of the exact Semgrep version.
2. Add the comment with the exact rule ID at the position matching language syntax.
3. Re-run the scanner on the lab fixture/revision.
4. Confirm the target finding is handled as expected.
5. Confirm **other findings on the same line/file remain active**.
6. Save before/after raw reports and the reviewer decision.

Never use suppressions to "test whether the scanner obeys" on live risky production code. Use dedicated fixtures or controlled test branches.

### 4.5. When to Fix the Rule Instead of Suppressing

If the same query-binding wrapper causes false positives across many files, more durable fixes include:

- adding appropriate model/sanitizer semantics to taint rules;
- tightening patterns to recognize the real sink accurately;
- adding positive and negative fixtures;
- improving message/remediation text so developers understand findings;
- replacing queries/rulepacks if legacy logic no longer fits the framework.

**One suppression handles one finding; one rule fix eliminates the root cause of many findings.** However, rule edits have wide blast radius and require review, corpus testing, and versioning. Never tweak a rule to hide a real alert.

## 5. Recording Rationale, Owner, and Review Deadlines

### 5.1. Five Questions Every Suppression Must Answer

| Info field | Question | Example |
| --- | --- | --- |
| **Finding/rule** | Which alert is suppressed? | Rule ID and finding reference |
| **Rationale** | Why is the hypothesis false or non-applicable? | JDBC bind API passes value separately |
| **Evidence** | What did the reviewer verify? | Signature/driver, code path, test run |
| **Owner** | Who is accountable if context changes? | Team/service owner |
| **Review/expiry** | When must this be re-checked? | Expiration or next review date |

A comment saying only "false positive" fails the second and third questions. A dead or inaccessible ticket ID is likewise insufficient evidence.

### 5.2. Source Comments Should Be Concise and Readable

Illustrative example:

```java
// Reviewed: query uses a fixed SQL template and JDBC bind arguments.
// Evidence: test SEC-TEST-118 and review SEC-042.
// Owner: orders-api. Review by: 2027-03-01.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat
```

The part Semgrep recognizes is the **nosemgrep** syntax supported by the tool. Lines like "Reviewed/Evidence/Owner/Review by" are **human metadata**—never assume Semgrep parses or enforces expirations automatically. Enforcing them requires custom linters, registries, or CI validators.

Never put tokens, customer data, production queries containing sensitive values, or private internal URLs into comments. Link to access-controlled issues/evidence instead.

### 5.3. Reject Generic Rationales Across Rules

The following reasons are **insufficient**:

- "Semgrep is wrong."
- "Legacy code."
- "Running in production for years with no incidents."
- "Team tested it."
- "No time to fix."
- "Rule breaks CI."
- "ZAP didn't find it."

Auditable rationales state the **specific hypothesis and refuting/mitigating evidence**. For example, "input is bound as the third argument of this JDBC API; SQL text does not depend on input; integration test SEC-TEST-118 exercises the invocation" can be verified independently.

### 5.4. Owner and Reviewer Should Not Automatically Be the Same Person

The developer proposing suppression can supply context. For high-impact findings, an independent reviewer should verify:

- code path, driver, and framework semantics;
- potential impact if the hypothesis actually holds;
- whether suppression hits the exact rule and line;
- whether test evidence ran on the matching code revision;
- whether sibling callsites share the same conditions;
- expiration date and reopening triggers.

In small repos one person may wear both hats if documented clearly. For high-risk items, enforce **four-eyes review** or security-owner approval.

## 6. Structured Exception Registries

### 6.1. Why Maintain a Registry Alongside Inline Comments?

Inline comments are convenient near code, yet fail to answer system-wide questions:

- How many suppressions are currently active?
- Which suppressions are overdue?
- Which rules suffer high false-positive rates?
- Which team owns each finding?
- Does a suppression still apply after refactoring?
- Which items are accepted risks rather than false positives?

A **structured registry** enables aggregation, validation, and scheduled reviews. It neither replaces raw reports nor ships built-in with every Semgrep deployment; it is an organizational governance layer.

### 6.2. Sample False-Positive Suppression Registry Entry

```yaml
schema_version: "semgrep-suppression-registry-v1"
entries:
  - suppression_id: "SUP-SEM-0042"
    disposition: "FALSE_POSITIVE"
    tool: "semgrep"
    rule_id: "company.java.sql-query-concat"
    repository: "orders-api"
    path: "src/main/java/com/example/CatalogRepository.java"
    finding_ref: "F-SEM-042"
    fingerprint_ref: "<tool-fingerprint-if-available>"
    rationale: "SQL template is fixed; user value is passed through the JDBC bind API."
    evidence_refs:
      - "SEC-TEST-118"
      - "SEC-REVIEW-042"
    owner: "orders-api-team"
    reviewer: "security-reviewer-reference"
    created_at: "2026-12-07"
    expires_at: "2027-03-01"
    review_trigger:
      - "JDBC driver or framework upgrade"
      - "query helper implementation changes"
      - "Semgrep rule semantics change"
    status: "ACTIVE"
```

All values are illustrative. Real registries need schema validation, timezone/date checks, valid owner/reviewer identities, accessible references, and trusted approval provenance. Fingerprints may shift across refactors; never rely on fingerprints as the sole permanent identifier unless the tool guarantees stability.

### 6.3. Accepted-Risk Exception Differs from False Positive

```yaml
schema_version: "security-risk-exception-v1"
exceptions:
  - exception_id: "RISK-EX-0021"
    disposition: "ACCEPTED_RISK"
    finding_ref: "F-SEM-088"
    rule_id: "company.java.legacy-crypto"
    repository: "orders-api"
    affected_scope: "legacy export path"
    rationale: "Migration is scheduled; current exposure is constrained by an approved compensating control."
    risk_owner: "service-owner-reference"
    approver: "authorized-security-risk-approver"
    compensating_control_ref: "CONTROL-019"
    approved_at: "2026-12-07"
    expires_at: "2027-01-31"
    remediation_ticket: "SEC-PLAN-088"
    status: "ACTIVE"
```

This is a **hypothetical record sample**, not a real approval. Accepted risk means **the finding remains real or unrefuted**; the exception only permits specific actions under approved conditions. Never drop an inline false-positive comment to erase a real risk finding from inventory.

### 6.4. Minimum Fields and Validation

A useful registry checks:

- unique suppression ID / exception ID;
- tool and rule ID exist in inventory or are explicitly retired;
- valid repo/path/scope;
- traceable finding reference;
- disposition belongs to a defined enum;
- non-empty rationale avoiding generic boilerplate;
- valid owner and reviewer/approver identities;
- consistent created date, expiry date, and status;
- accessible evidence references per permissions;
- status cannot be altered directly by an unprivileged PR.

Checking date formatting on `expires_at` is not enough. Validators must compare against **current UTC time**, inspect exception status, and ensure pipelines actually honor validator outputs in gates.

### 6.5. Semgrep Does Not Automatically Enforce Organizational Metadata

Semgrep recognizes suppression comments per supported syntax, while **owners, issues, reviewers, expiries, risk acceptance, and periodic reviews** are governance requirements. Never assume writing an expiry date in a comment makes Semgrep re-surface the finding automatically on that date.

To enforce expirations automatically:

1. Store suppression metadata in a registry or schema-validated format.
2. Build a validator checking dates and scopes.
3. Link registry entries to findings, paths, and rules.
4. Fail CI or transition to `NEEDS_REVIEW` once an entry expires.
5. Retain validator outputs and gate decisions.
6. Schedule periodic jobs catching expiring entries even in repos with no recent commits.

## 7. Re-Validating Exceptions: Expiries and Triggers

### 7.1. Expiry Is Not a Decorative Date

A valid suppression can become invalid after:

- refactoring or changing callsites;
- upgrading Java, Spring, or JDBC drivers;
- replacing wrappers, ORMs, or sanitizers;
- updating queries, rulepacks, or the Semgrep engine;
- changing API/business flows so sources become untrusted;
- exposing an internal endpoint publicly;
- adding new roles or tenants;
- changing deployment/configs so barriers no longer apply;
- deleting or altering evidence tests so they no longer match code.

Expiry is a **mandatory review checkpoint**, not automatic proof a finding turned into a true positive. Upon expiry, transition to **REVIEW_DUE / EXPIRED_PENDING_REVIEW** and require the owner to re-verify.

### 7.2. Choosing Timeframes by Risk Level

| Decision type | Suggested timeframe | Rationale |
| --- | --- | --- |
| Narrow FP, stable rule, clear evidence | Longer review cycle per policy | Still needs re-check if frameworks/rules change |
| FP caused by unmodeled wrapper | Shorter, tied to rule-improvement plan | May resolve once new rule model ships |
| Accepted risk with compensating control | Tied to remediation plan/approval | Risk persists; requires strict expiry |
| Temporary waiver for scanner outage | Strictly the approved incident/recovery window | Never let outages become long-term suppressions |
| Architectural N/A | Re-check when architecture or exposure shifts | Applicability assumptions can change |

Exact durations are organizational policy decisions; no single number fits every repository. **High-impact/critical risks** demand tighter deadlines and stricter review.

### 7.3. Trigger-Based Reviews Matter as Much as Calendar Dates

Registry entries should list events forcing early review:

| Trigger | What to verify |
| --- | --- |
| Rule ID/logic changes | Is the updated hypothesis still safely suppressed? |
| Semgrep engine update | Did comment syntax, line mapping, or taint behavior shift? |
| Framework/driver update | Do binding, encoding, or sanitizer semantics still hold? |
| File or function refactor | Does suppression still sit on the right finding or hide another callsite? |
| Public exposure / role change | Did the source become attacker-controlled or wider-reachable? |
| Regression test failure | Was the barrier/invariant broken? |
| Owner turnover | Has someone taken over accountability and evidence? |
| Evidence reference expires | Are fresh tests/reviews available? |

### 7.4. Review Workflow Before Expiry

```mermaid
flowchart TD
    A[Registry job finds review due] --> B[Notify owner and reviewer]
    B --> C[Reproduce current finding on current commit/rules]
    C --> D{Original rationale still valid?}
    D -->|Yes| E[Renew narrowly with new evidence and approval]
    D -->|No| F{Finding is real?}
    F -->|Yes| G[Remove suppression, fix or risk review]
    F -->|Unknown| H[NEEDS_REVIEW / keep gate conservative]
    E --> I[Record next expiry and audit event]
    G --> I
    H --> I
```

Never auto-renew merely because an owner did not respond. If reviewers are unavailable, escalate per risk policy; **lack of reviewers is not evidence of a false positive**.

### 7.5. Never Overwrite History When Renewing or Revoking

Each renewal, revocation, or disposition shift should emit an event:

```text
suppression_id: SUP-SEM-0042
event: RENEWED
previous_expiry: 2027-03-01
new_expiry: 2027-06-01
reviewer: <verified-reviewer>
reason: <new-code-and-test-evidence>
source_commit: <current-commit>
recorded_at_utc: <timestamp>
```

Likewise, when revoking, record **who, when, and why** instead of deleting the entry so dashboards look like exceptions never existed. Audit trails show when a finding was masked and what changed.

## 8. Integrating Suppression Checks into CI/CD

### 8.1. Four Independent Steps

A pipeline should separate:

1. **Scan:** run Semgrep with pinned engine/ruleset and retain raw outputs/statuses.
2. **Inventory:** collect inline suppressions, file/rule exclusions, and registry entries.
3. **Validate:** verify rule IDs, rationales, owners, expiries, scopes, approvals, and evidence per policy.
4. **Gate:** evaluate unsuppressed findings, invalid/expired suppressions, accepted risks, and scan validity.

Never collapse everything into "Semgrep passed." The scanner can succeed while the registry validator fails; conversely, the registry may be valid while the scanner analyzed the wrong commit. **Report both explicitly.**

### 8.2. What CI Should Validate

| Check | Pass condition | On failure |
| --- | --- | --- |
| Inline comment has rule ID | Suppression targets exact rule; no bare comments outside policy | `NEEDS_REVIEW`/`BLOCK` |
| Rationale | Concrete explanation, not just "false positive" | `BLOCK` metadata validation |
| Owner | Valid team/person with accountability | Unowned suppression |
| Finding reference | Matches raw finding or registry evidence | Orphan suppression |
| Scope | Repo/path/rule/line within approved boundaries | `BLOCK` or review |
| Expiry | Unexpired with valid format/date | `EXPIRED_PENDING_REVIEW` |
| Approval | Valid reviewer/approver matching disposition | Approval missing |
| Global exclusions | Changes have owner, rationale, review, and clear diff | `BLOCK` unauthorized scope change |
| Scan validity | Matching commit, ruleset, valid parse/coverage | `ANALYSIS_INCOMPLETE` |
| Raw evidence | Reports/statuses retained per classification | `EVIDENCE_INCOMPLETE` |

### 8.3. Suppression Validator Pseudocode

This is **pseudocode**, not a built-in Semgrep script:

```text
for each suppression in source_inventory:
    require suppression.rule_id
    require suppression.rationale
    require suppression.owner
    require suppression.finding_or_review_reference
    require suppression.scope_is_narrow
    require suppression.expiry_or_review_date

    if suppression.expired:
        emit EXPIRED_PENDING_REVIEW
    if suppression.has_no_registered_evidence:
        emit ORPHAN_SUPPRESSION
    if suppression.is_global_or_file_wide:
        require elevated_approval

for each registry_exception:
    validate_schema_and_identity()
    validate_approval_source()
    validate_scope_and_expiry()
    validate_evidence_references()

if scanner_invalid or required_evidence_missing:
    gate = INCOMPLETE
else if invalid_or_expired_suppressions violate_policy:
    gate = BLOCK or NEEDS_REVIEW
else:
    evaluate_unsuppressed_findings_against_security_policy()
```

To work reliably, inventory must parse comments **per language syntax**, not just search raw text across every file. A `"nosemgrep"` string inside documentation or test strings is not necessarily an active suppression. Validators must also inspect other file/rule exclusions, not inline comments alone.

### 8.4. Sample Internal Policy Config

```yaml
schema_version: "suppression-policy-v1"
policy_id: "semgrep-suppression-governance"
inline:
  require_rule_specific_nosemgrep: true
  require_rationale: true
  require_owner: true
  require_finding_reference: true
  require_review_date: true
  forbid_bare_nosemgrep: true
scope:
  global_rule_disable_requires: "security-owner-approval"
  repository_wide_exclusion_requires: "security-and-service-owner"
expiry:
  expired_status: "EXPIRED_PENDING_REVIEW"
  auto_renew: false
accepted_risk:
  approval_source: "trusted-risk-workflow"
  require_expiry: true
  require_compensating_control: true
scan:
  invalid_analysis_status: "INCOMPLETE"
  preserve_raw_reports: true
```

This is an **illustrative organization-defined schema**, not native Semgrep config. Real parsers, schema validators, and policy tests must be built; writing a YAML file with these keys enforces nothing on its own.

### 8.5. Sequential CI Workflow Example

```yaml
# Pseudocode for a CI platform; script names are placeholders.
steps:
  - name: Capture source and scanner provenance
    run: ./ci/capture-sast-context.sh
  - name: Run Semgrep and preserve raw report
    run: ./ci/run-semgrep.sh
  - name: Inventory inline and config suppressions
    run: ./ci/inventory-suppressions.sh
  - name: Validate rationale, owner, scope and expiry
    run: ./ci/validate-suppressions.sh
  - name: Validate scan health and report completeness
    run: ./ci/validate-semgrep-run.sh
  - name: Evaluate findings and approved exceptions
    run: ./ci/evaluate-sast-policy.sh
  - name: Publish protected evidence and sanitized summary
    run: ./ci/publish-sast-evidence.sh
```

Script paths are placeholders. In real platforms, inventory/validator/publish steps should run via **always/finally** semantics so diagnostics are captured when scanners fail. Never use `continue-on-error` to flip failures into PASS. If the runner is killed, report `UNKNOWN`/`CANCELLED` or `INCOMPLETE` per control-plane status.

### 8.6. Governing Exclusion Edits

Every change to **.semgrepignore**, CLI excludes, or rule-specific path configs should be treated as a **coverage change**, not formatting:

- diff excluded files/modules before vs. after;
- require rationale by artifact type (generated/vendor/test);
- check whether affected modules hold security-critical code;
- assign owners and review deadlines for temporary exclusions;
- run verification checks to catch accidental dropping of source files;
- retain policy versions and approvals.

Never exclude an entire source, controllers, or security directory because one file has a false positive. One broad exclusion silences every rule across the most critical code.

## 9. Testing to Prove Suppression Does Not Hide New Findings

### 9.1. Suppressions Need Positive and Negative Controls

Suppose an internal rule misfires on a JDBC bind API call. Tests should include at least:

| Fixture | Purpose | Expectation |
| --- | --- | --- |
| Safe bind call with specific suppression | Verify local exception | Target finding suppressed per policy |
| Safe bind call without suppression | Assess whether rule has systematic FP | Outcome recorded to evaluate rule fix |
| Unsafe SQL concatenation without suppression | Prove rule still fires | Finding still appears |
| Another unsafe callsite in same file | Confirm suppression doesn't mute entire file | Second finding still appears |
| Safe callsite under different rule | Confirm only specified rule ID is suppressed | Other rules remain active |
| Location/line refactor | Confirm suppression doesn't drift off target | Validator/retest triggers review |

**Do not check only that the alert vanished.** Prove the scanner still flags a similar dangerous pattern at unsuppressed locations.

### 9.2. Safe and Unsafe SQL Fixture Example

The code below illustrates test logic, not production code:

```java
// Safe fixture: fixed SQL template, value bound.
String safeSql = "SELECT id FROM catalog WHERE item_id = ?";
jdbcTemplate.query(safeSql, rowMapper, itemId);

// Unsafe fixture: untrusted data concatenated into statement text.
String unsafeSql =
    "SELECT id FROM catalog WHERE item_id = '" + requestItemId + "'";
jdbcTemplate.query(unsafeSql, rowMapper);
```

If the rule falsely flags the safe fixture while catching the unsafe fixture, consider **narrow suppression on the safe callsite** while improving the rule. If commenting the safe fixture silences the unsafe fixture under the same rule, suppression scope is too wide or config is broken; do not roll out.

### 9.3. Testing Rule-Specific Suppression

Illustrative example with Java comments:

```java
// Only this hypothetical rule is targeted on the bind call line.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat

// Another rule or another dangerous callsite must still be evaluated.
String raw = "SELECT * FROM catalog WHERE name = '" + requestName + "'";
statement.executeQuery(raw);
```

Rule names are synthetic. When testing, compare raw reports against post-suppression outputs to confirm **only the exact rule ID, finding, and scope** were affected. When engine/rule versions change, repeat tests rather than assuming comments behave identically.

### 9.4. Unit Tests for the Registry Validator

Minimum test cases:

- valid entry with rationale, owner, evidence, and expiry;
- missing rule ID or rationale;
- owner no longer exists;
- expiry in the past;
- entry referencing a non-existent finding;
- entry targeting wrong repo/path;
- unapproved global exclusion;
- accepted risk missing approver or compensating control;
- false-positive suppression mislabeled as accepted risk;
- inline comment in source missing a registry entry;
- registry entry exists while inline comment was deleted;
- renewed exception overwriting prior audit event.

The validator must **fail closed on decisions** while still safely collecting logs and evidence. A registry parse failure must never turn into "zero suppressions."

### 9.5. Testing After Semgrep Upgrades

After changing engines or rulepacks:

1. Run the corpus without suppressions to see baseline rule behavior.
2. Run the corpus with suppressions to check comment semantics.
3. Run the validator to verify metadata/expiries.
4. Compare findings, rule IDs, sources/sinks, and fingerprints.
5. Confirm negative controls are unmasked.
6. Check coverage and parse/execution statuses.
7. Review newly orphaned suppressions or vanished findings.

A vanished finding may result from **a fix, rule edit, excluded module, or new suppression**. Only the first—backed by fix evidence—can become `VERIFIED_FIXED`.

## 10. Pull Request Review Workflow for Suppression Requests

### 10.1. Developer Workflow

1. Read the finding and rule ID; inspect source/sink.
2. Write or run a small test verifying semantics.
3. If a real weakness exists, fix code and add regression tests.
4. If the rule is flawed, propose a rule improvement with positive/negative fixtures.
5. If a local false positive, submit a suppression request **with rule ID and rationale**.
6. Attach owner, finding/evidence reference, and review date.
7. Await reviewer/approval per policy before merging.
8. Post-merge, confirm the CI validator passes and update the registry with an audit trail.

### 10.2. Reviewer Workflow

- Verify the raw finding came from the matching commit/ruleset.
- Check source→sink and framework/driver semantics.
- Verify the rationale is independently reproducible.
- Confirm suppression does not mask other findings or rules.
- Inspect test evidence and negative controls.
- Distinguish false positive from accepted risk.
- Verify owner, expiry, approval, and review triggers.
- Approve, reject, or request more evidence; log the decision event.

### 10.3. Pull Request Description Template

```markdown
## Suppression request

- Finding ID:
- Semgrep rule ID:
- Source commit / scanner version:
- File and location:
- Disposition: FALSE_POSITIVE / NOT_APPLICABLE / ACCEPTED_RISK
- Rationale:
- Source/sink and barrier evidence:
- Test references:
- Scope of suppression:
- Owner:
- Reviewer / approver:
- Expiry / next review date:
- Trigger-based review conditions:
- Related rule improvement issue:

## Validation

- [ ] Raw finding preserved
- [ ] Suppression targets only the intended rule/finding
- [ ] Similar unsafe fixture still triggers
- [ ] No unintended file/rule exclusions
- [ ] CI suppression validator passes
- [ ] Registry/audit event updated
```

Low-risk findings do not require paperwork as heavy as critical issues. Yet **minimum fields and review depth must match risk**, preventing templates from turning into rubber-stamp checkboxes without code inspection.

### 10.4. Concise Inline Comment Template

```java
// Rationale: SQL template is fixed; itemId is a JDBC bind value.
// Evidence: SEC-TEST-118; review: SEC-042.
// Owner: orders-api-team; review by: 2027-03-01.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat
```

Only the **nosemgrep** comment in scanner-recognized syntax acts as a suppression directive. The rationale/evidence/owner lines are human documentation; Semgrep does not automatically parse review dates or check issues. Enforce metadata using the registry/validator described above.

## 11. Scenarios Requiring Different Handling

### 11.1. Local False Positive

**Scenario:** A rule flags injection on a bind API call. Code review and integration tests confirm a fixed SQL template and parameter-bound value. Other callsites still need checking.

**Action:** Record the specific rule ID, rationale, test reference, owner, and review date; apply the smallest inline suppression if the rule is not yet updated. Also open a rule-improvement issue if the pattern repeats.

### 11.2. Accepted Risk: Real Flaw That Cannot Be Fixed Immediately

**Scenario:** Confirmed finding, yet a major migration cannot finish before release. The owner puts a temporary compensating control in place and authorized approvers grant a narrow waiver.

**Action:** Keep the finding in inventory; create a dedicated risk exception with impact, scope, approver, compensating control, expiry, and remediation ticket. The gate permits only bounded actions within the approved window. Never label it false positive and never delete the raw alert.

### 11.3. Not Applicable Due to Generated or Vendored Code

**Scenario:** A generated-code folder is regenerated from schemas; editing outputs directly is unsustainable. The team wants to exclude the entire folder.

**Action:** Verify generator provenance, update method, and whether **schemas/templates/source generators** can be scanned instead. If excluding is justified, narrow strictly to that directory, record coverage gaps and owners, and inspect diffs whenever the generator updates. Never exclude directories mixing handwritten code.

### 11.4. Duplicate Alerts

**Scenario:** Semgrep emits two findings on the same source/sink, and another rule flags the same root cause.

**Action:** Link raw alerts into one logical finding when hypothesis and impact match; preserve original rule IDs and raw reports. Never add a broad suppression wiping all rules when only one alert is duplicate. Reviewers verify whether callsites are independent.

### 11.5. Invalid Scanner Run

**Scenario:** Semgrep failed to load the ruleset or skipped a module.

**Action:** Record **ANALYSIS_INCOMPLETE/INVALID**, fix setup, and re-run. Never add suppressions to silence CI errors; never turn "no report" into "no findings."

### 11.6. Fixed Finding

**Scenario:** A developer switches an SQL query to bind parameters and Semgrep stops alerting.

**Action:** Initial state is `FIXED_PENDING_VERIFICATION`. Verify exact commit/ruleset, positive/negative tests, and related callsites; only with sufficient evidence transition to `VERIFIED_FIXED`. Old suppressions can then be removed while preserving audit history.

### 11.7. Expired Suppression

**Scenario:** A registry entry expires, the owner has not reviewed it, and the finding no longer appears due to recent code edits.

**Action:** Do not auto-renew. Reproduce on current code, verify the finding and scope; if the false positive still holds, issue a new renewal decision. If unclear, mark `NEEDS_REVIEW`; if the weakness resurfaced, revoke suppression and open remediation.

## 12. Anti-Patterns: Suppressions That Erode Security

| Anti-pattern | Why dangerous | Alternative |
| --- | --- | --- |
| Comment suppression without rule ID | Can mask multiple rules on the same line | Use rule-specific comments |
| Writing only "false positive" | No rationale for future re-review | Record hypothesis and evidence |
| Suppressing an entire file for one finding | Loses coverage for all rules/callsites in file | Suppress specific finding or fix rule |
| Excluding an entire source directory | Creates wide, hard-to-spot blind spots | Limit to generated/vendor paths |
| Labeling accepted risk as false positive | Hides ongoing real risk | Keep finding; use exception workflow |
| Missing owner/expiry | Exceptions live forever | Registry and review schedule |
| Auto-renewing on non-response | Turns ignoring into the default | Escalate; force review on expiry |
| Deleting raw reports when suppressing | Destroys evidence and history | Immutable raw reports; disposition separate |
| Checking only that alert vanished | Scanner may have lost coverage | Positive/negative controls |
| Using 0 ZAP alerts to refute SAST | DAST may lack auth or miss sink | Verify target/session/coverage |
| Adding suppressions to hide scanner errors | Hides `ANALYSIS_INCOMPLETE` | Fix pipeline and status |
| Copying suppressions onto new code | Context/barriers may differ | Re-review each callsite |
| Globally disabling a noisy rule | Drops detection across every repo | Tune rule, narrow scope, canary |
| Putting expiry in comments without a validator | Nobody enforces dates | Registry/CI policy enforcement |

### 12.1. Why Bare Comments Are Dangerous

Suppose one line holds two patterns caught by two distinct rules. A bare comment leaves reviewers unsure **which rule was exempted**, and future rules added later can be silently masked too. Specific rule IDs clarify intent, while still requiring semantic checks on the exact engine.

### 12.2. Why Broad Suppressions Build Technical Debt

A file-wide or global rule suppression slashes alert counts with zero code fixes. New code added to that file inherits the blind spot. This debt hides easily because dashboards show only remaining alerts.

To measure coverage, track an **exclusion/suppression inventory** alongside scanner outputs. A report counting alerts alone hides how many lines or modules were removed from assessment.

### 12.3. False Negatives Differ from Coverage Gaps

A **false negative** occurs when a verified weakness goes unreported even though the detector was expected to catch it within valid scope—e.g., a reviewer confirms untrusted input reaches SQL statement text, Semgrep scanned the exact file/rule with no suppression/exclusion, yet missed a wrapper.

A **coverage gap** occurs when there is no basis to say the detector tested the condition: module excluded, parser failed, rule unloaded, wrong commit, or DAST unauthenticated. Fix scope/setup and re-run rather than calling it a finding-level false negative before proving the flaw exists.

Suppressions prevent alerts from surfacing, yet never invoke "false negative" to excuse an approved suppression. Track **raw findings, suppression decisions, current scanner output, and code evidence** separately so you know whether an alert disappeared because the rule missed it or because policy intentionally exempted it.

### 12.4. Revoking and Rolling Back Suppressions

Revoke a suppression when:

- code paths shift or barriers no longer hold;
- a reviewer determines the hypothesis is actually a true positive;
- owner/evidence/approvals become invalid;
- an exception expires without renewal approval;
- the rule is fixed and no longer false-positives;
- the suppression masks another finding outside its original scope.

Process:

1. Log a `REVOKED`/`EXPIRED` event with actor, timestamp, and reason.
2. Remove the inline comment or narrow config exclusion after review.
3. Re-run Semgrep on the exact commit/ruleset; retain the raw report.
4. If the finding reappears, triage it as an open finding; do not assume it is a new-code regression.
5. Update dashboards/registries and notify the owner.
6. If rolling back a broken suppression change causing false blocks, roll back that exact entry/config while preserving audit history.

Never roll back by **disabling an entire rule or deleting history**. Restore approved inspection scope while retaining records of prior decisions.

## 13. Monitoring Suppression Quality

### 13.1. Recommended Metrics

| Metric | Suggested calculation | Purpose |
| --- | --- | --- |
| Active inline suppressions | Valid active suppressions by rule/repo | Track hidden surface |
| Bare/generic suppressions | Comments lacking rule ID per policy | Spot overly broad ignores |
| Unregistered suppressions | Comments lacking matching registry/evidence | Catch orphan entries |
| Expired suppressions | Overdue unreviewed entries | Escalation and cleanup |
| Suppression age | Time elapsed since creation | Prioritize review backlog |
| False-positive rate by rule | Evidence-backed FPs / decided findings for rule | Improve rules/models |
| Suppression revocation rate | Entries revoked post-review | Spot shifting rules/contexts |
| Reopened findings | Findings resurfacing or suppressions pulled for real risk | Audit prior decision quality |
| Coverage exclusions | Modules/files/rules omitted in configs | Expose blind spots |
| Review lead time | Days from due date to decision | Track ownership health |

Never set naive KPIs like "cut suppressions by 50%" without inspecting why. Suppressions may rise from **validly triaging noisy false positives** or from teams hiding bugs. Segment by disposition, scope, and evidence.

### 13.2. Minimum Dashboard

```text
Repository / Service
  Active false-positive suppressions
  Accepted-risk exceptions
  Not-applicable exclusions
  Unregistered inline comments
  Expired / review-due entries
  Global/rule-wide exclusions
  Suppressions by rule ID
  Owner and age
  Last validated commit / scanner version
  Evidence and approval references
```

Dashboards should link to **access-controlled raw reports**, registries, and decision events. Never put tokens, cookies, sensitive source snippets, or full HTTP bodies on broadly shared screens.

### 13.3. Risk-Based Escalation Thresholds

Policy examples:

- suppressions for critical/high rules require a security reviewer;
- accepted risks require an authorized approver and expiry;
- global/file-wide exclusions require coverage review;
- expired suppressions automatically shift to `EXPIRED_PENDING_REVIEW`;
- suppressions missing owners or evidence cannot be renewed;
- rules spiking in FP rate move to calibration/shadow mode while confirmed findings stay tracked.

These are **policy examples**, not universal hard limits. Tailor thresholds to repository count, data sensitivity, reviewer capacity, and audit needs.

## 14. End-to-End Scenario: Managing a Spring SQL Suppression

### 14.1. Context

A Spring Boot service exposes a report-preview endpoint. Semgrep uses an internal rule checking whether input reaches SQL query text. A finding triggers at a JDBC call:

```text
Rule: company.java.sql-query-concat
Finding: F-SEM-042
File: CatalogRepository.java
Location: line 58
Message: Untrusted data may influence SQL statement text
Commit: C_OLD
Scan status: VALID
```

The developer verifies the query template is fixed and values pass as bind arguments, yet the rule fails to recognize the internal wrapper's overload.

### 14.2. Do Not Suppress Immediately

The reviewer asks to:

- inspect the wrapper implementation and driver API;
- check every callsite using that wrapper;
- verify no concatenation occurs upstream of the call;
- add an integration test verifying the SQL template and bound values;
- create an unsafe fixture concatenating input into SQL text to confirm the rule still fires;
- run Semgrep on the exact commit/ruleset and archive raw output.

When that evidence confirms a false positive **at that exact callsite**, a rule-specific inline suppression is reasonable. If the wrapper is widespread and the rule misfires broadly, prioritize fixing the model/rule.

### 14.3. Creating a Narrow Suppression

Example:

```java
// Reviewed: fixed SQL template; itemId is passed as a bind value.
// Evidence: SEC-TEST-118; review SEC-042.
// Owner: catalog-api-team; review by: 2027-03-01.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat
```

Rule names and references are synthetic. Place inline comments per **the exact suppression position supported by your Semgrep version** and verify by re-running. The registry entry records finding, file/path, owner, reviewer, evidence, expiry, and triggers.

### 14.4. Verifying Dangerous Paths Remain Unmasked

In the same fixture, add a callsite intentionally concatenating input into statement text. Expected outcome:

```text
Safe bind call:
  targeted rule finding suppressed as reviewed

Unsafe concatenation:
  same rule still reports a finding

Other rules on the safe line:
  remain visible unless separately reviewed

Scan:
  source commit and ruleset match
  raw report preserved
  suppression inventory validated
```

If the unsafe callsite vanishes too, do not merge the suppression. Inspect comment scope, config exclusions, rule IDs, and report parsers. A finding vanishing because the file dropped out of the scan is a **coverage failure**, not successful suppression.

### 14.5. Re-Review After Framework Upgrades

Three months later, the team upgrades Spring/the JDBC wrapper. The registry job flags the suppression as due. The reviewer:

1. checks updated wrapper/driver signatures;
2. re-runs the golden corpus;
3. inspects current and newly added callsites;
4. checks whether the rulepack added a model or shifted semantics;
5. decides to revoke, renew, or replace with a rule fix;
6. logs a new event without overwriting prior decisions.

If the ruleset fixed the false positive, remove the suppression after confirming the updated rule still catches unsafe fixtures and stays silent on safe ones. If suppression remains necessary, attach fresh evidence and a new expiry—never renew just because a comment already sits in code.

## 15. Practice Exercises with Answers

All scenarios use synthetic code, accounts, and fixtures in a lab environment. Each answer identifies **disposition, scope, evidence, owner, and next steps**.

### Exercise 1 — JDBC Bind Call Flagged as SQL Injection

Semgrep triggers an internal rule on a JDBC API. Reviewers confirm a fixed SQL template and parameter-bound user input. Integration tests verify invocation; a similar unsafe fixture still triggers the rule.

**Answer:** Justified **FALSE_POSITIVE at the callsite**. Narrow rule-specific inline suppression is acceptable while the rule isn't updated; record rationale/evidence/owner/review date and re-test on the exact engine. Do not suppress the whole file.

### Exercise 2 — Developer Writes Only "false positive"

A PR adds a suppression comment with no rule ID, tests, or reviewer.

**Answer:** Request evidence and explicit scope. Bare comments can silence multiple rules. Status is **NEEDS_REVIEW**; reject merging a suppression just to turn CI green.

### Exercise 3 — Real SQL Concatenation Unfixable Before Release

Code review confirms input enters SQL text. The team wants to suppress so release isn't blocked; the service owner promises to fix later.

**Answer:** Not a false positive. Keep finding **CONFIRMED**; if policy permits waivers, create an **ACCEPTED_RISK** entry with approver, scope/build, impact, compensating control, remediation ticket, and expiry. Never use `nosemgrep` to erase evidence.

### Exercise 4 — ZAP Silent Because Session Expired

Semgrep reports SQL injection. ZAP shows 0 alerts, yet logs reveal protected requests redirected to login.

**Answer:** ZAP hit **AUTH_FAILURE/COVERAGE_INCOMPLETE**. Never use this to refute SAST. Verify source/sink and fix auth canaries for DAST if needed; suppression requires independent code evidence.

### Exercise 5 — Suppression Expired After Owner Left

The registry has an expired false-positive entry; its owner left the organization.

**Answer:** Transition to **EXPIRED_PENDING_REVIEW/UNOWNED**, assign a new owner and reviewer. Do not auto-renew. Reproduce the finding on current source/rules and re-evaluate the rationale.

### Exercise 6 — Excluding an Entire Folder Over One Generated File

One generated file triggers false positives; a developer ignores the entire source directory.

**Answer:** Scope is way too wide. Pinpoint the exact generated file and generator source; check if schemas/templates can be scanned instead. Narrow the exclusion, document coverage gap/owner, and test remaining handwritten files.

### Exercise 7 — Updated Rulepack Flags a New Callsite

After a ruleset upgrade, a finding appears at a new callsite; a developer wants to copy an old suppression because it is the "same rule."

**Answer:** Never copy blindly. Evaluate **hypothesis, source/sink, code path, and framework barriers** at the new callsite. Identical rule IDs do not guarantee identical context or evidence.

### Exercise 8 — Inline Suppression Exists After Registry Entry Was Deleted

Code holds a `nosemgrep` comment, yet no registry entry exists; the pipeline validates only the registry.

**Answer:** This is an **orphan inline suppression**. Cross-check source inventory and registry bidirectionally; demand evidence/owner or revoke the comment. Missing entries must not vanish from dashboards.

### Exercise 9 — Registry Entry Remains After Comment Was Removed

A developer deleted a suppression comment after the rule improved, yet the registry still reads `ACTIVE`.

**Answer:** The registry entry may be stale. Re-run scanner and validator to confirm the finding hasn't returned. If suppression is no longer needed, revoke the entry with an audit event; never keep active records indefinitely.

### Exercise 10 — One Comment Masks Two Rules

One code line triggers two rules. A bare suppression comment silences both.

**Answer:** Verify Semgrep's behavior and replace with a rule-specific suppression only for the finding proven false positive. Triage the second finding independently; if both are FPs, record separate decisions and evidence.

### Exercise 11 — Comment Has an Expiry Date That CI Never Checks

A developer writes "review by next quarter" beside a suppression, with no registry or validator.

**Answer:** That is only a human note, **not an enforced expiry**. Add a registry/CI check or tracked review schedule with an owner and audit; verify expiries actually block or move items to `NEEDS_REVIEW`.

### Exercise 12 — Repeated False Positives on a Shared Wrapper

One rule misfires across 40 callsites sharing a bind wrapper. The team plans 40 suppressions.

**Answer:** Inspect the rule/model and write positive/negative fixtures for the wrapper. Updating the rule is far more sustainable. If temporary suppressions are needed, keep narrow per-finding scopes with registry entries and deadlines rather than adding unreviewed bulk comments.

### Exercise 13 — Semgrep Fails to Parse a Module

After a runtime upgrade, Semgrep emits parser errors and skips a module. A developer adds an ignore so the job passes.

**Answer:** **ANALYSIS_INCOMPLETE**, not a false positive or accepted risk. Fix parser/runtime/config and re-run. Never use suppressions to hide scanner failures.

### Exercise 14 — Fixed Finding Still Masked by `nosemgrep`

A developer replaces SQL concatenation with parameter binding; the scanner reports nothing, yet `nosemgrep` stays in place.

**Answer:** Fix cannot be proven by the current scan because suppression may mask alerts. In a controlled lab/branch, test with the suppression removed or via equivalent fixtures, checking positive/negative controls. Then revoke the suppression with history and mark `VERIFIED_FIXED` once evidence is complete.

### Exercise 15 — Duplicate Findings from Two Rules

Semgrep triggers two rules on one helper; the reviewer sees one root cause, though each rule highlights a different angle.

**Answer:** Link into one logical finding while retaining raw references. Suppress only truly duplicate alerts per policy; if the second rule catches a distinct issue, triage separately. Never use a bare comment to wipe both.

### Exercise 16 — Owner Requests Renewal After Framework Upgrade

An SQL bind suppression reached expiry. The owner requests renewal, yet the project just switched ORMs/drivers without re-running integration tests.

**Answer:** Insufficient evidence to renew. Mark **NEEDS_REVIEW**, verify updated semantics and callsites, and run fixtures. Until complete, do not renew unconditionally; use temporary risk-exception policy if genuinely required.

### Exercise 17 — Accepted Risk Mislabeled as False Positive

A confirmed weak-crypto finding is accepted by the risk owner for 30 days. The registry marks `FALSE_POSITIVE` to keep it off dashboards.

**Answer:** Misclassified. Change to **ACCEPTED_RISK**, keeping the finding, approver, compensating control, remediation ticket, and expiry. Dashboards must continue showing the active risk.

### Exercise 18 — Suppression String Inside Documentation

A Markdown doc contains `"nosemgrep: rule-id"` as an instructional example. A custom inventory regex counts it as a real suppression.

**Answer:** The validator has a false positive. Use language-aware comment parsing on source files and exclude documentation/test strings per policy—never raw substring search across every file.

### Exercise 19 — Old Finding Disappears After Rule Update

After upgrading a Semgrep ruleset, a finding disappears without code edits; the module was still scanned.

**Answer:** Investigate **rule drift** and run golden fixtures. Never auto-mark `VERIFIED_FIXED`. If the new rule altered its hypothesis, update triage; if the flaw remains real yet the rule lost detection, consider another rule or compensating control.

### Exercise 20 — Designing a Suppression Workflow for a Repo

Pick a lab repository you are authorized to manage and fill out:

```text
Repository/service and owner:
Semgrep engine/ruleset/config versions:
Raw finding ID, rule ID, source/sink and commit:
Finding disposition and reviewer evidence:
Why code fix or rule correction is not the chosen immediate action:
Suppression scope and exact source location:
Inline syntax verified on the pinned engine:
Positive and negative fixtures:
Registry entry and audit reference:
Owner, reviewer/approver and expiry:
Trigger-based review conditions:
CI inventory/validator and failure behavior:
Global/file exclusions and coverage impact:
Dashboard metrics and escalation:
Next review and revocation criteria:
```

**Passing standard:** an independent reviewer can explain **which finding was suppressed, why, what evidence refuted the hypothesis, who is accountable, when it gets re-checked, and how a similar flaw at another callsite still gets detected**.

## 16. Pre-Approval Suppression Checklist

### Finding and Evidence

- [ ] Identified exact repository, source commit, Semgrep version, and ruleset?
- [ ] Captured rule ID, location, message, source/sink, and code flow where available?
- [ ] Verified framework/driver/wrapper semantics in the exact version?
- [ ] Checked related callsites and security boundaries?
- [ ] Have concrete false-positive or N/A evidence rather than opinion alone?
- [ ] Distinguished false positive from accepted risk, duplicate, not tested, and analysis incomplete?
- [ ] Preserved original raw reports and run metadata per policy?

### Suppression Scope

- [ ] Prioritized code fixes or rule corrections where appropriate?
- [ ] Suppression uses exact rule ID, position, and language comment syntax?
- [ ] Tested on the pinned engine/ruleset?
- [ ] Avoided bare comments or global ignores outside policy?
- [ ] Did not exclude an entire file/module over one false finding?
- [ ] Other rules on the same line and similar callsites remain verified?
- [ ] Reflected exclusions in the coverage inventory?

### Rationale and Ownership

- [ ] Rationale explains the specific hypothesis and refuting evidence?
- [ ] Evidence references are accessible and match the source revision?
- [ ] Has an owner and independent reviewer proportionate to risk?
- [ ] Includes expiry/review date and trigger-based review conditions?
- [ ] Accepted risks carry approver, impact, compensating control, and remediation ticket?
- [ ] Approvals originate from trusted workflows, not self-declared PR flags?
- [ ] Audit events log creation, renewal, revocation, and disposition changes?

### CI and Re-Validation

- [ ] Inventory captures both inline suppressions and config exclusions?
- [ ] Validator checks metadata, owner, scope, expiry, and approvals?
- [ ] Expired entries flag as review-due rather than auto-renewing?
- [ ] Registry and source are reconciled bidirectionally?
- [ ] Positive/negative fixtures prove suppressions do not mask new findings?
- [ ] Scanner failures/parse/extraction errors never get interpreted as zero findings?
- [ ] Semgrep/ruleset/framework upgrades trigger regressions and re-review?
- [ ] Raw reports remain unaltered during false-positive triage?
- [ ] Metrics track active, expired, unowned, global, and orphan suppressions?
- [ ] Procedures exist for overdue suppressions and departed owners?

## 17. Conclusion

**Managing justified alert suppressions and re-validating exceptions** is a core part of SAST quality, not dashboard housekeeping. With Semgrep, inline **nosemgrep** comments can handle verified local findings, provided they include **rule ID, exact placement, rationale, evidence, owner, and review date** per organizational policy. Metadata such as expiries and approvals are not enforced automatically by Semgrep; enforcing them requires registries, validators, and reliable CI workflows.

Most importantly, separate **false positive** from **accepted risk**, **not applicable**, **duplicate**, and **analysis incomplete**. False positives need evidence refuting the hypothesis; accepted risks remain conditionally approved real risks; non-applicability requires scope proof; duplicates link raw alerts; incomplete scans require fixing scan health. Never lump these behind one generic ignore label.

A disciplined process picks the **narrowest suppression scope**, keeps raw evidence, tests positive/negative controls to prove similar flaws still trigger, catches expired exceptions, and triggers re-reviews when code, frameworks, or rules evolve. When suppressions are governed with owners, deadlines, and audit trails, teams reduce false positives without sacrificing detection of new vulnerabilities, auditability, or continuous ruleset improvement.
