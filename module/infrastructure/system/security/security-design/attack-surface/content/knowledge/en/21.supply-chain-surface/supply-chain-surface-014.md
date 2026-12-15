# End-of-life component

An end-of-life (EOL) component is software, a library, platform, device, or service that has reached the end of support under vendor or organizational policy. Depending on the product, the vendor may stop releasing security patches, bug fixes, compatibility updates, technical support, or service availability. Some products offer paid extended support phases; others continue running while unmaintained.

EOL components create supply chain risk because the organization continues relying on source code, runtimes, operating systems, images, packages, firmware, or services that no longer receive fixes from official support channels. Newly discovered vulnerabilities may have no patch; older dependencies may be incompatible with modern security tooling; and vendors may cease providing advisories or incident support. However, EOL does not automatically mean a component is currently exploited or contains known flaws. Risk must be assessed by exposure, functionality, data, exploitability, replaceability, and active controls.

Managing EOL components must start with discovering all direct and transitive components, verifying support status from trusted sources, linking components to workloads and owners, evaluating attack paths, planning upgrades or replacements, controlling exceptions, and tracking through removal. This lesson focuses on identifying and reducing the attack surface introduced by end-of-life components across software, infrastructure, cloud, containers, devices, and third-party services.

## 1. EOL, EOS, and lifecycle milestones

Vendors use differing lifecycle terminology and milestones. Read definitions in each product's support policy rather than assuming all labels carry identical meaning.

| Term | Common meaning | Impact to verify |
|---|---|---|
| End of Life (EOL) | Product reaches end of support lifecycle | Maintenance or support may cease |
| End of Support (EOS) | End of technical support or maintenance | Official support may end |
| End of Security Updates | Discontinuation of security patches | New vulnerabilities may go unpatched |
| End of Maintenance | Discontinuation of bug fixes and routine updates | New bugs may go unresolved |
| End of Sale (EOSale) | Discontinuation of sales or new licenses | Does not necessarily mean support has ended |
| Extended Support | Extended support phase | Carries separate terms, costs, and scope |
| Deprecated | Recommended to stop using or slated for removal | May remain supported temporarily |
| Archived / Unmaintained | Project or package no longer maintained | No commitment to fix bugs or issue releases |

Distinguish end-of-sale dates from end-of-security-update dates. A product may no longer be sold yet remain supported; conversely, an open-source package may lack an official EOL date while maintainers have become inactive.

## 2. Why do EOL components expand the attack surface?

Unsupported components can become weak links in attack paths because the organization struggles to remediate flaws or obtain incident support.

Common risks:

- Newly disclosed vulnerabilities lack official patches.
- Unmaintained packages contain vulnerable dependencies or face namespace takeover.
- Legacy runtimes lack support for modern security mechanisms or protocols.
- Operating systems stop receiving security updates.
- Container base images contain outdated libraries and known CVEs.
- Firmware or devices cannot be safely updated.
- Legacy database or middleware versions lack vendor support.
- Cloud services or API versions are retired.
- Older build tools cannot emit artifacts with proper provenance or signatures.
- Advisories, documentation, or investigation assistance from vendors cease.
- Organizations maintain long-term exceptions without owners or end dates.
- EOL components are missed in SBOMs or inventories and thus go unprioritized.

EOL reduces remediation capability and increases uncertainty. Real risk also depends on whether the component is network-exposed, processes untrusted data, holds high privileges, or sits on critical build/deploy paths.

## 3. Scope of components to track

Production applications are not the only source of EOL risk. Inventory every component influencing development, building, distribution, operation, or system recovery.

Key categories:

- **Application dependencies:** direct and transitive libraries, frameworks, SDKs, plugins.
- **Language runtimes:** JDK, .NET, Node.js, Python, PHP, Ruby, Go toolchains and corresponding runtimes.
- **Operating systems:** server OS, desktop OS, appliance OS, and Linux distributions.
- **Containers:** base images, runtimes, sidecars, init images, and agent images.
- **Build and CI/CD:** compilers, build tools, runner images, actions/plugins, artifact repositories.
- **Infrastructure:** databases, message brokers, web servers, reverse proxies, caches, and storage engines.
- **Cloud services:** API versions, managed runtimes, agents, and service tiers.
- **Kubernetes ecosystem:** cluster versions, node images, ingress, CNI, CSI, operators, and Helm charts.
- **Firmware and hardware:** routers, firewalls, switches, hypervisors, BMCs, IoT, and specialized devices.
- **Third-party products:** commercial software, SaaS connectors, security agents, and integration platforms.
- **Developer tooling:** IDE plugins, package managers, local runtimes, and signing utilities.

Components in build or administration environments can hold elevated privileges even without running directly in production. Include them in the inventory to avoid supply chain blind spots.

## 4. Determining reliable support status

Do not infer EOL solely from version numbers or search results. Record sources and verification timestamps.

Prioritized sources:

1. Official vendor lifecycle/support policies.
2. Maintainer security advisories or release announcements.
3. Official repositories and release metadata.
4. Package registries or distribution support matrices.
5. Support contracts, subscriptions, and direct vendor notices.
6. SBOMs, scanners, or inventory tools as initial discovery signals.

For open-source packages, check recent releases, maintainer activity, repository archived status, issue/security policies, and ecosystem announcements. Do not use days since last release as sole evidence: a stable library may need few releases, while an active project may still no longer support the branch in use.

Record:

- Product and component name.
- Vendor or maintainer.
- Version and edition.
- Verified EOL/EOS date or support window.
- Remaining support scope.
- Official source URL or document.
- Verification date and verifier.
- Contracts or extended support if applicable.
- Confidence level and uncertainties.

## 5. Inventory and dependency graphs

The inventory must link components to usage locations and dependency paths. One package can serve multiple applications; one application can depend on multiple runtimes and base images.

Data sources:

- Build artifact SBOMs.
- Package manager lockfiles and manifests.
- Container image metadata and digests.
- Host inventories, endpoint management, and CMDBs.
- Cloud asset inventories and service catalogs.
- Kubernetes workloads, node images, and operator catalogs.
- CI/CD runners, build images, and pipeline definitions.
- Firmware inventories and device management.
- Vendor contracts and subscription registers.
- Vulnerability scanners and endpoint detection inventories.

Inventory fields should include:

| Field | Content |
|---|---|
| Component ID | Stable identifier |
| Name / ecosystem | Package, product, or service name |
| Vendor / maintainer | Vendor or maintainer |
| Version / edition | Active version and edition |
| Component type | Library, runtime, OS, image, firmware, SaaS |
| Direct / transitive | Direct or transitive dependency |
| EOL / EOS date | Verified end-of-support milestone |
| Support status | Supported, extended, EOL, unknown |
| Workload / asset | Application, host, image, device, or service |
| Environment | Production, staging, development, recovery |
| Exposure | Public, internal, isolated, or offline |
| Data / privilege | Data and privileges accessible to the component |
| Owner | Accountable team |
| Dependency path | Dependency chain or parent component |
| Replacement | Target replacement version or product |
| Exception | Exception ID and expiry |
| Evidence date | Evidence update timestamp |

Do not store credentials or sensitive data in the inventory. Use component identifiers, versions, digests, and asset references.

### 5.1. Direct and transitive dependencies

Direct dependencies are declared by the application. Transitive dependencies are pulled in through other dependencies. An EOL package may be absent from top-level manifests yet remain present in the dependency tree.

Analyze:

- Dependency paths and parent packages.
- Actual resolved versions from lockfiles.
- Platform-specific or optional dependencies.
- Vendored or pre-packaged dependencies.
- Libraries copied directly into the source tree.
- Whether dependencies are build/test-only or present at runtime.
- Version differences across artifacts or environments.

Do not scan manifests alone; reconcile SBOMs of built artifacts to discover components actually distributed.

## 6. SBOMs and lifecycle data

An SBOM lists components, versions, and dependency relationships at a point in time. It is a critical input for detecting EOL, though it does not independently certify current support status.

Using SBOMs requires:

- Generating from real artifacts or traceable build processes.
- Binding SBOMs to artifact digests.
- Recording ecosystems, package URLs (PURLs), versions, and suppliers where available.
- Including transitive dependencies and vendored components.
- Storing generation timestamp and generator tool.
- Updating upon rebuilds or dependency changes.
- Reconciling against vendor lifecycle feeds and advisories.
- Flagging components lacking clear versions or suppliers.
- Retaining SBOM history to compare drift.

Stale SBOMs can miss newly added components or continue listing removed ones. Always use SBOMs bound to exact artifact digests with clear timestamps.

## 7. Distinguishing EOL from known vulnerabilities

EOL and vulnerabilities are distinct properties:

- A component may remain supported yet contain a CVE requiring patching.
- A component may be EOL yet have no currently known CVEs.
- An EOL component may have a disclosed CVE with no patch available.
- A component may be under extended support receiving contracted patches.
- A component may lack vendor support while the organization maintains an owned fork or backports.

Do not use EOL status as a substitute for vulnerability assessment. Nor should EOL be ignored merely because scanners currently detect no CVEs.

Assessments must combine support status, CVEs/advisories, exploitability, exposure, privileges, data, and dependency paths.

## 8. Prioritizing risk and impact

Not all EOL components share the same remediation deadline. Prioritize by impact and risk-reduction options.

Factors:

- Is the component directly exposed to the Internet?
- Does it process user or partner input?
- Does it hold access to sensitive data or credentials?
- Does it execute with admin/root privileges or in control planes?
- Are there actively exploited CVEs or public exploits?
- Does the vendor still release patches?
- Does the component sit inside build/sign/deploy chains?
- Can it be isolated or have features disabled?
- Is a compatible replacement available?
- Number of dependent workloads, tenants, and systems.
- Recoverability if an upgrade fails.

Example classification:

| Priority | Indicators | Remediation direction |
|---|---|---|
| Emergency | Public-facing, high privilege, actively exploited CVE, or lacking defenses | Isolate/reduce exposure and replace immediately per incident/change process |
| High | Production, sensitive data, EOL with critical flaws or key dependency | Plan prioritized remediation with owner and short deadline |
| Medium | Internal or limited scope, no suitable exploit yet, compensating controls present | Build migration plan, monitor, and review periodically |
| Conditional low | Inactive, archived artifact, or isolated environment with protections | Confirm disuse and schedule removal |

This table is a classification framework, not a fixed SLA. Organizations must map it to their risk appetite and incident/change workflows.

## 9. Identifying attack paths to EOL components

An EOL component becomes concerning when attackers have a path to reach it or leverage it to pivot deeper.

Constructing attack paths:

1. Identify entry points: requests, file imports, package feeds, APIs, network ports, or admin interfaces.
2. Locate where the EOL component processes data or executes code.
3. Inspect process privileges and accessible credentials.
4. Identify related data, service accounts, and network paths.
5. Determine whether the component can affect builds, deployments, or trust policies.
6. Identify remaining control layers: segmentation, WAF, sandboxes, EDR, egress policies.
7. Estimate impact if the component is exploited.
8. Determine containment before replacement.

~~~mermaid
flowchart LR
    A[External input or dependency source] --> B[Application / build pipeline]
    B --> C[EOL component]
    C --> D[Process identity and permissions]
    D --> E[Secrets, data or downstream service]
    E --> F[Production or supply-chain impact]
    G[Segmentation / policy / monitoring] -. reduces .-> C
~~~

Attack paths prioritize components capable of leading to critical assets. Do not merely count EOL packages; identify which packages process untrusted inputs or hold elevated privileges.

## 10. EOL in applications and libraries

For application dependencies, determine whether a package is used at runtime or solely during build/testing.

Check:

- Locked version vs. actually packaged version.
- Direct and transitive dependencies.
- Whether the package is vendored or forked.
- Whether upstream repositories remain active.
- Whether custom security advisories or patches exist.
- API changes across supported versions.
- Whether the package can be swapped for another library.
- Test coverage and contract compatibility.
- Licenses and obligations when forking or replacing.
- Whether other services share the package.

Do not upgrade merely by changing a manifest version. Inspect transitive dependencies, lockfiles, runtime behavior, serialization formats, and stored data.

## 11. EOL of language runtimes and frameworks

Unsupported runtimes can leave entire applications without patches for flaws in interpreters, VMs, standard libraries, or frameworks.

Example groups to monitor:

- Java/JDK and application servers.
- .NET runtimes and frameworks.
- Node.js and package ecosystems.
- Python interpreters and frameworks.
- PHP runtimes and extensions.
- Ruby runtimes and frameworks.
- Go toolchains and standard libraries.
- Web frameworks, ORMs, and application servers.

Plan upgrades against framework and dependency compatibility matrices. Older frameworks may support only older runtimes; upgrading a runtime alone can break applications or alter security behaviors. Check TLS defaults, certificate handling, parser behaviors, serialization, cryptographic providers, and logging.

## 12. EOL of operating systems and hosts

Unsupported OS versions impair patching for kernels, system libraries, package managers, and base services.

Inventory must include:

- OS distribution and release.
- Kernel version and support channel.
- Edition, subscription, and extended support.
- Installed packages and source repositories.
- Server role and network exposure.
- Host identity, privileges, and data.
- Backups, recovery, and compatibility dependencies.
- Application/vendor certifications.

Prioritize replacing public-facing servers, domain controllers, management nodes, build runners, and hosts holding sensitive data. When immediate upgrades are impossible, reduce network exposure, disable unneeded services, isolate workloads, and heighten monitoring during the exception window.

Do not treat replacing a kernel or installing individual packages as proof an OS is supported. Verify support status of the entire distribution and update channel.

## 13. EOL of container base images and image layers

Container images can retain EOL packages even after application updates. Older base images frequently carry unmaintained OS packages, runtimes, CA bundles, shells, and system libraries.

Controls:

- Use supported base images from trusted registries.
- Pin images by digest and track tag/version lifecycles.
- Scan both base layers and application layers.
- Verify actually deployed images, not only Dockerfiles.
- Rebuild periodically to pick up new patches.
- Strip unnecessary packages, shells, and tools from runtime images.
- Separate build images from runtime images.
- Track multi-architecture manifests and individual platform digests.
- Update sidecar, init container, and agent images.
- Re-sign artifacts and update provenance after rebuilds.

Do not merely swap a tag to a newer version and assume the image is clean. Inspect SBOMs and scan results on the new digest; check for lingering EOL packages in layers.

## 14. EOL of CI/CD tools, runners, and build dependencies

Build systems can access source code, package registries, signing services, deployment credentials, and secrets. An EOL runner or plugin can become a supply chain takeover vector.

Check:

- CI server and agent versions.
- Runner OS/images.
- Build tools, compilers, and plugins.
- Git clients and credential helpers.
- Package managers and registry clients.
- Pipeline actions, tasks, and extensions.
- Artifact repositories and signing integrations.
- Runner privileges, isolation, and network egress.
- Support status of hosted/self-hosted runners.
- Build reproducibility following upgrades.

Separate untrusted runners from release runners. Never run pipelines on EOL agents capable of reading signing keys or production credentials. If a runner cannot be patched, halt signing/publishing permissions on it until approved measures are implemented.

## 15. EOL of databases, brokers, and middleware

Databases, message brokers, caches, web servers, reverse proxies, and middleware typically handle critical data or connections.

Review:

- Server and client versions.
- Protocol and TLS versions.
- Authentication plugins.
- Extensions, modules, and connectors.
- Replication and failover.
- Backup formats and restore compatibility.
- Application drivers/ORMs.
- Vendor support matrices.
- Data migrations and schema compatibility.
- Consumers/producers dependent on versions.

Upgrades must test data, replication, failover, client compatibility, and rollbacks. For brokers, inspect protocol compatibility, message formats, ordering, and retention. For databases, inspect collations, indexes, query plans, encryption, and restore paths.

## 16. EOL of cloud services and API versions

Managed services may have API versions, runtimes, agents, or features updated or retired by vendors. Organizations do not directly control hosts yet remain accountable for compatibility and migration.

Track:

- Cloud provider lifecycle notices.
- API versions and deprecation schedules.
- Managed runtime versions.
- Database engine versions.
- Kubernetes control planes and node images.
- Agents, extensions, and connectors.
- Region-specific availability.
- Service tiers and extended support terms.
- SDK/CLI versions and authentication behaviors.
- Migration deadlines and service dependencies.

Do not assume managed services always upgrade automatically. Clarify provider vs. customer duties under the shared responsibility model. Plan migrations before APIs or runtimes are retired.

## 17. EOL of firmware, appliances, and devices

Network devices, firewalls, hypervisors, BMCs, storage appliances, cameras, IoT, and industrial gear can operate long after vendors cease support.

Review:

- Models, hardware revisions, and firmware versions.
- Vendor support status.
- Firmware signing and update channels.
- Management interface exposure.
- Default credentials and account lifecycles.
- Network segmentation.
- Remote access and vendor support tunnels.
- Configuration backups and recovery.
- Physical replacement, lead times, and spare devices.
- Compatibility with other protocols or devices.

Devices that cannot be updated must be isolated in appropriate network segments, with restricted management access, unnecessary protocols disabled, and monitored behaviors. For safety-critical or OT gear, coordinate migrations with operational owners and safety procedures, avoiding changes outside maintenance windows.

## 18. EOL of SaaS, plugins, and third-party services

SaaS integrations or plugins can be retired, alter APIs, or transition to versions with differing semantics.

Track:

- Vendor lifecycle notices and contracts.
- API endpoints/versions and authentication methods.
- Plugin/connector versions.
- OAuth scopes and service accounts.
- Data export and deletion capabilities.
- Subprocessors and data residency.
- Support SLAs and incident communication.
- Replacement providers and migration paths.
- Active tokens, webhooks, and callbacks.
- Data retained after contract termination.

When retiring a service, revoke tokens, certificates, webhook secrets, and network allowlists; verify data is exported or deleted per contract terms. Never merely remove the connector from the UI while leaving active credentials behind.

## 19. Upgrade and replacement planning

The objective is moving workloads onto supported components while preserving integrity, availability, and compatibility.

Recommended workflow:

1. Identify owners, workloads, and dependency paths.
2. Verify EOL dates and support scope.
3. Evaluate vulnerabilities, exposure, and impact.
4. Select supported versions or replacement products.
5. Read migration guides and breaking changes.
6. Check licenses, support contracts, and vendor certifications.
7. Build test plans, data backups, and rollback/restore plans.
8. Upgrade in development and staging.
9. Test security behavior and integrations.
10. Deploy via canary or phased rollouts.
11. Verify post-change artifacts, runtimes, and inventories.
12. Remove legacy components, credentials, and exceptions.
13. Update SBOMs, CMDBs, service catalogs, and lifecycle registers.

If direct upgrades are blocked, use intermediate supported releases or replace per service. Never extend intermediate branches past their support windows without updating plans.

## 20. Evaluating compatibility and testing migrations

Upgrades can alter APIs, ABIs, protocols, data formats, or security defaults. Testing should focus on critical workload behaviors.

Matrix to examine:

| Test category | Content |
|---|---|
| Functional | Core functions and business flows |
| Compatibility | APIs, ABIs, protocols, and client versions |
| Data | Migrations, encodings, schemas, and integrity |
| Security | Authentication, authorization, TLS, crypto, and parsers |
| Performance | Latency, throughput, and resource usage |
| Resilience | Failover, restarts, retries, and recovery |
| Observability | Logs, metrics, traces, and alerts |
| Supply chain | SBOM, signatures, provenance, and artifact digests |
| Rollback | Ability to revert to a supported state |
| Operations | Runbooks, monitoring, and owner readiness |

Do not run only unit tests. Run integration tests in production-like environments using synthetic or protected data and verify real deployment paths.

## 21. Compensating controls when replacement is delayed

Legacy systems sometimes cannot upgrade immediately due to vendor dependencies, specialized equipment, regulatory validation, or downtime constraints. Compensating controls reduce risk for a bounded duration.

Applicable measures:

- Network isolation allowing only necessary sources/destinations.
- Placing workloads behind appropriate gateways, reverse proxies, or WAFs.
- Disabling unnecessary services, protocols, plugins, and ports.
- Reducing process, service account, and credential privileges.
- Blocking unnecessary egress.
- Increasing monitoring of endpoints, file integrity, and network behavior.
- Applying virtual patching when appropriate and tested.
- Limiting sensitive data accessible to the component.
- Separating workloads from critical systems.
- Maintaining backups and testing restores.
- Using application allowlisting or sandboxing where compatible.

Compensating controls do not restore vendor support or replace patches. Nor can WAFs or network isolation prevent all local exploits or all dependency paths. Document residual risk and exception end dates.

## 22. Exception management for EOL components

Exceptions must be approved, scoped, and time-bound. Do not use labels like "legacy" or "technical debt" to maintain EOL components indefinitely.

An exception record should include:

~~~yaml
componentException:
  component: legacy-runtime
  version: "x.y"
  assets:
    - service-reference
  businessReason: "Vendor-dependent integration"
  riskOwner: application-owner
  compensatingControls:
    - isolated-network-segment
    - restricted-service-identity
    - enhanced-monitoring
  residualRisk: "No vendor security updates"
  remediationPlan: "Migration to supported runtime"
  targetDate: "YYYY-MM-DD"
  reviewDate: "YYYY-MM-DD"
  approvalReference: "RISK-REFERENCE"
~~~

This is an illustrative template, not a schema for a specific risk management tool.

Exceptions must state:

- Exact component and version.
- Assets, environments, and dependency paths.
- Justification why replacement is not yet possible.
- Residual risk and impact.
- Deployed compensating controls.
- Risk-accepting owner.
- Approver and reference.
- Remediation plan, target date, and review date.
- Triggers for early exception revocation.

Upon expiry, exceptions must be closed or re-evaluated. Never auto-renew simply because migration remains unfinished.

## 23. Procurement and selecting supported components

Prevent new EOL exposures upfront through product and dependency selection processes.

Prior to adoption:

- Verify support lifecycles and security update policies.
- Define minimum required support horizons.
- Evaluate maintenance history and replaceability.
- Inspect vendor security advisories and disclosure processes.
- Identify package sources and update channels.
- Check licenses and upgrade rights to newer versions.
- Request SBOMs or component disclosures when appropriate.
- Evaluate data export and migration capabilities.
- Define support SLAs and vulnerability remediation timelines.
- Record expected EOL dates in asset/service registers.

For open source, evaluate project health, maintainer diversity, release cadence, security policies, dependency trees, and feasibility of maintaining an internal fork. Internal forks require owners, advisory tracking, backports, builds, and releases; never assume forks will automatically remain securely maintained.

## 24. Monitoring EOL and lifecycle changes

Lifecycle statuses shift over time. One-time inventories cannot detect products approaching end of support.

Establish:

- Vendor lifecycle feeds or check schedules.
- Alerts ahead of EOL milestones per organizational thresholds.
- Reconciliation of component inventories against advisories.
- Detection of new or stale package versions in builds.
- Container image scanning by digest.
- Cloud API deprecation tracking.
- Firmware and device tracking in CMDBs.
- Contract renewal and extended support expiry reviews.
- Reporting on components lacking clear owners or support statuses.
- Tracking of exceptions and remediation milestones.

Every alert needs an owner, asset, version, deadline, and next step. Avoid generic alerts listing hundreds of packages unlinked to workloads.

## 25. CI/CD policy gates and preventing new EOL components

Support status can be checked in CI/CD to prevent new EOL dependencies from entering releases. Policy gates must be transparent with clear exception paths.

Gates can:

- Reject EOL components in production builds if required by policy.
- Warn on components approaching EOL within a defined window.
- Require owners for dependencies lacking support metadata.
- Inspect direct and transitive dependencies.
- Reconcile SBOMs against lifecycle feeds.
- Inspect base images and runner images.
- Block releases when EOL components carry risk above thresholds.
- Require approvals for unexpired exceptions.
- Record policy versions and findings in build evidence.
- Detect dependency changes between builds and releases.

Do not rely on custom regex matching over names/versions. Use ecosystem package identities and sourced lifecycle data. Avoid failing pipelines over missing or uncertain lifecycle data without a review path; distinguish verified EOL statuses from `unknown` statuses.

## 26. Logging, metrics, and governance indicators

Track EOL remediation progress using metrics linked to assets and owners.

Suggested metrics:

- EOL component count by environment and exposure level.
- Production workloads depending on EOL components.
- Components with `unknown` support status.
- Components with critical CVEs or active exploits.
- Days from EOL date to remediation.
- Active and overdue exception counts.
- Percentage of artifacts with up-to-date SBOMs.
- Percentage of builds blocked by EOL policy gates.
- Images or hosts running EOL base OS versions.
- Services migrated with verified removal of legacy components.
- Assets lacking owners.
- Mean time from alert to remediation decision.

Metrics must distinguish unique components from workload instances. One library can appear across hundreds of artifacts; one EOL OS host can impact numerous services.

## 27. Responding when an EOL component is exploited

When an EOL component suffers an exploited vulnerability or signs of compromise:

1. Identify component, version, digest, and all consuming assets.
2. Verify advisories, exploitability, and impact scope.
3. Determine exposure, privileges, data access, and attack paths.
4. Isolate or reduce exposure per incident playbooks.
5. Block exploit paths using tested configurations or compensating controls.
6. Inspect related logs, processes, files, networks, and credentials.
7. Identify which artifacts or images contain the component.
8. Build upgrades, backports, or replacements from trusted sources.
9. Test and release new artifacts with updated SBOMs/provenance.
10. Revoke credentials if exposure risk exists.
11. Deploy according to urgency and verify runtime versions.
12. Purge legacy images, packages, and hosts from registries/deployments.
13. Close or update exceptions and monitor post-remediation.

If the vendor does not release a patch, do not assume a partial self-written patch suffices. Evaluate forks/backports with specialized owners, regression tests, patch reviews, and long-term maintenance plans; if capacity is lacking, prioritize isolation or replacement.

## 28. Common mistakes

**Treating EOL as synonymous with having CVEs.** EOL is a support status; vulnerability is a security status. Track both attributes.

**Scanning only direct dependencies.** Transitive or vendored packages can still execute in artifacts. Reconcile dependency trees and SBOMs.

**Inferring EOL solely from the last release date.** Maintainers may release infrequently. Verify support policies and project statuses.

**Updating only manifests without rebuilding.** Runtime artifacts may still contain older versions. Inspect digests and SBOMs post-build.

**Updating only container tags.** Image layers may still hold EOL packages. Scan new images by digest.

**Assuming managed services patch everything automatically.** Customers may still need to upgrade API versions, runtimes, or engines. Review shared responsibility and lifecycle notices.

**Maintaining indefinite exceptions.** Legacy risk becomes normalized. Require owners, target dates, and reviews.

**Using WAFs as permanent substitutes.** WAFs do not fix component flaws or cover every exploit path. Use them as temporary compensating controls.

**Upgrading production directly without testing.** Breaking changes can cause outages or data corruption. Use staging, canaries, and recovery plans.

**Improperly deleting public keys or historical metadata.** Can break verification of older artifacts. Retain evidence per retention policies.

**Failing to remove credentials and dependencies post-migration.** Legacy components may remain callable or deployable. Audit runtimes, registries, pipelines, and access policies.

**Not verifying post-replacement support status.** Replacement versions may be nearing EOL or lack vendor certification. Check lifecycles before finalizing migrations.

## 29. EOL component review checklist

- [ ] Inventoried libraries, runtimes, OS, images, middleware, firmware, SaaS, and build tooling.
- [ ] Included direct, transitive, and vendored dependencies.
- [ ] Inventory links components to assets, workloads, environments, and owners.
- [ ] EOL/EOS verified against trusted vendors or maintainers.
- [ ] Verification dates, sources, and support/extended support scopes recorded.
- [ ] SBOMs bound to artifact digests and generation timestamps.
- [ ] EOL assessed separately from CVEs and exploitability.
- [ ] Exposure, privileges, data, and attack paths identified.
- [ ] Production builds prohibit introducing new EOL components against policy.
- [ ] Base images, runner images, and runtimes tracked for lifecycles.
- [ ] Cloud APIs, managed runtimes, and firmware have migration schedules.
- [ ] Replacement/upgrade plans, tests, and rollbacks/restores prepared.
- [ ] Compensating controls deployed for components awaiting replacement.
- [ ] Exceptions include risk owners, approvals, target dates, and expiries.
- [ ] Alerts configured ahead of EOL milestones and upon vendor lifecycle changes.
- [ ] Actual runtime versions/digests verified post-migration.
- [ ] Legacy components, old images, credentials, and access paths removed.
- [ ] SBOMs, CMDBs, service catalogs, and dependency graphs updated.
- [ ] Playbooks ready for exploited EOL components.
- [ ] Metrics track EOL exposure, remediation, and exception aging.

## 30. Required deliverables

An EOL component management program should produce:

1. **EOL component inventory:** component, version, vendor, support status, EOL date, and source evidence.
2. **Dependency graph:** direct/transitive dependencies, workloads, artifact digests, and owners.
3. **SBOM lifecycle mapping:** SBOM, PURL, version, artifact subject, and generation date.
4. **Asset exposure map:** public/internal/isolated exposure, privileges, data classifications, and attack paths.
5. **Risk register:** exploitability, business impact, compensating controls, and priorities.
6. **Migration roadmap:** target versions, replacements, owners, milestones, and deadlines.
7. **Compatibility test plan:** functional, security, data, performance, resilience, and rollback tests.
8. **Exception register:** justifications, residual risk, approvals, controls, expiries, and remediation.
9. **CI/CD policy baseline:** lifecycle gates, unknown-state handling, and exception workflows.
10. **Vendor lifecycle watchlist:** advisories, deprecations, support renewals, and EOL milestones.
11. **Monitoring dashboard:** EOL counts, affected assets, overdue exceptions, and remediation progress.
12. **Incident playbook:** identify, contain, patch/replace, rotate credentials, and verify cleanup.
13. **Retirement evidence:** runtime versions, removed images/packages, revoked credentials, and updated inventories.

Deliverables must tie lifecycle statuses to exact versions and active assets. When a vendor announces EOL or a package becomes unmaintained, teams can rapidly identify affected workloads, attack paths, priorities, replacement options, and verification evidence confirming legacy component removal.

EOL components represent cumulative risk in the supply chain. When organizations maintain inventories with dependency graphs, verify lifecycles from trusted sources, assess exposure and exploitability, upgrade systematically, govern time-bound exceptions, and verify runtime post-migration, the attack surface from unsupported software and services decreases measurably and verifiably.
