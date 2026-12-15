# Patch Deployment: Releasing Patches Safely, Verifiably, and Recoverably

## 1. What Is Patch Deployment?

**Patch deployment** is the process of taking a fix, security update, or weakness-remediating change from an **approved and selected** state into **operating assets**, then verifying that the patch is actually present, addresses the target risk, and does not degrade other security requirements beyond acceptable levels.

In the **Patch management** chapter of the **SECURITY_SECURITY_ASSURANCE** module, this is more than running a package manager, bumping a dependency version, or clicking "Update". **Security assurance** demands an evidence chain:

**Asset/risk → patch requirement → patch selection → source and compatibility checks → approval → wave-based deployment → measurement/verification → failure handling → evidence retention → reassessment.**

Example: a Java/Spring Boot learning platform receives an advisory for a dependency in `submission-api`. A developer updates the dependency and the pipeline passes. However, if the production cluster still runs an old image digest, or a background worker also bundles the vulnerable library un-updated, **the patch deployment requirement is incomplete**. Conversely, pushing a patch to production could break submissions during an exam; both **unpatched risk** and **change risk** must be managed.

### Learning Objectives

Learners can:

1. Distinguish vulnerability discovery, patch selection, patch installation, patch verification, and finding closure.
2. Plan deployments based on asset criticality, exploitability, exposure, dependencies, and tolerable disruption.
3. Design a workflow covering **preflight → staging → pilot/canary → production waves → verify → close**.
4. Properly apply rolling, blue-green, canary, in-place patching, immutable rebuilds, and emergency changes.
5. Handle patches for operating systems, JDKs, Java/Spring Boot libraries, container images, Kubernetes, databases, cloud-managed services, and devices.
6. Define health gates, rollback/recovery criteria, error monitoring, and security regression tests.
7. Distinguish **patched**, **mitigated**, **not affected**, **exception**, **not verified**, and **failed rollout**.
8. Organize traceability from CVE/finding to running artifacts, tests, evidence, and risk decisions.

> **Principle:** "Patch installed" is not enough. Prove **the exact version/binary/config is deployed on the right assets, the target vulnerability is remediated, functionality and security invariants still meet requirements, and uncovered portions are explicitly recorded**.

## 2. How Does Patch Deployment Differ from Overall Patch Management?

**Patch management** is the end-to-end lifecycle: advisory tracking, inventory, risk assessment, treatment selection, execution, monitoring, and improvement. **Patch deployment** executes the change into real environments alongside verification and incident handling.

| Stage | Question | Output / Evidence |
| --- | --- | --- |
| **Vulnerability discovery** | What vulnerability or defect exists, on which assets? | Advisory/CVE/vendor notice, scanner result, incident signal. |
| **Applicability assessment** | Is the current build/runtime actually affected? | Asset inventory, dependency graph, affected range, configuration analysis. |
| **Risk prioritization** | When must it be addressed and what disruption is tolerable? | Risk decision, business criticality, exploit evidence, deadlines. |
| **Patch selection** | Which fix is trustworthy and compatible? | Vendor release notes, hashes/signatures, prerequisites, test plans. |
| **Deployment planning** | Where, in what order, and by which mechanism to deploy? | Change record, waves, owners, rollback plan. |
| **Patch execution** | How was the patch installed/rebuilt/released? | Run logs, package/image digests, deployment audits. |
| **Verification** | Is the right patch active, and is the old flaw gone? | Effective version, retests, health/security checks, runtime inventory. |
| **Closure and monitoring** | How can findings close and regressions be monitored? | Assessor decision, evidence, residual risk, follow-up. |

Patch deployment **does not replace** secure architecture, access control, backups, incident response, vulnerability management, or configuration management. It is a change activity that reduces risk while also creating new risks if executed poorly.

## 3. Common Types of Patches

| Type | Example | Deployment Risks to Evaluate |
| --- | --- | --- |
| **Operating system/kernel** | Kernel and system libraries. | Reboots, driver compatibility, node drains, service downtime. |
| **Runtime/JDK** | Java security updates, TLS providers, certificate stores. | JVM flags, TLS handshakes, GC, bytecode compatibility. |
| **Application framework** | Spring Boot/Spring Security patch releases. | Dependency alignment, API behavior, authorization defaults. |
| **Application dependency** | JSON/XML parsers, HTTP clients, logging libraries. | Transitive deps, breaking behavior, supply-chain integrity. |
| **Container base image** | Rebuilt OS/JRE layers. | New digests, OS CVEs, startup/user permissions, runtime configs. |
| **Database engine** | PostgreSQL minor updates, managed DB maintenance. | Failover, extensions, replication, schema/data consistency. |
| **Middleware** | Redis, Kafka, ingress controllers, API gateways. | Protocol compatibility, cluster quorum, backlogs, routing. |
| **Cloud-managed service** | Provider maintenance/engine upgrades. | Maintenance windows, backup/recovery, shared responsibility. |
| **Infrastructure/firmware** | BIOS/BMC, firewalls/routers, hypervisors. | Downtime, hardware prerequisites, out-of-band recovery. |
| **Configuration mitigation** | Disabling vulnerable features, tightening ACL/WAF rules. | Mitigations do not necessarily patch code; risk of false positives. |
| **Client/software update** | Mobile apps, desktop agents, browser extensions. | Update trust chains, staged rollouts, rollback feasibility. |

Distinguish **security patches**, **feature upgrades**, **hotfixes**, **emergency workarounds**, and **major migrations**. A security patch can simultaneously alter behavior, schemas, or dependency graphs; never assume "patch/minor version = no testing needed".

## 4. Assurance Objectives for a Patch Deployment

A rollout may conclude compliant only after checking at least these objectives:

| Objective | Verification Question |
| --- | --- |
| **Correct target** | Were all affected instances, regions, tenants, background workers, and releases identified? |
| **Authentic patch** | Did the patch come from an approved source with verified hashes/signatures/provenance and vendor metadata? |
| **Correct version** | Do running assets actually execute the patched package/JDK/image/firmware/config? |
| **Risk reduction** | Was the vulnerable condition remediated or the mitigation verified active within approved scope? |
| **Integrity** | Were data integrity, permissions, and business invariants preserved? |
| **Availability** | Were SLO/RTO/RPO, health, capacity, and business deadlines protected? |
| **Reversibility/recoverability** | On failure, is there a feasible rollback or recovery path, rehearsed where appropriate? |
| **Traceability** | Can advisory/finding ↔ change ↔ artifact ↔ deployment ↔ test ↔ decision be linked? |
| **Timeliness** | Did the change meet risk deadlines or receive valid treatment/exceptions? |
| **Continuous evidence** | Does monitoring catch post-deployment regressions, outdated nodes, and patch drift? |

**Never use a scanner result of "0 Critical" as proof for all objectives.** Scanners have blind spots; combine deployment inventories, behavioral tests, runtime attestations, logs, and independent reviews.

## 5. From Advisory/Finding to Affected Asset List

A patch typically applies across **multiple places**, not just a single repository. For instance, the same JDK or parser library may live in APIs, workers, DR images, periodic jobs, and build toolchains.

### Inventory Sources to Reconcile

1. **CMDB/asset register:** systems, business owners, environments, and data classifications.
2. **Software inventory/SBOM:** direct/transitive dependencies, JDKs, OS packages, base images.
3. **Container registry:** built image digests, release artifacts, and references.
4. **Orchestrator/runtime:** pods/nodes, image IDs, sidecars, Jobs/CronJobs, clusters/regions.
5. **Host/package inventory:** OS versions, installed package releases, restart states.
6. **Cloud control plane:** managed databases, load balancers, managed clusters, network appliances.
7. **Vendor/third-party register:** managed components not self-updated by internal teams.
8. **Backup/DR environments:** images, VM templates, restore snapshots, and cold-standby artifacts.
9. **CI/CD:** plugins, build runners, JDK toolchains, and build-time-only dependencies.

### Illustrative Asset Record

| Field | Example Value |
| --- | --- |
| Asset ID | `lms-prod-submission-api-r1` |
| Owner | Submission service owner |
| Environment/region | Production / region R1 |
| Data class | Confidential – submissions |
| Software | Spring Boot app, JDK, OS base |
| Before version | Image digest `D_old`, JDK build `J_old` |
| Vulnerability linkage | Advisory `ADV-EXAMPLE`; component `pkg:maven/...` |
| Exposure | Internet-facing API, authenticated upload path |
| Target | Selected and approved fixed release/build |
| Recovery | Previous immutable digest + DB recovery plan |
| Rollout ring | Pilot → low-risk production → peak-sensitive services |
| Verification | Image digest + dependency scan + targeted API test |

**Never build a "patched" list from deployment YAML counts alone.** Verify physical/live assets, running state, and access paths. Temporarily offline assets also require catch-up update plans upon reconnection.

## 6. Pre-Rollout Risk Assessment: Beyond CVSS

**Patch priority** depends on both vulnerability risk and change deployment risk.

| Signal | Purpose | Limitation |
| --- | --- | --- |
| **CVE/advisory** | Identifies issue and affected versions. | Does not prove your running version is affected. |
| **CVSS** | Severity based on scoring-version vulnerability traits. | Does not replace business/asset risk. |
| **EPSS** | Model/window-based exploitation likelihood signal. | Guarantees neither exploitation nor safety. |
| **KEV/exploitation intelligence** | Evidence of known exploitation per source. | Absence from catalog does not equal safety. |
| **Exploit prerequisites** | Attack vector, privileges, interaction, reachability. | Must map to actual architecture. |
| **Data/system criticality** | Confidentiality, integrity, availability, privacy impact. | Data labels alone do not capture blast radius. |
| **Exposure** | Internet-facing, tenant-reachable, privileged CI, internal-only. | Network controls can shift over time. |
| **Patch complexity** | Reboots, schema changes, dependency compatibility, rollback. | Not an excuse to defer indefinitely. |
| **Service timing** | Exams, submission deadlines, maintenance windows. | Peak-time risk differs from normal schedules. |
| **Compensating controls** | Segmentation, disabling features, temporary access limits. | Must test effectiveness and enforce expiries. |

### Balancing Two Risks

- **Risk of not patching:** attacker exploits flaw, data loss, outage, privilege escalation.
- **Risk of patching:** service incompatibility, downtime, data corruption, TLS breakage, load balancer failures, infeasible rollback.

This is **not** an excuse to delay patching merely to protect uptime KPIs. Business/security owners must decide by risk, maintaining emergency paths for active exploitation and continuity safeguards for tricky rollouts.

## 7. Selecting and Verifying Patches Before Use

A file downloaded from the Internet is not automatically a valid vendor patch. The **patch supply chain** itself requires protection.

### Source and Metadata Checks

- Vendor/product identifier, release notes, advisory, fixed-version range.
- Official/approved source, repository policy, publisher/signing identity.
- Hashes/signatures where available, artifact digests, provenance/build metadata per profile.
- Prerequisites, supported upgrade paths, compatibility matrices, and EOL/support status.
- Pulled-in dependencies, changed configs/defaults, and breaking changes.
- For distro packages/backports: verify **vendor security advisory, package release, and changelog**, not just upstream version strings.
- Scan patch artifacts per risk and production applicability.
- Retain source references so decisions are reconstructible during audits/incidents.

### Do Not Mechanically Trust "Higher Version"

A distro may backport a security fix into a package version still looking "old" upstream; conversely, a newer version outside supported vendor builds or a wrong artifact offers no fix guarantee. Verify the **effective patched build**, not just lexicographic version strings.

### Avoid Uncontrolled Update Sources

Never pipe scripts from arbitrary URLs into shells or run production updates with broad admin credentials. Package managers/registries, trust roots, update metadata, and internal mirrors belong under an **approved source policy**. Signing an artifact does not prove it is bug-free; functional and security tests remain mandatory.

## 8. Change Records and Authorization to Deploy

Never deploy merely because a scanner auto-created a ticket. A useful change record captures:

| Field | Required Content |
| --- | --- |
| Change ID | Unique identifier linking vulnerability finding and release. |
| Reason/risk | Advisory/CVE, affected assets, exposure, and urgency. |
| Source/target | Version/package/image digest before and expected after. |
| Scope | Services, nodes, clusters, regions, user cohorts, DR/backup. |
| Deployment method | In-place, rolling, blue-green, canary, immutable rebuild, vendor-driven. |
| Approval | Service owner, operations, security/risk, emergency authority if needed. |
| Window/communications | Start/end times, blackout periods, stakeholder/on-call notices. |
| Preconditions | Backup/restore, capacity, trusted patch, baseline health, compatibility. |
| Execution plan | Waves, command/workflow references, permissions, checkpoints. |
| Verification | Security tests, functional smoke, SLO/SLI, runtime version checks. |
| Stop/rollback | Triggers, decision owners, previous artifacts, rollback caveats. |
| Evidence | Run IDs, timestamps, logs, scans, digests, deployment states, testers. |
| Exception/residual risk | Coverage gaps, deferred assets, expiries, risk decisions. |

**Maintenance window approval does not substitute for security approval** and does not prove the patch works. Emergency changes may streamline certain approvals per policy, yet still require auditability, ownership, and verification.

## 9. Patch Deployment Strategies

| Strategy | Description | Pros | Risks / Checks Needed |
| --- | --- | --- | --- |
| **In-place patch** | Modifies packages/configs on existing instances. | Suits hosts/appliances needing direct maintenance. | Config drift, restart state, hard rollback, mixed versions. |
| **Immutable rebuild/redeploy** | Builds new image/VM from source, replaces old workload. | Strong digest traceability; cuts drift with trusted pipelines. | Migration/state handling, image provenance. |
| **Rolling update** | Replaces groups of instances while maintaining capacity. | Minimizes outage if health/routing hold. | Mixed versions, DB compatibility, shared-dependency outages. |
| **Canary** | Routes small traffic slice to patch before expanding. | Bounds blast radius of observable regressions. | Low traffic masks peak bugs; needs right cohorts/metrics. |
| **Blue-green** | Stands up new-version environment, switches routing. | Enables fast traffic switching/rollback. | Data/schema/state and cost; DB migrations may not reverse. |
| **Ring deployment** | Pilot → low-risk → critical cohorts sequentially. | Learns from earlier cohorts before expanding. | Cannot rely on averages; rings must represent risk. |
| **A/B traffic** | Splits traffic between variants to evaluate. | Good for quality/behavior metrics under conditions. | Never run unethical experiments or leak PII; never delay urgent fixes. |
| **Managed maintenance** | Provider executes upgrades within windows. | Reduces direct operator toil. | Provider reliance, failover, contract/notice, customer verification. |

### Choosing a Strategy by Asset Class

- **Stateless Spring Boot API:** typically suits immutable images + rolling/canary.
- **Stateful database:** check replication/quorum, schemas, backups, and recovery; never roll blindly like stateless pods.
- **Kubernetes workers:** check active jobs, queue checkpoints, idempotency, and graceful termination.
- **Server OS:** typically requires coordinated maintenance/reboots or grouped node replacement; avoid restarting whole clusters.
- **Firmware/network gear:** vendor upgrade paths, redundant paths, out-of-band recovery, and human approvals.

Deployment strategy is a **risk/architecture decision**, not a menu option picked mechanically.

## 10. Designing Rollout Rings and Blast Radius

Rollout waves must bound scope enough to observe failures before expanding, without treating fixed percentages as mandatory dogma.

| Example Ring | Target | Criteria to Advance |
| --- | --- | --- |
| **0 – Lab/CI** | Synthetic assets and build artifacts. | Patch origin/integrity, unit/regression/security tests pass. |
| **1 – Staging** | Production-like environment, test data. | API integration, migrations, degraded-mode tests. |
| **2 – Pilot** | Small user/workload cohort with rollback support. | Runtime patch detection, error/latency/security alerts in window. |
| **3 – Production wave A** | Subset of traffic or one fault domain with spare capacity. | Health gates, user-journey SLIs, no data corruption/regressions. |
| **4 – Production wave B** | Remainder, by fault domains. | Business acceptance, SLOs, controlled patch coverage increase. |
| **5 – DR/long-tail** | Standby, offline endpoints, image templates, workers. | Recovery environment patched; inventory/exceptions reconciled. |

### Examples Are Not Mandates

Percentages like **1% → 5% → 25% → 100%** suit high-traffic systems, yet serve **solely as examples**. A three-replica service, a critical tenant, or an HA hardware pair requires different rings. User counts, durations, request volumes, and metric sensitivity must be sufficient to expose the patch's failure modes.

### Fault-Domain Awareness

Never patch all serving AZs/replicas simultaneously. Evaluate:

- Remaining group capacity when losing one group.
- Quorum/leader requirements, replication lag, draining connections.
- Actual node/pod placement, not just replica count.
- Shared control plane, database, KMS, DNS, certificate, and registry dependencies.
- Rollout stop mechanisms when a key observable health signal breaks.

## 11. Preflight: Readiness Checks Before Touching Production

### 11.1. Technical Conditions

1. **Asset scope** reconciled: production, DR, workers, regions, sidecars.
2. **Fix applicability** clear by version/build/firmware/advisory; target version on supported path.
3. **Trusted artifacts** ready with source, digest, and signature/provenance per policy.
4. **Baseline health** recorded: errors, latency, queues, CPU/memory, DB connections, alert noise.
5. **Dependency compatibility:** API schemas, database protocols, plugins, certs, Java APIs, TLS.
6. **Data safety:** backups/PITR, recovery keys, restore access, and integrity checked as needed.
7. **Capacity headroom:** enough capacity during temporary node/instance removal.
8. **Rollback/recovery plan:** prior versions/digests, reversal steps, when rollback is infeasible.
9. **Monitoring:** probes, synthetic transactions, alerting, deploy markers, log correlation.
10. **Security baseline:** authn/authz, crypto controls, auditing, network policies identified for regression checks.
11. **Change permissions:** least privilege, break-glass procedures, audit logs.
12. **Communications:** on-call, business approvers, expected impact, user support.

### 11.2. Easily Overlooked Points

**A green backup job does not prove restorability.** Especially during database patches or data mutations, evaluate restore consistency and key/IAM dependencies. Immutable code-only app rollouts have different backup preflights than DB migrations, yet data contracts must never be ignored.

**Rollback is not always an "undo" button.** Column-dropping migrations, bootloader-altering firmware updates, or key-rotating patches can render old versions inoperable. Establish **forward-fix/restore/roll-forward plans** and explicit stop conditions.

## 12. Defining Pre-Deployment Tests

| Test Category | Scenario | What Must Be Proven |
| --- | --- | --- |
| **Functional regression** | Login, view grades, submit work, grade, send notices. | Core user journeys adhere to contracts. |
| **Security regression** | Wrong role/tenant, invalid token, relevant CSRF/SSRF/SQLi paths, TLS. | Patch introduces no new bypasses. |
| **Targeted vulnerability retest** | Conditions/endpoints/libraries described in advisory. | Target flaw gone or mitigation effective. |
| **Configuration test** | Ciphers, headers, JVM properties, IAM, DB ACLs, feature flags. | Baseline preserved without config drift. |
| **Dependency compatibility** | JDK, Spring APIs, drivers, databases, other clients. | No breaks across the deployment matrix. |
| **Performance/load** | Peak submissions, retries, connection pools, heap/GC. | Latency/capacity within approved bounds. |
| **HA/failover** | Pod/node/AZ loss, DB connection drops during updates. | Within chosen RTO/RPO/fault model. |
| **Rollback/recovery** | Patch failure, partial deployment, old/new coexistence. | Safe recovery, data integrity, authorization hold. |
| **Observability** | Probes and collectors still operate post-patch. | Never mark PASS when monitoring drops data. |
| **Business acceptance** | Exam-specific workflows, deadlines, batches. | Patch meets user/operational constraints. |

An all-green automated test suite **does not substitute for verifying production configs and artifact versions**. Tie test plans to the patch's failure modes, not just a static checklist.

## 13. Deploying Patches for Java/Spring Boot

Java applications span multiple update layers: app code/framework, transitive libraries, JDK, OS/containers, and runtime configs. Patching one layer alone can leave vulnerabilities in another.

### Example Build Chain

```mermaid
flowchart LR
    SRC["Approved source commit"] --> DEP["Resolved Maven/Gradle dependencies"]
    JDK["Approved JDK/toolchain"] --> BUILD["Trusted CI build"]
    DEP --> BUILD
    BUILD --> JAR["JAR artifact + tests"]
    BASE["Approved patched base image"] --> IMG["Immutable container image"]
    JAR --> IMG
    IMG --> SCAN["SCA/image scan + SBOM + provenance"]
    SCAN --> GATE["Policy/release approval"]
    GATE --> PROD["Production workload by digest"]
    PROD --> RETEST["Runtime verification + security retest"]
```

### Fixing Dependencies Does Not Stop at `pom.xml`

- Check **parent/BOM/`dependencyManagement`, Gradle constraints, and transitive graphs**.
- Locate identical library versions across other services, workers, build plugins, and images.
- Identify vendor-supported fixed versions; never invent patch versions.
- Upgrade dependency; run unit/integration/security/regression tests.
- Rebuild JAR/container via trusted pipeline; update SBOM, SCA, and provenance.
- Deploy **new image digest**; inspect running image IDs and effective component versions.
- Retest vulnerability behavior in authorized environments.
- Do not close production findings if any workload still runs an old image.

### Spring Security Considerations

A security patch can alter default behavior for request matchers, CSRF, CORS, cookie flags, filter chains, JWT validation, or authorization. Beyond compilation tests, run a **negative authorization matrix**: Student A cannot view Student B's grades; Tenant X teachers cannot edit Tenant Y data; expired/invalid tokens are rejected. Meeting availability goals by stripping security checks **fails assurance**.

## 14. Maven/Gradle: Illustrating Traceable Updates

### 14.1. Java Dependency Patch

A Gradle build may use a version catalog or BOM to align related versions:

```kotlin
// build.gradle.kts excerpt — illustrative only
plugins {
    java
    id("org.springframework.boot") version "APPROVED_BOOT_VERSION"
}

dependencies {
    implementation(platform(
        "org.springframework.boot:spring-boot-dependencies:APPROVED_BOOT_VERSION"
    ))
    implementation("org.springframework.boot:spring-boot-starter-web")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

**Note:** This is an illustrative structure, and `APPROVED_BOOT_VERSION` is a placeholder; plugin/BOM usage varies by project, and a separate `platform` declaration may be unnecessary when the plugin or version rules already govern versions. Never copy snippets into production and treat them as patches. **Fixed versions must be verified against advisories and official docs**, checking version constraints and transitive overrides.

### 14.2. Investigation Helper Commands

Read-only build-state commands in authorized environments:

```bash
# Examples for an authorized local/build environment, not production commands.
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency example-library --configuration runtimeClasspath

# Maven resolved dependency tree, when Maven is the project's build system:
mvn dependency:tree
```

Purpose: inspect dependency paths and **resolved** versions. They do not replace SCA/image scanning, runtime verification, or vendor patch validation. Before running, confirm build scripts/plugins cannot execute untrusted code with CI privileges; use trusted environments and omit unnecessary production secrets.

### 14.3. Patch Verification Record

```yaml
patch_deployment:
  change_id: "CHG-EXAMPLE-2026-007"
  advisory_ref: "ADV-EXAMPLE"
  asset: "submission-api"
  source_revision: "APPROVED_COMMIT"
  before_image_digest: "sha256:OLD_DIGEST_PLACEHOLDER"
  target_image_digest: "sha256:NEW_DIGEST_PLACEHOLDER"
  affected_component: "example-library"
  target_component_version: "REVIEWED_FIXED_VERSION"
  sbom_ref: "SBOM_FOR_NEW_DIGEST"
  scan_ref: "SCA_AND_IMAGE_SCAN_NEW_DIGEST"
  rollout:
    strategy: "canary-then-rolling"
    environment: "production"
    ring: "pilot"
  checks:
    - "target_digest_running"
    - "targeted_vulnerability_retest"
    - "authn_authz_negative_regression"
    - "business_journey_success"
  decision: "PENDING_VERIFICATION"
```

This is an **internal evidence record template**, not a standard Spring/Kubernetes/Gradle schema. Digests and versions are placeholders. A status field in YAML is useful only when verified against **actual facts/evidence**.

## 15. Container Patching: Replace Images, Do Not Patch Running Containers

In container architectures, the most traceable patching method is **building a new image from approved source and base images, scanning, signing/attesting per policy, and deploying by digest**. Manually updating packages inside running containers causes drift and loses reproducibility upon restart.

### Sample Workflow

1. Identify running image digests and vulnerable layers: JRE, OS, Java packages, native libraries.
2. Select an updated base image verified for source, version, and vulnerability posture.
3. Rebuild final image via trusted CI with managed dependency graphs.
4. Scan app/OS components of the final digest; generate SBOM and provenance/signed metadata per policy.
5. Run application and container startup/security tests; check users, filesystems, capabilities, and certificates.
6. Promote the exact same digest across staging/canary/production; never use mutable `latest` tags as evidence.
7. Verify runtime image IDs/digests across all clusters/namespaces and Jobs/CronJobs.
8. Update recovery/DR image templates and artifact retention so old builds are not redeployed.
9. Retest the vulnerability and update scoped finding states.

### Conceptual Dockerfile Example

```dockerfile
# Replace placeholders with approved, verifiable actual image digests.
FROM registry.example.org/java-runtime@sha256:REPLACE_WITH_64_HEX_DIGEST

WORKDIR /app
COPY app.jar /app/app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Unrunnable with placeholder digests.** `USER 10001` is merely an illustrative control; verify file ownership, ports, rootless compatibility, memory/GC behavior, trust stores, health probes, and runtime policies. Pinning a base image does not remove the need for regular updates; patches require **newly reviewed digests**.

## 16. Kubernetes Rolling Updates: Configuration and Limitations

A Kubernetes deployment patch may use rolling updates bounding unavailable and surge pods.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: submission-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  selector:
    matchLabels:
      app: submission-api
  template:
    metadata:
      labels:
        app: submission-api
    spec:
      containers:
        - name: submission-api
          image: registry.example.org/lms/submission-api@sha256:REPLACE_WITH_64_HEX_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
```

**Incomplete example:** this manifest omits required controls such as resource requests/limits, startup probes, `securityContext`, `serviceAccount`, topology spread, PDBs, termination grace periods, and env/secrets; readiness/liveness paths must actually exist and match the Spring Boot version. Placeholder digests are invalid identifiers. **Four replicas do not automatically imply multi-AZ placement** or adequate capacity after losing a failure domain.

### Questions to Verify the Rollout

- Does `maxUnavailable=1` fit peak load, PDBs, and actually Ready pods?
- Does readiness reflect ability to serve valid requests, not just process uptime?
- Does liveness avoid restart loops when databases/IdP/KMS hiccup temporarily?
- Can old/new versions read/write the DB concurrently without breaking compatibility?
- Were queue workers, in-flight submissions, long-running jobs, and graceful shutdowns checked?
- Does the scheduler have placement/capacity headroom and patched node images?
- Do admission verifiers block images lacking provenance/policy compliance?
- Post-rollout, do running digests match the approved patch artifact across every replica?

### Illustrative Observation Commands

```bash
# Authorized operator, correct kube-context/namespace required:
kubectl -n lms-prod rollout status deployment/submission-api
kubectl -n lms-prod get pods -l app=submission-api -o wide
kubectl -n lms-prod get deployment submission-api -o yaml
```

These are **observational commands**. Completing `rollout status` proves only that the controller sees Kubernetes rollout conditions satisfied—it **does not prove the vulnerability is fixed** or that business SLOs/authorization hold. Runtime digests, dependency versions, and negative tests are still required.

## 17. Canary Rollouts and Health Gates

Canaries expose a small workload or traffic slice to the patch to measure errors before expanding. Sound design requires **pre-change baselines, explicit traffic splits, and measurable stop criteria**.

| Canary Signal | Meaning | Notes |
| --- | --- | --- |
| **Request success/5xx/timeouts** | Did service errors rise post-patch? | Segment by version/route/tenant; low traffic weakens signal. |
| **p95/p99 latency** | Tail performance regressions. | Check sample size and timing; never averages alone. |
| **Business success SLI** | Do submissions/logins/grading actually succeed? | HTTP 200 may not equal durable DB commits. |
| **Crashes/OOMs/restarts** | Does the patch cause runtime failures? | Shared dependency outages can fail both control and canary. |
| **DB/queue/cache saturation** | Does the patch amplify load or retries? | Watch connection pools, queue age, worker backlogs. |
| **Security negative tests** | Did the patch accidentally drop authz/crypto checks? | Beyond health probes or vulnerability scans. |
| **Patch-level evidence** | Does the canary actually run the right version/digest? | Inspect runtime, not just Git commits. |
| **Telemetry integrity** | Are metrics/alerts still firing? | Missing data must never count as "zero errors". |

### Illustrative Gate Example (Not a Default Threshold)

> "Once `grade-service` canary rollout reaches the business-owner-approved request volume and observation window, expand only if zero security invariant failures occurred, error/latency metrics stay within control-group limits, target digest is verified, and targeted vulnerability retests passed on the new build."

Never apply a blanket "10 minutes with no errors" across all services: hourly batches, daily exams, or low-traffic paths need tailored **observation windows and test workloads**. Gates must decide **continue, pause, abort/rollback, or extend observation**; missing data should typically **hold**, not auto-promote.

## 18. Blue-Green, Feature Flags, and Schema Compatibility

**Blue-green** provisions a patched environment B alongside running A. After checks, routing shifts partially or wholly to B. This reduces cutover time, yet **does not automatically guarantee data rollback**.

### Cases Requiring Custom Design

- Green code needs new DB columns that Blue cannot handle.
- Token/session formats change, logging out active Blue users upon cutover.
- Both versions consume the same queue with incompatible message semantics.
- Cache keys or object serialization formats diverge between versions.
- Green uses KMS keys, certificates, or configs incompatible with Blue.
- Green writes data in new formats unreadable if traffic reverts to Blue.

### Expand–Migrate–Contract

A common pattern for safe schema evolution:

1. **Expand:** add structures compatible with both old/new apps without deleting old data.
2. **Deploy compatibility:** old and new app versions operate concurrently.
3. **Migrate/backfill:** migrate data with idempotency, integrity checks, and progress metrics.
4. **Contract:** drop old columns/fields only after all consumers are compatible and approved.

**Never apply this formula mechanically.** For irreversible migrations, prepare backup/recovery and forward-fix plans. A feature flag hiding UI **does not patch vulnerable dependencies** if code remains running or reachable via other routes; verify threat applicability.

## 19. Patching Linux/Windows and Server Operating Systems

OS/host patches may require **reboots**, service restarts, kernel module reloads, or host replacements. Never mark complete solely because "package manager reported success".

### Linux: Controlled Cycle

1. Identify distro/release, package manager, repositories, and source trust.
2. Review security advisories, package/backport versions, and kernel restart requirements.
3. Choose host rings or build **patched golden images**; avoid manual edits on immutable worker nodes.
4. Drain workloads/traffic per HA/quorum/capacity plans for serving hosts.
5. Install patches via change workflow; inspect package manager error logs.
6. Restart/reboot as required per vendor guidance; never skip after "install finished".
7. Verify the **running kernel/libraries/services** execute patched bits, not merely downloaded packages.
8. Check network connectivity, TLS, app health, disk/CPU, runtime services, and vulnerability retests.
9. Update host inventories, images/templates, unpatched cluster nodes, and tickets/evidence.

### Illustrative Read-Only Commands (Ubuntu/Debian-based)

```bash
# Observational examples only; use under authorized host access.
uname -r
dpkg-query -W 'openssl*' 'linux-image*'
apt list --upgradable
```

These commands show installed packages/kernels/versions and available repo updates; they **do not independently prove compliance with a vendor advisory**. `uname -r` reveals the running kernel, useful when a new package is installed pending reboot. Read vendor changelogs and package releases. On RPM-based distributions, use corresponding tooling rather than Debian syntax.

### Windows: Update Services and Restart Checks

On Windows, patch management programs may use approved tools such as **Windows Update for Business, Intune, WSUS, or endpoint management suites** (per organization/support). Verify:

- Effective OS builds and applied update identifiers/KBs.
- Update rings/maintenance windows and pending reboot states.
- Whether Group Policy/MDM or permissions cause devices to skip patches.
- Application compatibility and post-restart service/agent behavior.
- Offline/remote endpoints, intermittently connected devices, exceptions, and reporting freshness.
- On failure, error codes, KB applicability, and vendor-guided rollback/recovery.

**KB installed** does not guarantee every component is patched: verify applicability, supersedence, and effective build/state.

## 20. Patching Databases, Middleware, and Stateful Components

Never roll out databases like stateless HTTP services. Patching stateful components must prioritize **data integrity, replication, quorum, failover, and recovery**.

### Scenario Matrix

| Component | Failure Mode During Patch | Control / Verification |
| --- | --- | --- |
| **PostgreSQL/database** | Connection drops, replication incompatibility, extension mismatches, failover lag. | Vendor replica/primary ordering, backups/PITR, reconciliation. |
| **Redis/cache** | Cache loss, persistence incompatibility, cluster failover, lock semantics. | App behavior checks, cache warm-up, distributed lock tests. |
| **Kafka/message broker** | Rolling broker imbalance, protocol version mismatch, rebalance storms. | Quorum/ISR policies, client compatibility, lag and replay tests. |
| **Ingress/load balancer** | Routing outages, TLS cert/cipher differences, session stickiness. | Handshake tests, endpoint SLIs, traffic replay/canary. |
| **Identity provider** | Session/token validation breaks, key rotation issues. | Login/MFA/JWT/role negative tests, expiry/rollback. |
| **KMS/secret manager** | App fails to fetch keys; encrypt/decrypt breaks. | Key permissions, scoped access, no plaintext fallback, recovery. |
| **Object storage client/service** | Multipart upload changes, consistency assumptions. | Submission receipts/durability, checksum/retry tests. |

### Invariants to Preserve

- Never acknowledge "submission succeeded" before data reaches its durable commit contract.
- Never spawn duplicate jobs or overwrite grades incorrectly when workers retry post-patch.
- Never widen data read/write privileges due to altered service accounts/roles.
- Never lose ability to decrypt/verify historical data when keys/crypto providers change.
- Never trigger split-brain or lose acknowledged writes beyond approved RPO.

**A database patch can succeed operationally while violating RPO/RTO or data integrity.** Retain evidence of post-patch data and operational state.

## 21. Cloud-Managed Services, Firmware, and Third-Party Patching

Internal teams do not directly install every patch. Cloud providers or vendors may maintain managed databases, hypervisors, serverless runtimes, or CDNs. Still, **shared responsibility** demands evidence.

| Scenario | What Provider May Do | What Customer/Org Must Still Do |
| --- | --- | --- |
| Managed database engine patch | Release/deploy engine versions per offering. | Select maintenance windows if supported, test clients/replication, verify backups/restores and actual versions. |
| Cloud VM host/hypervisor maintenance | Maintain physical infrastructure. | Manage guest OS patches, workload resilience, and failover. |
| Managed Kubernetes control plane | Upgrade service/control plane versions. | Manage node pools, add-ons, workload compatibility, policies, and runtime verification per contract. |
| Serverless managed runtime | Maintain runtime families or auto-apply security updates per profile. | Verify supported runtimes, app deps, deployments, compatibility, and retirement deadlines. |
| Appliance/firmware | Release firmware/hotfixes. | Verify exact model/hardware revisions, HA failover, config backups, out-of-band access. |
| SaaS dependency | Operate vendor software. | Contracts/SLAs, disclosures, customer settings, integration tests, risk decisions. |

### Firmware/Network Equipment Preflight

Verify model/serial/firmware compatibility; bootloader prerequisites; HA pairs and session failover; back up running configs; maintain **out-of-band management paths**; verify versions **post-reboot**. If firmware upgrades alter data structures or disallow downgrades, prepare explicit recovery/replacement plans and approvals.

**Never claim "patched" solely from a vendor announcement.** Verify applied versions, deployment windows, customer responsibilities, and available attestations/reports. Lacking evidence, record **NOT VERIFIED** or third-party coverage gaps.

## 22. Availability During Patch Deployment

Security patching reduces risk yet can cause outages. Availability controls are **prerequisites of quality patch rollouts**, not excuses for indefinite delay.

### Business-Journey Metrics

| Metric | Purpose |
| --- | --- |
| **Login success** | Did the patch affect IdP/JWT/sessions? |
| **Submission commit success** | Can authorized learners complete submissions on time? |
| **Grade access/update authorization** | Do view/edit grade flows work without privilege escalation? |
| **Latency p95/p99** | Did JDK/driver/GC changes raise tail latency? |
| **Queue age/retry rate** | Are workers backed up or duplicating jobs post-patch? |
| **DB replication lag** | Did stateful patches raise data-loss risk? |
| **Healthy capacity** | Do remaining pods/nodes handle traffic during drains? |
| **Recovery objectives** | Are RTO/RPO preserved under defined failure modes? |
| **Security scan coverage** | Do scanners/agents/telemetry keep running post-patch? |

### Graceful Draining and In-Flight Work

- Before stopping pods/nodes, stop new work intake as needed and wait for in-flight operations per policy.
- For HTTP, verify readiness, connection draining, request deadlines, and graceful shutdowns.
- For queue workers, verify acknowledgments, idempotency keys, checkpoints, replays, and dead-letter rules.
- For databases, coordinate leader/follower topologies and session/transaction semantics.
- For sticky sessions, WebSockets, long polling, and streaming, test connection migration.

A "drained" node does not prove all requests completed durably. Verify **user-visible outcomes and data consistency**.

## 23. Patching and Security Invariants: Never Trade Security for Green Health

**Security invariants** must hold before, during, and after patching:

| Invariant | Regression Test |
| --- | --- |
| No unauthenticated access to protected APIs. | Missing/invalid/expired tokens denied. |
| No cross-tenant/cross-class data reads/writes. | Student/Teacher cross-object negative matrix. |
| No skipped TLS peer validation or weak cipher suites. | TLS handshake/chain/hostname tests post-JDK/ingress patch. |
| No plaintext/hard-coded key fallbacks when KMS fails. | Inject KMS failure; verify zero secret exposure. |
| No secret leaks in logs/error pages. | Sampled audits/logs verified redacted. |
| Never return COMMITTED for unpersisted submissions. | Failed DB/object transaction tests. |
| Never disable critical audit trails to boost throughput. | Verify audit events and missing-telemetry handling. |
| Never deploy images outside approved sources/digests. | Admission tests with wrong signers/sources/digests. |
| Never expand workload privileges due to config changes. | Effective IAM/RBAC permission diffs and negative tests. |

**Example:** A Spring Security patch changes configuration method-matcher semantics. API health remains 200 and SLOs pass, yet Student roles can read Admin endpoints. This rollout **FAILS security assurance** despite healthy uptime and accurate package versions.

## 24. Compatibility Constraints Between Old and New Versions

During rolling/canary deployments, old and new versions coexist and share state/data. Without compatibility design, even small patches cause major failures.

### Compatibility Matrix

| Dimension | Question | Required Evidence |
| --- | --- | --- |
| **API wire format** | Can old clients call new servers cleanly? | Contract/integration tests. |
| **DB schema** | Can old code read records created by new code? | Mixed-version read/write tests. |
| **Event/queue schema** | Do different worker versions process messages properly? | Consumer compatibility/replays. |
| **Sessions/tokens** | Do pre-rollout logins remain valid per policy? | Session migration/JWT validation tests. |
| **Cache keys/serialization** | Are old/new cache entries compatible? | Cache namespace/migration tests. |
| **Encryption keys** | Does new KMS/key format block old builds from decrypting? | Crypto version/decryption tests. |
| **Health probes** | Do new/old readiness behaviors align with traffic routing? | Rolling startup/shutdown tests. |
| **Cluster/protocols** | Do upgraded JDK/DB/middleware drivers interoperate with peers? | Peer/handshake/quorum tests. |

### When Should Rolling Updates Be Avoided?

If a patch requires an **atomic cutover** due to incompatible schemas/protocols lacking compatibility shims, switch strategies: maintenance windows, blue-green with data migration safeguards, or phased expand/migrate/contract. Never force rolling updates merely to avoid announcing downtime at the cost of data integrity.

## 25. Patching Under Load and Sensitive Deadlines

Learning platforms face peak windows: online exams, submission deadlines, grade releases. Patch windows should reflect **BIA/SLOs and exploit urgency**, not solely late-night habits.

### Decision Examples

| Context | Appropriate Handling |
| --- | --- |
| Low-risk patch, no active exploitation, exam starting soon. | Stage/pilot first; schedule per maintenance/risk policy; continue monitoring exposure. |
| Critical actively exploited flaw on Internet-facing API right before exams. | Incident/emergency change; weigh containment, targeted disablement, staged urgent patch, and business continuity. |
| DB patch risking failover with a single primary. | Build maintenance/DR plan, test restores, notify impact; never advertise zero downtime. |
| IdP/KMS patch changing session/key semantics. | Run negative auth/crypto tests; check session TTL/cert/key overlap and rollback feasibility. |
| Node pool needs reboot during peak hours. | Verify post-drain capacity, fault domains, SLOs, and on-call; may defer a few hours if risk authority approves. |

**Never turn business continuity into fail-open.** If an auth service or authorization provider fails mid-rollout, protected operations must not automatically open access, even if doing so boosts availability SLIs.

## 26. Emergency Patch Deployment for Zero-Days or Active Exploitation

When vulnerabilities are actively exploited or pose severe immediate threats, **emergency patching** accelerates response without stripping minimal controls protecting patch and system integrity.

### Emergency Workflow

1. **Verify signal:** advisory/source, affected product/version, exploit evidence, exposure, and in-scope assets.
2. **Engage incident/risk authority:** security lead, business owner, ops/on-call, emergency change approver.
3. **Apply interim containment where needed:** restrict routes, disable vulnerable features, network isolation, WAF/ACL rules, workload restrictions; confirm other functions stay protected.
4. **Select trusted patch:** verify vendor source, fixed build, checksums/signatures/provenance, dependencies, prerequisites.
5. **Run targeted minimal tests:** vulnerable path, critical business journeys, negative authz, startup/rollback, availability, data integrity.
6. **Roll out by fault-domain/risk:** avoid waiting on full routine cadences, yet avoid unreasoned simultaneous blasts without controls.
7. **Verify immediately:** running patch versions/digests, targeted retests, health/SLIs, zero security regressions.
8. **Manage uncovered assets:** offline devices, DR images, vendor-managed components, bounded exceptions.
9. **Monitor and incident response:** alert on exploitation/regressions, triage new issues, rotate credentials if compromise could have occurred.
10. **Post-emergency review:** backfill missing policy approvals/evidence, root causes, and improvements to inventories and release workflows.

### Patching Does Not Evict Attackers

If exploited prior to patching, attackers may retain **persistence, stolen tokens, web shells, tampered data, or lateral access**. Execute **incident investigation, credential rotation, forensic preservation, integrity checks, and trusted recovery**, not just package updates and ticket closure.

### When the Vendor Has No Patch Yet

Enforce approved mitigations/treatments, track exploit intel and vendor updates, shrink exposure, and set reassessment deadlines. **Mitigation does not turn an asset into PATCHED**; status must show the open vulnerability and residual risk.

## 27. Rollback, Roll-Forward, and Recovery After a Faulty Patch

**Rollback** returns code/config/traffic to a prior state; **roll-forward** ships a subsequent fix or completes a forward migration; **restore** recovers data/systems from an approved recovery point. One word—"rollback"—cannot cover all cases.

| Patch Type | Is Rollback Usually Feasible? | Checks Needed |
| --- | --- | --- |
| Stateless application image | Can revert to old digest if data/protocols remain compatible. | Old build carries the vulnerability; post-rollback exposure rises. |
| Config/WAF rule | Can revert via versioned policy. | Does rollback reopen an attack path? |
| JDK/runtime | Can redeploy image with prior runtime. | Session/TLS/cert behavior; vulnerable JDK returns. |
| Database engine update | Often difficult or unsupported for downgrades. | Vendor paths, snapshots, replication, data compatibility. |
| Schema/data migration | Often irreversible once data is altered/dropped. | Expand/contract, PITR, forward fixes, reconciliation. |
| Firmware/bootloader | Vendor constraints; some block downgrades. | Recovery media, out-of-band access, hardware support. |
| Cryptographic key/cert change | Cannot trivially revert keys/formats ignoring data. | Key versions, trust stores, old ciphertext compatibility. |

### Stop/Rollback Criteria Must Be Measurable

- Error rate/SLI breaches approved thresholds within observation window.
- Critical business actions fail or receipts/data become inconsistent.
- Unauthorized access, token validation bypass, secret leaks, or weakened trust policies.
- Crashes/OOMs, DB replication/saturation, queue backlogs, lost quorum.
- Monitoring/verification drops out, making patch status unverifiable.
- Unexpected impact exceeds approved scope or drops capacity below minimum.

On **severe security regressions**, pause/contain immediately without waiting for full canary request counts. Reverting to a vulnerable version is not always safest; risk owners/IR must weigh containment/forward-fix/offline recovery.

### Workflow When Rollout Fails

1. **Pause rollout**, preserve evidence, notify incident/change owners.
2. **Assess impact:** cohorts, regions, data, sessions, security invariants, user impact.
3. **Select action:** rollback, failover, roll-forward, or controlled feature suspension.
4. **Execute per approved runbook**; avoid policy-violating config hacks just to force green health.
5. **Verify data integrity and availability**, not just Ready pod counts.
6. **Reconcile patch state:** nodes reverted to vulnerable builds must record exposure and treatment.
7. **Open findings/incidents** for root causes and policy gaps; update plans/retests.

## 28. Verifying Patch Effectiveness: Four Layers of Evidence

A "patched" assertion must rest on layered evidence, not merely a closed ticket.

| Layer | What Must Be Verified | Example Evidence |
| --- | --- | --- |
| **L1 – Source/artifact** | Is the patch properly built into source/dependencies/runtime image? | Approved commits, resolved graphs, SBOMs, image digests, build provenance. |
| **L2 – Deployment** | Was that artifact/config rolled out to targets? | Deployment events, host package states, firmware versions, managed service audits. |
| **L3 – Effective runtime** | Are processes/hosts/workloads executing the patch, restarts/reloads complete? | Running image IDs, active kernels, process library versions, config behaviors. |
| **L4 – Security/operational behavior** | Is the vulnerable condition eliminated, zero regressions, SLOs/security invariants passing? | Targeted retests, negative tests, synthetic business checks, SLIs, logs. |

**Linux kernel example:** installed patched kernel package is only L2; post-reboot `uname -r` plus vendor package evidence supports L3. **Spring app example:** new image digest in CI is only L1; production pods running the new digest covers L2–L3; targeted vulnerability retest and authorization checks form L4.

### Finding Closure Criteria

A finding may close **CLOSED_VERIFIED** when:

- Scope/affected asset inventory is complete with owners.
- Patch/mitigation satisfies expected security requirements within target scope.
- Evidence covers artifact identity, deployment state, and appropriate retests.
- Mandatory post-deploy steps finished (restarts, cache invalidations, migrations, trust bundle refreshes).
- No in-scope vulnerable assets are mistakenly swept into "fixed".
- Exceptions/coverage gaps are isolated with risk decisions and expiries.
- Independent reviewer/assessor accepts evidence per workflow.

**Zero CVEs on rescan** might result from feed/coverage/rule shifts; check targeted vulnerability retests and deployed versions before concluding.

## 29. Separating Deployment, Remediation, and Assurance States

A single `status` field is rarely enough. Separate at least:

| Dimension | Illustrative Statuses | Meaning |
| --- | --- | --- |
| **Patch applicability** | AFFECTED / NOT_AFFECTED / UNKNOWN | Does the asset match affected conditions? |
| **Deployment progress** | PLANNED / PILOT / PARTIAL / DEPLOYED / ROLLED_BACK / FAILED | How far did rollout reach? |
| **Remediation state** | UNMITIGATED / MITIGATED / PATCHED / PENDING_RETEST | How is the vulnerable condition treated? |
| **Assurance result** | PASS / FAIL / NOT_VERIFIED / N/A / EXCEPTION | Is there sufficient evidence requirements pass in scope? |
| **Risk decision** | TREAT / ACCEPT_TEMPORARILY / AVOID / TRANSFER_PARTIAL | Which treatment did the risk owner choose? |

### Examples

- **Image built, not deployed:** Deployment = PLANNED; production remediation = UNMITIGATED; assurance = NOT_VERIFIED/FAIL depending on evidence.
- **Deployed, pods un-restarted:** Deployment = PARTIAL; effective runtime patch unmet; assurance cannot PASS.
- **Exploit path blocked by isolation, version un-upgraded:** Remediation = MITIGATED; never mark PATCHED.
- **Patch applied and retested, DR environment still old:** PASS only for verified regions/assets; DR gets a separate finding/exception.
- **Vendor confirms product unaffected with evidence:** Applicability = NOT_AFFECTED; assessment N/A if scope/requirements align; never pretend a patch was installed.
- **No production data because scan agent errored:** NOT_VERIFIED; never assume patched.

### Decision Authority

Rollout executors may update progress, yet **vulnerability managers/assessors must verify remediation**, and **authorized risk owners alone accept residual risk**. Never let clicking "complete change" auto-close all security findings.

## 30. Baseline Controls for Patch Deployment

IDs `PATCH-CTRL-01` through `PATCH-CTRL-20` are **educational examples**, not official clauses of any framework.

| Control | Requirement | Evidence / Assessment |
| --- | --- | --- |
| **PATCH-CTRL-01** | Patch inventory has owners, affected assets, risk tiers, and supported products/versions. | Asset/SBOM/runtime reconciliation, vendor advisory mappings. |
| **PATCH-CTRL-02** | Patch selection verified for source, integrity, and compatibility. | Vendor references, digests, release notes, source approvals. |
| **PATCH-CTRL-03** | Patch deadlines/priorities reflect risk, exposure, and business impact. | Triage records, KEV/exploit context, approvers. |
| **PATCH-CTRL-04** | Every production rollout has valid change authorization. | Change records, emergency processes, audits. |
| **PATCH-CTRL-05** | Preflight covers dependencies, backups/recovery, capacity, monitoring, and support. | Signed checklists, restore/test evidence, baseline metrics. |
| **PATCH-CTRL-06** | Patches tested in appropriate environments before expanding. | Staging regressions, negative security tests, compatibility reports. |
| **PATCH-CTRL-07** | Rollouts use waves/fault domains, progressive health gates, and stop conditions. | Deployment traces, wave approvals, SLO metrics. |
| **PATCH-CTRL-08** | Stateful patches enforce data/replication/transaction safeguards. | PITR/backups, quorum/failover tests, receipt reconciliations. |
| **PATCH-CTRL-09** | CI/artifact paths enforce trusted sources and digest binding. | Provenance/SBOM/scans, approvals, release manifests. |
| **PATCH-CTRL-10** | OS/JDK/host patch installations verify restarts/reboots where required. | Installed and active versions, restart logs, vendor evidence. |
| **PATCH-CTRL-11** | Exact patched digests/configs deployed across all in-scope targets. | Runtime inventories, cluster/region/workload diffs. |
| **PATCH-CTRL-12** | Targeted vulnerability retests verify condition remediation. | Scanner/manual results tied to advisory and patch version. |
| **PATCH-CTRL-13** | Security invariants do not degrade during rollout. | Authn/authz, TLS/crypto, audit, and permission negative tests. |
| **PATCH-CTRL-14** | SLOs/capacity/availability monitored during and after patching. | Business SLIs, baseline/canary performance comparisons. |
| **PATCH-CTRL-15** | Rollback/recovery/forward-fix plans have clear owners and criteria. | Runbooks, rehearsals, change records, data recovery tests. |
| **PATCH-CTRL-16** | Emergency patches have incident/change governance and post-reviews. | Emergency approvals, containment, audits, after-action reports. |
| **PATCH-CTRL-17** | Legacy/offline/DR/third-party targets tracked separately. | Long-tail inventories, vendor evidence, exceptions. |
| **PATCH-CTRL-18** | Failed/partial/missing evidence never auto-counts as PASS. | Scan/telemetry health, discrepancy alerts, assessments. |
| **PATCH-CTRL-19** | Residual risks/exceptions have scopes, approvers, expiries, and retest plans. | Risk acceptance registers, compensating control tests. |
| **PATCH-CTRL-20** | Patch drift, new advisories, and regressions monitored continuously. | Continuous inventories, alerts, overdue/recurrence reports. |

### Assess Both Design and Operations

**Design adequacy:** do policies, roles, architecture, and controls address threat-model risks?

**Implementation correctness:** do deployment workflows/configs actually enforce controls?

**Operating effectiveness:** over the assessment period, were patches timely, retested, exceptions governed, and failed rollouts handled?

A control "written in a runbook" is not an executed control; one passing staging test does not prove 100% of production assets are patched.

## 31. Test Matrix for Patch Deployment

Execute the following tests only against **authorized assets and environments** with safety guards. Never create vulnerabilities or cause production outages to test, and never test firmware/destructive restores outside change authorization.

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **TC-PATCH-01** | Advisory arrives; a service holds an affected component. | Inventory maps all images/workloads and owners, including background workers. |
| **TC-PATCH-02** | Package shares a name, yet product/OS fails affected conditions. | Applicability review logs NOT_AFFECTED with evidence; avoids wrong patch. |
| **TC-PATCH-03** | Patch binary/digest/signature mismatches approved vendor metadata. | Acquisition/release gate rejects. |
| **TC-PATCH-04** | Patch requires an unmet dependency prerequisite. | Preflight catches and holds; prevents half-upgraded production. |
| **TC-PATCH-05** | Build bumps Maven version, yet final image bundles old binary. | Artifact SBOM/digest verification catches mismatch; never marks fixed. |
| **TC-PATCH-06** | Base image patched, runtime image not rebuilt. | Registry/runtime inventory still reports old exposure. |
| **TC-PATCH-07** | Staging patch introduces API contract regression. | Integration/contract tests fail; blocks production waves. |
| **TC-PATCH-08** | Spring Security patch alters auth behavior erroneously. | Cross-tenant/invalid-token negative tests fail; rollback/hold triggers. |
| **TC-PATCH-09** | JVM patch alters TLS trust/handshake behavior. | All dependency paths/certificate tests run; findings recorded. |
| **TC-PATCH-10** | Canary shows green HTTP health while submission commits fail. | Business SLI gate blocks expansion. |
| **TC-PATCH-11** | Canary traffic too sparse for confidence on target risk. | Gate demands added controlled tests/observation; no auto-PASS. |
| **TC-PATCH-12** | A pod crashes during rolling update. | Readiness/routing and stop conditions bound blast radius. |
| **TC-PATCH-13** | Node drain during peak simulated in lab. | Remaining capacity holds; user journeys lose zero data. |
| **TC-PATCH-14** | Old/new apps coexist on expanded schema. | Mixed-version read/write/queue compatibility passes. |
| **TC-PATCH-15** | Database schema migration incompatible with rollback. | Preflight warns; forward-fix/restore plan and approvals ready. |
| **TC-PATCH-16** | DB primary failover during patch drill. | Recovery objectives, replication quorum, and committed data verified. |
| **TC-PATCH-17** | Worker receives termination mid-queue-task. | Retries/idempotency prevent duplicates and lost tasks. |
| **TC-PATCH-18** | Kernel package installed, host not rebooted. | Effective-version check refuses PATCHED while running kernel is old. |
| **TC-PATCH-19** | Windows endpoint reports update downloaded, reboot pending. | Inventory separates staged/installed/effective states. |
| **TC-PATCH-20** | Managed DB vendor reports patched, customer lacks actual version. | Record NOT VERIFIED; request provider/runtime evidence. |
| **TC-PATCH-21** | HA firewall firmware updates both units simultaneously. | Change gate flags unsafe fault-domain plan. |
| **TC-PATCH-22** | Image signature valid, yet signed by unapproved workflow. | Release/admission policy rejects. |
| **TC-PATCH-23** | Production patch uses mutable tag changed post-scan. | Digest check catches artifact mismatch. |
| **TC-PATCH-24** | Monitoring pipeline fails during canary. | Gate HOLDS/NOT VERIFIED; no auto-promote. |
| **TC-PATCH-25** | SLIs/latency/DB saturation breach approved thresholds. | Rollout pauses; incident/rollback decision follows process. |
| **TC-PATCH-26** | Rollback to old image reintroduces known exploit exposure. | Risk/IR review, containment, and compensating controls triggered. |
| **TC-PATCH-27** | Patch deployed to primary API, DR region runs old image. | Scope reconciliation catches long-tail finding. |
| **TC-PATCH-28** | Patch in mitigated mode lacks fixed binary yet. | Status MITIGATED; never marked PATCHED. |
| **TC-PATCH-29** | Scanner stops reporting CVE because rules/feeds disabled. | Targeted tests and scan-health checks block closure. |
| **TC-PATCH-30** | Patch fixes vulnerability yet opens authorization bypass. | Security regression FAILS; assurance cannot PASS. |
| **TC-PATCH-31** | Green CI release while running production digest differs. | Runtime verification keeps finding OPEN/NOT VERIFIED. |
| **TC-PATCH-32** | Offline endpoint reconnects after patch wave. | Onboarding/catch-up patch policy handles unpatched asset. |
| **TC-PATCH-33** | Emergency WAF rule causes false blocks for learners. | Track business SLIs/fairness; treatment reviewed and tuned. |
| **TC-PATCH-34** | Signing/registry credentials suspected exposed during release. | Containment, key rotation/revocation, artifact trust investigation. |
| **TC-PATCH-35** | Vulnerability fixed, then new advisory hits target release. | Reassessment triggers new finding/risk; no permanent auto-PASS. |
| **TC-PATCH-36** | Exception for unpatched item expires. | Reopen/escalate; no silent auto-renewal or KPI masking. |
| **TC-PATCH-37** | Rollout completes on nodes, long-running pods un-restarted. | Effective workload check catches it; exposure stays open. |
| **TC-PATCH-38** | Patch workflow runs with overly broad cluster-admin identity. | Least-privilege review flags gap; adjusted/excepted per policy. |
| **TC-PATCH-39** | Backup restore relies on encryption key locked in failed region. | Recovery drill uncovers dependency and opens finding. |
| **TC-PATCH-40** | Change ticket closed while retest/owner confirmation pending. | Closure gate rejects, demanding complete evidence. |

### Documenting a Test Case

Every test needs **requirement/control ID, asset/target identity, build/patch version, fault/traffic conditions, expected, actual, timestamp, operator, approvals, evidence, cleanup, and limitations**. Never mark an untested scenario PASS just because an adjacent scenario succeeded.

## 32. Traceability Matrix: From Risk to Production Patch

A patch is credible when an assessor can trace **initial risk → control → change → artifact → rollout → verification → closure** with zero gaps.

| Threat / Risk | Control / Requirement | Action | Test | Evidence / Limitations |
| --- | --- | --- | --- | --- |
| Vulnerable parser on upload API. | PATCH-CTRL-01/02/12 | Pick fixed package, rebuild app image. | TC-PATCH-01/05/29 | Advisory, resolved graph, artifact digest, targeted retest; does not prove every parser path. |
| Release image swapped via mutable tag. | PATCH-CTRL-09/11 | Pin/verify approved image digest. | TC-PATCH-22/23/31 | CI provenance, admission, running image IDs; needed across all clusters. |
| JDK security update breaks TLS to DB. | PATCH-CTRL-06/13 | Staging compatibility, TLS tests, canary. | TC-PATCH-09/25 | Handshake pass/fail per runtime version; may not cover all clients. |
| Kernel update inactive due to no reboot. | PATCH-CTRL-10 | Reboot/drain per policy. | TC-PATCH-18 | Installed package, active kernel, vendor patch release evidence. |
| DB patch risks losing committed submissions. | PATCH-CTRL-05/08/15 | Backups/PITR, failover, consistency tests. | TC-PATCH-15/16/39 | Recovery times/points, receipt reconciliations; bounded fault model. |
| Spring Security patch breaks permissions. | PATCH-CTRL-06/13 | Negative role/tenant matrix. | TC-PATCH-08/30 | Authorized fixtures, deny outputs, code/config/release binding. |
| Rollout spikes 5xx during submission window. | PATCH-CTRL-07/14 | Canary health gates, stop/rollback. | TC-PATCH-10/24/25 | Business SLIs and deployment timeline; traffic must be representative. |
| DR image unpatched. | PATCH-CTRL-17/20 | Inventory/catch-up updates. | TC-PATCH-27/32 | DR digests, reboot/update records, residual scope. |
| Emergency mitigation blocks learners from submitting. | PATCH-CTRL-16/14 | Risk/IR + containment and fairness tests. | TC-PATCH-33 | 429/403 counts, cohort SLIs, change approval; mitigation is not a patch. |

### Illustrative Assurance Case

**Claim C1:** "Within the scope of production `submission-api` across the listed clusters, the patch for issue ADV-X has been properly deployed and verified."

**Subclaims:**

1. **C1.1 – Applicability:** exact affected components/versions and all in-scope workloads verified.
2. **C1.2 – Source trust:** fixed build comes from an approved vendor/repo, passing provenance/integrity checks.
3. **C1.3 – Deployment:** production actually runs the target digest/version across all in-scope clusters/namespaces.
4. **C1.4 – Security effect:** targeted vulnerability retests prove the weakness no longer occurs.
5. **C1.5 – No unacceptable regression:** authn/authz, data integrity, availability, TLS, and business journeys pass acceptance criteria.
6. **C1.6 – Residual exposure:** unpatched/DR/offline/third-party assets recorded separately with owners/treatments.

**Evidence:** approved change, advisory/vendor notes, resolved dependency graph, SBOM, CI build/provenance, runtime digest inventory, deployment logs, targeted vulnerability retests, security regression tests, SLO metrics, and risk decisions.

**Limitation:** Claim C1 does not prove the entire LMS is vulnerability-free or that the patch creates no issues in untested environments. Never extrapolate release-level security assurance into permanent absolute security.

## 33. Evidence Package and Patch Deployment Evidence Quality

| Artifact | Must Store | Must Not Infer |
| --- | --- | --- |
| **Vulnerability finding/advisory** | Issue ID, affected range, source/date, environment. | That a given asset is affected before mapping. |
| **Asset and component inventory** | All affected target IDs, owners, versions, regions, images. | Completeness if shadow/ephemeral workloads remain. |
| **Patch selection record** | Fixed version, vendor notes, trusted sources/digests/prerequisites. | That the patch has zero compatibility issues. |
| **Change approval** | Who/when/scope, emergency policy, blackout/comms. | That the change was executed. |
| **Preflight/backups** | Health baselines, capacity, restorability, recovery keys/access. | That backups work if never restore-tested. |
| **Build/release record** | Commits, resolved graphs, image digests, CI runs, SBOM/scans/provenance. | That the image is already running in production. |
| **Execution logs** | Patch actions, waves, timestamps, operator/job identities, errors. | That command success proves the security fix is active. |
| **Effective runtime inventory** | Active OS kernels, JDKs, package builds, pod image IDs, DB/firmware versions. | That the app has no other vulnerabilities. |
| **Test reports** | Positive/negative, compatibility, targeted retests, fault/rollback tests. | That results hold outside tested profile/traffic/fault models. |
| **SLI/monitoring evidence** | Business success, errors, latency, saturation, telemetry health. | That missing metrics mean zero outages. |
| **Exception/incident records** | Deferred assets, approved mitigations, expiries, follow-ups. | That risk acceptance turns a security gap into patched. |
| **Independent closure review** | Reviewer, conclusion, scope, limitations, retests/approvals. | That evidence never needs updating when systems change. |

### Evidence Quality Criteria

An evidence bundle should achieve:

- **Identifiability:** know which patch, on which asset, at which version/build/digest.
- **Authenticity and integrity:** sources, approvals, and reports verifiable under trust policies.
- **Completeness:** never hide failed/skipped waves, missing nodes, or failing security tests.
- **Freshness:** reflects post-deployment state and exact measurement window.
- **Scope precision:** separates source/staging/prod, regions, and cohorts.
- **Repeatability:** scanner queries, deployment states, and test conditions can be re-verified.
- **Causality caution:** metric shifts do not prove patch causation without control groups and concurrent-change checks.
- **Confidentiality:** keep tokens, production PII, keys, and raw sensitive logs out of audit reports.
- **Independence:** finding closers review real evidence rather than blindly trusting deployers.
- **Explicit limitations:** record third parties, offline assets, un-retested paths, or low-traffic windows.

### Collection Sequence

1. **Pre-rollout:** baseline versions, SLOs, risks, scan findings, approvals, backup states.
2. **During rollout:** per-wave changes, timestamps, actual digests/versions, probes, incidents.
3. **Post-rollout:** targeted scans/negative tests, user journeys, data integrity, runtime inventory.
4. **Post-observation:** incident trends, long-tail assets, exception reviews, independent assurance decisions.

Retaining every raw log indefinitely is unnecessary; enforce legal, contractual, and risk-aligned retention. Use **references, signed checksums, and redacted metrics** instead of sensitive raw data.

## 34. Case Study: Dependency Patched, Yet Production Still Runs the Vulnerable Build

### Context

Security receives an advisory for a document-reading library in `submission-api`. A developer bumps the dependency in `build.gradle.kts` and merges the PR; CI turns green. Source-commit scanners clear the old advisory. The ticket is marked "Fixed".

Two days later, an assessor discovers:

- Production Deployment runs image digest `D_old`.
- A periodic submission-processing Job still uses `D_legacy_worker`.
- New image `D_new` was pushed, yet lacks release approval for production.
- The DR namespace retains the old image in its manifest.
- Uptime dashboards stayed green, so nobody opened an incident.

### Analysis Across Four Evidence Layers

| Layer | Finding | Assessment |
| --- | --- | --- |
| **L1 – Source/artifact** | Dependency fixed at commit C; image `D_new` built. | Evidence exists of patch selection/build; verify artifact contents. |
| **L2 – Deployment** | Main production still at `D_old`. | Patch not rolled out to right targets. |
| **L3 – Effective runtime** | `D_old` + `D_legacy_worker` running. | Known exposure remains in scope. |
| **L4 – Behavior** | No targeted retests on prod/staging-equivalent profile. | Zero closure evidence. |

### Treatment

1. **Reopen the finding**; do not treat the production issue as remediated.
2. Inventory APIs, workers, Jobs, sidecars, DR, and image references.
3. Verify `D_new` via SBOM, resolved dependency version, scans, provenance, and approvals.
4. Create a risk/urgency-aligned change; canary with test submissions and authz checks.
5. Deploy `D_new` by ring; monitor business SLIs/DB/queues and negative security tests.
6. Reconcile runtime digests, ensuring workers and DR are included.
7. Run targeted retests for the advisory condition; check side effects/behavior.
8. Close findings strictly for verified scope; track deferred assets separately.

### Post-Remediation Claim

> "Across the enumerated workloads, the fixed component is packaged in `D_new`; production running image IDs match the approved digest; security retests and submission regressions passed per test profile; unrolled-out assets are tracked in the exception register with owners and expiries."

This is a **scope- and time-bounded** conclusion, never a claim that the LMS has zero vulnerabilities.

## 35. Case Study: JDK Patch Breaks Submissions

### Context

Operations deploys a JDK security update to `grade-service` and `submission-api`. After rolling out several pods, TLS clients fail to connect to a regional database due to trust store/crypto provider config shifts. A pod's readiness probe stays green because it skips DB checks, yet learners hit timeouts submitting work.

### Points to Verify

| Observation | Potential Related Issue | Needed Evidence |
| --- | --- | --- |
| App starts and readiness UP. | Probe omits business journeys. | Synthetic submission + DB connection tests. |
| DB handshake fails on new JDK. | Trust chain/TLS/cipher/protocol compatibility. | Redacted Java exception logs, TLS handshake details, provider/config review. |
| Old pods still serve cleanly. | Mixed versions during rollout. | Per-version SLIs, image/JDK digests, routing records. |
| Routing revert restores traffic. | Rollback may restore availability, yet reintroduces vulnerable JDK. | Risk treatment, containment, fixed-compatible release plan. |
| No obvious data corruption. | In-flight submissions not yet proven saved. | Receipt vs. DB/object reconciliation. |

### Right Decisions

1. **Pause the wave** per stop condition and alert on-call/incident authority.
2. Assess business impact, error budget, sessions/queues, and actual data loss.
3. Never disable TLS validation or allow plaintext DB traffic for fast recovery.
4. Choose controlled rollback, trust store/cert-chain repair, or **forward fix** aligned with vendor/security policy.
5. If rolling back to the CVE-affected JDK, log risk/exposure and containment until a compatible patch lands.
6. Build a test matrix of JDK ↔ DB driver ↔ TLS server cert chain ↔ region and run in staging.
7. Retest targeted vulnerability, security invariants, and SLIs on the final build.
8. Update preflight checklists for future JDK/crypto patches.

**Lesson:** A patch achieving security goals while breaking availability or TLS may be **unacceptable**. Yet never "fix uptime" by intentionally weakening security.

## 36. Managing Exceptions and Deferred Assets

Some assets cannot be patched immediately: unsupported vendor gear, legacy apps, offline endpoints, restricted downtime windows, or unfixed patch incompatibilities. Exceptions must be transparent and time-bounded.

| Field | Content |
| --- | --- |
| Exception ID | Unique identifier linking to the finding. |
| Affected scope | Exact asset IDs, products, package versions, environments, regions. |
| Technical condition | Unmet vulnerability/advisory/patch prerequisite. |
| Business risk | CIA impact, data class, exploitable exposure, uncertainty. |
| Reason | Why patching is blocked; dependency/vendor constraints. |
| Compensating controls | Segmentation, feature disablement, monitoring, access limits; test evidence. |
| Owner/approver | Service owner and authorized risk owner. |
| Deadline | Expiry, milestones, vendor follow-up, reconsideration triggers. |
| Verification | Reassess exposure, compensating controls, patch readiness/closure retests. |
| Emergency trigger | Active exploitation, exposure change, data breach/incident. |

### "Blind Spot" Inventory Risks

Sleeping/offline endpoints, old golden images, unused VMs, DR clusters, or retired devices can re-enter production unpatched. Organizations need **catch-up patch policies**, quarantine on reconnect for high risk, and inventory/lifecycle checks.

### Never Grant Unconditional Exceptions

An exception is a risk-treatment decision; it **never eliminates the vulnerability or flips FAIL to PASS**. If laws, contracts, or mandatory standards forbid it, risk owners cannot unilaterally sign waivers overriding obligations.

## 37. Continuous Patch Compliance and Drift

A patch wave that succeeds today can drift tomorrow when:

- Autoscalers launch nodes from old VM images.
- CronJobs run old images outside Deployments.
- Emergency rollbacks accidentally reintroduce vulnerable JDKs.
- A tenant/region misses updates due to network errors.
- Vendors publish new advisories against the recently patched component.
- Scanner agents disconnect while dashboards stay "green".
- Registry tags repoint back to old binaries.

### Continuous Monitoring Loop

```mermaid
flowchart TD
    ASSET["Asset/software inventory + owner"] --> ADV["New advisories / risk assessment"]
    ADV --> PLAN["Patch backlog + priority + change control"]
    PLAN --> DEP["Controlled rollout + evidence"]
    DEP --> RUNTIME["Running versions/digests + configuration"]
    RUNTIME --> COMP{"Compliant with approved baseline?"}
    COMP -- "No" --> GAP["Finding / exception / urgent containment"]
    GAP --> PLAN
    COMP -- "Yes" --> MON["SLI/security telemetry + regression detection"]
    MON --> ASSET
```

### "Current" Must Be Computed Per Asset Type

Never declare "patch compliant" by blindly comparing against the latest upstream version: vendor backports, non-applicable patches, and EOL products differ. Compliance must reflect **approved baselines, vendor-supported fixed builds, target applicability, and risk policy deadlines**.

**Unknown != compliant.** Disconnected inventory, scanner, agent, or telemetry sources constitute a coverage gap needing explicit reporting.

## 38. KPIs/KRIs and Avoiding Misleading Metrics

| Metric | Interpretation | Pitfall |
| --- | --- | --- |
| **Applicable asset coverage** | Assets with applicability assessed vs. in-scope inventory. | Inventory omits DR/ephemeral assets. |
| **Effective patch compliance** | Assets with installed AND active fixed states on deadline, backed by evidence. | Package installed while process/kernel un-reloaded. |
| **Time to deploy** | From applicable risk identification to rollout/effective-state check. | Merge time ≠ production deployment time. |
| **Time to verified remediation** | From finding to post-retest closure. | "Deployed" without retest cannot count closed. |
| **Outstanding exploitable exposure** | Remaining affected assets by criticality/known exploited/reachability. | Raw CVE counts obscure blast radius. |
| **Patch rollout failure rate** | Share of changes causing regressions/rollbacks/incidents in scope. | Avoid hiding failed waves as "paused". |
| **Mean time to recover from bad patch** | Business service recovery duration post-regression. | Measure user-visible impact, not just declaration time. |
| **Emergency response timeliness** | Exposure and containment/patch time for high-urgency items. | Mitigation is not PATCHED; needs expiry. |
| **Deferred asset/exception age** | Count/risk level/timestamps of unhandled items. | Exceptions stay in the denominator. |
| **Reboot/restart pending** | Installed-but-inactive patches. | Windows/Linux service types differ. |
| **Runtime drift** | Running versions/digests diverging from approved releases. | Must include non-Deployment workloads. |
| **Evidence completeness** | Patch records holding sources, logs, versions, retests, approvers. | Screenshots do not replace raw/verifiable metadata. |
| **Security regression incidents** | Patches causing permission/crypto/audit regressions. | Never optimize uptime alone. |
| **Recovery rehearsal coverage** | Stateful/critical patches with DR/rollback evidence. | Written runbooks do not prove recoverability. |

### Patch Coverage Interpretation Example

Suppose inventory lists 120 in-scope assets; 105 report the patched version per agent, yet 12 of those 105 lack reboots and 15 assets lack data. Never conclude "87.5% of assets fully patched". Separate:

- Installed patched bits: **105/120** (per cited inventory/agent source).
- Active patched state verified at most **93/120** if those 12 un-restarted hosts run old bits, assuming the remaining 93 hold adequate evidence.
- Unknown/missing telemetry: **15/120**.

Denominators and figures are illustrative. If installed-but-inactive and unknown **overlap**, reconcile asset IDs rather than adding/subtracting blindly. State patch applicability and snapshot timestamp.

## 39. RACI: Who Owns Deployment and Verification?

| Role | Primary Responsibility |
| --- | --- |
| **Vulnerability management** | Advisories/findings intake, risk prioritization, SLA tracking, closure. |
| **Service/application owner** | Impact scoping, functional/security tests, code/dep updates, rollback decisions. |
| **Release/DevSecOps** | Trusted CI, SBOM/provenance, release gates, artifact digests, deployment automation. |
| **SRE/operations** | Capacity/availability, rollout execution, alerts/on-call, incidents/rollbacks. |
| **Platform/cloud owner** | Node pools, OS, Kubernetes, cloud-managed resources, network dependencies. |
| **Database/storage owner** | Stateful maintenance, PITR, failover, replication, data verification. |
| **Security architect/AppSec** | Reviewing applicability, risk, security regression tests, compensating controls. |
| **Assessor/auditor** | Independent review of effective patches, evidence, exceptions, closures. |
| **Business owner** | Critical journey timing, downtime tolerance, user communications. |
| **Risk owner** | Residual risk/exception acceptance within authority. |
| **Incident response** | Exploitation handling, suspicious persistence, containment, forensic coordination. |
| **Vendor/third-party owner** | Provider evidence, maintenance obligations, support/escalations. |

### Illustrative RACI

R = Responsible; A = Accountable; C = Consulted; I = Informed. Organizations must name **one clear accountable owner** per decision; this table does not replace real approval matrices.

| Activity | Security/VM | App Owner | Platform/SRE | Assessor | Risk Owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Identify affected assets and risk | **A/R** | R | R | C | C |
| Select patch and compatibility plan | C | **A/R** | R | C | I |
| Approve business maintenance window | C | **A** | R | I | C |
| Execute rollout | C | **A** | **R** | I | I |
| Preflight/backup/recovery | C | **A** | **R** | C | I |
| Regression/targeted tests | C | **A/R** | R | C | I |
| Independent assessment/closure | C | C | C | **A/R** | I |
| Risk acceptance/exceptions | C | C | C | C | **A/R** |
| Emergency incident containment | **A** | R | R | C | C |
| Continuous patch monitoring | **A** | R | R | C | I |

Even if SRE executes rollouts and checks package versions, an **independent assessor** must review evidence commensurate with risk; never let deployers self-certify every control PASS.

## 40. Common Mistakes

| Mistake | Why Wrong | Fix |
| --- | --- | --- |
| "PR merged = production patched." | Running binaries may stay old. | Deploy digests and reconcile running states. |
| "Package install succeeded = vulnerability gone." | Reboots/reloads, backports, configs, and exploit paths differ. | Active versions + targeted retests. |
| "Green scanner = patch PASS." | Scan coverage/feeds may be lacking. | Four-layer evidence and scan-health checks. |
| "Latest version is always the right patch." | Vendor backports/support matrices differ from upstream. | Approved fixed builds per advisory/OS vendor. |
| "Rollback is always safe." | May revert to vulnerable builds or irreversible schemas. | Rollback/risk tradeoffs and recovery plans. |
| "Minor patches need no testing." | Alter defaults, APIs, protocols, or data behavior. | Compatibility/security regressions per impact. |
| "5% canary proves all cases." | Traffic/cohort may be too small or unrepresentative. | Risk-based signal/wave design. |
| "Readiness UP means users can submit work." | DB/authorization/workers may fail. | Synthetic user journeys and business SLIs. |
| "Patch all nodes concurrently for speed." | Loses capacity/quorum, cascades. | Fault-domain-aware rollouts and stop gates. |
| "Green DB backup job guarantees rollback." | Restore/keys/consistency remain untested. | Timed restores + data reconciliation. |
| "Disable TLS validation to recover from JDK patch." | Breaks security invariants, raises MITM risk. | Fix trust chains/configs or authorized containment. |
| "Patching the main API finishes the job." | Workers/sidecars/DR/offline assets remain old. | Full inventories and long-tail reconciliation. |
| "Managed components are wholly the vendor's job." | Customers still own configuration/verification. | Shared responsibility mapping and provider evidence. |
| "Mitigation enabled = patched." | Vulnerable code/packages may persist. | Record MITIGATED state and residual risk. |
| "Signed exception = control PASS." | Risk acceptance does not remove weaknesses. | Keep FAIL/exception, expiries, and retests. |
| "No error logs during deploy = zero errors." | Telemetry may be dead. | Missing evidence => NOT VERIFIED. |
| "Patch deployment is purely an ops task." | Impacts authorization, integrity, privacy, supply chain. | End-to-end security assurance. |

## 41. Scenario Exercises and Guidance Answers

### Scenario A — JDK Installed, Not Rebooted/Restarted

A Java service server receives a security update. Package manager reports installed, yet the running process still uses the old binary.

**Question:** Can it be marked PATCHED?

**Guidance:** No, if the fix takes effect only after an unperformed restart/reboot. Verify active runtime and vendor applicability; schedule drain/restart windows, retest, and log evidence.

### Scenario B — System Retains an Old DR Node

Primary production runs the new image digest, yet a cold-standby DR cluster still holds the old image.

**Question:** What claim is valid?

**Guidance:** PASS applies only within verified scope. DR is an affected asset requiring updates/catch-up, or an exception with owner, expiry, and risk decision; never report "entire system patched".

### Scenario C — Canary Receives No Traffic

An after-hours canary sees few requests; a bug triggers only when thousands of learners submit concurrently.

**Question:** Should it auto-promote?

**Guidance:** Never rely on "no errors seen". Add authorized load tests/synthetic traffic, observation windows, and business SLIs; lacking signal means HOLD/NOT VERIFIED.

### Scenario D — Spring Security Update Lets Students View Other Tenants' Grades

All pods are Ready and scanners see zero target CVEs, yet negative authorization tests fail.

**Question:** Rollout conclusion?

**Guidance:** FAIL on security invariants. Pause/contain, roll back or forward-fix under control, investigate regression, retest, and never close the change as assured.

### Scenario E — Non-Downgradable Database Migration

Engine patch and schema updates write data in new formats unreadable by old versions.

**Question:** Is "rolling back to the old image" enough?

**Guidance:** No. Require forward-fix/restore plans, data and RTO/RPO analysis, verified backups/PITR, mixed-version/compatibility tests, and business approval.

### Scenario F — Active Exploitation with Exam Starting in 20 Minutes

An actively exploited zero-day hits the public upload API; a vendor patch just dropped without full testing.

**Question:** What takes priority?

**Guidance:** Engage IR/emergency change and business authority; evaluate exposure/containment, minimal targeted tests, risk-based urgent rollout with monitoring, and incident scoping. Never drop authorization or install unverified files just to "patch fast".

### Scenario G — Scanner Still Flags CVE Post-Patch

A host shows an old upstream version string while the OS vendor backported the security fix.

**Question:** False positive?

**Guidance:** Verify package release/changelog/vendor advisory, active binary/config, and proper validation; document rationale per asset/scope rather than suppressing rules org-wide.

### Scenario H — Image Patch Signed, but Not by Release Workflow

The registry holds a new image digest with a valid signature from an unapproved experimental workflow.

**Question:** Can it deploy?

**Guidance:** Not automatically. Verifiers must check signer/issuer/source/build workflow/release approval and digest—not merely signature presence.

### Scenario I — Worker Terminated During Deployment

During rolling updates, a submission-queue worker terminates abruptly; client retries create duplicate records.

**Question:** Which controls were missing?

**Guidance:** Graceful draining, queue acknowledgments, idempotency, durable receipts, and negative/concurrency tests. Patching cannot pass solely because pods return Ready.

### Scenario J — Vendor Has No Patch

A critical network appliance has a vulnerability; the vendor offers only a workaround and tentative schedule.

**Question:** Which status applies?

**Guidance:** AFFECTED + MITIGATED/exception (if controls and approvals are valid); never PATCHED. Track vendor progress, shrink exposure, plan replacement/patching, and reassess periodically.

### Scenario K — Patch Applied, Yet Monitoring Drops

The new rollout stops the Prometheus exporter, causing dashboard error rates to flatline.

**Question:** Can the gate PASS?

**Guidance:** Measurement evidence is missing; HOLD/NOT VERIFIED, verify synthetic monitors and telemetry pipelines, and never treat "0 errors" from a dead collector as evidence.

### Scenario L — Patch Eliminates CVE While Widening IAM Privileges

The new image runs under a service account granted read/write across all buckets to satisfy a new dependency.

**Question:** Can you conclude security improved?

**Guidance:** Look beyond CVE counts. Perform effective IAM reviews, least-privilege checks, negative tests, and risk tradeoffs; security invariant regressions may force halting the rollout.

## 42. End-to-End Patch Planning Practice

### Prompt

An LMS comprises:

- `submission-api`: 4 pods, 2 availability zones, Java/Spring Boot.
- `grade-worker`: 2 consumers writing results to PostgreSQL.
- `postgres-primary` and a cross-zone replica.
- `lms-dr` in a standby region running an old image.
- Container base image includes JRE; CI uses Gradle and a managed registry.

Security receives advisory **ADV-TRAINING-01** (fictional training ID) affecting `example-parser`. Scanners locate the package in `submission-api` and `grade-worker`. Business owners forbid exam disruption for the next 2 hours. The vendor provides a reviewed fix; no active exploitation evidence exists in this exercise scenario.

**Deliverable via documentation (no production execution):**

1. Map the asset/dependency inventory, including DR and workers.
2. Separate urgency-lowering vs. urgency-raising factors against the threat model.
3. Select the fixed version, verify source/vendor, and check the dependency graph.
4. Propose a maintenance/change window with business risk approval.
5. Design staged deployment, health gates, and stop conditions.
6. List targeted security retests, regression tests, and data/queue checks.
7. State rollback/forward-fix options if the patch breaks JSON parsing or DB writes.
8. Define sufficient closure evidence per finding.
9. Describe escalation criteria to emergency mode if credible exploitation emerges.

### State-Based Decision Diagram

```mermaid
flowchart TD
    VULN["Advisory + affected inventory"] --> EXP{"Active exploitation / urgent risk?"}
    EXP -- "Yes" --> EM["Incident + emergency change / containment"]
    EXP -- "No" --> NORMAL["Risk-based maintenance approval"]
    EM --> VERIFY["Trusted patch + targeted testing"]
    NORMAL --> VERIFY
    VERIFY --> PREF["Preflight: backup, compatibility, capacity, owner"]
    PREF --> CAN["Pilot / canary / progressive rollout"]
    CAN --> GATE{"Security + business health evidence met?"}
    GATE -- "No / missing evidence" --> HOLD["Pause / containment / rollback / forward fix"]
    HOLD --> VERIFY
    GATE -- "Yes" --> EXPAND["Expand to affected assets, including DR/worker"]
    EXPAND --> RETEST["Active runtime version + vulnerability retest"]
    RETEST --> COMPLETE{"Full scope verified?"}
    COMPLETE -- "No" --> GAP["Separate findings / exceptions with expiry"]
    COMPLETE -- "Yes" --> CLOSE["Assessor review + closure + monitoring"]
    GAP --> TRACK["Continue managing gaps, do not close unverified"]
```

**Diagram note:** Open findings **never auto-close** under exceptions; the final closure step covers verified scope only, while gaps stay tracked separately. Emergency paths must still uphold appropriate trust and security controls.

### Solution Hints

| Decision | Illustrative Choice and Rationale |
| --- | --- |
| **Asset scope** | Include API, `grade-worker`, DR images, and build/runtime dependencies. |
| **Risk** | If upload paths are reachable and parse untrusted files, exposure outranks test-only libraries. |
| **Timing** | Business/security owners weigh patch windows around exams and interim mitigations. |
| **Build** | Update dependency, inspect transitive graph, rebuild + SBOM/SCA/image digest via trusted CI. |
| **Preflight** | Verify rollback images, DB/queue contracts, HA headroom, current SLIs, test users, owners. |
| **Staging** | Test valid/invalid uploads/parsing, cross-tenant denial, controlled malformed inputs, retries, SQL commits. |
| **Canary** | Ring with enough traffic/test transactions; never lower security checks for uptime. |
| **Rollout** | Update API/workers per compatibility and fault domains; verify in-flight jobs. |
| **Rollback** | Revert to vulnerable image only with risk/IR decisions and containment; prefer forward fixes when feasible. |
| **Evidence** | Advisory mappings, approved changes, target digests, running image IDs, targeted retests, negative security tests, SLIs. |
| **Long-tail** | Update DR images and Jobs/CronJobs, or log separate exceptions/owners/expiries. |

## 43. Patch Deployment Checklist: Before, During, and After Changes

### 43.1. Before Deployment

1. **Advisory/applicability:** fixed builds and affected products/versions verified?
2. **Inventory:** hosts, apps, workers, clusters, regions, DR, backups, and offline assets covered?
3. **Risk/urgency:** exploitability, exposure, business/CIA impact, and deadlines analyzed?
4. **Patch source:** vendor/source trust, artifact integrity, prerequisites, and support matrices checked?
5. **Change authority:** proper approvers, scope, maintenance/emergency policies, and comms in place?
6. **Dependencies:** JDK/driver/framework/DB/schema/protocol compatibility verified?
7. **Safety:** backups/restores, capacity, roll-forward/rollback, keys, and out-of-band access ready if needed?
8. **Test plan:** functionality, security invariants, targeted vulnerability, performance/HA, and data consistency covered?
9. **Health baseline:** SLIs, latency, errors, DB/queues, saturation, and telemetry health captured?
10. **Release artifacts:** CI, SBOMs, image digests, signing/provenance, and deployment permissions policy-compliant?

### 43.2. During Deployment

11. **Progressive rollout:** rings/waves chosen by fault domains, risk, and observable request volumes?
12. **Actual target:** exact image/package/firmware versions used, never mutable tags?
13. **Operator/audit:** logs record actors, timestamps, actions, affected scopes, and exceptions?
14. **Business journeys:** login/submissions/grading succeed, beyond mere process health?
15. **Security:** zero authz/TLS/crypto/audit bypasses; key negative tests pass?
16. **Capacity:** remaining nodes/quorum/queues/DB pools sufficient with zero data loss?
17. **Gates:** stop/hold/rollback triggers fire properly on missing monitoring, failed vulnerability retests, or 5xx spikes?
18. **Emergency:** if exploits/incidents arise, are IR escalation, containment, and comms active?
19. **Progress tracking:** partial/failed/skipped nodes/regions logged explicitly, never hidden in total percentages?

### 43.3. After Deployment

20. **Effective versions:** processes/kernels/pods/DB firmware verified running patched bits?
21. **Security retest:** vulnerable condition verified gone or mitigation proven active?
22. **Regressions:** authorization, data integrity, privacy, TLS, secrets, and business acceptance checked?
23. **Availability:** observation window, SLIs, latency, user complaints, logs, and alert quality reviewed?
24. **Recovery:** if rollback/restore occurred, new/old exposure and data reconciliations logged?
25. **Scope reconciliation:** any remaining long-tail workers, DR, offline endpoints, or cloud vendors?
26. **Finding closure:** tickets bound to exact release digests, asset IDs, retests, and assessor approvals?
27. **Exceptions:** residual risks have owners, expiries, and monitoring/contingencies?
28. **Evidence preservation:** reports leak no tokens/PII and meet retention/integrity rules?
29. **Future rollout prevention:** golden images/autoscaling templates/CI dependencies updated?
30. **Continuous assurance:** triggers set for new advisories, drift, rollbacks, scanner health, and recurrence?

**Brief conclusion:** Patch deployment succeeds when **the right fix runs in the right places and target risk is demonstrably reduced**, while preserving integrity, authorization, availability, and recoverability. When scope is incomplete, retests are missing, or vulnerable assets remain, conclusions must be **bounded, log findings/exceptions, and monitor**, never declaring absolute completion.

## 44. Reference Guidance

The documents below provide context for designing patch management and security assurance programs. In real-world use, verify **current standard editions, clause scopes, runtime/tool versions, and contractual/legal obligations**:

- **NIST SP 800-40 Rev. 4 – Guide to Enterprise Patch Management Planning:** guidance on risk-based patch programs, inventories, maintenance, and operational considerations.
- **NIST SP 800-53 / SP 800-53A:** controls/assessments for flaw remediation (e.g., SI-2), configuration changes (CM-3), vulnerability monitoring/scanning (RA-5), contingency/backups, and access/auditing within scope.
- **NIST Cybersecurity Framework (CSF):** connects governance, Identify, Protect, Detect, Respond, and Recover in risk management.
- **CIS Controls v8 – Continuous Vulnerability Management and Secure Configuration:** guidance on inventories, vulnerability remediation, and monitoring; check versions/implementation groups.
- **CISA Known Exploited Vulnerabilities Catalog:** signals vulnerabilities with known exploitation; associated directive deadlines may apply only to regulated entities, not universally by default.
- **FIRST CVSS and EPSS:** severity signals and exploitation probability estimates; always pair with asset context, business impact, and source evidence.
- **OWASP ASVS and API Security Top 10:** requirements and negative tests for authn/authz, secure APIs, and post-patch security invariants.
- **OWASP Dependency-Check/Dependency-Track, CycloneDX, and SPDX:** tools/formats for library/SBOM management and vulnerability intel; evaluate coverage per artifact.
- **Spring Boot, Spring Security, Maven, and Gradle documentation:** version-specific dependency/plugin/runtime compatibility, security behaviors, build tests, and release workflows.
- **Kubernetes documentation:** Deployments, rolling updates, readiness/liveness/startup probes, `PodDisruptionBudget`, node draining, and workload topologies; `rollout status` still requires business/security testing.
- **Vendor advisories for OS/JDK/DB/network equipment:** fixed package releases, support matrices, restart/reboot mandates, downgrade restrictions, and recommended procedures.
- **Cloud provider maintenance/shared-responsibility guidance:** patching managed services, guest OSes, node pools, backups/restores, failovers, and service-level duties.
- **SLSA/Sigstore/in-toto guidance:** provenance and integrity of updated artifacts; signatures/provenance require matching verifiers and trust policies.

Canary metrics, thresholds, code snippets, command examples, control/test IDs, and scenarios in this lesson are **teaching examples**, not certified production policies, evidence, or configs. Always inspect **vendor patch applicability, execution privileges, environments, testing limits, asset inventories, real data, and evidence quality**.
