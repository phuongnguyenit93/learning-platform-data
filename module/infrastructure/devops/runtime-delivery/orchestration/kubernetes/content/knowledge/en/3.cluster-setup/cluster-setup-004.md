# Overview of Creating a Cluster with kubeadm and Accompanying Operational Responsibilities

## Learning Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners study Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, while practicing deploying, updating, monitoring, and troubleshooting workloads using **desired state** and safe operational principles. In the **Cluster Setup** chapter, this lesson answers two closely connected questions:

1. **How does `kubeadm` help create a Kubernetes cluster?**
2. **After initialization succeeds, who must maintain the cluster and what must they maintain?**

After this lesson, you will be able to:

- Distinguish the scope of `kubeadm` from preparing servers, container runtime, networking, storage, and operational services.
- Explain the sequence of initializing the control plane, joining worker nodes, installing a Container Network Interface (CNI), and verifying workload execution capability.
- Identify design decisions before cluster creation: topology, API endpoint, Pod/Service CIDRs, etcd, security, and high availability.
- Execute an initial verification checklist and diagnose several common bootstrap errors.
- List long-term responsibilities for version updates, certificates, backups, monitoring, access permissions, incident recovery, and infrastructure capacity.

> **Practice scope:** Examples use Linux machines in a lab environment with appropriate administrative privileges. Initialization, system configuration changes, or node join commands must be run **only on machines designated for the lab**. How the runtime, kubelet, network tools, and CNI are installed depends on the Linux distribution, Kubernetes version, and cluster design.

## 1. What Does kubeadm Do and What Does It Not Do?

`kubeadm` is Kubernetes' **bootstrap** tool. It prepares configuration and initializes essential components so a Kubernetes cluster can operate in a relatively standardized way. Two representative operations are:

- `kubeadm init`: initializes the **first control plane** of a cluster.
- `kubeadm join`: brings a prepared machine into the cluster as a **worker** or, when appropriately configured, an **additional control-plane** node.

`kubeadm` works alongside `kubelet` and the container runtime via CRI to deploy control components; it does not automatically turn a bare machine into a complete production platform.

| Task Needed | How Far Does kubeadm Help? | Remaining Responsibilities |
| --- | --- | --- |
| Creating the control plane | Generates configs, certificates, and manifests for core components; initializes the cluster | Provisioning machines, DNS/API endpoint, OS environment, and resources |
| Adding nodes | Assists authentication/bootstrap and node join configuration | Installing kubelet/runtime, network connectivity, node lifecycle management |
| Running containers | Configures kubelet to coordinate with the runtime | Installing and maintaining containerd/CRI-O or a CRI-compatible runtime |
| Pod-to-Pod networking | Prepares necessary cluster configuration | **Choosing, installing, configuring, and upgrading CNI**; routing, IPAM, and NetworkPolicy depending on plugin |
| Internal services | Typically deploys CoreDNS and kube-proxy in standard bootstrap | Designing DNS/Service networking, LoadBalancer, Ingress/Gateway, and traffic observability |
| Application storage | Provides APIs and volume coordination | Installing CSI drivers, StorageClasses, and data backup/restore policies |
| High availability | Supports adding control planes and chosen etcd topology | Stable load balancer/API endpoint, node count/quorum, failure domain management |
| Long-term operations | Provides commands to assist upgrades and certificate checks/renewals | Monitoring, patching, backups, recovery, access control, scaling, and incident response |

**Remember:** "`kubeadm init` returned success" only means an important part of **bootstrapping** is done. It **does not prove** the cluster is ready to run applications with the resilience, security, storage, and upgradability required by your organization.

### 1.1. Participating Components

- **API server:** gateway to the Kubernetes API, receiving and authenticating requests.
- **etcd:** cluster state store; losing etcd data can mean losing control-plane state.
- **Controller manager:** runs control loops to bring actual state closer to desired state.
- **Scheduler:** selects nodes for Pods needing scheduling.
- **kubelet:** node agent, monitors assigned Pods and coordinates running containers.
- **Container runtime (CRI):** runs containers through the interface used by kubelet.
- **CNI plugin:** sets up Pod networking according to the cluster's chosen network model.
- **CoreDNS and kube-proxy or equivalent alternatives:** serve DNS and forward Service traffic; exact implementation depends on the network stack.

In common kubeadm setups, primary control-plane components run as **static Pods** managed by kubelet on the control-plane node with manifests in `/etc/kubernetes/manifests`; etcd can use **stacked/local** or **external** topology. Using the Kubernetes API to declare application Deployments operates at a different layer from these static Pods.

```mermaid
flowchart TD
    A["Prepare Linux machines, CRI, kubelet, networking"] --> B["kubeadm init on the first control plane"]
    B --> C["Kubelet starts control-plane static Pods"]
    C --> D["API server and etcd running"]
    D --> E["Install CNI matching Pod CIDR/topology"]
    E --> F["kubeadm join: workers / additional control planes"]
    F --> G["Verify nodes, DNS, Services, Pod networking"]
    G --> H["Deploy test workload"]
    H --> I["Operations: backup, security, monitoring, upgrades"]
```

In some plans, `join` is run before or alongside installing the CNI. The diagram shows **the necessary conditions to use the cluster**, not a single mandatory order for all topologies.

## 2. Architectural Decisions **Before** Running kubeadm

Choosing topology and network ranges prior to bootstrapping helps avoid rebuilding the cluster or migrating data once workloads are running.

### 2.1. Single Control Plane or High Availability (HA)?

| Option | Suitable For | Considerations |
| --- | --- | --- |
| **Single control plane** with local etcd | Labs, testing, environments tolerating control-plane downtime | Control-plane machine failure can make the Kubernetes API unavailable; running workloads may continue for a while, but control capability is lost |
| **Multiple control planes, stacked etcd** | Clusters wanting HA with fewer infrastructure tiers | Each control-plane node typically also runs etcd; requires enough members to maintain **quorum** |
| **Multiple control planes, external etcd** | Requirements to operate etcd independently | Requires operating a separate etcd cluster, backup/quorum, and additional infrastructure |

With etcd using a consensus algorithm, **quorum is a majority of voting members**. With 3 members, 2 must remain operational to keep quorum; with 5 members, 3 are needed. Having multiple machines placed in the same failure domain can still cause simultaneous loss of multiple members.

In an HA topology, prepare a **stable control-plane endpoint**, usually DNS pointing to a load balancer with proper health checks, e.g., `api.k8s.internal.example:6443`. The chosen API endpoint must be properly reflected in certificate SAN design, node connectivity, and traffic failover mechanisms when a control plane fails. `kubeadm` does not provision an external load balancer itself.

### 2.2. Network and Addressing Plan

Distinguish three address categories:

- **Node network:** physical/virtual machine addresses for nodes to communicate with each other and the API server.
- **Pod network (Pod CIDR):** addresses assigned to Pods by CNI; requires Pod-to-Pod connectivity according to the cluster network model.
- **Service network (Service CIDR):** virtual ClusterIP addresses for Kubernetes Services.

Ranges must be selected so they **do not conflict** with one another or with corporate/VPC/VPN networks that Pods need to reach. Some CNIs require Pod CIDR to be declared at `kubeadm init`, while others use their own allocation mechanisms: read the requirements of the **chosen CNI** before locking down CIDRs.

Illustrative example (not mandatory universal values):

| Network Type | Illustrative Range | Rule |
| --- | --- | --- |
| Node network | `192.168.50.0/24` | IPs routable between nodes and the API endpoint |
| Pod CIDR | `10.244.0.0/16` | Use only when compatible with the CNI configuration |
| Service CIDR | `10.96.0.0/12` | Must not overlap with Pod or external networks |

Beyond IPs/CIDRs, verify DNS, time sync, protocols/ports between nodes, registry reachability, proxies/firewalls, MTU, and handling of multiple NICs or NAT. Exact ports depend on both node role and the network plugin.

### 2.3. Security and Resilience Design

Before initializing, determine:

1. Who holds API administrative access and where will `admin.conf` be stored?
2. How will certificates, CA keys, bootstrap tokens, and sensitive data be stored, rotated, and protected?
3. Where do etcd backups run, are they encrypted, who is authorized to restore, and what are the RPO/RTO targets?
4. Does the CNI enforce NetworkPolicy, and what network segmentation policies are needed?
5. Which dynamic storage mechanism is used (CSI/StorageClass), and what separate recovery policy applies to data volumes?
6. Does the cluster require HA, zone distribution, or disruption limits during upgrades?

## 3. Pre-Bootstrap Server Checklist

These condition groups should be confirmed **on every node**.

| Category | What to Confirm | Symptoms If Wrong |
| --- | --- | --- |
| OS and resources | Supported Linux; sufficient CPU/RAM/disk for node role | Preflight reports insufficient resources, components OOM, or disk fills up |
| Node identity | Unique hostname, IP on right interface, valid DNS/routes | Node fails to join or kubelet advertises wrong address |
| Container runtime | CRI runtime running; socket properly configured | kubeadm cannot connect to runtime, Pods cannot create sandboxes |
| kubelet configuration | Compatible kubelet installed and cgroup driver matches runtime | kubelet fails or node stays `NotReady` |
| Kubernetes packages | kubeadm/kubelet/kubectl versions satisfy version skew policy | Preflight errors or incompatible behavior during upgrades |
| Kernel and networking | Modules/sysctls required by CNI, firewall/ports, forwarding, MTU | Pod networking or Service networking does not work |
| Swap | Swap configuration must be compatible with kubelet version and configuration; labs often disable swap unless explicitly configured to support it | Preflight/kubelet errors or unexpected resource behavior |
| Time sync | NTP or time synchronization service active | TLS/certificate validation, logs, and troubleshooting become difficult |
| Change management | Admin rights, rollback plan, console access | Loss of access when modifying network or node configuration |

### Basic Inspection Commands on Linux

```bash
hostnamectl
ip -brief address
ip route
timedatectl
swapon --show
systemctl status containerd --no-pager
systemctl status kubelet --no-pager
```

The example uses `containerd` as the runtime; if the cluster uses CRI-O, substitute the corresponding service. `kubelet` may not be in a fully active running state **before** `kubeadm init/join` generates bootstrap configs. What matters is checking that the runtime and kubelet are installed, configured properly, and free of unrecoverable environment errors.

**Cgroup driver:** in environments using `systemd`, choosing `systemd` for both kubelet and the runtime is usually appropriate; a cgroup driver mismatch can make kubelet/container runtime unstable. Use documentation for your exact version to confirm current defaults and configuration keys rather than copying a config file from an older release.

**Version compatibility:** install from official/appropriate package sources for the target Kubernetes version; read the **version skew policy** and release notes when picking versions. Never arbitrarily upgrade worker kubelets ahead of the control plane.

## 4. Flow for Initializing a Lab Cluster with kubeadm

This section illustrates the **deployment flow**, not replacing OS/version-specific package and CNI installation guides. Assume one control-plane node and one or more Linux workers prepared with all prerequisites.

### Step 1 — Initialize the First Control Plane

On the **control-plane node**, select a reachable node IP and a Pod CIDR matching the CNI design. Replace `REPLACE_...` strings with real values before running:

```bash
API_IP="REPLACE_WITH_CONTROL_PLANE_NODE_IP"
POD_CIDR="REPLACE_WITH_CNI_COMPATIBLE_POD_CIDR"

sudo kubeadm init \
  --apiserver-advertise-address="$API_IP" \
  --pod-network-cidr="$POD_CIDR"
```

If designing for **HA or planned HA**, plan `--control-plane-endpoint` using stable DNS/load balancer and appropriate configuration instead of the minimal lab command. For clusters needing reproducibility/change control, store kubeadm settings in a **configuration file with the API version matching your kubeadm version** and run `kubeadm init --config <file>`. Never guess endpoints, CIDRs, or certificate SANs randomly on a running cluster.

During standard `init`, kubeadm:

1. Checks prerequisites (preflight).
2. Generates or uses necessary certificates/keys and kubeconfigs for control components.
3. Writes static Pod manifests for the API server, controller manager, scheduler, and local etcd if using that topology.
4. Lets kubelet launch the control-plane components via the container runtime.
5. Runs bootstrap steps and core addons matching configuration, typically CoreDNS and kube-proxy.
6. Outputs instructions for configuring `kubectl` access and the `kubeadm join` command for other nodes.

**Do not publicly share sensitive output** from the bootstrap step. The join command can contain tokens; adding control planes can use a temporary certificate distribution key. These values are credentials that must be protected and time-limited.

### Step 2 — Configure Cluster Access

On the control-plane node, `/etc/kubernetes/admin.conf` normally holds a highly privileged kubeconfig. When operating directly on a **trusted lab machine**, you can configure it for the current account:

```bash
mkdir -p "$HOME/.kube"
sudo cp -i /etc/kubernetes/admin.conf "$HOME/.kube/config"
sudo chown "$(id -u):$(id -g)" "$HOME/.kube/config"
chmod 600 "$HOME/.kube/config"

kubectl cluster-info
kubectl get nodes -o wide
```

`cp -i` prompts for confirmation if `config` already exists, preventing accidental overwrite of a personal kubeconfig. **Do not use `admin.conf` as an everyday kubeconfig for all developers, CI/CD, or untrusted machines.** After bootstrapping, issue individual identities and least-privilege RBAC permissions per team/function; protect and revoke access credentials when needed.

### Step 3 — Install the Chosen CNI

`kubeadm` does not install a CNI by itself. After bootstrapping, install a CNI **compatible with the cluster version, Pod CIDR, OS, and NetworkPolicy/topology requirements**. Installation may use YAML manifests, Helm charts, or the plugin's official operator; follow the guide for the exact CNI version being deployed.

Before the CNI is active, nodes may report `NotReady` with indicators such as `NetworkPluginNotReady` or `cni plugin not initialized`. CoreDNS may also remain `Pending` or not function normally. This is a normal state during an incomplete bootstrap, not proof that the API server or scheduler is broken.

Once the CNI is ready, observe:

```bash
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
```

**Verify NetworkPolicy separately:** Kubernetes accepting a `NetworkPolicy` object does not prove policies are enforced. Test the CNI's enforcement capability and test connections against policies in a lab environment.

### Step 4 — Join Worker Nodes to the Cluster

On the control-plane node, kubeadm can print the join command again when needed:

```bash
kubeadm token create --print-join-command
```

The output looks like (**illustrative only**, not usable credentials):

```bash
sudo kubeadm join API_ENDPOINT:6443 \
  --token BOOTSTRAP_TOKEN \
  --discovery-token-ca-cert-hash sha256:CA_CERT_HASH
```

Run the **actual** join command on a worker prepared with kubelet/runtime and connectivity to the API endpoint. `--discovery-token-ca-cert-hash` lets the worker verify the cluster CA's identity during discovery; do not skip this verification as a "quick fix" for connection errors.

Adding a **control plane** to an HA topology also requires `--control-plane`, sharing/transferring certificates in a kubeadm-supported manner, and ensuring the endpoint/etcd are ready. The workflow and sensitive data differ from joining a worker, so **do not use worker join commands to extrapolate the HA procedure**.

### Step 5 — Validate the Cluster with a Small Workload

First confirm nodes are `Ready`, relevant system Pods are healthy, and the API server is ready:

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get --raw='/readyz?verbose'
kubectl get services -A
```

Test a simple application on a lab cluster with nodes eligible to receive workloads:

```bash
kubectl create deployment kubeadm-smoke-test --image=nginx:1.27-alpine
kubectl rollout status deployment/kubeadm-smoke-test --timeout=120s
kubectl get pods -l app=kubeadm-smoke-test -o wide
kubectl delete deployment kubeadm-smoke-test
```

If the lab has only a **single control-plane node**, kubeadm typically sets the taint `node-role.kubernetes.io/control-plane:NoSchedule` to exclude normal application Pods. The smoke test Pod may wait for scheduling until a worker exists; **do not casually remove the control-plane taint in environments requiring workload separation**.

Test deeper when needed: create a Pod using internal DNS, access a ClusterIP Service, test Pod-to-Pod connectivity across nodes, verify egress/ingress, and test a PVC if CSI is deployed. These checks verify far more layers than `kubectl get nodes` simply showing `Ready`.

## 5. When Is a Cluster Considered "Ready"?

Define **acceptance criteria** instead of stopping at the message `Your Kubernetes control-plane has initialized successfully!`.

| Criterion | How to Verify | Meaning |
| --- | --- | --- |
| API server | `kubectl cluster-info`, `/readyz` | Control components accept requests |
| Nodes | `kubectl get nodes -o wide`, `Ready` status | Kubelet and basic node conditions are met |
| System | `kubectl get pods -n kube-system -o wide` | CoreDNS, CNI, kube-proxy or alternatives operate as designed |
| Scheduling | Test Pod assigned to a node, becomes `Running` | Scheduler and kubelet coordinate successfully |
| DNS/Service | Pod resolves Service name and reaches target app | DNS and Service routing flows work |
| Pod networking | Pods communicate per CNI model, including across nodes if applicable | CNI, routes/overlay, and firewalls do not block unexpectedly |
| Storage | Create PVC, attach/mount volume, read/write, and test recovery per requirements | CSI/StorageClass and volume infrastructure meet needs |
| Security | Least-privilege RBAC, audit, and required policies active | Avoid leaving uncontrolled bootstrap privileges |
| Operations | Alerts, backups, and upgrade/recovery runbooks in place | Cluster can continue operating after day one |

`Ready` is a **necessary** signal, not sufficient to conclude all application, networking, data, and operational safety components are ready.

## 6. Post-Bootstrap Operational Responsibilities

### 6.1. Maintaining Versions, OS, and Nodes

Cluster lifecycle includes patching kernel/OS, container runtime, kubelet, kubeadm, CNI/CSI, addons, and control-plane components. With kubeadm, upgrades must follow **Kubernetes-supported upgrade paths** and the target version's version skew policy.

A controlled change flow typically includes:

1. Reviewing release notes, addon/CNI/CSI compatibility matrices, deprecated/removed APIs, and the version skew policy.
2. Checking cluster health, spare capacity, and a **tested etcd backup** before upgrading.
3. Upgrading control-plane components in the documented order for your topology, preserving quorum and the API endpoint.
4. Upgrading workers one at a time with planned **cordon/drain**, respecting PodDisruptionBudgets and data constraints, updating kubelet/runtime, and bringing nodes back into service.
5. Verifying API, system Pods, applications, Service/DNS/networking, storage, and alerts after each batch.

`kubectl drain` can disrupt applications if replicas, capacity, or PodDisruptionBudget configs are inadequate; also watch for workloads using local data, DaemonSets, and Pods not managed by controllers. Do not treat `drain` or `kubeadm upgrade` as harmless commands to run in bulk without impact analysis.

### 6.2. etcd: Backing Up **Control-Plane State**

etcd stores Kubernetes object data and critical state information. For clusters using etcd, maintain a **snapshot** schedule, retention policy, encryption/access controls, and a **rehearsed restore** procedure. Snapshot/restore steps depend on topology and etcd tool version; with external etcd, back up the external etcd cluster properly.

Do not confuse an etcd snapshot with application data backups:

- **etcd backup** restores Kubernetes resource state in the API.
- **Volume/application database backup** protects the contents of storage attached to Pods; this data does not automatically appear inside an etcd snapshot.
- **Certificates/PKI, kubeadm config, CNI/CSI configs, and recovery secrets** may need separate safekeeping to restore the cluster properly.

A solid disaster recovery plan defines **RPO** (maximum acceptable data loss) and **RTO** (maximum acceptable recovery time), and regularly tests restores in an isolated environment. Never verify only that "the backup job ran" while neglecting whether the backup is actually **usable**.

### 6.3. Certificates, Tokens, and Accounts

Clusters use multiple TLS certificates to authenticate and encrypt communication among the API server, kubelet, control-plane components, and etcd. Certificates expire; configure alerts ahead of expiration and maintain a version-appropriate renewal procedure.

```bash
sudo kubeadm certs check-expiration
sudo kubeadm token list
```

These commands **inspect** status but do not replace designing a renewal workflow. `kubeadm certs renew` is only part of the plan; depending on components and bootstrap method, you may also need to update kubeconfigs, restart static Pods/components, or handle externally managed certificates. Avoid rotating certificates automatically in production without understanding reload mechanisms and HA impact.

In addition, you must:

- Provision individual accounts via an organization-supported authentication mechanism, scoping access with **RBAC** and real namespaces/roles.
- Manage and rotate bootstrap tokens; remove tokens no longer needed.
- Protect `/etc/kubernetes/pki` and kubeconfigs containing certificates/keys, especially `admin.conf`.
- Define Kubernetes Secret storage policies and consider **encryption at rest**; this is not guaranteed merely by running `kubeadm init`.
- Apply admission policies / Pod Security Admission, audit logging, and NetworkPolicies matching your chosen security baseline.

### 6.4. System Observability and Incident Response

Layers to monitor:

| Layer | Signals to Track | Consequence If Ignored |
| --- | --- | --- |
| API/control plane | `/readyz`, request errors, API latency, scheduler/controller health | Workload orchestration and updates stall |
| etcd | Quorum, latency, DB size, I/O, and snapshot results | Loss of availability or state data |
| Node | `Ready`, CPU/memory/disk pressure, inodes, kubelet/runtime | Pods evicted, fail to start, or stay Pending |
| CNI/CoreDNS/Service | DNS errors, packet loss, latency, CNI agents and policies | Apps cannot communicate even while Pods are Running |
| Storage | PVC/PV, attach/mount failures, latency, and capacity | Apps hang or fail data writes |
| Workload | Desired/actual replicas, restarts, readiness, latency, error rate | Service SLOs breached |
| Security | Audit events, RoleBinding/ClusterRoleBinding changes, expiring certs | Loss of audit trail and unexpected privilege escalation |

Observability setups can use metrics-server for basic resource metrics; centralized metrics, logging, and tracing systems use tools selected for your infrastructure. **metrics-server does not replace long-term monitoring/alerting systems.**

### 6.5. Scaling and Capacity Management

`kubeadm` joins nodes to a cluster but **does not create VMs**, is not a node autoscaling tool, and does not guarantee Pods will always be scheduled. Scaling requires coordinating:

- **HPA** adjusts application desired replicas based on metrics.
- **Scheduler** assigns each Pod to a node meeting resource requests and constraints.
- **Node autoscaler/provisioner** (if present) requests adding or removing machine capacity per policy.
- **Operators** ensure CPU/RAM, zones, quotas, volumes, networking, and budget meet real demand.

If machines are added via another tool, workers still need kubelet/runtime prepared and proper cluster registration. When scaling down, calculate drain behavior and impact on stateful workloads before removing nodes.

## 7. Responsibility Matrix by Operational Role

In a **kubeadm self-managed** model, the organization owns many responsibilities that in a managed Kubernetes service may belong to the provider. This table is a **suggested role split**, not a fixed Kubernetes rule.

| Area | Platform/Cluster Team Responsibilities | Application Team Collaboration |
| --- | --- | --- |
| Infrastructure, nodes, OS, runtime | Provisioning, patching, kubelet config, capacity | Declaring resource requests/limits and performance needs |
| Control plane and etcd | Availability, certificates, backup/restore, upgrades | Testing apps after upgrades; avoiding deprecated APIs |
| Networking and access | CNI, DNS/Service, firewalls, Ingress/LB, baseline policies | Declaring Services/Ingress/Gateways and required network flows |
| Storage | CSI, StorageClass, volume lifecycle, data protection solutions | Choosing read/write modes, planning application data backups |
| Security | Platform Authn/Authz, RBAC, audit, admission, secrets policy | Least privilege, trusted image sources, secret handling in apps |
| SLOs and incidents | Cluster health, resources, recovery processes | Readiness/liveness, replicas, rollouts, rollbacks, functional testing |

Responsibilities can be partially outsourced, but **ownership must be clear**. For instance, an infrastructure provider may manage VMs while the organization still manages the kubeadm control plane; or the platform team manages the CNI while application teams maintain namespace-specific NetworkPolicies.

## 8. Common Errors When Creating a Cluster with kubeadm

Read error messages **before** making changes. Favor inspection commands first, especially in environments already running workloads:

```bash
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl describe node NODE_NAME

sudo journalctl -u kubelet -n 100 --no-pager
sudo crictl ps -a
```

`crictl` must point to the right runtime endpoint if a machine has multiple CRI sockets. `kubectl` only works after kubeconfig and the API endpoint are properly configured; when the API server is not up yet, inspect kubelet/static Pods and the runtime on the control-plane node first.

| Symptom | First Hypothesis | Verification Path |
| --- | --- | --- |
| `kubeadm init` fails preflight | Runtime/CRI, ports, swap, versions, resources, or host config | Read full preflight output; check kubelet/runtime and host config |
| API server unreachable | Endpoint/DNS/LB/route/firewall or API server not running | Connectivity to `:6443`, static Pods, kubelet and runtime logs |
| Worker `kubeadm join` fails | Expired token, wrong CA hash, API connectivity error, or stale node config | Check token expiry, CA pinning, DNS/IP, TLS, and machine state |
| Node `NotReady` after `init/join` | CNI not ready, kubelet/runtime error, node pressure | `kubectl describe node`, kubelet logs, CNI Pods in `kube-system` |
| CoreDNS `Pending` | Missing CNI, no schedulable nodes, or insufficient capacity | `kubectl describe pod`, scheduling events, taints/resource requests |
| Pod stuck in `ContainerCreating` | CNI sandbox, image, volume mount, runtime | `kubectl describe pod` and runtime/kubelet logs |
| Pod `Pending` with no `spec.nodeName` | Scheduler cannot find a node matching affinity/taints/resources/topology | `FailedScheduling`, requests, labels, taints, and storage topology |
| Pod runs but cannot resolve DNS | CoreDNS, `kube-dns` Service, Pod/Service connectivity, policies | CoreDNS Pods, endpoints, and network path to DNS Service |
| `LoadBalancer` Service stays `Pending` | No controller/provider provisioning external LBs | Check cloud-controller-manager or LB implementation for bare metal |
| PVC fails to bind | Missing CSI/provisioner/StorageClass or incompatible topology | `kubectl describe pvc`, events, CSI controller, and storage backend |
| `x509: certificate has expired` error | Expired certificate or clock skew | `kubeadm certs check-expiration`, time sync, affected cert scope |

**Do not use `kubeadm reset` as a first diagnostic step.** It can wipe kubeadm configuration on a node without cleanly removing all CNI/firewall rules and can disrupt the cluster. Resetting or replacing nodes must follow a procedure with backups, awareness of node roles, and etcd status.

### Troubleshooting Example: Nodes Ready but Workloads Still Do Not Run

Suppose the control plane reports Ready and CoreDNS is running, yet the first Deployment stays `Pending`. Possible causes:

1. The cluster has only a control-plane node with the `NoSchedule` taint; normal workloads lack a matching toleration.
2. Workers have not joined successfully, are not `Ready`, or lack requested resources.
3. The Pod has a `nodeSelector`/node affinity pointing to a nonexistent label.
4. The Pod's PVC has storage topology constraints that available nodes do not satisfy.

At this point **do not reinstall the cluster by default**. Run `kubectl describe pod` to read `Events / FailedScheduling`, then fix the component causing the invalid constraint or add eligible workers/capacity.

## 9. Cluster Handover Checklist After Creation

A cluster is considered **ready for operational handover** when evidence exists for the following items (tailored to scale and criticality):

- [ ] Document topology, versions, API endpoint/DNS, Pod CIDR, Service CIDR, CNI, CSI, and node partitioning policies.
- [ ] Verify health of API server, etcd/quorum, control plane, kubelet, DNS system, and Pod/Service networking.
- [ ] Have at least one repeatable smoke test confirming Pods, Services, DNS, and (if used) volumes.
- [ ] Accounts, RBAC, kubeconfigs, certificates, bootstrap tokens, and secrets are handed over securely with clear ownership.
- [ ] Set up monitoring/alerting, logs/audit, SLO criteria, and on-call escalation points.
- [ ] Configure etcd and application data backups as required; test restores and record RPO/RTO.
- [ ] Document upgrade, node replacement/rollback, expired certificate handling, and incident drill procedures.
- [ ] Maintain spare capacity, change policies, maintenance windows, and clear platform/app team responsibility splits.

## Summary

`kubeadm` helps **initialize and join nodes** so Kubernetes has a control plane and core components, yet operational responsibility begins immediately after bootstrap. For Pods, Deployments, and Services to run reliably, a cluster also needs proper runtime, CNI, DNS, CSI, API endpoint, node infrastructure, resources, and security configuration.

Choosing the right topology, address ranges, endpoints, and responsibility boundaries upfront makes systems easier to maintain. Afterward, **monitoring, backup/restore, certificate management, controlled upgrades, access control, and recovery testing** are ongoing work to keep the cluster close to its desired state and reduce risk when deploying or troubleshooting workloads.
