# Managing End-of-Life or Suspected Compromised Components

CI/CD pipelines depend on many components outside the repository: direct and indirect libraries, actions/plugins, base images, build tools, package managers, runner images, IaC modules, downloaded scripts, and integrated services. These components can become weak links when vendors discontinue maintenance, releases stop receiving patches, publishing accounts are hijacked, or packages are replaced with malicious content.

Within **DEVSECOPS_PIPELINE_SECURITY**, dedicated processes are needed for two related yet distinct situations: **end-of-life (EOL) components** and **suspected compromised components**. EOL creates accumulating risk as patches and support cease; suspected compromise demands incident response because code, packages, or release workflows may have fallen under unauthorized control. Both cases require knowing where components reside, in which context they run, what permissions they hold, and which artifacts were affected.

## 1. Recognizing the Two Risk States

### End-of-Life Components

A component is considered EOL or unsupported when the vendor/project owner announces end of support, stops issuing patches, archives the repository, or loses accountable maintainers. A project still receiving occasional commits is not necessarily securely maintained; verify who is responsible for handling vulnerabilities and issuing patches.

Common risks:

- Newly disclosed vulnerabilities lack official patches.
- Runtime, compiler, or package versions lose compatibility with supported platforms.
- Vendor certificates, signing keys, endpoints, or registries expire or shut down.
- Nobody handles security reports, issues, or supply chain incidents.
- Internal teams are forced to maintain forks without the capacity, review rigor, or secure release pipelines to do so safely.

### Suspected Compromised Components

Suspected compromise arises when signs indicate unauthorized access to a vendor's maintainer accounts, code repositories, release pipelines, registries, signing keys, or build infrastructure. Indicators include anomalous releases, unexplained code changes, invalid signatures or provenance, packages exhibiting new out-of-scope behavior, vendor incident notices, or CERT/incident response alerts.

Common risks:

- Package/action/image versions replaced with malicious payloads or published from hijacked accounts.
- Dependencies injected with executable code inside lifecycle hooks, plugins, init scripts, or build steps.
- Signing keys, publish tokens, or registry credentials stolen.
- Builds not produced from announced revisions and workflows.
- Compromised components reading secrets, altering artifacts, modifying workflows, or accessing deployment systems.

Do not equate a CVE advisory with proof of compromise. Known vulnerabilities usually require exploitability assessment and patching; signs of unauthorized publishing must be handled as a supply chain incident even if no CVE exists.

## 2. Maintaining a Component Inventory and Dependency Relationships

EOL or compromised components cannot be handled if you do not know where they are used. Maintain a component inventory covering both application code and CI/CD infrastructure.

The inventory should cover:

- Direct and indirect packages, resolved versions, lockfiles, package managers, and registry sources.
- Actions, plugins, reusable workflows, extensions, and externally downloaded scripts.
- Container images, runner images, base images, and digests used in build/test/deploy.
- Compilers, SDKs, runtimes, build tools, scanners, IaC providers, and signing tools.
- IaC modules, charts, manifests, templates, and binaries fetched before deployment.
- External SaaS/integrations, app accounts, permissions, webhooks, and accountable vendors.
- SBOMs, provenance, signatures, scan results, owners, and consuming environments.

For each component, record at least identifier name, version/digest, origin, internal owner, upstream maintainers, release date, support status, criticality, consuming repositories/workflows, and update method. Record indirect dependencies too, since a top-level package can pull in an EOL or compromised component not directly declared by the application team.

SBOMs help enumerate components inside artifacts but do not prove components are safe or artifacts are untampered. Combine SBOMs with lockfiles, digests, provenance, origin metadata, and build histories for traceability.

## 3. Determining Blast Radius

When a problematic component is detected, the first question is where it appears and which assets it can affect. Search by package name, namespace, version, digest, commit, image ID, action reference, and registry origin.

Trace relationships across:

1. **Repositories:** which repositories declare or pull in the component via indirect dependencies?
2. **Workflows/jobs:** which jobs download, install, import, or execute the component? Which triggers can invoke them?
3. **Execution environments:** which runners, containers, build images, caches, or services hosted the component?
4. **Permissions:** which secrets, tokens, source code, registries, signing keys, or cloud credentials could the process read?
5. **Artifacts:** which packages, images, binaries, SBOMs, or provenance were built using that component?
6. **Deployments:** which artifacts were published, promoted, or run in staging/production?
7. **Evidence:** which logs, workflow runs, digests, audit events, and approvals link these steps?

For suspected compromise, determine the potential exposure window. Do not inspect only currently declared versions; check older lockfiles, caches, historical artifacts, runner images, registry tags, and deployed releases. A version removed from a repository may still linger inside images or caches.

## 4. Prioritizing Response

Not every EOL component carries the same risk, and not every vendor warning proves exploitation. Prioritize based on exposure and real-world impact.

| Factor | Assessment Question | Impact on Priority |
|---|---|---|
| Upstream status | Is there an EOL notice, patch freeze, archived repo, or missing maintainers? | EOL without a patch path increases urgency, especially for critical components. |
| Compromise signs | Are there unauthorized releases, invalid signatures, anomalous diffs, or vendor confirmations? | Credible compromise indicators require immediate incident response activation. |
| Executability | Is the component merely stored or executed in build, test, deploy, or runtime? | Executable code components pose more direct impact. |
| Granted privileges | Can it read secrets, write repositories/registries, sign artifacts, or deploy? | Broader permissions increase potential damage scope. |
| Exposure | Is it pulled in all pipelines, from forks, or from public networks? | Broad, automated exposure raises propagation risk. |
| Usage footprint | Does it appear across many repositories, base images, or production services? | Shared components can affect multiple systems. |
| Patch/replacement | Is a verified version or compatible replacement available? | Trusted replacements shorten remediation timelines. |
| Traceability | Are SBOMs, digests, provenance, and logs available to pinpoint affected artifacts? | Missing evidence slows investigation and widens inspection scope. |

Assign high priority when a suspected compromised component can run on privileged runners, access secrets, or affect released artifacts. For EOL, prioritize by exposure, known vulnerabilities, execution privileges, and isolation feasibility; set replacement deadlines based on risk and operational constraints.

## 5. Initial Response to Suspected Compromise

When compromise indicators arise, execute supply chain incident response procedures. Do not wait for conclusive forensic findings before restricting high-risk release paths.

Initial steps:

1. **Log the alert:** save alert source, timestamp, package/version/digest, registry, and initial evidence.
2. **Notify right owners:** engage security incident response, DevSecOps, repository owners, and vendor contacts.
3. **Pause usage:** block downloading or executing the suspected version across relevant pipelines; halt publishing/deploying if artifacts may be affected.
4. **Preserve evidence:** retain CI logs, registry audits, workflow revisions, lockfiles, SBOMs, provenance, signatures, caches, and artifacts needed for investigation.
5. **Contain privilege sources:** evaluate and revoke tokens, credentials, or signing keys the component could have accessed.
6. **Map blast radius:** trace repositories, jobs, runners, artifacts, and environments that used the affected version.
7. **Establish update channel:** monitor official vendor advisories and keep affected teams informed.

Halting pipelines or locking packages must be scoped cleanly to avoid destroying evidence or blocking emergency patches. If operations must continue, use an approved fallback release path with independently verified sources and artifacts.

## 6. Isolating and Blocking the Component from Entering Pipelines

After identifying affected components or versions, apply layered containment:

- Block versions/digests in dependency policies, allowlists, proxies, or internal registries.
- Pause actions/plugins/reusable workflows with suspected origins or revisions.
- Pin remaining references to verified revisions/digests; never rely on moving tags for trust.
- Invalidate caches that may hold affected packages or images; verify cache origins before reuse.
- Halt builds/publishes/deploys on suspected compromised runners or build images; provision clean environments from verified images.
- Narrow or revoke credentials the component could have read, including registry, cloud, deploy, and signing tokens.
- If the vendor issues an official advisory, follow remediation guidance and check the published scope of affected versions/keys.

Do not simply delete the package from the lockfile and keep running jobs on the old runner. If the runner or build environment may have run malicious code, consider rebuilding runners, revoking credentials, wiping related workspaces/caches, and re-verifying artifacts built during the suspected window.

## 7. Preserving and Analyzing Evidence

Investigations must separate confirmed evidence from hypotheses. Record data sources, collection timestamps, collectors, and preservation methods. Never modify original artifacts or logs before capturing controlled copies.

Typical evidence sources to inspect:

- Commits, tags, release metadata, maintainer signatures, and upstream change history.
- Lockfiles, package manager logs, registry metadata, checksums/digests, and download history.
- Action/plugin references, reusable workflow revisions, image digests, and runner images.
- CI run IDs, job logs, environments, network egress logs, and credential audit events.
- SBOMs, provenance, attestations, signatures, and security gate results.
- Published artifacts, deployment manifests, runtime digests, and promote/rollback history.
- Access logs for secret managers, cloud STS, registries, signing systems, and target environments.

Where possible, compare the suspected version's contents against previous verified releases and trusted upstream sources. Perform analysis inside isolated environments; never execute suspected malicious components on runners or operator machines holding real credentials.

## 8. Replacing EOL or Compromised Components

Select a replacement strategy based on trust and long-term maintainability:

1. **Upgrade to a supported version:** verify release, signatures/digests, provenance, changelogs, and migration guides from official sources.
2. **Switch to an alternative component:** evaluate functionality, permissions, compatibility, release origin, support lifecycle, and auditability.
3. **Maintain a controlled internal fork:** use only with clear technical justification, an owner, patch ingestion processes, independent reviews, and dedicated builds/releases. Forks are not automatically safer than upstream.
4. **Remove the component:** delete unneeded dependencies, actions, or tools and verify no indirect reference paths remain.

Before accepting a replacement:

- Verify download origin and publisher identity.
- Check immutable versions/digests, signatures, and provenance where available.
- Review code changes, new dependencies, install scripts, and requested permissions.
- Scan for vulnerabilities, secrets, licenses, and insecure defaults.
- Test compatibility, migration, performance, and rollback in non-production environments.
- Update lockfiles, SBOMs, documentation, and allowlist/blocklist policies.

Never replace an EOL package with a lookalike-named package based solely on search results. Verify namespaces, official repositories, publishers, and release histories to avoid wrong-package installs or dependency confusion.

## 9. Sanitizing and Rebuilding Affected Artifacts

If a suspected compromised component was used in a build, determine which artifacts may contain tainted contents. Never assume a passing build or silent scanner means an artifact is clean.

Recommended workflow:

1. Identify the exposure window and source revisions that used the suspected component.
2. Look up workflow runs, builders, dependency resolutions, image digests, and artifact digests.
3. Flag affected artifacts to block promotion or further deployment; if already running, identify environments and owners.
4. Provision clean runners/build environments from verified images; do not reuse potentially tainted caches or workspaces.
5. Lock dependencies and tools to verified versions; check origins, digests, signatures, and provenance.
6. Rebuild from reviewed revisions, generate new SBOMs/provenance, and run security gates.
7. Sign and publish new artifacts; record superseding links to old artifacts.
8. Deploy via approved processes, verify actual running digests, and monitor post-release.

If exact historical builds cannot be reproduced, record limitations, input changes, and rationale. Never declare an artifact sanitized without evidence covering both source and build environment.

## 10. Managing Exceptions for EOL Components

Sometimes an EOL component cannot be replaced immediately due to compatibility, certification, or operational constraints. Exceptions must be time-bound with specific mitigations—never a default permanent state.

Exception records should capture:

- Component, version/digest, repositories, artifacts, and affected environments.
- Reason upgrade or replacement is blocked, along with evaluated alternatives.
- Known vulnerabilities and exposure; associated permissions and execution paths.
- Mitigations such as network isolation, disabling unused features, permission limits, blocking untrusted triggers, or pinning verified origins.
- Accountable owner, approver, expiration date, and migration milestones.
- Early revocation triggers, such as active exploits, compromise alerts, or newly available supported alternatives.

Never use an EOL exception to permit continued use of a suspected compromised component without investigation. Suspected compromise requires incident response and evidence-based decisions.

## 11. Preventing Recurrence via Supply Chain Policies

After remediation, update controls for earlier detection:

- Maintain SBOMs for released artifacts queryable by package, version, and digest.
- Monitor EOL notices, security advisories, releases, and maintainer status changes for critical components.
- Pin dependencies, actions, plugins, and images to immutable versions or digests; gate automated updates behind review.
- Prefer internal registries/proxies with auditing, origin allowlists, and yanked-version blocking.
- Verify signatures, checksums/digests, and provenance per policy before using components or artifacts.
- Restrict maintainer/bot publish rights and protect accounts, signing keys, and release tokens.
- Separate dependency fetch, build, signing, publish, and deploy jobs by required privilege.
- Treat changes to dependencies, workflows, runner images, and bootstrap scripts as security changes.
- Maintain playbooks for yanked packages, compromised signing keys, and compromised vendors.

Automated dependency updates reduce vulnerability dwell time but require origin controls and review. Never blindly accept every new version just because it is newer; version changes must pass compatibility checks and security policies.

## 12. Example Handling Workflow for Suspected Compromised Components

```mermaid
flowchart TD
    A[Advisory or suspicious release detected] --> B[Identify component and affected versions]
    B --> C[Trace repositories, jobs, runners and artifacts]
    C --> D[Preserve logs, digests and provenance]
    D --> E[Contain: block version and pause affected release path]
    E --> F[Revoke exposed credentials and isolate builders]
    F --> G[Verify trusted replacement or remove component]
    G --> H[Clean rebuild and regenerate SBOM/provenance]
    H --> I[Security gates and approval]
    I --> J[Publish and deploy verified digest]
    J --> K[Monitor, audit and close incident]
```

Steps can run in parallel when the response team has sufficient capacity, but designate a coordinator to track decisions, evidence, and repository statuses. Never reopen a release path merely because a patched version appeared; verify origin, builders, credentials, and artifacts first.

## 13. Checklist for Managing EOL and Suspected Compromise

- [ ] Inventory covers direct/indirect dependencies, actions/plugins, images, toolchains, runners, and integrated services.
- [ ] Every component has an owner, origin, version/digest, support status, and consuming repositories.
- [ ] SBOMs/lockfiles exist with traceability from components to released artifacts.
- [ ] Processes exist to ingest EOL notices, advisories, and compromise alerts.
- [ ] Known vulnerabilities are distinguished from signs of unauthorized publishing or account compromise.
- [ ] Executability, permissions, exposure, and affected artifacts/environments are assessed.
- [ ] Upon suspected compromise, affected versions/origins are blocked, evidence preserved, and release paths paused.
- [ ] Potentially exposed credentials, tokens, and signing keys are assessed and revoked/rotated.
- [ ] Suspected tainted runners, workspaces, caches, and build images are isolated or cleanly rebuilt.
- [ ] Replacements have verified origins, digests, signatures/provenance, and test results.
- [ ] Affected artifacts are traced, blocked from promotion, and rebuilt as necessary.
- [ ] EOL exceptions have owners, mitigations, approvals, and expiration dates.
- [ ] Allowlist/blocklist policies, pinning, registry proxies, and security gates are updated.
- [ ] Audit trails capture decisions, actions, new artifacts, and recovery deployments.

## 14. Records to Retain for Auditing and Incident Closure

For every EOL or suspected compromise case, maintain records containing:

1. **Component identity:** name, namespace, version/digest, origin, publisher/maintainers, and support status.
2. **Usage footprint:** affected repositories, lockfiles, workflows, runners, images, artifacts, and deployment environments.
3. **Risk assessment:** advisories, compromise indicators, executability, permissions, exposure, and impact.
4. **Evidence:** fetch/build logs, registry audits, signatures, provenance, SBOMs, digests, and deployment history.
5. **Containment:** blocked versions, paused workflows, revoked credentials, isolated runners/caches, and approvers.
6. **Remediation:** replacement version, verified origin, test results, clean rebuilds, digests, and release approvals.
7. **Exceptions/closure:** residual risk, deadline, owner, next actions, and closure criteria.

Close an incident only after reasonable blast radius is confirmed, affected release paths are contained, related credentials are handled, necessary artifacts are replaced, and recovery evidence is archived. For unresolved EOL components, keep tracking exceptions until migration completes.
