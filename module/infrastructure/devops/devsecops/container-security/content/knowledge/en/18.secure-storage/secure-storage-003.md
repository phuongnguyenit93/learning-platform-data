# Bind Mounts and the Ability to Modify Host Data

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Secure Storage  
> **Focus:** Understanding how filesystems are shared between containers and hosts, the risk of modifying or reading data outside the image, controlling Docker bind mounts and Kubernetes `hostPath`, and verifying actual permissions with evidence instead of merely reading configurations.

## 1. Learning Objectives and Real-World Scenario

After this lesson, learners can:

1. Explain what a **bind mount** is and distinguish it from image layers, Docker named volumes, Kubernetes `emptyDir`, and PVCs.
2. Accurately describe why a write operation from a container process into a bind mount **can directly modify files on the host**, even when the image does not change.
3. Read and configure `--mount type=bind`, `-v`, `readonly`/`ro`, `volumeMounts.readOnly`, and `hostPath` options.
4. Evaluate UID/GID, POSIX modes, ACLs, SELinux, user namespaces/rootless, and factors affecting actual read/write permissions.
5. Identify risks when mounting Docker/container-runtime sockets, system directories, source code, keys, host configs, or shared data.
6. Write policies restricting `hostPath`, separate permissions for sidecar/init containers, inspect mounts at runtime, and investigate host data modifications.
7. Practice isolated labs **without touching production hosts**, prove the difference between read-write and read-only bind mounts, and produce a safe release checklist.

**Scenario:** A containerized service uses Docker Compose to analyze reports. The team bind-mounts the host's `/srv/reports` to `/data` inside the container because the application needs to read input files. The mount is writable by default; a filename-handling bug causes the application to overwrite files in the shared directory. The image keeps the same digest, the container is removed and recreated, yet files on the **host were modified**, affecting other applications and backups.

For a quick fix, the team enables `readOnlyRootFilesystem: true` in Kubernetes while leaving the `hostPath` mount read-write. The incident continues: a read-only root filesystem does not automatically make **volume mounts** read-only. This lesson separates those two boundaries and verifies them through actual behavior.

In the DevSecOps container security module, storage protection connects with secrets management, Linux privilege limits, image signing, SBOMs, registries, Pod/Kubernetes policies, and incident response. **A validly signed image can still damage the host if granted a dangerous mount.**

## 2. Bind Mounts: Mechanism and Trust Boundaries

### 2.1. Definition

A **bind mount** attaches an existing path in the host filesystem (file or directory) to another path in the filesystem seen by container processes. Source data **is not copied into image layers**. The same filesystem object can be accessed via both the host path and the container path, subject to permissions and mount options.

Example:

```text
Host:       /srv/reports/today.csv
                      │
Docker: --mount type=bind,src=/srv/reports,dst=/data
                      │
Container:  /data/today.csv
```

If the mount is writable and the container process has matching POSIX/ACL permissions, modifying `/data/today.csv` can immediately alter `/srv/reports/today.csv`. Replacing the container or rebuilding the image **does not restore** the original host file contents.

### 2.2. Filesystem Boundary Diagram

```mermaid
flowchart LR
  A["Host filesystem: /srv/reports"] <--> B["Bind mount: /data"]
  B <--> C["Container process: UID/GID + permissions"]
  D["Image layers: root filesystem"] --> E["Container rootfs"]
  E --> C
  F["Host backups / other processes"] <--> A
  C --> G{"Actual mount and permissions"}
  G -- "rw + permitted" --> H["Host data can be modified"]
  G -- "ro or deny" --> I["Writes denied through that mount"]
```

Note: **read-only mode on a mount** does not change the underlying source data's nature. A host process or another container with a read-write mount can still modify the file; the reading container can then observe the new version.

### 2.3. Differences from Other Storage Types

| Mechanism | Data Source | Security Things to Know |
|---|---|---|
| **Container writable layer** | Container-specific writable layer | Changes are typically lost when container is removed; may temporarily hold sensitive data |
| **Docker bind mount** | Specific file/directory on the host or machine running Docker daemon | Valid writes can modify host data; `ro` configured separately |
| **Docker named volume** | Data managed by a Docker volume driver | Can outlive containers, but typically does not point directly to arbitrary host paths |
| **Docker tmpfs** | Temporary memory in the execution environment | Does not persist stably like host files; has limits and still needs secret management |
| **Kubernetes `emptyDir`** | Pod-lifecycle storage area on the node | Shared among containers in the Pod; deleted when Pod is removed, not durable backup |
| **Kubernetes `hostPath`** | Path on the node running the Pod | Host risk similar to bind mount; adds multi-node and admission risks |
| **PVC + CSI** | Persistent storage per driver/storage class | Can isolate from host paths; supports access modes/snapshots/permissions per driver |

**Do not confuse "named volume" with "cannot affect the host".** Volume data is still stored somewhere and can be shared, modified/deleted, or exposed if Docker/storage permissions are too broad. The difference is that bind mounts point directly to an existing host path, making unintended contact with system data easy.

### 2.4. A Bind Mount Obscures Data Already Inside the Image

Suppose an image contains `/app/config.yaml`. Mounting a host directory onto `/app` **hides** the image's `/app` contents from the container's view at that path rather than deleting them from image layers. If the host directory lacks needed files, the application may error even though the original image had them.

Additional risk: mounting the host onto a path containing binaries, libraries, or configs trusted by the application can alter **runtime behavior** without rebuilding the image. The image digest stays immutable, yet the data source or executables used from the mount may have changed.

## 3. Read-Write Defaults and Docker Options

### 3.1. `--mount` Syntax

Illustrative example; source paths must be owned and verified by the operator:

```bash
docker run --rm \
  --mount "type=bind,src=/path/on/host,dst=/data" \
  alpine:3.23 \
  sh -c 'ls -la /data'
```

With standard Docker bind mounts, if `readonly` is not specified, the mount is **read-write by default**, though that does not guarantee the process can write: Linux permissions, mount options, SELinux, and other layers can still deny it.

Using a read-only mount:

```bash
docker run --rm \
  --mount "type=bind,src=/path/on/host,dst=/data,readonly" \
  alpine:3.23 \
  sh -c 'ls -la /data'
```

### 3.2. `-v`/`--volume` Syntax

```bash
# Read-write by default when permissions allow:
docker run --rm -v "/path/on/host:/data" alpine:3.23 ls /data

# Read-only through this mount:
docker run --rm -v "/path/on/host:/data:ro" alpine:3.23 ls /data
```

Important difference: for bind mounts, `-v` can **auto-create the source directory if the source path does not exist yet** (easily masking path typos), whereas `--mount type=bind` normally fails if the source does not exist unless options supporting source creation are used in compatible versions. In production, verify that the path exists, has the expected file/dir type, owner, symlinks, and immutability before running containers.

Do not attach `/`, `/etc`, `/root`, kubelet directories, credential directories, or runtime sockets just to test syntax. The labs below use **dedicated randomly generated directories**.

### 3.3. Per-Mount Read-Only Differs from Read-Only Root Filesystem

| Configuration | Scope | Does Not Guarantee |
|---|---|---|
| Docker `--read-only` | Container image root filesystem | All bind mounts/named volumes are read-only |
| Docker `--mount ...,readonly` | One specific bind mount | Other mounts, host, or other containers will not modify files |
| Docker `-v source:target:ro` | One specific bind mount | Source will not change from the host side |
| Kubernetes `readOnlyRootFilesystem: true` | Container root filesystem | `hostPath`/PVC/`emptyDir` automatically become read-only |
| Kubernetes `volumeMounts[].readOnly: true` | Corresponding mount in that container | Other containers in the Pod lack read-write mounts |
| App opening a file with `O_RDONLY` | One file open operation | Other apps/processes lack write access |

**Rule:** if host data is input-only, declare the mount **read-only right at `volumeMount`**; if the container needs to write, choose a separate directory/volume designed for output. A read-only root filesystem is an additional layer.

### 3.4. Bind Propagation and Nested Mounts

A mount can be subject to **mount propagation** settings (private/shared/slave and recursive variants). Docker normally uses appropriate isolation modes for regular bind mounts; Kubernetes also has `mountPropagation` and privilege requirements depending on mode.

**Do not enable broad propagation without a specialized need.** Allowing mounts created inside a container to propagate back to the host can expand impact beyond file modification. Specialized tools like storage daemons, CSI, or node agents may need propagation; they must undergo dedicated review and never be used for ordinary business apps.

Recursive read-only behavior for nested mounts depends on the kernel and runtime. Do not conclude "the outer mount is read-only so every submount is definitely read-only" without verifying with the actual runtime and version documentation.

## 4. Actual Permissions: UID/GID, ACLs, SELinux, and Namespaces

### 4.1. The Kernel Checks Permissions by Numeric IDs

Bind mounts do not change host file ownership in ways predictable from container usernames. Processes are typically checked against **UID, GID, supplementary groups, and filesystem ACL/mode**. Example:

```text
Host source:  /srv/reports       owner=1000:1000  mode=0700
Container:    UID=10001          GID=10001
Bind mount:   /data              mode=rw

=> Process UID 10001 normally cannot write /data on POSIX Linux
   without other ACL/mapping/special permissions.
```

A mount marked `rw` only states **there is no read-only restriction from that mount**; it does not bypass filesystem permission checks.

### 4.2. Factors That Can Change Outcomes

- **User namespaces/userns-remap:** UID 0 inside the container can map to a non-zero UID on the host; visible numbers differ between namespaces.
- **Rootless container runtime:** daemon runs without host root, yet host file permissions still require verification; does not automatically make all bind mounts safe.
- **Docker Desktop:** file sharing through a VM or OS backend has UID/ACL semantics differing from native Linux.
- **Supplementary groups:** secondary GIDs can let a process read/write files belonging to that group.
- **ACLs:** can grant permissions different from simple displayed `rwx` mode bits.
- **SELinux/AppArmor:** mandatory protections can deny access even when UID/mode allow it.
- **NFS/remote filesystems:** root squash, server ACLs, permission mapping, and mount options affect access.
- **Host read-only filesystem:** an upper mount or storage backend can cause all writes to fail.
- **Capabilities:** special privileges can bypass certain checks depending on policy/kernel.

### 4.3. Why Are `chmod 777` and `chown -R` Dangerous?

Fixing a `Permission denied` error with `chmod -R 777 /host/shared` can open write access to other users/containers on the host. Running `chown -R` on a shared source path can change ownership of data belonging to other services or disrupt backups/agents.

Preferred fixes:

1. Use a read-only mount if the application does not need to write.
2. Separate outputs into a dedicated volume/directory with narrow owner/group permissions.
3. Choose matching UID/GID via `USER` or `runAsUser/runAsGroup`.
4. Grant access using designed ACLs or groups, **not world-writable**.
5. Check SELinux/CSI policies and mappings before altering ownership.
6. If data migration/permission changes are unavoidable, assess scope, snapshots/backups, downtime, and other applications.

### 4.4. Particular Caution with SELinux Relabeling

On SELinux-enabled systems, Docker offers bind volume relabeling options such as `:z` or `:Z` in `-v` syntax. Relabeling can change security labels **on host files**, not merely metadata inside the container. Do not test relabeling on system directories or shared data. Apply only in lab directories or resources approved by an administrator with full awareness of the impact.

## 5. Threat Model for Bind Mounts and `hostPath`

### 5.1. High-Risk Paths

| Path Type | Risk When Mounted into Container | Controls |
|---|---|---|
| CI source code/workspace | Modifying code, artifacts, or configs before build; integrity impact | Use read-only checkouts for non-build jobs; isolated workspaces |
| Host configuration directories | Modifying system, agent, or service configs | Do not mount unless necessary; configure via authorized APIs |
| SSH/certificate/secrets directories | Reading private keys/tokens, exposing sensitive info | Use secret store/minimal mounts; never attach parent directories |
| Host logs | Reading logs containing PII/credentials, deleting/altering trails | Low-privilege log collector, append-only/controlled agents |
| Container runtime/kubelet directories | Affecting containers, nodes, and other workloads | Strictly forbid for regular apps; policy for system agents |
| Docker/containerd sockets | Accessing container/host management API | Never grant to untrusted apps; narrowly scoped API proxy if mandatory |
| Backup/snapshot data | Modifying/deleting recovery copies or hiding ransomware | Separate privilege domains; immutable/offline backups where appropriate |
| Shared persistent data | Overwriting another service/tenant's files | Separate volumes, ACLs, unique UID/GID, and auditing |
| App executable/binary/config paths | Changing app behavior without rebuilding | Read-only and allowlisted mounted files |

### 5.2. A Read-Only Socket Mount Does Not Make the API Read-Only

A dangerous mistake:

```text
-v /var/run/docker.sock:/var/run/docker.sock:ro
```

This **is not a secure design for read-only Docker API access**. A read-only mount applies to the filesystem view, whereas a process allowed to connect to the Unix socket can still send API requests that **create/modify/delete** Docker resources depending on daemon authorization. Container management sockets or endpoints can equate to host privileges.

**Do not use socket mounts, even `:ro`, in labs.** In CI, if image builds are needed, prefer isolated build architectures, scoped identities, and specific APIs rather than mounting the entire daemon socket into untrusted workloads.

### 5.3. Attacks Do Not Necessarily Require UID 0

A UID 10001 process can modify a host file if:

- The host directory or file is owned by UID 10001.
- Group/ACLs permit writes.
- The mount is `rw` and the filesystem allows the operation.
- It can write into another tenant's data due to shared GIDs or overly permissive settings.

Therefore **non-root does not replace read-only mounts, data separation, and admission policies**. Image signatures, CVE scanners, and read-only root filesystems also do not replace `hostPath` permissions.

## 6. How Does Modifying Host Data Differ from Modifying an Image?

| Criterion | Image Layer | Writable Container Layer | Read-Write Bind Mount |
|---|---|---|---|
| Where does data live? | Registry and content-addressed layers | Runtime storage for container | Host/VM filesystem source |
| Does editing a file change the image digest? | Cannot edit published image in place | No | No |
| Are changes lost when the container is removed? | Image is unaltered | Typically lost with container lifecycle | **Usually remains on the host** |
| Can other apps see the change? | Only when using a different image | Generally not directly | Yes, if sharing the same data source |
| Risk-reduction policy | Image signing, build provenance | Read-only rootfs, ephemeral layout | Read-only mounts, permissions, source separation, backups/audit |
| How must recovery work? | Redeploy trusted image | Recreate container | Restore/fix **host data** and verify integrity |

**Scenario:** a program overwrites a host file holding configuration. Rebuilding the application image with the same signature still does not revert the host file to its old state. Supply chain controls and storage controls are **two distinct domains**.

## 7. Docker Compose: A Risky Configuration and Its Remediation

### 7.1. Pattern Prone to Abuse

```yaml
# RISK ILLUSTRATION - do not deploy to production.
services:
  report-viewer:
    image: example.invalid/report-viewer:demo
    volumes:
      - /srv/reports:/data
```

By default the mount can be **read-write**. If the application only needs to read reports, this is excessive privilege. The tag is mutable; the config specifies no UID/GID, seccomp, capabilities, controlled source path, or separate output directory.

### 7.2. Least-Privilege Pattern

```yaml
# REFERENCE CONFIGURATION; replace with real image/digest, UID, and paths.
services:
  report-viewer:
    image: registry.example.invalid/report-viewer@sha256:<approved-digest>
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: /srv/reports/input
        target: /data/input
        read_only: true
      - type: volume
        source: report-output
        target: /data/output
    tmpfs:
      - /tmp

volumes:
  report-output: {}
```

This is a **configuration template**: the placeholder digest cannot run; the application must support a read-only rootfs and have proper permissions for `report-output`. Named volumes may need ownership initialized for UID 10001 depending on runtime/driver. To protect durable outputs, dedicated backups/ACLs/retention are required, not merely using a volume instead of a bind mount.

### 7.3. When Is a Read-Write Mount Mandatory?

Some workloads such as local file watchers, backup agents, media processors, or build jobs need to write persistent data. In such cases:

- Mount only a **narrow directory** dedicated to the workload, not a parent directory containing multiple projects.
- Never attach runtime sockets or host root alongside the workload.
- Run with a dedicated UID/GID, appropriate ACLs/modes, and restrict file types/actions at the application level.
- Apply quotas/resource limits, retention, snapshots, and change auditing.
- Consider APIs/CSI/network storage instead of direct `hostPath` when options exist.
- Accept read-write only after review and with an accountable owner.

## 8. Kubernetes `hostPath`: The Boundary Between Pod and Node

### 8.1. What Is `hostPath`?

Kubernetes `hostPath` mounts a file or directory **from the node where the Pod runs** into a container. It is similar to a bind mount in filesystem impact, with several specifics:

- The file path belongs to the **node executing the Pod**, not the machine running `kubectl`.
- A Pod scheduled onto another node may see **different data** or a missing path.
- Kubelet/storage/runtime manage the mount; permissions still depend on the host filesystem and security context.
- If a Pod has write permissions to `hostPath`, node contents can be altered beyond the Pod's lifetime.
- Any container mounting the same `hostPath` with matching permissions can read/write host data, including sidecars or init containers.

### 8.2. Risky Manifest

```yaml
# RISK ILLUSTRATION - do not deploy.
apiVersion: v1
kind: Pod
metadata:
  name: risky-pod
spec:
  containers:
    - name: app
      image: example.invalid/myapp:demo
      volumeMounts:
        - name: host-data
          mountPath: /data
  volumes:
    - name: host-data
      hostPath:
        path: /srv/shared
        type: Directory
```

Because `volumeMounts.readOnly` is omitted, the mount can be **read-write by default**, if other permissions allow. `hostPath.type: Directory` only requires the source to be an existing directory; it **is not a read-only policy**.

### 8.3. Read-Only Variant for Understanding Configuration

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-reference
  namespace: lab-only
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.23
      command: ["/bin/sh", "-c", "cat /host-data/sample.txt; exec sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /host-data
          readOnly: true
  volumes:
    - name: data
      hostPath:
        path: /tmp/owned-hostpath-lab
        type: Directory
```

This example is **only for a prepared lab node/namespace**, not for production. `readOnly: true` restricts writes **through this mount**; it does not prevent the host or another Pod from altering the contents. For real applications, **replace `hostPath` with ConfigMap, Secret, `emptyDir`, or PVC/CSI** as appropriate.

### 8.4. Values of `hostPath.type`

| Type | Core Meaning | Security Note |
|---|---|---|
| `Directory` | Source must be an existing directory | Does not grant write rights or protect against sensitive paths |
| `DirectoryOrCreate` | Creates directory on node if it does not exist | Can generate state on the host; inspect initial owner/mode |
| `File` | Source must be an existing file | A sensitive config/secret file is still dangerous |
| `FileOrCreate` | Creates file on node if it does not exist | Does not create parent directories; must verify path |
| `Socket` | Source is a Unix domain socket | Can expose dangerous host/runtime APIs |
| `CharDevice` / `BlockDevice` | Source is a host device | Increases device exposure; needs appropriate privileges/policies |
| `Unset` | Does not verify type against a declared form | Harder to guarantee path meets expectations |

With `DirectoryOrCreate` or `FileOrCreate`, host data can be created unintentionally. In real environments, evaluate **who is allowed to create Pods with `hostPath`**, who controls the path, and whether policies block symlinks/`subPath`/sensitive host filesystem paths.

### 8.5. `fsGroup` Does Not Automatically Fix Every `hostPath`

Kubernetes `fsGroup` works on certain volume types/drivers, but **you should not assume `hostPath` automatically changes owner/permissions like a CSI-backed PVC**. A `hostPath` owned by `root:root` mode `0700` will typically still not be writable by UID 10001 without appropriate permissions.

Do not use a root init container with `chown -R` across a `hostPath` as a default workaround. Doing so can alter host permissions out of scope and create additional attack surface. If a workload strictly must write to `hostPath`, prepare a narrow directory on the node through a controlled process with ACLs/UID mapping/backups and rollback.

## 9. Why Can a Pod with `hostPath` Be Dangerous Even If Not Privileged?

### 9.1. File Permissions and Node Privileges Differ

A non-privileged Pod with a non-zero UID can still modify a host directory if ownership/GID/ACL/mode allow. Conversely, inability to edit one specific file does not prove the entire `hostPath` is safe: other files in the same directory may have looser permissions, and configurations can differ between nodes.

### 9.2. Dangerous Combinations

- `hostPath` pointing to a runtime socket, even when mounted read-only.
- `hostPath` containing configuration files auto-loaded by a host daemon or node agent.
- Read-write `hostPath` pointing to a log directory capable of deleting/overwriting trails.
- `hostNetwork` + `hostPath` + `privileged` combined can strip multiple isolation layers.
- A log agent sidecar running as UID 0, mounting the same data read-write even though the main app is non-root.
- An init container using broad privileges to `chown -R` or alter configs before the app starts.
- `mountPropagation: Bidirectional` in a privileged agent without tight controls.
- `subPath` or paths generated from untrusted input when admission only performs string prefix checks.

Do not use `hostPath` as a mechanism for delivering secrets, broad Docker daemon access, or modifying node configuration for business applications.

### 9.3. Read-Only Does Not Solve Data-Read Risks

A read-only mount still permits reading **every file the process is authorized to read** within the path scope. If the path contains private keys, personal data, logs with tokens, or sensitive configs, read-only does not ensure confidentiality. **Avoid mounting sensitive data**, choose minimal paths, and enforce UID/GID/ACLs.

## 10. Kubernetes Policies Preventing Unnecessary `hostPath`

### 10.1. Pod Security Standards

At the **Baseline** and **Restricted** levels of Pod Security Standards, `hostPath` volumes are disallowed under their defined volume controls. System workloads needing `hostPath` can belong to dedicated namespaces/exception mechanisms; do not grant broad exceptions to all applications.

Note: Pod Security Admission operates via namespace configuration/labels and **enforce/audit/warn** modes. If a cluster only enables `warn` or `audit`, violating manifests can still be created. Verify the policy is in **enforce** mode where mounts must be blocked.

### 10.2. Policy-as-Code with Minimum Requirements

```yaml
# PSEUDOCODE POLICY - NOT an executable Kyverno/Gatekeeper manifest.
hostFilesystemPolicy:
  default:
    allowHostPath: false
  exceptions:
    - namespace: system-agents
      serviceAccount: approved-node-collector
      allowedPaths:
        - exact: /var/log/approved-app
          readOnly: true
      require:
        - reviewedWorkloadIdentity
        - dedicatedNodePool
        - noPrivilegedUnlessExplicitlyApproved
  deny:
    - containerRuntimeSockets
    - hostRootFilesystemMount
    - unreviewedMountPropagation
  audit:
    - podUid
    - node
    - path
    - volumeMountReadOnly
    - actor
```

This is a **policy concept**, ineffective if pasted into Kubernetes. When implementing with Kyverno, Gatekeeper, CEL, or another engine, use supported schemas, unit/integration tests, handle workload/controller types, and manage exceptions. Check exact/realpath/symlink paths and mount types under real conditions rather than using overly broad prefix regexes like `/var/log.*` without evaluating subpaths.

### 10.3. Inspecting Multiple Containers and Templates

A Pod has `containers`, `initContainers`, and `ephemeralContainers`; each container has its own `volumeMounts`, where `readOnly` can differ. In a Deployment/CronJob, the PodSpec block sits inside a template; check both the **template that will create new Pods** and currently running Pods.

**Example:** the same `hostPath` volume is mounted `readOnly: true` into the app yet mounted read-write into a sidecar. Concluding "the Pod only reads the host" is **wrong**. Policies must inspect every mount path of every container and specify which containers are allowed to use `hostPath`.

## 11. Inspecting Mounts at Runtime Instead of Just Trusting Manifests

### 11.1. Evidence Layers to Cross-Check

| Level | Source | Answers the Question |
|---|---|---|
| **Image config** | `docker image inspect`, Dockerfile | What user/rootfs does the image declare? |
| **Container spec** | `docker inspect`, Compose config | How are host source, container destination, and `RW` configured? |
| **Kubernetes PodSpec** | `volumes.hostPath` and each `volumeMounts` | Is a host path mounted? Which container is read-write? |
| **Actual mount table** | `/proc/self/mountinfo`, `findmnt`, runtime mount inspection | Which mounts and flags is the kernel actually presenting? |
| **File permissions** | `stat`, ACLs, and SELinux labels | Can the process UID/GID operate on the path? |
| **Safe functional probe** | Test in a dedicated controlled directory | Do writes actually alter host files? |
| **Audit/telemetry** | Host file integrity/audit logs, container events, CI/runbooks | Who, from which container/node, modified what and when? |

Do not just look at `readOnlyRootFilesystem: true` and conclude a host path is safe. Inspect the **mount flags of the `hostPath` itself** and **each process's** permissions.

### 11.2. Docker: Inspecting Effective Configuration

For an already-created container named `secure-bind-lab`:

```bash
docker inspect secure-bind-lab \
  --format '{{range .Mounts}}{{.Type}} {{.Source}} => {{.Destination}} RW={{.RW}}{{println}}{{end}}'

docker inspect secure-bind-lab \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
```

An output of `RW=true` indicates the mount is configured read-write; it does not prove the application's UID has write permissions. `RW=false` only proves the bind mount scope is configured read-only by the runtime.

When debug access is authorized inside a lab container:

```bash
id
grep -E '^(Uid|Gid|Groups|CapEff|NoNewPrivs):' /proc/self/status
cat /proc/self/mountinfo
stat -c '%a %u:%g %n' /data
```

**Note:** `/proc/self/mountinfo` has many lines and is a snapshot of the reading process's mount namespace. Use `findmnt -T /data` in environments with util-linux for a summary; not every distroless image includes this tool. When evaluating an app process different from the debug shell, inspect its exact PID/mount namespace.

### 11.3. Kubernetes: Inspecting a Running Pod

```bash
ns="payments"
pod="api-abc123"

kubectl -n "$ns" get pod "$pod" -o json \
  | jq '{
      node: .spec.nodeName,
      podSecurityContext: .spec.securityContext,
      hostVolumes: [(.spec.volumes // [])[]
        | select(.hostPath != null)
        | {name, hostPath}],
      containerMounts: [(.spec.containers // [])[]
        | {name, securityContext, volumeMounts}],
      initContainerMounts: [(.spec.initContainers // [])[]
        | {name, securityContext, volumeMounts}]
    }'
```

Replace namespace and pod with real values you are permitted to access. The command **only reads** the API object. If the Pod sits on another node, the `hostPath` path belongs to **that node**, not the operator's workstation.

To investigate accurately, also inspect `ephemeralContainers` if present, as well as the controller templates creating new Pods. The API PodSpec describes desired state; the process/runtime mount table provides enforcement evidence.

### 11.4. Scoped Write Testing

A safe test must:

1. Use a **dedicated, cleanable** path containing no secrets or production files.
2. Create a sample file before mounting and record its checksum/owner/mode.
3. Run the container under the chosen UID/GID.
4. Attempt to modify only the **lab file**, checking changes from the host.
5. Retry via a read-only mount and require the operation to be denied.
6. Check whether another mount path grants write access to the same source.
7. Record results and clean up only resources created by the lab.

**Do not test `touch`/`rm`/`chmod` against `/etc`, `/var/lib/kubelet`, runtime sockets, backup directories, or real user data.**

## 12. Practice A — Docker Bind Mounts Can Immediately Modify Host Files

**Objective:** directly observe the difference between an image filesystem and a bind source on the host. The lab uses only a temporary directory and a dummy file created by the learner; no production mounts are used.

**Prerequisites:** lab machine with Docker CLI/Engine, Bash, and Alpine image pullable. On native Linux without complex userns mappings, tests using host UID/GID usually give clear results. Docker Desktop/rootless may differ; if so, note the differences instead of loosening host-wide permissions.

### 12.1. Create the Source on the Host

```bash
set -euo pipefail
umask 077

lab_dir="$(mktemp -d)"
printf 'ORIGINAL_HOST_CONTENT\n' > "$lab_dir/report.txt"

printf 'Source: %s\n' "$lab_dir"
stat -c '%a %u:%g %n' "$lab_dir" "$lab_dir/report.txt"
sha256sum "$lab_dir/report.txt"
```

Expected: the temporary directory has restricted permissions and `report.txt` contains the sample content. Commands require no `sudo` or system data changes.

### 12.2. Mount Read-Write and Modify the File from the Container

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,src=$lab_dir,dst=/data" \
  alpine:3.23 \
  sh -c 'id; printf "CHANGED_BY_CONTAINER\n" > /data/report.txt'

cat "$lab_dir/report.txt"
sha256sum "$lab_dir/report.txt"
```

**Expected on a compatible Linux environment:** the host file displays `CHANGED_BY_CONTAINER` and a different checksum from the start. No image rebuild/push occurred. The process is non-root yet still modifies the file because the source UID/GID matches and the mount is read-write.

If the command fails with `Permission denied`, inspect UID mapping, share permissions, SELinux, rootless settings, and path; do not use `chmod 777` or `--privileged` to force the lab to PASS.

### 12.3. Read-Only Root Filesystem **Does Not** Make a Bind Mount Read-Only

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --mount "type=bind,src=$lab_dir,dst=/data" \
  alpine:3.23 \
  sh -c 'printf "WRITTEN_WITH_READONLY_ROOTFS\n" > /data/report.txt'

cat "$lab_dir/report.txt"
```

Expected: the host file changes again, even though the container has `--read-only`. Reason: the image's root filesystem is read-only, while `/data` is a **separate read-write bind mount**. This is a design flaw to catch in security reviews.

### 12.4. Switch the Mount to Read-Only and Attempt a Write

```bash
if docker run --rm \
     --user "$(id -u):$(id -g)" \
     --cap-drop=ALL \
     --security-opt no-new-privileges \
     --read-only \
     --mount "type=bind,src=$lab_dir,dst=/data,readonly" \
     alpine:3.23 \
     sh -c 'printf "SHOULD_NOT_WRITE\n" > /data/report.txt'; then
  echo "FAIL: a read-only bind mount accepted a write"
else
  echo "PASS: write denied by the read-only bind mount"
fi

cat "$lab_dir/report.txt"
```

**Expected result:** PASS and the host file contents remain `WRITTEN_WITH_READONLY_ROOTFS` from Step 12.3. If results differ, examine error logs and Docker config; do not check only the exit code while ignoring contents.

Reading data remains permitted if mode/ACLs allow. A read-only mount does not hide sensitive data; it only restricts writes through that mount path.

### 12.5. Clean Up Lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
test -f "$lab_dir/report.txt"
rm -r -- "$lab_dir"
```

Delete only the directory created by `mktemp -d`. Do not run `docker system prune` and do not use real data. The lab uses `--rm`, so each run's container is removed by Docker upon completion.

### 12.6. PASS Criteria

| Check | PASS When | Conclusion |
|---|---|---|
| Isolated source path | `mktemp -d` created a narrow path, no real files | Lab does not affect production |
| RW mount | Container modifies sample file; host sees new content | Capable of modifying host |
| UID/GID | `id` reflects used identity and matching permissions | Non-root does not mean read-only |
| Read-only rootfs | Still writes to RW bind | `--read-only` does not protect separate bind mounts |
| Read-only bind | Write denied, host file unchanged | Mount restricted writes through that path |
| Cleanup | Lab directory removed | No leftover test data |

## 13. Practice B — Inspecting Docker Config and Permissions Without Altering Real Data

**Objective:** inspect mount metadata before allowing a workload to start. Do not mount sockets, system directories, or sensitive data.

### 13.1. Create a Read-Only Container for Inspection

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
printf 'LAB_INPUT_ONLY\n' > "$lab_dir/input.txt"

docker create \
  --name secure-bind-lab \
  --user "$(id -u):$(id -g)" \
  --read-only \
  --mount "type=bind,src=$lab_dir,dst=/data,readonly" \
  alpine:3.23 \
  sleep 30

docker inspect secure-bind-lab \
  --format '{{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}} RW={{.RW}}{{println}}{{end}}'

docker inspect secure-bind-lab \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
```

Expected: mount type `bind`, destination `/data`, `RW=false`, readonly rootfs. Because `docker create` is used, the container **has not started**; this is a configuration check. The container name must not already be used by another workload; if it is, stop and rename the lab rather than running `docker rm -f` on someone else's container.

### 13.2. Distinguishing `RW=false` from Full Security Safety

Even when `RW=false`:

- Sensitive data can still be read.
- Host files can be modified by others while the container runs.
- Another container can mount the same source as RW.
- Sockets/devices mounted read-only can still create dangerous API access paths.
- The image root filesystem can contain secrets/build artifacts or unwanted capabilities.

Thus an admission check checking only `RW=false` is **insufficient**; you must evaluate **source path, source type, principal, identity, and intended use**.

### 13.3. Clean Up Lab

```bash
docker rm secure-bind-lab
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Do not remove a container of the same name unless certain it is the lab container you created.

## 14. Practice C — `hostPath` on a Dedicated Kubernetes Cluster

**Objective:** prove that writes through `hostPath` can persist on the node after a container is replaced, and that another container mounting the same source with `readOnly: true` cannot write through that mount.

**Mandatory safety:** use only a **single-node kind cluster dedicated to learning** or an isolated lab cluster with a node path approved by the administrator. Do not run on shared production/staging. This lab requires permission to create `hostPath`; many clusters enforcing Pod Security Baseline/Restricted will **reject it by design**. Do not disable policies on shared clusters to force the exercise to PASS.

### 14.1. Prepare the Path on the Lab kind Node

Assume the kind node container is named `kind-control-plane` (actual name depends on configuration; verify first). Running the commands below **affects the kind node container's filesystem**, not automatically the admin machine running `kubectl`.

```bash
kubectl get nodes -o wide

# Run only when kind-control-plane is a node of a lab cluster you own.
docker exec kind-control-plane sh -c '
  mkdir -p /tmp/secure-bind-hostpath-lab
  chown 10001:10001 /tmp/secure-bind-hostpath-lab
  chmod 0700 /tmp/secure-bind-hostpath-lab
'

kubectl create namespace secure-bind-lab
```

Dedicated directory solely for the lab. Run `chown` on the **exact** `/tmp/secure-bind-hostpath-lab` inside the kind node you own; do not alter host paths of other clusters. If an existing kind instance uses a different node name or enforces admission rejecting `hostPath`, adjust the **lab** environment rather than relaxing production policy.

### 14.2. Writer Pod: Bounded Read-Write `hostPath`

Save to `hostpath-writer.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostpath-writer
  namespace: secure-bind-lab
spec:
  nodeName: kind-control-plane
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: alpine:3.23
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'WRITTEN_BY_LAB_POD\n' > /host/demo.txt
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: lab-host-directory
          mountPath: /host
          readOnly: false  # Only for use in a dedicated lab kind cluster
  volumes:
    - name: lab-host-directory
      hostPath:
        path: /tmp/secure-bind-hostpath-lab
        type: Directory
```

The manifest uses non-root and read-only rootfs, yet **`hostPath` is RW**. That alone allows the host node to be modified, without a privileged Pod. If the kind cluster enforces a policy against `hostPath`, the Pod being rejected is a **PASS** protection signal from the policy, not a reason to turn off security.

### 14.3. Apply and Inspect the File on the Node

```bash
kubectl apply --dry-run=client -f hostpath-writer.yaml
kubectl apply -f hostpath-writer.yaml
kubectl -n secure-bind-lab wait \
  --for=condition=Ready pod/hostpath-writer --timeout=120s

kubectl -n secure-bind-lab logs hostpath-writer -c writer

docker exec kind-control-plane \
  sh -c 'cat /tmp/secure-bind-hostpath-lab/demo.txt'
```

Expected: the kind node displays `WRITTEN_BY_LAB_POD`. The file resides in the kind node's filesystem and **does not depend** on the image digest. After deleting the Pod following observation, the file can remain unless cleaned up explicitly.

If the Pod does not run, inspect Kubernetes events, security policies, and path ownership. Do not fix with `privileged: true` or mounting the node's entire rootfs.

### 14.4. Reader Pod: Same Path Mounted Read-Only

Save to `hostpath-reader.yaml` after the writer has created the file:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostpath-reader
  namespace: secure-bind-lab
spec:
  nodeName: kind-control-plane
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: alpine:3.23
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          cat /host/demo.txt
          if touch /host/should-not-exist.txt; then
            echo 'FAIL: read-only hostPath allowed write'
          else
            echo 'PASS: write denied on read-only hostPath'
          fi
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: lab-host-directory
          mountPath: /host
          readOnly: true
  volumes:
    - name: lab-host-directory
      hostPath:
        path: /tmp/secure-bind-hostpath-lab
        type: Directory
```

```bash
kubectl apply -f hostpath-reader.yaml
kubectl -n secure-bind-lab wait \
  --for=condition=Ready pod/hostpath-reader --timeout=120s
kubectl -n secure-bind-lab logs hostpath-reader -c reader

docker exec kind-control-plane sh -c '
  test ! -e /tmp/secure-bind-hostpath-lab/should-not-exist.txt
  echo "PASS: node file was not created"
'
```

Expected: `PASS: write denied`. If `hostpath-reader` is rejected by Pod Security Admission, record the deny result and audit reason; do not weaken policies just to run the test.

### 14.5. Clean Up Pods and Confirm Host File Persists Independently

```bash
kubectl -n secure-bind-lab delete pod \
  hostpath-writer hostpath-reader --ignore-not-found

# Observe: the file written by the Pod still exists on the kind node.
docker exec kind-control-plane sh -c '
  cat /tmp/secure-bind-hostpath-lab/demo.txt
'
```

After verifying, clean up **only the lab directory on the kind node you created**:

```bash
docker exec kind-control-plane sh -c '
  rm -f /tmp/secure-bind-hostpath-lab/demo.txt
  rm -f /tmp/secure-bind-hostpath-lab/should-not-exist.txt
  rmdir /tmp/secure-bind-hostpath-lab
'

# Delete namespace only if no resources from others exist.
# kubectl delete namespace secure-bind-lab
```

Do not run recursive delete commands on node paths outside the lab. If the directory contains other files created by someone else, `rmdir` should fail so you investigate ownership instead of deleting indiscriminately.

### 14.6. Lab C Acceptance Matrix

| Expectation | Evidence |
|---|---|
| Pods run non-root and read-only rootfs | Pod spec, logs, or process status |
| Writer mounts RW into dedicated kind node path | `volumeMounts.readOnly: false`, events/runtime |
| Writer creates file on host node | `docker exec kind-control-plane cat ...` |
| Reader RO mount cannot write | Logs and absence of new test file |
| Deleting Pods does not delete node file | File remains before cleanup |
| Impact stays within lab | Exact kind node, namespace, and dedicated directory |
| Cluster policy rejects `hostPath` | Record protection result, do not alter production policy |

## 15. Practice D — Auditing `hostPath` on a Cluster with Read-Only Commands

**Objective:** list Pods currently using `hostPath`, distinguishing which containers have read-write mounts. The exercise uses only read-only Kubernetes API permissions and requires no node filesystem access.

### 15.1. Inventory `hostPath` Volumes

```bash
kubectl get pods -A -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | select(.hostPath != null)
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $p.spec.nodeName,
      .name,
      .hostPath.path,
      (.hostPath.type // "Unset")
    ]
  | @tsv
'
```

This is an inventory of **existing** Pods. It does not cover Deployment/DaemonSet/CronJob templates that have not created Pods yet, GitOps manifests, or static Pods outside the API scope you are permitted to view. Do not assume "seeing no `hostPath`" means the entire cluster has no dangerous configurations.

### 15.2. Inventory Per-Container Mounts of the Same Volume

```bash
kubectl get pods -A -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | select(.hostPath != null) as $v
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
      + ($p.spec.ephemeralContainers // [])
    )[]
  | . as $c
  | ($c.volumeMounts // [])[]
  | select(.name == $v.name)
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $c.name,
      $v.hostPath.path,
      .mountPath,
      (.readOnly // false)
    ]
  | @tsv
'
```

The last column is **`readOnly` at the container mount**, not the sole property of a `hostPath` volume. Whenever `false` appears, review: are writes truly needed, who approved them, what can the UID/GID write, and can a lower-privilege volume/collector be used?

If Kubernetes RBAC does not permit cluster-wide reading, collect within permitted namespaces; do not request admin privileges just to run the lab. Output may contain sensitive host paths and must be protected as internal configuration information.

### 15.3. Review Criteria

- Is `/` or a parent directory encompassing many system files mounted?
- Are runtime sockets or Kubernetes/containerd/Docker sockets mounted?
- Do paths belong to secrets, backups, logs, kubelet config, or SSH keys?
- Does another container mount RW while the main app mounts RO?
- Is `hostPath.type` set to `DirectoryOrCreate` or `FileOrCreate`, creating new state on the node?
- Is `mountPropagation` set to anything other than the safe default?
- Is the `hostPath` constrained to specific nodes/pools, service accounts, and narrow lifecycles?
- Is there a corresponding reviewed policy exception with an owner and expiry?
- Do any containers run as UID 0, privileged, or with expanded capabilities?
- Are file integrity and host change auditing operational?

## 16. Incident Handling When a Container Is Suspected of Modifying Host Data

### 16.1. Signs Requiring Investigation

- Host files have altered hashes, owner/mode, mtime, or contents outside change windows.
- Host services restart, report corrupted configs, or miss files after a Pod rollout.
- CI pipelines read altered source/workspaces, or artifacts do not match provenance.
- Unusual spikes in new/deleted files in shared directories.
- Pods/containers have new `hostPath` mounts added or `readOnly: true` changed to `false`.
- Security agents or audit logs go missing, or log files are deleted or have changed permissions.

These signs do not automatically prove an attack. They could be app bugs or legitimate maintenance; correlate timestamps, source containers, user IDs, audits, and file evidence.

### 16.2. Role-Based Runbook

| Phase | Actions | Completion Criteria |
|---|---|---|
| **Triage** | Identify Pod UID, container ID, image digest, node, mount path, actor, timestamp | Incident record and asset list |
| **Containment** | Stop risky write tasks, lock affected jobs/deployments, restrict policies/credentials | No remaining unauthorized write paths |
| **Evidence** | Preserve Kubernetes audits, container logs, host audits, file metadata/hashes, snapshots | Timestamps, checksums, and evidence access control |
| **Impact analysis** | Inspect modified data, other host apps, backups, CI, and secrets | Affected scope and suspected time window |
| **Eradication** | Fix Pod/Compose, remove redundant mounts, reduce privileges, patch app bug | Policy-as-code/tests proving block |
| **Recovery** | Restore files from clean backups or regenerate, verify owner/mode/ACLs | File integrity, app functioning |
| **Follow-up** | Monitor similar changes, review exceptions, postmortem | Owner, deadline, lessons, and tests |

### 16.3. Important Considerations When Preserving Evidence

- Avoid running `docker rm -f`, garbage collection, `chmod -R`, or deleting directories before determining what must be kept.
- Capture filesystem snapshots or evidence backups per procedure, preserving checksums and restricted access.
- Collect Pod/container IDs, image digests, nodes, `volumeSource`, mount flags, process UID/GID, timeline, and CI releases.
- Do not copy private keys, Secrets, tokens, or sensitive files verbatim into ordinary tickets/logs.
- Verify backup cleanliness before restoring; backups taken after the modification timestamp may already contain malicious data.

### 16.4. Restoring the Image **Does Not** Restore the Host

If the host source was altered, merely redeploying a clean image is insufficient. You must:

1. Identify affected files and the latest known-good state.
2. Compare checksums, metadata, configuration, and execution permissions of host files.
3. Choose clean backups/snapshots based on risk, considering files currently in use by other apps.
4. Restore systematically and test dependent services.
5. Verify mount paths/RBAC/admission have locked dangerous permissions before restarting workloads.
6. Monitor host file integrity to detect ongoing modifications.

## 17. Analysis Case Study — Log Collector and Host Socket

**Context:** A DaemonSet `node-log-agent` needs to read a log directory on the node, so it configures `hostPath` to `/var/log`. In the same Pod, the team also mounts a runtime socket to "look up container metadata". The log agent runs as UID 0, and `/var/log` is mounted RW to fix permissions when errors occur. An image update is validly signed, yet the code contains an unintended file read/write bug.

### 17.1. Questions

1. Why does a signed image not eliminate the risk of modifying host files?
2. Does `readOnlyRootFilesystem: true` protect the RW `/var/log` `hostPath`?
3. Does switching the runtime socket to `readOnly: true` make the daemon API read-only?
4. If the collector only needs to read logs, which settings should change first?
5. When host logging breaks after a rollout, what needs to be verified on the node?
6. If a system agent genuinely needs `hostPath`, how should the organization govern the exception?

### 17.2. Analysis Hints

- **(1)** Signatures attest to image origin/integrity per policy, not runtime actions permitted via `hostPath`.
- **(2)** No. You must declare `volumeMounts.readOnly: true` on the exact container and verify the actual mount.
- **(3)** No. A read-only filesystem mount on a Unix socket does not guarantee mutating daemon APIs are rejected.
- **(4)** Mount only the minimal log path as RO, avoid UID 0 if unnecessary, and use a narrowly privileged logging agent/API instead of the daemon socket.
- **(5)** Check file integrity, mtime/owner/mode, Pod/node, mount flags, and audit; distinguish unauthorized deletion/modification from legitimate rotation.
- **(6)** Exceptions need an owner, service account, exact path, node scope, mode, review/expiry, audit, and negative tests.

## 18. Pre-Release Checklist for Workloads with Mounts

- [ ] Clearly identify data sources: image layers, Docker bind mount, named volume, `emptyDir`, PVC/CSI, or Kubernetes `hostPath`.
- [ ] Every bind source/`hostPath` has a business purpose, owner, scope, and trusted source.
- [ ] Do not mount host root, runtime sockets, secrets, kubelet directories, admin configs, backups, or SSH keys into regular apps.
- [ ] If the app only reads, set `readonly`/`:ro` or `volumeMounts.readOnly: true`.
- [ ] Confirm `readOnlyRootFilesystem` is not confused with volume read-only mode.
- [ ] Separate outputs into dedicated volumes/directories with narrow owner/group/ACLs.
- [ ] Record UID/GID, supplementary groups, capabilities, userns/rootless mappings, and SELinux/AppArmor.
- [ ] Do not use `chmod -R 777` or indiscriminate `chown -R` on host data.
- [ ] In Docker, verify the source path already exists with the proper type; account for `-v` vs. `--mount`.
- [ ] Do not use `:z`/`:Z` or relabel host filesystems without assessment.
- [ ] In Kubernetes, restrict `hostPath` via Pod Security Admission and an appropriate policy engine.
- [ ] Production namespace admission is in **enforce** mode where blocking is required; not just `warn/audit`.
- [ ] Forbid privileged mode, host namespaces, and broad `mountPropagation` except for approved exceptions.
- [ ] Evaluate `volumeMounts.readOnly` on every container, init container, and ephemeral container.
- [ ] Inspect Deployment/DaemonSet/StatefulSet/Job/CronJob templates as well as running Pods.
- [ ] Watch out for `subPath`, symlinks, path prefixes, and differing nodes.
- [ ] Maintain backups/snapshots, file integrity monitoring, and audit retention.
- [ ] Run positive/negative tests on lab directories; never test writes on production data.
- [ ] Verify owner/mode/mount flags and process identity **at runtime**.
- [ ] Record results, owner, review date, and response/restore procedures.

## 19. Common Misconceptions and Corrections

**"Containers have their own filesystem so they cannot modify the host."** False when using writable bind mounts/`hostPath`; namespaces do not isolate mounted data.

**"Dockerfile `USER` non-root is enough."** No. Numeric UID/GID can match the host owner or belong to a writable group; actual permissions must be checked.

**"`readOnlyRootFilesystem` protects every volume."** No. Volumes/bind mounts have their own `readOnly` settings.

**"Mounting the Docker daemon socket `:ro` is safe."** False. Connections to the Unix socket can still invoke API commands that alter the host/containers.

**"Read-only `hostPath` carries no risk."** It can still expose sensitive data, and the host/other Pods can still alter the source; do not mount what is unnecessary.

**"Deleting a Pod removes every file it created."** Not for `hostPath`/bind mounts or persistent volumes; host files can remain.

**"`fsGroup` automatically chowns every `hostPath`."** There is no such guarantee; behavior depends on volume type/driver and policy.

**"Kubernetes RBAC protects files on the node."** RBAC governs the Kubernetes API; Unix/`hostPath` access depends on host filesystems, Pod config, and admission.

**"Mounting a single file is always safer than mounting a directory."** Scope may be smaller, yet if that file is a critical secret/config/socket it remains highly dangerous.

**"Because we have backups, an RW Pod is fine."** Backups can be dirty, miss RPO/RTO, or be deleted by the same permissions; prevention and isolation are still necessary.

**"Policy threw no errors so `hostPath` must be blocked."** Check enforce mode, namespace scope, exceptions, and test a rejected manifest in a lab cluster.

## 20. Self-Check Questions and Answers

1. How does a bind mount differ from a container writable layer?
2. What does Docker `--mount type=bind` without `readonly` mean?
3. If a mount is RW but the app's UID lacks file permissions, is it guaranteed to write?
4. Why does `--read-only` not block writes into an RW bind mount?
5. Why do host files remain after a container is deleted?
6. How can `-v` and `--mount type=bind` differ when the source does not exist?
7. How does rootless/userns remapping affect UID/GID assumptions?
8. What is dangerous about mounting a runtime socket, even RO?
9. Does `hostPath` reference the filesystem of the `kubectl` machine or the Pod's node?
10. Why is checking one app container insufficient for a Pod with sidecars?
11. How do Pod Security Baseline/Restricted handle `hostPath`?
12. Why does `hostPath.type: DirectoryOrCreate` require review?
13. Can a validly signed image modify host files?
14. What negative test proves a mount is read-only?
15. If a container is suspected of modifying host files, why are backup integrity and timelines needed?
16. Why is `fsGroup` not a universal fix for every `hostPath`?
17. When should `hostPath` be replaced by `emptyDir` or PVC/CSI?
18. Why does RO mode not prevent leaking secret contents?
19. What is the difference between manifest policy and the actual mount table?
20. What governance fields should a `hostPath` policy exception include?

**Suggested Answers:** (1) Bind points to a host source whose changes persist independently of the container; (2) usually RW, while actual write access depends on other checks; (3) no; (4) rootfs and bind mounts are separate mounts; (5) files live on the host; (6) `-v` can create the source dir while `--mount` fails by default; (7) host/container IDs may be mapped differently; (8) daemon API can still make changes; (9) the node running the Pod; (10) sidecars/init containers have their own securityContext and mount flags; (11) block `hostPath` in Baseline/Restricted per policy; (12) creates filesystem state on the node; (13) yes if mount and permissions allow; (14) writing to the exact lab path must fail and host file stays unchanged; (15) to determine scope/integrity and pick a clean restore point; (16) `hostPath`/drivers do not guarantee automatic ownership changes; (17) whenever direct node paths are not needed; (18) RO still allows reading; (19) manifest is intent whereas mount table is runtime state; (20) owner, path, service account, namespace, node, access mode, expiry, and audit.

## 21. References

Official links to verify semantics for the Docker/Kubernetes versions in use:

- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — `--mount`/`-v` syntax, source paths, read-only, bind propagation, and SELinux relabeling.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/) — Named volumes, lifecycle, and differences from bind mounts.
- [Docker — Run reference](https://docs.docker.com/reference/cli/docker/container/run/) — `--user`, `--read-only`, and hardening options.
- [Docker Compose — Volumes](https://docs.docker.com/reference/compose-file/services/#volumes) — Bind, read-only, and Compose long syntax.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/) — Rootless daemon/user namespace principles.
- [Kubernetes — Volumes / hostPath](https://kubernetes.io/docs/concepts/storage/volumes/#hostpath) — `hostPath` types and node filesystem risks.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted policies and `hostPath`.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — `enforce`/`audit`/`warn` modes.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, and filesystem permissions.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — Volume lifecycle, access modes, and CSI.
- [Linux man-pages — mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html) — Linux mounts and propagation.
- [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) — Path traversal and filesystem permissions.

**Key takeaway:** **Bind mounts and Kubernetes `hostPath` connect host data into containers.** When a mount is read-write and Linux permissions allow, an application can modify node/host data **without changing the image digest**. Good control requires **avoiding unnecessary `hostPath`, mounting minimal scope, setting read-only on appropriate volumes, managing UID/GID/ACLs, forbidding sensitive sockets, testing enforcement, and maintaining host file detection/recovery**. Never rely on image status, username, or `readOnlyRootFilesystem` as the sole proof of storage security.
