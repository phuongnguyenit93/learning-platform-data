# Analyzing policy-blocked errors through logs

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across build, distribution, and workload execution: image design, vulnerability scanning, SBOMs, registry protection, Linux privilege minimization, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Kernel security policies.  
> **Focus:** Reading logs and correlating evidence to distinguish operations blocked by **seccomp, AppArmor, SELinux, capabilities, filesystem permissions, deployment policies, or other controls**; identifying root causes and fixing the right layer without hastily disabling defenses.

## 1. Opening scenario: "Permission denied" does not tell you which policy blocked it

After the DevSecOps team applies hardening configurations, Pod `report-worker` fails to write its report. Application logs show:

```text
2026-12-14T08:02:16Z ERROR report-worker:
open /var/lib/reports/output.json: permission denied
```

One team member proposes changing `runAsUser` to root; another wants to disable seccomp, while operations suspects NetworkPolicy is blocking it.

**None of these fixes is substantiated by that error message alone.** The exact same `permission denied` error can come from:

- A file or directory missing owner/group/ACL permissions.
- User namespaces or `fsGroup` causing effective identity to mismatch volume permissions.
- AppArmor denying an `open` operation on that path.
- SELinux blocking access by label and object class.
- Seccomp returning an error code for a **system call**, sometimes surfacing like a permission error.
- The process lacking a capability needed for a genuinely privileged operation.
- Filesystem or mount restrictions; e.g., a read-only root filesystem usually yields `Read-only file system`.
- An API/authorization error at an entirely different layer, such as Kubernetes API returning HTTP 403.

Each cause must be **proven using evidence appropriate to its control layer**. The goal is not "make the error vanish at any cost," but **restoring legitimate functionality within the smallest privilege scope**.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish application errors, errnos, system calls, kernel audits, Kubernetes Events, and control plane logs.
2. Read the core fields of a `SECCOMP`, AppArmor `DENIED`, and SELinux `AVC denied` event.
3. Correlate a kernel event to Pod, container, process, node, image digest, and timestamp.
4. Recognize when **the absence of `DENIED` logs** is insufficient to rule out a policy or assert no error occurred.
5. Identify differences across seccomp, LSMs, DAC/ACL, Linux capabilities, admission, RBAC, NetworkPolicy, and cgroups/OOM.
6. Build an investigative workflow using **read-only** commands while respecting RBAC and host log access rules.
7. Propose least-privilege remediations: adjusting application, data, volume, or scoped policy—avoiding `privileged`, `Unconfined`, or node-wide SELinux disabling.
8. Write a reproducible triage report with hypotheses, evidence, confidence levels, and closure criteria.

## 2. A request can be blocked at multiple layers

Consider the path of an operation executed by an application in Kubernetes.

```mermaid
flowchart TB
    CLI["Client / triggering event"] --> APP["Application inside Pod"]
    APP --> A{"Request to Kubernetes API?"}
    A -->|"Yes"| API["Authn / RBAC / admission"]
    A -->|"No: Linux task"| SC["Process system call"]
    SC --> SEC["seccomp: syscall control"]
    SEC --> LSM["LSM: AppArmor / SELinux if enabled"]
    LSM --> OS["DAC/ACL, capabilities, namespaces, mount/filesystem"]
    OS --> RESULT["Syscall outcome / errno"]
    API --> APIRES["HTTP status / Kubernetes Event"]
    APP --> NET["Service connection over network"]
    NET --> NW["NetworkPolicy, target authn/authz, TLS, routing"]
```

This diagram shows **control groups to consider**, not claiming every syscall traverses every box in strict sequence or touches every layer in a single operation. The kernel evaluates varying conditions depending on the syscall and access path.

For example: opening a file passes filesystem checks and may hit AppArmor or SELinux; calling the Kubernetes API undergoes identity/RBAC checks independent of Linux UIDs; connecting to a DB may be blocked by network policies or DB authorization.

### 2.1. Table routing errors to appropriate log sources

| Symptom | Candidate causes to test/exclude | Evidence sources to inspect |
|---|---|---|
| `Operation not permitted` / `EPERM` | Seccomp `ERRNO`, missing capability, filesystem/kernel policy | Syscall context, `SECCOMP` audit, `Cap*`, seccomp profile, LSM |
| `Permission denied` / `EACCES` | DAC/ACL, path traversal, AppArmor/SELinux, volume perms | App logs, LSM audit, `id`, permissions/mounts, UID/GID mapping |
| `Read-only file system` / `EROFS` | Read-only rootfs/volume, filesystem mount | Pod spec, mount state, target path |
| `Bad system call` / killed by `SIGSYS` | Seccomp trap/kill or another signal source | Kernel audit, signal/exit status, runtime logs, seccomp config |
| `Function not implemented` / `ENOSYS` | Syscall unsupported by kernel **or** seccomp returns ENOSYS | Kernel version, seccomp policy, controlled strace/tests |
| `Forbidden` from Kubernetes API | RBAC, admission, or policy/control-plane check | Kubernetes API response, audit, Events, admission policy |
| HTTP 403 from internal service | Target service's own authorization | App/service audit, identity, request ID; don't blame kernel yet |
| Timeout calling service | Network/DNS/CNI, NetworkPolicy, service availability | Flow/DNS logs, app/client telemetry, network policies |
| Container `OOMKilled` | Exceeded memory limit / OOM or resource reason | Pod status, Events, node/cgroup logs; not seccomp by default |
| Container fails to initialize | Runtime setup, image, admission, profile, or volume | `describe pod`, Events, kubelet/runtime logs |

Never replace analysis with rigid mappings like "`EPERM` = seccomp" or "`EACCES` = SELinux." An errno **lacks sufficient detail to identify the denying source**.

## 3. Distinguishing application, kernel, runtime, and Kubernetes logs

Five observation sources commonly appear in the same incident without carrying identical contents:

| Source | Typically provides | What it does NOT prove by itself |
|---|---|---|
| **Application logs / stdout-stderr** | Business flow, paths, exceptions, errno/HTTP responses | Which kernel policy made the decision |
| **Linux audit/kernel journal** | Certain seccomp, AppArmor, SELinux, process/system events | That every failure was logged or no rate-limit/drop occurred |
| **Container runtime / kubelet** | Initialization failures, profile setup, mounts, cgroups, lifecycle state | Reason behind individual `open()` or syscalls |
| **Kubernetes Events/API/audit** | Admission, scheduling, image, volume, API requests and authorization | All syscalls executed by container processes |
| **CNI/service/cloud/DB telemetry** | Connections, network policies, IAM, API and data permissions | Host seccomp/LSM status |

**Common mistake:** reading only `kubectl logs` and concluding the kernel didn't block anything because no `DENIED` line appeared. Container logs collected by Kubernetes are mainly process stdout/stderr; **kernel audits normally reside on the node/audit pipeline**, rarely inside app logs.

### 3.1. One event can produce multiple records

For instance, when a process calls `openat()`:

1. The application logs "failed to open file."
2. The kernel may emit an AppArmor or SELinux record if blocked by an LSM and auditing is enabled.
3. The runtime does not necessarily emit a separate error for file operations.
4. No Kubernetes Event need be created if the Pod continues running.

Conversely, if a Pod is **rejected at creation** by admission, no process ever started, so `/proc/<pid>` or container syscall logs will not exist.

### 3.2. Logs are not an absolute complete truth

Absence of a denial record may happen because:

- Policy allowed the operation; another layer caused the error.
- The blocked action type **is not audited** under current settings.
- Audit filters, kernel logger, agents, or pipelines did not capture the event.
- Events were rate-limited, dropped, stored on a different node, or expired past retention.
- Wrong PID/namespace/node/timestamp was queried.
- The application raised an error inside user space without an underlying kernel-denied syscall as assumed.

Therefore, separate **"not observed in log source X"** from **"proven policy X is uninvolved."**

## 4. Establishing context before reading any `DENIED` line

A kernel record showing `pid=4378` or `comm="worker"` is insufficient to tie it to a specific Kubernetes Pod. Multiple containers can share a binary name, PIDs get reused, and container PIDs differ from host PIDs.

Always record:

- Error timestamp and timezone, ideally UTC ISO 8601.
- Cluster, Kubernetes namespace, Pod **name and UID**, container name/ID, image digest.
- The node hosting the Pod **at the time of the incident**.
- Process/executable name, PID per observed namespace, UID/GID, and service account if relevant.
- Target file path, syscall, or action, plus error message/errno.
- Revision, image, and manifest/policy changes around when errors began.

### 4.1. Read-only commands in Kubernetes

With read access on a test cluster or authorized system:

```bash
kubectl get pods -n demo-security -o wide

kubectl get pod report-worker-abc123 -n demo-security \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'

kubectl describe pod report-worker-abc123 -n demo-security

kubectl get events -n demo-security \
  --sort-by=.metadata.creationTimestamp
```

`report-worker-abc123` is an example; substitute the real Pod name. With Deployment/Job workloads, Pods may have been replaced; investigating past incidents requires metadata and logs captured **at event time**, not just the current replacement Pod.

### 4.2. Collecting lifecycle-aware application logs

```bash
kubectl logs report-worker-abc123 -n demo-security \
  -c worker --timestamps

# Only when container restarted and logs from the prior run still exist:
kubectl logs report-worker-abc123 -n demo-security \
  -c worker --previous --timestamps
```

`--previous` retrieves the prior container instance's logs **if present**; it is not a permanent crash archive. Use centralized logging for longer-term investigations.

Never print environments containing secrets, bearer tokens, or sensitive files just to "gather more evidence." Collected logs may hold customer data; store and share per security policy.

## 5. From application errors to syscalls and return codes

Apps typically report library-level errors: "cannot open file," "cannot create namespace," "cannot use socket." Determining the kernel cause requires knowing **which system call** failed and its errno.

### 5.1. Key errnos to remember

| Code | General meaning | Possible causes to examine |
|---|---|---|
| `EACCES` | Permission denied | DAC/ACL, LSM, path traversal, or other policy |
| `EPERM` | Operation not permitted | Missing privilege/capability, seccomp `ERRNO(EPERM)`, kernel policy |
| `EROFS` | Read-only filesystem | Read-only rootfs or mount/volume |
| `ENOENT` | No such file or directory | Path missing inside mount namespace, config error |
| `ENOSYS` | Function not implemented | Syscall unsupported by kernel or seccomp returns ENOSYS |
| `EOPNOTSUPP` | Operation not supported | Filesystem, kernel feature, or object lacks support |
| `EADDRINUSE` | Address already in use | Port already bound; typically not seccomp |
| `ENOMEM` | Cannot allocate memory | Resource exhaustion/limits; needs additional telemetry |

These errnos are **classification hints**, not a one-to-one mapping from errno to policy.

### 5.2. Distinguishing `EPERM` from `EACCES`

- `EACCES` commonly appears in file/path access checks and permission controls.
- `EPERM` typically indicates the operation is disallowed by privilege/policy.

However, seccomp can return **whatever errno a profile chooses**, so do not exclude seccomp merely because an app reports `EACCES` instead of `EPERM`. Similarly, missing capabilities can produce `EPERM` with no seccomp event.

### 5.3. Not every error generates a kernel audit

An app may reject an operation via internal checks before calling the kernel. Libraries may try fallbacks after errors or wrap `errno` into generic exceptions. Complex issues may need syscall observation via tools like `strace` in **authorized staging**, bearing in mind `strace` uses ptrace and can expose sensitive data.

Never run `strace -f` across an entire production node or secret-bearing process just to hunt one bug; limit PID, duration, and captured data with proper approval.

## 6. Seccomp: blocking system calls by number, arguments, and action

**Seccomp (secure computing)** is a kernel mechanism restricting which syscalls a process may execute. Container runtimes generally install seccomp filters when starting workloads.

A policy can:

- Allow a syscall: `SCMP_ACT_ALLOW`.
- Return a specific errno: `SCMP_ACT_ERRNO`.
- Terminate the process or thread: `KILL`-family actions.
- Raise `SIGSYS` for signal handling under `TRAP`.
- Log while allowing: `SCMP_ACT_LOG`, depending on support and configuration.
- Delegate decisions to a supervisor: `USER_NOTIF`, when used by runtime/app.
- Execute other actions depending on kernel and profile tooling.

**Being blocked by seccomp does not always generate `SIGSYS`.** If a profile returns `EPERM`, the app sees only a failed syscall. If it returns `ENOSYS`, the program may assume the kernel lacks the syscall and try a fallback.

### 6.1. Example relation between syscall and policy

Suppose an app invokes a syscall for a newer Linux feature and receives `ENOSYS`. At least two hypotheses exist:

1. The node kernel is too old or lacks support for that syscall.
2. The seccomp profile explicitly returns `ENOSYS`.

Check kernel version, runtime profile, and audit/telemetry. Never fix it by making the entire container `Unconfined` before distinguishing these two cases.

### 6.2. `RuntimeDefault`, `Localhost`, and `Unconfined` in Kubernetes

```yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
```

- `RuntimeDefault` requests the container runtime's default profile; exact contents depend on runtime/version.
- `Localhost` selects a profile present on the node as supported by runtime/kubelet, requiring distribution to relevant nodes.
- `Unconfined` drops profile-based seccomp restrictions for that container scope; usually **not** an appropriate fix for production app errors.

A Pod omitting a seccomp declaration is not proof it runs `Unconfined`, as clusters/runtimes may apply default profiles via baseline settings. Verify via runtime state and node policy.

## 7. Analyzing a `SECCOMP` audit record

This is a **synthetic illustrative log**, not a live event:

```text
type=SECCOMP msg=audit(1734163200.123:414):
  auid=4294967295 uid=10001 gid=10001 ses=4294967295
  pid=4378 comm="report-worker" exe="/app/report-worker"
  sig=0 arch=c000003e syscall=437 compat=0
  ip=0x7f0000000000 code=0x00050001
```

Real audit events may span a single line, include more or fewer fields, and format differently depending on kernel, audit pipeline, and architecture. These values are **solely for reading practice**.

### 7.1. Decoding field meanings

| Field | Meaning | Investigative usage |
|---|---|---|
| `type=SECCOMP` | Seccomp mechanism event | Direct indicator to evaluate syscall policy |
| `msg=audit(time:serial)` | Timestamp and audit event serial | Correlate records sharing serial/time |
| `pid` | PID in kernel audit context | Match against process inventory/Pod at event time |
| `comm` | Short process name | Hint only, **not a unique identifier** |
| `exe` | Associated executable | Helps identify binary; cross-check image/process |
| `uid/gid` | Identity in log context | Check user namespace mapping and other UIDs if needed |
| `auid/ses` | Audit login UID/session | In containers/daemons, often "unset"; don't jump to anomaly conclusions |
| `arch` | Syscall ABI architecture | Mandatory when decoding syscall number |
| `syscall` | System call number | Look up **for that architecture**; never share one table across all CPUs/ABIs |
| `sig` | Signal info when recorded | Do not infer action without checking `code` |
| `code` | Seccomp return action/data value | Clarifies handling type per kernel definition |
| `ip` | Instruction pointer in audit context | Useful with symbols/debug data, insufficient alone |

In the example, `arch=c000003e` is the audit ABI code for x86-64, and syscall number 437 corresponds to `openat2` on that ABI. On another ABI, number 437 **must not be assumed to carry the same name**.

### 7.2. Why read `code` instead of just `syscall`?

The `code` value reflects seccomp action details; illustrative `0x00050001` indicates an action in the `SECCOMP_RET_ERRNO` family, with data bits specifying errno 1 (typically `EPERM` on Linux). Thus the app receives "Operation not permitted" rather than being killed.

Never force every event into one fixed code. Profiles and kernels can return different `ERRNO`, `TRAP`, or `KILL`. Use platform-accurate tools/definitions while confirming event sources and app behavior.

### 7.3. Do not misread `auid=4294967295`

In Linux audit, this unsigned value typically represents **unset audit login UID**. For processes launched via a runtime without an interactive login session, this is routine. It is **not proof** the process spoofed a user or received UID 4294967295.

Process identity used in permission checks comes from `uid/euid/fsuid`, groups, and credentials; inspect those fields instead of inventing meanings for `auid`.

## 8. Collecting seccomp logs: presence, absence, and limits

On Linux nodes where operators are **authorized to read audit/kernel logs**, common commands include:

```bash
# Audit source, if audit subsystem and ausearch are installed.
sudo ausearch -m SECCOMP -ts recent -i

# Kernel journal, if node runs journald and user has permissions.
sudo journalctl -k --since "15 minutes ago" --no-pager

# Check seccomp mode of application PID without reading raw credentials.
grep -E '^(Seccomp|Seccomp_filters|NoNewPrivs):' /proc/<pid>/status
```

These are **read** commands, yet `sudo` should only be used by personnel authorized for node operations per policy. If you hold only Kubernetes namespace permissions, request relevant logs from the platform team; do not seek host root access.

### 8.1. Why might no `SECCOMP` events appear?

- Seccomp action/profile is configured not to log.
- Kernel audit or log pipelines are disabled or not collecting that event type.
- Records were filtered/rate-limited/dropped.
- Wrong node or timeframe queried.
- Runtime failed creating profile/process before execution started.
- Application failed for a non-seccomp reason.

Some systems expose `/proc/sys/kernel/seccomp/actions_logged` showing which action types can be logged per configuration. **Reading configuration does not guarantee events exist**; audit/filter settings and specific actions still govern output.

### 8.2. Checking policy config without disabling controls

```bash
# Read-only status check on an authorized node:
cat /proc/sys/kernel/seccomp/actions_logged

# View running kernel release:
uname -r
```

`actions_logged` may not exist on all kernels or inspection environments. Never alter production sysctl/audit policies just to "force logging at any cost" without owner approval and impact analysis.

### 8.3. Confirming configuration actually attached to the process

Combine:

- Pod/Container `securityContext.seccompProfile` or other runtime settings.
- `Seccomp` of the **application PID** in `/proc/<pid>/status`.
- Runtime/kubelet logs if profiles fail to load or Pods fail creation.
- Matching audit events and staging reproduction.

`Seccomp: 2` only indicates filter mode, **not proving** the intended profile is in use. Verifying a specific profile may require evidence from runtime configs, image/node policies, or profile management tooling.

## 9. AppArmor: access denial logs by profile

**AppArmor** is a Linux Security Module applying access policies by profile, commonly involving file paths and other operations. When enabled and audited, an event can contain `apparmor="DENIED"`.

**Synthetic log** example:

```text
audit: type=1400 apparmor="DENIED"
  operation="open" profile="k8s-report-worker"
  name="/var/lib/reports/output.json"
  pid=4378 comm="report-worker"
  requested_mask="w" denied_mask="w"
  fsuid=10001 ouid=0
```

### 9.1. Reading each field

| Field | Interpretation |
|---|---|
| `apparmor="DENIED"` | AppArmor logged denying an operation under the profile |
| `operation="open"` | Type of operation involved |
| `profile=...` | Applied profile name; verify it matches the Pod/process |
| `name=...` | Object/path recorded by audit; depends on policy and kernel representation |
| `requested_mask` | Permissions requested by the process in that operation |
| `denied_mask` | Portion of permissions denied |
| `pid/comm` | Process hint; correlate with node/Pod |
| `fsuid/ouid` | Process filesystem credential and associated owner when logged |

For instance, `requested_mask="w" denied_mask="w"` indicates **write permission** was denied. If the app only needs `/tmp` yet tried writing `/var/lib/reports`, the sound fix may be changing the write path/volume, **not opening the profile to the whole filesystem**.

### 9.2. Enforce and complain

AppArmor supports **enforce** and **complain** modes for profiles:

- Enforce: deny rules can be actively enforced.
- Complain: behaviors that would be forbidden may be **logged** without blocking in the same way.

In logs, complain-mode events may appear as `ALLOWED` or carry mode-specific fields depending on version/config. **Never read an audit event as "successfully blocked" if the live profile is actually in complain mode.**

### 9.3. Inspection commands for authorized environments only

```bash
# On a Linux node with AppArmor and permission to read kernel journal:
sudo journalctl -k --since "15 minutes ago" --no-pager |
  grep -Ei 'apparmor|DENIED'

# If matching system utilities exist:
sudo aa-status

# View LSM label/profile of the exact process when permitted:
cat /proc/<pid>/attr/current
```

`aa-status` may be uninstalled or fail to reflect a Pod's state if run on the wrong node. `/proc/<pid>/attr/current` semantics vary by LSM. Denial details must be correlated with the process/container and actual profile config.

## 10. SELinux: analyzing `AVC denied` records

**SELinux** is a Linux Security Module grounded in labels and Mandatory Access Control policies. On denial when audited, logs may contain `avc: denied` with **source context**, **target context**, and **object class**.

**Synthetic log** example:

```text
type=AVC msg=audit(1734163220.450:422):
  avc: denied { write } for pid=4378 comm="report-worker"
  name="output.json" dev="dm-0" ino=39104
  scontext=system_u:system_r:container_t:s0:c123,c456
  tcontext=system_u:object_r:var_log_t:s0
  tclass=file permissive=0
```

### 10.1. Key fields

| Field | Meaning |
|---|---|
| `type=AVC` / `avc: denied` | SELinux access check record |
| `{ write }` | SELinux permission requested or denied |
| `pid/comm` | Related process; correlate with Pod/node |
| `scontext` | Security context of the subject (process) |
| `tcontext` | Security context of the target object |
| `tclass=file` | Object class checked by SELinux |
| `permissive=0` | Event state indicating the operation faced enforcing policy in that context |
| `permissive=1` | Generally logs violations while allowing under permissive mode; verify actual state |

An SELinux context consists of components like **user:role:type:level/categories**. In the example, `container_t` denotes the process type while `var_log_t` denotes the object type. A type/label mismatch can be an important clue, yet **is insufficient alone** without inspecting policy and mounts.

### 10.2. Why is mode `0777` still denied?

Linux commonly enforces both **Discretionary Access Control** (DAC: owner/group/ACL) and SELinux MAC. A file whose DAC mode permits writing can still be rejected by SELinux due to an incompatible security context.

**Never fix with `chmod 777`** when the root cause is MAC labels/types or policy. Broadening DAC fails to lift MAC blocks while introducing risk if another layer changes.

### 10.3. Collecting SELinux audits

```bash
# Read-only on authorized nodes when auditd/ausearch exists:
sudo ausearch -m AVC,USER_AVC,SELINUX_ERR -ts recent -i

# On systems using journal:
sudo journalctl -k --since "15 minutes ago" --no-pager |
  grep -Ei 'avc:|selinux|denied'

# If SELinux tools are available:
getenforce
```

`getenforce` reports SELinux status on the inspected environment; **never confuse the Pod's node with your workstation**. On other systems SELinux may be disabled or absent, which is why identifying the active LSM comes before analysis.

### 10.4. Controlled remediation approaches

Valid options include:

1. Fix the data location or volume to match container policy.
2. Check and restore **proper labels** for the data type and platform-supported mount method.
3. Use appropriate volume/CSI drivers and context settings, accounting for shared storage.
4. If an exception is proven, make a scoped policy edit with review, testing, and auditing.

Never switch entire nodes to permissive/disabled just to silence errors. Tools like `audit2why`/`audit2allow` can aid analysis where installed, yet **suggested outputs are not safe policies to apply blindly**. First determine whether it is a wrong label, wrong volume, app logic flaw, or genuinely needed privilege.

## 11. Comparing the three layers: seccomp, AppArmor, and SELinux

| Mechanism | Typically controls | Characteristic log markers | What else to check |
|---|---|---|---|
| **Seccomp** | System calls and certain arguments per profile | `type=SECCOMP`, `syscall`, `arch`, `code` | Profile, errno/signal, kernel/ABI |
| **AppArmor** | Operation permissions per profile; many path-based decisions | `apparmor="DENIED"`, `operation`, `profile`, `name` | Enforce/complain profile, mount/path, requested/denied masks |
| **SELinux** | MAC permissions via labels/contexts and policy | `avc: denied`, `scontext`, `tcontext`, `tclass` | Enforcing/permissive, type/label, MCS, volume policy |

All three can exist on a system depending on LSM and runtime config. **Never assume every cluster runs both AppArmor and SELinux**, or that two mechanisms log audits to the same place/format. Concurrent LSM support and specific policies depend on kernel and platform.

### 11.1. Three conclusions to avoid confusing

- "AppArmor logged `DENIED`" does not prove seccomp also blocked a syscall.
- "Having `Seccomp: 2`" does not prove AppArmor/SELinux is enabled.
- "SELinux in permissive" does not mean DAC, seccomp, or Kubernetes API authorization disappeared.

### 11.2. Why resource context correlation matters

For example, when a process tries to read a file:

- Seccomp can block the syscall without inspecting file paths.
- AppArmor can check paths/permissions against its profile.
- SELinux can check subject and object labels.
- DAC can check `fsuid`/`fsgid`, groups, and ACLs.
- Mounts can refuse writes due to read-only flags.

All look like "open failed," yet the fixes are **completely different**.

## 12. Not every failure is "kernel policy denied"

A skilled triage engineer knows how to **rule out the wrong layers** before tuning security controls.

### 12.1. DAC, ACLs, UID/GID, and user namespaces

If an app fails writing a file with `EACCES` and no LSM audit appears, check:

- `Uid/Gid/Groups` of the exact process.
- `uid_map/gid_map` if the container uses user namespaces.
- Owner/mode/ACLs on the file and parent directories.
- Volume mounts, `fsGroup`, `readOnly`, and storage/idmapped mount mechanics.

Example:

```text
Inside UID = 1000
uid_map = 0 100000 65536
Host directory owner = 1000, mode = 0700
```

If the parent namespace is the initial host namespace, container UID 1000 maps to **101000 outside**, so under basic DAC it lacks owner rights to a directory owned by host UID 1000. This is solvable via properly scoped ownership/ACLs/volumes, not relaxing seccomp.

### 12.2. Missing Linux capabilities

A network management action can fail with `EPERM` because the process lacks `CAP_NET_ADMIN` in the matching namespace.

Check:

```bash
grep -E '^(Uid|Gid|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' \
  /proc/<pid>/status
cat /proc/<pid>/uid_map
```

However, holding `CAP_NET_ADMIN` inside a child user namespace **does not automatically** grant rights to configure host networking. Real authority depends on which namespace owns the resource and other policies.

### 12.3. Read-only root filesystem

A Pod with `readOnlyRootFilesystem: true` trying to write to rootfs can receive `EROFS`. The proper fix is providing a writable temp/volume **at the right path and size**, not flipping the entire rootfs writable by default.

### 12.4. `OOMKilled` differs from policy-denied syscalls

`OOMKilled` in Pod status relates to memory/cgroups. It does not mean seccomp/LSM denied a call. Inspect memory limits, usage, container exit reasons, and node events.

### 12.5. Never "grant all privileges to test"

Turning on `privileged`, adding `CAP_SYS_ADMIN`, switching to UID 0, or mounting the whole host filesystem may make symptoms disappear while creating greater risk than the original bug. If the goal is analysis, first gather **evidence pinpointing the denying layer**.

## 13. Kubernetes admission: rejected before any syscall happens

**Pod Security Admission**, `ValidatingAdmissionPolicy`, or admission webhooks can reject Pod/workload creation/updates before a Pod ever runs.

**Synthetic message** example:

```text
Error from server (Forbidden): pods "unsafe-demo" is forbidden:
violates PodSecurity "restricted":
privileged, allowPrivilegeEscalation, unrestricted capabilities
```

This is an **admission policy** rejection, not a kernel seccomp log. No `unsafe-demo` process was blocked by seccomp because the Pod **was never created**.

### 13.1. What to look up

- API HTTP response and admission message.
- Namespace and Pod policy labels.
- Manifest before/after mutation or other governing policies.
- User/service account submitting the API call and its permissions.
- API audit logs if authorized to inspect.

### 13.2. Is RBAC `Forbidden` the same as admission?

Not quite:

- **Authorization/RBAC** denies when the principal lacks `create pods`, `patch deployments`, or `get secrets` rights.
- **Admission** evaluates object contents once a request passes prior checks; it can reject Pods carrying dangerous privileges.
- A `Forbidden` message may require inspecting **message/audit** to tell which step rejected it.

Never grant `cluster-admin` to an application just because an API call returned 403.

### 13.3. Seccomp profile unavailable on the node

If a Pod requests `seccompProfile.type: Localhost` yet the profile is missing or fails runtime loading, the container may **fail to start**. Symptoms appear in `kubectl describe pod` and kubelet/runtime logs, **not** as post-startup blocked syscall events.

Fix profile distribution and runtime/node compatibility rather than degrading nodes to `Unconfined`.

## 14. NetworkPolicy and target services: common triage distractions

A Pod may suffer:

- Timeouts from egress NetworkPolicy.
- DNS query failures from blocked DNS.
- HTTP 401/403 from wrong API credentials.
- TLS errors from mismatched certs/hostnames.
- DB rejections from missing schema privileges.
- Cloud IAM `AccessDenied` rejections for its role.

These errors **are not diagnosed via a `type=SECCOMP` line** unless a syscall was genuinely blocked and caused the analyzed failure.

### 14.1. Quick lookup table

| Symptom | Where to check first | Typically involved control |
|---|---|---|
| Connection timeout to DB | Client logs, DNS, flow logs, service endpoint | CNI/NetworkPolicy, routing, firewall |
| Connects yet DB returns "permission denied" | DB audit/grants, principal | DB authorization, not container UID |
| Kubernetes API returns 403 | API response, audit, RBAC bindings | Service account/RBAC/admission |
| Cloud bucket access denied | Cloud audit, identity mapping, role policy | IAM/trust policy, not AppArmor by default |
| `socket()` call returns `EPERM` | Syscall trace/audit, capabilities, and seccomp | Separate syscall blocking from other network rights |

### 14.2. NetworkPolicy does not write audits into the kernel journal in the same format

Depending on CNI/dataplane, network policy logs may live in separate flow-log systems, agents, or monitoring tools. Failing to find `apparmor="DENIED"` does not prove traffic was allowed by NetworkPolicy.

In clusters with varied dataplanes, ask operators **which component logs policy decisions** and where logs are stored.

## 15. Three-ring evidence collection workflow

To avoid wasting time scanning entire node logs, start from the ring with the clearest identifiers.

### Ring 1 — Pod and application

1. Collect namespace, Pod UID, container name/ID, node.
2. Record error timestamp and application operation.
3. Gather app logs and `describe pod`/related Events.
4. Inspect live manifest, image digest, `securityContext`, and volumes.
5. Determine whether a process started or failed pre-runtime.

### Ring 2 — Node/kernel policy

1. Access **only the exact node** where the workload failed.
2. Query kernel audit/journal within a narrow time window.
3. Classify `SECCOMP`, AppArmor, `AVC denied`, or other filesystem/kernel errors.
4. Correlate PID/`comm`/`exe`, and cgroup/container attribution where infrastructure provides it.
5. Verify live process state and runtime policy.

### Ring 3 — Related services and infrastructure

1. Network flows, DNS, service mesh, gateways, CNI.
2. Kubernetes API audit, RBAC, and admission.
3. DB/cloud IAM audits or CSI/storage logs.
4. CI/registry/provenance when image/build changes are suspected.
5. Recently deployed node/kernel/runtime/policy changes.

**Principle:** expand collection rings only as hypotheses require—never dump all sensitive data first and sort later.

## 16. Correlating events by time and identity

An application error at `08:02:16Z` may match kernel audit timestamps in another format or journal logs in node timezone. Normalize time before chaining events.

```mermaid
sequenceDiagram
    participant App as App in Pod
    participant Kernel as Linux kernel / LSM
    participant Audit as Node audit/journal
    participant K8s as Kubernetes
    App->>Kernel: openat() or other syscall
    Kernel-->>App: -1, errno or signal when blocked
    opt Audit rules record event
        Kernel->>Audit: SECCOMP / AppArmor / AVC
    end
    App->>App: Write exception/error log
    K8s->>K8s: May record Event if error affects lifecycle
```

### 16.1. Which fields link events?

| Group | Attributes | Pitfalls |
|---|---|---|
| **Time** | UTC, epoch, journal timestamp, event time | Clock skew, timezones, retention |
| **Workload** | Cluster, namespace, Pod UID | Pod names can be reused; new Pod ≠ old Pod |
| **Runtime** | Container ID, cgroup/container mapping | Not every kernel log includes container ID |
| **Process** | Host PID, `comm`, `exe`, process start time | PIDs get reused; `comm` is truncated |
| **Identity** | UID/GID, user namespace, service account | Container UID may differ from host-visible ID |
| **Artifact** | Image digest, release revision | Mutable tags can point to different artifacts |
| **Policy** | Seccomp profile, AppArmor profile, SELinux context | Manifest may differ from runtime state |

### 16.2. Wrong-node correlation error

A Pod reschedules onto node B after crashing on node A. Inspecting only current status, an on-call engineer checks node B for `DENIED`, finds nothing, and concludes the kernel isn't involved.

Always check **node placement at incident time** from events/history/central telemetry. If the old Pod is gone and evidence is lost, document the gap rather than fabricating certainty.

### 16.3. Collecting sufficient yet non-excessive evidence

Records involving files/credentials may expose sensitive paths, identities, and system details. Restrict log access, retention, and ticket sharing, and scrub raw secrets from reports. Evidence preservation must adhere to organizational policy.

## 17. Initial diagnostic decision tree

```mermaid
flowchart TD
    S["App/Pod reports error"] --> P{"Did Pod run a process?"}
    P -->|"No"| A["API response, Events, kubelet/runtime, admission/image/volume"]
    P -->|"Yes"| T["Record timestamp, PID, node, errno, and operation"]
    T --> X{"API/HTTP error or syscall/FS?"}
    X -->|"Kubernetes API"| K["RBAC, admission, API audit"]
    X -->|"DB/cloud/network"| N["Identity, service audit, DNS, CNI, NetworkPolicy"]
    X -->|"Syscall/FS"| D["Check UID/GID, mounts, capabilities, and kernel audit"]
    D --> C{"Policy event matching time/PID?"}
    C -->|"SECCOMP"| SC["Decode arch/syscall/code; inspect profile"]
    C -->|"AppArmor"| AA["Inspect profile, operation, requested/denied mask"]
    C -->|"SELinux AVC"| SE["Inspect scontext, tcontext, tclass, permissive"]
    C -->|"None seen"| F["DAC/ACL, EROFS, unsupported syscall; check logging gaps"]
    SC --> R["Choose scoped fix and re-verify"]
    AA --> R
    SE --> R
    F --> R
```

This is a check-prioritization flow, not an infallible oracle. One request can hit multiple layers with both primary and secondary failures. When evidence conflicts, retain multiple hypotheses and verify in a controlled environment.

## 18. Case study A — Seccomp blocks a new syscall

**Context:** A new binary enters Pod `image-processor`. Immediately after rollout, the app reports "Operation not permitted" when initializing a filesystem feature. Node audit shows a `type=SECCOMP` event matching the PID.

### 18.1. Illustrative facts

```text
Application:
failed to initialize fs helper: operation not permitted

Audit (abbreviated, synthetic):
type=SECCOMP ... pid=7123 comm="image-processor"
  arch=c000003e syscall=437 code=0x00050001
```

### 18.2. Analysis

- On the x86-64 ABI, syscall 437 is `openat2`.
- `code` illustrates an action returning errno `EPERM`.
- Evidence **supports the hypothesis** that seccomp blocked a syscall used by the new binary.
- Identify the seccomp profile active on the **right container**, whether the app supports fallbacks, and why the syscall is called.
- Neither assume the syscall is dangerous nor assume allowing it is always safe.

### 18.3. Ordered handling steps

1. Verify in staging with matching kernel, runtime, image digest, and seccomp profile.
2. Check whether the binary can use a compatibility mode or suitable version without loosening privileges.
3. If the app truly needs the syscall, review arguments, scope, threat model, and policy; create a **specific** exception via a managed custom profile if platform-supported.
4. Run main functional tests and security regression tests.
5. Keep seccomp guarding other syscalls; never default the entire Pod to `Unconfined`.
6. Deploy via change control, confirming audits stop showing that legitimate denial and no out-of-baseline behavior appears.

**Lesson:** syscall numbers must be decoded by ABI; `EPERM` plus a time/PID-matched `SECCOMP` event is stronger evidence than an app exception alone.

## 19. Case study B — AppArmor blocks write access to a path

**Context:** Pod `report-worker` runs successfully, yet fails when saving reports to `/var/lib/reports/output.json`. Kernel logs show:

```text
apparmor="DENIED" operation="open"
profile="k8s-report-worker"
name="/var/lib/reports/output.json"
requested_mask="w" denied_mask="w"
```

### 19.1. Hypotheses and checks

1. AppArmor is enforcing a profile that denies writes at that path.
2. Confirm the profile applies to the right process/container, is in enforce mode, and matches the timestamp.
3. Confirm business intent: does the report **truly belong** at that path or is the app writing to the wrong path?
4. Check volumes/mounts and DAC/ACL, as multiple blocking layers may coexist.
5. Check whether the path changed due to application or image build updates.

### 19.2. Least-privilege fixes

- Prefer moving writes to the directory/volume designed for report data.
- If policy permits writing to a specific volume, add an exact path/permission rule rather than allowing all `/**`.
- Test read/write with test data and verify no unrelated data is exposed.
- Roll out profiles cleanly, ensuring required nodes receive the matching profile.

**Never conclude** elevating UID to root solves AppArmor: MAC can deny root too.

## 20. Case study C — SELinux AVC due to mismatched volume label

**Context:** A container uses a storage-attached volume carrying an unsuitable label. A process in a container context tries writing to a file under another SELinux type and logs record:

```text
avc: denied { write } ...
scontext=system_u:system_r:container_t:s0:c123,c456
tcontext=system_u:object_r:var_log_t:s0
tclass=file permissive=0
```

### 20.1. Explanation

- `scontext`: process context.
- `tcontext`: file context.
- `tclass=file` and `{ write }` describe the checked action.
- `permissive=0` indicates denial policy was enforced in event context.
- Strong signal to check **SELinux labels and policy**, not just file modes.

### 20.2. Remediation steps

- Verify actual mounts/volumes and label origins.
- Use label/volume settings supported by runtime or CSI.
- If mislabeled during provisioning, fix labels **strictly within the volume scope** via authorized personnel, with backups and checks for co-using Pods.
- If policy needs a new allowance, security owners must evaluate and test a targeted exception.

Never use `setenforce 0` or disable SELinux node-wide as a standard solution. Never mass-relabel shared volumes without understanding MCS/multi-tenancy and sibling apps.

## 21. Case study D — `EROFS` mistaken for seccomp

**Context:** A hardened Pod sets:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

The app tries writing cache to `/app/cache` and reports:

```text
open /app/cache/tmp.bin: read-only file system
```

### 21.1. Diagnosis

- `EROFS` points to a read-only filesystem, not seccomp by default.
- Check `volumeMounts` to see whether `/app/cache` is a writable volume or part of the read-only root filesystem.
- Inspect the app's intended write paths and existing image directories.
- No need to hunt for a `SECCOMP` event once filesystem evidence already explains the failure.

### 21.2. Fixing the right layer

Point the app to `/tmp` or a suitably bounded writable volume, or mount a dedicated volume at `/app/cache` when functionally required. Keep rootfs read-only and non-root if compatible.

```yaml
volumeMounts:
  - name: cache
    mountPath: /app/cache
volumes:
  - name: cache
    emptyDir:
      sizeLimit: 128Mi
```

This is only a manifest excerpt; integrate properly into the Pod and verify UID/GID/volume permissions, resource limits, and data lifecycle. Never use `emptyDir` for data that must survive Pod replacement.

## 22. Case study E — Admission rejects a Pod pre-runtime

**Context:** After enabling `Restricted` Pod Security Admission on a namespace, deployment fails:

```text
Error from server (Forbidden):
pod violates PodSecurity "restricted"
```

### 22.1. What is known

- The Kubernetes API rejected the submitted object.
- No application process is executing for the rejected Pod.
- Do not expect `Seccomp: 2` or AppArmor audit events from a container that never started.

### 22.2. How to handle

Inspect the fields flagged by policy: privileged, privilege escalation, capabilities, seccomp, user IDs, and other restrictions per policy version. Update the manifest to satisfy the baseline and verify the app still works.

Grant exceptions only for reviewed, owned, scoped system workloads; never downgrade an entire namespace to a weaker policy just for one incompatible Pod.

## 23. Case study F — `DENIED` alert yet the application succeeds

**Context:** The system logs an event containing `DENIED`, yet the same application request succeeds.

Several explanations exist:

1. AppArmor/SELinux is in complain/permissive mode in that context, so audits log the action without **blocking like enforce**.
2. One syscall failed, and a library retried an alternate fallback path that succeeded.
3. The event came from **another process/Pod** or request due to mismatched timestamp/PID correlation.
4. A secondary operation was denied without breaking the primary business response.
5. Application logs reported success before an asynchronous background task failed.

### How to verify

- Check exact enforcement mode and event type.
- Match audit serial, PID, process start time, container ID, and timestamp.
- Determine whether the denied syscall/action **belongs to the examined functional flow**.
- Inspect application traces and fallback behavior.
- Check for silently missing written data or hidden errors absent from user-facing responses.

Never report "policy blocked an attack" if the event was merely a permissive-mode log.

## 24. Safe hands-on: reading evidence by layer

> **Scope:** Lab environments or authorized organizational systems. Commands below are primarily **read-only**. Access to audit/kernel logs may be restricted; never request host privileges solely to complete an exercise. Never print secrets, tokens, or customer data.

### 24.1. Part A — Collecting inside Kubernetes

```bash
# Inspect Pod and node; replace namespace/Pod names with real values.
kubectl get pods -n demo-security -o wide

kubectl describe pod report-worker-abc123 -n demo-security

kubectl get events -n demo-security \
  --sort-by=.metadata.creationTimestamp

kubectl logs report-worker-abc123 -n demo-security \
  -c worker --timestamps
```

Record: Pod UID, node, container ID, image digest if present, restart count, events, and app error messages.

### 24.2. Part B — Checking runtime credentials and seccomp

Inside a test container with a shell, if `exec` is permitted:

```bash
id

grep -E '^(Name|Pid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp|Seccomp_filters):' \
  /proc/self/status

cat /proc/self/uid_map
cat /proc/self/gid_map
```

**These are the values of the shell executing the command**; do not assume they match the application PID. To verify the application, inspect the exact `/proc/<pid>/status` inside an authorized namespace.

### 24.3. Part C — Classifying kernel audits

On a test node with audit/journal and authorized operator access:

```bash
sudo ausearch -m SECCOMP -ts recent -i

sudo ausearch -m AVC,USER_AVC,SELINUX_ERR -ts recent -i

sudo journalctl -k --since "15 minutes ago" --no-pager |
  grep -Ei 'seccomp|apparmor|avc:|denied'
```

Not every host has `ausearch`, SELinux/AppArmor, or kernel logs in journald. If unavailable, record **`LOG_UNAVAILABLE`**, assign an owner to provide alternative telemetry, and never turn "missing tools" into "no denials occurred."

### 24.4. Part D — Filling out the evidence table

| Item | Value in lab | Confidence |
|---|---|---|
| Pod UID / container ID | … | Read from cluster / insufficient |
| Node at failure time | … | Verified / unverified |
| App error / errno | … | App log only / has syscall context |
| Syscall/path | … | Identified / hypothesis |
| LSM/seccomp event | … | Present / absent / log unavailable |
| Active profile/policy | … | Manifest / runtime verified |
| UID/GID, CapEff, mapping | … | Exact PID / shell demo |
| Target resource / mount | … | Cross-checked / not yet |
| Most likely cause | … | High / medium / low |
| Next verification step | … | Owner and deadline |

An item counts as **verified** only with supporting evidence, not merely because every cell was filled by guesswork.

## 25. Hardened Pod sample for cross-checking against runtime

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-log-demo
  namespace: demo-security
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      # Illustrative value: replace with a real, verified digest.
      image: registry.example.com/demo/policy-log-app@sha256:<verified-digest>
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
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        sizeLimit: 64Mi
```

This manifest **cannot be deployed verbatim** because namespace/image digest are illustrative and the app must match UID, filesystem, network, and runtime requirements. Never assume a specific AppArmor/SELinux profile is enabled solely because seccomp is specified.

### 25.1. Cross-checking configuration against observations

| Configuration field | Verification target |
|---|---|
| `runAsUser` / `runAsGroup` | `Uid/Gid` of application PID |
| `seccompProfile: RuntimeDefault` | `Seccomp`, runtime profile, and audit/telemetry |
| `allowPrivilegeEscalation: false` | `NoNewPrivs` per Linux/runtime conditions |
| `capabilities.drop: ALL` | Five `Cap*` sets of critical PIDs |
| `readOnlyRootFilesystem: true` | Mount/rootfs paths, `EROFS` on writes outside allowed paths |
| `automountServiceAccountToken: false` | Pod spec/volumes and actual app needs |
| `resources` | Resource/cgroup status, OOM, and runtime metrics |
| Image digest | `imageID`/artifact provenance when present |

When a `DENIED` event occurs, this table maps which settings relate and which data to collect to find the cause, rather than editing all fields at once.

## 26. Least-privilege remediation: which layer to fix?

| Evidenced cause | Preferred fix | What NOT to do |
|---|---|---|
| Seccomp blocks valid syscall | Fix app or custom profile permitting only needed parts; test compatibility | `Unconfined` across workload/namespace without review |
| AppArmor blocks needed write path | Fix write path/volume or scoped profile path/permission rule | Broad `/** rw` allowance |
| SELinux AVC from wrong volume label | Fix label/mount/CSI policy in scope; check multi-tenancy | Disable SELinux or uncontrolled bulk relabeling |
| Missing DAC/ACL | Adjust UID/GID/owner/ACL on dedicated volume | `chmod 777` whole folder |
| Missing genuinely needed capability | Prove need and evaluate minimal capability | `privileged` or `CAP_SYS_ADMIN` shortcut |
| Read-only rootfs | Provide scoped temp/lifecycle-appropriate writable path | Flip entire rootfs writable immediately |
| Admission rejects Pod | Fix manifest to meet baseline, retest | Downgrade entire namespace from `Restricted` |
| K8s API 403 from RBAC | Grant exact Role/Binding by verb/resource/namespace | Grant `cluster-admin` to clear 403 |
| NetworkPolicy blocks valid flow | Scoped allow rule by source/dest/port and verify CNI | Remove all NetworkPolicies |
| `OOMKilled` | Analyze memory usage, bugs, requests/limits, and capacity | Disable seccomp or set unlimited limits |

### 26.1. What evidence should a policy exception carry?

A valid exception record should document:

- Workload, owner, and environment.
- Specific legitimate behavior: syscall, path, access mode, or object.
- Why code edits or lower-privilege architecture cannot solve it now.
- Before/after test results under policy.
- Scope limited strictly to required workloads/nodes.
- Review expiry, removal plan, and detection dashboard.
- Impact on secrets, hosts, registries, and sibling workloads.

**Relaxing policy** must be a justified decision; never bundle it silently into an "incident fix" without change control.

## 27. Connection to build, SBOM, registry, and runtime monitoring

A kernel policy denial occurs **while the workload runs**, yet its origin may begin in **altered artifacts or manifests**.

### 27.1. A typical change chain

```mermaid
flowchart LR
    CODE["Source/SDK update"] --> BUILD["CI build + tests"]
    BUILD --> IMG["New image digest"]
    IMG --> SCAN["SBOM / vulnerability scan / provenance"]
    SCAN --> REG["Registry"]
    REG --> DEP["Deploy with Pod policy"]
    DEP --> RUN["Binary invokes new syscall/path"]
    RUN --> DENY["Seccomp / LSM / mount denies"]
    DENY --> LOG["App error + node audit"]
    LOG --> FIX["Fix app or policy per least privilege"]
```

For example: an updated SDK invokes a syscall absent from an old profile; or a new image moves its cache folder to a path AppArmor forbids writing. Tracking **image digest and rollout timestamps** helps explain why errors appeared right after release.

### 27.2. Do image scanners catch these policy errors?

Not always. Image/SBOM scanning examines software, vulnerabilities, or artifact components inspected by the scanner. Runtime AppArmor/SELinux/seccomp states and node kernels are **different targets**.

An image with zero critical CVEs can still fail under policies due to incompatibility; conversely, a lack of policy blocks does not mean the image has no vulnerabilities.

### 27.3. What should runtime detection extract from denial logs?

A detector can treat unusual events as signals:

- Web workload suddenly attempts administrative syscalls outside baseline.
- Pod needing no host access tries reaching sensitive host files.
- Spike of new AVC denials following a rollout.
- New binary appears and issues syscalls outside policy.
- Denied event surge alongside anomalous process/network activity.

Avoid over-alerting: behavior may stem from compatibility bugs, debugging, or valid new components. `DENIED` events **raise questions for verification**, insufficient alone to declare "under attack."

## 28. Incident analysis when exploitation or container escape is suspected

When audits record a blocked syscall, it may show **a barrier worked**. Yet you must check whether other attempts succeeded.

### 28.1. Indicators requiring escalation

- A container repeatedly probes out-of-purpose sensitive syscalls/files.
- Process tree, executables, or privileges change without a valid release.
- Abnormal accesses to `hostPath`, devices, or runtime sockets.
- Signs of kernel/runtime compromise or unexpected new processes on the node.
- Kubernetes/cloud/DB API audits show credential abuse or out-of-scope calls.
- Co-located workloads on the same node show correlated anomalous telemetry.

### 28.2. Evidence-driven response workflow

1. **Confirm:** Pod UID, node, container, PID, image digest, timestamp, and denial type.
2. **Preserve:** App logs, kernel audit/journal, API/cloud/DB logs, manifests/profiles, change history, runtime telemetry.
3. **Scope:** Determine if it stopped at a denied syscall, reached data access, or shows signs of containment escape.
4. **Contain spread:** Consider isolating workload/network, revoking/rotating credentials, pausing rollouts, or replacing nodes per playbook.
5. **Remediate root cause:** Fix app, scoped profile, UID/volume, admission, kernel/runtime patches, or IAM.
6. **Recover and verify:** Deploy trusted artifacts, verify policy enforcement, replay valid use cases, and monitor post-change.
7. **Post-mortem:** Document timeline, root cause, lessons, and recurrence prevention.

Never automatically conclude "the node is compromised" from a single `SECCOMP` or `AVC denied`; equally, never treat a denial as proof the entire system is safe if host/credential paths remain open.

### 28.3. Why not simply delete the Pod?

Kubernetes can recreate the Pod with the same image and incompatible policy. If credentials leaked or the node shows signs of impact, deleting the Pod neither invalidates abused sessions/identities nor patches the kernel.

## 29. Exercises: identifying the blocking source

Classify each signal before checking the guidance answers.

### Exercise 1: `type=SECCOMP` with `EPERM`

```text
app: operation not permitted
audit: type=SECCOMP ... arch=c000003e syscall=437
       code=0x00050001 pid=7012
```

**Hint:** Evidence supports seccomp returning errno `EPERM` in this synthetic event. Correlate PID/timestamp, decode syscall by ABI, inspect profile and why the app invoked it. Do not enable `Unconfined` as a quick fix.

### Exercise 2: AppArmor denies `open`

```text
apparmor="DENIED" operation="open"
profile="api-profile" name="/app/output.log"
requested_mask="w" denied_mask="w"
```

**Hint:** Check profile and write path. Remediation may be logging to stdout or a suitable volume; if a rule is needed, scope to the exact path and permission.

### Exercise 3: SELinux permissive

```text
avc: denied { read } ... tclass=file permissive=1
```

**Hint:** This is an audit event for behavior policy would deny in enforcing mode, yet permissive allowed it under that condition. Do not report this read as blocked solely from the word `denied`.

### Exercise 4: `EROFS` with no audit event

```text
open /app/cache/item: read-only file system
```

**Hint:** Inspect rootfs/mounts. No AppArmor or seccomp log is required here. Provide a writable area aligned with the app's UID.

### Exercise 5: HTTP 403 from Kubernetes API

```text
User "system:serviceaccount:demo-security:worker"
cannot list resource "secrets" in API group "" in the namespace "demo-security"
```

**Hint:** This is Kubernetes API authorization. Check why the workload calls the API and inspect RBAC. If secrets are unneeded, do not grant permissions just to silence errors; prefer fixing code/token usage.

### Exercise 6: Pod `OOMKilled`

```text
State: Terminated
Reason: OOMKilled
```

**Hint:** Check memory limits/usage and node/cgroup events; do not assume seccomp blocked syscalls from that reason.

### Exercise 7: No `DENIED` logs

App reports `EPERM`, yet the journal contains no `SECCOMP`/AppArmor/AVC records.

**Hint:** Verify node/time, audit logging availability, user namespaces/capabilities, mounts, and app conditions; **absence of evidence is not evidence of absence**.

### Exercise 8: New denial after image upgrade

Manifest `securityContext` is unchanged, yet a new image digest produces `SECCOMP` audits on a previously unseen syscall.

**Hint:** Check binary/SDK diffs; evaluate whether the new syscall is valid, supports fallback, and fits profiles; test in staging and grant minimal rules only if needed.

## 30. Kernel policy denial analysis report template

This template produces output usable across Dev, Platform, and Security. Fill in **actual observed values** rather than copying examples verbatim.

```text
CASE-ID: KP-LOG-007
Environment: staging / production
Cluster / namespace / Pod UID:
Container ID / image digest:
Node at time of occurrence:
Process PID (host/container), executable:
UTC timestamp and observation window:
Application symptom:
Syscall/path/errno or HTTP response:
Log source: app / audit / kernel journal / kubelet / CNI / API
Event excerpt (sensitive data redacted):
Policy type: SECCOMP / AppArmor / SELinux / DAC / OTHER / UNKNOWN
Mode: enforce / complain / permissive / unknown
Policy/config status: from manifest or runtime-verified?
Root-cause hypothesis:
Supporting evidence:
Contradicting evidence / missing data:
Business and data impact:
Least-privilege remediation proposal:
Owner / change scope / expiry:
Post-fix functional test results:
Post-fix security test results:
Conclusion: CONFIRMED / LIKELY / INCONCLUSIVE
```

### 30.1. Example of a high-quality conclusion

> "During `report-worker` startup on node N, audit recorded an enforcing AppArmor event denying write permission to `/var/lib/reports/output.json`; the event matched the app error window and executable. The post-rollout manifest changed the write path while the profile did not permit the new region. Updated the application to write into the authorized report volume without globally loosening the profile. Post-change functional and audit checks showed no denials on valid flows."

This is a **writing example**, not a statement about a real incident. Specific conclusions require evidence from the real environment.

### 30.2. When to conclude `INCONCLUSIVE`

- Unknown which node hosted the old Pod.
- Kernel audits were uncollected or past retention.
- App error lacks errno/syscall context.
- Active profile on the process cannot be determined.
- Multiple hypotheses remain plausible, reproduction failed, or verification permissions are lacking.

**Never guess just to mark every ticket `CONFIRMED`.** Documenting gaps and actions to collect missing evidence improves long-term observability design.

## 31. Triage workflow acceptance checklist

Before closing a "blocked by policy" ticket, verify:

- [ ] Distinguished application bug, kernel syscall, Kubernetes API/admission, network, or target service.
- [ ] Identified cluster, namespace, Pod UID, container ID, image digest, and node at failure time.
- [ ] Recorded UTC timestamps and aligned windows across app/kubelet/kernel/audit logs.
- [ ] For `SECCOMP` events, checked `arch`, `syscall`, and `code`.
- [ ] For AppArmor events, checked `operation`, `profile`, `requested_mask`, and `denied_mask`.
- [ ] For SELinux events, checked `scontext`, `tcontext`, `tclass`, and `permissive`.
- [ ] Did not infer policy non-involvement solely from missing events.
- [ ] Checked UID/GID, capabilities, userns, volumes/mounts, and filesystems where relevant.
- [ ] Ruled out `EROFS`, DAC/ACL, network/RBAC, OOM, and pre-runtime startup failures where applicable.
- [ ] Did not treat `kubectl logs` as the sole source for kernel audit conclusions.
- [ ] Did not demand host root or print secrets to investigate routine errors.
- [ ] Recorded hypotheses, evidence, confidence levels, and owners for missing information.
- [ ] Scoped fixes to functional needs without disabling global security baselines.
- [ ] Ran compatibility and security regression tests after the change.
- [ ] Verified active policy enforcement again on the target image/node/runtime.
- [ ] If suspicious, evaluated credentials, node, and co-located workloads per runbook.

## 32. Key terminology

- **System call (syscall):** Interface programs use to request services from the Linux kernel.
- **`errno`:** Error code describing why a syscall/operation failed to complete.
- **Kernel audit:** Mechanism generating audit events for certain kernel activities and security decisions.
- **`SECCOMP` event:** Audit record concerning syscall handling by a seccomp policy.
- **Seccomp action:** Handling when a syscall matches policy: allow, return error, log, signal, kill, or other supported modes.
- **`arch`/`syscall`:** ABI architecture and syscall number; must be read together to decode accurately.
- **AppArmor profile:** Linux Security Module policy specifying permitted operations for programs/resources.
- **AppArmor enforce/complain:** Modes enforcing or logging policy-violating behavior per profile.
- **SELinux AVC:** Access Vector Cache decision/audit relating to SELinux permission checks.
- **`scontext`/`tcontext`:** Subject and target security contexts in SELinux.
- **`tclass`:** SELinux object class under evaluation.
- **SELinux enforcing/permissive:** Modes rejecting per policy or logging while allowing under corresponding conditions.
- **DAC/ACL:** Permission mechanisms based on owner, group, mode, and access control lists.
- **Linux capability:** Unit of Linux privilege, managed independently of root UID in many cases.
- **`NoNewPrivs`:** Flag restricting acquisition of new privileges across `execve` per kernel rules.
- **Pod Security Admission:** Kubernetes mechanism evaluating Pod configs against policy before creation/update.
- **NetworkPolicy:** Pod network traffic rules enforced where supported by CNI/dataplane.
- **Runtime telemetry:** Process/syscall/file/network data captured from workload execution environments.
- **Correlation:** Matching events across log sources by timestamp, IDs, processes, and business context.
- **Least privilege:** Granting only required rights to exact subjects within verified scope.
- **Defense in depth:** Coordinating multiple control layers so if one layer fails, others reduce risk.

## 33. Summary: find the real cause instead of turning off defenses

A "Permission denied" message is only a **symptom at the application layer**. To handle it properly, DevSecOps engineers must connect it to the **exact operation, exact process, exact node, exact policy, and exact timestamp**.

Remember five principles:

1. **No single log captures every error.** Kernel audits, app logs, kubelet, Kubernetes Events, CNI, and API logs reflect distinct scopes.
2. **An errno alone does not name the culprit.** `EPERM`, `EACCES`, `ENOSYS`, and `EROFS` must be read in context of syscalls, filesystems, capabilities, and policies.
3. **Seccomp/AppArmor/SELinux leave distinct traces.** Read each event type's exact fields; always check enforce/complain/permissive modes and logging gaps.
4. **Remediate under least privilege.** Prefer fixing app behavior, write paths, file permissions, labels, or one exact rule; never enable `privileged` or degrade broadly to `Unconfined`/permissive just to "clear errors."
5. **Re-verify post-fix both functionally and securely.** Apps must work properly, policies must remain active, and results must have reproducible evidence.

**Core message:** Kernel policy log analysis is the skill of connecting **application behavior → kernel decisions → runtime/host configuration → workload impact**. That skill equips DevSecOps teams to make evidence-backed changes, uphold defense in depth, and handle container incidents from build and distribution through Kubernetes operations.
