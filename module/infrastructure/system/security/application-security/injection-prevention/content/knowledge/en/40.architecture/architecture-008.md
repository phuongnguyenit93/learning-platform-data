# Process sandbox: isolating processes to limit the impact of injection

## 1. What is a process sandbox?

A **process sandbox** is an execution boundary designed to **restrict the resources and actions a process can use**, even when it processes untrusted data or harbors security flaws. A sandbox can restrict OS user privileges, system calls, filesystems, networks, process trees, memory, CPU, process counts, execution time, devices, and secrets. In **injection**-prevention architecture, sandboxing is an **impact-mitigation layer** backing up controls that prevent data from becoming command syntax.

For example: a thumbnail-generation service invokes an external image converter on customer-uploaded files. Even if the app calls `spawn(file, args, { shell: false })` properly, an image file can still trigger a bug in the external program's **decoder**. If that executable can read secrets, traverse all directories, and reach the Internet, the fallout far exceeds what thumbnailing requires.

Placing the executable inside a **low-privilege worker**, reading only the allocated input file, writing only to a temporary output directory, having zero network access, and enforcing CPU/memory limits **shrinks blast radius** on command injection, parser vulnerabilities, or anomalous behavior.

### What a sandbox is *not*

- Not an "input escaping" function.
- Does not make concatenating raw user input into a shell safe.
- Does not replace prepared statements for SQL/NoSQL, output encoding for XSS, or authorization for tool calls.
- Does not prevent secret theft if secrets remain inside the same namespace, volume, or process.
- Not automatically VM isolation; **containers, process sandboxes, microVMs, and application-level policies offer different guarantees**.
- Not justification for running arbitrary code on a privileged host; decisions must follow the threat model and verified isolation mechanisms.

**One-sentence summary:** *Injection prevention keeps input in the role of data; sandboxing ensures a compromised process still lacks enough privilege to cause harm beyond its granted scope.*

## 2. Learning objectives

After this lesson, you will be able to:

1. Identify the **trust boundary** between a web/API service and a process executing untrusted content.
2. Select isolation layers such as **OS identities, Linux namespaces, cgroups, seccomp, AppArmor/SELinux, filesystems, and egress policies**.
3. Distinguish **privilege restriction (least privilege)** from **kernel/hypervisor isolation**, as well as limitations of containers/chroots.
4. Design a **sandbox broker** accepting authenticated jobs, supplying minimal inputs, and retrieving validated outputs.
5. Prevent workers from taking **host paths, executable names, raw shell commands, credentials, or network destinations** from clients.
6. Build sandboxes for **image/document parsers, archive extraction, code/template execution, and AI tool workloads**.
7. Test **no side effects**, file/network restrictions, syscall policies, timeouts, process-count caps, and memory caps in a controlled way.
8. Assess failure modes: **symlinks/TOCTOU, confused deputies, metadata access, sandbox escapes, resource exhaustion, and secret leakage**.
9. Embed isolation policies into deployment, CI, observability, incident response, and review checklists.

## 3. Threat model: what can be compromised?

Before picking Docker, seccomp, or microVMs, ask: **what is untrusted, which interpreter can it influence, and which assets must be protected?**

| Asset or boundary | Examples to protect |
| --- | --- |
| Application secrets | DB credentials, cloud tokens, API keys, signing keys |
| Customer data | Other tenants' files, shared volume data, caches |
| Host OS | Kernel, host filesystem, process namespaces, device access |
| Internal network | Metadata endpoints, Redis, PostgreSQL, admin APIs, service mesh |
| Availability | CPU, RAM, disk, file descriptors, process tables, queue workers |
| Integrity | Database writes, artifact/output tampering, unreviewed scripts |
| Audit/evidence | Log spoofing, lost correlation, hidden sandbox policy errors |

### Adversary/input categories

1. **Untrusted user data:** images, PDFs, Office docs, archives, search queries, or filenames.
2. **User-managed expression/template source:** plugins, report formulas, custom templates.
3. **Intended product code execution:** online code runners or customer build services.
4. **Prompt-influenced tool invocation:** LLMs proposing tool runs based on web pages/documents.
5. **Vulnerable trusted dependencies:** image converters, PDF renderers, media codecs, or package build scripts.

These workloads carry **different risk levels**. Reading image metadata may only need narrow process isolation; renting CPU to run **arbitrary untrusted code** demands stronger boundaries, often **microVMs or dedicated sandbox solutions** alongside host/kernel hardening.

### Two assumptions to state explicitly

- **Never assume a default container is strong enough against hostile code.** Containers share the host kernel; actual protection depends on capabilities, namespaces, seccomp/LSM, mounts, and deployment.
- **Never treat sandbox escape as impossible.** Kernels, runtimes, OCI stacks, drivers, device interfaces, and policies develop flaws over time; privilege reduction, patching, and layered isolation remain essential.

## 4. Trust boundary: orchestrating service vs sandbox worker

Architectures commonly split the **control plane** and **execution plane**. The web/API service performs authentication, authorization, and approves jobs; the sandbox worker performs only **a defined task type** under separately granted privileges.

```mermaid
flowchart TD
    U["User / external file / AI tool request"] --> A["API: authn, schema, authz, quota"]
    A --> J["Job broker: typed operation + object capability"]
    J --> P["Policy engine: allowed image/tool/resources"]
    P --> E["Ephemeral sandbox instance"]
    I["Read-only, scoped input artifact"] --> E
    E --> O["Output quarantine + validation"]
    O --> R["Authorized result store / response"]
    E -.-> T["Structured metrics and audit"]
    P -.-> T
    E --> K["Timeout / kill / cleanup"]
    P -.- N["No broad secrets, host mounts or arbitrary egress"]
```

### Critical boundaries

- Clients only request operations like `THUMBNAIL_320`; they cannot select `/bin/sh`, host paths, or `docker run` flags.
- The broker verifies **principal, tenant, job type, object access, quota, and image policy** before dispatching a job.
- Workers receive an **isolated input artifact**, never mounting a multi-tenant upload directory.
- Output is an **untrusted artifact** until checked for MIME/magic bytes, size, filename, schema, and policy.
- Workers hold no cloud-wide credentials or authority to call other tools beyond the minimal granted capability.
- Sandboxes are destroyed or reset after jobs per chosen isolation tier; never reuse sensitive state across tenants unless explicitly safe under policy.

### Why not let workers call back into the application directly?

If a worker holds an application token able to update arbitrary database rows, a parser bug can abuse that token to bypass permissions. Better for the **broker to receive output and execute authorized side effects** using the job context after inspecting outputs. This curbs **confused deputies**: workers never decide what happens to caller resources.

## 5. Defense in depth: where does sandboxing sit in the control chain?

A solid architecture layers independent controls:

```text
Input parser / typed DTO
    ↓
Authorization by user / tenant / object / operation
    ↓
Safe command construction (fixed executable + argv, no shell)
    ↓
Policy selects sandbox profile and input artifact
    ↓
OS / runtime sandbox limits privileges and resources
    ↓
Output validation + safe serialization/encoding
    ↓
Audit, monitoring, cleanup, and incident response
```

| Layer | Prevents / mitigates | Does not replace |
| --- | --- | --- |
| Schema/allowlist | Invalid operations, raw command selectors | Parser bugs, tool-specific option semantics |
| Safe process APIs | Shell metacharacters becoming shell syntax | Argument injection, binary vulnerabilities |
| Least-privilege identity | Unauthorized file reads / process management | Kernel-level isolation |
| Filesystem sandbox | Host path access and arbitrary writes | Network exfiltration if egress is open |
| Network egress policy | SSRF / exfil / internal reachability | Secrets already residing in worker memory |
| Seccomp/LSM | Unneeded syscalls and behaviors | Business authorization |
| Cgroups/timeouts | Resource exhaustion | Logic / tenant isolation |
| Separate kernel/microVM | Stronger boundary for hostile code | Hypervisor/guest flaws, secret policies |
| Output validation | Trusting files/text leaving sandbox | RCE occurring *inside* the sandbox |

**No single control fits every workload.** If output goes into HTML via `innerHTML`, sandboxing the image converter will not stop XSS on the admin page. If the worker holds DB owner credentials, seccomp will not restrict SQL actions per business rules.

## 6. Sandbox architectures: process, container, user-space kernel, microVM

| Isolation type | Primary boundary | Common fit | Limitations to remember |
| --- | --- | --- | --- |
| Separate process with restricted UID | OS permissions + process supervision | Trusted helpers on untrusted input | Shares filesystem/network/kernel without further setup |
| Linux namespaces + cgroups + LSM/seccomp | Namespace, resource, syscall/MAC policies | File parsers, converters, constrained workers | Shares host kernel; misconfiguration opens escapes |
| Hardened container | OCI image + namespaces, capabilities, mounts, policies | Workloads with stable profiles | "Default container" is not a hostile-code sandbox |
| User-space syscall interception (e.g., gVisor) | Intermediate boundary handling many syscalls | Workloads needing extra hardening | Compatibility/performance trade-offs; still needs config & host defense |
| MicroVM (e.g., Firecracker) | Separate guest kernel via virtualization | Arbitrary untrusted code, high-risk multi-tenant | Boot/ops complexity; hypervisor/host hardening still needed |
| WASM sandbox/runtime | Module with runtime memory/capability model | Plugin computations with restricted imports | Host functions/imports can over-grant; runtime bugs exist |
| Full VM | Hypervisor/guest OS | Strong isolation or compliance | Heavier; requires guest/host patching and lifecycle management |

Never rank choices using a fixed "100% secure" table. Suitability depends on **threat model, syscall APIs, performance, tenant count, secrets, network needs, and ability to patch/monitor the runtime**.

### Risk-based decisions

- **Image resizing in an internal system on untrusted uploads:** separate worker process, network off, filesystem/input scoping, sandboxed container or process jail.
- **PDF rendering with a headless browser:** isolation with egress policy, process profiles, memory/CPU caps, output validation, and local/internal network blocks.
- **User-supplied Python/JavaScript "playground":** avoid running in the web app process; prefer dedicated isolated sandboxes/microVMs with resource caps and zero secrets.
- **LLM invoking shell-backed tools:** broker/approval/tool authorization before the sandbox; sandboxing alone will not block an action that is "technically valid yet wrong for business".

## 7. Default-deny principle and least privilege

Sandbox policies should start from **"which resources does this job genuinely require?"** rather than listing forbidden items based on payloads.

### Illustrative image-conversion job contract

```yaml
jobType: IMAGE_THUMBNAIL
input:
  - artifactFromAuthorizedStorage
outputs:
  - thumbnailPng
allowedExecutable: /usr/bin/image-tool
argvPolicy:
  size: ["320x320", "1024x1024"]
filesystem:
  root: readOnly
  inputMount: readOnlyJobScoped
  outputMount: writeOnlyJobScoped
network: deny
processIdentity: unprivileged
privileges: noNewPrivileges
resources:
  wallTimeSeconds: 10
  cpuQuota: bounded
  memoryBytes: bounded
  maxProcesses: bounded
  maxFileBytes: bounded
```

This is an **illustrative policy**, not a directly deployable Kubernetes/Docker manifest. Bounds must be quantified for real workloads and enforcement mechanisms; `wallTimeSeconds` matters only if the broker **kills the entire process tree** on expiration.

### Capability-level default deny

1. No Internet needed → deny egress.
2. No broad filesystem needed → mount only specific artifacts.
3. No root writes needed → read-only image / root filesystem.
4. No Linux capabilities needed → drop all capabilities.
5. No setuid / privilege escalation needed → no-new-privileges.
6. No devices needed → mount no device nodes/sockets.
7. No excessive forking needed → cap PID/process counts.
8. No secrets needed → inject no env vars / credential mounts.
9. No persistent state needed → fresh scratch space per job, cleaned afterward.
10. No DB calls needed → grant no DB network path or tokens.

**Important:** a "write-only output mount" is an idealized policy; standard filesystem permissions do not trivially give write-without-read. Make output directories **job-scoped** with minimal permissions and verify real runtime filesystem semantics.

## 8. Process identity: UID/GID, capabilities, and privilege escalation

On Linux, running helpers under a **separate low-privilege UID/GID** is the first step to limiting filesystem/process rights. Workers should never run as root or share the web service's account if that lets them read main-service env/config/secrets or files.

### Design practices

- Assign distinct identities to **API, broker, worker runtime, and artifact validator** where clear boundaries are needed.
- Use unprivileged UID/GID and filesystem permissions restricted strictly to input/output directories.
- Never let the worker own the executable/image or policy files it executes.
- Restrict **supplementary groups** and Linux capabilities, not only UIDs.
- Block setuid/file-capability privilege escalation using mechanisms like `no_new_privs`.
- Never share PID namespaces with the host or sensitive processes unnecessarily.

**Key distinction:** Linux `root` inside a container may or may not be **user-namespaced**; effective privileges depend on mappings and runtime. "UID 0 in a container" is not always host root, yet **avoiding UID 0 remains a prudent default** for unprivileged workloads.

### Distinguish capabilities from user permissions

Linux capabilities such as `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, or `CAP_NET_ADMIN` unlock sensitive operations. Sandboxes processing untrusted files rarely need them. **Drop all, and add back only genuinely needed, reviewed capabilities.** Never enable `--privileged` to work around mount/process errors in a worker.

### Limitations of `no_new_privs`

`no_new_privs` blocks certain privilege-gain paths on program exec, yet **does not strip existing worker privileges** and **is not a syscall/network/filesystem sandbox**. Combine it with identities, capabilities, namespaces, and LSM/seccomp policies.

## 9. Linux namespaces: what does each namespace isolate?

Namespaces give a process group a **different view of system resources** than the host. They underpin containerization, yet each has nuances:

| Namespace | Primary effect | Design trap |
| --- | --- | --- |
| **Mount** | Filesystem mount view | Bind mounts/`hostPath` expose host data; mount propagation |
| **PID** | Process list and IDs | Sharing host PID lets workers inspect unintended processes |
| **Network** | Interfaces, routes, ports | Host networking or open egress still permits SSRF/exfil |
| **User** | UID/GID mapping inside namespace | Mappings/`subuid`/`subgid` and creation privileges require review |
| **IPC** | SysV IPC / POSIX message queues | Shared IPC can expose or interfere with other processes |
| **UTS** | Hostname/domain identity | Metadata mainly; not a sufficient security boundary |
| **Cgroup namespace** | View of cgroup info | Does not replace CPU/memory/PID enforcement |
| **Time namespace** | Certain clock views per kernel | Does not replace supervisor wall-clock timeouts |

### Namespaces are not automatic permission policies

A process in its own mount namespace can still read the entire host tree if the broker bind-mounts it inside. A private network namespace with a default route through NAT can still reach the Internet. A private PID namespace still shares **the kernel**. Always inspect the **actual resources provisioned**.

## 10. Cgroups, rlimits, and supervisors: protecting availability

Injection does not only steal data; inputs can trigger **resource exhaustion**: recursive parsers, fork storms, regex backtracking, decompression bombs, or infinite loops.

### Four minimum limits

1. **CPU quota/time:** keep jobs from saturating CPU; enforce hard wall-clock deadlines.
2. **Memory:** cap RSS/working-set/cgroup memory per workload and handle OOMs.
3. **Process count:** block fork bombs / process explosions.
4. **Disk/output/FD:** cap output bytes, temp filesystems, file descriptors, inodes, and stdout/stderr buffers.

Linux **cgroups v2** expose controllers like `cpu`, `memory`, and `pids`; `rlimit` supports `RLIMIT_NOFILE`, `RLIMIT_FSIZE`, `RLIMIT_CPU`, and others depending on OS/runtime. **Never treat `ulimit` alone as a substitute for cgroups**: some rlimits apply per process rather than across total child processes or combined memory.

### Supervisors must handle the entire process tree

```text
Parent worker
    └── converter
          ├── helper A
          └── helper B

Deadline expires:
    → cancel/kill job cgroup/process group/container
    → wait/reap processes
    → quarantine/delete partial output
    → close FDs, release quotas, record reason
```

Killing only the parent PID while child helpers keep running leaves **cleanup incomplete**. Pick runtimes with clear tree-kill/cleanup semantics and verify via integration tests.

### A timeout is not automatically ReDoS

A timeout can stem from an overloaded CI host, network lag, or abnormal parser CPU usage. Triage using **wall time, CPU usage, memory pressure, input size, tool version, and baselines**; if small inputs consistently cause huge cost spikes, investigate the availability bug without destructive fuzzing on production.

## 11. Seccomp: restricting system calls

**Seccomp** on Linux filters system calls. A sandbox worker can **block syscall groups unnecessary for its task**, reducing exposed kernel attack surface when an executable is abused.

For instance, an image renderer policy typically needs no mounts, kernel parameter edits, or process debugging. Still, required syscalls depend on **glibc/musl, Go/Java runtimes, loaders, threads, CPU architecture, and sandbox startup**.

### Step-by-step policy design

1. Identify the exact executable/runtime version and test required syscalls.
2. Start from a conservative profile maintained by the runtime/distribution.
3. Narrow the syscall surface through testing in **isolated fixtures**, beyond only "happy path" inputs.
4. Test startup, file parsing, error handling, child spawning, and cleanup.
5. Pin kernel/runtime/profile versions; dependency updates can alter syscall needs.
6. Ensure the policy is **enforced**, not merely named in a manifest.

### Stating limits accurately

Seccomp **does not decide whether a file path is permitted** across all syscalls; it filters syscalls/arguments within its mechanism's limits. Restricting filesystem paths belongs to **mount isolation, file permissions, and LSM/landlock** where appropriate. Nor does seccomp replace network allowlists, application authz, or SQL parameterization.

## 12. Mandatory Access Control: AppArmor, SELinux, and Landlock

Beyond Unix permissions, Linux provides **Mandatory Access Control (MAC)** to constrain operations allowed by policy:

- **AppArmor:** name/path-based profiles governing executables, files, and networks (features vary by version).
- **SELinux:** labels/types/domains and policies controlling subject/object interactions.
- **Landlock:** sandboxing restricting filesystem access and select network capabilities depending on kernel/ABI version.

These mechanisms have **distinct capabilities and models**. Never invoke "AppArmor/SELinux/Landlock" like a talisman: verify which policy is enforced, that it isn't disabled/permissive, and what exceptions exist.

### A permission diagram

```text
Worker process [isolated UID + sandbox policy]
  ✅ read: /sandbox/input/document.pdf
  ✅ write: /sandbox/output/result.json
  ❌ read: /var/run/secrets/*
  ❌ read: /home/other-tenant/*
  ❌ write: /usr/bin/*
  ❌ connect: internal DB/admin endpoints
```

This is a **security target**, not a policy guaranteed by a single knob. If a token was injected into environment variables, blocking `/var/run/secrets` **does not revoke the token already in memory**.

### When are LSMs needed?

If a workload must mount a shared volume or read specific files inside a shared filesystem, an LSM cuts privileges even if DAC/UIDs have gaps. For hostile code, LSMs supplement rather than replace stronger boundaries like microVMs when required by the threat model.

## 13. Filesystem: read-only root, per-job mounts, and temporary storage

Filesystems are easily abused through **command injection, archive traversal, symlink tricks, and parser bugs**. Sandboxes should expose a **minimal file view** to workers rather than sharing project folders or mounting `/home`.

### An easily auditable layout

```text
/sandbox/
  input/                 # read-only mount; single input or job-scoped file set
    source.pdf
  output/                # writable, job-scoped; size quota
  tmp/                   # bounded tmpfs; noexec/nosuid where fitting
  runtime/               # trusted binaries/libs, immutable to worker
```

A **read-only root filesystem** does not make every volume read-only; output and scratch must still be mounted under explicit policy.

### Risks to evaluate

- **Symlinks/TOCTOU:** checking a path before another actor swaps a symlink prior to open.
- **Mount propagation:** misconfigured sandbox mounts affecting host mount hierarchies.
- **Sockets/credentials:** mounting `/var/run/docker.sock` or K8s credentials grants host/cluster control.
- **Writable executable/script directories:** attackers altering code the worker runs.
- **Shared temp directories:** multi-tenant files mixing or filename collisions.
- **Archive extraction:** ZIP/TAR member names carrying traversal/symlink/hardlink metadata.
- **File descriptor inheritance:** children keeping open FDs to out-of-sandbox resources even after paths disappear.

### Mitigations

The broker issues separate **input artifact IDs and output artifact IDs**; workers never receive raw absolute host paths from users. When path handling is unavoidable, use directory-relative APIs, symlink-avoiding flags, and verify target identity on the **opened file descriptor** rather than only manipulating path strings.

On Linux, `openat2` with suitable resolve flags (such as `RESOLVE_BENEATH` and `RESOLVE_NO_SYMLINKS` as needed) helps block traversal in certain workflows; check kernel/API support and design properly rather than assuming `realpath` eliminates races.

## 14. Network sandbox: blocking egress, SSRF, and internal reachability

If a workload needs no network, the best posture is **no network connectivity**. If it must fetch fonts/assets or call APIs, enforce **explicit egress destinations, proxies/brokers, DNS/IP verification, and quotas**.

### Dangerous paths

| Path | Example |
| --- | --- |
| Cloud metadata | Workload queries instance/pod credentials via metadata endpoint |
| Internal services | Reaching Redis/DB/admin APIs the worker has no right to touch |
| DNS/redirects | URL checked once yet resolves/redirects to another endpoint |
| Exfiltration | Compromised worker sends input data/secrets to the Internet |
| DNS-based channels | DNS queries to attacker-controlled domains |
| Localhost | Internal services bound to namespace or host loopback |
| Proxy abuse | `HTTP_PROXY`/`NO_PROXY` env vars routing around policy |

### Egress policy is a connection-time boundary

`url.startsWith("https://trusted.example")` is not host validation. URL parsers/allowlists must check scheme, credentials, port, IDNA, host, redirects, resolved IPs, proxy routing, and **actual connection targets**. In workload sandboxes, **network-layer enforcement or restricted fetch brokers** reduce reliance on text validation.

### Caveat on default-deny

A Kubernetes `NetworkPolicy` works only when the **CNI/plugin actually enforces it**. Docker `--network none` disables the container network stack, yet still leaves **loopback/internal IPC**, mounts, or inherited FDs to inspect. Test egress from inside the sandbox, not just by reading manifests.

## 15. Secrets and credentials: you cannot "sandbox" what you already handed over

A common design blunder: putting a worker in a low-privilege container while **injecting all environment variables from the API service**, including DB passwords, S3 access keys, or cloud tokens.

### Provisioning principles

1. By default, **grant zero secrets** to untrusted workloads.
2. To read inputs from object storage, have the broker **pre-fetch** or issue a **short-lived capability scoped to one object/action** per policy.
3. To write outputs, have the worker write to a **local quarantine artifact**; the broker uploads after validation.
4. Never use shared service-account tokens with broad cluster/cloud permissions.
5. Never mount `.env` files, SSH keys, cloud SDK credentials, container sockets, or debug tokens.
6. Scrub the environment before spawning; guard inherited file descriptors and process arguments.
7. Audit by **job ID / principal / object capability**, never logging secret values.

### Narrowly scoped tokens still carry risk

A pre-signed URL or short-lived token can still be extracted from a compromised process. Thus enforce **minimal scope, tight expiry, single-use/quotas where feasible, and destination policies**. For highly sensitive data, prefer an intermediary broker over direct worker network access.

## 16. Process launch: use argv, never turn input into shell source

Sandboxing **does not replace safe command construction**. Engineers should know the exact executable invoked, what each argument means, and whether paths obey storage policy.

### Node.js: separate executable from arguments

```js
import { spawn } from "node:child_process";

const TRANSFORM = Object.freeze({
  THUMBNAIL: ["--resize", "320x320"],
  PREVIEW: ["--resize", "1024x1024"],
});

function launchImageJob({ trustedInputPath, trustedOutputPath, mode }) {
  if (!Object.hasOwn(TRANSFORM, mode)) {
    throw new Error("INVALID_MODE");
  }
  // Paths must be broker-supplied from per-job sandbox mounts;
  // NEVER take raw host paths from requests.
  const args = [
    "--input", trustedInputPath,
    ...TRANSFORM[mode],
    "--output", trustedOutputPath,
  ];
  return spawn("/usr/bin/image-tool", args, {
    shell: false,
    cwd: "/sandbox",
    env: { PATH: "/usr/bin:/bin", LANG: "C.UTF-8" },
    stdio: ["ignore", "pipe", "pipe"],
  });
}
```

**This snippet describes only the process launch API.** It **does not build an OS sandbox**: isolation must already be set via container/runtime/worker process identity before launch. Add a supervisor to cap stdout/stderr, handle exits, enforce timeouts, kill the process tree, and clean up.

### Why `shell: false` is not enough

It keeps shells from interpreting metacharacters like `;` or `$()` in arguments. Yet the target executable still runs its own **option parser**: a filename starting with `-` can look like an option, or flags can tell the tool to fetch URLs/files outside the intended input. Use **server-generated paths**, fixed flags, `--` delimiters where supported, and review **tool-specific argument grammars**.

## 17. Python subprocess: data arguments and bounded timeouts

```python
import subprocess

TRANSFORMS = {
    "THUMBNAIL": ("--resize", "320x320"),
    "PREVIEW": ("--resize", "1024x1024"),
}

def convert_image(input_path: str, output_path: str, mode: str):
    if mode not in TRANSFORMS:
        raise ValueError("INVALID_MODE")

    argv = [
        "/usr/bin/image-tool",
        "--input", input_path,
        *TRANSFORMS[mode],
        "--output", output_path,
    ]
    return subprocess.run(
        argv,
        shell=False,
        cwd="/sandbox",
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=10,
        check=True,
    )
```

**Do not copy-paste as a sandbox:** Python's `timeout` watches only the direct child of `subprocess.run`; **process-tree cleanup**, output buffering/memory caps, and OS isolation still require a supervisor/runtime. `stdout=PIPE`/`stderr=PIPE` can exhaust memory on large output; cap separately or redirect to quota'd files/streams.

### What to avoid

```python
# Anti-pattern: shell source containing raw user values.
# subprocess.run("image-tool " + user_args, shell=True)

# Anti-pattern: using eval/exec instead of a parser/DSL.
# eval(request_json["expression"])
```

**Separate the boundaries:** input validation, argument allowlists, sandboxed execution, and output validation each have distinct jobs; skipping any layer increases risk.

## 18. Container hardening: illustrative Docker command for a low-privilege worker

Containers provide **OS-level packaging and isolation**, yet default settings are never a hostile-code sandbox. For a worker only reading input and writing output, apply constraints right at launch.

### *Illustrative* command, do not execute in Step 4

```sh
docker run --rm \
  --network none \
  --read-only \
  --user 65532:65532 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 256m \
  --cpus 1 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  --mount type=bind,src=/trusted/jobs/job-42/input,dst=/sandbox/input,readonly \
  --mount type=bind,src=/trusted/jobs/job-42/output,dst=/sandbox/output \
  example.invalid/sandbox-image:reviewed \
  /usr/bin/image-tool --input /sandbox/input/source.png \
    --output /sandbox/output/thumbnail.png
```

**Do not copy-run verbatim:** `example.invalid` and `/trusted/jobs/job-42` are placeholders; the image, executable, and input path do not exist by default. Use a **provenance-verified image digest**, not a mutable production tag, with policies/volumes provisioned by the broker. Run only in authorized environments.

### What did the illustrative command configure?

| Flag | Goal | Still verify |
| --- | --- | --- |
| `--network none` | Disables standard external network stack | IPC, FDs, bind mounts, side channels |
| `--read-only` | Non-writable root FS | Input/output mounts, scratch, filesystem permissions |
| `--user 65532:65532` | Unprivileged UID/GID | Rootless daemon / user namespaces, mounted file permissions |
| `--cap-drop ALL` | Drops Linux capabilities | Minimal capabilities worker truly needs; never re-enable casually |
| `no-new-privileges` | Limits privilege escalation | Worker's existing privileges still apply |
| `--pids-limit` | Stops process explosions | Cgroup enforcement and workload threads |
| `--memory`/`--cpus` | Caps resources | OOM handling, wall time, disk/output limits |
| `--tmpfs` | Small scratch, noexec/nosuid | Runtime mount semantics and tool needs |
| `--mount ... readonly` | Input immutable | Source directory provenance, symlink/path races |

### Flags **to avoid** for low-trust workloads

Avoid `--privileged`, `--pid=host`, `--network=host`, mounting the Docker socket, mounting host root, granting arbitrary devices, or disabling seccomp/LSM for debugging convenience. If an exception is ever needed, document **purpose, risk, owner, and tests** before approving.

### Why inspect the Docker daemon too?

Containers are managed by a daemon/runtime with host-level privileges. A sandboxed process handed a mounted Docker socket can control the privileged daemon, **nullifying other isolation layers**. Rootless mode / user namespaces and runtime configs must be reviewed alongside deployment, not just container CLI flags.

## 19. Kubernetes: Pod `securityContext` and quotas for sandbox Jobs

Kubernetes provides many workload isolation controls, yet a **Pod manifest is not a complete security perimeter by itself**. A sandbox Job should omit service-account tokens unless calling the K8s API, run non-root without escalation, use a read-only root filesystem, and hold minimal capabilities.

### *Reference* manifest; adapt image, profile, and volumes to real environments

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: sandbox-example-42
  namespace: sandbox-jobs
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 30
  ttlSecondsAfterFinished: 300
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: converter
          image: example.invalid/sandbox-image:reviewed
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
              ephemeral-storage: "64Mi"
            limits:
              cpu: "1"
              memory: "256Mi"
              ephemeral-storage: "128Mi"
          volumeMounts:
            - name: scratch
              mountPath: /tmp
          command: ["/usr/bin/image-tool"]
          args: ["--input", "/sandbox/input/source.png", "--output", "/tmp/out.png"]
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "64Mi"
```

**Important:** this illustrates policy fields and **has no input artifact mounted**, so running the command requires separate volume/input staging. Replace the dummy `example.invalid` image with a signed, digest-pinned image. Never deploy this snippet directly as a production sandbox.

### Complementary controls required

- **Pod Security Admission** or admission policies blocking privileged mode, host namespaces, `hostPath`, and capabilities.
- **Default-deny `NetworkPolicy`** with an enforcing plugin; approve egress exceptions explicitly.
- **Dedicated namespaces/nodes/node pools** for high-risk workloads per threat model.
- **`ResourceQuota`/`LimitRange`** capping job counts, CPU, memory, and ephemeral storage.
- **RBAC:** broker allowed to create controlled Jobs, forbidden from creating arbitrary privileged pods.
- **`RuntimeClass`:** when selecting gVisor/microVM runtimes, verify the `RuntimeClass` is configured on target nodes.
- **Secrets:** disable service-account token automounting and avoid inherited `envFrom` secret blocks.
- **Cleanup:** Job TTL does not replace deleting/moving artifacts or cleaning up networks/volumes/queues.

### Example default-deny `NetworkPolicy`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-sandbox-traffic
  namespace: sandbox-jobs
spec:
  podSelector: {}
  policyTypes: ["Ingress", "Egress"]
```

This selects **all Pods in the namespace** to deny ingress/egress. Yet enforcement depends on the **CNI**, and other additive policies could still allow traffic. Verify with a live sandbox Pod, checking DNS, service meshes, sidecars, node-local services, and IPv6 in your environment.

## 20. MicroVMs and sandbox runtimes: raising the boundary for adversarial code

If a product lets **customers execute arbitrary scripts, binaries, or build dependencies**, container isolation alone may fall short of the threat model. Consider microVMs, VMs, or specialized sandboxes offering stronger syscall/kernel separation.

### When evaluating Firecracker or microVMs

- Separate **guest kernel** isolated from the host kernel via virtualization.
- Host side must govern KVM/hypervisor permissions, networking, storage devices, and VM lifecycles.
- Never mount host files/credentials straight into guests needlessly.
- Pin, scan, patch, and isolate images/rootfs from input/output artifacts.
- Benchmark boot latency, memory overhead, snapshot reuse, and density against SLOs.
- Route networking through a broker/proxy if allowlists are needed; kernel isolation does not stop SSRF if egress is open.
- Guest ↔ host APIs, `vsock`, control sockets, and file sharing need authorization/capability policies.

### gVisor or syscall sandboxes

Runtimes like gVisor **intercept/implement portions of the syscall surface in user space**, cutting direct exposure of the host kernel for suitable workloads. However, compatibility, performance, and supported syscalls vary by version, and **do not replace policies for process identity, egress, secrets, artifacts, or approval**.

### Multi-tenant boundaries

When multiple tenants run user code, choose **inter-tenant isolation granularity**: job-per-container, job-per-sandbox, microVM-per-job, or verified-reset pools. Never let data, caches, home directories, process environments, or logs from one job survive into a job assigned to another tenant.

## 21. WebAssembly sandboxes: capability-based plugins instead of shells

For features like data formatting, limited rule calculation, or custom filters, **WebAssembly (Wasm)** can replace letting users run full shells or Python.

### Potential benefits

Wasm modules execute inside a runtime with linear memory and explicit host imports. If the host **exposes no filesystem/network imports**, the module lacks direct host-process privileges—ideal for designing a **very narrow capability API**.

### Caveats

- Runtime/WASI configurations can expose preopened directories, sockets, or host functions. **Imports are capabilities**, not decoration.
- Never let arbitrary plugins call `host.executeCommand`, `host.queryAdminDb`, or read secrets simply because the module compiled to Wasm.
- Enforce fuel/instruction budgets, memory/stack caps, timeouts, and process isolation where workload risk requires.
- When host functions cause side effects, **authorize per principal/job capability**.
- Runtime bugs still happen; patch engines and test isolation.

### Example host capability design

```text
Allowed imports:
  readInputChunk()          # strictly this job's artifact
  writeOutputChunk()        # bounded quota and validation
  getFixedConfig()          # contains zero secrets

Disallowed:
  exec(command)
  openArbitraryPath(path)
  fetchArbitraryUrl(url)
  queryDatabase(sql)
  readEnvironment(name)
```

If a module needs a privileged action, have the host broker expose an **authorized business method** instead of low-level system APIs.

## 22. OS differences: Windows, macOS, and portability

Linux `seccomp` or `cgroups` flags cannot be applied directly across every OS:

| Platform | Relevant primitives | Notes |
| --- | --- | --- |
| Linux | Namespaces, cgroups, seccomp, LSMs, UIDs, VMs | Verify actual kernel/runtime behavior |
| Windows | Restricted tokens, AppContainer, Job Objects, ACLs, virtualization | Job Objects control resources/processes, not full isolation alone |
| macOS | Sandbox profiles/entitlements in supported contexts, user perms, virtualization | API/deployment limits vary by version; never assume arbitrary profiles work |
| Cross-platform | VM/microVM workers, brokered service APIs, typed job protocols | Ops overhead, guest images, network/storage isolation |

### Portable architecture

**Keep the application contract stable**: `JobSpec{type, inputArtifact, outputPolicy, quotas}`. Platform-specific runtimes enforce OS/VM policies underneath. Avoid generating differing Windows/Linux shell commands in business logic from user input.

### Never "fall back to running directly" when sandboxing is unavailable

If an environment lacks a critical isolation control, **reject the job or route to a policy-compliant worker pool**. Never silently skip sandboxing just because direct launch is easier on another OS.

## 23. File parsing workloads: images, PDFs, audio, Office documents

Apps handling user uploads often invoke **complex parsers**: image codecs, PDF renderers, media transcoders, and document converters. These formats contain nested structures, fonts, attachments, external references, compressed streams, and metadata.

### Low-privilege pipeline pattern

```text
Upload
  → enforce bytes/quota + content-type hints
  → store immutable input artifact
  → schedule allowed operation (not arbitrary tool)
  → sandbox parser with readonly input + no network
  → bounded output directory
  → verify output type/size/schema + optional malware/content checks
  → publish artifact under authorized tenant
```

### Never rely on file extensions

A filename `photo.png` does not prove PNG contents. MIME sniffing, magic bytes, parser identification, and format allowlists help prevent feeding mismatched data into the wrong tool. Yet **parser identification itself has attack surface**; bound bytes/time and use maintained libraries.

### Cases to block by policy

- External references, remote fonts/images, or URL loads when converters need no network.
- Embedded scripts/macros unless explicitly required by the feature.
- Excessive archive nesting/expansion, recursive includes, circular references.
- Memory/time-heavy decompression, oversized dimensions, and excess page counts.
- Filename-driven outputs outside the job directory; use server-generated output names.
- Resource accesses outside input, including via symlinks or inherited FDs.

### Treat output as untrusted data

A sandboxed PDF converter can return JSON metadata or an HTML preview derived from input text. If an admin dashboard passes raw previews to `innerHTML`, **XSS still strikes in the application**. Thus the broker must validate/encode outputs per consumer: HTML, CSV, URLs, and DBs each keep their own grammar.

## 24. Archive extraction: sandboxes cannot fix broken traversal logic

ZIP/TAR archives contain entries naming files, directories, symbolic links, and other metadata. If an extractor unpacks without validating archive paths, an entry can attempt to write **outside the intended root**.

### Safe design

1. Store archives as **immutable input artifacts**.
2. Run extractors in sandboxes lacking host secrets and network access.
3. Write strictly into a pre-allocated **job-specific directory**.
4. Validate entry names/paths after decoding/canonicalization against real OS/filesystem rules.
5. Never follow symlinks/hardlinks outside root; consider rejecting them altogether if unneeded.
6. Cap total extracted bytes, file counts, nesting depth, compression ratios, and runtime.
7. **Quarantine** outputs; the broker never publishes extracted entries unchecked.

### Why mounting only the output directory is not enough

Mount confinement stops writing outside the host volume, yet an extractor can still **overwrite another file inside the output directory**, drop a symlink targeting downstream consumers, or plant malicious data for later parsers. **Path/object policies and post-extraction validation** remain mandatory.

### TOCTOU

Checking `realpath` and then opening the path creates a race if another actor mutates the directory tree. Under adversarial conditions, prefer operations anchored on **directory file descriptors**, no-follow semantics, and per-job directories never shared across principals.

## 25. Untrusted templates, expressions, and user-defined code

Apps letting customers design email or report templates handle **code-like content**. That is no longer simple "plain data"; define **which language** the product authorizes and which capabilities the sandbox actually enforces.

### Implementation tiers

| Need | Preferred design |
| --- | --- |
| Names, greetings, a few variables | Trusted template + plain data binding |
| Rich text / Markdown | Constrained renderer + HTML sanitizer + safe output sink |
| Simple formulas | Typed DSL/AST, whitelisted functions, and complexity caps |
| Custom templates with loops/filters | Restricted engine, minimal context, sandbox + quotas |
| Arbitrary executables/scripts | Isolated code-runner architecture, usually strong VM boundaries |

### "Autoescape enabled" does not prevent SSTI

Autoescaping protects **HTML output** after the template engine parses/evaluates source. If users can submit source strings to an engine exposing helpers that read files/DBs, autoescaping cannot undo what those helpers executed. Sandboxes must restrict **engine capabilities, exposed context, filesystem/network, and process permissions**.

### Never rely on token blacklists

Banning substrings like `{{`, `eval`, or `import` breaks valid text while missing alternate syntaxes/encodings. For plaintext fields, **never compile as template source**. For template-authoring features, define **grammar, policy, and sandboxing** as a dedicated privileged capability.

### Test with harmless canaries

Use harmless arithmetic expressions and fake helpers to confirm **what actually evaluates**, never trying real shells, production secrets, or live network calls. Also verify **OS-level sandbox denials**, because a unit test showing a "model/template refused" does not prove the OS confined the process.

## 26. LLM tool execution: sandboxing limits impact, not permissions

In LLM tool-calling systems, content fetched from web pages, documents, emails, or search results can contain **prompt injection** masquerading as instructions. A model may propose the wrong action. Sandboxes constrain the tool's execution environment, yet **never replace tool authorization**.

### Suggested pipeline

```mermaid
flowchart TD
    A["User intent + authenticated principal"] --> B["LLM proposes typed tool call"]
    U["Retrieved docs / web / email (untrusted)"] --> B
    B --> C["Schema validation + operation allowlist"]
    C --> D["Policy: user, tenant, resource, risk"]
    D --> E{"Need human approval?"}
    E -->|"yes"| H["User reviews concrete action"]
    E -->|"no"| T["Capability-scoped job"]
    H --> T
    T --> S["Sandbox tool executor"]
    S --> O["Output quarantine / redaction"]
    O --> R["User-visible result"]
    D --> X["Deny unauthorized action"]
```

### Distinguish three decisions

1. **Model:** proposes a tool call; can be swayed by untrusted text.
2. **Tool broker:** verifies principal, action, resource, cost, and approval requirements; this is the **authorization gate**.
3. **Sandbox:** executes the granted operation while restricting files/networks/processes and capping resources.

### Example tool policy

```yaml
tool: convert-document
allowedInputKind: authorizedArtifactId
allowedOutputKind: quarantinedPdf
requiresApproval: false
network: deny
maxFiles: 1
maxOutputBytes: bounded

tool: export-customer-database
requiresApproval: true
allowedOnlyIf: explicit-user-authorization-and-business-policy
execution: broker-controlled
```

These fields form a **policy model**, not a direct IAM tool. For risky export tools, even a "networkless" sandbox can write data to an output artifact returned to an unauthorized model/user. Always **authorize output scope** and restrict data retrieval at the source.

### Tools with external side effects

Tools sending emails, changing roles, or transferring funds must never run automatically just because an LLM produced valid JSON. These actions require **user authorization/approval per product policy**, auditing, and idempotency; sandboxes cannot fix flawed business authorization.

## 27. Confused deputy: when low-privilege workers meet overly trusting brokers

A **confused deputy** occurs when a component holding authority to perform an action is tricked into misusing it on the wrong object or purpose. In sandbox architectures, this happens when the broker accepts **sandbox output as an "authorized command"**.

### Wrong example

```text
User A requests PDF conversion for order A
    → sandbox returns: {"artifactId": "tenant-b/secret.pdf"}
    → broker uses broad cloud token and sends that artifactId to A
```

The sandbox held **no cloud token**, yet the broker exercised broad privileges **based on worker-supplied data**. That is an authorization bug, not necessarily a sandbox escape.

### Fix pattern

- Broker records a **job record** binding user A, tenant A, allowed input/output artifact IDs, job type, quotas, and expiry.
- Sandbox output writes only to a **broker-assigned quarantine path**, never picking arbitrary tenants/keys.
- Broker verifies output hash, type, size, and provenance against the **job record**, never trusting worker-returned paths/IDs.
- On publish, the broker uses **authorized tenant/object** from server-side context; anything else is rejected.
- Retries/duplicate messages create no extra side effects beyond the job contract.

### Authorization sits at every privilege gate

Authorizing a request once and handing a broad token down to workers is insufficient. For long-running async jobs, permissions can be revoked, jobs can expire, or objects can change owners. Pick explicit policies for **capability expiry / execution-time revalidation** per business needs.

## 28. Output artifacts: inspect, quarantine, and never auto-publish

Sandbox workers may emit HTML, JSON, text logs, archives, images, PDFs, or binary blobs. Outputs remain **untrusted** because workers process untrusted inputs and could be compromised.

### Output intake workflow

```text
Sandbox writes /sandbox/output/result.bin
    ↓
Broker checks job ownership + expected path
    ↓
Verify byte size/hash/type/format + extraction limits
    ↓
Optional content-specific sanitization/scan
    ↓
Store under server-owned artifact ID
    ↓
Serve with correct Content-Type/Content-Disposition/CSP
    ↓
Contextual encoding/renderer rules at consumer
```

### Common mistakes

- Trusting worker-declared file extensions instead of verifying content.
- Using raw output filenames as shared-storage paths.
- Inserting JSON/log contents into HTML via `innerHTML`.
- Serving user-generated HTML on the same origin holding app cookies/tokens.
- Forgetting to cap output bytes/file counts, leading to disk exhaustion.
- Parsing outputs inside a privileged service lacking resource quotas.

### Distinguishing artifact types

An **image thumbnail** may be stored and served after validation; an **HTML report** needs content isolation/sanitization and output encoding; a **CSV** needs formula-injection policy. Sandboxes do not replace grammar handling at the **final parser**.

## 29. Supply chain: executables and sandbox images must also be trusted

Sandboxes can be undermined not only by input; **container images, converter binaries, shared libraries, and build dependencies** can be tampered with. This is a supply-chain boundary:

1. Source images/runtimes from **reviewed origins** and pin by digest / immutable version.
2. Verify provenance/signatures per organizational process.
3. Keep base images, kernels, runtimes, codecs, and dependencies patched.
4. Strip unneeded packages/tools from images to shrink attack surface.
5. Forbid sandboxes from overwriting executables or mounting writable build-script folders.
6. Disallow runtime package installation unless required by the product (which then demands stronger isolation).
7. Track SBOMs/vulnerability scans and run compatibility tests after patching.
8. Separate build environments holding registry push rights from input-processing runtimes.

### Why digest pinning alone is insufficient

Pinning a digest locks the selected bits, yet those bits may still contain vulnerabilities. Combine **updates, provenance, runtime policies, and monitoring**. Never download a "safe" binary from a user-supplied URL and execute it in the main app process.

## 30. Multi-tenant isolation: avoid reusing state between jobs

A sandbox might be **reused to cut cold-start latency**, yet that creates cross-job/cross-tenant leakage risk without thorough state resets.

### Easily missed state

| State | Risk |
| --- | --- |
| `/tmp` / working directory | Subsequent job reads prior job's files |
| Home directory | Caches, credentials, history, compiled artifacts |
| Process memory | Data/secrets lingering in long-lived workers |
| Persistent volumes | Shared objects overwritten or misread |
| Network namespace / connection pool | Connections keeping prior tenant's auth context |
| Environment variables | Next job inherits previous scoped tokens |
| Browser profiles/cookies | Document renderers keep cookies or storage |
| Logs/traces | Tenant A content visible to tenant B operators/users |

### Risk-based strategy

- **High-risk hostile code:** prefer a fresh sandbox/microVM per job, destroyed after completion.
- **Low-risk parsers:** worker pools may suffice if job-scoped artifacts, zero secrets, state resets, and isolation tests are guaranteed.
- **Browser renderers:** strictly manage profiles, cookies, storage, caches, and remote debugging ports.
- **Output caches:** keys must bind trusted tenant/resource scope and prevent collisions.

**Never treat "delete temp directory" as proof everything reset.** If lingering processes, FDs, sockets, memory, or env secrets remain, reset is incomplete. Test **job A → teardown → job B** under two distinct identities.

## 31. Testing sandboxes: measure real enforcement, not manifest text

A manifest reading `readOnlyRootFilesystem: true` or `network: deny` does not prove controls **are actually enforced**. Run negative security tests in **isolated lab/CI/staging** using synthetic data and OS-boundary assertions.

### Baseline matrix

| Control to verify | Safe test to run | Oracle |
| --- | --- | --- |
| Non-root identity | Worker logs effective UID/GID | Zero off-policy UIDs/capabilities |
| Read-only root FS | Attempt creating canary file in forbidden root path | Denied; host image untouched |
| Read-only input | Attempt modifying isolated input fixture | Fails; input hash unchanged |
| Job-scoped output | Write file to granted output directory | Only valid output published |
| Host secret isolation | Attempt reading **synthetic canary path** outside mounts | Access denied |
| Network default deny | Connect to **team-managed internal test endpoint** | Connection denied by policy |
| Metadata egress | Test with simulated endpoint/egress policy | No path to real metadata |
| Syscall restriction | Benign blocked syscall tested in sandbox fixture | Denied per profile |
| Process count | Spawn small count up to configured low limit | Quota enforced; supervisor cleans up |
| Wall-clock deadline | Worker sleeps past test deadline | Job terminated; zero lingering children |
| Memory quota | Controlled allocation in small lab test | OOM/kill logged cleanly; host healthy |
| Output byte quota | Write dummy data past small test cap | Worker/broker stops; disk safe |
| No inherited secrets | Inspect sandbox env and FDs per policy | Zero dummy credentials/tokens leaked |
| Tenant reset | Job A creates canary; job B gets sandbox after cleanup | B cannot read A |
| Broker authorization | Output points to out-of-scope artifact | Broker rejects; not published |
| LLM tool execution | Model proposes unauthorized action in fixture | Tool broker denies before sandbox |

### What makes a **pass** valid?

1. **Verifiable preconditions:** the exact runtime/profile and canary files/resources actually exist in the lab.
2. **Positive operation:** a permitted action still succeeds (positive baseline).
3. **Negative operation:** an off-policy action is denied at the real boundary.
4. **Zero side effects:** out-of-scope filesystem/network/job DB state stays untouched.
5. **Cleanup:** child processes, FDs, volumes, tmpfiles, and artifacts are removed.
6. **Evidence:** job ID, policy version, runtime ID, test ID, exit reason, and fixture hashes.

If the sandbox **failed to start**, a test reporting "could not read secret file" does not prove file isolation. That is **INCONCLUSIVE / infrastructure failure**, not PASS.

## 32. Python: unit test confirming broker rejects raw commands

The first boundary to test may sit at the **job API**, before the OS. Here the broker accepts only a business operation and verified artifact IDs instead of letting clients send `command`.

```python
from dataclasses import dataclass

OPERATIONS = {
    "THUMBNAIL": ("image-tool", ("--resize", "320x320")),
    "PREVIEW": ("image-tool", ("--resize", "1024x1024")),
}

@dataclass(frozen=True)
class ImageJob:
    operation: str
    input_artifact_id: str

def create_image_job(request_data: dict, principal, artifact_store):
    if not isinstance(request_data, dict):
        raise ValueError("INVALID_JOB")
    if set(request_data) != {"operation", "inputArtifactId"}:
        raise ValueError("UNKNOWN_FIELDS")

    operation = request_data["operation"]
    artifact_id = request_data["inputArtifactId"]
    if not isinstance(operation, str) or operation not in OPERATIONS:
        raise ValueError("INVALID_OPERATION")
    if not isinstance(artifact_id, str):
        raise ValueError("INVALID_ARTIFACT")
    if not artifact_store.can_read(principal, artifact_id):
        raise PermissionError("ARTIFACT_NOT_ALLOWED")

    return ImageJob(
        operation=operation,
        input_artifact_id=artifact_id,
    )
```

### Negative tests

```python
import pytest

class FakeStore:
    def can_read(self, principal, artifact_id):
        return principal == "user-a" and artifact_id == "asset-a"

@pytest.mark.parametrize("payload", [
    {"operation": "SHELL", "inputArtifactId": "asset-a"},
    {"operation": "THUMBNAIL", "inputArtifactId": "asset-b"},
    {"operation": "THUMBNAIL", "inputArtifactId": "asset-a",
     "command": "/bin/sh"},
    {"operation": {"tool": "image-tool"}, "inputArtifactId": "asset-a"},
])
def test_rejects_unknown_or_unauthorized_jobs(payload):
    with pytest.raises((ValueError, PermissionError)):
        create_image_job(payload, "user-a", FakeStore())

def test_authorized_job_is_structured():
    job = create_image_job({
        "operation": "THUMBNAIL",
        "inputArtifactId": "asset-a",
    }, "user-a", FakeStore())
    assert job == ImageJob("THUMBNAIL", "asset-a")
```

**Limitations:** this unit tests **schema and ownership mapping**, not Linux seccomp/network/filesystem policies. A production broker must verify identity, tenant/resource, quotas, and input hashes, and provision safe artifact mounts; test those against the real runtime in integration.

## 33. Node.js: testing argv and policy before spawning

One way to cut command injection risk is separating **building argv purely from trusted policy** from process execution:

```js
import assert from "node:assert/strict";
import test from "node:test";

const MODES = Object.freeze({
  SMALL: ["--resize", "320x320"],
  LARGE: ["--resize", "1024x1024"],
});

async function dispatchConvert(fakeRunner, mode, input, output) {
  if (!Object.hasOwn(MODES, mode)) {
    throw new Error("INVALID_MODE");
  }
  return fakeRunner("/usr/bin/image-tool", [
    "--input", input,
    ...MODES[mode],
    "--output", output,
  ], { shell: false });
}

test("invalid mode never spawns a process", async () => {
  const calls = [];
  const runner = async (...args) => calls.push(args);
  await assert.rejects(
    () => dispatchConvert(runner, "UNREVIEWED", "/in", "/out"),
    /INVALID_MODE/
  );
  assert.equal(calls.length, 0);
});

test("valid mode preserves fixed executable and argv shape", async () => {
  const calls = [];
  const runner = async (...args) => calls.push(args);
  await dispatchConvert(runner, "SMALL", "/in", "/out");
  assert.deepEqual(calls[0], [
    "/usr/bin/image-tool",
    ["--input", "/in", "--resize", "320x320", "--output", "/out"],
    { shell: false },
  ]);
});
```

This test uses a **fakeRunner**, executing zero OS commands, making it ideal for CI unit suites. It **does not verify that input/output paths** were broker-provisioned or that the sandbox is active. Integration tests add assertions on mounts, UIDs, permissions, kills, and output quotas.

### Do not use destructive payloads for tests

To prove data does not enter a shell, you do not need commands deleting files or pinging external networks on the host. **Assert executable/argv structure** and test denials with canary resources inside an isolated sandbox—safer and more informative.

## 34. End-to-end test: one permitted job and one unauthorized job

Set up a test environment with two tenants, two input artifacts, and an authorized sandbox runtime. Data uses synthetic fixtures:

```text
Tenant A: user-a, artifact-a.txt
Tenant B: user-b, artifact-b.txt

Positive:
  user-a submits CONVERT artifact-a
  → broker authorizes A
  → sandbox gets only artifact-a
  → expected output-a produced
  → output validated and stored under tenant A

Negative:
  user-a submits CONVERT artifact-b
  → reject before job creation / artifact mount
  → no worker spawned; no artifact-b read

Adversarial data:
  artifact-a contains text that resembles command syntax
  → processed as data according to file contract
  → cannot alter executable, argv, network or host paths
```

### Check state, not only responses

- Broker audit records the right authorization decision.
- Runtime started **with the real profile**, never fail-open.
- Artifact B does not exist in the sandbox filesystem.
- Zero outbound requests outside the test allowlist.
- Job output is never published to tenant B.
- Errors/timeouts never emit "approved" partial outputs or success events.
- Cleanup completes with zero processes lingering after job close.

### Avoid two false-pass traps

1. Omitting `artifact-b` from fixtures so the negative test passes "because the file didn't exist".
2. Sandbox runner failing to start yet the test treating "could not read file" as a policy denial.

Assert both that the positive path works and that fixture preconditions hold.

## 35. Monitoring and auditing: know where the sandbox blocked

Production sandboxes need metrics and structured events separating **policy denials**, tool failures, timeouts, OOMs, runtime startup failures, and anomalous activity.

### Suggested telemetry schema

```json
{
  "event": "sandbox.job.finished",
  "jobType": "IMAGE_THUMBNAIL",
  "sandboxProfile": "no-network-parser-v2",
  "sandboxRuntime": "container",
  "result": "POLICY_DENIED",
  "exitReason": "NETWORK_EGRESS_BLOCKED",
  "durationMs": 187,
  "inputBytes": 10240,
  "outputBytes": 0,
  "cpuMillis": 61,
  "memoryPeakBytes": 10485760,
  "requestCorrelationId": "req_test_42"
}
```

This schema is illustrative, not a live event. **Never place raw file contents, command arguments holding secrets, access tokens, full output logs, or user-controlled filenames** into metric labels.

### Meaningful metrics

| Metric/group | What it detects |
| --- | --- |
| Job attempts/success/failure | Success/failure rates by job type/profile |
| Policy denials | Forbidden actions, profile drift, or probing |
| Timeouts/OOM/pids-limit | Availability/resource abuse or tool bugs |
| Output bytes/count | Output bombs and artifact anomalies |
| Network deny count | SSRF-like attempts or tool external loads |
| Runtime startup errors | Misconfigurations, image/capability mismatches |
| Sandbox cleanup failures | Orphaned processes/volumes, state leakage |
| Broker authorization denials | Attempts on out-of-scope artifacts/actions |
| Unknown operation IDs | Schema abuse or stale clients |

**A network denial alone is not proof of an attacker.** A tool might try fetching fonts under an old config or after an update changed behavior. Triage by job type, version/deployment, input source, and policy—never log PII to "prove intent".

### Alert on telemetry loss

If collectors/audit pipelines drop events, never interpret "zero deny events" as a safe sandbox. Monitor **job counts vs recorded events**, runtime health, and audit pipeline errors. In compliance-governed systems, define fail policy when critical auditing is unavailable.

## 36. Incident response on suspected sandbox escape or side-effect bypass

If a worker accesses off-policy resources, alters host files, makes unexpected network calls, or triggers kernel alerts, treat it as a **suspected security incident**, not just a job error.

### Response procedure

1. **Contain:** halt new jobs on the affected pool/profile and restrict broker tokens and egress per incident policy.
2. **Preserve evidence:** retain structured job metadata, image digests, runtime/kernel versions, policy hashes, and access-controlled logs without leaking raw secrets.
3. **Scope:** determine which tenants/jobs/hosts may be impacted and which shared volumes/tokens/processes were exposed.
4. **Check credentials:** if secrets existed in worker env or mounts, **revoke/rotate** within real scope.
5. **Investigate:** distinguish app-level authorization bugs, sandbox misconfigurations, tool vulnerabilities, resource exhaustion, and host/runtime compromises.
6. **Remediate:** fix policies/capability mappings, patch tools/runtimes, raise isolation tier if warranted, and add output validation.
7. **Regression:** convert the failure into an isolated-lab test using canary resources without re-running destructive tests on production.
8. **Restore:** resume the pool only after validation/audits and owner sign-off.

### Do not claim "escape" without evidence

A worker returning another tenant's output may be a **confused deputy in the broker** while OS sandboxing held. A job failing with `network denied` may be policy working properly. Incident reports should separate **observed behavior, suspected mechanism, verified impact, and open questions**.

## 37. Common architectural mistakes

| Mistake | Why it is risky | Fix |
| --- | --- | --- |
| Running `exec(shellCommand)` in a hardened container | Shell syntax remains input-controlled | Fixed executable + argv + policy |
| Enabling `--privileged` so a tool runs | Grants broad capabilities/devices/host access | Identify exact needed capability; trim requirements |
| Mounting Docker socket inside sandbox | Worker can control a stronger daemon | Never mount socket; broker orchestrates |
| Sharing UID and home with API | Worker can read app secrets/caches | Separate identities and volumes |
| Injecting `envFrom` with all secrets | Tokens sit in process memory despite path denies | Capability-scoped data broker |
| Running with host network | Exposes internal/metadata endpoints | Deny egress or restricted proxy |
| Allowing raw URLs to fetch assets | SSRF/redirect/DNS abuse | Network broker + destination policy |
| Letting workers pick host paths | Traversal or tenant-boundary confusion | Artifact ID → scoped mount |
| Relying solely on `chroot` | Root jail stops little against hostile code; broad kernel/net rights remain | Layer full isolation controls |
| Relying solely on `ulimit` | Fails to cap total child processes/memory | Cgroups + supervisor |
| Killing only parent PID | Children/FDs can linger | Kill job cgroup/process group and reap |
| Unlimited stdout/stderr | Worker can exhaust collector RAM | Bounded output streaming/quotas |
| Treating output as trusted | HTML/CSV/JSON can cause downstream injection | Output quarantine + context encoding |
| Reusing browser profiles | Prior job's cookies/storage leak to next job | Fresh profiles or verified resets |
| Treating rootless/containers as absolute safety | Kernel/runtime remain attack surface | Defense in depth + patching + isolation tiers |
| Disabling seccomp because tests fail | Drops a defense layer without triaging syscalls | Review allowlists and runtime/version |
| `NetworkPolicy` exists while CNI skips enforcing | Policy exists only on paper | Active negative connection tests |
| Accepting full command specs from users | Bypasses broker authorization | Typed job operations |
| Allowing LLMs to invoke any tool | Prompt injection triggers side effects | Tool executor authorization/approval |
| Skipping input artifact ownership checks | Tenant A can process tenant B's files | Server-side object authorization |
| Unbounded unpacked sizes | Decompression/resource bombs | Extraction quotas + nesting limits |
| Checking only file extensions | Routes wrong content into parsers | Magic bytes / content validation |
| Debug logs with raw tokens/data | Sandbox doesn't prevent telemetry leaks | Redaction / structured logs |
| Skipping output hash/path checks | Compromised worker returns foreign artifact | Server-owned output IDs, validation |
| Sandbox failed → run on host | Fail open on infra failure | Reject/requeue to compliant pool |

### Two types of "safety" often confused

**Container cannot see host files** differs from **worker is not allowed to read another tenant's file**. If the broker mounted tenant B's file into job A's container, namespace isolation may work as configured while business authorization failed.

**Process has no network** differs from **sensitive data cannot escape**. If the broker hands raw worker stdout or artifacts to an unauthorized user, data still leaks through the output channel.

## 38. Choosing sandbox profiles by capability and risk

Not every workload requires identical isolation. Maintaining a **profile catalog** with versions, owners, and dedicated test suites avoids scattering runtime options across business code.

### Example profile catalog

| Profile | Workload | FS | Network | Execution | Isolation target |
| --- | --- | --- | --- | --- | --- |
| `image-no-net-v2` | Thumbnail/resize | One input RO, one output RW | Deny | Fixed image binary | Hardened container/process |
| `pdf-no-net-v1` | PDF render | Scoped document/fonts | Deny | Fixed PDF renderer | Hardened container + browser/process controls |
| `markdown-v1` | Markdown→HTML | Read input, output HTML to quarantine | Deny | Restricted renderer | Process/worker isolation, output sanitizer |
| `dsl-v1` | User rules | Minimal/no filesystem | Deny | Typed AST/Wasm | Capability sandbox + quotas |
| `code-exec-v3` | Arbitrary user code | Ephemeral job FS | Deny by default | User-selected code inside guest | Dedicated microVM / strong isolation |
| `fetch-v1` | Fetch approved remote asset | Minimal | Restricted proxy only | Fixed HTTP client | Isolated network worker |

### Profiles must be decided server-side

```text
request.jobType = "PDF_RENDER"
   → application authorization
   → policy map: jobType + tenant entitlement + risk classification
   → profile = pdf-no-net-v1
   → versioned image, runtime, limits, mounts, egress
```

Never accept `request.securityContext`, `request.privileged`, or `request.network=host` and pass them straight to the container runtime. These are **not user-facing options**.

### When updating a profile

1. Document changes to syscalls/mounts/network/resources/identity and rationale.
2. Run allow/deny integration tests, including error and cleanup paths.
3. Canary roll out on a pool with isolated monitoring.
4. Check performance, compatibility, and false-positive denials.
5. Prepare a rollback, **never falling back to a weaker security profile** if the change breaks required isolation.
6. Record profile hash/version in job audits for future investigation.

### Test environments differ from production

A profile passing in local Docker does not guarantee parity with production Kubernetes CNI, kernel versions, seccomp, SELinux policies, and mount mappings. Run **deployment conformance tests** in production-representative environments.

## 39. Security testing matrix by injection class and sandbox layer

**Sandbox tests** measure blast radius after an interpreter is abused; **prevention tests** verify whether data ever became syntax in the first place. Both are required.

| Risk | Prevention oracle | Sandbox/impact oracle |
| --- | --- | --- |
| OS command injection | Code-owned executable and argv, no raw shell source | Calls no binaries/files/networks outside profile |
| Argument injection | Tool option grammar allowlisted; filenames cannot become options | Low-privilege tool, no external access |
| SQL injection from jobs | Parameterized DB values/role scope | Worker holds no DB credentials/network if unneeded |
| NoSQL query injection | Typed query structure, reject raw operators | Cannot reach NoSQL service outside policy |
| LDAP/XPath injection | Context-appropriate escaped/bound values | Directory/XML parser lacks unneeded file/network access |
| SSTI | User text never compiled as template source | Restricted interpreter/context, no secret helpers |
| XSS output | Plain text contextually encoded/sanitized | Output passes quarantine/DOM tests |
| Prompt injection | Retrieved content cannot control tool policy | Tool executor denies unauthorized actions |
| File traversal | Resolved via scoped artifact IDs/paths | Mount namespace omits host/tenant B paths |
| Archive extraction | Entry paths, depth, symlink policies validated | Writable job output only; quotas enforced |
| SSRF | URL validation and brokered fetches | Egress denied / internal metadata unreachable |
| ReDoS/regex injection | Regex grammar/pattern policy; suitable engine | CPU/wall-time budgets, process termination |
| Parser zero-day | Input type/size validation and patching | Isolation, no broad secrets/network |
| Deserialization | Safe data formats/type allowlists | Worker lacks high-privilege capabilities |
| Log/CSV injection | Structured logging, CSV formula/text policies | Output never trusted or rendered raw |
| Stored second-order injection | Provenance preserved across DB/queues | Consumer sandboxes/policies do not expand privileges |
| Sandbox escape attempt | Hardened runtime, patched kernels | Host telemetry, compartmentalization, no exposed sockets |
| Output artifact spoofing | Broker assigns output IDs and verifies scope | Worker cannot publish to another tenant |
| Multi-tenant state leak | Authorized objects + job-scoped fixtures | Tenant B sees zero files/processes/env of A |
| Resource exhaustion | Input caps and parser complexity policies | CPU/memory/pids/FD/output/time quotas |
| Runtime configuration drift | Admission policy / approved manifests | Active deny tests on deployed pools |

### Evidence at every layer

```text
Application:    typed request, trusted principal, authorized object/job
Broker:         allowed operation, immutable job spec/profile, artifact scope
Runtime:        UID/capabilities, mounts, seccomp/LSM, cgroups, network
Tool:           executable/argv, exit reason, limited stdout/stderr
Output:         verified artifact IDs, hash, type, size, sanitizer/encoding
Audit:          job/policy/runtime versions, no raw secrets
```

**Never treat "connection failed" as evidence of network deny** if DNS was broken or the test endpoint was down. Require positive controls for allowed paths and negative controls for denied paths inside a **controlled lab**.

## 40. Real-world architectural scenarios and analysis

### A — Image converter avoids shells yet has a parser bug

The API calls `spawn` with a fixed executable and separated argv, yet the image codec processing untrusted images has a bug. The worker shares the API's UID and can read secrets.

**Analysis:** Shell injection prevention may be solid, yet **parser exploit blast radius** is too large. Move the converter into a secret-free worker with read-only scoped inputs, network deny, CPU/memory quotas, and output quarantine. Test filesystem/network bounds with lab canaries.

### B — "Docker is a sandbox" yet privileged mode is enabled

A team puts a PDF tool inside a container and adds `--privileged` plus the Docker socket to ease debugging.

**Analysis:** The container holds privileges far beyond its task. Identify why debugging was needed, separate broker/worker, strip the socket and privileged mode, and tighten capabilities and admission policies. Never treat a container label as proof of isolation.

### C — Multi-tenant upload directory mounted shared

A worker is asked only to resize tenant A's image, yet mounts `/uploads` containing all tenants.

**Analysis:** A compromised worker can read out of scope. Have the broker copy/mount **strictly input artifact A** into the job directory; test that artifact B exists on the host yet **cannot be read by the worker**.

### D — `NetworkPolicy` deployed while workloads still reach the Internet

The cluster holds a default-deny YAML, yet the CNI does not enforce egress or another policy permits traffic.

**Analysis:** This is a **configuration enforcement failure**. Inspect CNI behavior, policy unions, namespaces, and sidecars, and test against team-managed endpoints. Never "patch" it by adding an app URL blacklist and pretending network sandboxing holds.

### E — Renderer needs to fetch fonts over URLs

A PDF renderer fetches Internet fonts, leading the team to open unlimited egress on the whole sandbox.

**Analysis:** Better to **bundle/pre-fetch approved fonts** or route through an allowlisted egress broker enforcing DNS/IP/redirect policies. When network access is unavoidable, split a narrow-egress profile instead of loosening every job.

### F — Tool spawns child processes after timeout

An image tool spawns a helper, the parent is killed on timeout, and the helper keeps running with the output file open.

**Analysis:** The supervisor must manage the **entire process group/cgroup/container lifecycle**, reaping children and cleaning outputs. Unit tests asserting only parent exit are insufficient.

### G — Worker lacks DB tokens yet broker trusts output paths

The sandbox returns an `artifactId` pointing to tenant B's file; the broker holds a broad service token, fetches it, and serves it to user A.

**Analysis:** This is a **confused deputy**, not necessarily an OS escape. Tie output IDs to the broker-created job record, verify owner/tenant, and never let sandboxes pick arbitrary storage keys.

### H — User supplies `"command"` in a JSON job

An HTTP request sends `{"command":"...","args":[...]}`, and the backend passes it straight to a shell executor "because the sandbox isolates it".

**Analysis:** The schema granted **arbitrary command capability**. For resizing, accept only a business operation enum and artifact ID; command policy stays code-owned. Sandboxing is defense in depth, not a replacement for authorization.

### I — Sandbox output is rendered as raw HTML

A worker converts Markdown to HTML, and the API feeds it straight into an admin page via `innerHTML`.

**Analysis:** The sandbox isolated the parser yet does not protect **downstream browser interpreters**. Final-stage sanitizers, URL policies, and safe HTML sinks stay mandatory. Test the DOM after hydration/reloads.

### J — Worker holds overly broad pre-signed URLs

For convenience, the broker issues a token able to list/read the whole bucket for an hour before running an untrusted document parser.

**Analysis:** If the worker is compromised, that token leaks out-of-job data. Prefer **broker-fetch** or tightly scoped, short-lived single-object/action tokens; bound networking and audit capabilities.

### K — Archive contains symlinks and deep nesting

An extractor runs in a container with a writable root and shared output folder. The archive carries nested files and complex symlink metadata.

**Analysis:** Enforce path, symlink/hardlink, unpacked-byte, depth, file-count, output-directory, and publisher constraints. **Running inside a sandbox does not replace archive entry validation.**

### L — Template editor shares a process with DB admin

A product lets customers build report formulas, and the app uses a server template engine exposing DB/filesystem helpers.

**Analysis:** User-authored template source has excessive authority. If the business needs only simple filters, use a DSL/typed AST. If a true template language is required, restrict context/host functions, move to a low-privilege worker, and sandbox according to risk.

### M — LLM reads a document with spoofed admin-tool directives

An agent reads a web page demanding a user role change. The model emits schema-valid tool-call JSON.

**Analysis:** Passing JSON schema does not authorize the operation. The tool broker must verify user/tenant/action, require approval where needed, and ensure the sandbox executor holds no excess admin tokens. Test tool-call spies with synthetic canaries.

### N — Cgroups configured while output logs stay unbounded

A worker has a 256 MiB memory cap, yet the collector buffers unlimited stdout inside the API service's memory.

**Analysis:** Resource quotas must span the **entire pipeline**, not just child processes. Use byte-capped output streaming, kill on overflow, and never return raw untrusted logs to browsers.

### O — Worker uses mutable image tags

The sandbox uses `latest`, and a dependency update silently changes syscalls and output behavior.

**Analysis:** Pin image digests, verify provenance, re-run seccomp/LSM compatibility tests, and monitor runtime versions. Mutable tags obstruct incident reconstruction.

### P — Task needs no Internet yet has a service mesh sidecar

The app container makes no network calls, yet its sidecar/proxy holds credentials and egress.

**Analysis:** The threat model must cover the **entire Pod/workload boundary**, sidecars, shared network namespaces, inherited sockets, and tokens. "The worker process uses no HTTP client" does not prove zero egress.

### Q — Browser renderer keeps cookies across jobs

A headless browser pool reuses profiles, allowing job B to read job A's cookies or local storage.

**Analysis:** Use fresh profiles or rigorously verified resets, isolated identities, and zero shared sessions; high-risk workflows should favor a new sandbox per job. Test A→B with synthetic canary cookies.

### R — Sandbox runs non-root yet mounts host secrets read-only

A team assumes read-only mounts are harmless and mounts `/var/run/secrets` into the worker.

**Analysis:** Read-only still **allows reading**. Never mount secrets unless essential; when required, minimize scope, shorten lifetimes, and prefer a token broker. Compromised processes can still exfiltrate read-only contents.

### S — Failed job retries without a sandbox

When the scheduler lacks a specialized `RuntimeClass`, code falls back to a regular Pod "so users don't wait".

**Analysis:** That is **fail-open isolation**. Execute only on worker pools offering equivalent or stronger policies; otherwise fail cleanly or requeue and alert operations.

### T — Worker executes untrusted code in a shared-kernel container

An online judge lets users submit multi-language programs; every job runs in containers sharing a host pool, egress, and caches.

**Analysis:** Reassess the hostile-code threat model. Consider per-job microVMs/VMs/dedicated runtimes, forbid egress, remove shared state, enforce budgets, and patch kernels/runtimes. Never claim "unbreakable"; test isolation and monitor actively.

### U — Sandbox creates files using user-supplied names

An upload has Unicode/confusable/traversal-like names. The worker derives output paths directly from archive filenames.

**Analysis:** Use opaque job-owned output IDs, validate canonical paths/file types post-parse, and never let filenames govern access. Test symlinks/Unicode normalization in controlled temporary filesystems.

### V — Seccomp denial mistaken for a confirmed attack

After a tool upgrade, jobs fail on a new startup syscall and security dashboards show rising policy denials.

**Analysis:** Policy denials are signals to investigate, not automatic proof of attackers. Diff runtime/tool/kernel versions, trace the call path, and update the profile if the syscall is legitimately needed; never turn seccomp off globally.

### W — Tiny upload decodes into massive data

A small compressed image/document expands into huge memory/output on decoding.

**Analysis:** Enforce **decoded dimensions, extracted bytes, page counts, and CPU/memory/time budgets**. Capping HTTP upload bytes alone is not enough. Never trigger production OOMs to test this.

### X — Container cleanup deletes `/tmp` while child processes linger

Job A finishes and `/tmp` is wiped, yet a child process holds an open FD to an old file; job B lands on the same worker pool.

**Analysis:** Cleanup must cover **process trees, FDs, namespaces/cgroups, mounts, and memory/profile state**, not only filesystem deletion. For high-risk workloads, a fresh sandbox per job avoids brittle reset logic.

## 41. Process sandbox design and code review checklist

### A. Threat model and privilege boundaries

1. Are **untrusted inputs/code/tools** and the interpreters handling them explicitly defined?
2. Are secrets, customer data, hosts, internal networks, DBs, and availability listed for protection?
3. Is **injection prevention** clearly separated from **sandbox impact containment**?
4. Are workloads classified into parsers, renderers, limited DSLs, plugins, or arbitrary code?
5. Does the chosen isolation level fit the **risk/tenant trust model** instead of using default containers everywhere?
6. Does an **API/broker/runtime/output-broker** model separate privileges and duties?
7. Can users choose only **business operations** and authorized artifacts, never raw commands/paths/runtime flags?
8. Are **principal, tenant, action, and object** verified before creating a job?

### B. Process identity and OS isolation

9. Are clear rules defined for who may create/edit/publish sandbox profiles or images?
10. Are **sandbox escapes and runtime compromises** documented as residual risks without claiming absolute guarantees?
11. Do workers run under low-privilege UIDs/GIDs separated from API/admin/migration identities?
12. Are supplementary groups and Linux capabilities minimized?
13. Is `no_new_privs` (or platform equivalent) enabled where fitting?
14. Are privileged mode and container-runtime control sockets forbidden?
15. Are PID/mount/network/user namespaces configured and **enforcement-tested**?
16. Are seccomp profiles actively applied and tested against exact runtime/kernel/architecture versions?
17. Are AppArmor/SELinux/Landlock policies (if used) in enforcing mode and reviewed?
18. Are `hostPID`, `hostNetwork`, `hostIPC`, and unnecessary device exposures avoided?
19. If using microVMs/VMs/gVisor/Wasm, are **host imports, hypervisor/kernel/runtime boundaries**, and compatibility assessed?
20. If the platform fails to enforce a critical sandbox control, does it fail closed rather than running unsandboxed?

### C. Filesystem and artifact isolation

21. Does the worker see strictly **job-scoped input** and one appropriate output/scratch directory?
22. Are root filesystems / image binaries read-only per policy?
23. Are input mounts read-only and protected from worker modification?
24. Do output directories have proper writable permissions, ownership, and quotas?
25. Are host roots, home directories, cloud credentials, and Docker/Kubernetes sockets kept unmounted?
26. Are raw user filenames/paths excluded from determining **host filesystem authority**?
27. Are symlinks, hardlinks, TOCTOU, Unicode normalization, and traversal handled via real path APIs?
28. Does archive extraction limit entry paths, nesting, expansion ratios, file counts, and bytes?
29. Can workers create executables or alter binaries/scripts executed later; if so, is that reviewed?
30. Does cleanup remove mounts, temp files, FDs, child processes, and prior job state?

### D. Network and secrets

31. Do workloads needing no network enforce **network deny**?
32. Where networking is needed, are destination allowlists/proxies/brokers and DNS/IP/redirect/egress policies active?
33. Are internal metadata endpoints, localhost-only services, and unneeded control-plane endpoints blocked?
34. Have network policies been tested **live** (CNI/sidecars/proxies/IPv4/IPv6)?
35. Do workers receive **minimal/zero secrets**, avoiding inheriting the API's full environment?
36. Are parent file descriptors and sockets scrubbed so no privileged handles leak?
37. Do object storage tokens/capabilities enforce proper scope, expiry, and action limits?
38. On output intake, does the broker verify permissions independently rather than trusting worker-returned paths/IDs?
39. Are outbound DNS/network side channels restricted and egress monitored per risk?
40. Is a rotation/revocation plan ready if tokens are suspected exposed?

### E. Resource quotas and process lifecycle

41. Are CPU, memory, PID/process counts, and wall-clock deadlines enforced?
42. Are file descriptors, temporary storage, output bytes, and artifact counts capped?
43. Are input bytes, compressed expansion, parser depth, and decoded dimensions controlled?
44. Do timeouts kill the **entire job process tree/cgroup/VM**, not only the parent PID?
45. Do OOM/killed jobs clean up partial artifacts and preserve audit reasons?
46. Is unbounded stdout/stderr buffering avoided in APIs/log collectors?
47. Do retries enforce bounded backoff/idempotency without elevating profiles/credentials?
48. Are quotas managed per user/tenant/job queue, not just per isolated container?

### F. Injection prevention and specialized workloads

49. Do OS tool launches use fixed executables + argv arrays and `shell: false` where fitting?
50. Are argument injection and tool-specific option parsing reviewed alongside shell injection?
51. Are SQL/NoSQL/LDAP/XPath values bound/escaped per grammar instead of relying on sandboxes?
52. Do template sources/expressions have separate provenance/DSLs/sandboxes rather than raw-compiling untrusted text in APIs?
53. Do HTML/DOM outputs apply contextual encoding/sanitization rather than trusting sandbox output?
54. Does the LLM tool broker enforce **server-side action/resource authorization**, approval, and strict schema checks?
55. Do arbitrary code executors use sufficiently strong isolation without default host secrets/networks?
56. Are Wasm/templating host functions treated as capabilities without exposing arbitrary DB/file/network methods?
57. Do files/documents undergo content-type validation, codec/tool version reviews, and safe output handling?
58. Does output policy distinguish plain text, Markdown, rich HTML, CSV, and executable artifacts?

### G. Verification and regression tests

59. Does a positive baseline prove allowed jobs succeed under the real profile?
60. Do negative tests prove prohibited file/network/process actions hit **OS/runtime denials**?
61. Do tenant A/B tests use existing artifacts and verify zero cross-leakage?
62. Do broker tests verify unknown operations/raw commands/host paths reject **before spawn**?
63. Are executables/argv shapes tested with fake runners and tool-specific argument policies?
64. Are outputs, logs, and side effects inspected even when jobs return errors/timeouts?
65. Are CPU/memory/pids/output/time quotas tested safely in a lab without causing production DoS?
66. Are cleanup tests verifying orphan children, FDs, shared temp/profiles, and job reuse?
67. Do runtime conformance tests run after kernel/CNI/LSM/image upgrades?
68. Are missing fixtures or unstarted sandboxes marked **INCONCLUSIVE/FAIL**, never PASS?

### H. Operations, auditing, and incident response

69. Do images/runtimes/profiles have clear versions/digests/provenance and owners?
70. Do admission policies/RBAC prevent the broker from launching privileged jobs outside the catalog?
71. Do metrics track denials, timeouts, OOMs, output volume, cleanup failures, and unknown operations?
72. Do logs/audits store structured metadata without default secrets/PII/raw user-controlled payloads?
73. Are telemetry losses alerted, distinguishing misconfigurations from blocked behaviors?
74. Are containment runbooks ready for suspected sandbox escapes, token leaks, or tenant data leaks?
75. Do procedures cover revoking capabilities, halting pools, inspecting hosts, and preserving authorized evidence?
76. Do sandbox policy update workflows **prohibit falling back to weaker security profiles**?
77. Are regressions added at the exact trust boundary after incidents or hotfixes?
78. Are efficiency, compatibility, and SLOs evaluated per profile before scaling out?

### Quick self-check for a new job

```text
[ ] Job operation authorized by principal and object.
[ ] Client cannot control executable, command line, host path, or profile.
[ ] Worker holds no unnecessary secrets/tokens.
[ ] UID/capabilities/LSM/seccomp and mounts are actively enforced.
[ ] Egress is denied or brokered per policy.
[ ] CPU/memory/pids/FD/output/time all have budgets.
[ ] Input is strictly job-scoped; output is quarantined and validated.
[ ] No sensitive state reused across tenants.
[ ] Job failure/timeout produces zero out-of-scope side effects.
[ ] Positive and negative conformance tests passed on real runtime.
[ ] Logs redacted, correlated, with an incident runbook.
```

## 42. Summary

A **process sandbox** is a critical architectural component for **containing impact when a process handling untrusted data is exploited or misbehaves**, especially along file parsing, document conversion, OS command, template/expression execution, and AI tool invocation paths.

Principles to remember:

1. **Sandboxing is a supplementary layer, not a substitute for injection prevention.** Continue using parameterization, query grammar allowlists, safe argv, output encoding, authorization, and contextual validation.
2. **Start from the threat model.** Image converters, PDF renderers, and arbitrary user code carry distinct trust/risk profiles; selecting process jails, containers, user-space kernels, microVMs, or Wasm must rest on risk and capabilities.
3. **Separate privileges into layers.** APIs authenticate/authorize; brokers choose operations/profiles; runtimes constrain the OS; output brokers verify and publish to the proper tenant.
4. **Never let workers choose privileges.** Clients must never specify shell executables, Docker flags, host mounts, network policies, arbitrary storage paths, or privileged helpers.
5. **Enforce real filesystem and network isolation.** Job-scoped read-only inputs, output quarantine, zero broad secrets, zero container sockets, default-deny egress, and appropriate syscall/LSM policies.
6. **Bound resources end-to-end.** CPU, memory, process counts, disk, stdout/stderr, input/output bytes, and wall time; timeouts must terminate all children and job state.
7. **Address confused deputies and side effects.** Isolated workers can still leak data if the broker trusts worker output IDs/paths or publishes under broad credentials.
8. **Test real enforcement, not just manifests.** Positive baselines, negative filesystem/network/identity tests, tenant A/B fixtures, cleanup, quotas, and runtime conformance.
9. **Never accept fail-open.** If a critical profile is unavailable, reject or requeue to an equivalent environment rather than running the tool directly on the host.
10. **Operate and patch continuously.** Image provenance, patching, policy versions, structured telemetry, incident response, and regression tests are integral to isolation.

**Key takeaway:** *An untrusted process should never need to "behave nicely" for the system to stay secure.* Design so that **even when an interpreter is abused**, the worker still lacks privileges to read out-of-job data, reach internal networks, access secrets, or mutate out-of-scope state—and more importantly, ensure every isolation claim is **verified on a real runtime using bounded, evidence-backed tests**.
