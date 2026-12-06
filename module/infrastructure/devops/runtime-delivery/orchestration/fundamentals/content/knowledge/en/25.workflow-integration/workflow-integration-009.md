# Distinguishing Orchestration Platforms from Server Configuration Management Tools

A Kubernetes platform can maintain Pod counts, restart failed containers, schedule workloads onto nodes, and update Services when endpoints change. However, Kubernetes is not automatically responsible for the entire host operating system configuration of a node, installing OS packages, managing SSH accounts, hardening the kernel, or configuring host-level agents. Conversely, a server configuration management tool can install packages and manage files and services on VMs, yet it cannot replace Kubernetes' Pod orchestration, scheduling, service discovery, or autoscaling.

These two tool categories govern two distinct state domains. **Container orchestration platforms** manage the desired state of workloads and cluster resources. **Server configuration management tools** manage the desired state of the operating system and host-level services. They must cooperate within an ordered workflow with clear ownership and drift checks so two systems never modify the same resource at cross-purposes.

In the **DevOps Orchestration Fundamentals** module, learners explore how Kubernetes orchestrates containers through desired state, scheduling, discovery, storage, and workload lifecycles. This lesson focuses on separating orchestration platforms from server configuration management tools, while showing how to integrate provisioning, node bootstrapping, cluster configuration, GitOps, and application delivery.

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish the responsibilities of Kubernetes orchestration, server configuration management, and infrastructure provisioning.
- Identify which layer owns cloud resource, OS, node, cluster, and workload configurations.
- Explain how Ansible, Puppet, Chef, or Salt integrate with Kubernetes.
- Design workflows spanning infrastructure creation, node bootstrapping, and workload deployment.
- Prevent multiple tools from managing the same file, package, service, or Kubernetes resource.
- Choose among in-place node configuration, immutable images, and node replacement.
- Manage application configuration using ConfigMaps, Secrets, external secret managers, and GitOps.
- Detect configuration drift, verify states, and handle changes safely.

## 1. Two Desired-State Domains

Both Kubernetes and configuration management tools can operate declaratively: operators describe a desired state, and the system inspects current state and drives it toward the declared state. The difference lies in the managed objects.

### Kubernetes Orchestration

Kubernetes manages resources declared via its API:

- Deployment, ReplicaSet, StatefulSet, DaemonSet, Job, and CronJob.
- Pods, container lifecycles, scheduling, and restarts.
- Service, EndpointSlice, Ingress/Gateway API, and service discovery.
- ConfigMaps, Secrets, ServiceAccounts, and RBAC.
- PVCs, PVs, StorageClasses, and storage-related resources.
- HPA, disruption policies, NetworkPolicies, and custom resources.

Controllers continuously compare desired state against actual state. For example, a Deployment asks for five replicas; if only four matching Pods exist, the ReplicaSet controller creates an additional Pod. The scheduler chooses nodes; kubelet and the container runtime execute containers; readiness probes and EndpointSlices control whether Pods serve traffic.

Kubernetes primarily orchestrates workloads and cluster resources. It is not a general-purpose tool for managing OS packages, host accounts, SSH configs, or an entire VM security baseline.

### Server Configuration Management

Server configuration management tools maintain configuration on hosts or host groups:

- Packages and package versions.
- Users, groups, SSH keys, and sudo policies.
- Configuration files, permissions, ownership, and templates.
- Systemd services, daemons, and scheduled tasks.
- Kernel modules, sysctls, and OS baselines.
- Firewalls, audit agents, monitoring agents, and log shippers.
- Runtimes or foundational host components required on nodes, depending on the deployment model.

Common tools:

- **Ansible:** typically agentless over SSH/WinRM, executing playbooks on demand or schedule; integrates easily into CI/CD.
- **Puppet:** typically uses an agent and catalog to converge node configurations to policy.
- **Chef:** uses cookbooks/recipes and a client to apply host configuration.
- **Salt:** supports remote execution and state management, commonly via minions or agentless modes depending on setup.

Architectural details and convergence mechanics vary across products, versions, and operations. What they share is managing host state rather than replacing Kubernetes' Deployment controller or scheduler.

### Infrastructure Provisioning

Provisioning creates and modifies the underlying infrastructure used by hosts or clusters:

- VMs, instances, bare-metal hosts, and node pools.
- VPCs/VNets, subnets, routes, firewalls, and load balancers.
- Disks, storage accounts, databases, and KMS keys.
- Managed Kubernetes clusters or control planes.
- IAM roles, service identities, registries, and DNS.

Terraform, OpenTofu, Pulumi, cloud-native templates, and Cluster API can participate at this layer depending on architecture. Provisioning answers which infrastructure resources exist; configuration management configures the OS and host services; Kubernetes orchestration runs workloads inside the cluster.

These boundaries describe operational responsibilities rather than hard product limitations. Terraform has a provider for Kubernetes resources; Ansible has modules calling the Kubernetes API; some platform controllers manage both nodes and clusters. Those capabilities are useful during bootstrapping or integrated workflows, provided a single authoritative writer is assigned per resource/field and competing reconciliation loops are avoided.

## 2. Comparing Scopes and Ownership

| Scope | Typically Appropriate Tools | Managed State |
|---|---|---|
| Cloud accounts, networks, VMs, disks, load balancers | Terraform/OpenTofu, cloud APIs, Cluster API | Provisioned infrastructure and dependencies |
| OS, packages, users, files, systemd, host firewalls | Ansible/Puppet/Chef/Salt | Server configuration |
| Container runtime and kubelet on self-managed nodes | Image builds, cloud-init, Ansible, or node lifecycle tooling | Host components supporting Kubernetes |
| Control plane and cluster lifecycle | Managed service, kubeadm, Cluster API, or platform tooling | Cluster version, control plane, node membership |
| CNI, CSI, ingress, policy engines, and platform add-ons | GitOps/Helm/Operators or cluster lifecycle tooling | In-cluster platform components |
| Deployment, Service, HPA, Job, and application resources | Kubernetes API, Helm, Kustomize, GitOps controllers | Cluster-level workloads and application configuration |
| Secrets and identities | Secret managers, KMS, Kubernetes Secrets/External Secrets | Credentials, keys, permissions, and secret lifecycles |

No single tool must own every layer. What matters is that every resource has one authoritative declarative source and a defined change process.

## 3. Boundary Between Node Configuration and Workload Orchestration

A worker node requires an OS, kernel, networking, container runtime, kubelet, and authentication settings to join a cluster. These form the node foundation. Once the node is Ready, Kubernetes can schedule Pods onto it and manage Pod lifecycles.

Example breakdown:

| Item | Typical Owner | Notes |
|---|---|---|
| VM/instance and subnet | Provisioning/IaC | Create, resize, replace, or delete machines |
| OS image and patch baseline | Image pipeline/config management | Must be compatible with Kubernetes and runtime |
| Kernel modules/sysctls | Image pipeline/config management | Applied before nodes accept workloads |
| containerd/CRI runtime | Node lifecycle/config management | Versions and configs must match cluster requirements |
| kubelet and bootstrap credentials | Cluster lifecycle tooling | Manages joining, certificate rotation, and node registration |
| CNI/CSI agents | Cluster add-ons or operators | May run as DaemonSets yet rely on host bootstrap dependencies |
| Application Pods and containers | Kubernetes controllers | Scheduling, restarts, readiness, and rollouts |
| Services and EndpointSlices | Kubernetes controllers | In-cluster discovery and routing |

Exact boundaries depend on the hosting model. Managed Kubernetes typically handles the control plane and much of the node lifecycle; operators configure node pools, extensions, or workloads. Self-managed clusters may use `kubeadm`, Cluster API, or internal tooling to bootstrap and upgrade nodes.

Never allow Ansible and a node image controller to simultaneously modify `containerd` or `kubelet` versions without a strict convention. If two tools apply conflicting settings, nodes will drift or thrash back and forth.

## 4. Integrating into a Workflow from Infrastructure to Workloads

A common workflow can be broken into stages:

1. **Provision:** create networks, IAM, VMs/node pools, disks, and clusters.
2. **Prepare host:** apply OS baselines, packages, kernel settings, runtimes, and monitoring/security agents on self-managed nodes.
3. **Bootstrap cluster:** initialize or join nodes, configure the control plane, and verify nodes are Ready.
4. **Install platform services:** install CNI, CSI, DNS, ingress/gateway, metrics, and admission policies.
5. **Configure cluster policies:** create namespaces, RBAC, quotas, NetworkPolicies, and policy-as-code.
6. **Build artifacts:** test applications, build immutable container images, scan, generate SBOMs, and sign artifacts.
7. **Deploy workloads:** GitOps/Helm/Kustomize or pipelines update Kubernetes resources.
8. **Verify:** check rollouts, readiness, SLOs, security policies, and dependencies.
9. **Operate:** monitor drift, patch nodes, upgrade clusters, rotate credentials, and handle incidents.

~~~mermaid
flowchart TD
    A[Source / Infrastructure definition] --> B[Provision network, IAM, VM, storage, cluster]
    B --> C[Configure OS and host baseline]
    C --> D[Bootstrap / join Kubernetes nodes]
    D --> E[Install CNI, CSI, DNS and platform add-ons]
    E --> F[Apply cluster policies and tenant guardrails]
    G[Application source] --> H[CI: test, build, scan, sign image]
    H --> I[Publish immutable artifact]
    I --> J[GitOps / deployment pipeline updates desired workload]
    F --> J
    J --> K[Kubernetes controllers reconcile workload]
    K --> L[Readiness, SLO and security verification]
    L --> M[Operate, observe and manage drift]
    M --> C
    M --> J
~~~

These stages can be automated by one pipeline or several coordinated pipelines. Every application release does not need to re-run provisioning or OS configuration. Node lifecycles generally change much more slowly than application delivery.

## 5. Using Configuration Management Tools for Nodes

For self-managed clusters on VMs or bare metal, configuration management tools can prepare nodes before `kubelet` joins the cluster. Illustrative Ansible playbook applying common Linux prerequisites:

~~~yaml
---
- name: Prepare Kubernetes worker hosts
  hosts: k8s_workers
  become: true
  tasks:
    - name: Install required host packages
      ansible.builtin.package:
        name:
          - containerd
          - iproute2
          - iptables
        state: present

    - name: Load overlay kernel module
      community.general.modprobe:
        name: overlay
        state: present

    - name: Load bridge netfilter module
      community.general.modprobe:
        name: br_netfilter
        state: present

    - name: Configure bridge netfilter
      ansible.posix.sysctl:
        name: net.bridge.bridge-nf-call-iptables
        value: "1"
        state: present
        sysctl_set: true
        reload: true

    - name: Ensure container runtime is enabled
      ansible.builtin.service:
        name: containerd
        enabled: true
        state: started
~~~

This is an illustrative example, not a complete playbook for every distribution. Package names, Ansible modules, config paths, cgroup drivers, runtime versions, and required sysctls depend on the OS, Kubernetes version, and CNI. Consult the documentation for your Kubernetes/CNI release and test on staging nodes before applying to production.

This playbook uses the `community.general` and `ansible.posix` collections beyond `ansible-core`; install and pin the exact collection versions in your execution environment for reproducible runs.

A node playbook should include:

- OS/version checks and preconditions prior to changes.
- Package pinning or verified package repositories.
- Version-controlled configuration templates.
- Service restart handlers triggered only when content changes.
- Idempotency so re-runs produce no unexpected changes.
- Preflight and post-checks for runtime, `kubelet`, disks, networking, and certificates.
- Rollback or node replacement plans if a new configuration prevents a node from joining the cluster.

Never use general playbooks to edit configs directly inside running Pods. Pods are ephemeral and recreated from images and manifests; manual in-container changes vanish on recreation and diverge from declarative sources.

## 6. Node Bootstrapping and Lifecycle

Kubernetes nodes must be created, configured, registered, upgraded, and decommissioned through controlled procedures.

### Bootstrapping

A self-managed workflow may cover:

1. Provision VMs/bare metal from a standardized image.
2. Configure hostname, networking, DNS, time sync, kernel, and OS security baselines.
3. Install the container runtime and configure CRI/cgroup drivers appropriately.
4. Install `kubelet` and bootstrap tools matching the cluster version.
5. Join nodes using time-bound, least-privilege bootstrap tokens/certificates.
6. Verify Node Ready, functional CNI, image pulls, and test Pod execution.
7. Apply appropriate labels/taints and admit the node to workload pools.

With managed node groups, providers handle most of these steps via node images, launch templates, or extensions. Operators still need to know where configuration is applied and how to verify nodes after scaling.

### Upgrading Nodes

OS, runtime, or `kubelet` upgrades require coordination with Kubernetes orchestration:

1. Select a node and check running workloads/PDBs.
2. Cordon the node to prevent new Pod scheduling.
3. Drain workloads honoring disruption policies and termination grace periods.
4. Replace the image or apply patches per the node lifecycle procedure.
5. Reboot the node and verify `kubelet`/runtime health and Node Ready status.
6. Verify CNI/CSI, DaemonSets, storage mounts, and workload placement.
7. Uncordon once the node is eligible for workloads.

Basic administrative commands:

~~~bash
kubectl cordon worker-01
kubectl drain worker-01 --ignore-daemonsets --delete-emptydir-data
kubectl get node worker-01
kubectl uncordon worker-01
~~~

These commands are illustrative. Draining can be blocked by PodDisruptionBudgets, local data, or unevictable workloads; never add force/disable-eviction flags without understanding the impact. Node upgrades should follow cloud provider or Cluster API runbooks where the platform manages nodes.

### Immutable Node Replacement

A common pattern is provisioning new nodes from a tested image, joining them to the cluster, migrating workloads, and terminating old nodes. This reduces long-term configuration drift compared to patching long-lived hosts in place, though it requires temporary capacity headroom, drain planning, and local storage checks.

Configuration management remains valuable for building images, standardizing bootstraps, or managing exceptions. However, repeatedly running playbooks against production nodes should not substitute for controlled patch/replace strategies.

## 7. Managing Application Configuration Inside Kubernetes

Once workloads are deployed, application configurations should be represented using Kubernetes resources or appropriate secret managers:

- ConfigMaps for non-sensitive configuration.
- Secrets or external secret integrations for sensitive data.
- Environment variables or mounted files to deliver configs to containers.
- Helm values/Kustomize overlays to distinguish environments.
- A GitOps repository as the declarative source of truth.

Never use Ansible to SSH into nodes and edit files inside a container's or Pod's filesystem. When containers need updated configuration, update the ConfigMap/Secret and trigger the corresponding rollout/reload mechanism. Note that not all applications automatically reload updated ConfigMaps/Secrets; Pod restarts or application reload hooks may be required.

### Example ConfigMap and Deployment

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
  namespace: shop
data:
  LOG_LEVEL: info
  FEATURE_SEARCH: "true"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          envFrom:
            - configMapRef:
                name: catalog-config
~~~

A GitOps controller can watch manifests/Helm/Kustomize in a repository and reconcile the cluster to the declared state. CI typically builds/tests/publishes images, then updates image digests or versions in the deployment repository. The GitOps controller applies the change and reports rollout status.

Do not let both Ansible and GitOps modify the `catalog` Deployment. If Ansible applies an older manifest while GitOps reconciles a newer manifest, the two systems will overwrite each other or induce drift.

## 8. Choosing One Authoritative Declarative Source

Each resource should have a single primary writer. Multiple systems may read or inspect a resource, yet they should not jointly mutate fields or files without explicit partitioning.

Example:

| Resource | Authoritative Source | Inspecting / Validating Systems |
|---|---|---|
| VPC, subnets, VMs, disks | Terraform/OpenTofu or cloud IaC | Policy scanners, cloud inventory |
| OS packages and sysctls | Image pipeline or Ansible/Puppet/Chef | Compliance scanners |
| `containerd` config on nodes | Node image/config management | Node health checks |
| Kubernetes Deployment | GitOps or one deployment controller | CI policies/tests, Kubernetes status |
| HPA and Services | GitOps/platform repository | Metrics/observability |
| Secret values | Secret manager or secret delivery workflow | Audit/rotation monitors |
| Cluster add-ons | Cluster lifecycle/GitOps per defined ownership | Compatibility tests |

When multiple controllers touch one resource, establish field ownership and coordination mechanisms. Server-Side Apply tracks field managers, yet it does not resolve architectural conflicts between two systems continually writing the same configuration.

### Avoiding Multiple Tools Managing the Same File

Risk scenarios:

- Ansible manages the `containerd` config file while `cloud-init` rewrites it on reboot.
- A script edits sysctls directly while Puppet continually reverts them to another value.
- GitOps manages a Deployment while another pipeline runs `kubectl set image` out-of-band.
- A Helm release and another controller manage the same resource without clear ownership.

Outcomes include oscillating configurations, unstable diffs, or drift resurfacing after reboots. Pick one writer and restrict other systems to validation or drift reporting.

## 9. How GitOps and Configuration Management Complement Each Other

GitOps typically manages Kubernetes resources through the API by comparing cluster state against Git configurations. Configuration management handles hosts and may assist certain bootstrap steps. The two complement each other:

- Ansible prepares nodes and bootstraps a self-managed cluster.
- GitOps installs platform add-ons and policies once the API server is ready.
- CI builds, scans, and signs images, then updates the deployment repository.
- The GitOps controller reconciles workloads in the cluster.
- Observability tracks both node configuration drift and Kubernetes resource drift.

GitOps does not replace all configuration management. A Git repository holding Kubernetes manifests does not automatically install OS packages or tune kernel settings on nodes unless a dedicated agent or controller handles host state.

Nor should configuration management run continuously alongside GitOps to apply workload manifests. If Ansible bootstraps initial cluster resources before GitOps is ready, formally transfer ownership to GitOps afterward and disable the legacy apply job.

Some configuration management tools offer Kubernetes modules to create namespaces, install charts, or apply manifests. They can be used for bounded bootstrap or one-off tasks; once handed off to GitOps, stop the old write workflow and verify GitOps owns the resources. Being able to call the Kubernetes API does not make a config tool a Pod lifecycle orchestrator.

## 10. Managing Drift on Hosts and Clusters

Configuration drift is the divergence between desired state and actual state. Drift arises from manual edits, faulty automation, out-of-band package updates, overwriting controllers, or nodes replaced from mismatched images.

### Host Drift

Examples:

- `containerd` package upgraded out-of-band.
- Sysctls altered after a reboot.
- Decommissioned SSH keys or users not revoked.
- Runtime config files differing from repository templates.
- Monitoring or security agents stopped.

Configuration management can detect and converge host state; compliance scanners can report drift without auto-remediating. For sensitive changes, prefer alerting and approval before automated remediation.

### Kubernetes Drift

Examples:

- Replica counts edited manually outside Git.
- Image tags or environment variables differing from manifests.
- NetworkPolicies or RBAC bindings deleted.
- Namespace Pod Security labels modified.
- Resources created directly with `kubectl` missing from the repository.

GitOps controllers can detect and reconcile drift per policy. Distinguish intentional changes from emergency fixes; break-glass procedures must document reasons and bring valid changes back into the source of truth.

### Not All Drift Should Be Auto-Corrected

Controller-generated states such as `status`, Pod IPs, EndpointSlices, or live replica counts should not be forced to static values by external automation. Compare only fields owned by the declarative source. For node autoscalers, replica controllers, and HPA, avoid setting fixed replicas in another system when HPA owns the scale subresource.

## 11. Integrating CI/CD Pipelines with Provisioning and Orchestration

Separate infrastructure/platform changes from application releases, even when sharing the same CI platform:

### Infrastructure and Node Pipeline

1. Validate IaC plans and policies.
2. Provision networks, identities, node pools, or clusters.
3. Build or select approved OS images.
4. Run configuration management/bootstrapping.
5. Verify Node Ready, runtime, CNI/CSI, and security baselines.
6. Hand off cluster endpoints and GitOps/platform permissions.

### Application Pipeline

1. Run linting, unit tests, and integration tests.
2. Build images from specific commits.
3. Scan dependencies/images, generate SBOMs, and sign artifacts.
4. Push images and capture digests.
5. Update versions/digests in the GitOps repository.
6. Wait for GitOps reconciliation and Kubernetes rollout.
7. Verify readiness, smoke tests, SLOs, and release gates.
8. Promote or roll back per release procedures.

Example release flow:

~~~text
Developer commit
    |
    v
CI: tests -> build -> scan -> sign
    |
    v
Registry: immutable image digest
    |
    v
Deployment config repository: update digest
    |
    v
GitOps controller: reconcile Kubernetes API
    |
    v
Deployment / ReplicaSet / Pod rollout
    |
    v
Readiness + smoke test + SLO checks
    |
    +---- pass ----> promote
    |
    +---- fail ----> revert desired version / rollback
~~~

Application pipelines do not need to SSH onto individual nodes to swap images. Kubernetes controllers handle Pod rollouts; node configuration changes only for platform reasons such as OS, runtime, or `kubelet` patches.

## 12. Example Ownership Split for a Platform

Suppose an organization runs a shared cluster across multiple product teams:

| Group | Responsibilities | Potential Tools |
|---|---|---|
| Cloud/platform infrastructure | Accounts, networks, VMs/node pools, disks, IAM | Terraform/OpenTofu, cloud APIs |
| Host/platform operations | OS baselines, patches, runtime prerequisites, monitoring/security agents | Packer, Ansible/Puppet/Chef/Salt |
| Cluster platform | Kubernetes version, CNI/CSI, ingress, policies, cluster add-ons | Managed services, Cluster API, GitOps |
| Application teams | Deployments, Services, HPA, ConfigMaps, application releases | CI, Helm/Kustomize, GitOps |
| Security | Image policies, admission, RBAC reviews, audits, secret policies | Policy-as-code, scanners, secret managers |
| SRE/operations | SLOs, observability, incident response, capacity | Metrics/logs/traces, alerting, runbooks |

Record boundaries in runbooks and access controls. Application teams do not need SSH access to nodes to ship releases; host teams should not manually modify namespace Deployments owned by GitOps.

## 13. Scenarios Requiring Tight Coordination

### Upgrading the Container Runtime

Configuration management or the node image pipeline prepares the new runtime version. Cluster lifecycle tooling validates Kubernetes compatibility. Nodes are cordoned/drained, upgraded, checked for CRI and `kubelet` health, and then returned to service. Never update runtimes across all nodes simultaneously without first validating on a canary node pool.

### Modifying Sysctls or Kernel Modules

Changes may require reboots and affect networking/storage. Test on representative nodes, drain respecting PDBs, roll out in batches, and monitor Pod rescheduling, CNI, CSI, and SLOs.

### Updating CNI/CSI

CNI/CSI components typically deploy as Kubernetes resources yet depend on kernel features, runtimes, node permissions, and host networking. The platform team must align add-on/manifest versions with node OS/kernel prerequisites. Do not roll out a new CNI version before verifying node compatibility.

### Rotating Certificates or Credentials

Host automation, cluster lifecycle tooling, and Kubernetes Secrets/ServiceAccounts may all be involved. Clarify the issuer, private key storage location, issuance/revocation ordering, and handling for nodes or controllers that have not yet received new credentials. Never let two systems generate competing keys for the same identity.

### Updating Application Configuration

ConfigMaps/Secrets and Deployments are updated via GitOps. Applications reload or roll out as needed. Never SSH onto nodes to edit files inside containers; changes must flow through declarative sources and release processes.

## 14. Post-Stage Verification

| Stage | Minimum Verification |
|---|---|
| Provisioning | VMs/networks/disks/IAM exist in correct regions/zones with proper tags |
| Host configuration | Packages/versions, sysctls, services, users, permissions, and security baseline |
| Node bootstrap | Healthy `kubelet`/runtime, Node Ready, valid certificates |
| Cluster add-ons | CNI/CSI/DNS/ingress functional, no reconciliation errors |
| Policy | RBAC, Pod Security, quotas, and NetworkPolicies active |
| Artifact | Image digest, scans, SBOM, and signature verified |
| Workload rollout | Replicas Available, readiness passing, Service endpoints accurate |
| Application | Smoke tests, latency/error SLIs, and dependency checks passing |
| Drift | No unauthorized changes outside source of truth, or documented exceptions |

Never treat an apply command or playbook exit code 0 as final proof. Verify the actual state of hosts, nodes, clusters, and applications after changes.

## 15. Common Integration Mistakes

**Using Ansible to manage individual Pod lifecycles.** Pods can be deleted and recreated by controllers; direct edits inside Pods are ephemeral. Manage Pod templates and application configs through the Kubernetes API.

**Using Kubernetes to configure the entire node OS.** Kubernetes orchestrates workloads, yet does not replace baseline management for OS packages, users, kernels, and host services.

**Two tools managing the same file or resource.** Ansible, `cloud-init`, Puppet, or GitOps can overwrite one another. Establish one authoritative owner per object/field.

**Using SSH to release applications across nodes.** This bypasses the Deployment controller, readiness checks, rollout history, and self-healing. Update desired workload state instead.

**Equating Node Ready with a hardened host.** Ready primarily reflects cluster node status; it does not prove OS baselines, patches, SSH policies, or security agents meet standards.

**Running runtime-upgrade playbooks across the entire cluster at once.** This can drop capacity or render multiple nodes NotReady. Use canary/batched rollouts, draining, and post-checks.

**Granting CI pipelines long-lived `cluster-admin` privileges.** Use short-lived identities, namespace-scoped rights, or required GitOps permissions; separate infrastructure provisioning access from application deployment access.

**Letting drift remediation overwrite every field.** Some fields are managed by HPA/controllers or generated at runtime. Remediate only fields owned by the declarative system.

**Failing to record break-glass exceptions.** Emergency manual changes can be reverted by automation or cause lingering drift. Audit and sync valid changes back to the source of truth.

## 16. Integrated Workflow Design Checklist

Before deploying, answer:

1. Who owns cloud resources, node OS, Kubernetes cluster, add-ons, and application workloads?
2. Where is the authoritative declarative source for each layer?
3. Which tools hold write permissions and which only validate/observe?
4. Are nodes built from immutable images or configured in place?
5. Who manages the container runtime, `kubelet`, certificates, and bootstrap tokens?
6. At what stage does GitOps take over managing the cluster?
7. What host prerequisites do CNI/CSI and add-ons require?
8. How are application configs and Secrets distributed, rotated, and audited?
9. How is drift detected and how are emergency changes handled?
10. Are canary nodes, batch rollouts, drains, and rollbacks in place?
11. Which identities do CI/CD pipelines use, and are permissions scoped to tasks?
12. Are actual states and SLOs verified after every stage?

## 17. Operational Principles

- **Separate by managed domain:** IaC provisions infrastructure; configuration management maintains hosts; Kubernetes orchestration manages workloads.
- **Single authoritative writer:** prevent multiple tools from mutating the same file, resource, or field.
- **Use node images and replacement where appropriate:** reduce long-term drift and standardize patching.
- **Use configuration management for hosts:** packages, users, files, kernels, services, and agents.
- **Use the Kubernetes API for workloads:** Deployments, Services, HPAs, Jobs, ConfigMaps, and Secrets.
- **Use GitOps for cluster/workload state:** CI builds artifacts; GitOps reconciles desired state.
- **Coordinate node lifecycles with disruption policies:** cordon/drain, PDBs, batch upgrades, and post-checks.
- **Protect identities and secrets:** short-lived credentials, least privilege, rotation, and auditing.
- **Detect drift selectively:** converge only fields owned by that system.
- **Verify end-to-end:** hosts, nodes, add-ons, workloads, and SLOs must all pass after changes.

Orchestration platforms and server configuration management tools complement each other when each owns its proper state layer. Configuration management standardizes OS and nodes; provisioning creates infrastructure; Kubernetes maintains workloads and service discovery; GitOps connects declarative configuration to in-cluster reconciliation loops. When ownership, workflow sequencing, write permissions, and drift checks are clearly defined, organizations can automate from servers up to applications without creating systems that continually overwrite one another.
