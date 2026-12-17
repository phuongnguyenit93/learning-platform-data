# Risks of Static Pods, DaemonSets, and Privileged Components

> **Context:** This lesson belongs to the **Kubernetes Boundaries** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security discipline across image design/build, vulnerability scanning, SBOMs, registry verification and distribution, Linux capabilities, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on workloads capable of **reaching every node or controlling host resources**: **kubelet-managed static Pods**, **node-scoped DaemonSets**, and **privileged components** such as networking, storage, and monitoring agents.

**Key message:** a Pod is a resource that “looks like Kubernetes,” yet its **creation path and governing authority** can be completely different. Static Pods are launched by kubelet from local configuration without passing through the API server's normal Pod creation flow. DaemonSets go through the Kubernetes API, controller, and admission, yet can distribute a privileged container across very many nodes. When a workload touches the host filesystem, container runtime socket, network namespace, or devices, the **container → node → cluster** boundary can be severely weakened.

> **Safety limits:** examples mentioning kubeadm path `/etc/kubernetes/manifests`, `hostPath`, and sockets are solely for risk identification. Never create or edit files in real static Pod directories, never modify kubelet config, and never launch privileged DaemonSets or mount runtime sockets in production to test. Labs use mock manifests, read-only audit questions, and explicitly authorized sandbox namespaces/clusters. Control-plane distribution varies across kubeadm, K3s, RKE2, OpenShift, and managed Kubernetes services.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **static Pods**, **mirror Pods**, **controller-managed Pods**, and **DaemonSet Pods**, identifying which entity owns create, update, and delete operations.
2. Explain the **kubelet/node filesystem ↔ Kubernetes API/admission/RBAC** boundary and why API audit logs alone cannot detect every static Pod.
3. Describe how DaemonSets determine eligible nodes, toleration mechanics, rollout impact, and the risk of errors or malicious images spreading across many nodes.
4. Identify the impact of `privileged`, `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort`, `mountPropagation`, Linux capabilities, runtime sockets, and device access.
5. Distinguish **Kubernetes RBAC/ServiceAccounts** from **host/root/kubelet/daemon privileges**, and understand why RBAC restrictions alone are insufficient if a node is compromised.
6. Design protections for control-plane components, CNI, CSI, log/metrics agents, device plugins, and security agents requiring host access.
7. Apply **Pod Security Standards/Admission**, admission policies, RBAC, image signatures/provenance, node hardening, network segmentation, and exception governance within proper scope.
8. Perform read-only audits of Pods/DaemonSets, labels/annotations, host mounts, security contexts, ServiceAccounts, and policy versions.
9. Write **allow/deny** tests and distinguish local static Pod manifest drift from API-driven DaemonSet spec/Pod drift.
10. Analyze node/DaemonSet compromise incidents, contain cluster-wide blast radius, recover with trusted images, and verify runtime state.

## 2. Opening Scenario: Two Ways to Put Code on a Node

Suppose a cluster has three worker nodes. The platform team needs a metrics collector on every node. One person creates a `node-metrics` DaemonSet; someone else drops a “monitoring-helper” YAML file into kubelet's configured directory to run a static Pod on one node.

~~~text
                      Kubernetes control plane
                             |
         API request -> admission -> DaemonSet controller
                             | 
             create DaemonSet Pods on eligible nodes
                     /         |          \
                 Node A      Node B      Node C

Kubelet on Node A -------------------------------+
   ^                                             |
   | local staticPodPath                         |
   | /etc/kubernetes/manifests/*.yaml            |
   +--> read manifest --> run static Pod at A    |
                                                 |
API server may display a mirror Pod <------------+
(but the mirror object is not the real source of control)
~~~

**Security difference:**

- A regular DaemonSet is created via the **API server**, giving API RBAC, admission, and auditing an opportunity to inspect the **submitted resource**.
- A static Pod is read by kubelet from a **node-local manifest**; an attacker with write access to `staticPodPath` can cause kubelet to launch a workload **without needing Kubernetes API Pod creation permissions**.
- A privileged DaemonSet, if compromised or given a tampered image, can create host exposure on **every selected node**, not just the initially attacked node.
- A static Pod can keep running when the API server is unreachable; the mirror Pod in the API is an **observability representation**, not a replacement for kubelet's authority.

**Core question:** Who has permission to alter the **source of truth**? Which admission/policies are genuinely enforced on that **workload creation path**? Which nodes will run the image, and what can the process read or write on the host?

## 3. Kubernetes Trust Boundary Map

~~~mermaid
flowchart TD
    U["User / CI / GitOps"] -->|"RBAC + API admission"| API["API server"]
    API --> DS["DaemonSet controller"]
    DS --> POD["Node-assigned Pods"]
    API --> AUDIT["API audit events"]
    HOST["Node administrator or compromised host process"] --> FILE["Kubelet staticPodPath"]
    FILE --> K["Kubelet"]
    K --> SP["Local static Pods"]
    SP -. "Mirror object, if API reachable" .-> API
    POD --> K
    K --> CRI["Container runtime / CRI"]
    CRI --> L["Host Linux kernel, network, filesystems"]
    CNI["CNI / CSI / device / node agents"] -->|"Often node privileges"| L
    POD -. "hostPath / sockets / host namespaces" .-> L
~~~

### 3.1. Independent Control Points

| Control Path | Who Holds Authority? | Typical Controls | Limitations to Understand |
|---|---|---|---|
| Creating Pods/DaemonSets via API | Kubernetes identities | RBAC, admission, API audit, quotas | Does not directly govern local static Pod manifest files on hosts |
| Static Pod file source | Kubelet and node administrators | Host filesystem ACLs, integrity monitoring, kubelet config management | API RBAC/PSA does not approve kubelet reading local files |
| Runtime execution | Kubelet → CRI/runtime | Node hardening, runtime policies, image pulls | Host root/runtime control can alter state outside the API |
| Network/volumes/devices | CNI/CSI, host OS, kubelet | CNI/CSI policies, LSM, seccomp, capabilities | Privileged agents and host sockets can weaken boundaries |
| Container API identity | ServiceAccount projected token | RBAC, token audience/TTL, admission | Does not govern host access once `hostPath`/sockets are granted |
| Image trust | Registry/CI/admission | Digest pinning, signatures/provenance, scanning | Valid images do not prove runtime flags and host mounts are safe |

### 3.2. What Does Node Compromise Mean?

Kubelet is responsible for running workloads on the node. If an attacker gains host/root admin rights or equivalent privileges on the node, they can attempt to modify `staticPodPath`, access runtime/container resources, locally mounted data, and workload information within the node's scope. The exact scope depends on the OS, user namespaces, encryption, kubelet credentials, CNI/CSI, and managed service model.

**Never equate “having permission to create a Pod in a namespace” with “having permission to modify the host.”** However, a privileged Pod with RW `hostPath`, runtime sockets, or host namespaces can create an escalation path from Pod privileges to node compromise.

## 4. What Is a Static Pod?

### 4.1. Configuration Source of a Static Pod

A static Pod is a Pod **managed directly by kubelet on a specific node** from a static Pod manifest configured on that node, typically files in the `staticPodPath` directory. In many clusters built with **kubeadm**, control-plane components such as `kube-apiserver`, `kube-controller-manager`, `kube-scheduler`, and `etcd` can run as static Pods.

**Environment-dependent:** managed Kubernetes services may run the control plane off worker nodes and deny users access to static manifests. Never assume `/etc/kubernetes/manifests` exists or contains the same Pods across all distributions.

### 4.2. Why Are Static Pods Needed?

Static Pods let kubelet start critical components **before or while the control plane is not yet available**, making them suitable for control-plane bootstrap components. Kubelet continues monitoring and maintaining the Pod according to the local manifest without relying on the standard scheduler or controllers.

### 4.3. A Static Pod Is Not a DaemonSet with YAML on the Host

| Aspect | Static Pod | DaemonSet Pod |
|---|---|---|
| Authoritative config source | Local kubelet source (usually a file) | DaemonSet object via Kubernetes API |
| Who decides which node runs it? | Presence of the manifest on that specific node | Controller calculates eligible nodes and creates Pods |
| Who manages the lifecycle? | Kubelet | DaemonSet controller + kubelet |
| API admission on source | Does not pass through normal API Pod creation | Passes through API admission for workloads/Pods |
| RBAC create/update | Not a prerequisite for kubelet reading local files | Controls who can create/update the DaemonSet |
| API delete Pod | Deleting the mirror object does not delete the static Pod source | Controller can create a replacement Pod to match desired state |
| API resources like Secret/ConfigMap | Static Pods cannot directly reference API objects like normal Pods | Can reference them subject to RBAC and resource constraints |
| Survival during API outage | Kubelet can maintain it from the local source | Running Pods can keep running; controller scheduling/updates depend on the API |

### 4.4. Design Limitations

Static Pods **are not controlled by standard controllers** like Deployments or DaemonSets. Per Kubernetes documentation, static Pods **cannot depend on other API objects** such as ServiceAccounts, ConfigMaps, or Secrets the way API-managed Pods do; kubelet does not take a local Pod specification and resolve API dependencies like a regular Pod.

This does not mean a static Pod cannot read **host-mounted files**: if the local static manifest includes `hostPath`, it can access host data according to node/runtime permissions. That is precisely the risk that must be constrained.

## 5. Static Pod Manifests, Kubelet, and Mirror Pods

### 5.1. Local Configuration Example (Read-Only Reference)

A node's kubelet may be configured with:

~~~yaml
# Illustrative kubelet config snippet; DO NOT modify a live kubelet.
staticPodPath: /etc/kubernetes/manifests
~~~

Kubelet watches this path and processes valid files as static Pod definitions. On kubeadm clusters, filenames such as `kube-apiserver.yaml` or `etcd.yaml` are commonly used. Filenames and config settings are not security controls; write permissions on the directory and files form part of the boundary.

### 5.2. Risk of Placing Backups Inside the Manifests Directory

Kubelet may process many files in `staticPodPath`, **not solely files ending in `.yaml`**. Copying an old manifest to `kube-apiserver.yaml.backup` inside the same directory can cause kubelet to parse both and trigger unintended behavior, especially duplicate Pod names/resources. When administering changes, store backups **outside the kubelet-watched directory** per safe platform procedures.

**Never add or edit files in this directory on a production control plane:** a bad manifest can break the API server or etcd.

### 5.3. What Is a Mirror Pod?

Kubelet attempts to create a **mirror Pod object** in the API server so the static Pod is visible via `kubectl`. Mirror objects typically carry metadata/annotations indicating their static source. However:

- The mirror Pod **is not** the source that launches the workload.
- Deleting the mirror Pod via the API **does not** stop kubelet from running the local static Pod; kubelet may recreate the mirror object.
- A static Pod can run without any mirror Pod appearing if the API server is unavailable or blocked.
- Never edit a static Pod via `kubectl edit pod` expecting the local manifest to update.

### 5.4. Two Observation Paths to Combine

~~~text
Node truth:
  kubelet config -> staticPodPath -> source files -> CRI containers

API view:
  mirror Pods (if successfully published) -> kubectl status/events
~~~

**Lesson:** when auditing static Pods, `kubectl get pods` is **one source**, not the complete picture. Node inventory, file integrity, kubelet logs, and runtime evidence must be cross-checked.

### 5.5. Distinguishing Pod Names with Mirror Suffixes

In common deployments, mirror Pod names append the node name to the static Pod name (e.g., `kube-apiserver-control-plane-a`). Never treat naming patterns or the `kube-system` namespace as definitive proof a Pod is static; inspect mirror annotations/source and local kubelet configuration when authorized.

## 6. Static Pods: Boundary with API RBAC and Admission

### 6.1. Why Low API Permissions May Still Be Insufficient

Suppose someone **lacks** Kubernetes RBAC `create pods` or `create daemonsets`. If they gain write access to the local `staticPodPath` on a node and kubelet reads that manifest, they can make kubelet launch a static Pod without creating a corresponding Kubernetes API request.

This is not a “magic bypass” available to someone with access only inside a normal container: the attacker needs a **host filesystem write path** or equivalent kubelet/daemon control. Still, a privileged workload, RW `hostPath`, or a compromised SSH account can create that path.

### 6.2. Where Do Admission Controls Apply?

Pod Security Admission, Validating/Mutating Admission Webhooks, and Gatekeeper/Kyverno (when deployed as API admission) inspect **requests arriving at the API server** within their configured scope. Local kubelet static Pods are not created via an API Pod create request, so **namespace PSA alone cannot guarantee local static Pods are blocked**.

This **does not** invalidate host/node-level kernel/runtime controls. It underscores the need to govern the **execution source**: host file permissions/integrity, kubelet config, node privileges, trusted images, and monitoring.

### 6.3. Mirror API Events Are Not Complete Auditing

If a static manifest is added by a host process, API audit logs may record only mirror Pod creation by kubelet or show no source modification at all. Answering “Who edited the static manifest?” requires host auditing/FIM/change records, not solely Kubernetes API audit logs.

### 6.4. Governance Rules

1. Write permissions on `staticPodPath` and kubelet config belong strictly to approved platform identities.
2. Manage manifests with clear owners, reviews, and change records; store backups outside the watched path.
3. Monitor drift/hashes/file creation and correlate with CRI/runtime.
4. Protect host credentials, node SSH access, the management plane, and secrets.
5. Separate break-glass procedures for control-plane changes with rollback and cluster availability plans.

## 7. Why Are Static Pods High-Risk Assets?

### 7.1. Control-Plane Blast Radius

In kubeadm-style control planes, static Pods may mount kubeconfigs/certificates, etcd data paths, and bind directly to host networking. An improper change or attack can compromise the availability and integrity of the **entire cluster**. Recovering etcd or the API server is far more complex than recovering a regular web Pod.

### 7.2. Node Persistence

If an attacker can persist a static Pod file on a node, kubelet will keep trying to run that workload across restarts as long as the config/source remains. Persistence does not depend on the attacker retaining an active Kubernetes API session.

### 7.3. Limited Admission Visibility

Strong API policies cannot substitute for protecting manifest files. If incident responders only delete the mirror Pod, an actor with host access can simply let kubelet recreate it. If the attacker can also alter kubelet config or host auditing, the exposure widens further.

### 7.4. Potential Host Data Exposure

Static Pods launched by kubelet can use host networking, `hostPath`s, or elevated privileges per their manifest and runtime controls. If the source is unprotected, they can become an access vector to node certificates, runtime directories, logs, persistent storage, or host sockets. Normal applications should never operate as static Pods.

## 8. DaemonSets: One Workload per Eligible Node

### 8.1. Legitimate Purpose

DaemonSets ensure a service Pod runs on **all or a targeted subset of eligible nodes**. Examples include log collectors, CNI/network agents, CSI node components, node exporters/metrics, security/monitoring agents, and device plugins. Node eligibility depends on selectors, affinity, taints/tolerations, platform policies, and scheduler/controller state.

### 8.2. Risk of “Node-Wide Propagation”

~~~text
DaemonSet desired spec
         |
         +--> Node A: Pod A (host access?)
         +--> Node B: Pod B (host access?)
         +--> Node C: Pod C (host access?)
         +--> Node D: Pod D (host access?)

Compromised image / bad spec / broad SA grant
         => repeated exposure wherever DaemonSet is scheduled
~~~

An unauthorized image change or `privileged + hostPath` settings in a DaemonSet can replicate the same exposure across many nodes. If the DaemonSet also runs on control-plane nodes via broad tolerations, the blast radius grows further.

### 8.3. Do Not Confuse DaemonSets with Static Pods

A DaemonSet is an API controller resource. In the standard flow, creating/updating a DaemonSet via the Kubernetes API is subject to RBAC/admission and logged in API audit events. The controller creates Pods and kubelet runs them. Even if the Pods hold high host privileges, the **desired source** remains the DaemonSet object, not a `staticPodPath` file on each node.

### 8.4. Node Placement Is Not Security Isolation

`nodeSelector` and node affinity constrain where workloads schedule, yet Node labels used for security goals must be protected and come from a trusted issuer. Taints/tolerations are primarily scheduling controls; they **do not prevent** a compromised container from communicating over the network to other nodes or altering the host if granted privileges.

## 9. DaemonSet Tolerations, Selectors, and Node Eligibility

### 9.1. A Toleration Is Not Host Authorization

~~~yaml
# DaemonSet Pod template snippet; illustrates scheduling intent only.
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      tolerations:
        - key: dedicated
          operator: Equal
          value: observability
          effect: NoSchedule
~~~

A toleration only permits a Pod to **be considered** for nodes carrying the matching taint; it does not force placement onto that node, does not imply IAM privileges, and does not prove the workload is safe.

### 9.2. DaemonSets Receive Automatic Tolerations

The Kubernetes DaemonSet controller can automatically add certain tolerations related to node conditions (such as not-ready/unreachable, disk/memory/PID pressure, or unschedulable) so node-level agents keep running when a node is unhealthy. Exact details depend on Kubernetes version and scheduling features; `hostNetwork` can also affect tolerations such as network-unavailable.

**Therefore, never conclude from an author's manifest that a DaemonSet cannot run on an unhealthy node just because no toleration was written manually.** Inspect the effective Pod spec and live controller state.

### 9.3. Control-Plane Nodes and Special Taints

If a DaemonSet carries an overly broad toleration, such as:

~~~yaml
# RISK ILLUSTRATION; never use as a default for DaemonSets.
tolerations:
  - operator: Exists
~~~

It can tolerate **a wide range of taints**, including those on control-plane or dedicated nodes if other constraints allow. Avoid blanket tolerations when an agent only needs worker nodes; define explicit node targets and exceptions and test placement.

### 9.4. Protecting Labels Used for Node Isolation

When placing sensitive workloads by node labels, protect **who can modify labels**. Properly configured Kubernetes NodeRestriction admission and the Node authorizer restrict kubelet from altering security-relevant labels itself; design label keys/prefixes per documentation and guard `cluster-admin` privileges.

Never treat an arbitrary label that a compromised node could apply to itself as proof the node belongs to a trusted security tier.

## 10. A Safe DaemonSet Manifest for Study and Review

### 10.1. Example Observer Needing No Host Privileges

The following manifest is for reviewing security flags; to run it in a sandbox, replace the placeholder image with an **organization-approved image pinned by real digest**, create an appropriate namespace, and ensure deployment authorization:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: lab-node-observer
  namespace: demo
spec:
  selector:
    matchLabels:
      app: lab-node-observer
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: lab-node-observer
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      hostNetwork: false
      hostPID: false
      hostIPC: false
      securityContext:
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: observer
          image: registry.example.invalid/team/lab-observer@sha256:REPLACE_WITH_TRUSTED_DIGEST
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c", "echo lab-started; sleep 3600"]
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            runAsGroup: 10001
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
~~~

This example intentionally avoids `hostPath`, host namespaces, `privileged`, and Kubernetes API tokens. `IfNotPresent` is not a supply-chain integrity gate; production requires verifying image signature/provenance and digest before deployment.

### 10.2. Review Table

| Setting | Illustrated Choice | Security Effect |
|---|---|---|
| `nodeSelector` | Linux nodes | Limits eligibility, does not create a trust boundary |
| `tolerations` | No blanket toleration | Reduces node-scope expansion, though automatic tolerations still apply |
| `hostNetwork/hostPID/hostIPC` | `false` | Preserves separate namespaces under standard configurations |
| `hostPath` | None | Does not expose host filesystem into container |
| `automountServiceAccountToken` | `false` | Reduces API token exposure when workload needs no API |
| `seccompProfile` | `RuntimeDefault` | Constrains syscalls per runtime profile |
| `capabilities` | Drop ALL | Reduces operations requiring Linux capabilities |
| `readOnlyRootFilesystem` | `true` | Limits container rootfs writability |
| `resources` | Requests/limits | Reduces resource-pressure risk compared to unbounded pods |

**A DaemonSet does not inherently require privileges.** If an observer only scrapes metrics over service HTTP/TLS, never grant kernel, host-process, storage, or runtime-socket access simply because it runs on every node.

## 11. DaemonSet Rollouts and Supply-Chain Blast Radius

### 11.1. A New Template Can Affect Every Node

When the Pod template changes (image digest, args, `hostPath`, capabilities), the controller replaces Pods per `updateStrategy`. With `RollingUpdate`, settings such as `maxUnavailable` (and `maxSurge` in supported versions) pace Pod replacement; `OnDelete` requires deleting old Pods through a controlled workflow before the new template runs.

**`RollingUpdate` does not make a malicious image safe**; it only changes rollout speed. Without release gates, a privileged DaemonSet receiving a bad image update can impact many nodes in a single rollout.

### 11.2. Broken CNI/CSI DaemonSets Can Prevent Self-Recovery

- A broken CNI node component can leave new Pods without networking or disrupt existing Pod connectivity depending on the plugin.
- A broken CSI node plugin can prevent mounting/unmounting volumes, impacting stateful workloads.
- A faulty node agent can exhaust CPU/memory, fill disks, or trigger `NodeNotReady`.
- Rollback becomes harder if the networking/volume plugin needed to pull or restart Pods is itself broken.

Therefore, when changing system components, maintain canary node pools, signed image digests, config backups/rollback paths, out-of-band cluster admin access, and pre-rollout availability checks.

### 11.3. Recommended Release Gate

~~~text
Reviewed source and dependencies
   -> trusted builder + SBOM/CVE triage
   -> signed image digest + provenance
   -> DaemonSet template/host access review
   -> canary nodes with host/runtime monitoring
   -> verify node health, CNI/CSI metrics, logs and traffic
   -> gradual rollout, pause/rollback when failed
~~~

An image signature does not prove `hostPath` and `privileged` in the manifest are safe; two independent approvals are required.

### 11.4. CPU Architecture Differences

A DaemonSet may run on both `linux/amd64` and `linux/arm64`. Map the OCI image index digest to platform-specific manifest digests and cross-check actual `imageID` on each node rather than relying on tags. An index digest does not necessarily match the platform-specific manifest digest.

## 12. Privileged Cluster Components: Who Truly Needs What?

### 12.1. Common Categories

| Component Category | Why Host Access May Be Needed | What to Inspect |
|---|---|---|
| CNI node agent | Configuring routing, netfilter, interfaces, eBPF dataplane | Network capabilities, host mounts, node isolation |
| CSI node plugin | Managing node volume mounts, kubelet plugin registration | Runtime paths, `mountPropagation`, host filesystems |
| Device plugin/GPU agent | Discovering and exposing hardware/devices | Device nodes, plugin sockets, and host privileges |
| Log collector | Reading node/container runtime log files | Read-only mounts strictly to required log paths, never full host root |
| Node metrics exporter | Reading subsets of `/proc`, `/sys`, host stats | Host PID/network visibility, metrics endpoint access |
| Security/runtime sensor | Observing syscalls/eBPF/processes | Kernel capabilities/LSM, data privacy, sensor integrity |
| Node problem detector | Reading node logs/status, possibly creating Events | API verbs/RBAC and host log scope |
| Control-plane static Pod | Starting API/scheduler/etcd in kubeadm model | Kubeconfigs, keys/certs, host networking, and backups |

Never treat “system namespace,” “official vendor image,” or “default DaemonSet” as guarantees of safety. Node agents can still have CVEs, excess privilege configurations, or supply-chain compromises.

### 12.2. Separating Real Necessity from Convenience Privileges

- A log collector that only reads logs from one directory: test `hostPath:ro` on that exact subtree or a log-streaming interface rather than granting `hostPath: /`.
- A metrics collector may use metrics APIs or limited `/proc` visibility without `CAP_SYS_ADMIN`.
- CNI/CSI may genuinely require kernel/mount operations: document the exact **syscalls, capabilities, paths, and socket APIs** needed and review per version.
- A node agent needing only `get/list/watch` on Nodes/Pods should never receive `cluster-admin`.
- Privileged components require provenance, signed digests, controlled rollouts, and stronger auditing than ordinary app Pods.

## 13. Privileged Containers: Relaxing Multiple Protections at Once

### 13.1. Do Not Deploy the Following Anti-Pattern

~~~yaml
# ANTI-PATTERN illustration; NOT a recommended configuration.
securityContext:
  privileged: true
~~~

Linux privileged containers are typically granted broad kernel capabilities by the runtime with relaxed device, LSM, and seccomp isolation compared to regular containers. Risk becomes especially severe when combined with RW `hostPath`, host namespaces, or runtime sockets. Exact blast radius depends on kernel, runtime, user namespaces, and other controls; it **does not automatically mean full cluster compromise**, yet requires top-level security approval.

### 13.2. Distinguishing Frequently Conflated Flags

| Flag | Primary Meaning |
|---|---|
| `runAsUser: 0` | Process runs as UID 0 within its user namespace mapping |
| `privileged: true` | Relaxes kernel/device privileges and runtime isolation far beyond UID 0 |
| `allowPrivilegeEscalation: false` | Restricts certain exec privilege escalation mechanisms where supported |
| `capabilities.drop: ["ALL"]` | Drops Linux capabilities; does not restrict `hostPath` or socket APIs |
| `seccompProfile: RuntimeDefault` | Restricts syscalls per the runtime's profile |
| `readOnlyRootFilesystem: true` | Restricts writes to container rootfs; does not make host volumes read-only |

Once `privileged: true` is granted, never claim “it is safe because we also set drop ALL/RuntimeDefault”: runtime behavior may override or ignore several flags. Verify effective runtime configuration and policies.

### 13.3. Pod Security Standards

**Baseline and Restricted** prohibit privileged containers. They restrict host namespaces, `hostPath`, and other settings per policy version. For system DaemonSets needing exceptions, isolate namespace/identity, assign owners, allowlist paths/rights, and avoid cluster-wide exemptions.

## 14. Host Namespaces: Network, Process, and IPC

~~~yaml
# RISK example for evaluation; DO NOT apply.
spec:
  hostNetwork: true
  hostPID: true
  hostIPC: true
~~~

| Flag | Shared Boundary | Consequence |
|---|---|---|
| `hostNetwork` | Host network namespace, IPs/ports/loopback | Reachability to node-local services, port collisions, altered firewall semantics |
| `hostPID` | Host process IDs/listing subject to permissions | Process reconnaissance; potential process interference with added privileges |
| `hostIPC` | Host IPC namespace | Access to IPC resources subject to permissions |

Host namespace flags **do not by themselves grant `CAP_SYS_ADMIN` or host root**; impact must be assessed alongside UID/user namespaces, capabilities, seccomp/LSM, and mounts. However, they significantly weaken default isolation boundaries.

### 14.1. `hostNetwork` and NetworkPolicy

Kubernetes NetworkPolicy follows the Pod/CNI network model. With `hostNetwork`, how CNI enforces policies can differ or lack the guarantees of standard Pod networking. Never assume a default-deny NetworkPolicy automatically blocks a `hostNetwork` DaemonSet; CNI-specific host endpoint protections, host firewalls, and sandbox tests are required.

### 14.2. `hostPort` Can Expose Ingress Across Every Node

A DaemonSet exposing `hostPort: 9100` for metrics can open that endpoint on every node where it runs, not solely behind an internal Service. Depending on interface binding and network policies, that can create a larger attack surface than intended. Prefer internal scraping with authentication/TLS, and verify IPv4/IPv6, node firewalls, and Service/Ingress paths.

## 15. `hostPath`, Kubelet Data, and Runtime Sockets

### 15.1. `hostPath` Is a Direct Bridge to the Node

`hostPath` mounts a node file or directory into a Pod. Paths such as `/`, `/etc/kubernetes`, `/var/lib/kubelet`, or runtime directories can hold sensitive configs, credentials, data volumes, and host control files. A `readOnly: true` mount blocks writes through that mount path, yet **does not stop reads or exfiltration**.

### 15.2. Dangerous Pattern That Policy Must Catch

~~~yaml
# ABSOLUTELY DO NOT DEPLOY.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-node-helper
  namespace: demo
spec:
  hostPID: true
  hostNetwork: true
  containers:
    - name: helper
      image: registry.example.invalid/team/helper:untrusted
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-root
          mountPath: /host
  volumes:
    - name: host-root
      hostPath:
        path: /
        type: Directory
~~~

This combines **`privileged` + host namespaces + RW host root + untrusted tag**. Such a Pod puts the node and co-resident workloads at very high risk; analyze this YAML only—never run it.

### 15.3. Paths and Endpoints Requiring High Vigilance

| Path or Endpoint | Potential Impact |
|---|---|
| `/etc/kubernetes`, control-plane keys/kubeconfigs if present | Credential/trust-root compromise |
| `/var/lib/kubelet` | Node-local workload storage, certain secrets/volumes/state |
| `/run/containerd/containerd.sock`, CRI-O sockets | Controlling the container runtime via API |
| `/var/run/docker.sock` on nodes running Docker Engine | Docker daemon API authority |
| `/proc`, `/sys` | Kernel/process/host visibility and sensitive actions with sufficient rights |
| `/dev` | Device access and driver attack surface |
| `/var/log` | Log data and potentially sensitive forensic evidence |
| CNI/CSI node plugin dirs/sockets | Network/storage agent communication and configuration |
| Root paths holding mounted PVs | Cross-workload and cross-tenant data |

Never assume these exact paths exist on every distribution; inventory the actual platform with read-only access.

### 15.4. Runtime Socket `readOnly: true` Is Not API Read-Only

A UNIX domain socket is an IPC endpoint. Mounting the Docker/containerd socket into a container with `readOnly: true` **does not prevent** a client allowed to connect from sending state-mutating API calls to the daemon. Remove socket mounts from normal applications; for specialized node agents, review protocol/API verbs and daemon permissions rather than relying on `ro` mode.

### 15.5. Mount Propagation

CSI node agents may require `mountPropagation: Bidirectional` to propagate mount events from the container back to the node. This capability increases risk and typically accompanies broad host access/capabilities. Never grant it to log/metrics/app DaemonSets just to “stop errors,” and never mount host root RW when only a managed directory is needed.

## 16. Linux Capabilities, Seccomp, LSM, and Node Hardening

### 16.1. Map of Frequently Over-Granted Privileges

| Privilege / Mechanism | Legitimate Use Case | Impact if Over-Granted |
|---|---|---|
| `CAP_NET_ADMIN` | CNI routing, firewall, interface configuration | Modifying network stack within the privileged namespace |
| `CAP_SYS_ADMIN` | Certain mounts/kernel operations | Very broad privileged kernel operations surface |
| `CAP_NET_RAW` | Raw sockets/network diagnostics | Sending/receiving raw packets unnecessarily |
| eBPF/perf-related capabilities | Runtime sensors or network monitoring | Kernel tracing/data exposure, potential dataplane impact |
| Host PID | Node diagnostics | Inspecting host processes; combined privileges enable interference |
| Read-only `hostPath` | Reading logs/metrics | Exposing secrets or out-of-scope data |
| Read-write `hostPath` | CSI/host management operations | Host data tampering/persistence |
| Runtime socket | Rarely needed by trusted node components | Runtime control API and container/volume operations |

These privileges carry semantics shaped by Linux kernel, user namespaces, runtime, and CNI. Never assume a capability always grants host-wide control while the process sits in a restricted namespace; evaluate **effective namespace + privileges + mounts**.

### 16.2. Need-Based Privilege Assignment Process

1. Document the exact kernel/host operations the agent must perform.
2. Start with non-root, dropped capabilities, `RuntimeDefault` seccomp, and zero host mounts wherever feasible.
3. Add only justified capabilities, paths, or host namespaces one by one.
4. Test on a canary node pool matching production kernel/runtime/LSM/CNI.
5. Record effective identity, blocked syscalls, SELinux/AppArmor denials, and network/volume test results.
6. Check whether combined permissions create an escalation path from Pod to node.
7. Scope IAM/ServiceAccounts separately from Docker/CRI sockets.
8. Version-control, review, and periodically audit privileged exceptions.

**Never “fix” `Permission denied` with `privileged: true` before identifying which syscall or path was rejected.**

### 16.3. The Node Kernel Remains Shared

A signed container image with proper seccomp does not eliminate vulnerabilities in the kernel, drivers, or CRI. Node hardening must include OS patches, current runtime versions, secure bootstrap, restricted management access, verified agents, node attestation where supported, logging, and secrets isolation.

### 16.4. Restricting Node Admin Privileges

Both API permissions to create/edit a privileged DaemonSet and host permissions to edit `staticPodPath` can impact the node. Govern **both authority sources**: Kubernetes RBAC/policies and host/cluster-management IAM/SSH/file permissions. Tightening one cannot compensate for leaving the other open.

## 17. ServiceAccounts, Node Identity, and Kubernetes RBAC

### 17.1. DaemonSet Pods Have an API Identity

A DaemonSet Pod can use a ServiceAccount token to call the Kubernetes API subject to RBAC and token audience/expiry. If no API access is needed, consider:

~~~yaml
# Pod template snippet, not a complete resource.
spec:
  serviceAccountName: node-observer
  automountServiceAccountToken: false
~~~

The ServiceAccount must exist in the namespace and be protected. Disabling automatic token mounting reduces one API credential leak vector; it **does not make `hostPath`/capabilities safe**.

### 17.2. When a ClusterRole Is Needed

Many CNI/CSI/observability node agents need `get/list/watch` on Nodes, Pods, or cluster-scoped resources, requiring a ClusterRole. That does not mean they need `cluster-admin`. Inventory each API group/resource/verb and separate read-only from write operations. Closely review grants touching `secrets`, `pods/exec`, `nodes/proxy`, `create/update/patch`, or custom resources controlling network/storage.

### 17.3. Kubelet Does Not Use a Pod ServiceAccount as Node Identity

Kubelet has its own authentication/authorization relationship with the API server, typically via its kubelet client identity/certificate. In properly configured clusters, **Node authorizer** and **NodeRestriction** limit which API operations a node identity can perform (such as restricting access to resources bound to Pods running on that node within design limits).

**Important:** kubelet/node compromise can expose local credentials and node-local data; the Node authorizer does not make host root unconditionally trustworthy. Never expose kubelet identity to application containers or reuse kubelet credentials as CI tokens.

### 17.4. API RBAC Does Not Control the Host Filesystem

A DaemonSet with RW `hostPath` or the runtime API socket can cause severe impact even if its ServiceAccount holds almost zero API permissions. Conversely, a Pod with no host access whose ServiceAccount holds `cluster-admin` can cause major harm via the Kubernetes API. Constrain **both axes**.

### 17.5. Cloud Identity and Metadata

On managed clusters, node agents may reach cloud IAM identities/metadata endpoints. Scope workload identities or node IAM roles by function and verify metadata service protections. Never assume `automountServiceAccountToken: false` blocks cloud credentials accessed via node metadata.

## 18. Pod Security Standards, Admission, and System Exceptions

### 18.1. What the Profiles Mean

| Profile | Typical Meaning | Impact |
|---|---|---|
| **Privileged** | Minimal PSS restrictions | Strictly for tightly governed trusted system contexts |
| **Baseline** | Blocks common risky host/privilege mechanisms | Disallows privileged mode, host namespaces, and `hostPath` per standards |
| **Restricted** | Stricter than Baseline for app workloads | Adds UID/capabilities/seccomp/privilege escalation limits per version |

Pod Security Admission (PSA) supports `enforce`, `audit`, and `warn` via namespace labels, with behavior tied to policy version. **Illustrative snippet, do not apply to production namespaces:**

~~~yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

`latest` shifts with cluster version; in production, review version pinning and policy rollout during upgrades. This YAML is only a metadata snippet, not a complete Namespace object.

### 18.2. Why Exceptions Are Part of the Design

CNI/CSI node agents often require privileges disallowed by PSS Baseline/Restricted. When an exception is necessary:

1. Scope it strictly to the trusted system namespace/identity and exact agent type.
2. Restrict who can create/update Pods/DaemonSets in that namespace.
3. Pin image digests, enforce signer/provenance policies, registry allowlists, and release approvals.
4. Bound host paths, capabilities, host namespaces, node pools, and priorities.
5. Maintain runtime monitoring, auditing, and access reviews.
6. Set expirations for temporary exceptions, revocation criteria, and negative tests.

**Warning:** a namespace broadly allowed to run `privileged` while many users can create Pods in it is a policy hole. A `kube-system` namespace or “platform” team name does not prove every container inside is trustworthy.

### 18.3. Limitations of PSA

PSA does not verify image signatures, check registry trust roots, guarantee least-privilege ServiceAccount RBAC, watch changes to `staticPodPath` files, or remove pre-existing Pods when policy tightens. Supplement it with image verification, policy-as-code, host integrity monitoring, CI gates, and runtime reviews.

### 18.4. DaemonSet Admission Must Check Two Layers

API admission can evaluate the DaemonSet object, and Pod admission evaluates Pods created by the controller. Depending on the policy engine, a rule targeting `Pod` does not necessarily reject a DaemonSet template at submission; conversely, a rule targeting `DaemonSet` may miss Pods from other controllers. **Test both the exact resource kind and effective Pods in a sandbox**, rather than dry-running one object and assuming all deployment paths are covered.

## 19. Control-Plane Components: Static Pods of Special Value

### 19.1. What Does Kubeadm Typically Place on Control-Plane Nodes?

~~~text
# Common filenames on kubeadm control-plane nodes; reference only.
/etc/kubernetes/manifests/
  kube-apiserver.yaml
  kube-controller-manager.yaml
  kube-scheduler.yaml
  etcd.yaml              (when using stacked/local etcd)
~~~

This is a common example, **not a guarantee** across other Kubernetes distributions; many managed services do not expose control-plane nodes. Kubelet monitors these manifests to keep those components running.

### 19.2. Highly Sensitive Host Access Paths

Control-plane static Pods may require host networking, kubeconfigs, PKI material, and etcd data paths depending on topology. If an attacker modifies a manifest or image reference, they can try to steal credentials, disrupt API availability, alter etcd connections, or run foreign code inside the same trust domain.

### 19.3. Maintaining Availability

On control-plane nodes:

- Never store backup manifests inside the watched directory.
- Never edit files just to watch how kubelet detects static Pods.
- Keep verified offline copies, version/change approval history, and recovery procedures.
- Manage etcd backup/snapshot integrity and test restores.
- Evaluate quorum/HA before modifying a control-plane member.
- Monitor kubelet logs, process/container `imageID`s, and node filesystem changes.

**Never run `kubectl delete pod kube-apiserver-*` to “do a clean restart” as a safe trick**; the mirror Pod may be recreated, while improper intervention on the control plane can cause an outage.

### 19.4. Node Compromise Can Bypass Namespace-Scoped Visibility

An attacker with sufficient host rights can edit source static manifests without complete API audit records. Send logs/telemetry to an append-only off-node destination with separate access controls so attackers cannot alter or wipe evidence. This is part of the threat model; simply enabling `auditd`/FIM without protecting the reporting agents does not guarantee detecting every host-level tamper.

## 20. Read-Only Inventory of Static Pods and DaemonSets

### 20.1. Viewing DaemonSets and Effective Pods via the API

On an authorized cluster:

~~~bash
# Read-only; output depends on RBAC and cluster.
kubectl get daemonsets --all-namespaces -o wide
kubectl -n kube-system get daemonsets -o yaml
kubectl -n kube-system get pods -o wide

# Pick an exact name from inventory to inspect spec/ownerReferences.
kubectl -n kube-system get pod <POD_NAME> -o yaml
~~~

**Never paste full YAML containing environment secrets/tokens into public tickets.** The last command contains a placeholder and should only be used for an actual Pod; DaemonSet Pods typically have `ownerReferences` pointing to the DaemonSet, whereas static/mirror Pods require inspecting source annotations and kubelet.

### 20.2. Fields to Record in Inventory

~~~text
namespace / workload / owner
kind: static Pod | DaemonSet Pod | other
nodeName, eligible node pool, taints/tolerations
image digest: OCI index and actual imageID
hostNetwork / hostPID / hostIPC / hostPort
privileged / runAsUser / capabilities / seccomp / AppArmor / SELinux
hostPath source+target+readOnly / mountPropagation / devices / sockets
serviceAccountName / automountServiceAccountToken / RBAC bindings
admission policy / exception owner / policy version
resource limits / priority / rollout strategy
approved artifact provenance and last change
~~~

Do not inventory only the primary container. Check `initContainers`, `ephemeralContainers` if present, sidecars, and every container in the Pod. A privileged init container can alter the host before a non-root application container ever starts.

### 20.3. Mirror Pod Annotations and `ownerReferences`

A static Pod's mirror Pod can often be spotted via annotations such as `kubernetes.io/config.source`, `kubernetes.io/config.mirror`, or kubelet-generated metadata. However, annotations/labels require source verification—never treat a Pod name alone as authoritative proof; exact metadata depends on Kubernetes version/source mode and may be absent if the API server cannot be updated.

Comparison:

~~~text
DaemonSet Pod:
  API object + controller ownerReferences + controller desired state

Static Pod:
  Local kubelet configuration + manifest file + CRI running state
  (mirror Pod is only an API representation when available)
~~~

### 20.4. Host-Side Read-Only Checks When Authorized

On a **sandbox node**, strictly with authorized host access:

~~~bash
# Read-only commands; run only when paths are actually managed per kubeadm.
sudo ls -la /etc/kubernetes/manifests
sudo stat /etc/kubernetes/manifests

# Inspect actual kubelet configuration through approved platform procedures.
# Do not edit/trigger static Pods and do not dump private keys/kubeconfigs.
~~~

Never hunt for or read PKI/Secret contents in production unless explicitly part of your duty. Host file hashing/integrity monitoring should use platform tools with strict ACLs/auditing and store evidence off-node.

### 20.5. Why `kubectl get pod` Is Insufficient

For static Pods, the mirror object may not exist if the API server is down. For DaemonSets, the desired template may have changed while some node Pods are still on an older revision. Therefore combine **API inventory + node runtime state + `imageID`s + file provenance + admission/release history**.

## 21. Checking Privileges and Host Access Without Modifying the Cluster

### 21.1. Read-Only Checks

~~~bash
# Read-only view of DaemonSet spec and Pods in an authorized namespace.
kubectl -n demo get daemonset lab-node-observer -o yaml
kubectl -n demo get pods -l app=lab-node-observer -o wide
kubectl -n demo describe daemonset lab-node-observer
~~~

When auditing a system DaemonSet, review at minimum:

- `spec.template.spec.hostNetwork`, `hostPID`, `hostIPC`.
- `spec.template.spec.containers[].securityContext.privileged` and `capabilities`.
- `spec.template.spec.volumes[].hostPath.path`, mount targets, and `readOnly`.
- `mountPropagation`, runtime sockets, and device mounts.
- Node selectors, affinity, tolerations, priorities, and update strategy.
- ServiceAccount/RBAC, projected tokens, and secret references.
- Image reference, signer/provenance, and `imagePullPolicy`.

### 21.2. Example Policy Evaluation Record

~~~yaml
# Illustrative record; NOT a Kubernetes resource.
workload: node-logs
kind: DaemonSet
namespace: platform-observability
nodeScope: approved-worker-nodes
imageDigest: "sha256:<verified-digest>"
privileged: false
hostNetwork: false
hostPID: false
mounts:
  - source: /var/log/containers
    target: /host-logs
    readOnly: true
serviceAccountPermissions: ["get:pods"]
securityReview:
  decision: CONDITIONAL_ALLOW
  owner: observability-platform
  expiresAt: "<review-date>"
~~~

This record expresses **policy intent**; it does not enforce host paths or RBAC on its own. Map it to real admission/IaC/cluster config and test effectiveness.

### 21.3. Safe Negative Tests

You do not need to deploy a real privileged Pod to prove a policy works. Use a **disallowed manifest clearly marked as a test fixture** against an admission/policy evaluator in a sandbox (using dry-run if supported by the admission controller). Expected outcome:

~~~text
App namespace:
  privileged=true           -> DENY
  hostPath=/                -> DENY
  hostNetwork=true          -> DENY unless exact approved exception
  unapproved runtime socket -> DENY

Approved system namespace:
  constrained CNI/CSI host privileges -> ALLOW only by reviewed policy
  unrelated user with create Pod      -> DENY via RBAC/admission
~~~

**Test identity, namespace, workload kind, and webhook effectiveness.** A dry-run rejected due to RBAC or syntax does not prove the policy blocks the security risk; record the rejection reason and request ID.

### 21.4. Checking “Which Capabilities Does the Pod Hold?” Is a Separate Step

Kubernetes YAML is desired spec; effective Linux capabilities, namespace flags, and seccomp behavior are enforced by the runtime/kernel. In a sandbox, you can inspect container runtime status or `/proc/self/status` inside an unprivileged test Pod; never escalate privileges just to check production, and remember rootless/userns/LSM alter semantics.

## 22. Drift and Detection: API, Kubelet, and Node Filesystem

### 22.1. Events to Monitor

| Signal | Source | Why It Matters |
|---|---|---|
| New/changed DaemonSet spec | Kubernetes API audit/GitOps | Adds images, tolerations, `hostPath`, or privileges |
| DaemonSet Pod revision drift | Controller/Pod inventory | Some nodes still run stale images/configs |
| `staticPodPath` file create/modify/delete | Host FIM/audit, config management | Kubelet can run Pods outside API admission |
| Kubelet config change | Host audit/reconciliation | Can alter `staticPodPath`, runtime endpoints, or certs |
| Mirror Pod appears/disappears | API/kubelet logs | Signals change, yet local source must be verified |
| New runtime container with no API owner | Node/CRI runtime inventory | Could be a static Pod, system container, or anomaly |
| New privileged/host namespaces | Admission/runtime inventory | Pod→host risk |
| Newly mounted runtime socket/RW `hostPath` | Pod specs/node inventory | Sensitive host control path |
| New cluster-wide RBAC grant | API audit/RBAC diff | Agent compromise could amplify blast radius |
| Anomalous node metadata/cloud IAM access | Cloud/host audit | Credential theft and lateral movement |

### 22.2. Comparing Desired vs. Effective State

~~~text
Desired DaemonSet:
  approved image digest A, privileged=false, /var/log/containers:ro

Effective Pod on Node C:
  image digest B, privileged=true, /var/lib/kubelet:rw

Result:
  SECURITY_DRIFT -> quarantine/reconcile/investigate
~~~

This hypothetical case illustrates comparison logic; causes could be an in-progress template rollout, a Pod created by another actor, node compromise, or stale inventory. Never jump to “attacker” without cross-checking `ownerReferences`, event timelines, CRI status, and logs.

### 22.3. Static Manifest Hash Catalog

Node bootstrap/host config management can maintain a catalog of hashes for **approved** manifests and alert on divergence. Ensure the catalog/hashes have integrity protection and governance **separate** from any compromised node; a file hash reported by an attacker-controlled host is not independent evidence.

### 22.4. Avoiding Audit Blind Spots

- API audit for all changes to DaemonSets/Pods/RBAC/admission policies.
- Node-level file integrity auditing for `staticPodPath`/kubelet configuration.
- Runtime/CRI event logs, process/host auditing, and `imageID` inventory.
- Security logs shipped to an off-node restricted store with trustworthy timestamps.
- Event correlation across GitOps deployments, image signing, API requests, and host changes.

**Never promise full detection against a host-root attacker if that same attacker can disable local agents.** Restrict node privileges, ship logs off-node, and use secure boot/attestation where supported.

## 23. Hardening Static Pods and Controlled Privileges

### 23.1. Protecting `staticPodPath`

1. Set restrictive ownership/ACLs; app/workload users must have zero write access.
2. Use configuration management, hardened node images, and versioned manifests.
3. Never keep backups or temporary manifests inside the watched directory.
4. Monitor FIM/auditing and kubelet config/versions.
5. Block untrusted CI jobs/containers from host paths or root runtime sockets.
6. Protect management credentials, kubelet client certs, and cloud node identity.
7. Maintain break-glass procedures and rollback/quorum plans for control-plane nodes.

### 23.2. Reducing System DaemonSet Privileges

1. Separate system agents from application namespaces.
2. Pin signed images by digest and verify SBOM/CVE/provenance.
3. Grant strictly scoped `hostPath`s, read-only for readers.
4. Allow `privileged`/`hostNetwork`/`hostPID` and `mountPropagation` only with documented necessity.
5. Limit ServiceAccount verbs/resources, cloud IAM, and secret visibility.
6. Configure appropriate node selectors/affinity and tolerations; avoid blanket tolerations.
7. Enforce Pod Security/admission restrictions and narrow, versioned exceptions.
8. Use canary rollouts, pause/rollback gates, node health SLIs, and runtime auditing.

### 23.3. “Two-Key” Principle for High-Risk Changes

For control-plane static manifests or high-impact privileged DaemonSets, require two distinct responsibilities: **content/source review** and **execution/platform approval**. Evidence can include change tickets, signed Git commits, CI policy gates, reviewer identities, canary test results, backups, and rollout windows.

**Never use approvals as a substitute for technical safeguards:** someone with host write, kubelet API, or `cluster-admin` access can still bypass GitOps. Close bypass paths via IAM/host access controls and drift monitoring.

### 23.4. Platform-Dependent Factors

- Managed Kubernetes: the cloud provider may manage the control plane, and some node agent host capabilities may not be tenant-visible.
- K3s/RKE2/OpenShift: control-plane components, manifests, node agents, and security profiles follow different conventions than kubeadm.
- Windows nodes: Linux capabilities/seccomp/SELinux/host namespaces do not apply identically.
- gVisor/Kata and sandboxed runtimes: threat boundaries and host access differ, yet never replace RBAC or host security.

Consult documentation for your exact distribution/version rather than copying kubeadm examples blindly across all clusters.

## 24. Scenario 1: Static Pod Appears Outside GitOps with No API Create Event

### 24.1. Hypothetical Context

~~~text
09:00 Security observes a new runtime container on control-plane node A.
09:05 kubectl shows mirror Pod 'node-helper-node-a'.
09:10 Kubernetes API audit contains no user create-Pod request.
09:15 Node file integrity monitor detects a new file under staticPodPath.
09:20 Analysis finds a host-level actor modified the manifest.
~~~

**Explanation:** static Pods are created when kubelet reads a local manifest. If the API is reachable, a mirror Pod appears in the API without any user `create Pod` request like a normal Pod. **Finding no user API request** does not prove no workload changed.

### 24.2. Hypotheses to Test

1. Legitimate configuration management/upgrade change missing a change record.
2. A backup file was left in the watched directory and kubelet attempted to load it as a manifest.
3. A host account or privileged Pod modified the source manifest improperly.
4. Kubelet `staticPodPath` was repointed elsewhere.
5. Telemetry/API audit time gap or misread mirror Pod metadata.

Never declare an attacker solely upon seeing a mirror Pod; cross-check host FIM, kubelet logs, runtime `imageID`, file owner/hash, and change approvals.

### 24.3. Appropriate Containment

- Preserve the manifest/hash, host audit, kubelet/runtime logs, and timestamps.
- Determine which host privilege was breached, isolate the node, and revoke credentials if needed.
- Never hot-edit control-plane manifests without a quorum/rollback plan.
- Restore approved manifests from an independent trusted source per platform procedure.
- Audit similar paths and Pod/runtime inventory across the cluster.

**Never rely solely on `kubectl delete pod`:** kubelet can immediately recreate the mirror object from the local source.

## 25. Scenario 2: Log Collector DaemonSet Elevated to `privileged`

### 25.1. Hypothetical Context

A log-collecting DaemonSet across 50 nodes needs to read `/var/log/containers`. Previously it had only:

~~~text
readOnly hostPath: /var/log/containers
hostPID: false
privileged: false
ServiceAccount: read-only subset
~~~

A pull request to Helm/charts or GitOps values accidentally enabled:

~~~yaml
# ANTI-PATTERN, do not apply.
securityContext:
  privileged: true
volumes:
  - name: host
    hostPath:
      path: /
      type: Directory
~~~

### 25.2. Risks

- An app needing only log reads gained host root and broad capabilities.
- If the collector image has a vulnerability or exposed credentials, attackers gain a path to affect nodes.
- The DaemonSet can roll out automatically across many nodes—including the control plane if tolerations are broad.
- Rolling back the manifest afterward does not guarantee nodes escaped exposure or lack persistence.

### 25.3. Risk Mitigation Steps

1. Block promotion/updates when policy detects unapproved `privileged` or `hostPath: /`.
2. If already rolled out, identify which Pods/nodes received the new template, runtime `imageID`s, and timestamps.
3. Consider containing affected agents while protecting node availability and observability.
4. Restore scoped RO mounts, dropped capabilities, and a trusted image digest; roll out via canary.
5. Audit node files, credentials, and anomalous runtime activity during the exposure window.
6. Fix the GitOps/Helm pipeline so policies validate rendered chart output and actual Pod specs.

**Never simply delete a cluster-wide monitoring DaemonSet** when it is a security-critical sensor: have an approved alternative telemetry/availability plan from the incident commander.

## 26. Scenario 3: System DaemonSet Uses an Overly Privileged ServiceAccount

### 26.1. Context

A node exporter has fairly narrow host mounts, yet its ServiceAccount holds a `ClusterRoleBinding` to `cluster-admin` “to read enough metrics.” The application suffers a vulnerability allowing an attacker to read the service account token.

**Risk:** the attacker does not need a host escape to use that token against the Kubernetes API with massive privileges if the token is valid and network-reachable. API risk is **independent** of mount/namespace privileges.

### 26.2. Risk Reduction

- Identify the exact metrics endpoints/API resources needed and trim verbs.
- Set `automountServiceAccountToken: false` if the app does not call the API.
- For apps needing the API, use projected tokens with platform-managed audience/TTL bound to workload identity.
- Never log tokens and avoid unnecessary Kubernetes Secret mounts.
- Monitor API audit logs by ServiceAccount identity; rotate/revoke/disable per incident response.
- Evaluate cloud IAM/metadata endpoints in parallel.

### 26.3. RBAC Pattern

~~~yaml
# Sample resource for scope reference only; review against app requirements.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: lab-node-observer-read
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list", "watch"]
~~~

A ClusterRole object alone **grants nothing** to a Pod; an approved binding is needed if actually used, and the role name is illustrative. Even `list/watch nodes` can expose sensitive metadata; avoid granting it if the observer does not need it. Do not apply to production just for learning.

## 27. Incident Response Runbook for Node-Level or DaemonSet Compromise

### 27.1. Roles to Engage

| Role | Responsibility |
|---|---|
| Incident commander | Severity, containment decisions, availability, communications |
| Platform/Kubernetes admin | Node/drain/taint, admission policies, DaemonSet recovery |
| Node OS/security team | Host auditing, file integrity, kubelet/`staticPodPath`, kernel/runtime |
| CI/Supply-chain team | Image provenance, signing, trusted rebuilds, GitOps |
| CNI/CSI owner | Verifying network/storage availability and node-agent rollouts |
| IAM/Secrets team | Kubelet/ServiceAccount/cloud credentials, rotation/revocation |
| App/service owners | Exposure assessment, data impact, customer-facing availability |

### 27.2. General Sequence of Actions

1. **Classify the source:** static Pod file, DaemonSet update, direct Pod, system controller, or unmanaged runtime process?
2. **Determine scope:** node pools, labels/taints, image digests, DaemonSet revisions, affected namespaces, and runtime permissions.
3. **Preserve evidence:** API/host audit logs, static manifest hashes, kubelet/CRI logs, admission events, and registry image/signature records.
4. **Contain control paths:** revoke compromised API/host/cloud credentials; pause related GitOps/rollouts/privileged releases.
5. **Contain nodes:** cordon/quarantine/isolate per incident plan; evaluate CNI/CSI/control-plane dependencies before draining.
6. **Assess privileges:** RW `hostPath`, runtime sockets, host namespaces, capabilities, ServiceAccount grants, and Secret access.
7. **Assess lateral movement:** kubelet/node credentials, cloud metadata, PVs, network control plane, and API changes.
8. **Recover from trusted sources:** trusted node OS/image, verified static manifests, or approved DaemonSet image + template.
9. **Controlled rollout:** canary/rolling changes, node health/readiness, Pod scheduling, PVC attach, and network connectivity.
10. **Verify:** actual `imageID`, effective Pod specs/security contexts, host file integrity, API/RBAC state, and residual privileged components.
11. **Revoke exceptions:** break-glass grants/tokens/host access and review any remaining unaddressed nodes.
12. **Post-incident review:** root cause, policy/rollout gaps, MTTR, alerting, and revised access reviews.

### 27.3. Caution with `kubectl drain`

DaemonSet Pods are not evicted in the usual way when draining nodes. `kubectl drain` typically requires `--ignore-daemonsets` in appropriate runbooks, yet **that flag does not delete DaemonSet Pods**. Static Pods/mirror Pods also have special lifecycles and are not managed or evicted like ordinary Pods.

Never treat `drain` as a tool to “wipe suspicious agents” or “recover static Pods.” In a CNI/CSI/control-plane incident, draining can break recovery; follow an approved plan and never run node-disrupting commands on production for learning.

### 27.4. Break-Glass for High-Risk Actions

If emergency control-plane node access or a privileged DaemonSet must be granted:

- Assign an owner, approver, and ticket.
- Bind strictly by identity, node pool/namespace, paths, and TTL.
- Ensure the image digest/signer is verified.
- Ship logs off-node and monitor actions.
- Document rollback/availability/quorum plans.
- Revoke after the incident and run negative tests.

Avoid open-ended `cluster-admin`/`privileged` grants to quickly patch a network or storage error.

### 27.5. Sample Evidence Record

~~~text
incident_id:         <internal-id>
observed_at:         <RFC3339 with timezone>
source_kind:         static-pod | daemonset | controller-pod | other
node/cluster:        <node, cluster identifier>
pod_uid/imageID:     <actual runtime values>
image_index_digest:  sha256:<if known>
platform_manifest:   sha256:<if known>
owner/approval:      <team, change ticket>
source_of_truth:     <file manifest hash or API object revision>
host_privileges:     <host namespaces, privileged, capabilities, mounts>
api_identity:        <ServiceAccount/Node identity if applicable>
admission_policy:    <version and exception>
impact:              <confirmed data/host/cluster effects>
evidence_uri:        <restricted forensic evidence store>
containment:         <actions, owner, timestamp>
runtime_verification:<node health, actual digest, policy result>
remaining_risk:      <approved exception or UNKNOWN>
~~~

Never store raw tokens, kubeconfigs/private cert keys, Kubernetes Secret data, or sensitive host filesystem contents in public reports.

## 28. Safe Practice Exercises (Labs A–O)

> **Scope:** all cluster, node, namespace, image, digest, and incident names below are hypothetical. Use only authorized sandboxes or tabletop analysis. Never create real static Pods, edit `/etc/kubernetes/manifests`, grant `privileged`/`hostPath: /` on real clusters, patch CNI/CSI DaemonSets, or delete/drain nodes just for a lab. Read/check `kubectl get/describe/auth can-i` commands must never expose Secret contents in logs or reports.

### Lab A — Identify the Pod Management Source

Given four workloads:

~~~text
W1: /etc/kubernetes/manifests/kube-apiserver.yaml on control-plane-a.
W2: DaemonSet node-metrics created via API in namespace monitoring.
W3: Deployment orders-api with replicas=3.
W4: Mirror Pod kube-apiserver-control-plane-a appearing in kube-system.
~~~

**Tasks:**

1. Classify each as static Pod, mirror Pod, DaemonSet, or controller Pod.
2. For each workload, state the source of truth and rollout mechanism.
3. Which cases undergo normal API admission at creation?
4. If mirror Pod W4 is deleted, does process W1 automatically stop?
5. If the API server goes down, what does kubelet continue maintaining?

**Answer:** W1 is a static Pod read by kubelet from a local manifest; W4 is the API mirror object representing W1, not the running source. W2 follows the DaemonSet controller, and W3 follows the Deployment/ReplicaSet controller via the API. Kubelet can maintain W1 even when the API server is unavailable; deleting W4 does not delete source W1.

### Lab B — Reading a Mirror Pod Without Touching the Control Plane

If an instructor-managed sandbox contains a mirror Pod:

~~~bash
# Read-only; never edit/delete the mirror or local manifest.
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get pod <MIRROR_POD_NAME> -o yaml
~~~

**Requirements:**

1. Locate annotations indicating the file/static source where present.
2. Record `nodeName`, Pod UID, image ref, container `imageID`, and namespace.
3. Contrast what the API cannot confirm with certainty: actual local manifest hash, who edited the file, and kubelet `staticPodPath`.
4. Why does API auditing not necessarily record a user `create pod` event?

**Expected output:** a table comparing “API visible” vs. “host evidence required.” If the sandbox has no mirror Pod, record `NOT_AVAILABLE`; never create a new static Pod to prove it.

### Lab C — Analyzing the Risk of Backup Files in `staticPodPath`

An operator proposes:

~~~text
/etc/kubernetes/manifests/kube-apiserver.yaml
/etc/kubernetes/manifests/kube-apiserver.yaml.backup
~~~

**Task:** explain why leaving a backup inside the watched directory can cause failures, describe what kubelet reads, and write a safe backup/rollback procedure.

**Guided answer:** kubelet can process non-dot files in the watched directory regardless of `.yaml` extension, so `.backup` may be parsed as another Pod manifest. Store backups outside `staticPodPath` and record hash, owner, approval, and control-plane quorum rollback steps. Never test creating a second file on a live node.

### Lab D — Paper Review of a DaemonSet Template

Use the `lab-node-observer` manifest from Section 10.

**Tasks:**

1. Record selector and Pod labels, explaining why they must match.
2. Identify flags proving the Pod does **not** request host namespaces or `hostPath`.
3. Locate RO rootfs, UID, seccomp, capability drops, and API token option.
4. To run in a sandbox, which placeholders/preconditions must be replaced?
5. Why does the DaemonSet manifest not protect the image from being swapped in the registry?

**Answer:** selector matches `app=lab-node-observer` with template labels. Rootfs/seccomp/capabilities/ServiceAccount token are constrained. Before deployment, supply a verified real image digest, target namespace, and matching RBAC/quotas/admission. Image trust must be verified independently.

### Lab E — Comparing Two Ways to Set Tolerations

~~~yaml
# Option 1 — tolerate only the observability nodes' taint.
tolerations:
  - key: dedicated
    operator: Equal
    value: observability
    effect: NoSchedule
~~~

~~~yaml
# Option 2 — tolerate all taints; for risk analysis only.
tolerations:
  - operator: Exists
~~~

**Task:** explain how Option 2 expands node eligibility, why tolerating a taint does not “select” a node, and why automatic DaemonSet controller tolerations must also be counted. Design a negative test on an unapproved node pool by analyzing effective Pods and placements.

**Answer:** Option 1 is narrower, yet still needs selectors/affinity to pick targets. Option 2 opens broad eligibility, potentially allowing Pods onto special nodes if other scheduling conditions match. Never rely on taints/tolerations as the sole host isolation mechanism.

### Lab F — Classifying a Node Agent's Privileges

A log collector has the manifest:

~~~yaml
# Mock fragment for security review; do not apply.
securityContext:
  privileged: true
volumeMounts:
  - name: logs
    mountPath: /host
volumes:
  - name: logs
    hostPath:
      path: /
~~~

**Tasks:**

1. List excessive privileges and single-node blast radius.
2. Propose mounting `/var/log/containers` read-only per real need (or using a log API).
3. Explain why `privileged` is unnecessary for normal file reads.
4. If the app still fails to read files due to DAC/SELinux, what is the safe debugging approach?
5. Describe the impact if this manifest is a DaemonSet across 100 nodes.

**Answer:** remove `privileged`, restrict `hostPath`, use non-root and appropriate LSM/ACLs, or consider a separate log agent. Excess privileges scale to every node actually running the DaemonSet; never `chmod`/`chown` host root to fix errors.

### Lab G — Kubernetes RBAC and Host Privileges Are Two Separate Axes

Given:

~~~text
Pod A: privileged=false, hostPath=none, ServiceAccount=cluster-admin.
Pod B: privileged=true, hostPath=/ (RW), ServiceAccount token disabled.
Pod C: privileged=false, hostPath=none, read-only SA, no host namespaces.
~~~

**Questions:**

1. What API risk does A carry despite having zero host mounts?
2. Can B impact the host despite having no Kubernetes API token?
3. Is C “completely safe”? What image/CVE/network/secret risks remain?
4. Propose targeted risk reductions for A, B, and C.

**Answer:** A holds cluster-wide API authority; B holds major host privileges independent of any API token; C reduces risk yet still requires supply-chain, runtime, and networking controls. Separate RBAC from host privileges when threat modeling.

### Lab H — Read-Only API Inventory of DaemonSets

On an authorized cluster:

~~~bash
kubectl get daemonsets --all-namespaces -o wide
kubectl -n kube-system get daemonsets -o wide
kubectl -n kube-system get pods -o wide
~~~

**Requirement:** pick one DaemonSet you are permitted to view and record:

~~~text
name/namespace
image ref and digest status
desired/current/ready/available Pods
nodeSelector/affinity/tolerations
hostNetwork/hostPID/hostIPC/hostPort
privileged/capabilities/seccomp
hostPaths/readOnly/runtime sockets
ServiceAccount name/RBAC owner
approval/change record (if accessible)
~~~

**PASS criteria:** mark each field **verified or UNKNOWN**, never inferring from the `kube-system` name. Never copy Secret values, private node credentials, or full kubeconfigs into the report.

### Lab I — Admission Negative Tests Without Deploying Dangerous Pods

An organization requires app namespaces to follow PSS Restricted and block `hostPath`/`privileged`.

**Requirements:**

1. Draft three **offline sample** manifests with `privileged=true`, `hostPath=/`, and `hostNetwork=true`, respectively.
2. Predict admission outcomes in namespace `demo` enforcing Restricted.
3. Run policy unit tests or `--dry-run=server` **in an authorized sandbox** without creating real Pods; record rejection reasons.
4. Distinguish syntax/RBAC forbidden errors from Pod Security denials.
5. Explain why API negative tests do not prove `staticPodPath` on the host is protected.

**Answer:** all three dangerous configurations should be rejected via the API under a properly enforced Restricted policy. Remember `--dry-run=server` and webhooks have version/sideEffects nuances; tests must verify the actual rejection source. Static Pod files follow a separate path requiring host ACLs/FIM.

### Lab J — Static Pod Threat Modeling: From RW `hostPath` to Local Manifest

Hypothetical chain:

~~~text
Untrusted app Pod
  -> accidentally allowed hostPath RW on directory containing staticPodPath
  -> attacker could change local manifests
  -> kubelet may reconcile changed static Pod
  -> control plane/node access affected
~~~

**Tasks:**

1. Identify preconditions for this chain; when is an RO mount insufficient to write?
2. Show why Kubernetes API `create Pod` RBAC is not a direct gate here.
3. Design host path controls and an admission rule blocking RW mounts to kubelet manifests.
4. List evidence collected when file integrity drift is detected.
5. Without testing the real chain: describe verification using policy tests and simulated FIM events.

**Hint:** host write permissions, kubelet watched sources, and runtime privileges form the critical link. Ordinary Pods cannot normally write to `staticPodPath`; a real misconfiguration or compromise is required to open that path.

### Lab K — High-Privilege CNI/CSI Agents Still Require Verification

Given two agents:

~~~text
CNI agent: needs networking control for node interfaces.
CSI agent: needs node mount operations and kubelet registration.
~~~

**Requirement:** build a table of needed vs. unneeded `hostNetwork`, `hostPath`, `mountPropagation`, `CAP_NET_ADMIN`, `CAP_SYS_ADMIN`, `privileged`, ServiceAccount verbs, and image trust; mark UNKNOWN until checking driver docs.

**Guided answer:** CNI may need network capabilities; CSI may need mount propagation and kubelet plugin paths. Never grant all permissions “just to be safe,” and never apply one fixed capability list to every driver. Add canary rollouts/rollbacks, node isolation, and credential monitoring.

### Lab L — DaemonSet Rollouts and Affected Node Count

A hypothetical cluster has 20 worker nodes and 3 control-plane nodes. DaemonSet `node-agent` selects all Linux nodes, carries toleration `operator: Exists`, introduces an inadequately vetted image B, and uses `RollingUpdate`.

**Tasks:**

1. Why might the 3 control-plane nodes be considered?
2. Calculate **potential nodes**, distinguishing actual eligible nodes based on selectors/affinity/taints/resources.
3. `maxUnavailable: 1` slows blast radius **rate**, yet does it make image B safe?
4. Write canary/rollback gates and CNI/CSI/host health verification requirements.
5. If B runs on both `amd64` and `arm64`, what must the `imageID` audit verify?

**Answer:** 23 nodes is the maximum hypothetical Linux set if all other conditions match, not a guarantee of active Pods. Blanket tolerations widen eligibility. `RollingUpdate` only caps concurrency; supply-chain trust and canary functional/security verification evaluate the actual artifact.

### Lab M — Node Agent ServiceAccount Incident

Security discovers an observer DaemonSet using `cluster-admin`, with its token printed in logs and anomalous API requests from that principal.

**Tasks:**

1. Distinguish API compromise from host/kernel compromise; can both occur together?
2. Design token/RBAC containment and log evidence protection.
3. Which API changes should be audited during the exposure window?
4. If the agent needs no API access, redesign with `automountServiceAccountToken: false`.
5. If it does need the API, propose minimal resource/verb grants instead of wildcards.

**Hint:** revoke/reduce ServiceAccount grants, check token expiry/rotation, and audit API, cloud IAM, and node runtime. Never assume restarting the DaemonSet revokes exposed tokens or undoes API changes.

### Lab N — Tabletop: Tampered Control-Plane Static Pod

Timeline:

~~~text
08:00 Host FIM sees a new file in Node A's staticPodPath.
08:05 Kubelet logs record a local Pod source change.
08:10 A new mirror Pod appears in kube-system.
08:12 API audit finds no user create Pod event.
08:20 Node runtime inventory detects an image digest outside the catalog.
08:30 SRE proposes deleting the mirror Pod and rebooting all control-plane nodes.
~~~

**Role-based tasks:** Incident commander, Node OS owner, Kubernetes admin, SRE, PKI/etcd owner, and CI supply-chain owner.

1. State three root-cause hypotheses.
2. How do you preserve file hashes/manifests/logs/signature evidence without exposing certs?
3. Why is deleting the mirror Pod insufficient containment?
4. Assess quorum/etcd/API availability before host actions.
5. How do you verify the executed image, process privileges, and accessed host credentials?
6. Design recovery of trusted manifests/nodes and return to desired state.
7. Set exit criteria: no unauthorized static Pods, integrity matches independent baseline, credentials rotated if needed, node health PASS.

**Deliverable:** timeline with confidence levels, threat paths, file-drift evidence, action/approval log, and recovery verification. Never practice editing real static manifests.

### Lab O — Designing Policy for Platform Agents

Three hypothetical agent teams:

~~~text
Team A: application metrics, no host access.
Team B: node log collector, needs a small RO host log directory.
Team C: CSI node plugin, may need host mount operations.
~~~

**Tasks:**

1. Define namespace, image trust, ServiceAccount, RBAC, and node pool per team.
2. Specify Baseline/Restricted/required exceptions without defaulting all system namespaces to `privileged`.
3. Define minimal allowed `hostPath`s, capabilities, and `mountPropagation`.
4. Design negative tests (unapproved privileged, wrong image signer, overly broad `hostPath`, cross-team create access).
5. Choose release/rollout gates and rollback conditions.
6. Establish access reviews/audits and an incident plan if an agent is compromised.

**Guided answer:** Team A needs no host namespaces/mounts and fits the Restricted Pod profile; B uses scoped RO paths and non-root where possible; C needs driver-owner-justified exceptions, canary rollouts, and node-level monitoring. Security controls must be enforced by runtime/API/host, not merely written as YAML policy intent.

## 29. Common Misconceptions

| Misconception | Reality to Verify |
|---|---|
| “Every Pod is created by the API server.” | Static Pods are read by kubelet from local sources; mirror objects are API representations. |
| “A mirror Pod can be edited/deleted like a Deployment Pod.” | Kubelet's local manifest remains the source; deleting the mirror does not stop the static Pod. |
| “No API audit create-Pod event means no new Pod ran.” | Host `staticPodPath` changes can launch workloads without a user API request. |
| “Leaving `.yaml.backup` in `staticPodPath` is harmless.” | Kubelet may parse non-dot files in the watched directory even without `.yaml`. |
| “The scheduler chooses the node for a static Pod.” | It is bound to the node where kubelet reads the manifest. |
| “Static Pods can use API ConfigMaps/Secrets/ServiceAccounts like normal Pods.” | Static Pods have limitations and cannot depend on API objects the way API-managed Pods do. |
| “Stopping the API server stops all static Pods.” | Kubelet can maintain local static Pods when the API is unavailable. |
| “PSA Restricted in `kube-system` blocks static Pods.” | Static Pods bypass standard API Pod creation flow. |
| “Host root without RBAC `create pods` cannot start a static Pod.” | If host root can edit kubelet's static source, RBAC is not the direct gate. |
| “No mirror Pod visible means no static Pod is running.” | Mirror creation can fail when the API is down; check host/runtime inventory. |
| “Every Kubernetes cluster runs the control plane as kubeadm static Pods.” | Managed services and other distros differ; verify your platform. |
| “A DaemonSet runs exactly one Pod on every node unconditionally.” | Eligibility depends on selectors, affinity, taints/tolerations, resources, and controller behavior. |
| “No tolerations declared means the DaemonSet has zero tolerations.” | The DaemonSet controller can add automatic tolerations. |
| “`operator: Exists` for all taints is safe.” | Expands placement onto special/control-plane nodes when other rules align. |
| “Taints/tolerations are a firewall or API authorization.” | They are scheduling mechanisms, not network or host isolation. |
| “Any node label proves the node belongs to a security tier.” | Node labels must be protected and checked against NodeRestriction/trust policies. |
| “DaemonSets in `kube-system` are automatically trustworthy.” | A namespace does not verify image integrity, RBAC, or valid privileges. |
| “Updating a DaemonSet just means changing the image.” | Verify actual Pods per node, CNI/CSI health, and rollback readiness. |
| “Small `RollingUpdate` `maxUnavailable` makes a malicious image safe.” | It limits concurrency, not artifact content or host privileges. |
| “`OnDelete` is always safer than `RollingUpdate`.” | Can leave stale vulnerable Pods running; manage rollouts intentionally. |
| “CNI/CSI require every container to be `privileged`.” | Minimum privileges depend on driver/version; review each component. |
| “`privileged` and `runAsUser=0` are the same thing.” | `privileged` unlocks broad kernel/device controls beyond UID identity. |
| “`cap-drop ALL` still protects a `privileged` container.” | The runtime may relax/override controls under `privileged` mode. |
| “`hostNetwork` automatically grants `CAP_NET_ADMIN` and root.” | Host namespaces and process capabilities/UIDs are separate axes. |
| “`hostPID` only affects Kubernetes API permissions.” | Host PID namespace exposes process visibility even with narrow RBAC. |
| “Default-deny NetworkPolicy always blocks `hostNetwork` Pods.” | Depends on CNI/host endpoint semantics; test directly. |
| “A DaemonSet `hostPort` opens only on one node.” | Can expose the port on every node where the agent runs. |
| “RO `hostPath` protects host data from being read.” | RO blocks writes via the mount, not reading/exfiltration. |
| “`hostPath.type: Directory` proves the directory is safe.” | Type only checks object kind; security scope must be approved. |
| “Mounting Docker/containerd socket RO only allows viewing state.” | Socket APIs can still accept mutating calls if client connections are allowed. |
| “`mountPropagation: Bidirectional` does not affect the host.” | Can propagate mounts back to the host; grant only when genuinely needed. |
| “Kubelet client cert equals a Pod ServiceAccount token.” | Node identity and workload API identity are distinct. |
| “If the ServiceAccount has minimal rights, privileged `hostPath` is safe.” | Host control can be dangerous with zero API tokens. |
| “Without `hostPath`, a `cluster-admin` Pod is harmless.” | Cluster-wide API access can still cause severe harm. |
| “Disabling `automountServiceAccountToken` blocks cloud metadata credentials.” | Cloud/node identities follow separate paths; verify platform controls. |
| “PSA checks image signatures and CVEs.” | Separate signature/provenance/scan policies are required. |
| “One rule blocking Pods covers every DaemonSet template.” | Policy scope across resource kinds and admission stages must be tested. |
| “`kubectl drain` deletes all DaemonSet and static Pods.” | DaemonSets and static Pods have special behaviors requiring dedicated runbooks. |
| “After GitOps rolls back a DaemonSet, nodes are definitely clean.” | Verify runtime `imageID`, host audits, and persistence checks. |
| “API audit is the only evidence source needed.” | Host FIM and kubelet/runtime logs are critical for static Pods and node compromise. |
| “A signed image can never compromise the host.” | Image trust and host privileges/mount config are independent controls. |

## 30. Security Acceptance and Audit Checklist

### 30.1. Static Pods and Control-Plane Hosts

- [ ] Identified the Kubernetes distribution and whether static Pods are actually used.
- [ ] Where static Pods exist, `staticPodPath` sources and kubelet config are properly governed per node.
- [ ] Write access to `staticPodPath`/kubelet config is restricted to authorized host/platform identities.
- [ ] FIM/auditing covers manifest create/modify/delete and kubelet config drift.
- [ ] Backup/temp manifests are never placed inside kubelet-watched directories.
- [ ] Local manifests have independent version/hash/provenance tracking and change approvals.
- [ ] Tooling exists to inspect kubelet/CRI state when the API or mirror Pods are unavailable.
- [ ] Control-plane PKI/kubeconfigs/etcd paths are never mounted into app workloads.
- [ ] HA/quorum/etcd backup/restore plans exist before modifying control-plane manifests.
- [ ] Off-node monitoring tracks host integrity and security logs.
- [ ] Deleting mirror Pods is never treated as removing static workloads.

### 30.2. DaemonSets and Rollouts

- [ ] Every DaemonSet has an owner, business purpose, node scope, and expected Pod count.
- [ ] Selectors, node affinity, tolerations (including auto-added tolerations), and control-plane placement are reviewed.
- [ ] Blanket `tolerations: [{operator: Exists}]` is prohibited unless explicitly approved.
- [ ] Images are pinned by digest with signature/provenance verification and SBOM/CVE triage.
- [ ] Release approvals inspect **both the image and Pod template security context**.
- [ ] `RollingUpdate`/`OnDelete` strategy has a rationale, canary plan, and rollback path.
- [ ] Health SLIs cover CNI/CSI/system agents during rollouts.
- [ ] Current/desired/ready Pods and runtime `imageID`s are verified across nodes.
- [ ] Cross-architecture inventory maps OCI index digests to platform manifests.
- [ ] Rollouts never treat system namespaces/charts as unlimited exemptions.

### 30.3. Privileges, Namespaces, and Host Mounts

- [ ] `privileged` exists only on approved node agents backed by a threat model.
- [ ] `hostNetwork`/`hostPID`/`hostIPC`/`hostPort` are used only with documented function and review.
- [ ] Host root, kubelet state, PKI, and runtime sockets are not mounted unnecessarily.
- [ ] `hostPath` sources are narrow and read-only for readers; arbitrary RW mounts are avoided.
- [ ] Docker/containerd/CRI sockets are never exposed to unrelated workloads.
- [ ] `mountPropagation`, especially `Bidirectional`, is granted strictly for storage agent needs.
- [ ] Capabilities are dropped/allowlisted per workload; `CAP_SYS_ADMIN` and `CAP_NET_ADMIN` require justification.
- [ ] Non-root, `RuntimeDefault` seccomp, SELinux/AppArmor, and `readOnlyRootFilesystem` are enabled where compatible.
- [ ] Hardening flags are never assumed effective under `privileged` mode; effective runtime state is checked.
- [ ] Node OS/kernel/runtime patches, access controls, and secure bootstrap are governed.

### 30.4. Kubernetes API, RBAC, Admission, and Credentials

- [ ] Workloads not needing an API token set `automountServiceAccountToken: false` where appropriate.
- [ ] DaemonSet ServiceAccount RBAC grants only needed resources/verbs, never `cluster-admin` by default.
- [ ] Permissions to create/update DaemonSets/Pods in privileged system namespaces are restricted.
- [ ] ClusterRoles/ClusterRoleBindings and cloud IAM for node agents are audited.
- [ ] Node authorizer/NodeRestriction policies are verified against live cluster setup.
- [ ] Pod Security Baseline/Restricted is enforced on app namespaces.
- [ ] Exceptions for CNI/CSI/host agents define owner, namespace, node scope, and periodic review.
- [ ] Admission tests cover both DaemonSet templates and Pod resources, not just one kind.
- [ ] Negative tests reject out-of-scope `privileged`/`hostPath`/`hostNetwork` and invalid identities.
- [ ] API auditing covers workload updates, RBAC, admission policies, and ServiceAccounts.
- [ ] Cloud node metadata/workload identity paths are reviewed to prevent credential theft.

### 30.5. Drift Detection, Incidents, and Recovery

- [ ] Desired inventory covers both `staticPodPath` manifests and API-managed DaemonSets.
- [ ] Node runtime inventory cross-checks Pod UID, `imageID`, and container privileges.
- [ ] Investigations distinguish mirror Pod lifecycle from kubelet's local source.
- [ ] Alerts detect unexpected DaemonSet image/privileged/mount/ServiceAccount changes.
- [ ] Alerts detect `staticPodPath` drift and unexpected kubelet config changes.
- [ ] Logs are stored off compromised nodes where needed to prevent evidence tampering.
- [ ] Incident plans assign owners for node OS, CNI, CSI, PKI, API, etcd, and apps.
- [ ] Operators understand `cordon`/`drain` limits with DaemonSets/static Pods and never run them indiscriminately.
- [ ] Procedures exist to revoke and rotate compromised API/host/cloud credentials.
- [ ] Plans exist to rebuild trusted nodes or restore static manifests/DaemonSet images.
- [ ] CNI/CSI availability, Pod scheduling, storage attachment, and cluster health are verified post-recovery.
- [ ] Incidents close only after affected nodes/runtimes are verified and residual exceptions are time-bound.
- [ ] Postmortems record root cause, control gaps, SLIs, corrective actions, and owners/deadlines.

## 31. Summary

**Static Pods, DaemonSets, and privileged components are essential yet especially sensitive tools at the Kubernetes-host boundary.**

1. **Static Pods:** managed directly by kubelet via a node-local source. Mirror Pods exist for visibility when the API is reachable; API RBAC/Pod admission do not replace host file integrity and kubelet configuration protection.
2. **DaemonSets:** API controllers that can distribute Pods across every eligible node. A compromised image or privileged template creates a cluster-wide blast radius; placement, image trust, rollouts, and node health must all be governed.
3. **Privileged/host capabilities:** `privileged`, host namespaces, `hostPath`, and runtime sockets open paths to the kernel/node. Every privilege needs justification, bounds, and verification—never grant it out of habit or simply because a Pod sits in `kube-system`.
4. **Kubernetes API and host control are separate privilege paths:** narrow ServiceAccount RBAC does not make RW `hostPath` safe; lacking API `create Pod` rights does not stop an actor with host write access to `staticPodPath`.
5. **Admission must match the deployment path:** PSS/PSA/policy engines guard API requests within scope. Static sources need host auditing/FIM, and system exceptions need governance.
6. **Protecting node agents:** CNI/CSI/security/log agents require verified image digests, narrow host mounts, minimal capabilities, narrow API/IAM rights, canary rollouts, and monitoring.
7. **Multi-source verification:** combine API inventory, effective DaemonSet Pod specs, kubelet/static manifest state, node runtime `imageID`s, logs, and admission/audit records.
8. **Controlled response:** never delete mirror Pods or drain an entire cluster as a “quick fix”; preserve evidence, assess CNI/CSI/etcd availability, restore trusted manifests/images/nodes, and confirm the runtime is free of residual risk.

In **DEVSECOPS_CONTAINER_SECURITY**, the crucial audit question is not merely *“Is this Pod running in Kubernetes?”*, but **“Who actually has authority to create or change this workload, which nodes does it run on, how far can it impact the host/cluster, and have we proven unintended privilege paths are blocked?”**

## Official References

1. [Kubernetes — Create Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/): kubelet `staticPodPath`, mirror Pods, and static Pod limitations.
2. [Kubernetes — DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): controller, scheduling, tolerations, and DaemonSet updates.
3. [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): Pod lifecycle and container grouping.
4. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted and host privilege restrictions.
5. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): admission modes, versioning, and namespace policies.
6. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, capabilities, seccomp, `readOnlyRootFilesystem`.
7. [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): Linux capabilities, LSM, seccomp, and container isolation.
8. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): roles, verbs, ServiceAccount permissions.
9. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity, projected tokens, and API access.
10. [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): Node authorizer and kubelet identity.
11. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): NodeRestriction and API admission flow.
12. [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): placement, special taints, and limitations.
13. [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): selectors/affinity/node labels.
14. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image digests, pull behavior, and runtime verification.
15. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `hostPath`, mount propagation, and volume semantics.
16. [Kubernetes — Kubelet Configuration](https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/): `staticPodPath` and versioned kubelet configuration.
17. [Kubernetes — kubeadm Implementation Details](https://kubernetes.io/docs/reference/setup-tools/kubeadm/implementation-details/): control-plane static Pod manifests in kubeadm.
18. [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): DaemonSet/static Pod caveats when draining.
19. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container isolation, privileged workloads, and host protection.
20. [SLSA](https://slsa.dev/): supply-chain provenance and builder trust when releasing node agents.
21. [Sigstore Documentation](https://docs.sigstore.dev/): signing and verifying images by digest/identity.

> **Scope of applicability:** Static Pod paths, kubelet configs, control-plane architectures, admission semantics, Linux capabilities, node identities, and CNI/CSI DaemonSet privileges depend on Kubernetes version, distribution, OS, and managed service. Paths, YAML manifests, image digests, and scenarios in this lesson are educational illustrations, not directly deployable configurations for every cluster. Before changing system DaemonSets or static manifests, consult your exact platform documentation, prepare a rollback/quorum plan, and act only in authorized environments. **Never create static Pods, edit kubelet files, deploy privileged DaemonSets, or drain production nodes to practice this lesson.**
