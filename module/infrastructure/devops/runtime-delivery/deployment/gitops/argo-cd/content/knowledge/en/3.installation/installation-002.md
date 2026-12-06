# Preparing a Lab Cluster, Namespaces, and Access Tools

## Lesson Objectives

After this lesson, you will be able to prepare a clearly named Kubernetes lab environment, verify the context and installation permissions, create the Argo CD management namespace, check access tools, and identify required network paths before installing Argo CD components.

This lesson belongs to the **Installation** chapter of the `DEVOPS_ARGO_CD` module. The desired outcome is a ready foundation for hands-on Application, Helm/Kustomize, and GitOps labs. The commands below are guides for learners to run in their own environments; the primary examples use kind and Docker, with a cluster named `argocd-lab`.

## 1. Choosing a Lab Model Sufficient for the Goal

Initially, a single cluster can serve as both the place where Argo CD is installed and where test applications run. Separating namespaces distinguishes management components from workloads.

```mermaid
flowchart LR
    HOST[Workstation: kubectl, argocd CLI, browser] --> API[Lab Kubernetes API]
    subgraph LAB[Cluster argocd-lab]
        API --> NSARGO[Namespace argocd: where Argo CD will be installed]
        API --> NSAPP[Namespace demo-app: where applications will run]
    end
    NSARGO -->|After installation: reads configs| GIT[Lab Git repository]
    LAB -->|Pulls images as needed| REG[Container registry]
```

You only need to choose one suitable environment:

| Option | Suitable When | What to Prepare |
| --- | --- | --- |
| kind | You want a local cluster easy to recreate using containers | Container runtime and kind tool |
| minikube | You want a local environment with flexible driver/add-on options | Supported driver and machine resources |
| Desktop tool's local Kubernetes | You already have a working local environment | Verify context and version |
| Organization sandbox cluster | You need to practice inside a shared network or infrastructure | Granted permissions and clear resource boundaries |

You do not need to create every type of cluster. Steps from checking `kubectl` onward also apply to other sandboxes after substituting the proper context.

An initial lab can use a non-HA Argo CD installation. This is a choice for learning and evaluation; production setups require dedicated high-availability design and operations. [Argo CD Installation Types](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

## 2. Preparing Tools and Identifying Their Roles

| Tool | Role | Requirement Level in Lesson |
| --- | --- | --- |
| `kubectl` | Access Kubernetes API, create namespaces, and inspect resources | Required |
| kind | Create cluster for the example workflow | Required if choosing kind |
| Docker | Run node containers for the kind example | Required for kind/Docker workflow |
| `argocd` CLI | Access Argo CD API after installing the server | Prepare in advance for upcoming lessons |
| Browser | Access the Argo CD UI | Needed for UI labs |
| Git | Manage configs and inspect sources locally | Needed for local repository tasks |
| Helm/Kustomize | Render or inspect configs locally | Install when reaching those lessons |

Install binaries matching your OS and CPU architecture from official sources, place them in `PATH`, and open a new terminal if you just modified `PATH`. Kubernetes documentation provides separate instructions for Windows, macOS, and Linux. [Install Kubernetes Tools](https://kubernetes.io/docs/tasks/tools/), [Install kind](https://kind.sigs.k8s.io/docs/user/quick-start/).

Verify tools:

```bash
kubectl version --client
kind version
docker version
git --version
argocd version --client
```

If you are not using Git or the Argo CD CLI in the current step yet, you can finish setting up those two tools before the lessons that need them. `argocd version --client` checks only the client and does not require an Argo CD server or active login. [version command reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_version/).

On Windows with Docker Desktop, the kind example requires an appropriate Linux container environment. If working through WSL, standardize which terminal holds the binaries, kubeconfig, and runtime connection; do not assume a binary installed in one environment automatically appears in every other terminal.

## 3. Selecting Versions Before Creating the Cluster

There are three versions to record:

```text
Cluster Kubernetes version
kubectl on the workstation
Planned Argo CD version, plus a matching CLI
```

Kubernetes supports `kubectl` within at most one minor version skew from `kube-apiserver`, with additional rules when multiple API server versions exist. [Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/).

Argo CD publishes a tested Kubernetes table for each release line. Choose a combination documented for the Argo CD version you plan to use. Do not assume that any latest Kubernetes version is suitable for an older Argo CD release. [Argo CD Tested Versions](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

With kind, the node image determines the Kubernetes version. A quick workflow can use the default image of your chosen kind version if that combination fits. When exact reproducibility is needed, record the kind version, node image, and Argo CD version; using moving references can cause subsequent cluster creations to differ.

Cluster creation commands in this lesson use kind's default to avoid tying the docs to an outdated node image. Before practicing, verify that image against your chosen combination; you can pass `--image` with a valid node image for your kind release. [Selecting a kind cluster image](https://kind.sigs.k8s.io/docs/user/quick-start/).

## 4. Creating a Local Cluster with kind

First check that Docker works in the current terminal:

```bash
docker info
kind get clusters
```

If `docker version` prints client details only and reports it cannot connect to the daemon, that is not sufficient to create a cluster. Resolve the runtime issue before proceeding.

If a cluster named `argocd-lab` does not yet exist, create it with:

```bash
kind create cluster --name argocd-lab --wait 120s
```

The command creates local resources and updates cluster access configuration. `--wait` waits for the control plane to become ready within the specified timeout; image pull speed and machine performance can affect actual timing. [Create a kind cluster](https://kind.sigs.k8s.io/docs/user/quick-start/).

The standard context name created by kind for this cluster is:

```text
kind-argocd-lab
```

If the cluster already exists, inspect and reuse it when suitable for the lesson; there is no need to create a second cluster for the same purpose. If using another sandbox, record its context in place of `kind-argocd-lab` in subsequent commands.

## 5. Verifying Context and Cluster Health

Run read-only checks:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context kind-argocd-lab cluster-info
kubectl --context kind-argocd-lab get nodes -o wide
kubectl --context kind-argocd-lab get pods -A
```

Baseline criteria:

- The cluster API responds.
- Nodes to be used are in `Ready` state.
- Essential system components are running without sustained crash loops.
- You can identify this cluster by its context and API endpoint.

You can wait for nodes to become ready with:

```bash
kubectl --context kind-argocd-lab wait --for=condition=Ready nodes --all --timeout=120s
```

Node `Ready` status is a necessary condition, not proof that all network paths, permissions, and installation configs are valid. Therefore, the next checks are still required.

This lesson uses `--context` explicitly so commands do not depend on a default context changed by another tool. If you want to change the default context for a session, you can use `kubectl config use-context`, but still verify the target cluster before write operations.

## 6. Checking Available Resources

Argo CD requires resources for its management components alongside the control plane, system components, and demo apps. Required sizing varies by installation type, resource requests, application count, and rendering load; no single minimum hardware number fits every lab.

For a single-node kind cluster, you can inspect:

```bash
kubectl --context kind-argocd-lab describe node argocd-lab-control-plane
kubectl --context kind-argocd-lab get events -A --sort-by=.lastTimestamp
```

Read Capacity/Allocatable, already requested resources, and conditions such as MemoryPressure or DiskPressure if present. If your node has a different name, get it from `get nodes` instead of copying the example literally.

When running locally, also consider resources allocated to the container runtime or its VM. Free RAM on the host machine does not guarantee the node container environment has enough RAM allocated. Do not proceed with installation while the node is under obvious resource pressure and blame every Pending/OOM error on Argo CD.

`kubectl top` only works when a suitable metrics pipeline is installed; there is no need to install metrics-server just for these basic preparation steps.

## 7. Creating the Management and Workload Namespaces

Using `argocd` as the installation namespace keeps initial examples consistent. Using `demo-app` for workloads separates where applications run from where the controller runs.

Check before creating:

```bash
kubectl --context kind-argocd-lab get namespace argocd
kubectl --context kind-argocd-lab get namespace demo-app
```

If a namespace does not exist yet, create it:

```bash
kubectl --context kind-argocd-lab create namespace argocd
kubectl --context kind-argocd-lab create namespace demo-app
```

If you get `AlreadyExists`, inspect the existing object rather than deleting it just to make the command succeed on retry. Deleting a namespace affects resources inside it and is not a harmless cleanup step.

The same intent can be expressed as manifests in a lab repository:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: argocd
---
apiVersion: v1
kind: Namespace
metadata:
  name: demo-app
```

Choose the declarative approach matching your workflow; do not create them twice. Namespaces organize namespaced resources, though not all Kubernetes resources live in namespaces. CRDs and ClusterRoles are examples of cluster-scoped resources. [Namespaces Walkthrough](https://kubernetes.io/docs/tutorials/cluster-management/namespaces-walkthrough/).

Verify the result:

```bash
kubectl --context kind-argocd-lab get namespace argocd demo-app
```

Both namespaces must be in a healthy state to hold resources, not stuck in `Terminating` from an earlier incomplete lab.

## 8. Checking Permissions Before Installing Argo CD

Having a namespace does not mean you have permission to install every component. A standard installation can include CRDs, cluster-scoped RBAC, and namespaced resources. An account permitted only to create Deployments in a single namespace is usually insufficient.

Initial permission checks:

```bash
kubectl --context kind-argocd-lab auth can-i create namespaces
kubectl --context kind-argocd-lab auth can-i create customresourcedefinitions.apiextensions.k8s.io
kubectl --context kind-argocd-lab auth can-i create clusterroles.rbac.authorization.k8s.io
kubectl --context kind-argocd-lab auth can-i create clusterrolebindings.rbac.authorization.k8s.io
kubectl --context kind-argocd-lab -n argocd auth can-i create deployments.apps
kubectl --context kind-argocd-lab -n argocd auth can-i create services
kubectl --context kind-argocd-lab -n argocd auth can-i create secrets
```

`kubectl auth can-i` evaluates an action against Kubernetes authorization rules. [auth can-i reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

These are preliminary checks, not proof that every manifest will be accepted: applying manifests also requires other verbs, bind/escalate permissions where applicable, and passing admission policies. If using an organization sandbox, clarify which parts are pre-provisioned by administrators and which parts you are permitted to install.

On a local cluster you created yourself, permissions are usually permissive for learning. Keep a clear boundary between installer permissions and long-term operational permissions when moving to shared environments.

## 9. Preparing Network Paths and Data Sources

| Required Connection Path | Purpose |
| --- | --- |
| Workstation → Kubernetes API | `kubectl`, inspecting and installing resources |
| Workstation → tool/manifest release hosts | Downloading binaries and installation artifacts |
| Node/runtime → registry | Pulling Argo CD and application images |
| repo-server Pod (after install) → Git/charts/dependencies | Reading configs and rendering manifests |
| Browser/CLI → Argo CD API (after install) | Observing and managing Applications |

These connections originate from different environments. Successfully cloning Git on your host machine does not prove the repo-server Pod will later reach the same address.

Before installing, document environment factors:

- Is there a proxy or internal CA, and how is it configured on the host, runtime, and Pods?
- Does the registry require authentication?
- Does the repository use HTTPS or SSH, and can you use an easily testable lab repository first?
- Is cluster DNS working and are relevant system Pods ready?

If a source lives on the host's `localhost`, design an address reachable by Pods. `localhost` inside a container does not default to the host machine. Avoid using a URL that works only on your laptop and then mistaking repo-server connectivity errors for manifest errors.

Real credentials should be managed through an appropriate mechanism; preparation only requires identifying required sources and permissions without putting tokens into public notes or lab repositories.

## 10. Choosing an Access Method for the First Lesson

For a local lab, you can plan to use port-forward to access the API/UI without deploying an ingress or LoadBalancer yet. The Argo CD getting started guide supports this approach. [Argo CD Access Methods](https://argo-cd.readthedocs.io/en/stable/getting_started/).

Once the later installation step has created the `argocd-server` Service and a healthy Pod, you can run:

```bash
kubectl --context kind-argocd-lab -n argocd port-forward --address 127.0.0.1 svc/argocd-server 8080:443
```

The expected access URL is then `https://127.0.0.1:8080`. The command must remain running in the terminal; this is not a permanent public Service exposure. If port 8080 is already in use, pick another local port and update the URL accordingly. [port-forward reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

During pre-install preparation, this Service does not exist yet so you do not run the command yet. Knowing the access method upfront avoids having to set up ingress, external DNS, and certificates in the very first lesson. Login and certificate checks happen after the server is installed.

Do not confuse the Kubernetes API address from `cluster-info` with the Argo CD API address. The two clients, `kubectl` and `argocd`, target two different management layers.

## 11. Confirming Readiness with Concrete Evidence

Before moving on to installing Argo CD, verify the following criteria:

| Criterion | Evidence |
| --- | --- |
| Know lab cluster and context | Correct cluster name, context, and API endpoint |
| Client works | `kubectl version --client` succeeds |
| API reachable | `cluster-info` and `get nodes` respond |
| Node ready | Target nodes show Ready condition |
| Capacity to continue | Allocatable and requests checked, no obvious unaddressed pressure |
| Management namespace ready | `argocd` exists and is not Terminating |
| Demo namespace separated | `demo-app` exists or is planned in the workload lesson |
| Install permissions clear | RBAC checked for install type or pre-provisioned scope identified |
| Versions chosen | Compatible Kubernetes/Argo CD combination and matching CLI |
| Access method chosen | Clear plan for port-forward or sandbox access method |

Before server installation, `kubectl get pods -n argocd` returning no Pods is normal. Likewise, the absence of the Application CRD before installation is not evidence of a broken Kubernetes cluster.

A brief lab record can contain:

```text
Cluster: argocd-lab
Context: kind-argocd-lab
Argo CD Namespace: argocd
Workload Namespace: demo-app
Kubernetes: record actual version
Planned Argo CD: record chosen version
Planned Access: local port-forward 8080 to Service 443
```

Do not store kubeconfigs containing credentials or tokens in this record.

## 12. Troubleshooting Common Preparation Issues

| Symptom | Where to Check |
| --- | --- |
| Terminal cannot find binary | Right file for OS/CPU, executable bit, and `PATH`? |
| kind cannot connect to runtime | Is Docker/engine running and does the terminal have access? |
| `kubectl` reports connection refused | Is context/endpoint right, has the cluster started? |
| `Unauthorized` or `Forbidden` | Distinguish invalid credentials from missing RBAC permissions |
| Node NotReady | Inspect node conditions, system Pods, and events |
| System Pods fail to pull images | Check registry, DNS, proxy, and runtime/node connectivity |
| Namespace already exists | Inspect existing resources rather than deleting to fix repeat creation |
| Cluster exists but install rejects CRDs/RBAC | Compare required install permissions and admission policies |
| Port-forward error: Service not found | Has the server been installed and is the namespace correct? |

If deeper kind cluster investigation is needed, you can export logs to a chosen diagnostic folder using kind's tool per the docs. Do not delete the cluster immediately on an access error; first determine whether it is a client, runtime, Kubernetes, or permission configuration issue.

## 13. Self-Check Exercise

1. Why is knowing `kubectl` is installed insufficient to conclude the cluster is ready for Argo CD?
2. How do the roles of the `argocd` namespace and `demo-app` namespace differ?
3. If the `argocd-server` Service does not exist yet, is a port-forward error a cluster preparation failure?
4. If your laptop can read Git but a Pod cannot, which connectivity environments must be re-examined?
5. Why should you record the lab's node image or Kubernetes version?

Hint: context, API, nodes, permissions, and networking also matter; the two namespaces separate management and workload layers; the Service only exists post-install; host/runtime/Pod have distinct network paths and trust stores; recording versions supports reproducibility and compatibility troubleshooting.

Once you have evidence that the cluster, namespaces, and tools are ready, you can proceed to installing Argo CD on a well-defined foundation. This preparation ensures errors in subsequent lessons are quickly classified as installation errors, access errors, or GitOps configuration errors.
