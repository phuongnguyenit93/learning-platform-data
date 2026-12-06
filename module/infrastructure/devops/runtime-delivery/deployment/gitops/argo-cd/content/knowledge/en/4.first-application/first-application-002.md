# Creating Your First Application via CLI or UI

An Application is the object that connects a configuration source to a Kubernetes destination. When creating an Application, you declare **where to fetch manifests**, **which revision to track**, **which cluster/namespace to deploy into**, and **which sync policy to follow**. Argo CD then reconciles and executes the deployment according to that configuration.

In the **First Application** chapter of the `DEVOPS_ARGO_CD` module, this lesson goes from a small YAML repository to a web page running in the cluster. You can create the same Application using the CLI or the UI, then use evidence from Git, Argo CD, and Kubernetes to verify the result.

## 1. Expected Outcomes

After this lab, you will have:

- A lab repo containing a Deployment and Service for the `first-web` application.
- A `first-web` Application in the `argocd` management namespace.
- The workload in the `gitops-demo` target namespace of the lab cluster.
- A verified manual sync operation.
- An Nginx page accessible via a test port-forward path.

Practice flow:

```mermaid
flowchart LR
    G[Git: apps/first-web] --> A[Application first-web]
    A --> D[Argo CD reconciles and syncs]
    D --> K[Lab cluster: namespace gitops-demo]
    K --> W[Deployment and Service first-web]
    W --> H[HTTP check]
```

Creating an Application and deploying the workload are two distinct milestones. In this lesson, use manual sync to clearly observe the moments before and after deployment.

## 2. Prerequisites

Prepare:

| Requirement | How to Verify |
|---|---|
| Multi-tenant Argo CD is running | UI is accessible or CLI is logged in |
| CLI compatible with the environment | Read `argocd version` and client version output |
| Kubernetes context for the lab cluster | Check `kubectl config current-context` |
| Lab repo with a `main` branch | You can commit/push; Argo CD can read the repo |
| Project permits source and destination | Lesson uses `default` in lab; change project per policy if needed |
| Permitted to create and sync Applications | Account has appropriate Argo CD permissions |
| Argo CD has permissions on target namespace | Controller can read/create Deployment, Service, and related resources |

For private repos, configure credentials and trust for Argo CD beforehand. Being able to clone the repo on your laptop does not prove the repo-server inside the cluster has the same connectivity or credentials.

This lesson uses the cluster running Argo CD as the destination, with address `https://kubernetes.default.svc`. This is the destination address from Argo CD's perspective, not the UI URL your browser opens. For external clusters, connection/authorization must be registered separately before changing the destination. [Argo CD Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/)

### Distinguish the Two Namespaces

| Namespace | What It Contains in This Lesson |
|---|---|
| `argocd` | Application `first-web` and Argo CD management components |
| `gitops-demo` | Deployment, Service, and Pod of the web application |

The Application's `metadata.namespace` is not the workload's default namespace. The workload destination is declared separately in `spec.destination`.

## 3. Prepare a Small Application Repo

In the cloned lab repo, create the structure:

```text
argocd-lab-repo/
└── apps/
    └── first-web/
        ├── deployment.yaml
        └── service.yaml
```

The Application's source directory is `apps/first-web`, relative to the repo root. Do not enter an absolute path from your laptop into this field.

### 3.1. Deployment

Contents of `apps/first-web/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: first-web
  labels:
    app: first-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: first-web
  template:
    metadata:
      labels:
        app: first-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.28.0
          ports:
            - name: http
              containerPort: 80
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
```

### 3.2. Service

Contents of `apps/first-web/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: first-web
spec:
  type: ClusterIP
  selector:
    app: first-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Neither file declares a fixed namespace; the Application will select the destination namespace for these namespaced resources. The Service selector matches the Pod label; `targetPort: http` matches the port named `http` in the container.

The image is pinned with a specific tag so the lesson is easy to reproduce. This is a small lab workload; environments with admission policies, image mirrors, or specific resource requirements need to be adjusted and verified beforehand.

### 3.3. Commit and Push to the Right Branch

From the repo root, confirm you are on the `main` lab branch and run:

```bash
git branch --show-current
git status --short
git add apps/first-web/deployment.yaml apps/first-web/service.yaml
git commit -m "Add first web application manifests"
git push origin main
git rev-parse HEAD
```

Record the final SHA and confirm the commit is present on the remote that Argo CD will read. If your repo uses another branch, update the revision accordingly in both CLI/UI.

Argo CD's directory source reads manifests from the selected directory; only enable recursive reading when you actually want to include subdirectories. This lesson places both files at the same level, so recurse does not need to be enabled. [Argo CD Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/)

## 4. Prepare the Namespace and Resource Names

Verify the right cluster before running commands that modify resources:

```bash
kubectl config current-context
kubectl get namespace gitops-demo
```

If the namespace does not exist yet and you are allowed to create a lab namespace:

```bash
kubectl create namespace gitops-demo
```

If the namespace already exists, verify it is dedicated to the lab and has no Deployment/Service `first-web` belonging to other work:

```bash
kubectl -n gitops-demo get deployment first-web
kubectl -n gitops-demo get service first-web
argocd app list
```

A `NotFound` result for the two workload resources is normal before deployment. If an Application or resources with the same names already exist, verify ownership and use a distinct lab name if needed; do not add overwrite flags to bypass an unexplained conflict.

## 5. Finalize Common Settings for CLI and UI

| Attribute | Lesson Value |
|---|---|
| Application name | `first-web` |
| Application namespace | `argocd` |
| Project | `default` in lab |
| Repository URL | Actual URL of the pushed lab repo |
| Revision | `main` |
| Path | `apps/first-web` |
| Destination server | `https://kubernetes.default.svc` |
| Destination namespace | `gitops-demo` |
| Sync policy | Manual |
| Auto prune/self-heal | Not enabled in this lesson |

Choose **one** of the two creation methods below. They are two interfaces for the same Application configuration; do not recreate the same name using the other method.

Tracking `main` means Argo CD can observe new commits on that branch. Manual controls when deployment happens, rather than locking the branch to a single SHA forever. During practice, avoid concurrent changes so the SHA recorded in section 3 corresponds to the initial target.

## 6. Method A — Create the Application via CLI

In the command below, replace `REPO_URL` with the real URL; do not enter the literal placeholder:

```bash
argocd app create first-web --app-namespace argocd --project default --repo REPO_URL --revision main --path apps/first-web --dest-server https://kubernetes.default.svc --dest-namespace gitops-demo
```

The CLI supports source/destination fields through the options above. The lesson does not add automated sync, keeping the deployment step manual after reading the diff. [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/)

If using another project, change `--project` to a project that already permits the lab's repo/cluster/namespace. Do not change a project to permit everything just to get past a rejection message.

After creation:

```bash
argocd app get first-web --app-namespace argocd --refresh
argocd app get first-web --app-namespace argocd -o yaml
```

Verify that repo, revision, path, and destination match the table. If the repo URL, branch, or path is wrong, fix that configuration before requesting a sync.

## 7. Method B — Create the Application via UI

Log in to the UI of the right lab Argo CD instance. On the Applications page, choose **New App** or **+ New App** depending on your version's UI.

Fill in the corresponding configuration:

| UI Section | Content |
|---|---|
| General | Application Name `first-web`, Project `default`, Sync Policy `Manual` |
| Source | Actual Repository URL, Revision `main`, Path `apps/first-web` |
| Destination | Cluster URL `https://kubernetes.default.svc` or corresponding in-cluster name, Namespace `gitops-demo` |

Leave auto/prune options disabled. If the UI has a field for the Application's own namespace, choose `argocd`. Review the configuration before clicking **Create**. Creating and manually syncing an app via the UI is described in the Getting Started guide. [Creating Apps via UI](https://argo-cd.readthedocs.io/en/stable/getting_started/#creating-apps-via-ui)

After creation, open the application card and check:

- Does Source match the right repo, branch, and directory?
- Does Destination match the right cluster/namespace?
- Are there any error messages regarding repo access, revision, path, or project permissions?
- Does the desired resources list include the `first-web` Deployment and Service?

If any detail is unclear, open the Application's manifest/configuration section to compare against the table in section 5. Button names may vary slightly across versions, but the source/destination fields must still be verified.

## 8. Read the State Before the First Sync

In a clean lab where resources have not yet been created, you will typically see:

| Observation | Interpretation |
|---|---|
| Application exists | Source/destination declaration has been saved |
| `OutOfSync` | Desired manifests do not yet match live state |
| Resource `Missing` | Desired Deployment/Service does not exist in the cluster yet |
| No successful sync operation yet | No evidence of completed deployment yet |

This is the expected result for a new application using Manual sync, not an error requiring an Argo CD reinstall.

Read via CLI:

```bash
argocd app manifests first-web --app-namespace argocd
argocd app diff first-web --app-namespace argocd
argocd app get first-web --app-namespace argocd --show-operation
```

`app manifests` prints Git-side manifests by default; the live source option is a separate read mode. This lesson uses desired manifests to inspect before deploying. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

In the diff, confirm there are only the two resources from the lesson and that the destination is the right namespace. A diff command may return an exit code indicating differences exist; for an undeployed application, differences are exactly what you expect to observe.

In the UI, inspect the Diff view and the corresponding resource tree/list. If unfamiliar resources appear or a deletion outside the lab scope shows up, stop here to re-check source/path and ownership.

## 9. Perform the First Sync

### 9.1. Via CLI

```bash
argocd app sync first-web --app-namespace argocd
argocd app wait first-web --app-namespace argocd --sync --health --timeout 180
argocd app get first-web --app-namespace argocd --refresh --show-operation
```

`app wait` waits for sync/health conditions within a finite timeout; it does not by itself resolve causes making a rollout slow or failing. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

### 9.2. Via UI

Open Application `first-web`, select **Sync**, review the resource scope/revision, and keep unrequested prune/force options unchecked. Select **Synchronize** to execute.

Monitor each resource's progress and the operation message. Once finished, read the sync status, health, and actual revision. If the process is still waiting, open the specific Deployment/Pod to see the cause.

### 9.3. Understand What Is Happening

Argo CD applies the manifests to Kubernetes; the Deployment controller/ReplicaSet continues creating and maintaining Pods according to the configuration. Pod creation and rollout belong to the Kubernetes workload control loop. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

You may observe the Application already `Synced` while health is still `Progressing`: the configuration matches, but the Pod is not ready yet. Therefore, do not stop checking at the `Synced` label.

## 10. Verify Directly in Kubernetes and Access the Web Page

### 10.1. Check Resources

With kubectl pointing to the right target cluster:

```bash
kubectl -n gitops-demo get deployment first-web
kubectl -n gitops-demo get pods -l app=first-web
kubectl -n gitops-demo get service first-web
kubectl -n gitops-demo rollout status deployment/first-web --timeout=180s
kubectl -n gitops-demo get endpointslices -l kubernetes.io/service-name=first-web
```

Confirm one replica is available, the Pod is Ready, and the Service has an appropriate backend. If Argo CD manages a different cluster than the current kubeconfig, kubectl results here may not refer to the same application; always verify the context.

### 10.2. Test the Access Path Through the Service

Keep the following terminal running:

```bash
kubectl -n gitops-demo port-forward service/first-web 8081:80
```

Open `http://localhost:8081/` in a browser or call an HTTP client:

```bash
curl http://localhost:8081/
```

On Windows PowerShell, `curl` is an alias; use `curl.exe` if you want to invoke the curl binary. You should expect the Nginx welcome page from the lab image. Stop the port-forward after checking.

Port-forward creates a test access path from your machine to the application inside the cluster. It does not configure public Ingress/DNS and does not replace verifying a production path. [Kubernetes Port Forwarding](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/)

## 11. Common Errors and How to Find the Root Cause

| Symptom | First Place to Check |
|---|---|
| Cannot create Application | Argo CD permissions, Application namespace, name already exists |
| Repo unreachable | URL, credentials, CA/DNS/network from repo-server |
| Revision not found | Has the commit been pushed to the right remote/branch? |
| Path does not exist | Path relative to repo root and case sensitivity |
| Desired resources empty or too many | Source directory, source type, and recurse |
| Project rejects | Are repo, destination, and kinds permitted by the project? |
| Namespace does not exist | Create the right lab namespace or use the agreed namespace management mechanism |
| Sync gets `Forbidden` | Permissions of the identity Argo CD uses on the target cluster |
| Pod `ImagePullBackOff` | Image reference, registry credentials, and network from the node |
| Pod `Pending` | Quota, requests, taint/toleration, and scheduling capacity |
| `Synced` but not yet `Healthy` | Probe, Pod events/logs, and Deployment conditions |
| Service returns no data | Label/selector, readiness, endpoint, and port/targetPort |

Gather evidence in the right namespace:

```bash
kubectl -n gitops-demo describe deployment first-web
kubectl -n gitops-demo get events --sort-by=.metadata.creationTimestamp
argocd app get first-web --app-namespace argocd --refresh --show-operation
```

After picking the right Pod from the list, check describe/logs for the Pod and corresponding container. An image pull error is not fixed by recreating the Application; a wrong Git path is not fixed by increasing the rollout timeout.

The `app get` CLI supports refresh, showing operations, and tree mode for reading resources. Use those modes to connect Application messages to real Kubernetes objects. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

## 12. Record Results and Keep Management Sources Clear

Complete the table with actual observed values:

| Evidence | Value to Record |
|---|---|
| Application | `argocd/first-web` and project used |
| Source | Repo URL, branch/revision, and `apps/first-web` |
| Deployed commit | SHA observed/synced by Argo CD |
| Destination | Cluster server and `gitops-demo` namespace |
| Operation | Sync result and message if any |
| Sync/Health | Sync status and health after rollout |
| Workload | Deployment replicas, Pod Ready, and Service backend |
| HTTP | Access result via port-forward |

CLI/UI are ways to perform initial creation. When standardizing an environment, store the Application declaration in an appropriate management source for history and reproducibility. Avoid letting the same Application be modified independently by multiple processes without a defined owner.

Keep this application for upcoming configuration-change lessons. If cleaning up the lab, delete only this lesson's Application/resources after understanding cascade/finalizers; do not delete a namespace that holds resources from other work.

You are done when you can fully explain the chain **Git commit → Application source/destination → diff → sync operation → rollout → HTTP response**. That is the foundation for learning auto-sync, drift detection, Helm/Kustomize, and controlled rollback.
