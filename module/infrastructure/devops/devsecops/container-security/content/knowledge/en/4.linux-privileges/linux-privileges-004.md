# Drop Default Capabilities First, Then Grant Minimum Necessary Privileges

> **Chapter:** Linux Privileges  
> **Module:** DEVSECOPS_CONTAINER_SECURITY

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **Linux capabilities** split traditional root powers into discrete privileges and why containers should not retain unused rights.
2. Distinguish UID/GID permissions, capability sets, `privileged`, `no_new_privs`, seccomp, and AppArmor/SELinux mechanisms.
3. Read `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, and `CapAmb` in `/proc/<pid>/status`; cross-check against runtime config and actual requirements.
4. Implement the **drop ALL, add minimum** strategy using Docker and Kubernetes `securityContext.capabilities`, with both functional and security testing.
5. Analyze exceptions such as privileged ports, ICMP, network configuration changes, filesystem operations, and monitoring tasks; avoid mistakenly granting `CAP_SYS_ADMIN` or `privileged`.
6. Embed least-privilege configurations into build pipelines, admission, runtime monitoring, and incident response.

## 1. Why Do Containers Need Reduced Capabilities?

A Linux process generally succeeds in an operation based on multiple conditions: UID/GID and file mode, Linux capabilities, Linux Security Module mechanisms, seccomp, namespaces, mounts, device rights, and external kernel policies. On traditional systems, the root account is often treated as holding extensive privileges. **Capabilities** divide parts of these privileges into specific units, avoiding granting full root powers just to perform a single operation.

For example:

- A server that only receives HTTP on port 8080 **typically needs no special capability**.
- An application wanting to listen on a TCP port below 1024 **may** need `CAP_NET_BIND_SERVICE`, depending on `net.ipv4.ip_unprivileged_port_start` and the environment.
- A tool needing to alter interfaces, routes, or certain firewall settings usually needs `CAP_NET_ADMIN` within the relevant namespace.
- A tool using raw sockets often needs `CAP_NET_RAW`; however, certain ICMP ping operations can use datagram sockets under system policy without requiring this capability.

When a container runtime grants a default capability set broader than application needs, compromising the app becomes more dangerous. An attacker does not automatically take over the host just by holding one capability, yet **every unneeded privilege opens additional operations and exploitation paths** across resources the process can reach.

The strategy in this lesson is:

> **Start with zero Linux capabilities granted by the runtime; add back only the exact capability genuinely required, with justification, an owner, testing, and a review deadline.**

This is a **least privilege** practice within DEVSECOPS_CONTAINER_SECURITY: securing images from design, controlling privileges during Kubernetes deployment, and observing privileged behavior at runtime. It supports—but does not replace—vulnerability scanning, SBOM, registry protection, secret management, network policies, and incident response.

## 2. Root, UID/GID, and Capabilities Are Distinct Concepts

### 2.1. Do Not Equate "Root" with "All Privileges"

On Linux, UID 0 is traditionally associated with root privileges. However, actual permission checks also depend on:

- **User namespaces:** root inside a user namespace can map to an unprivileged UID on the host.
- **Capability sets:** the kernel checks whether the process holds the appropriate capability in the relevant user namespace.
- **Bounding set:** restricts capabilities that can be newly acquired through program execution rules.
- **Seccomp:** restricts system calls, even when the process holds capabilities.
- **AppArmor/SELinux:** enforces additional mandatory checks on permitted operations.
- **Mounts and filesystems:** a read-only directory does not turn writable just because a process holds `CAP_NET_ADMIN`.
- **Container runtime:** `privileged` mode, namespace settings, and exposed devices significantly affect privilege scope.

**Running with a non-zero UID is a useful measure**, yet it does not guarantee all capabilities are revoked. Conversely, a UID 0 process can still be constrained by capability lists, seccomp, and other protective layers. The sound approach is to **simultaneously** run non-root and drop capabilities.

### 2.2. "Container Isolation" Is Not a Hard Kernel Boundary

Containers usually share the kernel with the node. Granting powerful rights like `CAP_SYS_ADMIN` alongside improper host access increases the chance of interfering with kernel/resources or exploiting runtime bugs. Restricting rights cannot make a buggy kernel invulnerable; it aims to **reduce attack surface and limit blast radius**.

```mermaid
flowchart TD
  A["Application in container"]
  A --> U["UID/GID, file permissions"]
  A --> C["Linux capability sets"]
  A --> S["Seccomp syscall policy"]
  A --> L["AppArmor / SELinux when present"]
  A --> N["Namespaces, mounts, devices"]
  U --> K["Kernel checks permissions for operation"]
  C --> K
  S --> K
  L --> K
  N --> K
  K --> R["Allow or deny operation"]
```

This diagram illustrates control layers, **not the exact evaluation order in the kernel**. An operation can fail for multiple reasons; seeing a single `EPERM` message is insufficient to conclude a missing capability.

## 3. Five Process Capability Sets

Linux tracks capabilities across multiple distinct sets. These sets relate to executing new programs (`execve`), currently usable powers, and inheritable privilege scope.

| Set | Field in `/proc/<pid>/status` | General Role |
|---|---|---|
| **Permitted** | `CapPrm` | Capabilities the process is currently permitted to use; effective set must stay within permitted rights |
| **Effective** | `CapEff` | Capabilities the kernel usually inspects when the process performs a privileged operation |
| **Inheritable** | `CapInh` | Participates in privilege transfer rules across `execve` and file capabilities |
| **Bounding** | `CapBnd` | Upper bound on rights acquirable via file execution mechanisms; dropping from bounding has lasting impact down the process chain per kernel semantics |
| **Ambient** | `CapAmb` | Allows certain capabilities to persist across `execve` of unprivileged executables when conditions are met; must belong to both permitted and inheritable |

These sets are not necessarily identical. Therefore:

- `CapEff=0` at measurement time **does not prove** all privilege escalation paths across `execve` are eliminated.
- A capability appearing in `CapBnd` does not mean the process currently holds it in `CapEff`.
- Effective rights can change when a process runs a new program, switches UID, or adjusts capabilities per kernel rules.
- Some programs also carry **file capabilities**, attached to the executable, which can affect post-`execve` privileges if bounding set, `no_new_privs`, and other controls allow.

### 3.1. Observing Capabilities of the Exact Process

```bash
# From inside a container or lab VM with /proc:
grep -E '^(Name|Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):' /proc/self/status

# If inspecting container PID 1 (which may differ from the running shell):
grep -E '^(Name|Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):' /proc/1/status
```

Illustrative output for a strictly restricted process:

```text
Name:           app
Uid:            10001   10001   10001   10001
NoNewPrivs:     1
CapInh:         0000000000000000
CapPrm:         0000000000000000
CapEff:         0000000000000000
CapBnd:         0000000000000000
CapAmb:         0000000000000000
```

This is a **hypothetical example**; actual results depend on runtime, kernel, cluster policies, and the inspected process. Hex values are bitmasks, not capability counts. Tools like `capsh --decode` or `getpcaps` decode them, though they are usually **absent** from minimal production images:

```bash
# On a lab VM with libcap tools installed:
capsh --decode=00000000a80425fb
getpcaps 1234  # Replace 1234 with an authorized observable PID.
```

**Caution:** Commands reading `/proc` may observe **the newly spawned shell's** state rather than the original application process. If an app has multiple threads, privileges apply at the task/thread level per Linux mechanics; verify the exact task and context during investigation.

### 3.2. What Is `no_new_privs` Used For?

When `no_new_privs` is enabled on a process, `execve` cannot grant new privileges the process could not already exercise beforehand; this state is inherited by child processes and cannot be disabled down that chain.

In Docker, depending on the runtime, it can be enabled with `--security-opt=no-new-privileges`. In Kubernetes, `allowPrivilegeEscalation: false` typically instructs the runtime to set `no_new_privs` for Linux containers.

However, **do not confuse them**:

- `no_new_privs` does not drop currently effective capabilities.
- `capabilities.drop: ["ALL"]` does not replace seccomp, LSM, or user controls.
- `allowPrivilegeEscalation: false` cannot be expected to have the same effect when a container runs `privileged` or is granted `CAP_SYS_ADMIN`; Kubernetes documents corresponding exceptions.

Systematic privilege reduction requires layering controls together rather than relying on a single field.

## 4. Understanding Which Capabilities Deserve Scrutiny

Linux has numerous capabilities and the exact list evolves across kernels. Below are **capabilities commonly encountered in container design**, not an exhaustive list.

| Capability | Related Operations (Examples) | Why Be Cautious | Preferred Solution |
|---|---|---|---|
| `CAP_NET_BIND_SERVICE` | Bind TCP/UDP to privileged ports per network config | Unnecessary network privilege if app uses high ports | Run app on port >=1024, forward via Service/Ingress |
| `CAP_NET_RAW` | Certain raw/packet sockets and low-level packet ops | Expands ability to craft/sniff packets and affect network | Do not grant to ordinary apps; evaluate non-raw ICMP options |
| `CAP_NET_ADMIN` | Manage interfaces, routes, firewalls, and related net settings | Broad; unsuitable for most app servers | Let CNI/platform agents own network changes |
| `CAP_SYS_ADMIN` | Broad system admin ops, mounts, namespaces, and more | Extremely broad; often near "general admin power" | Avoid granting; redesign specialized workload/daemon |
| `CAP_SYS_PTRACE` | Certain operations to inspect/control other processes | Can expose secrets/rights of reachable processes | Controlled debugging; never grant broadly to Pods |
| `CAP_DAC_OVERRIDE` | Bypass standard file mode checks | Can read/write beyond intended filesystem permissions | Set owner, groups, and ACLs properly; minimal mounts |
| `CAP_DAC_READ_SEARCH` | Bypass certain file/dir read/search checks | Increases ability to access unintended data | Grant exact file/volume permissions needed |
| `CAP_CHOWN` | Change file owners under permitted conditions | Can alter ownership unexpectedly | `COPY --chown` at build, `runAsUser`/`fsGroup` as needed |
| `CAP_SETUID` / `CAP_SETGID` | Switch UID/GID within kernel scope | Complicates process identity analysis | Run with fixed UID/GID; avoid runtime switching |
| `CAP_SETFCAP` | Change file capabilities | Can alter privileged attributes of executables | Manage binaries in build pipeline; do not grant runtime cap changes |
| `CAP_MKNOD` | Create certain device nodes | Risky alongside improper device/host access | Avoid arbitrary device creation; configure narrow device allowlists |
| `CAP_SYS_RESOURCE` | Adjust certain privileged limits/quotas/resources | Can undermine workload resource limit assumptions | Let cgroups/systemd/kubelet manage limits |
| `CAP_AUDIT_WRITE` | Write kernel audit records | Unnecessary for most apps; widens surface to audit subsystem | Ship logs via standard agent/collector |
| `CAP_BPF` / `CAP_PERFMON` | Certain BPF or performance monitoring ops depending on kernel | Deep kernel access, especially in observability tools | Isolate trusted observability agent, review rights and node bounds |

**Kernel/namespace note:** Whether the kernel accepts a capability for an operation also depends on whether the user namespace has authority over the target object, the resource's namespace, sysctl settings, and LSM. `CAP_NET_ADMIN` "inside a container" does not mean modifying host interfaces outside the namespace without host authority.

### 4.1. Common False Assumptions

- **"Running as root requires keeping all default capabilities."** False: UID 0 does not prove any specific capability is needed.
- **"Dropping CAP_NET_RAW blocks all pings and network packets."** False as a blanket statement: TCP/UDP usually work fine; some ICMP ping setups require no raw socket.
- **"Needing port 80 requires adding NET_BIND_SERVICE."** Not always: Linux has `net.ipv4.ip_unprivileged_port_start` per network namespace; some container environments already allow unprivileged UIDs to bind low ports.
- **"Use CAP_SYS_ADMIN to fix every permission error."** Very dangerous and unfounded: errors may stem from file permissions, seccomp, LSM, read-only filesystems, user namespaces, or app bugs.
- **"Default Docker capabilities are identical across all versions/platforms."** Do not assume: check your actual runtime and cluster policies.

## 5. Practical Strategy: Drop ALL, Then Add by Evidence

A consistent workflow avoids the trap of "turning off controls to fix errors":

```mermaid
flowchart TD
  A["List operations the application needs"]
  B["Run non-root; drop ALL"]
  C["Enable no_new_privs; seccomp/LSM"]
  D["Run functional and load tests"]
  E{"Is an operation genuinely blocked?"}
  F["Classify error: file, syscall, network, capability"]
  G{"Is there a capability-free approach?"}
  H["Adjust design/config: high port, ownership, CNI, helper"]
  I["Add only specific evidence-backed capability"]
  J["Check CapEff/CapBnd and run negative tests"]
  K["Review, policy, monitoring, and exception record"]
  A --> B --> C --> D --> E
  E -->|"No"| J
  E -->|"Yes"| F --> G
  G -->|"Yes"| H --> D
  G -->|"No"| I --> D
  J --> K
```

### 5.1. Step 1 — Inventory Privilege-Requiring Behaviors

Understand what the app **actually does** at build/startup/runtime. Record in a table:

| Operation | When Does It Occur? | Current Privilege | Privilege-Free Alternative | Evidence |
|---|---|---|---|---|
| Listen TCP 8080 | Runtime | Usually no capability needed | Use unprivileged port | Test client connection succeeds |
| Listen TCP 80 | Runtime | May need `NET_BIND_SERVICE` | Use 8080 + Service/Ingress, or check sysctl | Binding test and sysctl value |
| Change directory owner | Startup | May need `CHOWN`/right perms | Set owner at build or prepare volume | File owner, startup logs |
| Update routes or iptables | Runtime | May need `NET_ADMIN` | Delegate to CNI/platform agent | Flow design and config |
| Send ICMP | Health check | Depends on socket type and config | Use TCP/HTTP probe, or ping socket | Test on target kernel |
| Trace other processes | Diagnostics | May need ptrace rights | Telemetry agent and debug workflow | Approved investigation procedure |

Never grant a capability just because a library, Dockerfile, or Internet snippet says "needs root." Identify which exact operation fails and whether a safer alternative exists.

### 5.2. Step 2 — Run Container Unprivileged

Baseline should include:

1. Dedicated UID/GID, non-root whenever supported by the app.
2. Drop all unneeded runtime capabilities.
3. `no_new_privs` or `allowPrivilegeEscalation: false` per platform.
4. Seccomp runtime-default and suitable LSM profiles.
5. Read-only root filesystem where possible; writable volumes mounted strictly where needed.
6. No `privileged`, `hostPID`, `hostNetwork`, `hostPath`, device passthrough, or host sockets unless reviewed and required.

### 5.3. Step 3 — Test Both Normal and Failure Cases

An app "starting up cleanly" is not enough. Test:

- Startup, migrations, and config reloads.
- Network connections, TLS, DNS, port binding.
- Writing cache/temp files, logs, and volume data.
- Scheduled jobs, error request handling, concurrency/workers.
- Graceful shutdown, health probes, rolling deployments.
- Invalid requests or disallowed actions **must fail**.

Inspect logs and metrics so the workload does not silently swallow errors and degrade functionality; such silent flaws might only surface after hours of operation.

### 5.4. Step 4 — When You See `EPERM` or `EACCES`

Do not add capabilities immediately. Analyze first:

| Observation | Possible Root Cause Group | How to Verify |
|---|---|---|
| Cannot bind low port | Capability/`ip_unprivileged_port_start`, port already in use, missing address | `ss`, sysctl, app logs, CapEff; test port 8080 |
| Cannot create file in directory | Ownership/mode, read-only mount, LSM, filesystem | `id`, `stat`, mount flags, LSM audit |
| Syscall returns `EPERM` | Capability, seccomp, user namespace, LSM, device rights | Compare profile/policy, audit, and blocked syscall |
| Cannot edit routes/iptables | `NET_ADMIN`, network namespace, disallowed tool/channel | Network architecture, logs, real functional need |
| Cannot open raw socket | `NET_RAW`, sysctl, seccomp, or runtime profile | Test socket type, CapEff, kernel configuration |
| `Operation not permitted` on mount | `SYS_ADMIN`, namespace, seccomp, mount policy | Avoid mounting in app; use pre-declared volumes |

If using `strace` in development, note it can expose sensitive syscall data and may be restricted by kernel/LSM. Launch authorized apps from the start under diagnostic tools in a test environment; **never grant `CAP_SYS_PTRACE` in production just for convenient debugging**.

### 5.5. Step 5 — Add a Specific Capability Only When No Better Option Exists

Every exception must document:

| Field | Example |
|---|---|
| Required operation | Bind TCP 80 in an environment with `ip_unprivileged_port_start=1024` |
| Proposed capability | `NET_BIND_SERVICE` |
| Why alternatives are not used | Compatibility constraint with owner/approval |
| Scope | Only container `web` in specific Pod |
| Verification | Test bind with/without capability, inspect `CapEff` and response |
| Compensating controls | Non-root, no-new-privs, seccomp, read-only filesystem |
| Accountable owner | Application owner + platform/security reviewer |
| Review trigger | When base image, runtime, port, or workload identity changes |

Never use `privileged: true` or `--cap-add=ALL` as a "temporary workaround" because they nullify controls and hide root causes.

## 6. Docker Example: Drop ALL as Baseline

The commands below illustrate **Docker Engine on Linux**. Do not run directly on production hosts. `registry.example.com` and dummy digests are placeholders: replace with a **verified, authorized diagnostic image containing a shell plus `cat`/`grep`** in the lab.

### 6.1. Running a Process with Zero Capabilities

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --network=none \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_REAL_DIGEST \
  sh -c '
    echo "UID/GID:"
    id
    echo "Capability sets and no_new_privs:"
    grep -E "^(Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):" /proc/self/status
  '
```

**Expected outcome:** privileges dropped by the runtime via `--cap-drop=ALL` are absent from bounding/effective sets under standard setups. Actual output must be read and verified; some runtimes handle file/ambient capabilities differently, and a single flag does not replace verification.

**Why `--network=none`?** This lab snippet only reads `/proc`, so networking is unnecessary. To test a real HTTP server, replace with an intentional network and add ingress/egress test cases. `--read-only` likewise suits images needing no root filesystem writes; if cache/temp is required, mount a dedicated bounded directory.

### 6.2. Comparing Against Runtime Defaults in a Controlled Way

In a lab environment, you can run the **same diagnostic image and app** under runtime defaults and compare `CapEff`/`CapBnd`. Record findings in an assessment report; never commit credentials or sensitive environment data to public artifacts.

```bash
# Solely to observe the runtime baseline on a lab machine:
docker run --rm --network=none \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_REAL_DIGEST \
  sh -c 'grep -E "^Cap(Eff|Bnd):" /proc/self/status'
```

Do not treat "Docker grants exactly N capabilities by default" as a universal constant. The default list varies by runtime version, distro, rootless mode, and daemon config; observations on one machine **cannot substitute for verification in production**.

### 6.3. Granting Back Privilege for a Single Need

If the environment genuinely requires `NET_BIND_SERVICE`, the Docker configuration may look like:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --security-opt=no-new-privileges \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_REAL_DIGEST \
  sh -c 'grep -E "^Cap(Inh|Prm|Eff|Bnd|Amb):" /proc/self/status'
```

This illustrates **declaring permission intent**; it does not guarantee the capability appears in `CapEff` for every non-root process across every runtime. When a process switches UID or invokes `execve`, how the kernel/runtime handles permitted/effective/ambient also affects final privileges. Read the sets inside the **real application process** and run functional tests.

Whenever possible, change the app to listen on TCP 8080 instead of 80, letting a reverse proxy/Service/Ingress handle public ports. Then `NET_BIND_SERVICE` is not needed solely to bind a low port.

### 6.4. Role of File Capabilities and `setcap`

Linux allows attaching file capabilities to executables. On a lab VM, a command like:

```bash
# Syntax illustration; DO NOT apply to production executables without review.
getcap /path/to/executable
# sudo setcap cap_net_bind_service=+ep /path/to/executable
```

can allow a file to request a capability at execution time per kernel semantics. However, results are constrained by `no_new_privs`, the bounding set, file attributes, mount options, user namespaces, and runtime. **Once a capability is dropped from the bounding set, do not attempt to "restore" it via `setcap`.**

File capabilities are not a default substitute for dropping ALL, and especially should not be attached broadly to binaries just to fix startup permission errors.

## 7. Kubernetes: `securityContext.capabilities`

On Kubernetes Linux workloads, runtime privileges are declared in `securityContext` **per container**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: inventory
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/apps/inventory-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
```

### 7.1. Reading the Manifest with Proper Scope

| Field | Effect | What Must Be Verified |
|---|---|---|
| `capabilities.drop: ["ALL"]` | Requests runtime to drop default container capabilities | Read process capability sets; does app still run cleanly? |
| `capabilities.add` | Intentionally adds capability after drop | Is it truly needed? Allowed by admission policy? |
| `allowPrivilegeEscalation: false` | Reduces chance of gaining extra rights via `execve` on Linux | Process `NoNewPrivs` and exception cases |
| `runAsNonRoot: true` | Requires process not to run as root per runtime check | Actual UID, image UID, startup ability |
| `runAsUser: 10001` | Selects specific UID for process | App read access and volume write access |
| `seccompProfile.type: RuntimeDefault` | Uses runtime's default seccomp profile | Runtime has suitable profile; legitimate syscalls are not unexpectedly blocked |
| `readOnlyRootFilesystem: true` | Container root filesystem mounted read-only | Writable dirs have separate volumes; no sensitive writes to image layer |
| `automountServiceAccountToken: false` | Disables auto-mounting K8s API token into Pod | App needs no K8s API calls; RBAC reviewed separately |

**Important:** The `capabilities` field belongs in `containers[].securityContext`, not in Pod-level `spec.securityContext`. Pod-level security context has other shared fields, whereas capability add/drop is configured per container. If a Pod includes sidecars, init containers, or ephemeral debug containers, inspect each component against corresponding policies.

Setting a Pod security context does not guarantee image security on its own. Control Dockerfiles, base images, secrets, SBOMs, signatures, admission, and runtime to protect all other lifecycle stages.

### 7.2. Exception Example: Adding Only `NET_BIND_SERVICE`

```yaml
containers:
  - name: legacy-web
    image: registry.example.com/apps/legacy-web@sha256:REPLACE_WITH_REAL_DIGEST
    ports:
      - containerPort: 80
    securityContext:
      runAsNonRoot: true
      runAsUser: 10001
      allowPrivilegeEscalation: false
      capabilities:
        drop:
          - ALL
        add:
          - NET_BIND_SERVICE
```

This is an **illustrative configuration snippet**, not a standalone Pod manifest. Kubernetes uses capability names **without the `CAP_` prefix** in `add`/`drop`; this convention differs from many kernel documents.

Prioritize removing the privileged-port requirement before creating an exception. If it must be granted, verify on the current kernel/runtime:

1. The value of `net.ipv4.ip_unprivileged_port_start` in the Pod's network namespace.
2. `CapEff` and `CapBnd` of the process after starting non-root.
3. Binding test on port 80 with and without the capability.
4. Blast radius if the app is compromised alongside other control layers.

Do not claim "adding `NET_BIND_SERVICE` always lets non-root bind low ports" across all setups, since effective behavior still depends on how the runtime and kernel initialize capability sets.

### 7.3. Pod Security Admission and the Restricted Standard

Kubernetes defines **Pod Security Standards (PSS)** with Privileged, Baseline, and Restricted levels. At the **Restricted** level for Linux workloads, capability rules are:

- **Must drop `ALL`**.
- Only `NET_BIND_SERVICE` is allowed in the **add** capabilities list.
- Other requirements like non-root, seccomp, and no privilege escalation must be satisfied together per the applicable PSS version and OS.

Do not misunderstand PSS Restricted as **automatically granting NET_BIND_SERVICE**; it merely bounds which capabilities **may be added** when declared by a workload.

Example enabling admission on a test namespace, with PSS version controlled per organization policy:

```bash
# Pre-created lab namespace; updates namespace labels.
kubectl label namespace inventory \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite
```

This command changes namespace policy and can reject creating/updating non-compliant Pods. **Use only in authorized lab namespaces**, never directly on production without rollout planning. Use `pod-security.kubernetes.io/*-version` labels to pin versions when policy must not shift across cluster upgrades; choose versions matching supported Kubernetes releases.

PSS/PSA is an admission layer blocking **non-compliant Pod configs**, not an image scanner, CVE detector, or runtime sandbox against all exploits.

## 8. Evidence-Based Verification Instead of Reading YAML Alone

A configuration merged into Git does not prove it is active on the running workload. Verification must link the manifest to the actual running process.

### 8.1. Reading the Running Pod's Manifest

```bash
# Read-only: inspect Pod, labels, container names, and status.
kubectl get pods -n inventory -o wide

# Replace POD_NAME with actual Pod name; check applied spec.
kubectl get pod POD_NAME -n inventory -o yaml

# Read events if container fails to start.
kubectl describe pod POD_NAME -n inventory
```

Check `spec.containers[].securityContext.capabilities` in the **actually created Pod**, not just source/chart templates before rendering. Remember to check init containers and sidecars, which may carry different rights. Across multiple namespaces, use inventory/policy workflows so nothing is missed.

### 8.2. Reading Process Capability Sets Inside the Container

If the image contains `sh` and `grep`, a simple check is:

```bash
kubectl exec -n inventory POD_NAME -c api -- \
  sh -c 'grep -E "^(Name|Uid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):" /proc/1/status'
```

**Limitations:** distroless images may lack a shell; PID 1 may be a supervisor rather than the worker needing inspection; and `kubectl exec` requires RBAC permissions. Never add shells/debug tools to production images just for checks. Instead, use platform observability tools or controlled debugging procedures in authorized environments.

### 8.3. Negative Testing: Prohibited Operations Must Actually Be Blocked

A functional and security test suite can include:

| Test Case | Expected Result with Proper Baseline |
|---|---|
| App opens port 8080 | Succeeds if network/port is valid |
| App reads properly mounted config | Succeeds |
| App writes to read-only root filesystem | Denied, except at permitted volume paths |
| Process tries altering routes/interfaces | Denied if lacking `NET_ADMIN` and other privileges |
| Process tries creating privileged raw socket | Denied depending on socket type, capabilities, and kernel policy; verify specifically |
| Process tries escalating via setuid/file capability | Gains no new privileges if `no_new_privs` actually applies |
| App sends legitimate network requests | Succeeds per network policy and authorization |
| Tool tries accessing unmounted host device/socket | Cannot access resources not mounted/granted |

Run tests only in **labs or approved test pipelines** with synthetic data. Never run unauthorized actions against other teams' nodes/Pods.

### 8.4. Why Test Both Directions

- If the app **fails** after dropping ALL, it might be a privilege design flaw, or it might be due to a read-only mount or seccomp.
- If the app **succeeds**, that alone does not prove zero dangerous rights remain; inspect CapEff/CapBnd and run negative tests.
- If an operation that "should be blocked" succeeds, the kernel might allow a capability-free alternative (e.g., low-port bind under relaxed sysctl); determine **which control** is actually taking effect.

The goal is not to make everything fail, but to enforce a **privilege contract**: legitimate functionality runs normally, while out-of-scope operations are blocked by appropriate control layers.

## 9. Dockerfiles and Privileges Established at Build Time

Dropping capabilities should be paired with image design so the application needs fewer privileges from the start.

### 9.1. Running Binaries with a Stable UID

Multi-stage Dockerfile example for a simple Go app, assuming the binary needs no shell, listens on port 8080, and needs no writes to the root filesystem:

```dockerfile
# Learning example: in real deployments, pin image digests and verify SBOM/CVEs.
FROM golang:1.23 AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=builder /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

This is a **structural example**, not secure production pinning: build/runtime tags must be replaced by verified image digests, build tooling must verify dependencies reliably, and scan/SBOM records must match the exact artifact.

Setting `USER 65532:65532` in the image:

- Prevents the app from starting as root by default.
- Does not by itself prove the runtime dropped all capabilities.
- Does not fix permissions on externally mounted volumes.
- Does not stop the image from holding executables with file capabilities or other system requirements if allowed by runtime/OS.

### 9.2. Avoid Fixing File Permissions with Runtime Privileges

An anti-pattern:

```bash
# Not recommended in production entrypoints:
chown -R app:app /var/lib/my-app
```

If an entrypoint needs permissions to change ownership across a directory tree, teams may feel tempted to retain `CAP_CHOWN` and UID root. Prefer:

1. Setting file ownership inside the image at build time (`COPY --chown`).
2. Declaring UID/GID matching the workload.
3. Configuring volumes and write permissions via platform policies; `fsGroup` can help where supported after verifying its effect on actual volumes.
4. Initializing data only via a separate, reviewed job with scoped privileges rather than granting broad rights to the app server.

For non-root images with read-only filesystems, define cache/temp locations explicitly and mount `emptyDir` or authorized volumes if writes are genuinely required.

### 9.3. Aligning Image Design with Runtime

| Image Design | Link to Least Privilege |
|---|---|
| App listens on 8080 | Eliminates `NET_BIND_SERVICE` need for low ports |
| Binary runs no node admin commands | Avoids `SYS_ADMIN`, `NET_ADMIN` |
| Files and directories owned by right UID at build | Eliminates runtime `CHOWN` needs |
| No debug/packet-capture tools in production image | Shrinks tools usable upon compromise |
| No secrets, tokens, or keys inside image | Limits exposure if image is pulled from registry or node |
| Minimal base image, scanning, and SBOM | Reduces unused dependencies and aids incident response |

Reducing capabilities is part of **designing an application to run unprivileged**, not just tacking a few YAML lines onto the end of the pipeline.

## 10. Privilege Boundaries and Dangerous Exceptions

### 10.1. `privileged` Differs from `cap-add`

A `privileged` container typically receives dramatically broader powers and access than adding a single capability; exact relaxations depend on the runtime. This mode can affect devices, LSM, seccomp, and other isolation barriers.

| Configuration | Meaning | Security Decision |
|---|---|---|
| `drop: ["ALL"]` | Removes default container capabilities | Baseline for the vast majority of apps |
| `drop ALL + add NET_BIND_SERVICE` | Narrow exception for specific purpose | Use only when verified necessary and approved |
| `add NET_ADMIN` | Grants network admin rights within scope | Most apps should not hold this; reserve for platform agents |
| `add SYS_ADMIN` | Extremely broad rights, hard to audit | Avoid for application workloads; special architecture review |
| `privileged: true` | Relaxes broad sets of protective boundaries | Never use to "fix permissions"; reserve for strictly controlled special platform tasks |

If a system agent genuinely needs elevated privileges, isolate it from business applications, restrict scheduling/namespace/host access, and govern it under dedicated policies. Never pass agent privileges to an app container in the same Pod if the app does not need them.

### 10.2. Seccomp and LSM Do Not Replace Each Other

- **Capabilities** restrict operations requiring discrete special privileges.
- **Seccomp** filters system calls and can block a syscall even when capabilities allow it.
- **AppArmor/SELinux** enforce object/resource access policies per system policy.
- **Namespaces** partition visibility and can determine where privileges apply.
- **Cgroups** cap CPU, memory, and process count; they do not govern `CAP_NET_ADMIN`.
- **NetworkPolicy** governs allowed connectivity between workloads when enforced by CNI; it does not restrict kernel operations directly.

If an app is blocked from an action, adding a capability **may not solve it** if another layer is denying it. That is a prompt to investigate, not a reason to disable all protective layers at once.

### 10.3. File Capabilities and Setuid Inside Images

Executables with setuid/setgid bits or file capabilities complicate privilege analysis across `execve`. They do not automatically bypass `no_new_privs`, the bounding set, and LSM, yet must be audited during image construction.

Example inspecting a filesystem in a **lab image or directory tree you own**:

```bash
# Run only on authorized directory trees.
find /opt/my-app -type f -perm /6000 -print

# If getcap utility and file metadata read rights are present:
getcap -r /opt/my-app 2>/dev/null
```

Do not retain setuid helpers or file capabilities if the application does not need them. If modified during build, retest and document them in SBOM/provenance or build control records where supported.

## 11. Threat Modeling: What Do Excess Capabilities Lead To?

Map the path from a compromised app to abusable kernel operations/resources:

```mermaid
flowchart LR
  R["Untrusted request"]
  A["Exploited application"]
  C["Runtime-granted capability"]
  O["Privileged operation evaluated by kernel"]
  T["Assets: network, processes, files, host"]
  R --> A --> C --> O --> T
  B["Drop ALL + non-root + no_new_privs"]
  S["Seccomp / LSM / namespaces"]
  B -.-> C
  S -.-> O
```

This path **does not mean** every capability leads directly to host compromise. Outcomes depend on the capability, namespaces, and remaining controls. Yet granting an unneeded capability lets an application-level flaw produce greater impact.

| Attack Path | Excess Capability/Privilege | Potential Consequence | Control and Verification |
|---|---|---|---|
| RCE'd app tries network manipulation | `NET_ADMIN` | Alters routes/iptables in authorized namespace; disrupts connections or sniffing | Drop ALL, test network edits fail |
| Compromised tool creates raw socket | `NET_RAW` | Expands packet manipulation surface within allowed scope | Drop NET_RAW if unneeded; test normal networking still works |
| App alters file owners beyond need | `CHOWN` + broad volume mount | Changes ownership of data app should not manage | Build-time ownership, minimal mounts, test forbidden ops |
| App expands system capabilities | `SYS_ADMIN`, `privileged` | Opens broad system manipulation paths beyond app scope | Block at admission, redesign agent, review node boundaries |
| Process traces another process | `SYS_PTRACE` | May read sensitive state of reachable processes | Dedicated debug workflow; test inspection rights |
| Runs helper with privileged attributes | File caps/setuid + permissive runtime | Changes privileges across `execve` under kernel rules | NoNewPrivs, bounding set, file cap inventory, negative tests |

### 11.1. Residual Risk After Dropping ALL

An app that drops ALL can still:

- Access data granted via filesystems/volumes or APIs.
- Send requests to services with valid network routes and credentials.
- Suffer code or dependency bugs, including critical CVEs.
- Exhaust CPU/RAM/PIDs without cgroups/requests/limits.
- Log secrets or abuse overly broad RBAC tokens.
- Be affected by unpatched kernel/runtime vulnerabilities.

Thus **drop ALL is an essential baseline, not a certification of absolute container safety**.

## 12. Monitoring, Policy, and Incident Response

### 12.1. Monitoring Actual Privileges

| Signal | Possible Meaning | How to Investigate |
|---|---|---|
| New Pod includes `capabilities.add` | Privilege increase over baseline | Compare PR/manifest, owner, justification, and exception |
| New workload sets `privileged: true` | Bypasses multiple isolation controls | Inspect admission event, owner, deploy diff |
| Process `CapEff` differs from expected | Runtime/file cap/UID/exec altered privileges | Cross-check Pod spec, runtime, and process status |
| Repeated syscall denials by seccomp/LSM | Bug, dependency change, or anomalous behavior | Identify syscall/process, workload, logs, and image version |
| Network admin tool appears in app | Anomalous activity or ad-hoc debugging | Check launcher, image source, endpoints, and real rights |
| Access begins to host socket/device | Opens host control path or data leak | Check mounts, service account, Pod security context |

Do not conclude "under attack" from a single event. Many permission errors are misconfigurations, yet sudden privilege requests or behavioral shifts require review.

### 12.2. Procedure When Unneeded Capabilities Are Detected

1. **Gather evidence:** Pod name/namespace, node, image digest, runtime version, manifest, CapEff/CapBnd, service owner, events, and timestamps.
2. **Assess attack path:** what does the capability permit in which namespace? Are mounts, devices, network, or credentials paired with it?
3. **Determine impact:** contained to container, Pod, namespace, node, or external data assets?
4. **Mitigate appropriately:** update manifest/drop capability, restrict target access and credentials, roll out with monitoring; if compromise is suspected, preserve evidence per IR playbooks.
5. **Remediate root cause:** fix app/image/startup so privileges are unneeded; add tests and admission guardrails.
6. **Verify post-deploy:** read CapEff/CapBnd of new processes, run functional and negative tests, monitor logs/latency.
7. **Lessons learned:** update baselines, exceptions, approvers, and threat model docs.

Never delete logs or modify a suspected compromised container before incident response assesses forensic preservation needs.

### 12.3. Division of Responsibilities

| Team | Key Decisions/Deliverables | Evidence to Hand Off |
|---|---|---|
| Developers | Design non-root apps, use unprivileged ports, avoid ownership/runtime network tweaks, write tests | Dockerfile, legitimate features working under drop ALL, test logs |
| Platform/DevOps/SRE | Runtime defaults, seccomp, admission, Pod Security, policies, and telemetry | Actual Pod specs, enforcement tests, cgroup/namespace baselines, deploy logs |
| Security/AppSec/CloudSec/SOC | Threat models, capability add reviews, exception approvals, and runtime detection | Risk records, time-bound policy exceptions, compliance checks, incident notes |

Do not push every decision onto Security: application teams must state **exact tasks needing privileges**; platform owns **enforcement mechanisms**; security helps assess **risk and exceptions**.

## 13. Practical Scenarios

### Scenario A — Legacy App Must Bind TCP 80

A legacy app runs under UID 10001 and reports port 80 bind failure at startup. An operator proposes `privileged: true`.

**Proper analysis:**

1. Check whether another listener already holds the port or the bind address is right.
2. Check `net.ipv4.ip_unprivileged_port_start` in the network namespace and actual capability sets.
3. Prefer configuring the app to listen on 8080 and forwarding via Kubernetes Service/Ingress.
4. If port 80 is mandatory, consider `NET_BIND_SERVICE` as the sole exception while keeping drop ALL, non-root tests, and PSA compliance.
5. Monitor rollout and document the exception justification.

**Conclusion:** Needing to bind one low port is no reason to grant node-level administrative powers.

### Scenario B — App Wants to Modify iptables

A container fails to create iptables rules. Developers request `CAP_NET_ADMIN`.

**Investigation:** Why does the app need firewall edits? Does this belong to CNI, a proxy/agent, or the network platform? Does the app just need to call an API over a port or control the network namespace?

**Preferred solution:** Move network configuration to the platform layer using Service/NetworkPolicy/egress gateways as designed. If a specialized network agent genuinely needs high privileges, run it as an independently managed component without sharing privileges with business apps.

**Conclusion:** Never grant `NET_ADMIN` to ordinary apps just to silence an unclear startup error.

### Scenario C — Image Fails to Write Logs After Drop ALL

A container cannot write `/var/log/app.log`. The team suspects missing `CAP_DAC_OVERRIDE`.

**Investigation:** check `id`, directory `stat`, owner/mode, volume mounts, `readOnlyRootFilesystem`, and LSM policy. If the root filesystem is read-only, adding `DAC_OVERRIDE` will not make it writable.

**Preferred solution:** log to stdout/stderr for collectors; if a file is required, mount a dedicated volume with matching UID/GID. Do not open filesystem-wide read/write bypasses just for a log location.

### Scenario D — Observability Sidecar Wants `SYS_PTRACE`

A sidecar wants to collect stack traces from the app process in production. The team suggests adding `SYS_PTRACE` to the Pod.

**Investigation:** is the PID namespace shared, what is the debug scope, can sensitive data be read, and can unprivileged telemetry meet the goal?

**Preferred solution:** use an environment-approved, controlled debugging workflow with minimal privileges for diagnostic tools/sessions. Do not grant this capability to all containers by default.

### Scenario E — Drop ALL Configured, Yet Scanner Flags Container Running as Root

The manifest sets `capabilities.drop: ["ALL"]`, yet `runAsUser` is unset and the image runs as UID 0.

**Explanation:** Dropping capabilities narrows one privilege layer; it does not turn UID into non-root or fix UID-based file permissions and data access.

**Remediation:** design the image to run non-root, set `runAsNonRoot: true` and an appropriate `runAsUser`, test permissions/volumes, and keep drop ALL and other protective layers.

## 14. Practice Exercises

### Exercise 1 — Reading Capability Sets

Suppose a process has:

```text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
NoNewPrivs: 1
```

Answer:

1. Does the process hold any effective capabilities at measurement time?
2. Why check both `CapBnd` and `CapAmb`?
3. Can we conclude "the app cannot access any secrets"?
4. Can we conclude "the app cannot suffer a DoS"?

**Hint:** All sets in the example are 0, yet filesystem/API permissions, data, cgroups, and app vulnerabilities are separate topics.

### Exercise 2 — Choosing Least Privilege

Map requirements to appropriate actions:

| Need | Team Proposal | Do You Approve? |
|---|---|---|
| Web app listens on TCP 8080 | `drop ALL`, non-root | ? |
| Web app listens on TCP 80 | `privileged: true` | ? |
| App writes cache to volume | Add `CAP_SYS_ADMIN` | ? |
| App wants to ping endpoint | Add `CAP_NET_RAW` immediately, without checking ICMP socket type | ? |
| CNI agent manages routes | Evaluate `NET_ADMIN` inside managed agent with restricted namespace/rights | ? |
| Production debug tool inspects other processes | Add `SYS_PTRACE` permanently to all containers | ? |

**Evaluation guide:** Approve the non-root/drop ALL baseline for ordinary apps. Any request to expand privileges must examine purpose, capability-free alternatives, scope, compensating controls, and expiration.

### Exercise 3 — Fixing an Insecure Manifest

This manifest is **intentionally insecure, for analysis only**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: risky-api
spec:
  containers:
    - name: api
      image: registry.example.com/apps/risky-api@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        privileged: true
        capabilities:
          add: ["NET_ADMIN", "SYS_ADMIN"]
```

Tasks:

1. Propose a suitable `securityContext` for an API listening on 8080 that needs no route/iptables/mount edits.
2. Explain why **`privileged` must be removed** rather than merely adding `drop: ["ALL"]` beneath a still-privileged container.
3. Add `runAsNonRoot`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, and `seccompProfile: RuntimeDefault` at the proper levels.
4. Write two functional test cases and two negative test cases verifying privileged operations are denied.
5. If the app breaks after the change, describe how to diagnose the root cause before adding any capability.

### Exercise 4 — Designing Privileges for a Multi-Container Pod

A Pod has `api`, `metrics-sidecar`, and `init-config`. `api` listens on TCP 8080; `metrics-sidecar` scrapes metrics over HTTP; `init-config` prepares a data directory on a volume.

Build a table per container:

| Container | UID/GID | Capabilities to Add | Writable Filesystem | Verification Test |
|---|---|---|---|---|
| api | … | … | … | … |
| metrics-sidecar | … | … | … | … |
| init-config | … | … | … | … |

**Hint:** Initially propose zero added capabilities for all three, preparing ownership/volumes at build time or via appropriate platform mechanisms. If an init container genuinely needs different permissions, treat that as an exception scoped strictly to **that container**, without granting them back to `api`.

### Exercise 5 — Incident Analysis

After changing a manifest from default capabilities to drop ALL, a service fails to connect to its database. Logs report `Permission denied`.

Formulate at least six distinct hypotheses involving capabilities, DNS/network, sockets, certificate directories, secret mounts, `seccomp`, LSM, and UID permissions. For each hypothesis, state evidence or a test **that does not weaken production**.

**Hint:** Standard TCP connect does not need `NET_ADMIN`; errors may occur when opening certificate/key files, due to network policies, DNS, wrong addresses, or the app attempting secondary network operations outside its core task.

## 15. Pre-Release Review Checklist

- [ ] Application clearly documents privilege-needing operations and reasons; never add capabilities from generic examples.
- [ ] Every app container sets `capabilities.drop: ["ALL"]`; `add` list is empty without evidence.
- [ ] If any capability is added, it has an owner, test evidence, review deadline, and exception approval.
- [ ] Containers run non-root where feasible, without relying on UID 0 at startup.
- [ ] `allowPrivilegeEscalation: false` and seccomp/LSM are designed cohesively.
- [ ] `privileged`, `SYS_ADMIN`, `NET_ADMIN`, or broad process inspection rights are absent unless approved.
- [ ] Filesystems, volumes, and ports are prepared so apps need no runtime privileges.
- [ ] Init containers, sidecars, and debug containers are reviewed, not just the main container.
- [ ] Admission/PSS Restricted or equivalent policies have verified enforcement tests on the cluster.
- [ ] Deployed manifests and running process capability sets are inspected, not only source YAML.
- [ ] Legitimate functional tests **pass** and out-of-scope privileged operations are **blocked** as designed.
- [ ] Logging, runtime monitoring, and runbooks exist for capability denials or abuse.
- [ ] Images are built from authorized sources, with CVE scans, SBOM, provenance/signatures, and verified digests.

## References

- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): capabilities, process sets, file capabilities, and `execve` interaction.
- [Linux manual — PR_SET_NO_NEW_PRIVS(2const)](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html): mechanism preventing new privileges on program execution.
- [Docker — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): `--cap-drop` and `--cap-add` flags.
- [Kubernetes — Set the security context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `securityContext`, capabilities, seccomp, and process privileges.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted requirements for Linux workloads.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`, `audit`, `warn` modes and namespace policy config.
- [Kubernetes — Security for Linux Pods](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): kernel control layers for Linux Pods.

**Core Message:** Container security under least privilege does not mean "running with a few capabilities for convenience." The right workflow is **drop ALL by default**, make the application run non-root and privilege-free whenever possible, **add capabilities strictly based on evidence**, then verify actual process state and maintain guardrails across CI/CD, Kubernetes admission, and runtime.
