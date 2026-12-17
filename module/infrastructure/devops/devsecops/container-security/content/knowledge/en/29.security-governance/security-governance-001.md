# Establishing Minimum Baselines by Container Type and Environment

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — container security from image design, build/registry/SBOM, and vulnerability scanning to Linux privilege limits, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Security Governance.  
> **Objective:** Build an **explainable, enforceable, verifiable, and trackable security baseline** for different container types across development, test, staging, and production environments, rather than applying a single ill-fitting set of security flags to every workload.  
> **Safety conventions:** Registry name `registry.example.invalid`, namespace `baseline-lab`, image digests `sha256:<valid-64-hex>`, ratios/SLOs, and policy names in this lesson are illustrative data. State-modifying commands are for authorized sandboxes only; never widen RBAC, grant `privileged`, mount host sockets, edit production, or disable admission to pass a lab. Read-only commands also require selecting the right Kubernetes context.

## 1. Why Do We Need Minimum Baselines by Container Type and Environment?

An organization simultaneously deploys many workloads: user-facing APIs, batch ETL jobs, CI builders, sidecars, telemetry DaemonSets, database StatefulSets, and GPU inference workers. Applying the exact same Pod template to all of them usually produces two opposite failures:

- **Too permissive:** ordinary applications run as root by default, retain full Linux capabilities, auto-mount ServiceAccount tokens, allow unrestricted network egress, and use mutable image tags.
- **Too rigid without classification:** forcing a node security sensor that needs host-specific access to run like a Restricted application Pod; operations teams may end up creating broad exceptions or turning off policies, increasing overall risk.

A sound minimum baseline must answer **who/what the target is, where it runs, who threatens it, which controls are mandatory, what counts as passing evidence, and how exceptions are handled**.

### 1.1. Common Pitfalls

One team writes a policy stating "every container must be non-root," without knowing whether an init container needs to adjust volume permissions; another team labels an entire application namespace as PSS `privileged` because a host-management agent shares the namespace. Both lack **boundaries by workload type and trust tier**.

### 1.2. Governance Objectives

- Maintain an immutable minimum baseline for the majority of application containers.
- Maintain separate profiles by workload type and environment, ordered by risk.
- Define conditions for `MUST`, `SHOULD`, `CONDITIONAL`, and `EXCEPTION`.
- Automate checks at source, CI, admission, and runtime.
- Separate **preventive** requirements from **detective and responsive** requirements.
- Never treat a 100% "Pod Ready" dashboard as 100% security.
- Tie every control to an owner, verification method, and evidence.
- Maintain a time-bound change/exception workflow with no wildcard bypasses.
- Trigger reviews when Kubernetes, kernel, baseline images, or threat models change.
- Enable rapid development without implicitly granting host-level privileges.

## 2. Deliverables: A Minimum Baseline Is a System, Not Just a YAML File

A complete baseline has at least six components:

| Component | Deliverable | Consumer |
|---|---|---|
| **Workload classification** | Workload type, trust tier, data sensitivity, environment | App owner, platform, security |
| **Control table** | ID, applicability conditions, requirement level, pass criteria | Dev, reviewer, auditor |
| **Reference implementations** | Dockerfiles, Pod/Namespace manifests, CI security gates | Dev, platform |
| **Policy enforcement** | CI, admission, RBAC, NetworkPolicy, registry, runtime | Platform/security |
| **Verification evidence** | Manifest tests, scanner/SBOM, effective Pod state, runtime signals | SOC/SRE/compliance |
| **Exception lifecycle** | Owner, reason, scoped deviation, expiry, mitigation, review | Risk owner, incident commander |

### 2.1. "Minimum Baseline" Does Not Mean Low Standard

A workload holding payment data may require stricter workload identity authentication, egress allowlists, and tighter auditing than the application baseline. The baseline is a **floor**, not a ceiling; risk-specific requirements inherit on top of it.

### 2.2. Valid States

- `COMPLIANT`: verification evidence satisfies the approved profile/version.
- `NON_COMPLIANT`: evidence of a violation exists.
- `EXCEPTION_ACCEPTED`: violation exists, but an approved exception is active within scope/time.
- `NOT_TESTED`: tests have not been executed.
- `UNKNOWN`: telemetry/configuration or artifact identity cannot be verified.
- `NOT_APPLICABLE`: conditional control does not apply, with justification and reviewer.

**Never count `UNKNOWN` or `EXCEPTION_ACCEPTED` as `COMPLIANT`.**

## 3. Layering Concept: Universal Baseline, Workload Profile, Environment Overlay

```mermaid
flowchart TD
    U["Universal controls: identity, image, least privilege, evidence"]
    T["Workload profile: API, batch, stateful, CI, agent, GPU, Windows"]
    E["Environment overlay: dev, test, staging, production"]
    R["Risk overlay: internet-facing, secrets, tenant isolation, compliance"]
    X["Approved narrow exception, owner and expiry"]
    P["Rendered requirements: CI, admission, runtime tests"]
    U --> T --> E --> R --> P
    X --> P
```

### 3.1. A Policy Should Not Be Selected by Namespace Name Alone

`namespace: production` can contain both low-risk and high-risk Pods; `staging` might hold production-like data or public endpoints. Environment is one signal, not a substitute for data classification, blast radius, and workload behavior.

### 3.2. Example

A stateless API in prod: universal baseline + `web-api` profile + `prod` overlay + `internet-facing` overlay. A node security DaemonSet in prod: universal supply-chain/observability controls + `privileged-platform-agent` profile + `prod` overlay; it has a narrow permission exception but is not "exempt from all security."

### 3.3. Precedence

If an upper-layer control is stronger than a lower-layer one, enforce the stronger requirement. When conflicts occur (e.g., Restricted PSS vs. a sensor needing `hostPID`), **do not silently delete the control**: separate workloads/namespaces and open an exception strictly for the approved class while keeping compensating controls.

## 4. Minimum Classification Attributes

An inventory record should include:

```yaml
# Illustrative DATA RECORD; not a Kubernetes resource.
workload_id: ORDERS-API-PROD
owner_team: orders-team
criticality: high
environment: production
workload_type: stateless-api
runtime_os: linux
cluster_trust_tier: application
internet_exposure: true
data_classification: confidential
needs_kubernetes_api: false
needs_persistent_storage: false
needs_host_access: false
needs_gpu: false
uses_service_mesh: true
image_policy: signed-and-digest-pinned
baseline_profile: app-restricted-v1
risk_overlays:
  - public-ingress
  - confidential-data
exception_ids: []
last_reviewed_at: "2026-12-14T00:00:00Z"
```

### 4.1. Do Not Use Labels as Independent Evidence

Labels like `security-tier=high` can be self-entered by an app team; a governance system needs a trusted source/approval to prevent workloads from declaring themselves "low-risk" to skip controls. Policy mappings must be approved and reconciled against inventory/owners.

### 4.2. Separate OS and Runtime

Linux-only controls such as Linux capabilities, seccomp, and Linux user/group do not share identical semantics on Windows containers. Sandbox runtimes (Kata/gVisor-like), managed/virtual nodes, and GPU pools also differ in instrumentation capabilities; baselines must be conditional rather than marking `FAIL` for a non-existent platform control and turning off the entire test suite.

### 4.3. Unknown Does Not Mean Low

If a workload lacks a known owner, image digest, node platform, or data classification, default to a review/containment policy—**never auto-assign a low-risk profile**.

## 5. Standard Roles and Ownership

| Role | Minimum Responsibilities |
|---|---|
| Security governance | Issue controls, exception rules, metrics, and review cadence |
| Platform engineering | Reference manifests, cluster policies, namespace tiers, inventory |
| DevSecOps/build platform | Trusted builders, SBOM, scanners, provenance, registry policies |
| Application owner | Accurate workload classification, patching, functional tests, remediation |
| SRE | Availability, rollout/rollback, capacity, live state verification |
| IAM/data owner | Workload identity, secret scoping, retention, and data boundaries |
| SOC/incident response | Runtime detections, investigation, and containment runbooks |
| Risk approver | Conditionally accept residual risk with scope and expiry |
| Auditor/QA | Independently verify evidence without modifying others' source-of-truth |

### 5.1. Workload Creators Should Not Self-Approve Their Exceptions

An exception for `privileged: true`, an unsigned registry image, or `hostPath` must pass an authorized reviewer other than the change author, based on severity. Avoid "self-attested compliance" with no technical verification.

### 5.2. Baseline-as-Code

Define controls/versions in protected source control with peer review, test fixtures, changelogs, rollout/rollback plans, and release approvals. Do not merely maintain a checklist in a spreadsheet disconnected from real manifests/policies.

### 5.3. Checking Policy Conflicts

Security owners must know which rules apply to which workloads, who has authority to modify policies, and which reviewer handles false positives. If two admission policies conflict, test actual behavior rather than hoping admission ordering resolves the issue.

## 6. Workload Classification: Do Not Mix Privileged Agents with Applications

| Workload Type | Examples | Characteristics | Default Profile |
|---|---|---|---|
| **Stateless API/web** | HTTP service, gateway app | Receives traffic and requests data | `app-restricted` |
| **Worker/batch** | Job, CronJob, ETL | Short/long-lived, may write files | `batch-restricted` |
| **Stateful application** | Database, queue | PVC, stable identity, data durability | `stateful-hardened` |
| **Init container** | Set up files/config | Runs before app, shares volumes | `init-limited` |
| **Sidecar/proxy** | Service mesh, exporter | Cross-container network/identity | `sidecar-verified` |
| **Build/CI container** | BuildKit/job runner | Runs untrusted scripts/deps | `isolated-build` |
| **Node security/observability agent** | eBPF sensor/collector | May require host access | `platform-agent-exception` |
| **CNI/CSI/device plugin** | Networking/storage/GPU | High host capability, availability critical | `node-system-agent` |
| **GPU/ML workload** | Inference/training | Device access, model/data artifacts | `accelerator-workload` |
| **Windows container** | Windows app | OS-specific isolation/identity | `windows-platform` |
| **Sandboxed tenant workload** | Kata/gVisor-like | Special sandbox/runtime boundary | `untrusted-sandbox` |

### 6.1. Classify by Purpose, Not by Image Name

An image running as an app may be reused in CI or debugging, yet its trust profile differs. Never let the same image identity automatically grant privileged mode or cluster API permissions.

### 6.2. Sidecars Can Carry Risks Equal to the App

A mesh sidecar can access Pod traffic/identity; a log collector sidecar can read logs containing PII. Do not ignore sidecars as "platform auto-injected"; still verify source, privileges, token mounts, and version.

### 6.3. Short-Lived Init Containers Are Not Low-Risk

An init container can create files or read secrets before the app starts; it still runs inside the Pod security boundary and can leave changes on shared volumes. Apply appropriate UID/capability limits, image trust, volume permissions, and auditing.

## 7. Environment Matrix: Dev, Test, Staging, Production

| Aspect | Personal/Isolated Dev | Test/CI | Staging | Production |
|---|---|---|---|---|
| Image trust | Approved registry; local experiments in dedicated sandbox | Scan/SBOM for candidates | Signed candidate, digest pin | Signed approved digest + provenance |
| Container privileges | App non-root, no privileged by default | Strict isolation of untrusted code | Production-equivalent PSS | Restricted apps + narrow exceptions |
| Secrets | Fake/test credentials, short-lived | CI secret brokering, no prod secrets | Non-prod secrets, prod-like mechanism | Scoped workload identity, rotation/audit |
| Network | Default limited egress per tier | Isolated test networks | Production-representative policy | Explicit ingress/egress policy, segmentation |
| Data | Synthetic/sanitized | Synthetic | Sanitized; prod-like only via approval | Classified production data controls |
| Admission | Warn/audit with enforce floor | Fail tests on violations | Enforce prod gates before promotion | Enforce + runtime drift monitoring |
| Runtime monitoring | Basic sensor health | Test capture, fixtures | End-to-end canaries | Continuous coverage/alerting/on-call |
| Vulnerability handling | Remediate before promotion | CI gate on rules | No unreviewed critical findings | Deadline/exception per risk |
| Change approval | Scope-appropriate peer review | Protected pipeline | Release candidate approval | Separation of duties/emergency path |
| Evidence retention | Lightweight, no sensitive logs | Traceable CI artifacts | Release evidence | Compliance/incident policy |

### 7.1. Do Not Degrade Dev to "Everything Runs as Root"

If a dev cluster connects internally or shares a registry, an untrusted privileged container can still compromise the host. Experimental privileged local builds must have an **isolated lab owner** and scoped permissions; never make that the default for all dev workloads.

### 7.2. Staging Must Resemble Production Closely Enough

If staging permits root or anonymous registries while prod blocks them, deployment testing gives false confidence. For critical apps, align `securityContext`, PSS, image admission, NetworkPolicy, secret interfaces, node architecture, and resource quotas. Never use production credentials to achieve parity.

### 7.3. Prod Has Multiple Tiers

Low-data prod batch jobs and public prod payment APIs do not carry the same risk. `prod` is the minimum overlay; internet-facing/confidential/regulated/tenant-shared overlays add requirements per threat model.

## 8. Universal Baseline: Controls for Every Container Image

Principles that almost always apply, even for workloads requiring privileged exceptions:

| Control ID | Requirement | Evidence |
|---|---|---|
| U-01 | Clear owner and environment/trust tier | Inventory + approved metadata |
| U-02 | Image from approved registry/source | Admission/release metadata |
| U-03 | Exact digest recorded for production release | Rendered manifest + registry subject |
| U-04 | Final artifact scan + vulnerability triage | Scanner report, DB timestamp |
| U-05 | SBOM bound to output digest, with coverage review | SBOM, subject digest |
| U-06 | Trusted build provenance/signature per tier | Verification result, CI identity |
| U-07 | No live secrets embedded in image/layers/logs | Secret scans, Dockerfile tests |
| U-08 | ServiceAccount/RBAC scoped to minimum need | Policy/role review |
| U-09 | No default host access, privileged, or host namespaces | PodSpec + exceptions |
| U-10 | Resource/capacity ownership and health policy | PodSpec, workload measurements |
| U-11 | Logs/metrics do not exceed data policy | Redaction/evidence review |
| U-12 | Patch/incident/rollback owner and lifecycle | Runbook, SLA, recent drill |

### 8.1. Universal Does Not Mean Identical Pod Flags

`runAsNonRoot`, `seccompProfile`, `readOnlyRootFilesystem`, and `capabilities.drop` are great defaults for Linux application containers; however, Windows semantics, host sensors, and some databases have practical constraints. Baselines allow exceptions only when risk review approves and compensating controls exist—never drop everything.

### 8.2. Keep Control IDs Immutable Across Versions

For example, `U-09-v1` can be upgraded to `U-09-v2` after a Kubernetes change. Preserve IDs/definitions/versions so reports remain comparable over time without shifting what "compliant" means.

## 9. Linux Application Baseline: Reducing Process and Filesystem Privileges

### 9.1. Target SecurityContext

- `runAsNonRoot: true` and a non-privileged numeric UID matching the image.
- `allowPrivilegeEscalation: false`.
- `capabilities.drop: ["ALL"]`, adding only minimal capabilities via exception.
- `seccompProfile.type: RuntimeDefault` or an approved profile.
- `privileged: false`, no `hostPID`/`hostIPC`/`hostNetwork` for default apps.
- `readOnlyRootFilesystem: true` when supported by the app, using bounded `emptyDir` for writable paths.
- No `hostPath` mounts; use approved PVCs/CSIs when needed.
- Restrict `procMount`, unsafe sysctls, and device access.
- Disable automatic Kubernetes ServiceAccount token mounting when API access is unnecessary.
- Protect namespaces/ServiceAccounts with RBAC, NetworkPolicy, and admission controls.

### 9.2. Read-Only Root Filesystem Is Not a Default PSS Restricted Condition

Pod Security Standards (PSS) Restricted does not cover every hardening item an organization wants. For instance, `readOnlyRootFilesystem` is an **organizational supplementary baseline** enforceable via other policies; do not claim it is a mandatory PSS Restricted requirement.

### 9.3. Non-Root and Linux Groups

An application writing to a PVC may need `fsGroup`/a volume permission strategy. Never turn an init container into root/privileged to run `chmod -R 777`. Test UID/GID, Kubernetes volume ownership semantics, CSI driver support, and cross-pod access against data policy.

### 9.4. "No Escalation" Does Not Neutralize Every Attack Path

`allowPrivilegeEscalation: false` restricts specific exec privilege-elevation paths; it does not replace code patching, app sandboxing, kernel security, or token scoping. Multiple layers of defense in depth are required.

## 10. Reference Manifest: Least-Privilege Linux API

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: baseline-web
  namespace: baseline-lab
  labels:
    app: baseline-web
    security.example.invalid/profile: app-restricted-v1
spec:
  replicas: 2
  selector:
    matchLabels:
      app: baseline-web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: baseline-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/app/web@sha256:<approved-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 256Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            failureThreshold: 20
            periodSeconds: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 15
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

**This is a training template, not deployable as-is:** registry `example.invalid`, `<approved-digest>`, endpoints, and namespace must be replaced with real lab artifacts/settings. Some apps require writable caches, CA bundles, or specific file ownership; test startup in staging rather than stripping hardening just to make the app run.

### 10.1. Evaluation Expectations

Includes image digest, non-root, no escalation, dropped capabilities, seccomp, read-only root, bounded temporary volume, resource budget, and probes. `automountServiceAccountToken: false` is appropriate because the app does not call the Kubernetes API. Additional policies must verify egress, registry trust, and log privacy.

### 10.2. Do Not Confuse Baseline with "Already Secure"

A tight PodSpec is insufficient if the image has CVEs, the binary downloads code from the Internet at startup, the ServiceAccount identity leaks, or egress is unrestricted. Inspect the full supply chain and runtime evidence.
## 11. Pod Security Standards: Privileged, Baseline, Restricted, and PSA

Kubernetes **Pod Security Standards (PSS)** define three profiles to restrict risky Pod configurations, while **Pod Security Admission (PSA)** is a built-in admission controller applying profiles at the namespace level in `enforce`/`warn`/`audit` modes. They are neither image CVE scanners nor network firewalls.

| PSS Level | Application Mindset | Appropriate Workloads in Principle |
|---|---|---|
| `Privileged` | Virtually no restrictions under PSS | Only tightly governed system namespaces if needed |
| `Baseline` | Blocks known high-risk privileged settings, broad compatibility | Transitional workloads and teams not yet at Restricted |
| `Restricted` | Stronger hardening aligned with modern Pod practices | Standard Linux application Pods, when compatible |

### 11.1. Distinguishing `Restricted` from Comprehensive Hardening

A Pod passing PSS Restricted can still pull an unsigned image, carry critical CVEs, hold an overly broad ServiceAccount, or have unrestricted egress. PSS covers only fields within the standard; combine it with supply-chain, RBAC, NetworkPolicy, secret controls, runtime monitoring, and patch lifecycles.

### 11.2. Key Linux Points in Restricted

Under the cluster's active PSS version, key controls typically forbid privilege escalation, drop all capabilities with narrow allowance to add `NET_BIND_SERVICE`, require seccomp `RuntimeDefault`/`Localhost`, enforce non-root, and restrict host namespaces/`hostPath` and volume types. **Check documentation for your exact Kubernetes version and OS** as detailed conditions vary by release/Windows applicability.

### 11.3. Admission by Namespace, Not by Pod Label

PSA uses namespace labels to determine policy; a Pod carrying `profile=restricted` does not become Restricted if its namespace does not enforce it. Organizations can add Kyverno/Gatekeeper/ValidatingAdmissionPolicy or custom checks to enforce controls per workload, but must distinguish those from native PSA.

### 11.4. Exemptions

Admission configurations can exempt specific users, namespaces, or `RuntimeClass`es depending on setup, yet broad exemptions require platform ownership and auditing. **Never** switch an entire application namespace to PSS Privileged for the convenience of one host-level agent.

## 12. Namespace Baseline: Enforce/Warn/Audit and Version Pinning

### 12.1. Sample Namespace for Compatible Applications

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: baseline-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.32
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.32
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.32
```

**Version `v1.32` is illustrative only**; select an actual supported Kubernetes version matching your upgrade policy. Never apply this manifest to an existing production namespace without checking its impact on new Pods, Deployments, DaemonSets, and operators.

### 12.2. How Do Enforce, Warn, and Audit Differ?

- **Enforce:** rejects API requests creating/updating Pods that violate the standard's scope, per admission semantics.
- **Warn:** returns warnings to the client on relevant requests; users can ignore warnings without enforce.
- **Audit:** records violation info in audit annotations/logs when audit logging is configured; it does not itself act as a SIEM store.
- **Version pin:** stabilizes semantics across Kubernetes upgrade cycles, though pins should be reviewed and upgraded after compatibility testing.

### 12.3. From Audit to Enforce

1. Inventory workloads, namespace trust tiers, and current PodSpecs.
2. Enable warn/audit with a compatible version.
3. Categorize violations by workload owners and severity.
4. Update images/`securityContext`s or split namespaces.
5. Run server dry-run/admission tests and negative tests for privileged/`hostPath`.
6. Enable enforce by cohort/canary.
7. Verify controllers still spawn Pods, Jobs/CronJobs operate, and denial alerts fire.
8. Bump version pins deliberately after each supported Kubernetes upgrade.

### 12.4. Do Not Assume Existing Pods Are Re-Evaluated

Admission typically acts at API request time and does not automatically modify or terminate existing Pods. **Inventory and evaluate live running Pods** to detect drift and non-compliant instances.

## 13. Network Baseline: Purpose-Driven Isolation, Never Claim a Firewall by Default

Kubernetes `NetworkPolicy` describes Ingress/Egress communication at IP/port level via Pod selectors; actual enforcement depends on the CNI/network implementation. Network policies are additive: multiple policies can jointly allow traffic, and a deny policy does not override all allow rules.

### 13.1. Reference Default-Deny Policy

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: baseline-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy **blocks DNS and service dependency traffic too** if the CNI enforces it and matching allow policies are absent. Never apply it abruptly to production. In the lab, test deny and add corresponding allow rules for the exact DNS/Ingress/Egress targets.

### 13.2. Why NetworkPolicy Does Not Replace Identity

Allowing traffic from a namespace/Pod selector does not prove service identity when labels can be modified. For sensitive workloads, combine with mTLS/workload identity, app/service-mesh authorization, and API gateway policies.

### 13.3. Egress Allow Patterns Require Verification

An API may need DNS, a database, and a payment gateway. Check traffic direction, protocol/port, Kubernetes namespaces, and egress NAT; never open `0.0.0.0/0` just for lack of an allowlist without assessing data exfiltration. If a business dependency lacks stable IPs, use a platform-controlled egress gateway/FQDN-aware mechanism rather than assuming vanilla NetworkPolicy supports all FQDN rules.

### 13.4. Constraints of Default-Deny

NetworkPolicy may not isolate `hostNetwork` Pods or traffic handled specially by the CNI. It does not inspect TLS contents or guarantee blocking traffic between all node components. Verify practically via connectivity tests and CNI documentation.

## 14. Identity Baseline: ServiceAccount and Kubernetes RBAC

### 14.1. Principles

An app that does not call the Kubernetes API should set `automountServiceAccountToken: false`. Apps needing the API should use a dedicated ServiceAccount, roles granting only required verbs/resources, and minimal namespace scope; avoid `cluster-admin`, `secrets/*`, and `pods/exec` by default.

### 14.2. Sample Role Reading Only a Specific ConfigMap

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: baseline-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-specific-config
  namespace: baseline-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: baseline-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: baseline-lab
roleRef:
  kind: Role
  name: read-specific-config
  apiGroup: rbac.authorization.k8s.io
```

**Note:** `automountServiceAccountToken` on a ServiceAccount is only the default if the Pod does not override it; PodSpec can set true/false. This Role illustrates getting **one ConfigMap**, without granting Secrets access or namespace-wide list/watch.

### 14.3. An API Token in a Pod Is a Real Capability

If a workload mounts a token, evaluate its Kubernetes API permissions, audience/expiration, cloud workload identity, and abuse potential if the app is compromised. Do not attach tokens to every Pod merely because an old template defaulted to it.

### 14.4. Check Permissions in Context

```bash
# Read-only self-check only; namespace/SA names are lab samples.
kubectl auth can-i get configmaps/app-settings \
  --as=system:serviceaccount:baseline-lab:config-reader \
  -n baseline-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:baseline-lab:config-reader \
  -n baseline-lab
```

**Permission requirement:** `--as` impersonation typically requires separate RBAC; if unauthorized, verify via an approved authorization review/test service or ask the owner—**never grant yourself impersonate permissions**. Lab expectation: getting the ConfigMap should return ALLOW, listing Secrets should return DENY.

## 15. Secret Baseline: There Is No Single "One-Size-Fits-All" Injection Method

### 15.1. Sources and Threat Model

- Kubernetes Secrets support multiple mount/resolution modes, yet require encryption at rest/config verification and tight RBAC.
- External secret managers can provide short-lived credentials and rotation.
- Workload identity can replace static cloud keys.
- Secrets in environment variables can leak via debug/diagnostics and do not automatically update inside a running process when the Secret changes.
- Volume-mounted Secrets have kubelet refresh mechanics under specific conditions; **never** assume every mount mode (such as `subPath`) auto-refreshes.
- Secrets embedded in Dockerfile `ARG/ENV/RUN` or image layers can persist in build history/cache; never choose this approach.

### 15.2. Secret Matrix by Environment

| Environment | Policy |
|---|---|
| Dev | Synthetic/fake credentials, sandbox-only scopes |
| CI test | Ephemeral identity/token broker, no production secrets |
| Staging | Non-prod credentials, matching prod interface/rotation where feasible |
| Prod | Short-lived/scoped workload credentials, audited reads/rotation, no secrets in images |

### 15.3. Using Kubernetes Secrets Does Not Make an Image Harmless

If a service suffers an RCE CVE, an attacker can read data/credentials accessible to the process. IAM minimization, egress limits, monitoring, and patching remain mandatory.

### 15.4. Avoid "Print to Test"

Never run `kubectl get secrets -o yaml`, `env` in a production container, or dump `/proc/*/environ` to prove rotation. Design tests using app authentication outcomes, secret reference metadata, and protected audit logs.

## 16. Image Supply-Chain Baseline: Build to Registry

### 16.1. A Valid Image Reference Is Not Enough

Production releases must link source commit, builder identity, base image/dependency inputs, output digest, SBOM, scanner result, signer/provenance, and promotion record. Digest pinning alone partly prevents tag mutation but does not guarantee absence of CVEs or malicious code.

### 16.2. Control Matrix

| ID | Objective | Verification Method |
|---|---|---|
| I-01 | Approved registry/repository | Manifest policy, registry IAM |
| I-02 | Immutable output digest | CI push result + registry manifest |
| I-03 | Base image/version pinned & reviewed | Dockerfile + provenance |
| I-04 | Lockfile/dependency integrity | Build CI, dependency audit |
| I-05 | Final image SBOM | SPDX/CycloneDX subject digest |
| I-06 | Scan image/package findings | Scanner DB/version, fixed-version policy |
| I-07 | Trusted signature/provenance | Verify signer/issuer/source/builder |
| I-08 | Secret-free image/layers | Dockerfile/layer/repo secret scanners |
| I-09 | Multi-arch scan/test when used | OCI index + child manifest matrix |
| I-10 | Periodic re-scan deployed digests | Registry/workload inventory scheduler |

### 16.3. Do Not Use Image Tags as the Sole Release Identity

`:stable` or `:latest` can move across digests. Scan/sign/publish/deploy the **exact digest** and retain index→platform child mappings. If an old image tag is repointed, running Pods do not automatically swap bytes just because the tag changed.

### 16.4. CVE Exceptions Must Be Scoped

Include package/CVE, advisory, subject digest, environment, owner, justification, expiry, and compensating controls. Never use `ignore all CRITICAL for repository X` or an empty scan output to claim 0 vulnerabilities.

## 17. Dockerfile Baseline: Reducing Attack Surface While Remaining Rebuildable

```dockerfile
# TEACHING EXAMPLE; all digests are placeholders.
FROM registry.example.invalid/build/go@sha256:<approved-builder> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/app ./cmd/server

FROM registry.example.invalid/runtime/minimal@sha256:<approved-runtime>
COPY --from=build /out/app /app
USER 10001:10001
ENTRYPOINT ["/app"]
```

### 17.1. Key Understandings

- The final image contains only the runtime artifact if the Dockerfile/base are properly designed, yet a **static Go binary still carries code dependencies**.
- Rebuilding when a CVE hits a Go module requires updating `go.mod/go.sum` and the binary, not merely the runtime base.
- A minimal runtime image does not automatically guarantee rootlessness, zero vulnerabilities, or CA cert/locale compatibility.
- Image builds should not mount the host Docker socket or access production secrets. Use isolated builders, short-lived registry creds, and BuildKit secret mounts per CI policy.
- Never install packages at container startup as root to "hot patch"; update the Dockerfile/lockfile, rebuild, scan/sign, and deploy.

### 17.2. Build Arguments Are Not a Secret Store

`ARG PASSWORD` can be recorded in build history/metadata or logs depending on usage. Never place credentials into Dockerfiles/`COPY` or raw shell echo. Use builder secret delivery and do not copy key-bearing files into the final image.

### 17.3. Byte-Level Reproducibility Has Limits

A fresh build using the same pinned base and old lockfile can still be vulnerable; a new digest due to timestamps does not prove a patch. Prove fixes via artifact SBOM/advisories, rebuild inputs, and tests.

## 18. Admission Baseline: What Gets Checked When Creating a Pod?

### 18.1. Distinct Policy Layers

- **PSS/PSA:** checks standardized Pod configurations per level; does not scan CVEs.
- **Image policy/admission:** registry allowlist, digest pinning, signer/provenance/attestations where supported.
- **Custom validation/policy engines:** enforce org-specific rules such as `readOnlyRootFilesystem`, resource budgets, image restrictions, and labels.
- **RBAC:** decides whether the actor may call the API, without inspecting image contents.
- **NetworkPolicy:** governs traffic when CNI enforces, without deciding API admission.
- **Runtime monitors:** detect workload behavior after the Pod starts.

### 18.2. Operationally Conditioned Fail-Closed Pattern

For high-risk production image provenance, you generally want to reject unknown/unsigned artifacts; however, an unhealthy webhook/backend can disrupt Pod scheduling/rollouts. Engineer HA, timeouts, policy failure behavior, dry-run tests, and audited break-glass—never arbitrarily configure fail-open or disable policies during an incident.

### 18.3. Admission Does Not Fix Existing Pods

When a digest is denylisted for a CVE, admission can reject new Pods while old Pods keep running. Inventory actual Pod `imageID`s and roll out remediation to close the gap.

### 18.4. Policies Must Have Negative Tests

Use fixtures requiring privileged Pods, unsigned images, off-allowlist registries, over-privileged SAs, or policy-violating `hostPath` to be DENIED; approved digests with matching controls PASS. Never test only the happy path and conclude the policy surely works.
## 19. Profile `batch-restricted`: Jobs and CronJobs Are Not Exempt from Security

Batch processes often read/write volumes, process input files, or connect to databases briefly. Short runtime **does not reduce the impact of secret exposure or vulnerable dependencies**.

### 19.1. Baseline

- Signed/pinned image; non-root, no escalation, drop ALL, seccomp.
- Disable token automount if the app does not call the Kubernetes API.
- Scoped input/output storage, no `hostPath`.
- Scoped network egress to data sources and sinks, not the entire Internet.
- CPU/memory/ephemeral storage budgets to avoid starving nodes.
- Appropriate `backoffLimit`, `activeDeadlineSeconds`, `ttlSecondsAfterFinished`, and concurrency policy.
- Never place secrets or customer data in command args/Pod labels/logs.
- Idempotency/checkpoint/retry tests to avoid duplicate transactions or data loss.
- Record Job UID, `imageID`, input generation/version, and completion evidence.
- CronJob templates must be checked before **future runs**, not just active Pods.

### 19.2. Sandbox Job Example

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: baseline-batch
  namespace: baseline-lab
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 300
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: task
          image: registry.example.invalid/jobs/report@sha256:<approved-digest>
          command: ["/app/report"]
          resources:
            requests: {cpu: 50m, memory: 64Mi}
            limits: {cpu: 200m, memory: 256Mi}
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - {name: scratch, mountPath: /tmp}
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
```

This manifest uses a fake image/digest and is not runnable; do not apply to production. `ttlSecondsAfterFinished` cleans up finished Jobs and **is not the retention policy for security logs/evidence**.

### 19.3. Required Tests

Verify the Job runs non-root with adequate writable scratch, times out when hung, retries without duplicating side effects, enforces input/output permissions, and matches scanner/SBOM identity. Confirm workload owner per batch data sensitivity.

## 20. Profile `stateful-hardened`: Database and Queue Containers

### 20.1. Why Can't We Copy the Stateless Template Verbatim?

Stateful applications involve durable volumes, lock files, process ownership, replication/quorum, migrations, and backup/restore. Blocking every write path or abruptly changing UID/GID can prevent the database from starting or render data inaccessible.

### 20.2. Function-Aligned Baseline

- Approved database/vendor image digest with CVE/SBOM/patch cadence.
- Run non-root if supported; UID/GID/`fsGroup` aligned with CSI/file ownership policy.
- Read-only root filesystem **when supported by app and image**; data volumes mount only required writable paths.
- PVCs with proper `StorageClass`/access mode, encryption/backups, and data retention.
- Network segmentation: only app clients, replication peers, and operator endpoints.
- Database auth/mTLS, workload identity/secrets rotation per policy.
- Resource requests/limits and storage IOPS capacity to avoid CPU/throttling timeouts.
- Database-appropriate startup/readiness/liveness probes, avoiding liveness restarts during slow recovery.
- Tested StatefulSet update strategy, PodDisruptionBudget, and quorum/cross-zone placement.
- Avoid `privileged`/`hostPID`/`hostPath` for convenience; host device/CSI exceptions belong to the platform owner.

### 20.3. Exception for Startup Permissions

If the application requires fixing data directory permissions, check CSI `fsGroup` policies, init ownership, and image `USER` first. An init container running as UID 0 may violate the Restricted profile. If an exception is forced by driver/data design, isolate namespace/owner, document controls, and plan removal; never default to `chmod -R 777`.

### 20.4. Post-Patch Security Verification

A 3-Pod StatefulSet may hold one ordinal on an older revision due to partitioning. To declare compliance, verify actual `imageID`s, database/queue consistency, schema compatibility, and controls on every replica.

## 21. Profile `init-limited`: Controlling Environment-Prep Containers

Init containers run before application containers and share certain Pod namespaces/volumes. Native sidecar-style init containers have different semantics by Kubernetes version, so identify container types accurately.

### 21.1. Risks

- Init scripts copy root-owned files or secrets onto shared volumes with overly permissive modes.
- `curl | sh` downloads unsigned code at Pod startup.
- Mutable init image tags contain CVEs or embedded credentials.
- Init requests root to `chown` without checking `fsGroup` options.
- Repeated init failures leave the entire Pod unready, causing a release outage.

### 21.2. Baseline

- Same approved registry/scan/signature policy as the main image.
- Non-root + least privilege where possible; disable unnecessary API tokens.
- Mount only required shared volume subpaths; never log secrets.
- Commands/scripts live inside signed images or approved configs, not arbitrary external sources.
- Bounded execution/resources, safe retries, and failure visibility.
- Evidence of init `imageID`/status, not just the main container digest.
- Do not drop namespace-wide PSS Restricted for an init helper when an alternative design exists.

### 21.3. Testing

If a Pod has compliant main container B alongside vulnerable init container A, claiming "Pod compliant" violates supply-chain controls. Inventory tests must inspect `spec.initContainers` and `status.initContainerStatuses`.

## 22. Profile `sidecar-verified`: Logs, Proxies, Mesh, and Telemetry

### 22.1. Sharing a Pod Means Sharing Risk

Sidecars can observe network traffic, shared processes/volumes, or user data depending on configuration. A log exporter can access PII; a mesh proxy holds identity/certificates. Sidecars still require image trust, scanning, access controls, and patched lifecycles.

### 22.2. Baseline

- Sidecar injection/templates managed by trusted platform and pinned by digest.
- Do not add `privileged`, `NET_ADMIN`, or host networking merely from default vendor examples; if CNI/iptables setup is required, review separation of responsibilities.
- Restrict volume mounts, certificate private keys, and secret reload permissions.
- Dedicated resource budgets for sidecars to prevent app OOM/eviction.
- Actually test mTLS/trust roots/traffic policies.
- Align network and logging policies with data classification.
- Rolling updates must verify both app and injected proxy images.
- Audit image mutation/injection changes and signer/provenance.

### 22.3. Policy Drift from Auto-Injection

An admission mutating webhook can inject a sidecar after CI lints the user manifest. Inspect the **effective admitted PodSpec** and runtime images, not merely the pre-admission rendered Helm chart.

### 22.4. When an Agent Sidecar Needs High Privileges

For example, a kernel-level sensor needing host capabilities may not belong in an app sidecar profile. Choose a dedicated platform namespace + DaemonSet profile instead of granting host privileges to tenant Pods.

## 23. Profile `isolated-build`: CI/BuildKit and Untrusted Dependencies

### 23.1. CI Containers Have a Special Threat Model

Build runners may execute code from PRs/forks or untrusted compile hooks/scripts. They can see source, caches, package registries, and sometimes credentials. An application baseline does not protect the pipeline if the runner mounts the host Docker socket or holds permanent registry signing keys.

### 23.2. Controls

- Separate trusted release builds from untrusted PR validation.
- Ephemeral runners/build sandboxes or isolated VM/worker pools based on risk.
- Prefer rootless/build mechanisms when supported; never attach host `/var/run/docker.sock` by default.
- Read-only source/secret mounts as needed, short-lived scoped tokens.
- Untrusted PRs must never access signing identities or production deployment credentials.
- Approved dependency mirrors/registries to counter dependency confusion.
- Tenant-isolated cache keys and ACLs; never reuse mutable caches from untrusted builds in protected releases.
- SBOM, vulnerability scan, and provenance on final image outputs.
- Separate patching, auditing, and monitoring for runner OS/kernel/container runtime.
- Appropriate quotas, network egress policies, and artifact retention.
- Protected workflow/branch reviews before promotion.

### 23.3. Rootless Is Not Absolute Protection

Rootless builders reduce certain host privileges yet still access provided source, network, and credentials; compiler binaries/packages may be malicious. Evaluate isolation boundaries, kernel vulnerabilities, and workspace data handling.

### 23.4. Exception Conditions

A build workload genuinely needing privileges (e.g., nested VM/emulator) should use a dedicated isolated build pool with owner, reviewer, trust boundary, and expiry—never a global flag for all CI jobs.

## 24. Profile `platform-agent-exception`: Governing Host-Privileged Sensors

### 24.1. Reason for a Special Profile

eBPF runtime sensors, network plugins, CSI agents, and system monitors sometimes require host mounts, kernel capabilities, device sockets, or privileged access. Strict `PSS Restricted` may prevent them from running, yet `PSS Privileged` for all agents fails to protect the host.

### 24.2. Exception Checklist

| Component | Requirement |
|---|---|
| Namespace | Platform-owned, separated from app workloads |
| Image | Approved signed digest, provenance, and regular CVE review |
| Host mounts | Strictly required paths only, read-only where possible |
| Linux capabilities | Minimal per vendor/kernel/security review |
| ServiceAccount | Read only needed metadata; no cluster-wide secret list/get |
| Egress | Only to approved trusted collector/control endpoints |
| Mutation | Only platform release identity may modify the DaemonSet |
| Node coverage | Taints/tolerations/architectures verified independently |
| Runtime health | Attach failures, event drops, agent restart/queue metrics |
| Upgrade | Canaries per kernel/runtime/CRI/cohort |
| Audit | Who modified agent/config, `imageID`, and security exception |
| Residual risk | Owner, reason, expiry/review cadence, compensating monitoring |

### 24.3. Avoid Using an Exception to Disable Other Controls

A DaemonSet requiring privileges for kernel operations still needs signed images, upstream patching, trusted publishers, input validation, RBAC, registry IAM, and independent runtime monitoring. "System agent" does not mean exempt from SBOM scanning.

### 24.4. Kernel Capabilities Vary by Platform

Needs for `CAP_BPF`, `CAP_PERFMON`, `CAP_SYS_ADMIN`, or `privileged` vary by kernel/vendor/tool configuration. Do not copy capability sets from a blog across an entire fleet; follow versioned vendor docs and test on canary nodes.

## 25. Profile `accelerator-workload`: GPU/ML and Device Access

### 25.1. Specific Risks

GPU workloads may require runtime/device plugins, GPU drivers, model artifacts, dataset mounts, kernel modules, and access to shared accelerators. Python/CUDA stacks carry heavy dependencies and CVEs; model files can contain untrusted formats or code-execution mechanisms.

### 25.2. Baseline

- Approved model-serving/training images, OS/Python/runtime package SBOMs, and per-architecture digests.
- Model/data artifacts with provenance/checksums/access controls, avoiding auto-deserialization of untrusted files.
- GPU access via device plugin/resource requests; never mount `/dev`/`/lib/modules` directly without platform approval.
- Node pools with driver/kernel/firmware inventory, patch cadence, and sandbox support review.
- Non-root/least-privileged Pods if driver/runtime compatible.
- Dataset PVC/object-storage IAM scoped strictly to need, no global cloud keys.
- Network segmentation separating registry/model downloads/data egress.
- GPU capacity, memory/OOM/fair-sharing monitoring, and tenant isolation.
- Security agents on GPU nodes tested against drivers/kernels; never skip monitoring due to node taints.

### 25.3. Difference Between App and Host Patching

Rebuilding a GPU app image patches CUDA user-space/Python dependencies, yet **does not patch the host GPU driver or Linux kernel**. The platform owner owns node/driver lifecycles.

### 25.4. ML Data Is Also a Security Asset

A model file containing customer-sensitive training data may require retention/encryption/data-residency controls. Container baselines cannot look only at process UIDs; classify data and artifact permissions.
## 26. Profile `windows-platform`: Do Not Apply Linux `securityContext` Mechanically

Windows container security differs from Linux in process identity, filesystem ACLs, host process isolation, and kernel capabilities. Requiring `runAsUser: 10001` or Linux seccomp/capabilities on a Windows Pod is out of context.

### 26.1. Conditional Principles

- Specify `spec.os.name: windows` (per appropriate Kubernetes version) and node selectors/scheduling onto approved Windows nodes.
- Use Windows container image/OS versions compatible with the node and patched base layers.
- Identity via Windows users/gMSA when domain access is required; never share one generic account/domain credential.
- Never deploy Windows HostProcess containers as default apps; this is a high-privilege node-agent class requiring separate security review.
- NetworkPolicy/CNI support, logging, runtime scanning, and container isolation have different limits than Linux; verify via cluster tests.
- Secret exposure, registry trust, SBOM/CVE, identity, and egress controls remain mandatory.
- Maintain data/volume ACLs under Windows semantics rather than copying Linux `fsGroup` solutions.
- Check node OS/patch level and build compatibility, especially host-matching requirements for Windows base image versions.

### 26.2. PSS Must Account for OS

Certain Linux-specific PSS fields do not apply to Windows Pods per standard version. Do not mark compliance FAIL for missing Linux seccomp on Windows when the profile is properly designed, but require **Windows-specific equivalent controls** and documented evidence.

### 26.3. Windows System Agents

HostProcess Pods carry host-level access and require separate trust boundaries, RBAC, node patch reviews, and operations owners. Never call a Windows HostProcess agent `app-restricted` merely from a Pod label.

## 27. Profile `untrusted-sandbox`: Enhanced Runtime Isolation

A sandboxed workload using Kata Containers, gVisor-like sandboxes, or virtualized runtimes (cluster-dependent) increases isolation compared to shared-kernel containers, yet does not guarantee absolute safety.

### 27.1. When Needed

- Multi-tenant untrusted code execution.
- SaaS customer-supplied plugins or scripts.
- CI jobs running forked/unreviewed code.
- Batch processing of untrusted media or high-attack-surface data.
- R&D playgrounds needing tenant-separated environments.

### 27.2. Baseline

- Policy-mandated `RuntimeClass`/node pool; never let tenants opt out of the sandbox.
- Pod `securityContext`, image trust, and network/data isolation remain in force.
- Test isolation of shared hosts, storage, guest/host syscalls, and device access per runtime.
- Cap CPU/memory/timeouts; handle quota exhaustion and stuck sandbox cleanup.
- Scope Secret/IAM connections strictly as needed, preferring fake/synthetic data.
- Provide alternative security telemetry when host eBPF cannot fully observe processes inside the sandbox.
- Manage guest kernel/host runtime vulnerabilities and update cadence.
- Record `runtimeClassName`, Node, `imageID`, tenant identity, and sandbox health.

### 27.3. Runtime Evidence Differs

A host sensor not seeing every syscall inside a guest sandbox is a visibility limitation, not zero malicious events. Mark that signal `NOT COVERED` and use audit/app/guest instrumentation where supported.

## 28. Profile `approved-debug`: Time-Bound Debug Access, Never Permanent

Occasionally teams need shell troubleshooting, ephemeral containers, or elevated debug images; do not permanently disable the baseline.

### 28.1. JIT Model

- Ticket/incident ID, owner, scoped namespace/workload.
- RBAC `pods/exec` and `pods/ephemeralcontainers` only when needed.
- Scanned/signed approved debug image digest.
- Time-bound access/MFA/approval and API request auditing.
- Never print `env`/Secret volumes or copy customer data out.
- Limit network/process namespace and filesystem access.
- Record command scope or session evidence consistent with data privacy.
- Revoke access immediately post-session and review exception expiry.
- Debug containers are not a means to hot-patch applications in memory/filesystem.

### 28.2. PSS/PSA and Ephemeral Containers

Ephemeral debug containers still belong to the Pod and are subject to relevant admission/security constraints; never assume you can arbitrarily elevate `privileged` on a Restricted Pod. If host-level incident response is required, use a separate platform-approved node diagnostic workflow.

### 28.3. Do Not Use Debug as a Production Backdoor

Do not leave `sshd`/debug daemons or secret-reading tools inside production runtime images "just in case"; use audited, timeboxed break-glass instead.

## 29. Dev Overlay: Bounded Experimentation

### 29.1. Dev Still Has a Minimum Baseline

When a dev cluster has shared networking, cloud credentials, or an internal registry, it remains a real attack surface. Enforce identity/ownership, non-root app defaults, no `privileged`, no secrets in images, approved image sources, and resource quotas.

### 29.2. Distinguish Local Sandbox from Shared Dev

A developer using an isolated VM to test Docker `privileged` in a lab has a different threat boundary from shared Kubernetes dev. Policy systems must record the exact environment class: `local-isolated-lab` with TTL/resource/cleanup and `shared-dev` with an enforcement floor.

### 29.3. Controlled Flexibility

Experimental unsigned images may be permitted in a **dedicated sandbox registry and namespace without production access**, provided there is an explicit CI/policy exception and expiry. Never promote that artifact straight to staging/prod or share host-level nodes with sensitive workloads.

### 29.4. Exit Criteria

Before merging to a protected branch, images must be built from trusted inputs, scanned, tested for `securityContext`, and free of hardcoded credentials. "Dev PASS" is insufficient for promotion if staging/prod overlays require signing/provenance.

## 30. Test/CI Overlay: Negative Testing Makes Policies Meaningful

### 30.1. Protecting the Pipeline

- Isolate test runners, input sources, registry credentials, and caches.
- No production cloud keys in fork PR jobs.
- Test fixtures contain no real customer data/secrets.
- Allowed image registries and runtime permission checks.
- Staged policy outputs: FAIL on critical violations, WARN on non-blocking policy debt.
- Logs/artifacts enforce redaction, retention, and access scope.
- Security scanner failures/empty inventories must report ERROR/UNKNOWN, never zero vulnerabilities.

### 30.2. Key Negative Tests

- App `privileged` → DENY.
- `hostPath` `/var/run/docker.sock` → DENY.
- Image without digest in controlled release path → FAIL.
- Self-assigned `cluster-admin` ServiceAccount → FAIL RBAC review.
- Container log with fake token fixture → REDACTION FAIL.
- Unsigned image in production-equivalent CI gate → DENY.
- Default-deny NetworkPolicy without dependency allow → connectivity test FAIL, fix specific allow.
- Special agent exception in wrong namespace/owner → DENY.

### 30.3. Distinguish Policy Unit Tests from Cluster Effects

Testing YAML schema/OPA fixtures does not prove the CNI enforces networking, the Pod actually runs non-root, or the signed image can be pulled. Add safe integration tests on staging nodes where needed.

## 31. Staging Overlay: Production-Like Without Data Risk

### 31.1. Elements That Must Match

- PSS namespace labels/policy versions.
- Admission image signer/provenance requirements and registry paths.
- Workload ServiceAccount/RBAC shape.
- Core NetworkPolicies/mTLS/Ingress/Egress.
- Secret delivery interface, rotation semantics, and token lifetimes.
- Resource quotas/PodDisruptionBudgets and scheduler constraints.
- Node OS/architecture/`runtimeClass`/CSI/CNI compatibility.
- Sidecar injection and effective PodSpec.
- Detection/alert routing to staging validation channels.
- Patch/runbook rollback mechanisms and GitOps source-of-truth.

### 31.2. Elements Not to Mirror Mechanically

Never copy production passwords, customer data, or production signing keys to staging. Create non-prod secrets and synthetic/sanitized test datasets while preserving structural API and permission parity.

### 31.3. Exit Gates Before Prod

Security policy positive/negative tests PASS, signed digest/scanner/SBOM present, canary non-root/FS/egress/probe tests PASS, workload owner sign-off, and incident runbook/capacity exercised. If staging bypasses policies, do not call it a "production-like security test."
## 32. Production Overlay: Ensuring Continuity Under Enforcement

### 32.1. Strengthened Requirements

- Image releases by exact scanned, signed, provenance-verified digest.
- Namespace PSS `enforce` matching the profile, plus supplementary policies for controls outside PSS.
- Least-privilege secrets/workload identity, audited rotation.
- Egress/network segmentation and app auth/mTLS where needed.
- High-risk runtime detections and clear alert ownership.
- No unreviewed critical findings per risk/advisory policy.
- Continuous inventory of actual Pods/containers + `imageID`s + node class.
- Production change approvals/separation of duties and time-bound break-glass paths.
- Canary/staged rollouts, SLO/availability budgets, rollbacks that never revert to vulnerable images.
- Evidence retention/data residency and backup/restore procedures per classification.

### 32.2. Prod Enforcement Alone Does Not Keep Apps Healthy

If a policy denies new Pods for lacking seccomp, the Deployment stalls while old Pods keep serving. Use CI/staging gates to catch issues early, readiness monitors, and an exception workflow rather than just flipping enforce on and declaring victory.

### 32.3. Preventing Security Regressions During Rollback

Rolling back a Pod template/Helm chart can reintroduce root, unsigned digests, `privileged`, or permissive NetworkPolicies. Release gates must check **the prior revision too** against current policies and vulnerability intelligence before permitting rollback.

### 32.4. Do Not Conflate Compliance with Authorization

An application Pod with no mounted token can still call external cloud APIs via host/node credentials if architecture allows. Verify end-to-end identities, token scopes, and metadata endpoints—not just one YAML field.

## 33. Risk Overlay: Internet-Facing, Confidential Data, Regulated, and Multi-Tenant

### 33.1. Public API Overlay

- Internet request threat model, validation, authentication, authorization, and rate limits.
- Ingress allowlist/gateway protection per service design.
- Stricter image/patch SLAs, heightened runtime detection/triage.
- Tight egress per dependency; no cloud metadata token exposure.
- Secrets limited to required app paths, rotation readiness.
- Incident/rollback plans with capacity and mitigations for exploited CVEs.

### 33.2. Confidential Data Overlay

- Workload identity scoped to specific resources/datasets.
- Encryption in transit/at rest and key ownership.
- No raw PII/secrets in container args, logs, traces, SBOMs, or CI output.
- Egress and data exfiltration monitoring aligned with privacy policy.
- PVC/object store permissions, retention, and deletion workflows.
- Signed releases + controlled evidence access.

### 33.3. Multi-Tenant Overlay

- Separate namespaces, ServiceAccounts, network policies, or clusters/sandboxes per threat model.
- Tenants forbidden from modifying privileged DaemonSets, CNI, CSI, or node configurations.
- Pod Security enforcement and admission bound to tenant identity.
- Quota/capacity limits to counter noisy-neighbor DoS.
- Cross-tenant Secret/PVC/network isolation verified via negative tests.
- Runtime alerts to detect cross-boundary attempts.

### 33.4. Compliance-Specific Overlay

Depending on legal/contractual obligations, evidence retention, separation of duties, data residency, regulated change approvals, and periodic assessments may apply. **Never claim PSS Restricted alone satisfies PCI DSS, HIPAA, or any other standard.** Map controls to real requirements and reviewers.

## 34. Combination Matrix: Workload × Environment × Overlay

| Workload | Dev | Test/CI | Staging | Production |
|---|---|---|---|---|
| Web API | Restricted-default, synthetic credentials | Admission/secret/network negative tests | Full prod-like manifest + mTLS tests | Restricted enforce + signed digest + public/confidential overlays |
| Batch/Job | Non-root, bounded resources | Idempotency, no prod secrets | Input/output + CronJob simulation | Approved image, scoped data IAM, `jobTemplate` evidence |
| Stateful | Safe volume owner/access | Schema/backup simulation | Production-like CSI/PVC/cluster | Stateful rollout, backup/restore tested, owner review |
| Init/sidecar | Inspect effective PodSpec | Check injected images and privileges | Test startup and mutation | Signed/pinned, min permissions, patch all containers |
| CI builder | Isolated dev experimentation | Ephemeral isolation, no signing on untrusted PR | Protected release build dry-run | No arbitrary CI jobs on production app cluster |
| Node sensor | Platform sandbox separate | Kernel/CRI attach tests | Canary node cohorts | Strict approved privileged exception + independent inventory |
| GPU | Device allocation without host mount | Model/SBOM/data leak tests | Driver/platform matching | Dedicated node tier, model identity, and patch cadence |
| Windows | OS-appropriate controls | Windows-specific security tests | Node/image compatibility | Separate Windows profile + host patch evidence |
| Untrusted sandbox | Isolated pool | Sandbox boundary testing | Platform safety test | Admission-mandated `RuntimeClass` for in-scope jobs |

**Important:** each cell describes implementation direction, not a complete policy. Universal baseline rules still apply, and risk overlays can impose stricter requirements.

### 34.1. Execution Expectations

Each cell must map to control IDs and policies/tests. For example, production API: `U-01..U-12`, `L-01..L-08`, `I-01..I-10`, `N-01..N-03`, `P-01..P-04`. These IDs are **illustrative internal codes**, not Kubernetes standards.

### 34.2. Avoid an Infinite Matrix

Do not create a separate profile for every individual image. Use workload classes + risk overlays plus controlled exceptions; track exception counts as an indicator that the baseline may be unrealistic.

## 35. Defining a Machine-Checkable Control Catalog

### 35.1. Policy Catalog Data Example

```yaml
# Governance metadata only, NOT a Kyverno/Gatekeeper/K8s schema.
catalog_version: "1.0"
controls:
  - id: L-01
    name: linux-non-root
    applies_when: os_is_linux_and_type_is_application
    severity: high
    requirement: must
    evidence:
      - pod_security_context
      - runtime_uid_test
    enforcement:
      - ci_manifest
      - cluster_admission
    owner: platform-security
    exception_policy: narrow_approval_with_expiry
  - id: I-03
    name: approved-immutable-image
    applies_when: environment_is_staging_or_production
    severity: critical
    requirement: must
    evidence:
      - rendered_manifest_digest
      - signature_subject_digest
      - actual_runtime_image_id
    owner: build-security
  - id: R-02
    name: monitor-actual-deployed-image
    applies_when: environment_is_production
    severity: high
    requirement: must
    evidence:
      - pod_uid_node_image_id
      - registry_index_platform_mapping
    owner: runtime-security
```

### 35.2. Control Field Semantics

- `applies_when` must map to inventory/approved classifications.
- `requirement` must not silently become optional because a scanner lacks a tool.
- `evidence` specifies data sources/acceptance criteria.
- `enforcement` distinguishes preventive (CI/admission) from detective (runtime).
- `owner` handles remediation and triage.
- `severity` drives prioritization, not a substitute for business threat modeling.
- `exception_policy` defines approved scope, expiration, and compensating controls.

### 35.3. Avoid Mistaking Mock Configs for Deploy Guides

Policy examples in this chapter frequently use **mock YAML**. Only valid Kubernetes objects with `apiVersion/kind/spec` can be applied after replacing placeholders and reviewing; policy catalogs must be translated into version-appropriate tool schemas.

## 36. Integrating the Baseline into CI/CD as a Release Gate

### 36.1. Stages

```mermaid
flowchart LR
    Inventory["Approved workload classification"]
    Source["Dockerfile and lockfile checks"]
    Build["Protected build -> immutable digest"]
    SCA["SBOM, CVE scan, provenance and signature"]
    Render["Helm/Kustomize rendered manifest"]
    Policy["Schema + profile-specific policy tests"]
    Staging["Staging admission/runtime/network smoke"]
    Release["Protected release/canary"]
    Runtime["Actual Pod identity and drift monitoring"]
    Inventory --> Source --> Build --> SCA --> Render --> Policy --> Staging --> Release --> Runtime
    Policy -->|Fail| Source
    Runtime -->|Regression| Source
```

### 36.2. Gate Definitions

- **FAIL:** known critical missing control without a valid exception.
- **HOLD:** unknown platform/owner, scanner error, missing signature, or runtime unable to prove.
- **WARN:** monitored future requirement with deadline and owner.
- **PASS:** all applicable MUST controls verified, no invalid suppressions.
- **EXCEPTION_ACCEPTED:** controlled violation within review window; report separately.

### 36.3. Test Using Fixtures, Not Exploits

Mutate input manifests to create violations such as `privileged: true`, `hostPath`, unsigned dummy digests, or missing resources. Use policy tests/dry-run sandboxes—never deploy a real exploit Pod "to see if the system blocks it."

### 36.4. Do Not Test Only Source Manifests

Mutating webhooks/sidecar injections/Helm templates can alter the PodSpec. Inspect rendered manifests, admission outputs, and runtime effective state, especially across plugin upgrades.

## 37. Admission, Runtime, and Continuous Compliance Differ

### 37.1. Along a Policy's Path

```text
Source YAML / Dockerfile
  -> CI lint / SCA / SBOM / signature
  -> Rendered deployment artifacts
  -> Kubernetes authorization + admission
  -> Kubelet / CRI starts container
  -> Effective securityContext + Pod UID/imageID
  -> Runtime telemetry and drift checks
  -> Evidence / exception / remediation workflow
```

### 37.2. Admission PASS Does Not Mean Runtime PASS

A Pod accepted by admission can enter `PullBackOff`, `Pending`, or `CrashLoop`, or its runtime `imageID` may not match the OCI index/manifest for its architecture. After a policy update, old Pods may remain non-compliant; inspect the full lifecycle.

### 37.3. Continuous Compliance Requires Identity

Use Pod UID, namespace, workload owner, container name, node, actual `imageID`, policy version, and timestamp. Names/labels can be reused or edited, so seeing `name=api` alone does not prove Pod version.

### 37.4. Separate Control Failure from Test Setup Failure

If the admission engine is not installed or API access is denied, the fixture did not execute; record `TEST_SETUP_FAIL` or `UNKNOWN` rather than attributing a false PASS/FAIL to the baseline.

## 38. Measuring Baseline Progress with Proper Denominators

### 38.1. Metric Definitions

- `in_scope_workloads`: workloads per approved inventory.
- `verified_compliant_workloads`: have evidence passing all applicable MUST controls.
- `noncompliant_workloads`: have actual violations.
- `exception_accepted_workloads`: time-bound approved violations.
- `unknown_workloads`: missing inventory/evidence/coverage.
- `baseline_policy_version_coverage`: % of workloads tested against the current policy version.
- `critical_exception_expiring_soon`: exceptions nearing expiration.
- `denied_pod_requests`: API requests blocked by policy, by type.
- `actual_image_id_unknown`: active containers lacking image identity confirmation.

These names are **metric design placeholders**, not built-in Kubernetes/Prometheus counters.

### 38.2. Calculating Coverage

Given 100 workloads in scope, 70 verified compliant, 10 noncompliant, 8 accepted exceptions, and 12 unknown:

\[
\text{Verified compliance rate} = \frac{70}{100}=70\%
\]

Do not report "78% compliant" because 8 exceptions are approved; you may report **78% controlled/approved state** separately if clearly defined by policy, but never turn exceptions into compliant controls.

### 38.3. Do Not Use Ready/Desired as Security

A sensor DaemonSet's desired count may skip nodes due to selectors; Deployment replicas Ready says nothing about signed containers or CVE status. Use an independent inventory denominator, split by OS/architecture/tenant, and test evidence.

### 38.4. Coverage by Cohorts

Report separately for public APIs, confidential data, Windows, GPU, sandboxes, short-lived Jobs, system agents, and each environment; a high aggregate can hide 100% of GPU nodes lacking monitoring.
## 39. Exception Governance: Don't Let One Privileged Pod Collapse the Baseline

A system with a strong baseline still needs an exception path for incompatible workloads, yet exceptions must be **minimal in scope and duration**, granted by an authorized approver, and paired with a removal plan.

### 39.1. Minimum Fields

```yaml
# Illustrative governance exception record, NOT a Kubernetes object.
exception_id: SEC-BASELINE-EX-001
control_id: L-01
requested_by: platform-agent-team
approved_by: security-risk-owner
workload_type: node-security-agent
namespace: platform-security
cluster: staging-cluster-a
environment: staging
subject_image_digest: sha256:<approved-agent-digest>
reason: vendor_agent_requires_host_instrumentation
alternatives_reviewed:
  - rootless_agent_mode
  - dedicated_node_pool
risk: host_level_access_if_agent_compromised
compensating_controls:
  - signer_and_provenance_verification
  - limited_serviceaccount_read_permissions
  - restricted_egress
  - dedicated_namespace
  - node_agent_runtime_health_alert
owner: platform-security
expires_at: "2027-01-31T00:00:00Z"
review_on:
  - vendor_release
  - kernel_upgrade
  - incident
remediation_target: remove_unneeded_capabilities
status: APPROVED
```

Values are sample data; the placeholder digest is not a valid SHA. `APPROVED` in this mock record does not activate an admission engine; a real workflow/policy system is required.

### 39.2. Exceptions That Should Be Rejected

- Missing owner, reason, or expiry.
- `namespace=*`/`cluster=*` for a privileged workload.
- Disabling scanning/verification across an entire registry over one false positive.
- Allowing every image merely because it resides in a "trusted" repository.
- Requesting `hostPath` so an app can access the Docker socket because a builder is unconfigured.
- Elevating RBAC to `cluster-admin` to fix a `Forbidden` error without root-cause analysis.
- Exceptions for critical exploited CVEs without mitigation and review.

### 39.3. Approval Does Not Equal Remediation

An accepted exception remains residual risk requiring tracking. Dashboards may show "approved controls" but must not add exceptions into fully compliant workloads.

### 39.4. Prevent Exception Creep

When the image digest or workload owner changes, re-review scope; never automatically carry exception A over to image B or another namespace. Trigger reassessment when Kubernetes/PSS version, kernel, CVE intelligence, or data sensitivity changes.

## 40. Baseline Release Policy and Outage-Free Rollouts

### 40.1. Baselines Need Release Engineering Too

A new `readOnlyRootFilesystem=true` rule can crash apps writing to `/tmp`; instant production enforcement poses an availability risk. Test compatibility, standardize writable paths, and perform phased rollouts.

### 40.2. Recommended Cycle

1. Draft control ID, threat model, applicable workload profiles, and platform constraints.
2. Write positive/negative test fixtures and acceptance criteria.
3. Run CI lint/policy unit tests against current and proposed versions.
4. Run staging canaries across OS/runtime/image architectures and sidecars.
5. Measure would-be denials in warn/audit mode where possible.
6. Notify owners, open remediation tickets, and review exceptions.
7. Enforce by namespace cohorts with stop conditions.
8. Observe controller scheduling, Pod admission errors, and data-plane SLOs.
9. Verify actual PodSpecs and runtime image identities, not just policy acceptance.
10. Record policy version, change history, rollback runbook, and review date.

### 40.3. Security Rollbacks Must Still Check Current CVEs/Policies

If a new rule causes an outage, never blindly revert all security controls or deploy an old vulnerable image. Roll back a single policy change via an approved exception route while keeping critical image signature/least-privilege controls; evaluate residual risk.

### 40.4. Alert When the Policy Backend Is Unhealthy

A fail-open admission webhook can let misconfigurations slip through; fail-closed can block Pod scheduling during an outage. Define health/SLOs, canary policy requests, fallback/rollback owners, and auditing; never assume all clusters behave identically.

## 41. Tying Security Baselines to Patching, Vulnerability SLAs, and Incident Lifecycles

### 41.1. Yesterday's Compliant Image May Not Be Compliant Today

Updated scanner DBs/advisories can attach findings to a **deployed digest whose bytes have not changed**. Re-scan deployed digests on schedule and map findings to workload owners/Pod UIDs.

### 41.2. Vulnerability Decision Workflow

1. Identify affected package, vendor/distro fixed version, and exploitability.
2. Link SBOM/scanner finding to image digest and index/child variants.
3. Identify workloads actually running that image, not just registry tags.
4. Prioritize patching by exposure/data/privileges.
5. Update base digest/dependency lockfile and run a protected rebuild.
6. Scan/SBOM/sign/provenance the exact new digest.
7. Stage canary, testing functional `securityContext`/health.
8. GitOps-deploy the approved digest per workload.
9. Verify the last vulnerable Pod stops running, plus updated CronJob templates/sidecars.
10. Close the ticket with evidence or a timeboxed exception.

### 41.3. "Zero CVEs" Is Not an Absolute Target

Vendors may not yet have fixes; false positives and coverage gaps exist. Baselines should mandate triage, remediation deadlines, exceptions, and mitigations rather than faking 0 findings by disabling the scanner.

### 41.4. Runtime Incidents

When a runtime detector spots a container escape attempt or secret exfiltration, response requires RBAC/IAM/NetworkPolicy/host integrity reviews; patching the image is only one part. Do not destroy forensic evidence by recklessly deleting Pods.

## 42. Audit, Data Governance, and Audit Evidence

### 42.1. Evidence per Control

| Control | Trustworthy Evidence | Insufficient |
|---|---|---|
| Image pin/signature | OCI digest + verification output | Tag named `stable` |
| CVE management | Scanner findings/DB timestamp, SBOM | "Green CI" with no report |
| Non-root | Effective `securityContext` + runtime test when needed | A label `secure=true` |
| No privileged/host access | Full PodSpec/effective runtime | Checking only app container and skipping init |
| RBAC least privilege | RoleBindings/ServiceAccount review, tests | ServiceAccount named `limited` |
| Egress isolation | NetworkPolicy + connectivity tests/CNI evidence | Unapplied default-deny YAML |
| Secrets | Delivery/rotation audit, redaction test | Printing Secret object labeled "encrypted" |
| Runtime detection | Synthetic event → alert chain | DaemonSet Pod Ready |
| Exception | Approval/expiry/controls/owner | Undocumented Slack "temporary ok" |
| Patch closure | Actual Pod `imageID` + health + zero affected instances | Registry image B was built |

### 42.2. Storage Principles

Store only metadata necessary to prove requirements; classify evidence for privacy, encryption, access logging, and retention. Never upload live tokens, Secret values, customer payloads, or full unredacted traces into governance tickets.

### 42.3. Evidence Must Have Timestamp and Version

A PASS from last year does not guarantee PASS after a Kubernetes or webhook upgrade. Record UTC time, control catalog version, test tool version, environment/platform, image digest, and reviewer.

### 42.4. Distinguishing Compliance Audits from Incident Evidence

Periodic audits use sampling/cohorts; incidents require chain-of-custody, immutable references, and restricted access. Never use a compliance ticket as a dumping ground for forensic artifacts.

## 43. Troubleshooting: Separating Policy Bugs, Workload Bugs, and Missing Evidence

| Symptom | Hypothesis | Verification |
|---|---|---|
| Pod denied by PSA | `securityContext`/PSS violation | PodSpec, namespace labels, warn/audit |
| Rootless app crashes | Filesystem/UID permissions | Writable paths, image `USER`, PVC ownership |
| `readOnlyRootFilesystem` breaks app | Writes cache/temp directly to rootfs | Sanitized app logs, scratch/PVC mounts |
| Container fails to pull image | Signature/registry IAM/TLS/digest | Admission/audit, registry artifact, Pod events |
| Valid signature yet critical CVE | Integrity ≠ vulnerability | Scanner/advisory, patch plan |
| Policy reports PASS yet Pod runs root | Checked pre-mutation YAML or missing rule | Effective admitted PodSpec, runtime UID tests |
| Staging PASS, prod DENY | Policy/version/signer mismatch | Namespace labels, webhook version, GitOps diff |
| NetworkPolicy exists yet egress is wide | CNI not enforcing, another allow rule | Connectivity tests, full policy set |
| Default-deny breaks DNS | Missing DNS allow rule | DNS egress path, cluster DNS namespace |
| API app gets `Forbidden` | RBAC too narrow or token unmounted | ServiceAccount role review, expected API usage |
| Kube API access unexpectedly works | Default token mount/identity scope | Effective automount, RBAC |
| Secrets leak in logs | App/debug/CI logging unredacted | Synthetic token fixture, log policy |
| Init Pod fails | Init image/UID/volume permissions | `initContainerStatuses`, events |
| Sidecar UID/root differs from app | Injection template/vendor version | Effective PodSpec, per-container images |
| Agent fails under Restricted | Host-level workload needs own class | Namespace/trust tier/vendor min permissions |
| CI builder needs host Docker socket | Build architecture lacks isolation | Rootless/isolated builder design |
| GPU nodes lack sensors | DaemonSet selector/taint/kernel mismatch | Independent node inventory, canary |
| Windows container lacks seccomp | Linux-only control not applicable | `spec.os.name`/Windows profile |
| Runtime `imageID` differs from index digest | Child platform manifest | OCI mapping, node architecture |
| Policy exception never expires | Broken workflow/clock/expiry check | Exception service, alerts, audit |
| "100% Ready" yet monitoring gap | Wrong inventory denominator | All in-scope nodes/Pods + canary |
| Re-scan surfaces new CVEs | Newer advisory DB | Exact deployed digest + current vendor status |
| GitOps restores privileged Pod | Source-of-truth/overlay drift | Commit/manifest diff, admission audit |
| Policy rejects everything when webhook down | Availability/`failurePolicy` | Webhook health, failure semantics |
| Admission policy blocks A yet A stays active | Existing Pods not re-evaluated | Runtime inventory, controlled rollout |
| CI report missing | Scanner/formatter/setup failure | Job logs/schema, mark `UNKNOWN`/`FAIL` |

### 43.1. 8-Step Runbook

1. Identify exact workload/profile/environment and control ID.
2. Verify classification owner/inventory and policy version.
3. Inspect source and rendered manifests, image digest, and SBOM.
4. Inspect namespace PSS labels, admission policies, and mutation output.
5. Inspect actual Pod status, UID, Node, container `imageID`, and runtime `securityContext`.
6. Check policy-specific behavior: egress, API RBAC, UID/FS, redaction.
7. Classify control failure, setup failure, or not applicable; record evidence.
8. Fix at the right layer, re-run positive/negative tests, and update exception/closure.

### 43.2. Never Fix Errors by "Enabling All Permissions"

Setting `privileged: true` or granting `cluster-admin` may get an app running while opening a massive vulnerability. Perform root-cause analysis and require external approval before any exception, even in staging.
## 44. Case Study 1 — Widening an Entire App Namespace "Just to Let a Sensor Run"

**Context:** Platform adds an eBPF monitoring DaemonSet requiring host access. The agent is rejected by PSA Restricted in namespace `payments-production`. Operations changes the namespace label to `privileged`; the agent runs, but every application in the same namespace loses PSS Restricted enforcement.

### 44.1. What Went Wrong?

Solving the privilege need of **one system workload** by lowering the baseline for **every application** opens a path for unintended privileged Pods/`hostPath`. Even a signed agent image does not shrink the blast radius when app tenants gain permission to create dangerous Pods.

### 44.2. Remediation Steps

1. Restore the app namespace to Restricted after compatibility checks.
2. Move the monitoring agent into a separate platform-owned namespace.
3. Separate RBAC: app teams cannot edit privileged DaemonSets.
4. Approve minimal agent capabilities/host mounts per kernel/vendor review.
5. Apply signed image/SBOM/scanner/provenance and egress allowlists for the agent.
6. Design admission for the system namespace with specific rules, not merely PSA Privileged.
7. Test agent attach/event coverage and app PSS negative tests.
8. Audit any privileged Pods created while the policy was relaxed and remediate backlog.
9. Record exception owner/expiry and plan to remove excess privileges.
10. Post-fix, check an independent node inventory to catch sensors missing on GPU nodes.

### 44.3. PASS and Evidence

App namespace enforces Restricted, privileged app Pod test returns DENY; agent runs in its own system namespace with reviewed image/host permissions, telemetry canary PASSES, and zero unapproved privileged app instances exist.

## 45. Case Study 2 — Green in Staging, Denied in Production Over Token and Root Filesystem

**Context:** Staging lacks PSA enforce and uses a root debug image with a writable filesystem. Prod enforces Restricted, adds a `readOnlyRootFilesystem` rule, and disables token automount by default. The app needs to write cache under `/var/tmp` and secretly calls the Kubernetes API for a ConfigMap.

### 45.1. What Happened?

Pods either fail admission for violating `securityContext`, or start and crash unable to write cache or fetch the token; deployment stalls. The dev team asks to enable root and default tokens so the service runs.

### 45.2. Root Causes

- Low security parity between staging and production.
- Hidden app dependencies on the filesystem and Kubernetes API.
- Baseline not tested against actual app behavior.
- No dedicated ServiceAccount permission review.

### 45.3. Verifiable Remediation

1. Update the image to run non-root with a fixed UID and a writable `emptyDir` mount for cache.
2. If the Kubernetes API is genuinely needed, grant a scoped SA with `get` on that exact ConfigMap; otherwise remove the dependency.
3. Retain drop ALL/no escalation/seccomp and avoid `privileged`.
4. Align staging policies with production.
5. Run admission dry-runs and runtime smoke/negative RBAC tests.
6. Define startup/readiness probes and verify log output leaks no tokens.
7. Canary in prod under a change plan, checking `imageID`/readiness/error rates.
8. Update the baseline to document writable path guidelines in reference manifests.

### 45.4. Lesson

Good policies expose technical debt. The fix is making the application standard-compliant or using a narrow, time-bound exception—**not relaxing root/SA across all workloads**.

## 46. Case Study 3 — CI Builder Holds Secrets: Signed Artifacts Still Carry Risk

**Context:** A pipeline uses a shared self-hosted runner, mounts `/var/run/docker.sock`, and injects production registry credentials into all PR builds. A partner PR downloads a script from the Internet and prints the token into logs. The release image is subsequently signed.

### 46.1. Why Is a Signature Not Enough?

A signature binds identity to a digest; if the builder/credentials are compromised, an attacker can publish artifacts or access the registry within the token's scope. A signed artifact does not prove build isolation or absence of secret leakage.

### 46.2. Response

1. Quarantine/untrust the affected runner and preserve bounded logs/evidence.
2. Rotate/revoke affected tokens/keys or workload identities.
3. Audit registry uploads, signer identity, and CI release history.
4. Separate untrusted PR validation from protected release builders.
5. Use isolated ephemeral runners/rootless or VM sandboxes with least privilege.
6. Block default Docker socket mounts for untrusted workloads.
7. Use short-lived scoped registry identities, keeping release signing strictly in protected workflows.
8. Run secret scans on Dockerfiles/layers/build logs and test redaction with fake tokens.
9. Rebuild/re-sign impacted artifacts from trusted sources/builders per incident assessment.
10. Update the universal/control matrix and negative policy tests.

### 46.3. Lesson

A CI builder is a workload type **with its own trust boundary**; application baselines address only part of the risk.

## 47. Case Study 4 — Main App Compliant Yet Injected Sidecar Carries a CVE

**Context:** `orders-api` in prod runs non-root, signed digest B, passing Restricted PSS. The service mesh auto-injects proxy sidecar image `proxy:A` containing a new critical CVE. CI scans only the app image, and the dashboard reports 100% compliant.

### 47.1. Gaps

- Mutating webhook adds a container after YAML linting.
- Scanner inventory excludes the sidecar image.
- The Pod contains multiple image digests, each with its own CVE state.
- The proxy can read/update mTLS certificates, affecting request confidentiality.
- Some CronJob templates use a different sidecar injection version than app Deployments.

### 47.2. Solution

1. Inventory the effective admitted PodSpec across all `spec.containers`/`initContainers`.
2. Map each container's `imageID` to its OCI artifact/scanner.
3. Verify the mesh controller/injector config and signed proxy digest B'.
4. Patch/redeploy under the platform owner, verifying mesh mTLS/cert rotation.
5. Run canaries, monitoring packet/request behavior, SLOs, and security alerts.
6. Check init sidecars/ephemeral debug images if present.
7. Add CI policy rendering + admission integration and continuous runtime inventory.
8. Never close the CVE merely because app container B is clean.

### 47.3. PASS

All affected proxy sidecars in Pod scope run the patched image with current scanner/manifest evidence and healthy traffic/certs; the injector and future Pods are fixed.

## 48. Case Study 5 — GPU/Windows Nodes Omitted in a "100% Coverage" Report

**Context:** A company runs 80 general Linux nodes, 10 Linux GPU nodes, and 8 Windows nodes. The security DaemonSet runs on the 80 general Linux nodes; the dashboard shows `desired=ready=80` and reports "100% monitored." The GPU pool has an untolerated taint, and Windows nodes cannot run the Linux eBPF agent.

### 48.1. Two Separate Issues

- **GPU Linux nodes:** the agent may be supported yet skipped by the scheduler; check taints, affinity, vendor/kernel compatibility, and telemetry canaries.
- **Windows nodes:** a Linux eBPF agent does not apply; need Windows-specific telemetry, HostProcess security review, or another suitable platform agent.

### 48.2. Remediation

1. Pull an independent Node inventory from cluster/provider, segmented by OS/architecture/instance class.
2. Define in-scope detection capability per cohort instead of claiming an agent supports every OS.
3. Reconcile DaemonSet selectors/tolerations and Pod placement.
4. Run safe detection canaries on GPU nodes after compatibility testing.
5. Select Windows telemetry controls and test expected Windows process/security signals.
6. Keep registry/identity/network/image baselines across OSes even when Linux-only controls are `NOT APPLICABLE`.
7. Document coverage gaps, compensating controls, owners, and timelines.
8. Report **deployment coverage**, **event visibility**, and **detection delivery** separately.

### 48.3. The Math

Out of 98 total nodes, if all are in-scope yet agents are verified only on 80 general Linux nodes, presence is only `80/98 ≈ 81.6%` against inventory, not 100%; if Windows is covered by a separate sensor, report separate metrics per signal/OS.

### 48.4. Lesson

A baseline cannot stuff Linux controls into every table row and mark Windows FAIL/ignored. Governance needs explicit **conditional applicability and evidence**.







## 49. Lab A — Classifying Workloads and Choosing the Right Profile

> **Type:** offline tabletop. Do not create/modify cluster resources.

### 49.1. Synthetic Dataset

| ID | Type | Environment | OS | Data/Characteristics |
|---|---|---|---|---|
| W1 | Public API | Production | Linux | PII, Internet, does not call Kubernetes API |
| W2 | ETL CronJob | Staging | Linux | Synthetic data, PVC output |
| W3 | eBPF node sensor | Production | Linux | Host access, telemetry metadata |
| W4 | Fork PR builder | CI | Linux | Untrusted code, build artifacts |
| W5 | GPU model inference | Production | Linux | Confidential model, GPU device |
| W6 | Business app | Production | Windows | Domain identity |
| W7 | DB StatefulSet | Production | Linux | PVC, replication |
| W8 | Mesh proxy sidecar | Production | Linux | Certificate handling |

### 49.2. Exercises

1. Pick the default profile for each row.
2. Assign overlays by environment, public exposure, and data sensitivity.
3. Identify which Linux-only controls are `NOT APPLICABLE` for W6.
4. For W3, scope the exception's namespace/permissions rather than granting `privileged` to an app namespace.
5. For W4, explain why signing credentials must not enter an untrusted fork PR build.
6. What additional checks does W5 need beyond non-root and image scanning?
7. What must W7 verify regarding writable volumes and data restoration?
8. W8 shares a Pod with W1; why must its image still be scanned separately?
9. Assign an owner and minimum evidence source for each profile.
10. Give an **`UNKNOWN`** scenario and explain why it is not counted as compliant.

### 49.3. Sample Answers

W1 `app-restricted + prod + public + confidential`; W2 `batch-restricted + staging`; W3 `platform-agent-exception + prod`; W4 `isolated-build + CI`; W5 `accelerator-workload + prod + confidential`; W6 `windows-platform + prod`; W7 `stateful-hardened + prod`; W8 `sidecar-verified + prod`. Windows needs OS-specific policies; GPU needs drivers/model identity; DB needs CSI/PVC schema checks.

### 49.4. PASS/FAIL

**PASS:** 8/8 profiles are reasonable, include rationale/conditional controls/owner/evidence, and do not blindly merge Windows/host agents into app Restricted. **FAIL:** granting `privileged` to all or defaulting all CI jobs to trusted.

## 50. Lab B — PSS/PSA Admission Check Without Creating Real Pods

> **Type:** offline manifest review, optional server-side dry-run in an existing, authorized `baseline-lab` sandbox. Never create real privileged Pods or modify active namespace policies.

### 50.1. Preparation

Use the `baseline-web` manifest from Section 10, replacing placeholder digests with a real **platform-approved** image digest if running dry-run. Never apply `example.invalid` literally.

### 50.2. API-Request-Only Check Commands

```bash
kubectl config current-context
kubectl auth can-i create deployments -n baseline-lab

# Only with an approved lab file and existing namespace.
kubectl apply --dry-run=server -f baseline-web.yaml
```

### 50.3. Positive and Negative Test Fixtures

| Test ID | Fixture | Expected |
|---|---|---|
| PSS-01 | App non-root, no escalation, drop ALL, seccomp | ACCEPT if other conditions pass |
| PSS-02 | App `privileged: true` | DENY when Restricted enforced |
| PSS-03 | `hostPath` volume on app | DENY under Restricted |
| ORG-01 | Missing `readOnlyRootFilesystem` | DENY **only if** org policy requires it |
| ORG-02 | Unsigned image | DENY **only if** image admission is installed |
| ORG-03 | Approved signed digest | ALLOW if trust/scanner/etc. pass |

Negative fixtures are strictly for testing policy/simulator/dry-run where permitted—**never deploy** a privileged Pod.

### 50.4. What Must Not Be Concluded

Server dry-run does not create Pods, pull images, or prove runtime `imageID` or egress behavior. If the namespace lacks PSS enforce, `PSS-02` may not be blocked by native PSA; that is a **configuration gap**, never assume a policy engine is active.

### 50.5. PASS/FAIL

**PASS:** records policy version, inputs, expected vs. observed outcomes, and separates PSS from org-specific rules. **SETUP_FAIL:** missing namespace/permissions/admission backend; never mark security PASS for unexecuted tests.

## 51. Lab C — Testing ServiceAccount RBAC with Negative Controls

> **Type:** read-only authorization query with granted permissions; if impersonation is unavailable, perform an offline Role review.

### 51.1. Fixture

Role `read-specific-config` in Section 14 allows only `get configmaps/app-settings`, not `list secrets`. The user running `--as` needs valid impersonation permissions; never request privilege escalation to run the lab.

### 51.2. Offline Logic Check

```text
Actor = system:serviceaccount:baseline-lab:config-reader
Action 1: get configmaps/app-settings in baseline-lab -> ALLOW
Action 2: list secrets in baseline-lab -> DENY
Action 3: create pods/exec in baseline-lab -> DENY
Action 4: get configmaps/other-settings -> DENY
Action 5: get configmaps/app-settings in another namespace -> DENY
```

Expected results assume no other RoleBindings/ClusterRoleBindings grant additional permissions; Kubernetes RBAC is additive, so inspect all effective grants.

### 51.3. Commands If Impersonation Is Permitted

```bash
kubectl auth can-i get configmaps/app-settings \
  --as=system:serviceaccount:baseline-lab:config-reader \
  -n baseline-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:baseline-lab:config-reader \
  -n baseline-lab
```

### 51.4. Exercises

1. Explain the effect of `resourceNames` in the Role.
2. If the SA holds another ClusterRoleBinding, why might an expected DENY become ALLOW?
3. When a Pod sets `automountServiceAccountToken=false`, are the SA's API permissions deleted?
4. If a Pod needs to call the K8s API, how should a token be injected with proper audience/lifetime per policy?
5. Distinguish `get secrets` from `list secrets` permissions.
6. What evidence should be stored without exposing tokens?

### 51.5. Answers

RBAC grants still exist even when the Pod does not mount a token; disabling automount removes one credential exposure path without deleting RoleBindings. Permissions from bindings are additive. Evidence consists of sanitized Role/RoleBinding/`can-i` results; never read secret values.

## 52. Lab D — Testing Default-Deny Networking Without Breaking DNS

> **Type:** offline NetworkPolicy design or connectivity verification inside an approved lab namespace. Never apply default-deny to production.

### 52.1. Model

`baseline-web` needs to reach CoreDNS, database `db.svc.cluster.local:5432`, and an external API `partner.example.invalid:443`. The `default-deny-all` policy in Section 13 blocks all Egress/Ingress if enforced by the CNI without other allow policies.

### 52.2. Exercises

1. List all flows to preserve: DNS UDP/TCP 53, DB TCP 5432, external HTTPS TCP 443, and ingress from the gateway.
2. Identify namespace/Pod selectors for DNS and the database matching the real cluster—never invent labels.
3. If the external service has changing IPs, how does vanilla NetworkPolicy handle FQDNs?
4. Why does merely writing default-deny YAML not prove CNI enforcement?
5. Could another allow-all policy neutralize default-deny on the same Pod?
6. Design a negative test from an unauthorized namespace to the database.
7. Measure DNS queries and connection failures in staging before production.
8. Are mTLS/application auth needed alongside NetworkPolicy?
9. If a Pod uses `hostNetwork`, what behavior must be checked?
10. Record controls and owners in the baseline record.

### 52.3. Answers

Standard Kubernetes `NetworkPolicy` does not define FQDN allowlists directly; use an approved egress gateway or suitable CNI extension and test practically. Policies have additive semantics; inventory all policies. Network isolation does not replace TLS/authentication.

### 52.4. PASS/FAIL

**PASS:** allowed flows work, unauthorized flows are blocked in a CNI-enforced environment, and evidence records selectors/policies. **NOT VERIFIED:** lacking CNI/plugin support or reading YAML without connectivity tests.
## 53. Lab E — Secrets Baseline and Leak Testing with Fake Data

> **Type:** offline test/analysis design. Use only non-authentic dummy strings. Never print real environment variables, tokens, or Secret data.

### 53.1. Test Fixture

```text
Fake token marker: FAKE_TOKEN_FOR_REDACTION_TEST_ONLY
Source: fixture supplied in isolated staging test
Expected logging behavior: token value never appears in log output
Expected authorized behavior: service can access permitted mock endpoint
Expected unauthorized behavior: access denied for unrelated mock resource
Expected rotation behavior: expired credential fails, new one succeeds
```

### 53.2. Group Tasks

1. Compare Secret env injection vs. projected volumes for rotation/reload semantics.
2. If a container uses a `subPath` mount, why should you not assume automatic Secret updates?
3. When an app does not call the Kubernetes API, should a ServiceAccount token be mounted?
4. If CI needs cloud access, how can short-lived workload/federated identity replace static keys?
5. Why does simply using Kubernetes Secrets not guarantee encryption at rest across all cluster configurations?
6. Define controls ensuring no tokens enter image history, Docker layers, or logs.
7. Test unauthorized data resource access using a mocked identity.
8. Record log redaction pass/fail without storing live tokens.
9. Assign owners for rotation and secret-exposure incidents.
10. Explain why `kubectl exec ... env` should not be used as a test.

### 53.3. Answers

Use fake fixtures; pick delivery per app architecture and resource owner, accounting for event-based rotation, token expiry, filesystem mount behavior, and API credentials. Never use production secrets in staging/CI. Disable automount when API access is unnecessary and keep IAM minimal.

### 53.4. PASS/FAIL

**PASS:** mock authorized call succeeds, unauthorized is denied, fake marker does not appear in logs/images, and rotation simulation proves the app reloads or reconnects as designed. **FAIL:** marker appears in logs or test requires reading live secrets.

## 54. Lab F — Image Trust, SBOM, and Digest-Based Policy Gates

> **Type:** synthetic data exercise; never pull images with real CVEs or use production signing keys.

### 54.1. Fixture

```yaml
# Synthetic scan/provenance data, not a Trivy/Grype schema.
release:
  repository: registry.example.invalid/app/web
  image_digest: sha256:<candidate-B>
  architecture: linux/amd64
  source_revision: git-example-commit
  sbom_subject: sha256:<candidate-B>
  signer_subject: protected-release-workflow
  provenance_subject: sha256:<candidate-B>
scanner:
  status: SUCCESS
  db_timestamp: "2026-12-14T00:00:00Z"
  components:
    - {name: libexample, version: "2.0.2"}
  findings: []
policy:
  approved_signer: protected-release-workflow
  require_sbom_subject_match: true
  require_scan_success: true
  block_unreviewed_critical: true
```

### 54.2. Tasks

1. Identify conditions sufficient for this artifact to be **considered for promotion**.
2. Change `sbom_subject` to digest A and evaluate the mismatch.
3. Change `scanner.status` to `ERROR` while keeping `findings: []`; does it PASS?
4. If the signer matches yet `source_revision` comes from an untrusted fork, is provenance trust sufficient?
5. Add platform `linux/arm64` lacking an SBOM/scan for that child; does the cluster-wide release pass?
6. Test a scenario with a critical finding having no fixed version and an expired exception.
7. Why does a signed artifact still need runtime Pod `imageID` verification?
8. Define a policy test when a mutable registry tag shifts target.

### 54.3. Answers

Fixture B satisfies surface conditions yet still requires cryptographic signature/provenance/DB/vendor advisory verification and functional tests with real tools prior to promotion. Digest mismatches and scanner errors are FAIL/HOLD; empty findings on a scan `ERROR` are **not** zero vulnerabilities. Missing arm64 evidence is HOLD for that platform.

### 54.4. PASS/FAIL

**PASS:** distinguishes artifact policy PASS, security/compliance evidence `UNKNOWN`, and runtime deployment PASS; never fabricates signature verification from mock YAML strings.

## 55. Lab G — Inspecting Injected Sidecars and Effective PodSpec

> **Type:** read-only inventory in an authorized lab namespace or using fixtures. Never patch real `MutatingWebhookConfiguration`s.

### 55.1. Logic Fixture

```text
Source deployment:
  app image = image B (approved)
  sidecars listed = none

Admitted Pod after mutation:
  app = image B (approved)
  mesh-proxy = image P-old (new CVE finding)
  init-network = image N (review needed)

Security dashboard from source YAML:
  1/1 app image compliant

Required effective Pod compliance:
  review B + P-old + N identities and applicable controls
```

### 55.2. Read-Only Metadata Commands

```bash
kubectl config current-context
kubectl -n baseline-lab get pods -o wide
kubectl -n baseline-lab get pod baseline-web-example \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.containers[*].name}{"\n"}{.spec.containers[*].image}{"\n"}{.status.containerStatuses[*].imageID}{"\n"}'
```

Pod name is illustrative only. Also read `spec.initContainers` and `status.initContainerStatuses` within granted permissions; never assume an `imageID` array matches the name array order. Some runtimes return a child manifest digest differing from the pinned index digest.

### 55.3. Tasks

1. Count how many real image artifacts exist inside the Pod.
2. Why might a source manifest check miss the injected proxy?
3. What source manages the proxy's patch version, and who owns it?
4. If `P-old` has a CVE, is app B still fully compliant?
5. Define admission/CI/runtime tests to prevent `P-old` from reappearing.
6. If an admission webhook changes configuration, how do you detect drift?
7. If a Pod has not started yet, `imageID` is empty: what do you record?
8. Does passing PSS Restricted prove the proxy has no CVEs?

### 55.4. Answers

Three artifacts need verification; the app Pod cannot be called fully supply-chain compliant while `P-old` is affected. Use effective admitted PodSpec + registry/SBOM + runtime `imageID`s, injector ownership, and post-update canaries.

### 55.5. PASS

Accurately records Pod UID/container name/desired/actual digest/platform/signer/CVE status; never bases conclusions on source YAML alone.
## 56. Lab H — CI Runner Isolation and Supply-Chain Threat Modeling

> **Type:** configuration tabletop. Do not use real untrusted scripts, mount the Docker socket, or use signing keys.

### 56.1. Two Runner Configurations

| Attribute | Runner A | Runner B |
|---|---|---|
| Lifecycle | Shared, persistent | Ephemeral job sandbox |
| Fork PR permissions | Registry push + signer | Read-only test artifacts |
| Credentials | Long-lived production token | Short-lived scoped identity |
| Docker socket | Host socket mounted | No host socket by default |
| Build cache | Shared across projects | Partitioned by trust source |
| Network | Any egress | Approved dependency mirrors |
| Release publish | Any branch | Protected review workflow |
| Evidence | Image tag only | Source commit, SBOM, digest, provenance |

### 56.2. Tasks

1. Identify at least 6 risks in Runner A.
2. Why is running as non-root inside a CI container insufficient when the host Docker socket is mounted?
3. Design roles for fork PR, protected release build, and production deployer.
4. Select test fixtures confirming fork PRs cannot obtain the signing identity.
5. Bind scanner/signer/provenance evidence to the exact image digest.
6. Check cache poisoning and dependency mirror trust.
7. Explain how to test that secrets do not leak into CI logs using fake tokens.
8. If B needs `privileged` to run an emulator, how should the exception be designed?
9. Who owns runner patches and OS/kernel vulnerabilities?
10. What is the credential revocation plan if a runner is compromised?

### 56.3. Answers

Runner B has a smaller blast radius when isolation is genuinely enforced, yet still requires builder patching, network/data controls, and code review. Fork PRs lack signer/production registry rights; an emulator exception belongs solely in a dedicated pool with scope/owner/expiry; host Docker sockets often grant broad host control and are therefore disabled by default.

### 56.4. PASS

Includes threat model, permission matrix, ALLOW/DENY test cases, credential rotation runbook, and evidence mappings; no need to execute an attack payload.

## 57. Lab I — Calculating Compliance Rates and Managing Time-Bound Exceptions

> **Type:** offline arithmetic exercise.

### 57.1. Synthetic Data

Out of 120 in-scope workloads in an organization:

```text
Verified compliant                 = 76
Verified noncompliant              = 17
Exception accepted (still deviates)= 11
Unknown / not tested               = 16
Total                              = 120
```

The confidential-data API group has 20 workloads, of which 4 are `UNKNOWN`. The Windows group has 8 workloads, 2 lacking verified image provenance. Five exceptions will expire within seven days.

### 57.2. Exercises

1. Calculate the **verified compliance rate**.
2. Calculate the unverified (`UNKNOWN`) and exception rates separately.
3. Why should the 11 exceptions not be added to "fully compliant"?
4. If the company reports `76/104` by dropping `UNKNOWN` from the denominator, what is the problem?
5. Propose how to split metrics across public/confidential/Windows/GPU.
6. For the 5 expiring exceptions, what must action owners do?
7. If a control is Linux-only, should Windows be `NOT APPLICABLE` or `UNKNOWN`?
8. Choose the `UNKNOWN` status rule when a scanner has no data.
9. Differing baseline versions across clusters make which metric hard to compare?
10. Set an internal SLO for closing critical gaps without claiming it as an industry-wide standard.

### 57.3. Answers

- Verified compliant = `76/120 ≈ 63.3%`.
- Noncompliant = `17/120 ≈ 14.2%`.
- Exceptions accepted = `11/120 ≈ 9.2%`.
- Unknown = `16/120 ≈ 13.3%`.
- Dropping `UNKNOWN` from the denominator to report `76/104 ≈ 73.1%` **inflates coverage**.
- The 5 expiring exceptions must be reviewed/remediated/escalated, never auto-renewed indefinitely.
- Windows can mark a Linux-only control `NOT APPLICABLE` if OS is proven, yet missing Windows-specific verification is `UNKNOWN`.

### 57.4. PASS

Learners do not conflate verified compliant with exceptions and unknowns, use a denominator from an independent inventory, and assign owners to every gap.

## 58. Lab J — Governance Drill: New Baseline Affecting Apps, CI, and Node Agents

> **Type:** end-to-end tabletop with decision table and evidence. Do not alter production, run exploits, or execute root host commands.

### 58.1. Scenario

The organization is upgrading `Baseline-v1` to `Baseline-v2`. Changes include requiring `readOnlyRootFilesystem` for Linux apps, signed image provenance in production, egress restrictions, and runtime identity checks. Five issues emerge:

- The `checkout` API in staging fails to write cache under `/tmp`.
- A node security DaemonSet needing `hostPID` and host mounts is blocked by the Restricted app policy due to sharing a namespace.
- A fork PR CI builder uses long-lived registry credentials and the host Docker socket; the new policy DENIES it.
- A major public API app has a signed image, yet its injected sidecar has not been scanned.
- GPU nodes lack runtime monitoring; Windows workloads lack Linux seccomp yet still have equivalent security controls needing assessment.

### 58.2. Team Roles

- Security governance: catalog/control IDs, exception owner.
- Platform: namespace PSS/PSA, CNI, RBAC, node agents, Pod mutation.
- App team: cache paths, images, workloads.
- Build team: CI runner isolation, SBOM/provenance.
- SRE: rollout/rollback, SLOs, canary pools.
- SOC: monitoring coverage, detection canaries.
- Auditor: independent evidence/exception checks.

### 58.3. Drill Procedure

1. Freeze policy catalog version and expected applicable controls.
2. Inventory workloads by type, environment, OS, and data risk.
3. Separate app/agent namespaces and evaluate the host-level exception.
4. Fix app cache via a bounded scratch volume; do not enable root.
5. Isolate CI fork jobs; remove Docker socket and production signer.
6. Pin/verify app and injected sidecar image digests.
7. Resolve CNI/egress policy paths, DNS, DB, and API endpoints.
8. Windows control mappings: `NOT APPLICABLE` for Linux-only, yet test the Windows profile.
9. GPU sensor support/taint troubleshooting + independent coverage status.
10. Run CI policy positive/negative tests on fixtures.
11. Run staging admission dry-run and functional canaries.
12. Simulate denied privileged app images and unsigned sources.
13. Evaluate app/DB/queue SLOs, image pulls, and affected controller rollouts.
14. Review exceptions by exact subject/owner/expiry.
15. Define production rollout cohorts and stop conditions.
16. Collect actual Pod UID/Node/container `imageID` inventory.
17. Compute compliant/noncompliant/exception/unknown per cohort.
18. Test runtime canary event→alert pipeline for high-risk scenarios.
19. Decide GO/HOLD and rollback policy plan without loosening general security.
20. Store evidence, change IDs, owners, and remediation deadlines.

### 58.4. Sample Decision

**HOLD** full production enforcement if the CI protected signer is exposed, app cache crashes, or sensitive GPU cohort monitoring is `UNKNOWN`. **Controlled GO** is possible for namespaces/canaries passing all applicable MUST controls alongside separate risk reviews for system agents.

### 58.5. Expected Evidence

```text
Baseline catalog version and changed control IDs
Workload owner/type/environment/OS/data risk inventory
Application reference manifests + CI policy results
PSS/PSA namespace labels and actual admission evidence
Image digest/SBOM/scan/signer/provenance reports
RBAC/ServiceAccount and secret handling tests
NetworkPolicy/CNI connectivity positive/negative tests
GPU/Windows platform-specific coverage and limitations
Exception subject/scope/approver/expiry and mitigations
Actual Pod UID/node/container/imageID per cohort
Runtime monitoring canary outcomes and alert delivery
Application SLO, readiness and rollout/rollback readiness
Compliance numerator/denominator and unknowns
Decision GO/HOLD, reviewer and evidence references
```

### 58.6. Scoring

- **PASS:** accurate classification, no app elevated to `privileged`, end-to-end evidence across CI→admission→runtime, no app regressions, narrow exceptions, unknowns recorded, GO/HOLD signed off by an approver.
- **HOLD:** missing scanner/signature, Windows/GPU cohorts unverified, CNI not enforcing, or policy interactions untested.
- **BLOCK:** requests to disable production-wide admission, grant `cluster-admin` to CI forks, or broadly mount the host Docker socket without isolation.
- **FOLLOW-UP:** controlled exceptions with deadlines and owners; never count accepted exceptions as fully compliant.

### 58.7. Lesson

Governance is not "publish one Restricted YAML and call it done." A baseline works only when app, platform, CI, IAM, data owners, and security teams jointly prove the controls matching **workload type + environment + risk level**.
## 59. Acceptance Checklist: Classification, Pods, and Separation of Duties

### 59.1. Scope and Owners

- [ ] Workload list comes from an independent inventory, not just a policy dashboard.
- [ ] Every workload has an owner/team, namespace, cluster/region, and environment.
- [ ] Workload type is classified as API, batch, stateful, init, sidecar, CI, agent, GPU, Windows, or sandbox.
- [ ] OS/architecture/`runtimeClass`/CRI node compatibility is accurately recorded.
- [ ] Data classification, internet exposure, and tenancy trust tier are approved.
- [ ] Every workload maps to baseline control IDs and versions.
- [ ] Risk overlays for public/confidential/multi-tenant/regulated are not omitted.
- [ ] Unsupported/unknown/not-tested cases are not counted as compliant.
- [ ] Service owner and security reviewer exist to handle exceptions.
- [ ] Self-labeling as low-risk to dodge enforced profiles is disallowed.

### 59.2. Kubernetes Namespace and Pod Security

- [ ] Namespace PSA enforce/warn/audit labels match target PSS and version.
- [ ] Linux apps run non-root/non-privileged per profile and compatibility.
- [ ] `allowPrivilegeEscalation: false` is verified for Linux apps.
- [ ] Linux capabilities drop ALL and seccomp fits where applicable.
- [ ] No unapproved `hostPID`/`hostIPC`/`hostNetwork`/`hostPath`.
- [ ] `readOnlyRootFilesystem` aligns with org policy, with writable paths managed.
- [ ] Volume/UID/GID/`fsGroup`/CSI ownership is tested.
- [ ] Docker/CRI sockets are not mounted into apps or untrusted CI by default.
- [ ] CPU/memory/ephemeral storage requests/limits match workload SLOs.
- [ ] Startup/readiness/liveness probes fit workload type rather than misapplying to Jobs/databases.
- [ ] Init containers, sidecars, and injected containers are checked per image/privilege.
- [ ] Host-level agents sit in platform namespaces with narrow exceptions.
- [ ] DaemonSet node placement is checked against an independent Node inventory.
- [ ] Windows HostProcess and Linux-specific controls have separate applicability.
- [ ] GPU device access goes through approved plugins/node pools; no arbitrary host device mounts.
- [ ] Untrusted tenant code runs in risk-appropriate sandboxes/`RuntimeClass`es.

### 59.3. Identity and Secrets

- [ ] Apps not calling the Kubernetes API set `automountServiceAccountToken: false`.
- [ ] Workloads needing the API have dedicated SAs with minimal RBAC verbs/resources.
- [ ] No `cluster-admin` or default `get`/`list` Secrets for apps.
- [ ] Impersonation/break-glass is granted only with approval/timeboxing.
- [ ] Cloud workload identity is resource-scoped, with no shared static keys.
- [ ] Dev/test/staging never use production secrets or unapproved customer datasets.
- [ ] Secret injection/rotation and app reload semantics are tested.
- [ ] No secrets in Dockerfiles, image layers, logs, or command arguments.
- [ ] CI signer/registry identities are restricted to protected workflows.
- [ ] Emergency credentials are revoked/rotated post-incident as needed.

### 59.4. Network, Data, and Telemetry

- [ ] CNI genuinely enforces policies; default-deny is tested safely.
- [ ] DNS/DB/external dependencies have explicit allows per trust model.
- [ ] No allow-all egress without risk review.
- [ ] mTLS/app authorization is used where policy requires, never replaced by labels.
- [ ] Network policies are inventoried as a whole due to additive semantics.
- [ ] Confidential data logs/traces are minimized/redacted.
- [ ] Runtime sensors cover appropriate platform cohorts.
- [ ] Synthetic detection event→collector→alert is tested end-to-end as needed.
- [ ] Windows/GPU/sandbox blind spots have owners and compensating controls.
- [ ] Incident evidence store has RBAC, retention, UTC timestamps, and auditing.

### 59.5. Exception Approval

- [ ] Every exception links to a control ID and exact subject/workload.
- [ ] Owner, approver, reason, scope, expiry, and mitigations are recorded.
- [ ] Exceptions cannot bleed into other namespaces/clusters/digests.
- [ ] Wildcard privileged permissions are never auto-renewed.
- [ ] Expiring exceptions trigger alerts and have remediation owners.
- [ ] Security posture reports separate exceptions from fully compliant workloads.
- [ ] Policy upgrades/reviews maintain changelogs and version pinning.
- [ ] Policy rollback capability is verified without reopening old CVEs.

## 60. CI/CD and Release Gates Checklist by Workload/Environment

### 60.1. Image and Build Assurance

- [ ] Base images come from trusted registries with exact input digests.
- [ ] Dependency versions/lockfiles are checked and have patch owners.
- [ ] Build runners are isolated by PR trust without exposing credentials.
- [ ] Untrusted PRs lack production signer/deployer identities.
- [ ] CI cache isolation and protected source reviews are active.
- [ ] Final image output has an immutable OCI digest.
- [ ] SBOM is generated and bound to the subject digest.
- [ ] Scanner reports include version/DB timestamp and package coverage.
- [ ] No unreviewed critical findings per published policy.
- [ ] VEX/exceptions have evidence/expiry/scope.
- [ ] Signatures and provenance verify trusted signer/source/builder.
- [ ] Multi-platform images have SBOM/scans/tests per child manifest when needed.
- [ ] Image artifacts contain no embedded keys/tokens/PII.
- [ ] Registry publish/promote occurs only via authorized identities.
- [ ] Image lifecycle retention preserves needed rollbacks/evidence.

### 60.2. Manifest and Admission Gates

- [ ] Helm/Kustomize renders the right overlay for dev/test/staging/prod.
- [ ] Effective image references in Pod templates are pinned when required by tier.
- [ ] Non-root, capabilities, seccomp, and no escalation are validated where applicable.
- [ ] `readOnlyRootFilesystem`/volume policies are tested with app fixtures.
- [ ] PSS/PSA enforce and org policy rules are tested separately.
- [ ] Negative tests cover privileged, `hostPath`, and unsigned/unapproved images.
- [ ] RBAC negative controls cover unauthorized API resources.
- [ ] NetworkPolicy connectivity tests verify DNS and dependencies.
- [ ] Sidecar mutations and `initContainers` are not dropped from scan inventories.
- [ ] Dry-run results are not mistaken for runtime success.
- [ ] Scanner errors/missing SBOMs/signer verification failures never turn into PASS.
- [ ] CI rule changes undergo PR review, unit tests, staging canary, and rollback.
- [ ] Admission availability/`failurePolicy` is reviewed and tested.
- [ ] Policy v2 rollout has owner, scope, and stop conditions.

### 60.3. Release and Runtime

- [ ] Approved image digest in production deployment matches the verified artifact.
- [ ] Actual Pod `imageID` maps index/child manifest per platform.
- [ ] Old vulnerable Pods, CronJob templates, and StatefulSet ordinals are checked.
- [ ] Canary health/SLO and application contracts hold during release.
- [ ] Security monitoring/rule versions are active and do not drop critical events.
- [ ] Rollback candidates are re-scanned with current vulnerability intelligence.
- [ ] No unreviewed rollbacks to root/privileged/unsigned vulnerable artifacts.
- [ ] Owner signs off acceptance and evidence is reproducible.

## 61. Operations and Periodic Compliance Reporting Checklist

### 61.1. Daily/Weekly Checks (Suggested, Based on Risk/SLO)

- [ ] New workloads lacking owners/profiles are blocked or routed to review.
- [ ] Known-bad unsigned digests are rejected within production policy scope.
- [ ] Admission denials/unknowns have triage tickets and owners.
- [ ] Expired/expiring exceptions are processed through workflow.
- [ ] Re-scan deployed digests and map new CVEs to workload owners.
- [ ] System agents/CI runners are patched on OS/kernel/runtime cadence.
- [ ] Runtime sensor health/capture drops/alert delivery are monitored.
- [ ] Network egress controls remain enforced after CNI upgrades.
- [ ] Secrets rotation events cause no outages/app regressions.
- [ ] Platform version/kernel/GPU driver changes trigger re-tests.
- [ ] Image registry retention preserves OCI artifacts needed for rollback.
- [ ] No privileged/debug permissions persist past expiry.

### 61.2. Monthly/Quarterly Reviews (Example Internal Cadence)

- [ ] Verified compliance rate is calculated over the entire in-scope inventory.
- [ ] Noncompliant, accepted exceptions, unknown, and not applicable are reported separately.
- [ ] Figures are segmented by OS, container type, environment, and data tier.
- [ ] Critical gaps have deadlines and escalation rather than hiding in aggregates.
- [ ] Profiles generating excessive exceptions are redesigned with evidence.
- [ ] Canary/negative policy tests are re-run after releases.
- [ ] Review stale namespaces/unowned Pods/abandoned ServiceAccounts.
- [ ] Check changes to threat models, vendor support, and control catalog.
- [ ] Audit evidence privacy/retention matches policy.
- [ ] Incident lessons learned become new controls/tests.
- [ ] Decision records log GO/HOLD/EXCEPTION and approvers.
- [ ] Never report "100% compliant" just because a policy dashboard misses unscheduled nodes.

### 61.3. When Must a Finding Not Be Closed?

If the scanner lacks data, `imageID` cannot be read, effective PodSpec is unverified, CNI does not enforce, workload owner is unknown, or an exception has expired, the finding must stay `HOLD`/`OPEN`/`UNKNOWN` per policy. A green dashboard screenshot is no substitute for evidence.
## 62. Auditable Baseline/Security Governance Record Template

```text
BASELINE-COMPLIANCE-REVIEW-ID:
Service / owner / business criticality:
Module/service context:
Cluster / region / namespace:
Environment (dev/test/staging/prod):
Workload type and approved class:
OS / architecture / kernel / CRI / runtimeClass:
Data classification and tenancy tier:
Internet / internal network exposure:
Workload identity / ServiceAccount:
Approved control catalog version:
Universal baseline control IDs:
Workload-specific profile/version:
Environment overlay/version:
Risk overlay IDs and rationale:
Current namespace PSS enforce/warn/audit labels and versions:
Admitted PodSpec and effective securityContext:
Linux process UID / capabilities / seccomp evidence (if applicable):
Windows-specific control evidence (if applicable):
Host access/privileged reason (if applicable):
Init/sidecar injection and image inventory:
Controller kind / ownerReferences / Pod UID:
Registry/repository and OCI index digest:
Platform child manifest digests:
Image signature/signer verification and provenance:
SBOM subject digest and scanner/version/DB timestamp:
High/critical findings and patch status:
Kubernetes API RBAC and ServiceAccount token mount:
Cloud workload identity scope:
Secrets delivery/rotation and redaction tests:
NetworkPolicy/CNI enforcement/egress connectivity evidence:
Resource requests/limits, health and scaling:
PVC/data protection/backup test evidence:
CI policy/test fixture version and results:
Admission positive/negative tests:
Runtime Pod container imageIDs / Node class:
Runtime monitoring coverage/canary results:
Release GitOps commit/Helm revision:
Observed SLO and security regression monitoring:
Applicable MUST controls total:
Verified compliant controls:
Noncompliant control IDs:
Unknown/not tested control IDs:
NOT APPLICABLE controls with justifications:
Exception IDs, exact scope/approver/expiry:
Residual risk and compensating controls:
Required remediation and accountable owner:
GO/HOLD/EXCEPTION_ACCEPTED decision:
Reviewer, review timestamp UTC:
Evidence store reference/checksums:
Data privacy classification/retention:
Next review/date and re-test triggers:
```

### 62.1. Preserving Records Without Copying Secrets

Never paste actual tokens, Kubernetes Secret data, full `/proc/environ`, customer payloads, or raw forensic dumps into the form. Use references to an evidence store with RBAC/retention and access auditing. When verifying rotation, use metadata/auth outcomes or sanitized test records.

### 62.2. Moving From FAIL to VERIFIED

For example, control `L-01` FAILS because an app runs as UID 0. The developer updates the Dockerfile/PodSpec to non-root, runs positive/negative tests, records the source change/CI run, staging canary, and actual Pod UID evidence. The reviewer changes the status only after matching tests PASS, not merely upon PR merge.

### 62.3. Executive Reporting

A strong summary presents the verified compliance numerator/denominator, high-risk violations, exception age, unknown cohorts, service impact, and owners/due dates. Never use a single aggregate score to mask missing Windows/GPU/privileged-agent coverage.

### 62.4. Difference Between a Record and an Admission Policy

A governance record explains why an app belongs to `restricted` or why an exception was granted. Yet it does not itself enforce the Kubernetes API. Live CI/admission/runtime must independently verify policy versions and implementations.

## 63. Self-Assessment Questions with Answers

**Q1.** Why not use one Pod manifest for APIs, databases, CI builders, and node sensors?  
**Answer:** Each workload type has distinct trust boundaries, storage/network/host capabilities, and availability constraints. Use a universal floor + conditional profiles + overlays.

**Q2.** Does a minimum baseline mean accepting the lowest security?  
**Answer:** No; it is an enforceable, measurable floor, and risk overlays raise requirements according to data/exposure.

**Q3.** How do PSS Privileged/Baseline/Restricted differ from PSA?  
**Answer:** PSS defines Pod security levels; PSA enforces/audits/warns via admission using namespace configurations.

**Q4.** Does a Pod label `security=restricted` trigger PSA enforcement?  
**Answer:** No; PSA relies primarily on namespace labels/admission config and does not treat app labels as a policy trust source.

**Q5.** Does PSS Restricted require `readOnlyRootFilesystem: true`?  
**Answer:** Not as a core PSS Restricted requirement; organizations can enforce it additionally via policy.

**Q6.** Why not downgrade an application namespace to PSS Privileged for a single eBPF agent?  
**Answer:** It relaxes Pod protection for every app in the namespace; the agent belongs in a platform-owned namespace with a minimal exception.

**Q7.** Are `runAsNonRoot` and `allowPrivilegeEscalation=false` enough to protect an app?  
**Answer:** No; image CVEs, IAM, networking, secret exposure, runtime, and host risks remain.

**Q8.** Why can't Linux seccomp/capabilities be applied verbatim to Windows?  
**Answer:** OS security semantics differ; Windows profiles must use appropriate controls and mark Linux-only requirements `NOT APPLICABLE` with evidence.

**Q9.** Why do GPU nodes need two kinds of patching?  
**Answer:** Container user-space dependencies and node kernels/drivers/firmware have separate lifecycles.

**Q10.** Should a CI job from an untrusted fork receive a production signing token?  
**Answer:** No; test untrusted code in an isolated sandbox/runner, reserving protected release identities for trusted workflows.

**Q11.** Why is mounting the host Docker socket inside a builder container risky?  
**Answer:** It often lets the container control the Docker daemon/host with broad privileges, bypassing the process's non-root `securityContext`.

**Q12.** Must a sidecar injected after Helm rendering be scanned?  
**Answer:** Yes; inspect the effective PodSpec and all actual container images, not only source manifests.

**Q13.** Why must a CronJob's `jobTemplate` be inspected even when no Pod is currently running?  
**Answer:** Future runs can spawn violating images/SAs/`securityContext`s, so an active-Pod-only inventory is insufficient.

**Q14.** Does a default-deny NetworkPolicy automatically block traffic on every Kubernetes cluster?  
**Answer:** Only when the network plugin enforces those semantics; test connectivity and inventory all allow policies.

**Q15.** Can FQDN allow rules be written directly in standard Kubernetes NetworkPolicy?  
**Answer:** Not in the core API; use an approved, tested egress gateway or appropriate CNI extension.

**Q16.** Why is `automountServiceAccountToken=false` important for apps not calling the K8s API?  
**Answer:** It removes a credential an attacker could abuse post-compromise; it does not replace RBAC review.

**Q17.** Does a Role granting only `get configmaps/app-settings` block `list secrets` if the SA has another ClusterRoleBinding?  
**Answer:** Not necessarily; RBAC grants are additive, so inspect effective permissions.

**Q18.** Do Secrets injected via `env` automatically update inside a running process when the Kubernetes Secret changes?  
**Answer:** No; process environments do not auto-update, requiring restart/reload designs or another appropriate delivery mechanism.

**Q19.** Why avoid logging Secret values to verify rotation?  
**Answer:** It exposes credentials. Use fake fixtures, status/metadata, and authorized auth outcomes.

**Q20.** How do SBOM, scanning, signature, and provenance differ?  
**Answer:** SBOM lists components; scanning checks advisories; signature verifies artifact origin/integrity; provenance describes the source/build chain. They complement each other.

**Q21.** Is a signed image guaranteed to have no CVEs?  
**Answer:** No. Signatures do not replace vulnerability intelligence, patching, or runtime verification.

**Q22.** CI scanner reports ERROR with empty findings: compliant?  
**Answer:** No; `UNKNOWN`/`FAIL`—never turn a scanner error into zero vulnerabilities.

**Q23.** Why can literal comparison of an OCI index digest against Pod `imageID` cause false failures?  
**Answer:** `imageID` may report the platform child manifest digest or CRI-specific format, requiring normalization and mapping.

**Q24.** Does admission PASS prove an application Pod is running the right image?  
**Answer:** No; verify actual Pod container `imageID`, readiness/health, and runtime state.

**Q25.** Is an approved exception compliant?  
**Answer:** Not under verified fully compliant; report `EXCEPTION_ACCEPTED` separately with expiry and risk controls.

**Q26.** Why not remove `UNKNOWN` from the compliance denominator?  
**Answer:** It artificially inflates rates and hides coverage gaps, especially unmonitored nodes/OSes/workloads.

**Q27.** Out of 120 workloads, 76 are verified compliant—what is the rate?  
**Answer:** `76/120 ≈ 63.3%`; exceptions/unknowns must never be added into the numerator.

**Q28.** In what ways should production and staging differ?  
**Answer:** Real secrets/data must be isolated; core policy mechanics, platform behavior, and admission/`securityContext` should match so tests stay meaningful.

**Q29.** When a new policy crashes an app due to read-only root, how should it be handled?  
**Answer:** Diagnose writable paths/UID, use bounded scratch/PVCs properly, and test in staging; never default to `privileged`.

**Q30.** What are the GO criteria for a new baseline version?  
**Answer:** Applicable MUST controls verified per cohort, negative tests PASS, runtime image/permissions/network evidence, no SLO regressions, narrow exceptions, clear review/rollback owners, and zero critical unknown gaps.
## 64. Key Terms

- **Security baseline:** verifiable minimum set of controls for an asset/workload group.
- **Universal baseline:** broadly applicable requirements such as ownership, image trust, evidence, and least privilege.
- **Workload profile:** control set tailored to container type, e.g., app, Job, sidecar, agent.
- **Environment overlay:** additional requirements for dev/test/staging/prod.
- **Risk overlay:** requirements driven by Internet exposure, data sensitivity, multi-tenancy, or regulatory obligations.
- **Control catalog:** standardized list of control IDs, applicability, severity, owners, and evidence.
- **MUST/SHOULD/CONDITIONAL:** mandatory or conditional requirement levels defined in the catalog.
- **PSS — Pod Security Standards:** standard defining Privileged, Baseline, and Restricted levels for Pod security.
- **PSA — Pod Security Admission:** admission controller using namespace policy to enforce/warn/audit PSS.
- **Privileged:** mode/config granting very high host-level permissions, requiring tight restriction.
- **Capabilities:** Linux process privilege units, distinct from container root/non-root.
- **seccomp:** Linux mechanism restricting system calls via a profile.
- **RuntimeDefault:** default seccomp profile provided by the runtime when configured.
- **runAsNonRoot:** Kubernetes policy/runtime check requiring a non-root container user.
- **allowPrivilegeEscalation:** setting restricting specific Linux exec privilege-elevation paths.
- **readOnlyRootFilesystem:** mounts container root filesystem read-only; does not itself govern writable volumes.
- **hostPath/hostPID/hostNetwork:** mechanisms allowing a Pod to access host paths/namespaces; increase blast radius when unneeded.
- **ServiceAccount:** Kubernetes identity for Pods and API integrations.
- **RBAC:** permissions of subjects over verbs/resources in the Kubernetes API.
- **automountServiceAccountToken:** option to auto-mount API credentials into a Pod when needed.
- **Workload identity:** binding identity to workloads instead of static user credentials.
- **Least privilege:** granting only permissions and data actually required for a task.
- **NetworkPolicy:** Kubernetes API for network ingress/egress rules when enforced by a CNI.
- **CNI:** networking framework/plugin; policy support depends on implementation.
- **mTLS:** mutual TLS authentication for service connections when configured with proper trust.
- **SBOM:** list of software components in an artifact under standards like SPDX/CycloneDX.
- **Vulnerability scanning:** identifying findings based on package/artifact inventory and advisory DBs.
- **VEX:** justified statement of affected/not-affected status for a vulnerability.
- **OCI manifest/index:** artifact description and collection of platform child manifests.
- **Image digest:** content-addressed identity of an image manifest/index.
- **Mutable tag:** reference name that can be repointed to a different artifact digest.
- **Provenance:** source/builder/input metadata bound to an output artifact.
- **Signature/attestation:** proof of identity/integrity or signed claims attached to an artifact.
- **Supply-chain gate:** CI/registry/admission check on artifact trust and origin.
- **Admission controller:** logic validating/mutating API requests before persistence.
- **Fail-open/fail-closed:** system behavior when a control cannot reach a decision, per configuration.
- **Effective PodSpec:** Pod configuration after admission mutations and defaulting.
- **DaemonSet:** controller placing Pods on selected nodes, commonly used for system agents.
- **Init container:** container preparing state prior to application containers.
- **Sidecar:** auxiliary container sharing a Pod to support proxying/logging/telemetry.
- **HostProcess:** Windows Pod type with host-level access, requiring platform security review.
- **RuntimeClass:** Kubernetes abstraction selecting runtime configuration for a Pod.
- **GPU device plugin:** mechanism exposing accelerator resources to scheduler/runtime.
- **CSI:** storage interface/driver for volume integration.
- **PVC:** persistent volume claim for workload storage.
- **fsGroup:** volume-related Pod group-ownership security setting with driver/platform-dependent semantics.
- **Trust tier:** segmentation of trust levels and permitted access across workloads/nodes.
- **Data classification:** categorization of data sensitivity and retention/access policies.
- **JIT/break-glass:** short-lived, audited, approved privileged access.
- **Exception:** accepted deviation with owner, scope, expiry, and mitigations.
- **Compensating control:** measure reducing residual risk when a primary requirement is unmet.
- **Continuous compliance:** monitoring controls over time rather than only on audit day.
- **Policy-as-code:** versioned, reviewed, tested, automated, and rollback-capable rules.
- **Runtime verification:** reconciling actual image identity/Pod state against approved artifacts.
- **False assurance:** concluding security without sufficient evidence, e.g., Ready Pods = compliant.
- **Cohort:** workload/node group segmented by OS, tier, environment, risk, and owner.
- **Coverage denominator:** proper denominator from an independent inventory for compliance-rate metrics.
- **SLO:** measurable service objective, including monitoring/availability where designed.
- **Evidence chain:** linkage across source→build→registry→admission→Pod→runtime→audit.
- **Chain-of-custody:** managing forensic evidence by source, timestamp, and access history.
- **Defense in depth:** combining multiple preventive, detective, and responsive layers.

## 65. Official Technical Documentation and Version-Specific References

The URLs below are references for verifying semantics **against your actual Kubernetes/CRI/CNI/container runtime and policy tools**. All `example.invalid` YAMLs, control IDs, SLOs, pass rates, and scanner fixtures in this lesson are illustrative; no specific production cluster data is asserted.

### 65.1. Kubernetes Security and Policies

- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Pod Security Admission labels: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Managing ServiceAccount tokens: https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Dynamic Admission Control: https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/
- Kubernetes — Auditing: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — RuntimeClass: https://kubernetes.io/docs/concepts/containers/runtime-class/
- Kubernetes — Windows containers: https://kubernetes.io/docs/concepts/windows/intro/
- Kubernetes — Windows HostProcess: https://kubernetes.io/docs/tasks/configure-pod-container/create-hostprocess-pod/
- Kubernetes — Device Plugins: https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/

### 65.2. Kubernetes Controllers and Operations

- Kubernetes — Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes — StatefulSets: https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/
- Kubernetes — DaemonSet: https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/
- Kubernetes — Jobs: https://kubernetes.io/docs/concepts/workloads/controllers/job/
- Kubernetes — CronJobs: https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
- Kubernetes — Init Containers: https://kubernetes.io/docs/concepts/workloads/pods/init-containers/
- Kubernetes — Sidecar Containers: https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes — Pod Lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes — Liveness/Readiness/Startup Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes — Resource management: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/

### 65.3. Build, Provenance, Supply Chain, and Governance

- OCI Image Specification: https://github.com/opencontainers/image-spec
- OCI Distribution Specification: https://github.com/opencontainers/distribution-spec
- Dockerfile building best practices: https://docs.docker.com/build/building/best-practices/
- Docker Build cache: https://docs.docker.com/build/cache/
- SLSA supply-chain specification: https://slsa.dev/spec/
- in-toto attestation: https://in-toto.io/
- Sigstore/Cosign documentation: https://docs.sigstore.dev/cosign/
- SPDX software bill of materials: https://spdx.dev/
- CycloneDX SBOM standard: https://cyclonedx.org/
- OpenVEX vulnerability exploitability exchange: https://openvex.dev/
- Trivy container scanning: https://trivy.dev/
- Grype vulnerability scanner: https://github.com/anchore/grype
- NIST SP 800-190 — Application Container Security Guide: https://csrc.nist.gov/pubs/sp/800/190/final
- NIST SP 800-40 Rev. 4 — Enterprise Patch Management Planning: https://csrc.nist.gov/pubs/sp/800/40/r4/final
- CISA — Kubernetes Hardening Guidance: https://www.cisa.gov/resources-tools/resources/kubernetes-hardening-guidance

### 65.4. How to Read Documentation

When upstream docs change, never project rules/behavior from another version onto a running cluster. Always confirm current policy versions, PSS scope/OS exceptions, network plugin implementations, registry identity schemes, workload/runtime characteristics, and data governance requirements.

## 66. Summary: A Good Baseline Must Be **Fit-for-Purpose, Enforceable, and Verifiable**

Container security governance is not choosing one YAML template and forcing every Pod into it. App APIs, batch workers, databases, sidecars, CI builders, eBPF node sensors, GPU jobs, and Windows containers **do not share the same technical limits or risks**. Yet all require owners, trusted image sources, identity/data controls, and runtime evidence.

Ten principles to remember:

1. **Classify before enforcing:** workload type, environment, OS/runtime, and data/exposure tier determine applicable controls.
2. **Maintain a common floor:** ownership, image provenance, SBOM/scan, identity, least privilege, patch/incident governance.
3. **Apply class-appropriate profiles:** Linux Restricted for compatible apps; privileged platform agents separated by namespace with narrow exceptions.
4. **Do not confuse PSS with all security measures:** NetworkPolicy, secrets/IAM, image trust, read-only root, and runtime monitoring need separate policies.
5. **Test staging like production:** separate non-prod credentials/data while matching policy mechanics and runtime compatibility.
6. **Treat CI as a trust boundary:** untrusted PRs lack signing keys, production registry push, or default host Docker sockets.
7. **Embed the baseline into pipelines:** positive/negative fixtures, admission tests, current scanner data, immutable digests, canary, and rollback plans.
8. **Measure reality rather than labels:** effective PodSpec, actual `imageID`, Node/platform cohorts, RBAC, CNI connectivity, and detection canaries.
9. **Exceptions do not erase violations:** scope, owner, approver, expiry, mitigations, and remediation target must be explicit.
10. **Never hide unknowns:** independent compliance numerator/denominator, separating noncompliant, exception, `NOT APPLICABLE`, and `UNKNOWN`—never claim 100% when evidence is missing.

### 66.1. Accountability Chain

```mermaid
flowchart LR
    Classify["Approved workload + environment + risk classification"]
    Catalog["Versioned controls and exception rules"]
    Build["Trusted image/SBOM/scan/provenance"]
    CI["CI policy positive/negative tests"]
    Admit["Kubernetes authorization + admission"]
    Runtime["Actual Pod/container identity and behavior"]
    Verify["Evidence, SLO, coverage, exceptions"]
    Improve["Patch, review, improve baseline"]
    Classify --> Catalog --> Build --> CI --> Admit --> Runtime --> Verify --> Improve
    Improve --> Catalog
```

### 66.2. Closing Confirmation Question

**What type is this container, which environment is it in, what data does it process, which control IDs must it meet, who owns its exceptions, and what evidence proves the live running Pod actually meets the standard?** If any of those questions remains unanswered, the accurate status is pending verification, not compliant.

**Core message:** A minimum baseline by container type and environment delivers value when it turns security requirements into **reasoned profiles, tested policies, provenance-backed releases, observable enforcement, and auditable records**, while preserving availability and clear ownership for every exception.
