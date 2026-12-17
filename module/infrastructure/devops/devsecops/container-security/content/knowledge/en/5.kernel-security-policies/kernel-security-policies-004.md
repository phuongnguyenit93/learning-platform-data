# AppArmor and access control profiles

> **Lesson scope:** **Kernel security policies** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. Within the container security chain from image design and build, vulnerability scanning, SBOM, registries, and Pod/Kubernetes deployment to runtime monitoring and incident response, **AppArmor** is a layer that restricts process behavior once code executes. This lesson guides the mindset for designing, observing, testing, and operating **access control profiles** following least-privilege principles.

An image may be signed, vulnerability-scanned, and deployed by digest, yet the application can still be compromised via an input-handling flaw. When that happens, the question is not just "how did malicious code get in?" but also **"which files is the kernel allowing this process to read, which programs can it execute, and what actions can it perform?"** AppArmor helps set boundaries independent of application logic, though it only protects actions that the policy and kernel actually govern.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain what AppArmor is, how a **Linux Security Module (LSM)** enforces checks, and how AppArmor differs from traditional Unix permissions, Linux capabilities, seccomp, and network controls.
2. Distinguish the three actual process states: **enforce**, **complain**, and **unconfined**; explain why "AppArmor exists on the node" does not prove a Pod is confined.
3. Read core components of a profile: name, paths, file permissions, execution rules, network/capabilities, `deny`, and `abstractions`.
4. Configure profiles in Docker and Kubernetes using `RuntimeDefault` or `Localhost`; understand node profile loading requirements and Pod Security Admission impact.
5. Collect denial logs, tune policies, test allowed/blocked behaviors, perform phased rollouts, and respond when signs of violation appear.

## 2. Opening scenario: valid image, yet the app reads sensitive data by mistake

A team operates the `orders-api` service in containers. The application needs to:

- Read its own executable and libraries.
- Read `/etc/orders/config.yaml` configuration and CA certificates.
- Read/write state under `/var/lib/orders/`, and write temporary data under `/tmp/orders/`.
- Connect to services required to process orders.

The application has **no** need to read `/etc/shadow`, execute a shell to process orders, alter kernel configuration, mount new filesystems, or access sensitive host directories.

Suppose an input-handling bug causes the process to run a command or open an unexpected file. Running as UID 10001 reduces privileges, yet **cannot express the entire business policy**: another file might accidentally be readable, a volume could hold extra data, or the process might have broad network access.

AppArmor can help restrict behavior to what the profile declares. However, if an action is already permitted (such as outbound network connections) or the profile does not cover that resource type, AppArmor cannot automatically discern malicious intent.

**Guiding question:** How do you prove that `orders-api` is protected by an **active**, sufficiently tight profile without breaking legitimate functionality?

## 3. What is AppArmor in Linux architecture?

### 3.1. Mandatory Access Control (MAC)

AppArmor is a **Mandatory Access Control** mechanism enforced via a **Linux Security Module**. Traditional Unix permissions (Discretionary Access Control, DAC) rely on UID/GID, owner, mode, and ACLs. AppArmor adds a mandatory rule set applied to processes bound to a profile.

An operation succeeds only if **all relevant controls** allow it. For example, if AppArmor permits reading `/etc/orders/config.yaml` but DAC denies UID 10001 from reading the file, the operation can still be rejected. Conversely, a `0644` file may be DAC-readable yet still blocked by AppArmor per its profile.

~~~mermaid
flowchart LR
    A["orders-api process"] --> B["Syscall to open/exec/access resource"]
    B --> C{"Kernel checks permissions"}
    C --> D["DAC / UID / GID / ACL"]
    C --> E["AppArmor / LSM"]
    C --> F["Seccomp, capabilities, mounts, other policies"]
    D --> G{"All relevant conditions met?"}
    E --> G
    F --> G
    G -->|"Yes"| H["Operation proceeds"]
    G -->|"No"| I["Return error or block; may log audit"]
~~~

This diagram presents the concept of **multiple control layers**, not the exact internal order of every kernel hook. Mechanisms vary in scope and not every syscall passes through all steps identically.

### 3.2. AppArmor binds to processes; profiles hold policies

A profile describes **what a process is allowed to do**: which paths it can read/write, how it can execute binaries, which capabilities or network types it can use, etc. On AppArmor-enabled Linux systems, the kernel enforces loaded policies; user-space utilities like `apparmor_parser`, `aa-status`, and `aa-logprof` assist management.

A common configuration path on many Linux distributions is `/etc/apparmor.d/`. This is the **host configuration file location**, not something every container can access. Policy files must be loaded into the kernel by the parser; simply placing a file in that directory without loading it does not ensure the profile is active.

### 3.3. AppArmor relies heavily on paths

AppArmor commonly expresses file access via **path patterns**, such as:

~~~text
/etc/orders/config.yaml    # specific configuration file
/opt/orders/**             # all levels beneath /opt/orders
/var/lib/orders/*          # single-level entries matching pattern
~~~

This makes profiles relatively readable against application needs. However, path mappings in mount namespaces, symlinks, bind mounts, hard links, renamed files, and filesystem states can affect how rules match. Therefore, inspect the **paths recorded by kernel audit**, rather than relying solely on paths written in source code.

### 3.4. What AppArmor restricts and does not restrict

| Aspect | What AppArmor can assist with | Limitations to remember |
|---|---|---|
| Files and directories | Allow/deny read, write, append, execute, mmap, lock per rule | Must match exact path and operation; does not auto-detect sensitive data |
| Program execution | Restrict executable paths, decide whether to keep/switch profile on exec | Does not guarantee an allowed program is non-malicious |
| Linux capabilities | Add policy governing capabilities a process may use | Cannot grant capabilities the kernel/runtime has not provided |
| Network | Can restrict certain socket families/communication types depending on version, syntax, and kernel | Does not replace NetworkPolicy/firewalls/destination-based egress policies |
| Signal/ptrace/IPC | Certain action types controlled per supported rules | Cannot be treated as complete control over all IPC and app behavior |
| Mount | Policy syntax exists for certain mount ops on supported systems | Depends on kernel, mount namespace, and other required privileges |
| Secrets/Kubernetes API | Can block file read paths or certain related actions | Does not understand RBAC, token semantics, or business-"valid APIs" |
| CVEs/SBOMs | Helps reduce impact of some exploitation paths at runtime | Does not replace CVE scanners, SBOMs, signatures, provenance, or patches |

## 4. Three commonly confused states: enforce, complain, unconfined

| State | Typical behavior | Purpose | Risk / misconception |
|---|---|---|---|
| **Enforce** | Operations not allowed by policy can be denied and audited | Protect running workloads | Having a profile with overly broad rules still fails to block dangerous behavior |
| **Complain** | Violations are typically logged rather than enforced as denials; exceptions and explicit `deny` rules can still apply | Discover application needs and tune policy | Confusing "violation" logs with proof that the operation was blocked |
| **Unconfined** | Process is not subject to restrictions of the examined AppArmor profile | Used when no corresponding confinement applies | Confusing "AppArmor enabled on node" with "every process is confined" |

**Important:** Complain is not a safe mode to "leave on permanently to avoid errors" for sensitive workloads. Certain explicit deny rules may still take effect or affect logging depending on semantics; read logs and test empirically rather than drawing simplistic conclusions from mode names.

Questions you must answer:

1. Does the **kernel** have AppArmor enabled and registered as an active LSM?
2. Is the **profile** loaded into the kernel, and is it in enforce or complain mode?
3. Which label/profile is the **actual process** carrying?
4. Do the **rules** accurately control the operations and resources needing protection?

A "Yes" to step (1) **does not substitute** for the remaining steps.

## 5. Basic structure and syntax of an AppArmor profile

### 5.1. Illustrative profile skeleton

This is an **example for learning how to read rules**, assuming a hypothetical app binary `/usr/local/bin/orders-api` and fixed data paths. It must be adapted to real executables, libraries, mounts, and parser/runtime versions before running:

~~~apparmor
#include <tunables/global>

profile orders-demo flags=(attach_disconnected,mediate_deleted) {
  #include <abstractions/base>

  # Allow the application executable to run and inherit the current profile.
  /usr/local/bin/orders-api ix,

  # Program and configuration only need read access.
  /opt/orders/** r,
  /etc/orders/config.yaml r,
  /etc/ssl/certs/** r,

  # Business data can be read, written, and file-locked.
  /var/lib/orders/** rwk,
  /tmp/orders/** rwk,

  # Illustrative TCP/IPv4 socket rule if supported by policy/runtime.
  network inet stream,

  # Example explicitly denying access to an unneeded path.
  deny /etc/shadow r,
}
~~~

Meaning:

- `#include <tunables/global>` loads common declarations/tunables; `abstractions/base` supplies common baseline permissions. **Includes confer real permissions**, so inspect their contents and version on the host to know their true scope.
- `profile orders-demo` names the policy. Docker/Kubernetes can select this **loaded name** for container processes; it need not depend on the host executable path.
- `flags=(attach_disconnected,mediate_deleted)` relates to handling special paths when tasks/files are disconnected or deleted. Flags must be evaluated against the threat model and environment; **they are not a mandatory security trick for every application**.
- `ix` allows executing the binary while inheriting the current profile. Execution rules must be carefully designed because `px`, `cx`, and `ux` have different profile transition/escape semantics.
- `r`, `w`, `k` represent read, write, and file-lock permission groups respectively. Apps may also need `m` to mmap executable content or other permissions used by libraries/runtimes.
- `network inet stream` does not mean "may only connect to the database." Separate egress policies are needed to restrict destinations.
- `deny` specifies an explicit denial. For certain deny rules, auditing may be reduced or suppressed per configuration; missing logs do not prove a deny did not occur.

**Scope limit of sample:** Do not claim this profile is the exact minimal setup for every executable. Dynamic apps, JVMs, Python, Node.js, libc libraries, certs, DNS, logs, temp files, sockets, and interpreters have varying access paths. Never take samples to production without observation and testing.

### 5.2. Common file permissions

| Permission/rule | General meaning | Cautious example |
|---|---|---|
| `r` | Read file or related metadata | `/etc/orders/config.yaml r,` |
| `w` | Write/modify, potentially including certain file ops per AppArmor semantics | `/var/lib/orders/** rw,` |
| `a` | Append-only write within rule scope | Append-only logs at a dedicated path when app supports it |
| `k` | File locking | State directory where the app uses file locking |
| `m` | Allow executable memory mapping where appropriate | Legitimate binaries/shared libraries needing `PROT_EXEC` |
| `ix` | Execute and inherit current profile | Running app binary inside the same confinement |
| `px` / `Px` | Execute and transition to a separate profile, differing in environment scrubbing | Use only when the target profile is already designed |
| `cx` / `Cx` | Execute and transition to a child profile, differing in environment handling | Wrappers/helpers with distinct roles |
| `ux` / `Ux` | Execute unconfined correspondingly; differing in environment handling | Usually a **dangerous policy escape path**; avoid for sensitive workloads |

Rule syntax and permission combinations carry AppArmor version-specific details. This is an educational orientation table, **not a complete parser reference**. When authoring real policies, check the manual and validate profiles with `apparmor_parser` on the exact host version that will enforce them.

### 5.3. Execution rules matter more than file mode appearance

Suppose an application is permitted to read `/bin/sh` yet not permitted to **execute** it; without an appropriate exec rule, attempting to launch a shell can be denied even if the file has mode `0755` under DAC. Conversely, adding a `/** ix,` rule may help an application start easily while granting execution rights to **far too many unneeded binaries**.

Never automatically add `/** rwmix,` to "fix all denials." Overly broad wildcards strip the profile of value and let the process write/execute in areas that should stay off-limits.

### 5.4. Wildcards and path boundaries

| Pattern | General meaning | Risk if used without care |
|---|---|---|
| `/etc/orders/config.yaml` | One specific path | May miss auxiliary files or real symlinks needed at runtime |
| `/opt/orders/*` | Single-level matching entries per glob | Misses subdirectories, causing denials if runtime layout shifts |
| `/opt/orders/**` | Multiple levels beneath directory tree | If tree holds uploaded plugins/scripts, scope is broader than intended |
| `/tmp/**` | Broad temporary contents | Bad exec/write combinations turn temp into an escalation staging area |
| `owner /home/*/.config/** r,` | Conditional ownership rule per AppArmor | "Owner" does not protect if credential/file ownership itself was abused |

Separate **read-only code**, **config**, **writable state**, **secrets**, and **temp** directories, granting tailored permissions to each group. When volumes mount into Pods, verify paths as visible within the actual AppArmor/namespace context.

## 6. Non-file rule types to understand

### 6.1. Capabilities

Linux capabilities such as `CAP_NET_BIND_SERVICE` or `CAP_SYS_ADMIN` are managed by the kernel/runtime. AppArmor can layer rules restricting certain capabilities, yet **cannot grant** capabilities to a process on its own.

For example, declaring a rule permitting `net_bind_service` in AppArmor will not enable a container to bind a privileged port unless that capability is present in the effective set and other kernel checks pass. Conversely, a container holding broad capabilities can still be restricted by AppArmor.

Practical mindset:

1. Drop unneeded capabilities via Docker `--cap-drop` or Kubernetes `capabilities.drop`.
2. Re-add a capability only after proving necessity.
3. Use AppArmor to add boundaries around allowed behaviors.
4. Verify `CapEff`/`CapBnd` and actual kernel events.

### 6.2. Network

Profiles may contain network rules like `network inet stream,` for IPv4 TCP sockets, depending on kernel/parser capabilities and socket types. However, this syntax **does not specify destination IPs, ports, domains, or business targets**. In Kubernetes, pair with NetworkPolicy (when supported by the CNI) or appropriate egress gateways/firewalls to control **where connections may go**.

**Example:** Allowing general TCP in AppArmor still lets an application connect out to the Internet if network routing/policies do not block it. AppArmor cannot read application intent to separate "calling the valid payment API" from "exfiltrating data to an unknown server."

### 6.3. Signal, ptrace, mount, and special rules

AppArmor supports additional rule types like signal, ptrace, and mount depending on version. These matter when apps supervise processes, debug, or require namespace operations. Do not expand these permissions simply upon seeing denial logs; first confirm whether the **normal application actually needs the operation**.

Operations like mounting also require matching capabilities, kernel permission, and passing namespace/mount-option checks. An allowing AppArmor rule **does not guarantee** the kernel will execute the operation.

### 6.4. Abstractions and tunables

`abstractions/base` and other includes let policies reuse permission sets for apps, libraries, DNS, SSL, users, etc. However, they can change across distributions or AppArmor versions and sometimes grant broader access than an app requires.

Operational rule: record the **source profile version, includes, parser version, and tested host/kernel**. Never evaluate a policy by reading only the main profile file while ignoring expanded includes.

## 7. Coordinating AppArmor with container security layers

| Mechanism | Primary unit of control | Example | Why AppArmor is still needed |
|---|---|---|---|
| UID/GID, mode, ACL | Who owns and can read/write a file | UID 10001 cannot read `0600` root-owned file | DAC does not express application-role file/exec scope well |
| Linux capabilities | Fine-grained kernel privileges | Drop `CAP_SYS_ADMIN` | Still need to restrict which files/binaries the process accesses |
| Seccomp | Filters **syscalls** by number and inspectable args | Restrict unneeded syscalls | Cannot easily express "read only `/etc/orders/config.yaml`" |
| AppArmor | Process-attached MAC policy | Block out-of-scope file reads, govern exec | Does not replace seccomp/capabilities/egress and secret management |
| SELinux | Label/type- and policy-based MAC | Separate process/file domains by labels | Often platform-chosen; different configuration and operational model |
| Read-only root filesystem | Restricts writes to container rootfs | `readOnlyRootFilesystem: true` | Writable volumes remain, and read/exec access still warrants restriction |
| NetworkPolicy/firewall | Ingress/egress connection paths | Allow only specific backends | Does not govern which files a process can read before sending |
| Registry sig/provenance, SBOM, CVE scan | Artifact origin, components, and flaws | Verify digest and signer | Does not prove running code won't perform unauthorized actions |
| Admission/RBAC | Permissions to create Pods and call K8s API | Block unconfined Pods; scope service accounts | Does not replace kernel-level filesystem/process checks |

Different layers address different assumptions. A compromised process can use **any behavior the overall system still permits**; hence limits must track app requirements while pipelines govern image provenance and policy changes.

## 8. Docker: default AppArmor and custom profiles

### 8.1. How Docker Engine uses AppArmor

On Linux hosts with AppArmor enabled and Docker Engine integration supported, Docker typically uses a default profile named **`docker-default`** to confine ordinary containers. Runtimes may generate/load default policies in specific ways. **Exact names and contents must be verified on the host**, as behavior can differ with rootless mode, alternative runtimes, modified security configs, or hosts without AppArmor.

Do not assume every container runs under `docker-default` simply because `aa-status` lists it. Inspect whether the **specific container/process** carries that profile.

### 8.2. Checking host status (read-only)

When authorized to read kernel/host status:

~~~bash
# Some distributions provide the aa-status utility.
sudo aa-status

# AppArmor module state on some systems.
cat /sys/module/apparmor/parameters/enabled

# Active LSM list (if kernel exposes the interface).
cat /sys/kernel/security/lsm

# Profile attached to the current process (when interface is available).
cat /proc/self/attr/current
~~~

Not all systems expose every path/utility above; missing output does not by itself prove AppArmor is off. Cross-check kernel configuration, AppArmor LSM, policy manager, and runtime state.

From the Docker side:

~~~bash
# Observe the profile Docker reports for an existing container.
docker inspect --format '{{.AppArmorProfile}}' <container-name-or-id>

# Check Docker Engine security options.
docker info --format '{{json .SecurityOptions}}'
~~~

Fields and query support depend on Docker version. Empty or `unconfined` `AppArmorProfile` values must be investigated per host/runtime rather than interpreted identically across environments.

### 8.3. Loading an admin-supplied profile

On a **dedicated lab host** with AppArmor and parser tools, an administrator can place a reviewed policy at `/etc/apparmor.d/orders-demo` and load it:

~~~bash
# Run after creating/reviewing the profile on the lab host.
sudo apparmor_parser -r /etc/apparmor.d/orders-demo
sudo aa-status
~~~

The `-r` flag replaces/reloads an existing profile per tool/parser behavior. In practice, validate policies, use centralized configuration management, and track versions. **Never edit or reload profiles on a production host just to practice this lesson.**

Once the profile named `orders-demo` is loaded and matches the test app:

~~~bash
docker run --rm \
  --security-opt apparmor=orders-demo \
  --security-opt no-new-privileges \
  --cap-drop ALL \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  registry.example.org/team/orders-api@sha256:<approved-digest>
~~~

This command is a **configuration syntax sample**, not a copy-paste run command: replace the placeholder digest and prepare permissions/mounts suited to the app. `--read-only` may block writes to `/var/lib/orders` unless a volume is mounted at that path. AppArmor does not grant write access to volumes, and **a valid policy is not guaranteed to suit a specific image**.

### 8.4. Risks of choosing `unconfined` to fix errors

If an application fails due to an overly strict profile, immediately swapping the profile for `unconfined` removes the MAC defense layer across that scope. Distinguish between:

1. Genuinely missing permission for a valid operation, fixable with a narrow rule.
2. Abnormal commands/processes trying to do something unneeded; the denial itself is a useful signal.
3. Errors originating from DAC, seccomp, read-only mounts, capabilities, or networking rather than AppArmor.

Collect evidence temporarily in a **controlled test environment**; return to enforce and re-test before release.

## 9. Kubernetes: AppArmor via securityContext

### 9.1. `RuntimeDefault`

Kubernetes supports the `appArmorProfile` field in Linux `securityContext` to request profiles for Pods/containers. With `RuntimeDefault`, the container runtime selects its default profile **if AppArmor is supported and properly configured**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: demo
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: app
      image: registry.example.org/team/orders-api@sha256:<approved-digest>
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
        appArmorProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
~~~

This is an **illustrative** configuration. Replace the placeholder digest and add app runtime fields and volumes as needed; default profiles **differ across runtimes/hosts**, so do not assume containerd, CRI-O, and Docker share identical contents.

If AppArmor is absent on the node or the runtime provides no suitable profile, Pod startup/acceptance behavior depends on Kubernetes/runtime version and configuration. A YAML manifest specifying `RuntimeDefault` **is not enough proof of active protection**; inspect target nodes and live process status.

### 9.2. `Localhost` with a specific profile

To apply a profile managed on the node:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-local
  namespace: demo
spec:
  containers:
    - name: app
      image: registry.example.com/team/orders-api@sha256:<approved-digest>
      securityContext:
        appArmorProfile:
          type: Localhost
          localhostProfile: orders-demo
~~~

`localhostProfile` references the **profile name already loaded into the kernel on the node**, not a file path inside the image or a policy automatically created by the API server. To use it across multiple worker nodes:

- Prepare and load the version-controlled profile on **every node eligible to schedule the Pod**, or constrain the scheduler to prepared node groups.
- Verify profile names, syntax, enforce status, and policy contents stay consistent across nodes.
- Watch out for node autoscaling: new nodes may lack the profile. Bootstrap workflows or specifically vetted privileged DaemonSets are required; **never let app workloads modify host policies**.
- If a node lacks the profile or runtime support, the Pod may fail to start as expected. Build readiness checks and monitoring for this state.

This is why `Localhost` brings tighter control while introducing **node-level policy lifecycle management obligations**.

### 9.3. Policies at Pod vs. container level

AppArmor profiles can be declared in Pod or container security contexts, depending on API/version support. When both exist, the container declaration applies to that container per inheritance rules. For multi-container workloads (app, sidecars, init containers), explicitly define **each container type's profile**.

Sidecar containers often have different needs from the main app. A broad profile created only to accommodate a sidecar can inadvertently weaken policy if applied to all containers. With `Localhost`, ensure every Pod/container receives the **exact profile name** and lands on nodes with that profile loaded.

### 9.4. Legacy documentation using annotations

Older Kubernetes examples express AppArmor via annotations like `container.apparmor.security.beta.kubernetes.io/<container-name>`. In versions supporting the official `appArmorProfile` field, use the current API structure and check compatibility. Do not mix legacy annotations and new fields with conflicting values or treat an old YAML file as proof a modern cluster enforces the policy correctly.

### 9.5. Pod Security Standards and AppArmor

Pod Security Standards at the **Baseline/Restricted** levels restrict unsuitable AppArmor configurations, notably requests for `Unconfined` within policy scope. However:

- Pod Security Admission works only when enabled with proper namespace labels/policies.
- Baseline/Restricted does not inspect the **detailed contents** of `orders-demo` to verify least privilege.
- Permitting `RuntimeDefault` **does not prove nodes have AppArmor enabled** or that the default profile covers paths requiring restriction.
- For strict requirements, add admission policies accepting only audited profiles or extra checks at deployment time.

What must be verified is **admission policy + actual profile + live process behavior**, not just clean YAML.

## 10. Workflow for designing a profile from application needs

### Step 1 — Define the list of permitted behaviors

Write a "behavior contract" for `orders-api`:

| Behavior | Needed? | Evidence | Candidate rule |
|---|---|---|---|
| Read binary, shared libs | Yes | Process start, dynamic loader, lab strace | Exact execute/`m`/`r` permissions |
| Read `/etc/orders/config.yaml` | Yes | Application config | `r` rule for specific file/path |
| Write `/var/lib/orders/**` | Yes | State-writing functional tests | `rwk` rule if app uses locking |
| Write `/tmp/orders/**` | Possibly | Tempfile trace and lifecycle | Grant dedicated temp folder only |
| Run shell or admin tools | Not in business path | Design review | Add no broad exec rules |
| Read `/etc/shadow` | No | Outside functionality | Grant no permission; optional explicit `deny` |
| Perform mount or ptrace other processes | No | Threat model/requirements | Grant no unneeded capabilities/rules |
| Call backend over TCP | Yes | Service dependency inventory | Appropriate network rule + network egress policy |
| Read application secrets | If present | Secret design | Restrict file access, rotation, and Pod identity |

"Not needed" behavior does not automatically imply writing a `deny` line for every path. **An accurate whitelist profile** is usually easier to maintain than an endless blocklist; explicit denies can still articulate critical boundaries and govern auditing intentionally.

### Step 2 — Create initial profile from a trusted source

Manage profiles alongside infrastructure code or a reviewed policy repository:

- Record policy owner, application, compatible image digest or release, and node OS/AppArmor version.
- Start from minimal rules and vetted includes; avoid sweeping wildcards.
- Choose names traceable to the app/team; avoid reusing one profile name with differing contents across nodes.
- Review exec, capability, network, mount, ptrace, signal rules, and directories holding sensitive data.
- Validate policies before loading; organizations need rollback mechanisms and post-update checks.

### Step 3 — Observe needs in lab/staging

On AppArmor-enabled hosts, tools like `aa-genprof` and `aa-logprof` can gather logs and suggest rules. These tools **cannot automatically distinguish legitimate operations from malicious behavior**, as bad actions can appear in logs while learning a policy.

Principles:

1. Run **normal, controlled** functional tests covering startup, health checks, shutdown, log rotation, certificates, config reloads, restarts, and rare flows.
2. Record file path, operation, process, profile, timestamp, and triggering scenario.
3. Evaluate every tool suggestion against the threat model. Never blindly accept all logged rules.
4. Run negative tests: reading unneeded files, executing non-allowlisted binaries, using ungranted capabilities.
5. Narrow rules and retest until valid functionality succeeds **while behaviors needing blocking stay blocked**.

### Step 4 — Switch to enforce and perform controlled rollout

After observation, switch the reviewed policy to enforce in an appropriate environment, test on official nodes/runtimes, and roll out incrementally. Monitor:

- Pod startup failure rate, `permission denied` errors, and readiness.
- AppArmor denial logs categorized by profile, executable, path, and operation.
- Affected business requests/transactions.
- Image/runtime/dependency changes introducing new access needs.

A policy with "zero denials" might be overly broad; one with "many denials" might be blocking real attacks **or** breaking functionality. Gather sufficient evidence to classify accurately.

## 11. Reading and diagnosing AppArmor logs

### 11.1. Example denial event

A kernel/audit log on an AppArmor-capable host may look roughly like this (illustrative only):

~~~text
audit: type=1400 apparmor="DENIED" operation="open"
profile="orders-demo" name="/etc/shadow" pid=2468
comm="orders-api" requested_mask="r" denied_mask="r"
fsuid=10001 ouid=0
~~~

Reading each field:

| Field | How to interpret | What not to infer |
|---|---|---|
| `apparmor="DENIED"` | AppArmor reported denying the operation in this context | Does not prove an incident occurred or data was stolen |
| `profile="orders-demo"` | Profile associated with the decision | Does not prove the policy is rolled out across all nodes |
| `operation="open"` | Type of operation checked | Does not tell the application's full call chain |
| `name="/etc/shadow"` | Path reported in audit context | Not guaranteed to match literal path strings in source code |
| `requested_mask="r"` | Permissions requested | Does not prove the read succeeded |
| `denied_mask="r"` | Portion of permissions denied | Does not describe how all other protection layers behaved |
| `fsuid=10001` | FSUID involved in the check | Does not replace full RUID/EUID/GID/capabilities |

Actual log fields vary by kernel, AppArmor version, and audit subsystem. In complain mode, events may reflect behaviors **that were allowed yet recorded**. Do not attach rigid meanings to every event without checking mode and rules.

### 11.2. Log sources and inspection tools

On a Linux lab host with appropriate permissions:

~~~bash
# Status of loaded profiles and modes.
sudo aa-status

# Recent kernel events, filtered for AppArmor.
sudo journalctl -k --since "30 minutes ago" | grep -i apparmor

# If the system uses auditd, inspect per host audit workflow.
sudo ausearch -m AVC,USER_AVC -ts recent
~~~

Sources and formats vary by distribution. Some systems route AppArmor logs to the kernel journal, others via auditd, syslog, or collectors. The `ausearch` command above is an example when those event types are recorded; not all AppArmor logs appear under the same type. **Missing events can stem from coverage/retention/suppression**, not proof an action never happened.

### 11.3. Causes of errors easily confused with AppArmor

| Symptom | Initial checks | Why distinguishing matters |
|---|---|---|
| `EACCES` opening file | AppArmor audit, UID/GID, ACL, path traversal, mount flags | DAC or another LSM may block even when AppArmor allows |
| `EPERM` on mount/ptrace | CapEff, seccomp, AppArmor, namespaces, kernel | May be missing capability, not a missing file rule |
| `EROFS` writing | Check whether rootfs and volume mounts are read-only | Adding `w` to profile cannot make a read-only filesystem writable |
| Binary cannot execute | `x` mode bit, AppArmor exec rule, `noexec` mount, loader | An `ix` rule cannot fix a wrong executable path |
| Pod fails to start with `Localhost` | Is AppArmor enabled, profile loaded on right node, kubelet/runtime logs | Missing/incompatible profile differs from an application `DENIED` |
| No logs yet anomalous behavior seen | Profile label, mode, audit policy, logging pipeline | Workload may be unconfined or rules too broad/unlogged |

### 11.4. Workflow for investigating a denial

1. **Record exact behavior:** which process/Pod/container, image digest, timestamp, syscall/operation/path?
2. **Verify enforcement:** does the node have AppArmor; which profile is attached; enforce/complain mode; which rule/includes version?
3. **Cross-check functionality:** is the action in the app's behavior contract? Is it tied to a new deploy or dependency?
4. **Separate blocking layers:** DAC, capabilities, mounts, seccomp, other LSMs, and AppArmor can cause similar errors.
5. **Choose minimal change:** if valid, grant the exact path/permission/exec rule; if anomalous, keep deny and investigate malware, secrets, or altered images.
6. **Dual verification:** valid operation succeeds and out-of-scope behavior remains denied. Archive ticket, policy diff, and test results.

## 12. Verifying active profiles in Kubernetes

### 12.1. Inspecting manifests and Pod status

**Read-only** commands against clusters/namespaces you are permitted to inspect:

~~~bash
kubectl get pod orders-api -n demo -o yaml
kubectl describe pod orders-api -n demo

# When using container-level securityContext.
kubectl get pod orders-api -n demo \
  -o jsonpath='{.spec.containers[0].securityContext.appArmorProfile.type}'
~~~

When a Pod uses Pod-level config, the JSONPath above can return empty **while the workload still inherits the Pod-level profile**. Therefore, inspect `.spec.securityContext.appArmorProfile`, init containers, sidecars, and actual mutations/admission results as well. YAML/Pod specs only prove **desired configuration**, not kernel enforcement.

### 12.2. Inspecting the process's profile

In many Linux environments, the active AppArmor profile appears at:

~~~bash
# Only when the image contains cat and RBAC permits kubectl exec.
kubectl exec -n demo orders-api -c app -- cat /proc/1/attr/current
~~~

Output may show the profile name and mode, e.g., `orders-demo (enforce)`. If the container lacks a shell/`cat`, or `/proc` is restricted, inspect via runtime/node-provided telemetry; **do not install tools into production images just for observation**. `/proc/1` describes PID 1 in the container's PID namespace; if worker processes switch profiles, inspect the corresponding PID.

### 12.3. Inspecting on the node

Only lab administrators need to run node-level commands:

~~~bash
sudo aa-status
sudo journalctl -k --since "15 minutes ago" | grep -i apparmor
~~~

Correlate the node running the Pod, the loaded profile on that node, and events for the specific workload. When multiple node images/OSes exist, verify **every node pool**, especially after autoscaling, kernel upgrades, or container runtime changes.

## 13. Safe lab: reading policies and simulating decisions

The exercises below use synthetic data and lab environments. Never tamper with production host policies or apply untested policies to workloads serving live data.

### Lab A — Reading rules by requirement

Given a simulated profile:

~~~apparmor
profile orders-mini {
  #include <abstractions/base>
  /usr/local/bin/orders-api ix,
  /etc/orders/config.yaml r,
  /var/lib/orders/** rw,
  /tmp/orders/** rw,
  deny /etc/shadow r,
}
~~~

Assume included rules grant no extra permissions relevant to the questions below, and DAC/capabilities/others are satisfied. Predict:

| Action | AppArmor rule suggests outcome | Why |
|---|---|---|
| Read `/etc/orders/config.yaml` | Allow | Has `r` on exact file |
| Write `/etc/orders/config.yaml` | Deny | Has `r` only, no `w` |
| Write `/var/lib/orders/state.json` | Allow | Matches `rw` under state tree |
| Read `/etc/shadow` | Deny | Explicit deny present |
| Run `/bin/sh` | Deny if no exec rule in includes/profile | Execution not permitted in exercise model |
| Write `/tmp/orders/cache` | Allow | Rule permits writing in temp tree |

**Conditional answer:** "Allowed by rule" does not guarantee syscall success; UID/GID, read-only mounts, seccomp, or other policies may still block. For real profiles, always expand includes before concluding an exec rule is absent.

### Lab B — Diagnosing a non-AppArmor error

Scenario: `orders-api` runs as UID 10001; profile allows `/var/lib/orders/** rwk,`. Yet the app reports:

~~~text
open("/var/lib/orders/state.db", write) -> EROFS
~~~

**Question:** Should we add `/** rwk,` to the profile?

**Hint:** No. `EROFS` primarily points to a read-only filesystem/mount. Check `readOnlyRootFilesystem`, `volumeMounts.readOnly`, mount flags, and storage properties. When state writes are needed, provision a dedicated writable volume at `/var/lib/orders`. AppArmor write permission cannot turn a read-only mount into a writable one.

### Lab C — Comparing RuntimeDefault and Localhost

A team has three nodes:

~~~text
node-a: AppArmor enabled, profile orders-demo loaded in enforce
node-b: AppArmor enabled, profile orders-demo not loaded
node-c: AppArmor disabled
~~~

Two Pods:

~~~text
Pod X: appArmorProfile.type: RuntimeDefault
Pod Y: appArmorProfile.type: Localhost
       appArmorProfile.localhostProfile: orders-demo
~~~

Analyze:

1. For Pod Y, which node **satisfies the loaded-profile condition**?
2. Can you conclude Pod X receives identical protection across all three nodes?
3. How does the organization ensure Pod Y only schedules onto policy-prepared nodes?
4. When an autoscaler spins up a new node, what verification check must pass before the node enters service?

**Hint:** Only `node-a` is explicitly described with the `Localhost` profile loaded in enforce mode. `RuntimeDefault` depends on runtime/kernel, so identical contents or enforcement across all nodes cannot be assumed. Use managed node images/bootstrapping, inventory/versioning, taints/labels or proper scheduling mechanisms, admission, and live monitoring. Never rely solely on self-asserted node labels if untrusted actors can edit labels.

### Lab D — Extracting audit logs and classifying

Given simulated events:

~~~text
10:00 apparmor="DENIED" profile="orders-demo" operation="open" name="/etc/shadow" denied_mask="r"
10:03 apparmor="DENIED" profile="orders-demo" operation="open" name="/var/lib/orders/state.db" denied_mask="w"
10:05 apparmor="ALLOWED" profile="orders-demo" operation="open" name="/tmp/orders/cache" requested_mask="w"
~~~

**Question:** Which event warrants priority investigation for unauthorized behavior? Which could indicate policy mismatch with business logic? Does the `ALLOWED` line mean the profile protects well?

**Hint:** Reading `/etc/shadow` violates the behavior contract, so investigate the process/inputs even if the deny blocked it. Denied state write could indicate a missing rule or path mismatch—check loaded policy, mode, and runtime; if the expected rule allowed `/var/lib/orders/**`, the live policy version may differ from assumptions. `ALLOWED` can appear in complain mode or certain audit paths and does not prove protection level; confirm mode and overall policy.

### Lab E — Analyzing wildcard risk

Compare two ideas:

~~~apparmor
# Policy A: explicitly lists writable directories.
/var/lib/orders/** rwk,
/tmp/orders/** rwk,

# Policy B: broad write rights across the entire container.
/** rwk,
~~~

Which provides better protection for an application at risk of compromise? Why does `readOnlyRootFilesystem: true` still fail to make Policy B a good choice across all volumes?

**Hint:** Policy A aligns closer to the principle of least privilege, whereas Policy B can allow writing to any writable mount. A read-only root filesystem does not mean attached volumes, secrets, sockets, or additional paths are read-only. Combine AppArmor, mount policies, DAC permissions, and runtime limits.

## 14. Common mistakes when operating AppArmor

| Misconception | Correct understanding |
|---|---|
| "Node has AppArmor enabled, so every Pod is protected." | Must verify profile/mode on the **process**, not just node LSM state. |
| "`RuntimeDefault` is one standard profile identical across all runtimes." | Contents are decided by runtime/host and can vary across nodes and versions. |
| "With `deny /etc/shadow r,`, secrets cannot leak." | Secrets may reside in other paths, env vars, APIs, or readable volumes; manage secrets and app permissions. |
| "Complain mode prevents violations just like enforce." | Complain is mainly for observation; check rule semantics and switch to enforce after review. |
| "No denial logs means a perfect profile." | Policy may be overly broad, unconfined, auditing missing, or dangerous behavior still allowed. |
| "More wildcards are safer because fewer errors happen." | Broad wildcards widen permitted behavior, rendering policy meaningless. |
| "AppArmor replaces seccomp." | AppArmor limits behavior/resources per policy; seccomp filters syscalls—they complement each other. |
| "If AppArmor allows `r`, reading is guaranteed." | DAC, ACLs, mounts, and other LSMs can still block it. |
| "Localhost profiles live inside the image." | Profiles must be prepared/loaded on the host/node per AppArmor and supported runtime mechanisms. |
| "Updating YAML means the node enforces the new profile." | Must confirm the node loaded the right version, the Pod runs under it, and logs/behavior tests pass. |
| "To fix app errors, temporarily switch all production Pods to Unconfined." | Treats the symptom by removing a defense layer, raising risk; investigate and add narrow rules. |
| "AppArmor blocked a call, so no incident response is needed." | A denial is a signal; locate the behavior source, affected workloads, credentials, and related indicators. |

## 15. Detection, containment, and recovery playbook

Suppose monitoring detects `orders-api` attempting to read a sensitive file outside its behavior contract or trying to execute an unauthorized shell. Response steps:

1. **Record and preserve:** capture timestamp, node, namespace, Pod UID, container ID, image digest, profile/mode, AppArmor events, process tree, and app logs. Keep the loaded policy, includes, and build provenance to enable reproduction.
2. **Verify:** determine whether the event was a real enforce denial or an observation event in complain mode. Cross-check operation/path against business needs and recent changes.
3. **Scope:** find other Pods/containers using the same digest/profile, node, or dependencies. Check for secret/`hostPath` mounts, RBAC, and network egress that could widen impact.
4. **Contain as needed:** halt suspect rollouts/images, restrict networking, or replace Pods with verified artifacts in a clean environment; follow operational playbooks to avoid destroying evidence.
5. **Fix root cause:** if anomalous behavior, investigate source, dependencies, build/registry, runtime, and credentials; patch the app. If a policy false positive, add the exact minimal rule after review without mass switching to unconfined.
6. **Verify:** run functional and denial tests on a production-equivalent cluster/staging. Verify enforce mode, per-PID profiles, audit, and post-rollout behavior.
7. **Post-mortem:** update threat model, baseline profiles, CI/CD pipelines, node inventory, and policy review cadence on runtime/image changes; record response findings to track improvements.

**Never ignore missing evidence:** if logs lack depth to show whether an action succeeded, explicitly state that uncertainty rather than claiming "no intrusion occurred."

## 16. Checklist for evaluating an AppArmor-protected workload

- [ ] Check that AppArmor/LSM is actually enabled on **all nodes** eligible to run the workload.
- [ ] Verify the profile is **loaded** and in enforce mode on the node, not merely existing as a file under `/etc/apparmor.d`.
- [ ] Verify each Pod/container/init/sidecar uses the right profile and the runtime applied it.
- [ ] For `Localhost`, a consistent policy distribution mechanism exists and new autoscaled nodes are verified.
- [ ] For `RuntimeDefault`, policy scope and differences across runtimes/OSes/node pools are reviewed.
- [ ] File/exec/network/capability permissions derive from a behavior contract, avoiding unnecessary broad wildcards.
- [ ] Inspect includes/abstractions, exec transitions, and potential escapes from confinement.
- [ ] Keep non-root UID/GID, `allowPrivilegeEscalation: false`, minimal capabilities, seccomp, and read-only filesystems/mounts where appropriate.
- [ ] Secrets, service accounts, RBAC, and egress are restricted independently; AppArmor does not replace these controls.
- [ ] Include both **allowed** and **denied** tests covering startup, reload, log rotation, errors, shutdown, and dependency changes.
- [ ] Collect audit/journal logs with retention and correlation by node, namespace, Pod, image digest, profile, and timestamp.
- [ ] Never promote complain/unconfined into production to bypass an unclassified denial.
- [ ] All policy changes pass review, versioning, rollout, and auditable rollback.
- [ ] Maintain a playbook for suspicious denials linked to image/SBOM scans, registry provenance, and runtime monitoring.

## 17. Summary

**AppArmor is a kernel-level MAC policy bound to processes**, limiting the operations code inside a container can execute. Its real value comes from a profile that is **fit for purpose, matched to the runtime, and actively enforced**. Seeing AppArmor in a node's LSM list or a Pod's YAML is only one link in the chain of evidence.

Within the **DEVSECOPS_CONTAINER_SECURITY** module, AppArmor adds an essential protective layer after image build and distribution: even when an image has been vetted, an application bug or malicious component can still surface at runtime. Combining **proper UID/GID, minimal capabilities, seccomp, sound filesystems/volumes, Kubernetes policies, secret management, egress restrictions, and runtime auditing** reduces both likelihood and blast radius. When denials occur, investigate by **profile, operation, behavior source, and evidence** rather than disabling confinement.

## References for implementation verification

1. [AppArmor — Official Documentation](https://apparmor.net/): concepts, policies, kernel/user-space tooling, and versioned docs.
2. [AppArmor Wiki](https://gitlab.com/apparmor/apparmor/-/wikis/home): AppArmor ecosystem, profiles, and administration guides.
3. [Ubuntu — AppArmor](https://ubuntu.com/server/docs/security-apparmor): managing profiles, enforce/complain, auditing, and tools on Ubuntu.
4. [Docker — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): Docker Engine integration, `docker-default`, custom profiles.
5. [Kubernetes — AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/): configuring `appArmorProfile`, `RuntimeDefault`, `Localhost`, and testing.
6. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): deploying profiles alongside capabilities, seccomp, UID/GID.
7. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted and privilege policies.
8. [Linux kernel — AppArmor documentation](https://docs.kernel.org/admin-guide/LSM/apparmor.html): LSM foundations and kernel behavior.
9. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): layered container risk management.

> **Applicability limits:** AppArmor is a **Linux** mechanism; rule syntax and capabilities, default status, policy loading methods, and audit details depend on kernel, AppArmor version, distribution, container runtime, and Kubernetes. Verify policies in a production-equivalent environment and record versions/enforce status before concluding a workload is protected.
