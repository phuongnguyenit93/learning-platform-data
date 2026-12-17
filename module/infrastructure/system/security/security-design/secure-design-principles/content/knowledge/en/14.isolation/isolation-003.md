# Container and Sandbox Boundaries

## Learning Objectives

After this lesson, you can:

1. Explain **isolation boundaries** and the differences among containers, sandboxes, virtual machines, and logical compartments.
2. Analyze Linux mechanisms used to constrain processes: **namespaces, cgroups, capabilities, seccomp, LSMs, user namespaces, and filesystem permissions**.
3. Identify configurations that weaken container boundaries, such as **privileged mode, host namespaces, Docker/container runtime sockets, hostPath, root privileges, and overly broad service accounts**.
4. Design environments for running untrusted tasks (parsing documents, processing images, executing user-submitted code) following **least privilege, secure defaults, defense in depth, and blast-radius limitation**.
5. Evaluate when standard container mechanisms may be insufficient and require hardened sandboxes, specialized isolation runtimes, or virtual machine boundaries.
6. Read illustrative Kubernetes configurations, build positive/negative tests, and document architectural decisions prior to deployment.

## 1. Isolation Does Not Mean Absolutely Impenetrable

Suppose a SaaS allows customers to upload PDF files. A **PDF Renderer** runs in a separate container to read files and generate preview images. Because the container does not share a process with the API, the team concludes: "Malicious files only affect the container; they cannot touch the host or other data."

That conclusion **lacks sufficient evidence**. If the renderer:

- Runs with elevated privileges, or is granted all Linux capabilities.
- Mounts the host filesystem or the container runtime control socket.
- Shares credentials capable of reading all production data and secrets.
- Can connect to the Kubernetes API, metadata service, or control plane with high privileges.
- Lacks limits on CPU, memory, process count, temporary storage, and execution time.
- Can arbitrarily reach internal services or the Internet.

… then merely "being inside a container" only closes off certain access paths and **does not guarantee the incident stays contained within a safe boundary**.

The **isolation** principle is about designing enforceable boundaries so that one process, task, or resource group cannot by default see, control, or consume another group's resources. Boundaries can exist across the OS, runtime, network, identity, data, control plane, and operational workflows.

> **Verification question:** If an attacker controls the code running inside a workload, what can still be read, written, called over the network, consumed, or altered using the workload's **effective permissions**?

A strong boundary must be evaluated assuming an application layer **can fail**. Containers are an important mechanism, not a promise that "malicious code can never escape."

## 2. Distinguishing Containers, Sandboxes, Compartments, and Virtual Machines

| Concept | Primary Function | Boundary/Limitations to Remember |
| --- | --- | --- |
| **Container** | Packages a process and dependencies; applies resource isolation via OS and runtime features | Linux containers normally **share the host kernel**; strength depends on runtime/host configuration |
| **Sandbox** | Environment restricting capabilities of untrusted code or tasks | May be a hardened container, VM, specialized runtime, or multi-layer combination; the word "sandbox" alone does not specify strength |
| **Compartmentalization** | Divides functions, data, and privileges into compartments | Separating service names/repositories while sharing full-privilege credentials does not create enforced isolation |
| **Virtual machine (VM)** | Runs a guest OS/kernel over a virtualization layer | Has a different kernel boundary than standard containers, yet the hypervisor, configs, and shared mounts/networks remain attack surface |
| **MicroVM** | Minimalist VM designed for specialized workloads | Can reduce guest device/OS surface, yet still requires patching and I/O privilege restrictions |
| **Language/runtime sandbox** | Restricts APIs, syscalls, or host functions callable by code | Protection level depends on runtime, bindings, and host-granted permissions |
| **Network segmentation** | Allows only permitted connections between zones | Does not stop a component from abusing valid APIs/credentials granted to it |

### 2.1. Logical Separation Differs from Enforced Isolation

Two separate directories in the same process, two separately named modules, or two containers both mounted with admin secrets **do not independently establish security boundaries**.

Distinguish among:

- **Convention:** developers commit to calling only `findByTenant` or not reading other directories.
- **In-process/OS enforcement:** filesystem permissions, user IDs, seccomp, LSMs, and runtime controls restrict what the process can execute.
- **Out-of-process enforcement:** database roles, Data APIs, KMS, IAM, broker ACLs, and network policies independently verify requests.
- **Kernel/VM isolation:** decides whether untrusted code requires a separate kernel boundary.

Against coding bugs, conventions and service checks help significantly. Against **remote code execution (RCE)** inside a workload, an attacker can bypass in-code conventions and exercise every capability the process actually possesses.

### 2.2. A Container Is Not a Miniature Virtual Machine

Standard Linux containers share the same operating system kernel as the host. Namespaces can provide distinct views of processes, networks, and mounts, but system calls are still handled by the **host kernel**. A kernel/runtime vulnerability or overly broad privilege configuration can render the isolation layer ineffective.

VMs add a boundary between the guest kernel and host/hypervisor, yet **no technology is immune to bugs**. A VM mounted with administrative credentials or given unrestricted internal traffic can still leak data without needing a "VM escape."

## 3. Threat Modeling Before Choosing a Sandbox

You cannot answer "is Docker or microVM more secure?" without stating what needs protection and the assumed adversary.

### 3.1. Identifying Assets and Actors

For a platform processing user-uploaded files:

**Assets:** customer data, documents belonging to other tenants, signing keys, secrets/KMS, internal APIs, other workloads, cluster nodes, control plane, logs, and backups.

**Actors:** malicious file uploaders, authenticated users lacking authorization, compromised integrations, compromised renderer processes, or leaked pipeline accounts.

**Untrusted inputs:** PDF content, images, archives, HTML, embedded URLs, metadata, filenames, and job fields supplied from clients/queues.

**Goal:** if a parser hits a bug leading to RCE, the attacker must **not** by default obtain platform secrets, read other tenants, control the host, or disrupt multiple tenants.

### 3.2. Evaluating Each Boundary

| Boundary | Attack Path to Consider | Protection Evidence |
| --- | --- | --- |
| File → parser | Files causing crashes, resource exhaustion, or parser bugs | Input limits, library updates, process sandbox, and timeouts |
| Process → host | Syscalls, root/capability privileges, mounts, host namespaces | Non-privileged runtime, seccomp/LSM, user namespaces, and testing |
| Container → container | Shared volumes, sockets, IPC, network, or shared accounts | Separated processes/volumes/identities/networks; no broad credential sharing |
| Workload → Kubernetes/control plane | Service account tokens, APIs, and RBAC permissions | Do not mount tokens if unneeded, minimal service account, admission |
| Workload → data | Broadly scoped DB credentials, Data APIs, or object stores | Grants scoped by job/resource/tenant, enforcement at target service |
| Workload → Internet | Exfiltrating data externally via any host | Restricted egress, auditing, functional output protection |
| Workload → host resources | CPU, memory, PIDs, disk, network | Quotas, cgroups, job limits, and observability |
| Pipeline → runtime policy | Deploying manifests that alter security contexts or mount secrets | Reviews, admission, and deploy permissions separated from policy admins |

**Key point:** Stopping "container escape" addresses only one path. A workload holding valid credentials to read all data can cause massive damage **without ever escaping the container**.

## 4. Linux Isolation Mechanisms: Each Layer Solves One Part

### 4.1. Namespaces: Limiting Visibility

| Namespace | What Is Separated? | Limitations / Items to Check |
| --- | --- | --- |
| **PID** | Visible process list and hierarchy | `hostPID` or shared settings remove part of the isolation |
| **Mount** | Filesystem/mount-point view | Bind mounts and `hostPath` can still expose host data inside the container |
| **Network** | Network interfaces, routes, ports, and network namespace | Host networking, broad policies, and open egress still create access paths |
| **IPC** | Certain inter-process communication channels | Shared IPC namespace expands the impact zone |
| **UTS** | Hostname/domainname | Not a layer protecting sensitive data |
| **User** | Mapping user/group IDs between container and host | Requires proper setup; does not automatically block syscall/kernel flaws |
| **Cgroup namespace** | Process view of the cgroup hierarchy | Does not replace actually enforcing resource limits |

Namespaces are **not a comprehensive firewall** and do not verify data access privileges. A container can have its own namespaces while mounting a host directory containing credentials; the process can still see those credentials.

### 4.2. Cgroups: Controlling Resource Consumption

Cgroups support limiting or monitoring resource types such as CPU, memory, and process counts (PIDs), depending on platform/runtime and cgroup version. These limits help reduce impact from hung parsers, excessive process forking, or abnormal memory consumption.

**Note:** CPU and memory limits **do not automatically control** every form of resource exhaustion. Disk I/O, temporary file space, network connections, execution time, concurrent job count, and upload frequency still require separate policies.

### 4.3. Linux Capabilities: Root Privilege Is Not a Single Monolith

Linux divides special privileges into capabilities. Workloads normally **do not need** privileges to modify network configs, mount filesystems, load kernel modules, or administer host processes.

A conservative configuration is to **drop all capabilities** and add back only those truly needed after review. Do not treat `CAP_SYS_ADMIN` as a "convenience privilege" for every workload; it covers a very broad set of privileged operations.

### 4.4. Seccomp: Narrowing the Syscall Surface

Seccomp can filter syscalls permitted from a process. Runtimes/container platforms typically supply a default profile. An appropriate profile can block unneeded kernel operations, yet:

- Not all vulnerabilities lie in blocked syscalls.
- Overly broad profiles or `Unconfined` may fail to impose desired constraints.
- Overly strict custom profiles can break the application, so test against real workloads.
- Permitted syscalls still execute on the shared kernel.

**Do not treat `RuntimeDefault` as sufficient proof** without knowing which profile the runtime and policy actually apply in the real environment.

### 4.5. AppArmor/SELinux and Filesystem Permissions

Linux Security Modules (LSM), such as AppArmor or SELinux, can add policies restricting files, processes, and other behaviors depending on the environment. They add defense when an application is compromised.

At the same time, check:

- Which user/group actually runs the process.
- Which files have read, write, and execute permissions; what data is mounted.
- Whether the root filesystem is read-only.
- Which scratch directories remain writable and have quotas/cleanup.
- Who can write to executables/configs affecting subsequent restarts.

A process running non-root that can still read admin secrets from an over-broadly granted mount **can still leak secrets**.

### 4.6. `no_new_privs` and Privileges on Exec

The **no-new-privileges** mechanism limits a process's ability to gain privileges through paths such as executing setuid binaries. In Kubernetes, `allowPrivilegeEscalation: false` maps to this mechanism on Linux under supported conditions.

This measure does not strip privileges already granted beforehand, and a privileged workload may behave differently. Therefore, combine it with non-root execution, capability drops, and avoiding privileged mode.

## 5. Configurations That Break or Weaken Container Boundaries

| Configuration / Privilege | Why It Is Concerning | Alternative Direction |
| --- | --- | --- |
| `privileged: true` | Grants broad privileges and significantly alters isolation boundaries | Run unprivileged; isolate workloads genuinely needing system operations |
| `hostPID`, `hostIPC`, `hostNetwork` | Shares host namespaces, increasing observation/impact capabilities | Use dedicated namespaces; build separate admin paths if needed |
| Mounting `/var/run/docker.sock` or similar runtime sockets | Can grant runtime control, creating new workloads/mounts with daemon privileges | Do not mount; use separately restricted build/exec service APIs |
| `hostPath` or sensitive bind mounts | Exposes host resources to container processes | Narrow volumes, read-only where possible, avoid mounting host secrets |
| Running root with broad capabilities | Exposes unnecessary privileged operations | Non-root, user namespace/rootless where appropriate, drop capabilities |
| `seccomp: Unconfined` or disabling LSM | Removes syscall/file restriction layers | RuntimeDefault or tested profiles |
| Sharing runtime between untrusted workloads and critical hosts | Shared kernel, shared attack surface | Consider separate worker pools/VMs or specialized sandbox runtimes |
| Service account with cluster-admin permissions | Container RCE can invoke control plane APIs | Minimal service account; omit token mounts unless needed |
| Wide-open network egress | Compromised workload can reach internal/external targets | Egress by need, authenticate at target services |
| Shared credentials/secrets across all workers | One compromised worker affects every component | Separate identities and grants per job/service |

### 5.1. Evaluating "Root in Container" Proportionately

User ID 0 inside a container is **not necessarily** equivalent to full root on the host if namespaces, capabilities, and other boundaries are properly configured. However, it usually grants more capabilities inside the container than a non-root process, and should be restricted.

Conversely, **running non-root is not sufficient on its own** if the container can call the runtime socket, holds a high-privilege Kubernetes token, or mounts host resources. Evaluate **effective privilege**, not just a single `runAsUser` line.

### 5.2. Rootless and User Namespaces

Rootless containers or user namespaces can reduce host-side privilege scope via user/group mapping. They are useful mitigation layers, yet do not create an independent guest kernel, replace resource policies, or stop misuse of valid credentials.

Support, filesystem permission effects, and networking mechanics of rootless/user namespaces vary by runtime and platform. Test compatibility and verify **actual** state instead of inferring from technology names.

## 6. Placing Boundaries Across Network, Identity, and Data

```mermaid
flowchart LR
    U["Client<br/>untrusted file"]
    ING["Upload API<br/>AuthN, AuthZ, size limits"]
    Q["Job Queue<br/>job ID/scope only"]
    SB["Renderer Sandbox<br/>non-root, quota, no host mount"]
    DATA["Data API<br/>per-job/tenant grant"]
    OUT["Output Store<br/>writes permitted results only"]
    IAM["Workload Identity / KMS<br/>narrow privileges"]
    CP["Cluster Control Plane<br/>separately protected"]
    U --> ING --> Q --> SB
    SB -->|"Read permitted input"| DATA
    SB -->|"Write permitted output"| OUT
    SB -. "Limited identity" .-> IAM
    SB -. "Flow blocked by policy" .-> CP
```

This diagram shows **permitted paths and intended blocked paths**; it does not prove the runtime configuration enforces these limits automatically. Each arrow must have an enforceable mechanism: IAM, network, API authorization, quotas, or appropriate policies.

### 6.1. Ingress

Untrusted inputs must pass format, size, count, time-limit, and business-permission checks. A `.pdf` file can still hold arbitrary data or parser-exploiting payloads; extension checks **do not replace a sandbox**.

### 6.2. Egress

File-processing sandboxes rarely need Internet or control-plane access. When needing to fetch inputs or write outputs, allow only designated services/destinations and still check **identity and data scope**.

Default-deny egress helps limit lateral movement and data exfiltration, though explicit rules may be needed for DNS, Data API, or minimal telemetry. Never open `0.0.0.0/0` just because one dependency failed; identify the exact required flow.

### 6.3. Identity

Sandboxes use a **dedicated workload identity** lacking permission to create/modify IAM, Kubernetes RoleBindings, Deployments, secrets, or audit policies. If calling the Kubernetes API is unnecessary, do not automatically mount the service account token into the pod.

### 6.4. Data

Workers should fetch data only under a **job grant** verified outside the sandbox, with appropriate action, resource, tenant, and TTL. Do not give the renderer a DB password capable of reading all data, even if current code only queries one record.

### 6.5. Host and Control Plane

Do not schedule the renderer onto nodes holding assets requiring strong isolation without assessing shared-host/kernel risks. Restrict runtime sockets, host mounts, device access, and any ability to alter the policies protecting the sandbox.

## 7. Example Kubernetes Configuration for a Low-Privilege Worker

The following manifest **illustrates configuration direction** for a Linux-based PDF Renderer. It is not a ready-to-deploy complete config; images, app permissions, network architecture, quotas, and cluster policies must be tested in practice.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pdf-renderer
  namespace: documents
spec:
  replicas: 2
  selector:
    matchLabels:
      app: pdf-renderer
  template:
    metadata:
      labels:
        app: pdf-renderer
    spec:
      serviceAccountName: pdf-renderer
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: renderer
          image: registry.example.invalid/pdf-renderer:reviewed-version
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
              ephemeral-storage: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
              ephemeral-storage: "512Mi"
          volumeMounts:
            - name: scratch
              mountPath: /work
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "256Mi"
```

### 7.1. Meaning and Limitations of Each Setting

| Setting | Meaning | What Is Not Guaranteed |
| --- | --- | --- |
| `runAsNonRoot`, `runAsUser` | Runs process as non-root user | Does not block overly broad credentials or API permissions |
| `allowPrivilegeEscalation: false` | Limits privilege-escalation paths where supported | Does not remove previously granted permissions |
| `capabilities.drop: ALL` | Drops default Linux capabilities | Does not block all syscalls or kernel bugs |
| `seccompProfile: RuntimeDefault` | Uses the runtime's default seccomp profile | Protection strength depends on the runtime and real implementation |
| `readOnlyRootFilesystem` | Reduces ability to write to the image filesystem | Does not make writable volumes read-only |
| `emptyDir.sizeLimit` | Caps scratch capacity via platform mechanisms | Still need cleanup, file-count limits, quotas, and I/O handling |
| Requests/limits | Constrains some resources via scheduler/cgroups | Does not set job timeouts, PID limits, or all I/O limits |
| `automountServiceAccountToken: false` | Prevents automatic mounting of default K8s API token | Does not replace network/IAM policies or other identity controls |

**Points to verify:**

1. The real image supports running as UID/GID 10001, writing temp files to `/work`, and needs no elevated privileges. If it must write elsewhere, adjust the app/volume deliberately rather than disabling read-only rootfs entirely.
2. Images must be identified and verified via supply-chain processes (e.g., immutable digests and source control); `reviewed-version` is purely an illustrative placeholder.
3. Kubelet/container runtime must support seccomp and declared limits; check enforcement status.
4. Bound process/PID counts, processing time, and external resources outside the manifest if risk requires it.
5. CPU/memory/ephemeral-storage values here are **exercise values only**; benchmark with valid and high-load files before choosing.
6. If using `emptyDir.medium: Memory`, that capacity typically counts against memory limits; evaluate total resource cost in design.
7. Neither `privileged`, `hostNetwork`, `hostPID`, `hostIPC`, nor `hostPath` appears here; admission should block deployers from adding disallowed fields.

### 7.2. NetworkPolicy for Renderer Calling Only Data API

The following example selects renderer pods in namespace `documents`, **allows no ingress**, and allows TCP egress only to Data API pods with matching labels in namespace `invoice-data`. The namespace label used is the Kubernetes-managed namespace name label.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: pdf-renderer-allow-data-api
  namespace: documents
spec:
  podSelector:
    matchLabels:
      app: pdf-renderer
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: invoice-data
          podSelector:
            matchLabels:
              app: invoice-data-api
      ports:
        - protocol: TCP
          port: 8443
```

**Do not apply mechanically:** if the renderer needs DNS, object store, or another connection, this policy will cause tasks to fail. Identify valid data paths and grant narrow rules accordingly. NetworkPolicy is enforced when the network plugin supports it, and policies selecting the same pod generally allow the **union of connections** across policies; another policy might widen egress. Inspect all policies and real connectivity.

NetworkPolicy **does not** replace Data API authorization checks; even if the renderer can reach Data API on 8443, it may still read only documents belonging to valid grants.

### 7.3. Pod Security Admission and Organizational Invariants

Kubernetes provides **Pod Security Standards** levels and the **Pod Security Admission** mechanism to restrict dangerous pod configurations per cluster policy. Teams can enforce the `restricted` level where appropriate via admission/policy.

However, having a namespace label or policy rule does not prove actual workloads are constrained:

- Check `enforce` mode versus `audit`/`warn`.
- Account for exemptions, policy versions, resource types, and deployer account permissions.
- Inspect manifests **post-rendering** and direct pod-creation paths outside the pipeline.
- Additional policies may be needed to forbid runtime socket mounts, privileged service accounts, sensitive `hostPath`s, or wide egress.

Deployer accounts must not be able to modify the policies governing themselves or grant themselves admin privileges to bypass admission.

## 8. Sandboxes for Untrusted Data and Code

Choose the isolation level based on **workload trust level**.

### 8.1. Scenario A: Standard Backend, Organization-Controlled Code

The application runs only reviewed code, yet remains exposed to app and dependency bugs. Hardened containers, trusted images, least privilege, network policies, and data-boundary protections may be appropriate after risk assessment.

### 8.2. Scenario B: Parsers Receiving User Documents

PDFs, images, archives, and videos can hold complex structures. Processing workloads need tighter sandboxes:

- File-processing processes separated from APIs holding sessions/admin credentials.
- Inputs copied or retrieved via narrow grants; outputs verified before release.
- No unnecessary secret mounts and no network egress outside purposeful destinations.
- Limits on time, size, process count, CPU, memory, I/O, and scratch capacity.
- Short lifecycles or verified sandbox recreation/state inspection to avoid cross-job contamination.
- Logs and results must not contain raw secrets or out-of-task data.

For highly sensitive data or high adversarial exposure, consider **specialized sandbox runtimes or VMs/microVMs** rather than relying solely on shared-kernel containers.

### 8.3. Scenario C: Executing User-Submitted Code

A grading platform or notebook runner accepts **intentional code** from users, completely different from a parser taking only data. Code can actively probe every API/syscall the environment allows.

Here, **standard containers should not be assumed sufficient**. Evaluate VMs/microVMs or sandbox runtimes built for adversarial code, while also:

- Never injecting cloud credentials, secrets, or host filesystems into the sandbox.
- Never granting arbitrary network egress; if the problem requires Internet access, classify and restrict it explicitly.
- Establishing instance/job isolation so user A cannot read user B's temp files, caches, or results.
- Setting resource and time budgets, cancellation mechanisms, and state cleanup.
- Restricting host APIs and resources passed into the runtime (e.g., WebAssembly host functions).
- Securing the sandbox creation/destruction control path so sandboxes cannot elevate their own privileges.

**Do not rely merely on the word "sandbox" in a library's name.** Ask whether enforcement lives in the kernel, hypervisor, syscall interception, runtime, or merely blocks a few methods inside the app.

## 9. Comparing Execution Boundary Options

| Option | Core Properties | When to Evaluate | Limitations / Trade-offs |
| --- | --- | --- | --- |
| Standard Linux container, hardened | Shared host kernel; namespaces/cgroups/seccomp/LSM | Controlled application workloads and risk-managed parsers | Shared kernel; privilege/host-mount configs are decisive |
| Rootless/user namespace | Reduces host privileges of processes/containers when configured properly | Wanting to limit impact of in-container root | Does not replace data authorization, network, or kernel boundaries |
| Specialized sandbox runtime | Intermediary layer controlling syscalls or execution to reduce direct kernel exposure | Low-trust inputs requiring higher isolation | Syscall compatibility, performance, operations; verify specific runtime |
| VM or microVM | Guest kernel separated from host kernel via virtualization | Adversarial code execution or requiring separate kernel boundary | Startup time, memory overhead, guest/hypervisor patching, and I/O config |
| WebAssembly runtime with narrow host API | Code restricted to capabilities/host functions exposed by runtime | Running plugins/modules in suitable models | Runtime and host bindings can harbor bugs; does not replace external authz |
| OS-level process sandbox | Separates user/process, filesystem, syscalls, and quotas | Small auxiliary functions, specialized workloads | Requires OS-specific policy design and updates |

Products/runtimes like **gVisor** or **Kata Containers** feature isolation architectures distinct from standard Linux containers. Do not choose by name alone: evaluate the specific implementation, syscall path, guest/kernel separation, virtual devices, network, host privileges, and patchability. These techniques **do not stop** a compromised sandbox from misusing valid credentials granted to it.

### 9.1. Choose by Threat Model, Not Feature Checklist

For low-sensitivity internal services, a separate VM per request can bring disproportionate cost and complexity. Conversely, running customer-written code on nodes holding production secrets inside a privileged container is difficult to defend.

Evaluate based on:

1. Is the executed code controlled and reviewed by the organization?
2. Can users actively craft files/code aimed at exploiting the sandbox?
3. How sensitive are the assets neighboring the sandbox?
4. Which syscalls, devices, networks, or filesystems does the workload need?
5. What is the acceptable impact if sandbox escape, host compromise, or DoS occurs?
6. Can the workload be isolated on separate nodes/pools/cloud accounts?
7. Does the operations team have the capacity to patch, test, and recover the chosen boundary?

## 10. Resource Limits Are Part of Isolation

Isolation is often understood as preventing cross-reading of data. Yet one component can cause a widespread outage simply by **consuming shared resources**.

### 10.1. Types of Resource Exhaustion to Consider

| Resource | Impact Without Limits | Controls to Consider |
| --- | --- | --- |
| CPU | Hung parser or extreme computation | CPU quotas, timeouts, and concurrent job limits |
| Memory | OOM impacting worker/node, cache bloat | Memory limits, input size limits, and streaming processing |
| PIDs/processes | Spawning excessive processes or threads | PIDs limits, worker process limits |
| Disk/scratch | Archives/temp files filling the node | Ephemeral storage quotas, size limits, cleanup |
| Disk I/O | I/O contention with other services | I/O controls where feasible, scheduling, and node isolation |
| Network/bandwidth | Outbound spam, bulk transfers, or exfiltration | Network policies, rate limits, quotas, and monitoring |
| Queue/concurrency | One tenant consumes the entire worker pool | Per-tenant concurrency quotas, fair scheduling |
| Time | Stuck job holding secrets/grants long-term | Deadlines, watchdogs, job cancellation, and privilege revocation |

A tiny compressed file or document can expand into massive intermediate data during decompression/rendering. Limiting **upload size** alone is insufficient; limit post-decompression size, page count, nesting depth, and processing cost per file type.

### 10.2. Viewing a PDF Job

Suppose a job is allocated at most 120 seconds, plus memory and scratch aligned with benchmarks. Upon expiration, the system:

1. Terminates or cancels the job via the designed worker mechanism.
2. Reduces/denies further resource access.
3. Cleans up temp files per secure lifecycle, never reusing them across tenants.
4. Logs an appropriate error class without logging file contents or tokens.
5. Bounds retries so a malicious file cannot consume the worker pool indefinitely.

Numbers must come from measurements and system requirements; **there is no universal quota for every file or runtime**.

## 11. Workload Lifecycle: Create, Use, Clean Up, Reuse

A tightly configured sandbox reused across multiple tenants without thorough sanitization can leak data via:

- Temp files remaining from the prior job.
- Parser caches, thumbnails, or old object store keys.
- Unclosed child processes or sockets.
- Tokens/credentials lingering in memory, files, or environment.
- Logs/debug artifacts retained across processing sessions.
- Identity/tenant state inside connection pools.

### 11.1. Lifecycle Options

| Model | Benefits | Risks to Verify |
| --- | --- | --- |
| One sandbox per job | Easy to scope state, revoke, and clean per job | Startup overhead, pooling/scheduling, guaranteeing cleanup |
| Reusable sandbox pool | Reduces latency and cold-start cost | Needs reliable state reset, zero cross-tenant leakage |
| Long-lived multi-job worker | Familiar operations, minimal startups | Requires per-task isolation inside the process or accepting the corresponding risk |
| Per-tenant or per-job VM/microVM | Clearer kernel boundary in some threat models | Image management, boot, patching, networking, and cost |

**Deleting a container does not guarantee deleting all data copies**: centralized logs, object stores, snapshots, volumes, and backups have independent lifecycles. Data cleanup must be designed across those systems.

## 12. Protecting the Sandbox Control Path

An isolation layer loses meaning if an attacker controls the component that **creates and configures the sandbox**.

For example, an API accepts a file and lets the client submit a full Kubernetes Pod manifest. If the user can choose the image, `serviceAccountName`, `hostPath`, `privileged`, or network policy, they control the **security boundary** rather than simply requesting file processing.

Safer design:

1. Clients send only **validated business parameters**: file ID, render purpose, allowed output format.
2. A trusted scheduler picks a **fixed sandbox template** from a reviewed configuration set.
3. Control-plane policy/admission enforces invariants regardless of whether requests come from pipelines or CLI.
4. The sandbox has permission only to fetch the exact input and write the exact output; it cannot arbitrarily create privileged workloads.
5. Deploy accounts cannot alter policies themselves or grant admin rights to bypass checks.
6. All changes to security context, runtime class, service account, volumes, or egress require appropriate review.

This connects directly to **separation of duties** and **open design**: knowing the sandbox template grants no ability to bypass it; permissions to modify the template must be separately protected.

### 12.1. Images and Supply Chain

A sandbox cannot ensure safe execution if the image is altered post-review or downloads untrusted dependencies at runtime. You should:

- Use artifacts built from controlled sources with immutable identifiers (e.g., digests).
- Restrict who can alter images, commands, and environments in production.
- Patch images/parsers/runtimes/kernels to reduce known vulnerabilities.
- Disable package managers or dynamic code downloads inside the sandbox runtime when unneeded.
- Verify libraries, runtime classes, and security policies post-deployment, not just by reading Git manifests.

Do not treat image signatures, vulnerability scans, or code reviews as absolute guarantees; they are distinct risk-reduction layers.

## 13. Handling Errors to Protect the Boundary

| Situation | Typical Safe Response | Pitfall to Avoid |
| --- | --- | --- |
| Pod fails to run as non-root | Fix file/image permissions or redesign volumes, then test | Turning on privileged mode "to make it work" |
| Seccomp/LSM errors on disallowed syscall | Identify genuinely required syscalls; evaluate and update policy deliberately | Switching to `Unconfined` indefinitely |
| NetworkPolicy blocks required Data API | Add narrow rule for exact destination/protocol/port | Opening all ingress/egress |
| Sandbox cannot read secret | Determine whether the secret is needed and grant from proper source | Mounting shared admin credentials |
| Cannot allocate sandbox with required policy | Deny/queue sensitive jobs per policy | Running directly on host without sandbox |
| Cannot verify job grant | Do not return input or publish output | Treating queue `tenantId` as proof |
| Worker runs out of memory/time | Cancel job, record controlled error, clean up, and cap retries | Raising limits infinitely without investigation |
| Sandbox runtime/host has severe vulnerability | Assess impact, patch/isolate, restrict workloads | Assuming containers can never escape |
| Cleanup fails | Quarantine resource/volume, monitored retry, handle per policy | Reusing scratch containing old tenant data |
| Admission controller unavailable to evaluate | Block sensitive changes outside control requirements | Bypassing checks when "infrastructure is slow" |

**Fail securely** does not force shutting down the entire service when the worker sandbox fails. The API can continue serving valid requests or features not needing the sandbox; however, never trade a security boundary for a less secure execution path solely to preserve availability.

## 14. Verifying Isolation Boundaries Through Actual Behavior

Do not simply check that YAML contains `allowPrivilegeEscalation: false` and call it done. Inspect the **actual configuration, effective privileges, and real access paths** of the workload.

### 14.1. Test Matrix

| Group | Test in an Authorized Environment | Expected Result |
| --- | --- | --- |
| **Process identity** | Check UID/GID and filesystem permissions of renderer runtime | Not running as root if policy requires non-root |
| **Privileges** | Check capabilities and no-new-privileges status | No capabilities outside the approved list |
| **Syscall/LSM** | Verify active seccomp/LSM profiles | Enforced per policy, no `Unconfined` outside exceptions |
| **Host isolation** | Inspect final pod/runtime manifest and mount privileges | No disallowed privileged/hostPath/sockets/host namespaces |
| **Filesystem** | Attempt to write to image filesystem parts expected read-only | Denied; only scratch is writable |
| **Data boundary** | Renderer uses invoice A grant to access invoice B | Data API denies |
| **Secret boundary** | Renderer uses its identity to read signing keys / DB admin secrets | Secret Manager / IAM denies |
| **Control plane** | Renderer uses its own identity to alter RBAC/Deployments | Denied; no unnecessary API credentials present |
| **Network egress** | Renderer attempts connection to admin endpoints / non-allowlisted targets | Blocked at network or appropriate API |
| **Resource quota** | Run test input designed to exhaust CPU/memory/scratch | Job is throttled/capped without exhausting node resources |
| **Job lifecycle** | Complete/cancel job and run next job for another tenant | No leakage of temp files, state, or credentials |
| **Policy drift** | Submit manifest altering service account or enabling privileged in test flow | Admission rejects config violating baseline |
| **Positive path** | Render valid PDF with narrow permissions | Succeeds with expected output without broad privileges |

Negative tests must execute with the renderer's **actual identity and configuration** against the Data API, KMS, network, and control plane. A unit test verifying a policy function returns `false` does not prove Kubernetes, IAM, or the database actually denies access.

### 14.2. Checking Configuration from a Managed Cluster

The following commands only read state on a cluster **that the operator is authorized to manage/inspect**; they do not attempt to exploit the system:

```bash
# View actual pods and image/security context.
kubectl -n documents get pods -l app=pdf-renderer -o wide
kubectl -n documents get deployment pdf-renderer -o yaml

# View related NetworkPolicies and ServiceAccounts.
kubectl -n documents get networkpolicies
kubectl -n documents get serviceaccount pdf-renderer -o yaml

# View related events when policies block or pods fail.
kubectl -n documents get events --sort-by=.metadata.creationTimestamp
```

Deployment configurations do not always prove the state of every running container. Combine effective pod specs, runtime/host state, admission policies, and connectivity/authorization probes from appropriate zones. Never use an admin account to "test the renderer's privileges"; doing so yields misleading results due to the different identity.

### 14.3. Testing Configuration Changes

To verify admission adds value, in a test environment submit a manifest containing one **policy-violating** change (e.g., enabling privileged or mounting a forbidden `hostPath`) and verify the request is rejected. No exploit payload or real escape attempt is needed; the goal is proving the system **refuses configurations that weaken boundaries**.

At the same time, include positive tests: policy-compliant manifests still deploy and process files normally. A policy that rejects every workload safely blocks changes yet fails business needs.

## 15. When Is a Sandbox Considered Sufficient?

No checklist proves an "impenetrable sandbox." You can evaluate a **pragmatic level of assurance**:

1. Clearly defined **what must be isolated** and what capabilities the attacker possesses.
2. Kernel, process, filesystem, network, identity, and data boundaries documented with dependencies and owners.
3. Actions inside the sandbox are constrained by policies **outside the untrusted zone** where needed.
4. Patching plans exist for runtime/kernel and mitigations for newly discovered vulnerabilities.
5. Limits and monitoring cover resource exhaustion, processing time, and data access privileges.
6. Negative tests and compromise-response drills exist for the workload.
7. Residual risks documented: data of the active job may be exposed; shared-kernel flaws can still break the boundary; control plane remains a sensitive asset.

If data is highly sensitive, actors actively submit malicious code, or a sandbox escape carries unacceptable consequences, evaluate boundaries **with a separate kernel and infrastructure isolation** rather than merely tuning a shared-host container.

## 16. Practical Exercise: Untrusted File-Processing Sandbox

### 16.1. Current State

A document platform has the pipeline:

```text
Browser -> Upload API -> Queue -> PDF Renderer -> Preview Store

Renderer:
- Runs on the same nodes as APIs and services holding production secrets.
- Container has privileged=true to "avoid library errors."
- Mounts /var/run/docker.sock and a /host-backups directory.
- Shares service account and DB credentials with Document API.
- Can connect to all namespaces, the Internet, and the control plane.
- Has no quotas on time, process count, or scratch disk.
- Worker reuses /tmp across multiple tenants.
- Queue payload carries tenantId/fileId and the worker trusts them directly.

CI/CD:
- Can change serviceAccountName, securityContext, and policies.
```

### 16.2. Requirements

1. Identify at least **eight issues** spanning processes, host, network, identity, data, and resources.
2. Redraw the boundaries: Upload API, Queue/Job Store, Renderer Sandbox, Data API, Output Store, KMS, and Kubernetes control plane.
3. Propose how to **remove privileged mode, Docker socket, host mounts, and shared credentials**; if a function truly needs special privileges, describe splitting it into a controlled specialized service.
4. Design per-job grants with tenant, file ID, action, audience, TTL, and revocation; state where independent checks occur.
5. Choose among hardened containers, specialized sandbox runtimes, or VMs/microVMs for adversarial parsers, explaining trade-offs.
6. Write at least **six negative tests**, one resource test, and two positive tests.
7. Plan rollout, safe fallbacks, drift detection, and response when a compromised worker is detected.

### 16.3. Reference Solution Guidance

**Issues:** privileged mode; mounted runtime socket; host backup mount; shared service account; broad DB credentials; unrestricted egress; no quotas; shared temp files; trusting queue payloads; CI able to alter security boundaries; unassessed co-location with sensitive assets.

**Design:** non-root renderer, capability drops, appropriate seccomp and filesystem; remove host mounts/runtime sockets; node/pool with suitable isolation level; quotas/timeouts and dedicated scratch; restricted NetworkPolicy; dedicated workload identity; job records and grants verified at Data API, reading only valid files and writing scoped outputs. CI cannot alter admission or IAM to bypass checks.

**Negative tests:** cannot read out-of-job documents; cannot access signing keys; cannot alter RBAC; cannot connect to admin API; cannot write host filesystem; cannot use expired grants; privileged manifest rejected; cannot view prior tenant's temp files.

**Resource test:** high-load input is timed out/cancelled within limits while other valid jobs retain budgeted resources.

**Positive tests:** valid PDF renders successfully; properly scoped credentials write exact output without broad DB/admin privileges.

If high-risk adversarial files must be handled, evaluate sandbox runtimes/VMs with appropriate kernel boundaries. Moving to a VM **does not solve** overly broad credentials, because code inside the VM can still use whatever credentials were granted to it.

## 17. Architecture Decision Record Template

```text
ADR-057: Isolating PDF Renderer from Host and Out-of-Job Data

Context:
- User-supplied PDF files are untrusted input.
- Renderer carries parser-bug risks leading to RCE or resource exhaustion.
- Tenants share a data platform and multiple workloads.

Decision:
- Renderer runs in a dedicated sandbox per the approved threat model.
- Do not enable privileged mode, host namespaces, hostPath, or runtime sockets.
- Apply non-root, capability drops, seccomp, filesystem controls, and quotas.
- Worker holds no global DB/admin credentials or signing keys.
- Input/output accessed via Data API using grants scoped by job, tenant,
  resource, and expiration; enforce permissions at the receiving point.
- Egress allowed only to Data API and verified dependencies, never control plane.
- Per-job scratch or verified reset procedure; enforce timeouts/cleanup.
- Admission and RBAC prevent pipelines/workloads from weakening isolation settings.

Options Considered:
- Standard Linux container with hardening.
- Specialized sandbox runtime or VM/microVM for high-risk adversarial files.

Trade-offs:
- Higher scheduling, startup, policy, and runtime/kernel maintenance overhead.
- May require parser adjustments for seccomp, non-root, and read-only rootfs.
- Data API/grant service becomes a dependency requiring fail-secure handling.

Acceptance Tests:
- Renderer cannot access host, admin, secrets, or other tenants' data.
- Wrong-job/tenant, expired, or revoked grants are rejected.
- Runtime rejects manifests violating the baseline.
- CPU/memory/time/scratch limits prevent widespread outages.
- Valid jobs still render and return properly scoped output.

Residual Risks:
- If renderer is compromised while a grant is active, data of the active
  job may be exposed.
- Shared kernel/runtime or control plane compromise could affect multiple
  sandboxes; requires patching, monitoring, and incident response.
```

## 18. Pre-Deployment Review Checklist

- [ ] Identified untrusted input/code types and assets needing protection if workload is compromised.
- [ ] Distinguished container/process isolation, sandbox runtimes, network/data isolation, and VM boundaries.
- [ ] Known whether workload shares kernel, host, devices, or runtime sockets with sensitive assets.
- [ ] No privileged mode, host namespaces, sensitive `hostPath`, or runtime sockets outside evaluated exceptions.
- [ ] Workload runs non-root where appropriate, minimal capabilities, no-new-privileges, and verified seccomp/LSM.
- [ ] Read-only root filesystem and bounded/cleaned writable areas per policy where feasible.
- [ ] CPU, memory, PIDs, scratch, job timeouts, concurrency, and queue limits configured per threat model.
- [ ] Dedicated workload identity; unnecessary tokens/secrets not automatically mounted.
- [ ] Workload cannot alter IAM/RBAC, admission, image policies, or its own protection configs.
- [ ] Network ingress/egress restricted by default, all required dependencies tested.
- [ ] Data API/repository enforces grants by job, resource, and tenant independently of sandbox code.
- [ ] Do not trust queue payloads, filenames, or client-sent `tenantId` as authorization evidence.
- [ ] Caches, temp files, volumes, outputs, and logs do not leak data across jobs/tenants.
- [ ] Evaluated VM/microVM or specialized sandbox if workload executes adversarial code.
- [ ] Update process exists for images, parsers, runtimes, host kernels, and new vulnerabilities.
- [ ] Admission and reviews exist for changes to security context, runtime class, service account, and volume mounts.
- [ ] Verified effective policies post-deployment, including special privileges and all related network policies.
- [ ] Ran negative tests using the workload's **real** identity against Data API, KMS, network, and cluster.
- [ ] Tested resource exhaustion, job cancellation, cleanup, and controlled recovery.
- [ ] Documented trade-offs, shared dependencies, residual risks, and incident-response plans in an ADR.

## 19. Self-Assessment Questions

1. Why is a standard Linux container not equivalent to a VM with its own guest kernel?
2. How do namespaces, cgroups, capabilities, seccomp, and LSMs address distinct risks?
3. Does running non-root guarantee a container cannot read admin secrets mounted inside that container?
4. Why can mounting the Docker/container runtime socket weaken boundaries even if the application never directly calls Docker?
5. Why does a default-deny NetworkPolicy not replace Data API AuthZ?
6. If a worker has a grant to read a single document, what risks can RCE inside the worker still cause?
7. When should you evaluate a specialized sandbox runtime or VM/microVM instead of relying solely on containers?
8. Why does `RuntimeDefault` not mean every container receives identical seccomp protection?
9. Which resources beyond CPU and memory need limits to mitigate DoS from malicious files?
10. If CI can arbitrarily edit `securityContext` and `serviceAccountName`, which trust boundary is weakened?
11. Why can temp files shared across jobs of different tenants pose an isolation issue?
12. How would you test to prove a renderer cannot read secrets, modify RBAC, or access out-of-job documents?

**Conclusion:** **Container and sandbox boundaries are boundaries that must be enforced and verified, not labels that guarantee safety.** Containers normally share a kernel; combine namespaces, resource limits, non-root/capabilities, seccomp/LSM, networking, identity, and data permissions. When processing untrusted inputs or code, pick a sandbox level suited to the threat model, assume the workload can be compromised, limit blast radius, and protect the control plane as well. Least privilege, secure defaults, defense in depth, and negative testing turn the idea of isolation into an architectural decision that can be evaluated prior to deployment.
