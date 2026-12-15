# Dependency Patching

## Learning Objectives

After this lesson, you will be able to:

- Explain dependency patching and its role in hardening controls and the software supply chain.
- Inventory direct and transitive dependencies, OS packages, runtimes, base images, plugins, native libraries, and firmware.
- Collect and verify advisories from vendors, maintainers, and vulnerability intelligence sources.
- Prioritize patches based on severity, exploit evidence, reachability, exposure, asset criticality, and blast radius.
- Distinguish patches, minor/major upgrades, backports, replacements, and temporary mitigations.
- Manage lockfiles, version pinning, package registries, and dependency graphs.
- Test compatibility, security regressions, and deployment impacts prior to rollout.
- Design emergency patch processes for zero-days or actively exploited vulnerabilities.
- Execute canary/staged rollouts, controlled rollbacks, and runtime artifact verification.
- Manage exceptions, residual risk, patch SLAs, and continuous monitoring.

## 1. What Is Dependency Patching?

**Dependency patching** is the process of updating or replacing software components to fix vulnerabilities, security flaws, or critical defects in dependencies used by a system. Dependencies include application libraries, frameworks, runtimes, OS packages, native libraries, plugins, container base images, build tools, agents, or firmware.

Modern applications rely on numerous externally developed components. A vulnerability in a transitive dependency or OS package can still affect an application even when developers never call that component's APIs directly. Therefore, patching must rely on actual inventories of source, artifacts, and runtime.

Dependency patching is part of **hardening controls** because it eliminates or mitigates known weaknesses in system components. The process does not end when a pull request is merged; new artifacts must be built, scanned, signed, deployed, and verified as running the fixed version in live workloads.

### 1.1. Patching vs. rebuilding

Rebuilding creates a new artifact from existing inputs. If dependency lockfiles, base images, and package sources remain unchanged, a rebuild may still contain the old vulnerability. Patching must update the dependency or apply a verified security fix.

### 1.2. Patching vs. mitigation

Patching fixes the component or moves to a fixed release. Mitigations—such as disabling a feature, blocking a route, isolating a process, or adding a WAF rule—reduce exploitability while the root cause remains. When patching is delayed, document an owner, expiration, and residual risk.

### 1.3. Dependency scope

Dependencies do not reside solely in package manifests. They can be vendored, statically linked, installed from OS repositories, baked into images, loaded dynamically at runtime, or managed by platforms/vendors. Inventories must cover actual artifacts and deployments.

## 2. Inventorying Dependencies and Affected Assets

Patching is effective only when you know which components are used and where.

### 2.1. Dependency categories

- Direct and transitive application packages.
- Frameworks, plugins, and extensions.
- Language runtimes and application servers.
- OS packages, shared libraries, and native dependencies.
- Container base images and sidecar images.
- Compilers, build tools, and CI runner images.
- Database engines, agents, and appliance software.
- Firmware and embedded components.
- Vendor/managed service components under shared responsibility.

### 2.2. Inventory fields

For each component, record:

- Name, version, and package identifier.
- Supplier/publisher and source registry.
- Direct/transitive/vendored/native classification.
- Repository, service, image digest, and environment.
- Dependency path and consumers.
- Runtime/build/test usage.
- Owner and business criticality.
- EOL/support lifecycle.
- SBOM, scan timestamp, and advisory status.
- Remediation target version and patch deadline.

### 2.3. Artifact and runtime inventory

Manifests show declared or build-resolved dependencies. Image scans and binary analyses uncover packaged components. Runtime inventories confirm which artifacts are actually running. Never treat updating a manifest as proof that production is patched.

### 2.4. Multiple versions of the same component

One system may ship multiple versions inside bundles, plugins, sidecars, or dependency trees. Identify every version and consumer. Updating a package in the main module does not guarantee duplicate copies vanished.

## 3. Advisories and Vulnerability Intelligence

Patch information arrives from multiple sources and evolves over time.

### 3.1. Advisory sources

- Vendor security advisories.
- Package maintainers and release notes.
- Linux distribution security trackers.
- CVE records and vulnerability databases.
- Known Exploited Vulnerabilities (KEV) catalogs.
- Trusted threat intelligence and exploit monitoring.
- SBOM/SCA platforms and registry scanners.

### 3.2. Information to verify

- CVE/advisory ID and affected product.
- Affected version range.
- Fixed version or backport release.
- Vulnerability class and exploitation prerequisites.
- Exploit availability or evidence of active exploitation.
- Vendor-confirmed workarounds and mitigations.
- Support status and end-of-life.
- Publication date, update date, and source.

### 3.3. Vendor backports

Distributions may backport security fixes into package versions carrying lower upstream version numbers. Naive version comparisons produce false positives. Cross-check package releases, changelogs, and distribution/vendor advisories.

### 3.4. Evolving advisories

Affected ranges, severity, and exploit status can shift as new research emerges. Store timestamps and refresh findings; never treat stale scan results as current state.

## 4. Risk-Based Patch Prioritization

Do not process dependencies strictly in version order or descending CVSS order.

### 4.1. Prioritization factors

- CVSS severity and vector.
- EPSS or exploit probability signals.
- KEV or active exploitation.
- Public exposure and reachable code paths.
- Process privileges and data sensitivity.
- Asset criticality and blast radius.
- Patch availability and compatibility.
- Number of affected services/images/environments.
- Mitigation feasibility and deployment lead time.

### 4.2. Reference priority table

| Level | Scenario | Action |
|---|---|---|
| Emergency | KEV/active exploit, public-facing or high-privilege component | Incident/change process, mitigate and patch immediately |
| High | High severity, reachable, processes untrusted input | Short-term patch, clear owner and deadline |
| Medium | Vulnerability present yet exposure/reachability is limited | Schedule patch, test, and monitor |
| Monitor | Affected conditions unconfirmed or component absent from artifacts | Gather evidence and recheck |

Specific SLAs must align with organizational policy, legal requirements, and incident evidence.

### 4.3. Avoid mechanical score addition

CVSS, EPSS, and KEV are distinct signals. Combine them with exposure, reachability, and business impact rather than summing them into an arbitrary composite score. Record rationale and uncertainty.

### 4.4. Patch waves

Organize patch waves by criticality, environment, service family, or dependency owner. Prioritize shared components impacting multiple products, using canaries to avoid widespread outages.

## 5. Verifying Patch Sources and Artifact Integrity

Patches from untrusted sources can introduce supply-chain risks.

### 5.1. Trusted sources

Use vendor/maintainer channels or package registries approved by the organization. Verify publisher, namespace, package identity, and release channel. Avoid pulling binaries from unverified mirrors.

### 5.2. Integrity

Verify checksums, signatures, or package metadata per ecosystem mechanisms. Never rely on a checksum fetched from the same untrusted source as independent proof.

### 5.3. Provenance

Record source repository, release version, build provenance, signer, and artifact digest where available. For containers, pin base image digests and promote the exact scanned image digest.

### 5.4. Registry controls

Restrict who can publish, overwrite, or delete packages. Use private proxies/mirrors and audit upstream changes where appropriate.

### 5.5. Never tamper with version metadata

Never alter package versions or metadata solely to silence scanner findings. For vendor backports, use proper advisories and evidence to demonstrate the fixed state.

## 6. Choosing Patch, Upgrade, Backport, or Replacement

Not every vulnerability has the same remediation path.

### 6.1. Security patches

Patches typically fix a specific defect within the same release branch. Check release notes, fixed versions, and dependency constraints.

### 6.2. Minor/major upgrades

Minor or major upgrades may introduce API/behavior changes. Assess breaking changes, runtime requirements, schema migrations, and deprecations.

### 6.3. Backports

Use vendor-verified backports for supported branches when major upgrades are not yet feasible. Document the exact package release and verification source.

### 6.4. Replace or remove

If a component is EOL, unpatched, or unneeded, replace or remove it. Evaluate consumers, licenses, compatibility, and migration paths.

### 6.5. Temporary mitigations

When patching cannot happen immediately, disable features, restrict inputs, block routes, isolate processes, or restrict egress. Mitigations require testing, an owner, an expiration, and a patching plan.

## 7. Dependency Graphs and Impact Analysis

Upgrading one dependency can affect multiple consumers or cascade other changes.

### 7.1. Dependency paths

Document the direct package pulling in the component, resolved versions, and consuming services. Identify parent dependencies needing updates or safe overrides.

### 7.2. Multiple versions

Inspect lockfiles, resolved trees, bundled assets, native libraries, and final artifacts. Never mark patching complete while a vulnerable copy remains packaged or loaded.

### 7.3. Shared dependencies

A common library may appear across numerous services. Use SBOMs and artifact inventories to determine scope, owners, and rollout order.

### 7.4. Compatibility constraints

Check runtime versions, OS distributions, compilers, API contracts, plugins, and downstream consumers. Document dependency constraints blocking patches.

### 7.5. Change impact

Evaluate data migrations, performance, configuration defaults, security behaviors, and rollback compatibility before deploying.

## 8. Lockfiles, Version Pinning, and Package Managers

Lockfiles ensure consistent dependency resolution yet require controlled updates.

### 8.1. Lockfiles

Commit lockfiles where supported by the ecosystem. After patching, review diffs to see changes in the dependency tree and transitive versions.

### 8.2. Version pinning

Pin versions or digests for reproducibility. However, pinning without automated updates retains vulnerabilities long-term. Pair pinning with advisory monitoring and patch cadences.

### 8.3. Automated updates

Dependency bots can open pull requests when patches release. Review package sources, changelogs, lockfile diffs, tests, and policies before merging.

### 8.4. Overrides/resolutions

Overriding transitive dependencies can be a temporary measure, requiring compatibility tests, an owner, justification, and expiration. Remove overrides once parent dependencies update.

### 8.5. Private registries

Use managed registries/mirrors. Control namespaces, upstreams, publish permissions, and dependency confusion. Prevent builds from resolving packages from unknown sources.

## 9. OS Packages and Container Base Images

Container images can harbor vulnerabilities beyond application dependencies.

### 9.1. OS packages

Inventory package managers, OS releases, libc, TLS libraries, shells, CA stores, and native libraries. Cross-reference distribution advisories because backports may apply.

### 9.2. Base image patching

Choose supported base images and pin digests. Track updates, rebuild application images, and rescan. Patching the host node does not automatically fix packages inside images.

### 9.3. Multi-stage builds

Keep compilers/build tools in build stages when runtime does not need them. After patching, verify final images contain neither vulnerable packages nor secrets in layers.

### 9.4. Image promotion

Build once, scan/sign, and promote the exact same digest across staging/production. Never rebuild separately for production with different dependencies or base images.

### 9.5. Runtime verification

Compare running workloads' actual image digests against patched artifacts. Inspect old replicas, sidecars, init containers, and lingering rollback images.

## 10. Runtimes, Frameworks, and Native Libraries

Runtimes and frameworks sit deep inside processes and can affect many routes.

### 10.1. Language runtimes

Track support lifecycles, security releases, and compatibility. Plan runtime upgrades before support ends.

### 10.2. Frameworks and application servers

Check affected features, default configurations, plugins, and extensions. Patches may require configuration or API usage updates.

### 10.3. Native libraries

Binaries can statically or dynamically link native libraries. Use SBOMs, binary analysis, and image scans to locate components absent from language manifests.

### 10.4. Plugins and extensions

Inventory plugins, versions, sources, and owners. Disable or replace unmaintained plugins. Verify whether plugins are loaded at runtime.

### 10.5. Static linking and vendoring

If components are vendored or statically linked, update the corresponding source/binary and rebuild. Updating a package manager manifest alone may leave the final binary unchanged.

## 11. Firmware, Appliances, and Vendor Dependencies

Not every component is patched through a package manager.

### 11.1. Firmware and embedded

Record models, firmware versions, vendor advisories, support lifecycles, and maintenance windows. Verify compatibility, recovery images, and rollback capabilities.

### 11.2. Appliances and self-hosted products

Monitor release trains, maintenance packs, and vendor support. Verify upgrade paths and backups before applying.

### 11.3. Managed services

Determine which parts the provider patches versus what the customer manages—such as runtime configs, client libraries, connectors, or agents. Obtain appropriate evidence from providers.

### 11.4. Vendor patch evidence

Record advisory, version, maintenance date, and affected assets. Never assume a vendor has patched solely from a generic announcement without verifying your specific service/region.

### 11.5. EOL

When vendors stop issuing patches, plan replacements or isolation. Exceptions require an owner, compensating controls, and a deadline.

## 12. Patch Automation in CI/CD

Automation shortens the time from advisory to remediation yet requires guardrails.

### 12.1. Pipeline stages

- Detect dependency/advisory.
- Resolve affected artifacts and owners.
- Generate update PRs.
- Run unit/integration/security tests.
- Scan SBOM/images.
- Policy gates and approvals.
- Build/sign artifacts.
- Deploy canary/staged.
- Verify runtime digests.

### 12.2. Permission separation

Separate permissions for source-updating bots, CI tests, artifact publishing, signing, and production deployment. Untrusted pull requests must never receive production secrets.

### 12.3. Policy gates

Block releases when findings violate policy, lack provenance, or artifacts are unsigned. Exceptions require an owner, scope, and expiry.

### 12.4. Patch SLAs

Set SLAs by severity, exploit evidence, and asset criticality. Track time-to-triage, time-to-patch, time-to-deploy, and overdue findings.

### 12.5. Automation failures

When update bots, scanners, or registries fail, clearly log state and fallback procedures. Never mark a patch complete when the pipeline has not verified it.

## 13. Compatibility and Regression Testing

Patches can fix vulnerabilities yet alter behavior or cause outages.

### 13.1. Test scope

- Unit and integration tests.
- API/contract tests.
- Data migrations and schema compatibility.
- Appropriate performance/load tests.
- Authentication/authorization regressions.
- Parser/input edge cases.
- Startup, health checks, and rollbacks.
- Downstream compatibility.

### 13.2. Security regressions

Verify the vulnerability is resolved, secure defaults remain active, and no new bypasses emerged. Use safe test fixtures; never exploit production.

### 13.3. Testing dependency consumers

For shared dependencies, test critical consumers and version constraints rather than testing the standalone package alone.

### 13.4. Performance and memory

Patches can change parser, crypto, or query performance. Monitor latency, CPU, memory, error rates, and throughput.

### 13.5. Test evidence

Tie test results to package version, artifact digest, build ID, and environment. Never reuse results from one build for a different artifact.

## 14. Emergency Patching and Zero-Day Response

Some vulnerabilities require handling ahead of normal patch cycles.

### 14.1. Activating the emergency process

Activate upon KEV listings, active exploits, vendor emergency advisories, or evidence of exploitation in the environment. Assign an incident/change owner.

### 14.2. Rapid scoping

Use SBOMs, image inventories, runtime inventories, and dependency graphs to locate affected assets. Verify versions and exposure.

### 14.3. Immediate mitigation

If patches are unavailable, reduce exposure, disable features, block routes, isolate components, or narrow permissions. Record residual risk and deadlines.

### 14.4. Emergency testing

Run minimal tests sufficient to verify critical paths, startup, authentication, and data integrity. Canary in a small group before expanding.

### 14.5. Communication

Notify owners, operations, security, and business stakeholders per incident/change processes. Record timestamps, decisions, and exceptions.

## 15. Staged Rollout and Deployment Strategy

Phased rollouts catch regressions early.

### 15.1. Rollout stages

- Development/test.
- Staging or pre-production.
- Production canary.
- Initial workload/region wave.
- Subsequent expansion waves.
- Full deployment verification.

### 15.2. Health signals

Monitor error rates, latency, restarts, queue backlogs, authentication failures, database connections, and business KPIs. Define stop conditions before rollout.

### 15.3. Deployment order

Update services in dependency order. For protocol/schema changes, ensure producers and consumers remain compatible during transitions.

### 15.4. Rollback

Retain older artifacts with provenance and assess rollback compatibility. If rolling back reintroduces a vulnerability, apply compensating controls and an explicit deadline.

### 15.5. No silent partial rollouts

Document unpatched instances/regions/tenants. Never close a finding when only a subset of workloads is patched.

## 16. Rollback, Recovery, and Data Compatibility

Rollbacks belong inside the patch plan, not as improvised post-failure reactions.

### 16.1. Pre-patch backups

Back up configurations, databases/schemas, and artifacts as needed. Verify restore paths and access permissions.

### 16.2. Database migrations

Patches may require backward-incompatible schema changes. Plan expand/contract or phased migrations.

### 16.3. Rollback conditions

Define thresholds such as error rate, latency, data integrity failures, or broken critical business workflows.

### 16.4. Recovery artifacts

Use known image/package digests with signatures/provenance. Never pull unverified mutable tags to roll back.

### 16.5. Patching after rollback

If rollback is required, create a plan to fix compatibility issues and redeploy. Never leave systems indefinitely on a vulnerable version simply because a rollout failed.

## 17. Verifying Patches at Runtime

Patching is complete only when live workloads run the fixed component.

### 17.1. Runtime inventory

Collect package versions, image digests, process runtimes, and deployment metadata. Reconcile against scanned artifacts.

### 17.2. Old replicas and caches

Check stale pods/VMs, autoscaling groups, warm pools, serverless versions, CDN caches, and rollback slots. Old components can linger post-deploy.

### 17.3. Restart/redeploy

Some runtimes load libraries only at startup. Restart/redeploy per policy and confirm new processes loaded the patched version.

### 17.4. Rescanning

Rescan artifacts and runtime after rollout. Bind results to digest/version and timestamp.

### 17.5. Closing findings

Close findings when evidence shows the affected component was replaced or holds a vendor-confirmed fixed state—not solely from PR merges or package manifests.

## 18. Exceptions and Compensating Controls

When patching cannot occur immediately, exceptions must be scoped and time-bound.

### 18.1. Exception fields

- CVE/advisory and component/version.
- Repository, artifact digest, service, and environment.
- Reason patching is delayed.
- Risk owner and approver.
- Reachability/exposure evidence.
- Compensating controls.
- Expiration, review date, and remediation plan.

### 18.2. Compensating controls

Options include input restrictions, disabling features, process isolation, egress blocking, narrowing IAM, or added monitoring. Controls must be tested and must not share the same failure mode as the weakness.

### 18.3. Expiration and revalidation

Automate pre-expiry reminders and escalate overdue items. Reassess whenever exploit status, exposure, or patch availability changes.

### 18.4. Never use exceptions to mask scanners

If a component is backported or absent from artifacts, use proper vendor evidence/VEX. Never falsify metadata to make findings vanish.

## 19. Monitoring and Patch Metrics

### 19.1. Events to monitor

- New advisories affecting inventory.
- Changes in CVSS/EPSS/KEV status.
- Patch releases or vendor backports.
- Update PRs and pipeline results.
- Artifact digests and deployment versions.
- Approaching exception expirations.
- EOL or support lifecycle changes.
- Runtime workloads still carrying vulnerable versions.

### 19.2. Metrics

- Time-to-triage.
- Time-to-patch.
- Time-to-deploy.
- Patch coverage by asset/environment.
- Overdue critical/high findings.
- Exception counts and ages.
- Failed patch/rollback rates.
- Percentage of workloads verified at runtime.

### 19.3. Alerts and ownership

Route findings to service owners and risk owners. Group by component/version/artifact without obscuring differing exposure levels across services.

### 19.4. Continuous monitoring

New CVEs may be disclosed long after an image was released. Continuously re-evaluate existing artifacts against new advisories and runtime inventories.

## 20. Governance and Patch Lifecycle

### 20.1. Policy

Define patch SLAs, severity criteria, emergency processes, exception approvals, and evidence requirements.

### 20.2. Ownership

Each dependency/service has an owner responsible for updating and deploying. Security teams supply intelligence and policies; service owners execute remediation in their systems.

### 20.3. Maintenance windows

Schedule regular patching for OSes, runtimes, databases, network appliances, and firmware. Emergency patches follow out-of-band processes.

### 20.4. EOL planning

Track support end dates and replacement plans. Never allow unsupported components to become permanent exceptions.

### 20.5. Audit evidence

Retain advisories, decisions, PRs/changes, test results, artifact digests, approvals, deployments, and runtime verification.

## 21. Scoped Testing of Dependency Patching

Testing must define repository, package, artifact, environment, owner, and impact limits. Use test data and approved staging/canary environments.

| Category | Case to Verify | Expected Result |
|---|---|---|
| Inventory | Transitive dependency affected | Dependency path and consumers identified |
| Advisory | Vendor backport | Affected/fixed ranges verified |
| Source | Untrusted package registry | Build blocked or source replaced |
| Lockfile | Dependency update | Diff and resolved tree reviewed |
| Compatibility | Patch alters API | Contract/regression tests catch breakage |
| OS | Base image package has CVE | Patched image rebuilt |
| Native | Statically linked library | Binary rebuilt |
| CI/CD | Untrusted pull request | Receives no secrets/deploy permissions |
| SBOM | New artifact | SBOM binds to exact digest |
| Signing | Unsigned artifact | Release blocked |
| Rollout | Canary errors spike | Stops/rolls back per threshold |
| Runtime | One replica keeps old version | Finding stays open and is detected |
| EOL | Unsupported component | Replacement/exception plan exists |
| Emergency | New KEV | Priority/mitigation triggered |
| Exception | Expiration approaches | Review/escalation fires |
| Monitoring | New advisory on old artifact | Owner receives alert |
| Closure | PR merged but deploy unfinished | Finding not closed |

### 21.1. Post-change testing

Re-evaluate whenever changing:

- Package managers, lockfiles, or registries.
- Base images, OS distributions, or runtimes.
- Dependency versions or overrides.
- CI runners, build tools, or signing processes.
- Deployment strategies or rollback artifacts.
- New advisories or updated affected ranges.
- Component EOL transitions or vendor support policies.
- SCA/SBOM/scanners or patch SLAs.

Every finding must bind to component, version, advisory, dependency path, artifact digest, service owner, test evidence, and runtime verification.

## 22. Example: Patching an HTTP Client Library Across Multiple Services

An organization uses the same HTTP client library across its API gateway, background workers, and reporting service. The vendor discloses a vulnerability affecting certain versions when parsing response headers.

### 22.1. Impact analysis

- Identify affected versions and fixed releases from the vendor advisory.
- Use lockfiles/SBOMs to locate services directly and transitively using the library.
- Inspect image digests and runtime deployments.
- Determine which services parse responses from untrusted endpoints.
- Evaluate exposure, reachability, and privileges.
- Check dependency constraints and compatibility.

### 22.2. Patch plan

1. Inventory all affected repositories/images.
2. Prioritize the gateway and public-facing services.
3. Update dependency and lockfile to the fixed release.
4. Run unit, integration, contract, and security regression tests.
5. Build new images, generate SBOMs, and scan.
6. Sign artifacts and promote through staging.
7. Canary gateway/workers in waves.
8. Monitor error rates, latency, and request failures.
9. Deploy remaining workloads and restart required processes.
10. Verify updated runtime digests/versions.
11. Rescan artifacts and close findings with evidence.
12. Manage exceptions for services unable to patch immediately.

### 22.3. Reference flow

~~~text
Vendor advisory
      |
      v
Dependency inventory + SBOM
      |
      v
Affected service/runtime mapping
      |
      v
Patch PR + lockfile update
      |
      v
Compatibility + security tests
      |
      v
Build + SBOM + signature
      |
      v
Canary / staged rollout
      |
      v
Runtime verification + rescan
      |
      v
Finding closure / exception review
~~~

### 22.4. Verification

Verify all services and replicas run the fixed version, no old images remain in rollout/rollback slots, legitimate requests succeed, and vulnerability scanners report zero findings for the new artifact digests.

## 23. Common Mistakes

- **Patching only direct dependencies:** misses transitive or native packages.
- **Updating only manifests:** production still runs old artifacts.
- **Using `latest` uncontrollably:** harms reproducibility and complicates investigations.
- **Pinning versions without updating:** retains vulnerabilities indefinitely.
- **Ignoring vendor backports:** generates false positives or wrong patches.
- **Trusting a single scanner pass:** scanners may lack coverage or have stale databases.
- **Skipping compatibility tests:** patches can cause outages or data corruption.
- **Patching only staging:** production replicas remain vulnerable.
- **Not rebuilding containers:** old base images remain inside final images.
- **Not restarting runtimes:** running processes keep old libraries loaded.
- **Not tracking exceptions:** vulnerabilities persist indefinitely.
- **Summing CVSS scores to prioritize:** ignores exposure and exploit evidence.
- **Unplanned rollbacks:** restores vulnerable versions without mitigations.
- **Closing findings at PR merge:** skips deployment and runtime verification.
- **Skipping firmware/vendor inventories:** misses dependencies outside package managers.

## 24. Dependency Patching Review Checklist

- [ ] Inventory covers direct/transitive, vendored, native, OS, runtime, plugin, image, and firmware components.
- [ ] Components record version, source, owner, consumers, and artifact references.
- [ ] SBOMs/lockfiles reflect actual builds.
- [ ] Advisories are verified from vendors/maintainers/distributions.
- [ ] CVE, CVSS, EPSS, KEV, exposure, and reachability are evaluated.
- [ ] Affected/fixed versions and backports are verified.
- [ ] Patch sources, signatures/checksums, and provenance are trusted.
- [ ] Patch/upgrade/backport/replacement choices respect compatibility.
- [ ] Dependency graphs and multiple versions are inspected.
- [ ] Lockfiles and overrides are reviewed.
- [ ] OS/base images/runtimes/native libraries are patched and rebuilt.
- [ ] Firmware/appliance/vendor lifecycles have owners and plans.
- [ ] CI/CD automation enforces permission separation and policy gates.
- [ ] Tests cover compatibility, security regressions, and performance.
- [ ] Emergency patch processes have triggers and owners.
- [ ] Rollouts include canaries, health metrics, stop conditions, and rollbacks.
- [ ] Runtime digests/versions are verified post-deployment.
- [ ] Old replicas/images/caches/rollback slots are addressed.
- [ ] Exceptions have an approver, compensating controls, and expiry.
- [ ] Patch SLAs, time-to-patch, and overdue findings are tracked.
- [ ] New advisories are reconciled against released artifacts.
- [ ] Findings close only with artifact/runtime fixed evidence.
- [ ] Testing runs within approved scope and after changes.

## Conclusion

Dependency patching is a continuous lifecycle spanning inventory, advisory triage, patch selection, testing, building, rollout, and runtime verification. Scope must encompass transitive dependencies, OS packages, runtimes, native libraries, container images, firmware, and vendor components. Prioritization should rely on exploit evidence, exposure, reachability, privilege, and business impact—not version numbers or CVSS alone. Patching demands trusted sources, lockfiles/provenance, compatibility testing, canaries, rollbacks, and verification of actual running artifacts. Exceptions require owners, mitigations, and expirations. When inventories, automation, monitoring, and evidence are maintained, organizations shorten exposure windows and avoid closing findings before systems are genuinely updated.
