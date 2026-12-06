# Choosing kind, minikube, or a Managed Cluster Based on Learning Goals

## 1. Why Choose a Kubernetes Environment Before Practicing?

Kubernetes orchestrates applications based on **desired state**: operators declare replica counts, images, resources, network configurations, and storage; controllers continuously observe the actual state and reconcile it toward the declaration. You can learn this core functionality on a laptop, but not every environment simulates cloud infrastructure components.

In the **Cluster Setup** chapter, choosing an environment is a decision about **learning objectives, available resources, and similarity to an operational environment**, not merely picking the fastest installation tool. This lesson helps you choose among:

- **kind** (*Kubernetes IN Docker*): runs Kubernetes nodes as containers, convenient for creating/deleting clusters, testing manifests, and experimenting with multiple nodes.
- **minikube**: provides a local Kubernetes environment to explore clusters, addons, and operational workflows with `kubectl`.
- **Managed clusters** (*managed Kubernetes*), such as Amazon EKS, Azure AKS, or Google GKE: the cloud provider manages part or most of the control plane; learners work with real cloud identities, networking, resources, and services.

After this lesson, you should be able to explain why a lab fits the chosen environment; build a cluster appropriate for your available resources; deploy, update, monitor, and clean up workloads safely; and recognize the limitations of local labs when studying networking, storage, scheduling, RBAC, and autoscaling.

## 2. Distinguishing Shared Kubernetes Parts from Environment-Dependent Parts

Every environment has a Kubernetes API for `kubectl` to send requests, a scheduler to select nodes for Pods, and controllers to maintain desired state. Objects such as `Pod`, `Deployment`, `Service`, `ConfigMap`, `Secret`, and `RoleBinding` still use the corresponding Kubernetes APIs.

The differences mainly lie in **where and how nodes run**, **network traffic paths**, **provisioning of external resources outside the cluster**, **identity/access integration**, and **cost**.

```mermaid
flowchart TD
    A[Choose practice goal] --> B{Need real cloud infrastructure integration?}
    B -->|Yes| C[Managed Kubernetes cluster]
    B -->|No| D{Prefer fast reproducible labs, CI, or multiple nodes?}
    D -->|Yes| E[kind]
    D -->|No| F[minikube]
    E --> G[Practice API, workloads, scheduling]
    F --> H[Practice interactively, addons, local networking]
    C --> I[Practice IAM, load balancers, storage, cloud operations]
```

This diagram is a starting point, not a rigid rule: kind can run addons; minikube can also run multiple nodes; and many operational concepts can be learned effectively on all three environments.

| Criterion | kind | minikube | Managed Cluster |
| --- | --- | --- | --- |
| Cluster underlying infrastructure | Containers on a personal machine/CI | Virtual machine or container, depending on driver | Cloud provider infrastructure |
| Best suited for | Manifest testing, reproducible labs, multi-node experiments | Interactive learning on a laptop, trying addons, debugging | Learning cloud integration and near-realistic operational workflows |
| Environment creation/deletion | Fast and easy to automate | Convenient via profiles and CLI | Requires configuring accounts, networking, permissions, and resources |
| Networking and `LoadBalancer` | Requires extra configuration to simulate ingress/LB | Includes utilities and addons for local access | Integrated LB, DNS, gateway/VPC depending on platform |
| Storage | Mainly for testing; depends on additional provisioners | Has storage mechanisms/addons for local labs | Usually integrates CSI and cloud disk/file services |
| Identity and RBAC | Can test Kubernetes RBAC | Can test Kubernetes RBAC | Also includes IAM/workload identity and cloud policies |
| Autoscaling | Can learn HPA if metrics is installed; adding real nodes does not autoscale like cloud | Can learn HPA with metrics addon; node scaling is locally constrained | Can learn HPA together with node autoscaling when configured properly |
| Resources and cost | Uses CPU/RAM/disk of the host machine | Uses CPU/RAM/disk of the host machine | May incur charges for cluster, machines, disks, LBs, IPs, traffic, etc. |
| Typical limitations | Networking and storage do not behave like cloud by default | Driver/addons and laptop resources affect experience | Cost, provisioning time, and access permissions increase complexity |

**Common pitfall:** A `Service` with `type: LoadBalancer` is a request to an infrastructure integration mechanism. On kind or minikube, do not assume an external IP address will be assigned as in the cloud. On a managed cluster, LB provisioning also depends on controllers, subnets, quotas, and configuration permissions.

## 3. Choosing an Environment by Target Competency

| What You Want to Learn or Verify | Where to Start? | Why? | When to Expand? |
| --- | --- | --- | --- |
| Writing YAML, `kubectl apply`, Deployment/Service, rolling updates, fixing Pods | **kind** or **minikube** | Same Kubernetes API; easy to start over | Only need cloud when a lesson requires platform integration |
| Running multiple nodes to observe scheduler, node affinity, taint/toleration | **Multi-node kind** | Creates repeatable node topologies easily | Move to cloud to observe real machine types, zones, and autoscaler |
| Using addons, dashboard, ingress, and metrics in a personal lab | **minikube** | Has CLI managing profiles and addons for learning | Use cloud to see ingress/LB/metrics in a real operational system |
| Learning `PersistentVolumeClaim`, StorageClass, volume mounts | **minikube** or kind with a suitable provisioner | Understand PVC/PV before attaching to storage services | Use a managed cluster to test CSI, disk attach, topology, and durability |
| Learning `Role`, `ClusterRole`, `RoleBinding`, `ServiceAccount` | **kind** or **minikube** | RBAC is a core Kubernetes feature | Use a managed cluster to learn IAM, workload identity, and cloud authorization |
| Pod CPU/metrics-based HPA | **minikube** with metrics-server or kind with metrics-server | Observe HPA without paying cloud fees | Use cloud to distinguish HPA from node scaling |
| Node pools, node autoscaling, multiple availability zones, cloud LB/DNS, cloud security policies | **Managed cluster** | These factors depend on real infrastructure | Should use an isolated account/lab, budget, and cleanup workflow |
| Running Kubernetes tests in CI | **kind** | Easy to spin up and tear down per run | If cloud integration tests are needed, create a dedicated cloud environment |

A sensible path for beginners is **kind → minikube (when interactive addons are needed) → managed cluster (when goals require cloud)**. You do not have to master all three before creating a Deployment or Service; pick the fewest tools that meet your current goal.

## 4. Prerequisites and General Safety Principles

Before creating a cluster:

1. Install `kubectl` compatible with the cluster's API server version. For local environments, also install kind and a compatible container runtime, or minikube and the chosen driver. Verify that Docker/Podman or the virtualization provider actually works.
2. Reserve enough CPU, RAM, and disk space for nodes, images, and workloads; multi-node labs require more resources than single-node labs.
3. If using the cloud, ensure you have an account, permissions to create clusters/nodes/networks, quotas, and a testing budget; prepare a resource teardown plan for after the lab.
4. List contexts before any write operation to avoid targeting the wrong cluster, especially when `kubeconfig` also holds a production context:

   ```bash
   kubectl config get-contexts
   kubectl config current-context
   ```

5. In hands-on labs, commands that mutate the cluster will explicitly specify `--context`. Replace the context name with the value **you just verified** on your machine. Never commit kubeconfigs, tokens, cloud keys, or real Secrets to a source repository.

> `kubectl config use-context` changes the default context for subsequent commands. When managing multiple clusters, prefer `kubectl --context CONTEXT_NAME ...` to make the target explicit.

## 5. Lab A — kind: Multi-Node Cluster for Learning Workloads and Scheduling

### When to Use?

Choose kind when you want a predictable, reproducible environment, to test YAML in CI, or to see how Kubernetes places Pods across different nodes without needing a separate VM per node. kind nodes are actually containers simulating Kubernetes nodes; therefore you can observe the scheduler and controllers, but you cannot extrapolate production server performance or availability characteristics from them.

### Creating the Cluster

Create `kind-cluster.yaml` for **your own lab**:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

Once the container runtime and kind are working:

```bash
kind create cluster --name k8s-lab --config kind-cluster.yaml
kind get clusters
kubectl config get-contexts
kubectl --context kind-k8s-lab get nodes -o wide
kubectl --context kind-k8s-lab get pods -A
```

The expected result is context `kind-k8s-lab`, three nodes (one control-plane and two workers) transitioning to `Ready` once initialization finishes, and system Pods appearing in namespaces such as `kube-system`. If RAM/CPU is tight, create a cluster with fewer nodes first and increase nodes when the machine has sufficient capacity.

### Observing Scheduling

After deploying the manifest from section 8, run:

```bash
kubectl --context kind-k8s-lab -n k8s-lab get pods -o wide
kubectl --context kind-k8s-lab describe nodes
kubectl --context kind-k8s-lab -n k8s-lab describe deployment web
```

Answer: Which Pod is on which node? What conditions does the scheduler check to accept or reject a node? Try increasing replicas in the manifest from `2` to `3`, reapply, and check Pod distribution. **Do not assume three replicas will land on three separate nodes**: the scheduler also evaluates resources, affinity, taints, and other constraints; if strict spreading is required, declare an appropriate scheduling policy.

Finish the kind lab:

```bash
kind delete cluster --name k8s-lab
```

This deletes the kind cluster with the exact specified name; verify beforehand if multiple labs exist on the machine.

## 6. Lab B — minikube: Exploring Addons and Cluster Operations on a Laptop

### When to Use?

Choose minikube when you want to launch a local cluster via one CLI, interact with addons such as `metrics-server` or ingress, and observe networking/Service access from a personal machine. minikube supports multiple drivers; IP, networking, and multi-node behavior can vary across operating systems and drivers.

Example using the Docker driver, assuming Docker is running and host resources suffice for two nodes:

```bash
minikube start --profile k8s-lab --driver=docker --nodes=2
minikube -p k8s-lab status
kubectl config get-contexts
kubectl --context k8s-lab get nodes -o wide
```

If the driver or machine specs do not support multiple nodes reliably, reduce to `--nodes=1` to learn workloads and Services first. The context usually matches the profile name (`k8s-lab`), but **always check the actual output** instead of assuming.

To practice reading metrics:

```bash
minikube -p k8s-lab addons enable metrics-server
kubectl --context k8s-lab -n kube-system get deployment metrics-server
kubectl --context k8s-lab top nodes
```

`kubectl top` may not show metrics immediately after enabling the addon because metrics-server needs time to collect samples. Metrics-server is a common prerequisite when practicing resource-based HPA, but **enabling metrics-server does not automatically scale Deployments**: you still need appropriate resource configurations, a `HorizontalPodAutoscaler` object, and load generation.

To access the `ClusterIP` workload in section 8, use `kubectl port-forward` as on any environment. If you want to try minikube's Service access utility, first change `type: ClusterIP` in `web-demo.yaml` to `type: NodePort` and reapply the manifest to the right context; then run:

```bash
minikube -p k8s-lab service web --namespace k8s-lab --url
```

The URL address, lifetime of the forwarding process, and port-exposure behavior depend on the driver/OS. `minikube service` does not replace configuring the proper Service type. Do not treat the local URL as a public address reachable from the Internet.

Finish the minikube lab:

```bash
minikube delete --profile k8s-lab
```

## 7. Lab C — Managed Cluster: Learning Orchestration Tied to Cloud Infrastructure

### When to Use?

Move to a managed cluster if the lesson genuinely requires observing **node pools, availability zones, cloud LoadBalancer provisioning, CSI storage, RBAC combined with IAM, workload identity permissions, or node autoscaling**. The Kubernetes API remains familiar, but the cluster depends on provider accounts, networking, drivers, and policies.

A controlled lab workflow:

1. Create an isolated test environment in the appropriate account/project/subscription. Choose region, VPC/VNet, subnets, access permissions, and node pool configuration following **current provider and version-specific** guidance.
2. Use a small node pool, apply least-privilege permissions, configure labels, and set cost/quota limits if supported by the account. Do not assume the control plane, public IPs, LBs, or disks are free.
3. Obtain cluster access configuration via the platform's official mechanism, and check context and permissions before deploying:

   ```bash
   kubectl config get-contexts
   kubectl --context <managed-context> cluster-info
   kubectl --context <managed-context> get nodes -o wide
   kubectl --context <managed-context> auth can-i create deployments -n default
   ```

4. Apply the manifest in section 8 to a dedicated namespace on the **lab cluster**. Verify a `ClusterIP` `Service` first; only create `LoadBalancer`/Ingress, PVCs, or HPA when that is the lesson's goal.
5. Record findings: which pool/zone each node belongs to, who has access, what infrastructure is provisioned when requesting an LB or PVC, which autoscaling expands Pods, and which autoscaling adds nodes.
6. Delete workloads and any generated cloud resources; then delete the cluster via the provider/IaC workflow. Check afterward for leftover disks, LBs, IPs, NAT, logging, and network resources to avoid ongoing charges.

Cluster creation commands, parameters, and billing models differ across EKS, AKS, and GKE, and even across cluster/node-pool modes of the same provider. Therefore **do not use one generic hypothetical cloud command for all three**; provisioning practice must follow the chosen platform's documentation.

## 8. Common Practice: One Manifest, Multiple Environments

The key takeaway is that you can apply **the same Deployment and Service declaration** to any Kubernetes cluster when APIs, permissions, and resources meet the requirements. For example, save the content below as `web-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: k8s-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: k8s-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: k8s-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

In the example below, `kind-k8s-lab` is the kind context just created. For minikube, replace it with the verified context (usually `k8s-lab`); for a managed cluster, replace it with the context of the **approved test environment**.

```bash
kubectl --context kind-k8s-lab apply -f web-demo.yaml
kubectl --context kind-k8s-lab -n k8s-lab rollout status deployment/web
kubectl --context kind-k8s-lab -n k8s-lab get deployments,pods,services -o wide
kubectl --context kind-k8s-lab -n k8s-lab describe deployment web
kubectl --context kind-k8s-lab -n k8s-lab logs deployment/web --tail=20
kubectl --context kind-k8s-lab -n k8s-lab port-forward service/web 8080:80
```

While `port-forward` is running, access `http://localhost:8080` from the practice machine itself; use `Ctrl+C` to stop. `ClusterIP` is meant for internal cluster communication, and `port-forward` only opens a temporary tunnel for testing. It is not equivalent to a production ingress or public load balancer.

To see the controller maintain desired state, open another terminal and watch:

```bash
kubectl --context kind-k8s-lab -n k8s-lab get pods -w
```

In your own lab, delete **one** chosen `web` Pod:

```bash
kubectl --context kind-k8s-lab -n k8s-lab delete pod <web-pod-name>
```

The Deployment/ReplicaSet will create a replacement Pod to continue satisfying `replicas: 2`. When testing updates, edit `replicas` or the image in `web-demo.yaml` and run `kubectl apply` again, then inspect `rollout status`, `get replicasets`, and `describe deployment`. In real deployments, pin images by verified version/digest rather than relying on mutable tags like `stable-alpine`.

Clean up the workload and namespace after observing, on the **right lab context**:

```bash
kubectl --context kind-k8s-lab delete -f web-demo.yaml
```

Only delete the cluster using the commands in section 5 or 6 when no further labs need it. On the cloud, deleting manifests **does not guarantee** that all cloud resources outside Kubernetes have been reclaimed.

## 9. Common Errors and Root-Cause Identification

| Symptom | Check First | Remediation by Root Cause |
| --- | --- | --- |
| `kubectl` fails to connect to API server | `kubectl config get-contexts`, `cluster-info`, driver/cluster status | Select right context, confirm cluster is running; check network/VPN/cloud permissions |
| Node `NotReady`, Pod `Pending` | `get nodes`, `describe node`, `describe pod`, events | Check CPU/RAM, taints, requests, image, CNI, and node provisioning ability |
| Pod `ImagePullBackOff` | `describe pod` and Events | Check image name/tag, registry connectivity, image pull secret if required |
| `Service` unreachable | `get svc`, `get endpointslices`, Pod labels, Pod status | Distinguish `ClusterIP`, `NodePort`, `LoadBalancer`, `port-forward`; verify selector and target port |
| `kubectl top` reports missing metrics | `get deployment -n kube-system`, metrics-server status | Install/enable an appropriate metrics-server and wait for data; check metrics read permissions |
| HPA does not scale Pods or new Pods stay `Pending` | `describe hpa`, `top pods`, `describe pod`, node resources | HPA needs appropriate metrics/requests; adding Pods **does not automatically create nodes** without a node autoscaler |
| Cloud access returns `Forbidden` | `kubectl auth can-i ...`, principal/context info | Distinguish Kubernetes RBAC from cloud IAM/permissions; grant the right required permissions |
| Cluster deleted but costs are not zero | List of LBs, disks, IPs, gateways, logs, and network resources | Inventory and delete remaining resources via cloud management tools |

Useful observation commands when the root cause is unknown:

```bash
kubectl --context kind-k8s-lab -n k8s-lab get pods -o wide
kubectl --context kind-k8s-lab -n k8s-lab describe pods
kubectl --context kind-k8s-lab -n k8s-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context kind-k8s-lab -n k8s-lab logs deployment/web --tail=100
```

When practicing on minikube or a managed cluster, remember to change the context. Read **Events and status** before adding resources or bulk-deleting Pods; a Pod `Pending` due to an unbound PVC requires a different fix from a Pod `Pending` due to insufficient CPU.

## 10. Environment Decision Exercise

Choose the environment and justify your choice by **goals, capabilities to observe, and limitations**:

1. A team wants every CI run to spin up a fresh cluster, apply manifests, and delete everything after testing. **Recommendation:** kind; clusters can be defined via a config file and destroyed after the job.
2. You want to try the metrics-server addon, run `kubectl top`, and access a test app from your laptop. **Recommendation:** minikube; kind can also do this if you install and configure the corresponding components yourself.
3. You need to test workload IAM, cloud LB, zonal CSI disks, and node autoscaling. **Recommendation:** managed cluster; local environments cannot fully represent these integrations.
4. You want to demonstrate that the scheduler places Pods across multiple nodes and test taints/tolerations. **Recommendation:** multi-node kind; cloud costs are unnecessary yet.

**A lab meets requirements** when you can: (a) state clearly why you chose that cluster; (b) verify the right context and `Ready` nodes; (c) apply `web-demo.yaml` and access the application; (d) observe the controller recreate a Pod or roll out a replica change; (e) name one difference in networking, storage, RBAC, or autoscaling; and (f) clean up workloads/cluster/cloud resources within the lab scope.

### Key Takeaways

- **kind** suits short-lived, multi-node, and reproducible automated workflows.
- **minikube** is convenient for interactive personal practice and local addons.
- **Managed clusters** fit goals dependent on cloud integrations, identity security, node scaling, or near-production operations.
- Regardless of environment, the core habit remains **verify context → declare desired state → observe/troubleshoot → controlled cleanup**.
