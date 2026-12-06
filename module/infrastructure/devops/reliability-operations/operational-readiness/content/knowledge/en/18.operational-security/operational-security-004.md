# Checking Patches, Secure Configurations, and End-of-Support Components

A service may pass functional testing yet still not be production-ready if it relies on libraries with actively exploited vulnerabilities, unsupported operating systems, overly exposed management ports, or insecure default configurations. These risks often reside outside the development team's own code: base images, runtimes, databases, agents, firmware, managed services, secret stores, and network appliances all have independent lifecycles. Without an inventory, clear owners, and a review process, teams struggle to know which components need patching, which configurations have drifted, or which systems are running software that no longer receives security updates.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, operational security is part of pre-production readiness and an ongoing post-handoff responsibility. This lesson explains how to inventory assets and dependencies, prioritize vulnerabilities by real-world risk, plan and verify patches, maintain secure configuration baselines, detect configuration drift, manage End-of-Life/End-of-Support (EOL/EOS) components, handle time-bound exceptions, and compile evidence for Operational Readiness Review (ORR). The goal is for service owners to prove the system runs supported components, adheres to approved configuration baselines, and has a process to address newly discovered risks.

## 1. Three Control Layers to Examine

Patching, configuration hardening, and lifecycle management are related yet solve distinct problems.

| Control Layer | Key Question | Examples |
|---|---|---|
| **Patch management** | Are components running versions that fix critical vulnerabilities and defects? | Updating OS packages, Java runtimes, container base images, database minor releases. |
| **Secure configuration** | Are components configured to an approved baseline that reduces attack surface? | Disabling weak protocols, restricting admin access, enabling audits, configuring TLS and least privilege. |
| **Lifecycle / EOL management** | Are components still vendor-supported with a clear upgrade path? | Replacing unsupported runtimes, database versions nearing EOL, or appliance firmware without patches. |

Applying only the latest patch does not automatically secure a configuration; strong configuration hardening cannot compensate for unsupported software; replacing an EOL component without checking dependencies can introduce incompatible versions. ORR must examine all three layers and their associated evidence.

## 2. Building an Asset and Dependency Inventory

You cannot manage patches without knowing what the system is running. The inventory should cover direct assets and dependent components that can impact the service.

### 2.1. Inventory Scope

- Compute: VMs, bare metal, node pools, container hosts, serverless runtimes, and appliances.
- Operating system: distribution, release, kernel, packages, and support channels.
- Runtime/platform: JVM, .NET, Node.js, Python runtime, web servers, application servers, and orchestration platforms.
- Application dependencies: direct/transitive libraries, frameworks, plugins, agents, and bundled binaries.
- Data platform: database engines, caches, message brokers, search engines, and storage services.
- Network/security components: load balancers, firewalls, VPN gateways, DNS, proxies, WAFs, and endpoint agents.
- Firmware/hardware: BIOS/UEFI, storage controllers, network firmware, and specialized appliances.
- Managed/cloud services: engine versions, API versions, runtime versions, regions, and provider deprecation dates.
- Build/deploy chain: base images, build runners, package registries, deployment agents, and IaC providers/plugins.

The inventory must capture both running components and components present only in the build/release pipeline. A package not installed directly on a production host can still affect the artifact if bundled into an image or binary.

### 2.2. Minimum Metadata

| Group | Fields to Store | Reason |
|---|---|---|
| Identification | Asset ID, name, type, version, vendor/product. | Know the exact object under management. |
| Location | Environment, account/project, region, cluster, host, or repository. | Determine deployment scope and exposure. |
| Ownership | Service owner, technical owner, security contact, support team. | Ensure someone is accountable for remediation. |
| Dependencies | Parent service, upstream/downstream, package tree, base image. | Understand blast radius when patching or replacing. |
| Exposure | Internet-facing, internal, admin plane, data sensitivity, privilege. | Assess exploitability and impact. |
| Version/lifecycle | Installed version, latest supported version, EOL/EOS date, vendor support status. | Detect outdated or soon-to-be-unsupported versions. |
| Patch state | Patch level, last assessed, pending updates, exception reference. | Track status and remediation SLAs. |
| Configuration | Baseline ID/version, scan result, drift status. | Prove configurations meet standards. |
| Evidence | SBOM, scanner results, package manifests, config reports, change records. | Enable reviewer verification. |

### 2.3. Identifying Inventory Data Sources

Combine CMDB/asset catalogs, cloud inventories, endpoint management, container registries, SBOMs, package managers, vulnerability scanners, IaC repositories, and deployment manifests. Do not rely on a single source, as each tool has a different scope.

For example, cloud inventory knows about VMs and managed databases but may miss Java libraries inside an application JAR; an SBOM knows packages inside an artifact but may not know which cluster runs that image. Link assets, artifact digests, workloads, and owners to connect scan results to live environments.

### 2.4. Keeping the Inventory Updated on Changes

Update triggers include:

- New builds changing base images or dependencies.
- Adding services, nodes, regions, databases, or managed services.
- Upgrading runtimes, frameworks, OS, or firmware.
- Changing vendors, licenses, support tiers, or contracts.
- Changing ownership or service boundaries.
- Providers publishing security advisories, EOL notices, or deprecations.
- Scans detecting new packages/versions or unmanaged assets.

For container workloads/immutable infrastructure, the inventory should link artifact digests to SBOMs and deployment records. Do not record only a `latest` tag or generic image name, as tags can point to different contents over time.

## 3. Detecting and Prioritizing Vulnerabilities

CVE counts alone do not dictate what must be fixed first. Prioritization must combine technical severity, exploitability, exposure, required privileges, service impact, and available mitigations.

### 3.1. Vulnerability Information Sources

- Vendor security advisories and release notes.
- CVE records and CVSS scores/vectors.
- CISA Known Exploited Vulnerabilities (KEV) catalog or equivalent sources tracked by the organization.
- EPSS or exploit probability scoring models if used.
- Vulnerability scanners, SCA/SAST/DAST, and container image scans.
- Threat intelligence, incident reports, and security team alerts.
- SBOMs and package manager metadata to pinpoint affected components.

Different sources update at different times and carry varying confidence levels. Record assessment dates, sources, and data versions so decisions remain traceable.

### 3.2. CVSS Is One Input, Not the Entire Decision

CVSS describes technical severity based on intrinsic vulnerability properties. A high score signals attention is needed, but does not fully reflect whether a specific system is affected, whether an exploit path exists in the running environment, or whether the component sits on a critical access path.

When evaluating a finding, ask:

- Is the actual component/version within the affected range?
- Is the vulnerable code or feature enabled and reachable?
- What network access, user privileges, or internal rights does an attacker need?
- Are there public exploits or evidence of active exploitation in the wild?
- Is the workload internet-facing or does it handle sensitive data/credentials?
- Does the component hold elevated privileges, run as root/admin, or access multiple tenants?
- Are verified mitigations already in place?
- If exploited, what is the impact on confidentiality, integrity, availability, and recovery?

### 3.3. Contextual Risk Scoring

A practical prioritization model may consider:

| Factor | Impact on Priority |
|---|---|
| Exploitation evidence | Active exploitation or reliable exploits increase urgency. |
| Exposure | Internet-facing, reachable from untrusted networks, or exposed admin interfaces increase risk. |
| Asset criticality | Components supporting transactions, identity, sensitive data, or control planes carry high impact. |
| Privilege | Processes running with elevated rights or broad secret/data access increase blast radius. |
| Vulnerability severity | CVSS/vector, attack complexity, and impact serve as technical inputs. |
| Reachability | Is the dependency actually loaded/invoked at runtime or merely present in the package tree? |
| Mitigation | Network restrictions, disabled features, or WAF rules can reduce risk if verified. |
| Remediation effort | Is a safe patch, workaround, or major upgrade needed? Effort does not erase risk, but informs planning. |

Do not sum arbitrary numbers and treat the result as objective truth. Organizations need an approved risk methodology and authorized decision-makers. If using CVSS, EPSS, or KEV, preserve original sources and document how they affect priority.

### 3.4. Example Priority Classification

| Scenario | Assessment | Suggested Action |
|---|---|---|
| Actively exploited vulnerability, internet-facing component, high privileges. | Very high risk. | Incident/security response or emergency patch under urgent SLA. |
| High CVSS, reachable component in a critical service, no mitigation. | High. | Prioritize patching in the nearest maintenance window; track progress and escalate. |
| Medium CVSS, package unreachable yet present in production image. | Needs context and policy verification. | Check exploitability, remove dependency if unneeded, or schedule update. |
| Scanner finding on a test-only package absent from runtime artifacts. | Likely no runtime impact, but must be proven. | Cross-check SBOM/build graph and document closure rationale or pipeline cleanup. |
| End-of-support component with no specific CVE yet. | Accumulating risk and no security fixes available. | Plan upgrade/replacement with deadline and interim mitigations. |

### 3.5. Remediation SLAs Must Follow Organizational Policy

Remediation SLAs can be set by critical/high/medium/low tiers, but the numbers must be approved by the organization and aligned with legal, contractual, and threat-model requirements. Do not apply a single generic SLA across all workloads. Actively exploited vulnerabilities or those impacting control planes may require out-of-band patching outside standard cycles.

## 4. Patch Management Process

Patch management is a continuous lifecycle from discovery through deployment and verification. The goal is not merely installing updates, but proving the right assets received the patch without introducing uncontrolled regressions.

### 4.1. Steps in the Patch Lifecycle

1. **Discover:** detect advisories, CVEs, patch releases, or vendor notices.
2. **Identify:** map affected components/versions to assets, artifacts, and owners.
3. **Assess:** verify applicability, exploitability, exposure, and business impact.
4. **Prioritize:** classify urgency and remediation deadlines per policy.
5. **Plan:** choose patch, upgrade, mitigation, or replacement; identify dependencies and maintenance windows.
6. **Test:** test in representative environments for compatibility, performance, and security.
7. **Approve:** review changes, rollback/recovery plans, and obtain authorized sign-off.
8. **Deploy:** roll out in batches/canaries or waves, monitoring health and guardrails.
9. **Verify:** confirm actual running versions, re-scan, run functional tests, and check configurations.
10. **Close:** store evidence, update inventory, and close findings once completion criteria are met.

### 4.2. Verifying Applicability Before Patching

A CVE may apply only to specific versions or configurations. Before creating a change:

- Confirm the actual vendor/product/version/build.
- Check architecture/OS/edition and package source.
- Read advisories for affected ranges and fixed versions.
- Check whether the vulnerable module/plugin/function is enabled.
- Determine if the dependency is version-pinned by another package.
- Verify the patch is available on the active support channel.
- Check whether the vendor backported the security fix without changing the upstream version string in the usual way.

Never close a finding simply because a scanner stopped alerting after a version string change. Require package metadata, vendor advisories, or scan evidence sufficient to verify the fix.

### 4.3. Testing Patches

Test depth depends on blast radius and component type. It may include:

- Build/install validation and dependency resolution.
- Application unit/integration/contract tests.
- Startup, readiness, liveness, and health checks.
- Database migration compatibility and backup/restore readiness if schemas change.
- TLS/authentication, certificate, permission, and audit tests.
- Load/performance tests for runtimes, databases, or network components.
- Failover/restart tests and compatibility with agents/sidecars.
- Re-running security scans and checking related findings.

For emergency patches addressing active exploitation, testing may be abbreviated, provided skipped scope, risk mitigations, and risk-acceptance sign-off are explicitly recorded. Urgency does not mean abandoning deployment controls altogether.

### 4.4. Wave-Based Rollouts

Instead of patching the entire fleet simultaneously, divide rollouts into waves:

- Lab/dev: verify installation and basic compatibility.
- Staging/pre-production: integration testing with production-like configurations.
- Canary/small wave: deploy to a small fraction of production workloads.
- Broad wave: expand across zones/clusters/regions.
- Completion: verify the full inventory and address asset exceptions.

In each wave, define asset count or percentage, observation period, SLI/health guardrails, and stop conditions. Ensure canaries represent key workload types, hardware, regions, and traffic patterns.

### 4.5. Handling Failed Patches or Regressions

If a patch causes failures:

- Halt subsequent waves and preserve evidence.
- Identify updated vs. un-updated assets/versions.
- Evaluate whether packages/images can roll back or require a forward-fix.
- Check whether database/schema/data migrations are reversible.
- Isolate failing components if security or availability is impacted.
- Trigger incident/change processes and notify owners.
- Resume only after root cause, workarounds, and guardrails are reviewed.

Do not mechanically roll back a security patch if doing so returns the system to an exploitable state. If rollback is necessary due to regression, put compensating controls, exposure limits, and a replacement fix deadline in place.

## 5. Managing Secure Configuration Baselines

A secure configuration baseline is the minimum set of organization-approved settings for an OS, runtime, database, network component, or workload. Baselines keep environments consistent and eliminate insecure defaults.

### 5.1. Baseline Sources

Baselines can draw from:

- CIS Benchmarks or hardening guides matching the product/version.
- Vendor security guides and secure deployment documentation.
- Internal policies and organizational control requirements.
- Applicable industry standards or regulations.
- The service's threat model and architecture.

Do not blindly apply every control from a benchmark. Some settings may conflict with availability, compatibility, or business needs. Every deviation must be evaluated, justified, and approved.

### 5.2. Configuration Areas to Check

| Area | Configurations to Review |
|---|---|
| Identity/access | MFA for admins, least privilege, service identities, local accounts, sudo/admin membership, break-glass. |
| Network | Inbound/outbound allowlists, management plane isolation, segmentation, egress restrictions, and exposed ports. |
| Transport security | TLS versions/ciphers, certificate validation, mTLS where needed, SSH policies, and weak protocols. |
| OS/runtime | Unused services, packages, modules, debug endpoints, compiler/runtime flags, and secure boot if applicable. |
| Application | Debug mode, default accounts, verbose errors, CORS, security headers, session cookies, and upload limits. |
| Database | Network binding, authentication, encryption, auditing, role separation, default schemas/users, and backup access. |
| Container/orchestrator | Non-root, read-only filesystems where appropriate, capability drops, seccomp, resource limits, image sources, and admission policies. |
| Logging/audit | Security events, retention, time sync, log access, and protection against modification/deletion. |
| Secrets/keys | Secret manager, rotation, access scope, encryption key policies, and no hardcoded secrets. |
| Resilience | Backups, restores, failover, patch recovery, and monitoring of critical controls. |

### 5.3. Baselines Must Have Owners and Versions

Each baseline should include:

- ID/version and applicable platform type.
- Control IDs, descriptions, and enforcement levels.
- Desired values/settings or verification logic.
- Rationale and mitigated risks.
- Automated or manual implementation instructions.
- Compliance verification methods and evidence sources.
- Permitted exceptions, owners, and expiration dates.
- Review dates and approvers.

A baseline is not a static configuration file. It must be reviewed whenever vendors change security recommendations, service architectures evolve, or incidents reveal current controls are insufficient.

### 5.4. Abbreviated Baseline Example

```yaml
baseline:
  id: linux-production-v4
  platform: linux-server
  version: 4
  controls:
    - id: LNX-SSH-01
      requirement: prohibit-password-authentication-for-admin
      severity: high
      verification: sshd-effective-config
    - id: LNX-SSH-02
      requirement: restrict-management-access-to-approved-network
      severity: critical
      verification: firewall-and-network-policy
    - id: LNX-AUD-03
      requirement: enable-security-audit-events
      severity: high
      verification: audit-policy-and-event-test
    - id: LNX-PKG-04
      requirement: supported-security-patched-release
      severity: high
      verification: package-inventory-and-advisory-check
  owner: platform-security
  approved_at: "2026-11-15"
```

This illustrates structure only. Specific configuration values must align with the OS, vendor guidance, and internal policy. Never copy one baseline across all distributions or environments.

## 6. Configuration Drift and Verifying Effective State

Configuration drift occurs when runtime configurations diverge from the approved baseline or desired state. Drift can stem from manual changes, buggy automation, package updates, cloud console edits, secret rotations, or cross-environment differences.

### 6.1. Forms of Drift

- One host runs a different SSH/TLS policy than the rest of the fleet.
- Security groups or firewalls open extra ports outside change records.
- Containers run privileged or use different image tags than manifests declare.
- Database auditing stays disabled after maintenance.
- Secret/certificate rotations fail to apply to certain replicas.
- Debug endpoints are left enabled in production.
- Agents or runtimes get downgraded during rollbacks.
- Baselines update while scanners continue checking against old versions.

### 6.2. Desired State vs. Effective State

Desired state is the configuration declared in IaC, policies, or deployment manifests. Effective state is the actual configuration actively used by the running process/service. The two can differ due to precedence, defaults, environment variables, runtime reloads, or manual edits.

To verify, reconcile:

1. Baseline version and applicable controls.
2. Desired configuration in repositories or control planes.
3. Effective configuration at runtime.
4. Scanner/compliance agent results.
5. Audit/change history explaining recent modifications.

Never conclude compliance merely because Git config files look right if processes have not reloaded or another config source overrides the values.

### 6.3. Detecting and Handling Drift

Use policy-as-code, configuration management, cloud config rules, endpoint compliance agents, or scheduled scans. When drift is detected:

- Identify the violated control and asset scope.
- Verify whether drift is an unauthorized change, an approved change, or a false positive.
- Assess exposure and impact.
- If safe, bring the asset back to baseline via controlled automation.
- If a different setting must persist, create a time-bound exception.
- Re-scan and verify the effective state.
- Save evidence and update owners.

Do not enable auto-remediation for every control. Changing firewalls, database parameters, or authentication can disrupt services. Controls with large blast radius require dry-runs, approvals, canaries, and rollback plans.

## 7. Managing End-of-Support Components (EOL/EOS)

EOL (End of Life) and EOS (End of Support) are lifecycle milestones published by vendors or the organization. Exact meanings vary by product: security updates may stop, bug fixes may stop, only paid extended support may remain, or the service may be discontinued.

### 7.1. Distinguishing Lifecycle Milestones

| Milestone | Common Meaning | What to Check |
|---|---|---|
| End of sale | No longer sold new. | How long are existing deployments still supported? |
| End of maintenance | Regular updates cease. | Is there a security-only channel or extended maintenance? |
| End of security support | No further vendor security patches. | Must upgrade or replace before this date. |
| End of support | Vendor support ends per contract/policy. | Are hotfixes, technical assistance, or workarounds still available? |
| End of life | Product reaches end of lifecycle per vendor notice. | Determine exact date and scope of impact. |
| Deprecation | API/feature announced for future removal. | Are there a migration path and deadline? |

Do not use these terms interchangeably if a vendor defines them specifically. Record the vendor advisory URL/reference, announcement date, effective date, and the organization's support tier.

### 7.2. Why EOL Is an Operational Risk

- No new security patches when vulnerabilities are discovered.
- No vendor support during incidents or data corruption.
- Newer dependencies may drop compatibility with old runtimes.
- Compliance/audits may reject components outside support windows.
- Harder to hire skilled staff or find compatible parts/agents.
- Scanners may stop accurately identifying old versions.
- Post-incident recovery can fail if old images/packages are no longer downloadable.

An EOL component is not necessarily exploited immediately, yet risk grows over time while remediation options shrink. Maintain a retirement or upgrade plan rather than letting EOL components linger indefinitely.

### 7.3. Building an EOL Register

| Component | Current Version | Support End | Criticality | Owner | Target Replacement | Status |
|---|---|---|---|---|---|---|
| Linux distribution A | Release X | YYYY-MM-DD | Critical | Platform team | Supported release Y | Planned |
| Java runtime | Major version N | YYYY-MM-DD | High | Application team | Supported LTS version | Testing |
| Database engine | Major version M | YYYY-MM-DD | Critical | Data platform | Supported major version | In progress |
| Agent/plugin | Version P | YYYY-MM-DD | Medium | Security operations | Supported release | Scheduled |

This is an example. Actual records need vendor, edition, support contract, region, dependencies, migration complexity, interim mitigations, and evidence links.

### 7.4. Planning Upgrades/Replacements

Plans should include:

- Accountable owner and sponsor.
- Supported target version and verified support window.
- Compatibility checks with applications, libraries, drivers, agents, and data formats.
- Migration paths, downtime requirements, or rolling upgrade capabilities.
- Capacity, license, infrastructure, and cost estimates.
- Test plans, backup/restore plans, and rollback/forward-fix strategies.
- Wave scheduling by workload and criticality.
- Milestones ahead of the EOL date—do not wait until the final day.
- Confirmation that old components are removed from production, build pipelines, and recovery images.

### 7.5. When Replacement Cannot Happen Before EOL

If technical or business constraints block timely replacement, record an exception:

- Reason upgrade/replacement is not yet possible.
- Specific asset/version and environment.
- Data, exposure, and business impact.
- Known vulnerabilities and exploitability.
- Compensating controls: network isolation, allowlists, virtual patching, privilege restrictions, monitoring, or disabled features.
- Authorized person accepting residual risk.
- Owner, budget, and migration milestones.
- Exception expiration date and re-evaluation conditions.

Compensating controls only have value if implemented and tested. For example, "behind a firewall" is insufficient if the firewall still allows unnecessary sources or alternative paths reach the service. An exception does not make an EOL component compliant; it records a time-bound risk acceptance.

## 8. Protecting Dependencies in Build and Release

Vulnerabilities can hide in direct or transitive dependencies. You must know which packages enter production artifacts and which exist solely for build/test.

### 8.1. Software Bill of Materials (SBOM)

An SBOM is an inventory of software components inside an artifact or product, typically listing packages, versions, suppliers, and dependency relationships. Formats like SPDX or CycloneDX can be used depending on the pipeline.

SBOMs help when:

- A new CVE is disclosed and affected artifacts must be located.
- A dependency is pulled in transitively via a framework.
- Verifying whether a component is actually inside a production image.
- Assessing licenses, provenance, or supply-chain risks.
- Linking findings to build IDs and deployments.

SBOMs must bind to artifact digests to avoid confusion when tags change. They must also be generated from actual build outputs; dependency declarations in source code do not always reflect final packages after shading, bundling, or image assembly.

### 8.2. SCA and Reachability

Software Composition Analysis (SCA) detects dependencies and vulnerabilities. Results may include packages unreachable at runtime or present only in test scopes. Reachability analysis helps prioritize, but should not be used to dismiss findings without understanding tool methodology and limits.

When handling findings:

- Cross-reference SBOMs against actual packages.
- Identify dependency paths and pulled-in versions.
- Check whether vulnerable code paths/functions are invoked.
- Check whether the package is bundled into the final artifact.
- Verify fixed versions and compatibility.
- Re-scan artifacts after rebuilding.

### 8.3. Base Images and Immutable Deployments

Container images can contain outdated OS packages and runtimes even when application code is new. Build pipelines should:

- Use base images from approved registries pinned by version/digest.
- Rebuild periodically whenever base images receive security updates.
- Scan images and generate SBOMs for final artifacts.
- Avoid installing unnecessary packages and run processes with low privileges.
- Sign artifacts or verify provenance per policy.
- Deploy by digest or immutable reference.
- Track running workloads to detect where old images persist.

With immutable infrastructure, do not manually patch running containers and leave drift behind. Update the Dockerfile/base image, build a new artifact, scan, test, and roll out through the pipeline; then replace old instances.

### 8.4. Build Pipelines Also Need Patching

Runners, build plugins, package managers, compilers, signing tools, and registry credentials are all critical assets. A compromised pipeline can produce malicious artifacts even if production hosts are patched. Inventories and patch policies must encompass CI/CD infrastructure, build images, and dependency resolution tools.

## 9. Emergency Patching and Actively Exploited Vulnerabilities

Some vulnerabilities cannot wait for routine maintenance windows, especially when vendors or authorities confirm active exploitation.

### 9.1. Emergency Response Process

1. Confirm advisory, affected versions, and asset scope.
2. Assess exposure, exploit evidence, business criticality, and blast radius.
3. Notify security incident lead, service owner, and on-call.
4. If no patch is ready, apply verified interim mitigations.
5. Prepare patches/upgrades and minimal tests matched to urgency.
6. Approve emergency change via organizational workflow.
7. Roll out in small waves, monitoring health and security signals.
8. Re-scan, verify versions, and check for signs of compromise.
9. Remove interim mitigations once patches are verified and no longer needed.
10. Save timelines, evidence, exceptions, and post-incident reviews.

### 9.2. Interim Mitigations

Mitigations may include disabling vulnerable features, restricting endpoints, blocking traffic, disabling modules, tightening privileges, isolating hosts, or virtual patching via WAF/IPS. Functional impact and bypass potential must be evaluated.

Mitigations do not replace permanent patches once vendors release fixes. Assign an owner and expiry to mitigations; track removal after remediation completes.

### 9.3. Checking for Signs of Exploitation

If a vulnerability is actively exploited, patching alone is insufficient. Coordinate with security to inspect:

- Authentication/access logs and unusual process/network activity.
- File integrity, persistence, account/key creation, and privilege escalation.
- Web/application logs for suspicious request patterns.
- Secret access, data exfiltration, and policy changes.
- Artifacts/images or hosts for signs of tampering.

If signs of compromise appear, trigger incident response; do not treat upgrading a version as proof the system is clean.

## 10. Exception Governance and Risk Acceptance

Not every patch or hardening control can be applied immediately. However, exceptions must be governed as time-bound risk decisions rather than informal notes.

### 10.1. Exception Record Contents

- Finding/control ID and affected assets/versions.
- Reason immediate remediation is not possible.
- Risk assessment: likelihood, impact, exposure, and business consequences.
- Known exploits/CVEs and vulnerable scope.
- Implemented compensating controls and verification methods.
- Residual risk after mitigations.
- Risk owner and authorized approver.
- Remediation plan, milestones, budget, and dependencies.
- Expiration date and early review triggers.

### 10.2. Do Not Self-Approve Risk

Engineers deploying patches can supply technical facts, yet are not automatically authorized to accept business risk. Approvals must follow organizational risk governance with appropriate involvement from service owners, security, and business decision owners.

### 10.3. Exceptions Must Be Reviewed

Review when:

- New exploits emerge or vulnerability severity changes.
- Exposure or asset criticality changes.
- Compensating controls stop operating.
- Vendors release new patches or migration paths.
- Exceptions near expiration.
- Services change owners or move into production scope.

Do not auto-renew solely because migration is unfinished. Renewals require updated risk assessments and authorized decisions.

## 11. Post-Remediation Verification and Evidence

A finding may be closed only when evidence demonstrates the actual state has changed or risk has been handled through an approved process.

### 11.1. Verifying Patch Levels

- Check installed packages/versions/builds on assets.
- For containers, match image digests and SBOMs.
- For managed services, check engine versions/patch levels via control planes or provider evidence.
- Confirm reboots/restarts or reloads completed if required by the patch.
- Check the entire fleet, including offline nodes, autoscaling templates, and recovery images.
- Re-scan using updated data feeds and confirm findings no longer apply.

### 11.2. Verifying Secure Configurations

- Run compliance scans against the right baseline version.
- Check effective configurations, not merely desired config files.
- Test access/network policies and security events appropriately.
- Confirm drift is remediated or covered by an active exception.
- Re-check configurations after restarts/rollouts to ensure nothing overwrote them.

### 11.3. Verifying EOL Remediation

- Assets run supported versions or have been replaced.
- No old instances remain in production, autoscaling groups, standby, or disaster recovery sites.
- Build pipelines and base images no longer pull EOL components into new artifacts.
- Monitoring/inventories no longer report old versions outside approved exceptions.
- Vendor support status and support contracts for target versions are confirmed.

### 11.4. Closing Findings

A finding can be closed when:

- Patches/upgrades are deployed across the full asset scope with version evidence.
- Post-remediation scans/validations pass.
- No unresolved regressions or operational risks remain.
- Exceptions are closed if remediation is complete.
- Inventories, baselines, and release records are updated.
- Appropriate reviewers or owners confirm the results.

If only part of the fleet is patched, do not close the finding globally. Document patched assets, remaining assets, reasons, and deadlines.

## 12. Operational Security Readiness Process Before ORR

### Step 1: Lock Production Scope

List services, environments, regions, accounts, workloads, data stores, dependencies, and control planes. Define which components fall inside ORR scope.

### Step 2: Gather Inventory and SBOMs

Collect asset inventories, packages/versions, base images, runtimes, dependency trees, and SBOMs. Link artifact digests to deployments and owners.

### Step 3: Check Lifecycle and Support Status

Cross-check vendor lifecycles, EOL/EOS, deprecations, and support contracts. Build an EOL register for unsupported or soon-to-be-unsupported components.

### Step 4: Scan and Prioritize Vulnerabilities

Combine vendor advisories, scanners, CVEs/CVSS, exploitation evidence, exposure, criticality, and reachability. Create remediation plans or exceptions.

### Step 5: Define Patch Baselines

Document target patch levels, sources, fixed versions, dependencies, and remediation SLAs. Establish emergency paths for actively exploited vulnerabilities.

### Step 6: Review Secure Configuration Baselines

Select appropriate benchmarks/policies, and check identity, network, TLS, OS, application, database, container, logging, and secrets. Record deviations.

### Step 7: Test and Approve

Run compatibility/security tests, backup/restore checks if relevant, and review blast radius, rollout waves, and rollback/forward-fix plans.

### Step 8: Deploy and Verify

Roll out in waves, checking health/SLIs, actual versions, re-scans, and compliance state. Halt if guardrails fail.

### Step 9: Handle Exceptions/EOL Gaps

Document risk owners, compensating controls, expiry, target versions, and milestones. Enter significant gaps into the ORR decision log.

### Step 10: Hand Off and Maintain

Update inventories, runbooks, dashboards, owners, patch cadences, advisory watches, and emergency response workflows.

## 13. End-to-End Example: Preparing Checkout Service for Production

Suppose Checkout Service runs on Kubernetes using a Java runtime, managed PostgreSQL database, Redis, a message broker, and payment libraries.

### 13.1. Inventory and Dependencies

The team links:

- Checkout image digest with SBOM and source commit.
- Base image OS with package inventory and support channel.
- Java runtime version with vendor support dates.
- PostgreSQL engine version and provider maintenance windows.
- Redis/broker versions, TLS modes, and authentication policies.
- Payment SDK versions, dependency trees, and API contracts.
- Cluster node OS/kernel, ingress controllers, and security agents.

Each component has a technical owner and service owner; managed components also include provider support references.

### 13.2. Vulnerability Assessment

SCA detects a high-severity advisory in a transitive library within the Payment SDK. The team verifies the version in the SBOM, dependency path, and whether code paths invoke the affected feature. Security checks exploit evidence and endpoint exposure. Results bind to the exact artifact digest, not merely the package name.

### 13.3. Patching and Rollout

The team updates the dependency and base image, rebuilds the image, generates a new SBOM, and re-scans. They test checkout, payment sandbox, database connections, TLS, and performance. They roll out a canary, monitoring error rates, latency, and payment failures before expanding.

### 13.4. Configuration Baseline

The team verifies pods do not run privileged, service accounts have only needed rights, ingress exposes only required routes, the database is non-public, TLS/certificates are valid, audit logs ship to central storage, and secrets come from the secret manager. Compliance scans verify effective state post-deploy.

### 13.5. EOL and Exceptions

A node image reaches end of support in the upcoming cycle. The team logs an EOL register entry with owner and replacement date, confirming autoscaling templates and disaster recovery node pools will adopt the new image. If replacement cannot finish before the deadline, an exception requires compensating controls and approval per risk policy.

## 14. Evidence to Retain in ORR Records

| Group | Evidence | What Reviewers Must Verify |
|---|---|---|
| Asset inventory | CMDB/cloud inventory, package lists, and owners. | In-scope assets are identified with accountable owners. |
| SBOM/provenance | SBOMs by artifact digest, build IDs, and signatures/provenance. | Deployed dependencies can be definitively identified. |
| Vulnerabilities | Scanner reports, advisories, CVEs/CVSS, exploit evidence, and triage. | Findings are assessed in context and prioritized. |
| Patch status | Installed versions, fixed versions, change records, and post-scans. | Patches applied to the right assets and verified. |
| Secure baseline | Baseline ID/version, control results, and effective configs. | Actual configurations meet standards or have approved deviations. |
| Drift | Compliance scans, desired/effective comparisons, and remediation records. | Drift is detected and resolved under control. |
| EOL register | Vendor lifecycle references, affected assets, owners, and migration plans. | Components are supported or gaps have valid plans/approvals. |
| Exceptions | Risk assessments, compensating controls, approvals, and expirations. | Residual risk is accepted with authority and time limits. |
| Rollout validation | Canary/wave results, health/SLIs, and rollback plans. | Patches/hardening did not introduce unacceptable regressions. |
| Operations | Runbooks, patch cadences, advisory watches, and escalations. | On-call staff know how to handle urgent vulnerabilities and drift. |

Evidence requires source, timestamp, environment, asset/artifact ID, scanner/tool version, executor, reviewer, and limitations. Do not place secrets, private keys, credentials, or sensitive payloads in ORR records.

### 14.1. Sample Vulnerability Remediation Record

```yaml
finding:
  id: VULN-CHECKOUT-001
  component: payment-sdk-transitive-library
  affected_version: "2.4.x"
  fixed_version: "2.4.8"
  advisory: "vendor-security-advisory-reference"
  cvss: 8.1
  exploitation_status: not_confirmed
  exposure: internet_facing_application_path
  asset_scope:
    - artifact_digest: sha256:checkout-image-digest
      environment: production
  owner: checkout-service-owner
  priority: high
  remediation:
    method: dependency_upgrade_and_rebuild
    change_id: CHG-SEC-2026-041
    target_date: "2026-12-10"
  verification:
    sbom_updated: true
    post_scan: passed
    functional_test: passed
  status: remediated
```

This is an illustrative template. CVSS, exploitation status, target date, and priority must come from actual assessment sources; do not copy sample values into real findings.

### 14.2. Sample EOL Exception

```yaml
eol_exception:
  id: EXC-PLATFORM-014
  component: legacy-runtime
  version: "vendor-version"
  support_end_date: "2026-09-30"
  affected_assets:
    - legacy-reporting-worker
  business_reason: "replacement requires data-format migration"
  risk_owner: reporting-service-owner
  compensating_controls:
    - isolated_network_segment
    - restricted_service_identity
    - enhanced_security_monitoring
  remediation_plan:
    target: supported-runtime
    milestone: "migration rehearsal"
    target_date: "2027-01-15"
  approved_by: designated-risk-authority
  expires_at: "2026-12-31"
```

This is an illustrative structure. Real exceptions must specify assets, exposure, residual risk, compensating control verification, decision authority, and expiration date.

## 15. Common Mistakes

**Scanning CVEs without an asset inventory.** Findings lack workload/owner mapping and cannot be tracked to closure. Link scanners, SBOMs, deployments, and assets.

**Prioritizing solely by CVSS.** An actively exploited flaw on an internet-facing service can be more urgent than a high-score unreachable finding. Evaluate exposure and exploitation context.

**Patching only the OS while ignoring dependencies and base images.** Application artifacts can still bundle vulnerable libraries. Scan SBOMs and final images.

**Trusting image tags as immutable.** Tags can move to different digests. Deploy and verify by digest.

**Checking only Git config files.** Runtimes may pull overrides from env vars, secrets, or external config sources. Verify effective state.

**Applying benchmarks unselectively.** Controls can break compatibility or availability. Evaluate per platform and document authorized exceptions.

**Treating EOL components as findings that can wait indefinitely.** Losing security updates creates accumulating risk. Establish migration plans, deadlines, and compensating controls.

**Upgrading versions without checking support windows.** Target versions might also be nearing end of support or restricted to specific editions. Verify vendor lifecycles and contracts.

**Rolling back security patches after regression without mitigations.** Systems can return to exploitable states. Restrict exposure and set a deadline for a replacement fix.

**Closing findings based on deployment status.** Deployment success does not prove every asset received the patch. Scan and check actual versions across the fleet.

**Auto-remediating all drift.** Network/auth/database changes can cause outages. Classify controls, test changes, and use approvals/canaries appropriately.

**Granting exceptions without expiration.** Accepted risks become permanent. Enforce expiration dates, owners, and review triggers.

## 16. Acceptance Criteria for Operational Security

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| SEC-INV-01 | Assets, runtimes, dependencies, and owners in production scope are inventoried. | Inventory linking workloads, artifacts, and owners. |
| SEC-SBOM-02 | Production artifacts have SBOMs bound to immutable digests. | SBOMs, build provenance, and deployment manifests. |
| SEC-VULN-03 | Vulnerabilities are verified for applicability and prioritized by context. | Advisories, scan results, exposure/reachability assessments, and triage. |
| SEC-PATCH-04 | Critical/high patches per policy are applied or covered by approved exceptions. | Version evidence, change records, and post-scans. |
| SEC-BASE-05 | Secure configuration baselines have versions, owners, and control results. | Baseline docs/policies and compliance reports. |
| SEC-DRIFT-06 | Configuration drift is detected, remediated, or managed under exceptions. | Desired/effective comparisons and remediation records. |
| SEC-EOL-07 | Production components are supported or have valid EOL exceptions and migration plans. | Vendor lifecycle references, EOL register, and approvals. |
| SEC-ROLL-08 | Patch rollouts include tests, waves, health guardrails, and recovery plans. | Test results, canary metrics, and change evidence. |
| SEC-EXC-09 | Exceptions have risk owners, compensating controls, approvals, and expirations. | Risk acceptance records and control validations. |
| SEC-OPS-10 | Patch cadences, advisory monitoring, runbooks, and escalations exist. | Operating procedures, alert routing, and exercise records. |

Remediation SLA thresholds, baseline controls, and EOL exception durations must follow organizational policy, contracts, and service risk. Do not treat example numbers in this lesson as universal rules. Criteria pass only when evidence applies to actual production assets, artifact digests, versions, and effective configurations.

## 17. Pre-ORR Practical Checklist

- [ ] Inventory covers OS, runtimes, libraries, base images, databases, networks, agents, firmware, and managed services.
- [ ] Every asset has an owner, version, location, exposure, and support status.
- [ ] SBOMs are generated for production artifacts and linked to digests/deployments.
- [ ] Vulnerability scans include clear sources, timestamps, and scopes.
- [ ] Findings are verified for affected versions, reachability, exposure, and exploitation evidence.
- [ ] Prioritization accounts for criticality, privilege, business impact, and mitigations.
- [ ] Patch plans include fixed versions, dependencies, tests, approvals, rollout waves, and recovery paths.
- [ ] Critical/high patches are verified post-deploy or covered by valid exceptions.
- [ ] Secure configuration baselines have versions, owners, and control mappings.
- [ ] Effective configurations—not just desired state—have been verified.
- [ ] Configuration drift is detected and has a remediation/exception workflow.
- [ ] EOL/EOS/deprecations are reconciled against vendor lifecycles and support contracts.
- [ ] EOL components have migration/replacement plans, owners, and milestones.
- [ ] Exception compensating controls are tested and have expiration dates.
- [ ] Build runners, registries, deployment agents, and pipeline dependencies are included in scope.
- [ ] Canaries/waves define health checks, SLIs/SLOs, and stop criteria.
- [ ] Patch regressions have rollback/forward-fix plans without leaving uncontrolled security exposure.
- [ ] Post-patch scans, version checks, and compliance scans are complete.
- [ ] Emergency patch, vulnerability response, and drift remediation runbooks are reviewed.
- [ ] Evidence includes sources, timestamps, asset/artifact IDs, owners, and reviewers.

A service is operationally security-ready when the team knows exactly which components are running, can determine which artifacts and workloads are affected by vulnerabilities, patches according to risk, keeps effective configurations within approved baselines, and maintains replacement plans for unsupported components. Inventories, patch states, configuration compliance, and EOL exceptions must be maintained across the service lifecycle so ORR reflects live production state, not just release-day state.
