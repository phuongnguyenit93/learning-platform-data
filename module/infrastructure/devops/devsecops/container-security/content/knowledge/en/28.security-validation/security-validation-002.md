# Aligning Configurations with Platform-Appropriate CIS Benchmarks

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across build, distribution, and operations.  
> **Chapter:** Security Validation  
> **Focus:** Selecting the **right CIS Benchmark, version, profile, asset scope, and responsible party**; collecting sourced configuration evidence, mapping against each recommendation, verifying drift, remediating safely, and re-validating.  
> **Audience:** App/DevSecOps, Kubernetes Platform/SRE, Cloud Security, control assessment teams, SOC, and operations teams with read access.

## 1. Learning Objectives and Opening Scenario

After this lesson, learners can:

1. Explain that **CIS Benchmarks** are sets of secure configuration recommendations by product/version—not a CVE vulnerability scanner, automated certification standard, or replacement for threat modeling.
2. Scope assessments for **Docker Engine, Linux hosts, self-managed Kubernetes, managed Kubernetes (EKS/GKE/AKS/OpenShift where appropriate profiles exist), containerd/CRI-O, Windows nodes, and serverless containers** without applying the wrong benchmark.
3. Distinguish **control plane, worker nodes, container runtime, Kubernetes API resources, workload/Pod security, registry, and cloud IAM**, while identifying provider-managed vs. customer-configured controls.
4. Build a **benchmark applicability matrix** containing document version, exact recommendation ID from the organization's licensed/approved copy, asset, check method, responsible owner, and applicability.
5. Collect **read-only** evidence via the Kubernetes API, PodSpec, RBAC, NetworkPolicy, ServiceAccounts, workload identities, and cloud configuration snapshots; recognize what **cannot** be proven from the API without node/control-plane access.
6. Interpret audit tool output such as `kube-bench` or equivalents, distinguishing **PASS/FAIL/WARN/MANUAL/NOT_APPLICABLE/INHERITED/UNKNOWN** and avoiding treating "unable to check" as PASS.
7. Map Pod/Kubernetes policies using exact fields: `runAsNonRoot`, `allowPrivilegeEscalation`, Linux capabilities, `seccompProfile`, `privileged`, `hostNetwork`, `hostPID`, `hostPath`, and Pod Security Admission; understand that PSS does not equal CIS.
8. Evaluate Docker/host security items such as Docker daemon exposure, TLS, rootless/user namespaces, daemon logging, socket access, image content trust, and host patching.
9. Prioritize findings by exploitability/impact, remediate at the **right ownership layer**, and re-verify both configuration and operational impact.
10. Practice multiple **offline/read-only** labs on manifests and authorized namespaces, alongside checklists, evidence templates, and production runbooks.
11. Understand the limits of compliance scores: an environment can satisfy many recommendations yet still suffer from new CVEs, supply-chain compromise, overly broad IAM, or runtime exploits; layered controls remain essential.
12. Produce records proving "compliant" or "unverified" status **at a specific point in time and scope**, without claiming an entire cluster is secure from a single audit command.

**Scenario:** an operations team runs `kube-bench` using a profile for self-managed Kubernetes on a managed cluster. The tool marks multiple `kube-apiserver` config file checks as FAIL or unreadable. The team considers creating a privileged Pod mounting the host root to inspect control-plane configs—even though the control-plane hosts are managed by the cloud provider. Meanwhile, the audit dashboard displays "80% PASS," even though a production namespace has a Pod allowing `privileged: true` and a ServiceAccount granted cluster-wide permissions.

The mistake here is not necessarily that the cloud provider "failed CIS." First ask: **does the profile/benchmark fit the platform; is the control applicable and who owns it; what provider-managed evidence exists; and have customer-controlled configurations actually been checked?**

**Principle:** *Right benchmark first, right evidence second, right-scoped conclusion last.* Never escalate privileges or deploy privileged Pods on a cluster just to make test percentages look good.

## 2. What CIS Benchmarks Are and Are Not

### 2.1. Operational Definition

The Center for Internet Security (CIS) publishes **CIS Benchmarks** for specific platforms and products. A benchmark typically includes configuration recommendations, rationale, impact, audit procedures, and remediation steps, and sometimes profile classifications, scoring status, or manual assessment guidance. **Structure, control IDs, wording, profiles, and test methods depend on the exact release.**

CIS Benchmarks can be used for:

- Pre-production baseline hardening.
- Configuration verification after cluster/runtime/upgrade changes.
- Continuous compliance drift detection.
- Evidence for internal/customer audits.
- Gap analysis between approved policy and actual configuration.
- Prioritizing remediation within the same environment and risk tier.

CIS Benchmarks **do not by themselves replace**:

- Vulnerability scanning of images/hosts/kubelet/CNI/runtime and SBOM/provenance.
- Penetration testing, application security testing, or secrets/IAM protection.
- Kernel/runtime behavioral detection, CNI flow monitoring, and incident response.
- Threat modeling and multi-tenant architecture analysis.
- Formal security certification/compliance based solely on an automated tool report.

### 2.2. Recommendation, Profile, Scored/Manual, and Exception

| Concept | Key Meaning to Retain | Mistake |
|---|---|---|
| Benchmark release/version | Document edition for a specific product/platform and point in time | Writing only "CIS Kubernetes" without a version |
| Recommendation/control ID | Configuration objective and corresponding audit/remediation in a specific release | Making up IDs or copying IDs across versions |
| Profile/level | Set of recommendations by hardening tier/environment, if the benchmark defines them | Applying one rigid profile to every workload |
| Automated audit | Machine-checkable verification for part of the state | Treating `kube-bench PASS` as the entire control |
| Manual audit | Requires a human reviewer to verify evidence/process/config | Marking PASS automatically because the tool cannot check it |
| Scored/assessment | Evaluation method depending on recommendation/profile/tool/version | Comparing "% PASS" across two different profiles |
| Applicability | Whether the control truly applies to the asset/node/runtime/managed service | Marking every hard-to-fix finding N/A |
| Inherited control | Provider manages that layer; requires provider attestation/evidence | Equating inaccessible with PASS |
| Compensating control | Measure achieving equivalent objective/risk reduction per governance | Using it to hide a FAIL indefinitely |
| Exception | Exception with risk owner, evidence, scope/expiry | Attaching an exception arbitrarily to the entire cluster |

**Copyrighted CIS recommendations are not reproduced in this document.** The domain names below are paraphrases of common configuration objectives. For formal mapping and audit reporting, **you must reference the recommendation ID, profile, and audit/remediation text from a benchmark copy legally accessed by your organization**, along with the check date.

### 2.3. "CIS Compliant" Requires an Auditable Definition

A proper report should state: "Evaluated applicable controls in benchmark X version Y, profile Z for asset set A at timestamp T; observed n PASS, m FAIL, k MANUAL/UNKNOWN items, and approved exceptions; see evidence refs."

Never conclude "Kubernetes is CIS-certified" from a community tool alone; **a tool is not a certification body**. Never fold "NOT TESTED," "MANUAL," or "NOT APPLICABLE" into PASS to inflate a compliance score.

## 3. Selecting the Platform-Appropriate Benchmark Before Assessment

### 3.1. Source Selection Matrix

| Actual Environment | Baseline to Consider | Pitfalls to Avoid |
|---|---|---|
| **Docker Engine** on Linux VM | CIS Docker Benchmark matching product/version + corresponding CIS Linux OS Benchmark | Do not apply the full Docker daemon check suite to a containerd-only node |
| **Docker rootless** or Docker Desktop | Applicable Docker-related controls + host/Desktop/OS-specific guidance | Several daemon/root paths/permissions differ from rootful Linux daemon |
| **Kubernetes self-managed** (control plane and workers organization-managed) | CIS Kubernetes Benchmark matching release/distribution + node OS/runtime controls | Do not assume every distro uses identical file paths/flags |
| **EKS** managed control plane and EC2 worker nodes | EKS-specific CIS benchmark/profile if matching version exists + AWS/EKS controls + Linux/node/runtime | Do not SSH into or mount host filesystems on AWS-managed control-plane hosts |
| **EKS Fargate** | EKS-specific applicable controls + workload/IAM/network/audit + provider responsibility | Do not require customers to run host-level kube-bench inside Fargate |
| **GKE Standard** | GKE-specific profile/benchmark where applicable + node pool/cloud IAM/network/PSS | Several master/control-plane settings are provider-managed |
| **GKE Autopilot** | GKE Autopilot applicability + policy/workload controls and provider evidence | Do not assume node SSH or kubelet flags behave like Standard |
| **AKS** | AKS-specific CIS profile if available and matching version + Azure controls/managed node options | Microsoft-managed control-plane configs cannot be edited like bare metal |
| **OpenShift** | Benchmark/hardening guide matching OpenShift version + SCC/security operator | Do not apply upstream Kubernetes file-path assumptions verbatim |
| **Kubernetes with containerd/CRI-O** | Kubernetes/distribution + host OS/runtime-specific controls | Absent Docker daemon is not a FAIL for a Docker daemon item |
| **Windows container nodes** | Corresponding Windows Server/Windows container/K8s controls | Do not apply Linux seccomp/capabilities as if running a Linux node |
| **Cloud Run / Azure Container Apps / ECS Fargate** | Provider-specific security configuration guidance + underlying service/cloud CIS benchmark if available | Do not assess the product as if it grants host Docker/kubelet control |
| **Registry, CI/CD, image build** | Appropriate CIS profile for the underlying platform (cloud account/registry/OS...) + supply-chain policy | Do not treat host/cluster CIS as having verified SBOMs/signatures |

**Important caveat:** benchmark names and availability in the CIS catalog can change. **Do not assume a dedicated official CIS Benchmark always exists for every EKS/GKE/AKS/Autopilot/managed runtime release.** Check the public catalog or licensed documentation to confirm **product name, latest applicable version, profile, and support scope** before selecting.

### 3.2. Verifying Actual Versions

Minimum required information:

- Kubernetes **server version**, distribution, release channel, and API compatibility.
- Specific platform: **EKS/GKE/AKS/OpenShift** or upstream/kubeadm/k0s/k3s/RKE2; do not treat every distro as upstream.
- Node OS image/generation, architecture, and support window.
- CRI runtime engine/version (Docker Engine/containerd/CRI-O) and rootless/rootful model.
- Cloud account/project/subscription/region and managed service mode.
- Cluster/node pool classes (Linux/Windows, GPU, Fargate, Autopilot, sandbox runtime).
- Approved benchmark **official release/version + exact profile**.
- Tool version, benchmark mapping/config version, and audit permissions.
- Actual asset types assessed; control-plane components may not be visible from the customer API.

**Do not copy `--benchmark version-x` from a blog post when the server version differs.** Scanner flags must match the benchmark/config/mapping supported by the tool, not merely resemble the Kubernetes version number.

### 3.3. Two Wrong Examples and How to Fix Them

**Wrong:** a cluster uses containerd-only, yet the team marks "Docker daemon TLS not configured" as FAIL.  
**Right:** prove Docker Engine is absent from the asset scope; that Docker daemon item is **NOT_APPLICABLE** (with source and reason). Evaluate containerd/CRI/K8s hosts against the actual baseline, and do not conclude the runtime is secure simply because Docker is absent.

**Wrong:** an EKS managed control plane has no `/etc/kubernetes/manifests/kube-apiserver.yaml` on customer nodes; the team marks FAIL.  
**Right:** select the EKS-specific applicable scope, classify provider-managed controls, check **provider documentation, independent attestations/certifications if available, and customer-controlled configurations**, and record INHERITED/UNKNOWN with evidence. Never self-mark PASS simply because you lack read access.

## 4. Scope and Assets: One Cluster Is Not One Uniform Configuration

### 4.1. Technical Layer Boundaries

```mermaid
flowchart TD
  A["CIS product/version/profile selection"] --> B["Cloud account / managed service config"]
  A --> C["Kubernetes control plane"]
  A --> D["Worker node OS / Kubelet / CRI"]
  A --> E["K8s API: RBAC, admission, audit, namespaces"]
  A --> F["Pod/workload: privileges, identity, storage, network"]
  A --> G["Image registry / build provenance"]
  B --> OWN["Owner + applicability + evidence"]
  C --> OWN
  D --> OWN
  E --> OWN
  F --> OWN
  G --> OWN
  OWN --> REM["Risk / remediation / validation"]
```

A single cluster can simultaneously contain:

- A managed control plane and self-managed node groups.
- Linux amd64, Linux arm64, Windows, or GPU node pools.
- Node pools running containerd, sandbox runtimes like gVisor, or VM-backed Kata.
- Tenant namespaces with different exposure and PSA policies.
- Production and dev workloads with differing data classifications/SLOs.
- Operator-generated Pods, ephemeral debug containers, Jobs/CronJobs.
- Multiple regions/clusters on different CIS policy versions.

Therefore, you cannot evaluate everything with **one test Pod, one node SSH session, or one manifest**.

### 4.2. Sample Asset/Benchmark Record

```yaml
# Assessment record, NOT a Kubernetes resource.
assessment:
  id: CIS-LAB-2026-001
  environment: production
  clusterIdentity: "org/project/cluster-immutable-id"
  clusterProvider: "managed-kubernetes-provider"
  distributionAndVersion: "verify-from-platform-inventory"
  kubernetesVersion: "read-server-version"
  benchmarkName: "approved-benchmark-title"
  benchmarkRelease: "exact-approved-release"
  profile: "approved-profile"
  approvalSource: "security-baseline-policy-id"
  assessmentTimeUtc: "2026-12-14T09:00:00Z"
  scope:
    controlPlane: "provider-managed"
    nodePools: ["linux-pool-A", "windows-pool-B"]
    namespaces: ["payments", "platform-monitoring"]
    containerRuntime: "discover-per-node"
  evidence:
    benchmarkDocument: "restricted-reference-id"
    apiSnapshot: "restricted-evidence-store-ref"
    providerAttestation: "UNKNOWN"
    nodeLevelEvidence: "NOT_COLLECTED"
  accountableOwner: "platform-security-owner"
```

All identifiers are **synthetic examples**. Dates and verdicts are not actual production check results. For assets holding sensitive data, never export full kubeconfigs, API tokens, or raw Secret manifests into evidence tickets.

### 4.3. Map of "Who Has Permission to Change?"

| Layer | Typical Owner (Self-Managed) | Typical Owner (Managed) |
|---|---|---|
| API server flags / control-plane host files | Kubernetes Platform | Cloud provider for unexposed infra/flags; customer for exposed knobs |
| Control-plane audit sink/retention | Platform/Security | Customer config + provider service depending on product |
| Worker OS/kubelet config | Node Platform | Customer-managed nodes: customer; managed/Fargate/Autopilot: product-dependent |
| Kubernetes RBAC/admission policies | Platform/Security/App | Customer, within managed service limits |
| Pod templates/securityContext | App/Platform policy | Customer, subject to provider restrictions |
| Container images/SBOM/signing | App/CI/Registry | Customer |
| Node network/CNI/NetworkPolicy | Network/Platform | Shared responsibility per CNI/provider mode |
| Cloud IAM/KMS/private API endpoints | Cloud Platform/Security | Customer configures exposed options; provider operates backend |
| Secrets/app logging/data classification | App/Platform/Security | Customer per product contract |

**INHERITED does not equal VERIFIED.** Some items require backend configuration evidence from the provider; shared responsibility docs alone may not suffice to prove a control passes. Record confidence and request appropriate evidence.

## 5. Standardizing Result States: Never "Count Missing as Passing"

### 5.1. Recommended State Model

| State | When to Use | Accompanying Evidence |
|---|---|---|
| **PASS** | Verified an applicable requirement and it matches the benchmark version/profile | Raw config/API output, evaluator method, timestamp |
| **FAIL** | Verified an applicable requirement and it violates the rule | Observed value + expected condition + owner |
| **MANUAL_REVIEW** | No sufficient automated check; requires a human reviewer | Checklist/screenshot/log/approval |
| **NOT_APPLICABLE** | Control does not apply to the asset per benchmark logic, with reason | Product/runtime evidence, scope, and sign-off |
| **INHERITED** | Provider/managed operator implements the control | Provider documentation/attestation + applicability decision; do not auto-treat as PASS |
| **UNKNOWN** | Missing permissions, source, tool coverage, mapping, or data | Missing fields, reason, owner, deadline |
| **CONFLICT** | Sources disagree or manual/automated results conflict | Both raw sources, versions, follow-up |
| **EXCEPTION** | Finding still fails but risk owner approved time-bound mitigation/limits | Exact assets/control ID, compensating controls, expiry |
| **RETEST_PENDING** | Remediation submitted but post-change evidence not yet collected | Change ID, test plan, deadline |

A benchmark/tool may use its own terms such as `PASS`, `FAIL`, `WARN`, `INFO`. **An adapter must map them auditably**, rather than converting every `WARN` to FAIL or PASS. With `kube-bench`, `WARN` often reflects manual checks or context that cannot be automatically verified; read the exact output/test config and benchmark release used.

### 5.2. Rules for N/A, Inherited, and Unknown

- **NOT_APPLICABLE:** must have a rationale grounded in platform type and control; e.g., no Docker daemon exists on a containerd-only node. Record asset/runtime check evidence.
- **INHERITED:** provider holds responsibility, but requires **evidence source and responsibility evaluation**. Separate "provider controls" from "customer knobs."
- **UNKNOWN:** no access/file/raw evidence or scanner does not support the platform. **Never silently flip to N/A** just to simplify reporting.
- **EXCEPTION:** control is applicable and fails or diverges from baseline with risk acceptance; **never count as PASS**.
- **MANUAL_REVIEW:** reviewer must record PASS/FAIL/UNKNOWN after inspection rather than "skipping because manual."

### 5.3. Scoring: Transparent Calculation Example

Suppose a profile has 20 recommendations in scope, classified as:

```text
PASS = 9
FAIL = 4
MANUAL_REVIEW = 3
UNKNOWN = 2
NOT_APPLICABLE = 1
INHERITED = 1
TOTAL = 20
```

Do not publish "9/9 = 100%" by selecting only PASS controls. The ratio among automated applicable controls can serve as an indicator, but **you must publish all 4 FAIL, 3 MANUAL, 2 UNKNOWN, 1 INHERITED, and the denominator logic**. If the benchmark defines an official scoring method, follow it per exact profile and transparently disclose unscored items.

## 6. Matrix Mapping CIS Objectives to Container Security Engineering

The examples below **do not quote verbatim CIS requirements** and do not claim specific control IDs. Each row is a common **security objective** that learners map to the exact recommendation in their approved release.

| Objective | Asset / Config Source | Read-Only Check or Evidence | Accountable Owner |
|---|---|---|---|
| Do not expose unprotected Docker daemon TCP | Docker Engine host/daemon | Daemon launch options + socket/TLS firewall config per permissions | Host/Platform |
| Restrict Docker/containerd socket permissions | Host filesystem/systemd | File permissions/group/socket API security evidence | Host/Platform |
| Docker daemon logging/audit | Daemon + host logs | Logging config + log retention/transport | Platform/SOC |
| Worker host patching/support | Node OS/runtime/kubelet | Inventory, package advisory/version evidence | Node Platform |
| API server authn/authz | K8s control plane | Self-managed flags or managed provider evidence + actual RBAC tests | K8s/Cloud Platform |
| API audit enabled and retained | K8s audit/cloud log sink | Audit policy/config, safe sample events, retention | Platform/SOC |
| etcd access/encryption in transit/at rest | etcd/control plane/cloud | TLS/config/keys/provider attestation where available | Platform/Provider |
| Secrets encryption at rest | API server encryption config/KMS | Config evidence/provider feature flag + accepted threat model | Platform/Cloud |
| Kubelet protected endpoints | Worker Kubelet | Node-specific kubelet config/port auth/TLS evidence | Node Platform |
| Kubernetes RBAC least privilege | Roles/Bindings/ServiceAccounts | API snapshots + effective permission probes | Platform/App |
| Block privileged/host namespaces | PodSpec/admission policy | PSA/PSS policies + actual PodSpec/readback | App/Security |
| Non-root, no privilege escalation, capabilities | Pod securityContext | Regular/init/ephemeral containers + runtime compatibility | App/Platform |
| Appropriate seccomp/AppArmor/SELinux | Linux node/runtime + PodSpec | Profile fields, RuntimeClass/platform support, host evidence | App/Platform |
| Limit hostPath/devices/runtime sockets | Pod volumes/Pod specs/admission | Host access inventory and exceptions | App/Platform |
| Network segmentation and egress | CNI/NetworkPolicy/cloud firewall | Policies + CNI implementation + traffic tests | Network/Platform |
| Image provenance and registry access | Registry/CI/admission | Immutable digests, signing/SBOM/push IAM/audit | App/Security/Registry |
| Reduce service token exposure | PodSpec/ServiceAccount/RBAC | Automount setting + actual RBAC + token exposure | App/Platform |
| Resilient workload/config updates | Controllers/rollout/CI/CD | Versioned templates, change logs, canary, and readback | SRE/App |

**Distinction needed:** many rows—such as image signing, SBOMs, and workload egress posture—are **supplementary DevSecOps program controls**, and cannot be assumed to be scored recommendations in every CIS Kubernetes/Docker Benchmark. Learners must cite the **exact source document** rather than "awarding CIS points" for controls outside the benchmark.

## 7. Designing Auditable Evidence Records

### 7.1. Assessment Result Schema (Illustrative)

```json
{
  "assessmentId": "cis-lab-2026-001",
  "benchmark": {
    "publisher": "CIS",
    "product": "selected-product-and-distribution",
    "release": "approved-benchmark-release",
    "profile": "approved-profile",
    "recommendationId": "COPY-FROM-APPROVED-DOCUMENT"
  },
  "asset": {
    "environment": "lab",
    "clusterId": "cluster-lab-01",
    "kind": "Namespace",
    "namespace": "payments",
    "name": "payments",
    "uid": "object-uid-placeholder"
  },
  "ownership": {
    "controller": "platform-security",
    "serviceOwner": "payments-service-owner",
    "providerResponsibility": "customer"
  },
  "check": {
    "method": "kubernetes-api-readonly",
    "tool": "kubectl",
    "toolVersion": "record-version",
    "runAtUtc": "2026-12-14T09:00:00Z"
  },
  "result": {
    "state": "MANUAL_REVIEW",
    "observed": "namespace has enforce=baseline",
    "expected": "determined-from-approved-benchmark-and-policy",
    "applicable": true,
    "confidence": "PARTIAL"
  },
  "evidence": {
    "rawRef": "secure-evidence-store://assessment/item-id",
    "sourceSystem": "kubernetes-api",
    "collectedAtUtc": "2026-12-14T09:00:01Z",
    "integrityDigest": "NOT_CALCULATED",
    "redaction": "names-and-labels-only"
  },
  "remediation": {
    "owner": "platform-security",
    "ticket": "LAB-CONTROL-001",
    "status": "PENDING_REVIEW"
  }
}
```

All IDs, statuses, and paths in the record are **synthetic data**. Never record a fake `integrityDigest` as if it were computed over raw evidence. A Kubernetes `uid` exists only for real objects; if unretrieved, the field must be `UNKNOWN`, never filled in with the name.

### 7.2. Properties of Good Evidence

- **Right source:** raw Kubernetes API / host configuration / provider service audit, not just a "green" screenshot.
- **Right asset:** cluster identity, node pool/namespace/workload UID, version, and environment.
- **Right point in time:** UTC timestamp and freshness; Pods/configs can change after assessment.
- **Right benchmark:** verifiable release/profile/recommendation ID/mapping version.
- **Right method:** tool version, execution privileges, API/flags/profile, and limitations.
- **Expected/observed included:** original copy or snapshot with provenance; not just a boolean.
- **Ownership included:** who fixes it and who approves exceptions.
- **Protected:** ACLs, retention, redaction, and checksums/immutable storage if required by process.
- **Unchecked scope disclosed:** manual/unknown/inherited items and reasons.

### 7.3. Protecting Audit Evidence from Data Leakage

Never export `kubectl get secrets -o yaml`, `kubectl config view --raw`, KMS material, CI private keys, or environments containing tokens into reports. With Kubernetes Audit at `RequestResponse` level, logs can contain sensitive payloads; Security/Platform decide policy and redaction. If manifests containing internal configs must be saved, use a restricted evidence store; general tickets should hold only sanitized summaries + references.

## 8. Periodic and Change-Triggered Assessment Process

### 8.1. Ten Steps

1. **Inventory:** list all clusters/nodes/runtimes, cloud modes, namespace classes, and owners.
2. **Select:** obtain the approved benchmark edition, matching release/profile for each product.
3. **Scope:** map each recommendation to actual assets; classify customer/provider/shared/N/A.
4. **Plan evidence:** map raw sources, automated vs. manual methods, and required read-only permissions.
5. **Collect:** snapshot configurations and timestamps without mutating systems just to test.
6. **Evaluate:** expected vs. observed; record PASS/FAIL/MANUAL/UNKNOWN/INHERITED/CONFLICT.
7. **Risk-prioritize:** put critical threats, public exposure, IAM, secret/data access, and confidence first.
8. **Remediate:** apply changes via approved GitOps/IaC/policies; canary/rollback and impact review.
9. **Retest:** re-capture the exact asset/recommendation per benchmark version post-change, checking runtime behavior when needed.
10. **Report/monitor:** publish compliance coverage alongside unresolved gaps/expiries; trigger re-checks on drift/upgrades.

### 8.2. When to Re-Assess

- Kubernetes minor upgrades, node OS/AMI image refreshes, CRI/runtime migrations.
- Migrating self-managed → managed or changing managed node types (EC2 → Fargate/Autopilot).
- Changing benchmark release/profile or security baseline.
- Adding Windows/GPU/arm64/sandbox node pools.
- Admission/PSA/RBAC/NetworkPolicy/ServiceAccount/IAM changes.
- Cloud API public endpoint/network/audit/KMS key policy changes.
- Incidents revealing misconfiguration or an expiring exception.
- Periodic reviews on an approved risk-based cadence, not only before external audits.

**Expected outcome:** a sound assessment states clearly **what was verified, what could not be verified, and who owns remediation**, without deploying privileged Pods to run inappropriate tools on managed services.

## 9. Kubernetes API Authorization and RBAC: Checking Actual Privileges, Not Just Role Names

### 9.1. Verification Questions

- How does the API server authenticate user/service identities? Are appropriate client certificates/OIDC required?
- Do authorization modes/chains and admission mechanisms meet the baseline for the distribution/version?
- Which `ClusterRoleBinding` objects grant `cluster-admin` or broad permissions to groups/users/ServiceAccounts?
- Are there Roles/ClusterRoles with wildcard `*` on resources/verbs, `escalate`, `bind`, `impersonate`, or `pods/exec`?
- Are namespace tenants properly segmented? Do application ServiceAccounts genuinely need the Kubernetes API?
- Are policies in place for `anonymous-auth`, API endpoint access, and auditing? For managed control planes, identify **customer-configurable knobs**.
- Are credentials baked into container images/CI instead of using projected service account tokens or managed workload identity?
- Do aggregated ClusterRoles/role bindings make effective privileges differ from reading a single Role?

### 9.2. Read Configuration; Do Not Infer from Role Names Alone

A Pod with `serviceAccountName: default` does not prove it has or lacks permissions; the ServiceAccount may be bound via RoleBinding/ClusterRoleBinding. Naming a Role `viewer` does not guarantee minimal rights if rules include wildcards. You must read **rules, bindings, scope, and subjects**.

Example mapping table:

| Objective | Evidence | Common Pitfall |
|---|---|---|
| Least-privilege workload identities | ServiceAccount → RoleBinding/ClusterRoleBinding → rules | Missing cluster-wide ClusterRoleBindings |
| Limit API access | `automountServiceAccountToken` and effective RBAC | Automount false does not remove the SA or cloud IAM |
| Cluster-admin restrictions | Subjects of ClusterRoleBindings to cluster-admin and equivalents | Other roles with escalation/wildcards |
| API request audit | API audit sink enabled, policy/filter/retention evidence | `kubectl get events` is not Kubernetes Audit |
| Authentication boundary | API server / cloud identity config and authorized networks | Cannot be proven from a Pod manifest |

### 9.3. Why `kubectl auth can-i` Has Limits

`kubectl auth can-i` checks the current identity's permissions for an API action, which is useful for **targeted testing**. It does not represent all users/ServiceAccounts and does not provide policy history. Impersonation flags like `--as` are used only when the assessor **holds explicit impersonation authorization and approval**—never impersonate users to probe unauthorized permissions.

`kubectl auth can-i --list -n lab` can serve as an **effective authorizer hint**, subject to caveats regarding non-resource URLs/authorization mechanisms and context; cross-check against bindings, policies, and explicit test cases.

## 10. Pod Security Standards/Admission and CIS: Overlapping, Not Interchangeable

### 10.1. Three PSS Levels in Kubernetes

- **Privileged:** broad policy allowing workloads many privileged configurations.
- **Baseline:** prevents known privilege escalations and risky host-level features per standard version.
- **Restricted:** enforces tighter Pod security configuration requirements.
- **Pod Security Admission (PSA):** standard admission mechanism enforcing namespace labels `enforce`, `audit`, `warn` by profile/version.
- Other policy engines such as Kyverno/Gatekeeper/OPA, cloud admission controls, or OpenShift SCC may exist; they have distinct semantics and scopes.

**Not equivalent:** a namespace with `enforce=restricted` does not prove every other CIS Kubernetes recommendation passes (RBAC, audit, encryption, kubelet, registry...). Conversely, a benchmark does not replace PSS version-specific checks.

### 10.2. Pod Security Admission Labels

Illustrative example **only**:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.30
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

**Important limitations:**

- `v1.30` above is an **illustrative value only**, **not** a recommendation to hardcode; select the version matching your running Kubernetes/PSS release. Fields and requirements can differ across versions.
- Only `enforce` rejects API create/update requests within admission scope; `audit` and `warn` **do not block deployment**.
- A namespace without PSS labels does not mean no other policy exists; conversely, you cannot report "Restricted enforced" if only the `audit` namespace label is present.
- Pre-existing Pods may remain non-compliant after a namespace changes policy; current workload audits and inventories are still necessary.
- Exemptions, service accounts/users/runtimeClass/namespace exceptions, and controller behavior depend on configuration/version.
- Windows Pod security semantics differ from Linux; do not apply `seccomp`/Linux capabilities identically to Windows containers.

### 10.3. PSS Restricted Does Not Require Every Hardening Option

Some DevSecOps recommendations like `readOnlyRootFilesystem: true` are valuable controls, yet **must not be assumed to be mandatory requirements of PSS Restricted across every Kubernetes release**. Separate:

1. Requirements from the active PSS version.
2. Requirements from the exact CIS Benchmark/version/profile.
3. Requirements from the organization's internal security baseline.
4. Approved vendor/operator workload exceptions.

A report might state: "PSS Restricted PASS, but organization read-only rootfs hardening policy FAIL." That is a valid outcome when each finding cites a **distinct source policy**.

## 11. Linux Pod `securityContext`: Reading Accurately and Configuring Safely

### 11.1. Commonly Reviewed Fields

| Field | Common Location | Meaning / Caveat |
|---|---|---|
| `runAsNonRoot` | Pod or container securityContext | Requires non-root; image USER and runtime overrides must align |
| `runAsUser` | Pod/container securityContext | Specific UID; nonzero UID alone does not prove full host policy |
| `allowPrivilegeEscalation` | **Container** securityContext | Linux `no_new_privs`, with exceptions/behavior tied to privileged/host context |
| `capabilities.drop` | **Container** securityContext | Drops Linux capabilities, e.g., `ALL`; inspect needed adds/exceptions |
| `privileged` | Container securityContext | Broad privileges; do not infer from image name or namespace |
| `seccompProfile.type` | Pod/container securityContext | `RuntimeDefault`/`Localhost` per runtime; `Unconfined` reduces protection |
| `readOnlyRootFilesystem` | Container securityContext | Useful hardening; apps need separate write paths when required |
| `hostNetwork`/`hostPID`/`hostIPC` | PodSpec | Shares host namespaces; system use cases require review |
| `hostPath` | Pod volume | Host filesystem exposure; `readOnly` mount alone is not automatically safe |
| `procMount` | Container securityContext | Nondefault proc mounts can expand visibility |
| `hostPort` | Container ports | Node port binding; assess exposure/NetworkPolicy/risk |
| `serviceAccountName` | PodSpec | K8s API identity; check permissions and automount |
| `automountServiceAccountToken` | PodSpec/ServiceAccount | Disables API token mount when unused; cloud workload identity has nuances |

**If a field is absent:** Kubernetes defaulting or runtime behavior may determine the effective value. Do not declare "fail" or "pass" merely from a null field if the benchmark checks **effective runtime** state, unless the policy explicitly requires an **explicit value**. Record source/defaulting/version and check at the appropriate layer.

### 11.2. Illustrative Manifest for a Least-Privilege Linux Workload

```yaml
# SAMPLE ONLY, DO NOT kubectl apply verbatim.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-restricted
  namespace: security-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-restricted
  template:
    metadata:
      labels:
        app: demo-restricted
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
          image: registry.example.invalid/demo/app@sha256:<approved-64-hex-digest>
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
```

**Explanation:**

- The image digest is a placeholder and `example.invalid` does not exist for deployment; this is a **design example**, not a real deploy runbook.
- The app must actually run under UID 10001; test file ownership, read-write paths, and readiness/liveness to avoid outages.
- `readOnlyRootFilesystem` does not make `emptyDir` read-only; limit storage and permissions accordingly.
- `automountServiceAccountToken: false` will break workloads needing the Kubernetes API; design workload identity per actual needs.
- `seccompProfile: RuntimeDefault` depends on container runtime/OS/kernel; default profiles are not identical on every node.
- Setting `capabilities.drop: ALL` and `allowPrivilegeEscalation: false` requires reviewing syscalls/capabilities needed by the app and init containers.
- Kubernetes admission checks policy during the API request; a running Pod's current state can differ from the template after rollbacks/changes.
- The Pod template shows only one container; production must assess **all init/sidecar/ephemeral containers**.

### 11.3. Contrasting Dangerous Configurations

A Pod can violate multiple objectives if it contains:

```yaml
# ANTI-PATTERN for recognition only, DO NOT deploy.
spec:
  hostPID: true
  hostNetwork: true
  containers:
    - name: demo
      image: registry.example.invalid/demo/unsafe:example
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
      volumeMounts:
        - name: host-root
          mountPath: /host
  volumes:
    - name: host-root
      hostPath:
        path: /
```

Never run dangerous manifests to "test" a benchmark. Use **offline static review** and policy validation for labs; production findings rely on PodSpec snapshots and threat models/approved exceptions.

## 12. Kubelet, Control Plane, etcd, and Host: Do Not Guess from the Kubernetes API

### 12.1. Layers Typically Requiring Host/Provider Evidence

| Layer | Example Assessment Requirement | Appropriate Evidence Source |
|---|---|---|
| API server | Authn/authz, API audit, admission, TLS, endpoint exposure | Self-managed flags/manifests; managed exposed settings + provider docs/evidence |
| Controller manager | Leader election, service account/token signing, and related runtime flags | Self-managed node/control-plane config or managed provider |
| Scheduler | Host/control-plane secure communication/config | Self-managed component config or provider evidence |
| etcd | TLS/client certs, etcd peer/client endpoints, and data protection | Self-managed etcd config/host evidence; provider-managed controls if managed |
| Kubelet | Authentication/authorization, read-only port, webhook, TLS, certificate rotation | Node kubelet config/host or node image/managed service evidence |
| Container runtime | Socket/file permissions, daemon config, namespaces, logging | Host runtime config with authorized node access |
| Worker OS | CIS OS Benchmark, patch level, filesystem/SSH/network/host audit | Node OS baseline report, agent/secure management API |
| Cloud integration | API endpoint visibility, IAM/KMS/audit logs/network | Provider APIs/configs and documentation |

**Do not probe control-plane host files on EKS/GKE/AKS as if the cluster were self-managed.** When the control plane is provider-operated, build a responsibility matrix, check exposed customer controls and official documentation/attestations, and record gaps where evidence is missing.

### 12.2. Caution with Kubelet

- Kubelet runs on worker nodes and exposes APIs/ports not meant for public access.
- Authn/authz/transport and host access configs must be verified per node OS/distribution/runtime/version.
- Never open the kubelet port, disable certificate verification, run unauthenticated curl against kubelet, or grant cluster-admin just to run an audit.
- Some managed nodes disallow SSH; use node image baselines/managed configs and scoped provider support.
- Kubelet read-only ports or flag names can change or shift defaults across Kubernetes releases; **never use hard-coded audit commands from an old benchmark version**.
- ServiceAccount/RBAC securing the Kubernetes API does **not** replace kubelet endpoint security.

### 12.3. etcd and Secrets Encryption at Rest

Kubernetes Secrets data in etcd can be protected at rest via API server encryption configuration/KMS or cloud provider configuration, depending on the model. **Base64 encoding in Secret YAML is not encryption.**

Questions to answer:

1. Is the cluster control plane self-managed or provider-managed?
2. Is an encryption-at-rest feature/policy/KMS key enabled for the right resource class?
3. Which keys/providers have read/edit access, and is there a rotation/backup/recovery plan?
4. Who does K8s RBAC allow to get/list/watch Secrets?
5. Does application secret management store secrets in env/logs/PodSpecs or an external vault?
6. Is raw evidence of encryption configuration recorded **without recording secret data or key material**?
7. If a provider states storage is encrypted by default, does that satisfy the customer-managed key requirement in your benchmark/profile?

A cluster with encrypted etcd can still leak secrets via overly permissive API RBAC or application logs.

## 13. NetworkPolicy and Network Isolation: YAML Is Insufficient If CNI Does Not Enforce

### 13.1. Factors to Verify

- Do NetworkPolicy API objects and the **actual CNI plugin** support and enforce full semantics?
- How do namespaces apply default deny, ingress/egress exceptions, and DNS/service mesh paths?
- Are there `hostNetwork` Pods, node-local services, load balancers, or cloud firewall bypasses?
- Does NetworkPolicy enforce egress for that runtime/environment?
- Are policy order/selectors/endpoints verified against actual namespace/Pod labels?
- A policy that exists with a `podSelector` matching no workloads does not protect those workloads.
- Do rules include allow-all `0.0.0.0/0` or IPBlock exceptions requiring threat review?
- Do IPv6, NodeLocal DNSCache, or service mesh/eBPF datapaths affect outcomes?

### 13.2. Default-Deny YAML for Offline Analysis

```yaml
# REVIEW ONLY, DO NOT APPLY TO PRODUCTION.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: security-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

**Consequence:** if the CNI supports NetworkPolicy, this policy blocks ingress and egress for Pods in that namespace, potentially blocking **DNS, storage, metrics, health probes, and API calls**, depending on traffic paths. Never apply to production namespaces without designing allow rules and a rollout strategy.

In a **read-only** lab, use the manifest as static data to identify scope. Verifying true enforcement requires **authorized traffic tests in staging**, not just reading YAML.

### 13.3. N/A Requires Rationale

If a managed platform does not use the Kubernetes NetworkPolicy API or a serverless service relies on different cloud network controls, map the recommendation to product-specific controls per the appropriate benchmark rather than "inventing Kubernetes NetworkPolicy" on an unsupported platform.

## 14. Audit Logging, Host Protection, and Runtime Observability

### 14.1. Mapping Logging Controls Across Three Layers

| Layer | Source | What to Verify |
|---|---|---|
| Kubernetes control-plane audit | API audit policy/sink/provider service | Enabled, event levels/stages, tamper protection, retention, access |
| Node/host logs | Kubelet/CRI/system journal/host audit | Forwarder health, time synchronization, privileged access |
| Workload/runtime security | Process/network/Falco/Tetragon/eBPF/app logs | ContainerID → Pod UID mapping, sensor coverage, event drops |

**Kubernetes Events** (Pod `BackOff`, `Pulled`...) **are not** API Audit, and API Audit **does not automatically record every syscall**. Never declare event visibility verified simply because a dashboard shows log ingestion.

### 14.2. Protecting Data in Audit Logs

- `RequestResponse` audit policies on Secrets or objects carrying token payloads can log sensitive data.
- Retention, immutable storage, and role permissions must match data classification.
- Correlate using UTC/`eventTime`, Pod UID/full container ID, and policy version.
- SIEM tickets should hold sanitized summaries, while raw evidence stays in a restricted store.
- Do not enable excessive logging in production just to "PASS" a CIS item without evaluating storage costs, PII exposure, or provider quotas.
- Cloud-managed control-plane logs depend on features/sinks/retention configurable by customers; internal provider logs are not customer-accessible by default.

### 14.3. Host/Runtime Auditing Are Separate Controls

Docker security options, kernel audit, seccomp, AppArmor/SELinux, cgroups, containerd/Kubelet configs, and host OS patch state belong to distinct layers. A Docker Engine benchmark does not verify Kubernetes RBAC; a namespace PSA policy does not verify kubelet network APIs or host SSH hardening.

## 15. Docker Engine: Choosing the Right Version and Distinguishing Read-Only Checks from Daemon Access Risk

### 15.1. Common Objectives

- Do not expose Docker daemon sockets/TCP to unauthorized clients.
- If the daemon remote API is exposed, enforce authentication/TLS/network controls per policy; avoid unauthenticated TCP endpoints.
- Restrict groups/users with Docker socket access—on Linux, daemon socket access can grant host-level privileges.
- Align Docker daemon/rootless/userns-remap policies with the app/host model.
- Security profiles (seccomp/AppArmor/SELinux) and keeping `privileged` disabled by default.
- Log driver/retention and host-level audit events.
- Container filesystem/capabilities/ulimits/resource limits per threat model.
- Secrets management, image trust/source, vulnerability/publisher metadata.
- Host OS/systemd/daemon binary/file permissions/patch cadence.
- Never mount host root or the Docker socket into application containers.

**Note:** not every row above is a CIS Docker Benchmark recommendation in **every version/profile**. Verify against the official document before assigning IDs or scored status.

### 15.2. Inspecting Docker Configuration Safely

On an **authorized Docker lab host**, you can check:

```bash
# DO NOT run against an unauthorized Docker daemon.
docker context show
docker version
docker info --format '{{json .SecurityOptions}}'

# List only existing containers in the Docker lab.
docker ps --format '{{.ID}} {{.Image}} {{.Names}}'
```

**Security:** Docker daemon API/socket access is generally a high-privilege capability. A `docker info` command is read-only, but **permission to talk to the daemon** is not read-only at the authorization level. Never add users to the docker group or mount `/var/run/docker.sock` into Pods/apps just to run audits.

### 15.3. Do Not Blindly Write a "CIS-Compliant" `daemon.json` for Every Host

Settings such as `userns-remap`, rootless mode, log drivers, live restore, iptables, inter-container communication, TLS, and defaults have specific dependencies and compatibility constraints. A configuration suited to standalone Docker Engine does **not apply** to Kubernetes nodes running containerd and may break service meshes or storage. Official documentation/audit baselines + change review + rollback are mandatory.

**Anti-pattern:** seeing a scanner report "daemon TLS FAIL" and opening the Docker TCP API on an unencrypted port to test. Opening that port can severely expand the attack surface; verify via host configs and authorized network policies instead.

## 16. Using `kube-bench` and Assessment Tools Properly

### 16.1. Capabilities and Limitations of `kube-bench`

`kube-bench` is a community tool that runs Kubernetes security checks based on versioned CIS Benchmark controls and configuration test mappings. **It is not CIS certification**, does not automatically cover all controls/manual items, and results depend on:

- Selected benchmark version/profile.
- Kubernetes distribution/runtime, component paths/flags, and version.
- Permissions to read host/control-plane/worker configs.
- Tool version and YAML test definitions.
- Node role and control-plane access.
- Managed provider restrictions.
- Items requiring manual/conditional evaluation.

On a managed cluster, running a Job/Pod with `hostPath: /` or privileged mounts just so `kube-bench` can read host files **is not permitted by default**; it requires security review, blast-radius analysis, and an appropriate test environment. Never deploy an audit agent with `cluster-admin` or host mounts in a production namespace just to make a dashboard look good.

### 16.2. Commands to View Help/Version Only on a Lab Machine with the Tool Installed

```bash
# On a LAB machine with the approved tool source/version installed.
kube-bench version
kube-bench --help

# DO NOT copy a random kube-bench run command from the Internet
# onto a production cluster. Select matching benchmark mapping and scope first.
```

Flags and benchmark options vary across tool versions. Do not treat `--benchmark <version>` in documentation as a production command without verifying local tool/benchmark config support; likewise, never modify filesystem config paths to fabricate a PASS.

### 16.3. Comparing Tool Layers

| Tool / Layer | Best Suited For | Does Not Replace |
|---|---|---|
| CIS benchmark document + manual review | Normative recommendations, profiles/scoping | Runtime truth, automated evidence |
| `kube-bench` or equivalent audit runner | K8s/node/control-plane config per supported test definitions | Contractual benchmark + all manual/managed controls |
| CIS-CAT / licensed vendor tools | Assessment per supported profile/asset | N/A/inherited review and business risk |
| Static manifest linters (`kube-score`, `kube-linter`) | Pre-deploy Pod/workload design | Actual host/Kubelet/control-plane state |
| Kyverno/Gatekeeper/OPA policy tests | Admission rules and cluster/workload policy-as-code | Full CIS-scoped compliance |
| Pod Security Admission | Baseline/Restricted namespace enforce/audit/warn | RBAC, encryption, registry, host hardening |
| Container image scanner/SBOM/signing | Image CVEs/provenance | Kubernetes configuration benchmarks |
| CSPM/KSPM/cloud security posture | Provider IAM/network/audit and managed configs | Exact benchmark version/formal audit scope |
| Runtime Falco/Tetragon/CNI logs | Behavioral anomalies / incident evidence | Static configuration baseline compliance |

**Two sources are required:** (1) check the **exact recommendation** of the CIS version/profile, and (2) observe the **actual configuration** of the product. A tool PASS is meaningful only when the profile and check implementation genuinely match.

## 17. Practice A — Inspecting the Cluster and Selecting the Right Benchmark (Read-Only)

**Goal:** build a platform profile before picking a CIS Benchmark, rather than running an arbitrary test suite.

**Prerequisites:** authorized `kubectl` access to a **lab cluster**, or use a sample inventory table offline. No write permissions are required. If you lack `list nodes` permission, record `UNKNOWN_NODE_INVENTORY`; do not request `cluster-admin`.

### 17.1. Preflight Context and Versions

```bash
# Run only against a kubeconfig and cluster you are authorized to access.
kubectl config current-context

# Show client/server versions depending on kubectl version capabilities.
kubectl version -o yaml

# If authorized to list nodes, inspect OS/CRI/Kubelet per node.
kubectl get nodes -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      (.status.nodeInfo.operatingSystem // "UNKNOWN"),
      (.status.nodeInfo.architecture // "UNKNOWN"),
      (.status.nodeInfo.osImage // "UNKNOWN"),
      (.status.nodeInfo.kubeletVersion // "UNKNOWN"),
      (.status.nodeInfo.containerRuntimeVersion // "UNKNOWN")
    ] | @tsv
'
```

The `containerRuntimeVersion` field typically shows `containerd://...` or `cri-o://...` and does not specify full node OS support/config. Mixed Windows/Linux clusters must be assessed separately.

### 17.2. Choosing a Profile Using a Decision Table

| Lab Input | Sample Input | Decision |
|---|---|---|
| Kubernetes API server | v1.x.y from actual output | Check which approved CIS benchmark supports that version/distribution |
| Distribution | EKS/GKE/AKS/OpenShift/upstream | Prefer the product-specific assessment scope when available |
| Node runtime | containerd | Do not apply Docker Engine daemon tests when Docker is absent |
| Worker OS | Linux distro A and Windows Server | Separate host OS/PSS checks by platform |
| Control-plane owner | Managed provider | Split inherited vs. exposed customer configs |
| Namespace type | production payments | Assign owner/risk tier for prioritization |
| Tool | kube-bench version + mapping release | Verify mapping compatibility; never guess |

### 17.3. Submission Profile

```text
Cluster identity/owner: ...
Kubernetes server version: ...
Distribution/product/mode: ...
Linux/Windows node pools and runtimes: ...
Control-plane responsibility: self-managed/managed/hybrid
Benchmark product/release/profile from approved document: ...
Applicability decision source: ...
Manual/provider evidence needed: ...
Tools tested, versions and privileges: ...
Assessment date UTC: ...
State: READY_FOR_ASSESSMENT / PROFILE_NOT_VERIFIED
```

**PASS:** select the right benchmark type and list missing data. A node without a Docker daemon is **not** marked FAIL on Docker daemon controls.

## 18. Practice B — Namespace Pod Security Admission Labels (Read-Only)

**Goal:** evaluate **declared PSA configuration** per namespace, distinguishing enforce/audit/warn and version pins. Do not yet conclude all Pods are secure.

### 18.1. Reading Labels of an Authorized Namespace

```bash
ns="security-lab"

kubectl get namespace "$ns" -o json |
jq '{
  namespace: .metadata.name,
  uid: .metadata.uid,
  enforce: (.metadata.labels["pod-security.kubernetes.io/enforce"] // "UNSET"),
  enforceVersion: (.metadata.labels["pod-security.kubernetes.io/enforce-version"] // "UNSET"),
  audit: (.metadata.labels["pod-security.kubernetes.io/audit"] // "UNSET"),
  auditVersion: (.metadata.labels["pod-security.kubernetes.io/audit-version"] // "UNSET"),
  warn: (.metadata.labels["pod-security.kubernetes.io/warn"] // "UNSET"),
  warnVersion: (.metadata.labels["pod-security.kubernetes.io/warn-version"] // "UNSET")
}'
```

This is a read-only command. If the namespace does not exist or RBAC denies access, record `UNKNOWN`. Never create namespaces or alter labels in production to make a lab "pass."

### 18.2. Interpreting Cases

| Observation | What Can Be Claimed | Cannot Be Inferred |
|---|---|---|
| `enforce=restricted` | Namespace declares Restricted enforcement per PSA/version, if PSA is active | All existing Pods and all CIS controls PASS |
| `audit=restricted`, enforce unset | Audit-level feedback is configured, if PSA is active | Admission will reject invalid Pods |
| `warn=restricted` | User warning behavior enabled when admission supports it | Workloads are blocked |
| Labels unset | No explicit PSA namespace label in snapshot | No other policy or provider default exists |
| `enforce=baseline` | Baseline enforcement declared | Restricted enforcement is applied |
| `enforce-version=latest` | Selects the newest Kubernetes PSS policy version supported by the server | Requirements remain fixed across upgrades |
| `enforce-version=v1.x` | PSS evaluation pinned to that version if supported | This version equals the CIS Benchmark version by default |

### 18.3. Paper-Only Negative Tests

1. A namespace has `audit=restricted` and `enforce=baseline`: record **enforce Baseline, audit Restricted**, not Restricted enforced.
2. A namespace enforces Restricted, yet an older `privileged` Pod still exists: evaluate **existing state** separately; PSS enforcement does not automatically delete pre-existing Pods.
3. PSA has configured exemptions for certain usernames/RuntimeClasses/namespaces: labels alone cannot prove every API request is blocked.
4. A managed cluster uses an additional policy engine alongside PSA: list all policy sources and precedence.

**PASS:** distinguish declared enforcement from effective enforcement and identify missing evidence.

## 19. Practice C — Inspecting `securityContext` Across All Containers (Read-Only)

**Goal:** capture exact PodSpecs for regular/init/ephemeral containers while preserving `false` values instead of losing them via jq `//`. This builds finding evidence, though it **does not replace an official CIS audit implementation**.

### 19.1. Extraction Command

```bash
ns="security-lab"

kubectl -n "$ns" get pods -o json |
jq '
  .items[] as $p
  | (
      (($p.spec.containers // [])
        | map(. + {"_kind": "regular"}))
      + (($p.spec.initContainers // [])
        | map(. + {"_kind": "init"}))
      + (($p.spec.ephemeralContainers // [])
        | map(. + {"_kind": "ephemeral"}))
    )[] as $c
  | {
      namespace: $p.metadata.namespace,
      podName: $p.metadata.name,
      podUid: $p.metadata.uid,
      node: ($p.spec.nodeName // "UNSCHEDULED"),
      containerKind: $c._kind,
      containerName: $c.name,
      image: $c.image,
      privileged: (
        $c.securityContext.privileged
        | if . == null then "UNSET" else . end
      ),
      allowPrivilegeEscalation: (
        $c.securityContext.allowPrivilegeEscalation
        | if . == null then "UNSET" else . end
      ),
      readOnlyRootFilesystem: (
        $c.securityContext.readOnlyRootFilesystem
        | if . == null then "UNSET" else . end
      ),
      runAsNonRootContainer: (
        $c.securityContext.runAsNonRoot
        | if . == null then "UNSET" else . end
      ),
      runAsNonRootPod: (
        $p.spec.securityContext.runAsNonRoot
        | if . == null then "UNSET" else . end
      ),
      droppedCapabilities: ($c.securityContext.capabilities.drop // []),
      addedCapabilities: ($c.securityContext.capabilities.add // []),
      seccompAtPod: ($p.spec.securityContext.seccompProfile.type // "UNSET"),
      seccompAtContainer: ($c.securityContext.seccompProfile.type // "UNSET"),
      hostNetwork: (
        $p.spec.hostNetwork
        | if . == null then "UNSET" else . end
      ),
      hostPID: (
        $p.spec.hostPID
        | if . == null then "UNSET" else . end
      ),
      hostIPC: (
        $p.spec.hostIPC
        | if . == null then "UNSET" else . end
      ),
      hostPaths: [
        $p.spec.volumes[]?
        | select(.hostPath != null)
        | {name, hostPath: .hostPath.path}
      ]
    }
'
```

**Why use `if . == null`:** in jq, `false // "UNSET"` returns `"UNSET"` because `//` treats `false` as a fallback trigger. This bug easily **misclassifies `privileged: false` as unconfigured**. Security-critical booleans must preserve true/false/null accurately.

### 19.2. Interpretation and Limitations

- Pods can contain multiple containers; **never** check only `containers[0]`.
- Pod-level and container-level `securityContext` have precedence rules; report both raw values and let the evaluator compute effective settings per field semantics.
- `UNSET` is not automatically FAIL or PASS; verify Kubernetes defaults, RuntimeClass, policies, and exact benchmark requirements.
- `hostPath` creates exposure risk; `readOnly: true` on a volume mount does not make a host socket API safe if the container holds corresponding privileges.
- Some Linux fields have no semantics on Windows; scope checks by node OS and workload spec.
- Actual Pod `imageID`/status for provenance belongs to **image security**, and cannot be inferred from PodSpec alone.
- Record snapshot time and cluster identity, and do not publish host paths or internal volumes outside IR/audit scope.

### 19.3. Inspection Outcomes

| Condition | Example | Learner Status |
|---|---|---|
| Container has `privileged: true` | Unapproved app | Candidate FAIL / critical review |
| Container has `allowPrivilegeEscalation: false` | Regular app | Observed explicit false; compare against policy |
| Container has `seccompProfile.type=RuntimeDefault` | Linux | Observed; verify runtime support and benchmark context |
| `runAsNonRoot` true at Pod, unset at container | Inherits Pod setting where applicable | Do not mark unset as FAIL automatically |
| Pod has `hostPID: true` | Host sharing | Needs exception/owner if system agent workload |
| Windows container, seccomp unset | Different OS semantics | N/A for Linux-only check with OS evidence |

**PASS:** snapshot preserves boolean values and lists candidate findings without inventing recommendation IDs.

## 20. Practice D — Offline Static Review of Two Sample Pods via JSON

**Goal:** practice reasoning from anomalous configurations without deploying privileged Pods. The data below stays solely on the **learner's machine**, never submitted to Kubernetes.

### 20.1. File `pods-offline.json`

```json
[
  {
    "metadata": {"namespace": "lab", "name": "web-safe", "uid": "LAB-UID-1"},
    "spec": {
      "securityContext": {
        "runAsNonRoot": true,
        "seccompProfile": {"type": "RuntimeDefault"}
      },
      "containers": [
        {
          "name": "web",
          "image": "registry.example.invalid/web@sha256:SYMBOLIC",
          "securityContext": {
            "allowPrivilegeEscalation": false,
            "privileged": false,
            "readOnlyRootFilesystem": true,
            "capabilities": {"drop": ["ALL"]}
          }
        }
      ]
    }
  },
  {
    "metadata": {"namespace": "lab", "name": "host-agent-unsafe", "uid": "LAB-UID-2"},
    "spec": {
      "hostPID": true,
      "hostNetwork": true,
      "volumes": [{"name": "host-root", "hostPath": {"path": "/"}}],
      "containers": [
        {
          "name": "agent",
          "image": "registry.example.invalid/agent:untrusted",
          "securityContext": {"privileged": true, "allowPrivilegeEscalation": true},
          "volumeMounts": [{"name": "host-root", "mountPath": "/host"}]
        }
      ]
    }
  }
]
```

`SYMBOLIC` is not a valid OCI digest. Both objects are **illustrative inputs**, not manifests to apply.

### 20.2. Checking a Set of Risk Indicators

```bash
jq -r '
  .[]
  | . as $p
  | [
      ($p.spec.hostPID == true),
      ($p.spec.hostNetwork == true),
      ([$p.spec.volumes[]? | select(.hostPath != null)] | length > 0),
      ([($p.spec.containers // [])[] |
        select(.securityContext.privileged == true)] | length > 0)
    ] as $risk
  | [
      $p.metadata.name,
      (if any($risk[]; .) then "REVIEW_RISK" else "NO_SELECTED_RISKS" end)
    ] | @tsv
' pods-offline.json
```

**Expected:** `web-safe → NO_SELECTED_RISKS` and `host-agent-unsafe → REVIEW_RISK`. This is only a **demo linter for four indicators**; `NO_SELECTED_RISKS` **does not prove** PSS Restricted or CIS compliance. For example, `web-safe` still lacks many fields, policies, and runtime evidence that require verification.

### 20.3. Negative Tests

- Add an init container with `privileged: true` while keeping the app safe → the demo command only inspects regular containers and would **miss it**; upgrade the checker or record a coverage gap. Production evaluators must inspect init/ephemeral containers.
- Set `hostPID: false` and `hostNetwork: false`, but `hostIPC: true` → the demo command does not check `hostIPC`, so it does not prove policy PASS.
- Specify an image with a mutable tag and minimal privileges → separate image signing/scanning policies are still required.
- Windows node + Linux-only seccomp requirement → do not evaluate as a Linux node.

**PASS:** learners explain why a single scanner/test proves only **the rules it actually checks**, not "zero remaining risk."

## 21. Practice E — Checking RBAC/ServiceAccounts Within Your Own Permissions

**Goal:** produce evidence of observable permissions without reading Secret contents or impersonating another principal.

### 21.1. Effective Permissions of the Current User

```bash
ns="security-lab"

# Check permissions of the active identity only; do not impersonate.
kubectl auth can-i get pods -n "$ns"
kubectl auth can-i get secrets -n "$ns"
kubectl auth can-i create pods --subresource=exec -n "$ns"

# Useful for review, though output may be incomplete/different depending on authorizer.
kubectl auth can-i --list -n "$ns"
```

These commands inspect permissions/authorization, **without retrieving Secret data or exec'ing into Pods**. If an older `kubectl` version does not support `--subresource`, check `kubectl auth can-i --help` and use the supported syntax; do not probe live APIs to prove access.

### 21.2. Reading ServiceAccounts Metadata

```bash
kubectl -n "$ns" get serviceaccounts -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      .metadata.uid,
      (
        .automountServiceAccountToken
        | if . == null then "UNSET" else tostring end
      )
    ] | @tsv
'
```

`UNSET` means the SA has no explicit option; Pod-level settings can override it, and effective token mounting still depends on Kubernetes/service configuration. Never conclude an API token was exposed just because automount is unset.

### 21.3. Reading Bindings If RBAC Permits

```bash
# Read-only command. If listing is denied, record UNKNOWN rather than requesting higher privileges.
kubectl -n "$ns" get rolebindings -o json |
jq -r '
  .items[]
  | . as $b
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

**Limitation:** a `RoleBinding` can reference a `ClusterRole`, and a ServiceAccount may also receive permissions from a `ClusterRoleBinding`. Reading only namespaced RoleBindings is insufficient to declare effective least privilege. For privileged accounts or impersonation risks, an authorized owner must review per approved audit procedures.

### 21.4. Evaluation Table

| Fact | Valid Conclusion |
|---|---|
| Current user `can-i get secrets = yes` | Permission granted by authorizer to current identity; review if outside duties |
| `can-i = no` | Current context lacks permission, but other users are unchecked |
| ServiceAccount `automount=false` | SA-level explicit token mount restriction; check Pod overrides |
| RoleBinding attaches only a read-only Role | Candidate least privilege; must still verify ClusterRoleBindings/effective permissions |
| RBAC list returns Forbidden | UNKNOWN / permission gap; do not auto-mark compliance PASS or FAIL |

**PASS:** no `--as` impersonation, no exporting Secrets, and no inferring cluster-wide state from a single user's permissions.

## 22. Practice F — Read-Only NetworkPolicy Selector/Effectiveness Review

**Goal:** determine whether policies cover Pods and distinguish **YAML existence** from **CNI enforcement**.

### 22.1. Listing Policies and Selectors

```bash
ns="security-lab"

kubectl -n "$ns" get networkpolicies -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      .metadata.uid,
      (.spec.podSelector | tojson),
      ((.spec.policyTypes // []) | join(",")),
      ((.spec.ingress // []) | length | tostring),
      ((.spec.egress // []) | length | tostring)
    ] | @tsv
'
```

If `kubectl get networkpolicies` returns no policies: **do not assume** all traffic is permitted; CNI/cloud firewall/service mesh controls may apply, though Kubernetes NetworkPolicy coverage remains a gap to review.

### 22.2. Using Labels to Check Scope

```bash
kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,LABELS:.metadata.labels'
```

Compare policy selectors against actual Pod labels, paying attention to `matchExpressions` and `namespaceSelector` in peer rules. A simple policy label can select zero Pods. Tools can list policies but **cannot verify CNI enforcement**; staging traffic tests should be designed and approved by the Network/Platform team.

### 22.3. Counterexample

```yaml
# REVIEW ONLY, do not apply.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-app
  namespace: security-lab
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes:
    - Ingress
  ingress: []
```

This policy isolates **Ingress** for Pods matching `app=checkout` when the CNI supports NetworkPolicy; it does **not** block Egress. Check other additive policies (Kubernetes NetworkPolicy additive semantics). Actual traffic posture must be tested, not inferred from a single document.

**PASS:** includes selectors, `policyTypes`, CNI context, and enforcement evidence or UNKNOWN.

## 23. Practice G — Mapping Control-Plane/etcd/Host Controls to Managed Provider Responsibility

**Goal:** practice classifying **NOT_APPLICABLE / INHERITED / UNKNOWN / CUSTOMER_CONFIG** for controls that cannot be checked via the regular Kubernetes API.

### 23.1. Simulated Scenarios

| Asset | Context | Illustrative Decision |
|---|---|---|
| Self-managed kubeadm control plane | Platform manages hosts/manifests | Host/config audit **may apply**, requiring proper access/guidance |
| EKS managed API server host filesystem | AWS manages control-plane hosts | **INHERITED / provider evidence needed**; do not auto-assign FAIL |
| EKS public API endpoint access | Customer configures exposed options | **CUSTOMER_CONFIG**: inspect endpoint access/network settings |
| GKE Autopilot node Kubelet flags | Node management restricted by provider | Determine provider responsibility/evidence; **UNKNOWN** if unavailable |
| Docker daemon check on containerd-only node | No Docker Engine daemon | **NOT_APPLICABLE** with runtime inventory evidence |
| Kubernetes RBAC in managed cluster | Customer manages Roles/Bindings | **CUSTOMER_CONFIG**, not fully inherited |
| Secrets KMS encryption requirement | Managed service offers feature and policy | Check **actual configured state** + provider docs; do not auto-PASS |
| Windows node with Linux seccomp | No Linux seccomp semantics | **NOT_APPLICABLE** for Linux-only check; requires Windows hardening |

### 23.2. Applicability Record Template

```text
Benchmark and release: ...
Exact recommendation ID: ...
Asset/cluster/node pool: ...
Managed service mode: ...
Who can configure? Provider / Customer / Shared / Unknown
Is the control applicable? YES / NO / PARTIAL / UNKNOWN
Required evidence source: ...
Observed evidence: ...
State: PASS / FAIL / INHERITED / NOT_APPLICABLE / UNKNOWN
Reason and supporting link/version: ...
Owner and follow-up by date: ...
```

**PASS:** do not deploy privileged DaemonSets/hostPath Pods to fetch provider control-plane flags, and do not mark INHERITED as PASS without supporting evidence.

## 24. Practice H — Docker Engine Security Review Without Changing Daemon Config

**Goal:** distinguish Docker runtime metadata, daemon configuration, and socket privileges. Do not expose a daemon TCP endpoint or alter `daemon.json` to "test."

### 24.1. On an Authorized Docker Lab

```bash
# Informational commands. Docker socket access still carries strong privileges.
docker context show
docker version
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.ServerVersion}}'

# No registry login, no docker run, no docker exec.
```

If Docker Engine is absent, do not install Docker or start a daemon just to run the CIS Docker Benchmark. If Kubernetes nodes use containerd/CRI-O, switch benchmark scope.

### 24.2. Illustrative Docker Daemon Configuration Example

```json
{
  "hosts": ["fd://"],
  "log-driver": "local",
  "live-restore": true
}
```

This is a **standalone JSON example**, not a "CIS-compliant `daemon.json`" and not universally applicable. `fd://` relies on systemd socket activation or appropriate startup mechanisms; `log-driver`/`live-restore` may not be supported or compatible across every deployment. Never copy it to `/etc/docker/daemon.json` or reload production Docker.

### 24.3. Assessment Scenarios

| Case | What Is Known | What Still Must Be Checked |
|---|---|---|
| Docker daemon does not expose TCP in static config | Declared config evidence exists | Effective systemd launch args, socket activation, firewall/network |
| Docker `SecurityOptions` lists seccomp | Runtime reports security option | Whether any containers run with `--security-opt seccomp=unconfined` |
| Rootless Docker | Reduces certain host privilege assumptions | Compatibility, user namespaces, daemon socket/access, network and app constraints |
| Container uses `--privileged` | Severe host isolation risk | Container args inventory, user exception, business need |
| Docker socket mounted into container | Container has access to daemon API within token/permission scope | Do not treat a read-only mount as a read-only API |
| Daemon host logs enabled | Log source exists | Retention, tamper resistance, ingestion, drops |
| Docker absent / containerd-only | Outside Docker daemon scope | Kubernetes/OS/containerd benchmark mapping |

### 24.4. Lesson on Read Access

A user able to access the Docker daemon can execute mutating API calls with host-level impact. **Running read-only commands does not mean the granted permission is read-only.** Without an authorized Docker lab, complete the exercise using offline data and state UNKNOWN rather than opening a daemon socket.

**PASS:** identify the exact source needed per item; never mark PASS solely from one field in `docker info`.

## 25. Practice I — Analyzing a Simulated Audit Tool Report

**Goal:** interpret the status of a CIS check set **without running `kube-bench` on a real node**. The data below uses a **lab-created schema**, NOT real JSON output from `kube-bench` or CIS-CAT.

### 25.1. File `audit-lab.json`

```json
{
  "benchmark": "approved-kubernetes-or-provider-benchmark",
  "version": "organization-approved-release",
  "profile": "approved-profile",
  "asset": "lab-cluster",
  "checks": [
    {"id": "LAB-001", "control": "workload privilege restriction", "state": "PASS"},
    {"id": "LAB-002", "control": "rbac least privilege", "state": "FAIL"},
    {"id": "LAB-003", "control": "network isolation", "state": "MANUAL_REVIEW"},
    {"id": "LAB-004", "control": "managed control-plane config", "state": "INHERITED"},
    {"id": "LAB-005", "control": "docker daemon on containerd node", "state": "NOT_APPLICABLE"},
    {"id": "LAB-006", "control": "etcd encryption proof", "state": "UNKNOWN"},
    {"id": "LAB-007", "control": "audit log retention", "state": "FAIL"},
    {"id": "LAB-008", "control": "service token management", "state": "PASS"}
  ]
}
```

The `LAB-...` IDs are synthetic to **avoid misattributing CIS recommendation numbers**.

### 25.2. Counting States Without Hiding Unknowns

```bash
jq '
  .checks
  | group_by(.state)
  | map({state: .[0].state, count: length})
' audit-lab.json
```

**Expected:** PASS 2, FAIL 2, MANUAL_REVIEW 1, INHERITED 1, NOT_APPLICABLE 1, UNKNOWN 1. **Total = 8.** Do not compute `PASS/(PASS+FAIL) = 2/4 = 50%` as "50% of the whole cluster passes" while ignoring manual/inherited/unknown items and an unverified benchmark profile.

### 25.3. Extracting Findings Requiring Follow-Up

```bash
jq -r '
  .checks[]
  | select(
      .state == "FAIL"
      or .state == "UNKNOWN"
      or .state == "MANUAL_REVIEW"
    )
  | [.id, .state, .control] | @tsv
' audit-lab.json
```

Expected: LAB-002, LAB-003, LAB-006, LAB-007. LAB-004 (INHERITED) also requires provider evidence; do not omit it from the report merely because it is not FAIL.

### 25.4. Record Completeness Check

- Does it specify the exact benchmark release/profile/asset scope? Lab file uses placeholders → **INSUFFICIENT** for production audits.
- Are raw evidence method/tool version/time present? **NO**; must be added.
- Are real recommendation IDs mapped? **NO**; do not claim CIS certification.
- Is the exact Kubernetes/provider mode validated? **NO**; requires platform inventory.
- Are reviewers and owners assigned for manual/inherited/unknown items? **NO**; add in tickets.

**PASS:** offline results remain a **report classification exercise**, not promoted into claims about a live cluster.

## 26. Practice J — Offline Mapping of Recommendations to Assets and Owners

**Goal:** avoid two common errors: applying Docker daemon items to containerd hosts and treating provider-managed control-plane items as customer FAILs.

### 26.1. Lab Dataset

```json
[
  {
    "id": "LAB-DOCKER-1",
    "objective": "Docker daemon remote API protection",
    "asset": "node-a",
    "runtime": "containerd",
    "controlPlane": false,
    "providerManaged": false
  },
  {
    "id": "LAB-K8S-1",
    "objective": "API server backend protection",
    "asset": "managed-api-server",
    "runtime": "not-a-worker",
    "controlPlane": true,
    "providerManaged": true
  },
  {
    "id": "LAB-K8S-2",
    "objective": "Kubernetes namespace RBAC",
    "asset": "namespace-payments",
    "runtime": "containerd",
    "controlPlane": false,
    "providerManaged": false
  }
]
```

Save as `applicability-lab.json` on your personal lab machine.

### 26.2. Educational Classification Logic

```bash
jq -r '
  .[]
  | [
      .id,
      .asset,
      (
        if (.id | startswith("LAB-DOCKER")) and .runtime != "docker"
        then "NOT_APPLICABLE_CANDIDATE"
        elif .controlPlane and .providerManaged
        then "INHERITED_NEEDS_PROVIDER_EVIDENCE"
        else "CUSTOMER_EVALUATION_NEEDED"
        end
      )
    ] | @tsv
' applicability-lab.json
```

**Expected:** LAB-DOCKER-1 → NOT_APPLICABLE_CANDIDATE; LAB-K8S-1 → INHERITED_NEEDS_PROVIDER_EVIDENCE; LAB-K8S-2 → CUSTOMER_EVALUATION_NEEDED.

**Important:** IDs and rules here are **lab-invented**. Real CIS recommendations have specific scopes and subtler shared-responsibility boundaries. A "managed" label **does not make all control-plane or RBAC controls pass automatically**. Production conclusions require official benchmark text, distribution/vendor responsibilities, cloud settings, evidence, and a reviewer.

### 26.3. Negative Tests

- Change `node-a`'s runtime to `docker`: the Docker item becomes applicable, but **not yet PASS**; the real daemon must be checked.
- Change `providerManaged=false` on the API server: requires collecting self-managed control-plane evidence.
- Set `providerManaged=true` on namespace RBAC: **customer effective RBAC must still be reviewed**; never rely on that naive classifier in production.
- If the asset is a Windows node, Linux seccomp requirements need OS-aware applicability rather than treating "Kubernetes cluster" as applying everything.
- If product/runtime cannot be determined: record `UNKNOWN`, not `NOT_APPLICABLE`.

## 27. Practice K — Manual Evidence for Audit, Encryption, and Provider-Managed Controls

**Goal:** learn how to properly record **MANUAL_REVIEW**, **INHERITED**, or **UNKNOWN** without reading Secrets or SSH'ing into nodes.

### 27.1. Evidence Collection Table

| Objective | Suggested Source | Minimum Evidence | Why Alternatives Are Insufficient |
|---|---|---|---|
| Kubernetes API Audit | Cloud provider audit config or self-managed policy/sink | Enabled status, policy/scope, retention, sample event metadata | `kubectl get events` is not Audit |
| Secrets encryption-at-rest | Cloud KMS feature/config or self-managed EncryptionConfiguration | Feature/algorithm/key policy, resource scope, provider assurance | Secret YAML only shows base64 |
| Kubelet auth/transport | Node config/image and Platform/Provider report | Node pool/version/config and secure effective behavior | Pod securityContext does not prove kubelet |
| etcd TLS | Self-managed etcd/API config or provider assurance | Endpoint/cert config, provider-owned feature evidence | Lack of host access means lack of evidence |
| Docker socket permissions | Host/systemd permissions per authorized asset report | Owner/group/access and daemon exposure | `kubectl get pods` does not check host file perms |
| Audit retention | SIEM/log bucket retention/IAM settings | Days, access, tamper protections, and delivery health | Having an agent DaemonSet is not enough |
| API endpoint restriction | Cloud API exposed setting, firewall/IP allowlist | Endpoint mode/authorized networks and effective rules | Cluster running does not prove endpoint is private |

### 27.2. Evidence Request Template for Platform/Cloud Teams

```text
Benchmark product/release/profile: ...
Exact recommendation ID from approved document: ...
Asset/cluster/node pool: ...
Control ownership: Provider / Platform / Cloud team / App team
Required evidence: config snapshot / API response / attestation
Requested time window UTC: ...
Evidence classification: internal-restricted
Requested provider assurance source: ...
Allowed data fields: config metadata only, no secrets/tokens
Evidence received/time: ...
Reviewer decision: PASS / FAIL / INHERITED / UNKNOWN
Confidence and residual risk: ...
Remediation / next review owner: ...
```

**Do not ask** administrators to send private keys, raw kubeconfigs, or etcd snapshots/Secret payloads in tickets. This template suffices to request **configuration results/metadata** over a secure channel.

### 27.3. Exercise Completion Condition

When the provider has not confirmed a control, the status may be **INHERITED_WITH_GAP** in an internal reporting model, or INHERITED with low confidence and pending evidence. Never declare PASS solely from generic marketing documentation.

## 28. Practice L — Checking Drift and Pre/Post-Remediation Retests via Offline JSON

**Goal:** prove that a change requires **retest results on the same asset/benchmark**, while recording impacts and evidence.

### 28.1. Files `before.json` and `after.json`

```json
{
  "snapshot": "before",
  "benchmarkVersion": "approved-profile-v1",
  "assetUid": "pod-uid-lab",
  "checks": {
    "noPrivilegeEscalation": false,
    "nonRoot": false,
    "seccompRuntimeDefault": false,
    "noHostPID": true
  }
}
```

```json
{
  "snapshot": "after",
  "benchmarkVersion": "approved-profile-v1",
  "assetUid": "pod-uid-lab",
  "checks": {
    "noPrivilegeEscalation": true,
    "nonRoot": true,
    "seccompRuntimeDefault": true,
    "noHostPID": true
  }
}
```

**These are simulated checks** without CIS recommendation IDs and **do not prove** effective kubelet runtime behavior. The two JSON files illustrate comparing state changes.

### 28.2. Generating a Diff Table with jq

```bash
jq -n \
  --slurpfile before before.json \
  --slurpfile after after.json '
  ($before[0]) as $b
  | ($after[0]) as $a
  | ($b.checks | keys[]) as $k
  | {
      control: $k,
      before: $b.checks[$k],
      after: $a.checks[$k],
      changed: ($b.checks[$k] != $a.checks[$k]),
      sameAsset: ($b.assetUid == $a.assetUid),
      sameBaseline: ($b.benchmarkVersion == $a.benchmarkVersion)
    }
'
```

Expected: three controls move from false → true, `noHostPID` stays true; `sameAsset` and `sameBaseline` are both true.

### 28.3. Risk of Assuming the Same `assetUid`

In Kubernetes, modifying a Deployment's Pod template **typically creates a new Pod with a new Pod UID**. Therefore, pre/post assessments do **not** have to share the same Pod UID. Compare properly at two levels:

- **Controller/workload identity:** service/controller UID/release ID/scope over time.
- **Container instance:** new Pod UID/containerID, observation window, and actual image digest.

`sameAsset` in the offline exercise simply teaches comparing the **same snapshot target**. Production retesting must track the **exact lineage of the replacement workload**, rather than tying results to a deleted old Pod.

### 28.4. A Remediation Succeeds Only When

- The exact finding/control and baseline version are re-checked.
- The fix is deployed through approved GitOps/IaC/change ID.
- Expected effective config is observed on the new workloads.
- The app remains healthy; probes, networking, storage, permissions, and startup tests PASS.
- No extra IAM was opened, auditing was not disabled, and policies were not loosened to bypass errors.
- Old Pods/Jobs/controllers/revisions and active exceptions were reviewed.
- Evidence/timestamps/authorization are recorded and the risk owner signs off.

**PASS:** learners explain why a **static diff is not runtime attestation**, and know how to open a retest ticket for the new Pod.

## 29. Incident Drill A — Running the Wrong CIS Profile on a Managed Cluster

### 29.1. Hypothetical Context

A managed cluster has a cloud-provider-operated control plane and EC2/VM worker nodes using containerd. The assessment team takes a kubeadm/upstream self-managed check suite and runs it on a worker, observing:

- `kube-apiserver` manifest file check: file not found.
- `etcd` process flags check: unreadable.
- Docker daemon socket check: missing.
- Some RBAC/Pod Security API checks PASS.
- Dashboard computes "67% FAIL" and demands Platform enable a privileged DaemonSet mounting the entire host root to read configurations.

### 29.2. Technical Errors

| Observation | Invalid Inference | Verification Path |
|---|---|---|
| No control-plane files on worker | API server is insecurely configured | Select managed product benchmark + provider control evidence |
| Cannot read etcd process flags | Provider left etcd insecure | Determine responsibility, attestation, and exposed KMS/endpoint knobs |
| Docker socket does not exist | Docker Benchmark FAIL | Node uses containerd; Docker daemon recommendations may be N/A |
| RBAC tool PASS | All service identities are least-privilege | Inspect Role/ClusterRole bindings and actual subjects |
| PSA label has `warn=restricted` | Pods are blocked by enforcement | Check `enforce` and effective admission |
| Tool misses SecurityContext of an operator Pod | Pod must be safe | Scope missing/unknown; complete inventory |

### 29.3. Team Runbook

1. **Stop using the report as a compliance verdict** without deleting original audit logs.
2. Identify managed product/mode, node runtime, and active benchmark catalog/release/profile.
3. Produce a `re-scoped assessment`; map every item to customer/inherited/N/A/manual with rationale.
4. For provider-owned controls, obtain docs/attestations sufficient for the objective or report UNKNOWN; do not force host-level access.
5. For customer-owned controls (RBAC, admission/PSA, audit sinks, networking, IAM, PodSpecs), gather actual API/cloud evidence.
6. Never deploy privileged/hostPath Pods to work around permission boundaries without security approval.
7. Retain **both the raw initial report and the correction trail** to explain why the earlier dashboard was wrong.
8. New report includes denominator/scoring method and all manual/unknown/inherited counts.
9. Create customer-actionable remediation backlog and requests to the provider/owning teams.
10. After re-running with the correct benchmark mapping, close each recommendation only when evidence is sufficient.

**Right outcome:** a conclusion stating "profile mismatch corrected; item A N/A, item B INHERITED/needs attestation, item C CUSTOMER FAIL" is far more valuable than a bogus PASS percentage.

## 30. Incident Drill B — Privileged Pod and Overly Broad RBAC in a Production Namespace

### 30.1. Context

A production namespace runs an operator/agent needing node visibility, declaring:

```yaml
# ANTI-PATTERN FOR RECOGNITION ONLY, DO NOT DEPLOY.
apiVersion: v1
kind: Pod
metadata:
  name: privileged-agent-demo
  namespace: app-production
spec:
  serviceAccountName: app-agent
  hostPID: true
  containers:
    - name: agent
      image: registry.example.invalid/agent:example
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-root
          mountPath: /host
  volumes:
    - name: host-root
      hostPath:
        path: /
```

Another RoleBinding may bind a broad ClusterRole to `app-agent`. Scanners flag host access, but the App team says "this is a vendor agent, so auto-exception." Security notices the Pod shares nodes with other workloads.

### 30.2. Questions to Separate

- Is this an official vendor component or a custom Pod impersonating the name?
- Is there signature/SBOM/image provenance evidence for the agent?
- Are `privileged`, `hostPID`, and `hostPath` genuinely needed, or is an unprivileged/sandboxed mode available?
- Which Kubernetes API permissions does the agent need? Is there an appropriately scoped Role/ClusterRole?
- Which DaemonSet/nodes will run the agent, and does blast radius reach other tenants?
- Are there a restricted ServiceAccount, admission exceptions, and maintenance ownership?
- If blocked by policy, can the architecture shift to a node agent or platform-integrated telemetry instead of bypassing controls?
- Which exact finding from the right CIS version/profile applies, and who is the risk owner and expiry?

### 30.3. Decisions Not to Automate Blindly

**Do not immediately delete the Pod/DaemonSet** before the owner/incident commander assesses impacts on logging/networking/storage; equally, do not enable `privileged` for all Pods so the agent runs. If suspicious runtime activity exists, follow the IR runbook for containment, preserve evidence, and coordinate with node Platform.

Controlled remediation path:

1. Collect PodSpec, Role/ClusterRoleBindings, ServiceAccount, node placement, registry image digest, and owner.
2. Compare against threat model and vendor agent capabilities; analyze genuinely required host/API privileges.
3. Find the minimal configuration satisfying functionality; segregate namespaces/node pools/system workloads.
4. Add policy-as-code tests in CI and admission rather than patching live objects to pass scanners.
5. Issue a scoped, time-bound exception for the exact workload/subject if unavoidable and approved.
6. Canary after dropping privileges; verify sensor health and ensure event drops do not rise.
7. Read back new Pods, SA bindings, and host mounts; close the finding with config + compatibility evidence.
8. Check whether an operator reconciles privileged Pods outside GitOps; fix the root cause at the source.

### 30.4. Common Mistake

An unprivileged Pod mounting the Docker/containerd socket can still pose severe host risk. Conversely, checking only the `privileged` flag while ignoring `hostPath`/capabilities/RBAC is flawed. Benchmark mapping requires **multi-layer controls**, not a single boolean.

## 31. Incident Drill C — NetworkPolicy Exists Yet Ingress Remains Open, Audit Logs Missing

### 31.1. Hypothetical Context

- The Kubernetes API has `NetworkPolicy name=default-deny`.
- The lab CNI does not enforce NetworkPolicy (or enforces only partial semantics).
- A service has a public LoadBalancer and misconfigured cloud firewall rules.
- The CIS dashboard reports NetworkPolicy "PASS" because the policy object exists.
- The K8s control-plane Audit log sink stopped delivering after a cloud config change; the dashboard still shows "PASS" because the namespace still has Events.

### 31.2. Discrepancy Analysis

| Item | Declared State | Effective Evidence Needed |
|---|---|---|
| NetworkPolicy object | API returns YAML with `policyTypes` Ingress/Egress | CNI support/config, selector match, and authorized staging traffic tests |
| Public endpoint | Service/Ingress resources and cloud LB settings | Internet exposure, cloud firewall/security group routing, service mesh |
| DNS/eDNS | Policy has Egress deny | DNS resolver behavior, NodeLocal DNS, allow rules |
| Kubernetes Events | Contains `Pulled`/`BackOff` reasons | Does not replace API Audit logs |
| API Audit | Config status enabled | Sink delivery/retention/sample event timestamps |
| Control-plane ownership | Managed provider | Customer audit log knobs + provider assurance |
| Incident visibility | Falco/Tetragon agent has Pods | Runtime sensor coverage/drops; event correlation proof |

Do not open public ports to "test reachability" without authorization; use **approved staging traffic tests** and cloud config/effective firewall evidence. Do not enable `RequestResponse` auditing on all secrets just to force a compliance PASS.

### 31.3. Remediation Path

1. Confirm the network policy requirement for the specific benchmark version, CNI, and scope.
2. Verify policy effectiveness in staging using controlled endpoints and logging without disrupting production traffic.
3. Configure cloud firewalls/ingress via approved Infrastructure-as-Code; review shared responsibility.
4. Restore the audit sink/retention and verify new events arrive in the API Audit channel.
5. Document the log gap as **FORENSIC_VISIBILITY_GAP**; never backfill with synthetic Kubernetes Events.
6. Fix dashboard detectors: API object existence does not prove enforcement.
7. Re-test against the exact policy and asset with evidence/source/timestamp, and update the risk owner.

**Lesson:** config presence is **one fact**, while effective enforcement and log delivery are **distinct validation targets**.

## 32. Governance and RACI: Who Scores, Who Fixes, and Who Grants Exemptions?

### 32.1. Recommended Responsibility Matrix

| Activity | Responsible | Accountable | Consulted |
|---|---|---|---|
| Select CIS Benchmark release/profile | Security/GRC + Platform | Security owner | Cloud/App |
| Inventory Kubernetes/Docker/runtime | Platform/Cloud | Platform owner | App |
| Managed control-plane evidence | Cloud Platform / Provider liaison | Cloud Security | Provider/GRC |
| Node OS/Kubelet/runtime hardening | Node Platform | Platform owner | SRE/Security |
| API RBAC/admission/PSA | Kubernetes Platform/Security | Security owner | App |
| Workload securityContext & templates | App/Release | Service owner | Platform |
| NetworkPolicy/CNI/cloud ingress | Network/Cloud Platform | Network owner | App/Security |
| Audit/Log pipeline/retention | SOC/Platform | Security operations owner | Privacy/Cloud |
| Secrets/KMS/RBAC | IAM/Cloud Security | Data/Security owner | App |
| Container images/signatures/SBOM | App/CI/Registry | Release owner | Security |
| Benchmark tool configuration/mapping | Security Validation/Platform | Security/GRC | Tool vendor |
| Manual/inherited evidence review | Control owner/GRC | Security/GRC | Provider |
| Remediation and retest | Asset owner + independent reviewer | Service/Platform owner | SRE/Security |
| Risk acceptance/exception | Risk owner/GRC | Authorized risk approver | Security/App |
| Incident-level containment | IR/SRE/SOC | Incident commander | All affected owners |

**Kubernetes `ownerReferences` do not identify business owners.** Map controller UIDs/service IDs to the service catalog, on-call rotation, data owner, and environment. If a `team` label is self-declared by a Pod and unprotected, rely on an authoritative governance source instead.

### 32.2. Valid Exemptions Must Be Scoped

```yaml
# Internal record template; NOT a Kubernetes policy resource.
cisControlException:
  exceptionId: CIS-EXC-LAB-001
  benchmarkProduct: "approved-k8s-distribution"
  benchmarkRelease: "exact-document-release"
  profile: "approved-profile"
  recommendationId: "from-approved-benchmark"
  assetScope:
    cluster: "lab-cluster"
    namespace: "security-system"
    controllerUid: "approved-controller-uid"
  finding: "privileged workload needed for supported node operation"
  evidenceRef: "restricted-evidence-reference"
  compensatingControls:
    - "Dedicated node placement"
    - "Tightly scoped ServiceAccount and node access"
    - "Signed agent image and runtime monitoring"
  riskOwner: "platform-security-owner"
  approver: "authorized-risk-approver"
  expiresAt: "2027-01-31"
  reopenIf:
    - "Agent version or image digest changes"
    - "New policy/profile/version available"
    - "Node placement or privileges change"
  exceptionStatus: "APPROVAL_REQUIRED"
```

**This is a synthetic example**; `APPROVAL_REQUIRED` highlights that it is not yet approved. Never apply a cluster-wide exemption for a privileged DaemonSet across all namespaces/node pools. An exception **never turns FAIL into PASS**; it documents time-bound risk handling.

### 32.3. When Must an Exception Be Re-Evaluated?

- CIS document/profile or Kubernetes runtime release changes.
- Vendor releases a less-privileged configuration.
- Service/app/Pod image digest or CI provenance changes.
- RBAC/hostPath/devices/capabilities/RuntimeClass change.
- Cluster transitions to multi-tenant or gains new public exposure.
- A compensating control breaks or ceases to be enforced.
- Incident/reliability outcomes indicate higher risk.
- Expiration is reached or a new audit finding arises.

Expired exceptions must be reopened and resolved—never "permanently ignored" because an owner failed to reply.

## 33. CI/CD and Policy-as-Code for Continuous Configuration Validation

### 33.1. Where Controls Sit

```mermaid
flowchart LR
  S["Git source: Helm/Kustomize/Manifests"] --> R["Render templates"]
  R --> L["Static policy lint + test cases"]
  L --> G["CI gate + exception approval"]
  G --> A["Admission policy and PSA"]
  A --> D["Kubernetes/managed deployment"]
  D --> O["Read-only runtime/config inventory"]
  O --> C["CIS mapping and evidence correlation"]
  C --> F{"Mismatch or drift?"}
  F -- "Yes" --> T["Ticket + owner + deadline"]
  F -- "No" --> P["Verified state for covered controls"]
  T --> S
```

### 33.2. Avoid Automating the Wrong Baseline

- CI sees **workload config intent**, not full kubelet/API server/etcd/provider backend configs.
- Admission validates in-scope API requests; it does not automatically detect cluster control-plane drift or all pre-existing Pods.
- `kube-linter`/`kube-score` or policy checks must not report "CIS Kubernetes PASS" without exact recommendation mappings.
- A policy denying `privileged` is a high-value control, yet does not replace image signing, network enforcement, or Audit.
- Periodic cluster-scanning tools must run with least-privilege RBAC, and host-level agents require thorough security review.
- Test policies with positive/negative cases (valid Pods, privileged, hostPath, init/sidecar, Windows, sandbox) to prevent false positives and blind spots.
- Run workload compatibility tests before enforcing stricter policies; stage `audit/warn → controlled enforce` based on risk.
- Never disable admission/webhooks to bypass CI or arbitrarily alter policy scope in production.
- Dashboards must separate **CIS controls vs. organization-specific controls** so metrics are never conflated.

### 33.3. Verification Table by Stage

| Stage | Evidence | Insufficient to Conclude |
|---|---|---|
| Git PR | Source/owner/review and manifest diff | Runtime has changed |
| CI render | PodSpec template per Helm/Kustomize version | Controller deployed successfully |
| Offline policy tests | Positive/negative scenarios | Current effective Kubernetes admission rules |
| Admission | Request accepted/denied by policy | Existing resources are secure |
| Post-deploy | Pod UID, securityContext, ServiceAccount/RBAC, NetworkPolicy | Host control plane/kubelet/CRI hardening |
| Runtime | ContainerID/imageID, CNI enforcement/agent telemetry | CIS score if benchmark mapping is missing |
| Managed cloud | Provider config/attestation, cloud audit | Automatic PASS for customer-owned RBAC |
| Retest | Same control/profile + new effective evidence | No other vulnerabilities or incident risks remain |

### 33.4. Negative Test Matrix

| Scenario | Expected Validation |
|---|---|
| App Deployment has `privileged: true` | Detect privilege risk; allow only with audited exception |
| Init container adds dangerous Linux capability | Detect **init** as well as regular containers |
| Ephemeral container added via debug | Review API audit and Pod inventory |
| `runAsNonRoot` at Pod level, container unset | Preserve inherited effective semantics |
| `allowPrivilegeEscalation: false` | Preserve false value; no jq null-coalesce loss |
| Linux seccomp unset on Windows Pod | N/A Linux-only check with OS evidence |
| No Docker daemon on containerd node | Do not report Docker Engine FAIL |
| Provider-managed control-plane file unavailable | INHERITED/UNKNOWN with provider evidence request |
| NetworkPolicy exists but CNI does not enforce | Do not mark effective isolation PASS |
| Controller rolled out but old Pods exist | Post-deploy retest PARTIAL |
| Cluster upgrade changes PSS semantics | Revalidate policy version and exemptions |
| RBAC role name looks read-only but rules wildcard | Effective permission review flags gap |

**PASS:** every regression test has an expected result, actual observation, benchmark/policy reference, and owner—not merely "green CI."

## 34. Production Checklist: Select, Assess, Remediate, Report

### 34.1. Benchmark and Scope

- [ ] Confirm product/distribution, runtime/CRI, Kubernetes server version, and node OS.
- [ ] Exact CIS Benchmark release/profile approved and legally accessed.
- [ ] Control/recommendation IDs taken from the **exact document edition**; never copy IDs from blogs or other products.
- [ ] Separate Docker Engine, containerd/CRI-O, Kubernetes host/control-plane, and cloud platform controls.
- [ ] Categorize managed/self-managed, EKS/GKE/AKS/OpenShift/Autopilot/Fargate where applicable.
- [ ] Classify Linux/Windows node pools, architectures, and RuntimeClasses.
- [ ] Provider/customer/shared responsibility matrix has owners and evidence sources.
- [ ] Out-of-scope assets have documented list, rationale, and approval; never silently omitted.
- [ ] Manual/inherited/N/A/unknown items are not counted as PASS.
- [ ] Tool version/config/benchmark mapping supports the real platform/version.
- [ ] Assessment timestamp, benchmark version, and scoring policy recorded.

### 34.2. Kubernetes Identity, API, and Node

- [ ] Effective RBAC privileges reviewed, especially ClusterRoleBindings and wildcards.
- [ ] ServiceAccounts and token automount fit workload function; no credentials baked into images.
- [ ] API authentication/authorization and endpoint exposure assessed by ownership.
- [ ] Kubernetes API Audit config/sink/retention verified directly; not confused with Events.
- [ ] Secrets encryption-at-rest and KMS/provider configuration have sufficient evidence.
- [ ] Kubelet auth/transport/port controls checked with node/provider evidence where applicable.
- [ ] etcd TLS/availability/access responsibilities properly assigned.
- [ ] Host OS/CRI/kubelet patch and support windows inventoried.
- [ ] No privileged hostPath Pods demanded solely to read managed control-plane files.
- [ ] Docker daemon controls applied only to actual Docker Engine assets.
- [ ] Docker socket/TCP exposure permissions and network restrictions verified.

### 34.3. Pod/Workload and Network

- [ ] All regular/init/restartable sidecar/ephemeral containers inspected.
- [ ] `runAsNonRoot`, `allowPrivilegeEscalation`, `privileged`, capabilities, seccomp, and defaults properly evaluated.
- [ ] Container-level overrides and Pod-level inheritance handled accurately; `UNSET` never auto-PASSes.
- [ ] Host namespaces, `hostPath`, `hostPort`, device/runtime socket mounts reviewed/excepted.
- [ ] `readOnlyRootFilesystem` and storage write paths evaluated per distinct policy.
- [ ] PSA `enforce`/`audit`/`warn` labels and profile/version/exemptions distinguished.
- [ ] Admission policies cover controller templates and existing resources where needed.
- [ ] NetworkPolicy selectors/`policyTypes` and CNI enforcement verified.
- [ ] Cloud ingress/firewall/IAM/network egress reviewed alongside NetworkPolicy.
- [ ] Workload images have digests, signature/provenance/SBOM, and scanner status per release policy.
- [ ] Multiarch, Windows/Linux differences, and node sandbox runtimes not evaluated using Linux-only assumptions.

### 34.4. Evidence, Remediation, and Retest

- [ ] Raw evidence includes source, asset UID, UTC collection timestamp, and tool/config version.
- [ ] Expected vs. observed aligns with exact recommendation ID/version/profile.
- [ ] No Secret values, private keys, kubeconfig tokens, or excess PII stored in reports.
- [ ] PASS/FAIL/MANUAL/NOT_APPLICABLE/INHERITED/UNKNOWN/EXCEPTION reported separately.
- [ ] Inherited/provider controls have an evidence source or pending evidence ticket.
- [ ] Findings prioritized by exploitability, privileges, IAM, data exposure, and business risk.
- [ ] Remediation goes through GitOps/IaC/change approval with canary/rollback and testing.
- [ ] Post-change retest covers the same benchmark/control/asset lineage with effective runtime evidence.
- [ ] Service health, ingress/egress/DNS/storage/logging remain intact after hardening.
- [ ] Existing old Pods/Jobs/revisions/operator reconciliation inspected.
- [ ] Exceptions record exact scope/reason/owner/approver/expiry/compensating controls.
- [ ] UNKNOWN/MANUAL items and failed evidence collections have resolution deadlines and owners.
- [ ] Dashboards do not report "cluster-wide PASS %" when profiles mismatch.
- [ ] Re-assessment triggers exist for cluster upgrades, cloud mode changes, new node pools, and benchmark updates.
- [ ] Critical controls are never skipped merely to achieve a high benchmark score.
- [ ] Risks outside the benchmark (CVEs/provenance/runtime detection/incident impact) remain tracked separately.

## 35. Common Misconceptions When Using CIS Benchmarks

The following misconceptions frequently distort compliance scores or widen attack surface during audits:

- **"One CIS Kubernetes Benchmark fits every cluster."** False: product/distribution/version/managed mode/profile determine applicability.
- **"`kube-bench` PASS equals CIS certification."** False: tool coverage does not replace auditing against an approved benchmark.
- **"Missing `kube-apiserver` host file means the control plane FAILS."** May be provider-managed; choose the right benchmark and evidence source.
- **"Provider-managed automatically PASSES."** False: INHERITED still requires assurance or must be marked UNKNOWN.
- **"A containerd-only node needs Docker installed to run the CIS Docker Benchmark."** False: select benchmarks matching the actual runtime.
- **"A read-only mount of the Docker socket cannot alter the host."** False: clients can still invoke mutating daemon APIs.
- **"Configuration benchmarks replace image CVE scanning/SBOMs/signatures."** False: different layers address different risks.
- **"Namespace `warn`/`audit` Restricted equals enforcement."** False: only `enforce` blocks within PSA scope and exemptions.
- **"PSA Restricted means cluster-wide CIS PASS."** False: RBAC, audit, kubelet, etcd, OS, network, and IAM remain.
- **"PSS Restricted always requires `readOnlyRootFilesystem`."** Never assume; check the PSS version and policy source.
- **"`runAsNonRoot` unset definitely runs as root."** Not necessarily: examine Pod-level inheritance, image `USER`/defaulting, and effective state.
- **"`privileged: false` proves non-root."** False: they are two separate attributes.
- **"Safe app container means init/sidecar/debug containers are safe too."** False: they have their own `securityContext` and images.
- **"Omitting `capabilities.add` means all capabilities are dropped."** False: runtimes supply a default set.
- **"RuntimeDefault seccomp is identical on every node."** False: kernel/runtime profiles can differ.
- **"Linux seccomp requirements apply identically to Windows Pods."** False: OS-specific security semantics apply.
- **"Read-only `hostPath` is always safe."** False: host data/socket access still requires review.
- **"The `default` ServiceAccount always has minimal permissions."** False: RBAC bindings may grant broad access.
- **"A Role named `viewer` proves read-only access."** False: check rules/bindings/aggregation and effective permissions.
- **"`kubectl auth can-i --list` evaluates all ServiceAccounts."** False: reflects one identity/context with caveats.
- **"NetworkPolicy exists means the CNI blocks traffic."** False: selectors/effective enforcement can differ.
- **"Applying default-deny in production won't disrupt services."** False: it can block DNS/API/metrics/storage.
- **"Kubernetes Events are API Audit."** False: two sources with different semantics.
- **"Audit sink enabled guarantees no logs are lost."** False: check delivery/retention/drops and access controls.
- **"Secret YAML base64 means encrypted at rest."** False: base64 is only encoding.
- **"In managed cloud, customers don't need to check RBAC."** False: customers typically manage Kubernetes API permissions/workloads.
- **"N/A and UNKNOWN are the same."** False: N/A has proof of inapplicability; UNKNOWN lacks data.
- **"Manual review items can be omitted from reports."** False: they require a reviewer/evidence and outcome.
- **"An exception equals PASS."** False: it is time-bound/scoped risk acceptance without fixing the underlying configuration.
- **"100% automated PASS means the cluster is completely secure."** False: manual/unknown/coverage gaps and out-of-benchmark risks remain.
- **"Fixing the Deployment template is enough; no need to retest Pods."** False: old Pods/Jobs/operators/canaries may persist.
- **"Scores across different benchmark profiles/versions can be compared directly."** False: denominators and rule semantics can differ.
- **"A privileged DaemonSet is the only way to collect CIS evidence."** False: consider provider assurance, API/host alternatives, and approvals.

## 36. Self-Check Questions and Answers

1. **What is a CIS Benchmark used for?** Checking configurations against recommendations for an exact product/version/profile.
2. **Why select the benchmark before scanning?** Cluster types, managed services, and runtimes have different control scopes.
3. **Does a benchmark replace image CVE scanners?** No; CVEs/SBOMs/provenance are complementary controls.
4. **Does `kube-bench` issue CIS certification?** No; it executes mapped automated checks.
5. **Does the Docker Benchmark apply to a containerd-only node?** Docker-daemon-specific controls may be N/A when Docker is absent.
6. **Is being unable to inspect control-plane hosts automatically a FAIL?** Not necessarily; check provider ownership and applicable evidence.
7. **How does INHERITED differ from PASS?** INHERITED assigns responsibility, and still requires evidence/assurance.
8. **How does UNKNOWN differ from NOT_APPLICABLE?** UNKNOWN lacks evidence; N/A is proven inapplicable.
9. **Do manual items require evidence?** Yes; they must be reviewed and documented with an outcome.
10. **Where must benchmark IDs/versions be recorded?** In findings, evidence mappings, tool configs, and reports.
11. **Can you reuse IDs from another release?** Not without verifying official mappings.
12. **What modes does PSA support?** `enforce`, `audit`, and `warn`.
13. **Which mode blocks workloads?** `enforce`, per PSS version and exemptions.
14. **Does PSS Restricted replace a CIS Benchmark?** No; it is only one Pod security layer.
15. **Does a namespace with `warn=restricted` block Pods?** Not via `warn`.
16. **Where can `runAsNonRoot` be set?** Pod-level and container-level `securityContext`.
17. **Does `privileged: false` prove non-root?** No; they are separate fields.
18. **What does `allowPrivilegeEscalation: false` control?** Restricts a Linux privilege escalation path when semantics apply.
19. **What does `capabilities.drop: ALL` mean?** Requests dropping Linux capabilities; runtime/functional exceptions must be checked.
20. **Why isn't an unset `securityContext` always a FAIL?** Depends on defaults/inheritance and exact requirements.
21. **What must be checked in multi-container Pods?** Regular, init, sidecar, and ephemeral containers when present.
22. **Can kubelet config be inferred from PodSpec?** No; node/provider evidence is required.
23. **Is Kubernetes Secret base64 encryption at rest?** No.
24. **Are Kubernetes Events the same as API Audit?** No, different sources and semantics.
25. **Does an existing NetworkPolicy mean it is enforced?** No; CNI/selector/traffic evidence is required.
26. **Is a read-only Docker socket mount safe enough?** No, the daemon API can grant host-level privileges.
27. **Does `kubectl auth can-i` evaluate all users?** No; it checks the current context/identity or an authorized test.
28. **Why are namespaced RoleBindings insufficient?** ClusterRoleBindings and aggregated roles also grant permissions.
29. **Can scores from benchmarks with different profiles be compared directly?** Not without common mapping and scoring rules.
30. **Can manual/unknown items be hidden from reports?** No, they are findings requiring owner/coverage review.
31. **Does an exception turn FAIL into PASS?** No; it is scoped, time-bound risk acceptance.
32. **What must be checked after fixing a Pod `securityContext`?** Effective Pods, functionality, policies, init/sidecars, and rollout.
33. **Why inspect old ReplicaSets/CronJobs?** They may still be running or recreating old configurations.
34. **Which evidence must never be shared broadly?** Secrets, tokens, raw kubeconfigs, sensitive audit payloads, private keys.
35. **What if a tool does not support a managed service?** Pick a matching profile, request provider evidence, and document gaps.
36. **What is the ultimate goal of an evidence-backed CIS assessment?** Proving *which control*, *which asset*, *which benchmark version*, *when*, *what observed state*, and *which owner*.

### 36.1. Three Critical-Thinking Extensions

**Question A:** a GKE Autopilot namespace has `enforce=restricted`, yet a ServiceAccount holds a wildcard ClusterRoleBinding. Can you report "PASS all CIS Kubernetes"? **No.** PSA is the Pod admission layer; RBAC is an independent authorization layer, and Autopilot/provider controls must be assessed separately.

**Question B:** `kube-bench` emits `WARN` for managed etcd, and a reviewer marks NOT_APPLICABLE to lower the failure count. Is that justified? **Not without basis.** Determine control ownership, benchmark conditions, provider assurance, and assign INHERITED/UNKNOWN as appropriate; N/A applies only when proven inapplicable.

**Question C:** a Deployment updated `privileged: false` and the app returns 200 OK, yet an init container remains privileged and a CronJob still uses the old image. Is remediation complete? **No.** Retesting must cover all containers/controllers in scope, effective runtime evidence, and any exceptions.

## 37. References and Cross-Check Sources

> **Usage note:** The links below are methodological references. Production audits must use the **exact CIS Benchmark copy approved by your organization**; versions, recommendation IDs, profiles, and audit steps can change. Never mark CIS PASS merely because a website explains a security feature.

### 37.1. Official CIS

- [Center for Internet Security — CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) — Benchmark catalog and access details.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes) — Starting point for Kubernetes benchmarks.
- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker) — Starting point for Docker benchmarks.
- [CIS WorkBench](https://workbench.cisecurity.org/) — Accessing/contributing benchmarks per account/permissions.
- [CIS Controls](https://www.cisecurity.org/controls) — Organization-level security safeguards, **distinct** from product-specific CIS Benchmarks.

This lesson **does not quote detailed recommendation IDs/commands** or invent fake versions as official. To map real controls, assessors must consult the document for the exact release and cite the source reference.

### 37.2. Kubernetes and Pod Security

- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged/Baseline/Restricted by OS/version.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/audit/warn, namespace policy/exemptions.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Pod/container security fields.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, bindings, and authorization.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Selectors, ingress/egress, and CNI.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — Audit policies/logs and sensitive data.
- [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — Encryption providers and KMS.
- [Kubernetes — Kubelet Configuration](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-config-file/) — Node Kubelet config.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — Kubelet/CRI integration.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identities.

### 37.3. Supporting Tools (Not Equivalent to Certification)

- [Aqua Security kube-bench](https://github.com/aquasecurity/kube-bench) — Tool version, supported configs/benchmark mapping.
- [Kubescape](https://github.com/kubescape/kubescape) — Kubernetes posture assessment.
- [KubeLinter](https://github.com/stackrox/kube-linter) — Manifest linting.
- [Kube-score](https://github.com/zegl/kube-score) — Workload checks.
- [Kyverno](https://kyverno.io/docs/) — Policy-as-code.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/) — Admission constraints.
- [Trivy Misconfiguration](https://trivy.dev/latest/docs/scanner/misconfiguration/) — Config scanning within defined scope.

### 37.4. Docker and Managed Kubernetes

- [Docker Engine Security](https://docs.docker.com/engine/security/) — Daemon/socket isolation/security model.
- [Docker Rootless Mode](https://docs.docker.com/engine/security/rootless/) — Rootless model/caveats.
- [AWS EKS Security Best Practices](https://aws.github.io/aws-eks-best-practices/security/docs/) — EKS shared responsibility.
- [Google Kubernetes Engine Security](https://cloud.google.com/kubernetes-engine/docs/concepts/security-overview) — GKE concepts.
- [Azure Kubernetes Service Security](https://learn.microsoft.com/en-us/azure/aks/concepts-security) — AKS security concepts.
- [Red Hat OpenShift Documentation](https://docs.redhat.com/en/documentation/openshift_container_platform/) — SCC/security per release.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth.

**Do not treat a provider overview as proof that all controls PASS.** Verify features/settings/effective state per account/cluster/node pool/timestamp.

## 38. Capstone Exercise — CIS Assessment for a Mixed Cluster

### 38.1. Scenario

An organization operates cluster `prod-managed-a` with a provider-managed control plane, two Linux/containerd node pools, and one Windows node pool. Namespace `payments` runs a public Deployment and a data-processing CronJob; namespace `platform-observability` runs a DaemonSet. One Pod was created outside GitOps using ServiceAccount `default`. Audit sink delivery has not been verified since a cloud config change. A monitoring agent's `hostPath` exception is about to expire.

Learners have **read access only in the lab namespace**, with no SSH/control-plane host access or cloud admin privileges. Unretrievable data must be recorded as `UNKNOWN/PROVIDER_EVIDENCE_PENDING`.

### 38.2. Controls to Classify

| Area | Question | Evidence Source |
|---|---|---|
| Product/benchmark scope | Right managed cluster release/profile selected? | CIS catalog + inventory |
| Node runtime | Docker or containerd/CRI-O? | NodeInfo + Platform |
| OS-specific | Linux vs. Windows applicability? | Node OS and benchmark |
| API RBAC | Any overly broad bindings? | RBAC rules/bindings |
| PSA/admission | Namespace enforce, audit, or warn? | Labels/policy config |
| Workload privileges | privileged/hostPath/hostPID? | PodSpec of all containers |
| ServiceAccount | Token mount/API permissions? | Pod/SA/RBAC |
| Network isolation | Does CNI enforce NetworkPolicy? | Policy API + staging tests |
| Secrets at rest | KMS/encryption? | Provider/cloud config |
| Kubelet/control plane | Customer or provider owner? | Responsibility/attestation |
| API Audit | Sink delivery/retention? | Audit config + safe sample |
| Deployment history | Old Pods/Jobs/operator reconciliation? | Controllers/Pod UIDs |
| Exception | Is the hostPath exception still valid? | Risk ticket/expiry |
| Ownership | Which team fixes configurations? | Service catalog/RACI |

### 38.3. Submission Template

```text
Asset / cluster identity / environment / UTC: ...
Benchmark product/release/profile/official recommendation ID: ...
Control objective and applicability rationale: ...
Configured by: Customer / Provider / Shared / Unknown
Observed state and secure evidence reference: ...
Expected condition from approved benchmark: ...
Source/tool/version/permission boundary: ...
Status: PASS / FAIL / MANUAL / N/A / INHERITED / UNKNOWN / CONFLICT
Confidence, gaps and next evidence: ...
Service/Platform owner: ...
Risk priority and change plan: ...
Retest method + accepted functional/security outcome: ...
Exception ID, approval and expiry if any: ...
```

If learners **do not have access to the licensed CIS document**, record `MAPPING_PENDING`; never invent recommendation numbers. This exercise assesses reasoning ability, **not CIS certification for a live cluster**.

### 38.4. Mandatory Arguments

- Containerd-only does not FAIL Docker daemon items.
- Managed control-plane does not auto-PASS/FAIL when evidence is missing.
- Windows nodes must not be scored on Linux seccomp like Linux nodes.
- `warn/audit=restricted` is not enforcement.
- `hostPath` exceptions require exact workload/scope/approval/expiry.
- The `default` ServiceAccount does not automatically equal least privilege.
- NetworkPolicy existence does not confirm CNI enforcement.
- Kubernetes Events do not replace Kubernetes API Audit.
- After modifying a Deployment, check new Pods/old ReplicaSets/CronJobs.
- Never include raw Secrets/tokens/keys in reports.

## 39. Rubric and Acceptance Criteria

| Competency | Suggested Weight | Passing Criteria |
|---|---:|---|
| Benchmark/platform/version selection | 20% | Matches product, distribution, runtime, and managed mode |
| Applicability/responsibility | 15% | N/A/INHERITED/UNKNOWN backed by rationale/evidence |
| Technical configuration review | 20% | RBAC, PSS, PodSpec, network, node/cloud scoped accurately |
| Evidence traceability | 15% | Raw source/asset UID/benchmark ID/UTC/tool version |
| Risk-prioritized remediation | 10% | Owner/change plan/canary/rollback/exception |
| Retest/functional validation | 10% | Effective state readback, health, old workloads |
| Transparent and secure reporting | 10% | Never hides manual/unknown or leaks secrets |

Weights are a **lesson rubric only**, not a CIS scoring method. Learners pass when another reviewer can reconstruct the **benchmark version, asset, observed/expected, timestamp, and evidence** behind every conclusion.

### 39.1. Minimum Handoff Evidence

```text
ASSESSMENT_ID: ...
Environment / cluster identity / time UTC: ...
Platform/managed mode/CRI/node OS: ...
Approved CIS Benchmark release/profile: ...
Exact recommendation ID and applicability: ...
Asset namespace/UID/controller/node pool: ...
Observed configuration and restricted evidence reference: ...
Expected condition from approved document: ...
Assessment tool/version/permissions: ...
Status: PASS / FAIL / MANUAL / N/A / INHERITED / UNKNOWN / CONFLICT
Risk tier/priority and confidence: ...
Platform/service owner: ...
Remediation change ID and approval: ...
Compatibility tests, rollback and runtime validation: ...
Exception and expiry if relevant: ...
Missing evidence and next action/deadline: ...
Reviewer and decision date: ...
```

Never report "cluster-wide CIS-compliant" when parts of the control plane, Windows nodes, or managed instances remain unassessed. **Academic completion** differs from **organizationally approved production audit**.

## 40. Conclusion: Proper CIS Validation Is Platform-Specific, Evidence-Backed Verification

A container/Kubernetes configuration assessment program must get three decisions right:

1. **Right reference standard:** CIS Benchmark/product/version/profile matching Docker Engine, Kubernetes distribution, host OS, CRI, and cloud managed responsibilities.
2. **Right evidence:** raw state and effectiveness of RBAC, admission/Pod Security, kubelet/CRI, host/node, NetworkPolicy/CNI, API Audit, Secrets/KMS, and cloud settings; UNKNOWN, MANUAL, and INHERITED are never converted to PASS.
3. **Right remediation:** findings have owners/risk ratings, changes go through IaC/GitOps with tests/canary/rollback, retests follow exact asset lineage, and exceptions/coverage gaps remain transparent.

**Core message:** *Right benchmark → right asset → applicable controls → right measurement source → accurate verdict → accountable owner → remediate and re-verify.* Combined with image scanning/SBOMs/signatures, secrets/IAM, Pod policies, runtime monitoring, and incident response in **DEVSECOPS_CONTAINER_SECURITY**, CIS alignment becomes a continuous, auditable security process—not just a compliance percentage.
