# Source-Controlled Updates to Scanning Tools and Inspection Data

In the **DEVSECOPS_PIPELINE_SECURITY** module, security scanning outcomes depend directly on the scanner version, plugins, rule sets, policy bundles, and vulnerability data loaded at inspection time. An unchanged scanner using an updated vulnerability database can surface new findings; a new rule pack can alter analysis behavior; a swapped plugin can execute arbitrary code inside runners; and a new scanner release can change report schemas or gate logic. Therefore, updating tools and inspection data is part of the software supply chain and requires source control, integrity verification, compatibility testing, and audit evidence.

Never let each job download the latest scanner or rule database directly from the Internet and run it immediately inside release pipelines. Doing so makes results across builds non-reproducible, creates vectors for update substitution, and can silently alter release decisions without review. Instead, organizations must define authorized update sources, pin versions/digests, store queryable snapshots, roll out in stages, and maintain rollback capability.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish scanner binaries/images, plugins, rule sets, policy bundles, and vulnerability intelligence data.
- Define official sources, mirrors, and verification mechanisms for each update type.
- Pin scanners/tools by version and digest; verify signatures or release origins prior to use.
- Manage snapshots of vulnerability databases, rule sets, and policies to explain scan results.
- Assess freshness, update latency, and the impact of new data on security gates.
- Test updates in staging/test environments before broad rollout.
- Design rollbacks, exceptions, and response workflows when an update source is compromised.
- Retain evidence of source, version, digest, timestamps, and update decisions.

## 1. Which Components Require Update Governance?

A scanning system typically comprises multiple independent components. Recording only the scanner version is insufficient to reproduce results.

| Component | Contents | Risk of Uncontrolled Updates |
|---|---|---|
| Scanner engine | Binary, container image, or analysis service for source/images/APIs | New executable code, changed parsers, rule execution, or report schemas. |
| Plugins/extensions | Modules extending ecosystem, framework, or file format support | Plugins can execute code inside runners and access files and networks. |
| Rule sets | SAST, IaC, secret, container, or configuration rules | New findings, changed severities, false positives, or dropped rules. |
| Vulnerability database | CVEs, advisories, package metadata, exploitability, and severity | SCA/image scan outcomes shift due to new or inaccurate data. |
| Malware/signature database | Signatures detecting malicious files or behaviors | May miss new threats or raise false alerts if feeds break. |
| License policy data | License identifiers, exceptions, and policy classifications | Package distribution decisions can change unexpectedly. |
| Policy bundle | Severity thresholds, allowlists/denylists, exceptions, and gate logic | Directly changes pass/fail verdicts or release conditions. |
| Scanner configuration | Profiles, include/exclude patterns, timeouts, targets, and auth contexts | Shifts coverage or aggressiveness unnoticed. |
| Runtime/browser/toolchain | Browser engines, parsers, OS packages, and supporting runtimes | Changes scan behavior, compatibility, or the scanner's own attack surface. |

These components follow different release cadences and trust models. Scanner images release by version; vulnerability feeds may update multiple times daily; policy bundles change via internal decisions. Govern each component appropriately while giving all of them explicit identities and history.

## 2. Why Must Update Sources Be Managed?

Scanners and their data typically run in environments permitted to read source, packages, artifacts, and reports. If an update source is hijacked, malicious payloads can execute inside runners or poisoned data can cause security gates to make wrong decisions.

Key risks:

- **Tool substitution:** scanner images or binaries swapped while retaining the same tag/version.
- **Plugin compromise:** new plugins executing scripts or fetching extra code during scans.
- **Rule tampering:** malicious rules reading out-of-scope files, exfiltrating data, or suppressing critical flaws.
- **Feed poisoning:** fake advisories, altered severities, or corrupted package metadata skewing SCA results.
- **Policy drift:** thresholds or suppressions shifting without approval.
- **Uncontrolled freshness:** concurrent jobs pulling different snapshots, yielding inconsistent results for the same commit.
- **Rollback failure:** inability to revert to prior database/rule versions when an update breaks.
- **Source ambiguity:** inability to verify whether an update came from the vendor, a mirror, or an unapproved URL.

Source governance means more than using HTTPS. TLS protects transit to an endpoint; it does not prove the payload was published by the legitimate vendor or maintainer. Combine source allowlists, signatures/checksums where available, immutable digests, auditing, and content checks.

## 3. Building an Authorized Update Source Inventory

Before configuring automated updates, inventory every component. Never reuse one generic domain allowlist across all scanners and data types.

A source record should include:

- Product/component name and downloaded content type.
- Upstream vendor or maintaining organization.
- Official repository, registry, feed endpoint, or release channel.
- Authorized namespaces/projects and hostnames.
- Authentication, TLS, and provided signature/checksum mechanisms.
- Integration owner and responsible operations team.
- Update cadence, criticality, and freshness target.
- Mirroring/caching workflow and internal snapshot storage location.
- Vendor security advisory or incident notification channels.
- Revocation, quarantine, and fallback procedures.

Valid sources include vendor container registries, signed release repositories, official vulnerability feeds, internal rule pack repositories, or managed mirrors. Verify exact source names against current product documentation; never infer endpoints from lookalike domains or unofficial blog posts.

### Allowlists and Redirect Controls

Permit scanner updaters to reach only approved endpoints. If vendors use CDNs or redirects, pre-identify required secondary domains and validate certificates/hostnames. Never blindly follow redirects to arbitrary hosts. Block direct Internet egress from runners when policy mandates routing updaters through internal proxies/mirrors.

When vendors change endpoints, perform change review and update allowlists deliberately. Never fix connectivity failures by opening broad domain wildcards or disabling TLS verification.

## 4. Verifying Scanner Integrity and Provenance

Scanner engines, plugins, and supporting browsers/runtimes are executable code. Verify release origin and contents before introducing updates to runners.

Reference verification sequence:

1. Fetch the release from an approved repository/registry.
2. Record version, release ID, platform, and binary/image digest.
3. Verify vendor or publisher signatures where available.
4. Verify certificate identity, key fingerprint, or signer against trust policies.
5. Compare checksums against values retrieved via an appropriately trusted channel.
6. Review release notes, changelogs, and security advisories.
7. Inspect SBOM/provenance if published by the provider.
8. Scan the scanner image/binary itself against internal policies.
9. Store the verified artifact in an internal mirror or artifact store.
10. Allow runners to use only approved digests.

A checksum fetched alongside the file from the same endpoint detects only transit corruption; if that endpoint is compromised, both file and checksum can be forged. Signatures must be verified using independently managed trust anchors. When a vendor provides no signatures, document the limitation and apply compensating controls such as official release channels, TLS, digest pinning, review, and audited mirrors.

### Pin by Digest Rather Than Mutable Tags

For containerized scanners, prefer digest references:

    registry.example.internal/security/scanner@sha256:<APPROVED_IMAGE_DIGEST>

Version tags aid human readability and lookup, yet tags can move if registries allow overwriting. Digests must be captured from verified images and stored in reviewed runner configs or pipeline templates.

For binaries, store SHA-256 or equivalent digests alongside version and download source. For plugins, pin package versions and integrity hashes; when plugins distribute as source, pin commit SHAs and verify repositories/tags per policy.

## 5. Updating Vulnerability Databases and Advisory Feeds

Vulnerability databases map packages/versions to CVEs, vendor advisories, affected ranges, severities, and exploitability intelligence. Data arrives from multiple sources and updates continuously.

A data snapshot should record:

- Feed/provider name and data type.
- Database version, sequence number, or snapshot ID if supplied.
- Upstream release timestamp and mirror ingestion timestamp.
- Scanner import/activation timestamp.
- Archive/database bundle digest.
- Signature or checksum and verification outcome.
- Schema version and importer version.
- Supplementary feeds or internal mappings merged.
- Import status, validation outcome, and record count.

Not every feed supplies signatures or sequence numbers. Where absent, rely on official source metadata, TLS, internal snapshot digests, ingestion logs, and review workflows. Document actual assurance levels rather than claiming all feeds are signed.

### Data Sources and Advisory Differences

Sources such as NVD, OSV, GitHub Security Advisories, and vendor advisories can differ in publication timing, affected version syntax, severity scores, and package identifiers. Never merge them while erasing source attribution.

When merging feeds:

- Preserve provider/source references on every record.
- Normalize package identities while keeping original identifiers.
- Record publication date, modification date, and mirror receipt time.
- Deduplicate conflicting records using explicit precedence rules.
- Never overwrite vendor-specific advisories with generic records if affected range accuracy would be lost.
- Record internal severity calculations and supplementary exploitability data.

Scanners must be able to explain which record/feed produced a finding. When an advisory is revised, findings can be re-evaluated without guessing which database version was used.

## 6. Freshness and Data Latency

Fresh data surfaces newly disclosed vulnerabilities, yet continuous unthrottled updates can destabilize pipelines. Define freshness targets based on application criticality and data type.

Timestamps to distinguish:

- **Upstream published time:** when the provider published the snapshot/advisory.
- **Mirror received time:** when internal systems received the data.
- **Verified time:** when checksums/signatures and origin passed verification.
- **Imported time:** when the scanner ingested the data.
- **Activated time:** when the snapshot became active for scans/gates.
- **Scan time:** when the artifact/source was inspected.

Freshness does not simply mean "the scanner just ran." A scanner can run today using a database several days old. Reports must record database snapshot/version and activation time.

### Setting Freshness Targets

Example operational targets to tailor by organizational risk:

| Data Type | Reference Target | Controls |
|---|---|---|
| Critical vendor advisories | Ingest and evaluate urgently per incident SLA | Dedicated alerts; do not wait for routine sync cycles. |
| Primary vulnerability feeds | Update on short schedules and monitor lag | Monitored mirror, snapshot IDs, and stale alerts. |
| Malware signatures | Per vendor cadence and environment needs | Source verification, import validation, and rollback. |
| SAST rule packs | Periodic updates via testing | Regression corpus and rule diff reviews. |
| Policy bundles | Release strictly via change approval | Immutable versions, reviews, and controlled rollouts. |
| Scanner engines | Per release/security advisories and compatibility | Digest pinning, canarying, regression tests, and rollback. |

Never apply one SLA across all sources. Critical feeds may need hour-level freshness; stable rule packs may follow release cycles. Targets need owners and measurement from upstream publication to activation.

## 7. Managing Rule Sets and Policy Bundles

Rule sets and policy bundles directly shift findings and gate verdicts. Distinguish clearly:

- **Detection rules:** how patterns or behaviors are matched.
- **Vulnerability intelligence:** data on packages, CVEs, affected ranges, and exploitability.
- **Policies:** how organizations evaluate findings and decide pass/fail/exception.
- **Suppressions/allowlists:** scoped, time-bound exemptions.
- **Scanner profiles:** scope, modes, timeouts, and execution flags.

A new rule can increase findings; a policy edit can promote warnings to blockers; a suppression can hide findings from gates. Therefore, review and version these changes independently.

### Managing Policy as Code

Store policies in protected repositories guarded by branch protections, CODEOWNERS, and peer reviews. Each change should specify:

- Objective and scope description.
- Added, modified, or removed rule/policy IDs.
- Before/after sample findings and repository impact.
- Positive/negative test cases.
- Modified exceptions and suppressions.
- Proposer, reviewers, and approver.
- Release version and effective date.
- Rollback reference.

Never let PR workflows modify production policies and self-approve using the modified policy. Policy releases need separate permissions and approvals from normal source changes.

## 8. Testing Rule and Database Updates Before Activation

A new snapshot can introduce valid findings while also triggering mass false positives due to schema changes, package mapping edits, or rule bugs. Run updates against a known sample set before broad rollout.

A regression corpus should contain:

- Source code with confirmed findings.
- Clean source code to measure false positives.
- Packages/versions with known advisories.
- Unaffected packages to verify affected range precision.
- IaC manifests with both risky and compliant configurations.
- Synthetic fake secrets to validate secret scanners.
- Container images containing vulnerable packages and patched images.
- Malformed files or edge-case inputs to stress parsers.

Evaluate:

- Newly added and disappeared findings.
- Severity/confidence shifts.
- Known false positives/false negatives.
- Scan duration and resource consumption.
- Schema/report format compatibility.
- Gate outcomes under active policies.
- Import errors, missing records, or anomalous data.

Never use a tiny test suite to claim a scanner has zero false negatives. Regression corpora verify known behaviors; diverse data, reviews, and independent testing remain essential.

## 9. Phased Rollouts

Avoid updating scanners, rule sets, and policies across all repositories simultaneously if changes could impact releases. Roll out in phases to observe effects.

Reference process:

1. **Lab:** deploy the new snapshot to a test environment and run the regression corpus.
2. **Shadow:** run alongside the current version without using new results to block releases.
3. **Canary:** apply to a subset of repositories or projects with participating owners.
4. **Evaluate:** compare findings, runtime, false positives, gate impact, and coverage.
5. **Approve:** security/tool owners and impacted teams approve activation.
6. **Broad rollout:** deploy in batches while monitoring errors and freshness.
7. **Retire old version:** retain prior snapshots as long as needed for reproducibility and rollback.

Critical advisories may require faster activation than normal cycles. Use a pre-defined emergency update path: source verification, minimal smoke testing, emergency approval, and post-deploy audit. Never skip integrity checks for speed.

## 10. Controlling Plugins and Extensions

Plugins can execute inside the same process or container as the scanner with access to source, reports, tokens, or filesystems. Treat plugins as executable code requiring the same review as critical dependencies.

Controls:

- Allow plugins only from approved vendors/repositories.
- Pin versions, digests, or commit SHAs.
- Verify signatures/checksums where available.
- Review requested permissions, network access, filesystem access, and hooks.
- Inspect transitive dependencies and licenses.
- Sandbox plugins where architecture supports it.
- Separate experimental plugins from release scanners.
- Record plugin inventories and versions in scan records.
- Monitor plugin maintainer advisories/compromise notices.

Never auto-fetch the latest plugin at scanner startup. If a plugin is revoked or its source compromised, quarantine the plugin, identify all jobs that loaded it, and evaluate source/reports it could have accessed.

## 11. Updating Scanner Engines and Supporting Runtimes

New scanner releases can patch parser vulnerabilities, add languages, change report schemas, or alter rule engines. Upgrades can also break plugin compatibility or increase scan times.

Before upgrading:

- Read release notes, security advisories, and breaking changes.
- Verify image/binary digests and signers.
- Inspect scanner SBOM/provenance if provided.
- Check CVEs inside the scanner and its runtime/browser engines.
- Verify plugin/API compatibility.
- Run the regression corpus and test report parsers.
- Benchmark performance on representative workloads.
- Review memory/CPU limits and timeouts.
- Plan config migrations and rollback paths.

For containerized scanners, pin base images and image digests. For runner-installed scanners, prefer dedicated tool images or managed packages rather than installing global packages from the Internet per job.

### Never Update Scanners Mid-Scan

A job must use a consistent engine, rule set, and database snapshot throughout its run. If an updater overwrites database files while a scanner analyzes inputs, results become inconsistent or non-reproducible. Activate new snapshots for new jobs; never mutate data actively read by running jobs.

## 12. Internal Snapshots and Mirrors

Mirrors reduce upstream load, control egress, and retain historical data to reproduce scans. Mirrors must store immutable snapshots rather than overwriting a single mutable directory.

A snapshot record should capture:

- Provider and feed/repository ID.
- Upstream release/version/sequence if available.
- Archive or database bundle digest.
- Receipt, verification, import, and activation timestamps.
- Tool/importer version and schema version.
- Record count checks, schema validation, and regression test results.
- Actor/workload performing the update.
- State: `current`, `previous`, `quarantined`, or `revoked`.

Runners should read only activated snapshots. Updaters hold write permissions strictly to a staging area; only after verification and approval does a snapshot promote to read-only scanner access. Never allow PR jobs to write or alter databases used by release scans.

### Replication and Caching

When replicating snapshots across regions, verify digests at every destination. Cache keys must bind to snapshot ID/digest rather than `latest`. During mirror outages, fall back to the newest snapshot still permitted by freshness policy or halt gates; never fall back to arbitrary URLs.

## 13. Managing Policy Versions and Scan Results

Reports need sufficient metadata to explain why findings appeared or vanished. Record at minimum:

- Scanner engine version and image/binary digest.
- Plugin/extension names, versions, and digests.
- Rule pack version/digest.
- Vulnerability database snapshot ID/digest and activation time.
- Policy bundle version/digest.
- Scanner profile/config version.
- Source commit or artifact digest.
- Scan start/end times and runner identity.
- Report schema/version and completion status.
- Gate decision and exception references.

Recording only scanner version without database/rule/policy versions makes it impossible to reproduce results accurately when those components update independently.

### Distinguishing Finding Changes from Code vs. Intelligence

When new findings emerge, determine the cause:

- Source/dependencies/artifacts changed.
- Vulnerability database added advisories or updated affected ranges.
- Rule pack changed.
- Policy thresholds or suppressions changed.
- Scanner engine changed parsers or analysis logic.

Retain diffs between snapshots explaining why findings were added, removed, or re-rated. This prevents blaming innocent commits or overlooking new advisories when source remained static.

## 14. Freshness Gates and Handling Stale Data

Stale vulnerability databases risk missing recent flaws; stale policy bundles fail to enforce current rules. Implement dedicated freshness gates.

Policy examples:

- Critical advisory feed exceeds freshness target: raise urgent alert and verify fallback source.
- Vulnerability database exceeds maximum age: block production releases if policy mandates fresh data.
- Rule pack below baseline version: require update before scanning.
- Policy bundle lacks valid signature/approval: reject usage.
- Snapshot import failure or missing data: mark `unavailable`, never treat as clean scan.

Age limits must be tuned per source and risk level rather than picking one arbitrary hour count system-wide. Clarify whether freshness is measured from upstream publication or modification time; avoid mistaking a mirror re-fetching unchanged data for an actual upstream update.

### During Upstream Outages

When upstream feeds are unreachable, use the latest verified snapshot within policy freshness limits. Reports must disclose snapshot age and feed status. Once limits expire, halt mandatory gates or require time-bound exceptions. Never present stale data as a fresh update.

## 15. Distinguishing Update Errors from Valid Finding Shifts

A new snapshot can cause findings to spike. That does not automatically signify an error: new feeds add CVEs or broaden affected ranges. Conversely, sudden drops can stem from deleted rules, truncated feed imports, or broken mappings.

When metrics shift sharply:

1. Compare snapshot IDs/digests and upstream timestamps.
2. Inspect import logs, record counts, and schema validation.
3. Diff findings by package/rule/CVE before and after.
4. Inspect changes to severity, affected ranges, and package identifiers.
5. Cross-check against vendor advisories or independent feeds.
6. Re-run the regression corpus and representative sample scans.
7. Attribute the shift to data, rules, engine, or policy.
8. If feed poisoning or import corruption is suspected, quarantine the snapshot and keep the prior one active.

Never auto-downgrade severities or mass-suppress findings just to restore green pipelines. Gate-impacting shifts require explanation and review.

## 16. Controlled Automated Updates

Automation can fetch release metadata, detect new versions, open pull requests, and run regression tests. However, avoid letting automation alter production scanners/policies unverified and unapproved.

Automation can:

- Check new releases from allowlisted sources.
- Download into a staging mirror.
- Verify signatures/checksums and compute digests.
- Produce immutable snapshots.
- Run scanner regression corpora and compatibility suites.
- Diff finding/gate impact against the active snapshot.
- Open pull requests updating version/digest/policy references.
- Alert on stale feeds or vendor security fixes.
- Promote post-approval per rollout policy.

Automation must not:

- Accept arbitrary `latest` tags or unverified URLs.
- Bypass signature/checksum failures.
- Auto-edit suppressions to lower findings.
- Grant updater jobs registry-admin or runner-admin rights.
- Mutate databases actively read by release jobs.
- Delete prior snapshots immediately after updating.
- Report PASS when updaters or import jobs fail.

### Separating Updaters from Scanner Jobs

Updaters hold write permissions to staging snapshots; scanner jobs hold read-only access to activated snapshots. Separating these roles prevents scanned source code from altering the intelligence scanners use to make gate decisions.

## 17. Example Controlled Snapshot Update Workflow

The shell example below illustrates verifying a digest against an approved value prior to promoting a snapshot. This is a pseudoworkflow; download, signature verification, and import commands must use official product tooling.

    set -euo pipefail

    UPDATE_SOURCE="https://feeds.example.internal/security/dbundle.tar"
    STAGING_FILE="staging/dbundle.tar"
    EXPECTED_SHA256="REPLACE_WITH_APPROVED_DIGEST"

    ./trusted-tools/fetch-approved-feed \
      --source "$UPDATE_SOURCE" \
      --output "$STAGING_FILE"

    printf '%s  %s\n' "$EXPECTED_SHA256" "$STAGING_FILE" | sha256sum --check

    ./trusted-tools/validate-feed \
      --input "$STAGING_FILE" \
      --schema approved-schema.json

    ./trusted-tools/import-to-versioned-snapshot \
      --input "$STAGING_FILE" \
      --staging-id "snapshot-candidate"

    ./trusted-tools/run-scanner-regression \
      --snapshot "snapshot-candidate" \
      --corpus "security-regression-corpus"

    ./trusted-tools/promote-snapshot \
      --snapshot "snapshot-candidate" \
      --approval "CHANGE_APPROVAL_ID"

Here, expected digests must come from independently verified channels or approved release records. When feeds lack official checksums/signatures, never compute `EXPECTED_SHA256` from the just-downloaded file and call it origin verification; document the gap and apply compensating controls. Import/regression/promote tools must be pinned and protected; approval IDs must be verified by the control plane rather than trusted as job-supplied strings.

## 18. Rolling Back Scanners, Rule Sets, and Databases

Prepare rollbacks before updating. If an update crashes scanners, breaks report schemas, triggers mass false positives, or drops advisories, revert to a known-good snapshot.

Requirements:

- Retain at least one prior verified snapshot.
- Retain matching scanner image/binary digests and plugin versions.
- Retain compatible policy bundles and config versions.
- Document dependencies across scanner engine, rule schema, and database schema.
- Maintain approved commands/automation to reactivate prior snapshots.
- Verify report parsers and gates after rollback.
- Record the exact scan window impacted.
- Re-scan affected artifacts/releases if gate verdicts could have been wrong.

Never roll back vulnerability databases merely to make valid findings disappear. Rollbacks recover from technical defects or untrusted data; legitimate advisories still require remediation or controlled exceptions.

If a feed is suspected of poisoning, keep it quarantined for forensics rather than deleting evidence. Identify all reports and releases that consumed the affected snapshot.

## 19. Responding When an Update Source Is Compromised

When vendors announce a compromise, signatures fail, digests shift unexpectedly, or rules/feeds act suspiciously, treat it as a supply-chain incident:

1. Halt promotion of the suspect snapshot or scanner version.
2. Quarantine the package/image/feed while preserving digests, signatures, metadata, and logs.
3. Verify advisories through independent channels and official vendor notices.
4. Identify updater identities, runners, and repositories that received the payload.
5. Identify every scanner job that loaded the plugin/tool/feed.
6. Inspect network egress, file accesses, and secrets readable by updaters/scanners.
7. Revoke potentially exposed tokens/credentials.
8. Revert to verified scanners/snapshots if safe and permitted by policy.
9. Re-run critical scans using trusted data; re-evaluate impacted release decisions.
10. Update allowlists, trust anchors, mirrors, and review workflows.
11. Record incident reports, affected artifacts/reports, and preventive actions.

If scanners could read sensitive source or reports, assess potential data exfiltration. Do not simply swap image digests and declare the incident closed.

## 20. Managing Policy and Suppression Changes

Policies directly govern release verdicts. Changes to thresholds, severity mappings, allowlists, suppressions, or exceptions must be treated as broad-impact security changes.

Review workflow:

- Record policy ID/version and diff contents.
- Describe impacted findings or workflows.
- Run policy tests against sample finding suites.
- Compare before/after gate decisions.
- Verify exceptions were not unintentionally broadened or extended.
- Require independent reviewers for critical/release policy changes.
- Sign or publish immutable policy bundles.
- Canary changes and preserve audit logs.
- Maintain rollback references and exception expiries.

Never let scanner updaters rewrite policies simply because a vendor adjusted severity ratings. Vendor ratings are inputs; organizational acceptance policies still require owners and approvals.

## 21. Update Reporting and Auditing

Each update must generate a record answering what changed, where it came from, who approved it, how it was tested, and which pipelines consumed it.

An update record should capture:

- Component type/name and old/new versions.
- Upstream source, repository/feed ID, and release reference.
- Before/after digests, signatures/signers, and verification outcomes.
- Snapshot ID, schema version, and receipt/import/activation timestamps.
- Related scanner/plugin/rule/policy versions.
- Regression corpus version and test outcomes.
- Finding/gate impact summary.
- Change request, owner, reviewers, and approvers.
- Rollout group, activation timestamp, and rollback reference.
- Scan runs consuming the new version.

Store audit logs independently of updaters and runners. Prevent updaters from deleting snapshot history or altering historical scan reports. To keep past reports reproducible, retain corresponding scanner/data/policy snapshots aligned with artifact retention windows.

## 22. Operational Metrics

Monitor update quality and reliability:

- Age of vulnerability databases and rule packs relative to freshness targets.
- Latency from upstream publication to mirror receipt, verification, and activation.
- Percentage of updates with verified signatures/checksums/provenance.
- Count of quarantined or rolled-back updates.
- Counts of import failures, schema mismatches, and regression failures.
- Shifts in findings/severities/gate decisions per update.
- Percentage of scanner jobs logging complete engine, plugin, rule, database, and policy versions.
- Count of jobs fetching directly from upstream instead of approved mirrors.
- Count of exceptions caused by unavailable or stale scanners/feeds.
- Turnaround time for emergency security updates.

Never hit freshness targets by skipping integrity checks. A brand-new unverified feed can pose greater danger than an older snapshot still within policy bounds. Track freshness and trust status together.

## 23. Checklist for Source-Controlled Updates of Tools and Inspection Data

- [ ] Inventory exists for scanner engines, plugins, rule sets, vulnerability feeds, policy bundles, and supporting runtimes.
- [ ] Each item has allowlisted upstreams/repositories/feeds, an owner, and an update workflow.
- [ ] Redirects, TLS, certificates, and network egress are restricted; no arbitrary endpoints.
- [ ] Scanner binaries/images are pinned by version and digest; signatures/checksums verified per source support.
- [ ] Plugins are pinned, reviewed for permissions/dependencies, and never auto-fetch `latest` at runtime.
- [ ] Vulnerability snapshots record provider, ID/version, digest, schema, receipt/import/activation times, and verification status.
- [ ] Rule/policy bundles use immutable versions, peer review, test cases, and independent approvals.
- [ ] Freshness targets are defined per source/risk; stale/unavailable states are surfaced clearly.
- [ ] Updaters write to staging; scanners read only activated snapshots.
- [ ] Regression corpora check findings, false positives, schemas, performance, and gate impact.
- [ ] Rollouts use lab, shadow/canary, approvals, and monitoring prior to broad activation.
- [ ] Scanner/data/policy versions are recorded in every scan report.
- [ ] Snapshots never mutate mid-run during an active scan.
- [ ] Prior snapshots, scanner images, and policy references are retained for rollback.
- [ ] Suspected compromised sources are quarantined; related credentials and scan runs are reviewed.
- [ ] Independent audits log source, digest, signer, approval, activation, and consuming scan runs.
- [ ] Exceptions for stale feeds or unavailable scanners have owners, rationales, compensating controls, and expiries.

If an item is unmet, record the component, source, snapshot/version, impact on scans and gates, owner, and remediation deadline. Prioritize updates capable of executing code in runners, altering release policies, or blinding critical vulnerability detection.

## Conclusion

Updating scanners and inspection data modifies the security supply chain. Govern engines, plugins, rule sets, vulnerability databases, and policies distinctly; enforce approved sources, pin digests, verify signatures/checksums where available, store immutable snapshots, and record activation timestamps. Updates must pass regression tests, shadow/canary stages, and approvals with ready rollbacks; every report must record exact tool, rule, database, and policy versions to explain outcomes. Measuring freshness alongside integrity and provenance lets pipelines adopt new intelligence rapidly without sacrificing consistency, auditability, or security gate trustworthiness.
