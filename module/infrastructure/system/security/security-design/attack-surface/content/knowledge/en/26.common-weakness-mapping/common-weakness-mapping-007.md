# Vulnerable component

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Common weakness mapping** chapter. It guides how to identify software components containing vulnerabilities, determine where those components are used, and evaluate exploitability in real architectures. Libraries, frameworks, plugins, base images, runtimes, and operating system packages can all expand the attack surface. Risk management requires combining component inventories, vulnerability intelligence, exposure levels, data flows, and potential impact on assets.

## 1. What is a vulnerable component?

A **vulnerable component** is a software component whose version, configuration, or usage contains an exploitable security weakness. Components may be developed internally or sourced from third parties. Common types include:

- Direct libraries and transitive dependencies.
- Web frameworks, SDKs, plugins, extensions, and integration modules.
- Runtimes, compilers, package managers, and build tools.
- Operating system packages, drivers, firmware, and device components.
- Base images, container images, appliances, and virtual machine images.
- Monitoring agents, administration tools, CI/CD runners, and software installed on hosts.
- Components embedded in commercial products or vendor-operated services.

A component may be vulnerable due to code bugs, insecure default configurations, enabled dangerous features, missing patches, or end of vendor support. A component does not have to be invoked directly by the application: a transitive dependency or a package in a base image can still affect the running process.

Not all component alerts carry equal risk. A vulnerable version that is not deployed, not on an execution path, or unreachable from threatened zones may have lower exposure. Conversely, an easily exploitable library in a public-facing endpoint can create a direct attack path to sensitive data or privileges.

## 2. Why do components add to the attack surface?

Modern applications are assembled from many packages, images, and services. Each component brings its own code, execution privileges, configuration, distribution source, and lifecycle. When an organization lacks complete visibility into which components are in use, assessments and patching may miss a critical entry path.

| Risk source | Example | Possible impact |
|---|---|---|
| Disclosed vulnerability | Request-handling library has a remote code execution flaw | Attacker executes code within the application process |
| Transitive dependency | A package deep in the dependency tree has a data parsing flaw | Application is affected even though the dev team never calls it directly |
| Unsupported component | Old runtime no longer receives patches | New vulnerabilities never receive official fixes |
| Weak configuration | Plugin enables an administrative interface or debug mode | Information disclosure or unintended functionality exposed |
| Compromised supply chain | Package or build artifact is altered | Malicious code introduced into the pipeline or product |
| Package confusion | Dependency confusion or typosquatting | Malicious package mistakenly installed from an untrusted registry |
| Uncontrolled image | Container holds outdated OS packages or secrets in layers | Attacker exploits the service or extracts secrets |
| Lack of ownership | No one is responsible for updating an old plugin | Vulnerability persists unmonitored for a long time |

Components appear across development, build, testing, and production environments. Build tools or runners with access to source code, signing keys, and deployment credentials can be high-value targets even when they do not serve Internet requests.

## 3. Component inventory and SBOM generation

To manage vulnerabilities, you must first know which components exist, where they reside, and what they are used for. Build an inventory from multiple sources: package manager manifests and lockfiles, build outputs, SBOMs, container registries, host inventories, firmware images, SCA tools, and runtime checks.

A **Software Bill of Materials (SBOM)** is an inventory of software components inside a product or artifact. An SBOM helps link package names, versions, suppliers, and dependency relationships to vulnerability advisories. An SBOM must be tied to a specific artifact or release; a generic project-wide SBOM may not accurately reflect what was packaged and deployed.

A useful component record should contain the following fields:

| Field | Meaning |
|---|---|
| Component ID | Stable identifier, such as Package URL (PURL) or CPE where appropriate |
| Name and version | Exact package name and resolved version |
| Supplier / source | Vendor, registry, repository, or download origin |
| Dependency relation | Direct, transitive, runtime, build-time, or embedded |
| Artifact | Image, binary, package, or release containing the component |
| Deployment location | Service, host, cluster, region, or device using it |
| Owner | Team responsible for updates and risk acceptance |
| Reachability | Functions, endpoints, parsers, or data flows that can trigger the component |
| Privilege and data | Process privileges and assets the component can impact |
| Support status | Supported, nearing end of support, or end-of-life |
| Evidence | SBOM, manifest, scanner results, image digest, and collection timestamp |

Distinguish components declared in manifests from components actually packaged. Lockfiles show resolved dependency versions; artifact SBOMs show packaged contents; runtime inventories confirm where artifacts are running. Combining these sources reduces blind spots.

## 4. Identifying vulnerabilities and matching versions

Vulnerability intelligence sources include vendor advisories, CVE databases, package registry alerts, project security notices, and SCA tool findings. Each alert must be matched against component identifiers, versions, affected ranges, and exploitation preconditions.

Do not compare version strings lexicographically alone. Ecosystems have varying versioning rules and backport practices. An OS distribution may retain an older version number while backporting security patches. Use vendor advisories or ecosystem-appropriate version comparison rules and record evidence.

Key concepts to distinguish:

- **CVE:** a public identifier for a documented vulnerability.
- **CWE:** a classification of software weakness types, such as improper access control or unsafe input handling.
- **CVSS:** a score and vector describing the technical severity of a vulnerability under a standard version.
- **EPSS:** an estimate of the probability a CVE will be exploited in the wild within a forecast window.
- **Known exploited vulnerability catalog:** a list of vulnerabilities confirmed by an authoritative body as actively exploited in the wild, if applicable within organizational scope.

These metrics aid analysis but do not replace architectural assessment. A high CVSS score does not automatically mean every instance is exploitable from the Internet; a low CVSS score does not guarantee safety if the component sits on a critical attack path or leads to elevated privileges.

## 5. Assessing exploitability in architecture

After confirming a component is affected, determine whether exploitation conditions exist in the running environment. Assess across multiple dimensions:

1. **Presence:** is the affected version actually present in the artifact or runtime?
2. **Reachability:** is the vulnerable function invoked by requests, messages, files, or externally controlled data?
3. **Exposure:** is the component Internet-facing, on an internal network, on an admin endpoint, or only in the build pipeline?
4. **Exploit preconditions:** what privileges, user interaction, configuration, or conditions does an attacker need?
5. **Privilege:** does the process running the component have permissions to read secrets, write data, access cloud metadata, or administer systems?
6. **Impact:** if exploited, which assets are affected and what lateral movement is possible?
7. **Compensating controls:** do segmentation, sandboxing, WAFs, restricted privileges, or mitigating configurations genuinely block the exploit path?

A component may sit in the dependency tree while the vulnerable code path is stripped from the artifact or disabled in deployment config. That provides helpful evidence for reachability assessment, though it must be re-evaluated when builds, configs, or features change. Do not rely solely on a scanner finding no call site to conclude exploitability is impossible.

The diagram below illustrates how a library vulnerability can connect an external entry point to sensitive assets:

```mermaid
flowchart LR
    X[Attacker-controlled request] --> E[Public API endpoint]
    E --> P[Request parser]
    P --> L[Vulnerable library]
    L --> R[Application process]
    R --> S[Runtime secrets / sensitive data]
    style L stroke-width:3px
```

When a component processes attacker-controlled data and the process runs with high privileges, priority typically rises. If the component exists only in a build tool, the attack path may start from a source repository or pipeline rather than a runtime endpoint. Identify the true entry path and target asset.

## 6. Prioritizing vulnerability remediation

Do not sort remediation queues solely by CVSS score or alert count. Combine severity, exploitation evidence, exposure, code-path reachability, process privilege, asset sensitivity, and service criticality.

| Factor | Assessment question | Priority impact |
|---|---|---|
| Exploit status | Is there evidence of active exploitation or public exploit code? | Increases priority when credible exploitation exists |
| External exposure | Can the component be triggered from the Internet or partners? | Increases priority for public entry points |
| Reachability | Can inputs reach the vulnerable function? | Increases priority when execution paths are clear |
| Privilege | Does the process have high privileges or secret access? | Increases potential impact |
| Asset criticality | Is the component in payment, identity, or sensitive data systems? | Increases priority for critical assets |
| Blast radius | How many systems could one compromised instance impact? | Increases priority when impact spreads broadly |
| Mitigation | Is there a tested control blocking the exploit path? | May temporarily lower risk with strong evidence |
| Fix availability | Is an official patch, upgrade, or mitigation guidance available? | Shapes remediation timeline and approach |

Operational priority tiers like critical, high, medium, and low can be used, provided criteria and internal SLAs are defined for each tier. If a vulnerability shows signs of active exploitation and affects a public service, immediately evaluate isolation or exposure reduction while preparing a patch.

Document prioritization rationale so implementers and risk acceptors understand the decision. If downgrading priority because a component is unreachable, retain evidence of the checked artifact, configuration, and code paths, along with re-review triggers.

## 7. Remediation and mitigation

Select actions based on vendor support and operational impact:

- **Upgrade or patch:** move to a fixed version per advisory; confirm target versions and related dependencies.
- **Remove:** strip unneeded components to shrink the attack surface and maintenance overhead.
- **Replace:** swap to a maintained component with equivalent functionality when no patch is available.
- **Reconfigure:** disable vulnerable features, remove admin endpoints from public zones, or apply recommended secure settings.
- **Isolate:** restrict network, process privileges, filesystem, syscalls, or secret access to reduce impact.
- **Virtual patching:** apply WAFs, rules, or other protective layers to block well-understood exploit patterns while awaiting a patch.
- **Retire:** decommission unsupported services or devices when risk cannot be controlled at an acceptable level.

Temporary measures require an owner, scope, testing evidence, expiration date, and replacement plan. WAFs or blocking rules do not fix the flaw inside the component and may not cover every exploit path.

When upgrading, test API compatibility, config changes, data migrations, licenses, transitive dependencies, and performance impact. Build a new artifact from controlled sources, rescan the SBOM, run appropriate tests, and deploy with a rollback plan. Do not manually patch installed packages directly on production if doing so breaks artifact reproducibility.

## 8. Preventing vulnerable components from entering builds

Controls belong throughout the entire development and distribution lifecycle:

### Selecting sources and dependencies

- Use approved registries and repositories; restrict arbitrary package sources.
- Verify package names, publishers, history, and authenticity before adding new dependencies.
- Use lockfiles and appropriate version pinning rules; update in a controlled manner rather than letting dependencies drift unreviewed.
- Review transitive dependencies and remove unneeded packages.
- Track project maintenance status, release policies, and security advisories.

### Protecting pipelines and artifacts

- Separate permissions among code authors, approvers, build systems, and releasers.
- Restrict build runner privileges; prevent untrusted jobs from accessing signing keys or production secrets.
- Generate SBOMs bound to artifacts and store digests, build sources, commits, dependency locks, and check results.
- Verify artifact signatures and provenance before pushing to registries or deploying.
- Use admission or policy rules to block artifacts with vulnerabilities exceeding defined thresholds.
- Scan base images and OS packages, not only application dependencies.

### Maintaining after deployment

Monitor new advisories and match them against SBOMs of running releases. When a component is updated, replaced, or hits end-of-life, update the inventory and reassess attack paths. Check older running images, standby copies, and offline devices that may reconnect later.

## 9. Example: file-processing library in a public API

A service accepts customer attachments and uses a third-party library to extract archives. A scanner flags that the library version has a vulnerability in handling archive path names. Knowing only the CVE and version is insufficient to determine impact; inspect the actual flow.

**Data flow:** users upload files to the API, files are stored temporarily, a worker reads the archive with the affected library, and extracted files are written to a processing directory. If the library allows relative paths to escape the target directory, data can overwrite files outside permitted boundaries.

**Assessment:** a public endpoint accepts user-controlled data; the worker calls the extraction function; the process has write access to a shared directory. Exploitation conditions likely exist if archive paths are unvalidated and the library is unpatched. Impact depends on the worker's filesystem permissions and downstream services reading those files.

**Remediation:** upgrade to the fixed version, verify the advisory and lockfile, build a new image, rescan the SBOM, and test archives with anomalous path names in a safe environment. Additionally, extract into an isolated directory with least privilege, canonicalize paths after resolution, and confirm the final path remains inside the target directory. Cap entry size, entry count, and compression ratio to reduce resource exhaustion risk.

```text
for each archive_entry in archive:
    candidate = resolve(extraction_root, archive_entry.name)

    if not path_is_within(candidate, extraction_root):
        reject_entry()
        continue

    if entry_size(candidate) > MAX_ENTRY_SIZE:
        reject_entry()
        continue

    extract_to_restricted_directory(archive_entry, candidate)
```

The pseudocode above only illustrates path checking and size limits. A real implementation must handle symlinks, race conditions, OS-specific filenames, nested archives, and total extracted size. Input validation supplements protection, but upgrading the component must still be completed.

## 10. Post-remediation verification and exception management

A remediation ticket should link the CVE or advisory, component ID, affected version, artifact, service, owner, attack path, priority, mitigation, and deadline. After fixing, verify:

1. The new artifact actually contains the patched version or no longer includes the affected component.
2. Old images and instances are replaced, stopped, or isolated; no stray running copies remain.
3. Post-build scanners/SBOMs reflect the new state without the alert, or clearly explain if a scanner fails to detect an OS backport.
4. Regression tests confirm legitimate functionality still works.
5. Security tests confirm the exploit path is eliminated or blocked by controls with evidence.
6. Inventories, owners, exceptions, and review schedules are updated.

If patching is not immediately possible, create a time-bound exception. Exceptions must state the component and version, environment, asset, rationale, residual risk, compensating controls, approver, expiration date, and revocation triggers. Re-evaluate when new exploits appear, exposure changes, privileges change, or patches become available. Expired exceptions must be resolved or re-approved through process.

## 11. Testing and monitoring component management

Test the component management process using scenarios:

1. Add a direct and a transitive dependency with known advisories; confirm tools detect exact versions and artifacts.
2. Introduce a package from an unapproved registry in a test; confirm package source policies block or require review.
3. Build an image containing outdated OS packages; confirm image scanners and release policies detect it.
4. Modify a dependency lockfile without updating the SBOM; confirm the pipeline flags inconsistent artifact metadata.
5. Deploy a patch to a subset of instances; confirm the inventory distinguishes updated instances from older running ones.
6. Create a time-bound exception; confirm alerts fire before expiration and require re-review upon new exploitation evidence.
7. Retire or replace an unsupported package; confirm no builds or runtime environments still depend on the old package.

Track metrics such as percentage of artifacts with SBOMs, percentage of components with owners, vulnerability counts by priority and age, mean time to remediate, overdue exceptions, older images still running, and policy-blocked build rates. Tie metrics to artifact and environment scopes so aggregate reporting does not obscure critical services.

## 12. Vulnerable component management checklist

- [ ] Inventories and SBOMs are bound to specific artifacts or releases.
- [ ] Direct, transitive, runtime, build-time, image, and firmware dependencies are included.
- [ ] Components have identifiers, versions, sources, deployment locations, and owners.
- [ ] Advisories are matched using ecosystem rules, versioning semantics, and backports.
- [ ] Presence, reachability, exposure, exploit preconditions, privilege, and impact are evaluated.
- [ ] Prioritization uses exploitation evidence and asset context rather than a single score.
- [ ] Processes exist to patch, upgrade, remove, replace, isolate, or retire components.
- [ ] Pipelines enforce registry controls, lockfiles, build permissions, SBOMs, provenance, and artifact signatures.
- [ ] Running images and instances are reconciled against fixed releases.
- [ ] Exceptions have owners, compensating controls, expirations, and review conditions.
- [ ] Post-remediation includes full verification, inventory updates, and regression testing.
- [ ] Monitoring tracks new advisories, end-of-support components, and actively exploited vulnerabilities.

## Conclusion

Managing vulnerable components starts with knowing exactly what software is built and deployed. Next, correlate advisories with versions, trace code paths and exposure, evaluate affected privileges and assets, and prioritize fixes based on real risk. SBOMs, pipeline controls, reproducible patches, and post-deployment verification reduce the likelihood that a flawed dependency becomes an attack path into the system.
