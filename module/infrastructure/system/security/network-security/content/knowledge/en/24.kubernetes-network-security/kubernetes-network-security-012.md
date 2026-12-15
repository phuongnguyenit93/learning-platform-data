# Pod Security Related to Network Capabilities: Linux Privileges, Namespaces, and Network Boundaries in Kubernetes

In Kubernetes, a Pod may have its network paths restricted by **NetworkPolicy**, while containers inside the Pod can still hold **Linux capabilities** that permit sensitive operations on the network stack. For example, **CAP_NET_ADMIN** can allow modifying routes and firewalls within the applicable network namespace; **CAP_NET_RAW** relates to raw/packet sockets; and **CAP_NET_BIND_SERVICE** allows binding to privileged ports per kernel rules. Granting overly broad capabilities or **privileged/hostNetwork** configurations can invalidate assumptions about Pod isolation and network observation points.

The lesson **Pod Security Related to Network Capabilities** belongs to the **Kubernetes Network Security** chapter in the **SECURITY_NETWORK_SECURITY** module: studying network defense layers spanning segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks to cloud, traffic analysis, and threat modeling. The focus here is **what processes are permitted to do on the network stack** and how those privileges interact with **Pod network namespaces, Kubernetes `securityContext`, Pod Security Standards, admission, CNI, NetworkPolicy, and node security**.

**Distinguish two questions:** (1) *what privileged network operations is the process permitted to perform?* — Linux capabilities/kernel security; (2) *is the workload's packet allowed to cross a given boundary?* — NetworkPolicy, firewalls, routing, service mesh, and application authorization. These two control groups complement each other and cannot substitute for one another.

This document uses YAML and commands that are **read-only or executed in authorized labs**. Examples are labeled as illustrative, not complete production configurations. Do not attempt to modify node iptables/routes, capture packets from unauthorized systems, or disable security controls in environments serving users.

## 1. Learning Objectives

After completing this lesson, you can:

1. Explain the differences between **Linux capabilities, root UID, privileged containers, network namespaces, CNI NetworkPolicy, and application identity**.
2. Analyze the security impact of **NET_ADMIN, NET_RAW, NET_BIND_SERVICE, SYS_ADMIN, BPF, PERFMON**, and related capabilities.
3. Determine privilege scope: altering the network stack **inside a Pod namespace** differs from altering the **node's network stack**.
4. Design a **`securityContext`** for Pods needing no special network privileges: running non-root, **drop ALL**, no privilege escalation, and appropriate seccomp.
5. Accurately evaluate exceptions needed when an application binds low ports, acts as a mesh/CNI helper, or performs network troubleshooting.
6. Understand the impact of **`hostNetwork`, `hostPID`/`hostIPC`, `privileged`, `hostPort`, `hostPath`, and user namespaces** on trust boundaries.
7. Compare **Pod Security Standards Restricted/Baseline**, Pod Security Admission, and external policy engines.
8. Combine **NetworkPolicy, CNI/eBPF, seccomp, AppArmor/SELinux, IAM/RBAC, and admission** to shrink the blast radius.
9. Inspect configuration and actual capabilities without making risky changes on real clusters.
10. Build a **threat model, positive/negative tests, rollout plan, and incident runbook** for network privileges.

## 2. Concepts That Must Not Be Confused

| Concept | What Does It Govern? | Examples | What It Does Not Automatically Prove |
|---|---|---|---|
| **Linux capability** | Which privileged kernel operations a process may perform | CAP_NET_ADMIN, CAP_NET_RAW | Permission to access arbitrary services |
| **UID/root** | Unix identity and DAC permissions | UID 0, UID 10001 | That root always holds all capabilities or bypasses cloud policies |
| **Pod network namespace** | Set of interfaces, routes, sockets, and network settings | Pod IP, loopback, port space | That it is the host's network namespace |
| **Privileged container** | Broadly expands container/runtime privileges | `securityContext.privileged: true` | Safe merely because no public Service is exposed |
| **`hostNetwork`** | Uses the node's network namespace | Pod sees host network interfaces/routes | Has Pod-IP/NAT separation like a normal Pod |
| **Core NetworkPolicy** | Ingress/egress rules by Pod/IP/port when enforced by CNI | default-deny egress | Strips `NET_ADMIN` from a process |
| **Seccomp** | Filters syscalls per profile | RuntimeDefault | Decides which API users are authorized |
| **AppArmor/SELinux** | Restricts operations via MAC profiles/labels | Runtime-specific policy | Replaces route-level ACLs |
| **RBAC/Admission** | Who can create/edit Pod specs, capabilities, and policies | Deny privileged Pods | Fully protects runtime once a Pod is running |
| **mTLS/Identity** | Authenticates peers and service permissions per policy | Workload identity | Blocks packet sniffing or route changes on the host |

In Linux, a **capability** is a discrete unit of privilege rather than a binary "root has everything" switch. A process running as UID 0 can have capabilities dropped; a non-root process can be granted a specific capability. Effective scope also depends on **user namespaces, bounding/permitted/effective sets, seccomp, LSMs, kernel, and runtime**.

### 2.1. Two Independent Layers in One Flow

~~~mermaid
flowchart LR
    P[Process in container] --> CAP{Capability / syscall / LSM allows?}
    CAP -->|No| EP[Kernel operation denied]
    CAP -->|Yes| NS[Pod or host network namespace]
    NS --> CNI{CNI / NetworkPolicy / Firewall}
    CNI -->|Deny| DROP[No permitted connection path]
    CNI -->|Allow| DEST[Service / External endpoint]
    DEST --> AUTH{TLS peer and app authorization}
    AUTH -->|Allow| DATA[Service returns permitted data]
    AUTH -->|Deny| NO[Application denies]
~~~

A **denied `CAP_NET_ADMIN`** can stop a routing change operation, but does not necessarily forbid normal TCP connections. A **NetworkPolicy deny** can block DB connections, but does not replace revoking a process's permission to alter interfaces/routes.

## 3. How Do Linux Capabilities Work?

Linux organizes capabilities across areas such as file ownership, signals, process tracing, networking, and kernel modules. Inside a container, the runtime applies capability sets to processes. Relevant sets include:

- **Permitted (P):** capabilities a process may use or promote into Effective per kernel rules.
- **Effective (E):** privileges actively checked by the kernel when performing privileged operations.
- **Inheritable (I):** affects whether capabilities are preserved/passed across `exec` under matching conditions.
- **Bounding (B):** upper bound limiting which capabilities can be gained across `exec` and file capabilities.
- **Ambient (A):** mechanism preserving capabilities across `exec` for certain unprivileged-process cases, subject to kernel conditions.

**Seeing a capability named in YAML does not prove it is effective on every process**; when debugging, check the actual process, image, entrypoint, user namespace, and runtime.

### 3.1. Notation in Kubernetes

Linux commonly names them **CAP_NET_ADMIN**. In Kubernetes **`securityContext.capabilities.add/drop`**, names are typically written as **NET_ADMIN** or **ALL** without the `CAP_` prefix.

~~~yaml
securityContext:
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
~~~

This snippet expresses a **specific exception** beyond drop-all. It does not mean `NET_BIND_SERVICE` should be granted by default to every service; use it only when the application truly needs to bind a privileged port and no lower-privilege option exists in the environment.

### 3.2. Capabilities Do Not Automatically Escape a Container

**`CAP_NET_ADMIN` inside an isolated network namespace** typically allows managing network resources belonging to that namespace, and **does not automatically grant permission to manage the entire host network**. However:
- Multiple containers in a Pod **share a network namespace**; one privileged container can alter traffic paths for the others.
- Host networking makes network operations affect the host scope, completely different from an isolated Pod.
- Kernel/runtime features, host mounts/access, user namespaces, and vulnerabilities can change the risk level.
- NetworkPolicy and CNI enforcement depend on the real dataplane; neither treat all route manipulation as an automatic bypass nor treat every implementation as immune.

Risk must be evaluated across **privileges + namespace + runtime + policy enforcement points**, not by capability name alone.

## 4. Network-Related Capabilities Worth Examining

| Capability | Common Legitimate Uses | Risk If Granted Unnecessarily | Remember |
|---|---|---|---|
| **CAP_NET_ADMIN** | Managing interfaces, routes, network parameters, traffic control/firewall within scope | Rerouting traffic, impacting sidecars, traffic inspection, or namespace networking | Highly sensitive; never grant to ordinary business apps |
| **CAP_NET_RAW** | Raw sockets, packet sockets, some network diagnostics tools | Crafting/observing low-level packets within namespace bounds, expanding network attack surface | Unnecessary for normal HTTP clients/servers |
| **CAP_NET_BIND_SERVICE** | Binding certain privileged ports (per kernel/config) | Lets process bind low ports not permitted without privilege | Narrower than `NET_ADMIN`; avoidable via unprivileged ports |
| **CAP_BPF** | Certain privileged BPF operations on supporting kernels | Manipulating eBPF areas when combined with other required permissions | Unnecessary for normal apps; kernel-version dependent |
| **CAP_PERFMON** | Accessing certain performance monitoring mechanisms | Increases visibility into kernel/process events | Must be restricted to managed agents |
| **CAP_SYS_ADMIN** | Very broad kernel privileges covering many namespace/mount tasks | Vastly expands attack surface and boundary-escape risks | Avoid granting to ordinary workloads |
| **CAP_SYS_MODULE** | Managing kernel modules where allowed | Deep impact on node/kernel | Not a need for business Pods |
| **CAP_SYS_PTRACE** | Debugging/tracing processes within scope | Process/credential data leakage | Never grant merely to run general network debugging |
| **CAP_NET_BROADCAST** | Legacy broadcast capability | No common use case on modern Linux | Do not grant without a verified requirement |

**Capabilities are checked alongside other conditions**; for instance, loading/attaching an eBPF program may depend on kernel version, `CAP_BPF`, `CAP_NET_ADMIN`, `CAP_PERFMON`, `CAP_SYS_ADMIN`, `sysctl`, LSMs, and attachment type. Never conclude one capability alone suffices for all eBPF operations.

## 5. `NET_ADMIN`: Why Tight Control Is Essential

**`CAP_NET_ADMIN`** is a sensitive networking capability. A process holding it, within its namespace scope and corresponding kernel controls, may perform functions such as:

- Managing certain interface flags, virtual network interfaces, and network settings.
- Modifying routes, policy routing, and IP addresses within the network namespace.
- Managing traffic control/`qdisc` or corresponding network filters.
- Modifying certain network firewall/routing rules depending on backend and related permissions.
- Interacting with privileged network stack functions.

### 5.1. Incident Example in a Multi-Container Pod

A Pod contains an **application container** and a **service-mesh sidecar** sharing a network namespace. The sidecar relies on route/redirect rules so application traffic traverses the proxy. If the application container is also unnecessarily granted `NET_ADMIN`:

1. The application gains ability to modify network configuration inside the shared namespace.
2. Mesh redirection assumptions may no longer hold.
3. Network flows, logging, or mTLS interception may behave erroneously depending on the enforcement mechanism.
4. Both the application and sidecar experience hard-to-diagnose failures.

Never claim that **all CNI NetworkPolicies are bypassed** when `NET_ADMIN` is present. Many policies enforce on host/veth/eBPF hooks outside the Pod's network namespace. The accurate statement is that **`NET_ADMIN` expands network-manipulation privileges and can weaken certain assumptions/protection paths**, so it must be tested on the real datapath.

### 5.2. Does an Init Container Need `NET_ADMIN` for `iptables`?

Some older service mesh deployments or custom networking setups used an **init container with `NET_ADMIN`** to configure redirect rules; other setups use a **CNI plugin** or datapath so the app Pod never needs this privilege. Never grant `NET_ADMIN` to the entire application container simply because an init helper sets up network rules.

When an exception is unavoidable:
- Isolate the **init/helper** from application containers as far as practical.
- Use a tightly controlled image containing no unneeded broad utilities.
- Restrict permissions and evaluate migrating that task to a sidecar/CNI mechanism.
- Audit admission, namespaces, filesystem mounts, service accounts, and logs.
- Maintain a plan to retire the exception once moving to a lower-privilege mechanism.

### 5.3. When a Pod Uses `hostNetwork`

A container running **`hostNetwork: true`** shares the node's network namespace. Combining it with `NET_ADMIN`/`privileged` can extend impact to the node's network configuration rather than a single Pod network namespace. This poses **significantly higher risk**, requiring a default-deny policy and a dedicated exception workflow for system network agents.

## 6. `NET_RAW`: Raw Sockets, Packet Sockets, and Accurate Reasoning

**`CAP_NET_RAW`** can allow creating certain **raw sockets or packet sockets** according to user/network namespace ownership. It is useful for specialized network diagnostic tools, but almost no REST APIs, queue workers, web frontends, or database clients need this capability.

### 6.1. How Raw Packets Can Be Abused

- Interacting with packets below normal TCP/UDP sockets.
- Receiving or sending certain packet types within interface/scope and kernel rules.
- Generating anomalous traffic that complicates incident analysis.
- Widening exposure of the kernel networking stack.

**Do not equate `CAP_NET_RAW` with sniffing all cluster traffic.** Packet visibility depends on network namespace, interfaces, switch/overlay paths, CNI, other privileges, and LSM/namespace restrictions.

### 6.2. Does `ping` Always Require `CAP_NET_RAW`?

**Not in every Linux configuration.** Some `ping` implementations can use ICMP datagram sockets governed by **`ping_group_range`** instead of raw sockets. Consequently:
- `ping` working **does not prove** the process holds `NET_RAW`.
- Dropping `NET_RAW` **does not guarantee** every ICMP `ping` will fail.
- `ping` failing may also be due to ICMP policy, DNS, routing, or executable/config differences.

To verify capabilities, inspect **`securityContext` and process capability sets**—do not use `ping` as the sole test.

### 6.3. Debug Tools and Ephemeral Principles

When packet capture is needed during an authorized incident, use a **node/network diagnostics agent with a clear owner** or a controlled debug container with minimal scope, logging, and expiry. Never keep `NET_RAW` permanently in production images merely for occasional `tcpdump` needs.

## 7. `NET_BIND_SERVICE`: A Narrow Exception Case

Traditionally on Linux, binding TCP/UDP ports **below 1024** requires `CAP_NET_BIND_SERVICE` or kernel-permitted conditions. In some runtimes/network namespaces, **`net.ipv4.ip_unprivileged_port_start`** changes that threshold, even down to 0; therefore, do not claim every Pod needs this capability to listen on 80/443.

### 7.1. Preferred Approach

- Have the application listen on **8080 or 8443** inside the Pod.
- Use a **Kubernetes Service/Ingress/LoadBalancer** to map external ports 80/443 to a higher **`targetPort`**.
- Run containers with a **non-root UID**, drop `ALL`, and omit `NET_BIND_SERVICE`.
- If a Pod genuinely must bind a low port in its namespace, evaluate a `NET_BIND_SERVICE` exception alongside kernel/runtime config, without granting `NET_ADMIN`.

~~~mermaid
flowchart LR
    CLIENT[HTTPS client :443] --> LB[Ingress / LB :443]
    LB --> SERVICE[Kubernetes Service port 443]
    SERVICE --> APP[Application Pod targetPort 8443]
    NOTE[Non-root + drop ALL capabilities] -.Applies to app.-> APP
~~~

### 7.2. Why Understand the Kernel Threshold?

If low ports are already configured as **unprivileged** in the network namespace, adding `NET_BIND_SERVICE` brings no needed value while still widening granted privileges. If thresholds differ between local Docker and the cluster, an app may fail in only one environment. **Inspect runtime configuration and port choices** before approving exceptions.

## 8. `CAP_BPF`, `CAP_PERFMON`, and `SYS_ADMIN`: Relation to eBPF/CNI

Many modern CNIs and observability agents use **eBPF** to process packets, network flows, or traces. Certain BPF operations require special capabilities; modern kernels include **`CAP_BPF`** and **`CAP_PERFMON`**, while older kernels or specific features may rely on **`CAP_SYS_ADMIN`** or **`CAP_NET_ADMIN`**.

### 8.1. Distinguishing Two Workload Classes

- **Business Pods:** serving APIs, processing orders, running batch jobs; typically **need no `BPF`/`NET_ADMIN`/`SYS_ADMIN`**.
- **Trusted node networking agents:** CNIs, eBPF observability, or security sensors; may require elevated rights to attach programs, manage maps/interfaces, or access host networking.

Giving elevated rights to a node networking agent does **not** mean **every Pod on the node** should receive the same capabilities.

### 8.2. Risks of Granting Agent Rights to Apps

If an app Pod holds `CAP_BPF`/`SYS_ADMIN`/`NET_ADMIN` unnecessarily:
- The interaction surface with the kernel/control plane grows.
- Potential interference with telemetry or datapaths increases under matching conditions.
- An app compromise can cause more severe impact within the network namespace/runtime.
- Demonstrating least-privilege compliance becomes harder.
- Audit or Pod Security policies will reject the workload.

**Do not assume `CAP_BPF` alone bypasses or replaces all CNI authorization.** BPF operations depend on program/attach types, kernel, namespaces, seccomp, LSMs, and host permissions.

### 8.3. Architectural Choice

Place privileged agents in **node-level managed DaemonSets/host processes** under dedicated governance, minimal RBAC, signed/verified image provenance, and node pool isolation where needed—never widen permissions across entire application namespaces. Restrict permissions to modify those DaemonSets and sensitive volumes/`hostPath`s.

## 9. Pod Network Namespace: Scope of One Privilege

A Kubernetes Pod containing one or more containers typically shares:
- **Pod IP** and network interfaces in the Pod network namespace.
- **Loopback**: container A can call a `localhost` port bound by container B when applicable.
- **TCP/UDP port space**: containers cannot bind conflicting IPs/ports simultaneously.
- **Routing/iptables rules** inside the namespace, per permitted capabilities and policies.
- Certain namespaced network sysctls per kernel/policy.

~~~mermaid
flowchart TB
    subgraph POD["Pod network namespace 10.244.8.10"]
      APP[Application container\nNET_ADMIN: absent]
      SIDECAR[Proxy sidecar\nspecial rights only if justified]
      ROUTE[Interfaces / routes / sockets / local redirects]
      APP --> ROUTE
      SIDECAR --> ROUTE
    end
    VETH[Pod veth / CNI datapath] --- POD
    VETH --> HOST[Node networking / CNI enforcement]
    HOST --> NET[Cloud VPC / Services]
~~~

### 9.1. Security Issues When Sharing a Network Namespace

A compromised container can:
- Connect to services listening on **`localhost`** inside the same Pod if those services lack authentication.
- Originate requests from the same Pod IP; Pod-level flow logs struggle to distinguish which container sent traffic.
- Modify shared network settings if granted `NET_ADMIN`.
- Exhaust shared connection quotas/budgets.

Therefore, **a Pod is a critical trust boundary**; never place workloads of conflicting trust levels in the same Pod merely to save resources.

### 9.2. Network Namespaces Do Not Isolate the Whole Kernel

Containers still share the node's kernel (unless using VM/sandbox runtimes with separate mechanisms). User namespaces, seccomp/LSMs, cgroups, and runtime restrictions remain necessary. **Never equate "having its own network namespace" with "having its own kernel".**

## 10. `hostNetwork`, `hostPort`, and Special Network Paths

### 10.1. `hostNetwork`

**`spec.hostNetwork: true`** lets a Pod use the node's network namespace. While valid for certain node network agents, for normal apps:
- Node IPs/port spaces are exposed directly.
- Applications can bind or listen on host interfaces per permissions and addresses.
- Pods see node-local network paths unlike regular Pods.
- Core NetworkPolicy enforcement for `hostNetwork` **varies by CNI**; do not assume full coverage.
- Combined with `privileged`/`NET_ADMIN`, risk of altering host networking rises sharply.

### 10.2. `hostPort`

**`hostPort`** maps a node port to the Pod via runtime/CNI mechanics. It is not identical to `hostNetwork`, yet creates **host-level reachability** that can bypass intended Ingress paths if node firewalls/SGs allow it. Control allowed ports, address families, admission, and alternate routes.

### 10.3. `hostPID`/`hostIPC`/`hostPath` and Privilege Levels

- **`hostPID`/`hostIPC`** share additional host namespaces, raising risk of observing/touching node processes/IPC depending on privileges.
- **`hostPath`** can expose sensitive directories such as container/network runtime sockets or host filesystems.
- **`Privileged`** bypasses many runtime restrictions and expands device/kernel access.
- **`CAP_SYS_ADMIN`** is a sweeping capability, not a "modify routes only" toggle.

Regular Pods should **omit** these fields absent a verified requirement. Platform CNIs/agents needing elevated privileges should use **dedicated namespaces/system service accounts, trusted images, and audited policy exceptions**.

## 11. Sample `securityContext` for Apps Needing No Network Capabilities

Reference baseline for an application workload:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      hostNetwork: false
      hostPID: false
      hostIPC: false
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example/orders-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              memory: "512Mi"
~~~

This is an **educational template**. Test image compatibility with non-root execution, writable paths, filesystem ownership, health probes, read-only rootfs, and entrypoint. If temporary writes are required, mount an appropriate `/tmp` volume per policy rather than stripping the entire `securityContext` just to make the app run.

### 11.1. Why Does Each Field Matter?

| Field | Intent | Limitation |
|---|---|---|
| `runAsNonRoot: true` | Rejects running as UID 0 via kubelet/runtime checks | Does not itself drop granted Linux capabilities |
| `runAsUser`/`runAsGroup` | Selects explicit UID/GID | Depends on image and file permissions |
| `allowPrivilegeEscalation: false` | Prevents privilege escalation via `exec` using `no_new_privs` where applied | Does not revoke already-held rights; has semantics/exceptions with `privileged` or `CAP_SYS_ADMIN` |
| `capabilities.drop: [ALL]` | Drops runtime default capability sets | Does not block ordinary TCP/UDP networking |
| `privileged: false` | Disables privileged mode | Insufficient alone to guarantee no risky capabilities were added |
| `seccompProfile: RuntimeDefault` | Applies runtime's default seccomp profile where supported | Exact syscall profile varies across runtimes |
| `readOnlyRootFilesystem: true` | Reduces ability to write to root filesystem | Not core to all Pod Security Standards and does not block egress |
| `hostNetwork`/`hostPID`/`hostIPC: false` | Avoids sharing respective host namespaces | Does not replace kernel/runtime isolation |

**No single field proves a Pod is safe.** Pods must be evaluated across **init containers, ephemeral containers, sidecars, volume mounts, admission policies, CNI, and workload identity**.

### 11.2. Container Port 8080, Service Port 80

Service port 80 or Ingress 443 can target `containerPort` 8080/8443. Thus a Pod does not inherently need `NET_BIND_SERVICE` even when users hit ports 80/443 externally.

## 12. Minimal Exception When Binding a Low Port Is Truly Required

If an image must bind a low port in its network namespace—after verifying kernel thresholds and confirming migration to a high port is impossible—consider:

~~~yaml
securityContext:
  runAsNonRoot: true
  allowPrivilegeEscalation: false
  privileged: false
  seccompProfile:
    type: RuntimeDefault
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
~~~

**This snippet illustrates `container.securityContext`** and must be placed at the proper level in a real manifest. Do not put `capabilities` directly under Pod-level `spec.securityContext` assuming the runtime applies it; Kubernetes defines **`capabilities`** on **container-level `securityContext`**.

You must demonstrate:
- The app actually binds a port in the privileged range in this environment.
- `NET_BIND_SERVICE` is the only capability needing addition.
- `NET_ADMIN`, `NET_RAW`, and `SYS_ADMIN` are not needed.
- Service/Ingress cannot remap to a higher `targetPort`.
- Pod Security Admission and security tests accept the exception.
- `hostNetwork` is not enabled merely to bind a low port.

Whenever unprivileged ports are feasible, **`drop ALL` with no additions** remains the cleanest baseline.

## 13. Pod Security Standards: Privileged, Baseline, and Restricted

Kubernetes **Pod Security Standards (PSS)** define Pod security profiles standardizing limits on privileged containers, host namespaces, capabilities, seccomp, and key `securityContext` fields.

| Profile | Purpose | Meaning for Network Capabilities |
|---|---|---|
| **Privileged** | Essentially unrestricted under PSS | Unsuitable as a multi-tenant workload baseline |
| **Baseline** | Blocks known dangerous escalation configs | Restricts which capabilities can be **added**; `NET_ADMIN`/`NET_RAW` are outside the permitted add list |
| **Restricted** | Adds hardening and least privilege | Containers must **`drop ALL`**, adding only **`NET_BIND_SERVICE`** per policy; requires non-root and compliant seccomp |

### 13.1. Key Restricted Requirements

For PSS **Restricted**, controls typically include:
- Non-privileged execution (`privileged` disallowed).
- Disallowing `hostNetwork`/`hostPID`/`hostIPC`.
- Disallowing `hostPath` per profile rules.
- Container/Init/Ephemeral `securityContext` meeting policy requirements.
- **`capabilities.drop: [ALL]`** mandatory across in-scope container types.
- Among addable capabilities, only **`NET_BIND_SERVICE`** is allowed under Restricted.
- **`allowPrivilegeEscalation: false`** where required, subject to OS/platform semantics and exceptions.
- Compliant non-root configuration.
- Seccomp **`RuntimeDefault`** or **`Localhost`** per standard; `Unconfined` prohibited under required profile.
- Conditions on volumes, sysctls, and `hostPort` per policy version.

**PSS details can evolve across Kubernetes versions and Pod OS types.** Verify the exact profile/version enforced in your cluster. On Windows platforms, some Linux-only `securityContext` fields apply differently; this lesson focuses on Linux Pods.

### 13.2. Does Baseline Allow `NET_BIND_SERVICE`?

PSS **Baseline** restricts which capabilities may be **added**; `NET_BIND_SERVICE` is on that permitted list. However, Baseline **does not mandate `drop ALL`** like Restricted does. Thus a Baseline-compliant Pod may not achieve Restricted-level capability least privilege.

### 13.3. "Restricted PASS" Does Not Prove Complete Security

PSS does not itself verify:
- That the CNI is enforcing NetworkPolicy.
- That the API enforces proper authentication/authorization.
- Whether the image contains vulnerabilities.
- Whether the service account holds overly broad cloud IAM scopes.
- Whether egress traverses proper proxies and firewalls.
- Whether business Pods enforce tenant-level data access control.
- Existing runtime admission exemptions or pre-existing workloads.

**PSS is an admission input control on Pod specs, not a substitute for overall security architecture.**

## 14. Pod Security Admission: `enforce`, `audit`, and `warn`

**Pod Security Admission (PSA)** binds namespace labels to enforce Pod Security Standards by mode. It has three modes:

- **`enforce`:** rejects Pod creation/updates violating the policy within admission scope.
- **`audit`:** records violations in audit annotations/events per configuration.
- **`warn`:** issues user-facing warnings when requests violate the policy.

Conceptual namespace label example:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

**Never apply directly to production before inventorying workloads**, as enforcement may block rollouts of non-compliant init containers, sidecars, or agents. In live environments, **pin approved policy versions** using **`enforce-version`/`audit-version`/`warn-version`** labels and review during cluster upgrades; omitting version defaults to the system's "latest" interpretation.

### 14.1. PSA Rollout Path

1. Inventory Pods, init containers, ephemeral containers, and DaemonSets.
2. Pilot **`warn`/`audit`** before turning on `enforce` in production.
3. Categorize failures by capability, privileged flag, host namespaces, seccomp, user, and volumes.
4. Remediate images or workload specs, stripping unneeded rights.
5. Select a pilot namespace and execute positive/negative tests.
6. Enable `enforce` under controlled rollout; document explicit exceptions.
7. Watch for config drift and cluster version upgrades.
8. Monitor rejected deployments, workload health, and incident logs.

### 14.2. Exemptions Must Be Governed

PSA supports control-plane **exemptions** by user identities, namespaces, or `runtimeClasses` depending on deployment. System namespaces may host CNI agents legitimately needing host networking or strong capabilities. If exemptions are overly broad, anyone permitted to create Pods in those scopes bypasses intended checks.

**Never treat the namespace name `"kube-system"` as automatically safe to exempt broadly.** Inspect actual admission config and Kubernetes RBAC to verify who can deploy/modify exempted workloads.

### 14.3. PSA and Pre-Existing Workloads

Admission generally evaluates in-scope **create/update requests**. Adding Restricted labels to a namespace **does not immediately evict running Pods** nor retroactively rewrite their specs. Inventory existing Pods, plan rolling replacements, and verify policies apply to newly scheduled Pods.

## 15. Why NetworkPolicy Does Not Replace Dropping Capabilities

Core **Kubernetes NetworkPolicy** selects Pods and allows ingress/egress traffic by Pod/namespace/CIDR/port when supported by CNI. It governs **packet flows**, not revoking **`CAP_NET_ADMIN`/`NET_RAW`** from processes.

~~~mermaid
flowchart TB
    subgraph POD[Orders API Pod]
      APP[Process: drop ALL]
      NETNS[Pod netns: interface/route/sockets]
      APP --> NETNS
    end
    NETNS --> CNI[CNI enforcement: NetworkPolicy]
    CNI --> FW[Cloud security group / firewall]
    FW --> DB[(Approved DB)]
    PSA[Pod Security Admission] -.Validates spec.-> POD
    LSM[Seccomp + AppArmor/SELinux] -.Restricts process.-> APP
    APPID[Workload identity / mTLS] -.Authenticates app.-> DB
~~~

### 15.1. Four Cases to Distinguish

| Capabilities in Pod | NetworkPolicy | What Can Happen |
|---|---|---|
| `drop ALL` | No isolation | Process lacks kernel privileges yet can still open normal connections widely |
| Holds `NET_ADMIN` | Default-deny egress | Process can alter scoped network settings, though out-of-policy traffic may still be dropped by CNI |
| `drop ALL` | Egress allowlist | Minimal kernel privilege, flows reach only approved targets when CNI enforces |
| `privileged`/`hostNetwork` | Standard Pod policy | Risks outside normal enforcement model/coverage requiring separate verification |

**Never claim `CAP_NET_ADMIN` automatically bypasses every NetworkPolicy.** Equally, never grant `NET_ADMIN` assuming CNI will neutralize all risks from route/interface/packet manipulation.

### 15.2. Limits of Pod-Level Traffic Attribution

Multiple containers in a Pod share one **Pod IP**; NetworkPolicy selects whole Pods, and flow logs often attribute traffic by Pod UID rather than container ID. If a sidecar and application have distinct permissions/data, Pod-level egress policies may not separate them cleanly.

Mitigations include:
- Separating workloads of different trust levels into distinct Pods.
- Enforcing service identity/app authorization per logical service.
- Scoping capabilities per container and avoiding shared host mounts.
- Using managed telemetry tools capable of fine-grained attribution rather than assuming Core NetworkPolicy has container-level rules.

## 16. Init Containers, Sidecars, and Ephemeral Debug Containers

Containers that do not serve business requests directly still impact Pod security.

### 16.1. Init Containers

An init container running before application containers can:
- Adjust file permissions.
- Prepare configuration.
- Configure network redirects in certain mesh deployments.
- Check dependencies or startup prerequisites.

If an init container holds **`NET_ADMIN`/`privileged`**, it can establish network settings persisting once the application starts, due to the shared network namespace. Therefore, **"app container drops `ALL`" is insufficient if an init container stays privileged and can alter network paths**.

### 16.2. Sidecar Containers

A sidecar may act as a TLS/mTLS proxy, logging agent, or local cache. Questions to ask:
- Does it hold **`CAP_NET_ADMIN`** to adjust redirect rules?
- Can **CNI-managed redirection** eliminate that capability inside the Pod?
- Does it listen on a `localhost` port reachable by the app or others?
- Does it mount the app's secrets or truststores?
- Do its logs leak raw Authorization headers/tokens?
- Can it reach the Kubernetes API or metadata services?

**Native sidecars** or init-based sidecar patterns have lifecycle semantics varying by Kubernetes version. Inspect actual runtime specs instead of guessing from container names.

### 16.3. Ephemeral Containers for Debugging

Kubernetes permits **ephemeral containers** when debugging running Pods in supported cases. They remain sensitive:
- Access to the debug subresource must be governed by RBAC.
- Admission/security policies can constrain their `securityContext`.
- Ephemeral containers generally share the target Pod's network namespace.
- Elevating a debug container to `privileged`/`NET_ADMIN` in production dramatically changes risk.
- Debugging sessions need auditing, tickets, approvers, and artifact retention rules.

**Never use debug exceptions as a permanent privilege path.** When packet capture is needed, prefer approved sensors with strict time and scope limits.

## 17. Seccomp, AppArmor, and SELinux: Blocking Operations Even When Routes Exist

### 17.1. Seccomp

**Seccomp** filters process syscalls. A profile blocks dangerous or unnecessary syscalls, while capabilities check authorization for permitted operations. Complementary layers:
- Missing required capability → kernel denies privileged operation per capability check.
- Holding capability while syscall is blocked by seccomp → operation still fails.
- Syscall allowed and capability present → still subject to LSMs, namespaces, and other kernel checks.

~~~yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
~~~

**`RuntimeDefault`** refers to the profile supplied by the container runtime, not an identical syscall list on every host. Test apps on the target runtime; if using a **`Localhost` profile**, distribute, version, and test it on appropriate nodes.

### 17.2. AppArmor

**AppArmor** uses profiles to restrict file/system operations per OS/kernel. Some Kubernetes versions provide native `securityContext` AppArmor fields; syntax and default behavior depend on version, runtime, and node support.

Do not assume a Pod runs under AppArmor if nodes have not enabled or loaded the profile. Never fall back to **`Unconfined`** just to silence an error without evaluation.

### 17.3. SELinux

**SELinux** enforces security labels/policies via mandatory access control. It helps separate processes/resources on supporting distributions/runtimes. A Pod with an SELinux label does not automatically get an egress allowlist; combine it with NetworkPolicy and firewalls.

### 17.4. Read-Only Filesystem and Non-Root

- **`readOnlyRootFilesystem`** reduces runtime modification of the container image filesystem, but does not block writes to writable volume mounts or stop outbound TCP/UDP connections.
- **`runAsNonRoot`** reduces root UID exposure, yet does not strip explicitly added capabilities.
- **`allowPrivilegeEscalation: false`** limits escalation across `exec`; it does not remove operations already permitted to the process.
- **`privileged: false`** does not prove an app lacks `NET_ADMIN` if that capability was added explicitly.

Evaluate the **combined set of fields** rather than assuming a default `securityContext: {}` constitutes hardening.

## 18. Network-Related Sysctls: Additional Kernel Controls

**`sysctl`** configures kernel parameters. Certain sysctls are **namespaced** and Kubernetes supports declaring them under **Pod-level `securityContext.sysctls`** within allowed scope. Others are node-wide/global or risk impacting workloads outside the Pod.

### 18.1. Examples of Impact

| Parameter/Group | Purpose | Risk If Configured Arbitrarily |
|---|---|---|
| `net.ipv4.ip_unprivileged_port_start` | Port threshold requiring `CAP_NET_BIND_SERVICE` in that namespace | Alters low-port privilege assumptions |
| `net.ipv4.tcp_*` | Namespaced/allowlisted TCP tuning depending on version | Affects performance, connections, and timeouts |
| `net.ipv4.ip_local_port_range` | Local ephemeral port range where supported | Port collisions/exhaustion if misconfigured |
| `net.ipv4.ip_forward` | Packet forwarding behavior in network namespace | Can enable unintended routing/forwarding if permitted |
| `net.netfilter.*` | Certain netfilter settings | Affects conntrack/NAT/firewalls within scope |

**There is no immutable "safe" sysctl list across all versions and CNIs.** Kubernetes separates version-specific *safe* sysctls from *unsafe* ones requiring kubelet/policy enablement. Even a namespaced sysctl is not automatically safe for all workloads.

### 18.2. Avoid Enabling Unsafe Sysctls Cluster-Wide

If enabling **`allowed-unsafe-sysctls`** on kubelet or equivalent policies, effects can reach neighboring Pods or nodes; ensure you:
- Restrict to dedicated node pools and owned workloads.
- Verify scheduler, node config, and admission controls.
- Document justification, reviewer, and rollback.
- Never apply node-level sysctls through unsupported Pod mechanisms.
- Measure impact on CNI, service mesh, probes, and neighboring workloads.

### 18.3. Conditional Pod-Level Sysctl Example

~~~yaml
spec:
  securityContext:
    sysctls:
      - name: net.ipv4.ip_unprivileged_port_start
        value: "0"
~~~

**Mechanism illustration only**, not a mandatory config. Before adopting, confirm the sysctl is allowed by your Kubernetes/kernel/CNI/runtime version and check network-namespace scope. Both **sysctls and `NET_BIND_SERVICE` can be avoided altogether** by running apps on unprivileged ports.

## 19. User Namespaces, Rootless Containers, and Host Boundaries

**Linux user namespaces** decouple UID/GID/capability mappings from the host per kernel rules. A process appearing as root inside a user namespace is not automatically host root. Still, effectiveness for Pods depends on **runtime/Kubernetes support, UID mapping, filesystems, CNI, and isolation details**.

### 19.1. When User Namespaces Help

- Mitigate risks when a container process runs as UID 0 internally.
- Scope capabilities to resources owned by that user namespace.
- Serve as an extra defense layer alongside seccomp, LSMs, and runtime isolation.

### 19.2. What Still Requires Attention

- Networking and Pod network namespaces may be set up by runtimes with different ownership/mappings.
- Operations touching host resources remain governed by host permissions.
- Host mounts/devices/sockets can bridge boundaries if left unrestricted.
- `NET_ADMIN`/`NET_RAW` differ significantly when scoped to a private namespace vs. sharing `hostNetwork`.
- CNI, CSI, and runtime support varies across versions and providers.

**Rootless containers do not mean NetworkPolicy enforces automatically**, and user namespaces do not replace RBAC-backed Kubernetes admission or network segmentation.

## 20. Kubernetes RBAC and Admission: Who Can Grant Network Privileges?

Even if an app runs hardened today, anyone allowed to patch a Deployment or create Pods can add `securityContext`/`hostNetwork` unless admission blocks it. Hence **Kubernetes API permissions belong inside the network security threat model**.

### 20.1. Resources to Protect

- Creating/patching **Pods/Deployments/DaemonSets/Jobs**.
- Patching the **`ephemeralcontainers`** subresource where enabled.
- Creating/modifying **NetworkPolicies** and CNI policy CRDs.
- Modifying **namespace labels** used for security selectors or PSA.
- Updating **ServiceAccounts** and token access permissions.
- Altering **`RuntimeClass`**, node selectors, and taints/tolerations.
- Accessing **`hostPath`**, CSI secrets, and host-networking agents.
- Editing **Ingress/Gateway/Services/NodePort/LoadBalancer** exposing host ports.
- Deploying privileged CNI/observability DaemonSets.

### 20.2. Separation of Duties

| Actor | Appropriate Permissions | Permissions to Restrict |
|---|---|---|
| Application developer | Propose/deploy baseline-compliant Deployments in team namespaces | Adding `NET_ADMIN`/`privileged`/`hostNetwork` themselves |
| Network platform operator | Manage CNI policies, node agents, and routing within scope | Reading arbitrary application secrets |
| Security policy owner | Manage admission/PSA, review exceptions, and audit | Issuing exceptions lacking owner/expiry |
| SRE | Read logs/debug per ticket, perform approved restarts/rollbacks | Permanent `cluster-admin` for everyone |
| CI/CD service account | Apply verified manifests strictly within scope | Wildcard RBAC or altering namespace admission labels |
| Break-glass admin | Time-limited incident privileges with full audit | Disabling all policies without post-incident review |

**Kubernetes RBAC authorizes API verbs/resources**, and does not inspect whether "`NET_ADMIN` is valid for this service". Validating Pod spec contents requires **PSA or a policy engine/admission webhook**.

### 20.3. Exception Governance

A legitimate exception such as a CNI DaemonSet requires:
1. Explicit owner and technical purpose.
2. Exact capabilities and namespace/node scope.
3. Justification why lower-privilege alternatives cannot work.
4. Image provenance/signing and runtime restrictions.
5. Narrow admission exemptions.
6. Monitoring/auditing and periodic review expiry.
7. Negative tests proving business workloads cannot inherit the privilege.
8. Rotation/replacement runbooks if the agent or its credentials are compromised.

## 21. Policy-as-Code: Detecting `NET_ADMIN` and `privileged` Before Deployment

**Policy-as-code** lets pipelines or admission inspect fields such as `capabilities.add`, `privileged`, `hostNetwork`, and `seccomp`. Common options include CEL admission policies, Gatekeeper, or Kyverno depending on cluster version and standards. Never apply version-incompatible YAML assuming enforcement works.

### 21.1. Pseudopolicy for Review

~~~yaml
# Pseudopolicy logic; NOT a valid ValidatingAdmissionPolicy/Kyverno manifest.
applies_to:
  namespaces: ["app-*", "orders-prod", "payments-prod"]
checks:
  all_container_types:
    - disallow_privileged: true
    - require_drop_capabilities: ["ALL"]
    - disallow_added_capabilities_except: ["NET_BIND_SERVICE"]
    - require_allow_privilege_escalation_false: true
    - require_seccomp: ["RuntimeDefault", "Localhost"]
    - require_non_root: true
  pod:
    - disallow_host_network: true
    - disallow_host_pid: true
    - disallow_host_ipc: true
exceptions:
  process: "security-reviewed"
  required: ["owner", "ticket", "expiry", "node-scope", "audit"]
  no_wildcard_exemptions: true
~~~

Turning pseudopolicy into real enforcement requires:
- Choosing an engine/schema matching the **exact Kubernetes version**.
- Covering **`containers`, `initContainers`, `ephemeralContainers`**, and Pod-level settings.
- Handling omitted/null fields, defaults, and inheritance/overrides.
- Designing tightly scoped exemptions for system DaemonSets.
- Testing create, update, and debug subresources.
- Checking warning/audit modes and admission failure behavior.
- Evaluating impact on operators/charts and managed add-ons.

### 21.2. How Policies Get Weakened

- Checking only `containers[]` while skipping `initContainers[]`.
- Checking only Deployments while missing raw Pods/Jobs/DaemonSets.
- Searching only for the string `NET_ADMIN` while missing `privileged`/`hostNetwork`.
- Exempting entire namespaces where developers can create Pods.
- Failing to protect permissions to alter namespace labels/admission policies.
- Letting users select an unmonitored API path/`RuntimeClass`.
- Admission webhook outage falling back to fail-open against policy.
- Ignoring pre-existing Pods/workloads already running before policy activation.

**Admission is a high-blast-radius control point.** Fail-open/fail-closed posture, webhook HA, metrics, and rollback must be engineered like any security-critical component.

## 22. Threat Modeling: What Can a Compromised Pod Do?

A sound threat model starts from assets, current privileges, namespace boundaries, network paths, and attacker capabilities. Never assume every Pod compromise yields root/`NET_ADMIN`/host access.

### 22.1. Assets

- API/DB/Secrets and workload identities.
- Pod network namespace, sidecar redirects, and TLS/mTLS keys.
- Node networking interfaces/routing/CNI datapath.
- Cluster control plane and Kubernetes API.
- Cloud metadata/IAM credentials.
- DNS resolvers, shared services, and egress gateways.
- Flow logs, audit logs, and IDS/IPS telemetry.

### 22.2. Scenarios

| Initial Capability | Key Concern | Mitigating Controls |
|---|---|---|
| Compromised non-root/`drop ALL` app | Calls allowed network destinations, abuses API permissions | NetworkPolicy, mTLS, authZ, least-privilege tokens |
| App holding `NET_RAW` | Raw packet operations within namespace limits | Drop `NET_RAW` when unneeded, seccomp, CNI |
| App holding `NET_ADMIN` | Alters network settings/routes/redirects within granted scope | Remove capability, dedicated helper, admission |
| Pod using `hostNetwork` | Broader interaction with host networking | Restrict `hostNetwork`, node firewalls, dedicated agents |
| Privileged Pod with host mounts | Broad host/kernel interaction surface | Deny `privileged`, restrict `hostPath`/`RuntimeClass` |
| CI token able to patch Pod specs | Can inject `NET_ADMIN`/`privileged` configs | RBAC + PSA/admission + approval |
| Compromised CNI/network agent | Potential wide datapath/telemetry manipulation | Supply-chain security, node scope, audit/HA |
| Compromised shared sidecar/proxy | Tampers with `localhost`/egress identity and traffic | Separate trust boundaries, mTLS, per-container hardening |

### 22.3. Verify Assumptions Instead of Guessing

Questions to test:
- Does the running container actually hold effective `NET_ADMIN`/`NET_RAW`, or does the image merely carry unused utilities?
- Is the process inside a Pod namespace or the host namespace?
- Are `privileged` mode, `hostPath`, or raw node access present?
- On which veth/host/eBPF/other hook does CNI enforce?
- Can the app open direct connections bypassing the service mesh gateway?
- Could held identities/certs/tokens still access data despite network limits?
- Who can modify Deployment/Pod/namespace labels?
- Do logs distinguish attempted vs. succeeded network operations?

**Never rely on "no NodePort exposed" to conclude a runtime lacks risky network privileges.** A Pod can be non-public yet still retain dangerous egress/internal reachability and kernel privileges.

## 23. Node-Level Networking Agents and Exception Boundaries

CNIs, kube-proxy, eBPF security sensors, and network controllers commonly run as **platform infrastructure** with elevated rights or host networking because they manage the datapath across many Pods. That is legitimate—and must stay separated from business apps.

### 23.1. Governance Principles for Node Agents

- Run in **system namespaces** with tightly restricted create/patch permissions.
- Use **audited DaemonSets or managed-agent mechanisms**.
- Audit `hostNetwork`, `privileged`, capabilities, and `hostPath` against exact operational needs.
- Configure admission exemptions/allowlists tied to **exact service accounts/images** where supported.
- Constrain node selectors/taints so agents run only on intended nodes.
- Monitor CNI/agent health, kernel compatibility, eBPF map usage, and route drift.
- Enforce image digest pinning, provenance/SBOM, and controlled update/rollback workflows.
- Protect agent credentials and API RBAC; never grant `cluster-admin` casually.
- Maintain incident plans since agent failures can disrupt networking across many Pods.

### 23.2. Never Copy Privileged DaemonSet Patterns to Apps

An `orders-api` workload does not need `NET_ADMIN` merely because the cluster's network plugin uses `NET_ADMIN`. The requirements of a **node dataplane manager** are fundamentally different from a **business request handler**.

### 23.3. Boundary Between Kernel Networking and User-Space Proxies

A CNI may enforce policy in host-level eBPF hooks while a service mesh enforces policy in a sidecar process or ambient gateway. Privileges differ at each point. When designing:
- Map the real **traffic path**.
- Identify which component truly requires kernel privileges.
- Identify which component needs only a TCP proxy and mTLS identity.
- Prevent direct bypasses and unauthorized network namespace modifications.
- Test across app compromise, agent restart, and failover scenarios.

## 24. Inspecting Pod Configs and Capabilities in a Read-Only Manner

In an authorized lab, start with **intended configuration in the Kubernetes API**, then compare against **process capability sets** and the **network dataplane**. Avoid jumping directly into editing `iptables`, routes, sysctls, or running privileged debug pods on nodes.

### 24.1. Inspect Pod Spec and Namespace Labels

~~~bash
# List Pods in an authorized namespace
kubectl get pods -n orders-prod -o wide

# Inspect description of an authorized Pod
kubectl describe pod orders-api-lab-0 -n orders-prod

# Inspect YAML spec to verify each container securityContext
kubectl get pod orders-api-lab-0 -n orders-prod -o yaml

# Inspect Pod Security Admission labels on namespace
kubectl get namespace orders-prod --show-labels
~~~

**Pod names are placeholders.** Outputs may reveal private IPs, image references, environment metadata, or internal details. Never publish raw YAML/logs unredacted. **Reading the spec alone does not prove the runtime enforces every control.**

### 24.2. Inspect a Process's Capability Sets

If the container includes file-reading tools, inspect PID 1 status:

~~~bash
# Read-only; PID 1 is the process in the container's PID namespace
kubectl exec -n orders-prod orders-api-lab-0 -c app -- \
  cat /proc/1/status
~~~

In the output, examine:
- **`CapInh`**
- **`CapPrm`**
- **`CapEff`**
- **`CapBnd`**
- **`CapAmb`**
- **`NoNewPrivs`** if present.

`Cap*` values appear as hexadecimal bitmasks. Utilities like **`capsh --decode`** can decode them if installed and permitted. Never decode one process and **assume the entire Pod shares those rights**: init containers, sidecars, and child processes can hold different capability sets.

### 24.3. Inspect Routes and Interfaces Without Modifying Them

~~~bash
# Execute only if the Pod includes these utilities
kubectl exec -n orders-prod orders-api-lab-0 -c app -- \
  ip -br link show

kubectl exec -n orders-prod orders-api-lab-0 -c app -- \
  ip route show
~~~

These commands do not alter state. However, **a Pod's route table does not show full CNI/node/cloud routing**, and cannot by itself prove whether traffic bypasses policies. Inspect only authorized assets.

### 24.4. Check Permissions to Create Privileged Pods

~~~bash
# Checks current permissions without creating objects
kubectl auth can-i create pods -n orders-prod
kubectl auth can-i patch deployments -n orders-prod
kubectl auth can-i update pods/ephemeralcontainers -n orders-prod
kubectl auth can-i update namespaces
~~~

A **`yes`** result on an API verb/resource does not mean admission allows `privileged`/`NET_ADMIN`; conversely, **`no`** in one context does not rule out elevated access via other credentials. Granting special capabilities requires **RBAC + admission + policy review**.

### 24.5. Read NetworkPolicy for Cross-Checking

~~~bash
kubectl get networkpolicies -n orders-prod
kubectl describe networkpolicy default-deny-egress -n orders-prod
~~~

Do not conclude a policy is enforced solely because the object exists: **the CNI must enforce it**, and multiple allow policies can unite. Pair manifest inspection with CNI flow logs and negative connectivity tests in a lab.

## 25. Comparative Example: Deployment Hardening and NetworkPolicy

Securing an Orders API should combine **two separate layers**: `securityContext` limits process privileges; NetworkPolicy limits connectivity. A `drop ALL` workload can still open TCP connections to routable targets if NetworkPolicy/firewalls permit.

### 25.1. Namespace Default-Deny Egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: orders-prod
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

With a supporting CNI and no conflicting allow policies, this isolates Pod egress in the namespace. It **does not strip a granted `CAP_NET_ADMIN`** and does not govern node image pulls.

### 25.2. Conditional DNS Allowlist

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-dns
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

Labels and DNS paths are **illustrative only**; NodeLocal DNSCache, DNS proxies, or CNI NAT semantics may require different rules. This NetworkPolicy **does not provide FQDN authorization** for Internet endpoints; it merely permits traffic to selected DNS Pods when the environment matches.

### 25.3. Reliability of Two Layers Together

For the same Orders Pod:

| Control | Kernel Operation Rights | Network Connection Rights |
|---|---|---|
| `drop ALL` | Reduces special capabilities | Does not automatically block egress |
| default-deny NetworkPolicy | Does not alter capability sets | Isolates egress when CNI enforces |
| DNS allow rule | Grants neither `NET_RAW` nor `NET_ADMIN` | Permits DNS queries to selected resolver |
| mTLS + app RBAC | Does not alter kernel routes | Authenticates service and bounds business actions |

**Both `securityContext` and NetworkPolicy are needed.** Neither layer fixes misconfigurations in the other.

## 26. Controlling Sidecar Traffic and Metadata Endpoints

A service mesh may use sidecar/ambient datapaths for mTLS and observability; cloud clusters often expose metadata/identity endpoints. Both determine **where elevated network permissions are permitted**.

### 26.1. Sidecars

If a mesh requires network redirection:
- Prefer **vendor-supported CNI-managed setup** if it avoids granting `NET_ADMIN` inside app Pods.
- If a helper must hold `NET_ADMIN`, enforce explicit namespace/role/owner/expiry and ensure the app container keeps `drop ALL`.
- Never treat mesh mTLS as automatic protection against route manipulation inside the Pod network namespace.
- Protect sidecar `localhost` admin/status ports.
- Never grant app Pods `hostNetwork` just for mesh convenience.
- Test for traffic bypasses, especially **IPv6, UDP, non-HTTP**, and direct socket paths per product.
- Track sidecar versions, `iptables`/`nftables` modes, CNI compatibility, and policy drift.

### 26.2. Cloud Metadata and Workload Identity

Granting **`CAP_NET_ADMIN`** does not itself grant cloud credentials. However, network reachability to metadata endpoints, service-account mappings, and IAM policies can introduce risk when a process is compromised.

Combine:
- Least-privilege workload IAM.
- Provider-specific controls on node/Pod metadata access.
- Avoiding mounting shared cloud credentials into unneeded Pods.
- Application SSRF protections.
- Egress policies toward metadata/private management endpoints.
- Cloud control-plane and network attempt auditing.
- Eliminating unneeded `CAP_NET_ADMIN`/`NET_RAW`/`SYS_ADMIN`.

**Never block metadata blindly** if workload identity depends on that path; confirm which targets are truly required and choose the lowest-privilege provider architecture.

## 27. Pod Security and Network Capability Test Matrix

The tests below form an **acceptance plan**, not a claim of completed execution. Scenarios involving `privileged`/`hostNetwork` must run only in **authorized, isolated labs** with admission/owner approval; never alter live node firewalls/routes. Record **cluster version, runtime, CNI, node OS/kernel, namespace, workload manifest, expected/actual results, and evidence**.

| ID | Scenario | Expectation | Evidence |
|---|---|---|---|
| P01 | App Pod configured with `drop ALL` | Capability sets reflect actual hardening | Spec and `/proc` status |
| P02 | App does not request `NET_ADMIN` | Admission/policy does not add `NET_ADMIN` | Pod spec + policy verdict |
| P03 | App does not request `NET_RAW` | No unexpected raw-network privilege | `CapEff`/`CapBnd` evidence |
| P04 | Non-root app listens on TCP/8080 | Runs without `NET_BIND_SERVICE` | App listener + spec |
| P05 | Public Service port 443 → `targetPort` 8443 | Pod needs no low-port privilege | Service/Ingress mapping |
| P06 | App attempts binding privileged port in lab | Behavior matches kernel threshold/capabilities | Kernel config + app logs |
| P07 | Narrow `NET_BIND_SERVICE` exception | Only approved capability is added | Manifest + admission |
| P08 | Init container lacks `drop ALL` in Restricted namespace | Detected/rejected per policy | PSA admission |
| P09 | Sidecar lacks `drop ALL` in Restricted namespace | Detected/rejected | Admission test |
| P10 | Ephemeral debug container violates policy | Controlled per cluster version/scope | RBAC/admission logs |
| P11 | Privileged Pod in Restricted namespace | Rejected at admission | Rejected manifest evidence |
| P12 | `hostNetwork` Pod in Restricted namespace | Rejected at admission | Rejected manifest evidence |
| P13 | Out-of-policy `hostPID`/`hostIPC` | Rejected at admission | Admission logs |
| P14 | `hostPath` on app Pod forbidden under Restricted | Rejected | Admission result |
| P15 | Baseline Pod attempts adding `NET_ADMIN` | Restricted per Baseline controls | PSA/audit |
| P16 | Restricted Pod drops `ALL` and adds only `NET_BIND_SERVICE` | Evaluated per policy | Admission + runtime |
| P17 | Legitimate privileged system agent | Covered only by narrow owned exemption | Exception inventory |
| P18 | Developer tries deploying app into exempted namespace | Blocked by RBAC/admission | RBAC/audit |
| P19 | Unauthorized edit to Pod Security labels | Does not weaken enforcement | Namespace audit |
| P20 | Admission webhook/PSS unavailable in lab | Fails in approved mode per policy | Admission monitoring |
| P21 | `RuntimeDefault` seccomp applied | Syscalls filtered per runtime profile | Runtime/spec evidence |
| P22 | `Localhost` seccomp profile missing on a node | Caught safely at rollout per policy | Node and admission events |
| P23 | App with read-only rootfs | Continues running with approved writable mounts | Filesystem/app metrics |
| P24 | Non-root container with unintended `NET_RAW` | Policy catches added capability despite non-root UID | Pod spec/CI |
| P25 | App and sidecar share Pod netns | Share routes/`localhost` per model | Namespace metadata |
| P26 | CNI enforcement with `drop ALL` Pod | Negative egress flow still blocked | CNI verdict |
| P27 | Pod holds `NET_ADMIN` while CNI enforces on host | Do not assume bypass; behavior verified per scope | CNI/datapath evidence |
| P28 | Workload using `hostNetwork` | Governed as special exception | Admission/host audit |
| P29 | Node networking agent restarts | Does not alter app `securityContext` | Workload spec + CNI health |
| P30 | Same namespace Pods with different labels | Admission/policy covers all container types | Label/policy audit |
| P31 | Kubernetes RBAC for updating `ephemeralcontainers` | Restricted to authorized operators | `kubectl auth can-i` + audit |
| P32 | ServiceAccount needing no Kubernetes API | Zero permissions and no unneeded token mount | Pod spec/RBAC |
| P33 | Kernel sysctl varies by version in lab | Behavior verified per namespace, no global node change | Config/namespace metadata |
| P34 | Pod IPv6 traffic | CNI/firewall enforces properly for IPv6 | IPv6 flows |
| P35 | Sidecar direct bypass without `NET_ADMIN` | CNI/proxy config and egress controls remain effective | Mesh/CNI logs |
| P36 | DNS over HTTPS to unauthorized target | Egress policy/gateway blocks per design | Proxy/firewall logs |
| P37 | Node image pulls | Proper node egress without relaxing Pod policy | Runtime/node logs |
| P38 | Autoscaling launches Pod on new node | PSS, capabilities, and CNI parity preserved | Deployment + new Pod evidence |
| P39 | Failover to standby region/cluster | Does not relax `NET_ADMIN`/privileged/`hostNetwork` | Policy drift tests |
| P40 | Monitoring/log pipeline drops data | Alert fires on missing telemetry | Collector/pipeline health |

**Never mark a test PASSED without empirical execution.** For tests requiring privileged capabilities, you can verify *admission rejection* or *process configuration* instead of executing risky network alterations. Negative tests must stay isolated in labs with rollback and approver sign-off.

## 28. Troubleshooting: Is the Blocker Capability, Routing, or Authorization?

### 28.1. Application Cannot Bind Port 80/443

**Possible causes:** non-root process lacks `NET_BIND_SERVICE`, differing kernel unprivileged port threshold, `hostPort`/`hostNetwork` collision, runtime security policy, or app never starts listener.

**Check:** actual container port, UID, `CapEff`, network-namespace sysctl, container logs, and Service `targetPort`. **Prefer switching the app to port 8080/8443** rather than enabling `privileged` or `NET_ADMIN` to "fix" it.

### 28.2. `ping` Fails After Dropping `NET_RAW`

**Possible causes:** `ping` binary requires a raw socket, differing kernel `ping_group_range`, ICMP blocked, or capability/runtime mismatch.

**Check:** process capability sets and real network paths; use application-relevant TCP/TLS checks rather than treating `ping` as the sole test. **Do not add `NET_ADMIN`** to fix `ping`.

### 28.3. Sidecar Reports Redirect Configuration Errors

**Possible causes:** legacy mesh init/helper lacks `NET_ADMIN`, CNI redirection not enabled, differing sidecar Pod lifecycle, or newly enabled Restricted policy blocks the init container.

**Check:** mesh deployment mode, admission events, exact container `securityContext`, node CNI status, and vendor guidance. Where supported, move setup to CNI-managed paths; never grant `NET_ADMIN` to the main app merely to let a sidecar start.

### 28.4. NetworkPolicy Blocks Traffic Even Though Process Holds `NET_ADMIN`

**Explanation:** permission to adjust network settings inside the namespace does not grant permission to traverse the CNI/host firewall datapath. Inspect interfaces/routes read-only, flow verdicts, and actual CNI hooks. Never infer bypass or broken enforcement solely from `CapEff`.

### 28.5. Pod Fails Creation After Enabling PSS Restricted

**Possible causes:** missing `drop ALL` on init/sidecar containers, `privileged` flag, incorrect `runAsNonRoot`, `allowPrivilegeEscalation`, missing seccomp, `hostNetwork`, or `hostPath`.

**Check:** admission warnings/audit/rejection listing the violating fields. Remediate the **specific container** and test the image; do not strip `enforce` from the whole namespace over one failing workload.

### 28.6. App Drops `ALL` Yet Still Reaches External APIs

**Explanation:** normal TCP/UDP client operations generally need neither `NET_ADMIN` nor `NET_RAW`. You need **egress NetworkPolicy, gateways/firewalls, DNS, and app authentication** to restrict destinations; `drop ALL` is not an Internet shutoff switch.

### 28.7. System DaemonSet Needs `privileged` Yet Admission Rejects It

**Possible causes:** namespace enforces Restricted, exemption is too narrow, or another image/`runtimeClass`/policy engine rejects it.

**Check:** security owner, DaemonSet manifest, exact required capabilities, PSA config, and admission logs. Create a **narrowly scoped approved exemption** instead of downgrading the profile for all apps.

### 28.8. Two Nodes Run Identical Pod Specs With Different Outcomes

**Possible causes:** differing kernel/runtime versions, default seccomp profiles, CNI health, user namespace support, AppArmor/SELinux policies, or Pod Security Admission drift.

**Check:** node/runtime inventories and policy-version pinning; test across multiple node pools. Never dismiss capabilities as "flaky" when runtime environments differ.

### 28.9. Network Sniffing Tool Runs in Debug Mode Yet Misses Target Traffic

**Possible causes:** missing `NET_RAW` or `NET_ADMIN`, wrong network namespace/interface, traffic traverses host-level CNI/overlay, TLS encryption, or missing sensor placement.

**Check:** tool scope, identity, granted permissions, and sensor placement. Never demand privileged `hostNetwork` in production just to "see everything"; use telemetry at the appropriate dataplane point.

### 28.10. Cloud Metadata Access Fails After Hardening

**Possible causes:** egress policy, IAM/workload identity setup, provider metadata protection, DNS/routes, or app relying on disallowed node credentials.

**Check:** intended identity design and required paths. Never open the entire Internet or grant `NET_ADMIN` to the app; fix **workload identity + routing policies** to match real requirements.

## 29. Analytical Scenarios and Suggested Answers

### Scenario A — Business API Holds `NET_ADMIN` "For Convenience"

A REST API Deployment holds `NET_ADMIN` because developers once needed to tweak routes while debugging.

**Analysis:** no ongoing operational need exists. Remove the capability from the app container, enforce `drop ALL` in the Pod spec, and pair scoped/approved ephemeral debug tooling with CNI/NetworkPolicy. Never leave broad kernel privileges in production.

### Scenario B — App Uses Port 80 So It Is Marked `privileged`

An operator sets `privileged: true` so a non-root app can open port 80.

**Analysis:** `privileged` is far too broad. Use `containerPort` 8080 behind Service/Ingress 80/443, or a narrow `NET_BIND_SERVICE` exception only when truly necessary and matching kernel thresholds.

### Scenario C — `drop ALL` Applied Yet Pod Still Connects to the Internet

The security team expected `drop ALL` to stop outbound TCP, yet the app still reaches external endpoints.

**Analysis:** Linux capabilities are not an egress firewall. Use NetworkPolicy/CNI/cloud firewalls/egress proxies with allowlists combined with application auth.

### Scenario D — Two Containers Sharing `localhost` in One Pod

An app container with zero special capabilities calls the sidecar's local proxy admin port on `localhost`.

**Analysis:** containers in the same Pod share a network namespace and loopback. Protect proxy admin APIs with authentication/port binding rather than assuming `localhost` is reachable only by the sidecar.

### Scenario E — `NET_RAW` Dropped Yet `ping` Still Succeeds

A `ping` test succeeds despite the Pod dropping `NET_RAW`.

**Analysis:** some Linux/`ping` versions use ICMP datagram sockets and `ping_group_range`. Verify privileges via process capability sets; `ping` succeeding does not prove raw-socket privilege.

### Scenario F — `NET_ADMIN` Inside a Regular Pod

A Pod holds `NET_ADMIN` without `hostNetwork`. A team assumes it can modify routes across the entire node.

**Analysis:** `CAP_NET_ADMIN` is scoped to the network/user namespace. It does not prove node-route control, yet remains sensitive toward co-located containers and namespace network settings, so remove it unless justified.

### Scenario G — `NET_ADMIN` Combined With `hostNetwork`

A non-infrastructure workload uses `hostNetwork` and holds `NET_ADMIN`.

**Analysis:** impact on host networking can be substantial; this is high risk. Block via PSS/admission, granting exemptions only to owned, tightly scoped trusted node agents.

### Scenario H — Init Helper Configures Redirects for Sidecar

The main app drops `ALL`; an init container still adds `NET_ADMIN` from an older mesh deployment.

**Analysis:** inspect both init containers and the shared network namespace. Prefer CNI-managed redirection where available and suitable; document and constrain any exception rather than trusting the main container policy alone.

### Scenario I — Restricted Namespace Checks Only Main Containers

A custom admission policy inspects `spec.containers` while skipping `spec.initContainers`.

**Analysis:** coverage is incomplete. Policies must inspect regular/init/ephemeral containers plus Pod-level fields, and admission must be tested across all workload kinds and subresources.

### Scenario J — Non-Root App Still Holds `NET_RAW`

An image runs as UID 10001 yet the Pod spec adds `NET_RAW`.

**Analysis:** non-root does not strip explicitly added capabilities. Enforce `drop ALL`, add only approved exceptions, and verify `CapEff` at runtime.

### Scenario K — PSS Baseline Mistaken for "`drop ALL`"

A Pod passes Baseline yet retains unnecessary runtime default capabilities.

**Analysis:** Baseline is not Restricted; Baseline restricts additions without demanding `drop ALL` as Restricted does. Enforce Restricted on app namespaces where feasible and inspect process capabilities.

### Scenario L — CNI Runs Fine Yet App Fails Startup After Enabling Restricted

The cluster CNI DaemonSet uses host networking; the Orders Pod hits Restricted and fails because its `securityContext` is incomplete.

**Analysis:** update the app manifest to comply properly; keep network agents under controlled separate exemptions. Never lower security across the entire app namespace to accommodate agents.

### Scenario M — Service Mesh mTLS Assumed to Replace `NET_ADMIN` Controls

An app keeps `NET_ADMIN` alongside mesh mTLS, and developers assume traffic always flows through the sidecar.

**Analysis:** mTLS provides transport/identity, not protection against local redirect tampering. Move redirection into a controlled CNI path, drop `NET_ADMIN`, and test bypass on the live dataplane.

### Scenario N — Admission Covers Only Deployments

Users still have permission to create raw Pods or patch ephemeral containers.

**Analysis:** admission policies must cover all corresponding API paths and workload types; RBAC must restrict create/patch subresources. Never lint Helm charts alone and claim admission is enforced.

### Scenario O — Debug Container Enables `hostNetwork` Because Flows Were Invisible

An SRE asks to enable `privileged` + `hostNetwork` on a production Pod to observe traffic outside the Pod namespace.

**Analysis:** escalating runtime privileges is not the default answer. Use managed CNI/node-agent network observability or lab reproduction; if an exception is genuinely essential, require approval, timeboxing, auditing, and revocation plans.

### Scenario P — Identical YAML Produces Different Behavior on Two Nodes

An older kernel/runtime node and a newer node have differing default seccomp profiles or privileged port thresholds.

**Analysis:** audit node runtimes, kernel capability behavior, seccomp profiles, and sysctl settings. Pin/test policies and upgrade systematically rather than granting blanket `privileged` exceptions.

### Scenario Q — App Does Not Need Kubernetes API Yet Mounts a Token

A database-only workload Pod still auto-mounts a broad service account token.

**Analysis:** apply least-privilege RBAC/identity and disable `automountServiceAccountToken` when unneeded; restrict Pod egress toward the API server and manage cloud workload identity separately. Capabilities do not substitute for API access governance.

### Scenario R — Failover Weakens Pod Security

The primary cluster enforces Restricted; the DR cluster enforces only Baseline and keeps broad `NET_ADMIN` exceptions.

**Analysis:** enforce security parity across IaC, PSA labels, and admission policies, testing both allowed and denied Pods during failover drills. HTTP 200 after DR does not prove security parity.

## 30. Runbook When Detecting a Pod With Unexpected Network Capabilities

### Phase A — Verification and Triage

1. Identify **cluster, namespace, Pod UID, owner, node, and deployment revision**.
2. Inspect **specs and every `securityContext`** across regular, init, and ephemeral containers.
3. Verify actual process capability sets where observation is authorized.
4. Check **`hostNetwork`/`hostPID`/`hostIPC`, `privileged`, `hostPath`, seccomp, and user namespaces**.
5. Determine legitimate purpose: business application, service mesh init, CNI node agent, or debug.
6. Cross-check PSA/admission policies, Kubernetes RBAC, change tickets, and audit trails.
7. Cross-check CNI NetworkPolicy, egress gateways, firewalls, service identity, and logs.
8. Check for route/interface alterations, unusual flows, or requests toward metadata/management endpoints.
9. Preserve evidence under access control and redact secrets from reports.

### Phase B — Mitigation

- For **unneeded `NET_ADMIN`/`NET_RAW` on business Pods**: prepare least-privilege manifests and controlled rollout/rollback.
- For **out-of-policy `hostNetwork`/`privileged` workloads**: coordinate with security/SRE to quarantine, block further instances via admission, and avoid destructive deletions that break infrastructure.
- For **node CNI agents**: confirm owner, image integrity, and required privileges; never shut down cluster-wide CNI/agents without a traffic recovery plan.
- For **suspected credential exposure**: assess/rotate/revoke tokens, cloud IAM, and service account permissions.
- For **lateral movement/egress abuse**: selectively tighten firewall/CNI isolation under incident policy while validating legitimate traffic.
- For **policy drift**: restore approved policy-as-code versions and lock down edits to namespace labels or admission exceptions.

### Phase C — Recovery

1. Permit needed business flows via NetworkPolicy rather than relaxing kernel privileges.
2. Deploy Pod manifests with hardened `securityContext` through lab/canary.
3. Verify application health, startup, readiness, and user-facing SLOs.
4. Confirm runtime process capability sets and admission verdicts.
5. Run negative tests for out-of-scope `privileged`/`NET_ADMIN`/`hostNetwork`.
6. Confirm CNI/mesh/firewall paths and telemetry cannot be bypassed.
7. Validate DNS, cloud IAM, TLS, and authorized API calls.
8. Confirm DR/failover clusters preserve equivalent profiles.

### Phase D — Post-Incident Review

Document root causes:
- Who granted the capability and why?
- Was it truly required or left over from debugging convenience?
- Did policies miss a Pod type or subresource?
- Were PSS Baseline/Restricted or exemptions misconfigured?
- Did the network datapath/sensors have blind spots?
- Which admission, RBAC, or CI checks were missing?
- Was there any impact on data, availability, or node kernels?
- Who owns remediation, target due date, and regression evidence?

Close the incident based on **verified runtime privileges and network enforcement**, not merely a YAML commit.

## 31. Common Mistakes

1. **Equating Linux capabilities with Kubernetes permissions.** Capabilities govern kernel process rights; RBAC governs the Kubernetes API.
2. **Assuming UID 0 always holds every capability.** Runtimes drop capabilities and restrict bounding sets.
3. **Assuming non-root means zero `NET_ADMIN`/`NET_RAW`.** Capabilities can still be added.
4. **Assuming `NET_ADMIN` automatically modifies host routing.** Scope depends on the network namespace.
5. **Assuming `NET_ADMIN` is harmless inside an isolated Pod.** It can alter shared Pod networking.
6. **Leaving `NET_ADMIN` on business apps for debugging.** Permanently widens kernel privileges.
7. **Enabling `privileged` merely to bind port 80.** Excessively broad for the requirement.
8. **Forgetting Service/Ingress can map external 80/443 to 8080.** Leads to unnecessary `NET_BIND_SERVICE` grants.
9. **Ignoring `ip_unprivileged_port_start`.** Low-port capability thresholds vary by environment.
10. **Assuming `NET_RAW` is required for every `ping`.** ICMP datagram sockets work without it in many setups.
11. **Assuming `NET_RAW` lets a Pod sniff the entire cluster.** Namespaces, interfaces, and CNI limit visibility.
12. **Running raw packet tools without authorization.** Diagnostics must stay tightly scoped.
13. **Assuming `CAP_BPF` alone enables all eBPF hooks.** Kernels, versions, and companion capabilities vary.
14. **Granting `SYS_ADMIN` to a network agent as "just one capability".** It is an extraordinarily broad privilege.
15. **Using `hostNetwork` for ordinary web APIs.** Increases blast radius and complicates Pod-style policy enforcement.
16. **Equating `hostPort` with `hostNetwork`.** Distinct mechanisms, yet both require exposure assessment.
17. **Assuming a separate network namespace means a separate kernel.** The node kernel remains shared.
18. **Co-locating workloads of differing trust inside one Pod.** They share loopback and Pod IP.
19. **Hardening the main app while ignoring init/sidecar containers.** Companion containers can keep dangerous privileges.
20. **Leaving `ephemeralcontainers` ungoverned.** Debugging can reintroduce privilege escalation.
21. **Assuming PSS Baseline mandates `drop ALL`.** Restricted requires `drop ALL`; Baseline only restricts additions.
22. **Treating PSS Restricted as a NetworkPolicy replacement.** It does not restrict network egress.
23. **Assuming NetworkPolicy strips `NET_ADMIN`.** It filters traffic, not process capability sets.
24. **Assuming a NetworkPolicy YAML object is automatically enforced.** The CNI must support and actively enforce it.
25. **Ignoring user namespaces, LSMs, and seccomp.** Risk must be assessed across all layers combined.
26. **Setting `allowPrivilegeEscalation: false` and assuming the process is unprivileged.** It does not remove existing rights.
27. **Switching seccomp to `Unconfined` to silence an app error.** Unnecessarily discards protection.
28. **Ignoring network sysctls and node-level settings.** They can shift privilege thresholds and packet paths.
29. **Placing privileged CNI agents in uncontrolled business namespaces.** Creates overly wide exemptions.
30. **Letting developers edit namespace PSA labels.** Allows weakening admission enforcement.
31. **Scanning only Deployments while ignoring raw Pods/Jobs/DaemonSets.** Leaves alternative creation paths unguarded.
32. **Omitting init/ephemeral containers in policy checks.** Creates content-validation bypasses.
33. **Overlooking admission fail modes.** Webhook outages can fail-open or fail-closed unexpectedly.
34. **Giving broad cloud/K8s tokens because the Pod uses `drop ALL`.** Kernel privilege differs from API identity.
35. **Leaving `localhost` admin APIs unauthenticated.** Co-located containers in the same Pod can call them.
36. **Ignoring CNI datapath and `hostNetwork` exceptions.** Normal Pod tests do not represent node agents.
37. **Testing only HTTP 200 without testing denied privileges.** Leaves admission enforcement unverified.
38. **Skipping multi-node/multi-kernel-version testing.** Default seccomp and capability behaviors vary.
39. **Granting exceptions without owner or expiry.** Temporary privileges turn permanent.
40. **Treating a `securityContext` edit as full incident closure.** Requires runtime readback and negative verification.

## 32. Implementation Checklist for Network-Capability Pod Security

- [ ] Inventory workloads, namespaces, owners, and data sensitivity.
- [ ] Identify which containers genuinely require special network capabilities.
- [ ] Do not grant `NET_ADMIN` to ordinary business APIs/workers.
- [ ] Do not grant `NET_RAW` absent an approved raw/packet socket requirement.
- [ ] Do not grant `SYS_ADMIN`/`CAP_BPF`/`PERFMON` to application Pods outside exceptions.
- [ ] Enforce **`capabilities.drop: [ALL]`** on containers within Restricted scope.
- [ ] Add `NET_BIND_SERVICE` only when low-port binding is genuinely required.
- [ ] Evaluate `containerPort` > 1024 paired with Service/Ingress port mapping first.
- [ ] Set `runAsNonRoot` and image-appropriate UID/GID.
- [ ] Set `allowPrivilegeEscalation: false` and `privileged: false`.
- [ ] Apply compliant seccomp (`RuntimeDefault`/`Localhost`) and validate against the real runtime.
- [ ] Evaluate AppArmor/SELinux/user namespaces where platform-supported.
- [ ] Audit root filesystem writability, writable mounts, and file capability bits.
- [ ] Prohibit `hostNetwork`, `hostPID`, `hostIPC`, and `hostPath` on ordinary apps.
- [ ] Require owner, port range, and exposure review for any `hostPort`.
- [ ] Audit **init containers and sidecars**, not solely the main container.
- [ ] Enforce dedicated RBAC/admission controls for ephemeral debug containers.
- [ ] Apply PSA Restricted to compatible app namespaces.
- [ ] Pilot with `audit`/`warn` and pin policy versions during PSA rollout.
- [ ] Keep CNI/node-agent exemptions narrow with owner, review, and audit trails.
- [ ] Prevent app deployers from modifying PSA namespace labels.
- [ ] Cover Pods/Deployments/Jobs/DaemonSets and subresources in admission policies.
- [ ] Enforce least-privilege ingress/egress NetworkPolicies.
- [ ] Verify CNI enforcement and `hostNetwork` behavior against vendor docs and tests.
- [ ] Enforce TLS/mTLS and application authorization; never trust private IPs alone.
- [ ] Minimize cloud metadata/IAM and Kubernetes API tokens.
- [ ] Avoid `NET_ADMIN` for sidecar redirection whenever CNI-managed mode is viable.
- [ ] Enable CNI/mesh/firewall telemetry and Kubernetes auditing with data minimization.
- [ ] Alert when new Pods add `NET_ADMIN`, `NET_RAW`, or `privileged`.
- [ ] Enforce guardrails on network sysctls and unsafe sysctls.
- [ ] Verify process `CapEff`/`CapBnd` in lab per process, container, and node.
- [ ] Test admission rejection for out-of-policy `privileged`/`hostNetwork`/`NET_ADMIN`.
- [ ] Confirm legitimate API/DNS/metrics traffic keeps flowing properly.
- [ ] Verify denied egress and lateral flows on regular Pods.
- [ ] Maintain policy parity across clusters, node pools, and DR/failover.
- [ ] Track justification, owner, expiry, and rollback for every exception.
- [ ] Keep node firewall/route hacks out of standard network incident runbooks.
- [ ] Re-run regression tests after Kubernetes/CNI/runtime upgrades.
- [ ] Include namespace trust boundaries and workload mutation permissions in security reviews.
- [ ] Never treat a PSS-compliant manifest alone as full-system security proof.

## 33. Quick Reference Glossary

| Term | Explanation |
|---|---|
| **Capability set** | Discrete kernel privilege sets held by a process |
| **CAP_NET_ADMIN** | Capability governing privileged network stack administration |
| **CAP_NET_RAW** | Capability governing raw and packet sockets |
| **CAP_NET_BIND_SERVICE** | Capability to bind privileged network ports per kernel rules |
| **CAP_BPF** | Capability governing privileged BPF operations on supporting kernels |
| **Network namespace** | Isolation domain for interfaces, routes, sockets, and many network settings |
| **User namespace** | Domain mapping UIDs/GIDs and scoping capability checks |
| **hostNetwork** | Pod shares the node's network namespace |
| **Privileged** | Runtime mode broadly expanding host/kernel access and privileges |
| **`securityContext`** | Kernel/runtime security settings configured per Pod or container |
| **PSS** | Pod Security Standards: Privileged, Baseline, Restricted |
| **PSA** | Pod Security Admission enforcing PSS via namespace labels/modes |
| **CNI** | Plugin/network dataplane providing connectivity and optionally NetworkPolicy |
| **NetworkPolicy** | Kubernetes API declaring ingress/egress traffic rules for Pods when supported by CNI |
| **Seccomp** | Syscall filter applied to processes |
| **AppArmor/SELinux** | Profile/label-based mandatory access control mechanisms |
| **LSM** | Linux Security Modules framework |
| **RBAC** | Role/verb/resource-based API authorization in Kubernetes |
| **Admission** | Control point evaluating requests before resources are persisted |
| **Service mesh** | Traffic identity/routing/telemetry layer typically using proxies or datapaths |
| **Egress gateway** | Policy enforcement point handling outbound traffic |
| **Pod UID** | Unique identifier for a Pod instance; distinct from reusable Pod IPs |

## 34. Summary

**Pod security related to network capabilities** requires separating **process kernel privileges** from **network connectivity permissions**. **`NET_ADMIN`** can modify networking within the granted namespace scope; **`NET_RAW`** governs raw/packet sockets; **`NET_BIND_SERVICE`** is a narrow exception for privileged ports depending on kernel settings. None of them automatically mean a Pod can reach every network, nor can any capability be assumed harmless merely because a Pod has an isolated IP.

For ordinary applications, the right starting baseline is **non-root execution, `drop ALL` capabilities, `allowPrivilegeEscalation: false`, appropriate seccomp, and no `privileged`/`hostNetwork`**, backed by **Pod Security Standards Restricted/Admission**, RBAC, and policy-as-code. For node CNI/observability agents that genuinely need elevated privileges, enforce **minimal scoped exceptions with owners, auditing, and testing**. To establish real defense-in-depth in **SECURITY_NETWORK_SECURITY**, pair these controls with **NetworkPolicy/CNI, firewalls/segmentation, TLS/mTLS, workload identity, egress governance, observability, and empirical testing of both permitted flows and denied privileges**.

**Completion is never proved by clean YAML or a single succeeding `curl` command**: you must prove processes hold only intended capabilities at runtime, Pod/host namespaces do not widen unexpectedly, admission rejects unsafe specs, and network traffic continues obeying policy across scaling, debugging, upgrades, and failovers.
