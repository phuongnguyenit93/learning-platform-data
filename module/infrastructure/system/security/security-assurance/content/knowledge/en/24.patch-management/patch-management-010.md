# Patch Evidence

## Learning Objectives

After this lesson, you can:

- Explain what **patch evidence** is, and why a "patch installed" notice or `Done` ticket fails to prove a vulnerability is remediated in a running environment.
- Distinguish **patch available, patch approved, package downloaded, installed, activated, deployed, verified, and vulnerability closed**; state the exact scope of each conclusion.
- Build an end-to-end traceability chain: **finding/advisory → affected asset/component → patch/fixed version → authenticity check → testing → approval → deployment → runtime verification → re-scan/re-test → finding closure or residual risk management**.
- Identify distinct evidence requirements across **Java/Maven/Spring Boot, containers/Kubernetes, VMs and OS/kernels, databases, firmware, managed services, and SaaS**.
- Design verification covering **positive/negative tests, regressions, config/IAM, restart/reboot states, rollback feasibility, and control effectiveness** aligned to the patched risk.
- Evaluate evidence quality across **provenance, integrity, scope, freshness, completeness, reproducibility, and independence**, avoiding "100% patched" claims built on incomplete inventories.
- Compile a patch dossier containing **owners, releases/builds/digests, timestamps, approvals, rollouts, downtime, canaries, test results, exceptions, and re-verification triggers**.
- Apply **Claim – Argument – Evidence (CAE)** to conclude a vulnerability is verifiably remediated, or record `INSUFFICIENT_EVIDENCE` when patch effectiveness cannot be confirmed.

## 1. What Is "Patch Evidence"?

**Patch evidence** is the traceable collection of artifacts, measurements, logs, and decisions proving **a defect-fixing or risk-reducing change was selected, tested, applied, and took effect on the exact target system within a defined scope and timeframe**.

For security assurance, the key question is not merely **"Was the patch downloaded/installed?"**, but also:

1. Which **vulnerability, versions, and affected configurations** does the patch address?
2. Which **assets, services, pods, images, binaries, database nodes, regions, and tenants** require it?
3. Did the patch come from a trusted source, exact artifact, and compatible release?
4. Who approved the change, tested behavior, and prepared rollback?
5. Is there evidence **the patch actually runs** on target instances, not merely sitting in an artifact repository?
6. If reboots, restarts, reloads, data migrations, or key rotations were required, did they finish?
7. Are exploitable paths blocked, and **which portions remain untested**?
8. Do newly spawned instances, old images, backups/DR, agents, sidecars, jobs, or other environments still carry the vulnerable version?
9. Who performed **independent verification**, by which criteria, and when must it be reassessed?

For example, a Java team updates `pom.xml` to bump a PDF-processing library version. The PR merges and CI tests turn green, yet running containers still use an old image digest. Here you have **evidence the dependency declaration changed in source**, not **evidence production is patched**. Even once rollout finishes, check resolved dependencies/artifacts, remaining worker paths using the old library, and scope-wide remediation.

### 1.1. Why Does Patch Evidence Matter in SECURITY_SECURITY_ASSURANCE?

The **SECURITY_SECURITY_ASSURANCE** learning service focuses on evidence-based evaluation from risk analysis, security requirements, and controls to testing, auditing, findings, and remediation. Within this chain, patch evidence connects:

> **Identified vulnerability → risk-reduction requirement → approved change → deployment and effectiveness evidence → finding disposition → recurrence monitoring.**

Without this chain, a dashboard may report `PATCHED` because an agent succeeded, while critical workloads keep running an old kernel or a Maven dependency remains bundled transitively.

### 1.2. Patch Evidence Does Not "Prove Everything Is Secure"

Even when a patch is active:

- It may fix **one specific CVE**, leaving other flaws in the product untouched.
- A new version may introduce **other vulnerabilities or regressions**.
- Misconfigurations, overly broad IAM, BOLA, or exposed secrets exist independently of package versions.
- Zero CVE alerts from scans do not rule out zero-days or business logic flaws.
- Evidence typically holds only for the stated **build, instance population, timestamp, and verification method**.

Therefore, always bound claims: "Patch V is verified on workloads in inventory P within environment X at time T using method M", rather than "The system is completely secure".

## 2. Distinguishing Patch, Update, Mitigation, and Verified Closure

| Term | Meaning | Typical Evidence | What Remains Unproven |
| --- | --- | --- | --- |
| **Patch available** | Vendor/upstream released a fix. | Advisory, release notes, fixed version. | Customer received/installed/deployed it. |
| **Patch acquired** | Package/image downloaded or synced. | Package repo, digest, download metadata. | Artifact from trusted source or actively running. |
| **Patch validated** | Verified authenticity, suitability, and compatibility in chosen scope. | Signature/provenance verification, test results. | All production instances updated. |
| **Patch approved** | Change approved per policy. | Change request, approver, scope, window. | Change executed or succeeded. |
| **Patch installed** | New binary/package present on asset. | Package manager logs, installed versions. | Running process/kernel uses the new binary. |
| **Patch activated/effective** | Right version/config is actively executing. | Process image/runtime versions, kernel/restart/config evidence. | All exploit paths and related assets resolved. |
| **Patch deployed** | New artifact delivered to target environment. | Deployment records, image digests/rollout results. | All pods, workers, sidecars/regions run that artifact. |
| **Mitigation** | Reduces exposure/exploitability without necessarily fixing root cause. | Validated WAF/IAM/network rules, feature disablement. | Vulnerable code/package fixed. |
| **Remediation** | Addresses root cause or brings controls into compliance with requirements. | Corrected code/config/version + tests. | Runtime applied if only changed in source. |
| **Verified closure** | Reviewer confirmed finding closure criteria in scope with evidence. | Re-tests, affected inventory reconciliation, sign-off. | Zero risks outside scope or in the future. |
| **Risk acceptance/exception** | Residual risk accepted under authority and defined conditions. | Risk decision, conditions, expiry, monitoring. | Technical vulnerability magically vanished. |

**Patching is one remediation option**, not every remediation requires a vendor patch. For BOLA flaws, remediation usually means **changing code/policies and testing authorization**. For exposed secrets, remediation may require **revoking/rotating credentials**; upgrading packages alone solves nothing.

### 2.1. "Installed" Differs from "Running"

Systems often install updates while applications keep executing old binaries or processes:

- **Linux kernel:** new kernel package on disk without reboot leaves the active kernel unchanged.
- **Java service:** dependency rebuilt while old pods/containers keep running on nodes.
- **Web server/library:** new files on disk while processes have not restarted or reloaded.
- **Database:** binary/extension updated on one node while read replicas or extensions stay old.
- **Firmware:** image uploaded to device yet unactivated or device boots from old partition.
- **SaaS:** vendor shipped a fix, yet the customer's tenant/region/plan is unconfirmed in the rollout.

Inspecting layer by layer avoids a common error: **trusting patch-management agent statuses or package repositories while ignoring actual runtime state**.

### 2.2. "Vulnerability Fixed" Differs from "Asset Not Affected"

If software falls in an affected version range yet product configuration **is proven not to use the dangerous code path**, record `NOT_AFFECTED` under valid analysis/VEX. That is **not** evidence of patching. Conversely, when a new version runs yet controls await retesting, record `PATCH_APPLIED_PENDING_VERIFICATION` instead of `CLOSED_VERIFIED`.

## 3. Evidence Chain Across the Patch Lifecycle

```mermaid
flowchart TD
    FIND["Finding, advisory, risk and affected scope"]
    INVENTORY["Inventory: assets, versions, owners and exposure"]
    CHOICE["Select patch, mitigation or replacement"]
    TRUST["Verify source, digest, signature and applicability"]
    TEST["Test security fix, functionality and rollback"]
    GATE{"Change approval and release criteria met?"}
    WAIT["Resolve test/risk gap or seek authorized exception"]
    DEPLOY["Deploy in controlled waves"]
    ACTIVE["Verify active versions, restarts, IAM and coverage"]
    RETEST["Re-scan, negative tests and behavior verification"]
    CLOSE{"All closure criteria met for defined population?"}
    VERIFY["CLOSED_VERIFIED in bounded scope"]
    GAP["OPEN / INSUFFICIENT_EVIDENCE / MITIGATED"]
    MON["Monitor drift, new assets and regression"]
    FIND --> INVENTORY --> CHOICE --> TRUST --> TEST --> GATE
    GATE -->|"No"| WAIT --> CHOICE
    GATE -->|"Yes"| DEPLOY --> ACTIVE --> RETEST --> CLOSE
    CLOSE -->|"Yes"| VERIFY --> MON
    CLOSE -->|"No"| GAP --> WAIT
    MON -->|"New CVE, asset, release or drift"| INVENTORY
```

### 3.1. Stages and Artifacts to Retain

| Stage | Questions to Answer | Appropriate Evidence | Typical Owner |
| --- | --- | --- | --- |
| **Discovery** | Which finding, source, and confidence? | CVE/advisory/finding, scanner results, report IDs. | AppSec/vulnerability analyst. |
| **Affected analysis** | Which assets and builds/configs are truly affected? | Asset inventory, SBOM, dependency trees, effective versions. | Service owner, platform, vendor. |
| **Decision** | Which patch chosen, why, and risk priority? | Risk assessments, patch release notes, treatment rationale. | Service/security/risk owners. |
| **Artifact trust** | Does package match source and content? | Publisher identity, artifact digests, signature/provenance checks. | Build/release owner, supplier assurance. |
| **Testing** | Does patch stop the threat without breaking systems? | Unit/integration/security/compatibility/rollback test results. | Engineering, QA, AppSec. |
| **Approval** | Are change authority and conditions met? | Change requests, risk decisions, deployment windows, approvers. | Change/release authority. |
| **Deployment** | Updated the exact environments/asset groups? | Release IDs, pipeline logs, package install/rollout events. | SRE/operations/platform. |
| **Activation** | Version/config active in processes/kernels/clusters? | Running image digests, loaded libraries/runtimes, reboot/restart logs. | Operations/platform. |
| **Verification** | Vulnerability/behavior resolved in scope? | Targeted re-scans, positive/negative tests, runtime control reviews. | QA/AppSec/independent reviewer. |
| **Closure/monitoring** | Full population handled, any gaps left? | Reconciled asset lists, closure decisions, exceptions, recheck triggers. | Vulnerability owner, assurance reviewer. |

**Evidence sources vary in value.** A console screenshot saying "Update completed" proves a tool ran a command, not that all live workloads execute the new version.

### 3.2. Minimum Traceability

```text
Finding VM-042
    → Advisory / vulnerability definition
    → Product + affected version + environment inventory
    → Approved target version or exact mitigation
    → Change CR-018 and source/commit/build identity
    → Signed or otherwise source-verified artifact digest
    → Test report + canary + rollback approval
    → Deployment rollout and effective runtime evidence
    → Security re-test with positive/negative cases
    → Reviewer decision and finding closure scope
    → Monitoring / recheck triggers
```

Every arrow needs **access-controlled references**. A scattered pile of files unlinked to releases/assets cannot reconstruct the decision chain during an audit.

## 4. Determining the "Denominator" of Assets Needing Patching

### 4.1. Asset Population Is the Hardest Part

Suppose a team patches 18 out of 18 pods listed by a single command. Claiming **100% patched** can still be false if:

- Another namespace/cluster/region runs the old image.
- CronJobs spawn ephemeral pods from un-updated templates.
- Auto-scaling groups launch new nodes from **old golden images/AMIs**.
- A standalone worker shares the same dependency yet is missing from the service inventory.
- Backup/DR environments activate only during incidents with stale artifacts and dependencies.
- Sidecars, init containers, agents, or third-party extensions keep affected versions.
- A SaaS tenant sits in a slower-rollout region.
- A patched instance gets replaced later by a stale snapshot or image.

Therefore, **coverage** must start from populations traced across asset inventories, cloud/Kubernetes accounts, runtime discovery, SBOMs, and deployment/CI records.

### 4.2. What Belongs in an Asset Record?

| Attribute | Example / Purpose |
| --- | --- |
| Asset ID | Service/workload/node/database instance; appropriately stable identity. |
| Business/service owner | Accountable for impact and coordinating remediation. |
| Environment/region/cluster | Production/staging/DR; never merge results across environments. |
| Component/package | Maven coordinates, image digests, OS packages, kernels, firmware, DB engines/versions. |
| Installed version | Evidence new package/binary is present. |
| **Effective runtime version** | Version/digest the running process/kernel/container actually uses. |
| Exposure/criticality | Internet-facing, privileged build runners, sensitive data, blast radius. |
| Desired/approved target | Patch version, security config, vendor advisory reference. |
| Deployment cohort | Canary/waves, ASGs, replica groups, tenant/region rollouts. |
| Verification | Test IDs, scanner observations, observed timestamps, reviewers. |
| Exceptions/unknowns | Unchecked assets, maintenance delays, risk decisions, expiries. |

In dynamic systems, a single snapshot rarely suffices. Define **timestamps**, mechanisms to catch newly provisioned assets, and controls preventing desired state from drifting back to old versions.

### 4.3. Coverage Formulas Require Trustworthy Denominators

When calculating verified ratios:

\[
\text{Verified Patch Coverage} = \frac{\text{In-scope assets verified effective}}{\text{Total in-scope assets actually requiring remediation}}\times100\%
\]

When auto-scaling shifts denominators, record **snapshot windows and discovery methods**. Assets proven `NOT_AFFECTED` may exit the patch-required denominator, yet never quietly drop `UNKNOWN` assets just to inflate the ratio.

### 4.4. Every Environment Is a Separate Claim

| Scenario | Valid Conclusion | Unproven Claim |
| --- | --- | --- |
| Staging image bumped. | Build R2 tested in staging. | Production runs R2. |
| CI has new Maven dependency. | Build dependency resolution uses new version. | New runtime classpath/pods deployed. |
| Canary pods run new digest. | Canary cohort updated. | Full cluster/region/DR compliant. |
| Production rollout complete, runtime scan confirms. | Inventoried and scanned assets patched within window. | Zero unmanaged assets or unchecked bypass paths. |
| Vendor announces SaaS fixed. | Vendor assertion or release announcement exists. | Specific customer tenant/region fixed lacking local evidence. |

## 5. Pre-Patch Evidence: Determining Root Cause and Remediation Choice

### 5.1. Identifying Vulnerabilities and Affected Scope

For disclosed vulnerabilities, verify at minimum:

- Exact **Advisory/CVE**: affected versions, fixed versions, vendor-maintained branches, and backports.
- Product/package coordinates, runtime builds, image digests, OS releases, and configurations.
- Dependency paths (direct/transitive) and triggerable code paths.
- Attack surface: public APIs, batch inputs, privileged runners, reachable service accounts, or local-only.
- Data assets, confidentiality/integrity/availability impacts, and known exploitation from trusted feeds.
- Existing compensating controls and operating evidence—not mere declarations.
- Links to findings, owners, SLA/risk policies, and patch decisions.

Never assume a **higher version number** means fixed: vendors backport patches into older branches, or newer releases remain affected via other dependencies/configs. Cross-check **advisories, changelogs, artifact evidence, and tests**.

### 5.2. Patch Candidates and Decisions

| Question | Evidence |
| --- | --- |
| Which vulnerability does the patch actually fix? | Vendor advisories/release notes/fix statements with version scopes. |
| Is the fixed version supported? | Vendor support matrices, compatibility notes. |
| Any transitive dependencies or breaking changes? | Dependency diffs, SBOMs, change impact reviews. |
| Does the patch impact availability or data? | Compatibility tests, schema migration/backup checks, RTO/RPO assumptions. |
| Are service restarts or reboots needed? | Vendor instructions, service designs, active runtime check plans. |
| Can it patch via rolling updates? | Replication/HA designs, quorum checks, canary plans. |
| If rolled back, do vulnerable versions return? | Rollback security tradeoffs, temporary mitigations, risk authorities. |
| Any vendor/client obligations? | Contract/service scopes, support windows, notification duties. |

### 5.3. "Cannot Patch" Must Also Be Reported

If a component lacks fixes, breaks compatibility, or is unsupported:

1. Identify affected assets/exposure and substantiate limitations.
2. Weigh **removing/replacing the component**, isolating, disabling features, or tightening exposure policies.
3. Evaluate whether mitigations block real attack paths or merely silence scanners.
4. Propose a root-cause remediation timeline with owners and decision authorities.
5. For risk exceptions, require scopes, residual risks, expiries, compensating controls, and monitoring.
6. Never mark `PATCHED` or `CLOSED_VERIFIED` just because no patch exists.

## 6. Verifying Patch Origin and Integrity

### 6.1. Why Can Patch Packages Be a Risk Source?

Updates ship via registries, mirrors, CI/CD, image repositories, or patch management platforms. Compromising publisher accounts, dependency registries, build runners, or signing keys can deliver **malicious artifacts disguised as updates**.

A patch security program must evaluate **software supply-chain trust** commensurate with risk:

- Download/update from **approved sources** with matching publisher identities.
- Verify package/image digests against **trusted metadata**, not checksums fetched from the same untrusted location.
- Where signatures/attestations exist, verify signer/certificate identities, validity, trust roots, and artifact bindings.
- Match artifact digests across **build/deploy/runtime subjects**; never verify file A and deploy file B.
- Verify provenance from source revisions, builders, and materials when high assurance is required.
- Protect CI/update credentials, repository access, and release/rollback privileges.
- Store verification outcomes and policy versions—not just `"signature present"`.

**A valid signature does not prove a patch lacks bugs or malware.** It verifies origin/integrity under trust policies; behavior and vulnerabilities still require testing.

### 6.2. Distinguishing Artifact Types

| Artifact | What It Proves | Limitation |
| --- | --- | --- |
| Vendor release notes/advisory | Vendor asserts fix and version/scope. | Does not prove artifact deployed. |
| Package checksum/digest | Byte identity against a trusted source. | Does not prove contents are safe. |
| Signed artifact/provenance | Origin/build claims if **verified**, not merely stored. | Must check trust policies, key compromises, subject bindings. |
| Before/after SBOMs | Components and versions inventoried in artifact. | Does not prove runtime or absence of all flaws. |
| VEX | Supplier assessment of affected/not-affected/fixed for product scope. | Not automatically true for every customer config or version. |
| SCA/OS scanner results | Signals of known vulnerabilities per detection method. | False positives/negatives; often reads packages rather than live processes. |
| Deploy audit logs | System distributed an artifact at a given time. | Does not prove all processes run that artifact. |

### 6.3. OCI Image Verification Example

```text
Approved release input:
  source_commit: <reviewed-commit-id>
  builder_identity: <trusted-builder-identity>
  image_digest: sha256:<actual-artifact-digest>
  package_sbom_ref: <SBOM-of-same-image>
  signature_verification: PASS under approved policy

Observed deployment:
  image_reference: repo/service@sha256:<same-verified-digest>
  running_pod_image_ids: <verified-observed-digests>
  verified_at: <actual-time>
```

A `sha256:...` string sitting in YAML is not verification. **Evidence requires matching live digests against trusted release identities and running processes**.

## 7. Pre-Deployment Patch Testing

### 7.1. Tests to Consider

| Group | What to Verify | Evidence |
| --- | --- | --- |
| **Security fix** | Exploit path described in finding no longer misbehaves. | Safe targeted negative tests/authorized attack simulations. |
| **Positive behavior** | Valid functions keep working without accidental deny-alls or disabled features. | Functional/integration tests using synthetic data. |
| **Regression** | Critical code paths remain intact after dependency/framework patches. | Appropriate test suites, failure analysis, coverage scopes. |
| **Compatibility** | API contracts, schemas, serialized messages, and dependencies stay compatible. | Contract tests, migration scripts, compatibility matrices. |
| **Data integrity** | Migrations or patches neither corrupt nor lose data. | Backups, checksums, data reconciliations. |
| **Performance/availability** | Startup, latency, memory, resource usage, retries, capacity stay acceptable. | Staging/load canary metrics within approved thresholds. |
| **Security configuration** | TLS, ciphers, IAM, env vars, and policies do not reset to weak defaults. | Config diffs, secret audits, effective IAM checks. |
| **Rollback** | Safe fallback exists if patch fails, plus controls when reverting to vulnerable builds. | Rehearsals or risk-proportionate plans/tests. |
| **Operational readiness** | Monitoring, alerts, health/readiness, on-call/runbooks work. | Dashboards, alert tests, deploy/rollback plans. |

### 7.2. Two-Way Verification

An authentication patch might accidentally **block all requests**. Testing only negative exploit cases turns green while breaking business operations. Conversely, passing happy paths fails to prove attackers are blocked.

Combine:

1. **Positive controls:** legitimate requests/workflows succeed.
2. **Negative controls:** prohibited operations or vulnerable inputs fail safely.
3. **Failure-path checks:** timeouts, partial failures, stale jobs, unavailable policy sources, and retries obey security requirements.
4. **Side-effect assertions:** denials write no data, generate no exports, send no unauthorized notifications/PII, and open no banned connections.
5. **Regression coverage:** no bypasses emerge via workers, admin APIs, caches, or vendor callbacks.

### 7.3. Rollout and Canary Do Not Replace Full-Scope Verification

Canaries catch early failures yet prove behavior only on the **canary cohort**. Post-rollout, reconcile desired vs. actual state across the entire population, watching for:

- Un-restarted/un-rolled replicas.
- Pods rescheduled from old images.
- Un-upgraded DB replicas or DR regions.
- Client libraries inside separate workers/sidecars.
- Region/tenant-specific configurations.

A clean canary is **stage/rollout evidence**, never certification that all production is patched.

## 8. Deployment Evidence: Clarifying What Actually Happened

### 8.1. Pre-Deploy Change Record

A change record should specify:

- Change ID, assets/services, vulnerability/finding IDs, target artifact/patch versions.
- Approved scope: environments, regions, tenant sets, cohorts/instances, exclusions.
- Risk/severity, urgency, expected exposure reduction, business availability impact.
- Test/compatibility/rollback results, approvers, release windows.
- Rollout strategy: canary, rolling, blue-green, sequential maintenance, or hotfix.
- Activation requirements: restarts, reboots, reloads, schema migrations, image recreations, firmware activation.
- Evidence collection plan and verifiers; release gates/blocking conditions.
- For emergency changes: emergency approval workflows, audit trails, and policy-mandated retrospective reviews.

### 8.2. Event Milestones to Record

```text
CR-018 approved at T1
  → package/image verified at T2
  → staging test completed at T3
  → canary deployment started at T4
  → canary health/security tests passed at T5
  → full rollout started at T6
  → rollout completed at T7
  → effective runtime versions reconciled at T8
  → targeted security re-test passed at T9
  → authorized reviewer closed finding at T10
```

Actual milestones require timestamps with timezones and sources; **never populate T10 when evidence stops at T7**. For rollbacks, track separate branches and risk decisions if reverting to vulnerable builds.

### 8.3. Interpreting Deploy Logs

| Log / Event | Valid Conclusion | Further Checks Needed |
| --- | --- | --- |
| Pipeline "build succeeded" | Artifact build finished per pipeline. | Binaries/versions, signing, deployed status. |
| Deployment object updated | Desired state changed. | Live pods/processes and rollout history. |
| Kubernetes rollout "success" | Controller saw deployment meet rollout rules. | Workload image digests, init/sidecars, autoscaling/DR, security tests. |
| OS package manager "installed successfully" | Package updated on host. | Active kernel/processes/reboots and dependent services. |
| Patch agent "compliant" | Agent evaluated per its own policy/inventory. | Tool coverage, live runtimes, unmanaged assets, policy freshness. |
| SaaS vendor "rolled out" | Vendor claims rollout finished in their scope. | Customer tenant/region/plan, vendor evidence, integration behavior. |

## 9. Proving Patch Effectiveness by Technology Layer

### 9.1. OS, Kernels, and Virtual Machines

OS patch evidence must separate:

- **Installed package/update inventory:** packages present on disk.
- **Active kernel/system build:** currently executing kernel/OS version.
- **Running processes:** daemons potentially holding old libraries in memory.
- **Required reboots/restarts:** whether activation steps finished.
- **Host population:** VMs, nodes, image templates, bastions, jump hosts, DR, autoscaling nodes.
- **Effective mitigations:** configs, sysctl, service units, firewalls, or workarounds where needed.

For instance, a Linux host holds a new kernel on disk while `uname -r` reports the old kernel. At most conclude **installed, pending activation**, unless an active live-patch mechanism applies **with specific evidence for that vulnerability**. Never equate all live patches to full reboots; review each mechanism's scope and limits.

On Windows, "KB installed" may still require a reboot to replace locked files/system components. Verify effective OS builds/versions and pending reboot states per policy—not just console screenshots.

### 9.2. Containers and Kubernetes

In containers, **node OS patching** and **in-image app patching** are independent layers. Updating a container base image does not update app-layer JARs; updating a JAR does not fix the node kernel.

Evidence must link:

```text
Vulnerability affected package
   → Dependency / OS package in built image
   → Fixed image digest from approved build
   → Kubernetes workload image references
   → Actual running container imageIDs per pod
   → All required replicas, jobs and namespaces
   → Post-rollout scanner + targeted tests
```

Common pitfalls:

1. Deployment manifests point to tag `latest`, while nodes/pods pulled differing digests.
2. Helm values changed while CronJob templates, init containers, or sidecars keep old images.
3. A `Terminating` replica still serves traffic; desired-replica-only metrics miss it.
4. Pods respawn later via autoscaler from cached or stale deployments.
5. Staging runs a new image digest while production runs another digest under the same tag.
6. Node kernel or CNI flaws go unaddressed by app image updates.

In Kubernetes, reconcile **actual pod/container image IDs**, controller templates, namespaces/regions, and ephemeral jobs; never paste `kubectl rollout status` as full-scope proof.

### 9.3. Java/Spring Boot

Layers to inspect:

| Layer | Where Patch May Reside | Evidence Must Bind To |
| --- | --- | --- |
| Source dependency declaration | `pom.xml`, BOM, `dependencyManagement`, Gradle constraints. | Commits, PRs, dependency resolution. |
| Resolved classpath | Direct/transitive JARs and conflict resolution. | Dependency trees/locks and build outputs. |
| Packaged application | Spring Boot executable JAR, shaded/fat JAR, native image. | Artifact digests, embedded libraries/provenance. |
| Container image | App artifact + JDK/JRE + base OS packages. | Image digests, SBOMs, signing, CI outputs. |
| Running workload | Code actually loaded by pod/JVM process. | Runtime image IDs, deploy versions, process/container scopes. |
| External components | DB drivers on other services, workers, sidecars, agents. | Related asset inventories and dedicated verification. |
| Security behavior | Affected parsing/auth/API path fixed? | Negative/regression tests using approved fixtures. |

**Changing a version in `pom.xml` is only preparation**, proving neither Maven resolved it nor production JVMs run the new code.

### 9.4. Databases and Stateful Systems

Database patches may alter engine binaries, drivers, extensions, plugins, or schemas. Evidence requires:

- Engine versions and builds **across every writer/reader/replica**.
- Cluster topologies, quorum/HA states, connection routing, failover tests.
- Loaded extensions/versions, storage engines, SQL feature configs.
- Pre-change backup snapshots and matching restore plans/verification.
- Replication lag, data integrity, schema migrations, compatibility.
- Client drivers and connection pools in dependent services.
- Rollback/restore safety, especially for non-backward-compatible migrations.

A DB console showing "primary upgraded" is insufficient if replicas or ETL/DR nodes remain affected. Even a clean upgrade fails acceptance if data integrity breaks.

### 9.5. Firmware, Network, and Security Appliances

For router, switch, appliance, or HSM firmware:

- Verify firmware image/vendor trust, model/hardware compatibility, and license terms.
- Distinguish **uploaded images**, **installed images**, **active boot partitions**, and actually running firmware.
- Check dual-image/HA pairs, standby nodes, bootloaders, and reboot/failover rules.
- Verify post-activation policies/routing/access behavior, not just software versions.
- Reconcile asset inventories, serial/hardware IDs in scope, and DR/fallback units.

If an appliance reverts to an old partition on rollback, findings must **reopen** or record residual risk—never preserve old PASS conclusions unconditionally.

### 9.6. SaaS and Managed Services

In SaaS, customers often cannot inspect installed packages. Require **vendor evidence bounded by product/tenant/region**, paired with customer-side checks where feasible:

- Advisories naming affected/fixed scope and release trains.
- Rollout status for the customer's service/region/plan.
- Vendor attestations, independent reviews/incident follow-ups if risk demands.
- Customer contract/API tests exercising affected behavior.
- Effective configurations: feature flags, tenant policies, encryption/IAM, and provided service versions.
- Remaining customer duties: SDK updates, token revocations, webhook verification, connector configs.

An email stating "All customers patched" is an assessment input, yet reviewers must check **issuer, timestamp, product, environment, and limits**. If critical claims cannot be verified, log `INSUFFICIENT_EVIDENCE` and bound decisions per risk policy.

## 10. Case Study: Patching a PDF Processing Library in Spring Boot

### 10.1. Scenario

Service `certificate-export-worker` generates PDF certificates from synthetic learner data. A vendor warns that certain versions of the parsing/rendering library can process inputs unsafely. The team uses Maven, packages a Spring Boot executable JAR into an OCI image, and runs on Kubernetes.

To avoid mischaracterizing real vulnerabilities, this example uses a **fictional package** `com.example.training:demo-pdf-parser` with hypothetical versions `1.0-demo` (affected) / `1.1-demo-fixed` (fixed). No real CVE is implied for these illustrative versions.

### 10.2. Input Evidence

| Evidence ID | Question | Example Finding |
| --- | --- | --- |
| `E-PDF-ADVISORY` | Does an advisory state vulnerable/fixed versions and prerequisites? | Vendor statement with hypothetical product scope; verify issuer. |
| `E-PDF-RESOLUTION` | Which library does the worker actually use? | Dependency tree reveals library via direct or transitive path. |
| `E-PDF-ARTIFACT-OLD` | Which artifacts hold the affected version? | Image digest/embedded JAR matching affected version. |
| `E-PDF-RUNTIME-OLD` | Which production pods/regions run the old digest? | Runtime inventory and snapshot timestamp. |
| `E-PDF-RISK` | Which inputs reach the parser, exposure level, and impact? | Synthetic attachment/certificate template paths, trust assumptions. |

Severity assessment must weigh **input sources, code paths, worker privileges, network, KMS, and readable data**, not package version alone.

### 10.3. Patch Objective

Suppose requirement `SR-PATCH-PDF-01` states:

> "All `certificate-export-worker` instances in the production asset inventory run artifacts containing the vendor-confirmed fixed parsing library version without loading affected code paths; canary, regression, and vulnerability-specific checks must pass; container digests and deployment states must reconcile against inventory within the verification window."

Acceptance criteria:

1. Resolved dependencies updated to the approved fixed version.
2. Built artifact actually holds the approved version, with no remaining affected copies via other transitive/shaded paths in scope.
3. Image published from approved sources with matching digests/provenance.
4. Canary and full rollouts run the exact image digest across inventoried instances.
5. Safe parser regression tests verify targeted behavior; valid PDF exports still work.
6. Re-scans/re-tests, reviewer, and decision recorded; unverified workloads logged separately, never auto-passed.

### 10.4. Maven Dependency Resolution

An **illustrative** evidence-collection command in an authorized build environment:

```bash
./mvnw dependency:tree -Dincludes=com.example.training:demo-pdf-parser
```

The dependency tree proves **Maven resolved the dependency in that build context**. It does not prove the Spring Boot fat JAR, container, or production runtime changed. Record Maven/JDK/build profiles/settings, commits, build IDs, and artifact digests; in multi-module repos, target the exact worker module.

With Maven BOMs/transitives, inspect **effective dependency resolution** rather than trusting a single version tag in `pom.xml`. With exclusions or overrides, check whether another library still bundles vulnerable code/versions.

### 10.5. Build and Packaging Evidence

A sound evidence bundle binds:

```text
SOURCE:
  commit: <reviewed-source-commit>
  dependency_resolution_ref: <verified-maven-dependency-tree>

BUILD:
  pipeline_run: <trusted-CI-run>
  artifact_digest: sha256:<actual-built-artifact-digest>
  SBOM_ref: <SBOM-of-exact-build>
  target_library: com.example.training:demo-pdf-parser
  resolved_version: 1.1-demo-fixed

IMAGE:
  image_digest: sha256:<verified-container-digest>
  provenance_result: <checked-under-build-policy>

DEPLOYED:
  workload: certificate-export-worker
  environment: production
  observed_running_digests_ref: <runtime-observation>
  observed_at: <timestamp>
```

Angle-bracket placeholders must be replaced with real artifacts before approval sign-off. **Build artifacts/SBOMs and running images must describe the exact same deployed product**.

### 10.6. Functional Tests and Security Behavior

The worker should verify:

- Generating PDFs from valid synthetic certificates produces accurate data and approved formats.
- Malformed synthetic files follow error policies without leaking stack traces, secrets, or raw learner data.
- Parser size, timeout, and resource bounds match threat models.
- Retries/timeouts do not create duplicate files beyond retention or send wrong emails.
- Untrusted content/templates cannot fetch external URLs/files/resources outside allowlists.
- Course/tenant authorization and issuance workflows remain unbroken.

Testing malformed inputs **does not equal passing vulnerability-specific exploit tests** unless crafted to test the exact flaw path and advisory criteria in an authorized environment. Combine code/advisory analysis with vendor fix evidence instead of writing dangerous PoCs.

### 10.7. Spring Boot API Security Is Independent of Patching

Suppose an API initiates PDF export requests:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
class CertificateExportService {
    private final ExportJobRepository jobs;
    private final TrustedCourseCatalog courses;

    CertificateExportService(
            ExportJobRepository jobs,
            TrustedCourseCatalog courses
    ) {
        this.jobs = jobs;
        this.courses = courses;
    }

    @PreAuthorize(
        "@certificatePolicy.canExport(authentication, #courseId)"
    )
    public JobId requestExport(long courseId) {
        CourseScope trustedScope = courses.getScope(courseId);
        return jobs.createWithTrustedScope(trustedScope);
    }
}
```

These types/beans are **hypothetical application classes**, not provided by Spring Boot. `certificatePolicy` must check identities, tenant/course assignments, and actions from trusted sources. Patching the parser **does not fix BOLA** if controllers/workers/downloads hold overly broad permissions.

### 10.8. MockMvc Regression Tests with Controls

Synthetic fixture: `teacher-a` may export Tenant A's course 42; `teacher-b` has the same role but no assignment; course 99 belongs to Tenant B.

```java
@SpringBootTest
@AutoConfigureMockMvc
class CertificateExportAccessIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void assignedTeacherCanRequestExport() throws Exception {
        mockMvc.perform(post("/api/courses/42/certificates/export")
                .with(csrf()))
            .andExpect(status().isAccepted());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void unassignedTeacherCannotCreateJob() throws Exception {
        mockMvc.perform(post("/api/courses/42/certificates/export")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void crossTenantExportIsDenied() throws Exception {
        mockMvc.perform(post("/api/courses/99/certificates/export")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

This is a **learning test template** requiring controllers/fixtures/Spring Security Test/configs/imports to run. Denial tests must also verify **no job or side effect was created**, as `403` can come from wrong security configs/routes/CSRF rather than real policy enforcement; positive controls and policy-path inspections are mandatory. MockMvc **does not prove the parser library patch deployed**; it serves as regression evidence for authorization controls potentially impacted by dependency upgrades.

### 10.9. Staged Conclusions

| Available Evidence | Recordable Conclusion |
| --- | --- |
| Only updated `pom.xml` and merged. | `SOURCE_CHANGE_COMPLETE`; deployment unverified. |
| New build resolved dependency tree and SBOM checked. | `BUILD_PATCH_VALIDATED` for that specific artifact. |
| Staging tests/canary passed. | `TEST_PASS_IN_STAGING`; production unproven. |
| Production rollout succeeded while a batch worker lacks inventory. | `PATCH_APPLIED_PENDING_VERIFICATION` or `INSUFFICIENT_EVIDENCE` for full scope. |
| Entire affected inventory runtime-reconciled, parser tests passed, reviewer signed off. | `CLOSED_VERIFIED` **within defined scope**. |

## 11. Case Study: OS/Kernel Patches and Pending Restarts

### 11.1. Scenario

A Kubernetes cluster runs on Linux nodes with a kernel advisory verified to affect several hosts. Patch manager reports `INSTALLED` across all Group A nodes, yet some nodes have not rebooted. The auto-scaling group uses an old golden image; the DR region lacks inventory.

### 11.2. Required Evidence

| Layer | Evidence | Why It Matters |
| --- | --- | --- |
| Affected inventory | Node/instance IDs, environments, regions, installed/running kernels. | Establishes true denominator. |
| Approved package | OS vendor advisory and fixed package/build metadata. | Confirms exact target, accounting for backports. |
| Installation | Per-node package history/patch agent logs, timestamps. | Proves package sits on disk. |
| Activation | Running kernel version or validated live-patch coverage, reboot logs. | Installed does not mean active. |
| Cluster readiness | Node drains/cordons, workload rescheduling, pod health/quorum, rollbacks. | Patch preserved availability. |
| New nodes | Launch template/golden image versions, autoscaled instance scans. | Prevents resurrecting old versions. |
| Re-testing | Scanner/runtime inspections on nodes; effective controls/mitigations. | Proves risk remediated in scope. |
| DR/failover | Standby nodes and boot images, DR activation plans. | Recovery might boot vulnerable kernels. |

### 11.3. Illustrative Installed vs. Active Evidence

```text
Node A:
  installed_kernel: <fixed-package-build>
  running_kernel: <fixed-kernel-build>
  reboot_or_livepatch_verification: PASS
  status: EFFECTIVE_VERSION_VERIFIED

Node B:
  installed_kernel: <fixed-package-build>
  running_kernel: <older-affected-build>
  reboot_required: TRUE
  status: PATCH_INSTALLED_NOT_ACTIVE

New node template:
  approved_image: <old-image-version>
  status: REASSESS_REQUIRED
```

**Never mark the whole group fully patched** while Node B or the launch template remains affected. Schedule controlled reboots/validation, rebuild the golden image, check newly spawned nodes, and address DR scope.

### 11.4. Operational Decisions to Retain

- When can nodes drain without breaching SLOs, quorum, or data integrity?
- Is emergency maintenance required and who holds authority?
- If unable to reboot now, are live patches/temporary mitigations proven sufficient per advisory?
- If the patch breaks networking/CNI, would rollback restore a vulnerable kernel and which risk decision applies?
- Can we canary a host then roll out wave by wave with explicit health checks?
- Who verifies the **effective kernel version** on nodes post-change?

A package manager screenshot saying "update successful" answers none of those questions.

## 12. Verifying Patch Effectiveness and Closing Findings

### 12.1. Three Outcome Layers to Separate

| Layer | Claim | Typical Evidence |
| --- | --- | --- |
| **Patch deployment** | New artifact delivered to asset A. | Package/image/deployment records and digests. |
| **Patch activation** | Active process/kernel/firmware/config on asset A uses right version/mitigation. | Runtime versions, restarts/reboots, effective policies. |
| **Vulnerability remediation** | Finding F no longer meets vulnerable conditions in verified scope. | Targeted negative tests, advisory-based analyses, re-scans, reviewer closure. |

The third layer **cannot be inferred solely from the first**. Sometimes a flaw persists due to independent configuration; sometimes vendors backport fixes without changing version strings as scanners expect. Combine **multiple forms of evidence aligned to each claim**.

### 12.2. Post-Deployment Verification Methods

1. **Inventory reconciliation:** have all affected assets reached remediated versions/conditions?
2. **Runtime observation:** active processes, images, loaded libraries, kernel/DB/firmware versions.
3. **Advisory/patch analysis:** fixed behavior/affected configs updated per vendor guidance.
4. **Targeted re-scans:** using current tools/rules, recording engine/rule versions and timestamps; investigate false positives.
5. **Security regressions:** safe positive/negative tests close to the threat, checking bypass paths.
6. **Operational checks:** health, performance, logs, error paths, data integrity, backups/DR.
7. **Drift and resurrection checks:** desired configs/templates, image registries, auto-scaling, CronJobs/DR.
8. **Independent review:** reviewer checks evidence quality, completeness, exceptions, and logs substantiated decisions.

### 12.3. Why Can a Green Re-Scan Still Be Wrong?

| Case | False-PASS Risk | Handling |
| --- | --- | --- |
| Scanner skips workers when jobs are idle. | Affected binary persists, missed by runtime discovery. | Check artifacts/job templates and schedule tests. |
| Tool reads installed packages rather than running kernels. | Pending-reboot patches reported passing. | Verify active kernels/livepatch evidence. |
| Scanner inventory omits a cluster/region. | Denominator missing assets. | Reconcile against cloud/K8s/service inventories. |
| Scanner misunderstands custom backports. | Possible false positive rather than truly unpatched. | Vendor backport evidence, build metadata, code/config verification. |
| VEX `not affected` applies to a different product. | Vulnerability wrongly dismissed. | Verify scope, issuer, version, and affected conditions. |
| Scan result lacks source/time/build. | Unlinkable to the evaluated release. | Retain full provenance and environment. |
| Negative test 403 caused by missing route. | Authorization flaw untested. | Positive controls, enforcement checks, side-effect verification. |
| WAF rule masks exploit while old package stays. | Reported "patched" though merely mitigated. | Keep technical state, test mitigation, plan real patch. |

### 12.4. Two-Layer Status Model for Patches and Findings

Never collapse everything into a boolean `patched: true`. Use a two-layer model:

**Patch rollout status:** `PLANNED` → `APPROVED` → `TESTED` → `DEPLOYING` → `INSTALLED` → `ACTIVE_VERIFIED`; branches `ROLLED_BACK`, `FAILED`, or `PARTIALLY_APPLIED`.

**Finding status:** `OPEN` → `MITIGATED` or `FIXED_PENDING_VERIFICATION` → `CLOSED_VERIFIED`; branches `INSUFFICIENT_EVIDENCE`, `NOT_AFFECTED`, `RISK_ACCEPTED`, or `REOPENED`.

An asset can be `ACTIVE_VERIFIED` for its package while the finding stays `FIXED_PENDING_VERIFICATION` awaiting vulnerability-specific tests. A `RISK_ACCEPTED` decision never alters technical state.

### 12.5. When May a Finding Conclude `CLOSED_VERIFIED`?

A finding may close when:

- The **affected population** is identified and reconciled, including rationalized exclusions/unknowns.
- Fix/mitigation is approved and executed per requirement/patch scope.
- Exact artifact/build/version is deployed and **active on target assets**.
- Tests/analysis prove vulnerability-specific acceptance criteria pass within scope and environment.
- Regressions and operational impacts are tested commensurate with risk.
- No known bypasses remain in scope, or uncovered items sit in separate unmasked findings.
- Authorized reviewer verifies the dossier, recording decision, timestamp, and recheck triggers.

If only a subset of hosts or services is updated, close **per-asset/per-cohort findings** while keeping the aggregate finding open or narrowing the claim. Never claim "whole system patched" while workers, replicas, or vendor dependencies remain unverified.

## 13. Patch Evidence Quality and Auditability

### 13.1. Evidence Attributes to Inspect

| Attribute | Question | Signs of Poor Quality |
| --- | --- | --- |
| **Relevance** | Does the artifact directly address the vulnerability, component, criteria, and threat? | Passing login test for a PDF parser flaw. |
| **Authenticity/provenance** | Who/which tool generated it, on which asset, and is origin authenticated? | Unsourced screenshot lacking build context. |
| **Integrity** | Could evidence be altered post-collection; is history kept? | Overwritten report file with no revision trail. |
| **Freshness** | Matches current observation window, release, and environment? | Scanner passed prior to an image rollback. |
| **Completeness** | Does inventory cover all affected workloads/hosts/regions? | Checking one namespace and passing the whole cluster. |
| **Reproducibility** | Are inputs/fixtures, methods, expected outcomes, and tool versions captured? | "Engineer tested successfully" with no artifact. |
| **Independence** | Do reviewers/approvers match risk level without rubber-stamping themselves? | Config editor flips `verified` unreviewed. |
| **Explicit limitations** | Are untested paths, false positives, and delayed rollouts recorded? | "Patched" omitting un-updated DR. |
| **Confidential handling** | Do logs/screenshots expose API keys, PII, or network secrets? | Dumping debug logs/raw requests into broad tickets. |

**Not every piece of evidence needs a cryptographic signature.** High-risk technical findings may demand artifact digests, signed build attestations, restricted test reports, and approval integrity; low-impact patches may suit source-controlled records and audit logs. Assurance rigor should match threats, risk, and obligations.

### 13.2. Evidence Lineage Over Scattered Files

A package install log has an asset ID yet no version link to the finding; a CI report has a build ID yet no deployment ID. Each fragment looks "complete" yet **fails to connect**.

Maintain connected links:

```text
Finding F
  ├─ advisory / affected version statement
  ├─ asset inventory version I at time T
  ├─ approved patch target and artifact digest D
  ├─ CI/build B with dependency provenance and test report
  ├─ change/approval C identifying scope I and artifact D
  ├─ deployment/activation records mapping B/D to assets
  ├─ vulnerability-specific verification report V
  ├─ unresolved items or risk exception E, if any
  └─ closure decision R with reviewer/time/scope
```

Breaking any crucial link renders claims unauditable—such as testing build B while production runs an unrelated digest.

### 13.3. Protecting Artifacts and Sensitive Information

Patch evidence can expose internal hostnames, service rosters, exposures, security controls, test payloads, exploit reproductions, API tokens, logs, or learner info.

- Use **access-controlled storage**, change histories, and governance-aligned retention.
- Store **references/sanitized excerpts** rather than dumping raw PII, tokens, or full stack traces onto dashboards.
- Record collectors/issuers, tool versions, observation timestamps, and integrity metadata as needed.
- If evidence belongs to an incident investigation, obey preservation/chain-of-custody rules.
- Ensure authorized assessors can retrieve evidence during audits rather than relying on expired short-lived logs.
- Rotate/revoke secrets/certificates if patch logs accidentally expose credentials.

A **checksum of a single log file** does not prove all events were captured completely. Integrity and coverage are distinct properties.

### 13.4. Evidence-to-Conclusion Matrix

| Available Evidence | Supportable Claim | Prohibited Auto-Conclusion |
| --- | --- | --- |
| Advisory and download record | Fixed version available/acquired. | Production patched. |
| Code PR bumping Maven version | Source change reviewed. | Artifacts/runtimes use the new version. |
| CI pipeline + SBOM + artifact digest | Specific build contains declared packages and build tests. | All hosts/pods run this build. |
| Deploy tool logs | Artifact distributed per tool scope. | Active processes reloaded/rebooted. |
| Runtime process/image/kernel version | Observed asset runs target version. | Vulnerability-specific control verified. |
| Targeted re-scan pass | Scanner sees no finding within scan scope/rules/time. | Zero out-of-scope issues or zero-days. |
| Positive/negative regression pass | Behavior passes for tested fixtures/build. | All data flows/tenants/regions pass. |
| Reviewer sign-off + full population | Closure decision substantiated within scope. | Absolute, timeless security assurance. |

## 14. Claim – Argument – Evidence (CAE) for Patch Assurance

**Claim – Argument – Evidence** forces patch conclusions to state **what is asserted, why it follows, and which evidence supports it**. Separate claims across the lifecycle:

### 14.1. Claim A – Right Patch Selected

**Claim A:** "Patch candidate P is appropriately selected to remediate finding F on the product/component/version and configurations identified in the assessment."

**Argument:**

1. Finding and affected scope confirmed via advisories, versions, SBOMs/dependency trees, or runtime configs.
2. Patch candidate comes from a trusted release channel with explicit vendor affected/fixed mapping.
3. Artifact identity/digest/signature/provenance verified per supply-chain policy.
4. Compatibility and activation prerequisites evaluated.
5. Risk/service owners approved treatment per policy, noting assumptions.

**Evidence:** finding/advisory refs, affected analysis, trusted package metadata, verification outputs, patch approvals, compatibility reviews.

**Limitation:** choosing the right patch **does not mean** it is deployed.

### 14.2. Claim B – Patch Active on Assets

**Claim B:** "In production environment X, during observation window T, assets in population P run the fixed artifact/build and completed required activation steps."

**Argument:**

1. Population P derives from appropriate multiple inventory sources, with exclusions and owners.
2. Artifact/target versions map to desired deployments.
3. Deployment events show patches reached in-scope assets.
4. **Observed runtimes** confirm active images/kernels/processes/DB engines/firmware versions.
5. Autoscaling/golden images, replicas, jobs, and DR checked in scope or logged as gaps.

**Evidence:** asset inventory snapshots, rollout histories, process/kernel version logs, image IDs/digests, reboot/activation events, reconciliation reports.

**Limitation:** running a fixed version does not automatically prove a business-logic threat is eliminated.

### 14.3. Claim C – Vulnerability Verifiably Remediated

**Claim C:** "Finding F no longer satisfies vulnerable conditions within asset/build/environment scope P as verified by reviewer at time T."

**Argument:**

1. Impact mechanisms, affected conditions, and acceptance criteria for F are explicit.
2. Runtime evidence proves the fixed version or control remediation is genuinely active.
3. Targeted verification/tests/re-scans executed against exact environments/fixtures, with positive and negative controls where appropriate.
4. Related bypass paths, configurations, and dependencies verified within scope.
5. Exceptions/unknowns kept separate; authorized reviewer confirms closure.

**Evidence:** technical finding, runtime reconciliation report, test results, scanner/tool versions, code/config reviews, closure decision, ongoing monitoring plan.

**Limitation:** `CLOSED_VERIFIED` applies strictly to **finding F**, never proving zero other vulnerabilities exist.

### 14.4. Reasoning Branch When Evidence Is Missing

```mermaid
flowchart TD
    CA["Claim: Finding F fixed for population P"]
    EA["Affected assets and fixed-version basis"]
    EB["Patch package/build integrity"]
    EC["Runtime activation on all included assets"]
    ED["Vulnerability-specific re-test"]
    EE["Reviewer, conditions and closure record"]
    CHECK{"Evidence relevant, complete, fresh and consistent?"}
    OK["CLOSED_VERIFIED in bounded scope"]
    NO["INSUFFICIENT_EVIDENCE or OPEN, assign verification"]
    CA --> EA
    CA --> EB
    CA --> EC
    CA --> ED
    CA --> EE
    EA --> CHECK
    EB --> CHECK
    EC --> CHECK
    ED --> CHECK
    EE --> CHECK
    CHECK -->|Yes| OK
    CHECK -->|No| NO
```

If only Claim A and part of Claim B exist, keep Claim C inconclusive. **Never upgrade certainty through wording or executive sign-off when technical evidence is lacking**.

## 15. Sample YAML for a Patch Evidence Dossier

The template below depicts **a hypothetical patch case** for a Java/Spring Boot service. Values inside angle brackets are placeholders; no real evidence or approvals exist. Here, staging tests are planned while **production remains unverified**, so overall status is intentionally `INSUFFICIENT_EVIDENCE` and the finding stays open.

```yaml
patch_case_id: "PATCH-EVIDENCE-EXAMPLE-010"
module_service: "SECURITY_SECURITY_ASSURANCE"
title: "Verify PDF parser dependency patch in certificate worker"
vulnerability:
  finding_id: "VM-PDF-EXAMPLE-001"
  advisory_ref: "<actual-vendor-advisory>"
  cve_id: null
  affected_component: "com.example.training:demo-pdf-parser"
  vulnerable_version: "1.0-demo"
  approved_fixed_version: "1.1-demo-fixed"
  affected_conditions_ref: "<verified-affected-analysis>"
  severity_and_priority_ref: "<approved-contextual-risk-assessment>"
  technical_finding_state: "OPEN"
scope:
  service: "certificate-export-worker"
  target_environment: "production"
  target_regions: ["<verified-region-list>"]
  workload_population_ref: "<approved-runtime-inventory-snapshot>"
  target_asset_count: null
  target_asset_count_status: "INSUFFICIENT_EVIDENCE"
  excluded_assets: []
  dependent_paths:
    - "pdf-worker"
    - "scheduled-exports"
    - "disaster-recovery-worker"
patch_selection:
  target_artifact_ref: "<candidate-artifact-digest>"
  vendor_release_ref: "<verified-release-notes>"
  source_commit_ref: "<reviewed-commit>"
  build_run_ref: "<trusted-build-run>"
  sbom_ref: "<sbom-of-same-build>"
  dependency_resolution_ref: "<actual-resolved-tree>"
  signature_or_provenance_verification_ref: "<if-required-by-policy>"
  artifact_trust_state: "NOT_VERIFIED"
change:
  change_id: "<change-record-id>"
  change_authority_role: "authorized-release-approver"
  change_approval_ref: null
  maintenance_window: null
  rollback_plan_ref: "<approved-rollback-and-risk-plan>"
  service_owner_role: "certificate-platform-lead"
  rollout_strategy: "CANARY_THEN_WAVES"
testing:
  security_test_plan_ref: "<approved-parser-retest-plan>"
  positive_regression_ref: "<actual-pdf-generation-test>"
  negative_regression_ref: "<actual-safe-malformed-input-test>"
  staging_results_ref: "<actual-test-results>"
  staging_verification_state: "NOT_VERIFIED"
  coverage_limitations:
    - "Production runtime and autoscaled worker not yet observed"
deployment:
  production_release_ref: null
  deployed_image_digest_ref: null
  canary_rollout_ref: null
  full_rollout_ref: null
  restart_or_activation_ref: null
  actual_running_image_ids_ref: null
  status: "NOT_DEPLOYED_OR_NOT_EVIDENCED"
runtime_verification:
  observed_at: null
  effective_version_ref: null
  workload_reconciliation_ref: null
  scanner_run_ref: null
  targeted_retest_ref: null
  verifier_role: "independent-security-qa"
  verification_state: "INSUFFICIENT_EVIDENCE"
assurance:
  patch_candidate_assessed: "NOT_CONCLUDED"
  production_patch_effective: "NOT_VERIFIED"
  vulnerability_fixed_in_scope: "INSUFFICIENT_EVIDENCE"
  finding_closure_state: "OPEN"
  decision_ref: null
outstanding:
  - id: "GAP-001"
    description: "Artifact trust and dependency resolution pending"
    owner_role: "build-release-owner"
  - id: "GAP-002"
    description: "Production worker and scheduled job population unknown"
    owner_role: "platform-operations"
  - id: "GAP-003"
    description: "Targeted re-test and runtime evidence pending"
    owner_role: "security-qa"
exceptions: []
monitoring:
  evidence_retention_policy_ref: "<approved-evidence-retention>"
  review_triggers:
    - "New worker image or CronJob template"
    - "Rollback or node/image drift"
    - "Vendor advisory revision or new exploit evidence"
    - "New cluster, tenant, region or disaster recovery activation"
```

### 15.1. Using the Dossier Properly

This sample dossier is an **evidence structure**, not executed outcomes. Before acceptance:

1. Replace placeholders with **real references**, never writing "done" without artifacts.
2. Synchronize vulnerability/advisory IDs with actual components/versions and product scope.
3. Lock down affected asset populations and observation timestamps.
4. Ensure builds, SBOMs, image digests, deployed workloads, and tests match the **same artifact/requirement version**.
5. Separate staging and production states; never reuse staging tests as production runtime evidence.
6. Identify authorized reviewers/approvers and record immutable workflow decisions.
7. Document gaps, exceptions, planned verification, and reassessment triggers.

### 15.2. Short Closure Report Template

```text
Finding ID / affected claim:
Original vulnerable versions and assets:
Approved remediation / fixed version:
Patch source and artifact integrity verification:
Actual deployed release/build/digest:
Activation evidence by environment, cohort and asset:
Vulnerability-specific test method and observed result:
Positive/regression checks and rollback outcome:
Coverage population, exclusions and unknowns:
Residual risk, open findings, exceptions:
Reviewer, closure authority, date/time:
Reopen triggers and monitoring:
Decision: CLOSED_VERIFIED / NOT_CLOSED / INSUFFICIENT_EVIDENCE
```

**Select `CLOSED_VERIFIED` only with appropriate in-scope evidence.** A manually filled `verified_at` field never replaces logs/tests or actual reviewer inspection.

## 16. Roles, Approvals, and Responsibilities

| Role | Responsibility | Evidence |
| --- | --- | --- |
| **Vulnerability manager / AppSec** | Standardizes findings, affected criteria, and verification plans; supports risk prioritization. | Finding records, threat/advisory mappings, closure reviews. |
| **Service owner** | Defines asset/business impact, remediation scope, resources, and service decisions. | Asset maps, deployment scopes, service acceptance. |
| **Developer / Build engineer** | Identifies packages, fixes code/deps, tests, builds trustworthy artifacts. | PRs, CI/build logs, SBOMs, package verification, tests. |
| **Platform/SRE/Operations** | Executes rollouts/reboots/rollbacks, live runtime inventories, monitoring, DR coverage. | Change records, runtime/version snapshots, rollout/activation logs. |
| **QA/Security verifier** | Designs and runs behavioral re-tests; verifies evidence independently per risk. | Test reports, fixtures, reviewer decisions, closure records. |
| **Change/release authority** | Approves patch windows/gates; reviews readiness and rollback plans. | Approvals, conditions, release/rollback decisions. |
| **Risk owner** | Decides residual risk/exceptions within policy authority. | Risk decisions, scopes, expiries, compensating controls. |
| **Asset/CMDB owner** | Owns coverage and inventory accuracy. | Reconciliations and missing-asset actions. |
| **Supplier/vendor security** | Provides advisories, fixed versions, compatibility, and appropriate attestations. | Vendor advisories, patch packages, support records. |
| **Assurance/audit reviewer** | Checks traceability, evidence limitations, workflow compliance. | CAE reviews, sampled patch cases, exceptions. |

### 16.1. Risk-Aligned Segregation of Duties

For sensitive systems, appropriately separate:

- Who **proposes/implements** the patch vs. who **approves production changes**.
- Who **deploys** vs. who **verifies the vulnerability is closed**.
- Who **finds technical FAILs** vs. who **accepts residual risk**.
- Who **updates evidence statuses** vs. who **authorizes closure**.

Small teams may share duties, yet must enforce compensating controls like peer reviews, audit trails, and independent high-risk reviews. Never let one individual flip `status: CLOSED_VERIFIED` without artifacts to bypass release gates.

### 16.2. Emergency Patches Still Require Evidence

During active exploitation, emergency patches may outpace routine testing workflows. Yet **emergency never means abandoning evidence**:

1. Record the threat/risk and emergency rationale.
2. Select a trusted patch source and verify authenticity as far as feasible.
3. Approve emergency change via delegated authority, noting scope/window.
4. Deploy within a scope protected by rollback/containment plans.
5. Capture active runtime versions, impact/health monitoring, and targeted re-tests.
6. Run retrospectives, backfill records, and check rollback/drift states.

If an emergency patch still lacks full evidence, status must reflect that until verification completes.

## 17. Failed Patches, Rollbacks, and Risk Exceptions

### 17.1. When Rollout Fails to Complete

Patches can fail at many points:

- Invalid artifacts or dependency conflicts.
- Canary crashes, health/readiness failures, latency spikes, schema mismatches.
- Nodes failing to receive packages due to network, disk, or agent errors.
- Reboots disallowed within the maintenance window.
- Stateful workloads failing to fail over.
- Database migrations unable to roll back even when binaries do.
- Incompatible KMS/certificate/key materials.
- Clean rollbacks that **reintroduce the vulnerability**.

Each failure must log **which assets updated, which did not, current state, and current exposure**—never marking the whole change `SUCCESS` on partial rollouts.

### 17.2. Rollbacks Can Reverse Closure Outcomes

```mermaid
flowchart TD
    DEP["Deploy fixed artifact"]
    MON["Canary + functional and security monitoring"]
    OK{"Patch healthy and verified?"}
    FULL["Full rollout + runtime verification"]
    ROLL["Rollback to prior artifact"]
    RISK{"Prior artifact vulnerable?"}
    LIMIT["Contain exposure + risk decision + remediation plan"]
    CLOSE["Close finding only after verified criteria"]
    DEP --> MON --> OK
    OK -->|Yes| FULL --> CLOSE
    OK -->|No| ROLL --> RISK
    RISK -->|Yes| LIMIT --> DEP
    RISK -->|No| MON
```

If rollback restores a vulnerable build, findings must flip to **REOPENED/OPEN** or adopt scoped residual risk decisions. Never leave dashboards showing verified patched just because an earlier change succeeded.

### 17.3. Compensating Measures

Mitigations may include temporarily disabling features, policy-blocking routes, network isolation, restricting privileges, filtering untrusted inputs, shrinking blast radius, or detecting exploitation. Verify:

- Is the **exact attack path** blocked?
- Are there bypasses via workers, alternate endpoints, admin planes, or egress?
- Is the rule active at runtime and monitored?
- If the mitigation gets removed/expires, who gets alerted?
- Are there an expiry date and a genuine patch/remediation roadmap?

A WAF rule declared in config without receiving traffic at the right ingress path **is not effectiveness evidence**.

### 17.4. Risk Acceptance Never Turns Failures into PASS

A residual risk decision should record:

```text
Risk decision ID:
Finding / asset population / vulnerability:
Current patch/mitigation status:
Exposure and impact:
Why patch cannot be applied now:
Compensating controls and verification:
Alternatives considered:
Authorized risk owner:
Approved scope, expiry, monitoring:
Trigger to revoke / re-review:
Remediation owner and target:
```

Never use risk acceptance to waive mandatory legal/contractual obligations. **Technical findings still require accurate statuses**, even when risk owners authorize conditional continued operation.

## 18. Continuous Assurance Post-Patch

### 18.1. Why Does Verification Expire?

A patch verified today may lose coverage tomorrow because:

- Auto-scaling launches new hosts from **old golden images**.
- Another deployment rolls back to an image carrying the affected dependency.
- CronJobs or quarterly tasks execute old templates/containers.
- Vendors issue revised advisories expanding affected version ranges.
- A new build profile pulls an affected transitive dependency.
- Managed services migrate tenants to different regions/clusters.
- Operators re-enable previously restricted features/configs.
- Backup/DR restores stale snapshots, DB extensions, or signing agents.
- Identity/IAM/network shifts weaken mitigations.
- A new vulnerability is discovered in the newly patched version.

Thus, `CLOSED_VERIFIED` must carry an **observation window, scope, and triggers**. Continuous assurance does not mean scanning every second, but detecting material shifts, reconciling, and re-evaluating.

### 18.2. Triggers Reopening Assessments

| Trigger | Required Evidence / Activity |
| --- | --- |
| New release or new image digest | Check dependency SBOM/digest and vulnerable package states. |
| Autoscaling/host replacement | Verify golden/base images and running kernels/packages. |
| Pod/container reverts to old image | Reopen affected asset; alert on deployment drift. |
| New region/tenant/DR activation | Enroll new assets in population; verify rollouts/activations. |
| Emergency rollback | Reassess vulnerability exposure and compensating controls. |
| Vendor advisory/CVE revision | Re-evaluate fixed versions, configs, and prior `NOT_AFFECTED` claims. |
| Dependency resolver or BOM changes | Generate dependency diffs; inspect transitive versions. |
| Key/identity/network changes | Re-evaluate patch-related mitigation efficacy and blast radius. |
| Scanner/verification logic fixed | Reassess prior `FALSE_POSITIVE`/`NOT_AFFECTED` if old rules erred. |
| Recurring finding or exploit signs | Engage incident response; re-triage and re-test in scope. |

### 18.3. Monitor Both Desired State and Effective State

Monitoring loops typically combine:

1. **Desired state:** IaC/manifests/patch policies specifying target builds/versions.
2. **Actual state:** runtime discovery observing image IDs, loaded versions, kernels, DB engines, or device firmware.
3. **Vulnerability state:** advisory/risk evaluations and targeted tests confirming whether vulnerable conditions persist.
4. **Decision state:** reviewer/owner acceptance of evidence, exceptions, or unknowns.

Drift arises when **desired ≠ actual**, or when desired/actual align yet **security properties fail** due to changed configs or threat assumptions.

### 18.4. Feeding Patch Evidence into Incident Lessons Learned

When a vulnerability leads to an incident, patch programs should inspect:

- Timings from advisory to triage, patch availability, deployment, and exploitation.
- Assets missing from inventories or skipped due to scan coverage gaps.
- Pending reboots, partial rollouts, rollbacks, or expired exceptions.
- Whether release/risk decisions had sufficient timely evidence.
- Whether alerts fired when vulnerable versions reappeared.
- Needed fixes across supply-chain admission, CI, patch windows, SRE runbooks, or developer training.

This turns patch evidence into **governance and control improvements**, not just an audit archive.

## 19. KPIs/KRIs and Reading Patch Reports Accurately

### 19.1. Worthwhile Patch Metrics

| Metric | Question | Interpretation & Limits |
| --- | --- | --- |
| **Affected asset coverage** | Do we know all assets needing patches? | Denominator from multiple inventories; unknowns cannot vanish. |
| **Patch deployed coverage** | How many assets received the new package/image? | Does not mean active/effective. |
| **Active-version verified coverage** | How many assets actually run the right version? | Requires process/kernel/runtime observations. |
| **Vulnerability verified closure coverage** | How many affected assets met finding closure criteria? | Backed by targeted tests or reasoned scoped analyses. |
| **Time to patch (TTP)** | How long to deploy patches? | State start/end events; avoid shifting deadlines/resetting clocks. |
| **Time to verify (TTV)** | How long from deploy to sufficient evidence and reviewer closure? | Never merge with TTP; measures the assurance gap. |
| **Overdue high-risk exposures** | Which findings/assets breached policy deadlines? | Driven by contextual risk, known exploitation, and owners. |
| **Patch pending activation** | Installed instances awaiting reboot/restart/code reload? | Separates installed from active runtimes. |
| **Rollback/reintroduction count** | How often vulnerabilities returned via rollbacks/old images? | Needs regression detection, not just deploy logs. |
| **Exception aging/expiry** | How many temporarily accepted residual risks are expiring? | Exceptions never count as patched. |
| **Inventory reconciliation gap** | Which assets/workers/regions are unseen by scanners? | Track unknowns as risk. |
| **Patch-caused incidents/regressions** | Did patches trigger downtime/data integrity issues? | Separate causal links from coincidence. |
| **Supplier/advisory response** | Did vendor patches reach exact customer environments? | Vendor fix release differs from customer verification. |

### 19.2. Three Ratios That Must Never Merge into One

\[
\text{Deployed Coverage}=\frac{\text{Assets recorded with patch deployed}}{\text{All in-scope affected assets}}
\]

\[
\text{Active Coverage}=\frac{\text{Assets verified running fixed state}}{\text{All in-scope affected assets}}
\]

\[
\text{Verified Closure Coverage}=\frac{\text{Assets meeting full vulnerability closure criteria}}{\text{All in-scope affected assets}}
\]

When aiming for "patched rate", explicitly state **which formula, counting unit, and inventory date** are used. For assets with undetermined affectedness, report `UNKNOWN` counts separately with limitations rather than omitting them.

### 19.3. Illustrative Figures

Suppose 40 assets sit within an advisory's scope, yielding hypothetical counts:

| State at Inspection Time | Asset Count | Interpretation |
| --- | ---: | --- |
| Has patch installed/rollout record | 36 | Deployment/install evidence exists; not necessarily active. |
| Verified active fixed version | 32 | Running state observed compliant. |
| Met full vulnerability-specific criteria | 30 | Sufficient evidence for verified closure on this subset. |
| Uninstalled or patch failed | 4 | Open/remediation required. |
| Pending reboot/activation | 4 | Installed, not yet effective. |
| Active version, verification insufficient | 2 | `INSUFFICIENT_EVIDENCE` for closure; not auto-PASS. |

These figures **assume consistently reconciled groups**, not real production data. From here report:

- Deployed coverage: **36/40 = 90%**.
- Active-version coverage: **32/40 = 80%**.
- Verified closure coverage: **30/40 = 75%**.

Never report "90% of vulnerabilities fixed" from package installs alone. Furthermore, if discovery uncovers 5 more affected assets post-reporting, **update the denominator** and annotate trends for population/method changes.

### 19.4. Metrics Can Incentivize Bad Behavior

When KPIs reward "100% patch success", teams may:

- Drop hard-to-patch assets from reports.
- Fold unknowns into `NOT_AFFECTED` without evidence.
- Mark `CLOSED_VERIFIED` upon PR merge.
- Ignore regressions to avoid rollbacks.
- Patch by version strings without checking runtimes.
- Delay ingesting advisories to artificially shorten response clocks.

Design KPIs rewarding **scope honesty, exposure-reduction speed, evidence quality, and early drift detection**, rather than forcing every indicator green.

## 20. Common Mistakes in Patch Evidence

| Mistake | Consequence | Right Practice |
| --- | --- | --- |
| "Vendor released a patch, so we're patched." | Fix not deployed yet. | Trace advisories to builds/artifacts and live runtimes. |
| "Updated `pom.xml`, so CVE is gone." | Resolved/transitive artifacts may hold old versions. | Check dependency resolution, packaged artifacts/SBOMs, and runtimes. |
| "Package manager says installed, so new kernel runs." | Pending reboots leave flaws active. | Verify active kernels/processes or validated live-patch evidence. |
| "Kubernetes rollout succeeded, so all workloads patched." | Pods/CronJobs/sidecars/regions/DR may retain old images. | Reconcile image IDs/digests, templates, and inventories. |
| "SHA-256 present means authentic patch." | Checksums could come from spoofed sources. | Match trusted publishers/digests/signatures/provenance policies. |
| "Signed artifact has zero vulnerabilities." | Signers can sign buggy code or be compromised. | Verify identity + vulnerability-specific tests. |
| "Green scanner proves all issues resolved." | False negatives, missing scope, or stale scan rules. | Check tool scope, provenance, targeted tests, manual reviews. |
| "Canary passed means full production passed." | Canary covers only a subset. | Full rollout and per-population verification. |
| "Keep `CLOSED_VERIFIED` after rollback." | Vulnerable versions may have returned. | Reopen/reassess exposure; update risk decisions. |
| "VEX says not affected, so ignore all scan findings." | VEX may mismatch products/versions/configs. | Verify claims/issuers; track version/config shifts. |
| "Installed patch fixes BOLA and access policies." | Independent logic flaws stay open. | Control-specific remediation and negative tests. |
| "No CVE means no patching required." | Internal/custom code flaws may lack CVEs. | Remediate by findings/security requirements, not just public IDs. |
| "Primary DB updated is enough." | Replicas, extensions, DR, or client drivers remain vulnerable. | Cluster-wide version and dependency evidence. |
| "Mitigation config suffices without a fix plan." | Root cause persists; policies risk bypasses. | Verify mitigations, owners/expiries, and remediation roadmaps. |
| "Risk accepted means patched." | Masks residual risk and misstates technical fact. | Separate technical states from risk decisions. |
| "Scanner sees every asset." | Misses unmanaged, ephemeral, shadow services, and regions. | Reconcile scanners with infra/service/build inventories. |
| "Green status screenshot suffices for audits." | Lacks timestamps/builds/methods/coverage. | Collect provenance-backed evidence linked to artifacts. |
| "One-time pass stays valid forever." | Drift, rollbacks, new instances, and new threats arise. | Recheck triggers, monitoring, and expiries. |
| "Fast patches skip regressions." | Risks breaking data integrity/availability or opening security gaps. | Risk-based tests and emergency retrospectives. |
| "Production is too critical to touch, so defer forever." | Exposure lingers with zero risk acceptance. | Mitigations, risk owners, maintenance plans, escalations. |

## 21. Practical Exercise: Proving a Patch Actually Remediated Vulnerabilities

**Context:** a learning platform runs Spring Boot, Maven, Kubernetes, PostgreSQL, and cloud object storage. Security receives a vendor advisory affecting a PDF library in `export-worker` alongside an OS/kernel advisory on cluster nodes.

Observed facts:

1. A developer bumped the dependency in `pom.xml` and announced "code fixed". No dependency tree exists for the worker module.
2. CI builds green, yet the SBOM binds to a different image digest than production deployments run.
3. The container registry holds a signed new image, yet admission policies ignore publisher identity; deployments use mutable tags.
4. A 2-pod canary rolled out and stays healthy; 20 pods across other namespaces, a monthly CronJob, and a DR worker remain unchecked.
5. A scanner reports 16/16 scanned pods lack the affected library, while the service catalog lists 23 potentially relevant running/periodic workloads.
6. A VM/bastion installed the kernel patch, yet the running kernel matches the advisory-affected version; operators haven't rebooted.
7. Auto-scaling groups reference old launch templates; new nodes may boot un-updated kernels/base images.
8. Database primary completed maintenance; a partner-operated read replica and extension lack version evidence.
9. QA ran only happy-path PDF exports. No targeted parser security tests, malformed-input handling tests, or failure side-effect assertions ran.
10. An auditor requests final patch evidence pre-release, yet the report holds only a "deployment succeeded" screenshot.
11. Operations weighs rolling back due to lower throughput; the pre-rollback image contains the affected dependency.
12. The risk owner approved a temporary API WAF rule with no expiry, without checking worker input paths or verifying WAF blocks the exploit.
13. A SaaS vendor supporting certificate verification announced "all customers patched"; whether this platform's tenant/region received it is unclear.
14. The dashboard displays **100% patches completed** because all change tickets sit in `Done`.

### 21.1. Practice Tasks

1. **Classify evidence** in each item: patch available, source change, valid build, deployed, installed, active, verified, or unknown.
2. Build a **traceability matrix** from advisories/findings to affected assets, patch candidates, CI artifacts, running workloads, and re-test decisions.
3. Establish the actual **asset population** for PDF workers: APIs, worker pods, CronJobs, DR, namespaces/regions, image digests, and autoscaling.
4. Explain why scanner "16/16 pass" fails to prove all workers are patched; show how to build a reliable denominator.
5. Identify **missing evidence** required to verify artifact integrity/provenance across SBOMs, container images, and deployments.
6. Define acceptance criteria for patching the Spring Boot worker: dependency resolution, image digests, positive PDF tests, safe negative parser cases, and runtime verification.
7. Determine **when reboots or restarts are required** across hosts/kernels/DBs, and how to detect installed-but-inactive patches.
8. Design a canary → waves → full rollout plan and **rollback evidence** protecting against security re-exposure.
9. If rolling back to the vulnerable image, how must finding statuses, dashboards, and risk decisions update?
10. Evaluate the WAF mitigation: does it block the right attack path? When can the risk owner authorize interim operation?
11. For the SaaS vendor, which evidence proves the customer's exact tenant/region/product sits in the rollout?
12. Draft separate **Claim – Argument – Evidence** blocks for patch candidate, production activation, and verified vulnerability closure—never merging all three into one claim.
13. Design a YAML patch evidence record with `finding_id`, `asset_population_ref`, `build_digest`, `runtime_image_ids`, `retest_ref`, `exception_ref`, and `decision`.
14. Propose **KPIs/KRIs** distinguishing deployed coverage, active coverage, verified closure, pending reboots, overdue exceptions, and patch regressions.
15. If a team claims "no new CVEs appeared", is patch evidence proven? Why or why not?
16. Define re-review triggers for new nodes, rollbacks, vendor advisory revisions, changed CI signers, or DR activations.

### 21.2. Self-Check Hints

- Editing `pom.xml` **does not prove** transitive dependencies changed in the final JAR; require resolved classpaths and packaged artifact evidence.
- An SBOM for a different digest cannot substantiate the runtime image under inspection.
- Existing signatures unverified against identity/trust policies fail admission assurance; mutable tags never pin artifacts.
- A 2-pod canary yields claims only for the canary, not the entire workload population.
- Scanner 16/16 pass may hold **within the 16 scanned workloads**, yet a 23-item catalog signals gaps needing discovery or reconciliation.
- Installed kernel with old running version is **PATCH_INSTALLED_NOT_ACTIVE**, absent validated live-patch evidence.
- Old golden images/launch templates can spawn **new vulnerable instances** post-patch.
- Happy-path QA must be augmented with **security negative cases, failure paths, resource bounds, and parser-specific evidence**.
- Upgraded primary database does not prove replica/extension states or recovery paths.
- Rolling back to a vulnerable image invalidates prior `CLOSED_VERIFIED` status for live production; trigger re-triage and risk/mitigation decisions.
- API WAFs may **not block workers receiving untrusted documents** via queues or alternate routes; mitigations must verify exact trust boundaries.
- SaaS announcements are vendor assertions requiring product, tenant/region, timestamp, and customer integration checks.
- `Done` tickets reflect workflow state, **never technical closure evidence**.
- Missing asset inventories limit conclusions to partial scopes or `INSUFFICIENT_EVIDENCE`—never treat unknowns as zero.

### 21.3. Pre-Sign-Off Checklist for Patch Evidence Bundles

- Findings, advisories, affected versions/configs **verified**?
- Asset inventories and **denominators** cover all workloads/regions/DR/ephemeral instances?
- Patch artifacts match approved sources/identities/versions/digests/signatures per trust policy?
- Builds/tests/SBOMs/deployments/runtimes bind to the same **artifact and release**?
- Approvals hold proper change/risk authority, scopes, maintenance windows, and rollback plans?
- Tests cover appropriate **security negative + positive + compatibility + regression** cases?
- Restarts/reboots/activations finished or clearly marked pending?
- **Actual runtime evidence** captured per cohort/asset in scope?
- Re-scans/re-tests validate the vulnerability and account for tool limits?
- Evidence covers data integrity, service availability, and zero security regressions?
- Out-of-scope/unknown assets, exceptions, rollbacks, and due dates documented?
- Reviewers hold authority, timestamps, evidence references, and auditable decisions?
- Triggers in place to catch **reappearing vulnerable versions**?

## Summary

**Patch evidence** is far more than a successful installation, update command, release note, or ticket status. A credible evidence chain links **findings and affected scopes → exact/trusted patch selection → builds/tests/approvals → deployment across the true population → effective running version verification → vulnerability-specific re-testing → reviewer closure → monitoring drift, rollbacks, and recurrence**.

In **security assurance**, honestly separate **patch available, patch installed, patch running, and vulnerability verifiably remediated**. When inventories are incomplete, restarts are pending, re-tests are missing, rollouts remain partial, or only vendor assertions exist, record `INSUFFICIENT_EVIDENCE` or appropriate pending states; when mitigations leave root causes intact, track residual risks and owners separately. Conclude `CLOSED_VERIFIED` only when evidence specifies **scope, versions/builds, provenance, observation timestamps, verification criteria, assessors, and explicit limitations**—turning patch management into an auditable, continuously improving risk-reduction program rather than a tally of software updates.
