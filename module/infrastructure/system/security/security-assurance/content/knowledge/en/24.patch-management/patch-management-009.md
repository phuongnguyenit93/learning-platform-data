# Tracking Patch Coverage – Measuring Patch Coverage with Evidence

## Learning Objectives

After this lesson, you can:

- Define **patch coverage** and distinguish it from patch deployment success, vulnerability remediation, SLA compliance, scanner coverage, and security assurance.
- Construct a **valid denominator** from asset inventories, patch applicability, time windows, and patching obligations; avoid inflating metrics by dropping unmeasured assets.
- Distinguish states: **applicable, verified not applicable, installed, effective, pending reboot, failed, rolled back, deferred, exception, and unknown**.
- Verify patches are genuinely active across **hosts, VMs, containers, Kubernetes workloads, Java dependencies, images, and managed services** rather than seeing only downloaded packages.
- Design inventory/reconciliation, freshness rules, data provenance, denominator confidence, and quality gates so "no defects seen" is never equated with "patched".
- Analyze metrics: asset coverage, asset–patch obligation coverage, deadline/SLA compliance, critical exposures, deployment success, scan coverage, and time to remediate.
- Build dashboards segmented by business criticality, Internet exposure, environment, exploitability, and patch cohort; pair average percentages with **absolute counts of real critical gaps**.
- Create evidence register templates, requirements/acceptance criteria, data tests, drift detection, findings, and escalations.
- Practice with Java 17, JUnit 5, Linux/Windows/Kubernetes examples, and two case studies in **SECURITY_SECURITY_ASSURANCE**.

## 1. What Is Patch Coverage?

**Patch coverage** describes the proportion or extent to which **in-scope assets/patching obligations** have been deployed and appropriately verified. This metric tells organizations what portion of required targets reached an acceptable patch state, what remains missing, and how confident the conclusion is.

In patch management, saying "patch deployed" is insufficient. Prove:

1. You know **which assets** must be evaluated.
2. You know **which patch or target state** applies to each asset.
3. The patch/configuration/fixed version resides on the **actually running instance**.
4. Necessary activation steps—restarts, rollouts, failovers, rebuilds, or migrations—finished where needed.
5. No rollbacks, old hosts/images, or alternate execution paths retain the vulnerability.
6. Telemetry/tests/evidence are sufficiently fresh and properly scoped for numerator inclusion.
7. Unknowns, expired evidence, and exceptions remain visible rather than disappearing from reports.

Within **SECURITY_SECURITY_ASSURANCE**, patch coverage is a **conditional security assurance claim**: "Across the defined asset set and patch requirements, how many obligations carry evidence confirming an active patch at the evaluation timestamp?". Teams must trace **risk and requirements → assets/patches → deployment → verification → evidence → findings/remediation/retesting**, rather than watching a single percentage.

### Easily Confused Example

Operations reports: "Deployed patches to 98% of servers." Yet:
- 14 VMs lack agents and are absent from the dashboard.
- 7 Windows servers installed the update but remain pending reboot.
- Some Kubernetes nodes were patched, while container images still bundle an exploitable dependency.
- A Java service bumped `pom.xml`, yet production runs the old JAR.
- Hosts newly spawned from a flawed golden image missed the scan window.

That 98% may reflect **job delivery success across visible hosts**, not true patch coverage or vulnerability remediation coverage across the system. Define **denominator, completion state, evidence sources, and timestamp** before publishing.

## 2. Where Does Patch Coverage Sit in Patch Management?

Patch management workflows typically span:

~~~mermaid
flowchart LR
    I["Inventory assets / software"] --> A["Patch & advisory applicability"]
    A --> R["Risk-based prioritization"]
    R --> P["Approve change / rollout plan"]
    P --> D["Deploy patch or fixed build"]
    D --> V["Verify effective state"]
    V --> C["Calculate coverage and SLA"]
    C --> E["Evidence, findings, exceptions"]
    E --> M["Monitor drift and reassess"]
    M --> I
~~~

Patch coverage **does not replace** other activities:

| Measure / Activity | Question | What It Does Not Prove |
| --- | --- | --- |
| **Inventory coverage** | Were all in-scope assets identified? | Assets are patched |
| **Scan coverage** | Did scanners inspect the assets? | Patches are active |
| **Deployment success** | Did the tool report apply succeeded? | Runtime executes fixed code |
| **Package installed** | Is the package or KB listed in inventory? | Restart/reload of fixed binary occurred where needed |
| **Patch coverage** | Of in-scope obligations, how many are **verified effective**? | Zero other vulnerabilities remain |
| **Vulnerability remediation coverage** | How many findings/exposures are verified fixed? | All baseline patches met |
| **SLA compliance** | How many obligations met policy deadlines? | All obligations currently patched |
| **Exception coverage** | How many deferred findings have valid acceptances? | Findings are fixed |
| **Security assurance** | Does claim have exact version/deployment/scope evidence? | Risk cannot occur in the future |

**Patch coverage measures application posture**, never a declaration that the system "has zero vulnerabilities".

## 3. Unit of Measurement: Coverage of What?

No single denominator fits every context. State the exact **unit of analysis**.

### 3.1. Asset Coverage

Each host/workload counts once if it meets **all mandatory baseline patch requirements**.

- Good for: quick view of fleet compliance.
- Limitation: a host missing one critical patch and one missing 20 patches both count as one non-compliant host.
- Requires defining "fully patched" per baseline/time window.

### 3.2. Asset–Patch Obligation Coverage

Each applicable **(asset, patch requirement)** pair counts as one obligation.

Example:
- `vm-01` needs `OS-PATCH-A` and `OS-PATCH-B` → **2** obligations.
- `vm-02` needs `OS-PATCH-A` only → **1** obligation.

If both patches are active on `vm-01` while `vm-02` lacks patch A:
- Verified = 2 obligations.
- Applicable obligations = 3.
- Coverage = `2/3 ≈ 66.7%`.

Useful for patch campaigns and requirement traceability, yet equal weighting can hide an unpatched ultra-critical asset.

### 3.3. Vulnerability–Asset Coverage

Unit is **(asset, vulnerability finding)** post-applicability check. One patch may resolve multiple vulnerabilities; conversely, one vulnerability may require combining a package update and a config change. Never equate patch counts with CVE counts.

### 3.4. Release/Image Coverage

Unit is **image digest, deployment, or workload instance**:
- How many replicas run the exact fixed digest?
- Do old images linger on nodes, scheduled jobs, CronJobs, or rollback registries?
- Are new deployments spinning up from old base images?

**Mutable Docker tags cannot identify patch status.** Require digests/runtime identities. "Image built" does not mean "image running".

### 3.5. Named Metrics

| Metric Name | Unit | Example Question |
| --- | --- | --- |
| Fleet patch-baseline coverage | Host/workload | How many assets meet the full baseline? |
| Patch obligation coverage | Asset–patch requirement | How many obligations have effective evidence? |
| Critical exposure coverage | Critical/exposed obligations | How many public-facing gaps are resolved? |
| Vulnerability remediation coverage | Affected asset–finding | How many exposures are no longer affected? |
| Deployment completion | Jobs/targets | On how many targets did the deploy tool finish? |
| Evidence coverage | Obligations with acceptable observations | How many obligations have proven statuses? |

Never blend ratios with mismatched denominators and report a generic "95% patch coverage".

## 4. Establishing Scope and a Trustworthy Denominator

### 4.1. Start from Approved Scope

Dimensions to define:
- Systems, owners, business units, and services.
- Production/staging/dev and inclusion rules.
- Cloud accounts/projects/subscriptions, datacenters, clusters, and regions.
- Hosts/VMs, bare metal, VDI, laptops, appliances, container base images, managed services.
- In-scope OSes, middleware, libraries, runtimes, firmware, network devices, patch families.
- Asset criticality, data classification, and network exposure.
- Snapshot timestamp or reporting window.
- Policy/baseline version and patch applicability source.

**Never build your denominator from "machines currently sending agent telemetry"** if agentless assets exist. That creates denominator bias.

### 4.2. Inventory Sources

| Source | Strength | Limitation |
| --- | --- | --- |
| CMDB/service catalog | Owners, business context, criticality | Can go stale |
| Cloud/VM inventory | Running/terminated instances, tags, regions | Does not auto-inspect all internal software |
| Endpoint/patch agents | Installed packages and job statuses | Unmanaged/offline assets absent |
| Vulnerability scanners | Detections, versions, exposure | Coverage and detection limits |
| Container registries | Image manifests and digests | Existence does not mean deployed |
| Kubernetes API | Live pods, nodes, images, rollouts | Other jobs/clusters may go uninventoried |
| CI/CD artifact records | Build/deployment identities | Releases may not reach all runtimes |
| SBOM/dependency graphs | Component identities inside described artifacts | SBOMs may be incomplete or lag builds |
| Network discovery | Catches unmanaged hosts/services | Does not always identify owners |
| Asset ownership attestations | Confirms scope/operational exceptions | May lack independent telemetry |

### 4.3. Merging and Deduplicating

One asset may appear by hostname, IP, cloud instance ID, VM UUID, endpoint agent ID, or Kubernetes UID. Define **per-class identity rules** and avoid bad merges:
- Dynamic IPs are unreliable primary keys for VMs.
- Hostnames can be reused.
- One container image digest can run across multiple deployments.
- One image tag can point to different digests over time.
- One node runs multiple pods; patching node OS does not patch app libraries.
- Multi-region services require checking corresponding regional releases/deployments.

Retain mappings and provenance during reconciliation. When asset identity cannot be resolved, log a **reconciliation gap**—never silently drop it from the population.

### 4.4. Applicability Must Be Evidenced

A patch requirement applies only when conditions match, e.g.:
- OS version/architecture matches affected builds.
- Package/version and configs are affected.
- Vendor advisory applies to the firmware model.
- Product feature/code path sits within remediation scope.
- Patch is superseded by a superseding patch or equivalent fixed backport per advisory/vendor.

**Not applicable** requires a verified source; never use "scan reported nothing" as proof if the scanner lacked access/sources. Track uncertain applicability as **UNKNOWN_APPLICABILITY**, keeping it in the unresolved set until triaged.

### 4.5. EOL and Unsupported Assets

An unsupported host must not leave the denominator merely because the vendor stopped shipping patches. You must:
- Record unsupported/no-fix status.
- Define risk treatment (upgrade/migrate/isolate/decommission).
- Preserve the gap or scoped risk exposure.
- Exclude from active population only upon **verified decommissioning**, not merely opening a ticket.
- Authorized exceptions/risk acceptances never turn hosts into patched.

## 5. Patch Lifecycle and Verification States

### 5.1. State Model

| State | Interpretation | Included in Verified Numerator? |
| --- | --- | --- |
| **CANDIDATE** | Patch requirement awaiting evaluation | Not yet |
| **NOT_APPLICABLE_VERIFIED** | Inapplicable, with properly scoped evidence | Excluded from eligible denominator, reported separately |
| **UNKNOWN_APPLICABILITY** | Applicability unknown | No; tracked as unresolved |
| **APPLICABLE_NOT_PATCHED** | Confirmed needing patch, unhandled | No |
| **SCHEDULED** | Scheduled | No |
| **DOWNLOADED/STAGED** | Downloaded or staged for rollout | No |
| **DEPLOYING** | Deploying | No |
| **INSTALLED_PENDING_RESTART** | Package/KB installed, inactive pending restart if required | No |
| **DEPLOY_FAILED** | Failed or inconclusive outcome | No |
| **ROLLED_BACK** | Reverted to affected build/version | No |
| **VERIFIED_EFFECTIVE** | Exact fixed state running on runtime with fresh evidence | **Yes** |
| **DEFERRED_APPROVED** | Valid exception or approved deferral | No |
| **MITIGATED_NOT_PATCHED** | Exposure-reducing control active, unpatched | No |
| **UNKNOWN/STALE_EVIDENCE** | Missing, mis-scoped, or expired data | No |

If a patch is a **hotpatch truly active without rebooting** per a verified vendor mechanism, it may mark `VERIFIED_EFFECTIVE`. Never assume "all Linux/Windows patches need reboots" or "none need reboots"; decide by package/runtime and evidence.

### 5.2. Installed Does Not Equal Effective

A package may be downloaded/installed while:
- Processes still hold old libraries mapped in memory.
- The new kernel has not booted.
- Windows Update awaits restart.
- Kubernetes deployments still run the old image.
- Other replicas or nodes have not rolled out.
- Workloads run a different container image than scanned.
- Jobs rolled back after deployment failure.
- Software holds multiple copies of a library, leaving one vulnerable.

Depending on patch type, verify **loaded modules, running kernels, process versions, image digests, process restarts, or end-to-end behavior**.

### 5.3. "Patched" Must Rest on Effective Fix Semantics

Linux packages may use **security backports**: version strings differ from upstream fixed versions while vendor packages carry the patch. Windows updates may be superseded by cumulative updates. Thus:
- Never compare lexical version numbers alone.
- Use appropriate vendor advisories/fixed-build metadata.
- Cross-check OS distribution releases, channels, package builds, or supersedence.
- Tie conclusions to advisory/patch rule versions and actual artifacts.
- Retest critical vulnerabilities when needed, as KB/package presence does not prove all exploit paths are closed.

## 6. Formulas and Ratio Interpretation

### 6.1. Set Definitions

At snapshot time `t`, define:

- **Candidate universe U(t):** asset–patch requirement pairs potentially relevant per approved inventory and baseline.
- **Verified not applicable N(t):** pairs excluded from applicability **with trustworthy evidence**.
- **Eligible denominator D(t):** set `U(t) \ N(t)`, covering both confirmed applicable pairs and unknown-applicability pairs needing investigation.
- **Verified effective V(t):** subset of `D(t)` with valid, fresh patch/runtime evidence and no rollbacks.

Thus:

~~~text
Patch obligation coverage (%) =
    100 × count(verified_effective obligations)
        / count(eligible obligations)

Eligible obligations =
    candidate in-scope obligations − verified_not_applicable

Unknown applicability / stale evidence / approved deferrals
    remain in the denominator until an appropriate exclusion decision occurs.
~~~

**Zero denominator** must never default to 100%: display `N/A (0 eligible obligations)` with clear inventory scope and rationale. If the population itself is unknown, output `INCONCLUSIVE`, not `N/A`.

### 6.2. Calculation Example

In a patch cohort with 132 candidate asset–patch pairs:
- 12 **NOT_APPLICABLE_VERIFIED** with evidence.
- 72 **VERIFIED_EFFECTIVE**.
- 18 **APPLICABLE_NOT_PATCHED**.
- 10 **INSTALLED_PENDING_RESTART**.
- 8 **DEPLOY_FAILED**.
- 7 **UNKNOWN/STALE**.
- 5 **DEFERRED_APPROVED**, yet still affected.

Total eligible = 132 − 12 = **120**, matching 72 + 18 + 10 + 8 + 7 + 5.

~~~text
Coverage = 72 / 120 × 100 = 60%

Not applicable verified: 12 (reported separately)
Pending restart:        10 (not counted in numerator)
Approved deferrals:      5 (unpatched; retained in denominator)
Unknown/stale:           7 (not auto-counted patched)
~~~

If a dashboard drops the 5 exceptions and 7 unknowns from the denominator to report 72/108 = 66.7%, it describes **a different population**, not the original full coverage. Publish exact exclusion criteria, reasons, and risk implications. Exceptions may affect **policy compliance** when properly authorized, yet **never raise technical patch coverage**.

### 6.3. Asset-Level Metric

An asset counts "fully patched" only when:
- Its full relevant patch baseline is known.
- Every applicable obligation is `VERIFIED_EFFECTIVE`.
- Zero mandatory obligations are `UNKNOWN/STALE`.
- Evidence remains within policy freshness limits.

~~~text
Fleet patch-baseline coverage (%) =
    100 × fully_verified_assets / all_in_scope_assets
~~~

If an asset lacks full applicability inventory, it is not fully verified. Never treat missing telemetry as compliant.

### 6.4. SLA Compliance Differs from Coverage

Example: a patch is not yet deployed, yet its remediation deadline **has not arrived**. Technical coverage is under 100%, without necessarily breaching SLA.

Conversely, a patch deployed **after its deadline** raises current coverage without erasing the historical SLA breach. Report separately:

- **Current verified patch coverage:** effective at snapshot `t`.
- **Deadline performance:** resolved on time per policy/vulnerability risk.
- **Open overdue:** overdue obligations still affected.
- **Historical lateness:** resolved obligations that breached deadlines.

Never reset deadlines when swapping ticket/scanner IDs or issuing late exceptions.

## 7. Timelines, Cohorts, and Denominator Drift

### 7.1. Tracking a Fixed Cohort

Patch campaigns often lock a cohort: assets and patch requirements fixed at time `t0`. Measure:
- Coverage at `t0`.
- Coverage at 24h, 7 days, or scheduled maintenance waves.
- At closure: verified, overdue, unknown, and excepted counts.
- Assets added post-`t0` as a new cohort or per transparent rules.

Fixed cohorts prevent "moving the denominator" to inflate percentages.

### 7.2. Continuous Fleet Snapshots

In ongoing operations, each snapshot `t` reads current assets and baselines. When autoscaling grows or shrinks fleets, percentages shift even without patching activity:
- Terminated VMs with evidence leave the active population.
- New VMs spawned from old images enter as unpatched obligations.
- Pods recreated from fixed digests raise coverage.
- Old pods in un-updated regions keep dragging coverage down.

Display **absolute counts** alongside denominators, not just percentage lines.

### 7.3. Historical Comparisons Require Consistent Definitions

If a dashboard switches from asset-level to obligation-level or expands scan coverage, before/after figures **cannot be compared directly**. Retain:
- Metric definition/version.
- Population and exclusion rules.
- Asset inventory snapshot.
- Patch baseline and rule versions.
- Measurement timestamp.
- Evidence freshness thresholds.

When historical methods cannot be reconstructed, note limitations instead of attributing changes solely to remediation.

## 8. Evidence Freshness and Confidence

### 8.1. Evidence Has a Lifecycle

An observation accurate at check time can go stale when:
- Instances reimage/roll back.
- Golden images change.
- Deployments move regions.
- Vendor patches are superseded.
- Advisory scopes shift.
- Agents disconnect.
- Container image tags repoint.
- Processes restart from old artifacts.

Therefore, every observation needs `observedAt`, `source`, `assetId`, `patchRequirementId`, `artifactDigest/build`, and `verificationMethod`.

### 8.2. Freshness Policies

A policy must define:
- Which data requires direct runtime inspection.
- Maximum evidence age by criticality/risk.
- Which change signals invalidate evidence **immediately**, without waiting for TTL expiry.
- Handling of clock skew/timezones or future timestamps.
- Whether scanner/agent outages flip status to `UNKNOWN/STALE`.
- Reviewers and runbooks when telemetry sources fail.

Freshness limits should derive from policy and risk—**never apply an arbitrary hour/day count as a universal standard**. For actively exploited public-facing flaws, weeks-old data is plainly inadequate.

### 8.3. Data-Quality Dimensions

| Dimension | Must Prove | Warning Sign |
| --- | --- | --- |
| **Completeness** | All in-scope assets/baselines covered | Unmanaged hosts, unscanned regions |
| **Accuracy** | Exact versions/effective states | Agent says installed while kernel is old |
| **Freshness** | Observations sufficiently recent to snapshot | Stale scans, offline hosts |
| **Identity matching** | Bound to exact asset/build/deployment | Reused hostnames, wrong image tags |
| **Applicability confidence** | Not-applicable backed by evidence | Missing advisory mappings |
| **Integrity/provenance** | Evidence protected from tampering | Logs/reports lacking trust controls |
| **Consistency** | Sources agree or reconciled | Agent PASS while scanner sees vulnerable |
| **Coverage boundaries** | Clear view of unchecked sources | Unchecked queues/images/test envs |

### 8.4. Never Let UNKNOWN Become PASS

Source statuses should include `HEALTHY`, `DEGRADED`, `UNAVAILABLE`, and `UNKNOWN`. When observations are missing, never default to `PATCHED` or perpetual "last known green".

Strong dashboards pair coverage percentages with:
- Agentless asset count.
- Unknown-applicability obligation count.
- Fresh evidence rate.
- Source outages and last-observed ages.
- Conflicting observations awaiting reconciliation.

## 9. Verifying Patch Coverage on Operating Systems and Servers

### 9.1. Linux: Package Installed Differs from Running State

**Read-only** inspection examples on a Debian/Ubuntu host:

~~~bash
# Actually running kernel:
uname -r

# Installed kernel package may differ from the running kernel:
dpkg-query -W linux-image-amd64

# Installed package on Debian/Ubuntu systems:
dpkg-query -W openssl
~~~

On RPM-based distributions, inspect packages via `rpm -q <PACKAGE_NAME>` and kernel via `uname -r`. Reconcile outputs **against distro, release, vendor advisories, and fix semantics**; never treat upstream version strings as the sole rule because vendors backport security fixes.

Questions to answer:
1. Does the host belong to the patch cohort?
2. Which distro/kernel/package builds does the advisory target?
3. Was the fixed package actually installed?
4. If reboot is needed, did the host boot into the fixed kernel/component?
5. Do processes still hold old libraries in memory, needing restarts?
6. Is the host running the verified kernel/security config or was it rolled back?
7. When was the observation taken, from which source/identity?
8. Are multiple kernel/package copies present, and which fleet hosts remain un-updated?

A single `dpkg-query` or `rpm -q` **does not prove** vulnerability remediation across every service. Vendor advisory mappings, package manager history, process inspection, reboot states, and risk-aligned negative tests may be needed.

### 9.2. Windows: KBs and Restart States

Example checks on a Windows host:

~~~powershell
# Illustrative inspection; Get-HotFix does not list all update types.
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 20

# OS/build info for policy/advisory matching:
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
~~~

**Limitation:** `Get-HotFix` is incomplete for all Windows servicing stacks, Defender definitions, application patches, or firmware. Cumulative/superseded updates make simple presence/absence KB checks error-prone. Use proper inventory/patch management sources, effective OS builds, update histories, and pending reboot states.

When an agent reports `INSTALL_SUCCEEDED` yet restart is pending, default to **unproven effective state** unless a specific patch mechanism/requirement confirms a rebootless hotpatch is active.

### 9.3. Network Appliances and Firmware

Router/firewall/appliance patch coverage requires:
- Device inventories and model/firmware families.
- Vendor advisories and affected/fixed firmware.
- Running firmware and active/standby node states.
- Maintenance windows and failover integrity.
- Management-plane exposure.
- Telemetry/attestations from devices or vendors.
- Rollback/recovery and support status.

An uploaded firmware image while the appliance still boots the old version never counts patched. For HA pairs, verify **every traffic-handling node**, not only the active unit.

### 9.4. Offline Host Agents

When a patch agent goes offline:
- Never drop the host from the population merely because it vanished.
- Use discovery/CMDB/cloud inventories to check if it remains active.
- Separate **offline assets** from **decommissioned assets**.
- Mark `VERIFIED_EFFECTIVE` only if existing evidence remains policy-valid with no invalidation triggers.
- Lacking sufficient evidence, mark `UNKNOWN/STALE` and open source-health investigation.

## 10. Coverage for Java/Spring Boot, Containers, and Kubernetes

### 10.1. Java Dependency Patches

An issue may be fixed by upgrading `com.example.training:report-parser`. To claim effective patching:
1. Build/dependency graph confirms no affected versions remain per advisory.
2. Fixed/mitigated version matches ecosystem and configuration.
3. Release JAR/WAR/container built from updated dependency source.
4. Artifact digest bound to CI tests and SCA/security verification.
5. Production deployments actually run the exact artifact/digest.
6. Workers/CronJobs/legacy endpoints no longer use the old library.
7. If affected libraries remain on other classpaths, never close the full finding.
8. If remediation relies on configs/feature disablement, verify effective behavior separately.

Example commands inspecting resolved dependencies:

~~~bash
# Maven: inspect resolved dependency graph.
mvn -B -ntp dependency:tree

# Gradle: inspect runtimeClasspath per matching configuration.
./gradlew dependencies --configuration runtimeClasspath
~~~

**These commands do not prove production runtime is patched.** They may also omit other configurations, plugins, native libraries, or dynamically loaded modules.

### 10.2. Container Images

Distinguish four states:
- Base image published fixed version.
- Application image rebuilt atop new base image.
- Image digest scanned, approved, and published.
- Workloads actually running the **exact approved digest**.

Running containers do not swap bytes just because a registry gains a new image. Rollouts must replace images/pods per deployment strategy and verify replicas.

### 10.3. Kubernetes Rollouts

Questions:
- Which Deployments/DaemonSets/StatefulSets/CronJobs are in scope?
- What is the desired image digest?
- Which digests are pods actually running?
- Did rollouts complete with policy-compliant available replicas?
- Are old pods or orphaned jobs still running?
- Do other clusters/namespaces/regions still use old images?
- Did any pod roll back or scale up from an unpatched image?
- Did node OS patches finish drains/reboots and resume safe scheduling?

Read-only commands usable in **authorized** environments:

~~~bash
# List and inspect current state only; performs no rollout.
kubectl get deployments -A
kubectl get pods -A -o wide

# Read status payloads including containerStatuses[].imageID where present.
kubectl get pods -A -o json
~~~

JSON output is merely raw data. Map `metadata.uid`, namespace, owner/controller, `spec.containers[].image`, and `status.containerStatuses[].imageID` to approved release digests/patch obligations. Unready pods are not necessarily serving traffic; idle CronJobs remain future risks able to spawn vulnerable workloads. Define scope and rules for inactive controllers.

### 10.4. Image Digests vs. Tags

Example:
- `registry.example/app:stable` can point to different images over time.
- `registry.example/app@sha256:<DIGEST>` uniquely identifies immutable manifest content.
- If CI scanned digest A while production pulled digest B, never use A's evidence to mark B patched.

**Artifact integrity is necessary but insufficient:** image A may match exact built bytes while still containing a vulnerable package; patch baseline/advisory mapping and remediation verification remain mandatory.

### 10.5. Dependency and OS Patching Are Independent Layers

A pod may have a fixed Java library on a vulnerable node kernel; or a patched node may run containers holding affected JARs. Therefore:
- Measure node OS baselines on nodes.
- Measure container base image dependencies on image digests.
- Measure app dependencies on built artifacts/workload releases.
- Never sum layers into a vague "100% patched" without stating units and rules.
- One risk scenario may require verifying **multiple obligations**.

## 11. Managed Services, Serverless, and SaaS

Organizations may lack package-manager access to managed databases, PaaS, or SaaS. That does not remove patch risk governance duties.

### Delineate Responsibilities

- What does the cloud/vendor manage (managed OS, engines, control planes)?
- What does the customer control (engine versions, client libraries, plugins, configs, maintenance windows)?
- Which version/advisory/maintenance statuses and evidence does the provider supply?
- Are there delayed maintenance windows, pinned versions, or incomplete upgrades?
- What contractual/security duties and vendor escalation paths exist?
- Can customers select fixed engine versions or must they wait on the vendor?

### Evaluation Matrix

| System | Evidence Type | Limitation |
| --- | --- | --- |
| Managed database | Engine versions, provider advisories/maintenance statuses, configs | Host-level patches often not directly observable |
| Managed Kubernetes control plane | Cluster versions/provider maintenance notices | Worker nodes/app images carry separate duties |
| Serverless functions | Published function versions, runtimes, layer/package digests | Underlying provider host patches unobservable |
| SaaS | Vendor attestations, release notices, security reports | Granularity and freshness depend on vendor |
| IoT/appliances | Firmware versions and vendor confirmations | Offline devices or unapplied OTAs |

When evidence cannot substantiate required claims, record **vendor-assurance limitation/INCONCLUSIVE** or policy-approved substitute evidence. Never assume patched just because "it's vendor-managed".

## 12. Risk-First Prioritization Instead of Chasing Percentages

Fleet-wide coverage can look high while critical gaps persist. Segment by:

- **Asset criticality:** core identity, payments, customer data, production admin.
- **Exposure:** Internet-facing, partner-facing, internal, restricted management.
- **Exploit intelligence:** known exploited, active exploitation evidence, credible public exploits.
- **Severity:** CVSS and affected component risk.
- **Reachability:** vulnerable code paths, privileges, preconditions.
- **Business impact:** data, availability, safety, privacy.
- **Time to deadline:** remediation targets and overdue days.
- **Compensating controls:** verified coverage, bypasses, durability.
- **Evidence confidence:** actual deployments, versions, source health, testing.

### Risk-Segmented Reporting

| Segment | Useful Coverage | Must Display Beyond Percentage |
| --- | --- | --- |
| Internet-facing critical | Verified effective / eligible critical obligations | Affected endpoints, active exploits, overdue counts |
| Identity/admin services | Critical baseline per service/host | MFA/IAM/TLS dependencies, failure modes |
| Customer data workloads | Relevant OS/app/image obligations | Cross-tenant risks and actual deployments |
| Internal batch/queues | Worker/producer/library obligations | Internal bypasses, unscanned jobs |
| End-user devices | Device baseline coverage | Unmanaged/offline/unsupported counts |
| Vendor/managed services | Verified provider/customer obligations | Evidence freshness and owners |
| Unsupported/EOL | Migration/isolation progress | Count of assets still in production |

### Example: High Coverage Still Requiring Escalation

A fleet has 1,000 obligations, 990 verified effective: **99%**. Among the remaining 10, one sits on a public sensitive-data API with an actively exploited flaw. That 99% **does nothing** to lower the urgency of that specific risk.

Display side by side:
- Fleet-wide coverage.
- Coverage of critical/known-exploited exposures.
- Count of public/high-impact unpatched obligations.
- Count of overdue critical gaps.
- Count of UNKNOWN assets and confidence levels.
- Containment actions and owners.

Never use fleet averages as the sole release/admission gate.

## 13. Exceptions, Mitigations, and Patch Coverage

When timely patching is blocked, vulnerability management may use **time-bound exceptions/risk acceptances** or compensating controls. Neither turns an unpatched state into an effective patch.

Examples:
- A host holds an approved maintenance-window exception.
- A WAF rule reduces exploitation likelihood of a web flaw.
- A package is isolated from public ingress.
- A managed device awaits a vendor patch.

How to report:
- **Technical patch coverage:** unpatched obligations stay in the denominator, excluded from the numerator.
- **Risk treatment status:** mitigated/active exceptions retain separate records.
- **SLA policy status:** policy-authorized deviations may be permitted without rewriting history.
- **Residual risk:** retains owners, uncertainties, and review triggers.
- **Remediation backlog:** keeps active plans and deadlines.

| Situation | Patch Numerator | Risk Management |
| --- | --- | --- |
| Verified effective fixed state | Yes | Risk scenario may resolve if tests fit |
| Installed, needs restart | No | Work item stays open |
| WAF/segmentation verified, unpatched | No | Mitigation with coverage/risk review |
| Approved exception, unpatched | No | Residual risk accepted within expiry/scope |
| Evidenced false positive / N/A | Excluded from eligible denominator | Store determination rationale/expiry |
| Scanner silent due to missing source | No | UNKNOWN/INCONCLUSIVE |
| EOL without patch | No | Migration/isolation/decommission; possible exception |

### Avoid Denominator Abuse

You may publish a separate `policy-compliant-or-excepted` metric counting authorized exceptions under compliance rules—**provided it carries a distinct name**. Never present it as technical patch coverage or vulnerability remediation rate.

## 14. Reconciling Multiple Sources and Resolving Conflicts

Platforms often exhibit conflicting observations:
- Patch tool reports installation succeeded.
- EDR agent reports new package version.
- Vulnerability scanner still reports affected.
- Cloud inventory lists new unscanned instances.
- CMDB lists an asset retired, yet network discovery detects a live service.
- CI reports fixed image, while runtime runs an old digest.

Never resolve this by picking whichever source looks "greenest".

### Reconciliation Workflow

1. Map all records to **canonical asset/deployment identities** and timestamps.
2. Classify evidence type: intent/job outcome vs. actual-state observation?
3. Check baseline/advisory rule versions and vendor backports/supersedence.
4. Match deployments/builds/digests to the exact scan timestamp.
5. Check evidence freshness, source completeness, and scanner credentials.
6. Categorize: conflicting, stale, not applicable, unpatched, or verified effective.
7. Run targeted checks on the asset when conclusions affect critical risks.
8. Keep an audit trail of decisions; never delete conflicting records.
9. Open findings if systematic source/coverage defects appear.
10. Recompute metrics using versioned snapshots/rules.

### Reconciliation Examples

| Observation A | Observation B | Question | Interim State |
| --- | --- | --- | --- |
| Job SUCCESS | Pending reboot | Is the fix active? | Pending restart |
| Fixed JAR in CI | Old digest in prod | Which release is running? | Unpatched production |
| Scanner affected | Vendor backport claimed | Do package build/advisory mappings match? | INCONCLUSIVE until verified |
| CMDB retired | Cloud instance running | Was host actually decommissioned? | In scope / investigate |
| KB absent | Superseding cumulative KB installed | Equivalent Windows servicing state? | Verify effective |
| Zero scan findings | Scanner source down | Any other actual-state evidence? | UNKNOWN |
| Container image scanned fixed | Old CronJob template | Could future jobs run the vulnerable image? | Scope gap |

## 15. Rollout Waves, Rollbacks, and Persistent States

Patch campaigns may roll out in waves: canary → limited production → broad production. To track coverage accurately:
- Bind each obligation to `waveId`, deployment/maintenance windows, and owners.
- Report status per wave; never count scheduled as patched.
- Require acceptance tests for app health, functionality, and security effectiveness.
- Verify restarts/reboots, primary/standby pairs, and auto-restarting workloads.
- Track rollback events; reverting to affected versions **removes them from the numerator**.
- Post-rollback, enforce containment/exceptions/reassessment if risks remain.
- Never overwrite historical snapshots; capture new snapshots and event trails.

### Handling Rollbacks

1. Release A contains the fixed package and verifies PASS.
2. Deployment hits a regression and rolls back to Release B holding the affected package.
3. Post-rollback snapshots must flip applicable obligations to **ROLLED_BACK/UNPATCHED**.
4. Patch coverage drops; findings reopen or update.
5. Teams pursue new fixes, compensating controls, and rollout plans.

Never preserve "Patched" status merely because a build passed once previously.

## 16. Security Assurance Requirements for Coverage

IDs below are **training examples**, not standard compliance clauses.

| ID | Verifiable Requirement | Verification |
| --- | --- | --- |
| **PC-REQ-01** | In-scope assets must reconcile from independent inventories with owners | Asset joins and unmanaged-host discovery tests |
| **PC-REQ-02** | Patch obligations mapped by exact product/version/config and advisory/baseline version | Applicability rule reviews |
| **PC-REQ-03** | `NOT_APPLICABLE` excluded from denominator only with verified evidence | Exclusion negative tests |
| **PC-REQ-04** | `UNKNOWN/STALE/DEFERRED` never counted verified patched | Metric unit tests |
| **PC-REQ-05** | Installed pending restart/rollout never counted effective before verified activation | Reboot/restart tests |
| **PC-REQ-06** | Metrics state unit, scope, cutoff, denominator/numerator, and calculation version | Dashboard/evidence inspections |
| **PC-REQ-07** | CI artifacts and production runtimes reconciled by digest for app/image patches | Deployment verification |
| **PC-REQ-08** | Critical Internet-facing unpatched obligations alerted/escalated per policy | Synthetic gap/alert tests |
| **PC-REQ-09** | Every overdue/unsupported obligation has an owner and risk treatment | Backlog/exception reviews |
| **PC-REQ-10** | Coverage evidence tracks freshness/source health; never auto-PASSES on missing data | Source-outage tests |
| **PC-REQ-11** | Backports, supersedence, and applicability mappings use trusted vendor rules | Vendor mapping tests |
| **PC-REQ-12** | Rollbacks update current patched statuses and risks | Rollback integration tests |
| **PC-REQ-13** | Releases verify in-scope transitive app dependencies/workers | Artifact/SBOM/test comparisons |
| **PC-REQ-14** | Statuses/findings/exceptions separated so technical numerators stay accurate | Approved-deferral negative tests |
| **PC-REQ-15** | Cohort/criticality coverage publishes denominator drift and absolute gap counts | Historical comparison reviews |
| **PC-REQ-16** | Patch coverage findings close only after actual-state verification/retests | Closure evidence tests |
| **PC-REQ-17** | Managed/vendor assets maintain shared-responsibility mappings and evidence limits | Vendor assurance reviews |
| **PC-REQ-18** | Adding images/hosts/regions/patch rules triggers reassessment | Change-trigger tests |

Bind requirements to **risks, service owners, acceptance criteria, policies, evidence, and live deployments**. Never cite "dashboard has numbers" as proof requirements are satisfied.

## 17. Java 17: Computing Coverage with Denominator and Freshness Controls

This example demonstrates an **asset–patch obligation coverage** calculator. It does not replace endpoint inventories, advisory applicability engines, or scanners, but enforces invariants during aggregation:

- Each asset–patch pair appears at most once per snapshot.
- Out-of-scope items are skipped only when scope comes from a trusted source.
- Verified not-applicable is **excluded only** with fresh evidence.
- Unknown applicability, missing evidence, and stale observations stay in the eligible denominator.
- Only `APPLICABLE + VERIFIED_EFFECTIVE + fresh evidence` enters the numerator.
- Deferred approvals, installed-pending-restart, failed, and rolled-back states **never** count patched.
- Zero eligible denominator ⇒ coverage is **N/A** (`null`), never defaulting to 100%.

### 17.1. Data Model and Calculator

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class PatchCoverageCalculator {

    public enum Applicability {
        APPLICABLE,
        NOT_APPLICABLE_VERIFIED,
        UNKNOWN
    }

    public enum State {
        VERIFIED_EFFECTIVE,
        INSTALLED_NOT_ACTIVE,
        MISSING,
        DEPLOY_FAILED,
        ROLLED_BACK,
        DEFERRED_APPROVED,
        UNKNOWN
    }

    public record Observation(
            String assetId,
            String requirementId,
            boolean inScope,
            Applicability applicability,
            State state,
            Instant observedAt,
            String evidenceRef) {}

    private record Key(String assetId, String requirementId) {}

    public record Report(
            int candidate,
            int notApplicableExcluded,
            int eligible,
            int verifiedEffective,
            int unresolved,
            Double coveragePercent) {}

    public Report calculate(
            List<Observation> observations,
            Clock clock,
            Duration evidenceMaxAge) {

        Objects.requireNonNull(observations);
        Objects.requireNonNull(clock);
        Objects.requireNonNull(evidenceMaxAge);
        if (evidenceMaxAge.isZero() || evidenceMaxAge.isNegative()) {
            throw new IllegalArgumentException("Positive maxAge required");
        }

        Set<Key> seen = new HashSet<>();
        int candidate = 0;
        int excluded = 0;
        int eligible = 0;
        int verified = 0;

        Instant now = clock.instant();
        Instant earliestAllowed = now.minus(evidenceMaxAge);

        for (Observation row : observations) {
            if (row == null || blank(row.assetId())
                    || blank(row.requirementId())
                    || row.applicability() == null
                    || row.state() == null) {
                throw new IllegalArgumentException(
                        "Invalid observation or identity");
            }
            if (!row.inScope()) {
                // In-scope rule must have separate upstream provenance.
                continue;
            }

            Key key = new Key(row.assetId(), row.requirementId());
            if (!seen.add(key)) {
                throw new IllegalArgumentException(
                        "Duplicate asset-patch obligation");
            }

            candidate++;

            boolean fresh = row.observedAt() != null
                    && !row.observedAt().isAfter(now)
                    && !row.observedAt().isBefore(earliestAllowed);
            boolean hasEvidence = !blank(row.evidenceRef());
            boolean trustworthyObservation = fresh && hasEvidence;

            if (row.applicability()
                    == Applicability.NOT_APPLICABLE_VERIFIED
                    && trustworthyObservation) {
                excluded++;
                continue;
            }

            // Unknown applicability or N/A lacking evidence:
            // must not silently vanish from the denominator.
            eligible++;

            if (row.applicability() == Applicability.APPLICABLE
                    && row.state() == State.VERIFIED_EFFECTIVE
                    && trustworthyObservation) {
                verified++;
            }
        }

        int unresolved = eligible - verified;
        Double percentage = eligible == 0
                ? null
                : (100.0 * verified / eligible);

        return new Report(candidate, excluded,
                eligible, verified, unresolved, percentage);
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
~~~

**Limitations of this learning snippet:**
- `evidenceRef` is not cryptographically verified here; production must verify sources, authorization, integrity, and mapping to actual assets/deployments.
- Each observation carries a unique `assetId + requirementId`. When multiple historical observations exist, upstream logic must select a consistent current snapshot and keep history—never cherry-picking the "greenest" run.
- `NOT_APPLICABLE_VERIFIED` needs authoritative backing. Fresh timestamps + `evidenceRef` are **minimum prerequisites**, not full assurance.
- `Duration` is an illustrative rule. Freshness must align with risk/service classes and event-driven invalidation triggers, not absolute age alone.
- Empty inventory input does not prove the true denominator is 0; independent inventory completeness and baseline checks are required.
- This code omits exposure-weighted metrics, SLA histories, or per-segment dashboards, which obey distinct rules and must not be conflated arbitrarily.

### 17.2. JUnit 5: Testing Common Denominator Pitfalls

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class PatchCoverageCalculatorTest {

    private static final Instant NOW =
            Instant.parse("2026-11-28T04:00:00Z");
    private static final Clock CLOCK =
            Clock.fixed(NOW, ZoneOffset.UTC);
    private static final Duration MAX_AGE =
            Duration.ofHours(24);

    private final PatchCoverageCalculator calculator =
            new PatchCoverageCalculator();

    private PatchCoverageCalculator.Observation row(
            String asset, String requirement,
            PatchCoverageCalculator.Applicability applicability,
            PatchCoverageCalculator.State state,
            Instant observedAt, String evidenceRef) {
        return new PatchCoverageCalculator.Observation(
                asset, requirement, true,
                applicability, state, observedAt, evidenceRef);
    }

    @Test
    void excludesOnlyVerifiedNotApplicableAndKeepsUnknown() {
        var a = row("vm-01", "OS-001",
                PatchCoverageCalculator.Applicability.APPLICABLE,
                PatchCoverageCalculator.State.VERIFIED_EFFECTIVE,
                NOW, "EV-01");

        var b = row("vm-02", "OS-001",
                PatchCoverageCalculator.Applicability.APPLICABLE,
                PatchCoverageCalculator.State.INSTALLED_NOT_ACTIVE,
                NOW, "EV-02");

        var c = row("vm-03", "OS-001",
                PatchCoverageCalculator.Applicability.NOT_APPLICABLE_VERIFIED,
                PatchCoverageCalculator.State.UNKNOWN,
                NOW, "NA-EV-03");

        var d = row("vm-04", "OS-001",
                PatchCoverageCalculator.Applicability.UNKNOWN,
                PatchCoverageCalculator.State.UNKNOWN,
                NOW, null);

        var result = calculator.calculate(
                List.of(a, b, c, d), CLOCK, MAX_AGE);

        assertEquals(4, result.candidate());
        assertEquals(1, result.notApplicableExcluded());
        assertEquals(3, result.eligible());
        assertEquals(1, result.verifiedEffective());
        assertEquals(2, result.unresolved());
        assertEquals(100.0 / 3.0,
                result.coveragePercent(), 0.0001);
    }

    @Test
    void staleInstalledStateCannotRemainVerified() {
        var a = row("vm-01", "OS-001",
                PatchCoverageCalculator.Applicability.APPLICABLE,
                PatchCoverageCalculator.State.VERIFIED_EFFECTIVE,
                NOW.minus(Duration.ofDays(5)), "OLD-EVIDENCE");

        var result = calculator.calculate(
                List.of(a), CLOCK, MAX_AGE);

        assertEquals(1, result.eligible());
        assertEquals(0, result.verifiedEffective());
        assertEquals(1, result.unresolved());
    }

    @Test
    void notApplicableWithoutEvidenceStaysInDenominator() {
        var a = row("vm-01", "OS-001",
                PatchCoverageCalculator.Applicability.NOT_APPLICABLE_VERIFIED,
                PatchCoverageCalculator.State.UNKNOWN,
                NOW, null);

        var result = calculator.calculate(
                List.of(a), CLOCK, MAX_AGE);

        assertEquals(1, result.eligible());
        assertEquals(0, result.notApplicableExcluded());
    }

    @Test
    void approvedDeferralIsNotPatched() {
        var a = row("vm-01", "OS-001",
                PatchCoverageCalculator.Applicability.APPLICABLE,
                PatchCoverageCalculator.State.DEFERRED_APPROVED,
                NOW, "EXCEPTION-001");

        var result = calculator.calculate(
                List.of(a), CLOCK, MAX_AGE);

        assertEquals(0, result.verifiedEffective());
        assertEquals(1, result.unresolved());
    }

    @Test
    void duplicateObligationIsRejectedRatherThanDoubleCounted() {
        var a = row("vm-01", "OS-001",
                PatchCoverageCalculator.Applicability.APPLICABLE,
                PatchCoverageCalculator.State.VERIFIED_EFFECTIVE,
                NOW, "EV-01");

        assertThrows(IllegalArgumentException.class, () ->
                calculator.calculate(
                        List.of(a, a), CLOCK, MAX_AGE));
    }

    @Test
    void emptyUniverseDoesNotReportOneHundredPercent() {
        var result = calculator.calculate(
                List.of(), CLOCK, MAX_AGE);

        assertEquals(0, result.eligible());
        assertNull(result.coveragePercent());
    }

    @Test
    void futureTimestampDoesNotQualifyAsEvidence() {
        var a = row("vm-01", "OS-001",
                PatchCoverageCalculator.Applicability.APPLICABLE,
                PatchCoverageCalculator.State.VERIFIED_EFFECTIVE,
                NOW.plusSeconds(3600), "EV-IN-FUTURE");

        var result = calculator.calculate(
                List.of(a), CLOCK, MAX_AGE);

        assertEquals(0, result.verifiedEffective());
    }
}
~~~

These tests illustrate aggregation logic. Real workflows must additionally test **inventory completeness, actual effective patches, supersedence/backport mappings, source outages, rollouts/restarts, conflicting observations, clock skew, rollbacks, and patch cohort rules**.

## 18. Coverage Evidence Register

An auditable metric must retain **both its outputs and its exact calculation definition**.

### 18.1. Sample YAML

Values in `<...>` are placeholders to populate from real systems, not collected evidence.

~~~yaml
assessment_id: PATCH-COVERAGE-2026-EXAMPLE
module: SECURITY_SECURITY_ASSURANCE
topic: Tracking patch coverage
service: reporting-platform
metric:
  id: PATCH-OBLIGATION-COVERAGE
  definition_version: "1.0"
  unit: asset-patch-requirement
  cutoff_at: "<ISO_8601_UTC>"
  cohort_id: "<COHORT_OR_SNAPSHOT_ID>"
  denominator_rule: >
    In-scope candidate obligations excluding only
    independently verified not-applicable obligations.
  numerator_rule: >
    Applicable obligations with current,
    verified-effective runtime evidence.
  zero_denominator_rule: "N/A; do not default to 100 percent"
scope:
  environments: ["production"]
  regions: ["<REGIONS>"]
  asset_types: ["vm", "kubernetes-node", "container", "application"]
  service_owner: "<SERVICE_OWNER>"
  asset_inventory_snapshot_ref: "<CANONICAL_ASSET_INVENTORY>"
  reconciliation_report_ref: "<INVENTORY_JOIN_AND_GAP_REPORT>"
  baseline_ref: "<APPROVED_PATCH_BASELINE_VERSION>"
  advisories_ref: "<PATCH_APPLICABILITY_RULES>"
evidence_policy:
  max_age_ref: "<RISK_BASED_FRESHNESS_POLICY>"
  accepted_sources:
    - "<PATCH_AGENT>"
    - "<SIGNED_BUILD_AND_DEPLOYMENT_RECORD>"
    - "<RUNTIME_PACKAGE_OR_DIGEST_VERIFICATION>"
  source_health_ref: "<AGENT_SCAN_CONNECTIVITY_HEALTH>"
  not_applicable_approval_ref: "<APPLICABILITY_REVIEW_RECORD>"
counts:
  candidate: 132
  verified_not_applicable: 12
  eligible: 120
  verified_effective: 72
  applicable_not_patched: 18
  installed_pending_activation: 10
  failed_or_rolled_back: 8
  unknown_or_stale: 7
  deferred_approved_not_patched: 5
  coverage_percent: 60.0
segments:
  - id: "<CRITICAL_INTERNET_FACING>"
    eligible: "<SEGMENT_DENOMINATOR>"
    verified: "<SEGMENT_NUMERATOR>"
    overdue: "<OVERDUE_COUNT>"
    unknown: "<UNKNOWN_COUNT>"
  - id: "<MANAGED_SERVICE>"
    evidence_level: "<PROVIDER_ASSURANCE_METHOD>"
    limitations: "<VENDOR_EVIDENCE_LIMITATION>"
assurance:
  verification_test_refs:
    - "<INVENTORY_COMPLETENESS_TEST>"
    - "<PENDING_RESTART_NEGATIVE_TEST>"
    - "<DEPLOYED_DIGEST_MATCH_TEST>"
    - "<EXCEPTION_NOT_PATCHED_TEST>"
  actual_deployment_refs: ["<DEPLOYMENT_IDS_AND_DIGESTS>"]
  result: "<PASS_FAIL_INCONCLUSIVE>"
  assessed_at: "<ISO_8601_UTC>"
  reviewer: "<AUTHORIZED_ASSESSOR>"
findings:
  open: ["<PATCH_GAP_FINDING_IDS>"]
  exception_refs: ["<APPROVED_RISK_EXCEPTIONS_IF_ANY>"]
limitations:
  - "<UNSCANNED_OR_UNMANAGED_ASSETS>"
  - "<UNCERTAIN_BACKPORT_OR_APPLICABILITY>"
  - "<UNVERIFIED_VENDOR_SCOPE>"
reassessment_triggers:
  - "New critical advisory or known exploitation"
  - "New asset, image, service, region or baseline"
  - "Rollback, outdated process or unexpected reboot state"
  - "Scanner, inventory, CI or telemetry coverage failure"
  - "Expiry or invalidation of risk exception"
~~~

Figures 132, 12, 120, and 72 here **are merely Section 6 examples**, not real scan results. `assurance.result` does not automatically become PASS at 60%; PASS/FAIL/INCONCLUSIVE must follow **approved acceptance criteria for metric quality/targets and risk-specific hard stops**.

### 18.2. Traceability of a Patch Obligation

~~~text
RISK-PC-01:
  Internet-facing report service uses affected library version
  -> ASSET: report-api deployment and image digest
  -> REQUIREMENT: Upgrade to vendor-fixed version for advisory
  -> OBLIGATION: (report-api@deployment-17, PATCH-REPORT-PARSER)
  -> CONTROL: Dependency update + CI verification + rollout
  -> TEST: dependency graph, actual digest, exploit-path negative test
  -> EVIDENCE: source commit + build ID + image digest + rollout ID
  -> STATE: VERIFIED_EFFECTIVE or another explicit state
  -> COVERAGE: numerator only if actual-state evidence is valid
  -> FINDING: open if old image or worker still affected
  -> REMEDIATION: deploy remaining workload + retest
  -> MONITOR: new image rollout, registry/scan/source health
~~~

### 18.3. What Must High-Quality Evidence Prove?

- **Identity:** exact asset/workload/service and patch requirement.
- **Applicability:** advisory/baseline versions, affected/fixed semantics.
- **Implementation:** patch installed/published, changes/versions/commits/digests.
- **Effectiveness:** actual running kernels/processes/images/fixed behaviors in scope.
- **Timing:** `observedAt`/cutoff, target deadlines, source freshness.
- **Completeness:** inventory and expected populations accurately covered.
- **Consistency:** conflicting scanners/agents reconciled.
- **Governance:** risk owners, exceptions, reviewers, finding histories.
- **Integrity:** evidence storage/transport/retention protected.

Never put raw credentials, tokens, private keys, or customer data into evidence. Use IDs, digests, sanitized logs, and references to approved stores.

## 19. Dashboards That Drive Actionable Decisions

A dashboard must answer **"what should I handle next?"**, not just show headline numbers.

### 19.1. Suggested Structure

| Panel | Metrics | Decision Supported |
| --- | --- | --- |
| Overall coverage | Verified/eligible %, numerator/denominator | Scope-wide trend |
| Critical public exposures | Unpatched/overdue counts | Containment and prioritization |
| Unknown inventory | Unmanaged, stale, incomplete counts | Restoring visibility |
| Patch lifecycle | Missing, scheduled, pending restart, failed, rolled back | Operational actions |
| Exceptions | Active, expiring, expired, rejected | Reassessment/risk escalation |
| Deadlines | Overdue, due soon, fixed late | Remediation scheduling |
| Segment breakdown | Region, service, owner, patch cohort, image type | Pinpointing hotspots |
| Evidence quality | Freshness/source health/conflicts | Measurement confidence |
| Regressions | Rollbacks, new affected assets, baseline drift | Reopening/containment |
| Remediation progress | Deployment waves, retest status | Closing findings |

### 19.2. Never Hide Risk Behind One "Green" Badge

Example:
- Coverage = 99%.
- Critical Internet-facing unpatched = 1.
- Unknown agents = 20.
- Evidence freshness = 78%.

Despite 99% coverage, risk conclusions **cannot automatically be PASS**. Surface limitations and owned issues. That 99% may be untrustworthy if the denominator omits unknown hosts.

### 19.3. Action-Oriented Drill-Downs

Useful questions:
- Which gaps carry the highest risk/impact?
- How many assets need only a reboot?
- Which cluster has the most failed deployments?
- Which workloads still run old image digests?
- Did any new host spawn from a flawed golden image?
- Which sources dropped telemetry, spiking UNKNOWN?
- Which exceptions expire before the next patch rollout?
- Once a patch cohort finishes, how many open findings remain?

## 20. Verification Test Plan for Patch Coverage

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **PC-T01** | Asset/patch verified effective, fresh evidence | Count in numerator |
| **PC-T02** | Installed pending reboot | Eligible; do not count in numerator |
| **PC-T03** | Patch staged/downloaded, not yet active | Do not count in numerator |
| **PC-T04** | Patch deploy FAILED | Do not count in numerator |
| **PC-T05** | Patch rolled back to affected version | Status unpatched; coverage drops |
| **PC-T06** | Not-applicable with fresh evidence | Exclude from eligible; report separately |
| **PC-T07** | Not-applicable lacking evidence | Keep in denominator/UNKNOWN |
| **PC-T08** | Applicability unknown | Keep in denominator; do not count patched |
| **PC-T09** | Agent/scanner offline, stale evidence | Do not auto-count patched |
| **PC-T10** | Evidence has future timestamp | Reject |
| **PC-T11** | Agentless asset still running | Present in inventory/gaps |
| **PC-T12** | CMDB retired while cloud instance running | Reconcile; do not auto-exclude |
| **PC-T13** | Duplicate identity/obligation | Reject/deduplicate with audit |
| **PC-T14** | New asset spawned from old golden image | New unpatched obligation |
| **PC-T15** | Windows superseding KB contains fix | Evaluate vendor state accurately |
| **PC-T16** | Linux distro backported patch | Verify fixed build/advisory; avoid false fail |
| **PC-T17** | Old kernel still running post-package update | Do not count patched if reboot required |
| **PC-T18** | Fixed container image built, pod runs old digest | Do not count production patched |
| **PC-T19** | New CronJob uses vulnerable image | Detect future execution exposure |
| **PC-T20** | Node OS patched, app JAR vulnerable | App obligation stays unpatched |
| **PC-T21** | CI artifact fixed, production rollout incomplete | Only verified replicas/deployments count |
| **PC-T22** | Approved exception, unpatched | Do not count in technical numerator |
| **PC-T23** | Zero assets/obligations in verified scope | Coverage N/A, not 100% |
| **PC-T24** | Inventory population unknown/partial | Assessment INCONCLUSIVE/limitation |
| **PC-T25** | Scan agent PASSES, scanner FAILS on same runtime | Reconciliation finding |
| **PC-T26** | Vendor-managed patch lacks sufficient evidence | Vendor assurance limitation/INCONCLUSIVE |
| **PC-T27** | Snapshot denominator shifts due to autoscale | Report cohorts/absolute counts; no misleading comparisons |
| **PC-T28** | Critical unpatched asset in 99% fleet | Escalate by risk, not overall % |
| **PC-T29** | SLA deadline future, patch undeployed | Unpatched; not auto-overdue |
| **PC-T30** | Patch deploys after deadline | Current coverage rises; historical lateness stays |
| **PC-T31** | Source-health collector down and zero vulns reported | Do not conclude fleet is patched |
| **PC-T32** | Evidence ref mismatches asset/digest | Reject verified effective |
| **PC-T33** | Patch rule/advisory updates applicability | Recalculate affected cohort with versioning |
| **PC-T34** | Verified decommission removes asset from active scope | Document exclusion and retain history |
| **PC-T35** | Exception expires, asset still unpatched | Risk escalation; technical state unchanged |
| **PC-T36** | Effective patch verified in staging, no prod evidence | Do not count production patched |

### Multi-Layer Test Execution

- **Unit:** denominators, numerators, states, freshness, duplicate handling, N/A.
- **Integration:** inventory joins, scanners, patch agents, cloud discovery, advisory rules.
- **System:** actual OS/kernel/app/container runtimes, restarts, and rollbacks.
- **Security negative:** forged evidence, wrong deployments/digests, missing agents, unknown applicability, false exclusions.
- **Operational:** patch rollout waves, maintenance windows, exception reviews, alert escalations.
- **Recovery:** agent/source outages, job retries, rollbacks, source reconciliations, retests.

Do not cause production outages or unauthorized reboots to prove controls. Use test instances, staging/canary, and **read-only** live checks where appropriate; document limitations of unexecuted failure scenarios.

## 21. Operations: From Patch Coverage Gap to Remediation Finding

A dashboard without accountable action does not form an assurance program. Every gap requires **an owner, next action, deadline, and verification plan**.

### 21.1. Triage and Routing

| Gap | Suggested Primary Owner | Required Action |
| --- | --- | --- |
| Asset missing inventory/agent | Platform/Asset owner | Discover, map identity, deploy telemetry |
| Applicability UNKNOWN | Vulnerability/Patch analyst | Cross-check advisories, versions/builds, vendor evidence |
| Patch NOT_PATCHED | Service/Operations owner | Plan rollout, maintenance window, tests |
| INSTALLED_PENDING_RESTART | Operations/SRE | Controlled restart, verify running state |
| DEPLOY_FAILED | Release/Patch engineer | Root cause, safe retry/rollback |
| ROLLED_BACK | Change owner + Security | Assess re-exposure risk, treatment, replan |
| EOL/UNSUPPORTED | System/Business/Risk owner | Migration, isolation, or decommission plan |
| Critical exploited exposure | Security incident/risk escalation | Priority containment and remediation |
| Stale/conflicting evidence | Data/Control owner | Source health, reconcile, verify actual state |
| Expiring approved exception | Risk owner + Remediation owner | Reassess, deploy fix, or revoke |

### 21.2. Practical Workflow

~~~mermaid
flowchart TD
    SNAP["Inventory + patch/advisory snapshot"] --> CALC["Calculate coverage by versioned rules"]
    CALC --> GAP{"Unresolved/unknown/overdue?"}
    GAP -- "No" --> MON["Maintain freshness and drift monitoring"]
    GAP -- "Yes" --> PRI["Risk triage + owner"]
    PRI --> PATH{"Can patch within target?"}
    PATH -- "Yes" --> CHANGE["Patch plan + canary + rollout"]
    PATH -- "No" --> RISK["Mitigation/exception/escalation with evidence"]
    RISK --> CHANGE
    CHANGE --> OBS["Actual-state verification"]
    OBS --> DONE{"Requirement PASS?"}
    DONE -- "No" --> FIND["Finding / root cause / rollback / retest"]
    FIND --> PRI
    DONE -- "Yes" --> CLOSE["Close finding; update numerator with evidence"]
    CLOSE --> MON
    MON --> SNAP
~~~

### 21.3. Findings Never Close Solely on Job Success

A patch remediation finding closes only when:
- Verified target fixed state exists on **actual runtimes**.
- Zero affected instances remain in claim scope, or exceptions are tracked transparently.
- Required restarts/reboots/rollouts finished.
- Scan/advisory mappings and negative tests align.
- Evidence binds source/artifact/deployment, timestamps, and reviewers.
- Risk owners/assessors accept reasonable limitations per policy.

Ticket `Done`, green CI, installer exit code 0, or `Closed` change requests represent only **part** of the evidence.

## 22. Case Study 1 – Java/Spring Boot on Kubernetes

### 22.1. Architecture and Incident

A multi-tenant reporting app includes:
- `report-api` and `export-worker`.
- Java 17/Spring Boot, Maven dependency graph.
- Container registry and Kubernetes across two regions.
- Base image OS and a report-parsing library.
- CI/CD built a new image after upgrading the vulnerable dependency.
- Security scanner says the new image lacks the affected library.
- Region A deployment finished; Region B still has old pods due to an incomplete rollout.
- A CronJob spawns export workers from an old image template.

At evaluation time, a cohort of **20 running `report-api` pods** requires the fixed application image:
- 15 pods run the new digest with deployment/runtime verification.
- 3 pods are restarting/rolling out.
- 2 pods still run the old digest.

Counting **each running pod as one obligation** in this cohort:

~~~text
Eligible running-pod obligations = 20
Verified effective              = 15
Pending rollout/restart         = 3
Old vulnerable digest           = 2

Running-pod image patch coverage = 15 / 20 × 100 = 75%
~~~

**75% is the patch coverage of the 20 defined running-pod obligations**, not "75% of all Kubernetes/application vulnerabilities fixed". The old CronJob template is a **separate obligation to track**; nodes also carry their own kernel baseline. If claims include workloads that could spawn in the future, include CronJobs and corresponding templates/controllers in scope.

### 22.2. Potential Mistakes

- Checking only the CI scan and reporting 100% production patched.
- Checking Deployment desired images without inspecting live pods.
- Inspecting Region A and extrapolating to Region B.
- Forgetting CronJobs/import workers carrying the vulnerable dependency.
- Using mutable tag `stable` instead of image digests.
- Skipping rollback checks after rollout failures.
- Failing to retain evidence of actual runtime `imageID` and timestamps.

### 22.3. Layer-by-Layer Checklist

| Layer | Patch Requirement | Evidence |
| --- | --- | --- |
| Java dependencies | Fixed affected library version; no old copies in packaged artifacts | Maven graph + artifact/SBOM + scans |
| Container base image | Fixed OS/library packages per advisory | Immutable digest + image scans |
| Deployment | Actual running pod digests match approved image | Kubernetes runtime identities/statuses |
| CronJob | Templates cannot spawn vulnerable workloads | CronJob specs + new-job verification |
| Kubernetes nodes | Kernel/OS patches active where applicable | Node OS/running kernels + reboots |
| Worker jobs | Zero long-running workers holding old JARs | Queue worker/process/deployment inventories |
| Rollback policy | Old images cannot auto-restore outside treatment | Rollback negative tests + release approvals |

### 22.4. Remediation Plan

1. Link advisories, release digests, deployments/regions, and source commits to patch obligations.
2. Complete Region B rollout; inspect readiness and running image IDs.
3. Update the CronJob template; trigger a controlled job to verify the image if policy requires.
4. Inspect `export-worker` and dynamically loaded runtime libraries.
5. Re-scan artifacts and runtime inventories; reconcile conflicts.
6. Stop using old image tags/digests as default rollback targets without controlled exceptions.
7. Close findings once claim scope verifies; save a versioned coverage snapshot.
8. Continue monitoring to detect scale-ups from old templates.

### 22.5. Assurance Claim

> Within the scope of running `report-api` pods and inventoried controllers at the time of assessment, every workload marked `VERIFIED_EFFECTIVE` runs the exact approved image digest containing the fixed parser release; observations were gathered from live Kubernetes status and reconciled against CI artifacts and advisory mappings. Incomplete rollouts, CronJobs, and node/kernel obligations are reported separately and excluded from patched counts.

The claim holds only when evidence proves **each scope**. A 75% rate does not signify the whole system PASSES security.

## 23. Case Study 2 – Hybrid VM Fleet with Pending Reboots and EOL

### 23.1. Context

An organization manages 50 VMs in a patch campaign across Windows and Linux with clear owners. Patch platform output:
- 30 VMs verified with effective patched state on runtime.
- 10 VMs installed packages/updates yet still require restarts/reboots.
- 5 VMs suffered deployment failures.
- 3 VMs are offline lacking sufficiently fresh evidence.
- 2 VMs run EOL OSes with no supported patches left.

Assigning one **baseline obligation per VM in the campaign** and keeping EOL in the population needing treatment:

~~~text
Eligible obligations = 50
Verified effective   = 30
Pending activation   = 10
Deploy failed        = 5
Unknown/stale        = 3
Unsupported/EOL      = 2

Coverage             = 30 / 50 × 100 = 60%
~~~

Keeping the 2 EOL hosts in the unresolved population avoids hiding **risk obligations**. If a metric strictly measures "vendor patch applicability" where no patch exists, present EOL under **separate remediation/migration obligations** without distorting patch-specific denominators. Document modeling choices explicitly in the metric definition.

### 23.2. Why Is Reporting "45/50 Installed" Wrong?

A patch platform might add 30 verified + 10 pending + 5 failed attempts as "processed". Yet processed **differs from** patched. And the 3 unknowns and 2 EOLs cannot vanish simply because no patch job ran.

### 23.3. Handling by Group

| Group | Action | Closure Condition |
| --- | --- | --- |
| 30 verified | Maintain evidence freshness and drift checks | Runtime continues meeting baseline |
| 10 pending reboot | Schedule maintenance/restarts; verify running state | Actual fixed state PASSES |
| 5 failed | RCA, retry/alternative mitigation, change review | Deployment + verification |
| 3 unknown | Reconcile CMDB/cloud, restore telemetry, or inspect directly | Fresh evidence/triage |
| 2 EOL | Migrate/replace/decommission/isolate per risk | Evidence of risk treatment and exit plan |

### 23.4. Critical Exposure Must Not Wait for Overall Percentages

Suppose one of the 5 failed VMs handles Internet-facing authentication and carries a critical known exploited vulnerability. Even if fleet coverage climbs after rebooting the 10 pending machines, **critical exposure still demands immediate escalation/containment** per policy.

### 23.5. Reviewing After Inventory Changes

If 4 VMs are genuinely decommissioned and 6 new VMs are created, record:
- Asset/decommission evidence.
- Which patch cohorts the new VMs join.
- Baseline versions and inventory cutoffs.
- Historical percentages for the old cohort vs. new snapshot.
- Never compare percentages across mismatched denominator rules or populations.

## 24. Practical Exercise

### Context

You oversee a microservices and infrastructure platform for a financial system. Data sources:
- CMDB lists 210 assets; cloud API lists 218 running instances.
- Patch platform sees 198 agents; 20 instances lack agents.
- Vulnerability scanner reports several missing fixes, though Linux vendor backports exist.
- Windows update platform shows multiple servers awaiting reboot.
- CI updated a base image, yet two Kubernetes namespaces still run the old image.
- A Java service holds a vulnerable transitive dependency.
- An EOL network appliance lacks fixed firmware.
- Risk owner approved a narrowly scoped exception for one host.
- In one region, scanner source health failed.

### Tasks

1. Sketch asset/patch evidence flow across CMDB, cloud inventory, patch agents, scanners, artifacts/CI, and runtime.
2. Select **measurement units**, baselines, scope, cutoff, and freshness policies for two metrics: fleet OS patch coverage and application-image patch coverage.
3. Reconcile **210 vs. 218 vs. 198**, naming the authoritative source per attribute.
4. Define statuses for pending reboots, Linux backports, stale agents, EOL, exceptions, and image digest mismatches.
5. Build an asset–patch obligations table of at least **15 rows** with identities, applicability, statuses, evidence timestamps, and sources.
6. Compute numerator/denominator/coverage, explicitly detailing how `UNKNOWN` and `NOT_APPLICABLE` are handled.
7. Propose at least **10 test cases** covering aggregation, actual patch effectiveness, source coverage, and rollbacks.
8. Write at least **6 security requirements** tracing back to risks and controls.
9. Design a dashboard displaying coverage %, absolute critical overdue counts, unknown counts, exceptions, freshness, and pending-reboots.
10. Prove that approved exceptions do not inflate the technical numerator.
11. Map remediation paths for the vulnerable Java library and old Kubernetes image.
12. Draft an evidence register matching the YAML template, with versions/cutoffs, patch baselines, actual deployment IDs, and reviewers.
13. Outline handling when one critical Internet-facing asset stays unpatched while overall coverage exceeds 98%.
14. Define review triggers upon adding VMs, swapping images, vendor backport releases, scanner source loss, or rollbacks.
15. Write a scoped assurance claim with limitations, PASS/FAIL/INCONCLUSIVE, and remediation/retesting.

### Solution Hints

| Issue | Approach |
| --- | --- |
| CMDB and cloud diverge | Canonical identity, authoritative source per field, reconcile |
| Missing agents | UNKNOWN/data quality gap; keep in denominator |
| Linux backports | Match distro/vendor fixed builds, not lexical upstream versions |
| Windows pending reboots | Installed does not mean effective |
| Old images | Verify runtime digests, not just CI/build scans |
| Vulnerable Java transitive | Resolved dependency graphs + actual artifacts/deployments |
| EOL appliance | Separate risk treatment/migration/unsupported metrics |
| Approved exception | Technical patched = false; separate risk/compliance views |
| Scanner source down | Zero findings does not mean zero vulnerabilities |
| 98% overall | Independent critical exposure counts and risk escalations |

### Advanced Question

A dashboard reports **100% patch coverage** because all 200 agent-equipped machines returned "Patch installed". Meanwhile, cloud inventory shows 18 agentless instances, 12 Windows machines have not rebooted, and a production Java service still runs an old image digest.

**Can you conclude 100% PATCHED?**

**Guidance:** No. The dashboard reflects only installation outputs across 200 visible agents. It fails to capture full asset inventories, required activations, application artifacts, and deployments. Rebuild the eligible denominator, classify `UNKNOWN` and `PENDING`, verify runtimes, and report coverage by distinct units/scopes. Without adequate inventory completeness, the security assurance claim is **INCONCLUSIVE** even when deployment job dashboards look green.

## 25. Common Misconceptions

| Misconception | Why Wrong? | Good Practice |
| --- | --- | --- |
| "Job success means patched." | Installed, yet inactive or rolled back | Verify runtime |
| "Agent-equipped machines equal the whole fleet." | Unmanaged/unreachable assets omitted | Inventory reconciliation |
| "No scan findings means patched." | Missing sources, rules, scan coverage | Data-quality and actual-state checks |
| "Downloaded patch means effective." | Not installed/restarted | Separate lifecycle states |
| "Patching a host patches all services on it." | App/container deps are independent | Layer-specific obligations |
| "New CI image means production runs it." | Old replicas/regions/CronJobs remain | Actual deployed digests |
| "New kernel package means new running kernel." | Must boot into the kernel | Runtime `uname -r` + vendor rules |
| "Missing Windows KB means certainly vulnerable." | Cumulative updates supersede | Effective servicing/build checks |
| "Lower upstream version on Linux is always vulnerable." | Vendor security backports | Distro advisory mappings |
| "Approved exception means patched." | Risk acceptance ≠ technical state | Separate risk vs. technical views |
| "EOL has no patch, so drop asset." | Risk persists; needs migration | Unsupported/migration tracking |
| "Delete UNKNOWNs to clean the denominator." | Inflates coverage | Retain unresolved and confidence |
| "Denominator 0 means 100%." | Zero eligible ≠ verified | Report N/A or INCONCLUSIVE |
| "High percentage means low risk." | One critical exposure remains dangerous | Segment by risk/absolute gaps |
| "Once patched, forever patched." | Rollbacks/reimaging/drift happen | Invalidate/refresh evidence |
| "Overall % alone suffices." | Hides owners/routes/priorities | Drill-downs and actionable backlogs |
| "Scanner and agent conflict: pick greener source." | Masks failures | Evidence reconciliation |
| "Merge CVE counts with patch counts." | Many-to-many relationship | State exact metric unit |
| "All vendor services auto-patch themselves." | Lack of visibility and shared responsibility | Vendor assurance/evidence limits |
| "On-time SLA equals 100% coverage." | Not-yet-due obligations remain unpatched | Report SLA and coverage separately |
| "Ticket Done means finding closed." | Runtime untested | Actual-state retests |
| "Use `stable` tag like a digest." | Tags are mutable | Pin/verify immutable digests |
| "Fresh timestamp suffices as evidence." | Source/digest mapping may be wrong | Provenance/identity/quality |
| "One snapshot suffices continuously." | Fleets/advisories/exposures change | Monitoring/reassessment triggers |

## 26. Checklist for Patch Coverage Assurance

### Before Calculating

- [ ] Scope, owners, environments/regions, and snapshot cutoff confirmed.
- [ ] Metric unit explicitly stated: asset, obligation, finding, or workload.
- [ ] Canonical asset inventory built from multiple sources with reconciliation report.
- [ ] EOL/unmanaged/offline assets tracked, never silently dropped.
- [ ] Patch baselines, vendor advisories, and applicability rules versioned.
- [ ] Verified not-applicable supported by evidence; unknowns kept visible.
- [ ] Data has freshness policies, source health, and reliable timestamps.
- [ ] Installed/downloaded/assigned never counted effective before meeting criteria.
- [ ] In-scope OSes, middleware, app deps, images, nodes, and workers covered.

### Before Publishing

- [ ] Numerators, denominators, exclusions, and formulas transparent.
- [ ] Zero denominator displays N/A; unknown inventory displays INCONCLUSIVE.
- [ ] Technical coverage, SLA compliance, exceptions, and mitigations separated.
- [ ] Absolute counts of critical/known-exploited/overdue gaps reported.
- [ ] `UNKNOWN`, stale evidence, and scan/source health reported.
- [ ] Conflicting observations and version mappings reconciled.
- [ ] Results drill down by region/owner/criticality.
- [ ] Metric definition/version, baseline, and cutoff disclosed.

### Post-Rollout and During Review

- [ ] Deployments/reboots/rollouts verified on actual runtimes.
- [ ] Old images/replicas/jobs and rollback cases inspected.
- [ ] Risk findings/overdue gaps have owners, deadlines, and treatments.
- [ ] Exceptions have authority, scopes, expiries, and do not inflate numerators.
- [ ] Findings close only after verified remediation and retesting.
- [ ] New assets, new advisories, patch supersedence, rollbacks, and monitoring outages trigger reassessment.
- [ ] Evidence register binds commits/digests/deployments/assets/times/reviewers.
- [ ] Limitations, gaps, false positives/backports, and unchecked sources disclosed.

## Key Takeaways

- **Patch coverage is meaningful only when you know which asset/obligation set is measured**, with transparent baselines, snapshots, numerators, denominators, and source evidence.
- Separate **asset coverage, asset–patch obligation coverage, vulnerability remediation coverage, deployment success, and SLA compliance**; never collapse them into one misleading percentage.
- An obligation enters the **verified patched numerator** only with current evidence that the fix state is **active on the exact runtime**.
- Pending reboots, downloaded, scheduled, failed, rolled back, exceptions, and `UNKNOWN` **never auto-count as patched**.
- **Verified not-applicable** may exit the eligible denominator per rules; unknown/stale/unmanaged items must never be dropped just to polish metrics.
- High coverage never eliminates **a single critical exploited exposure**; analyze by risk segments and absolute overdue counts.
- Java dependencies, container images, Kubernetes deployments, node OSes, firmware, and managed services have **distinct applicability/verification models**.
- Evidence requires identity, sources, observation timestamps, patch/baseline rules, actual artifact/deployment digests, freshness, completeness, reviewers, and limitations.
- Approved exceptions reduce/accept residual risk under authority, **never fixing technical patch coverage**; remediation still needs milestones and retests.
- In **SECURITY_SECURITY_ASSURANCE**, continuously managing **risk → requirements → patch obligations → deployments → verification → evidence → findings → remediation/retesting** is what makes coverage auditable.
