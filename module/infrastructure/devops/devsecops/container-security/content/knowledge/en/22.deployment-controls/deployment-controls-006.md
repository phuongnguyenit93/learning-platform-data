# Blocking Privileged Configurations and Unapproved Mounts

> **Chapter:** Deployment Controls  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** From image design, vulnerability scanning, SBOMs, and image signing/distribution to runtime protection, a container is only secure when its deployment configuration is also controlled. A scanned, signed image can still become a node entry point if the Pod runs `privileged`, shares host namespaces, mounts the container runtime socket, or attaches volumes containing data the application is not authorized to access.

## Learning Objectives

After this lesson, learners can:

1. Identify deployment settings risking privilege escalation: `privileged`, excessive Linux capabilities, `allowPrivilegeEscalation`, `hostPID`, `hostIPC`, `hostNetwork`, `hostPath`, runtime sockets, host devices, and certain volume setups.
2. Distinguish **runtime risk** from **storage access permissions**; understand why read-only mounts do not make data strictly immutable and why a PVC can still violate authorization.
3. Use **Pod Security Standards (PSS)** and **Pod Security Admission (PSA)** to block common dangerous configurations while understanding PSA's limits regarding approved PVC/Secret/CSI lists and internal policies.
4. Separate controls at **pull requests/CI**, **GitOps**, **API admission**, and **runtime auditing**; avoid treating a single linter or dry-run as sufficient.
5. Describe deny-by-default policies and allowlists scoped by workload identity, namespace, volume type, resource name, mount path, read-only mode, and exception expiry.
6. Practice policy testing with YAML files, a `kind` Kubernetes sandbox, server dry-runs, and positive/negative cases, observing denial evidence without running a live privileged Pod.
7. Design exception workflows, phased audit→enforce policy rollouts, drift/incident checks, and effectiveness metrics.

**Safety Convention:** All commands altering namespaces/policies/Pods in this lesson run strictly on a **user-created `kind` cluster** or approved test environment. Malicious manifests are used solely for **static inspection or `--dry-run=server`**, never applied live. Never mount host paths holding real data, Docker/containerd sockets, cloud credentials, or enterprise Secrets into any lab container.

## 1. Why Is Deployment Policy a Critical "Final Gate"?

CI can generate SBOMs, verify image digests, and check signatures, yet **PodSpec** dictates how that image interacts with the node, kernel, network, and storage. For instance, an ordinary process needing only to serve HTTP on port 8080 could be configured with:

- `securityContext.privileged: true`: grants host privileges vastly exceeding requirements.
- `capabilities.add: ["SYS_ADMIN"]`: adds a Linux capability with massive scope.
- `hostPID: true` or `hostNetwork: true`: shares host namespaces.
- `volumes[].hostPath`: exposes node files or devices inside the container.
- Bind-mounting `/var/run/docker.sock` or similar runtime sockets: provides a daemon/runtime control channel when socket permissions allow.
- A PVC/Secret/projected volume outside the workload's authorization: can leak or corrupt data even without `hostPath`.

Risk is not just "someone mistyped YAML"; an attacker compromising Helm values, a GitOps repo, a CI service account, or Kubernetes RBAC can weaponize Pod configuration to escalate impact.

~~~mermaid
flowchart LR
    G["Git / PR / Helm values"] --> CI["CI: render + scan manifest"]
    CI --> R["Registry: image digest + signature"]
    R --> AP["Kubernetes API admission"]
    AP -->|ALLOW| K["Kubelet + container runtime"]
    AP -->|DENY| D["Return violation reason"]
    K --> N["Node/kernel/network/storage"]
    AUD["Audit runtime & config drift"] --> AP
    AUD --> K
~~~

**Goal of deployment controls:** Prevent unauthorized workloads from receiving privileged settings **before creation**, while detecting out-of-policy privileges or mounts across running resources or configuration changes.

## 2. Threat Model: Which Settings Break Security Boundaries?

| Setting / Resource | Risk Path | Approval Question |
| --- | --- | --- |
| `privileged: true` | Expands container access to kernel/devices/host | Why would a business app need near-host privileges? |
| `allowPrivilegeEscalation: true` | Enables privilege elevation via setuid/file capabilities under matching conditions | Is there a genuine reason to omit `no_new_privs`? |
| `capabilities.add` | Adds kernel operations such as network/mount administration | Can the capability be dropped or redesigned out? |
| `hostPID` / `hostIPC` | Accesses host process/IPC namespaces | Is the workload truly a governed node agent? |
| `hostNetwork` / `hostPort` | Broadens host network exposure, port conflicts, weakens policy isolation | Is a lower-privilege Service/CNI design available? |
| `hostPath` | Mounts host files, sockets, or devices | Which path, RW or RO, owner, and what data? |
| Runtime socket | Can issue daemon API commands if permissions allow | Can a restricted API or rootless builder replace it? |
| Arbitrary PVC mount | Reads/modifies data across the namespace/backend | Who owns the PVC; which Pods are approved writers? |
| Arbitrary Secret/ConfigMap | Leaks credentials/configs and enables lateral movement | Which principal may mount it; how are rotation and audit handled? |
| CSI/ephemeral volume | Driver can expose storage/cloud/host privileges | Is the driver allowlisted; what are publish policies and IAM? |
| `subPath` / `subPathExpr` | Can obscure real paths from naive string checks | How do runtime and policy canonicalize paths? |
| `readOnlyRootFilesystem: false` | Allows writes and persistence inside the writable rootfs layer | Which paths need writes? Can scratch volumes handle them? |
| Privileged DaemonSet/Job | Runs high privileges across nodes or on schedule | Who can edit the controller and which admission inspects its Pods? |

**Separate two risk groups:** (1) containers granted unneeded **Linux/host privileges**; (2) containers granted unapproved **data access paths**. Blocking `privileged` alone is insufficient if a Pod can still mount PVCs holding secrets or shared writable volumes outside its business scope.

### 2.1. Things That Are **Not** Proof of Safety

- A signed image with zero Critical CVEs does **not** justify running a `privileged` Pod.
- Running as a non-zero UID does **not** neutralize risk if host mounts, runtime sockets, or dangerous capabilities exist.
- `volumeMounts[].readOnly: true` does **not** prevent other writers from modifying the backend or the process from reading and exfiltrating data over the network.
- A `PersistentVolumeClaim` inside the same namespace does **not** automatically verify the right app/tenant is authorized to use it.
- A `NoSchedule` taint or `"restricted"` nodeSelector is **not** admission authorization for mounts or privileges.
- `kubectl apply --dry-run=client` checks only client-side and does not replace real API server admission policy checks.

## 3. Distinguishing Container Privileges from Kubernetes API Actor Privileges

To block dangerous setups, inspect both **the actor creating the Pod** and **privileges inside the Pod**.

~~~text
Developer / GitOps controller / CI identity
          |
          | Kubernetes API: create/patch Deployment, Job, Pod ...
          v
Kubernetes RBAC authorization
          |
          v
Admission: PSA + validating/mutating policies
          |
          v
PodSpec: container securityContext + volumes/mounts
          |
          v
Kubelet / container runtime / kernel / storage driver
~~~

A user with `create pods` may gain **indirect access** to data by creating a Pod referencing a Secret/PVC in the namespace, even without `get secrets`. Actual capability depends on admission policies and API/runtime mechanics. Therefore, RBAC must pair with admission controlling **ServiceAccount usage, mount sources, and Pod configurations**.

Controllers such as Deployments/DaemonSets/Jobs/CronJobs carry Pod templates. CI can check templates, yet spawned Pods still pass admission. Do not overlook direct Pod creation, Pod binding/ephemeral containers, or special API paths in your cluster architecture.

## 4. Linux SecurityContext: Least-Privilege Baseline

Fields typically placed at container level:

~~~yaml
securityContext:
  privileged: false
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
~~~

At Pod level, typically set:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  seccompProfile:
    type: RuntimeDefault
~~~

### 4.1. Effects and Limits

- `privileged: false`: disables privileged mode; Linux capabilities, host namespaces, `hostPath`, and devices still need separate checks.
- `allowPrivilegeEscalation: false`: enables Linux `no_new_privs` to curb privilege elevation across `exec`. Under privileged mode or `CAP_SYS_ADMIN`, do not rely on this field alone to prevent escalation.
- `capabilities.drop: ["ALL"]`: removes unneeded kernel capabilities. Where justified, `add: ["NET_BIND_SERVICE"]` may be approved per policy, never adding `SYS_ADMIN`/`NET_ADMIN`/`DAC_OVERRIDE` for ordinary apps.
- `runAsNonRoot` and UID/GID: constrain Linux process identity; align with volume permissions.
- `readOnlyRootFilesystem: true`: locks only the container rootfs; it **does not** prevent writes to mounts with `readOnly: false`.
- `seccompProfile: RuntimeDefault`: applies the runtime's seccomp profile where supported; exact rules vary across runtimes/versions.

These flags do not replace AppArmor/SELinux, node policies, image provenance, workload identity, NetworkPolicy, or backend storage permissions.

### 4.2. Never Miss Other Containers

For every Pod, inspect all three:

- `spec.containers[]` (application, sidecars);
- `spec.initContainers[]` (including native sidecar-style init containers where applicable);
- `spec.ephemeralContainers[]` (debug containers attached via subresource, per API and policy).

A root/privileged `initContainer` with host mounts can tamper with data before a hardened app container starts. Admission must guard all relevant API paths and controllers, not just the first app container in YAML.

## 5. Unapproved Mounts: Classification and Prevention

### 5.1. Separating Volume Sources from Per-Container Mounts

In PodSpec:

~~~yaml
spec:
  volumes:
    - name: app-config
      configMap:
        name: approved-config
  containers:
    - name: app
      volumeMounts:
        - name: app-config
          mountPath: /etc/app-config
          readOnly: true
~~~

`volumes[].configMap.name` identifies the **data source**, while `volumeMounts[].mountPath` and `readOnly` control where/how a container sees it. Policy cannot inspect `volumeMounts` while ignoring data sources, nor inspect `volumes` while ignoring which containers mount them.

### 5.2. Sample Rules by Volume Type

| Volume Source | When Potentially Acceptable? | Additional Controls |
| --- | --- | --- |
| `emptyDir` | Ephemeral Pod-lifetime cache/scratch | Size limit, UID/GID, quota; never for durable data |
| `configMap` | Approved non-sensitive configuration | Valid resource name, RO mount, restrict ConfigMap writers |
| `secret` | Credentials genuinely needed by workload | Secret allowlist, Pod creation rights, rotation, keep out of debug/logs |
| `projected` | Needed ServiceAccount tokens/Secrets/ConfigMaps/Downward API | Token audience/TTL, Secret refs, exact paths, minimize token exposure |
| `persistentVolumeClaim` | Data with owner, access mode, and backups | Claim allowlist, storage backend, reader/writer roles, PVC lifecycle |
| `csi` | Approved driver matching service use case | Driver name, volume attributes, node/plugin IAM, data paths |
| `ephemeral` | Generic ephemeral volumes per policy | StorageClass, quota, data classification, cleanup |
| `downwardAPI` | Required Pod metadata | Never confuse metadata with authentication proof |
| `hostPath` | Narrow infrastructure cases with separate approval | Ban for standard apps; if needed, constrain path/type/RO, separate node agent |

PSS Restricted allowlists **volume types**; it does not verify **PVC/Secret names** or enterprise backend permissions. A project can ban `hostPath` completely in app namespaces and permit only PVC `approved-data` mounted at `/var/lib/app`.

### 5.3. HostPath and Runtime Sockets

Example **disallowed configuration** (static review only, do not run):

~~~yaml
volumes:
  - name: runtime-socket
    hostPath:
      path: /var/run/docker.sock
      type: Socket
containers:
  - name: app
    volumeMounts:
      - name: runtime-socket
        mountPath: /var/run/docker.sock
~~~

If a node runs Docker daemon and the container can interact with the socket, it can invoke the daemon API to spawn/control containers beyond its scope. On nodes running containerd/CRI-O, sockets carry different paths and equally require protection; the absence of `docker.sock` **does not** prove the node has no dangerous sockets.

**Never** fix CI build/deploy issues by mounting a daemon socket into a CI Pod. Consider unprivileged builders, isolated trust-domain runners, BuildKit/rootless where supported, and scoped registry identities. Distinguish rootless capabilities from complete security hardening.

### 5.4. Limits of Read-Only Mounts

`volumeMounts[].readOnly: true` blocks writes through that container mount, yet:

1. Processes can still read and **exfiltrate** accessible data.
2. Other writers (other Pods, host processes, CSI/backend users) can still alter the source data if authorized.
3. An RO volume may contain executables/configs controlled by another writer; integrity and supply-chain controls remain necessary.
4. POSIX permissions, ACLs, SELinux, NFS `root_squash`, and cloud IAM still govern real access.
5. An RO flag never turns an unapproved mount path into an approved one.

### 5.5. `subPath`, Mount Paths, and Policy Bypass

`subPath` and `subPathExpr` select subdirectories within a volume. Admission path checks must consider source volume names, `subPath`, `readOnly`, overlay paths, and runtime canonicalization. Naive string checks like `mountPath == "/sensitive"` easily miss equivalent paths, overlapping mounts, or data stored elsewhere.

For standard workloads, **prefer explicit approved mount-path allowlists** per service rather than broad regexes or checking "does not contain the word secret". Kubelet mitigates certain `subPath` flaws by version, yet regex-grepping YAML is never enough on its own.

## 6. Pod Security Standards and Pod Security Admission

### 6.1. PSS Levels

| Level | Purpose | Impact on This Topic |
| --- | --- | --- |
| `Privileged` | Unrestricted by PSS | Unsuitable as default for app namespaces |
| `Baseline` | Blocks common dangerous Pod settings | Forbids privileged containers and `hostPath`; restricts specific host namespaces/capabilities |
| `Restricted` | Stronger hardening for regular workloads | Inherits Baseline; adds non-root, no privilege escalation, seccomp, drop capabilities, volume-type allowlist |

On Kubernetes versions supporting PSA, namespace labels configure:

~~~yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

- **`enforce`:** rejects Pod requests failing the policy/version.
- **`warn`:** sends warnings to users on violations.
- **`audit`:** records violations in audit logs per cluster configuration.

Pin policy versions via `pod-security.kubernetes.io/enforce-version`, `warn-version`, and `audit-version` matching your cluster version; never invent versions for production. On managed clusters, verify PSA enablement, exemptions, and live namespace policies.

### 6.2. What PSA Blocks vs. Does Not Block

**PSS Baseline/Restricted reliably inspects** settings like `privileged`, host namespaces, and `hostPath`. Restricted also mandates several Linux `securityContext` fields per PSS version.

**It does not replace internal policies** for:

- Specific allowed PVCs (`claimName`, data owner, namespace);
- Specific allowed Secrets/ConfigMaps, mount paths, and purposes;
- CSI drivers/inline CSI attributes, StorageClasses, PV backends, and secrets providers;
- Service-specific approved writable mount paths;
- `readOnlyRootFilesystem: true` across all apps (**not** a general PSS Restricted requirement);
- Image digests, signatures, provenance, and SBOMs;
- Cloud IAM/workload identity/NetworkPolicy and namespace-label modification rights;
- Ensuring no other writer can tamper with mounted data.

Thus PSA provides a **high-value baseline**, while "blocking unapproved mounts" usually requires custom policy engines/admission paired with RBAC and storage controls.

### 6.3. Checking Controller-Created Pods

API server admission still evaluates **actual Pods** created by controllers; violating Pods stall Deployments even though the Deployment object exists. CI should render and scan templates beforehand, with admission acting as the final gate. Cover DaemonSets/StatefulSets/CronJobs and applicable update/`ephemeralContainers` requests too.

## 7. Designing "Deny by Default, Allow by Evidence" Policies

A sound policy does not merely grep for `privileged: true`. It verifies **subjects**, **configuration state**, and **approved context**.

### 7.1. Minimum Requirement Matrix

| Criterion | Standard Business Application | Approved Infrastructure Exception |
| --- | --- | --- |
| Privileged | Deny | Only when genuinely irreplaceable |
| Linux capabilities | Drop ALL; narrow additions with justification | Explicit capability/agent allowlist |
| No-new-privileges | Mandate `allowPrivilegeEscalation: false` | Explicit exception, never default |
| Host namespaces | Deny `hostPID/hostIPC/hostNetwork` | Agent with dedicated owner, scope, and node pool |
| HostPath | Deny | Exact path/type/RO/container/service account specified |
| Container runtime socket | Deny | Never treat socket mounting as a standard pattern |
| Writable mounts | Only required paths with clear quota/owner | Review source/backend/host impact |
| PVC | Only claims approved for that service | Documented reader/writer roles and data owner |
| Secret/projected token | Only needed credentials with explicit audience/rotation | Never grant broadly by namespace name |
| Image | Digest + pipeline signature/scan/SBOM checks | Approved emergency workflow |

**Keep exemption units small:** namespace + service account + workload owner + volume/source type + mount path + RW/RO access + expiry. Namespace-wide exemptions let every workload in that namespace abuse them.

### 7.2. Engine-Agnostic Policy Pseudocode

~~~text
ON Pod CREATE / relevant UPDATE:
  VERIFY namespace ownership, workload identity, required security profile
  DENY if hostPID, hostIPC, hostNetwork unless approved narrow exception

  FOR each container, initContainer, ephemeralContainer:
    DENY privileged unless explicit security-team approval
    DENY unauthorized Linux capability additions
    REQUIRE no privilege escalation and appropriate non-root settings
    REQUIRE approved seccomp and read-only rootfs per policy
    FOR each volumeMount:
      RESOLVE referenced volume name to source and resource/driver
      CHECK mountPath, subPath, readOnly and container identity
      DENY if source/path not in workload-specific allowlist

  FOR each volume:
    DENY hostPath for standard applications
    ALLOW PVC/Secret/ConfigMap/CSI only when approved for this workload
    CHECK projected sources, CSI attributes and storage classification

  IF policy is unavailable or cannot validate required conditions:
    FAIL CLOSED according to production availability/security design
  LOG decision, policy version, admission user and reason (no secrets)
~~~

This is **pseudocode**, not ready-to-apply CEL/Rego/Kyverno. Admission inspecting only the Pod object cannot see real storage backends, OCI signatures, or cloud IAM permissions. Enforcing those demands external policy data, trusted metadata, registry verifiers/CSI inventories, and separate evaluations.

### 7.3. Checking Omitted Fields and Defaulting

Manifests frequently **omit** defaulted fields. For example:

- Absent `privileged` normally means non-privileged, yet policy must interpret API/runtime defaults explicitly rather than treating every missing field as "unknown=allow".
- Absent `readOnlyRootFilesystem` does not mean `true`. If RO rootfs is mandated, require explicit declaration or approved mutation.
- Absent `volumeMounts[].readOnly` defaults to `false` in PodSpec; for intrinsically RO volume sources, actual behavior depends on the plugin.
- Absent container `securityContext` may inherit certain Pod-level attributes, whereas `capabilities`/`privileged`/`allowPrivilegeEscalation` live at container level.
- Sidecar injection and admission mutations can add containers/mounts **after Helm/Kustomize rendering**; inspect post-admission and runtime objects.

Never write mandatory checks as "if field is absent, PASS".

### 7.4. Policy Modification Rights Are Part of the Threat Model

Anyone permitted to edit namespace PSA labels, `ValidatingAdmissionPolicy`/Bindings, webhook configurations, or GitOps controllers can weaken enforcement directly. Restrict RBAC/IAM, enforce multi-person review for cluster-level changes, audit, and monitor drift.

## 8. Four Enforcement Layers Across the Deployment Lifecycle

### 8.1. Pre-Merge: Policy-as-Code on Rendered Manifests

CI must inspect output **after rendering** Helm, Kustomize, or templates:

~~~text
Source chart + values / Kustomize overlays
                 |
                 v
       Render into Kubernetes YAML
                 |
                 v
  Schema validation + policy-as-code scan
                 |
                 v
         Evidence / status check
                 |
       If FAIL -> block merge/deploy
~~~

Scanning only `values.yaml` misses chart templates that inject `hostPath` or `privileged` unnoticed by reviewers. For multi-document YAML, verify **every Pod template**, not just the first document.

Common tools include Conftest/OPA, Kyverno CLI, kube-linter, kube-score, Trivy misconfiguration scanners, or built-in platform tools. Each differs in scope/schema; test policies and pin tool versions rather than assuming two scanners agree.

### 8.2. At Deploy Time: API Server Admission

`kubectl apply --dry-run=server` routes requests through API server validation/mutation/admission **where supported**, without persisting objects. A dry-run can fail due to RBAC, schemas, dry-run-incompatible webhooks, or missing context; read the cause rather than treating every nonzero exit as a "security block".

On live deployments, Admission remains critical to catch:

- Users creating Pods directly outside pipelines;
- Controllers spawning Pods from non-compliant templates;
- Other tools bypassing CI scans;
- Sidecar/webhook mutations altering security guarantees;
- Alternative resource requests covered by policy.

### 8.3. Post-Deploy: Detecting Drift and Runtime Exposure

Periodically audit:

- Do running Pods have `privileged`, host namespaces, `hostPath`, or sockets/hostDevices?
- Did a new Pod/sidecar mount Secrets/PVCs outside the allowlist?
- Was a namespace downgraded from `restricted` to `privileged` or an exemption opened?
- Did any new ClusterRoleBinding/ServiceAccount gain privileged Pod creation rights?
- Does runtime telemetry report anomalous syscalls, network flows, or mount accesses?

**Runtime monitoring does not prevent a Pod from launching**; it compensates for gaps, drift, exceptions, and post-admission compromises.

### 8.4. GitOps: Desired State vs. Live State

GitOps controllers should:

1. Track approved commits/PRs, verifying artifacts/images and policy results.
2. Deploy with a narrowly scoped ServiceAccount, avoiding `cluster-admin` by default.
3. Reconcile without lowering policy just to "push it through".
4. Surface admission denials clearly with reasons rather than substituting less secure Pods.
5. Compare desired vs. live PodSpecs post-mutation; audit out-of-band modifications.

Never patch live Pods to dodge policy while letting GitOps revert, and never give GitOps unchecked permissions to alter admission policies.

## 9. Static Policy Example with Conftest/OPA Rego v1

This example checks only **`kind: Pod`** objects. Production rules must expand to **all** Pod templates across Deployments, StatefulSets, DaemonSets, Jobs/CronJobs, and operator-created workloads. It does not replace PSA or source mount checks.

~~~rego
package main

import rego.v1

deny contains msg if {
  input.kind == "Pod"
  some v in input.spec.volumes
  v.hostPath
  msg := sprintf("hostPath volume not allowed: %s", [v.name])
}

deny contains msg if {
  input.kind == "Pod"
  regular := object.get(input.spec, "containers", [])
  init := object.get(input.spec, "initContainers", [])
  ephemeral := object.get(input.spec, "ephemeralContainers", [])
  all_containers := array.concat(array.concat(regular, init), ephemeral)
  some c in all_containers
  object.get(object.get(c, "securityContext", {}), "privileged", false) == true
  msg := sprintf("privileged container not allowed: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  input.spec.hostPID == true
  msg := "hostPID is forbidden"
}

deny contains msg if {
  input.kind == "Pod"
  input.spec.hostNetwork == true
  msg := "hostNetwork is forbidden"
}
~~~

**Rule Limitations:** Deliberately illustrates handling volumes and **all three container arrays**, not a complete PSS implementation. Omits other host settings, capability additions, `allowPrivilegeEscalation`, images, mount allowlists, and controller Pod templates. A handful of rules here does not constitute a "production-complete policy". Conftest/OPA version must support Rego v1.

### 9.1. Checking a Manifest Before Entering the Cluster

~~~bash
# Run only in the lab directory holding the two mock files.
# policy/deny.rego contains the Rego policy above.
conftest verify --policy policy
conftest test --policy policy allowed-pod.yaml

# The case below must report violations with the expected rule names:
conftest test --policy policy forbidden-pod.yaml
~~~

The third command **is expected to exit nonzero** printing `hostPath volume not allowed` or `privileged container not allowed`; that is a negative test, not a check to disable. If the tool reports parse errors, wrong policy paths, or unreadable files, **the lab has NOT PASSED**. Nonzero exit counts only when verified to stem from the **exact deny rules**.

### 9.2. Sample CI Workflow (Reference Structure)

~~~yaml
jobs:
  validate-deployment:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_COMMIT_SHA>
      - name: Render manifests
        run: |
          helm template demo ./chart -f values-ci.yaml > rendered.yaml
      - name: Check policy
        run: |
          conftest test --policy policy rendered.yaml
      - name: Validate image provenance
        run: |
          echo "Integrate organization-approved digest/signature verification here"
~~~

This is a **structural template**, not an immediately runnable GitHub Actions job: install and pin Helm/Conftest, supply exact charts/overlays, replace with a real commit SHA, and substitute an approved image verification tool for the placeholder. Avoid `@main` or overly broad CI permissions. With multi-document manifests, ensure Conftest inspects every rendered document and Pod template.

## 10. Kubernetes `ValidatingAdmissionPolicy`: Example Blocking Out-of-Allowlist PVCs

Pod Security Admission blocks `hostPath`, yet does not inspect **PVC names**. `ValidatingAdmissionPolicy` (VAP) with CEL expressions provides one supplement when supported by the Kubernetes API version and admission controller.

This **lab example** blocks only PVCs named differently from `approved-data` inside namespaces carrying the sandbox label. It **does not inspect** Secrets, ConfigMaps, projected sources, CSI drivers, or mount paths; expand per threat model before production.

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-approved-pvc-only
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >
        !has(object.spec.volumes)
        || object.spec.volumes.all(v,
          !has(v.persistentVolumeClaim)
          || v.persistentVolumeClaim.claimName == 'approved-data'
        )
      message: "Only PVC approved-data is authorized for this lab"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-approved-pvc-only-binding
spec:
  policyName: lab-approved-pvc-only
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        security.training.example.com/pvc-allowlist: "enabled"
~~~

**Meaning:**

- `resourceRules` selects Pod CREATE/UPDATE requests.
- `validations[].expression` iterates `volumes[]`. If a volume is `persistentVolumeClaim`, `claimName` must equal the approved name.
- `matchResources.namespaceSelector` restricts binding to namespaces carrying the training label.
- `validationActions: [Deny]` rejects violating requests; `failurePolicy: Fail` turns evaluation errors into rejections per VAP semantics.

**Critical Security Boundary:** This policy matches **by name**, without verifying PVC `approved-data` actually holds approved data; an actor allowed to create/modify PVCs or backends could change what that name points to. Pair with PVC RBAC, StorageClass/CSI provisioning rules, node/driver permissions, and data ownership. Also guard the binding/selector and namespace label permissions—anyone permitted to drop the training label bypasses this sample policy.

**API Limitations:** This policy does not evaluate `pods/ephemeralcontainers`, per-container `volumeMounts`, or controller Pod templates; expand coverage accordingly. Never treat this VAP as replacing PSS Restricted or secret authorization.

## 11. Lab A — Static Pre-Merge Policy Testing

**Goal:** Confirm a standard Pod **PASSES**, whereas a Pod with `privileged` or `hostPath` **FAILS** with exact reasons. Requires no Docker daemon or cluster; only Conftest/OPA supporting Rego v1 and a shell sandbox.

**Never** use this static policy to claim a production workload is comprehensively secure. It checks only **the coded rules** on `Pod` objects; multi-document YAML sources and controller templates require expanded tests.

### Step 1. Prepare a Dedicated Directory

~~~bash
set -euo pipefail
mkdir -p "$HOME/deployment-policy-lab/policy"
cd "$HOME/deployment-policy-lab"
conftest --version
~~~

Save the rules from **Section 9** as `policy/deny.rego`. Do not commit these rules to a production repository without review/approval. Run `conftest --version` to verify `import rego.v1` support.

### Step 2. Create Allowed and Violating Pods

~~~bash
cat > allowed-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: approved-lab-pod
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

# Use this manifest ONLY for STATIC TESTING; never apply live.
cat > forbidden-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-lab-pod
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
      volumeMounts:
        - name: forbidden-host
          mountPath: /host-view
  volumes:
    - name: forbidden-host
      hostPath:
        path: /var/log
        type: Directory
YAML
~~~

**Boundary:** `forbidden-pod.yaml` violates multiple PSS rules. Inspect solely with Conftest; do not execute or launch privileged Pods. The host path illustrates an **unauthorized** path only.

### Step 3. Add Rego Unit Tests

~~~rego
# Save this content to policy/deny_test.rego
package main

import rego.v1

test_deny_privileged if {
  sample := {
    "kind": "Pod",
    "spec": {
      "containers": [
        {"name": "unsafe", "securityContext": {"privileged": true}}
      ]
    }
  }
  count(deny with input as sample) > 0
}

test_deny_hostpath if {
  sample := {
    "kind": "Pod",
    "spec": {
      "containers": [{"name": "app"}],
      "volumes": [{"name": "host", "hostPath": {"path": "/var/log"}}]
    }
  }
  count(deny with input as sample) > 0
}

test_allow_ordinary_pod if {
  sample := {
    "kind": "Pod",
    "spec": {
      "containers": [{"name": "safe", "securityContext": {"privileged": false}}]
    }
  }
  count(deny with input as sample) == 0
}
~~~

These small unit tests verify the policy actually **denies** forbidden fields and does not deny valid manifests. If any test fails to run, stop and fix the test/policy before trusting scan results.

### Step 4. Run Positive/Negative Tests

~~~bash
conftest verify --policy policy

# POSITIVE: must be accepted.
conftest test --policy policy allowed-pod.yaml

# NEGATIVE: must fail specifically on both expected rules.
if output="$(conftest test --policy policy forbidden-pod.yaml 2>&1)"; then
  echo "FAIL: forbidden manifest passed policy" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -q 'hostPath volume not allowed' &&
     printf '%s\n' "$output" | grep -q 'privileged container not allowed'; then
    echo "PASS: both expected policy violations reported"
  else
    echo "FAIL: test failed for an unrelated reason" >&2
    exit 1
  fi
fi
~~~

**PASS Result:** Unit tests pass, the standard manifest passes, and the violating Pod output reports **both** `hostPath` and `privileged`. If the tool is missing, Rego fails to parse, or YAML is malformed, **never** report "security deny PASS" merely from a nonzero exit code.

### Step 5. Expand Test Coverage

Try three extra variants **without running Pods**:

- `privileged` placed inside `initContainers` instead of `containers`.
- `hostPath` with a different volume name mounted at a path not containing the word `host`.
- Manifest is a Deployment/Job using `spec.template.spec`: Section 9 policy **does not check** it yet and lets it PASS. This demonstrates the gap requiring template rules or scanning fully rendered Pods.

**Takeaway:** Static tests provide early developer feedback, not final enforcement. For controller templates, add unit tests covering every workload kind used by your organization.

## 12. Lab B — `kind`: Pod Security Admission Blocking `privileged` and `hostPath`

**Goal:** On a fresh `kind` cluster, create a PSA `restricted` namespace, verify a normal Pod is **accepted** by the API server, while `privileged`/`hostPath` Pod requests are **rejected** by the API server **without creating dangerous Pods**.

**Prerequisites:** `kind`, a kind-supported Docker/container engine, `kubectl`, Bash/WSL/Linux/macOS, network to pull node/images, sufficient RAM for a test cluster. Verify kind Kubernetes version and PSA support. Never run these commands against corporate clusters.

### Step 1. Create a Uniquely Named Cluster

~~~bash
set -euo pipefail
LAB_CLUSTER="admission-mount-lab"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: cluster name already exists; use a unique name" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" api-resources | grep -E '^pods[[:space:]]'
~~~

**Safety:** `kind` may switch the active kubeconfig context. From this step onward, **every Kubernetes command must pass `--context "$CTX"`** and run only after confirming it targets the cluster you just created.

### Step 2. Create a PSA Restricted Namespace

~~~bash
cat > ns.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: mount-control-lab
  labels:
    owner: admission-mount-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f ns.yaml
kubectl --context "$CTX" get namespace mount-control-lab --show-labels
~~~

Label namespaces only inside your kind sandbox. In production, assess workload impacts before enabling `enforce=restricted` and protect namespace label edit permissions.

### Step 3. Create a Safe Pod for the Allow Case

~~~bash
cat > good-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: secure-demo
  namespace: mount-control-lab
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
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
YAML

kubectl --context "$CTX" apply --dry-run=server -f good-pod.yaml
kubectl --context "$CTX" apply -f good-pod.yaml
kubectl --context "$CTX" -n mount-control-lab wait \
  --for=condition=Ready pod/secure-demo --timeout=180s
~~~

**Expected:** Pod becomes Ready with non-root identity, non-privileged, RO rootfs, and dedicated scratch volume. If image pull fails, that **does not prove** an admission error; separate dry-run admission acceptance from scheduling/runtime issues.

### Step 4. Negative Case A: `privileged`, Server Dry-Run Only

~~~bash
cat > bad-privileged.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: mount-control-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
YAML

# Never apply normally; dry-run only.
if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f bad-privileged.yaml 2>&1)"; then
  echo "FAIL: PSA accepted privileged configuration" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eqi 'violates PodSecurity.*privileged'; then
    echo "PASS: PSA rejected privileged Pod"
  else
    echo "FAIL: rejected for unrelated reason; investigate" >&2
    exit 1
  fi
fi
~~~

**Expected:** API server returns a Restricted PodSecurity violation mentioning `privileged`. Errors from missing RBAC, wrong context, or unreachable API server are **not** PASS.

### Step 5. Negative Case B: `hostPath`, Server Dry-Run Only

~~~bash
cat > bad-hostpath.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-hostpath
  namespace: mount-control-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: host-logs
          mountPath: /host-logs
          readOnly: true
  volumes:
    - name: host-logs
      hostPath:
        path: /var/log
        type: Directory
YAML

# Even readOnly does not permit hostPath under PSA Restricted.
if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f bad-hostpath.yaml 2>&1)"; then
  echo "FAIL: PSA accepted hostPath configuration" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eqi 'violates PodSecurity.*hostPath'; then
    echo "PASS: PSA rejected hostPath even with readOnly mount"
  else
    echo "FAIL: rejection was not a hostPath policy violation" >&2
    exit 1
  fi
fi
~~~

**Key Takeaway:** PSS Baseline and Restricted block `hostPath` for app Pods; `readOnly: true` mitigates impact **only when a mount is already allowed**, never granting an exemption from the standard.

### Step 6. Inspect Evidence Without Running Violating Pods

~~~bash
kubectl --context "$CTX" -n mount-control-lab get pods -o wide
kubectl --context "$CTX" -n mount-control-lab get events \
  --sort-by=.lastTimestamp

# Neither forbidden Pod exists because only server dry-run ran.
kubectl --context "$CTX" -n mount-control-lab get pod forbidden-privileged
kubectl --context "$CTX" -n mount-control-lab get pod forbidden-hostpath
~~~

The final two `get pod forbidden-*` commands are expected to return `NotFound`; this is **observing absence**, not an error requiring Pod creation. Absent Pods alone prove only no objects were persisted under those names; verifying PSA worked relies on the **admission denial messages** above.

**Do not delete the cluster yet** if proceeding to Lab C. If finishing at Lab B, delete with `kind delete cluster --name admission-mount-lab`, never deleting namespaces/Nodes on any other cluster.

## 13. Lab C — Admission PVC Allowlist Beyond Pod Security Standards

**Goal:** On **the same kind cluster from Lab B**, add a VAP blocking PVC `unapproved-data` while permitting `approved-data`. All test Pods run strictly via `--dry-run=server`; **create no real PVCs and mount no real data**.

**Requirements:** API server supports `admissionregistration.k8s.io/v1` for `ValidatingAdmissionPolicy`/Binding, and your kind admin account can create those two cluster-scoped policy objects. If the API is unsupported, **stop Lab C** and document the version limit; never install admission controllers or raise permissions on production clusters for this exercise.

### Step 1. Verify Cluster and API Support

~~~bash
CTX="kind-admission-mount-lab"
kubectl --context "$CTX" get namespace mount-control-lab

kubectl --context "$CTX" api-resources \
  --api-group=admissionregistration.k8s.io | grep -E \
  'validatingadmissionpolic(ies|ybindings)'
~~~

If the output lacks both `ValidatingAdmissionPolicy` and `ValidatingAdmissionPolicyBinding`, **stop**. Do not fall back to deprecated API versions to force your way past.

### Step 2. Save Section 10 Policy to a Lab File

~~~bash
cat > vap.yaml <<'YAML'
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-approved-pvc-only
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >
        !has(object.spec.volumes)
        || object.spec.volumes.all(v,
          !has(v.persistentVolumeClaim)
          || v.persistentVolumeClaim.claimName == 'approved-data'
        )
      message: "Only PVC approved-data is authorized for this lab"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-approved-pvc-only-binding
spec:
  policyName: lab-approved-pvc-only
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        security.training.example.com/pvc-allowlist: "enabled"
YAML

kubectl --context "$CTX" apply --dry-run=server -f vap.yaml
kubectl --context "$CTX" apply -f vap.yaml
kubectl --context "$CTX" get validatingadmissionpolicy \
  lab-approved-pvc-only
kubectl --context "$CTX" get validatingadmissionpolicybinding \
  lab-approved-pvc-only-binding
~~~

**Permission Boundary:** These resources are **cluster-scoped**, so run them only in your self-created kind cluster. Anyone allowed to alter policies/bindings on real clusters controls deny enforcement; production demands reviews, RBAC, and GitOps ownership.

### Step 3. Enable Binding on the **Lab Namespace**

~~~bash
kubectl --context "$CTX" label namespace mount-control-lab \
  security.training.example.com/pvc-allowlist=enabled

kubectl --context "$CTX" get namespace mount-control-lab --show-labels
~~~

If users can remove this label, they **evade** this sample policy by editing namespace metadata. In production, pair selector/parameter bindings with restricted namespace-label edit permissions, or bind scopes outside tenant control.

### Step 4. Pod Manifest Referencing an Approved PVC

~~~bash
cat > approved-pvc-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: approved-pvc-probe
  namespace: mount-control-lab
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
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: reports
          mountPath: /reports
          readOnly: true
  volumes:
    - name: reports
      persistentVolumeClaim:
        claimName: approved-data
        readOnly: true
YAML

kubectl --context "$CTX" apply --dry-run=server -f approved-pvc-pod.yaml
~~~

**Expected:** The API server accepts the request under PSS and CEL policy. PVC `approved-data` **does not need to exist yet** to verify PodSpec admission via dry-run; if applied live without the claim, the Pod stays Pending. **Create no real PVCs in this lab.**

### Step 5. Negative Test: Out-of-Allowlist PVC Name

~~~bash
# Create a manifest changing only Pod and claim name while keeping the hardened PodSpec.
sed \
  -e 's/name: approved-pvc-probe/name: forbidden-pvc-probe/' \
  -e 's/claimName: approved-data/claimName: unapproved-data/' \
  approved-pvc-pod.yaml > unapproved-pvc-pod.yaml

# Dry-run only; violating request must be blocked by VAP.
if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f unapproved-pvc-pod.yaml 2>&1)"; then
  echo "FAIL: unapproved PVC was accepted" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Fq \
    'Only PVC approved-data is authorized for this lab'; then
    echo "PASS: custom VAP denied unapproved PVC"
  else
    echo "FAIL: rejected for reason other than custom PVC policy" >&2
    exit 1
  fi
fi
~~~

**Meaning:** `unapproved-pvc-pod` intentionally avoided `privileged`, `hostPath`, and PSS errors. Being denied with the **custom VAP** message proves the policy blocks access dimensions PSS does not inspect by name.

### Step 6. Boundaries of the PASS Result

This lab **only** proves the admission policy compares PVC names inside a label-matched namespace:

- Does not prove `approved-data` exists, has the right owner, right StorageClass, or secure backend.
- Does not inspect `projected.sources[].secret`, `secret.secretName`, `csi.driver`, or per-container mount paths.
- Does not stop an actor from creating/swapping a PVC under that approved name or accessing data via another path.
- Does not cover external data, edits to cluster-scoped policies, namespace labels, or cloud IAM.
- Does not prove an admitted Pod can start: scheduler, PVC binding, image pulls, and runtime can still fail.

### Step 7. Clean Up the Exact Test Cluster

~~~bash
# Delete only your self-created kind cluster; VAP and binding are deleted with it.
kind delete cluster --name admission-mount-lab
~~~

Avoid broad commands like `kubectl delete validatingadmissionpolicies --all` or `kubectl delete namespaces --all`, which can wipe unrelated policies/resources.

## 14. Lab D — Read-Only Audit on an Authorized Cluster

**Goal:** Generate an inventory of running Pods using `privileged`, `hostPath`, or PVC mounts to prioritize deep inspections. Lab D uses only API GET/LIST without altering cluster settings. Run only on namespaces/clusters where you have read access; if RBAC denies `-A`, pass `-n APPROVED_NAMESPACE`.

### 14.1. Check Context, Scope, and Permissions

~~~bash
kubectl config current-context
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i list namespaces
~~~

**Never** escalate to `cluster-admin` just to run an inventory. If cluster-wide read access is unavailable, request sanitized reports from the platform owner or audit only authorized namespaces, documenting visibility limits.

### 14.2. List `privileged` Containers

~~~bash
kubectl get pods -A -o json |
  jq -r '
    .items[] as $p |
    (
      [$p.spec.containers[]?]
      + [$p.spec.initContainers[]?]
      + [$p.spec.ephemeralContainers[]?]
    )[] as $c |
    select($c.securityContext.privileged == true) |
    [
      $p.metadata.namespace,
      $p.metadata.name,
      $c.name,
      "privileged=true"
    ] | @tsv
  '
~~~

**Interpreting Results:** Zero rows is expected in app namespaces, yet does not prove all namespaces are secure: other hazards (capabilities/host namespaces/mounts) remain unchecked. Platform DaemonSets with approved exceptions may appear; verify their owners and approvals.

### 14.3. List `hostPath` Volumes

~~~bash
kubectl get pods -A -o json |
  jq -r '
    .items[] as $p |
    $p.spec.volumes[]? |
    select(.hostPath != null) |
    [
      $p.metadata.namespace,
      $p.metadata.name,
      .name,
      .hostPath.path,
      (.hostPath.type // "-")
    ] | @tsv
  '
~~~

**Note:** Direct `hostPath` is not every host/backend access vector. A hostPath-backed PV or privileged CSI driver can expose host paths through a PVC whose PodSpec shows only `persistentVolumeClaim`. Investigate PVs/CSIs separately per permissions and storage workflows.

### 14.4. List PVC References

~~~bash
kubectl get pods -A -o json |
  jq -r '
    .items[] as $p |
    $p.spec.volumes[]? |
    select(.persistentVolumeClaim != null) |
    [
      $p.metadata.namespace,
      $p.metadata.name,
      .name,
      .persistentVolumeClaim.claimName,
      ((.persistentVolumeClaim.readOnly // false) | tostring)
    ] | @tsv
  '
~~~

Cross-reference against per-container `volumeMounts[]`, owner/data classifications, RoleBindings granting Pod creation, PVC/PV backends, and other Pods sharing the mount. **Never** judge a PVC unapproved solely by name; consult the organization's managed catalog.

### 14.5. Inspecting a Suspicious Pod Configuration

~~~bash
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"

kubectl get pod -n "$NS" "$POD" -o yaml
kubectl describe pod -n "$NS" "$POD"

# Summarize host namespace flags and Pod volumes:
kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    pod: .metadata.name,
    namespace: .metadata.namespace,
    hostNetwork: (.spec.hostNetwork // false),
    hostPID: (.spec.hostPID // false),
    hostIPC: (.spec.hostIPC // false),
    volumes: .spec.volumes,
    containers: [
      .spec.containers[] |
      {name, securityContext, volumeMounts}
    ]
  }'
~~~

Never export full app environments, tokens, or Secret contents. PodSpecs can reveal internal system names and sensitive paths/classifications; store reports only in approved internal locations.

### 14.6. Summary Across All Four Labs

| Lab | What It Proves | What Must Not Be Inferred |
| --- | --- | --- |
| A — static Conftest | Rules deny target fields; safe Pod passes static check | Single Rego rule does not cover all controllers/runtime |
| B — PSA on `kind` | Safe Pod admitted; `privileged`/`hostPath` blocked by policy | Does not prove PVC/Secret allowlists are enforced |
| C — custom VAP | Out-of-allowlist PVCs rejected by CEL policy | Does not prove PVC owner/CSI/backend is approved |
| D — read-only audit | Real inventory of Pods/containers/`hostPath`/PVCs within read scope | Does not replace admission, runtime integrity, or cloud audits |

## 15. Easily Missed Bypass Paths

### 15.1. Kubernetes Controller Templates and Post-Mutation Objects

A pipeline checking only direct Pods misses:

- `Deployment.spec.template.spec`, `StatefulSet.spec.template.spec`, `DaemonSet.spec.template.spec`;
- `Job.spec.template.spec`, `CronJob.spec.jobTemplate.spec.template.spec`;
- Pod templates generated by operators/custom controllers or Helm charts;
- Init containers and ephemeral containers;
- Containers injected by mutating admission webhooks or service mesh sidecar injectors.

**Action:** In CI, render all manifests and lint all API kinds. On the API server, enforce on Pod CREATE and relevant subresources/operations per engine capability; also check post-admission/mutation objects and runtime Pods. Filtering only `kind: Pod` skips Deployment manifests pre-merge, though final Pods still face admission.

### 15.2. Direct `nodeName`, Custom Schedulers, or Exempt Namespaces

`spec.nodeName` can bypass normal scheduling. If policy relies solely on taints/affinity to isolate node pools, an actor permitted to create Pods can circumvent that assumption. Use admission/RBAC covering `nodeName`, custom schedulers, Pod bindings, and node pool privileges.

Similarly, namespaces with `pod-security.kubernetes.io/enforce=privileged` or PSA exemptions skip strict denials. **Never** audit only PodSpecs; audit namespace labels, admission plugin configs, webhook exclusions, and `cluster-admin` privileges able to alter them.

### 15.3. Indirect Mount Paths via PVC/PV/CSI

PSA limits direct `hostPath` in Pods, yet users able to create PVCs or PVs (depending on roles) may reach storage backends indirectly. Many cloud CSI drivers hold node-level credentials and privileges; seeing a Pod mount a PVC says nothing about what backend data it holds or who administers it.

**Relevant controls:**

1. Restrict who creates PVCs/PVs, StorageClasses, and snapshots;
2. Require approved StorageClasses/CSI drivers and proper reclaim policies;
3. Enforce volume ownership, RWO/RWOP/RWX semantics, ACLs, backups/encryption, and IAM;
4. Restrict which ServiceAccounts can launch Pods referencing a given claim;
5. Audit other writers sharing the same backend, not just one Pod's mount.

Kubernetes RBAC lacks a generic "use specific PVC" verb on PodSpec fields just because a Pod references a claim; binding **which Pod may mount which claim** typically requires custom admission and ownership workflows.

### 15.4. Secrets via Environment Variables or Projected Sources

Policies checking only `volumes[].secret` miss:

- `env[].valueFrom.secretKeyRef`;
- `envFrom[].secretRef`;
- `volumes[].projected.sources[].secret`;
- CSI Secrets Store/driver-specific secret objects;
- Kubernetes/cloud tokens inside files, image layers, configs, or env vars.

Never stash real secrets inside ConfigMaps or images to bypass volume allowlists. Guard **every credential delivery path** alongside Secrets RBAC/IAM, auditing, rotation, and egress controls. Even an RO-mounted Secret can be exfiltrated if the process is compromised.

### 15.5. Sidecar Injection and Auxiliary Containers

When service meshes, logging agents, or security agents inject sidecars after CI renders manifests, verify:

- Are sidecar image sources/digests trusted?
- Do sidecars request `privileged`, capabilities, mounts, or API tokens?
- Should sidecars be permitted to read app volumes/secrets?
- Does admission validation run after mutation in the right phase?
- Does API auditing record who configured injection?

Never assume "platform-injected infrastructure containers" are exempt from all checks. Exceptions need clear scope, owners, and verification.

### 15.6. Docker Compose and Non-Kubernetes Deployments

Docker/Compose lacks Kubernetes PSA. Enforce controls in build/deploy configs:

~~~yaml
services:
  web:
    image: registry.example.invalid/team/web@sha256:<APPROVED_DIGEST>
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:size=16m
    volumes:
      - ./approved-config:/etc/app-config:ro
~~~

This **deployment template** cannot run yet due to placeholder digest and missing config directory. Never add `privileged: true`, `pid: host`, `network_mode: host`, `devices`, or daemon socket bind mounts for standard apps. `read_only: true` does not lock RW volumes. Verify host path permissions, userns/rootless behavior, and live engine settings.

### 15.7. Windows and HostProcess Containers

Linux rules such as seccomp/capabilities/`allowPrivilegeEscalation` do not map identically onto Windows. `windowsOptions.hostProcess: true` carries host-access risk and is governed by PSS/PSA in supporting versions. In mixed Linux/Windows clusters, CI/admission must inspect `spec.os.name`, never assuming inapplicable Linux rules imply Windows safety.

## 16. Rolling Out Policy from Observation to Enforcement

### 16.1. Never Flip Fail-Closed Without a Remediation Path

In clusters running legacy workloads, a sudden deny gate can break Jobs, stall Deployment rollouts, or disrupt logging/monitoring agents. Rollouts must simultaneously cut risk and preserve service continuity.

**Phase 1 — Inventory:** Collect resources, images, `securityContext`, host access, volume sources, service owners, and existing exceptions. Classify data sensitivity and workload trust tiers.

**Phase 2 — Warn/Audit:** Enable `warn`/`audit` where supported; run CI gates on PRs; aggregate violating apps and required fixes.

**Phase 3 — Sandbox/Canary Enforce:** Validate in test namespaces/early-adopter teams with positive/negative tests, confirming workloads and monitoring stay healthy.

**Phase 4 — Enforce by Trust Tier:** Enforce in application namespaces first while keeping infrastructure exceptions ultra-narrow; align GitOps, RBAC, availability, and controlled rollback policies.

**Phase 5 — Continuous Evidence:** Monitor drift, audit violations, detect policy tampering, verify runtime images/mounts, and review exceptions periodically.

### 16.2. Measurement Metrics

| Metric | Operational Question | Interpretation |
| --- | --- | --- |
| Violating Pods/namespaces | Which dangerous configs remain in scope? | Group by owner and severity, not raw count alone |
| % manifests passing CI | How early are dangerous privileges caught pre-merge? | Also measure false negatives/positives via unit tests |
| Admission denials by policy | Are actors attempting unauthorized Pod creation? | Inspect sanitized request patterns and caller identity without logging secrets |
| Exception resolution time | Are exceptions lingering indefinitely? | Exceptions require TTL/owner/review |
| Post-deploy drift | Where do desired manifests diverge from live Pods? | Check mutations and out-of-band GitOps patches |
| Runtime host mount exposure | Which Pods hold `hostPath`/sockets/devices? | Track approved vs. unapproved cases |
| Rollout recovery time | Does policy cause prolonged disruptions? | Balance fail-closed against approved capacity/DR plans |

### 16.3. Fail-Closed and Webhooks

For validating webhooks or VAPs, `failurePolicy: Fail` rejects requests if the policy engine errors per corresponding semantics. This is the safe choice for high-privilege hazards, provided you maintain:

- High availability for the admission service and sensible timeouts;
- Monitoring of webhook latency and error rates;
- Approved change windows and rollback plans;
- Narrow exceptions for essential platform agents where genuinely needed;
- Verification that webhook unavailability opens no bypasses.

Never flip to `Ignore` to "fix" an outage without risk review. A fail-open policy can admit the exact dangerous Pods the system was built to block.

## 17. Exception Process for Infrastructure Tasks Genuinely Needing Privileges

Tasks like CNI/CSI node plugins, kernel monitors, or node agents can legitimately require special host capabilities. The goal is not denying those needs, but **preventing accidental leakage to ordinary workloads**.

### 17.1. Exception Form Fields

| Field | Mandatory Content |
| --- | --- |
| Owner and justification | Team, ticket, service, threat model, why lower-privilege alternatives fail |
| Workload identity | Namespace, ServiceAccount, image digest/signature, release approvers |
| Exact privileges | `privileged` or exact capability/host flags, enumerated per field |
| Mounts | Volume source, path, type, RW/RO, data classification, backend owner |
| Placement | Permitted node pool/RuntimeClass/cluster, avoiding co-residency on shared nodes |
| Compensating controls | Network egress, LSM/seccomp if applicable, host hardening, auditing |
| Expiration | Expiry date, reviewer, rollback plan |
| Evidence | Tests proving only the granted use case works without opening extra host paths |

### 17.2. If `hostPath` Is Truly Unavoidable

Evaluate sequentially:

1. Can a Secret/ConfigMap/PVC, Downward API, Kubernetes API, or managed CSI driver replace `hostPath`?
2. Can the host-access need be isolated into a dedicated node agent with narrower privileges?
3. If still required, can paths be pinned to the exact target, mounted RO, and exclude devices/sockets?
4. Can the node agent run on dedicated node pools to cut co-residency with less trusted workloads?
5. Who controls edits to the agent's mounts, image, and ServiceAccount?
6. Do runtime detection/audits monitor host file changes or daemon API calls?

**Never deploy wildcard `hostPath` exceptions**—`pathPrefix: /`, shared ServiceAccounts, or loosely governed "platform" namespaces widen boundaries dangerously. Depending on the engine, policies must inspect path, type, RO, container, volume source, and align with kubelet behavior.

### 17.3. Banning Socket Mounts Is Insufficient If Admin Privileges Are Compromised

Anyone holding `cluster-admin` or cloud/node admin rights can edit admissions, patch workloads, spawn privileged DaemonSets, or access data via alternate paths. Separation of duties, approval/break-glass controls, and off-cluster auditing remain essential. If `cluster-admin` itself is in the adversary model, evaluate isolated clusters/accounts rather than relying solely on in-cluster admission.

## 18. Detecting and Responding When a Pod Has Unauthorized Privileges or Mounts

### 18.1. Signals Warranting Alerts

- New Pod declares `securityContext.privileged: true`, dangerous `capabilities.add`, or `allowPrivilegeEscalation: true`.
- New Pod/DaemonSet enables `hostPID`, `hostNetwork`, `hostIPC`, or un-allowlisted `hostPath`.
- Declarations referencing `/var/run/docker.sock`, `/run/containerd/containerd.sock`, host credential directories, node device paths, or runtime socket variants.
- App suddenly mounts a Secret/PVC/CSI driver outside its data access matrix.
- Namespace downgraded from `restricted` to `baseline/privileged`, or webhook/`ValidatingAdmissionPolicy` disabled.
- CI policy tests skipped or scan paths altered so rendered Pod templates escape checks.
- Runtime logs show processes touching devices, host files, foreign filesystems, or unexpected network/cloud APIs.
- Kubernetes API audit shows unfamiliar actors authorized to modify Pods, admission bindings, Namespaces, ServiceAccounts, or PV/CSI resources.

### 18.2. Standard Response Procedure

1. **Triage:** identify namespace, Pod, controller, image digest, node, ServiceAccount, creation/patch time, API caller, and which policy should have blocked it.
2. **Preserve evidence:** save API audit records, admission responses, accepted PodSpecs, GitOps commits, CI policy outcomes, image provenance, and node/CSI/runtime telemetry; omit raw tokens/Secret values from reports.
3. **Assess blast radius:** list containers/init/ephemeral containers, host namespaces, capabilities, volume sources, and mounts; if `hostPath`/sockets were used, check affected nodes and co-located Pods.
4. **Approved mitigation:** pause creation paths for violating Pods, tighten egress/credentials, isolate the workload or node per incident runbook; weigh availability impact before deleting/draining.
5. **Verify backends:** check whether Secrets/PVCs/CSIs/host files were read/written/deleted, check snapshots/backups, and check exposed cloud IAM/node credentials.
6. **Recover:** fix templates/values, RBAC/admission/allowlists; redeploy from verified digests; on suspected node compromise, reprovision trusted nodes rather than merely editing YAML.
7. **Verify denial:** run the same negative manifest via server-side dry-run on sandbox/canary; inspect policy logs and confirm no out-of-policy Pods remain running.
8. **Close incident:** assign owner, root cause, exposure window, credentials rotated, lessons learned, and new CI/admission tests plus detections.

### 18.3. Case Example: Socket Mount Appears After a Chart Upgrade

A new chart version adds:

~~~yaml
volumes:
  - name: engine
    hostPath:
      path: /run/containerd/containerd.sock
      type: Socket
~~~

**Never run this manifest.** If the container can talk to the socket, it may gain node-level runtime control. Response steps:

1. Trace the PR/chart revision and approver; check whether CI rendered the chart or scanned only `values` files.
2. Find every Pod/DaemonSet declaring volume `engine`, all mounts referencing it, and the nodes hosting them.
3. Check PSA/admission exceptions: why wasn't `hostPath` blocked?
4. Isolate/remediate based on impact; if socket interaction is suspected, investigate the whole node and co-located workloads.
5. Add rules denying `hostPath` **by volume source**, not solely matching the string `docker.sock`.
6. Run negative tests covering containerd/CRI-O socket paths, symlinks/aliases, and real platform socket paths.

### 18.4. Case Example: Pod Mounts an "Approved-Name" PVC with the Wrong Owner

A VAP checking only `claimName=approved-data` PASSES if an actor in the namespace can create or swap the PVC bearing that name. Check who can manage claims, verify trusted owner metadata and backends, and inspect snapshots/restores and StorageClasses. **Fixing a name-based policy does not undo unauthorized data access that already occurred.**

### 18.5. Case Example: Fail-Open Admission During an Outage

When a webhook errors with `failurePolicy: Ignore`, Pod requests proceed unvalidated. You must:

- Bound the outage duration, webhook scope, and Pods created during that window;
- Audit newly created Pods for risky privileges/mounts;
- Restore policy enforcement, prioritizing HA/monitoring;
- Decide remediation and notify security/SRE per incident severity.

Never equate "webhook is healthy again" with "every Pod created during the outage is safe".

## 19. Pre-Release Acceptance Checklist

| Group | Verification Question | Passing Evidence |
| --- | --- | --- |
| Image/supply chain | Does image have digest, scan, SBOM/signature, and provenance per policy? | Artifact attestations and release pipeline |
| Privileged | Do all containers/init/ephemeral containers leave privileged off? | Rendered YAML + live PodSpec + admission |
| No privilege escalation | Are `allowPrivilegeEscalation: false` and capability limits set? | PodSpec, policy results, runtime check |
| Linux process identity | Are `runAsNonRoot`/UID/GID properly configured? | PodSpec + runtime `id` |
| Seccomp/LSM | Are profiles supported and enforced per node pool? | Node profile inventory, runtime/audit evidence |
| Host namespaces | No `hostPID/hostIPC/hostNetwork` outside exceptions? | Admission tests and PodSpec |
| HostPath/sockets | All host or runtime socket mounts denied for apps? | PSA/VAP/OPA negative tests |
| Host devices | No unauthorized host devices/device plugins granted? | Device inventory and owner approval |
| Rootfs | RO rootfs set if required by policy, with dedicated scratch? | Live `mountinfo` and write-denial test |
| PVC | Claim name, owner, StorageClass, access mode, and backend approved? | PVC/PV/CSI inventory, allowlist |
| Secret/projected | Only required secrets/tokens mounted; valid audience/rotation? | Workload identity/Secret review |
| Writable data | Valid mount paths, `readOnly`, quotas, and UID/GID/ACLs? | Positive/negative file tests |
| `subPath` | Inspected `subPath/subPathExpr` and source mapping? | Rendered PodSpec and path review |
| PSA | Appropriate enforce/warn/audit, policy version, minimal exemptions? | Namespace labels, API audits |
| Custom policies | Allowlists cover PVCs/Secrets/CSIs/mount paths per service? | VAP/Rego/Kyverno/Gatekeeper tests |
| Controllers | Deployment/StatefulSet/DaemonSet/Job/CronJob templates scanned? | Rendered manifests and CI logs |
| Admission | Denied on the API server, not just client-side scans? | Server dry-run evidence + canary |
| RBAC | Dev/CI barred from editing policies or using privileged SAs? | RoleBindings, effective permissions, audits |
| GitOps | Live objects match desired state; mutations inspected? | Drift report |
| Runtime | No violating running Pods; logs/alerts active? | Inventory and SIEM/eBPF/runtime monitors |
| Exceptions | Scoped, owned, timebound, independently reviewed? | Approved exception tickets |
| Recovery | Rollback, webhook/PSA outage, and forensic plans ready? | Runbooks, canary/DR tests |

**Lesson Passing Criteria:** Learner accurately distinguishes privileged/host capabilities from data mount permissions; knows PSA/PSS blocks `hostPath` yet does not filter PVCs by name; proves policy denials for the exact intended reason; protects controller templates, admission, and runtime; and never launches a live dangerous Pod just to prove it would be rejected.

## 20. Self-Assessment Questions

**Q1.** The image is signed, scanned for CVEs, and has zero critical flaws. Can the `privileged` denial policy be skipped on deploy?

**Q2.** Does `readOnlyRootFilesystem: true` stop a container from writing to an RW-mounted PVC?

**Q3.** How do PSS Baseline and Restricted treat `hostPath`?

**Q4.** If `hostPath` is mounted `readOnly: true`, is the Pod exempted from PSA Restricted?

**Q5.** Does PSS Restricted enforce that PVC `finance-prod-db` can only be mounted by ServiceAccount `payments:db`?

**Q6.** An app lacks `get secrets` permission yet can create Pods in the namespace. Why must `volumes[].secret` still be checked?

**Q7.** Why check `initContainers` and `ephemeralContainers` instead of only `containers[0]`?

**Q8.** Does `kubectl apply --dry-run=client` prove API admission actually rejects the manifest?

**Q9.** A `kubectl apply --dry-run=server` fails due to an API server connection error. Can the negative policy test be marked PASS?

**Q10.** A Deployment is created successfully while its child Pods are rejected by PSA. Is this impossible?

**Q11.** Between a `hostPath` and a PVC, is one universally secure in every case?

**Q12.** Why must an admission policy checking `claimName == "approved-data"` still control PVC creation/modification rights?

**Q13.** Why is banning `/var/run/docker.sock` via exact string match insufficient?

**Q14.** Does `volumeMounts[].readOnly: true` stop a process from reading a Secret and exfiltrating it over egress?

**Q15.** Why must pipelines scan YAML after rendering Helm/Kustomize?

**Q16.** If an organization enforces PSA Restricted, might it still need custom admission to mandate `readOnlyRootFilesystem: true`?

**Q17.** When a webhook has `failurePolicy: Ignore` and errors out, what is the risk to Pod creation?

**Q18.** Why must permissions to edit Namespace labels used for policies be restricted?

**Q19.** For a DaemonSet genuinely needing host mounts, should exemptions be granted broadly by namespace or narrowly by workload/identity/path?

**Q20.** A Pod has no direct `hostPath`, yet mounts a CSI-managed PVC. Can you declare zero host/backend access risk?

### Suggested Answers

1. **No.** Image integrity and runtime privileges are separate layers; privileged mode amplifies damage from any compromised image.
2. **No.** RO rootfs locks only the rootfs; RW volumes remain writable per filesystem permissions.
3. **They block `hostPath`** for app Pods per the standard; Restricted adds additional requirements.
4. **No.** `hostPath` remains disallowed by volume type; the RO flag grants no PSS exemption.
5. **No.** PSA does not enforce PVC allowlists by name/ServiceAccount/data owner; separate policies and RBAC/storage controls are needed.
6. Because Pod creation lets the Pod reference a Secret and read it via volumes/env inside the namespace, even if the caller cannot directly GET the Secret.
7. Because those containers can also request dangerous Linux privileges, volumes, and host access.
8. **No.** Client validation does not substitute for API server admission.
9. **No.** You must confirm the response is a denial from the target policy, not an infrastructure/RBAC/schema failure.
10. **No.** Controller creation and Pod creation are separate API requests; admission can reject child Pods.
11. **Neither is automatically safe.** `hostPath` risks host exposure; PVCs still require storage IAM/ownership/ACLs/allowlists.
12. Because authorized actors could alter what that PVC name or backend points to; string matching alone does not prove data ownership.
13. Nodes may use containerd/CRI-O sockets, alternate paths, symlinks/mount aliases, or equivalent host APIs; check sources/drivers/paths by policy.
14. **No.** RO blocks writes, not reads or exfiltration.
15. Because templates/charts and values can generate a PodSpec differing from raw inputs; checking final manifests catches more than grepping values.
16. **Potentially yes.** RO rootfs is not a universal mandatory requirement of PSS Restricted.
17. Requests can proceed unvalidated by that policy, opening a fail-open window needing auditing and incident handling.
18. Because actors able to remove labels or downgrade levels can bypass selector-driven or PSA enforcement.
19. Narrowly by workload/identity, mount source/path, RO/RW, node pool, owner, and expiry; broad namespace exemptions widen blast radius.
20. **No.** Inspect PV/StorageClass/CSI/backends, cloud IAM, driver privileges, and other writers.

## 21. References

- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, Restricted models and restricted Pod fields.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit labels, policy versions, and exemptions.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validation, policy bindings, namespace selectors, and failure policies.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): validating/mutating webhooks, timeouts, `failurePolicy`, and dry-runs.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root UID/GID, capabilities, seccomp, `fsGroup`, read-only filesystems.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `hostPath`, `emptyDir`, `projected`, CSI, ConfigMap, Secret, and PVC volumes.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, accessModes, and data lifecycle.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): CSI provisioning and storage policies.
- [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): Secrets permissions and lifecycle.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): restricting Pod, ServiceAccount, RoleBinding, and policy update permissions.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): logging actors and admission decisions.
