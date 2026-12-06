# Prerequisites in Git, Kubernetes, Helm, Kustomize, and Networking

Argo CD connects configuration sources to Kubernetes through a reconciliation loop. To learn effectively, you need to read changes in Git, understand Kubernetes resources, render manifests from Helm/Kustomize, and identify which network connection is failing. You do not need to become an expert in every domain before starting, but you must know what each layer is responsible for.

This lesson belongs to the **Overview** chapter of the `DEVOPS_ARGO_CD` module, building the foundation for Application, ApplicationSet, syncing, RBAC, drift detection, and GitOps operations. The goal is performing small, verifiable tasks first and then bringing them into Argo CD workflows in later lessons.

## 1. View the Whole Flow Before Studying Individual Tools

```mermaid
flowchart LR
    U[Developer] --> G[Git: committed configuration]
    G --> R[Manifest generation: YAML / Helm / Kustomize]
    R --> A[Argo CD compares and syncs]
    A --> K[Kubernetes API]
    K --> W[Controllers and workloads]
    W --> S[Service and access path]
```

Each foundational skill answers one question:

| Foundation | Question to answer for yourself | Sign you are ready to start |
|---|---|---|
| Git | Which configuration version is Argo CD reading? | Can identify repo, branch/commit, and diff of a change |
| Kubernetes | Which resources do manifests create and how do controllers act? | Can inspect Deployment/Service, context, namespace, and events |
| Helm | Which values produce the final manifests? | Can render a chart and explain an output field |
| Kustomize | Which resources do base/overlay modify? | Can build an overlay and compare resulting manifests |
| Networking | Which component connects to where? | Can separate DNS, TCP, TLS, auth, and service ingress paths |

When troubleshooting, map the problem to the right segment of the flow. Unreadable repos, misrendered manifests, and unready Pods are three distinct classes of problems even though all three can surface on the same Argo CD screen.

## 2. Git: From Edited Working Files to a Deployable Revision

### 2.1. Minimum Concepts

Git has a working tree, staging/index area, and commits. Commits record an identified snapshot; branches are references that can advance to new commits. Remotes exchange history with other repositories. Distinguish changes existing only on your laptop from commits pushed to the source Argo CD reads. [Git Glossary](https://git-scm.com/docs/gitglossary)

Practical example:

```text
You edit values-dev.yaml on your laptop
             |
             | git add + git commit
             v
New commit exists in local repo
             |
             | git push / team merge process
             v
New revision exists in Git source tracked by Argo CD
```

Saving a file does not make Argo CD see the change. Unpushed commits or commits not yet on the tracked branch do not become new inputs for that Application either.

### 2.2. Reading Changes Accurately Before Release

Inside an existing practice repo:

```bash
git status --short
git branch --show-current
git rev-parse HEAD
git log -5 --oneline
git diff
git diff --cached
```

You should be able to explain:

- Which files are only modified and which are staged?
- What is the current commit?
- Does the diff change image, replicas, resources, endpoints, or access permissions?
- Does the change impact one environment or a shared base?

When inspecting remotes, avoid sharing URLs with embedded tokens. Use credential helpers or organizational authentication mechanisms; never place passwords, private keys, or access tokens in manifests for testing convenience.

### 2.3. Revisions Must Be Understood by Source Type

In Git-backed Applications, `targetRevision` can select a branch, tag, or commit. Branches can continue moving; a specific commit pins the exact snapshot to read. For charts fetched from a Helm repository, revision selects the chart version, not a Git commit. Read the source configuration before interpreting the same field name.

Sample check question: "The Application points to `main`, yet I just pushed to `feature/change-probe`; why hasn't the cluster changed?" The answer must begin at the source/revision relationship before considering refresh or re-sync.

### 2.4. Understanding Reversion via New History

`git revert` creates a new commit reversing the effects of a selected commit; this is essential knowledge for introducing a rollback change into the configuration source. Do not equate it with erasing history or directly returning live state to an older version. [git-revert](https://git-scm.com/docs/git-revert)

In a lab, revert a small commit on a separate branch and inspect the new commit's diff. For merge commits or dependent changes, understand what is being reversed before applying. A manifest revert commit also does not restore data altered by migrations.

## 3. Kubernetes: Reading Resources and Control Relationships

### 3.1. Reading Manifest Structure

Kubernetes objects typically contain `apiVersion`, `kind`, `metadata`, and configuration specifications. `spec` expresses desired state; `status` reflects system-observed/updated state. Controllers use this model to drive live state toward the target. [Objects In Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/)

For a Deployment, point out these fields:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: argocd-lab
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
          image: nginx:1.28.0
          ports:
            - name: http
              containerPort: 80
```

Read aloud: "Deployment `web` in namespace `argocd-lab`, requesting two replicas, creating Pods labeled `app: web`, container running the specified image." This is configuration for a controller, not a static list of two named Pods.

### 3.2. Know the Function of Common Resources

| Resource/concept | What to know when learning Argo CD |
|---|---|
| Namespace | Scope for many resources; not all resources are namespaced |
| Deployment, ReplicaSet, Pod | Workload ownership and rollout relationships |
| Service | Stable access path to matching backend Pods |
| ConfigMap, Secret | How config enters workloads; Secret does not mean plaintext commits are acceptable |
| Job | Task running to completion, often appearing in deployment hooks |
| ServiceAccount and RBAC | Identities and permissions for Kubernetes API access |
| CRD and custom resource | Declares a new resource type and instances of that type |
| PVC | Storage claim; data lifecycle needs separate review upon app deletion/recovery |

In particular, distinguish **CRDs installed** from **the corresponding operator/controller running**. The API may accept a custom resource while the controller handling it is not running or lacks required permissions.

### 3.3. Context, Namespace, and Identity Are Three Must-Know Facts

A kubeconfig can contain multiple clusters, users, and contexts; a context selects a combination of cluster, user, and namespace. Your CLI might point to a different cluster than the Application's target cluster. [Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)

Inspection commands to self-verify:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl version --client
kubectl -n argocd-lab get deployments
kubectl auth can-i get deployments -n argocd-lab
```

You do not need cluster-admin permissions merely to learn how to read application status. The `can-i` result here reflects the current kubectl identity, not proof that Argo CD holds identical permissions.

Kubernetes RBAC uses Roles/ClusterRoles to define permissions and bindings to attach them to subjects. Learn to read `verbs`, `apiGroups`, `resources`, and namespaces before widening permissions to fix a `Forbidden` error. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

### 3.4. Basic Investigation Command Set

With an existing practice workload:

```bash
kubectl -n argocd-lab get deployments,pods,services
kubectl -n argocd-lab describe deployment web
kubectl -n argocd-lab get pods -l app=web
kubectl -n argocd-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n argocd-lab rollout status deployment/web --timeout=120s
```

After picking the right Pod/container, inspect logs to explain application failures. Know how to separate scheduling errors, image pull errors, container startup failures, readiness failures, and Services failing to select backends. Merely seeing "Pod isn't running" and hitting sync again means you have not isolated the failing layer.

## 4. YAML and Configuration Data: A Small Yet Crucial Foundation

Before working with templates or overlays, make sure you reliably read mappings, lists, data types, and indentation. Two common mistakes are placing a field at the wrong indentation level and unintentionally turning a string into a number/boolean.

```yaml
image:
  repository: nginx
  tag: "1.28.0"
replicaCount: 2
featureFlag: "false"
```

In this example, `replicaCount` is a number; `featureFlag` is a string holding the text `false`. Programs/templates receiving different data types may behave differently. When a chart expects a string, preserve the exact type required by the schema/template.

Beyond syntax, understand resource units like CPU/memory, labels/selectors, and namespace names. A syntactically valid YAML file can still violate Kubernetes schemas or deployment intent.

## 5. Helm: Understanding Charts, Values, and Rendered Manifests

### 5.1. Target Proficiency Level

You need to distinguish:

- **Chart:** package containing metadata, templates, and related inputs.
- **Values:** input data consumed by templates.
- **Rendered manifests:** actual Kubernetes YAML after processing the chart with values.
- **Helm release lifecycle:** concept to keep separate from how Argo CD manages applications.

Argo CD uses Helm to render charts into manifests via `helm template`; application lifecycle is managed by Argo CD. Therefore, do not use `helm list` history as complete evidence of Applications deployed by Argo CD from charts. [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/)

### 5.2. Rendering a Minimal Chart Locally

This exercise only builds configurations locally without deploying to a cluster. Create a separate practice directory:

```text
preflight-lab/
└── charts/
    └── preflight/
        ├── Chart.yaml
        ├── values.yaml
        ├── values-dev.yaml
        └── templates/
            └── configmap.yaml
```

`Chart.yaml`:

```yaml
apiVersion: v2
name: preflight
type: application
version: 0.1.0
```

`values.yaml`:

```yaml
environment: base
message: "hello from the chart"
```

`values-dev.yaml`:

```yaml
environment: dev
message: "hello from dev"
```

`templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-info
  namespace: {{ .Release.Namespace }}
data:
  ENVIRONMENT: {{ .Values.environment | quote }}
  MESSAGE: {{ .Values.message | quote }}
```

Inside `preflight-lab`, run:

```bash
helm lint ./charts/preflight
helm template preflight ./charts/preflight --namespace argocd-lab -f ./charts/preflight/values-dev.yaml
```

Verify in the output: name `preflight-info`, namespace `argocd-lab`, `ENVIRONMENT: "dev"`, and the dev message. Next, change a value in `values-dev.yaml`, re-render, and explain exactly which output field changed.

`helm template` renders templates locally; successful rendering does not cover Kubernetes server-side checks, such as whether the cluster supports that API. It is an output verification step, not proof the application can deploy. [Helm template](https://helm.sh/docs/helm/helm_template/)

### 5.3. Additional Details When Moving to Argo CD

Understand value override precedence, chart versions, and dependencies. If multiple values sources set the same key, know which one wins. In Argo CD, `parameters`, `valuesObject`, `values`, `valueFiles`, and default chart values carry different precedence levels. [Argo CD Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence)

When local output differs from Argo CD, cross-check exact chart/revision, release name, namespace, values, parameters, capabilities, and tool versions. Never conclude a values file "has no effect" before checking which source overrides it.

## 6. Kustomize: Reading Base, Overlays, and Final Output

Kustomize combines resources and applies customizations via `kustomization.yaml`. You must be able to read `resources`, namespaces, resource names, image replacements, and patches. `kubectl kustomize` lets you build and inspect the output of a kustomization directory. [Kubernetes: Declarative Management Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)

### 6.1. Standalone Base and Overlay Exercise

Inside `preflight-lab`, add a directory branch separate from the chart:

```text
deploy/
├── base/
│   ├── configmap.yaml
│   └── kustomization.yaml
└── overlays/
    └── dev/
        └── kustomization.yaml
```

`deploy/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: runtime-info
data:
  ENVIRONMENT: base
```

`deploy/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`deploy/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: argocd-lab
namePrefix: dev-
patches:
  - target:
      version: v1
      kind: ConfigMap
      name: runtime-info
    patch: |-
      - op: replace
        path: /data/ENVIRONMENT
        value: dev
```

Run:

```bash
kubectl kustomize ./deploy/base
kubectl kustomize ./deploy/overlays/dev
```

Overlay output should show a ConfigMap named `dev-runtime-info`, namespace `argocd-lab`, and `ENVIRONMENT: dev`. Compare against base to point out the effect of each setting.

### 6.2. Properly Understanding the Relationship with Helm

| Question | Helm in the exercise | Kustomize in the exercise |
|---|---|---|
| Primary inputs | Chart and values | Base resources and kustomization |
| How changes are expressed | Templates using values data | Resource transformations/patches |
| Step to verify | Render manifests | Build manifests |
| Output reconciled | Rendered Kubernetes YAML | Built Kubernetes YAML |

The two exercises are independent sources. Do not assume Argo CD automatically runs Helm followed by Kustomize just because a repo holds both directories. In upcoming labs, the Application must select the desired source/path and build mechanism.

When using a standalone Kustomize binary versus the version embedded in kubectl or repo-server, version/feature discrepancies can occur. Record which tool was used and compare when a patch only works on a personal machine.

## 7. Networking: Always Identify Connection Source and Destination

### 7.1. Non-Interchangeable Connection Paths

| Source → destination | Purpose | Example prerequisites |
|---|---|---|
| Laptop/browser/CLI → Argo CD API/UI | View status and trigger operations | DNS, TLS, routing path, and login |
| Argo CD source reader → Git/Helm/OCI registry | Fetch deployment sources/inputs | Egress, proxy, CA, and proper credentials |
| Argo CD controller → target Kubernetes API | Read and modify resources | API endpoint, connectivity, identity, and permissions |
| Node/container runtime → container registry | Pull workload images | DNS, network, and image pull credentials |
| Client → Service/Ingress/backend | Consume application | Routes, ports, selectors, readiness, and network policies |

Cloning a repo on your laptop only proves the path from your laptop works. The repo-server inside the cluster has its own DNS, proxy, CA, credentials, and egress policies. Likewise, reaching the Argo CD UI does not prove the controller can reach the target cluster's API.

### 7.2. Concepts to Understand

- **DNS:** translates names to addresses, depending on where the query originates.
- **TCP/port:** identifies where a service listens and whether the network path reaches it.
- **TLS:** secures connections and verifies server identity via certificates, hostnames, and CAs.
- **HTTP/gRPC/SSH:** protocols that may appear across different connection paths.
- **Proxies, firewalls, NetworkPolicy:** can block ingress/egress paths even when application configuration is valid.
- **Authentication and authorization:** network reachability does not imply valid identity or permission to perform operations.

Do not assume Kubernetes APIs always use one fixed port; read the configured endpoint. For Git, distinguish HTTPS and SSH URLs because credential mechanisms, server verification, and network paths differ.

### 7.3. Services, Ports, and Internal DNS

Services can use selectors to pick backends; `port` is the Service port and `targetPort` points to the Pod port. `containerPort` in a manifest does not automatically create a Service or expose an application to the Internet. [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/)

Example:

```text
Client -> Service web:80 -> Pod:8080
            port=80         targetPort=8080
```

If the application actually listens on `8080` while the Service forwards to `80`, Git and the cluster can happily match that broken configuration. Therefore, reading manifests must go alongside understanding the application process.

In standard Kubernetes DNS setups, a Service can be addressed by name and namespace, such as `web.argocd-lab.svc.<cluster-domain>`. Short-name resolution depends on namespace and DNS configuration; do not assume every cluster domain is identical. [Kubernetes DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)

### 7.4. Reading Symptoms by Layer

| Symptom | First investigation direction | Cannot conclude yet |
|---|---|---|
| Cannot resolve hostname | DNS from the exact connection source | Target server is down |
| Connection timeout | Route, firewall, proxy, egress, endpoint | Token is definitely wrong |
| Untrusted certificate/hostname | CA, certificate chain, hostname, expiration | Need to disable TLS verification |
| `401`/`403` or `Forbidden` | Caller identity and permissions | All components lost network connectivity |
| `ImagePullBackOff` | Registry, image reference, credentials, node network | Git repo is unreachable |
| Service has no ready backends | Selectors, labels, readiness, EndpointSlices | Argo CD needs reinstalling |

These hints are starting points, not absolute diagnoses. For instance, an intermediate proxy can also return HTTP status codes; determine which component generated the response.

## 8. Preparing Tools and Verifying Readiness

Record the tool versions in your learning environment:

```bash
git --version
kubectl version --client
helm version
```

If using a standalone Kustomize binary, add `kustomize version`; if Argo CD CLI is already installed, check client version using the flag supported by that CLI. Pick tools compatible with your course environment and real repo-server; do not upgrade every tool to latest just to chase an undiagnosed error.

The rendering exercises in this lesson require no cluster access. Commands like `kubectl get`, `describe`, `logs`, and `auth can-i` require a kubeconfig and appropriate permissions. If no cluster is available yet, complete the Git and rendering portions first, then practice resource inspection in the provided lab environment.

### Suggested Readiness Check

| Challenge | Expected output to present |
|---|---|
| Make a small config edit on a lab branch | Commit, diff, and explanation of impact scope |
| Render chart with dev values | Identify final ConfigMap name, namespace, and data |
| Build dev overlay | Identify differences from base and the patch producing them |
| Inspect a running Deployment | Namespace, image, desired/available replicas, and conditions |
| Inspect a Service | Selector, backend labels, port, and targetPort |
| Analyze a hypothetical connection failure | Name source, destination, failure layer, and next evidence to collect |

The criterion is explaining outputs via configuration inputs, not merely running commands without errors.

## 9. Misconceptions to Clear Before Moving On

- **"Editing a file locally already changed Argo CD's desired state."** Check whether the commit is in the exact source/revision the Application reads.
- **"If my kubectl can read it, Argo CD has the same permissions."** The two may use different identities and network paths.
- **"Rendering succeeded means Kubernetes will deploy it successfully."** API schemas, permissions, admission, quotas, and workload execution still need verification.
- **"Having a chart means using Helm CLI to manage the same app."** Agree on which tool owns resource lifecycles to avoid multiple tools overwriting each other.
- **"The dev overlay won't affect prod because the folder is named dev."** True scope depends on resources/patches and which Applications consume that output.
- **"If the UI opens, all networking is fine."** Verify each connection path from its actual source.

You are ready to learn Argo CD when you can connect four facts: **which revision generates which manifests, which resources those manifests affect, which identity executes, and which network paths must work**. This foundation makes learning Applications, automated sync, drift, and troubleshooting cause-driven rather than trial-and-error.