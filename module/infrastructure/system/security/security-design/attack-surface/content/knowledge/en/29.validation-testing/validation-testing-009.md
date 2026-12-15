# Dependency Scan: Detecting and Managing Risks from Dependent Components

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain dependency scanning and its role in protecting the software supply chain.
- Distinguish component vulnerability scanning, software composition analysis, SBOM, and license checking.
- Inventory direct dependencies, transitive dependencies, OS packages, base images, and bundled components.
- Evaluate findings by severity, exploitability, reachability from the application, and business impact.
- Integrate dependency scanning into development, CI/CD, release, and operations workflows.
- Remediate findings, upgrade or replace components, document exceptions, and monitor risks continuously.

## 2. What is a dependency scan?

A **dependency scan** inspects the libraries, packages, frameworks, modules, base images, and software components used by an application to uncover known risks or issues related to provenance, licensing, and integrity.

An application rarely consists solely of code written by its own development team. It typically relies on direct libraries, pulled-in packages, runtimes, OS components, container images, build plugins, and deployment tools. A vulnerability in a dependency can impact the application even when first-party business code contains no matching bug.

Dependency scanning helps answer:

- Which components and versions is the application using?
- Which components have published vulnerabilities or signs of compromise?
- Is a component used directly or pulled in transitively by another dependency?
- Is the component actually present in the deployed artifact?
- Is the vulnerable functionality invoked or exposed by the application?
- Are fixes or safe replacement versions available?
- Do components come from trustworthy origins, licenses, and suppliers?

Dependency scanning is a supply chain risk management activity. It must be paired with asset inventory, version management, artifact inspection, release governance, and post-deployment monitoring.

### 2.1. Distinguishing related activities

| Activity | Objective | Typical Output |
|---|---|---|
| Dependency vulnerability scan | Find packages with versions affected by vulnerabilities | Package list, advisories, CVEs, and risk levels |
| SCA (Software Composition Analysis) | Analyze components, versions, relationships, and licenses | Component inventory, dependency graph, license findings |
| SBOM (Software Bill of Materials) | Enumerate components present in a product or artifact | Component catalog with identifiers and versions |
| Container image scan | Inspect packages and layers inside an image | Vulnerabilities in OS packages, runtimes, and libraries |
| License compliance | Identify license obligations and usage risks | License inventory, obligations, and cases needing review |
| Malware / package integrity check | Detect malicious packages or tampering signs | Package alerts, hashes, sources, and integrity evidence |

These activities may share input data but do not replace one another. An SBOM shows which components are present; it does not prove they are vulnerability-free. A scanner detecting CVEs does not automatically verify package provenance is trustworthy.

### 2.2. Direct and transitive dependencies

- **Direct dependency:** a package explicitly declared in project manifests or configs.
- **Transitive dependency:** a package pulled in by another dependency.
- **Optional or development dependency:** a package used only for a specific feature, environment, or build phase.
- **Vendored dependency:** library code copied directly into the repository or source tree rather than installed from a package registry.
- **Runtime / OS dependency:** runtimes, OS packages, or base components present in the deployment environment.
- **Build-time dependency:** plugins, compilers, actions, or tools used in pipelines that can affect build artifacts.

A transitive package can pose major risk if it sits on a critical execution path. Never scan only direct dependency lists.

## 3. Component sources to inventory

### 3.1. Manifests and lockfiles

Manifests declare the packages a project requests. Lockfiles typically capture resolved versions and concrete dependency relationships. Depending on the ecosystem, look for files such as:

| Ecosystem | Manifest or Config | Lockfile or Lock Data |
|---|---|---|
| JavaScript / TypeScript | package.json | package-lock.json, yarn.lock, pnpm-lock.yaml |
| Python | pyproject.toml, requirements*.txt | poetry.lock, uv.lock, pip-tools output |
| Java / Kotlin | pom.xml, build.gradle | Gradle lockfile or dependency lock |
| .NET | *.csproj, Directory.Packages.props | packages.lock.json |
| Go | go.mod | go.sum |
| Rust | Cargo.toml | Cargo.lock |
| Ruby | Gemfile | Gemfile.lock |
| PHP | composer.json | composer.lock |

Filenames are indicative only. A repository may use multiple package managers or store dependencies in subdirectories, workspaces, and separate modules. Identify the actual build setup to avoid incomplete scans.

### 3.2. Components in artifacts and deployment environments

Scanning a source repository can miss packages added during the build or present at runtime. Inspect:

- Container images and base image layers.
- OS packages installed inside images or virtual machines.
- Runtimes: JDK, .NET runtime, Python runtime, Node.js, and system libraries.
- Binaries fetched externally or packaged manually.
- Plugins, actions, build extensions, and release tools.
- Artifacts copied from other pipelines or registries.
- Components loaded dynamically at application startup.

Scanning built artifacts confirms which components are actually packaged. Scanning source and lockfiles remains necessary to catch issues early in development and trace dependency origins.

### 3.3. Vendored and poorly identified dependencies

Libraries copied into a repository may not appear in manifests. Use file inventories, hashes, metadata, module names, copyright notices, and cross-checks against upstream releases to identify them.

If name or version cannot be determined, record the component as unidentified. Never guess versions solely from folder names. For critical components, verify origin, commit, checksum, or provenance.

### 3.4. Dependency inventory template

| Field | Information to Record |
|---|---|
| Component ID | Package, module, or image identifier |
| Name and version | Package name, version, and ecosystem |
| Source | Registry, repository, vendor, or internal source |
| Relationship | Direct, transitive, vendored, runtime, or build-time |
| Parent dependency | Direct package that pulled the component in |
| Location | Repository, manifest, image, or artifact |
| Purpose | Business or operational function |
| Owner | Accountable application or platform team |
| Release | Artifact, environment, and product version containing the component |
| License | License identifier and review status |
| Evidence | Lockfile, SBOM, scanner output, hash, or provenance |

## 4. Vulnerability detection and matching

### 4.1. Vulnerability data sources

Scanners typically match component inventories against advisory feeds and vulnerability databases. Findings can originate from:

- Published CVEs and vulnerability descriptions.
- Vendor or open-source project advisories.
- Package registry security databases.
- OS or distribution security bulletins.
- Alerts on yanked, malicious, or superseded packages.
- Patch metadata, affected version ranges, and fixed versions.

Data updates over time and may occasionally vary across package names, ecosystems, versions, or affected conditions. Preserve the advisory source, matching date, and scanner/database version for reproducibility.

### 4.2. Component identification

A package name alone may be insufficient to identify a component accurately. Match ecosystem, namespace, publisher, version, package URL, or equivalent identifiers.

For instance, the same name may appear across different registries or organizations. An internal package may collide with a public package name. Registry and namespace configurations must be checked to avoid confusion.

### 4.3. Version ranges and affected conditions

Not every version of a package is affected by a given CVE. Advisories may specify:

- Affected version ranges.
- First fixed version.
- Versions affected only when a specific feature is enabled.
- Required configuration or platform conditions.
- Disputed, withdrawn, or unpatched statuses.
- Workarounds or temporary mitigations.

Do not rely on naive string comparison of versions. Some ecosystems apply special versioning rules, backport patches, or maintain separate release branches. Use ecosystem-appropriate version comparators and verify against vendor advisories.

### 4.4. SBOM and component formats

An SBOM lists the components inside a product or artifact. It may contain:

- Name, version, and supplier.
- Package URL or component identifier.
- Relationships between components.
- Checksums or hashes.
- Licenses.
- Tool and generation timestamp metadata.
- Provenance or origin metadata when supported.

An SBOM must bind to a specific artifact, such as an image digest or release version. Attaching it only to a repository name leaves ambiguity about which build it represents.

Conceptual SBOM structure example:

~~~yaml
artifact:
  name: orders-service
  version: 2.4.1
  digest: sha256:example-digest
components:
  - name: web-framework
    version: 4.8.2
    ecosystem: package-registry
    relationship: direct
  - name: parser-library
    version: 1.6.0
    ecosystem: package-registry
    relationship: transitive
generated:
  timestamp: 2026-11-28T00:00:00Z
  tool: sbom-generator
~~~

This is an illustrative example, not a full standards-compliant SBOM format. In practice, select an appropriate standard such as SPDX or CycloneDX and ensure metadata links to the actual artifact.

## 5. Risk assessment

Prioritization should not rely on CVSS scores alone. A high-scoring dependency that is neither on an execution path nor deployed requires different handling than a lower-scoring package directly exposed on a critical endpoint.

### 5.1. Factors to consider

- **Severity:** severity per advisory and CVSS.
- **Exploitability:** availability of exploits, active exploitation, or high exploitability likelihood.
- **Exposure:** whether the component sits in an Internet-facing app, internal service, or only the build environment.
- **Reachability:** whether vulnerable code can be invoked under actual configuration.
- **Privilege and impact:** which data, execution privileges, tenants, or critical systems could be affected.
- **Compensating controls:** sandboxes, network restrictions, disabled features, or existing mitigations.
- **Fix availability:** whether patches, workarounds, or replacement versions exist.
- **Operational impact:** whether upgrading could break compatibility or cause outages.

Reachability analysis reduces noise but is not always exact. Tools can miss dynamic call paths, reflection, plugins, or runtime configurations. Never treat "unreachable" as absolute proof of zero risk.

### 5.2. Combining CVSS, EPSS, and exploitation intelligence

- CVSS characterizes intrinsic vulnerability severity.
- EPSS estimates the probability of real-world exploitation within a forecast window.
- Active exploitation alerts or known exploited vulnerability catalogs can shift priorities.
- Asset context, reachability, and affected data determine organizational impact.

These metrics mean different things and evolve over time. Record retrieval dates and reference sources. Never arbitrarily add or multiply scores unless the organization has defined a formal scoring methodology.

### 5.3. Remediation priority matrix

| Priority | Indicators | Action |
|---|---|---|
| Urgent | Actively exploited or directly threatens crown jewels with clear reachability | Isolate or mitigate immediately; plan emergency patching |
| High | High severity, exposed application, feasible execution path, or sensitive data | Prioritize upgrade within short SLA |
| Medium | Vulnerable component with limited exposure or exploitability | Schedule update, verify workarounds, and monitor |
| Low | Low impact, undeployed component, or verified mitigating controls | Document rationale, monitor, and re-evaluate on changes |

This matrix is an initial operational triage guide. Organizations must define SLAs, approvers, and workflows aligned with their risk policy.

## 6. Integrating dependency scanning into development

### 6.1. On pull requests

- Scan manifests and lockfiles when dependencies change.
- Diff new results against the main branch baseline.
- Display package, advisory, affected version, and suggested fixed version.
- Block merges per published policy, such as urgent vulnerabilities or malicious packages.
- Allow developers to request justified exception reviews.

Scanning at pull request time catches issues early while changes are small. Avoid blocking every new finding without clear rules, as noisy or irrelevant alerts undermine workflow adoption.

### 6.2. During build and packaging

- Scan all resolved dependencies.
- Generate an SBOM for the artifact or image.
- Scan OS packages and base images.
- Record digest, version, commit, and build identity.
- Verify package and artifact origins.
- Store scan results alongside release metadata.

### 6.3. Before release

- Re-scan the final artifact.
- Verify results correspond to the exact digest being deployed.
- Check for newly disclosed vulnerabilities since the previous build.
- Review active exceptions.
- Confirm component provenance and license compliance.
- Require approval for risks exceeding thresholds.

### 6.4. Post-deployment

- Maintain an inventory of running artifacts.
- Match new advisories against existing SBOMs.
- Identify releases, services, and environments containing affected components.
- Create remediation tickets assigned to owners with SLAs.
- Track patching status and re-verify after updates.

A dependency can become newly vulnerable after an application ships. Therefore, build-time scanning must pair with continuous monitoring anchored on SBOMs and runtime inventories.

### 6.5. Conceptual pipeline example

~~~yaml
stages:
  - dependency_inventory
  - dependency_scan
  - build
  - sbom
  - artifact_scan
  - policy_check
  - publish

dependency_inventory:
  run:
    - detect_manifests_and_lockfiles
    - resolve_component_inventory

dependency_scan:
  run:
    - scan_components_against_advisories
    - store_findings_with_source_and_timestamp

sbom:
  run:
    - generate_sbom_for_build_artifact
    - bind_sbom_to_artifact_digest

artifact_scan:
  run:
    - scan_container_and_os_packages
    - scan_final_artifact

policy_check:
  run:
    - evaluate_severity_and_exploitability
    - evaluate_exception_expiry
    - require_approval_if_policy_demands
~~~

This is an illustrative pipeline diagram, not direct syntax for a specific CI platform. In implementation, use runners, scanners, and commands suited to your organization's ecosystem.

## 7. Handling findings and upgrading dependencies

### 7.1. Validating findings

Before fixing, verify:

- Are the package and version actually present in the artifact or runtime?
- Does the advisory match the right ecosystem and namespace?
- Does the version fall inside the affected range?
- Is the package invoked or enabled under current configurations?
- Has the vendor backported a patch?
- Are official fixes or workarounds available?

If a scanner reports a package absent from the artifact, inspect the SBOM, build logs, and image digest before closing the finding.

### 7.2. Choosing a remediation option

Common options include:

- Upgrading to a patched version.
- Upgrading a parent package to pull in a safe transitive version.
- Applying a maintenance release or vendor-supplied patch.
- Replacing the dependency with an actively maintained component.
- Removing unused dependencies.
- Disabling the affected feature or applying a temporary workaround.
- Isolating the function or restricting access paths while awaiting a patch.

Do not force an override directly in a lockfile if parent packages require incompatible APIs or versions. Inspect the dependency graph and update cleanly within ecosystem rules.

### 7.3. Post-upgrade testing

- Run relevant unit and integration tests.
- Check for API or behavioral changes.
- Check performance, memory, and runtime errors.
- Check migrations or schemas if the dependency affects data.
- Re-scan lockfiles and artifacts.
- Confirm the finding disappears in the target release.
- Verify the package is not pulled back in by another dependency.

Close a finding only with evidence from the target artifact or environment after fixing. Opening a pull request or editing a manifest alone does not prove the fix is deployed.

## 8. Managing malicious packages and supply origins

Dependency scanning is not only about CVEs. Packages can pose threats through origin, behavior, or distribution.

### 8.1. Indicators to watch for

- Packages with names closely mimicking popular packages from different publishers.
- Newly published packages with unusual changes or broad permissions.
- Packages yanked, flagged as malware, or carrying registry advisories.
- Unexpected maintainer or repository changes.
- Artifacts mismatching published checksums or provenance.
- Dependencies downloading code or binaries from uncontrolled sources.
- Build scripts or post-install hooks performing out-of-scope actions.
- Internal packages colliding with public packages due to registry misconfiguration.

### 8.2. Controlling package sources

- Use controlled internal registries or proxy caches where appropriate.
- Verify publishers, namespaces, and download origins.
- Pin versions and commit lockfiles to source control.
- Verify checksums, signatures, or provenance where supported by providers.
- Restrict write permissions to internal package registries.
- Review new dependencies and packages with install scripts.
- Maintain procedures to yank packages and purge caches if malicious components are found.

Version pinning makes builds reproducible but does not guarantee a package is safe. If a pinned version proves malicious, have a workflow to replace it and rebuild artifacts.

### 8.3. Securing the build chain

Build runners and plugins are also product dependencies. You should:

- Inventory actions, plugins, images, and tools used by pipelines.
- Pin by version or immutable reference where appropriate.
- Restrict runner token permissions.
- Separate build, test, artifact signing, and deploy by role.
- Protect caches and artifact stores.
- Record build identity, commit, and input sources.
- Monitor pipeline and plugin source changes.

## 9. Licenses and usage obligations

A package without CVEs can still create risk if its license conflicts with how the product is distributed.

You should:

- Identify component license identifiers.
- Inspect LICENSE, NOTICE, and attribution requirements.
- Review source-distribution or notice obligations where applicable.
- Check license compatibility across components in the same product.
- Document components with unknown licenses.
- Escalate cases needing legal interpretation to the responsible team.

Scanners can detect licenses from metadata or package files, but results may be inaccurate or incomplete. Never treat automated labels as legal conclusions. Preserve source evidence and a review workflow.

## 10. Managing exceptions and scan data quality

### 10.1. Classifying false positives and undetermined states

A finding may need review if:

- The package is absent from deployed artifacts.
- The advisory misidentifies the package or version.
- The vendor release includes a backported patch.
- Exploitation preconditions do not exist in live configurations.
- The scanner misunderstands version schemes or package metadata.

Document rationale, evidence, reviewer, and review date. Never mark generic false positives without supporting evidence.

### 10.2. Time-bound exceptions

Each exception should record:

- Affected component and advisory.
- Affected releases, artifacts, and environments.
- Reason why upgrading is not yet possible.
- Assessed impact and exploitability.
- Temporary compensating mitigations.
- Owner and approver.
- Expiration date and closure criteria.

Exceptions must be re-evaluated when new exploits emerge, patches ship, configurations change, or the component expands in scope.

### 10.3. Scan quality and coverage

Monitor these issues:

- Repositories or modules unrecognized by scanners.
- Lockfiles out of sync with manifests.
- Deployed images lacking SBOMs.
- Unidentified vendored dependencies or binaries.
- Outdated scanner databases or non-running pipelines.
- Results not linked to artifact digests.
- Failed scan jobs ignored silently while pipelines still release.

A zero-finding report does not mean zero risk if scanning fails to cover source, artifacts, and runtime.

## 11. Continuous monitoring and governance metrics

### 11.1. Post-release tracking

- Match new advisories against SBOMs and runtime inventories.
- Track package versions running in production.
- Link components to service owners and business criticality.
- Detect older artifacts still running after patched releases ship.
- Track time from advisory publication to assessment and remediation.
- Re-verify results after every upgrade.

### 11.2. Tracking metrics

| Metric | Meaning |
|---|---|
| Percentage of repositories scanned | Measures source coverage |
| Percentage of artifacts with SBOMs | Measures release inventory coverage |
| Percentage of dependencies with owners | Measures accountability |
| Vulnerabilities by priority level | Tracks risk-weighted backlog |
| Time to triage findings | Measures triage speed |
| SLA remediation compliance | Measures remediation execution |
| Number of overdue exceptions | Exposes unaddressed temporary risks |
| Reappearance rate | Identifies dependencies being pulled back in |
| Percentage of artifacts traceable to SBOMs | Measures supply chain traceability |

Measure by deployed artifacts and service criticality. Total CVEs across a repository do not accurately reflect risk if packages are unbundled or lack execution paths.

### 11.3. Dependency scan checklist

- [ ] Inventoried manifests, lockfiles, direct, and transitive dependencies.
- [ ] Accounted for vendored code, binaries, runtimes, OS packages, and base images.
- [ ] Scanned source, final artifacts, and deployed images.
- [ ] Results linked to package identity, version, source, and scan timestamp.
- [ ] SBOMs exist for critical artifacts and bind to digests.
- [ ] Advisories verified by ecosystem, version range, and vendor.
- [ ] Risks prioritized by severity, exploitability, reachability, and impact.
- [ ] Scanning integrated into pull requests, builds, releases, and operations.
- [ ] Upgrade, regression testing, and post-deployment verification workflows exist.
- [ ] Malicious packages, registry sources, and provenance are inspected.
- [ ] Licenses identified and review-needed cases routed appropriately.
- [ ] Exceptions include evidence, owners, mitigations, and expiration dates.
- [ ] Continuous monitoring matches new advisories against runtime inventories.
- [ ] Failed scans or coverage gaps are handled per explicit policy.

## 12. Self-check exercises

**Exercise 1 — Transitive dependencies**

An application declares a framework directly. The scanner flags a transitive library with a critical CVE. Identify what information to gather before deciding how to upgrade.

**Hint:** identify the parent package, resolved version, affected range, execution path, artifacts containing the package, advisory, fixed version, and upgrade compatibility.

**Exercise 2 — SBOMs and artifacts**

A repository has an SBOM, yet the production image is built by a separate pipeline. Analyze why the existing SBOM is insufficient to prove the running image shares the same components, and propose how to link evidence.

**Hint:** bind the SBOM to the image digest, build identity, commit, timestamp, and registry artifact. Re-scan the final image and reconcile against runtime inventory.

**Exercise 3 — Remediation prioritization**

One package has a high CVSS score but is not bundled into production. Another has a medium CVSS score but sits on an Internet-facing endpoint and is actively exploited. Propose how to prioritize remediation and what evidence to record.

**Hint:** combine exploitability, exposure, reachability, asset impact, available patches, and mitigating controls. Record evaluation date and data sources.

## 13. Conclusion

Dependency scanning shows organizations which components are in use, which vulnerabilities can affect them, and which artifacts need updates. To reduce supply chain risk, inventory direct, transitive, vendored, runtime, and container dependencies; match against reliable advisories; prioritize by exploitability and deployment context; integrate scanning into pipelines; generate artifact-bound SBOMs; and maintain remediation alongside post-release monitoring.
