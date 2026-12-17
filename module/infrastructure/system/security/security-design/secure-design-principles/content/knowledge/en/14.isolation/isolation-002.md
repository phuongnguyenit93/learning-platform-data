# Process Isolation: Isolating Processes in Secure System Design

## 1. What Problem Does Process Isolation Solve?

**Process isolation** is how the operating system and application architecture restrict one process from accessing the memory, resources, and privileges of another process. The security goal is that if one component fails or is compromised, an attacker **does not by default control** the remaining components, other tenants' data, or the entire host.

A service processing customer-uploaded files is a classic example. Files may contain malformed structures that trigger bugs in image-decoding or document-conversion libraries. If the processor runs **in the same process** as the API, shares secret keys, and has access to the production database, a parser bug can directly impact those assets. Moving the task into a process with very narrow privileges, placed in a controlled environment, helps bound the scope of damage.

However, **creating a separate process does not automatically make it a secure sandbox**. Two processes may still run under the same OS identity, read the same directories, share the same network, or both have access to secrets. In that case, a boundary exists technically, yet fails to protect the required assets.

In the **Secure Design Principles** module, process isolation is applied together with:

- **Least privilege:** each process has only the identity, system calls, files, network, and resources it needs.
- **Secure by default:** new tasks do not automatically receive root privileges, global network access, or mounts to sensitive data.
- **Defense in depth:** combine OS memory protection with file permissions, system policies, network controls, and business authorization.
- **Fail securely:** when a sandbox, policy, or verification step fails, do not fall back to running the task with broader privileges.
- **Attack surface reduction:** processes handling untrusted data do not reach infrastructure control APIs or unrelated secrets.
- **Trust boundary analysis:** identify boundaries between external requests, low-privilege processes, and high-privilege components.

After this lesson, learners can identify **effective isolation boundaries**, choose an isolation level per threat model, design a safer worker, and write verification tests before deployment.

## 2. What Does the Operating System Isolate for a Process?

A *process* is an execution entity with a virtual address space, execution context, resource tables such as file descriptors, and OS-managed identity/privileges. Specific details depend on the OS and process creation mechanism.

### 2.1. Address Space and Memory Protection

In modern operating systems, memory-management hardware and the kernel normally prevent a user-space process from arbitrarily reading/writing another process's memory. Unauthorized memory access is blocked by the corresponding protection mechanism. **That is a foundational boundary**, though exceptions exist based on privileges and OS mechanisms: debugging, tracing, intentional shared memory, file mappings, kernel exploits, or improper permission configurations can open additional access paths.

**Do not conclude:** "Two processes with different PIDs definitely cannot affect each other." Processes can still share access to filesystems, IPC, networks, databases, and high-privilege services if permitted.

### 2.2. User Space, Kernel Space, and System Privileges

The kernel is responsible for scheduling, granting device access, managing memory, and enforcing security policies. A user-space process wanting to open a file, access a socket, or spawn another process must use the corresponding OS interfaces.

The boundary between **user space and kernel** matters because many forms of container isolation still **share the same host kernel**. A kernel bug or an overly permissive configuration can cross process/container boundaries. Isolation is a **blast-radius reduction** measure, not an absolute guarantee that sandbox escape is impossible.

### 2.3. Identity and Resource Access Privileges

On POSIX systems, processes typically have user/group identities along with additional privilege mechanisms; on Windows, they have access tokens, integrity levels, and corresponding access-control objects. The kernel uses those attributes to decide which operations are allowed.

If two processes run under the same service account with permission to read all secrets, separating PIDs **does not actually reduce privilege over secrets**. To achieve the goal, you must separate **identities, permissions, data zones, and permitted execution sources** proportionally to the risk level.

## 3. Distinguishing Processes, Threads, Containers, and VMs

These concepts are related but offer different protection boundaries:

| Mechanism | Nature | Benefits | Key Security Limitations |
|---|---|---|---|
| **Thread** | Execution flows within the same process, typically sharing an address space | Fast communication, low overhead | Not an appropriate memory protection boundary for untrusted code |
| **Process** | Separate address space and OS-managed access privileges | Bounds memory faults, crashes, and certain privileges | May still share user, filesystem, network, kernel, and secrets |
| **Container** | Group of processes with OS-level isolation mechanisms, typically using namespaces/cgroups and other controls | Environment packaging, privilege reduction, and resource limits | Usually shares host kernel; privileged mode or wrong mounts can break the boundary |
| **Virtual machine (VM)** | Guest OS running over a virtualization layer with its own guest kernel | Different boundary from kernel-sharing containers; can be stronger for untrusted workloads | Hypervisor, virtual devices, host integrations, and configuration remain in the threat model |
| **MicroVM / specialized sandbox** | Minimal VM or hardened isolation runtime | Balances isolation level and overhead for certain workloads | Must evaluate implementation, patching, host privileges, and practical limits |

**A container is not synonymous with a VM**, and a product named "sandbox" does not automatically prove an appropriate boundary. Choose technology based on **what happens if code inside the process is compromised**, who the potential attacker is, which assets must be kept out of reach, and what damage is acceptable.

### 3.1. Separating Processes Does Not Replace Business Authorization

For example, a worker and an API sit in two separate processes, yet the worker has permission to read all invoices. If the API accepts a client-supplied `tenant_id` and forwards it to the worker, a caller can still cause the worker to read another tenant's data. This is a **confused deputy** risk: a high-privilege component is manipulated into acting beyond the requester's authority.

Therefore, you must check **subject–action–resource–context** on the business path while simultaneously restricting the **process's execution capabilities** at the OS layer.

## 4. Threat Model for Process Isolation

Before designing isolation, clearly define:

1. **Untrusted actors:** file uploaders, API users, integration partners, developers running plugins, or third-party workloads?
2. **Untrusted data or code:** image files, documents, archives, scripts, plugins, URLs to fetch, queue messages?
3. **Assets to protect:** secrets, sessions, databases, object storage, other tenants' data, host, internal network, service availability?
4. **Attacker capabilities:** crafting malformed inputs, crashing parsers, controlling runtime parameters, exploiting in-process bugs, flooding jobs?
5. **Expected trust boundaries:** API → job queue → sandbox worker → result store; worker → kernel/host; worker → network; worker → data?
6. **Acceptable failure scope:** corrupting a single job vs. disrupting multiple tenants; requiring data revocation or key rotation if the worker is compromised?

### 4.1. A Trust Boundary Diagram

~~~mermaid
flowchart LR
    U["Low-trust client"] -->|"File / job request"| API["Public API: auth, scope, quota"]
    API --> JOB[("Job store: metadata, state, input digest")]
    JOB --> W["Sandbox worker<br/>minimal identity and privileges"]
    W --> IN[("Input staging<br/>job data only")]
    W --> OUT[("Result staging<br/>job scope")]
    API --> DL["Download API: authorize"]
    DL --> OUT
    W -.->|"Denied by policy"| N["Internal network, metadata, control plane"]
    W -.->|"Denied by policy"| S["Secrets, host filesystem, other tenants"]
~~~

**Dashed lines are prohibition goals**, not proof that network policies already block them. The design must tie each requirement to effective controls and negative tests.

### 4.2. Ways One Process Can Affect Another Process

| Impact Path | Questions to Ask | Example Controls |
|---|---|---|
| **Memory/IPC** | Can the worker attach a debugger or share memory with sensitive processes? | Separate identities, restrict tracing and unnecessary IPC |
| **File/volume** | Can the worker see secrets, admin sockets, or other tenants' files? | Minimal mounts, read-only, OS permissions, per-job volumes |
| **Network** | Can the worker reach databases, control plane, or metadata endpoints? | Default-deny egress, allow only required destinations, service identity |
| **Process/control** | Can the worker kill, signal, spawn processes, or escalate privileges? | OS permissions, capabilities, seccomp, LSM policies, PID limits |
| **Resource exhaustion** | Can a job exhaust RAM, CPU, disk, file descriptors, or process slots? | Quotas and cgroup/resource limits, timeouts, backpressure |
| **Credentials** | Are long-lived tokens/secrets, cloud keys, or root accounts present in the runtime? | Omit unless needed; short-lived, narrow-scoped tokens |
| **Shared kernel** | Does a low-trust workload pose host risk through the kernel? | Hardening, patching; consider VM/microVM for high risk |
| **Data/results** | Could outputs exploit viewers or leak data? | Validate results, authorize downloads, never trust sandbox outputs |

## 5. Practical Control Layers on Linux

For many cloud and container platforms, understanding Linux mechanisms helps avoid a **false sense of security**. A single control alone is rarely enough.

### 5.1. Separating Users/Groups and Restricting Privileges

A file-conversion process does not need to run as `root` or under a shared account with data-admin privileges. Use a dedicated unprivileged user for the workload; restrict groups, file permissions, and operations on other processes.

**Note:** Different UIDs do not guarantee full isolation if mounts expose shared data, ACLs are broad, or services expose high-privilege socket APIs. Effective permissions must be verified in the **running environment**, not merely from config files.

### 5.2. Namespaces: Limiting Visibility and Scope

Linux namespaces can isolate resource views such as:

- **Mount:** how a process sees the filesystem and mount points.
- **PID:** how processes see the process list.
- **Network:** network stack, interfaces, routes, and certain network resources.
- **User:** UID/GID mapping between the isolated environment and the host in supported configurations.
- **IPC/UTS/cgroup/time:** corresponding parts of system state.

Namespaces do not automatically create a complete **policy for every action**. For instance, a network namespace has its own interfaces yet can still be routed to sensitive networks; a mount namespace can still contain a dangerous host directory if mounted in.

### 5.3. Cgroups: Limiting Resources, Not a Data Authorization Mechanism

**Control groups (cgroups)** help limit or track CPU, memory, process counts, and other resources supported by the config/kernel. They help prevent one workload from exhausting shared resources.

**Cgroups do not verify which invoices a user may read**, nor do they replace syscall filtering, filesystem permissions, or network isolation. Resource limits must also be set for **disk/ephemeral storage, job counts, and processing time** at appropriate layers.

### 5.4. Seccomp: Narrowing Permitted Syscalls

**Seccomp** can restrict which syscalls a process is allowed to invoke. In container systems, the default runtime profile is usually an improvement over `Unconfined`, though actual protection depends on the specific profile.

Use a profile suited to the workload and test with real libraries. Blocking needed syscalls breaks the application; allowing too broadly weakens the restriction. **Seccomp does not replace content validation or object authorization**, and it should never be claimed that seccomp alone prevents all container escapes.

### 5.5. Linux Capabilities and `no_new_privs`

The kernel splits certain root privileges into **capabilities**. A file-processing worker typically does not need capabilities for network administration, mounting, or system control. Dropping capabilities limits impact if the process is compromised.

`no_new_privs` helps block certain paths for gaining extra privileges upon program execution; in Kubernetes, the corresponding intent can be expressed via `allowPrivilegeEscalation: false` where applicable. Behavior must be verified against the actual kernel/runtime and platform exceptions.

### 5.6. LSM: AppArmor, SELinux, and Mandatory Access Control

**Linux Security Modules (LSM)** such as AppArmor/SELinux can impose additional rules on processes, files, and certain system actions. Effectiveness depends on version, profile, and runtime integration.

Never simply write "AppArmor enabled" or "SELinux enabled" and conclude the worker is properly constrained. You must verify the **actually attached profile**, enforcing mode, and results of blocked-access tests.

### 5.7. Combining Layers Instead of Relying on One Flag

Example design principles for an image-processing worker:

~~~text
RUN AS: unprivileged identity dedicated to the workload.
FILESYSTEM: read-only root; quota-bounded scratch directory containing only the job.
NETWORK: no default egress; open only required business destinations.
SYSCALLS: appropriate seccomp profile; do not run unconfined unless required.
CAPABILITIES: drop all unnecessary capabilities.
SECRETS: do not mount production tokens/keys unless the worker needs them.
RESOURCES: CPU, memory, time, disk, process count, and job count all bounded.
RESULTS: treat output as untrusted; validate before use.
~~~

These are **design objectives**, not self-enforcing configurations. Each line must be tied to actual enforcement and verified in the target environment.

## 6. Architecture Example: Separating Untrusted File Processing from the API

### 6.1. Risky Initial Design

A SaaS receives customer image files. The API handles login, reads billing data, and stores secrets. On upload, the API directly invokes an image-processing library in the **same process**, using the application's filesystem and IAM.

If the library hits a bug on attacker-controlled input:

- The API can crash, affecting all users.
- Exploited code shares the API's privileges to read secrets, databases, and files.
- Heavy tasks can tie up CPU/RAM, degrading availability.
- An output-creation bug can write to unintended directories if paths are uncontrolled.

### 6.2. Redesign with Least-Privilege Boundaries

1. The API authenticates the sender and enforces quotas, sizes, file types, and job-creation permissions.
2. The API writes data to private staging, creating a `job_id`, tenant/resource scope, and input version/digest.
3. The worker runs in **an isolated environment** with permission to read only the input and write only the output, receiving no API secrets.
4. The worker processes within CPU/RAM/time/disk limits; no network egress if unneeded.
5. Results are validated before publishing; downloaders must pass per-job/tenant authorization checks.
6. When the worker fails, the system marks the job failed and cleans up the environment; **never retry as a root process**.

~~~mermaid
sequenceDiagram
    participant U as Customer
    participant A as Scope-limited API
    participant J as Job store
    participant W as Process/sandbox worker
    participant S as Storage
    U->>A: Upload file and request processing
    A->>A: Auth + quota + tenant scope
    A->>S: Store private, immutable/versioned input
    A->>J: Create job with input digest and permissions
    J-->>W: Job ID and minimal metadata
    W->>J: Verify job, state, authority source
    W->>S: Read input within permitted scope
    W->>W: Convert within resource limits
    W->>S: Write output to restricted location
    W->>J: Clear result or failure
    U->>A: Download(job_id)
    A->>A: Check current download permission
    A-->>U: Permitted output
~~~

**Do not over-trust output.** If the worker is compromised, it may attempt to generate dangerous files or forged metadata. The API must never accept `role=admin`, `tenant=B`, or arbitrary paths from worker output as new authority.

### 6.3. Process Isolation, Sandbox Workers, and Shared Services

There are several options:

- **Separate process, dedicated host user:** suitable for low-risk data if the system tightly controls permissions, files, and network; assurances may be narrower when running actively malicious input.
- **Hardened container:** better runtime and resource isolation than running the library inside the API, though typically sharing the kernel.
- **Per-job or trust-group VM/microVM:** should be considered when running untrusted code, third-party plugins, or data with high parser-exploitation threat.

There is no single "best" choice for every system. Weigh sandbox-escape risk, startup latency, throughput, cleanup capability, and tenant separation needs together.

## 7. Illustrative Kubernetes Configuration for a Low-Privilege Worker

The example below illustrates several **security context settings and resource limits**. It is not a complete production manifest and does not by itself establish network isolation or all host protections.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: media-conversion-example
  namespace: media-sandbox
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: converter
          image: example.invalid/media-converter@sha256:REPLACE_WITH_APPROVED_DIGEST
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
              ephemeral-storage: "256Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
              ephemeral-storage: "512Mi"
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "128Mi"
~~~

**Important when applying:**

- `example.invalid` and the digest above are **placeholders**, not a pullable, runnable image. Replace with an approved, supply-chain-managed image and deploy/test in practice.
- Input/output mounts are omitted from this example: you must design a per-job file delivery mechanism **without granting access to buckets or out-of-scope tenants**.
- `readOnlyRootFilesystem` combined with `emptyDir` allows a scratch area; it does not mean all data is read-only. `emptyDir` shares the Pod's lifecycle and requires permission/space controls.
- `runAsNonRoot` and a fixed UID do not prove the runtime enforces all limits, but are an important privilege-reduction step. The image must support reading/writing as this user.
- `RuntimeDefault` depends on the runtime; you must verify seccomp is effectively applied in the cluster.
- Do not attach `hostPath`, the Docker socket, service account tokens, host PID/network, or privileged mode to the worker without separate justification and review.
- You must configure **NetworkPolicy/egress enforcement, admission control, quotas, registry controls, node hardening**, and other measures per the real environment. A NetworkPolicy only takes effect when the network/CNI implementation supports its enforcement.
- `activeDeadlineSeconds` caps Job lifetime, but application-level rules are still needed for failed jobs, input/output cleanup, backoff, and idempotency.

### 7.1. Example Egress-Blocking Objective

If the worker needs no network access, the ideal policy is **zero egress traffic** from worker Pods matching managed labels. In Kubernetes, an example deny-all egress NetworkPolicy is:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: sandbox-worker-deny-egress
  namespace: media-sandbox
spec:
  podSelector:
    matchLabels:
      app: media-converter
  policyTypes:
    - Egress
  egress: []
~~~

This policy **selects only Pods labeled `app: media-converter`**, so the Job template must set that label when deployed. In Kubernetes, co-applicable policies combine additively as a union of allowed rules; verify whether **other policies** open egress for the Pod, and test against the actual CNI/cluster. If the application needs to call storage, replace deny-all with a **verified minimal egress policy**; never open the entire Internet for operational convenience.

### 7.2. Risks from Cluster Control Privileges

If a process has credentials to call the Kubernetes API or create privileged Pods, a bug in the worker can break out of the container. Restrict service accounts, RBAC, admission, and secret read access. **Never mount runtime/container sockets or host directories containing secrets into a container processing untrusted data.**

## 8. Filesystem Isolation: Inputs, Outputs, and Paths

A process can be attacked through **file paths** and mount configurations even without kernel vulnerabilities.

### 8.1. Expose Only Required Job Files Inside the Sandbox

A worker for job A must not see:

- Shared secret stores, SSH keys, cloud credentials, or production API configs.
- Tenant B's upload directories or unrelated database snapshots.
- Host admin sockets, privileged devices, or files containing cluster tokens.
- Output paths of other jobs whose permissions have not been verified.

Use per-job input staging, minimal read permissions, read-only root filesystems where feasible, and dedicated scratch space. Ensure input files **cannot be altered after validation** via versioning/digests and an appropriate storage model.

### 8.2. Defending Against Path Traversal, Symlinks, and Races

An archive containing paths like `../../etc/...` or symlinks pointing outside the staging area can be abused to read/write outside the intended scope if the extractor lacks checks. Validate paths after canonicalization, handle symlinks/hardlinks per policy, enforce an extraction root, set file limits, and use appropriate filesystem APIs to prevent races when opening files.

**Filtering `../` strings alone is insufficient** due to encodings, absolute paths, symlinks, and platform differences. Mount/filesystem mechanisms and OS permissions serve as a containment layer if parser code makes a mistake.

### 8.3. Cleaning Up Data Between Jobs

If the same process or container handles multiple jobs, temp files, caches, environment variables, credentials, and application state may be reused. For sensitive cross-tenant data, consider **one sandbox per job** or a verified reset/cleanup policy.

Deleting a file in the application does not mean **secure deletion across all storage types**; retention risks and requirements must be addressed separately. The goal here is **preventing a subsequent job from accessing leftover data from a prior job**.

## 9. Network and IPC Isolation

A process lacking direct database read permission can still reach the **internal network** if outbound sockets are unrestricted. When compromised, it may attempt to:

- Connect to metadata services or infrastructure management APIs.
- Call internal services that trust only IP/subnet.
- Access databases/caches/brokers using available credentials.
- Exfiltrate sensitive data externally if Internet egress is available.

### 9.1. Establish Deny-by-Default for Egress

The design should answer:

1. Does the worker actually need network access?
2. If so, what **specific destinations** (hostnames/services/IPs) and protocols are required?
3. What is the workload identity allowed to do at the destination service?
4. Are there bypass paths via proxies, DNS, IPv6, or other network namespaces?
5. When network policy cannot be applied, is the workload blocked or allowed to run unrestricted?

An application-level domain allowlist may not stop direct IP connections or SSRF; enforce at the network/OS layer matching the threat model. If a policy relies solely on IPs, manage address changes and verify actual destinations.

### 9.2. IPC Can Be a Privilege Escalation Path

Unix domain sockets, shared memory, pipes, message queues, and other IPC mechanisms are inter-process communication channels. If a worker can reach a **high-privilege admin socket**, blocking TCP still fails to isolate privileges. Specify which IPC interfaces are allowed; check caller identity and permissions at the receiving service rather than treating socket reachability as permission for every action.

### 9.3. Do Not Share Unnecessary Credentials

A worker that only needs to take input and return output **must not** carry main API tokens or credentials for all customers. If credentials are needed to read objects, use an appropriately scoped and time-bounded identity/delegation; still enforce per-resource authorization on the business path.

## 10. Isolation and Multi-Tenancy: Avoid Misplaced Trust in Namespaces

A multi-tenant application may share a worker pool. **Namespaces**, **containers**, or **processes** can reduce mutual impact, but **do not automatically guarantee business authorization**.

| Issue | Risk | Appropriate Design |
| --- | --- | --- |
| Workers share one IAM role reading all storage | One compromised worker reads multiple tenants | Partition identities/scopes; use short-lived credentials where appropriate |
| Job input claims `tenant_id=B` | Tenant A tricks worker into processing B | Take tenant from verified job record and real ownership |
| Shared cache/temp | Subsequent job sees prior job's output/state | Separate scratch space, verify results, and clear state |
| Tenant A submits many CPU-heavy jobs | Tenant B suffers degraded performance | Per-tenant quotas and fair scheduling; resource limits |
| One Pod has multiple containers and shared volumes | Low-privilege container reads sidecar's data | Treat Pod/volumes/identity as one effective trust boundary |
| Running arbitrary customer code on the same host | Higher risk of kernel/host breakout | Consider VM/microVM and stronger host isolation |

### 10.1. When Stronger Isolation Than Process/Container Is Needed

If the product lets customers **run scripts, plugins, notebooks, or self-uploaded binaries**, the threat model differs completely from an image-processing API using vetted libraries. Users may actively probe for sandbox vulnerabilities. That may require:

- Independent VMs/microVMs per job, tenant, or trust group.
- Restricting network, files, metadata, and credentials even inside the guest.
- Minimal, patched guest OS/images with separated host privileges and monitoring.
- Evaluating host/hypervisor sharing, performance, cost, and escape behavior.

Choosing a VM does not replace job authentication and data authorization. If a VM holds a token able to read every bucket, guest isolation **does not prevent data leakage through allowed APIs**.

## 11. Fail Securely and Process Lifecycle Handling

Process isolation design must account for **startup, execution, crash, timeout, kill, retry, and cleanup**.

### 11.1. Controlled Job State Transitions

~~~mermaid
flowchart TD
    A["PENDING: verified input"] --> B["ALLOCATING: isolated environment"]
    B -->|"Valid sandbox"| C["RUNNING: limited privileges and resources"]
    B -->|"Failed to allocate sandbox"| E["FAILED: no broad-privilege fallback"]
    C -->|"Valid result"| D["COMPLETED: scoped output and audit"]
    C -->|"Timeout, crash, policy violation"| F["FAILED/QUARANTINED"]
    C -->|"Valid cancellation"| G["CANCELLED"]
    D --> H["CLEANUP"]
    E --> H
    F --> H
    G --> H
~~~

Transitions must be explicitly defined. A cancelled request must not revert to `RUNNING` due to queue replay; two workers must not produce duplicate unintended side effects. These states belong to the **application workflow** and do not arise automatically from OS isolation.

### 11.2. No Fallback to a Less Protected Environment

Severe mistake:

~~~python
# UNSAFE — anti-pattern example.
try:
    run_in_sandbox(job)
except SandboxUnavailable:
    run_directly_on_api_host(job)  # Nullifies the protection boundary.
~~~

A safer design-level approach:

~~~python
def execute_job(job):
    environment = sandbox_allocator.create_restricted(job)
    if environment is None or not environment.policy_verified:
        audit.record("sandbox_unavailable", job.id)
        mark_retryable_failure(job.id)
        return

    result = environment.run_with_limits(job)
    verify_and_record_result(job, result)
~~~

The snippet above is pseudocode: `policy_verified` must be backed by effective configuration and appropriate evidence, not a boolean asserted by the job. Concurrency state, transactions, idempotency, and resource cleanup must be handled in real implementations.

### 11.3. Crashes, System Signals, and Cleanup

When a process is killed due to OOM, timeout, or seccomp violation:

- Record the appropriate failure state/reason; never mark a job successful merely because the queue message was received.
- Treat partial outputs as unverified data; never publish partial files.
- Revoke temporary credentials, release volumes/scratch, and clean up pods/containers as needed.
- Apply bounded retries, backoff, and idempotency; malicious data must not cause infinite retry loops.
- Trigger alerts if crash or policy-violation rates spike abnormally.

Do not rely on an in-application `finally` block as the **sole cleanup mechanism**; a process can be killed without executing in-code cleanup. Independent lifecycle controllers/TTLs or cleanup services are required.

## 12. Protecting Against Resource Abuse

Process isolation protects **availability** when resources are properly bounded. A job may fail to read data yet still exhaust a node's RAM or disk.

| Resource Type | Risk Example | Required Control |
|---|---|---|
| CPU | File/computation causing long loops | CPU limits, timeouts, per-tenant quotas |
| RAM | Parser builds oversized structures, decompression bombs | Memory limits, max input/output, OOM testing |
| Disk / ephemeral storage | Creating many temp files or unbounded outputs | Ephemeral storage quotas, volume limits, cleanup |
| Process/thread count | Forking/spawning many child processes | PID/process limits, subprocess restrictions |
| File descriptors | Opening many sockets/files | FD limits, concurrency limits |
| Network | Fetching arbitrary URLs, high-volume transfers | Egress policy, timeouts, byte limits |
| Queues | One tenant saturates the worker pool | Per-tenant quotas, backpressure, fair scheduling |
| Logging | Infinite log writes or logging secrets | Rate limits, redaction, volume and read-access limits |

**Resource limits do not replace authentication or privilege isolation.** They mitigate only one class of impact. At the same time, setting limits too low can cause legitimate workloads to fail repeatedly; benchmark, observe, and tune against real data without opening privileges.

## 13. Security Invariants to Prove

A **security invariant** is a property that must remain true across APIs, workers, containers, queues, restarts, and failures.

| ID | Invariant | Verification Test |
|---|---|---|
| PI-01 | Untrusted code/files do not run with the same privileges as sensitive APIs/secrets | Inspect runtime identity, verify access to secrets |
| PI-02 | Low-privilege process cannot read/write filesystems or data outside scope | Test access to mounts/volumes outside the job |
| PI-03 | Process cannot escalate privileges or control the host per policy | Inspect effective UID/capabilities, seccomp/LSM |
| PI-04 | Network/IPC to unauthorized services is blocked | Test egress, admin sockets, and metadata endpoints |
| PI-05 | Worker has no credentials or business permissions beyond its task | Review IAM, test out-of-scope tenants/objects |
| PI-06 | A malicious job cannot exhaust resources past configured limits | Test CPU/RAM/disk/child processes and quotas |
| PI-07 | Output from the sandbox does not automatically become authority or trusted data | Test forged metadata, abnormal paths, and download permissions |
| PI-08 | Do not start a job if mandatory isolation controls are not in effect | Test policy/runtime unavailability, admission failure |
| PI-09 | Crashes/timeouts/retries do not leave runaway tasks or duplicate side effects | Kill/restart/replay tests |
| PI-10 | Data from a prior job/tenant cannot be read by a subsequent job | Test worker/scratch reuse, cleanup, and caching |
| PI-11 | Deployment/rollback configurations do not silently drop isolation | Test admission, runtime manifests, host mounts |
| PI-12 | Any exceptions such as privileged mode or network egress are reviewed and scoped | Policy-as-code, audit exception grants |

Invariants cannot be confirmed solely by calling something "isolated worker" or inspecting a YAML manifest; you must verify the **effective runtime** and actual test results.

## 14. Process Isolation Test Suite

### 14.1. Recommended Test Matrix

| Test ID | Scenario | Expected Result |
|---|---|---|
| T01 | Worker processes valid input within limits | Job completes, creating only permitted output |
| T02 | Worker attempts to read secrets/API configs outside the job | OS/runtime denies, no secrets leaked |
| T03 | Worker attempts to read another job's scratch/output | Disallowed per the chosen isolation model |
| T04 | Worker attempts to write to root filesystem when policy is read-only | Blocked, system files unchanged |
| T05 | Worker attempts to use root/ungranted capabilities | Unsuccessful; effective privileges match baseline |
| T06 | Worker attempts a policy-forbidden syscall (in a safe test environment) | Denied by seccomp/LSM, no policy bypass |
| T07 | Worker attempts to reach unauthorized internal network/metadata targets | Connection fails; verified from actual network |
| T08 | Worker calls permitted business service | Only valid actions/scopes execute |
| T09 | Worker spawns many processes or consumes CPU/RAM past limits | Throttled or terminated without crashing node beyond design bounds |
| T10 | Malformed input crashes the parser | Only the corresponding job fails; API keeps serving |
| T11 | Two tenants submit heavy jobs concurrently | Quotas/isolation maintain service levels per policy |
| T12 | Worker is killed after writing temporary output | Unverified output is not published; proper cleanup/retry |
| T13 | Queue replays an already COMPLETED job | Side effects do not execute a second time |
| T14 | Sandbox allocator fails or profile is missing | Does not run directly on host with broad privileges |
| T15 | Runtime fails to attach required seccomp/LSM | Admission/validation catches it; not marked as passing |
| T16 | New image requests root privileges or host mounts | Review/policy gate blocks if violating baseline |
| T17 | Worker receives client-claimed `tenant_id=B` when job belongs to A | Does not read/write B's data |
| T18 | Worker returns metadata `owner_id=admin` or out-of-output paths | API ignores/rejects unverified data |
| T19 | Prior worker exits, another tenant's job reuses the node | Cannot read leftover tokens, files, or caches from prior job |
| T20 | Perform worker config rollback | Does not re-enable privileged, hostNetwork, secret mounts, or broad egress |
| T21 | Workload privileges are revoked while job is running | Behavior matches published deadline and revocation policy |
| T22 | Another service on the node fails | Sandbox cannot exploit this to escalate privileges or expose policy-protected data |

**This is a test plan**, not executed results. High-risk kernel/capability tests must be run in **authorized and isolated test environments**, never attempting to exploit production hosts or send traffic to unauthorized systems.

### 14.2. Cross-Checking Results Across Layers

An API might return `403` while the worker still wrote a file or sent a network request. Proper evidence must verify:

- HTTP/API responses and job state.
- UID/GID/capabilities, mounts, network, and seccomp/LSM of the running process.
- Deny traces in runtime/policy and absence of out-of-scope connections or data.
- Inputs/outputs and residual data after crash/cleanup.
- Resource limits and impact on the node and other jobs/tenants.
- Audits/alerts do not leak tokens, keys, or other users' data.

If a control is enabled on paper but not enforced by the runtime, the test case must not be marked PASS.

### 14.3. Negative Testing After Changes

After every change to images, runtime, kernel, CNI, policies, node pools, or deployments:

1. Diff configuration against a versioned baseline.
2. Inspect privileged flags, host mounts, service account tokens, file permissions, and process privileges.
3. Verify egress/ingress from the actual workload.
4. Test both valid jobs and out-of-scope denied jobs.
5. Test crash/retry, cleanup, and limits when components fail.

Do not extrapolate from staging to production if they use different runtimes, policies, networks, or workload privileges.

## 15. Choosing Isolation Level by Risk and Operational Cost

| Context | Isolation Level to Consider | Acceptance Conditions |
|---|---|---|
| Routine input parser, maintained libraries | Separate process with user/OS policy; hardened container if appropriate | Carries no unnecessary secrets; privileges and resources bounded |
| High-scale worker processing Internet images/documents | Hardened container or dedicated sandbox | Tight egress/mounts/identity, patched runtime, escape-surface tested |
| Customer-written plugins or code | VM/microVM or strong isolation runtime per threat model | Guest/host boundary, secrets/network, quotas, and monitoring verified |
| Sensitive multi-tenant data analysis tasks | Workload/credentials separated by scope; consider stronger isolation | Tenant scope at data layer, blast radius and cleanup bounded |
| Privileged system service | Separate processes and privilege domains, remove untrusted functions | Never feed dangerous input directly into the same privilege level |

Trade-offs include startup speed, RAM/CPU, concurrent sandbox count, operability, image/kernel management, log handling, and cost. However, **saving a few milliseconds is no reason** to run potentially exploitable content inside a process holding all production secrets.

### 15.1. Per-Job or Per-Pool Isolation Model?

- **Per-job:** reduces shared state/data, makes per-task cancellation and bounding easier; increases startup overhead.
- **Per-tenant:** avoids sharing processes/scratch across tenants when policy requires it; intra-tenant and host risks remain.
- **Shared pool:** optimizes resource utilization, but requires reliable environment reset, cache/credential clearing, and fairness; weaker boundary if unnecessary data is shared.

Do not decide on cost alone. Prove that every reused state satisfies data and privilege constraints in the threat model.

## 16. Common Design Pitfalls

### "Separating processes is enough"

Two processes still share the same user, secrets, network, and DB privileges. **Fix:** identify assets to isolate and enforce effective privileges at OS, data, network, and IAM layers.

### "Running in a container is an absolute sandbox"

Containers normally share the kernel, and privileged/host-mount settings can nullify isolation. **Fix:** multi-layer hardening, evaluate kernel risk, consider VMs for actively untrusted code.

### "Root in a container carries no risk"

The meaning of UID 0 depends on user namespaces, capabilities, runtime, mounts, and kernel; generally never assume it is safe by default. **Fix:** run non-root, drop capabilities, and check effective privileges.

### "No open ports means it cannot connect"

Network egress or internal sockets can still allow access to data and the control plane. **Fix:** deny-by-default network policies and service permissions, tested from the real process.

### "Cgroups protect tenant data"

Cgroups primarily limit resources and make no object-level authorization decisions. **Fix:** business authorization and tenant isolation across API/data/worker.

### "With seccomp, input validation is unnecessary"

Seccomp restricts syscalls; it does not prevent valid code from querying unauthorized data or writing wrong files if policy permits. **Fix:** input validation, object authorization, and filesystem/network policies.

### "When the sandbox fails, temporarily run directly"

Falling back to the API host or root account strips the boundary right when an incident is occurring. **Fix:** fail securely, retry/quarantine per policy, never auto-escalate privileges.

### "The worker takes no external requests, so trust queue data"

Queues can carry client-influenced payloads, stale messages, or forgeries from leaked credentials. **Fix:** verify source/job/state, tenant scope, idempotency, and workload permissions.

### "Only CPU and RAM limits are needed"

Jobs can still exhaust disk, FDs, process counts, network, or queues; data can also leak despite resource limits. **Fix:** cover confidentiality, integrity, and availability in the threat model.

### "Once the process stops, all data is gone"

Temp files, logs, object storage, queues, and credentials can persist after a crash. **Fix:** external cleanup, TTLs, output validation, credential revocation, and reuse testing.

## 17. Case Study Exercise: Running Customer-Uploaded Plugins

A SaaS allows customers to upload plugins to convert files on demand. Currently, plugins run as subprocesses in the API pod and inherit environment variables containing API tokens, database URIs, and multi-tenant secrets. The pod uses `runAsUser: 0`, mounts shared volumes, and has connectivity to the entire internal network. Each plugin has a 30-second timeout but no limits on memory, disk, or child processes.

**Requirements:**

1. Identify at least **eight weaknesses** related to process isolation and trust boundaries.
2. Propose an execution architecture for plugins that may be actively adversarial.
3. Choose between container hardening and VM/microVM; explain shared kernel/host risks.
4. Define requirements for input, output, credentials, egress, resource quotas, and cleanup.
5. Write six negative tests and two failure/lifecycle tests.

### 17.1. Suggested Solution

**Weaknesses:** running plugins in an API pod holding secrets; root; shared mounts; cross-tenant credentials; broad internal network; missing memory/disk/PID limits; unvalidated outputs; no job/tenant separation; plugin ability to spawn subprocesses; no independent cleanup mechanism.

**Architecture:** API authenticates and authorizes job creation; stores plugin/input in a dedicated area, binding the job to tenant and digest; sandbox scheduler creates a per-job runtime with a very narrow identity; no API secrets mounted; default-deny network; isolated input and output files; CPU/RAM/disk/PID/time limits; output validation before ingestion; independent audit/TTL/cleanup.

Because plugins are **arbitrary code controlled by external parties**, the team should **evaluate VMs/microVMs or sandboxes with stronger boundaries than a shared-kernel container**, while assessing hypervisor and host entry risks. Container hardening can serve as an additional layer or suit a different risk tier, but should not be assumed sufficient against every sandbox-escape attempt.

| Test | Expectation |
|---|---|
| Plugin tries to read API credentials or other tenants' secrets | No permissions / no secrets present in sandbox |
| Plugin tries to reach database or metadata service | Connections blocked unless allowlisted |
| Plugin tries to write to host filesystem | Denied; host unchanged |
| Plugin spawns many child processes or exceeds quotas | Bounded; does not exhaust the node |
| Plugin returns output containing `tenant=B` or abnormal paths | API rejects output as an authority source |
| Job A plugin then job B plugin run on the same node | B cannot see A's files/credentials |
| Sandbox allocator fails | Does not fall back to running plugin in API process |
| Sandbox crashes or times out | Job fails/retries per policy, leaving no background execution |

**Residual risks:** runtimes/hypervisors may still contain vulnerabilities; misconfigured broad storage permissions; side-channel/shared-resource leakage; slow kernel/image patching. Document owners, patching plans, testing, and acceptable damage bounds.

## 18. Pre-Deployment Process Isolation Review Checklist

- [ ] Identified which processes receive low-trust data/code and which assets must be isolated.
- [ ] Trust boundary diagram covers client, API, job, worker, kernel/host, files, network, and data.
- [ ] Explicitly chose process, container, or VM/microVM per threat model; did not treat them as equivalent boundaries.
- [ ] Processes are unprivileged, with dedicated users/groups where needed and minimal filesystem permissions.
- [ ] No root/privileged/capabilities, host mounts, or control sockets unless required.
- [ ] Seccomp/LSM/namespace configurations are effective and tested on the target runtime.
- [ ] Read-only root/filesystem where appropriate, dedicated scratch with size limits and post-job cleanup.
- [ ] Unnecessary production tokens/secrets are excluded from processes handling untrusted data.
- [ ] Network/IPC restricted by purpose, with no implicit trust in internal networks.
- [ ] Business permissions and tenant scope verified before and at critical execution points.
- [ ] Workers/DB/storage have least-privilege IAM; PIDs or namespaces are not treated as authorization evidence.
- [ ] Limits set for CPU, RAM, disk, PIDs, FDs, timeouts, concurrency, and per-tenant quotas.
- [ ] Inputs/versions and outputs validated; self-asserted sandbox outputs are never treated as authority.
- [ ] Sandbox refuses to start when mandatory policies are missing; no broad-privilege fallback.
- [ ] Crashes, retries, duplicates, cancellations, and cleanup have proper state and idempotency.
- [ ] Negative tests cover secrets/host/network/cross-tenant access and resource failure tests.
- [ ] CI/CD/admission blocks isolation-weakening configs; rollbacks cannot reintroduce privileged mode.
- [ ] Manifests reconciled against effective runtime; evidence, owners, and residual risks documented.

**Conclusion:** **Process isolation** is the practice of creating and controlling boundaries between execution components to limit impact when a process fails or is compromised. However, **separate processes, containers, or PIDs alone are not enough**: you must still restrict OS privileges, files, networks, credentials, resources, and business actions. By setting clear trust boundaries, combining **least privilege, secure defaults, defense in depth, fail securely**, and testing on the real runtime, an architecture can substantially reduce blast radius and establish security evidence **before deployment**.
