# Dependency Review and Software Bill of Materials (SBOM)

## 1. Why review dependencies before deployment?

An application typically comprises components developed by many different parties: open-source libraries, internal packages, frameworks, runtimes, base operating systems, base images, plugins, build tools, and pre-packaged binaries. Each component brings its own security defects, software licenses, provenance, and support lifecycle. A vulnerability in a transitive library or a base image package can still affect the application even if developers never added that component directly.

**Dependency review** is the process of identifying, evaluating, and governing the components an artifact depends on before promoting it to target environments. A **Software Bill of Materials (SBOM)** is a structured record of components, versions, dependency relationships, and related metadata within a product or artifact.

An SBOM answers the question "what is this software made of?". It feeds vulnerability detection, license compliance, provenance tracing, and incident response when a package disclosure occurs. However, an SBOM alone does not prove software is secure, does not replace vulnerability scanning, and does not confirm whether a flaw is exploitable in actual execution paths.

For example, an `orders-api` service uses an HTTP library directly, which in turn depends on a URL-parsing package. A vulnerability in that transitive package may be disclosed after the image has already been released. If a team checks only directly declared packages, it will miss the risk-bearing component. An SBOM with a dependency graph traces which branch pulled that package in and which artifacts contain it.

Pre-deployment dependency review must determine:

- Exactly which source revision and dependencies produced the artifact?
- Which direct, transitive, build-time, and runtime packages are included?
- Do components originate from trusted registries or suppliers?
- Are there known vulnerabilities, malicious packages, unmaintained packages, or unsafe versions?
- Are all component licenses compatible with how the product is distributed?
- Is there an SBOM bound to the exact artifact digest and retrievable post-release?
- Which vulnerabilities must block release, which can be mitigated, and who owns remediation?
- When a new CVE emerges, can the team quickly locate every affected artifact and environment?

## 2. Classifying components in the software chain

A solid dependency inventory covers far more than the package list in an application's manifest file.

| Component category | Examples | Risks to consider |
|---|---|---|
| Direct dependency | Libraries explicitly declared in the project | APIs, versions, vulnerabilities, and licenses |
| Transitive dependency | Packages pulled in by other dependencies | Hard to spot; may sit deep in the dependency tree |
| Runtime dependency | Libraries loaded while the application runs | Can directly expand the attack surface |
| Build dependency | Compilers, plugins, build tools, compile-time packages | Can compromise artifacts or the pipeline |
| Test/development dependency | Test frameworks, linters, dev tools | Rarely enter runtime images, yet execute inside CI |
| Base image and OS packages | Linux distro, libc, shell, CA bundle | Base-layer vulnerabilities and support lifecycles |
| Vendored/bundled code | Source or binaries copied directly into the repository | Package scanners may fail to detect them |
| Plugins/extensions | Server, agent, or platform plugins | May load dynamically and not appear in static images |
| External services/clients | SDKs or clients calling external services | Contract, credential, quota, and supplier risks |
| Firmware/native binaries | Binaries, drivers, or native libraries | Hard to trace versions and build origins |

### Direct and transitive dependencies

Direct dependencies are explicitly declared by the project. Transitive dependencies are pulled in by other packages. Upgrading a single direct dependency can alter many transitive dependencies simultaneously. Retain the dependency graph—or at least parent-child edges—to identify which package introduced an affected component.

Do not rely solely on package names. Two packages can share a name across different registries; identical names in different namespaces or ecosystems represent distinct components. Record ecosystem, namespace, version, supplier, and standardized identifiers such as Package URL (purl) whenever possible.

### Build-time and runtime

A build-only package may never enter the runtime artifact, yet still holds access to read source, reach registries, or access pipeline secrets. Build dependencies must therefore be governed for supply-chain risk. Conversely, runtime packages inside containers may be absent from the application manifest if they originate from the base image or another build stage.

Clearly specify whether an SBOM describes the source tree, build environment, resolved packages, final image, or running software. These scopes are not equivalent.

## 3. What information does an SBOM contain?

An SBOM is a structured, machine-readable document supporting automated processing. A component record typically includes:

- Package or component name.
- Version or version identifier.
- Supplier, publisher, or vendor if known.
- Package URL (purl), CPE, or relevant external references.
- File or component hashes for content identification.
- Declared and detected licenses.
- Dependency relationships: which component depends on which.
- Document metadata: author/organization, creation timestamp, tool name, and tool version.
- Product metadata: product name, version, artifact, or release described.
- Origin or external reference links for deeper traceability.

An SBOM must accurately state its scope. If it lists only direct dependencies, document that limitation. If binaries or packages inside an image cannot be identified, do not claim the SBOM is completely exhaustive.

### Component identifiers

Names and versions may be insufficient to disambiguate packages. PURL standardizes identifiers across ecosystem, namespace, name, and version. CPE is widely used in product identification and vulnerability matching. Hashes verify that file or artifact content remains unaltered.

Not every component has a purl, CPE, or hash. Where identifiers are missing, record the raw name, package source, file path, supplier, and detection evidence to aid manual correlation.

### SBOMs and dependency graphs

A flat list shows which components exist, not which dependency pulled them in. A dependency graph traces the path from the application to an affected package, helping teams decide whether to upgrade a parent package, swap a child package, or remove an unnecessary branch.

## 4. Common SBOM formats

Two widely adopted formats are SPDX and CycloneDX.

| Format | Maintainer / focus | Typical strengths |
|---|---|---|
| SPDX | Linux Foundation; ISO/IEC 5962 standard | Component, license, copyright, file, and relationship metadata |
| CycloneDX | OWASP | SBOMs, dependency graphs, metadata, and supply-chain risk analysis |
| Tool-specific formats | Scanner/build platform vendors | Smooth intra-ecosystem integration, potentially lower interoperability |

SPDX excels when detailed package, license, file, snippet, and legal metadata are needed. CycloneDX is widely used in component risk management workflows, representing components, dependencies, services, and related context. Both can be exported in JSON, XML, or other specification-supported formats.

Never choose a format solely by tool branding. Verify whether downstream consumers parse the format, schema version, and required metadata fields. If an organization uses multiple tools, standardize on one primary format and maintain validated conversion capabilities.

### Document metadata and freshness

An SBOM should include a document ID or serial number, creation timestamp, tool name and version, described product, version, and artifact reference. When an artifact changes, the old SBOM no longer accurately describes the new artifact. Generate a fresh SBOM per immutable artifact or release candidate according to policy.

Never reuse an SBOM merely because the source version stayed the same. Base images, package registries, build arguments, or packaging steps can change even when source code does not.

## 5. Generating SBOMs from actual artifacts

Two common approaches exist:

- **Source/build-based SBOM:** analyzes manifests, lockfiles, source trees, and build environments to list declared or resolved dependencies.
- **Artifact/image-based SBOM:** inspects packages and files actually contained inside the final binary, archive, or container image.

Source-based SBOMs capture dependency graphs and package-manager metadata well. Artifact-based SBOMs reveal what is truly packaged, including OS packages, binaries, and files copied into images. Each approach can miss items the other detects.

Best practice combines both sources as appropriate:

1. Collect reviewed manifests and lockfiles.
2. Determine the resolved dependency graph.
3. Generate a source/build SBOM to preserve package and dependency relationships.
4. Generate an SBOM from the final artifact to verify what was actually packaged.
5. Diff the two results and account for any extra or missing components.
6. Bind the SBOM to the artifact digest, source revision, build ID, and release ID.
7. Store the document alongside the artifact or in a queryable evidence store.

### Container images

For containers, inspect:

- Base image and image digest.
- OS packages installed via package managers.
- Runtimes and system libraries.
- Application packages and bundled dependencies.
- Binaries copied from earlier build stages.
- Files added manually in Dockerfiles or build scripts.
- Plugins or agents loaded at container startup.

Multi-stage builds may keep build tools out of the runtime image, yet those tools remain part of the build supply chain. Maintain a separate build-environment inventory alongside the final image SBOM.

### Unindexed binaries and packages

Some files are copied directly or vendored without manifests. Use file hashes, filenames, version strings, package databases, symbols, or supplier info to identify them. Unidentified components must be clearly flagged with an owner and remediation process; never ignore them simply because a scanner could not classify them.

## 6. Keeping dependency graphs reproducible

Build outputs must be reproducible and explainable. If identical source revisions resolve different dependency versions on different runs, SBOMs and artifacts can drift without corresponding code reviews.

Key practices:

- Use package manager lockfiles to pin resolved dependency graphs.
- Pin base image versions and critical dependencies; use digests for images when immutability is required.
- Verify hashes or checksums when downloading external packages.
- Use controlled internal registries or proxies if the organization governs package sources.
- Restrict wildcard versions and floating tags in release builds.
- Record toolchains, compilers, build arguments, and build environments.
- Separate registry publish permissions from package download permissions.
- Review lockfile changes just like source code changes.
- Schedule regular dependency updates so old versions are not kept indefinitely.

Pinning does not mean freezing dependencies forever. Update deliberately, test thoroughly, and record changes. Lockfiles document exactly what a build used; they do not by themselves prove packages are safe.

### Registries and package sources

Prefer official or managed internal registries. Check namespaces, publishers, signatures, or verification metadata where ecosystems support them. Watch out for dependency confusion, typosquatting, lookalike package names, and newly published packages with anomalous behavior.

For internal packages, enforce dedicated namespace rules and explicit registry configurations so public packages with matching names cannot shadow internal ones. Never let package managers resolve across sources in an uncontrolled priority order.

## 7. Vulnerability review in dependencies

Vulnerability scanners cross-reference identified components against vulnerability databases and advisories, yielding identifiers such as CVEs, GHSAs, or vendor advisories. Evaluate affected versions, fixed versions, and applicability conditions.

A typical review workflow includes:

1. Generate the SBOM or inventory for the artifact.
2. Normalize component identities and versions.
3. Match against vulnerability databases and advisories.
4. Verify whether the package is genuinely present in the artifact or runtime.
5. Assess exploitability and exposure.
6. Choose an action: upgrade, replace package, apply mitigating configuration, remove, or approve an exception.
7. Re-scan and store updated results.
8. Monitor for newly disclosed vulnerabilities post-release.

Scanners can produce false positives due to misidentified packages, vendor-backported patches, non-standard versions, or stale advisories. False negatives can also occur when binaries lack metadata or scanners fail to recognize components. Findings must be triaged rather than treated as infallible conclusions.

### CVEs and severity scores

A CVE identifies a publicly disclosed vulnerability. CVSS expresses technical severity based on intrinsic vulnerability traits. A high CVSS score is an important signal, yet does not indicate whether an application is exploitable in its specific environment or what business impact exists.

During triage, also examine:

- Is the package actually used inside the artifact?
- Is the affected code path or feature invoked at runtime?
- Is the component reachable from networks or untrusted inputs?
- Do configurations, features, or deployment conditions reduce or increase exploitability?
- Is there a public exploit or evidence of active exploitation in the wild?
- How critical are the assets and data accessible to the component?
- Does a vendor-confirmed patch or workaround exist?

### Context-based prioritization

Combine severity, exploitability, exposure, asset criticality, and patch availability. A high-CVSS flaw in an unloaded or unreachable package still warrants tracking, though its priority may differ from an actively exploited flaw on a public endpoint.

Conversely, a lower-scoring flaw inside a component handling sensitive data with a known exploit may require immediate action. Never use a single CVSS threshold as a substitute for contextual analysis.

Where available, consult catalogs of confirmed exploited vulnerabilities and exploitation probability estimates such as EPSS. These complement CVSS for prioritization; they do not replace verifying affected versions, exploitation conditions, and the artifact's own exposure.

## 8. VEX and product impact status

**VEX (Vulnerability Exploitability eXchange)** is structured metadata enabling vendors or product teams to communicate a vulnerability's status for a specific product. VEX adds context to scanner output, especially when a component exists in an SBOM but exploit conditions do not exist in the product.

Common VEX statuses include:

- **Affected:** the product is impacted by the vulnerability.
- **Not affected:** the product is not impacted, accompanied by justification or evidence.
- **Fixed:** the product has been patched in a specific version or build.
- **Under investigation:** insufficient information to conclude yet.

Never mark a finding "Not affected" merely because no error has been observed. Provide concrete justification—such as the vulnerable code path not being packaged, the feature being disabled, or deployment controls eliminating exploitability—backed by evidence and an owner.

VEX does not erase CVEs from databases, replace SBOMs, or grant permanent exemptions. When artifacts, configs, or component usage change, VEX conclusions may require re-evaluation.

### Linking SBOM and VEX

An SBOM answers which components exist in a product. VEX answers how a specific product is impacted by a vulnerability. Combined, systems can filter scanner findings by product identity and verified impact status.

Bind VEX statements to the exact product, version, or artifact digest; record timestamp, issuer, justification, and evidence references. Never apply an old version's VEX statement to a new artifact without verification.

## 9. License review and usage obligations

Dependencies are distributed under diverse licenses. Including packages, modifying code, distributing binaries, or offering services can trigger distinct legal obligations depending on license terms and distribution model.

License review should examine:

- License identifiers and actual license texts bundled with the package.
- Whether the package offers multiple license options or exceptions.
- Whether NOTICE, copyright, or attribution files must be preserved.
- Whether source-code distribution or corresponding written offers are required.
- Whether modifications must be disclosed or original terms retained.
- Whether redistribution, trademark, patent, or usage restrictions exist.
- Whether direct and transitive dependency licenses conflict with product policy.

### License expressions and uncertain data

Packages may declare SPDX license expressions, dual-licensing choices, or incomplete metadata. License scanners can infer terms from file headers, yet outputs must be checked against actual license files and supplier documentation. Never treat an empty license field as "no obligations."

Licenses can be categorized as:

- **Approved:** reviewed and compliant with policy.
- **Conditional:** permitted only when specific obligations are met.
- **Restricted:** requires prior approval or applies only within defined scopes.
- **Prohibited:** disallowed in products per policy.
- **Unknown:** insufficient data to classify.

Escalate unknown or complex licenses to legal or open-source compliance owners. Automated scanners assist discovery; legal decisions depend on actual license texts, distribution channels, and organizational policy.

### Retaining compliance evidence

Archive license inventories, license texts, NOTICE files, attributions, review decisions, and approved exceptions alongside releases. Upgrading versions can change a package's license; never assume a newer release keeps the previous license.

## 10. Assessing supplier health and trustworthiness

Not all dependency risks are CVEs. A package might have zero published CVEs yet be unmaintained, stop receiving patches, follow weak release practices, or suffer maintainer account takeover.

Evaluate supply sources:

- Are maintainers or publishers verified?
- Does the package have a clear release history and support policy?
- Are there unusual releases, ownership transfers, or abrupt permission changes?
- Are code reviews, signed releases, or provenance in place?
- Does the repository show abandonment or unaddressed security issues?
- Does the package download external binaries or scripts during install or build?
- Are unnecessary dependencies removable or replaceable with safer alternatives?
- Does the vendor publish advisories and incident notifications?

### Malicious package risks

Malicious packages can execute install scripts, steal CI credentials, tamper with artifacts, open outbound connections, or inject code into dependencies. Restrict permissions and execution environments for package-installation steps; never expose production secrets to build steps that do not require them.

Warning signs requiring close scrutiny:

- Names closely mimicking popular packages (typosquatting).
- Sudden unexpected releases after long dormancy.
- Unexplained maintainer or repository changes.
- Install scripts acting outside normal scope.
- Packages fetching binaries from unrelated domains.
- Published artifacts mismatching declared source or provenance.
- Packages requesting excessive permissions unrelated to their function.

Do not declare a package malicious from a single weak signal alone. Gather evidence, isolate builds if necessary, notify owners, and follow supply-chain incident response procedures.

## 11. Container image and base image review

Container images are multi-layered artifacts. An application image may inherit base-image packages, add OS packages, copy binaries, and include application dependencies. Scanning only the application manifest misses base-layer risks.

Image review must determine:

- Which registry and digest the base image came from.
- Whether the image remains supported and receives security updates.
- Whether OS packages contain affected versions.
- Whether the image retains unnecessary shells, package managers, compilers, or tools.
- Whether files or binaries have unknown origins.
- Whether the image runs as a non-privileged user.
- Whether redundant packages enlarge the attack surface.
- Whether the final image has its own SBOM bound to its digest.

### Distroless and minimal images

Minimal images reduce installed packages and exploitable tools. However, minimal images do not guarantee security; applications, native libraries, and configurations can still harbor flaws. Balance attack surface reduction against debugging needs, runtime certifications, and operational requirements.

### Base image updates

When a base image receives patches, rebuild the application image from the new digest, re-scan the entire image, and verify behavior. Updating only a tag in a Dockerfile without pinning digests breaks build reproducibility. If a base image reaches end of life, plan a platform migration rather than silencing alerts.

## 12. Establishing dependency policies in CI/CD

Dependency review works best when integrated into build and release workflows with explainable gates and auditable outputs.

Reference pipeline:

1. **Source review:** check manifests, lockfiles, registry sources, and dependency diffs.
2. **Resolve:** construct the dependency graph in a controlled build environment.
3. **Build:** produce the artifact with minimal toolchains and permissions.
4. **Generate SBOM:** create source/build and final-artifact SBOMs as required.
5. **Vulnerability scan:** compare packages against advisory databases.
6. **License scan:** identify licenses, NOTICE files, and distribution obligations.
7. **Provenance/attestation:** record source, builder, build parameters, and artifact output.
8. **Policy evaluation:** classify findings and decide PASS, CONDITIONAL, or BLOCK.
9. **Sign and publish:** sign artifacts and evidence per procedure.
10. **Deploy verification:** verify the actually deployed image digest matches the scanned artifact.
11. **Continuous monitoring:** track new CVEs and update impact status.

### Policy-based gates

| Outcome | Example conditions | Decision |
|---|---|---|
| PASS | Valid SBOM, no policy-violating findings, approved licenses | Allow continuation |
| CONDITIONAL | Assessed risks with mitigations and assigned owner | Proceed only within approved scope/timeframe |
| BLOCK | Policy-violating vulnerabilities or licenses, untrusted package, or missing mandatory evidence | Block release |
| UNKNOWN | Insufficient scanner, registry, or metadata data to conclude | Await data or apply controlled exception process |

Never automatically treat scanner timeouts or SBOM generation failures as PASS. If policy mandates an SBOM, failing to produce one is a failed gate. Distinguish tool errors from security findings to pick the right response.

### Risk-based blocking thresholds

Policies can factor in severity, exploitability, public exposure, asset criticality, fix availability, and remediation timelines. For an actively exploited flaw in a package on a public request path, the gate may block immediately. For non-applicable findings supported by VEX evidence, continuation may be allowed. Every exception requires an owner, justification, mitigation, expiration date, and closure criteria.

## 13. Signing artifacts, provenance, and linking evidence

An SBOM is useful only if you can trust it describes the exact artifact. An SBOM can be swapped, attached to the wrong release, or generated from different source. Bind documents to artifact digests and protect their integrity.

Related concepts:

- **Artifact digest:** immutable content hash of the artifact, such as a container image digest.
- **Signature:** cryptographic signature verifying the artifact was signed by a trusted identity and unaltered.
- **Provenance:** metadata describing source, builder, process, and parameters that created the artifact.
- **Attestation:** structured evidence attached to an artifact or subject, such as an SBOM, provenance, or test results.
- **Verification:** checking signatures, issuer, subject digest, and policies before deploying.

An evidence chain links:

~~~text
source revision -> build run -> artifact digest -> SBOM -> scan report -> provenance/signature -> deployment record
~~~

Each link must preserve identifiers for backward traceability. Never sign an SBOM file while neglecting to verify which artifact it actually binds to.

### Do not confuse tags with digests

A container tag like `orders-api:latest` can point to different contents over time. Release records must store immutable digests, and deployments must pull the exact digest that was scanned, signed, and approved. If an image is rebuilt—even under the same tag or display version—the new digest must undergo full policy re-evaluation.

### Provenance alone does not guarantee safe code

Provenance shows how and where an artifact was produced. It does not prove source code is bug-free or the build process was error-free. Combine provenance, SBOMs, vulnerability scanning, code review, and builder hardening.

## 14. Managing findings, remediation, and exceptions

Every finding should be tracked as an owned work item with a lifecycle rather than buried inside a single build log.

A finding record should include:

- Component identity, version, and dependency path.
- CVE/advisory or license issue.
- Affected artifact digests and releases.
- Severity, exploitability, and exposure assessment.
- Evidence or VEX status.
- Recommended patch or replacement version.
- Owner, remediation deadline, and status.
- Temporary mitigation measures.
- Links to PRs, builds, and post-remediation scan results.

### Remediation statuses

- **NEW:** newly discovered, untriaged.
- **TRIAGED:** scope and risk level assessed.
- **IN_PROGRESS:** actively upgrading, replacing, or mitigating.
- **MITIGATED:** risk-reduction measures applied without removing root cause.
- **FIXED:** new artifact no longer contains affected component/version or is patched.
- **NOT_AFFECTED:** evidence confirms product is unaffected; must link justification.
- **ACCEPTED_EXCEPTION:** approved with expiration, owner, and mitigations.
- **CLOSED:** verified and complete.

### SLAs and prioritization

Remediation timelines should follow organizational policy and risk level. Prioritize actively exploited flaws, exposed components, and critical assets; lower-exposure findings may have different windows. Avoid applying rigid uniform SLAs across every CVE without considering exploitability, exposure, and fix availability.

When no patch is available, mitigate by disabling affected features, filtering inputs, restricting network access, swapping packages, or isolating workloads. Mitigations must be verified and given review dates; never let temporary workarounds become permanent states.

### Controlled exceptions

An exception requires an accountable owner, justification, specific artifact/scope, residual risk, mitigations, expiration date, and revocation conditions. Never grant blanket exceptions across all versions of a package when only one specific artifact was evaluated. Re-evaluate whether exceptions remain valid whenever artifacts or configs change.

## 15. Continuous monitoring after artifact release

Vulnerability databases and advisories evolve over time. An artifact that scanned clean at build time may contain a component targeted by a new CVE months later. Therefore, dependency review does not end when a pipeline passes.

Maintain inventories to:

- Locate every artifact containing a newly affected component/version.
- Identify which images are currently deployed in which environments.
- Prioritize services by exposure and criticality.
- Open tickets/remediation tasks for owners.
- Track time from disclosure to triage and remediation.
- Verify images were rebuilt and deployed—not merely patched in source.
- Update VEX or affected status as new evidence arrives.

### SBOMs must connect to deployment inventory

Registry SBOMs show which components reside inside artifacts. Deployment inventory shows where each artifact is running. Joining both answers: "Which images, clusters, environments, and owners are impacted by this CVE?"

Synchronize release IDs, artifact digests, services, environments, and deployment timestamps. Storing SBOMs solely by image tag can misidentify workloads when tags are reused.

### Data freshness and lifecycle

Update SBOMs when artifacts change. Re-run vulnerability scans when advisory databases update or per policy schedule. Update deployment inventories whenever workloads scale, roll out, roll back, or terminate. Stale inventory causes teams to overlook running artifacts or waste effort on retired builds.

## 16. Common limitations and mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Scanning only direct dependencies | Misses transitive dependencies | Generate full dependency graphs |
| Generating SBOMs only from source manifests | Misses OS packages or binaries in images | Scan final artifacts and reconcile |
| Treating SBOMs as safety certifications | Overlooks vulnerabilities and exploit context | Combine SBOMs, scans, VEX, and review |
| Using tags instead of digests | Cannot identify exact scanned content | Bind evidence to immutable digests |
| Ignoring build dependencies | Pipelines can be compromised via tools/packages | Inventory and govern build environments |
| Ignoring unknown licenses | Risks violating distribution obligations | Escalate for review and record evidence |
| Blocking every CVE on CVSS alone | False positives, backlogs, and rampant exceptions | Triage by exploitability and exposure |
| Failing to monitor CVEs post-release | Running artifacts become silently vulnerable | Continuous monitoring and deployment inventory |
| Treating scanner timeouts as clean | Releases proceed missing evidence | Use UNKNOWN status and clear policy |
| Not verifying package origins | Typosquatting and dependency confusion risk | Registry policies, namespaces, and provenance |
| Unbounded exceptions | Temporary risks persist indefinitely | Mandatory owners, expirations, and reviews |
| Unlinked SBOMs | Cannot prove which image a document describes | Store digest, release ID, and attestation |

### Coverage and accuracy

SBOM generators may miss bundled components, static binaries, dynamically installed packages, or runtime-loaded dependencies. Scanners may misidentify versions or apply inaccurate mappings. Record coverage, tool versions, artifact types, and detection limitations.

A "zero findings" scan means only that the tool detected no matches given its databases and detection capabilities at that moment. It does not prove an artifact has no vulnerabilities.

## 17. Example: reviewing an SBOM for orders-api before release

A team prepares to release `orders-api` version `4.7.0` as a container image using a Linux base image, Java runtime, application libraries, and TLS packages. The team must verify the artifact before deploying to production.

Sequence:

1. Review manifests and lockfiles, inspecting direct and transitive dependency changes.
2. Resolve dependencies inside a controlled build environment.
3. Build the image and capture its immutable digest.
4. Generate a source/build SBOM recording the dependency graph.
5. Generate an image SBOM capturing OS packages, runtimes, and binaries in the final image.
6. Reconcile both SBOMs and investigate unknown or differing components.
7. Run vulnerability and license scans, triaging findings by exposure and policy.
8. Create VEX statements with justification and evidence for non-applicable findings.
9. Generate provenance and sign the artifact/SBOM per policy.
10. Publish the artifact alongside SBOM, scan reports, and attestations.
11. Pre-deploy, verify the digest and signatures match the release record.
12. Post-deploy, link the digest to environment and service inventories to monitor new CVEs.

Example review outcomes:

| Finding | Assessment | Decision |
|---|---|---|
| Transitive package has a high CVE; affected code path is invoked on public requests | Exposed and patch available | Upgrade dependency, rebuild, and re-scan |
| OS package has an advisory, but vendor backported patch with unchanged version string | Verify package metadata and vendor advisory | Record evidence; mark not affected only after verification |
| Library has an unknown license | Insufficient compliance data | Escalate to owner/legal review prior to release |
| Build-time package absent from runtime image | Outside runtime attack surface, yet runs inside CI | Keep in build inventory and apply build controls |
| Scanner fails to recognize a manually copied binary | Incomplete coverage | Identify supplier/version/hash or replace with traceable artifact |

If the first finding remains unfixed or unmitigated per policy, the pipeline blocks the release. Even if a vulnerable build-time package is unreachable at runtime, the team evaluates CI runner and secret risks before deciding. Findings are never collapsed into a single "safe" label; each finding tracks status, evidence, and owner.

## 18. Dependency review and SBOM checklist

**Inventory and supply sources:**

- [ ] List direct, transitive, runtime, build, test, and OS dependencies.
- [ ] Identify base images, binaries, plugins, vendored code, and dynamically loaded packages.
- [ ] Record package name, ecosystem, version, supplier, and purl/hash where available.
- [ ] Verify registries, namespaces, publishers, and package origins.
- [ ] Review lockfiles and dependency diffs during code reviews.
- [ ] Assess abandoned packages, anomalous releases, and install scripts.

**SBOM and artifacts:**

- [ ] Select SPDX or CycloneDX based on consumers and policy.
- [ ] Generate SBOMs from source/build and final artifacts where appropriate.
- [ ] Capture dependency relationships and tool/document metadata.
- [ ] Reconcile components inside images against manifests.
- [ ] Bind SBOMs to artifact digest, source revision, build ID, and release ID.
- [ ] Store documents with access control and retention.
- [ ] Document coverage limits and unidentified components.

**Vulnerabilities and licenses:**

- [ ] Scan CVEs/advisories across dependency graphs and artifacts.
- [ ] Triage by severity, exploitability, exposure, and asset criticality.
- [ ] Check vendor advisories, backports, and false positives.
- [ ] Use VEX where appropriate with justification and evidence.
- [ ] Verify licenses, NOTICE files, attributions, and distribution obligations.
- [ ] Escalate unknown/restricted licenses to appropriate owners.
- [ ] Track remediation owners, deadlines, and exception expirations.

**CI/CD and post-deployment:**

- [ ] SBOM generation, scanning, and policy evaluation act as explicit gates.
- [ ] Scanner or metadata errors yield UNKNOWN status per policy.
- [ ] Artifacts are signed and provenance is retained where required.
- [ ] Deployments use the exact scanned and approved digest.
- [ ] Retain scan reports, SBOMs, attestations, and release records.
- [ ] Synchronize deployment inventory with artifact digests.
- [ ] Monitor new CVEs and open remediation tasks for running artifacts.
- [ ] Verify remediation via fresh builds, scans, and deployments.

## 19. Connecting dependency review to deployment security

Dependency review and SBOMs give teams visibility into what components compose an artifact, where they come from, how they depend on each other, and what known risks exist. Combining inventory with vulnerability scanning, license review, VEX, provenance, and artifact digests enables evidence-based release decisions rather than relying merely on green builds.

A trustworthy process starts from lockfiles and governed package sources, produces SBOMs for actual artifacts, evaluates vulnerabilities and licenses, addresses findings by exposure, and binds results to immutable deployed artifacts. Post-release, deployment inventories and continuous vulnerability monitoring track emerging CVEs to pinpoint exactly which systems need updates.

SBOMs form the foundation of software supply-chain observability. Their value stems from completeness, accuracy, timeliness, traceability, and binding to exact artifacts. When every finding has a clear owner, evidence, deadline, and status, CI/CD blocks risks before release and accelerates response when new risks surface after deployment.
