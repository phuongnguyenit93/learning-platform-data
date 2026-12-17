# Combining seccomp, AppArmor, or SELinux with capabilities

A Linux container may have its own PID namespace, mount namespace, and root filesystem, yet processes still interact with the **node's Linux kernel** via system calls, filesystem access, sockets, devices, and other kernel interfaces. Dropping only the UID to non-root leaves some privileges grantable via Linux capabilities, mounts, workload identity, or runtime config. Enabling only seccomp still lets permitted syscalls access unintended resources. Having only AppArmor or SELinux still needs syscall filtering and privilege restrictions as complements.

This lesson belongs to the **Kernel security policies** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security from images, vulnerability scanning, SBOMs, and registries to secrets, Pods/Kubernetes, runtime monitoring, and incident response. The focus here is **combining seccomp, AppArmor, or SELinux with Linux capabilities** under defense-in-depth principles—knowing how to verify **intended policy**, **enforced policy**, and **actual effect**, rather than treating a single YAML field as complete proof of security.

> Practice scope: use authorized Linux/container/Kubernetes lab environments; prioritize reading metadata and testing policies with test workloads. Never disable production policies, enable `--privileged`, exploit kernels, or attempt node intrusion. Illustrative commands and manifests must be checked for compatibility with specific kernels, container runtimes, and Kubernetes versions before use.

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish **capabilities**, **seccomp**, **AppArmor**, **SELinux**, **DAC**, **namespaces**, and **cgroups**, and explain which boundary each protects.
2. Identify sensitive capabilities; understand `Effective`, `Permitted`, `Inheritable`, `Bounding`, and `Ambient` sets plus the role of `no_new_privs`.
3. Describe how seccomp filters system calls by syscall number/inspectable arguments; distinguish `RuntimeDefault`, `Localhost`, `Unconfined`, and filter limitations.
4. Distinguish the policy model of AppArmor (process-bound profiles and path/resource access rules) from SELinux (security labels and type enforcement), including enforce/complain/permissive states.
5. Configure and verify protection layers in Docker/Kubernetes; diagnose missing profiles, missing kernel support, admission gaps, or workload compatibility failures.
6. Build a threat model and safe rollout plan with auditing, functional tests, exception ownership, and rollback procedures.

## 1. Defense map: which mechanism controls what?

To evaluate a process action, ask **who performs it**, **which resource it affects**, **which syscall is used**, and **which check layers trigger**.

| Mechanism | Primary control target | Useful example | Does not solve by itself |
| --- | --- | --- | --- |
| **UID/GID, file permissions, ACLs (DAC)** | Access based on owner/group/mode/ACL | Non-root cannot read another user's `0600` file | Restricting all syscalls or curbing API abuse |
| **Linux capabilities** | Subdivides privileges traditionally tied to root | Drop `CAP_NET_ADMIN` when app does not administer networking | Full filesystem access or off-host service rights |
| **Seccomp** | Filters system calls and certain arguments under kernel-supported conditions | Prevent `mount` or syscalls an app rarely needs | Read/write permissions of permitted syscalls |
| **AppArmor** | Mandatory process policy via profiles, many path- and operation-based rules | Limit file/process/network paths per profile | Replacing all syscall filters or controlling app logic |
| **SELinux** | Mandatory access control via labels/contexts, type enforcement, and policy | Container-type process accesses only allowed object types | Replacing resource limits, user auth, or seccomp |
| **Namespaces** | Scoped view of certain resources: PID, mount, net, user... | Container has isolated network namespace | Stopping processes from abusing mounted sockets to reach host |
| **Cgroups** | Accounting, prioritization, and limits on CPU/memory/PIDs/I/O... | Limit memory usage or excessive task spawning | Secret reads, network/API permissions, or path access |
| **Admission/RBAC** | Who can create workloads and which configs are allowed | Reject privileged Pods or those lacking suitable seccomp | Kernel enforcement if nodes/runtimes misapply policies |

**Defense in depth:** capabilities govern *required privileges*, seccomp governs *kernel entry points*, AppArmor/SELinux govern *object/resource access*, and Pod policies govern *who may request those settings*. These checks do not necessarily occur in one fixed or identical order for every syscall; the kernel has varied hooks and conditions.

~~~mermaid
flowchart TB
    A["Process inside container"]
    I["UID / GID / user namespace"]
    C["Capabilities and no_new_privs"]
    S["Seccomp: syscall and arguments"]
    L["LSM: AppArmor or SELinux"]
    K["Linux kernel + host resources"]
    A --> I
    I --> C
    C --> S
    S --> L
    L --> K
    P["OCI runtime / Pod policy"] -. "configures layers" .-> I
    P -.-> C
    P -.-> S
    P -.-> L
~~~

This diagram is a mental model of **check layers**, not an exact depiction of hook ordering across all operations. An action succeeds only when passing all applicable checks. Enabling one mechanism does not imply every other mechanism is active.

### 1.1. A scenario illustrating coordination

A web application needs to bind port 8080, read config files in `/app/config`, and log to stdout; it has no need to mount filesystems, configure network interfaces, read node files, or spawn shells in production.

- **Capabilities:** do not grant `CAP_SYS_ADMIN` or `CAP_NET_ADMIN`; drop all capabilities if functionality and runtime allow.
- **Seccomp:** apply a runtime default profile or tested custom profile, restricting syscalls that do not serve the application.
- **AppArmor/SELinux:** bind the process to a policy controlling permitted files, resources, and behaviors, with explicit documented exceptions if needed.
- **Namespaces and mounts:** isolate views appropriately, mount no unneeded host sockets/`hostPath`, and use a read-only rootfs where compatible.
- **RBAC/admission:** prevent deployers from accidentally enabling `privileged`/`Unconfined` or stripping all policies.

If the application has a vulnerability and an actor controls execution flow, **each layer can curb subsequent actions**. No single layer proves the app itself is bug-free or that sensitive data is inherently safe.

## 2. Linux capabilities: subdivided kernel privileges

On Linux, "root" is not a single monolithic privilege. Linux capabilities split distinct privilege groups, allowing a process to hold specific privileges rather than all of them. Which capabilities are needed depends on workload, kernel, runtime, user namespaces, and complementary controls.

### 2.1. Capabilities requiring special scrutiny

| Capability | Associated ability | Question when granting to a container |
| --- | --- | --- |
| `CAP_SYS_ADMIN` | Broad administrative ops, including many mount/namespace actions | Is this sweeping power truly needed; can it be isolated? |
| `CAP_NET_ADMIN` | Network/interface/routing admin within matching namespace | Why does a non-network-agent app need to alter networking? |
| `CAP_SYS_PTRACE` | Certain debug/inspection abilities over other processes per kernel checks | Which processes' sensitive info could be exposed? |
| `CAP_DAC_OVERRIDE` | Bypasses certain file DAC checks | Why are non-root/ACLs insufficient? |
| `CAP_DAC_READ_SEARCH` | Bypasses certain file read/search checks | Risk of exposing out-of-scope files? |
| `CAP_MKNOD` | Creates device nodes under allowed conditions | Do device policies and driver permissions constrain it? |
| `CAP_SYS_MODULE` | Loads/unloads kernel modules where applicable | Why should a workload affect the node's shared kernel? |
| `CAP_SYS_TIME` | Modifies system time per kernel checks | Could this impact logging, protocols, or sibling workloads? |
| `CAP_NET_RAW` | Uses raw/packet sockets under kernel conditions | Does the app need low-level networking or just standard HTTP? |
| `CAP_NET_BIND_SERVICE` | Binds Internet ports below 1024 where applicable | Can it listen on a high port or sit behind Service/Ingress? |
| `CAP_SETUID` / `CAP_SETGID` | Certain UID/GID switching operations | Could this open privilege escalation or access other groups' files? |
| `CAP_BPF` / `CAP_PERFMON` | BPF/performance ops depending on kernel | Needed only by system agents? Are special kernel guards in place? |

**Version caveat:** certain capabilities appear only in newer kernels; privilege boundaries can evolve across kernel releases. This table guides threat modeling and does not replace kernel documentation for your operating environment.

### 2.2. Five capability sets in a process

`/proc/<pid>/status` exposes capability fields:

| Field | Practical meaning |
| --- | --- |
| `CapEff` — Effective | Capabilities currently used when the kernel performs matching privilege checks |
| `CapPrm` — Permitted | Ceiling of capabilities the process may promote to Effective per state transition rules |
| `CapInh` — Inheritable | Participates in passing capabilities across `execve` under matching conditions |
| `CapBnd` — Bounding | Caps which capabilities the process and subsequent programs can acquire through certain paths |
| `CapAmb` — Ambient | Preserves capabilities across executing unprivileged binaries per kernel rules |

You cannot conclude a process has "no privileges at all" simply because `CapEff` is 0 at inspection time. Check the remaining sets, whether executables carry file capabilities/setuid, whether `no_new_privs` is enabled, user namespaces, and LSM.

Example **read-only** metadata inspection:

~~~sh
grep -E '^(Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp|Seccomp_filters):' \
  /proc/self/status
~~~

`CapEff` and related `Cap*` fields appear as **hexadecimal bitmasks**, not human-readable names. To decode them, use `capsh --decode=<hex>` when available or consult the kernel's capability bit mapping. Never use bitmasks copied from another container to draw conclusions about the investigated process.

### 2.3. `no_new_privs`: blocking certain privilege gains on exec

The kernel `no_new_privs` flag ensures future `execve` calls cannot grant new privileges via kernel-defined mechanisms (such as setuid or file capabilities where applicable). In containers, Docker offers `--security-opt no-new-privileges` and Kubernetes provides `allowPrivilegeEscalation: false` to request corresponding behavior.

**Limitations:** `no_new_privs` does not revoke privileges a process already holds, does not eliminate all syscalls, and does not govern registry, cloud API, or provisioned secret access. In Kubernetes, `allowPrivilegeEscalation: false` maps to this flag where applicable; special container modes like `privileged` or `CAP_SYS_ADMIN` may behave differently than users expect. Always verify **live process state and actual privileges**, not just a YAML field.

### 2.4. Combining capability drops with policies

Example:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
~~~

This shrinks the container's Linux privilege surface. If a workload genuinely needs to bind low ports where no alternative exists, a specific capability like `NET_BIND_SERVICE` can be evaluated rather than opening everything—though most apps can run on ports above 1024 behind a Service/Ingress without needing this capability.

**Rule for exceptions:** grant privileges from verified functional needs, test compatibility, record rationale/owner, and monitor changes. Never enable `CAP_SYS_ADMIN` to "fix a permission denied error" before isolating whether the cause lies in DAC, mounts, seccomp, or LSM.

## 3. Seccomp: shrinking the kernel system call surface

**Secure computing (seccomp)** enables applying filters to syscalls executed by a process. In filter mode, seccomp uses kernel-validated BPF programs to inspect syscall number, architecture, and certain argument values, selecting an action per policy. It helps restrict entry points to kernel functionality unneeded by the workload.

### 3.1. What seccomp controls and does not control

| Applicable | Limitations |
| --- | --- |
| Block/log syscalls by syscall number and kernel-supported argument conditions | Cannot fully understand file path semantics like an LSM |
| Shrink surface of mount, namespace, process, or kernel-admin syscalls when unneeded | Allowed syscalls can still be abused if app logic is buggy or permissions are too wide |
| Apply `ERRNO`, `KILL_PROCESS`, `TRAP`, `LOG`, or other actions per kernel/profile | Does not replace dropping capabilities, network isolation, secret protection, or filesystem controls |
| Use runtime-supplied default or approved custom profiles | Default profiles differ across runtimes/versions; never guarantee identical lists |

Do not build a "denylist of a few dangerous syscalls" and claim full kernel protection. Seccomp **is not designed to arbitrarily parse userspace pointer contents after check time**, and applications can switch to new syscalls as libraries/kernels evolve. Profiles need an update and verification strategy.

### 3.2. Three common configuration levels in Kubernetes

| `seccompProfile.type` | Meaning | Usage recommendation |
| --- | --- | --- |
| `RuntimeDefault` | Uses the default seccomp profile provided by the container runtime | Suitable starting point for most normal workloads where supported |
| `Localhost` | Uses a custom profile placed on the **node** at the corresponding path | When precise needs, profile distribution/review workflows, and node management exist |
| `Unconfined` | Applies no seccomp filter profile to the container via this setting | Avoid for normal workloads; exceptions must be explicitly reviewed |

`RuntimeDefault` **does not mean an immutable rule set on every node**: containerd, CRI-O, Docker, runtime versions, and settings can differ. Nor does OS support guarantee the entire cluster enables seccomp by default; check live process status and Pod configs.

### 3.3. Seccomp actions on syscall denial

A profile may return `EPERM`/`ENOSYS` or another errno via `ERRNO`; trigger `SIGSYS` or terminate the process under other actions; or log/notify in certain profile types. Hence application failures do not always print "seccomp denied."

During investigation, combine:

1. Application logs and the failing syscall/operation.
2. `Seccomp` / `Seccomp_filters` state in `/proc/<pid>/status` when kernel-supported.
3. The profile actually applied by the runtime to that **specific container**.
4. Kernel audit or authorized telemetry; beware missing logs if collection is off or the profile does not log.
5. LSM, DAC, and capability policies: the same `EPERM` can stem from multiple layers, so do not jump to blaming seccomp.

### 3.4. Customizing seccomp must be workload-driven

Safe design starts from the **known behavior set of the application**, tested in representative environments with regression monitoring. For example, a language runtime may alter which syscalls it uses for threads, process metadata, or memory management across updates. Over-tightening without testing can break startup or rare execution paths.

Never derive a profile from one short run: test startup, shutdown, signal handling, peak load, networking, logging, authorized debugging, library upgrades, and recovery flows.

## 4. AppArmor: process profiles and resource access

**AppArmor** is a Linux Security Module (LSM) enforcing **Mandatory Access Control (MAC)** through profiles attached to programs/processes. Profiles typically specify path-based file permissions, subprocess execution rules, networking, and other permissions depending on kernel/AppArmor version.

### 4.1. States to distinguish

| State | Meaning |
| --- | --- |
| **Enforce** | Enforces deny/allow rules for profile-governed accesses |
| **Complain** | Primarily logs policy-violating accesses to aid profile development rather than enforcing denials |
| **Unconfined** | Process is not restricted by an AppArmor profile in enforcing fashion |

To claim "AppArmor protects the container," verify **the host has AppArmor enabled**, **the profile is present/loaded**, **the exact process carries the right profile**, and **the profile is in enforce mode** with suitable rules. Seeing `apparmor-utils` on a node or a profile name in documentation is insufficient.

### 4.2. Example AppArmor profile — purely for reading structure

This illustration is **not a complete production profile**:

~~~apparmor
# Pseudoprofile to study the concept; do not load directly into production.
# Includes, ABI, exec rules, and libraries require verification.
profile example-api flags=(attach_disconnected) {
  # Sample read restriction for configuration.
  /app/config/** r,
  # Allow writing app temporary files.
  /tmp/** rw,
  # Additional rules needed for runtime, DNS, logs, signals,
  # networking, exec, and actual app behavior.
}
~~~

A real profile needs includes or rules for the dynamic loader, libraries, runtime, DNS, logs, kernel resources, and exec/signal behaviors. **Do not treat the snippet above as "allow all except two paths"**: default semantics and rule support depend on AppArmor version. Use profile development tooling on lab nodes, test, review, and roll out cleanly.

### 4.3. Limitations of path-based controls

Paths and mount namespaces must be analyzed together. A host file can be bind-mounted at another path inside the container; a directory can be masked by a volume; policies may use varying match rules. AppArmor also carries specific constraints for exec transitions, file capabilities, mounts, signals, and networking.

Therefore, a profile checking only `/app/config/**` cannot alone prove contained data cannot leak. If the app holds legitimate read rights to secrets and open egress, data can still leave the system via permitted interfaces.

### 4.4. Developing and deploying profiles in practice

Profile creation typically involves: documenting app functions; drafting minimal rules; observing denied accesses in test environments; tuning needed rules one by one; switching to enforce and re-running functional paths; reviewing the profile version before node rollout. Never make a profile "maximally wide" just to keep the app running, as that nullifies LSM risk reduction.

AppArmor operates independently of seccomp, yet **neither replaces the other**. AppArmor allowing a syscall does not mean seccomp allows it; seccomp allowing `openat` does not mean AppArmor allows opening every path.

## 5. SELinux: type enforcement and security labels

**SELinux** is an LSM enforcing MAC using **security contexts/labels** on processes and objects (files, directories, sockets, etc.) alongside policy rules. Rather than relying mainly on path strings, SELinux evaluates object security identities; container hosts frequently use types such as `container_t` and container data file types, depending on policy/distro.

### 5.1. Components of a security context

An SELinux context is typically written as:

~~~text
user:role:type:level
~~~

Illustrative example string (not fixed across every host):

~~~text
system_u:system_r:container_t:s0:c123,c456
~~~

- **SELinux user** and **role**: identity and role scope per policy.
- **Type/domain**: critical attribute in **Type Enforcement**; policy governs which process domain may act on which object type.
- **Level/category**: can partition data across containers when MCS/MLS is configured and the runtime assigns isolated labels.

Do not hardcode example MCS categories across multiple Pods. Proper labeling depends on runtime, policy, storage, and node SELinux management. Two containers with distinct MCS categories can be blocked from sharing files even when Unix mode bits permit access; conversely, depending on configuration and policy, a legitimately shared volume may require appropriate shared labeling.

### 5.2. Three SELinux states

| State | Behavior |
| --- | --- |
| **Enforcing** | SELinux rules are enforced; policy-disallowed actions can be denied and audited |
| **Permissive** | Does not deny per SELinux policy in permissive mode; typically logs audit events for diagnosis |
| **Disabled** | SELinux does not enforce under this mode |

Verify via `getenforce` or equivalent tools **on an authorized Linux node**; host/LSM state, process labels, and policies all matter. Kubernetes cannot ensure SELinux is "enforced" merely because a manifest contains `seLinuxOptions`.

### 5.3. Why volume relabeling matters

When a container accesses a host directory or volume on an SELinux-enabled host, mode/UID/GID may all be valid while SELinux still denies access because the **object label does not match the process label**. This is MAC enforcement, not a "permission bug" fixable with `chmod 777`.

For instance, a host directory carries a context meant for another service. Mounting it into a container and granting DAC read permissions does not make SELinux policy accept it. The right fix considers **labeling/volume mechanisms supported by the runtime or storage driver**, data ownership, and whether sharing is safe; never randomly apply sensitive types or categories just to force container access.

In Docker workflows supporting SELinux, bind mounts provide relabel flags such as `:z` or `:Z` with distinct shared vs. private semantics. These flags can **alter source file labels on the host**, impacting other apps, so use them only when mechanics and environment runtime docs are understood. Kubernetes/CSI manages SELinux labeling per version and plugin; never assume Docker `:z`/`:Z` translates verbatim into Kubernetes YAML.

### 5.4. AppArmor or SELinux?

| Criterion | AppArmor | SELinux |
| --- | --- | --- |
| Focus | Process profiles, heavily path/resource rules | Contexts/labels, type enforcement, and policy |
| Process binding | AppArmor profile/attachment | SELinux domain/type and level |
| File access | Profile rules and paths per AppArmor semantics | Process label ↔ file/object label relation per policy |
| Operations | Load profile, check enforce/complain, update profile | Maintain policy, label objects, check enforcing/permissive |
| Common errors | Profile missing rule for valid path/exec/signal | File/volume carries unexpected label or policy lacks allowance |
| Selection | Driven by OS, runtime, policy, and operational expertise | Driven by OS, runtime, policy, and operational expertise |

**Never treat AppArmor and SELinux as interchangeable profiles swappable with one line of YAML.** Each ecosystem requires distinct policies, tools, logs, and operational workflows. Some Linux kernels support multiple LSMs via configuration, though simultaneous activation of specific LSMs depends on kernel, distro, and LSM stacking setup; never assume AppArmor and SELinux run together by default.

## 6. How all three layers coordinate on a concrete action

Suppose a container process tries a kernel administrative operation or opens a file:

| Hypothetical action | Potentially relevant capability | How seccomp relates | How AppArmor/SELinux relates |
| --- | --- | --- | --- |
| Calling `mount()` to alter mounts | Often involves `CAP_SYS_ADMIN` in matching context | Can block syscall or recognized conditions | Can restrict mount operations per policy/profile |
| Opening readable config file | Usually needs DAC/ACL; not necessarily capabilities | Often permits general file open/read syscalls | Can allow only exact path or object label |
| Creating raw socket | May need `CAP_NET_RAW` depending on socket type | Can block socket syscall per criteria | Can govern network/access type per LSM/profile |
| Modifying network interface | May need `CAP_NET_ADMIN` in matching namespace | Kernel interface syscalls may be blocked | Can apply MAC rules to networking and resources |
| Calling `ptrace` on another process | May need `CAP_SYS_PTRACE` and other checks | Can block `ptrace` syscall | Can govern ptrace permissions across domains/profiles |
| Writing to a Secret volume | Depends on UID/GID/ACL and mounts; usually no cap needed | Write syscalls likely permitted for other uses | LSM can restrict path/label; read-only mount also blocks |

**Important:** the same action can pass through multiple syscalls, drivers, or intermediary APIs; this table is a reasoning aid, not an exact kernel specification across all versions. Nor can you claim a syscall was denied by seccomp without evidence: DAC, LSM, or kernel privileges can reject earlier or later at different hooks.

### 6.1. Example of layered controls

An `orders-api` application has no need to mount or access the host filesystem:

1. **Drop `CAP_SYS_ADMIN` and unneeded capabilities:** prevents many privileged operations from completing.
2. **Apply `RuntimeDefault` seccomp:** cuts syscalls rarely needed by the workload, even under control-flow hijack.
3. **Enforce AppArmor or SELinux:** constrains which files, processes, or objects the app can interact with; requires matching live profiles/labels.
4. **Mount rootfs read-only and mount no runtime socket:** trims filesystem surface and host control paths without replacing MAC.
5. **Restrict ServiceAccount, secrets, and egress:** protects assets the app can legitimately read via APIs/business logic—beyond what seccomp alone handles.

If one control fails, remaining layers can still limit impact. However, **defense in depth never implies zero risk**: application logic flaws or overly broad legitimate permissions can still leak data.

## 7. Designing Kubernetes Pods under least privilege

Kubernetes creates workloads via API, admission, kubelet, and container runtime. Hence Pod configuration expresses **security intent**, whereas actual effectiveness depends on **node kernel, LSM, runtime, profiles, and enforcement mechanisms**. Never assume "declaring `securityContext` means every node enforces identically."

### 7.1. Illustrative manifest combining capabilities + seccomp + AppArmor

Example for an HTTP app needing no node admin privileges, no Kubernetes API calls, and writing temp data only inside a provisioned mount. Image and namespace are illustrative, not production artifacts.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-composition-demo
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
      image: registry.example.test/training/http-api:demo
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        appArmorProfile:
          type: RuntimeDefault
      ports:
        - containerPort: 8080
      volumeMounts:
        - name: tmp
          mountPath: /tmp
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: tmp
      emptyDir:
        medium: Memory
        sizeLimit: 32Mi
~~~

**Layer-by-layer explanation:**

| Field | Meaning | What to verify |
| --- | --- | --- |
| `runAsNonRoot`, `runAsUser` | Process runs with non-root UID per config | Are image/binary and mount permissions compatible? |
| `capabilities.drop: ["ALL"]` | Drops capabilities from container's default set | Does any component need an approved specific capability? |
| `allowPrivilegeEscalation: false` | Requests preventing privilege gains on exec within scope | Check process `NoNewPrivs`; any privileged exceptions? |
| `seccompProfile: RuntimeDefault` | Selects runtime's default profile | Supported by runtime/node, applied to which processes? |
| `appArmorProfile: RuntimeDefault` | Requests runtime's default AppArmor profile where API/node support it | Is AppArmor enabled on node and profile enforcing? |
| `readOnlyRootFilesystem: true` | Requires read-only rootfs | `/tmp` is an explicitly writable mount; does app write elsewhere? |
| `automountServiceAccountToken: false` | Avoids auto-mounting K8s API token if unneeded | Are any other secrets/API identities provisioned? |
| Requests/limits | Sizes and caps certain resources | Do cgroups/nodes enforce limits; any performance impact? |

**Compatibility limits:** the structured `appArmorProfile` field exists only on Kubernetes versions supporting that API; earlier versions used legacy AppArmor annotations per version docs—do not copy blindly across clusters. Pods may be rejected or fail to run on nodes lacking support for the requested profile; verify support prior to deployment. Depending on environment, organizations may run **SELinux instead of AppArmor** as primary MAC.

Do not configure both AppArmor and SELinux policies simultaneously just to "turn everything on" when the platform does not support it. **Choose the active LSM on the node**, pair it with seccomp and capabilities, and enforce via admission/policies.

### 7.2. Coordinating SELinux on a supported node

On Linux hosts running SELinux enforcing with maintained container policy, the runtime can automatically assign appropriate **process labels** and **volume labels**. Explicitly declaring `seLinuxOptions` on every Pod is not always necessary.

Example generic security snippet **without hardcoding SELinux contexts**:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
    # Let the runtime assign SELinux labels per node policy.
    # Use seLinuxOptions only with clear design and ownership.
  containers:
    - name: app
      image: registry.example.test/training/app:demo
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

This is an excerpt, **not a complete Pod manifest**. Concluding SELinux is effective requires confirming the node is `Enforcing`, inspecting the container process domain/label, and checking accessible volume/object labels. On systems without SELinux enabled, this YAML **does not turn SELinux on**.

Manually setting `seLinuxOptions.type` or `level` may be needed in rare specialized cases, yet wrong values can break Pods or inadvertently weaken data isolation. Avoid hardcoding arbitrary types/levels; follow platform workflows and collaborate with storage/cluster teams to verify labeling.

### 7.3. When `Localhost` profiles are needed

Custom profiles are deliberate exceptions:

~~~yaml
# Excerpt inside container securityContext:
seccompProfile:
  type: Localhost
  localhostProfile: profiles/http-api-seccomp.json
appArmorProfile:
  type: Localhost
  localhostProfile: profiles/http-api-apparmor
~~~

Filenames are **hypothetical**. Seccomp profiles must be placed where kubelet/runtime expects them on **every eligible node**, typically relative to the managed seccomp profile directory. AppArmor `Localhost` requires the matching profile to **already be loaded on the node**, with names/paths following your Kubernetes version's semantics. Never treat a profile existing in Git or named in a Pod as proof it exists on nodes.

Proper operational workflow:

1. Manage profiles as versioned, reviewed, owned artifacts with a distribution process.
2. Allow the scheduler to place Pods only onto properly prepared nodes; account for new nodes and rollbacks.
3. Use test-environment audits/logs to add functionally required rules, never widening everything just to "make it run."
4. Test startup, shutdown, load behavior, and infrequent business paths.
5. Verify the runtime applied the right profile, watch denial events, and maintain controlled rollback.

### 7.4. Pod Security Standards and admission

Kubernetes Pod Security Standards **Restricted** level imposes multiple Linux security context requirements, including constraints on capabilities, `allowPrivilegeEscalation`, seccomp, and permitted AppArmor/SELinux selections per policy version. Baseline and exemptions serve different goals.

**Distinguish three modes:** Kubernetes namespaces use `enforce`, `audit`, or `warn` labels; they do not all reject Pods equally. Policies may merely warn without blocking. Organizational policies may require additions to **mandate `RuntimeDefault`**, block `hostPath`/sockets, and restrict who can request `privileged`.

Admission also cannot replace runtime checks: if real containers fail to receive filters/labels due to node config, a "clean" Pod YAML still fails to prove effectiveness. Always link **API → admission → kubelet/CRI → process**.

## 8. Docker/OCI: runtime-layer configuration

When running containers directly via Docker or another OCI-compliant engine, the runtime builds namespaces, mounts, process credentials, capabilities, seccomp, and LSM profiles per configuration. CLI flags differ from Kubernetes APIs, yet coordination principles remain identical.

### 8.1. Least-privilege Docker demo

The following command is for an **isolated lab**, simply printing status and holding a shell briefly. Images should come from trusted sources and pin digests per policy; never treat mutable tags as provenance.

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  alpine:3.21 \
  sh -c 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

This command **does not explicitly set AppArmor/SELinux**: the engine may attach a default profile if the node supports it, or behave differently. To observe LSM enforcement, read the actual process profile/label rather than inferring from using Docker.

To request a specific AppArmor profile already installed and loaded on the node, Docker supports `--security-opt apparmor=<profile-name>` where supported. For SELinux, Docker supports label configuration, though you should never copy labels from another container or disable `label` just to clear access errors. Custom seccomp can use `--security-opt seccomp=<profile-path>` when valid and runtime-supported. These are **operational choices requiring approval**, not commands learners must blindly run.

### 8.2. Never assume "default profiles" are immutable

- Runtimes can update default seccomp across versions, engines, or distros.
- Default AppArmor names (e.g., `docker-default` on certain Docker Linux setups) are not guaranteed identical everywhere.
- SELinux policies/labels depend on node OS, runtime, and volumes.
- `--privileged` in Docker broadly opens capabilities, devices, and relaxes runtime/LSM guards depending on engine; treat it as a privileged exception.
- Rootless containers reduce daemon/process authority over the host, yet still require seccomp, LSM, mount/secret policies, and identity controls.

A runtime or kernel upgrade can make a **profile incompatible** or alter enforcement. Profiles therefore require lifecycle maintenance like any critical infrastructure config.

## 9. Observing policies applied to a process

To prove layers are active, inspect the **target process**. In a multi-process container, a debug shell's attributes do not always match the application process's attributes.

### 9.1. Reading `/proc` inside a container

~~~sh
# Status fields of PID 1; requires no admin privileges.
grep -E '^(Name|Pid|Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp|Seccomp_filters):' \
  /proc/1/status

# Kernel-perspective profile/label when path and permissions allow.
if [ -r /proc/1/attr/current ]; then
  cat /proc/1/attr/current
else
  echo "Unable to read process LSM attr/current"
fi

# Check user namespace mapping when interpreting UID/capabilities.
cat /proc/1/uid_map
cat /proc/1/gid_map
~~~

**Common interpretations:**

| Observed value | What it supports | What cannot yet be concluded |
| --- | --- | --- |
| `Seccomp: 2` | Process is in seccomp filter mode | Which exact syscalls the filter blocks, or whether it is strong enough |
| `Seccomp: 0` | Process has no seccomp filter per read state | Whether other layers are active and overall risk level |
| `NoNewPrivs: 1` | `no-new-privs` flag is active on process | No remaining capabilities/secrets/API rights |
| `CapEff: 000...` | Effective capability bitmask at observation time | Other sets, file caps, user namespaces, or MAC rights |
| `/proc/1/attr/current` shows profile name or context | LSM info attached to process | Is host LSM enforcing? Is it the exact intended profile? |

`/proc/<pid>/attr/current` formats differ between AppArmor and SELinux; AppArmor typically prints profile name plus state like `(enforce)` or `(complain)` when supported, while SELinux prints the security context. Missing/empty/unreadable output does not prove "all LSMs are off," as read permissions, procfs mounts, kernels, or runtimes vary.

### 9.2. Observing Linux host state when authorized

On an **authorized lab node**, no config edits are needed to check:

~~~bash
# LSMs enabled by the kernel, if readable.
cat /sys/kernel/security/lsm

# AppArmor: utility exists only on appropriately configured nodes.
aa-status

# SELinux: tool/mode depends on distro.
getenforce

# Read-only current process context if supported by tooling.
id -Z
~~~

Commands target **different environments**: do not expect both `aa-status` and `getenforce` on the same node. `/sys/kernel/security/lsm` may be unmounted or read-restricted. If access is missing, note the observation limit; never turn on privileged mode or modify production systems just for an exercise.

### 9.3. Read-only Kubernetes metadata inspection

In an authorized `lab` namespace:

~~~bash
# Identify the exact Pod and container before inspecting.
kubectl -n lab get pods -o wide

# Retrieve only declared Pod-level seccomp profile.
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'

# Read one container's securityContext by name, avoiding printing env/Secrets.
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{.spec.containers[?(@.name=="api")].securityContext}{"\n"}'

# Namespace Pod Security Admission labels, if present.
kubectl get namespace lab --show-labels
~~~

Replace `POD_LAB` and container `api` with real objects in an authorized environment. `securityContext` reflects **intent and post-admission API state**, not the full profile on the node. An empty field does not automatically mean `Unconfined`; the runtime may apply a default. Conversely, `RuntimeDefault` in YAML does not replace proof that the process actually has a filter.

### 9.4. Cross-checking three evidence layers

| Evidence layer | What to inspect | Example gap |
| --- | --- | --- |
| **Intent** | Git manifests, Helm policies, Pod specs, exception records | Operator thinks new profile is active while old template persists |
| **Execution capability** | Kernel seccomp/LSM support; profile loaded on node; runtime can apply | Node missing `Localhost` profile or LSM not Enforcing |
| **Running state** | `/proc/1/status`, `attr/current`, runtime metadata, audits | Wrong container's process inspected; profile failed to attach |

Claiming **"policy is enforced"** requires connecting all three layers for the exact workload, node, and timestamp.

## 10. Analyzing attack paths when one protection layer is missing

These scenarios are **conditional hypotheses**, not reports of real intrusions. The goal is spotting where broad configs let an app flaw spill onto the container or node.

### 10.1. Scenario A — Compromised app attempts kernel abuse

**Context:** an API accepts untrusted files and has an input-parsing flaw. The process runs as UID 0 inside the container, seccomp is `Unconfined`, and unneeded capabilities remain.

- **Entry point:** external actor-controlled file or request.
- **Conditions to verify:** app bug allows controlling process execution; kernel actually accepts relevant syscalls/capabilities; LSM/mounts permit subsequent steps.
- **Affected assets:** app data, sensitive mounts, process integrity, and potentially the node if matching privilege paths/flaws exist.
- **Evidence:** app input/paths, `CapEff/CapBnd`, `NoNewPrivs`, `Seccomp`, AppArmor/SELinux context, mounts/host sockets, kernel/runtime patch level.
- **Mitigation:** fix app bug, run non-root, drop capabilities, enable proper seccomp, enforce LSM, trim mounts/egress, and monitor runtime.

Never assume `Unconfined` or UID 0 **automatically enables container escape**; actual risk depends on every condition along the attack path.

### 10.2. Scenario B — Seccomp blocks syscalls yet secrets still leak

**Context:** Pod runs `RuntimeDefault` seccomp and drops capabilities, yet has access to a Secret volume. The app has an authorization flaw on a config-download endpoint.

- **Entry point:** business endpoint reachable over the network.
- **Conditions:** process legitimately reads the secret; app flaw leaks content; egress or HTTP response carries data out.
- **Consequence:** token/secret exposure even while kernel policies work as designed.
- **Additional controls needed:** secret scoping, RBAC/workload identity, token lifecycle management, output/egress limits, patch flaw, keep secrets out of logs, rotate/revoke on leak.

This exemplifies the rule: **seccomp governs syscalls, not the business intent of reading and transmitting data over permitted syscalls**.

### 10.3. Scenario C — SELinux label failure on a volume

**Context:** workload moves onto a node with SELinux enforcing; PVC Unix UID/GID and mode look right, yet the app cannot open files.

- **Observation:** file access error post-rollout; `getenforce` is enforcing on node; audit holds matching AVC events (if collected).
- **Hypothesis:** SELinux object label mismatches process domain/MCS category or runtime/CSI policy.
- **Additional evidence needed:** process context, object context, mount source, storage driver, policy, failure timestamp.
- **Handling:** coordinate with SELinux/storage admins, use supported labeling mechanics, test on representative nodes; do not rush to `chmod 777` or host-wide permissive mode.

**Never treat the first AVC as proof an allow rule is needed.** An AVC might mean the app is attempting access it genuinely should not have.

### 10.4. Scenario D — AppArmor profile switched to complain "to ship on time"

**Context:** a new app hits errors under AppArmor enforce; the team flips the profile to complain and forgets to switch back.

- **Condition:** profile remains attached yet in complain mode; actions denied under enforce are no longer blocked identically.
- **Risk:** ops assumes MAC is active because the process has a profile name and logs, yet the control does not block policy violations.
- **Evidence:** `aa-status` or profile status, `/proc/<pid>/attr/current`, audit logs, exception approval date.
- **Mitigation:** develop profiles on lab nodes, capture valid denies, switch back to enforce after testing, auto-detect prolonged complain exceptions.

Complain mode is a valuable **diagnostic tool**, not a final hardening outcome.

### 10.5. Scenario E — Privileged container undermines protection layers

**Context:** an agent receives `privileged: true` to clear mount errors while the manifest still specifies `RuntimeDefault` and `allowPrivilegeEscalation: false`.

- **Risk:** privileged mode heavily alters capabilities/devices/LSM and other guards; effective field semantics depend on runtime/kernel.
- **Conditions to verify:** which controls actually remain active on the live process, which sockets/host namespaces are shared, which admin duties the agent needs.
- **Mitigation:** replace with minimal scoped permissions and mounts, isolate privileged agents onto dedicated admin node pools when truly needed, tie exceptions to owner and expiry, monitor audits.

**Never assume** `allowPrivilegeEscalation: false` rescues every privileged Pod, nor that every engine disables controls identically. Verifying runtime execution is mandatory.

### 10.6. Scenario F — Localhost profile exists on only part of the nodes

**Context:** Pod uses `Localhost` seccomp. Some nodes hold the new profile revision, while others hold an old revision or none at all.

- **Symptoms:** identical manifests fail startup, behave differently, or fail only when scheduled onto specific nodes.
- **Hypothesized cause:** unsynchronized profile lifecycle across nodes, differing kernel/runtime versions, or wrong path reference.
- **Evidence:** node placement, kubelet events, profile hashes/versions, and node loading capability.
- **Mitigation:** versioned profile releases, pre-rollout sync checks, schedule Pods only to compatible nodes, canary/rollback, and drift alerting.

Because seccomp/LSM sit at the node boundary, **fleet-wide configuration consistency** is integral to DevSecOps, not just Git YAML reviews.

## 11. Resolving `permission denied` without breaking policies

`EPERM` or `EACCES` errors can arise from DAC, capabilities, seccomp, AppArmor, SELinux, read-only mounts, user namespaces, or app API permissions. Flipping to `privileged`/`Unconfined` may hide the symptom without **identifying the cause**, opening severe attack surfaces.

### 11.1. Diagnostic tree

~~~mermaid
flowchart TD
    A["Operation denied"]
    B["Identify syscall/path/API and timestamp"]
    C{"Matching seccomp/LSM audit?"}
    D["Inspect rule/profile and enforce status"]
    E["Inspect UID/GID, mode/ACL, mounts, capabilities"]
    F["Correlate on exact node/runtime and process"]
    G{"Is operation genuinely required for business logic?"}
    H["Keep denial; fix app or eliminate need"]
    I["Scope minimal exception and re-test"]
    A --> B
    B --> C
    C -->|Yes| D
    C -->|No or uncollected| E
    D --> F
    E --> F
    F --> G
    G -->|No| H
    G -->|Yes| I
~~~

**Concrete workflow:**

1. Pinpoint the failing **operation** (file read, port bind, thread spawn, mount, device access, Kubernetes API call)—never just "permission denied."
2. Record **container, PID, image digest, Pod/node, timestamp, and business path**.
3. Inspect **UID/GID, capability masks, `NoNewPrivs`, `Seccomp`, and `attr/current`** of the exact process.
4. For files: check **owner/mode/ACL, read-only mounts, volume source, SELinux label/AppArmor path** per read rights; never print sensitive file contents.
5. For syscalls: compare against deployed seccomp profile, library/runtime behavior, and authorized telemetry/audit; one error string does not name the denying layer.
6. For SELinux: check AVC events, process/object labels, and policy; never relabel the whole host just to test.
7. For AppArmor: check enforce/complain and matching rules; never switch the whole profile to unconfined.
8. If legitimately needed, propose the **narrowest exception**, re-test functionality and security, and attach owner and review date.

### 11.2. Common error matrix

| Symptom | Hypothesis to check | What NOT to do immediately |
| --- | --- | --- |
| App cannot bind low port | UID/`CAP_NET_BIND_SERVICE` or proper network config | Add `CAP_SYS_ADMIN` or `privileged` |
| Cannot read file despite "valid" Unix mode | AppArmor rule, SELinux label, read-only mount, userns mapping | `chmod 777` whole folder, disable LSM |
| Cannot launch child binary | Seccomp syscall, AppArmor exec transition, `no_new_privs`, file mode | Disable all seccomp or MAC |
| Cannot create mount | Seccomp, `CAP_SYS_ADMIN`, LSM, mount namespace and runtime | Grant `privileged` to a web app |
| Cannot open device | Device cgroup, DAC/ACL, driver, LSM, device node | Mount entire `/dev` or grant all capabilities |
| Cannot spawn threads/processes | Cgroup PIDs, memory, runtime seccomp syscall, quota | Raise all limits to unlimited |
| Cannot call Kubernetes API | ServiceAccount token, RBAC, network, API admission | Drop seccomp/SELinux or grant cluster-admin |

**Best practice:** document "suspected layer," "supporting evidence," "contradicting evidence," and "next safe check." Never alter production permissions merely to watch an error vanish.

## 12. Policy lifecycle: build, test, distribute, monitor

### Step 1 — Identify workload, assets, and required privileges

Document endpoints, read/write paths, sockets, subprocess needs, specialized syscalls, devices, secrets, networks, logs, and Kubernetes API permissions. Flag high-sensitivity assets like DB tokens, registry push credentials, runtime sockets, and node mounts. Grant only privileges justified by the use case.

### Step 2 — Choose a minimal baseline

For standard application workloads:

- Run non-root when supported, with explicit UID/GID design.
- Drop capabilities; add back only reviewed, genuinely required privileges.
- Require `allowPrivilegeEscalation: false` and verify effectiveness.
- Enable `RuntimeDefault` seccomp where node/runtime support it; consider `Localhost` profiles only with proven rationale.
- Use enforcing AppArmor **or** enforcing SELinux aligned with host OS/nodes and organizational policy.
- Constrain volumes, secrets, host namespaces, egress, CPU/memory/PIDs, and administrative accounts.

This is an **evaluation baseline**, not a guarantee every app works out of the box. Some runtimes/libraries, device plugins, and system agents need purpose-built exceptions.

### Step 3 — Develop profiles on representative nodes

Test on production-matching kernels, distros, container runtimes, and storage/network stacks. For AppArmor/SELinux, use audit/complain or controlled diagnostics in an **isolated lab** to discover required rules; for seccomp, use authorized telemetry/syscall traces and functional tests. Never mechanically convert every logged event into an allowlist: an unexpected logged action might be a risk to **deny**, not a privilege to grant.

### Step 4 — Test compatibility and resilience

Test startup, readiness, shutdown, signal handling, high load, controlled image upgrades/downgrades, new dependencies, logging systems, volume/secret rotation, and rare business paths. Prove that denying unneeded privileges **breaks no legitimate functionality**.

### Step 5 — Manage profiles as versioned configuration

Store reviewed policies with owner, change ticket, node compatibility, hash or version, distribution method, and rollback plan. Remember `Localhost` profiles must reside on actual nodes, not merely in Git. CI checks validate syntax/config, yet **do not replace kernel/runtime tests**.

### Step 6 — Canary deployment and auditing

Deploy to a limited group of workloads/nodes, tracking permission errors, container restarts, startup failures, audit denies, latency, and resource consumption. Avoid cluster-wide seccomp/LSM rollouts before knowing impact. Keep an incident runbook ready if policy breaks functionality.

### Step 7 — Monitor drift and exceptions

Track Pods requesting `Unconfined` or `privileged`, processes lacking expected filters, AppArmor switching to complain, SELinux nodes entering permissive, missing `Localhost` profiles, added capabilities, and admission policy edits. Exceptions need owner, justification, expiry, and re-verification on image, runtime, or kernel updates.

### Step 8 — Review after incidents or major changes

Upon kernel/runtime CVEs, new images, base image swaps, library updates, or node pool changes, update the threat model: did new syscalls appear? Is the profile still compatible? Are there data paths MAC does not cover? Can rollbacks/debugging bypass policy? Outputs should be an **evidenced backlog**, not merely checking an "enabled" box.

## 13. Hands-on exercise: building a defense-in-depth verification table

### 13.1. Context

Suppose you are tasked with reviewing Pod `reports-api` in namespace `lab`. The Pod is an internal API reading a ConfigMap and calling a database over the network, needing no network interface management, devices, host mounts, or system admin commands.

The goal is compiling an **evidence table** covering seccomp, capabilities, and AppArmor/SELinux without trying to bypass policies. Use a real lab Pod or base your report on the hypothetical manifest in section 7 if no cluster is available; clearly mark which items are assumptions.

### 13.2. Sequence of steps

1. Read the Pod spec (only `securityContext`, image, and resource/volume references) and record the exact node/container.
2. If the image includes utilities and RBAC allows, read `/proc/1/status` and `/proc/1/attr/current`; if disallowed, document the limitation and propose obtaining data from runtime/node agents.
3. On a lab node (if authorized), record which LSM is active, enforcing status, profile name/version, and runtime/kernel versions.
4. Cross-check **declared capabilities** against `CapEff/CapBnd`; **desired seccomp** against `Seccomp`; and **desired MAC** against live labels/profiles and enforce status.
5. State explicitly that blocked syscalls cannot be inferred from `Seccomp: 2` alone, and blocked file paths cannot be inferred from profile names alone.
6. Provide three additional control recommendations covering API/secret permissions and admission, not just kernel policies.

### 13.3. Submission template

| ID | What to verify | Evidence source | Observed / assumed | Gaps and owner |
| --- | --- | --- | --- | --- |
| KS-01 | UID/GID and user namespace | Pod `securityContext`, `/proc/1/status`, `uid_map` | Record actual observed result | App/platform team |
| KS-02 | Capabilities | `capabilities.drop/add`, `CapEff/CapBnd` | Bitmask/decoded per kernel | Node/runtime owner |
| KS-03 | `no_new_privs` | `allowPrivilegeEscalation`, `NoNewPrivs` | Actually applied? | Platform |
| KS-04 | Seccomp | `seccompProfile`, `Seccomp`, and profile version | Filter active and policy known? | Security/platform |
| KS-05 | AppArmor | Node support, `appArmorProfile`, `attr/current`, enforce | Which profile on process? | Node security |
| KS-06 | SELinux (if used) | `getenforce`, `id -Z`/`attr/current`, object labels | Domain/level and volume labeling | Linux/storage |
| KS-07 | Host access | `hostPath`, devices, runtime socket, privileged | Exposed to node? | Infrastructure |
| KS-08 | Secrets and API | Secret refs, ServiceAccount, RBAC, egress | Rights beyond function? | App/K8s security |
| KS-09 | Audit and recovery | Policy deny logs, events, profile rollout/rollback | Can failures be traced? | SOC/SRE |

Never mark `PASS` simply because the Pod manifest lists the fields. A `PASS` check should state **which process/node was inspected**, the observed value, timestamp, and whether evidence suffices to confirm enforcement.

### 13.4. Failure classification exercise

Analyze three scenarios, giving **at least two hypotheses** and **two evidence sources** each:

| Scenario | Analysis hints |
| --- | --- |
| App fails reading `/data/config.json` yet file mode is `0644` | Mount/owner; AppArmor path; SELinux label; other node rules |
| Child program cannot run after enabling seccomp/custom profile | Seccomp filter; AppArmor exec; `no_new_privs`; library/syscall compatibility |
| Pod dropped capabilities yet still exfiltrates data over HTTP | Network path, app read rights to data, secrets, API logic, and egress policy |

**Guidance:** insufficient facts exist to blame a single layer. Focusing on how to gather evidence without breaking production configurations is key. If the action is legitimately needed, grant the narrowest owned exception; if unneeded, keep the denial and fix the app.

## 14. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "Non-root alone sufficiently protects the kernel." | Non-root trims some rights, yet capabilities, seccomp, LSM, mounts, APIs, and user namespaces still matter. |
| "Dropped all capabilities, so seccomp isn't needed." | Many valid syscalls need no special capabilities; seccomp still trims syscall surface. |
| "Seccomp `RuntimeDefault` has identical rules on every node." | Profiles depend on runtime, version, and settings; verify directly. |
| "`Seccomp: 2` proves the container cannot exploit the kernel." | Only shows filter mode; reveals neither active rules nor kernel vulnerability status. |
| "AppArmor/SELinux and seccomp both block syscalls so they are identical." | Seccomp focuses on syscalls/args; LSMs control resource/object access via profiles/labels and hooks. |
| "Having an AppArmor profile name guarantees enforce." | Profile may be in complain mode or detached from the process; check live mode. |
| "SELinux permissive also blocks dangerous access." | Permissive mainly audits/diagnoses, not enforcing policy denials like enforcing mode. |
| "`chmod 777` fixes every SELinux error." | SELinux MAC still denies; wide `chmod` weakens DAC. |
| "Read-only mounts prevent data leakage." | Processes can still read data and send it over permitted APIs/networks. |
| "`CAP_SYS_ADMIN` only mounts a directory." | This capability is sweeping and touches numerous kernel interfaces. |
| "`allowPrivilegeEscalation: false` strips all existing root rights." | It does not revoke already-held rights and carries caveats in special privileged modes. |
| "Keeping a Localhost AppArmor profile in Git is enough." | Profiles must be loaded and applied on target nodes; manage lifecycle and drift. |
| "Running AppArmor and SELinux together is always safer." | Simultaneous support depends on distro/kernel/LSM stacking; valid policy and real enforcement matter. |
| "Enabling Pod Security Admission ensures node kernels match policy." | Admission checks resources; seccomp/LSM enforcement depends on runtime, kernel, profiles, and nodes. |
| "`permission denied` definitely comes from seccomp." | Could be DAC/ACL, mounts, capabilities, LSM, APIs, or cgroups; gather evidence. |
| "AppArmor/SELinux solves all container security problems." | Supply chain, registries, SBOMs, secrets, networking, RBAC, runtime monitoring, and incident response remain vital. |

## 15. Review questions with explanations

**Q1. Why don't capabilities and seccomp replace each other?**  
Capabilities define specific kernel privileges a process may exercise. Seccomp governs which syscalls/conditions are filtered. A syscall may require no capability yet remain a surface worth restricting; conversely, an allowed syscall can still fail for lacking a capability.

**Q2. If a Pod sets `capabilities.drop: ["ALL"]`, is the process guaranteed unable to read Secrets?**  
No. The process can read Secrets mounted via volumes/env according to UID/GID and other policies; normal file reads do not require special capabilities. Limit secrets, ServiceAccounts, RBAC, and egress paths.

**Q3. What does `Seccomp: 2` in `/proc/1/status` prove?**  
It shows the process is in seccomp filter mode at observation time. It does not directly reveal which syscalls/arguments are blocked or whether the profile is adequate.

**Q4. Difference between `RuntimeDefault` and `Localhost`?**  
`RuntimeDefault` picks the runtime-supplied default profile; `Localhost` points to a custom profile prepared on the node via the corresponding mechanism. `Localhost` requires versioning, distribution, and verification.

**Q5. Is AppArmor complain equivalent to AppArmor enforce?**  
No. Complain aids observing/tuning policies, whereas enforce actively blocks policy-violating actions per profile semantics.

**Q6. Why can SELinux still deny access when file modes are right?**  
Because SELinux evaluates process labels, object labels, and policy; DAC and MAC are distinct checks. Inspect contexts and audit events before modifying files/volumes.

**Q7. Should we hardcode `s0:c123,c456` into every Pod for stronger data security?**  
No. MCS levels/categories should be allocated and managed properly by the runtime/policy. Reusing or misassigning them can break sharing, weaken isolation, or disrupt operations.

**Q8. Why doesn't `no_new_privs` replace dropping capabilities?**  
It prevents certain paths from acquiring new privileges on exec, without removing capabilities the process already holds. Drop current privileges and block new privilege acquisition paths together.

**Q9. An app fails after adding a custom seccomp profile. What should the first reaction be?**  
Identify the denied syscall or operation, log sources, runtime/kernel/profile versions, and test in an appropriate environment. Never instantly strip all production protections; add reviewed exceptions only when genuinely needed.

**Q10. Why doesn't enabling an LSM prove the running image is trustworthy?**  
LSMs control certain runtime interactions; provenance, scanning, SBOMs, signatures, and registry/admission policies address other supply-chain risks. A malicious image can still harm data the process is allowed to touch.

**Q11. A Pod declares `seccompProfile: RuntimeDefault`, yet `/proc/1/status` shows `Seccomp: 0`. Can we conclude the policy is active?**  
Not yet. Confirm the right process/container was read, check runtime/kernel compatibility, and trace execution from kubelet to OCI runtime. Record evidence and investigate the discrepancy.

**Q12. How does AppArmor inspect file accesses inside a mount namespace?**  
AppArmor applies its profile and matching path/policy rules; mounts can alter visible paths. Always check mount source, process access path, profile, and audit logs—not just image file names.

**Q13. Why should SELinux enforcing and `runAsNonRoot` coexist?**  
UID/GID with DAC lowers identity privileges; SELinux MAC adds label-based rules limiting accessible objects. Together they avoid relying on a single authorization gate.

**Q14. Why monitor when an AppArmor profile switches from enforce to complain?**  
Because policy violations may no longer be blocked as before; this is a security state downgrade—either a valid brief exception or dangerous drift.

**Q15. When a Pod runs `privileged`, why can't reading YAML confirm seccomp/AppArmor still block adequately?**  
Privileged mode can change how runtimes apply or relax controls. Inspect live capabilities, `Seccomp`, profiles/labels, node policies, and runtime behavior per engine/kernel.

**Q16. How do seccomp, NetworkPolicy, and ServiceAccount relate?**  
Seccomp limits kernel entry points; NetworkPolicy (where CNI-supported) limits parts of network connectivity; ServiceAccount/RBAC defines Kubernetes API privileges. They guard distinct boundaries and are all needed when workloads handle sensitive assets.

## 16. Implementation checklist and deliverable criteria

### 16.1. Technical checks

- **Identity:** know UID/GID, user namespace mapping, ServiceAccount, and volume/secret permissions.
- **Capabilities:** explicit drop/add lists; broad capabilities carry rationale and owner; verify `CapEff/CapBnd`.
- **No new privileges:** configure `allowPrivilegeEscalation: false` where applicable and verify `NoNewPrivs` on processes.
- **Seccomp:** workloads use policy-compliant profiles; avoid `Unconfined` outside exceptions; verify live `Seccomp` and profiles.
- **AppArmor:** on supported nodes, profiles loaded, bound to right processes, in enforce; no lingering unapproved complain mode.
- **SELinux:** on enabled nodes, `Enforcing` active, process/volume labels aligned, with access-policy verification evidence.
- **LSM support:** never assume both AppArmor and SELinux exist; document distro, kernel, and running runtime.
- **Filesystem/network:** mount rootfs read-only where feasible, curb `hostPath`/sockets, NetworkPolicy/egress, and secret scope.
- **Admission:** check Pod Security Standards and supplemental policies; separate enforce, warn, audit, and exceptions.
- **Runtime:** compare Git/Pod configs with live kernel/LSM state on exact nodes rather than stopping at YAML.
- **Supply chain:** images from controlled registries; vulnerability scans/SBOM/provenance and deployment-path artifact checks.
- **Audit:** capture syscall/LSM deny events, Pod/config drift, proper log access controls, and no tokens/PII in logs.
- **Rollback:** plan ready when new policies break startup, latency, syscalls, or volume access; never disable all protections as a quick fix.

### 16.2. Acceptable exercise deliverable

A complete submission should include:

1. **A defense diagram** for one workload showing UID/GID, capabilities, seccomp, LSM, mounts, secrets, and Kubernetes/node boundaries.
2. **A verification table** of at least 8 controls marked *verified*, *hypothesis*, or *no evidence yet*.
3. **Two conditional threat paths:** one involving privileges/syscalls and one involving file/secret/volume access.
4. **Three improvement proposals** with owners, priorities, test methods, and confirmation evidence sources.
5. **A rollout plan** covering lab/canary, deny-log monitoring, compatibility testing, and rollback.

Not every environment runs both AppArmor and SELinux. **Passing** means identifying the available LSM, selecting an active platform policy, pairing it with seccomp/capabilities, and clearly stating remaining boundary gaps.

### Core takeaways

**Capabilities restrict specific process privileges; seccomp restricts which system calls can reach the kernel; AppArmor or SELinux enforces MAC on resources/objects the process interacts with.** They are **complementary layers**, not interchangeable "safety switches."

In DevSecOps, the best design is not the configuration listing the most technology buzzwords, but one with **the right privileges, right profiles, right nodes, tested behavior, and live enforcement evidence**. Linking kernel security policies with image provenance, secret management, admission, runtime monitoring, and incident response reduces the chance an application bug escalates into multi-container or host-wide compromise.
