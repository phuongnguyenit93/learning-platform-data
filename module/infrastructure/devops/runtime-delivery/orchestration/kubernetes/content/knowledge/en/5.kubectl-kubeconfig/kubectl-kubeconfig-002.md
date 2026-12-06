# Selecting Context Safely and Verifying the Target Cluster Before Making Changes

## Lesson Objectives

You open a terminal, type `kubectl apply -f deployment.yaml`, and get back `configured`. But in **which cluster**, in **which namespace**, and under **which identity and permissions** was that Deployment just updated? If your machine stores multiple kubeconfigs or CI uses a different account, answering those three questions incorrectly can send a change meant for testing straight into production.

This lesson belongs to the **kubectl and kubeconfig** chapter in the Kubernetes orchestration module. Its focus is accurately selecting the operation target before deploying, updating, monitoring, or troubleshooting Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling.

After this lesson, you will be able to:

- Explain the relationship between **kubeconfig**, `cluster`, `user`, `context`, `current-context`, and `namespace`.
- List contexts, identify the currently selected context, look up the target cluster's API server, and understand why a context name is only an alias.
- Use `--context`, `--namespace`/`-n`, and `--kubeconfig` to avoid relying on default configuration.
- Distinguish selecting the right API server from verifying identity, RBAC permissions, target namespace, and target resources.
- Build a **preflight** workflow consisting of non-mutating reads, diffs, server-side dry-run, and post-apply re-verification.
- Recognize common errors: wrong context, expired credentials, TLS errors, nonexistent namespace, insufficient permissions, and empty output from reading the wrong namespace.
- Practice on a dedicated lab cluster and apply a repeatable workflow in the terminal or CI/CD.

**Prerequisites:** familiarity with the terminal, basic understanding of Pod/Deployment/Service, and `kubectl` installed. The theory and read-only commands apply to any cluster where you are granted access; resource creation and deletion apply only to a lab cluster under your own management.

## 1. The problem: kubectl always needs to know the request's "target"

`kubectl` is a Kubernetes API **client**. It does not guess which environment you intend to manage from your current working directory, repository name, manifest filename, or an application's `NODE_ENV` variable. If you do not specify one, it uses the active configuration to choose the target.

Suppose an engineer regularly works across three clusters:

| Actual cluster | Purpose | Possible context name |
|---|---|---|
| Development cluster | Quick testing of changes | `dev-orders` |
| Staging cluster | Pre-release integration testing | `staging-orders` |
| Production cluster | Serving users | `prod-orders` |

While checking logs in production, the engineer runs `kubectl config use-context prod-orders`. Later they switch to the staging repository and run `kubectl apply -f deployment.yaml` without checking the context. **The repository folder name does not change the Kubernetes context**; the command can send the manifest to production if the identity has permission.

Similar mistakes happen when a context uses an unexpected default namespace, when the `KUBECONFIG` environment variable changes, or when a local cluster creation tool automatically updates `current-context`.

A safe workflow answers five questions before making changes:

1. **Which cluster?** Do the API endpoint and cluster identity match the designated environment?
2. **Which identity?** Which account/authentication mechanism is the operation running as?
3. **Which namespace?** Which namespace does the resource belong to, or is it a cluster-scoped resource?
4. **Which resources and what impact?** What will the command create, modify, or delete, and are there effects outside the namespace?
5. **Do I see the expected result?** Do preview/diff, permissions, API health, and dependencies support applying the change?

## 2. Kubeconfig structure: cluster + user + context

**Kubeconfig** is the configuration file Kubernetes clients like `kubectl` use to locate the API server address, TLS trust settings, authentication identity, and contexts. Kubeconfig is typically YAML with `apiVersion: v1` and `kind: Config`.

Three key sections (plus the active selection):

| Component | What it contains | Question it answers |
|---|---|---|
| `clusters` | Cluster alias name, `server` URL, CA/TLS configuration | Which API endpoint do I send requests to, and which certificate do I trust? |
| `users` | `authinfo` alias name and authentication config (token, certificate, exec plugin, etc.) | Which credential/mechanism does the client use to prove identity? |
| `contexts` | Binds one `cluster` with one `user` and optionally a default `namespace` | What cluster, authinfo, and namespace make up an operational selection? |
| `current-context` | Name of the context selected by default | When `--context` is omitted, which context is used? |

An **illustrative** kubeconfig example with no real credentials:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: staging-cluster
    cluster:
      server: https://api.staging.example.invalid:6443
      certificate-authority: /safe/path/to/staging-ca.crt
  - name: production-cluster
    cluster:
      server: https://api.production.example.invalid:6443
      certificate-authority: /safe/path/to/production-ca.crt
users:
  - name: staging-deployer
    user:
      # Illustrative: real authinfo may use an exec plugin,
      # token, or client certificate; never put secrets in docs.
      token: REDACTED_EXAMPLE_ONLY
  - name: production-viewer
    user:
      token: REDACTED_EXAMPLE_ONLY
contexts:
  - name: staging-orders
    context:
      cluster: staging-cluster
      user: staging-deployer
      namespace: orders-staging
  - name: production-orders-readonly
    context:
      cluster: production-cluster
      user: production-viewer
      namespace: orders
current-context: staging-orders
```

Here `staging-orders` and `production-orders-readonly` are **names chosen by the person who wrote the config**, carrying no special security enforcement. A context named `production-orders-readonly` does not guarantee read-only access; actual permissions depend on the identity and RBAC enforced by the API server.

### 2.1. What does namespace in a context do?

If context `staging-orders` has `namespace: orders-staging`, namespaced commands such as `kubectl get pods` normally query that namespace when `-n` is omitted. It does **not** turn a namespace into a separate cluster and does **not** restrict the account's permission scope.

Examples:

```bash
# Relies on the default namespace of the selected context
kubectl get pods

# Specifies the namespace for a single command
kubectl -n orders-staging get pods

# Specifies both context and namespace for a single command
kubectl --context staging-orders -n orders-staging get pods
```

Resources such as Node, Namespace, ClusterRole, ClusterRoleBinding, or CustomResourceDefinition are **cluster-scoped**. Adding `-n orders-staging` does not turn an operation on a cluster-scoped resource into a change limited to that namespace.

### 2.2. Default namespace vs. scope inside a YAML file

A manifest may explicitly declare:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-production
spec:
  # ...
```

Believing that `-n orders-staging` always "forces" every resource into staging is risky. For namespaced resources, `kubectl` typically checks consistency between the namespace in the manifest and the requested namespace; a mismatch may be rejected. **Do not rely on `-n` as your only guardrail.** Check `metadata.namespace`, any cluster-scoped resources, and the file contents before applying.

## 3. Where does kubectl look for kubeconfig? Precedence and side effects

When no specific configuration path is supplied, `kubectl` usually reads `~/.kube/config` for the current user. The `KUBECONFIG` environment variable can specify one or more files; Kubernetes clients follow merge rules across those sources. The `--kubeconfig` flag specifies **a single file** for the running command.

| Specification method | Scope of effect | When to use |
|---|---|---|
| Nothing specified | Uses default kubeconfig/environment variable and `current-context` | Use only for read operations when you already understand the config |
| `KUBECONFIG=/path/to/file` | Affects commands run in that shell environment and child processes | Isolating configuration for a session or job |
| `kubectl --kubeconfig /path/to/file ...` | Only that `kubectl` command uses the specified file | CI or scripts requiring an explicit fixed configuration |
| `kubectl --context staging-orders ...` | Specifies context for **that command only**, without changing `current-context` | Controlled read and change commands |
| `kubectl -n orders-staging ...` | Specifies namespace for commands applying to namespaced resources | Avoiding reliance on a default namespace |

**Do not confuse `--kubeconfig` with `--context`:** the kubeconfig path determines **which file to read**; the context determines **which cluster + user + namespace tuple inside that file to use**. If the file does not contain the context you named, the command will fail.

### 3.1. KUBECONFIG can contain multiple paths

On Linux/macOS, paths in `KUBECONFIG` are separated by a colon (`:`). On Windows, the separator is a semicolon (`;`). When merging files, duplicate keys can affect cluster/user/context selection according to kubeconfig merge rules.

Illustrative examples:

```bash
# Bash, Linux/macOS; replace with your file paths
export KUBECONFIG="/path/to/team-dev.yaml:/path/to/team-staging.yaml"
kubectl config get-contexts
```

```powershell
# PowerShell, Windows; illustrative paths under your control
$env:KUBECONFIG = "C:\kube\team-dev.yaml;C:\kube\team-staging.yaml"
kubectl config get-contexts
```

In CI or multi-file environments, use a dedicated kubeconfig per job/environment to reduce duplicate context names and unintended changes. **Do not modify or delete shared kubeconfig files without knowing who depends on them.**

### 3.2. Be careful when viewing kubeconfig contents

`kubectl config view` normally redacts sensitive authentication fields, whereas `--raw` can expose credentials in the output. Never send a full kubeconfig, token, or certificate key to CI logs, issue trackers, or learning materials.

In addition, kubeconfig can contain an **exec credential plugin**: the client runs a local program to obtain credentials. Therefore, a kubeconfig from an untrusted source poses a risk the moment it is used to connect. Only accept kubeconfigs and auth plugins from verified sources per organizational policy.

## 4. Reading contexts without modifying the cluster

The commands below are useful when opening a new terminal, switching repositories, changing VPNs, or returning to Kubernetes work after a break.

### 4.1. Listing all contexts and checking the active context

```bash
# List context names, cluster aliases, authinfo aliases, and default namespaces
kubectl config get-contexts

# Print only the current-context name
kubectl config current-context

# Inspect a specific context in kubeconfig
kubectl config get-contexts staging-orders
```

Example fictitious output:

```text
CURRENT   NAME                       CLUSTER              AUTHINFO           NAMESPACE
*         staging-orders             staging-cluster      staging-deployer   orders-staging
          production-orders-readonly production-cluster   production-viewer  orders
```

**The `*` marks the current default context in kubeconfig, not a guarantee that the environment is safe.** `CLUSTER` and `AUTHINFO` are aliases in the file. A context name can be mislabeled or point to a different endpoint after kubeconfig is updated.

### 4.2. Viewing the endpoint attached to a context

For the currently selected context, view its minified configuration:

```bash
kubectl config view --minify

# Extract only the API server URL of the current default context
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
```

Understand the difference between an **alias name** and an **API server URL**. For example, alias `staging-cluster` might point to `https://10.0.0.20:6443` or a DNS name behind a load balancer; this URL should match the environment details provided by your infrastructure team.

An endpoint name containing `staging` is only a hint, **not absolute proof**. There may be proxies, load balancers, tunnels, or misconfigurations. In high-control environments, cross-check the endpoint, CA/TLS, and identifying attributes against a trusted source such as an infrastructure-managed inventory.

### 4.3. Selecting context for one command vs. changing current-context

These two approaches are **different**:

```bash
# Preferred for operations that may affect resources:
# Specify the context on this command only, without changing the default.
kubectl --context staging-orders -n orders-staging get deployments

# Change the default context saved in kubeconfig:
kubectl config use-context staging-orders
```

`use-context` modifies the active selection in kubeconfig; it does **not** update the cluster or permissions, but subsequent commands without `--context` will use the new context. When working across multiple clusters, prefer passing `--context` on mutating commands so intent is explicit in the command itself.

If you need to change a context's default namespace:

```bash
kubectl config set-context staging-orders --namespace=orders-staging
```

This command **edits kubeconfig contents**; it does not create a new namespace, change RBAC, or modify workloads. In shared environments, prefer passing `-n` in commands instead of silently changing the default namespace.

## 5. "Right context" is not enough: verifying the actual cluster

A solid preflight distinguishes three layers:

1. **Client configuration:** Which cluster alias, authinfo alias, and default namespace does the context point to?
2. **API endpoint and readiness:** Is the API endpoint reachable over the network/TLS and responding to requests right now?
3. **Actual identity and permission scope:** Who does the API recognize the client as, and is it authorized to read/write that resource type in the target namespace?

```mermaid
flowchart TD
    START["Preparing a mutating operation"] --> CFG["Check kubeconfig / context<br/>cluster alias, user alias, namespace"]
    CFG --> EP["Cross-check endpoint, CA, and<br/>cluster identifiers with inventory"]
    EP --> NET["Check API connectivity<br/>kubectl cluster-info / get nodes"]
    NET --> AUTH["Verify identity and RBAC<br/>auth whoami / auth can-i"]
    AUTH --> NS["Confirm target namespace<br/>and specific resources"]
    NS --> PREVIEW["Review manifest + server dry-run<br/>+ diff in target cluster"]
    PREVIEW --> DECIDE{"Everything matches<br/>and operation is permitted?"}
    DECIDE -->|Yes| APPLY["Apply with explicit --context,<br/>-n or explicit namespace"]
    DECIDE -->|No| STOP["Stop and investigate cause"]
    APPLY --> VERIFY["Re-read workload, events,<br/>rollout, endpoints"]
```

### 5.1. Checking the API endpoint and cluster status

```bash
# Read-only commands with explicit context
kubectl --context staging-orders cluster-info
kubectl --context staging-orders get nodes -o wide
kubectl --context staging-orders get namespaces
```

`cluster-info` helps verify which control plane and related services the client is contacting. `get nodes` shows registered Nodes and basic statuses. **Neither command guarantees that all applications, DNS, CSI, Service dataplane, or Nodes are healthy.** If Node read permission is missing, `get nodes` can be denied by RBAC even when the cluster is running normally.

To check whether the API server reports itself ready, in an environment where you are authorized you can try:

```bash
kubectl --context staging-orders get --raw='/readyz'
```

The `/readyz` endpoint is a readiness signal for the **API server**, not an end-to-end check of every workload. An `ok` response does not prove you chose the right environment. Cross-checking the endpoint, certificate, and inventory details is still required.

### 5.2. Using an organization-verified cluster identifier

Many organizations maintain an inventory table listing environment, endpoint, CA/trust, account, permitted namespaces, cluster name, and verification labels/identifiers. Compare your `kubectl` configuration against that **trusted source**.

In a lab environment, the UID of a system namespace can serve as a technical hint to distinguish two existing clusters:

```bash
kubectl --context staging-orders get namespace kube-system \
  -o jsonpath='{.metadata.uid}{"\n"}'
```

The UID differs across fresh namespace/cluster creations and is not a cryptographically signed identifier. **Do not treat it as standalone security proof**, and do not require everyone to have read access to system namespaces; RBAC policies may deny it. A properly maintained inventory remains the primary authority.

### 5.3. Verifying actual identity and RBAC permissions

The alias `user: staging-deployer` in kubeconfig may represent an exec plugin, certificate, or runtime-fetched token. The alias is **not guaranteed to equal the username seen by the API server**.

If supported by your cluster and `kubectl` version:

```bash
kubectl --context staging-orders auth whoami
```

This command can use SelfSubjectReview to ask the API server about your identity. On older API versions or where permissions/policies restrict it, the command may fail; in that case verify identity through your IAM/OIDC mechanism and organization-approved administrative tools. Never assume "authenticated as expected" solely from the authinfo name.

Check both read and write permissions for **the exact resource and namespace**:

```bash
# These commands only check permissions; they do not create a Deployment
kubectl --context staging-orders auth can-i get deployments \
  --namespace orders-staging
kubectl --context staging-orders auth can-i create deployments \
  --namespace orders-staging
kubectl --context staging-orders auth can-i patch deployments \
  --namespace orders-staging
kubectl --context staging-orders auth can-i delete deployments \
  --namespace orders-staging
```

`auth can-i` is a useful authorization check, but it does not evaluate every admission webhook, quota, constraint, or downstream action a controller must perform later. Having `create` does not guarantee `patch` or `delete`; `kubectl apply` typically requires create and/or update/patch permissions depending on the resource and existing state.

**Important:** broader permissions in examples are only for illustrating questions. In real deployments, follow **least privilege**. If a user is not authorized to modify the target cluster, do not use a higher-privileged admin kubeconfig just to bypass the process.

## 6. Verifying namespace and resources before making changes

Having the right API address with the wrong namespace can still impact a different service. For example, `orders-staging` and `orders` may both have a Deployment named `api`, with very different consequences.

```bash
# Confirm target namespace exists
kubectl --context staging-orders get namespace orders-staging

# Inspect resources in the right namespace
kubectl --context staging-orders -n orders-staging get deployments
kubectl --context staging-orders -n orders-staging get services
kubectl --context staging-orders -n orders-staging get pods -o wide

# Inspect a specific Deployment
kubectl --context staging-orders -n orders-staging \
  get deployment orders-api -o yaml
```

In the Deployment output, inspect `metadata.name`, `metadata.namespace`, `spec.replicas`, image, labels and selectors, `status` conditions, and observed generation. A resource not existing yet may be the **expected state before initial creation**; do not switch to another namespace just because `get` returns `NotFound`.

### 6.1. Avoiding misinterpretation of empty output

`kubectl get pods` only shows Pods in the current default namespace. When it outputs `No resources found`, there are at least three possibilities:

- There are no Pods in that namespace.
- The currently selected namespace is not the one you intended to inspect.
- You are looking at the right namespace name but in the wrong cluster/context.

`get pods -A` can help search more broadly **if permitted**, but should not become the default in mutating scripts. Always return to explicitly identifying the target object and scope.

### 6.2. Multi-resource manifests can exceed namespace scope

A YAML directory may contain Deployments, Services, ConfigMaps, as well as Namespaces, ClusterRoles, ClusterRoleBindings, or CRDs. The command:

```bash
kubectl --context staging-orders -n orders-staging apply -f ./manifests/
```

can touch **cluster-scoped resources**, depending on its contents. Adding `-n` does not constrain the scope of cluster-scoped resources. Before applying, review all selected files, kinds, `metadata.namespace`, names, labels, and any changes generated by Helm/Kustomize.

Pay special attention to high-impact operations: `delete -A`, `delete namespace`, `drain node`, `cordon`, bulk `rollout restart`, `scale --replicas=0`, and StorageClass or cluster-wide RBAC changes. Apply them only after confirming the target and actual scope.

## 7. Change preflight: preview before applying

Once cluster, identity, and namespace are verified, a sound workflow is:

1. Read the intended manifest or Helm/Kustomize output.
2. Verify files target the right environment and inspect any cluster-scoped resources.
3. Use client dry-run when needed to check local object construction.
4. Use **server-side dry-run** so the API server/admission checks a request without persisting changes, when supported.
5. View the **diff** against current state.
6. Confirm the change decision via your review process, then apply with explicit context/namespace.
7. Re-read `status`, rollout, events, and application signals.

### 7.1. Example ConfigMap with explicit namespace

Assume namespace `orders-staging` already exists. Save `example-configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rollout-preflight-demo
  namespace: orders-staging
  labels:
    app.kubernetes.io/part-of: orders-staging
data:
  purpose: "preflight example"
  version: "1"
```

This ConfigMap stores only non-secret configuration data. For sensitive information, never put tokens/passwords in a ConfigMap; follow appropriate Secret policies or secret management systems.

### 7.2. Testing a manifest without persisting to the cluster

```bash
# Client dry-run: tests object construction, does not persist to cluster
kubectl --context staging-orders -n orders-staging \
  apply --dry-run=client -f example-configmap.yaml -o yaml

# Server dry-run: API server runs validation/applicable admission,
# without saving the configuration if the request is supported.
kubectl --context staging-orders -n orders-staging \
  apply --dry-run=server -f example-configmap.yaml -o yaml
```

**Key differences:**

| Check method | Contacts API server? | What it verifies | Limitations |
|---|---|---|---|
| `--dry-run=client` | Does not persist objects; server contact varies by command/discovery | Manifest construction and partial client-side validation | Does not fully verify RBAC, admission, quota, or live state |
| `--dry-run=server` | Yes | Server validation, permissions, and dry-run-compatible admission | May be rejected if a webhook does not support dry-run; does not run controllers like a real rollout |
| `kubectl diff -f ...` | Yes | Intended difference between declared object and live state | Does not guarantee side effects, data integrity, readiness, or final rollout outcome |

Server-side dry-run requires **the target namespace and relevant APIs to be ready**; for a manifest creating both a new Namespace and resources inside it, dry-running the whole set may report that the namespace does not exist yet. In that case, do not ignore errors unconditionally: split bootstrap/reconciliation steps appropriately.

Admission webhooks must declare/support dry-run handling. A passing dry-run **does not guarantee that the actual apply or downstream controllers will complete successfully**.

### 7.3. Viewing diff and understanding exit codes

```bash
kubectl --context staging-orders -n orders-staging \
  diff -f example-configmap.yaml
```

For `kubectl diff`, the standard convention is:

- Exit code **0**: no differences.
- Exit code **1**: differences exist.
- Exit code **greater than 1**: an error occurred while computing the diff.

This matters in CI: if a script treats every non-zero exit code as failure, it can mistake "changes ready for review" for a "command error". Conversely, real errors must never be ignored just to let a pipeline continue.

**Diff is a preview, not a change decision.** Check impacts on stateful workloads, volumes, database migrations, secrets, NetworkPolicies, or RBAC using additional criteria.

### 7.4. Applying and verifying afterward

Execute only on an authorized cluster/namespace and after review:

```bash
kubectl --context staging-orders -n orders-staging \
  apply -f example-configmap.yaml

kubectl --context staging-orders -n orders-staging \
  get configmap rollout-preflight-demo -o yaml
```

For a Deployment, also run:

```bash
kubectl --context staging-orders -n orders-staging \
  rollout status deployment/orders-api --timeout=180s

kubectl --context staging-orders -n orders-staging \
  get deployments,pods,services -o wide

kubectl --context staging-orders -n orders-staging \
  get events --sort-by=.metadata.creationTimestamp
```

Use the rollout command only when that Deployment exists and you just made a relevant change. `rollout status` succeeding means the Deployment met Kubernetes rollout criteria; it **does not prove all business requests, storage, networking, or data are working properly**. Check application health/metrics and actual behavior.

## 8. Why use --context and -n in mutating commands?

Compare these two commands:

```bash
# Implicitly depends on current-context and default namespace
kubectl apply -f ./manifests/deployment.yaml

# Explicitly shows the target to modify
kubectl --context staging-orders \
  --namespace orders-staging \
  apply -f ./manifests/deployment.yaml
```

The second approach makes intent clearer in shell history, PR scripts, and CI logs. It also reduces the risk of error when another operation has changed `current-context`. However, it **does not replace reviewing the manifest**: if the file contains cluster-scoped resources, policies, or multiple namespaces, you still must verify the entire scope.

### 8.1. Bash script with explicit stop conditions

The example below only **checks the target** and does not apply changes automatically. Run in Bash on an operator workstation:

```bash
#!/usr/bin/env bash
set -euo pipefail

TARGET_CONTEXT="staging-orders"
TARGET_NAMESPACE="orders-staging"
EXPECTED_CONTEXT="staging-orders"

if [[ "$TARGET_CONTEXT" != "$EXPECTED_CONTEXT" ]]; then
  echo "Context does not match confirmed target" >&2
  exit 1
fi

kubectl config get-contexts "$TARGET_CONTEXT"
kubectl --context "$TARGET_CONTEXT" cluster-info
kubectl --context "$TARGET_CONTEXT" get namespace "$TARGET_NAMESPACE"
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" get deployments
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i create configmaps
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i patch configmaps

echo "Read-only checks completed; cross-check cluster and permissions before making changes."
```

**Important limitation:** both `TARGET_CONTEXT` and `EXPECTED_CONTEXT` in the example are strings set by the author, so comparing them only guards against variable typos; it **does not authenticate the cluster identity**. In production systems, pair endpoint/CA checks against a trusted inventory, caller permissions, and an out-of-band confirmation workflow. Moreover, `kubectl auth can-i` typically outputs `yes` or `no`; the script above does not automatically treat `no` as a hard failure because it is an observational illustration. Automation scripts that gate changes must explicitly inspect and enforce authorization output.

### 8.2. PowerShell: different variable syntax from Bash

On Windows/PowerShell, a simple read-only check:

```powershell
$TargetContext = "staging-orders"
$TargetNamespace = "orders-staging"

kubectl config get-contexts $TargetContext
kubectl --context $TargetContext cluster-info
kubectl --context $TargetContext get namespace $TargetNamespace
kubectl --context $TargetContext -n $TargetNamespace get deployments
kubectl --context $TargetContext -n $TargetNamespace auth can-i create configmaps
```

When writing production PowerShell scripts, check `$LASTEXITCODE` after external commands and abort on failure; do not assume `$?` always captures the full exit meaning of an external CLI.

### 8.3. Helm and CI/CD have their own context options

When using Helm:

```bash
helm --kube-context staging-orders --namespace orders-staging \
  list
```

Helm uses `--kube-context` instead of `kubectl --context` in the example above. Likewise, GitOps/CI may use a separate kubeconfig or service account; choosing the right context in your personal terminal **does not guarantee the pipeline will apply to that cluster**. Always check both the target configuration and the pipeline's actual execution identity/permissions.

## 9. Controlled practice on kind: two contexts and one change target

This lab only requires **a local kind cluster created by yourself**. If you already have an authorized personal lab cluster, you may skip the kind creation step and adjust the context name accordingly. The goal is accurate context selection; no production cluster or corporate admin access is needed.

### 9.1. Prerequisites and notes

You need:

- `kubectl` and `kind` installed locally.
- Docker or a container engine supported by kind, along with CPU/RAM/disk resources for a lab cluster.
- Permission to create/delete local clusters and pull the required Node image.
- No existing kind cluster named `context-safety-lab` in use by someone else.

Check beforehand:

```bash
kubectl version --client
kind version
kind get clusters
```

Only after confirming no cluster with that name belongs to someone else, create it:

```bash
kind create cluster --name context-safety-lab
```

After creation, kind typically adds context `kind-context-safety-lab` to kubeconfig and may set it as `current-context`. **Do not rely on kind automatically selecting the context**; subsequent steps use explicit context names.

### 9.2. Inspecting and verifying the lab target

```bash
kubectl config get-contexts
kubectl config current-context
kubectl config get-contexts kind-context-safety-lab

kubectl --context kind-context-safety-lab cluster-info
kubectl --context kind-context-safety-lab get nodes -o wide
kubectl --context kind-context-safety-lab get namespaces
```

Record:

- Lab context name.
- Cluster/user aliases used by the context.
- API endpoint reported by the cluster.
- Whether the Node is Ready.
- Default namespace of the context (if any).

If another cluster has a similar name, **do not use the context name as sole proof**. In the lab, also check the `kube-system` namespace and kubeconfig details of the cluster you just created to confirm.

### 9.3. Create the lab namespace only after confirming the target

Namespace `context-guard-lab` is dedicated to this practice exercise. Before creating it, check:

```bash
kubectl --context kind-context-safety-lab get namespace context-guard-lab
```

If you see `NotFound` as expected and are certain the cluster you created is your lab, create the namespace:

```bash
kubectl --context kind-context-safety-lab \
  create namespace context-guard-lab

kubectl --context kind-context-safety-lab \
  get namespace context-guard-lab
```

If the namespace **already exists** or contains someone else's resources, do not use it for the lab; pick another dedicated namespace you own and update all examples accordingly. `create namespace` is a cluster mutation, so the target must still be confirmed first.

### 9.4. Create a ConfigMap file to practice dry-run and diff

Save `context-guard.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: context-guard-demo
  namespace: context-guard-lab
  labels:
    app.kubernetes.io/part-of: context-safety-lab
data:
  purpose: "verify-context-and-namespace"
  owner: "kubernetes-learning-lab"
```

This ConfigMap contains no secrets. Review `kind`, `metadata.name`, and `metadata.namespace` before sending it to the cluster.

Check permissions and run dry-run/diff:

```bash
kubectl --context kind-context-safety-lab \
  auth can-i create configmaps -n context-guard-lab

kubectl --context kind-context-safety-lab -n context-guard-lab \
  apply --dry-run=server -f context-guard.yaml -o yaml

kubectl --context kind-context-safety-lab -n context-guard-lab \
  diff -f context-guard.yaml
```

So far, **no ConfigMap has been persisted because of dry-run/diff**. `diff` may return exit code 1 to indicate pending changes—that is normal output to inspect. If dry-run is rejected, stop and investigate why before deciding how to proceed.

Apply to the verified target after cross-checking:

```bash
kubectl --context kind-context-safety-lab -n context-guard-lab \
  apply -f context-guard.yaml

kubectl --context kind-context-safety-lab -n context-guard-lab \
  get configmap context-guard-demo -o yaml

kubectl --context kind-context-safety-lab -n context-guard-lab \
  diff -f context-guard.yaml
```

After applying, a subsequent diff usually shows no differences if the manifest and live object match. If another configuration management system modifies the object concurrently, the result may differ. This scenario illustrates **right target + preflight check + post-apply verification**.

### 9.5. Testing behavior when a context does not exist

You do not need a second cluster to observe a context selection failure. Invoke a deliberately nonexistent context:

```bash
kubectl --context context-khong-ton-tai \
  get pods -n context-guard-lab
```

The command must fail reporting that the context was not found in kubeconfig, and **should never silently fall back to `current-context`**. In scripts or pipelines, this error must halt mutating operations rather than stripping `--context` and retrying.

Similarly, try querying the wrong namespace using a **read-only command**:

```bash
kubectl --context kind-context-safety-lab \
  get configmap context-guard-demo -n default
```

Receiving `NotFound` does not mean the ConfigMap was never created: it lives in `context-guard-lab`. This is an important lesson when viewing logs or diagnosing workloads.

### 9.6. Cleaning up the right cluster

Only when both cluster `context-safety-lab` and namespace `context-guard-lab` were created by you for this lesson:

```bash
# Re-confirm target before deleting
kubectl --context kind-context-safety-lab cluster-info
kubectl --context kind-context-safety-lab -n context-guard-lab \
  get configmaps

# Delete only the lab ConfigMap
kubectl --context kind-context-safety-lab -n context-guard-lab \
  delete configmap context-guard-demo

# If this namespace is strictly for the lab and holds no other resources
kubectl --context kind-context-safety-lab \
  delete namespace context-guard-lab

# Delete the kind cluster only if created solely for the lab with no data to keep
kind delete cluster --name context-safety-lab
```

Deleting a namespace deletes resources within that namespace; deleting a kind cluster is a broader action that removes **the entire local cluster** of that name. Never run cleanup commands on a cluster used by others.

## 10. Common context selection errors and diagnosis

| Symptom | Possibilities to check | Next step |
|---|---|---|
| `current-context is not set` | Kubeconfig has no default selection | `kubectl config get-contexts`; pass explicit `--context` |
| `context ... does not exist` | Wrong context name or kubeconfig file lacks that context | Check `--kubeconfig`, `KUBECONFIG`, and contexts inside the file |
| `The connection to the server ... was refused` | API endpoint not accepting connections, cluster stopped, or wrong proxy/VPN | Check endpoint, network, cluster status; do not switch context to another environment automatically |
| `i/o timeout` or DNS error | API endpoint unreachable from machine | Check DNS, VPN, routing, firewall, and API address |
| `x509: certificate signed by unknown authority` | CA/TLS mismatch or connected to wrong endpoint | Verify kubeconfig and CA from a trusted source; do not disable TLS verification |
| `Unauthorized` | Invalid/expired credential or missing authentication | Check plugin/IAM/session and token/certificate per procedure |
| `Forbidden` | Identity may be authenticated but denied by RBAC/admission | `kubectl auth can-i`, Role/RoleBinding, and applicable policies |
| `namespace ... not found` | Namespace does not exist or wrong name/cluster | Check name, context, namespace; do not auto-create in production |
| `No resources found` | Wrong namespace, wrong context, or genuinely empty | Check `-n`, `get-contexts`, and target inventory |
| `kubectl top` has no metrics | Metrics API/Metrics Server missing or failing | Check add-on and APIService; do not immediately blame context |
| Manifest applied but rollout stuck | Controller accepted config but Pods are not Ready | Check Deployment status, Pod events, image, scheduling, readiness |
| Operation succeeded on the wrong cluster | Wrong default context or kubeconfig changed | Check audit logs/change records; handle incident per runbook and assess impact scope |

### 10.1. Distinguishing connectivity, authentication, and authorization errors

`kubectl cluster-info` can fail because the API is unreachable; `Unauthorized` indicates an authentication issue; `Forbidden` usually means the request was denied by permissions or enforced policies. The three error classes require different responses.

**Do not bypass errors with `--insecure-skip-tls-verify`.** Doing so disables TLS verification of the API endpoint's identity and can lead the client to connect to an untrusted target. Fix the CA, hostname, or endpoint using verified environment information.

### 10.2. Never "fix" errors by dropping --context

A script that encounters `context not found` and retries `kubectl apply` **without `--context`** is dangerous: the command may hit a different default cluster. The rule to enforce is **stop if preflight fails** and investigate the configuration, never proceed against an unidentified target.

Likewise, if the target namespace does not exist, do not pick `default` or a similarly named namespace just to "make it run". Verify the namespace from the change request or approved inventory.

## 11. Asynchronous behavior: re-checking after making changes

Even when context, namespace, and RBAC are all accurate, Kubernetes still operates on **desired state**. `kubectl apply` submits configuration; controllers, the scheduler, kubelet, and networking/storage components reconcile asynchronously afterward.

Example Deployment setting `replicas: 3`:

```mermaid
sequenceDiagram
    participant O as Operator / CI
    participant A as Target context kube-apiserver
    participant C as Deployment / ReplicaSet controllers
    participant S as Scheduler / kubelet
    O->>A: apply Deployment (spec.replicas=3)
    A-->>O: API accepts configuration
    A-->>C: Desired state changed
    C->>A: Create ReplicaSet / Pods
    A-->>S: Pods need Node scheduling and execution
    S->>A: Pod status / readiness
    O->>A: get deployment, rollout status, events
    A-->>O: Latest observed state
```

If `kubectl apply` succeeds while `status.readyReplicas=1`, the cause may be image pull failure, quota, insufficient CPU/RAM, failed readiness, or unmounted volumes. **Do not treat successful context selection as sufficient release verification.**

Questions to ask after a change:

- Do `metadata.generation` and `status.observedGeneration` show the controller has observed the latest spec version?
- Have Ready/Available replica counts reached the target?
- Which Nodes did the scheduler assign Pods to? Are any Pods `Pending`, `CrashLoopBackOff`, or `ImagePullBackOff`?
- Do Service/EndpointSlices have ready backends? Are DNS, network policies, and routing working?
- If PVCs exist, are volumes `Bound` and mounted? Would data require separate rollback or recovery?
- Are error rates, latency, business metrics, and alerts within acceptable thresholds?

This directly connects the kubeconfig workflow to Kubernetes rollout operations, monitoring, and troubleshooting.

## 12. Team workflows and automation

An individual may remember to switch contexts, but multi-team environments or CI/CD require reviewable, repeatable safeguards. One way to structure it:

| Step | Evidence to store/read | Reason |
|---|---|---|
| Specify target environment | Cluster ID/endpoint from inventory, context, or environment-specific kubeconfig | Avoid guessing from branch/repo names |
| Specify deployment identity | Least-privilege ServiceAccount/IAM/OIDC principal | Limit blast radius if target is wrong |
| Specify namespace/resources | Reviewed manifests and namespaces, list of cluster-scoped resources | Avoid falling into `default` or broad impact |
| Inspect environment before mutation | Read API/Node/namespace, permissions, cluster metadata | Catch configuration drift early |
| Preview changes | Server dry-run, diff, Helm/Kustomize rendered output | Help reviewers see what will change |
| Controlled apply | Explicit `--context`, `-n` / job-dedicated kubeconfig | Make target traceable and reproducible |
| Verify state | Rollout, Pods, Events, Services, application metrics | Evaluate actual behavior, not just API response |
| Record outcome | Audit logs, manifest version, rollback decision if any | Enable investigation and recovery |

### 12.1. Do not share high privileges between production and staging

Even if scripts guard the context, a kubeconfig holding `cluster-admin` across multiple clusters creates severe risk if misconfigured. Risk reduction measures:

- Separate credentials by environment, preferring short-lived identities and least-privilege RBAC.
- Restrict production write access to approved pipelines/approvals rather than granting broad local write access.
- Use scoped kubeconfig/CI secrets; avoid logging tokens or uploading raw kubeconfigs.
- For high-risk operations, require reviewing the resource list, namespaces, and diff before applying.
- Combine admission policies, policy-as-code, or separate cluster-scoped permissions when defense-in-depth is needed.

### 12.2. Distinguishing human approval from technical verification

Preflight can prove the API server accepts credentials and resources exist, but **it cannot by itself prove "this is the exact environment the change request approved"** without a trusted reference source. Keep a clear link between tickets/PRs, environment inventory, context/kubeconfig, and deployment identity.

In CI/CD, avoid scripts that automatically pick the first context whose name contains `prod` or `staging`. Specify the exact cluster ID/endpoint and assigned credential for the job, and fail closed if any precondition does not match.

## 13. End-to-end scenario: releasing a Deployment to staging

Suppose the team needs to update `orders-api` from image `v2.3.0` to `v2.3.1` on the staging cluster in namespace `orders-staging`. The workload includes a Deployment, Service, ConfigMap, and HPA.

**Step 1 – Confirm target:** read the change request, check the infrastructure team's inventory, inspect `kubectl config get-contexts staging-orders` and the API address. Pass `--context staging-orders` in every command.

**Step 2 – Confirm namespace and identity:** run `kubectl --context staging-orders get namespace orders-staging`, `auth whoami` if available, and `auth can-i patch deployments -n orders-staging`. If permissions are missing, follow the proper access request process.

**Step 3 – Inspect current system state:** inspect the Deployment, Ready Pods, Service, EndpointSlices, HPA, and Events. If the workload was already failing before release, record it so pre-existing issues are not confused with the new change.

**Step 4 – Review manifest:** check image tag/digest, requests/limits, readiness, rollout strategy, and config variables; verify no unintended CRDs/ClusterRoles/Namespaces are included. Note that an HPA may manage replica counts, so avoid forcing conflicting `spec.replicas` values in the pipeline.

**Step 5 – Preview:** run server dry-run and diff using the target context/namespace; if admission or schema errors appear, fix the manifest rather than skipping checks.

**Step 6 – Apply and observe:** monitor `kubectl rollout status`, `get pods`, `describe deployment`, Events, and application metrics. With an invalid image, Kubernetes may keep retrying rather than auto-fixing the tag; fix the configuration or roll back per procedure.

**Step 7 – Record:** log the change outcome, commit/manifest path, and rollout/business verification evidence so others know the exact cluster, namespace, and version deployed.

This workflow demonstrates the true purpose of safe context selection: **every change reaches the right destination, with the right permissions, targeting the right resources, and is verified until the workload meets its desired state**.

## 14. Self-check

### Short questions

1. A kubeconfig has two clusters, three users, and four contexts. Which components does a context contain, and what role does `current-context` play?
2. Why does a context named `prod-readonly` not prove the account cannot modify production?
3. How does `kubectl config use-context staging-orders` differ from `kubectl --context staging-orders get pods`?
4. If `kubectl get pods` returns `No resources found`, what three possibilities should you check before concluding the cluster has no Pods?
5. Why does `--namespace orders-staging` not protect against an operation creating a ClusterRole?
6. What does `kubectl auth whoami` reveal that differs from the user alias name in kubeconfig?
7. Why is `kubectl diff` returning exit code 1 not necessarily an error?
8. Does a passing server-side dry-run prove the Deployment will have enough Ready Pods? Why or why not?
9. Why should you not use `--insecure-skip-tls-verify` as a "quick fix" for certificate errors?
10. When a context does not exist, should a script drop `--context` and retry `apply`?

### Failure analysis exercises

| Scenario | What to do first |
|---|---|
| You are in the staging repo, but `current-context` is production | Stop mutations, pass the staging context explicitly, and verify the cluster |
| Context `staging-orders` has cluster alias `test` | Cross-check API endpoint/CA against inventory; alias alone is inconclusive |
| `kubectl --context staging-orders get nodes` returns `Forbidden` | Check RBAC; do not conclude Nodes are broken or self-escalate to high privileges |
| `kubectl -n orders-staging get pods` returns empty | Confirm context, namespace, and correct workload/selector |
| `kubectl apply --dry-run=server` fails with Namespace not found | Confirm Namespace creation workflow first; do not blindly apply to another namespace |
| `kubectl diff` shows unintended ClusterRole changes | Stop to review cluster-scoped impact and approval authority |
| Deployment apply succeeds, but new Pod enters `ImagePullBackOff` | Investigate image/registry, Events, rollout; do not equate API success with rollout success |
| HPA changes replicas after pipeline applies Deployment | Identify that HPA owns `spec.replicas`; avoid conflicting writers |

### Advanced practical exercises

In the lab from section 9, answer with commands and evidence:

- From any context, using only **read** commands, how do you inspect the currently selected API server endpoint?
- How do you send `get configmap context-guard-demo` to the right cluster/namespace **without changing `current-context`**?
- How do you produce a preview of a ConfigMap validated by the API server without saving it to the cluster?
- How do you distinguish `NotFound` caused by the wrong namespace from `context does not exist` caused by the wrong kubeconfig?
- After an `apply`, what must you inspect to prove the object exists in the right namespace?

## 15. Summary

**A context is a client selection comprising a cluster, an authentication identity, and a default namespace; kubeconfig is where those selections are stored.** `kubectl` does not infer the environment from repositories or manifest filenames. Before making changes, identify the context/kubeconfig, verify the API endpoint and cluster identity against a trusted source, and confirm the target namespace, resources, and actual permissions.

Prefer **explicit `--context` and `--namespace`** for mutating operations; review manifests, run server-side dry-run and diff when appropriate, and verify state after applying. Remember that a context name is only an alias, `-n` does not constrain cluster-scoped resources, and API acceptance of a change does not mean Pods, Deployments, or Services are ready.

This discipline forms the foundation for deploying, updating, monitoring, autoscaling, and troubleshooting Kubernetes by **desired state**, with safer control over operational scope and permissions.
