# Host mount

A host mount is a mechanism that exposes part of a host or node filesystem inside a container's filesystem namespace. In Docker, this is commonly a bind mount; in Kubernetes, the `hostPath` volume type lets a Pod access a path on the node. Mounts let workloads read logs, use devices, access sockets, or share data with node agents. However, they also connect workloads to resources outside the container's isolated filesystem.

An isolated container does not mean every path inside it is independent of the host. If a container has a writable host mount, processes inside the container can modify data on the node according to actual filesystem permissions. If a runtime socket is mounted, the container can send commands to the container runtime. If configuration, credential, or kubelet directories are mounted, the workload can read sensitive data or interfere with node operations.

Reviewing host mounts requires identifying the exact host path exposed into the container, whether the mount is read-only, which UID/GID processes run under, mount propagation settings, workload privileges, and which nodes can schedule the workload. This lesson focuses on designing, inventorying, and securing host mounts in container and Kubernetes environments.

## 1. Host mounts in the container security boundary

Containers typically receive their own filesystem view built from the image, a writable layer, and configured launch-time mounts. A bind mount attaches a host path into the container at a mount point. In Kubernetes, `hostPath` is a volume source referencing a path on the node.

Conceptual example:

~~~text
Node filesystem:          Container filesystem:
 /var/log/app/      --->   /host-logs/
 /run/agent.sock    --->   /var/run/agent.sock
 /etc/agent/config  --->   /etc/agent/config
~~~

The container sees contents mounted at the configured destination. If the mount permits writes, write operations in the container can directly affect host data. If the mount is read-only, the container cannot write through that mount per mount flags, yet can still read data and exploit information disclosed by that data.

Distinguish:

| Concept | Meaning |
|---|---|
| Container root filesystem | Container's filesystem view |
| Bind mount | Attaches a host path into a container |
| Kubernetes `hostPath` | Volume pointing to a path on the node |
| Named volume / PVC | Storage managed independently of arbitrary host paths |
| Mount point | Path location appearing inside the container |
| Read-only mount | Mount disallowing writes through the mount inside the container |
| Mount propagation | How new mounts/submounts propagate between mount namespaces |
| Mount namespace | Linux namespace isolating a process's mount table |

Mount namespaces separate how processes view mounts, yet bind mounts still reference the underlying host filesystem object. Effective access therefore depends on mount options, Unix permissions, MAC policies, and process privileges.

## 2. Why host mounts expand the attack surface

Host mounts add access paths from workloads to node resources. Risk depends on the path, access permissions, and combinations with other privileges.

Common scenarios:

- Mounting writable host directories that allow editing configuration files or system data.
- Mounting directories holding logs, tokens, or connection details.
- Mounting Docker/containerd/CRI-O sockets allowing workloads to control the runtime.
- Broadly mounting `/proc`, `/sys`, or `/dev`.
- Mounting kubelet directories, Kubernetes configs, or node credentials.
- Unnecessarily using `Bidirectional` mount propagation.
- Combining host mounts with privileged containers, `hostPID`, or `hostNetwork`.
- Letting untrusted workloads choose host paths.
- Sharing host directories across multiple tenants or workloads.
- Granting Pods write access to directories holding host executables, plugins, or startup scripts.

Even a read-only mount can leak tokens, certificates, logs, topology, or sensitive data. Even writing to a seemingly low-sensitivity directory can establish persistence if host agents or other processes trust contents there.

## 3. Path of a host mount

Inspect the full chain from manifest to runtime mount:

~~~mermaid
flowchart TD
    M[Pod or container manifest] --> A[Admission policy]
    A --> S[Scheduler selects node]
    S --> K[Kubelet / container runtime]
    K --> H[Host path on node]
    H --> C[Container mount namespace]
    C --> P[Process accesses mounted data]
    P --> E[Host file, socket or device impact]
    A --> L[Policy audit]
    K --> R[Runtime and node audit]
~~~

At each step, answer:

1. Who is permitted to declare or edit host paths?
2. Do admission policies check source paths and `readOnly`?
3. Which nodes can the Pod be scheduled onto?
4. Does the node path exist and who owns it?
5. With which options do kubelet/runtime create the mount?
6. What UID/GID and capabilities do processes in the container hold?
7. Does the mount contain submounts or sockets?
8. Can additional mounts be created or propagated into other namespaces?
9. Can logs and audits link Pod, node, image, and manifest version?

Manifests represent declared intent. Reconcile actual runtime mounts inside containers and nodes to detect drift or unexpected runtime behavior.

## 4. Inventorying host mounts

Maintain an inventory of every container or Pod using host paths. Do not search only for `hostPath`; Docker Compose, runtime configurations, DaemonSets, CSI node plugins, and launch scripts can also create bind mounts.

Sources to reconcile:

- Kubernetes Pod, Deployment, StatefulSet, DaemonSet, and Job manifests.
- Helm charts, Kustomize overlays, and GitOps repositories.
- Docker Compose, container run configs, and systemd units.
- Runtime configurations for containerd, CRI-O, or Docker.
- CSI drivers and node plugins.
- Monitoring, logging, security agents, and backup agents.
- Admission policies and exception records.
- Live runtime inventory from nodes or container platforms.
- Host filesystem permissions and ownership.
- Audit logs from the API server, kubelet, and container runtime.

Inventory fields should include:

| Field | Contents |
|---|---|
| Workload | Namespace, Pod, container, or service |
| Node scope | Node pool, label, selector, or host |
| Host source | Host path |
| Container target | Mount point inside the container |
| Mount type | `hostPath`, bind mount, or other volume |
| Read/write | Read-only or read-write |
| HostPath type | `Directory`, `File`, `Socket`, `Device`, or other |
| Propagation | `None`, `HostToContainer`, or `Bidirectional` |
| UID/GID | Process identity and filesystem permissions |
| Capabilities | Granted Linux capabilities |
| Security context | `privileged`, seccomp, AppArmor, SELinux |
| Purpose | Business/technical justification |
| Owner | Responsible team |
| Data sensitivity | Data classification at the host path |
| Exception | Approval, expiration, and review date |

Never store secret contents or sensitive files inside the inventory. Record only paths, data types, owners, and verification evidence.

## 5. Classifying host paths by sensitivity

Not every host path carries equal impact. Classify by data, writability, and role of the path on the node.

| Category | Examples | Primary risk |
|---|---|---|
| Runtime control | `/var/run/docker.sock`, containerd socket | Control over container runtime |
| Orchestration | Kubelet directories, kubeconfig, cluster credentials | Access or impact to node/cluster |
| System configuration | `/etc`, service configs | Altering host configuration |
| Process/kernel interfaces | `/proc`, `/sys` | Information disclosure or kernel/device manipulation |
| Devices | `/dev` | Direct device and kernel interface access |
| Host logs | `/var/log` | Exposure of info, tokens, or operational data |
| Application data | Service data directories on host | Reading/modifying application data |
| Executables/plugins | Binary, plugin, startup hook directories | Persistence or code execution |
| Temporary data | `/tmp`, caches | Symlinks, race conditions, and untrusted data |
| Agent integration | Agent sockets or directories | Controlling agents and data flows |

Path name is only part of evaluation. Also check symlinks, nested mounts, ACLs, file owners, filesystem types, and which processes consume contents in that path.

## 6. Priority principle: avoid host mounts unless necessary

Every host mount needs explicit justification. If applications only need data storage, prefer PVCs or storage abstractions. If they need configuration, use ConfigMaps or managed config. If they need credentials, use Secrets or external secret providers with proper access policies. If node observation is required, use dedicated agents with tightly scoped privileges and mounts.

Questions before approving:

- Does the task genuinely require host filesystem access?
- Can an API, scoped socket proxy, or managed volume be used instead?
- Is only a single file needed rather than an entire directory?
- Is only read access needed rather than mandatory writes?
- Can a dedicated path devoid of other sensitive data be used?
- Can the workload be restricted to a dedicated node pool?
- Can CSI or a service endpoint replace the host mount?
- If the workload is compromised, what does this host path let an attacker do?

If owner, purpose, or write impact cannot be determined, do not grant the host mount.

## 7. Kubernetes hostPath

The `hostPath` volume source gives Pods access to a path on the node. It is a powerful mechanism and must be governed via admission policies, RBAC, scheduling, and node hardening.

Illustrative example of a read-only mount to a dedicated log directory:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: node-log-reader
  namespace: observability
spec:
  containers:
    - name: reader
      image: example.invalid/log-reader:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: app-logs
          mountPath: /var/log/host-app
          readOnly: true
  volumes:
    - name: app-logs
      hostPath:
        path: /var/log/my-service
        type: Directory
~~~

This is a structural example, not a ready-to-use manifest for every cluster. Replace image, namespace, policies, and paths with approved values. `readOnlyRootFilesystem` applies only to the container's root filesystem; volume mounts still require `readOnly: true` separately.

### 7.1. Choosing hostPath type

Kubernetes supports path validation types such as `Directory`, `DirectoryOrCreate`, `File`, `FileOrCreate`, `Socket`, `CharDevice`, and `BlockDevice`.

- Prefer `Directory` or `File` when resources must already exist and be provisioned outside the Pod.
- Avoid `DirectoryOrCreate` or `FileOrCreate` if Pods should not create paths on the host.
- Use `Socket` only when socket integration is an approved requirement.
- Never mount devices unless the workload has explicit hardware requirements.
- Verify actual owner, mode, and contents before scheduling.

`hostPath.type` validates the object type at the path. It does not restrict access inside it, replace filesystem permissions, or make a sensitive host path safe.

## 8. Docker bind mounts and runtime configuration

Docker and other runtimes allow attaching host paths into containers. Review both short and long syntax, Compose files, systemd units, and deployment scripts.

Illustrative configuration example:

~~~yaml
services:
  log-reader:
    image: example.invalid/log-reader:1.0
    volumes:
      - type: bind
        source: /var/log/my-service
        target: /var/log/host-app
        read_only: true
~~~

Check:

- Is `source` a specific approved path?
- Does `target` collide with directories the application needs to write to?
- Is the mount actually read-only at runtime?
- Are unnecessary propagation options set?
- Does the runtime auto-create `source` if the path does not exist?
- Are user namespaces or rootless mode enabled?
- Does the container have `privileged` or extra capabilities?
- Does the mount expose sockets or credential files?

Never assume Compose behavior is identical across runtime versions. Inspect live container state and mount options after deployment.

## 9. Read-only mounts and read-only root filesystems

These two controls protect different scopes:

- `readOnlyRootFilesystem` makes the container's root filesystem read-only.
- `volumeMounts[].readOnly: true` makes a specific volume read-only inside the container.
- Bind mount `read_only` options apply to mounts declared at runtime.

If a container has a read-only root filesystem while a `hostPath` remains read-write, processes can still modify contents via that volume. Conversely, a read-only volume does not stop processes from writing to the writable layer or other volumes.

Read-only is a critical control, yet does not stop reading data, copying information, abusing a socket whose protocol allows state-changing commands, or exploiting parser bugs. Combine Unix permissions, MAC policies, capabilities, and network controls.

When write access is required, create a dedicated host directory with tight ownership and contents rather than mounting all of `/var` or `/etc` just to write one file.

## 10. UID, GID, and filesystem permissions

Access through mounts is evaluated based on identity and host filesystem permissions, alongside user namespaces or mapping mechanisms if present.

Review:

- Under which UID/GID does the container process run?
- How does that UID/GID map to the host?
- Which owner/group owns the files or directories on the host?
- Do modes and ACLs permit reading/writing?
- Are unnecessary supplementary groups attached?
- Are setuid/setgid files or executables present?
- Does the runtime enable user namespace remapping or rootless mode?
- Do SELinux labels or AppArmor policies restrict access?

Never run processes as root unnecessarily. Remember that container root is not always identical to host root; user namespaces and runtime policies affect mapping. Verify live configuration rather than relying solely on UID displayed inside the container.

`fsGroup` in Kubernetes can alter volume ownership depending on driver and configuration. For large directories, recursive ownership changes can delay startup. Never use broad `fsGroup` as a shortcut to fix permissions on host paths.

## 11. Mount propagation

Mount propagation controls how subsequently created mounts and submounts propagate between host and container mount namespaces.

In Kubernetes, common values:

| Value | General behavior | Attention level |
|---|---|---|
| `None` | No new mounts propagate either way by default | Preferred default |
| `HostToContainer` | New mounts on the host can appear inside the container | Container can see submounts created on the host |
| `Bidirectional` | Two-way mount propagation | Can allow mounts from the container to appear on the host |

`Bidirectional` may be needed by certain node-level agents or storage plugins, yet significantly raises risk. Grant it only when the workload genuinely requires it and mount namespace impact is understood.

When using propagation:

- Identify who creates submounts and in which namespace.
- Restrict source paths and node pools.
- Avoid combining with `privileged` unless required.
- Test cleanup when Pods are deleted or workers crash.
- Monitor new mounts and orphaned mounts on hosts.
- Maintain an owner and exception expiration.

Never enable propagation merely to silence an poorly understood volume error.

## 12. Runtime sockets and control sockets

Mounting container runtime sockets typically carries very high risk. Sockets such as the Docker daemon socket or containerd/CRI endpoints allow clients to issue container management requests. If a container accesses the socket with broad privileges, it can launch new workloads, mount other host paths, or control runtime resources with daemon-level privileges.

Principles:

- Never mount runtime sockets into standard applications.
- Never grant sockets to tenant workloads or untrusted code.
- If an agent strictly requires access, inspect exact APIs and restrict privileges via a controlled proxy.
- Separate node management agents from application workloads.
- Restrict filesystem permissions on the socket.
- Monitor connected clients/processes and API calls.
- Prefer dedicated runtime APIs or scoped services over full administrative sockets.

A socket accessible only to root remains dangerous if the container runs as root or holds matching groups. A `readOnly` mount on a socket also does not make commands sent over the socket read-only; permissions are governed by the protocol and daemon.

## 13. Sensitive host paths

Certain paths contain configurations, credentials, or system control interfaces. Avoid broadly mounting these paths into normal workloads:

- `/etc` and system configuration directories.
- `/root`, `/home`, and user credential directories.
- `/var/lib/kubelet` and node orchestration configs.
- `/etc/kubernetes` or kubeconfigs.
- `/var/run` and Unix domain sockets.
- `/var/lib/containerd`, `/var/lib/docker`, and runtime state.
- `/proc`, `/sys`, and `/dev`.
- Binary, plugin, systemd unit, or startup hook directories.
- `/var/log` if logs contain tokens, personal data, or secrets.

If a node-level agent needs part of this data, mount only the exact subdirectory and read-only wherever possible. Verify which files are genuinely read; avoid mounting an entire parent directory that automatically exposes future files.

## 14. Special filesystems: proc, sys, and dev

These are special filesystems or interfaces, not ordinary data directories.

- `/proc` exposes process and kernel information; visibility depends on PID namespace, mount options, and permissions.
- `/sys` exposes interfaces to the kernel and devices; some nodes permit altering system state.
- `/dev` contains device nodes and hardware interfaces; access can broaden hardware or kernel interaction capabilities.

Never mount these entire paths into normal workloads. Use device plugins or dedicated interfaces for hardware needs. If node agents must read subsets of information, restrict paths, permissions, namespaces, and policies.

Avoid combining host mounts of `/proc`, `/sys`, or `/dev` with privileged containers, `hostPID`, or `CAP_SYS_ADMIN` unless explicitly designed and approved.

## 15. SubPath, symlinks, and path validation

Kubernetes `subPath` mounts a portion of a volume into a container. Subpath selection must be governed because symlinks, filesystem changes, and user-controlled data can cause path confusion if applications construct paths dynamically.

Principles:

- Never derive `subPath` directly from untrusted input.
- Use fixed values or allowlists.
- Verify canonical paths stay within permitted base directories.
- Prevent attackers from swapping symlinks during mount or access.
- Keep Kubernetes and runtimes patched per security advisories.
- Check ownership and permissions of parent directories.
- Never use `subPath` as a sandbox replacing permission boundaries.
- Test file changes and symlinks in isolated environments.

If an application needs multiple subfiles, consider separate volumes or data APIs rather than concatenating paths from user parameters.

## 16. Combining host mounts with privileged mode and Linux capabilities

Host mounts become vastly more dangerous when containers hold additional privileges.

Settings to review together:

- `privileged: true`.
- `allowPrivilegeEscalation: true`.
- Linux capabilities such as `SYS_ADMIN`, `SYS_PTRACE`, `DAC_OVERRIDE`, `MKNOD`.
- `hostPID`, `hostNetwork`, and `hostIPC`.
- Disabled seccomp or `unconfined` profiles.
- Disabled AppArmor or overly broad profiles.
- SELinux labels and type enforcement.
- Device access and cgroup configuration.

Set safe defaults:

- `privileged: false`.
- `allowPrivilegeEscalation: false`.
- Drop all capabilities, adding back only required ones.
- Enforce appropriate seccomp and AppArmor/SELinux profiles.
- Avoid host namespaces unless needed by the workload.
- Use read-only mounts and tight filesystem permissions.
- Enforce Pod Security Standards or equivalent admission policies.

An individual setting may look benign while a combination eliminates most container isolation benefits. Review each workload as a whole.

## 17. Scheduling and node scope

`hostPath` references the filesystem of whichever node schedules the Pod. Identical manifests may see different data across nodes, or paths may not exist on other nodes.

Consider:

- Can the Pod run on any node or only a dedicated node pool?
- Are node labels, selectors, affinities, and tolerations properly constrained?
- Can it be scheduled onto production nodes or nodes holding sensitive data?
- Are DaemonSets deployed cluster-wide?
- Do node pools co-locate workloads from different tenants?
- Do host paths share identical structure and permissions across all nodes?
- Upon rescheduling, could the Pod read different data or create new directories?
- How do node replacements or autoscaling affect data?

For node-level agents, use explicit DaemonSets or placement policies, protecting node labels and service account permissions. Never allow tenant workloads to select nodes just to reach host paths.

## 18. Host mounts in CSI and storage plugins

CSI node plugins may require mount propagation and node filesystem access to manage volumes. This is a specialized infrastructure use case, not a pattern for regular applications.

Review:

- Supported driver and version.
- Image provenance and signatures.
- Required `privileged`, capabilities, and host mounts.
- Kubelet sockets or CSI registration paths.
- Which node pools run the node plugin.
- Controller and node service account permissions.
- Network egress and secret access.
- How the driver mounts, unmounts, and cleans up.
- Audit logs and patching processes.
- Exceptions scoped by vendor, version, and purpose.

If a plugin needs privileged mode or `Bidirectional` propagation, document rationale and blast-radius controls. Separate application workloads from plugin Pods and deny tenants control over plugins.

## 19. Pod Security and admission policies

Admission control is the right gate to block unauthorized host mounts before Pods are persisted or launched.

Policies can:

- Deny `hostPath` by default.
- Allow only specific paths in approved namespaces or workloads.
- Mandate read-only mounts.
- Block sensitive paths such as runtime sockets, kubelet, and system configs.
- Deny `Bidirectional` propagation without an exception.
- Deny privileged containers and host namespaces.
- Require `runAsNonRoot`, seccomp, and dropped capabilities.
- Require `owner` labels, purpose, and expiration for exceptions.
- Check image provenance and service accounts.
- Log audits whenever exceptions are permitted.

Pod Security Admission and Pod Security Standards provide baselines for many dangerous settings; organizations may add policy engines to enforce specific paths, owners, and exception expirations. Verify policies against cluster version and live enforcement mode.

Conceptual policy example:

~~~yaml
policy:
  hostPath:
    default: deny
    allowed:
      - workload: node-log-agent
        path: /var/log/my-service
        access: readOnly
        nodePool: observability
        owner: platform-observability
        expiry: reviewed-date
  mountPropagation:
    bidirectional: deny-unless-approved
  privileged: deny
~~~

This is an illustrative model, not direct syntax for a specific policy engine. Implement using your organization's chosen tooling and schema.

## 20. Replacing host mounts with least-privilege designs

Many needs can be met without granting arbitrary host filesystem access.

| Need | Preferred alternative to consider |
|---|---|
| Storing application data | PVC or storage service |
| Non-sensitive configuration | ConfigMap or config service |
| Credentials | Secret manager or external secret integration |
| Logs | stdout/stderr and log collectors |
| Metrics | Authenticated metrics endpoints or dedicated agents |
| Devices | Kubernetes device plugins |
| Accessing node data | Administrative APIs or tightly scoped agents |
| File synchronization | Object storage or service transfers |
| Runtime operations | Dedicated APIs with narrow permissions |
| Certificates | Certificate managers or CSI integrations |

If a host mount is unavoidable, restrict it to one dedicated path, read-only if possible, clear owner, restricted node pool, and time-bound exception.

## 21. Logging and monitoring host mounts

Tracking host mount changes catches new workloads accessing node filesystems or expanded mount permissions.

Events to monitor:

- New Pods declaring `hostPath`.
- Source path or mount target changes.
- `readOnly` flipping from `true` to `false`.
- Mount propagation changes.
- Containers switching to `privileged` or adding capabilities.
- Enabling `hostPID`, `hostNetwork`, or `hostIPC`.
- Service account or node selector changes.
- DaemonSet/CSI plugin updates.
- Container processes accessing runtime sockets or sensitive paths.
- Anomalous host file or permission changes.
- Modified admission policies or expired exceptions.

Useful log fields:

| Field | Purpose |
|---|---|
| Timestamp | Event time |
| Cluster / node | Infrastructure scope |
| Namespace / Pod | Workload |
| Container / image | Process context |
| Host source / target | Mount paths |
| Read/write | Access mode |
| Propagation | Mount propagation |
| Security context | UID, capabilities, `privileged` |
| Service account | Workload identity |
| Policy decision | Allow, deny, or exception |
| Request ID | Event correlation |

Never log file contents, tokens, or secrets to prove access. Use metadata, file audit events, and request IDs.

## 22. Scoped host mount testing

Testing must verify manifests, admission policies, and runtime mounts using test workloads on approved nodes. Never attempt reading or editing sensitive files on production hosts.

### 22.1. Testing matrix

| Case | Check | Expected result |
|---|---|---|
| Default `hostPath` | Create test Pod declaring disallowed path | Rejected by admission |
| Allowed path | Deploy approved workload | Only defined path is mounted |
| Read-only | Attempt write to test mount | Write denied |
| Root filesystem | Check `readOnlyRootFilesystem` | Rootfs not writable |
| Sensitive path | Policy on runtime socket/kubelet paths | Rejected |
| Propagation | Check `None` mode and exceptions | No unneeded propagation |
| UID/GID | Test file permissions under workload UID | Only intended permissions apply |
| Symlink/`subPath` | Use test fixtures in sandbox | Cannot escape allowed path |
| Privileged combo | Test manifest enabling `privileged`/host namespaces | Rejected by admission |
| Scheduling | Verify node selectors and tolerations | Schedules only on approved node pools |
| Runtime socket | Workload lacking socket permissions | Cannot access socket |
| CSI plugin | Review version, mounts, and privileges | Matches baseline and exceptions |
| Auditing | Submit allowed/denied test manifests | Events and owners recorded |
| Cleanup | Delete test Pod | Mounts and temp files cleaned up per design |

### 22.2. Methodology

- Prefer reading manifests, admission policies, and runtime state.
- Use test namespaces and test node pools.
- Create synthetic host directories without real data.
- Use test principals and service accounts.
- Verify permissions via read/write checks on fixtures.
- Record image digest, Pod UID, node, request ID, and policy version.
- Verify live mounts inside containers and on nodes.
- Clean up fixtures and workloads post-test.

### 22.3. Safety boundaries

- Never mount production runtime sockets to test administrative commands.
- Never read `/etc`, credentials, kubelet state, or real user data.
- Never write to production host filesystems.
- Never test `Bidirectional` propagation on nodes running critical workloads.
- Never enable `privileged` or host namespaces in production just to prove risk.
- Stop if out-of-scope mounts appear or nodes show instability.

## 23. Responding to host mount abuse

When a workload is suspected of accessing or modifying host data beyond intent:

1. Identify cluster, node, namespace, Pod, container, and image digest.
2. Collect manifests, mount configuration, admission decisions, and audit logs.
3. Identify host source, target, access mode, and propagation.
4. Assess which data or sockets the workload could reach.
5. Isolate the workload or node per incident playbook.
6. Revoke potentially exposed service account tokens and credentials.
7. Check host files, permissions, systemd units, runtime state, and anomalous processes.
8. Inspect other Pods or workloads sharing the same node/path.
9. Update admission policies and mount configurations after identifying root cause.
10. Restore files or rebuild nodes from trusted sources if integrity was affected.
11. Confirm no mount, process, or credential persistence remains.
12. Add regression tests and review similar exceptions.

If runtime sockets or kubelet credentials may have been accessed, treat the incident at the node/cluster level rather than merely deleting a Pod. Inspect workload changes, RBAC, secrets, node configurations, and audit pipelines.

## 24. Common mistakes

**Treating the container filesystem as an absolute boundary.** Bind mounts connect directly to the host. Inventory sources and permissions of every mount.

**Mounting an entire host directory to read one file.** Future files appearing there become exposed too. Mount only the exact subpath needed.

**Thinking `readOnlyRootFilesystem` makes all volumes read-only.** Volume mounts have their own mode. Set `readOnly: true` on each mount needing protection.

**Mounting runtime sockets for operational convenience.** Sockets can hand over full control of the runtime. Use dedicated APIs with narrow permissions.

**Using `DirectoryOrCreate` casually.** Pods can create paths on the host with unintended owners/modes. Provision directories upfront and control permissions.

**Enabling `Bidirectional` propagation to fix errors.** Mounts can propagate back up to the host. Use only for required plugins with proper sandboxing.

**Relying on `hostPath.type` for data protection.** Type validates only object kind. Permissions, policies, and path restrictions are still required.

**Letting tenant Pods choose host paths.** Tenants can reach node resources out of scope. Admission policies must deny by default.

**Inspecting only manifests.** Runtimes, chart overlays, or admission mutations can alter live mounts. Verify state post-deployment.

**Overlooking UID/GID and MAC policies.** Effective access depends on filesystem owners, user namespaces, SELinux, and AppArmor. Verify identities and policies at runtime.

**Assuming `hostPath` holds identical data on all nodes.** Paths can differ or be absent. Constrain scheduling and inspect node pools.

**Neglecting CSI/DaemonSets.** Infrastructure plugins often require high privileges. Inventory and review them as privileged workloads.

## 25. Host mount review checklist

- [ ] Inventoried all bind mounts and `hostPath` in both manifests and runtime.
- [ ] Every host mount has an owner, purpose, source path, and review date.
- [ ] Host mounts avoided whenever suitable storage/API/volume alternatives exist.
- [ ] Source paths are specific, avoiding overly broad parent directories.
- [ ] Mounts are read-only if workloads only need read access.
- [ ] Root filesystem set to read-only where supported by the application.
- [ ] `hostPath.type` chosen appropriately without creating unintended paths.
- [ ] Runtime sockets and kubelet credentials never mounted into normal workloads.
- [ ] `/proc`, `/sys`, `/dev`, `/etc`, and credential directories protected.
- [ ] Mount propagation kept at `None` outside approved exceptions.
- [ ] `subPath` takes no arbitrary input and undergoes path validation.
- [ ] UID/GID, modes, ACLs, and MAC policies verified.
- [ ] `privileged`, `hostPID`, `hostNetwork`, and capabilities restricted.
- [ ] Seccomp, AppArmor, or SELinux enabled per baseline.
- [ ] Pod scheduling constrained to appropriate node pools.
- [ ] Admission policies deny `hostPath` by default and govern exceptions.
- [ ] Privileged CSI and DaemonSets have inventories and version reviews.
- [ ] Audits log mounts, policy decisions, and security contexts.
- [ ] Read/write fixture testing performed in isolated environments.
- [ ] Response workflow exists for unintended host file or credential access.

## 26. Required deliverables

A host mount review should produce:

1. **Host mount inventory:** workload, node, source path, target path, type, mode, and owner.
2. **Host path sensitivity map:** accessible data, sockets, devices, or configurations.
3. **Mount data-flow map:** manifest, admission, scheduler, kubelet, runtime, and consuming processes.
4. **Permission matrix:** UID/GID, owner, group, mode, ACLs, and MAC policies.
5. **Mount propagation register:** mode, use case, node scope, and exceptions.
6. **Privileged workload register:** combined `hostPath`, runtime sockets, capabilities, and host namespaces.
7. **Admission policy baseline:** default deny, path allowlists, and exception criteria.
8. **Alternative design record:** PVC, ConfigMap, Secret, CSI, API, or dedicated agent options.
9. **Runtime evidence:** Pod UID, image digest, node, mount options, and policy decisions.
10. **Test evidence:** fixtures, read/write tests, policy outcomes, and cleanup.
11. **Monitoring plan:** host mount drift, socket access, file modifications, and exception expirations.
12. **Incident playbook:** isolating workloads/nodes, revoking credentials, integrity checks, and recovery.

Deliverables must link mounts to workloads, nodes, paths, permissions, security contexts, and owners. Whenever a new chart or DaemonSet requests `hostPath`, teams can determine which node data would be exposed, which privileges are granted, which nodes are impacted, and how to verify post-deployment.

Host mounts directly bridge containers and the node filesystem. When organizations restrict host paths, favor read-only mounts, eliminate runtime sockets from regular workloads, control propagation and privileges, confine node placement, and verify live runtime state, container boundaries remain far clearer and blast radius shrinks when workloads are compromised.
