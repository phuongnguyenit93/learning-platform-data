# Configuring Destination Using Cluster Name or API Server Address

An Application's `spec.destination` determines where Argo CD reconciles and deploys resources. You can select a cluster either by its registered name in Argo CD or by its Kubernetes API server address. Understanding both reference methods helps avoid targeting the wrong environment, distinguish configuration errors from connectivity errors, and properly verify AppProject limits.

This lesson uses a lab cluster already managed by Argo CD. You will identify the cluster's name and API URL, write the destination in two equivalent ways, and verify they both point to the same target. Context names and URLs in the examples are illustrative data that must be replaced with real values.

## 1. Distinguish Names and Addresses Before Configuring

An environment often has several names containing the words "cluster" or "server," but they serve different roles:

| Value | Illustrative example | Where is it used? |
| --- | --- | --- |
| Argo CD API/UI address | `argocd.example.com` | CLI logging into Argo CD, browser opening UI |
| Context in your kubeconfig | `lab-admin-context` | `kubectl --context ...`, input for registering a cluster |
| Cluster name known to Argo CD | `lab-east` | `spec.destination.name` |
| Kubernetes API URL known to Argo CD | `https://k8s-lab.example.com:6443` | `spec.destination.server` |
| Workload namespace | `gitops-demo` | `spec.destination.namespace` |

A kubeconfig context combines cluster info, access identity, and a default namespace for Kubernetes clients. Context is a client-side setting; a context name on your laptop does not automatically become a cluster name known across every system. [Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)

For example, context `lab-admin-context` might point to a cluster Argo CD names `lab-east`. You use the context to administer via kubectl, while the Application selects `name: lab-east`. Using the wrong name still fails even if both names appear to describe the same environment.

Another common mix-up: the global CLI flag `--server` selects the **Argo CD server** that the CLI calls; the `--dest-server` flag in Application create/edit commands selects the **target Kubernetes API server**. The Argo CD UI address must never be placed in `spec.destination.server`.

## 2. Two Ways to Represent the Same Target Cluster

Suppose Argo CD's cluster list has a single registration:

```text
SERVER                                      NAME
https://k8s-lab.example.com:6443              lab-east
```

This is an illustrative excerpt showing two relevant columns, not a guaranteed output format across all versions.

### 2.1. Selecting by Registered Name

```yaml
spec:
  destination:
    name: lab-east
    namespace: gitops-demo
```

Argo CD looks up the cluster named `lab-east`, retrieves that cluster's connection details, and uses the declared namespace. This name is a reference to the cluster registration, not a DNS name queried directly to locate the Kubernetes API.

### 2.2. Selecting by API Server URL

```yaml
spec:
  destination:
    server: https://k8s-lab.example.com:6443
    namespace: gitops-demo
```

Argo CD looks up the cluster by API URL. Declaring a URL does not register a new cluster, create credentials, or grant Kubernetes permissions. Use the exact URL known to Argo CD; a single cluster can have multiple network addresses, which does not make every address a valid interchangeable reference key. Destination structure is described in [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### 2.3. Choose Exactly One Cluster Identifier Field

In an Application destination, declare **either** `name` **or** `server`. Setting both causes an error; leaving both empty fails to specify a target. Do not fill in both fields to ask Argo CD to cross-check them or use one as a fallback.

When using `name`, a nonexistent name or a name matching multiple clusters prevents Argo CD from resolving a unique destination. This behavior is implemented in the destination resolution function in the official source code. [Destination resolution in Argo CD](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/util/argo/argo.go)

Example configuration that needs fixing:

```yaml
spec:
  destination:
    name: lab-east
    server: https://k8s-lab.example.com:6443
    namespace: gitops-demo
```

Even though the name and URL here describe the same cluster, the Application must still pick one reference method. Removing the unused field makes the configuration clearer to review.

## 3. Identifying Clusters Known to Argo CD

### 3.1. Check the List Before Writing YAML

With the CLI logged into the right Argo CD server and an account permitted to view clusters:

```bash
argocd cluster list
```

Record the name, server URL, and status of the lab cluster. Do not infer the destination solely from your current kubectl context. If the Argo CD CLI is logged into a different instance than expected, a familiar name could refer to an entirely different registration. The command supports multiple output formats if you need full details. [argocd cluster list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_list/)

You can inspect a single cluster by name or URL:

```bash
argocd cluster get lab-east
argocd cluster get https://k8s-lab.example.com:6443
```

Read only the fields needed for verification; do not put authentication details or exports containing sensitive data into public documentation. Both queries above should describe the same cluster in the lab scenario. [argocd cluster get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_get/)

### 3.2. If the Cluster Is Not Registered Yet

Registering a cluster is a separate administrative step. One common method uses a kubeconfig context:

```bash
kubectl config get-contexts
argocd cluster add lab-admin-context --name lab-east
```

The first command lists local contexts; verify the context details before using it. [kubectl config get-contexts](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_config/kubectl_config_get-contexts/)

`cluster add` can install required resources and permissions on the target cluster; it is not merely adding a display name. The operator needs appropriate permissions and must follow the registration procedure accepted by the operations team. If the cluster is already managed, do not re-run the command to try fixing a destination error. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/)

The `--name lab-east` flag sets the registration name in Argo CD. If using namespace-scoped registration or cloud authentication mechanisms, options and permissions must be configured per environment. Check `argocd cluster add --help`; do not copy broad-privilege flags when the exercise only needs to read and pick an existing destination. [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/)

### 3.3. Declarative Registrations Also Have Name and Server

In declarative management, cluster details typically reside in a Kubernetes Secret labeled `argocd.argoproj.io/secret-type: cluster` in the Argo CD namespace. Inside the Secret data, `name` is the cluster name, `server` is the API URL, and `config` holds connection/authentication configuration. The Secret's Kubernetes object name is not automatically `destination.name`.

A registration can also restrict namespaces or project scope. Those restrictions still apply after the Application finds the cluster; picking the right name does not widen permissions. This lesson does not require exporting full Secrets or copying credentials into Application manifests. [Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters)

## 4. Choosing Name or URL in Your Team's Configuration

Both ways of selecting the same registration use the exact same connection settings and Kubernetes identity of that registration. They are not two different authorization modes.

| Review criterion | By `name` | By `server` |
| --- | --- | --- |
| Readability of environment intent | Can be clear with conventions like `lab-east`, `prod-west` | Requires knowing which environment a URL belongs to |
| Dependency on Argo CD config | Requires an accurate and unique name | Requires the exact registered URL |
| When renaming a registration | Must check Applications referencing the name | Independent of display name if URL stays unchanged |
| When changing endpoint | Must re-verify name mapping and registration info | Must update URL references alongside registration and related policies |
| Operational risk | Reused names or mis-mapped aliases | Copying wrong URL or URL unusable from Argo CD |

This table is an evaluation aid for review, not a guarantee that endpoint changes succeed automatically. A more readable alias still needs a name-management process. An explicit URL still needs working networking, certificates, credentials, and permissions.

If using `name`, adopt a clear environment/region convention and treat remapping as an application-impacting change. If using URLs, pull them from a verified registration list and manage them in sync with cluster configuration. Never pick one method just to bypass a project error or TLS error.

## 5. API Address Must Be Reachable from Argo CD

### 5.1. Laptop Connectivity Does Not Prove Controller Connectivity

Consider the two hops:

```text
Your CLI or browser -> Argo CD API
Argo CD in management cluster -> Target cluster Kubernetes API
```

Each hop has its own network path and certificates. A VPN on your laptop might let you run kubectl while Argo CD Pods have no route to the target cluster's private endpoint. Likewise, `localhost` in a lab kubeconfig might reach the API through a local port on your laptop, whereas inside a Pod it points only to the Pod's own network namespace.

Even if destination is selected by name, the controller still uses the API URL in the cluster registration. Using a name does not fix bad DNS, firewalls, or routing.

When investigating, read cluster/Application messages and relevant logs, then test connectivity from the environment running the relevant Argo CD components. The FAQ provides guidance on checking cluster Secrets and testing connectivity from within Argo CD. [Argo CD cluster troubleshooting](https://argo-cd.readthedocs.io/en/stable/faq/#argo-cd-is-unable-to-connect-to-my-cluster-how-do-i-troubleshoot-it)

### 5.2. The Local Cluster Has a Familiar Special Address

For the cluster hosting Argo CD itself, standard configuration uses the local target:

```yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
```

This address is the internal Kubernetes Service of the **cluster running Argo CD**; it does not mean "whichever cluster kubectl on my laptop currently points to." You may also see the name `in-cluster` in the registration list. If you want to use that name, verify it actually exists in the instance and is permitted; administrators may disable the in-cluster configuration. [Cluster Management — in-cluster](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/#removing-a-cluster)

Do not replace a remote cluster's URL with `kubernetes.default.svc` just because the remote endpoint is failing. That can switch deployment entirely onto the management cluster.

### 5.3. TLS and Credentials Belong to Cluster Registration

If the error involves an untrusted certificate, hostname mismatch, or expired credentials, fix the connection configuration where clusters are managed. An Application destination has no fields to attach bearer tokens or CAs per destination block.

The `--insecure` flag on the Argo CD CLI relates to certificate verification on the hop where the CLI calls the Argo CD server. Do not assume adding that flag fixes how the controller trusts the target cluster's Kubernetes API certificate. Identify the failing hop before changing configuration.

## 6. Namespace and AppProject Still Limit Deployment Scope

### 6.1. Application Namespace vs. Workload Namespace

With an Application stored at `metadata.namespace: argocd` and destination `lab-east`/`gitops-demo`:

- The Application object lives in the `argocd` namespace on the management cluster.
- Workloads are created on cluster `lab-east`, according to manifest namespaces and render/destination settings.
- When inspecting workloads with kubectl, select the `lab-east` context rather than just passing `-n gitops-demo` on an arbitrary context.

`destination.namespace` fills in the namespace for namespaced resources that lack a namespace in their manifests. It does not overwrite every rendered `metadata.namespace` and does not confine cluster-scoped resources to a namespace. The API definition states this behavior explicitly. [ApplicationDestination API type](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/pkg/apis/application/v1alpha1/types.go)

If the namespace does not exist yet, pre-create it via a platform process, manage a Namespace manifest, or use `CreateNamespace=true` where appropriate. Writing a namespace name in `destination` does not create the namespace when the Application is saved. [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace)

### 6.2. Project Permits Cluster-and-Namespace Combinations

Example partial AppProject permitting only the lab target:

```yaml
spec:
  destinations:
    - server: https://k8s-lab.example.com:6443
      namespace: gitops-demo
```

This is an illustrative fragment for reading rules, not a complete AppProject to apply. The project also needs matching source and resource-kind rules. Destination allow and deny rules apply together; a destination must be permitted and not blocked by a deny rule. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Selecting a target in an Application via `name: lab-east` still resolves to the specific cluster before project evaluation. Thus server-based rules remain relevant; using a name is not a workaround to bypass URL or namespace checks. Project permission checks in source code use the resolved cluster along with its name and server details. [AppProject destination permission](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/pkg/apis/application/v1alpha1/app_project_types.go)

Beyond the project, Argo CD's identity on the target Kubernetes cluster must still have sufficient permissions. A valid destination in the project does not guarantee permission to create Deployments, Services, Namespaces, or CRDs.

## 7. Complete Lab Application Manifest

Example prerequisites:

1. `lab-east` is the unique name of the cluster with the illustrative API URL above.
2. Your repository has `apps/first-web` on branch `main`, containing lab workloads without explicit namespaces.
3. Namespace `gitops-demo` has already been created on the target cluster.
4. Project `default` currently permits the lab's source, cluster/namespace, and resource kinds; Argo CD can read the repository and has cluster permissions.

Replace the repository URL and save as `first-web-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: first-web
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/first-web
  destination:
    name: lab-east
    namespace: gitops-demo
```

The example does not enable automated sync so you can review the destination and diff before deploying. To select by URL, replace the **entire destination section** with:

```yaml
  destination:
    server: https://k8s-lab.example.com:6443
    namespace: gitops-demo
```

These two versions are two choices for the same Application, not two Applications managing the same set of workloads. When testing the other reference method, keep the exact same physical cluster and verified namespace; do not casually switch to another environment.

## 8. Selecting Destination via CLI or UI

### 8.1. CLI Uses Separate Destination Flags

If you want to create the Application via CLI instead of applying YAML, pick one of the two commands after substituting the real repository and destination:

```bash
argocd app create first-web --app-namespace argocd --project default --repo https://github.com/your-org/gitops-demo.git --revision main --path apps/first-web --dest-name lab-east --dest-namespace gitops-demo
```

Or:

```bash
argocd app create first-web --app-namespace argocd --project default --repo https://github.com/your-org/gitops-demo.git --revision main --path apps/first-web --dest-server https://k8s-lab.example.com:6443 --dest-namespace gitops-demo
```

Do not run both to create it twice, and do not use `create` to arbitrarily change the destination of an existing Application. `--dest-name`, `--dest-server`, and `--dest-namespace` map to the destination fields; `--app-namespace` is the namespace storing the Application. [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/)

The CLI also offers `argocd app set` to modify these fields. If the Application configuration is managed from Git or an ApplicationSet, edit the authoritative declarative source managing it and read the object back after the controller reconciles. Direct edits can be overwritten by the managing source. [argocd app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/)

### 8.2. UI Selects an Existing Cluster—Inspect the Saved Configuration Afterward

When creating/editing an Application, select a registered target cluster and workload namespace. UI labels and layout vary across versions, so verify the YAML or Application details after saving. You need to know whether the UI selection generated `name` or `server`, and which registration that value points to.

Do not rely solely on a label like "production" or UI colors. Cross-check cluster, namespace, and project against the change request before starting a sync operation.

## 9. Practice: Verifying Both Reference Methods

### Step 1: Build the Lab Mapping Table

From details confirmed by the operations team, record:

| Detail | Value to record |
| --- | --- |
| Argo CD instance | Server/instance you are using |
| Target cluster | Argo CD cluster name and corresponding API URL |
| Context to inspect workloads | kubectl context pointing to the target cluster |
| Workload namespace | `gitops-demo` or assigned lab namespace |
| Project | Project allowing source and destination |
| Application management source | Git file, ApplicationSet, or direct lab config |

Inspect the project if needed to verify rules, with appropriate permissions:

```bash
argocd proj get default -o yaml
```

The `default` project may have been restricted, so always read its actual configuration. [argocd proj get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_get/)

### Step 2: Save the Manifest Using Name

In a lab managing the Application directly, select the context of the cluster hosting Argo CD. `argo-control-context` below is a placeholder to replace:

```bash
kubectl --context argo-control-context apply --dry-run=server -f first-web-application.yaml
kubectl --context argo-control-context apply -f first-web-application.yaml
argocd app get first-web --app-namespace argocd --refresh
argocd app get first-web --app-namespace argocd -o yaml
```

Kubernetes dry-run does not prove Argo CD can reach the target cluster. After saving, read conditions, destination, and observed results. When workloads do not exist yet and have not synced, `OutOfSync` can be normal for manual configuration; destination resolution or connection errors must be addressed separately. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

### Step 3: Switch to the URL of the Same Cluster

In the same file, remove `name` and add `server` with the exact API URL recorded in Step 1; keep the Application name, workload namespace, source, and project unchanged. Review the diff, apply, and read back as in Step 2. For Git-managed Applications, make the change via the Git source and lab workflow.

Results to confirm: both configurations resolve to the same cluster; the project still accepts the same namespace; there are no errors from a missing cluster, duplicate names, or declaring both fields.

This exercise verifies destination selection, not that the workload is already running. When proceeding to sync, also review manifests/diff, monitor the operation, and inspect resources on the **target cluster's** context. Seeing the Application save successfully is not enough.

## 10. Isolating Errors by Layer

| Symptom | What to check first |
| --- | --- |
| Destination has both `name` and `server` | Keep only one identifier field in the Application |
| Cluster name not found | Registration name, Argo CD instance, view permissions, and cluster list |
| Name matches multiple clusters | Clarify mapping; choose exact URL or fix naming convention via admin workflow |
| Cluster not found by URL | Actual registered URL, scheme/host/port; do not check DNS alone |
| Project does not allow destination | Resolved cluster, namespace, allow/deny rules, and cluster scope |
| DNS, timeout, connection refused | Network path from Argo CD to target API, endpoint, proxy, firewall |
| x509 error from Kubernetes API | CA, hostname/SNI, certificate, and TLS config of the cluster registration |
| Unauthorized or Forbidden | Distinguish expired credentials from missing Kubernetes permissions |
| Namespace does not exist | Whether namespace is pre-provisioned or created during sync |
| Pods missing in selected namespace | kubectl context, actual namespace in rendered manifests, and operation result |

A repository or render error can appear on the same Application even when the destination is valid. Read the exact message and trace the failing layer; do not switch clusters to try fixing a source error.

If you intend to change destination to a **different cluster**, treat it as a distinct deployment change. Check target API/CRDs, permissions, shared resources, data, traffic, and cleanup of resources at the old destination. Changing one reference field does not migrate data or confirm the old target was cleaned up properly.

After this lesson, you should be able to determine three things from an Application: whether the cluster is referenced by name or URL; which registration that reference resolves to; and whether the project and connection permit operating in the target namespace. That is the evidence required before sending a sync to a real cluster.
