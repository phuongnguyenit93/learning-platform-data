# Checking Licenses and Vulnerabilities Against Organizational Policy

Every dependency introduced into a product can carry license obligations and security risks. A library with a known vulnerability can open an attack path into the application; a package with an incompatible license can cause the organization to violate distribution or usage terms. These risks are not limited to libraries directly declared by the development team. They also appear in transitive dependencies, build plugins, CI actions, base images, packaging tools, and components vendored into the repository.

License and vulnerability checking (Software Composition Analysis - SCA) must be integrated into pipelines to identify actual components, match them against license and vulnerability data, enforce organizational policies, and store evidence for each artifact. A scanner merely provides data and alerts; decisions to allow, require review, or block release must rest on approved policy, usage scope, and product context.

## 1. Two Risk Axes Requiring Separate Evaluation

Licenses and security vulnerabilities both pertain to dependencies, yet they answer two different questions:

- **License:** Is the organization permitted to use, modify, distribute, or provide this component in the manner the product intends to use it? Are there notice, copyright-retention, source-code-provision, or other obligations?
- **Vulnerability:** Does this component have known weaknesses or security risk indicators, is the active version affected, and how could that weakness impact the product in real-world context?

A package can have zero known vulnerabilities yet carry a policy-prohibited license. Conversely, a dependency with an approved license can still contain a critical vulnerability. Do not collapse both results into a single score without preserving the distinct rationale for each decision.

| Evaluation Axis | Input Data | Possible Policy Outcomes |
|---|---|---|
| License | License identifier, license expression, license text, copyright notice, distribution and usage model | Allowed, allowed with obligations, review required, or prohibited |
| Vulnerability | Package URL, version, advisory, severity, exploit status, impactability, and available fixes | Allowed with monitoring, upgrade/mitigation required, exception approval needed, or blocked |
| Source and integrity | Registry, source repository, checksum/digest, signature, lockfile, and provenance | Accept source, require verification, or reject untraceable components |

Organizational policy must define who holds decision authority for each axis. The security team may manage vulnerability thresholds; legal or compliance leads may determine how licenses are handled; product owners are accountable for deciding to include dependencies in the product. Pipelines enforce agreed-upon rules rather than inventing legal interpretations from a standalone license label.

## 2. Identifying All Components That Need Scanning

SCA scope must cover what actually participates in the build process and the final product. Scanning only direct dependency declaration files typically misses the majority of the dependency chain.

Component sources to consider:

- Direct dependencies declared in manifests.
- Transitive dependencies resolved by package managers from direct dependencies.
- Development, test, and build dependencies, including compiler plugins, test frameworks, and packaging tools.
- Components vendored or copied directly into the repository outside a package manager.
- Native libraries, binaries, runtime modules, and packages downloaded during build steps.
- Base images, OS packages, and libraries inside container images.
- CI actions, plugins, reusable workflows, build extensions, and tools invoked by pipelines.
- Components dynamically downloaded or fetched from private registries during builds.

Not every component plays the same role at runtime. A test-only dependency may not ship in the released product, yet it can still execute on runners and impact pipeline security. Policies should classify dependencies by purpose: runtime, build, test, development, tooling, and CI. Classification helps set priorities and distribution obligations, though components should not be ignored merely because they are not packaged into the application.

A good inventory records component name, ecosystem, namespace, version, source, dependency relationships, usage scope, and the artifact it helped build. Unidentified components should retain an `unknown` status for policy handling rather than assuming they have no license or vulnerabilities.

## 3. Using Lockfiles and Stable Identifiers to Scan Exact Versions

Manifests usually declare allowed version ranges, whereas lockfiles record exact resolved versions. Scanning manifests without cross-referencing lockfiles may fail to reflect the dependencies actually built. Builds at different times can resolve different versions if versions are unpinned or download sources are unstable.

Practices to adopt:

- Commit lockfiles appropriate to the ecosystem and update lockfiles alongside dependency changes.
- Use reproducible installation modes from lockfiles, such as frozen/locked mode where supported by the package manager.
- Record package checksums or integrity metadata when provided by the ecosystem.
- Avoid wildcards or mutable tags for sensitive dependencies and actions.
- Record source registries and repositories; prevent package managers from silently switching to unapproved sources.
- Scan resolved dependencies and reconcile them against actual components inside artifacts.

Lockfiles aid reproducibility, yet they do not by themselves prove packages are safe or come from trusted sources. A lockfile can lock a vulnerable version, a malicious package, or an unsuitable license. Check version, digest, source, and policy together.

## 4. Identifying Licenses and Interpreting License Expressions Properly

License information can come from package metadata fields, `LICENSE` files, copyright headers in source code, manifests, SPDX identifiers, or scanner-inferred data. These sources can conflict. A single package can contain multiple directories under different licenses, files under a separate license, or specific exceptions.

Prefer SPDX identifiers when accurately provided upstream. SPDX license expressions represent license choices and combinations using operators:

- `AND`: licenses are combined and associated obligations may apply concurrently.
- `OR`: multiple licensing options exist; the user may choose one option subject to license terms and distribution model.
- `WITH`: an exception applies to the preceding license per a recognized exception identifier.

Illustrative examples:

```text
MIT
Apache-2.0
GPL-2.0-only WITH Classpath-exception-2.0
MIT OR Apache-2.0
GPL-3.0-only AND MIT
```

These expressions illustrate syntax only. Do not infer that a package can be freely distributed merely because an expression contains `OR`, or that an exception always removes all obligations. Determine the actual choice taken, how the component is linked/integrated, how the product is distributed, and organizational policy. Cases involving complex legal interpretation must be escalated to authorized personnel.

Do not equate a display license name with an SPDX identifier. For example, a `GPLv2` label may not clarify `only` versus `or later`; the distinction can be significant. Scanners can normalize approximate names, but reviewers must confirm the actual license text and upstream metadata when decisions have major impact.

## 5. Building a License Catalog Aligned with Organizational Policy

Organizations should maintain a catalog of approved licenses and corresponding handling rules. This catalog must be centrally managed with an owner, version, effective date, and change process. Individual repositories should not define their own uncontrolled lists.

Reference classification model:

| Policy Group | Handling | Example Outcome |
|---|---|---|
| Allowed | Permitted when metadata is complete and no special conditions apply | Pipeline permits after recording the license |
| Allowed with obligations | Permitted if notice, attribution retention, license copy provision, or defined distribution terms are met | Generate notice bundle and verify prior to release |
| Review required | Cannot be concluded automatically or depends on usage context | Block release gate until a documented decision is recorded |
| Restricted/prohibited | Cannot be included in the product or defined usage scope | Block merge or release per policy |
| Unknown/unclassified | Insufficient reliable data to determine | Require supplemental info or review; never treat as allowed by default |

The actual catalog depends on business model, product, market, and contractual obligations. A license permitted in internal tools may be prohibited in customer-distributed products. A license may be acceptable if specific obligations are met. Thus, policy should consider intended use, distribution form, and product type, not just license name.

Rules must be versioned so teams can explain why the same dependency was approved in a prior release yet flagged for review later. Changes to the license catalog require an approver and an effective date.

## 6. Distinguishing Package-Level Licenses from File-Level Licenses

Package metadata usually describes the primary license, yet a package can include documentation, fonts, data, fixtures, binaries, or subdirectories with separate terms. A repository vendoring source code may copy only part of a component; the copied portion's license can differ from the overall package license.

When a scanner detects an unclear or conflicting license:

1. Check the license field in the manifest and upstream source.
2. Read the actual license file distributed with the package.
3. Identify which files or directories belong to the used component.
4. Inspect copyright notices, headers, and accompanying exceptions.
5. Record how the component is used and distributed.
6. Escalate inconclusive cases to the license owner.

Do not automatically assign the upstream repository's license to every file copied into the product. For vendored code, record source, commit/version, license, and local modifications made. This helps re-verify obligations when updating or removing the component.

## 7. Fulfilling License Obligations in Release Artifacts

Permitting a dependency may entail distribution obligations. Pipelines need mechanisms to generate and verify notice bundles, license lists, or texts accompanying artifacts per policy. Generating a notice file is only one part; ensure contents are complete, version-accurate, and included in the release package or appropriate distribution channel.

A process can include:

- Collecting licenses and copyright notices from resolved dependencies.
- Normalizing names, versions, sources, and license expressions.
- Deduplicating without losing distinct notices for individual components.
- Identifying components requiring license text copies or source offers under approved policy.
- Generating `THIRD_PARTY_NOTICES`, a licenses directory, or equivalent documentation matching product structure.
- Verifying the final artifact contains the required documentation.
- Storing reports alongside policy version and evaluated component lists.

Illustrative release package structure:

```text
release/
  bin/service
  licenses/
    THIRD_PARTY_NOTICES.txt
    Apache-2.0.txt
    MIT.txt
  sbom.spdx.json
  release-manifest.json
```

This is an illustrative structure, not a universal legal requirement for all projects. Notice contents and locations must be determined by license, distribution model, and organizational policy. Never automatically copy a single generic license file for every dependency if a package has exceptions or distinct notices.

## 8. Detecting Vulnerabilities by Component Identifier and Version

To match advisories accurately, scanners must identify packages and versions. Plain package names can collide across ecosystems or namespaces. Package URLs (PURLs), CPEs where appropriate, ecosystem, namespace, version, and digest help reduce ambiguity.

A useful vulnerability record should contain:

- Detected component identifier and version.
- Advisory/CVE/GHSA or corresponding reference ID.
- Affected version range and fixed version if available.
- Severity and scoring source.
- Exploit conditions or known exploitation status.
- Dependency path and component location inside the artifact.
- Assessment of impactability on the product.
- Remediation action, assignee, and due date.

Do not merely match package names against a CVE list. An advisory may affect only a specific version, configuration, or feature. Conversely, a package can be misidentified due to a similar name. Verify identifier, version range, ecosystem, and advisory content before making a blocking decision.

## 9. Assessing Severity and Exploitability in Real Context

CVSS measures technical severity based on vulnerability characteristics. It helps prioritize, yet it does not fully reflect exploitability in a specific environment or organizational impact. Policies should combine multiple signals:

- **CVSS severity/score:** severity under the chosen scoring system.
- **Exploit availability:** whether public exploit code or real-world exploitation proof exists.
- **Known exploited status:** whether the vulnerability appears in a catalog confirmed to be actively exploited.
- **EPSS or exploitation probability signals:** helps estimate exploitation likelihood, not definitive proof.
- **Reachability:** whether the vulnerable component or function can be called in the application.
- **Exposure:** whether the vulnerable functionality is accessible from networks, users, or untrusted data.
- **Impact:** which data, services, and environments could be affected.
- **Fix availability:** whether a patched version or confirmed mitigation exists.
- **Runtime/build scope:** whether the dependency ships in runtime artifacts, runs only at build time, or serves only tests.

Reachability analysis helps prioritize, though it has limitations: static analysis can miss reflection, dynamic loading, plugins, or runtime-constructed call paths. Do not automatically dismiss a vulnerability merely because a scanner finds no call path. When using reachability to adjust gates, record methodology, coverage, and risk acceptance rationale.

A critical vulnerability in an Internet-exposed runtime dependency may demand faster remediation than a similar flaw in a tool running only in an isolated build environment. However, build dependencies can also execute code on runners and access secrets. Policies must account for impacts on both the pipeline and the product.

## 10. Defining Gates by Pipeline Stage

Not all checks must block at the exact same stage. Place gates where teams can handle results effectively while preventing non-compliant dependencies from reaching release.

| Stage | Checks | Purpose |
|---|---|---|
| Pull request | Dependency diff, new licenses, critical advisories, package sources | Catch risky changes early before merge |
| Resolve/build | Lockfiles, direct/transitive dependencies, plugins, and build tools | Evaluate the exact versions actually used |
| Package/image | Components actually inside artifacts, license notices, vulnerability scan | Detect discrepancies between manifests and outputs |
| Pre-release | Full policy, valid exceptions, SBOM, notice bundle, and scan results | Decide whether the artifact qualifies for release |
| Pre-deploy | Approved artifact digest, new advisory status, and active policy | Ensure the right artifact deploys and risk has not drifted out of bounds |
| Post-release | Monitor new advisories, artifact inventory, and impact on released versions | Re-evaluate products when vulnerability data changes |

Scanning at pull requests gives fast feedback, yet it is insufficient alone because dependencies can shift during resolution or build. Scanning final artifacts confirms packaged components, while post-release monitoring detects new advisories published after release day. Gates must share identifiers and digests to bind results to the exact product.

## 11. Blocking, Warning, and Exception Policies

Gates must distinguish decision levels so development teams know how to act. Alerts lacking clear owners or remediation deadlines often become long-term security debt.

Reference decision model:

| Outcome | Typical Conditions | Pipeline Action |
|---|---|---|
| Pass | No policy violations; reliable inventory and metadata | Proceed and store evidence |
| Warn | Low risk or obligations handled but monitoring needed | Proceed, create issue, or assign owner |
| Review | Unknown license, advisory needing context assessment, or incomplete data | Halt release gate until a documented decision is recorded |
| Fail | Prohibited license, vulnerability exceeding blocking threshold, or disallowed source | Block merge/release per policy |
| Error/Unknown | Scanner failure, advisory feed unreachable, or indeterminate outcome | Enforce defined error policy; never default to pass |

Specific thresholds must be defined by the organization based on product type, environment, and risk appetite. For example, an organization may block critical vulnerabilities with known exploits in production artifacts while setting remediation SLAs for lower severities. This illustrates policy design; never copy sample thresholds without evaluating operational capacity and organizational requirements.

Exceptions need a justification, scope of package/version/advisory, applicable artifact or repository, approver, mitigations, expiration date, and review conditions. Do not use a global suppression by package name when only one version or usage path was assessed. Expired exceptions must force gates to re-evaluate.

## 12. Policy When Scanners or Data Feeds Are Unavailable

If a scanner fails to run, advisory feeds are unreachable, or an inventory cannot be generated, the pipeline lacks sufficient evidence to conclude dependencies comply with policy. This state differs from a pass outcome.

Organizations should specify rules by criticality:

- For production releases or high-risk artifacts, require fail-closed behavior when mandatory results are missing.
- For development branches, allow short-term continuation if alerts are generated, run IDs are saved, and catch-up checks are required before the release gate.
- For emergency procedures, require authorized approval, narrow scope, clear expiration, and subsequent compensatory verification.
- Never cache old scan results and treat them as current if dependencies, artifacts, or advisory data changed.
- Record scanner version, feed timestamp, policy version, and data status to explain decisions.

Never configure "no results equals clean." An infrastructure error could silence security controls while the pipeline still reports success. If a degraded mode is needed, define it as an explicit separate state with clear conditions of use.

## 13. Managing False Positives, False Negatives, and Missing Data

SCA depends on package data, advisories, and identification rules. False positives occur when a package is misidentified, a version falls outside the affected range, or a scanner misinfers a license. False negatives occur when a dependency goes undetected, a binary lacks metadata, an internal package lacks an advisory feed, or the scanner holds stale data.

When assessing an alert:

1. Verify package identity, ecosystem, namespace, version, and digest.
2. Read the original advisory or license source rather than relying solely on scanner summaries.
3. Inspect the dependency path and location inside the artifact.
4. Determine affected conditions, usage, and exploitability.
5. Record the conclusion, evidence, reviewer, and review expiration.

Do not delete alerts from the system merely because a development team believes they are unaffected. Use scoped, justified suppressions so outcomes remain auditable. When a scanner fails to identify a package, supply metadata or perform manual evaluation; never convert `unknown` into `no vulnerability`.

## 14. Example Policy-as-Code for Dependency Gates

Policy-as-code enforces consistent rules across multiple repositories. The example below is pseudocode describing data and decisions; it is not a schema for any specific scanner.

```yaml
policy:
  version: "2026-01"
  license:
    allowed:
      - MIT
      - Apache-2.0
    allowed_with_obligations:
      - BSD-3-Clause
    review_required:
      - GPL-3.0-only
    prohibited:
      - LicenseRef-Company-Prohibited
    unknown: review

  vulnerability:
    block_when:
      - severity: critical
        scope: release-artifact
      - known_exploited: true
        scope: production
    review_when:
      - severity: high
        fix_available: false
    require_owner_and_due_date: true

  exceptions:
    require_approver: true
    require_expiry: true
    scope_to_component_version_and_finding: true
```

This example illustrates separating license policy, vulnerability policy, and exception policy. License lists and vulnerability thresholds must be approved by the organization; the values above are not legal recommendations or universal thresholds for every environment. When implementing, parsers must validate schemas, policies must be versioned, and changes must go through review.

A pipeline can process outcomes using logic like:

```text
inventory = resolve_components(lockfiles, build_outputs)
sbom = generate_sbom(inventory)
license_findings = identify_licenses(inventory)
vulnerability_findings = match_advisories(inventory)

license_decision = evaluate_license_policy(license_findings, policy.version)
vulnerability_decision = evaluate_vulnerability_policy(
    vulnerability_findings,
    artifact_context,
    policy.version
)

if inventory.is_incomplete or scanner.status != "success":
    decision = "UNKNOWN"
else:
    decision = combine_without_hiding_reasons(
        license_decision,
        vulnerability_decision
    )

record(sbom, findings, decision, policy.version, scanner.version)
if decision in ["FAIL", "REVIEW", "UNKNOWN"] and release_gate_requires_pass:
    stop_release()
```

The crucial point is keeping license and vulnerability reasons separate in the outcome. Aggregation functions must not lose visibility into which component violated which rule. Incomplete inventory or scanner error states must be surfaced clearly so pipelines never confuse them with pass.

## 15. Linking Scan Results to SBOMs and Artifact Digests

An SBOM (Software Bill of Materials) records the components present in a product or artifact. SBOMs can use formats like SPDX or CycloneDX. They help query impact when new advisories emerge, yet they are useful only if bound to the right artifact and sufficiently reflective of components.

Pipelines should:

- Generate SBOMs from resolved dependencies and/or actual artifacts.
- Record tool version, generation timestamp, data sources, and scan scope.
- Include package identifiers, versions, dependency relationships, and license info where available.
- Bind the SBOM to artifact digest, build run, commit, and provenance.
- Rescan the final artifact to catch components absent from lockfiles.
- Store policy results tied to the digest rather than saving detached reports unlinked to specific files.
- Protect SBOMs and reports against alteration after gates complete.

An SBOM is neither a safety certification nor proof that every dependency was detected. Dynamic components, vendored files, or binaries lacking metadata can be missed. Document the scope and limitations of SBOM generation.

When an artifact is promoted across environments, carry the same digest and same policy results. If an artifact is rebuilt, dependencies change, or content changes, the digest changes and corresponding checks must rerun. Never use scan results from one build to approve a different artifact merely because it shares a version name or tag.

## 16. Monitoring New Vulnerabilities After Release

An artifact passing gates today can still be affected by an advisory published tomorrow. Therefore, build-time checks must connect to release inventories and continuous monitoring workflows.

Post-release procedures should:

1. Store SBOMs and digests for every released version.
2. Monitor new advisories from data feeds appropriate to active ecosystems.
3. Match packages/versions in advisories against SBOMs of deployed or still-supported artifacts.
4. Assess scope, exploitability, exposure, and fixes.
5. Open tickets or incidents by severity, assigning an owner and due date.
6. Update dependencies, rebuild artifacts, and rerun gates where needed.
7. Record whether older artifacts were replaced, revoked, or kept active under a time-bound exception.

Do not monitor only the latest branch. Older versions may still run in production or remain un-upgraded at customer sites. Per-digest SBOMs pinpoint which artifacts contain affected dependencies.

## 17. Managing Internal Dependencies and Non-Public Sources

Organizations may use internal packages, forked dependencies, or private patches. Public scanners may fail to identify these components or lack complete license/advisory info. Maintain internal metadata including owner, upstream source, base version/fork, modifications, license, update process, and accountable owner.

For internal packages:

- Clearly identify internal namespaces and repositories to avoid confusion with identically named public packages.
- Scan dependencies inside the package, not only the wrapper package.
- Record licenses of both upstream code and internal modifications.
- Monitor upstream advisories and assess whether forks contain affected code.
- Pin digests/versions and protect publish permissions on internal registries.
- Never treat internal registries as unconditionally trustworthy; inspect write permissions, provenance, and review workflows.

For packages fetched from URLs or Git references, pin exact commits or digests, verify sources, and record metadata. Dependencies lacking stable versions or license info must be handled under the policy's unknown/review category.

## 18. Protecting Scanners, Data, and Policies

SCA results are only as trustworthy as scanner quality, feeds, and policies. Scanners, advisory databases, and policy files are critical pipeline components. If untrusted jobs can modify them, attackers can suppress alerts or alter gate thresholds.

Measures:

- Pin scanner versions or govern updates via a change process.
- Update advisory feeds with source verification and record data timestamps.
- Store policies in protected repositories or policy services with change control.
- Review any change that relaxes thresholds, adds licenses to allowlists, or creates suppressions.
- Prevent pull request jobs from overwriting databases, policies, or scan results used for releases.
- Keep decision logs and reports in stores with restricted write access.
- Separate scanner/policy admin privileges from routine build permissions.
- Check scanner versions and policy versions when analyzing incidents or comparing builds.

If scanners run as services, authenticate APIs and restrict upload/download permissions. Never send source code or sensitive metadata to external services beyond organizational boundaries. Define what data is sent, where it is stored, retention, and access rights.

## 19. Handling Policy-Violating Dependencies

When a gate flags an incompatible license or an over-threshold vulnerability, the pipeline must emit actionable detail so development teams can address it. A generic "SCA failed" message does not identify which component needs replacement.

Suggested workflow:

1. Identify the package, version, dependency path, and related artifact.
2. Classify the finding as license, vulnerability, source/provenance, or incomplete data.
3. Cross-check against the active policy version and verify whether a valid exception exists.
4. Propose a confirmed upgrade, replacement, removal, or mitigation.
5. Assign an owner and due date based on severity.
6. If an exception is needed, capture justification, scope, approver, expiration, and compensating controls.
7. Re-run scans on the updated dependency/artifact and confirm the finding is resolved.
8. Record the decision, digest, policy version, and final outcome.

Do not simply ignore packages or turn off scanners to unblock builds. To keep development moving, experimental branches may continue in a review state per policy; release gates must still require a valid decision before delivering artifacts to users.

## 20. Operational Metrics and Policy Improvement

Measurements should reflect coverage and remediation time rather than just counting findings. Useful metrics include:

- Percentage of repositories with lockfiles and direct/transitive dependency scanning.
- Percentage of released artifacts with digest-linked SBOMs.
- Percentage of dependencies with identified and classified licenses.
- Backlog count of packages with unknown or review-required licenses.
- Count of over-threshold vulnerabilities by severity, exploit status, and runtime scope.
- Median time from advisory detection to decision or fix.
- Percentage of exceptions with valid owners, approvers, and expirations.
- Percentage of releases with scan results bound to the exact artifact digest and policy version.
- Percentage of deployed artifacts reconciled against new advisories.

Do not set simplistic goals to reduce finding counts by increasing suppressions. Tracking exception volume, exception age, and verified finding rates helps spot when gates are being overly relaxed. Policies should be reviewed periodically with development, security, legal, and product owners to balance risk with operational feasibility.

## 21. Pre-Release Checklist for Dependencies

Before releasing an artifact, confirm:

- [ ] Inventory covers direct, transitive, build/test, vendored, and artifact/image components.
- [ ] Lockfiles and package sources are controlled; versions/digests are traceable.
- [ ] Licenses are identified from metadata and upstream sources; expressions are interpreted accurately.
- [ ] Unknown, restricted, or obligation-carrying licenses are handled per policy with recorded decisions.
- [ ] Notice/license bundles are generated and present in the release package when required by policy.
- [ ] Vulnerabilities are matched using exact package identities, ecosystems, and version ranges.
- [ ] Severity evaluation considers exploitability, exposure, reachability, impact, and fix availability per policy.
- [ ] Exceptions have specific scope, approvers, mitigations, and expiration dates.
- [ ] Scanners/feeds are operational; tool versions, data timestamps, and policy versions are recorded.
- [ ] SBOM reflects actual artifacts and is bound to digest, commit, run, and provenance.
- [ ] The final artifact has been scanned; scan results belong to the exact digest being released.
- [ ] No unknown states or scanner errors are converted into default passes.
- [ ] Processes exist to monitor new advisories after artifact release.

## 22. Application Principles

Evaluate licenses and vulnerabilities as two distinct policy axes tied together through the dependency and artifact inventory. Identify all direct, transitive, build/test, vendored, plugin, and image components; pin versions and sources; determine licenses from metadata and actual texts; match advisories by package identity and version range; and assess risk within product context.

Pipelines must produce `pass`, `warn`, `review`, `fail`, or `unknown` outcomes under approved policies. Every exception requires scope, an accountable person, and an expiration. SBOMs, scan results, license notices, provenance, and gate decisions must bind to specific artifact digests so they can be audited and re-evaluated when policies or vulnerability data change.
