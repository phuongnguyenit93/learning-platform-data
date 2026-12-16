# Handling Duplicate Detection When Ingesting Multiple Report Sources

A project typically runs multiple code inspection tools: static analyzers, security scanners, linters, dependency scanners, and internal rules. Multiple tools may detect the same issue at the same location or from the same root cause. A single scanner may also re-emit findings across multiple runs, jobs, or reports. If the system ingests every record as an independent issue, finding counts become inflated, dashboards lose credibility, and developers may end up fixing the same bug repeatedly.

Deduplication is the process of recognizing records describing the same issue and linking them into a single canonical finding. The goal is having one issue to manage while preserving all evidence from the scanners and analysis runs that detected it. Do not delete original reports or merge every alert with similar wording: two findings can be related yet still represent two distinct risks.

In continuous inspection, dedup must balance two errors:

- **False duplicate:** merging two distinct issues into one, obscuring a risk.
- **Missed duplicate:** failing to recognize records describing the same issue, multiplying finding counts and remediation work.

Therefore, the system should distinguish exact duplicates, likely duplicates, and merely related findings. Auto-merge only when sufficient evidence exists; keep uncertain cases separate or route them to review.

## 1. Why Do Multiple Sources Produce Duplicate Findings?

A repository may run several analyzers within the same pipeline or across different stages. Overlap can occur in many ways:

- Two scanners detect the same bug, such as unvalidated data flowing to a database query.
- One scanner flags the same problem via two rules with overlapping descriptions.
- A finding is exported in both SARIF and a tool-specific JSON/XML report.
- The same report is uploaded again after a job retry.
- The same commit is analyzed in a PR pipeline, a main-branch pipeline, and a scheduled run.
- A project/module is analyzed at both module level and repository level.
- A finding is re-detected after lines shift or a file is renamed.
- A report converter adapter generates a new record without preserving source finding IDs.

For example, a security scanner detects a hardcoded secret string in `PaymentClient.java`, while an internal rules scanner also flags a credential-like literal on the same line. If counted separately, the dashboard reports two findings even though the team only needs to investigate one piece of code and one root cause.

Conversely, a single file can contain two different credentials on two lines. Sharing the same rule and severity does not mean they are one issue. Dedup must evaluate identity and context, not merely counts or messages.

## 2. Distinguishing Duplicate, Related, and Code Duplication

Three concepts are frequently confused:

| Concept | Meaning | How to handle |
|---|---|---|
| Duplicate finding | Multiple reports describe the same issue at the same location/root cause | Link to one canonical finding; preserve source records |
| Related findings | Findings connected by root cause, data flow, component, or rule that require separate handling | Link via a `related_to` relationship; do not merge identities |
| Code duplication | Multiple identical or nearly identical source code segments | A maintainability metric/finding type; not a finding dedup mechanism |

Examples:

- Two scanners detect the exact same hardcoded password in the same literal: likely a duplicate finding.
- One source location passes untrusted data to two different sinks: likely two related findings, because each sink creates a separate exploit path.
- Two blocks copy the same logic: a duplication scanner may emit a code duplication finding; that does not mean other findings across both blocks should merge.

Finding dedup manages issue identity. Code duplication measures repeated source code. Never use duplication metrics to decide canonical identity for other issue types.

## 3. Data Model: Source Findings and Canonical Findings

To avoid losing provenance, separate tool-emitted records from the canonical findings managed by the team.

A **source finding** is the raw record in a specific report. It belongs to a tool, rule, run, commit, and location. Source findings should be stored immutably or only augmented with import metadata, never overwriting original content.

A **canonical finding** is the issue-management entity created after the system determines one or more source findings describe the same problem. It carries a stabler identity, management status, owner, and links to source findings.

```mermaid
flowchart TD
    A[Scanner A report] --> D[Normalize and candidate matching]
    B[Scanner B report] --> D
    C[Scanner C report] --> D
    D --> E{Same issue?}
    E -- Yes, high confidence --> F[Existing canonical finding]
    E -- Uncertain --> G[Review group / keep separate]
    E -- No --> H[New canonical finding]
    F --> I[Preserve source records and provenance]
    G --> I
    H --> I
    I --> J[Quality Gate and dashboard]
```

One canonical finding can link to one or more source findings. One source finding should not link simultaneously to multiple active canonical findings unless the data model has explicit rules and rationale for split cases.

### Conceptual Structure Example

```yaml
canonical_finding:
  id: CF-2026-00182
  repository: payment-service
  rule_family: hardcoded-credential
  location:
    path: src/main/java/com/example/PaymentClient.java
    symbol: PaymentClient.configure
  status: open
  source_findings:
    - source: scanner-a
      run_id: run-184
      native_id: SEC-991
      fingerprint: "source-fingerprint-a"
    - source: scanner-b
      run_id: run-184
      native_id: JAVA-204
      fingerprint: "source-fingerprint-b"
  first_seen_commit: "<commit-sha>"
  last_seen_commit: "<commit-sha>"
```

This is an internal schema example, not a SARIF specification or product-specific schema. Real IDs, rule families, paths, and fingerprints must be derived from verified data.

## 4. Preserving Provenance of Each Source

When merging source findings into a canonical finding, retain details showing which tool detected the issue and in which run.

Information to store per source finding:

- Scanner/tool name and version.
- Original rule ID, rule version, and profile if applicable.
- Report ID, run ID, and creation timestamp.
- Repository, branch/ref, commit SHA, and module.
- Native finding ID and fingerprint supplied by the scanner.
- Original message, severity, location, and related locations.
- Report artifact URI/digest or reference for report retrieval.
- Import outcomes, mappings, and source baseline status.

Provenance answers: which scanner detected it first, which scanner supplied additional evidence, which rules were triggered, and why findings merged. Keeping only one message after merging risks losing valuable evidence from other scanners.

Do not designate one source as "always authoritative" for every field. For example, scanner A might have a more accurate location, scanner B a more granular severity taxonomy, and scanner C a code flow. Keep original values and define display selection rules at the canonical layer.

## 5. Normalizing Data Before Matching

Two reports can describe the same finding using different representations. Normalize comparable fields before matching.

### Repository and Revision

- Normalize repository/project identity; avoid comparing two projects just because display names match.
- Bind reports to commit SHA and branch/ref.
- Distinguish findings on the same commit from findings across different branches.
- Never merge findings across forks or different repositories just because paths and rules match.

### File Path and Module

- Normalize paths relative to repository root.
- Use `/` as the separator in internal identities.
- Normalize workspace prefixes like `C:\agent\_work\...` or `/home/runner/work/...` to repository-relative paths via controlled mappings.
- Preserve exact casing if the build system is case-sensitive.
- Distinguish source files, generated files, and files in other modules.
- Handle renames/moves using SCM metadata when possible.

Never strip module names from identities if the same relative path can appear across multiple modules or packages. The path `src/main/java/Config.java` in two modules does not necessarily point to the same file.

### Rules and Issue Types

- Retain original rule IDs from each tool.
- Maintain a managed mapping table between rule IDs and internal rule families.
- Normalize taxonomies such as reliability, security, maintainability, or style.
- Do not merge solely because two rules have similar titles.
- Version mappings because rules can change detection scope across releases.

### Locations and Symbols

- Normalize start/end lines and columns when available.
- Capture class, method, function, or symbol names when provided by the scanner.
- Use code context or token hashes when they can be generated stably.
- Do not rely exclusively on line numbers, as adding lines or reformatting shifts locations.

## 6. Designing Identities and Fingerprints

Reliable dedup requires a way to define "the same issue". No single formula fits every finding type, so layered identities work best.

### Native Fingerprints

Prefer preserving stable fingerprints supplied by the scanner, such as SARIF `partialFingerprints` or native issue keys. Fingerprints help track a finding across runs of the same tool.

However, fingerprints from two different scanners are usually not directly comparable. Two tools use different algorithms, so the same issue produces two different fingerprints. Conversely, a scanner's fingerprint can collide if rules or locations lack specificity.

### Canonical Identity

Systems can construct canonical identities from a combination of:

- Repository identity.
- Module/component identity.
- Mapped rule family or issue type.
- Repository-relative path.
- Relevant symbol or code region.
- Code context/token fingerprint.
- Sink/source or resource identity if the finding involves data flow.

Do not use severity, message text, or line number alone as a canonical identity. Severities differ across scanners; messages vary with phrasing or language; line numbers drift easily.

### Matching Confidence Levels

| Level | Evidence | Action |
|---|---|---|
| Exact | Same source native ID or same fingerprint within the same tool/run scope | Idempotent upsert into the same source record |
| High confidence | Same repository/module, compatible rule family, strong location/symbol/context match | Automatically link to canonical finding |
| Medium confidence | Similar path and rule, but location/context or semantics remain uncertain | Create candidate group for review; do not merge status yet |
| Low confidence | Only message, severity, or file matches | Keep separate; do not auto-merge |

Set matching thresholds by finding type. For secrets or security issues, false merges can hide a second credential; demand exact token/context evidence. For simple style findings, identical rule, symbol, and region may suffice for auto-matching.

## 7. Step-by-Step Candidate Matching Algorithm

A dedup pipeline can execute in order:

1. **Validate report:** confirm schema, tool metadata, repository, and commit.
2. **Create source record:** save raw finding with report/run identity so imports are retry-safe.
3. **Normalize:** normalize repository, path, module, rule mapping, location, and symbol.
4. **Exact lookup:** search previously imported source findings by native ID/fingerprint and run scope.
5. **Candidate search:** find canonical findings with matching repository/module, rule family, and nearby path or symbol.
6. **Score evidence:** compare location, code context, symbol, data flow, fingerprint, and commit relationship.
7. **Classify:** exact/high confidence, medium confidence, related, or independent.
8. **Link or create:** link source record to matching canonical finding, create a review group, or create a new canonical finding.
9. **Reconcile:** update last-seen, source coverage, severity evidence, and status per policy.
10. **Audit:** record matching decisions, algorithm/version, evidence, and status transitions.

### Do Not Use One Scoring Threshold for Every Rule Type

A scoring model can be built, but it requires rule-specific features. For instance, for hardcoded secrets, a masked value or secure hash of the token is strong evidence; for complexity, identity can rely on symbol and method body; for taint analysis, source/sink pairs and data-flow paths matter more than line overlap.

For sensitive data, never store plaintext secrets in fingerprints or canonical records. Use irreversible hashes by security design, and restrict access to raw evidence.

## 8. Example: Two Scanners Detect the Same Issue

Suppose security scanner A and internal scanner B both detect a credential literal inside the same method.

| Attribute | Scanner A | Scanner B |
|---|---|---|
| Rule ID | `SEC-SECRET-01` | `JAVA-CONFIG-12` |
| Rule family mapping | `hardcoded-credential` | `hardcoded-credential` |
| File | `PaymentClient.java` | `PaymentClient.java` |
| Line | 84 | 85 |
| Symbol | `configure` | `configure` |
| Message | Credential literal detected | Sensitive config value hardcoded |
| Fingerprint | `fp-a...` | `fp-b...` |

Being off by one line can happen because scanners measure region boundaries differently, or one points to the literal while the other points to the call using it. If code context and symbol confirm both reference the exact same value, the system can link both source records to one canonical finding.

The canonical finding retains both rule IDs and original locations. The UI can display one primary location while allowing drill-down into each scanner's evidence. The Quality Gate counts a single issue at the canonical layer while knowing two sources detected it.

### When Not to Merge

If the method contains two different tokens in two separate literals—even in the same file, rule family, and severity—they must remain two canonical findings. Merging on `file + rule family` would obscure one credential.

## 9. Related Findings That Are Not Duplicates

Some findings share a root cause or data flow yet need to be managed independently.

For example, an unvalidated request parameter flows to two sinks: a SQL query and a shell command. Scanners may report the same source location for both flows. They are related via the shared data source, but consequences and remediation differ. If merged into one finding, fixing one sink might close the canonical finding while the second sink remains vulnerable.

Systems should support relationships:

- `duplicate_of`: source record or canonical finding duplicates the canonical finding.
- `related_to`: connected yet still separate issues.
- `same_root_cause`: multiple findings stemming from one root cause that may still need separate fixes.
- `supersedes`: new finding replaces an old record following migration or rule changes.
- `split_from`: a canonical finding previously merged was split into multiple independent issues after review.

Relationship names are conceptual; choose a schema consistent with your system. Do not use `duplicate_of` to represent every kind of relationship.

## 10. Handling the Same Finding Across Multiple Runs and Retries

Dedup is not just merging multiple scanners. A single report may be re-ingested due to retries, duplicate webhooks, or pipeline reruns.

### Idempotent Import

Imports must be idempotent: resubmitting the same report/run must not create extra source findings or canonical findings.

An idempotency key can use:

- Repository/project ID.
- Tool ID and tool version.
- Analysis run ID or report digest.
- Native finding ID/fingerprint.
- Commit SHA and scoped branch/ref.

If no stable run ID exists, report digest plus source metadata can be used. However, reports with changing timestamps or result ordering produce different digests; in that case, use native identities and normalized payloads to prevent duplicates.

### Retries and Partial Imports

- Track statuses per report and batch.
- Upsert by source identity rather than unconditional inserts.
- Use transactions or checkpoints to prevent partial imports from duplicating on retry.
- Mark a report complete only after all required batches succeed.
- Track errors per finding so failed items can retry without duplicating successful ones.

### Same Commit Across Multiple Pipelines

A PR pipeline and main-branch pipeline may analyze the same commit. These are two runs, not necessarily two distinct issues. Store runs separately, then link source findings to the same canonical finding within the shared repository/revision scope. Never erase details of which run detected an issue.

## 11. Handling Findings When Code Moves or Changes

Findings can shift positions due to added lines, formatting, file renames, or refactoring. Dedup should combine multiple signals to preserve identity:

- SCM rename/copy detection.
- Symbol identity or qualified method name.
- Token/context-based fingerprints.
- Code region overlap after diff mapping.
- Rule family and finding semantics.
- Relationship between old and new commits.

Relying solely on line numbers causes a finding at line 100 to look disappeared and a finding at line 110 to look brand new after adding 10 lines above. If fingerprints are too broad, two different bugs in the same method may merge. Re-evaluate candidates during major code changes.

### Baseline State vs. Lifecycle State

Distinguish:

- **Baseline state:** whether a finding is new, unchanged, updated, or no longer present relative to an analysis baseline.
- **Lifecycle state:** whether a finding is open, in progress, fixed, accepted risk, false positive, or closed.

A finding can be `unchanged` relative to baseline while still `open`. A finding absent in the current run is not necessarily `fixed` if the scanner ran incompletely or a report was missing. Never use dedup to auto-close issues simply because one source stopped reporting them.

## 12. Rules for Merging Data into Canonical Findings

When multiple source records link together, the system must define which fields aggregate and which stay separate.

| Field | Suggested handling |
|---|---|
| Canonical ID | Stable, independent of any specific scanner |
| Source rule IDs | Retain all rule IDs and source tools |
| Title/message | Use reviewed canonical description; keep original message per source |
| Location | Select primary location with best evidence; keep related/source locations |
| Severity | Retain original severity per source; apply explainable mapping policy for canonical severity |
| First seen | Earliest confirmed timestamp within trustworthy history |
| Last seen | Latest timestamp a source confirmed the finding still exists |
| Fingerprints | Keep per-tool fingerprints; optionally add a dedicated canonical fingerprint |
| Status | Managed at canonical layer, synced per policy; do not overwrite ambiguous source states |
| Owner | Repository/module owner or assignee, not arbitrarily pulled from scanner |
| Evidence | Keep report/run references and code flows from each source |

### Do Not Mechanically Pick the Highest Severity

Picking the highest severity can be a safe default in some cases, yet it can also skew results when scanners use incompatible severity scales or rule scopes. Map to a common, well-defined taxonomy before aggregating. Keep original severities, confidence, and context. If two scanners disagree, surface the discrepancy to reviewers instead of hiding behind an unexplained number.

### Primary Location

Select the primary location based on precision and usefulness to developers: the sink location, token, offending expression, or fixable region. Preserve other locations as related locations. Do not discard remaining scanner locations after picking the primary one.

## 13. Syncing Statuses and Exceptions

An exception or suppression created on one source finding can affect the canonical finding. Define scope rules clearly:

- If an exception applies to the underlying issue itself, the canonical layer can show one exception linked to relevant source findings.
- If an exception applies only to a specific rule/tool, do not automatically suppress findings from other scanners checking broader conditions.
- If a finding is confirmed a false positive in one scanner, do not assume other scanners are also false positives.
- When an exception expires, the canonical finding must revert to policy according to scope and expiration time.
- If one source finding disappears while another source still detects the issue, the canonical finding stays open.
- Only when all linked sources cease detection—following a complete analysis on the exact commit and per lifecycle policy—should it close.

Every merge, split, suppress, accept risk, or close action needs an audit record noting actor, rationale, affected source records, and algorithm/rule mapping version.

## 14. Dedup in Quality Gates and Dashboards

If a gate counts raw source records, a single issue detected by three scanners counts as three findings. If the gate counts canonical findings, the issue counts once while preserving multi-source evidence.

Distinguish these metrics:

| Metric | What it counts | Purpose |
|---|---|---|
| Raw source findings | Total records across all reports | Evaluating scanner coverage and verifying imports |
| Unique canonical findings | Issue count post-dedup | Backlog tracking and Quality Gate |
| Duplicate source records | Source records linked to an existing finding | Measuring overlap across scanners/reports |
| Related findings | Findings linked yet still independent | Analyzing root-cause groups or components |
| Unresolved duplicate candidates | Candidates lacking strong enough evidence to merge | Tracking dedup review work |
| Import errors/partial records | Reports or findings not fully ingested | Assessing data reliability |

Dashboards should allow drilling down from a canonical finding to its source reports. When presenting unique finding counts, note the dedup method and data status. If a source failed to import, canonical counts may look artificially low; show coverage/import completeness alongside counts.

### Which Data Should the Quality Gate Use?

For policies like "no new severe issues", generally evaluate normalized canonical findings backed by high matching confidence. However, do not ignore raw findings not yet confidently deduplicated. Route unresolved candidates to review or a dedicated policy so false merges never mask problems.

Gates must also distinguish `Failed` from `Not evaluated`. If a mandatory scanner failed to submit a report, the system cannot conclude there are no findings based solely on remaining scanners.

## 15. Multi-Module, Generated Code, and Dependency Findings

Complex repository structures make dedup harder:

### Multi-Module

The same relative path can exist in two modules. Canonical identity must include module/component identity or project sub-scope. Never merge two findings solely because path and line match.

### Generated Code

A finding may appear in generated source and in the source template. They may share a root cause yet differ in location and remediation. If the fix belongs in the template, establish a `same_root_cause` relationship or point the canonical finding to the template as primary location while keeping the generated location as evidence. Do not auto-merge without verifying the generation source.

### Dependency Findings

A dependency version is easily flagged by multiple scanners. Identity should examine package URL (purl), ecosystem, version, advisory/CVE, component scope, and artifact/image. The same CVE across two images or two versions can be two separate findings. A dependency used across multiple modules may warrant one repository-level canonical issue listing affected locations, or separate issues if modules upgrade independently.

### Secret Findings

Never store plaintext secret values in canonical identities, messages, or dashboards. Use secure hashes, mask content, and restrict evidence access. Two distinct tokens in the same file must remain two separate findings even within the same rule family.

## 16. Example: Same Dependency Vulnerability from Two Sources

Suppose an SCA scanner and a container scanner both flag library `example-json` version `1.2.0` with advisory `CVE-20XX-1234`.

Before merging, check:

- Do package URL/ecosystem and version match?
- Do artifact/container digest and module share the same scope?
- Does the advisory ID match?
- Is one scanner reporting a lockfile dependency while the other reports what is actually packaged in an image?
- Are there different versions or patches applied in one artifact but not another?

If targeting the same component/version and release artifact, both source records can link to one canonical finding backed by SCA and container scan evidence. If sharing only a package name across different versions or image releases, keep them separate or group by component per policy.

After upgrading the dependency and building a new image, the SCA scanner may stop reporting it while the old image remains in a registry. The canonical finding for the old image cannot close just because the source tree report is clean. Lifecycles must track deployed artifacts too.

## 17. Managing Changes to the Dedup Algorithm

Rule mappings, path normalization, and fingerprinting algorithms evolve over time. Changes can raise or lower canonical finding counts without any source code edits.

When upgrading the algorithm:

1. Version normalization rules, rule-family mappings, and matching algorithms.
2. Dry-run against saved report snapshots.
3. Compare canonical counts, source records, duplicate candidates, and split/merged findings.
4. Review samples of false merges and missed duplicates.
5. Store mappings from old canonical IDs to new IDs if needed.
6. Preserve audit history of prior merges/splits.
7. Roll out in a small scope and monitor dashboards/gates.

If a canonical finding is found to have erroneously merged two issues, support splitting it into two canonical findings, reassigning source records, and restoring appropriate statuses/owners/exceptions. If two canonical findings are confirmed to be the same issue, merge them while retaining redirects or aliases from old IDs for issue tracker links and history.

## 18. Testing Dedup Quality

Dedup logic affects how many findings a Quality Gate blocks, so test it against a reviewed ground-truth dataset.

Test categories:

- **Exact duplicate:** re-ingesting the same report creates no new records.
- **Cross-tool duplicate:** two scanners flagging the same issue link properly.
- **Near duplicate:** location shifts a few lines while code context matches.
- **Distinct same-rule:** two different issues in the same file do not merge.
- **Related not duplicate:** shared source with different sinks or impacts stay separate.
- **Rename/move:** findings follow moved files via SCM mapping when evidence suffices.
- **Multi-module:** identical relative paths in two modules do not falsely merge.
- **Retry/partial import:** retries neither duplicate records nor drop batches.
- **Rule mapping change:** new mapping versions do not silently mutate identities.
- **Exception propagation:** single-source exceptions do not suppress independent findings from other sources.
- **Missing source:** missing mandatory scanner report yields Not evaluated/Error status.

### Measuring Precision and Recall

Given a set of finding pairs human-labeled as duplicate or distinct:

- **Precision** measures the fraction of system-merged pairs that are truly duplicates.
- **Recall** measures the fraction of true duplicate pairs the system successfully identifies.

\[
Precision = \frac{TP}{TP + FP}
\qquad
Recall = \frac{TP}{TP + FN}
\]

Here `TP` is correctly identified duplicate pairs, `FP` is distinct pairs erroneously merged, and `FN` is missed duplicate pairs. For Quality Gates, false merges often carry higher risk by hiding issues; prioritize high precision and route uncertain candidates to review. Monitor both metrics rather than optimizing one in isolation.

## 19. Operating and Observing the Dedup Pipeline

Beyond matching quality metrics, monitor ingestion health:

- Reports received per scanner, repository, and run.
- Valid, rejected, partially ingested, or metadata-missing reports.
- Raw source findings and canonical findings counts.
- Auto-linked duplicates, review-pending candidates, and manual merges/splits.
- Report processing duration and latency from scan to dashboard.
- Import retry rates and errors by format/tool version.
- Rate of source records lacking canonical mappings.
- False merge rate detected via review or reopens.
- Running versions of normalization, mapping, and matching algorithms.

When canonical finding counts drop suddenly, do not assume code quality improved. Reports might be missing, scanners might not have run, path mappings may have shifted, or a new dedup algorithm may be over-merging. Cross-check raw counts and import completeness before concluding.

## 20. Common Mistakes in Deduplication

1. **Merging by message text:** identical text can describe two different issues.
2. **Merging by file and rule:** hides multiple independent occurrences in the same file.
3. **Using line numbers alone:** duplicates findings whenever code shifts.
4. **Comparing fingerprints across tools:** differing algorithms cannot be compared directly by default.
5. **Deleting source records after merge:** loses provenance and evidence.
6. **Picking highest severity without mapping:** mixes incompatible severity scales.
7. **Merging related findings:** fixing one closes the finding while another sink or component stays vulnerable.
8. **Handling import retries via blind inserts:** identical reports generate duplicate records.
9. **Not separating modules:** files sharing relative paths falsely merge.
10. **Over-broad exception propagation:** one scanner's suppression hides independent findings.
11. **Counting canonical findings without checking completeness:** failed imports make dashboards look artificially clean.
12. **Not versioning algorithms:** finding count shifts become unexplainable.
13. **Not supporting splits:** false merges are discovered without a way to restore separate issues.

## 21. Multi-Source Dedup Implementation Checklist

### Data and Identity

- [ ] Source findings stored separately with native IDs/fingerprints and report provenance.
- [ ] Canonical findings have stable IDs and links to source records.
- [ ] Repository, commit, branch, module, and artifact scope are normalized.
- [ ] Rule IDs map through versioned rule families.
- [ ] Paths, symbols, locations, and code context are safely normalized.
- [ ] Matching does not rely solely on messages, severities, or line numbers.

### Matching and State

- [ ] Exact/high/medium/low confidence levels have distinct actions.
- [ ] Uncertain candidates are not auto-merged.
- [ ] Related findings retain distinct relationships rather than being treated as duplicates.
- [ ] Import retries are idempotent.
- [ ] Renames, multi-module layouts, and generated code are handled intentionally.
- [ ] Merges/splits maintain audit trails and preserve aliases/history.
- [ ] Exceptions propagate only within approved scopes.

### Quality Gate and Operations

- [ ] Dashboards separate raw source, canonical, duplicate, and related counts.
- [ ] Quality Gate handles uncertain candidates via explicit policy.
- [ ] Missing reports/import errors are not treated as zero findings.
- [ ] Precision/recall tests run against reviewed datasets.
- [ ] Import completeness, latency, retries, and false merges are monitored.
- [ ] Matching algorithm and mapping versions are recorded with results.
- [ ] Investigation and recovery workflows exist when false merges are detected.

## 22. Practical Guidelines

- Store source findings and canonical findings as two linked layers.
- Retain report, tool, rule, fingerprint, commit, and run metadata for every source.
- Normalize repository, module, path, rule family, symbol, and location before matching.
- Use native fingerprints within tool boundaries; never assume cross-scanner fingerprint compatibility.
- Auto-merge only on strong evidence; send uncertain candidates to review.
- Distinguish duplicates from related findings and code duplication.
- Make imports idempotent so retries create no extra records.
- Preserve original severities, locations, and messages; aggregate at the canonical layer only per explainable policy.
- Never auto-close findings when one source stops reporting or a report is missing.
- Track raw findings, unique canonical findings, duplicate candidates, and import completeness separately.
- Version normalization, rule mappings, and matching algorithms; support audited merges and splits.

Effective deduplication lets teams see the true number of issues requiring action without losing evidence from individual tools. Separating source findings from canonical findings, normalizing identities, merging only with strong evidence, and keeping separate statuses/provenance helps continuous inspection prevent double counting while protecting independent risks. Combined with idempotent imports, precision/recall testing, and transparent dashboards, Quality Gates rest on far more reliable data.
