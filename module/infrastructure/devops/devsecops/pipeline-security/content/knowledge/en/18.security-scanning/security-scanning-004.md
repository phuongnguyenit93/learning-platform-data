# Software Composition Analysis (SCA) and Vulnerability Data

In the `DEVSECOPS_PIPELINE_SECURITY` module, Software Composition Analysis (SCA) enables pipelines to identify libraries, packages, frameworks, and OS components used in software, then match them against known vulnerability data. SCA helps detect dependencies with affected versions, prioritize upgrades, and enforce security gates before artifacts are signed, published, or deployed. However, SCA results are trustworthy only when the pipeline resolves the right dependencies, identifies packages accurately, uses sufficiently fresh vulnerability data, and understands the exact scope the tool inspected.

A CVE alert does not by itself prove an application is exploitable; conversely, having no alerts does not prove dependencies are safe. Results must be evaluated by package identity, actual version, advisory source, severity, whether the package is actually used, reachability to vulnerable functions, and deployment environment. Therefore, SCA should combine lockfiles, SBOMs, vulnerability data, reachability analysis, container/OS package checks, and an auditable exception workflow.

## 1. What Problem Does SCA Solve?

Modern applications often depend on hundreds or thousands of direct and transitive packages. Development teams cannot rely on memory or manual reviews to know whether every dependency has a new advisory. SCA automates component collection, identifier normalization, and matching against vulnerability feeds.

A typical SCA workflow performs the following tasks:

- Discover packages from manifests, lockfiles, source trees, binaries, filesystems, or container images.
- Determine name, version, ecosystem, namespace, PURL/CPE, and dependency relationships.
- Match packages against CVE, GHSA, OSV, and vendor or distribution advisories.
- Determine affected version ranges, fixed versions, and advisory status.
- Classify by CVSS, EPSS, known exploitation status, and application exposure.
- Assist in determining whether a dependency is actually used or reachable from data flows.
- Generate reports, SBOMs, policy results, and evidence bound to commit/build/artifact.
- Monitor vulnerability data updates to re-evaluate already built or deployed artifacts.

SCA does not replace source code inspection, security testing, package provenance verification, malware analysis, or threat modeling. A package can have no CVEs yet contain malware; a package with a CVE may not be impacted under a specific configuration. Teams must combine results with application context and other evidence.

## 2. Analyzing Manifests, Lockfiles, and Actual Artifacts

SCA quality depends on inputs. Manifests show declared dependencies; lockfiles typically record resolved versions; final artifacts show what was actually packaged. These three sources serve different purposes.

| Input | Useful Information | Common Blind Spots |
|---|---|---|
| Manifest | Direct dependencies, version ranges, optional features | Does not always determine final versions or transitive dependencies |
| Lockfile | Resolved versions, download sources, checksums/integrity in some ecosystems | Can be stale, unused by the build, or miss dynamically loaded packages |
| Source tree | Manifests, vendored packages, dependency files, and install scripts | May miss dependencies introduced post-build or inside base images |
| Binary/filesystem | Libraries and packages present in outputs | Harder to identify with static linking, stripped symbols, or custom formats |
| Container image | OS packages, libraries, and files inside the image | May miss dependencies downloaded at runtime or mounted at deploy time |
| Build telemetry | Dependencies actually downloaded or used by build tools | Depends on instrumentation and may miss out-of-band downloads |

For applications using lockfiles, scan the committed lockfile and confirm the pipeline actually installs from it. For example, if a build runs in a mode that avoids updating the lockfile, lockfile analysis carries higher fidelity than merely reading version ranges in a manifest. If the pipeline ignores the lockfile or fetches dependencies from another source, SCA may describe a dependency tree different from the actual artifact.

A complete workflow typically scans both source/lockfile dependencies and the final artifact. Compare the two results to detect packages added, dropped, or altered during the build. For containers, scanning the image by digest post-build reveals actual OS packages and layers being released.

## 3. Accurate Package Identification Before Vulnerability Matching

A package name alone is rarely sufficient to identify a dependency. Many ecosystems have namespaces, groups, scopes, or distinct versioning conventions. The same name can exist in different registries or belong to different suppliers.

Attributes to use for identification:

- Ecosystem/package type: npm, PyPI, Maven, NuGet, Go, Cargo, RubyGems, distro package, or OCI image.
- Namespace, scope, group, or publishing organization.
- Exact package name.
- Resolved version, including epoch, revision, or build metadata if used by the ecosystem.
- PURL (Package URL) or equivalent standard identifier.
- CPE when advisory feeds use CPE to describe products.
- Registry source, supplier, and digest/checksum if available.

For example, `log4j-core` in Maven must be distinguished by group `org.apache.logging.log4j`; an npm package with scope `@acme` must be distinguished from a package of the same name under another scope. For OS packages, versions may contain epochs or distro-backported patches. Naive string version comparisons can produce false positives or false negatives.

Never match packages solely by approximate name. If a scanner cannot identify a package with certainty, flag the result for review instead of automatically attributing a CVE. Preserve the package URL, ecosystem, namespace, version, and source so responders can verify.

## 4. Understanding Vulnerability Data Sources

SCA typically aggregates multiple data sources. Each source differs in scope, affected range representation, update cadence, and quality.

| Source | Role | Usage Notes |
|---|---|---|
| CVE | Public vulnerability identifier and linked records | Records may be updated, disputed, or lack affected package details |
| NVD | Adds analysis, CPEs, and scoring data for many CVEs | May have delays or lack accurate mappings for package ecosystems |
| GitHub Security Advisories (GHSA) | Advisories for supported packages and ecosystems | Verify package ecosystem, affected range, and patched version |
| OSV | Ecosystem-oriented advisory database with version ranges/commits | Verify package identity and exact version range |
| CISA KEV | Catalog of vulnerabilities with evidence of active exploitation | High-priority signal, not an exhaustive list of all exploited vulnerabilities |
| EPSS | Model-based probability estimate of exploitation within a time window | Statistical probability, not confirmation a specific system is under attack |
| Vendor/distro advisories | Information on packages maintained by vendors or distributions | May reflect backports, configurations, and specific support status |

A scanner may merge data from multiple sources and normalize it into one finding. Understand which databases the tool uses, when they were last updated, and how duplicate or conflicting advisories are reconciled. Never assume two scanners produce identical results merely because they cite the same CVE identifier.

## 5. Reading CVEs and Affected Version Ranges

A CVE identifier is a reference key, not a complete specification of affected conditions. When receiving a finding, inspect the original advisory and applicable version range.

Information to check:

- Do the package ecosystem and package identifier match?
- What is the affected version range, and does it include the version in use?
- What is the first fixed version or vendor-recommended version?
- Are versions affected only under a specific feature, module, or configuration?
- Has the advisory been modified, withdrawn, re-scored, or had its affected range updated?
- Did the distribution backport a patch without changing the upstream version in the way the scanner expects?
- Are there vendor-confirmed workarounds or mitigations?

Do not compare versions purely numerically. Ecosystems use distinct version ranges, prereleases, epochs, revisions, or comparison rules. Distro packages may retain an upstream version while backporting a security patch; if a scanner ignores vendor release metadata, it may report false findings. Conversely, a higher version string does not automatically prove a patch is present if a package was forked or built from alternative source.

When in doubt, inspect package vendor or distribution advisories, changelogs, package release metadata, and fix commits. Record verification sources in the ticket or exception record.

## 6. Never Rely on a Single Score for Prioritization

CVSS describes technical severity of a vulnerability based on factors such as attack vector, complexity, privileges required, and impact. CVSS is useful for classification, but does not fully reflect exploitation likelihood or exposure of a specific system.

EPSS estimates the probability of a CVE being exploited in the wild within the model's forecast window. CISA KEV indicates vulnerabilities with documented evidence of active exploitation. These signals supplement CVSS, yet must still be combined with deployment context.

| Signal | Question It Answers | What It Cannot Answer |
|---|---|---|
| CVSS | What is the technical severity under the scoring model? | Is this specific system being exploited? |
| EPSS | Is modeled exploitation likelihood high or low? | Is the package actually reachable in this application? |
| CISA KEV | Is there documented evidence of real-world exploitation? | Are all systems using the package equally affected? |
| Exposure | Is the component on an accessible network/user path? | Is the vulnerability definitely exploitable? |
| Reachability | Can the vulnerable code path be invoked in the application? | Are other configurations or flows free of risk? |
| Business impact | If exploited, which services/data are impacted? | What is the technical probability of exploitation? |

A high-CVSS finding in an unpackaged or runtime-absent dependency warrants different treatment from a lower-CVSS finding actively exploited on a public endpoint. Do not ignore CVSS; use it alongside EPSS, KEV, reachability, exposure, asset criticality, and remediation deadlines.

## 7. Evaluating Reachability and Exploitability in the Application

Reachability analysis attempts to determine whether vulnerable code can be called by the application or reached along an actual data path. This helps filter irrelevant alerts, though results depend on language, framework, build mode, runtime, and call graph quality.

Questions to verify:

- Is the package actually packaged or loaded at runtime?
- Is the vulnerable module/function invoked directly or indirectly?
- Can user-controlled or external input reach that code path?
- Is the affected feature enabled in the deployment configuration?
- Are guards, validations, or mitigations blocking the exploit path?
- Does the scanner analyze reflection, dynamic loading, plugins, native code, and runtime dispatch?

Reachable does not mean certainly exploitable; it indicates a potential call path exists. Not reachable should likewise not serve as a permanent exemption if analysis misses dynamic paths or production configs. Document analysis scope and evidence so reviewers understand limitations.

Never use reachability to automatically dismiss actively exploited vulnerabilities without thorough verification. For findings in CISA KEV or packages handling sensitive data, prioritize manual verification and mitigations.

## 8. Distinguishing Direct and Transitive Dependencies

Direct dependencies are declared by the project; transitive dependencies are pulled in by other packages. Both can contain vulnerabilities and impact the artifact.

| Type | Example | How to Handle |
|---|---|---|
| Direct dependency | Application declares `express` or `requests` | Application owner can upgrade version or replace the package directly |
| Transitive dependency | `express` pulls in a parser package | Identify parent dependency, check version constraints, and update the dependency chain |
| Optional/dev dependency | Used only in tests, builds, or dev tooling | Determine whether it enters the artifact/runtime or affects only the build environment |
| Bundled/vendored dependency | Source or binaries copied directly into the repository | Must be identified via source/binary scanners and managed by provenance |
| OS/base image package | OpenSSL, libc, or distro packages inside containers | Scan the final image and monitor distro/vendor advisories |

Do not assume dev dependencies are harmless. A build-only package can run lifecycle scripts on runners holding secrets or alter artifacts. Conversely, packages present only in the runner toolchain might not belong in the application SBOM, yet still require tracking in runner inventory.

Fixing transitive dependencies usually requires upgrading the parent package, applying compatible version constraints, or using controlled overrides/resolutions. Never manually patch files inside `node_modules`, vendor folders, or caches because changes disappear on the next install and lack clear provenance.

## 9. Analyzing Dependencies in Containers and Operating Systems

Container images typically combine application packages, runtimes, system libraries, and base image packages. Scanning application lockfiles alone cannot catch vulnerabilities in Alpine/Debian/Ubuntu/RHEL packages, OpenSSL, libc, or system utilities.

Workflow should include:

1. Scan application dependencies from manifests/lockfiles.
2. Scan the final filesystem or image by digest.
3. Identify OS packages via distribution metadata.
4. Match against vendor/distro advisories to account for backports.
5. Determine which layer contains the package and whether it remains in the final image.
6. Update base images and rebuild to remove outdated packages.
7. Verify the new digest and generate a fresh SBOM after rebuilding.

Deleting a package in a later layer does not necessarily strip bytes from earlier layers or image history. Use multi-stage builds and construct final images from clean bases rather than merely deleting files in a new layer. If a package is unnecessary, omit it from the final image; if needed, apply patches and verify vendor status.

## 10. Vulnerability Data Has Lag and May Conflict

Vulnerability databases evolve over time. An advisory may be published after an artifact ships, affected ranges may be corrected, CVEs may be reassigned, or vendors may issue separate patches. Thus, scan results at build time reflect only data available at that moment.

Pipelines must track:

- Last update timestamp of the vulnerability database.
- Data sources and database/rule set versions used.
- Timestamp when the scanner performed matching.
- New advisories, changes to affected ranges, CVSS, EPSS, or KEV status.
- Package aliases, CPE/PURL mappings, and vendor/distro data.
- Database download failures, parser errors, or unavailable feeds.

If a scanner fails to download a database or uses a stale database, do not silently treat results as clean. Policy must define maximum data age for release gates. For offline builds, mirror databases internally and record the synced data's timestamp/version. Internal mirrors must also verify sources, signatures, or checksums and audit updates.

When advisory sources conflict, document source precedence per ecosystem. For instance, a distro package may have backported a patch even though the upstream version falls inside a generic advisory's affected range. Vendor/distro data generally needs review to establish actual package state. When evidence is insufficient, leave the finding in review state rather than picking the most convenient conclusion.

## 11. Designing SCA Gates in the Pipeline

SCA gates require quantitative criteria and explicit behavior when scans fail. A gate is effective only when it runs on the right inputs, uses sufficiently fresh data, validates reports, and binds results to artifacts/commits.

Gate conditions typically include:

- Lockfiles/manifests discovered and parsed successfully.
- Final artifacts/images scanned when required by policy.
- Vulnerability database meets freshness requirements.
- Package identity and affected range have sufficient certainty.
- Findings classified by severity, KEV, EPSS, and exposure.
- Findings exceeding thresholds have valid tickets/exceptions or are fixed.
- Reports bound to commit SHA, run ID, artifact digest, and scanner/database version.
- Scan errors, timeouts, or missing reports treated as incomplete status.

Example policy table:

| Condition | Suggested Action |
|---|---|
| Critical actively exploited or in KEV | Block release; require remediation or high-level time-bound exception |
| Critical/High with reachable path and significant exposure | Block or require security review before publish |
| High with unknown reachability | Create high-priority finding requiring triage within a short SLA |
| Medium/Low without exploitation indicators | Track and handle per SLA/risk acceptance |
| Disputed advisory or uncertain package mapping | Route to review; never auto-conclude pass |
| Scanner/database error or overly stale | `error`/`incomplete`; block release per policy or use exception workflow |

Specific thresholds must be defined by the organization based on product, data, exposure, and operational commitments. Never use an example table as a universal policy for every application.

## 12. Example Running SCA with Trivy

Trivy can scan dependencies in filesystems and packages in container images. The example below illustrates generating JSON reports from a source tree and a digest-identified image. Pin Trivy or scanner image versions, update databases per workflow, and validate report schemas before using them in gates.

```bash
set -euo pipefail

mkdir -p reports

# Scan identifiable dependencies and packages in the source/workspace.
trivy fs \
  --scanners vuln \
  --format json \
  --output reports/sca-source.json \
  .

# Scan the final image by digest, not merely by mutable tag.
IMAGE_REF="registry.example.com/acme/payments-api@sha256:<VERIFIED_IMAGE_DIGEST>"
trivy image \
  --scanners vuln \
  --format json \
  --output reports/sca-image.json \
  "$IMAGE_REF"

# Separate policy step reads reports, checks freshness, and applies thresholds.
./ci/evaluate-sca-policy.sh \
  reports/sca-source.json \
  reports/sca-image.json \
  "$IMAGE_REF"
```

`<VERIFIED_IMAGE_DIGEST>` is a placeholder and must be replaced with the digest from a verified build record. This example omits full Trivy configuration, database mirrors, or policies; options must be pinned and tested against the actual scanner version. `evaluate-sca-policy.sh` must check scan status, timestamp/database version, package identity, severity, KEV/EPSS if present, and bind reports to commit/run/digest—never just grep for `CRITICAL` in JSON.

Do not run scanners with write permissions to protected artifacts if the scanner only needs read access. Place reports in a dedicated directory, restrict access, and avoid uploading environment variables/credentials into reports. For private images, grant minimal registry read tokens to the scan job.

## 13. Example Workflow Integrating an SCA Gate

The workflow below separates reading source, scanning dependencies, and evaluating policy. Action SHAs are placeholders that must be replaced with reviewed full commit SHAs.

```yaml
name: dependency-security

on:
  pull_request:
  push:
    branches: [main]

permissions: {}

jobs:
  sca:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run dependency scan
        run: |
          mkdir -p reports
          trivy fs --scanners vuln --format json \
            --output reports/sca.json .

      - name: Evaluate SCA policy
        run: ./ci/evaluate-sca-policy.sh reports/sca.json

      - name: Upload scan evidence
        if: always()
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: sca-evidence
          path: reports/sca.json
          if-no-files-found: warn
          retention-days: 14
```

This is an illustrative configuration, not a complete release workflow. Replace placeholder SHAs, pin scanner versions, and define database sources. Even when `if: always()` retains reports on gate failure, the job must still return a failed status per policy; uploading reports must never turn the job into a pass. For pull requests from forks, scanners do not need write or deploy secrets. If private registry access is needed, provide a narrowly scoped read token via a separate job and prevent untrusted PR code from accessing the token.

For releases, add a scan of the final image by digest, verify provenance, and bind reports to the artifact digest. Publish jobs run only after mandatory gates pass and corresponding approvals exist.

## 14. Triaging Findings and Reducing False Positives

Do not close findings merely because they are noisy or have no immediate upgrade path. Triage must record evidence, impact level, and handling decisions.

Triage steps:

1. Confirm package identity, ecosystem, namespace, version, and source.
2. Read the original advisory, affected range, patched version, and update status.
3. Cross-check actual versions against lockfiles, SBOMs, and artifacts.
4. Check vendor/distro advisories and backports if applicable.
5. Determine whether the dependency is direct/transitive and present at runtime.
6. Evaluate reachability, exposure, and the data processed by the code.
7. Check KEV, EPSS, and new exploitation intelligence.
8. Select remediation, mitigation, or a time-bound exception.
9. Record evidence sources and reviewer.

False positives can arise from wrong package mapping, version parsers misunderstanding ecosystem rules, distro backports, or scanners misidentifying files. When confirming a false positive, document rationale and evidence; create a suppression narrowly scoped to package/version/advisory with a review expiry date. Never disable an entire CVE or scanner to handle a single finding.

## 15. Remediation and Vulnerability Mitigation

Remediation priority is typically upgrading the dependency to a fixed version. If a direct upgrade is not possible, consider upgrading the parent package, replacing the package, disabling the affected feature, or applying vendor-confirmed mitigations.

Options:

- **Upgrade:** update the package to a patched version; review breaking changes and run tests.
- **Replace:** swap the dependency for a maintained package with clear provenance.
- **Remove:** eliminate dependencies no longer needed.
- **Configuration mitigation:** disable vulnerable modules/features or restrict inputs per vendor guidance.
- **Isolation:** restrict component network, privileges, or data access while awaiting patches.
- **Backport:** apply a reviewed patch managed as a source change with provenance.
- **Risk acceptance:** temporary acceptance with owner, rationale, expiry, and compensating controls.

Do not just bump a version in the manifest and close the ticket. Update the lockfile, rebuild the artifact, re-run SCA/tests, generate a new SBOM/provenance, and verify the release digest. If the artifact is already deployed, identify environments and instances running older digests; updating dependencies in source does not automatically fix running artifacts.

## 16. SLAs, Exceptions, and Managing Backlog Risk

Remediation SLAs must reflect severity, active exploitation, exposure, asset criticality, and mitigation feasibility. Do not apply identical deadlines to all findings.

A valid exception should include:

- Specific CVE/advisory and package identity.
- Affected artifact digest, repository, service, and environment.
- Reason why upgrading or removal is not yet possible.
- Reachability/exposure evidence and risk assessment.
- Compensating controls currently applied.
- Responsible owner and approver.
- Expiration date and re-review schedule.
- Condition automatically closing the exception when the artifact/version changes.

Never create global CVE suppressions if only one package or artifact is confirmed unaffected. Never renew exceptions indefinitely simply because a finding has persisted long-term. If a vulnerability appears in KEV or gains new exploitation evidence, re-evaluate exceptions immediately.

## 17. Re-Scanning Built and Deployed Artifacts

SCA does not end when a build passes. Vulnerability databases keep changing, and a previously clean package may later receive an advisory.

Establish a re-evaluation workflow:

- Store SBOMs, digests, provenance, and scan results for every release artifact.
- Monitor new advisories against package identities in SBOMs.
- Re-scan stored artifacts or regenerate reports from SBOMs when new data arrives.
- Prioritize artifacts running in production, with high exposure, or containing KEV packages.
- Link new findings with deployment inventory to see which services are affected.
- Open remediation tickets and identify replacement versions/artifacts.
- After rebuilding, generate fresh SBOMs and scan results bound to the new digest.
- Retain finding history and handling statuses for audits.

Scanning only current source branches misses older artifacts still running. Know which digests are deployed per environment and use corresponding SBOMs to trace affected packages.

## 18. Common SCA Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Scanning only manifests, skipping lockfiles | Does not reflect the resolved dependency tree | Scan lockfiles and verify builds use exact lockfiles |
| Scanning only source, skipping images | Misses OS/base image packages and packaging additions | Scan final artifacts/images by digest |
| Matching packages by name only | Misidentifies packages or namespaces | Use ecosystem, namespace, PURL/CPE, and version |
| Using generic version comparisons | Fails on epochs, revisions, prereleases, or distro backports | Use ecosystem-aware parsers and vendor advisories |
| Treating CVSS as total risk | Ignores active exploitation and exposure | Combine with EPSS, KEV, reachability, and business impact |
| Treating no CVEs as safe | Misses malware and undisclosed vulnerabilities | Review package source, behavior, and permissions |
| Passing despite stale databases or scan errors | Gates rely on incomplete data | Check freshness and fail closed per policy |
| Disabling entire scanners over false positives | Loses visibility into other findings | Narrow suppressions with evidence and review expiry |
| Editing only the manifest | Stale lockfiles/artifacts still contain vulnerable dependencies | Update lockfile, rebuild, rescan, and deploy new digest |
| Omitting artifact digests from reports | Unknown which release a finding applies to | Bind reports to commit, run ID, and digest |
| Not re-scanning older releases | New advisories go undetected in running products | Track SBOMs and re-evaluate deployed artifacts |

## 19. SCA and Vulnerability Data Implementation Checklist

- [ ] Scan manifests and lockfiles for direct/transitive dependencies.
- [ ] Scan final artifacts, container images, and OS packages by digest where applicable.
- [ ] Identify packages using ecosystem, namespace, version, and PURL/CPE.
- [ ] Record advisory sources, scanner version, and database update timestamp.
- [ ] Distinguish CVE, GHSA, OSV, vendor advisories, NVD, KEV, and EPSS by role.
- [ ] Verify affected ranges, patched versions, and vendor/distro backports.
- [ ] Evaluate CVSS alongside EPSS, KEV, reachability, exposure, and business impact.
- [ ] Distinguish direct, transitive, dev/optional, vendored, and OS dependencies.
- [ ] Gates validate reports, scan status, and freshness; error/not_run never default to pass.
- [ ] Findings and exceptions bind to package, artifact digest, owner, and expiry.
- [ ] False positives include evidence, narrow suppressions, and review schedules.
- [ ] Remediation updates lockfiles, rebuilds artifacts, rescans, and produces new SBOM/provenance.
- [ ] Processes exist to re-scan published/deployed artifacts when advisories change.
- [ ] Audits link commit, run ID, scanner/database version, findings, and artifact digest.

SCA provides a systematic view of dependencies and known vulnerabilities, yet results hold value only when packages are accurately identified, advisory data is sufficiently fresh, and findings are evaluated in application context. Combining lockfiles with final artifact scans, CVSS with EPSS/KEV, reachability with exposure, and gates with controlled exceptions enables pipelines to prioritize real risks. Every decision must bind to an artifact digest so teams know precisely which build was evaluated, which was fixed, and which continues running in deployment environments.
