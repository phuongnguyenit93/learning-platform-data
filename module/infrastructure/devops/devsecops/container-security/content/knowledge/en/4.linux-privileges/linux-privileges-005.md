# Risks of `privileged` Mode in Container Security

## Learning Objectives and Context

Within the **Linux Privileges** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson explains why launching a container in **privileged mode** is a consequential security decision. It is a classic case where **a single runtime configuration choice can weaken multiple isolation barriers**, even when the image has passed vulnerability scanning, has an SBOM, and was distributed through a secured registry.

The module addresses end-to-end container security from **image design → build → vulnerability scanning/SBOM → registry → Pod/Kubernetes deployment → Linux privilege and secret restriction → runtime monitoring → incident response**. This lesson focuses on evaluating Docker `--privileged` and Kubernetes `securityContext.privileged` through defense-in-depth and least-privilege principles.

After this lesson, learners will be able to:

1. Explain what capabilities `privileged` mode expands for a container, distinguishing it from running as UID 0 (`root`) and from individual Linux capabilities.
2. Analyze impacts on **devices, capabilities, seccomp, AppArmor/SELinux, namespaces, and the kernel surface** without assuming identical behavior across all setups.
3. Identify risk chains from an in-container foothold to the node or co-located workloads and the exact conditions required for those chains to materialize.
4. Derive least-privilege, policy, and architectural replacements for `privileged` based on real application/agent requirements.
5. Read Docker/Kubernetes configs, deploy baseline-compliant Pods, test rejecting privileged Pods at admission, and record evidence.
6. Establish exception governance, monitoring, and response procedures when unexpected privileged workloads are detected.

> **Overarching Principle:** `privileged` significantly increases the trust a node places in a container. Never grant this mode as a quick fix for `permission denied` errors before identifying the exact resource, syscall, capability, or access mechanism the application needs.

## 1. Understanding What "Privileged" Actually Means

### 1.1. Standard Containers Rely on Multiple Barriers

Linux containers typically share the **kernel** with the host, yet the runtime sets boundaries such as separate namespaces, restricted device access, a limited Linux capability set, a seccomp profile, LSM policies, filesystem mounts, UID/GIDs, and cgroups. These barriers serve **different purposes**: namespaces bound visibility, file permissions govern resource actions, capabilities control kernel privileges, seccomp filters syscalls, LSM enforces additional access checks, and cgroups cap resource usage.

`privileged` mode is a directive to the container runtime to **dramatically expand privileges** of processes inside the container. On common runtimes, it typically has the following effects:

- Grants nearly all or the entire set of **Linux capabilities** the runtime environment can provide, rather than the restricted default list.
- Expands access to **host devices** (such as device nodes under `/dev`) and relaxes device access restrictions.
- Disables or largely bypasses certain **seccomp** and **Linux Security Module** restrictions (especially standard AppArmor/SELinux profiles), depending on runtime and host.
- When paired with sensitive mounts or host namespaces, creates a very broad impact path onto the node OS.

**Exact behavior depends on Docker/containerd/CRI-O, the OCI runtime, kernel, user namespaces, rootless mode, and platform policies.** Always inspect effective configuration and documentation for your deployed runtime rather than inferring everything from one flag.

### 1.2. How Do Docker and Kubernetes Express This Mode?

**Docker CLI** provides the option:

```bash
# EXAMPLE ONLY FOR IDENTIFYING A RISKY CONFIGURATION.
# Do not execute in production environments.
docker run --privileged example.com/team/diagnostic:demo
```

**Kubernetes Pods** set the flag inside `securityContext` on **each individual container**, including init containers if present:

```yaml
# Illustrative snippet of an INSECURE configuration; DO NOT deploy.
spec:
  containers:
    - name: diagnostic
      image: registry.example.com/team/diagnostic:demo
      securityContext:
        privileged: true
```

In Kubernetes, `privileged` is a **container** property, not a Pod-level `spec.privileged` field. A Pod can mix privileged and regular containers; however, since many resources and boundaries are shared among containers in the same Pod, having even one privileged container can still affect the entire Pod and node.

When reviewing, check `spec.containers[]`, `spec.initContainers[]`, and platform-injected containers (if any). A privileged init container may run and exit before the Pod is observed, yet its privileges and any changes it made must still be evaluated.

### 1.3. Narrowed Defense Diagram

```mermaid
flowchart LR
    A[Actor with foothold in process] --> B[Container runtime]
    B --> C[Capabilities]
    B --> D[Device access]
    B --> E[Seccomp / AppArmor / SELinux]
    B --> F[Namespaces & mounts]
    C --> G[Kernel / host resources]
    D --> G
    E --> G
    F --> G
    G --> H[Data, services, or workloads on node]
```

In normal containers, many edges in this diagram are blocked or constrained by runtime configuration. With `privileged`, several barriers can be heavily relaxed. **This does not mean host impact happens automatically:** an actor still needs actions, resources must be reachable, other protective layers may exist, and daemon/rootless boundaries still constrain outcomes.

## 2. Distinguishing `root`, Linux Capabilities, and `privileged`

These three concepts are related but **not identical**.

| Concept | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **UID 0/root in container** | Process has UID 0 in its user namespace; evaluated by UID/capabilities and security policy | Does not automatically hold full host powers; standard root containers can still be restricted by caps, seccomp, devices, and LSM |
| **Linux capabilities** | Discrete privileged permission groups such as `CAP_NET_BIND_SERVICE`, `CAP_NET_ADMIN`, `CAP_SYS_ADMIN` | Holding one capability does not mean holding all capabilities or the entire host filesystem |
| **`privileged: true`/`--privileged`** | Runtime grants broad mode, typically opening many caps/devices and lowering sandbox limits | Does not automatically enable `hostPID`, `hostNetwork`, `hostIPC`; does not guarantee bypassing every host/runtime policy |
| **`hostPID`, `hostNetwork`, `hostIPC`** | Pod/container shares one or more host namespaces | Sharing one namespace does not automatically grant all capabilities or host root |
| **`hostPath` or bind mount** | Mounts a host path into the container | Can be dangerous even when `privileged: false`; no host namespace needed to expose host files |
| **Runtime socket mount** | Allows process to call container management API if socket rights allow | Separate dangerous vector; does not require `privileged` to cause major impact if API socket is unrestricted |

### 2.1. Example: UID 0 Can Still Be Restricted

A container running as `root` yet **not** privileged can be constrained by `--cap-drop=ALL`, device policies, seccomp, and AppArmor/SELinux. Conversely, `privileged` can open broad rights for a process even when a non-zero user is declared; actual effective behavior must be checked per runtime and process credentials. Thus, **never use `runAsNonRoot: true` as an excuse to accept `privileged: true`**.

In Kubernetes, `allowPrivilegeEscalation: false` is typically used to block privilege escalation via `no_new_privs`. However, for privileged containers or those with `CAP_SYS_ADMIN`, this mechanism does not guarantee the same limits as in standard containers. Do not expect `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, or seccomp declarations to **fully neutralize** privileges granted when `privileged` is enabled. The primary control is **not enabling `privileged`** unless strictly mandatory.

### 2.2. Commonly Over-Granted Capabilities

| Capability | Representative Power (Non-Exhaustive) | Why Restrict |
| --- | --- | --- |
| `CAP_SYS_ADMIN` | Broad kernel, namespace, and mount admin operations under related conditions | Very wide scope; generally viewed as a capability to avoid for normal apps |
| `CAP_NET_ADMIN` | Operations altering network config, interfaces, routes/firewalls per namespace | If paired with host network namespace, impact can affect the node network stack |
| `CAP_SYS_PTRACE` | Certain ptrace/process inspection ops per kernel checks | With shared PID namespace and other rights, raises risk to host processes |
| `CAP_SYS_MODULE` | Loading/unloading kernel modules per host policy | Directly impacts kernel surface if allowed by kernel |
| `CAP_MKNOD` | Creating device special files under permitted conditions | Can open device manipulation paths if other controls are also loose |
| `CAP_DAC_OVERRIDE` | Bypassing certain traditional file access checks | Increases risk when container sees host filesystems via mounts |
| `CAP_NET_RAW` | Raw/packet sockets under permitted conditions | Most web APIs do not need this privilege |
| `CAP_NET_BIND_SERVICE` | Binding network ports below kernel-configured threshold | If truly needed, add only this specific capability instead of privileged |

Several abilities are further gated by seccomp, LSM, namespaces, or kernel settings. **A capability does not remove the requirement that the target resource exists and is reachable by the process.** This is why checking a single flag or capability list is insufficient for a final verdict.

## 3. Direct Risks of Privileged Mode

### 3.1. Expanding the Kernel Surface and Node Impact Paths

The kernel is shared across containers on a node. When a process gains extra capabilities and device permissions, it can invoke many more kernel operations, including ones normal apps never need. If a kernel/runtime/driver bug exists, these extra privileges can increase exploitability or impact. Still, **enabling privileged does not mean a kernel vulnerability definitely exists**; inspect the host version, configuration, syscall/device reachability, and specific vulnerability details.

Relaxing seccomp can make many unneeded syscalls available. Note that `seccompProfile: RuntimeDefault` only matters when the runtime actually enforces the profile; in privileged mode, do not infer from the presence of a seccomp field in the manifest that syscall filtering behaves like a standard container.

### 3.2. Host Device Access

Devices in `/dev` represent driver interfaces and kernel/host resources. When the runtime widens device access, the container can interact with a much larger device set. Severity depends on the device and access rights: a metric device poses different risks than a storage block device or hardware admin interface.

The defensive takeaway is distinguishing **"an agent needs one specific device"** from **"an agent needs all devices."** If a workload only needs a GPU, serial device, or controlled device plugin, use a narrowly scoped platform device mechanism (e.g., Docker `--device` or Kubernetes device plugins/resource requests where supported) paired with device permission controls. Do not assume granting a single device is completely risk-free: the driver and device rights still require threat modeling.

### 3.3. Weakened Seccomp and LSM Policies

**Seccomp** normally shrinks the callable syscall set. **AppArmor/SELinux** can restrict file, socket, process, and object access by profile/policy. When privileged mode causes these layers to be bypassed or relaxed, an actor who compromises the process can reach behaviors normally blocked.

This creates two distinct problems:

- **Reduced prevention:** sensitive actions may no longer be denied by the baseline sandbox.
- **Misleading verification:** tools reading only manifests see `seccompProfile` or AppArmor annotations while the runtime skips the profile due to privileged mode. Cross-check runtime/node evidence and admission policies.

In SELinux or AppArmor environments, do not conclude the host has "zero LSM left" just because one container is privileged. Privileged mode may alter the profile/label attached to that container; other host policies and LSM enforcement levels still depend on host configuration.

### 3.4. Node Filesystems and Secrets

Privileged **does not automatically mount all host files into a container the same way across all runtimes**. Yet when combined with mount/capability privileges plus `hostPath`, bind mounts, mount propagation, or sensitive host devices, readable/writable scope grows drastically. Exposing node credentials, service configs, or runtime sockets can open a chain escaping the Pod.

Any scenario must be broken down carefully: which mounts exist, read-only or writable; what are effective UID/capabilities; is LSM still enforcing; what assets live at that path; and does the actor already have a foothold or only manifest-deployment rights? Do not assume all Kubernetes Secrets automatically reside on the host filesystem in a form readable by the container.

### 3.5. Impact on Co-Located Workloads

A node may run Pods belonging to multiple teams. If a privileged workload is compromised and an actor gains node or runtime control, impact is no longer confined to that workload's data: it can affect the **availability, integrity, or confidentiality** of other workloads and services on the node depending on actual permissions.

Therefore, ask about **blast radius**: what sensitive-data workloads share nodes with the privileged agent? Does it run on one node or cluster-wide as a DaemonSet? What control-plane or cloud IAM permissions does it hold? Do scheduler policies and node pools genuinely segregate sensitive assets?

### 3.6. Gap Between Observability and Actual Safety

A privileged container can run steadily, trigger zero alerts, and even pass CVE checks, yet that **is not evidence that its granted privileges are justified**. Many security tools detect only image issues or known anomalous behaviors; they cannot prove an over-privileged container cannot be abused. Risk management requires verifying configurations and privilege paths, plus admission policies that block non-compliant workloads before they run.

## 4. What Does Not Happen Automatically When Privileged Is Enabled?

The following misconceptions often skew threat models:

| Claim | More Accurate Assessment |
| --- | --- |
| "`privileged` automatically enables `hostPID`, `hostNetwork`, `hostIPC`." | Host namespace sharing options are **separate** settings; the runtime can expand rights within existing namespaces without setting those three flags. |
| "A privileged container always has UID 0 on the host." | Check `runAsUser`, user namespaces, rootless daemons, and effective rights; even without UID 0, privileged remains dangerous. |
| "Enabling privileged guarantees container escape." | Privileges expand substantially, yet host impact still depends on runtime, kernel, mounts, devices, and process capabilities. |
| "Non-privileged means the container is completely safe." | HostPath, runtime sockets, over-privileged service accounts, kernel bugs, and malicious images remain independent attack vectors. |
| "`drop: [ALL]` always neutralizes privileged." | Many runtimes prioritize privileged semantics and expand privileges; never combine the two and assume safety. |
| "Adding a scanner compensates for privileged risk." | Image scanning does not remove device/capability rights or verify Pod policy enforcement. |

Analytical principle: **assume elevated privileges can amplify impact**, yet when describing incidents, specify each concrete condition rather than asserting an attack chain as already accomplished.

## 5. Threat Modeling: From In-Container Foothold to Node Assets

Do not start an analysis by assuming "the attacker has full root on the node." Identify **initial privileges**, **access paths**, and **technical preconditions** required for each subsequent step.

### 5.1. Assets, Threat Actors, and Boundaries

| Component | Asset to Protect | Initial Access Path | Verification Question |
| --- | --- | --- | --- |
| Public application | Business data and availability | Malicious HTTP requests, compromised app account | Is there a confirmed RCE/SSRF/authorization bug? |
| Source code and CI | Build integrity, release credentials | Contributor, compromised dependency, leaked CI token | Who can run build scripts; what release rights does the job hold? |
| Registry | Images, tags, digests, push rights | Leaked registry token or bad ACL | Can an untrusted image be swapped in where nodes pull; is admission verification active? |
| Kubernetes API | Rights to create Pods/Deployments and pick ServiceAccounts | Kubeconfig/SA token, GitOps bot | Who can create privileged containers and in which namespaces? |
| Container runtime/node | Kernel, devices, filesystems, other Pods | Container process or runtime/host privileges | Does container have privileged, host mounts, capabilities, devices? |
| Cloud IAM and secrets | Workload/node credentials, databases | Token mount, workload identity, metadata service | Which credentials can be read and how broad are their permissions? |

Compromise scenarios can originate from **two distinct paths**: (a) an actor exploits a service already running privileged; (b) an actor holds rights to create or update a workload and **requests** privileged. Path (b) underscores why Kubernetes permissions and admission matter even if the app itself has zero RCE vulnerabilities.

### 5.2. Scenario T-PRIV-01: Application Suffers Code Execution

**T0:** Anonymous actor sends requests only to the API. **Assumption:** an application vulnerability allows code execution, and the API runs inside a privileged container. **Initial foothold:** execution inside the API process with the UID, capabilities, seccomp, and mounts provided by the runtime.

```mermaid
flowchart TD
    A[Request to public API] --> B{RCE vulnerability present?}
    B -->|No| C[No foothold via this path]
    B -->|Yes| D[Process in container is controlled]
    D --> E{Container privileged?}
    E -->|No| F[Bounded by sandbox, UID, capabilities, seccomp, LSM]
    E -->|Yes| G[Kernel/device/sensitive privilege surface expanded]
    G --> H{Concrete host impact path exists?}
    H -->|Unproven| I[Assess mounts, devices, kernel, runtime, and policies]
    H -->|Conditions align| J[Risk of impacting node / other workloads]
```

**Questions that must be answered:** Is `securityContext.privileged` actually `true` on the running Pod? What UID does the process run with? Which devices are exposed by the runtime? What `hostPath`/socket mounts exist? Which kernel/runtime versions and advisories apply to the node? What LSM/host firewalls/monitoring exist? Impact severity is determined by these answers, not the slogan "RCE equals host root."

**Mitigation layers:** patch API and dependency bugs; remove privileged; run non-root, drop capabilities, enable seccomp/LSM; avoid host mounts and runtime sockets; enforce RBAC/network policies; monitor runtime and nodes. **Removing privileged** does not replace fixing app vulnerabilities, yet narrows post-foothold escalation.

### 5.3. Scenario T-PRIV-02: Actor Holds Pod Creation Privileges

**T0:** Actor holds a Kubernetes token with `create pods` in a namespace. **Precondition:** the namespace lacks admission blocking privileged mode, or has an overly broad exemption. **Initial foothold:** actor creates a workload with `privileged: true`; if able to run code inside it, process powers can exceed what operators intended.

**What to evaluate:** which RoleBinding/ClusterRoleBinding grants `create pods`/`update deployments`; is Pod Security Admission `enforce` active on the namespace; do policy engines have exemptions; are images restricted by digest/trust; are node placement and service accounts controlled? `create pods` alone does not prove an actor can create a privileged Pod, since admission may deny it.

**Controls:** scope verbs/resources/namespaces; check **indirect** privileges via editing Deployments/DaemonSets; enable admission for normal workloads; secure pipelines and registries; run negative tests attempting privileged Pod creation.

### 5.4. Scenario T-PRIV-03: Infrastructure Agent or DaemonSet Artifact Replaced

A system agent may be granted privileged to observe nodes. If the agent's image is swapped due to a compromised pipeline/registry or deployment logic accepting untrusted artifacts, malicious code can run with high privileges **on every node where the DaemonSet is scheduled**.

Risk rises if the DaemonSet runs across many nodes, including nodes hosting sensitive-data workloads. Therefore, protecting `privileged` is not just fixing YAML: protect **merge rights, build permissions, signers/provenance, registry push, deploy rights, admission, and node scheduling**. Even a signed image cannot be trusted if the signing identity or build process was compromised.

### 5.5. Scenario T-PRIV-04: Mishandling a Hardware Requirement

A device management tool only needs access to one approved hardware interface. Engineers enable `privileged: true` after hitting `permission denied`. That can grant access to many unrelated devices/kernel interfaces, widening impact if the tool has a bug or its image is swapped. **The right choice** is verifying the exact target device, API/driver, UID/group, and device policy, then using the narrowest platform-supported device allocation mechanism.

## 6. Privileged Mode Risk Matrix

| Risk | Preconditions / Amplifying Factors | Potential Impact | Priority Control | Evidence to Collect |
| --- | --- | --- | --- | --- |
| Unintended host device interaction | Privileged exposes relevant device, process has rights to operate | Host data or hardware resources affected | No privileged; narrow device grant; protect drivers/nodes | Runtime config, device inventory, audits |
| Sensitive kernel operations | Needed capability/syscall is available | Escalated impact, node instability, or bug exploitation | Drop caps, seccomp/LSM, kernel patching | Process capabilities, effective seccomp/LSM, patch level |
| Impact on node processes/network | Combined with host namespaces and related rights | Read metadata or interfere with node depending on permissions | No hostPID/hostNetwork, restrict caps, node policies | PodSpec, namespace identifiers, network/process telemetry |
| Read/write host filesystem | HostPath/bind mount, device, overly broad file rights | Credential/config leak, host resource modification | No sensitive mounts, read-only where viable, restrict rights | Volume/mount list, host permissions, audits |
| Controlling runtime from container | Runtime socket mounted and actor can reach API | Create or alter unintended workloads/containers | Do not mount socket, restrict daemon access | Socket mounts, runtime audits, policies |
| Swapping privileged DaemonSet image | CI/registry/deploy account compromised, weak trust policy | Unapproved code runs across multiple nodes | Pipeline isolation, signing/verification, digests, admission | Provenance, registry audits, Deployment history |
| Node service disruption | Actor can manipulate processes/devices/network/resources | Loss of availability or cascading failures across Pods | Reduce rights, segregate nodes, quotas, monitoring | Node events, logs, workload placement |
| Concealing activity | High privileges and missing/dependent telemetry | Hard investigation, delayed alerts | Off-node logging, immutable audits, runtime monitoring | Coverage and alert drill results |

**Prioritization** should weigh public exposure, ability to gain execution, node criticality, extra privileges, number of affected nodes, detection quality, and isolation options. A risk table is a checklist for **verification**, not a claim that every privileged Pod is already exploited.

## 7. Replacing Privileged with Need-Based Least Privilege

### 7.1. Start from the Task, Not the Permission Error

Recommended workflow:

1. **Describe the business operation:** does the app bind a port, read a file, observe a node metric, access a device, or manage a network namespace?
2. **Pinpoint exact resources and APIs:** path, device, socket, syscall, capability, port, endpoint, UID/GID, namespace.
3. **Check standard platform mechanisms:** Kubernetes API, metrics API, device plugins, narrow volume mounts, Service/Ingress, workload identity, or a separately privileged operator.
4. **Design least privilege:** non-root, only required capabilities, no arbitrary host mounts, seccomp/LSM, NetworkPolicy, and dedicated service account.
5. **Run functional and denial tests** in staging to prove valid rights suffice and out-of-scope operations fail.
6. **Review exceptions if host dependencies remain:** record why no suitable alternative exists, constrain namespace/node/identity/image, set an expiration and owner.

### 7.2. Mapping Common Requirements

| Real Requirement | Commonly Abused Fix | Lower-Privilege Approach | What to Test |
| --- | --- | --- | --- |
| Web/API listens on HTTP port | Enable privileged | Use unprivileged port like 8080, Service/Ingress; if low port needed, evaluate `CAP_NET_BIND_SERVICE` per environment | App listens on right port, lacks unneeded kernel rights |
| App writes temporary data | Enable privileged or run as root | `emptyDir`/tmpfs with matching UID/GID, read-only root FS | Writes to right volume; writes to root FS blocked |
| Read workload metrics | Privileged agent or runtime socket mount | Metrics API, OpenTelemetry/app endpoint, narrowly scoped agent | Metrics sufficient; agent cannot alter workloads |
| Collect node metrics | Privileged DaemonSet on all nodes | Dedicated API/agent, node exporter via evaluated mechanism; separate rights and nodes | Accurate metrics, avoids excess process/device access |
| Use one specialized device | Enable privileged to see all `/dev` | Controlled Docker `--device`, Kubernetes device plugin/resource request when suitable | Only assigned device available; other devices unaffected |
| Modify network config | Grant privileged to web container | Separate approved controller/network operator; if truly needed, scoped capability and network namespace | Does not alter node network outside intent |
| Debug node incidents | Spin up ad-hoc persistent privileged Pod | Authenticated, time-bound, logged debug process; official ops tools | Approval and evidence recorded; rights revoked post-session |
| Build images in CI | Mount Docker daemon socket or enable privileged on all jobs | Isolated/rootless builders where viable, narrow job tokens, dedicated build environment | Untrusted jobs cannot reach release/runtime host credentials |

**No single replacement fits every system.** For instance, a device plugin still accesses host drivers; a rootless builder still needs patching and isolation; a high-privilege debug session still requires approval. The goal is **just enough privilege for one job**, with evidence that other privileges are blocked.

### 7.3. Hardened Docker Configuration Replacing `--privileged`

Example API serving only HTTP 8080, needing no device reads or host mounts:

```bash
# Reference for lab environments; replace image/digest and verify UID compatibility.
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=128 \
  --memory=256m \
  --tmpfs /tmp:rw,nosuid,noexec,size=64m,mode=1777 \
  --publish 127.0.0.1:8080:8080 \
  registry.example.com/catalog/api:demo
```

This command is strictly **illustrative**: `:demo` must be replaced by a digest-verified trusted artifact in real deployments; UID 10001 needs read rights to app files; `noexec` on `/tmp` works only if the app does not execute files from there. `--publish 127.0.0.1` limits port exposure to host loopback to illustrate reducing exposure; for external users, design an appropriate proxy/ingress. This config does not prove secure defaults for every daemon; also check seccomp/AppArmor/SELinux and actual daemon/socket rights.

**Avoid contradictory configs:** Never pair `--privileged` with `--cap-drop=ALL` and claim least privilege is achieved. **Remove `--privileged`** first and add back an individual right only when valid tests prove it necessary, with technical justification and review.

### 7.4. When One Capability Is Genuinely Necessary

The rule is `drop: ["ALL"]` and only `add` a capability confirmed necessary for functionality. For example, if a process genuinely must bind a low port and the OS does not allow it otherwise, consider `NET_BIND_SERVICE`. Yet an app listening on port 8080 **normally does not need** that capability.

Adding any capability requires answering three questions: In **which namespace** does it apply? Do runtime/kernel enforce additional checks? Can a design change eliminate the need? Broad capabilities like `SYS_ADMIN` or `NET_ADMIN` in the host network namespace should never be used to "patch" routine permission errors.

## 8. Protecting with Kubernetes Pod Security Admission

### 8.1. Why Enforce Controls at Admission?

Checking Dockerfiles or scanning images **cannot tell whether a Pod will run privileged** if that decision lies in deployment manifests. Controls must sit at Pod creation time—including Pods spawned by Deployments, Jobs, or DaemonSets—to block non-compliant configurations before containers start.

**Pod Security Standards (PSS)** have three broad profiles: `Privileged`, `Baseline`, and `Restricted`. Both **Baseline** and **Restricted** disallow privileged containers per their policies; `Restricted` adds constraints on UID, capabilities, seccomp, privilege escalation, and more.

**Pod Security Admission (PSA)** uses namespace labels to configure `enforce`, `warn`, and `audit`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-secure
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

`enforce` decides whether violating Pod creation requests are permitted or rejected; `warn` provides warnings and `audit` aids policy audit logging. `warn` and `audit` **do not replace** `enforce`. Clusters may configure exemptions or different PSS versions; check the namespace and actual enforced policy.

To avoid abrupt disruptions to running workloads, platform teams should survey manifests and business needs first, then roll out enforcement gradually. Existing running Pods are not automatically reconfigured merely by adding namespace labels; inventory runtime state and remediate non-compliant Pods across the deployment lifecycle.

### 8.2. When Are Additional Policy Engines Used?

PSA evaluates the standard PSS criteria. If a system requires finer rules—such as **allowing only a specific agent with an approved service account, image digest, node pool, and exception ID** to run privileged—deploy an admission policy engine like Kyverno/Gatekeeper or platform equivalents. Align how PSA exemptions interact with the policy engine: an overly broad namespace or admission exemption can negate intended guardrails.

**What to avoid:** policies reading `allow privileged in kube-system` that skip every Pod in that namespace. A namespace may house diverse components or receive new workloads; rights must be scoped by **subject, workload, image, node, and expiration** within tooling capabilities. When narrow exceptions cannot be expressed with pure PSA, design combined policies, RBAC, and operations accordingly.

### 8.3. Who Can Create Privileged Workloads?

A user with `create pods`, `patch deployments`, Helm chart install rights, or GitOps repo write access can **request** a privileged configuration. Whether the request succeeds depends on admission, RBAC, policies, namespace permissions, and controllers. Thus evaluate both **direct and indirect permissions**, not solely node admin accounts.

Defensive controls include: separating deploy/approve duties, locking repositories, scoping controller service accounts, avoiding wildcard `*` where unneeded, auditing PodSpec changes, and testing creation of forbidden manifests in staging.

## 9. Secure Pod Example for an API Not Needing Privileged

### 9.1. Scenario

The `catalog-api` service handles requests on port 8080, does not call the Kubernetes API, needs no host device access, and needs no hostPath mounts or kernel/network config changes. It only writes temporary data to `/tmp`. These assumptions support a **non-privileged** baseline capable of meeting Pod Security Standard `Restricted` when all related environment conditions are satisfied.

```yaml
# REFERENCE Manifest: replace image with a real digest of an approved release.
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-secure
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: catalog-secure
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: catalog-secure
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      hostPID: false
      hostIPC: false
      hostNetwork: false
      serviceAccountName: catalog-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/catalog/api@sha256:REPLACE_WITH_VALID_DIGEST
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

**Control explanation:**

1. `privileged: false` removes any request for elevated privileged mode. Paired with `capabilities.drop: [ALL]`, `allowPrivilegeEscalation: false`, and `seccompProfile: RuntimeDefault`, this forms the process-hardening baseline. Runtime profile application and real behavior still require verification.
2. `runAsNonRoot` and `runAsUser: 10001` require compatible images/binaries and file permissions. Do not revert to UID 0 or enable privileged just to resolve file write errors.
3. `readOnlyRootFilesystem` blocks writes to the container root filesystem. `emptyDir` provides dedicated scratch space at `/tmp`; `fsGroup` assists group permissions on supported volumes. Actual write rights and capacity limits still must be tested.
4. `hostPID`, `hostIPC`, and `hostNetwork` are distinct flags set to `false` to avoid sharing node namespaces. Avoid host mounts and runtime sockets unless functionally required.
5. `automountServiceAccountToken: false` limits Kubernetes token retrieval from the Pod when the app does not call the API. It does not remove separate cloud identities if provisioned independently.
6. The `restricted` namespace policy helps reject Pods violating PSS. A Deployment might be accepted by the API server while Pods created by its controller get rejected at admission; monitor Pods, events, and rollouts.

`REPLACE_WITH_VALID_DIGEST` is not a real digest; substitute a valid `sha256` digest of the release artifact before applying. This manifest also omits Services, probes, Secrets, database connections, imagePullSecrets, or NetworkPolicies; add those per your real architecture. **This is an editable template, not proof of successful execution on a cluster.**

### 9.2. Why Not Use Privileged to Fix File Write Permissions?

Suppose a non-root container fails to write `/var/cache/app`. Proper analysis asks: does the app need to write cache, can cache move to a dedicated volume, who owns the directory, which UID/GID runs, and is `readOnlyRootFilesystem` enabled? Preferred fixes typically involve providing an appropriate writable area, setting file permissions, and scoping mounts.

Enabling privileged grants numerous kernel/device rights **unrelated** to the cache error, and sometimes will not even bypass a read-only root filesystem. Every privilege exception must track real functional requirements and undergo positive/negative testing.

## 10. Practical Verification: Declaration, Admission, and Runtime

Seeing `privileged: false` in Git proves only **design intent**. Verify the actual PodSpec, namespace policies, admission behavior, and launched workload. The table below outlines three evidence levels:

| Level | Question to Ask | Valuable Evidence | Limitations |
| --- | --- | --- | --- |
| **Static** | Do manifests and CI policies forbid privileged? | YAML, policy-as-code results, PR reviews | Other manifests or different cluster policies may exist |
| **Admission** | Does the API server reject Pods requesting privileged? | Admission error, audit event, namespace policy revision | Does not inspect all runtime image behaviors |
| **Runtime** | What privileges is the container running with, and is functionality intact? | PodSpec, runtime metadata, telemetry, allowed/denied tests | Devices/kernels may differ across nodes; specify environment |

### 10.1. Checking Whether Pods Request Privileged

The following commands are **read-only** against Kubernetes configs within the operator's granted permissions:

```bash
# List Pods and inspect the privileged flag of standard containers.
kubectl get pods -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,NODE:.spec.nodeName,PRIV:.spec.containers[*].securityContext.privileged'

# View all containers, init containers, and PodSpec of a Pod.
kubectl -n catalog-secure get pod <pod-name> -o yaml

# Compare Deployment template against rolled-out Pods.
kubectl -n catalog-secure get deployment catalog-api -o yaml
kubectl -n catalog-secure get pods -l app=catalog-api -o yaml

# View namespace policy labels and Pod-related events.
kubectl get namespace catalog-secure --show-labels
kubectl -n catalog-secure get events --sort-by=.lastTimestamp
```

The `custom-columns` command lists only `containers[]` flags; it **does not cover init containers**. Inspect the full Pod YAML or use dedicated inventory/policy tools to inspect `initContainers[]` and any other platform-supported container types. A `<none>` value in the `PRIV` column usually means the PodSpec omitted the field and defaults to `false` under matching Kubernetes setups; it is not proof that all other privileges are safe.

With standalone Docker, operators can inspect daemon metadata:

```bash
# Run in an authorized Docker environment.
docker inspect --format '{{.HostConfig.Privileged}}' <container-id>
docker inspect --format 'User={{.Config.User}} CapAdd={{.HostConfig.CapAdd}} CapDrop={{.HostConfig.CapDrop}}' <container-id>
docker inspect --format 'Pid={{.HostConfig.PidMode}} Ipc={{.HostConfig.IpcMode}} Net={{.HostConfig.NetworkMode}}' <container-id>
```

Commands with `<pod-name>`/`<container-id>` are templates and require real identifiers. Values retrieved from API/daemon show **declared or stored metadata**; evaluating effective kernel privileges requires platform-approved observation channels and runtime/node facts.

### 10.2. Negative Test: Privileged Pod Blocked at Admission

In a **test** namespace with PSA `enforce: restricted` active, test a Pod containing **a single intentional violation for privileged mode**, while keeping other required Restricted fields compliant:

```yaml
# privileged-negative-test.yaml — USE ONLY IN AUTHORIZED LABS.
apiVersion: v1
kind: Pod
metadata:
  name: privileged-negative-test
  namespace: catalog-secure
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: negative-test
      image: registry.example.com/approved/test-image@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        privileged: true   # INTENTIONAL VIOLATION
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

The example above **must never reach production**. Other hardening fields are preserved to isolate `privileged: true`; some runtimes disregard `allowPrivilegeEscalation: false` when privileged, which is further reason admission must deny the Pod. Replace image/digest with a lab artifact compliant with other admission policies so the test does not fail due to a bad image reference.

In an authorized lab, use server dry-run to capture the API server decision without persisting the Pod:

```bash
kubectl apply --dry-run=server -f privileged-negative-test.yaml
```

**Expected result:** the API server rejects the Pod because the `restricted` policy prohibits privileged containers, with a denial message citing `privileged`. If the test fails due to wrong namespace, missing RBAC, or another image policy, that **does not prove** PSA blocked privileged. If server dry-run accepts it, check namespace labels, PSS version, admission plugins, exemptions, and test environment.

Server dry-run is useful, yet does not replace end-to-end deployment testing in a staging environment. Webhooks handle dry-run differently based on `sideEffects` and configuration; confirm the exact policy is evaluating requests.

### 10.3. Positive Tests and Real Permission Tests

**Positive tests** use an approved image with `privileged: false`, correct UID/GID, seccomp/capabilities, and Pod security policies. Results must verify the Pod is admitted, scheduled, started, serves API requests, and reaches authorized resources.

**Additional negative tests** should verify at least: (a) `privileged: true` is denied; (b) unauthorized `hostPath`/host namespaces or capabilities are denied by dedicated controls; (c) service account cannot read unrelated Secrets; (d) network connections outside allowlists are blocked where CNI enforces NetworkPolicy. Do not use passing test (a) to claim (b)–(d) are also secure.

| Assumption to Prove | Positive Test | Negative Test | Evidence to Archive |
| --- | --- | --- | --- |
| Normal non-privileged Pod still runs | App answers valid requests and health checks | `privileged: true` Pod is rejected by admission | Pod status, admission event, policy version |
| File permissions are right | API reads config files and writes `/tmp` | Cannot write to root FS paths lacking writable mounts | App logs/tests, PodSpec, filesystem permissions |
| Minimal API privileges | App functions without Kubernetes token | ServiceAccount cannot `get/list secrets` if unneeded | RBAC review, `kubectl auth can-i`, API audit if present |
| Restricted network | Reaches required DB/DNS cleanly | Disallowed destinations blocked | CNI policy and flow tests; isolate other connection errors |
| Runtime controls work | Normal API behavior causes no false alerts | Harmless test event matching rule triggers right alert | Sensor coverage, timestamp, alert owner, test record |

File permission or runtime behavior tests require image-compatible tooling. Many minimal/distroless images **lack a shell**, so never assume `kubectl exec ... -- sh` always works; use test harnesses, telemetry, or an authorized dedicated test workload in the lab environment.

### 10.4. Checking Effective Linux Privileges Without Overstepping Authorized Scope

Data such as `CapEff`, `CapBnd`, and `NoNewPrivs` in `/proc/<pid>/status` can help verify process state, though access and interpretation depend on namespaces, kernel, runtime, and authorization. Likewise, process seccomp state must be cross-checked against runtime metadata and node policies, not YAML manifests alone.

**Never create real privileged containers in production just to "test how dangerous it is."** Prove security policies through negative admission tests and observation of compliant workloads. Deep capability/device/kernel tests belong strictly in isolated lab plans to avoid node disruption or sensitive data exposure.

## 11. Exception Cases: Agents Truly Requiring Very High Privileges

Certain specialized infrastructure tasks cannot be performed via standard APIs or supported narrow capability/device mechanisms. When a team claims privileged is mandatory, require them to **prove necessity** and document evaluated alternatives rather than writing "the vendor agent requires it."

### 11.1. Questions Before Approval

1. Exactly what must the agent do: which kernel op, device, network, filesystem, or process? Are there logs/traces proving the need?
2. Is there an official API, device plugin, non-privileged collector, supported eBPF mechanism, or split controller architecture?
3. If a single capability or device must be granted, why won't the corresponding narrow mechanism work? Which runtime constraint blocks it?
4. Can the agent run only on dedicated node pools, reducing co-located Pods on those nodes?
5. Who can change the image, edit the DaemonSet, or alter its service account? Is the image digest-pinned and provenance/signature verified at deployment?
6. What secrets/IAM permissions reside in the Pod or on the node? Does the agent need the Kubernetes API and how broad is its RBAC?
7. Is there a plan to retire privileged mode and a schedule to re-evaluate upon kernel/runtime/agent updates?

### 11.2. Sample Risk Governance Exception Record

```yaml
# This is an exception governance record template, NOT a Kubernetes manifest.
exception_id: EX-PRIV-EXAMPLE-01
related_threats:
  - T-PRIV-03
workload: node-observer
namespace: platform-observability
service_account: node-observer
owner: platform-observability-team
risk_approver: designated-risk-owner
justification: specific_host_observation_feature_is_unavailable_without_privileged
alternatives_evaluated:
  - Kubernetes_metrics_API
  - restricted_device_or_capability_access
  - dedicated_host_service
scope:
  privileged_container: node-observer
  allowed_nodes: approved_observability_node_pool
  allowed_image: approved_digest_and_signer_policy
  permitted_actions: reviewed_host_observation_operations
compensating_controls:
  - narrow_RBAC_and_cloud_IAM
  - CI_and_registry_release_identity_restrictions
  - node_placement_and_host_access_review
  - runtime_and_off_node_audit_logging
  - incident_containment_playbook
verification:
  - agent_functional_test_without_unnecessary_host_access
  - admission_deny_for_unapproved_privileged_workloads
  - signed_release_and_digest_verification
  - authorized_exception_detection_test
expiry: REPLACE_WITH_APPROVED_DATE
review_trigger: image_kernel_runtime_or_permissions_change
remediation_plan: design_supported_non_privileged_observation_path
```

This template is a **governance document**; it does not make PSA accept the Pod automatically. If a namespace enforces `restricted`, privileged workloads are blocked unless an exception mechanism is configured. Creating an exception may combine namespace/exemption policy engines, RBAC, node controls, and approvals; verify that **other workloads in the namespace do not accidentally inherit the exemption**.

### 11.3. Limiting Blast Radius When Privileged Must Run

Compensating controls do not make privileged completely safe, yet they reduce incident likelihood and impact:

- **Node placement:** run only on approved node pools, avoiding co-location with sensitive-data workloads where architecture permits. Node selectors/taints are not security boundaries if users can edit manifests or add tolerations; enforce scheduling limits via admission/RBAC.
- **Supply chain:** isolate the agent's release identity, restrict registry push rights, verify image digests/signatures/provenance, and monitor image drift. An image signed by a compromised identity can still be malicious; protect builds and signers.
- **Identity:** dedicated service account, minimal RBAC, disable token mount if unused, restrict cloud IAM; never keep unrelated production credentials in the Pod.
- **Host hardening:** patch kernel/runtime/drivers, restrict admin/SSH access, monitor devices/processes/networks, and keep runtime sockets away from other workloads.
- **Monitoring and response:** audit Pod creators/editors, stream process/node telemetry, alert on image or privileged-flag changes, maintain node-isolation playbooks.
- **Exception lifecycle:** enforce expiration dates, re-review on major changes, keep a long-term privilege-reduction target.

## 12. Monitoring Privileged Workloads and Detecting Unauthorized Changes

An admission policy blocks violating new Pods, yet does not automatically detect **every runtime risk** or fix older Pods already running before the policy was enabled. Combine inventory, auditing, and runtime telemetry.

| Observation Source | Useful Signal | Supported Decision |
| --- | --- | --- |
| Kubernetes Pod inventory | `privileged` across all containers/init containers, namespace, node, owner, image digest | Are any workloads outside the exception list? |
| Admission logs | Privileged Pod requests allowed or denied, applied policy/exemption | Is policy active on target namespaces? |
| Kubernetes API audit | Who creates/patches/updates Pod templates, Deployments, DaemonSets, RoleBindings | Which identity created an opportunity to run privileged? |
| CI/registry audit | Image push/pull, signer, digest, build provenance, token rights | Did the agent image follow the right release pipeline? |
| Runtime process/device events | Out-of-baseline processes, device access, or suspicious kernel ops | Are there signs expanded privileges are being abused? |
| Node logs and alerts | Kernel/runtime/network config changes, node errors, security events | Has impact crossed outside the container? |
| Cloud IAM/secret access audit | Which identity uses external API/data permissions | Are credentials being misused post-foothold? |

Alerts when a new privileged Pod appears should capture at least **cluster, namespace, Pod UID, container name, owner controller, node, service account, image digest, deploying actor, policy/exception ID, and timestamp**. This lets responders distinguish an approved infrastructure agent from an application workload suddenly granted elevated rights.

### 12.1. Distinguishing Valid Deploys from Suspicious Activity

Not every privileged container indicates compromise. Certain hardware/infrastructure agents require this mode by reviewed design, though that privilege level remains a managed risk. Conversely, a privileged Pod in an application namespace **with no exception owner** demands immediate investigation even before anomalous runtime events appear.

Analysis should cross-reference: change tickets, Git commits, CI runs, image digests, policy revisions, admission decisions, and audit users. A standalone alert saying "Pod has privileged=true" proves a high-privilege config, **not that an attacker or host compromise has occurred**.

### 12.2. Testing Alerting Pipelines

In a staging environment, run **negative admission tests** to trigger policy-denied events and verify events/audits are collected and routed to owners. For "privileged Pod running" inventory alerts, use **synthetic test records** or an isolated lab system under approved safe procedures. Do not spin up real privileged workloads in production just to measure alert fidelity.

Evaluate the pipeline end-to-end: **event → collection → detection → triage → routing to on-call → response**. A sensor with a dashboard that produces no actionable alerts or has no designated owner fails operational goals.

## 13. Responding to an Unexpected Privileged Container

**Scenario:** SecOps detects a public-facing application Pod running with `securityContext.privileged: true`, violating baseline. Response must balance rapid containment with preserving needed evidence; actions depend on whether exploitation signs exist or it is purely a misconfiguration.

| Phase | Action | Evidence / Goal |
| --- | --- | --- |
| Confirm | Cross-check PodSpec, init containers, namespace, exceptions, owner, image digest, and node | Distinguish reporting noise from genuinely requested privileges |
| Triage impact | Check deploying actor, RBAC, UID/capabilities, host mounts, devices, namespaces, and co-located data | Bound potentially abusable powers without prematurely assuming node takeover |
| Contain risk | Halt anomalous releases/deploys, isolate Pod/node, or revoke credentials per playbook and urgency | Limit impact while preserving essential services and forensic state |
| Preserve artifacts | Collect Kubernetes audits, CI/registry logs, Pod events, runtime telemetry, node logs, and image provenance | Determine who made the change, when, and whether anomalies occurred |
| Investigate root cause | Check whether privileged came from manifest bug, admission gap, broad exemption, deploy perms, or compromise | Target fixes at policy, pipeline, or app accurately |
| Recover | Return workload to non-privileged and run regression tests; if node compromise is suspected, rebuild node and rotate credentials via trusted recovery | Restore verified state and strip residual privileges |
| Re-verify | Negative admission tests, positive functional tests, runtime monitoring, inventory and exception checks | Prove the flaw cannot recur along the identified deploy path |
| Improve | Feed findings into threat models, backlog, policy-as-code, and review processes | Prevent recurrence and shorten detection time |

**Crucial operational point:** Deleting or restarting a Pod is insufficient if the image was altered, tokens leaked, or the node was truly compromised. If host impact is suspected, assess **the node and co-located workloads**, consider credential rotation, and isolate/reimage the node per approved procedures. Conversely, a lab test properly denied by admission requires no production-incident response.

## 14. Capstone Lab: Removing Privileged from a DaemonSet

### 14.1. Prompt

A platform team uses a `node-observer` DaemonSet to collect node metrics. The legacy manifest has:

```yaml
# HYPOTHETICAL snippet for analysis, NOT a deployment-ready manifest.
spec:
  template:
    spec:
      hostPID: true
      hostNetwork: true
      containers:
        - name: observer
          image: registry.example.com/platform/node-observer:latest
          securityContext:
            privileged: true
```

The agent runs across many nodes, including nodes running production APIs and sensitive data services. The team states privileged helps "read all metrics," yet has no documentation on required capabilities/devices, has not checked whether metrics APIs suffice, and lacks dedicated admission image verification. Several CI jobs hold registry push rights; credential scope and permissions await verification.

**Do not assume** the image contains malware, CI tokens are compromised, or containers hold full host control. The exercise asks for a **conditional** risk analysis and a verifiable privilege-reduction plan.

### 14.2. Learner Tasks

1. List potentially affected assets: kernel, devices, node filesystem, admin services, co-located workloads, registry, and related credentials. Identify plausible actors and T0 privileges from apps, CI/registry, or deploy permissions.
2. Separate impacts of **`privileged`**, **`hostPID`**, **`hostNetwork`**, and **mutable tags**; do not lump all four into "container escape."
3. Interview owners to identify which metrics truly require process/host-network/device access, preconditions, and exact permissions. Mark unverified claims.
4. Propose at least two alternative architectures: non-privileged agent using existing APIs, narrowly scoped capability/device agent, or separately managed host service. Analyze functional and security trade-offs.
5. Draft a test non-privileged manifest with `privileged: false`, limited capabilities, non-root where compatible, seccomp/LSM, and no excess host mounts; test metric collection.
6. Write requirement `SEC-PRIV-01`: application workloads must not request privileged; exception agents require documentation and apply strictly within approved scope. Propose admission policies and deploy rights to enforce it.
7. Build **one positive test** for metrics/function, **one negative admission test** for out-of-scope privileged Pods, and **one detection test** for policy-violating configs.
8. If results show privileged must remain, write an exception record specifying owner, approver, namespace, nodes, image/digest, remaining rights, review deadline, and retirement plan.
9. Write a response playbook for seeing a new privileged-agent image digest without release evidence or an out-of-baseline process/node alert.

### 14.3. Reference Solution Matrix

| Finding | What Must Be Verified | Security Requirement | Completion Evidence |
| --- | --- | --- | --- |
| `privileged: true` | Which capability or device does agent need; replaceable by API? | `SEC-PRIV-01`: deny by default, only approved exceptions | Policy deny for out-of-scope Pods; effective privileges reviewed |
| `hostPID: true` | Must it inspect every node process? | Do not share node PID unless required | Metric test with hostPID false; PodSpec audit |
| `hostNetwork: true` | Which node loopback/interface does agent need? | Avoid host network if API/Pod network suffices | Actual network path, listener, and policy tests |
| `latest` tag | Who can push/overwrite; which release source is trusted? | Digest-pinned images and org trust policy | Registry audit, provenance, admission decision |
| DaemonSet across many nodes | Which nodes hold sensitive assets? | Restrict node placement and deploy rights by risk tier | Node/Pod list, RBAC/admission review |
| Unclear monitoring coverage | Do sensors/alerts observe privileged configs and node events? | Assigned owner and end-to-end alert test | Alert drill, latency, recipient, logs |

**Deliverables:** a trust boundary diagram, threat scenarios with actor/foothold/conditions/impact, a functional least-privilege plan, proposed manifest, positive/negative test matrix, exception record if needed, and incident response plan. Any claim of "secured" must rely on **tests actually run** in the target environment; tabletop exercises can only state "intended design."

### 14.4. Evaluation Rubric

| Criterion | Passing Standard |
| --- | --- |
| Understands privileged | Accurately describes expanded rights and runtime/kernel dependencies |
| Separates security layers | Does not confuse root, capabilities, host namespaces, hostPath, and privileged |
| Addresses root cause | Reduces privileges to functional needs rather than enabling privileged to bypass permission errors |
| Policy | Enforces admission deny for non-exempt workloads with clear ownership |
| Testing | Includes positive, negative, runtime checks, and contextual evidence |
| Exceptions | Narrow scope, approvals, expiration date, compensating controls, and reduction plan |
| Response | Covers confirmation, containment, artifact preservation, recovery, and re-verification |

## 15. Common Mistakes

| Mistake | Harm | Right Practice |
| --- | --- | --- |
| "Running root with privileged is the same as normal root." | Overlooks device/capability rights and sandbox relaxation | Review every layer: UID, caps, devices, seccomp, LSM, namespaces, mounts |
| "Non-root compensates for privileged." | Leaves runtime-expanded privileges unchecked | Remove privileged, then enforce non-root and additional limits |
| "App needs port 80, so it must run privileged." | Grants broad host powers just for one small network task | Use high port/ingress or narrow capability if justified |
| "Granting `SYS_ADMIN` is always safer than privileged." | `SYS_ADMIN` is very broad and poses major risk with host namespaces/mounts | Identify narrow API/action; avoid broad capabilities if alternatives exist |
| "Seccomp is declared, so privileged isn't risky." | Privileged can override/relax seccomp/LSM depending on runtime | Verify runtime, keep privileged false, and enforce policies |
| "Without `hostPID`, privileged cannot touch the node." | Devices/kernel/mounts are separate vectors independent of hostPID | Review device exposure, capabilities, hostPath, sockets, kernel |
| "A Pod passed CVE scanning cleanly, so privileged is fine." | Scanning does not prove zero malware or safe runtime privileges | Combine supply-chain trust, admission, least privilege, and telemetry |
| "PSA `warn` blocks privileged." | `warn` only warns; `enforce` is needed to reject | Inspect namespace labels and run negative admission tests |
| "No privileged Pods in Deployments means cluster has none." | DaemonSets, Jobs, static Pods, init containers, or legacy configs may differ | Inventory all workloads/clusters within granted permissions |
| "An exemption in an infra namespace is good enough." | Broad exemptions let unintended workloads run privileged | Bind identity, image, node, scope, and expiration; monitor |
| "Deleting an alerting Pod solves the issue." | Nodes, credentials, or images may still be affected | Investigate scope, preserve artifacts, revoke, and perform verified recovery |

## 16. Project Adoption Checklist

- [ ] Maintain an inventory of **all containers and init containers** running privileged by namespace, owner, node, and image digest.
- [ ] Normal application workloads run with `privileged: false` or omit it to default `false`; never enable privileges for uninvestigated permission errors.
- [ ] Verified Linux capabilities, UID/GID, `allowPrivilegeEscalation`, seccomp, AppArmor/SELinux, and effective devices.
- [ ] Separately reviewed `hostPID`, `hostIPC`, `hostNetwork`, hostPath, mount propagation, and runtime sockets.
- [ ] Images come from trusted sources with scan/SBOM/provenance bound to exact digests; pipelines, signers, and registry tokens are scoped.
- [ ] Kubernetes API/RBAC, cloud IAM, service accounts, and secret scopes match actual workload needs.
- [ ] Pod Security Admission Baseline/Restricted or equivalent policies are **enforced** on target namespaces, with tests rejecting privileged Pods.
- [ ] Positive tests prove non-privileged workloads run business/metric tasks and negative tests prove excess rights are blocked.
- [ ] Device, kernel, or network requirements use narrowly scoped platform mechanisms where supported, backed by test evidence.
- [ ] Legitimate privileged agents carry approved exceptions: scope, owner, node placement, image trust, expiration, compensating controls, and reduction plan.
- [ ] Kubernetes audits, registry/CI audits, node/runtime telemetry, and alerts detect unapproved privileged workloads.
- [ ] Response procedures verify nodes/credentials/images as needed, preserve evidence, and re-verify after recovery.
- [ ] Any change to kernel/runtime, CI, admission policies, or functional requirements triggers a privileged-access re-review.

## Conclusion

**`privileged` mode weakens multiple container security barriers simultaneously**, spanning Linux capabilities and device access to syscall/LSM limits as applied by the runtime. Because containers usually share a kernel with the node, a foothold inside a highly privileged workload can produce impact far beyond the application's scope—particularly when combined with host mounts, host namespaces, over-broad Kubernetes/IAM permissions, or untrusted supply-chain artifacts. Even so, accurate evaluation must rely on **effective privileges, runtime configuration, actually reachable resources, and exploitation preconditions**, rather than assuming every privileged container has already compromised the host.

In `DEVSECOPS_CONTAINER_SECURITY`, the sustainable defensive posture is **non-privileged by default**, substituting task-scoped least privilege, image and pipeline verification, admission policy enforcement, testing both allowed and forbidden behaviors, and runtime/node observability. When an exception is genuinely unavoidable, require **an owner, narrow scope, expiration, compensating controls, and verification evidence** so high privileges never silently become the system default.
