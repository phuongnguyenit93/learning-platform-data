# Restricting Access to Host Filesystem, Devices, and Resources

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, containers package applications but do not inherently create an absolute security boundary against the host. Containers still use the node's kernel and are granted access to the filesystem, devices, and resources through runtime configurations and Linux isolation mechanisms. An overly permissive Pod can read host data, access devices, exhaust CPU/memory, or affect other workloads.

Secure design requires limiting privileges to the minimum an application needs: running with an unprivileged UID/GID, using a read-only filesystem when possible, mounting only the right volumes and paths, dropping unnecessary Linux capabilities, applying seccomp/AppArmor/SELinux, avoiding host namespace sharing, allocating devices only through managed mechanisms, and setting appropriate resource requests/limits.

## 1. Which Mechanisms Isolate Containers?

On Linux, containers typically combine multiple kernel mechanisms:

- **Namespaces:** create isolated views of processes, networking, mounts, IPC, hostname, and user identity.
- **cgroups:** group and limit the usage of CPU, memory, I/O, and certain other resources.
- **Capabilities:** split traditional root powers into smaller privileges, such as `NET_BIND_SERVICE` or `SYS_ADMIN`.
- **Seccomp:** filters system calls a process is allowed to invoke.
- **AppArmor/SELinux:** apply Mandatory Access Control (MAC) policies to processes and resources.
- **Filesystem mounts and permissions:** determine which paths a process can see, read, or write.

These layers complement each other. Namespaces restrict what a process sees; permissions and MAC restrict permitted operations; seccomp restricts system calls; cgroups cap resource consumption. No single layer replaces the others.

Standard containers still share a kernel with the node. If workloads run untrusted code or tenants have vastly different trust levels, consider sandboxed runtimes or separate nodes/clusters instead of treating standard containers like independent virtual machines.

## 2. Distinguishing Pod, Container, and Node Boundaries

| Scope | Example Resources | Control Mechanism |
|---|---|---|
| Container | Processes, root filesystem, capabilities, system calls | Container securityContext, image, runtime |
| Pod | Network namespace, volumes, default UID/GID, shared process namespace if enabled | Pod securityContext, Pod spec, volume mounts |
| Kubernetes Namespace | Group of resources and workloads in the API | RBAC, ResourceQuota, LimitRange, Pod Security Admission, NetworkPolicy |
| Node | Kernel, devices, host filesystem, kubelet, container runtime | OS hardening, node access control, runtime, admission policy |
| Cluster | Control plane, API, node pools, and tenants | Authentication, authorization, admission, auditing, and network boundaries |

A Kubernetes Namespace is a scope for organizing API resources, not a Linux namespace, and it does not independently create a kernel security boundary. Two Pods in different Kubernetes Namespaces can still run on the same node and share a kernel. You must combine RBAC, Pod Security Admission, NetworkPolicy, resource quotas, and workload placement controls.

## 3. Linux Namespaces Restrict Process Visibility

The container runtime creates namespaces so processes have isolated views:

| Linux Namespace | Isolated Scope | Example |
|---|---|---|
| PID | Process tree | Processes in a container do not see all host processes by default |
| Network | Network interfaces, routes, ports, and sockets | A Pod has its own network stack |
| Mount | Filesystem mount tree | A container has its own root filesystem and volume mounts |
| IPC | System V IPC and POSIX message queues | Limits IPC sharing with processes outside the namespace |
| UTS | Hostname and domain name | A container has its own hostname |
| User | UID/GID mapping | Maps users inside a container to different UIDs on the host if user namespaces are configured |

Certain Pod settings can share the node's namespaces:

- **`hostNetwork: true`** uses the host's network namespace.
- **`hostPID: true`** uses the host's PID namespace.
- **`hostIPC: true`** uses the host's IPC namespace.

These options reduce isolation. Enable them only when a workload has a specific operational justification, such as certain node agents needing host visibility. Standard applications should use the isolated defaults.

Example Pod not sharing host namespaces:

~~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: isolated-api
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  containers:
    - name: api
      image: ghcr.io/example/api:1.0.0
~~~~

The `false` values above express explicit intent. When omitted, the default for these fields is `false`.

## 4. Restricting the Filesystem with a Read-Only Root Filesystem

Containers usually have a root filesystem composed of image layers and a container runtime writable layer. If an application is compromised and the root filesystem allows writes, an attacker can modify binaries, startup scripts, temporary configurations, or tools inside the container. Changes in the writable layer are typically lost when the container instance is replaced, yet they can still cause impact while the container runs.

**`readOnlyRootFilesystem: true`** instructs the runtime to mount the container's root filesystem in read-only mode. The application can only write to volumes mounted with appropriate write permissions.

Implementation steps:

1. Check which directories the application needs to write to, such as `/tmp`, caches, uploads, or log files.
2. Separate data requiring long-term persistence into a PVC or external storage service.
3. Create an `emptyDir` for temporary data written during the Pod lifecycle.
4. Mount ConfigMaps/Secrets in read-only mode.
5. Enable `readOnlyRootFilesystem` and test startup, request handling, logging, and shutdown.

Example:

~~~~yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: tmp
    mountPath: /tmp
  - name: uploads
    mountPath: /data/uploads
volumes:
  - name: tmp
    emptyDir:
      sizeLimit: 128Mi
  - name: uploads
    persistentVolumeClaim:
      claimName: api-uploads
~~~~

In this example, the root filesystem is read-only; `/tmp` is a temporary area and `/data/uploads` is a dedicated data area. `emptyDir` is deleted when the Pod is deleted, while a PVC has its own lifecycle governed by the PersistentVolumeClaim and PersistentVolume.

## 5. Choosing Volumes for the Right Purpose

| Volume Type | Purpose | Security/Lifecycle Considerations |
|---|---|---|
| emptyDir | Cache, scratch space, temporary files in a Pod | Not persistent storage; data is lost when the Pod is deleted |
| ConfigMap | Non-secret configuration | Typically mounted read-only; avoid storing credentials |
| Secret | Passwords, tokens, certificates | Restrict RBAC, mount to the right containers, and protect data at rest |
| PVC | Data that must survive the Pod lifecycle | Control access modes, filesystem permissions, backups, and encryption |
| Projected volume | Combines ConfigMap, Secret, Downward API, or tokens | Project only needed sources and audiences |
| hostPath | Direct access to paths on the node | High risk; can expose or modify host data |

Do not mount the entire `/`, `/etc`, `/var/lib/kubelet`, container runtime sockets, or node credential directories into applications. If an application only needs to read a configuration file, use a ConfigMap/Secret or a dedicated volume mounted read-only.

`volumeMounts[].readOnly: true` restricts write permissions on the mount inside the container. It does not replace filesystem file/ACL permissions and does not make sensitive data safe if the container is still able to read that file.

## 6. Why Is `hostPath` Dangerous?

`hostPath` attaches a path on the node directly into a container. If a sensitive directory is mounted writable, processes inside the container can modify host data depending on permissions and mount configuration. Particularly dangerous paths include:

- `/var/run` or container runtime sockets.
- `/var/lib/kubelet` and kubelet data directories.
- `/etc/kubernetes` containing control plane/node configurations.
- `/root`, `/home`, or directories holding credentials.
- `/dev` containing device nodes.
- `/proc` and `/sys` if mounted with overly broad permissions.

Prefer ConfigMap, Secret, PVC, or `emptyDir`. If a node agent genuinely needs `hostPath`, mount the exact subdirectory, use `readOnly: true` if possible, specify an explicit `type`, run under an appropriate UID/GID, and restrict the workload to trusted node pools.

Example of mounting host logs read-only:

~~~~yaml
volumes:
  - name: host-logs
    hostPath:
      path: /var/log/my-service
      type: Directory
containers:
  - name: log-reader
    volumeMounts:
      - name: host-logs
        mountPath: /host-logs
        readOnly: true
~~~~

This is only an example for a trusted node agent. Standard applications should not be granted permission to read the host filesystem.

## 7. UID, GID, and File Access Permissions

Applications should not run as root unless necessary. Pod/container `securityContext` supports:

- **`runAsUser`:** UID of the process.
- **`runAsGroup`:** primary GID of the process.
- **`runAsNonRoot: true`:** requires the container to run as a user other than UID 0.
- **`fsGroup`:** supplementary group used for volume access permissions in supported cases.
- **`supplementalGroups`:** supplementary groups for the process.
- **`fsGroupChangePolicy`:** controls how kubelet handles volume ownership/permissions when applying `fsGroup`.

Example:

~~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
  containers:
    - name: api
      image: ghcr.io/example/api:1.0.0
~~~~

The image must have the binaries and directories accessible to this UID/GID. If files in the image are readable only by root, the container may fail to start. Check owners, modes, and groups of application directories during image build.

`fsGroup` can help processes access volumes via group ownership, though behavior depends on the volume type and CSI driver. Some drivers handle permissions on the storage side; `fsGroupChangePolicy: OnRootMismatch` avoids unnecessary recursive ownership changes when the root directory already matches. Do not assume all volumes change permissions identically.

## 8. Linux Capabilities: Grant Only Minimal Privileges

Traditional root holds numerous special privileges. Linux capabilities split these into smaller groups. For example:

- `NET_BIND_SERVICE`: bind to privileged ports below 1024.
- `CHOWN`: change file ownership.
- `DAC_OVERRIDE`: bypass certain traditional permission checks.
- `NET_ADMIN`: modify network configuration.
- `SYS_ADMIN`: broad privilege covering many system administration operations.
- `SYS_PTRACE`: observe/trace other processes within certain scopes.

Containers should not retain capabilities simply because the default image was built with them. You can drop all capabilities and add back only truly necessary privileges:

~~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
~~~~

In this example, the container is only granted permission to bind privileged ports. If the application runs on port 8080 or another unprivileged port, no capabilities need to be added.

`allowPrivilegeEscalation: false` prevents a process from acquiring higher privileges through mechanisms like setuid/setgid and sets `no_new_privs` on the process. It does not replace dropping capabilities, running non-root, or using seccomp.

## 9. Avoiding Privileged Containers

`privileged: true` grants very broad privileges to a container and can allow access to host devices along with many capabilities. This is a high-risk configuration that can defeat multiple isolation layers.

Do not use `privileged` merely to:

- Fix permissions on an application directory.
- Bind a low port when a minimal capability or high port can be used.
- Read application logs.
- Access a GPU or device that already has a device plugin.
- Work around mount errors caused by a misconfigured PVC.

If a node agent genuinely needs `privileged`, restrict it to an administrative namespace, trusted images, minimal ServiceAccount/RBAC, appropriate node selectors/taints, an update schedule, and access controls over who can modify the Pod template.

## 10. Seccomp Restricts System Calls

Linux processes use system calls to interact with the kernel. Seccomp filters can block or limit unnecessary system calls. Kubernetes supports configuring seccomp profiles at the Pod or container level:

~~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
~~~~

Common options:

- **`RuntimeDefault`:** uses the default profile provided by the container runtime.
- **`Localhost`:** uses a profile pre-installed on the node at a configured path.
- **`Unconfined`:** applies no seccomp profile; should be avoided for standard workloads.

`RuntimeDefault` is an appropriate starting point for many workloads. Exact profiles depend on the runtime and version; if an application needs a blocked system call, identify the syscall and evaluate a custom profile rather than switching the entire container to `Unconfined`.

`Localhost` profiles must be deployed uniformly across all nodes eligible to run the Pod. If a node lacks the profile or the path is wrong, the container may fail to start.

## 11. AppArmor and SELinux

AppArmor and SELinux are kernel-level Mandatory Access Control mechanisms. They add file access, capability, and process operation policies alongside Unix permissions.

**AppArmor** typically attaches profiles to processes. A profile can allow an application to read configuration directories, write to data directories, and block access to sensitive paths. Kubernetes can configure AppArmor profiles if supported by the node and runtime.

Example configuring the `RuntimeDefault` profile on Kubernetes versions supporting this field:

~~~~yaml
securityContext:
  appArmorProfile:
    type: RuntimeDefault
~~~~

**SELinux** uses labels and policies to control access. Kubernetes provides `seLinuxOptions` to set user, role, type, and level per node policy:

~~~~yaml
securityContext:
  seLinuxOptions:
    level: "s0:c123,c456"
~~~~

Do not copy SELinux labels or AppArmor profile names from one node to another without checking the policy. Profiles must exist and be loaded on the node; misconfiguration can cause access denials or Pod startup failures.

## 12. Device Access: Do Not Arbitrarily Mount `/dev`

Node devices can include GPUs, FPGAs, specialized network cards, storage devices, or dedicated hardware. Direct access to device nodes can allow a container to control hardware or affect other workloads.

For Kubernetes-supported devices, prefer device plugins:

1. A plugin runs on the node, discovers devices, and advertises extended resources.
2. The scheduler accounts for device resources in the Pod's requirements.
3. Kubelet calls the plugin to allocate the device to the container.
4. The runtime/device plugin configures the necessary device nodes, mounts, or environment variables.
5. The Pod receives only the devices allocated per its request and plugin capabilities.

Example requesting one NVIDIA GPU:

~~~~yaml
resources:
  limits:
    nvidia.com/gpu: 1
~~~~

Resource names depend on the installed device plugin. For extended resources, specifying a limit usually sets the corresponding request to the same value if omitted. Devices are not allocated if the node does not advertise sufficient resources or the plugin is unhealthy.

Do not mount all of `/dev` using `hostPath` and do not enable `privileged` to access a GPU when a device plugin provides allocation. If specialized hardware not managed by a plugin is needed, a dedicated node agent design and host privilege review are required.

## 13. Limiting CPU and Memory with Cgroups

Kubernetes uses cgroups via the container runtime and kubelet to enforce resource limits. Requests help the scheduler choose nodes and support certain allocation mechanisms; limits cap maximum consumption for enforceable resources.

| Resource | Request | Limit | Behavior When Exceeded/Insufficient |
|---|---|---|---|
| CPU | CPU capacity used for scheduling and relative sharing | CPU quota cap | Container may be throttled when exceeding quota |
| Memory | Memory amount used for scheduling | Maximum memory cap | Container may be OOMKilled when exceeding limit |
| Ephemeral storage | Required local ephemeral storage | Cap on local ephemeral storage usage | Pod may be evicted when exceeding limit or node runs low |
| Extended resource | Special device/resource requirement | Amount of resource allocated | Pod stays Pending if node lacks sufficient resources |

Example:

~~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
    ephemeral-storage: 512Mi
  limits:
    cpu: "1"
    memory: 512Mi
    ephemeral-storage: 1Gi
~~~~

`250m` CPU corresponds to one-quarter of a CPU core in Kubernetes units. `256Mi` memory is 256 mebibytes. A CPU limit of `1` allows up to the equivalent of one CPU core in how quota is enforced. A memory limit of `512Mi` caps the container's memory; exceeding it may trigger an OOM kill by the kernel.

## 14. CPU Throttling and Memory OOM

CPU limits do not kill processes when exceeded; the runtime/cgroups throttle CPU time. If the limit is lower than actual demand, the application may experience throttling, increased latency, and probe timeouts.

Memory limits differ from CPU limits. Memory is not throttled the same way; when a container exceeds its limit, the kernel may terminate processes via OOM kill. Kubernetes usually surfaces the `OOMKilled` status in container `state`/`lastState`.

Do not set limits based solely on average usage. Measure peak memory, startup, caches, garbage collection, native memory, and buffers. Requests set too low can cause the scheduler to pack too many Pods onto a node; limits set too high or omitted can allow one workload to monopolize resources and affect other Pods.

## 15. Ephemeral Storage and `emptyDir`

Containers use local ephemeral storage for writable layers, container logs, and `emptyDir` volumes on the node. Without appropriate requests/limits, a workload can consume node disk capacity and trigger `DiskPressure`.

~~~~yaml
resources:
  requests:
    ephemeral-storage: 1Gi
  limits:
    ephemeral-storage: 2Gi
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 1Gi
~~~~

`emptyDir.sizeLimit` caps the temporary volume capacity where supported; the `ephemeral-storage` resource limit caps total local ephemeral storage accounted to the container/Pod by kubelet. These two fields do not replace each other.

If `emptyDir.medium: Memory`, the volume is backed by `tmpfs` and data counts toward the memory usage of the container writing data. Do not use memory-backed `emptyDir` for large files if memory limits are insufficient.

## 16. PIDs and Other Resources

A process can spawn many child processes or threads. Excessive PIDs can exhaust node resources and disrupt other workloads. Kubelet has a configuration to limit PIDs per Pod on a node, typically called `podPidsLimit`; this is a node/kubelet setting rather than a standard container `resources` field.

Other resources that may need control:

- Number of file descriptors and sockets per process.
- Connection pools to databases/brokers.
- Thread and worker counts.
- Volume I/O throughput and IOPS.
- HugePages if required by the application.
- Extended resources like GPUs or FPGAs.

Kubernetes resource requests/limits do not replace internal application limits. Size pools, queues, and concurrency according to allocated capacity.

## 17. Pod Security Standards and Pod Security Admission

Pod Security Standards define three main levels:

| Level | Purpose | Characteristics |
|---|---|---|
| Privileged | Workloads needing broad host access | Minimally restrictive; used only for trusted system workloads |
| Baseline | Prevent common privilege escalation configurations | Blocks many dangerous host/privileged configurations |
| Restricted | Hardening for standard applications | Requires non-root, seccomp, capability restrictions, and tighter controls |

Pod Security Admission can enforce, audit, or warn per policy level on a Namespace. Example applying `restricted` to an application namespace:

~~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~~

Policy versions can be pinned using `pod-security.kubernetes.io/*-version` labels to avoid unexpected behavior changes during cluster upgrades. Before enforcing, run `audit`/`warn` and fix non-compliant workloads, especially DaemonSets or workloads needing host access.

`Restricted` does not replace RBAC, NetworkPolicy, image scanning, or node hardening. It is an admission layer checking Pod configurations against standards.

## 18. Example Pod Following Least Privilege

The following manifest combines non-root execution, a read-only root filesystem, minimal capabilities, default seccomp, and resource limits:

~~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-api
  namespace: shop
  labels:
    app: hardened-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: ghcr.io/example/api:1.0.0
      ports:
        - name: http
          containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 250m
          memory: 256Mi
          ephemeral-storage: 256Mi
        limits:
          cpu: "1"
          memory: 512Mi
          ephemeral-storage: 1Gi
      volumeMounts:
        - name: tmp
          mountPath: /tmp
        - name: config
          mountPath: /etc/app/config
          readOnly: true
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 128Mi
    - name: config
      configMap:
        name: hardened-api-config
~~~~

Before applying, verify the image can run as UID 10001 and does not need to write to the root filesystem. If the application requires another writable directory, add a volume at that exact path with proper ownership. Do not add capabilities or host permissions just to make the manifest pass; determine exactly which operation is denied.

## 19. ServiceAccounts and API Tokens

Pods can have a ServiceAccount token mounted to call the Kubernetes API. If the application does not need API access, set `automountServiceAccountToken: false` to minimize credentials inside the container.

If API calls are needed:

- Use a dedicated ServiceAccount per workload.
- Grant minimal RBAC scoped by namespace and resource.
- Do not grant `cluster-admin` to applications.
- Use projected service account tokens with appropriate audiences/expirations for integrations.
- Never log tokens or bake them into images.
- Revoke and rotate credentials according to policy.

Kubernetes API access is part of the security boundary. A container running non-root yet holding a token with cluster-wide Secret read access still poses severe risk.

## 20. ResourceQuota and LimitRange per Namespace

ResourceQuota limits total resources or object counts used within a Namespace. LimitRange can set default requests/limits, minimums/maximums, and request-to-limit ratios for containers/Pods.

Example LimitRange:

~~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: app-defaults
  namespace: shop
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
      max:
        cpu: "2"
        memory: 2Gi
~~~~

Example ResourceQuota:

~~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: app-quota
  namespace: shop
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
~~~~

Quotas prevent a namespace from consuming all managed capacity, though they do not enforce fair CPU/memory sharing at the node level. The scheduler still needs to find a node with sufficient resources; reaching a quota limit can block new Pods from being created.

## 21. Separating Sensitive Workloads from Untrusted Workloads

Namespaces and labels help organize workloads, yet if two groups have very different trust levels, consider:

- Using dedicated node pools for sensitive workloads.
- Applying taints/tolerations and node affinity to control placement.
- Using a sandboxed RuntimeClass for untrusted workloads if supported by the infrastructure.
- Disallowing `hostPath` or host namespaces for regular workloads.
- Restricting networking with NetworkPolicy.
- Using admission policies to block `privileged`, `hostPath`, and dangerous capabilities.
- Separating cluster administration rights from application deployment rights.

Taints/tolerations and node selectors are scheduling mechanisms, not standalone security boundaries. You must control who can edit Pod specs, node labels, and tolerations; if users can select sensitive nodes or add broad tolerations themselves, placement rules can be bypassed.

## 22. RuntimeClass and Sandboxed Runtimes

RuntimeClass lets a Pod select a container runtime handler configured on the node. Some environments provide sandboxed runtimes such as gVisor or Kata Containers to increase isolation compared to containers sharing the host kernel directly.

~~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed
handler: runsc
~~~~

Pods can reference it:

~~~~yaml
spec:
  runtimeClassName: sandboxed
  containers:
    - name: untrusted-worker
      image: ghcr.io/example/worker:1.0.0
~~~~

The handler name is only an example and must match the runtime installed on the node. Sandboxing can affect performance, syscall compatibility, devices, and storage; workloads must be tested. RuntimeClass does not install the runtime automatically and does not guarantee Pods can run on every node.

## 23. Protecting the Host Node

Container isolation depends on node security. If a node is compromised, multiple workloads on that node can be impacted. Node-level measures include:

- Using minimal node operating systems and updating kernels/runtimes.
- Restricting SSH or interactive access; using audited administration mechanisms.
- Protecting kubelet credentials and container runtime configurations.
- Preventing regular workloads from accessing runtime sockets or kubelet directories.
- Enabling auditing and monitoring host changes.
- Limiting privileged DaemonSets and reviewing node agent images.
- Separating node pools by trust level and workload type.
- Maintaining patching, node replacement, and recovery procedures when host compromise is suspected.

Do not grant `hostPID`, `hostNetwork`, `hostPath`, or `privileged` to applications merely for debugging convenience. Use controlled diagnostic tools and remove them once finished.

## 24. Common Anti-Patterns

| Anti-Pattern | Risk | Mitigation |
|---|---|---|
| Running every container as root | Increases impact if a process is compromised | `runAsNonRoot`, dedicated UID/GID |
| `privileged: true` for applications | Excessively broad host and device access | Drop capabilities, grant only required privileges |
| Broad or writable `hostPath` mounts | Reading/modifying host files, runtime, or kubelet | Use dedicated volumes, `readOnly`, and narrow paths |
| Mounting all of `/dev` | Unnecessary device access | Device plugins and extended resources |
| Root filesystem always writable | Attackers can modify binaries/configs at runtime | `readOnlyRootFilesystem` and bounded writable volumes |
| Unbounded memory/ephemeral storage | OOMs, DiskPressure, and node impact | Requests/limits, `sizeLimit`, quotas |
| Arbitrary `hostPID`/`hostNetwork` usage | Loses process/network isolation | Keep isolated namespaces |
| Omitting seccomp or MAC | Process retains broad syscall/access surface | `RuntimeDefault` and appropriate policies |
| Treating Kubernetes Namespace as a kernel sandbox | Misjudging tenant boundaries | Combine PSA, RBAC, networking, node pools, and sandboxed runtimes |
| Granting broad ServiceAccount permissions | Exposing Secrets or modifying cluster resources | Least-privilege RBAC and disable automount when unneeded |

## 25. Diagnosing Permission and Resource Errors

When a Pod fails to start or an application cannot read/write files, distinguish among image issues, Linux permissions, volume mounts, SELinux/AppArmor, seccomp, and node issues:

~~~~bash
# View Pod, node, and container status
kubectl get pod hardened-api -n shop -o wide

# View Events, security context, and volume mounts
kubectl describe pod hardened-api -n shop

# View the manifest stored by the API
kubectl get pod hardened-api -n shop -o yaml

# View application logs
kubectl logs hardened-api -n shop

# View resource usage if Metrics Server is running
kubectl top pod hardened-api -n shop
kubectl top node

# View namespace quotas and limits
kubectl describe resourcequota -n shop
kubectl describe limitrange -n shop

# View Pod Security policy on the namespace
kubectl get namespace shop --show-labels

# View node conditions and taints
kubectl describe node <node-name>
~~~~

Common indicators:

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `permission denied` writing files | UID/GID lacks rights, read-only volume, or MAC policy | `runAsUser`, `fsGroup`, mode/owner, mount flags, audit logs |
| Container fails to start as non-root | Image requires root or directory blocks new UID | Dockerfile, ownership, and entrypoint |
| `Operation not permitted` | Missing capability, blocked by seccomp/AppArmor/SELinux | Identify syscall/operation and policy |
| `OOMKilled` | Memory exceeded limit or node pressure | Container `lastState`, memory metrics, and limits |
| CPU throttling, high latency | CPU limit too low or node contention | CPU throttling metrics, requests/limits |
| `FailedScheduling` | Node lacks requests, quota, or affinity match | Pod Events, node allocatable, quotas |
| `DiskPressure`/eviction | Ephemeral storage or logs consuming too much disk | Node conditions, ephemeral usage, `emptyDir`/logs |
| GPU not visible | Device plugin/node resource not advertised or exhausted | Node allocatable, plugin Pods, and extended resources |

Do not resolve `permission denied` by immediately enabling `privileged`. First determine which UID the process runs under, who owns the file, whether the mount is read-only, and which kernel policy denied the operation.

## 26. Workload Hardening Checklist

- Does the container run with a non-root UID/GID?
- Is `runAsNonRoot: true` enabled and is the image compatible?
- Can the root filesystem be switched to read-only?
- Are writable directories mounted via purpose-built `emptyDir`/PVCs?
- Are config/secret volumes mounted read-only and only to containers that need them?
- Are `hostPath`, `hostPID`, `hostIPC`, or `hostNetwork` present; if so, have their justification and scope been reviewed?
- Have capabilities dropped `ALL` and added back only required privileges?
- Is `allowPrivilegeEscalation: false` enabled?
- Is seccomp `RuntimeDefault` or an appropriate profile applied?
- Are AppArmor/SELinux policies available on the node and tested?
- Are devices allocated via device plugins/extended resources rather than broad `/dev` mounts?
- Do CPU, memory, and ephemeral storage have requests/limits?
- Does `emptyDir` have `sizeLimit`; do memory-backed volumes fit within the memory budget?
- Is the ServiceAccount token disabled when unneeded; is RBAC least privilege?
- Does the namespace have appropriate Pod Security Admission settings?
- Do untrusted workloads need a sandboxed RuntimeClass or dedicated node pool?
- Are the host node, kubelet, and runtime protected and patched?

## 27. Key Takeaways

- Containers isolate via Linux namespaces, cgroups, capabilities, seccomp, MAC policies, and filesystem mounts; standard containers still share the node's kernel.
- A Kubernetes Namespace is an API organizational boundary, not a kernel sandbox.
- `readOnlyRootFilesystem` reduces the ability to modify the root filesystem; writable data should be directed to appropriate volumes.
- `hostPath`, host namespaces, `privileged`, and broad `/dev` mounts expand host access and must be restricted.
- Run non-root, use dedicated UID/GID, `fsGroup`, and proper permissions to limit file privileges.
- Drop unnecessary capabilities, disable privilege escalation, and use seccomp `RuntimeDefault`.
- AppArmor/SELinux add mandatory access control if supported by the node/runtime.
- Device plugins and extended resources are the standard way to allocate GPUs or specialized hardware to Pods.
- CPU, memory, and ephemeral storage need requests/limits; CPU can throttle, memory can trigger OOMKilled, and local storage can cause eviction.
- Pod Security Standards/Admission help enforce Pod configurations; combine them with RBAC, NetworkPolicy, and node hardening.
- Untrusted workloads may require a sandboxed RuntimeClass or dedicated node pools.

By strictly bounding filesystem, device, and host resource access, workloads receive only the permissions required to operate, reducing the likelihood that a compromised container impacts the node or other applications in the cluster.
