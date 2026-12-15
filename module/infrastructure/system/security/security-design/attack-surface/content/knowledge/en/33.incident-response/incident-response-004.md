# Compromised dependency: responding when a dependency is compromised

## Lesson objectives

After this lesson, learners can:

- Recognize the ways a legitimate dependency can be hijacked or replaced with malicious code.
- Identify applications, builds, environments, and data that may have been exposed to a compromised dependency.
- Contain the incident, preserve evidence, and revoke at-risk access permissions.
- Remove untrusted versions, rebuild software from verified sources, and recover under control.
- Update asset inventory, trust boundaries, and attack surface reduction measures after the incident.

## 1. What is a compromised dependency?

A dependency is a library, software package, module, image, plugin, build tool, or external component used by applications and development workflows. A dependency becomes a **compromised dependency** when an attacker gains control of the publishing account, source code, distribution server, build process, or distributed artifact of that component, causing users to receive or execute untrusted content.

This differs from a dependency merely having a known vulnerability. A vulnerable version may still be released by a legitimate maintainer; a compromised dependency can contain intentionally injected malicious behavior, even when no CVE identifier or vendor advisory exists yet. Therefore, vulnerability scanner results alone are insufficient to declare a package safe.

A compromised dependency can impact multiple layers:

- **Source code and developer machines:** malicious code executes during installation, project opening, or running developer tools.
- **CI/CD and build environments:** malicious code executes inside runners holding tokens, signing keys, environment variables, or repository access.
- **Internal artifacts and registries:** builds containing injected code can be distributed further to many services.
- **Runtime environments:** malicious code executes inside application processes, containers, functions, or plugins.
- **Data and identities:** credentials, customer data, configurations, access keys, and workload permissions may be abused.

Crucially, incident scope does not necessarily match the scope of applications directly declaring the package. A **transitive dependency** can be pulled in by another library; a build-only tool can still access pipeline secrets.

## 2. Ways a dependency becomes compromised

| Vector | How it happens | Indicators to check |
|---|---|---|
| Maintainer account takeover | Attacker obtains password, token, or login session and publishes a new version | Unusual publisher, timestamp, release contents, or maintainer permission changes |
| Source repository compromise | Release branch or account is controlled; malicious code added before packaging | Strange commits, workflow changes, tags, or branch history mismatched with process |
| Build process compromise | Runner, action, plugin, or pipeline secret is abused | Off-schedule builds, unapproved new steps, artifacts differing from approved source |
| Registry or distribution server tampering | Metadata, tarball, image, or downloaded package replaced | Hash mismatch, wrong download source, missing or invalid signature/provenance |
| Dependency confusion or typosquatting | System pulls a similarly named or identically named package from an untrusted source | Namespace, registry, owner, or package name differs from expected internal source |
| Compromised transitive dependency | Indirectly used package pulls a malicious version into the application | Lockfile or SBOM shows suspicious version even though manifest does not declare it directly |
| Poisoned cache or stale artifact | Shared cache stores untrusted content and is reused in subsequent builds | Multiple builds receive the same anomalous content despite no source changes |

Some packages execute scripts during installation or load plugins automatically. Others execute only when the application invokes a specific function. Therefore, both the presence of the package in the environment and the conditions causing its code to execute must be determined.

## 3. Attack path model and affected surface

A common attack path starts at a vendor's publishing account or pipeline. A malicious version is pushed to a registry, then pulled into CI by a direct or transitive dependency. A runner with secret access executes the malicious code; the code steals tokens or keys, then uses that identity to access source repositories, registries, cloud environments, or data systems.

```mermaid
flowchart TD
    A[Maintainer account or pipeline compromised] --> B[Publish malicious package]
    B --> C[Registry distributes compromised version]
    C --> D[App or transitive dependency pulls package]
    D --> E[Developer machine or CI executes package code]
    E --> F[Runner secrets and permissions at risk of exposure]
    F --> G[Access source repos, registry, cloud, or data]
    G --> H[Malicious artifacts distributed downstream]
```

During investigation, map the relevant assets and trust boundaries:

1. **Dependency sources:** public registries, private registries, vendor repositories, mirrors, and caches.
2. **Ingestion points:** manifests, lockfiles, build configurations, base images, plugins, and CI workflows.
3. **Execution locations:** developer machines, runners, build hosts, test environments, staging, production, and deployment systems.
4. **Identities and permissions:** registry tokens, service accounts, signing keys, cloud roles, source control permissions, and secrets injected into jobs.
5. **Data flows:** data read by the dependency, sent over the network, written to logs, stored in artifacts, or passed to other services.
6. **Release paths:** which artifacts were built from affected builds, whether they were signed, where they were deployed, and whether they were distributed to customers or partners.

This map supports evidence-based scoping. Merely seeing a package in a lockfile does not prove malicious code executed; conversely, not seeing the package in direct manifests does not prove the system is unaffected.

## 4. Detection signals and evidence sources

Do not rely on a single alert. Combine data from dependency management, registries, source control, CI/CD, endpoints, networks, and runtime systems.

### 4.1. Package and registry signals

- New version appears off-schedule or without corresponding changes in the source repository.
- Author, maintainer, namespace, download URL, or registry of the package changes unusually.
- Hash of tarball, image, or artifact does not match values recorded from trusted sources.
- Signatures, build attestations, or provenance information are missing, invalid, or point to an unauthorized workflow.
- Package adds install scripts, binaries, new dependencies, obfuscated code, or permissions inconsistent with its stated function.

### 4.2. Developer machine and CI/CD signals

- Dependency installation job spawns child processes, accesses sensitive files, or makes unexpected network connections.
- Runner reads secrets unnecessary for the build step, or tokens are used from unusual IPs, times, or workloads.
- Workflows, actions, plugins, environment variables, cache keys, or runner permissions modified outside approved processes.
- Artifact hash differs from reproducible builds generated from verified commits and dependencies.
- Unusual access to source repositories, registries, cloud APIs, or secret management services after installing the package.

### 4.3. Runtime signals

- Application process initiates outbound connections to unapproved domains or addresses.
- Child processes, files, scheduled tasks, or configuration changes appear outside application functionality.
- Sudden changes in data transfer volume, CPU usage, authentication errors, or data access patterns.
- Tokens or service accounts used outside expected workloads and timeframes.

### 4.4. Evidence to preserve

Record detection timestamp and time zone; initial alert; manifests and lockfiles; SBOM if available; package version, hash, and download source; registry logs; related commits, tags, and workflows; CI logs; artifact hashes; endpoint, DNS, proxy, firewall, cloud audit, and runtime logs. Store copies in an access-controlled location, preserve timestamps, and record the collector.

Do not reinstall a suspicious package on an investigated host just to observe how it behaves. If dynamic analysis is required, use an approved isolated environment containing no real secrets and no unnecessary external network access.

## 5. Incident response process

### Step 1 — Confirm signal and open incident record

Clearly record the package, version, ecosystem, alert source, timestamp, and first asset with supporting evidence. Distinguish three states:

- **Suspected:** alert or anomalous sign exists, but package and scope are not yet verified.
- **Potentially affected:** dependency appeared in relevant environments or builds, but malicious execution is not yet confirmed.
- **Confirmed compromise:** evidence of malicious package, unauthorized execution, secret access, or related attack behavior.

Designate an incident coordinator, technical owner, and decision logger. Agree on a controlled internal communication channel; record all emergency changes.

### Step 2 — Rapid containment

Prioritize blocking further distribution and execution:

1. Pause pipelines or releases capable of pulling the compromised version.
2. Block the suspicious version or hash at the registry proxy, dependency policy, or build system; apply explicit blocking scope to avoid inadvertently blocking valid packages.
3. Isolate runners, build hosts, or workloads with evidence of suspicious execution per organizational response procedures.
4. Pause distribution of suspect artifacts and identify environments that already received them.
5. Revoke potentially exposed tokens, keys, and sessions; disable permissions of hijacked accounts or workflows.

If a runner could have read a secret, treat that secret as potentially exposed until investigation proves otherwise. Revoke first, then issue new credentials via a trusted channel. Identify everywhere the secret was reused; do not just rotate the value in one pipeline.

Containment must balance blocking with evidence preservation. Capture necessary state, logs, and hashes before shutting down or rebuilding hosts, unless ongoing risk forces immediate action. Any exceptions must be logged in the incident record.

### Step 3 — Scope impact

Build a list of suspect versions and trace them across the entire software lifecycle:

- Which projects and services list the package in manifests, lockfiles, SBOMs, images, or artifacts?
- Was the package pulled directly or indirectly? Which dependency brought it in?
- When was the version downloaded, from which registry, and with what hash?
- Which builds installed the package? Did those jobs run lifecycle scripts or execute package code?
- Which secrets, network permissions, registry write permissions, signing permissions, or deployment permissions did the runner hold?
- Which environments stored, signed, released, or deployed artifacts from those builds?
- During the risk window, are there signs of data access, credential theft, or lateral movement?

Combine SBOMs, lockfiles, package download logs, build history, and deployment data. An SBOM records components at a point in time; it does not prove whether a component executed or was replaced post-SBOM generation. If data is missing, document the gaps and expand investigation scope according to the privilege level of exposed environments.

Example dependency inventory commands (run inside a project copy or approved investigation environment):

```bash
# Node.js: inspect installed dependency tree
npm ls --all

# Node.js: find why a package appears in the dependency tree
# Replace ten-package-name with the package name to check
npm explain ten-package-name

# .NET: list dependencies including transitive ones
dotnet list package --include-transitive

# Python: record packages in the current environment
python -m pip freeze

# Go: inspect modules embedded in a built binary
go version -m ./ten-binary
```

These commands assist inventorying; they do not replace comparing hashes, download sources, installation logs, and artifacts. Results can vary depending on lockfiles, environments, and tool versions. Do not run install or dependency update commands in a suspect environment before execution risks are controlled.

### Step 4 — Assess severity and impact

Assess based on evidence of execution likelihood and permissions reachable by the dependency. Key questions:

- Was the malicious code downloaded, extracted, installed, or executed?
- Did it run in a build environment or runtime? Did it run on a maintainer's developer machine?
- Did it have access to secrets, config files, source code, customer data, or cloud metadata?
- Did outbound network connections occur? What were the destinations and outbound data?
- Were affected artifacts signed with trusted keys or deployed to production?
- Could tokens, keys, or accounts be reused in other systems?

| Severity | Reference scenario | Priority action |
|---|---|---|
| Critical | Evidence of malicious code running with high privileges, secrets/signing keys accessed, data exfiltrated, or malicious artifact in production | Activate critical incident process; isolate, revoke permissions, assess scope across all related systems, and coordinate notifications |
| High | Malicious package ran in CI or runtime with significant privileges, but data exfiltration not confirmed | Stop related builds/releases, isolate environments, rotate at-risk secrets, and trace artifacts |
| Medium | Compromised version present in environment with no execution evidence; limited access rights | Block version, verify execution paths, review logs, and replace dependency under control |
| Unknown | Unverified alert only, version not yet seen in inventoried assets | Verify alert source, complete inventory, and continue monitoring within assigned deadline |

This is a reference framework. Apply organizational incident classification rules and notification thresholds. When logs or inventory are missing, do not automatically downgrade severity; document uncertainty and the rationale for chosen investigation scope.

### Step 5 — Eradicate and rebuild from trusted sources

Once contained and a trusted replacement version is identified:

1. Select a verified version from a trusted registry and maintainer; check security advisories, hashes, signatures, or provenance where the ecosystem supports them.
2. Update manifests and lockfiles through a review process; inspect diffs to catch unexpected changes across the entire dependency tree.
3. Purge or invalidate related caches and artifacts per evidence retention policies. Preserve copies for investigation before removal.
4. Rebuild on clean runners from approved commits, verified base images, and authorized dependency sources. Restrict job secrets and network permissions.
5. Regenerate SBOMs and record artifact hashes, build sources, tool versions, and required provenance metadata.
6. Verify new artifacts contain no blocked versions and show no anomalous indicators before release.

Do not treat deleting a package folder or changing one version line as complete remediation. If malicious code ran, build machines, tokens, signing keys, artifacts, and accessible data all require separate evaluation. If signing keys were exposed, handle revocation and replacement per key management procedures; simply rebuilding does not restore trust in old signatures.

### Step 6 — Recover and monitor

Deploy verified artifacts in phases. Start in test environments, check functionality and logs, then deploy to small groups or canary if architecture permits. Monitor network connections, process behavior, authentication errors, access permissions, and endpoint/cloud alerts.

Reopen pipelines or releases only when conditions are met: suspect versions are blocked; affected runners and secrets are handled; new artifacts are verified; service owners accept residual risk; and post-recovery monitoring is assigned.

### Step 7 — Close incident and capture lessons

The closure record must clearly state root cause, entry vector, potentially affected assets and data, duration of exposure, actions taken, missing evidence, risk acceptance decisions, and owners for each follow-up item. Update dependency inventory, allowed source lists, CI policies, secret management workflows, and response playbooks.

If notification obligations apply for customers, partners, vendors, or competent authorities, coordinate with responsible teams per applicable policy and legal requirements. Notifications must rely on verified facts and clearly distinguish confirmed information from ongoing investigation.

## 6. Scenario example

An image processing service declares the `image-resizer` library. A new release of this library is found to contain an install script establishing outbound connections. The library was installed in CI; the runner held a repository read token and an image push token for the internal registry.

The response team performs these steps:

1. Pause the build workflow and block the suspicious version at the registry proxy.
2. Capture logs of runners that installed that version, package hashes, lockfiles, network logs, and the list of artifacts produced during the relevant window.
3. Query inventory to locate both services declaring it directly and services receiving the package via transitive dependencies.
4. Correlate installation timestamps with process logs and network connections. Identify which runners executed the script and which secrets those jobs could read.
5. Revoke at-risk tokens, inspect token usage history, rotate to new tokens, and review registry write permissions.
6. Rebuild clean runners, pin the verified version, build new artifacts, and verify hashes/SBOMs before deployment.
7. Monitor registry, source control, and cloud audits for attempts to use old credentials or unauthorized artifacts.

Suppose inventory shows another service only had the package in a test environment lockfile, with no logs proving the install script ran. That service must still be recorded as potentially exposed; the investigation team continues verifying installation methods, runners, and access rights before concluding impact. That the package is never called in the image processing flow is insufficient to rule out install script risk.

## 7. Roles and handoff information

| Role | Primary responsibility |
|---|---|
| Incident commander | Coordinates severity, action sequence, participants, and recovery decisions |
| Application owner | Provides dependency inventory, data flows, deployment environments, and post-recovery functional sign-off |
| Platform/CI team | Stops pipelines, isolates runners, checks caches, artifacts, build permissions, and provenance |
| IAM/cloud team | Revokes and reissues credentials, inspects permissions, audit logs, and signs of unauthorized access |
| Security team | Analyzes evidence, identifies IOCs, assesses scope, and proposes containment measures |
| Legal/privacy/communications team | Evaluates notification obligations and coordinates external/internal messaging per policy |

When handing off between teams, always state package and version, hash, download source, timestamps, related assets, evidence status, revoked permissions, open actions, and the receiving owner. Avoid sending verbatim secrets or sensitive data in incident channels.

## 8. Measures to reduce recurrence

Strong response must pair with supply chain attack surface reduction:

- Maintain direct and transitive dependency inventories; generate SBOMs for critical artifacts and update per release.
- Use lockfiles, review dependency changes, and restrict allowed registries/namespaces; control internal sources to reduce dependency confusion risks.
- Verify hashes, signatures, and provenance where possible; prefer release workflows with verified maintainer identities and authenticated builds.
- Restrict runner permissions per job; use short-lived tokens, least privilege, and supply secrets only to steps that genuinely need them.
- Restrict outbound network connections from build environments; log package downloads, secret access, and artifact releases.
- Control install scripts, plugins, and third-party actions; pin reviewed versions or commits for components running in CI.
- Separate builds from production environments; do not pass customer data or production keys into jobs that do not need them.
- Maintain rebuild capability from trusted sources, test token revocation and package blocking playbooks, and drill compromised transitive dependency scenarios.

These measures do not eliminate vendor risk entirely. They reduce attackable points, limit permissions a dependency can leverage, and accelerate detection and containment.

## 9. Quick handling checklist

- [ ] Record package, version, hash, alert source, and timestamp.
- [ ] Open incident record, assign coordinator, and maintain a decision log.
- [ ] Pause related builds/releases; block suspicious version or hash.
- [ ] Preserve logs, lockfiles, SBOMs, artifacts, and evidence from registry/CI/runtime.
- [ ] Identify direct and transitive dependencies, installation environments, and execution paths.
- [ ] List runners, workloads, artifacts, secrets, keys, and data potentially exposed.
- [ ] Isolate compromised environments; revoke and reissue at-risk credentials.
- [ ] Rebuild from verified sources, runners, and dependencies; generate SBOM and verify artifacts.
- [ ] Recover in phases, monitor, and record residual risks.
- [ ] Update inventory, policies, playbooks, and assigned preventive actions.

## 10. Mistakes to avoid

**Only running vulnerability scanners.** Malicious packages may not have a CVE yet. Cross-check versions, hashes, release origins, runtime behavior, and logs.

**Only fixing direct dependencies.** Suspect packages can enter transitively or reside in base images, plugins, and build tools. Trace the entire dependency tree and artifacts.

**Only deleting the package and continuing builds.** Runners, caches, secrets, signing keys, and old artifacts may still be affected. Address both execution environments and exposed permissions.

**Believing an uncalled package cannot cause harm.** Install scripts, build hooks, or plugins can run before the application calls any package API.

**Deleting logs or rebuilding hosts before preserving evidence.** This can destroy data needed to scope and prove actions occurred. Preserve appropriate evidence before altering environments, except when stopping immediate danger.

**Closing the incident as soon as a build succeeds.** A successful build does not prove artifacts are clean, secrets are safe, or old tokens are no longer abused. Verify and monitor post-recovery.

## 11. Self-check

1. Why must a dependency present in a lockfile without execution evidence still be investigated?
2. Which data sources help determine whether a compromised package entered CI and which artifacts were produced from that build?
3. If a runner could have read a registry token, which assets and permissions must be handled beyond changing the package version?
4. Why can SBOMs and vulnerability scanners not prove an artifact is safe on their own?
5. Which conditions must be verified before reopening pipelines and releases?

## Conclusion

A compromised dependency is a supply chain incident capable of spreading from a single package to developer machines, CI/CD, artifacts, identities, and data. Effective response requires combining dependency inventorying, evidence preservation, containment, assessment of exposed permissions, credential revocation, rebuilding from trusted sources, and post-recovery monitoring. Every incident must also clarify gaps in inventory, trust boundaries, and build pipeline permissions to reduce recurrence.
