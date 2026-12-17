# Setuid, Setgid, and Privilege Escalation Paths

> **Context:** This lesson belongs to the **Linux Privileges** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. Along the container security pipeline—from image design and build, vulnerability scanning, SBOM generation, and registry distribution to Pod/Kubernetes operations—learners need to determine **how a process can acquire stronger privileges than those it started with**. Understanding setuid/setgid is foundational for configuring Linux capabilities, secrets, filesystems, admission policies, runtime monitoring, and incident response.

A process running under UID 10001 does not inherently have permission to read files owned by UID 0. However, if it is permitted to execute a program carrying the **set-user-ID** (setuid) bit, that program may run with the **effective UID (EUID)** of the file owner. If the program contains input-handling bugs or invokes untrusted components, it can become an **escalation path**. Setgid operates similarly on the group side. In containers, actual impact also depends on namespaces, Linux capabilities, mount options, and runtime policies.

**Central Message:** Non-root is a risk-reduction layer, yet you must audit **every mechanism capable of expanding privileges**, not solely `USER` or `runAsUser` values.

## 1. Learning Outcomes

Upon completing this lesson, learners will be able to:

1. Explain **real UID/GID**, **effective UID/GID**, and **saved set-user/group IDs**, and how these values change when executing setuid/setgid files.
2. Recognize modes `4755`, `2755`, `2770`, and `1777`; distinguish a **setgid executable** from a **setgid directory**.
3. Analyze conditions preventing setuid/setgid from taking expected effect: `no_new_privs`, `nosuid` mounts, tracing, and namespace mechanics.
4. Identify real escalation paths in containers: flawed setuid helpers, excess file capabilities, broad mount/host socket rights, privileged runtime configs, credentials, and RBAC.
5. Inventory specially privileged executables, propose Docker/Kubernetes defenses, and interpret evidence in an investigative scenario.

## 2. Privilege Model: Who Launches It and Who Is Allowed to Act?

### 2.1. Real, Effective, and Saved IDs

Linux maintains multiple identities per process. To understand setuid/setgid, distinguish:

| Attribute | Abbreviation | General Role |
|---|---|---|
| Real user ID | RUID | Identity of the user/principal who started the process; used in checking certain process management actions |
| Effective user ID | EUID | Identity typically governing resource access checks and privileged operations |
| Saved set-user-ID | SUID (saved ID) | Allows a process to switch back and forth among saved identity values per kernel rules, depending on context |
| Real/effective/saved group IDs | RGID/EGID/SGID | Corresponding values on the group side |
| Supplementary groups | — | Additional groups evaluated during group permission checks |
| Filesystem UID/GID | FSUID/FSGID | IDs used in filesystem checks; normally track effective IDs, though modifiable via dedicated APIs |

**Avoid confusion:** The abbreviation `SUID` sometimes refers to the **set-user-ID bit on a file**, and other times to the **saved user ID** of a process. The two concepts are related yet distinct. When discussing them, state clearly whether you mean **the executable bit** or **the process credential**.

Example before running a special executable:

~~~text
RUID = 10001    EUID = 10001    Saved UID = 10001
RGID = 10001    EGID = 10001    Saved GID = 10001
~~~

Suppose an executable **owned by UID 0** carries the setuid bit. If kernel conditions allow setuid to take effect when the UID 10001 process executes that file, the IDs may become:

~~~text
RUID = 10001    EUID = 0    Saved UID = 0
RGID = 10001    EGID = 10001    Saved GID = 10001
~~~

Thanks to EUID 0, the program can perform actions an ordinary UID 10001 process cannot, **within the namespace and rights allowed by the kernel/runtime**. This is why setuid programs require rigorous security design and testing.

### 2.2. Why Not Look Only at `whoami` Output?

`whoami` normally displays the name matching the **effective UID**. It does not show full real/saved IDs, supplementary groups, capabilities, or namespace mapping. During investigation, combine:

~~~bash
id
cat /proc/self/status
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

In `/proc/<pid>/status`, `Uid:` and `Gid:` typically list **real, effective, saved, and filesystem IDs** in order; `Groups:` lists supplementary groups, `NoNewPrivs:` shows no-new-privileges state, and `Cap*` fields describe capabilities. `self` reflects **only the process executing the inspection command**; for programs switching identities during execution, inspect the right PID and timestamp.

### 2.3. Linux Credentials Are Not Kubernetes Permissions

A process with UID 0 **inside a container** does not inherently hold administrative privileges over the Kubernetes API. API permissions depend on credentials/service accounts and RBAC assigned to the workload. Conversely, a UID 10001 process can still call APIs with very broad powers if granted a token with strong RBAC. Therefore, threat-model both **Linux privileges** and **service identity privileges**.

## 3. Setuid and Setgid on Executables

### 3.1. The Setuid Bit: Switching Effective UID on `execve`

When an eligible executable is launched via `execve`, the kernel can adopt the **executable's owner UID** as the new process's effective UID if the setuid bit is set.

~~~text
Before exec:
  Process: RUID=10001, EUID=10001

Executable:
  /usr/local/bin/approved-helper
  Owner: UID=0, GID=0
  Mode: 4755   (-rwsr-xr-x)

After exec (if setuid takes effect):
  Process: RUID=10001, EUID=0
~~~

This **does not mean** the program can perform arbitrary administrative actions unchecked; permissions still depend on capabilities, namespaces, seccomp, LSM, mounts, and application logic. Yet it is a high-risk zone because helpers are typically designed to access resources ordinary users cannot.

Some systems include setuid programs for legitimate functions such as updating account information. **Having setuid is not automatically a vulnerability**; risk arises when the program, configuration, or privilege scope is inappropriate.

### 3.2. The Setgid Bit: Switching Effective GID on `execve`

The setgid bit on an **executable** can switch the **effective GID** to the file owner's GID. This helps in workflows requiring group-level access, yet can expose sensitive group-owned data for reading/writing if the program has flaws.

~~~text
Executable:
  /usr/local/bin/group-helper
  Owner: UID=0, GID=20001
  Mode: 2755   (-rwxr-sr-x)

Launching process:
  RUID=10001, RGID=10001

Inside helper (when setgid takes effect):
  RUID=10001, EUID=10001
  RGID=10001, EGID=20001
~~~

A file can carry both setuid and setgid. Then both EUID and EGID may change during the same `execve`, subject to applicable conditions.

### 3.3. Mode Comparison Table

| Octal Mode | Typical Display | Meaning |
|---|---|---|
| `0755` | `-rwxr-xr-x` | Normal executable, no setuid/setgid |
| `4755` | `-rwsr-xr-x` | Setuid + owner execute |
| `2755` | `-rwxr-sr-x` | Setgid + group execute |
| `6755` | `-rwsr-sr-x` | Both setuid and setgid |
| `4754` | `-rwsr-xr--` | Setuid; others lack execute, runnable only by authorized identities |
| `4644` | `-rwSr--r--` | Setuid yet **owner lacks execute**; uppercase `S` indicates missing execute bit |

Lowercase `s` replaces `x` in the **owner** (setuid) or **group** (setgid) triad. Uppercase `S` indicates the special bit is set while **execute in that triad is disabled**; from this appearance alone, you cannot assume everyone can execute the file.

**Do not infer from mode that privileges always escalate:** `4755` is a **file attribute**. Effective runtime behavior still depends on `no_new_privs`, `nosuid`, tracing, user namespaces, filesystems, and other protections.

### 3.4. Setuid Scripts Differ from Binary Executables

On Linux, setuid/setgid bits on **interpreter scripts** (e.g., scripts starting with `#!`) are generally **not applied directly by the kernel the way they are for binary executables**. Do not rely on `chmod u+s script.sh` to build a privilege-granting mechanism. A privileged binary wrapper executing a script carries a different risk model, typically requiring strict controls over the script, interpreter, arguments, and environment.

## 4. Setgid Directories: A Different Mechanism from Setgid Executables

The setgid bit on a **directory** does not change a process's GID when entering the directory. Instead, it primarily controls the **group ownership of newly created child files/subdirectories** where supported by the filesystem.

Example:

~~~text
drwxrws--- 2 app shared ... /var/lib/team-data
            ^^^
Owner UID 10001; group GID 20001; mode 2770
~~~

If a process belonging to group 20001 creates a file in this directory, the new file generally inherits group `20001` instead of the process's primary GID. However, the setgid bit **does not automatically grant write access** to the new file: final permissions still depend on the mode requested by the app, `umask`, and default ACLs.

### Clarifying Example

Suppose directory `/shared` has mode `2770`, group 20001; processes P1/P2 both belong to group 20001:

| Umask When P1 Creates Normal File | Typical File Mode | Can P2 Write? |
|---|---|---|
| `0002` | `0664` | Yes, if file group is 20001 and other checks allow |
| `0022` | `0644` | No, group only has read permission |
| `0077` | `0600` | No, group has no permissions |

**Keep separate:** Setgid executables change **effective GID upon execution**; setgid directories affect the **group owner of new entries**. Conflating the two leads to misconfigurations and inaccurate risk assessments.

### Sticky Bit Is Not Setgid

The `/tmp` directory typically has mode `1777`, with `t` in the others execute position. The sticky bit restricts who can delete or rename entries in a shared directory based on ownership and special privileges. It **does not** alter a process's UID/GID, ensure data privacy, or replace data isolation between workloads.

## 5. When Do Setuid/Setgid Not Elevate Privileges?

Linux includes mechanisms preventing setuid/setgid or file capabilities from taking expected effect. Understanding these conditions is crucial when hardening containers.

### 5.1. `no_new_privs` — Blocking New Privileges Across `execve`

`no_new_privs` is a process attribute. When set, `execve` cannot grant **new privileges** to the process via setuid, setgid, or file capabilities. This attribute is inherited across fork/exec and cannot be cleared by the process once enabled.

Conceptual example:

~~~text
Before exec:
  RUID/EUID = 10001/10001
  NoNewPrivs = 1

Executable:
  owner UID 0; mode 4755

After exec:
  Cannot obtain EUID 0 solely via the setuid bit on this file.
~~~

Note: `no_new_privs` **does not drop privileges the process already holds**. If a workload already holds powerful capabilities or access to sensitive secrets/networks, enabling `no_new_privs` alone does not remove those rights.

In Docker, the corresponding setting is `--security-opt no-new-privileges`; in Kubernetes, `allowPrivilegeEscalation: false` sets the requirement against privilege gain for standard Linux containers via `no_new_privs`. Configurations with `privileged: true` or `CAP_SYS_ADMIN` carry exceptions regarding the effective value of `allowPrivilegeEscalation`; do not assume declaring `false` suffices when simultaneously requesting those special rights.

### 5.2. `nosuid` Mounts

A filesystem mounted with the `nosuid` flag normally prevents executables on that mount from using setuid/setgid and file capabilities to gain privileges in the usual manner. In containers, consider `nosuid` for data mounts **needing no privileged executables**, such as shared volumes written by applications.

Do not treat `nosuid` as the sole security boundary. It **does not disable** rights already granted directly to a process, nor fix misconfigured hostPaths, Docker sockets, or service accounts.

### 5.3. Tracing and Other Kernel Conditions

The `execve(2)` manual describes conditions where the kernel ignores setuid/setgid transitions, such as processes being ptraced under relevant conditions, `no_new_privs`, or `nosuid` mounts. Detailed behavior depends on kernel, filesystem, and security modules. Never treat observations from one Linux machine as an absolute assumption across all container runtimes.

### 5.4. User Namespaces and Rootless Runtimes

With user namespaces, UID 0 inside a container may map to an **unprivileged UID on the host**. When a setuid executable transitions EUID to 0 **inside that namespace**, it does not automatically make the process host root.

Even so, impact can still be significant: the process can gain stronger powers **within the container's scope**, read files restricted to container root, or interact with mounts/services permitted to that namespace. If the container holds sensitive mounts or broad privileges, host risk changes. Inspect `uid_map`/`gid_map`, runtime mode, mounts, and effective capabilities.

## 6. Linux Capabilities: Privilege Gain Paths Independent of Setuid

### 6.1. Why Does Linux Have Capabilities?

The traditional root model concentrated extensive powers in UID 0. Linux capabilities split certain rights into smaller parts, such as `CAP_NET_BIND_SERVICE` to bind privileged ports or `CAP_DAC_OVERRIDE` to bypass certain file access checks.

A non-root program can still perform sensitive operations if the **appropriate capability** sits in its effective set. Hence **"non-zero UID" does not mean "zero privileges."**

Commonly observed capability sets include:

| Set | Common Name | Practical Meaning |
|---|---|---|
| Permitted | `CapPrm` | Capabilities the process is permitted to activate per kernel rules |
| Effective | `CapEff` | Capabilities currently active for use in permission checks |
| Inheritable | `CapInh` | Participates in inheritance calculations across exec |
| Bounding | `CapBnd` | Limits capabilities acquirable across exec under standard conditions |
| Ambient | `CapAmb` | Allows certain capabilities to survive exec of unprivileged executables per kernel rules |

`no_new_privs`, file capabilities, setuid/setgid, user namespaces, and capability sets interact with each other. Any accurate analysis must rely on the **process's actual credentials** and the active kernel/runtime.

### 6.2. Capabilities Notable in Threat Models

| Capability | Related Ability | Illustrative Risk |
|---|---|---|
| `CAP_DAC_OVERRIDE` | Bypass specific DAC permission checks | Read/write files disallowed by normal modes |
| `CAP_DAC_READ_SEARCH` | Bypass specific filesystem read/lookup checks | Access data along otherwise blocked paths |
| `CAP_SETUID` / `CAP_SETGID` | Perform UID/GID switches per kernel rules | Switch identity to access other resources |
| `CAP_SYS_ADMIN` | Broad kernel/namespace/mount admin operations | Very broad scope, generally unsuitable for app workloads |
| `CAP_SYS_PTRACE` | Certain process tracing/control operations | Read process data, interfere with workloads when conditions permit |
| `CAP_NET_ADMIN` | Configure certain network properties in namespace | Alter network rules and traffic behavior |
| `CAP_NET_BIND_SERVICE` | Bind privileged ports when needed | Narrower than admin caps, yet still requires justification |

These are **example abilities**, not complete specifications of every condition and scope for each capability. Check `capabilities(7)`, kernel, and relevant namespaces for exact behavior.

### 6.3. File Capabilities

Instead of setting the setuid-root bit on an executable, systems can attach a restricted capability set to a file using the `security.capability` extended attribute. This can narrow privilege scope **if chosen capabilities are genuinely minimal**, yet file capabilities still require inventorying and can become escalation paths if over-granted.

Read-only check in environments with tooling:

~~~bash
getcap -r /usr /opt 2>/dev/null
~~~

This command inspects only specified directory trees. `getcap` may be absent in images, and some filesystems do not support or expose expected xattrs. Redirecting `2>/dev/null` hides read errors; in real audit reports, **record and address scan errors** rather than treating empty output as proof that zero file capabilities exist.

**Choose the best alternative:** If an app can listen on port 8080 and be exposed via Service/ingress, `CAP_NET_BIND_SERVICE` is usually unneeded just to bind port 80. If a specific capability remains necessary, scope it to the exact process and assess risk rather than granting `CAP_SYS_ADMIN` or `privileged`.

## 7. Escalation Paths in Containers: Categorized by Origin

An escalation path is a sequence of actions giving a principal access/operational capabilities **broader than intended**. Not every escalation path relies on a kernel bug; many result from overly permissive configurations.

~~~mermaid
flowchart TD
    A["Controlled app process / malicious input"] --> B{"Which privilege-expansion point exists?"}
    B --> C["Flawed setuid / setgid helper"]
    B --> D["Over-broad file or runtime capabilities"]
    B --> E["Sensitive mounts / volumes / host socket"]
    B --> F["Over-privileged Credentials / ServiceAccount"]
    B --> G["Kernel / runtime / namespace bug"]
    C --> H["Higher Linux privileges within allowed scope"]
    D --> H
    E --> I["Impact other resources / possibly host"]
    F --> J["API or cloud permissions beyond app scope"]
    G --> I
    H --> K["Expanded blast radius: files, secrets, processes, network"]
    I --> K
    J --> K
~~~

### 7.1. Flawed Setuid/Setgid Helpers

Legitimate example: a helper authorized only to edit one specific config file on a user's behalf. If the helper fails to validate inputs, paths, permissions, or environment, it can perform operations **outside its intended scope** under stronger EUID/EGID than the caller.

Design flaws to review:

- Performing file operations on user-controlled paths without guarding against symlinks/race conditions.
- Invoking external commands or libraries without fixing sources/arguments or sanitizing the environment.
- Creating temporary files in shared directories with broad permissions or missing ownership checks.
- Parsing untrusted input or executing code/data under privileged identities.
- Failing to drop privileges for non-privileged work, or leaking open descriptors to sensitive resources.
- Allowing an untrusted UID/GID to modify config files, plugins, or privileged binaries.

**Defensive takeaway:** Privileged programs must be small, expose a strict API, do minimal work, and validate untrusted data. The mere existence of a privileged helper is a **point to evaluate**, not proof an exploit definitely exists.

### 7.2. Writable Executables and Writable Configurations

If a setuid/setgid or file-capability executable sits in a location modifiable by untrusted users, program integrity is broken. Likewise, configurations or scripts read by a privileged helper become dangerous inputs if write access is uncontrolled.

During audits, inspect the **entire path**, including the executable, symlinks, ancestor directories, config files, and loaded dependencies. A root-owned `4755` mode is worth checking; if the file can be modified by an attacker or any path directory is broadly writable, risk rises steeply.

### 7.3. Execution Environment and Unintended Dependencies

Environment variables, `PATH`, plugin search paths, library loading mechanisms, and config files can influence how a program locates and runs dependencies. For setuid/setgid programs, runtimes and the dynamic linker apply **secure-execution** protections stripping dangerous environment variables, yet **not every path, config, or helper logic flaw is automatically prevented**.

In code review, prioritize:

1. Avoiding shell invocations from privileged programs when unnecessary.
2. Pinning executables and config files at trusted paths with strict ownership and write protections.
3. Never trusting user-controlled paths, filenames, or inputs; design file ops safely against symlinks and race conditions.
4. Dropping privileges before processing untrusted data or performing unprivileged work.

### 7.4. Host Mounts and Container Runtime Sockets

A container may be configured with a mounted **Docker/containerd socket**, sensitive `hostPath`, or permission to alter host resources via administrative APIs. In those cases, a compromised process can impact beyond the image filesystem **without needing setuid**.

In particular, unrestricted access to the Docker daemon socket typically equals controlling the daemon, and on hosts running a high-privilege daemon this can lead to severe host impact. Treat infrastructure admin sockets and APIs as **special credentials/privileges** and keep them out of ordinary app workloads.

### 7.5. Kernel/Runtime Escapes

Under certain conditions, kernel, runtime, filesystem, or namespace vulnerabilities can allow container isolation boundaries to be bypassed. This is a **different risk family** from designed setuid usage. You cannot claim the kernel/runtime is completely safe just because a container runs non-root or drops capabilities; maintain patching, minimize kernel surface, use seccomp/LSM, manage nodes, and monitor contextually.

### 7.6. RBAC, Secrets, and Cloud Identity

A process in a Pod can read mounted service account tokens, mounted secrets, or assigned cloud workload credentials. If the token holds broad admin permissions, malicious code running under an unprivileged UID can still invoke APIs to impact numerous resources.

| Privilege Source | What to Inspect | Limiting Impact |
|---|---|---|
| Kubernetes Service Account | `automountServiceAccountToken`, RBAC `Role/ClusterRoleBinding`, token audience/expiry | Do not mount tokens if unused; grant least privilege |
| Secrets in container | Who can read files/env, lifecycle and logs | Mount only needed secrets, isolate identities, rotate |
| Cloud workload identity | Role permissions, API scope, assume-role conditions | Bind workloads to dedicated roles, limit resources/actions |
| Runtime socket/hostPath | Mounted or not, filesystem/socket permissions, host integrity | Remove mount or isolate specialized runners |

**Distinction:** This is **access-scope escalation at the application/infrastructure layer**, without necessarily changing the process's EUID/GID.

## 8. Identifying Built-In Privileges Inside an Image

CVE scanning and SBOM generation help identify vulnerable components, yet **do not automatically guarantee complete inventorying of all setuid/setgid executables or file capabilities**. Combine image filesystem inspection, artifact provenance, and runtime policies.

### 8.1. Read-Only Inspection of Setuid/Setgid Files

On a Linux system with GNU `find`, inside an audit environment you are authorized to access:

~~~bash
# List executable files with setuid (bit 04000), staying within current filesystem
find /usr /bin /sbin /opt -xdev -type f -perm /4000 -print

# List executable files with setgid (bit 02000)
find /usr /bin /sbin /opt -xdev -type f -perm /2000 -print

# Inspect owner, group, numeric and symbolic mode
stat -c '%A %a %u:%g %n' /usr/bin/passwd
~~~

**Interpretation:** `find -perm /4000` checks whether the setuid bit **is set**; `/usr/bin/passwd` is only an example on some distributions, not guaranteed in every image. `-xdev` limits traversal to one filesystem and may miss other mounts. `/bin` or `/sbin` may be symlinks or absent. These commands are only valid when **scope and read errors are fully recorded**.

On images lacking shells or `find` (such as distroless), use layer/image inspection tools or an independent organization-approved analysis environment. Never add shells and tools to production images just to scan them.

### 8.2. Checking Executability, Not Just the `s` Character

For discovered files, verify:

~~~bash
ls -l /path/to/file
stat -c '%a %u:%g %n' /path/to/file
namei -l /path/to/file
~~~

From there, determine:

- Who owns the file? Can an untrusted user write to it?
- Is the execute bit appropriate and can the intended process traverse ancestor directories?
- Do `nosuid`, `noexec`, `ro` mounts or namespace mappings affect it?
- Is the helper on the real execution path and actually invoked by the app?
- Does the binary have file capabilities or receive runtime capabilities?
- Does integrity/provenance evidence match an approved build?

**Do not blindly delete setuid binaries just because `find` reported a file.** Some system utilities genuinely need special privileges to work. Identify legitimate functions, test the app, and narrow/remove them when alternatives exist.

### 8.3. Checking Process Credentials and Capabilities

In a lab container with suitable tools:

~~~bash
id
grep -E '^(Uid|Gid|Groups|NoNewPrivs|CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

`Cap*` values appear as hex bitmasks; map them against the corresponding kernel/software capability table to interpret. Tools like `capsh --print` can be more convenient if installed. When a program runs across multiple worker processes, inspect the **exact PID** exposed to risk.

## 9. Image and Runtime Design to Minimize Escalation Paths

### 9.1. Dockerfile Principles

A privilege-reduced Dockerfile for a hypothetical HTTP application:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /opt/orders
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=0:0 app.py ./
RUN chmod 0644 /opt/orders/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "/opt/orders/app.py"]
~~~

This design keeps code **readable yet unwritable by the application UID**, while running the process non-root. It is not yet complete for production: pin the base image by verified digest, lock dependencies, scan SBOM/CVEs, protect the registry, and manage writable paths. Some base images or dependencies ship pre-installed setuid helpers; `USER 10001` **does not delete** those special files from the image.

### 9.2. Docker Runtime Limiting Privilege Escalation

Example running in a **lab** after building `orders:lab` from an app supporting a read-only root filesystem:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,nodev,size=64m \
  -p 8080:8080 \
  orders:lab
~~~

Meaning:

- `--user` sets UID/GID; does not change file/volume owners.
- `--cap-drop=ALL` removes runtime-granted capabilities within controlled sets; not equivalent to every sandbox restriction.
- `--security-opt=no-new-privileges` instructs the kernel not to grant new privileges across exec via that mechanism.
- `--read-only` makes the container root filesystem read-only; if the app must write, grant dedicated writable mounts only at exact paths.
- `--tmpfs /tmp:...nosuid,noexec,nodev` illustrates reducing risk on temporary data; some apps execute files in `/tmp` and must be tested to avoid functional breakage.

Never use `--privileged` to cure "Permission denied"; depending on runtime, it can grant broad privileges and device access, weakening multiple isolation layers.

### 9.3. Never Assume One Flag Is Enough

Even when a container drops all capabilities and enables no-new-privileges, it can still:

- Read secrets its UID/GID is permitted to access.
- Write to volumes where permissions are granted.
- Connect to the Internet if network policies allow.
- Call Kubernetes/cloud APIs with over-privileged credentials.
- Execute malicious code within existing rights and cause business impact.

Reducing risk **requires multiple layers**, not just a UID setting.

## 10. Kubernetes: securityContext, Admission, and Pod Security Standards

### 10.1. Sample Pod

Example Linux Pod configuration assuming an image selected by approved digest:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: lab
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
      image: registry.example.org/team/orders-api@sha256:<digest-duoc-duyet>
      ports:
        - containerPort: 8080
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: scratch
          mountPath: /tmp
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
~~~

This is an example illustrating **security context**, not a claim that a single policy protects every workload. Replace the digest placeholder, verify the image runs under UID/GID 10001 with a read-only filesystem, and provide appropriate volumes if the app needs additional writes. `emptyDir` is writable and **does not automatically carry `nosuid`/`noexec` mount flags solely from the securityContext above**; check mount mechanics if tighter bounds are required.

| Field | Role Against Escalation Paths |
|---|---|
| `runAsNonRoot: true` | Requires process not to run with UID 0; does not change file owners |
| `runAsUser/runAsGroup` | Specifies process UID/GID; does not revoke RBAC, secrets, or capabilities |
| `allowPrivilegeEscalation: false` | On normal Linux, requests `no_new_privs` to block gaining privileges via exec; has privileged exceptions |
| `privileged: false` | Avoids broad privileged mode; capabilities and mounts still need control |
| `capabilities.drop: ["ALL"]` | Drops default Linux capabilities; add back only justified ones |
| `seccompProfile: RuntimeDefault` | Applies runtime's default syscall profile where supported; not a replacement for DAC/RBAC |
| `readOnlyRootFilesystem: true` | Restricts modifying image filesystem; does not make writable volume mounts read-only |
| `automountServiceAccountToken: false` | Avoids injecting API tokens into Pods that do not call the Kubernetes API |

### 10.2. `allowPrivilegeEscalation` and Exception Cases

Kubernetes documents `allowPrivilegeEscalation` as corresponding to the `no_new_privs` bit on Linux. Under current Linux semantics, this value is **always true** when a container runs privileged or holds `CAP_SYS_ADMIN`. Thus a manifest simultaneously requesting `allowPrivilegeEscalation: false` and granting those special privileges fails standard defensive expectations; remove the privilege need or isolate a dedicated workload with clear boundaries.

This field applies to Linux containers; on Windows containers, semantics and policies differ. Choose OS-appropriate rules.

### 10.3. Pod Security Standards and Admission

The **Restricted** level of Kubernetes Pod Security Standards mandates a set of privilege-reduction controls, including rules around `allowPrivilegeEscalation`, seccomp, Linux capabilities, and container privilege (per applicable OS/version). However:

- Labeling a namespace `pod-security.kubernetes.io/enforce: restricted` works only when Pod Security Admission is active and policy/version are properly configured.
- This policy **does not scan the logic of setuid executables** inside the image or replace image provenance.
- Admission can combine rules on registries/digests/signatures, hostPath, service accounts, and other criteria depending on the system.
- Verify on the **admitted and actually running Pod**, not just raw YAML prior to Helm/Kustomize or mutating webhooks.

### 10.4. Read-Only Inspection Pattern

In an authorized lab cluster:

~~~bash
kubectl get pod orders-api -n lab -o yaml
kubectl describe pod orders-api -n lab
kubectl get namespace lab -o yaml
~~~

Inspect security context, admission events, namespace labels, image digest, and volume mounts. Knowing `NoNewPrivs` and effective capabilities of the **process** requires appropriate telemetry/proc status; the Pod spec alone is not complete proof of kernel-enforced privileges.

## 11. Threat Modeling Scenario: Non-Root Yet Escalation Paths Remain

Suppose an image-processing app runs as UID 10001. The image contains a root-owned helper with mode `4755`. The app accepts files from untrusted users and invokes the helper for a bounded operation.

### 11.1. Questions to Ask Before Concluding

1. **Assets:** Which resources can the helper read/write? What sensitive data/secrets share the filesystem or volumes?
2. **Entry points:** Which user-controlled inputs reach the helper? Are there file paths, configs, temp files, or external commands?
3. **Elevated rights:** Which EUID/GID does the helper receive? Are `NoNewPrivs: 1`, `nosuid` mounts, capabilities, and user namespace mappings present?
4. **Abuse potential:** Has the helper undergone code review/audit, integrity checks, input-handling tests, and confinement?
5. **Blast radius:** If the helper executes an unapproved action, what further rights open up: files, volumes, secrets, network, cloud/Kubernetes APIs?
6. **Detection:** Do logs and monitoring capture unusual helper invocations, sensitive file reads, or process tree anomalies?

### 11.2. Threat Statement Table

| Threat ID | Precondition | Conceptual Scenario | Choke Point | Signals to Collect |
|---|---|---|---|---|
| LP-01 | Setuid helper executable from app | Untrusted input causes helper to act outside legitimate function | Remove helper if unneeded, review/input validation, `no_new_privs` | Helper invocation rate, anomalous syscalls/file access |
| LP-02 | Binary/helper in writable path | Untrusted entity replaces helper run with strong privileges | Immutable image, read-only root-owned path, integrity scanning | Image diff, hash/provenance, inode changes |
| LP-03 | Container granted `CAP_SYS_ADMIN` or privileged | Linux rights exceed app needs | Admission policy, drop capabilities, isolate special workloads | Pod spec, policy change audits, CapEff |
| LP-04 | Sensitive host socket/hostPath mounted | Compromised app leverages infra rights via mount/API | Keep out of normal apps, segregate runners | Host audit, socket access, deployment diff |
| LP-05 | Over-privileged service account with token present | Code in Pod calls APIs beyond business need | Minimal RBAC, token audience/expiry, disable automount | Kubernetes audit, token access, RBAC inventory |

**Interpretation:** The mere presence of a setuid helper does not prove exploitation has occurred. Threat modeling must separate **preconditions**, **feasibility**, **evidence**, and **impact**. Priority rises if the helper processes Internet input, can write to sensitive assets, or runs inside an over-privileged Pod.

## 12. Safe Practice: Auditing and Configuring Controls

The labs below emphasize **reading, comparing, and predicting behavior** using images or practice clusters you are authorized to manage. Never modify setuid on system executables, never grant setuid-root to custom binaries on shared machines, and never attempt privilege escalation on real hosts/clusters.

### Lab A — Distinguishing Setuid, Setgid, and Setgid Directory

Given hypothetical metadata:

~~~text
-rwsr-xr-x 1 root  root    ... /usr/local/bin/helper-a
-rwxr-sr-x 1 root  shared  ... /usr/local/bin/helper-b
drwxrws--- 2 app   shared  ... /var/lib/team
drwxrwxrwt 6 root  root    ... /tmp
-rwSr--r-- 1 root  root    ... /var/lib/config/flagged-file
~~~

Answer:

1. Which entries have the setuid bit? Which have setgid? Which have the sticky bit?
2. For UID 10001 running `helper-a`, under what conditions can EUID become 0?
3. Which group can `helper-b` set EGID to? Do group file permissions automatically become `rwx`?
4. What does the uppercase `S` on the last file mean? Can you conclude the file is executable by itself?
5. Why does `/var/lib/team` having setgid not mean a process entering the directory switches its EGID?

**Suggested answers:** `helper-a` is setuid; `helper-b` is a setgid executable; `/var/lib/team` is a setgid directory; `/tmp` is sticky; `flagged-file` has setuid yet the owner lacks execute permission. Executing setuid can switch EUID to owner when `execve` honors that bit and is not blocked by `no_new_privs`/`nosuid`/other conditions. Setgid executables change EGID; final access still follows filesystem mode/ACL/capabilities. Setgid directories primarily govern the group owner of newly created entries and do not change process credentials upon entering the directory.

### Lab B — Read-Only Inventory Inside an Approved Image

Run on a **lab image containing a shell and `find`**, without mounting sensitive host paths:

~~~bash
docker run --rm --entrypoint sh orders:lab -c \
  'id; grep -E "^(Uid|Gid|NoNewPrivs|CapEff|CapBnd):" /proc/self/status'

docker run --rm --entrypoint sh orders:lab -c \
  'find /usr /bin /sbin /opt -xdev -type f -perm /6000 -print 2>/dev/null'
~~~

Meaning of `-perm /6000` in GNU `find`: matches if **either** bit—setuid (`04000`) or setgid (`02000`)—is set. This **differs** from `-perm -6000`, which requires **both** bits simultaneously. Note that the command suppresses stderr for brevity; real audits must capture errors to identify unscanned areas. If an image lacks `find` or paths, use standalone image scanning tools and document coverage.

Build a results table covering: path, owner UID/GID, mode, whether executable, legitimate purpose of the binary, whether actually used by the app, and privilege-reduction recommendation. Never declare a vulnerability merely because `find` returns output.

### Lab C — Predicting the Effect of no-new-privileges

Given three hypothetical cases, without creating setuid executables:

| Case | Helper File | State at Exec | Expected Conclusion |
|---|---|---|---|
| A | Owner 0, mode `4755` | `NoNewPrivs=0`; no other blocking factors | EUID **can** transition to 0 |
| B | Owner 0, mode `4755` | `NoNewPrivs=1` | Does not gain EUID 0 **via setuid** |
| C | Owner 0, mode `4755` | Executable resides on `nosuid` mount | Does not gain privilege **via setuid bit on that mount** |

**Follow-up question:** If a process already held `CAP_DAC_OVERRIDE` before exec, does `NoNewPrivs=1` automatically remove that capability? **Answer:** No; `no-new-privileges` blocks gaining additional privileges across exec, not dropping existing capabilities.

### Lab D — Reviewing Pod Policy Layer by Layer

Suppose a Deployment contains:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: true
  capabilities:
    add:
      - SYS_ADMIN
~~~

This snippet is **for review only**, not for cluster application. Identify:

1. Why is `runAsNonRoot` insufficient to ensure least privilege?
2. Which fields must be removed/changed to prevent privilege escalation in a normal workload?
3. If the app claims "needs `SYS_ADMIN` to mount a volume," what design should be revisited at the storage/orchestration layer?
4. Which admission policies and runtime signals verify the change?

**Hint:** Remove `CAP_SYS_ADMIN` unless proven mandatory; set `allowPrivilegeEscalation: false`, drop ALL capabilities, and grant back only vetted minimal capabilities. Volume mounting/provisioning should be handled by Kubernetes/runtime/storage via supported mechanisms; apps rarely need direct mount administration rights. Test Pod Security Standards, deploy in staging, and observe functionality.

## 13. Investigation and Response When Escalation Indicators Appear

If telemetry records an unexpected setuid executable running, or a process shows an unexpected EUID/capability:

1. **Verify the indicator:** capture timestamp, image digest, container ID, PID/process tree, UID/GID, capabilities, command/path, file owner/mode, mount flags, and applied policies. Some privilege transitions are legitimate OS behavior; compare against baselines.
2. **Scope:** identify other Pods/namespaces/nodes sharing the image digest or binary, active/past processes, and reachable secrets/volumes/host sockets.
3. **Preserve evidence:** archive logs, audits, actual manifests, SBOM/image provenance, and filesystem evidence per playbooks. Avoid mass-changing file modes before collecting needed artifacts.
4. **Contain ongoing impact:** depending on risk and ops policy, restrict egress, scale down or isolate Pods, revoke suspected credentials, and pause rollouts of related images.
5. **Eradicate root cause:** remove unnecessary helpers from images; if required, patch, fix logic, file/volume permissions, mounts, and `no_new_privs`/capability settings. Rebuild a clean image with a new digest and verify before deploy.
6. **Verify post-change:** re-check EUID/GID, `NoNewPrivs`, `CapEff`/`CapBnd`, `securityContext`, test business behavior, and verify unauthorized access is **denied as designed**.
7. **Post-incident review:** update threat models and alerts; if secret/API reads are suspected, assess exposure scope and rotate per evidence.

**Invalid conclusions:** "The container is non-root so escalation is impossible" is false; "found a setuid file so it was exploited" is also false. Conclusions must rest on runtime preconditions, effective rights, and behavioral evidence chains.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`chmod u+s` always makes any file run as root." | Only when executed under kernel conditions honoring setuid; EUID becomes the **owner UID**, not necessarily 0. |
| "Setgid directories change the GID of anyone entering them." | Setgid directories govern the group owner of new entries; setgid executables change EGID on exec. |
| "Uppercase `S` means dangerous active executable privileges." | `S` shows the special bit is set while corresponding execute is missing; examine full mode and exec conditions. |
| "Setting `USER 10001` removes setuid programs from the image." | `USER` changes the default identity; it does not delete setuid binaries or file capabilities. |
| "`no_new_privs` clears all prior privileges." | It blocks acquiring new privileges via exec mechanisms; it does not drop existing EUID, capabilities, RBAC, or secrets. |
| "Dropping ALL capabilities blocks all malicious actions." | Workloads can still use granted file, volume, secret, network, and API permissions. |
| "UID 0 in a user namespace is always host root." | UIDs may map to unprivileged host users; inspect namespaces, mounts, and runtime. |
| "Container root is enough to manipulate the entire host." | Depends on isolation, capabilities, host mounts, and runtime; risk spikes when paired with sensitive mounts/privileges. |
| "Just enable privileged so helpers work right." | Privileged dramatically expands privilege scope; fix functional needs and grant minimal rights. |
| "Green SBOM and CVE scan mean no escalation paths exist." | File modes, runtime configs, capabilities, and credentials represent distinct evaluation layers. |
| "`allowPrivilegeEscalation: false` means completely safe." | Images, mounts, credentials, RBAC, network, and privilege exceptions still need review. |
| "No setuid helpers means no escalation paths." | Paths can still go through file capabilities, runtime sockets, kernel, RBAC, or secrets. |

## 15. Hardening and Audit Checklist

- [ ] Run workloads with unprivileged UID/GID where appropriate; verify identity of the **actual process**.
- [ ] Inventory setuid/setgid executables, file capabilities, and legitimate purposes; record scope/scan errors.
- [ ] Remove or replace unneeded helpers; protect ownership/write access on helpers, configs, and parent directories.
- [ ] Consider `no_new_privs`/`allowPrivilegeEscalation: false`; verify effective values and exceptions.
- [ ] Drop unneeded capabilities; especially avoid `CAP_SYS_ADMIN`/`privileged` in normal workloads.
- [ ] Consider `nosuid`, `noexec`, `nodev` on appropriate mounts; test functionality on real runtime/storage.
- [ ] Never mount host sockets, hostPath, or sensitive devices into apps without vetted justification.
- [ ] Verify read-only root filesystem and minimal mode/owner on dedicated writable data paths.
- [ ] Do not auto-mount service account tokens for apps not needing them; scope RBAC/cloud identities and secrets.
- [ ] Enforce admission policies (e.g., Pod Security Standards Restricted where suitable); check rendered manifests and running Pods.
- [ ] Pin images by digest, verify provenance/signatures, and rescan images/bases/dependencies across release lifecycles.
- [ ] Monitor process executions, credential changes, file access, syscalls/mounts, and anomalous network/API activity per telemetry scope.
- [ ] Maintain playbooks to isolate Pods, revoke credentials, and re-release clean images; preserve evidence before bulk edits.

## 16. Summary

**Setuid/setgid create a channel switching effective UID/GID when eligible executables run.** Setgid on directories serves to manage group ownership of newly created files; keep the two mechanisms distinct. Conditions such as `no_new_privs` and `nosuid` block privilege escalation across exec, yet do not remove rights already granted to the process. Escalation paths inside containers can also run through Linux capabilities, mounts/host sockets, kernel/runtime bugs, and Kubernetes/cloud identities.

For the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson yields a core operational rule: **control initial identity, privilege-expanding mechanisms, and post-exploitation blast radius together**. Protect across image build, scanning/SBOM, registry, admission, and runtime; combine non-root, reduced capabilities, `allowPrivilegeEscalation: false`, minimal filesystem permissions, scoped secrets/RBAC, and monitoring to lower both incident likelihood and impact.

## References

1. [Linux man-pages — execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): setuid/setgid transitions on execution, non-applicable conditions, and saved IDs.
2. [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved UID/GID, FSUID/FSGID, and supplementary groups.
3. [Linux man-pages — inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html): setuid/setgid/sticky bits and file modes.
4. [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): capabilities and privilege sets across exec.
5. [Linux man-pages — PR_SET_NO_NEW_PRIVS](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html): semantics and inheritance of `no_new_privs`.
6. [Docker Engine — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/): `--cap-drop`, `--security-opt`, and runtime limits.
7. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `allowPrivilegeEscalation`, capabilities, and seccomp.
8. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): privileged and Restricted controls.
9. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): defense-in-depth container security practices.

> **Environment Note:** Examples target Linux/container runtimes. Actual behavior is affected by kernel, user namespaces, rootless mode, mounts, LSM, Kubernetes version, and storage configuration. When studying or auditing, always document the environment and verify evidence before drawing conclusions about privileges.
