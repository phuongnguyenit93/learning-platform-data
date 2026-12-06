# Re-Evaluating Scan Results When Vulnerability Databases Change

Dependency scan results reflect what the scanner knew at the moment it ran. A package may show zero vulnerabilities today, yet tomorrow an advisory database adds a new CVE or revises affected version ranges. Conversely, an advisory may be withdrawn, change severity, or update its affected range. Therefore, an old report is never a permanent security verdict for the same product.

This lesson belongs to the **Supply Chain Checks** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, caches, secrets, merge requests, and release environments to automate secure software delivery workflows. This lesson focuses on re-evaluating dependencies and previously built products when vulnerability databases change, preserving scan data provenance, and feeding updated results into release decisions.

## Objectives

After this lesson, you will be able to:

- Explain why the same dependency can yield different scan results over time.
- Distinguish advisory database updates, scanner upgrades, rescanning, and rebuilding products.
- Re-evaluate existing SBOMs or packages without rebuilding when the goal is solely refreshing vulnerability assessments.
- Design scheduled pipelines to rescan dependencies using updated advisory data.
- Record scanner versions, database update timestamps, and artifact/SBOM identifiers.
- Compare new findings, known findings, fixed findings, and withdrawn advisories.
- Handle cases where a scanner cannot update its database or scan data becomes stale.
- Apply consistent policies across merge requests, default branches, and releases.
- Retain auditable reports, evidence, and exception decisions.

## 1. Why Can Scan Results Change Over Time?

Scanners analyze dependencies by matching package names, versions, and sometimes additional metadata against vulnerability data. Data sources may aggregate multiple advisory feeds, such as vendor databases, NVD, GitHub Security Advisories, OSV, or ecosystem-specific feeds. Mapping rules and support vary by scanner and version.

Results change whenever input intelligence changes, even if source code and packages remain untouched.

| Change in Advisory Data | Potential Impact on Results |
| --- | --- |
| New CVE/advisory published | A dependency previously reporting no findings is now flagged vulnerable |
| Affected version range corrected | Packages may be added to or removed from the affected list |
| Severity or CVSS updated | Risk level and gate decisions may change |
| Patched version added | Finding shifts from unfixed to having a fix |
| Advisory withdrawn or marked invalid | Finding may be closed, downgraded, or dropped from new results |
| CVE/GHSA/OSV aliases added | Two previously separate records are recognized as the same issue |
| Package or ecosystem metadata updated | Scanner maps dependencies more accurately or differently |

Example: `library-x` version `1.4.2` was scanned on May 1 with no findings. On May 8, a new advisory confirms the range `1.2.0` to `1.5.0` is vulnerable. Rescanning the exact same SBOM with the updated database flags `1.4.2` as vulnerable even though the source commit and binary never changed.

This does not mean the product changed. What changed is our understanding of the product's risk.

## 2. Distinguishing Four Types of Changes

When new results differ from old results, identify precisely which factor changed:

| Change Type | What Input Changed | Is a Rebuild Needed? |
| --- | --- | --- |
| Advisory refresh | Vulnerability advisory database | No, if re-evaluating the exact same SBOM/package |
| Scanner upgrade | Engine, detection logic, or scanner schema | Usually no rebuild needed; rerun the new scanner on the same inputs |
| Dependency/source update | Lockfile, source code, or dependency tree | Requires a new build/SBOM because product components changed |
| Artifact rebuild | Toolchain, build process, or build environment | May produce a different binary; requires re-testing and re-verifying the new artifact |

Avoid rebuilding solely to refresh advisory assessments if existing packages and SBOMs accurately represent the product under evaluation. Rebuilding can alter binaries, timestamps, dependency resolution, or metadata, making it impossible to isolate the database update's impact.

Conversely, if dependencies were upgraded, lockfiles changed, or the product was repackaged, generate a new SBOM and evaluate that new SBOM. Never use scan results from an older build to claim a new build is safe.

## 3. Data Model to Retain for Re-Evaluation

A useful vulnerability report must bind to both the product and the scan timestamp. Storing only a list of CVEs without artifact, SBOM, and scanner identifiers makes comparing runs difficult.

Record at minimum:

| Field | Example | Why Needed |
| --- | --- | --- |
| Project and pipeline | Project ID, pipeline ID | Traces the job that generated the SBOM and report |
| Commit/tag | SHA or `v3.2.0` | Identifies source revision |
| Artifact identity | Package version, checksum, container digest | Identifies the exact evaluated product |
| SBOM identity | SHA-256 of the CycloneDX/SPDX file | Proves input components remained unchanged |
| Scanner | Engine name and version | Explains differences due to scanner behavior |
| Advisory database | Source, revision/timestamp if available | Captures vulnerability intelligence at scan time |
| Scan time | UTC timestamp | Compares freshness of results |
| Policy version | Policy commit or version | Explains pass/fail decisions |
| Report checksum | SHA-256 of the report | Protects evidence integrity |

Not all scanners expose database revisions identically. If a tool provides no revision ID, record the database update timestamp, published scanner metadata, and scanner version. Never fabricate a fake revision ID to fill a gap.

## 4. SBOMs Are Suitable Inputs for Rescanning

A Software Bill of Materials (SBOM) describes the software components inside a product. SBOMs typically contain package names, versions, Package URLs (PURLs), dependency relationships, licenses, and other metadata. Common formats include CycloneDX and SPDX.

When a product has not changed, the SBOM generated from that exact artifact can be reused to run scanners against a newer advisory database. This separates two questions:

1. Which components make up the product?
2. Given current vulnerability intelligence, what risks do those components carry?

Example SBOM generation step for an artifact:

```yaml
stages:
  - package

create_sbom:
  stage: package
  script:
    - ./ci/build-release.sh
    - ./ci/create-sbom.sh dist/app.tar.gz --format cyclonedx --output dist/sbom.cdx.json
    - (cd dist && sha256sum app.tar.gz sbom.cdx.json > SHA256SUMS)
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/sbom.cdx.json
      - dist/SHA256SUMS
    expire_in: 1 week
```

`create-sbom.sh` is an illustrative wrapper for a project-appropriate SBOM tool. The SBOM must be generated from the actual artifact or sufficiently trustworthy build metadata representing it. An SBOM derived solely from the source tree can miss dependencies added during packaging or in runtime images.

Store the SBOM checksum alongside the artifact checksum so later rescans can confirm identical inputs. If an SBOM was altered or generated from a different commit, rescan results no longer attest to the original product.

## 5. Rescanning the Same SBOM with a New Advisory Database

Rescanning runs a scanner against the same SBOM or artifact using newer advisory data. Such pipelines do not need to re-run builds, full test suites, or deployments.

Example job structure using a scanner wrapper:

```yaml
stages:
  - security

rescan_existing_sbom:
  stage: security
  script:
    - (cd dist && sha256sum -c SHA256SUMS)
    - ./ci/update-advisory-db.sh
    - ./ci/scan-sbom.sh dist/sbom.cdx.json --output gl-dependency-scanning-report.json
    - ./ci/validate-scan-report.sh gl-dependency-scanning-report.json
    - ./ci/write-scan-metadata.sh > scan-metadata.json
  artifacts:
    reports:
      dependency_scanning: gl-dependency-scanning-report.json
    paths:
      - gl-dependency-scanning-report.json
      - scan-metadata.json
    expire_in: 30 days
```

This example assumes the SBOM and `SHA256SUMS` were fetched into `dist/` from release storage. If they come from an earlier job in the same pipeline, declare `needs:artifacts` for that job. The scripts shown are repository wrappers. The scanner must output a report matching the schema supported by your GitLab version; a filename and `dependency_scanning` key cannot turn arbitrary JSON into a valid report. If GitLab's built-in scanner manages advisory database downloads automatically, use its native configuration rather than adding unsupported update commands.

The job must verify checksums prior to scanning to confirm the SBOM matches retained evidence. `update-advisory-db.sh` must confirm a successful update and fail if the feed is unreachable, unless policy explicitly permits a controlled offline mode.

Advisory sources are also supply chain inputs. Pull databases only from official sources or governed internal mirrors; verify TLS and signatures/checksums where provided, and restrict write permissions to the database directory. Never download arbitrary database files from URLs supplied by MR contents or untrusted variables.

## 6. How Does Rescanning Artifacts Differ from Rescanning SBOMs?

Scanning an SBOM is typically fast and evaluates declared/captured dependencies. Scanning an artifact or container image can also detect bundled components, OS libraries, binaries, or packages absent from the initial SBOM.

| Scanner Input | Suitable Detection | Limitations |
| --- | --- | --- |
| Lockfile | Declared/resolved ecosystem dependencies | May omit runtime or base-image packages |
| Source tree | Source-level dependencies and structures supported by the scanner | May miss components introduced only after build |
| SBOM | Component inventory of the product | Quality depends on completeness and accuracy of the SBOM |
| Container image | OS packages, libraries, and image components | Requires registry access and image format/ecosystem support |
| Binary/archive | Components identifiable within packaged files | Some dependencies are hard to identify without metadata |

When an advisory database changes, pick the right input for the question at hand. To re-evaluate dependencies in an already-released version, prefer scanning that release's SBOM or artifact. To catch new dependencies in a source branch, run the build/SBOM pipeline for the current commit.

## 7. Creating Scheduled Pipelines to Refresh Evaluations

Pipelines triggered on push or merge request evaluate advisory data only as of that run's timestamp. When advisory databases update later, do not expect GitLab to re-run every historical pipeline automatically. Design scheduled rescans or event triggers from advisory management systems.

Example job running in a scheduled pipeline:

```yaml
stages:
  - security

scheduled_dependency_rescan:
  stage: security
  script:
    - mkdir -p release
    - ./ci/fetch-current-release-sbom.sh --output release/sbom.cdx.json
    - ./ci/update-advisory-db.sh
    - ./ci/scan-sbom.sh release/sbom.cdx.json --output gl-dependency-scanning-report.json
    - ./ci/evaluate-security-policy.sh gl-dependency-scanning-report.json
    - ./ci/write-scan-metadata.sh > scan-metadata.json
  artifacts:
    reports:
      dependency_scanning: gl-dependency-scanning-report.json
    paths:
      - gl-dependency-scanning-report.json
      - scan-metadata.json
    expire_in: 90 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

This job illustrates the pattern. Scheduled pipelines must be configured in GitLab and run with appropriate permissions to read release SBOMs/packages. If release SBOMs live in a Package Registry or object storage, `fetch-current-release-sbom.sh` must verify checksums and versions before scanning.

### Choosing Rescan Frequency

Rescan frequency depends on risk level and advisory feed velocity:

| Product Tier | Example Policy |
| --- | --- |
| Critical Internet-facing services | Daily scans or triggered on major new advisories |
| Internal applications | Weekly scans and at release time |
| Low-churn tools still deployed | Periodic scans aligned with risk acceptance windows |
| End-of-life releases | Retain final results, mark support status, and distinguish from active releases |

These are starting points for discussion rather than mandatory schedules. Base cadences on vulnerability remediation SLAs, exposure, contractual obligations, and the team's patching capacity.

## 8. Triggering Pipelines on New Advisories

If a vulnerability feed management system emits events when new advisories arrive, it can call GitLab's pipeline trigger/API to re-evaluate affected products. Filter events and validate inputs to avoid unnecessary mass pipeline storms.

Reference workflow:

```text
Advisory feed updated
        |
        v
Normalize advisory identifiers
        |
        v
Find affected package/version ranges
        |
        v
Select projects and release SBOMs
        |
        v
Trigger targeted GitLab pipelines
        |
        v
Rescan with updated database
        |
        v
Compare findings and evaluate policy
        |
        v
Notify owners / open remediation work
```

Do not re-trigger full build/deploy pipelines simply because an advisory database updated. Create a dedicated security evaluation workflow that reads the deployed release's SBOM without deployment permissions. If the scanner finds an affected package, the remediation workflow determines whether to upgrade dependencies, rebuild, and publish a new release.

## 9. Comparing Old and New Results

After rescanning, classify changes so owners know how to act. Never compare only finding counts, as individual findings can change severity, merge, or be withdrawn.

| Change Category | Interpretation | Suggested Action |
| --- | --- | --- |
| New finding | New advisory or upgraded scanner recognized a component | Assess severity, exposure, and remediation deadline |
| Increased severity | Advisory or CVSS updated | Recalculate priority and check SLA |
| Decreased severity | Advisory revised severity or context changed | Update assessment and retain history |
| Fix now available | Feed added a patched version | Plan dependency upgrade |
| Withdrawn finding | Advisory withdrawn or marked invalid | Review evidence and close finding per process |
| Disappeared due to mapping | Scanner changed identification/aliasing | Verify component was not accidentally dropped from SBOM |
| Unchanged | New results match prior run | Update evaluation timestamp and data freshness |

Match findings using stable identifiers including advisory ID/aliases, Package URL, version, component path, and artifact identity. Relying on CVE IDs alone can fail if an advisory lacks a CVE or feeds use different aliases.

## 10. Distinguishing Newly Introduced vs. Newly Disclosed Findings

A vulnerability appearing in today's report was not necessarily added to the product today. A package may have shipped months ago while the advisory was only published today.

To classify accurately, preserve two timestamps:

- **Product build/release time:** establishes when the component entered the artifact.
- **Advisory disclosure or scanner detection time:** establishes when the organization learned of the risk.

This distinguishes:

- Vulnerability introduced: an affected dependency or version was added in a recent change.
- Vulnerability newly disclosed: the dependency already existed, and a new advisory was just published.
- Vulnerability newly detected: an upgraded scanner or mapping surfaced an existing component.

All three cases may require the same fix, yet accountability and root-cause analysis differ. Never label a finding "introduced by latest commit" merely because it first appeared in the current report.

## 11. Handling Withdrawn or Corrected Advisories

Advisory databases correct mistakes. When a finding vanishes in a subsequent scan, do not erase all historical traces of prior decisions.

Appropriate workflow:

1. Record the advisory ID and data source behind the old finding.
2. Check whether the current advisory status is withdrawn, rejected, or revised.
3. Re-run the scanner against the same SBOM/artifact.
4. Compare package, version range, aliases, and severity.
5. Close or adjust the finding in the tracking system with a clear rationale.
6. Retain historical reports and policy decisions for auditing.

A withdrawn advisory does not automatically guarantee a dependency is completely safe. Other advisories may exist for the same package, or other scanners may assess it differently. Cross-check multiple aliases and feeds for high-risk assets.

## 12. Keeping Scanners Reproducible While Keeping Advisory Data Fresh

Two needs must be balanced:

- Reproducibility: being able to explain why a past scan produced specific results.
- Freshness: evaluating products against the latest vulnerability intelligence.

One design pattern is pinning tested scanner/container image versions while updating the advisory database through a controlled process. Record database metadata at scan time. To reproduce historical findings, use an older database snapshot if supported by the scanner and feed; for current evaluations, run with the latest database.

Metadata example:

```json
{
  "artifact": "my-service:3.2.0",
  "artifact_digest": "sha256:...",
  "sbom_sha256": "...",
  "scanner": "scanner-name",
  "scanner_version": "1.8.4",
  "advisory_sources": ["vendor-feed", "osv"],
  "database_updated_at": "2026-12-01T02:00:00Z",
  "scanned_at": "2026-12-01T02:15:00Z",
  "policy_revision": "security-policy-7"
}
```

These values illustrate metadata structure. Record the exact values reported by the actual tool; never invent timestamps or versions if unverifiable.

Avoid long-lived caches for advisory databases without checking data age. If scanners download the database on each run, ensure caching does not block fresh updates. If running an internal database mirror, maintain update schedules, health checks, and maximum acceptable sync lag.

## 13. When the Advisory Database Cannot Update

Scanners may fail to fetch feeds due to network issues, proxies, rate limits, TLS certificates, registries, or internal mirror outages. Continuing to scan with a stale database without warning creates a false sense of security.

Establish a database freshness policy:

| Data State | Suggested Handling |
| --- | --- |
| Database updated successfully and fresh | Run scan and evaluate policy normally |
| Database older than allowed threshold | Mark results stale; do not treat as passing current scan requirements |
| Feed unreachable | Surface a clear error; fall back to verified backup mirror/snapshot if approved |
| Unknown database timestamp/revision | Log missing metadata and escalate per policy; do not assume freshness |
| Scanner incompatible with new feed | Upgrade scanner with testing, then rescan |

Example database age check before gating:

```sh
./ci/update-advisory-db.sh
./ci/read-advisory-db-metadata.sh > advisory-db.json
./ci/check-db-freshness.sh advisory-db.json --max-age-hours 24
./ci/scan-sbom.sh release/sbom.cdx.json --output gl-dependency-scanning-report.json
```

These scripts are illustrative repository wrappers. `check-db-freshness.sh` should read real timestamps from the scanner or mirror and exit non-zero if past threshold. Never `touch` database files or inject current timestamps to fake a fresh database.

For release gates, lacking sufficiently fresh data should fail closed or route to a time-bound exception process with an owner. For non-blocking development pipelines, warning mode may proceed provided incomplete freshness is clearly flagged.

## 14. Re-Evaluating Live Releases in Production

When databases change, do not scan only current branches. Organizations must know which versions are deployed in staging/production and which SBOMs correspond to them.

A release inventory should track:

- Service name and environment.
- Release version/tag.
- Image digest or package checksum.
- Signed or checksum-verified SBOM.
- Source commit SHA and producing pipeline.
- Last scan timestamp and database timestamp.
- Open findings and active exceptions.

If the exact same image digest runs across multiple environments, it can be evaluated once per artifact identity and linked to each environment. If production and staging run different digests, scan each digest separately.

Never scan a `latest` tag and assume every environment runs that image. Use immutable digests or release identities recorded at deployment time.

## 15. Feeding Re-Evaluation Results Back into GitLab

GitLab ingests security reports from CI jobs to surface vulnerability findings. For Dependency Scanning, reports must follow the schema supported by your GitLab version. A scan job can declare the matching report artifact:

```yaml
stages:
  - security

dependency_rescan:
  stage: security
  script:
    - ./ci/scan-sbom.sh release/sbom.cdx.json --output gl-dependency-scanning-report.json
    - ./ci/validate-scan-report.sh gl-dependency-scanning-report.json
    - ./ci/write-scan-metadata.sh > scan-metadata.json
  artifacts:
    reports:
      dependency_scanning: gl-dependency-scanning-report.json
    paths:
      - gl-dependency-scanning-report.json
      - scan-metadata.json
    expire_in: 90 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

If using GitLab-managed scanners/templates, prefer the official configuration for your GitLab version rather than constructing reports manually. If using external scanners, convert outputs to a supported schema and validate them. Storing reports solely under `artifacts:paths` lets users download files without necessarily ingesting them as vulnerability reports.

When comparing findings across scans, verify how GitLab identifies findings and manages vulnerability states on your instance. Findings may update, deduplicate, or shift state per new reports and vulnerability management workflows. Do not assume uploading a new report automatically resolves all older findings across every version or configuration.

## 16. Risk Evaluation Policies Must Be Versioned

Database changes can alter findings; policy changes can alter decisions even when findings remain identical. For instance, an organization might tighten its gate from Critical to High-and-above, or adjust remediation deadlines.

Record the policy revision alongside scans:

```yaml
stages:
  - security

evaluate_supply_chain:
  stage: security
  script:
    - ./ci/evaluate-security-policy.sh gl-dependency-scanning-report.json --policy policies/release-policy.yml
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Policies should define:

- Which severities block release.
- How CVSS, exploitability, and exposure are weighed.
- How runtime dependencies differ from dev/test dependencies.
- Remediation SLAs by severity.
- Criteria for accepting exceptions and designated approvers.
- Handling of unpatched or disputed advisories.
- Maximum allowed age for scan results and advisory databases.

Never apply a single severity threshold uniformly across every product without considering exploitability, exposure, reachability, data sensitivity, and environment. Decisions need documented rationale, accountable owners, and review deadlines.

## 17. Managing Exceptions When New Results Fail a Gate

When a rescan reveals a new finding, a release may fall out of policy compliance. If the organization accepts temporary risk, exceptions must stay narrowly scoped:

- Tied to a specific finding, package, and version.
- Documenting rationale and evaluation evidence.
- Approved by an authorized decision-maker.
- Carrying an expiration date and remediation owner.
- Never automatically applied across all versions or projects.
- Re-reviewed whenever an advisory changes severity, exploitability, or fix availability.

Never use permanent allowlists to make findings disappear. Exceptions are time-bound risk acceptances, not substitutes for updating dependencies.

## 18. Remediation Workflow After Re-Evaluation

If a fresh scan uncovers a vulnerability affecting a running product, teams must decide whether to update dependencies and ship a new release.

Typical workflow:

1. Identify the running artifact/image digest and target environments.
2. Verify the finding by package, version, advisory, and impact scope.
3. Check patched versions and compatibility impacts.
4. Update lockfiles or base images.
5. Run tests, quality gates, and security scans against the new dependencies.
6. Build a new artifact/SBOM and record checksums/provenance.
7. Publish the new version through a protected release workflow.
8. Deploy via progressive delivery while monitoring service health.
9. Rescan the new artifact against the current advisory database.
10. Update inventories, exceptions, and remediation status.

Re-evaluation does not fix dependencies on its own. It supplies data to decide whether remediation is needed. Never mutate lockfiles or image tags without creating a newly traceable artifact.

## 19. Complete Pipeline Example for Periodic Re-Evaluation

The following example demonstrates a scheduled pipeline fetching a stored SBOM, verifying its checksum, updating the database, rescanning, and evaluating policy. Scripts under `ci/` are repository-managed wrappers.

```yaml
stages:
  - fetch
  - security
  - evaluate

fetch_release_sbom:
  stage: fetch
  script:
    - mkdir -p release
    - ./ci/fetch-release-sbom.sh "$RELEASE_VERSION" --output release/sbom.cdx.json
    - ./ci/fetch-release-checksums.sh "$RELEASE_VERSION" --output release/SHA256SUMS
    - cd release && sha256sum -c SHA256SUMS
    - ./ci/fetch-previous-scan-report.sh "$RELEASE_VERSION" --output previous-report.json
  artifacts:
    paths:
      - release/sbom.cdx.json
      - release/SHA256SUMS
      - previous-report.json
    expire_in: 1 day
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

rescan_sbom:
  stage: security
  needs:
    - job: fetch_release_sbom
      artifacts: true
  script:
    - ./ci/update-advisory-db.sh
    - ./ci/check-db-freshness.sh --max-age-hours 24
    - ./ci/scan-sbom.sh release/sbom.cdx.json --output gl-dependency-scanning-report.json
    - ./ci/write-scan-metadata.sh > scan-metadata.json
  artifacts:
    reports:
      dependency_scanning: gl-dependency-scanning-report.json
    paths:
      - gl-dependency-scanning-report.json
      - scan-metadata.json
    expire_in: 90 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

evaluate_findings:
  stage: evaluate
  needs:
    - job: fetch_release_sbom
      artifacts: true
    - job: rescan_sbom
      artifacts: true
  script:
    - ./ci/compare-scan-results.sh previous-report.json gl-dependency-scanning-report.json
    - ./ci/evaluate-security-policy.sh gl-dependency-scanning-report.json --policy policies/release-policy.yml
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Adapt this example to how your release SBOMs are stored. `RELEASE_VERSION` must come from a scheduled pipeline variable or trusted configuration source; never read arbitrary versions from untrusted inputs. `previous-report.json` must be pulled from controlled storage matching the exact artifact/version. If the scanner does not produce a GitLab-compatible schema, transform it before declaring `artifacts:reports`.

`check-db-freshness.sh` must abort before scanning if data exceeds policy age limits. The evaluation job should run only when reports and metadata are complete. `fetch-previous-scan-report.sh` must retrieve the report for the exact artifact/version under review rather than blindly picking the latest report. This pipeline has no deployment privileges; if policy fails, remediation teams handle code changes and new releases separately.

## 20. Common Pitfalls During Re-Evaluation

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Scan results unchanged despite new advisories | Scanner used stale database cache or failed update silently | Check database timestamp, update logs, and freshness gate |
| New finding mistaken for recent code bug | Advisory newly published for pre-existing dependency | Compare old vs. new artifact/SBOM and advisory disclosure dates |
| Finding vanishes completely | Advisory withdrawn, mapping changed, or component dropped from SBOM | Inspect source advisory, aliases, and component inventory |
| Release rescan used SBOM from newer branch | Fetch step pulled wrong version or artifact | Verify release identity, checksums, and tags |
| Newer scanner reports more findings | Engine or mapping rules upgraded | Separate scanner impact from database updates and review new findings |
| Pipeline green even when database failed to update | Script swallowed feed error or used stale cache | Fail closed on release gates or explicitly mark results stale |
| Report missing from GitLab UI | Invalid schema or declared only under `paths` | Use a supported schema and declare `artifacts:reports` |
| Old findings stay open after new report | Vulnerability management workflow does not auto-resolve under current config | Inspect finding state and instance report handling rules |
| Too many projects rescanned unnecessarily | Trigger fails to filter affected packages/versions | Normalize advisories and target only matching inventories |
| Results not reproducible | Missing scanner/database/policy metadata | Store metadata, checksums, and database snapshots where supported |

## Completion Checklist

- [ ] Can explain why advisory databases cause scan results to change even when artifacts do not.
- [ ] Can distinguish advisory refresh, scanner upgrade, source update, and artifact rebuild.
- [ ] Verify artifact digest and SBOM checksum before re-evaluating.
- [ ] Rescan the same SBOM with an updated database when refreshing assessments.
- [ ] Schedule periodic rescans or advisory-event triggers.
- [ ] Record scanner version, database timestamp/revision, scan time, and policy revision.
- [ ] Compare findings by advisory, PURL, version, and artifact identity.
- [ ] Distinguish newly disclosed vulnerabilities from newly introduced vulnerabilities.
- [ ] Enforce a freshness gate when scanners cannot update databases.
- [ ] Evaluate live releases using exact digests and SBOMs.
- [ ] Manage exceptions with owners, rationale, and expiration dates.
- [ ] Ship new remediation releases when dependencies require updates.

By retaining SBOMs and artifact identifiers, updating advisory databases under control, and rescanning on a schedule, teams detect emerging risks even across previously shipped releases. Assessments stay aligned with current threat intelligence while preserving full traceability back to the exact artifacts and data behind every decision.
