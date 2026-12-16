# Keeping Quality Policies Independent Enough to Swap Tools

Continuous inspection is often tied to a specific scanner, issue-management platform, and quality gate service. Tools can change due to licensing costs, language support, deployment models, integration needs, or security requirements. If rules, thresholds, exceptions, and review workflows are written directly inside one product's native configuration, switching tools becomes a full policy-migration project: the team must reinterpret hundreds of rules, rebuild baselines, and explain why before/after metrics diverge.

To swap tools while preserving quality intent, manage **quality policies as an independent asset**. A policy states what the organization wants to ensure, target scope, acceptance criteria, required evidence, and exception handling. Each scanner or CI platform relies on an integration layer that translates that policy into executable tool configuration and maps tool-specific outputs back into a canonical reporting model.

Tool independence does not mean every scanner produces identical outputs or that every rule translates automatically. Tools differ in detection models, metric formulas, and support levels. Good design clarifies what is equivalent, what is only approximate, and what lacks mapping—allowing the team to accept gaps consciously or add compensating controls.

## 1. Policy and Tool Serve Two Distinct Roles

Quality policies define objectives and requirements. Tools provide mechanisms to observe or enforce part of those requirements.

| Component | Question It Answers | Example |
| --- | --- | --- |
| Policy | What does the organization want to guarantee? | New code must not pass untrusted input into queries without proper controls. |
| Control | What criteria express the requirement? | Every relevant data path must apply validation or parameterization suited to the sink. |
| Rule | Which part of the control can the tool detect? | A dataflow rule targeting query APIs. |
| Quality profile | Which rules and parameters are active for a scope? | Java profile for production sources. |
| Quality gate | What conditions determine acceptance or blocking? | Zero new blocker findings; new-code coverage meets the agreed threshold. |
| Adapter/integration | How does policy translate to tool config and data? | Generates scanner configs, parses reports, and normalizes findings. |

If policy exists solely as a quality profile inside one server, the organization risks losing original intent when changing scanners. Rule names change, rules split or merge, and metric formulas differ. Store requirements at a higher abstraction level than product rule names or UI menus.

## 2. Layered Architecture to Reduce Coupling

A reference model has four layers:

~~~text
Canonical Quality Policy
  - goals, scope, acceptance levels
  - control IDs, metric definitions, gate conditions
  - exceptions, owners, expirations
              |
              v
       Mapping / Adapter Layer
  - maps controls to rules and parameters
  - maps scope, profiles, and gates
  - transforms reports and statuses
              |
       +------+------+
       |             |
       v             v
     Tool A        Tool B
    scanner       scanner
       |             |
       +------+------+
              |
              v
     Canonical Evidence Model
  - findings, metrics, coverage
  - revision, tool version, source IDs
  - statuses and detection limits
              |
              v
     Reporting and Gate Decisions
~~~

The canonical policy is where humans review and approve requirements. Adapters handle technical differences between tools. The canonical evidence model shields downstream reporting and workflows from needing to parse every proprietary report format.

You do not need to build a massive adapter framework on day one. With a single scanner, you can start with a structured policy document and a lightweight mapping file. What matters is preventing vendor configuration from becoming the sole record of policy intent.

### 2.1. What Belongs in the Policy Layer

- Quality goals or risks to control.
- Stable Control IDs independent of vendor rule IDs.
- Scope: languages, modules, production/test, new code, or full branches.
- Acceptance conditions, thresholds, and units of measurement.
- Severity, priority, or actions on violation.
- Minimum evidence to archive.
- Review workflows, owners, and approval authority.
- Handling of false positives, accepted risks, and expirations.
- Effective dates, versions, and policy approvers.

### 2.2. What Belongs in the Adapter

- Scanner name, version, and plugins.
- Tool-specific rule IDs and parameters.
- Configuration of source/test scopes and exclusions.
- Report upload or analysis polling logic.
- Parsing findings, metrics, statuses, and quality gates.
- Rules for translating severities or lifecycle states.
- Known limitations and compensating controls.

An adapter holds product-specific logic while linking every configuration setting back to a policy control ID. When swapping tools, the team replaces the adapter and mappings while retaining controls and policy decisions.

## 3. Designing Stable Control IDs

Scanner rule names make poor long-term requirement identifiers. A rule can change names or IDs across tool upgrades; one control may require multiple rules working together.

Assign dedicated IDs to each requirement, such as:

- `SEC-INPUT-001`: validate or sanitize untrusted data before reaching sensitive sinks.
- `REL-COVERAGE-001`: require coverage on new code per agreed definition.
- `MAINT-COMPLEXITY-001`: bound complexity per organizational metric and threshold.
- `CI-SCOPE-001`: ensure production sources and test sources are classified accurately.

IDs must remain stable across scanner or implementation swaps. If a control's intent changes substantially, increment its version or issue a new control ID under governance rules—never reuse an old ID for a different objective.

### 3.1. Control Specification Template

A control should include:

| Field | Purpose |
| --- | --- |
| Control ID | Stable identifier in the policy registry. |
| Name and objective | Clearly states what must be guaranteed. |
| Rationale | Why this control is required. |
| Scope | Modules, languages, production/test, branches, and code types. |
| Requirement | Vendor-neutral condition that must be met. |
| Measurement/evidence | Metric or evidence used for evaluation. |
| Acceptance criteria | Pass/fail thresholds or rules. |
| Enforcement | Warning, required review, or blocking quality gate. |
| Owner | Person/team accountable for the policy. |
| Exception process | How waivers are requested, approved, and reviewed. |
| Version/effective date | Version and activation date. |

Control descriptions must be clear enough for two independent engineers to interpret the exact same intent. Avoid vague statements like "code must be clean," "coverage must be good," or "no severe bugs" without defining measurement and scope.

## 4. Separating Policy from Scanner Configs Using Structured Data

Policies can live in version control as YAML, JSON, or another schema-backed format. The exact file format matters less than versioning, validation, and peer review.

Canonical policy example:

~~~yaml
policy:
  id: continuous-inspection
  version: 3
  effective_date: 2026-12-01

controls:
  - id: SEC-INPUT-001
    title: Control untrusted data at sinks
    scope:
      languages: [java]
      code: [production]
      branches: [pull-request, main]
    requirement:
      statement: >
        Untrusted data paths reaching sensitive sinks must apply
        controls appropriate to the usage context.
    enforcement:
      action: block-on-confirmed-high-risk
    evidence:
      required:
        - finding
        - rule-reference
        - revision
    owner: application-security

  - id: REL-COVERAGE-001
    title: Coverage of new code
    scope:
      code: [production-new-code]
    metric:
      name: line-coverage
      definition: covered-executable-lines / executable-lines
      unit: percent
    acceptance:
      operator: greater-than-or-equal
      value: 80
    owner: engineering-quality
~~~

This is an illustrative example. Production schemas must define data types, allowed values, required-field validation, and representation of complex conditions. Natural-language statements still require human review; never assume adapters can automatically infer exact rules from prose.

### 4.1. Policy Source of Truth

Establish one authoritative source for policy management—typically a version-controlled repository using pull request reviews. Policy edits should capture:

- Author and rationale.
- Review by domain owners.
- Diff showing changed controls or thresholds.
- Schema and mapping validation.
- Effective date.
- Rollout plan across pipelines.

If someone edits a threshold directly in the scanner UI without updating the policy repository, the two sources drift apart. Audit regularly to detect configuration drift between canonical policy and active tool setups.

### 4.2. Keep Vendor Details Out of Policy

Policies should not reference UI menu names, API endpoints, vendor config filenames, or product rule IDs as sole conditions. Those details belong in adapter mappings. Conversely, adapters must not invent business objectives or change thresholds without policy approval.

## 5. Mapping Controls to Tool Rules

One control may be enforced by one or more rules, and one rule may partially support multiple controls. Mappings are therefore not always one-to-one.

### 5.1. Mapping Statuses

Classify mapping fidelity explicitly:

| Status | Meaning | How to Interpret |
| --- | --- | --- |
| Exact | Rules and configs satisfy the control's primary condition. | Suitable as primary implementation once verified. |
| Partial | Detects only a subset of languages, frameworks, or paths. | Document limits and evaluate compensating controls. |
| Approximate | Related, yet differs in semantics or scope. | Do not treat results as equivalent; requires review. |
| No equivalent | Tool lacks matching rules or metrics. | Use an alternate control or log the gap. |
| Unsupported scope | Tool has the rule, yet lacks needed language, source, or branch support. | Do not mark the control satisfied. |
| Pending validation | Newly proposed mapping lacking verification evidence. | Do not enforce as mandatory blocker prior to verification. |

Never apply a generic "supported" checkmark across cases. Mapping records should cite tool/version, rule IDs, parameters, scope, status, and verification evidence.

### 5.2. Mapping Registry

Example:

~~~yaml
tool_mappings:
  - control_id: SEC-INPUT-001
    tool: scanner-a
    tool_version: "5.x"
    implementation:
      rules:
        - id: A-TAINT-17
          parameters:
            framework-model: approved-set
    coverage:
      status: partial
      limitations:
        - "Legacy module custom framework is not modeled."
      compensating_control:
        - "Manual review of sinks in legacy packages."

  - control_id: SEC-INPUT-001
    tool: scanner-b
    tool_version: "2.x"
    implementation:
      rules:
        - id: B-DATAFLOW-04
    coverage:
      status: pending-validation
~~~

This is a conceptual registry, not an official scanner format. Mappings must be verified against sample code with results archived. Re-check mappings upon tool upgrades because rule behavior and framework models evolve.

### 5.3. One Control May Require Multiple Rules

For instance, a secrets management policy may require:

- Rules detecting credential-shaped literals.
- Secret scanning across commit history or diffs.
- CI config checks preventing sensitive variables from printing to logs.
- Verification and rotation workflows when live secrets surface.

No single rule captures the entire control. Represent all required pieces and the aggregation rule determining control compliance.

## 6. Preserving Metric Semantics Across Tool Swaps

Metrics often create "false equivalence." Two tools may both report coverage or duplication while using different formulas, denominators, and source scopes.

### 6.1. Independent Metric Definitions

A canonical metric must specify:

- Name and purpose.
- Formula.
- Unit.
- Source/module/branch scope.
- Handling of generated code and exclusions.
- Denominator and missing-data rules.
- Sampling point and revision.
- Mapped tool-specific source metrics.

Examples:

| Canonical Metric | Definition to Preserve | Differences to Inspect |
| --- | --- | --- |
| Line coverage | Executed executable lines divided by total executable lines in scope. | How executable lines, generated sources, and filters are determined. |
| Branch coverage | Executed conditional branches divided by total counted branches. | How compilers/coverage engines model switches, exceptions, and expressions. |
| Duplication | Percentage of blocks or lines flagged as duplicate within scope. | Token/line thresholds, file types, block merging, and denominators. |
| Cyclomatic complexity | Number of independent paths per metric definition. | Counting of conditionals, switches, exceptions, and language constructs. |
| Cognitive complexity | Estimate of reading/comprehension difficulty per a specific method's rules. | Scoring increments, nesting penalties, and supported constructs. |

If Tool B lacks an equivalent cognitive complexity metric, do not substitute cyclomatic complexity under the same label. Display the alternative metric under its own name and note that the policy control is not directly measured.

### 6.2. Units and Denominators

80% coverage only has meaning when you know 80% of what. If one tool excludes generated sources from the denominator while another includes them, those percentages cannot be compared directly.

Similarly, duplication percentages shift when tools detect clones differently. When switching tools, preserve canonical definitions and assess whether the new metric aligns closely enough to continue trendlines. If not, mark a clear transition point on dashboards instead of stitching two incompatible series together.

### 6.3. Store Both Native and Normalized Metrics

Persist:

- `canonical_metric_id`: policy-defined metric identifier.
- `canonical_value`: normalized value if calculable.
- `native_metric_name`: scanner-reported metric name.
- `native_value`: raw reported value.
- `scope` and `denominator`.
- `tool_version` and `analysis_id`.
- `mapping_status` and limitation notes.

Keeping native values helps troubleshoot anomalous normalized numbers and enables recalculation if canonical definitions evolve.

## 7. Quality Gates Should Not Be Locked to One UI

A quality gate is a decision grounded in policy and evidence. Some organizations evaluate gates on the scanner server; others aggregate results from multiple sources inside CI. Either way, gate conditions need independent definitions and traceable outcomes.

### 7.1. Expressing Gates at the Policy Level

A gate definition may specify:

- Target scope: PR, main, release, or all branches.
- Mandatory controls.
- Metrics, formulas, thresholds, and new-code definitions.
- Which severities/priorities block merges or releases.
- Rules for untriaged findings.
- Rules for approved exceptions.
- Behavior when data is missing or scanners fail.

Never equate "scanner upload succeeded" with a passing gate. A gate resolves only when required evidence arrives and evaluation completes.

### 7.2. Gate in the Scanner or an Independent Evaluator?

| Implementation | Advantages | Risks / Limitations |
| --- | --- | --- |
| Scanner's native gate | Leverages native issue states, metrics, and built-in integrations. | Conditions may tie closely to vendor semantics and UI configuration. |
| Independent evaluator in CI | Aggregates multiple scanners and enforces shared policies. | Must normalize data, handle missing evidence, and maintain evaluator code. |
| Hybrid | Uses native gates for deep signals while evaluator checks cross-tool policies. | Must designate the authoritative final decision to avoid conflicting gates. |

An independent evaluator must fail closed on mandatory conditions whenever required evidence is missing or unverifiable. Never treat "zero findings in an empty report" as a pass.

### 7.3. Separate Policy Failures from Infrastructure Failures

Pipeline outputs should distinguish:

- Policy violation: evidence confirms quality criteria failed.
- Analysis incomplete: scanner analyzed partially or missed reports.
- Infrastructure failure: runner, network, or external service failed.
- Configuration error: invalid scope, profile, or mapping.
- Superseded/stale: results belong to an older revision.

Each state triggers different remediation actions. Grouping all of them as "quality fail" sends teams chasing the wrong root cause.

## 8. Normalizing Findings Without Losing Native Details

When changing scanners, finding IDs, severities, and statuses differ. A shared data model enables cross-tool reporting without erasing provenance.

A canonical finding record may contain:

~~~yaml
finding:
  canonical_id: CI-ISSUE-8842
  control_id: SEC-INPUT-001
  project: payment-service
  revision: commit-sha
  location:
    file: src/main/java/PaymentHandler.java
    symbol: PaymentHandler.submit
  classification:
    canonical_type: security
    severity: high
    priority: P1
    confidence: medium
  source:
    tool: scanner-a
    tool_version: 5.x
    native_rule_id: A-TAINT-17
    native_finding_id: A-ISSUE-42
  mapping:
    status: partial
    notes: "Custom framework path requires manual validation."
  lifecycle:
    status: open
    first_seen: 2026-12-01
    last_seen: 2026-12-13
~~~

This example illustrates structure only. `canonical_id` should not be derived naively from filename and line number because refactors break line stability. Combine source finding keys with rule, code context, and fingerprints; when changing scanners, matching old and new findings requires explicit rules and review.

### 8.1. Preserve Native Fields

Always retain the scanner's rule ID, tool name/version, issue ID, raw severity, location, and report reference. Canonical types and severities add a unified interpretation layer without overwriting raw records.

### 8.2. Do Not Force Incompatible Severities into One Number

One scanner uses Blocker/Critical/Major/Minor; another uses Critical/High/Medium/Low or CVSS scores for vulnerabilities. Mappings must explain translation rules and caveats. Never assume one tool's Critical equals another tool's Critical.

For security findings, retain original CVSS/vectors or advisory severities alongside exposure and exploitability context. Internal priority is a separate risk-assessment decision.

### 8.3. Unmapped Findings

If a new tool surfaces a finding lacking a canonical category, route it to an unmapped state or mapping queue. Never hide it from reports or force it into the nearest category if doing so alters policy decisions.

## 9. Exceptions and Suppressions Must Also Stay Independent

Exceptions frequently become locked inside a scanner's issue database or proprietary inline suppressions. During tool swaps, false positive and accepted risk decisions vanish if stored nowhere else.

Maintain an independent exception registry with fields such as:

- Exception ID and linked control/finding.
- Rationale, evidence, and scope.
- Decision type: false positive, accepted risk, or waiver.
- Owner and approver.
- Mitigations.
- Approval date, review date, and expiration date.
- Reopen conditions.
- Enforcement status across scanners/versions.

Adapters translate registry entries into tool-supported suppressions or issue states. Yet the authoritative decision lives in the registry and is audited during migrations.

### 9.1. Never Port Suppressions Blindly

Suppressions anchored by line number, file glob, or rule ID carry varying semantics across tools. When migrating:

1. Cross-check the finding and code context.
2. Confirm the exception still holds for current code.
3. Translate to the target tool's equivalent mechanism if available.
4. Preserve owner, approver, and expiration.
5. Verify the migrated suppression does not widen scope unintentionally.

When no equivalent exists, track the exception in the registry and enforce via a dedicated check or review step. Never ignore a finding simply because the new tool cannot represent old statuses.

## 10. Keep Scope and Pipeline Policies Vendor-Neutral

An independent policy must define what gets analyzed; otherwise, different scanners evaluate different subsets of code.

Policy should specify:

- Languages and runtime/compiler versions.
- Production sources, test sources, and generated sources.
- Which generated code still requires analysis.
- Whether vendor/third-party sources are in scope.
- Branch, PR, main, and release scopes.
- Required binary/source mappings and coverage reports.
- Permitted exclusions and approval workflows.
- Scan success conditions and report freshness.

Adapters translate these rules into source roots, test roots, binaries, report paths, and exclusion patterns for each scanner. After configuring, inspect analyzed file counts and excluded file lists to verify mappings took effect.

Never widen exclusion patterns solely to make two tools report similar finding counts. Preserve policy scope; explain diverging results using evidence.

## 11. Governing Policy as Code

Policies are assets requiring lifecycle management just like source code.

### 11.1. Change Process

~~~text
Propose control or threshold update
              |
              v
Review by domain owner
              |
              v
Validate schema and policy rules
              |
              v
Verify mappings against active scanners
              |
              v
Run fixture / conformance tests
              |
              v
Approve and set effective date
              |
              v
Deploy adapters / configurations
              |
              v
Monitor drift and production outcomes
~~~

### 11.2. Versioning

Version independently:

- Policy version.
- Control version when requirements change.
- Adapter version.
- Scanner/analyzer version.
- Mapping registry version.
- Quality gate version.

Each analysis must record the exact version bundle used. When findings or metrics shift, teams can trace whether the cause came from code, policy, adapter, or scanner.

### 11.3. Separation of Responsibilities

Policy owners decide objectives and thresholds. Tool/platform owners manage adapters, runners, and integrations. Module owners resolve findings in their domain. Security or risk owners approve exceptions per policy. Separating roles prevents technical config changes from silently weakening quality standards.

### 11.4. Detecting Configuration Drift

Periodically reconcile canonical policy against live tool configurations:

- Do all mandatory controls have active mappings?
- Were rules disabled or parameters modified directly on the server?
- Have profiles/gates drifted from approved versions?
- Have source scopes or exclusions widened?
- Are expired exceptions still active?
- Did a scanner upgrade break mappings?

Drift checks should generate actionable reports assigned to owners rather than silent logs.

## 12. Testing Policies and Adapters

Do not verify adapters merely by inspecting generated configuration files. Test actual execution behavior on representative fixtures.

### 12.1. Per-Control Fixtures

Each control can include:

- Positive case: clear violation that must trigger.
- Negative case: safe code that must stay silent.
- Boundary case: code sitting right at rule or threshold edges.
- Framework case: project-specific APIs or frameworks.
- Scope case: production, test, and generated file classifications.
- Exception case: conditionally exempted findings handled accurately.

Evaluate each tool's output against policy-expected behavior rather than matching rule names alone.

### 12.2. Conformance Tests

Conformance tests verify adapters honor the shared contract:

1. Load a valid policy version.
2. Generate or validate tool configurations.
3. Run the scanner against fixtures.
4. Parse reports and normalize outputs.
5. Verify findings link to the right controls.
6. Verify metrics, scopes, revisions, and tool versions.
7. Evaluate gates against expected outcomes.
8. Explicitly flag unsupported or partial controls.

Whenever upgrading a scanner or adapter, run conformance tests before promoting changes to required pipelines.

### 12.3. Report Schema Contracts

Data normalization needs schema contracts ensuring critical fields never drop—such as project, revision, analysis ID, tool version, source rule ID, canonical control ID, native severity, normalized severity, location, status, metric scope, and mapping status.

When a scanner omits a field, the adapter should explicitly record missing/unknown and surface the limitation rather than fabricating defaults.

## 13. Controlled Scanner Migration Process

Replacing a tool changes how policy is observed and enforced. Plan a migration phase backed by comparative evidence.

### Step 1: Inventory Current Policy

Catalog controls, rules, profiles, gates, metrics, source scopes, exclusions, exceptions, and integrations. Record owners, goals, and mandatory status for each control.

### Step 2: Separate Intent from Vendor Config

Rewrite each requirement at the policy level. Instead of "enable rule A-123," describe the behavior to prevent, scope, required evidence, and gate conditions.

### Step 3: Map the New Tool

For each control, record corresponding rules/metrics, parameters, tool version, scope, mapping status, and gaps. Identify compensating controls for unsupported items.

### Step 4: Dual-Run

Run old and new scanners on the exact same revision, build, test evidence, and source scope where feasible. Record analysis IDs and versions for comparison.

### Step 5: Analyze Discrepancies

Categorize differences:

- Findings reported only by the old tool.
- Findings reported only by the new tool.
- Matching findings with differing severities/types.
- Metric shifts due to formulas or denominators.
- Controls unsupported by the new tool.
- Non-equivalent scopes or configurations.

Never assume a new tool is better because it reports fewer findings. Check false negatives, false positives, and control coverage.

### Step 6: Tune Adapters and Policies if Needed

Adjust mappings or add compensating controls/evidence. Modify policies only when business goals or risk tolerances genuinely warrant change with owner approval—never lower policy standards merely to match a new tool's capabilities.

### Step 7: Phased Cutover

Start with parallel reporting, then promote the new tool to primary signal on selected modules or repositories. Monitor pipeline failures, data completeness, finding quality, and developer feedback before expanding.

### Step 8: Switch Gates and Archive History

Once mappings meet criteria, cut required gates over to the new source on an effective date. Archive legacy reports, policy versions, mappings, and baselines to preserve traceability.

### Step 9: Retire the Old Tool

Decommission the legacy tool only when mandatory controls have accepted enforcement, exceptions are migrated, historical reports are archived, and new operations run stably.

## 14. Dual-Run and Result Comparison

Running two tools in parallel validates replaceability, provided inputs are tightly controlled.

### 14.1. Comparison Conditions

- Identical commit SHA and branch.
- Identical source/test scopes, or documented differences.
- Identical build artifacts and coverage evidence where metrics depend on them.
- Identical policy version and control definitions.
- Distinct logging of tool, adapter, and mapping versions.
- Identical baseline when comparisons involve new code.

### 14.2. Compare by Control, Not Total Finding Counts

A migration table should look like:

| Control | Old Tool | New Tool | Conclusion |
| --- | --- | --- | --- |
| SEC-INPUT-001 | Exact, catches positive fixture | Partial, misses custom framework | Add model or compensating control. |
| REL-COVERAGE-001 | 82%, denominator A | 79%, denominator B | Cannot compare directly; align scope and formula. |
| MAINT-COMPLEXITY-001 | Cognitive metric available | Cyclomatic only | Non-equivalent; keep metrics distinct or add tool. |

Figures above are illustrative only. Base conclusions on actual fixtures, reports, and metric definitions.

### 14.3. Migration Acceptance Criteria

Before switching gates, confirm:

- Every mandatory control has a verified mapping or approved gap.
- No critical source scope was lost.
- Positive/negative fixtures yield expected outcomes.
- Key metrics have clear definitions and denominators.
- Findings trace back to tools, rules, and revisions.
- Exceptions and suppressions migrated safely.
- Pipelines handle missing reports, timeouts, and scanner failures.
- Owners know how to triage in the new tool.
- Rollback paths and cutover timestamps are documented.

## 15. Handling Feature Gaps Across Tools

Not every control maps one-to-one. When capabilities are missing, options include:

1. Use the closest rule marked `partial`/`approximate` with documented limitations.
2. Combine multiple scanners or add a specialized check step.
3. Add targeted tests, manual reviews, or operational controls to cover gaps.
4. Retain a specialized tool for controls the primary platform misses.
5. Propose updating the policy if an objective is obsolete, backed by risk assessment and approval.

Avoid:

- Labeling an unrelated rule as an exact mapping.
- Deleting a control simply because the new tool lacks support.
- Lowering thresholds just to pass gates.
- Treating empty reports as proof of zero defects.
- Hiding coverage gaps from dashboards.

### 15.1. Lowest Common Denominator Trap

Stripping policy down to only what every tool supports sacrifices critical controls that a specialized scanner once enforced. Vendor independence does not mean impoverishing policies to the lowest common denominator.

Keep requirements grounded in risk and real objectives. Mark unsupported capabilities as explicit gaps paired with compensating controls or formal risk acceptance.

### 15.2. Native Capabilities Have Distinct Value

A scanner may excel at framework- or language-specific rules. Retain such native capabilities as adapter extensions so long as they link to policy and remain versioned. Do not discard valuable checks solely to appear vendor-neutral.

## 16. Example: Swapping Scanners While Keeping Coverage Rules

Policy requires production new-code line coverage of at least 80%. Tool A and Tool B both emit XML reports, yet differ in how executable lines and generated sources are counted.

Process:

1. Define canonical metric `line-coverage-new-code` with formula and source scope.
2. Specify production sources, test sources, and generated production sources explicitly.
3. Configure Tool A and Tool B adapters to align scopes wherever possible.
4. Run the exact same test suite on the same commit.
5. Compare denominators, covered lines, and exclusion lists.
6. Where formulas differ, quantify variance and mark mapping `partial`.
7. Cut over the gate only once the new metric is accepted or transition rules are approved.

If Tool B reports 76% while Tool A reported 82%, do not conclude code coverage dropped by 6 points when denominators differ. Inspect executable line counts and covered lines first.

## 17. Example: Swapping Scanners While Keeping Security Rules

Policy prohibits untrusted input from reaching SQL sinks without parameterization or suitable safeguards. Tool A models the current framework's taint flows; Tool B only includes rules for standard APIs.

Tool B's mapping is marked `partial` because it misses custom repository abstractions. The team can:

- Author custom models or rules if supported by Tool B.
- Add fixtures covering the custom abstraction.
- Apply targeted security reviews or tests to unmodeled call paths.
- Retain a specialized tool if the control is high-risk without reliable compensating controls.

Never mark the control `exact` merely because Tool B reports zero findings on the repository. Zero alerts does not guarantee all data paths were analyzed.

## 18. Common Mistakes

**Using quality profiles as the sole policy:** profiles store product-specific rules and settings without capturing full organizational intent and workflows. Keep controls in an independent policy registry.

**Swapping only rule IDs in config files:** similarly named rules often differ in logic and scope. Verify semantics using fixtures.

**Forcing disparate metrics under identical names:** coverage, duplication, and complexity formulas vary. Preserve definitions, denominators, and native values.

**Settling for the lowest common denominator:** drops valuable controls. Anchor policies to risk and manage gaps explicitly.

**Overwriting native finding data:** destroys traceability. Persist both canonical and source fields.

**Migrating suppressions without review:** legacy exceptions may be overly broad or outdated. Reconcile finding identity, scope, and expiration.

**Scattering gate logic across pipelines:** thresholds and error handling drift apart. Manage gate conditions as policy and monitor drift.

**Swapping scanners without parallel runs:** hides lost findings or shifted metrics. Dual-run on identical revisions and evidence.

**Assuming fewer findings means a better tool:** may reflect narrow scope or weak rules. Test positive/negative fixtures and control mappings.

**Omitting versions:** breaks historical explainability. Attach policy, adapter, scanner, profile, and mapping versions to every analysis.

**Leaving gaps ownerless:** unsupported controls sit unaddressed. Assign owners, deadlines, and compensating controls.

## 19. Checklist for Tool-Independent Quality Policies

- [ ] Established a version-controlled policy source of truth.
- [ ] Assigned stable control IDs to key requirements instead of vendor rule IDs.
- [ ] Documented objectives, rationale, scope, acceptance criteria, and evidence per control.
- [ ] Decoupled policy from adapters, scanner configs, and API specifics.
- [ ] Recorded tool/version, rule IDs, parameters, scope, and exact/partial/approximate/no-equivalent status per mapping.
- [ ] Avoided marking controls satisfied prior to mapping verification.
- [ ] Defined metrics with formulas, units, denominators, scopes, and exclusion rules.
- [ ] Retained native findings/metrics alongside canonical fields for traceability.
- [ ] Separated severity, priority, and risk.
- [ ] Defined quality gates independently with explicit missing-evidence rules.
- [ ] Maintained an exception registry tracking owners, approvers, mitigations, review dates, and expirations.
- [ ] Specified source and branch scopes within policy.
- [ ] Built adapter conformance tests with positive/negative/boundary fixtures.
- [ ] Versioned policies, controls, adapters, mappings, scanners, and profiles.
- [ ] Audited for configuration drift between canonical policy and live tools.
- [ ] Executed migration dual-runs on identical revisions and evidence where possible.
- [ ] Classified discrepancies by control, finding, metric, and scope.
- [ ] Assigned owners and compensating controls or formal approvals to gaps.
- [ ] Defined acceptance criteria, rollback paths, and decommissioning plans for legacy tools.

Keeping quality policies independent of tools lets organizations swap scanners without losing control intent, decision history, or remediation accountability. Policies define what must be assured; adapters translate policies into tool execution; canonical evidence models enable consistent comparison and reporting. When mappings, metrics, exceptions, and gaps all carry versions and owners, switching tools becomes a verifiable engineering change rather than rewriting policy from scratch.
