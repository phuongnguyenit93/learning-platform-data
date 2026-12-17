# Risks of Host Network, Host PID, and Host IPC

Within the **DEVSECOPS_CONTAINER_SECURITY** module, container security does not stop at building clean images, scanning for vulnerabilities, generating SBOMs, or protecting registries. Once an image is verified and deployed, **how containers/Pods are configured at runtime** determines which node resources their processes can observe and interact with. Even a low-vulnerability image can become a dangerous entry point if the runtime allows it to share namespaces with the host.

This lesson belongs to the **Runtime Configuration** chapter and focuses on three settings requiring careful scrutiny: **host network**, **host PID**, and **host IPC**. They are useful for specific infrastructure/monitoring tasks, yet remove isolation boundaries normal containers rely on. The goal is not merely memorizing dangerous flags, but understanding **why they are risky, when valid exceptions apply, how to audit them, and how to put guardrails in place across Docker and Kubernetes**.

## Learning Objectives

After this lesson, learners can:

1. Explain the roles of Linux network, PID, and IPC namespaces in container isolation.
2. Identify the host resources a container can observe/access when using `--network host`, `--pid host`, `--ipc host`, or the corresponding Kubernetes fields.
3. Distinguish **sharing a namespace** from **holding root/capability privileges**; avoid assuming host PID automatically allows manipulating every process.
4. Recognize risks involving loopback service exposure, port collisions, process metadata leaks, shared IPC, and dangerous interactions with `privileged`, `hostPath`, or Linux capabilities.
5. Apply Pod Security Admission, security contexts, RBAC, network policies, and exception review processes as controls.
6. Perform read-only Docker labs, test blocking insecure Pods via Kubernetes admission, and capture verification evidence.

## 1. From Containers to Namespaces: How Boundaries Are Created

A Linux container is a group of processes running on the **host kernel**; isolation relies on namespaces, cgroups, user identities, Linux capabilities, and security filters like seccomp/AppArmor/SELinux. Namespaces restrict a process's **visibility** into specific resource classes; cgroups cap or allocate resources; permissions/capabilities govern what processes are allowed to do.

Three namespaces covered in this lesson:

| Namespace | Default isolated state | When sharing the host namespace |
| --- | --- | --- |
| **Network** | Container gets separate interfaces, routing table, IPs/ports, and network stack per runtime/CNI config | Shares node network namespace: interfaces, IPs, routing, localhost, and port space |
| **PID** | Processes inside have a private PID namespace; typically only see processes within that namespace | Sees host PIDs/processes via `/proc` subject to actual permission/mount restrictions |
| **IPC** | System V IPC objects and POSIX message queues are isolated; shared memory also depends on mount namespaces | Shares the node's IPC namespace, increasing visibility or interaction with other processes' IPC objects |

In Kubernetes, containers **within the same Pod** share the **Pod's** network namespace and IPC namespace by default—not the node's. PID namespaces between containers in a Pod are normally separate unless `shareProcessNamespace: true` is enabled; that field lets containers within **the same Pod** see each other's processes, which differs from `hostPID: true` sharing the node's PID namespace.

```mermaid
flowchart TD
    H["Linux node / host kernel"] --> N["Host network namespace"]
    H --> P["Host PID namespace"]
    H --> I["Host IPC namespace"]
    H --> C["Default Pod / container"]
    C --> CN["Pod's isolated network namespace"]
    C --> CP["Container/Pod's isolated PID namespace"]
    C --> CI["Pod's isolated IPC namespace"]
    C -. "hostNetwork: true" .-> N
    C -. "hostPID: true" .-> P
    C -. "hostIPC: true" .-> I
```

**Important:** Joining a host namespace **does not automatically grant extra UIDs, Linux capabilities, file read permissions, `ptrace` rights, or host filesystem mounts**. An unprivileged process may see host resources while still being denied operations on them. Risk rises sharply when combined with other broad privileges, or when host services have weak authentication.

## 2. Docker and Kubernetes Configuration Map

| Purpose | Docker / Docker CLI | Kubernetes PodSpec | Standard principle |
| --- | --- | --- | --- |
| Use host network namespace | `docker run --network host ...` | `spec.hostNetwork: true` | Disabled for ordinary application workloads |
| Use host PID namespace | `docker run --pid host ...` | `spec.hostPID: true` | Disabled; consider only for approved node-monitoring agents |
| Use host IPC namespace | `docker run --ipc host ...` | `spec.hostIPC: true` | Disabled; use only for strict compatibility needs |
| Share processes within a Pod | No direct Pod equivalent; Docker supports joining another container's PID namespace | `spec.shareProcessNamespace: true` | Distinct from `hostPID`; use only when containers in the same Pod need it |

In Kubernetes Pods, all three fields (`hostNetwork`, `hostPID`, `hostIPC`) are booleans defaulting to `false` when omitted. They belong to the **Pod spec**, not `containers[].securityContext`. Checking only each container's `securityContext` while skipping `spec.host*` will miss these dangerous settings.

Standard Pod template:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-app
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  dnsPolicy: ClusterFirst
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/team/app@sha256:<verified-digest>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

`<verified-digest>` is a placeholder to replace with a real OCI digest before deployment. `runAsUser` must match the image's filesystem requirements. Other controls such as secret mounts, ServiceAccounts, resource limits, NetworkPolicy, and AppArmor/SELinux remain necessary per app; no single YAML field replaces comprehensive runtime security.

## 3. Host Network: Losing the Network Namespace Boundary

### 3.1 What Changes?

With Docker on Linux, `--network host` places the container in the Docker host's network namespace. It receives no separate bridge IP. When a process binds `0.0.0.0:8080` in this mode, it binds port 8080 directly on the host (if available and permitted). Port-publishing flags `-p` and `-P` have no meaning in host networking, and Docker may warn that they are ignored.

Example:

```bash
# Syntax reference; run only in an authorized lab environment.
docker run --rm --network host alpine:3.23 \
  sh -c 'echo "Network namespace:"; readlink /proc/self/ns/net; head -n 3 /proc/net/route'
```

In Kubernetes:

```yaml
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
```

For Linux Pods requiring host networking while still using cluster DNS, `dnsPolicy: ClusterFirstWithHostNet` is normally required. Leaving `ClusterFirst` can cause DNS resolution to fall back to the node's DNS settings. Picking the right DNS policy **does not eliminate the risk** of sharing the host network namespace. Windows environments differ in support for this DNS policy.

### 3.2 Practical Risks

1. **Reaching node `localhost` services.** Admin or monitoring services bound only to `127.0.0.1` on the node become reachable by a host-network container over shared loopback. Actual access still depends on ports, authentication, and firewalls.
2. **Exposing services on node interfaces.** An app accidentally listening on `0.0.0.0` appears directly on node addresses, bypassing intended `Service`/`Ingress` controls. Remote reachability still depends on host firewalls/cloud security rules.
3. **Port collisions and outages.** Two host-network Pods on the same node trying to bind the same port conflict, potentially disrupting other host services.
4. **Network policy discrepancies.** Many CNIs enforce Kubernetes `NetworkPolicy` on Pod-network traffic; support for governing host-network traffic varies by CNI and config. Never assume a default `NetworkPolicy` blocks all traffic from a host-network Pod.
5. **Weakened tenant segmentation.** Untrusted apps gain a more direct network path to internal node services or host-routed endpoints; risk climbs if paired with `CAP_NET_RAW`, `CAP_NET_ADMIN`, or `privileged`.

**Avoid overstating:** `hostNetwork: true` alone does not grant `CAP_NET_ADMIN`, packet sniffing, or routing-table edits without corresponding rights. Risk comes from losing isolation combined with the **actual permissions** held by the process.

### 3.3 Alternatives

- For normal HTTP/TCP services, use the default Pod network, `Service` (`ClusterIP`, `LoadBalancer`, `NodePort` where appropriate), and Ingress/Gateway.
- To expose one or a few ports on a node, consider `hostPort` only after assessing scheduling/port collisions and `NetworkPolicy`; it remains host-adjacent access and **is not exempt from review**.
- For network monitoring, prefer vetted agents or infrastructure-provided APIs/telemetry; if CNI daemons require host networking, isolate them to controlled namespaces/node groups.
- Protect node services with authentication, TLS, firewalls, and privilege limits; never treat "bound to localhost only" as a security boundary against host-network workloads.

## 4. Host PID: Seeing the Node's Process Space

### 4.1 What Changes?

Normally, a container has its own PID namespace where its entrypoint sees itself as PID 1. With `docker run --pid host ...` or Pod `hostPID: true`, the process joins the node's PID namespace and can inspect host processes via `ps` and `/proc`, subject to `/proc` mount settings, permissions, and kernel protections.

Read-only Docker example:

```bash
docker run --rm --pid host \
  --user 65534:65534 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only alpine:3.23 \
  sh -c 'echo "PID namespace:"; readlink /proc/self/ns/pid; echo "PID 1 command:"; head -n 1 /proc/1/comm'
```

`/proc/1/comm` typically displays the name of the Linux host/Docker VM's PID 1 process rather than the container's own entrypoint. On Docker Desktop, the Docker daemon's "host" is a **Linux VM**; do not equate its output with Windows/macOS host processes.

### 4.2 Risks by Privilege Level

| Condition | What can happen | Limits to understand |
| --- | --- | --- |
| Only `hostPID`, unprivileged user, minimal capabilities | Increased visibility of host PIDs, process names, and partial metadata | Kernel `/proc`, `hidepid`, UID permissions, Yama, and ptrace restrictions still limit info and actions |
| Matching UID/rights with a host process | Certain process details, command lines, or signal interactions may succeed | Depends on actual permissions and kernel/LSM policies |
| `hostPID` combined with `CAP_SYS_PTRACE` or `privileged` | Elevated risk of tracing, debugging/reading memory, or interfering with host processes | This combination must be strictly prevented; it is not an automatic effect of `hostPID` alone |
| `hostPID` combined with host filesystem mounts | Helps map process layouts and node resources during incidents | `hostPath`, mounts, and capabilities actually dictate host file modification |

Incident scenario: an app with `hostPID` and broad privileges is compromised; the attacker inspects process metadata to locate monitoring agents, kubelet, or internal services, then pivots using any additional permissions available. Never claim it "automatically kills every host process": sending signals or `ptrace` still must pass corresponding permission checks.

### 4.3 Alternatives

- Use application logging, metrics, tracing, and authorized observability platforms.
- For debugging processes **within the same Pod**, evaluate `shareProcessNamespace: true` or ephemeral containers under `kubectl debug`/RBAC workflows instead of exposing host PIDs to the whole Pod.
- For specialized node monitoring, use trusted DaemonSet agents with dedicated policies and minimal accounts; never grant `hostPID` to ordinary application services.
- Keep `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, seccomp `RuntimeDefault`, and non-root users even on approved exceptions.

## 5. Host IPC: Sharing Inter-Process Objects with the Node

### 5.1 What Does the IPC Namespace Isolate?

**IPC** (*Inter-Process Communication*) lets processes exchange data or synchronize. Linux IPC namespaces primarily isolate **System V IPC** (shared memory segments, semaphores, message queues) and **POSIX message queues**. POSIX shared memory is normally backed by files in `/dev/shm` and also depends on **mount namespaces**: enabling host IPC alone does not guarantee the container shares the host's `/dev/shm` mount across all runtimes.

With Docker:

```bash
# Inspect namespace and System V shared memory header without reading payloads.
docker run --rm --ipc host \
  --user 65534:65534 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only alpine:3.23 \
  sh -c 'echo "IPC namespace:"; readlink /proc/self/ns/ipc; echo "System V SHM header:"; head -n 2 /proc/sysvipc/shm'
```

In Kubernetes:

```yaml
spec:
  hostIPC: true
```

`hostIPC: true` places the Pod in the node's IPC namespace. It **does not automatically grant permission** to read every shared memory segment; reading/writing objects remains governed by owner UID/GID, mode, capabilities, and kernel checks. Still, metadata and misconfigured objects can be exposed, and IDs/names can collide with neighboring workloads.

### 5.2 Key Risks

- **Information leakage via IPC objects:** loosely permissioned segments/queues can be discovered or accessed by unintended processes in the same namespace.
- **Interference and contention:** permitted processes can alter System V semaphores/queues or shared objects, hanging or corrupting other services.
- **Resource exhaustion/DoS:** IPC resource limits and shared memory/queue creation can impact co-located apps sharing the namespace, depending on kernel limits/cgroups and permissions.
- **Confusion over `/dev/shm`:** many workloads wanting larger shared memory simply need a larger `tmpfs` inside the container/Pod; they **do not need** to join the host IPC namespace.

### 5.3 Alternatives for Shared Memory

In Docker, increasing POSIX shared memory inside a container typically only requires:

```bash
# Container keeps its own IPC namespace; does not use --ipc host.
docker run --rm --shm-size=256m alpine:3.23 \
  sh -c 'df -h /dev/shm'
```

In Kubernetes, mount a memory-backed `emptyDir` at `/dev/shm` to provide shared space across containers in **the same Pod**, with a `sizeLimit`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: shm-demo
spec:
  hostIPC: false
  volumes:
    - name: shared-memory
      emptyDir:
        medium: Memory
        sizeLimit: 256Mi
  containers:
    - name: worker
      image: busybox:1.36.1
      command: ["sh", "-c", "df -h /dev/shm; sleep 60"]
      volumeMounts:
        - name: shared-memory
          mountPath: /dev/shm
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
```

Memory-backed `emptyDir` consumes node RAM and counts toward Pod/container memory limits; configure memory requests/limits, `sizeLimit`, and monitor usage. Workloads using System V IPC across separate boundaries need an architectural redesign evaluating involved namespaces; `emptyDir` is not a general cross-Pod System V IPC sharing mechanism.

## 6. Three Risky Flags Combined with Other Privileges

`hostNetwork`, `hostPID`, and `hostIPC` are **isolation-reducing flags**, yet severity depends on remaining boundaries. Review the combined posture rather than each flag in isolation.

| Combination | Escalated risk | Control direction |
| --- | --- | --- |
| Host network + `NET_ADMIN`/`NET_RAW` | Can alter or sniff network resources beyond app needs | Drop unneeded capabilities; enforce network policies/node firewalls |
| Host PID + `SYS_PTRACE` | Increases ability to debug/read memory of other processes if permissions allow | Never grant `SYS_PTRACE`; use approved observability tools |
| Host IPC + `privileged` | Easier to bypass IPC permission checks and disrupt other workloads | Ban `privileged`; narrow agent scope |
| Any host namespace + sensitive `hostPath` | Combines namespace visibility with host files/sockets to widen compromise | Do not mount `/`, `/proc`, or container runtime sockets unnecessarily; audit volume rights |
| Host namespaces + root + `allowPrivilegeEscalation` | Widens exploitation and privilege-gain paths | Run non-root, `allowPrivilegeEscalation: false`, seccomp/AppArmor/SELinux |
| Host namespaces + missing NetworkPolicy/admission | Bypass segmentation goals and lack Pod creation gates | PSA/validating admission, RBAC, namespace and node restrictions |

Never treat `privileged: true`, `hostNetwork: true`, `hostPID: true`, and `hostIPC: true` as a universal "debugging switchboard." These combinations strip away most container isolation benefits, especially alongside mounts and capabilities.

## 7. Lab A — Comparing Namespaces in Docker (Read-Only)

**Environment:** a learner-managed Linux test VM with Docker Engine, shell, and `docker` permissions. Never run `--network host`/`--pid host`/`--ipc host` on production hosts or unapproved multi-tenant nodes. All commands strictly read namespaces and kernel tables—**no sending signals, opening listening sockets, modifying IPC, or changing host configs**.

Docker Desktop on Windows/macOS runs the Docker daemon inside a VM; host namespaces here belong to that daemon/VM environment, differing from native Linux Docker Engine.

If running Docker Engine **directly on the Linux VM you are using**, record the VM shell's namespace inodes as your baseline:

```bash
readlink /proc/self/ns/net
readlink /proc/self/ns/pid
readlink /proc/self/ns/ipc
```

IDs from containers joining the corresponding host namespace will match the Linux host under these conditions. If the Docker daemon runs remotely or inside Docker Desktop VM, the CLI machine's namespaces differ from the Docker host's; never compare results across two different kernels to claim misconfiguration.

### 7.1 Inspect Network Namespace

```bash
echo 'A. Normal container network'
docker run --rm \
  --cap-drop ALL --security-opt no-new-privileges \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/net; head -n 3 /proc/net/route'

echo 'B. Host network (read-only)'
docker run --rm --network host \
  --cap-drop ALL --security-opt no-new-privileges \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/net; head -n 3 /proc/net/route'
```

**Observation:** namespace inodes (e.g., `net:[402653....]`) and routes differ between runs. Host mode points to the Docker host's network namespace; routes vary by bridge/CNI/VM setup. The commands skip port tests to avoid opening listeners on the host.

### 7.2 Inspect PID Namespace

```bash
echo 'A. Private PID'
docker run --rm \
  --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/pid; echo "PID 1:"; head -n 1 /proc/1/comm'

echo 'B. Host PID (read-only)'
docker run --rm --pid host \
  --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/pid; echo "PID 1:"; head -n 1 /proc/1/comm'
```

**Observation:** the isolated container sees its entrypoint as PID 1, whereas the host-PID container sees the Linux host/VM's PID 1 process. On systems with `hidepid` or strict `/proc` protections, reading metadata may be denied; that is a helpful control, not a reason to weaken security.

### 7.3 Inspect IPC Namespace

```bash
echo 'A. Private IPC'
docker run --rm \
  --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/ipc; head -n 2 /proc/sysvipc/shm'

echo 'B. Host IPC (list only)'
docker run --rm --ipc host \
  --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/ipc; head -n 2 /proc/sysvipc/shm'
```

**Observation:** differing namespace IDs indicate isolation. The System V SHM list may be empty on both sides if the host has no segments; **never use SHM row counts** as sole proof of isolation. These commands inspect no payloads and do not prove every IPC mechanism shares the same namespace.

### 7.4 Verify Configuration from the Docker Daemon

For running containers you are **authorized to inspect**, check read-only:

```bash
docker ps -q | while read -r id; do
  docker inspect --format \
    '{{.Name}} network={{.HostConfig.NetworkMode}} pid={{.HostConfig.PidMode}} ipc={{.HostConfig.IpcMode}}' \
    "$id"
done
```

**Expected:** any container showing `host` in these fields enters the review list. Never assume safety because a container name lacks the word "host"; inspect actual configuration fields. The lab uses `--rm`, deleting test containers after each command. Never run `docker system prune` on shared hosts to "clean up."

## 8. Lab B — Using Pod Security Admission to Block Host Namespaces

**Environment:** a **test** Kubernetes cluster with Pod Security Admission and permissions to create namespaces and apply Pods. Never modify policies on namespaces running real workloads. Install `kubectl` and connect per infrastructure team instructions.

Kubernetes Pod Security Standards (PSS) **Baseline** and **Restricted** both prohibit `spec.hostNetwork`, `spec.hostPID`, and `spec.hostIPC` set to `true`. Pod Security Admission (PSA) offers three modes: `enforce` (rejects violating Pods), `warn` (emits warnings), and `audit` (records in audit logs). Namespace policies are set via labels, with cluster-wide exemptions managed by admins. PSA normally evaluates at Pod creation; changing policy does not delete or fix existing Pods.

### 8.1 Create Test Namespace

```bash
kubectl create namespace runtime-namespace-lab

kubectl label namespace runtime-namespace-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite

kubectl get namespace runtime-namespace-lab --show-labels
```

If the namespace already exists, verify ownership before reusing it. `enforce-version` can be pinned to the running Kubernetes minor version to avoid unexpected behavior during cluster upgrades; it is left unpinned here since learners use varying cluster versions.

### 8.2 Create an Unsafe Pod Manifest Keeping Other Controls Valid

In the lab directory, create `hostnet-denied.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostnet-denied
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

A **server-side dry run** tests admission without creating an actual Pod:

```bash
kubectl apply --dry-run=server \
  -n runtime-namespace-lab \
  -f hostnet-denied.yaml
```

**Expected result:** the API server rejects the request with a message along the lines of `violates PodSecurity "restricted"` and `host namespaces` / `hostNetwork=true`. If the command fails due to API connectivity, missing RBAC, or invalid YAML, it **has not proved** PSA blocks host namespaces.

To turn the check into a cause-verifying gate:

```bash
if kubectl apply --dry-run=server \
     -n runtime-namespace-lab \
     -f hostnet-denied.yaml > psa-result.txt 2>&1; then
  printf '%s\n' 'FAIL: unsafe Pod was accepted' >&2
  exit 1
elif grep -Eq 'host namespaces|hostNetwork' psa-result.txt; then
  printf '%s\n' 'PASS: PSA rejected host network usage'
else
  printf '%s\n' 'INCONCLUSIVE: another failure occurred' >&2
  cat psa-result.txt >&2
  exit 1
fi
```

`psa-result.txt` is only a lab log; in real CI, redact sensitive data before storing/sharing logs. This test verifies one specific case and does not prove consistent cluster-wide policy.

### 8.3 Verify a Safe Pod Is Permitted

Create `pod-safe.yaml` with matching settings except without joining host namespaces:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-safe
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  dnsPolicy: ClusterFirst
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

```bash
kubectl apply --dry-run=server \
  -n runtime-namespace-lab \
  -f pod-safe.yaml
```

**Expected result:** the dry-run is accepted if no additional cluster policy blocks this Pod shape. You do not need to create/wait for the Pod to run; this lab verifies **admission**, not image behavior. To test `hostPID` and `hostIPC`, set only one field to `true` in a test manifest, re-run dry-run, and record the exact rejection reason.

### 8.4 Audit Existing Pods (Read-Only)

With `list pods` permissions in an authorized scope and `jq`, inventory Pods using host namespaces:

```bash
kubectl get pods -A -o json | jq -r '
  .items[]
  | select(
      (.spec.hostNetwork // false)
      or (.spec.hostPID // false)
      or (.spec.hostIPC // false)
    )
  | [
      .metadata.namespace,
      .metadata.name,
      (.spec.hostNetwork // false),
      (.spec.hostPID // false),
      (.spec.hostIPC // false)
    ]
  | map(tostring)
  | @tsv
'
```

If cluster-wide list permissions are absent, run `kubectl get pods -n <namespace> -o json` for an authorized namespace. Also audit Deployment, DaemonSet, StatefulSet, Job/CronJob manifests in GitOps/CI because some templates may not currently have Pods; Pod Security Admission may warn on controllers while enforcement happens at Pod creation. Check system/approved-exception namespaces as well.

### 8.5 Clean Up Lab Namespace

```bash
# Delete only the lab namespace you created after confirming no other resources exist.
kubectl delete namespace runtime-namespace-lab
```

Never run this on a namespace holding others' Pods. Save test evidence, timestamps, Kubernetes version, policy labels, and admission messages in an authorized store if the lab supports assessment.

## 9. Multi-Layered Defenses

### 9.1 Admission: Block at Workload Creation

Pod Security Admission at **Baseline** or **Restricted** blocks setting any of the three `host*` fields to `true` on new Pods in `enforce` namespaces, barring configured exemptions. Restricted also enforces non-root, capabilities, seccomp, privilege escalation, and other controls. Never enable only `warn` and assume workloads are blocked.

Add ValidatingAdmissionPolicy, Kyverno, Gatekeeper, or your chosen policy engine for rules scoped by namespace, ServiceAccount, image, owner, node pool, or exception records. Test policies against real Pods and controller templates; do not rely solely on a repo `grep` script.

### 9.2 Network, Identity, and Runtime Privileges

- Use the default Pod network, `Service`, and NetworkPolicy/CNI; also protect node-listening services with authentication and firewalls.
- Enforce `runAsNonRoot`, minimal UID/GID, `allowPrivilegeEscalation: false`, and `readOnlyRootFilesystem` where apps allow.
- Drop `ALL` capabilities and add back only individually justified, approved capabilities; never add `SYS_ADMIN`/`SYS_PTRACE`/`NET_ADMIN` just to "make it work."
- Use seccomp `RuntimeDefault`, AppArmor/SELinux, and runtime sandboxes where suitable.
- Never mount host filesystems or container runtime sockets into app Pods; minimize ServiceAccount privileges and mounted secrets.
- Combine with image security: signing/digest verification, vulnerability scanning, SBOMs, and registry controls, since runtime hardening cannot fix a malicious image.

### 9.3 Configuration and Behavioral Monitoring

- **Admission/audit events:** alert when Pods are denied for host namespaces or when exceptions are exercised.
- **Continuous inventory:** track `hostNetwork`, `hostPID`, and `hostIPC` in GitOps manifests and live clusters, plus who modifies them.
- **Runtime signals:** monitor unexpected node ports, loopback service accesses, unexpected process inspection, unusual IPC objects, and logs from authorized agents.
- **Drift detection:** compare running config against security baselines and approved manifests continuously rather than waiting for incidents.

Never assume every host-network Pod is malicious. CNI/monitoring components may genuinely need node access; what matters is **exceptions with owners, justification, narrow scope, and compensating controls**.

## 10. Exception Analysis: When Might They Be Considered?

| Need | Commonly proposed flag | What to verify before approving |
| --- | --- | --- |
| CNI or node-level network agent | `hostNetwork: true` | Is there an API/agent not needing host network? Which exact ports/paths are mandatory? Node firewalls and RBAC? |
| Process/node monitoring | `hostPID: true` | Can metrics, eBPF, or monitoring APIs replace it? Is `ptrace` required? |
| Legacy app using System V IPC between host and container | `hostIPC: true` | Which IPC objects, file owners/UIDs/modes? Can a service boundary or local shared memory replace it? |
| App needing large shared memory | Often unnecessarily proposed as `hostIPC` | Try `--shm-size` or `emptyDir medium: Memory` first |
| Emergency incident debugging | Multiple host flags combined | Use an approved ephemeral debug workflow, short TTL, observation, and auditing |

An acceptable exception must include a **ticket**, owner, specific workload/namespace/ServiceAccount, specific node pool if applicable, technical rationale, residual risk, compensating controls, expiration date, and revocation plan. Node selectors/taints help **place workloads**, yet are not standalone authentication if Pod creators can pick labels/tolerations themselves. Enforce exception usage via admission/RBAC.

## 11. Incident Scenario: Host-Network Pod Accessing a Node Service

Suppose a standard app unexpectedly runs with `hostNetwork: true` and issues requests to an admin service on node `127.0.0.1`:

1. **Confirm evidence:** record Pod UID, namespace, node, image digest, `hostNetwork/hostPID/hostIPC`, ServiceAccount, events, and relevant logs; never copy raw secrets.
2. **Scope privileges:** identify who can modify the workload/namespace, whether PSA/admission exceptions exist, and which credentials the Pod holds.
3. **Reduce exposure:** per runbook, block unwanted traffic to the node service, tighten node firewalls or isolation, and consider quarantining the affected workload.
4. **Assess behavior:** inspect node/service access logs, unauthorized API calls, anomalous ports/services, and impact on co-located workloads.
5. **Fix configuration:** remove `hostNetwork` if unneeded, migrate to Pod network + Service, and tighten capabilities, mounts, and ServiceAccount permissions.
6. **Recover from trusted sources:** redeploy a verified image, confirm admission, behavior, and health; if credentials were exposed, revoke/rotate them.
7. **Prevent recurrence:** add GitOps/CI gates, auditing, and alerts for unapproved `host*` fields, and review exception namespaces.

For incidents involving `hostPID` or `hostIPC`, shift investigation focus to process metadata, process/`ptrace` actions (if any), IPC permissions, and interactions with System V/POSIX objects. Never shut down entire nodes or run destructive diagnostics before following proper incident procedures.

## 12. Common Misconceptions

| Statement | Correct explanation |
| --- | --- |
| "If the container runs non-root, `hostNetwork` is completely safe." | Non-root reduces privileges, yet processes can still access node services over the network if permitted. |
| "With `hostPID`, you can kill any host process." | Seeing PIDs differs from having permission to send signals or `ptrace`; UID/capabilities/LSM still apply. |
| "`hostIPC` automatically shares `/dev/shm` with the host." | IPC namespace and mount namespace are distinct mechanisms; inspect actual runtime/mounts. |
| "With `hostNetwork` enabled, using a `Service` ensures `NetworkPolicy` always applies." | Host-network handling depends on the CNI and host firewall policies; verify actual implementation. |
| "Enabling PSA `warn=restricted` blocks dangerous Pods." | `warn` only emits warnings; use `enforce` and check exemptions. |
| "Blocking `hostNetwork` in one Deployment protects the cluster." | Pods also come from DaemonSets, Jobs, CronJobs, and other manifests; verify runtime and admission across namespaces. |
| "Containers in a Pod share PIDs by default like network." | Network and IPC are shared in a Pod; PIDs are isolated by default unless `shareProcessNamespace` or `hostPID` is set. |
| "`--network host` still requires `-p 8080:8080`." | Docker host mode uses the host port space directly; `-p` publishing flags are ignored. |

## 13. Implementation and Testing Checklist

- [ ] Every image is scanned/verified and deployed by approved digest; manage runtime config independently of image signing.
- [ ] Standard app workloads set `hostNetwork: false`, `hostPID: false`, `hostIPC: false`.
- [ ] Docker Compose/Docker CLI avoid `network_mode: host`, `pid: host`, `ipc: host` without review.
- [ ] Pod Security Admission `enforce=baseline` or `enforce=restricted` is applied on appropriate namespaces; verify real admission.
- [ ] Exceptions record owner, expiration, ServiceAccount, node/namespace scope, and audit trail.
- [ ] Node/loopback services enforce authentication, firewalls, and privilege limits; never rely solely on binding `127.0.0.1`.
- [ ] NetworkPolicy/CNI behavior is verified for host-network Pods rather than assumed.
- [ ] Pods/containers run non-root, drop unnecessary capabilities, use suitable seccomp, and block privilege escalation.
- [ ] Host PID is never combined with `ptrace`/privileged rights or sensitive mounts unless explicitly approved.
- [ ] Host IPC is replaced with private IPC namespaces, `--shm-size`, or `emptyDir` when only shared memory capacity is needed.
- [ ] Kubernetes/Docker audit queries, GitOps template checks, and alerts monitor changes to `host*` fields.
- [ ] Testing labs include both **denied cases** and **accepted cases**, distinguishing policy failures from connectivity/RBAC errors.
- [ ] Runbooks include evidence preservation, isolation, credential revocation, and post-remediation verification.

## 14. Self-Check Questions

1. Why can `hostNetwork: true` turn a node service bound only to `127.0.0.1` into a target for a containerized app?
2. What is the difference between **seeing PIDs** and **having permission to signal/`ptrace`** host processes?
3. Which IPC types does `hostIPC` share? Why can't you be certain about `/dev/shm` from `hostIPC: true` alone?
4. Why is Pod `shareProcessNamespace: true` not the same as `hostPID: true`?
5. Why might relying solely on Kubernetes `NetworkPolicy` be insufficient for host-network Pods?
6. If a Pod is denied for `hostPID` while another namespace permits `hostNetwork`, which policy labels/exemptions should you inspect?
7. When an app only needs a larger `/dev/shm`, what solutions should you try before considering host IPC?
8. A node-monitoring DaemonSet genuinely needs `hostPID`: what constraints should the approval record capture?
9. What signals confirm Pod Security Admission **enforce** is blocking Pods rather than merely warning?
10. When anomalous host namespaces are detected post-deploy, what inspection order preserves evidence while reducing impact?

## Official References

- [Docker — Host network driver](https://docs.docker.com/engine/network/drivers/host/): sharing the network namespace, port publishing limits, Docker Desktop support.
- [Docker — docker container run (PID, IPC, capabilities)](https://docs.docker.com/reference/cli/docker/container/run/): `--pid`, `--ipc`, and privilege controls.
- [Docker — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): port exposure scope and publishing caveats.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted prohibitions on host namespaces.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`, `audit`, `warn` labels and exemptions.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): `ClusterFirstWithHostNet` for cluster DNS alongside host networking.
- [Kubernetes — Linux kernel security constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): seccomp, AppArmor, SELinux, Linux capabilities.

**Remember:** Enabling host network, host PID, or host IPC means **removing a critical isolation layer** between the workload and the node. They do not grant full root privileges by themselves, yet widen the attack surface and become especially dangerous alongside other privileges. For normal application workloads, keep namespaces isolated; enforce deny-by-default policies, verify with technical evidence, govern exceptions strictly, and monitor continuously from admission through runtime.
