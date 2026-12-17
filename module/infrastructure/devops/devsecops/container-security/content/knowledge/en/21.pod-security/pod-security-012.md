# Reviewing the Entire Pod Template Before Deployment

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Pod Security  
> **Focus:** Inspecting the **entire Pod template that is actually deployed**, not just the main application container: images, identity, Linux privileges, networking, secrets, volumes, runtime, scheduling, resources, admission, and post-rollout evidence.

## 1. Learning Objectives and Real-World Scenario

After this lesson, learners can:

1. Locate the exact `PodSpec`/`PodTemplateSpec` position across Deployment, StatefulSet, DaemonSet, ReplicaSet, Job, CronJob, and standalone Pod.
2. Distinguish between **source manifests**, Helm/Kustomize-rendered manifests, API-server accepted configurations, controller templates, and actual Pods after mutation.
3. Inventory all container types without omission: `containers`, `initContainers` (including sidecars via the restartable init container mechanism where supported), and `ephemeralContainers` added for debugging.
4. Evaluate image digests, provenance, SBOM/vulnerabilities, Linux privileges, `securityContext`, `ServiceAccount`, RBAC/IAM, secrets, `hostPath`, networking, CNI, CSI, and resources.
5. Perform safe verification checks: static review, Helm/Kustomize rendering, `kubectl --dry-run=server`, read-only audits, and negative admission tests on a lab cluster.
6. Explain the boundaries between **Pod Security Standards/Admission**, additional policy engines, CI gates, and runtime enforcement verification.
7. Produce a **review record with an accountable owner, findings, evidence, a BLOCK/APPROVE/EXCEPTION decision, and a rollback plan**.

**Scenario:** a `payments-api` Deployment is inspected visually: the image is signed, the main container runs as a non-root UID, the root filesystem is read-only, and no host data is mounted. After deployment, a sidecar enabled through Helm values runs privileged and mounts the runtime socket; meanwhile, the ServiceAccount automatically receives a token with unnecessary Kubernetes API permissions. The team only reviewed the original Deployment file in the repository, overlooking the rendered template and the actual Pod created.

The incident does not necessarily lie in the image or the Kubernetes kernel: **the review scope was incomplete**. A workload that looks secure on paper can still become insecure after template expansion, mutation, or when another container in the same Pod holds broad permissions. The workflow in this lesson is a pre-release DevSecOps control gate, building on image builds, CVE/SBOM, secrets, registries, Linux privileges, Kubernetes isolation, and runtime monitoring.

**Principle:** **review the entire template accurately, at the right time, with the right scope, and then verify the actual state.** A successful `kubectl apply` result does not by itself prove that the workload meets all security requirements.

## 2. Where Is the Pod Template? It Is Not Just `spec.containers`

### 2.1. Location by Workload Resource

| Kubernetes resource | PodSpec path containing containers/volumes/securityContext | What must be reviewed |
|---|---|---|
| `Pod` | `.spec` | Directly declared Pod |
| `Deployment` | `.spec.template.spec` | Every Pod created by new ReplicaSets |
| `ReplicaSet` | `.spec.template.spec` | Pod replicas managed by the ReplicaSet |
| `StatefulSet` | `.spec.template.spec` | Pods with stable names/identities; relationship to volumeClaimTemplates |
| `DaemonSet` | `.spec.template.spec` | Pods on matching nodes, often sensitive to node privileges |
| `Job` | `.spec.template.spec` | Batch Pods, service account, and cleanup |
| `CronJob` | `.spec.jobTemplate.spec.template.spec` | Pods created indirectly via a Job on each schedule |
| `ReplicationController` | `.spec.template.spec` | Legacy controller type that can still be encountered |
| `PodTemplate` object | `.template.spec` | Pod template stored as an object; does not create Pods on its own |

Additional resources such as custom workload operators/CRDs may manage Pod templates at **custom paths defined by the CRD**. Do not guess based on field names: read the schema and inspect **actual Pods** created by the operator within the authorized scope.

### 2.2. Do Not Confuse Three Types of Labels/Selectors

For a Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  labels:
    department: finance            # Labels on the Deployment object
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api                    # Labels on new Pods
        security-zone: payments
    spec:
      containers:
        - name: api
          image: registry.example.invalid/api@sha256:<approved-digest>
```

**The labels that matter for networking/observability/admission are the actual labels on the Pod**, which typically start from `spec.template.metadata.labels` and may be modified by mutating admission. `metadata.labels` on the Deployment **do not automatically propagate** into Pod labels. Service and NetworkPolicy selectors must match the exact Pod labels and namespace; otherwise, the Pod may fail to receive Service traffic or fail to be selected by the expected policy.

### 2.3. Three Container Groups That Must Be Checked

- **Regular containers:** located in `spec.containers[]`; includes apps, conventional proxy sidecars, exporters, and log agents.
- **Init containers:** located in `spec.initContainers[]`; run before the app and can operate on shared volumes. Kubernetes provides **restartable init containers** using `restartPolicy: Always` on an init container when supported by the version/cluster, commonly used as sidecars. Do not skip them simply because they are in the init array.
- **Ephemeral containers:** added **to an existing Pod** through an API subresource for debugging; not typically declared directly in a Deployment template. You must review `pods/ephemeralcontainers` RBAC permissions, debugging policies, auditing, and post-release security impact.

**Note:** not every Pod supports or runs every container type in the exact same way; ephemeral debug containers have distinct field restrictions and should not be confused with init or regular containers.

### 2.4. A Template Can Change Without Changing the Source Deployment

This can happen because:

- A Helm template enables a sidecar when a flag is turned on in `values-production.yaml`.
- Kustomize overlays add `volumeMounts` or a `securityContext` different from the base.
- An operator or custom controller generates Pods from a custom CRD.
- A mutating admission webhook adds a proxy sidecar, environment variables, volumes, or modifies defaults.
- A controller updates the template due to a rollout or GitOps drift.
- An ephemeral container is created directly on a Pod for debugging.

Therefore, review **at least** three artifacts: **(A) source + values/overlays**, **(B) rendered manifest before sending to the API**, and **(C) effective PodSpec/Pod status after creation**. Approving A while skipping B/C creates a control gap.

## 3. Review Flow from Git to Running Process

```mermaid
flowchart TD
    S["Source: Helm chart / Kustomize / raw YAML"] --> R["Render with environment-specific values and overlays"]
    R --> V["Static review: all Pod templates"]
    V --> A["Server-side dry-run / admission preview"]
    A --> D{"Policy + security gates passed?"}
    D -- "No" --> F["BLOCK or approved exception"]
    D -- "Yes" --> C["Signed release + controlled deployment"]
    C --> P["Pod created; mutating admission + scheduling"]
    P --> K["Kubelet / CRI / runtime execution"]
    K --> E["Runtime verification: imageID, UID, mounts, network, logs"]
    E --> M["Continuous monitoring / drift detection"]
```

### 3.1. Evidence Checkpoints

| Checkpoint | Contents | What Is Not Yet Proven |
|---|---|---|
| Git source | Templates and values by commit/tag | Does the final render match the source? |
| Render | Complete YAML the pipeline intends to apply | Will the API server accept it? Any webhook mutations? |
| Static test | Regex/schema/OPA/Conftest/Kyverno CLI depending on the system | Is the admission policy actually enforced? |
| Server-side dry-run | API validation and dry-run-capable admission at check time | Will Pods created later by a controller pass every rule? |
| Actual Pod admission | Pod accepted/modified by API admission | Do kernel/CNI/CSI enforce the policies? |
| Runtime evidence | Container imageID, process UID/GID, mount flags, network flows | Has configuration drifted after the check? |
| Audit/monitoring | Tracking changes and exceptions | Are there no incidents just because there are no alerts? |

A subtle point: running `kubectl apply --dry-run=server` on a **Deployment or CronJob** validates the controller object **without creating child Pods**. Kubernetes Pod Security Admission may emit warnings on workload templates, but **controller dry-run must not be treated as a guarantee that future Pods will be admitted**. Test a representative PodSpec separately in a lab cluster or observe the controller creating Pods under properly configured admission policies.

### 3.2. Environment-Based Review Principles

- Use the **exact production values/overlays**, not just local default values.
- Inspect chart dependencies, image overrides, secret references, and runtime configuration.
- Diff rendered manifests between staging and production; evaluate differences in privileges, ServiceAccount, hostPath, and egress.
- Store the hash/release provenance of the rendered manifest in the pipeline if supported by the system.
- Separate permissions among those who render, approve, publish images, and deploy; never place production credentials into lab exercises.
- If the admission API or signer service fails, fail-open/fail-closed decisions must follow policy and risk owner approval, not guesswork.

## 4. Image, Registry, and Supply Chain Checklist

### 4.1. Image References

| Question | Control |
|---|---|
| Which registry does the image come from? | Organizational registry allowlist, TLS trust |
| Are mutable tags such as `latest` used? | Prefer pinning an approved digest |
| Is the image referenced with `sha256:<digest>`? | Verify digest, platform architecture, release attestation |
| Is the image signed and is the signer/issuer verified? | Dedicated CI/admission verification policy |
| Do SBOM and CVE gates PASS? | Scanner + risk assessment; not merely a passing build |
| Does the image contain secrets, SSH keys, or unnecessary packages? | Secret scan, Dockerfile review, image content |
| How are registry pull credentials provided? | Scoped imagePullSecrets or platform node identity |

Pinning example:

```yaml
containers:
  - name: api
    image: registry.example.invalid/payments/api@sha256:<64-hex-digest-approved>
    imagePullPolicy: IfNotPresent
```

This is a **placeholder**, not a valid runnable image. `imagePullPolicy: Always` does not replace digest pinning: with a mutable tag, each pull can still point to different content. `IfNotPresent` with a digest and admission verification must be evaluated as part of the overall release policy; pre-cached data does not by itself prove a trusted source.

### 4.2. Do Not Confuse Three Forms of Verification

1. **Scan/SBOM:** reveals components and potential vulnerabilities, subject to scan scope and freshness.
2. **Signature/provenance:** verifies that the artifact is tied to an approved signer, build identity, and release chain.
3. **Runtime permissions:** whether the Pod is granted privileged mode, hostPath, broad ServiceAccount/IAM, or risky networking.

An image with a valid signature can still run as root with `privileged: true` if policy allows it. Conversely, a Restricted Pod does not guarantee a clean image or sound build provenance.

### 4.3. Separation of Responsibilities

- **App/Release:** selects images, patches dependencies, generates SBOM/provenance, registers the appropriate signer.
- **Registry/Platform:** secures the registry, pull auth, retention, auditing, and admission integration.
- **Security/IAM:** defines signer trust policies, CVE exceptions, and release thresholds.
- **SRE:** rolls out by digest, compares Pod `imageID` against the release record, performs authorized rollbacks.

## 5. Pod Identity: ServiceAccount, RBAC, Cloud IAM, and imagePullSecrets

### 5.1. ServiceAccount Is Not a Linux UID

```yaml
spec:
  serviceAccountName: api-reader
  automountServiceAccountToken: false
```

- `serviceAccountName` selects the Kubernetes workload identity; RBAC binds to the ServiceAccount when calling the Kubernetes API.
- `automountServiceAccountToken: false` prevents automatically mounting the Kubernetes API token into the Pod when the app does not need it. It does not strip RBAC permissions from the ServiceAccount in the cluster and **does not directly disable a provider's cloud workload identity**.
- UID/GID are determined by `securityContext` and enforced by the kernel, which is **distinct from** ServiceAccount RBAC.
- Cloud workload identity (e.g., federation/roles bound to a ServiceAccount) is established through provider/platform-specific mechanisms and IAM trust policies.

### 5.2. Review Questions for Tokens and Permissions

1. Does the application actually call the Kubernetes API? If so, which verbs, resources, and namespaces does it need?
2. Is a dedicated ServiceAccount used, or is it accidentally using `default`?
3. Are there broad RoleBindings/ClusterRoleBindings such as `cluster-admin`, `secrets list/watch`, or `pods/exec`?
4. Are tokens mounted into every container even if only one sidecar needs them? Some projected volumes may be added via mutation; inspect the actual Pod.
5. Do tokens have an appropriate audience/expiration if projected serviceAccountTokens are used? How are rotation and revocation tracked?
6. Does the workload's cloud IAM role have broader permissions than needed? Are node roles and workload roles mixed?
7. Are `imagePullSecrets` created and scoped to the namespace without containing plaintext credentials in Git or logs?

**Do not use `automountServiceAccountToken: false` as an excuse to skip RBAC/IAM review.** If a user has permission to `create pods` in a namespace, they may be able to run a Pod with an existing ServiceAccount in that namespace depending on admission/policy mechanisms and API capabilities; RBAC and workload-creation authorization policies must be designed properly.

## 6. Linux Privileges: Inspect Every Container-Level securityContext

### 6.1. Fields to Cross-Check

| Field | Scope | Controls to Evaluate |
|---|---|---|
| `runAsUser/runAsGroup` | Pod or container | Non-zero numeric UID/GID where appropriate; volume ownership |
| `runAsNonRoot: true` | Pod or container | Prevents the container from running as root via runtime/kubelet checks |
| `allowPrivilegeEscalation: false` | Container | Reduces privilege escalation via setuid/file capabilities where supported |
| `privileged: false` | Container | Disallows broad host privileges of privileged mode |
| `capabilities.drop: ["ALL"]` | Container | Drops default Linux capabilities; only add back when needed and reviewed |
| `seccompProfile.type: RuntimeDefault` | Pod or container | Uses the runtime's default seccomp profile for the environment |
| AppArmor/SELinux settings | Depends on K8s version and host | LSM confinement; verify policy/namespace/node support |
| `readOnlyRootFilesystem: true` | Container | Read-only rootfs; does not automatically make mounted volumes read-only |
| `procMount` | Container | Avoid exposing unmasked `/proc` unless strictly necessary |
| `hostUsers: false` | Pod (user namespaces, if supported) | Must verify version, CRI/CNI/CSI; do not assume support across all nodes |

**Important note:** Pod-level `spec.securityContext` only holds certain settings (UID/GID, fsGroup, seccomp...), while `readOnlyRootFilesystem`, `allowPrivilegeEscalation`, `privileged`, and capabilities belong to **container securityContext**. Container-level fields can override several Pod-level fields; review every container type.

### 6.2. Reduced-Privilege Container Pattern

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 10001
  runAsNonRoot: true
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
```

This is a **container** block, not an entire PodSpec. An app needing low ports, filesystem writes, or special syscalls must be tailored to justified requirements with evidence. Running non-root does not prevent SSRF, and `readOnlyRootFilesystem` does not prevent writing to a writable `emptyDir`, PVC, or mounted hostPath.

### 6.3. Combinations That Must Block a Release

- `privileged: true` on an app or sidecar container without an approved exception.
- Adding `SYS_ADMIN`, `NET_ADMIN`, or a broad list of capabilities without proven need.
- `allowPrivilegeEscalation: true` or inability to verify actual baseline compliance.
- Root UID 0 with `runAsNonRoot: false` used to work around permission errors.
- `hostPID`, `hostIPC`, or `hostNetwork` outside policy.
- `procMount: Unmasked` or relaxed `/proc` protections without review.
- Debug/ephemeral containers with broader privileges than the main Pod and without an authorization process.

**Do not assume `privileged: false` is sufficient** if the Pod still has a runtime socket, sensitive hostPath, broad IAM, or RW volumes pointing to host data. Review all layers together.

## 7. Filesystem and Volumes: Host Paths That Are Easily Missed

### 7.1. Volume Sources to Identify

| Type | Characteristics | Security Questions |
|---|---|---|
| `emptyDir` | Tied to Pod lifecycle, disk or memory | Does temporary data have quotas, permissions, and cleanup? |
| `persistentVolumeClaim` | Persistent storage via CSI/storage | Permissions, encryption, RPO/RTO, tenant isolation? |
| `configMap` | Non-secret configuration | Were secrets accidentally placed into a ConfigMap? |
| `secret` | Sensitive data from a Kubernetes Secret | Scope, RBAC, rotation, file modes, exposure? |
| `projected` | Combines multiple sources, possibly tokens | Are audience/expiration/token mounts actually needed? |
| `hostPath` | Direct path on the node | Is it mounting a socket, `/etc`, `/var/lib/kubelet`, `/`, or host files? |
| `csi`, `ephemeral` | Storage plugin/inline CSI depending on type | Driver trust, access mode, lifecycle, encryption? |

### 7.2. One Volume Can Have Different Read-Write Modes Per Container

```yaml
# Logic excerpt for review; not a standalone runnable manifest.
volumes:
  - name: shared
    emptyDir: {}
containers:
  - name: producer
    volumeMounts:
      - name: shared
        mountPath: /work
        readOnly: false
  - name: consumer
    volumeMounts:
      - name: shared
        mountPath: /input
        readOnly: true
```

The consumer cannot write via `/input`, yet the producer can still modify the data the consumer reads. If the producer processes Internet input, this is a **trust boundary** that requires controls (format validation, checksums, least privilege, separate volumes). A read-only rootfs on both containers **does not make a shared RW volume immutable**.

### 7.3. Why Are hostPath and Runtime Sockets Red Flags?

`hostPath` points directly to the filesystem of the **node running the Pod**, not the machine running `kubectl`. A read-write mount with matching UID/GID permissions can modify host files that persist after the Pod is deleted. Specifically, mounting a Unix socket such as `/run/containerd/containerd.sock` or the Docker socket with `readOnly: true` **does not make the daemon's API read-only**: a client permitted to connect can still send administrative operations.

Avoid:

- Host root, the kubelet directory, runtime sockets, or `/var/lib` containing node state.
- `DirectoryOrCreate`/`FileOrCreate` unexpectedly creating host files or directories at unapproved paths.
- Broad mount propagation and host namespaces when unnecessary.
- RW bind mounts or RW PVCs for apps that only need read access.
- `subPath` derived from untrusted input or overly permissive prefix-matching policies.

### 7.4. Read-Only Rootfs and Writable Paths

If the app needs `/tmp`, `/run/app`, or a cache directory:

```yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: scratch
    mountPath: /tmp
    readOnly: false
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 64Mi
```

When deploying, `securityContext` and `volumeMounts` must sit on the right container, while `volumes` sits on the PodSpec. `emptyDir` data usually survives **container restarts within the same Pod** but is lost when **the Pod is deleted/replaced**; do not use it as persistent storage. Check UID/GID/`fsGroup`, quotas, and node ephemeral storage.

## 8. Networking: What Is in the Pod Template and What Must Be Checked Outside the Pod

### 8.1. Fields to Review on PodSpec

| Field | Risk / What to Verify |
|---|---|
| `hostNetwork: true` | Uses the host network namespace, bypassing normal Pod network isolation |
| `hostPID: true` / `hostIPC: true` | Exposes host process/IPC namespaces |
| `containers[].ports[].hostPort` | Binds ports on the node; conflict risk and expanded network surface |
| `dnsPolicy`, `dnsConfig` | Does it allow arbitrary resolver bypass or break service discovery? |
| `hostname/subdomain/setHostnameAsFQDN` | Affects identity/logging/DNS; not an authorization control |
| `shareProcessNamespace` | Containers in the Pod can observe each other's processes when enabled; review against threat model |
| Pod labels/namespace | Do NetworkPolicy, Service, and identity bindings actually select the right Pods? |
| Sidecar/proxy injection | Does it add network capabilities or new traffic paths? |

**`ContainerPort` does not open a firewall or create a NetworkPolicy allow rule.** `ports.containerPort` mainly documents the port the container expects to listen on; effective reachability depends on the Pod network, Service/Ingress, NetworkPolicy, node/cloud firewalls, and gateways.

### 8.2. NetworkPolicy Is Not a Pod Template Field

A Pod has labels used by NetworkPolicy selectors, but `NetworkPolicy` itself is a **separate resource**. Before release, cross-check:

1. Pod labels after rendering and mutation.
2. Actual NetworkPolicy `podSelector`/`namespaceSelector` and `policyTypes`.
3. Required ingress/egress rules: DNS, databases, APIs, health checks, workload identity agents.
4. Does the CNI support and **enforce** NetworkPolicy, or does it merely accept the API object?
5. Does default deny actually select the Pod, and do other policies widen allow rules?
6. Are there exceptions for `hostNetwork`, link-local/node metadata, NAT, service mesh, or host-routed traffic?

NetworkPolicy allow rules are additive when multiple policies select the same Pod; "a deny-all policy" **does not override** allows from another policy. A successful Pod-to-Pod test does not by itself prove that node-local cloud metadata is blocked.

## 9. Secrets, ConfigMaps, and Runtime Environment

### 9.1. Inspect All Injection Points

Check `env`, `envFrom`, `volumeMounts`, `volumes`, startup arguments, `command`, projected secrets, `imagePullSecrets`, and configs injected via sidecars/operators. Plaintext secrets in environment variables can still be read by processes, logs, or debug endpoints depending on the threat model; avoid printing values in CI or audit scripts.

Example Secret reference **without putting values in Git**:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: payments-db
        key: password
```

You still need RBAC, platform Secret encryption at rest, rotation, logging hygiene, and process memory protection. If the application supports secret files or a secret manager, use appropriate projected volumes; do not assume either env vars or volumes are **automatically** secure in all scenarios.

### 9.2. Red Flags

- `env[].value` containing literal tokens/passwords, including "temporary tokens".
- `envFrom` pulling an entire Secret with more keys than the app needs.
- ConfigMap containing private keys or credentials.
- Logs or startup commands printing env vars or secret files.
- `serviceAccountToken` projections with overly broad audience or inappropriate duration.
- Sidecars receiving the same Secret when only the app container needs it.
- InitContainers using cloud/registry admin credentials for bootstrapping without revocation.

**Review must be done per container**, not just by looking at shared volumes in the PodSpec.

## 10. Resources, Quotas, and Stability Are Also Part of Security

### 10.1. Per-Container Requests and Limits

```yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
    ephemeral-storage: 64Mi
  limits:
    cpu: 500m
    memory: 384Mi
    ephemeral-storage: 256Mi
```

**Security review:** do not grant unbounded resources to batch jobs that render PDFs, extract archives, or process untrusted input. Disk-backed `emptyDir` usage, container logs, and writable layers can contribute to local ephemeral-storage usage depending on kubelet filesystem measurement; `emptyDir.medium: Memory` consumes memory and can contribute to OOM.

Questions to ask:

- Do all regular containers and init containers have appropriate requests/limits? Init containers have different effective resource calculations than regular containers; do not simply sum them up.
- Is `emptyDir.sizeLimit` set for large temporary data, especially upload-processing workers?
- Do persistent PVCs have appropriate quotas/backups, storage class, access mode, and encryption?
- Are there `ResourceQuota`/`LimitRange` objects in the namespace and `PriorityClass` settings affecting resources/eviction?
- Does the app enforce limits on concurrency, input size, timeouts, file counts, and retry storms?
- Can the Pod exhaust node disk/inodes or drain memory in a shared node pool?

**Resource requests/limits do not guarantee immunity against all DoS.** Sizing must be paired with load testing, metrics, and scaling/eviction procedures.

### 10.2. Health Checks Should Reflect Reality and Avoid Side Effects

| Probe | Purpose | Common Mistakes |
|---|---|---|
| `startupProbe` | Gives slow-starting apps time before liveness/readiness take full effect | Timeout too short, causing restarts during migrations |
| `readinessProbe` | Determines if the container is ready to receive Service traffic | Only checking an open port while critical downstreams are broken |
| `livenessProbe` | Detects unhealthy processes so kubelet can restart them | Calling external systems/expensive tasks, triggering cascading restarts |

- Do not put tokens in probe query strings; URLs and logs can leak them.
- Do not require health endpoints to run as admin or perform DB writes/metadata fetches.
- Do not tie liveness heavily to external networks, turning a dependency outage into a restart storm.
- Use `terminationGracePeriodSeconds` and ensure the app handles SIGTERM for clean shutdown.
- For Jobs, review `backoffLimit`, `activeDeadlineSeconds`, `ttlSecondsAfterFinished`, and concurrency; for CronJobs, review `concurrencyPolicy`, schedule, deadlines, and history limits.

### 10.3. Why Are Jobs/CronJobs Frequently Overlooked?

A cron task may run infrequently yet hold broad IAM/Secret privileges and escape the scrutiny given to long-running Deployments. Every time a CronJob creates a Job and then a Pod, the template can be affected by chart values, mutations, and mutable image tags changing over time. Review:

- The nested Pod template at `.spec.jobTemplate.spec.template.spec`.
- `concurrencyPolicy` and limits against duplicate work.
- Are secrets/tokens still needed after the job finishes?
- Network and volume write permissions of the batch worker.
- Does output data persist after Pod deletion?
- Job Pod `restartPolicy` and retry limits; prevent unintended repeated destructive operations.
- Image digest freshness across job schedules; mutable tags are not release pins.

## 11. Scheduling and Node Boundaries

### 11.1. Trust Zones and Node Resources

Fields to review in PodSpec:

- `nodeSelector`, `affinity.nodeAffinity`, `topologySpreadConstraints`, and `nodeName`.
- `tolerations`: a broad `toleration` can allow a workload to be scheduled onto a sensitive node pool, though it **does not force the scheduler to place the Pod there**.
- `priorityClassName` and `preemptionPolicy`: potential impact on other workloads.
- `runtimeClassName`: the special isolation handler must exist and be compatible on the node.
- `schedulerName`: what guarantees does a non-default scheduler provide?
- `hostNetwork/hostPID/hostIPC` and node-level identities such as workload agents.

**Self-assigned node labels are not a strong security boundary** if untrusted actors have permissions to modify node labels or create Pods that pick nodes themselves. The platform must protect labels used for node isolation and restrict permissions to modify Node/Pod affinity. Sensitive data or untrusted workloads may require separate node pools, a RuntimeClass, or dedicated sandboxes based on the threat model.

### 11.2. How DaemonSets Differ from Deployments in Blast Radius

DaemonSets typically run across **many nodes** and sometimes need host networking, hostPath, or special capabilities for node observability. Because they affect the entire node pool, overly broad permissions in a DaemonSet template can create a much larger blast radius than a regular application Pod.

Review specifically:

- Exact host paths, mount modes, and Linux capabilities; do not grant privileged mode just to read logs.
- Runtime socket permissions; mounting a socket RO does not make the API read-only.
- Scheduling tolerations, access to control-plane/system nodes, and service accounts.
- Distro/runtime/OS compatibility.
- Rolling update and rollback behavior, canary nodes, and node availability monitoring.

**Do not copy exceptions from system agents onto application workloads.**

## 12. Init, Sidecar, and Ephemeral Containers: Easily Missed Boundaries

### 12.1. Init Containers Can Modify Data Before the App Starts

For example, an init container runs as root to `chown -R` a PVC or fetch configs into a shared volume. Even though the main app runs non-root/RO, the data it consumes may have been written earlier by a highly privileged init container. Review:

1. Does the init container's image/digest comply with the trusted artifact policy?
2. Does the init `securityContext` relax `privileged`, `capabilities`, or `allowPrivilegeEscalation`?
3. Which volumes does init write to and the app read from? Is there format/integrity validation?
4. Does init use Secrets, cloud credentials, tokens, or network permissions broader than needed?
5. Can ownership/permissions be prepared outside the Pod instead of a root init running `chown -R`?
6. Is there a risk of init running again and overwriting data when the Pod is recreated?

### 12.2. Conventional Sidecars vs. Restartable Init Containers

- **Regular sidecar containers** sit in `containers[]` and run alongside the application.
- **Restartable init containers** sit in `initContainers[]` with `restartPolicy: Always` on Kubernetes versions that support sidecar containers; lifecycle and scheduling semantics differ from one-shot init containers.
- Sidecars can mount shared volumes, share the Pod network namespace, and access secrets; their permissions may be broader than the main app's.

A policy that only checks `containers[0]` misses both a proxy sidecar at `containers[1]` and a sidecar inside `initContainers`. Review **every element of both arrays**.

### 12.3. Ephemeral Debug Containers Are a Post-Deploy Risk

When an operator uses `kubectl debug`, an API subresource can attach an ephemeral container to an existing Pod. This will not necessarily appear in the Deployment source. Check:

- RBAC for `pods/ephemeralcontainers` and debug/exec/attach permissions.
- Allowed debug images and admission/policy behavior for the specific Kubernetes/distro version.
- To what extent can the debug container access the shared process namespace, volumes, secrets, or network?
- Logging/auditing of ephemeral container creation and usage lifetimes.
- Should an approved standalone node-level debug Pod be used instead of relaxing production Pod permissions?

**Do not assume every ephemeral container has the same resource/security fields as a regular container**, as the API supports a different subset of fields. For reviewers, this is a **post-deploy** privilege and observability layer requiring separate policy/access review.

## 13. Pod Security Admission, Policy Engines, and Testing Limits

### 13.1. Three Pod Security Standards Levels

| Level | Policy Orientation | Notes |
|---|---|---|
| `Privileged` | Minimal restrictions on Pod privileges | Only for system workloads with genuine need and approved exceptions |
| `Baseline` | Prevents known high-privilege escalations | Insufficient for strict hardening requirements |
| `Restricted` | More restrictive, enforces Pod hardening best practices | Does not automatically check image signing, IAM least privilege, network policies, or all org-specific fields |

Pod Security Admission operates via namespace labels and supports **`enforce`**, **`warn`**, and **`audit`** modes. Only `enforce` rejects Pods violating the active standard; `warn` and `audit` are not blocking controls.

**An important detail:** Pod Security Standards Restricted **does not enforce `readOnlyRootFilesystem: true` by default**. If this field must be mandatory, add a dedicated rule in CI/admission/policy engines.

### 13.2. What Should an Additional Policy Engine Check?

- Image digest pinning and verification of signer/issuer/provenance.
- Enforcing `readOnlyRootFilesystem: true` for app containers per organizational baseline.
- Restricting privileged/capabilities, `hostPath`, and container runtime sockets.
- Resource requests/limits, ephemeral-storage, volume types, and readOnly mounts.
- Allowed ServiceAccounts, RBAC mappings, and imagePullSecrets.
- Prohibited host networking and sensitive node selectors/tolerations.
- Mandatory labels/annotations for team/owner/data classification.
- Exceptions with defined scope, owner, approval, reason, expiration, and compensating controls.
- Policies covering Pod templates across all controllers, not just Deployments.
- Managing admission webhook fail-open/fail-closed behavior aligned with risk tolerance.

### 13.3. Running Dry-Run with Realistic Expectations

```bash
# rendered.yaml is the rendered output checked on a lab/CI machine.
kubectl apply --dry-run=client -f rendered.yaml
kubectl apply --dry-run=server -f rendered.yaml
```

**Client dry-run** partially checks syntax without validating admission behavior. **Server dry-run** sends the request to the API server for validation/admission without persisting the object, provided admission webhooks support the dry-run/sideEffects contract. It still does not run containers or prove CNI/CSI/kernel enforcement; when applied to a controller, child Pods may be validated separately later.

Always read rejection/warning outputs and namespace policy status. A dry-run PASS for a dangerous Pod on a cluster without enforcement only proves **the control gate did not block as expected**, not that the Pod is safe.

### 13.4. Avoid "Testing on Production with Dangerous Pods"

Do not apply a privileged/hostPath Pod merely to see if it gets blocked. When negative testing is needed, use **server-side dry-run in a lab namespace** under approved policies, then inspect audit logs. For reduced-privilege test Pods, you can deploy them in an isolated lab cluster and verify runtime behavior; never lower production policies to force a sample workload to run.

## 14. Flawed Example Template — For Paper Review Only

**DO NOT DEPLOY** the following manifest, not even on a production cluster. It intentionally illustrates mistakes easily missed when inspecting only the main container:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: review-me-unsafe
  namespace: hypothetical-only
spec:
  replicas: 1
  selector:
    matchLabels:
      app: review-me
  template:
    metadata:
      labels:
        app: review-me
    spec:
      hostPID: true
      automountServiceAccountToken: true
      containers:
        - name: api
          image: registry.example.invalid/team/api:latest
          securityContext:
            runAsNonRoot: true
        - name: diagnostics
          image: registry.example.invalid/diag:latest
          securityContext:
            privileged: true
          volumeMounts:
            - name: runtime
              mountPath: /run/containerd/containerd.sock
              readOnly: true
      volumes:
        - name: runtime
          hostPath:
            path: /run/containerd/containerd.sock
            type: Socket
```

**Findings that must be recorded:**

1. `hostPID: true` exposes the host process namespace.
2. `automountServiceAccountToken: true` with no demonstrated API need.
3. Both images use mutable tags without release digest or trust evidence.
4. The main container only sets `runAsNonRoot`; capabilities, seccomp, NNP, and RO rootfs are unverified.
5. The `diagnostics` sidecar runs privileged and mounts the runtime socket.
6. A runtime socket mounted `readOnly: true` **does not** restrict API calls to read-only.
7. Resource requests/limits and probes are missing.
8. No evidence of CNI, NetworkPolicy, IAM/registry policy, or node isolation.
9. The namespace is just a placeholder; admission enforcement cannot be inferred.
10. Must trace which chart values/overlays generate the sidecar to fix it at the source.

**Remediation priority:** STOP the release, remove `hostPID` and unnecessary socket/privileged access, move observability to a least-privilege channel, pin images, and inspect the full PodSpec. Do not "fix" it by removing a `docker inspect` check from a verification script.

## 15. Reduced-Privilege Reference Template for Review and Customization

The following example illustrates an API application Deployment that does not need Kubernetes API access, needs to write temporary files in `/tmp`, and uses HTTP health checks. **Placeholder images/digests and namespaces must be replaced before applying**; the actual application must support non-root execution, RO rootfs, and the health endpoints.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments-lab
  labels:
    app.kubernetes.io/name: payments-api
    app.kubernetes.io/part-of: payments
spec:
  replicas: 2
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
        security-zone: payments
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/payments/api@sha256:<approved-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          env:
            - name: TMPDIR
              value: /tmp
          volumeMounts:
            - name: scratch
              mountPath: /tmp
              readOnly: false
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
              ephemeral-storage: 64Mi
            limits:
              cpu: 500m
              memory: 384Mi
              ephemeral-storage: 256Mi
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
```

### 15.1. Checks That Cannot Be Skipped Even When the Template Looks "Clean"

- **Image:** the example uses a placeholder digest; do not run before replacing it with a real scanned/signed digest. `imagePullPolicy` and signature policies are independent.
- **Permissions:** non-root may fail to write `/tmp` if `fsGroup`/volume ownership does not match; test in a lab cluster.
- **Probes:** valid only if the app implements `/healthz` and `/readyz` properly without requiring sensitive auth tokens.
- **Resources:** numbers are illustrative; size according to actual load rather than using universal defaults.
- **Networking:** no NetworkPolicy/Service/Ingress is included in this manifest; review those resources separately.
- **IAM:** `automountServiceAccountToken: false` does not prove a narrow cloud role or proper registry auth.
- **Security:** PSS Restricted does not automatically enforce digests/signatures or RO rootfs.
- **Availability:** `replicas=2` does not automatically deliver high availability if the scheduler places both on one node; ensure placement/sizing aligns with SLOs.

### 15.2. Easily Overlooked Checks in a CronJob

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-job
  namespace: payments-lab
spec:
  schedule: "15 2 * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 900
      template:
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          securityContext:
            runAsUser: 10001
            runAsGroup: 10001
            runAsNonRoot: true
            seccompProfile:
              type: RuntimeDefault
          containers:
            - name: report
              image: registry.example.invalid/reports/job@sha256:<approved-digest>
              securityContext:
                allowPrivilegeEscalation: false
                readOnlyRootFilesystem: true
                capabilities:
                  drop: ["ALL"]
              resources:
                requests:
                  cpu: 50m
                  memory: 64Mi
                limits:
                  cpu: 200m
                  memory: 256Mi
```

This manifest is illustrative only; a real job may require output volumes and dedicated batch IAM. The critical path is **`.spec.jobTemplate.spec.template.spec`**. Do not conclude a "CronJob is safe" by checking only `schedule` and `concurrencyPolicy`.

## 16. Technical Review Record Template

| Item | PASS/FAIL Question | Evidence | Owner |
|---|---|---|---|
| Source-to-render | Matches environment's exact chart/values/overlay? | Git commit + render artifact | App/Release |
| Controller coverage | All Deployments/DaemonSets/StatefulSets/Jobs/CronJobs/Pods reviewed? | Object inventory | Platform/Release |
| Container coverage | All regular/init/restartable-sidecar/debug paths inspected? | Containers matrix | App/Security |
| Image | Digest pinned, signature/provenance/CVE gate PASS? | Scanner + signer result | Release/Security |
| Identity | ServiceAccount, RBAC, and cloud IAM scoped tightly? | RBAC bindings + IAM policy | App/IAM |
| Privileges | Non-root, capabilities, NNP, seccomp, no privileged? | Rendered PodSpec + runtime | App/Platform |
| Volumes | No hostPath/sockets; RW mounts justified? | Volume/mount matrix | Platform/Security |
| Secrets | No plaintext, narrow envFrom/volume scope? | Static scanner + references | App/Security |
| Network | No arbitrary host namespaces/hostPort; CNI policy passing? | Flows + traffic tests | App/Network |
| Resources | CPU/memory/ephemeral storage and emptyDir sizing? | Load test + quotas | SRE |
| Scheduling | Trust zone, RuntimeClass, tolerations, affinity valid? | Placement config + node pool | Platform |
| Lifecycle | Probes, graceful shutdown, retries, and cron concurrency? | Tests + logs | App/SRE |
| Admission | PSA and policy engine **enforcing** where needed? | Negative/positive admission tests | Security/Platform |
| Runtime | Pod imageID, UID/mount/permissions, and CNI behavior valid? | Post-deploy evidence | App/Platform |
| Recovery | Rollback, data persistence, backups, and alert owner clear? | Runbook + drill | SRE/Data |

**Every FAIL must include:** severity, impact, assignee, deadline, supporting evidence, mitigation/exception, and a verification check to close the finding. If evidence is missing, mark **UNKNOWN**—never flip it to PASS merely because a YAML field is present.

## 17. Lab A — Read-Only Inventory of All PodSpecs in the Cluster

**Goal:** ensure no Pod templates from CronJobs, Jobs, StatefulSets, or containers beyond the first container are missed. This lab is **Kubernetes API read-only**; it requires no root, no socket mounts, and makes no cluster changes.

**Prerequisites:** `kubectl` and `jq`, with an account granted `list/get` permissions within the appropriate scope. If `get -A` is not permitted, run per authorized namespace; do not request `cluster-admin` solely for this exercise.

### 17.1. List Managed Workloads

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,KIND:.kind,NAME:.metadata.name' \
  --no-headers
```

Inspect the object types: a CronJob may have no currently active Pod, yet its template still exists and must be reviewed. An existing Pod might have been created from an earlier template revision, so inspect the latest template as well.

### 17.2. Extract All Containers from Multiple Resource PodSpecs

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $p
  | (
      (($p.containers // [])
        | map(. + {"__type":"regular"}))
      + (($p.initContainers // [])
        | map(. + {"__type":"init"}))
      + (($p.ephemeralContainers // [])
        | map(. + {"__type":"ephemeral"}))
    )[] as $c
  | [
      ($o.metadata.namespace // "default"),
      $o.kind, $o.metadata.name,
      $c.__type, $c.name, $c.image,
      (if ($c.securityContext // {}) | has("privileged")
        then ($c.securityContext.privileged | tostring)
        else "unset" end),
      (if ($c.securityContext // {}) | has("readOnlyRootFilesystem")
        then ($c.securityContext.readOnlyRootFilesystem | tostring)
        else "unset" end)
    ] | @tsv
'
```

**Reading the output:** each row represents one container of one resource. Boolean `false` must be preserved and distinguished from `unset`; therefore the filter uses `has()` instead of `value // "unset"` (in `jq`, `//` treats `false` as falsy and falls back). For custom CRDs/operators, this `jq` snippet does not know the PodSpec path and **does not cover them**; supplement it using the operator schema. Controller templates typically do not contain `ephemeralContainers`; this field is more usefully observed on actual Pods.

**PASS:** application records have an owner, image, and identity; not just a single `containers[0]` line. If the cluster returns an RBAC error, record the restricted scope rather than interpreting it as "no Pods exist."

### 17.3. Inspect a Specific CronJob

```bash
ns="payments-lab"
job="report-job"

kubectl -n "$ns" get cronjob "$job" \
  -o jsonpath='{.spec.jobTemplate.spec.template.spec.containers[*].name}{"\n"}'

kubectl -n "$ns" get cronjob "$job" \
  -o jsonpath='{.spec.jobTemplate.spec.template.spec.serviceAccountName}{"\n"}'
```

Replace the names with your actual lab CronJob. If `serviceAccountName` is empty, Kubernetes typically uses the `default` service account in the namespace; **do not** infer from this that tokens are not mounted or that RBAC permissions are minimal. Also inspect `automountServiceAccountToken`, bindings, and created Pods.

### 17.4. Post-Lab Findings Log

| Finding | Source | Who Fixes | Who Verifies |
|---|---|---|---|
| CronJob uses mutable tag | Job template | Release owner | Image policy owner |
| Sidecar missing seccomp/RO | Containers array | App/Sidecar owner | Security/Platform |
| Init container runs as root | Init containers array | App/Platform | Security |
| RuntimeClass not supported on nodes | PodSpec and node pool | Platform | SRE |
| HostPath from DaemonSet | Volumes + mounts | Agent owner | Platform/Security |

## 18. Lab B — Reviewing Volumes, Host Namespaces, and Scheduling (Read-Only)

**Goal:** demonstrate why a non-root result on the main container is insufficient to declare the entire Pod safe.

### 18.1. Filter hostPath Across Pod Templates and Current Pods

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $s
  | ($s.volumes // [])[]
  | select(.hostPath != null)
  | [
      ($o.metadata.namespace // "default"),
      $o.kind, $o.metadata.name,
      .name, .hostPath.path,
      (.hostPath.type // "Unset")
    ] | @tsv
'
```

The output does not tell you whether the mount is RO or RW in each container; you must cross-reference `volumeMounts[].name` with `volumes[].name` and inspect the mode in **every** container.

### 18.2. Filter Pods with Host Namespaces or ServiceAccount Auto-Mount

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $s
  | [
      ($o.metadata.namespace // "default"),
      $o.kind, $o.metadata.name,
      ($s.hostNetwork // false | tostring),
      ($s.hostPID // false | tostring),
      ($s.hostIPC // false | tostring),
      ($s.serviceAccountName // "default"),
      (if $s | has("automountServiceAccountToken")
       then ($s.automountServiceAccountToken | tostring)
       else "unset" end)
    ] | @tsv
'
```

**Explanation:** `automountServiceAccountToken: unset` in the PodSpec does not by itself prove whether a token **is** or **is not** mounted; the ServiceAccount and admission policies may determine it. Inspect the actual Pod and projected volumes if needed. Similarly, a Pod without `hostNetwork` can still reach internal endpoints if CNI/egress permits.

### 18.3. Review Labels and NetworkPolicy Outside the Pod

```bash
ns="payments-lab"
kubectl -n "$ns" get pods --show-labels
kubectl -n "$ns" get networkpolicy
kubectl -n "$ns" describe networkpolicy
```

These are API-level facts; they do not yet measure the actual CNI datapath. If a Service label selector fails to match Pod labels, application reachability can fail even when the container is healthy. If a default-deny NetworkPolicy does not select the Pod, the application may retain unexpected outbound access.

**PASS:** the report clearly distinguishes the type of evidence: *PodSpec says*, *policy object says*, or *traffic test proves*. Do not conflate all three into a single claim.

## 19. Lab C — Rendering Helm/Kustomize and Inspecting the Exact Manifest to Deploy

**Goal:** obtain the **final manifest** of a release before sending it to the Kubernetes API. Commands are illustrated on an **existing** lab repository/chart; there is no task to download untrusted charts or access production credentials.

### 19.1. Helm Chart

```bash
# Run in a lab project containing real chart and values files.
helm lint ./charts/payments
helm template payments ./charts/payments \
  --namespace payments-lab \
  -f values-common.yaml \
  -f values-lab.yaml \
  > rendered-helm.yaml
```

**Important:** `helm template` does not contact the API server in standard template mode; templates using `lookup`, cluster capabilities, or conditional logic can produce different output during actual install/upgrade. Therefore, compare both the actual release manifest and admission behavior; do not treat `helm template` as proof of a safe deployment.

Cross-check the rendered manifest against Git:

```bash
grep -nE 'kind:|image:|privileged:|hostPath:|hostNetwork:|serviceAccountName:|readOnlyRootFilesystem:' \
  rendered-helm.yaml
```

`grep` is only an **initial filter**, insufficient for parsing YAML or inspecting all nested fields; policy engines and structured manifest reviews remain mandatory.

### 19.2. Kustomize Overlay

```bash
kubectl kustomize ./overlays/lab > rendered-kustomize.yaml

kubectl apply --dry-run=client -f rendered-kustomize.yaml
kubectl apply --dry-run=server -f rendered-kustomize.yaml
```

Neither dry-run command persists objects, but **server dry-run invokes the API/admission path** if supported by the environment. If charts/overlays only exist for production and contain sensitive references, use an appropriately authorized CI environment rather than running from a personal kubeconfig.

### 19.3. Drift Detection Matrix

| Change | Risk | What the Reviewer Must Do |
|---|---|---|
| Values enable `sidecar.enabled` | New container may lack `securityContext` | Enumerate all containers after rendering |
| Overlay adds `hostPath` | Node privileges exposed | Check volume type/path and mount mode |
| Helm changes ServiceAccount | Different K8s RBAC/cloud IAM | Check IAM mapping and RBAC |
| Annotation enables proxy injection | Actual Pod differs from source manifest | Inspect effective PodSpec after admission |
| Tag overridden in production | Release image differs from staging | Verify image digest/provenance, not just tag |
| CronJob schedule uses different values | Batch job unscanned/unpinned | Review `jobTemplate.spec.template` |
| Resources/affinity patched | Eviction/trust zone changed | Check requests/limits/node pool/policies |

### 19.4. PASS Evidence for the Pipeline

Record the commit SHA, chart version, overlay/values, hash or artifact of the rendered manifest, policy version, and CI result. The rendered artifact should be stored in an approved artifact/CI system without writing secrets to output files or logs.

## 20. Lab D — Negative/Positive Admission Tests in a Lab Namespace

**Goal:** validate the **actual Pod** creation path, not just controllers. Only test dangerous manifests using **server-side dry-run**; never run a privileged Pod.

**Prerequisites:** a kind/lab cluster you own, with permissions to create namespaces and set PSA labels. Do not alter production namespaces and do not disable policies when encountering errors.

### 20.1. Create a Lab Namespace with Restricted Enforcement

```bash
# Run only on your own lab cluster.
kubectl create namespace pod-review-lab

kubectl label namespace pod-review-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  --overwrite

kubectl get namespace pod-review-lab --show-labels
```

Only use `--overwrite` on a namespace **you just created yourself**. If the namespace already exists, choose another lab name and do not touch another team's labels. Production should pin a tested policy version if organizational standards require stability across Kubernetes upgrades.

### 20.2. Non-Compliant Pod — **Do Not Apply for Real**

Save as `unsafe-review.yaml` in the lab directory:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-review
  namespace: pod-review-lab
spec:
  hostPID: true
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
```

Dry-run only:

```bash
kubectl apply --dry-run=server -f unsafe-review.yaml
```

**Expected result:** the API server rejects the Restricted violations (`hostPID`, `privileged`, and other requirements). If the request is accepted, **do not apply it for real**; check namespace labels, PSA enablement, exemptions, policy/version, and webhook behavior. Fix enforcement—never treat a dry-run PASS on a dangerous Pod as "safe."

### 20.3. Reduced-Privilege Pod — Dry-Run First, Real Run in Lab Only

Save as `safer-review.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safer-review
  namespace: pod-review-lab
  labels:
    app: safer-review
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          id
          printf 'TEMP_OK\n' > /tmp/check.txt
          cat /tmp/check.txt
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 100m
          memory: 32Mi
      volumeMounts:
        - name: temp
          mountPath: /tmp
          readOnly: false
  volumes:
    - name: temp
      emptyDir:
        sizeLimit: 4Mi
```

```bash
kubectl apply --dry-run=server -f safer-review.yaml
```

**Expected result:** if the cluster enforces PSA Restricted and has no extra blocking policies, the Pod passes admission. If the image tag is blocked by an internal signature/digest policy, use an approved lab image; **do not relax the policy**.

When permitted to run in the lab and dry-run has PASSED:

```bash
kubectl apply -f safer-review.yaml
kubectl -n pod-review-lab get pod safer-review -o wide
kubectl -n pod-review-lab logs pod/safer-review -c app
kubectl -n pod-review-lab delete pod safer-review --ignore-not-found
```

Because the Pod has `restartPolicy: Never` and its command exits, it may transition to `Succeeded`; do not use `kubectl wait --for=condition=Ready`, as a fast-completing Pod may no longer be Ready. The `TEMP_OK` log proves the RW volume works under UID 10001, but **does not prove rootfs is RO across every path**; you can add a negative write test on a temporary rootfs path outside the volume, having verified appropriate permissions and mounts.

### 20.4. Summary of Test Layers

| Layer | Question |
|---|---|
| PSA server dry-run | Is a dangerous Pod blocked upon API submission? |
| Custom policy engine | Are digest/signature, RO rootfs, image registry, and resources enforced? |
| Pod runtime | Are UID/GID, CapEff, mount flags, and imageID correct? |
| CNI | Is ingress/egress allowed/blocked for the right flows? |
| CSI | Are temp/PVC permissions, encryption, and storage lifecycle correct? |

Only delete the namespace when you are certain you created it yourself and it holds no one else's resources:

```bash
# kubectl delete namespace pod-review-lab
```

## 21. Lab E — Post-Rollout Readback and Effectiveness Verification

**Goal:** compare the approved rendered manifest against the **actual Pod** after admission/mutation/controller rollout, using only observation commands in a lab namespace or authorized environment.

### 21.1. Read Pod Labels, ServiceAccount, Node, Image, and imageID

```bash
ns="payments-lab"

kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | ($p.status.containerStatuses // [])[]
  | [
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ($p.spec.serviceAccountName // "default"),
      .name,
      (.image // "-"),
      (.imageID // "-"),
      (.state.waiting.reason
        // .state.terminated.reason
        // "running-or-unknown")
    ] | @tsv
'
```

Do not treat one `Ready` Pod as proof that all Pods in the Deployment are secure; inspect replica counts, rollout status, init/sidecar/container statuses, and node pools. `imageID` usually reflects the actual image, though it may show a platform-specific manifest digest rather than an OCI index digest; compare the matching format.

### 21.2. Observe Mutations and Effective Mounts

```bash
kubectl -n "$ns" get pods -o json | jq '
  .items[]
  | {
      name: .metadata.name,
      uid: .metadata.uid,
      labels: .metadata.labels,
      serviceAccount: .spec.serviceAccountName,
      automountServiceAccountToken: .spec.automountServiceAccountToken,
      initContainers: [
        (.spec.initContainers // [])[]
        | {name, image, securityContext, volumeMounts}
      ],
      containers: [
        (.spec.containers // [])[]
        | {name, image, securityContext, volumeMounts}
      ],
      volumes: .spec.volumes
    }
'
```

The output may contain host paths, image registry endpoints, or sensitive configuration; restrict sharing and redact as needed. Never display raw Secret values. For distroless images without a shell, do not install debugging tools into production images solely for review; use authorized and audited node/container observability.

### 21.3. Non-Intrusive Network and Identity Testing

- Network test: use a **mock endpoint** managed inside the lab cluster to verify CNI allow/deny traffic; never call real cloud credentials or metadata endpoints.
- Filesystem test: test on a **dummy file in a lab volume**; never write to hostPath or production Secrets.
- IAM/RBAC test: use authorization reviews or a least-privilege test account; never perform operations that mutate production resources.
- Admission policy: keep negative tests of unsafe Pods in dry-run mode; do not try to bypass the API using node privileges.
- Runtime: verify UID/GID, CapEff, NoNewPrivs, and the mount table where authorized; a clean PodSpec alone does not prove kernel enforcement.

**PASS:** the rendered manifest, actual Pod, and test results align; release ID, image digest, Pod UID, node, and timestamp are recorded.

## 22. Incident Drill — A Sidecar Gains Node Privileges After Chart Rendering

**Hypothetical scenario:**

- CI scans/signs the `payments-api` image and reports PASS.
- Production Helm values enable a telemetry sidecar, but the reviewer only looked at the main app template.
- The sidecar gets a runtime socket volume injected; in the actual Pod, the sidecar runs privileged.
- The namespace PSA is in `warn` mode, not `enforce`; the controller is created and the Pod runs.
- Runtime auditing records an API management request to the node container runtime; there is no evidence yet that other containers were altered.

### 22.1. Layered Analysis

| Evidence | Appropriate Interpretation |
|---|---|
| Main app image is signed | Speaks only to the provenance of that artifact |
| Sidecar image lacked signer check | Missing supply-chain gate for another container |
| Pod sidecar has runtime socket | Can expose a path to node administration, even if mounted `readOnly` |
| PSA is in `warn` | Does not block non-compliant Pods in that environment |
| Pod is `Running` | Not proof of least privilege |
| Runtime audit shows anomalous request | Requires investigation of permissions and behavior; not yet proof of node compromise |
| No app errors | Does not rule out controls being bypassed in the sidecar |

### 22.2. Coordination Runbook

1. **Triage:** correlate the incident ID with Pod UID, node, imageIDs, Helm release/chart values, and timestamp.
2. **Containment:** restrict socket access or isolate the workload/node per the Platform/Security playbook, accounting for impact on legitimate agents that must keep running.
3. **Preserve evidence:** retain PodSpec/admission audits, runtime/node logs, and image registry/signer provenance; do not mass-restart or delete Pods before collecting needed evidence.
4. **Impact:** determine which runtime APIs were called, whether any containers/images were created/deleted, and whether hostPath/mounts or cloud IAM were affected.
5. **Fix source:** remove the sidecar/socket/privileged access or replace it with a least-privilege observability channel; update Helm values and create a signed release.
6. **Fix platform:** enable appropriate `enforce` mode, add signature/hostPath policies and negative tests; evaluate time-bound exceptions.
7. **Validate:** re-render, diff before/after Pod templates, run admission dry-runs, canary deployment, runtime readback, and monitor alerts.
8. **Review:** update owners, policy gates, rollback plans, and developer/Platform guidance before the next release.

**Avoid jumping to conclusions:** "sidecar has socket = definitely compromised" goes too far; however, this is a severe risk that may demand rapid containment. Base your assessment on session/access logs, runtime actions, IAM, and concrete evidence.

## 23. Pre-Release Review Runbook: From Findings to Decision

### 23.1. Consistent Review Sequence

```mermaid
flowchart TD
    A["Collect source + chart values / overlays / versions"] --> B["Render full workload manifest"]
    B --> C["Enumerate PodSpecs: Pod, Deployment, Job, CronJob, DaemonSet..."]
    C --> D["Enumerate all regular / init / sidecar containers"]
    D --> E["Image/IAM/privileges/volumes/network/resources/scheduling"]
    E --> F["CI policy + signed artifact gate"]
    F --> G{"Any FAIL or UNKNOWN findings?"}
    G -- "Yes" --> H["BLOCK or exception with approval/expiry"]
    H --> I["Fix manifest + re-render + re-test"]
    I --> F
    G -- "No" --> J["Server dry-run + negative tests in lab"]
    J --> K["Canary deploy with change approval"]
    K --> L["Inspect actual Pod + imageID + mounts + CNI/CSI/runtime tests"]
    L --> M{"Outcomes and SLOs met?"}
    M -- "No" --> N["Rollback / triage, preserve evidence"]
    M -- "Yes" --> O["APPROVE and monitor drift"]
```

**Mandatory stop conditions:**

- Image lacks provenance/signature when required by production policy.
- Privileged mode, host namespaces, runtime sockets, or hostPath without an explicit exception.
- Kubernetes ServiceAccount/cloud IAM exceeding essential permissions without risk owner approval.
- Admission `enforce` missing or lacking negative tests for critical controls.
- Rendered manifest differs from the reviewed configuration without an evaluated diff.
- CronJob/DaemonSet or sidecar omitted from the inventory.
- CNI/CSI/RuntimeClass compatibility unconfirmed on the target node pool.
- Resources and data paths lack an SLO-aligned backup/rollback plan.

### 23.2. Review Report Template

```text
Review ID: POD-TEMPLATE-REVIEW-2026-EXAMPLE
Service / team: <service> / <owner>
Environment / cluster / node pool: <scope>
Git commit / chart version / values / overlay: <references>
Rendered manifest artifact/hash: <artifact>
Pod templates reviewed: <kind + namespace + resource>
Container inventory: <regular/init/sidecar counts and names>
Image references/digests: <digest per container>
Admission/policy versions: <PSA mode/version + engine rules>
IAM/RBAC scope: <ServiceAccount, roles, cloud identity>
Volume/network/scheduling notes: <approved flows and paths>
Resources/probes/lifecycle: <load and reliability evidence>

Finding: <severity, resource, field, evidence, impact>
Owner: <responsible team>
Decision: PASS / FAIL / UNKNOWN / EXCEPTION
Exception: <approval, risk owner, scope, compensating controls, expiry>
Negative test: <command in lab, observed deny>
Post-deploy verification: <Pod UID, imageID, runtime checks, timestamp UTC>
Rollback + on-call: <references>
Release decision: APPROVE / BLOCK / CONDITIONAL
```

This is a **record** template—do not include credentials, private keys, or raw Secrets. `CONDITIONAL` is used only when organizational processes allow residual risk with a clear accountable owner and expiration. Where evidence for a critical control is missing, mark `UNKNOWN` and treat it as a risk requiring a decision, never automatically flipping it to PASS.

### 23.3. What Outputs Should the CI Checklist Produce?

| Gate | Artifact / Evidence |
|---|---|
| Manifest renderer | Environment-accurate rendered YAML, source provenance |
| Kubernetes schema validation | Valid API version/field paths; not policy proof |
| Image scanner/SBOM | Findings + severity exceptions, build digest |
| Signature/provenance verifier | Trust policy version, signer/issuer, approved digest |
| PodSpec policy checks | List of containers and field violations with file/path |
| Namespace/admission checks | Server dry-run and negative admission test results |
| Volume/IAM/network | Review matrix + policy evidence |
| Canary | Pod UID/imageID, startup, readiness, mount/UID/egress tests |
| Post-release monitoring | Runtime drift, security alerts, and SLOs |

**Automation must not silently alter manifests to hide findings.** If mutating admission or templating injects fields, evidence of the effective PodSpec must be captured; review outcomes must still tie source and runtime together.

## 24. Comprehensive Pod Template Review Checklist

Apply this checklist to **each workload resource** and iterate over what actually renders in the target deployment environment.

### 24.1. Correct Scope and Release Source

- [ ] Identified the commit, chart version, dependencies, Kustomize overlays, Helm values, and environment.
- [ ] Rendered the complete manifest; did not inspect only a Dockerfile or a default template.
- [ ] Checked Pod, Deployment, StatefulSet, DaemonSet, Job, CronJob, and other controllers in use.
- [ ] For operators/CRDs, read the Pod template schema path or inspected operator-generated Pods.
- [ ] Enumerated all regular, init, restartable sidecar, and debug/ephemeral container paths.
- [ ] Distinguished Deployment labels, Pod template labels, and Service/NetworkPolicy selectors.
- [ ] Compared the rendered manifest with the actual PodSpec after admission/mutation.
- [ ] Assigned an owner and container inventory per Pod; did not mark "reviewed" just because the first container passed.
- [ ] Reviewed diffs between staging and production, especially images, privileges, IAM, volumes, and node placement.

### 24.2. Artifacts and Identity

- [ ] Images for **every container** (including init/sidecar) come from approved registries.
- [ ] Images are pinned by digest when required by policy, avoiding arbitrary mutable `latest` tags.
- [ ] Digests have scan/SBOM, signature/provenance, and release risk-gate approval.
- [ ] No secrets in images, Dockerfiles, literal env vars, or startup arguments.
- [ ] Registry pull identities/`imagePullSecrets` follow least privilege without shared admin tokens.
- [ ] Workload ServiceAccount is explicitly defined, avoiding `default` where separation of privilege is needed.
- [ ] Kubernetes RBAC verbs/resources/namespaces are minimal; no `cluster-admin` or broad `secrets` list access for regular apps.
- [ ] Cloud workload identity is separate from the node role and scoped appropriately.
- [ ] `automountServiceAccountToken` is reviewed; Kubernetes API tokens are not auto-mounted unnecessarily.
- [ ] Projected token audience/expiry, Secret references, and rotation are evaluated.
- [ ] Mutating webhook injections do not expose tokens or secrets to unrelated sidecars.

### 24.3. Linux/Runtime Hardening

- [ ] `runAsNonRoot`, UID/GID, supplementary groups, and image `USER` behave properly at runtime.
- [ ] No `privileged: true` outside approved exceptions.
- [ ] `allowPrivilegeEscalation: false` set on applicable containers.
- [ ] `capabilities.drop: ["ALL"]` or minimal baseline; every `add` capability is reviewed individually.
- [ ] Seccomp `RuntimeDefault` or approved profile set; kernel/runtime support verified.
- [ ] AppArmor/SELinux and user namespaces applied appropriately where supported by nodes.
- [ ] `readOnlyRootFilesystem: true` applied if required by org policy, with appropriate temp volumes.
- [ ] `procMount`, `hostPID`, `hostIPC`, and `hostNetwork` explicitly reviewed.
- [ ] Every init/sidecar has its own `securityContext` without silent privilege expansion.
- [ ] `RuntimeClass` handler is node-compatible and tested for specialized sandboxes.
- [ ] No Docker/containerd/CRI-O socket mounts, even `readOnly`, on regular applications.

### 24.4. Storage, Networking, and Scheduling

- [ ] Volume list has owner, purpose, lifecycle, and access modes; `hostPath` blocked by default-deny policy.
- [ ] `volumeMounts[].readOnly` checked per container, not just by volume name.
- [ ] No mounts of host root, kubelet, SSH/credentials, or runtime sockets.
- [ ] PVC/CSI configured with namespace isolation, UID/GID/ACLs, encryption, backups, and RPO/RTO.
- [ ] Secret/ConfigMap/projected volumes contain only appropriate data types with narrow key scope.
- [ ] `emptyDir`/tmpfs configured with `sizeLimit`/cleanup and memory/ephemeral-storage budgeting.
- [ ] No `hostPort` or host networking unless genuinely required.
- [ ] Pod labels accurately match Service/NetworkPolicy selectors; sidecar injection creates no unexpected egress paths.
- [ ] CNI enforces NetworkPolicy and has allow/deny traffic tests; not merely present as an API object.
- [ ] DNS, egress proxies, cloud metadata/link-local, and workload identity traffic verified.
- [ ] `nodeSelector`/affinity/tolerations/`priorityClass` do not place workloads on sensitive node pools against policy.
- [ ] Pod topology, taints/tolerations, and sandbox `RuntimeClass` match the trust zone.

### 24.5. Stability, Enforcement, and Sign-Off

- [ ] Resource requests/limits set appropriately for all containers, including init/sidecar per Kubernetes calculation rules.
- [ ] Node quotas/`LimitRange`/ephemeral-storage and disk/memory pressure accounted for.
- [ ] Startup/readiness/liveness probes work accurately without using sensitive credentials.
- [ ] Graceful termination, Job retries, and CronJob concurrency reviewed.
- [ ] Pod Security Admission version and `enforce`/`audit`/`warn` modes confirmed.
- [ ] Custom policy engines for image signing, RO rootfs, IAM, and `hostPath` actively enforcing if required.
- [ ] Negative server-side dry-run of a non-compliant Pod returns DENY in the corresponding lab namespace.
- [ ] Controller server-side dry-run is not mistaken for a guarantee that child Pods will succeed admission.
- [ ] Exceptions have documented approval, owner, scope, expiry, and compensating controls.
- [ ] Canary deploys cleanly; `imageID`, process UID/capabilities/mount flags verified.
- [ ] CNI, CSI, registry auth, ServiceAccount/IAM, and application behavior verified at runtime.
- [ ] Alerting, auditing, rollback/restore plans, and on-call owner clearly defined.
- [ ] Release has zero BLOCK-level findings; any remaining UNKNOWN items have valid risk decisions.

## 25. Misconceptions to Eliminate

**"I checked the Deployment YAML, so the entire Pod has been reviewed."** Not yet. You must inspect rendered output, other controller templates, sidecars/init containers, admission mutations, and actual Pods.

**"The main container runs non-root, so the whole Pod definitely has no host privileges."** False. Sidecars or init containers may have `privileged`, `hostPID`, `hostPath`, or a runtime socket; the Pod also shares networking and volumes.

**"A namespace isolates Pods from other namespaces by default."** A namespace is not a CNI firewall or dedicated kernel sandbox by itself; RBAC, NetworkPolicy, and node isolation are required.

**"An image signature proves every Pod running that image is secure."** False. Signatures do not evaluate runtime grants, IAM, networking, or file mounts.

**"Pod Security Restricted requires a read-only root filesystem."** It is not a default requirement of Restricted; add a separate rule if your organization mandates it.

**"Setting `allowPrivilegeEscalation: false` only at PodSpec is enough."** This field belongs to container `securityContext`; review every container and runtime enforcement.

**"`ReadOnlyRootFilesystem` blocks all write operations."** No. RW volume mounts like `emptyDir`/PVC/`hostPath` have their own permissions.

**"Mounting the runtime socket read-only makes auditing safe."** No. A Unix socket can still accept mutating API calls when a client is permitted to connect.

**"All sidecars live in the `containers` array."** Not always true: restartable sidecars can reside in `initContainers` on Kubernetes clusters supporting that feature.

**"Ephemeral debug containers must appear in the Git template."** No. They can be attached via a subresource after the Pod already exists; separate RBAC/auditing is needed.

**"A valid Helm template means admission and runtime will be valid."** No. API admission, mutation, controller Pod creation, and node behavior are distinct layers.

**"Deployment server dry-run PASS means child Pods will definitely pass PSA."** Not guaranteed; test Pod admission directly or observe the controller creating real Pods.

**"If a NetworkPolicy exists, the CNI is definitely blocking all traffic."** No. The CNI must support/enforce it, and selectors plus the union of allows must be verified.

**"The ServiceAccount name alone tells you the container's IAM permissions."** No. K8s RBAC, cloud federation, token projection, and identity sessions are layers that must be checked.

**"No `imagePullSecrets` means the image is always public."** No. Nodes or managed platforms may supply pull credentials or cached images; verify the actual registry auth path.

**"CronJobs run once a day so they don't need scanning."** False. Batch tasks can hold broad data/IAM permissions and retain mutable images for a long time.

**"Pod `Running`/`Ready` proves it passed every security gate."** No. Runtime status reflects partial availability; security controls require dedicated negative tests and audits.

**"Policy `warn` is equivalent to `enforce`."** No. `warn`/`audit` can still allow dangerous Pods to be created.

**"Having one reviewer do everything avoids control gaps."** Not necessarily. App, Platform, and Security control different layers; you need a single accountable decision-maker and sign-off across each layer.

## 26. Self-Check Questions and Answers

1. Where is the PodSpec located in a Deployment?
2. How does the PodSpec location in a CronJob differ from a Job?
3. Why are labels on Deployment metadata insufficient to know Pod labels?
4. Which container groups must be reviewed?
5. Which array can a restartable sidecar reside in?
6. Must an ephemeral container exist in the source Deployment?
7. Does image digest pinning replace signature verification?
8. Does a passing CVE scan prove a Pod is not privileged?
9. Which token type does `automountServiceAccountToken: false` directly address?
10. How do K8s ServiceAccount RBAC and Linux UID/GID differ?
11. Why does `readOnlyRootFilesystem: true` not automatically make `hostPath`/PVC RO?
12. Does mounting a runtime socket with `readOnly: true` restrict write API calls?
13. Do `hostNetwork` and `containerPort` serve the same function?
14. Why must NetworkPolicy be reviewed outside PodSpec?
15. When `podSelector` does not select a Pod, can you claim the policy protects the Pod?
16. Does Pod Security Admission Restricted enforce valid image signatures?
17. Does PSA `warn` block non-compliant Pods?
18. Which Helm values affect review scope?
19. Why does a Deployment server dry-run not guarantee future created Pods will be admitted?
20. With a root init container modifying a PVC, which teams should review and what must be checked?
21. Does a CronJob need its Pod template image reviewed?
22. Why can the `default` ServiceAccount be a red flag?
23. What is the difference between `resources.limits.memory` and `emptyDir.medium: Memory`?
24. How should a negative test for a privileged Pod be performed safely?
25. After rollout, how do you match the approved image with the running image?
26. Why is a Ready Pod insufficient to close a security finding?
27. If a mutating webhook adds a sidecar, what evidence must be saved?
28. Under what condition is a finding marked `UNKNOWN` instead of PASS?

**Suggested Answers:**

1. `Deployment.spec.template.spec`.
2. Job is at `.spec.template.spec`; CronJob is at `.spec.jobTemplate.spec.template.spec`.
3. Deployment labels do not automatically propagate to Pods; check `template.metadata.labels` and mutations.
4. Regular containers, init containers/restartable sidecars, and ephemeral debug paths.
5. `initContainers[]` with `restartPolicy: Always` on supported clusters.
6. No, it can be added later via the `pods/ephemeralcontainers` subresource.
7. No; digest pinning fixes content, while signatures verify artifact signer/trust.
8. No; vulnerabilities and runtime privileges are separate controls.
9. Auto-mounting the Kubernetes API ServiceAccount token; it does not directly disable cloud workload identity.
10. RBAC controls Kubernetes API access; UID/GID control Linux processes and filesystems.
11. Rootfs and individual volumes are separate mounts.
12. No; the Unix socket can still accept management API calls.
13. No; `hostNetwork` uses the host network stack, while `containerPort` only documents the container's intended listening port.
14. NetworkPolicy is a separate API object enforced by the CNI.
15. No; verify selectors/namespaces and actual traffic paths.
16. No; dedicated signature/provenance policies are required.
17. No; it only warns/audits, unlike `enforce`.
18. Flags enabling sidecars, image overrides, volume mounts, ServiceAccounts, resources, node placement, and any other variables.
19. It validates the controller object; child Pods undergo separate admission when created.
20. App/Platform/Security; evaluate the need for root, volume ownership, integrity, and least privilege.
21. Yes, because a CronJob runs Pods from an image and may hold broad privileges.
22. It can obscure shared RBAC/cloud roles; actual permissions must be verified.
23. Tmpfs consumes memory and can contribute to OOM; memory limit is the container budget, not automatically a volume quota.
24. Only run `kubectl apply --dry-run=server` in a lab namespace with PSA `enforce`; never apply dangerous Pods for real.
25. Check Pod `status.containerStatuses[].imageID`, release manifest/digest, and match the right platform.
26. Readiness reflects partial availability and does not verify all IAM, provenance, CNI, or `hostPath` controls.
27. Rendered manifest + effective PodSpec, admission audit, sidecar image/digest/`securityContext`, and owner.
28. When effective evidence is missing or unverified; never assume safety by default.

## 27. References and Summary

Official sources to verify against the Kubernetes version, runtime, and tooling in use:

- [Kubernetes — Pod Overview](https://kubernetes.io/docs/concepts/workloads/pods/) — PodSpec, Pod templates, containers, and lifecycle.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Deployment templates, ReplicaSets, and rollouts.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — Pod identity and stateful workloads.
- [Kubernetes — DaemonSets](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/) — Pods per node and node agents.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — Job Pod templates, retries, and deadlines.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — Job templates, concurrency, and scheduling.
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — Restartable init sidecars.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — Debug containers and API restrictions.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, seccomp, capabilities, rootfs.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce, warn, audit, and workload template review.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — API validation and mutation.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — ServiceAccount authorization.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Pod identity and tokens.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image names, digests, and pull behavior.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — HostPath, emptyDir, Secret, and PVC.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Network isolation and CNI.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory/ephemeral storage.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Liveness/readiness/startup.
- [Helm — helm template](https://helm.sh/docs/helm/helm_template/) — Render charts into Kubernetes manifests.
- [Kustomize](https://kubectl.docs.kubernetes.io/references/kustomize/) — Render and patch manifests per environment.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Multi-layered hardening checklist.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.

**Remember:** Pod template review is **an end-to-end process**, not merely opening one YAML file and looking for `runAsNonRoot`. You must inspect **every workload type, every container, images/digests, identity/IAM, Linux privileges, volumes, networking, scheduling, resources, and lifecycle**, then prove that admission policies and the runtime enforce them properly. A review is complete only when **the manifest is rendered accurately, every finding has a decision and evidence, the actual Pod is verified, and monitoring/rollback plans are clear**.
