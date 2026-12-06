# Deleting Practice Clusters and Checking for Leftover Infrastructure Resources

> **Chapter:** Cluster Setup — **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`.
>
> Kubernetes orchestrates Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling using the **desired state** principle. However, when a practice cluster is no longer needed, deleting Pods or deleting the cluster object **does not mean** all associated infrastructure has disappeared. This lesson guides ending a cluster lifecycle in a controlled way, protecting data that must be kept, and inspecting resources that can continue incurring costs.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **deleting an application**, **deleting a namespace**, **deleting a cluster**, and **reclaiming infrastructure resources**.
- List resources a practice cluster can create: nodes/VMs, disks, load balancers, public IPs, NATs, DNS, snapshots, logs, secrets, registries, and network resources.
- Identify the exact cluster, context, account, project, subscription, region, and provisioning tool before taking action.
- Explain why **controllers should still be running** when reclaiming Services/PVCs backed by external resources and why `finalizers` and `reclaimPolicy` matter.
- Execute teardown procedures suited for **kind, minikube, k3d, kubeadm, EKS, GKE, AKS**, or **IaC**-managed clusters.
- Verify using **before/after resource lists**, provider evidence, and billing; distinguish resources truly deleted from resources simply no longer visible via `kubectl`.
- Recognize signs of incomplete cleanup, remediate safely, and avoid accidentally deleting shared infrastructure.

## 1. Why Is Cluster Cleanup Part of Kubernetes Operations?

In a practice session, you might create a cluster, deploy a three-replica Deployment, a LoadBalancer Service, a database with a PVC, an Ingress, and an observability dashboard. Afterward, if you only delete the Deployment:

- The **Service** may still claim a load balancer or public IP address.
- **PVCs/PVs and physical volumes** may still hold data and incur fees.
- **Node VMs, node groups, and the control plane** may continue running.
- **NAT Gateways, network interfaces, static IPs, DNS, log storage, snapshots** may remain outside Kubernetes.
- An **external controller** or IaC/GitOps system may recreate deleted resources because desired state has not been updated.

Some local clusters running in containers/VMs incur no cloud charges yet still occupy CPU, RAM, disk, Docker networks, image caches, or VM disks on the development machine. In the cloud, costs can arise from **each related resource**, not just the "cluster" object in the management console.

**Goal of safe teardown:** delete only **what truly belongs to the practice session**, complete resource lifecycles, verify results, and retain designated evidence/backups.

### 1.1. Four Distinct Levels of "Deletion"

| Action | Scope | Example | What Is Not Guaranteed |
| --- | --- | --- | --- |
| Delete a workload | One or a few objects inside the cluster | `kubectl delete deployment demo-api` | Services, PVCs, nodes, and the cluster may remain |
| Delete a namespace | Namespaced objects inside that namespace | `kubectl delete namespace lab-demo` | Cluster-scoped resources, nodes, cloud disks/IPs, and external resources may remain |
| Delete a cluster | Control plane/nodes per provisioning tool | `kind delete cluster ...` or cloud/IaC teardown | Networking, disks, load balancers, snapshots, DNS, logs, or separately created resources may remain |
| Reclaim related infrastructure | Resources provisioned outside the Kubernetes API | Cloud LB, volumes, NAT, external IPs, VMs, VPC/VNet, DNS | Must verify **ownership**; never delete shared infrastructure |

**Do not use `kubectl delete all --all -A` as a way to "wipe a cluster clean."** `all` excludes many resource types (PVCs, Secrets, CRDs, etc.), and `-A` can affect system workloads or others' namespaces. Nor does it reclaim all cloud resources.

### 1.2. Responsibility Diagram

~~~mermaid
flowchart TB
    A["Learner creates practice cluster"] --> K["Kubernetes API: Deployment, Service, PVC, Ingress"]
    A --> I["Provisioning tool: kind / minikube / cloud / IaC"]
    K --> C["Controllers & CSI & cloud integration"]
    C --> R["LB, volumes, IPs, DNS, network resources"]
    I --> N["Control plane, node VMs/containers, VPC/VNet"]
    D["Controlled teardown"] --> K
    D --> I
    D --> V["Verify R and N leave no orphaned resources"]
~~~

A cloud resource may be managed by a Kubernetes controller, provisioned by Terraform, created manually by a user, or shared. **Ownership** dictates how it is deleted, not whether a resource name looks similar to the cluster name.

## 2. Principle: Identify Scope Before Deleting

Deleting a cluster is a change that can be **hard or impossible to reverse**. Never run deletion commands based solely on an open terminal or default context.

### 2.1. Six Details to Identify

1. **Cluster name and ID:** display names can collide across environments or regions; cloud requires exact identifiers.
2. **Kubernetes context and API endpoint:** where does `kubectl` currently point? Stale contexts can linger after an earlier cluster was deleted.
3. **Cloud scope:** account/project/subscription, resource group, region/zone, and effective permissions.
4. **Cluster creation tool:** kind, minikube, k3d, kubeadm, cloud console/CLI, eksctl, Terraform, Pulumi, Helm, or internal automation.
5. **Dedicated vs. shared resources:** VPC/VNet, subnets, DNS zones, registries, object storage, IAM identities, and logging may serve multiple systems.
6. **Data to retain:** database volumes, backups, snapshots, reports, logs, manifests, IaC state, and items needed for reconciliation.

**Example scenario:** You name a local kind cluster `demo` on your laptop and also have a cloud cluster named `demo`. `kubectl delete namespace demo` acts on the **selected context**, not the "demo cluster" you have in mind. Cloud CLIs meanwhile require **account + region/project**, scoped independently of kubeconfig.

### 2.2. Read-Only Checks Before Acting

~~~bash
# View currently selected kubectl context and cluster.
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

# Example: use a verified CONTEXT instead of relying on the default context.
CTX="kind-lab-k8s"  # REPLACE with your practice cluster's exact context
kubectl --context "$CTX" cluster-info
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" get namespaces

# Cluster-scoped and namespaced resources.
kubectl --context "$CTX" get deploy,statefulset,daemonset,job,cronjob,pod -A
kubectl --context "$CTX" get svc,ingress -A -o wide
kubectl --context "$CTX" get pvc -A
kubectl --context "$CTX" get pv
kubectl --context "$CTX" get storageclass
~~~

These are **read-only** commands. Not every API type exists on every cluster; if a resource type is absent or the CLI reports `the server doesn't have a resource type`, check available APIs. When reviewing output, remember system namespaces like `kube-system` belong to the cluster and are not automatically just lab objects.

For cloud environments, separately verify the **logged-in user/account**, project/subscription, region/zone, and cluster ID via provider tools. **Context name alone is not sufficient proof** that you are in the right environment.

### 2.3. Guardrails Before Destructive Commands

A simple verification pattern when writing a Bash script:

~~~bash
# Sample values; must be replaced with verified real values.
EXPECTED_CONTEXT="kind-lab-k8s"
CTX="$(kubectl config current-context)"

if [ "$CTX" != "$EXPECTED_CONTEXT" ]; then
  echo "STOP: Wrong Kubernetes context. Current: $CTX" >&2
  exit 1
fi

kubectl --context "$CTX" cluster-info
kubectl --context "$CTX" get nodes -o wide

# Destructive commands should only be added to a runbook after
# additionally verifying cluster ID, environment, and ownership.
~~~

This check is **only one safeguard layer**. It does not check the cloud account, real cluster name, context age, or whether someone else is using the infrastructure.

## 3. Inventorying Resources Before Teardown

Before deleting, record a **baseline**. You do not need to dump Secrets or sensitive data into logs. Focus on resource IDs, types, namespaces, labels, owners, and status.

### 3.1. Minimal Inventory Table

| Group | Common Resources | Why Check? |
| --- | --- | --- |
| **Workloads** | Deployment, StatefulSet, DaemonSet, Job, CronJob, Pod | Identify objects the learner created; avoid deleting others' apps |
| **In-cluster networking** | Service, Ingress, Gateway, EndpointSlice, NetworkPolicy | Service/Ingress/Gateway controllers may provision external LBs, IPs, rules, target groups |
| **In-cluster storage** | PVC, PV, StorageClass, VolumeSnapshot if API installed | Data needing backup; reclaim policy governs disk lifecycle |
| **Cluster-level** | CRDs, ClusterRoles, ClusterRoleBindings, admission webhooks | May be created by add-ons; many resources are non-namespaced |
| **Compute** | Node VMs, node pools/groups, autoscaling groups | Can keep billing after Pods are deleted |
| **External networking** | VPC/VNet, subnets, NAT gateways, route tables, firewalls, public/static IPs, NICs | Some resources exist independently or are shared |
| **Load balancing** | L4 LB, L7 LB, forwarding rules, listeners, target/backend groups | May be controller-managed with cost and dependencies |
| **Persistent storage** | Block disks, file shares, snapshots, backups | Unattached disks still cost money; snapshots may hold required data |
| **Accompanying services** | Log workspaces, metrics, registries, DNS zones/records, object storage | Deleting the cluster may not delete these services |
| **Administrative resources** | Kubeconfig contexts, CI secrets/credentials, IaC state, GitOps apps | Avoid dangling configs pointing to dead clusters or unintended re-creation |

### 3.2. Identifying Kubernetes-Created Resources

For example, a `type: LoadBalancer` Service can cause a cloud controller to create a load balancer. An Ingress controller can create an HTTP(S) load balancer, certificate binding, or DNS record via integrations. A PVC can cause a CSI provisioner to create a block disk.

~~~bash
kubectl --context "$CTX" get svc -A -o wide
kubectl --context "$CTX" get ingress -A
kubectl --context "$CTX" get pv -o wide
kubectl --context "$CTX" get pvc -A

# Inspect volume reclaim policies.
kubectl --context "$CTX" get pv -o custom-columns=NAME:.metadata.name,RECLAIM:.spec.persistentVolumeReclaimPolicy,CLAIM:.spec.claimRef.name,STATUS:.status.phase

# If the VolumeSnapshot API is installed, you can inspect:
kubectl --context "$CTX" get volumesnapshots.snapshot.storage.k8s.io -A
~~~

The last command **may report the resource does not exist** if the cluster lacks VolumeSnapshot CRDs; that is not a teardown error. **Never alter reclaim policies or delete PVCs during inventory**. Deleting a PVC can trigger deletion of the real volume if the PV uses policy `Delete` and the driver/controller is running.

### 3.3. Recording IDs for Post-Deletion Comparison

In the cloud, looking only for the name "lab" can miss resources auto-named by controllers. Record **resource IDs/ARNs**, ownership tags/labels, cluster UID, creation timestamps, region/zone, and relationships:

~~~text
Practice session: k8s-lab-2026-11
  Cluster: <cluster-id> / <region> / <account-or-project>
  Node pool: <node-pool-id>
  Load balancer: <lb-id>
  Public IP: <ip-id>
  Persistent disk: <volume-id>
  Snapshot to retain: <snapshot-id>
  VPC/subnet: <network-id> (dedicated or shared?)
  DNS record: <record-id> (created by whom?)
  IaC state: <workspace>/<stack> (if any)
~~~

This is a **record template**, not a Kubernetes configuration file. Afterward, compare each ID in the same account/project and region; never delete a resource solely because its name looks similar if ownership is unproven.

## 4. Safe Desired-State Teardown Workflow

No single deletion command works safely for every cluster type. However, the logical sequence can be standardized:

~~~mermaid
flowchart TD
    A["Verify environment, owner, scope"] --> B["Inventory + confirm backups/data to keep"]
    B --> C["Disable recreation sources: GitOps, CI, schedulers, autoscalers if appropriate"]
    C --> D["Reclaim workloads and external resources while controllers remain active"]
    D --> E{"Finalizers/CSI/LB finished cleanup?"}
    E -->|No| F["Diagnose controller, permissions, cloud API, and dependencies"]
    F --> E
    E -->|Yes| G["Delete cluster via provisioning tool/IaC"]
    G --> H["Inspect cloud resources, local VMs/containers, and IaC state"]
    H --> I{"Any lab-owned resources remaining?"}
    I -->|Yes| J["Match IDs, reclaim with right tool, and re-verify"]
    J --> H
    I -->|No| K["Record evidence, close lab, and monitor billing"]
~~~

### Step 1 — Confirm Deletion Is Safe

Confirm the cluster truly is a **practice** cluster, no users/workloads depend on it, required data has proper backups, and deletion violates no usage schedules. If other systems share the VPC, DNS zone, container registry, or images, mark them **shared — keep intact**.

### Step 2 — Identify Configuration Sources That Recreate Resources

GitOps (Argo CD/Flux), CI/CD pipelines, Terraform/Pulumi, Helm controllers, Cluster API, or internal tools can **reconcile** deleted resources back into existence. Update/remove desired declarations or disable recreation schedules **within the lab's exact scope** before reclaiming, following the owning tool's workflow.

For instance, if Terraform created the cluster and a GitOps controller keeps reinstalling an Ingress, manually deleting the Ingress repeatedly will not stop the source of reconciliation. However, **never disable a GitOps controller managing production too** just to clean up one lab cluster.

### Step 3 — Protect Data and Access Paths

For databases/PVCs, identify what data genuinely needs preserving and test restore capability if required by the lab. You may need:

- Application-consistent backups (e.g., database dumps or application-coordinated snapshots).
- Volume snapshots/backups per retention policy; record exact volume IDs.
- Exporting artifacts to keep into object storage and verifying readability.
- Saving manifests **without plaintext Secrets**, config IDs, and logs/events sufficient for post-mortem audits.
- Removing public DNS records/entrypoints **belonging to the lab** once traffic stops; avoid disrupting shared domains.

**Point-in-time disk snapshots are not always equivalent to application-consistent backups.** For databases, understand transaction logs, flush/quiesce, or software-native backup mechanisms.

### Step 4 — Reclaim Kubernetes Resources While Controllers Are Still Available

If `LoadBalancer` Services, Ingress controllers, or CSI provisioners created external resources, usually give them a chance to **process deletion requests** before destroying the control plane. Depending on the provisioning tool, a full IaC `destroy` already encodes dependency order; prefer that tool's official workflow.

For resources inside a verified lab namespace:

~~~bash
LAB_NS="lab-demo" # REPLACE with your dedicated practice namespace

# Observe only what will be affected:
kubectl --context "$CTX" get all -n "$LAB_NS"
kubectl --context "$CTX" get svc,ingress,pvc,secret,configmap -n "$LAB_NS"

# Only when this namespace belongs to the lab and data is handled:
# kubectl --context "$CTX" delete namespace "$LAB_NS"

# Watch until the namespace disappears; do not interrupt controllers
# right as the delete command returns.
# kubectl --context "$CTX" get namespace "$LAB_NS" -w
~~~

Notes:

- `kubectl get all` **does not list every resource**; check additional resource types and relevant CRDs.
- Deleting a namespace can delete PVCs inside it, affecting volumes according to `reclaimPolicy`.
- Cluster-scoped resources such as PVs/CRDs/ClusterRoles are not deleted merely because a namespace disappears.
- Some controllers manage cloud resources via objects carrying finalizers. Deleting the cluster **before** they finish cleanup can leave external resources behind.
- You do not need to manually delete every cluster system resource if the **cluster teardown tool** has its own cleanup flow; avoid dismantling control-plane components before controller-dependent cleanup finishes.

### Step 5 — Delete the Cluster Using the **Same System That Created It**

For **local** clusters, use the corresponding local tool. For **cloud** clusters, use the right provider/CLI and verify account/region. For **IaC**, let IaC manage destruction and state updates. Sections 5, 6, and 7 give examples.

### Step 6 — Check for Leftover Resources and Charges

Once the cluster is gone, `kubectl` usually can no longer connect, so **you cannot use `kubectl get all` as proof all cloud resources were deleted**. Check via the provider's API/console, resource inventory, IaC state, and billing. Compare against your Step 3 baseline.

### Step 7 — Close the Lifecycle

Record: who executed it, timestamp, cluster/account/region, resources reclaimed, resources **intentionally retained**, final verification results, and any charges pending reconciliation. If cost management tools exist, verify costs again after billing data updates.

## 5. Deleting Practice Clusters on a Local Machine

Three popular tools for learning Kubernetes each have their own mechanisms. Commands below are **conditional operational examples only**; never run them before verifying names/profiles and data to keep.

### 5.1. kind (Kubernetes IN Docker)

**kind** runs Kubernetes nodes as Docker containers. Inspect:

~~~bash
kind get clusters
docker ps -a
docker network ls
docker volume ls
~~~

After confirming the cluster to delete is indeed named `lab-k8s`:

~~~bash
CLUSTER="lab-k8s"  # name returned by kind get clusters
kind delete cluster --name "$CLUSTER"

# Confirm name no longer appears in the list:
kind get clusters
~~~

Node containers and networks managed by kind are typically cleaned up by kind. However, **external bind mounts, pulled Docker images, volumes created outside kind, separate registry containers**, or host artifacts may remain. Check IDs/labels of those objects before cleaning up; **never run `docker system prune --all --volumes`** if the machine holds other projects' data/containers.

### 5.2. minikube

minikube uses **profiles** and drivers (Docker, VM, etc.). Inspect:

~~~bash
minikube profile list
minikube status --profile lab-k8s
~~~

If profile `lab-k8s` is yours and safe to destroy:

~~~bash
minikube delete --profile lab-k8s
minikube profile list
~~~

Do not use `minikube delete --all` when you only want to clean up **one profile**. After deletion, depending on the driver, image caches, VM disks, local storage, host-mounted data, or separate configs may remain; inspect via the driver tool and host file/volume lists. Do not delete directories containing data until confirmed to belong to the lab.

### 5.3. k3d (k3s in Docker)

~~~bash
k3d cluster list
docker ps -a
docker network ls
docker volume ls
~~~

After confirming cluster `lab-k8s`:

~~~bash
k3d cluster delete lab-k8s
k3d cluster list
~~~

Resources tied to **k3d-created separate registries, external volumes, or host bind mounts** may have independent lifecycles depending on how the cluster was created. Do not assume any Docker volume containing the word "lab" is safe to delete.

### 5.4. kubeadm or k3s Installed Directly on VMs

Clusters built with **kubeadm** have a different lifecycle responsibility from kind/minikube. `kubeadm reset` helps revert part of kubeadm's setup on a **node**, yet **does not automatically clean up everything**:

- VM infrastructure, networking, security groups/firewalls, LBs, DNS, or external cloud volumes.
- Every CNI config, iptables/IPVS/nftables rules, host firewalls, and mounts identically across all environments.
- Data, backups, or container runtime configurations created separately by administrators.

Example **for illustration only** on a **node verified to belong to the lab cluster**, after removing the node/workloads and protecting data:

~~~bash
# Run ONLY on a verified lab host/node, with an authorized account:
# sudo kubeadm reset --force
~~~

Never run this on shared VMs or production nodes. For **directly installed k3s**, an uninstall script accompanies the installation, though location and impact vary by environment; it can delete local cluster data. Consult the guide for your exact install and check data before running. Finally, **VMs/disks/networks** must still be reclaimed using the infrastructure tool that provisioned them.

## 6. Deleting Managed Kubernetes Clusters on the Cloud

On the cloud, deleting a cluster usually coordinates **Kubernetes resources**, **node pools/VMs**, the **control plane**, and **cloud resources created by add-ons**. Order and degree of automatic cleanup vary by provider and provisioning tool.

**Overarching principle:** use the **provisioning tool/stack that created it** and verify account/project/subscription + region. Examples here are non-executing; use them only after checking CLI versions and documentation for your environment.

### 6.1. Amazon EKS

An EKS lab may be tied to:

- EKS control plane and node groups/EC2/Auto Scaling Groups.
- Load Balancers/target groups created by Services, Ingresses, or controllers.
- EBS volumes, EFS filesystems/mount targets, EBS snapshots.
- VPC, subnets, route tables, NAT gateways, internet gateways, ENIs, Elastic IPs.
- CloudWatch log groups/metrics, IAM roles/policies, security groups, Route 53 records.

Which resources get deleted automatically depends on **what created them** and ownership. For an EKS cluster created with `eksctl`, prefer the `eksctl` workflow; for one created with Terraform, reclaim with Terraform appropriately.

~~~bash
# Verify exact AWS identity, region, and cluster before destroying.
aws sts get-caller-identity
aws eks list-clusters --region "$REGION"
aws eks describe-cluster --name "$CLUSTER" --region "$REGION"

# Example only when cluster is managed by eksctl and preflight is complete:
# eksctl delete cluster --name "$CLUSTER" --region "$REGION"
~~~

With EKS, a controller-created LoadBalancer/Ingress can leave resources behind if the control plane or controller is deleted before processing finalizers. Check remaining Services and Ingresses before destroying; cross-check **ARNs, tags, and cloud resource IDs** after deletion. Never arbitrarily delete shared VPCs, IAM roles, security groups, or Route 53 zones.

### 6.2. Google Kubernetes Engine (GKE)

A GKE lab may involve:

- Cluster, node pools, or compute managed by Autopilot/Standard.
- Persistent Disks, snapshots, Filestore, and object storage.
- External/internal forwarding rules, load balancers, backend services, network endpoint groups (NEGs).
- Static external IPs, VPC/subnets, Cloud NAT, Cloud Router, firewall rules.
- Cloud Logging/Monitoring, Cloud DNS, service accounts, and IAM bindings.

~~~bash
# Read-only: verify account, project, and cluster.
gcloud auth list
gcloud config get-value project
gcloud container clusters list --project "$PROJECT"
gcloud container clusters describe "$CLUSTER" --region "$REGION" --project "$PROJECT"

# Example if cluster is actually regional:
# gcloud container clusters delete "$CLUSTER" --region "$REGION" --project "$PROJECT"

# If zonal, use --zone ZONE instead of --region REGION.
~~~

GKE differs between **zonal/regional** clusters and LB/networking configuration modes. After the cluster disappears, still cross-check disks/snapshots, IPs, forwarding rules/NEGs, logs, DNS, and resources provisioned by Terraform or separate integrations.

### 6.3. Azure Kubernetes Service (AKS)

An AKS lab may involve:

- Managed cluster, node pools/VM Scale Sets, and managed disks.
- Load balancers, public IPs, Network Security Groups, NICs, route tables.
- VNet/subnets, NAT, private DNS zones, and identity/RBAC resources.
- Log Analytics/Container Insights, registries, and snapshots/backups.

AKS may use a platform-managed **node resource group**, separate from the resource group holding the primary cluster resource. However, a resource residing inside the node resource group **is not enough** by itself to decide it can be deleted.

~~~bash
# Read-only: verify subscription, resource group, and cluster name.
az account show
az aks list --output table
az aks show --resource-group "$RESOURCE_GROUP" --name "$CLUSTER"

# Example only when certain cluster belongs to the lab and cleanup plan is ready:
# az aks delete --resource-group "$RESOURCE_GROUP" --name "$CLUSTER" --yes
~~~

Never use `az group delete` to "clean up AKS" if the resource group holds **any** shared or non-lab resources. Inspect the node resource group, disks, public IPs, load balancers, VNet/subnets, and remaining log workspaces as well.

### 6.4. Commonly Forgotten Cloud Resources

| Resource | Signs of Leftovers | What to Confirm Before Deleting |
| --- | --- | --- |
| **Block disk / managed disk** | Disk still exists, unattached yet incurring charges | Which PVC/PV owned it; `reclaimPolicy`; is data recovery needed? |
| **Snapshot/backup** | Storage or retention costs keep accumulating | Lab snapshot or mandatory retained backup? |
| **Load balancer / public IP** | Hourly charges or unassociated IP | Resource ID, Service/Ingress owner, whether DNS points to it |
| **NAT Gateway / router** | Hourly, traffic, or IP charges | Dedicated lab resource or shared VPC/VNet? |
| **Log/metric workspace** | Stored/ingested data still billed | Retention and audit constraints; shared with other systems? |
| **DNS zone/record** | Stale records still pointing to dead IPs | Delete only lab records, never shared zones |
| **Registry / images** | Image repository remains with storage fees | Registries are often shared; delete only lab-specific images/tags when authorized |
| **IAM role/service account** | Identities/grants remain after cluster deletion | Shared by other apps? Least privilege |
| **VPC/VNet/subnets** | Network remains after cluster deletion | Any other cluster/service attached? |
| **Separately IaC-created resources** | Still present in Terraform/Pulumi state | Must be resolved via the owning stack/owner |

**Important:** Not every remaining resource is a mistake. Snapshots kept for recovery, shared VPCs, or retention-bound logs may be **intentional exceptions**. Mark them clearly as `RETAINED` with a reason.

## 7. With Terraform, Pulumi, Helm, and GitOps: Who Is the Source of Truth?

### 7.1. Clusters Managed by Terraform

Terraform holds **state** describing managed infrastructure objects. If a cluster was created with Terraform, manually deleting it via console/CLI can cause state **drift from reality**, break dependencies, or make redeployment difficult.

General workflow:

1. Verify **workspace**, state backend, credentials, variables, and cloud project/account; avoid acting on a production workspace.
2. Verify Kubernetes resources managed by Kubernetes/Helm providers are reclaimed and **cloud/CSI controllers** remain active long enough to process finalizers.
3. Generate a reviewable **destroy plan**; check every resource in the plan against the lab list.
4. Once approved under the appropriate infrastructure workflow, apply the exact reviewed plan.
5. Check Terraform state and **actual cloud inventory** after destruction.

Example commands illustrating how to **inspect the plan**:

~~~bash
# Only inside the lab's Terraform stack directory, with the right workspace/credentials.
terraform workspace show
terraform state list

# Preview the destroy plan. This does not delete resources yet,
# though it may require read permissions from providers.
terraform plan -destroy -out=lab-destroy.tfplan

# Only after the plan is verified and approved:
# terraform apply lab-destroy.tfplan
~~~

Never run `terraform destroy -auto-approve` on an unverified stack. Nor should you delete the state file to "delete the cluster": **deleting state only erases management tracking**, while cloud resources can keep running and charging.

If Terraform manages both the cluster and Kubernetes objects, destroying the cluster directly first can prevent the Kubernetes provider from reaching the API to delete dependent resources. Teardown ordering must be designed in the **dependency graph/stack split** so controllers and the API stay available until cleanup completes.

### 7.2. Helm Is a Package Manager, Not the Whole Infrastructure

`helm uninstall` removes release-managed resources, yet:

- Does not delete the cluster or nodes.
- May **retain** resources marked to be kept, such as PVCs, depending on chart/annotations and policies.
- Cloud resources are processed asynchronously by controllers and need verification.
- Secrets or CRDs are not always removed intuitively (for instance, CRDs installed from `crds/` are not automatically deleted on uninstall).

~~~bash
# Observe:
helm list -A

# Example only when the release belongs to the verified lab namespace:
# helm uninstall demo-release -n lab-demo
~~~

Do not rely solely on a successful Helm uninstall message to conclude disks, LBs, and the cluster are gone.

### 7.3. GitOps and Desired State

If Argo CD/Flux syncs a Git repository, deleting via `kubectl` can cause resources to **reappear**. Modify desired configuration **in the right branch, Application/Kustomization, or lab scope**, so the tool stops creating resources. Only then execute cleanup steps. Never shut down a GitOps controller shared across multiple clusters just to clean up one practice app.

### 7.4. Manually Created Resources Outside IaC

A cloud load balancer or disk created manually may not exist in Terraform state. Do not arbitrarily add/remove resources from state to tidy up cleanup. First identify **who owns it**, why it was created, and where it is used; then record the reclamation decision in the same teardown log.

## 8. Why Do Resources Remain Even After a Cluster Is Deleted?

### 8.1. PV Reclaim Policy: Delete and Retain

A **PVC** requests storage. Once bound, it pairs with a **PV** and an underlying backend such as a cloud disk. A PV has `persistentVolumeReclaimPolicy`, with two common values:

| Value | Meaning When Releasing PV/PVC | Teardown Consequence |
| --- | --- | --- |
| `Delete` | Provisioner/controller attempts to delete the PV and storage backend per driver semantics | Must ensure the controller is alive, authorized, and finished deleting |
| `Retain` | Keeps the PV/backend for manual administrator handling per process | Data/disk may remain and continue incurring charges |

For dynamically provisioned volumes, the StorageClass usually sets the reclaim policy at provisioning time. However, the effective policy must be **read from the existing PV**, because it may have been edited or follow driver-specific rules.

**`Delete` is a reclamation intent, not proof cloud deletion has finished.** If the CSI provisioner is stopped, lacks permissions, or hits a cloud API error, storage may remain. Conversely, deleting a PVC in a real system can cause data loss; never delete a PVC as a "test" without verifying backups.

### 8.2. Finalizers: Ensuring Cleanup Before Objects Disappear

Some objects carry `metadata.finalizers`. When deletion is requested, the API sets `deletionTimestamp` and keeps the object terminating until the responsible controller **completes its work** and removes the finalizer.

Examples:

- A `LoadBalancer` Service waits for the controller to reclaim associated infrastructure.
- PVCs/PVs have finalizers protecting data or waiting for backend deletion.
- A Namespace stays `Terminating` because resource types or finalizers remain unprocessed.

~~~bash
# Inspect finalizers and status; do not edit them hastily in the lab.
kubectl --context "$CTX" get namespace lab-demo -o yaml
kubectl --context "$CTX" describe namespace lab-demo
kubectl --context "$CTX" get svc -n lab-demo -o yaml
kubectl --context "$CTX" get pvc -n lab-demo -o yaml
kubectl --context "$CTX" get pv -o yaml
~~~

**Never force-remove finalizers as a default workaround.** Making an object vanish from the API without running cleanup can leave orphaned LBs/volumes, lose ownership tracking, or make data recovery difficult. If stuck:

1. Identify the exact object and relevant finalizer/controller.
2. Read Events/logs of the controller or CSI and any permission/cloud API errors.
3. Fix dependencies and restore the controller if possible so it completes cleanly.
4. Use manual intervention approved by the provider/operations team only after inventorying external resources and planning follow-up handling.

### 8.3. Controller Deleted Before Cleanup

Destroying the control plane or removing Ingress/CSI controllers too early leaves controllers unable to process deletion events. Cloud resources may persist even though the Kubernetes API can no longer be queried.

The solution is **proper ordering**: explicitly reclaim LB/disk-creating resources while controllers are healthy, confirm cleanup finishes, and only then tear down the cluster. For clusters provisioned by tools with their own dependency logic, follow that tool's workflow and verify results on the provider side.

### 8.4. Difference Between "Deleted" and "No Longer Visible"

These are three separate states:

1. **Kubernetes object gone** from `kubectl get`.
2. **Cloud resource gone** in the provider's inventory for that account/region.
3. **Charges stop accruing** once billing data has had enough time to update.

Achieving (1) alone **does not imply** (2) or (3). Verify all three within what your environment lets you observe.

## 9. Checking for Leftover Resources After Cluster Deletion

After teardown, do not expect `kubectl` to reach the deleted cluster. Use the underlying platform's own tools to check the IDs recorded in your baseline.

### 9.1. Inspecting Local Docker and VM Drivers

~~~bash
# Read-only - applies to kind/k3d or minikube with Docker driver.
docker ps -a
docker network ls
docker volume ls
docker images

# Local cluster tools:
kind get clusters
k3d cluster list
minikube profile list
~~~

Match which containers/networks/volumes **belonged to the deleted cluster**, using labels or previously recorded IDs. An unattached Docker volume may still hold another project's data; delete only after confirming it belongs to the lab and is no longer needed.

If minikube used a VM driver, inspect via the corresponding virtualization tool rather than checking Docker alone.

### 9.2. AWS: Read-Only Inventory

~~~bash
aws sts get-caller-identity
aws eks list-clusters --region "$REGION"

# List resource types that can leave charges in the region.
aws ec2 describe-volumes --region "$REGION"
aws ec2 describe-snapshots --owner-ids self --region "$REGION"
aws ec2 describe-addresses --region "$REGION"
aws ec2 describe-nat-gateways --region "$REGION"
aws elbv2 describe-load-balancers --region "$REGION"
aws ec2 describe-instances --region "$REGION"
~~~

These commands can return **many resources unrelated to the lab**. Never delete from a raw list. Filter/match by cluster ID, stack tags, ARNs, VPC/subnets, and creation time. For EKS, resources may also exist in other regions if the lab created anything outside the expected region.

### 9.3. GCP: Read-Only Inventory

~~~bash
gcloud auth list
gcloud config get-value project
gcloud container clusters list --project "$PROJECT"
gcloud compute disks list --project "$PROJECT"
gcloud compute snapshots list --project "$PROJECT"
gcloud compute addresses list --project "$PROJECT"
gcloud compute forwarding-rules list --project "$PROJECT"
gcloud compute instances list --project "$PROJECT"
~~~

Resources may reside in different **zonal, regional, or global scopes**; check all relevant types and scopes. A load balancer may comprise multiple linked resources such as forwarding rules, backend services, NEGs, health checks, and static addresses. Never delete backend services/health checks simply because a cluster is gone if multiple systems share them.

### 9.4. Azure: Read-Only Inventory

~~~bash
az account show
az aks list --output table
az resource list --resource-group "$RESOURCE_GROUP" --output table
az disk list --output table
az network public-ip list --output table
az network lb list --output table
~~~

After deleting AKS, you may also need to check the associated **node resource group** if you recorded its name beforehand. Subscription-wide listing commands can display resources from other systems; match tags/IDs/resource groups and ownership before any deletion.

### 9.5. DNS, Registries, Logs, Secrets, and Client Configs

Do not overlook less obvious resources:

- **DNS:** A/CNAME/TXT records pointing to old IPs/LBs; both manually managed DNS and external-dns.
- **Logs/metrics:** log groups, workspaces, and retention policies; charges can continue while data is retained.
- **Registries:** Docker image caches, registry servers, or cloud-hosted images; most are not deleted with the cluster.
- **Credentials/IAM:** kubeconfig contexts, tokens, cloud service-account identities, and CI cluster-creation secrets.
- **Automation pipelines:** scheduled jobs or stacks capable of re-provisioning the cluster.

After confirming the cluster is deleted, you **may** clean up that cluster's kubeconfig context:

~~~bash
kubectl config get-contexts

# Example - only when certain the old context is no longer needed:
# kubectl config delete-context kind-lab-k8s
~~~

Deleting a context only cleans configuration on the user's machine; **it does not delete clusters in the cloud**. Never delete contexts or credentials belonging to other clusters.

## 10. Evaluating Results with Before/After Evidence

A clear verification record should have columns for resource ID, before state, after state, and evidence:

| Resource | Before Teardown | Expected After Teardown | Evidence |
| --- | --- | --- | --- |
| Cluster `lab-k8s` | `ACTIVE/RUNNING` | Absent from cluster list | CLI/console in right account and region |
| Worker VMs / node group | 2 lab nodes | No lab instances/node groups remain | Provider compute inventory |
| Service LB `lb-...` | Attached to Service | Deleted, no lab listeners/target groups remain | Provider LB inventory |
| Disk `vol-...` | Bound to PVC | Deleted if lab-only **or explicitly marked RETAINED** | Provider disk inventory |
| Snapshot `snap-...` | Copy present | RETAINED if needed for recovery, with retention deadline | Snapshot inventory + decision |
| Public IP `ip-...` | Allocated | Released if lab-owned and unshared | Provider IP inventory |
| NAT/VPC/subnets | In use | Deleted if lab-dedicated; kept if shared | Network inventory + owner |
| Terraform stack | Managed resources exist | State reflects post-destroy status | Plan/state + provider |
| Billing | Accruing lab charges | No new usage after data lag | Cost explorer/billing by resource/tag |

**Mark `RETAINED` intentionally** for resources that must be kept. Successful teardown does not necessarily mean "everything equals 0"; it means no **unintended resources** remain and the cost of anything kept is known.

### 10.1. Accounting for Provider Latency

- Some deletion APIs are asynchronous: delete calls return **request accepted**, while resources may remain `deleting` for several minutes.
- Billing usually has update latency; you cannot conclude zero cost solely from a dashboard right after deletion.
- DNS TTLs and caches can keep domains resolving to old IPs temporarily.
- Logs/metrics have independent retention and may hold data after the cluster disappears.

Therefore re-verify after provider async deletion completes and at the appropriate billing refresh cycle per operational procedures.

### 10.2. Completion Indicators

A lab session can be marked complete when:

1. The exact cluster has disappeared from its management tool's list.
2. Every inventoried resource is classified as **DELETED / RETAINED / SHARED**, with no `UNKNOWN`.
3. No workloads/VMs/LBs/disks/IPs/NATs are accruing unexpected costs.
4. Retained resources have a clear owner, expiration, and purpose.
5. IaC/GitOps/CI will no longer automatically recreate the lab cluster.
6. Verification evidence is saved and pending billing items are noted for follow-up.

## 11. Common Scenarios and How to Handle Them

### Scenario A — Cluster Deleted Yet Load Balancer Still Remains

**Symptom:** `kind`/cloud dashboard shows no cluster, yet the cloud console still shows an LB with a related name or tag.

**Analysis:** The Service/Ingress controller may not have received/finished deletion before the control plane vanished. Some LBs may also have been created separately by Terraform.

**Handling:** trace ownership by ID/tag and IaC config, matching against inventoried Services/Ingresses. If the LB definitely belongs to the lab, remove it via the **owning tool** and verify listeners, target/backend groups, and associated public IPs are removed. Never delete an LB solely by name prefix if it might be shared.

### Scenario B — PVC Deleted Yet Disk Still Incurs Charges

**Symptom:** PVC/PV are gone from the API, while a cloud disk remains in `available`/`unattached` state.

**Analysis:** The PV may have had `Retain`; the CSI controller may have failed during reclamation; or the disk was attached outside IaC.

**Handling:** check baseline PV `reclaimPolicy`, volume handle, backups/snapshots, and owner. If data must be kept, mark `RETAINED`. If confirmed lab-only and unneeded, reclaim via the owner after verifying the ID, avoiding accidental deletion of disks holding other app data.

### Scenario C — Namespace Stuck in `Terminating`

**Symptom:** namespace deletion was requested yet never completes.

**Analysis:** resources with finalizers remain, an API resource type is unresponsive, or a controller cannot finish cleanup.

**Handling:** run `kubectl describe ns`, list resources in the namespace, read finalizers/Events, and check controllers and cloud APIs. Restore the controller/permissions if possible. **Do not force-finalize the namespace immediately**, as that can orphan cloud resources and lose resource tracking.

### Scenario D — Cluster Deleted via Console Yet Terraform Still Wants to Change Things

**Symptom:** Terraform state still holds resources; the next plan wants to recreate them or throws dependency errors.

**Analysis:** manual action drifted from the source of truth. Cloud resources might also remain.

**Handling:** pause automation and verify owner/state/workspace; return infrastructure to proper management via IaC workflows. Never recklessly edit/delete state just to clean up output. When state adjustments are required, follow runbooks and verify IDs against the provider.

### Scenario E — minikube Deleted Yet Disk Remains Full

**Symptom:** `minikube profile list` shows no lab profile, yet the development machine's disk has not freed significant space.

**Analysis:** Docker image caches, local bind mounts, VM disks, separate registries, or build artifacts remain outside the profile.

**Handling:** check storage/disk per driver, image/container/volume lists with labels/IDs, identify lab-owned items, and clean selectively. Do not run machine-wide prunes on a host holding other projects.

### Scenario F — Cluster Deleted Yet Billing Keeps Rising

**Symptom:** cluster is gone, yet cost reports still show charges.

**Analysis:** billing may reflect reporting delay, prior traffic charges, or independent resources (disks, NAT, LBs, IPs, snapshots, logs) still running.

**Handling:** inspect billing line items by service, resource ID, tags, and time range; cross-check inventory in the right region/account. Only after confirming no resources remain and billing data has updated should you conclude cleanup succeeded.

## 12. Case Study: Ending an EKS Lab with an API and PostgreSQL

A group of learners created EKS using an infrastructure tool and deployed:

- Deployment `web-api` with three replicas and a `ClusterIP` Service.
- An Ingress with a public load balancer.
- A test PostgreSQL instance using a StatefulSet and EBS-backed PVC.
- A NAT Gateway for private subnets; logs shipped to CloudWatch.

**Goal:** delete the entire lab while **keeping the database snapshot for 7 days** for review; the lab VPC is dedicated, whereas the DNS zone is **shared**.

| Step | Action | Result to Verify |
| --- | --- | --- |
| 1 | Check account/region/cluster ID and IaC owner | Only lab resources are in scope |
| 2 | Stop GitOps/CI that might recreate the cluster and back up PostgreSQL | No reconciliation loops recreating items; backup readable/restorable |
| 3 | Record IDs for Ingress LB, EBS PV, NAT, VMs, VPC, log group | Complete baseline recorded |
| 4 | Reclaim Ingress/LB Service and PVC per ownership workflow while controllers are active | LB and disk cleaned or documented as exceptions |
| 5 | Destroy cluster and nodes via IaC/provisioning tool | EKS and compute gone |
| 6 | Reclaim lab NAT and VPC once dependencies are clear | No lab network resources remain |
| 7 | Keep only the exact snapshot ID; keep the shared DNS zone intact | Snapshot = `RETAINED` with deadline; DNS zone = `SHARED` |
| 8 | Cross-check billing and save evidence | No unexplained charges |

In this case, **success is not deleting the DNS zone or the snapshot**: the snapshot is an asset to keep temporarily, and the DNS zone belongs to other systems. Safe execution ensures every resource list entry carries accurate ownership.

### 12.1. What Happens If the Order Changes?

If the group deletes the EKS/control plane **before** Ingress/CSI processes deletions, controllers can no longer receive requests and clear finalizers. Cleanup then shifts to cloud APIs and IaC procedures, which is more complex and error-prone. Deleting snapshots before verifying backups can cause permanent data loss.

### 12.2. Why Not Just Run One Destroy Command?

A single IaC command can manage many resources, yet is reliable only when **state is complete, dependencies are accurate, the provider has permissions, and no resources were created outside IaC**. No system automatically infers all manual or shared resources. Thus **inventory and verification** remain mandatory.

## 13. Controlled Practice Exercises

### Exercise 1 — Resource Classification

A local kind cluster has three Docker node containers, a Docker registry shared across projects, and a source code directory bind-mounted into a Pod. After `kind delete cluster`, what should you check? Should you delete the registry and source code?

**Answer hint:** Check `kind get clusters`, Docker containers/networks/volumes, host mount data, and image cache. **Do not delete** the shared registry/source code because they are shared or live outside the cluster lifecycle.

### Exercise 2 — Distinguishing Namespace Deletion from Cluster Deletion

You delete namespace `lab-demo`, then `kubectl get nodes` still shows three nodes and the cloud console still shows another load balancer. Is this a Kubernetes bug?

**Answer hint:** Not necessarily. Deleting a namespace **does not delete the cluster/nodes** and does not touch resources outside the namespace or shared infrastructure. Determine whether that load balancer belonged to the lab namespace, another resource, or an external system.

### Exercise 3 — Handling a PVC with `Retain`

PV `data-01` uses EBS with `persistentVolumeReclaimPolicy: Retain`. The namespace was deleted, yet the EBS volume remains. What should you do?

**Answer hint:** Cross-check the volume ID and data to preserve. If kept for lessons/backups, mark `RETAINED`. If confirmed lab-only and no longer needed, reclaim via the owner/cloud per procedure. Never delete a disk before verifying backups and ownership.

### Exercise 4 — Service with a Finalizer

A namespace is `Terminating` while a `LoadBalancer` Service still has a finalizer. A teammate suggests force-removing the finalizer right away to "make it clean." How do you respond?

**Answer hint:** The finalizer may be guarding cloud LB deletion. Stripping the finalizer does not guarantee the LB is deleted and easily leaves orphaned resources. Inspect Events, controller logs, cloud/API permissions, and LB ID; only intervene manually after resolving ownership and following a runbook.

### Exercise 5 — Billing After Teardown

The managed cluster is gone, yet the cloud still bills for a NAT Gateway, snapshots, and a public IP. How do you know which charges need action?

**Answer hint:** Match IDs/tags/account/region against your baseline; the NAT Gateway and public IP may be leftover lab resources or shared; snapshots may be intentionally retained. Account for billing delay and reclaim only unneeded lab-owned resources.

### Exercise 6 — IaC and Manual Actions

Terraform created a cluster and node group. A learner deleted the cluster via the cloud console without running Terraform. What are the consequences and remediation?

**Answer hint:** Terraform state can drift from reality; dependencies/leftover resources may be missed or recreated. Verify workspace/state and cloud inventory, resolve drift via Terraform workflows, and then verify remaining resources.

## 14. End-of-Session Checklist

Use this list for a **practice cluster you own**:

- [ ] Identified cluster name/ID, context, account/project/subscription, region/zone, and owner.
- [ ] Identified cluster provisioning tool and IaC/GitOps/CI status.
- [ ] Inventoried workloads, Services, Ingress/Gateways, PVCs/PVs, snapshots, and related infrastructure resources.
- [ ] Checked data to retain, backups, restore tests where appropriate, and retention policies.
- [ ] Identified **SHARED** resources to keep intact.
- [ ] Reclaimed LB/disk-creating objects while controllers needed for cleanup were still active.
- [ ] Verified no resources are stuck in `Terminating` or with unprocessed finalizers.
- [ ] Deleted the cluster using the exact tool/provisioner/IaC used to create it.
- [ ] Checked nodes/VMs, LBs, disks, snapshots, IPs, NAT, DNS, VPC/VNet, logs, and registries in the right account/region.
- [ ] Classified every resource as `DELETED`, `RETAINED`, or `SHARED` and recorded evidence.
- [ ] Confirmed no automated jobs can recreate lab resources.
- [ ] Checked billing after billing refresh intervals and noted items to monitor.

## 15. Key Takeaways

Kubernetes manages **desired state of workloads**, whereas infrastructure resources can be managed across multiple systems. Therefore, **deleting Pods**, **deleting a namespace**, **deleting a cluster**, and **reclaiming cloud/local resources** are four distinct tasks, even within one workflow.

A reliable teardown always follows the chain: **verify the right target → inventory and protect data → let controllers reclaim dependencies → destroy the cluster via its managing source → cross-check real resources → inspect costs and save evidence**. The single most important rule is to act only on resources with verified **ownership and scope**, protect data that must be kept, avoid breaking shared infrastructure, and never treat a deletion command returning success as proof the entire cluster has been cleaned up.
