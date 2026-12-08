# Managing Add-Ons and Cluster Version Compatibility

A **Container Service for Kubernetes (ACK)** cluster consists of more than `kube-apiserver`, `kubelet`, and application Pods. To assign Pod IPs, provision ESSD/NAS volumes, resolve DNS, expose Ingress, collect logs, feed metrics to HPA, or enforce security, the cluster relies on numerous **add-ons**. Changing the **Kubernetes control plane** version can break an older component against new APIs; conversely, upgrading an add-on can fail if nodes, container runtime, CRDs, or RAM permissions do not meet its prerequisites.

In **Alibaba Cloud ACK**, add-on governance spans **inventorying**, identifying **owners and management modes**, checking **compatibility matrices**, verifying **dependencies**, planning **install/upgrade** steps, monitoring health, preparing **recovery paths**, controlling costs, and recording changes. It is never a matter of clicking Upgrade and assuming everything stays fine.

This lesson belongs to the **ACK Container Platform** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners explore building, securing, and operating applications on Alibaba Cloud—from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration. This lesson focuses on component management in **ACK managed clusters**; distinct limits of **ACK Serverless, ACK Edge, ACK Lingjun**, and dedicated clusters are noted where relevant.

> **Version note:** illustrative data reflects Alibaba Cloud documentation published up to **November 2026**. Support scope, versions, managed/unmanaged modes, APIs, region limits, and upgrade order may change. **ACK Console, pre-check reports, release notes of the target Kubernetes version, and component changelogs** are the authoritative source for any live cluster. Lab commands below are primarily read-only.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Explain differences among **system components**, **ACK add-ons**, **self-managed Helm charts**, operators/CRDs, and regular workloads.
2. Inventory cluster version, node/kubelet/container runtime, installed components, versions, and states using **ACK Console**, `kubectl`, and `helm`.
3. Build a **compatibility matrix** across **Kubernetes API/control plane**, **kubelet**, **CNI**, **CSI**, **DNS**, **Ingress**, observability, and extensions.
4. Explain the flow **pre-check → risk assessment → canary/staging → upgrade → verification → completion or recovery**, separating add-on rollbacks from non-rollbackable control plane upgrades.
5. Identify risks from **deprecated APIs**, CRD versions/conversion webhooks, admission webhooks, node OS/containerd, RAM roles, and cloud access permissions.
6. Schedule upgrades for interdependent networking/storage groups without accidentally uninstalling live cluster dependencies.
7. Verify **DNS, Pod networking, PVC/CSI, Ingress, HPA, and logs/metrics** post-upgrade via end-to-end checks.
8. Estimate impacts on **SLOs, ALB/CLB/SLS/ARMS/Prometheus costs**, availability, and backup/DR risks.
9. Complete a compatibility audit lab and propose a change plan **without modifying production resources**.

## 2. What Layers Make Up an ACK Cluster?

In an ACK managed cluster, **Alibaba Cloud manages the control plane** per edition/plan. ECS nodes, CNI, CSI, and many add-ons run inside the cluster or are managed by ACK as platform services. The shared responsibility boundary depends on how each component is installed.

~~~mermaid
flowchart TB
  U["Operator / GitOps / ACK Console"] --> API["ACK-managed Kubernetes API server"]
  API --> CTRL["Control plane: scheduler / controller manager"]
  API --> ADD["Add-ons / extensions"]
  subgraph NODE["ECS node pools"]
    K["kubelet + containerd"]
    NET["Terway or Flannel CNI"]
    CSI["CSI node plugin"]
    APP["Application Pods"]
    K --> APP
    NET --> APP
    CSI --> APP
  end
  ADD --> DNS["CoreDNS / metrics-server"]
  ADD --> ING["ALB / NGINX / MSE Ingress"]
  ADD --> STORE["csi-provisioner / storage-operator"]
  ADD --> LOG["Logtail / Managed Prometheus"]
  API --> K
  ING --> ALB["Alibaba Cloud ALB / CLB / MSE"]
  STORE --> EBS["ESSD / NAS / OSS"]
~~~

**One add-on often spans multiple objects**: Deployments/DaemonSets, ServiceAccounts, ClusterRoles, CRDs, webhooks, ConfigMaps, Secrets, Services, and sometimes **external Alibaba Cloud resources**. Deleting a Deployment does not cleanly uninstall an add-on; uninstalling add-ons out of order can leave behind billable ALBs, CLBs, EIPs, disks, PVs, or CRDs.

### Terms to Distinguish

| Term | Meaning | Who should touch it? |
|---|---|---|
| **System component** | Core ACK foundation component, typically installed by default | Via ACK-supported paths only |
| **ACK add-on** | Component with a management card on the Add-ons page supporting install/upgrade/uninstall/configure | Platform operator via supported Console/API |
| **Managed component** | ACK deploys and maintains certain Pods or control-plane logic | Never `kubectl edit` ACK-managed resources manually |
| **Unmanaged/self-managed add-on** | Pods/configs live inside the cluster, org participates in O&M | Platform team manages while keeping ACK compatibility |
| **Third-party Helm release** | Self-deployed chart, not necessarily visible in ACK Add-ons | Release owner / GitOps team |
| **Operator** | Controller extending Kubernetes via CRDs/reconciliation | Operator owner, aligned with API/CRD versions |
| **CRD and webhook** | Extended resource definitions and admission/conversion APIs | Operator owner; changes can impact the entire cluster |

**Do not assume the Add-ons page and `helm list -A` produce identical inventories.** Managed components may be hidden from `kube-system` or Helm; manually installed Helm charts may not appear in Console Add-ons. Combine multiple sources.

## 3. Common Add-On Groups on ACK

Per ACK managed cluster catalogs, components fall into networking, storage, security, observability, application, and resource-extension groups.

| Group | Common components | Role | Impact if broken |
|---|---|---|---|
| **DNS** | `coredns`, `node-local-dns` | Resolves Services and internal/external hostnames | Pods fail to locate RDS/Redis/Services |
| **CNI** | `terway` or `flannel` | Pod IP/networking and routing | Pods get no IPs, request timeouts |
| **Cloud integration** | `cloud-controller-manager` | Syncs LoadBalancers, nodes, and cloud resources | `Service type: LoadBalancer` stops reconciling |
| **Storage CSI** | `storage-operator`, `csi-plugin`, `csi-provisioner` | Provisions/mounts/detaches ESSD, NAS, OSS volumes | PVCs Pending, Pods stuck ContainerCreating |
| **Ingress** | `alb-ingress-controller`, `nginx-ingress-controller`, MSE Ingress | HTTP/HTTPS routing, certs, backends | 404/502, loss of public traffic |
| **Monitoring** | `metrics-server`, `ack-arms-prometheus`, `ack-onepilot` | HPA, metrics, and tracing | HPA loses metrics, blind alerts |
| **Logging** | `logtail-ds` / SLS integrations | Container/pod/node logs | Loss of incident forensics |
| **Security/IAM** | `ack-pod-identity-webhook`, `ack-ram-authenticator`, `gatekeeper` | RRSA, authentication, policy enforcement | Pods lack credentials or admission blocked |
| **Scaling/scheduling** | CronHPA, Vertical Pod Autoscaler, ACK virtual node | Adjusts replicas/resources/compute | Scaling stops or scheduling fails |
| **App management** | `ack-kruise`, migrate-controller | Advanced rollouts/backups/migrations | Broken deployment/migration state |

**CNI is not an add-on you can casually remove anytime.** Clusters created with **Terway** or **Flannel** have deep network mode, vSwitch, policy, and IP allocation dependencies. Never uninstall a live CNI to try installing another like swapping themes; network migration requires a product-supported plan.

### Managed vs. Unmanaged in Practice

Take `csi-provisioner`: 2026 CSI docs state **new clusters use managed mode by default**; provisioner Pods may **not appear in `kube-system`**, unlike older unmanaged Deployment setups. During audits, **do not report a component missing** just because `kubectl get deploy -n kube-system` omits it; inspect the Console Add-ons card/version and deployment mode.

Similarly, CoreDNS has managed and unmanaged editions, differing in customizability and who guarantees availability. Identify the exact edition before editing ConfigMaps or Deployments.

## 4. Version Compatibility Goes Beyond Kubernetes Minor Versions

### 4.1. Version Axes That Must Be Evaluated Together

~~~mermaid
flowchart LR
  K8S["Kubernetes control plane version"] --> API["API versions / feature gates"]
  K8S --> KUBE["kubelet versions"]
  KUBE --> CRI["containerd / OS image / kernel"]
  API --> CNI["CNI: Terway / Flannel"]
  API --> CSI["CSI / Storage operator"]
  API --> DNS["CoreDNS / metrics-server"]
  API --> ING["Ingress controller + CRDs"]
  CRI --> CNI
  CRI --> CSI
  ING --> WEB["Admission webhook / Gateway API"]
  CSI --> PV["PV/PVC/StorageClass"]
~~~

A component may support Kubernetes API 1.35 yet break on your **node OS**, **containerd**, **CRD** version, **admission webhook**, or **RAM** policy. A minimal matrix must cover:

| Axis | Verification question |
|---|---|
| Control plane | What is the Kubernetes version and ACK patch build? |
| Nodes | Which kubelet versions? Are node pools uniform or skewed across minors? |
| Runtime | Is the `containerd` version supported by ACK and add-ons? |
| Node OS/CPU | Alibaba Cloud Linux/ContainerOS, amd64/arm64, compatible kernel/eBPF/NVMe? |
| Component version | Installed vs. target version, changelog, supported K8s range |
| Cloud integration | Using supported CLB/ALB/OSS/ESSD/ENI resource types? |
| API/CRD | Any removed APIs or legacy CRD schemas? Do webhooks still work? |
| IAM | Are RAM roles, OIDC/RRSA, image registries, and API permissions aligned? |
| Topology | VPC/vSwitch/zones, IPv4/IPv6, ENI quotas, DNS, and Service CIDR |
| Operations | Canary, rollback window, PDBs, quotas, monitoring, and owner assigned? |

Some add-ons version images like `v1.17.6`, others like `v1.14.5-release.1` or build hashes. **Never compare version strings lexicographically across different components**; check each **component-specific changelog**.

### 4.2. ACK Kubernetes Versions and Support Lifecycle

Per ACK managed cluster support tables updated **15/09/2026**:

| Minor | ACK release | Published End of Support | Status as of 29/11/2026 |
|---|---|---|---|
| **1.36** | 05/2026 | **30/05/2027** | Within published support window |
| **1.35** | 02/2026 | **28/02/2027** | Within published support window |
| **1.34** | 09/2025 | **30/09/2026** | Past published support cutoff |

This is a **documentation snapshot**, not a static list; always check live **Kubernetes versions supported by ACK** docs and Console when reading later. ACK typically lets users create clusters on the **three most recent minors**, though eligibility varies by release, region, and cluster type.

ACK versions look like `1.36.2-aliyun.1`: upstream Kubernetes semver and ACK's patch build carry distinct information. Running **past end-of-support** risks unpatched security gaps, limited technical support, and forced-upgrade notices under policy.

### 4.3. Kubelet and Container Runtime Skew

ACK upgrades clusters in order: **control plane** then **node pools**, while enforcing ACK's version skew limits. October 2026 docs state that on clusters running **Kubernetes 1.30 or later**, the control plane may sit up to **two minor versions** ahead of the oldest kubelet under specified conditions; do not assume every 2-minor skew combination works for every add-on.

Kubernetes **1.24+** dropped Docker as a **built-in container runtime** in ACK; nodes must use **containerd** per migration guides. Plugins like CNI/CSI or runtime security agents depend on kernel features, metadata APIs, and runtime sockets. Clusters with legacy Docker nodes must resolve runtime migration before jumping incompatible minors.

### 4.4. Always Read Target-Version Release Notes

For example, **ACK Kubernetes 1.36 release notes** list required core component versions and CSI recommendations; Terway must meet minimum versions specified for that release and cluster type. When targeting 1.36, never pull an old Terway chart merely because it ran on 1.31.

**Policy:** never pick target versions by guessing "latest on GitHub." ACK tests and ships customized builds and patches; follow **ACK Add-ons recommendations and ACK release notes**.

## 5. Inventorying State Before Deciding to Upgrade

### 5.1. Inventory from ACK Console

In **ACK Console**:

1. Select the environment's account/region and open **Clusters**.
2. Open the cluster; record **Cluster ID**, **type/edition**, **Kubernetes version**, **region**, **node pools**, and node counts.
3. Open **Add-ons** (shown in some UIs as **Components and Add-ons**).
4. Across **Networking, Volumes/Storage, Security, Logs and Monitoring...**, record component names, installed versions, available versions, status, and managed mode.
5. Open changelogs/upgrade notes for each upgradable component; **do not click Upgrade yet**.
6. Open **Inspections and Diagnostics → Cluster Check** to review applicable pre-checks (menu path may vary by edition).

**ACK manages many components via Console.** Never upgrade an ACK-managed release directly with Helm unless product docs instruct it, as ACK may overwrite or reject conflicting changes.

### 5.2. Read-Only Commands via kubectl

Use a kubeconfig pointing to the right cluster with authorized **read-only** RAM/RBAC permissions. Verify context first:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl version --client

# Server version queried per client capabilities and permissions.
kubectl version

# Node pools, OS images, and kubelet versions.
kubectl get nodes -o wide
kubectl get nodes -o custom-columns=\
NAME:.metadata.name,\
KUBELET:.status.nodeInfo.kubeletVersion,\
RUNTIME:.status.nodeInfo.containerRuntimeVersion,\
OS:.status.nodeInfo.osImage

# Health of visible system workloads via API.
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets,statefulsets -n kube-system

# Extension APIs and resources needing compatibility tracking.
kubectl get apiservices
kubectl get crds
kubectl get ingressclasses
kubectl get storageclasses
~~~

These commands **make zero changes**. Some objects may not appear due to **managed mode** or limited RBAC; distinguish `Forbidden` from `NotFound` or an actually empty list.

### 5.3. Helm Inventory and GitOps State

If permitted to view team releases:

~~~bash
# List existing Helm releases only.
helm list -A

# Read revision metadata for a team-managed release only.
helm history demo-controller -n platform-system

# Inspect workloads in a known controller namespace.
kubectl get pods -n platform-system
~~~

Never assume every resource created by a Helm release stays in one namespace; charts may install cluster-scoped **ClusterRoles, CRDs, and webhooks**. Inventory should also track app owners, chart sources, digests/versions, Git commits, and management tool (ACK Console, Helm, Argo CD, Flux, or operator).

### 5.4. Sample Inventory Table

| Component | Installed | Owner | Type | Risk | Check status |
|---|---|---|---|---|---|
| Terway | Record from Console | ACK/network team | CNI | Pod IP exhaustion | ... |
| CoreDNS | Record from Console | ACK/platform | DNS | Service resolution failure | ... |
| csi-plugin | Record from Console | ACK/storage | CSI DaemonSet | PVs fail to mount | ... |
| csi-provisioner | Record from Console | ACK/storage | CSI controller | PVCs fail to provision | ... |
| ALB Ingress Controller | Record from Console | Platform/edge | Ingress | HTTP/HTTPS outage | ... |
| ack-arms-prometheus | Record from Console | Observability | Metrics | Lost alerts | ... |
| Team operator | Chart + Git commit | App team | Self-managed | CRD/conversion failure | ... |

## 6. Installing, Configuring, Upgrading, and Uninstalling Add-Ons

### 6.1. Using the Proper Management Page

Per official ACK managed cluster guidance:

1. **ACK Console → Clusters → cluster → Add-ons**.
2. Locate the component card under its category.
3. If uninstalled: **Install** after checking prerequisites.
4. If an older upgradable version exists: **Upgrade** (when button is offered).
5. Where supported: **Configure** parameters.
6. **Uninstall** only after verifying zero workloads/resources still depend on it.

Console actions have built-in pre-checks and progress logs. **Never treat an enabled Upgrade button as production approval**; ensure a change plan, maintenance window, and recovery plan exist.

### 6.2. Pre-Install Checklist

| Check | Examples to verify |
|---|---|
| Cluster type | Does the add-on support ACK managed/Serverless/Edge/Lingjun? |
| Kubernetes | Is the target version compatible? |
| Node platform | OS/kernel/amd64-arm64/CRI/ENI, node capacity |
| Dependencies | CRDs, storage-operator, CNI, external ALB/CLB/OSS |
| Network | VPC/vSwitch/IP quotas, image registry, DNS endpoints |
| RAM/RBAC | ServiceAccount/RRSA/managed role has required permissions |
| Helm/CRD collision | Does another release already claim the same resource names/CRDs? |
| Security | Admission webhooks, policies, secrets, network policies |
| Availability | Replica counts, readiness, anti-affinity, PDBs |
| Cost | ALB/CLB/EIP, logs, Prometheus, external storage |

For example, installing ALB Ingress Controller can create or manage **ALB instances**; uninstalling it without cleaning up `AlbConfig` per procedure can leave ALBs running and accruing fees.

### 6.3. Caution with Configure and Uninstall

- **Configure** may trigger controller restarts or rollouts; readmes/changelogs indicate which parameters are safe to change. Never hand-edit managed Pod templates without official instructions.
- **Uninstalling CSI/CNI/DNS** can cut Pod networking, volumes, or DNS cluster-wide; never treat it as "clearing cache."
- **Deleting CRDs** risks deleting all matching Custom Resources, including routing or policy objects. Never delete CRDs just to try a clean reinstall.
- **Deleting StorageClasses, PVs, or PVCs** is unsafe without verifying reclaim policies and data status.
- **Uninstalling Ingress controllers** can orphan billable cloud Load Balancers, rules, certificates, or DNS endpoints.

## 7. Cluster Pre-Checks and Component Pre-Checks

ACK offers **cluster checks** for upgrades, migrations, add-on installs/upgrades, and node pools. Checks catch common issues **before mutating the system**, yet cannot cover every custom app API or extension.

### 7.1. Check Categories

| Pre-check | Typical findings |
|---|---|
| **Cluster resources** | ECS, VPC, SLB, disks, quotas, cluster/node states |
| **Components** | Unhealthy controllers, version skew, unexpected custom configs |
| **Deprecated API** | Manifests or CRDs using APIs removed in target Kubernetes |
| **CSI** | NotReady nodes, annotation/CSI driver/StorageClass mismatches |
| **CCM** | Upgrades impacting SLB or blocked CCM versions |
| **Ingress** | Controller Deployment, ConfigMap, LB Service, or ingress rule issues |
| **Monitoring/IAM** | RAM roles lacking permissions or agents failing startup |

Interpret **Normal/Warning/Abnormal** findings by impact and remediation advice. Never silence an **Abnormal** check by hacking core resources or uninstalling add-ons just to turn the check "green."

### 7.2. Passing Pre-Check Does Not Prove Application Compatibility

ACK checks component readiness, yet cannot automatically validate every:

- Application HTTP/API endpoint behavior.
- Custom scheduler plugins or in-house operators.
- External clients calling removed Kubernetes APIs.
- Custom admission webhooks or conversion webhooks.
- Runtime dependencies, `HostPath`, and native libraries.
- Subtle impacts on TLS, DNS caching, network policies, or DB sessions.

Run **staging/canary + business tests** alongside pre-checks. Passing pre-check is **necessary, not sufficient** for SLA compliance.

### 7.3. Example Result Interpretation

~~~text
Cluster: ack-orders-prod (example)
Current: Kubernetes 1.35.x-aliyun.y
Target: 1.36.x-aliyun.z

Check A - deprecated APIs: WARNING
  Team's ingress controller uses a deprecated API.
  Action: update manifest/changelog, deploy to staging, re-scan.

Check B - CSI plugin: ABNORMAL
  Node NotReady detected.
  Action: restore node health, verify CSI and PVs before upgrade.

Check C - ALB: NORMAL
  Action: still test HTTPS routing; do not declare the whole app PASS.
~~~

These are **simulated outputs**. Never use sample results here to decide live cluster upgrades.

## 8. Deprecated APIs, CRDs, and Admission Webhooks

Kubernetes periodically **removes older API versions** after deprecation windows. An add-on written for an older API can fail to create Custom Resources, watch/list objects, or serve admission calls once the control plane advances.

### 8.1. Common Examples

| Resource | Modern API to use | Common failure pattern |
|---|---|---|
| Ingress | `networking.k8s.io/v1` | Manifest still uses `extensions/v1beta1` or `networking.k8s.io/v1beta1` |
| PodDisruptionBudget | `policy/v1` | Old manifests/charts use `policy/v1beta1` |
| CronJob | `batch/v1` | Manifest uses `batch/v1beta1` |
| HPA | `autoscaling/v2` | Charts/operators use old versions or metric schemas |
| CRD | `apiextensions.k8s.io/v1` | `v1beta1` CRDs rejected on newer clusters |

These illustrate **migrating deprecated APIs to supported ones**, not an exhaustive list for your target version. Check Kubernetes/ACK release notes and your cluster's deprecated API audit report.

### 8.2. Valid Ingress v1 Example

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-ingress
  namespace: orders
spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 8080
~~~

**IngressClass `alb` is illustrative.** On a live ACK cluster, inspect `kubectl get ingressclass` and your controller/AlbConfig. A manifest for `api.example.com` does not automatically provision TLS certificates or ALBs without configured infrastructure.

### 8.3. CRD Conversion and Webhooks

Before upgrading an operator, check:

1. Which `served`/`storage` versions does the CRD declare? Is a conversion webhook active?
2. Are webhook Service endpoints and TLS certificates valid?
3. Can the target controller parse existing CRD objects?
4. If CRD schemas change, **back up Custom Resources** and plan schema migration.
5. If a webhook uses `failurePolicy: Fail`, breaking it **blocks creation/updates of many workloads**.
6. Will `helm uninstall/upgrade` delete CRDs, finalizers, or resources?

**Never delete `ValidatingWebhookConfiguration` or `MutatingWebhookConfiguration` arbitrarily just to pass pre-check**: doing so can disable critical security controls. Identify the webhook owner and upgrade its controller/CA properly.

## 9. CNI: Terway, Flannel, and Network Upgrade Risks

### 9.1. Two Network Models to Distinguish

**Terway** integrates with Alibaba Cloud ENI/IPAM, supporting ENI/trunk and eBPF modes depending on version. **Flannel** provides ACK-supported CNI routing. CNI is tightly coupled to Pod IP allocation and VPC routing; it cannot be swapped casually like a frontend chart.

| Concern | What to assess |
|---|---|
| Pod IPs / ENIs | Are enough free IPs left in vSwitches and ENI/secondary IP quotas? |
| CNI version | Compatible with target Kubernetes, node OS/kernel, container runtime? |
| NetworkPolicy | Do policies keep enforcing post-update? Any eBPF/iptables dependencies? |
| IPv6 | Dual-stack mode, prefix management, kernel support? |
| DNS | Can Pods still query CoreDNS/NodeLocal DNSCache? |
| Node replacement | Does the CNI daemon configure routes/ENIs cleanly on fresh nodes? |
| Cross-node traffic | Any unusual packet loss or timeouts after rollout? |

### 9.2. Terway Release Notes Are Authoritative

Per **Terway release notes** updated August 2026, Terway `v1.10+` supports Kubernetes `1.31+` and Terway `v1.9` supports `1.30+` within documented ranges; Kubernetes 1.36 release notes also specify **distinct minimum versions for Terway/TerwayControlplane**. This shows why **a generic ">= x" rule cannot replace the compatibility matrix of your exact target Kubernetes minor**.

Never grab the newest Terway image from a registry and patch the DaemonSet image manually; always use the **ACK component upgrade path** and inspect impact/reboot/rollout notes in the changelog.

### 9.3. Post-CNI-Upgrade Verification

~~~bash
# Read-only checks on node and Pod state.
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Run only if daemonsets/components exist and RBAC allows.
kubectl -n kube-system get daemonsets

# Check events for sandbox creation, IP allocation, scheduling errors.
kubectl get events -A --sort-by=.lastTimestamp
~~~

**Do not treat `Running` Pods as sufficient proof**: test Service reachability, internal VPC calls to RDS/OSS, NetworkPolicy allow/deny paths, DNS resolution, and cross-zone connectivity.

## 10. CSI: csi-plugin, csi-provisioner, and storage-operator

CSI manages the lifecycle of PersistentVolumes/PVCs backed by **ESSD cloud disks, NAS, and OSS**. CSI incompatibilities can cause Pods stuck in `ContainerCreating`, PVCs stuck in `Pending`, detach/attach failures, or inability to provision new volumes.

### 10.1. Role of Each Component

| Component | Role | Impact if broken |
|---|---|---|
| **storage-operator** | Manages lifecycle and capabilities of storage components | Storage configs/reconciliation lose consistency |
| **csi-plugin** | Node driver: mount, unmount, node-level volume ops | Pods cannot mount PVs |
| **csi-provisioner** | Controller: provisioning/deletion/resizing/snapshots per capabilities | New PVCs stay unbound / volumes fail to provision |
| **csi-compatible-controller** | Supports FlexVolume → CSI migration phase | Unresolved legacy migration dependencies |

**Managed `csi-provisioner`** may show no controller Pod in `kube-system`. Avoid compounding issues by manually creating an unmanaged `csi-provisioner` Deployment alongside it.

### 10.2. Upgrade Order: Always Check the Exact Operation Docs

2026 Alibaba Cloud documentation contains an **important discrepancy to verify**:

- The **Upgrade clusters** page updated **30/10/2026** lists **`storage-operator → csi-plugin → csi-provisioner`**.
- The **Manage the csi-plugin and csi-provisioner components** page updated **21/09/2026** lists **`storage-operator → csi-provisioner → csi-plugin`**.

Because component dependencies, versions, and published docs are not fully uniform here, **never claim one fixed order is universally right**. Before upgrading storage on a real cluster:

1. Record cluster ID, Kubernetes version, component versions, managed mode, and FlexVolume migration state.
2. Run the **component pre-check** in the Console.
3. Read the **target release changelog and exact CSI guide inside the Console**.
4. Confirm the ACK-recommended order for that exact version; if conflicting docs apply to your setup, **confirm with Alibaba Cloud Support before touching production**.
5. Upgrade one component at a time, check PVCs/Pods, and halt immediately on anomalies.

Never rely on "an order remembered from a lesson" to modify production storage. This is a practical reminder of why **lifecycle management requires version-exact sources**.

### 10.3. Pre- and Post-CSI-Upgrade Checks

~~~bash
# Read-only status checks; creates or deletes no PVs.
kubectl get storageclasses
kubectl get pv
kubectl get pvc -A
kubectl get volumeattachments
kubectl get csidrivers

# Inspect Pods with mount failures.
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

Per CSI docs, upgrades may be blocked when:

- Nodes are `NotReady`.
- FlexVolume and CSI coexist with incomplete migration.
- ACK-created **default StorageClasses** had `provisioner`/`parameters` modified.
- The driver cannot reach **instance metadata service** due to security hardening.
- RAM permissions or Ready node counts are insufficient for managed controllers.

**Never delete default StorageClasses or FlexVolume in production just from reading a generic FAQ tip.** Audit PV/PVC dependencies and follow approved remediation steps to avoid data or workload impact.

### 10.4. Non-Destructive Real Data Verification

After upgrading, verify at least:

- An existing Pod still mounts its PV and reads files cleanly.
- A **lab** PVC provisions successfully (if allowed), a test Pod writes/reads a sample file, then cleans up under review.
- Zonal ESSD PVs still schedule Pods into the matching zone.
- NAS/OSS mount credentials/RRSA and networking still work.
- Snapshots/backups and reclaim policies remain unchanged.

`csi-plugin Ready` alone does not prove StatefulSet workloads are safe from I/O errors after a rolling upgrade.

## 11. CoreDNS, NodeLocal DNSCache, and metrics-server

### 11.1. CoreDNS Has Cluster-Wide Blast Radius

Almost every Pod calling `orders-api.orders.svc.cluster.local`, `mysql.private.example`, or OSS/RDS endpoints needs DNS. If a CoreDNS rollout breaks, running Pods stay `Running` while requests begin timing out.

For **unmanaged CoreDNS**, ACK docs mandate reading upgrade notes and **backing up the `kube-system/coredns` ConfigMap** before upgrading. For **managed CoreDNS**, availability and tuning follow ACK-managed boundaries; never edit Pod YAML manually.

### 11.2. Post-Upgrade DNS Checks

~~~bash
# Read-only inspection of current CoreDNS config.
kubectl -n kube-system get svc
kubectl -n kube-system get configmap coredns -o yaml

# Inspect CoreDNS Pods (if edition exposes them).
kubectl -n kube-system get pods -o wide

# Inspect DNS settings on an existing authorized test Pod:
kubectl -n orders get pod
~~~

**Never run `kubectl delete pod coredns-...` to "reload DNS"** in production; doing so risks DNS blackouts. Restarts must follow edition-appropriate ACK/Deployment procedures inside a change window.

### 11.3. metrics-server and HPA

`metrics-server` serves the Kubernetes **Metrics API** used by HPA for CPU/memory utilization. A broken `metrics-server` upgrade can leave HPA showing `unknown` and stop scaling replicas.

~~~bash
kubectl top nodes
kubectl top pods -A
kubectl get hpa -A
kubectl get apiservice v1beta1.metrics.k8s.io
~~~

If `kubectl top` fails, do not blindly scale all deployments manually. Check the Metrics API, `metrics-server` edition, RBAC/TLS between apiserver and kubelet, Pod resource requests, and the monitoring stack.

## 12. Ingress: ALB, NGINX, and MSE Differ

### 12.1. Choosing Ingress by Architecture

| Controller | Data path | What to verify |
|---|---|---|
| **ALB Ingress Controller** | Manages **Alibaba Cloud ALB** for Layer 7 | AlbConfig, IngressClass, backend/HTTPS listeners, RAM role, ALB fees |
| **NGINX Ingress Controller** | Controller and NGINX data plane run as cluster Pods behind SLB | ConfigMaps/annotations, path semantics, LB Service, rollouts |
| **MSE Ingress Controller** | Manages cloud-native gateway per MSE product | Edition, gateway rules, certs, account/region, fees |
| **Gateway API** | Kubernetes Gateway API resources/controllers | `GatewayClass`/`Gateway`/`HTTPRoute` CRDs, versions, implementation support |

Do not assume a standard **Ingress resource** behaves identically across **AlbConfig**, **ALB Ingress**, **MSE Ingress**, and **Gateway API HTTPRoute**; each controller has distinct feature matrices, annotations, and CRDs.

### 12.2. NGINX Ingress in 2026: Lifecycle Risk

Per ACK notices and NGINX Ingress upgrade docs updated **02/11/2026**, the **community `ingress-nginx` project ended maintenance after March 2026**, and ACK announced end-of-maintenance for this component. New systems should **evaluate ALB Ingress or MSE Ingress** instead of building long-term dependencies on NGINX without a replacement plan.

For existing NGINX users:

- Check compatibility matrices between **controller version** and **Kubernetes minor**.
- Read version-specific release notes; older versions differ in **path prefix matching, annotations, and webhooks**.
- Per upgrade docs, ACK supports **phased upgrades** for NGINX: **pre-check → verification/canary Pod → release/rolling → confirm**.
- **Rollback may be supported while paused in intermediate phases**, yet **once the upgrade completes, downgrading to the old version is not guaranteed**.
- You may need to delete the **NGINX controller's own HPA** before upgrading per instructions and recreate it afterward; never delete business workload HPAs casually.
- Ensure enough node capacity exists to schedule the controller's **canary Pod**.

**Never equate "rolling back an in-progress NGINX add-on upgrade" with "rolling back the Kubernetes control plane."** They are completely different mechanisms.

### 12.3. ALB Ingress and Cloud Resource Lifecycle

ACK documents install/upgrade/uninstall steps specifically for ALB Ingress Controller. Notably, **uninstalling the controller while `AlbConfig` still exists can leave the ALB instance un-released**, continuing to incur fees. Procedures typically require **deleting `AlbConfig` per instructions before uninstalling the controller**, which destroys network resources and requires a traffic/DNS cutover plan first.

If the controller is incompatible with a target Kubernetes version, never uninstall it just to "pass pre-check"; plan a **controller upgrade** or migrate to another `IngressClass` in staging.

### 12.4. Post-Upgrade Ingress Checks

~~~bash
kubectl get ingressclass
kubectl get ingress -A
kubectl get services -A
kubectl get endpointslices -A

# Read custom resources only if CRD is installed and authorized:
kubectl get albconfigs -A
~~~

Use an external client to test **HTTPS hostnames, SNI/certificates, 2xx/3xx responses, path routing, auth/APIs, and WebSockets if used**, then correlate ALB metrics/logs with controller logs. Never declare routing healthy solely because Deployment Pods are Ready.

## 13. Observability, Logging, Security, and Compatibility

### 13.1. Monitoring Add-Ons Must Be Upgraded Too

`ack-arms-prometheus` integrates with **Managed Service for Prometheus**; `logtail-ds` ships container logs to **SLS**; `ack-onepilot` provides application instrumentation. During cluster upgrades:

- Verify add-on compatibility with target K8s APIs, node runtime, RBAC, and CRDs.
- Confirm **fresh metrics arrive** without unexpected label/cardinality shifts.
- Confirm **HPA retains metrics**.
- Verify SLS ingestion, parsing, log fields, and retention.
- Estimate Prometheus/SLS/ARMS costs if enabling new collectors or expanding scrape targets.

Uninstalling a monitoring add-on during upgrades strips both **metrics and incident evidence**. Never disable all collectors during production upgrades merely to save node resources.

### 13.2. Security Add-Ons and IAM

For instance, `ack-pod-identity-webhook` handles **RRSA/OIDC**, `ack-ram-authenticator` maps **RAM ↔ Kubernetes RBAC**, `gatekeeper` enforces policies, and `aliyun-acr-credential-helper` automates authorized image pulls.

Typical risks:

| Risk | Symptom |
|---|---|
| RAM role missing permissions post-upgrade | Controller calls to Alibaba Cloud OpenAPI return `403` |
| Broken RRSA/OIDC token mapping | Pods fail to fetch temporary credentials, OSS/RDS access breaks |
| Misconfigured registry helper | `ImagePullBackOff` on new nodes |
| Gatekeeper webhook fail-closed | Creating Deployments/Pods/PVCs blocked |
| Expired webhook certificate | Admission/CRD conversions throw x509 errors |
| Tighter NetworkPolicy | Collectors fail to scrape, CSI blocked from metadata service |

**Kubernetes `cluster-admin` does not solve IAM OpenAPI errors**, and vice versa. Separate **Kubernetes RBAC**, **RAM cloud API permissions**, **ServiceAccount identity**, and **network policies**.

### 13.3. Securing Image Sources and Supply Chain

When installing Helm charts/third-party add-ons:

1. Pin **chart versions** and image digests where supported by pipelines.
2. Review changelogs, source repositories, and image signing/vulnerability scans.
3. Never use `latest` tags in production.
4. Restrict `hostPath`, privileged containers, `hostNetwork`, and cluster-wide permissions.
5. Audit CRDs, admission webhooks, and init containers.
6. Use GitOps reviews instead of manual `helm upgrade` on production clusters when GitOps is adopted.

ACK Console and GitOps **should not manage the exact same resource set simultaneously** without clear ownership: competing reconcilers will continuously overwrite one another.

## 14. Planning Cluster and Add-On Upgrades

### 14.1. Why Not "Upgrade Kubernetes First, Worry About Add-Ons Later"?

ACK upgrades certain core control plane components (`kube-apiserver`, `scheduler`, `controller-manager`) alongside the control plane. However, **most other add-ons do not upgrade automatically with the Kubernetes cluster**. Per guidance updated 30/10/2026, if pre-checks flag an outdated component version, open **Add-ons** and upgrade eligible components beforehand; after the cluster upgrade, re-verify add-ons needing post-upgrade updates.

**Kubernetes control plane upgrades cannot be rolled back** per ACK documentation. Therefore, minor upgrades require staging tests, backups, compatibility verification, and traffic-migration plans—never rely on a cluster downgrade command if production breaks.

### 14.2. Standard Change Workflow

~~~mermaid
flowchart TD
  A["Inventory cluster/add-ons and versions"] --> B["Read release notes + compatibility matrix"]
  B --> C{"Pre-check and staging PASS?"}
  C -->|"No"| FIX["Fix APIs/CRDs/permissions, re-run checks"]
  FIX --> C
  C -->|"Yes"| D["Back up manifests/critical data + change approval"]
  D --> E["Upgrade add-ons with prerequisites"]
  E --> F["Verify DNS/CNI/CSI/Ingress/metrics"]
  F --> G{"Health / SLOs met?"}
  G -->|"No"| R["Halt rollout, roll back add-on if supported; recover per runbook"]
  G -->|"Yes"| H["Cluster control plane upgrade (if scheduled)"]
  H --> I["Node pool upgrades by batch/PDB"]
  I --> J["Regression tests + cost/audit"]
~~~

This is a **recommended pattern**, not implying every add-on always upgrades before the control plane. Individual add-on changelogs may require **upgrading Kubernetes first**, or support both versions during a transition window. Build a **component-specific dependency plan** rather than upgrading everything blindly at once.

### 14.3. Change Gates and Stop Conditions

| Stage | Required evidence | Stop condition |
|---|---|---|
| Inventory | Complete versions, owners, targets, and risk classes | Unclear component ownership |
| Pre-check | Cluster/component checks PASS or approved exceptions | Abnormal affecting data/networking |
| Staging | Workload/PV/Ingress tests and backups verified | Business tests fail |
| Canary | New replicas Ready, sample traffic clean | Rising 5xx/DNS timeouts/PV errors |
| Production rollout | Metrics/logs intact and node/PDB headroom safe | Pods fail to schedule, SLOs degrade |
| Post-check | Pods Healthy, PVCs Bound, Ingress OK, HPA receiving metrics | Data plane fails to recover |
| Handover | Change ticket, updated version inventory, cost impact | No post-deployment owner |

**Technical upgrade order** and **execution order inside a change window** must respect dependencies. If target `csi-provisioner` cannot run on the current control plane, do not force-upgrade it; plan an intermediate step or consult Support.

## 15. Rollback Options and Limitations

### 15.1. Distinguishing Four Cases

| Change type | Rollback possible? | Recommended approach |
|---|---|---|
| **Self-managed Helm chart** | `helm rollback` possible if chart/CRD/schema allow | Restore values/chart version; verify CRD/data migrations |
| **ACK-managed add-on** | Depends on product, phase, and Console; downgrades may be unsupported | Pause mid-phase, use Console rollback if offered, or contact Support |
| **NGINX Ingress staged upgrade** | Rollback supported during verification/release pause per 2026 guide | Watch canary metrics; Confirm only after testing |
| **Kubernetes control plane/node runtime upgrade** | **Version rollback unsupported via ACK** | Test staging first, shift traffic/DR or build a new cluster if needed |

**`helm rollback` is not a universal undo.** Helm restores release manifests, yet cannot guarantee reversing **CRD conversions**, database schemas, PV data, or external cloud resources. For operators especially, check compatibility of both CRDs and persisted objects before rolling back.

### 15.2. Fallback Plan When Control Plane Cannot Roll Back

- Maintain a **staging cluster** mirroring production topology with synthetic data.
- Resolve **API deprecations, upgrade prerequisites**, and runbooks upfront.
- Keep **backups of application manifests/GitOps state, persistent data, and secret recovery** per policy.
- Prepare a **new compatible Kubernetes cluster** option with DNS/ALB/Ingress traffic shift and data restore.
- Validate **RTO/RPO** before cutover; never treat node snapshots as full cluster-state backups.
- Record owners, Alibaba Cloud Support contacts, and the decision cutoff for migration rollback.

**Creating a new cluster does not instantaneously move zonal PVs, Service IPs, LB rules, or credentials.** Rehearse DR before incidents strike.

## 16. Post-Upgrade Impact and SLO Testing

Do not stop at checking add-on status. Every layer needs a test proving **business services still work**:

| Layer | Recommended test | Metric/SLO |
|---|---|---|
| **Control plane** | Read-only `kubectl get`, watch/CRD APIs | API errors, scheduler latency |
| **CNI** | Pod-to-Service, cross-node/zone connectivity | Packet loss, Pod IP allocation errors |
| **DNS** | Resolve `*.svc.cluster.local` and external hostnames | DNS query latency/failures |
| **CSI** | Mount existing PVs; provision and read/write lab PVC if allowed | VolumeAttach failures, mount errors |
| **Ingress** | HTTPS/SNI, path routing, auth, WebSockets | ALB 5xx, p95 latency, connection errors |
| **HPA/metrics** | `kubectl top`, HPA target metrics | Unknown metrics, missing scrapes |
| **Logging** | New SLS logs with namespace/pod labels | Ingestion lag, dropped logs |
| **RAM/RRSA** | Workload calls OSS/registry via assigned role | 403/STS errors |
| **Stateful app** | DB transaction/readiness and restore check | Data integrity, replica health |

For production, observe **before and after each phase** over a wide enough window. Even when release notes state "zero workload impact," that reflects provider tests under standard conditions; clusters with custom CNIs, Ingress, or NetworkPolicies still require independent verification.

### Alerts to Enable

- CoreDNS error rate spike / service DNS timeouts.
- Terway Pod IP allocation failures or Pod sandbox creation errors.
- `csi-plugin` mount errors and rising Pending PVCs.
- Ingress HTTP `5xx` and drop in ALB healthy backend count.
- HPA Metrics API unavailable.
- Prometheus/SLS agents losing targets or halting log/metric ingestion.
- Unexpected external cloud resource creation after add-on installs.
- NotReady nodes, Pod evictions/PDB `disruptionsAllowed = 0`, and quota exhaustion.

## 17. Cost and Change Governance

Many add-ons charge no standalone install fee, yet **provision billable Alibaba Cloud services**:

| Add-on/feature | Cloud resources that may incur cost |
|---|---|
| ALB Ingress Controller | ALB instances/LCU, traffic, HTTPS certificates per service |
| NGINX Ingress Controller | Node CPU/RAM, CLB/public bandwidth, SLS |
| csi-plugin/csi-provisioner | ESSD/NAS/OSS volumes, snapshots, backups |
| ack-arms-prometheus | Managed Prometheus metrics/retention, ARMS |
| logtail-ds | SLS ingestion, storage, indexing, queries/retention |
| RRSA/security agents | KMS, image registry, security services per config |
| ACK virtual node/elasticity | ECI/ACS compute resources |
| Monitoring/diagnostics | CloudMonitor/SLS/telemetry and data storage |

When uninstalling, **track down external cloud resources** created by add-ons, such as ALBs/CLBs and disks. Never delete production resources just to "stop billing" without confirming no active application depends on them.

### Audit Evidence: ActionTrail and Kubernetes API Audit

To verify **who initiated a component upgrade, changed a node pool, or edited cluster settings**, check **ActionTrail** for **ACK OpenAPI/Console** events logged by the service—for example `CancelComponentUpgrade` and `CancelClusterUpgrade`. To inspect **who edited a Deployment, CRD, ConfigMap, or RBAC via the Kubernetes API**, enable ACK **Cluster Auditing** and query audit events in **SLS** per docs. These two audit streams **do not replace each other**: Kubernetes API changes do not automatically generate ActionTrail management events.

Before production upgrades, record **change ticket, actor/RAM role, ClusterId, component/installed/target versions, UTC timestamp, request/task ID, pre-check results, and audit log source**. Confirm auditing is enabled with sufficient retention; cluster auditing can incur SLS fees. Never attach Secrets, kubeconfigs, or tokens to tickets or screenshots. Post-rollout, correlate audit trails with SLOs and rollout history for full traceability.

### Responsibility Matrix

| Role | Responsibility |
|---|---|
| **Platform owner** | Cluster upgrades, compatibility matrix, pre-checks, control-plane/node runbooks |
| **Network owner** | CNI, Ingress, ALB/CLB, VPC/ENI/NetworkPolicies |
| **Storage owner** | CSI, PV/PVC, backups, and stateful data |
| **Security owner** | RAM/RBAC, webhooks/policies, image scanning, and auditing |
| **Observability owner** | Metrics/SLS, dashboards/alerts, and retention |
| **Application owner** | Business regression tests, API clients, PDBs, RTO/RPO |
| **Finance/FinOps** | Resource creation tracking and budget control |

**Installing an add-on creates ongoing operational duties:** owner, lifecycle, CVE updates, logs, resource limits, monitoring, support path, and cleanup plan. Never install add-ons "because they're in the Console" without a clear use case.

## 18. Capstone Lab: Compatibility Audit Before an ACK Upgrade

**Scenario:** cluster `ack-orders-prod` runs Kubernetes `1.35.x` with Terway, CoreDNS, CSI, ALB Ingress Controller, `logtail-ds`, and `ack-arms-prometheus`. The team plans to upgrade to `1.36.x` next quarter. The lab goal is producing a **pre-upgrade audit report** and safe change plan—without creating or upgrading any live cluster.

**Lab rules:** use **read-only** permissions if an authorized cluster exists; otherwise use simulated version lists and check reports. **Never run `kubectl apply/delete`, `helm upgrade`, `helm rollback`, `aliyun cs UpgradeCluster`, or click Upgrade on a production Console.**

### Part A — Gather Inventory

From Console and `kubectl`, populate:

| Resource | Installed version | Managed mode | Target/changelog | Owner |
|---|---|---|---|---|
| Cluster control plane | ... | ACK-managed | 1.36.x (verify in Console) | Platform |
| Node pool kubelet | ... | Node pool | Within supported skew | Platform |
| containerd/OS | ... | Node image | Per node compatibility | Platform |
| Terway | ... | ACK Add-ons | Changelog and target K8s | Network |
| CoreDNS | ... | Managed/Unmanaged | Changelog/CoreDNS matrix | Platform |
| storage-operator | ... | ACK Add-ons | Per CSI dependency | Storage |
| csi-plugin | ... | ACK Add-ons | Per CSI dependency | Storage |
| csi-provisioner | ... | Managed/Unmanaged | Per CSI dependency | Storage |
| ALB Ingress Controller | ... | ACK Add-ons | Release notes | Network |
| logtail-ds | ... | ACK Add-ons | SLS/cluster version | Observability |
| ack-arms-prometheus | ... | ACK Add-ons | Target monitoring version | Observability |

If `csi-provisioner` does not appear in Pod listings, check managed mode before marking it absent.

### Part B — Run the Read-Only Command Suite

~~~bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get apiservices
kubectl get crds
kubectl get storageclasses
kubectl get pv
kubectl get pvc -A
kubectl get ingressclass
kubectl get ingress -A
kubectl get hpa -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

Record **UTC timestamp**, cluster ID/account/region, Kubernetes version, NotReady nodes, Pending PVs/PVCs, and active Ingress routes. Capture only shareable technical metadata; never leak Secrets, tokens, kubeconfigs, or sensitive internal addresses.

### Part C — Analyze Simulated Pre-Check Report

~~~text
Cluster: ack-orders-prod
Current Kubernetes: 1.35.x
Proposed: 1.36.x
Run mode: PLANNING ONLY

WARN: CRD operator still uses an API removed in target.
  Action: contact owner, test upgrading chart/operator in staging.

ABNORMAL: csi-plugin check reports NotReady node.
  Action: fix node/CSI, ensure no PV errors before proceeding.

WARN: Ingress Controller is outdated with annotation behavior changes.
  Action: read changelog, test HTTP paths & HTTPS certificates.

NORMAL: CoreDNS healthy.
  Action: still test service/external DNS resolution post-upgrade.
~~~

Explain why **production upgrades must stop** while blocking CSI/Node errors exist, and why a Normal CoreDNS check does not rule out application failures.

### Part D — Build a Dependency Graph

Populate relationships:

~~~mermaid
flowchart TD
  X["ACK K8s target version"] --> T["Terway/Flannel compatibility"]
  X --> D["CoreDNS/metrics-server compatibility"]
  X --> C["CSI compatibility"]
  X --> I["Ingress compatibility"]
  C --> S["storage-operator + csi components"]
  I --> H["ALB/CLB routing test"]
  D --> N["DNS/HPA smoke tests"]
  S --> P["PV/PVC mount test"]
  T --> Z["Pod networking smoke test"]
~~~

Only propose an upgrade sequence after obtaining **version compatibility confirmation** for each branch. For CSI, explicitly note **the discrepancy between the two official doc pages** and how to verify via Console/Support.

### Part E — Test Plan and Exit Criteria

| Test | Before | After each phase | Exit criteria |
|---|---|---|---|
| Node Ready | ... | ... | All in-scope nodes Ready |
| Pod DNS | ... | ... | Service and external resolution succeed |
| CNI connectivity | ... | ... | Pod IPs and network policies intact |
| PVC mount | ... | ... | Stateful workloads have zero I/O errors |
| HTTPS API | ... | ... | p95/5xx within SLO |
| HPA metrics | ... | ... | Metrics API returns fresh data |
| SLS logs | ... | ... | No ingestion gap |
| Controller events | ... | ... | Zero new critical warnings |
| Cloud resource bill | ... | ... | Zero orphaned ALBs/disks lacking owners |

### Part F — Sample Change Record

~~~text
Service: CLOUD_PROVIDERS_ALIBABA
Topic: Add-on management and cluster version compatibility
Cluster ID / Account / Region / Type:
Current & target Kubernetes versions:
Node pool / container runtime:
Addon inventory and component owners:
Compatibility sources and dates:
Deprecated API scan:
Pre-check state and blocked items:
Dependency plan (including CSI order confirmation):
Staging/canary evidence:
Expected disruption and maintenance window:
RTO/RPO + application/volume backups:
Rollback possible for each addon?:
Control-plane fallback (not a version downgrade):
DNS/CNI/CSI/Ingress/HPA post-check:
Alert & cost review:
Approvers and audit change ticket:
~~~

**Passing criteria:** learners do not need to run a live upgrade, yet must deliver **inventory, compatibility matrix, release-note evidence, pre-check analysis, dependency graph, post-upgrade tests, and recovery plans**. Never declare an upgrade "safe" merely because an Upgrade button is clickable.

## 19. Incident Scenarios and Investigation Paths

| Symptom | Suspected issue | Safe check |
|---|---|---|
| Add-on upgrade rejected | Pre-check, component version, RAM/cluster type | Console check report and changelog |
| New `Pending`/`ContainerCreating` Pods post-K8s upgrade | CNI IP/quota, CSI mount, scheduler, node taint | Events, node Ready, daemonsets, PVCs |
| Service DNS lookup fails | CoreDNS, NodeLocal DNSCache, network policies | CoreDNS health, Service endpoints, client DNS test |
| New PVCs stuck Pending | `csi-provisioner` error, edited default StorageClass, disk quota | PVC events, StorageClass, Console CSI |
| Existing PVs fail to mount | `csi-plugin` node issue, node metadata access | Node conditions, VolumeAttachments, CSI logs |
| HTTPS returns 502 after Ingress upgrade | AlbConfig/controller, backend health, forwarding rules | ALB metrics, ingress events, pod readiness |
| HPA Unknown | `metrics-server`/Prometheus or Metrics API | `kubectl top`, `kubectl get apiservice` |
| `ImagePullBackOff` only on new nodes | ACR helper, RRSA/RAM, registry networking | Pod events, imagePullSecret/role policies |
| Admission timeout | Failing Validating/Mutating webhook service | APIService/webhook config, logs, certs |
| CRD request `no matches for kind` | CRD uninstalled or API version removed | `kubectl get crds`, manifests/changelogs |
| Terway DaemonSet not Ready | Kernel/OS/ENI quota/instance metadata | Terway logs, node image, IP pool |
| Data plane fine yet bill spikes | Extra ALBs/CLBs/Prometheus/SLS spawned | Billing resources by owner/tags |

**Priority order during outage:** protect data and halt further changes → bound blast radius → track client-facing errors → inspect networking/DNS/storage/ingress → remediate via product runbooks. Never uninstall CNI/CSI to "reset" without a tested recovery path.

## 20. Misconceptions to Avoid

| Misconception | Accurate reality |
|---|---|
| "Upgrading Kubernetes upgrades all add-ons." | ACK upgrades certain core components; most add-ons have separate lifecycles. |
| "The latest add-on always works on any minor." | Check supported Kubernetes range, node OS/runtime, and cloud dependencies. |
| "`kubectl get deploy` missing `csi-provisioner` means it was deleted." | Managed CSI provisioner may have no Pod in `kube-system`. |
| "Both add-on and control-plane upgrades have a rollback button." | Control-plane upgrades cannot roll back; add-on rollback varies by product/phase. |
| "`helm rollback` restores CRDs and cloud resources too." | Schema/data/external resource reversals are not guaranteed. |
| "CNI is just a network chart you can uninstall/reinstall." | Networking/IPAM ties deeply into VPC and running workloads. |
| "CSI upgrades affect only new Pods." | Can impact mounts/detaches/snapshots for running stateful workloads. |
| "Passing pre-check means all app APIs will work." | Pre-check does not test custom app logic or webhooks. |
| "Ready Pods guarantee HTTP/DNS/PVC work." | Real data plane and business SLO tests are still needed. |
| "HPA broke so raise CPU requests." | Metrics API may be broken due to `metrics-server`/add-ons. |
| "Swapping a managed DaemonSet image is standard upgrading." | Use ACK Add-ons and supported workflows. |
| "Uninstalling ALB controller deletes all unused ALBs." | Existing `AlbConfig` can leave billable ALBs behind; verify lifecycle. |
| "All ACK add-ons behave identically on Serverless/Edge/Lingjun." | Behavior varies by cluster type, runtime, edition, and region. |
| "Running newer K8s nodes means no deprecated APIs remain." | Operators/charts/apps may still call removed APIs. |
| "A CSI upgrade order remembered from one doc is always right." | Verify target changelog/Console; 2026 docs show discrepancies. |

## 21. Self-Assessment Questions

1. Distinguish **system component**, **ACK add-on**, **managed component**, and self-managed Helm release.
2. Why should Terway, CSI, and Ingress be checked before upgrading a Kubernetes control plane from 1.35 → 1.36?
3. Why isn't checking Node versions alone enough to confirm cluster API compatibility?
4. How many minors behind the control plane can kubelet lag under ACK-supported rules, and why must exact release notes still be read?
5. Why did Kubernetes 1.24+ alter container runtime requirements on ACK nodes?
6. A Pod with a PVC stays Running yet new PVCs stick Pending after a CSI upgrade. Which component should you check?
7. Why might `csi-provisioner` be absent from `kube-system` while still actively provisioning volumes?
8. Two CSI doc pages list different upgrade orders: what should a production operator do?
9. Why must Pod networking tests cover both **cross-node/zone** paths and **network policies**?
10. If CoreDNS becomes unhealthy, which workloads suffer even while Pods remain `Running`?
11. HPA stops scaling despite high real CPU. Which component might be failing, and which read-only commands check it?
12. What lifecycle risks apply to NGINX Ingress Controller after 03/2026? When should ALB/MSE Ingress be evaluated?
13. Why does an NGINX upgrade support rollback during one phase while a Kubernetes minor upgrade does not?
14. Why can uninstalling ALB Ingress Controller while `AlbConfig` still exists generate ongoing costs?
15. A CRD conversion webhook loses its TLS certificate post-upgrade: how does this affect listing/updating custom resources?
16. Why doesn't a passing pre-check prove post-upgrade p95 latency/API SLOs will hold?
17. When rolling back a self-managed chart, why inspect persisted data and CRD schemas?
18. When a node pool upgrade replaces system disks, why does `HostPath` pointing to the system disk risk data loss?
19. Post-upgrade, all Pods are Healthy yet SLS stops receiving logs; what should you inspect?
20. Name at least 5 fields required in a **compatibility matrix** before change review.

## 22. Official Alibaba Cloud Documentation

This list prioritizes sources updated in **2026**. Before touching production, read the **latest version for your exact product/cluster type** and cross-check the Console; source links are documentation, **not executable steps**.

1. [ACK — Manage ACK cluster components](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/component-overview): system/add-on classification, Console install/upgrade/configure, and CNI/CSI/DNS/Ingress/observability catalogs.
2. [ACK — Kubernetes versions supported](https://www.alibabacloud.com/help/en/ack/product-overview/release-notes-for-kubernetes-versions): version lifecycle, end-of-support dates, and supported lists.
3. [ACK — Kubernetes version overview and policy](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/support-for-kubernetes-versions/): version naming, minors/skew, and upgrade paths.
4. [ACK — Upgrade clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/): control plane/node upgrades, pre-checks, non-rollbackability, add-on dependencies.
5. [ACK — Cluster check items and remediation](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-check-items-and-suggestions-on-how-to-fix-cluster-issues): component, node, API, storage checks and common fixes.
6. [ACK — Use cluster check](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-cluster-check/): running checks and reading reports.
7. [ACK — Release notes for Kubernetes 1.36](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-1-36): core components, CNI/CSI minimums, and API changes.
8. [ACK — Terway release notes](https://www.alibabacloud.com/help/en/ack/product-overview/terway): CNI compatibility, changelogs, and impact.
9. [ACK — Manage csi-plugin and csi-provisioner](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/install-and-upgrade-the-csi-plug-in): managed/unmanaged CSI, pre-checks, upgrade order, FlexVolume, and StorageClasses.
10. [ACK — CoreDNS release notes](https://www.alibabacloud.com/help/en/ack/product-overview/coredns): managed/unmanaged CoreDNS, versions, and ConfigMap backups.
11. [ACK — Upgrade NGINX Ingress Controller](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/update-the-nginx-ingress-controller): phased/canary verification, in-progress rollback, compatibility.
12. [ACK — NGINX Ingress controller release notes](https://www.alibabacloud.com/help/en/ack/product-overview/nginx-ingress-controller): support matrix and end-of-maintenance notices.
13. [ACK — ALB Ingress Controller release notes](https://www.alibabacloud.com/help/en/ack/product-overview/alb-ingress-controller): controller updates and Gateway API changes.
14. [ACK — Manage ALB Ingress Controller](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/manage-the-alb-ingress-controller-1): install/upgrade/uninstall and AlbConfig lifecycle.
15. [ACK — Prometheus monitoring](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-managed-service-for-prometheus-to-monitor-an-ack-cluster): managing `ack-arms-prometheus` versions and checking agents.
16. [ACK — Component checks on serverless clusters](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/cluster-check-items-and-repair-scheme-1): illustrating cluster-type-specific dependency conditions.
17. [ACK — Manually upgrade an ACK cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/update-the-kubernetes-version-of-an-ack-cluster): prerequisites and control plane/node upgrade steps.
18. [ActionTrail — Auditable events of ACK](https://www.alibabacloud.com/help/en/actiontrail/product-overview/auditable-events-of-container-service-for-kubernetes): ACK OpenAPI/Console events for auditing cluster and component changes.
19. [ACK — Cluster auditing](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/work-with-cluster-auditing): Kubernetes API server auditing, SLS, actor/resource queries, and log storage costs.

**Conclusion:** ACK add-on governance is about managing **version dependencies** and **data/network risk**, not installing extensions casually. A solid plan establishes **what runs in the cluster, which add-ons are ACK-managed, what the target version supports, what pre-checks flag, how components depend on each other, whether rollback is genuinely feasible, and which tests prove applications stay healthy**. Only with verified compatibility evidence and risk controls in place should upgrades proceed within an approved change window.
