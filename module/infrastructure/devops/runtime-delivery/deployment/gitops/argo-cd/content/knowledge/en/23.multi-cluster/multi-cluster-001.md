# Registering a Cluster via CLI or Declarative Secret

Registering a cluster with Argo CD means providing the identity, endpoint, and authentication configuration so that Argo CD can connect to that cluster's Kubernetes API. After registration, an Application can select the cluster as a destination; whether deployment is permitted continues to depend on the AppProject and the Kubernetes permissions of the provided credential.

In the **DEVOPS_ARGO_CD** module, this operation extends GitOps from a single cluster to multiple clusters: Git still stores the desired state, while Argo CD uses the appropriate connection configuration to reconcile and distribute manifests to each target. Registration does not create a Kubernetes cluster, does not install Argo CD onto the target cluster, and does not automatically deploy all repositories to the new cluster.

This lesson presents two paths: `argocd cluster add` to register via the CLI, and a Secret with an identifying label to declare the configuration. The hands-on section uses one Argo CD management cluster and one test workload cluster. The illustrative context names, addresses, and credentials must be replaced with real environment data before running.

## 1. Distinguishing the management cluster and the target cluster

Suppose Argo CD runs in the `management` cluster, in the `argocd` namespace. The application will be distributed to the `workload-dev` cluster, in the `team-a` namespace.

```mermaid
flowchart LR
    U[Operator workstation and kubeconfig] -->|bootstrap permissions| K[Kubernetes API workload-dev]
    U -->|register via Argo CD API| A[Argo CD in management]
    S[Cluster Secret in argocd namespace] --> A
    G[Git: application manifests] --> A
    A -->|TLS, credential, and Kubernetes RBAC| K
    K --> N[team-a namespace and workload]
```

There are three connections to distinguish:

| Connection | Who uses it | Purpose |
|---|---|---|
| Operator workstation → Argo CD API | `argocd` CLI | Create cluster configuration, view Applications, request sync |
| Operator workstation → Target Kubernetes API | `kubectl` or CLI bootstrap | Create ServiceAccount, Role, Binding, or retrieve connection information |
| Argo CD components → Target Kubernetes API | Controller and components needing cluster access | Read state, perform authorized Kubernetes operations |

The fact that a personal workstation can reach a cluster does not prove that the Argo CD Pod can reach it. A kubeconfig pointing to `127.0.0.1`, a local SSH tunnel, or an endpoint only available on a laptop VPN may work from the operator workstation but cannot be used from Argo CD.

Conversely, a personal kubeconfig does not necessarily get copied verbatim into Argo CD. When registering via the standard ServiceAccount path, the credential used to bootstrap and the long-lived credential used for reconciliation are two different identities. You need to know exactly which identity the target API server sees.

## 2. Two registration methods and their corresponding responsibilities

| Aspect | `argocd cluster add` CLI | Declarative Secret |
|---|---|---|
| Primary target of the request | Argo CD API, while potentially bootstrapping the target cluster | Kubernetes API of the management cluster |
| Input | Context in kubeconfig, registration flags | Server, name, config JSON, and metadata |
| Permission granting on target cluster | The default path can create a ServiceAccount and RBAC | Must be prepared separately beforehand |
| Lifecycle management | Need to identify changes created by the CLI | Can be integrated into declarative sources and secret management systems |
| Configuration recovery | Need to preserve inventory and credential source | Can be recreated from a protected declarative source |
| Common risks | Selecting the wrong context or granting broader permissions than intended | Secret matches schema but endpoint, token, or RBAC is wrong |

The [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/) documentation describes the CLI as an operation to connect a cluster and install the necessary resources, so appropriate bootstrap permissions are required. With [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters), the Secret only describes how to connect; it does not run an automatic permission-granting step on the target cluster.

Both paths ultimately lead to the cluster configuration that Argo CD uses. Do not manage the same registration concurrently through multiple independent pipelines without defining an owner. If Git overwrites the Secret every few minutes while the CLI updates the token, the new credential may be overwritten by the declarative source.

## 3. Checking inputs and network path before registering

Record at least the following information:

- Context of the management cluster and context of the target cluster.
- Namespace where Argo CD stores cluster configurations.
- API server URL reachable by Argo CD itself.
- Trusted CA and hostname protected by the API server certificate.
- Authentication mechanism: token, client certificate, or an appropriate identity integration.
- Allowed namespaces/resources to manage and who is responsible for credential rotation.

Initial inspection commands do not need to print credentials:

```bash
kubectl config get-contexts
kubectl --context management -n argocd get pods
kubectl --context workload-dev get namespace team-a
kubectl --context workload-dev get --raw=/version
argocd version
argocd context
argocd cluster add --help
```

If the `team-a` namespace does not exist yet, create it as an intentional part of bootstrap. In this lab, the workload namespace is created beforehand; the Application does not need to be granted cluster-wide Namespace creation permissions.

Check DNS, routes, firewalls, NetworkPolicy, and proxies in the direction from where Argo CD runs to the target API server. For a private endpoint, private network connectivity or appropriate routing is typically required. Opening the Argo CD UI from a browser does not solve this network path.

`https://kubernetes.default.svc` is the internal endpoint of the cluster where the client is running. If Argo CD is in `management`, that address does not automatically point to `workload-dev`. Do not use `--in-cluster` for a remote cluster just because the target cluster's name contains the word "internal".

TLS has two separate layers: TLS between the CLI and the Argo CD API, and TLS between Argo CD and the target Kubernetes API. The `--insecure` flag used for the CLI-to-Argo CD connection does not fix the target cluster's CA. Fix the endpoint, CA, and hostname properly rather than disabling TLS verification as a default setup.

## 4. Registering via CLI with an explicit namespace scope

First log in to the right Argo CD server using your system's method, for example:

```bash
argocd login argocd.example.com
argocd context
kubectl config get-contexts
```

Select the target context using the verified name. The following example uses the default bootstrap path, but limits managed namespaces to `team-a`:

```bash
argocd cluster add workload-dev \
  --name workload-dev \
  --namespace team-a \
  --label environment=dev
```

This command is a write operation: it can create a ServiceAccount/RBAC on the target cluster and create a registration in Argo CD. Carefully read the permission notice the CLI displays before continuing. Omitting `--namespace` can result in a much broader management scope; only use it when cluster-wide management is intended.

According to the CLI reference, the default ServiceAccount is `argocd-manager` in the default system namespace `kube-system`. Namespace scope can be repeated with multiple `--namespace` flags; `--cluster-resources` applies when the namespace list is restricted and cluster-scoped resources also need to be managed. This lab does not enable this flag. See [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

Some flags to distinguish:

| Flag / Argument | Meaning |
|---|---|
| `workload-dev` argument | Target context in the kubeconfig on the machine running the CLI |
| `--name workload-dev` | Cluster registration name in Argo CD |
| `--kubeconfig <path>` | Choose a different kubeconfig for the bootstrap operation |
| `--namespace team-a` | Workload namespace permitted to be managed |
| `--system-namespace <name>` | Namespace used for the system ServiceAccount |
| `--service-account <name>` | Use a pre-created ServiceAccount instead of the default creation path |
| `--label key=value` | Registration metadata, which can be used by the Cluster generator |
| `--upsert` | Allow overwriting an existing different registration configuration |

Do not use `--upsert` just to bypass an "already exists" error. First inspect the current server, name, owner, and credential. Also do not add `--yes` to the first example: you need to clearly see what bootstrap actions will be performed before automating.

After running, verify:

```bash
argocd cluster list
kubectl --context management -n argocd get secrets \
  -l argocd.argoproj.io/secret-type=cluster
```

The `get secrets` command in table format only lists metadata and does not decode the token. There is no need to dump the entire Secret to the terminal to prove the registration was created.

## 5. Using a pre-created ServiceAccount with the CLI

If the platform team manages RBAC separately, you can create the ServiceAccount and required permissions beforehand and specify it during registration:

```bash
argocd cluster add workload-dev \
  --name workload-dev \
  --service-account argocd-team-a \
  --system-namespace argocd-access \
  --namespace team-a
```

The ServiceAccount in the example must exist on the target cluster, have a credential retrievable by the CLI path of the version in use, and have verified permissions. Do not interpret this flag as a request to automatically generate a least-privilege Role tailored to the application.

The permissions of the operator running bootstrap and the permissions of the ServiceAccount are two different sets. The operator may need permission to retrieve or create credentials; Argo CD only needs steady-state runtime permissions. After bootstrap, you should not keep using a personal admin kubeconfig as the application credential if a dedicated identity can be provisioned.

With EKS/GKE/AKS or systems using an exec credential plugin, a context on a laptop may depend on local tools and interactive login sessions. Those components do not automatically exist inside the Argo CD container. Choose an authentication mechanism designed for workloads and verify the corresponding runtime; do not assume adding a context with `exec` transfers your entire personal authentication environment into Argo CD.

## 6. Structure of a declarative Cluster Secret

The Cluster Secret resides in the Argo CD namespace on the management cluster. The key identifying label is `argocd.argoproj.io/secret-type: cluster`; the Kubernetes Secret name and the cluster name inside the Secret are two different values.

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: workload-dev-cluster
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
    environment: dev
type: Opaque
stringData:
  name: workload-dev
  server: https://api.workload-dev.example.com:6443
  namespaces: team-a
  clusterResources: "false"
  config: |
    {
      "bearerToken": "<TOKEN_ISSUED_FOR_ARGO_CD>",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<BASE64_OF_CA_PEM>"
      }
    }
```

This is a structural template, not a working credential. Do not apply the placeholders as-is. `config` is a **valid JSON string** inside YAML, not an arbitrary YAML map. `insecure` inside JSON is the boolean `false`; `clusterResources` inside `stringData` is the string `"false"`.

| Field | Role |
|---|---|
| `metadata.name` | Secret identifier in the Argo CD namespace |
| `stringData.name` | Cluster name for Argo CD display or Application reference |
| `server` | Exact Kubernetes API URL for the destination |
| `namespaces` | List of namespaces, comma-separated when there are multiple namespaces |
| `clusterResources` | When namespaces are restricted, whether to manage cluster-scoped resources |
| `config.bearerToken` | Token of an identity accepted by the target API server |
| `config.tlsClientConfig.caData` | Base64-encoded CA PEM per the config schema |

When `namespaces` is not declared, do not use `clusterResources: "false"` as a standalone switch to guarantee only namespaced resources are managed. You must understand these two fields together and also verify Kubernetes RBAC.

`stringData` saves the author from having to base64-encode every Secret value individually. However, `caData` inside the JSON still requires base64 encoding of the CA per the TLS schema. When using `data` instead of `stringData`, there is an additional base64 layer for the Secret value itself. Confusing these two layers commonly causes CA or JSON errors. Kubernetes describes how `stringData` converts to `data` in [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

## 7. Preparing identity and RBAC for the declarative path

A Secret in `management` does not create a ServiceAccount in `workload-dev`. The lab below prepares a dedicated `argocd-team-a` identity in the `argocd-access` namespace, then grants permissions in the `team-a` namespace.

Bootstrap the namespaces on the target cluster if they do not exist yet:

```bash
kubectl --context workload-dev create namespace argocd-access
kubectl --context workload-dev create namespace team-a
```

The `target-access.yaml` manifest illustrates read permissions on resources in `team-a` for observing state, and write permissions on ConfigMaps for a small probe:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argocd-team-a
  namespace: argocd-access
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argocd-team-a-access
  namespace: team-a
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: [get, list, watch]
  - apiGroups: [""]
    resources: [configmaps]
    verbs: [create, update, patch, delete]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argocd-team-a-access
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: argocd-team-a
    namespace: argocd-access
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argocd-team-a-access
```

Apply using the bootstrap identity on the target cluster:

```bash
kubectl --context workload-dev apply -f target-access.yaml
```

The wildcard read permission here includes reading Secrets in `team-a`; this is a dedicated lab namespace, not a least-privilege template to copy unchanged for every tenant. In real-world design, evaluate Argo CD's observation needs, the types of resources being managed, and the appropriate cache-limiting mechanism for your version. Do not open cluster-wide write permissions just to make a cache error disappear.

`automountServiceAccountToken: false` prevents automatically mounting a token for Pods using this ServiceAccount; it does not prohibit someone with permission from calling TokenRequest. The lab will use an explicitly requested short-lived token in the next step. Modern Kubernetes does not guarantee automatically creating a long-lived token Secret for every ServiceAccount; see [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

## 8. Creating a declarative registration in the lab without printing the token

Choose **one** of the two registration methods for the same endpoint. If you already used the CLI in the previous section, do not create an additional independent Cluster Secret for the same server to test this section. Use another lab cluster, or perform a controlled ownership handover as in Section 12.

For the declarative path, you can request a short-lived token for the prepared ServiceAccount. The PowerShell example below captures the token into a variable, reads the exact CA and server fields from kubeconfig, and sends the Secret directly to the management cluster API. It does not write the token to a file or pass the token in a `--token` argument.

```powershell
$clusterToken = (kubectl --context workload-dev -n argocd-access `
  create token argocd-team-a --duration=1h).Trim()
if ($LASTEXITCODE -ne 0 -or -not $clusterToken) {
  throw 'Failed to retrieve lab token'
}

$clusterServer = (kubectl --context workload-dev config view --minify `
  -o jsonpath='{.clusters[0].cluster.server}').Trim()
if ($LASTEXITCODE -ne 0 -or -not $clusterServer) {
  throw 'Failed to read API endpoint'
}

$clusterCa = (kubectl --context workload-dev config view --minify --flatten --raw `
  -o jsonpath='{.clusters[0].cluster.certificate-authority-data}').Trim()
if ($LASTEXITCODE -ne 0 -or -not $clusterCa) {
  throw 'This lab requires defined CA data'
}

$clusterConfig = @{
  bearerToken = $clusterToken
  tlsClientConfig = @{
    insecure = $false
    caData = $clusterCa
  }
} | ConvertTo-Json -Depth 5 -Compress

$registrationDocument = @{
  apiVersion = 'v1'
  kind = 'Secret'
  metadata = @{
    name = 'workload-dev-cluster'
    namespace = 'argocd'
    labels = @{
      'argocd.argoproj.io/secret-type' = 'cluster'
      environment = 'dev'
    }
  }
  type = 'Opaque'
  stringData = @{
    name = 'workload-dev'
    server = $clusterServer
    namespaces = 'team-a'
    clusterResources = 'false'
    config = $clusterConfig
  }
} | ConvertTo-Json -Depth 8

$registrationDocument | kubectl --context management -n argocd apply -f -
if ($LASTEXITCODE -ne 0) {
  throw 'Failed to create cluster registration'
}

Remove-Variable clusterToken, clusterConfig, registrationDocument
```

This script is for PowerShell; the trailing backtick is this shell's line-continuation character. The `bash` blocks in this lesson use a backslash. Do not mix the two continuation styles in the same terminal.

`--raw` is only used together with the JSONPath selecting the CA in the example; do not output the entire raw kubeconfig. The server data must be verified as an endpoint reachable by Argo CD before running the script. `--flatten` inline-embeds file-referenced CA data into the configuration; if the cluster uses a public CA in the trust store instead of a private CA, design TLS accordingly rather than trying to populate a dummy CA to satisfy the lab condition.

The one-hour duration is the requested duration; the API server may enforce its own duration policy. The token copied into the Cluster Secret is a static string. Argo CD does not re-invoke `kubectl create token` to renew that string. When the token expires, the connection will require a new credential or a properly integrated self-refreshing authentication mechanism.

Do not enable transcript recording or log full variables in a lab session containing real credentials. For long-term operations, use your chosen secret/identity management system and define a rotation procedure; do not treat a short-lived token generation snippet as a complete auto-renewal solution.

After creating the Secret, inspect the metadata and cluster list:

```bash
kubectl --context management -n argocd get secret workload-dev-cluster \
  -o custom-columns='NAME:.metadata.name,TYPE:.type,SECRET_TYPE:.metadata.labels.argocd\.argoproj\.io/secret-type'
argocd cluster list
```

There is no need to decode `.data.config` to confirm the label and Secret name. When you need to diagnose the config contents, display only non-sensitive fields and validate the JSON with a tool that does not log credentials.

## 9. Verifying with a small Application on the right destination

A cluster appearing in the list does not prove that Argo CD can perform the actual application operations required. Run a small, clearly scoped probe: sync a ConfigMap into `team-a`, then verify it appears on the target cluster.

In the lab Git repository, create `clusters/workload-dev/probe/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: registration-probe
data:
  expectedCluster: workload-dev
  releaseMarker: v1
```

The manifest does not specify a namespace; the Application places it in `team-a`. Before syncing, check that the actual manifest does not contain cluster-scoped resources or another namespace.

An AppProject restricts the repo, destination, and resource kinds of the probe:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: multi-cluster-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/cluster-lab.git
  destinations:
    - server: https://api.workload-dev.example.com:6443
      namespace: team-a
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace the repo URL and `server` with the actual registered values. AppProject only permits matching destinations; it does not create a RoleBinding on `workload-dev` and does not fix tokens.

The Application uses the cluster registration name:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: registration-probe
  namespace: argocd
spec:
  project: multi-cluster-lab
  source:
    repoURL: https://git.example.com/platform/cluster-lab.git
    targetRevision: '<LAB_COMMIT_SHA>'
    path: clusters/workload-dev/probe
  destination:
    name: workload-dev
    namespace: team-a
```

Replace the commit placeholder with the actual SHA containing the manifest. You can use `destination.server` instead of `destination.name`, but choose only one way to identify the cluster in destination. Using the name improves readability; using the server must match the registered URL. Both must still satisfy the AppProject conditions.

Apply the project and Application to the management cluster using your declarative source or chosen lab workflow. The Application does not enable automated sync so the first write step can be observed clearly:

```bash
argocd app get registration-probe
argocd app diff registration-probe
argocd app sync registration-probe
argocd app wait registration-probe --sync --timeout 120
kubectl --context workload-dev -n team-a get configmap registration-probe \
  -o jsonpath='{.data.expectedCluster}'
```

The final output must be `workload-dev` on the right target cluster. Also verify that the manifest did not mistakenly appear in a namespace on the management cluster due to selecting the wrong destination. A ConfigMap does not prove service readiness; it is simply the read/write and reconciliation probe needed for the cluster registration exercise.

Update `releaseMarker` in Git to `v2`, commit, and update the desired revision according to how the Application is managed. Inspect the diff and sync again; read the live ConfigMap to prove the registration works across multiple reconciliation cycles, not just during initial cluster addition.

## 10. Checking independent permission layers

You can think of a sync operation as passing through these layers: the user/token has permission to instruct Argo CD; the Application is permitted by the AppProject; Argo CD has a valid credential; Kubernetes RBAC allows the operation; and cluster admission conditions accept the resource.

| Layer | Example error | Where to fix |
|---|---|---|
| Argo CD RBAC | User is not allowed to sync Application | Argo CD policies and roles |
| AppProject | Destination or repo is not permitted | Project configuration within approved scope |
| Target API authentication | Token expired or wrong audience | Credential and identity issuance mechanism |
| Kubernetes RBAC | ServiceAccount cannot create ConfigMap | Role/Binding of the right identity on the target cluster |
| Admission/policy | Resource rejected by webhook or policy | Application manifest or valid cluster policy |

To check permissions granted to the ServiceAccount, a bootstrap user with impersonation permission can run:

```bash
kubectl --context workload-dev auth can-i create configmaps \
  --namespace team-a \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create configmaps \
  --namespace another-team \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create namespaces \
  --as=system:serviceaccount:argocd-access:argocd-team-a
```

With the lab Role and no extra bindings, the expected results are `yes`, `no`, `no` respectively. If you see an unexpected `yes`, check all bindings granting permissions to the ServiceAccount or the groups it belongs to. A narrow Role does not revoke permissions already granted by another binding.

`auth can-i --as` checks authorization decisions for the impersonated identity; it requires the caller to have impersonation permission. It does not check whether the token in the Cluster Secret is still valid, whether the network path from the Argo CD Pod works, or whether admission will accept a specific manifest. The actual ConfigMap sync test supplies that missing evidence.

The `namespaces` field in the Cluster Secret configures Argo CD's management scope, not a barrier replacing Kubernetes RBAC. If the token is used outside Argo CD, the API server still decides based on that token's actual RBAC. Keep both layers consistent rather than only restricting namespaces in the UI.

## 11. TLS, tokens, and cloud integrations requiring special handling

When the target API uses an internal CA, `caData` must contain the CA or appropriate trust chain, not a random string or a base64-encoded URL. The server certificate must be valid for the hostname the client checks. If `serverName` is needed to configure SNI/verification name, set it intentionally to match the certificate and connection path, not to mask a mistyped endpoint.

With client certificate authentication, the configuration can use `certData` and `keyData` inside `tlsClientConfig`. The private key must be protected like a token. Certificates have their own expiration dates; rotating the CA, server certificate, and client certificate are separate tasks.

With `execProviderConfig`, the command must exist in the Argo CD image of the component invoking it, run non-interactively, and receive the necessary identity/environment variables. A plugin succeeding on a laptop does not prove the Pod runtime works. For example, EKS, GKE, and AKS also require corresponding cloud and Kubernetes permission configurations; refer to the provider-specific guidance in [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

Do not copy a short-lived cloud token from a personal login session into `bearerToken` and expect it to auto-renew. Know which component issues the new credential, which component consumes it, and how expiration is monitored.

If there is a proxy, distinguish a proxy to the Argo CD API from a proxy to the Kubernetes API. The path can differ between the CLI workstation, `argocd-server`, and `application-controller`. TLS errors or timeouts must be investigated from the right component, against the right endpoint, without printing the Authorization header.

## 12. Credential management and transferring registration ownership

A stable registration needs a clear owner: either a Git/secret controller manages the Secret or a CLI workflow manages it. Changes to token, server, CA, or namespaces must go through that source so they are not overwritten in the next reconciliation cycle.

With GitOps, you can store the structure and metadata in Git while pulling the credential from an appropriate secret management system. Base64 in a Kubernetes Secret is only data encoding, not security encryption. Do not commit real tokens just because you switched `stringData` to `data`.

A credential rotation workflow can follow this order:

1. Create a new credential for the intended identity and permission scope.
2. Verify the new credential over the intended connection path.
3. Update the registered Secret or its managing source.
4. Wait for Argo CD to pick up the new configuration and perform a small read/sync test.
5. Revoke the old credential using the mechanism appropriate for that credential type.
6. Verify the next reconciliation cycle still works and the old source does not overwrite it.

Revoking a token does not always mean there is a button to delete an arbitrary string. How revocation works depends on how the token was issued, what object it is bound to, and API server policies. For short-lived tokens, track expiration and issuance; for a compromised credential, address both permissions and identity rather than just deleting one copy on the management cluster.

When migrating from CLI to declarative management, do not habitually delete the registration and re-add it. First inventory the Secret in use, Applications referencing the name/server, Cluster generator labels, and the source that created the Secret. Prepare the declarative source to match the existing registration, protect the credential, and perform ownership handover according to your deployment method.

The Secret name can affect how the Git source manages the object; the cluster name can be used as a destination by Applications; labels can determine which Applications an ApplicationSet generates. A "metadata-only" change can expand or shrink the deployment set. Check that impact before adding labels like `environment=prod` or changing the server.

## 13. Layer-by-layer diagnostics instead of granting more permissions

Start from the message in `argocd cluster list` and Application conditions, then classify the error. States that require cache/reconciliation time to update should not be judged from a single snapshot right after creating the Secret.

```bash
argocd cluster list
argocd app get registration-probe
kubectl --context management -n argocd get application registration-probe -o yaml
kubectl --context management -n argocd logs \
  statefulset/argocd-application-controller --since=10m
```

The controller workload name/kind above follows one common installation style; if your installation uses a Deployment or a different name, select the actual workload. There is no need to dump Secret config or tokens into an incident report.

| Symptom | Likely check | Direction to resolve |
|---|---|---|
| Cluster not visible after applying Secret | Wrong namespace, missing label, configuration not picked up | Inspect metadata and events/logs; verify the right Argo CD instance |
| DNS lookup failed | Hostname does not resolve from where Argo CD runs | Check DNS and target endpoint |
| Timeout, no route, connection refused | Route, firewall, port, NetworkPolicy, or API not ready | Fix the network path before rotating credentials |
| Certificate signed by unknown authority | Missing, wrong, or rotated CA | Update trust from the authoritative source |
| Certificate valid for a different name | Server URL/SNI does not match certificate | Choose a valid endpoint and verification name |
| Unauthorized, HTTP 401 | Expired token, wrong audience, or not accepted | Check issuance/authentication mechanism |
| Forbidden, HTTP 403 | Right identity but insufficient permissions | Fix Role/Binding for the exact resource, verb, and namespace |
| Application reports destination not permitted | AppProject does not allow the target | Check the project; do not add cluster-admin to fix a project error |
| Unable to run exec command | Binary, environment, or cloud identity missing in Pod | Fix runtime and provider integration |
| Cluster shows Unknown or unexpected status | No Application using it yet or cache not completed, or a connection error | Read the message and run a small probe, do not guess from the status name |
| Worked initially, then failed after one hour | Lab credential expired or overwritten by old source | Verify expiration and Secret owner |

If CLI registration fails partway through, RBAC on the target may have been created even though registration in Argo CD did not succeed. Check each side rather than repeating the command with broader permissions. Similarly, successfully applying a Secret only proves the management API server stored the object; it does not prove Argo CD can authenticate to the target API.

Preserve non-sensitive evidence: cluster name/server, management namespace, CLI/controller versions, Secret name, credential type, error timestamp, denied API group/resource/verb, and probe results. This information is enough to pinpoint most issues without exposing tokens.

## 14. Controlled deregistration and completion criteria

Before removing a cluster, inventory the Applications pointing to it and every ApplicationSet selecting it via the Cluster generator. Decide explicitly whether to keep or delete workloads, transfer management to another Argo CD instance, or only replace credentials. Deleting a registration is not a complete workload migration plan.

In particular, deleting a Cluster Secret or changing labels can remove an element from the Cluster generator output. The ApplicationSet may proceed to delete the corresponding Application depending on policy; Application finalizers can in turn trigger workload deletion. Therefore, do not treat deleting a Secret as an operation that affects only one row in the cluster list.

For a CLI-managed registration, the removal command has the form:

```bash
argocd cluster rm workload-dev
```

Only run this after handling the lab's dependent objects. Check the behavior of your version: the CLI may perform an extra step to clean up RBAC on the target cluster. In the referenced `stable` branch source code, removing the registration occurs before fetching kubeconfig by cluster name and cleaning up the default RBAC. If context/permissions are missing in that later step, partial success can occur. See [cluster rm reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_rm/) and [cluster command source](https://github.com/argoproj/argo-cd/blob/stable/cmd/argocd/commands/cluster.go).

Do not claim that every version of `cluster rm` only deletes the Secret, or that it definitely revokes every custom credential/RBAC. Separately check the issued identity, RoleBindings, tokens, and declarative sources. If a Git controller still manages the Cluster Secret, deleting via CLI may only be temporary before the registration is recreated.

For the declarative path, remove from the source owning the Secret and run the corresponding target identity revocation procedure. Do not delete a shared `argocd-manager` when you do not know whether another Argo CD instance or integration is using it. The lab namespace should only be deleted once all resources to be kept have been handled.

A registration meets the requirements when all of the following evidence is present:

| Criterion | Evidence |
|---|---|
| Correct cluster | Target context, server, and identity verified |
| Correct config storage location | Secret in Argo CD namespace with identifying label |
| Working connection path | Argo CD can read the target API with valid TLS |
| Appropriate permissions | Can write ConfigMap in `team-a`, cannot write outside intended scope |
| Working GitOps | ConfigMap synced from a specific commit and marker updated in the next cycle |
| Managed credential lifecycle | Clear owner, expiration/renewal mechanism, and revocation path |
| No overlapping management | CLI, Git, and secret controller have unified responsibilities |
| Removal plan ready | Applications, ApplicationSets, finalizers, and target RBAC accounted for |

Once these criteria are clear, choosing CLI or Secret becomes a choice about configuration lifecycle management. Both require the right endpoint, valid identity, and appropriate Kubernetes permissions for Argo CD to deliver applications to the intended cluster.