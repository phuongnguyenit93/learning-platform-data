# Migrating Tools While Preserving Critical Decision History

A team may need to replace a continuous inspection tool because the old analyzer no longer supports current languages, operational costs rise, accuracy drops, the platform becomes unmaintained, or development workflows shift. Switching to a new tool can improve bug detection and developer experience, yet it creates a governance risk: the history of findings, triage decisions, exceptions, baselines, quality profiles, and design rationales can be severed.

Merely installing a new tool and counting from zero loses track of why a rule was once disabled, which findings were verified as false positives, which risks were accepted, which gate thresholds were agreed upon, and which technical debt items were tracked. Post-migration reports then become incomparable to past history, while old decisions risk being repeated or accidentally reversed.

Responsible tool migration preserves both data and decision context. Within the scope of **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, this lesson guides planning migration, mapping rules and findings, retaining configuration decisions, running dual-analysis comparisons, executing controlled cutovers, and maintaining post-cutover traceability.

## 1. Learning Objectives

After this lesson, you can:

- Explain why changing tools requires preserving decision history, not just migrating config files.
- Inventory assets to migrate: rules, profiles, findings, suppressions, accepted risks, baselines, gates, and reports.
- Distinguish data that migrates directly from data requiring mapping or archival reference.
- Preserve finding identity and status across two systems.
- Compare metrics and results between old and new analyzers without creating false trends.
- Create decision records for migration choices and policy shifts.
- Design dual-run, cutover, and rollback phases.
- Retain historical reports, commit SHAs, tool versions, and approvals.
- Manage expiring exceptions and decisions post-migration.

## 2. Migration Is Changing a Decision System

A continuous inspection tool does more than emit findings. It participates in how teams define quality, classify risks, set thresholds, block merges, and track remediation. Thus, changing tools impacts:

- **Detection model:** source/AST, bytecode, compiler integration, data-flow, or architectural analysis.
- **Rule semantics:** trigger conditions, severities, confidence, rule IDs, and parameters.
- **Finding identity:** how the tool identifies an issue across scans.
- **Workflow:** execution timing, source scope, branch/PR metadata, and report publishing.
- **Quality gate:** pass/fail conditions, new-code baselines, and handling of missing reports.
- **Governance:** who owns profiles, approves suppressions, and accepts risks.
- **Measurement:** coverage, duplication, complexity, issue counts, and technical debt.
- **Audit:** what evidence explains a decision made in the past.

Migrating rulesets alone while ignoring these dimensions leaves the team with a new scanner lacking trustworthy governance history.

### Questions to Answer Before Migration

1. Why is the tool being replaced and what are the desired outcomes?
2. Which issue categories does the old tool currently inspect?
3. Which rules have equivalents in the new tool?
4. Which findings are open, fixed, false positives, or accepted risks?
5. Which decisions explain enabled/disabled rules, thresholds, and exclusions?
6. Which metrics must remain comparable over time?
7. To what extent can the new tool import/export historical data?
8. When does the new tool become authoritative and what is the rollback plan?

## 3. Asset Inventory Before Migration

Before configuring the new tool, build an inventory from the existing system. The inventory should capture owners, data sources, scope, and verification statuses.

| Asset | Details to inventory | Why preserve it |
|---|---|---|
| **Rules/profiles** | Rule ID, name, description, parameters, severity, enabled/disabled state. | Retain policy intent and avoid accidentally shifting quality standards. |
| **Findings/issues** | Stable ID if available, rule, path, location, status, first/last seen, owner. | Track remediation and avoid reopening resolved work. |
| **Suppressions/exceptions** | Scope, rationale, approver, review/expiry date. | Avoid losing already approved exception decisions. |
| **Accepted risks** | Risk description, impact, mitigation, approver, and expiration. | Risks still exist after changing tools. |
| **Quality gates** | Conditions, thresholds, new-code definitions, and override history. | Preserve meaning of merge/release conditions. |
| **Baselines** | Branch/version/analysis ID and how new code is identified. | Ensure trends and PR comparisons retain context. |
| **Historical reports** | Raw reports, summaries, analysis IDs, commit SHAs, and tool versions. | Provide evidence for past decisions. |
| **Decision records** | ADRs, issues, PRs, meeting decisions, or policy changes. | Explain why current configuration looks the way it does. |
| **Integrations** | IDEs, build plugins, CI actions, status checks, dashboards, and issue trackers. | Prevent broken feedback loops or lost links. |

### Assessing Legacy Data Quality

Do not migrate every record blindly without inspection. Some findings may be duplicates, lack locations, belong to deleted source files, or stem from obsolete analyzer versions. Classify data into:

- Verified data suitable for direct transfer.
- Data requiring mapping or normalization.
- Data to archive for lookup without importing into active issue lists.
- Corrupt or context-poor data requiring documented limitations.

Dropping faulty records needs logging and justification. Never silently omit hard-to-migrate issues merely to make the new tool's dashboard look cleaner.

## 4. Record Decisions, Not Just Final Configuration

A configuration file shows whether a rule is enabled or disabled, yet rarely explains why. Decision history must capture context, considered options, approvers, and review triggers.

Important decisions typically cover:

- Why an analyzer was selected or replaced.
- Why a rule was enabled, disabled, or given a specific threshold.
- Why a package was excluded.
- Why a finding was confirmed as a false positive or accepted risk.
- Why quality gates use current thresholds and baselines.
- Why a finding was deferred instead of fixed immediately.
- Why a specific mapping between old and new rules was chosen.
- Why result differences between two tools are accepted during transition.

### Minimum Content of a Decision Record

| Field | Meaning |
|---|---|
| **Decision ID** | Stable reference code. |
| **Date/status** | Decision date and status (proposed/accepted/superseded). |
| **Context** | Problem, constraints, and data driving the decision. |
| **Options** | Alternatives considered. |
| **Decision** | Adopted choice. |
| **Consequences** | Impacts, trade-offs, and limitations. |
| **Owner/approver** | Accountable individual and approver. |
| **Evidence links** | Related reports, PRs, issues, benchmarks, or docs. |
| **Review date/trigger** | When re-evaluation is required. |

Decision records do not need to be long for minor tweaks. However, decisions affecting policy, risk, comparability, or issue history need enough context for others to understand months later.

## 5. Mapping Rules Between Old and New Tools

Two tools rarely share an identical set of rules. Similar names or descriptions do not guarantee they check the same condition.

### Mapping Statuses

| Mapping status | Meaning | Handling |
|---|---|---|
| **Equivalent** | New rule shares near-equivalent goal and semantics after verification. | Can preserve policy, though sample testing is still required. |
| **Partial** | New rule covers only part of the old condition or has different scope. | Document explicitly what is covered vs. uncovered. |
| **Split** | One old rule maps to multiple new rules. | Map one-to-many and track each branch. |
| **Merged** | Multiple old rules consolidate into one new rule. | Keep list of source rules and how old statuses map. |
| **No equivalent** | No corresponding rule exists. | Keep archive/compensating controls or accept gap with an owner. |
| **New capability** | New tool detects additional problem classes. | Triage separately; do not assume regressions from recent code changes. |

### Illustrative Rule Mapping Table

| Old rule | New rule | Mapping | Notes |
|---|---|---|---|
| `OLD-JAVA-014` | `NEW-STYLE-021` | Equivalent after verification | Same naming goal; regex parameter needs tuning. |
| `OLD-SEC-008` | `NEW-SEC-101`, `NEW-SEC-102` | Split | Old rule split into source validation and data-flow sink. |
| `OLD-DESIGN-003` | — | No equivalent | Keep separate architecture test during transition. |
| — | `NEW-BUG-220` | New capability | New detector; establish separate baseline/triage. |

These IDs are illustrative only. Real mapping tables must rely on documentation and testing of both tools—never infer equivalence from rule names.

### Verifying Semantics with Code Samples

Select known samples:

- Code guaranteed to violate the rule.
- Similar-looking code that should not trigger alerts.
- Edge cases, frameworks, or internal APIs.
- Suppressed/accepted exception cases.
- Cases where the old rule produced false positives.

Run both analyzers on the exact same source revision, compare findings, and verify via review. Mark a mapping as `equivalent` only after confirming both intent and trigger conditions align closely.

## 6. Preserving Finding Identity and Status

Findings can be identified by rule ID, file path, line number, fingerprint, or internal issue ID. The new tool may generate completely different IDs. Relying solely on tool IDs breaks issue history into two disconnected chains.

### Creating a Migration Identity

Maintain an internal ID for findings or issues tracked across migration. Mapping records should retain:

- Legacy tool and legacy issue ID.
- New tool and new issue ID if present.
- Rule mapping and equivalence status.
- Repository, module, file path, and commit SHA.
- Finding fingerprint or normalized description.
- Pre- and post-migration statuses.
- Links to original reports and decision records.

Avoid using file path and line number as the sole identity since refactoring shifts line numbers. If the tool supports fingerprints or stable issue keys, save those alongside metadata.

### Mapping Statuses

| Old status | Candidate post-migration status | Condition |
|---|---|---|
| Open | Open / needs triage | Finding persists or awaits verification on the new tool. |
| Confirmed / true positive | Confirmed / mapped | Evidence shows the finding maps to the same issue. |
| Resolved | Resolved (historical) | Remediation evidence and scan verification exist at that revision. |
| False positive | False positive / reviewed exception | Retain old rationale and evidence; verify new rule shares semantics. |
| Accepted risk | Accepted risk | Retain approver, mitigation, scope, and expiry. |
| Won't fix/deferred | Deferred / accepted decision | Retain rationale, owner, and review trigger. |
| Suppressed | Suppressed / exception pending review | Do not auto-copy suppressions to new rules if semantics differ. |

### Do Not Auto-Close Issues When the New Tool Misses Them

A finding can vanish because:

- Code was fixed.
- The new rule lacks an equivalent detector.
- Source scope or exclusions differ.
- Parser/semantic resolution was incomplete.
- Finding fingerprints changed.
- The rule was disabled or filtered by severity.

Thus, "finding absent" does not automatically mean "remediated." Check mapping, report completeness, scope, and source diffs before updating statuses.

## 7. Migrating Suppressions and Accepted Risks

Suppressions are among the easiest elements to lose context on during migration. Suppression syntax differs across tools, and a valid exception in an old analyzer does not necessarily apply accurately to a new one.

### Before Migrating

- Export current suppressions/exceptions.
- Record rule ID, file/class/method scope, and rationale.
- Save approver, owner, creation date, and review/expiry date.
- Distinguish temporary suppressions from policy exceptions.
- Separate false positives from accepted risks.

### When Switching to the New Tool

- Map each suppression to a verified new rule.
- Do not bulk-copy annotations if semantics or scope differ.
- Create a tool-neutral exception record when direct representation is impossible.
- Preserve links to decision records and original findings.
- Run scans to verify suppressions take effect within the exact intended scope.
- Place unverified exceptions into a review queue.

Accepted risks must remain tracked even if the new tool no longer surfaces the finding. Risk is an organizational decision—not an attribute living only inside one scanner.

## 8. Keeping Quality Gates and Baselines Meaningful

A quality gate encodes policy deciding whether merges/releases proceed. Changing tools can alter how finding counts, severities, coverage, or duplication are computed. Never copy threshold numbers verbatim without verifying metric equivalence.

### Classifying Gate Conditions

- **Policy invariant:** requirements to preserve, such as zero new blocking vulnerabilities.
- **Tool-specific condition:** depends on how the tool defines metrics or severities.
- **Operational condition:** scanner must finish, reports must be complete and bound to the exact commit.
- **Legacy debt condition:** tracks existing debt without necessarily blocking every PR.

### Baseline Migration

Record the old baseline alongside commit, branch, analysis ID, and new-code definition. Then establish the corresponding baseline on the new tool. A dedicated migration milestone may be needed, provided you:

- Record the date and rationale.
- Retain old and new results on the exact same commit if possible.
- Explain which metrics are not directly comparable.
- Never reset history just to make dashboards look better.
- Maintain a reference chain or cross-walk table for long-term reporting.

If a metric's definition differs between tools, start a new series for the new metric and mark the cutover point clearly. Never stitch two series into one continuous trend when denominators or formulas are incompatible.

## 9. Retaining Metric and Report History

Historical reports are evidence of what a tool detected at a given point in time. Do not keep only final summaries if raw reports may be needed for investigation or auditing.

For each analysis, store or reference:

- Repository and commit SHA.
- Tool name, version, and plugin/language analyzer versions.
- Quality profile/ruleset revision and gate policy revision.
- Baseline, source scope, and exclusions.
- Raw report, summary, and analysis ID.
- Timestamp, CI run ID, and build environment.
- Finding counts by status/severity.
- Associated triage decisions, suppressions, and accepted risks.

### Legacy Archives vs. Active New Data

You do not necessarily need to import all legacy reports into the new issue tracker. Keep raw reports in an access-controlled archive while seeding the new tool only with open or actively tracked issues. However, active new issues need backlinks to legacy records so engineers understand history.

Index the archive by repository, commit, analysis ID, tool version, and date. Set retention per audit/security policies and assign a data owner.

## 10. Running Dual-Run Before Cutover

Dual-run is the period where both tools execute on the exact same source revision. It is the practical way to understand differences before retiring the old tool.

### Dual-Run Objectives

- Evaluate rule coverage and mappings.
- Compare finding counts, severities, and source locations.
- Identify potential false positives/false negatives.
- Compare runtime, memory, and stability.
- Verify reports, status checks, and quality gate integration.
- Validate history retention and issue mapping.

### How to Organize

1. Select representative repositories/modules.
2. Pin commit SHA and build environment.
3. Run old and new tools over the exact same source scope.
4. Save raw reports and provenance from both.
5. Normalize findings via rule mapping and finding identity.
6. Triage differences into groups: confirmed, false positive, unmatched, scope mismatch.
7. Measure performance and verify CI integration.
8. Record conclusions and cutover readiness criteria.

During dual-run, avoid letting both tools post duplicate blocking statuses or comments on PRs. Run the new tool in advisory/shadow mode while keeping the old tool as the authoritative gate until migration is approved.

### Dual-Run Comparison Table

| Dimension | Old tool | New tool | Conclusion to record |
|---|---|---|---|
| Rule coverage | Active rules/profile | Mapped rules/profile | Gaps, equivalents, and new capabilities. |
| Findings | Open/confirmed counts | New and mapped findings | Triaged differences. |
| Severity | Old severity model | New severity model | Mapping and exceptions. |
| Metrics | Coverage/duplication/complexity | New metrics | Comparable or start new series. |
| Performance | Runtime/resources | Runtime/resources | Meets operational budgets or not. |
| Gate | Old conditions | Simulated new conditions | Risk of altering merge decisions. |
| Reports | Format/archive | Format/archive | Completeness and traceability. |

## 11. Cutover Plan

Cutover is when the new tool becomes the authoritative source for one or more capabilities. Do not switch everything at once in large systems or across many repositories.

### Readiness Criteria

- Rule mapping reviewed and critical gaps assigned owners.
- Finding migration preserves verifiable identity and status.
- Suppressions/accepted risks preserved or linked to archives.
- New quality gate and baseline verified on representative commits.
- CI/IDE/report integrations working reliably.
- Operators trained on reading reports and handling errors.
- Rollback plan tested or verified executable.
- Stakeholders informed of changes and expected impacts.

### Phased Cutover

Cut over by repository, module, or check category:

1. Start with a pilot repository.
2. Migrate simpler source/style checks first if mapping is straightforward.
3. Migrate bug/security analyzers after dual-run and triage.
4. Migrate quality gates once metrics and policies are verified.
5. Expand to subsequent repository cohorts.
6. Retire the old tool after a stabilization period once archives/decision records are verified.

Never let two tools both have write authority over the same check name or issue identity without clear separation. Authoritative status must be unambiguous in every phase.

## 12. Rollback and Handling Migration Issues

Rollback may be required if the new tool is incompatible, slows pipelines excessively, emits wrong reports, or causes bad gate blocks due to mapping errors.

A rollback plan should specify:

- Last version and configuration of the old tool.
- Pre-migration rule/profile/gate revisions.
- How to restore status checks and CI integrations.
- How to retain reports and findings generated during dual-run.
- How to avoid duplicate issues when reverting.
- Who has authority to trigger rollback.
- Conditions and timeline to retry cutover.

Rollback does not mean deleting the new tool's results. Retain reports and triage records for root-cause analysis, and explicitly flag which tool is authoritative after rollback. If the old tool is end-of-life or poses security risks, keep rollback temporary with formal approval and a replacement schedule.

## 13. Post-Migration Configuration Governance

After cutover, establish a single authoritative configuration source to avoid drift across IDEs, local builds, CI, and servers.

Govern:

- Tool/plugin versions and compatibility matrix.
- Quality profiles/rulesets and revisions.
- Rule parameters, severities, and exclusions.
- New-code baselines and quality gate policies.
- Suppressions/accepted risks and expirations.
- Mappings from legacy rule/finding IDs.
- Decision records and change logs.
- CI integrations, required checks, and report retention.

### Configuration Change Process

1. Propose change with purpose and scope.
2. Assess impact on rule mappings, findings, and gates.
3. Test on a representative repository or golden corpus.
4. Review with tool owner and relevant codebase owners.
5. Log decision record and configuration version.
6. Roll out with notifications and monitoring.
7. Retain evidence and rollback options.

Avoid editing profiles directly on the server without saved exports or change records. If server-side config is required, schedule regular exports/snapshots and version them under governance.

## 14. Decision Record Template for Tool Migration

The template below can live in an ADR system or governance repository:

```markdown
# Decision: Migrate Java quality analysis platform

## Status
Accepted / <date>

## Context
- Current tool and limitations:
- Repositories/modules affected:
- Important existing policies and integrations:
- Historical records that must remain traceable:

## Options considered
- Keep current tool:
- Replace with candidate tool:
- Run both tools:

## Decision
- Selected tool and versions:
- Scope of first rollout:
- Authoritative tool during each phase:

## Migration mapping
- Rule mapping location:
- Finding identity mapping:
- Suppression/accepted-risk handling:
- Baseline and quality-gate strategy:

## Evidence
- Dual-run commits and reports:
- Performance comparison:
- Known gaps and false positives:

## Consequences and risks
- Behavior changes:
- Non-comparable metrics:
- Remaining risks:

## Ownership
- Tool owner:
- Repository owners:
- Approver:
- Review date / rollback trigger:
```

This template captures both the decision and its rationale. Populate fields with real migration data; never leave "known gaps" or "remaining risks" empty just to make a decision look tidy.

## 15. Finding Mapping Example

A tool-neutral mapping table helps preserve history:

```yaml
migration_record:
  migration_id: quality-tool-migration-2026
  repository: orders-service
  legacy:
    tool: legacy-analyzer
    issue_id: OLD-ISSUE-1842
    rule_id: OLD-JAVA-014
    status: accepted-risk
    commit_sha: 7a91c2d
  current:
    tool: new-analyzer
    issue_id: NEW-ISSUE-992
    rule_id: NEW-STYLE-021
    mapping: equivalent-validated
  decision:
    record_id: ADR-042
    owner: orders-team
    approver: quality-governance
    review_date: 2027-03-31
```

This is an illustrative schema, not a required format for any product. You can use an issue tracker, database, or migration manifest file; what matters is preserving bidirectional links and never losing legacy IDs.

## 16. Auditability and Traceability

Post-migration, readers should be able to trace the chain:

**Legacy finding → triage decision → rule mapping → new finding → remediation/accepted risk → verification report.**

Audit records should capture:

- Who exported/imported or mapped data.
- When mappings were created and which tool versions were used.
- Who confirmed equivalence, false positives, or accepted risks.
- Who modified profiles, thresholds, baselines, or exclusions.
- Gate overrides and rationales.
- Reports/commits used for verification.
- Cutover timestamps and authoritative tool designations.

Protect audit logs against unauthorized edits/deletions with appropriate retention. Keeping only the final mapping table is insufficient if no one can verify who made the decision or on what evidence.

## 17. Data Security During Migration

Exporting/importing reports can create extra copies of source snippets, vulnerability details, and internal metadata. You should:

- Export only necessary fields.
- Use approved transport channels and storage.
- Enforce access controls on archives and mapping files.
- Keep tokens, credentials, and customer data out of migration manifests.
- Verify new reports do not expose raw details unintendedly.
- Set retention on temporary exports and purge copies once no longer needed.
- Audit who downloads or imports sensitive data.

If the new tool is an external service, evaluate data-processing policies, storage regions, and access controls before uploading source code or raw reports.

## 18. Evaluating Migration Success

Migration does not succeed merely because the new scanner runs or the new dashboard shows fewer findings. Evaluate across multiple dimensions:

| Evaluation dimension | Question |
|---|---|
| **Coverage of controls** | Are critical risk classes and policies still being inspected? |
| **Finding continuity** | Did key issues preserve identity, status, and history? |
| **Decision continuity** | Can rule, gate, exclusion, and accepted-risk rationales be traced? |
| **Metric comparability** | Which metrics remain comparable; which require starting a new series? |
| **Operational reliability** | Are CI, IDEs, report uploads, and quality gates stable? |
| **Performance/cost** | How did runtime, memory, runner usage, and cost change? |
| **Developer experience** | Are findings clear, low-duplication, and actionable? |
| **Auditability** | Can past decisions and reports still be reconstructed? |

### Migration Exit Criteria

- All in-scope repositories migrated or assigned clear exception status.
- Rule gaps and new capabilities triaged.
- Key findings and accepted-risk records retain historical links.
- New quality gates approved and operating stably.
- Historical reports and decision records remain retrievable.
- Legacy tool retired on schedule, or kept in read-only archive mode with an explicit owner.
- Stakeholders know where to locate reports and how to triage findings post-migration.

## 19. End-to-End Example: Replacing a Static Analyzer in a Multi-Module System

An organization uses analyzer A across multiple Java repositories. Analyzer A is ending support for newer JDKs and falls short on data-flow analysis. The team selects analyzer B.

### Pre-Migration

- Export profiles, rules, parameters, and exclusions.
- Save the latest reports per repository with commit SHAs and versions.
- Export open findings, accepted risks, suppressions, and owners.
- Collect ADRs/PRs explaining critical thresholds and exceptions.
- Lock baselines and required check lists.

### Dual-Run

- Execute A and B on the same commits and source scope.
- Run B in shadow/advisory mode; keep A as the authoritative gate.
- Map rules as equivalent/partial/split/no-equivalent.
- Triage new/missing findings and compare report completeness.
- Measure runtime, memory, and false-positive rates.
- Build identity mappings for critical issues.

### Cutover

- Approve new profiles/gates and remaining gaps.
- Cut over repositories on schedule.
- Update required check names and dashboard links.
- Archive A reports and link them to B issues.
- Monitor failure rates and feedback during stabilization.

### Post-Cutover

- Analyzer B becomes authoritative.
- Analyzer A remains in read-only archive mode per retention policy.
- Accepted risks preserve owners and expirations.
- Non-comparable metrics start new trend series with migration annotations.
- Decisions and mappings are retained so future tool transitions do not start from scratch.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Migrating only config files. | Loses finding history, suppressions, and policy rationales. | Inventory data, decisions, and integrations too. |
| Assuming same-named rules are equivalent. | Silently alters detection semantics. | Map and verify using code samples. |
| Auto-closing findings absent in the new tool. | Risks can be missed due to differing scope/rules. | Verify source scope, mappings, and report completeness. |
| Copying all suppressions blindly to the new tool. | Exceptions become overly broad or semantically wrong. | Review each suppression and keep decision records. |
| Resetting baselines without saving history. | Loses ability to explain before/after trends. | Keep old baselines and log migration baselines separately. |
| Comparing metrics with differing definitions. | Creates false improvement or regression conclusions. | Flag non-comparable metrics and start a new series. |
| Letting both tools act as authoritative gates. | Duplicate statuses/comments or overwriting outcomes. | Designate one authoritative tool per phase. |
| Retiring the old tool before sufficient dual-run. | Detection gaps surface only after cutover. | Run shadow mode with clear readiness gates. |
| Not preserving raw original reports. | Cannot audit decisions or explain legacy findings. | Archive reports with provenance and access controls. |
| No rollback plan. | Hard to recover if the new tool breaks or mis-blocks. | Prepare prior versions/configs and dual-run data retention. |

## 21. Checklist for Migrating Tools While Preserving Decision History

### Inventory and Decision History

- [ ] Inventoried rules/profiles, findings, suppressions, accepted risks, and gates.
- [ ] Preserved historical reports with commit SHAs, analysis IDs, and tool versions.
- [ ] Collected decision records explaining key policies/exclusions.
- [ ] Classified and documented corrupt, duplicate, or context-poor legacy records.
- [ ] Assigned owners for inventory and migration mapping.

### Mapping and Comparison

- [ ] Rule mapping uses equivalent/partial/split/merged/no-equivalent statuses.
- [ ] Mappings verified against representative code samples.
- [ ] Finding identities preserve legacy IDs and link to new IDs.
- [ ] False positives, accepted risks, suppressions, and remediations distinguished.
- [ ] Non-comparable metrics/baselines explicitly documented.
- [ ] Dual-run uses identical commits and comparable provenance.

### Cutover and Operations

- [ ] Readiness criteria and authoritative tool defined for every phase.
- [ ] Quality gates, required checks, and report integrations verified.
- [ ] Rollback plan and approving owner ready.
- [ ] Historical reports and decision records remain retrievable.
- [ ] Users know where to inspect findings and triage post-migration.
- [ ] Legacy tool retired/archived per policy without deleting needed evidence.

### Long-Term Governance

- [ ] Tool/plugin versions and profiles have clear governing sources.
- [ ] Rule, threshold, baseline, and suppression changes are audited.
- [ ] Accepted risks retain owners, mitigations, and review dates.
- [ ] Migration mappings maintained as findings are resolved or transition states.
- [ ] Reporting distinguishes legacy data, new data, and non-comparable metrics.

Migrating tools while preserving critical decision history requires teams to protect both findings and the reasoning behind configurations. When inventories are built beforehand, rule/finding mappings are verified, suppressions and accepted risks retain context, both tools run in parallel on identical commits, and cutovers include rollback paths, teams adopt better tooling without losing organizational engineering memory. That history anchors future quality decisions in evidence instead of repeating settled debates.
