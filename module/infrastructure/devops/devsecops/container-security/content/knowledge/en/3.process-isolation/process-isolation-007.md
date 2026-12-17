# Risks of Sharing Host Namespaces in Container Security

## Objectives and Context

Within the **Process Isolation** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson examines what happens when a container or Pod **shares Linux namespaces with the host** instead of using dedicated namespaces. The focus is on three high-impact Kubernetes configurations—`hostPID`, `hostIPC`, and `hostNetwork`—while clarifying how other namespaces, Linux privileges, filesystems, and security policies influence actual risk.

This skill underpins container security end-to-end, from image design, vulnerability scanning, SBOMs, and registry distribution to Pod hardening, secrets management, Linux privilege restrictions, runtime monitoring, and incident response. **An image with zero known CVEs can still cause a severe incident if the Pod is deployed with unnecessary host privileges.**

After this lesson, learners will be able to:

1. Explain what namespaces are and distinguish **namespace isolation**, **access permissions**, **capabilities**, **seccomp**, **LSMs**, and **cgroups**.
2. Identify the specific risks of `hostPID: true`, `hostIPC: true`, and `hostNetwork: true`, as well as their corresponding Docker flags.
3. Analyze attack paths from a compromised container to node processes, IPC, networking, or administrative services without assuming the container automatically holds full host privileges.
4. Configure Pods to disallow namespace sharing, define valid exceptions, and use Pod Security Admission or policy engines to block misconfigurations.
5. Verify both **declared configuration** and **actual enforcement** using inspection commands, positive/negative tests, and audit evidence.
6. Propose detection, containment, and response plans when a workload unexpectedly shares host namespaces.

## 1. What Do Namespaces Protect and What Do They Not Protect?

A **Linux namespace** is a kernel mechanism giving processes a private view of specific system resources. A container typically starts inside a set of namespaces managed by the container runtime. This is a vital part of isolation, yet **it is not equivalent to a virtual machine with its own kernel**: most containers still share the node's kernel.

Additional mechanisms participate in control:

- **Namespaces:** separate views and identifiers for resources such as PIDs, network devices, IPC objects, mounts, hostnames, and user ID mappings; they are not complete firewalls.
- **Linux UID/GID and file permissions:** govern which resources a process can read, write, or affect based on identity and access rights.
- **Linux capabilities:** split `root`'s special privileges into finer-grained groups; granting unnecessary capabilities magnifies the impact of namespace sharing.
- **Seccomp:** restricts the set of syscalls a process may invoke; does not replace identity checks or network segmentation.
- **LSMs (SELinux/AppArmor):** enforce mandatory access policies on objects and processes within supported scope.
- **Cgroups:** cap and account CPU, memory, and certain resources; do not isolate PID/network views like namespaces.
- **Kubernetes RBAC and NetworkPolicy:** govern Kubernetes API access and network paths; enforcement scope depends on platform, runtime, and CNI plugin.

For example, two processes running in separate PID namespaces can each see PID `1` as the first process in their own namespace. A process running in the host PID namespace can see **the node's PID list**. However, being able to **see** a process does not automatically allow sending signals, reading memory, or altering its configuration; the kernel still evaluates UIDs, capabilities, user namespaces, LSMs, ptrace restrictions, and other checks.

### 1.1. Namespaces to Know When Assessing Container Security

| Linux namespace | Resource/view separated | What changes if shared with host? | Security notes |
| --- | --- | --- | --- |
| **PID** | ID space and process-tree visibility | Container can see PIDs of processes on the node | Ability to interfere still depends on signal/ptrace rights, UID, capabilities, and LSMs |
| **Network** | Interfaces, IPs, routing tables, TCP/UDP ports, namespace-scoped firewall/network stack | Container uses the node's network stack and can reach services on host loopback | Modifying network config requires separate privileges; NetworkPolicy behavior with `hostNetwork` may depend on the CNI |
| **IPC** | System V IPC and POSIX message queues (plus certain kernel IPC states) | Processes can see and interact with IPC objects in the same namespace per permissions | Do not equate IPC namespace with every `/dev/shm` mount; POSIX shared memory also depends on filesystems/mounts |
| **Mount** | Mount tree and filesystem view | Sharing mount namespace exposes corresponding mounts | Dangerous `hostPath` mounts can occur **even without sharing the mount namespace** |
| **UTS** | Hostname and NIS domain name | Changing hostname in a shared namespace can affect the host if permitted | Rarely needs sharing in standard applications |
| **User** | UID/GID mapping and effective scope of certain privileges | UID/capability privileges must be interpreted per user namespace | `root` inside a dedicated user namespace is not necessarily `root` on the host |
| **Cgroup** | View of cgroup hierarchy | Processes may observe other cgroup structures depending on configuration | Does not replace cgroup limits or cgroup manipulation controls |
| **Time** | Certain namespace-supported system clocks | Sharing may expose/affect clock offsets per permissions | Not a primary concern in most Pod policies, though relevant for specialized workloads |

**Crucial distinction:** Kubernetes `hostPID`, `hostIPC`, and `hostNetwork` are specific Pod options, **not a toggle for "share everything on the host."** `hostPath`, `privileged`, `hostUsers`, Linux capabilities, mount propagation, and node admin rights are separate factors that can compound with them.

### 1.2. Visualizing Shrunk Boundaries Under Namespace Sharing

```mermaid
flowchart LR
    U[Untrusted request] --> APP[Application in container]
    subgraph N[Node / host kernel]
        APP -->|hostPID| P[Host process space]
        APP -->|hostIPC| I[Host IPC objects]
        APP -->|hostNetwork| W[Host network stack / loopback]
        P --> KP[UID / ptrace / LSM checks]
        I --> KI[IPC object / LSM checks]
        W --> KW[Network / firewall / host service checks]
    end
    KP --> A[Node assets potentially affected]
    KI --> A
    KW --> A
```

Arrows in the diagram indicate **reachability of a boundary**, not that every operation is permitted. Subsequent checks must be verified; otherwise a threat model exaggerates risk with the false claim that "`hostPID` automatically gives host root."

## 2. How Do Containers Use Separate Namespaces in Docker and Kubernetes?

In standard setups, the container runtime creates the required namespaces to run each workload. In Kubernetes, multiple containers in the **same Pod** share a **Pod network namespace** by design; they share an IP/port space and can communicate over `localhost`. That is distinct from the **entire Pod sharing the host's network namespace**.

Options to distinguish:

| Intent / setting | Kubernetes | Standalone Docker | Primary meaning |
| --- | --- | --- | --- |
| Share node's PID namespace | `spec.hostPID: true` | `--pid=host` | Container processes see the host PID space |
| Share node's IPC namespace | `spec.hostIPC: true` | `--ipc=host` | Container shares kernel IPC space with the host |
| Share node's network namespace | `spec.hostNetwork: true` | `--network=host` | Container uses host addresses, ports, loopback, and network stack |
| Share process list **within Pod** | `spec.shareProcessNamespace: true` | Depends on runtime/container model | Containers in the same Pod can see each other's processes; **not synonymous with `hostPID`** |
| Mount part of host filesystem | `volumes[].hostPath` | `-v /path/host:/path/container` or `--mount type=bind` | Exposes a host filesystem path via mount; requires neither PID nor mount namespace sharing |
| Grant nearly all Linux privileges and relax isolation | `securityContext.privileged: true` | `--privileged` | Very high risk; how runtimes enforce many isolation layers may change |

`hostPID`, `hostIPC`, and `hostNetwork` belong under Pod `spec`, not inside `containers[].securityContext`. Process privilege options like `allowPrivilegeEscalation`, `capabilities`, and `readOnlyRootFilesystem` belong in container `securityContext`; some settings such as `runAsNonRoot` and `seccompProfile` can also be placed at the Pod level.

```yaml
# Example for READING configuration, NOT a production deployment template.
# True flags indicate a Pod attached directly to host namespaces.
spec:
  hostPID: true
  hostIPC: true
  hostNetwork: true
```

For standard web/API workloads, background workers, and batch jobs, there is no default reason to use those three flags. The rule should be: **every sharing request must have a concrete technical justification and be governed as a bounded exception**.

## 3. Risks of `hostPID: true`: Seeing Node Processes

### 3.1. Expanded Attack Surface

When a Pod sets `hostPID: true`, container processes use the node's PID namespace. As a result, commands, APIs, or files under `/proc` can expose the host process list if filesystem setup and read permissions allow. An actor achieving code execution in the container can discover running processes, system layout, and operational details of the node.

Data potentially valuable to an attacker depending on permissions and configuration:

- **Process map:** binary names, command-line arguments, background daemons, service agents, runtimes, and other node processes.
- **Metadata under `/proc/<pid>`:** executable paths, status info, and details the kernel permits reading; files like `environ`, `mem`, and `fd` normally enforce stricter checks and are not readable by default.
- **Process interaction:** sending signals or attaching debuggers to processes if UID, capabilities (e.g., `CAP_SYS_PTRACE`), ptrace controls, user namespaces, and LSMs allow.
- **Availability impact:** if signaling/control privileges are broad enough, an actor can disrupt critical node processes.

**Important caveat:** `hostPID: true` **does not automatically grant** `CAP_SYS_PTRACE`, `CAP_KILL`, UID 0, or permission to read all `/proc` files. Depending on the runtime, even a root process inside the container may be constrained by capabilities, seccomp, AppArmor/SELinux, or user namespaces. Distinguish the ability to **list PIDs** from the ability to **interfere with host processes**.

### 3.2. Conditional Threat Scenario

**T-PID-01:** An API suffers a code-execution vulnerability inside the container. The Pod is configured with `hostPID: true`. The actor sees node processes and collects metadata permitted by current privileges. If the Pod also received overly broad UID/capabilities/LSM policies, the actor may attempt to act on node processes; real impact must be verified against effective privileges rather than assumed automatically.

```mermaid
flowchart TD
    A[Foothold: RCE in API] --> B{hostPID?}
    B -->|No| C[Sees private PID namespace]
    B -->|Yes| D[Has node PID view]
    D --> E{Read / signal / ptrace rights sufficient?}
    E -->|No| F[Primarily exposes permitted metadata]
    E -->|Yes| G[Risk of impacting host processes]
    G --> H[Node disruption or data collection]
```

**Mitigations:** disable `hostPID` unless required; run non-root and drop capabilities; set `allowPrivilegeEscalation: false`; seccomp `RuntimeDefault`; platform AppArmor/SELinux; restrict access to sensitive metadata; harden nodes and monitor processes. For agents genuinely requiring node process visibility, design dedicated node environments, explicit permissions, and an approval process.

## 4. Risks of `hostIPC: true`: Interacting with Node IPC Objects

### 4.1. What Does an IPC Namespace Contain?

IPC (*inter-process communication*) lets processes exchange data and synchronize. Linux IPC namespaces isolate **System V shared memory**, **System V message queues**, **System V semaphores**, and **POSIX message queues**. When sharing the host's IPC namespace, a process can discover or access objects in that scope **if object permissions, UID/capabilities, and kernel policies permit**.

For instance, a task on the node uses System V shared memory to exchange sensitive data between two processes. If a Pod shares the host IPC namespace, an actor inside the Pod can learn details about IPC objects; under permissive rights, risks of reading/tampering with data or disrupting the task rise. This attack path is conditional on **the object existing and actual access rights**, not an automatic outcome of every `hostIPC` Pod.

### 4.2. Typical Risk Categories

| Risk category | Necessary condition | Potential consequence | Control point |
| --- | --- | --- | --- |
| IPC data leakage | Object holds sensitive data, UID/permissions allow access | Reading data processed outside app scope | Separate IPC namespace, DAC/LSM, avoid placing secrets in shared IPC |
| IPC tampering or corruption | Actor has write/control permissions on object | Corrupts data or hangs host processes | Drop capabilities, object policies, isolate workloads |
| Operational reconnaissance | Permitted to list node IPC objects | Leaks metadata about other apps, aiding follow-on steps | Minimize metadata exposure and monitor anomalies |
| Resource exhaustion / DoS | Actor can create or manipulate many IPC objects without sufficient limits | Impacts other processes in the same IPC namespace | Dedicated namespaces, quotas/limits, resource monitoring |

**Common confusion:** `/dev/shm` is usually a `tmpfs` filesystem mounted separately per runtime setup. Sharing the **IPC namespace** does not automatically give all containers and the host the exact same `/dev/shm` mount. POSIX shared memory normally uses filesystem objects and must be evaluated alongside the **mount namespace**. Thus, if the risk involves a specific file in `/dev/shm`, inspect mounts, UIDs, permissions, and object lifecycles together.

### 4.3. Threat Scenario and Controls

**T-IPC-01:** A data-processing agent is deployed with `hostIPC: true`. If the node has shared System V IPC objects with overly broad permissions, an app bug or an actor with execution in the agent can read/alter objects outside the agent's intended function. Impact depends on the data inside IPC and the process's effective privileges.

The preferred approach is **not enabling `hostIPC`**; for apps needing cross-container data exchange, pick workload-scoped IPC mechanisms or appropriate service communication. If node IPC is genuinely mandatory, document the object type, owner, permissions, location, data source, and verification plan; monitor permission changes and unusual access. Never enable `hostIPC` as a quick fix for connectivity errors between two services without confirming they truly require sharing host IPC objects.

## 5. Risks of `hostNetwork: true`: Using the Node's Network Stack

### 5.1. What Changes When a Pod Uses Host Networking?

A standard Pod gets its own Pod network namespace and CNI-assigned IP address. Containers within the same Pod share that network namespace while remaining isolated from the node's network namespace. Setting `hostNetwork: true` puts Pod processes in the **host's network namespace**: network interfaces, IP addresses, routing tables, port space, and loopback are all the node's.

Security-significant changes:

1. **Reaching services on node loopback:** `127.0.0.1` inside a `hostNetwork` Pod points to the node's loopback. Daemons bound solely to `127.0.0.1` become reachable entry points from that workload; whether calls succeed still depends on protocols, authn/authz, and other policies.
2. **Shared port space:** an app binding a port on the node can conflict with host daemons or other `hostNetwork` Pods. If the port listens on node addresses, its reachability can differ dramatically from a normal Pod network.
3. **Exposing topology and traffic metadata:** the workload can inspect node network configuration, addresses, and certain connection states. Capturing traffic or altering routes/firewalls **is not granted automatically**; that still depends on capabilities like `CAP_NET_RAW`, `CAP_NET_ADMIN`, UID, kernel, and LSM policies.
4. **Standard Pod NetworkPolicy may be harder to enforce:** NetworkPolicy enforcement on `hostNetwork` depends on the CNI/dataplane. Never assume existing Pod ingress/egress policies protect `hostNetwork` Pods the same way as Pods with dedicated IPs; test and enforce host firewalls/node policies where needed.
5. **Larger blast radius upon compromise:** if a `hostNetwork` process has excessive network capability, compromise can affect node flows, node-local services, or reachable metadata services.

Kubernetes often requires considering `dnsPolicy: ClusterFirstWithHostNet` if a `hostNetwork` Pod still needs cluster-style DNS resolution. That is an operational setting, **not a security control**. Containers using `hostNetwork` must be evaluated separately for access to node-local DNS and system services.

### 5.2. Host Network and NetworkPolicy: A Special Verification Zone

Standard NetworkPolicy selects Pods by labels and permits flows through the corresponding Pod/network endpoints. With `hostNetwork`, some CNIs cannot distinguish a `hostNetwork` Pod's traffic from node traffic, or enforce rules via separate mechanisms. Therefore:

- Do not claim `hostNetwork: true` **always disables all NetworkPolicies**, because behavior depends on the CNI and configuration.
- Equally, do not claim simply creating a Kubernetes NetworkPolicy **guarantees default-deny** for `hostNetwork` Pods.
- Collect documentation/evidence for your active CNI, test both allowed and denied flows, and verify host firewalls, routing, and flow telemetry.
- If network policies are not enforced cleanly, reduce privilege by **avoiding `hostNetwork`** whenever another deployment pattern exists; apply supplementary node or platform guardrails when unavoidable.

**Example:** Operations runs an exporter polling node status via an API bound only to `127.0.0.1`. If they enable `hostNetwork` just to reach that API, a compromised exporter can reach **any other endpoint on loopback** permitted by networking and protocols. An ingress-only control on one port does not address **outbound** calls from the exporter to other node-local services.

### 5.3. Threat Scenarios

**T-NET-01:** A workload with `hostNetwork: true` is exploited or runs an untrusted image. If the node has an admin service bound to loopback with weak authentication, the actor can leverage the node's network context to send requests to that endpoint. This path succeeds only when **the service actually exists, is reachable, and accepts unauthorized actions**.

**T-NET-02:** A `hostNetwork` workload attempts to bind a port already used by another service or opens an unintended listener. This can cause an availability/configuration outage; if attacker-controlled, risks of disruption or endpoint exposure increase. Controls include port allocation planning, deployer RBAC, process privileges, and node listener monitoring.

**T-NET-03:** A process holding `CAP_NET_ADMIN` or equivalent system privileges runs in the host network namespace. If compromised, its ability to alter **node** network settings can be far greater than inside an isolated container network namespace. Never grant this capability just so an app can bind HTTP or resolve DNS.

### 5.4. Controls for Host Networking

- Avoid `hostNetwork` for ordinary business applications; use Services, Ingress/Gateway, or appropriate port mapping when exposing services.
- Do not expose node-local APIs unnecessarily; enforce authentication/authorization on admin services even when bound only to loopback.
- Restrict `CAP_NET_ADMIN`, `CAP_NET_RAW`, and unneeded capabilities; run non-root, block privilege escalation, and apply seccomp/LSMs.
- Verify network policies **in the real dataplane**; if node-local endpoints need protection, apply platform-appropriate host firewalls, host endpoint policies, or ACLs.
- Audit `hostNetwork` Pod history, scheduled nodes, listening ports, suspicious network flows, and route/firewall changes.
- For infrastructure DaemonSets that genuinely require `hostNetwork`, separate deployment permissions, registry/source trust, and approval workflows from regular applications.

## 6. When Multiple Options Co-Occur: Compounding Impact

Evaluating each flag in isolation is necessary but insufficient: **risk escalates when host-exposing settings combine with excessive Linux privileges**.

| Combination | Risk to examine | Conditions amplifying impact | Defense direction |
| --- | --- | --- | --- |
| `hostPID` + `CAP_SYS_PTRACE` | Inspecting/manipulating sensitive host processes | UID/LSM/ptrace policy allows action | Avoid `hostPID`; drop capability; harden kernel/LSM |
| `hostPID` + overly broad UID/capabilities | Signaling/reading metadata of out-of-scope processes | Matching privileges against host processes | Non-root; least capabilities; admission policies |
| `hostIPC` + permissive object permissions | Leaking/tampering with IPC data across tasks | Objects exist and are accessible | Private IPC namespace; restrict object permissions; separate nodes |
| `hostNetwork` + `CAP_NET_ADMIN` | Tampering with network settings in host namespace | Kernel and policies allow operations | Drop capability; use isolated network namespace |
| `hostNetwork` + node-local admin service | Reaching node admin APIs over loopback | Service reachable; weak authn/authz | Secure node-local services; avoid `hostNetwork`; host firewall |
| `hostPID` + sensitive `hostPath` | Simultaneous access to host processes and data | Volume grants read/write to critical assets | Ban unnecessary `hostPath`; read-only and narrow scope if mandatory |
| `privileged: true` + host namespace | Weakens many barriers, creating broad node impact | Runtime/kernel/config permit | Deny by default; replace with minimal monitored agent |
| Runtime socket mount + runtime privileges | Actor can control container creation and runtime config | Can invoke socket/API under authorized account | Never mount socket; restrict daemon rights and isolate builds |

**You do not need `hostPID` to abuse a dangerous `hostPath`.** Mounting the host filesystem into a container is a **separate access path**, independent of sharing the PID namespace. Likewise, exposing a Kubernetes service account token with broad RBAC requires no host namespaces; that is an identity risk. Good threat models analyze each vector separately and then examine combinations.

### 6.1. Distinguishing `hostPID` from `shareProcessNamespace`

Kubernetes supports `shareProcessNamespace: true` so containers **inside the same Pod** can see each other's processes—for instance, a sidecar monitoring an application container's processes. While useful for debugging, it expands the sidecar's ability to observe main-container process info and use signals/ptrace according to granted privileges.

`shareProcessNamespace` **is not** `hostPID`: a Pod can share PIDs among its internal containers **without seeing the node's process tree**. Conversely, `hostPID` puts every container in the Pod into the host PID namespace; depending on version and runtime, intra-Pod PID sharing settings can interact, so verify that your PodSpec passes admission rather than assuming any combination works arbitrarily.

Evaluating a sidecar also requires reviewing `securityContext`, volume mounts, and secrets, because sharing a Pod inherently places containers closer in trust boundaries than two separate Pods.

### 6.2. User Namespaces Are Not a Shortcut to Legitimize Broad Host Privileges

Some environments support UID/GID mapping via **user namespaces**, ensuring `root` or a UID inside a container does not equal the same UID on the host. While valuable, user namespace availability and how it interacts with `hostUsers`, volumes, runtimes, and Pod Security Standards depend on the Kubernetes version, kernel, and environment. Do not assume `hostUsers: false` is always available on every cluster or makes every host-namespace-sharing config safe; check documentation and actual admission controls for your target version.

## 7. Assessing Risk with a Concrete Threat Model

Instead of writing "`hostNetwork` is dangerous," a risk profile should answer: **who can gain initial access, what privileges do they hold, which namespaces are shared, which host assets become reachable, what guardrails remain, and what is the impact?**

### 7.1. Scenario Template by Initial Foothold

```text
Threat ID: T-HOSTNS-<id>
Asset: <node processes / IPC data / network admin service>
Actor + T0: <HTTP client / CI maintainer / leaked deploy token>
Entry point: <endpoint, pipeline, registry, Kubernetes API>
Initial foothold: <API process UID 10001, deployed Pod, etc.>
Host namespace shared: <PID / IPC / Network / None>
Other privileges: <capabilities, UID mapping, seccomp, LSM, mounts, RBAC>
Precondition: <effective permissions + existing service / IPC object / process>
Expected impact: <C/I/A to assess, node/cluster scope>
Existing control: <admission, policy, process, firewall, runtime alert>
Confidence: Confirmed | Assumed | Unknown
Verification: <negative admission test, runtime observation, log/audit>
Risk owner / action: <responsible owner, deadline>
```

### 7.2. Step-by-Step Analysis Example

**Context:** An exporter runs as a DaemonSet on production nodes to collect monitoring metrics. A legacy manifest enables `hostPID: true`, `hostNetwork: true`, runs as UID 0, and adds capabilities. The registry is managed by the infrastructure team; operators have not confirmed whether privileges can be replaced with an authorized node API.

| Step | Known / assumed | Risk | Verification and remediation |
| --- | --- | --- | --- |
| 1. Foothold source | Image could be swapped if pipeline/registry is compromised; **assumed** | Untrusted code runs in the exporter | Review build provenance, digest, signer, push/deploy permissions |
| 2. Process privileges | Manifest declares UID 0/capabilities; compare with runtime | May exceed privileges exporter needs | Inspect PodSpec and effective runtime rights; test dropping capabilities in staging |
| 3. `hostPID` | Shares node PIDs | Exposes process metadata; process-interference risk if privileged | Verify whether exporter genuinely needs host PIDs; limit privileges and audit |
| 4. `hostNetwork` | Uses node network namespace | Reaches node-loopback services; network manipulation risk if privileged | Inspect listeners, egress/host firewalls; test migrating to Pod network |
| 5. Impact | Unclear whether exporter can read/affect sensitive services | Blast radius could exceed a single Pod | Analyze UID/capabilities, network/IPC, node group, and isolation options |

**Derived security requirement:** `SEC-HOSTNS-01`: All standard workloads **must** run with `hostPID: false`, `hostIPC: false`, and `hostNetwork: false` (or omit fields to default), enforced by admission. Any exception for infrastructure agents must specify purpose, namespace, ServiceAccount, node placement, image trust, least Linux privileges, owner, expiration date, and test evidence.

## 8. Defense in Depth: From Image to Node

Reduce host namespace risk by placing barriers at **multiple layers**, because any single layer might be bypassed:

| Layer | Recommended control | Value in host-namespace scenarios | Limitations to understand |
| --- | --- | --- | --- |
| **Design and review** | Threat modeling, inventory of workloads needing host access, exception reviews | Eliminates unneeded privileges during design | Manual reviews can become stale |
| **Source/build/image** | Isolated builds, minimal images, scanning, SBOM, signatures/provenance | Reduces risk of untrusted code running on nodes | A signed image does not prove zero vulnerabilities or safe config |
| **Registry/CI** | Least-privilege push/deploy, short-lived tokens, separate release pipelines | Limits risk of an actor swapping a host agent image | Over-privileged tokens can still become an entry point |
| **Admission** | PSA `baseline`/`restricted`, rules banning host flags, approved exceptions | Blocks unauthorized host sharing before Pods ever run | Must verify policy applies to the right namespaces/Pods |
| **Runtime process** | Non-root, minimal capabilities, `allowPrivilegeEscalation: false`, seccomp/LSM | Constrains actions an actor can take with a foothold | Does not replace namespace separation |
| **Filesystem** | Read-only root FS, avoid `hostPath`/sockets, bounded mounts | Reduces node-impact paths via filesystem | Read-only root FS does not lock volumes by default |
| **Network and node** | Separate network namespaces, lock down node-local services, host firewalls/CNI policies | Prevents a Pod from hitting out-of-scope node services | `hostNetwork` may need dedicated dataplane policies |
| **Monitoring/runtime** | K8s audit, PodSpec checks, process/network telemetry, anomaly alerts | Detects out-of-policy Pods or privilege changes | Alerts without owners and playbooks impede response |
| **Response** | Isolate, revoke credentials, investigate node, redeploy trusted image | Shrinks dwell time of abnormal host privileges | Deleting Pods immediately may destroy investigation artifacts |

Prioritize **removing shared privileges** when not strictly mandatory. Non-root, seccomp, and NetworkPolicy are complementary defenses; they do not justify enabling `hostPID`/`hostIPC`/`hostNetwork` under the excuse "we already have scanners and monitoring."

## 9. Reference Kubernetes Configuration to Avoid Host Namespace Sharing

### 9.1. Standard Pod: Using Pod Namespaces, Not Host Namespaces

The example below illustrates an API that needs no direct interaction with node processes, IPC, or network stack. The goal is combining namespace separation with minimal process privileges. Image and digest are **placeholders** and must be replaced with a vetted, trusted release before applying to any real cluster.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-isolated
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: app-isolated
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: app-isolated
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      hostPID: false
      hostIPC: false
      hostNetwork: false
      serviceAccountName: catalog-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/catalog/api@sha256:REPLACE_WITH_REAL_DIGEST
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
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

**Explanation:**

1. Explicit `hostPID/hostIPC/hostNetwork: false` confirms the intent **not to share node namespaces**. When omitted, Kubernetes defaults to `false`; writing them explicitly makes policy intent clear to readers.
2. `runAsNonRoot`, UID/GID, `drop: [ALL]`, `allowPrivilegeEscalation: false`, and `seccompProfile: RuntimeDefault` limit Linux privileges to reduce damage if the process is exploited. Actual seccomp and LSM support must be verified per runtime/node.
3. `automountServiceAccountToken: false` prevents auto-mounting a Kubernetes token when the API does not call the Kubernetes API. It does not automatically strip cloud identities granted through other mechanisms.
4. `readOnlyRootFilesystem: true` plus an `emptyDir` creates an isolated `/tmp` scratch area; write access depends on UID/GID, `fsGroup`, and volume type. An `emptyDir` is not persistent storage.
5. `restricted` on the namespace configures Pod Security Admission, rejecting many Pod settings exceeding baseline per the active standard version; successfully creating the Deployment **does not prove** Pods passed admission and started cleanly.

This manifest omits Services, probes, database credentials, NetworkPolicy, and image signature policies; add those per application needs. Resource and UID values are examples and do not substitute for real runtime profiling.

### 9.2. Why Is Pod Security Admission a Useful Layer?

Kubernetes **Pod Security Standards** define `privileged`, `baseline`, and `restricted` levels. For banning ordinary host namespaces, both **Baseline** and **Restricted** forbid `hostPID`, `hostIPC`, and `hostNetwork` under Host Namespaces criteria. `Restricted` further enforces stricter process/container constraints, such as seccomp profiles and capabilities.

Pod Security Admission (PSA) uses namespace labels to pick modes:

- `enforce`: accepts or rejects Pod creation according to the configured policy.
- `warn`: returns warnings on non-compliant actions so manifests can be fixed before hard enforcement.
- `audit`: records audit annotations when behavior violates the configured policy.

Example configuration on namespace `app-isolated`:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

**Limitations:** PSA does not verify image signatures, restrict arbitrary Kubernetes API permissions, inspect network traffic, or detect RCE. Certain system components or legacy workloads may need legitimate exceptions; PSA can also configure exemptions at the admission plugin level. Therefore, verify **which namespaces actually enforce it**, exemption configs, PSS versions, pre-existing running Pods, and Pod creation paths via controllers. Before rolling out to production, evaluate `warn`/`audit` and compatibility if legacy workloads exist.

### 9.3. Related Fields You Must Not Overlook

| Config area | Settings to review | Questions to verify |
| --- | --- | --- |
| Pod namespaces | `hostPID`, `hostIPC`, `hostNetwork` | Are any `true`? Which job requires host access? |
| Intra-Pod PID sharing | `shareProcessNamespace` | Which sidecar can see other containers' processes? |
| Container privileges | `privileged`, `allowPrivilegeEscalation` | Does it elevate privileges or bypass sandbox checks? |
| Linux identity | `runAsUser`, `runAsNonRoot`, `runAsGroup`, user namespace | How do effective UID/capabilities compare to the host? |
| Capabilities | `add`, `drop` | Are `SYS_PTRACE`, `NET_ADMIN`, `SYS_ADMIN`, `NET_RAW` truly needed? |
| Syscalls, LSMs | `seccompProfile`, AppArmor/SELinux | Are profiles actually enforced by the runtime/node? |
| Host filesystem | `hostPath`, mount propagation, read-only flag | Could it read/write host secrets, runtime sockets, or `/proc` unexpectedly? |
| Network exposure | `hostPort`, `hostNetwork`, Service/Ingress | Are ports/listeners, loopback, egress paths, and DNS aligned with design? |
| Kubernetes identity | ServiceAccount, RoleBinding/ClusterRoleBinding, cloud identity | Is there an API or cloud path unrelated to host namespaces? |
| Scheduling | `nodeSelector`, affinity, taints/tolerations | On which nodes are exempted agents allowed to run? |

A workload with `hostNetwork: false` yet a sensitive `hostPath` mount can still endanger the node. Host namespace policy checks must tie into an **overall Pod security baseline**, not stop at three flags.

## 10. Exception Governance When Host Namespaces Are Truly Needed

Legitimate cases can include node process-monitoring agents, host network observability tools, certain infrastructure plugins, approved diagnostics, or deeply kernel-integrated systems. Being "infrastructure" **does not automatically justify** enabling every host flag; identify precisely which namespace is essential.

For example, an agent needing only metrics from the Kubernetes API or an authenticated/authorized kubelet endpoint might not need `hostPID`. An app exposing HTTP to users can use Service/Ingress without `hostNetwork`. Conversely, a tool genuinely capturing packets on node interfaces may need specific infrastructure privileges that standard Pod networking cannot provide.

### 10.1. Minimal Exception Record

```yaml
# Exception governance record template, NOT a Kubernetes manifest.
exception_id: EX-HOSTNS-EXAMPLE-01
workload: node-observer
namespace: platform-observability
owner: platform-observability-team
risk_approver: designated-security-owner
required_host_namespaces:
  hostPID: true
  hostIPC: false
  hostNetwork: false
business_justification: observe_node_process_metadata
alternatives_considered:
  - Kubernetes_metrics_or_kubelet_API
  - dedicated_node_observation_service
compensating_controls:
  - dedicated_service_account_and_minimal_RBAC
  - non_root_if_compatible
  - drop_unnecessary_capabilities
  - signed_image_and_digest_verification
  - approved_node_placement
  - runtime_and_audit_monitoring
verification:
  - authorized_process_visibility_test
  - rejected_unapproved_host_namespace_test
  - function_regression_test
expiry: REPLACE_WITH_APPROVED_DATE
review_trigger: workload_or_node_security_change
```

Records require **approval** from a designated risk authority, tight scope, and an expiration date. When policy engines use exemptions, enforcement rules must match the exact approved fields; for example, an exception for `hostPID` alone must not accidentally permit `hostNetwork`, `hostIPC`, or every ServiceAccount in the namespace.

### 10.2. Isolating Exempted Workloads

For agents with host access, consider dedicated node pools for sensitive infrastructure, taints/tolerations, node selectors, restricted deploy permissions, scoped registry rights, and runtime auditing. However, **labeling nodes or selecting dedicated nodes does not by itself create a complete security boundary**; to prevent abuse of node selectors or tolerations, control who can create/modify Pods and which admission policies apply. On nodes holding highly sensitive workloads, consider avoiding co-locating high-risk agents if architectural alternatives exist.

An effective exception policy should also outline how to **retire the exception** in the future—such as migrating an agent from `hostPID` to an official metrics API, or removing `hostNetwork` once suitable networking exists. If privileged access must persist long term, conduct periodic reviews and re-verify whenever runtimes, nodes, or agents change.

## 11. Verifying Configuration: Inspecting Declared Settings

### 11.1. Kubernetes Inspection Commands

Within authorized scope, run these read-only commands to find Pods sharing host namespaces:

```bash
# Inspect the three Pod host-namespace fields cluster-wide
# If lacking cluster-wide list permissions, scope with -n <namespace>.
kubectl get pods -A -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,NODE:.spec.nodeName,HOSTPID:.spec.hostPID,HOSTIPC:.spec.hostIPC,HOSTNET:.spec.hostNetwork'

# View a specific Pod manifest stored by the API server
kubectl -n app-isolated get pod <pod-name> -o yaml

# View securityContext and deployment config of the application
kubectl -n app-isolated get deployment catalog-api -o yaml

# Check PSA labels applied to the namespace
kubectl get namespace app-isolated --show-labels

# Check events if a workload is rejected during Pod creation
kubectl -n app-isolated get events --sort-by=.lastTimestamp
```

In `custom-columns` output, host namespace fields may print `<none>` when omitted from the manifest; for those three fields, omission typically corresponds to default `false`. **Do not look at `<none>` and conclude the Pod is completely safe**; it only indicates those specific fields are not enabled in the returned configuration. Other privileges, admission exemptions, and runtime settings still require evaluation.

When reconciling **intended vs. live state**, inspect both the Deployment/DaemonSet template and the running Pod objects. Updating a template does not immediately alter existing Pods in all cases; live Pods may still run the older configuration until recreated/rolled out.

### 11.2. Inspecting Namespace Modes of Docker Containers

In an authorized Docker environment:

```bash
# Check PID/IPC/network modes recorded by the daemon for the container
docker inspect --format '{{.HostConfig.PidMode}} {{.HostConfig.IpcMode}} {{.HostConfig.NetworkMode}}' <container-id>

# Check declared user and Linux privileges of the container
docker inspect --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} CapAdd={{.HostConfig.CapAdd}} CapDrop={{.HostConfig.CapDrop}}' <container-id>
```

Some mode fields may be empty when using defaults. If `host` appears, verify **which exact field** uses host mode; `NetworkMode=host` does not imply `PidMode=host`. Docker rootless/user namespaces and alternative runtimes can make effective host privileges differ from guesses based on `Config.User` alone.

### 11.3. Observing Process Namespaces on Linux

Paths like `/proc/<pid>/ns/pid`, `/proc/<pid>/ns/net`, and `/proc/<pid>/ns/ipc` link to the namespaces a process belongs to. On a lab host, operators can compare host and container process namespaces from the host view using `readlink`; if two objects share a namespace, their corresponding links usually display the same namespace identifier.

```bash
# Run on a LAB node per authorized permissions; e.g., PID 1 is a host process.
readlink /proc/1/ns/pid
readlink /proc/1/ns/net
readlink /proc/1/ns/ipc

# Replace <container-host-pid> with the actual host PID of the container process.
readlink /proc/<container-host-pid>/ns/pid
readlink /proc/<container-host-pid>/ns/net
readlink /proc/<container-host-pid>/ns/ipc
```

Replace placeholders with real values; do not run literally. Reading `/proc` and access permissions depend on the OS, current namespaces/mounts, and host policy. In managed Kubernetes environments, operators normally **do not have direct shell access to nodes**; use official observability/telemetry channels rather than attempting to bypass access controls.

## 12. Admission and Runtime Testing: Proving Defenses Work

A control may be declared yet unenforced because a namespace lacks labels, admission has an exemption, a new template hasn't rolled out, or the network/runtime lacks support. Verify **at least three layers**: manifest, admission decision, and runtime state.

### 12.1. Negative Test for `hostPID` in a Restricted Namespace

In an **authorized test cluster** with `app-isolated` enforcing PSA `restricted`, prepare a Pod containing **only one intentional violation**: `hostPID: true`. Keep all other hardening fields compliant so unrelated errors are not confused with the `hostPID` check.

```yaml
# hostpid-negative-test.yaml — solely for authorized labs.
apiVersion: v1
kind: Pod
metadata:
  name: hostpid-negative-test
  namespace: app-isolated
spec:
  hostPID: true  # INTENTIONAL VIOLATION to test admission
  hostIPC: false
  hostNetwork: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/approved/test-image@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

If admission properly enforces `restricted` and the namespace is not exempted, this Pod creation request is **expected** to be rejected under Host Namespaces rules. To test without creating a real workload, run:

```bash
# YAML file saved by learner in lab environment, with valid digest substituted.
kubectl apply --dry-run=server -f hostpid-negative-test.yaml
```

`--dry-run=server` traverses API server validation/admission as supported without persisting the Pod; admission webhooks with certain `sideEffects` configurations may behave differently on dry-run, so **dry-run alone is not sufficient to verify all runtime policies**. Record the decision and the **rejection reason referencing `hostPID`**. If the Pod is rejected due to a placeholder image digest, another image policy, or insufficient RBAC permissions, that is **not** evidence that Host Namespace restriction works. If server dry-run unexpectedly passes, verify PSA labels, exemptions, versions, policy engines, and test permissions before proceeding.

**Never apply this Pod to production to test.** For negative tests of `hostIPC` or `hostNetwork`, create separate similar lab manifests flipping only one flag to `true` while keeping everything else compliant. That isolates the exact reason for admission rejection.

### 12.2. Positive Tests and Regression Tests

Positive tests use the actual application Pod/Deployment or an **approved** test workload with all three host flags `false`, non-privileged UID, and proper seccomp/capabilities. Results should prove:

1. The compliant Pod passes admission, schedules, and starts on its designated node.
2. The API serves business functionality and passes liveness/readiness probes if configured.
3. DNS, service-to-service traffic, temporary files, and required flows still work.
4. No Pods have host namespaces enabled outside the owned, time-bound exception list.

Applications migrating from `hostNetwork` to Pod networking may need updated endpoint addresses or service discovery; migrating from `hostPID` to private namespaces may stop node observers from seeing host processes. Re-architect those dependencies rather than turning all host flags back on just to make tests pass.

### 12.3. Complete Verification Matrix

| Requirement / ID | Valid (positive) test | Forbidden (negative) test | Expected evidence |
| --- | --- | --- | --- |
| `SEC-HOSTNS-01`: no host PID | Non-`hostPID` app Pod runs and passes health checks | `hostPID: true` Pod rejected by admission | PSA/admission decision, namespace labels, PodSpec |
| `SEC-HOSTNS-02`: no host IPC | Container uses private-space IPC objects per design | `hostIPC: true` Pod rejected by admission | Admission event and policy version |
| `SEC-HOSTNS-03`: no host network | Normal Pod network reaches permitted services | `hostNetwork: true` Pod rejected by admission | Admission event, Pod/network metadata |
| `SEC-CAP-01`: restrict process privileges | Workload starts non-root with minimal capabilities | `privileged` or disallowed capability rejected | Pod `securityContext` and admission/runtime tests |
| `SEC-NET-01`: scoped egress | Pod reaches allowed database/DNS | Connections outside allowlist denied | Flow test results, CNI telemetry, policy version |
| `SEC-EX-01`: scoped exception | Valid agent receives only approved rights | Normal apps or out-of-scope agents cannot create host-namespace Pods | Exception record, policy decision, audit actor |
| `SEC-OBS-01`: detect over-privileged configs | Inventory scan flags only approved exceptions | Unapproved Pod triggers owned alert | Audit event, alert, test handling log |

**Watch out for exception controls:** if a namespace is wholly exempted from PSA, a negative test in another namespace passing does not prove all workloads are protected. Check deployment paths and actual exemptions on namespaces hosting sensitive workloads.

## 13. Detecting Policy-Violating Host Namespace Configurations

Monitoring should track both **configuration changes** and **actual runtime behavior**. High-value signals include:

| Signal source | What to monitor | Significance during investigation |
| --- | --- | --- |
| Kubernetes audit | `create/update/patch` on Pods, DaemonSets, Deployments involving host namespaces | Who changed it, when, and which requests were allowed/rejected |
| Inventory and GitOps drift | Running Pods with `hostPID`/`hostIPC`/`hostNetwork` enabled, differing from policy or Git | Detects host privileges enabled outside release/exception processes |
| Admission logs | Pod requests violating host namespaces/PSS | Measures enforcement, bypass attempts, and misconfigurations |
| Runtime process telemetry | Unexpected processes, out-of-baseline signals/ptrace, host-level execution | Indicates potential process impact if `hostPID`/capabilities suffice |
| Runtime network/host telemetry | New node listeners, connections to node-loopback admin services, route/firewall edits | `hostNetwork` risks, source/destination scope, and manipulation rights |
| Host IPC monitoring | Unusual System V IPC object activity or dependent service errors | Indicators to check where `hostIPC` is allowed |
| CI/registry | Unexpected image digest changes, pushes by invalid identities | Identifies untrusted code entering host-privileged agents |

A well-formed alert should include: **cluster, namespace, Pod UID, workload owner, node, host namespace flags, ServiceAccount, image digest, acting user, policy/exception ID, and timestamp**. Correlating these fields helps SecOps distinguish legitimate infrastructure agent rollouts from anomalous business-app configurations.

### 13.1. Testing Alerts Without Impacting Production

In staging, submit a **non-persisted test request** (`server dry-run`) with `hostPID: true` and verify the system logs **admission deny**. If the alerting pipeline only triggers on created Pod audits, use **simulated audit records in a test environment** or the platform's own test hooks instead of deploying dangerous Pods into production. Measure time-to-alert, confirm the on-call recipient receives it, and verify evidence storage.

Do not equate a "process PID count rose" alert with privilege escalation. Maintain per-workload baselines and add namespace/capability context to minimize false positives.

## 14. Responding When a Pod Unexpectedly Shares Host Namespaces

Suppose SecOps detects Pod `catalog-api` in an application namespace with `hostPID: true` or `hostNetwork: true`, despite architecture not requiring it. Distinguish **misconfiguration with no signs of exploitation** from **suspected active compromise**; each carries different urgency and evidence-preservation requirements.

| Phase | Actions to take | Goal and evidence |
| --- | --- | --- |
| **Verify** | Read live PodSpec, namespace labels, image digest, owner, deploy history, and exceptions | Know which flags are on, who/what created the Pod, privilege level, and node |
| **Assess impact** | Inspect UID/capabilities, `privileged`, mounts/sockets, RBAC tokens, node-local services, and relevant IPC objects | Identify feasible paths; do not exaggerate into host compromise without evidence |
| **Contain** | Depending on severity, block anomalous deployments, revoke abused CI/registry/K8s rights, isolate workload/node via approved procedure | Prevent spread while preserving critical business flows |
| **Preserve evidence** | Capture audit logs, events, manifests, runtime telemetry, network flows, image/provenance, and timestamps; weigh volatile data | Retain investigation facts before Pods/nodes are replaced |
| **Recover** | Fix manifests/PSA/exceptions, redeploy verified images, restore Pod-network flows as appropriate | Strip unnecessary host privileges and restore valid functionality |
| **Re-verify** | Run positive/negative admission and functional tests; confirm zero violating Pods remain | Never close an incident before proving controls are enforced |
| **Lessons learned** | Review deploy rights, agent trust, policy coverage, alert routing, and threat models | Prevent privileged misconfigurations from recurring |

If a node compromise is suspected, **deleting the Pod alone is insufficient** to declare the host clean; assess the node, credentials, and co-located workloads per playbook. Conversely, if it is purely a lab manifest mistake, keep the response proportional to actual risk. Balance volatile evidence collection against immediate containment when active exfiltration or disruption is underway.

## 15. Hands-On Exercise: Analyzing a Metric-Collecting DaemonSet

### 15.1. Prompt

A platform team deploys a DaemonSet named `node-metrics` into a production cluster. The manifest references an internal registry image, yet the release pipeline lacks admission image verification. Key configurations:

```yaml
# Hypothetical snippet for ANALYSIS, not a complete manifest.
spec:
  template:
    spec:
      hostPID: true
      hostIPC: true
      hostNetwork: true
      containers:
        - name: node-metrics
          image: registry.example.com/platform/node-metrics:latest
          securityContext:
            privileged: true
```

The team explains the agent "needs node metrics" without specifying individual metrics or required privileges. The agent runs on nodes hosting both public-facing applications and services storing sensitive data. Deployments are logged, yet there are no admission tests for Pod Security Standards or audits checking whether the agent connects to node loopback services.

### 15.2. Learner Tasks

1. Separate the **direct risks** of the three host namespaces from risks introduced by `privileged`, mutable image tags, DaemonSet creation rights, and shared nodes.
2. Write three distinct threat scenarios for PID, IPC, and network, each specifying **actor, foothold, preconditions, asset, and impact**. Do not conclude an attacker compromised the host from the PodSpec alone.
3. Interview the owner to confirm which metrics require `hostPID`, which IPC objects need sharing, and which networking requires the host network namespace. Propose alternatives for unneeded privileges.
4. Draft a **hardened** manifest retaining only justified host fields, with non-root/capabilities/seccomp/LSM as supported by the agent. Without proof of need, set host flags to `false`.
5. Draft an exception record for remaining mandatory privileges: namespace, ServiceAccount, node placement, image provenance, owner, expiry, and privilege-reduction plan.
6. Design at least **three negative tests** (one per host flag), **one positive test** confirming the agent still collects metrics, and **one test** verifying alerting/auditing on PodSpec changes.
7. Outline a recovery plan if the agent's image was tampered with outside release channels or suspected compromised; specify evidence collection and the node scope to inspect.

### 15.3. Expected Analysis Examples

| Finding | What is not yet proven | Control requirement | Appropriate verification |
| --- | --- | --- | --- |
| `hostPID: true` | Does the agent truly need to observe all node processes? | Permit only if metric function proves necessity | Compare metrics without `hostPID`; admission test for other Pods |
| `hostIPC: true` | Does the agent read node System V IPC? | Deny by default; avoid unnecessary IPC exposure | Run agent without `hostIPC` and check metrics output |
| `hostNetwork: true` | Are host interfaces/loopback required, or would API/proxy suffice? | Deny by default; restrict capabilities/egress for exceptions | Test allowed traffic and endpoints; inspect CNI/host firewalls |
| `privileged: true` | Which specific privileges are essential? | Replace with justified minimal capabilities/rights or redesign agent | Regression and policy tests at lower privileges |
| `latest` image tag | Are artifacts controlled and provenance-verified? | Pin image digest and enforce trust policy | Test accepting valid signed digest, rejecting untrusted image |
| Agent co-located with sensitive data | Could it impact co-located workloads/nodes? | Segregate placement by risk and enforce scheduler controls | Review node scheduling, RBAC, and policy exceptions |

**Deliverables:** trust-boundary diagram, three threat scenarios, justified Linux/host-namespace privilege table, proposed manifest, exception record, positive/negative test table with expected outcomes and evidence sources, and node risk-reduction checklist. Mark `Unverified` for any untested assumption; never self-fill `PASS`.

### 15.4. Evaluation Rubric

| Criterion | Meets expectations when |
| --- | --- |
| Accurate analysis | Separates PID/IPC/network effects and required privilege conditions |
| Privilege design | Every `true` host flag has specific justification or is removed |
| Defense in depth | Covers admission, process rights, image trust, network/node protection, and runtime monitoring |
| Bidirectional testing | Legitimate workload runs; prohibited configs are denied in the right environment/policy |
| Evidence | Includes PodSpec, policy version, test results, logs/audits, owner, and constraints |
| Operations | Includes exception owner, review expiry, recovery plan, and long-term privilege reduction |

## 16. Common Misconceptions

| Misconception | Why it is inaccurate | How to verify or correct |
| --- | --- | --- |
| "Containers run separately so they are always completely isolated." | Containers typically share a kernel and can be configured to share host namespaces | Inspect PID/IPC/network namespaces, Linux privileges, host mounts, and runtime |
| "`hostPID` equals root on the host." | Sharing PID visibility does not grant UIDs, capabilities, or bypass all ptrace/LSM rules | Check UID, capabilities, user namespace, `procfs` permissions, and node policies |
| "`hostIPC` always reads all `/dev/shm`." | IPC and mount namespaces are distinct; object permissions are still checked | Separate System V IPC/POSIX queues from mounted shared-memory files/volumes |
| "`hostNetwork` automatically allows editing the node firewall." | Changing network settings typically requires corresponding capabilities/privileges | Check `CAP_NET_ADMIN`, seccomp, LSMs, and runtime mode |
| "NetworkPolicy definitely protects every `hostNetwork` Pod." | Some CNIs need separate mechanisms for host traffic or do not enforce identically to Pod networks | Check CNI implementation, host firewalls, and test live flows |
| "`shareProcessNamespace: true` is `hostPID`." | It shares PIDs **among containers in the same Pod**, not node processes by default | Check `hostPID` separately and compare PID namespace identifiers |
| "Not enabling host namespaces means the node cannot be affected." | `hostPath`, runtime sockets, `privileged`, kernel bugs, or over-privileged identities remain paths | Review full PodSpec, host mounts, RBAC/cloud IAM, and node patches |
| "Scanning and signing the image is enough to run the agent `privileged`." | Scans/signatures do not justify host permissions or guarantee bug-free code | Combine image provenance with admission, least privilege, and runtime telemetry |
| "Policy YAML exists, so Pods are blocked." | Policy may target wrong namespaces or have exemptions; controller/runtime may differ | Run positive/negative admission tests, check audits and running Pod inventory |
| "Simply turning off `hostNetwork` guarantees the app keeps working." | The app may depend on node loopback, ports, or interfaces | Redesign Services/Ingress or alternative APIs; run regression tests pre-rollout |
| "Deleting a misconfigured Pod resolves the issue." | If the image, tokens, or node were compromised, risk persists across restarts | Preserve evidence, scope impact, revoke credentials, and re-verify the node |

## 17. Deployment and Periodic Review Checklist

- [ ] Inventoried workloads with `hostPID`, `hostIPC`, and `hostNetwork` on **live Pods**, not solely Git manifests.
- [ ] Every `true` flag has a proven use case, owner, scope, approval, and review schedule.
- [ ] Standard business Pods disable all three host flags or keep default `false`.
- [ ] Distinguished **intra-Pod** network sharing from **`hostNetwork`**, and `shareProcessNamespace` from **`hostPID`**.
- [ ] Separately reviewed `privileged`, capabilities, `runAsUser`, seccomp/LSM, `allowPrivilegeEscalation`, `hostPath`, and runtime socket mounts.
- [ ] Audited ServiceAccounts/RBAC/cloud IAM and registry/deploy credentials, since those rights can amplify any foothold.
- [ ] PSA Baseline/Restricted or equivalent admission policies apply to the right namespaces with negative test evidence.
- [ ] Exemptions list is audited; exceptions permit only approved privileges and carry expiration dates.
- [ ] Verified Pod network and `hostNetwork` flows on the **real CNI**, including node-loopback and host firewalls where relevant.
- [ ] Hardened workloads still satisfy business function, service discovery, health checks, and dependencies.
- [ ] Auditing, events, and runtime telemetry detect newly enabled host namespaces, elevated Linux privileges, or abnormal node activity.
- [ ] Response playbook defines isolation, evidence collection, node assessment, credential revocation, and trusted redeployment.
- [ ] Threat model is updated whenever images, kernels, runtimes, PodSpecs, CNIs, node permissions, or admission controls change.

## Conclusion

**Sharing namespaces with the host narrows the isolation boundary between container and node.** `hostPID` widens process visibility; `hostIPC` places the workload into the node's IPC object space; `hostNetwork` lets processes use the node's network stack and loopback. Actual risk still depends on **UIDs, capabilities, seccomp, LSMs, mounts, IAM, assets present on the node, and enforced controls**. Never equate visibility with full host control, yet never treat host namespace sharing as a harmless operational convenience.

In `DEVSECOPS_CONTAINER_SECURITY`, the sound approach is **no host namespace sharing by default**, granting minimal exceptions only for proven needs, securing images and identities, enforcing Pod/Kubernetes policies, testing both admission and live runtime behavior, and maintaining monitoring and response plans. Only with **technical justification, bounded privileges, and verified evidence** can a workload requiring host access be governed responsibly.
