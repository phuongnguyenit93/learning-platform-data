# Updating the Operating System, Tools, and Runner Agent

In the `DEVSECOPS_PIPELINE_SECURITY` module, the runner is where source code, workflows, dependencies, and build tools are executed before producing release artifacts. Pipeline security therefore directly depends on the state of the operating system, runtimes, compilers, package managers, container engines, and runner agent software. An unpatched runner can become an entry point; an outdated tool can introduce vulnerabilities into artifacts; an uncontrolled update can alter build outputs or break reproducibility.

Runner updates must be managed as a security and infrastructure change process. The team must know which components exist on the runner, which party is responsible for updating each component, which versions are allowed, where updates come from, where they have been tested, and how to replace or roll back during an incident. The goal is to maintain supported, patched, standardized, and traceable runners throughout the entire pipeline lifecycle.

## 1. Identifying Everything That Needs Updating

A runner is not just a virtual machine or container. A CI/CD execution environment typically comprises multiple software layers, each with its own release cycle and owner.

| Layer | Example components | Risk when outdated |
|---|---|---|
| Operating system | Kernel, system libraries, OpenSSL, CA certificates, SSH, system utilities | Privilege escalation, code execution, network access, or data leakage vulnerabilities |
| Runtime | Java, Node.js, Python, .NET, Ruby, Go runtime | Vulnerabilities in script, build tool, or action execution environments |
| Build tools | Compilers, linkers, SDKs, build systems, test frameworks | Incorrect builds, tool vulnerabilities, or artifact tampering |
| SCM and package tools | Git, package managers, registry clients, credential helpers | Credential leaks, fetching dependencies from wrong sources, or malicious data handling |
| Containers and images | Container runtime, build engine, base images, helper images | Vulnerabilities at the host/container boundary and insecure base images |
| Runner agent | CI runner service, agent binary, worker process, listener | Loss of job control, unauthorized command execution, or credential handling flaws |
| Plugins and actions | CI plugins, extensions, actions, task adapters | Third-party code executing within the privileged context of the job |
| Security tools | Scanners, signing clients, SBOM generators, policy agents | Missed vulnerabilities, inaccurate evidence, or signing the wrong artifact |
| System configuration | Service accounts, sudo rules, firewalls, certificates, trust stores | Excessive privileges, weak authentication, or connections to untrusted targets |

Do not track only the runner agent version and treat that as the update state of the entire machine. The agent may be up to date while the kernel, Git, container runtime, or base image still holds vulnerabilities. Conversely, updating the operating system does not guarantee actions, plugins, or toolchains in the workspace have been updated.

## 2. Maintaining a Version Inventory and Ownership

Before establishing a patching schedule, create an inventory for each runner type and execution image. The inventory must answer which runner serves which job types, what operating system it runs, what access permissions it has, and who owns its updates.

Information to record:

- Runner ID, pool/group, machine type, and usage environment.
- Operating system, version, architecture, image ID or digest.
- Runner agent version and timestamp of the latest update.
- Runtimes, compilers, SDKs, Git, package managers, and container engines.
- Pre-installed plugins/actions or extensions, with pinned versions or commit references.
- Image sources, package repositories, and signature/checksum verification mechanisms.
- Filesystem permissions, service accounts, network access, secrets, and accessible internal resources.
- Operational owner, approval group, and planned patching schedule.
- Open vulnerabilities, exceptions, compensating controls, and expiration dates.

Manage the inventory as queryable configuration or automated inventory. Inventory data must reflect the runner's actual state, not just desired versions in documentation. Reconcile image manifests, package inventories, runner APIs, and scan results to detect drifted machines.

| Runner group | Purpose | Update requirements |
|---|---|---|
| Untrusted PR | Build/test code from pull requests | Fresh image, strong isolation, no release secrets, short lifetime |
| Trusted build | Create artifacts from controlled revisions | Fixed toolchains, vetted images, tested updates |
| Publish/sign | Write registries or generate signatures/provenance | Minimal components, narrow roles, verified installation sources |
| Deploy | Affect staging/production | Supported agent and deployment tools, changes with approvals and audits |
| Admin runner | Orchestrate or manage CI infrastructure | Segregated from app jobs, restricted admin rights, high-priority patching |

Do not share a single image across every runner type merely for maintenance convenience. Runners with production or signing permissions need a smaller component set and stricter update processes than routine testing runners.

## 3. Building a Risk-Based Patching Policy

Not all updates carry the same urgency. Policies must consider severity, exploitability, runner exposure, job privileges, and availability of mitigating controls.

Prioritization factors:

1. Vulnerabilities actively exploited in the wild or with public exploit code.
2. Vulnerabilities enabling remote code execution, privilege escalation, container escape, or credential theft.
3. Runners able to access secrets, signing services, release registries, or production networks.
4. Runners receiving code from external pull requests or untrusted sources.
5. Components past end-of-support or no longer receiving security patches.
6. Availability of vendor patches and safe deployment capability.

Set remediation SLAs by risk tier and internal commitments. For example, an actively exploited vulnerability on a high-privilege runner requires urgent isolation or replacement; routine security updates can follow a scheduled patch cadence. Specific timelines must be defined by the organization based on exposure and operational needs rather than applying a single blanket number across all environments.

If patching cannot occur immediately, document the affected component, version, involved runners, deferral reason, compensating controls, approver, and exception expiration date. Compensating controls may include pausing untrusted jobs, removing secret access, blocking network egress, replacing runners with clean images, or shifting jobs to a patched pool. Exceptions must never become permanent states.

## 4. Updating the Operating System and Base Images

The operating system provides the kernel, system libraries, networking tools, and foundation relied upon by both the runner agent and jobs. Use still-supported distributions and monitor version support lifecycles. Plan replacements ahead of end-of-support dates; do not keep an old image simply because a build script is incompatible.

For image-based runners:

- Source base images from official publishers or vetted internal registries.
- Pin images by digest or immutable version when reproducibility is needed.
- Update package indices and apply patches inside a controlled image-building workflow.
- Remove unnecessary packages, services, compilers, or daemons.
- Scan images for vulnerabilities before admitting them to runner pools.
- Generate an SBOM or package inventory for the image and store it with the image version.
- Record the base image source, package changes, and approvers.
- Release new images instead of manually patching running machines.

For long-lived self-managed machines, use controlled patch management, monitor installation status, and schedule reboots when patches require them. Machines whose state cannot be verified or that drifted from the baseline should be quarantined from receiving jobs until remediated.

Containerized jobs do not eliminate the need to patch the host. Standard containers still share the host kernel; kernel or container runtime vulnerabilities can affect multiple jobs. Updating container base images also does not replace patching the operating system and runtime on the runner machine.

## 5. Updating Runtimes, Compilers, and Build Tools

Toolchains affect both security and artifact correctness. An outdated compiler can contain vulnerabilities; an unsupported SDK can pull in old system libraries; an outdated package manager can handle metadata or credentials insecurely.

Maintain a version manifest for required tools:

| Tool | Items to pin/record | Update approach |
|---|---|---|
| Application runtime | Major version, patch version, and architecture | Update in image/toolchain manifest; run compatibility tests |
| Compiler/SDK | Compiler, SDK, linker versions, and critical flags | Test build, tests, and reproducibility before promoting |
| Git | Client version, credential helper config, and protocol | Apply patches; test checkout/submodules and authentication |
| Package manager | Client version, registry sources, lockfile format | Controlled updates; verify lockfiles and registry policies |
| Container engine | Engine, build plugins, compose/build extensions | Check compatibility, socket permissions, and image builds |
| Scanner/SBOM tool | Database version, rule set, and engine | Validate detection quality and store scan data versions |
| Signing client | Client version, trust roots, and policies | Verify signatures, keyless flows, and signing service compatibility |

Avoid installing `latest` or fetching unpinned installation scripts on every release run. A command pulling the latest tool can produce different outputs between two builds without any repository change. Instead, build a new image/toolchain version, test it, and promote it across runner groups. When urgent vulnerability updates are needed, record the new version and create a fresh traceable build.

Application lockfiles must still be managed in the repository. Pinning runner toolchains does not replace locking application dependencies; these two layers have different scopes. Artifact SBOMs should reflect packaged dependencies, while runner inventories record the tools and environment that built the artifact.

## 6. Updating the Runner Agent, Plugins, and Actions

The runner agent is the orchestration software that receives jobs, sets up workspaces, streams logs, and reports results to the control plane. Outdated agent versions may harbor vulnerabilities or lose compatibility with platform protocols. Monitor CI provider security advisories and support lifecycles.

For self-managed runners:

1. Track the currently running agent version and the minimum version supported by the platform.
2. Fetch agent packages from official sources or verified internal repositories.
3. Verify signatures/checksums according to provider instructions.
4. Drain the runner so it accepts no new jobs.
5. Wait for the current job to finish or stop it safely per procedure.
6. Update the agent, service, and required configurations.
7. Run connectivity checks, test-job intake verification, and logging checks.
8. Return the runner to the pool after confirming baseline compliance.

Do not swap the agent binary while a job is running unless the provider explicitly supports it. Mid-job updates can break jobs, leave inconsistent workspaces, or drop runner connections without clear audit trails. With ephemeral runners, it is generally safer to provision fresh instances from an updated image and destroy old instances after jobs complete.

Plugins, actions, and extensions are executable code as well. Pin external actions to full commit SHAs or vetted immutable versions; monitor vendor patches; review permissions requested by actions; update via pull requests and test before use in jobs holding credentials. A pinned action can still contain vulnerabilities; pinning identifies the exact code executing and does not replace updating.

Do not disable the platform's automatic agent update mechanism unless a verified alternative process is in place. If the organization needs to control update timing, track release announcements, enforce clear update windows, and deploy patches before older versions lose support.

## 7. Building Immutable and Traceable Runner Images

Immutable images ensure every runner starts from a defined state. Software changes are made by producing a new image version rather than manually installing packages on live machines and letting that state persist.

An image build pipeline can include:

```mermaid
flowchart TD
    A[Base image from trusted source] --> B[Apply OS security updates]
    B --> C[Install toolchain per manifest]
    C --> D[Update runner agent and plugins]
    D --> E[Scan vulnerabilities and generate SBOM]
    E --> F[Test baseline and sample jobs]
    F --> G{Meets policy?}
    G -- No --> H[Remediate and rebuild]
    H --> B
    G -- Yes --> I[Sign and release image version]
    I --> J[Promote to runner pool]
    J --> K[Monitor and retire old images]
```

The image manifest should record the base image digest, package list, toolchain versions, agent version, pre-installed plugins/actions, hardening configuration, SBOM, and test results. If the image is signed, the runner deployment system must verify the signature before use. Image provenance should identify the image-building pipeline, source revision, workflow, and publishing identity.

Never bake long-lived secrets, deploy keys, personal tokens, or production credentials into images. Images can be copied, cached, or shared across multiple runners; credentials embedded in images persist beyond job lifecycles and are hard to revoke. Issue credentials at runtime per job/environment with short lifetimes and narrow scopes.

## 8. Rolling Out Updates by Runner Tier

Do not update all runners with differing privilege levels simultaneously without testing. Use risk-based rollout rings to catch compatibility issues early and bound impact.

A staged rollout model:

| Ring | Scope | Objective |
|---|---|---|
| Canary | A few non-sensitive runners or internal jobs | Detect startup, connectivity, and basic compatibility issues |
| Development | Platform team build/test jobs | Verify toolchains, caches, dependencies, and runtimes |
| Staging | Runners and workflows close to release processes | Confirm security gates, artifacts, signing, and deployment tests |
| Production | Runner pools serving releases/deployments | Controlled rollout after earlier rings pass |

In each ring, monitor job success rates, startup errors, checkout failures, build times, toolchain errors, scanner alerts, agent status, and host anomalies. If failures potentially linked to the update appear, halt promotion to the next ring and investigate the root cause.

For actively exploited vulnerabilities, standard testing rings may need to be shortened or bypassed. In those cases, prioritize replacing exposed runners with clean images, pausing high-risk jobs, or restricting access, while running minimal verification sufficient to ensure the new runner operates safely.

## 9. Post-Update Verification

An update is complete only when the runner both runs the intended version and satisfies operational and security requirements. Post-update checks must cover the OS, tools, agent, and configuration.

Verification steps:

1. Reconcile actual running versions against the approved manifest.
2. Confirm OS build, package inventory, and patch status.
3. Verify the runner agent runs the correct version and connects to the right control plane.
4. Check toolchains, compilers, runtimes, Git, package managers, and container engines.
5. Scan the image/host and address new or lingering findings.
6. Verify service accounts, filesystem permissions, sudo, firewalls, and network egress.
7. Run a secret-free test job to confirm checkout, build, test, and artifact upload.
8. For specialized runners, run a corresponding test job such as signing or deploying to a test environment.
9. Confirm logs and audits accurately record runner ID, image version, and job ID.
10. Store verification results alongside the image manifest and promotion decision.

Do not rely solely on a version-reporting command. A runner might report a new agent while still executing an old binary in its service, retaining residual packages, or holding incorrect configurations. Cross-check running process state, package inventory, and effective configurations.

## 10. Managing Compatibility and Reproducibility

Security updates can change toolchain, OS, or runtime behavior. Without version control, the same commit can yield different artifacts across two runs. This complicates investigations, provenance verification, and artifact comparisons.

To preserve reproducibility:

- Use version manifests for images and toolchains.
- Pin dependencies with lockfiles and approved registry sources.
- Record compilers, SDKs, build flags, and critical tool versions.
- Use immutable image digests or versions for release jobs.
- Avoid downloading `latest` or implicitly updating tools during each run.
- Rebuild artifacts after toolchain updates; never claim old artifacts were built by the new environment.
- Link artifact digests to the runner image, source revision, and provenance.

Do not keep vulnerable versions merely to preserve byte-for-byte reproducibility. When security updates are needed, create a new toolchain version, run tests, and release new artifacts. Record environment changes in provenance so reviewers understand why the digest changed even though the source revision did not.

Caches must also be evaluated after toolchain upgrades. Cached compiler outputs or dependencies generated by an older version may be incompatible or corrupt outputs. Use cache keys incorporating toolchain/image versions and lockfiles; invalidate or rebuild caches on significant platform changes.

## 11. Isolating Old Runners and Safe Rollbacks

When a new image fails, a rollback plan must be ready beforehand. Under an immutable image model, the previous image version can be retained for service restoration. However, never roll back to an image harboring an actively exploited vulnerability without approved compensating controls.

Rollback procedure:

1. Halt promotion and drain faulty runners.
2. Determine whether the fault lies in the image, agent, toolchain, plugin, or external configuration.
3. Assess whether the prior version contains known or actively exploited security vulnerabilities.
4. If the prior version is safe and still supported, restore the previously signed and approved image.
5. If unsafe, keep runners isolated and fix the new image instead of reverting.
6. Verify actual versions, connectivity, permissions, and test jobs after restoration.
7. Document the decision, approver, scope, and expiration of any exceptions.

Never manually patch an old image as a "temporary workaround" without producing a new version and new evidence. If a hotfix is needed, build a new image version with minimal changes, test it, and release it via the emergency workflow.

## 12. Handling Unsupported or Drifted Runners

Runners running end-of-support operating systems or agents no longer receive full patches. Drifted runners can result from manual package installs, incomplete updates, or out-of-band configuration changes.

When detected:

- Stop assigning sensitive jobs to that runner.
- Drain or quarantine the runner from the pool if its state cannot be verified.
- Inspect recent jobs, access permissions, and residual data.
- Revoke credentials that may have appeared on the machine.
- Provision a new runner from a supported and vetted image.
- Shift workloads to the new runner and destroy the old machine per procedure.
- Update inventory and record the reason the runner was decommissioned.

Prefer replacing drifted machines with clean images rather than trying to fix individual discrepancies on a long-lived host. Recreation removes unvetted packages, temporary files, and uncontrolled configurations.

## 13. Automating Updates While Retaining Control

Automation reduces patch latency and detects outdated runners, yet an update pipeline is also a pipeline with authority to alter infrastructure. It requires trusted inputs, reviews, and audits like any release process.

Suitable for automation:

- Collecting inventory and detecting end-of-support versions.
- Tracking advisories from OS, runtime, agent, and tool vendors.
- Opening pull requests to update image manifests or toolchain versions.
- Building test images, scanning vulnerabilities, and generating SBOMs.
- Running compatibility tests on canary runners.
- Reporting unpatched or baseline-drifted runners.

Actions requiring separate protection:

- Promoting images into release/production runner pools.
- Modifying trust policies, runner groups, or network rules.
- Granting runner admin permissions or registering new runners into privileged pools.
- Changing signing tools, trust roots, or signing agents.
- Disabling security checks or extending exceptions.

Update bots can open pull requests and report findings, but should not possess authority to bypass reviews, hold production credentials, and deploy privileged images unilaterally. Separating change creation, approval, and promotion prevents a single bug in the update system from pushing an insecure image to every runner.

## 14. Auditing the Update Lifecycle

To trace a released artifact, teams must know which runner built it and what state that runner was in at build time. Runner update audits should link image versions to jobs and artifacts.

Information to retain:

- Runner ID, pool/group, and permitted job types.
- OS image digest/version, package inventory, and SBOM.
- Runner agent version, plugin/action versions, and toolchain manifest.
- Image/package sources and signature/checksum verification results.
- Vulnerability scans, policy outcomes, and approved exceptions.
- Update pull requests or change records, reviewers, and promoters.
- Timestamps for drain, update, reboot, testing, and return to pool.
- Job IDs, source revisions, workflow revisions, and artifact digests produced post-update.
- Incidents, rollbacks, quarantines, or retirements of old images.

Update logs should be stored where runners cannot modify or delete them. Never log tokens, private keys, or secrets in image deployment logs. For signing services, log key IDs or signing identities at the metadata level rather than key material.

## 15. Common Update Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Updating only the runner agent | OS, runtimes, or toolchains may still harbor vulnerabilities | Manage inventory and patch the entire execution stack |
| Using end-of-support images/OS | No longer receives security patches | Plan upgrades and replacements ahead of EOL |
| Installing `latest` on every run | Build outputs drift and become hard to trace | Use versioned manifests and vetted images |
| Manually patching long-lived runners | State drifts and becomes hard to reproduce | Build fresh images or use versioned configuration management |
| Updating the agent while a job is running | Job failures, inconsistent workspaces, or lost audits | Drain runners and update outside execution windows |
| Failing to verify update package sources | Tampered binaries may be installed | Use trusted sources and verify signatures/checksums |
| Sharing images between PR and production runners | Low-trust jobs gain access to unneeded tools/credentials | Separate images and pools by trust level |
| Scanning images only when first built | New vulnerabilities emerge without re-evaluating the image | Rescan periodically and upon critical advisories |
| Rolling back to an image with known flaws | Runner returns to an exploitable state | Roll back only to still-safe versions; otherwise isolate and hotfix |
| Failing to link runner versions to artifacts | Difficult to trace origin and impact of toolchain changes | Record runner image, toolchain, and digests in provenance |

## 16. OS, Tool, and Agent Update Checklist

- [ ] Maintain an inventory of OS, images, runtimes, compilers, tools, agents, and plugins for every runner pool.
- [ ] Every runner pool has a clear owner and defined purpose.
- [ ] OS and runner agents are within support; replacement schedules exist ahead of EOL.
- [ ] Updates come from trusted sources and pass signature/checksum verification when supported by the vendor.
- [ ] Runner images are built immutably with versions/digests, SBOMs, and provenance.
- [ ] Toolchains are pinned in manifests; avoid floating versions in release jobs.
- [ ] External actions/plugins are pinned by commit SHA or approved immutable versions.
- [ ] Runners are drained before agent updates or reboots.
- [ ] Updates roll out through canary, development, staging, and production matched to risk.
- [ ] Post-update verification checks actual versions, vulnerabilities, permissions, and connectivity.
- [ ] Caches are partitioned or rebuilt when toolchains/images change.
- [ ] Safe rollback plans exist without reverting to images with unmitigated flaws.
- [ ] Unsupported or drifted runners are isolated and replaced with clean images.
- [ ] Audits link image/agent/toolchain versions to jobs, revisions, and artifact digests.
- [ ] Patch exceptions have owners, justifications, compensating controls, and expiration dates.

Updating the operating system, tools, and runner agent is part of the chain of trust that produces artifacts. When inventories are accurate, update sources are verified, images are managed as immutable versions, and changes roll out through testing rings, teams reduce vulnerability exposure windows while preserving reproducibility and build traceability. Patched, auditable runners protect subsequent pipeline stages from testing and signing through release and deployment.
