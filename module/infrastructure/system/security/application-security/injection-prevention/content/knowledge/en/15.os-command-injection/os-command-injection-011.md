# Process Privilege Reduction: Reducing Process Privileges to Limit OS Command Injection Impact

An application may need to invoke OS programs to generate thumbnails, process documents, compress files, scan content, or run a controlled utility. If untrusted data is concatenated into a shell command or interpreted as arguments controlling the program, an attacker can influence the actions the child process performs.

**Process privilege reduction** (privilege minimization, least privilege) is the principle of granting a process **only the minimum privileges required to complete a task**, within necessary resource and time bounds. For **OS command injection**, this is an **impact-mitigation** layer: if an injection flaw still occurs, the affected process should not automatically be able to read all secrets, write over source code, access administrative databases, modify host configuration, or control other services.

**Crucial point:** running a process with low privileges **does not make input safe**. Primary prevention remains **avoiding calling a shell when unnecessary**, using library APIs, fixing executables, passing **argument arrays**, validating inputs, and allowlisting permitted operations. Privilege reduction adds OS, filesystem, network, credential, and resource boundaries when bugs occur in the application or invoked program.

This lesson belongs to the **OS command injection** chapter of the injection prevention module. Its techniques connect to SQL/NoSQL, LDAP, XPath, template, XSS, and prompt injection defenses through the principle of keeping untrusted data out of execution syntax. However, tuning process privileges is a control layer specific to the OS, container, and runtime infrastructure.

## 1. Learning Objectives

After this lesson, you can:

- Explain why the privileges of the **parent process**, **child process**, service accounts, and inherited credentials determine the severity of OS command injection.
- Distinguish **preventing injection** from **limiting consequences when injection or child-program exploitation occurs**.
- Design processes running under a **non-administrative service account**, read-only filesystems, and restricted working directories.
- Understand the roles of Linux UID/GID, supplementary groups, capabilities, **no_new_privs**, seccomp, SELinux/AppArmor, namespaces, and cgroups.
- Use **systemd** or **Kubernetes SecurityContext** to apply common privilege reductions, understanding their limits and environmental preconditions.
- Recognize risks from environment variables, inherited file descriptors, working directories, PATH, setuid helpers, Docker sockets, network egress, and secret mounts.
- Write shell-free external-program invocations and enforce limits on output, execution time, CPU, and memory.
- Build a test matrix proving a process **cannot perform prohibited actions** even when fed abnormal input.

## 2. What Is Process Privilege?

In an operating system, a process does not run in a vacuum. It has a security context comprising identity, resource access rights, and restrictions enforced by the kernel, service manager, or runtime.

Examples:

| Privilege Component | Enforcing OS or Runtime | Risk When Overly Broad |
| --- | --- | --- |
| **UID/GID and supplementary groups** | Linux/Unix discretionary access control | Reading or modifying files unneeded by the service |
| **Linux capabilities** | Kernel special-privilege groupings | Performing operations beyond normal user rights |
| **Filesystem permissions/ACLs** | Ownership, modes, ACLs, mount policies | Overwriting app code, reading keys, editing configs |
| **Environment and secrets** | Environment variables, secret files, key stores | Accessing tokens, passwords, credentials |
| **Network access** | Firewalls, network namespaces, policies, sockets | Reaching metadata services or internal systems |
| **IPC and file descriptors** | Open/inherited sockets, pipes, handles | Abusing existing connections or resources |
| **Syscalls** | Seccomp, LSMs, and kernel policies | Invoking unnecessary kernel features |
| **Process hierarchy** | Service managers, cgroups, job objects | Spawning uncontrolled children or exhausting resources |
| **Application credentials** | Database roles, OAuth scopes, cloud IAM | Accessing data beyond business scope |
| **Container runtime** | User namespaces, mounts, capability sets | Escaping intended scope or accessing host |

A service running as non-root yet holding an **admin-level cloud token**, access to the **Docker socket**, or database credentials able to drop all tables still has a huge blast radius. **Least privilege must evaluate all effective rights a process can actually exercise**, not merely the username shown by **id**.

### 2.1. Parent and Child Processes

On Linux/Unix, when a service spawns a child process, the child typically inherits or receives part of its security context—such as UID/GID, supplementary groups, environment variables, current working directory, and file descriptors—depending on the process-creation API and inheritance flags. Additional security restrictions also follow specific inheritance rules.

Example:

~~~text
Web/API service (broad privileges, holds secrets)
  |
  +-- Spawns image conversion utility
        |
        +-- If misdirected, the utility can use
            whatever privileges and resources it received
~~~

If the service uses an identity authorized to read secret directories or has network reachability to admin systems, an unexpectedly controlled child program can exploit those rights unless they were deliberately separated and reduced.

**Never assume a child automatically has fewer privileges than its parent.** If distinct privileges are needed, deliberately design process creation, service identities, mounts, environments, and policies.

## 3. Boundary Between Preventing Injection and Limiting Consequences

~~~mermaid
flowchart TD
  A["Untrusted input<br/>HTTP, file, queue, partner"] --> B["Schema, type, enum,<br/>length/count limits"]
  B --> C["Select allowlisted operation<br/>fixed executable/arguments"]
  C --> D["Invoke shell-free API<br/>argument array"]
  D --> E["Least-privilege process<br/>UID, filesystem, network"]
  E --> F["Sandbox and resource budget<br/>LSM, seccomp, cgroups"]
  F --> G["Monitoring, error handling,<br/>side-effect limits"]
  X["Residual bugs:<br/>option injection, parser bug"] -.-> E
~~~

There are three independent control groups:

1. **Prevent data from becoming syntax:** avoid shells, do not concatenate command strings, map input to published choices, check options and paths.
2. **Reduce execution privileges:** process lacks rights to read/write/connect outside its task.
3. **Bound resources and detect:** timeouts, CPU/memory/process limits, auditing, logging, monitoring.

Without layer 1, attackers can still run operations within the process's privilege scope. Without layer 2, a minor flaw in layer 1 becomes a severe incident. Without layer 3, a low-privilege process can still cause DoS or generate massive data.

### 3.1. Distinguishing Security Questions

| Question | Category | Example |
| --- | --- | --- |
| Can input inject shell command separators? | Injection prevention | Avoid **sh -c** with concatenated strings |
| Can input become CLI options? | Argument/option injection | Disallow flags outside allowlist |
| Does the program need to write to **/etc**? | Least privilege | Read-only root filesystem or DAC denial |
| Does the program need Internet access? | Network restriction | Block egress when unnecessary |
| Does the child need database admin tokens? | Credential minimization | Never pass secrets/credentials to child |
| How long may the child run at most? | Resource control | Timeouts + process-group limits |
| If bugs still occur, can they be detected? | Observability | Structured logs and alerts |

**Privilege reduction limits consequences; it does not certify that input was handled safely.**

## 4. Design Principles: Least Privilege, Least Time, Least Resources

A proper workflow should:

- Select **exactly one tool** or a small server-decided set of tools.
- Grant the tool **read access only to the exact input needed** and **write access only to the designated output**.
- Never share unneeded **credentials, sockets, file descriptors, or directories** with the child.
- If no network is needed, **permit no network connectivity**.
- If root, setuid, Linux capabilities, or host namespaces are unneeded, **do not grant them**.
- Bound execution time, memory, CPU, child process counts, output size, and scratch space.
- Clean up temporary data upon completion; store logs containing no secrets.
- When operations fail, **fail closed**: never retry with a stronger identity or drop the sandbox.

Example **thumbnail generation service**:

~~~text
Input:
  Uploaded file stored in server-managed staging area

Required privileges:
  Read that exact staging file
  Write to /work/output/...
  Execute admin-deployed image-processing binary

Unneeded privileges:
  Root or sudo
  Read other services' private keys
  Write /etc, /usr/bin, /opt/application
  Access Docker socket
  Access admin databases
  Use host network
  Install packages itself
~~~

This policy is independent of file types and user-supplied parameters. If a parser vulnerability in the image-processing tool is exploited, the privilege layer still constrains the compromised process.

## 5. Linux: UID, GID, and Supplementary Groups

### 5.1. Do Not Run Services as Root Unless Necessary

On Unix/Linux, process identity involves **real/effective/saved UID**, GID, and supplementary groups. Filesystem access usually relies on effective credentials and ACLs/modes; the kernel also evaluates mechanisms such as capabilities, namespaces, and security modules.

Running a service with UID 0 in the host's standard user namespace can grant vast privileges. A **dedicated service account** restricts access to files owned by other users/services.

Example dedicated account setup:

~~~text
service identity: image-worker
primary group: image-worker
supplementary groups: minimal needed only

Readable:
  /srv/image-input/...
Writable:
  /var/lib/image-worker/output/...

Unreadable:
  /etc/ssh/...
  /srv/payments/secrets/...
Unwritable:
  /opt/image-worker/bin/...
  /usr/local/bin/...
~~~

The paths and user above are illustrative examples, not a ready-made configuration.

**Never add service accounts to privileged groups** like **sudo**, **wheel**, container-runtime management groups, or secret-reading groups just "to make it work." Specifically, on many systems, access to the container-management socket can equate to a path toward very high host privileges.

### 5.2. Separate Read and Write Permissions

A child process usually only needs to read input data and create output. Better design:

- Input files reside in a dedicated staging area with only necessary read permissions.
- Output goes into a separate directory with write permissions limited to that location.
- Code and executables are deployed by administrative accounts, unmodifiable by the service account.
- Temporary files live in dedicated quota-enforced areas, avoiding shared directories vulnerable to symlink manipulation.
- Directory traversal, symlinks/hardlinks, and file-open races must be prevented via proper file/path APIs.

**Restricting file modes alone does not stop all path-based attacks.** A filename starting with **-** can be treated by a program as an option; a symbolic link can redirect operations elsewhere if policies and file-open methods permit it.

### 5.3. Drop Privileges Before Processing Untrusted Data

If a launcher requires elevated rights to set up namespaces, mounts, or switch identities, privileged steps must finish **before** the process touches untrusted data. Afterward, drop privileges in the proper order for the OS API.

Never apply a single **setuid()** recipe blindly across platforms. On Linux/Unix, verify:

- Are supplementary groups cleared before dropping GID/UID?
- Do saved IDs still allow regaining privileges?
- Are capabilities retained or re-acquired after switching UID?
- Are any **setuid executables**, file capabilities, or privileged helpers still reachable?
- Are already-opened privileged file descriptors/sockets still usable?
- Do previously spawned threads or children share unexpected privileges/resources?

A less error-prone approach is **having the service manager launch directly under a low-privilege identity**, or creating a dedicated worker/sandbox with an explicit policy, instead of manually dropping privileges across multiple branches in application code.

## 6. Linux Capabilities and no_new_privs

### 6.1. Capabilities Are Not a Single Flag

Linux splits many privileged operations into **capabilities**, such as permission groups covering networking, filesystems, identity changes, or system administration. A process can hold **permitted**, **effective**, **inheritable**, **bounding**, and **ambient** sets under Linux semantics.

Therefore, checking only **UID != 0** is insufficient. A non-root process holding strong capabilities or able to invoke a privileged helper can still execute unintended actions.

**Defense principles:**

1. Identify the exact capabilities needed for the operation.
2. Drop all unnecessary ones from bounding/ambient/effective sets via appropriate service manager/runtime mechanisms.
3. Pass no extra capabilities to children.
4. Inspect the actual runtime state, not just the intended configuration.

Avoid arbitrarily granting capabilities such as **CAP_SYS_ADMIN**, **CAP_DAC_OVERRIDE**, or **CAP_NET_ADMIN** merely to silence a permission error. They can vastly expand process privileges.

### 6.2. no_new_privs Blocks Certain Privilege-Escalation Paths via exec

On Linux, **no_new_privs** is a process attribute settable before **exec**. When enabled, `exec` cannot grant new privileges via mechanisms like set-user-ID/set-group-ID bits or file capabilities under kernel semantics.

This is useful when a process runs external tools that must never exploit special executables to escalate privileges.

**Limitations to understand:**

- `no_new_privs` **does not remove privileges the process already holds**.
- It does not replace unprivileged UID/GID, dropping capabilities, ACLs, namespaces, or seccomp.
- It does not block dangerous actions already within existing privileges.
- Support and enforcement depend on kernel, container runtime, or service manager.

In systemd, **NoNewPrivileges=yes** configures this attribute for a service. In Kubernetes, **allowPrivilegeEscalation: false** generally maps to `no_new_privs` for Linux containers, subject to runtime/policy constraints and exceptions; verify actual runtime outcomes.

### 6.3. LSMs and seccomp Have Distinct Roles

**seccomp** restricts syscalls a process may invoke; this filter reduces access to unneeded kernel functions. It is not a CLI argument filter and does not decide which tenant's data a user may view.

**SELinux** and **AppArmor** are Linux Security Modules capable of enforcing access policies beyond standard filesystem permissions. Policies can restrict paths, behaviors, or resource labels a process may access.

| Tool | Primary Control | Does Not Replace |
| --- | --- | --- |
| UID/GID/DAC | User/group permissions on resources | Input validation and syscall policy |
| Capabilities | Special Linux privileges | File ACLs and data authorization |
| no_new_privs | Restricts gaining new privileges via exec | Dropping existing privileges |
| seccomp | Allowed syscall set | Tenant/role authorization |
| SELinux/AppArmor | Policy-based mandatory access control | Command schemas/allowlists |
| Namespaces | Isolated views of processes, mounts, network... | Permissions on resources mounted into namespace |
| cgroups | CPU, memory, process counts, and resources | Syntax injection prevention |

**Defense-in-depth:** these mechanisms complement one another; they are not mutually exclusive alternatives.

## 7. systemd: Launching Workers with Restricted Privileges

On Linux with systemd, service unit hardening options can be applied consistently right from startup. Illustrative service unit for an image-processing worker:

~~~ini
[Unit]
Description=Image processing worker

[Service]
Type=simple
User=image-worker
Group=image-worker
ExecStart=/usr/bin/node /opt/image-worker/worker.js

# Prevent gaining new privileges when execing helpers.
NoNewPrivileges=yes

# Grant no special capabilities.
CapabilityBoundingSet=
AmbientCapabilities=

# Allow only systemd-managed temporary data areas.
StateDirectory=image-worker
RuntimeDirectory=image-worker
UMask=0077

# Restrict filesystem visible/writable to the process.
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes

# Worker resource limits.
MemoryMax=256M
TasksMax=64
CPUQuota=50%

# Additional settings to test per workload:
RestrictSUIDSGID=yes
LockPersonality=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes

[Install]
WantedBy=multi-user.target
~~~

**Assumptions:** the **image-worker** user/group already exists with only required permissions; **/opt/image-worker/worker.js** and binaries are deployed by a trusted account with no write access for the service. **StateDirectory** and **RuntimeDirectory** are managed by systemd for the service within configured limits. This is an illustrative unit, not a ready-to-run configuration on every distribution.

### 7.1. Reading Each Configuration Group

**User/Group:** Switches the service to a low-privilege identity. If the service spawns subprocesses, children typically inherit the corresponding low-privilege identity.

**CapabilityBoundingSet/AmbientCapabilities:** Grants no unneeded kernel capabilities. Empty lists are used in the example because image processing needs no special capabilities.

**NoNewPrivileges:** Reduces the risk of a setuid/file-capability helper granting new privileges after exec.

**ProtectSystem=strict:** Places most of the service's filesystem in read-only mode via systemd mount namespaces/policies, except explicitly writable areas. Effective rights still depend on systemd version, mounts, and namespace support.

**StateDirectory/RuntimeDirectory:** Provisions dedicated data areas for the service. Using these directives is cleaner than granting broad write permissions on **/var** or **/tmp**.

**PrivateTmp/PrivateDevices/ProtectHome:** Shrinks resources visible or modifiable by the service. They do not block every file or network access path by themselves.

**Resource controls:** `MemoryMax`, `TasksMax`, `CPUQuota` cap resources via cgroups/systemd, preventing a worker from consuming excessive resources. They are not syscall filters and do not guarantee every hung application scenario resolves instantaneously.

### 7.2. When Is Further Configuration Needed?

If the worker **needs no network connectivity**, apply dedicated network restrictions such as firewalls/namespaces or appropriate systemd directives. Never enable restrictions blindly if the service needs to reach queues, remote storage, or DNS.

If the worker must read staged files from a specific directory, grant **exact read access** to the service identity and mount namespace. If it must write outputs outside `StateDirectory`, designate a **dedicated writable directory** rather than relaxing permissions across the whole filesystem.

Syscall filtering, address-family restrictions, or LSM profiles can be added after testing on the exact workload. An overly strict profile breaks legitimate tools; an overly broad profile adds little value.

**Never automatically disable the sandbox when a tool fails.** Permission errors signal a need to review path/resource architecture, not an excuse to switch the service to root or re-run with **sudo**.

## 8. Kubernetes and Containers: Non-Root Is Not a Complete Sandbox

A containerized workload is still an OS process with OS privileges. Containers are not absolute security boundaries; effective privileges depend on user namespaces, container runtimes, mounts, host access, capabilities, and resources attached to the container.

Illustrative minimal Pod configuration:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-worker-example
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.invalid/image-worker:example
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "64Mi"
~~~

**Example only:** the image uses an illustrative placeholder name; build a real image and ensure UID 10001 has write permission to **/work** via volume ownership/permissions. Never assume a Pod with **emptyDir** lets any UID write immediately. You may need to configure **fsGroup**, image ownership, controlled init steps, or storage-policy volume provisioning. Avoid solving it by running workloads as root long-term.

### 8.1. Meaning of the Options

| Setting | Meaning | Limitation |
| --- | --- | --- |
| **runAsNonRoot: true** | Requires container not to run as root UID | Does not replace other permission checks |
| **runAsUser/runAsGroup** | Chooses Unix identity | Can still read secrets if mounts/ACLs allow |
| **allowPrivilegeEscalation: false** | Restricts gaining new privileges via exec in Linux model | Does not remove current privileges |
| **capabilities.drop: ALL** | Drops runtime-granted container capabilities | Does not replace seccomp/LSMs |
| **readOnlyRootFilesystem: true** | Container root filesystem is read-only | Writable volumes can still be dangerous |
| **seccompProfile: RuntimeDefault** | Uses runtime's default seccomp profile | Cannot assume all dangerous syscalls are blocked |
| **automountServiceAccountToken: false** | Avoids auto-mounting Kubernetes service account token | Does not block every route to Kubernetes API |
| **emptyDir + sizeLimit** | Size-capped scratch space | Does not protect if other volumes remain broadly writable |

**Especially important:** Never mount sensitive `hostPath` volumes, Docker/container runtime sockets, kubelet credentials, or overly privileged service account tokens into workers unnecessarily. A container running as UID 10001 with **/var/run/docker.sock** or cluster-admin tokens still wields broad blast radius.

### 8.2. NetworkPolicy and Cloud IAM

If a worker needs no network, design **NetworkPolicy** or infrastructure egress controls allowing only necessary connections. NetworkPolicy enforcement depends on the CNI/plugin and cluster configuration; omitting a policy may leave all egress open.

Audit cloud IAM/service identity permissions separately from container UID permissions. A non-root workload can still invoke cloud APIs using Pod-attached credentials. Use minimal service identities, never granting admin roles merely to access a single input/output bucket.

### 8.3. Rootless and User Namespaces

**Running a non-root process inside a container** is not synonymous with **rootless container runtimes** or **user namespaces isolating container UIDs from host UIDs**. These are separate layers:

- **runAsUser:** Identity inside the container environment.
- **User namespace:** Mapping UID/GID between container and host.
- **Rootless runtime:** Runtime/container operated without requiring host root for corresponding operations.
- **Privileged container:** Privileged configuration severely weakens many protective barriers.

Inspect the actual runtime, cluster security policies, and mounts before assessing isolation strength. If workloads process highly untrusted files, consider stronger sandboxing per threat model, such as microVMs or isolated single-purpose workers.

## 9. Windows: Service Accounts and Restricted Execution

On Windows, process privilege reduction relies on **access tokens**, user/group SIDs, privileges, integrity levels, access control lists (ACLs), service identities, Job Objects, firewalls, and system sandboxing mechanisms.

### 9.1. Do Not Run Input-Processing Programs as Administrator

A Windows Service running as **LocalSystem** or an admin account can hold vast privileges on the host. If the service launches utilities on uploaded data, broad privileges magnify impact if the utility has command injection or parser vulnerabilities.

Appropriate design:

- Run services/workers under a **dedicated low-privilege service account**.
- Grant ACLs only on genuinely required input/output directories.
- Prevent the service account from writing to executables, scripts, security configs, or secrets.
- Grant no administrative, process-debug, or system-level privileges unnecessarily.
- Use Windows Firewall and network restrictions to bound connections.
- Consider **restricted tokens**, integrity levels, AppContainer, or other isolation mechanisms where supported by the app and runtime.
- Use **Job Objects** to manage process groups and resource limits where appropriate.

Never confuse **UAC prompts** with a sandbox policy for non-interactive services. UAC is not a substitute for least-privilege identity and ACL design.

### 9.2. Windows Command Lines Also Have Syntax Traps

On Windows, process creation typically passes a command line to the executable; each program can parse arguments by its own rules. Even when a language API accepts an argument array, use libraries that construct/quote command lines appropriately for the executable and never turn user data into **cmd.exe /c** or **PowerShell -Command**.

**.cmd** and **.bat** files involve shell command parsing and must not be treated as equivalent to safe native binaries when handling untrusted data. If PowerShell or batch scripts must be used, treat them as command languages with their own grammar and avoid direct input interpolation.

Some privileges also pass via inherited handles or impersonation tokens. Inspect inheritance, access tokens, and resources the worker can actually reach, not just the account name.

## 10. Invoking External Programs: Avoid the Shell Before Reducing Privileges

Unsafe Node.js example:

~~~javascript
import { exec } from "node:child_process";

// UNSAFE: command string contains request-derived value.
const command = "image-helper --input " + req.body.path;
exec(command);
~~~

**exec()** normally executes via a shell. If input is interpreted as shell syntax, it can alter command structure. That happens **before** file-permission checks come into play. A low-privilege service limits blast radius, yet does not fix the root cause.

### 10.1. Prefer Dedicated Library APIs

If an in-process image library handles the task without spawning an external process, evaluate using that library with appropriate sandboxing/bounds. Avoiding OS processes shrinks shell-parsing and child-management surface.

In-process libraries are not always safer for parsing untrusted files; native libraries can still have vulnerabilities. When parser risk is high, **dedicated sandboxed workers** remain valuable even when the work uses a library.

### 10.2. Use execFile or spawn with Structured Arguments

Thumbnail creation example, assuming:

- **image-helper** is a controlled internal program with an explicitly designed argument protocol.
- **trustedInputPath/trustedOutputPath** are server-generated in authorized directories, never taken straight from user-supplied filenames.
- Mode is mapped from an enum and width is range-bounded.
- Worker already runs under a low-privilege identity enforced by the service manager/container.

~~~typescript
import { execFile } from "node:child_process";
import { z } from "zod";

const requestSchema = z.object({
  mode: z.enum(["thumbnail", "resize"]),
  width: z.number().int().min(32).max(2048)
}).strict();

function convertImage(
  requestBody: unknown,
  trustedInputPath: string,
  trustedOutputPath: string
): Promise<void> {
  const input = requestSchema.parse(requestBody);

  const executable = "/usr/local/bin/image-helper";
  const args = [
    "--mode", input.mode,
    "--width", String(input.width),
    "--input", trustedInputPath,
    "--output", trustedOutputPath
  ];

  return new Promise((resolve, reject) => {
    execFile(
      executable,
      args,
      {
        shell: false,
        cwd: "/var/empty",
        env: { PATH: "/usr/bin:/bin", LANG: "C" },
        timeout: 10000,
        maxBuffer: 64 * 1024
      },
      (error) => {
        if (error) return reject(error);
        resolve();
      }
    );
  });
}
~~~

This is illustrative code; **image-helper** and **/var/empty** must exist in the deployed environment. If the worker needs a working directory to read files or write temp files, configuration must match granted permissions/resources.

**Points to note:**

- **Executable path** is fixed, never client-chosen; use absolute paths instead of relying on PATH.
- **Argument array** is structured. Never concatenate input into shell strings.
- **Mode/width** pass through schemas; clients cannot supply free-form option lists.
- **Environment** is built minimally, never passing raw **process.env** with unneeded credentials.
- **cwd** is a trusted directory, unwritable by untrusted actors.
- **timeout/maxBuffer** reduce time/output risks; they are not a full sandbox.
- **Identity and filesystem/network policies** must be configured separately at the service manager/container layer.

**Remaining issues:** Even with **shell: false**, the child program can treat an argument as an option, execute files, open networks, or parse dangerous inputs. An argument array does not change **image-helper**'s semantics. Inspect executable protocols and effective privileges.

### 10.3. Option Injection and Argument Injection

Suppose a program accepts filenames starting with **-**. Some CLIs treat that as a flag. Some CLIs support **--** to end option lists, yet this rule does not hold for all tools or argument positions.

If input can reach an option-sensitive position, you must:

1. Identify all options the program supports.
2. Prevent clients from creating arbitrary flags.
3. Use server-generated filenames/paths in controlled formats.
4. Use **--** or dedicated APIs only when genuinely supported by the program.
5. Test behavior with special filenames on the exact deployed executable version.

Never assume **shell: false** solves option injection, path traversal, or file-parser bugs.

### 10.4. Output and Child Process Limits

**execFile** buffers stdout/stderr in memory; **maxBuffer** caps buffered volume. When output can be large, use **spawn** and stream output with explicit byte caps instead of holding unbounded data in RAM.

A **timeout** may signal only the direct child, leaving spawned children/grandchildren running. To govern the whole job group's lifecycle, use cgroups/systemd scopes, container lifecycles, Windows Job Objects, or appropriate supervisors.

Check exit codes, controlled stderr, and side effects. Never return raw stdout/stderr that may contain internal paths or secrets to clients.

## 11. Environment, Inherited Descriptors, and Secret Exposure

An injection flaw does not have to run new commands to cause harm. If a data-processing tool runs in an overly trusted environment, it can abuse what is already present.

### 11.1. Environment Variables

Environment variables may hold:

- Database URLs with passwords;
- API keys, access tokens, cloud credentials;
- Proxy settings;
- PATH, HOME, temp directories, or plugin configs;
- Variables affecting dynamic loaders/runtimes.

Do not pass the web service's raw environment to input-processing tools when unneeded. Build an **environment variable allowlist** at every spawn site, excluding variables that enable code loading, path overrides, or secret exposure.

**A minimal environment must still suffice for the executable to run**; for instance, some libraries need locale, HOME, or a temp directory. Test on the actual image/runtime.

### 11.2. File Descriptors and Sockets

Child processes can inherit file descriptors or handles opened by the parent if inheritance flags allow it. For example, an open database socket, secret file, or pipe authorized to send commands to another service can remain usable even when filesystem permissions are restricted.

You should:

- Limit descriptors/handles passed to children.
- Set close-on-exec flags or appropriate handle-inheritance restrictions.
- Never pass credentials, privileged Unix sockets, or control pipes into workers.
- Design IPC with authentication and authorization, never trusting "same machine" as safe.

**Access already held via an open handle persists even if opening new files is blocked.** That is why privileges and resources must be separated **before** handing untrusted data to a process.

### 11.3. Docker Socket and Cloud Metadata

If a child can reach the Docker/container runtime socket with control rights, it can create containers or manipulate the host depending on config. A non-root UID **does not** neutralize that privilege.

If networking allows reaching metadata services or workload-attached tokens, untrusted data can be abused to trigger requests to sensitive services. Pair **network egress policies** and **least-privilege IAM** with Unix privilege reduction.

## 12. Filesystem: Read-Only, Workdir, Symlinks, and Executable Writability

### 12.1. Never Let Workers Modify Programs They Run

If a process can write to:

~~~text
/opt/image-worker/worker.js
/usr/local/bin/image-helper
/opt/image-worker/plugins/...
~~~

an incident can alter code or plugins loaded on subsequent runs. In that scenario, "current process is non-root" fails to protect the application long-term.

Separate **deployment ownership** from **runtime identity**:

- Artifacts and execution configs belong to trusted deployment accounts; workers have no write access.
- Workers write only to controlled output/scratch directories.
- If a runtime needs caches, place them in quota-enforced data areas rather than making code directories writable.

### 12.2. Symlinks, Path Traversal, and TOCTOU

A filename checked via concatenation/normalization can still resolve to an unintended file if symlinks are allowed or a race occurs between **path validation** and **opening the file**.

For input/output files:

- Fix base directories.
- Use random filenames or internal IDs; never turn raw user filenames into paths.
- Check identity read/write rights at file-open time.
- Consider safe file-opening APIs restricting symlinks, directory traversal, and races where supported by the OS/environment.
- Never run workers able to write to secret directories just to "avoid permission denied errors."

### 12.3. Writable Volumes Remain Dangerous Surfaces

A container with a read-only root filesystem yet mounting a volume containing application code or secrets with write permissions can still have critical data altered. Inspect actual mount configs and ownership/ACLs, not just a single **readOnlyRootFilesystem** flag.

When applications save outputs, isolate outputs in quota-enforced areas and validate data before importing back into main systems. Outputs from workers processing untrusted input must still be treated as needing verification.

## 13. When Privilege Reduction Alone Is Insufficient

### 13.1. Low-Privilege Process That Can Still Read Key Secrets

A non-root account may still have read access to private keys, config files with tokens, or secret mounts. If input controls an operation able to read/write files, leakage risk remains high.

Inspect **effective access**, not solely process identity.

### 13.2. Low-Privilege Process with Broad Network Access

A tool unable to write to the host may still exfiltrate data externally or call internal systems. When networking is unnecessary, block egress; when required, restrict destinations/services and credential scopes.

### 13.3. Low-Privilege Process with Unbounded Resources

Infinite loops, malformed archives, buggy parsers, or rapid spawning can exhaust CPU, memory, file descriptors, and disk. Enforce cgroups/Job Objects, timeouts, max output, disk quotas, rate limits, and supervisors.

### 13.4. Non-Root Container Process with Overly Privileged Runtime

A non-root Pod with **privileged: true**, sensitive `hostPath` mounts, host namespaces, or broad capabilities can undo most benefits of low-privilege identity. Review the entire security context, volumes, service accounts, networking, and cluster policies.

### 13.5. Command Abused Within Legitimate Privileges

A tool limited strictly to writing inside an output directory can still corrupt outputs, plant malicious files, or fill the volume. Least privilege bounds scope; it does not guarantee business-correct output. Verify outputs and enforce quotas/lifecycles.

## 14. Process Privilege Reduction Design Workflow

### Step 1: Document Required Operations

Explicitly specify:

~~~text
Task:
  Generate thumbnail from API-accepted file

Executable:
  /usr/local/bin/image-helper

Needs read:
  One file in staging area

Needs write:
  One file in output/scratch area

Does not need:
  Network
  Root, sudo, or capabilities
  Database credentials
  Cluster API tokens
  Host devices
  Write access to code or configuration
~~~

Do not start with full privileges and trim away pieces if you can design upward from a minimal privilege set.

### Step 2: Separate Identities

Choose a dedicated service account or workload identity. Never reuse privileges of the web frontend, database admin, or deployment system. If the web service needs broad rights to serve requests, offload file processing to a lower-privilege worker.

### Step 3: Design the Data Flow

Input enters staging, passes format/size checks, and gets an internal ID. The worker reads strictly from that area and writes to output. The main service verifies results before publishing or ingesting them.

### Step 4: Choose Safe Tool-Invocation APIs

Prefer library APIs or **shell-free** child processes, fixed executables, argument arrays, operation enums, and typed parameters. Never let users decide arbitrary **commands**, **flags**, **paths**, **working directories**, or **environments**.

### Step 5: Apply Sandboxing and Least Privilege

Use appropriate systemd/Kubernetes/Windows service policies:

- Non-administrative identity;
- No privilege escalation via exec;
- Minimal capabilities;
- Read-only code/root filesystem where feasible;
- Separated input/output filesystem areas;
- Restricted networking;
- Minimal credentials/FDs;
- Syscall/LSM policies matched to workload.

### Step 6: Set Resource Budgets

Enforce timeouts, CPU/memory/process-count limits, stdout/stderr byte caps, output file size caps, disk quotas, concurrency, and rate limits. Define how the whole process group is cleaned up on abnormal termination.

### Step 7: Test Denied Permissions

Do not test only that valid jobs succeed. Safely verify the worker **cannot read secret files**, **cannot write to code directories**, **cannot reach blocked endpoints**, and **cannot use dropped privileges**.

### Step 8: Monitor and Re-Verify Post-Deployment

Privileges can drift when upgrading images, container runtimes, deployment manifests, service accounts, network policies, or secret mounts. Re-test security invariants in CI/staging and periodically audit effective privileges in live runtime environments.

## 15. Security Test Matrix

Use an isolated test environment, low-privilege accounts, dummy data, and test resources containing no real secrets.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| PP-01 | Run valid image-processing task | Completes; output lands in designated directory |
| PP-02 | Inspect child identity | UID/GID matches service account |
| PP-03 | Check supplementary groups | No unneeded privileged groups |
| PP-04 | Check Linux capabilities | No out-of-design capabilities |
| PP-05 | Check no_new_privs | Cannot gain new privileges via supported exec paths |
| PP-06 | Attempt to read out-of-scope dummy secret file | Denied by OS policy/ACL |
| PP-07 | Attempt to write code directory | Denied |
| PP-08 | Attempt to write granted output directory | Allowed within quota |
| PP-09 | Attempt to write another directory | Denied |
| PP-10 | Input containing shell characters | Creates no new command structure |
| PP-11 | Filename starting with **-** | Does not become out-of-allowlist option |
| PP-12 | Filename containing path traversal | Cannot escape staging/output area |
| PP-13 | Symlink pointing outside | Cannot access unauthorized resources |
| PP-14 | Huge input | Blocked by schema/file-size/parser policy |
| PP-15 | Long-running tool | Times out; cleans up entire task group |
| PP-16 | Tool writes huge stdout/stderr | Bounded by output size limit |
| PP-17 | Tool spawns many children | Process-count/cgroup/job limit takes effect |
| PP-18 | Tool consumes excessive RAM | Memory limit enforced |
| PP-19 | Attempt to reach blocked endpoint | Blocked by network policy |
| PP-20 | Inspect child environment | No unneeded API keys/DB secrets |
| PP-21 | Inspect inherited FDs/handles | No sensitive sockets/files |
| PP-22 | Container requested to run as root | Denied by policy/admission or blocked by runtime |
| PP-23 | Container with writable hostPath/socket | Blocked by deployment policy |
| PP-24 | Service errors due to permission | Never auto-retries as root/sudo |
| PP-25 | Data from queue/partner | Still goes through same schema, policy, and sandbox |
| PP-26 | Worker output has abnormal data | Treated as untrusted input when consumed |
| PP-27 | Deploy new image/service unit | Re-verify effective privileges |
| PP-28 | Worker role changes | Tests prove privileges did not expand beyond design |

### 15.1. Observing Effective Privileges

In a Linux test environment, inspect identity and state via read-only tools:

~~~text
id
cat /proc/self/status
~~~

Fields like `UID`, `GID`, `Groups`, `NoNewPrivs`, and `CapEff` in **/proc/self/status** verify the state of the observed process. Run observations **inside the worker's exact context**, not from an administrator shell.

In Kubernetes, use **kubectl exec** in a test container or authorized runtime inspection tools, comparing effective identity/capabilities against `securityContext`. A manifest that looks "right on paper" does not prove actual mounts, networking, or credentials are right.

On Windows, tools inspecting tokens, groups, and privileges help verify identity; collect results from the running service/account rather than a developer's admin terminal.

### 15.2. Creating Dummy Data for Permission Tests

To avoid risking real machines, create non-sensitive dummy files:

~~~text
/sandbox/input/demo.png
/sandbox/output/
/sandbox/forbidden/fake-secret.txt
/sandbox/code/worker.js
~~~

Use ACLs/mount policies so the worker can read **input** and write **output**, yet cannot read **forbidden** or modify **code**. Tests verify prohibited operations fail and no data is altered.

**Never use real secrets or critical system paths as test targets.** Confine tests inside dedicated sandboxes and low-privilege accounts.

### 15.3. Do Not Test Solely via HTTP Status

A request returning HTTP 400/403 does not prove a child wasn't spawned or didn't cause side effects. Verify:

- Was a child launched before validation failed?
- Did the task create files or network connections despite request rejection?
- Are output files at the right path with the right ownership?
- Are resource limits enforced across **the entire process tree**?
- Is there any higher-privilege fallback retry on error?
- Do logs contain secrets, raw commands, or sensitive data?

Use integration tests under the actual identity and sandbox to inspect real behavior, rather than relying solely on mocked process APIs.

## 16. Common Mistakes

### "Running as non-root is enough"

Insufficient. Processes can still hold strong capabilities, secret read rights, sensitive writable mounts, runtime sockets, or broad cloud credentials. Check **effective capabilities**, file ACLs, volumes, networking, and application identities.

### "NoNewPrivileges automatically removes all rights"

False. This mechanism prevents certain ways of **gaining new privileges via exec**; it does not remove existing rights or restrict all syscalls/network/file access.

### "Using a container gives a complete sandbox"

Inaccurate. Containers can run privileged, mount host filesystems, hold broad capabilities, or carry cluster-admin tokens. Inspect the runtime, user namespaces, mounts, seccomp, LSMs, and infrastructure policies.

### "Dropping capabilities means arbitrary shell commands are safe"

No. Shell injection can still read/write data within remaining privileges or cause DoS. Prevent data from becoming shell syntax using safe APIs and allowlists.

### "The child can't write /etc so it's harmless"

Insufficient. It can corrupt outputs, read accessible files, fill disks, make network calls, or abuse credentials. Threat-model all reachable resources.

### "Rejecting filenames with weird characters prevents command injection"

Insufficient. Option injection, path traversal, symlinks, and parser bugs can occur without shell metacharacters. Use server-generated names/paths and safe file/process APIs.

### "Timeouts always stop processes cleanly"

Not guaranteed. Direct children may stop while grandchildren or sub-tasks linger. Manage process groups/cgroups/Job Objects and cleanup properly.

### "Logging full stdout/stderr helps investigations"

Uncontrolled logging can leak credentials, sensitive paths, or bloat storage. Log error codes, exit codes, durations, byte counts, and safe metadata; capture content only as permitted by policy.

### "Reducing privileges broke the product, so revert to root"

That indicates a need to identify exact required privileges or isolate special tasks behind controlled helpers. Never discard the whole sandbox to fix one filesystem permission error.

### "Since the worker process is restricted, its output is automatically safe"

No. Worker-created files can still carry unexpected data, XSS content, template injection, or payloads for downstream parsers. When ingesting output back into main services, validate and handle it for the new context.

## 17. Pull Request and Deployment Config Review Checklist

- [ ] Evaluated whether a library API can replace external shells/processes.
- [ ] No input concatenated into command strings for shells, PowerShell, cmd.exe, or equivalents.
- [ ] Executables and options are server-decided; values pass schemas/enums/ranges.
- [ ] Controlled option injection, path traversal, symlinks, and tool parsers.
- [ ] Child/worker runs under a dedicated low-privilege identity.
- [ ] No unnecessary sudo, root, capabilities, or privileged groups.
- [ ] Checked `no_new_privs` and restricted setuid/file-capability paths where appropriate.
- [ ] Enforced filesystem policy: read-only code, minimal input reads, isolated writable output, scratch quotas.
- [ ] No unneeded credentials, environment variables, or inherited FDs/handles passed.
- [ ] Network egress restricted to exact needs; no excess cloud IAM/cluster API rights.
- [ ] For containers: non-privileged, no sensitive host mounts/sockets, dropped capabilities, seccomp/LSMs, and user policies applied.
- [ ] For systemd: verified User/Group, NoNewPrivileges, capabilities, ProtectSystem, and resource limits.
- [ ] For Windows: reviewed service accounts, ACLs, restricted tokens/integrity, and Job Objects.
- [ ] Enforced timeouts, CPU/memory/process/output/file-size limits, and cleanup mechanisms.
- [ ] Permission errors never trigger higher-privilege fallback retries.
- [ ] Outputs are treated as untrusted data when passed to downstream steps.
- [ ] Integration tests prove valid tasks succeed while out-of-scope actions are blocked by OS/runtime.
- [ ] Effective privileges are re-verified after image, runtime, deployment, service account, and mount changes.

## 18. Self-Assessment Questions

**Question 1.** Why is running a child program as a non-root UID still insufficient to minimize OS command injection consequences?

**Suggested answer:** The process may still hold rights via supplementary groups, capabilities, secret mounts, file descriptors, network access, cloud tokens, or container runtime sockets. You must audit all effective privileges and reachable resources.

**Question 2.** Two apps both use argument arrays with `shell=false`. One runs as root, the other runs under a dedicated account unable to read secrets. Which limits consequences better if the child program's parser is exploited?

**Suggested answer:** The app running under the low-privilege account has a smaller expected blast radius. Yet both still need controls on executables, options, input paths, outputs, and resources; `shell=false` does not fix bugs inside the executable.

**Question 3.** Does `no_new_privs` automatically strip Linux capabilities a process already holds?

**Suggested answer:** No. It restricts gaining new privileges via `exec` under kernel semantics; existing capabilities/identities must be dropped separately and verified in practice.

**Question 4.** A Kubernetes Pod sets `runAsNonRoot=true` yet mounts the Docker socket or carries a cluster-admin token. Can the worker be considered least-privilege?

**Suggested answer:** No. Those resources can grant broad control privileges. Remove unneeded sockets/credentials, restrict RBAC/IAM, networking, and mounts, and audit infrastructure policies.

**Question 5.** If a worker only needs to create thumbnails, should it be allowed to write into directories holding binaries and source code?

**Suggested answer:** No. Allow the worker only to read staging inputs and write isolated outputs/scratch, while binaries/source/configs are owned by trusted deployment accounts and unwritable by the worker.

**Question 6.** Why is `execFile`'s timeout not a guaranteed way to clean up all processes spawned by a tool?

**Suggested answer:** Timeouts may target only the direct invoked process, leaving child/grandchild processes or sub-tasks alive depending on the program and OS. Use process groups/cgroups/Job Objects and architecture-aligned cleanup.

**Question 7.** Why must a child process not receive all environment variables of the web service?

**Suggested answer:** Environments can hold API keys, database credentials, cloud tokens, and variables altering executables/runtimes. Children need only the minimal environment required for their task; excess secrets expand blast radius if compromised.

**Question 8.** A program receives a path starting with `-` via an argument array, without a shell. Is injection impossible?

**Suggested answer:** No. This can be **option injection** if the program treats the argument as a flag. Use controlled argument protocols, server-generated paths, option terminators when supported by the tool, or APIs not accepting free-form paths.

**Question 9.** Why can least privilege never replace schema validation and output validation?

**Suggested answer:** Least privilege bounds which resources a process can affect, yet does not ensure processing logic is right or output is harmless. Inputs still require pre-run validation; outputs still require untrusted-data handling downstream.

**Question 10.** A worker has no root rights yet can still call cloud APIs to delete an entire bucket's data. Where should privileges be reduced?

**Suggested answer:** Restrict **cloud IAM/workload identity** permissions to the exact bucket/path/operation, while also auditing networking, service accounts, and credentials. Container UID does not determine cloud API permissions.

## Conclusion

**Process privilege reduction is a defense-in-depth layer designed to shrink blast radius if OS command injection or vulnerabilities in invoked tools still occur.** Avoid shells first; use fixed executables, argument arrays, and allowlists; then run workers under low-privilege identities, separate input/output files, drop capabilities, and restrict privilege escalation via exec, filesystems, networking, credentials, syscalls, and resources. Never judge security solely from a single flag like **non-root**, **NoNewPrivileges**, or **readOnlyRootFilesystem**: inspect **effective privileges and the actual actions a process can still perform**. Automating tests for both allowed tasks and denied actions turns least privilege into a verifiable security boundary.
