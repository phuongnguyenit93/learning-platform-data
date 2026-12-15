# Vulnerable component

## Learning objectives

After this lesson, you will be able to:

- Explain vulnerable software components and distinguish vulnerabilities in dependencies from malicious or counterfeited components.
- Inventory direct dependencies, indirect dependencies, OS packages, runtimes, plugins, native libraries, base images, and vendored components.
- Track versions, origins, owners, deployment locations, and consumers of each component.
- Read and interpret CVEs, CVSS, EPSS, KEV, and vendor advisories without relying solely on a single score.
- Evaluate exploitability based on exposure, reachability, configuration, process privileges, and real attack paths.
- Use SCA, SBOMs, and VEX to detect, analyze, and communicate vulnerability status.
- Prioritize upgrades, patches, backports, removals, or mitigations based on risk and compatibility.
- Control dependency versions, lockfiles, package sources, and update workflows.
- Manage time-bound exceptions, evidence, and mitigating controls.
- Monitor, test, and respond when a component in a product is confirmed exploitable.

## 1. What is a vulnerable component?

A **vulnerable component** is a software component with an identified security flaw or credible evidence of exploitability. Components can include libraries, packages, frameworks, runtimes, plugins, native modules, operating systems, base images, agents, firmware, or third-party products integrated into the system.

Modern applications are typically assembled from multiple component layers. Source code written by the development team is only a small fraction; the remainder comes from package managers, frameworks, compilers, runtimes, container base images, plugins, and vendor services. A vulnerability in an indirect dependency can still impact the application even if the development team never directly invokes that dependency's API.

Vulnerable components belong to the **supply chain attack surface** because they can create exploitation paths into applications, build pipelines, or runtimes. Risk management requires knowing which components exist, where they reside, how they are used, which versions are active, and what upgrade or mitigation paths exist.

### 1.1. Vulnerable vs. malicious

- **Vulnerable component:** a component containing a security flaw, potentially caused by a coding bug, weak default config, or insecure design.
- **Malicious component:** a component created or altered with harmful intent, such as stealing data or installing backdoors.
- **Compromised component:** a component or distribution source that was hijacked and may publish untrustworthy artifacts.
- **Unsupported component:** a component past its support lifecycle that no longer receives reliable security patches.

A single component can belong to multiple categories simultaneously. For example, a legitimate package with a CVE may have its release rights hijacked to publish a new version containing malware. Vulnerability management and compromise detection workflows must connect, yet remain distinct.

### 1.2. Why do indirect dependencies matter?

An application may declare one direct package, yet that package pulls in dozens of other dependencies. A vulnerability in a deep dependency can still be triggered through a parent package's API or another code path. Reviewing only the list of dependencies developers recall adding is insufficient.

### 1.3. Vulnerability does not equal exploitability

An advisory may apply to the version in use, yet exploitation conditions may be absent in a specific deployment. Conversely, a medium-severity flaw can carry high impact if the component is public-facing, runs with elevated privileges, or processes sensitive data. Evaluate both flaw severity and usage context.

## 2. Component lifecycles and trust boundaries

A component passes through several stages before appearing in production:

~~~text
Developer / Architect
        |
        v
Dependency selection
        |
        v
Package registry / Vendor
        |
        v
Lockfile + Build pipeline
        |
        v
Build artifact / Container image
        |
        v
Deploy / Runtime
        |
        v
Monitoring + Vulnerability response
        |
        v
Upgrade / Replace / Remove
~~~

### 2.1. Trust boundaries to identify

- Developers and source repositories.
- Package managers, lockfiles, and dependency resolvers.
- Public/private package registries and upstream mirrors.
- Vendor advisories, release artifacts, and signing keys.
- Build runners, caches, and artifact registries.
- Container images, OS packages, and runtimes.
- Deployment pipelines and production environments.
- Runtime processes, plugin loaders, and dynamic modules.
- Scanners, SBOM repositories, and vulnerability databases.
- Security teams, service owners, and exception approvers.

### 2.2. Threat modeling questions

- From which source does the component originate and who controls that source?
- Which version is actually resolved during builds?
- In which artifacts or images is the component packaged?
- Is the component loaded or called in production?
- Can untrusted inputs reach the vulnerable code?
- What privileges does the process running the component hold?
- Does the service have public exposure or connections to critical data?
- Is there a vendor-verified patch, replacement version, or mitigation?
- If unable to patch immediately, at which layer can the exploit path be restricted?
- Who owns the decision and remediation timeline?

### 2.3. Assets to protect

- Source code and dependency graphs.
- Build/release artifacts and container images.
- Runtime processes, hosts, and workload identities.
- Connected data, credentials, and services.
- Package registries, mirrors, and signing infrastructure.
- SBOMs, scan findings, VEX, and exception records.
- Availability and integrity of production services.

## 3. Component inventory across the entire product

Vulnerability management is effective only when the inventory reflects the components actually built and deployed.

### 3.1. Component groups

| Group | Examples | Where commonly found |
|---|---|---|
| Application library | HTTP clients, parsers, crypto libraries | Dependency manifests, package trees |
| Framework | Web frameworks, ORMs, UI frameworks | Application packages |
| Runtime | JVM, Node.js, Python, .NET runtime | Hosts, containers, or platforms |
| OS package | OpenSSL, libc, curl, system packages | Base images, VMs, nodes |
| Native library | C/C++ libraries, codecs, image parsers | Binaries or shared libraries |
| Plugin/extension | IDE, CMS, database, browser plugins | Plugin directories or services |
| Build tool | Compilers, bundlers, test runners | CI runners and build images |
| Agent | Monitoring, endpoint, backup agents | Hosts and containers |
| Firmware | Device firmware, appliance components | Devices and embedded platforms |
| Vendor software | Databases, gateways, appliances | Managed services or self-hosted |

### 3.2. Direct and indirect dependencies

Direct dependencies are declared by the project. Indirect dependencies are pulled in by other dependencies. A dependency may be used at build time, test time, or runtime; this classification affects prioritization without automatically making any group safe.

Record dependency paths to identify which package brings a component into the graph. If multiple versions of the same package coexist, determine which version is resolved and loaded.

### 3.3. Components absent from manifests

Several components do not appear in application lockfiles:

- OS packages in base images.
- Native libraries statically linked into binaries.
- Vendored dependencies or code copied directly into repositories.
- Manually installed plugins.
- Platform-supplied runtimes or agents.
- Components in sidecars, init containers, or build tool images.
- Vendor-managed firmware and appliance software.

Inventories must combine manifests, image scans, binary analysis, host inventories, and vendor data.

### 3.4. Component owners and consumers

Every critical component needs an owner accountable for tracking advisories, upgrades, and exceptions. Record services, images, environments, and consumers using the component. A popular package can appear across numerous products; remediation requires knowing every affected location.

## 4. Dependency graphs and impact paths

A dependency graph shows relationships between applications and components. It helps pinpoint where a finding sits in the dependency chain.

### 4.1. Example dependency graph

~~~text
Web application
    |
    +--> Framework A
    |       |
    |       +--> HTTP library
    |       +--> JSON parser
    |
    +--> Reporting module
    |       |
    |       +--> Archive library
    |       +--> XML parser
    |
    +--> Native image module
            |
            +--> Image codec
~~~

If the XML parser has a vulnerability, services using Framework A or the Reporting module may be affected even without declaring the XML parser directly.

### 4.2. Dependency paths

For each finding, record:

- Affected component and version.
- Direct dependency pulling the component in.
- Service/repository and artifact containing the component.
- Runtime or build stage utilizing the component.
- Affected consumers and data flows.
- Patched version or alternative solution.

### 4.3. Multiple versions

A graph may contain multiple versions of the same package. Never conclude remediation is complete merely because one dependency manifest was upgraded. Inspect lockfiles, resolved trees, bundles, images, and runtime artifacts.

### 4.4. Reachability vs. presence

SBOMs or scanners detect that a component is present in an artifact. Reachability analysis evaluates whether vulnerable code can be invoked along an execution path. Presence proves a component exists; reachability provides supplemental evidence about reaching the code path. Lacking a reachability result does not prove a component is safe, as analysis may miss call paths, reflection, dynamic loading, or runtime behavior.

## 5. Vulnerability identifiers and advisories

Vulnerability data typically originates from multiple sources and evolves as new research emerges.

### 5.1. CVE

A CVE is an identifier referencing a disclosed vulnerability. CVEs help link advisories, scanners, and reports, yet a CVE ID alone does not describe exact impact within a specific system.

### 5.2. CVSS

CVSS provides a method to score severity based on vulnerability characteristics. Inspect the vector and CVSS version, not solely the numeric score. CVSS does not directly measure full exposure, business impact, or exploitability within the organization's deployment.

### 5.3. EPSS

EPSS estimates the probability that a CVE will be exploited in the wild within the model's forecast window. It is a probabilistic signal, not a conclusion that the organization's system has been or will certainly be exploited.

### 5.4. KEV

CISA's Known Exploited Vulnerabilities catalog lists flaws with evidence of real-world exploitation. Findings present in KEV generally require urgent prioritization, especially when the component sits on an exploitable access path.

### 5.5. Vendor advisories

Vendor advisories can clarify affected versions, patched versions, workarounds, configuration conditions, and support boundaries. For commercial products or distributions with backports, reconcile vendor advisories rather than comparing solely against upstream version numbers.

### 5.6. Source verification

Use multiple authoritative sources: vendor advisories, CVE records, package maintainers, distribution security trackers, and trusted threat intelligence. Record the check timestamp because severity, affected versions, and exploit statuses can update.

## 6. Evaluating real-world risk

Do not process findings strictly in descending CVSS order. Prioritization must combine severity, exploitability, exposure, and impact.

### 6.1. Evaluation factors

- **Severity:** technical severity and exploitation prerequisites.
- **Exploit evidence:** whether public exploits, active exploitation, or KEV entries exist.
- **Exposure:** whether the component sits on public endpoints, network paths, or sensitive boundaries.
- **Reachability:** whether untrusted input can reach the flawed code path.
- **Privilege:** whether the process runs with low privileges or admin rights.
- **Data sensitivity:** whether the component handles PII, credentials, payment, or critical data.
- **Business criticality:** whether the service plays a vital role or demands high availability.
- **Mitigation:** whether verified configurations or controls reduce exploitability.
- **Fix availability:** whether a compatible, supported patch exists.
- **Deployment footprint:** across how many services, images, and environments the component appears.

### 6.2. Example priority comparisons

| Finding | Context | Prioritization approach |
|---|---|---|
| High-severity CVE in public-facing parser | Internet input reaches parser, known exploit | Urgent remediation, restrict exposure, and patch |
| High-severity CVE in test-only tool | Absent from production artifacts | Handle per build/CI risk and verify scope |
| Medium-severity CVE in auth gateway | Reachable component, high privilege, handles tokens | May prioritize highly based on impact |
| CVE without exploit evidence in unreachable package | Low exposure with mitigations | Schedule per policy, continue monitoring |

These are directional examples. Final decisions must follow organizational risk appetite, SLAs, and regulatory requirements.

### 6.3. Do not use reachability as an excuse to dismiss

Static analysis can miss dynamic dispatch, reflection, plugin loading, native calls, or rare execution paths. If a finding is severe and reachability evidence is incomplete, keep the risk open and perform further verification instead of auto-closing.

## 7. Software Composition Analysis (SCA)

SCA comprises techniques and tools that analyze software components, dependencies, and known vulnerabilities.

### 7.1. Common capabilities

- Reading manifests and lockfiles.
- Building dependency graphs.
- Identifying packages and versions.
- Matching against advisory/CVE databases.
- Detecting license and component policy issues.
- Generating or consuming SBOMs.
- Tracking components across repositories/images.
- Evaluating dependency paths and sometimes reachability.

### 7.2. Strengths

SCA scales across large codebases, detects indirect dependencies, and supports continuous monitoring. It builds repeatable inventories instead of manual audits.

### 7.3. Limitations

- Not every package is accurately identified.
- Versions may carry vendor backports unknown to the scanner.
- Binaries or vendored components may lack metadata.
- Findings may include false positives or inaccurate affected ranges.
- Reachability may be unsupported or incomplete.
- Scanners do not prove a system was exploited.
- Results depend on database freshness and scan timing.

### 7.4. Pipeline integration

Run SCA on pull requests, default branches, release artifacts, and container images. For production, continuous monitoring is essential because new CVEs can be disclosed after an image has already shipped.

## 8. SBOMs and component visibility

An SBOM is a structured inventory of components inside software or an artifact.

### 8.1. Required information

- Component name and version.
- Supplier/publisher.
- Package URL or equivalent identifier.
- Dependency relationships.
- Licenses where applicable.
- Hashes/checksums or artifact references.
- SBOM format and version.
- Creator, timestamp, and artifact scope metadata.

### 8.2. CycloneDX and SPDX

CycloneDX and SPDX are common SBOM formats. Choose the format matching your toolchain and consumers. Crucially, SBOMs must bind to exact artifacts and update whenever artifacts change.

### 8.3. An SBOM is not a safety certificate

An SBOM shows components detected within scan scope. It does not prove components lack flaws, are untampered, or are absent from dynamic runtime loading. Combine advisory matching, provenance, signatures, runtime inventories, and policies.

### 8.4. SBOM lifecycle

- Generate SBOMs during build/release.
- Bind to image digests or artifact hashes.
- Store in versioned, access-controlled locations.
- Update upon rebuilds or dependency changes.
- Query across all consumers when new advisories emerge.
- Protect SBOMs from modification and preserve origin.

## 9. VEX and impact status

Vulnerability Exploitability eXchange (VEX) communicates the status of a vulnerability for a specific product, such as affected, not affected, or under investigation per supported formats/ecosystems.

### 9.1. Why is VEX needed?

A scanner may report a CVE in the dependency tree, yet the component is absent from the final artifact or the relevant code path is unused. VEX lets vendors or product teams document evidence-backed conclusions rather than repeatedly triaging the same finding.

### 9.2. Statuses to distinguish

Depending on standards and tools, statuses can express:

- Affected: the product is impacted.
- Not affected: evidence shows the product is unaffected under defined conditions.
- Fixed: a patched version or artifact is available.
- Under investigation: insufficient information to conclude.

### 9.3. Evidence for "not affected" conclusions

Evidence can include the component missing from the artifact, the code path unreachable under verified architecture, the vulnerable config disabled, or the vendor confirming a narrower affected range. Document scope, versions, conditions, and timestamps. Never use VEX to conceal findings or replace remediation when evidence is weak.

### 9.4. Revalidation

When component versions, build options, feature flags, or deployments change, VEX conclusions may become stale. Re-evaluate statuses when artifacts or exploitation conditions change.

## 10. Identifying vulnerable components in artifacts

Manifests do not always reflect the final deployed contents.

### 10.1. Multi-layer scanning

- Source dependency manifests and lockfiles.
- Build dependencies and plugins.
- Final binaries and bundled assets.
- Container images and relevant layers.
- OS packages inside images/hosts.
- Runtimes and application servers.
- Sidecars, init containers, and agents.
- Firmware/appliance inventories where supported.

### 10.2. Artifact identity

Bind findings to artifact digests or hashes. If one tag was used for multiple digests, never collapse results into a single status. Record build ID, commit, registry, and deployment consumers.

### 10.3. Runtime inventory

Reconcile scanned artifacts against actually running images or packages. A new image may be built while workloads still run stale digests. Conversely, nodes or vendor platforms may update outside the application's release pipeline.

### 10.4. Dynamic loading

Plugins, modules, scripts, and packages loaded at runtime may not appear in initial build SBOMs. Inventory dynamic loading sources, plugin install rights, and runtime package paths.

## 11. Vulnerabilities in containers and OS packages

Container images typically hold more packages than application dependencies.

### 11.1. Base images

A base image can contain shells, libc, TLS libraries, package managers, CA stores, and system utilities. Flaws in these components still affect the final image even if not declared by the application.

### 11.2. Layers and removed packages

Packages installed in an earlier layer and deleted in a later layer may persist in image history/layers. Scanners may detect components no longer in the final filesystem depending on analysis methods. Distinguish components present in the final filesystem from residual layer artifacts and caches.

### 11.3. Distribution backports

Some Linux distributions backport fixes into packages carrying lower upstream version numbers. Simple version comparisons can yield false positives. Check distribution package releases, vendor advisories, and changelogs.

### 11.4. Rebuilding and redeploying

Once a base image is patched, rebuild application images, rescan, sign new artifacts, and redeploy. Patching the host node does not automatically patch packages inside container images.

## 12. Evaluating exploitability and attack paths

A vulnerable component becomes real risk when an attacker has a path to feed input to vulnerable code and achieve meaningful impact.

### 12.1. Analysis steps

1. Confirm component and affected version.
2. Identify vulnerability class and exploitation prerequisites.
3. Identify input sources: HTTP, file uploads, messages, RPC, local users, or network.
4. Trace code paths utilizing the component.
5. Verify whether the component is loaded in the target environment.
6. Determine privileges and resources accessible to the process.
7. Check network exposure and segmentation.
8. Identify existing mitigations.
9. Assess confidentiality, integrity, and availability impact.

### 12.2. Example attack path

~~~text
Untrusted file upload
        |
        v
Public API endpoint
        |
        v
Application parser wrapper
        |
        v
Vulnerable archive/image library
        |
        v
File write / process crash / code execution
        |
        v
Application identity and accessible data
~~~

This is an analytical model, not an exploitation guide. It pinpoints where to inspect input validation, sandboxing, privileges, and patches.

### 12.3. Reachability evidence

Evidence can include call graphs, static analysis, dynamic traces, test coverage, configurations, feature usage, and data flow architecture. Do not treat a single test run failing to reach a component as absolute proof production cannot invoke it.

### 12.4. Blast radius

Evaluate which process runs the component, what file/network/secret permissions it holds, whether hosts or identities are shared, and how many tenants could be impacted. Remote code execution in an isolated worker has a different blast radius from a similar flaw in a control plane.

## 13. Prioritizing remediation

Organizations need consistent prioritization rules so critical findings are not buried under high alert volumes.

### 13.1. Priority tiers

| Priority | Typical signals | Action |
|---|---|---|
| Emergency | KEV/active exploitation, public-facing component, or high privilege | Restrict exposure, patch, or replace immediately per incident/change process |
| High | High severity, reachable, processes untrusted input or sensitive data | Plan short-term remediation with clear owner and deadline |
| Medium | Vulnerable yet limited reachability/exposure, mitigations present | Schedule update and verify mitigations |
| Monitor | Affected conditions unclear or component absent from artifact | Gather evidence, update inventory, and recheck |

These tiers are a reference framework, not fixed SLAs. Map them to organizational risk appetite and regulatory requirements.

### 13.2. Beyond CVSS alone

Combine CVSS with KEV, EPSS, exploit availability, exposure, reachability, privileges, data sensitivity, and business criticality. Scores facilitate comparison but do not replace attack path analysis.

### 13.3. Risk owners

Every finding needs an owner empowered to coordinate the service or dependency. Security teams advise and track, yet cannot upgrade every application in place of service owners.

### 13.4. Remediation deadlines

Set deadlines by risk and exploitability. If deadlines cannot be met, require an exception prior to expiration with mitigating controls and next review date.

## 14. Patch, upgrade, backport, or remove

Remediation methods depend on the component, ecosystem, and compatibility constraints.

### 14.1. Upgrade to a patched version

Prefer versions confirmed fixed by the vendor/maintainer. Review release notes, breaking changes, minimum runtime requirements, and dependency compatibility. Do not merely bump a direct package while ignoring parent dependency constraints.

### 14.2. Backported patches

If major upgrades are blocked, vendors may backport security fixes into supported branches. Verify exact advisories and package releases. Never assume an older version is safe merely from vague vendor statements about backporting.

### 14.3. Replace or remove

If a component is unmaintained, lacks patches, or is unnecessary, replace or remove it. Verify consumers and dependent features before deleting to avoid breaking runtime.

### 14.4. Temporary mitigations

When immediate patching is impossible, reduce exposure by disabling features, restricting endpoints, disabling parsers/plugins, filtering inputs, isolating processes, or blocking network paths. Mitigations must be tested and owned; never treat WAFs or input filters as complete substitutes for patching deep parser/runtime flaws.

### 14.5. Rebuild and redeploy

Editing a manifest does not mean production is patched. Build new artifacts, rescan, attach SBOM/provenance, sign, and deploy the new digest. Verify old workloads are replaced and no affected instances remain.

## 15. Version management, lockfiles, and dependency updates

Dependency management must balance reproducibility, security updates, and compatibility.

### 15.1. Lockfiles

Lockfiles record resolved versions and usually dependency graphs. Commit lockfiles when required by the ecosystem for consistent builds. After upgrading, review diffs to spot changed indirect dependencies.

### 15.2. Version ranges

Broad version ranges can automatically resolve new versions with altered behavior. Exact pinning helps reproducibility yet retains flaws longer without update workflows. Combine automated updates with periodic reviews.

### 15.3. Automated dependency updates

Update bots can open pull requests when new releases or advisories arrive. Verify sources, changelogs, lockfile diffs, tests, and policies; do not auto-merge all updates solely on latest version numbers.

### 15.4. Dependency overrides/resolutions

Overrides or forced resolutions can remediate indirect dependencies yet risk breaking compatibility. Document reasons, package scopes, compatibility tests, and removal dates once parent dependencies update.

### 15.5. Never falsify versions to silence scanners

Never alter metadata or package versions merely to stop scanners from reporting findings. Use vendor advisories, VEX, or proper backport evidence; preserve accurate provenance for investigations.

## 16. Vulnerability management in CI/CD

Findings must be caught early and monitored continuously post-release.

### 16.1. Checkpoints

- Pull requests: dependency diffs and SCA.
- Main branch: dependency graphs and policies.
- Build: SBOMs, image scans, and provenance.
- Registry: rescanning stored artifacts.
- Deployment: verifying digests and policies.
- Runtime: monitoring running components and new advisories.
- Scheduled reviews: finding new flaws in older artifacts.

### 16.2. Policy gates

Builds/releases can be blocked when:

- Components have KEV entries or active exploits per policy.
- Vulnerabilities exceed thresholds and components are reachable.
- Dependencies lack clear sources or version identities.
- Images lack required SBOMs/provenance.
- Components are EOL without exceptions.
- Findings are overdue for remediation.

Policies should distinguish severity, exposure, artifact type, and environment. Overly broad gates generate false positives and incentivize teams to seek workarounds.

### 16.3. Exception workflows

Exceptions require:

- Exact finding/CVE and component/version.
- Affected services, artifacts, and environments.
- Reason remediation cannot occur yet.
- Risk owner and approver.
- Reachability/exposure evidence.
- Compensating controls.
- Expiry and review date.
- Remediation plan.
- Triggers to close exceptions early if patches or new exploits emerge.

### 16.4. Prevent permanent exceptions

Automate pre-expiry reminders, escalate overdue items, and close exceptions once artifacts are replaced. An exception for one digest must not automatically apply to every other version or service.

## 17. Monitoring and continuous exposure management

Vulnerability databases evolve post-release. Unchanged components can grow riskier when exploits are published or services become public.

### 17.1. Events to monitor

- New CVEs/advisories affecting inventoried components.
- Changes in CVSS, EPSS, or KEV status.
- Vendor patch releases or EOL announcements.
- New images/digests deployed.
- New components appearing at runtime.
- Approaching or overdue exceptions.
- Changes in service exposure, privileges, or data classification.
- Changes in package registries or dependency sources.

### 17.2. Runtime visibility

Reconcile SBOMs against running image digests, host package inventories, and workload metadata. For managed platforms, clarify which layers are vendor-managed versus customer-updated.

### 17.3. Alert quality

Group findings by component/version/artifact and owner to avoid flooding teams with thousands of duplicate alerts. Yet never aggregate so aggressively that public-facing services or critical tenants are obscured. Alerts must link to remediation tasks and evidence.

### 17.4. Exposure drift

A finding previously ranked low can become high priority if an endpoint becomes public, a feature is enabled, or a process gains privileges. Re-evaluate when exposure, runtime configurations, or data flows change.

## 18. Incident response when a component is exploited

When evidence indicates a component is exploited or actively targeted in the relevant environment, shift from routine patching to policy-driven incident handling.

### 18.1. Scoping

- Component, affected version, and vulnerability.
- Repositories, artifact digests, images, and deployments.
- Services, environments, regions, and tenants.
- Runtime processes, input paths, and exposure.
- Deployment timestamps of the component.
- Logs, alerts, and exploitation indicators.
- Secrets, data stores, and downstream services accessible to the process.

### 18.2. Response steps

1. Verify advisory and impact conditions.
2. Identify artifacts and workloads containing the vulnerable component.
3. Restrict endpoints, features, or network paths if needed.
4. Preserve logs, image digests, SBOMs, provenance, and evidence.
5. Inspect for signs of exploitation, persistence, and data access.
6. Revoke/rotate credentials if processes may have been compromised.
7. Patch, upgrade, backport, or replace the component.
8. Rebuild and sign new artifacts in trusted pipelines.
9. Deploy and verify old instances are eliminated.
10. Re-verify downstream systems, secrets, accounts, and affected data.
11. Update inventories, findings, and exceptions.
12. Review root causes to improve detection and patching workflows.

### 18.3. Do not only patch after exploitation

If compromise evidence exists, upgrading the component does not automatically remove persistence, stolen credentials, or accessed data. Full incident response, clean environment verification, and remediation of aftermath are required.

## 19. Scoped vulnerability management testing

Testing must define repositories, artifacts, environments, components, and authorized permissions. Use fixtures or test images with known vulnerable components; never exploit production or load out-of-scope malicious payloads.

| Category | Cases to verify | Expected outcome |
|---|---|---|
| Inventory | Indirect dependency with advisory | Detected and linked to dependency path |
| Container | OS package with CVE in base image | Image scan detects exact package/version |
| Artifact | Tag points to different digest | Finding binds to exact digest |
| Advisory | Affected range or vendor backports | Reconciled against vendor sources |
| Prioritization | CVE in KEV with public-facing component | Priority elevated per policy |
| Reachability | Component has path taking untrusted input | Evidence recorded, not inferred solely from presence |
| False positive | Component absent from final artifact | Evidence supports closing/adjusting finding |
| SBOM | Image rebuilt with new dependencies | New SBOM binds to exact digest |
| VEX | "Not affected" conclusion | Justification, scope, and review date present |
| Upgrade | Patch version released | Dependency update and tests executed |
| Backport | Vendor package holds security fix | Advisory/package release verified |
| Exception | Finding cannot be fixed immediately | Owner, approval, mitigation, and expiry exist |
| CI gate | Finding violates policy | Build/release blocked or exception approved |
| Runtime | Workload still runs stale digest | Inventory spots un-updated deployment |
| Monitoring | New CVE affects older SBOM | Alert routed to proper owner |
| EOL | Unsupported dependency | Replacement plan or exception exists |
| Incident | Component confirmed exploited | Scope, revocation, patching, and verification complete |

### 19.1. Post-change testing

Re-evaluate when:

- Dependencies are added or removed.
- Package managers, lockfiles, or registries change.
- Base images, runtimes, or OS distributions change.
- Compilers, plugins, or build tools change.
- Artifact digests or deployments change.
- New CVEs/advisories or updated affected ranges appear.
- Components reach EOL.
- Features, endpoint exposures, or runtime privileges change.
- SCA, SBOM, VEX, or policy gates change.
- Exceptions expire or mitigations change.

Every finding must link component, version, CVE/advisory, dependency path, artifact digest, service owner, risk rationale, remediation, and re-verification results.

## 20. Example: vulnerability in a file-processing library

An API allows customers to upload report files. The application uses an archive library to read file contents and extract data. A scanner detects a CVE in the library related to header and data-size handling.

### 20.1. Impact analysis

- Identify package and version in the lockfile.
- Check whether the package is pulled directly or indirectly.
- Verify whether that version falls in the vendor's affected range.
- Locate deployed image digests and services.
- Confirm the upload endpoint has public exposure.
- Verify whether uploaded files reach the library's code path.
- Determine file/network permissions of the running process.
- Check whether size limits, timeouts, and sandboxing exist.
- Locate supported patches or replacement versions.

### 20.2. Remediation plan

- Restrict or temporarily disable upload paths if exploits are active and immediate patching is impossible.
- Upgrade the library to the patched version, or apply a verified vendor backport.
- Update lockfiles and inspect the dependency graph.
- Run tests for valid files, large files, and edge cases in controlled environments.
- Rebuild the image and generate a new SBOM.
- Rescan, sign the digest, and deploy.
- Verify stale workloads are no longer running.
- Monitor file-processing errors, anomalous requests, and exploitation signals.

### 20.3. Decision flow

~~~text
Finding from SCA / Advisory
          |
          v
Confirm component + affected version
          |
          v
Locate artifact + deployed service
          |
          v
Assess exposure + reachability + impact
          |
          +---- Exploitable/high risk ----> Mitigate now
          |                                  |
          |                                  v
          |                             Patch/replace
          |
          +---- Limited/uncertain --------> Gather evidence
                                             |
                                             v
                                       Owner + deadline
                                             |
                                             v
                                       Patch or exception
          |
          v
Rebuild + scan + SBOM + verify digest
          |
          v
Deploy + confirm + monitor
~~~

### 20.4. Layered controls

| Layer | Control |
|---|---|
| Inventory | Dependency graph, versions, and artifact digests |
| Intelligence | Vendor advisories, CVE, CVSS, EPSS, and KEV |
| Exposure | Public endpoints, input paths, and process privileges |
| Remediation | Upgrades, backports, replacements, or mitigations |
| Build | Lockfiles, SCA, SBOMs, and provenance |
| Release | Policy gates, signatures, and digest verification |
| Runtime | Deployment inventory, monitoring, and incident response |

## 21. Common mistakes

- **Checking only direct dependencies:** missing indirect dependencies and base image packages.
- **Scanning only source code:** failing to detect OS packages, native libraries, or artifact components.
- **Treating CVSS as a complete risk score:** ignoring exposure, reachability, and business impact.
- **Treating EPSS as proof an exploit occurred:** it is a probability estimate, not incident evidence.
- **Ignoring KEV:** risking underestimating actively exploited flaws.
- **Assuming SBOM presence equals reachability:** presence and reachability are separate questions.
- **Closing findings simply because scanners fail to reproduce:** may stem from limited coverage or version detection.
- **Comparing distribution packages directly to upstream versions:** missing backports and causing false positives.
- **Updating manifests without rebuilding/redeploying:** production continues running stale artifacts.
- **Upgrading direct packages without inspecting the dependency graph:** another vulnerable version may remain.
- **Using unowned overrides:** concealing incompatibilities and complicating future updates.
- **Disabling scanners due to alert volume:** sacrificing visibility instead of improving triage.
- **Exceptions without expiries:** turning risk acceptance permanent.
- **Patching without investigating compromise:** missing stolen credentials or persistence.
- **Trusting WAFs to replace patches:** perimeter mitigations may not cover every exploit path.
- **Not binding findings to artifact digests:** making it unclear which images are fixed and which remain.

## 22. Vulnerable component review checklist

- [ ] Inventory covers direct, indirect, vendored, native, OS, runtime, plugin, and firmware components.
- [ ] Every component has version, source, owner, consumers, and artifact references.
- [ ] Dependency graphs and resolved versions stored from actual builds.
- [ ] Container images and final artifacts scanned, not solely source manifests.
- [ ] SBOMs generated and bound to artifact digests.
- [ ] Scanners/advisory databases have clear sources and update timestamps.
- [ ] CVEs, CVSS vectors, EPSS, KEV, and vendor advisories reconciled.
- [ ] Affected ranges and backports verified against vendors/distributions.
- [ ] Findings assessed by exposure, reachability, privileges, and data sensitivity.
- [ ] Service owners and risk owners identified.
- [ ] Remediation enforces deadlines per policy and exploit evidence.
- [ ] Upgrades/patches/backports/replacements/removals tested for compatibility.
- [ ] Lockfiles and dependency overrides reviewed.
- [ ] Temporary mitigations have owners, tests, and expiries.
- [ ] CI/CD enforces SCA and appropriate policy gates.
- [ ] Builds/releases generate updated SBOMs, provenance, and artifact identities post-remediation.
- [ ] Deployments verify patched digests and remove stale instances.
- [ ] VEX or not-affected rationales have evidence, scope, and revalidation.
- [ ] Exceptions have approvers, compensating controls, expiries, and remediation plans.
- [ ] Runtime inventory tracks active running components.
- [ ] Alerts fire when new advisories impact deployed artifacts.
- [ ] Incident response covers scope, evidence, credential rotation, and verification.
- [ ] Findings closed with evidence of fixed artifacts/runtime rather than solely merged PRs.
- [ ] Testing conducted within approved scopes and after changes.

## Conclusion

Vulnerable components represent a cross-cutting risk throughout the software supply chain: from source dependencies, build packages, and container libraries to runtimes and vendor platforms. Effective management requires accurate inventories, dependency graphs, SBOMs, advisory intelligence, and evaluation of exposure/reachability in real context. CVSS, EPSS, and KEV are complementary signals for prioritization; no single metric replaces attack path analysis. Remediation must produce new artifacts, verify digests, redeploy, and confirm old instances are replaced. For findings that cannot be fixed immediately, exceptions require owners, mitigations, and expiries. When inventory, patching, monitoring, and incident response connect into a continuous lifecycle, organizations reduce exposure windows and limit the impact of vulnerable components.
