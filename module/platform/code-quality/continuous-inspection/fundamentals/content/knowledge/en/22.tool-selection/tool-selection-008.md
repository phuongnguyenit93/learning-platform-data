# Evaluating Report Import, Exception Management, and Data Export Capabilities

When selecting a continuous inspection tool, teams often look first at rule counts, defect detection capabilities, and dashboards. Yet a tool is truly effective only when it fits into existing workflows: importing reports from builds and tests, managing exceptions in a controlled manner, and exporting rich enough data for CI, code reviews, dashboards, and work-tracking systems.

These three capabilities must be evaluated together. Report import determines whether the tool can ingest evidence from your current scanners and test frameworks. Exception management determines how unresolved findings, false positives, or accepted risks are handled. Data export determines whether the organization can maintain traceability, integrate external tools, and switch platforms in the future.

Never rely solely on advertised format lists. Verify via a proof of concept (PoC) using real reports, findings across multiple states, multi-module data, and error conditions. A tool might ingest SARIF files yet drop fingerprints; allow suppressing findings without recording approvers; or expose an export API missing pagination, history, and commit metadata. Such limitations appear only when testing the end-to-end flow.

## 1. Three Capabilities to Evaluate

| Capability | Core Question | Desired Outcome |
|---|---|---|
| Report import | Can the tool read the format and semantics of existing reports? | Findings, locations, severities, metrics, and metadata import accurately without losing critical fields |
| Exception management | Does the tool govern risk acceptance or finding suppression? | Exceptions carry rationale, scope, owner, approval, expiration, and audit history |
| Data export | Can data be extracted for integration, analysis, or migration? | Complete data with stable schemas, provenance, APIs or standard formats, and incremental export support |

These three capabilities are interdependent. For instance, findings imported from SARIF must retain rule IDs and fingerprints to manage lifecycle states; exceptions applied to findings must appear in exports; exported data must identify which scanner and report produced each finding. During evaluation, trace the entire data path from creation to export.

## 2. Identify Existing Report Sources in the Organization

Before comparing products, inventory existing data sources and their consumers. This prevents picking a tool compatible with one scanner while overlooking other critical feeds.

| Source | Typical Data | Common Formats or Interfaces |
|---|---|---|
| Static analysis | Rules, findings, severities, locations, fingerprints | SARIF, scanner-specific JSON/XML, APIs |
| Lint/style tools | Rule violations, files, lines, messages | SARIF, Checkstyle XML, JSON, or text |
| Unit/integration tests | Test cases, pass/fail, durations, failures | JUnit XML, TestNG XML, or custom formats |
| Coverage | Line, branch, function, package/module counters | JaCoCo XML, LCOV, Cobertura XML |
| Dependency/security scans | Packages, versions, advisories, severities, reachability | SARIF, CycloneDX, SPDX, custom JSON, or APIs |
| Build/CI | Commits, branches, jobs, artifacts, statuses, durations | CI APIs, webhooks, artifact metadata |
| Issue/work tracking | Owners, statuses, priorities, due dates, resolutions | REST/GraphQL APIs, webhooks, CSV |

Not every report must enter a single platform. Test execution can live in the CI provider, coverage in the code quality platform, and SBOMs in a security platform. What matters is defining the authoritative system of record for each data type and linking results via repository, commit, branch, artifact digest, or inspection run ID.

### Map Data Flows Before Evaluating

For each source, record:

- Report-generating tool and version.
- Format, schema version, and artifact location.
- Generation frequency and typical/maximum file size.
- Metadata identifying repository, commit, branch, module, and run.
- Consumers needing to read or process the data.
- Data requiring long-term retention and retention durations.
- Downstream systems receiving data after import or export.

This map establishes mandatory PoC requirements. For example, if PR annotations are essential, importing SARIF without accurately mapping source URIs and commits fails the requirement.

## 3. Evaluating Report Import Capabilities

### Verify Formats and Schemas

Do not merely ask a vendor "do you support SARIF?" Verify exact versions and supported fields:

- SARIF 2.1.0 or another version?
- Does it read `tool.driver`, rule metadata, results, messages, levels, and locations?
- Does it preserve `partialFingerprints`, `baselineState`, `relatedLocations`, and `codeFlows`?
- Does it support `fixes`, `suppressions`, or custom properties?
- Does it accept multiple `runs` or multiple files from distinct scanners?
- Does it support JaCoCo XML, LCOV, Cobertura, JUnit XML, or other formats in use?
- Are there limits on file size, result count, run count, or processing time?

Some consumers ingest only a subset of SARIF. That may be acceptable if omitted fields do not break requirements, provided you know which fields drop and their impact. For instance, dropping fingerprints can cause findings to recreate or duplicate on every scan.

### Verify Semantics, Not Just Parsing

A report may parse cleanly while being misinterpreted. The PoC should verify:

- Are rule IDs and tool names preserved?
- How are severities mapped, and is the native severity retained?
- Do source paths and line regions point to exact files/commits?
- Are findings classified as new/unchanged/updated/absent against baselines?
- Do fingerprints recognize the same finding across multiple runs?
- Are findings from multiple scanners accidentally merged or double-counted?
- How are empty reports, missing fields, or scanner errors represented?
- Does it distinguish "zero findings" from "failed to import report"?

If a report is missing or fails import, status must reflect `Error`, `Unknown`, or `Not evaluated` per policy. Never interpret an unreadable report as a clean scan.

### Mapping and Data Normalization

Scanners use differing severity scales, rule IDs, and states. Tools must offer configurable, traceable mapping:

| Source Field | Mapping Questions |
|---|---|
| Rule ID | Is the native ID preserved? If remapped, is there a lookup table? |
| Severity | How does it map to internal scales, and is the raw value retained? |
| Location | Are relative paths anchored to repository root or module root? |
| Fingerprint | Does it retain scanner fingerprints or compute new ones? |
| Baseline | Which commit, branch, date, or snapshot defines new issues? |
| Status | By what rules are fixed/accepted/false positive states synchronized? |
| Ownership | Can modules/paths map to teams or code owners? |

Do not normalize to the point of erasing source data. Preserving both native and mapped values aids troubleshooting when policies change or platforms migrate.

## 4. Testing Imports in Realistic Conditions

A thorough import PoC uses representative reports rather than small vendor-prepared samples. The test set should include:

- Findings with line locations and findings with file-only locations.
- Multiple rules, severities, and tool versions.
- Overlapping findings across two scanners and findings with stable fingerprints.
- New, unchanged, resolved, and updated findings.
- Source files with spaces or Unicode characters in paths if present in repositories.
- Multi-module reports or reports with multiple `runs`.
- Large reports approaching production scale.
- Malformed schemas, empty files, and truncated reports.

After importing, reconcile counts and a sample of findings against raw reports. Do not check totals alone; inspect individual findings to verify rule, severity, path, line, message, fingerprint, and commit.

### Import Outcomes to Record

| Outcome | Meaning |
|---|---|
| Imported exactly | Required fields import and render accurately |
| Imported with loss | Import succeeds, though certain fields drop or map incompletely |
| Rejected | Unsupported file/schema/version or invalid data |
| Partially imported | Part of the report imports while the rest hits errors or limits |
| Accepted but unmapped | File is accepted, yet paths, commits, or findings fail to link properly |

`Imported with loss`, `Partially imported`, and `Accepted but unmapped` must be surfaced explicitly. Never equate them with complete imports.

## 5. Exception Management: Distinguishing Suppression, False Positives, and Accepted Risk

In practice, not every finding gets fixed immediately. Some rules do not apply, detectors misfire, fixes cannot ship yet, or risks are temporarily accepted. Tools must support these decisions while preserving history and accountability.

Distinguish the following concepts:

| Decision | Meaning | Required Evidence |
|---|---|---|
| False positive | Finding does not reflect a violation in context | Explanation of why the rule does not apply, code path, or relevant conditions |
| Accepted risk | Real issue exists, yet the organization accepts the risk | Risk rationale, impact, mitigation, and approver |
| Won't fix | Decision not to fix due to trade-offs or reviewed scope | Rationale, owner, and impact assessment |
| Suppression | Technical mechanism silencing a finding in a narrow scope | Rule/finding identity, scope, rationale, and expiration if needed |
| Deferred / backlog | Confirmed issue scheduled for later remediation | Owner, priority, target date, or review condition |
| Fixed | Remediated and confirmed by re-analysis | Commit, new inspection run, and absence of the finding |

`False positive` does not mean "hard to fix" or "no time right now." When an issue is real but unaddressed, use deferred or accepted risk per workflow. Suppression is merely the tool mechanism that hides alerts; it does not prove approval.

## 6. Exception Lifecycle Requires Governance

An exception workflow may include:

1. **Request:** the discoverer opens a request for a specific finding or narrow rule scope.
2. **Classify:** choose false positive, accepted risk, won't fix, or defer; avoid one catch-all label.
3. **Justify:** provide rationale, evidence, impact, and mitigations.
4. **Approve:** authorized reviewers approve based on severity, domain, and risk level.
5. **Apply:** the suppression/exception attaches to the finding or permitted scope.
6. **Monitor:** exceptions carry status, expiration date, or review date.
7. **Renew or close:** re-evaluate evidence; once fixed, re-run the scanner to confirm closure.

```mermaid
flowchart TD
    A[Confirmed finding] --> B[Exception requested]
    B --> C[Classify and provide evidence]
    C --> D[Review by authorized owner]
    D --> E{Decision}
    E -- Rejected --> F[Keep finding open and handle per policy]
    E -- Approved --> G[Record scoped exception/suppression]
    G --> H[Track expiry and risk]
    H --> I{Expired or changed?}
    I -- No --> H
    I -- Yes --> J[Re-review / fix finding]
    J --> K[Re-analyze and close exception when appropriate]
```

Not every exception needs a heavy workflow. However, high-severity or security-related findings require explicit approvals and audit trails. Tools should allow tailoring policies by finding type and risk level.

## 7. Essential Exception Record Fields

A useful exception record should include at minimum:

- Unique Exception ID.
- Finding ID or rule ID with exact scope.
- Target repository, project, branch/module, or file path.
- Related commit or baseline where applicable.
- Decision type: false positive, accepted risk, won't fix, deferred, or suppression.
- Rationale and evidence.
- Risk owner, requester, and approver.
- Mitigations and follow-up actions.
- Created date, approved date, and expiration/review date.
- Status: pending, approved, rejected, expired, revoked, or closed.
- Change history and audit events.

Conceptual structure example:

```yaml
exception:
  id: EX-1042
  finding_key: "PAYMENT-API:JAVA-ERR-004:PaymentReader.java:84"
  decision: accepted_risk
  scope:
    repository: payment-api
    branch: main
    rule_id: JAVA-ERR-004
  rationale: "Legacy provider does not yet support the new timeout; update scheduled for next upgrade cycle."
  mitigation: "Monitor provider errors and cap retries at the gateway."
  requested_by: payment-team
  approved_by: service-risk-owner
  created_at: "2026-12-01"
  review_by: "2027-01-15"
  status: approved
```

This is a conceptual data example, not a standard schema. Never store secrets or customer data in rationale text. Approver names should resolve to verified identities in authentication/audit logs rather than free-text strings.

## 8. Evaluating Exception Granularity and Scope

A strong tool restricts exceptions to the smallest viable scope. Common options include:

- One specific finding.
- One rule within a single file or module.
- An explicit path pattern.
- One project or repository.
- An organization-wide profile/rule set.

Broader exceptions carry higher risk of masking new findings. For example, disabling a rule across an entire repository because of one false positive in a generated file blinds the team to real violations elsewhere. Prefer finding- or file-scoped exceptions; widen scope only with explicit evidence and approval.

Verify whether the tool supports:

- Restricting exceptions by branch, project, module, file, or finding.
- Applying an exception to existing findings without automatically exempting future findings of the same rule.
- Setting expiration dates or review reminders.
- Listing upcoming expirations and overdue exceptions.
- Revoking exceptions and restoring findings to the Quality Gate.
- Preventing unauthorized users from self-approving exceptions when separation of duties is required.

## 9. Audit Trails and Access Control

Exceptions alter how the system evaluates findings, so every action must be traceable. Tools must record:

- Who requested it and when.
- Who approved/rejected it and with what rationale.
- Before/after values when editing scope, severity, or expiry.
- Which findings/branches received the exception.
- When exceptions expired, renewed, were revoked, or closed.
- Whether exports/imports carry exception states.

Permissions should separate requester, reviewer/approver, administrator, and auditor roles as organizational scale demands. An administrator manages platform settings yet does not automatically hold authority to accept business risks. For critical security findings, risk acceptance should belong to security or appropriate service owners.

Check whether audit logs are exportable, protected against unauthorized alteration/deletion within platform capabilities, and retained per organizational policy. An `approved` status without identity, timestamp, and history is insufficient for audits.

## 10. Data Export: Avoiding Dashboard Lock-In

Data export supports custom dashboards, trend analytics, issue-tracker integration, audit archiving, and platform migration. Check multiple export paths:

- Manual file exports by project, branch, time range, or filters.
- APIs for findings, rules, metrics, exceptions, and analysis runs.
- Webhooks or event streams on finding/exception changes.
- Scheduled exports or incremental syncs.
- Bulk exports for full data migration.
- Raw exports alongside normalized exports.

Simple CSV downloads help humans yet fail machine integrations if stable IDs, schema versions, pagination, and metadata are absent. Conversely, strong APIs need clear documentation, usage limits, and proper authentication.

### Essential Fields in Finding Exports

- Stable finding ID or fingerprint.
- Rule ID, rule name, tool/analyzer, and version.
- Native severity and mapped severity if applicable.
- Message, file path, line/region, and module.
- Repository, branch, commit SHA, and inspection run ID.
- Baseline state and issue lifecycle state.
- Owner, status, resolution, and timestamps.
- Associated exceptions/suppressions and expirations.
- Links to raw reports and remediation guidance.

### Essential Fields in Metric Exports

- Metric key/name, value, and unit.
- Scope: project, module, branch, or new code.
- Commit/baseline and analysis run.
- Measurement timestamp.
- Scanner/profile/gate versions.
- Definitions or metadata needed to interpret denominators.

Never export a bare number like `coverage=82` without specifying whether it is 82% line or branch coverage, on new code or overall, and at which commit and report.

## 11. Evaluating APIs and Data Synchronization

When inspecting APIs, evaluate both technical contracts and operational behavior:

| Criterion | Questions to Verify |
|---|---|
| Authentication | API keys, OAuth, service accounts, or tokens? Are least-privilege scopes supported? |
| Authorization | Scoped by project, repository, finding, or admin action? |
| Pagination | Cursor/page tokens, total counts, and page-size limits? |
| Filtering | Filter by project, branch, status, severity, rule, and time range? |
| Sorting | Deterministic sorting for incremental sync? |
| Incremental sync | `updatedSince`, cursors, or event IDs? |
| Rate limits | Clear quotas, limit-exceeded responses, and retry guidance? |
| Consistency | Eventual consistency delays after import or analysis? |
| Idempotency | Can export/import retries run without creating duplicates? |
| Error handling | Clear error codes, request IDs, and diagnostic details? |
| Versioning | API versions, deprecation policies, and migration windows? |
| Auditing | Can APIs query exceptions and audit events? |

At large scale, prefer cursor pagination or asynchronous export jobs. APIs attempting to return all findings in one synchronous request time out or exceed memory limits on large repositories.

### Incremental Sync Needs Safeguards Against Data Loss

Naive `updatedSince` polling can drop records on identical timestamps, sync lag, or interrupted jobs. Design sync pipelines to:

1. Persist the last successfully processed cursor or watermark.
2. Use a small overlap window or immutable cursor to handle tied timestamps.
3. Upsert by stable ID rather than inserting blindly.
4. Verify counts/statuses after each batch.
5. Advance the watermark only after target writes succeed.
6. Implement retries and dead-letter/error logs for failed records.
7. Run periodic reconciliation to catch drift between source and target.

Do not rely exclusively on webhooks, as events can arrive duplicated, out of order, or lost during target outages. Combine webhooks with API lookups to fetch authoritative state.

## 12. Testing Portability and Tool Switching

A platform may offer rich APIs yet export only partial data or rely on proprietary internal IDs that cannot be mapped externally. That creates lock-in risk when changing scanners or migrating platforms.

Check:

- Can all current and historical findings be exported?
- Are rule IDs, fingerprints, statuses, comments, and exceptions preserved?
- Are metrics exported per analysis run or only latest snapshots?
- Can baselines, profiles, gates, and configurations be extracted?
- Are schemas documented and versioned?
- Can data re-import elsewhere or raw artifacts remain independently usable?
- Are exports gated by service tiers or retention limits?
- Can audit logs still be retrieved after account or subscription termination?

You do not need to port every workflow verbatim to another platform. Yet organizations must retain raw reports and core metadata in accessible storage so finding history and exception decisions do not vanish when switching vendors.

## 13. Data Security During Import and Export

Reports and APIs can expose source paths, code snippets, module names, security findings, internal packages, exception rationales, and approver identities. Evaluate:

- Where data is stored and in which regions.
- Whether source code/reports leave the organization.
- Who can view security findings and exceptions.
- Whether API tokens can be scoped per project with read-only permissions.
- Whether data is encrypted in transit and at rest.
- Whether audit logs capture access, exports, and exception edits.
- Whether retention/deletion policies meet requirements.
- Whether secrets or sensitive data can be stripped from reports before upload.
- Whether bulk exports are controlled to curb exfiltration risks.

Separate read access for findings from permissions to edit policies or approve exceptions. Integration accounts should use dedicated service identities with least privilege and store secrets in CI secret managers.

## 14. Building a PoC with Clear Acceptance Criteria

A PoC should test real workflows rather than dashboard demos. Pick a representative repository with multiple languages/modules or at least every report type needing integration.

### Import Test Scenarios

1. Import valid SARIF with multiple rules, severities, and locations.
2. Import reports carrying fingerprints and baseline states.
3. Import reports with multiple `runs` or multiple scanners.
4. Import JaCoCo XML or LCOV and cross-check coverage against sources.
5. Import JUnit XML and verify test failures/durations.
6. Import malformed schemas, empty files, and large reports.
7. Run twice on the same commit to verify duplicate handling.
8. Run on a new commit to check new/unchanged/absent states.

### Exception Test Scenarios

1. Request a false positive with rationale and evidence.
2. Request an accepted risk requiring an approver.
3. Reject an exception and verify the finding stays open.
4. Scope an exception to a specific finding without exempting the whole rule.
5. Expire an exception and verify the finding returns to the Quality Gate.
6. Revoke an approved exception.
7. Have an unauthorized user attempt to approve or edit an exception.
8. Export audit history and verify identities and timestamps.

### Export Test Scenarios

1. Export findings filtered by project, branch, severity, and status.
2. Export full findings with rules, fingerprints, locations, and timestamps.
3. Export metrics by module, new code, and commit.
4. Export exceptions, suppressions, and audit events.
5. Run incremental sync across multiple pages and retries.
6. Update statuses mid-export to inspect consistency.
7. Download bulk exports and check completeness.
8. Call APIs with read-only tokens and under-privileged tokens.

### Sample PoC Acceptance Criteria

| Item | Suggested Pass Criterion |
|---|---|
| Import SARIF | Rules, findings, paths, lines, and fingerprints retain/map as required |
| Import coverage/tests | Metrics and test states match source reports within test scope |
| Import error handling | Corrupted or missing reports flag clearly without creating false clean passes |
| Exception workflow | Captures scope, rationale, requester, approver, expiry/review, and audit trail |
| Exception enforcement | Expiration/revocation restores findings into policy accurately |
| Export findings | Includes stable IDs, rules, locations, severities, statuses, commits, and run metadata |
| Export metrics | Includes scope, units, baselines, timestamps, and metric definitions |
| API operation | Supports auth, pagination, filtering, incremental sync, retry guidance, and versioning |
| Portability | Raw reports and historical data needed for migration can be extracted |
| Security | Permissions, audits, encryption, and retention satisfy organizational policy |

Define mandatory criteria and tolerable gaps beforehand. Never alter criteria mid-PoC just to help a product pass. Document limitations, workarounds, maintenance costs, and risks.

## 15. Tool Comparison and Scoring Matrix

Use a weighted matrix to structure discussions, keeping in mind scores never replace technical verification. Weights must reflect real priorities.

Example criteria set:

| Group | Criterion | Key Question |
|---|---|---|
| Report import | Format coverage | Does it support current report formats and schema versions? |
| Report import | Semantic fidelity | Does it preserve rules, locations, fingerprints, severities, and baseline states? |
| Report import | Scale | Does it handle large reports, multi-module builds, and multiple scanners? |
| Exception | Scope | Can exceptions be scoped by finding/file/module/project? |
| Exception | Governance | Does it enforce requester/approver, expiry, revocation, and audit trails? |
| Export | Completeness | Can findings, metrics, exceptions, rules, and history be exported? |
| Export | API quality | Are pagination, filtering, incremental sync, rate limits, and versioning solid? |
| Portability | Data ownership | Can raw data and history be extracted for migration? |
| Security | Access control | Are RBAC, service identities, audits, and retention supported? |
| Operations | Reliability | Are imports/exports stable, observable, and retry-safe? |

A simple scoring scale:

- `0`: Not supported.
- `1`: Partial support requiring heavy workarounds.
- `2`: Basic support with acceptable limitations.
- `3`: Fully meets current needs, verified by PoC.
- `N/A`: Not applicable; rationale must be documented.

Weighted score formula:

\[
\text{Score} = \frac{\sum_i w_i s_i}{\sum_i w_i}
\]

Where `w_i` is criterion weight and `s_i` is assigned score. Compute over applicable criteria only, never dropping mandatory criteria simply because a product failed them. Set hard gates: for example, disqualify tools unable to export exception audit history or import primary existing reports regardless of high total score.

## 16. Example Evaluation of Two Options

Suppose a team weighs two platforms:

- **Tool A:** strong dashboards and rule engine, solid SARIF import, yet API export of exception history requires a higher tier.
- **Tool B:** broad format imports and rich export APIs, yet exception workflows lack automatic expiry and require ticket-system integration for approvals.

Do not declare Tool A or B superior immediately. Check mandatory requirements:

| Need | Tool A | Tool B | Decision Question |
|---|---|---|---|
| Import SARIF with fingerprints | Passed PoC | Passed PoC | Test on real reports and shifted line findings |
| Import JaCoCo/LCOV | Passed | Passed | Reconcile metrics and source mappings |
| Exception expiry | Built-in | Needs external workflow | What is the operational cost of external workflows? |
| Audit export | Tier-dependent | Full API | Total cost and historical access? |
| Incremental API sync | Limited | Complete | Can data sync reliably at target scale? |
| Portability | Partial export by tier | Raw and normalized export | Which data must the organization own independently? |

If audit export is mandatory, Tool A passes only if tier pricing and contracts cover it. If the team already runs strong ticketing workflows, Tool B may work once integration costs and maintenance ownership are accounted for. Decisions must document total costs, risks, and PoC evidence.

## 17. Integrating Import, Exceptions, and Export into CI/CD

A conceptual architecture can be organized as follows:

```mermaid
flowchart TD
    A[CI scanners / tests] --> B[Raw reports: SARIF, JaCoCo, JUnit]
    B --> C[Schema and provenance validation]
    C --> D[Quality platform import]
    D --> E[Findings, metrics, and Quality Gate]
    E --> F[Developer review]
    F --> G{Exception needed?}
    G -- No --> H[Fix and re-run analysis]
    G -- Yes --> I[Exception workflow]
    I --> J[Approval, scope, expiry, and audit]
    J --> E
    E --> K[API / scheduled export]
    K --> L[Data warehouse / issue tracker / dashboard]
    L --> M[Reconciliation and audit]
```

Integration principles:

- Archive raw reports prior to or alongside import for traceability.
- Attach repository, commit, branch, run ID, and tool version to every import.
- Never equate upload/import success with a passing Quality Gate; gates evaluate policy independently.
- Exception workflows do not alter raw reports; they append decisions onto findings.
- Exports should expose stable IDs and incremental sync mechanisms.
- Periodic reconciliation compares counts and statuses across producers, platforms, and downstream targets.
- On export errors, hold cursor/watermark positions until the batch writes cleanly.

## 18. Common Risks When Selecting Tools

1. **Checking only file upload success:** overlooking dropped locations, severities, or fingerprints.
2. **Testing only sample reports:** missing limits on large, multi-module, or malformed files.
3. **Exceptions without expiration:** temporary risks linger indefinitely.
4. **Same user requests and approves:** missing separation of duties when policy requires oversight.
5. **Overly broad suppressions:** one exception hides unrelated new findings.
6. **CSV-only exports:** lacking IDs, schemas, pagination, or history for automated sync.
7. **APIs lacking incremental sync:** forcing full downloads prone to timeouts at scale.
8. **Not archiving raw reports:** hard to verify source truth when mappings break.
9. **Omitting exceptions from exports:** external dashboards display handled findings as open or drop audit context.
10. **Unversioned schemas:** integrations break silently after platform upgrades.
11. **Ignoring API permissions:** integration tokens hold excessive admin privileges.
12. **Overlooking tier pricing:** essential APIs or audit exports sit behind higher tiers.
13. **Never testing data exit:** discovering history is locked in only when switching tools.

## 19. Tool Selection Checklist

### Report Import

- [ ] Supports exact formats and schema versions of current scanners/tests.
- [ ] Preserves rule IDs, tool versions, severities, messages, locations, and fingerprints.
- [ ] Maps paths, commits, branches, and baselines accurately.
- [ ] Distinguishes new/old, corrupted, and missing reports.
- [ ] Handles multi-module builds, multiple scanners, and large reports.
- [ ] Provides import logs and inspectable error states.
- [ ] Preserves raw reports or allows re-downloading source reports.

### Exception Management

- [ ] Distinguishes false positive, accepted risk, won't fix, deferred, and suppression.
- [ ] Scopes exceptions appropriately by finding/file/module/project.
- [ ] Captures requester, approver, rationale, mitigation, and expiry/review dates.
- [ ] Supports revocation, renewal, expiration, and review reminders.
- [ ] Enforces permissions and complete audit trails.
- [ ] Links exceptions to findings and exports them alongside historical data.

### Data Export

- [ ] Exports required findings, metrics, exceptions, rules, and analysis history.
- [ ] Provides stable IDs, schema versions, and provenance metadata.
- [ ] Provides API pagination, filtering, sorting, incremental sync, and clear rate limits.
- [ ] Supports bulk export for backups or migrations.
- [ ] Provides webhooks/events if needed alongside reconciliation APIs.
- [ ] Extracts both raw and normalized data.
- [ ] Export permissions, retention, and audits align with security policy.

### PoC and Operations

- [ ] PoC uses representative repositories and reports.
- [ ] Pass/fail criteria and hard gates agreed beforehand.
- [ ] Measured import/export duration, data volume, and stability.
- [ ] Tested retries, duplicates, partial failures, and reconciliation.
- [ ] Identified license costs, API tier pricing, and integration effort.
- [ ] Assigned operational owner and schema/version upgrade plan.
- [ ] Established backup and data migration plan for tool switches.

## 20. Practical Guidelines

- Evaluate import by semantic accuracy, not merely file acceptance.
- Use realistic reports with varied states and representative sizes during PoCs.
- Preserve rule IDs, fingerprints, locations, native severities, and provenance whenever possible.
- Separate false positive, accepted risk, suppression, won't fix, and deferred.
- Every exception requires appropriate scope, rationale, owner, approval, and review date.
- Retain audit trails and restrict exception request/approval permissions.
- Inspect export APIs for completeness, pagination, filtering, incremental sync, and versioning.
- Export findings, metrics, exceptions, and history needed to avoid lock-in.
- Archive raw reports and metadata to trace mappings or migrate platforms.
- Enforce hard gates for non-negotiable requirements rather than relying solely on total scores.
- Include license, integration, operational, storage, and data-exit costs.

A suitable continuous inspection tool does more than detect issues—it exchanges data reliably with your CI/CD ecosystem, governs exception decisions responsibly, and lets the organization retrieve its own data. Validating these three capabilities with real reports, exception workflows, and export APIs in a PoC backed by clear criteria ensures selections rest on long-term operability rather than demo features.
