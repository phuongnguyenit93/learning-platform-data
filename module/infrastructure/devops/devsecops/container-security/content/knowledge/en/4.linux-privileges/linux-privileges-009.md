# Verifying Process Identity and Capabilities

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across image design, build, vulnerability scanning, SBOM, registry protection, Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Linux Privileges.  
> **Main Goal:** Know how to **observe, interpret, and cross-check real evidence** regarding UID, GID, user namespaces, Linux capability sets, and anti-escalation controls of a **running process**, instead of blindly trusting that a Dockerfile or manifest was configured securely.

## 1. Why Verify Instead of Just Reading Configurations?

A development team hands over an image for `billing-api` with `USER 10001` in the Dockerfile. The Deployment file also specifies `runAsNonRoot: true` and `capabilities.drop: ["ALL"]`. Operations concludes: "The service definitely has no elevated privileges."

That conclusion lacks sufficient evidence. A workload could:

- Run a different image or digest than the reviewed one.
- Have its configuration mutated by the runtime or admission before starting.
- Contain multiple containers, init containers, or child processes holding different credentials.
- Invoke a program carrying a setuid bit or file capabilities, altering privileges at an `execve` step if conditions permit.
- Hold UID 0 **inside a child user namespace**, yet map to an unprivileged UID in the parent namespace.
- Run as a non-root UID while still holding a specific capability or powerful Kubernetes/cloud/DB credentials.
- Mount sensitive host sockets, devices, or filesystems, making risk depend on more than UID/capabilities.

**Verification** means connecting three categories of evidence:

1. **Configuration intent:** image metadata, Dockerfiles, manifests, deployment policies.
2. **Runtime execution state:** actual PID, UID/GID, user namespace mapping, capability sets, `NoNewPrivs`, seccomp, and mount paths.
3. **Permissions on target resources:** file/volume rights, kernel mechanisms, MAC policies, Kubernetes/cloud/DB API reachability, and network paths.

This lesson provides **read-only** observation procedures for Linux, Docker, and Kubernetes; avoid elevating privileges merely to conduct experiments.

### Learning Objectives

After studying this, you will be able to:

1. Read the four `Uid`/`Gid` values in `/proc/<pid>/status` and distinguish real, effective, saved, and filesystem IDs.
2. Inspect primary/supplementary groups, user namespaces, and `uid_map`/`gid_map` mappings.
3. Accurately explain `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, `CapAmb` and decode privilege bitmasks.
4. Distinguish **currently effective** privileges from privileges **acquirable after `execve`**.
5. Determine the roles of `NoNewPrivs`, seccomp, and AppArmor/SELinux in real-world privilege assessment.
6. Distinguish inspection commands run on the host, inside a container, and inside a shell spawned via `kubectl exec`.
7. Cross-check Docker/Kubernetes security contexts against the state of **the exact process needing evaluation**.
8. Propose privilege reductions, verification evidence, and responses when drift is discovered.

## 2. Mental Model: From Identity to Permitted Operation

A process attempting an action must pass multiple checks. For instance, an API trying to open a file, bind a port, or configure a network interface.

```mermaid
flowchart TB
    A["Running process"]
    B["Credentials: UID/GID + supplementary groups"]
    C["User namespace and mapping to parent namespace"]
    D["Capabilities: effective/permitted/bounding/..."]
    E["Operation preconditions: file perms, namespaces, devices, mounts"]
    F["Seccomp + LSM + no_new_privs + runtime policies"]
    G{"Do kernel and target resource allow it?"}
    H["Operation permitted"]
    I["Denied / permission error"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No"| I
```

This diagram gives a high-level mental model; **it does not depict the exact order in which the kernel checks every condition for each syscall**. Depending on the operation, the kernel evaluates different sets of conditions; some policies do not apply to certain syscalls.

### 2.1. Privileges Are More Than "Root" or "Non-Root"

| Signal | What Does It Mean? | What Cannot Be Concluded Yet |
|---|---|---|
| `id -u` returns `0` | Effective UID in observed namespace is 0 | Process has full host root privileges |
| `id -u` returns `10001` | Effective UID is non-zero | Process holds zero capabilities |
| `CapEff` is non-zero | A capability bit is effective in relevant context | Bit applies to all host resources |
| `CapEff` equals 0 | Zero capabilities effective at observation time | Cannot receive capabilities via valid mechanisms later |
| `CapBnd` contains a bit | That capability is not excluded from the bounding set | Capability is currently effective |
| `NoNewPrivs: 1` | Limits gaining new privileges via `execve` per kernel rules | Lacks pre-existing rights or cannot call other services |
| `Seccomp: 2` | Process runs in seccomp filter mode | Filter policy is strict enough or app cannot be exploited |
| Dockerfile `USER 10001` | Image defines default launch identity | Actual Pod still uses that identity |

**A single indicator is never enough** to sign off on a security baseline.

## 3. What Does "The Exact Process" Mean?

When running `kubectl exec` or `docker exec`, you usually spawn **a new shell process** inside the container. That process does not necessarily share identical credentials with the application process:

- It may have a different UID/GID if runtime supports overrides or special configurations.
- It may have a different capability set depending on how the runtime executes `exec`.
- It is not PID 1 and may not inherit attributes dropped or adjusted by the app process after startup.
- Values under `/proc/self/...` inside the shell reflect **the shell performing the read**, not necessarily the application.

Example:

```bash
# Inside an authorized Linux/container environment:
id
grep -E '^(Name|Pid|PPid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' /proc/self/status
```

This output describes **the process executing the command**. To verify the application:

1. Identify the application process's PID within the **PID namespace you are observing**.
2. Read `/proc/<PID>/status` and `/proc/<PID>/uid_map`/`gid_map` for **that PID**.
3. If the app spawns multiple workers or child processes, inspect the critical PIDs.
4. Record the observation timestamp, as credentials can change across a process's lifecycle.
5. Compare against the security context and image **actually running**, not just files in a repository.

**PID 1 is not always the application.** It may be an init wrapper, supervisor, or entrypoint script; in Pods with `shareProcessNamespace` or different runtime models, PID 1 carries a different role. Identify the target process before reading.

### 3.1. One PID Can Have Multiple Representations

- **PID inside container:** PID number seen by processes within the container's PID namespace.
- **PID observed from host:** PID number in the host's namespace, which may differ.
- **Pod/container name:** orchestration identifiers; not Linux PIDs.

When a command reports a missing PID, ask "which PID namespace am I looking from?" before assuming the kernel changed.

## 4. Verifying UID and GID: Real, Effective, Saved, Filesystem

In Linux, process credentials consist of more than a single UID. A common inspection source is `/proc/<pid>/status`:

```text
Uid:    10001   10001   10001   10001
Gid:    10001   10001   10001   10001
Groups: 10001 20000
```

The four values on the `Uid` and `Gid` lines appear in order:

1. **Real ID**: true identity, involved in certain signaling and system decisions.
2. **Effective ID**: active identity used in most permission checks.
3. **Saved set-ID**: stored value allowing certain programs to switch privileges within permitted bounds.
4. **Filesystem ID** (fsuid/fsgid): value used by the kernel in many filesystem permission checks.

`Groups` lists supplementary groups visible in the observed namespace. Never assume there is only one group just because `id -g` prints one GID.

### 4.1. Distinguishing Commands

```bash
id
id -u
id -ru
id -g
id -rg
id -G

grep -E '^(Uid|Gid|Groups):' /proc/self/status
```

- `id -u` prints effective UID, `id -ru` prints real UID.
- `id -g` prints effective GID, `id -rg` prints real GID.
- `id -G` prints the list of group IDs relevant to access checks.
- `/proc/self/status` shows all real/effective/saved/filesystem IDs plus groups.

**Note:** `id` and `whoami` are display utilities; displayed usernames depend on `/etc/passwd`/NSS services in the environment. Kernel permission checks rely on numeric IDs and credential attributes, not strings like "root" or "appuser."

### 4.2. Why Do fsuid/fsgid Matter?

Most normal programs keep filesystem IDs identical to effective IDs, though not every process does. If a tool alters fsuid/fsgid or uses specialized mechanisms, inspecting `id -u` alone may fail to explain file access behavior.

When debugging `Permission denied`, check simultaneously:

- All `Uid/Gid` columns and `Groups`.
- Owner/mode/ACL of the file and **every parent directory**.
- Mount options, read-only rootfs/volumes.
- User namespace mappings and idmapped mounts if applicable.
- SELinux/AppArmor and supplementary privileges.

### 4.3. Credentials Can Differ Across Processes in the Same Container

An application may launch a master process with startup credentials, then spawn worker processes and switch UID/GID by design. Those processes can also hold different capability sets.

Never inspect one "representative" PID and assume the whole process tree shares identical credentials. For multi-worker services, pinpoint **which processes parse untrusted data** and which processes hold the highest privileges.

## 5. User Namespaces: Who Does Internal UID 0 Map To Outside?

A Linux container can use a **user namespace** to map internal UID/GIDs to IDs in a parent user namespace.

Inspect:

```bash
cat /proc/self/uid_map
cat /proc/self/gid_map
readlink /proc/self/ns/user
```

Each mapping line has three columns:

```text
inside_start    parent_start    length
```

Suppose:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536
```

Within the mapped range:

\[
ID_{\mathrm{parent}} = parent\_start + (ID_{\mathrm{inside}} - inside\_start)
\]

For instance, UID 0 inside the current namespace maps to UID 100000 in the parent namespace; UID 10001 maps to UID 110001. GID 10001 maps to GID 210001.

### 5.1. Do Not Assume the Parent Namespace Is Always the Physical Host

When user namespaces are nested, the second column represents IDs in the **immediate parent namespace**. Deducing the ID in the host's initial user namespace requires composing mappings across every level.

```mermaid
flowchart LR
    A["Process in user namespace C<br/>UID 0"]
    B["Parent namespace B<br/>UID 2000"]
    C["Host initial namespace<br/>UID 102000"]
    A -->|"C uid_map: 0 2000 1"| B
    B -->|"B uid_map maps 2000 → 102000"| C
```

**The outer column does not always represent a "host UID."** On Docker Desktop for Windows/macOS, Linux containers also run inside a Linux VM.

### 5.2. UID 0 and Capabilities Inside a Child Namespace

UID 0 in a child user namespace can carry capabilities **effective within that namespace's scope**, yet does not automatically gain corresponding rights over resources managed by the host's initial namespace.

A sound reading combines:

1. `Uid/Gid` in `/proc/<pid>/status`.
2. `uid_map/gid_map`.
3. All `Cap*` sets.
4. Owning namespace of target resources, mounts, and MAC policies.

You cannot conclude "container root has host powers" or "container root is completely harmless" from a single line.

## 6. Linux Capabilities: Why Observe Multiple Sets?

**Linux capabilities** are discrete privilege units split by the kernel out of the traditional monolithic root block.

Examples:

| Capability | Commonly Related Operations | Meaning in Container Reviews |
|---|---|---|
| `CAP_CHOWN` | Change file owners within permitted bounds | Can alter ownership of permitted data areas |
| `CAP_DAC_OVERRIDE` | Bypass certain DAC permission checks | Expands file/dir access within effective scope |
| `CAP_FOWNER` | Bypass certain owner checks | Requires review when containers write shared volumes |
| `CAP_NET_BIND_SERVICE` | Bind ports considered privileged by kernel | Usually unneeded if app listens on port 8080 |
| `CAP_NET_RAW` | Certain raw socket operations | Rarely needed by normal HTTP APIs |
| `CAP_NET_ADMIN` | Manage various network properties | Sensitive privilege within the network namespace |
| `CAP_SYS_PTRACE` | Inspect/control processes per kernel rules | Can expose confidentiality of observed processes |
| `CAP_SYS_ADMIN` | Broad kernel administrative operations | Avoid in ordinary application workloads |
| `CAP_SYS_MODULE` | Manage kernel modules within applicable scope | Extremely dangerous if effective on host kernel |
| `CAP_SETUID`, `CAP_SETGID` | Certain UID/GID switching operations | Can complicate identity boundaries |
| `CAP_SETPCAP` | Adjust certain capability attributes per kernel rules | Important if app dynamically manipulates capabilities |

A capability name alone does not determine real host privileges. You still must know **which namespace granted the process that capability** and which scope owns the target resource.

## 7. Five `Cap*` Fields in `/proc/<pid>/status`

Inspect a process:

```bash
grep -E '^(CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status
```

Illustrative output for a tightly restricted process:

```text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
```

Each value is a **hexadecimal bitmask**. Each bit corresponds to a kernel-defined capability.

### 7.1. `CapInh` — Inheritable

The set of capabilities that can participate in determining privileges after executing a new program, depending on file capabilities and kernel rules.

**Never interpret** a capability inside `CapInh` as currently active. It is an input to inheritance/`execve` rules.

### 7.2. `CapPrm` — Permitted

The set of capabilities the process **is permitted to use as a basis to activate into the effective set** via corresponding mechanisms.

If a bit is absent from the permitted set, a normal process cannot turn that bit on in its effective set purely via internal flag updates. However, credential shifts across `execve` and kernel-permitted mechanisms require separate assessment.

### 7.3. `CapEff` — Effective

The set of capabilities **considered active** at the moment of observation when the kernel performs corresponding permission checks.

For instance, if `CapEff` contains the `CAP_NET_RAW` bit, the process may perform certain raw socket operations **within namespaces, policies, and resources permitted by the kernel**.

**A non-zero CapEff does not mean those rights apply to every host resource.**

### 7.4. `CapBnd` — Bounding

Caps capabilities acquirable through certain paths when executing new files, especially file-permitted capabilities during `execve` calculations.

**It is not the list of currently active capabilities.** Seeing a bit in `CapBnd` does not prove it sits in `CapPrm` or `CapEff`.

Dropping a bit from the bounding set helps limit acquiring it on subsequent executions. Narrowing the bounding set must follow kernel rules; never try dynamically tweaking it in production just to "test."

### 7.5. `CapAmb` — Ambient

The **ambient capabilities** set preserves certain capabilities across `execve` of programs **not marked privileged**, per kernel conditions. The ambient set is constrained: bits must align with permitted/inheritable sets and are cleared when executing privileged programs.

**Note:** Ambient capabilities explain one way a non-root UID process can carry special privileges. Never overlook this field during reviews.

### 7.6. Quick-Reference Table

| Field | Question It Answers | Common Mistake |
|---|---|---|
| `CapInh` | Which capabilities can participate in inheritance rules? | Treating it as active privileges |
| `CapPrm` | Which capabilities may the process enable in effective? | Assuming it always equals effective |
| `CapEff` | Which capabilities are effective right now? | Assuming they work across all namespaces/resources |
| `CapBnd` | Which capabilities have not been blocked by bounding limits for relevant paths? | Treating it as all currently held rights |
| `CapAmb` | Which ambient capabilities carry across normal `execve`? | Ignoring it because the process is non-root |

### 7.7. Example with One Capability

`CAP_NET_BIND_SERVICE` is bit number 10 on Linux, so its standalone bitmask is \(2^{10}=1024=\texttt{0x400}\).

Suppose a process shows:

```text
CapInh: 0000000000000000
CapPrm: 0000000000000400
CapEff: 0000000000000400
CapBnd: 0000000000000400
CapAmb: 0000000000000000
```

Accurate reading:

- `CAP_NET_BIND_SERVICE` is present in permitted, effective, and bounding sets.
- No ambient capabilities are set.
- This illustrates **a granted Linux privilege set**, not proof the process has bound a low port or holds other rights on the host.

If `CapEff` is 0 while `CapPrm` contains `0x400`, the process **is not currently using** that bit in its effective set; depending on policies and kernel mechanics, it may still be able to re-enable it without acquiring new capabilities.

## 8. Decoding Bitmasks Without Guessing by Eye

Capability bitmasks can be long, and the number of kernel-supported capabilities evolves across versions.

### 8.1. Suitable Tools

If the environment includes `libcap` utilities:

```bash
# Print capability sets of a PID the user is authorized to inspect.
getpcaps <pid>

# Decode a sample mask (only NET_BIND_SERVICE).
capsh --decode=0x0000000000000400

# View how the tool describes credentials/capabilities of the current shell.
capsh --print
```

Check `/proc/sys/kernel/cap_last_cap` (if present) to find the highest capability index recognized by the kernel:

```bash
cat /proc/sys/kernel/cap_last_cap
```

**This is not** the highest capability currently granted to the process; it only indicates the set of capabilities the kernel knows about.

### 8.2. When `capsh` Is Unavailable

You can still read raw hex from `/proc/<pid>/status`. Manual examples:

- `CAP_CHOWN` is index 0 → mask `0x1`.
- `CAP_DAC_OVERRIDE` is index 1 → mask `0x2`.
- `CAP_NET_BIND_SERVICE` is index 10 → mask `0x400`.
- `CAP_NET_RAW` is index 13 → mask `0x2000`.
- `CAP_SYS_ADMIN` is index 21 → mask `0x200000`.

For example, `0x2400` equals `0x2000 + 0x400`, representing both `CAP_NET_RAW` and `CAP_NET_BIND_SERVICE`.

In real verification, use tooling and capability definitions matching your kernel; do not maintain manual lookup tables by hand. When copying values to decode, verify you copied the right field—for example, never accidentally decode `CapBnd` as `CapEff`.

### 8.3. `capsh` Also Requires Context Awareness

`capsh --print` displays the state of the running `capsh` process and related attributes; **it does not automatically inspect the app's entire process tree**.

To inspect a specific PID, prefer `/proc/<pid>/status` or `getpcaps <pid>` where authorized. Minimal images may lack these tools; never install `libcap` in production images solely for checks—use test environments or platform-supported observation tools.

## 9. Why Can Capabilities Change Across `execve`?

A process can execute another binary via `execve`. The kernel computes post-exec capability sets from multiple inputs:

- Current process capabilities.
- Inheritable, permitted, effective, bounding, and ambient sets.
- **File capabilities** attached to the executable where supported.
- Setuid/setgid attributes and kernel handling of privileged binaries.
- `no_new_privs` flag, `nosuid` mounts, user namespaces, and other security policies.

Hence, **measuring a process before `execve` does not guarantee the post-exec process keeps the exact same capability set**.

### 9.1. Separating Three Stages

```mermaid
flowchart LR
    A["Image / binary<br/>owner, mode, file caps"]
    B["Runtime launches process<br/>UID/GID, capability sets, no_new_privs"]
    C["Process calls execve<br/>kernel recomputes credentials"]
    D["New process<br/>Actual CapInh/Prm/Eff/Bnd/Amb"]
    A --> B --> C --> D
```

Example: a process with `CapEff=0` can still receive a specific right when executing a file carrying file capabilities **if** kernel rules allow; conversely, `NoNewPrivs=1` blocks acquiring those extra rights across exec.

### 9.2. Beware Setuid Binaries and File Capabilities

An executable carrying the setuid bit or the `security.capability` extended attribute can alter privileges when run. During review, ask:

- Does the image contain privileged executables?
- Do `nosuid` mounts or filesystems/LSM block those transitions?
- Does the bounding set strip sensitive capabilities?
- Is `NoNewPrivs` enabled?
- Are user namespace rights and file capabilities compatible?

If `getcap` exists in a test environment:

```bash
# Inspect metadata only; replace with the actual executable path under review.
getcap /usr/local/bin/my-application
```

Never run `setcap` or modify modes/setuid on hosts/production just to build a test case; those are real privilege mutations unnecessary for verification.

## 10. `NoNewPrivs`: Verifying an Anti-Escalation Layer

Linux's `no_new_privs` flag ensures `execve` grants no extra privileges via mechanisms like setuid/setgid and file capabilities, per kernel rules.

Read:

```bash
grep '^NoNewPrivs:' /proc/self/status
```

Standard interpretation:

| Result | Basic Meaning |
|---|---|
| `NoNewPrivs: 0` | Process has not enabled this flag |
| `NoNewPrivs: 1` | Flag enabled, restricting new privilege gain via exec |

Once set, this flag cannot be cleared by that process or its descendants via corresponding kernel mechanisms.

### 10.1. Connecting to Docker

```bash
docker run --rm \
  --security-opt=no-new-privileges \
  alpine:3.20 \
  sh -c "grep '^NoNewPrivs:' /proc/self/status"
```

This command mounts no host devices or resources and only reads process status.

### 10.2. Connecting to Kubernetes

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

Kubernetes implements this intent for container processes through the Linux runtime. However, when a container is granted `privileged` or `CAP_SYS_ADMIN`, do not assume this property guarantees blocking privilege escalation as desired; avoid such configs for ordinary apps.

**Do not equate:** `NoNewPrivs=1` does not mean `CapEff=0`. It restricts paths to **gain additional** privileges under specific conditions; pre-existing privileges still require separate controls.

## 11. Seccomp and LSM: Checking Privileges Across Multiple Dimensions

Capabilities answer **"which special privileges does the process hold?"**; seccomp and LSM (AppArmor/SELinux) control **"which syscalls or objects may the process invoke or access?"**

### 11.1. Inspecting Seccomp

```bash
grep -E '^(Seccomp|Seccomp_filters):' /proc/self/status
```

Interpreting `Seccomp` status on Linux:

- `0`: seccomp disabled for this process.
- `1`: strict mode.
- `2`: filter mode.

`Seccomp_filters` (if exposed by kernel) shows the count of attached filters, not the content of individual rules.

**Do not conclude "safe" solely from `Seccomp: 2`**: the specific profile, allowed syscalls, and whether the app actually needs them determine surface reduction.

### 11.2. Inspecting AppArmor/SELinux Where Supported

On some systems you can view the process label/profile via:

```bash
cat /proc/self/attr/current
```

Output meaning depends on the active LSM and how the kernel/runtime exposes it. An `unconfined` label indicates a different state than a restricting profile; do not assume every distro uses AppArmor or SELinux.

Kubernetes can configure seccomp and appropriate LSM controls per version/runtime, yet **manifest values do not substitute for observing enforced policy**.

### 11.3. Example of Independent Layers

A process has:

- UID 10001, `CapEff=0`.
- `NoNewPrivs=1`.
- Seccomp filter active.
- Read-only root filesystem.
- Writable mount at `/tmp`.
- Mounted Kubernetes API token per app configuration.

This process can still call the Kubernetes API **if the token is valid and network/RBAC allow it**. Hence having "zero capabilities" **does not** replace workload identity controls or data security.

## 12. Verifying from Four Sources: Image, Manifest, Runtime, Host

To deliver an auditable conclusion, link evidence across these sources:

| Source | Observed Information | What It Does Not Prove Yet |
|---|---|---|
| **Dockerfile/image config** | Default `USER`, entrypoint, file ownership, layers, digest | Actual UID and capabilities if overridden at runtime |
| **Docker run / Kubernetes Pod spec** | `--user`, `runAsUser`, `runAsNonRoot`, `capabilities`, `privileged`, seccomp, volumes | Which process actually holds what rights after startup |
| **`/proc/<pid>` and runtime telemetry** | UID/GID, capability sets, userns mapping, `NoNewPrivs`, seccomp, PID, and behavior | API/DB/cloud rights and host state without further inspection |
| **Node/host, RBAC, IAM, storage** | Kernel/runtime, mounts, policies, resources, and target service permissions | Code has no business flaws or image contains no malware |

### 12.1. Linking Artifacts to Running Processes

An image scanned for CVEs and signed by digest can still be launched in a `privileged` Pod; an image signature does not guarantee process least privilege.

Conversely, a non-root Pod might not run an inspected image/source. Verify the **actually running digest** alongside Pod/runtime configuration and kernel/node vulnerability inventories.

### 12.2. Difference Between Desired and Observed State

`runAsNonRoot: true` is an important config requirement. Yet a verification report should state:

- Which Pod, which container, which image digest?
- Which manifest did admission accept?
- What UID/GID does the app process hold at runtime?
- Is user namespace remapping active?
- Do capability sets match baseline?
- Do child processes or sidecars hold different rights?

**Never mark "verified" after only reading YAML in Git.**

## 13. Docker Lab A: Observing Default Process State

> **Environment:** a test machine with Docker Engine/CLI you are authorized to use. Examples avoid `--privileged`, socket/host directory mounts, file creation, or host permission changes.

Run a small Linux image with a shell:

```bash
docker run --rm alpine:3.20 sh -c '
  echo "Identity:"
  id
  echo "Credential status:"
  grep -E "^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):" /proc/self/status
  echo "UID mapping:"
  cat /proc/self/uid_map
  echo "GID mapping:"
  cat /proc/self/gid_map
'
```

### 13.1. What to Record?

- UID/GID of the **shell inside the container**.
- Hex masks of all five capability sets.
- `NoNewPrivs`, `Seccomp` values.
- UID/GID mapping ranges.
- Whether Docker Engine applies userns remap/rootless if assessment requires it.

This is a baseline **for the test shell process**, not a claim every image or app on the node matches.

### 13.2. Which Result Is "Right"?

Do not hard-code a single hex string as "Docker default," since capability sets and seccomp vary by engine/runtime/version, userns, policies, launch options, and platform.

Treat **actual output** as observed data, then compare against your defined policy. With a demo image running `sh`, the process may start as UID 0, yet that alone does not prove full host root rights.

## 14. Docker Lab B: Non-Root + Drop ALL + No-New-Privileges

Run the same image with explicit restrictions:

```bash
docker run --rm \
  --user 65532:65532 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  alpine:3.20 sh -c '
    id
    grep -E "^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):" /proc/self/status
    cat /proc/self/uid_map
    cat /proc/self/gid_map
  '
```

**Expected under common configurations:** non-zero UID/GID, capability sets showing zero bits granted under this config, `NoNewPrivs=1`. Always **read the real output**, as runtimes and policies may differ; any mismatch is a signal to investigate.

### 14.1. Comparison Table to Fill In

| Criterion | Default Demo | Hardened Demo | Valid Conclusion |
|---|---|---|---|
| Effective UID | … | … | `--user` alters process identity |
| Effective GID | … | … | `--user` can select primary group |
| `CapPrm` | … | … | Drop ALL reduces granted capabilities |
| `CapEff` | … | … | Shows currently active special privileges |
| `CapBnd` | … | … | Checks post-exec capability bounds |
| `CapAmb` | … | … | Checks whether ambient capabilities exist |
| `NoNewPrivs` | … | … | Checks anti-escalation flag |
| `Seccomp` | … | … | Verifies mode without inferring rule contents |
| `uid_map/gid_map` | … | … | `--user` does not create a user namespace |

### 14.2. Why Add `--read-only`?

A read-only root filesystem limits file edits in the root filesystem. Yet this is **separate** from UID/capabilities: a dedicated writable volume remains writable; an app writing cache may need a suitably scoped `tmpfs`/volume.

If the demo only reads `/proc`, no writable mount is needed. Never grant full host write access to silence permission errors.

### 14.3. Does This Prove the Container Cannot Be Exploited?

No. An app with an RCE flaw can still execute commands under non-root rights; if the app holds DB credentials, cloud tokens, or permitted network egress, an actor can still leverage those rights.

**Linux hardening reduces impact**, without replacing secure coding, artifact verification, RBAC/IAM, and incident response.

## 15. Docker Lab C: One Intentionally Granted Capability

To observe differences across capability sets, test a config granting only `NET_BIND_SERVICE` for demonstration. Actually binding a low port is unnecessary.

```bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --security-opt=no-new-privileges \
  alpine:3.20 sh -c '
    id
    grep -E "^(CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs):" /proc/self/status
  '
```

`CapEff`/`CapPrm`/`CapBnd` may show bit `0x400` depending on configuration and runtime behavior. When granted as expected, decode it via `capsh --decode=0x400` where available.

**Accurate explanation:** holding a granted capability does not mean the program has used it. Determining whether a program actually executed a sensitive operation requires telemetry/auditing.

### 15.1. Should `NET_BIND_SERVICE` Be Granted to Run Port 80?

Not by default. On Linux, privileged-port rules also depend on `net.ipv4.ip_unprivileged_port_start` in the network namespace. Many container setups permit binding low ports via kernel config without that capability; running on port 8080 and routing via Service/ingress is also simpler.

Add the capability only after verifying **actual** need and evaluating lower-privilege alternatives.

### 15.2. Why Not Test with `CAP_SYS_ADMIN`?

It is a very broad capability that elevates risk and alters kernel exposure. The lab's goal is **measuring and explaining privileges**, not escalating permissions to probe host capabilities.

## 16. Verifying the Target Process via `/proc/<pid>`

On Linux, an account authorized to observe processes can read from `/proc`:

```bash
# Replace PID with the real application PID in your observed namespace.
grep -E '^(Name|Pid|PPid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' /proc/<pid>/status

cat /proc/<pid>/uid_map
cat /proc/<pid>/gid_map
readlink /proc/<pid>/ns/user
readlink /proc/<pid>/ns/pid
```

Notes:

- `/proc/<pid>/status` exposes fields visible per your permissions and observation namespace.
- `/proc/<pid>/uid_map` reports mappings for the **user namespace containing that PID**.
- `readlink /proc/<pid>/ns/user` displays namespace identifiers like `user:[...]` for comparing processes.
- Two processes sharing a user namespace do not necessarily hold identical UID/GIDs and capabilities.
- `/proc` readability may be restricted by mount options, user IDs, LSM, or host policies; if denied, never bypass controls.

### 16.1. Why Is PID 1 Not Always the Application?

`/proc/1/status` is PID 1 **in your observed PID namespace**. In containers, that could be an init wrapper or shell entrypoint; the application resides at another PID. In Pods sharing a process namespace, the tree can even include other containers.

To report accurately, record **container ID, process name, PID, and command/executable line** safely; never assume PID 1 handles incoming requests.

### 16.2. Verifying Privileges Across a Process Tree

For apps using a master/worker model:

1. Identify master and worker PIDs.
2. Read each required `/proc/<pid>/status`.
3. Compare `Uid/Gid/Groups` and all five `Cap*` fields.
4. Spot any process holding **more rights than needed**.
5. Cross-check timestamps and intentional `execve` or credential transitions.

Never simply write "non-root container" if a worker handling untrusted data retains unexpected capabilities or groups.

## 17. Kubernetes: Baseline Template for Verification

Below is an illustrative Pod for an HTTP service on port 8080. It runs non-root, adds no capabilities, disables service account token automount, and restricts the filesystem.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-capabilities-demo
  namespace: demo-security
  labels:
    app: identity-capabilities-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Example; replace with real digest of a verified image.
      image: registry.example.com/demo/api@sha256:<verified-digest>
      ports:
        - containerPort: 8080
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
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

This manifest is solely for learning, **not ready to deploy as-is**: namespace and image/digest are placeholders, and the app must support the UID/GID, write paths, readiness/liveness, storage, and network policies.

### 17.1. Where Is Security Intent Encoded?

| Kubernetes Field | Intent | Runtime Evidence to Compare |
|---|---|---|
| `runAsUser: 10001` | Set process UID | `Uid` and `id` of exact PID |
| `runAsGroup: 10001` | Set primary GID | `Gid` and supplementary groups |
| `runAsNonRoot: true` | Block root UID per kubelet check | Actual running UID, Pod status/Events |
| `capabilities.drop: ["ALL"]` | Drop additional capabilities | `CapInh/Prm/Eff/Bnd/Amb` in `/proc/<pid>/status` |
| `allowPrivilegeEscalation: false` | Limit gaining rights via exec | `NoNewPrivs` and actual runtime config |
| `seccompProfile: RuntimeDefault` | Request runtime default syscall profile | `Seccomp` plus runtime profile/telemetry if present |
| `readOnlyRootFilesystem: true` | Restrict root filesystem writes | Mount state, safe write tests in lab |
| `automountServiceAccountToken: false` | Avoid auto-mounting K8s API token | Pod spec/volumes and actual token presence |
| `resources` | Cap/request resources | Cgroup/resource state and monitoring |

### 17.2. Combining Pod and Container securityContext

Some fields can sit at Pod or container level with specific inheritance/override rules. When a Pod contains multiple containers, inspect **each container**, including init containers, rather than checking only Pod-level securityContext.

### 17.3. Admission Policy Does Not Replace Observation

Pod Security Standards/Pod Security Admission can block configs like privileged or enforce restrictions per namespace policy. Even so:

- Policies inspect only the objects they are designed to evaluate.
- Clusters may have mutating webhooks or exemptions for system workloads.
- Runtime and kernel versions vary in implementation.
- App permissions in DBs/Kubernetes/cloud require independent controls.

Therefore, "Pod passed admission" **does not mean** every runtime process definitely lacks sensitive capabilities.

## 18. Read-Only Pod Verification Workflow

On a cluster **you are authorized to view**, first pinpoint the exact Pod/container/node.

```bash
kubectl get pods -n demo-security -o wide

kubectl get pod identity-capabilities-demo \
  -n demo-security -o yaml

kubectl describe pod identity-capabilities-demo \
  -n demo-security
```

Inspect fields:

- Image spec and `status.containerStatuses[].imageID` if reported.
- `securityContext` on Pod, containers, and initContainers.
- `serviceAccountName`, token automount, and volumes.
- `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`.
- Node, container ID, restart count, admission/runtime status.

### 18.1. When Exec Is Permitted and Image Has a Shell

```bash
kubectl exec -n demo-security \
  identity-capabilities-demo -c api -- sh -c '
  echo "Shell identity:"
  id
  grep -E "^(Name|Pid|PPid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):" /proc/self/status
  echo "User namespace mapping:"
  cat /proc/self/uid_map
  cat /proc/self/gid_map
'
```

**Important evidence note:** This shows the **shell spawned by `kubectl exec`**. Concluding about the application requires finding the app PID and reading its `/proc/<PID>/status` inside the namespace.

### 18.2. What About Minimal Images Without a Shell?

Never install a shell in production images just to run inspection commands. Instead consider:

- Runtime/host telemetry and process inventories from observability platforms.
- Organization-approved debug tools under appropriate authorization.
- Staging environments running equivalent debug builds to verify logic.
- Ephemeral debug containers where policy allows, while **never assuming a debug container shares the target process's UID/capabilities/namespace**.

### 18.3. When Lacking `pods/exec` Permission

Never ask for admin privileges solely to finish an exercise. `pods/exec` is a sensitive RBAC permission often restricted by organizations. Review authorized manifests, events, metrics, and logs, and coordinate with platform teams to collect runtime evidence per procedure.

### 18.4. Never Print Secrets Just to Prove UID

You need to verify UID/capabilities—not print tokens, password env vars, or secret contents to terminals. Gather sufficient policy-verification evidence without introducing credential exposure.

## 19. Reading Container vs. Host Processes: Avoiding Privilege Scope Errors

Observing a container from a Linux host may show a different PID than inside the container. User namespace mapping can also make UID/GID numbers seen from the host differ from those inside.

```mermaid
flowchart LR
    POD["App inside container<br/>PID 1, UID 0 in child namespace"]
    PARENT["Host observing process<br/>PID 34821, mapped UID 100000"]
    MAP["uid_map:<br/>0 100000 65536"]
    POD --> MAP --> PARENT
```

These values are illustrative only.

### 19.1. Four Questions to Answer

1. **Which PID am I looking at?** Do container PID and host PID refer to the same process?
2. **Which user namespace are UID/GID in?** Is mapping active?
3. **Which process do the capabilities belong to?** Test shell, wrapper, or request-handling worker?
4. **Which namespace owns the target resource?** Effective capabilities do not automatically open rights across external network/host objects.

### 19.2. Inside a VM or Docker Desktop

If Linux containers run inside Docker Desktop's Linux VM or a Kubernetes VM node, the container's "host" is that Linux guest. Never assume `/proc` inside a container directly reflects the kernel or UIDs of a macOS/Windows desktop OS.

### 19.3. Never Confuse User Namespaces with Kubernetes Namespaces

A Kubernetes namespace scopes API resources, RBAC, and certain policies; a Linux user namespace is a kernel-managed identity mapping. Two Pods in separate Kubernetes namespaces can still share the same node kernel.

## 20. Verification Failure Patterns

### 20.1. `CapEff` Equals 0 Yet the App Retains Sensitive Rights

This is **not necessarily contradictory**, because:

- The app may hold DB, cloud, or Kubernetes API credentials/roles.
- File permissions/ACLs may grant data reads even without capabilities.
- Another service may act on valid requests from the app.
- Another process inside the Pod/container may hold higher capabilities.
- Capabilities may shift over the lifecycle, requiring the exact timestamp and PID.

### 20.2. Non-Root UID Yet Non-Zero `CapEff`

This can be **technically valid**; a non-root process can receive targeted capabilities via runtime/ambient/file capabilities or suitable mechanisms.

Ask: which capability, how granted, functionally needed, and covered by an approved exception?

### 20.3. `CapBnd` Larger Than `CapEff`

The bounding set caps future capability acquisition mechanisms, not currently active rights. This difference is normal; determine whether policy demands a tighter bounding set.

### 20.4. `CapEff` Equals 0 While `CapPrm` Is Non-Zero

An inactive capability may still be re-activated by appropriate mechanisms. Investigate why the permitted set is not 0 if the baseline mandates **zero capabilities**.

### 20.5. `NoNewPrivs=0` Despite `allowPrivilegeEscalation: false` in Manifest

Check whether you read the right process/container, whether the runtime applied the manifest as expected, and whether exceptions like privileged/`CAP_SYS_ADMIN` exist. If actual state violates baseline, record evidence and file a platform issue rather than modifying the node directly.

### 20.6. `uid_map` Shows a Wide Range Starting at 0

This can indicate the process sits in the initial user namespace or mapping does not isolate identities as expected; inspect the real namespace hierarchy and parent mappings before concluding from a single line if nested namespaces exist.

## 21. Diagnostic Workflow When Encountering Drift

```mermaid
flowchart TB
    START["UID/Cap/NoNewPrivs discrepancy detected"]
    PID["Identify exact Pod, container, PID, and timestamp"]
    IMAGE["Cross-check image digest and launch command"]
    CFG["Read Pod/container securityContext and admission"]
    PROC["Read /proc/PID/status, uid_map, gid_map"]
    NS["Inspect namespaces, mounts, runtime/node"]
    DEC{"Real drift or excessive privileges?"}
    NO["Record evidence, explain observation gap"]
    YES["Reduce privileges in image/manifest/runtime; test"]
    VERIFY["Re-verify exact PID after rollout"]
    START --> PID --> IMAGE --> CFG --> PROC --> NS --> DEC
    DEC -->|"Unconfirmed"| NO
    DEC -->|"Yes"| YES --> VERIFY
```

**Handling principle:** never tweak test commands just to "make numbers match"; determine whether the app is actually receiving excess privileges or the observation targeted the wrong process/namespace.

### 21.1. Real-World Investigation Priorities

- Privileges capable of affecting the node: privileged, host namespaces, hostPath/sockets, broad capabilities.
- Privileges reaching credentials: files/volumes, service account tokens, cloud identities, DB credentials.
- Privileges affecting sibling services: network, RBAC/IAM/DB grants.
- Drift between reviewed manifest and running Pod/runtime.
- Application exposure: Internet-facing, upload parsers, untrusted code.

An out-of-baseline `CapEff` on an untrusted-code workload outranks a minor log write issue in a low-sensitivity internal job; prioritize via threat modeling.

## 22. "Configuration → Verification → Risk Reduction" Matrix

| Goal | Common Configuration | Where to Verify | Complementary Measures |
|---|---|---|---|
| Run non-root | Dockerfile `USER`, Docker `--user`, K8s `runAsUser`/`runAsNonRoot` | `Uid` of app PID | Correct file ownership/ACLs, no broad host volumes |
| Reduce Linux capabilities | `--cap-drop ALL`, `capabilities.drop: ["ALL"]` | `CapInh/Prm/Eff/Bnd/Amb` | No privileged, limit file capabilities |
| Block escalation via exec | `no-new-privileges`, `allowPrivilegeEscalation: false` | `NoNewPrivs` | Drop capabilities, remove setuid binaries |
| Shrink syscall interface | Seccomp `RuntimeDefault`/custom profile | `Seccomp`, runtime policy | Patch kernel/runtime, evaluate real syscalls |
| Restrict filesystem access | Read-only rootfs, minimal volumes | Mount state, file perms, PID credentials | SELinux/AppArmor, userns remap where suitable |
| Reduce host identity overlap | Appropriate user namespace/rootless | `uid_map/gid_map` and runtime config | Verify mounts, subordinate IDs, storage |
| Limit Kubernetes API access | Disable automount if unused, narrow RBAC | Pod spec, RoleBindings, API audits | Token audience/lifetime, admission |
| Limit lateral movement | NetworkPolicy, service identity, DB ACLs | CNI enforcement, network/DB audits | TLS/mTLS, least-privilege workload identities |
| Trust artifacts | Digest, SBOM, vulnerability scan, provenance | Image ID/digest, CI/registry records | Admission policies, registry IAM |
| Detect runtime drift | Telemetry and policy reports | Pod/container UID, Cap*, events | Incident response workflow with owners |

## 23. Relationship to User Namespaces, File Ownership, and Groups

A common mistake occurs when an app running as UID 10001 cannot write to a volume. Operators suspect a missing capability and propose adding `CAP_DAC_OVERRIDE`. In reality, it is often just **mismatched owner/GID**.

Example:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536

In container:
uid=10001 gid=10001

Corresponding in immediate parent namespace:
uid=110001 gid=210001
```

If the volume is owned by host UID 10001/GID 10001 with mode `0700`, the process with mapped identity above cannot write to it.

### 23.1. Proper Fix

- Identify the exact path needing writes.
- Compute mappings and inspect owner/mode/ACLs.
- Use volumes aligned with workload permissions, scoped adjustments, or idmapped mounts where supported by the platform.
- Never default to `chmod 777` or enabling `privileged`.
- Avoid adding `CAP_DAC_OVERRIDE` just to mask a fixable ownership mismatch.

### 23.2. Supplementary Groups and `fsGroup`

In Kubernetes, `runAsGroup` sets primary GID, while `fsGroup` relates to volume access per Kubernetes/storage mechanics. Supplementary groups affect read/write permissions.

Inspect `Groups` and `id -G`, then compare group owner, ACLs, and volume behavior. Never infer from `runAsUser` that group permissions are right.

### 23.3. OS Privileges Do Not Determine Target-Service Privileges

Host UID 110001 says nothing about Kubernetes service account or cloud identity rights in the Pod. If the process holds a valid token accepted by a target service with broad RBAC/IAM, service permissions can represent the main risk path even when `CapEff=0`.

## 24. When Should a Capability Exception Be Granted?

Certain system workloads (monitoring, networking, storage) may need capabilities inappropriate for ordinary web/batch apps. Exceptions require **technical justification and verification**.

### 24.1. Minimum Exception Record

```text
Workload: node-network-observer
Owner: platform-observability
Proposed capability: CAP_NET_ADMIN
Required function: clearly documented network operation
Environment: segregated node pool or namespace
Lower-privilege alternatives tried: ...
Resource scope: ...
Seccomp/LSM/mount policy: ...
Exception expiry: ...
Runtime verification data: CapEff/CapPrm/CapBnd,
                           process events, and audits
Revocation procedure: ...
```

This template is illustrative: there is no reason to grant `CAP_NET_ADMIN` to a workload if its function does not require it.

### 24.2. When to Reject an Exception?

- Cannot pinpoint the exact syscall/function requiring the capability.
- Requests `CAP_SYS_ADMIN` merely due to an app permission error.
- Wants to mount a root runtime socket or the entire host filesystem for "easy debugging."
- Lacks an accountable owner, expiration, testing, or monitoring.
- Lower-privilege options exist: non-root, unprivileged port, service API, or dedicated collector.

### 24.3. Using `capabilities.add` Properly

Example **only when need for one specific capability is proven**:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

Post-deploy, read `CapInh/Prm/Eff/Bnd/Amb` of the **application process** and verify only intended privileges are effective; actual outcomes still depend on user ID, runtime, and other enforcement mechanisms.

## 25. Runtime Monitoring: Continuous Verification Over One-Time Snapshots

State at deploy time may not represent the entire lifecycle. Some apps switch UID/capabilities post-startup, spawn child processes, or exec other binaries.

### 25.1. Data to Correlate

- Cluster/namespace/Pod UID/container ID/node.
- Image digest and revision.
- PID/PPID and process name (without logging sensitive data).
- Real/effective/fs UID/GID and supplementary groups.
- User namespace ID/mapping where relevant.
- `CapPrm/CapEff/CapBnd/CapAmb` and observation timestamp.
- Seccomp/no-new-privileges/LSM profile.
- Anomalous access to hostPath, runtime sockets, devices, Kubernetes API, and network.

### 25.2. Notable Signals

| Event | Why Inspect | How to Verify |
|---|---|---|
| API worker switches from non-root to UID 0 | Baseline deviation or suspicious behavior | Compare PID, image, exec, policies, and user namespace |
| `CapEff` gains unexpected new capability | Expands privileged operation potential | Identify bit, process, timestamp, and acquisition path |
| Pod runs privileged or gains new hostPath | Node impact risk | Kubernetes audits, Pod diff, admission logs |
| Execs process outside normal image behavior | Could be debugging or exploitation | Process tree, release changes, user actions |
| Process attempts denied privileged operation | App misconfig or attack attempt | Seccomp/LSM audits and app logs |
| Service account makes unusual API calls | Credential risk independent of Linux UID | RBAC, API audits, and network telemetry |
| Node emits kernel/runtime alerts | Elevated risk beyond single container | Node inventory, CVE status, co-located Pods |

Never configure a blanket rule "UID 0 = attack" across every Pod, since authorized system workloads may hold approved privileges. What matters is **deviation from exact policy and anomalous behavior**.

## 26. Incident Analysis: Process Running with Higher Privileges Than Expected

Suppose an alert indicates a `billing-api` worker process has `CapEff` containing `CAP_NET_RAW`, whereas org policy requires dropping ALL.

### Step 1 — Verify the Event

- Confirm Pod UID, container ID, node, PID, and timestamp.
- Read `/proc/<pid>/status` for the **exact worker process**.
- Inspect `CapEff` and all other sets; decode with tooling rather than guessing from summary logs.

### Step 2 — Cross-Check Configurations

- Does the actual Pod manifest specify `capabilities.drop: ["ALL"]` on that container?
- Did the image digest, entrypoint, or runtime change?
- Are `capabilities.add`, privileged, file capabilities, or approved exceptions present?
- What are the user namespace and privilege scope?
- Do sibling processes in the container hold similar rights?

### Step 3 — Assess Observed Behavior

- Were process/network syscalls tied to that capability invoked?
- Was there anomalous outbound traffic, container exec, or resource access?
- Were tokens/secrets/cloud identities involved?
- Are there kernel/runtime/node error or compromise signs?

**Holding a capability does not prove it was used in an attack.** Behavioral evidence and exploitation conditions are needed.

### Step 4 — Reduce Risk and Preserve Evidence

- Save Pod state, image digest, process metadata, runtime telemetry, and API audits per runbooks.
- If risk is active, apply appropriate isolation while balancing forensic preservation and availability.
- Eliminate root cause: manifest, image, runtime/admission, or code.
- If host compromise signs appear, expand evaluation to the node and co-located workloads.
- Revoke/rotate credentials if exposure is suspected.

### Step 5 — Recover, Verify, and Post-Mortem

- Rebuild/deploy trusted artifacts under compliant policies.
- Verify `Uid/Gid`, all five `Cap*`, `NoNewPrivs`, and seccomp on the application PID post-rollout.
- Monitor logs/telemetry after changes.
- Update policy-as-code, regression tests, exception records, and operational docs.

## 27. Case Scenarios with Guided Solutions

### Scenario A — Non-Root UID Yet `CapEff=0x400`

A process has effective UID 10001 and `CapEff=0000000000000400`. Someone says "not root, so definitely zero capabilities."

**Analysis:** False. Mask `0x400` is `CAP_NET_BIND_SERVICE`, showing an active capability in the relevant context. Check why it was granted, whether needed, and applicable namespaces/resources.

### Scenario B — `CapEff=0` Yet `CapBnd` Retains Many Bits

A Pod is non-root and currently holds no effective capabilities, yet its bounding set has many bits set.

**Analysis:** This does not mean those rights are currently active. Still check `CapPrm/CapInh/CapAmb`, file capabilities, and `NoNewPrivs` if policy forbids gaining privileges via `execve`. Never cite `CapEff` alone to claim "cannot acquire new capabilities."

### Scenario C — Two Commands Return Different Results

Inside a container, `kubectl exec ... -- sh` shows a different `CapEff` from the long-running app process.

**Analysis:** The two commands observe **two different PIDs**. The runtime may spawn exec processes with different credentials, or the app may have dropped capabilities after startup. Inspect the app PID and record source/timestamp; never conclude policy failure solely from the shell.

### Scenario D — UID 0 in a User Namespace

A process shows UID 0 and `uid_map: 0 100000 65536`. A deployment team concludes "this is host root."

**Analysis:** If the parent is the initial user namespace, internal UID 0 maps to UID 100000 on the host. Check capability scope, mounts, and kernel. Cannot conclude full host root.

### Scenario E — Read-Only Rootfs Yet App Still Writes Files

The manifest sets `readOnlyRootFilesystem: true`, yet the app writes to `/tmp`.

**Analysis:** `/tmp` is likely a writable volume or tmpfs. Read-only rootfs does not make every mounted path read-only. Inspect `volumeMounts` and mount state before concluding policy failed.

### Scenario F — Over-Privileged Kubernetes Service Account

A process runs as UID 65532, `CapEff=0`, and `NoNewPrivs=1`, yet mounts a bearer token for a service account allowed to read Secrets.

**Analysis:** Linux privilege limits do not directly govern Kubernetes API rights. Narrow RBAC, disable token mounting if unneeded, restrict networking, monitor API audits, and protect the app against RCE.

### Scenario G — `Seccomp: 2` Means Kernel Patching Is Unnecessary?

**Analysis:** False. Seccomp filters restrict certain syscalls; they do not prove the profile blocks every exploit path or that the kernel has zero bugs. Patching, capability drops, user namespaces, and runtime controls remain necessary.

### Scenario H — Root Needed to Bind HTTP 80?

**Analysis:** Do not assume immediately. Check `ip_unprivileged_port_start`, network namespaces, and whether ingress/Service can forward traffic to port 8080. Grant `CAP_NET_BIND_SERVICE` only if genuine need is verified.

## 28. Bitmask Calculation Self-Check

### Question 1. CapEff Contains Only `0x1`

**Ask:** Which capability is effective per Linux bit indices?

**Answer:** `CAP_CHOWN` (bit 0). Yet file operations still depend on namespaces, mounts, and related mechanisms.

### Question 2. CapEff Is `0x2400`

**Ask:** Which bits are present?

**Answer:** `0x2000` + `0x400`: `CAP_NET_RAW` and `CAP_NET_BIND_SERVICE`. Never assume the process is actually opening raw sockets or binding low ports.

### Question 3. CapEff and CapPrm Are Both 0; CapBnd Is `0x400`

**Ask:** Does the process hold `CAP_NET_BIND_SERVICE` effectively?

**Answer:** No, per `CapEff` at observation time. Having that bit in bounding merely means it is not excluded from that bound; determining whether it can be gained via exec requires checking file capabilities, NoNewPrivs, and other rules.

### Question 4. `NoNewPrivs: 1` and `CapEff=0x400`

**Ask:** Is this a contradiction?

**Answer:** No. `NoNewPrivs` blocks certain paths to gain additional privileges via exec; capabilities already in the effective set can remain present.

### Question 5. `CapAmb=0x400`

**Ask:** Can it be ignored solely because the app runs as UID 10001?

**Answer:** No. Ambient capabilities preserve rights across certain execs; check related sets and the granting source.

### Question 6. Container UID 10001, Mapping `0 100000 65536`

**Ask:** What is the corresponding UID in the parent namespace?

**Answer:** \(100000+10001=110001\). If the parent namespace is not the initial namespace, you cannot yet claim that is the final host UID.

### Question 7. Manifest Drops ALL, Yet Another Pod's `CapEff` Shows Bits

**Ask:** What is the reasonable conclusion?

**Answer:** Inspect the **exact Pod/container/PID**, running state, init/sidecars, actual manifest, runtime, and exceptions. Never use data from another Pod to contradict the config of the Pod under review.

## 29. Workload Acceptance Checklist

To complete a review, gather evidence for:

### Exact Identity and Process

- [ ] Identify exact cluster/namespace/Pod UID/container ID/node or Docker container.
- [ ] Identify the PID and process actually handling requests/running critical code.
- [ ] Read `Uid/Gid/Groups`, including filesystem IDs and supplementary groups.
- [ ] Read `uid_map/gid_map` and identify the user namespace/parent accurately.
- [ ] Never confuse `kubectl exec` shell output with the application process.

### Exact Capabilities and Policies

- [ ] Record all five: `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, `CapAmb`.
- [ ] Decode all non-zero bits using tooling or verifiable math.
- [ ] Inspect `NoNewPrivs` and privilege-escalation restrictions.
- [ ] Inspect seccomp and LSM profiles where supported.
- [ ] Confirm no unapproved privileged mode, host sockets, hostPath, or broad capabilities.
- [ ] If file capabilities/setuid binaries exist, assess privilege gain across `execve`.
- [ ] Compare runtime state against the baseline of **each exact container**, not just Pod level.

### DevSecOps Lifecycle Alignment

- [ ] Running image digest matches reviewed artifact, with scan/SBOM/provenance per policy.
- [ ] Runtime/kernel/nodes remain patched.
- [ ] Secrets, service accounts, RBAC, cloud/DB IAM, and networking are reviewed separately.
- [ ] Process/credential telemetry and audit channels exist to investigate drift.
- [ ] Privilege exceptions carry owners, rationale, scope, expirations, and revocation plans.
- [ ] Tested that running non-root/dropping capabilities preserves app functionality.
- [ ] Post-rollout evidence confirms configurations are **actually enforced**.

## 30. Essential Terminology

- **Process credentials:** identity/privilege attributes used by the kernel to decide access.
- **Real UID/GID:** real identity in a process's credentials.
- **Effective UID/GID:** active identity used in most permission checks.
- **Saved set-ID:** saved identity enabling specific permitted identity transitions.
- **fsuid/fsgid:** filesystem identities used in many file permission checks.
- **Supplementary groups:** additional groups affecting access checks.
- **User namespace:** dedicated Linux identity space for UID/GID and scoped privileges.
- **`uid_map`/`gid_map`:** ID mapping tables between child and parent namespaces.
- **Linux capability:** discrete special privilege split from monolithic traditional root powers.
- **`CapInh`:** inheritable capabilities set.
- **`CapPrm`:** permitted capabilities set.
- **`CapEff`:** effective capabilities set.
- **`CapBnd`:** bounding capabilities set.
- **`CapAmb`:** ambient capabilities set.
- **`execve`:** system call executing a new program, potentially recalculating credentials.
- **File capabilities:** `security.capability` metadata attached to executables per filesystem/kernel support.
- **`no_new_privs`:** flag blocking additional privilege gain via corresponding exec mechanisms.
- **Seccomp:** mechanism restricting system calls usable by a process.
- **LSM:** Linux Security Module; framework for policies like AppArmor or SELinux.
- **Privilege escalation:** gaining higher privileges for a process/principal than held previously.
- **Least privilege:** granting strictly the permissions required for the assigned function.
- **Runtime drift:** divergence between actual running state and defined baseline/configuration.
- **Blast radius:** scope of systems/data affected if an incident occurs.

## 31. Summary: What Makes a Credible Verification Report?

Linux security cannot be reduced to "is the app running as root?" A credible verification links **user/groups**, **user namespace mappings**, **all five capability sets**, **exec privilege-transition conditions**, **seccomp/LSM**, and **resources reachable by the process**.

Remember this sequence of questions:

1. **Right process?** PID, container, Pod UID, image digest, and timestamp?
2. **Who is the process?** Real/effective/saved/fs UID/GID, supplementary groups, mappings?
3. **Which Linux privileges does it hold?** CapInh, CapPrm, CapEff, CapBnd, CapAmb?
4. **Can privileges change?** NoNewPrivs, file capabilities, setuid, exec?
5. **How are other layers protecting it?** Seccomp, MAC, mounts, runtime/node patches?
6. **What non-Linux risks remain?** Secrets, RBAC, workload identities, registry/CI, cloud/DB permissions, and network?

**Core conclusion:** **Images and manifests state intent; `/proc` and runtime telemetry reveal what privileges the process actually runs with.** Understanding both evidence layers alongside target resource boundaries lets DevSecOps teams prove least privilege, spot drift, and respond to incidents with evidence—from image build and artifact distribution to container and Kubernetes operations.
