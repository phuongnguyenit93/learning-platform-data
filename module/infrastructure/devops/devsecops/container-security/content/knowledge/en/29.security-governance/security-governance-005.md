# Metrics on Images, Patching, Privileges, and Response Times

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security from build and distribution through runtime.  
> **Chapter:** Security Governance  
> **Prompt:** Design and operate auditable governance metrics for **image security**, **remediation/patching**, **privileged workloads**, and **detection, response, and remediation times**.  
> **Principle:** Every ratio must specify its denominator, numerator inclusion criteria, scope, time window, evidence source, and accountable owner.

## 1. Learning Objectives and Opening Scenario

After this lesson, learners can:

1. Distinguish raw observation, metric, KPI, SLI, SLO, and SLA in container security.
2. Properly define **measurement units, denominators, numerators, snapshot/rolling windows, `UNKNOWN`/`N/A`, and owners**.
3. Join data from build/CI/registry/SBOM/scanner/signature to OCI digests, Kubernetes Pod UID/container ID/`imageID`, and service owners.
4. Compute scan coverage, SBOM coverage, provenance verification, unapproved image rates, and scan freshness without equating "scanned" with "clean."
5. Measure vulnerability exposure by **image digests, active container instances, and services** while avoiding double-counting the same CVE.
6. Identify patch-lifecycle timestamps: advisory/alert, triage, fix available, base/image rebuild, approval, deploy, and runtime readback.
7. Explain MTTD, MTTA, MTTC/MTTR, percentiles, overdue aging, and the significance of open tickets.
8. Measure `privileged`/root/`hostPath`/host namespaces/Linux capabilities/ServiceAccount-RBAC and policy enforcement accurately by layer, OS, and approved permissions.
9. Use security governance metrics to prioritize by exploitation evidence, data/IAM/ingress exposure, and patch availability.
10. Design dashboards displaying data quality, source freshness, audit traces, exception expirations, and risk owners.
11. Practice **offline or read-only** labs with `jq`/`kubectl` without altering production or creating privileged Pods.
12. Prove a "remediated" conclusion with evidence and runtime readback rather than CI status alone.

**Scenario:** A weekly report reads: "98% images scanned; 90% critical CVEs patched; 0 privileged Pods; 30-minute MTTR." Yet the registry inventory skipped old image digests in a standby cluster. CVE tickets were closed once CI built a new image even though rollout never ran. The script checked only `spec.containers[0].securityContext.privileged`, missing privileged init containers and `hostPath`. SOC calculated MTTR from ticket creation to acknowledgment rather than from alert to threat containment.

That report may be true for narrow queries yet **wrong for security decisions**. This lesson requires defining measurements clearly enough for another person to **recompute**, audit, and act accurately.

**Safety boundaries:** labs query metadata solely via existing RBAC or analyze synthetic data on the learner's machine; never read Secret payloads, mount runtime sockets, run suspected compromised images, or alter production to "make metrics look good."

## 2. Metric, KPI, SLI, SLO, SLA, and Evidence

| Concept | Meaning | Example |
|---|---|---|
| **Raw observation** | Raw value captured from tool/API | Pod status `imageID` with collection time |
| **Metric** | Function computed from data under a fixed definition | 44/50 active manifest digests hold fresh scans |
| **Indicator** | Measurement supporting interpretation of a state | Scan coverage rate by cluster |
| **KPI** | Metric tied to governance objectives | % of affected production services handled per policy |
| **SLI** | Variable measuring a specific quality level | % of advisories triaged within the allowed window |
| **SLO** | Internal target for an SLI over a period | Example target: ≥95% on-time triage |
| **SLA** | Contractual commitment and corresponding terms | Contractual incident response deadline |
| **Risk threshold** | Action threshold even when not an SLA | Zero unexcepted privileged apps tolerated |
| **Evidence** | Re-verifiable records with source and timestamp | Scanner report + DB version + digest |
| **Confidence** | Completeness/reliability of evidence | `VERIFIED`, `PARTIAL`, `UNKNOWN`, `CONFLICT` |

**SLO is not SLA.** The 95% threshold above is purely illustrative, not an industry standard. Organizations must approve targets based on threat/risk and coverage.

### 2.1. Ratio Formula

Let \(E(t)\) be the set of eligible assets at time \(t\), and \(P(t)\) be the set meeting the pass condition:

\[
\operatorname{coverage}(t)=\frac{|P(t)\cap E(t)|}{|E(t)|}\times100\%.
\]

The difficulty lies not in division, but in defining **eligible**, **pass**, and **time**. "Image" could mean registry repository, tag, OCI index, platform manifest, image config digest, newly built image, active instance, Pod, workload controller, or service. Never mix denominators.

Synthetic example: at 09:00 UTC a complete cluster inventory has 50 **unique active platform manifest digests**; 44 manifests have trusted scans with DB updated within 24h. Coverage = 88%. Of the remaining 6, 2 are unscanned and 4 cannot resolve reports (`UNKNOWN`). All 6 remain in the denominator; never compute `44/(44+2)` to hide unknowns.

**Zero denominator:** report `N/A`/`NO_ELIGIBLE_ASSETS`, never default to 100%.

### 2.2. Evaluation States

| State | Usage | Impact on Pass Rate |
|---|---|---|
| `VERIFIED_PASS` | Evidence confirms condition met | Enters numerator if eligible |
| `VERIFIED_FAIL` | Evidence confirms non-compliance | Denominator only |
| `UNKNOWN` | Eligible asset lacks evidence | Denominator only, plus gap report |
| `STALE_EVIDENCE` | Report exceeds freshness threshold | Not counted as currently passing |
| `NOT_APPLICABLE` | Excluded from control per product/policy with proof | Excluded from eligible; reported separately |
| `EXCEPTION_APPROVED` | Violates baseline yet risk accepted within scope/expiry | Never auto-converts to `PASS` |
| `CONFLICTING_EVIDENCE` | Sources disagree | Reconcile; never auto-pick the rosier source |
| `NOT_YET_DEPLOYED` | Release signed/built without runtime presence | Separate artifact gate from runtime adoption |

**Never** convert `UNKNOWN`/`INHERITED` into `PASS`. A tool lacking permission to inspect host/provider sources cannot conclude hardening.

## 3. Measurement Units and Asset Identifiers

| Unit | Identifying Key | When Used |
|---|---|---|
| Registry repository | Registry/account/repository | IAM, ownership, retention |
| Tag | Repository/tag and **observation time** | Release intent and tag auditing |
| OCI index | Registry/repo/index digest | Multi-architecture release identity |
| Platform manifest | Repo/manifest digest/platform | SBOM/scan per OS/architecture |
| Image config | Config digest | Engine local image metadata; **does not replace manifest** |
| CI build | Build run/commit/artifact digest | Provenance, builder trust, patch deployment |
| Workload controller | Cluster/namespace/controller UID | Release ownership and rollout |
| Pod | Cluster/namespace/Pod UID | Runtime snapshot and lifecycle |
| Container instance | Cluster/full CRI container ID/start-stop time | Process alert joins/restarts |
| Service | Trusted service catalog ID | Business risk, ownership |
| Finding | CVE/advisory + artifact/package + source/version | Ticket lifecycle |
| Remediation case | Ticket/change ID + affected scope | MTTA/MTTR, risk decisions |
| Exception | Exception ID + exact policy/asset scope | Approvals/expirations |

**Do not use tags as content identity:** tags are mutable. CI may sign an OCI index digest while runtime runs a platform manifest with a different digest; verify index membership rather than immediately assuming a mismatch equals supply-chain compromise.

### 3.1. Artifact Coverage Differs from Runtime Impact

- **Unique active digest coverage:** the same digest across 1,000 Pods still counts as 1 artifact.
- **Runtime instance coverage:** that digest may represent 1,000 container instances, reflecting operational exposure.
- **Service coverage:** one digest running across multiple services/tenants carries different blast radii and owners.
- **Workload controller coverage:** a Deployment with 10 Pods differs from one with 1 Pod; report both views.

Never pick whichever denominator yields a "greener" ratio. Report unique artifacts, active instances, and affected service counts together when all three inform decisions.

### 3.2. Multi-Container Pods and Historical Jobs

A Pod can contain regular, init, restartable init-container sidecars, and ephemeral debug containers. Each container carries its own image, `securityContext`, permissions, and runtime identity. Checking only the first container misses image and privilege exposure.

Container restarts usually change the CRI `containerID` even while Pod UID persists. Completed Jobs/Pods may be garbage-collected; the live API does not prove full history. Period metrics require historical snapshots and `FORENSIC_GAP` records for missing slices.

## 4. Auditable Data Architecture

```mermaid
flowchart TD
  CI["CI/build, base digest, provenance"] --> N["Normalize and join identities"]
  REG["Registry manifests, signatures, tag audit"] --> N
  SB["SBOM, scanner, VEX, vendor advisory"] --> N
  K8S["K8s/CRI imageID, Pod UID, controllers"] --> N
  IDM["RBAC/IAM, admission, PSS, RuntimeClass"] --> N
  SOC["Runtime events, CNI, process alerts"] --> N
  N --> Q["Validate freshness, accuracy, missing and conflicts"]
  Q --> M["Metric contract: units, numerator/denominator/window"]
  M --> D["Role-based dashboards and alerts"]
  M --> R["Finding/exception/owner/remediation ticket"]
  R --> VER["Approved fix, canary and runtime readback"]
  VER --> N
```

### 4.1. Timestamps That Must Be Stored Separately

- **Event time:** when the actual event occurred, e.g., process start/Pod start/advisory publication.
- **Collection time:** when the collector captured the API snapshot.
- **Ingestion time:** when the analytics/warehouse received the event.
- **Assessment time:** when the evaluator emitted `VERIFIED`/`UNKNOWN`.
- **Change/deployment time:** when rollout began, not necessarily when every Pod rotated.

A runtime alert at 10:00 might reach SIEM at 10:07; using ingest time as occurrence time breaks container-lifetime correlation and MTTD. Use UTC timestamps and track clock skew, out-of-order/dropped events, and retention.

### 4.2. Collecting Just Enough Metadata

Collectors should hold least-privilege `get`/`list`/`watch` RBAC—never `cluster-admin`. Never query `kubectl get secrets -o yaml` to compute governance metrics. Never pass Docker sockets or cloud IAM admin keys to collectors just "for visibility." Snapshot evidence requires ACLs/retention/redaction, sufficient metadata for hashing/custody where needed, and collector health monitoring.

**Every measurement must state what is unobservable.** If a disconnected cluster or provider-managed service does not expose Pod APIs, use the matching data source (task/revision/execution identity) or report `UNKNOWN`—never fake-merge it into the Kubernetes denominator.

## 5. Metric Contract: Defining Before Dashboarding

```yaml
# DESIGN TEMPLATE, not a Kubernetes API.
metric:
  id: active_manifest_scan_coverage
  displayName: "Scan coverage of active platform manifest digests"
  version: "1.0"
  unit: "percent"
  assetUnit: "unique platform manifest digest"
  eligiblePopulation: "running containers across approved cluster inventory"
  numeratorRule: "eligible manifests with trusted scan in freshness window"
  denominatorRule: "all active manifests, including UNKNOWN"
  excludedOnlyIf: "documented NOT_APPLICABLE"
  window: "UTC daily snapshot"
  freshnessPolicyRef: "approved-source-freshness-policy"
  sources:
    - kubernetes-container-status
    - oci-registry
    - scanner-evidence
  dimensions:
    - environment
    - cluster
    - architecture
    - serviceOwner
  unknownRule: "eligible UNKNOWN remains in denominator"
  owner: "platform-security"
  targetPolicyRef: "approved-security-slo"
  changeControl: "metric-definition-review"
```

This template is not a production policy and prescribes no universal thresholds. A Metric Contract should answer:

1. Whom does this metric help decide what?
2. Does the eligible asset population have a complete inventory?
3. What key uniquely identifies assets consistently across restarts/redeploys?
4. Which evidence types qualify for the numerator?
5. Is the window a daily snapshot, rolling 24h, or weekly cohort?
6. How are scanner/sensor/registry audit freshness windows governed?
7. Are `UNKNOWN`/stale/`N/A`/exceptions published separately?
8. Can historical cohorts be recomputed after vendor advisory updates?
9. Can users drill down from KPI to digest/Pod UID/ticket/owner?
10. Are definition versions/owners approved upon change?

**Never compare trends across two metric versions** if denominators or data sources changed without notice. A dashboard showing fewer CVEs because the scanner turned off is a **data-quality incident**, not a security improvement.

## 6. Minimum DevSecOps Container Security Metrics Catalog

| Category | Sample Metric | Question Answered |
|---|---|---|
| Inventory | Active artifact identity coverage | Do we know the image digest of every running workload? |
| Image | SBOM coverage by active digest | Do images have policy-compliant SBOMs? |
| Image | Scanner coverage and freshness | Did scanners check exact artifacts with fresh DBs? |
| Image | Signature/provenance verification coverage | Do artifacts have policy-verified origin/builders? |
| Image | Mutable tag/unapproved image usage | What share of workloads lack approved immutable digests? |
| Image | Base image EOL exposure | Are workloads running expired base/support branches? |
| Patch | Affected active instance/service rate | How many containers/services still run affected digests? |
| Patch | Fix available → verified rollout latency | How long from fix availability until all instances are clean? |
| Patch | Risk-tier on-time closure/overdue findings | Which risks are overdue and still exposed? |
| Privilege | Privileged container instance rate | Which app/init/sidecar/debug containers hold broad privileges? |
| Privilege | `hostPath`/host namespace/runtime socket exposure | Is unapproved host access present? |
| Privilege | High-risk RBAC permissions | Do identities exceed least privilege? |
| Policy | PSA enforce/policy exception coverage | Where is admission enforcement active? |
| Response | Detection/acknowledgment/containment/verification times | Are we detecting, responding, mitigating, and proving clean fast enough? |
| Response | Alert enrichment coverage | Do events include Pod UID/`containerID`/`imageID`/owner? |
| Governance | Expiring/overdue exceptions | Are risks accepted past limits? |
| Quality | Collector/scan DB/advisory freshness and `UNKNOWN` rate | Is telemetry trustworthy, and where are blind spots? |

There is no fixed set of "industry targets" for all metrics. Align on risk tiers, exposure, support contracts, collection capabilities, app ownership, and organization-approved SLOs.

## 7. Measuring Inventory and Image Identity Reliability

### 7.1. Rate of Resolving `imageID` to a Verifiable Digest

**Purpose:** know which exact artifact a container instance executes rather than reading current tags.

\[
\text{DigestIdentityCoverage} =
\frac{\text{active container instances mapped to a verified OCI artifact}}
{\text{total eligible active container instances}}\times 100\%.
\]

An instance enters the numerator when it has cluster identity + Pod UID + full container ID + raw runtime `imageID` + explicit digest-type mapping (index/manifest/config) to registry content or release provenance, with an evidence timestamp. A `sha256`-prefixed hash **does not itself** prove a signed index digest.

**Denominator:** all active container instances (regular/init/sidecar/ephemeral per scope), including unresolved ones—not only fully labeled Pods. Pending containers lacking runtime container IDs belong in a separate "declared workload image coverage" denominator rather than being silently omitted.

**Classification:**

| Label | Meaning |
|---|---|
| `VERIFIED_DIGEST` | Mapping backed by valid OCI/registry/CRI evidence |
| `RAW_IMAGE_ID_ONLY` | Has `imageID`, yet digest type or mapping is unknown |
| `DECLARED_REF_ONLY` | Knows only spec image; container hasn't started or lacks status |
| `UNKNOWN_INSTANCE` | Unable to read Pod/runtime instance |
| `NON_K8S_EXECUTION` | Uses provider task/revision identity; needs dedicated adapter |

### 7.2. Why Index/Manifest Mapping Impacts Security Governance

CI might sign multi-arch OCI index `I`; on amd64 nodes runtime pulls manifest `M-AMD`, while on arm64 it pulls `M-ARM`. If a metric checks only `imageID == I`, containers running platform manifest digests get falsely flagged "unapproved" or never enter the numerator.

A proper resolver must:

1. Use the signed release index digest from CI/registry.
2. Verify OCI index bytes and descriptors to prove `M` belongs to `I` for that platform.
3. Read runtime `imageID` and identify format per CRI/runtime.
4. Join by container/Pod/node architecture and timestamp.
5. Keep confidence `UNKNOWN` when evidence is incomplete.
6. Never strip prefixes or convert hashes without knowing the underlying object identity.

**Specifically:** local Docker image `.Id` typically maps to config identity, distinct from manifest/index; never use it as proof of signer trust.

## 8. Image Scanning Metrics: Coverage, Freshness, and Finding Status

### 8.1. Scan Coverage

\[
\text{ScanCoverage} =
\frac{\text{unique active digests with verified scanner results}}
{\text{unique active digests in scope}}\times100\%.
\]

A "verified result" must specify at minimum: artifact digest, scanner name/version, vulnerability DB snapshot/date, scan finish timestamp, platform/OS ecosystem, successful execution, and findings/limitations. A job exiting zero whose report lacks a subject digest should not count as `PASS`.

### 8.2. Scan Freshness

Two complementary measures:

- **Snapshot fresh coverage:** % of active digests with scans no older than the active threshold.
- **Scan age distribution:** P50/P90/P95/max hours from `scanTime` to `cutoffTime`, segmented by environment/risk tier.

\[
\text{ScanAgeHours}_i = \frac{T_{\text{cutoff}}-T_{\text{scan},i}}{3600}.
\]

Scanner DBs also need **separate freshness**: a scan run just now against a stale DB misses newly disclosed CVEs. An advisory published post-scan requires re-evaluating a "clean" verdict even though the image digest is unchanged.

### 8.3. Scanned Does Not Mean Clean

| Metric | Question Asked | Wrong If |
|---|---|---|
| Scan coverage | Has the image been scanned? | Numerator = zero CVEs |
| Scan freshness | Are results within the valid window? | DB age is ignored |
| Verified affected digest count | How many artifacts are truly affected? | False positives are mixed in |
| Critical affected service count | How many business services are exposed? | Counting CVE occurrences per package |
| Fix-available backlog | How many findings have vendor patches ready? | Clock starts at CVE publish ignoring fix availability |
| Vendor-backport reconciled | How many mismatches checked official advisories? | Blanket "ignoring" upstream version mismatches |
| Unknown/package inventory gap | How many images remain unassessed? | Dropping them from the denominator |
| False positive review latency | How fast are scanner-vendor conflicts resolved with evidence? | Suppressions have no expiration |

**Never compare package versions via raw string comparison:** Debian/Ubuntu, RPM/RHEL/UBI, and Alpine APK have distinct epoch/revision/backport semantics. NVD may list a higher upstream fixed version while the distro package already backported the fix. Patched-status metrics must rely on **vendor/release/package builds** and real artifacts.

## 9. SBOM, Provenance, Signatures, and Image Origin

### 9.1. Properly Scoped SBOM Coverage

\[
\text{SBOMCoverage} =
\frac{\text{active image digests with an SBOM bound to exact subject}}
{\text{total active image digests}}\times100\%.
\]

Yet "having an SBOM file" is not enough. Track **SBOM completeness indicators**: does it cover OS packages, language dependencies, copied native libraries, builder provenance/materials, per-platform differences, and scanner detection gaps?

A `scratch`/distroless image lacking a package database does not imply a complete SBOM or zero vulnerabilities. Report `SBOM_PRESENT`, `SBOM_SUBJECT_VERIFIED`, `SBOM_COVERAGE_INCOMPLETE`, and `UNKNOWN` separately.

### 9.2. Signature and Provenance Verification

Quality numerator criteria:

- OCI digest verified via content-addressed lookup.
- Image signature cryptographically verified against policy-approved trust roots/identities.
- Attestation subject matches image index/manifest per release model.
- Builder/source/workflow/materials satisfy policy (e.g., verified SLSA-style provenance).
- Signing identity unaffected by key compromise/windows under active risk policy.
- Results are timestamped/versioned rather than relying on a "verified" screenshot.

**Two distinct metrics:** `SignaturePresentRate` and `TrustedProvenanceVerifiedRate`. High first and low second still leaves a governance gap. A signed artifact can perfectly well carry CVEs or run with `privileged` runtime settings.

### 9.3. Approved Image Policy and Mutable Tags

- **Declared-by-digest rate:** % of Pod templates/tasks declaring `registry/repo@sha256:...` instead of mutable tags (unit: workload/container template).
- **Approved-runtime-image rate:** % of active instances running artifacts approved by registry/release policy with verified OCI mapping.
- **Unapproved/unknown image rate:** separate unapproved images from images lacking evidence.
- **Registry audit completeness:** are push/tag overwrite/delete/identity logs captured for the incident window?
- **Base image support exposure:** share of services running EOL base OS/runtimes or lacking security support per entitlement.

**Never treat a `:stable` tag pin as immutable.** Image tags can point to different digests at different times; historical mapping requires registry/CI auditing rather than reading current tags.

## 10. Counting CVEs and Risk Without Double-Counting

### 10.1. One CVE Generates Many Records

One CVE can appear across:

- Multiple package instances inside a single image.
- Multiple image digests sharing a vulnerable base.
- Multiple scanner tools or DB snapshots.
- Multiple containers/Pods running the same image.
- Multiple clusters and business services.

"CVE occurrences," "unique CVE IDs," "affected digests," "affected instances," and "affected services" **are not interchangeable**.

Synthetic example:

| Artifact | CVE | Active Instances | Service |
|---|---|---:|---|
| Digest A | CVE-X | 20 | `payment-api` |
| Digest B | CVE-X | 5 | `settlement-job` |
| Digest C | CVE-Y | 1 | `reporting` |

This yields **2 unique CVE IDs**, **3 affected image digests**, **26 affected runtime instances**, and **3 affected services**. If a scanner emits 4 records for CVE-X on Digest A, that does not represent 4 independent risks.

### 10.2. Risk Weighting Is Policy-Driven, Not an Objective Universal Formula

One approach uses risk tiers rather than pseudo-precise scores:

| Factor | Signal | Action |
|---|---|---|
| Exploited in wild | CISA KEV / vendor threat advisory | Prioritize incident/patch triage |
| Vulnerable code reachable | Internet-facing input, network path, enabled feature | Verify exploitability/runtime exposure |
| Privileges | root/`privileged`/`hostPath`/broad IAM | Prioritize due to blast radius |
| Data sensitivity | Production secrets/regulated data | Tighten owner, logging, and deadline rules |
| Fix availability | Vendor patched version/base digest ready | Trigger rebuild/deploy |
| Scanner confidence | Backport/vendor mismatch or SBOM gap | Manual verification; never auto-ignore |
| Compensating controls | Non-root/seccomp/`NetworkPolicy`/WAF/IAM | Reduces exposure; do not call "fixed" |
| Workload lifecycle | Short-lived completed Job | Assess historical impact; keep record |

**CVE severity does not equal exploitation evidence.** CVSS reflects vulnerability traits, CISA KEV flags known exploitation, and EPSS forecasts daily exploitation probability; none proves a workload was compromised.

### 10.3. Defining Open Findings by Cohort

An example `findingKey`:

```text
environment + serviceId + imageDigest + packageIdentity
+ vulnerabilityId + vendorAdvisoryScope + policyVersion
```

Findings from different scanners can reconcile into one finding with multiple evidence items. However, never merge two OS distributions/package builds if vendor status differs. If a new digest is patched while the old image still runs, the finding on old runtime instances **remains open**.

## 11. Base Image Lifecycle and Support-Channel Exposure Metrics

**States to distinguish:** image published, base vendor issues patch, app image rebuilt, registry published, GitOps desired state updated, live Pods run new digest, and historical Jobs previously exposed.

Recommended table of metrics:

| Metric | Denominator / Calculation | Meaning |
|---|---|---|
| Supported base coverage | Active app digests on supported base OS/runtime / active app digests | EOL risk |
| Base image update lag | Time from approved base digest availability → downstream app rebuild | Shared-base platform efficiency |
| Downstream adoption coverage | Services running fixed base/final artifact / affected services | Patch propagation |
| Old-base runtime share | Active instances with affected base lineage / affected-scope instances | Actual runtime exposure |
| Vendor no-fix exception count | Risk-accepted affected artifacts lacking vendor patch | Residual risk to track |
| Stale base provenance count | Active image digests lacking verified base material | Inventory blind spots |

When a vendor updates a base tag, workloads do not automatically pick up the patch. When CI rebuilds an app, running Pods do not automatically swap images. **Each transition has its own timestamp**—never report "runtime patched" prior to `imageID` readback.

## 12. Every Timestamp in the Remediation Lifecycle

### 12.1. Timeline

```mermaid
flowchart LR
  A["Advisory publish / vulnerability occurs"] --> B["Detection + ticket created"]
  B --> C["Triage and owner acceptance"]
  C --> D{"Fixed package/base available?"}
  D -- "Yes" --> E["Approved rebuild with new artifact digest"]
  D -- "No" --> M["Mitigation + monitored exception"]
  E --> F["Verify SBOM, scanner, signer and tests"]
  F --> G["Release/deploy approved digest"]
  G --> H["Runtime readback: all affected instances"]
  H --> I["Close with evidence and monitor"]
  M --> I
```

### 12.2. Measurement Milestones and Distinctions

| Timestamp | Event | Does Not Replace |
|---|---|---|
| `t_publication` | Vendor publishes CVE/advisory | When scanner detected it |
| `t_detect` | Organization detects/ingests finding | Vendor publication |
| `t_ticket` | Ticket created | Analyst triage |
| `t_ack` | Team/owner acknowledges receipt | Containment executed |
| `t_triage_done` | Status/risk/owner verified | Fix availability |
| `t_fix_available` | Vendor ships patched package/artifact | App image rebuilt |
| `t_base_approved` | Shared base verified/approved | Final app built |
| `t_app_rebuild` | CI builds new image digest | Production deployed |
| `t_release_approved` | Security/release gates PASS | Canary succeeded |
| `t_deploy_start` | Rollout started | All old Pods gone |
| `t_containment` | Immediate exposure effectively bounded | Vulnerable code patched |
| `t_runtime_verified` | Affected active scope free of old digest, with evidence | Historical compromise resolved |
| `t_case_close` | Owner approves closure and residual risk | Proof of zero data exfiltration |

Every milestone must record **UTC `eventTime`, source, asset/finding scope, and confidence** rather than substituting one ticket timestamp for every step.

### 12.3. Difference Between "Handling Time" and "Waiting for a Patch"

- **Time to triage:** `t_triage_done - t_detect`.
- **Ticket acknowledgment latency:** `t_ack - t_ticket`.
- **Vendor publication → detection lag:** `t_detect - t_publication`; can be negative/skewed if detected pre-publication, requiring policy rules.
- **Patch availability → app rebuild:** `t_app_rebuild - t_fix_available`.
- **App rebuild → runtime verified:** `t_runtime_verified - t_app_rebuild`.
- **Fix available → runtime verified:** `t_runtime_verified - t_fix_available`, measuring patch adoption.
- **Detection → mitigation/containment:** `t_containment - t_detect` when a containment event exists.
- **Detection → verified resolution:** `t_runtime_verified - t_detect`, when runtime-clean criteria are explicit.

Never subtract timestamps from different incidents/scopes or unnormalized timezones. A vendor fix published before the scanner ran produces negative "availability→detect" if definitions are sloppy; define valid semantics and render timelines clearly.

## 13. MTTA, MTTD, MTTC, MTTR, MTTV: Naming by Endpoint

### 13.1. Definitions That Must Not Be Mixed

| Internal Name | Stated Start | Stated End | Reflects |
|---|---|---|---|
| **MTTD** — Mean Time To Detect | Event/threat `occurredAt` or first observable time | Detection event generated/accepted | Detection capability; needs onset evidence |
| **MTTA** — Mean Time To Acknowledge | Alert/ticket `receivedAt` | Owner/on-call ack | Triage pickup speed |
| **MTTT** — Mean Time To Triage | Finding `detectedAt` | Triage decision/owner validated | Classification capacity |
| **MTTC** — Mean Time To Contain | Security event `detectedAt` or incident `declaredAt`, per policy | Exposure reduced via verified containment | Harm-limiting response |
| **MTTR** — Mean Time To Resolve/Remediate | Finding/incident start per metric contract | Verified remediation/incident resolution | Defined end-to-end handling |
| **MTTV** — Mean Time To Verify | Approved change `deployedAt` | Effective runtime/security readback PASS | Verification capability |
| **MTTP** — Mean Time To Patch | Vendor `fixAvailableAt` or `detectionAt` | Runtime `patchedAt` | Patch cycle; must state which start |

The acronym **MTTR** can mean *repair*, *recover*, *resolve*, or *remediate* across teams. Never compare MTTR numbers across two teams without matching contracts. An incident can also be contained yet not eradicated/recovered; keep clocks separate.

### 13.2. Example of Two Incidents with Identical Ack Yet Different Resolution

```text
Incident A
  09:00 alert detected
  09:05 acknowledged
  09:15 contained (access restricted)
  12:00 patched image deployed
  12:45 all runtime digests verified

Incident B
  09:00 alert detected
  09:05 acknowledged
  11:00 contained
  next day: fix unavailable, approved temporary mitigation
  resolution: OPEN / MITIGATED, not PATCHED
```

Both have 5-minute MTTA, yet MTTC is 15 minutes vs. 120 minutes. B lacks a verified remediation time; **never enter 0** for missing `t_runtime_verified`. If resolution policy accepts risk mitigation, mark *MITIGATED* with an exception rather than calling it `PATCHED`.

### 13.3. Without Source Event Time, Do Not Fabricate MTTD

Suppose a container was exploited at an unknown time; SOC sees the alert ingested at 10:07. You can measure `alert generation → analyst acknowledge`, yet **cannot** measure *compromise start → detection* without start-event evidence. Mark `MTTD=UNKNOWN` or an interval estimate with source confidence—never report "MTTD = 7 minutes" simply because SIEM ingestion lagged by 7 minutes.

## 14. Mean, Median, Percentiles, and Open Tickets

### 14.1. Why Mean Alone Is Insufficient

Suppose 5 resolved cases had durations (hours): `1, 2, 3, 4, 40`.

- Mean = \((1+2+3+4+40)/5 = 10\) hours.
- Median = 3 hours.
- Max = 40 hours.
- P90 depends on the percentile algorithm; state algorithm and sample size when reporting.
- One 40-hour case can carry major business impact even though "most finished fast."

Median represents the typical case, while P90/P95 expose slow tails; mean remains useful when explicitly specified. On small datasets, percentiles fluctuate widely—avoid false precision.

### 14.2. Never Ignore Unclosed Tickets

A dashboard querying only `status=closed` suffers from **survivorship bias**: hard cases still `OPEN` vanish from MTTR, making metrics look artificially healthy.

Display side by side:

1. Duration distributions **on the closed cohort**, with sample count.
2. **Open findings age** at cutoff, split by risk tier and scope.
3. Count of overdue `OPEN` + overdue mitigated exceptions.
4. % closed on time for cohorts with explicit start windows.
5. If using survival analysis/censored estimators, state clearly it is a statistical model rather than observed completed durations.

### 14.3. What Is Right-Censoring?

A ticket open for 30 days and still unresolved on report day only proves **its duration so far is ≥30 days**, not how long it will ultimately take. That is a *right-censored observation*; never plug 30 hours into completed MTTR or drop it from backlog aging.

A cohort mixing open and closed cases can use **time-to-event/survival statistics** if Analytics has the capability and clean data. Otherwise, reporting closed-cohort mean/median **plus** open-age/overdue counts is clearer and more transparent.

### 14.4. SLO Clocks and Business Hours

Two valid yet distinct clocks exist:

- **Wall-clock:** runs nights/weekends; appropriate for actively exploited or public production incidents.
- **Business-hours clock:** counts support hours per service contract; appropriate for lower-urgency workflows.

If a company SLA uses business hours while a dashboard uses wall-clock, note the difference. Never start the clock at "owner accepted" if policy starts at "detection," as that rewards delaying ticket acknowledgment.

## 15. Container and Pod Privilege Metrics

### 15.1. Defining Privileges by Layer

Avoid a single `privileged=true/false` column. Containers/Kubernetes involve at least:

- **Container privileged mode:** `securityContext.privileged: true` (Linux workloads), granting broad host access.
- **User identity:** running as root (UID 0) vs. non-root; container root **differs** from `privileged`, yet still warrants review.
- **Privilege escalation:** `allowPrivilegeEscalation` (Linux), setting `no_new_privs` semantics.
- **Linux capabilities:** additions/drops; `CAP_SYS_ADMIN` and others depending on threat model.
- **Host namespaces:** `hostPID`, `hostIPC`, `hostNetwork`.
- **Host filesystem/devices/sockets:** `hostPath`, device plugins, runtime sockets, raw disks.
- **LSM/seccomp:** `RuntimeDefault`/`Localhost`/`Unconfined` profiles, AppArmor/SELinux per OS/runtime.
- **Kubernetes API privileges:** ServiceAccount/RBAC/`ClusterRoleBinding`s.
- **Cloud IAM/workload identity:** cloud permissions, unrelated to Linux UID.
- **Network/data exposure:** public ingress/egress, secret mounts, sensitive volumes.

A `privileged: false` workload still poses host risk if it mounts the Docker socket or holds broad Kubernetes API rights. Running UID 0 does not equal `privileged: true`; keep the two measurements separate.

### 15.2. Privileged Container Instance Rate

\[
\text{PrivilegedInstanceRate}=
\frac{\text{active Linux container instances with effective privileged=true}}
{\text{eligible active Linux container instances}}\times100\%.
\]

If computing **declared privileged** from PodSpec, name it `DeclaredPrivilegedContainerRate` rather than calling it an effective runtime fact. PodSpecs undergo mutation/defaulting/admission, and container lifecycles require status correlation.

**Define OS scope properly:** Linux-specific controls do not share identical semantics on Windows containers. For Windows workloads, apply matching Windows security controls/classifications rather than silently dropping them from inventory.

### 15.3. Pod vs. Container Denominators Yield Different Rates

Suppose:

- Pod A has 1 non-privileged app and 1 privileged init.
- Pod B has 1 non-privileged app.
- Pod C has 1 privileged app and 2 non-privileged sidecars.

**Container-level:** `2 privileged / 6 total = 33.33%`.  
**Pod-level:** `2 Pods containing at least one privileged container / 3 Pods = 66.67%`.

Both ratios are mathematically valid yet **not interchangeable**. State clearly whether counting Pods or containers, and whether terminated init containers count under templates, active instances, or historical exposure.

### 15.4. Effective vs. Declared Non-Root

`runAsNonRoot: true` at Pod/container level is a guardrail indicator, yet does not alone establish the full runtime UID. Image `USER`, `runAsUser`, `securityContext` overrides, and runtime defaulting must follow exact semantics.

Reports should separate:

- **Explicit non-root intent coverage** (Kubernetes PodSpec/namespace policy).
- **Effective non-root process coverage** (runtime process identity telemetry where lawful/feasible).
- **Unverified UID coverage**.
- **Root workload exceptions** and justifications.

Never assume unset flag = root; conversely, never assume `true` guarantees app code cannot escalate.

## 16. HostPath, Host Namespaces, Seccomp, and Capability Metrics

### 16.1. Exposure-Vector Catalog

| Vector | Where to Detect | Notes |
|---|---|---|
| Privileged | Container `securityContext` | Include init/ephemeral and overrides |
| HostPID/HostIPC/HostNetwork | PodSpec | Cross-namespace/resource blast radius |
| `hostPath` | `spec.volumes[].hostPath` and `volumeMounts` | `readOnly` mount does not block host API abuse |
| Docker/containerd socket | `hostPath` paths, CSI/device injection, runtime evidence | Path string matching misses alternate mount paths |
| Elevated capabilities | Container `securityContext` add/drop | Exact capability names & OS semantics |
| Seccomp Unconfined | Pod/container `seccompProfile` and runtime | Defaulting/versions/Localhost profiles vary |
| Privilege escalation allowed | `allowPrivilegeEscalation` | Container-level; null requires evaluating effective defaults |
| Root UID | `securityContext` + image `USER` + runtime source | Never infer solely from `privileged=false` |
| Host ports | PodSpec `hostPort`/`hostNetwork` plus cloud firewalls | Ingress exposure context |
| Sensitive secret mounts | Pod/SA/secret references, RBAC | Never access secret contents |

### 16.2. Useful Metric Pairs

- **Unapproved host-exposure workloads:** workload controllers using `hostPath`/host namespaces/sockets **without an exception**.
- **Exposure with approved exception:** exact workloads holding valid exceptions—**never counted as pass**.
- **Unknown host-exposure scope:** workload classes lacking manifest/telemetry data.
- **Privilege policy drift:** resources moving from baseline to broader privileges outside approved changes.
- **Remediation verified rate:** % of violations fixed with readback config and runtime/functional tests.

System DaemonSets often hold high privileges for telemetry/CNI/CSI, yet must never leave scope. Assign a **separate risk tier, node placement, vendor image trust, service identity, owner, justification, and expiry**.

### 16.3. Caution with PSS/PSA

- Pod Security Standards include `Privileged`, `Baseline`, and `Restricted` profiles by Kubernetes version.
- Pod Security Admission uses namespace labels `enforce`, `audit`, and `warn`.
- `warn=restricted` and `audit=restricted` **do not block** admission; only `enforce` rejects within scope.
- A namespace with `enforce=restricted` does not prove existing Pods/CRDs/privileged exceptions are compliant or that networking/RBAC are secure.
- `readOnlyRootFilesystem` may be an org hardening policy and must not be assumed a mandatory PSS Restricted rule in every release.

Measure **`NamespacePSAEnforceCoverage`**, **`ExistingPodPolicyViolationRate`**, and **`ExceptionRate`** separately.

## 17. RBAC, ServiceAccount, Secrets, and Cloud IAM Governance Metrics

### 17.1. Do Not Count Role Names as Actual Permissions

A Role named `viewer` can still hold wildcard verbs/resources; a ServiceAccount can hold a cluster-wide `ClusterRoleBinding`. Conversely, omitting `serviceAccountName` on a Pod does not mean zero permissions—`default` typically applies.

A `HighRiskBindingCount` metric must define explicit threat indicators:

- Binding `cluster-admin` or equivalent rights to unapproved subjects.
- Wildcard `verbs`/`resources` and `escalate`, `bind`, `impersonate`, `secrets/get/list/watch`, `pods/exec`, or privileged-workload creation per policy.
- Namespace/cluster scope, aggregated roles, and policy exceptions.
- Reviewer verification vs. naive static candidate matching.

**Candidate high-risk** differs from **verified excessive privilege**. Assess duties, account ownership, and policy layers.

### 17.2. Sample Metric Contract

```text
Metric ID: unapproved_high_privilege_workload_identity_count
Unit: unique ServiceAccount identities in active workload scope
Key: cluster + namespace + ServiceAccount UID
Eligibility: SA referenced by active Pods/controllers
Risk rule: approved high-risk RBAC verbs/bindings and cloud IAM scope
Pass? no -- count verified unapproved findings, separately exceptions
Unknown: SA without complete bindings/identity mapping
Evidence: RBAC snapshot + cloud identity source + owner policy
Collection window: daily UTC
Owner: IAM + Kubernetes Platform
```

### 17.3. Never Measure Secrets by Reading Payloads

Measure secrets exposure via **metadata and policy**:

- **ServiceAccount token automount explicit-deny coverage** for workloads not calling the Kubernetes API.
- **Broad Secret RBAC grants** by identity/resource names and data classification.
- **Secrets encryption-at-rest policy coverage** via provider/KMS/config evidence.
- **Externally managed secret rotation timeliness** via metadata, never reading secret contents.
- **Expired/unknown credential exposure** via vault IAM/lease metadata where authorized.
- **Workload identity vs. static credentials** via approved sources.

Base64-encoded Kubernetes Secret `data` **is not encryption at rest**. Secret RBAC and KMS encryption are separate layers; never declare pass from one field.

## 18. Policy, Drift, and Exception Governance Metrics

### 18.1. Policy Gates Differ from Runtime Posture

| Layer | Metric | Limitation |
|---|---|---|
| CI static lint | % of templates passing policy tests | No proof production runs that template |
| Admission policy | % of API requests denied/warned per rule | Existing Pods may not be re-admitted |
| Namespace PSA | % of namespaces enforcing baseline/restricted per policy | Namespace ≠ compliant workloads |
| Runtime Pod inventory | % of current instances/templates meeting controls | Misses completed Jobs/historical drift without snapshots |
| Cluster baseline | % of applicable CIS/org controls with evidence | Tool profiles/versions and managed boundaries differ |
| Exceptions | Count/age/expiry/scope of approved deviations | Not `PASS`, and does not prove exploitation |
| Drift | Config changes outside GitOps/approved changes | Depends on audit coverage and reconcilers |
| Audit evidence | % of changes with actor/time/approval | Event sources/retention affect accuracy |

### 18.2. Count Exceptions; Never Scrub Them from History

Minimum exception record:

```yaml
# Illustrative record definition, not a Kubernetes resource.
securityException:
  id: SEC-EXC-LAB-001
  policyId: "workload-no-hostpath"
  cluster: "lab-cluster"
  namespace: "monitoring"
  controllerUid: "approved-controller-uid"
  imageDigest: "sha256:<approved-exception-subject>"
  reason: "supported node telemetry requires host filesystem data"
  compensatingControls:
    - "dedicated node placement"
    - "restricted RBAC and network egress"
    - "signed pinned agent image"
  riskOwner: "platform-security-owner"
  approvedBy: "authorized-risk-approver"
  expiresAt: "2027-01-15"
  status: "APPROVAL_REQUIRED"
```

`APPROVAL_REQUIRED` means unapproved. Never use this example as a live exception. If workload/image/host privileges change, re-evaluate scope. Display **overdue exceptions** alongside findings on dashboards rather than excluding them from denominators to inflate pass rates.

### 18.3. Exception Timing Metrics

- **Exception age:** duration from approval to cutoff.
- **Days to expiry:** remaining UTC days.
- **Overdue exception count:** exceptions past expiry awaiting review.
- **No-owner exception count:** risks lacking an accountable owner.
- **Rollover count:** renewals for the same risk/scope.
- **Reopen latency:** time from vendor fix/policy change to case reopening.

Never blindly treat all exceptions as bad; the goal is **knowing residual risk, rationale, compensating controls, and when to re-decide**.

## 19. Runtime Detection Coverage and Response-Time Accuracy

### 19.1. Detection Coverage Cannot Be Inferred from "Agent Installed"

Deploying Falco/Tetragon/eBPF or audit collectors does not prove full telemetry. Useful metrics:

| Metric | Numerator | Denominator |
|---|---|---|
| Sensor healthy nodes | Nodes reporting healthy/ready sensors with data flowing | Eligible nodes per OS/kernel/runtime |
| Runtime event enrichment coverage | Events resolving cluster/Pod UID/full container ID/`imageID`/owner | Eligible events at cutoff |
| Detection use-case test coverage | Controls/rules passing benign/authorized synthetic validation | Rules/scenarios approved for testing |
| Dropped event rate | Events dropped per sensor counters | Events processed + dropped, if supported |
| Alert routing coverage | Alerts routed to trusted service on-call | Alerts with in-scope workload owners |
| False positive decision latency | Time from alert to evidence-backed decision | Completed false-positive review cases |
| Mean triage time | Average `acceptedAt`-to-`triagedAt` across cases | Completed triage cases, plus open backlog |

Limitation: tool counters may miss certain lost events; host sensors may not inspect syscalls inside VM/gVisor sandboxes the same way as native containers. Document architecture-specific visibility, OS/kernel limits, event sampling, and collector health.

### 19.2. Defining Detection Lag and Response Lag

Sample event lifecycle:

```text
09:01:00Z  first observable risky behavior in workload
09:01:05Z  runtime rule event generated
09:01:12Z  SIEM receives event
09:02:00Z  alert case created
09:03:00Z  on-call acknowledged
09:07:00Z  triage verified
09:15:00Z  containment applied and observed
11:00:00Z  patched artifact created
11:45:00Z  new workloads effective and imageIDs verified
```

From this synthetic data:

- Sensor rule lag = 5 seconds if first observable time is trustworthy.
- Ingestion lag = 7 seconds.
- Case creation lag from event generation = 55 seconds.
- Case MTTA = 1 minute.
- Triage duration from case = 5 minutes.
- Containment time from case = 13 minutes; from first observable = 14 minutes (two distinct definitions).
- Verified remediation time from case = 2 hours 43 minutes; never use image `buildTime=11:00` as closure.

If first observable time is `UNKNOWN`, never fabricate MTTD from 09:01. All numbers above are illustrative, not measured systems.

### 19.3. Deleted Pods and Managed Runtimes

When Pods are GC'd or CronJobs exit quickly, late runtime events may lack live metadata. Keep historical mappings of `cluster + full containerID + Pod UID + start/stop window + imageID + ownerAtEventTime`. For Cloud Run/ECS Fargate/Azure Container Apps, do not demand Kubernetes Pod APIs; use service/revision/task/execution IDs and provider audit contracts.

If historical sources are absent, report **`FORENSIC_GAP`**—never attach a newer Pod/revision's metadata to an old event.

## 20. Data Reliability: Completeness, Freshness, Accuracy, Lineage

### 20.1. Data Quality Is Its Own KPI Family

| Quality Dimension | Measurement | Investigation Signal |
|---|---|---|
| **Coverage** | Assets with records / estimated eligible assets | Cluster offline, RBAC denied, namespace excluded |
| **Completeness** | Records containing mandatory fields | Missing `containerID`, digest type, owner |
| **Freshness** | Now − last successful observation | Stale scanner DB, registry API lag |
| **Correctness** | Samples matching authoritative sources | Current registry tags used instead of historical runtime |
| **Consistency** | Sources sharing identical UID/digest/timestamps | CI and runtime mapping conflicts |
| **Uniqueness** | Duplicate records per canonical key | Single CVE ticket opened by two scanners |
| **Timeliness** | Event-to-ingest/processing delay | Late SIEM data, webhook lag |
| **Historical retention** | Evidence still present for incident window | GC'd Jobs, expired audit TTLs |
| **Provenance** | Raw evidence + tool version + hash/ref | Unreproducible screenshot figures |
| **Ownership** | Assets with trusted owners/routes | Self-declared/untrusted team labels |

### 20.2. Two "Denominators" to Track

A collector might report `900/900` Pod records carrying an `image` field (100%), while cloud/scheduler inventory shows **1,000 Pods** because the collector missed one namespace. Thus:

- **Field completeness across collected records** = 100%.
- **Asset coverage vs. expected population** = 90%.

Publish both; showing only completeness while hiding asset coverage is misleading. If the expected population is unreliable, report **`DENOMINATOR_UNCERTAIN`** rather than presenting 90% as exact.

### 20.3. Missingness Is Not Random

If sensors systematically fail on Fargate/Windows/sandboxed runtimes, high-risk workloads remain permanently `UNKNOWN`. Check unknowns **by platform type, namespace, environment, risk tier, owner, and OS/architecture** rather than hiding blind spots inside one global percentage.

### 20.4. Replay and Source Disagreements

- A new CVE advisory flips the "affected" status of an **unchanged** image digest: historical data must re-evaluate against vulnerability DB snapshots.
- A registry tag repointed today does not retroactively change yesterday's Pod `imageID`.
- Deployment desired state and Pod observed `imageID` naturally diverge during rollouts/canaries.
- An amd64 scan report does not cover arm64 SBOMs/manifests if packages differ.
- A ServiceAccount display name is not a stable UID; RoleBinding grants can shift if recreated.
- Events ingested after Pod deletion must join by event time/lifecycle snapshot, not "current Pod of the same name."

**Decision rule:** when sources conflict, open a conflict record and owner review—never default to whichever source gives the best score.

## 21. Role-Based Dashboards: Same Data, Different Questions

### 21.1. Service Owner / App Team

Needs: active app/image digests, affected CVEs & fix availability, patch adoption, overdue cases, non-root/privileged/SA policies, signed release status, canary/compatibility tests, and deadlines.

Operational question: "Which releases need rebuild/rollout, who owns them, and has runtime fully left old digests?"

### 21.2. Platform / SRE

Needs: cluster/node/runtime inventories, `containerID`/`imageID` coverage, admission/PSS enforcement, `hostPath`/privileged DaemonSets, Kubelet/host hardening findings, CNI `NetworkPolicy` effects, old ReplicaSets/Jobs, and exceptions by node pool.

Question: "Which baselines drifted, and could a `securityContext` fix break DNS/storage/logging?"

### 21.3. Security / Vulnerability Management

Needs: KEV/exploited affected services, risk-weighted overdue items, scanner freshness, SBOM/provenance coverage, vendor backport reviews, EOL base exposure, exception aging, and missing ownership.

Question: "Which real risks remain unaddressed or accepted past limits?"

### 21.4. SOC / IR

Needs: alert enrichment/sensor health, ingestion lag, MTTD/MTTA/MTTC/verified resolution distributions, active incident status, false-positive reviews, and data/credential exposure investigations.

Question: "Are we detecting in time, routing properly, genuinely containing, and where is unverified blast radius?"

### 21.5. Leadership / Risk Committee

Does not need raw lists of thousands of CVEs. Needs:

- Tier-1 services with unmitigated exploitable vulnerabilities and trends.
- On-time remediation by risk tier **plus** open overdue backlogs.
- % of high-risk production workloads with enforced policies and exception aging.
- Artifact identity/SBOM/scan/provenance coverage alongside unknowns/freshness.
- Time from detection to containment/verified remediation with sample counts.
- Resourcing/plans to eliminate data quality gaps, EOL assets, and systemic root causes.

Never color a metric green when data is insufficient; explicitly show `N/A`, stale, and incomplete.

## 22. Dashboard Design: Drill-Downs and Anti-Misinterpretation Rules

### 22.1. Example KPI Table (Synthetic Figures)

| KPI | Value | Scope | Mandatory Context to Display |
|---|---:|---|---|
| Active image scan coverage | 88% | 44/50 manifests, 3 clusters | 4 `UNKNOWN`, 2 unscanned, DB freshness |
| SBOM verified coverage | 84% | 42/50 manifests | 8 missing/partial, platform breakdown |
| Trusted provenance | 80% | 40/50 active manifests | 10 unknown/failed signer controls |
| Privileged container share | 3.3% | 5/150 active Linux instances | 3 approved exceptions, 2 unapproved |
| High-risk service backlog | 7 | Unique active service risk cases | 2 KEV confirmed, 1 scanner conflict |
| Patch verified on time | 78% | Closed cohort under one risk tier | 6 open overdue, sample 18 cases |
| MTTA P50 | 4 minutes | Acked alert cases | 19 cases, P90, and unacked count |
| Verified remediation P50 | 8 hours | 12 completed cases | Open cases and cutoff clearly shown |
| Sensor coverage | 95% | 38/40 eligible worker nodes | Windows/sandbox blind spots |
| Exception expiry | 4 overdue | 32 approved exceptions | Owners and expiry dates |

**All figures are illustrative.** Never mark "met" without stating policy target and source. When clicking a KPI, drill-down must reach **canonical asset IDs, raw evidence refs, findings/tickets, and owners**—not screenshots.

### 22.2. Useful Charting Practices

- Line charts for **trends across identical metric versions** and sample windows.
- Stacked bars separating `PASS`/`FAIL`/`UNKNOWN`/`EXCEPTION` without merging.
- Histograms/box plots for durations, noting cohorts and censoring.
- Drill-down tables for workload/digest/ticket owners; avoid unreadable 20-slice pie charts.
- Facets by **environment, cluster, provider, OS, runtime, risk tier, and business owner**.
- "Source stale" or "coverage degraded" banners when pipelines fail.
- UTC dates or explicit timezones, avoiding mixed local times/weekly boundaries.

### 22.3. Why "Composite Scores" Are Risky

Some dashboards compute:

\[
\text{SecurityScore} = 0.4\cdot\text{ScanCoverage}
+0.3\cdot\text{PrivilegedFreeRate}
+0.3\cdot\text{PatchOnTimeRate}.
\]

This is an **arbitrary governance formula**, not an inherent measure of risk. A `privileged` `hostPath` Pod cannot be offset by 100% scan coverage. Any composite index must publish weights, policy/risk reviews, critical **hard stops**, and sources—and **never replace component metrics**. Many organizations prefer risk-tier traffic lights + critical exceptions + independent coverage metrics.

## 23. Data-Driven Prioritization Policy and Decision Criteria

### 23.1. Actions by Risk Level

| Scenario | Typical Decision | Closure Condition |
|---|---|---|
| Known exploited CVE in internet-facing app | IR triage/containment and urgent patch | Runtime verified + impact assessment |
| Base image EOL, no vendor fix | Migration/rebase + compensating controls | Supported runtime artifact verified |
| Scanner flags CVE yet vendor backport fixed | Reconcile vendor build/OS release | Scoped evidence; no global suppression |
| Unapproved `privileged`/`hostPath` app | High-priority platform review/containment | Privilege removed or approved exception, readback |
| Production image lacks provenance | Rebuild via trusted CI/signing | Subject/signer/source verified + deploy gate |
| 100% scan coverage yet sensor offline in cluster B | Data quality incident | Collector restored + historical gap captured |
| Patch built while old Pods still run | Rollout incomplete | All affected active instances verified/excepted |
| No owner for high-risk SA/`ClusterRoleBinding` | Escalate IAM/K8s Platform | Trusted owner + effective access decision |
| Exception expired | Reopen finding | Re-approval or remediation with evidence |
| Low MTTA, high MTTC | Investigate dependencies/on-call/tooling | Verified containment improvements and retests |

### 23.2. Never Auto-Kill Production on a Number Alone

High-risk signals require a decision owner, corroborating evidence, blast-radius assessment, and runbooks. Mass-deleting/restarting Pods can destroy forensic evidence and disrupt services while registry tags/image IDs remain unverified. Automation can enforce approved admission/release guardrails, yet should not run destructive actions from uncertain metrics.

### 23.3. Targets and Due Dates

Remediation deadlines must tie to **policy version, risk tier, severity/exploit evidence, service exposure, data classification, fixability, owner, and exceptions**. Track separate clocks:

- Triage deadline from detection.
- Mitigation deadline for actively exploited exposure.
- Patch deadline from fixed package availability or detection per policy.
- Verification deadline post-deployment.
- Reassessment deadline for no-fix/EOL cases.

**Never merge** clocks to stretch SLAs. Issues lacking vendor fixes may need immediate exposure reduction rather than waiting for patched images, while `MITIGATED` never equals `PATCHED`.

## 24. RACI, Cadence, and Metric Feedback Loops

### 24.1. Who Owns Each Layer?

| Activity | Responsible | Accountable | Consulted |
|---|---|---|---|
| Image/SBOM/provenance/scan inventory | AppSec/CI/Registry Platform | Security/Release owner | App/DevOps |
| OCI digest → Pod/runtime mapping | Kubernetes Platform/Telemetry | Platform owner | AppSec/SOC |
| Vendor CVE/fixed-status review | Vulnerability Management | Security lead | Base image maintainer |
| Base image patch publishing | Base Image Platform | Platform owner | App/Security |
| App rebuild, compatibility, rollout | App/Release/SRE | Service owner | Security |
| `privileged`/`hostPath`/PSA policy | Platform Security + App | Platform/Security owner | CNI/Runtime |
| ServiceAccount RBAC/cloud IAM review | IAM + Kubernetes Platform | Security/Service owner | Data/SOC |
| Runtime alert pipelines | SOC/Observability | SOC lead | Platform |
| Incident containment/timekeeping | IR/SOC/SRE | Incident commander | App/Legal/Data |
| Risk exception/expiry decisions | Security Governance + Risk Owner | Authorized approver | Platform/App |
| Metric definitions/data contracts | Data Analytics + Security | Security Governance owner | All data producers |
| Dashboards/quality SLOs | Analytics/Platform | Metric owner | SOC/App |
| Verified closure audit | Independent reviewer/Control owner | Service/Risk owner | GRC/Security |

Defining ownership is governance itself: a CI artifact owner is not automatically the alert on-call responder, and Pod labels can be user-edited—rely on trusted catalogs and `ownerAtEventTime`.

### 24.2. Reference Cadence, Not a Universal SLA

- **Near-real-time:** exploited CVEs/privilege drift/runtime alerts for high-risk tiers where telemetry supports.
- **Daily:** active image coverage, fresh scans, privilege exceptions, sensor/collector health.
- **Weekly:** aging backlogs, on-time closure, patch adoption, data quality gaps, root causes.
- **Monthly/quarterly:** EOL migrations, CI/provenance compliance, RBAC/IAM reviews, retrospectives, and SLO policy versions.

Match frequency to sources/cost/impact. Never promise real-time if watch/audit pipelines batch daily.

### 24.3. Meetings Are Not Just for Viewing KPIs

A productive review meeting answers: which findings need owners/decisions; which metrics lost reliability; which releases need canaries; which exceptions are expiring; whether recurring root causes exist in builds/PSA/RBAC; which incidents need follow-up evidence; and which policy targets need updates as environments/risks shift.

**Any KPI that drives no action or clear question** is likely a vanity metric and should be retired.

## 25. Pre-Publication Metric Verification Runbook

### 25.1. Preflight

1. Lock the UTC cutoff and scope of clusters/accounts/environments/risk tiers.
2. Select the Metric Contract version and query implementation release.
3. Check inventory sources/permissions and freshness; compare expected vs. observed assets.
4. Verify canonical keys, dedup/digest types, and event-time vs. ingest-time.
5. Compute numerator/denominator and explicit `UNKNOWN`/exception/`N/A` counts.
6. Verify start/end time metrics, closed vs. open tickets, timezones, and business-hours policies.
7. Spot-check sample services/digests against authorized raw scanner/CI/CRI/registry evidence.
8. Reconcile conflicts; never "fix" data by deleting inconvenient records.
9. Attach dimensions, sample sizes, date windows, exclusions, and risk policies.
10. Obtain reviewer/metric-owner approval before using summaries to drive policy changes.

### 25.2. When a Metric Suddenly "Improves"

Suppose scan coverage jumps from 80% to 100% overnight:

- Did a real scanner backlog catch up?
- Did the asset population shrink due to disconnected namespaces/nodes or RBAC errors?
- Did a chart switch denominators from active containers to registry images?
- Did a dedup/OCI digest resolver bug drop `UNKNOWN` records?
- Are scan DBs and result timestamps still fresh?
- Were `FAIL`/`UNKNOWN` records moved to exceptions or deleted?
- Did a CI release/policy change occur with reviewer approval?

**Require at least one data-lineage/evidence drill-down** before declaring any trend a genuine improvement.

### 25.3. When a Metric "Worsens"

- A new vendor advisory can legitimately raise findings even with unchanged image digests.
- Collector recovery can surface previously unmonitored assets, lowering scan coverage while **improving visibility**.
- Migrating from tags to digests can split artifact units and break trend continuity.
- A Kubernetes upgrade can change defaults/PSS semantics, surfacing new findings.
- Source latency/re-ingestion can spike duplicate cases.

Never penalize teams when honest measurement exposes more issues. Separate **security degradation** from **measurement improvement**.

## 26. Verifying Remediation Closure with Evidence, Not Ticket Status Alone

### 26.1. Four Gates to Keep Separate

```mermaid
flowchart LR
  A["Advisory/finding verified"] --> B["Fixed package/base artifact verified"]
  B --> C["Application release tested, scanned, signed"]
  C --> D["Desired deployment approved"]
  D --> E["Actual runtime imageIDs/policy readback"]
  E --> F["Incident impact/exception review and closure"]
```

| Gate | Evidence | Must Not Infer |
|---|---|---|
| Vendor fix exists | Official advisory/fixed build for distro/release | Running containers are patched |
| Fixed artifact built | SBOM/package check, CI provenance, signer | Release has rolled out |
| Deployment desired state | GitOps/Helm/task definition pins new digest | All old Pods/Jobs stopped |
| Runtime verified | Per-container `imageID` mapped to fixed artifact/platform | Historical exploit impact resolved |
| Incident closure | Timeline, audit/runtime/data/IAM assessment | Automatic solely from healthy Deployment |

### 26.2. Closure Record Template

```text
Finding/case ID: ...
Risk tier and policy version: ...
Service/owner/environment: ...
Affected image digest + OS/platform/package: ...
Vendor advisory/fixed build proof: ...
CI base/final digest, SBOM, scanner/signature/provenance evidence: ...
Change approval/canary/functional tests: ...
Controller/revision/task identity and actual runtime imageIDs: ...
Old ReplicaSets/sidecars/Jobs/traffic checked: ...
Containment status and incident impact: ...
Exception/residual risk (if any): ...
Start/end timestamps UTC per metric contract: ...
Verification source, reviewer and date: ...
State: PATCHED_VERIFIED / MITIGATED / EXCEPTION / PARTIAL / UNKNOWN
```

**`PATCHED_VERIFIED`** applies only when the exact scope has required runtime/image/policy evidence. For controlled no-fix exceptions, use **`MITIGATED`/`EXCEPTION`**, never "fixed." If Pods were deleted and historical evidence is missing, record the gap even when all active instances are clean.

## 27. Practice A — Computing Image Scan Coverage by Digest and Runtime Instances (Offline)

**Objective:** compute two distinct coverages from the **same table**, illustrating why multi-Pod images require both perspectives.

**Prerequisites:** `jq` on the lab machine, synthetic data, no registry/kubeconfig. Learners create `images-lab.json` in a personal directory.

### 27.1. File `images-lab.json`

```json
{
  "cutoffUtc": "2026-12-14T09:00:00Z",
  "images": [
    {
      "digest": "LAB-DIGEST-A",
      "service": "payments-api",
      "activeInstances": 20,
      "scanState": "FRESH",
      "sbomVerified": true,
      "provenanceVerified": true
    },
    {
      "digest": "LAB-DIGEST-B",
      "service": "billing-job",
      "activeInstances": 1,
      "scanState": "FRESH",
      "sbomVerified": true,
      "provenanceVerified": false
    },
    {
      "digest": "LAB-DIGEST-C",
      "service": "audit-agent",
      "activeInstances": 10,
      "scanState": "STALE",
      "sbomVerified": false,
      "provenanceVerified": false
    },
    {
      "digest": "LAB-DIGEST-D",
      "service": "legacy-reporter",
      "activeInstances": 2,
      "scanState": "UNKNOWN",
      "sbomVerified": false,
      "provenanceVerified": false
    }
  ]
}
```

`LAB-DIGEST-*` are synthetic tokens, not valid OCI SHA-256 digests. Never use them to verify real images.

### 27.2. Compute by Unique Digest and Active Instances

```bash
jq '
  .images as $i
  | ($i | length) as $digestTotal
  | ([$i[] | select(.scanState == "FRESH")] | length) as $freshDigests
  | ([$i[].activeInstances] | add // 0) as $instanceTotal
  | ([$i[] | select(.scanState == "FRESH") | .activeInstances] | add // 0) as $freshInstances
  | {
      uniqueDigestTotal: $digestTotal,
      freshDigestCount: $freshDigests,
      digestCoveragePercent: (
        if $digestTotal > 0 then 100 * $freshDigests / $digestTotal else null end
      ),
      activeInstanceTotal: $instanceTotal,
      freshInstanceCount: $freshInstances,
      instanceCoveragePercent: (
        if $instanceTotal > 0 then 100 * $freshInstances / $instanceTotal else null end
      ),
      staleOrUnknownDigests: [
        $i[] | select(.scanState != "FRESH") | .digest
      ]
    }
' images-lab.json
```

**Expected output:**

| Metric | Value |
|---|---:|
| Unique active digests | 4 |
| Fresh scanned digests | 2 |
| Unique digest scan coverage | 50% |
| Active container instances | 33 |
| Instances with fresh-scanned digests | 21 |
| Instance-weighted scan coverage | 63.64% (approx.) |
| Stale/unknown digests | C, D |

Both 50% and 63.64% are valid because **denominators differ**. Never call 63.64% "% safe products"; fresh scans do not mean zero CVEs.

### 27.3. Negative Tests

1. Change D's `scanState` to `FRESH` without scanner evidence → rate rises, yet **invalid in production**.
2. Drop D from JSON → unique digests becomes `2/3`, hiding unknowns; must report reduced asset coverage.
3. Mark C as `FRESH` despite timestamp past policy window → **violates freshness contract**.
4. Merge A/B because they share a hypothetical image tag → corrupts identity; content digests still differ.
5. Change A's `activeInstances` from 20 to 200 → digest coverage stays 50% while instance exposure shifts.
6. Add an image index and platform manifest as two independent objects for the same release → verify metric definition counts index vs. manifest to avoid double-counting.

**PASS:** explains denominators and why `UNKNOWN` stays in reports rather than being dropped to boost rates.

## 28. Practice B — CVE Counts, Affected Digests, and Services (Offline)

**Objective:** distinguish unique CVEs, per-artifact findings, and active runtime exposure while avoiding duplicate counts across two scanners.

### 28.1. File `findings-lab.json`

```json
[
  {
    "scanner": "scan-a",
    "cve": "LAB-CVE-X",
    "digest": "LAB-DIGEST-A",
    "package": "libdemo",
    "service": "payments-api",
    "activeInstances": 20,
    "vendorState": "AFFECTED"
  },
  {
    "scanner": "scan-b",
    "cve": "LAB-CVE-X",
    "digest": "LAB-DIGEST-A",
    "package": "libdemo",
    "service": "payments-api",
    "activeInstances": 20,
    "vendorState": "AFFECTED"
  },
  {
    "scanner": "scan-a",
    "cve": "LAB-CVE-X",
    "digest": "LAB-DIGEST-B",
    "package": "libdemo",
    "service": "billing-job",
    "activeInstances": 5,
    "vendorState": "AFFECTED"
  },
  {
    "scanner": "scan-a",
    "cve": "LAB-CVE-Y",
    "digest": "LAB-DIGEST-C",
    "package": "libother",
    "service": "reporting",
    "activeInstances": 1,
    "vendorState": "AFFECTED"
  },
  {
    "scanner": "scan-a",
    "cve": "LAB-CVE-Z",
    "digest": "LAB-DIGEST-D",
    "package": "libunknown",
    "service": "legacy",
    "activeInstances": 2,
    "vendorState": "UNDER_INVESTIGATION"
  }
]
```

### 28.2. Compute Counts

```bash
jq '
  [.[] | select(.vendorState == "AFFECTED")] as $a
  | ([$a[] | .cve] | unique) as $cves
  | ([$a[] | {digest, cve, package, service, activeInstances}] | unique) as $findings
  | ([$findings[] | .digest] | unique) as $digests
  | ([$findings[] | .service] | unique) as $services
  | {
      rawAffectedScannerRecords: ($a | length),
      uniqueCves: ($cves | length),
      uniqueArtifactPackageFindings: ($findings | length),
      affectedDigests: ($digests | length),
      affectedServices: ($services | length),
      activeInstancesCountedOnce: ([$findings[].activeInstances] | add // 0),
      underInvestigationRecords: ([.[] | select(.vendorState == "UNDER_INVESTIGATION")] | length)
    }
' findings-lab.json
```

**Expected output:** 4 raw affected scanner records, 2 unique affected CVEs, 3 unique affected artifact/package findings, 3 digests, 3 services, 26 active instances summed across the three artifact/service records, and 1 under-investigation record tracked separately.

**Critical limitation:** summing `activeInstances` avoids duplicates only in **sample data** structured by digest/service. In production, if one digest carries two CVEs/packages, summing per finding still **double-counts instances**; deduplicate on canonical container instance IDs or unique `(service, digest)` pairs when approximating exposure. Never blindly apply demo summation to real scanner output.

### 28.3. Negative Tests

- Change `scan-b` `vendorState` to `UNKNOWN`: never treat `scan-a` as "consensus" when real sources conflict.
- Add a second CVE to A: unique CVEs increase, yet active instance exposure does not automatically increase by 20.
- Give B the same CVE under a different distro release/vendor fix state: never merge vendor statuses by CVE ID alone.
- Remove D from source: under-investigation count drops due to missing data, not fixed vulnerabilities.
- Update image digest A to A2 in CI: never close runtime finding on A while Pods still run A.

**PASS:** does not report "5 CVEs" merely from 5 scanner records, and understands the scope of deduplication.

## 29. Practice C — Computing MTTA, Containment, and Verified Remediation on a Synthetic Timeline

**Objective:** show a single case has multiple clocks and an unverified-fix case must stay `OPEN`; do not use production SIEM APIs.

### 29.1. File `cases-lab.json`

```json
[
  {
    "caseId": "IR-A",
    "detectedAt": "2026-12-14T09:00:00Z",
    "ackAt": "2026-12-14T09:05:00Z",
    "containedAt": "2026-12-14T09:15:00Z",
    "runtimeVerifiedAt": "2026-12-14T12:45:00Z",
    "resolutionState": "PATCHED_VERIFIED"
  },
  {
    "caseId": "IR-B",
    "detectedAt": "2026-12-14T09:00:00Z",
    "ackAt": "2026-12-14T09:05:00Z",
    "containedAt": "2026-12-14T11:00:00Z",
    "runtimeVerifiedAt": null,
    "resolutionState": "MITIGATED_OPEN"
  }
]
```

### 29.2. Compute Minute Deltas with `jq`

```bash
# jq 1.6 generally supports fromdateiso8601 for UTC Z timestamps.
jq '
  .[]
  | . as $c
  | ($c.detectedAt | fromdateiso8601) as $d
  | {
      caseId: $c.caseId,
      ackMinutes: (($c.ackAt | fromdateiso8601) - $d) / 60,
      containmentMinutes: (($c.containedAt | fromdateiso8601) - $d) / 60,
      verifiedRemediationMinutes: (
        if $c.runtimeVerifiedAt == null
        then null
        else (($c.runtimeVerifiedAt | fromdateiso8601) - $d) / 60 end
      ),
      state: $c.resolutionState
    }
' cases-lab.json
```

**Expected output:**

| Case | MTTA | Detection→Containment | Detection→Verified Patch |
|---|---:|---:|---:|
| IR-A | 5 min | 15 min | 225 min |
| IR-B | 5 min | 120 min | null — `OPEN` |

Never convert IR-B's `null` to `0` or include it in completed remediation mean. Show it under **open backlog age** and mitigated state.

### 29.3. Negative Tests

- Replace `detectedAt` with ingestion time; metric name must change if no longer measured from detection event.
- Use non-UTC timezone without normalization; if source lacks offset, keep `UNKNOWN`.
- Set `runtimeVerifiedAt` earlier than containment due to bad data; flag invalid timeline rather than feeding negative durations into distributions.
- Close IR-B merely on "CI build succeeded"; without runtime readback it is still not `PATCHED_VERIFIED`.
- If incident is contained yet unpatched, report both containment completion and open remediation.

**PASS:** distinguishes "acknowledged fast," "contained fast," and "evidenced patched."

## 30. Practice D — Mean/Median and Open Backlog Age (Offline)

**Objective:** observe how mean MTTR across closed cases hides risk when large tickets remain open.

### 30.1. File `remediation-lab.json`

```json
{
  "cutoffUtc": "2026-12-14T12:00:00Z",
  "completedHours": [1, 2, 3, 4, 40],
  "openCases": [
    {
      "id": "OPEN-A",
      "detectedAt": "2026-12-10T12:00:00Z",
      "riskTier": "HIGH"
    },
    {
      "id": "OPEN-B",
      "detectedAt": "2026-12-14T10:00:00Z",
      "riskTier": "MEDIUM"
    }
  ]
}
```

### 30.2. Simple Calculation

```bash
jq '
  .completedHours as $x
  | ($x | sort) as $sorted
  | ($x | length) as $n
  | (.cutoffUtc | fromdateiso8601) as $cut
  | {
      completedCount: $n,
      meanCompletedHours: (
        if $n > 0 then ($x | add) / $n else null end
      ),
      medianCompletedHours: (
        if $n == 0 then null
        elif ($n % 2) == 1 then $sorted[($n / 2 | floor)]
        else (
          $sorted[($n / 2) - 1] + $sorted[$n / 2]
        ) / 2 end
      ),
      openAgesHours: [
        .openCases[]
        | {
            id,
            riskTier,
            ageHours: (($cut - (.detectedAt | fromdateiso8601)) / 3600)
          }
      ]
    }
' remediation-lab.json
```

**Expected:** `completedCount=5`, `meanCompletedHours=10`, `medianCompletedHours=3`. `OPEN-A` is 96 hours old and `OPEN-B` is 2 hours old; neither **counts as resolved**. Even with mean=10h, a `HIGH` case has remained unresolved for 96 hours.

### 30.3. Negative Tests

- Drop `OPEN-A` from dashboard because `status != closed` → creates survivorship bias.
- Put `OPEN-A`'s 96 hours into completed mean → assigns fake resolution time to a censored case.
- Report mean without median/open-age/risk tiers → hides tail risk.
- Compare against another metric using business hours without stating it → invalid comparison.
- Report P95 on 5 cases as highly precise → small sample needs context/algorithm.
- Change `cutoffUtc` to another day → open ages shift while completed durations stay fixed; always attach timestamps.

**PASS:** accurately computes mean/median and separately reports `OPEN` backlog by age and risk tier.

## 31. Practice E — Kubernetes Runtime `imageID` Inventory (Read-Only)

**Objective:** inspect exact active image identities *per container instance* before computing scan/provenance/patch metrics.

**Prerequisites:** `kubectl` and `jq`, `get`/`list pods` permission in an **authorized lab namespace**, no admin needed. If Forbidden or no Pods exist, record `NO_DATA / RBAC_GAP` and use offline labs instead.

### 31.1. Cluster Context Preflight

```bash
kubectl config current-context

ns="governance-lab"

kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

Record cluster identity/environment/UTC time from the organization's trusted inventory. Never include kubeconfigs or raw access tokens in lab sheets.

### 31.2. Extract Regular/Init/Ephemeral Container Identities

```bash
ns="governance-lab"

kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.status.containerStatuses // [])
        | map(. + {"_type":"regular"}))
      + (($p.status.initContainerStatuses // [])
        | map(. + {"_type":"init"}))
      + (($p.status.ephemeralContainerStatuses // [])
        | map(. + {"_type":"ephemeral"}))
    )[]
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ._type,
      .name,
      (.containerID // "UNKNOWN_CONTAINER_ID"),
      (.image // "UNKNOWN_IMAGE"),
      (.imageID // "UNKNOWN_IMAGE_ID"),
      (.restartCount | tostring)
    ] | @tsv
'
```

**Interpretation:**

- `status.containerStatuses` excludes init and ephemeral containers; inspect all three lists.
- A restart changes `containerID`, while Pod UID may remain constant.
- Runtime `imageID` may be an OCI manifest/config/reference depending on CRI implementation; never string-compare directly with CI index digests.
- Pending workloads lacking `containerID` fall outside the active-container-instance denominator yet belong in desired-workload coverage.
- Completed init containers can remain in status, so metrics must clarify **active instances** vs. **all containers ever started in the Pod**. Do not count completed inits as consuming CPU at cutoff.
- If a Pod was deleted, use historical snapshots by event/lifecycle time rather than substituting a newer Pod of the same name.

### 31.3. Additional Data Needed for Image Metrics

```text
cluster / namespace / Pod UID / snapshot UTC
container kind / name / full container ID / start-stop
raw image / raw imageID / CRI runtime version
OCI digest type and verified index membership
registry digest / SBOM subject / scan DB timestamp
signer and provenance verdict
trusted service owner / controller UID
UNKNOWN reason if mapping unavailable
```

**PASS:** distinguishes declared images, raw runtime `imageID`s, verified OCI digests, and scanner/provenance verdicts. Never claim "100% images signed" from `kubectl` output alone.

## 32. Practice F — Extracting Privilege Indicators from PodSpec, Preserving `false`/`null`

**Objective:** collect privilege metric evidence without mistaking `false` for `UNSET` and without omitting init/ephemeral containers. Never run a `privileged` Pod to test.

### 32.1. Read PodSpec Metadata

```bash
ns="governance-lab"

kubectl -n "$ns" get pods -o json |
jq '
  .items[] as $p
  | (
      (($p.spec.containers // [])
        | map(. + {"_type":"regular"}))
      + (($p.spec.initContainers // [])
        | map(. + {"_type":"init"}))
      + (($p.spec.ephemeralContainers // [])
        | map(. + {"_type":"ephemeral"}))
    )[] as $c
  | {
      namespace: $p.metadata.namespace,
      podUid: $p.metadata.uid,
      podName: $p.metadata.name,
      containerName: $c.name,
      containerType: $c._type,
      declaredImage: $c.image,
      privileged: (
        $c.securityContext.privileged |
        if . == null then "UNSET" else . end
      ),
      privilegeEscalation: (
        $c.securityContext.allowPrivilegeEscalation |
        if . == null then "UNSET" else . end
      ),
      runAsNonRootPod: (
        $p.spec.securityContext.runAsNonRoot |
        if . == null then "UNSET" else . end
      ),
      runAsNonRootContainer: (
        $c.securityContext.runAsNonRoot |
        if . == null then "UNSET" else . end
      ),
      capabilitiesAdded: ($c.securityContext.capabilities.add // []),
      capabilitiesDropped: ($c.securityContext.capabilities.drop // []),
      seccompPod: ($p.spec.securityContext.seccompProfile.type // "UNSET"),
      seccompContainer: ($c.securityContext.seccompProfile.type // "UNSET"),
      hostPID: (
        $p.spec.hostPID | if . == null then "UNSET" else . end
      ),
      hostNetwork: (
        $p.spec.hostNetwork | if . == null then "UNSET" else . end
      ),
      hostIPC: (
        $p.spec.hostIPC | if . == null then "UNSET" else . end
      ),
      hostPathMounts: [
        $p.spec.volumes[]? |
        select(.hostPath != null) |
        {name, path: .hostPath.path}
      ]
    }
'
```

**Why avoid `.privileged // "UNSET"`?** In `jq`, `//` returns the right-hand side whenever the left-hand side is `null` **or `false`**, turning `privileged: false` into `UNSET`. Use `if . == null` to preserve all three states (`true`/`false`/`UNSET`).

### 32.2. From Raw Flags to Governance Metrics

| State | Safe to Record | Cannot Yet Conclude |
|---|---|---|
| `privileged: true` | Declared privileged candidate | Full host impact or active exploit |
| `privileged: false` | Explicitly declared non-privileged | Absence of `hostPath`/socket/RBAC risks |
| `privileged: UNSET` | No explicit flag | Runtime privileged true or false without checking defaults |
| Pod `hostPID: true` | Host namespace exposure | Absence of business exception |
| `capabilities.drop: ALL` | Explicit drop setting | Absence of all other privileges |
| Pod seccomp `RuntimeDefault` | Declared default profile | Identical effective profile across every runtime |
| Container `runAsNonRoot` unset, Pod `true` | Potentially inherited non-root policy | Must evaluate precedence/version/OS before marking `FAIL` |
| Windows container lacking Linux seccomp | Linux-only control may be `N/A` | Windows security posture fully `PASS` |

### 32.3. Inspect Every Container Kind

A `privilegedPodCount` metric might define "Pod exposed if **any** regular/init/ephemeral container has `privileged: true`," whereas **active privileged container instances** must handle completed init containers separately. Report at least two views—**declared privilege policy exposure** and **runtime active instance exposure**—without swapping names for convenience.

**PASS:** preserves booleans faithfully, notes OS/runtime caveats, and marks unconfirmed effective states `UNKNOWN`.

## 33. Practice G — PSA, RBAC, and Controller Templates in Kubernetes (Read-Only)

**Objective:** inspect "intended policy" and "permission sources" without reading Secret contents or editing `ClusterRole`s.

### 33.1. Namespace Pod Security Admission

```bash
ns="governance-lab"

kubectl get namespace "$ns" -o json |
jq '{
  namespace: .metadata.name,
  uid: .metadata.uid,
  enforce: (.metadata.labels["pod-security.kubernetes.io/enforce"] // "UNSET"),
  enforceVersion: (.metadata.labels["pod-security.kubernetes.io/enforce-version"] // "UNSET"),
  audit: (.metadata.labels["pod-security.kubernetes.io/audit"] // "UNSET"),
  warn: (.metadata.labels["pod-security.kubernetes.io/warn"] // "UNSET")
}'
```

If `warn=restricted` and `enforce=baseline`, metrics must report Baseline enforced + Restricted warn, **not** Restricted enforced. Unset labels do not mean all admission policies are absent; external policy engines or provider defaults/exemptions may exist.

### 33.2. ServiceAccount Metadata and Current Identity Permissions

```bash
kubectl -n "$ns" get serviceaccounts -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      .metadata.uid,
      (
        .automountServiceAccountToken |
        if . == null then "UNSET" else tostring end
      )
    ] | @tsv
'

# Check permissions of YOUR OWN active account, without impersonation.
kubectl auth can-i get pods -n "$ns"
kubectl auth can-i get secrets -n "$ns"
```

These commands verify permissions without retrieving Secret data. `can-i` `yes`/`no` reflects only the active caller/context, not all ServiceAccounts. Unset SA automount involves defaulting/Pod-level overrides and does not prove tokens are mounted.

### 33.3. Namespace `RoleBinding`s If Permitted

```bash
kubectl -n "$ns" get rolebindings -o json |
jq -r '
  .items[] as $b
  | ($b.subjects // [])[]
  | [
      $b.metadata.name,
      $b.roleRef.kind,
      $b.roleRef.name,
      .kind,
      (.namespace // "-"),
      .name
    ] | @tsv
'
```

**Limitation:** `RoleBinding`s can reference `ClusterRole`s, and `ClusterRoleBinding`s can grant cluster-wide rights. If RBAC forbids listing `ClusterRoleBinding`s, record `INCOMPLETE_RBAC_EVIDENCE` rather than declaring all ServiceAccounts least-privileged.

### 33.4. Future Workload Image/Privilege Templates

```bash
# Run only if authorized to list the controller kinds below.
kubectl -n "$ns" get \
  deployments,statefulsets,daemonsets,jobs,cronjobs \
  -o json |
jq -r '
  .items[] as $o
  | (
      if $o.kind == "CronJob"
      then $o.spec.jobTemplate.spec.template.spec
      else $o.spec.template.spec
      end
    ) as $s
  | (
      (($s.containers // []) | map(. + {"_type":"regular"}))
      + (($s.initContainers // []) | map(. + {"_type":"init"}))
    )[]
  | [
      $o.kind,
      $o.metadata.name,
      $o.metadata.uid,
      ._type,
      .name,
      .image
    ] | @tsv
'
```

If a CronJob's future template still uses an old vulnerable image, **"current Pods patched" is insufficient** for future-deployment governance. Operator CRDs/revisions/provider tasks omitted here require dedicated inventory adapters.

**PASS:** separates declared policy/config from effective access/runtime and never turns denied permissions into `PASS`.

## 34. Practice H — Multi-Condition Policy Gate Without Fake "Overall PASS"

**Objective:** distinguish a service with valid artifacts plus a privilege exception from a fully compliant service, and prevent a `FAIL` finding from vanishing behind an `UNKNOWN` scan.

### 34.1. File `policy-gate-lab.json`

```json
[
  {
    "service": "public-api",
    "riskTier": "HIGH",
    "scanFresh": true,
    "provenanceVerified": true,
    "runtimeDigestVerified": true,
    "privileged": false,
    "exceptionValid": false
  },
  {
    "service": "node-monitor",
    "riskTier": "HIGH",
    "scanFresh": true,
    "provenanceVerified": true,
    "runtimeDigestVerified": true,
    "privileged": true,
    "exceptionValid": true
  },
  {
    "service": "legacy-reporter",
    "riskTier": "HIGH",
    "scanFresh": null,
    "provenanceVerified": false,
    "runtimeDigestVerified": false,
    "privileged": false,
    "exceptionValid": false
  }
]
```

These are **synthetic flags** without raw evidence. Production must populate flags from trusted scanner/OCI/CRI/admission/exception sources.

### 34.2. Evaluate Each Dimension

```bash
jq '
  .[]
  | {
      service,
      imageScan: (
        if .scanFresh == null then "UNKNOWN"
        elif .scanFresh then "PASS"
        else "FAIL" end
      ),
      provenance: (
        if .provenanceVerified == true then "PASS" else "FAIL" end
      ),
      runtimeIdentity: (
        if .runtimeDigestVerified == true then "PASS" else "FAIL" end
      ),
      privilege: (
        if .privileged == false then "PASS"
        elif .exceptionValid == true then "EXCEPTION"
        else "FAIL" end
      )
    }
' policy-gate-lab.json
```

**Expected output:**

| Service | Scan | Provenance | Runtime | Privilege |
|---|---|---|---|---|
| `public-api` | `PASS` | `PASS` | `PASS` | `PASS` |
| `node-monitor` | `PASS` | `PASS` | `PASS` | `EXCEPTION` |
| `legacy-reporter` | `UNKNOWN` | `FAIL` | `FAIL` | `PASS` |

Never report "`node-monitor` PASS privilege" despite its exception; track its risk owner and expiry explicitly. Never label `legacy` merely `UNKNOWN` to hide its two known `FAIL`s. **Multiple independent control verdicts** are safer than an opaque rolled-up status.

### 34.3. Negative Tests

1. Set `node-monitor` `exceptionValid=false` → privilege `FAIL`.
2. Set `public-api` `runtimeDigestVerified=false` → runtime `FAIL` even with scan/provenance `PASS`.
3. Flip null `scanFresh` to `true` because no scanner job exists → data-quality falsification.
4. Set `privileged=false` while adding a `hostPath` socket to the Pod → risk catalog still holds a finding unchecked by this demo.
5. For audit reports, attach exact policy ID/version/asset and evidence refs to **every dimension** instead of unsourced flags.

**PASS:** refuses to collapse exceptions into passes and explains mixed-status outcomes clearly.

## 35. Practice I — Calculating Exception Expirations and Re-Evaluation Triggers (Offline)

**Objective:** detect expired or unapproved exceptions and keep them visible outside "passing" denominators.

### 35.1. File `exceptions-lab.json`

```json
{
  "cutoffUtc": "2026-12-14T12:00:00Z",
  "exceptions": [
    {
      "id": "EX-A",
      "owner": "platform-team",
      "asset": "agent-a",
      "approved": true,
      "expiresAtUtc": "2026-12-15T12:00:00Z"
    },
    {
      "id": "EX-B",
      "owner": "app-team",
      "asset": "legacy-parser",
      "approved": true,
      "expiresAtUtc": "2026-12-10T12:00:00Z"
    },
    {
      "id": "EX-C",
      "owner": "UNKNOWN",
      "asset": "new-job",
      "approved": false,
      "expiresAtUtc": "2027-01-15T12:00:00Z"
    }
  ]
}
```

### 35.2. Check Approvals and Expiry with `jq`

```bash
jq '
  (.cutoffUtc | fromdateiso8601) as $cut
  | [
      .exceptions[]
      | . as $e
      | ($e.expiresAtUtc | fromdateiso8601) as $end
      | {
          id: $e.id,
          owner: $e.owner,
          daysUntilExpiry: (($end - $cut) / 86400),
          validAtCutoff: ($e.approved and $end > $cut),
          status: (
            if $e.approved == false then "NOT_APPROVED"
            elif $end <= $cut then "EXPIRED"
            else "APPROVED_ACTIVE" end
          )
        }
    ]
' exceptions-lab.json
```

**Expected:** `EX-A` has 1 day left (`APPROVED_ACTIVE`); `EX-B` is 4 days past due (`EXPIRED`); `EX-C` is unapproved despite a future expiry (`NOT_APPROVED`).

### 35.3. Production Exceptions Need More Than an Expiry Date

- Exact policy/control ID, finding ID, digest/controller/namespace/cluster scope.
- Business/risk owner, approver, and evidence.
- Compensating controls (IAM/network/node placement/monitoring) and passing tests.
- Source/version/date of approval.
- Change triggers: modified privilege set, new CVE/known exploit, new base/agent image, new cluster tenant.
- Renewal counts and renewal reasons.
- Re-open/overdue status and next action.

**Never** equate `approved` + unexpired = security configuration `PASS`. Exceptions remain visible in risk exposure and debt metrics.

## 36. Practice J — Joining Runtime Events with Container Identity Offline

**Objective:** practice telemetry enrichment quality and avoid attaching current Pod names or image tags to historical events.

### 36.1. File `container-lifetimes.json`

```json
[
  {
    "cluster": "lab-a",
    "podUid": "P-001",
    "containerId": "CID-01",
    "name": "app",
    "imageDigest": "IMAGE-A",
    "startTick": 100,
    "endTick": 199
  },
  {
    "cluster": "lab-a",
    "podUid": "P-001",
    "containerId": "CID-02",
    "name": "app",
    "imageDigest": "IMAGE-A2",
    "startTick": 200,
    "endTick": 299
  },
  {
    "cluster": "lab-b",
    "podUid": "P-999",
    "containerId": "CID-01",
    "name": "app",
    "imageDigest": "IMAGE-Z",
    "startTick": 100,
    "endTick": 299
  }
]
```

### 36.2. File `runtime-events.json`

```json
[
  {"eventId":"E1","cluster":"lab-a","containerId":"CID-01","tick":150},
  {"eventId":"E2","cluster":"lab-a","containerId":"CID-02","tick":250},
  {"eventId":"E3","cluster":"lab-b","containerId":"CID-01","tick":150},
  {"eventId":"E4","cluster":"lab-a","containerId":"MISSING","tick":250}
]
```

All timestamps here are synthetic ticks sharing one reference clock—**not** Unix epoch times or UTC timestamps.

### 36.3. Join on Cluster, ID, and Lifetime

```bash
jq -n \
  --slurpfile containers container-lifetimes.json \
  --slurpfile events runtime-events.json '
  $events[0][] as $e
  | [
      $containers[0][]
      | select(
          .cluster == $e.cluster
          and .containerId == $e.containerId
          and .startTick <= $e.tick
          and .endTick >= $e.tick
        )
    ] as $hits
  | {
      event: $e.eventId,
      matchCount: ($hits | length),
      podUid: (
        if ($hits | length) == 1 then $hits[0].podUid
        else "UNKNOWN_OR_AMBIGUOUS" end
      ),
      imageDigest: (
        if ($hits | length) == 1 then $hits[0].imageDigest
        else "UNKNOWN" end
      )
    }
'
```

**Expected:** E1→`P-001`/`IMAGE-A`, E2→`P-001`/`IMAGE-A2`, E3→`P-999`/`IMAGE-Z`, E4→`UNKNOWN`. Enrichment coverage = **3/4 = 75%** when requiring a unique match.

### 36.4. Negative Tests

- Drop `cluster`: E1/E3 share `CID-01` across clusters, matching 2 records.
- Drop lifetime and join on Pod UID alone: mixes up images after restarts.
- Insert two overlapping records for same cluster/`containerID`/tick: `matchCount=2` → `UNKNOWN_OR_AMBIGUOUS`, never pick one arbitrarily.
- Attach current image tag to E1: wrong whenever tags mutate and Pods swap images.
- Delete E4 from events: enrichment rises from 75% to 100% with **zero detection improvement**, merely hiding unknowns.
- If sensor events reach SIEM late, join on **event occurred tick**, not ingestion time.

**PASS:** separates insufficient data from evidence of "no anomalous activity."

## 37. Practice K — Exposing Denominator Drift When Dashboards Turn Green

**Objective:** spot when losing read access to part of the fleet makes percentages over collected records look artificially great.

### 37.1. File `dashboard-quality.json`

```json
{
  "cutoffUtc": "2026-12-14T09:00:00Z",
  "expectedActiveDigests": 10,
  "collectorObservedDigests": 8,
  "freshScannedObservedDigests": 8,
  "missingReason": "RBAC denied on one namespace",
  "sourceHealth": "DEGRADED"
}
```

### 37.2. Compute Both Ratios

```bash
jq '
  . as $d
  | {
      misleadingObservedOnlyPercent: (
        if $d.collectorObservedDigests > 0
        then 100 * $d.freshScannedObservedDigests /
             $d.collectorObservedDigests
        else null end
      ),
      estimatedFullFleetCoveragePercent: (
        if $d.expectedActiveDigests > 0
        then 100 * $d.freshScannedObservedDigests /
             $d.expectedActiveDigests
        else null end
      ),
      missingAssetCount: (
        $d.expectedActiveDigests - $d.collectorObservedDigests
      ),
      sourceHealth: $d.sourceHealth,
      missingReason: $d.missingReason
    }
' dashboard-quality.json
```

**Expected:** `misleadingObservedOnlyPercent=100`, `estimatedFullFleetCoveragePercent=80`, and `missingAssetCount=2`. **80% is only an estimate if `expectedActiveDigests` is trustworthy**; otherwise flag denominator uncertain.

### 37.3. Rules Blocking a "Green/Met" Status

A KPI must never be colored green `PASS` when:

- Source health is `DEGRADED` or a high-risk namespace is missing.
- The unknown fraction exceeds risk policy.
- Scan DB or collector data is stale.
- Metric Contract version changed while the dashboard plots a continuous trend.
- The OCI index/manifest resolver is down.
- A cluster/managed region has unsupported telemetry or audit retention gaps.
- Policies changed while compliance scores rely on cached results.
- Overdue exceptions are counted inside `PASS`.

Corrective action is **restoring visibility, assessing missing data, and re-running queries**—never shrinking denominators or dropping hard-to-measure clusters.

**PASS:** explains why 100% of observed data cannot represent 100% of the fleet.

## 38. Scenario Drill A — Dashboard Shows "100% Patched" While Old Images Still Run

### 38.1. Context

Vulnerability management receives an advisory for a CVE affecting a base-image package. Base platform ships a patched base, CI rebuilds the app image and signs digest `A2`. The GitOps PR merges. The dashboard reads `buildStatus=PASS` and `ticketStatus=closed` and displays "100% high-severity patched."

Yet inside Kubernetes:

- The Deployment template specifies `A2`.
- An old ReplicaSet still keeps Pods running digest `A1`.
- A CronJob template still declares `A1` and has not spawned a new Job yet.
- The service mesh sidecar runs a different image carrying a related CVE.
- Another managed-service region still serves traffic on an old revision.
- `A2` is a multi-arch OCI index; the fix inside the `arm64` manifest is unverified.
- Registry tag `stable` now points to `A2`, and the dashboard keeps no historical mapping.

### 38.2. Assessment Table

| Claim | Supported by Evidence? | Rationale |
|---|---|---|
| Vendor has a patch | Yes if official advisory matches distro/release | Does not mean app rebuilt |
| App image `A2` built | Yes if CI/provenance verified | Does not mean deployed |
| GitOps desired state changed | Yes from repo/rollout intent | Old workloads may remain |
| All production patched | **No** | `A1` remains on Pods/CronJob/revisions |
| `A2` fixed on `arm64` | **`UNKNOWN`** | Lacks platform manifest/package proof |
| `stable` tag now points to `A2` | Yes at observation time | Does not prove `A1` stopped running |
| Ticket closed within SLA | **Insufficient** | Clock end must be verified remediation/approved exception |

### 38.3. Required Decisions

1. **Reopen the case** or mark `PARTIAL` with explicit sources/owners.
2. Build provenance graph `B1→A1` and `B2→A2`; verify OCI index↔manifest links.
3. Enumerate all regular/init/sidecar/CronJob/DaemonSet/managed revisions in service scope.
4. Use runtime `imageID`/readback to pinpoint where `A1` still runs; never infer from tags.
5. Assess exploitability, KEV, ingress, secrets/IAM, and data impact; if urgent, incident commander approves containment.
6. Update CronJob/future templates, canary/roll out `A2`, and verify compatibility; never delete Pods arbitrarily to game KPIs.
7. Verify the `arm64` manifest carries the patched package per vendor advisory.
8. Record partially fixed cohorts and open exceptions if any workload cannot switch immediately.
9. Close `PATCHED_VERIFIED` only when approved live scope contains zero vulnerable `A1` and new releases carry full evidence.
10. Update the Metric Contract so `runtimeVerifiedAt`—not CI completion—ends the clock.

### 38.4. Metrics Before and After

| Metric | Before Dashboard Fix | After Fixing Definitions |
|---|---|---|
| Closed patch tickets | 100% | Never used standalone as patch verification |
| Artifact rebuilt/signed | 100% | Remains 100% for the artifact gate |
| Active affected instances | Hidden | Counts remaining `A1` by UID/region |
| Future vulnerable templates | Hidden | CronJob template count |
| Platform fix coverage | Merged `amd64`/`arm64` | Split metrics or platform breakdown |
| Fix available→runtime verified latency | Closed at CI time | Stays open until runtime readback |
| Unknown digest mapping | Omitted | `UNKNOWN` with owner/ETA |
| Risk-owner decision | Absent | Required for exceptions/containment |

**Lesson:** when measuring patching, the question is not "did we build a new image?"—it is **whether the affected runtime footprint remains or was verifiably replaced**.

## 39. Scenario Drill B — "Zero Privileged Workloads" by Filtering Exceptions Out of the Denominator

### 39.1. Context

A chart reports `PrivilegedPodRate=0%` because the team filtered out `system=true` namespaces and queried only the first regular container. In reality, a telemetry DaemonSet in `monitoring` mounts the host root and runtime socket using a ServiceAccount with a broad `ClusterRoleBinding`. Several nodes fail to report sensor health; the business owner sees a green dashboard and approves onboarding multi-tenant workloads onto the same node pool.

### 39.2. Why Is That Filtering Dangerous?

- "System namespace" does not mean privileged Pods **have zero blast radius**.
- ServiceAccount/RBAC can grant massive API power even when `privileged` is `false`.
- `hostPath` `/var/run/...sock` can expose the host daemon/API even when mounted `readOnly`.
- A legitimately privileged runtime agent may be a **necessary exception**, yet needs scope, vendor trust, node isolation, and event coverage.
- If collectors lose namespace access, a 0% rate reflects missing visibility, not health.
- Shifting to multi-tenancy can make the exact same privilege exception unacceptable.
- Counting Pods vs. container instances vs. controllers produces different ratios and must not be mixed.

### 39.3. Governance Plan

1. Define **declared privileged container rate** and **host-exposure controller count** separately.
2. Include system workloads in the denominator or report a complete "system" cohort **separately** rather than silently excluding it.
3. Audit all init/sidecar/ephemeral `securityContext`s, host namespaces, and `hostPath` mounts.
4. Review ServiceAccounts, bindings, token automount, cloud IAM, and network egress by privilege.
5. Verify image digests/provenance of the vendor telemetry agent; never trust official-sounding tags.
6. Assess node placement/tenant boundaries: do dedicated node pools or sandbox architectures exist?
7. If privileges cannot be reduced immediately, issue an exact controller/node-scoped exception with risk owner, expiry, and compensating controls.
8. Canary lower-privilege agent configurations while watching detection coverage/alert drops so hardening doesn't blind monitoring.
9. Post-change, read back controllers/Pods/runtime and app health rather than relying on GitOps PRs alone.
10. Present two numbers on dashboards: **unapproved high-risk exposure** and **approved exception debt**, both requiring review.

### 39.4. Discussion Conclusion

Whether a privileged agent is justified is a **security architecture/risk-owner decision**, not settled by "DaemonSet = system." Good governance dashboards clarify **whether the agent/sandbox can be swapped, how blast radius is bounded, when approval expires, and what evidence confirms it**.

## 40. Scenario Drill C — MTTR Drops After SIEM Loses Data

### 40.1. Context

A logging change drops runtime events across a group of nodes for 12 hours. SOC still receives alerts from healthy nodes—only simple incidents remain. Mean Time To Resolve drops from 8 hours to 3 hours. Management praises a "62.5% efficiency gain" and proposes cutting telemetry budgets.

Additional facts:

- Node sensor coverage fell from 98% to 70%.
- Alert enrichment missing Pod UID increased.
- A high-risk Job ran and was GC'd during the blind window.
- The open incident queue still holds 2 hard unclosed cases.
- SIEM computes MTTR solely on **closed cases**, omitting open-age.
- A delayed ingestion batch arrived after the weekly chart froze.

### 40.2. Metric Critique

| Factor | If Unreported | Risk |
|---|---|---|
| Sensor node coverage | 3h MTTR looks improved | Severe cases may go undetected |
| Missing Pod/container metadata | Image/owner unknown | Hidden routing and root-cause delays |
| Open overdue age | Closed-only cohort skew | Survivorship bias |
| Historical Job logs | Unknown blast radius | Cannot prove "zero impact" |
| Late event ingestion | Cases appear post-cutoff | Unreliable timelines/MTTD |
| Cohort size | 3 cases vs. 100 cases miscompared | Sample variance |
| Start/end definitions | Incident `detectedAt` vs. `acknowledgedAt` | "MTTR" changes meaning |
| Risk severity mix | Only low incidents remain | Mixing disparate cohorts |

### 40.3. Runbook

1. Freeze raw data/reports and metric version; flag the weekly dashboard **`DEGRADED_EVIDENCE`**.
2. Inspect collector permissions, node OS/runtime capabilities, dropped-event counters, and time skew.
3. Restore logging via change control—never weaken security flags to boost log volume.
4. Re-ingest/replay events where retention permits, preserving original `eventTime`.
5. Re-enrich Pod UID/`containerID`/`imageID` from historical snapshots; mark unrecoverable cases `FORENSIC_GAP`.
6. Recompute trends with corrected coverage/cohorts and annotate the data incident.
7. Display closed-case MTTR alongside open backlog age, unacked alerts, and sample counts.
8. Run data-impact/IR review for the blind-window Job rather than assuming no alerts = no activity.
9. Add tests/monitors for sensor availability/drops and dashboard quality gates.
10. Never cut telemetry budgets based on unrepresentative metrics.

### 40.4. Governance Lesson

**Duration metrics are meaningful only when detection and case-creation coverage are healthy.** A silent pipeline does not mean "less risk"; it can make KPIs look better while blinding teams to real incidents.

## 41. Production Checklist — Building Non-Misleading Container Security Governance Dashboards

### 41.1. Definition and Denominator Governance

- [ ] Every KPI has a Metric Contract ID/version, owner, decision goal, and approved sources.
- [ ] Numerator, denominator, and unit (image digest, Pod, container, service, ticket) are explicit.
- [ ] Observation windows, UTC cutoffs, and event/collection/ingest timestamps are separated.
- [ ] Snapshot vs. rolling window/cohort and business-hours vs. wall-clock policies are explicit.
- [ ] Denominators span production/staging/DR/regions/cloud providers per declared scope.
- [ ] Distinctions hold between registry tag, OCI index, platform manifest, image config, and runtime `imageID`.
- [ ] Cluster/namespace/Pod UID/full `containerID`/service ID/owner act as canonical keys.
- [ ] Images in regular/init/sidecar/ephemeral containers are included matching the metric's intent.
- [ ] Unscheduled/Pending workloads and completed Jobs enter proper populations or separate reports.
- [ ] `UNKNOWN`, `STALE`, `N/A`, `EXCEPTION`, and `CONFLICT` never auto-convert to `PASS`.
- [ ] Zero denominators report `N/A`, never 100%.
- [ ] Every query/source/aggregation change is versioned and annotated on dashboard trends.
- [ ] Dashboards drill down from KPI → asset/evidence/owner, not just static snapshots.
- [ ] Viewers know whether a metric reflects an **artifact gate**, **runtime gate**, or **incident process**.

### 41.2. Images and Supply Chain

- [ ] Active image digest identity coverage shows unresolved/unknown counts.
- [ ] OCI index↔platform manifest membership is verified when reconciling releases and runtime.
- [ ] Container runtime `imageID` is captured per instance/lifecycle rather than back-projecting current tags.
- [ ] Scanner reports bind exact subject digest, version, OS/architecture, and DB timestamp.
- [ ] Scan coverage and scan freshness are separate metrics.
- [ ] `SBOM_PRESENT` vs. `SBOM_SUBJECT_VERIFIED` vs. component coverage are distinct.
- [ ] Copied/static binaries and build-only materials are inventoried when required by risk models.
- [ ] Signature presence is separated from trusted signer/provenance verification.
- [ ] Base digest/source/CI run/builder/source commit are reconciled via provenance.
- [ ] Image publisher/registry/OS vendor support and EOL status are tracked.
- [ ] Registry mutable tags/push/delete audits and IAM/retention are verified.
- [ ] CVE/advisory severity and fixed status reconcile against vendor release/package builds.
- [ ] Backport-fixed packages are never evaluated via naive upstream string comparisons.
- [ ] In-the-wild/KEV/EPSS CVEs and workload exploitability are distinguished.
- [ ] Duplicated scanner CVE records are not counted as multiple independent incidents.
- [ ] Reports show unique affected digests, services, and active runtime instances together.
- [ ] Unknown image/scanner sources are treated as visibility risks.

### 41.3. Patching, Exceptions, and Residual Risk

- [ ] Fix available vs. base rebuilt vs. app rebuilt vs. deployed vs. runtime verified are separated.
- [ ] Every case tracks start/end timestamps, source, and timing confidence.
- [ ] SLO deadlines follow policy/risk tier, never owner convenience.
- [ ] MTTA, MTTD, MTTC, MTTR, and MTTV have explicit definitions and are never interchanged.
- [ ] Closed-case durations **and** open-case age/overdue/risk-tier counts appear together.
- [ ] Mean and median/P90 report sample sizes where meaningful; avoid over-interpreting tiny cohorts.
- [ ] Open cases are treated as right-censored, never 0 or completed durations.
- [ ] Vendor no-fix/EOL items carry mitigations, risk decision owners, and review deadlines.
- [ ] Exceptions specify exact asset/control/digest scope, approvals, expirations, and compensating controls.
- [ ] Expired/unapproved exceptions never count as approved exceptions.
- [ ] Exception backlogs stay visible in risk/tech-debt metrics rather than being dropped to boost pass rates.
- [ ] Releases pin digests and verify controlled CI rebuilds, scans/signatures/provenance/functional tests.
- [ ] Canary/rollback plans review compatibility, IAM, secrets, networking, and data.
- [ ] Post-deploy runtime `imageID` readback covers all active app/init/sidecar/revisions.
- [ ] Future CronJob/Job templates and legacy traffic/ReplicaSets are audited.
- [ ] Historical incident/data impacts are assessed independently of patch completion.
- [ ] Closure reviewer/owner/date, remaining gaps, and evidence refs are retained.

### 41.4. Privileges, Kubernetes, and IAM

- [ ] Privileged Pod rate differs from privileged container instance rate, with explicit numerators/denominators.
- [ ] Root UID, `privileged` flag, and `allowPrivilegeEscalation` are never collapsed into one field.
- [ ] Detection covers `hostPID`/`hostIPC`/`hostNetwork`, `hostPath`, and runtime sockets.
- [ ] Capability adds/drops, seccomp, AppArmor/SELinux, and `RuntimeClass` fit OS/runtime.
- [ ] Linux seccomp/capabilities are not applied verbatim to Windows workloads.
- [ ] `UNSET` `securityContext` fields evaluate defaults/inheritance rather than auto-passing/failing.
- [ ] PSA `enforce`/`audit`/`warn`, versions, and exemptions are separated.
- [ ] Policy-as-code CI/admission outcomes do not replace live runtime config verification.
- [ ] System DaemonSet exceptions document owners, node placement, signed images, and review dates.
- [ ] ServiceAccounts link to `Role`s/`ClusterRoleBinding`s and cloud workload identities where relevant.
- [ ] Role names or SA names never substitute for effective permission audits.
- [ ] Secret RBAC/KMS/rotation metrics exclude raw secret contents.
- [ ] Public ingress/egress/IAM/data class factor into privilege risk weighting.
- [ ] Admission/PSA/`NetworkPolicy` enforcement requires proof, not mere object presence.
- [ ] Controls blocking unauthorized privilege drift are tested and monitored.

### 41.5. Runtime Monitoring, Timing, and Data Quality

- [ ] Healthy sensor deployment is separated from actual event coverage.
- [ ] Sensor/platform gaps are reported by node pool/OS/runtime/namespace/risk tier.
- [ ] Runtime events carry cluster/Pod UID/`containerID`/`imageID`/owner enrichment where supported.
- [ ] Event occurred time differs from ingest time; time skew/late logs are tracked.
- [ ] Deleted/restarted Pods and short-lived Jobs have historical mappings or `FORENSIC_GAP`.
- [ ] Collector RBAC failures, API throttling, dropped events, and outages trigger dedicated alerts.
- [ ] Scan DB/vendor advisory/registry cache freshness is monitored.
- [ ] Denominator sources cross-check independent workload/asset inventories where feasible.
- [ ] Dashboards never display green `PASS` when source health is `DEGRADED` or unknowns exceed policy.
- [ ] Data quality incidents receive tickets, root-cause analysis, and query replay/historical corrections.
- [ ] Raw evidence enforces ACLs, redaction, retention, and pipeline auditing.
- [ ] No kubeconfig tokens, CI secrets, KMS material, or raw PII appear in KPI reports.
- [ ] Reviewers verify logic whenever metrics spike positively or sources change.
- [ ] Measurement reliability is separated from actual security posture.

### 41.6. Decision-Making, Operations, and Continuous Improvement

- [ ] RACI covers App/Platform/AppSec/SOC/IR/IAM/GRC/Data Analytics.
- [ ] KPIs drive owners/actions/deadlines rather than acting as vanity metrics.
- [ ] High-risk exploited/KEV incidents prioritize containment per authorized runbooks.
- [ ] Pods are never deleted/restarted solely to polish KPIs without security/change approval.
- [ ] SLOs differ from SLAs, both backed by policy sources and effective dates.
- [ ] Dashboards are role-based with enough drill-down for teams to remediate.
- [ ] Management reviews examine risk debt/exceptions/unknowns and telemetry quality.
- [ ] Periodic reviews prune unused metrics, track source/schema drift, and onboard new clusters/regions.
- [ ] Negative tests cover queries: missing namespaces, duplicated CVEs, late events, Pod restarts.
- [ ] Retrospectives/incident reviews feed improvements back into policies/CI/PSA/scans/telemetry.
- [ ] Non-image risks (host/kernel, cloud IAM, data breaches) remain governed separately.
- [ ] End-of-period summaries distinguish **`PATCHED_VERIFIED`**, **`MITIGATED`**, **`EXCEPTION`**, **`PARTIAL`**, and **`UNKNOWN`**.

## 42. Common Misconceptions to Eliminate

**"One image tag equals one immutable artifact."** False. Tags can be repointed; use digests and historical mappings.

**"All images scanned means zero CVEs remain."** False. Scan coverage differs from vulnerability and fix status.

**"Counting each CVE ID once suffices to understand blast radius."** False. One CVE can affect multiple digests/Pods/services and different package builds.

**"If a scanner sees no CVE today, the image was never affected."** False. Scanner DBs/advisories and inventory coverage evolve over time.

**"Scanner DB freshness doesn't matter if the scan just ran."** False. A fresh run against an old DB misses new advisories.

**"Distro patches always bump to the latest upstream version."** False. Backports create fixed package revisions inside older releases.

**"Having an SBOM file guarantees a complete inventory."** False. Copied/static binaries and unsupported ecosystems can be missed.

**"A signed artifact means it was built by trusted CI with no CVEs."** False. Verify signer/subject/source/builder/provenance separately; signatures do not prove vulnerability-free code.

**"OCI index digest and runtime manifest digest must match identically."** False. They are different objects requiring index membership mapping.

**"A new image in the registry means running Pods are patched."** False. Runtime `imageID`/rollouts/old revisions must be verified.

**"Deployment updated its image, so future CronJobs are surely updated."** False. Separate controllers/templates and historical workloads have independent lifecycles.

**"GC'd completed Pods carry no remaining risk."** False. They may have processed data/credentials during the vulnerable window.

**"90% scan coverage by image digests equals 90% by container instances."** False. One digest may run across thousands of instances.

**"Fewer open CVEs proves patching progress."** Not necessarily. Scanners may be down, exceptions rising, sources altered, or duplicates dropped.

**"`UNKNOWN` should be excluded from denominators for missing data."** False if eligible; report the data-quality gap.

**"Zero eligible assets means 100% coverage."** False. Report `N/A`/no valid denominator.

**"`privileged: false` means non-root with zero host access."** False. User identity, capabilities, host mounts, RBAC, and runtime sockets are distinct.

**"A Pod has one main container, so checking `containers[0]` suffices."** False. Init/sidecar/ephemeral containers hold separate images and privileges.

**"A privileged system DaemonSet can be completely hidden."** False. It may hold a justified exception yet still needs inventory and risk review.

**"Mounting the Docker socket with `readOnly=true` makes the API read-only."** False. The socket API can still permit mutating calls if authorized.

**"An unset `securityContext` field means runtime privilege is enabled."** Not automatically; evaluate defaults, Pod inheritance, and OS.

**"PSA `warn=restricted` enforces Restricted."** False. Warn and audit do not block admission.

**"Having a `NetworkPolicy` object restricts all traffic."** False. Requires CNI enforcement, accurate selectors, and network-path proof.

**"A Role named `viewer` guarantees zero sensitive permissions."** False. Inspect actual rules, bindings, and effective permissions.

**"The `default` ServiceAccount has zero permissions."** False. `ClusterRoleBinding`s can grant broad permissions to it.

**"Base64 Secrets are encryption-at-rest."** False. KMS/etcd encryption must be verified separately.

**"An acknowledged alert means the incident is contained."** False. MTTA differs from MTTC.

**"CI build completion finishes MTTR."** False if the contract requires verified runtime remediation.

**"Unclosed cases have 0 hours handling time."** False. They are open/right-censored and need separate aging.

**"Closed-case mean MTTR is enough."** False. Report open backlogs, medians/tails, and sample sizes/risk tiers.

**"You can compute MTTD without knowing when compromise began."** Without accurate onset evidence, record `UNKNOWN` or bounded estimates with caveats.

**"Installed sensors prove every syscall is observed."** False. Platform/kernel/sandbox visibility and dropped events impose limits.

**"When dashboards are green, data sources are surely complete."** False. Lost RBAC/namespaces shrink denominators and artificially raise pass rates.

**"An exception equals compliant."** False. It means risk accepted within scope/expiry, remaining debt.

**"A 24-hour SLO for all CVEs is a universal standard."** False. Each organization sets risk-tier policies; actively exploited flaws require situational containment.

**"A composite score offsets host privileged access with 100% scans."** Unsafe without hard-stop rules and risk reviews.

**"One perfect KPI proves overall container security is strong."** False. Images, hosts, workload identities, networking, runtime, and incident data all need layered verification.

## 43. Review Questions and Answers

1. **How does a metric differ from a KPI?** A metric is a defined measurement; a KPI is a key indicator tied to decision objectives.
2. **How do SLI and SLO differ from SLA?** SLI is the measured variable, SLO is an internal target, and SLA is a contractual service commitment.
3. **Why must every KPI have a denominator?** To define measurement criteria, eligible assets, and whether the ratio represents the target population.
4. **What should be recorded when the denominator is 0?** `N/A`/`NO_ELIGIBLE_ASSETS`, never defaulting to 100%.
5. **Does `UNKNOWN` belong in the coverage denominator?** Yes if the asset is eligible yet lacks evidence; also report the quality gap.
6. **Is an image tag an artifact identity?** No. Use OCI digests, plus timestamps for tag history.
7. **How do an image index and a platform manifest differ?** An index references platform manifests; each object has its own digest.
8. **Does a runtime `imageID` differing from a CI index digest prove tampering?** No. Inspect CRI formatting and OCI membership.
9. **How does scan coverage differ from scan freshness?** One measures presence of results; the other measures whether results and DBs meet policy freshness.
10. **Does a scanner `PASS` guarantee zero CVEs?** No; it depends on DB, detectors, vendor backports, SBOM coverage, and timing.
11. **Does `SBOM_PRESENT` equal `VERIFIED_SBOM_COVERAGE`?** No. Subject, packages/scopes, and platform must be verified.
12. **How does signature presence differ from trusted provenance?** Presence alone differs from verifying signer/subject/builder/source under trust policies.
13. **Why do multiple scanners easily double-count?** The same CVE/package/digest produces multiple records across tools/DB snapshots.
14. **How do you count one CVE affecting one image across 500 Pods?** One unique CVE/image finding, yet 500 affected runtime instances.
15. **What does CISA KEV provide?** Known-exploitation signals for risk prioritization—not proof a workload was exploited.
16. **Is EPSS forensic proof?** No, it is a probabilistic exploitation forecast model.
17. **How does fix-available time differ from patch-complete time?** Vendor fix release differs from app rebuild/deploy and runtime readback.
18. **Does a patched image in the registry mean runtime is patched?** No; Pods/managed revisions/tasks may still run old digests.
19. **Do vendor backports affect patch-status metrics?** Yes; evaluate against exact distro package versions/revisions and advisories.
20. **Is a CVE in a builder stage necessarily exposed at runtime?** No. It may be a separate build/supply-chain risk requiring analysis.
21. **What are the start and end points of MTTA?** From alert/case `receivedAt` to owner acknowledgment per Metric Contract.
22. **What does MTTC reflect?** Time until containment is executed and verified, not merely acknowledged.
23. **Does MTTR have one universal industry meaning?** No; resolve/recover/repair/remediate require explicit start/end definitions.
24. **How does MTTV differ from patch build time?** MTTV measures from change/deployment to verified runtime effectiveness.
25. **Can you calculate MTTD without knowing when the attacker started?** Not accurately; mark `UNKNOWN` or bound by evidence.
26. **How do mean and median MTTR differ?** Mean is sensitive to outliers while median shows the midpoint; both need sample counts and definitions.
27. **Why must open-case age be reported?** To prevent closed-only survivorship bias and expose unresolved debt.
28. **What is a right-censored case?** A case still open at cutoff whose final duration is only known to be at least the elapsed age.
29. **Can a business-hours clock replace a wall-clock?** Yes, if governed by published policy—never mix them in comparisons.
30. **How does a privileged container differ from root UID?** Privileged mode grants broad host power; root is a container process identity—they are distinct.
31. **Can a Pod have a privileged init container while its app is unprivileged?** Yes; inventory every container kind and historical state.
32. **Why do Pod-level and container-level privilege rates differ?** One Pod holds multiple containers; denominators count different objects.
33. **Does a `readOnly` `hostPath` socket eliminate risk?** No. High-privilege daemon APIs can still be invoked.
34. **Does PSA `warn=restricted` enforce?** No, it only warns; check the `enforce` label and live admission.
35. **Does an RBAC role name reveal its permissions?** No. Inspect rules, bindings, `ClusterRoleBinding`s, and aggregated roles.
36. **Does the `default` ServiceAccount always lack permissions?** No; inspect RBAC and workload identities.
37. **Should an exception count as `PASS`?** No; it is time/scope/owner-bounded accepted risk reported separately.
38. **Can a collector losing namespace access artificially inflate coverage?** Yes; the denominator shrinks, requiring independent inventory checks.
39. **What does runtime alert enrichment require?** Cluster/Pod UID/full container ID/lifetime/`imageID`/owner and event time where supported.
40. **When can remediation close as `PATCHED_VERIFIED`?** When the new fixed artifact/trust and all affected active scope have policy-compliant runtime readback, with gaps/impacts/exceptions governed.
41. **Why retain historical snapshots for Jobs?** Jobs/Pods may be GC'd before alerts arrive, yet historical impact persists.
42. **What dashboards serve leadership best?** Tier-1 risk, overdue verified issues, exception debt, source quality, patch/containment lag, and accountable owners.
43. **What to do when scanner and vendor statuses conflict?** Review distro/release/package build/advisory and confidence, reporting `CONFLICT` instead of global suppression.
44. **When a metric suddenly turns "greener," what should you ask first?** Source health, scope/denominator, freshness, query version, and missing assets.
45. **What is the ultimate goal of governance metrics?** Prioritizing, approving, and verifying real risk reduction using reproducible evidence.

### 43.1. Three Extended Critical-Thinking Questions

**Question A.** Scan coverage by unique image digests is 100%, yet one digest has a KEV exploit running on 5,000 Pods. Can we conclude "low image risk"? **No.** Coverage measures observability, not vulnerability status; evaluate affected instance/service exposure and risk priority.

**Question B.** A tool reports `privilegedPods=0`, yet lacks permission to read system namespaces. Is 0 valid? **Only for the observed scope**, not the full fleet; report `UNKNOWN` and a source coverage gap. Request data via authorized personnel rather than escalating privileges.

**Question C.** A CVE is detected at 08:00, fix available at 09:00, CI rebuilds at 10:00, app rolls out at 10:30, and full runtime readback finishes at 11:30. Under a `fixAvailable→verifiedRuntime` contract, what is the duration? **2 hours 30 minutes.** Never cut it short at CI 10:00.

## 44. Official References and Supporting Sources

> The references below support designing a measurement program, not verifying **a live KPI or CVE today**. In production, check actual product versions, paths, configurations, and access permissions. Never interpret general guidance as compliance certification.

### 44.1. Kubernetes, Containers/OCI, and Pod Policies

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image tags/digests and pull policies.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID, container statuses, and lifecycles.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged/Baseline/Restricted by Kubernetes/OS version.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce/audit/warn, versions, and exemptions.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Pod/container permissions, seccomp/capabilities.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles/Bindings/ClusterRoles and effective permissions.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload API identities and tokens.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Traffic policies and CNI enforcement.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit events/logs, retention, and payload considerations.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — Kubelet/CRI and runtime image metadata.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Index, manifest, config, and platform descriptors.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry content-addressed APIs.

### 44.2. Scanning, SBOM, Signing, Provenance, and Risk Signals

- [SLSA Framework](https://slsa.dev/) — Software supply-chain provenance.
- [in-toto Attestation](https://github.com/in-toto/attestation) — Attestation subjects/predicates.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Image/artifact signing and verification.
- [SPDX](https://spdx.dev/) — SBOM standard and component identity.
- [CycloneDX](https://cyclonedx.org/) — SBOM/component descriptions.
- [OSV](https://osv.dev/) — Package ecosystem vulnerability database.
- [GitHub Advisory Database](https://github.com/advisories) — GHSA and language dependencies.
- [NVD](https://nvd.nist.gov/vuln) — CVE/CVSS enrichment, not the sole source of fixed builds.
- [CISA Known Exploited Vulnerabilities](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — Known-exploited CVE catalog.
- [FIRST EPSS](https://www.first.org/epss/) — Exploitation probability forecasting, not forensic proof.
- [Debian Security Tracker](https://security-tracker.debian.org/tracker/) — Debian package/release fixes.
- [Ubuntu Security Notices](https://ubuntu.com/security/notices) — Ubuntu package/release advisories.
- [Red Hat CVE Database](https://access.redhat.com/security/cve/) — Product-specific CVE status/errata.
- [Alpine SecDB](https://secdb.alpinelinux.org/) — Alpine branch package vulnerability data.
- [Amazon Linux Security](https://alas.aws.amazon.com/) — ALAS advisories for Amazon Linux.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.

### 44.3. Telemetry, Indicators, and Incident Response

- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/) — Metric names, labels, and identity/cardinality considerations.
- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — PromQL semantics with query windows.
- [kube-state-metrics](https://github.com/kubernetes/kube-state-metrics) — Kubernetes API object state metrics and release-specific schemas.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — Version-dependent resource/process/container/Kubernetes attributes.
- [Falco Documentation](https://falco.org/docs/) — Runtime detection rules, events, and sensor constraints.
- [Tetragon Documentation](https://tetragon.io/docs/) — eBPF-based runtime observability.
- [NIST SP 800-61](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response lifecycle.
- [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) — Platform configuration baselines for hardening reference.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Kubernetes defense in depth.

**Prometheus note:** labeling by Pod UID/container ID/CVE/image digest can cause **high cardinality** and strain metrics systems. Keep aggregated KPIs in time-series backends while storing raw unique IDs/drill-downs in properly secured databases/warehouses. Never turn every event/Pod UID into unbounded labels without retention policies.

## 45. Capstone Exercise and Conclusion

### 45.1. Capstone Context

An organization operates two Kubernetes clusters: one on Linux/containerd and one managed cluster with restricted node-read permissions. There are 12 business services, 3 base image families, and several CronJobs. App teams use both immutable digests and mutable tags. Security just received a vendor advisory for a base package, and a privileged monitoring agent has an expiring exception. SOC reports shorter resolution times, yet one sensor node pool shows signs of dropped events.

**Task:** use **offline lab data or authorized read-only Kubernetes metadata** to produce an auditable "Security Governance Review." Create zero production resources.

### 45.2. Minimum Report Covers Four Views

**View 1 — Image security:** active unique digests vs. container instances, fresh scans, verified SBOM subjects, trusted provenance, base EOL, unknown/unapproved, affected images/services, multi-arch caveats.

**View 2 — Patch/remediation:** vendor advisory/fix availability, CI rebuilds, patch candidate subject digests, live runtime `imageID`s, old ReplicaSets/CronJobs/revisions, risk-tier deadlines, verified resolution times, open overdues.

**View 3 — Privilege/policy:** privileged container/Pod exposure, `hostPath`/runtime sockets, capabilities, PSA enforce vs. warn/audit, RBAC/ServiceAccount/cloud IAM, approved exceptions/expirations, and missing evidence.

**View 4 — Response/measurement quality:** MTTD/MTTA/MTTC/verified MTTR/MTTV with clock definitions, closed cohorts + open age, sensor health, enrichment coverage, ingestion delays, missing namespace/managed visibility, and data quality tickets.

### 45.3. Submission Template

```text
REVIEW_ID: ...
Environment/clusters/accounts in scope: ...
Cutoff UTC / snapshot versus rolling window: ...
Metric contract IDs/versions, numerator and denominator rules: ...
Image identity units and OCI index/manifest mapping: ...
Source systems, collection timestamps, tool/DB versions: ...
Data coverage/freshness/confidence: ...
Scan/SBOM/provenance/approved artifact KPIs: ...
Affected CVE/image instance/service KPIs and risk tiers: ...
Base/patch availability and runtime adoption timeline: ...
Privileged/hostPath/SA/RBAC/PSA/exception KPIs: ...
Detection/acknowledgment/containment/resolution clocks: ...
Completed-case statistics and open backlog age: ...
UNKNOWN/N/A/STALE/EXCEPTION/CONFLICT counts: ...
Top business risks and evidence references: ...
Decision/owner/change approval/target and review cadence: ...
Retest after remediation, new effective imageIDs/policy state: ...
Reviewer and signed-off residual risks: ...
```

### 45.4. Academic Rubric

| Criterion | Suggested Weight | Pass Condition |
|---|---:|---|
| Accurate metric definitions | 20% | Denominator/numerator/unit/timestamp/version explicit |
| Image & risk identity | 15% | Accurate OCI digest/SBOM/signing/scan/affected exposure |
| Patch timing & closure | 15% | Separates clocks, open cases, and runtime verification |
| Privilege & Kubernetes policy | 15% | Multi-container, host exposure, RBAC, exceptions |
| Data quality & false-green detection | 15% | Unknowns/stale/denominator gaps transparent |
| Action/ownership | 10% | Appropriate remediation/owners/risks/approvals |
| Evidence and safety | 10% | Re-verifiable; zero production mutation/data leaks |

Weights are strictly a **learning rubric**, not an "official" NIST/CIS/Kubernetes security score. Grade on **accuracy, transparency, and decision utility**, never rewarding pretty numbers.

### 45.5. Reviewer's Closing Questions

- How many active instances run **verified** artifacts vs. bare tags?
- Does a fresh scanner report with a stale DB count as fresh?
- Can a signed multi-arch image with an `unknown` `arm64` manifest receive a fleet-wide `PASS`?
- Given a critical CVE fix while a CronJob template holds the old digest, can the patch ticket close?
- For a privileged DaemonSet with an expired exception, is it a pass or debt?
- Given a good mean MTTR alongside very old open `HIGH` cases, can you report strong on-time remediation?
- If a collector lost a namespace leaving 100% scan coverage on observed records, can you claim 100% fleet-wide?
- Can a Windows service be graded identically as a Linux seccomp `FAIL`?
- Are separate timestamps proving `detection→containment` and `detection→patched`?
- Does this dashboard help teams **change the right actions** next period?

### 45.6. Core Conclusion

**A mature container security governance program does not try to manufacture green numbers; it builds metrics accurate enough to drive down risk.** A measurement is trustworthy only when it identifies **the right asset, right unit, right timestamp, right evidence, right unknown states, and right accountable owner**.

- **Images:** inspect real artifacts via digests and source/provenance without mistaking tags for content.
- **Patching:** track from vendor fix to new signed artifact **and verified runtime**, never closing tickets merely when an image hits the registry.
- **Privileges:** measure all container kinds, host/API/IAM exposures, and scoped exceptions rather than one flag.
- **Response times:** separate detection, acknowledgment, triage, containment, and verified remediation; report both closed cohorts and open aging.
- **Data quality:** keep `UNKNOWN`, stale, and sensor blind spots visible to prevent bad decisions from a "green" dashboard.

**Remember:** *There is no valid numerator when the denominator is wrong; no "patched" without runtime verification; no trustworthy MTTR when unclosed cases are ignored; and no sound risk governance when exceptions and blind spots vanish from dashboards.* This forms the foundation uniting image scanning, SBOMs, registries, Linux privileges, Kubernetes policies, secrets, runtime monitoring, and incident response in **`DEVSECOPS_CONTAINER_SECURITY`**.
