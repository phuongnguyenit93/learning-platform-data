# Tailoring seccomp to actual application behavior

## Learning objectives and context

In the **Kernel security policies** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson guides you through designing, testing, and operating **seccomp profiles based on the system calls (*syscalls*) a container application actually needs**. This shifts from "turn on a generic filter and hope nothing breaks" to an evidence-driven workflow: **observe behavior → determine needs → restrict syscalls → positive/negative testing → gradual rollout → monitor and update**.

The module focuses on container security throughout **build, distribution, and operation**, covering minimal images, vulnerability scanning, SBOMs, registries, Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. Seccomp adds a risk-mitigation layer **at the boundary between container processes and the node kernel**. It does not replace image signing, patching, identity controls, or network isolation.

After this lesson, learners will be able to:

1. Explain the seccomp-BPF mechanism, what filters can observe, possible return actions, and design limitations.
2. Distinguish `RuntimeDefault`, `Localhost`, and `Unconfined` in Kubernetes as well as seccomp profiles in standalone Docker.
3. Build a syscall inventory along the application's **actual execution paths**: startup, library loading, request handling, network connections, background jobs, signal handling, and process shutdown.
4. Translate observed data into a least-privilege policy, avoiding allowing every syscall simply because it appeared once without understanding why.
5. Design tests confirming valid functionality works and forbidden behavior is denied by the kernel, while knowing how to handle `EPERM`, `ENOSYS`, crashes, or node/runtime differences.
6. Establish a workflow for distributing profiles across nodes, canary rollouts, exception management, monitoring, and incident response.

> **Principle:** Seccomp should allow only syscalls **verified as necessary**, yet cutting essential syscalls too aggressively can break applications at startup or in rare situations. **A "tight" but untested profile is neither safe nor production-ready.**

## 1. Why does seccomp matter for container security?

A process performs most privileged operations via **system calls** requesting kernel services: opening files, setting up sockets, creating processes, changing permissions, managing memory mappings, or manipulating resources. Containers typically share the kernel with the node, so a vulnerability in an application or library can create an opportunity to issue syscalls that normal functionality never needs.

**Seccomp** (*secure computing*) in **seccomp filtering** mode enables the kernel to evaluate each syscall made by a process using a preloaded BPF filter. The filter can **allow**, **deny with an error code**, **log**, **terminate the process/thread**, or invoke specialized handling depending on kernel/runtime support. In container ecosystems, a seccomp profile is translated by the container runtime into filters for container processes.

```mermaid
flowchart LR
    IN[External input / request] --> APP[Application process in container]
    APP -->|syscall N + args| FILTER[Seccomp filter in kernel]
    FILTER -->|ALLOW| KERNEL[Kernel handles syscall]
    FILTER -->|ERRNO / KILL / TRAP| DENY[Block or return error]
    KERNEL --> RESOURCE[Files / network / processes / memory]
    APP -.-> ID[UID/GID + Linux capabilities]
    APP -.-> LSM[AppArmor / SELinux]
    APP -.-> NS[Namespaces + cgroups]
```

This diagram illustrates **complementary protection layers**; seccomp does not replace file permission, capability, or LSM checks performed by the kernel. An `ALLOW`ed syscall only means it **passed the seccomp filter**, not that the operation is guaranteed to pass remaining checks.

### 1.1. Threat scenario to mitigate

Suppose `catalog-api` runs in a regular Pod, receiving HTTP via ingress and accessing a database. If the app has a vulnerability leading to code execution under the process UID, an actor may try syscalls unrelated to HTTP/database functionality. When the seccomp profile denies unnecessary sensitive syscall groups, certain attack paths narrow, though the app bug still needs fixing and file/IAM/network permissions still need restriction.

A useful threat statement:

> **T-SYSCALL-01:** An actor exploits an input-handling bug, gaining code execution inside the `catalog-api` process. If the runtime allows syscalls interacting with the kernel beyond application functionality, the actor may attempt to reach unneeded kernel/namespace/device surfaces, increasing the risk of impacting the container or node. Syscalls used by the application and the active seccomp policy must be verified.

This **does not claim** every sensitive syscall is kernel-exploitable, nor that blocking a single syscall stops all container escapes. The threat model must explicitly record prerequisites, additional privileges, and residual risk.

### 1.2. What does seccomp filter, and what does it not?

| What seccomp can evaluate | What seccomp **cannot** do on its own | Complementary controls |
| --- | --- | --- |
| Syscall number and ABI architecture | File path contents pointed to by `char *` pointers | Filesystem permissions, read-only mounts, AppArmor/SELinux |
| Scalar argument values available in `seccomp_data` | Dynamic buffer contents, JSON payloads, hostname/FQDN strings | Input validation, authn/authz, network policies |
| Decision to allow/deny a syscall | Whether an allowed call matches "business intent" | Application authorization, audit, and runtime detection |
| Certain operations via specific syscalls | Controlling ServiceAccount Kubernetes API permissions | RBAC, credential scoping, admission policies |
| Syscall surface exposed to a process | Completely isolating the kernel from containers | Namespaces, user namespaces, capabilities, node patching |
| Process filter status | Ensuring images, dependencies, or signing identities are trusted | Secure builds, SCA, SBOM, provenance, and registry policies |

**Technical note:** Classic seccomp-BPF sees the syscall number, architecture, and a set of integer arguments supplied by the kernel; it cannot arbitrarily dereference pointers into application memory. Consequently, do not try writing rules like "`openat` only reads `/etc/app/config.yml`" using pure seccomp. Path-based control requires filesystem/LSM mechanisms or application design changes.

## 2. Kernel concepts and filter actions to understand before tuning policies

### 2.1. Filters apply to processes and are inherited

Seccomp is a process/thread-level mechanism; filters are installed and can be inherited across process/thread creation or `execve` per kernel rules. A process can also stack stricter filters; a new filter **cannot simply relax** an already-active restriction. Container runtimes typically set up seccomp before starting the main program, so startup and library-loading syscalls must also fit the policy.

Do not assume seccomp applies only to HTTP requests after the app is ready. Filters can affect shell wrappers, the dynamic linker, Java/Go/Node.js runtimes, init processes, background workers, signal handlers, and shutdown paths.

### 2.2. Common actions

| Seccomp/libseccomp action | General outcome | When to consider | Risk if misused |
| --- | --- | --- | --- |
| `SCMP_ACT_ALLOW` | Lets syscall proceed to other kernel checks | Syscall verified as necessary | Allow does not mean the operation is safe in all contexts |
| `SCMP_ACT_ERRNO` | Returns error per `errno`, typically `EPERM` or configured code | Hardening phase, observable/recoverable denial | App may not handle error; some libcs fall back on `ENOSYS` rather than `EPERM` |
| `SCMP_ACT_KILL_PROCESS` | Kernel terminates entire thread group/process per action semantics | Strict denial requirements, thoroughly tested | Can cause outage/DoS if a valid syscall is forbidden |
| `SCMP_ACT_KILL_THREAD` | Terminates offending thread, not necessarily whole process | Certain specialized cases | Multithreaded runtimes may corrupt or be hard to diagnose |
| `SCMP_ACT_TRAP` | Sends `SIGSYS`, triggerable by app-provided signal handler | Diagnostics/specialized designs | App without handler may exit; complex with signal handling |
| `SCMP_ACT_LOG` | Records event per kernel support and **allows syscall** | Observing before blocking, if platform supports it | **Not a deny rule**; logs may be missing if audit/logging is off |
| `SCMP_ACT_TRACE` | Coordinates with a `ptrace` tracer | Controlled debugging, never as a baseline | Depends on tracer/kernel conditions; increases complexity and bug surface |
| `SCMP_ACT_NOTIFY` | Forwards request to a userspace supervisor via user notification | Specialized sandbox/mediation designs | Not a safe delegation control by default; races, supervisor bugs, and scope must be assessed |

Action names above reflect typical **Docker/libseccomp profile** representations; actual supported actions vary across kernel, libseccomp, and runtime versions. Do not infer from this table that every Kubernetes node supports any arbitrary action.

### 2.3. Which `ERRNO` is returned can alter application behavior

Two error patterns require special attention:

- **`EPERM` (*Operation not permitted*):** applications may treat this as a permission failure and abort; many default deny rules return similar codes.
- **`ENOSYS` (*Function not implemented*):** some libcs/run-times treat this as meaning the kernel lacks the syscall and try an alternative path. For instance, different program versions may try a newer syscall before falling back to an older one. **Only choose `ENOSYS` when fallback logic is understood and tested**, never to hide blocking risky syscalls.

Do not switch wholesale from `EPERM` to `ENOSYS` just to suppress errors. Returning different error codes can alter execution paths and application correctness; if a syscall is genuinely needed by business logic, prefer designing a properly scoped allow rule under acceptable conditions.

### 2.4. Architectures and syscall arguments

A syscall name can vary by **ABI/architecture** (x86-64, ARM64, 32-bit ABIs) or shift across libc/kernel versions. Profiles must properly handle `architectures` and syscall names recognized by libseccomp. On multi-ABI systems, checking only syscall numbers without checking architecture easily misfilters calls.

Seccomp can match certain **integer** arguments using comparisons supported by the profile/runtime, yet argument-based rules are error-prone without knowing exact bit flags, argument indices, ABIs, and per-call differences. For syscalls accepting pointers to complex structs, basic filters cannot inspect struct contents as rule authors might wish.

**Design principle:** start with observed syscall-name rules; use argument filtering only with a clear goal, evidence, and tests covering both valid and invalid values.

## 3. Seccomp options in Docker and Kubernetes

### 3.1. `RuntimeDefault`, `Localhost`, `Unconfined`

In Kubernetes, `seccompProfile` is part of `securityContext` at the Pod or container level. Common profile types:

| `type` | Meaning | When appropriate | Caveats |
| --- | --- | --- | --- |
| `RuntimeDefault` | Uses default seccomp profile supplied by the container runtime | **Recommended baseline** for most workloads | Profile contents can vary by runtime, version, and node distro; must test on real infra |
| `Localhost` | Uses a profile present under kubelet's seccomp profile root on the node | Workloads needing tested custom policies | File must be distributed to **every eligible node**, synced by version and permissions |
| `Unconfined` | Applies no seccomp restriction from that profile | Only with approved, clearly justified exceptions | Expands syscall surface; should not be the default answer for failing apps |

Kubernetes can inherit seccomp settings from Pod to container; container-level configuration overrides Pod-level settings for that container. Behavior when `seccompProfile` is omitted depends on kubelet and runtime settings; **do not treat omitting the field as proof `RuntimeDefault` is enforced**. Specify the profile explicitly in the PodSpec, or verify that kubelet's seccomp-default policy is enabled and active per organizational standards.

**Example applying `RuntimeDefault` at Pod level:**

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-api-seccomp-baseline
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.com/catalog/api@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

This is an **illustrative manifest**, missing Service/NetworkPolicy/resource limits and a real image digest. Use an approved image, adapt to business needs, and test in an authorized namespace; outcomes depend on the specific runtime default policy. If the namespace enforces `restricted`, other Pod Security Standards requirements must also be satisfied.

### 3.2. `Localhost` using a profile file on the node

Example selecting a custom profile for one workload container:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.com/report/worker@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: Localhost
          localhostProfile: profiles/report-worker-v3.json
```

In a typical kubelet setup, `profiles/report-worker-v3.json` resolves **relative to kubelet's seccomp profile root**, commonly `/var/lib/kubelet/seccomp/` on Linux. Exact paths vary by kubelet/OS distro config; **this file is not automatically fetched from an image or ConfigMap just because the Pod declares `Localhost`**. Operations must:

1. Identify the seccomp profile root and profile format accepted by the CRI/runtime on the nodes.
2. Deliver profiles to nodes via trusted mechanisms, proper file permissions, and checksum/revision tracking; never let normal workloads modify host policy files.
3. Ensure every node eligible to schedule the Pod has a compatible profile revision; otherwise temporarily constrain scheduling to prepared node pools.
4. Verify the Pod actually starts, the runtime loads the profile, and functionality works; prepare a rollback plan.

Do not silently switch a Pod from `Localhost` to `Unconfined` when a node lacks the file. The safe path is to **fail deployment and fix profile distribution**, or follow a formal exception workflow if another operational decision is made.

### 3.3. Standalone Docker and JSON profiles

Docker allows selecting a seccomp profile via `--security-opt` depending on version/runtime:

```bash
# Apply profile from a reviewed JSON file on the machine running Docker.
docker run --rm \
  --security-opt seccomp=./profiles/catalog-profile.json \
  registry.example.com/catalog/api:lab

# Configuration disabling seccomp — shown only to recognize risky practice,
# DO NOT use as a production fix.
docker run --rm --security-opt seccomp=unconfined \
  registry.example.com/catalog/api:lab
```

`./profiles/catalog-profile.json` is a **hypothetical path** in a Docker lab environment, not a file pre-created in this lesson. Commands illustrate syntax; swap the image for an authorized test artifact before running. Docker daemon/runtime may enforce default policies; observe what is actually applied and do not assume every Docker version permits the same syscall list.

### 3.4. Relationship to Pod Security Admission and `privileged`

Under Pod Security Standards at the **Restricted** level, seccomp profiles must comply with allowed types (`RuntimeDefault`, `Localhost` per respective rules); `Unconfined` does not satisfy Restricted. The **Baseline** level has different constraints and should not be assumed to always require `RuntimeDefault` like Restricted. Enforcement depends on namespace labels, PSS version, exemptions, and admission configuration.

**`privileged: true` containers are a critical special case:** runtimes typically relax or bypass many sandbox controls, including seccomp. Do not rely on `seccompProfile: RuntimeDefault` to legitimize `privileged: true`. The primary control is **forbidding privileged for normal workloads** via admission, then layering seccomp according to functionality.

## 4. Workflow for tailoring seccomp to actual behavior

The goal is not immediately generating an `allowlist` from a few minutes of tracing, but producing an **evidenced syscall profile covering all operating states with tests to catch regressions**.

```mermaid
flowchart TD
    A[Finalize scope, architecture, risks] --> B[Select RuntimeDefault baseline]
    B --> C[Observe syscalls in controlled environment]
    C --> D[Classify syscalls: needed / optional / suspicious]
    D --> E[Author profile and deny conditions]
    E --> F[Positive tests: startup + business + shutdown]
    F --> G[Negative tests: unneeded syscalls blocked]
    G --> H{Meets functional + security criteria?}
    H -->|No| I[Inspect evidence, fix rule or app]
    I --> E
    H -->|Yes| J[Canary by node/runtime/architecture]
    J --> K[Monitoring + versioning + rollback]
    K --> L[Re-evaluate on release or kernel/runtime change]
    L --> C
```

### Step 1 — Pinpoint exact workload and operating conditions

A web API profile does not automatically suit a database, JVM batch worker, static Go service, or an image with a shell init wrapper. Document:

| Field | Example needed | Why it affects syscalls |
| --- | --- | --- |
| Image digest | `sha256:<actual-digest>` | Changing image/base layer can alter libc, entrypoint, and bundled tools |
| Runtime/CRI | containerd, CRI-O, Docker per environment | `RuntimeDefault` and enforced policy format may differ |
| Node architecture | `amd64`, `arm64`, or supported set | Syscall ABIs and implementation paths can differ |
| App/runtime | Go, JVM, Node.js, Python, Rust, C/C++... | Garbage collectors, thread creation, JIT, signals, dynamic loaders have distinct needs |
| Entrypoint/init | Direct binary, `tini`, shell wrapper | Helper processes may issue syscalls unseen when testing only the main binary |
| Business flows | HTTP, batch, queue, report export, upload, TLS | Different paths trigger different socket, filesystem, process/file ops |
| Lifecycle states | Startup, canary, recovery, autoscale, shutdown | Some syscalls occur only on errors, rollovers, or signals |
| At-risk assets | Node kernel, database, secrets, internal links | Helps prioritize which syscalls/attack paths to restrict |

For multi-container Pods, **do not assume one profile fits every container**. You may declare `RuntimeDefault` at Pod level and set a dedicated `Localhost` profile for one verified container, evaluating each container's/init container's processes individually.

### Step 2 — Choose a baseline before tuning

If the application lacks a custom profile, first test running it under `RuntimeDefault` on the exact target production platform. Default filters already strip several sensitive kernel operations while keeping most common syscalls. A homemade profile with `SCMP_ACT_ALLOW` as default and only one blocked syscall can be **significantly weaker** than `RuntimeDefault`.

Considerations for choosing a strategy:

- **Keep `RuntimeDefault`:** often appropriate when no specialized threats exist and operating a custom profile lacks cost/assurance justification. This remains a deliberate security choice.
- **Tighten a known baseline:** review the runtime-supported base profile, evaluate which syscalls to restrict further, and ensure existing deny rules are not lost. "Adding denials" must obey the tool's semantics and format.
- **Application allowlist:** sensible when the app is stable, test coverage is high, and maintenance capacity exists. Testing and regression overhead are generally higher.
- **Observe before enforcing:** use appropriate tracing/auditing in the lab to uncover unobserved behavior. Log-only mode, where supported, is not a protective substitute for an enforcing profile.

### Step 3 — Collect syscalls across realistic scenarios

Enumerate all execution paths, not just the happy path:

1. **Startup:** dynamic linker, DNS initialization, config reads, certificate loading, thread pool setup, logger initialization, plugin loading.
2. **Core business logic:** receiving requests, querying databases, serializing data, reading/writing temp files, sending responses, TLS/HTTP2/streaming.
3. **Business variants:** large payloads, different formats, uploads/downloads, slow queries, high concurrency.
4. **Failure/recovery:** database timeouts, DNS failures, network reconnects, file descriptor exhaustion, rate limits, read-only volume errors, retry logic.
5. **Operations:** readiness/liveness probes, log rotation, certificate rotation, SIGTERM/graceful shutdown, restarts, config reloads, autoscaling.
6. **Rare paths:** optional library loading, child process spawning, backup/export, JIT, thread spawning under high load, kernel/libc fallbacks.

Observations must occur in an **authorized environment**, using synthetic or sanitized data. Many trace tools capture paths, filenames, arguments, or buffers holding secrets, so outputs must be protected with limited retention.

### Step 4 — Select appropriate observation tools and understand data bias

Multiple sources capture behavior; they are **not strictly equivalent**:

| Observation method | What it provides | Strengths | Limitations |
| --- | --- | --- | --- |
| `strace` or equivalent syscall tracer | Syscalls per process, optional args/returns and timestamps | Ideal for reproducing behavior in labs, easy to attach to tests | Attaching may need `ptrace` privileges, adds overhead, alters timing; risk of logging secrets |
| Controlled eBPF tracing | Syscall/process events per kernel and observer capabilities | Can observe on nodes without altering images | Requires node privileges/skill; poor design can miss events or add load |
| Audit/SECCOMP events | Certain filter actions, process IDs, syscalls, and reasons per logging policy | Useful for analyzing denials and policy drift | `SCMP_ACT_ERRNO` does not guarantee logs; audit config dictates visibility |
| Runtime/Kubernetes logs | Container start failures, admission errors, app errors | Spots functional and deployment issues | Does not list executed syscalls by itself |
| Unit/integration/E2E tests | Proof of business success or failure | Confirms profile does not break features | Does not reveal full syscall set without a tracer |

Example **running a test app under `strace` in a Linux lab** (not targeting production containers):

```bash
# Illustrative commands: substitute ./app and --test-mode with lab binary/args.
# -f follows child processes; -c summarizes syscalls and outcomes.
strace -f -c -o syscall-summary.txt ./app --test-mode

# For detailed lab diagnostics, capture per-PID logs.
# Traces may contain sensitive data; restrict access and retention.
strace -ff -tt -o syscall-trace ./app --test-mode
```

Those log files are **expected outputs when learners run the commands themselves in a lab**; this lesson does not create them. `strace` may be absent from minimal images or blocked by seccomp/LSM/ptrace policies. **Never enable `privileged`, `SYS_PTRACE`, or `Unconfined` in production just to run a tracer.** To collect data from live workloads, use platform-approved observability agents/workflows minimizing sensitive data exposure.

An example per-scenario summary table (illustrative only, not actual measurements):

| Scenario | Syscall groups likely to appear | What to verify |
| --- | --- | --- |
| Startup | `execve`, `openat`, `mmap`, `mprotect`, `brk`, `futex`, `getrandom` | Which loader/runtime uses them? Are there fallbacks if denied? |
| HTTP server | `socket`, `bind`, `listen`, `accept4`, `read`, `write`, `epoll_wait` or variants | Which I/O mechanism does the framework/arch use? |
| TLS/DNS | `connect`, `sendto`, `recvfrom`, `getsockopt`, `clock_gettime` | Which calls do the actual DNS resolver and TLS library use? |
| Thread creation | `clone`, `clone3`, `set_robust_list`, `futex`, `rseq` or variants | What do the libc/language runtime versions require? |
| File/log writes | `openat`, `newfstatat`, `write`, `fsync`, `renameat2` or variants | Logs to stdout or files? Any rotation/batching? |
| Graceful shutdown | `rt_sigaction`, `rt_sigprocmask`, `tgkill`, `exit_group` or variants | How do runtime and init wrapper handle SIGTERM? |

Syscall names in the table are **functional group examples**. Not every app calls all of them, and the same business operation may use different syscalls on ARM64 vs. amd64 or across libc/kernel versions.

### Step 5 — Classify syscalls before writing rules

For each captured syscall, answer at least five questions:

1. **Who called it?** Main process, dynamic linker, init container, library, child process, sidecar, or debug tool?
2. **Which path triggered it?** Startup, normal request, rare feature, shutdown, error, instrumentation, or tracing tool?
3. **Is it genuinely required?** What feature breaks if blocked; can app/binary changes avoid it?
4. **What is the risk of allowing it?** Does it expose sensitive kernel/namespace/device surfaces; what do other controls still block?
5. **Evidence and owner?** Which trace/test, on which image version, verified by whom, with what confidence?

A sample decision table:

| Decision group | Example | Recommended action |
| --- | --- | --- |
| **Essential and legitimate** | `read`/`write` for I/O; `futex` for multithreaded runtime | Keep under appropriate policy with positive tests |
| **Needed only in specific cases** | Spawning child process to convert documents | Control via design and feature-branch tests; consider splitting workload |
| **Only from instrumentation** | Syscalls from tracer/debugger, not the app | Do not open production profiles just to support debugging |
| **Suspicious/unneeded** | Kernel admin or namespace ops unrelated to API logic | Keep blocked; verify with safe negative tests |
| **Unknown** | New syscall after libc/runtime update | Investigate, confirm fallback, test on target image/arch; do not blindly allow |

**Do not confuse "syscall appeared in trace" with "syscall must be allowed in every release."** Apps or runtimes may probe a new syscall, receive `ENOSYS`, and fall back; instrumentation or unwanted code may also run. Tracing is evidence to ask questions, not an automated unreviewed allowlist generator.

### Step 6 — Write policy, test in lab, and check failure paths

Once the list is reviewed, author a profile with **default action**, per-syscall rules, and architectures. Prefer starting from a runtime-supported profile, making deliberate edits, and storing it alongside the image/policy version. Then:

- Run **positive tests**: app starts, API/scheduled jobs work, DNS/TLS/database succeed, errors and shutdown behave properly.
- Run **negative tests**: a chosen syscall is blocked, yielding the expected errno or signal per action; do not extrapolate from one test to other syscalls.
- Check **blast radius**: CPU/latency, restart rate, OOM, readiness, error logs, security audit, nodes/Kubernetes runtime diversity.
- Record **evidence**: image digest, policy hash/revision, architecture, kernel/libseccomp/runtime, test scenarios, expected/observed, timestamp, owner.

### Step 7 — Canary and maintenance loop

First production deployment of a custom profile should go through an equivalent staging environment, then **canary by node pool/architecture/runtime**, watching app metrics and syscall denial rates where available. Never roll out cluster-wide at once and then disable seccomp wholesale to recover. On error, roll back to a **previously approved profile** or tested `RuntimeDefault`; any relaxing exception must specify expiry and approval.

Updating images, libc, Go/JVM/Node runtimes, kernels, CRI, or app features can alter the syscall set. Tie these changes to **re-running profiling/functional tests** for affected execution paths.

## 5. Lab practice: using a harmless deny rule to verify seccomp enforcement

Before constructing a strict allowlist, learners should know how to create an **explainable negative test**. A simple example: deliberately deny the `uname` syscall in a test container, then run a program calling it. This exercises **mechanism verification**, not a production protection profile.

### 5.1. Lab-only JSON profile

```json
{
  "defaultAction": "SCMP_ACT_ALLOW",
  "syscalls": [
    {
      "names": ["uname"],
      "action": "SCMP_ACT_ERRNO",
      "errnoRet": 1
    }
  ]
}
```

Suppose the learner saves this content as `seccomp-deny-uname-lab.json` on a Docker lab machine with Docker/libseccomp versions accepting this schema. `errnoRet: 1` represents `EPERM` on Linux. **`defaultAction: SCMP_ACT_ALLOW` permits remaining syscalls**, making this lab profile **much less restrictive** than `RuntimeDefault` baselines; never promote it straight to production.

### 5.2. Controlled testing on Docker lab

```bash
# Example using an image containing uname; run only in an authorized lab environment.
# Replace image with an approved digest containing the uname utility.
docker run --rm \
  --security-opt seccomp=./seccomp-deny-uname-lab.json \
  registry.example.com/security-lab/tools:approved uname -a

# Control run with Docker's normal profile.
docker run --rm \
  registry.example.com/security-lab/tools:approved uname -a
```

**Expected result:** the command using the lab profile fails with an error related to `Operation not permitted` when executing `uname`; the control run returns system information (if other policies permit). Actual results may differ if the image lacks the binary, the daemon rejects the schema/profile, another policy blocks earlier, or the environment runs rootless/restricted runtime. If failure happens **before the app starts**, you cannot yet conclude the target syscall itself was denied.

**How to evaluate:** record exit code, stderr, image digest, Docker/runtime version, and policy file hash. A test ending in "container failed to run" due to a bad image reference is not proof seccomp worked. We use `uname` as a negative test because it is a controllable call in a lab, not because blocking `uname` is always high-value for every app.

### 5.3. Can this test be used on Kubernetes?

Yes, though with `Localhost`, **the profile must exist at the exact path and format on the node**. You need a lab namespace, an approved image, and deployment permissions. Create a test Pod pointing to the `Localhost` file, invoke the syscall in the container, compare with a `RuntimeDefault` Pod, and collect decisions/runtime logs. Never assume a file on a developer's laptop or inside a ConfigMap automatically exists under kubelet's seccomp root.

If cluster policy requires `restricted`, `Localhost` can be an eligible seccomp type, yet the Pod must still satisfy other PSS conditions like non-root, dropped caps, and no privilege escalation. A Pod rejected by admission for `privileged`, host namespaces, or missing `securityContext` **does not prove** the custom seccomp profile was applied.

## 6. From lab to true allowlists: rules and compatibility issues

To genuinely harden by behavior, a profile usually must **deny unneeded syscalls and allow needed ones**. However, a `defaultAction: SCMP_ACT_ERRNO` policy listing just a few syscall names may fail to run even a small binary because the loader, libc, runtime, signals, and thread management need many additional syscalls.

### 6.1. Example allowlist structure — not a complete production profile

```json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "defaultErrnoRet": 1,
  "syscalls": [
    {
      "names": [
        "read", "write", "close", "exit", "exit_group",
        "rt_sigreturn", "futex", "clock_gettime", "getpid"
      ],
      "action": "SCMP_ACT_ALLOW"
    }
  ]
}
```

This is a **structural scaffold** illustrating deny-by-default while opening one group of syscalls; it is **insufficient to boot a real web app** and may fail to run even a dynamically linked hello-world binary. Fields like `defaultErrnoRet`, syscall names, and architecture lists must be verified against actual Docker/libseccomp/CRI versions. A complete production profile must be built from a compatible baseline, including architectures and all verified use cases; do not copy this snippet to deploy.

**The right path forward:**

1. Obtain a baseline compatible with the running runtime or an organizationally approved policy; verify schema and handling of new/unknown syscalls.
2. Record observed syscalls per image digest, process, and test scenario; review which syscalls can be dropped completely.
3. Distinguish rules **blocking a sensitive list** from **allowlists with default deny**; do not treat both strategies as equivalent protection.
4. Promote a new profile to canary only when positive tests cover startup, business logic, errors, and shutdown, and negative tests verify policy-compliant denials.
5. If a syscall requires fallback logic, define the expected errno explicitly and test against the running libc/runtime.

### 6.2. Examples of syscall groups to review by risk

| Operation group | Representative syscalls | Scenarios to examine | Proper assessment |
| --- | --- | --- | --- |
| Namespace creation/control | `unshare`, `setns`, `clone`/`clone3` by flags | API has no reason to create new namespaces | Check runtime thread/process creation; do not blindly block `clone` if app needs threads |
| Mount administration | `mount`, `umount2`, `pivot_root` | Normal apps rarely manage mounts | Inspect mount namespace/capabilities and entrypoint setup |
| Sensitive kernel interfaces | `bpf`, `perf_event_open` | Some exporters/agents have special needs; APIs usually do not | Deny if unneeded; if needed, isolate agent with controlled privileges |
| Module or kernel control | `init_module`, `finit_module`, `delete_module`, `reboot` | Outside business service responsibilities | Keep restricted across multiple layers, not just seccomp |
| Privilege and identity ops | `setuid`, `setgid`, `capset`, `prctl` | Some init/runtimes use these to drop privileges | Avoid blocking in a way that stops processes dropping privileges; test entrypoint and runtime |
| File opening | `openat`, `openat2`, `statx`, `newfstatat` | Nearly every app accesses the filesystem | Cannot validate paths via pure seccomp; use DAC/LSM/mounts |
| Sockets/network | `socket`, `connect`, `bind`, `sendto`, `recvfrom` | APIs require legitimate network communication | NetworkPolicy/firewalls/authz properly control endpoints |
| Threads/memory | `futex`, `mmap`, `mprotect`, `rseq` | Very common in multithreaded/JIT runtimes | Often essential; must test performance and signal handling |

**Note:** This is not a blanket "allow/deny by default" table. Syscalls may be required or not depending on language, runtime, kernel, configuration, and business flows. For syscalls supporting argument-flag filtering, verify ABI standards and behavior before authoring intricate rules.

### 6.3. New syscalls and backward compatibility

An application may be built against a newer libc/runtime or run on a newer kernel, introducing calls such as newer process, filesystem, or I/O variants. A filter returning `EPERM` may stop libraries from **falling back** as they would on `ENOSYS`, or a new binary may begin requiring a syscall absent from an old allowlist.

Change policies must track the **triad** `image/runtime revision × kernel/CRI version × architecture`. If an organization runs heterogeneous nodes, verify each accordingly; never take one trace on `amd64` and assume syscalls/ABIs on `arm64` are identical.

### 6.4. Avoiding "learning" dangerous behavior into policy

A tracer records whatever syscalls ran, including accidental code, debug tools, or unapproved dependencies. Automatically allowing every observed syscall risks **legitimizing** unnecessary behavior. Every rule relaxation must go through review: which process called it, why, which feature needs it, what evidence confirms it, and whether design alternatives exist.

## 7. Verifying seccomp on Kubernetes: from manifest to runtime enforcement

In Kubernetes, having `seccompProfile` on a template is **evidence of desired configuration**, not proof the container runs with the intended profile. Verification should traverse:

1. **Deployment/PodSpec** is stored by the API server with the exact `type`/`localhostProfile`.
2. **Admission** blocks non-compliant configs (e.g., `Unconfined` in a Restricted namespace) while not rejecting valid Pods for unrelated reasons.
3. **Nodes already have the Localhost profile at the right revision** and CRI/runtime successfully loads it.
4. **Processes run under seccomp** and functional tests execute against the actual workload/container.
5. **Negative tests** prove selected syscalls are denied with the outcome designed in the policy.

### 7.1. Safe read-only inspection commands

Example with read permissions in the `security-lab` namespace:

```bash
# Inspect seccompProfile and securityContext attributes of the actual Pod.
kubectl -n security-lab get pod <pod-name> -o yaml

# Inspect Deployment template; cross-check against rolled-out Pods.
kubectl -n security-lab get deployment <deployment-name> -o yaml

# Inspect Pod Security Admission policy declared on the namespace.
kubectl get namespace security-lab --show-labels

# Inspect Pod events for container creation/startup failures.
kubectl -n security-lab get events --sort-by=.lastTimestamp

# Inspect Pod status and scheduled node.
kubectl -n security-lab get pods -o wide
```

Replace placeholders with real objects. **Review every container and init container**, as container-level seccomp overrides Pod-level settings. When `Localhost` is missing on a node, Pod startup errors may stem from runtime profile loading; do not diagnose every `CreateContainerError` as a missing syscall.

### 7.2. Checking process seccomp state, not just YAML

On Linux, `/proc/<pid>/status` can show `Seccomp` and `Seccomp_filters` fields (if kernel-supported). Common `Seccomp` values are `0` disabled, `1` strict mode, `2` filter mode. However, **value `2` only shows the process uses a seccomp filter**, not **which rules** apply or whether the profile matches the intended revision.

In a lab, if the image contains the needed tools and read permissions suffice:

```bash
# Example inside a Linux lab environment, inspecting target process.
# When /proc/1 is the main app in the target PID namespace:
grep -E '^Seccomp:|^Seccomp_filters:' /proc/1/status
```

Many distroless images lack `grep` or a shell; some runtimes do not run the app as PID 1, and `/proc` access may be restricted. Official node observability/telemetry agents can be used in authorized environments. **Do not grant privileged mode or enable hostPID just to read a status field** when other verification paths exist.

`Seccomp: 2` can also come from a **different** filter than the one being evaluated (such as runtime default or a self-installed app filter). Therefore, combine manifests, runtime configs, profile revisions, and purpose-built negative tests.

### 7.3. Testing admission of `Unconfined`

If the lab namespace has `enforce: restricted`, you can submit a **server dry-run** request for a Pod meeting all other Restricted criteria while setting `seccompProfile.type: Unconfined`. Expected behavior is admission rejection due to **seccomp failing Restricted**.

```yaml
# seccomp-unconfined-negative-test.yaml — lab use only.
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-unconfined-negative-test
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: Unconfined  # INTENTIONAL VIOLATION
  containers:
    - name: test
      image: registry.example.com/security-lab/test@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

```bash
# Run only in an authorized test namespace.
kubectl apply --dry-run=server -f seccomp-unconfined-negative-test.yaml
```

**Explanation:** A seccomp-compliant Pod uses `RuntimeDefault` or an installed, approved `Localhost` profile, whereas this Pod intentionally requests `Unconfined`. Failures caused by RBAC, invalid YAML, image policies, or missing namespaces **do not count as PASS** for the seccomp test. Server-side dry-run exercises part of the API/admission path and **does not replace** running the profile on a node; admission webhooks also have specific dry-run limitations.

### 7.4. Acceptance matrix: testing both positive and negative sides

| Requirement | Positive test | Negative test | Evidence to store |
| --- | --- | --- | --- |
| `SEC-SC-01`: API uses `RuntimeDefault` | App starts, handles requests, TLS, DB, SIGTERM normally | `Unconfined` Pod rejected by PSA Restricted | PodSpec, namespace policy, events, functional logs |
| `SEC-SC-02`: worker uses approved Localhost | Worker processes jobs, retries, shuts down across all target node pools | Lab rule intentionally blocks unneeded test syscall | Profile hash, node, image digest, expected/observed |
| `SEC-SC-03`: no loss of rare features | Stress test, DB retries, reconnects, log rollover pass | Omitting essential syscall in test profile surfaces clear error and is classified | Coverage, test report, errno/tracing in lab |
| `SEC-SC-04`: no arbitrary profile loosening | New releases preserve compliant policy without unapproved edits | Profile switching to `Unconfined` or policy-violating default allow blocked in CI/admission | Policy diff, PR approval, CI results |
| `SEC-SC-05`: monitoring/rollback effective | Canary shows no error/latency spike; test alert reaches owner | Missing profile file on staging node must fail visibly, not silently fall back to unconfined | Kubelet/CRI events, observability report, rollback record |

Tailor these criteria to the application, runtime, and organizational risk. **Positive tests do not prove risk is blocked**, and **negative tests do not prove the app survives high load**; both are required.

## 8. Diagnosing when an application fails due to seccomp

Seccomp blocking syscalls can manifest in several ways: process fails to start, startup timeouts, a feature reports `Operation not permitted`, crashes via `SIGSYS`, connection failures, or a dependency fails to fall back. Diagnosis must distinguish **seccomp policy** from **RBAC, filesystem permissions, capabilities, networking, AppArmor/SELinux, or application config**.

### 8.1. Evidence-driven triage workflow

1. **Pinpoint timing and scope:** which workload/container, image digest, node/architecture, profile ID/hash, kernel/CRI version, and since which release did the error appear?
2. **Read observed errors:** Pod events, application logs, exit codes, readiness/liveness, signals, and container runtime details. `EPERM` is a clue, yet can come from many barriers besides seccomp.
3. **Compare with baseline:** run the same image/config in a lab on matching nodes using `RuntimeDefault` and the custom profile, keeping other variables as identical as possible.
4. **Collect syscall evidence** via authorized tracers/auditing; inspect syscall, arguments/errno, and failing code path. If the action returns `ERRNO`, **do not assume kernel logs have an entry**.
5. **Classify root cause:** genuinely needed syscall, anomalous behavior, fallback broken by errno, ABI/libc mismatch, missing profile file, or denial by another control?
6. **Minimal fix and regression testing:** add a properly scoped rule or fix app/entrypoint; re-run functional tests, negative tests, and security review.
7. **Deploy via change control:** new profile revision, canary, rollback thresholds, record results, and document residual risk.

### 8.2. Table of common symptoms

| Symptom | **Possible** cause | How to verify | Avoid false conclusions |
| --- | --- | --- | --- |
| `Operation not permitted` (`EPERM`) | Seccomp `ERRNO`, file permissions, LSM, or missing capability | Tracing/errno, check process policy and DAC/capabilities | `EPERM` does not prove seccomp denied it |
| `Function not implemented` (`ENOSYS`) | Kernel lacks syscall or filter simulates unsupported syscall | Check kernel/libc and profile errno, test fallback | Do not treat `ENOSYS` as always a vulnerability or app bug |
| Process dies with `SIGSYS` | Seccomp `TRAP` or other action with matching semantics | Signal, audit, profile action, stack trace if available | Do not guess from exit code without events/traces |
| Failures only on ARM64/node subset | Different profile ABI/arch, different runtime/kernel | Test matrix by node architecture and CRI | Never copy syscall numbers across architectures |
| Pod container creation fails with `Localhost` | Missing file/wrong path/incompatible schema or runtime errors | Kubelet/CRI errors, node profile inventory | Do not fix indefinitely with `Unconfined` |
| API passes happy path, fails on shutdown | Signals/child processes/log flush untested | Test SIGTERM/graceful shutdown and tracing | Never run startup alone and declare profile ready |
| Latency/restart rate climbs after rollout | Syscall fails and retries, app falls back, or unrelated issue | Compare canary/control, metrics, profile revision | Do not blame seccomp before correlating |

### 8.3. Example: runtime tries `clone3` then falls back

A library or runtime may attempt `clone3` when kernel-supported, yet choose an alternative path upon receiving `ENOSYS`. If a custom profile returns `EPERM` for `clone3`, the software may treat it as a permission error rather than missing kernel support and skip fallback, breaking process/thread creation.

The right handling is to **verify the behavior of that exact libc/runtime version**, assess whether allowing `clone3` fits security goals, whether valid argument rules apply, and whether a dedicated errno to support fallback is warranted under approved conditions. Seeing `clone3` in a trace does not mean opening uncontrolled namespace/process creation. Test across every supported architecture/version and store evidence.

### 8.4. Pitfalls when reading seccomp logs

**Not every denied syscall is recorded in audit logs.** Kernel actions, `/proc/sys/kernel/seccomp/actions_logged` settings (if present), the audit subsystem, and runtime settings dictate what gets logged. `SCMP_ACT_LOG` allows syscalls to proceed while logging per platform capabilities, so **logging a syscall does not prove it was blocked**. Confirming enforcement requires combining controlled negative tests with action/errno/signal evidence.

## 9. Tuning seccomp within CI/CD and release workflows

A custom profile is **part of deployment security configuration**: it must be version-controlled, reviewed, and bound to image/workload releases rather than existing as an ad-hoc JSON file on one node.

### 9.1. What to check early in CI

| Stage | Inputs / checks | Decision gate |
| --- | --- | --- |
| PR/code review | Changes to `seccompProfile`, policy files, OCI JSON, libs/runtime | Security owner review; no `Unconfined`/default allow outside approval |
| Build/image | Image digest, SBOM, dependency/runtime versions | Baseline for spotting syscalls that may shift across releases |
| Policy validation | JSON schema and valid syscall names, architectures, actions/errnos | Reject invalid profiles; never drop seccomp just to turn a job green |
| Unit/integration tests | Core functionality, errors, and shutdown under policy | Must pass before release; missing results must be `INCONCLUSIVE` |
| Staging/admission | Namespace PSS, distributed Localhost profiles, Pod actually runs | Valid Pods run; `Unconfined`/violating rules rejected |
| Canary | App errors, latency, restarts, node/runtime diversity, deny evidence | No regressions beyond organizational thresholds; rollback tested |
| Runtime | Policy drift, kernel/runtime updates, profile version on nodes | Alert on widened privileges or missing profiles; schedule re-tests |

**Workflow flow:**

```mermaid
flowchart LR
    SRC[Source + dependencies] --> BUILD[Build image + SBOM]
    BUILD --> PROF[Syscall assessment & profile revision]
    PROF --> CI[Profile validation + functional/negative tests]
    CI --> REG[Registry + artifact trust]
    REG --> ADMIT[Admission + node Localhost profile]
    ADMIT --> CANARY[Canary runtime]
    CANARY --> MON[Observability / rollback]
    MON -. On release or node change .-> PROF
```

Seccomp does not replace image vulnerability scanning or SBOMs: scanners reveal known component risks, while seccomp shrinks syscall surface if a process is exploited. A signed image with an `Unconfined` policy still carries runtime risk; a good seccomp profile with a malicious image can still perform damaging operations through permitted syscalls.

### 9.2. Evidence record for a profile release

```yaml
# Sample verification record, not a Kubernetes resource and contains no live test yet.
verification_id: SEC-SC-VERIFY-EXAMPLE-01
service: catalog-api
environment: security-lab
image_digest: sha256:REPLACE_WITH_REAL_DIGEST
profile_type: Localhost
profile_path: profiles/catalog-api-v3.json
profile_hash: REPLACE_WITH_REVIEWED_PROFILE_SHA256
platform:
  architecture: amd64
  kernel_version: REPLACE_WITH_OBSERVED_VERSION
  runtime_version: REPLACE_WITH_OBSERVED_CRI_VERSION
tests:
  - id: functional-startup
    expected: PASS
    observed: NOT_RUN
  - id: functional-http-and-database
    expected: PASS
    observed: NOT_RUN
  - id: functional-recovery-and-shutdown
    expected: PASS
    observed: NOT_RUN
  - id: seccomp-deny-selected-syscall
    expected: DENIED
    observed: NOT_RUN
status: INCONCLUSIVE
owner: platform-security
evidence_reference: REPLACE_WITH_SECURE_TEST_REPORT
```

Only once real tests run should `observed` be populated and `status` transition to `PASS`/`FAIL`. Do not embed traces containing secrets, tokens, or sensitive information in public issues. For `Localhost` profiles, record **checksums and node distribution methods** to verify the running file matches the reviewed version.

### 9.3. Managing Localhost files across multiple nodes

A cluster may gain autoscaled nodes, replace failed nodes, or mix `ARM64` and `amd64` nodes. If the profile is not delivered to new nodes, workloads may fail to start. To prevent drift:

1. Maintain a **profile catalog manifest**: name, hash, owner, associated image/workload, architecture/runtime compatibility, and approval status.
2. Use node provisioning/config management or a **hardened** dedicated operator/DaemonSet to distribute files; restrict write access to kubelet's seccomp root.
3. Verify profile presence before scheduling `Localhost` workloads, or target prepared node pools via orchestration workflows.
4. Capture profile-loading error events and alert; never fall back silently to `Unconfined`.
5. Roll out policies by rollback-capable revisions; before removing old files, verify no active workload still uses them.

Never let application Pods mount `hostPath` to modify seccomp policies on the host. If a profile-management agent needs node privileges, it is a **high-privilege workload** requiring separate threat modeling, minimal privileges, image provenance checks, and monitoring.

## 10. Risk-based rollout and rollback mechanisms

Seccomp sits at the kernel boundary; a flawed rule can let main features pass short tests yet fail under high load, signal handling, or connection recovery. Treat profile upgrades like application runtime changes.

### 10.1. Recommended rollout phases

| Phase | Scope | Promotion criteria | What to watch |
| --- | --- | --- | --- |
| **Preparation** | Threat model, image digest, and owned policy | Security goal, test plan, rollback, and node inventory ready | Actual baseline profile and runtime support |
| **Development/lab** | Equivalent workload, synthetic data | Functional + negative tests pass, no unclassified errors | Syscall trace, `errno` errors, process status |
| **Integration/staging** | Production-like workload, mocked or approved dependencies | Startup/recovery/shutdown, load test, and control group pass | Latency, restarts, liveness/readiness, app errors |
| **Canary** | Subset of Pods/nodes representing architectures/runtimes | No SLO/guardrail violations and no required syscalls denied | Error budget, performance, incidents, node events |
| **Controlled expansion** | Increase rollout share by workload group | Stable canary data, owner approval | Node profile drift, logs, and trace sampling |
| **Periodic review** | All policy-governed workloads | Review cadence and re-evaluation triggers defined | Kernel/runtime/image updates, feature changes, new CVEs |

**Never treat a single canary sample as proof of multi-architecture support.** If production runs `amd64` and `arm64`, or multiple CRI/libseccomp versions, test the full matrix. A profile can work on node A yet be unsupported or behave differently on node B.

### 10.2. Rollback decisions

Prepare answers for three scenarios ahead of time:

- **New profile causes functional regression:** revert to the prior approved revision for that workload/node pool, confirm Pod recovery, and preserve traces to make a minimal fix.
- **New profile fails to load on a node group:** halt rollout expansion, fix profile distribution or scheduling; never relax all Pods to `Unconfined`.
- **Dangerous syscall unexpectedly used:** do not automatically allow the syscall to keep the service running; trace the calling source and check for image/app tampering, escalating as a security incident if warranted.

Rollback choices must align with organizational risk policy; rolling back to a known profile cannot become a "permanently temporary" safeguard. If accepting risk to maintain service, document **owner, expiry, compensating controls, and re-verification plan**.

## 11. Seccomp exceptions and least-privilege principles

An application may require a syscall blocked by organizational policy—for instance, a node observability agent using BPF interfaces or a specialized kernel-interacting task. The answer must not be "enable `Unconfined` for the whole namespace." First ask:

1. Is the syscall truly needed for an approved task, or merely a side effect of a library, agent, or tracer?
2. Can it be separated into a **dedicated high-privilege workload** rather than granting it to an Internet-facing API?
3. Is there a lower-privilege alternative, such as a metrics API, device plugin, controlled Kubernetes API, or application redesign?
4. Can the profile be scoped to **one container, image digest, namespace, node pool, and version** instead of relaxing globally?
5. Do Linux capabilities, LSMs, user namespaces, network/IAM controls, and node patching substantially mitigate residual risk?
6. Who approves, who tests, and when must it be re-evaluated as kernels/runtimes or images change?

### 11.1. Exception record template

```yaml
# Governance record only, NOT a Kubernetes manifest.
exception_id: EX-SECCOMP-EXAMPLE-01
service: node-observer
scope:
  namespace: platform-observability
  container: observer
  node_pool: reviewed-observability-nodes
  image_digest: sha256:REPLACE_WITH_APPROVED_DIGEST
baseline_profile: RuntimeDefault
requested_change: allow_specific_reviewed_syscall_under_localhost_profile
syscall_name: REPLACE_WITH_CONFIRMED_SYSCALL
justification: REPLACE_WITH_VERIFIED_FUNCTIONAL_NEED
alternatives_considered:
  - use_a_supported_metrics_API
  - split_privileged_component_from_application
compensating_controls:
  - least_privilege_capabilities_and_RBAC
  - approved_image_provenance_and_registry_permissions
  - node_and_runtime_monitoring
verification:
  - functional_positive_test
  - unauthorized_syscall_negative_test
  - canary_rollback_test
owner: platform-engineering
risk_approver: designated-security-owner
expiry: REPLACE_WITH_APPROVED_DATE
review_trigger: application_or_kernel_or_CRI_upgrade
```

Before approval, establish `syscall_name`, argument constraints if needed, functional evidence, and impact scope. Never store `allow all syscalls` as a default exception. Link the record to the reviewed policy file, test report, and expiry date.

### 11.2. Seccomp does not replace other defense layers

Even a tight profile permits normal syscalls like `read`, `write`, `openat`, and `connect` when the app needs them. Through those legitimate syscalls, a compromised process can still read accessible files, exfiltrate data to reachable endpoints, or call Kubernetes/cloud APIs using its token. Combine:

- **Non-root**, `allowPrivilegeEscalation: false`, minimal capabilities, and avoiding `privileged`.
- **Narrowly scoped mounts/volumes**, read-only root filesystems where feasible, no sensitive runtime sockets/`hostPath` mounts.
- **Kubernetes RBAC, ServiceAccount token mounting, cloud IAM, and secrets** scoped to actual need.
- **NetworkPolicy/CNI, Service authentication/authorization**, and actual egress/ingress testing.
- **Build/registry controls:** image scanning, SBOMs, provenance, signature/trust policies, least-privilege CI/registry push permissions.
- **Runtime telemetry and incident response** to spot anomalous behavior even when syscalls are allowed.

*Defense in depth* requires controls addressing **distinct boundaries**, rather than duplicating one scanner and assuming an extra kernel layer exists.

## 12. Monitoring and drift detection in operations

Seccomp carries two parallel operational risks: **unintended privilege relaxation** (security regression) and **legitimate syscalls being denied** (availability/functionality regression).

| Signal source | What to monitor | Action on anomaly |
| --- | --- | --- |
| GitOps/PodSpec drift | `RuntimeDefault` changed to `Unconfined`, `Localhost` path altered, `seccompProfile` removed | Inspect deploying actor, review commit/policy, block non-compliant rollouts |
| Admission/audit | Pods rejected for seccomp policy, namespace PSS label edits, new exemptions | Distinguish valid tests from misdeployments/potential abuse |
| Kubelet/CRI logs | Failed to load `Localhost` profile, incompatible seccomp schema | Prevent silent fallback, fix node image/profile distribution |
| App logs, SLO metrics | Rising `EPERM`, `ENOSYS`, `SIGSYS`, 5xx, restarts, latency | Triage by image/profile/node/feature flag; consider rollback |
| Syscall audit/runtime sensor | Sensitive syscalls or new behaviors per captured telemetry | Verify source, execution path, false positives, and potential compromise |
| Node/profile inventory | Profile checksum mismatch across nodes, missing files, stale revisions | Restrict scheduling/restore profile, run controlled reconciliation |

### 12.1. Information to include in every alert

A useful event must answer **where, what, who, and with what evidence**:

```text
cluster / node / architecture / kernel & runtime version
namespace / Pod UID / container / workload owner
image digest / entrypoint / ServiceAccount
seccomp type / Localhost path / profile hash
syscall name & architecture (when accurate data is available)
action / errno / signal / timestamp
application impact / request or job correlation (where feasible and safe)
linked deployment change / CI run / exception ID
```

Uncontrolled logging of syscall arguments can expose filenames, credentials, or business data, so filter, redact, and apply proper retention/permissions. Do not merely alert on "syscall denies rising" without an owner and handling workflow; an alert routed to no on-call responder creates no response capability.

### 12.2. Distinguishing functional incidents from security incidents

**Scenario A — libc change breaks the app:** After an image upgrade, `catalog-api` raises `EPERM` on a thread initialization path. Staging logs and traces show the new profile omitted a runtime syscall. No signs of intrusion exist; this is a functional regression requiring rollback and controlled policy adjustment.

**Scenario B — workload abruptly switches to `Unconfined`:** A production Deployment changes seccomp from `RuntimeDefault` to `Unconfined` without a change ticket or exception. Even though the app keeps running fine, this is **security configuration drift**. Audit the deploy identity, Git/CI changes, rationale, and blast radius; restore policy and investigate if compromise indicators exist.

**Scenario C — unexpected sensitive syscall appears:** Runtime monitoring flags a syscall pattern outside a public API's baseline. Verify event accuracy, originating process, timing, image digest, privileges, and correlated signals; a single event does not immediately prove "container escape."

## 13. Seccomp-related incident response

When discovering relaxed policies, filter-induced runtime failures, or anomalous syscalls, follow structured steps:

| Step | Action | Purpose and limits |
| --- | --- | --- |
| **Confirm** | Cross-check PodSpec, node, runtime, profile checksum, image digest, deploy time, and alert source | Know whether it is a real policy error or bad data; avoid concluding from a single log |
| **Classify** | Unauthorized privilege expansion, blocked functionality, or suspected exploitation? | Choose appropriate urgency |
| **Contain impact** | Halt rollout, roll back to approved profile; isolate workload/node per playbook if compromise suspected | Never turn `Unconfined` into default mitigation, increasing risk |
| **Preserve evidence** | Retain audit, CI/registry events, PodSpec, profile file/hash, runtime logs, safe traces | Enable reproduction and root-cause analysis while limiting data leakage |
| **Root cause** | App syscall change, missing node profile, actor relaxing privileges, runtime bug, or anomalous activity | Separate bugs from attacks |
| **Remediate and recover** | Adjust app or scoped profile, update node/profile distribution, revoke credentials if exposed | Preserve functionality while narrowing syscall surface |
| **Re-verify** | Functional tests + negative tests + canary + SLO observation | Close issue only with evidence the policy actually works |
| **Improve** | Update threat model, policies, release gates, playbooks, and exception reviews | Reduce recurrence risk |

**Crucial note:** If evidence shows the node/kernel is compromised, editing a seccomp file or restarting the Pod is insufficient to declare the node safe. Trigger node investigation workflows, assess co-located workloads and related credentials, and consider clean node reimaging/redeployment per organizational incident response policy.

## 14. Capstone practice: tuning seccomp for `report-api`

### 14.1. Hypothetical context

A `report-api` service runs in the `reports-prod` Kubernetes namespace, receiving HTTPS via ingress, reading data from PostgreSQL, and generating on-demand reports. The application consists of an HTTP server and a rarely invoked export feature; during report generation, the program may launch a file-conversion utility. CI builds the image, creates an SBOM, scans the image, and pushes to the registry. Production uses two node groups, `amd64` and `arm64`, sharing the same CRI yet not guaranteed to share kernel/libseccomp revisions.

Operations wants to move from `RuntimeDefault` to a tighter `Localhost` profile allowing only functionally required syscalls. Initial observations:

- Report-read API paths and health checks have been tested under `RuntimeDefault`.
- No automated tests exist yet for **report export**, database errors, timeouts, SIGTERM, and rolling updates.
- A developer captured `strace` on an `amd64` machine, seeing syscalls for I/O, memory, threads, sockets, and process creation; it is unconfirmed whether those syscalls came from the main process or the export utility.
- A draft `Localhost` profile has been distributed to some `amd64` nodes, yet **not** to `arm64`.
- During export testing, the app occasionally logs `EPERM`, but no trace identifies the syscall or error source.
- One temporary workaround proposal is setting `seccompProfile.type: Unconfined` for the entire namespace.

**This is a hypothetical scenario**, not asserting an actual production vulnerability or incident. Learners must distinguish what is known, what needs verification, and which decisions are currently impermissible.

### 14.2. Practice tasks

1. Write a threat scenario from an API RCE to the syscall/kernel surface, detailing actor, foothold, preconditions, and potential impact. Do not assume RCE equates to node root.
2. Select an **initial baseline level** and explain why the draft `Localhost` profile must not be rolled out cluster-wide yet. Evaluate the appropriateness of the `Unconfined` proposal.
3. Build an **activity matrix** covering startup, HTTP happy path, export success/failure, database timeout, TLS/DNS, stress, SIGTERM, shutdown, and restart; assign owners, syscall collection methods, and evidence sources.
4. Classify trace-observed syscalls into essential, export-tool-only, likely instrumentation-only, unneeded sensitive, and unknown needing investigation.
5. Create a **policy changes table**: from `RuntimeDefault` to proposed profile, rationale per change, syscall/arguments if applicable, affected architectures/runtimes, and regression tests.
6. Create **a safe negative test** (e.g., a lab profile blocking `uname`) to verify filter attachment; state clearly it is not a production policy.
7. Diagnose `EPERM` via an evidence-based workflow, separating seccomp from file permissions, LSM, capabilities, and application bugs.
8. Design a node-group rollout plan ensuring profile files are distributed/verified before Pod scheduling, with rollback and re-evaluation triggers.
9. Write three measurable security requirements, each with a **positive test**, **negative test**, and acceptance criteria.
10. Draft an initial hypothetical evidence record in `INCONCLUSIVE` state; transition to `PASS` only once live tests run in an authorized environment.

### 14.3. Suggested worksheet

| Scenario / feature | Process / syscalls to verify | Confidence | Proposed profile action | Positive test | Negative test / evidence | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| API startup | Dynamic linker, thread init, config/secret file access | Partially unverified | Start with `RuntimeDefault`; narrow only after profiling | Pod ready and normal startup logs | Check seccomp status, profile revision | App/Platform |
| HTTP read/report | Sockets, event loop, TLS, DB access | Functional tests exist; lacks syscall coverage | Keep confirmed-needed syscalls | Call API and verify data | Try lab-blocked syscall without changing API policy | App/Security |
| Report export | Process creation, file I/O, helper utility syscalls | Unknown | Do not open new syscalls until clarified | Export matches format and checksum | Capture trace/errno in lab; check file perms/LSM | App/Platform |
| Database retry | Socket reconnect, timers, signals | Unknown | Inconclusive | Temporary DB fault recovers cleanly | Check events and retries under enforced profile | SRE |
| Graceful shutdown | Signal handling, log flush, child process wait | Unknown | Inconclusive | SIGTERM finishes within grace period | Check exit code, restarts, and log flush | SRE |
| ARM64 deployment | ABI and node profile compatibility | No profile on nodes yet | **Do not schedule new Localhost** onto unprepared nodes | ARM64 lab tests succeed | Missing-profile scenario detected; no silent fallback | Platform |

Note that "inconclusive" **is not evidence that a syscall must be allowed**. Every permission relaxation needs functional rationale and corresponding security tests.

### 14.4. Guidance answers for key decisions

**Decision 1 — Reject `Unconfined` for the entire namespace:** Switching all Pods to `Unconfined` strips syscall barriers from unrelated workloads, may violate PSS Restricted, and increases RCE exposure. The sound path is **keeping tested `RuntimeDefault`**, pausing the new `Localhost` profile rollout, investigating `EPERM` in a lab, and approving only scoped changes.

**Decision 2 — Tracing must cover export:** Rarely used export paths may invoke `execve`, process creation, filesystem, or new libraries. An allowlist built solely from health checks and HTTP reads easily breaks export. Do not blindly allow all process-related syscalls; exercise export, record the process tree, identify required syscalls, and compare against the baseline and potential tool replacements.

**Decision 3 — Test on both architectures:** The `Localhost` profile must be present and compatible on each node group. For ARM64, test profile/schema and all business paths; if the profile is not ready, prevent `Localhost`-using workloads from scheduling onto those nodes. Pinning workloads to AMD64 is only a controlled operational workaround if capacity/HA suffices and it is approved—never a substitute for an ARM64 support plan.

**Decision 4 — `EPERM` alone is inconclusive:** An `EPERM` log entry can stem from filesystem, capabilities, LSM, or seccomp. Use lab traces alongside profile revision, control tests, and audit to pinpoint which syscall was blocked. If required for export, rule edits need review and regression testing; if triggered by unintended code, keep it blocked and investigate code origins.

### 14.5. Sample acceptance criteria for specific requirements

**`SEC-SC-APP-01`:** Production `report-api` must run with `RuntimeDefault` or an approved `Localhost` profile, **never `Unconfined` or `privileged` outside owned, time-bound exceptions**.

```gherkin
Feature: Enforce seccomp policy for report-api

Scenario: Approved image and profile work correctly
  Given image digest is approved and the required profile is present on the node
  And the Pod is in a namespace with the expected admission policy
  When the application starts and processes the approved test suite
  Then startup, HTTP, export, retry and shutdown checks pass
  And the runtime profile revision is recorded as evidence

Scenario: Unconfined workload is rejected
  Given the namespace enforces Pod Security Standards Restricted
  When a Pod with seccompProfile.type Unconfined is submitted
  Then admission rejects the request for a seccomp-related reason
  And the rejection record includes environment and policy context
```

**`SEC-SC-APP-02`:** `Localhost` profiles may only be used on nodes holding a file with the approved hash/revision. **Positive:** worker runs across in-scope test nodes. **Negative:** missing profiles are detected and handled without silently switching to `Unconfined`.

**`SEC-SC-APP-03`:** CI/release must not relax seccomp actions or add syscalls to allowlists without owner/security review and test coverage. **Positive:** PR has review, valid policy, and passing functional/security tests. **Negative:** PR switching profile default to `SCMP_ACT_ALLOW` against policy is rejected by the gate.

### 14.6. Practice evaluation rubric

| Criterion | Meets expectations when |
| --- | --- |
| **Accurate model** | States actor, T0 privileges, syscall surface, and complementary barriers; never treats seccomp as a container VM |
| **Trace coverage** | Covers startup, main path, rare paths, failures, signal/shutdown, and all supported architectures |
| **Profile selection** | Recognizes `RuntimeDefault` value and risks of `Unconfined`/default allow |
| **Rule decisions** | Every edit has rationale, evidence, owner, ABI, and regression tests |
| **Verification** | Includes positive/negative tests and separates static/admission/runtime evidence |
| **Error handling** | Separates seccomp `EPERM` from other permissions; avoids arbitrary syscall allowances |
| **Rollout** | Canary, node distribution, rollback, expiry/exceptions, and drift monitoring are clear |

## 15. Common mistakes when tuning seccomp

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Tracing only startup and blocking unseen syscalls | Rare features, error handling, or shutdown may break | Capture across scenarios, measure coverage, and regression-test |
| Turning every observed syscall into an allowlist | Legitimizes instrumentation or unintended code paths | Review originating process, intent, and risk before allowing |
| Using `SCMP_ACT_ALLOW` as default and claiming hardening | Unlisted syscalls remain permitted | Separate lab tests from production policies; keep a strong baseline |
| Copying syscall names/numbers between AMD64 and ARM64 | ABI/path differences misfilter or crash apps | Test per specific architecture, kernel/libseccomp/runtime |
| Assuming `RuntimeDefault` is identical across runtimes | Default contents can vary | Review runtime versions and test on actual nodes |
| Treating `Seccomp: 2` in `/proc` as proof of right custom profile | Only confirms a filter exists, not revision/rules | Combine PodSpec, profile hash, and negative tests |
| Immediately opening a syscall upon seeing `EPERM` | Error may stem from DAC/LSM/capabilities or unwanted behavior | Triage using traces/audit and effective privileges |
| Returning `ENOSYS` for every blocked syscall | Can alter app logic and mask risky paths | Use only when fallback behavior is understood and tested |
| Expecting seccomp to block `openat` by filename | Seccomp-BPF cannot read path strings from pointers | Use filesystem permissions, mounts, LSM, and app controls |
| Enabling privileged so trace tools work in production | Opens far more barriers, defeating seccomp's goal | Observe in labs or via approved agents |
| Dropping seccomp to work around missing Localhost files | Relaxes production privileges and hides distribution bugs | Manage profiles via revisions, inventory, and scheduling |
| No negative tests | Unknown whether policy blocks target syscalls | Add harmless lab tests verifying expected errno/action |
| Enabling kill actions early without testing failure paths | Blocking a valid syscall can cause an outage | Phase strategies appropriately; add functional/failure tests |
| Seeing a syscall log and assuming it was blocked | `LOG` action can allow the syscall | Verify action, return value, and runtime evidence |
| Skipping RBAC/NetworkPolicy/image scans because seccomp exists | Surfaces outside seccomp's scope stay exposed | Layer defenses, linking threat model and supply chain |

## 16. Design, release, and operations checklist

- [ ] Workload, image digest, entrypoint, language/runtime, node architectures, and kernel/CRI versions are identified.
- [ ] Syscall risks are evaluated against specific assets and threat scenarios, not chosen merely because a tool exists.
- [ ] `RuntimeDefault` is applied explicitly or kubelet/runtime defaults are evidenced; never inferred from an omitted field.
- [ ] `Unconfined` and `privileged` are barred for normal workloads via admission; negative tests exist in target namespaces.
- [ ] If using `Localhost`, every schedulable node holds a valid profile, hashes/revisions are verified, and a rollback plan exists.
- [ ] Syscall inventory covers startup, main business paths, rare paths, failures, retries, TLS/DNS, signals, and shutdown.
- [ ] Tracing/auditing runs in authorized environments; sensitive data is redacted with bounded retention.
- [ ] Every new syscall/rule is reviewed: caller, business purpose, ABI, kernel privileges, risk, and alternatives.
- [ ] Default-allow lab profiles are separated from production enforcing policies; training snippets are never deployed as baselines.
- [ ] Positive tests verify valid functions, negative tests confirm kernel denial of chosen syscalls, and acceptance criteria are clear.
- [ ] `EPERM`/`ENOSYS`/`SIGSYS` and fallbacks are checked without conflating other permission errors with seccomp.
- [ ] Test matrix covers real architectures, runtimes, and node pools, not just a developer laptop.
- [ ] CI validates schema/policy diffs, code reviews, functional regressions, and image/registry trust; releases tie profile revision to image.
- [ ] Canary tracks errors, latency, restarts, denial/audit evidence, with owner and rollback thresholds.
- [ ] Exceptions have scope, approver, expiry, compensating controls, and re-evaluation triggers; no indefinite namespace-wide relaxations.
- [ ] Runtime monitoring/audit detects `Unconfined`, lost profiles, new syscalls, and profile checksum drift, backed by response playbooks.
- [ ] When dependencies, images, libc/runtimes, kernels, CRI, architectures, or business flows change, profiles are re-evaluated and re-tested.

## Conclusion

**Tailoring seccomp to actual behavior** is not copying a static syscall list, but building a **policy grounded in understanding the application, kernel, and deployment environment**, backed by falsifiable tests. A sustainable workflow is **starting with `RuntimeDefault`, observing genuine execution paths, classifying syscalls by need, restricting deliberately, testing positively and negatively, distributing `Localhost` profiles consistently, canarying, and continuously re-verifying**.

Within `DEVSECOPS_CONTAINER_SECURITY`, seccomp trims part of the kernel attack surface when a container is exploited, yet must go hand in hand with **non-root, minimal capabilities, seccomp/LSM enforcement, RBAC, secrets, networking, image provenance, registry protection, runtime monitoring, and incident response**. A good profile is one **proven sufficient for functionality, capable of blocking what needs blocking, clearly owned, and maintainable as software or platforms evolve**.
