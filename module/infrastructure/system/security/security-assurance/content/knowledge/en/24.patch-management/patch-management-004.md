# Patch Dependencies: Managing Patch Dependencies in Patch Management and Security Assurance

## 1. The Problem: Why Is "Patch Available" Not Enough for "Safely Patched"?

An invoicing SaaS platform receives a critical vulnerability alert in its HTTP processing component. The application team upgrades the dependency in the build file and passes unit tests. However, the running artifact still uses an old base image; one module depends on a removed API; another service still communicates over an old protocol; an OS patch is pending reboot; and a database migration is incompatible with background workers.

If deployed immediately, the application could crash or lose availability. If the team updates only the package and closes the ticket, the vulnerability may persist in production. Both failures stem from **failing to model patching dependencies**.

**Patch dependency** is a relationship in which selecting, installing, activating, testing, or reverting a patch **depends on another version, configuration, component, change sequence, operational state, or action**. Dependencies can be technical (package A needs library B), operational (kernel fix requires reboot), architectural (new API needs compatible consumers), or data-safety related (schema migration must precede release).

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is evidence-based assurance that the system meets security objectives from risk analysis and security controls to testing, auditing, remediation, and continuous assurance. What must be proven is not merely **that the patch was downloaded or the installer reported success**, but:

**Vulnerability/requirement → affected assets → dependency graph → approved change plan → prerequisites → patch deployment → activation → security/functional verification → residual risk & evidence → ongoing monitoring.**

> A patch can be considered to have reduced risk within a defined scope only when the fix version/measure is actually active on affected assets, required prerequisites are met, and test evidence aligns with threats/requirements.

### End-to-End Scenario

This lesson uses a simulated **Invoice SaaS** example running Java/Spring, Kubernetes, PostgreSQL, container images, cloud IAM/KMS, and background export workers. Version names and vulnerabilities in the examples do not represent real advisories/CVEs; in production, always verify official advisories and system inventories.

## 2. Commonly Confused Concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Patch** | What is fixed in software/firmware/config? | Security update for runtime. |
| **Update/upgrade** | Which version/release to move to? | Framework minor/major release. |
| **Patch prerequisite** | Mandatory condition before install/startup? | Package manager, firmware, runtime baseline. |
| **Package dependency** | Which packages/versions does the artifact need to build/run? | Spring module requires JSON processing library. |
| **Transitive dependency** | Components pulled in indirectly? | A → B → C. |
| **Version constraint** | Which versions are compatible or excluded? | B requires C within a version range. |
| **Patch supersedence** | Does a newer patch replace an older one per vendor? | Cumulative update may subsume prior fixes. |
| **Patch conflict** | Two changes causing incompatibility? | Patch removes an API used by an old plugin. |
| **Operational dependency** | Need reboot, restart, drain, or migrate? | Kernel update awaiting boot into new kernel. |
| **Service dependency** | Which consumers depend on a provider's contract? | Export worker uses a shared event schema. |
| **Security control dependency** | Which identity/key/trust/policy does a control need? | JWT validation needs signing key trust. |
| **Patch validation** | Is the fix truly active in the right runtime? | New digest and negative tests both pass. |
| **Patch exception** | Why unpatched and who temporarily accepts? | Legacy device cannot yet upgrade version. |

**Patch dependency is more than a package graph.** Maven may resolve cleanly while production rollout fails because schemas break old workers. Conversely, a compatible package graph does not prove the vulnerability is gone from running images.

## 3. Security and Operational Objectives

Dependency analysis supports multiple objectives simultaneously:

- **Confidentiality:** eliminate vulnerabilities that expose data without overly broadening policies just to make a patch "work".
- **Integrity:** avoid applying patches from wrong sources/versions, breaking business logic, or corrupting data.
- **Availability:** control reboots, downtime, degraded operations, SLOs, and DR.
- **Provenance:** trust exact vendor sources, repositories, signing keys, and artifacts.
- **Recoverability:** rollback/roll-forward, backup restores, contingency plans.
- **Least privilege:** patch pipelines must not demand unlimited production admin rights.
- **Auditability:** record who approved, which patch, which assets, when, and with what evidence.
- **Risk reduction:** verify the vulnerable component/path is remediated in scope.

Security wants to minimize **time exposed**, operations wants stability, product needs continuity, and data owners need to prevent data corruption. Dependency analysis charts a safe change path instead of debating "patch everything now" versus "defer to be safe".

## 4. Relationship Types in a Dependency Model

| Relationship | Example | Risk When Missed |
| --- | --- | --- |
| **Prerequisite** | Patch P requires minimum runtime or firmware. | Fails to install or fails to run. |
| **Supersedes** | Patch Q subsumes fixes in P per advisory. | Redundant installs or miscalculated coverage. |
| **Conflicts-with** | New security library drops old plugin API. | Runtime crash/incompatibility. |
| **Requires-version-range** | Service A requires library B v5+. | Load/serialization errors. |
| **Must-precede** | Expand DB schema before new writer. | Query errors or data loss. |
| **Must-follow** | Drop old schema after consumers update. | Old consumers fail. |
| **Requires-restart** | Loaded library/process must reload. | Patch on disk, process still old. |
| **Requires-reboot** | Kernel/driver patch not yet active. | Vulnerable kernel remains running. |
| **Requires-coordination** | API producer/consumer change together. | Incompatible partial rollout. |
| **Runtime-linkage** | Patched image must roll out to right replicas. | New registry image, old production pods. |
| **Key/trust dependency** | New library requires CA/cert/signature profile. | Connection errors or weak fallbacks. |
| **Recovery dependency** | Data migration requires restore checkpoints. | Binary rolls back, but DB cannot revert. |
| **Control dependency** | New policy needs identity claim from IdP. | False denies or fail-open. |
| **Timing/capacity** | Node drain requires pod headroom. | Downtime or stalled rollout. |

Do not draw every relationship as a generic arrow "A depends on B". Record **edge type, verification condition, and owner**. Two co-located packages do not automatically dictate a mandatory install order.

## 5. Dependency Graph Model

**Nodes** can be assets, software versions, patch candidates, schemas/contracts, deployment tasks, prerequisites, maintenance actions, and verification gates. **Edges** can be requires, supersedes, conflicts, must-precede, deployed-from, validated-by, or runs-on.

~~~mermaid
flowchart LR
    A["Vendor advisory and affected version"] --> B["Select fixed runtime / library"]
    B --> C["Update dependency locks / BOM"]
    C --> D["Build immutable image"]
    D --> E["SBOM, provenance and vulnerability review"]
    E --> F["Integration + security negative tests"]
    F --> G["Canary deployment"]
    G --> H["Progressive production rollout"]
    H --> I["Runtime digest and health verification"]
    I --> J["Close finding with evidence"]
    K["Compatible schema expansion"] --> G
    L["Validated rollback / restore plan"] --> G
    M["Node capacity and readiness"] --> H
~~~

This is an **illustrative workflow DAG**, not a mandatory procedure for every product. Each edge should attach evidence: dependency resolution, schema compatibility, tests, ready nodes, or runtime version.

### Topological Order and Cycles

An acyclic **must-precede** graph can be topologically ordered; independent branches can run in parallel given sufficient isolation/capacity. If new A requires new B while new B only runs with new A, an implementation cycle exists requiring a **compatibility window, expand-contract, adapter/facade, or intermediate release**—not simply reordering steps.

## 6. Package Dependency Graph Differs from Installation Order

Package managers solve **build/runtime resolution**, whereas production rollout order must evaluate:

- Can old/new versions run concurrently safely?
- Are API, DB, and event contracts backward/forward compatible?
- Do Service A and B share state or a common tenant table?
- Does the cluster retain quorum/minimum available replicas during reboots?
- Do trust stores/key rotations need an overlap period?
- Can code roll back after data migration?
- Which security test/release gates are mandatory?

For example, fixing an HTTP library requires a new JDK, which requires a different base image, which brings different native libraries, and the export worker needs a new schema. **The dependency tree is an input, not the entire patch plan**.

## 7. Hard Prerequisites vs. Operational Prerequisites

**Hard prerequisite:** without it, the patch cannot install properly or the application cannot operate (e.g., ABI, minimum runtime, required schema).

**Operational prerequisite:** the patch may install, but lacks required safety/reliability without it (e.g., tested backup, drain, canary metrics, rollback plan).

| Layer | Hard Prerequisite | Operational Prerequisite |
| --- | --- | --- |
| OS/kernel | Required servicing/package manager or kernel ABI. | Node drain, reboot, image recovery. |
| Firmware/driver | Model/BIOS/firmware compatibility. | Vendor method, power/maintenance controls. |
| App/library | Supported API/SDK/JDK version. | Integration, regression, canary. |
| Database | Engine feature/schema version. | Restore drill, replication lag monitor. |
| Kubernetes | Supported version skew/feature gates. | Headroom, PDB, readiness. |
| IAM/crypto | Accepted keys/trust/claims. | Overlap rotation, audit, incident rollback. |

Stating "backup exists" or "version supports update" is insufficient. Acceptance criteria need **resource IDs, exact versions, readiness, test methods, owners, timestamps, and evidence**. An untested backup does not automatically satisfy a recovery prerequisite.

## 8. Supersedence, Cumulative Updates, and Backports

Some vendors release **cumulative updates** or metadata stating a new patch supersedes older ones. However, supersedence depends on **vendor, product, edition, build, release channel, and applicability rules**.

### Questions Before Selecting a Patch

1. Which product/build/architecture/channel does the asset run, and what is the evidence source?
2. What affected/fixed versions and prerequisites does the advisory specify?
3. Does the new patch actually supersede the old one in that exact profile?
4. Must a servicing component, firmware, or repository metadata be installed first?
5. Was the patch only downloaded/installed, or rebooted and **activated**?
6. Did the distro vendor backport the fix while keeping the upstream version string?
7. What detection logic does the scanner use; could naive version text comparison be wrong?

### Two Opposite Mistakes

**Installing every historical patch sequentially** despite a vendor cumulative update path creates redundant work or conflicts. Yet **installing a cumulative OS patch and assuming all third-party software, firmware, and drivers are fixed** mistakes the scope.

**Backports** can fix vulnerable code without bumping upstream major/minor versions. Therefore, never auto-dismiss scanner findings or auto-declare fixed based solely on version strings; require vendor advisories, package builds/revisions, patch metadata, and runtime readback.

## 9. Conflicts, Version Constraints, and API/ABI Compatibility

A patch altering a library can break dependents:

- Public APIs drop/change method signatures, breaking old plugins or adapters.
- Serialization schemas or default validations tighten, rejecting older messages.
- JDK upgrades drop support for older bytecode/clients.
- Base images swap native libraries or cryptographic providers.
- New TLS defaults break un-upgraded external vendors.
- New ORM/DB drivers alter transaction, pooling, or timeout behavior.
- Framework security updates change default endpoint matching or authorization.

### Green Build Does Not Guarantee Correct Runtime

Resolvers may pick metadata-valid versions, while failures surface only when reflection, dependency injection, class loading, JNI, serialization, or rare paths execute. Hence run **unit + integration + contract + compatibility + security regression + performance tests** covering affected paths.

| Question | Appropriate Evidence |
| --- | --- |
| Which version was resolved? | Dependency graph/lockfile for runtime configurations. |
| Which component demands a different version? | Dependency edge, framework BOM/constraints. |
| Does the vendor have another supported fix? | Advisory and supported release line. |
| Are APIs/ABIs actually compatible? | Contract/integration tests, startup logs, runtime checks. |
| Can old/new coexist? | Compatibility matrix and canary outcomes. |
| If immediate upgrade is blocked? | Compensating controls, residual risk, approved exception. |

## 10. Java/Maven/Gradle: Direct, Transitive, and Plugin Dependencies

In Java applications, A may pull B→C, where C holds a vulnerability. Forcing C to another version might fix the vulnerability while breaking A, or fall outside versions supported by the framework vendor.

### Illustrative Graph

~~~text
invoice-api (logical application)
  +-- web-framework (approved version)
  |     +-- json-library (older resolved version)   [candidate]
  +-- invoice-client-sdk (approved version)
  |     +-- http-client (older resolved version)    [candidate]
  +-- db-driver (approved version)

Proposed patch sequence:
  verify advisory applicability
    -> review framework/BOM compatible fixed versions
    -> upgrade/align dependency versions
    -> rebuild artifact and image
    -> inspect resolved dependency and packaged bytes
    -> run regression/security tests
    -> deploy canary and inspect runtime digest
~~~

Names/versions here are placeholders and do not represent real vulnerabilities.

### Maven BOM and `dependencyManagement`

BOMs help align versions; still inspect the **resolved dependency tree** and actually packaged artifact. Versions chosen by `dependencyManagement` do not guarantee what sits inside a built shaded/fat JAR.

~~~xml
<!-- Illustrative dependency management; replace with approved coordinates. -->
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>approved-platform-bom</artifactId>
      <version>APPROVED_TESTED_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

### Gradle and Build-Time Dependencies

Version catalogs, platforms, constraints, and dependency locking help prevent drift; examine every relevant configuration such as `runtimeClasspath`, `testRuntimeClasspath`, annotation processors, and build plugins. Build tool/plugin patches may require changing **CI runner JDKs, plugin APIs, or artifact provenance**, even if the app's runtime dependency graph is unchanged.

### "Fixes" That Create Fake-Green Dashboards

- Suppressing scanner findings indefinitely without owner/expiry/evidence.
- Excluding vulnerable packages from scan reports while keeping them in the image.
- Forcing dependency versions just to make the resolver pass while skipping ABI tests.
- Bumping versions in source but forgetting to rebuild/deploy.
- Closing tickets on PR merge without verifying deployed digests and runtime behavior.

## 11. OS/Kernel/Firmware: Prerequisites and Patch Activation

OS/firmware updates can depend on:

- Appropriate package manager/servicing capabilities.
- Kernel ABI, driver, and module compatibility.
- Reboot to activate new kernels/drivers/microcode.
- Secure Boot, TPM, signing chains, and hardware models.
- Vendor update paths through intermediate firmware/BIOS releases.
- HA pairs, cluster quorum, storage/network drivers, and DR recovery plans.

| Stage | Evidence | What Remains Unproven |
| --- | --- | --- |
| Downloaded | Patch in cache/repository. | Not yet installed. |
| Install transaction success | Package/update transaction succeeded. | Process/kernel may not have switched. |
| Reboot scheduled | Change has a maintenance plan. | Old kernel still running. |
| Reboot completed | Host boot event/uptime. | Must read effective kernel/driver version. |
| Effective fixed state | Version/build and vendor applicability on runtime. | Needs regression/control health checks. |

**Firmware is not for unconditional mass updating.** Wrong models or missing recovery can brick devices; require vendor-supported procedures, maintenance windows, power/capacity controls, and verified recovery plans.

## 12. Kubernetes Patch Dependencies: Cluster and Workloads

Upgrading Kubernetes can depend on **version compatibility across the control plane, kubelets, API clients, admission webhooks, CNI/CSI, controllers, runtimes, and application workloads**. No universal upgrade order applies to all providers/releases; follow the specific environment's version-skew/support matrix.

| Layer | Must Verify |
| --- | --- |
| Control plane | Supported source/target versions and managed-service prerequisites. |
| Node OS/runtime | Kernel, container runtime, CNI/CSI, and node pool compatibility. |
| API/admission | Removed/deprecated APIs, webhook/client compatibility. |
| Operators/add-ons | Supported Kubernetes versions and upgrade procedures. |
| Workloads | PodDisruptionBudgets, readiness, liveness, termination, replica counts. |
| Images | Digests, base image fixes, signatures/provenance, and registries. |
| Storage/network | PersistentVolumes, ingress, DNS, and network policies post-upgrade. |
| Observability | Log/metrics/audit agents remain active without creating evidence gaps. |

~~~mermaid
flowchart TD
    A["Vendor-supported upgrade path"] --> B["Version-skew and API deprecation review"]
    B --> C["Test cluster + operators and add-ons"]
    C --> D["Check headroom, PDB, backup and monitoring"]
    D --> E["Controlled control-plane change per platform"]
    E --> F["Node pool canary with drain / reboot"]
    F --> G["Progressive workload rollout"]
    G --> H["Network, storage and security regression"]
    H --> I["Runtime version verification and evidence"]
~~~

Kubernetes **control plane patching** and **application container patching** are distinct changes; success in one does not ensure CVEs are fixed in the other. Node draining must also account for capacity and non-disruptible workloads, including stateful data.

## 13. Database, API, and Event Contract Dependencies

A patch may alter schemas or contracts such that old/new versions must coexist during a rolling deploy. If a schema migration breaks old workers before workers upgrade, the application can lose availability or integrity.

### Expand–Migrate–Contract

1. **Expand:** add new schemas/formats compatible with old readers/writers.
2. **Migrate:** transition data and clients incrementally; dual-write only if source-of-truth is cleanly designed.
3. **Verify:** reconciliations, contract tests, constraint checks, and downstream verification.
4. **Contract:** remove old fields/formats once zero old consumers remain and rollback windows close.

~~~mermaid
flowchart LR
    A["Old schema + old clients"] --> B["Compatible schema expansion"]
    B --> C["Roll new API and worker versions"]
    C --> D["Backfill/migrate with data reconciliation"]
    D --> E["Verify no old consumers or messages"]
    E --> F["Contract obsolete schema"]
    E --> G["Recovery and roll-forward checkpoint"]
~~~

### Threat/Failure Cases

- New writer writes formats old readers cannot understand.
- Old worker processes new events and silently drops security-relevant fields.
- New authorization relies on a tenant column not yet properly backfilled.
- Schema locks stall critical queries.
- Aborted migrations leave inconsistent business records.
- Retries/replays cause duplicate side effects.
- Binary rollback after destructive DB migration is no longer feasible.

**Application rollback does not equal data rollback.** Once destructive migrations run, safety may exist only via **roll forward**, restoring from verified backups, or tested compatibility shims.

## 14. Security Control Dependencies When Updating Policies and Libraries

A security patch often changes **default protective behavior** rather than just fixing memory bugs. Examples:

- Frameworks switching from allowlisting a route group to deny-by-default.
- TLS libraries dropping weak protocols/ciphers, breaking un-upgraded legacy partners.
- Token validators enforcing issuer/audience or stricter key checks.
- ORMs applying stricter escaping/validation, affecting legacy payloads.
- Access-control policies adding device posture or new claims.
- Secret managers changing credential issuance before workloads support rotation.

### Questions Reviewers Must Ask

1. Which asset does the control protect and what was the original security requirement?
2. Does the patch change allow/deny, authentication, serialization, or error-handling semantics?
3. Do any clients/services still depend on the old behavior?
4. If a dependency is not yet upgraded, will the system **deny, degrade, retry, or fail open**?
5. Are legitimate users blocked (false denies), prompting workarounds or credential sharing?
6. Do logs, alerts, and evidence keep pace with the new behavior?
7. Do fallback paths inadvertently introduce a bypass?

### Example

A new JWT validator version rejects wrong-audience tokens as required, but the export worker previously forwarded tokens issued for API A to API B. Instead of disabling audience validation, fix the **token acquisition/binding flow** so each resource server receives an appropriately scoped token. This is a security dependency between patching and identity architecture.

## 15. External Vendor and Managed-Service Compatibility

SaaS relies on IdPs, payment APIs, email vendors, analytics SDKs, managed databases, cloud KMS, and logging services. Patches on either the organization's or provider's side can alter contracts.

### Dependencies to Track

| External Dependency | Risk | Verification Method |
| --- | --- | --- |
| **Partner API** | Protocol/field/signature changes or client SDK deprecated. | Contract tests, partner compatibility/certification. |
| **IdP/federation** | Signing key/claim/metadata changes break auth. | Controlled OIDC/SAML tests, key rotation overlap. |
| **Managed DB** | Engine patch alters SQL/driver, failover, or compatibility. | Vendor maintenance notices, query/replication tests. |
| **KMS/HSM** | New TLS/key API/protocol/client restrictions. | Encrypt/decrypt/sign tests, key recovery validation. |
| **Service mesh/ingress** | Proxy policy/hop headers shift, route/authz mismatch. | Direct-path/negative authz tests, traffic shifts. |
| **Monitoring agent** | Agent incompatible with new kernel/runtime. | Audit/metrics canary and source-health checks. |
| **License/vendor support** | Fixed version lies outside contract/support lifecycle. | Support matrix, terms, and remediation strategy. |

### Separating Organization-Owned and Provider-Owned Scope

A managed service patched by the provider at the infrastructure layer may not resolve vulnerabilities in **customer-side client libraries, configurations, IAM, or database schemas**. Record explicit owners and shared-responsibility boundaries; never close risks on a "maintenance complete" notice lacking evidence for customer-controlled layers.

## 16. Asset Inventory and Software Composition Come First

To evaluate dependencies, you must know the exact **affected population**, not just the VMs visible to a scanner.

### Critical Linkages

**Business service → deployed asset → runtime/image digest → software packages/SBOM → advisory/fixed version → required rollout actions → owner.**

| Asset Class | Discovery/Provenance | Patch Dependencies to Consider |
| --- | --- | --- |
| VM/server | Cloud/EDR IDs, OS build, installed/running packages. | OS/kernel/driver/reboot, application agents. |
| Container | Deployments, pod UIDs, immutable image digests, SBOMs. | Base image, app libraries, registry/rollout, node runtime. |
| Serverless | Function versions, runtimes, layer/dependency artifacts. | Provider runtime upgrades, layers, redeploy, invocation behavior. |
| Managed DB | Engine version, configs, replicas, clients. | Supported upgrade paths, driver compatibility, failover/schemas. |
| API/app | Routes, service versions, connected clients. | AuthN/AuthZ, contracts, gateways, upstream/downstream. |
| CI/CD artifact | Repository/commit, dependency graph, digest, signing provenance. | Toolchain/plugin updates, build runners, deploy gates. |
| Endpoint/OT | Firmware/driver/model, patchability, business owner. | Vendor prerequisites, maintenance/safety/availability. |

### A Pitfall Producing False Conclusions

A container image tag points to a new digest, yet Kubernetes pods still run the old digest. Concluding "fixed" from a **registry tag** without reading **actual pod `imageID`/digest** is insufficient. Similarly, patches installed on disk while processes have not restarted may leave vulnerable code loaded.

## 17. Vulnerability Intelligence and Dependency Applicability

Patch plans must match exact vulnerabilities to **specific assets**, avoiding blind upgrades across everything.

| Data | Role | Warning |
| --- | --- | --- |
| **CVE/vendor advisory** | Identifies issue and affected/fixed versions. | Not proof your asset is affected. |
| **CVSS** | Describes severity characteristics per rubric/version. | Does not describe full per-asset risk. |
| **CISA KEV** | Signal of known exploited vulnerability per catalog criteria. | Does not prove asset is compromised or patch order is compatible. |
| **EPSS** | Model/point-in-time estimate of exploitation likelihood. | Not an organization-specific breach probability. |
| **VEX/advisory applicability** | Indicates whether a product is affected or not. | Must verify scope accuracy, source, and status. |
| **SBOM/package inventory** | Identifies components/packages and artifacts. | Presence in source does not prove deployed/reachable. |
| **Runtime/reachability** | Identifies assets, endpoints, privileges, attacker paths. | Does not negate risk just because one test missed a code path. |

### Do Not Use CVSS as the Sole Ordering List

A security fix for an actively exploited public Internet API may deserve higher urgency than a low-exposure dependency patch, yet **if the first patch path requires a risky DB upgrade**, split short-term containment from long-term remediation. **Risk priority** and **implementation order** are distinct variables.

### Fixing the Right Vulnerability in the Wrong Component

If an advisory cites a runtime flaw in a TLS library, upgrading a Java HTTP client does not fix the base image's native TLS provider. Identify the **affected package/engine/component, deployment path, and active process**, not just the keyword "TLS".

## 18. Building and Verifying Dependency Graphs from Multiple Sources

Data sources may include:

- Vendor advisories, release notes, supported upgrade paths, and prerequisites.
- Maven/Gradle resolved graphs, SBOMs, and dependency lock states.
- OS package manager metadata, kernel/module inventories, firmware compatibility matrices.
- Kubernetes/control-plane/node/rollout history.
- IaC, deployment pipelines, registry digests, and release manifests.
- API/event/data contract tests, schema migration records.
- Service catalogs/dependency tracing, runtime telemetry, and owner walkthroughs.
- Change tickets, backup/DR tests, incident and rollback history.

### Do Not Treat Sources as Equivalent

**Vendor advisories** state which product versions are fixed; **runtime inventories** state what each asset actually runs; **integration tests** state functional compatibility; **production monitoring** reflects operational rollout impact. They substantiate different parts of the assurance argument.

### Version the Graph

Graphs need an **as-of timestamp, environment, release, source provenance, confidence, and unresolved edges**. A graph built from Release R1 source files does not prove Release R2 production looks the same.

## 19. Critical Path, Blockers, and Parallelization

Patch plans can run tasks in parallel, yet certain prerequisites dictate the earliest moment a fix truly takes effect.

### Hypothetical Task Example

| Task | Dependency | Planned Duration Unit | Completion Condition |
| --- | --- | --- | --- |
| P1: Select supported fixed version | Advisory and inventory | 1 time unit | Version applicability reviewed. |
| P2: Build artifact/SBOM | P1 | 2 | Reproducible/approved artifact. |
| P3: Expand DB schema | Design review | 3 | Backward compatibility tests. |
| P4: Integration/security tests | P2, P3 | 2 | Critical cases PASS. |
| P5: Canary | P4 | 1 | Security/health metrics PASS. |
| P6: Progressive rollout | P5, capacity ready | 2 | Target pods/assets upgraded. |
| P7: Runtime verification | P6 | 1 | Fixed state, no critical regressions. |

The **critical path** is the task chain whose total duration governs completion under the graph's assumptions. These durations illustrate logic only; never use them as real schedule forecasts. Conclude patching complete only when **P7 evidence** passes, not when P1 finishes.

### Non-Code Blockers

Missing owners, maintenance windows, vendor approvals, CI/KMS permissions, rollback capability, stable backups, data migration plans, or capacity can also be dependencies. Manage blockers by risk tier; never leave tickets waiting indefinitely without interim treatment.

## 20. Dependency Cycles and How to Break Them

A cycle can emerge:

- API v2 requires worker v2 to process the new format.
- Worker v2 runs only once schema v2 exists.
- Schema v2 may contract only after all API v1 instances leave the system.
- Yet API v1 persists for legacy tenants.

Upgrading everything simultaneously without a compatibility window risks heavy downtime and data corruption.

### Strategies

1. **Expand–contract** for schemas and events.
2. **Bridges/adapters** understanding old/new protocols.
3. **Versioned endpoints/events** with approved lifecycles.
4. **Feature flags** controlling behavior without creating permanent security bypasses.
5. **Parallel deployments** with traffic segmentation if data consistency permits.
6. **Separate migration phases** before removing old behavior.
7. **Interim risk-reduction controls** (exposure limits, IAM, scoped WAF virtual patches) while awaiting completion.

### Cycle Exit Criteria

"All services enabled v2" is insufficient. Prove **old clients are no longer active, backlog events are drained, schemas/data are reconciled, and controls remain intact**. A disabled feature flag does not remove a vulnerability if the old endpoint remains reachable.

## 21. Rollout Strategies and Shared-Dependency Risks

Rollout options:

| Strategy | Advantage | Risk / Dependency |
| --- | --- | --- |
| **All-at-once** | Short mixed-version window. | Large blast radius; hard rollback if DB state changed. |
| **Rolling** | Preserves availability if compatible. | Old/new coexist; schema/contract consistency. |
| **Canary** | Detects flaws on a small traffic slice. | Does canary represent critical paths/tenant tiers? |
| **Blue/green** | Shifts traffic between two environments. | Shared DB and side effects may be non-rollbackable. |
| **Ring deployment** | Tests across groups with distinct risk profiles. | Ring ordering; do not skip high-impact cohorts. |
| **Immutable replacement** | Rebuilds images/instances instead of in-place runtime edits. | Drift, session/job lifecycles, persistent storage. |
| **In-place patch** | Suits certain systems/appliances. | Reboots, rollback snapshots, configuration drift. |

### Dangerous Shared Dependencies

Two services may deploy independently while sharing a **database, queue schema, Redis cache keys, identity provider, or KMS**. Altering a shared component impacts all rings; a canary is not isolated if every ring hits the new DB schema. Reviewers must identify **common-mode failures**.

## 22. Rollback, Roll-Forward, and Recovery Plans

**Rollback** returns one or more components to a pre-change state, though it is not always feasible or safe. **Roll-forward** applies a subsequent change to fix the current state without reversing executed migrations.

### Document Reversibility Limits

| Component | Typical Rollback | Difficulty |
| --- | --- | --- |
| Stateless app | Deploy old image digest. | Tokens/schemas/feature flags may differ. |
| Database schema | Reverse migration or restore. | New/lost data, replication, irreversible DDL. |
| Firmware/kernel | Vendor-supported rollback/alternate boot. | Not supported on all devices. |
| Key/cert rotation | Temporary overlapping trust or policy-allowed key revert. | Revoked/compromised keys must never return just to fix errors. |
| Cloud managed service | Provider-supported downgrade/restore. | In-place downgrade not always available. |
| Queue/event schema | Dual consumers, versioned messages. | Old/new event backlogs and replay ordering. |

### Minimum Recovery Plan

1. **Trigger:** what causes halt/cancel/rollback/containment?
2. **Authority:** who decides, who executes, and how are security/data/product notified?
3. **Scope:** affected regions, nodes, tenants, services, and data state.
4. **Safe checkpoint:** backups/snapshots/artifacts/manifests, and how far restore was tested.
5. **Procedure:** documented actions per vendor/architecture; never assume scripts undo data changes.
6. **Security risk of rollback:** reverting to a vulnerable version increases exposure; requires compensating controls.
7. **Post-recovery verification:** data integrity, availability, security controls, audit, and effective state.
8. **Follow-up:** root cause, revised dependency graph, exception/risk, next patch path.

**Rollback can restore availability while reintroducing the vulnerability.** Reports must separate *service recovered* from *security requirement satisfied*.

## 23. Risk-Based Prioritization vs. Change Sequencing

When facing multiple vulnerabilities, use two independent decision axes:

1. **Risk priority:** which flaw poses the highest danger if left exposed?
2. **Execution dependency order:** which sequence ensures safe, accurate patching?

| Patch Case | Risk Priority | Sequence Considerations |
| --- | --- | --- |
| Known exploited Internet-facing API component | Potentially very high by scope/context. | Immediate interim containment while opening prerequisite workstreams. |
| Low-exposure library needing major framework upgrade | Depends on impact/exploitability. | Contract tests, supported versions, and migration. |
| Cluster OS patch requiring multi-node reboots | Depends on flaw/exposure. | Quorum/capacity, drain, maintenance, monitoring. |
| Database patch affecting authz queries | Potentially high due to multi-tenant risk. | Schema/data tests, release coexistence, rollback. |
| Patch for deprecated legacy device | Requires availability/safety review. | Vendor support, isolation/replacement, or exception. |

### Never Use Complexity as an Excuse to Defer High Risk Indefinitely

If a critical issue has protracted dependencies, apply verified interim exposure reductions such as **ingress/egress restrictions, segmentation, credential rotation, approved feature disablement, enhanced monitoring, rate controls**, or vendor mitigations. Measure their efficacy and residual risk; never label interim controls permanent patches.

## 24. Patch Windows, Capacity, and Coordinated Downtime

A change can be code-correct yet fail due to capacity:

- Rolling reboots across all nodes in one availability zone break quorum.
- Insufficient PodDisruptionBudgets stall upgrades.
- Untested DB failovers with high replica lag.
- Long-running exports terminated mid-migration.
- Oversized worker queue backlogs post-startup.
- Cache warm-ups spiking database load.
- Authentication/monitoring services undergoing maintenance simultaneously.

### Pre-Patch Readiness Review

**Service topology, redundancy, fault domains, spare capacity, data replication, queue depth, peak traffic, dependency maintenance, backup restore readiness, on-call staffing, and change freezes** must align with risk.

Never default to disabling PodDisruptionBudgets or escalating admin privileges just to force a rollout through. If guardrails must change, require explicit risk/change approval and verification.

## 25. Security Testing Dependencies: Tests Have Prerequisites Too

To conclude a fix works, tests must run against the **right artifact, environment, data contracts, policies, and runtime state**.

| Test Type | Required Dependency | Example Pitfall |
| --- | --- | --- |
| Unit | Accurate source/compiled dependency graph. | Testing against an old mocked library. |
| SCA/SBOM | Deployed build artifact/digest. | Scanning lockfiles while missing shaded JARs. |
| Compatibility | Old/new client/provider versions and schemas. | Testing v2↔v2 only, forgetting v1↔v2. |
| Integration | Realistic DB, IdP, queue, KMS, network. | Test mocks failing to reflect token policies. |
| Security negative | Threats/requirements, synthetic principals/resources. | Testing login/export happy paths only. |
| Performance/load | Realistic workloads, capacity, baselines. | Tiny canary masking memory/latency regressions. |
| Resilience | Authorized failure injection and recovery paths. | Skipping restart/reboot or collector outages. |
| Production readback | Asset version, digest, policy, health. | Relying on green CI despite old runtime. |

### Regression Strategy

Patches sometimes alter the very control needing protection. For example, an authentication parser fix needs tests for **wrong issuer/audience, replay, stale tokens, and recovery paths**—not just "valid user login succeeds". DB patches need tests for **transaction integrity, tenant-scoped access, and rollback/restore**.

## 26. Patch Lifecycle: Planned, Installed, Activated, Verified

A patch record should separate states to avoid false conclusions:

| State | Meaning | Evidence | Can Be Called "Fixed"? |
| --- | --- | --- | --- |
| **Detected/affected** | Asset/component falls in potentially affected set. | Inventory, advisory mapping. | No. |
| **Candidate selected** | Fixed version/mitigation chosen. | Advisory, compatibility review. | No. |
| **Prerequisites pending** | Dependencies/migrations/backups must be resolved. | Dependency register, blockers. | No. |
| **Approved/planned** | Change risk and rollout plan approved. | Approval/maintenance record. | No. |
| **Built/downloaded** | Artifact or installer ready. | Build digest/package manifest. | No. |
| **Installed/deployed** | Patch applied to partial/full assets. | Deployment/install records. | Not necessarily. |
| **Activated** | Runtime/process/kernel actually executes fixed code. | Runtime readback, reboot/restart, digest. | Insufficient if tests haven't passed. |
| **Verified** | Security fix and compatibility/health gates pass in scope. | Negative tests, scan applicability, monitoring. | May conclude within bounded scope. |
| **Partial/failed** | Old assets, regressions, or unmet prerequisites remain. | Observed failures and inventory gaps. | No. |
| **Exception/accepted risk** | Unmet; risk owner temporarily accepts per policy. | Risk record, expiry, interim controls. | No. |

### Do Not Auto-Transition States

An agent reporting "installed" does not prove the **new kernel booted**. A CI pipeline publishing a new image does not prove a Kubernetes Deployment rolled out. A scanner no longer seeing a CVE after an asset disappears does not prove the flaw was patched.

### Assessment Window

State environment, release, account/cluster, asset population, timestamp, and **effective version**. A version patched in canary does not automatically cover all replicas/regions.

## 27. Evidence Chain from Advisory to Runtime

Vulnerability closure requires strong linkage across:

1. **Advisory:** which software/versions are affected, and what is the fixed state?
2. **Asset:** which services, tenant tiers, deployments, and principals could be impacted?
3. **Package graph:** dependent libraries/runtimes/plugins, constraints, and conflicts.
4. **Change plan:** prerequisites, approvals, risk acceptance, and rollback.
5. **Source/build:** dependency resolution, commits, SBOM, artifact digests.
6. **Deployment:** release manifests, image digests/package versions, rollout history.
7. **Runtime:** actual loaded versions/OS kernels/builds, restarts/reboots, policies/configs.
8. **Tests:** vulnerability/negative tests, integration/contracts, resilience, data reconciliation.
9. **Observation:** production canary metrics, error rates, authz/audit health.
10. **Decision:** PASS/FAIL/PARTIAL/UNKNOWN, findings/exceptions, and retest conditions.

### Claim–Argument–Evidence

**Claim:** "In production release R, Invoice API workloads in population P upgraded the HTTP processing component to a fixed version matching advisory A, prerequisites were met, runtimes use the verified artifact, and key security/compatibility tests passed."

**Argument:** vendor advisory matches asset/version; patch candidate resolves affected state; dependency graph has no unresolved blockers; runtime activated the fix; tests prove vulnerability paths and business functions; observability shows no critical regressions within the window.

**Evidence:** advisory ref, package graph/lock state, signed build digest/SBOM, deployment readback, negative test results, canary data, source health, risk decision.

### Do Not Overstate Beyond the Evidence

Do not claim "all services secure" if only Invoice API in region A was tested. If workers remain un-upgraded, claims must state **partial** and track risk until workers are fixed. If scans cannot confirm vendor backports, record **pending applicability confirmation** rather than auto-marking PASS or falsely declaring vulnerable.

## 28. Sample Patch Dependency Record YAML

This template is **educational material**, not an executable patch manifest. Versions, IDs, and timestamps are hypothetical; substitute real advisories, owners, and evidence in practice.

~~~yaml
schema_version: "1.0"
record_type: "patch_dependency_plan"
plan_id: "PATCH-INV-EXAMPLE-004"
module: "SECURITY_SECURITY_ASSURANCE"
service: "invoice-saas"
environment: "production"
status: "ILLUSTRATIVE_NOT_EXECUTED"
security_objective: >
  Remediate an affected HTTP processing component without
  breaking tenant authorization, export jobs or availability.
advisory:
  reference: "VENDOR-ADVISORY-PLACEHOLDER"
  affected_component: "http-processing-library"
  affected_range: "TO_BE_VALIDATED"
  fixed_version: "APPROVED_FIXED_VERSION"
  applicability: "PENDING_VERIFICATION"
assets:
  - asset_id: "invoice-api-prod"
    current_artifact_digest: "TO_BE_OBSERVED"
  - asset_id: "invoice-export-worker-prod"
    current_artifact_digest: "TO_BE_OBSERVED"
dependencies:
  - id: "D-01"
    type: "requires"
    from: "fixed-http-library"
    to: "supported-framework-bom"
    validation: "resolved-runtime-graph-review"
  - id: "D-02"
    type: "must_precede"
    from: "compatible-schema-expansion"
    to: "deploy-new-worker"
    validation: "mixed-version-contract-tests"
  - id: "D-03"
    type: "requires"
    from: "production-rollout"
    to: "tested-backup-and-recovery"
    validation: "restore-drill-reference"
  - id: "D-04"
    type: "requires"
    from: "close-vulnerability-finding"
    to: "runtime-digest-and-security-verification"
    validation: "observed-results-by-asset"
conflicts:
  - id: "C-01"
    with: "legacy-export-plugin"
    expected_resolution: "upgrade-or-isolate-and-test"
    state: "OPEN"
rollout:
  method: "canary-then-progressive"
  required_gates:
    - "resolved-graph-reviewed"
    - "SBOM-and-provenance-validated"
    - "security-negative-tests-pass"
    - "old-new-contract-tests-pass"
    - "backup-restore-tested"
    - "canary-health-and-audit-pass"
  rollback:
    application: "previous-approved-image-digest"
    database: "NO_AUTOMATIC_SCHEMA_DOWNGRADE"
    authority: "Release-and-risk-owners"
validation:
  status: "NOT_TESTED"
  evidence_refs: []
  residual_risk: "NOT_ASSESSED"
  unknowns:
    - "Vendor applicability not confirmed"
    - "Legacy plugin compatibility unresolved"
owners:
  service: "Invoice Application Team"
  platform: "Platform Operations"
  database: "Data Platform Team"
  assessor: "Security Assurance"
  risk: "Invoice Security Risk Owner"
reassessment_triggers:
  - "new-advisory"
  - "dependency-or-schema-change"
  - "rollout-failure"
  - "new-affected-asset-found"
~~~

### Meaning of the Record

Because `C-01` is OPEN and tests are `NOT_TESTED`, this record **does not prove the patch is safe or risk has been reduced**. Dependency edges express necessary conditions; real sources and observed test results are required to transition to a verified state.

### Never Store Secrets

Do not put production credentials, private keys, bearer tokens, or real invoice data into patch plans. Evidence URLs/repository refs must be access-controlled, and logs/traces properly redacted.

## 29. Sample SQL to Identify Target Deployments Not Yet in Fixed State

Illustrative SQL example using common table expressions. Assumes the system has:

- **eligible_deployments**: in-scope deployment population for the environment, snapshot at assessment time.
- **deployed_components**: component inventory by exact artifact digest/package key.
- **patch_applicability**: approved fixed versions per advisory mapped with vendor/ecosystem awareness.
- **patch_verifications**: test results per deployment/artifact and period.

~~~sql
-- Illustrative normalized assessment; version comparison is
-- performed upstream by ecosystem/vendor-aware applicability.
WITH eligible AS (
    SELECT deployment_id, environment, artifact_digest
    FROM eligible_deployments
    WHERE environment = 'production'
      AND in_scope = TRUE
      AND active_at_assessment = TRUE
),
applicability AS (
    SELECT
        c.deployment_id,
        c.artifact_digest,
        a.advisory_id,
        a.applicability_state,
        a.fixed_state
    FROM deployed_components c
    JOIN patch_applicability a
      ON a.component_identity = c.component_identity
     AND a.component_version = c.component_version
    WHERE a.advisory_id = :advisory_id
),
evaluated AS (
    SELECT
        e.deployment_id,
        e.artifact_digest,
        a.applicability_state,
        a.fixed_state,
        v.verification_status,
        v.tested_artifact_digest
    FROM eligible e
    LEFT JOIN applicability a
      ON a.deployment_id = e.deployment_id
     AND a.artifact_digest = e.artifact_digest
    LEFT JOIN patch_verifications v
      ON v.deployment_id = e.deployment_id
     AND v.advisory_id = :advisory_id
)
SELECT
    deployment_id,
    artifact_digest,
    applicability_state,
    fixed_state,
    verification_status,
    CASE
      WHEN applicability_state IS NULL
        THEN 'UNKNOWN_APPLICABILITY'
      WHEN applicability_state = 'NOT_AFFECTED'
        THEN 'NOT_AFFECTED_REVIEW'
      WHEN fixed_state = 'FIXED'
       AND verification_status = 'PASS'
       AND tested_artifact_digest = artifact_digest
        THEN 'VERIFIED_FIXED'
      ELSE 'NEEDS_ACTION_OR_EVIDENCE'
    END AS assessment_outcome
FROM evaluated;
~~~

### Important Preconditions Before Using the Query

1. **Version ordering** must be determined by package ecosystem/vendor, never via SQL string comparison like `'2.10'` vs `'2.9'`.
2. Join tables need unique constraints or deduplication to avoid multiplying deployment rows.
3. A missing `LEFT JOIN` component match may be an **inventory gap**, not `NOT_AFFECTED` by default.
4. Scanning findings should have dedicated false-positive/backport review states linked to evidence.
5. Tests must bind to the exact **`artifact_digest`**, not just deployment name.
6. "`active_at_assessment`" requires reliable time windows and snapshots; ephemeral workloads also carry historical exposure.
7. `FIXED` status in the table must originate from advisory applicability, while verification `PASS` provides **additional independent evidence**.
8. Deployments with multiple affected components must be evaluated per advisory/component, not arbitrarily collapsed.

## 30. Measurement: Metrics Must Pair with Denominators

A patch dashboard claiming "98% compliant" may miss undiscovered assets or measure only installed packages instead of activated runtimes.

| Metric ID | Definition and Unit | Caveat |
| --- | --- | --- |
| **PD-01** | **Affected-asset discovery coverage** = reconciled affected assets / independently known eligible assets. | Unknown assets are not automatically out of scope. |
| **PD-02** | **Dependency mapping coverage** = material patches with reviewed prerequisite/conflict graphs / material patches needing review. | Graph existence does not mean accuracy. |
| **PD-03** | **Unresolved prerequisite count** by criticality, owner, and age. | Do not weight all blockers equally. |
| **PD-04** | **Dependency conflict resolution latency** from detection to decision/tested solution. | Resolved ticket may not yet be deployed. |
| **PD-05** | **Verified fixed runtime coverage** = eligible affected deployments with active fixed artifacts and passing tests / eligible affected deployments. | Separate unknown evidence. |
| **PD-06** | **Patch activation gap** = installed assets not yet rebooted/restarted/activated / installed assets requiring activation. | Some fixes require no reboot. |
| **PD-07** | **Rollback readiness** = planned changes with appropriately tested recovery procedures / changes requiring recovery gates. | Backup exists ≠ restore works. |
| **PD-08** | **Mixed-version contract test coverage** = tested old/new combinations / combinations identified in support plan. | Suite may not represent all clients. |
| **PD-09** | **Risk-weighted exposure time** = distribution of time assets remain vulnerable in affected window, segmented by criticality. | Do not replace with simple averages. |
| **PD-10** | **Patch regression escape** = confirmed critical post-patch regressions in period, by population/volume. | Low count may reflect poor monitoring. |
| **PD-11** | **Patch deployment lead time** from approved candidate to verified fixed state; p50/p95 and blocked cases. | Speed does not equal safety. |
| **PD-12** | **Patch dependency evidence freshness** = plans with still-valid version/asset/runtime evidence / in-scope plans. | R1 snapshot does not prove R2. |
| **PD-13** | **Overdue temporary mitigations** = overdue exceptions/virtual patches, by impact. | Compensating controls are not actual patches. |
| **PD-14** | **Runtime artifact alignment** = instances running approved digests/builds / production instance population. | Ephemeral systems need event history. |
| **PD-15** | **Reboot/restart effectiveness** = required activations with effective runtime readback / planned required activations. | Reboot logs are only one source. |
| **PD-16** | **Dependency-induced patch failures** = rollout failures verified caused by prerequisites/conflicts, per release/change population. | Risk of misattribution; needs root-cause review. |
| **PD-17** | **Finding closure verification** = findings passing retest on exact asset/digest / findings due for closure. | Do not use scanner disappearance as PASS. |
| **PD-18** | **Telemetry/source health** = required sources meeting freshness/completeness / sources in evidence inventory. | Heartbeat does not guarantee all events. |

### A Bounded Conclusion

"Of 100 eligible production deployments in the reconciled inventory, 94 have active fixed artifacts and sufficient tests; 3 have not rolled out, 2 lack runtime evidence, and 1 has an unresolved conflict." Never write "94% of risk eliminated" because impact and severity vary.

### Critical Gates

Critical/public-facing assets or actively exploited vulnerabilities may carry **mandatory risk gates**; a good fleet average never compensates for one exposed critical asset. Thresholds, SLAs, and exception authority must come from approved risk policy, not arbitrary global numbers.

## 31. Patch Dependency Test Suite: Positive, Negative, and Failure-Mode

Tests should use **synthetic tenants/test workloads, staging, and controlled canaries**; never cause outages or access real data unauthorized.

| Test ID | Scenario | Expected Evidence/Outcome |
| --- | --- | --- |
| **PD-T01** | Patch candidate lacks hard prerequisite. | Gate detects and blocks flawed rollout/install. |
| **PD-T02** | Superseded update selected by mistake. | Vendor metadata verifies correct patch chain. |
| **PD-T03** | Conflict between framework patch and old plugin. | Compatibility test FAILS; treated before deploy. |
| **PD-T04** | Old transitive dependency in resolved graph. | Scan/lock validation flags affected component. |
| **PD-T05** | Source dependency fixed, fat JAR holds old version. | Artifact inspection catches it; ticket stays open. |
| **PD-T06** | Registry tag updated, pod runs old digest. | Runtime verification FAILS/PARTIAL. |
| **PD-T07** | OS patch installed, not rebooted. | Activation metric does not PASS. |
| **PD-T08** | Rebooted, loaded kernel/driver unchanged. | Effective version readback detects mismatch. |
| **PD-T09** | Firmware patch mismatches model/prerequisite. | Vendor compatibility gate blocks. |
| **PD-T10** | Control plane upgraded, old add-on unsupported. | Preflight compatibility review/test fails. |
| **PD-T11** | Node pool drain lacks capacity/PDB headroom. | Rollout pauses safely without breaking quorum. |
| **PD-T12** | New app reads old DB schema. | Defined compatible behavior or gate fails. |
| **PD-T13** | Old worker processes new event schema. | Contract test verifies backward compatibility. |
| **PD-T14** | DB migration fails mid-way. | Retry/rollback/roll-forward strategy and data integrity hold. |
| **PD-T15** | Binary rollback after schema contraction. | Plan recognizes incompatibility; avoids unsafe down-migration. |
| **PD-T16** | Patch alters JWT audience validation. | Wrong-audience negative tests PASS; valid flow fixed properly. |
| **PD-T17** | TLS patch drops weak cipher used by partner. | Controlled partner test and approved transition; validation not disabled. |
| **PD-T18** | KMS/signing key rotation mid-rollout. | New/old trust valid in window; no unauthorized fallback. |
| **PD-T19** | IdP/DB/vendor dependency timeout during canary. | Failure behavior and rollback/containment follow policy. |
| **PD-T20** | Canary lacks critical export traffic. | Evidence gap detected; scope not concluded sufficient. |
| **PD-T21** | Full availability zone upgrades concurrently. | Capacity/anti-affinity/quorum guardrails prevent outage. |
| **PD-T22** | CI runner builds artifact without SBOM/provenance. | Deploy gate blocks per baseline. |
| **PD-T23** | Scanner false positive due to vendor backport. | Applicability review with advisory evidence; not auto-dismissed. |
| **PD-T24** | New asset discovered after ticket closed. | Reopen/reassess population and residual risk. |
| **PD-T25** | Collector/audit source goes silent during rollout. | UNKNOWN/PAUSE per policy; dashboard does not turn green. |
| **PD-T26** | New container image has security behavior regression. | Negative tests detect bypass; rollback/containment triggered. |
| **PD-T27** | Patch rollback restores old vulnerable binary. | Risk exception/containment and new patch plan; not marked fixed. |
| **PD-T28** | Long-running export job terminated mid-upgrade. | Idempotency/restart/reconciliation match contract. |
| **PD-T29** | Signed export URL works after role revocation. | Outcome checked against policy; gap/threat flagged if beyond window. |
| **PD-T30** | Patch on 99 pods, 1 old pod remains. | Coverage accurately reports 99/100; does not auto-PASS all. |
| **PD-T31** | Production deploys fixed image with wrong release manifest. | Provenance/approved digest gate catches mismatch. |
| **PD-T32** | Backup exists, restore with old key fails. | Recovery prerequisite FAILS; destructive change blocked. |

### Complete Test Artifacts

Each test record includes **requirement/threat ID, patch plan/dependency edge, asset, old/target versions, preconditions, expected, observed, evidence source/time, status (PASS/FAIL/INCONCLUSIVE), owner, and retest**. Test runs in synthetic environments do not prove production readiness unless **scope equivalence** is evaluated.

## 32. Case Study: Patching a Library Across a Multi-Dependency Invoice SaaS

### 32.1. Hypothetical Context

Invoice SaaS serves enterprise customers with:

- **Invoice API:** Java/Spring handling authentication, business authorization, and export job creation.
- **Export worker:** Java service consuming queue messages, reading tenant-scoped data, and generating CSV/PDFs.
- **Shared database:** PostgreSQL with schemas serving APIs and workers.
- **Event consumers:** analytics and notification services.
- **Kubernetes:** deployments spanning multiple node pools and two fault zones.
- **CI/CD:** artifact builds, SBOMs, registry, deployment manifests.
- **Cloud platform:** KMS, object storage, managed ingress, and IdP.

A hypothetical vendor advisory reports a vulnerability in an HTTP serialization component. The team determines Invoice API and Export worker may use affected components across different versions.

**Business requirement:** remediate exposure within approved deadlines without breaking cross-tenant authorization or dropping in-flight export jobs.

### 32.2. Dependency Graph After Inventory

~~~mermaid
flowchart TD
    V["Advisory A: affected component"] --> API["Invoice API dependency graph"]
    V --> WORK["Export worker dependency graph"]
    API --> BOM["Framework BOM / JDK compatibility"]
    WORK --> SDK["Legacy export SDK conflict"]
    BOM --> IMG["Updated base image and build"]
    SDK --> ADAPT["Adapt SDK or select supported patch path"]
    IMG --> CT["Mixed-version API + event contract tests"]
    ADAPT --> CT
    DB["Compatible database schema"] --> CT
    CT --> CAN["Canary rollout"]
    REC["Backup restore + rollback/roll-forward plan"] --> CAN
    CAN --> PROD["Production rings / node capacity"]
    PROD --> VERIFY["Runtime digest + authz + export verification"]
    VERIFY --> CLOSE["Time-scoped security assurance conclusion"]
~~~

### 32.3. Initial Findings

| Finding ID | Observation | Risk |
| --- | --- | --- |
| **F-PD-01** | API fixed dependency declared in source, image not rebuilt. | "Patched" in repo, vulnerable in runtime. |
| **F-PD-02** | Old worker SDK incompatible with candidate fixed version. | Forced upgrade may crash or cause deserialization errors. |
| **F-PD-03** | Client v2 changed event field `tenantScope` into a new object. | Old worker ignores context or fails event parsing. |
| **F-PD-04** | Planned schema migration drops `tenant_id` column prematurely. | Old workers/queries may misread or lose data. |
| **F-PD-05** | Cluster has capacity only when no other maintenance runs. | Rolling node patches risk dropping availability below SLO. |
| **F-PD-06** | Base image fixed, runtime digest still old on one node pool. | Part of affected population stays exposed. |
| **F-PD-07** | Backup created, never tested restoring with current key version. | Insufficient recovery assurance for migration. |
| **F-PD-08** | Audit collector unverified with new runtime. | Potential loss of export/authorization evidence. |
| **F-PD-09** | Ticket closed on canary PASS while region B remains un-upgraded. | Closure claim exceeds evidence. |
| **F-PD-10** | Old vendor SDK lacks any supported fix. | Needs migration/containment/risk handling. |

### 32.4. Distinguishing Immediate vs. Long-Term Risk Treatment

**Primary remediation path:** select supported fixed version; verify framework/JDK compatibility; fix SDK; expand schema without breaking old workers; build images; run mixed-version/security tests; canary; progressive rollout; runtime verification.

**While dependencies remain unresolved:** the risk owner may approve **exposure/endpoint limits, rate controls, segmentation, temporary workload privilege reduction, or heightened monitoring/containment** if suited to threat and operations. These measures must be tested for efficacy and never called "patch installed".

### 32.5. Proposed Rollout Plan

| Phase | Entry Criteria | Work | Gate Exit Evidence |
| --- | --- | --- | --- |
| **Discover** | Clear advisory scope. | Link affected component→assets/digests. | Reviewed asset/scan/SBOM mapping. |
| **Prepare** | Owners/criticality/risk verified. | Resolve SDK conflict, design compatible schema. | Dependency matrix, ADR/approval. |
| **Build** | Candidate versions approved. | Rebuild images, SBOM, and provenance. | Immutable digest, approved graph. |
| **Preproduction** | Sufficiently equivalent test env. | Positive/negative, old/new contracts, data restore. | Test evidence and known gaps. |
| **Canary** | Recovery and monitoring ready. | Deploy subset by traffic/risk; test exports. | Health, authz, audit, data integrity. |
| **Progressive** | Canary gate PASSES. | Roll out by region/cohort, bounding concurrent disruption. | Deployment graph and per-ring results. |
| **Verify** | Target population rollout complete. | Read active versions/digests, reassess. | Runtime, security tests, residual gaps. |
| **Close** | No unapproved blockers. | Update findings/exceptions, archive evidence. | Assessor/risk authority decision. |

### 32.6. Negative Tests Matter More Than "Application Starts"

**Cross-tenant scenario:** tenant A user submits an export request containing an invoice belonging to B. After upgrading the HTTP serialization component, API/worker must still **DENY and generate no file containing B**, even when messages traverse version adapters.

**Replay scenario:** identical job event delivered twice during the mixed-version window; worker must process idempotently/reconcile per business contract.

**Revocation scenario:** account or permission changes while export is queued; expected behavior must be defined by business/security policy and tested.

**Failure scenario:** KMS/IdP temporarily unavailable or audit source fails; prevent patches from silently creating insecure fallbacks while monitoring stays green.

### 32.7. Sample Assessed Outcome

In this example no real runtime tests exist yet. Thus the outcome table must stay:

| Requirement | Required Evidence | Status |
| --- | --- | --- |
| All affected artifacts identified. | Inventory + SBOM + runtime digests. | PENDING |
| Legacy SDK conflict resolved. | Supported version + integration tests. | PENDING |
| Old/new events remain safe. | Contract & negative authorization tests. | PENDING |
| Schema migrations reversible/managed. | Data reconciliation, restore or roll-forward drill. | PENDING |
| Runtime assets fixed. | Per-region/pod exact digests/versions. | PENDING |
| Security/availability unaffected. | Production-like + canary evidence. | PENDING |

**Never flip PENDING to PASS** merely because a roadmap exists. If region B is un-upgraded, report partial coverage and risk exposure; if a critical authz test fails, stop/reassess per policy regardless of good latency metrics.

### 32.8. Acceptable Conclusion Statement

> "For Invoice API and Export worker in release R scope, dependency patching has been reviewed across framework, SDK, images, DB schema, queue contracts, and Kubernetes rollout. Concluding fixed awaits effective runtime versions, contract/negative tests, and deployment readback per production region; temporary controls and residual risks are tracked separately."

This statement **does not pretend work is finished** and can convert into an assurance claim once real evidence is complete.

## 33. Java/JUnit Example: Contract Test Protecting Mixed-Version Rollout

A serialization library patch can break compatibility between old export workers and a new API. The example below checks that **a message with extra fields does not drop trusted tenant binding** in a compatibility-designed consumer. It illustrates a test linking a **dependency constraint to a security requirement**.

~~~java
// Illustrative JUnit 5 + Jackson test. It is not production code.
// An actual project must provide approved dependencies and schemas.
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class ExportEventCompatibilityTest {
    record ExportJobV1(
        String jobId,
        String verifiedTenantId,
        String resourceId
    ) {}

    // Permissive parsing of unknown fields is allowed ONLY if the
    // contract explicitly permits it. Authentication and integrity
    // of the message must be verified outside this parsing test.
    private final ObjectMapper mapper = new ObjectMapper()
        .configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            false);

    @Test
    void oldConsumerPreservesMandatoryTrustedTenantField()
            throws Exception {
        String event = """
            {
              "jobId": "canary-job-01",
              "verifiedTenantId": "tenant-a",
              "resourceId": "invoice-a",
              "schemaVersion": 2,
              "traceRef": "example-trace"
            }
            """;

        ExportJobV1 decoded =
            mapper.readValue(event, ExportJobV1.class);

        assertEquals("tenant-a", decoded.verifiedTenantId());
        assertEquals("invoice-a", decoded.resourceId());
    }

    @Test
    void missingTenantBindingIsNotAcceptedByBusinessLayer()
            throws Exception {
        String event = """
            {
              "jobId": "canary-job-02",
              "resourceId": "invoice-a"
            }
            """;

        ExportJobV1 decoded =
            mapper.readValue(event, ExportJobV1.class);

        // This simulates a domain validator. Real consumers must
        // also verify message provenance and server-owned job state.
        assertThrows(IllegalArgumentException.class, () -> {
            if (decoded.verifiedTenantId() == null
                    || decoded.verifiedTenantId().isBlank()) {
                throw new IllegalArgumentException(
                    "Missing verified tenant binding");
            }
        });
    }
}
~~~

### What Does This Test Prove?

- The consumer deserializes an event containing extra fields if permitted by contract.
- The illustrative validator rejects messages missing a mandatory trusted-tenant field.

### What Does It **Not** Prove?

1. **That `verifiedTenantId` is actually trusted:** event data could still be forged by a malicious producer; server-owned job lookups, broker ACLs, and signatures/provenance are needed where appropriate.
2. **Proper authorization:** the worker must still verify job ID, actor, resource, and effective data permissions.
3. **All schemas compatible:** the test covers only two JSON strings, not full schema evolution/mixed versions.
4. **No side effects:** idempotency, DB transactions, retries, and output files must be tested separately.
5. **Correct patch deployed:** CI test runs do not prove runtime images are fixed.

### Why Not Test JSON Parsing Alone?

A new contract dropping a security-critical field can **parse cleanly while losing authorization context**. Tests must bind schema compatibility to **security invariants**, not just "throws no exception".

## 34. Failure Injection and Testing Rollback Dependencies

Before high-impact changes, rehearse in authorized environments:

- Restart/reboot a canary node; verify queue draining and pod scheduling.
- Fail a dependency like DB replica/IdP/KMS in a guarded sandbox.
- Temporarily delay event delivery to test dual-version consumers.
- Revoke a test credential post-patch; verify effective denial.
- Deploy a canary image with a wrong digest to test admission/deployment gates.
- Test restoring a test snapshot using the key/version production relies upon.
- Simulate an audit collector outage to confirm the dashboard switches to UNKNOWN.
- Trigger a controlled rollback to an approved prior image, then run security regressions.

### Four Milestones to Separate

**T0 – Change initiated:** deployment/installer starts.

**T1 – Component activated:** process/host/pod executes the fixed state.

**T2 – Security invariant verified:** negative/regression tests yield right outcomes.

**T3 – Operationally stable:** monitoring passes within the approved observation window.

Depending on requirements, patched status may demand T2/T3. Never use **T0 or a clean installer return** as effective remediation time.

### Safety

Experiments require owners, targets, stop conditions, SLO guardrails, and data protection. Never shut down critical systems, corrupt production databases, or expose customer data to "prove recovery" without proper authority, plans, and environments.

## 35. Patch Dependency Evidence Quality

Evidence lacking provenance/time/version leads to false conclusions. For instance, a screenshot showing a fixed package on a test node tells an assessor neither which node nor when.

| Quality | Verification Question |
| --- | --- |
| **Relevance** | Does evidence prove the right prerequisite, asset, version, and requirement? |
| **Completeness** | Does it cover all regions, replicas, node pools, tenants, and affected artifacts? |
| **Accuracy** | Do scanners/version mappers handle backports, duplicates, and ecosystem semantics? |
| **Freshness** | Was evidence collected after deploy/reboot/last relevant change? |
| **Integrity** | Could source reports be altered unauthorized; do logs have traces or checksums where needed? |
| **Provenance** | Who/which tool collected it, under what policy/config/version, and when? |
| **Repeatability** | Are test methods, inputs, and observed outcomes reproducible? |
| **Independence** | Does a source independent of the patching tool/actor verify state? |
| **Availability** | Were telemetry/scanners/collectors healthy during the evaluation window? |
| **Limitations** | Are unassessed clients, artifacts, shared dependencies, or exceptions clear? |

### Protecting the Evidence Store

Patch evidence can disclose hostnames, versions, CVEs, admin routes, deployment topologies, privileges, and personnel info. Enforce access controls, redaction, retention, integrity, and auditing; keep production secrets and customer data out of test logs.

### Refutable Claims

If the build pipeline reports image D fixed while production runtime evidence shows image C, you cannot cherry-pick the CI screenshot to mark PASS. Record an **evidence conflict**, resolve the cause, and conclude PARTIAL/FAIL/UNKNOWN matching context.

## 36. Continuous Patch Dependency Assurance

Patch dependency graphs quickly go stale when:

- New assets are provisioned/declared, node pools scale, or workloads change digests.
- New security advisories affect a transitive dependency.
- Framework/JDK/base image or managed service versions update.
- Database schemas/event contracts change while old consumers still run.
- Vendors mandate new prerequisites or issue advisory corrections.
- Runtime config/IAM/trust/crypto policies change.
- Key rotations/IdP/vendor API behaviors change.
- Incidents, penetration tests, or monitoring uncover regressions.

### Continuous Loop

~~~mermaid
flowchart TD
    A["Asset and vulnerability inventory"] --> B["Candidate fixes and dependency graph"]
    B --> C["Risk, prerequisite and compatibility review"]
    C --> D["Build / test / release gate"]
    D --> E["Canary / progressive rollout"]
    E --> F["Runtime verification and security tests"]
    F --> G{"Fixed and acceptable residual risk?"}
    G -- "No / unknown" --> H["Finding, rollback/containment or rework"]
    H --> C
    G -- "Yes within scope" --> I["Versioned assurance evidence"]
    I --> J["Monitor drift, assets, advisories and service changes"]
    J --> A
~~~

### Useful Automation

- Detect new CVE/advisory candidates and affected packages.
- Compare SBOMs/runtime digests against approved fixed states.
- Validate prerequisite graphs, cycles, and unsupported versions.
- Gate changes lacking owners, provenance, tests, or rollback readiness.
- Detect mixed-version conflicts/old replicas, missing reboots, stale kernels.
- Trigger reassessment when schema/event/API dependencies or cloud resources change.
- Alert if scanners/telemetry drop during a window and mark **UNKNOWN**.

### Automation Does Not Replace All Judgment

A valid version graph does not prove business transactions work, and a green scanner does not replace data-integrity tests. Assurance still needs reviewers/owners evaluating **threat models, cross-tenant behavior, recovery capability, and residual risk**.

## 37. RACI and Accountability Across the Patch Dependency Chain

Patch dependencies typically span teams: vendor advisories in Security, package graphs in Dev, images in CI, nodes in Platform, schemas in Data, SLAs in Product. Without clear ownership, an abandoned prerequisite prolongs exposure.

| Role | Responsibility |
| --- | --- |
| **Vulnerability management lead** | Defines affected scope, risk priority, remediation/exception tracking. |
| **Application/service owner** | Code/runtime dependencies, API/event compatibility, functional/security tests. |
| **Platform/OS owner** | Nodes/kernels/firmware, Kubernetes, infrastructure prerequisites, reboot/capacity. |
| **DB/data owner** | Schema migrations, backup/restore, data integrity, retention, transaction semantics. |
| **Identity/crypto owner** | Trust stores, keys/certificates, token policies, auth dependencies. |
| **CI/CD/supply-chain owner** | Artifact provenance, SBOMs, dependency locks, signed deployments. |
| **Release/change manager** | Plans/gates, scheduling, rings, rollback, and production change coordination. |
| **SOC/incident response** | Exposure monitoring, detections, and interim containment. |
| **Security assurance reviewer** | Challenges dependency assumptions, test evidence, effective states, and conclusions. |
| **Business/risk owner** | Risk appetite, downtime/impact trade-offs, residual risk acceptance. |

### Illustrative RACI

**R** executes; **A** is ultimately accountable; **C** is consulted; **I** is informed.

| Activity | Security/VM | App | Platform | Data | Assurance | Risk Owner |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Advisory applicability and affected assets | **A/R** | C | C | C | C | I |
| Dependency graph and supported fix | C | **A/R** | R | C | C | I |
| DB schema compatibility/restore | C | C | C | **A/R** | C | I |
| Deployment/reboot readiness | C | R | **A/R** | C | C | I |
| Security and regression tests | R | **A/R** | R | R | C | I |
| Independent evidence/retest review | C | C | C | C | **A/R** | I |
| Unresolved residual risk decision | C | C | C | C | C | **A/R** |

Smaller teams may combine roles, yet avoid allowing the sole patch implementer to **self-verify all critical controls and self-accept remaining risk**.

## 38. Exceptions and Residual Risk When Prerequisites Cannot Be Met

Not every patch can be installed immediately: legacy SDKs, vendor-unsupported hardware, irreversible DB migrations, cloud regions with strict uptime mandates, or unsupported hardware.

### An Exception Must Contain

1. **Affected asset/deployment/tenant scope:** specific, not merely "legacy systems".
2. **Vulnerability/advisory ID:** version, applicability, risk impact.
3. **Blocked dependency:** which prerequisite/conflict is unresolved, status evidence.
4. **Existing controls and limits:** what is proven operational?
5. **Temporary mitigations:** segmentation, disabling affected routes, narrowing privileges, monitoring, vendor workarounds.
6. **Security verification:** tests for the mitigation and threat path, not just config screenshots.
7. **Owner/approver:** remediation owner and risk acceptance authority.
8. **Expiry/review trigger:** reassessment date or condition.
9. **Remediation roadmap:** resolving dependencies, upgrade/replacement, planned milestones.
10. **Current vs. target residual risk:** never lower current risk based on undeployed future work.
11. **Contract/compliance obligations:** internal sign-offs cannot waive mandatory obligations.
12. **Exit/closure conditions:** patch active and tested, or decision validly changed.

### Virtual Patches Are Not Software Patches

A WAF rule or network restriction may reduce attack surface in the interim, but does not fix vulnerable code/packages and can be bypassed via internal paths. Classify accurately as **compensating mitigation**, test efficacy, and track drift/expiry.

### Deferral Decisions Must Be Reviewed Over Time

If a vulnerability enters a known-exploited catalog or a new Internet-facing route appears, risk changes. A previously acceptable exception may need immediate escalation; never wait for expiry when threats or impact shift materially.

## 39. Design Review and Release Decisions for Patch Dependencies

A patch review may conclude:

- **Ready to deploy:** prerequisites, compatibility, tests, recovery, and change controls met for scope.
- **Ready with conditions:** remaining items required before production/full rollout; clear owners/gates.
- **Needs rework:** unsupported target, conflict, or unsafe migration.
- **Pending evidence:** design may work, but lacks tests/runtime/restore proof.
- **Emergency mitigation authorized:** interim containment applied per incident process while long-term fix proceeds.
- **Partial rollout:** some assets/regions fixed; remainder carries findings/exceptions.
- **Verified fixed (scope-limited):** runtime/versions and tests passed for defined population/time window.

### Short Decision Table

| Decision Dimension | Evaluation Question | Example Failing Condition |
| --- | --- | --- |
| Vulnerability applicability | Does fix address exact affected version/asset? | Wrong package or unverified backport. |
| Dependency completeness | Are hard prerequisites/conflicts resolved? | Legacy SDK incompatible, no migration. |
| Operational readiness | Are capacity, backup/restore, and monitoring ready? | PDB unsatisfied or restore failed. |
| Security tests | Do negative paths and control invariants pass? | Cross-tenant export unexpectedly ALLOWED. |
| Runtime verification | Is artifact/OS kernel active at right version? | One node pool runs old digest. |
| Risk & change authority | Are exceptions and release decisions properly authorized? | Critical risk self-signed without risk owner. |
| Evidence quality | Do observations include provenance/time/scope? | CI screenshot only, lacking deploy evidence. |

### Honest Decision Statement Example

> "Security advisory A and the dependency graph of Invoice API release R were reviewed. The candidate fix is confirmed compatible in staging, but export worker SDK conflict C-01 and the DB restore test have not passed. Do not proceed to full production rollout under the current plan; owners must resolve blockers, enforce tested interim controls per risk decision, and re-run contract/security/recovery gates. There is no basis yet to call production vulnerabilities fixed."

Such a statement is far more useful than "Patch blocked" because it names **specific causes, risks, next steps, and scope**.

## 40. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong | Improvement |
| --- | --- | --- |
| **Installed = fixed** | On-disk packages may not be active. | Runtime versions, restarts/reboots, negative tests. |
| **PR merged = remediated** | Image unbuilt/undeployed or pods run old digests. | Build→digest→deployment→runtime trace. |
| **Dependency tree = rollout order** | Ignores schemas, contracts, capacity, reboots. | Layered dependency graph and release gates. |
| **Newest always safest** | Release channel or compatibility may mismatch. | Vendor-supported fixed version + security review. |
| **Always upgrade every transitive library** | Forced versions break framework/library compatibility. | Align BOM, resolved graphs, and tests. |
| **Suppress until green** | Hides findings while runtime remains unfixed. | Time-bound exceptions or applicability evidence. |
| **Single happy-path test** | Misses security regressions/replays/BOLA. | Threat-driven negative tests. |
| **Cumulative patch fixes all** | Third-party, firmware, native/runtime layers stay flawed. | Product-specific advisory mapping. |
| **Reboot scheduled = activated** | System still runs vulnerable kernel. | Effective version readback. |
| **Rollback is always easy** | Schemas/data/keys are not always reversible. | Verified restore/roll-forward strategies. |
| **Canary uses shared DB so fully isolated** | Shared state changes impact the entire system. | Identify common-mode failures and safe migrations. |
| **Security priority = execution order** | Hard prerequisites get skipped. | Interim mitigation + dependency sequencing. |
| **Patch all nodes at once** | Risks losing quorum/capacity. | Topology-aware progressive/ring strategies. |
| **Cloud provider patched, so we are patched** | Client libraries/configs/IAM remain customer-owned. | Shared responsibility mapping. |
| **Package version string is enough** | Backports and distro packaging skew detection. | Vendor advisories/package builds + runtime proof. |
| **Unknown assets count as no vulnerability** | Artificially inflates denominator/metrics. | Separate inventory confidence and gaps. |
| **No alerts after patch = no regressions** | Sensors/log collectors may be broken. | Source health, synthetic checks, data reconciliation. |
| **Old version after rollback still fixed** | Reverts to prior vulnerability. | Reclassify current residual risk immediately. |
| **Approved exception = security PASS** | Risk acceptance does not replace implementation. | Report EXCEPTION and retest conditions separately. |
| **Single green dashboard score** | Masks vulnerable critical services. | Stratified coverage and criticality gates. |

## 41. Patch Dependency Assessment Checklist

1. **Advisory:** publisher, affected/fixed versions, scope, and prerequisites confirmed?
2. **Asset inventory:** exact affected services, versions, images, firmware, and regions known?
3. **Runtime mapping:** packages/source/advisories linked to actual deployed digests/processes?
4. **Dependency graph:** hard/soft prerequisites, conflicts, supersedence, edge types, and owners recorded?
5. **Transitives:** resolved dependencies, build plugins, base images, and native libraries checked?
6. **Vendor support:** target within a supported release line/channel?
7. **Cycles:** old/new coexistence or bridges designed?
8. **Schemas:** API/event/database contracts backward/forward compatible?
9. **Security semantics:** did MFA/authz/TLS/token/secret requirements change post-patch?
10. **Cloud/cluster:** Kubernetes/node/control plane/add-on version skew reviewed?
11. **Restarts/reboots:** activation dependencies and verification methods clear?
12. **External integrations:** contract tests covering IdP/KMS/vendors/managed services?
13. **Risk priority:** exploit intel, criticality, exposure, and business impact evaluated?
14. **Execution order:** priority and prerequisite order distinguished?
15. **Capacity:** quorum, availability zones, PDBs, headroom, long-running jobs verified?
16. **Recovery:** rollback/roll-forward suited and backup restores tested?
17. **Provenance:** artifact signing/digests, SBOMs, build identities, deploy authorization verified?
18. **Tests:** positive/negative/mixed-version/failure/load/security regressions?
19. **Canary:** does population cover critical business paths/tenant tiers?
20. **Operational monitoring:** alerts, logs, audits, and source health baselined?
21. **Runtime effective state:** every asset/region/replica running fixed version?
22. **Coverage:** numerator, denominator, exclusions, partial/unknown cases explicit?
23. **Exceptions:** temporary mitigations, current residual risk, owner/expiry recorded?
24. **Findings:** blockers, root causes, due dates, retests, artifact linkage tracked?
25. **Change approval:** proper authority, maintenance window, and release gates?
26. **Post-patch:** data integrity, security invariants, availability, and rollback risk verified?
27. **Evidence quality:** source/time/version/scope/repeatability/limitations clear?
28. **Reassessment:** triggers set for new asset/advisory/SDK/dependency/runtime changes?

### How to Record Checklist Outcomes

Each item requires **PASS, FAIL, PARTIAL, UNKNOWN, or NOT APPLICABLE with rationale**, evidence ID, owner, and next action. Never assign PASS for "has a plan", "has a tool", or "one green staging test" when the claim applies to full production.

## 42. Scenario Exercises and Suggested Solutions

### Exercise A — Patch Installed, Old Kernel Still Running

Scanner reports OS package fixed and change ticket is closed; host has not rebooted because it runs critical batch processing.

**Hint:** Separate installed and activated. Check effective kernel/build, scheduled maintenance, interim risk controls; conclude fixed only after an authorized reboot and verification. Never reboot arbitrarily over safety/availability constraints.

### Exercise B — Transitive Dependency Has a CVE

App does not declare library Z directly, yet the framework pulls an advisory-affected version of Z. A developer forces a newer Z version; unit tests PASS, integration fails during invoice export.

**Hint:** Check resolved dependencies/BOM and supported fixed paths; assess API/ABI compatibility. The patch plan may need a framework upgrade or adapter. Run contract/integration/security tests before production.

### Exercise C — Image Fixed in Registry, Pods Not Upgraded

CI builds a new image and updates the `stable` tag to point to the new digest; running pods still execute the old digest.

**Hint:** Link registry digest → deployment → pod runtime `imageID`. Status should be PARTIAL/NOT FIXED for old pods; plan progressive rollout, verify all replicas, then retest the vulnerability.

### Exercise D — Database Migration Breaks Old Workers

New API writes event/schema v2; old worker expects v1 and ignores tenant context.

**Hint:** Build an old/new compatibility matrix, use expand–migrate–contract, schema versioning, server-owned trusted context, and queue replay/authorization tests. Never skip security fields just to let the deserializer succeed.

### Exercise E — Cumulative Update Assumed to Fix Everything

Node installs an OS cumulative update, yet container images still hold a vulnerable userspace library.

**Hint:** Cumulative supersedence applies strictly within its product/update scope. Inspect container SBOMs and actual runtime artifacts; never infer app package status from OS patches.

### Exercise F — Hotfix Carries Data Rollback Risk

A DB schema migration drops a column holding historical data; team plans to roll back the binary if errors occur.

**Hint:** Binary rollback cannot restore dropped columns/data. Require expand–contract, tested restore/roll-forward, data reconciliation, risk approval, and no destructive steps until gates pass.

### Exercise G — Actively Exploited Patch Requiring Long Upgrade

An Internet-facing service has a very high-priority vulnerability; the fixed library requires upgrading JDK/OS and replacing an old plugin.

**Hint:** Separate **immediate containment** from the **permanent patch path**. Enforce approved/tested mitigations (route restrictions, IAM, segmentation, monitoring), track residual risk, resolve dependencies in parallel, and never ignore the vulnerability indefinitely.

### Exercise H — TLS Upgrade Breaks a Partner

A security update disables a legacy cipher; a vendor integration fails. Ops suggests re-enabling the weak cipher across all tenants.

**Hint:** Never re-open weak configurations system-wide. Explore vendor upgrades, isolated gateways/migration paths, bounded exceptions if policy allows, risk & compatibility tests, deadlines, and monitoring.

### Exercise I — Kubernetes Node Patch Loses Quorum

A system has three replicas, but misconfigured scheduling/anti-affinity causes draining the first node to sever storage paths for the remaining two pods.

**Hint:** Dependencies include topology, PDBs, storage, capacity, and failure domains. Test draining in staging/canary, fix resilience, and verify data consistency and rollback before patching the full cluster.

### Exercise J — Scanner Still Flags CVE After Vendor Backport

OS distro states the fix was backported into the package revision; scanner compares only upstream version strings.

**Hint:** Verify vendor advisory, package build/revision, affected code paths, and effective runtime state. Record applicability evidence and update scanner exceptions with owners/expiries; never assume the scanner is always wrong.

### Exercise K — Patching Breaks Auditing

After updating a logging agent, the app keeps running, yet authz failure events stop appearing in the SIEM.

**Hint:** Security control regression and evidence gap. Check telemetry heartbeats, event canaries, schemas, and collector/agent compatibility; never conclude operating effectiveness solely from good app latency.

### Exercise L — Rollback Restores Service but Re-Exposes Vulnerability

Canary fails; team rolls back to the old image. Application recovers and the ticket is marked Fixed.

**Hint:** Revert vulnerability status to affected per actual digest, assess exposure/mitigation, build a new patch plan, and retest. Service recovery does not equal a security fix.

### Exercise M — Two Teams Block Each Other in a Dependency Cycle

API v2 demands worker v2; worker v2 demands schema v2; schema v2 is blocked because old API v1 is still in use.

**Hint:** Design an intermediate release and expand–contract, test old/new combinations, decouple destructive contract phases from functional rollouts, and set deadlines to retire old clients.

### Exercise N — 99% Rollout Counted as Complete

99 of 100 pods run the patched image; the remaining pod serves a sensitive tenant tier with a public data path.

**Hint:** Verified runtime coverage is 99/100, with no basis to claim 100% of critical paths are fixed. Use risk-stratified gates, locate the old pod, remediate, and retest within actual scope.

## 43. Conclusion

**Patch dependency** in **Patch management** is the art and engineering discipline of managing **the conditions enabling a patch to be properly selected, deployed, activated, verified, and recovered**. Those conditions span beyond dependency packages or prerequisite updates to include **OS/kernel/firmware, container images, Kubernetes control planes, schemas and API/event contracts, identities/keys, vendor services, reboots, capacity, recovery, and security tests**.

In **SECURITY_SECURITY_ASSURANCE**, patching constitutes evidence of risk reduction only when an organization connects **advisory → affected asset → dependency graph → planned changes → effective runtime state → negative/functional/failure tests → remediation evidence**, while remaining transparent about **partial deployments, unknowns, blockers, exceptions, and residual risk**. Ordering by **risk priority** and ordering by **prerequisite DAG** are related yet distinct decisions; when immediate patching is blocked, apply verified interim risk-reduction measures.

A report stating "patch installed" or "green CI" cannot replace verifying running versions, data integrity, recoverability, and security invariants. **Conclude patching requirements met only for the assets, versions, environments, and timeframes backed by trustworthy evidence; continue reassessing as dependencies, artifacts, service contracts, and the threat landscape evolve.**
