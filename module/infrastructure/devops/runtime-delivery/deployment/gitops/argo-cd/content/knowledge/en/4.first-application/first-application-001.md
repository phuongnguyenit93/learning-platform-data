# Preparing the Manifest Repository and Target Cluster

Before creating your first Application, you need to prepare both ends of the delivery path: the repository containing the desired state and the cluster that Argo CD is allowed to manage. A syntactically valid repository is not enough if Argo CD cannot read it; a cluster reachable from your personal machine is also not enough if the controller cannot connect or lacks permissions.

This lesson belongs to the **First Application** chapter. The goal is a verified source–destination configuration set, along with a small set of manifests that can be used in the next step to create the Application.

After this lesson, you will be able to:

- Organize the manifest directory and identify the right repository, revision, and path.
- Prepare a Deployment and Service with clear relationships.
- Distinguish between Git access permissions from your personal machine and Argo CD's permissions.
- Select a dev cluster/namespace and verify deployment prerequisites.
- Identify the AppProject, credentials, and permission scope that need to be prepared.
- Hand over an input set that contains no sensitive secrets.

## 1. Define the Practice Scope

The example uses an HTTP application named `hello` with the following parameters:

| Attribute | Sample Value |
|---|---|
| Repository | `https://git.example.com/training/runtime-config.git` |
| Practice branch | `main` |
| Source path | `apps/hello/dev` |
| Target project | `training` |
| Workload namespace | `gitops-lab` |
| Argo CD namespace | `argocd` |
| Deployment and Service | `hello` |
| Container HTTP port | `8080` |
| Service | ClusterIP, port `80` |

The Git domain and image in this lesson must be replaced with your environment's values. Use a dedicated dev namespace; avoid placing the first application into the Argo CD namespace or a namespace currently serving important workloads.

This lesson does not yet require creating the Application or deploying the workload with kubectl. Preparing the cluster, namespace, and project must be performed according to the permissions granted by your environment.

### Prerequisites

- Git, kubectl, and Argo CD CLI compatible with the environment.
- Argo CD installed and logged in with an appropriate identity.
- Permission to create or update the practice repository.
- An administrator available to prepare the namespace, project, and cluster connection when needed.
- An HTTP image that actually exists, matches the node architecture, and fits the example's application contract.

If a prerequisite is missing, record the owner and the action needed to complete it. Do not substitute shared admin credentials just to move forward.

## 2. Four Connection Paths Must Be Viewed Separately

~~~mermaid
flowchart LR
    Laptop["Learner's machine"] -->|"push config"| Git["Git repository"]
    Repo["Argo CD repository server"] -->|"read source"| Git
    Controller["Argo CD application controller"] -->|"read and manage resources"| Kube["Target Kubernetes API"]
    Node["Node and container runtime"] -->|"pull image"| Registry["Container registry"]
    Laptop -->|"manage via UI or CLI"| Server["Argo CD API server"]
~~~

Each path may have its own DNS, TLS, proxy, and credentials.

| Observed Result | What Cannot Be Inferred Yet |
|---|---|
| Personal machine can clone Git | Repository server can read the same source |
| Personal machine can run kubectl | Controller has the same permissions and network path |
| CI pushes image successfully | Node can pull the image |
| Argo CD login succeeds | User is allowed to create applications in every project |
| Project allows destination | Kubernetes credential has sufficient permissions at the destination |

This is why you must verify both source and destination from the perspective of the system that will execute the work, not only from your laptop.

## 3. Organize the Repository with a Clear Source Path

A small structure you can use:

~~~text
runtime-config/
├── README.md
├── apps/
│   └── hello/
│       └── dev/
│           ├── deployment.yaml
│           └── service.yaml
├── platform/
│   └── namespaces/
│       └── gitops-lab.yaml
└── argocd/
    └── projects/
        └── training.yaml
~~~

In this example:

- `apps/hello/dev` contains only the workload manifests that the Application will read.
- The namespace is prepared at the platform scope.
- The AppProject resides in the Argo CD administration directory.
- The README explains the application contract and chosen values.

Placing resources in the same repository does not mean they must be managed by the same Application. Review permissions for the platform directory can differ from those for the application directory.

### Choose the Right Source Type

This lesson uses a **plain manifest directory**. Argo CD can load matching YAML/JSON files from the source directory. Reading subdirectories requires configuring recurse if using a nested structure; do not assume selecting the repository root will automatically find all the right resources. [Directory Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/)

If you choose Helm or Kustomize, the structure and how outputs are inspected will differ. Do not place a `kustomization.yaml` file into the directory while still treating the input as plain YAML without evaluating tool detection.

### Avoid an Overly Broad Source

If an Application points to the repository root with recurse enabled, it may unintentionally read administrative or other environment resources. For your first application, a narrow path makes the set of resources to be deployed predictable.

## 4. Prepare the Image Before Finalizing the Deployment

The manifest below uses the placeholder `IMAGE_REFERENCE_REPLACE_ME`. It must be replaced with a real image before verification and commit.

The chosen image needs to meet these requirements:

- Available in a registry accessible by the nodes.
- Runs on the node operating system and architecture.
- Listens for HTTP on `0.0.0.0:8080`.
- Returns success for `GET /` when ready.
- Starts with its default entrypoint, or the manifest has the appropriate command/args.
- Complies with the namespace security policy.
- Has resource requirements within the practice environment's capacity.

If using an image with a different port or endpoint, update the container port, probe, and Service accordingly. Declaring `containerPort: 8080` does not make the program automatically switch to listening on port 8080.

### Pin the Artifact

Prefer a digest when you need to lock content. If using a tag, know whether the registry allows tag overwriting and what your team's policy is.

A digest identifies image content, whereas a tag is a name whose reference can change depending on the registry. Pinning a Git commit does not automatically pin the content behind a mutable tag. [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/)

You do not need to build a new build pipeline for this lesson if your organization already has a suitable test image. Record the chosen artifact's source and identifier in the README.

## 5. Write Minimal Workload Manifests

### 5.1. Deployment

File `apps/hello/dev/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hello
  namespace: gitops-lab
  labels:
    app.kubernetes.io/name: hello
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: hello
  template:
    metadata:
      labels:
        app.kubernetes.io/name: hello
    spec:
      containers:
        - name: hello
          image: IMAGE_REFERENCE_REPLACE_ME
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
~~~

The resource values are illustrative numbers for a small workload, not levels suitable for every image. Adjust them if the chosen image has different needs, while meeting the namespace's quota and LimitRange.

This first lesson keeps a single replica and uses no persistent data to make the lifecycle easy to observe. This is not a production-ready configuration.

### 5.2. Service

File `apps/hello/dev/service.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: hello
  namespace: gitops-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: hello
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Three relationships must match:

1. The Deployment selector matches the Pod template labels.
2. The Service selector matches the Pod labels.
3. `targetPort: http` points to the named port `http` on the container.

A ClusterIP Service is appropriate to keep the lesson scope inside the cluster. How to access the application will be verified after the Application is deployed.

### 5.3. What Not to Put in the Source Directory

- Plaintext Secrets, Git tokens, or kubeconfigs.
- Values files that are not Kubernetes manifests when the selected source type is plain directory.
- Exports containing `status`, `resourceVersion`, and runtime data that should not be managed.
- Manifests for other environments just for the sake of storing everything in one place.
- Applications or AppProjects that the team does not intend this workload itself to manage.

## 6. Push the Configuration to an Accessible Revision

If using a newly created repository on the Git server, clone it locally:

~~~powershell
git clone https://git.example.com/training/runtime-config.git
Set-Location ./runtime-config
~~~

Replace the illustrative URL with the real repository URL. If the repository is already checked out, use the existing checkout and check its status before editing.

After creating the files and replacing the image, check:

~~~powershell
git status --short
git branch --show-current
git diff -- apps/hello/dev
~~~

Search for any remaining placeholder in the two created files:

~~~powershell
Select-String -Path ./apps/hello/dev/deployment.yaml,./apps/hello/dev/service.yaml -Pattern 'IMAGE_REFERENCE_REPLACE_ME'
~~~

The expected result is no matching lines. If the placeholder remains, stop and select a real artifact.

### Commit with a Clear Scope

Following your repository workflow, create a branch/pull request or commit to an allowed practice branch. For a new repository dedicated to the lab, for example:

~~~powershell
git add apps/hello/dev/deployment.yaml apps/hello/dev/service.yaml
git commit -m "Prepare hello manifests for GitOps lab"
git push --set-upstream origin main
~~~

Use the push command above only when `main` is the appropriate practice branch and the repository workflow allows it. If the branch is protected, go through a pull request and use the post-merge revision.

### Verify What Was Pushed

~~~powershell
git rev-parse HEAD
git ls-remote origin refs/heads/main
git show HEAD:apps/hello/dev/deployment.yaml
~~~

Local commits that have not been pushed cannot be fetched by Argo CD from the Git server. If there was a pull request, the post-merge commit may differ from the commit on the working branch.

Record:

~~~text
repoURL:
targetRevision expected:
commit present on remote:
path: apps/hello/dev
source type: plain manifests
~~~

The path is relative to the repository root, not a disk path on the user's machine and not a URL to the Git provider's file viewer page.

## 7. Verify Argo CD Can Read the Repository

### Public Repository

For a repository that requires no credentials, you can add the source to test:

~~~powershell
argocd repo add https://git.example.com/training/runtime-config.git
argocd repo list
~~~

This example is only appropriate when the real URL allows reading in that way and the identity being used is permitted to manage repositories.

A public repository can be used under an appropriate Application configuration without credentials; connecting it beforehand clarifies the source status during preparation.

### Private Repository

You need to configure credentials for Argo CD, such as an HTTPS token, SSH key, or an identity mechanism supported by the environment. Use the UI or your organization's managed Secret mechanism; do not embed tokens in URLs to commit alongside manifests.

The goal is for Argo CD to have read access to the required revision. CI or bots updating Git may need separate write permissions; do not share those credentials with the repository server by default.

Argo CD documentation describes private repository authentication methods, TLS/SSH trust requirements, and notes that some Git providers require URLs ending in `.git` rather than redirects. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/)

### What to Check from Argo CD's Side

| Condition | Question |
|---|---|
| DNS and network | Can the repository server reach the Git host? |
| Authentication | Do the credentials have the right scope and are they still valid? |
| Server trust | Is the HTTPS CA or SSH host key configured? |
| URL | Is it the actual clone URL and consistent with allowed sources? |
| Revision | Does the branch/tag/commit exist and is it readable? |
| Path | Does the directory exist at that revision, with exact casing? |
| Dependencies | If there are submodules/bases/external charts, are they readable? |

A successful repository connection does not automatically confirm every path and rendering tool. For this lesson, keep plain manifests simple to reduce dependencies to check.

## 8. Identify the Target Cluster by Concrete Identity

### 8.1. Distinguish Between Context and API Address

A kubecontext on a laptop stores a pairing of cluster, user, and default namespace. It is not a mandatory name that an Application must use.

An Application can select a destination by server or by cluster name registered in Argo CD in a supported manner. You must record the actual value from the instance.

Inspect the contexts:

~~~powershell
kubectl config get-contexts
argocd cluster list
~~~

Do not switch contexts indiscriminately or register every context just because it appears in kubeconfig. Choose one assigned dev cluster.

### 8.2. Same Cluster as Argo CD

For installations with appropriate in-cluster permissions, the destination commonly uses:

~~~text
server: https://kubernetes.default.svc
namespace: gitops-lab
~~~

This address is meaningful inside the cluster where Argo CD runs. It does not point to an external cluster based on your laptop's current kubecontext.

The Argo CD Getting Started guide distinguishes in-cluster deployment from registering credentials for an external cluster. Actual permissions still depend on how Argo CD is installed and configured. [Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/)

### 8.3. External Cluster

If you need to use another dev cluster and have permission to register it, the command template is:

~~~text
argocd cluster add TARGET_CONTEXT --name training-dev --namespace gitops-lab
~~~

`TARGET_CONTEXT` is a placeholder that must be replaced with a verified context. The cluster add command may create a ServiceAccount and RBAC resources on the target cluster; this is not merely saving a display name.

Namespace-restriction flags must be evaluated alongside read/watch permissions, cluster-scoped resources, and actual credentials. Platform teams may choose declarative registration or pre-provisioned identities instead of the default creation flow. [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/)

### The Endpoint Must Be Reachable from the Controller

An API server listed as `https://127.0.0.1:PORT` in kubeconfig may work from a laptop but does not have the same meaning from an Argo CD Pod. Likewise, personal VPNs or proxies do not automatically exist inside the cluster.

Verify networking, CAs, and authentication mechanisms from where the controller runs. For cloud authentication or exec plugins, runtime dependencies must be prepared inside the Argo CD environment.

## 9. Prepare the Workload Namespace

In the example, the namespace is managed as a separate platform resource:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gitops-lab
  labels:
    app.kubernetes.io/part-of: gitops-training
~~~

A team with appropriate permissions can save this file at `platform/namespaces/gitops-lab.yaml` and apply it to the right context:

~~~powershell
kubectl --context TARGET_CONTEXT apply --filename ./platform/namespaces/gitops-lab.yaml
kubectl --context TARGET_CONTEXT get namespace gitops-lab
~~~

Replace the placeholder before running. If the namespace is already provisioned by the platform, use the assigned namespace instead of creating a new one outside the process.

Separating the namespace from the workload source keeps the first lesson focused on only a Deployment and Service, and prevents deleting the application from being misinterpreted as a decision to delete the entire namespace.

### Conditions at the Namespace

- Are there quotas and LimitRanges affecting requests/limits?
- What do Pod Security or admission policies require?
- Is the default or designated ServiceAccount appropriate?
- Is an ImagePullSecret provided if the image is private?
- Does NetworkPolicy allow the required network paths?
- Does a resource named `hello` already belong to another owner?

These questions relate to workload execution conditions, not merely whether the namespace exists.

## 10. Prepare the AppProject Scope

An AppProject connects trusted sources with allowed destinations and resource kinds. Even a connected repository and registered cluster can still be rejected by a project if the source–destination pair is outside its scope.

A narrow practice project for the in-cluster example:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: training
  namespace: argocd
spec:
  description: Scope for the hello practice application
  sourceRepos:
    - https://git.example.com/training/runtime-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: gitops-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
~~~

Replace the URL and destination with real data. The Argo CD administration team prepares the project via its designated management source, without requiring learners to escalate their own privileges.

In this design, the namespace is already prepared outside the Application, so the workload does not need permission to declare a Namespace. Deployment and Service are the two expected output kinds from the source.

A project restricts sources, destinations, and resource kinds, but does not by itself grant Kubernetes permissions to the controller or Argo CD API permissions to the learner. All permission layers must align. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

### Application Namespace vs. Workload Namespace

- `argocd` in the example is where Application/AppProject resources live in a standard installation model.
- `gitops-lab` is where the `hello` workload will run.

The two namespaces serve two purposes. Do not change the Application's `metadata.namespace` to the workload namespace just because that is the destination.

## 11. Validate Manifests Without Deploying the Workload

After replacing the image placeholder and preparing the namespace, you can run a client-side check:

~~~powershell
kubectl --context TARGET_CONTEXT --namespace gitops-lab apply --dry-run=client --filename ./apps/hello/dev
~~~

Next, if the environment and permissions allow:

~~~powershell
kubectl --context TARGET_CONTEXT --namespace gitops-lab apply --dry-run=server --filename ./apps/hello/dev
~~~

Server-side dry-run sends the request through API processing without persisting the resources; it helps detect many schema, permission, and admission errors in the submitted request. [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/)

### Limitations of the Result

A successful dry-run does not prove:

- Nodes can pull the image.
- The container can run or pass probes.
- The Deployment controller will successfully create Pods under all conditions.
- The permissions of the user running kubectl match Argo CD's permissions.
- Every policy applying to child resources has been fully verified.
- The Service will have ready endpoints.

It is an input validation layer, not a rollout verification.

### Do Not Pre-Deploy via a Second Path

To clearly observe the first deployment by Argo CD, do not drop `--dry-run` and apply the workload directly. If the workload already exists from a previous attempt, record the current owner and an adoption plan rather than creating two unclear management paths.

The Namespace and AppProject are the infrastructure preparation part in this example; the Deployment and Service will be handed over to the Application in the next step.

## 12. Source–Destination Readiness Checklist

| Item | Required Evidence |
|---|---|
| Repository | Real clone URL, owner, and read scope |
| Revision | Branch/tag or commit already present on remote |
| Path | Correct directory at the chosen revision |
| Manifests | Contains only intended resources, no remaining placeholders |
| Image | Artifact exists, port/probe contract and architecture match |
| Argo CD → Git | Connectivity and credentials verified from the system |
| Cluster | Identifier and API endpoint used by Argo CD |
| Argo CD → cluster | Network, CA, and runtime identity aligned |
| Namespace | Already exists or has an approved creation mechanism |
| Project | Permits the right source, destination, and resource kinds |
| Learner | Permission to create/manage Applications within the assigned scope |
| Controller permissions | Sufficient to read and operate on resources within the managed scope |
| Input validation | Dry-run results and known limitations |
| Operations | Support contact and post-rollout verification method |

Do not mark an item as "checked" if only inferred from laptop access. Record the type of check and the identity that performed it.

## 13. Common Preparation Errors

| Symptom | Causes to Check |
|---|---|
| Argo CD reports repository unreachable | Credentials, DNS, CA, SSH host key, URL, or proxy |
| Revision not found | Not pushed, wrong branch/tag, or commit missing from remote |
| Directory not found | Wrong path or casing, path does not exist at revision |
| Render encounters non-resource YAML | Overly broad source or mixed input types |
| Image declared, but Pod later fails to start | Artifact, architecture, command, runtime permissions, or resources |
| Project rejects destination | Server/namespace not yet within project scope |
| Laptop can run kubectl but Argo CD cannot connect | API endpoint and network/auth mechanism only work locally |
| Apply returns Forbidden | Permissions of the API-calling identity, distinct from project policy |
| Service has no endpoints after rollout | Mismatched selector, label, or readiness |
| Resource with the same name already exists | Previous lab run or another owner is managing it |
| Namespace created, but Pod rejected | Security/admission policy or child resource constraints |

Do not open a project up to every repository and every cluster to mask a specific source–destination error. Fixing the exact configuration and permissions keeps the practice result reusable.

## 14. Handover for the Application Creation Step

Complete the following information set using real data:

~~~text
Planned Application name: hello-dev
Project: training

Source:
  repoURL:
  targetRevision:
  verified commit:
  path: apps/hello/dev
  source type: plain manifests

Destination:
  server or cluster name:
  namespace: gitops-lab

Artifact:
  image reference:
  container port:
  readiness endpoint:
  supported architecture:

Expected source resources:
  Deployment/hello
  Service/hello

Checked conditions:
Remaining limitations or tasks:
Support team:
~~~

Do not record tokens, SSH private keys, or kubeconfigs in the handover notes.

The lab is complete when the repository contains the correct manifests at an accessible revision, Argo CD has appropriate paths to read the source and manage the destination, and the project scope is prepared. In the next step, these values will become the inputs for your first Application.
