# Periodic Review of Threat Models and Hardening Baselines

## 1. Why Can a Threat Model Approved Last Year No Longer Be Accurate?

A payment platform uses Docker to build images and Kubernetes to run web, API, and database services. At the end of the previous quarter, the security team approved a threat model assuming: the API can only reach the internal database, Pods run non-root, images are scanned for CVEs before release, no `hostPath` exists, and ServiceAccounts are not granted cluster-wide privileges. Subsequently, the Platform team upgraded the CNI, added an egress gateway, enabled a service mesh, changed how secrets are provisioned, added an observability sidecar, and migrated one node pool to ARM64. Every change had its own ticket, yet no one updated the data-flow model, asset inventory, or approved hardening baseline.

During an audit, the assessment sheet still reads “Hardening complete”; however, in reality there may now be new egress paths, remounted tokens, a sidecar image using a mutable tag, Pod policies set only to `warn` mode, or new Nodes running a runtime configuration that differs from the baseline. These deviations do not necessarily mean an incident has occurred; rather, **the old threat model no longer fully describes the system**, and prior control conclusions do not automatically carry over to the new architecture.

This lesson belongs to the **Security Governance** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module: protecting containers across build, image scanning/SBOM, registry and distribution, Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. The direct topic is **“Periodic Review of Threat Models and Hardening Baselines”**—turning isolated technical measures into a governance cycle with owners, checkpoints, residual risks, and audit evidence.

> **Core principle:** A threat model and hardening baseline are **versioned hypotheses** about the system and its risks, not permanent safety certificates. Every material change must trigger an impact assessment; every control needs a status, scope, evidence, owner, expiration date, and re-verification condition.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Build a properly scoped inventory across container images, registries, CI, Kubernetes workloads, nodes, cluster control planes, and external integrations.
2. Document data flows, trust boundaries, actors, sensitive assets, entry points, and security assumptions.
3. Apply STRIDE and attack-path thinking to craft verifiable threat statements without conflating threat modeling with penetration testing.
4. Establish a review cadence and event triggers such as new CVEs, CNI/PSA/CRI changes, tenant onboarding, credential compromise, or supply-chain shifts.
5. Map threats to control objectives and reference standards such as NIST SP 800-190, versioned CIS Benchmarks, Kubernetes Pod Security Standards, and organizational security guidance.
6. Distinguish between **desired** baseline, **observed** configuration, **effective enforcement**, and **evidence freshness**.
7. Classify risk by likelihood/impact, confidence, blast radius, and control effectiveness; record risk acceptances with explicit expirations.
8. Design hardening reviews for Dockerfiles/images, Linux runtime capabilities/seccomp, namespaces/PSA, RBAC/secrets, registry admission, NetworkPolicy, and monitoring.
9. Run simulated labs using the Python standard library, review sample YAML, inspect read-only Kubernetes metadata, or run dry-runs on an authorized lab.
10. Write review records containing a threat register, control mapping, gaps, actions, test evidence, owners, deadlines, approvals, and reassessment conditions.

## 2. Distinguishing Threat Modeling, Hardening Baselines, Testing, and Governance

| Concept | Primary question | Output | Does not automatically prove |
|---|---|---|---|
| **Threat modeling** | What needs protection, who/what can act on it, and which attack paths could occur? | DFDs/trust boundaries, attack paths, threat register | That an attack has occurred |
| **Hardening baseline** | What is the minimum approved configuration? | Policy profiles, controls, versions, exceptions | That configurations are enforced |
| **Configuration assessment** | Where does actual state diverge from the baseline? | Findings/diffs by asset/time | That runtime has no bypasses |
| **Security validation** | Do controls actually block prohibited behavior? | Positive/negative tests, flow/admission/verifier evidence | That all attack paths are eliminated |
| **Continuous monitoring** | Are drift and anomalous events appearing? | Runtime alerts, SIEM, policy violations | No alerts = secure |
| **Governance review** | Who owns, accepts, or fixes residual risk, and when is it rechecked? | Decisions, owners, approvals, exception expirations | That risk has disappeared |

A control can achieve **CONFIG_PASS** yet fail **ENFORCEMENT_VERIFIED**. For instance, the Kubernetes API stores a `NetworkPolicy` while the CNI does not enforce it; one Deployment pins `seccompProfile: RuntimeDefault` while another privileged Pod can still compromise the host; an image signature is valid yet the signer is not on the production allowlist.

### 2.1. Integrating the Lesson into the DevSecOps Lifecycle

~~~mermaid
flowchart TD
  A["Inventory and architecture snapshot"] --> B["DFD, trust boundaries, assumptions"]
  B --> C["Threat scenarios and risk ranking"]
  C --> D["Versioned hardening baseline and control mapping"]
  D --> E["Evidence: config, admission, runtime and tests"]
  E --> F{"Controls effective and residual risk accepted?"}
  F -->|"No"| G["Remediate / mitigate / explicit exception"]
  G --> E
  F -->|"Yes"| H["Approved review snapshot and next due date"]
  H --> I["Monitor drift, CVEs, release and architecture triggers"]
  I --> B
~~~

**Time-bound loop:** Periodic reviews do not wait for a scheduled meeting to react to critical CVEs or active exploitation. Cadence is only a minimum baseline; architectural changes and incidents act as independent triggers.

## 3. Scope of a Container / Kubernetes Review

### 3.1. Scope Map

| Layer | Objects that must be reviewed | Example model shift |
|---|---|---|
| Source/CI | Repos, build runners, workflows, dependencies | Runner moves to a shared/untrusted pool |
| Build image | Dockerfiles, base digests, build tools, packages | Base image update and new compiler |
| Artifact evidence | SBOMs, signatures, provenance, CVE databases | Registry/attestation format changes |
| Registry/promotion | Repos, RBAC, TLS, replication, immutable tags | Mirroring to a new region/registry |
| Kubernetes control plane | API, admission, RBAC, audit, etcd, upgrades | Minor version upgrade; PSA labels change |
| Pod/runtime | SecurityContext, ServiceAccount, seccomp, LSM, volumes | Adding a privileged sidecar/hostPath |
| Node/host | OS/kernel, kubelet/CRI, runtimeClass, device mounts | Changing node OS or rootless runtime |
| Network | CNI, ingress, Service, east-west, egress, mesh | Enabling hostNetwork/dual-stack/egress proxy |
| Data/identities | Secrets, workload/cloud identity, DB, KMS | Token audience/TTL or Secret provider changes |
| Monitoring/IR | Logs, flow verdicts, runtime alerts, evidence retention | SIEM pipeline change or new sampling |

### 3.2. Asset Inventory Needs Just-Right Precision

~~~text
Asset ID:
Owner / business criticality:
Environment / cluster / namespace:
Workload type (Deployment, StatefulSet, Job, DaemonSet):
Image references and immutable digests:
ServiceAccount / cloud identity / secrets exposure:
Trust zone and ingress/egress/dependency flows:
Node / runtime / architecture and host attachments:
Security policy sources and exceptions:
Data classification / retention / residency:
Last configuration and runtime evidence date:
Review trigger / next review due date:
~~~

Never enter tokens, passwords, customer payloads, or private keys into the inventory. For images shared across multiple workloads, map **digest→running deployment(s)**; for Deployments with multiple containers, record every app/init/sidecar image digest.

### 3.3. What May Fall Out of Scope

A managed control plane or host node operated by a cloud provider does not mean “zero remaining risk”; document **shared responsibility**: which parts the provider handles, which namespaces/RBAC/workloads/networks the enterprise controls, and what evidence the provider supplies. Never claim the entire etcd/kernel was checked when the team lacks observability permissions.

## 4. Data Flows and Trust Boundaries

### 4.1. High-Level DFD

~~~mermaid
flowchart LR
  DEV["Developer / source control"] --> CI["Protected CI runner"]
  CI --> REG["OCI registry + signatures/SBOM"]
  REG --> K["Kubernetes cluster"]
  C["External client"] --> GW["Ingress / API Gateway"]
  GW --> W["Frontend Pod"]
  W --> API["Payment API Pod"]
  API --> DB["Payment DB / data zone"]
  API --> KMS["KMS / secret provider"]
  API --> OUT["Approved egress gateway"]
  SOC["SOC / SIEM"] -.-> K
  SOC -.-> GW
  subgraph Z["Workload trust zone"]
    W
    API
  end
~~~

This diagram is an illustrative model, not the user’s real topology. In an actual review, document protocols, credentials, data classes, mTLS/auth boundaries, expected source/target identities, and enforcement points on every edge. A single missing arrow in a DFD can hide a critical attack path.

### 4.2. Boundaries Requiring Verification

- Developer/laptop ↔ protected CI runner ↔ registry signing identity.
- Candidate OCI artifact ↔ verified/promoted artifact ↔ production admission.
- Internet client ↔ edge gateway ↔ private cluster Services.
- Tenant A namespace ↔ Tenant B namespace ↔ shared database.
- Pod namespace ↔ node host namespace, kubelet, CRI/containerd.
- Pod ServiceAccount ↔ Kubernetes API / cloud IAM / workload identity.
- Container writable layer/PVC ↔ KMS, secrets manager, and backups.
- Runtime telemetry ↔ centralized logging, incident storage, and retention.

### 4.3. Do Not Confuse Namespace Names with Network Boundaries

Namespaces do not isolate networks on their own; `NetworkPolicy` depends on CNI enforcement, matching-policy union behavior, and node/host exceptions. When a DFD marks a “tenant boundary” at a namespace, document evidence for RBAC, data isolation, and NetworkPolicy/mesh/backend authorization. Drawing dashed boxes on a diagram alone does not prove a boundary.

## 5. Threat Actors and Targets

| Actor / issue | Assumed capability | Targeted assets | Control area |
|---|---|---|---|
| Internet attacker | Exploits app/Ingress flaws, no cluster account | Data/API/availability | WAF, app auth, network, runtime |
| Malicious dependency | Code built/pulled from untrusted sources | Build runner, image integrity, secrets | SBOM, provenance, dependency controls |
| Leaked CI token | Can push/rewrite artifacts if overly broad | Registry/release trust | CI IAM, signing, immutable digests |
| Compromised workload | Code runs inside Pod with current token/mounts/network | Secrets, APIs, east-west endpoints | PSA, seccomp/caps, RBAC, NetworkPolicy |
| Misconfigured admin | Alters cluster policies/labels without review | Multi-tenant isolation | Change control, RBAC, auditing |
| Compromised node | Holds host/kernel/container runtime rights | Co-located Pods, kubelet credentials | Node trust, scheduling, response |
| Supply-chain builder compromise | Controls build outputs/signatures within permissions | All deployments using the image | Protected runners, provenance, separation |
| Availability failures | Overbroad deny policies, rollout/registry failures | SLOs, quorum, incident readiness | Positive controls, rollbacks, observability |

A threat model does not have to detail exploit tricks. For governance, capture **attack capability, preconditions, impact, controls, and trackable test hypotheses**.

## 6. STRIDE and Attack-Path Thinking

### 6.1. Apply STRIDE Per Asset/Flow, Not as a Generic Checklist

| STRIDE | Container/Kubernetes example | Review question |
|---|---|---|
| **Spoofing** | ServiceAccount token reused from elsewhere; untrusted registry signer | Are identity/issuer/binding/audience verified? |
| **Tampering** | Swapping image tag/manifest; altering NetworkPolicy or Pod labels | Are immutable digests, authorization/auditing/drift checks enforced? |
| **Repudiation** | CI pushes image yet logs lack principal and timestamp | Are signed provenance/API audits and retention enabled? |
| **Information Disclosure** | Secrets in env/image layers; unapproved egress to Internet | Are read permissions, encryption, logging/egress controls active? |
| **Denial of Service** | Broad deny breaks DNS/quorum; registry outage | Are positive controls, PDBs, redundancy, and rollbacks present? |
| **Elevation of Privilege** | Privileged container, hostPath, hostNetwork, or excess capabilities | Are PSS/PSA, seccomp/LSM, RBAC, and node isolation enforced? |

### 6.2. Writing a Good Threat Statement

> **TH-007:** If a process inside the `payments-api` Pod is compromised and the Pod holds a broad Kubernetes API token, an adversary can list Secrets across namespaces, leading to credential disclosure and lateral movement. Boundary: workload→API server. Expected control: least-privilege RBAC, projected/bound token, disabled automount when unneeded, auditing. Verification: RBAC review + authorized `kubectl auth can-i`/policy tests without reading actual Secrets.

A strong threat statement captures **precondition → attack path → asset impact → control → test/evidence → owner**. It does not need to steal a real token to be valid; if live testing is infeasible, retain `NOT_VERIFIED` with the evidence limitation.

### 6.3. Attack Paths Are Rarely a Single Hop

For example, frontend RCE → calls a legitimate backend API lacking authorization → accesses the data zone; even if NetworkPolicy blocks direct frontend→database traffic, the path through the proxy/backend still exists. Models must include L3/L4 connectivity, L7 identity, database permissions, and shared tokens.

### 6.4. Avoid Claiming Safety from the Absence of Alerts

Seeing no blocked network flows, seccomp alerts, or audit events could mean policy truly blocked them, a sensor is down, sampling dropped records, or attackers simply have not tried that route. Closing a threat requires control effectiveness / attack-path coverage evidence, not just “no incidents seen.”

## 7. Review Cadence: Scheduled Cycles and Event-Driven Triggers

### 7.1. Illustrative Cadence Model

| Asset group | Example cadence | When to review early |
|---|---|---|
| Workloads handling sensitive data / Internet-facing | Quarterly or faster based on risk | RCE, auth bypass, runtime exploit, major change |
| CI/registry/build signing infrastructure | Quarterly; health/permissions continuously monitored | CI identity compromise, signer/key rotation, new provenance system |
| Cluster and node baseline | At every minor upgrade/OS patch and periodic review | CNI, CRI, PSA, kernel/LSM/runtime, or cloud IAM changes |
| Standard application workloads | At major release cycles and periodic review | Tenant onboarding, new exposed endpoint, secrets/identity change |
| Security controls and exceptions | By exception expiry / continuous detection | Exception expires, unapproved drift, new CVE advisory |
| Incident response runbooks | Scheduled tabletops and post-incident | Loss of observability, IR exercise findings, provider outage |

**These intervals are examples, not universal legal mandates.** Organizations pick cadences based on SLAs, data classification, risk, governance frameworks, and enforcement proof. Post-critical-event reviews typically must move faster than quarterly schedules.

### 7.2. Triggers That Cannot Wait for a Scheduled Meeting

1. New critical exploitable CVE in image/base OS/kernel/CRI/CNI or dependency.
2. New public service, API port, ingress route, or egress path.
3. Changes to image signing, registry replication, or CI runners with production write access.
4. Switching a PSA namespace from `enforce` to `audit/warn`, changing RBAC, or altering Pod `securityContext`.
5. Adding privileged workloads, hostPath, hostNetwork, device access, RuntimeClass, or user namespaces.
6. Migrating secrets from Kubernetes Secrets to an external manager, or changing token audience/TTL.
7. Onboarding a new tenant, PII/PCI data, or trust zone.
8. Upgrading Kubernetes/CNI/kernel/container runtime, or enabling dual-stack/Multus/service mesh.
9. Changing clusters, node pools, cloud regions, or provider-managed control boundaries.
10. Incidents, near misses, failed pentests/security validations, lost SIEM telemetry, or break-glass events.

### 7.3. Delta Reviews Instead of Blindly Redoing Everything

When only the CNI changes, prioritize the network DFD, DNS/Service/NAT, pod/network policies, `hostNetwork` exceptions, flow telemetry, and lateral movement threat cases. Still check whether the network change affects identities, Secrets, or API availability. A delta review must state **what was not re-evaluated and why**; never let “reviewed” imply the whole architecture was audited from scratch.

## 8. Roles, RACI, and Approval Gates

### 8.1. Organizing Accountability

| Activity | Accountable (A) | Responsible (R) | Consulted/Inform |
|---|---|---|---|
| Asset/DFD inventory | Service owner | App/Platform teams | Security, data owner |
| Threat identification/ranking | Security risk owner | Threat modeling facilitator + service team | SOC, Platform, privacy |
| Container/Pod hardening baseline | Platform security owner | Platform/DevSecOps | Service teams |
| Image signing/SBOM/CVE review | Supply-chain security owner | CI/Security engineers | Registry owner |
| Runtime/network validation | Platform/network owner | SRE/Network/Security validation | SOC, app owners |
| Risk acceptance | Authorized business/security risk owner | Requester documents compensating controls | Compliance/legal as relevant |
| Remediation implementation | Product/Platform owner | Feature/infra engineers | Security validates |
| Review closure/exception tracking | Governance owner | Reviewer/auditor | Incident commander if needed |

This table is illustrative; **being Accountable (A) does not equal holding Kubernetes cluster-admin**. Technical privileges follow RBAC/IAM, whereas risk-acceptance authority follows organizational charter.

### 8.2. One Person Cannot Approve Everything

The image builder should not self-issue production approval signatures for an untested digest; whoever changes namespace labels should not self-certify NetworkPolicy evidence; whoever requests an exception generally should not be its sole approver. Separation of duties and independent review curb hidden drift. Small teams can use compensating audits and approvers from an independent function.

### 8.3. Decision Gate

~~~text
Review opened:
System inventory and DFD revision:
Applicable baseline version and policy owners:
Threat register updates:
Observed configuration and data-plane evidence:
Critical/high findings and expiration:
Exception decisions/compensating controls:
Remediation PR/change tickets and dates:
Residual risk accepted by authorized owner?:
Review status: APPROVED / APPROVED_WITH_EXCEPTION / HOLD / NEED_EVIDENCE
Next scheduled review and event triggers:
~~~

Do not let a developer manually add `APPROVED` to a ConfigMap in place of an approved governance record. Decisions need account identity, timestamp, rationale, and an independent audit log.

## 9. Risk Register: Separating Inherent Risk, Residual Risk, and Confidence

### 9.1. Data Schema

| Field | Meaning |
|---|---|
| Threat ID, asset/owner | Links scenario to the accountable owner |
| Asset/data classification | Sensitivity, criticality, compliance impact |
| Attack preconditions/path | Conditions and flow enabling the threat |
| Inherent impact/likelihood | Risk level before considering controls |
| Current controls + evidence | Mechanisms actually in place and evidence currency |
| Control effectiveness/confidence | Runtime-tested or declared config only? |
| Residual risk | Remaining risk after verified controls |
| Action/risk decision | Mitigate, avoid, transfer, accept per policy |
| Owner, due date, expiry | Accountability and re-verification schedule |
| Linked controls | Baseline control IDs and test case IDs |
| Review timestamp/approval | Who assessed it, on which configuration version |

### 9.2. Sample Scoring for Prioritization Only

~~~text
Threat TH-007: Pod API token allows broad list Secrets
Inherent likelihood (1..5): 4
Inherent impact (1..5): 5
Inherent score: 20
Control(s): Namespace RBAC + disable automount where unnecessary
Evidence: RoleBindings diff, can-i policy result, token audience review
Control confidence: medium until verified on exact ServiceAccount
Residual likelihood (example): 2
Residual impact (example): 5
Residual score: 10
Decision: MITIGATE with RBAC PR, due date and retest
~~~

Likelihood × impact is an **illustrative internal scale**, not a mandatory NIST/ISO formula. Do not treat “10” as safe across every environment; account for distribution, tail risks, exposure, and data class. Control effectiveness must be proven—never lower a score simply because a Jira ticket was opened.

### 9.3. Some Risks Cannot Be Accepted via Average Scores

A privileged Pod with host root access in a multi-tenant cluster, an exposed secret, or missing encryption/key governance may be strictly prohibited by organizational policy even if multiplying numbers gives “medium.” Define non-negotiable guardrails and escalations rather than turning numbers into a license to drop controls.

### 9.4. Confidence Is a Critical Variable

If reviewers lack access to view global CNI policies, “namespace isolated” must be logged as `NOT_VERIFIED` or low confidence rather than lowering residual likelihood. If secret scanning has blind spots, record scanning scope and tool/database versions.

## 10. Threat Register: Verifiable Examples

| ID | Condensed threat statement | Boundary | Control objective | Safe verification |
|---|---|---|---|---|
| TH-01 | Mutable image tag swapped after staging | Registry→prod | Pin exact digest, approved signer | Read manifests/releases, no push |
| TH-02 | Untrusted CI runner steals signing credentials | CI→artifact trust | Protected runner, keyless/identity scoping | CI IAM/provenance audit |
| TH-03 | Root or privileged Pod reaches the host | Pod→node | Restricted PSS/PSA, seccomp, caps, no hostPath | PodSpec/admission review |
| TH-04 | Overbroad ServiceAccount token leaked | Pod→API | Least privilege / short-lived audience-bound | Authorized RBAC review |
| TH-05 | Tenant A reaches Tenant B DB | Cross-namespace network | NetPol CNI + app auth | Flow matrix / allowed controls |
| TH-06 | DNS/egress gateway opens exfiltration path | Pod→external | Egress boundary and logging | Passive flow verdicts |
| TH-07 | Secret exposed via image layer/env/log | Build/runtime→observer | Secret manager, masking, and rotation | Synthetic scans / control review |
| TH-08 | Stale CVE scan passes freshness policy | Scanner→promotion | Re-evaluate image digest at gate | Compare DB snapshot timestamps |
| TH-09 | HostNetwork node agent bypasses PodNetPol | Pod→host network | Host policies, node controls | Inventory and platform validation |
| TH-10 | Incident telemetry missing after upgrade | Runtime→SIEM | Auditing, log pipeline health | Collector heartbeat and data-gap check |

### 10.1. Cross-Links Must Not Be Dropped

Each threat ID links to one or more control IDs and test IDs. One `PSA Restricted` control helps mitigate TH-03 yet does not address TH-04 (RBAC) or TH-05 (network). A passing YAML lint check does not replace a runtime flow test; both can link to the same control at different evidence tiers.

### 10.2. Conditions for “Closing” a Threat

Never delete a threat just because it was mitigated. Mark it `MITIGATED_VERIFIED` once matching controls are deployed and verified per version/time/asset scope; if a future review reveals architectural shifts, it can transition to `REOPENED`. Maintain an immutable/auditable history to track changing risk.

## 11. Reference Standards and Internal Hardening Baselines

### 11.1. Do Not Confuse a General Standard with a Single Command Across Every Cluster

- **NIST SP 800-190:** container security across image, registry, orchestrator, runtime, and host stages.
- **CIS Docker Benchmark and CIS Kubernetes Benchmark:** versioned check sets with varying applicability and manual/automated splits. Choose the matching benchmark/profile/OS/distribution/managed-service scope; never copy commands blindly.
- **Kubernetes Pod Security Standards (PSS):** `Privileged`, `Baseline`, and `Restricted` profiles whose details depend on Kubernetes version; Pod Security Admission (PSA) provides `enforce`, `audit`, and `warn`.
- **NIST SP 800-53, SP 800-218 SSDF, NIST CSF 2.0:** governance/control/risk management and secure development context; they do not supply a single universal Pod YAML.
- **MITRE ATT&CK for Containers and OWASP Kubernetes guidance:** threat/attack-path vocabulary and hardening examples; not control certifications.
- **Vendor-specific guides:** EKS/AKS/GKE, OpenShift, Cilium, Calico, containerd, Docker/rootless each carry distinct settings and shared responsibilities.

### 11.2. Building a Versioned Control Map

~~~text
Control ID: K8S-PS-004
Threat IDs: TH-03, TH-09
Objective: No unnecessary privilege or host namespace access
Baseline source/version: Internal Baseline v2 + Kubernetes PSS Restricted v<cluster minor>
Applicable assets: product namespaces excluding documented system exemptions
Expected settings: non-root, seccomp, drop caps, no privilege escalation...
Implementation point: PodSpec, PSA/admission, deployment pipeline
Evidence: rendered PodSpec, namespace labels, dry-run verdict and runtime config
Exception: approved UID/namespace scope and expiry, if any
Responsible owner/reviewer:
Last validated, next due, trigger:
~~~

Never mark “CIS compliant” after running one script on one namespace; know the exact benchmark release, applicable/non-applicable clauses, and per-control test evidence.

### 11.3. Desired, Observed, and Effective State

| Layer | Example | Conclusion |
|---|---|---|
| **Desired** | GitOps sets `runAsNonRoot: true` | Configuration intent |
| **Observed API** | Readable PodSpec / namespace PSA labels | State held by the API |
| **Effective runtime** | Evidenced container process UID/caps/LSM/NetPol verdict | Enforcement at the execution point |
| **Outcome** | Privilege escalation attempt blocked; deny rule protects allowed flows | Concrete effectiveness check |

Never assume `runAsNonRoot: true` proves the host kernel has no privilege-escalation vulnerabilities; container security requires defense in depth.

## 12. Version Pinning, Applicability, and Evidence Standardization

### 12.1. A Version Change Is a Policy Change

PSS `Restricted` may add or adjust rules across Kubernetes releases; PSA namespace labels `pod-security.kubernetes.io/enforce-version` can pin a specific version or use `latest` (whose semantics shift on cluster upgrade). For reproducible reviews, record the **cluster version and evaluated PSS version**, not merely the word “restricted.”

### 12.2. Managed Clusters Differ from kubeadm

A CIS check covering control-plane file permissions or etcd flags may fall under provider responsibility in managed Kubernetes, unlike self-managed clusters. Assessments must record a justified `PROVIDER_MANAGED/NOT_APPLICABLE` status with shared-responsibility evidence—never mark FAIL merely because operators cannot SSH to the control plane.

### 12.3. Profile, Target, and Evidence ID

~~~text
Benchmark / version / profile:
Kubernetes distribution and minor version:
Node OS/kernel/CRI/CNI:
Target cluster/node/namespace/Pod UID:
Control ID and severity:
Automated/manual/provider-managed classification:
Observed config/reference:
Runtime test outcome and limitations:
Reviewer/approval:
Review time, expiry and evidence retention:
~~~

### 12.4. Evidence Freshness Must Bind to Events

A screenshot of `kubectl get nodes` from before the last upgrade does not validate current state. If namespace labels or image digests change, evidence tied to the old object becomes stale even if still within a periodic “90-day” window. Evidence validity = **time + matching object/version + no invalidating trigger**, not age in days alone.

## 13. Secure Image Build and Artifact Integrity Baseline

### 13.1. Required Controls

| Control | Purpose | Review evidence |
|---|---|---|
| Pin base image by digest | Avoid drift from mutable tags | Dockerfile build args and resolved OCI digest |
| Multi-stage, minimal runtime image | Reduce unneeded compilers/shells/tools | Runtime layers/packages/SBOM |
| Dependency locks/checksums | Curb uncontrolled package resolution | Lockfiles, provenance materials |
| No Secrets in ARG/ENV/layers | Prevent credential leaks in images/history | Dockerfile scan, secret scan, BuildKit policy |
| Build runner least privilege | Curb build infrastructure compromise | CI IAM, runner isolation, branch protections |
| SPDX/CycloneDX SBOM | Component inventory for CVE tracking | Subject binding, generator/coverage |
| Provenance and artifact signing | Verify builder/source/subject integrity | Signed statement, allowed signer/issuer |
| Registry immutability/digest pin | Prevent tag swaps between test and production | Actual index/manifest digest, registry audit |
| Vulnerability re-evaluation | Catch new CVEs even when image bytes stay unchanged | Scanner/DB timestamp, policy verdict |
| Admission/approval | Block unverified images before runtime | Policy engine test, effective PodSpec |

### 13.2. Reference Dockerfile for Review Only

~~~dockerfile
# SYNTHETIC REFERENCE ONLY — replace base digest with a verified digest.
# Do not build from this placeholder.
FROM registry.example.invalid/base/minimal@sha256:VERIFIED_DIGEST_PLACEHOLDER
WORKDIR /app
COPY --chown=10001:10001 ./dist/app /app/app
USER 10001:10001
ENTRYPOINT ["/app/app"]
~~~

This sample avoids build secrets and runs under a non-root UID. However, `USER 10001` **does not replace** Kubernetes runtime `runAsNonRoot`, read-only filesystems, Linux capabilities, seccomp, LSM, or container admission. Never assume a minimal runtime image is safe just because it lacks a shell; CVE scans, provenance, and behavior/permission validation remain necessary.

### 13.3. Evaluating False Passes

A `trivy image` or scanner returning “0 critical” reflects only current coverage and DB snapshot state. It does not rule out app logic flaws, credential leaks, unrecognized malicious packages, or zero-days. Record exact digest, scanner/plugin version, DB age, scan date, and exception policy. When patching an image, build a **new** digest and re-promote; never manually patch packages inside a production Pod.

### 13.4. Never Run Arbitrary Internet Scripts to “Check Security”

Build pipeline reviews must not pipe `curl ... | sh` from unapproved sources or run out-of-scope privileged scanners. For build outputs containing secrets, never upload raw image layers or CI logs to public scanning services. Rely on trusted repositories/artifacts and proper sandboxes.

## 14. Registry, Image Signing, and Promotion Baseline

### 14.1. Registry Trust Boundaries

CI may push candidate images, yet production registries/repos require separate write authorization. Release managers/automation may promote only the **exact verified OCI digest**; GitOps references `repo@sha256:...` rather than bare tags. Registry TLS/CA, credential scopes, and retention must be sound; never pass `--tls-verify=false` to bypass certificate errors.

### 14.2. Review Questions

1. Who can push/overwrite tags, delete blobs, or rotate signing keys?
2. Does the signature bind to the OCI root index or platform child digests? Is there a trust-root/identity allowlist?
3. Are SBOMs/provenance/OCI referrers copied alongside images during registry mirroring?
4. Is the destination root digest re-verified, with child platform descriptors and blobs complete?
5. Could a reused tag cause staging and prod to pull different images?
6. Does a revoked signer or new CVE block promotion even after a staging pass?
7. Are rollback digests and their signatures/referrers protected from garbage collection?

### 14.3. “Same Digest” Does Not Mean “Same Trust”

Content-addressed hashes verify bytes, not who built them or whether the artifact is clean. Verify signatures **and signer authorization**, provenance subjects, environment promotion approvals, and CVE freshness. A self-generated key can sign a malicious image too; independent trust policy makes the difference.

### 14.4. Audit Trail

~~~text
Release ID / source commit:
CI builder identity:
Root OCI manifest/index digest:
Multi-platform children and blobs:
SBOM signature/provenance subject:
Scanner DB snapshot and risk exceptions:
Destination registry digest and evidence:
Approver/approval scope/expiry:
Production GitOps commit and runtime image IDs:
Last reviewer/next due:
~~~

## 15. Linux/Runtime Baseline: Kernel Surface and Privileges

### 15.1. High-Impact Settings

| Baseline objective | Kubernetes/container example | Limits/conditions |
|---|---|---|
| Non-root process | `runAsNonRoot: true`, nonzero UID | Image/process runtime UID must be verified |
| No privilege escalation | `allowPrivilegeEscalation: false` | Certain privileged/`CAP_SYS_ADMIN` cases affect semantics |
| Drop capabilities | `capabilities.drop: ["ALL"]` | Add back only approved, required capabilities |
| Restrict system calls | `seccompProfile.type: RuntimeDefault` | Effective profile depends on runtime/node; `Localhost` requires profile distribution |
| Maximally immutable filesystem | `readOnlyRootFilesystem: true` | Requires volumes for scratch and runtime writes |
| No privileged/host access | `privileged: false`, no hostPID/IPC/Network, restrict hostPath | Depends on PSS/PSA version and exceptions |
| LSM confinement | AppArmor/SELinux per node OS | Not all clusters share the same LSM; labels/profiles must exist |
| Resource limits | CPU/memory requests/limits, quotas | Availability/DoS resilience, not a standalone security sandbox |
| Node trust boundary | Kernel patching, kubelet/CRI isolation | Pod `securityContext` does not replace host security |
| Rootless/user namespaces | Where supported by runtime/OS and appropriate | Does not guarantee all attack paths are blocked |

### 15.2. Linux Capabilities Are Not Simply “Root vs. Non-Root”

A root process inside a container with dropped capabilities may still retain dangerous surfaces; conversely, a non-root process granted `CAP_NET_ADMIN` or host access under loose policies becomes risky. Review **effective UID, capability bounding/permitted/effective sets, and privileged flags** across the platform. Do not ask learners to run `capsh`/`nsenter` in production to verify; rely on sanitized runtime evidence from Platform.

### 15.3. Seccomp and AppArmor/SELinux Are Independent

Seccomp filters syscalls, whereas AppArmor/SELinux enforce LSM access rules. `RuntimeDefault` does not imply a custom AppArmor profile; a system may lack AppArmor or run SELinux instead. Reviews must specify node/runtime-supported profiles, enforcement policies, and false-positive handling. Never switch an LSM to permissive mode just to “make tests pass” outside change control.

### 15.4. Read-Only Rootfs Does Not Block All Writes

`readOnlyRootFilesystem: true` prevents writes to the read-only mounted root filesystem, yet applications can still write to volumes/PVCs/emptyDirs as permitted. A compromised container can still modify databases or exfiltrate over the network; least-privilege storage, data authorization, egress segmentation, and runtime monitoring remain essential.

## 16. Pod Security Standards and Pod Security Admission

### 16.1. Three Levels and Three Modes

| Concept | Meaning | Review check |
|---|---|---|
| PSS `Privileged` | Least restrictive | Only for thoroughly justified, approved exceptions |
| PSS `Baseline` | Blocks commonly known privilege-escalation configurations | Check whether sufficient for workload/data type |
| PSS `Restricted` | Stricter hardening aligned with security best practices | Does not automatically secure app logic, RBAC, or networking |
| PSA `enforce` | API admission rejects violating Pods | Correct policy/version per namespace; check exemptions |
| PSA `audit` | Adds audit annotations for violations per config | Does not block admission |
| PSA `warn` | Returns warnings for violating requests | Does not block admission |

**PSA is not a runtime enforcer for already-running Pods:** changing a namespace label checks controller templates/requests yet does not evict or fix existing Pods. Review both **existing running Pods** and **new admission requests**, including controller PodTemplates, Jobs, CronJobs, static Pods, and policy exemptions.

### 16.2. Sample Namespace Labels for Review Only

~~~yaml
# REVIEW ONLY, do not apply to production or kube-system.
apiVersion: v1
kind: Namespace
metadata:
  name: security-review-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.31
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.31
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.31
~~~

`v1.31` is solely an **illustrative chosen version**, not a mandate for every current cluster; if your cluster version differs, align policy/version with your officially supported version. If using `latest`, behavior may shift on cluster upgrades; document that decision and regression testing.

### 16.3. Dangerous Exemptions

PSA supports configuring exemptions for namespaces, usernames, and RuntimeClasses at the admission plugin level. Exempting an identity used by a controller or broad namespace can bypass guardrails—audit effective exemption scope. Never look only at namespace labels and conclude every Pod runs Restricted.

### 16.4. PSS Does Not Replace Network or Registry Policies

A Restricted Pod can still read Secrets via RBAC or reach the Internet without network controls. PSS checks neither signatures/SBOM/CI provenance nor business logic. Use control mapping rather than treating the label “Restricted” as closing all threats.

## 17. Sample Pod Manifest and Scoped Review Practices

### 17.1. Hardened Pod Fixture for Evaluation Only

~~~yaml
# TRAINING FIXTURE ONLY: all-'a' image digest is synthetic; image does not exist.
# Do not deploy; use only for static review or API server dry-run
# on an authorized lab namespace if permitted by policy.
apiVersion: v1
kind: Pod
metadata:
  name: hardened-review-example
  namespace: security-review-lab
  labels:
    app: review-example
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/training/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      imagePullPolicy: IfNotPresent
      ports:
        - containerPort: 8080
          name: http
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: "500m"
          memory: 256Mi
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
~~~

This fixture illustrates several PSS Restricted requirements yet is **not a PSS Restricted certification**: Kubernetes PSS versions, OS-specific controls, init/ephemeral containers, volume types, and runtime behaviors require full checks against official documentation. The image digest is a fixture and the private registry does not exist; never deploy this Pod for real. `emptyDir` allows writes under `/tmp` and should be bounded per workload. Resource limits help curb DoS yet need SLO/availability review.

### 17.2. Actual PodSpec Review Checklist

1. Inspect the **effective** PodSpec after admission/mutating webhooks, not only Helm values.
2. Check `containers[]`, `initContainers[]`, and `ephemeralContainers[]` (when present).
3. Separate Pod-level and container-level `securityContext`; container-level fields can override overridable settings.
4. Inspect ServiceAccount, token automount, host namespace flags, hostPath/PVC/Secret mounts, capabilities, and seccomp/LSM profiles.
5. Record owner, namespace labels, PSA version, exemptions, and control IDs.
6. If a Pod pre-existed policy enforcement, verify running status separately; PSA does not retroactively evict.
7. Use authorized runtime telemetry if effective UID/privileges must be proven; never infer solely from image specs.

### 17.3. Do Not Treat Defaults as Universal Truth

Docker/Kubernetes/CRI defaults vary across releases and node OSes. When `seccompProfile` is omitted, a runtime may apply a different default; reviews must inspect actual cluster/runtime configuration and baselines rather than claiming “always RuntimeDefault by default” everywhere.

## 18. RBAC, ServiceAccounts, and Workload Identity

### 18.1. From Threat Model to Control

If a Pod suffers RCE, its ServiceAccount’s Kubernetes API rights govern lateral movement and data read exposure. A role allowing `list secrets` in a product namespace likely exceeds risk appetite, especially if the app never calls the Kubernetes API. Separate runtime identities from deployer/CI identities and avoid reusing one privileged ServiceAccount across multiple apps.

### 18.2. What to Check in Review

| Control | Required evidence | Typical flaw |
|---|---|---|
| Dedicated ServiceAccount | PodSpec, SA name, owner | Every Pod uses `default` |
| Token automount only when needed | `automountServiceAccountToken`, app API usage | Pod needs no API yet token is always mounted |
| Short-lived bound tokens | Projected tokens / audience / expiration | Legacy long-lived unscoped tokens |
| Least-privilege RBAC | Roles/RoleBindings/ClusterRoles/ClusterRoleBindings | `cluster-admin` or secret wildcards |
| Cloud IAM / workload identity | SA→IAM mapping, policy logs | Shared static cloud access keys in a Secret |
| Access reviews | Last-used/effective rights, expiry | Departed staff / retired namespaces keep access |
| Admission governance | Permissions to patch Pods/Deployments/labels | App owners remove quarantine labels |

### 18.3. `kubectl auth can-i` Is an Authorized Permission Check, Not a Pentest

~~~bash
# READ-ONLY AUTHORIZATION QUERY — only on an authorized lab cluster.
kubectl config current-context
kubectl -n security-review-lab auth can-i get pods
kubectl -n security-review-lab auth can-i list secrets

# Impersonation is permitted only if reviewer is explicitly authorized:
# kubectl -n security-review-lab auth can-i list secrets \
#   --as=system:serviceaccount:security-review-lab:sample-app
~~~

`kubectl auth can-i` returns yes/no based on authorization rules for the evaluated principal and request context; it does not read `Secret` contents. Impersonation normally requires dedicated privileges; never use `--as` to impersonate unauthorized identities. A `no` on one verb does not prove all rights granted via external IAM/backend APIs are blocked.

### 18.4. Compromised Secrets Are Not “Revoked” Simply by Deleting a Pod

Copied tokens or API keys remain valid from outside the cluster. Remediation requires issuer-side revocation/rotation, session invalidation, downstream audit review, and removing excess permissions; Pod isolation only limits some network paths. Put identity exposure in both the threat register and IR runbooks, not just a Pod hardening spreadsheet.

## 19. Secrets, KMS, and Data Governance

### 19.1. Separate Storage, Delivery, and Authorization

Kubernetes Secrets have distinct transport/mount behaviors and RBAC; **base64 is not encryption**. Review etcd encryption at rest, KMS/provider key management, access logging, and backups/restores. External secrets providers are not automatically safe: review external credential permissions, CSI driver/sidecar exposure, network paths, and rotation.

### 19.2. Questions That Force Threat Model Updates

- Did an app go from needing no secrets to needing DB passwords or registry tokens?
- Are secrets mounted as files or env vars? Can they appear in process env, logs, or crash dumps?
- Are tokens automounted or projected with explicit `audience`/`expirationSeconds`?
- Are secrets/credentials shared across dev/staging/prod or tenants?
- Can revocation/rotation execute cleanly when a Pod or node is compromised?
- Have KMS issuer/region, network paths, TLS, IAM owners, or auditing changed?
- Do snapshots/PVCs/backups contain secrets, and do retention/access rules match?

### 19.3. Never Dump Secrets as Evidence

Avoid `kubectl get secret -o yaml` in learner reports because base64 values are trivially decoded. Record metadata such as Secret name/UID, type, age, RBAC, and redacted access logs; handle actual secret material strictly under authorized encrypted IR channels. Similarly, never paste full `docker inspect` `Config.Env` output into tickets.

### 19.4. Verifying Effectiveness

A closed Secret-rotation ticket **does not prove old keys were revoked**. Verify issuer-side revocation results, negative authorization checks in test scope, application reloads/rollouts, and downstream service logs. When live verification is impossible, mark `CONTROL_CONFIGURED, EFFECTIVENESS_UNVERIFIED` rather than “secret safe.”

## 20. Network Segmentation and Egress Governance

### 20.1. Standard NetworkPolicy Is Additive Allow

Kubernetes `networking.k8s.io/v1/NetworkPolicy` isolates selected Pods across ingress/egress; allow rules from matching policies **union together**. Standard NetworkPolicy has no deny precedence. Thus an `egress: []` policy **does not override** another allow-all egress policy selecting the same Pod. The CNI plugin must enforce policies; API object creation alone proves nothing.

### 20.2. Sample Default-Deny for Review Only

~~~yaml
# DANGEROUS TO APPLY to existing workloads; REVIEW/DRY-RUN ONLY.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: review-default-deny
  namespace: security-review-lab
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
~~~

`podSelector: {}` selects all Pods in the policy’s namespace. When enforced by a CNI without compensating allow rules, Pods can lose DNS/DB/service access; never apply this blindly to production or system namespaces. Even if server dry-run accepts the YAML, that **does not** prove packets are dropped.

### 20.3. Side Paths That Must Be Reviewed

- DNS / CoreDNS / NodeLocal DNSCache; UDP/TCP 53, alternate resolvers / DoH.
- Service ClusterIP vs. actual backend Pod IPs, SNAT/NAT/kube-proxy, or eBPF routing.
- Direct Pod IPs, cross-namespace east-west traffic, egress gateways/proxies.
- Dual-stack IPv4/IPv6, secondary interfaces/Multus.
- `hostNetwork` workloads, kubelet/node-to-Pod traffic, and host firewalls.
- Service mesh L7 authorization/mTLS vs. L3/L4 NetworkPolicy.
- Pre-existing connections (conntrack), flow sampling, and telemetry gaps.

### 20.4. Threat Tests Require Positive Controls

Suppose policy must DENY frontend→DB 5432 and ALLOW API→DB 5432. If both time out because the DB listener is down, the result is `INCONCLUSIVE`, not network DENY PASS. Verify CNI policy IDs/verdicts, controlled targets, new/existing connections, and service health. Never deploy real C2 or scan unauthorized tenants.

## 21. Nodes, Control Plane, CI, and Supplier Responsibilities

### 21.1. Node Baseline

Kubelet/CRI/containerd, host OS/kernel, host filesystem/socket permissions, LSMs, audit/log shipping, patch SLAs, control-plane/node network paths, cloud IAM identities, and image/runtime caches all shape isolation. A privileged DaemonSet may be needed for CNI/CSI/security agents yet must be reviewed under tight exceptions—never wave through every privileged DaemonSet.

### 21.2. Privileged Node Agents and Scope

Node agents using `hostPath` or kubelet/CRI sockets require approval scoped by vendor/namespace/ServiceAccount/image digest, purpose, kernel APIs, read-only mounts where feasible, and rollback paths. Never grant an app team `/var/run/docker.sock` or `/run/containerd/containerd.sock` to “debug security” given its full host reach.

### 21.3. Managed Control Plane

When a provider runs the API server/etcd, the enterprise still owns RBAC, webhook policies, workload admission, service KMS settings, networking/security groups, monitoring, and credentials/IAM. Document provider evidence or unobservable areas honestly rather than inventing fake `etcd flags checked` lines.

### 21.4. Upgrades = Review Triggers

Changing Kubernetes minor versions, node images, CRI, CNI, or cloud service versions can shift PSS defaults, APIs, image pull behavior, policy enforcement, seccomp/LSM support, and audit semantics. Maintain pre/post config+runtime test matrices and rollbacks; never treat a “green upgrade” as proof every control stays effective.

## 22. Observability, SIEM, and Incident-Response Readiness

### 22.1. Evidence Sources

| Source | What it can prove | Blind spots |
|---|---|---|
| Kubernetes API audit | Who invoked resource/verb/object, when, and API outcome | Does not show whether CNI dropped packets |
| Admission policy verdicts | Pod/image request accepted/denied/warned | Older Pods may keep running; runtime may differ |
| CNI/egress gateway flow logs | Flows, policy hits, allow/drop per plugin capability | Sampling/drops, NAT, host bypasses |
| Runtime syscall/process alerts | Process/capability/sensitive host activity | Missing sensors, encrypted/data context |
| Registry/CI provenance logs | Build/source/artifact signers and promotion | Does not prove workload has zero bugs |
| Cloud IAM/KMS audits | Who used tokens/keys and allowed/denied APIs | Exfiltrated tokens used remotely are hard to tie back to a Pod |
| App/database logs | Business operations and authorization outcomes | Do not prove host/kernel integrity |

### 22.2. Coverage Matters More Than Alert Volume

A noisy dashboard does not verify that critical Pods/nodes run healthy log collectors, clocks align, audit policies capture required events, and retention meets IR needs. If a sensor breaks after an upgrade, log an `EVIDENCE_GAP`—never downgrade risk because “fewer alerts fired.”

### 22.3. Evidence Privacy and Chain of Custody

Never collect raw process environments, JWTs, payment payloads, or customer records just to fill checklists. For forensics, apply authorized scope, encryption, ACLs, retention, timestamps, and hashing/custody. A SHA-256 taken after collection proves integrity **from capture onward** if stored safely, not that prior logs were untouched.

### 22.4. IR Drills Test Governance

Tabletop: a Pod initiates unauthorized outbound connections; who has authority to contain it, who preserves evidence, which tokens must be revoked, and will a controller recreate a compromised image? If teams do not know who owns CNI/registry/admission or lack rollback paths, hardening controls are not operationally ready.

## 23. Designing Evidence: Version Linkage and Assurance Tiers

### 23.1. Evidence Envelope

~~~text
Evidence ID: EVD-K8S-001
Control ID: K8S-PS-004
Threat ID: TH-03
Asset ID and immutable object UID/digest:
Environment / cluster / namespace:
Policy baseline revision:
Kubernetes/CRI/CNI/OS version:
Collection method and authorization:
Collected at UTC / retention and storage:
Observed configuration:
Runtime/negative/positive test verdict:
Known blind spots:
Result: CONFIG_PASS / VERIFIED / FAIL / INCONCLUSIVE / NOT_EXECUTED
Reviewer/owner and expiry:
Invalidating events:
~~~

### 23.2. Evidence Tiers

| Tier | Example | Valid conclusion |
|---|---|---|
| E0 — Documentation | SOP mandates Restricted PSS | `POLICY_DOCUMENTED` |
| E1 — Static config | Rendered Deployment has hardened fields | `DESIRED_CONFIG_PASS` |
| E2 — API/admission | Namespace PSA labels, dry-run request verdict | `API_POLICY_CHECKED` |
| E3 — Runtime dataplane | PodSpec/runtime profile/flow verdict/authorized test | `CONTROL_EFFECTIVE_FOR_TEST_SCOPE` |
| E4 — Continuous operations | Drift monitoring, incident tests, and SLO regressions | `ONGOING_ASSURANCE_WITH_GAPS` |

This is an **illustrative internal scale**, not a certification scheme. Never extrapolate E3/E4 across all products from E1 alone. Likewise, a valid container image signature does not authorize deployment if the signer lacks approval.

### 23.3. Time- and Event-Based Evidence Expiry

~~~text
valid = time_window_ok
        AND asset_identity_unchanged
        AND policy_revision_unchanged
        AND platform_semantics_unchanged
        AND no_open_invalidation_event
~~~

Evidence can invalidate immediately when a Pod’s UID or image digest changes, the CNI upgrades, namespace labels shift, or a trust root is revoked—well before 90 days elapse. For baseline documents, update versions and inspect impacted controls.

### 23.4. Distinguish Missing Evidence from Actual Violations

`NOT_VERIFIED` means insufficient data; `FAIL` means reliable evidence contradicts expectations; `NOT_APPLICABLE` requires explicit scope rationale; `EXEMPTED` needs approval and expiry; `PASS` holds only within tested scope. Dashboards must never lump every non-FAIL state into PASS.

## 24. Exception Governance: Never Let “Temporary” Become Permanent

### 24.1. Example Requiring an Exception

A CNI DaemonSet requires privileged/host access to program the data plane. This can be acceptable in `kube-system` per vendor guidance, provided scope locks image digest/ServiceAccount/namespace/node, compensating hardening, supply-chain trust, monitoring, and a review deadline. Never use a blanket “all system namespaces” exception covering unrelated workloads.

### 24.2. Minimum Schema

~~~text
Exception ID:
Exact control and benchmark version:
Asset UID / namespace / component image digest:
Business function requiring deviation:
Threat scenario and residual risk:
Compensating controls and validation:
Requested-by and independent approver:
Start time / expiration:
Conditions that immediately revoke:
Remediation plan and due date:
Reassessment cadence:
Evidence/ticket and audit link:
~~~

### 24.3. Situations Ineligible for Routine Exceptions

Never use self-service approvals to turn off auditing, disable admission, allow unencrypted secrets, or silence production alerts broadly. Every organization sets non-negotiable guardrails; when risk exceeds an approver’s authority, escalate rather than “lowering risk scores” in a spreadsheet.

### 24.4. “Compensating Controls” Must Have Proven Effectiveness

Suppose an app cannot yet use a read-only rootfs because it writes temporary files: design a size-bounded `emptyDir` and least-privilege mounts where feasible alongside a remediation backlog, rather than checking a box saying “monitoring in place.” A compensating NetworkPolicy meant to curb lateral movement must prove CNI enforcement and rule union, not just YAML syntax.

### 24.5. When Does an Exception Expire?

Expiration triggers on **time** or **events**: new CVEs, ownership changes, image digest changes, new PSS versions, expanded network trust boundaries, stale evidence, or revoked approval. Governance tooling must alert early, escalate, and block non-compliant releases per policy rather than silently auto-renewing.

## 25. Remediation Planning: Risk Prioritization and Rollout Safety

### 25.1. Plan Instead of Just Generating Alerts

| Finding | Scope | Remediation action | Verification | Rollout risk |
|---|---|---|---|---|
| Tag-only images in prod | Deployment/release | Build/promote approved `@digest` | Registry digest, admission, PodSpec | Registry/pull availability |
| Unnecessary root/privileged | Pod/DaemonSet | Non-root, least caps, PSS, profiles | Admission + runtime permissions | App startup failure |
| Broad SA `list Secrets` | RBAC/identity | Dedicated SA and scoped verbs/resources | Authorized RBAC diff/`can-i` | App missing needed API access |
| Egress allow-all | NetPol/CNI | Segment by destinations/identities | Positive + negative flow matrix | DNS/DB/SLO disruption |
| Hardcoded secret in image | Build/runtime | Rotate, rebuild, secret manager | Secret source/issuer audit | Credential rollout |
| Critical CVE in image | Supply chain | Patch dependency/base, rebuild new digest | New SBOM/scan/provenance | Compatibility regression |
| Missing runtime logs | Nodes/workloads | Repair collector and retention | Heartbeats/test events | Log volume/performance |

### 25.2. Priority Is Not CVSS Alone

A high-severity CVE on an unreachable code path carries a different risk than an actively exploited vulnerability in an Internet-exposed workload. Factor in exploit intelligence, exposure, privileges, data class, business criticality, compensating controls, confidence, patch feasibility, and SLAs. CVSS/EPSS are inputs, not replacements for governance judgment.

### 25.3. Remediation Evidence Must Match the New Artifact

Editing a Dockerfile, base image, or Pod template changes Pod UID, image digest, or deployment revision. Never reuse old scans/reviews as proof for a new artifact once the subject changes. Produce new signed SBOM/provenance, retest policies, and link old and new findings.

### 25.4. Governance Milestones

~~~text
Finding identified and triaged:
Risk owner and deadline assigned:
Remediation PR and test plan:
Dry-run/CI/static validation:
Approved canary/test-cluster rollout:
Positive+negative security and availability evidence:
Production change approval:
Observed runtime state and release digest:
Residual risk/exception updated:
Finding closed with evidence, not with “PR merged” alone:
~~~

## 26. Runbook for Conducting a Periodic Review

### 26.1. Before the Review

1. Lock service/cluster/tenant scope, business owner, reviewers, asset IDs, data classes, and review window.
2. Export **authorized metadata**: workloads/images, policy revisions, namespace PSA labels, RBAC/identities, approved exceptions, CI/registry signature status, last CNI/runtime validations.
3. Diff the old DFD against architecture changes: new ingress, egress, sidecars, node pools, CI builders, KMS providers.
4. Flag uncollectable evidence, shared-responsibility gaps, and invalidation triggers.
5. Bring prior-cycle findings/CVEs/IR incidents and remediation status.

### 26.2. During the Review

1. Verify what changed since the prior snapshot and who approved it.
2. Walk trust boundaries across data flows; update entry points and attack preconditions.
3. Re-evaluate STRIDE threats and uncover new attack paths.
4. Map threat IDs → control IDs → exact versions and applicability.
5. Classify controls: `VERIFIED/CONFIG_ONLY/FAIL/INCONCLUSIVE/EXEMPTED/N/A`.
6. Prioritize residual risks by asset criticality and exploitability; assign owners and due dates.
7. Decide new/renewed exceptions with compensating controls and expirations.
8. Sign off `APPROVED`/`HOLD` with review version; never fabricate status.

### 26.3. After the Review

- Push remediation tickets/PRs into sprint/ops backlogs with testable acceptance criteria.
- Archive threat register, DFD, baseline revision, evidence references, and signed audit decisions.
- Update CI/admission/drift monitoring for modified controls.
- Schedule the next periodic review and register event-driven triggers.
- Escalate any suspected active threat to SOC/IR immediately without waiting for committee closure.

### 26.4. Sample Decision Record

~~~text
Decision: APPROVED_WITH_CONDITIONS
Scope: payments-api and dependent worker services
Review baseline: INTERNAL-CONTAINER-SEC-v2.3
Major change: service mesh egress gateway introduced
Threats reopened: TH-05, TH-06
Verified: image digest pinning, Restricted admission, CI signer
Not verified: multi-zone egress enforcement after CNI change
Risk owner: assigned Platform + Security approvers
Action: test matrix, approval required before production exposure
Exception: none or explicit expiry
Next review: policy-defined date OR any invalidating trigger
~~~

## 27. Runbook: Review After an Incident or New Exploit

### 27.1. Trigger Input

SOC detects a Pod making anomalous outbound connections and suspects ServiceAccount token exposure. The incident team isolates the Pod per approved procedures. Governance review must distinguish **immediate incident containment** from **long-term threat model and hardening improvements**.

### 27.2. Steps

1. Log incident ID, timeline, affected Pods/UIDs/image digests, nodes, data/tenant scope, and evidence retention.
2. Reassess broken threat assumptions: token automount, allow-all egress, broad SA RBAC, missing runtime alerts.
3. Verify root cause and real containment effectiveness: CNI policy union, established network sessions, issuer-side secret revocation, controller Pod recreation.
4. Reopen every impacted threat ID and control ID, not solely the threat behind the initial alert.
5. Update DFDs, token/egress paths, and data classification if new trust boundaries emerged.
6. Identify which preventive/detective/response controls failed and why prior CI or periodic reviews missed them.
7. Feed fixes into baselines/CI/admission, dashboards, and IR playbooks; validate before production rollout.
8. Revoke invalidated exceptions, issue time-bound approvals for new residual risks, and archive audit trails.
9. Define re-verification conditions; never declare a threat closed merely because alerts stopped.

### 27.3. Relationship to Pod Deletion

Deleting a Pod to halt an incident can destroy volatile evidence while its ReplicaSet spins up a replacement from the same dangerous image digest. Governance must evaluate admission/registry blocking, credential rotation, Pod/network isolation, and node trust—never treat `kubectl delete pod` as proof of eradication.

### 27.4. Never Improvise Unauthorized IR Labs

Playbooks are strictly illustrative; never run Docker stop/kill, node drains, or NetworkPolicy quarantines in production just to “collect evidence.” During real incidents, the authorized incident commander directs isolation levels and forensic priorities.

## 28. Anti-Patterns: Green Checkmarks Without Real Security

| Anti-pattern | Why it fails | Remedy |
|---|---|---|
| “100% CIS” without version/profile | Controls may be inapplicable or outdated | Versioned applicability + per-control evidence |
| Dashboard defaults missing data to PASS | Absence of evidence becomes false compliance | Clear `INCONCLUSIVE/NOT_EXECUTED` states |
| Single review at project kickoff | Architecture and exploits evolve | Cadence + event-driven triggers |
| Container `USER 10001` assumed safe overall | Node/hostPath/caps/LSM/SA still pose risks | Runtime defense in depth |
| Namespace has Restricted `warn` | `warn` does not block Pod requests | Scoped `enforce`, auditing, exceptions |
| Applied a “deny-all” NetworkPolicy | Existing allow union / CNI support unverified | Data-plane negative + positive tests |
| Scanning `:latest` images | Tags mutate and scanner DBs go stale | Pin digests, signed evidence, freshness checks |
| Signing key exists = trusted signer | Unauthorized signers also create valid signatures | Identity allowlists and promotion approvals |
| Deleting a `Secret` invalidates leaked tokens | Copied tokens still work remotely | Revoke/rotate at issuer/backends |
| Suppressing all false-positive alerts | Can blind sensors and lose coverage | Tune and monitor evidence gaps with owners |
| Non-expiring risk acceptances | Exceptions quietly become unreviewed policy | Scope + expiry + revalidation |
| “PR merged” = remediation complete | Admission/runtime/rollback can still fail | Effective-state verification |
| Testing one API path closes a STRIDE threat | Attackers exploit alternate paths | Boundary-aware attack graphs |
| Security-only reviews | Platform/App/Data owners miss dependencies | Joint reviews under RACI |
| Weakening controls to make reports green | Opens exposure or vulnerabilities | Independent approvals and risk validation |

## 29. KPIs/KRIs and Reporting Resistant to “Greenwashing”

### 29.1. Suggested Metrics

| Metric | Example definition | Caveat |
|---|---|---|
| Threat coverage | % critical flows with threat IDs and owners | Threat count ≠ review quality |
| Evidence coverage | % mandatory controls with timely E2/E3 evidence | Report no-access / provider-managed separately |
| Drift frequency | Count of unauthorized changes by asset/time | Weight by team/criticality |
| Overdue exceptions | # expired exceptions pending review | Never auto-renew |
| Security remediation lead time | P50/P90 days from finding → verified fix | Segment by severity and source |
| Critical image freshness | % running digests scanned on policy-compliant DB snapshots | Include sidecars and init containers |
| PSA enforcement coverage | % eligible namespaces with proper enforce/version | Never silently drop exemptions from denominator |
| Runtime least privilege | % workloads non-privileged with valid seccomp/caps | Account fairly for legitimate system agents |
| Network test coverage | % mandatory allow+deny flow cases verified | Never swap YAML lint for data-plane proof |
| IR readiness | % scenarios with runbook owners and drill evidence | Not just “doc exists” |

These are **suggested internal definitions**, not standard Prometheus metric names. Define denominators, sampling, and telemetry completeness clearly; PASS rates artificially inflate whenever unobservable workloads are excluded.

### 29.2. The Danger of Average Scores

“90% controls PASS” can mask a 10% FAIL involving a registry signing key or a privileged container on a node holding PII. Reports must isolate **high-consequence failures** and elevate non-negotiable controls above blended percentages.

### 29.3. Do Not Turn Governance into Spreadsheet Copying

Every review meeting must yield **updated knowledge or decisions**: new threats, confirmed/refuted assumptions, evidence gaps, exceptions, control updates, remediations, or evidenced “no material change.” Meetings lacking owners, dates, and evidence do not prove a review occurred.

### 29.4. Dashboards Need an Audit Trail

Preserve baseline version, scope, automation/scanner versions, timestamps, control owners, approved changes, and prior outcomes. A lint script must never raise compliance status when runtime tests were skipped. Version every scope/definition change so trends stay honest.

## 30. Safe Hands-On Rules and Lab Boundaries

### 30.1. Format

Labs **A–H** use the Python 3 standard library exclusively on synthetic dictionaries/bytes **in memory**, opening zero network connections, never touching the Docker daemon, and never reading Secrets or external files. Lab **I** is a paper YAML review, Lab **J** is read-only Kubernetes metadata inspection in an authorized lab namespace, Lab **K** is a conditional server-side dry-run, and Lab **L** is a tabletop threat-model review. A cluster is not needed for core learning.

### 30.2. Prohibited Actions

- Never apply PSA/NetworkPolicy/RoleBinding/quarantine policies into production namespaces or `kube-system`.
- Never use privileged Pods, hostPID/hostNetwork, `NET_ADMIN`, `hostPath` mounts, or Docker/CRI sockets for labs.
- Never view or print raw Secret data, ServiceAccount JWTs, KMS private keys, CI signing keys, or registry passwords.
- Never generate real Internet/C2 traffic, scan other tenants, or test privilege escalation on unauthorized workloads.
- Never run `kubectl drain`, `cordon`, `scale`, `delete --all`, or `docker stop/kill` to “prove hardening.”
- Never disable audit/CNI/PSA admission or relax TLS verification to fake a PASS.
- Never request cluster-admin kubeconfigs or production write rights for labs.
- Never execute Gradle/Python tests outside task instructions; the code snippets below are **learning fixtures**, not meant to alter repository state here.

### 30.3. Outcome Statuses

Record `PASS`/`FAIL`/`INCONCLUSIVE`/`NOT_EXECUTED`/`NOT_APPLICABLE`, rationale, and evidence scope on every submission. Python fixtures validate **simulated logic** only, not live security posture. Without an authorized Kubernetes test context, mark Labs J/K as `NOT_EXECUTED`; doing so reflects proper discipline, not missing effort.

### 30.4. Evidence Hygiene

Use `example.invalid`, fake Pod UIDs, synthetic image digests, and sanitized artifacts. Never mix real organizational data into class artifacts, upload logs/credentials to the Internet, or alter host/cluster state. Python lab outputs belong strictly in terminal review; do not create or delete project files.

## 31. Lab A — Detecting Architectural Deltas That Invalidate Threat Models

### 31.1. Goal

Compare `before/after` inventories to generate trigger events. Uses only Python dictionaries/sets without Kubernetes API calls. Every delta should route to a targeted review rather than labeling every change a compromise.

~~~python
# Python 3 standard library, SYNTHETIC inventory only.
before = {
    "clusterVersion": "v1.31",
    "cni": "network-plugin-v1",
    "workloads": {"frontend", "payments-api", "payments-db"},
    "externalRoutes": {"gateway/payments"},
    "secretsProvider": "internal-kms-v1",
    "namespaces": {"web", "payments", "data"},
}
after = {
    "clusterVersion": "v1.32",
    "cni": "network-plugin-v2",
    "workloads": {"frontend", "payments-api", "payments-db", "telemetry-sidecar"},
    "externalRoutes": {"gateway/payments", "gateway/payments-admin"},
    "secretsProvider": "internal-kms-v1",
    "namespaces": {"web", "payments", "data"},
}

def inventory_changes(old, new):
    events = []
    if old["clusterVersion"] != new["clusterVersion"]:
        events.append("K8S_UPGRADE")
    if old["cni"] != new["cni"]:
        events.append("CNI_UPGRADE")
    if old["secretsProvider"] != new["secretsProvider"]:
        events.append("SECRET_PROVIDER_CHANGE")
    for item in sorted(new["workloads"] - old["workloads"]):
        events.append("NEW_WORKLOAD:" + item)
    for item in sorted(new["externalRoutes"] - old["externalRoutes"]):
        events.append("NEW_EXTERNAL_ROUTE:" + item)
    for item in sorted(old["workloads"] - new["workloads"]):
        events.append("REMOVED_WORKLOAD:" + item)
    return events

events = inventory_changes(before, after)
assert events == [
    "K8S_UPGRADE",
    "CNI_UPGRADE",
    "NEW_WORKLOAD:telemetry-sidecar",
    "NEW_EXTERNAL_ROUTE:gateway/payments-admin",
]
print("LAB_A_PASS_ARCHITECTURE_DELTA", events)
~~~

### 31.2. Analysis

`K8S_UPGRADE` triggers PSS/PSA version, API, and admission checks. `CNI_UPGRADE` triggers NetworkPolicy, DNS/NAT/IPv6, and flow telemetry regressions. A new sidecar triggers image digest, signature, RBAC, and network/host-mount review; a new admin ingress triggers auth/data exposure checks. A diff script alone never proves new paths are secure.

### 31.3. Extension

If `secretsProvider` changes, add reviews for KMS IAM/TLS/CSI, rotation, availability, and logging. Even when a workload is **removed**, check whether data/credentials/registry artifacts and network access were cleanly deprovisioned; “deployment deleted” does not revoke keys automatically.

### 31.4. Limitations

The fixture compares only declared fields, without reading live architecture, analyzing DFD edges, or finding hidden dependencies. In real environments, event buses, CMDBs, GitOps, registries, and service ownership require provenance and access controls.

## 32. Lab B — DFD Trust Boundaries and Paths Reaching Data Zones

### 32.1. Goal

Analyze a synthetic graph to identify paths reaching sensitive data. Uses BFS over directed edges—**never scans networks or calls real services**. Reachability models logical paths only and does not prove API permissions.

~~~python
from collections import deque

graph = {
    "internet": {"public-gateway"},
    "public-gateway": {"frontend"},
    "frontend": {"payments-api"},
    "payments-api": {"payments-db", "audit-service"},
    "audit-service": {"payments-db"},
    "payments-db": set(),
}
zones = {
    "internet": "untrusted",
    "public-gateway": "edge",
    "frontend": "workload",
    "payments-api": "workload",
    "audit-service": "security",
    "payments-db": "data",
}

def path_to(graph, start, destination):
    queue = deque([(start, [start])])
    visited = {start}
    while queue:
        node, path = queue.popleft()
        if node == destination:
            return path
        for peer in sorted(graph.get(node, set())):
            if peer not in visited:
                visited.add(peer)
                queue.append((peer, path + [peer]))
    return None

path = path_to(graph, "internet", "payments-db")
assert path == ["internet", "public-gateway",
                "frontend", "payments-api", "payments-db"]
boundaries = [
    (a, b) for a, b in zip(path, path[1:])
    if zones[a] != zones[b]
]
assert boundaries == [
    ("internet", "public-gateway"),
    ("public-gateway", "frontend"),
    ("payments-api", "payments-db"),
]
print("LAB_B_PASS_TRUST_BOUNDARY_PATH", boundaries)
~~~

### 32.2. Interpretation

A path from the Internet to the database does not mean the Internet can query the DB directly; authenticated/authorized APIs along the chain enforce checks. Still, the DFD reveals **where controls must sit and be verified**: edge auth, frontend→API identity, API→DB permissions, and data auditing. If paths route via `audit-service`, inspect alternate routes too, not only the shortest BFS path.

### 32.3. Exercise

Add an edge `frontend→audit-service` in the simulation and discuss why a proxy/sidecar with a path to data needs L7 authorization in addition to NetworkPolicy. Do not issue network requests or probe real endpoints.

### 32.4. Limitations

The graph omits exploit preconditions, token reuse, ports/protocols, NAT, policy precedence, and tenant identities. It produces **assessment questions**, not proof of an actual vulnerability.

## 33. Lab C — Building a Threat Register Linked to STRIDE, Controls, and Tests

### 33.1. Goal

Ensure every threat has a unique ID, STRIDE category, owner, asset, control, and evidence/test. The fixture checks schema completeness only and does not measure live control effectiveness.

~~~python
threats = [
    {
        "id": "TH-IMAGE-01", "stride": "Tampering",
        "asset": "image-release", "owner": "supply-chain-team",
        "control": "OCI-DIGEST-PIN", "test": "TST-REGISTRY-DIGEST",
    },
    {
        "id": "TH-RBAC-02", "stride": "Elevation of Privilege",
        "asset": "serviceaccount-api", "owner": "platform-security",
        "control": "RBAC-LEAST-PRIVILEGE", "test": "TST-AUTHZ-SCOPE",
    },
    {
        "id": "TH-NET-03", "stride": "Information Disclosure",
        "asset": "payment-data-zone", "owner": "network-team",
        "control": "NETWORK-SEGMENTATION", "test": "TST-ALLOW-DENY",
    },
]
known_strides = {
    "Spoofing", "Tampering", "Repudiation",
    "Information Disclosure", "Denial of Service",
    "Elevation of Privilege",
}
required = {"id", "stride", "asset", "owner", "control", "test"}

def register_findings(items):
    errors = []
    ids = [x.get("id") for x in items]
    if len(ids) != len(set(ids)):
        errors.append("DUPLICATE_THREAT_ID")
    for index, item in enumerate(items):
        if not required.issubset(item) or any(not item.get(k) for k in required):
            errors.append("MISSING_REQUIRED_FIELD:" + str(index))
        if item.get("stride") not in known_strides:
            errors.append("INVALID_STRIDE:" + str(index))
    return errors

assert register_findings(threats) == []
broken = threats + [{**threats[0], "owner": ""}]
assert "DUPLICATE_THREAT_ID" in register_findings(broken)
assert "MISSING_REQUIRED_FIELD:3" in register_findings(broken)
print("LAB_C_PASS_THREAT_REGISTER_SCHEMA")
~~~

### 33.2. Proper Governance Expectations

Real governance also captures attack preconditions/paths, data impact, inherent/residual risk, evidence dates/statuses, exception expiries, and approvals. Complete fields do not prove threat-model quality; they prevent basic omissions and maintain traceability.

### 33.3. Never Reduce Risk Automatically Based on Control Count

A threat listing three declared yet unenforced controls may be riskier than one with a single well-verified control. Never score solely by counting dictionary entries; reviewers require independent effectiveness and gap evidence.

## 34. Lab D — Baseline Applicability and Control Coverage

### 34.1. Goal

Avoid misapplying a Kubernetes-only rule to a standalone Docker host, and avoid improperly marking in-scope workloads `NOT_APPLICABLE`. All states and applicability rules in this fixture are **synthetic**, not an official CIS/PSS evaluator.

~~~python
baseline = {
    "OCI-DIGEST-PIN": {"appliesTo": {"k8s-app", "docker-app"}},
    "PSA-RESTRICTED": {"appliesTo": {"k8s-app"}},
    "DOCKER-DAEMON-ACCESS": {"appliesTo": {"docker-host"}},
    "RUNTIME-SECURITY-CONFIG": {"appliesTo": {"k8s-app", "docker-app"}},
}
assets = [
    {"id": "payments-api", "type": "k8s-app",
     "observed": {"OCI-DIGEST-PIN": True,
                  "PSA-RESTRICTED": True,
                  "RUNTIME-SECURITY-CONFIG": False}},
    {"id": "build-host-1", "type": "docker-host",
     "observed": {"DOCKER-DAEMON-ACCESS": True}},
]

def evaluate(asset, controls):
    report = {}
    for control, rule in controls.items():
        if asset["type"] not in rule["appliesTo"]:
            report[control] = "NOT_APPLICABLE_BY_SYNTHETIC_SCOPE"
        elif control not in asset["observed"]:
            report[control] = "NOT_VERIFIED_NO_DATA"
        elif asset["observed"][control] is True:
            report[control] = "CONFIG_PASS_FIXTURE"
        else:
            report[control] = "CONFIG_FAIL_FIXTURE"
    return report

app_result = evaluate(assets[0], baseline)
host_result = evaluate(assets[1], baseline)
assert app_result["RUNTIME-SECURITY-CONFIG"] == "CONFIG_FAIL_FIXTURE"
assert app_result["DOCKER-DAEMON-ACCESS"].startswith("NOT_APPLICABLE")
assert host_result["PSA-RESTRICTED"].startswith("NOT_APPLICABLE")
assert host_result["DOCKER-DAEMON-ACCESS"] == "CONFIG_PASS_FIXTURE"
print("LAB_D_PASS_BASELINE_SCOPE")
~~~

### 34.2. Never Use Overly Abstract Rule Lists in Production

`OCI-DIGEST-PIN` and `PSA-RESTRICTED` are illustrative control IDs, **not official CIS Benchmark mappings**. Production scoring requires Kubernetes/CIS/PSS versions, profiles, managed responsibilities, concrete asset configurations, and reviewers—never turn Booleans like `observed=True` directly into enforcement proof.

### 34.3. Expected Outcome

Non-applicable controls carry justification. Controls lacking evidence remain `NOT_VERIFIED`, never PASS. Failed controls trigger remediation tickets. Reporting denominators must still include in-scope yet unobservable assets to prevent inflating compliance rates by silently dropping them.

## 35. Lab E — PSA `enforce` vs. `warn`/`audit`: Evaluating Labels

### 35.1. Goal

Inspect namespace PSA labels to catch mistakes like “Restricted set to `warn` only” or missing version pins. Evaluates synthetic dictionaries without creating namespaces or modifying admission policies.

~~~python
PREFIX = "pod-security.kubernetes.io/"
good_labels = {
    PREFIX + "enforce": "restricted",
    PREFIX + "enforce-version": "v1.31",
    PREFIX + "audit": "restricted",
    PREFIX + "audit-version": "v1.31",
    PREFIX + "warn": "restricted",
    PREFIX + "warn-version": "v1.31",
}

def psa_review(labels, required_version="v1.31"):
    findings = []
    if labels.get(PREFIX + "enforce") != "restricted":
        findings.append("NOT_ENFORCING_RESTRICTED")
    if labels.get(PREFIX + "enforce-version") != required_version:
        findings.append("VERSION_NOT_PINNED_TO_REVIEW")
    for mode in ("audit", "warn"):
        if labels.get(PREFIX + mode) != "restricted":
            findings.append("MODE_NOT_RESTRICTED:" + mode)
        if labels.get(PREFIX + mode + "-version") != required_version:
            findings.append("MODE_VERSION_DIFFERS:" + mode)
    return findings

assert psa_review(good_labels) == []
warn_only = {k: v for k, v in good_labels.items()
             if not k.endswith("enforce")
             and not k.endswith("enforce-version")}
assert "NOT_ENFORCING_RESTRICTED" in psa_review(warn_only)
using_latest = {**good_labels,
                PREFIX + "enforce-version": "latest"}
assert "VERSION_NOT_PINNED_TO_REVIEW" in psa_review(using_latest)
print("LAB_E_PASS_PSA_LABEL_REVIEW")
~~~

### 35.2. Important Caveats

Using `latest` is **not inherently wrong**; this lab deliberately requires a **reviewed fixed version** for reproducible comparisons. Organizations may opt for `latest` alongside upgrade regression policies, provided they document the rationale. PSS Restricted evolves across Kubernetes releases; `v1.31` is purely a contextual fixture, not mandatory across all clusters.

### 35.3. PSA Modes Alone Are Not Full Runtime Enforcement

Even `enforce: restricted` does not prove every running Pod complies: legacy Pods, exemptions, and other admission paths may exist. Reviews require inspecting PodSpecs/runtime state and administrator-configured plugin exemptions; static label checks are only one piece.

## 36. Lab F — Evidence Expiring from Configuration Changes Before 30 Days

### 36.1. Goal

Implement an evidence-freshness decision function tracking both **age and invalidating events**. Uses a fixed UTC reference timestamp so results stay reproducible regardless of when learners run the code.

~~~python
from datetime import datetime, timezone, timedelta

now = datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)
evidence = {
    "id": "EVD-NET-001",
    "control": "NETWORK-SEGMENTATION",
    "assetUID": "pod-uid-synthetic-001",
    "policyRevision": "netpol-rev4",
    "capturedAt": datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc),
}
current = {"assetUID": "pod-uid-synthetic-001",
           "policyRevision": "netpol-rev4"}
events = [
    {"control": "NETWORK-SEGMENTATION", "kind": "CNI_UPGRADE",
     "at": datetime(2026, 12, 12, 0, 0, tzinfo=timezone.utc)},
]

def evidence_status(record, state, changes, at=now, max_age_days=30):
    age = at - record["capturedAt"]
    if age < timedelta(0):
        return "REVIEW_FUTURE_TIMESTAMP"
    if age > timedelta(days=max_age_days):
        return "STALE_AGE"
    if (record["assetUID"] != state["assetUID"]
            or record["policyRevision"] != state["policyRevision"]):
        return "STALE_ASSET_OR_POLICY_CHANGE"
    if any(event["control"] == record["control"]
           and record["capturedAt"] < event["at"] <= at
           for event in changes):
        return "STALE_INVALIDATING_EVENT"
    return "CURRENT_BY_FIXTURE_RULES"

assert evidence_status(evidence, current, events) == (
    "STALE_INVALIDATING_EVENT")
assert evidence_status(evidence, current, []) == (
    "CURRENT_BY_FIXTURE_RULES")
changed = {**current, "assetUID": "new-synthetic-pod-uid"}
assert evidence_status(evidence, changed, []) == (
    "STALE_ASSET_OR_POLICY_CHANGE")
print("LAB_F_PASS_EVIDENCE_INVALIDATION")
~~~

### 36.2. Interpretation

CNI flow evidence captured on Dec 10 is no longer sufficient after a Dec 12 upgrade, well before the 30-day schedule; key tests must rerun. Likewise, changing a Pod UID, image digest, or policy revision breaks equivalence with the old artifact. Never assume evidence remains valid solely because the file was untouched.

### 36.3. Limitations

Real control dependencies are far richer than the fixture’s control name string: a CNI upgrade can also affect DNS, API/Services, and runtime sensors. Reviewers must maintain and audit trigger mappings; code will not catch every hidden side effect.

## 37. Lab G — Remediation Prioritization and Non-Negotiable Guardrails

### 37.1. Goal

Demonstrate triage using an **illustrative** risk score plus mandatory escalation when a non-negotiable control fails. Never treat likelihood × impact as a universal ranking formula.

~~~python
findings = [
    {"id": "F-CVE", "likelihood": 4, "impact": 4,
     "knownExploitation": True, "nonNegotiable": False},
    {"id": "F-ROOT", "likelihood": 2, "impact": 5,
     "knownExploitation": False, "nonNegotiable": True},
    {"id": "F-LOG", "likelihood": 3, "impact": 2,
     "knownExploitation": False, "nonNegotiable": False},
]

def triage(item):
    if item["nonNegotiable"]:
        return "ESCALATE_MANDATORY_CONTROL"
    score = item["likelihood"] * item["impact"]
    if item["knownExploitation"] and score >= 12:
        return "URGENT_REMEDIATION"
    if score >= 12:
        return "HIGH_PRIORITY_REMEDIATION"
    return "SCHEDULED_REMEDIATION"

result = {item["id"]: triage(item) for item in findings}
assert result == {
    "F-CVE": "URGENT_REMEDIATION",
    "F-ROOT": "ESCALATE_MANDATORY_CONTROL",
    "F-LOG": "SCHEDULED_REMEDIATION",
}
assert findings[1]["likelihood"] * findings[1]["impact"] == 10
print("LAB_G_PASS_RISK_TRIAGE_MODEL", result)
~~~

### 37.2. Report Takeaways

A privileged container `F-ROOT` scoring 10 still escalates due to a non-negotiable guardrail. Never blindly sort by score and waive everything below a threshold. `knownExploitation=True` must rely on authorized threat intelligence and asset exposure, not user assertions.

### 37.3. Limitations

Production risk analysis weighs data sensitivity, regulatory mandates, availability, exploit preconditions, control confidence, and aggregation; 1–5 scales vary per organization. Code never replaces the risk owner or modifies workloads.

## 38. Lab H — Scoped Exceptions with Expirations and Approvers

### 38.1. Goal

Simulate checking an exception before relaxing a hardening control. Missing approvals, expirations, or out-of-scope targets must result in rejection/HOLD even if recorded in JSON/YAML.

~~~python
from datetime import date

review_day = date(2026, 12, 14)
exception = {
    "id": "EX-DAEMON-001",
    "control": "NO_PRIVILEGED_WORKLOAD",
    "namespace": "platform-agents",
    "workload": "vendor-cni-agent",
    "approvedBy": "approved-risk-owner-fixture",
    "compensatingControlsVerified": True,  # MOCK
    "expiresOn": date(2027, 1, 15),
    "revoked": False,
}

def exception_verdict(record, namespace, workload, today=review_day):
    if record.get("revoked") is True:
        return "REJECT_REVOKED"
    if record.get("expiresOn") is None or today > record["expiresOn"]:
        return "REJECT_EXPIRED"
    if not record.get("approvedBy"):
        return "REJECT_NO_INDEPENDENT_APPROVAL"
    if record.get("compensatingControlsVerified") is not True:
        return "REJECT_UNVERIFIED_COMPENSATING_CONTROL"
    if (record.get("namespace") != namespace
            or record.get("workload") != workload):
        return "REJECT_OUT_OF_SCOPE"
    return "ACCEPT_FIXTURE_EXCEPTION_ONLY"

assert exception_verdict(
    exception, "platform-agents", "vendor-cni-agent"
) == "ACCEPT_FIXTURE_EXCEPTION_ONLY"
assert exception_verdict(
    exception, "customer-prod", "unrelated-app"
) == "REJECT_OUT_OF_SCOPE"
assert exception_verdict(
    {**exception, "expiresOn": date(2026, 12, 1)},
    "platform-agents", "vendor-cni-agent"
) == "REJECT_EXPIRED"
assert exception_verdict(
    {**exception, "approvedBy": ""},
    "platform-agents", "vendor-cni-agent"
) == "REJECT_NO_INDEPENDENT_APPROVAL"
print("LAB_H_PASS_EXCEPTION_LIFECYCLE")
~~~

### 38.2. Explanation

An exception granted to a CNI agent never permits an unrelated app in `customer-prod` to run privileged. `approvedBy` here is a mock string; production requires verified approver identity/authorization, signed/auditable records, exact image digest/SA/node scope, risk register linkage, and expiry. Never honor an expired exception just because a wiki page remains up.

### 38.3. Event-Driven Revocation

If a vendor image digest updates, a CVE exploit publishes, a signer is revoked, or telemetry drops out, an exception may terminate well ahead of `expiresOn`. Real governance tools pair event-triggered invalidations with live asset identity checks.

## 39. Lab I — Reviewing a Manifest with Hardening Violations

### 39.1. Goal

Spot hazardous settings on paper, map them to threat/control IDs, and specify follow-up evidence. **Never apply this manifest**; it is a `BAD_CONFIG_FIXTURE`, not a deployment example.

~~~yaml
# INTENTIONALLY UNSAFE TRAINING SAMPLE.
# DO NOT APPLY / DEPLOY / DRY-RUN AGAINST PRODUCTION.
apiVersion: v1
kind: Pod
metadata:
  name: review-unsafe-example
  namespace: security-review-lab
spec:
  hostNetwork: true
  automountServiceAccountToken: true
  containers:
    - name: legacy-worker
      image: registry.example.invalid/legacy/worker:latest
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
        runAsUser: 0
      resources: {}
~~~

### 39.2. Review Table

| Detail | Related threat/control | Recommendation |
|---|---|---|
| `image: ...:latest` | Supply-chain tag drift TH-01 | Pin approved immutable digest; verify signing/SBOM |
| `hostNetwork: true` | Pod→node network TH-03/TH-09 | Use standard Pod networking absent a verified exception |
| `privileged: true` | Node/host privilege escalation | Remove; enforce minimal caps and zero host mounts |
| `runAsUser: 0` | Running as root in container | Non-root image/runtime UID; verify file ownership |
| `allowPrivilegeEscalation: true` | Process can gain privileges | Set `false` when unneeded; review runtime behavior |
| Token automount `true` | ServiceAccount API exposure | Disable when unneeded; apply least-privilege RBAC otherwise |
| Missing seccomp profile | Undeclared syscall boundary | Use `RuntimeDefault` or an approved profile |
| Missing resource limits | DoS / resource exhaustion | Set requests/limits matching SLO |
| Missing ingress/egress controls in snippet | Unverified network posture | Inventory real CNI policies/paths; never infer DENY |

### 39.3. Submission

~~~text
Selected threat IDs and attack preconditions:
Desired baseline/benchmark versions:
Violations observed in YAML fixture:
Controls that cannot be evaluated from PodSpec:
PSA mode/version and exemptions needed:
Proposed remediation PR and owner:
Runtime/authorization/network evidence needed:
Result: CONFIG_FAIL_FIXTURE; LIVE_EFFECTIVENESS_NOT_TESTED
~~~

### 39.4. Limitations

A PodSpec alone cannot confirm host kernel vulnerabilities, signing trust, RBAC permissions, or policy enforcement. Without namespace labels and cluster version, you cannot assert exact PSA rejection behavior; note that it breaches key guardrails requiring versioned PSS checks. Never turn this lab into deploying a privileged workload.

## 40. Lab J — Read-Only Kubernetes Metadata Observation

### 40.1. Prerequisites

Run strictly on a test cluster with scoped `get/list` permissions and an existing `security-review-lab` namespace. Without authorization, record `NOT_EXECUTED`; never create namespaces, Pods, Secrets, or RoleBindings, and never use cluster-admin.

~~~bash
# AUTHORIZED TEST CLUSTER ONLY. READ-ONLY API requests.
kubectl config current-context
kubectl version --client

# Namespace labels, including any PSA modes and pinned versions:
kubectl get namespace security-review-lab --show-labels

# List only metadata for owned lab resources:
kubectl -n security-review-lab get pods -o wide
kubectl -n security-review-lab get deployments
kubectl -n security-review-lab get networkpolicies
kubectl -n security-review-lab get serviceaccounts

# Observe a lab-owned Pod identity and selected security fields:
kubectl -n security-review-lab get pod LAB_POD \
  -o jsonpath='{.metadata.uid}{" "}{.spec.serviceAccountName}{"\n"}'
kubectl -n security-review-lab get pod LAB_POD \
  -o jsonpath='{range .spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'

# Check current authorized reviewer's RBAC decision, not Secret contents:
kubectl -n security-review-lab auth can-i list secrets
~~~

### 40.2. Interpreting Results Correctly

`get pods` / `get networkpolicies` return metadata/control-plane state—**they do not verify CNI packet enforcement or OCI signature provenance**. `auth can-i list secrets` does not expose Secret contents; the reviewer’s expected result depends on assigned permissions rather than mandating `no` across every role. Image spec references do not prove runtime bytes or signatures. For deeper checks, Platform/Security supplies sanitized runtime evidence.

### 40.3. Avoid Overly Broad Read Commands

Never run `kubectl get secrets -A -o yaml`, run out-of-scope `kubectl describe secret`, or `kubectl exec` into Pods to dump environments. Never post internal IPs or node hostnames publicly. If RBAC returns `Forbidden`, stop and log an evidence gap rather than escalating privileges.

### 40.4. Observation Record

~~~text
Context/namespace authorized:
Kubernetes client/server version known:
Namespace PSS/PSA labels observed:
Pod owner/UID/image references:
Declared ServiceAccount and token setting:
NetworkPolicy metadata observed:
CNI enforcement/global policies: NOT_VERIFIED
Effective runtime caps/seccomp/UID: NOT_VERIFIED_BY_API_ONLY
Secrets content retrieved: NO
Reviewer account, time, evidence redaction:
~~~

## 41. Lab K — Server-Side Dry-Run to Test Admission Without Deploying

### 41.1. Prerequisites

**Use only** in a lab cluster/namespace where you hold `create pods` rights for server dry-run, after Platform confirms admission webhooks declare compatible `sideEffects`. Without approval or if webhooks risk side effects, mark `NOT_EXECUTED`. This tests neither the data plane, image pulls, nor signer verification.

### 41.2. Restricted-Oriented Pod Fixture

~~~bash
# POSIX shell / Bash, AUTHORIZED TEST CLUSTER ONLY.
kubectl config current-context

# Server-side dry-run: API validates/admission-handles request without
# persisting Pod when the API/webhooks support dry-run correctly.
kubectl -n security-review-lab create --dry-run=server -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: review-pod-dryrun
  namespace: security-review-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/training/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
YAML
~~~

Image digest `sha256:aaaaaaaa...` is a **64-hex fixture**, the hostname is an example domain, and the image does not exist; dry-run neither launches a container nor pulls images. If an admission webhook enforces signature/registry verification, the request may fail because the image does not exist—which is not a PSA defect. Never set policies to fail-open just so the fixture passes.

### 41.3. Interpreting API Outcomes

| API outcome | Meaning | Do not conclude |
|---|---|---|
| Request accepted (dry-run) | Current API/admission pipeline accepts the PodSpec | Image is pullable or workload has runtime security |
| PSA restricted violation | Admission policy rejects specific fields | That all running Pods are Restricted |
| RBAC Forbidden | Principal lacks permission to submit the request | That the Pod broke security controls |
| Webhook dry-run sideEffect/error | Admission compatibility needs review | That CNI/NetworkPolicy is not enforcing |
| Timeout | Control-plane/connectivity issue | That runtime will fail or succeed |

### 41.4. Post-Check

True dry-run persists nothing, so `kubectl delete` is unnecessary. Read-only lookup of `review-pod-dryrun` can confirm absence if needed; if a pre-existing object already shares that name, do not assume dry-run created it, and never delete objects you do not own.

### 41.5. Conclusion

~~~text
Lab K: PASS / FAIL / INCONCLUSIVE / NOT_EXECUTED
Authorized context/namespace:
PSA mode/version and exemptions:
Admission webhook dry-run compatibility:
Dry-run request result:
Persisted resources changed: NO (expected)
Actual runtime UID/caps/LSM: NOT_TESTED
Registry signature/SBOM/CVE: NOT_VERIFIED
CNI/network effects: NOT_TESTED
Required further integration evidence:
~~~

## 42. Lab L — Tabletop: Delayed Review Discovers Hardening Drift

### 42.1. Synthetic Scenario

~~~text
QUARTERLY-REVIEW-TRAINING-042
Day 01: Threat model v1.2 approved; payments API has restricted PSA, no external egress.
Day 18: CNI upgraded; rollout succeeded but no NetworkPolicy flow regression.
Day 26: New "support-exporter" sidecar introduced with image :latest and mounted token.
Day 30: PSA namespace changed from enforce=restricted to warn=restricted for troubleshooting.
Day 34: An allow-all egress policy was added to resolve a DNS timeout.
Day 38: Vulnerability DB scan report from Day 01 is reused for prod approval.
Day 43: Security incident reports outbound flow to an unapproved destination.
Day 44: Service owner says "last month's CIS review was green".
Day 45: Governance committee must decide closure, containment and remediation.
~~~

This is a paper tabletop. **Do not** launch Pods with tokens, open proxies to the Internet, or use production clusters to simulate exfiltration.

### 42.2. Role-Based Questions

| Role | Must answer |
|---|---|
| Service owner | Which feature caused the new outbound flow? Which data/access paths are affected? |
| Platform/CNI owner | Did the upgrade alter policy enforcement? Which allow rules select those Pods? |
| Security reviewer | Which threat IDs are stale? Does PSA `warn` block Pods? |
| Supply-chain owner | What are sidecar digest/signing/provenance? CVE DB freshness? |
| SOC/IR | Active exfiltration or benign flow? Evidence/process/token scope? |
| Risk owner | Is there a valid exception/approval for bypassing deny, with expiry? |
| SRE | How do containment/rollback impact DNS, DB, SLOs, and customer traffic? |
| Auditor | Which items are VERIFIED, FAIL, CONFIG_ONLY, NOT_VERIFIED? |

### 42.3. Expected Answers

1. **Prior review is no longer intact**: CNI/PSA/egress/sidecar/scan DB changes are triggers. Never treat “CIS green” last month as current state.
2. `warn=restricted` **does not reject** violating Pods; audit `enforce` labels/exemptions and running Pods. Do not flip production abruptly without a readiness/rollout plan.
3. Allow-all egress defeats an empty default-deny NetworkPolicy; examine the **union of allow rules**, CNI-specific controls, and measured flows.
4. The `:latest` sidecar requires resolving its digest, verifying signer/attestation, checking SA/token mounts, and auditing RBAC/egress paths; tag swaps or rebuilds create new artifact identities.
5. Stale vulnerability DB reports do not prove current posture; re-evaluate exact digests, advisories, exploitability, and exception policy.
6. If active harm exists, engage authorized IR containment, preserve forensic evidence/Pod UIDs/process timelines, and revoke compromised credentials immediately—do not wait for a quarterly committee.
7. Update the threat register: TH-03 privileged/PSA, TH-04 token, TH-05/TH-06 network, TH-08 scan freshness, TH-10 monitoring; assign owners, impacts, and tests.
8. Propose remediation: restore approved PSA `enforce`, pin/verify sidecar digest, scope tokens/SA, fix narrow egress allows, run positive/negative flow tests, and monitor SLOs.
9. Any exception requires an independent risk owner, exact scope, compensating controls, and expiry—no open-ended “troubleshooting” passes.
10. Conclude `HOLD/NEED_EVIDENCE` for unverified controls; never close an incident simply because an alert vanished.

### 42.4. Submission Sheet

~~~text
Current review baseline / applicable benchmark versions:
Material changes since last reviewed snapshot:
Threat assumptions invalidated:
Critical assets and data/trust boundaries:
Matching control IDs and current evidence levels:
PSA enforcement reality and any exemptions:
NetworkPolicy additive-allow and CNI verification:
Sidecar provenance, image digest, token/RBAC:
CVE scan freshness and risk:
Active IR containment / credential actions, if required:
RACI owners / approval / remediation deadlines:
Positive and negative verification plan:
Risk exceptions and expiry:
Decision: APPROVED / HOLD / APPROVED_WITH_EXCEPTION / NEED_EVIDENCE:
Next review date plus event triggers:
~~~

### 42.5. Grading Criteria

PASS if the team recognizes review invalidation, separates intended/configured/enforced states, prioritizes IR on active harm, avoids production mutations in class, and assigns time-bound action owners and evidence checks. FAIL if recommending only “rescan and mark compliant” or bulk-deleting policies/Pods to make dashboards green again.

## 43. Governance Checklist for Every Threat Model and Hardening Review

### A. Scope and Accountability

- [ ] Exact service/module/cluster/tenant scope and business owner documented.
- [ ] Data classification, Internet exposure, criticality, and availability targets recorded.
- [ ] Architecture version, DFD/trust-boundary snapshot, and change history captured.
- [ ] All app/init/sidecar images, workloads, namespaces, nodes, and identities inventoried.
- [ ] Outsourced/managed control-plane responsibilities and provider evidence documented.
- [ ] RACI aligned across technical owner, risk owner, verifier, approver, and auditor.
- [ ] Control author is not the sole reviewer when independence is required.
- [ ] Benchmark/profile/version matched to distribution/kernel/CNI/CRI.
- [ ] Every `NOT_APPLICABLE` or provider-managed check carries rationale/evidence.
- [ ] Periodic schedule has exact dates alongside event-driven triggers.
- [ ] Cluster-admin is never used for labs or routine reviews.
- [ ] No tokens, private keys, or customer data placed into review reports.

### B. Threat Model and Risk Register

- [ ] Entry points, ingress routes, egress paths, data flows, and sensitive data re-verified.
- [ ] CI→registry→GitOps→admission→runtime chain and trust boundaries mapped.
- [ ] Namespace/tenant boundaries verified as real network/auth isolation, not merely labels.
- [ ] STRIDE analyzed per asset/flow rather than copied as a generic list.
- [ ] Every threat has ID, owner, preconditions/path, impacted asset, and control objective.
- [ ] Indirect paths via proxies/service meshes/backends/token reuse evaluated where relevant.
- [ ] Compromise of builders, signers, registries, and cloud IAM assessed.
- [ ] Host/node/CRI/kernel trust scenarios, privileged node agents, and exception paths included.
- [ ] Data exposure, availability, insider misuse, and missing observability scenarios covered.
- [ ] Mitigated threats retain history and reopen conditions.
- [ ] Altered prior assumptions backed by decisions and verification evidence.
- [ ] Inherent risk, residual risk, and confidence tracked separately, not collapsed to one number.
- [ ] Non-negotiable controls escalate rather than hiding inside average scores.

### C. Supply Chain, Images, and Registry

- [ ] Dockerfile/base images pinned by digest; CI source commits and builders verified.
- [ ] Build args/env never embed Secrets into image layers or history.
- [ ] Runtime images minimized with appropriate dependency lockfiles and package update policies.
- [ ] Root OCI manifest/index digest and child platform digests recorded.
- [ ] Release promotion avoids rebuilding images per environment.
- [ ] SPDX/CycloneDX SBOM covers subject/scope with signed evidence where required.
- [ ] Builder/CI/workflow provenance verified against an identity allowlist, not arbitrary signers.
- [ ] Image signature valid **and** signer authorized for target repository/environment.
- [ ] Scanner CVE DB snapshot/version and exception/VEX freshness meet policy.
- [ ] New exploited advisories trigger re-evaluation even when image digests stay unchanged.
- [ ] Registry RBAC/TLS/auditing, tag immutability, and retention/garbage collection reviewed.
- [ ] OCI referrers/signatures/SBOMs copied and verified at destination during registry mirroring.
- [ ] Production admission blocks untrusted/unapproved digests per policy version.
- [ ] Approved rollback digests retain blobs, signatures, and current risk clearance.

### D. Runtime, Pod Security, and Nodes

- [ ] PSS Baseline/Restricted applicability and PSA enforce/audit/warn verified per namespace.
- [ ] Namespace PSA versions pinned/evaluated per cluster upgrade policy.
- [ ] PSA warn/audit never confused with enforce; audit annotations collected where needed.
- [ ] PSA user/runtimeClass/namespace exemptions audited for effective scope.
- [ ] Older Pods pre-dating enforcement reviewed (PSA lacks retroactive eviction).
- [ ] App/init/ephemeral containers do not run privileged absent approved exceptions.
- [ ] HostPID/hostIPC/hostNetwork/hostPath/device mounts restricted by trust boundary.
- [ ] Non-root UID/GID, no privilege escalation, and dropped capabilities applied where feasible.
- [ ] Seccomp `RuntimeDefault`/`Localhost` profiles verified on runtime/node, not just Pod YAML.
- [ ] AppArmor/SELinux modes and profile availability verified per kernel/OS.
- [ ] Read-only rootfs, writable scratch/volumes, and file permissions tested.
- [ ] Requests/limits, resource quotas, and PDB/availability reviewed before rollout.
- [ ] Node OS/kernel/kubelet/CRI/CNI patch state and hardening owner clear.
- [ ] Privileged platform agents scoped to exact component/image/SA/node and expiry.
- [ ] Docker/CRI sockets never mounted into app workloads for “security observability.”

### E. RBAC, Secrets, and Data Access

- [ ] Workloads use dedicated ServiceAccounts or document why omitted.
- [ ] `automountServiceAccountToken` set `false` when apps do not call the Kubernetes API.
- [ ] Where tokens are needed, issuer, audience, TTL, bound object, and rotation verified.
- [ ] Roles/RoleBindings/ClusterRoles/ClusterRoleBindings free of excess verbs/resources/secrets.
- [ ] Cloud IAM/workload identity mapping and cross-account permissions reviewed.
- [ ] Rights to patch Pods/Deployments/namespace labels/NetworkPolicies prevent policy bypass.
- [ ] Secrets absent from source, image layers, Docker history, and public logs.
- [ ] Base64 Kubernetes Secrets never mistaken for encryption; KMS/etcd at-rest controls verified.
- [ ] External secret providers/CSI mounts reviewed for IAM, TLS, logging, and availability.
- [ ] Credentials shared across tenants/environments separated and rotated per policy.
- [ ] Revocation tests / issuer audits performed rather than merely deleting Secret resources.
- [ ] PVs/PVCs/backup snapshots/residency/retention and data deletion reviewed.

### F. Network Segmentation, DNS, Proxies, and Hosts

- [ ] Approved source–destination–protocol–port–direction ALLOW/DENY matrix exists.
- [ ] CNI version and real NetworkPolicy enforcement verified; API objects alone are insufficient.
- [ ] **All matching NetworkPolicies** reviewed for additive allow union and `policyTypes` direction.
- [ ] `namespaceSelector` + `podSelector` in one peer is AND; separate peers are OR.
- [ ] Namespaces not treated as firewalls; ServiceAccounts do not automatically restrict traffic.
- [ ] Service VIP/Pod IP/backend, direct-IP, NodePort/Ingress/Gateway paths reviewed.
- [ ] DNS/CoreDNS/NodeLocal DNSCache/DoH and proxy bypass paths scoped.
- [ ] IPv4/IPv6, named ports, TCP/UDP/SCTP, and IPBlock/NAT behavior checked.
- [ ] HostNetwork/kubelet/node exceptions and secondary CNI/Multus have separate control-plane checks.
- [ ] Service mesh mTLS/L7 authorization evaluated distinctly from L4 NetworkPolicy.
- [ ] Existing sessions/conntrack accounted for during containment checks.
- [ ] Negative tests pair with positive controls, healthy targets, and CNI/firewall verdicts.
- [ ] `0.0.0.0/0` never opened merely to fix DNS bugs or force green tests.
- [ ] When live tests cannot run, marked `INCONCLUSIVE/NOT_EXECUTED`, never PASS.

### G. Runtime Evidence, Monitoring, and Incident Readiness

- [ ] Kubernetes audit, CNI flow, runtime logs, and backend/IAM telemetry have owners and retention.
- [ ] Collector health, drops, and sampling measured rather than inferring absence-of-events = safe.
- [ ] Logs/snapshots include UTC timestamps, correlation IDs, source identities, and custody rules.
- [ ] Security/IR holds dedicated evidence collection access without elevating app Pod privileges.
- [ ] Runbooks exist to revoke/rotate tokens and contain Pods/network/nodes by severity.
- [ ] Never delete Pods or drain nodes before weighing volatile evidence and controller recreation.
- [ ] Incident response / tabletop drills executed on schedule and after near misses/incidents.
- [ ] Admission policy fail behaviors and change controls reviewed.
- [ ] Sensor failures reopen impacted threats/controls and re-evaluate risk.
- [ ] No raw PII, credentials, or proprietary payloads placed in learner reports.

### H. Risks, Exceptions, and Remediation

- [ ] Inherent/residual risk and control confidence documented per threat.
- [ ] Authorized risk owner distinct from exception requester and approver.
- [ ] Exceptions scoped to exact asset/identity/image digest/control version with justification.
- [ ] Compensating controls **verified**, not paper-only claims.
- [ ] Time expirations and invalidating events monitored; never unconditionally auto-renewed.
- [ ] Critical/non-negotiable findings escalated immediately, not buried inside aggregate KPIs.
- [ ] Findings carry owners, deadlines, PR/change tickets, and clear acceptance criteria.
- [ ] Closed only after appropriate effective runtime/security tests PASS.
- [ ] Remediations generating new image digests/revisions receive refreshed evidence.
- [ ] CI/admission/regression gates updated to prevent recurring drift.
- [ ] Post-change health/SLO and rollback readiness verified.
- [ ] Provider-managed/no-access gaps explicitly stated with follow-up plans.

### I. Review Record and Re-Evaluation Schedule

- [ ] Snapshot records baseline version, affected assets, team owners, and review date.
- [ ] DFD, threat register, and control mapping updates are versioned and audited.
- [ ] Evidence cites exact object UID/digest, method, timestamp, and expiration.
- [ ] `VERIFIED`, `CONFIG_ONLY`, `FAIL`, `INCONCLUSIVE`, `EXEMPTED`, and `N/A` cleanly distinguished.
- [ ] Formal decision (`APPROVE/HOLD/APPROVED_WITH_CONDITION`) signed by proper authority.
- [ ] Deadlines, triggers, and next periodic review date recorded.
- [ ] Relevant findings shared with App, Platform, SOC/SRE, Security, and data owners.
- [ ] Applying a “compliant” badge alone never treated as completing a review.

## 44. Thirty Common Scenarios and Analytical Answers

### Scenario 1 — Threat Model Unchanged After Adding a New API

A public `/export` endpoint opened while the DFD still reflects only internal APIs. **Action:** trigger an early review; add Internet→Gateway→API→data paths, auth/data-exposure threats, rate limiting, egress/PII controls, and tests. Do not wait for the quarterly cycle.

### Scenario 2 — New Telemetry Sidecar Needs Token and `hostPath`

A team adds a `:latest` sidecar mounting a ServiceAccount token and host filesystem because it is “just observability.” **Action:** treat it as a new privileged trust boundary; inventory digest/owner/`hostPath`/token/RBAC, alternatives, and approvals—never assume system agents are inherently safe.

### Scenario 3 — CI Pipeline Runs on Shared Runners

Builds come from a protected branch yet runners can write to the production registry with shared signing credentials. **Action:** update supply-chain threats, runner isolation, key management, signer allowlists, promotion authority separation, and auditing.

### Scenario 4 — Same `release` Tag in Staging and Prod

The tag was re-pushed while CI reports “same version.” **Action:** compare exact raw OCI root digests, multi-arch children, signatures/referrers, and deployment references; enforce build-once/promote-immutable-digest controls.

### Scenario 5 — SBOM Does Not Match Image Digest

Security attached D0’s SBOM to Deployment D1. **Action:** evidence subject mismatch; generate SBOM/provenance/scans for D1—never manually edit signed subjects. Mark `NOT_VERIFIED` until fresh evidence arrives.

### Scenario 6 — CIS Benchmark Version Misapplied to Managed Kubernetes

A custom checker reports FAIL because it cannot inspect etcd/control-plane flags on a managed cluster. **Action:** clarify profile/version/provider shared responsibility, record provider-managed status with evidence or gaps, and never fake host outputs.

### Scenario 7 — PSA Set to Restricted Only in `warn` Mode

Namespace labels enforce `warn`/`audit` Restricted with no `enforce`. **Action:** `warn` and `audit` do not deny admission; assess workload impact and plan a staged migration to `enforce` with approvals and rollbacks.

### Scenario 8 — Enabled PSA `enforce`, Yet Old Pods Remain Privileged

Namespace now enforces Restricted, while an older Pod stays Running. **Action:** PSA does not retroactively evict; inventory running Pods, owners/rollout windows, and exemptions—never claim whole-namespace compliance from labels alone.

### Scenario 9 — Namespace PSA Uses `latest` Across a Cluster Upgrade

Upgrading shifted version semantics and broke some PodTemplates. **Action:** choosing pinned versions or `latest` must be an explicit decision backed by regression tests, rollout impact, and remediation; never downgrade policies unreviewed merely to restore availability.

### Scenario 10 — Privileged CNI DaemonSet Has an Overbroad Exception

One exception covers all namespaces because a vendor agent uses host networking. **Action:** constrain to exact service component, image digest, namespace/SA/node/time, compensating controls, and independent approval; never let application Pods inherit it.

### Scenario 11 — ServiceAccount Bound to `cluster-admin`

Developers argue the Pod never calls the Kubernetes API so fixing it is unnecessary. **Action:** token automounting still exposes credentials upon RCE; apply least privilege, dedicated SAs, binding reviews, and disable token mounts when unused.

### Scenario 12 — Deleting a `Secret` Object After Token Leakage

Leaked tokens/API keys remain accepted by backends externally. **Action:** revoke/rotate at the issuer, invalidate sessions, audit access, and tighten IAM/RBAC; deleting a Secret or Pod does not revoke copied credentials.

### Scenario 13 — Default-Deny NetworkPolicy Fails to Stop Egress

An `egress: []` policy exists alongside an older allow-any egress policy matching the same Pod. **Action:** standard NetworkPolicy unions allow traffic from the legacy rule; audit CNI rules, fix allow policies, or use approved vendor-specific deny semantics.

### Scenario 14 — Network Segmentation Marked “PASS” After a `curl` Timeout

The target Pod was NotReady or DNS broke. **Action:** require positive controls with a healthy test listener, CNI flow verdicts, and protocol/IP-family checks; missing evidence is `INCONCLUSIVE`.

### Scenario 15 — CNI Upgraded Without Re-Testing

Policy YAML stayed identical while eBPF dataplane and NodeLocal DNS behavior changed. **Action:** invalidating trigger; rerun flow matrices, CNI/global policies, IPv6/host paths, and observability, and update network threat assumptions.

### Scenario 16 — Workload Switched to `hostNetwork: true`

The compliance dashboard still shows NetworkPolicy PASS. **Action:** host networking crosses a different boundary with plugin enforcement caveats; add host firewalls/node segmentation, service identity, and live data-plane checks.

### Scenario 17 — Rootless Docker Treated as Blocking All Escapes

A team runs rootless Docker yet still mounts sensitive volumes and holds broad registry keys. **Action:** rootless reduces certain host-privilege risks without replacing data authorization, secret hygiene, network controls, or CI trust; review remaining attack paths.

### Scenario 18 — Read-Only Root Filesystem, Yet Database Modified

`readOnlyRootFilesystem: true` is active while the Pod still writes to PVCs/DBs. **Action:** read-only rootfs is only one layer; audit volume permissions, ServiceAccount/backend auth, and monitoring.

### Scenario 19 — Seccomp `RuntimeDefault` Mistaken for Blocking All Syscalls

Runtime default profiles allow many standard syscalls and differ across runtimes. **Action:** verify profile/version/node config, validate behavior in an authorized sandbox, and pair with least privilege and LSMs without overpromising.

### Scenario 20 — AppArmor Profile Not Loaded on New Nodes

Pod annotations/references exist while new node OS/LSMs differ. **Action:** verify AppArmor/SELinux availability and effective profile enforcement per supported node; `CONFIG_PASS` is not runtime PASS.

### Scenario 21 — Zero Alerts After Collector Stops

A dashboard celebrates “30 incident-free days,” yet SIEM ingestion broke a week ago. **Action:** sensor health/retention gaps invalidate evidence; reopen coverage/control risks, repair collectors, and verify pipelines.

### Scenario 22 — Six-Month-Old Screenshot Used as Compliance Proof

The screenshot omits Pod UIDs, image digests, and policy revisions. **Action:** lacks traceability and freshness; capture current authorized metadata and runtime/negative test outcomes while archiving historical context.

### Scenario 23 — Low Residual Score for a Prohibited Control

A privileged customer Pod has likelihood 2 and impact 5, yielding score 10 below a threshold of 12. **Action:** non-negotiable guardrails require escalation rather than routine numeric acceptance.

### Scenario 24 — “Provider-Managed” Used to Abdicate All Responsibility

A team says “cloud runs Kubernetes” and skips RBAC, auditing, and network reviews. **Action:** shared responsibility must distinguish provider-managed vs. customer-configured controls with evidence and owners per layer.

### Scenario 25 — Kernel Patched Without Rolling Node Restarts

Package scanners report patched OS packages while running nodes still execute the old kernel. **Action:** distinguish installed packages from active runtime kernels; Platform executes controlled node rollouts and verifies live kernel versions, SLOs, and rollbacks.

### Scenario 26 — New CVE with Active Exploitation

Image digest did not change and last week’s scan passed. **Action:** trigger immediate event-driven vulnerability review, update DBs/advisories/exposure/VEX, and drive remediation/exceptions—never wait for quarterly cycles.

### Scenario 27 — Canary Config Holds Fewer Privileges Than Production

Staging/canary uses a scoped ServiceAccount while prod uses an overbroad shared SA. **Action:** identical digests do not imply identical privileges; threat models need per-environment identity diffs and production authorization reviews.

### Scenario 28 — Rolling Back to Revoked Image D0

SRE wants to roll back because D1 crash-loops, yet D0’s signer was compromised. **Action:** rollbacks may only target previously approved **and still currently permitted** artifacts; evaluate forward fixes/containment, schema compatibility, and safe rollouts.

### Scenario 29 — Isolating a Pod Before Capturing Evidence

An operator deletes a suspected C2 Pod immediately and the ReplicaSet respawns the same image. **Action:** incident commanders balance active harm against forensics, examine controllers/images/identities/releases, perform only authorized containment, and fold lessons into updated IR runbooks.

### Scenario 30 — Closing a Review Despite Expired Exceptions and Gaps

A risk owner signs `APPROVED` even though CNI flow tests are `NOT_EXECUTED` and a privileged exception expired. **Action:** mark `HOLD/NEED_EVIDENCE` or grant properly authorized conditional approval with owners, deadlines, and escalation—never hide gaps from dashboards.

### Self-Check Questions

1. Does a signed-off threat model stay valid automatically after a CNI upgrade? **No.**
2. Does threat modeling replace penetration testing or runtime checks? **No.**
3. Can a control be `CONFIG_PASS` yet `ENFORCEMENT_NOT_VERIFIED`? **Yes.**
4. Does PSA `warn` reject Pods? **No.**
5. Does PSA `enforce` automatically evict older running Pods? **No.**
6. Does PSS Restricted automatically protect registry signing and RBAC? **No.**
7. Does standard NetworkPolicy have explicit deny priority? **No.**
8. Is a Kubernetes Namespace by itself a network firewall? **No.**
9. Does a Docker image hash prove an authorized signer? **No.**
10. Does an SBOM for digest D0 prove the packages inside D1? **No.**
11. Must CVE DB freshness be checked at promotion time? **Yes.**
12. Is a copied token automatically invalidated when its Pod is deleted? **No.**
13. Does `readOnlyRootFilesystem` block writes to a PVC? **No.**
14. Does `kubectl auth can-i` read Secret contents? **No.**
15. Does `--dry-run=server` test actual process runtime seccomp behavior? **No.**
16. Can evidence expire early when versions or UIDs change? **Yes.**
17. Does `NOT_APPLICABLE` require a rationale? **Yes.**
18. Do exceptions require time/event expiry and an independent approver? **Yes.**
19. Does zero SIEM alerts prove zero attacks occurred? **No.**
20. Is merging a remediation PR enough to close a finding? **No; effective-state verification is required.**

## 45. Competency Rubric and Auditable Governance Report Template

### 45.1. Competency Rubric

| Criterion | PASS if | Incomplete or FAIL if |
|---|---|---|
| Scope definition | Assets/owners/environments/data classes included | Simply says “whole Kubernetes” with no boundaries |
| Shared responsibility | Provider and customer controls distinct | Provider-managed = marks every control N/A |
| DFD/versioning | New flows/trust boundaries match reality | DFD stays unchanged despite API/CNI shifts |
| Threat statements | Precondition→path→impact→control→test | Only states “hackers could attack” |
| Tailored STRIDE | Applied per asset/flow with rationale | Copies a generic checklist unrelated to architecture |
| Attack paths | Weighs proxies/backends/token reuse | Looks only at single Pod IPs |
| Cadence | Schedules align with risk plus event triggers | Waits for quarterly review despite active exploits |
| RACI | Risk owner/verifier/approver properly separated | Policy modifier self-approves entirely |
| Risk scoring | Likelihood/impact/confidence + guardrails | Treats risk scores as certifications |
| Benchmark choice | Exact CIS/NIST/PSS versions and applicability | Claims 100% CIS without versions/profiles |
| PSA modes | Distinguishes enforce/audit/warn | Thinks `warn` blocks Pods |
| PSA lifecycle | Accounts for exemptions/legacy Pods/controllers | Claims `enforce` makes old Pods Restricted |
| Runtime security | Correct UID/caps/seccomp/LSM/host access | Relies on `USER` alone to stop host escapes |
| Image trust | Digests/signatures/provenance/approvals | Tag-only or valid signature from any key |
| CVE freshness | Scan DB/tool/date/subject/VEX verified | Reuses old scans indefinitely |
| RBAC/SA | Dedicated identities, least privilege, scoped tokens | Unjustified cluster-admin or default token reuse |
| Secrets/KMS | No dumps; revoke/rotate at issuer | Merely deletes Secret objects to revoke keys |
| Network segmentation | CNI enforcement, allow union, positive/negative tests | Calls deny YAML actual packet dropping |
| Host/node security | OS/kernel/CRI/CNI and vendor exceptions | Equates Pod policy with host firewall |
| Evidence tiers | Separates doc/config/API/runtime | Marks E1 statically as E4 verified |
| Evidence freshness | Event/time/version/UID invalidations applied | Old screenshot passes post-upgrade |
| Monitoring | Sensor health, log retention, and blind spots | No alerts = safe |
| Exceptions | Scoped, independent approval, expiry, compensating tests | Indefinite “temporary” exceptions |
| Remediation | Owner/due/change plus effective-state retests | Merged PR auto-closes finding |
| Labs A/B | Accurate inventory deltas / DFD graphs with stated limits | Calls a graph a pentest |
| Labs C/D | Accurate threat register and baseline applicability | Drops unverified controls from denominators |
| Labs E/F | Accurate PSA modes, versions, and invalidation logic | Misses warn-only or upgrade triggers |
| Labs G/H | Accurate risk guardrails and exception scope/expiry | Auto-approves exceptions |
| Lab I | Flags hostNetwork/privileged/tag/token risks | Applies unsafe sample to cluster |
| Lab J | Read-only without dumping Secret data | Requests cluster-admin or `exec` |
| Lab K | Dry-run respects API/admission limits | Claims runtime verified from dry-run |
| Lab L | Tabletop handles triggers/CNI/PSA/CVE/IR | Concludes “CIS green” suffices |
| Review closure | Complete evidence, residual risk, approver/next due | “Compliant” badge without ownership |

### 45.2. Learner Outcome Report Template

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Chapter: Security Governance
Lesson: security-governance-008
Topic: Periodic Review of Threat Models and Hardening Baselines
Mode: synthetic Python fixtures / optional authorized read-only Kubernetes
Production Docker/Kubernetes/registry mutations: NONE

Scope:
  Service and business owner:
  Security/Platform/Data risk owners:
  Environment/cluster/namespace:
  Data sensitivity and criticality:
  Inventory/architecture revision:
  Review window/timezone:
  Benchmark(s)/version/profile/managed responsibility:

Threat model:
  DFD/trust boundaries and new entry points:
  Changed identities/image digests/node/CNI/PSA versions:
  Invalidation events since previous review:
  Threat IDs, STRIDE categories and paths:
  Inherent risk and confidence:
  Control IDs and applicable baselines:
  Residual risk and impact to data/availability:

Evidence:
  Intended baseline versus observed API state:
  Runtime/dataplane proof, positive+negative controls:
  Signature/SBOM/provenance/CVE DB dates:
  ServiceAccount/RBAC/Secret/KMS audit evidence:
  PSA modes/versions/exemptions and old Pod status:
  NetworkPolicy additive-allow and CNI test verdict:
  Runtime logs/audit/flow collector health:
  Evidence IDs/asset UIDs/UTC timestamps and expiry:
  Missing evidence, provider scope and blind spots:

Lab outcomes:
  A Architecture delta: PASS / FAIL / NOT_EXECUTED
  B DFD trust boundaries: PASS / FAIL / NOT_EXECUTED
  C Threat register schema: PASS / FAIL / NOT_EXECUTED
  D Applicability/coverage: PASS / FAIL / NOT_EXECUTED
  E PSA labels/modes: PASS / FAIL / NOT_EXECUTED
  F Evidence invalidation: PASS / FAIL / NOT_EXECUTED
  G Risk triage: PASS / FAIL / NOT_EXECUTED
  H Exception lifecycle: PASS / FAIL / NOT_EXECUTED
  I Unsafe manifest review: PASS / FAIL / NOT_EXECUTED
  J Kubernetes read-only: PASS / FAIL / NOT_EXECUTED
  K Admission server dry-run: PASS / FAIL / NOT_EXECUTED
  L Governance tabletop: PASS / FAIL / NOT_EXECUTED

Decisions:
  Control/config result: PASS / FAIL / INCONCLUSIVE / NOT_VERIFIED
  Runtime effectiveness: VERIFIED / PARTIAL / NOT_VERIFIED
  Critical/non-negotiable findings:
  New/remediated/reopened threats:
  Exceptions and expiry:
  Remediation tickets, owners, deadlines:
  Risk acceptance by authorized approver:
  Approval/HOLD/NEED_EVIDENCE outcome:
  Re-test window and next scheduled review:
  Event-driven triggers and incident escalation:
~~~

### 45.3. Grading Evidence Honesty

A learner without a Kubernetes cluster can still PASS all offline labs A–I/L while marking J/K `NOT_EXECUTED`. Never demand privilege escalation or production data dumps to earn credit. **Never fabricate** CNI flow logs, signer attestations, privileged host settings, or API verdicts; submitting accurate `NOT_VERIFIED` entries demonstrates mature governance judgment.

### 45.4. Handoff to Release Pipelines and Incident Response

If a finding reveals a threat involving active harm, SOC/IR acts first under authorized command; lessons never use checklists to stall containment. When risk is not active yet violates production admission rules, route controls into change/CI gates with SLOs and rollbacks. Academic review results are never auto-deploy or auto-deny triggers.

### 45.5. Cleanup

Python labs run strictly in memory, Lab I reviews fixtures on paper, Lab J runs read-only metadata queries, Lab K uses non-persisting dry-run, and Lab L is a tabletop. Never run `kubectl delete --all`, `docker system prune`, registry garbage collection, or log/secret deletions on production for cleanup. On dedicated approved test clusters, Platform cleans up only lab-owned resources while retaining evidence per policy.

## 46. References and Version-Appropriate Usage

The following resources serve as technical guidance for designing controls—they **do not** certify ISO/CIS/NIST compliance merely by applying samples. For real infrastructure, select the proper release, distribution, managed-service responsibility split, control applicability, and licensed benchmark profile. Listed URLs are academic references; confirm current version details at implementation time.

### 46.1. Risk Governance, Threat Modeling, and Verification

1. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — security considerations across images, registries, orchestrators, containers, and hosts.
2. [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — Govern, Identify, Protect, Detect, Respond, Recover.
3. [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security/privacy controls and governance context.
4. [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final) — reasoning on threats, likelihood, impact, and uncertainty.
5. [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final) — security practices across SDLC, build, and release.
6. [NIST SP 800-137 — Information Security Continuous Monitoring](https://csrc.nist.gov/pubs/sp/800/137/final) — continuous monitoring and assessment programs.
7. [NIST SP 800-61 Rev. 3 — Incident Response](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — security incident response within risk management.
8. [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) — select Docker/Kubernetes/OS/provider benchmarks by exact version/profile and terms of use.
9. [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) — methodology, scoping, and threat-modeling practices.
10. [MITRE ATT&CK Enterprise Matrix](https://attack.mitre.org/matrices/enterprise/) — tactics/techniques reference for discussing attack paths, not a compliance checklist.

### 46.2. Kubernetes Security and Platform Admission

11. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — version-sensitive Baseline/Restricted requirements.
12. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — namespace labels, `enforce`/`audit`/`warn`, versions, and exemptions.
13. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp, privilege escalation.
14. [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — seccomp profiles, runtime defaults, and testing.
15. [Kubernetes — Restrict a Container's Access with AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/) — LSM profiles per node support.
16. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles/Bindings, verb/resource scopes.
17. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — identities, tokens, and bindings.
18. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — security considerations, lifecycle, and delivery.
19. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — additive allow, ingress/egress isolation, selectors, CNI support.
20. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit policies, backends, and event records.
21. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — admission webhooks, dry-run side effects, failure modes.
22. [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — runtime boundaries and kubelet/CRI.
23. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — general checklist whose applicability requires review.

### 46.3. Container Build, Supply Chain, and Runtime

24. [Docker Engine Security](https://docs.docker.com/engine/security/) — daemon/host and container security controls.
25. [Docker Rootless Mode](https://docs.docker.com/engine/security/rootless/) — runtime rootless capabilities and caveats.
26. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifest/index/config/layer digests.
27. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry and descriptor/referrer interfaces.
28. [SPDX](https://spdx.dev/) — Software Bill of Materials.
29. [CycloneDX](https://cyclonedx.org/) — component inventory / SBOM schema.
30. [SLSA](https://slsa.dev/) — provenance and build integrity framework.
31. [in-toto](https://in-toto.io/) — signed supply-chain statements.
32. [Sigstore Documentation](https://docs.sigstore.dev/) — signing, identity-based verification, and trust model.
33. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — defense-in-depth implementation guidance.
34. [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — Docker hardening references.
35. [Cilium Documentation](https://docs.cilium.io/) — plugin-specific policy and observability when using Cilium.
36. [Calico Documentation](https://docs.tigera.io/calico/latest/network-policy/) — Calico-specific network policies and precedence by product version.

### 46.4. Rules for Checking Sources Before Adopting as a Benchmark

~~~text
Official document link and publication/revision:
Control/benchmark ID, version and profile:
Applicability to managed vs self-managed Kubernetes:
Cluster minor, CNI/CRI/kernel/OS versions:
Control objective, exact evidence method:
Threat IDs and data/classification/identity scope:
Owner and independent reviewer:
Expected PASS/FAIL/INCONCLUSIVE criteria:
Exception and expiry:
Last reviewed, next due, invalidation triggers:
~~~

Never copy restricted-license benchmark sections verbatim or run remediation scripts from untrusted sources. Whenever public guidance changes, governance owners must bump the internal policy version and assess migration impact before enforcing updated controls.

## 47. Summary: A Review Only Matters When Risks and Evidence Match the Live System

Periodic reviews of threat models and hardening baselines are far more than compliance meetings. They synchronize **current architecture → data flows/trust boundaries → threat scenarios → versioned control objectives and baselines → config/runtime evidence → residual risk → remediation or time-bound acceptance**. Across Docker/Kubernetes stacks, this chain shifts whenever CI, registries, image digests, Pods/ServiceAccounts, CNIs, nodes/CRIs, admission, or Secrets change.

Ten practices to remember:

1. **A threat model is a living document.** DFDs, inventories, and assumptions must update whenever public routes open, sidecars arrive, CNIs upgrade, identities change, or incidents occur; quarterly calendars never replace event-driven reviews.
2. **Benchmarks are versioned and scoped.** CIS, NIST, PSS/PSA, and vendor guides supply objectives and checks; never apply a kubeadm profile to every managed cluster or assume `latest` fits everywhere.
3. **Threat statements must be verifiable.** Each threat captures assets, preconditions, boundaries, impacts, owners, controls, and tests; preserve history after mitigation.
4. **Never confuse intent with enforcement.** GitOps YAML, API labels, admission verdicts, and runtime evidence are distinct layers; `CONFIG_PASS` does not rule out bypass paths.
5. **Image/CI/registry form one trust chain.** Pin immutable OCI digests and verify authorized signers, provenance, SBOMs, and CVE DB freshness; build-once promotion never waives fresh risk reviews.
6. **Runtime defense in depth:** non-root, dropped caps, no privilege escalation, seccomp/LSM, minimal mounts, Restricted PSA, and node trust work together—no single field neutralizes all host risk.
7. **Identities, Secrets, and networks are separate controls.** NetworkPolicy is additive allow, PSA does not govern RBAC, deleting Pods does not revoke tokens, and read-only rootfs does not stop DB writes.
8. **Missing evidence is not PASS.** Audit/CNI/runtime telemetry can drop or turn stale; document confidence, exact versions/UIDs, positive/negative tests, and gaps honestly.
9. **Exceptions must be governed as risk.** Tight scope, independent approvers, tested compensating controls, and time/event expiries prevent “temporary” privileges from turning permanent.
10. **Close the loop with verified remediation.** Findings require owners, deadlines, PR/change control, effective-state tests, incident/rollback readiness, and next review dates—never close solely on green scans or merged PRs.

Across the **DEVSECOPS_CONTAINER_SECURITY** module, every technique—from secure image builds, SBOM/CVE scanning, and registry protection to Linux privileges, Pod security, network controls, runtime monitoring, and incident response—relies on governance to tie it together. Before signing off any review record, ask:

**“Does this threat model still reflect our current architecture and trust boundaries; are baselines pinned to the right versions and scopes; has every control been verified at the configuration or enforcement level with valid evidence; and who owns unresolved risks until the next review?”**
