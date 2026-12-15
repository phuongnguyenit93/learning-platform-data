# Privileged container: inventorying and controlling privileged workloads

A **privileged container** is a container configured to run in the container runtime's privileged mode. In Kubernetes, `securityContext.privileged: true` instructs the runtime to grant the container significantly elevated privileges compared to a standard container. On Linux, this mode typically grants all Linux capabilities, allows access to many host devices, and weakens or disables isolation layers such as seccomp or LSM depending on the runtime. A compromised process inside such a container can affect the kernel, devices, or node resources over a far broader scope.

In container and Kubernetes attack surface management, the **privileged container surface** is the set of containers, Pods, workload controllers, nodes, and host privileges associated with running in privileged mode or holding equivalent capabilities. Do not look only for `privileged: true`: configurations like `hostPath` to runtime sockets, host namespaces, device access, dangerous capabilities, workload-editing permissions, and overly broad service accounts can likewise create paths to the node or other workloads.

`privileged: true` does not automatically mean the container has become host root in every setup. Actual impact still depends on the user inside the container, namespaces, mounts, devices, runtime, kernel, and node configuration. Nonetheless, it is a high-risk exception because it sharply lowers default defensive barriers. Avoid it for normal application workloads; if an infrastructure agent genuinely requires host privileges, restrict function, nodes, identity, network paths, duration, and approval evidence.

## 1. What is a privileged container?

Standard containers rely on Linux namespaces, cgroups, Linux capabilities, seccomp, and LSM mechanisms like AppArmor or SELinux to constrain what processes can do. The container runtime sets these boundaries at container creation. Privileged mode instructs the runtime to relax many limits and grant extra privileges so the container can perform system-level operations.

In Kubernetes, this setting usually lives at the container level:

```yaml
spec:
  containers:
    - name: app
      securityContext:
        privileged: true
```

This attribute can appear in application containers, init containers, or containers added for debugging depending on cluster API and policies. Inventorying must therefore inspect every container in the Pod spec and related runtime objects, not solely the primary container.

### 1.1. Privileged vs. running as root

`runAsUser: 0` or running a process as UID 0 inside a container is not automatically equivalent to `privileged: true`. Root inside a standard container remains constrained by user namespaces, granted capabilities, seccomp, LSMs, mount namespaces, and runtime limits. Conversely, a privileged container typically receives all capabilities and broader device access, even while UID/GID and namespaces still merit separate review.

| Configuration | Meaning | Primary risk |
|---|---|---|
| `runAsUser: 0` | Process runs with UID 0 in the container's user namespace | High in-container privileges; host impact depends on isolation mechanisms and other rights |
| `privileged: true` | Runtime grants privileged mode and relaxes many restrictions | Sharp increase in ability to affect host/kernel/devices |
| `allowPrivilegeEscalation: true` | Allows processes to gain higher privileges via certain OS mechanisms | Creates additional privilege elevation paths inside the container |
| `CAP_SYS_ADMIN` | Grants a very broad Linux capability | Can permit extensive kernel/mount/namespace admin operations depending on environment |
| `hostPath` to `/var/run/...` | Mounts a path from the node filesystem | Can expose sockets or host data; impact depends on permissions and path type |

Never assess purely by UID. Evaluate `privileged`, capabilities, devices, host namespaces, mounts, service accounts, node placement, and runtime policies together.

In Kubernetes, `allowPrivilegeEscalation` is effectively enabled whenever a container runs privileged or receives `CAP_SYS_ADMIN`. Setting `allowPrivilegeEscalation: false` therefore cannot offset the risk of `privileged: true` or that capability; remove the underlying privilege or redesign the workload.

### 1.2. Privileged does not automatically enable host namespaces

`hostNetwork`, `hostPID`, `hostIPC`, and `privileged` are separate attributes. Enabling `privileged` does not automatically mean the Pod shares the node's network, PID, or IPC namespaces. However, a privileged container holds broader system rights and can interact with devices/kernel in ways standard containers cannot. Combining it with host namespaces or host filesystem mounts weakens boundaries further.

## 2. Why privileged containers expand the attack surface

A standard application container should hold only the privileges needed for its business function. When run privileged, an application or dependency flaw can translate into deeper system-level manipulation. Impact can reach beyond the container's own data.

Capabilities to evaluate:

- Accessing devices in `/dev` or kernel interfaces permitted by the runtime.
- Using broad capabilities for mounts, network administration, or process inspection.
- Interacting with kernel interfaces and subsystems normally restricted in standard containers.
- Modifying network interfaces, routes, or firewalls if capabilities and namespaces allow.
- Accessing the host filesystem when combined with matching mounts.
- Interacting with the container runtime or kubelet when sockets/access paths exist.
- Observing or interfering with other processes if host PID namespace or related rights are enabled.
- Creating lateral movement paths to other workloads on the same node.

These capabilities depend on configuration rather than being automatic outcomes of every privileged container. When reviewing, verify live capabilities, devices, mounts, namespaces, and runtime rather than inferring from a single field alone.

## 3. Workloads that may require host privileges

Certain infrastructure components need deep node interaction. That does not make all such workloads inherently safe; it simply means classifying functions and evaluating permissions task by task.

| Workload type | Why high privileges may be needed | Controls to consider |
|---|---|---|
| CNI/network agent | Configuring interfaces, routes, eBPF, or dataplane | Run only on needed nodes, trusted images, specific capabilities, and dedicated policy |
| CSI/storage node plugin | Mounting/unmounting volumes or interacting with storage devices | Separate node plugins from app workloads; restrict `hostPath` and mount rights |
| Node monitoring/observability agent | Collecting metrics, logs, or kernel/process telemetry | Read-only access to needed data; restrict host mounts and egress |
| Runtime/security sensor | Observing syscalls, processes, or runtime events | Restrict nodes, read rights, versions, and update mechanisms |
| Device plugin/GPU agent | Discovering and allocating specialized hardware | Access only required devices; control drivers and node pools |
| Backup/restore agent | Reading protected snapshots or filesystems | Separate identities, volume scopes, and write/restore actions |
| Debug/forensics workload | Incident investigation needing host visibility | Break-glass, short duration, approval, recording, and cleanup |

Before approving `privileged`, pinpoint the exact required task, needed APIs/devices, and whether narrow capabilities, device plugins, CSI/CNI interfaces, read-only mounts, or managed host agents can satisfy it. Never accept vague justifications like "the application needs root."

## 4. Inventorying the privileged container surface

Inventory must tie desired configuration to live runtime state. One Pod can hold multiple containers with varying privileges; a DaemonSet can span many nodes; a privileged init container may run briefly yet still hold elevated privileges during startup.

| Group | Fields to record | Questions to answer |
|---|---|---|
| Identification | Cluster, namespace, Pod UID, workload, revision | Which workload owns the container? |
| Container | Name, type (app/init/sidecar/ephemeral), image digest | Which component runs with high privileges? |
| Privilege | `privileged`, UID/GID, `allowPrivilegeEscalation` | Where is privileged mode enabled? |
| Capabilities | Added/dropped capabilities | Are any privileges broader than needed? |
| Device | `devices`, device plugins, `/dev` mounts | Which devices does the container access? |
| Host namespaces | `hostNetwork`, `hostPID`, `hostIPC` | Which namespaces does the Pod share with the node? |
| Host filesystem | `hostPath`, mount propagation, runtime sockets | Which host paths are mounted and in what mode? |
| Runtime | `RuntimeClass`, container runtime, kernel/node version | What isolation mechanism is actually active? |
| Placement | Node selectors, affinity, tolerations, node pool | On which nodes can the Pod run? |
| Identity | Service account, RBAC, cloud workload identity | Which API/cloud privileges does the container hold? |
| Network | `NetworkPolicy`, ingress/egress, service exposure | Whom can the container communicate with? |
| Admission | PSS/PSA, Gatekeeper/Kyverno, or other policy | What prevents unauthorized privileged configs? |
| Supply chain | Registry, digest, signatures, SBOM, build owner | Are the image and dependencies trustworthy? |
| Operations | Owner, approval, exception expiry, auditing | Who is accountable and when does the exception expire? |

### 4.1. Discovery sources

Reconcile these sources:

- Live Pod specs and Pod templates of Deployments, StatefulSets, DaemonSets, Jobs, and CronJobs.
- Init container, sidecar, and ephemeral container configurations.
- GitOps/IaC repositories alongside deployed manifests.
- Admission controllers, Pod Security Admission, and policy engines.
- Node inventory, `RuntimeClass`, container runtime, and kernel versions.
- RBAC, service accounts, `RoleBinding`, and `ClusterRoleBinding`.
- Volumes, `hostPath`, device plugins, CSI/CNI manifests, and socket mounts.
- Image registry, digests, signatures, provenance, and SBOMs.
- Kubernetes audit logs, runtime telemetry, and node security events.

Repository manifests can diverge from live Pods due to admission mutation, controllers, manual patches, or drift. Reconcile desired state against live state; record who made changes and why. Do not grep only for `privileged: true`: also check dangerous capabilities, `hostPath`, runtime sockets, devices, and workload creation rights.

### 4.2. Observing configuration with read-only commands

In an in-scope cluster/namespace, inspect Pod specs with:

```bash
kubectl get pods -A -o wide
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

To inspect controller templates:

```bash
kubectl get deployment,statefulset,daemonset,job,cronjob -n <namespace> -o yaml
```

These commands only read Kubernetes state; outputs can contain annotations, image paths, Secret references, and internal data. Never post full outputs publicly. Never run `exec`, `debug`, `attach`, or launch privileged Pods to test in production without explicit approval.

## 5. Linux capabilities and system privileges

Linux capabilities split traditional root authority into smaller subsets. Instead of granting full privilege, you can grant only the capability needed for a specific task. For instance, an application binding a low port may need only `CAP_NET_BIND_SERVICE`; a network management agent may require another subset yet remain scoped to its function.

Capabilities requiring close inspection:

| Capability | General capability | Notes |
|---|---|---|
| `CAP_SYS_ADMIN` | Very broad set of system administration operations | Avoid for ordinary apps; usually signals a need to redesign |
| `CAP_SYS_MODULE` | Kernel module manipulation | Can impact the kernel; never grant to application workloads |
| `CAP_SYS_RAWIO` | Low-level I/O access | Can affect hardware or memory depending on environment |
| `CAP_SYS_PTRACE` | Process tracing/observation | Can expose data or manipulate other processes depending on namespaces/policies |
| `CAP_NET_ADMIN` | Modifying network configuration | Can alter routes/interfaces/firewalls within permitted namespaces |
| `CAP_NET_RAW` | Creating raw/packet sockets | Can expand packet crafting and network discovery capabilities |
| `CAP_DAC_OVERRIDE` | Bypassing selected file access checks | Can read/write files across filesystems visible to the process |
| `CAP_CHOWN` | Changing file ownership | Can alter data ownership across mounted filesystems |
| `CAP_SETUID` / `CAP_SETGID` | Changing process UID/GID | Can assist identity switching inside the container |
| `CAP_MKNOD` | Creating special files/device nodes | Must be governed alongside device cgroups and runtime policies |

Exact implications depend on kernel, user namespaces, and other controls. A single capability does not automatically cause host compromise, yet rights like `SYS_ADMIN`, `SYS_MODULE`, or `SYS_RAWIO` must be treated as highly sensitive.

### 5.1. Drop all and add back only what is needed

For standard workloads, start by dropping all capabilities and add back specific capabilities only with proven justification:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

If binding a low port is required, consider:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

Verify effective capabilities in the container/runtime and admission policies. Never add `SYS_ADMIN` as a quick fix for mount or permission errors without pinpointing the exact system call needed.

## 6. Privileged combined with host namespaces, hostPath, and devices

Risk escalates when `privileged` co-occurs with settings allowing the container to observe or directly manipulate node resources.

### 6.1. Host namespaces

- `hostPID: true` lets the Pod share the host's PID namespace; processes inside the Pod can observe host processes per permissions and protections.
- `hostNetwork: true` lets the Pod share the host's network namespace; the Pod shares the node's network stack and port space.
- `hostIPC: true` lets the Pod share the host's IPC namespace.

These settings are independent of `privileged`. Combined, they widen node visibility and interaction. Enable them only when infrastructure functions genuinely require them and dedicated node pools/identities/policies exist.

### 6.2. hostPath and runtime sockets

`hostPath` mounts a node filesystem path into the container. Paths such as `/var/run`, `/run/containerd`, `/var/lib/kubelet`, `/etc`, `/proc`, or `/sys` can hold sockets, configurations, credentials, or administrative interfaces. Impact depends on path, mount mode, user, capabilities, and runtime.

In particular, mounting Docker/containerd/CRI sockets can allow the container to control the runtime with very high privileges if the socket permits. Setting `readOnly: true` on the mount does not make the socket API safe: control operations sent over the socket can still mutate state if allowed by the protocol. Avoid mounting runtime sockets into applications; if an infrastructure agent must access them, constrain nodes, identities, images, networks, and auditing.

### 6.3. Device access

Accessing `/dev` or host devices can let workloads communicate directly with hardware or drivers. Kubernetes provides device plugins to allocate hardware as resources and constrain demand; prefer that mechanism over arbitrary device mounts. Record device types, node pools, access permissions, and drivers.

### 6.4. Mount propagation

Mount propagation can cause mounts created in one mount namespace to appear in another per configuration. Modes `Bidirectional` or `HostToContainer` require careful review, especially alongside `hostPath` and mount-managing agents. Use only the required mode and restrict permitted host directories.

## 7. Privileged containers and the node boundary

Standard containers share the node kernel while constrained by the runtime. Privileged containers reduce those constraints. If an exploited process can impact the kernel or runtime, the incident can affect other Pods on the same node.

Scope-reduction measures:

- Avoid running privileged workloads on nodes shared with untrusted application workloads wherever possible.
- Create dedicated node pools for agents requiring host privileges; use taints/tolerations and admission policies to restrict placement.
- Prevent privileged Pods from running on control-plane nodes without approved operational justification.
- Consider separate clusters for workloads with starkly different trust levels.
- Keep kernels, kubelet, container runtimes, and firmware patched per procedure.
- Use `RuntimeClass`/sandbox runtimes for untrusted workloads when appropriate; never assume a sandbox protects a container granted broad host privileges.
- Restrict egress, service accounts, secrets, and host mounts even when a workload needs special privileges.

Separating node pools reduces cross-impact, yet does not eliminate risk if pools still share control plane, storage, cloud identities, or management networks. Evaluate all access paths and control privileges.

## 8. Why privileged should not be used for ordinary applications

A web app, API, worker, or batch processor typically only needs to read/write mounted data, open container ports, and call selected downstream services. Those needs are normally satisfied using unprivileged users, appropriate volumes, narrow capabilities, service accounts, and network policies.

Using `privileged` for ordinary applications causes several issues:

- An application RCE vulnerability can carry far greater impact.
- Attackers can leverage capabilities/devices to seek paths affecting the node.
- Admission policies struggle to distinguish genuine privilege needs from convenience settings.
- Every Pod scheduled on that node can be impacted if the node boundary is breached.
- Effective rights become hard to verify and revoke because apps may rely on undocumented broad access.
- Runtime detection struggles to separate legitimate admin actions from anomalous activity.

If an application fails when `privileged` is turned off, pinpoint the exact denied syscall, file, device, or operation. Grant the matching capability, volume, or API instead of enabling `privileged` just to make errors disappear.

## 9. Alternatives to privileged

Before granting broad privileges, pinpoint the real requirement and evaluate narrower options.

| Requirement | Preferred alternative to consider | What to verify |
|---|---|---|
| Bind ports below 1024 | `CAP_NET_BIND_SERVICE` or bind high port behind Service | Can the app bind a high port? |
| Read host logs | Dedicated host log agent with read-only mount of exact directory | Agent reads only required logs without accessing other secrets |
| Observe metrics | Node exporter/agent with minimal capabilities and mounts | Which fields must be read? |
| Manage networking | Dedicated CNI/plugin or agent | Can capabilities and node pools be restricted? |
| Mount volumes | Supported CSI driver or storage interface | Can mount privileges stay separated from the app? |
| Access GPU/devices | Kubernetes device plugins and resource requests | Are devices allocated per specific node/resource? |
| Host debugging | Time-bound break-glass tools with auditing and approval | Can snapshots/telemetry replace privileged shells? |
| Manage container runtime | Admin API via service identity or node agent | Can actions be scoped and callers authenticated? |
| Write temporary files | `emptyDir` or dedicated volume | Can read-only root filesystem be used? |
| Fix file permissions | UID/GID, `fsGroup`, narrow init container, or CSI ownership | Can permissions be set at provisioning rather than runtime? |

Alternatives must also be evaluated. For example, an over-privileged init container remains a privileged workload; moving tasks to a sidecar does not remove risk if privileges stay identical. The goal is reducing effective privileges and access scope.

## 10. Pod Security Standards and admission control

Pod Security Standards define Pod configuration levels. **Restricted** disallows privileged containers; **Baseline** also blocks privileged and common dangerous host settings; **Privileged** applies no PSS constraints. Pod Security Admission can `enforce`, `audit`, and `warn` per namespace.

Example applying `Restricted` to an application namespace:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-workloads
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Namespaces needing privileged workloads, if genuinely required, should be isolated with an explicit owner. Never label the entire cluster `privileged` just to let one DaemonSet run. Use supplemental admission policies to restrict exact permitted workloads, image registries, service accounts, node selectors, `hostPath`, and capabilities.

### 10.1. Admission-level controls

Policies should inspect:

- `securityContext.privileged` across all API-supported app/init/ephemeral containers.
- `allowPrivilegeEscalation`, capability additions/drops, and `runAsNonRoot`.
- `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort`, and mount propagation.
- Device access, `RuntimeClass`, and node placement.
- Namespaces, workload identities, image registries/digests, and owner labels.
- Exceptions scoped to specific workload/service account/namespace names with expirations.

Test admission policies across all actual workload types and API paths. Checking only Deployments lets DaemonSets, Jobs, or direct Pods take another route. Inspect updates, relevant subresources, and mutating webhooks that could alter specs after other policies run.

### 10.2. Do not treat namespace labels as sole proof

Namespace labels represent requested configuration. Verify Pod Security Admission is actually enabled, the policy version fits, requests are enforced, and other admission webhooks do not bypass it. Verify via audit events and test manifests in a lab cluster.

## 11. Example application workload without privileged

The following example illustrates an application Pod running non-root, disabling privilege escalation, dropping capabilities, applying `RuntimeDefault` seccomp, and using a read-only root filesystem:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-api
  namespace: app-workloads
  labels:
    app: catalog-api
spec:
  serviceAccountName: catalog-api
  automountServiceAccountToken: false
  containers:
    - name: api
      image: registry.example.com/catalog/api@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        privileged: false
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

This is a starting baseline, not a complete configuration for every application. Verify the image supports the UID/GID, writable directories are mounted separately if needed, the runtime supports seccomp, the service account has no unnecessary permissions, and `NetworkPolicy` restricts flows. If the app needs a specific capability, add only that capability with evidence rather than substituting `privileged`.

## 12. Example infrastructure workload requiring a controlled exception

A node agent may need host privileges to collect telemetry or manage an infrastructure component. This example illustrates a control record, not a recommendation to enable `privileged` by default:

```yaml
privileged_workload_exception:
  id: NODE-AGENT-EXCEPTION-001
  workload:
    kind: DaemonSet
    namespace: platform-security
    name: approved-node-agent
    owner_team: platform-security
  purpose: collect-approved-node-telemetry
  privilege:
    privileged: true
    required_capabilities: documented-by-vendor-and-owner
    host_namespaces: none-unless-required
    host_paths: explicitly-listed
    devices: none-unless-required
  placement:
    node_pool: dedicated-platform-pool
    tolerations: narrowly-scoped
    control_plane_nodes: prohibited
  identity:
    service_account: node-agent-runtime
    rbac: minimum-required
    cloud_identity: dedicated-workload-identity
  network:
    ingress: management-path-only
    egress: approved-telemetry-destinations
  supply_chain:
    registry: approved-registry
    image_digest: pinned-and-verified
    signature: required
    sbom_and_scan: required
  operations:
    audit: enabled
    runtime_monitoring: enabled
    change_approval: required
  exception:
    approver: platform-security-owner
    reason: documented-technical-need
    compensating_controls: dedicated-node-pool-and-restricted-egress
    expires_at: "2026-12-31"
    review_frequency: quarterly
```

Values above are placeholders needing real evidence. Specifically, `required_capabilities`, host paths, and devices must be itemized explicitly; never accept "vendor needs full access" without documentation and verification tests. If narrow capabilities or dedicated device/CSI/CNI interfaces suffice, prefer those options.

## 13. Scoped permission and configuration inspection

Reviews begin with YAML, live Pod specs, admission policies, and RBAC. Only test Pod creation or configuration changes in approved lab clusters or test namespaces.

Verification steps:

1. List Pods and controllers; identify owners, namespaces, nodes, and image digests.
2. Search for `privileged: true` across app containers, init containers, and authorized debug configs.
3. Inspect capability additions/drops, UID/GID, `allowPrivilegeEscalation`, and seccomp.
4. Review `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort`, devices, and mount propagation.
5. Inspect service accounts, token mounts, `RoleBinding`, and `ClusterRoleBinding`.
6. Determine permissions to create/modify Pods, DaemonSets, Jobs, ephemeral containers, and admission policies.
7. Verify image registries, digests, signatures, provenance, SBOMs, and vulnerabilities.
8. Reconcile node placement, `RuntimeClass`, kernel/runtime versions, and node pools.
9. Verify `NetworkPolicy`/CNI, egress, and paths to metadata or the control plane.
10. Inspect audit logs, runtime events, and alerts when privileged workloads are created or changed.
11. Reconcile exceptions against owners, justifications, scope, compensating controls, and expirations.
12. Verify configurations post-change and update inventory.

Granted identity permissions can be verified using `kubectl auth can-i` within permitted scope. Never attempt container escape exploits, host filesystem reads, device manipulation, or destructive commands in production. When runtime boundaries must be demonstrated, use lab environments and organization-approved test suites.

## 14. Logging, auditing, and runtime detection

Privileged workloads require closer monitoring because their actions can affect the node. Combine Kubernetes audit logs, node logs, container runtime telemetry, and cloud audits.

Events to monitor:

- Creating or updating Pods with `privileged: true`.
- Changes to capabilities, host namespaces, `hostPath`, devices, or mount propagation.
- New DaemonSets/Jobs in namespaces holding special privileges.
- Changes to service accounts, RBAC, or ephemeral container creation permissions.
- Changes to image digests, registries, or signatures of privileged workloads.
- Pods scheduled onto unexpected node pools.
- Anomalous access to runtime sockets, kubelet, host filesystems, or metadata endpoints.
- Processes, syscalls, modules, mounts, or network behavior deviating from agent baselines.
- Changes to admission policies or PSS/PSA labels.
- Use of exceptions past expiration or lacking change records.

Logs should correlate cluster, namespace, Pod UID, owner controller, container ID, image digest, node, service account, actor, and request ID. Never log Secret values, tokens, or sensitive content. Centralized logs must be protected so privileged Pods cannot easily alter or delete them using their own permissions.

## 15. Common attack paths

| Entry point | Weak condition | Potential impact path |
|---|---|---|
| Application RCE vulnerability | Application runs `privileged` | Process compromise → abuse capabilities/devices → impact kernel or node |
| Compromised node agent image | Privileged DaemonSet across many nodes | Malicious code executes broadly with host privileges |
| Mounted runtime socket | Container accesses runtime control socket | Create/edit workloads or access node resources via runtime rights |
| Sensitive `hostPath` | Writable mount or overly broad read rights | Read credentials/configs or alter host files |
| Service account with broad RBAC | Token mounted into container | Call Kubernetes API to read Secrets or alter workloads |
| Dangerous capabilities granted | Missing seccomp/LSM and workload exploited | Expanded kernel/network/process manipulation |
| Multi-tenant shared nodes | Weak runtime/kernel boundaries | Incident in one Pod affects co-located workloads on node |

These paths depend on specific configurations and vulnerabilities. `privileged` does not automatically grant `cluster-admin`, nor automatically enable `hostPID` or `hostNetwork`. Verify both host paths and Kubernetes API paths separately.

## 16. Prioritizing findings and remediation direction

| Finding | Potential impact | Initial remediation direction |
|---|---|---|
| Business application running `privileged` | Application flaws carry amplified host impact | Disable `privileged`, run non-root, and grant narrow privileges |
| Privileged DaemonSet running on all nodes | One compromised image impacts the entire cluster | Restrict node pools, images, and rights; narrow deployment scope |
| Unjustified `CAP_SYS_ADMIN` or broad capabilities | Expands kernel/mount/namespace manipulation | Identify syscalls/tasks and replace with specific capabilities |
| Mounted runtime socket | Can control runtime and workloads on the node | Remove; use scoped APIs/agents where possible |
| Writable `hostPath` to sensitive directories | Can read/alter host data | Remove mount or restrict path, read-only, and node scope |
| Combining `privileged` with `hostPID`/`hostNetwork`/`hostIPC` | Widens node visibility and interaction | Disable unneeded flags, isolate nodes, and control egress |
| Missing admission policy blocking `privileged` | New workloads can self-enable high privileges | Enforce PSS/PSA and owner-scoped exception policies |
| Unpinned digest or unverified signature | Privileged code can be substituted | Registry allowlist, digests, signatures, and provenance |
| Privileged workload SA holds overly broad rights | Host-level compromise can expand to control plane | Separate identities and RBAC least privilege |
| Missing audit/runtime monitoring | Hard to detect or investigate host activity | Central auditing, runtime detection, and alerts |
| Unexpiring exceptions | Special privileges persist indefinitely | Owners, approvals, expirations, and periodic reviews |

Prioritize privileged containers running on shared nodes, with runtime sockets/writable `hostPath`, `SYS_ADMIN`/`SYS_MODULE`, unverified images, or over-privileged service accounts. Necessary privileged workloads must still be treated as high-risk assets backed by compensating controls.

## 17. Lifecycle and exception management

Privileged permissions often appear in DaemonSets or agents installed early on, then linger even after functions change. Embed exceptions into the workload lifecycle and re-evaluate whenever images, nodes, capabilities, or access paths change.

A reference lifecycle:

1. **Registration:** record workload, container, purpose, and owner.
2. **Justification:** list exact syscalls, devices, paths, or APIs genuinely needed.
3. **Evaluate alternatives:** narrow capabilities, device plugins, CSI/CNI, host agents, or read-only mounts.
4. **Design scope:** namespace, node pool, service account, network, and image.
5. **Approval:** confirm risk, compensating controls, and expiration date.
6. **Deployment:** admission policy permits only the registered workload.
7. **Operations:** monitor changes, runtime behavior, nodes, and image provenance.
8. **Review:** confirm need persists, capabilities/host paths are still required, and owner remains accountable.
9. **Revocation:** disable `privileged`, remove mounts/devices, revoke roles, and retire the exception when unneeded.

Every exception must specify workload, container, namespace, cluster, node pool, image digest, needed privileges, owner, approver, compensating controls, and expiration date. If the image digest or purpose changes, re-evaluate rather than automatically inheriting old approvals.

## 18. Privileged container inventory checklist

- [ ] Inventoried Pod instances and controller templates, including app/init/sidecar/ephemeral containers.
- [ ] Searched for `privileged: true` and equivalent rights such as broad capabilities, devices, `hostPath`, or runtime sockets.
- [ ] Every privileged workload has a technical purpose and identified owner.
- [ ] Distinguished `privileged` from UID 0, `allowPrivilegeEscalation`, and host namespaces.
- [ ] Capabilities dropped by default and only justified permissions added back.
- [ ] `CAP_SYS_ADMIN`, `CAP_SYS_MODULE`, `CAP_SYS_RAWIO`, `CAP_SYS_PTRACE`, and `CAP_NET_ADMIN` reviewed individually.
- [ ] `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort`, devices, and mount propagation restricted.
- [ ] Runtime sockets never mounted into normal applications.
- [ ] Workloads run non-root where possible; seccomp/LSM applied if supported by runtime.
- [ ] Privileged workloads isolated onto dedicated node pools/clusters matching trust level.
- [ ] Service accounts and cloud identities hold minimal rights; tokens not auto-mounted when unneeded.
- [ ] Images come from trusted registries, pinned by digest, with verified signatures/provenance.
- [ ] Pod Security Admission/PSS and admission policies block unapproved privileged configs.
- [ ] Exceptions scoped strictly to specific workloads, namespaces, nodes, and expirations.
- [ ] Network ingress/egress and downstream access restricted.
- [ ] Kubernetes audits, node audits, and runtime detection enabled appropriately.
- [ ] Testing conducted strictly within approved cluster/namespace/node scope.
- [ ] Workflows exist to review, revoke privileges, and delete exceptions when workloads retire.

## Conclusion

Privileged containers sharply reduce default isolation layers and can extend the impact of an application bug to devices, the kernel, or the node. Inventorying must cover every container in a Pod, Linux capabilities, host namespaces, `hostPath`, devices, runtime sockets, service accounts, images, and node placement. For ordinary application workloads, run non-root, drop capabilities, disable privilege escalation, and use seccomp with read-only filesystems. When infrastructure agents genuinely need host privileges, restrict nodes, identities, networking, images, and duration while enforcing admission policies, auditing, and runtime monitoring. Every exception must carry technical justification, an owner, compensating controls, and a retirement plan so special privileges never turn into permanent attack paths.
